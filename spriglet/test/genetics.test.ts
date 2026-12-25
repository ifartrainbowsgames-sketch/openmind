import { describe, expect, test } from 'vitest'
import { readContractFiles, toContracts } from '../src/contracts.ts'
import { breedingBlockers, inherit, lookOf, picksFrom, type Candidate } from '../src/genetics.ts'
import { GENOTYPE, readFixture, type Json } from './harness.ts'

const { genes } = toContracts(readContractFiles())

describe("the Genetics lead's fixtures", () => {
  const { parents, births } = readFixture('inheritance.v1.json')
  test.each(births as Json[])('$id: $description', ({ parentA, parentB, picksA, picksB, child, look }) => {
    const genotype = inherit(parents[parentA], parents[parentB], { parentA: picksA, parentB: picksB }, genes)
    expect(genotype).toEqual(child)
    expect(lookOf(genotype, genes)).toEqual(look)
  })

  const dominance = Object.entries(readFixture('dominance.v1.json').cases as Record<string, string[][]>)
  test.each(dominance)('dominance table for %s, in either order', (gene, cases) => {
    for (const [first, second, shown] of cases as [string, string, string][]) {
      expect(lookOf({ ...GENOTYPE, [gene]: [first, second] }, genes)[gene]).toBe(shown)
      expect(lookOf({ ...GENOTYPE, [gene]: [second, first] }, genes)[gene]).toBe(shown)
    }
  })

  const eligibility = readFixture('eligibility.v1.json')
  test.each(eligibility.cases as Json[])('$id: $description', ({ a, b, request, codes }) => {
    const { breedCap, rulesetVersion } = eligibility.settings
    const reasons = breedingBlockers(
      { ...eligibility.animalA, ...a } as Candidate,
      { ...eligibility.animalB, ...b } as Candidate,
      { ...eligibility.request, ...request },
      { breedCap, rulesetVersion },
      eligibility.now,
    )
    expect(reasons).toEqual(codes)
  })
})

describe('the seeded draw', () => {
  test('is fixed for a given seed, so a stored birth can always be recomputed', () => {
    // Computed with sha256sum, not with this code. Changing them would make every past birth impossible to audit.
    expect(picksFrom('spriglet-golden-seed', genes)).toEqual({ parentA: [1, 0, 1, 1, 1, 1], parentB: [0, 0, 1, 0, 1, 0] })
  })

  test('is fair and independent for each parent and gene over 100,000 births (G3-11)', () => {
    const runs = 100_000
    const draws = genes.length * 2
    const ones = new Array<number>(draws).fill(0)
    const agreements = new Array<number>(draws * draws).fill(runs / 2) // only pairs of different draws are counted below
    const add = (counts: number[], at: number, value: number) => (counts[at] = (counts[at] ?? 0) + value)
    for (let i = 0; i < draws; i++) for (let j = 0; j < i; j++) agreements[i * draws + j] = 0
    for (let run = 0; run < runs; run++) {
      const { parentA, parentB } = picksFrom(`seed-${run}`, genes)
      const picks = [...parentA, ...parentB]
      for (let i = 0; i < draws; i++) {
        add(ones, i, picks[i] as number)
        for (let j = 0; j < i; j++) add(agreements, i * draws + j, picks[i] === picks[j] ? 1 : 0)
      }
    }
    // Five standard deviations. The seeds are fixed, so this cannot flake.
    const tolerance = 5 * Math.sqrt(runs / 4)
    for (const total of [...ones, ...agreements]) expect(Math.abs(total - runs / 2)).toBeLessThan(tolerance)
  })
})
