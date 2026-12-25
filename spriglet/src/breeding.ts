import {
  audit,
  genotypeOf,
  insertGenes,
  lockAnimals,
  nameOf,
  plusSeconds,
  unix,
  uuid,
  type Animal,
  type Caller,
  type Deps,
} from './animals.ts'
import type { Query } from './db.ts'
import { Refusal } from './errors.ts'
import { breedingBlockers, inherit, lookOf, picksFrom, type Candidate } from './genetics.ts'
import { activeInstance, requireLease } from './lease.ts'

/** How recently the partner must have checked in. Its script does so when the pairing starts. */
const PARTNER_FRESHNESS_S = 120

export interface BreedRequest {
  partnerId: string
  requestId: string
  /** The rules the player was shown when they confirmed. */
  rulesetVersion: string
}

interface Breeding {
  id: string
  partner_id: string
  owner_id: string
  child_id: string
  cooldown_until: Date
}

/**
 * One transaction: the child, its genes, both parents' counters and the audit
 * trail all exist, or none of them do. Repeating a request_id returns the first
 * result and never draws again.
 */
export async function breed(deps: Deps, caller: Caller, { partnerId, requestId, rulesetVersion }: BreedRequest) {
  const { genes, maturitySeconds, cooldownSeconds } = deps.contracts
  if (partnerId === caller.animalId) throw new Refusal('NOT_ELIGIBLE', { reasons: ['SELF_PAIR'] })

  return deps.db.tx(async (q) => {
    const [initiator, partner] = (await lockAnimals(q, caller.animalId, partnerId)) as [Animal, Animal]
    await requireLease(deps, q, initiator, caller)

    // The initiator's row lock serialises its requests, so this read cannot race.
    const [previous] = await q<Breeding>('select * from spriglet.breedings where initiator_id = $1 and request_id = $2', [
      initiator.id,
      requestId,
    ])
    if (previous) {
      if (previous.partner_id !== partner.id || previous.owner_id !== caller.ownerId) throw new Refusal('REQUEST_ID_REUSED')
      return birth(deps, q, previous)
    }

    const now = deps.now()
    const request = { ownerId: caller.ownerId, rulesetVersion }
    const reasons = breedingBlockers(candidate(initiator), candidate(partner), request, deps.contracts, now.getTime())
    if (reasons.length > 0) throw new Refusal('NOT_ELIGIBLE', { reasons })
    await requirePresent(deps, q, partner, caller)

    const seed = deps.randomBytes(32).toString('hex')
    const genotype = inherit(await genotypeOf(q, initiator.id), await genotypeOf(q, partner.id), picksFrom(seed, genes), genes)
    const breeding: Breeding = {
      id: uuid(deps),
      partner_id: partner.id,
      owner_id: caller.ownerId,
      child_id: uuid(deps),
      cooldown_until: plusSeconds(now, cooldownSeconds),
    }

    await q(
      `insert into spriglet.animals
         (id, origin, parent_a_id, parent_b_id, generation, born_at, matures_at, cooldown_until, owner_id, status)
       values ($1, 'bred', $2, $3, $4, $5, $6, $5, $7, 'pending_delivery')`,
      [
        breeding.child_id,
        initiator.id,
        partner.id,
        Math.max(initiator.generation, partner.generation) + 1,
        now,
        plusSeconds(now, maturitySeconds),
        caller.ownerId,
      ],
    )
    await insertGenes(q, [{ id: breeding.child_id, genotype }])
    await q('update spriglet.animals set breeds_used = breeds_used + 1, cooldown_until = $3 where id in ($1, $2)', [
      initiator.id,
      partner.id,
      breeding.cooldown_until,
    ])
    await q(
      `insert into spriglet.breedings
         (id, initiator_id, partner_id, request_id, child_id, owner_id, seed, ruleset_version, bred_at, cooldown_until)
       values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
      [breeding.id, initiator.id, partner.id, requestId, breeding.child_id, caller.ownerId, seed, rulesetVersion, now, breeding.cooldown_until],
    )
    const actor = { type: 'object', id: caller.objectKey } as const
    const detail = { breeding_id: breeding.id, child_id: breeding.child_id, request_id: requestId }
    await audit(deps, q, 'bred', initiator.id, actor, detail)
    await audit(deps, q, 'bred', partner.id, actor, detail)
    await audit(deps, q, 'born', breeding.child_id, actor, detail)
    return birth(deps, q, breeding)
  })
}

/** Presence is proven by the partner's own recent signed check-in, not by the caller's word. */
async function requirePresent(deps: Deps, q: Query, partner: Animal, caller: Caller): Promise<void> {
  const instance = await activeInstance(q, partner.id)
  const present =
    instance !== undefined &&
    instance.held_epoch === instance.epoch &&
    instance.region === caller.region &&
    instance.last_seen_at >= plusSeconds(deps.now(), -PARTNER_FRESHNESS_S)
  if (!present) throw new Refusal('PARTNER_NOT_PRESENT')
}

function candidate(animal: Animal): Candidate {
  return {
    id: animal.id,
    ownerId: animal.owner_id,
    maturesAt: animal.matures_at.getTime(),
    cooldownUntil: animal.cooldown_until.getTime(),
    breedsUsed: animal.breeds_used,
    frozen: animal.status === 'quarantined',
  }
}

async function birth(deps: Deps, q: Query, breeding: Breeding) {
  const [child] = await q<{ serial: number }>('select serial from spriglet.animals where id = $1', [breeding.child_id])
  const genotype = await genotypeOf(q, breeding.child_id)
  return {
    breeding_id: breeding.id,
    child_id: breeding.child_id,
    child_name: nameOf(child?.serial as number),
    child_look: lookOf(genotype, deps.contracts.genes),
    child_genotype: genotype,
    cooldown_until: unix(breeding.cooldown_until),
  }
}
