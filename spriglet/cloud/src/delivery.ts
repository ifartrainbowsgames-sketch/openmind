/**
 * Getting an animal into an in-world shell.
 *
 * Second Life cannot confirm that an item arrived, so a birth or catch and its
 * delivery are separate. The animal waits here as pending. Any blank its owner puts
 * down can claim it, a lost blank costs nothing, and only one shell can hold it.
 */
import { randomBytes } from 'node:crypto'
import { activeInstance, audit, describe, findAnimal, getAnimal, type Actor, type Animal, type Caller, type Tx } from './animals.ts'
import { Refusal } from './errors.ts'
import { requireLease } from './lease.ts'
import { CLAIM_GRACE_S, CLAIMS_PER_HOUR, hourOf, OPERATOR_TOKEN_TTL_S, POST_BATCH, POST_RETRY_S, type Origin } from './rules.ts'
import { objectKeyFor, sha256Hex } from './signing.ts'

export interface Blank {
  objectKey: string
  ownerId: string
  region: string
}
export interface BindRequest extends Blank {
  token: string
}

export interface TokenRow {
  animal_id: string | null
  spot_id: string | null
  status: 'open' | 'voided' | 'redeemed'
  expires_at: number
  redeemed_by: string | null
}

/** An operator's token: revokes every earlier shell, key and token, then issues one new token. */
export function openDelivery(tx: Tx, animal: Animal, by: Actor, detail: Record<string, unknown>) {
  const epoch = revokeShells(tx, animal)
  const { bind_token, expires_at } = issueToken(tx, 'animal_id', animal.id)
  audit(tx, 'delivery_opened', animal.id, by, { epoch, expires_at, ...detail })
  return { animal_id: animal.id, bind_token, expires_at }
}

/** Everything that ever held this animal is dead afterwards, its key included. */
function revokeShells({ q }: Tx, animal: Animal): number {
  const epoch = animal.epoch + 1
  q(`UPDATE instances SET status = 'revoked' WHERE animal_id = ? AND status <> 'revoked'`, animal.id)
  q(
    `UPDATE animals SET status = 'pending_delivery', epoch = ?, floor_epoch = ?, key_version = key_version + 1, care_at = NULL, post_at = NULL, release_id = NULL
     WHERE id = ?`,
    epoch,
    epoch,
    animal.id,
  )
  return epoch
}

/** Cancels the open token of an animal or spot, if any, and makes a new one. Only its hash is stored. */
export function issueToken({ q, now }: Tx, column: 'animal_id' | 'spot_id', id: string) {
  const token = randomBytes(32).toString('hex')
  const expiresAt = now + OPERATOR_TOKEN_TTL_S
  q(`UPDATE bind_tokens SET status = 'voided' WHERE ${column} = ? AND status = 'open'`, id)
  q(`INSERT INTO bind_tokens (token_hash, ${column}, status, issued_at, expires_at) VALUES (?, ?, 'open', ?, ?)`, sha256Hex(token), id, now, expiresAt)
  return { bind_token: token, expires_at: expiresAt }
}

export function bind(tx: Tx, { token, ...blank }: BindRequest) {
  const { q, now } = tx
  const { objectKey, ownerId } = blank
  const tokenHash = sha256Hex(token)
  const [row] = q<TokenRow>('SELECT * FROM bind_tokens WHERE token_hash = ?', tokenHash)
  const animal = row?.animal_id ? findAnimal(tx, row.animal_id) : undefined
  if (!row || !animal) throw new Refusal('BIND_TOKEN_INVALID')
  if (animal.owner_id !== ownerId) throw new Refusal('OWNER_MISMATCH')

  // The response to this shell's first bind was lost. Only the shell that holds
  // the lease right now may ask again; an older token must not reveal a newer key.
  const active = activeInstance(tx, animal.id)
  const retry = row.status === 'redeemed' && row.redeemed_by === objectKey && active?.object_key === objectKey && active.held_epoch === 0
  if (retry) return identity(tx, animal.id)
  if (row.status !== 'open' || row.expires_at <= now) throw new Refusal('BIND_TOKEN_INVALID')
  if (heldBy(tx, objectKey)) throw new Refusal('OBJECT_IN_USE')
  q(`UPDATE bind_tokens SET status = 'redeemed', redeemed_by = ? WHERE token_hash = ?`, objectKey, tokenHash)
  return occupy(tx, animal.id, blank, 'token')
}

/**
 * A blank asks for its owner's oldest pending animal. The caller has checked the
 * blank key. Refusals are returned, not thrown, so that the try stays counted.
 */
export function claim(tx: Tx, blank: Blank) {
  const { q, now } = tx
  const held = heldBy(tx, blank.objectKey)
  if (held) {
    // The first reply was lost, unless he has already spoken for himself.
    const { owner_id } = getAnimal(tx, held.animal_id)
    if (held.held_epoch > 0 || owner_id !== blank.ownerId) return new Refusal('OBJECT_IN_USE')
    return identity(tx, held.animal_id)
  }

  const hour = hourOf(now)
  const [row] = q<{ tries: number }>(
    `INSERT INTO claim_tries (owner_id, hour, tries) VALUES (?, ?, 1)
     ON CONFLICT (owner_id) DO UPDATE SET tries = min(CASE WHEN hour = excluded.hour THEN tries ELSE 0 END + 1, ?), hour = excluded.hour
     RETURNING tries`,
    blank.ownerId,
    hour,
    CLAIMS_PER_HOUR + 1,
  )
  if ((row?.tries ?? 0) > CLAIMS_PER_HOUR) return new Refusal('CLAIM_LIMIT', { resets_at: (hour + 1) * 3600 })

  const waiting = pendingAnimals(tx, blank.ownerId)
  const ready = waiting.find(({ bound_at }) => bound_at === null || bound_at + CLAIM_GRACE_S <= now)
  if (!ready) {
    const waits = waiting.map(({ bound_at }) => (bound_at ?? 0) + CLAIM_GRACE_S - now)
    return new Refusal('NOTHING_PENDING', { retry_in_s: waits.length > 0 ? Math.min(...waits) : 0 })
  }
  revokeShells(tx, getAnimal(tx, ready.id))
  q(`UPDATE bind_tokens SET status = 'voided' WHERE animal_id = ? AND status = 'open'`, ready.id)
  return occupy(tx, ready.id, blank, 'claim')
}

/**
 * An owner's animals without a confirmed shell, oldest first. One that is just
 * waking up has `bound_at`. One with an operator's unused token is reserved for it.
 */
export function pendingAnimals({ q, now }: Tx, ownerId: string) {
  return q<{ id: string; origin: Origin; bound_at: number | null }>(
    `SELECT a.id, a.origin, i.last_seen_at AS bound_at FROM animals a LEFT JOIN instances i ON i.animal_id = a.id AND i.status = 'active'
     WHERE a.owner_id = ? AND (a.status = 'pending_delivery' OR (a.status = 'active' AND i.held_epoch = 0))
       AND NOT EXISTS (SELECT 1 FROM bind_tokens t WHERE t.animal_id = a.id AND t.status = 'open' AND t.expires_at > ?)
     ORDER BY a.serial`,
    ownerId,
    now,
  )
}

function heldBy({ q }: Tx, objectKey: string) {
  return q<{ animal_id: string; held_epoch: number }>(`SELECT animal_id, held_epoch FROM instances WHERE object_key = ? AND status = 'active'`, objectKey)[0]
}

/** `held_epoch` 0 means that the shell has not yet proven that it stored the identity. */
function occupy(tx: Tx, animalId: string, { objectKey, ownerId, region }: Blank, by: 'token' | 'claim') {
  const { q, now } = tx
  const { epoch } = getAnimal(tx, animalId)
  q(`UPDATE animals SET status = 'active', care_at = ? WHERE id = ?`, now, animalId)
  q(
    `INSERT INTO instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at)
     VALUES (?, ?, ?, 0, 'active', ?, ?, ?, ?)
     ON CONFLICT (animal_id, object_key) DO UPDATE
       SET epoch = excluded.epoch, held_epoch = 0, status = 'active', owner_id = excluded.owner_id,
           region = excluded.region, last_seen_at = excluded.last_seen_at, last_sent_at = NULL, superseded_at = NULL`,
    animalId,
    objectKey,
    epoch,
    ownerId,
    region,
    now,
    now,
  )
  audit(tx, 'bound', animalId, { type: 'object', id: objectKey }, { by, epoch, owner_id: ownerId, region })
  return identity(tx, animalId)
}

function identity(tx: Tx, animalId: string) {
  return { ...describe(tx, animalId), animal_key: objectKeyFor(tx.key, 'animal', animalId, getAnimal(tx, animalId).key_version) }
}

/** A parent asks the post for another blank. */
export function resend(tx: Tx, caller: Caller, childId: string) {
  const parent = requireLease(tx, caller)
  const child = getAnimal(tx, childId)
  if (child.parent_a_id !== parent.id && child.parent_b_id !== parent.id) throw new Refusal('UNKNOWN_ANIMAL')
  if (child.owner_id !== caller.ownerId) throw new Refusal('OWNER_MISMATCH')
  const unproven = child.status === 'pending_delivery' || (child.status === 'active' && activeInstance(tx, child.id)?.held_epoch === 0)
  if (!unproven) throw new Refusal('ALREADY_DELIVERED')
  tx.q('UPDATE animals SET post_at = ? WHERE id = ?', tx.now, childId)
  return { child_id: childId, queued: true }
}

/** The same, for an avatar who touches the post. */
export function resendAll(tx: Tx, avatarId: string) {
  const waiting = pendingAnimals(tx, avatarId).slice(0, POST_BATCH)
  for (const { id } of waiting) tx.q('UPDATE animals SET post_at = ? WHERE id = ?', tx.now, id)
  return { queued: waiting.length }
}

/** Who needs a blank. A lost reply only delays: what is not confirmed is listed again. */
export function nextForPost({ q, now }: Tx, sent: string[]) {
  // Only what is listed right now: a late confirmation must not cancel a newer "send again".
  for (const id of sent) q('UPDATE animals SET post_at = NULL WHERE id = ? AND post_at > ?', id, now)
  const waiting = q<{ avatar_id: string; animal_id: string }>(
    `SELECT a.owner_id AS avatar_id, a.id AS animal_id FROM animals a LEFT JOIN instances i ON i.animal_id = a.id AND i.status = 'active'
     WHERE a.post_at <= ? AND (a.status = 'pending_delivery' OR (a.status = 'active' AND i.held_epoch = 0))
     ORDER BY a.post_at, a.serial LIMIT ?`,
    now,
    POST_BATCH,
  )
  for (const { animal_id } of waiting) q('UPDATE animals SET post_at = ? WHERE id = ?', now + POST_RETRY_S, animal_id)
  return { waiting }
}
