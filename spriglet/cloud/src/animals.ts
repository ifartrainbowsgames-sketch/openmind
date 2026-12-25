import { look, RULESET_VERSION, type Genotype, type Sex } from './genetics.ts'
import { Refusal } from './errors.ts'
import { ADULT_DAYS, breedsLeft, careAt, dayOf, giftsPerDay, hungerOf, scaled, stageAt, trustForNewOwner, trustLevel, type Care, type Origin } from './rules.ts'

export type Value = string | number | null
export type Query = <Row = Record<string, Value>>(sql: string, ...params: Value[]) => Row[]

/** One transaction. Everything in it is synchronous, so nothing else runs until it commits or rolls back. */
export interface Tx {
  q: Query
  /** Unix seconds, fixed for the whole transaction. */
  now: number
  /** This grid's signing key. */
  key: Buffer
  timeScale: number
  spotsEnabled: boolean
  /** The keys that blank frogs of the current builds sign their claim with. */
  blankKeys: string[]
}

interface AnimalRow extends Care {
  id: string
  serial: number
  origin: Origin
  parent_a_id: string | null
  parent_b_id: string | null
  generation: number
  sex: Sex
  owner_id: string
  status: 'pending_delivery' | 'active' | 'quarantined' | 'released'
  key_version: number
  epoch: number
  floor_epoch: number
  breeds_used: number
  cooldown_until: number
  trust: number
  fed_day: number | null
  release_id: string | null
}
export interface Animal extends AnimalRow {
  genotype: Genotype
}

export interface Instance {
  object_key: string
  epoch: number
  held_epoch: number
  status: 'active' | 'superseded' | 'quarantined' | 'revoked'
  owner_id: string
  region: string
  last_seen_at: number
  last_sent_at: number | null
  superseded_at: number | null
}

/** An in-world object whose signature has been verified. */
export interface Caller {
  animalId: string
  objectKey: string
  ownerId: string
  region: string
  /** The epoch the object says it has stored. */
  epoch: number
  sentAt: number
}

export type Actor = { type: 'object' | 'operator'; id: string }

const CHECK_IN_S = 1800
/** The face and link contract the frog script is built for. */
export const MANIFEST_VERSION = '2.0.0-alpha.1'

export function findAnimal({ q }: Tx, id: string): Animal | undefined {
  const [row] = q<AnimalRow & { genotype: string }>('SELECT * FROM animals WHERE id = ?', id)
  return row && { ...row, genotype: JSON.parse(row.genotype) as Genotype }
}

export function getAnimal(tx: Tx, id: string): Animal {
  const animal = findAnimal(tx, id)
  if (!animal) throw new Refusal('UNKNOWN_ANIMAL', { animal_id: id })
  return animal
}

export function instancesOf({ q }: Tx, animalId: string): Instance[] {
  return q<Instance>('SELECT * FROM instances WHERE animal_id = ? ORDER BY first_seen_at, object_key', animalId)
}

export function activeInstance({ q }: Tx, animalId: string): Instance | undefined {
  return q<Instance>(`SELECT * FROM instances WHERE animal_id = ? AND status = 'active'`, animalId)[0]
}

export function audit({ q, now }: Tx, type: string, subjectId: string, actor: Actor, detail: Record<string, unknown>): void {
  q('INSERT INTO audit_events (at, type, subject_id, actor_type, actor_id, detail) VALUES (?, ?, ?, ?, ?, ?)', now, type, subjectId, actor.type, actor.id, JSON.stringify(detail))
}

/** Second Life decides who owns an object. A new owner has to win him over again. */
export function changeOwner(tx: Tx, animal: Animal, ownerId: string, actor: Actor, detail: Record<string, unknown> = {}): void {
  if (animal.owner_id === ownerId) return
  tx.q('UPDATE animals SET owner_id = ?, trust = ? WHERE id = ?', ownerId, trustForNewOwner(animal.trust), animal.id)
  audit(tx, 'owner_changed', animal.id, actor, { from: animal.owner_id, to: ownerId, ...detail })
}

export function careState(tx: Tx, animal: Animal) {
  const care = careAt(animal, tx.now, tx.timeScale)
  return { ...trustState(tx, animal), hunger: hungerOf(care), sick: care.sick === 1 }
}

export function trustState(tx: Tx, animal: Animal) {
  return {
    trust: animal.trust,
    trust_level: trustLevel(animal.trust),
    gifts_left: Math.max(0, giftsPerDay(animal, tx.now) - countedToday(tx, animal.id)),
    wearing: animal.wearing,
    boost_until: animal.boost_until > tx.now ? animal.boost_until : 0,
  }
}

export function countedToday({ q, now }: Tx, animalId: string): number {
  return q<{ n: number }>('SELECT count(*) AS n FROM gifts WHERE animal_id = ? AND day = ? AND counted = 1', animalId, dayOf(now))[0]?.n ?? 0
}

/** Everything an object needs to show its animal and to recover after a reset. */
export function describe(tx: Tx, animalId: string) {
  const { q, now, timeScale } = tx
  const animal = getAnimal(tx, animalId)
  const parents = [animal.parent_a_id, animal.parent_b_id].filter((id) => id !== null).map((id) => nameOf(getAnimal(tx, id).serial))
  // Children whose shell never arrived. A script that lost its request_id finds the birth here.
  const undelivered = q<{ id: string }>(
    `SELECT c.id FROM animals c LEFT JOIN instances i ON i.animal_id = c.id AND i.status = 'active'
     WHERE (c.parent_a_id = ?1 OR c.parent_b_id = ?1) AND c.owner_id = ?2 AND (c.status = 'pending_delivery' OR i.held_epoch = 0)
     ORDER BY c.serial`,
    animal.id,
    animal.owner_id,
  )
  const { stage, nextStageAt } = stageAt(animal.born_at, now, timeScale)
  return {
    animal_id: animal.id,
    name: nameOf(animal.serial),
    epoch: animal.epoch,
    origin: animal.origin,
    generation: animal.generation,
    parents,
    sex: animal.sex,
    look: look(animal.genotype),
    genotype: animal.genotype,
    stage,
    born_at: animal.born_at,
    next_stage_at: nextStageAt,
    ...careState(tx, animal),
    wardrobe: q<{ item_code: string }>('SELECT item_code FROM wardrobe WHERE animal_id = ? ORDER BY item_code', animal.id).map((row) => row.item_code),
    breeds_left: breedsLeft(animal),
    matures_at: animal.born_at + scaled(ADULT_DAYS, timeScale),
    cooldown_until: animal.cooldown_until,
    undelivered: undelivered.map(({ id }) => id),
    server_time: now,
    next_check_in_s: CHECK_IN_S,
    ruleset_version: RULESET_VERSION,
    manifest_version: MANIFEST_VERSION,
  }
}

export function nameOf(serial: number): string {
  return `Spriglet #${serial}`
}
