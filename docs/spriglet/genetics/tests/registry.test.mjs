import assert from 'node:assert/strict'
import test from 'node:test'
import { createGenetics } from '../src/genetics.mjs'
import { loadPackage, validateRuleset } from '../src/load.mjs'

const { registry, dominance, ruleset, genetics } = loadPackage()
const change = (value, edit) => {
  const copy = structuredClone(value)
  edit(copy)
  return copy
}

test('the registry holds the six approved genes and their 21 alleles', () => {
  const names = Object.fromEntries(registry.loci.map((locus) => [locus.id, locus.alleles.map((allele) => allele.displayName)]))
  assert.deepEqual(names, {
    BC: ['moss', 'butter', 'coral', 'pond-blue'],
    PT: ['clear', 'spots', 'bands', 'freckles'],
    ES: ['round', 'oval', 'teardrop'],
    EC: ['cocoa', 'amber', 'jade', 'midnight'],
    CR: ['petal', 'scallop', 'twin-leaf'],
    TL: ['leaf', 'heart-leaf', 'sprout'],
  })
  assert.equal(genetics.genes.reduce((looks, gene) => looks * gene.order.length, 1), 1728)
})

test('the dominance order is the one the Producer approved', () => {
  const nameOf = new Map(registry.loci.flatMap((locus) => locus.alleles.map((allele) => [allele.id, allele.displayName])))
  const order = Object.fromEntries(Object.entries(dominance.order).map(([gene, ids]) => [gene, ids.map((id) => nameOf.get(id))]))
  assert.deepEqual(order, {
    BC: ['moss', 'butter', 'coral', 'pond-blue'],
    PT: ['spots', 'clear', 'freckles', 'bands'],
    ES: ['round', 'oval', 'teardrop'],
    EC: ['cocoa', 'amber', 'jade', 'midnight'],
    CR: ['petal', 'scallop', 'twin-leaf'],
    TL: ['leaf', 'heart-leaf', 'sprout'],
  })
})

test('every crest and tail has a fixed color (D-003)', () => {
  for (const id of ['CR', 'TL']) {
    for (const allele of registry.loci.find((locus) => locus.id === id).alleles) assert.ok(allele.fixedColor, allele.id)
  }
})

test('the ruleset matches the approved decisions', () => {
  assert.deepEqual(ruleset.pairing, { sexes: false, selfPairingAllowed: false, relatedPairsAllowed: true, sameOwnerRequired: true })
  assert.deepEqual(ruleset.numeric, {
    lifetimeBreedCap: { value: 3, range: [2, 6] },
    maturityDays: { value: 7, range: [3, 14] },
    cooldownDays: { value: 7, range: [3, 14] },
  })
  assert.equal(ruleset.releaseCeiling.generation, 10)
  assert.equal(ruleset.releaseCeiling.maxPopulationMultiple, 10)
  assert.deepEqual(ruleset.founders, {
    launchBatch: 600,
    releasedAs: 'adult',
    alleleCopies: 'Split as evenly as possible within each gene',
    laterReleases: {
      afterLiveDays: 90, maxShareOfLaunchBatch: 0.1, perRollingDays: 90,
      producerApprovalRequired: true, exactAlleleCountsPublished: true,
    },
  })
})

test('Gate 2 froze every version at 1.0.0 (D-009)', () => {
  assert.deepEqual(
    [registry.registryVersion, dominance.dominanceVersion, ruleset.rulesetVersion],
    ['1.0.0', '1.0.0', '1.0.0'],
  )
})

test('a ruleset with mutations on is refused', () => {
  const refuse = (edit) => assert.throws(() => validateRuleset(change(ruleset, edit), registry, dominance), /Mutations must stay disabled/)
  refuse((copy) => { copy.mutation.enabled = true })
  refuse((copy) => { copy.mutation.ratePerAllele = 0.001 })
  refuse((copy) => { delete copy.mutation })
})

test('mismatched versions and out-of-range numbers are refused', () => {
  const refuse = (edit, message) => assert.throws(() => validateRuleset(change(ruleset, edit), registry, dominance), message)
  refuse((copy) => { copy.registryVersion = 'other' }, /registry version/)
  refuse((copy) => { copy.dominanceVersion = 'other' }, /dominance table version/)
  refuse((copy) => { copy.numeric.lifetimeBreedCap.value = 7 }, /lifetimeBreedCap/)
  refuse((copy) => { copy.numeric.cooldownDays.value = 2 }, /cooldownDays/)
  refuse((copy) => { copy.numeric.maturityDays.value = 7.5 }, /maturityDays/)
})

test('a dominance table that does not fit the registry is refused', () => {
  const refuse = (edit) => assert.throws(() => createGenetics(registry, change(dominance, edit)))
  refuse((copy) => { copy.order.BC.pop() })
  refuse((copy) => { copy.order.BC[0] = 'BC02' })
  refuse((copy) => { delete copy.order.TL })
  refuse((copy) => { copy.order.XX = [] })
  refuse((copy) => { copy.model = 'blended' })
  refuse((copy) => { copy.registryVersion = 'other' })
})
