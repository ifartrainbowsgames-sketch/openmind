import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import test from 'node:test'
import { readJson } from '../src/load.mjs'
import { runReplicates } from '../src/replicates.mjs'
import { generatedFiles } from '../src/report.mjs'

const text = (url) => readFileSync(url, 'utf8').replaceAll('\r\n', '\n')
const inPackage = (path) => new URL(`../${path}`, import.meta.url)

test('every generated file matches a fresh run', async () => {
  for (const [path, content] of Object.entries(await generatedFiles())) {
    assert.ok(text(inPackage(path)) === content, `${path} is out of date. Run "npm run generate".`)
  }
})

test('the number of threads does not change the results', async () => {
  const jobs = [3, 4].map((breedCap) => ({
    options: { founders: 60, breedCap, usage: 0.5, generations: 6, detailAt: [6] },
    seeds: Array.from({ length: 25 }, (_, index) => `threads-${breedCap}-${index}`),
  }))
  assert.deepEqual(await runReplicates(jobs, 1), await runReplicates(jobs, 5))
})

test('the results cover every approved value and report the worst case', () => {
  const results = readJson('reports/simulation-results.json')
  assert.equal(results.mutationsEnabled, false)
  for (const cap of [2, 3, 4, 5, 6]) {
    const worst = results.population.find((entry) => entry.breedCap === cap && entry.scenario === 'worst')
    assert.ok(worst.populationMultiple[10].calculated > 0, `cap ${cap}`)
  }
  const rows = text(inPackage('reports/calendar-grid.csv')).trim().split('\n').slice(1).map((line) => line.split(',').map(Number))
  assert.equal(rows.length, 5 * 4 * 12 * 12)
  for (const column of [2, 3]) {
    assert.deepEqual([...new Set(rows.map((row) => row[column]))], [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14])
  }
})

// The service in spriglet/ keeps its own copies of these files. Both must say the same thing.
const service = new URL('../../../../spriglet/', import.meta.url)
const shared = {
  'registry/alleles.v1.json': 'contracts/genetics/alleles.v1.json',
  'registry/dominance.v1.json': 'contracts/genetics/dominance.v1.json',
  'rules/ruleset.v1.json': 'contracts/genetics/ruleset.v1.json',
  'fixtures/dominance.v1.json': 'test/fixtures/dominance.v1.json',
  'fixtures/inheritance.v1.json': 'test/fixtures/inheritance.v1.json',
  'fixtures/eligibility.v1.json': 'test/fixtures/eligibility.v1.json',
  'fixtures/transactions.v1.json': 'test/fixtures/transactions.v1.json',
}
for (const [ours, theirs] of Object.entries(shared)) {
  const copy = new URL(theirs, service)
  test(`${ours} matches the service's copy`, { skip: !existsSync(copy) && 'the service has no copy here' }, () => {
    assert.deepEqual(JSON.parse(text(copy)), readJson(ours))
  })
}
