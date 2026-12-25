import assert from 'node:assert/strict'
import test from 'node:test'
import { breedingBlockers } from '../src/eligibility.mjs'
import { loadPackage, readJson, settingsFrom } from '../src/load.mjs'
import { ReferenceLedger } from '../src/reference-ledger.mjs'

const { genetics, ruleset } = loadPackage()
const eligibility = readJson('fixtures/eligibility.v1.json')
const transactions = readJson('fixtures/transactions.v1.json')
const { heroCarrier } = readJson('fixtures/inheritance.v1.json').parents

test('the fixtures use the frozen limits', () => {
  const { rulesetVersion: _, ...frozen } = settingsFrom(ruleset)
  for (const { rulesetVersion: __, ...limits } of [eligibility.settings, transactions.settings]) assert.deepEqual(limits, frozen)
})

for (const { id, description, a, b, request, codes } of eligibility.cases) {
  test(`${id}: ${description}`, () => {
    const animalA = { ...eligibility.animalA, ...a }
    const animalB = { ...eligibility.animalB, ...b }
    const asked = { ...eligibility.request, ...request }
    assert.deepEqual(breedingBlockers(animalA, animalB, asked, eligibility.settings, eligibility.now), codes)
    if (!request) {
      const swapped = breedingBlockers(animalB, animalA, asked, eligibility.settings, eligibility.now)
      assert.deepEqual(swapped, codes, 'the order of the parents does not matter')
    }
  })
}

function newLedger() {
  const state = { draws: 0, failNext: false }
  const ledger = new ReferenceLedger({
    genetics,
    settings: transactions.settings,
    drawPicks: () => {
      if (state.failNext) {
        state.failNext = false
        throw new Error('The draw failed.')
      }
      state.draws++
      return { parentA: [0, 0, 0, 0, 0, 0], parentB: [1, 1, 1, 1, 1, 1] }
    },
  })
  for (const founder of transactions.founders) ledger.addFounder({ ...founder, genotype: heroCarrier })
  return { ledger, state }
}

const request = (step) => ({
  requestId: step.request, parentA: step.pair[0], parentB: step.pair[1], ownerId: step.by, rulesetVersion: 'fixture-ruleset',
})

const operations = {
  breed({ ledger }, step) {
    const run = () => ledger.breed(request(step), step.at)
    if (step.expect.throws) return assert.throws(run)
    const expected = step.expect.born
      ? { status: 'born', childId: step.expect.born, replayed: step.expect.replayed ?? false }
      : { status: 'rejected', codes: step.expect.rejected }
    assert.deepEqual(run(), expected)
  },
  birthsOf: ({ ledger }, step) => assert.deepEqual(ledger.birthsOf(step.parent), step.expect),
  transfer: ({ ledger }, step) => ledger.transfer(step.animal, step.to),
  freeze: ({ ledger }, step) => ledger.setFrozen(step.animal, true),
  unfreeze: ({ ledger }, step) => ledger.setFrozen(step.animal, false),
  backend: ({ ledger }, step) => ledger.setAvailable(step.up),
  failNextDraw: ({ state }) => { state.failNext = true },
}

for (const { id, description, steps, final } of transactions.scenarios) {
  test(`${id}: ${description}`, () => {
    const run = newLedger()
    for (const step of steps) operations[step.op](run, step)
    assert.equal(run.ledger.birthCount, final.births)
    assert.equal(run.state.draws, final.draws)
    for (const [animal, used] of Object.entries(final.breedsUsed)) {
      assert.equal(run.ledger.inspect(animal).breedsUsed, used, `${animal} breeds used`)
    }
    for (const [animal, owner] of Object.entries(final.owners ?? {})) {
      assert.equal(run.ledger.inspect(animal).ownerId, owner, `${animal} owner`)
    }
  })
}

test('an unknown animal cannot breed, and an unknown allele cannot enter the ledger', () => {
  const { ledger } = newLedger()
  const step = { request: 'r1', pair: ['f1', 'missing'], by: 'owner-1' }
  assert.deepEqual(ledger.breed(request(step), 0), { status: 'rejected', codes: ['UNKNOWN_ANIMAL'] })
  const genotype = { ...heroCarrier, BC: ['BC01', 'BC09'] }
  assert.throws(() => ledger.addFounder({ id: 'f9', ownerId: 'owner-1', genotype }), { code: 'UNKNOWN_ALLELE' })
})
