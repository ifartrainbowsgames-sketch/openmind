/** Operator actions. Each one needs a reason and leaves an audit event. */
import { audit, genotypeOf, instancesOf, lockAnimal, nameOf, type Deps } from './animals.ts'
import type { Query } from './db.ts'
import { openDelivery } from './delivery.ts'
import { Refusal } from './errors.ts'
import { lookOf } from './genetics.ts'

const OPERATOR_TOKEN_TTL_S = 7 * 86_400

/**
 * Lost pets, wiped scripts, leaked keys and unresolvable duplicates all end here:
 * every existing copy is revoked and one new shell may bind. The animal keeps its
 * identity, genes, pedigree, cooldown and used breeds.
 */
export async function redeliver(deps: Deps, operator: string, animalId: string, reason: string, newOwnerId?: string) {
  return deps.db.tx(async (q) => {
    const animal = await lockAnimal(q, animalId)
    const actor = { type: 'operator', id: operator } as const
    if (animal.status === 'quarantined') await closeIncident(deps, q, animalId, 'redelivered')
    if (newOwnerId && newOwnerId !== animal.owner_id) {
      await q('update spriglet.animals set owner_id = $2 where id = $1', [animalId, newOwnerId])
      await audit(deps, q, 'owner_changed', animalId, actor, { from: animal.owner_id, to: newOwnerId, reason })
    }
    return openDelivery(deps, q, animal, actor, OPERATOR_TOKEN_TTL_S, { reason })
  })
}

/** Ends a quarantine in favour of one object that is still in-world. All others are revoked. */
export async function resolveQuarantine(deps: Deps, operator: string, animalId: string, survivorKey: string, reason: string) {
  return deps.db.tx(async (q) => {
    const animal = await lockAnimal(q, animalId)
    if (animal.status !== 'quarantined') throw new Refusal('NOT_QUARANTINED')
    const survivor = (await instancesOf(q, animalId)).find((i) => i.object_key === survivorKey && i.status === 'quarantined')
    if (!survivor) throw new Refusal('NOT_FOUND', { object_key: survivorKey })

    const epoch = animal.epoch + 1
    await q(`update spriglet.instances set status = 'revoked' where animal_id = $1 and object_key <> $2`, [animalId, survivorKey])
    await q(`update spriglet.instances set status = 'active', epoch = $3, superseded_at = null where animal_id = $1 and object_key = $2`, [
      animalId,
      survivorKey,
      epoch,
    ])
    await q(`update spriglet.animals set status = 'active', epoch = $2, floor_epoch = $2 where id = $1`, [animalId, epoch])
    await closeIncident(deps, q, animalId, 'survivor_chosen')
    await audit(deps, q, 'quarantine_resolved', animalId, { type: 'operator', id: operator }, { survivor: survivorKey, epoch, reason })
    return { animal_id: animalId, epoch }
  })
}

/** Everything support needs to judge a case, including every object that ever spoke for the animal. */
export async function inspect(deps: Deps, animalId: string) {
  return deps.db.tx(async (q) => {
    const animal = await lockAnimal(q, animalId)
    const genotype = await genotypeOf(q, animalId)
    return {
      name: nameOf(animal.serial),
      animal,
      genotype,
      look: lookOf(genotype, deps.contracts.genes),
      instances: await instancesOf(q, animalId),
      incidents: await q('select * from spriglet.quarantine_incidents where animal_id = $1 order by id desc', [animalId]),
      children: await q('select child_id, partner_id, initiator_id, bred_at from spriglet.breedings where $1 in (initiator_id, partner_id) order by bred_at', [animalId]),
      audit: await q('select * from spriglet.audit_events where animal_id = $1 order by id desc limit 100', [animalId]),
    }
  })
}

async function closeIncident(deps: Deps, q: Query, animalId: string, resolution: string): Promise<void> {
  await q('update spriglet.quarantine_incidents set resolved_at = $2, resolution = $3 where animal_id = $1 and resolved_at is null', [
    animalId,
    deps.now(),
    resolution,
  ])
}
