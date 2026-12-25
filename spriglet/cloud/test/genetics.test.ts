import { createHash } from 'node:crypto'
import { describe, expect, it } from 'vitest'
import registry from '../../contracts/genetics/alleles.v2-alpha.json' with { type: 'json' }
import { founders, inherit, LOCI, look, RULESET_VERSION, wild, type Genotype } from '../src/genetics.ts'

const GENES = registry.loci.map(({ id, alleles }) => ({ id, order: alleles.map((allele) => allele.id) }))
/** Fixed seeds, so the frequency checks give the same numbers on every run. */
const seedOf = (label: string) => createHash('sha256').update(label).digest('hex')
const plain = (): Genotype => Object.fromEntries(GENES.map(({ id, order }) => [id, [order[0], order[0]] as [string, string]]))
const everyGene = (pair: [number, number]): Genotype => Object.fromEntries(LOCI.map((id) => [id, [`${id}0${pair[0]}`, `${id}0${pair[1]}`]]))

function countsOf(animals: { genotype: Genotype }[], id: string, order: string[]): number[] {
  const copies = animals.flatMap(({ genotype }) => genotype[id] as [string, string])
  return order.map((allele) => copies.filter((copy) => copy === allele).length)
}

describe('registry', () => {
  it('has the ten genes of the ruleset in order', () => {
    expect(RULESET_VERSION).toBe('2.0.0-alpha.1')
    expect(LOCI).toEqual(['BC', 'BL', 'PT', 'ES', 'EC', 'PU', 'FT', 'TL', 'GL', 'VO'])
  })
})

describe('look', () => {
  // IDs are numbered in dominance order, so the lower number has to show.
  const pairs = GENES.flatMap(({ id, order }) => order.flatMap((a) => order.map((b) => [id, a, b] as const)))

  it('covers every ordered pair', () => expect(pairs).toHaveLength(8 * 8 * 3 + 4 * 4 * 4 + 3 * 3 * 2 + 6 * 6))

  it.each(pairs)('%s: %s with %s shows the dominant one', (id, a, b) => {
    const expected = Number(a.slice(2)) < Number(b.slice(2)) ? a : b
    const shown = look({ ...plain(), [id]: [a, b] })
    expect(shown[id]).toBe(expected)
    expect(Object.keys(shown)).toEqual([...LOCI])
  })

  it('refuses a missing gene and an unknown allele', () => {
    const { BC: _, ...missing } = plain()
    expect(() => look(missing)).toThrow('BC')
    expect(() => look({ ...plain(), PT: ['PT01', 'PT99'] })).toThrow('PT')
  })
})

describe('inherit', () => {
  /**
   * Computed outside this code, one digit per gene in registry order:
   *   printf '%s' "$seed:A:BC" | sha256sum   -> first byte, lowest bit
   * and the same for "$seed:B:BC" and "$seed:SEX".
   */
  const golden = [
    ['0'.repeat(64), '1010010011', '0101011100', 'm'],
    ['000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f', '1011011100', '1101100100', 'm'],
    ['f'.repeat(64), '1000011110', '0101111100', 'm'],
    [`${'0'.repeat(63)}1`, '0000110100', '0111111000', 'm'],
    ['a'.repeat(64), '0101010001', '0101111001', 'f'],
    ['5'.repeat(64), '1010001010', '0000101001', 'f'],
  ] as const

  it.each(golden)('matches the sha256sum vector for %s', (seed, fromA, fromB, sex) => {
    // No gene has the same allele in one parent twice, so the child shows which copy was picked.
    const child = inherit(everyGene([1, 2]), everyGene([3, 1]), seed)
    const expected = Object.fromEntries(LOCI.map((id, n) => [id, [`${id}0${fromA[n] === '0' ? 1 : 2}`, `${id}0${fromB[n] === '0' ? 3 : 1}`]]))
    expect(child).toEqual({ genotype: expected, sex })
  })

  it('leaves the parents unchanged and repeats exactly', () => {
    const a = everyGene([1, 2])
    const b = everyGene([3, 1])
    const seed = seedOf('repeat')
    expect(inherit(a, b, seed)).toEqual(inherit(a, b, seed))
    expect([a, b]).toEqual([everyGene([1, 2]), everyGene([3, 1])])
  })

  it('passes each copy on half the time, independently, and gives both sexes evenly', () => {
    const births = 4000
    const children = Array.from({ length: births }, (_, n) => inherit(everyGene([1, 2]), everyGene([1, 2]), seedOf(`birth:${n}`)))
    // Four standard deviations of a fair coin over 4000 births is 3.2%.
    const fair = (count: number, chance = 0.5) => expect(Math.abs(count / births - chance)).toBeLessThan(0.032)
    fair(children.filter(({ sex }) => sex === 'f').length)
    for (const id of LOCI) {
      const second = (child: (typeof children)[number], side: 0 | 1) => child.genotype[id]?.[side] === `${id}02`
      fair(children.filter((child) => second(child, 0)).length)
      fair(children.filter((child) => second(child, 1)).length)
      fair(children.filter((child) => second(child, 0) && second(child, 1)).length, 0.25)
      fair(children.filter((child) => second(child, 0) && child.sex === 'f').length, 0.25)
    }
  })

  it.each(['', 'seed', 'A'.repeat(64), '0'.repeat(63)])('refuses the seed "%s"', (seed) => {
    expect(() => inherit(plain(), plain(), seed)).toThrow('seed')
    expect(() => wild(seed)).toThrow('seed')
    expect(() => founders(2, seed)).toThrow('seed')
  })
})

describe('founders', () => {
  it.each([2, 14, 20, 600])('a batch of %i is balanced by sex and by allele', (count) => {
    const batch = founders(count, seedOf('batch'))
    const boys = batch.filter(({ sex }) => sex === 'm')
    const girls = batch.filter(({ sex }) => sex === 'f')
    expect([boys.length, girls.length]).toEqual([count / 2, count / 2])
    for (const { id, order } of GENES)
      for (const [group, copies] of [[boys, count], [girls, count], [batch, count * 2]] as const) {
        const counts = countsOf(group, id, order)
        expect(counts.reduce((sum, n) => sum + n, 0)).toBe(copies)
        expect(Math.max(...counts) - Math.min(...counts)).toBeLessThanOrEqual(1)
      }
  })

  it('repeats for the same seed and differs for another', () => {
    expect(founders(20, seedOf('one'))).toEqual(founders(20, seedOf('one')))
    expect(founders(20, seedOf('one'))).not.toEqual(founders(20, seedOf('two')))
  })

  it.each([0, 1, 21, -2, 2.5, Number.NaN])('refuses a batch of %d', (count) => expect(() => founders(count, seedOf('x'))).toThrow('even number'))
})

describe('wild', () => {
  const pool: Record<string, number> = { BC: 4, BL: 2, PT: 4, ES: 2, EC: 4, PU: 2, FT: 2, TL: 3, GL: 1, VO: 2 }

  it('matches a vector computed with sha256sum', () => {
    // First 4 bytes of sha256("$seed:W:BC:0") modulo the pool size, plus 1, and so on.
    const numbers = [[2, 2], [2, 2], [1, 1], [2, 1], [4, 4], [2, 1], [2, 2], [1, 1], [1, 1], [1, 1]]
    expect(wild('000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f')).toEqual({
      genotype: Object.fromEntries(LOCI.map((id, n) => [id, numbers[n]?.map((number) => `${id}0${number}`)])),
      sex: 'm',
    })
  })

  it('draws evenly from the dominant half only, never glitters, and gives both sexes evenly', () => {
    const count = 4000
    const caught = Array.from({ length: count }, (_, n) => wild(seedOf(`wild:${n}`)))
    expect(Math.abs(caught.filter(({ sex }) => sex === 'f').length / count - 0.5)).toBeLessThan(0.032)
    for (const { id, order } of GENES) {
      const size = pool[id] as number
      const counts = countsOf(caught, id, order)
      expect(counts.slice(size).every((n) => n === 0)).toBe(true)
      for (const n of counts.slice(0, size)) expect(Math.abs(n / (count * 2) - 1 / size)).toBeLessThan(0.024)
    }
    expect(caught.every(({ genotype }) => look(genotype).GL === 'GL01')).toBe(true)
  })
})
