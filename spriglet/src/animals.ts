import type { Contracts } from './contracts.ts'
import type { Db, Query } from './db.ts'
import { Refusal } from './errors.ts'
import { lookOf, type Genotype } from './genetics.ts'

export interface Deps {
  db: Db
  contracts: Contracts
  masterKey: Buffer
  now: () => Date
  /** Must be cryptographic: it makes bind tokens, IDs and inheritance seeds. */
  randomBytes: (size: number) => Buffer
}

export interface Animal {
  id: string
  serial: number
  origin: 'founder' | 'bred'
  parent_a_id: string | null
  parent_b_id: string | null
  generation: number
  born_at: Date
  owner_id: string
  status: 'pending_delivery' | 'active' | 'quarantined'
  key_version: number
  epoch: number
  floor_epoch: number
  breeds_used: number
  matures_at: Date
  cooldown_until: Date
}

export interface Instance {
  object_key: string
  epoch: number
  held_epoch: number
  status: 'active' | 'superseded' | 'quarantined' | 'revoked'
  owner_id: string
  region: string
  last_seen_at: Date
  last_sent_at: Date | null
  superseded_at: Date | null
}

/** An in-world object whose signature has been verified. */
export interface Caller {
  animalId: string
  objectKey: string
  ownerId: string
  region: string
  /** The epoch the object says it has stored. */
  epoch: number
  sentAt: Date
}

export type Actor = { type: 'object'; id: string } | { type: 'operator'; id: string }

/** Tells objects when to report next; also the usual delay in spotting a duplicate. */
const CHECK_IN_S = 1800

/**
 * Locks animals in id order, so two births that share parents cannot deadlock.
 * Every write in this service happens while holding its animal's row lock.
 */
export async function lockAnimals(q: Query, ...ids: string[]): Promise<Animal[]> {
  const rows = await q<Animal>(
    `select * from spriglet.animals where id in (${ids.map((_, i) => `$${i + 1}`).join(', ')}) order by id for update`,
    ids,
  )
  return ids.map((id) => {
    const animal = rows.find((row) => row.id === id)
    if (!animal) throw new Refusal('UNKNOWN_ANIMAL', { animal_id: id })
    return animal
  })
}

export async function lockAnimal(q: Query, id: string): Promise<Animal> {
  return (await lockAnimals(q, id))[0] as Animal
}

export async function instancesOf(q: Query, animalId: string): Promise<Instance[]> {
  return q<Instance>('select * from spriglet.instances where animal_id = $1 order by first_seen_at, object_key', [animalId])
}

export async function genotypeOf(q: Query, animalId: string): Promise<Genotype> {
  const rows = await q<{ gene: string; allele_a: string; allele_b: string }>(
    'select gene, allele_a, allele_b from spriglet.animal_genes where animal_id = $1',
    [animalId],
  )
  return Object.fromEntries(rows.map((row) => [row.gene, [row.allele_a, row.allele_b]]))
}

export async function insertGenes(q: Query, animals: { id: string; genotype: Genotype }[]): Promise<void> {
  const rows = animals.flatMap(({ id, genotype }) =>
    Object.entries(genotype).map(([gene, [allele_a, allele_b]]) => ({ animal_id: id, gene, allele_a, allele_b })),
  )
  await q(
    `insert into spriglet.animal_genes (animal_id, gene, allele_a, allele_b)
     select * from jsonb_to_recordset($1::text::jsonb) as t (animal_id uuid, gene text, allele_a text, allele_b text)`,
    [JSON.stringify(rows)],
  )
}

export async function audit(deps: Deps, q: Query, type: string, animalId: string, actor: Actor, detail: Record<string, unknown>): Promise<void> {
  await q(
    'insert into spriglet.audit_events (at, type, animal_id, actor_type, actor_id, detail) values ($1, $2, $3, $4, $5, $6::text::jsonb)',
    [deps.now(), type, animalId, actor.type, actor.id, JSON.stringify(detail)],
  )
}

/** Everything an object needs to show its animal and to recover after a reset. Genotypes are public (D-003). */
export async function describe(deps: Deps, q: Query, animalId: string) {
  const { genes, breedCap, rulesetVersion, manifestVersion } = deps.contracts
  const animal = await lockAnimal(q, animalId)
  const genotype = await genotypeOf(q, animalId)
  const parents = await q<{ serial: number }>(
    'select serial from spriglet.animals where id in ($1, $2) order by id = $2', // parent A first
    [animal.parent_a_id, animal.parent_b_id],
  )
  // Children whose shell never arrived. A script that lost its request_id finds the birth here.
  const undelivered = await q<{ id: string }>(
    `select c.id from spriglet.animals c
     left join spriglet.instances i on i.animal_id = c.id and i.status = 'active'
     where $1 in (c.parent_a_id, c.parent_b_id) and c.owner_id = $2
       and (c.status = 'pending_delivery' or i.held_epoch = 0)
     order by c.serial`,
    [animal.id, animal.owner_id],
  )
  return {
    animal_id: animal.id,
    name: nameOf(animal.serial),
    epoch: animal.epoch,
    generation: animal.generation,
    parents: parents.map((parent) => nameOf(parent.serial)),
    look: lookOf(genotype, genes),
    genotype,
    breeds_left: Math.max(0, breedCap - animal.breeds_used),
    matures_at: unix(animal.matures_at),
    cooldown_until: unix(animal.cooldown_until),
    undelivered: undelivered.map((child) => child.id),
    server_time: unix(deps.now()),
    next_check_in_s: CHECK_IN_S,
    ruleset_version: rulesetVersion,
    manifest_version: manifestVersion,
  }
}

export function nameOf(serial: number): string {
  return `Spriglet #${serial}`
}

export function uuid(deps: Deps): string {
  const bytes = deps.randomBytes(16)
  bytes.writeUInt8((bytes.readUInt8(6) & 0x0f) | 0x40, 6)
  bytes.writeUInt8((bytes.readUInt8(8) & 0x3f) | 0x80, 8)
  return bytes.toString('hex').replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5')
}

export function unix(date: Date): number {
  return Math.floor(date.getTime() / 1000)
}

export function plusSeconds(date: Date, seconds: number): Date {
  return new Date(date.getTime() + seconds * 1000)
}
