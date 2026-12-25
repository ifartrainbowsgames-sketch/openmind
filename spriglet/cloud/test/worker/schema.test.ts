import { runInDurableObject } from 'cloudflare:test'
import { beforeEach, describe, expect, test } from 'vitest'
import { MIGRATIONS, migrate } from '../../src/schema.ts'
import { env, expectOk, uuid, World } from './harness.ts'

/** The last line of defence: what the database refuses even if the service has a bug. */
let world: World
let ids: { a: string; b: string; child: string }
beforeEach(async () => {
  world = new World()
  const [a, b] = await world.pair()
  ids = { a: a.memory.animalId, b: b.memory.animalId, child: expectOk(await a.breed(b)).body.child_id }
})

/** Runs inside the object and returns the message, because a rejected call would also end the object. */
const refusal = (sql: string, ...params: (string | number | null)[]) =>
  runInDurableObject(env.GRID.get(env.GRID.idFromName(world.grid)), (_, state) => {
    try {
      state.storage.sql.exec(sql, ...params).toArray()
      return 'accepted'
    } catch (error) {
      return String(error)
    }
  })

describe('the database refuses to', () => {
  test.each([
    ['edit an audit event', `UPDATE audit_events SET type = 'x' WHERE subject_id = ?`, 'append-only'],
    ['delete an audit event', 'DELETE FROM audit_events WHERE subject_id = ?', 'append-only'],
    ['delete an animal', 'DELETE FROM animals WHERE id = ?', 'append-only'],
    ['change a gene', `UPDATE animals SET genotype = '{}' WHERE id = ?`, 'immutable'],
    ['change the sex', `UPDATE animals SET sex = CASE sex WHEN 'm' THEN 'f' ELSE 'm' END WHERE id = ?`, 'immutable'],
    ['change a birthday', 'UPDATE animals SET born_at = born_at - 1 WHERE id = ?', 'immutable'],
    ['give back a used breed', 'UPDATE animals SET breeds_used = breeds_used - 1 WHERE id = ?', 'never go down'],
    ['rewind an epoch', 'UPDATE animals SET epoch = epoch - 1 WHERE id = ?', 'never go down'],
    ['exceed the breed limit', 'UPDATE animals SET breeds_used = 4 WHERE id = ?', 'CHECK'],
  ])('%s', async (_, sql, message) => {
    expect(await refusal(sql, ids.a)).toContain(message)
  })

  test('store a second active object for one animal', async () => {
    const sql = `INSERT INTO instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at) VALUES (?, ?, 9, 9, 'active', 'o', 'R', 0, 0)`
    expect(await refusal(sql, ids.a, uuid())).toContain('UNIQUE')
  })

  test('give a child an allele its parent does not have, or two parents of one sex', async () => {
    const insert = `INSERT INTO animals (id, origin, parent_a_id, parent_b_id, generation, sex, genotype, born_at, cooldown_until, owner_id, status)
                    VALUES (?, 'bred', ?, ?, 1, 'm', ?, 0, 0, 'o', 'pending_delivery')`
    const genotype = JSON.parse((await world.animal(ids.child)).genotype)
    const forged = JSON.stringify({ ...genotype, BC: ['BC99', genotype.BC[1]] })
    expect(await refusal(insert, uuid(), ids.a, ids.b, forged)).toContain('not contributed by a parent')
    expect(await refusal(insert, uuid(), ids.a, await world.founderId('m'), JSON.stringify(genotype))).toContain('one male and one female')
    expect(await refusal(insert, uuid(), ids.a, ids.b, JSON.stringify(genotype))).toBe('accepted')
  })

  test('mint a 21st founder, re-release the batch, or point at a missing animal', async () => {
    const founder = `INSERT INTO animals (id, origin, founder_batch, founder_number, generation, sex, genotype, born_at, cooldown_until, owner_id, status)
                     VALUES ('x', 'founder', 'pre-alpha', 21, 0, 'm', '{}', 0, 0, 'o', 'pending_delivery')`
    expect(await refusal(founder)).toContain('no such place')
    expect(await refusal('UPDATE founder_batches SET released_at = NULL, seed = NULL, owner_id = NULL')).toContain('never changes')
    expect(await refusal(`INSERT INTO bind_tokens (token_hash, animal_id, status, issued_at, expires_at) VALUES ('h', 'nobody', 'open', 0, 0)`)).toContain('FOREIGN KEY')
  })

  test('record a third frog in one week, or a fourth bug or coin in one day', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    expect(await spot.catchAll(avatar)).toHaveLength(8)
    const period = async (got: string) => (await world.sql('SELECT period FROM catches WHERE got = ?', got))[0]!.period
    for (const [got, last] of [['frog', 2], ['bug', 3], ['coin', 3]] as const) {
      const what = { frog: [ids.a, 's', null, 0], bug: [null, null, 'worm', 0], coin: [null, null, null, 5] }[got]
      const sql = 'INSERT INTO catches (spot_id, request_id, avatar_id, got, period, slot, animal_id, seed, item_code, coins, caught_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)'
      expect(await refusal(sql, spot.memory.spotId, uuid(), avatar, got, await period(got), last + 1, ...what)).toContain('CHECK')
      expect(await refusal(sql, spot.memory.spotId, uuid(), avatar, got, await period(got), last, ...what)).toContain('UNIQUE')
    }
  })

  test('take coins that are not there, or give a prize without a price', async () => {
    const [machine, avatar] = [await world.spot(), uuid()]
    const game = (who: string, number: number, price: number) =>
      refusal(`INSERT INTO games (machine_id, request_id, avatar_id, number, hit, price, refund, kind, item_code, played_at) VALUES (?, ?, ?, ?, 1, ?, 0, 'food', 'soup', 0)`, machine.memory.spotId, uuid(), who, number, price)
    expect(await game(avatar, 1, 3)).toContain('not enough coins')
    await world.coins(avatar, 5)
    expect(await game(avatar, 1, 0)).toContain('CHECK')
    expect(await game(avatar, 1, 3)).toBe('accepted')
    expect(await game(avatar, 1, 1)).toContain('UNIQUE')
    expect(await game(avatar, 2, 3)).toContain('not enough coins')
    expect(await world.sql('SELECT coins FROM purses WHERE avatar_id = ?', avatar)).toEqual([{ coins: 2 }])
    expect(await refusal('UPDATE purses SET coins = -1 WHERE avatar_id = ?', avatar)).toContain('CHECK')
  })

  test('give anything but one home per avatar for free, or sell without coins', async () => {
    const [shop, avatar] = [await world.spot(), uuid()]
    const buy = (item: string, price: number) => refusal('INSERT INTO purchases (shop_id, request_id, avatar_id, item_code, price, bought_at) VALUES (?, ?, ?, ?, ?, 0)', shop.memory.spotId, uuid(), avatar, item, price)
    expect(await buy('soup', 0)).toContain('CHECK')
    expect(await buy('soup', -5)).toContain('CHECK')
    expect(await buy('home', 0)).toBe('accepted')
    expect(await buy('home', 0)).toContain('no free home left')
    expect(await buy('home', 300)).toContain('not enough coins')
  })
})

test('migrations apply once, and a failing one leaves nothing behind', async () => {
  const result = await runInDurableObject(env.GRID.get(env.GRID.idFromName(world.grid)), (_, { storage }) => {
    migrate(storage)
    let error = ''
    try {
      migrate(storage, [...MIGRATIONS, 'CREATE TABLE half_done (id INTEGER); SELECT nonsense;'])
    } catch (thrown) {
      error = String(thrown)
    }
    return {
      error,
      versions: storage.sql.exec('SELECT version FROM schema_migrations').toArray(),
      leftovers: storage.sql.exec(`SELECT 1 FROM sqlite_master WHERE name = 'half_done'`).toArray(),
    }
  })
  expect(result).toEqual({ error: expect.stringContaining('nonsense'), versions: MIGRATIONS.map((_, i) => ({ version: i + 1 })), leftovers: [] })
})
