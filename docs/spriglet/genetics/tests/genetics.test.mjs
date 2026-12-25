import assert from 'node:assert/strict'
import test from 'node:test'
import { loadPackage, readJson } from '../src/load.mjs'
import { Prng } from '../src/prng.mjs'

const { genetics } = loadPackage()
const dominanceFixture = readJson('fixtures/dominance.v1.json')
const inheritance = readJson('fixtures/inheritance.v1.json')
const crosses = readJson('fixtures/crosses.v1.json')
const recessive = inheritance.parents.allRecessive

/** Every one of the 4,096 ways to draw one allele per gene from two parents. */
function* everyDraw() {
  for (let bits = 0; bits < 4096; bits++) {
    const picks = Array.from({ length: 12 }, (_, index) => (bits >> index) & 1)
    yield { parentA: picks.slice(0, 6), parentB: picks.slice(6) }
  }
}

test('all 48 allele pairs show the hand-written allele, in either order', () => {
  let count = 0
  for (const [gene, cases] of Object.entries(dominanceFixture.cases)) {
    const pairs = new Set()
    for (const [first, second, shown] of cases) {
      assert.equal(genetics.look({ ...recessive, [gene]: [first, second] })[gene], shown, `${first}/${second}`)
      assert.equal(genetics.look({ ...recessive, [gene]: [second, first] })[gene], shown, `${second}/${first}`)
      pairs.add([first, second].sort().join())
      count++
    }
    const alleles = genetics.genes.find(({ id }) => id === gene).order.length
    assert.equal(pairs.size, (alleles * (alleles + 1)) / 2, `${gene} covers every pair`)
  }
  assert.equal(count, 48)
})

for (const birth of inheritance.births) {
  test(`${birth.id}: ${birth.description}`, () => {
    const a = inheritance.parents[birth.parentA]
    const b = inheritance.parents[birth.parentB]
    const child = genetics.inherit(a, b, { parentA: birth.picksA, parentB: birth.picksB })
    assert.deepEqual(child, birth.child)
    assert.deepEqual(genetics.look(child), birth.look)
    assert.doesNotThrow(() => genetics.auditBirth(a, b, child))
  })
}

for (const bad of inheritance.impossibleChildren) {
  test(`${bad.id}: ${bad.description}`, () => {
    const a = inheritance.parents[bad.parentA]
    const b = inheritance.parents[bad.parentB]
    const child = { ...genetics.inherit(a, b, { parentA: [0, 0, 0, 0, 0, 0], parentB: [0, 0, 0, 0, 0, 0] }), ...bad.replace }
    assert.throws(() => genetics.auditBirth(a, b, child), { code: bad.error })
  })
}

test('all 228 single-gene crosses give the calculated looks', () => {
  assert.equal(crosses.cases.length, 228)
  const none = [0, 0, 0, 0, 0, 0]
  const seen = new Set()
  for (const { gene, parentA, parentB, looksOutOf4 } of crosses.cases) {
    const index = genetics.genes.findIndex(({ id }) => id === gene)
    const counts = {}
    for (const pickA of [0, 1]) {
      for (const pickB of [0, 1]) {
        const child = genetics.inherit({ ...recessive, [gene]: parentA }, { ...recessive, [gene]: parentB }, {
          parentA: none.with(index, pickA),
          parentB: none.with(index, pickB),
        })
        const shown = genetics.look(child)[gene]
        counts[shown] = (counts[shown] ?? 0) + 1
      }
    }
    assert.deepEqual(counts, looksOutOf4, `${parentA} x ${parentB}`)
    seen.add([[...parentA].sort().join(), [...parentB].sort().join()].sort().join(' x '))
  }
  assert.equal(seen.size, 228)
})

test('three textbook crosses, worked out by hand', () => {
  const find = (a, b) => crosses.cases.find((c) => c.parentA.join() === a && c.parentB.join() === b).looksOutOf4
  assert.deepEqual(find('BC01,BC04', 'BC01,BC04'), { BC01: 3, BC04: 1 })
  assert.deepEqual(find('BC01,BC04', 'BC02,BC04'), { BC01: 2, BC02: 1, BC04: 1 })
  assert.deepEqual(find('PT02,PT03', 'PT01,PT04'), { PT02: 2, PT01: 1, PT04: 1 })
})

test('across all 4,096 draws, genes are independent and every child is possible', () => {
  const { mixedOne, mixedTwo } = inheritance.parents
  const alone = genetics.genes.map(() => new Map())
  const pairs = new Map()
  for (const picks of everyDraw()) {
    const child = genetics.inherit(mixedOne, mixedTwo, picks)
    genetics.auditBirth(mixedOne, mixedTwo, child)
    const look = Object.values(genetics.look(child))
    look.forEach((shown, gene) => {
      alone[gene].set(shown, (alone[gene].get(shown) ?? 0) + 1)
      for (let other = gene + 1; other < look.length; other++) {
        const key = `${gene}:${shown} ${other}:${look[other]}`
        pairs.set(key, (pairs.get(key) ?? 0) + 1)
      }
    })
  }
  for (const [key, count] of pairs) {
    const [one, two] = key.split(' ').map((part) => part.split(':'))
    assert.equal(count * 4096, alone[one[0]].get(one[1]) * alone[two[0]].get(two[1]), key)
  }
})

test('100,000 seeded draws are fair and independent', () => {
  const random = Prng.fromText('spriglet-fair-draws')
  const births = 100_000
  const ones = new Array(12).fill(0)
  const agree = Array.from({ length: 12 }, () => new Array(12).fill(0))
  for (let birth = 0; birth < births; birth++) {
    const bits = random.coinFlips(12)
    for (let i = 0; i < 12; i++) {
      ones[i] += (bits >> i) & 1
      for (let j = i + 1; j < 12; j++) agree[i][j] += ((bits >> i) & 1) === ((bits >> j) & 1) ? 1 : 0
    }
  }
  for (let i = 0; i < 12; i++) {
    assert.ok(Math.abs(ones[i] / births - 0.5) < 0.008, `draw ${i}`)
    for (let j = i + 1; j < 12; j++) assert.ok(Math.abs(agree[i][j] / births - 0.5) < 0.008, `draws ${i} and ${j}`)
  }
})

test('malformed picks are refused', () => {
  const zeros = [0, 0, 0, 0, 0, 0]
  for (const parentA of [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 2], [0, 0, 0, 0, 0, 0, 0]]) {
    assert.throws(() => genetics.inherit(recessive, recessive, { parentA, parentB: zeros }), /Picks must be/)
  }
})

test('an extra gene, such as an accessory, is refused', () => {
  assert.throws(() => genetics.look({ ...recessive, HAT: ['HAT01', 'HAT01'] }), { code: 'MALFORMED_GENOTYPE' })
})
