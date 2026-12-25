/** Ruleset 2.0.0-alpha.1. Pure functions: the same seed always gives the same animal, so any birth can be checked again. */
import { createHash } from 'node:crypto'
import registry from '../../contracts/genetics/alleles.v2-alpha.json' with { type: 'json' }

/** Gene ID to the two alleles; for a bred animal, [from parent A, from parent B]. */
export type Genotype = Record<string, [string, string]>
/** Gene ID to the allele that shows. */
export type Look = Record<string, string>
export type Sex = 'm' | 'f'

export const RULESET_VERSION: string = registry.registryVersion

/** Alleles are ordered from most to least dominant. */
const GENES = registry.loci.map(({ id, alleles }) => ({ id, order: alleles.map((allele) => allele.id) }))
export const LOCI: readonly string[] = GENES.map(({ id }) => id)

/** Wild frogs carry only the dominant half of each gene, and never glitter. */
const WILD_GENES = GENES.map(({ id, order }) => ({ id, order: order.slice(0, id === 'GL' ? 1 : Math.ceil(order.length / 2)) }))

export function look(g: Genotype): Look {
  return Object.fromEntries(
    GENES.map(({ id, order }) => {
      const pair = pairOf(g, id)
      return [id, order[Math.min(order.indexOf(pair[0]), order.indexOf(pair[1]))] as string]
    }),
  )
}

export function inherit(a: Genotype, b: Genotype, seed: string): { genotype: Genotype; sex: Sex } {
  checkSeed(seed)
  const genotype: Genotype = Object.fromEntries(
    LOCI.map((id) => [id, [pairOf(a, id)[bit(`${seed}:A:${id}`)], pairOf(b, id)[bit(`${seed}:B:${id}`)]]]),
  )
  return { genotype, sex: sexFrom(seed) }
}

/**
 * Males and females alternate. The girls' copies carry on where the boys' stopped,
 * so allele counts are as even as they can be within each sex and in the whole batch.
 */
export function founders(count: number, seed: string): { genotype: Genotype; sex: Sex }[] {
  checkSeed(seed)
  if (!Number.isSafeInteger(count) || count < 2 || count % 2 !== 0) throw new Error('A founder batch needs an even number of at least 2')
  const pools = GENES.map(({ id, order }) => {
    const copies = Array.from({ length: count * 2 }, (_, copy) => ({
      allele: order[copy % order.length] as string,
      place: digest(`${seed}:F:${id}:${copy}`).toString('hex'),
    }))
    const shuffled = (from: number) =>
      copies
        .slice(from, from + count)
        .sort((x, y) => (x.place < y.place ? -1 : 1))
        .map(({ allele }) => allele)
    return { id, m: shuffled(0), f: shuffled(count) }
  })
  return Array.from({ length: count }, (_, n) => {
    const sex: Sex = n % 2 === 0 ? 'm' : 'f'
    const at = Math.floor(n / 2) * 2
    return { genotype: Object.fromEntries(pools.map((pool) => [pool.id, pool[sex].slice(at, at + 2) as [string, string]])), sex }
  })
}

export function wild(seed: string): { genotype: Genotype; sex: Sex } {
  checkSeed(seed)
  // 32 bits per draw keeps the bias of a three-way split below one in a billion.
  const draw = (id: string, order: string[], copy: number) => order[digest(`${seed}:W:${id}:${copy}`).readUInt32BE(0) % order.length] as string
  return { genotype: Object.fromEntries(WILD_GENES.map(({ id, order }) => [id, [draw(id, order, 0), draw(id, order, 1)]])), sex: sexFrom(seed) }
}

function digest(text: string): Buffer {
  return createHash('sha256').update(text).digest()
}

function bit(text: string): 0 | 1 {
  return (digest(text).readUInt8(0) & 1) as 0 | 1
}

function sexFrom(seed: string): Sex {
  return bit(`${seed}:SEX`) === 0 ? 'm' : 'f'
}

function pairOf(g: Genotype, id: string): [string, string] {
  const pair = g[id]
  const order = GENES.find((gene) => gene.id === id)?.order
  if (pair?.length !== 2 || !pair.every((allele) => order?.includes(allele))) throw new Error(`Genotype has no usable alleles for ${id}`)
  return pair
}

/** Hashes are of the text, so uppercase hex would silently give a different animal. */
function checkSeed(seed: string): void {
  if (!/^[0-9a-f]{64}$/.test(seed)) throw new Error('A seed is 32 bytes as lowercase hex')
}
