/** Frog spots, which claw machines, coin shops and frog posts share their identity with. The spot judges the game; what bites is decided here. */
import { randomBytes, randomInt, randomUUID } from 'node:crypto'
import { audit, getAnimal, nameOf, type Tx } from './animals.ts'
import { drawBug } from './claw.ts'
import { coinsOf } from './coins.ts'
import { issueToken, pendingAnimals, type BindRequest, type TokenRow } from './delivery.ts'
import { Refusal } from './errors.ts'
import { founders, look, wild, type Genotype, type Sex } from './genetics.ts'
import { ADULT_DAYS, BUGS_PER_DAY, COIN_CATCHES_PER_DAY, COINS_PER_CATCH, DAY, dayOf, FROGS_PER_WEEK, MAX_WAITING, nextDayAt, pickAt, stageAt, STARTERS, weekOf } from './rules.ts'
import { objectKeyFor, sha256Hex } from './signing.ts'

/** The post asks every 30 seconds. Noting that each time would only cost written rows. */
const SEEN_EVERY_S = 600

export interface Spot {
  id: string
  owner_id: string
  status: 'pending' | 'active' | 'revoked'
  confirmed: number
  object_key: string | null
  region: string | null
  last_seen_at: number | null
}

export interface SpotCaller {
  spotId: string
  objectKey: string
  ownerId: string
  region: string
}

/** A spot is bound once and never redelivered, so its key has no versions. */
export function spotKey(tx: Tx, spotId: string): string {
  return objectKeyFor(tx.key, 'spot', spotId, 1)
}

export function findSpot({ q }: Tx, id: string): Spot | undefined {
  return q<Spot>('SELECT * FROM spots WHERE id = ?', id)[0]
}

/** With a request_id, repeating the request gives a new token for the same spot instead of a second spot. */
export function createSpot(tx: Tx, operator: string, { ownerId, reason, requestId }: { ownerId: string; reason: string; requestId?: string }) {
  const { q, now } = tx
  const [previous] = requestId ? q<Spot>('SELECT * FROM spots WHERE request_id = ?', requestId) : []
  if (previous && previous.owner_id !== ownerId) throw new Refusal('REQUEST_ID_REUSED')
  if (previous?.status === 'revoked') throw new Refusal('SPOT_INACTIVE')
  if (previous?.status === 'active') throw new Refusal('ALREADY_DELIVERED', { spot_id: previous.id })
  const id = previous?.id ?? randomUUID()
  if (!previous) q(`INSERT INTO spots (id, request_id, owner_id, status, created_at) VALUES (?, ?, ?, 'pending', ?)`, id, requestId ?? null, ownerId, now)
  const token = issueToken(tx, 'spot_id', id)
  audit(tx, 'spot_created', id, { type: 'operator', id: operator }, { owner_id: ownerId, reason, expires_at: token.expires_at })
  return { spot_id: id, ...token }
}

/** Frogs already caught there stay safe: they wait for their owner, not for the spot. */
export function revokeSpot(tx: Tx, operator: string, spotId: string, reason: string) {
  const spot = findSpot(tx, spotId)
  if (!spot) throw new Refusal('NOT_FOUND', { spot_id: spotId })
  if (spot.status !== 'revoked') {
    tx.q(`UPDATE spots SET status = 'revoked' WHERE id = ?`, spotId)
    tx.q(`UPDATE bind_tokens SET status = 'voided' WHERE spot_id = ? AND status = 'open'`, spotId)
    audit(tx, 'spot_revoked', spotId, { type: 'operator', id: operator }, { reason })
  }
  return { spot_id: spotId, status: 'revoked' }
}

export function bindSpot(tx: Tx, { token, objectKey, ownerId, region }: BindRequest) {
  const { q, now } = tx
  const tokenHash = sha256Hex(token)
  const [row] = q<TokenRow>('SELECT * FROM bind_tokens WHERE token_hash = ?', tokenHash)
  const spot = row?.spot_id ? findSpot(tx, row.spot_id) : undefined
  if (!row || !spot) throw new Refusal('BIND_TOKEN_INVALID')
  if (spot.owner_id !== ownerId) throw new Refusal('OWNER_MISMATCH')
  if (spot.status === 'revoked') throw new Refusal('SPOT_INACTIVE')
  // As for animals: the same object may ask again until it has used its key.
  const retry = row.status === 'redeemed' && row.redeemed_by === objectKey && spot.confirmed === 0
  if (!retry) {
    if (row.status !== 'open' || row.expires_at <= now) throw new Refusal('BIND_TOKEN_INVALID')
    if (q(`SELECT 1 FROM spots WHERE object_key = ? AND status = 'active'`, objectKey).length > 0) throw new Refusal('OBJECT_IN_USE')
    q(`UPDATE bind_tokens SET status = 'redeemed', redeemed_by = ? WHERE token_hash = ?`, objectKey, tokenHash)
    q(`UPDATE spots SET status = 'active', object_key = ?, region = ?, last_seen_at = ? WHERE id = ?`, objectKey, region, now, spot.id)
    audit(tx, 'spot_bound', spot.id, { type: 'object', id: objectKey }, { owner_id: ownerId, region })
  }
  return { spot_id: spot.id, spot_key: spotKey(tx, spot.id) }
}

/** Runs after the signature check. A spot may be re-rezzed freely, but it must stay with its operator. */
export function requireSpot(tx: Tx, { spotId, objectKey, ownerId, region }: SpotCaller): void {
  const spot = findSpot(tx, spotId)
  if (spot?.status !== 'active') throw new Refusal('SPOT_INACTIVE')
  if (spot.owner_id !== ownerId) throw new Refusal('OWNER_MISMATCH')
  const known = spot.confirmed === 1 && spot.object_key === objectKey && spot.region === region
  if (known && tx.now < (spot.last_seen_at ?? 0) + SEEN_EVERY_S) return
  tx.q('UPDATE spots SET confirmed = 1, object_key = ?, region = ?, last_seen_at = ? WHERE id = ?', objectKey, region, tx.now, spotId)
}

/** What an avatar can still catch over all spots: frogs this week, bugs and coin catches today. */
function leftFor(tx: Tx, avatarId: string) {
  const today = dayOf(tx.now)
  return {
    frogs_left: FROGS_PER_WEEK - catchesIn(tx, avatarId, 'frog', weekOf(tx.now).start),
    bugs_left: BUGS_PER_DAY - catchesIn(tx, avatarId, 'bug', today),
    coins_left: COIN_CATCHES_PER_DAY - catchesIn(tx, avatarId, 'coin', today),
  }
}

export function quota(tx: Tx, avatarId: string) {
  return { ...leftFor(tx, avatarId), coins: coinsOf(tx, avatarId), resets_at: nextDayAt(tx.now), pending: waitingCaught(tx, avatarId) }
}

/** Caught frogs that nobody has woken yet. A baby must not keep his owner from catching. */
function waitingCaught(tx: Tx, avatarId: string): number {
  return pendingAnimals(tx, avatarId).filter(({ origin }) => origin === 'starter' || origin === 'wild').length
}

/**
 * A starter's genes are a founder's: the first of his sex in a batch of this size.
 * Every gene's allele count divides 24, so each allele is equally likely.
 */
const STARTER_DRAW = 24
export function starterGenes(seed: string, sex: Sex): Genotype {
  return (founders(STARTER_DRAW, seed).find((founder) => founder.sex === sex) as { genotype: Genotype }).genotype
}

type Got = 'frog' | 'bug' | 'coin'
interface Catch {
  avatar_id: string
  got: Got
  animal_id: string | null
  item_code: string | null
}
interface Pull {
  avatarId: string
  requestId: string
  /** False when the account is too young for frogs. Only the spot can see that. */
  frogs: boolean
}

export function catchOne(tx: Tx, caller: SpotCaller, pull: Pull) {
  const caught = () => tx.q<Catch>('SELECT * FROM catches WHERE spot_id = ? AND request_id = ?', caller.spotId, pull.requestId)[0]
  let result = caught()
  if (result && result.avatar_id !== pull.avatarId) throw new Refusal('REQUEST_ID_REUSED')
  if (!result) {
    draw(tx, caller, pull)
    result = caught() as Catch
  }
  return { got: result.got, ...detailOf(tx, result), ...leftFor(tx, pull.avatarId) }
}

function detailOf(tx: Tx, { got, avatar_id, animal_id, item_code }: Catch) {
  if (got === 'coin') return { coins: coinsOf(tx, avatar_id) }
  if (got === 'bug') return { kind: 'treat', item_code }
  const frog = getAnimal(tx, animal_id as string)
  return { animal_id: frog.id, name: nameOf(frog.serial), sex: frog.sex, stage: stageAt(frog.born_at, tx.now, tx.timeScale).stage, look: look(frog.genotype) }
}

/** Every remaining thing is equally likely, so luck decides only the order. Starters come before all else. */
function draw(tx: Tx, caller: SpotCaller, pull: Pull): void {
  const { avatarId } = pull
  const left = leftFor(tx, avatarId)
  const pending = waitingCaught(tx, avatarId)
  const frogs = pull.frogs && pending < MAX_WAITING ? left.frogs_left : 0
  const starters = startersOf(tx, avatarId)
  if (frogs > 0 && starters.length < STARTERS) return catchFrog(tx, caller, pull, starters)

  const total = frogs + left.bugs_left + left.coins_left
  if (total === 0) throw new Refusal('CATCH_LIMIT', { resets_at: nextDayAt(tx.now), frogs_left: left.frogs_left, pending })
  const { got } = pickAt<{ got: Got; share: number }>(
    [
      { got: 'frog', share: frogs },
      { got: 'bug', share: left.bugs_left },
      { got: 'coin', share: left.coins_left },
    ],
    randomInt(total),
  )
  if (got === 'frog') catchFrog(tx, caller, pull, starters)
  else record(tx, caller, pull, { got, itemCode: got === 'bug' ? drawBug() : undefined })
}

function catchFrog(tx: Tx, caller: SpotCaller, pull: Pull, starters: { sex: Sex }[]): void {
  const { now } = tx
  const starter = starters.length < STARTERS
  const seed = randomBytes(32).toString('hex')
  const drawn = wild(seed)
  // The second starter is always the other sex, so that everybody gets a pair.
  const sex: Sex = starter && starters[0] ? (starters[0].sex === 'm' ? 'f' : 'm') : drawn.sex
  const id = randomUUID()
  tx.q(
    `INSERT INTO animals (id, origin, generation, sex, genotype, born_at, cooldown_until, owner_id, status)
     VALUES (?, ?, 0, ?, ?, ?, ?, ?, 'pending_delivery')`,
    id,
    starter ? 'starter' : 'wild',
    sex,
    JSON.stringify(starter ? starterGenes(seed, sex) : drawn.genotype),
    // Unscaled, as for founders: an adult whatever TIME_SCALE is.
    starter ? now - ADULT_DAYS * DAY : now,
    now,
    pull.avatarId,
  )
  record(tx, caller, pull, { got: 'frog', animalId: id, seed })
  audit(tx, 'caught', id, { type: 'object', id: caller.objectKey }, { spot_id: caller.spotId, avatar_id: pull.avatarId, request_id: pull.requestId })
}

function record(tx: Tx, { spotId }: SpotCaller, { avatarId, requestId }: Pull, what: { got: Got; animalId?: string; seed?: string; itemCode?: string | undefined }): void {
  const { got, animalId, seed, itemCode } = what
  const period = got === 'frog' ? weekOf(tx.now).start : dayOf(tx.now)
  tx.q(
    `INSERT INTO catches (spot_id, request_id, avatar_id, got, period, slot, animal_id, seed, item_code, coins, caught_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    spotId,
    requestId,
    avatarId,
    got,
    period,
    catchesIn(tx, avatarId, got, period) + 1,
    animalId ?? null,
    seed ?? null,
    itemCode ?? null,
    got === 'coin' ? COINS_PER_CATCH : 0,
    tx.now,
  )
}

function catchesIn({ q }: Tx, avatarId: string, got: Got, period: number): number {
  return q<{ n: number }>('SELECT count(*) AS n FROM catches WHERE avatar_id = ? AND got = ? AND period = ?', avatarId, got, period)[0]?.n ?? 0
}

/** The starters this avatar has caught, whoever owns them now and even if they were let go. */
function startersOf({ q }: Tx, avatarId: string) {
  return q<{ sex: Sex }>(
    `SELECT a.sex FROM catches c JOIN animals a ON a.id = c.animal_id
     WHERE c.avatar_id = ? AND c.got = 'frog' AND a.origin = 'starter' ORDER BY a.serial`,
    avatarId,
  )
}
