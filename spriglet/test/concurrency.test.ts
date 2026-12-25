/**
 * Races need a real server: the in-process Postgres has a single connection, so
 * it would pass these tests without proving anything. Set
 * SPRIGLET_TEST_DATABASE_URL to run them (docs/RUNBOOK.md shows how). Each run
 * makes and drops its own database, so the one in the URL is never touched.
 */
import { Pool } from 'pg'
import { afterAll, beforeAll, describe, expect, test } from 'vitest'
import { pgDb } from '../src/db.ts'
import { migratePool } from '../src/migrate.ts'
import { expectOk, Shell, World, type Reply } from './harness.ts'

const connectionString = process.env.SPRIGLET_TEST_DATABASE_URL

describe.skipIf(!connectionString)('on a real server', () => {
  const server = new Pool({ connectionString, max: 1 })
  const databases: { name: string; pool: Pool; world: World }[] = []
  const freshWorld = async () => {
    const name = `spriglet_race_${Date.now()}_${process.pid}_${databases.length}`
    await server.query(`create database ${name}`)
    const url = new URL(connectionString as string)
    url.pathname = name
    const pool = new Pool({ connectionString: url.href, max: 20 })
    const fresh = new World(pgDb(pool))
    databases.push({ name, pool, world: fresh })
    await migratePool(pool)
    return fresh
  }
  let world: World
  beforeAll(async () => {
    world = await freshWorld()
  })
  afterAll(async () => {
    for (const { name, pool } of databases) {
      await pool.end()
      await server.query(`drop database ${name}`)
    }
    await server.end()
    // A deadlock or constraint error would land here.
    expect(databases.flatMap((database) => database.world.errors)).toEqual([])
  })

  const births = async (shell: Shell) =>
    (await world.query('select child_id from spriglet.breedings where $1 in (initiator_id, partner_id)', [shell.memory.animalId])).length
  const ok = (replies: Reply[]) => replies.filter((reply) => reply.status === 200)

  test('twenty copies of one breed request make one child', async () => {
    const [a, b] = await world.pair()
    const requestId = world.uuid()
    const replies = await Promise.all(Array.from({ length: 20 }, () => a.breed(b, requestId)))
    expect(ok(replies)).toHaveLength(20)
    expect(new Set(replies.map((reply) => reply.body.child_id)).size).toBe(1)
    expect(await births(a)).toBe(1)
    expect((await world.animal(b.memory.animalId)).breeds_used).toBe(1)
  })

  test('twenty different requests for one pair make one child', async () => {
    const [a, b] = await world.pair()
    const replies = await Promise.all(Array.from({ length: 20 }, (_, i) => (i % 2 ? a.breed(b) : b.breed(a))))
    expect(ok(replies)).toHaveLength(1)
    for (const { status, body } of replies) if (status !== 200) expect(body).toMatchObject({ code: 'NOT_ELIGIBLE', reasons: ['ON_COOLDOWN'] })
    expect(await births(a)).toBe(1)
  })

  test('overlapping pairs in every order neither deadlock nor use an animal twice', async () => {
    for (let round = 0; round < 10; round++) {
      const a = await world.founder()
      const pets = [a, await world.founder(a.owner), await world.founder(a.owner), await world.founder(a.owner)]
      await Promise.all(pets.flatMap((x) => pets.filter((y) => y !== x).map((y) => x.breed(y))))
      for (const pet of pets) expect(await births(pet)).toBeLessThanOrEqual(1)
      expect(await births(a)).toBe((await world.animal(a.memory.animalId)).breeds_used)
    }
  })

  test('ten shells racing for one token leave one bound', async () => {
    const owner = world.uuid()
    const { body } = expectOk(await world.operator('redeliver', { animal_id: await world.mint(owner), reason: 'race' }))
    const shells = Array.from({ length: 10 }, () => new Shell(world, owner))
    const replies = await Promise.all(shells.map((shell) => shell.bind(body.bind_token)))
    expect(ok(replies)).toHaveLength(1)
    for (const { status, body } of replies) if (status !== 200) expect(body.code).toBe('BIND_TOKEN_INVALID')
  })

  test('copies that wake together never both hold the lease', async () => {
    for (let round = 0; round < 10; round++) {
      const pet = await world.founder()
      const mate = await world.founder(pet.owner)
      const copies = [pet.copy(), pet.copy(), pet.copy()]
      await Promise.all(copies.map((copy) => copy.checkIn()))
      const bred = await Promise.all(copies.map((copy) => copy.breed(mate)))
      expect(ok(bred).length).toBeLessThanOrEqual(1)
      const active = await world.query(`select 1 from spriglet.instances where animal_id = $1 and status = 'active'`, [pet.memory.animalId])
      expect(active.length).toBeLessThanOrEqual(1)
    }
  })

  test('parallel releases of the launch batch mint it once', async () => {
    const world = await freshWorld()
    const request = { batch: 'launch', owner_id: world.uuid(), reason: 'race' }
    const replies = await Promise.all(Array.from({ length: 5 }, () => world.operator('release-founders', request)))
    expect(ok(replies)).toHaveLength(5)
    expect(new Set(replies.map((reply) => JSON.stringify(reply.body))).size).toBe(1)
    const [count] = await world.query(`select count(*)::int as n from spriglet.animals where founder_batch = 'launch'`)
    expect(count?.n).toBe(600)
  })

  test('later batches released at the same moment share one limit', async () => {
    const world = await freshWorld()
    await world.founder()
    world.now += 90 * 86_400
    const ids = ['a', 'b', 'c', 'd']
    for (const [i, id] of ids.entries()) await world.query('insert into spriglet.founder_batches (id, size, approval) values ($1, 40, $2)', [id, `D-90${i}`])
    const owner_id = world.uuid()
    const replies = await Promise.all(ids.map((batch) => world.operator('release-founders', { batch, owner_id, reason: 'race' })))
    expect(ok(replies)).toHaveLength(1) // 40 fits under 60; 80 does not
    for (const { status, body } of replies) if (status !== 200) expect(body).toMatchObject({ code: 'RELEASE_NOT_ALLOWED', reason: 'OVER_10_PERCENT_IN_90_DAYS' })
  })
})
