/**
 * Founders are minted as one whole, approved batch (D-009). Nothing here mints a
 * single animal or lets anyone choose its genes, and a batch the database does not
 * list cannot be released. The database also holds the limits on later batches.
 */
import { insertGenes, nameOf, unix, uuid, type Deps } from './animals.ts'
import type { Contracts } from './contracts.ts'
import type { Query } from './db.ts'
import { Refusal } from './errors.ts'
import { lookOf, type Genotype } from './genetics.ts'
import { sha256Hex } from './signing.ts'

interface Founder {
  /** From 1 to the batch size. */
  number: number
  genotype: Genotype
}

interface Batch {
  id: string
  size: number
  owner_id: string | null
  released_at: Date | null
}

/**
 * Each gene's allele copies are split as evenly as they can be, then shuffled. The
 * seed is stored with the batch, so anyone holding it can repeat the deal.
 */
export function dealFounders(seed: string, size: number, genes: Contracts['genes']): Genotype[] {
  const pools = genes.map(({ id, order }) =>
    Array.from({ length: size * 2 }, (_, copy) => ({ allele: order[copy % order.length] as string, place: sha256Hex(`${seed}:${id}:${copy}`) }))
      .sort((a, b) => (a.place < b.place ? -1 : 1))
      .map(({ allele }) => allele),
  )
  return Array.from({ length: size }, (_, n) =>
    Object.fromEntries(genes.map(({ id }, gene) => [id, pools[gene]?.slice(n * 2, n * 2 + 2) as [string, string]])),
  )
}

/** Mints the batch to one holding avatar. Repeating it returns the same animals. */
export async function releaseFounders(deps: Deps, operator: string, { batch: id, ownerId, reason }: { batch: string; ownerId: string; reason: string }) {
  return deps.db.tx(async (q) => {
    // Every release locks the launch batch, so releases take turns.
    const batches = await q<Batch>(`select * from spriglet.founder_batches where id in ($1, 'launch') order by id for update`, [id])
    const batch = batches.find((row) => row.id === id)
    if (!batch) throw new Refusal('NOT_FOUND', { batch: id })
    if (batch.released_at) {
      if (batch.owner_id !== ownerId) throw new Refusal('ALREADY_RELEASED')
      return released(deps, q, batch.id, batch.released_at)
    }
    const now = deps.now()
    const [check] = await q<{ blocker: string | null }>('select spriglet.founder_release_blocker($1, $2) as blocker', [id, now])
    if (check?.blocker) throw new Refusal('RELEASE_NOT_ALLOWED', { reason: check.blocker })
    const seed = deps.randomBytes(32).toString('hex')
    await q('update spriglet.founder_batches set seed = $2, owner_id = $3, released_at = $4 where id = $1', [id, seed, ownerId, now])
    const founders = dealFounders(seed, batch.size, deps.contracts.genes).map((genotype, index) => ({ number: index + 1, genotype }))
    await insertFounders(deps, q, { batch: id, ownerId, founders, operator, reason })
    return released(deps, q, id, now)
  })
}

/** Founders are born adult and follow the same limits as every other animal. */
export async function insertFounders(
  deps: Deps,
  q: Query,
  { batch, ownerId, founders, operator, reason }: { batch: string; ownerId: string; founders: Founder[]; operator: string; reason: string },
): Promise<string[]> {
  const animals = founders.map((founder) => ({ id: uuid(deps), ...founder }))
  const list = JSON.stringify(animals)
  await q(
    `insert into spriglet.animals
       (id, origin, founder_batch, founder_number, generation, born_at, matures_at, cooldown_until, owner_id, status)
     select id, 'founder', $2, number, 0, $3, $3, $3, $4, 'pending_delivery'
     from jsonb_to_recordset($1::text::jsonb) as t (id uuid, number integer) order by number`,
    [list, batch, deps.now(), ownerId],
  )
  await insertGenes(q, animals)
  await q(
    `insert into spriglet.audit_events (at, type, animal_id, actor_type, actor_id, detail)
     select $2, 'founder_created', id, 'operator', $3, $4::text::jsonb from jsonb_to_recordset($1::text::jsonb) as t (id uuid, number integer) order by number`,
    [list, deps.now(), operator, JSON.stringify({ batch, owner_id: ownerId, reason })],
  )
  return animals.map((animal) => animal.id)
}

/**
 * What D-005 and D-009 require us to publish: every released batch with its exact
 * allele counts, read back from what is stored. Anyone may read it.
 */
export async function publishedFounders(deps: Deps) {
  const rows = await deps.db.tx((q) =>
    q<{ id: string; approval: string; released_at: Date; size: number; gene: string; allele: string; copies: number }>(
      `select b.id, b.approval, b.released_at, b.size, g.gene, v.allele, count(*)::int as copies
       from spriglet.founder_batches b
       join spriglet.animals a on a.founder_batch = b.id
       join spriglet.animal_genes g on g.animal_id = a.id
       cross join lateral (values (g.allele_a), (g.allele_b)) as v (allele)
       group by b.id, g.gene, v.allele order by b.released_at, b.id, g.gene, v.allele`,
    ),
  )
  const batches = new Map<string, { batch: string; approval: string; released_at: number; founder_count: number; allele_counts: Record<string, Record<string, number>> }>()
  for (const { id, approval, released_at, size, gene, allele, copies } of rows) {
    const batch = batches.get(id) ?? { batch: id, approval, released_at: unix(released_at), founder_count: size, allele_counts: {} }
    batch.allele_counts[gene] = { ...batch.allele_counts[gene], [allele]: copies }
    batches.set(id, batch)
  }
  return { batches: [...batches.values()] }
}

/** The operator's receipt: the same counts, and each founder's traits. */
async function released(deps: Deps, q: Query, batch: string, releasedAt: Date) {
  const { genes } = deps.contracts
  const rows = await q<{ id: string; serial: number; gene: string; allele_a: string; allele_b: string }>(
    `select a.id, a.serial, g.gene, g.allele_a, g.allele_b
     from spriglet.animals a join spriglet.animal_genes g on g.animal_id = a.id
     where a.founder_batch = $1 order by a.founder_number`,
    [batch],
  )
  const founders = new Map<string, { serial: number; genotype: Genotype }>()
  const counts: Record<string, Record<string, number>> = Object.fromEntries(
    genes.map(({ id, order }) => [id, Object.fromEntries(order.map((allele) => [allele, 0]))]),
  )
  for (const { id, serial, gene, allele_a, allele_b } of rows) {
    const founder = founders.get(id) ?? { serial, genotype: {} }
    founder.genotype[gene] = [allele_a, allele_b]
    founders.set(id, founder)
    const geneCounts = counts[gene] as Record<string, number>
    for (const allele of [allele_a, allele_b]) geneCounts[allele] = (geneCounts[allele] ?? 0) + 1
  }
  return {
    batch,
    released_at: unix(releasedAt),
    founder_count: founders.size,
    allele_counts: counts,
    founders: [...founders].map(([id, { serial, genotype }]) => ({ animal_id: id, name: nameOf(serial), look: lookOf(genotype, genes), genotype })),
  }
}
