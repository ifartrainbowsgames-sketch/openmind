/**
 * Getting an animal into an in-world shell.
 *
 * Second Life cannot confirm that an item arrived: llGiveInventory reports
 * nothing and deletes the item if the recipient's messages are capped. So a birth
 * and its delivery are separate. The birth commits once. Delivery can be repeated,
 * because each attempt revokes every earlier one and only one shell can bind.
 */
import { audit, describe, lockAnimal, lockAnimals, plusSeconds, unix, type Actor, type Animal, type Caller, type Deps } from './animals.ts'
import type { Query } from './db.ts'
import { Refusal } from './errors.ts'
import { activeInstance, requireLease } from './lease.ts'
import { animalKey, sha256Hex } from './signing.ts'

const PARENT_TOKEN_TTL_S = 3600

export interface BindRequest {
  token: string
  objectKey: string
  ownerId: string
  region: string
}

/** A parent asks for the token that turns a blank shell into its newborn. */
export async function requestDelivery(deps: Deps, caller: Caller, childId: string) {
  return deps.db.tx(async (q) => {
    if (childId === caller.animalId) throw new Refusal('UNKNOWN_ANIMAL')
    const [parent, child] = (await lockAnimals(q, caller.animalId, childId)) as [Animal, Animal]
    await requireLease(deps, q, parent, caller)
    if (child.parent_a_id !== parent.id && child.parent_b_id !== parent.id) throw new Refusal('UNKNOWN_ANIMAL')
    if (child.owner_id !== caller.ownerId) throw new Refusal('OWNER_MISMATCH')
    // Once a shell has proven it holds the identity, only an operator can move it.
    const unproven = child.status === 'pending_delivery' || (await activeInstance(q, child.id))?.held_epoch === 0
    if (!unproven) throw new Refusal('ALREADY_DELIVERED')
    return openDelivery(deps, q, child, { type: 'object', id: caller.objectKey }, PARENT_TOKEN_TTL_S)
  })
}

/** Revokes every earlier shell, key and token for the animal, then issues one new token. */
export async function openDelivery(deps: Deps, q: Query, animal: Animal, actor: Actor, ttlSeconds: number, detail: Record<string, unknown> = {}) {
  const now = deps.now()
  const token = deps.randomBytes(32).toString('hex')
  const expiresAt = plusSeconds(now, ttlSeconds)
  const epoch = animal.epoch + 1
  await q(`update spriglet.bind_tokens set status = 'voided' where animal_id = $1 and status = 'open'`, [animal.id])
  await q(`update spriglet.instances set status = 'revoked' where animal_id = $1 and status <> 'revoked'`, [animal.id])
  await q(
    `update spriglet.animals set status = 'pending_delivery', epoch = $2, floor_epoch = $2, key_version = key_version + 1 where id = $1`,
    [animal.id, epoch],
  )
  await q(`insert into spriglet.bind_tokens (token_hash, animal_id, status, issued_at, expires_at) values ($1, $2, 'open', $3, $4)`, [
    sha256Hex(token),
    animal.id,
    now,
    expiresAt,
  ])
  await audit(deps, q, 'delivery_opened', animal.id, actor, { epoch, expires_at: expiresAt, ...detail })
  return { animal_id: animal.id, bind_token: token, expires_at: unix(expiresAt) }
}

export async function bind(deps: Deps, { token, objectKey, ownerId, region }: BindRequest) {
  return deps.db.tx(async (q) => {
    const tokenHash = sha256Hex(token)
    const [claim] = await q<{ animal_id: string }>('select animal_id from spriglet.bind_tokens where token_hash = $1', [tokenHash])
    if (!claim) throw new Refusal('BIND_TOKEN_INVALID')
    const animal = await lockAnimal(q, claim.animal_id)
    // Read again under the lock: another shell may have redeemed it meanwhile.
    const [row] = await q<{ status: string; expires_at: Date; redeemed_by: string | null }>(
      'select status, expires_at, redeemed_by from spriglet.bind_tokens where token_hash = $1',
      [tokenHash],
    )
    if (animal.owner_id !== ownerId) throw new Refusal('OWNER_MISMATCH')

    // The response to this shell's first bind was lost. Only the shell that holds
    // the lease right now may ask again; an older token must not reveal a newer key.
    const active = await activeInstance(q, animal.id)
    const retry = row?.status === 'redeemed' && row.redeemed_by === objectKey && active?.object_key === objectKey && active.held_epoch === 0
    if (!retry) {
      if (row?.status !== 'open' || row.expires_at <= deps.now()) throw new Refusal('BIND_TOKEN_INVALID')
      const taken = await q(`select 1 from spriglet.instances where object_key = $1 and status = 'active'`, [objectKey])
      if (taken.length > 0) throw new Refusal('OBJECT_IN_USE')
      await q(`update spriglet.bind_tokens set status = 'redeemed', redeemed_by = $2 where token_hash = $1`, [tokenHash, objectKey])
      await q(`update spriglet.animals set status = 'active' where id = $1`, [animal.id])
      await q(
        `insert into spriglet.instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at)
         values ($1, $2, $3, 0, 'active', $4, $5, $6, $6)
         on conflict (animal_id, object_key) do update
           set epoch = excluded.epoch, held_epoch = 0, status = 'active', owner_id = excluded.owner_id,
               region = excluded.region, last_seen_at = excluded.last_seen_at, last_sent_at = null, superseded_at = null`,
        [animal.id, objectKey, animal.epoch, ownerId, region, deps.now()],
      )
      await audit(deps, q, 'bound', animal.id, { type: 'object', id: objectKey }, { epoch: animal.epoch, owner_id: ownerId, region })
    }
    return { ...(await describe(deps, q, animal.id)), animal_key: animalKey(deps.masterKey, animal.id, animal.key_version) }
  })
}
