/** Operator actions on animals. Each one needs a reason and leaves an audit event. */
import { audit, changeOwner, describe, getAnimal, instancesOf, type Tx, type Value } from './animals.ts'
import { openDelivery } from './delivery.ts'
import { Refusal } from './errors.ts'

/**
 * Lost pets, wiped scripts, leaked keys, frogs let go by a thief and unresolvable duplicates all end here:
 * every existing copy is revoked and one new shell may bind. The animal keeps its
 * identity, genes, pedigree, cooldown and used breeds.
 */
export function redeliver(tx: Tx, operator: string, animalId: string, reason: string, newOwnerId?: string) {
  const animal = getAnimal(tx, animalId)
  const actor = { type: 'operator', id: operator } as const
  if (animal.status === 'quarantined') closeIncident(tx, animalId, 'redelivered')
  if (newOwnerId) changeOwner(tx, animal, newOwnerId, actor, { reason })
  return openDelivery(tx, animal, actor, { reason })
}

/** Ends a quarantine in favour of one object that is still in-world. All others are revoked. */
export function resolveQuarantine(tx: Tx, operator: string, animalId: string, survivorKey: string, reason: string) {
  const { q } = tx
  const animal = getAnimal(tx, animalId)
  if (animal.status !== 'quarantined') throw new Refusal('NOT_QUARANTINED')
  const survivor = instancesOf(tx, animalId).find((i) => i.object_key === survivorKey && i.status === 'quarantined')
  if (!survivor) throw new Refusal('NOT_FOUND', { object_key: survivorKey })

  const epoch = animal.epoch + 1
  q(`UPDATE instances SET status = 'revoked' WHERE animal_id = ? AND object_key <> ?`, animalId, survivorKey)
  q(`UPDATE instances SET status = 'active', epoch = ?, superseded_at = NULL WHERE animal_id = ? AND object_key = ?`, epoch, animalId, survivorKey)
  q(`UPDATE animals SET status = 'active', epoch = ?, floor_epoch = ? WHERE id = ?`, epoch, epoch, animalId)
  closeIncident(tx, animalId, 'survivor_chosen')
  audit(tx, 'quarantine_resolved', animalId, { type: 'operator', id: operator }, { survivor: survivorKey, epoch, reason })
  return { animal_id: animalId, epoch }
}

/** Everything support needs to judge a case, including every object that ever spoke for the animal. */
export function inspect(tx: Tx, animalId: string) {
  const { q } = tx
  const animal = getAnimal(tx, animalId)
  const parsed = (column: string) => (row: Record<string, Value>) => ({ ...row, [column]: JSON.parse(row[column] as string) as unknown })
  return {
    state: describe(tx, animalId),
    animal,
    instances: instancesOf(tx, animalId),
    incidents: q('SELECT * FROM quarantine_incidents WHERE animal_id = ? ORDER BY id DESC', animalId).map(parsed('evidence')),
    children: q('SELECT child_id, partner_id, initiator_id, bred_at FROM breedings WHERE ?1 IN (initiator_id, partner_id) ORDER BY bred_at', animalId),
    audit: q('SELECT * FROM audit_events WHERE subject_id = ? ORDER BY id DESC LIMIT 100', animalId).map(parsed('detail')),
  }
}

function closeIncident({ q, now }: Tx, animalId: string, resolution: string): void {
  q('UPDATE quarantine_incidents SET resolved_at = ?, resolution = ? WHERE animal_id = ? AND resolved_at IS NULL', now, resolution, animalId)
}
