/**
 * Which in-world object may speak for an animal.
 *
 * Second Life gives an object a new key every time it is rezzed, and a region
 * rollback can put back an object its owner also took into inventory. Both copies
 * then carry the same linkset data, secrets included, so no secret can tell them
 * apart. Instead each rez moves a single lease forward by one epoch:
 *
 *  - only the holder of the current epoch may transact, so two copies never can;
 *  - an object that speaks after losing the lease, or that holds an epoch older
 *    than one already proven, shows that a second copy exists. The animal is then
 *    quarantined and neither copy may transact until an operator resolves it.
 */
import {
  audit,
  describe,
  instancesOf,
  lockAnimal,
  plusSeconds,
  type Animal,
  type Caller,
  type Deps,
  type Instance,
} from './animals.ts'
import type { Query } from './db.ts'
import { Refusal } from './errors.ts'

/** A request sent before the lease moved may arrive after it. That is not a copy. */
const IN_FLIGHT_GRACE_S = 60

export async function checkIn(deps: Deps, caller: Caller) {
  const result = await deps.db.tx(async (q) => {
    const animal = await lockAnimal(q, caller.animalId)
    const instances = await instancesOf(q, animal.id)
    const active = instances.find((i) => i.status === 'active')
    const known = instances.find((i) => i.object_key === caller.objectKey)
    const holdsLease = active !== undefined && active.object_key === caller.objectKey
    const revoked = known?.status === 'revoked' || (caller.epoch < animal.floor_epoch && !holdsLease)

    // Revocation is checked first: a copy an operator has already ruled out must
    // not be able to freeze the animal again.
    if (revoked) {
      await recordSighting(deps, q, caller, known, 'revoked')
      if (!known) await audit(deps, q, 'revoked_copy_seen', animal.id, actor(caller), sighting(caller))
      return new Refusal('INSTANCE_REVOKED')
    }
    if (animal.status === 'quarantined') {
      await recordSighting(deps, q, caller, known, 'quarantined')
      return new Refusal('FROZEN')
    }
    if (!active) return new Refusal('INSTANCE_REVOKED') // Being redelivered: this copy is history.
    if (caller.epoch > animal.epoch) return new Refusal('EPOCH_AHEAD', { epoch: animal.epoch })

    // The older epoch is accepted only while the current holder has not proven it
    // received the new one, because that response may have been lost.
    const inLineage = caller.epoch === active.epoch || caller.epoch === active.held_epoch

    if (known && !holdsLease) {
      if (caller.sentAt <= plusSeconds(known.superseded_at as Date, IN_FLIGHT_GRACE_S)) return new Refusal('STALE_INSTANCE')
      return quarantine(deps, q, animal, caller, known, 'superseded_object_still_alive')
    }
    if (holdsLease) {
      // The holder's own late or outdated request is not a second copy. It gets the
      // current state and changes nothing, least of all the owner.
      const late = active.last_sent_at !== null && caller.sentAt < active.last_sent_at
      if (late || !inLineage) return describe(deps, q, animal.id)
      await renew(deps, q, caller)
    } else if (!inLineage) return quarantine(deps, q, animal, caller, known, 'epoch_older_than_proven')
    else await moveLease(deps, q, animal, active, caller)
    await noteOwner(deps, q, animal, caller)
    return describe(deps, q, animal.id)
  })
  if (result instanceof Refusal) throw result
  return result
}

/** Guards every transaction. Call it with the animal's row already locked. */
export async function requireLease(deps: Deps, q: Query, animal: Animal, caller: Caller): Promise<void> {
  if (animal.status === 'quarantined') throw new Refusal('FROZEN')
  const active = await activeInstance(q, animal.id)
  if (active?.object_key !== caller.objectKey || active.epoch !== caller.epoch) throw new Refusal('LEASE_REQUIRED')
  // A new owner has to check in first, so that the transfer is on record.
  if (animal.owner_id !== caller.ownerId) throw new Refusal('LEASE_REQUIRED')
  await renew(deps, q, caller)
}

export async function activeInstance(q: Query, animalId: string): Promise<Instance | undefined> {
  return (await instancesOf(q, animalId)).find((i) => i.status === 'active')
}

async function renew(deps: Deps, q: Query, caller: Caller): Promise<void> {
  await q(
    `update spriglet.instances
     set held_epoch = $3, owner_id = $4, region = $5, last_seen_at = $6, last_sent_at = greatest(last_sent_at, $7)
     where animal_id = $1 and object_key = $2`,
    [caller.animalId, caller.objectKey, caller.epoch, caller.ownerId, caller.region, deps.now(), caller.sentAt],
  )
}

async function moveLease(deps: Deps, q: Query, animal: Animal, from: Instance, caller: Caller): Promise<void> {
  const now = deps.now()
  const epoch = animal.epoch + 1
  await q(`update spriglet.instances set status = 'superseded', superseded_at = $3 where animal_id = $1 and object_key = $2`, [
    animal.id,
    from.object_key,
    now,
  ])
  await q('update spriglet.animals set epoch = $2 where id = $1', [animal.id, epoch])
  await q(
    `insert into spriglet.instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at, last_sent_at)
     values ($1, $2, $3, $4, 'active', $5, $6, $7, $7, $8)`,
    [animal.id, caller.objectKey, epoch, caller.epoch, caller.ownerId, caller.region, now, caller.sentAt],
  )
  await audit(deps, q, 'lease_moved', animal.id, actor(caller), { from: from.object_key, to: caller.objectKey, epoch, region: caller.region })
}

/** Second Life decides who owns an object. The backend records what it is told. */
async function noteOwner(deps: Deps, q: Query, animal: Animal, caller: Caller): Promise<void> {
  if (animal.owner_id === caller.ownerId) return
  await q('update spriglet.animals set owner_id = $2 where id = $1', [animal.id, caller.ownerId])
  await audit(deps, q, 'owner_changed', animal.id, actor(caller), { from: animal.owner_id, to: caller.ownerId })
}

async function quarantine(deps: Deps, q: Query, animal: Animal, caller: Caller, known: Instance | undefined, reason: string): Promise<Refusal> {
  const active = await activeInstance(q, animal.id)
  await q(`update spriglet.instances set status = 'quarantined' where animal_id = $1 and status = 'active'`, [animal.id])
  await q(`update spriglet.animals set status = 'quarantined' where id = $1`, [animal.id])
  await recordSighting(deps, q, caller, known, 'quarantined')
  const evidence = { reason, claimant: sighting(caller), holder: active, animal_epoch: animal.epoch, recorded_owner: animal.owner_id }
  await q('insert into spriglet.quarantine_incidents (animal_id, opened_at, reason, evidence) values ($1, $2, $3, $4::text::jsonb)', [
    animal.id,
    deps.now(),
    reason,
    JSON.stringify(evidence),
  ])
  await audit(deps, q, 'quarantined', animal.id, actor(caller), evidence)
  return new Refusal('FROZEN')
}

async function recordSighting(deps: Deps, q: Query, caller: Caller, known: Instance | undefined, status: 'quarantined' | 'revoked'): Promise<void> {
  if (known) {
    await renew(deps, q, caller)
    await q('update spriglet.instances set status = $3 where animal_id = $1 and object_key = $2', [caller.animalId, caller.objectKey, status])
    return
  }
  await q(
    `insert into spriglet.instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at)
     values ($1, $2, $3, $3, $4, $5, $6, $7, $7)`,
    [caller.animalId, caller.objectKey, caller.epoch, status, caller.ownerId, caller.region, deps.now()],
  )
}

function sighting(caller: Caller) {
  return { object_key: caller.objectKey, owner_id: caller.ownerId, region: caller.region, epoch: caller.epoch, sent_at: caller.sentAt }
}

function actor(caller: Caller) {
  return { type: 'object', id: caller.objectKey } as const
}
