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
import { activeInstance, audit, changeOwner, describe, getAnimal, instancesOf, type Animal, type Caller, type Instance, type Tx } from './animals.ts'
import { Refusal } from './errors.ts'
import { careAt } from './rules.ts'

/** A request sent before the lease moved may arrive after it. That is not a copy. */
const IN_FLIGHT_GRACE_S = 60

export function checkIn(tx: Tx, caller: Caller) {
  const animal = getAnimal(tx, caller.animalId)
  const instances = instancesOf(tx, animal.id)
  const active = instances.find((i) => i.status === 'active')
  const known = instances.find((i) => i.object_key === caller.objectKey)
  const holdsLease = active !== undefined && active.object_key === caller.objectKey
  const revoked = known?.status === 'revoked' || (caller.epoch < animal.floor_epoch && !holdsLease)

  // Revocation is checked first: a copy an operator has already ruled out must
  // not be able to freeze the animal again.
  if (revoked) {
    recordSighting(tx, caller, known, 'revoked')
    if (!known) audit(tx, 'revoked_copy_seen', animal.id, actor(caller), sighting(caller))
    return new Refusal('INSTANCE_REVOKED')
  }
  if (animal.status === 'quarantined') {
    recordSighting(tx, caller, known, 'quarantined')
    return new Refusal('FROZEN')
  }
  if (!active) return new Refusal('INSTANCE_REVOKED') // Let go or being redelivered: this copy is history.
  if (caller.epoch > animal.epoch) return new Refusal('EPOCH_AHEAD', { epoch: animal.epoch })

  // The older epoch is accepted only while the current holder has not proven it
  // received the new one, because that response may have been lost.
  const inLineage = caller.epoch === active.epoch || caller.epoch === active.held_epoch

  if (known && !holdsLease) {
    if (caller.sentAt <= (known.superseded_at ?? 0) + IN_FLIGHT_GRACE_S) return new Refusal('STALE_INSTANCE')
    return quarantine(tx, animal, active, caller, known, 'superseded_object_still_alive')
  }
  if (holdsLease) {
    // The holder's own late or outdated request is not a second copy. It gets the
    // current state and changes nothing, least of all the owner.
    const late = active.last_sent_at !== null && caller.sentAt < active.last_sent_at
    if (late || !inLineage) return describe(tx, animal.id)
    renew(tx, caller)
  } else if (!inLineage) return quarantine(tx, animal, active, caller, known, 'epoch_older_than_proven')
  else moveLease(tx, animal, active, caller)
  settleCare(tx, animal)
  changeOwner(tx, animal, caller.ownerId, actor(caller))
  return describe(tx, animal.id)
}

/** Guards every transaction an animal makes, and counts as a sign of life. */
export function requireLease(tx: Tx, caller: Caller): Animal {
  const animal = getAnimal(tx, caller.animalId)
  if (animal.status === 'quarantined') throw new Refusal('FROZEN')
  if (animal.status === 'released') throw new Refusal('INSTANCE_REVOKED')
  const active = activeInstance(tx, animal.id)
  if (active?.object_key !== caller.objectKey || active.epoch !== caller.epoch) throw new Refusal('LEASE_REQUIRED')
  // A new owner has to check in first, so that the transfer is on record.
  if (animal.owner_id !== caller.ownerId) throw new Refusal('LEASE_REQUIRED')
  renew(tx, caller)
  return settleCare(tx, animal)
}

function settleCare(tx: Tx, animal: Animal): Animal {
  const care = careAt(animal, tx.now, tx.timeScale)
  tx.q('UPDATE animals SET unfed = ?, sick = ?, care_at = ? WHERE id = ?', care.unfed, care.sick, care.care_at, animal.id)
  return { ...animal, unfed: care.unfed, sick: care.sick, care_at: care.care_at }
}

function renew({ q, now }: Tx, caller: Caller): void {
  q(
    `UPDATE instances SET held_epoch = ?, owner_id = ?, region = ?, last_seen_at = ?, last_sent_at = max(coalesce(last_sent_at, 0), ?)
     WHERE animal_id = ? AND object_key = ?`,
    caller.epoch,
    caller.ownerId,
    caller.region,
    now,
    caller.sentAt,
    caller.animalId,
    caller.objectKey,
  )
}

function moveLease(tx: Tx, animal: Animal, from: Instance, caller: Caller): void {
  const { q, now } = tx
  const epoch = animal.epoch + 1
  q(`UPDATE instances SET status = 'superseded', superseded_at = ? WHERE animal_id = ? AND object_key = ?`, now, animal.id, from.object_key)
  q('UPDATE animals SET epoch = ? WHERE id = ?', epoch, animal.id)
  q(
    `INSERT INTO instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at, last_sent_at)
     VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)`,
    animal.id,
    caller.objectKey,
    epoch,
    caller.epoch,
    caller.ownerId,
    caller.region,
    now,
    now,
    caller.sentAt,
  )
  audit(tx, 'lease_moved', animal.id, actor(caller), { from: from.object_key, to: caller.objectKey, epoch, region: caller.region })
}

function quarantine(tx: Tx, animal: Animal, holder: Instance, caller: Caller, known: Instance | undefined, reason: string): Refusal {
  tx.q(`UPDATE instances SET status = 'quarantined' WHERE animal_id = ? AND status = 'active'`, animal.id)
  tx.q(`UPDATE animals SET status = 'quarantined' WHERE id = ?`, animal.id)
  recordSighting(tx, caller, known, 'quarantined')
  const evidence = { reason, claimant: sighting(caller), holder, animal_epoch: animal.epoch, recorded_owner: animal.owner_id }
  tx.q('INSERT INTO quarantine_incidents (animal_id, opened_at, reason, evidence) VALUES (?, ?, ?, ?)', animal.id, tx.now, reason, JSON.stringify(evidence))
  audit(tx, 'quarantined', animal.id, actor(caller), evidence)
  return new Refusal('FROZEN')
}

/** For good, unless an operator redelivers him. The baby he may have waiting is not touched. */
export function release(tx: Tx, caller: Caller, requestId: string) {
  // The reply may have been lost. By then he has no lease left to check.
  const before = getAnimal(tx, caller.animalId)
  if (before.status === 'released' && before.release_id === requestId && before.owner_id === caller.ownerId) return { released: true }
  const animal = requireLease(tx, caller)
  tx.q(`UPDATE instances SET status = 'revoked' WHERE animal_id = ? AND status <> 'revoked'`, animal.id)
  tx.q(`UPDATE animals SET status = 'released', release_id = ?, floor_epoch = epoch, care_at = NULL WHERE id = ?`, requestId, animal.id)
  audit(tx, 'released', animal.id, actor(caller), { owner_id: caller.ownerId, region: caller.region, request_id: requestId })
  return { released: true }
}

function recordSighting(tx: Tx, caller: Caller, known: Instance | undefined, status: 'quarantined' | 'revoked'): void {
  if (known) {
    renew(tx, caller)
    tx.q('UPDATE instances SET status = ? WHERE animal_id = ? AND object_key = ?', status, caller.animalId, caller.objectKey)
    return
  }
  tx.q(
    `INSERT INTO instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    caller.animalId,
    caller.objectKey,
    caller.epoch,
    caller.epoch,
    status,
    caller.ownerId,
    caller.region,
    tx.now,
    tx.now,
  )
}

function sighting(caller: Caller) {
  return { object_key: caller.objectKey, owner_id: caller.ownerId, region: caller.region, epoch: caller.epoch, sent_at: caller.sentAt }
}

export function actor(caller: Caller) {
  return { type: 'object', id: caller.objectKey } as const
}
