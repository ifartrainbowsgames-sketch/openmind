/**
 * Founders are minted as one whole, listed batch. Nothing here mints a single
 * animal or lets anyone choose its genes.
 */
import { randomBytes, randomUUID } from 'node:crypto'
import { audit, nameOf, type Tx } from './animals.ts'
import { Refusal } from './errors.ts'
import { founders, LOCI, look, type Genotype, type Sex } from './genetics.ts'
import { ADULT_DAYS, DAY } from './rules.ts'

const FIRST_BATCH = 'pre-alpha'

interface Batch {
  id: string
  size: number
  approval: string
  owner_id: string | null
  released_at: number | null
}

/** Mints the batch to one holding avatar. Repeating it returns the same animals. */
export function releaseFounders(tx: Tx, operator: string, { batch: id, ownerId, reason }: { batch: string; ownerId: string; reason: string }) {
  const { q, now } = tx
  const [batch] = q<Batch>('SELECT * FROM founder_batches WHERE id = ?', id)
  if (!batch) throw new Refusal('NOT_FOUND', { batch: id })
  if (batch.released_at !== null) {
    if (batch.owner_id !== ownerId) throw new Refusal('ALREADY_RELEASED')
    return receipt(tx, batch.id, batch.released_at)
  }
  const blocker = releaseBlocker(tx, batch)
  if (blocker) throw new Refusal('RELEASE_NOT_ALLOWED', { reason: blocker })

  const seed = randomBytes(32).toString('hex')
  q('UPDATE founder_batches SET seed = ?, owner_id = ?, released_at = ? WHERE id = ?', seed, ownerId, now, id)
  founders(batch.size, seed).forEach(({ genotype, sex }, index) => {
    const animalId = randomUUID()
    // Born a full, unscaled week ago: an adult whatever TIME_SCALE is, now or later.
    q(
      `INSERT INTO animals (id, origin, founder_batch, founder_number, generation, sex, genotype, born_at, cooldown_until, owner_id, status)
       VALUES (?, 'founder', ?, ?, 0, ?, ?, ?, ?, ?, 'pending_delivery')`,
      animalId,
      id,
      index + 1,
      sex,
      JSON.stringify(genotype),
      now - ADULT_DAYS * DAY,
      now,
      ownerId,
    )
    audit(tx, 'founder_created', animalId, { type: 'operator', id: operator }, { batch: id, owner_id: ownerId, reason })
  })
  return receipt(tx, id, now)
}

/** D-009's limits on every batch after the first. "Live data" starts when the first animal is bound. */
function releaseBlocker({ q, now }: Tx, batch: Batch): string | undefined {
  if (batch.id === FIRST_BATCH) return undefined
  const live = q<{ at: number | null }>(`SELECT min(at) AS at FROM audit_events WHERE type = 'bound'`)[0]?.at ?? null
  if (live === null || now < live + 90 * DAY) return 'NEEDS_90_DAYS_OF_LIVE_DATA'
  const [sizes] = q<{ recent: number; first: number }>(
    `SELECT coalesce(sum(size) FILTER (WHERE id <> ?1 AND released_at > ?2), 0) AS recent, sum(size) FILTER (WHERE id = ?1) AS first FROM founder_batches`,
    FIRST_BATCH,
    now - 90 * DAY,
  )
  return sizes && (sizes.recent + batch.size) * 10 > sizes.first ? 'OVER_10_PERCENT_IN_90_DAYS' : undefined
}

/** Every released batch with its exact allele counts, read back from what is stored. Anyone may read it. */
export function publishedFounders(tx: Tx) {
  const batches = tx.q<Batch>('SELECT * FROM founder_batches WHERE released_at IS NOT NULL ORDER BY released_at, id')
  return {
    batches: batches.map(({ id, approval, released_at }) => {
      const { founder_count, sex_counts, allele_counts } = summary(membersOf(tx, id))
      return { batch: id, approval, released_at, founder_count, sex_counts, allele_counts }
    }),
  }
}

interface Member {
  id: string
  serial: number
  sex: Sex
  genotype: Genotype
}

/** The operator's receipt: the same counts, and each founder's traits. */
function receipt(tx: Tx, batch: string, releasedAt: number) {
  const members = membersOf(tx, batch)
  return {
    batch,
    released_at: releasedAt,
    ...summary(members),
    founders: members.map(({ id, serial, sex, genotype }) => ({ animal_id: id, name: nameOf(serial), sex, look: look(genotype), genotype })),
  }
}

function membersOf({ q }: Tx, batch: string): Member[] {
  return q<Omit<Member, 'genotype'> & { genotype: string }>('SELECT id, serial, sex, genotype FROM animals WHERE founder_batch = ? ORDER BY founder_number', batch).map(
    (row) => ({ ...row, genotype: JSON.parse(row.genotype) as Genotype }),
  )
}

function summary(members: Member[]) {
  const counts: Record<string, Record<string, number>> = Object.fromEntries(LOCI.map((gene) => [gene, {}]))
  for (const { genotype } of members) {
    for (const [gene, pair] of Object.entries(genotype)) {
      const ofGene = (counts[gene] ??= {})
      for (const allele of pair) ofGene[allele] = (ofGene[allele] ?? 0) + 1
    }
  }
  const males = members.filter(({ sex }) => sex === 'm').length
  return { founder_count: members.length, sex_counts: { m: males, f: members.length - males }, allele_counts: counts }
}
