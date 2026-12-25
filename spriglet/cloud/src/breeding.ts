import { randomBytes, randomUUID } from 'node:crypto'
import { activeInstance, audit, getAnimal, nameOf, type Animal, type Caller, type Tx } from './animals.ts'
import { Refusal } from './errors.ts'
import { inherit, look, RULESET_VERSION } from './genetics.ts'
import { actor, requireLease } from './lease.ts'
import { ADULT_DAYS, breedsLeft, isTame, restSeconds, scaled } from './rules.ts'

/** How recently the partner must have checked in. Its script does so when the pairing starts. */
const PARTNER_FRESHNESS_S = 120

export interface BreedRequest {
  partnerId: string
  requestId: string
  /** The rules the player was shown when they confirmed. */
  rulesetVersion: string
}

interface Breeding {
  partner_id: string
  owner_id: string
  child_id: string
  cooldown_until: number
}

/** Repeating a request_id returns the first result and never draws again. */
export function breed(tx: Tx, caller: Caller, { partnerId, requestId, rulesetVersion }: BreedRequest) {
  const { q, now } = tx
  if (partnerId === caller.animalId) throw new Refusal('NOT_ELIGIBLE', { reasons: ['SELF_PAIR'] })
  const initiator = requireLease(tx, caller)
  const partner = getAnimal(tx, partnerId)
  if (partner.status === 'released') throw new Refusal('UNKNOWN_ANIMAL', { animal_id: partnerId })

  const [previous] = q<Breeding>('SELECT * FROM breedings WHERE initiator_id = ? AND request_id = ?', initiator.id, requestId)
  if (previous) {
    if (previous.partner_id !== partner.id || previous.owner_id !== caller.ownerId) throw new Refusal('REQUEST_ID_REUSED')
    return birth(tx, previous.child_id, previous.cooldown_until)
  }

  const reasons = blockers(tx, initiator, partner, caller.ownerId, rulesetVersion)
  if (reasons.length > 0) throw new Refusal('NOT_ELIGIBLE', { reasons })
  const shy = [initiator, partner].filter(({ trust }) => !isTame(trust))
  if (shy.length > 0) throw new Refusal('NOT_TAME', { animal_ids: shy.map(({ id }) => id) })
  requirePresent(tx, partner, caller)

  const seed = randomBytes(32).toString('hex')
  const { genotype, sex } = inherit(initiator.genotype, partner.genotype, seed)
  const childId = randomUUID()
  const cooldownUntil = now + restSeconds(initiator, now, tx.timeScale)
  q(
    `INSERT INTO animals (id, origin, parent_a_id, parent_b_id, generation, sex, genotype, born_at, cooldown_until, owner_id, status, post_at)
     VALUES (?, 'bred', ?, ?, ?, ?, ?, ?, ?, ?, 'pending_delivery', ?)`,
    childId,
    initiator.id,
    partner.id,
    Math.max(initiator.generation, partner.generation) + 1,
    sex,
    JSON.stringify(genotype),
    now,
    now,
    caller.ownerId,
    now,
  )
  for (const parent of [initiator, partner]) {
    q('UPDATE animals SET breeds_used = breeds_used + 1, cooldown_until = ? WHERE id = ?', now + restSeconds(parent, now, tx.timeScale), parent.id)
  }
  const id = randomUUID()
  q(
    `INSERT INTO breedings (id, initiator_id, partner_id, request_id, child_id, owner_id, seed, ruleset_version, bred_at, cooldown_until)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    id,
    initiator.id,
    partner.id,
    requestId,
    childId,
    caller.ownerId,
    seed,
    rulesetVersion,
    now,
    cooldownUntil,
  )
  const detail = { breeding_id: id, child_id: childId, request_id: requestId }
  audit(tx, 'bred', initiator.id, actor(caller), detail)
  audit(tx, 'bred', partner.id, actor(caller), detail)
  audit(tx, 'born', childId, actor(caller), detail)
  return birth(tx, childId, cooldownUntil)
}

/** Every reason a pair cannot breed, in a fixed order. */
function blockers({ now, timeScale }: Tx, a: Animal, b: Animal, ownerId: string, rulesetVersion: string): string[] {
  const either = (test: (animal: Animal) => boolean) => test(a) || test(b)
  const checks: [string, boolean][] = [
    ['RULESET_MISMATCH', rulesetVersion !== RULESET_VERSION],
    ['SELF_PAIR', a.id === b.id],
    ['SAME_SEX', a.sex === b.sex],
    ['FROZEN', either((animal) => animal.status === 'quarantined')],
    ['NOT_OWNER', either((animal) => animal.owner_id !== ownerId)],
    ['IMMATURE', either((animal) => now < animal.born_at + scaled(ADULT_DAYS, timeScale))],
    ['ON_COOLDOWN', either((animal) => now < animal.cooldown_until)],
    ['NO_BREEDS_LEFT', either((animal) => breedsLeft(animal) <= 0)],
  ]
  return checks.filter(([, blocked]) => blocked).map(([code]) => code)
}

/** Presence is proven by the partner's own recent signed check-in, not by the caller's word. */
function requirePresent(tx: Tx, partner: Animal, caller: Caller): void {
  const instance = activeInstance(tx, partner.id)
  const present =
    instance !== undefined &&
    instance.held_epoch === instance.epoch &&
    instance.region === caller.region &&
    instance.last_seen_at >= tx.now - PARTNER_FRESHNESS_S
  if (!present) throw new Refusal('PARTNER_NOT_PRESENT')
}

function birth(tx: Tx, childId: string, cooldownUntil: number) {
  const child = getAnimal(tx, childId)
  return { child_id: child.id, child_name: nameOf(child.serial), child_sex: child.sex, child_look: look(child.genotype), cooldown_until: cooldownUntil }
}
