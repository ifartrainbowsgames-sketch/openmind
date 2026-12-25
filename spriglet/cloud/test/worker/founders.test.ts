import { beforeEach, describe, expect, test } from 'vitest'
import { founders, LOCI } from '../../src/genetics.ts'
import { DAY, expectOk, T0, uuid, World, type Json } from './harness.ts'

let world: World
let owner: string
beforeEach(() => {
  world = new World()
  owner = uuid()
})
const release = (fields: Json = {}) => world.operator('release-founders', { batch: 'pre-alpha', owner_id: owner, reason: 'start', ...fields })

test('the batch is 20 adults, ten of each sex, with every allele split evenly, and repeats from its seed', async () => {
  const { body } = expectOk(await release())
  expect(body).toMatchObject({ batch: 'pre-alpha', founder_count: 20, sex_counts: { m: 10, f: 10 }, released_at: T0 })
  expect(Object.keys(body.allele_counts)).toEqual(LOCI)
  for (const counts of Object.values(body.allele_counts as Record<string, Record<string, number>>)) {
    expect(Object.values(counts).reduce((a, b) => a + b)).toBe(40)
    expect(Math.max(...Object.values(counts)) - Math.min(...Object.values(counts))).toBeLessThanOrEqual(1)
  }
  const [{ seed }] = (await world.sql('SELECT seed FROM founder_batches')) as [Json]
  expect(body.founders.map(({ genotype, sex }: Json) => ({ genotype, sex }))).toEqual(founders(20, seed))
  expect(await world.auditTypes(body.founders[0].animal_id)).toEqual(['founder_created'])
})

test('it is minted once, even when requested in parallel', async () => {
  const replies = await Promise.all(Array.from({ length: 5 }, () => release()))
  expect(new Set(replies.map((reply) => JSON.stringify(expectOk(reply).body))).size).toBe(1)
  expect(await release({ owner_id: uuid() })).toMatchObject({ status: 409, body: { code: 'ALREADY_RELEASED' } })
  expect(await world.sql('SELECT count(*) AS n FROM animals')).toEqual([{ n: 20 }])
})

test('it is published to anyone, with exact counts and no owner or animal IDs', async () => {
  expect((await world.get('/v1/founders')).body).toEqual({ ok: true, batches: [] })
  const { allele_counts, founders: members } = expectOk(await release()).body
  const { body } = expectOk(await world.get('/v1/founders'))
  expect(body.batches).toEqual([{ batch: 'pre-alpha', approval: expect.any(String), released_at: T0, founder_count: 20, sex_counts: { m: 10, f: 10 }, allele_counts }])
  expect(JSON.stringify(body)).not.toContain(owner)
  expect(JSON.stringify(body)).not.toContain(members[0].animal_id)
})

test('no route mints a single animal or an unlisted batch', async () => {
  expect(await release({ batch: 'second' })).toMatchObject({ status: 404 })
  expect(await world.operator('founders', { owner_id: owner, genotype: {}, reason: 'x' })).toMatchObject({ status: 404 })
})

describe('a later batch', () => {
  test('waits for 90 days of live data and stays within ten percent', async () => {
    await world.founder()
    await world.sql(`INSERT INTO founder_batches (id, size, approval) VALUES ('two', 2, 'x'), ('four', 4, 'y')`)
    const refused = (reason: string) => ({ status: 422, body: { code: 'RELEASE_NOT_ALLOWED', reason } })
    world.now = T0 + 90 * DAY - 1
    expect(await release({ batch: 'two' })).toMatchObject(refused('NEEDS_90_DAYS_OF_LIVE_DATA'))
    world.now += 1
    expect(await release({ batch: 'four' })).toMatchObject(refused('OVER_10_PERCENT_IN_90_DAYS'))
    expect(expectOk(await release({ batch: 'two' })).body.founder_count).toBe(2)
  })
})
