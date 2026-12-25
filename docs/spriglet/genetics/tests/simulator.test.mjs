import assert from 'node:assert/strict'
import test from 'node:test'
import { dayPopulationPasses, populationByDay, populationWithReleases } from '../src/calendar.mjs'
import { birthMultiple, highestSafeUsage, populationMultiple } from '../src/expected.mjs'
import { loadPackage } from '../src/load.mjs'
import { Prng } from '../src/prng.mjs'
import { dealFounders, pairUp, simulatePopulation } from '../src/simulator.mjs'

const { genetics, ruleset } = loadPackage()
const run = (options) =>
  simulatePopulation({ genetics, founders: 600, breedCap: 4, usage: 0.5, generations: 10, seed: 'test', ...options })
const close = (actual, expected, tolerance, message) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${message ?? 'value'}: ${actual} is not within ${tolerance} of ${expected}`)

test('the generator matches the published xoshiro128** algorithm', () => {
  const random = new Prng([1, 2, 3, 4])
  // Checked against a separate Python implementation.
  assert.deepEqual(
    Array.from({ length: 10 }, () => random.next()),
    [11520, 0, 5927040, 70819200, 2031721883, 1637235492, 1287239034, 3734860849, 3729100597, 4258142804],
  )
  assert.throws(() => new Prng([0, 0, 0, 0]))
})

test('bounded draws stay in range and reach every value', () => {
  const random = Prng.fromText('bounds')
  const counts = new Array(7).fill(0)
  for (let i = 0; i < 70_000; i++) counts[random.below(7)]++
  assert.equal(counts.length, 7)
  for (const count of counts) close(count, 10_000, 500)
})

test('the same seed repeats exactly, and another seed does not', () => {
  const options = { detailAt: [0, 5, 10] }
  assert.deepEqual(run(options), run(options))
  assert.notDeepEqual(run(options).births, run({ ...options, seed: 'other' }).births)
})

test('the 600 launch founders carry exactly even allele copies', () => {
  const founders = ruleset.founders.launchBatch
  assert.equal(founders, 600)
  const cohort = dealFounders(genetics, founders, Prng.fromText('founders'))
  genetics.genes.forEach((gene, index) => {
    const counts = new Array(gene.order.length).fill(0)
    for (let animal = 0; animal < founders; animal++) {
      counts[cohort[animal * 12 + index * 2]]++
      counts[cohort[animal * 12 + index * 2 + 1]]++
    }
    // 1,200 copies per gene: 300 of each of four alleles, or 400 of each of three.
    assert.deepEqual(counts, gene.order.length === 4 ? [300, 300, 300, 300] : [400, 400, 400])
  })
})

test('pairing never pairs an animal with itself and never adds a breed', () => {
  const random = Prng.fromText('pairs')
  for (let round = 0; round < 2_000; round++) {
    const animals = 1 + random.below(6)
    const slots = Array.from({ length: random.below(20) }, () => random.below(animals))
    const available = new Array(animals).fill(0)
    for (const animal of slots) available[animal]++
    const parents = pairUp(Uint32Array.from(slots), random)
    assert.equal(parents.length % 2, 0)
    for (let i = 0; i < parents.length; i += 2) assert.notEqual(parents[i], parents[i + 1])
    for (const animal of parents) assert.ok(--available[animal] >= 0)
    // The most pairs possible: half the breeds, unless one animal holds most of them.
    const most = Math.max(0, ...Array.from({ length: animals }, (_, a) => slots.filter((s) => s === a).length))
    assert.ok(parents.length / 2 <= Math.min(Math.floor(slots.length / 2), slots.length - most))
  }
})

test('with every breed used, births match the exact count', () => {
  for (const breedCap of [2, 3, 4, 5, 6]) {
    const { births, populations } = run({ founders: 256, breedCap, usage: 1, generations: 5 })
    // 256 founders keep every generation even, so no breed is left without a partner.
    births.forEach((count, generation) => {
      assert.equal(count, 256 * birthMultiple(breedCap, 1, generation), `cap ${breedCap}, generation ${generation}`)
    })
    assert.equal(populations[5], births.reduce((sum, count) => sum + count, 0))
  }
})

test('average results match the exact formula at partial usage', () => {
  for (const [breedCap, usage] of [[2, 0.75], [3, 0.5], [4, 0.5], [5, 0.4], [6, 0.25]]) {
    const runs = 60
    let total = 0
    for (let i = 0; i < runs; i++) total += run({ breedCap, usage, seed: `average-${i}` }).populations[10] / 600
    const expected = populationMultiple(breedCap, usage, 10)
    close(total / runs, expected, expected * 0.03, `cap ${breedCap}, usage ${usage}`)
  }
})

test('no allele ever appears that the founders did not have', () => {
  const everyGeneration = Array.from({ length: 13 }, (_, generation) => generation)
  let runsThatLostAlleles = 0
  for (let i = 0; i < 50; i++) {
    const { details } = run({ founders: 12, generations: 12, detailAt: everyGeneration, seed: `alleles-${i}` })
    const missing = everyGeneration.map((generation) => details[generation].allelesMissing)
    assert.equal(missing[0], 0)
    for (const generation of everyGeneration.slice(1)) assert.ok(missing[generation] >= missing[generation - 1], `run ${i}`)
    if (missing.at(-1) > 0) runsThatLostAlleles++
  }
  assert.ok(runsThatLostAlleles > 0, 'some populations this small should lose alleles')
})

test('favoring recessive looks makes them more common without changing how many are born', () => {
  const average = (selection) => {
    const runs = 20
    let share = 0
    let population = 0
    for (let i = 0; i < runs; i++) {
      const result = run({ selection, seed: `selection-${i}`, detailAt: [10] })
      share += result.details[10].mostRecessiveShare[0] / runs
      population += result.populations[10] / 600 / runs
    }
    return { share, population }
  }
  const random = average('random')
  const favored = average('favor-recessive')
  close(random.share, 0.0625, 0.015, 'random share')
  assert.ok(favored.share > random.share * 2)
  close(favored.population, random.population, 1, 'population')
})

test('tiny populations stop cleanly', () => {
  assert.deepEqual(run({ founders: 1, usage: 1, generations: 3 }).births, [1, 0, 0, 0])
  assert.equal(run({ founders: 2, usage: 1, breedCap: 4, generations: 1 }).births[1], 4)
})

test('the exact formula matches hand-worked totals', () => {
  assert.equal(populationMultiple(4, 0.5, 10), 11)
  assert.equal(populationMultiple(4, 1, 10), 2047)
  assert.equal(populationMultiple(2, 1, 10), 11)
  close(populationMultiple(3, 0.5, 10), 3.8311, 0.0001)
  close(populationMultiple(3, 1, 10), 170.995, 0.001)
  assert.equal(populationMultiple(6, 1, 10), 88573)
  assert.equal(highestSafeUsage(2, 10, 11), 1)
  const safe = highestSafeUsage(4, 10, 10)
  assert.ok(populationMultiple(4, safe, 10) <= 10 && populationMultiple(4, safe + 1e-6, 10) > 10)
})

test('the calendar matches a hand-worked timeline', () => {
  const population = populationByDay({ breedCap: 2, usage: 1, maturityDays: 3, cooldownDays: 3, days: 6 })
  // Day 0: founders breed once (0.5). Day 3: founders again plus day-0 births (0.75).
  // Day 6: day-0 births again plus day-3 births (0.625).
  assert.deepEqual([...population], [1.5, 1.5, 1.5, 2.25, 2.25, 2.25, 2.875])
})

test('waiting times change the pace, never the final total', () => {
  for (const [maturityDays, cooldownDays] of [[3, 3], [7, 7], [14, 3], [3, 14], [14, 14]]) {
    const population = populationByDay({ breedCap: 3, usage: 0.5, maturityDays, cooldownDays, days: 5000 })
    close(population[5000], 4, 1e-6, `${maturityDays} and ${cooldownDays} days`)
  }
  const pace = (days) => dayPopulationPasses(10, { breedCap: 4, usage: 0.5, maturityDays: days, cooldownDays: days, days: 3650 })
  // Equal waits just stretch the same timeline: the limit is passed after 22 of them.
  assert.deepEqual([3, 7, 14].map(pace), [22 * 3, 22 * 7, 22 * 14])
  assert.equal(dayPopulationPasses(10, { breedCap: 3, usage: 0.5, maturityDays: 3, cooldownDays: 3, days: 3650 }), null)
})

test('later founder releases match a hand-worked timeline', () => {
  const options = { breedCap: 2, usage: 1, maturityDays: 3, cooldownDays: 3, days: 6 }
  const population = populationWithReleases(options, { afterLiveDays: 2, perRollingDays: 3, maxShareOfLaunchBatch: 0.1 })
  // One batch alone gives 1.5, 1.5, 1.5, 2.25, 2.25, 2.25, 2.875. Tenth-size batches start on days 2 and 5.
  const expected = [1.5, 1.5, 1.65, 2.4, 2.4, 2.625, 3.25]
  population.forEach((value, day) => close(value, expected[day], 1e-9, `day ${day}`))
})
