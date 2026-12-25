import { beforeEach, describe, expect, test } from 'vitest'
import { SHOP } from '../../src/rules.ts'
import { expectOk, ok, uuid, World, type Spot } from './harness.ts'

let world: World
let shop: Spot
let avatar: string
beforeEach(async () => {
  world = new World()
  ;[shop, avatar] = [await world.spot(), uuid()]
})
const balance = async () => expectOk(await shop.shopQuota(avatar)).body.coins
const noCoins = (coins: number, price: number) => ({ status: 422, body: { ok: false, code: 'NO_COINS', coins, price } })
const PRICES = { home: 300, jar_cricket: 20, jar_worm: 20, soup: 10, strawberry_hat: 20, garden_hat: 20, propeller_cap: 50, ducky_hat: 50, wizard_hat: 50, sheriff_hat: 50 }

describe('the coin shop', () => {
  test('shows the saved coins, every price, and whether the first home is still free', async () => {
    expect(expectOk(await shop.shopQuota(avatar)).body).toEqual({ ok: true, coins: 0, free_home: true, prices: { ...PRICES, home: 0 } })
    expectOk(await shop.buy(avatar, 'home'))
    await world.coins(avatar, 7)
    expect(expectOk(await shop.shopQuota(avatar)).body).toEqual({ ok: true, coins: 7, free_home: false, prices: PRICES })
  })

  test('takes exactly the price of each thing, and nothing if one coin is missing', async () => {
    expectOk(await shop.buy(avatar, 'home'))
    for (const [item, price] of Object.entries(PRICES)) {
      await world.coins(avatar, price - 1)
      expect(await shop.buy(avatar, item)).toMatchObject(noCoins(price - 1, price))
      expect(await balance()).toBe(price - 1)
      await world.coins(avatar, price)
      expect(expectOk(await shop.buy(avatar, item)).body).toEqual({ ok: true, kind: SHOP[item]!.kind, item_code: item, coins: 0 })
    }
  })

  test('a frog accepts all food and clothes it sells', async () => {
    const pet = await world.founder()
    for (const [item, { kind }] of Object.entries(SHOP)) if (kind === 'food' || kind === 'wear') expectOk(await pet.gift(kind, item))
  })

  test.each(['frog', 'worm', 'Home', '', 'toString', '__proto__', undefined])('does not know %j', async (item) => {
    await world.coins(avatar, 1000)
    expect(await shop.signed('/v1/shop/buy', { avatar_id: avatar, request_id: uuid(), item_code: item })).toMatchObject({ status: 400, body: { code: 'BAD_REQUEST', field: 'item_code' } })
    expect(await balance()).toBe(1000)
  })
})

describe('the first home', () => {
  test('is free once, even when asked for in parallel in two shops', async () => {
    const other = await world.spot()
    const replies = await Promise.all(Array.from({ length: 10 }, (_, i) => (i % 2 ? shop : other).buy(avatar, 'home')))
    expect(ok(replies)).toHaveLength(1)
    for (const reply of replies) if (reply.status !== 200) expect(reply).toMatchObject(noCoins(0, 300))
    await world.coins(avatar, 300)
    expect(expectOk(await other.buy(avatar, 'home')).body.coins).toBe(0)
    expect(expectOk(await shop.buy(uuid(), 'home')).body.coins).toBe(0) // everybody has one
  })

  test('a rich avatar does not pay for it, and a repeat stays free', async () => {
    await world.coins(avatar, 500)
    const requestId = uuid()
    for (let i = 0; i < 3; i++) expect(expectOk(await shop.buy(avatar, 'home', requestId)).body.coins).toBe(500)
    expect(expectOk(await shop.buy(avatar, 'home')).body.coins).toBe(200)
  })
})

describe('an operator allowing one more free home', () => {
  const allow = (avatar_id: string, request_id = uuid(), reason: string | undefined = 'deleted by accident') => world.operator('free-home', { avatar_id, request_id, reason })
  const free = async () => expectOk(await shop.shopQuota(avatar)).body.free_home

  test('makes the next home free exactly once, adds no coins, and is on record', async () => {
    await world.coins(avatar, 4)
    expectOk(await shop.buy(avatar, 'home'))
    const requestId = uuid()
    expect(expectOk(await allow(avatar, requestId)).body).toEqual({ ok: true, avatar_id: avatar, granted: true, free_home: true })
    expect(expectOk(await shop.shopQuota(avatar)).body).toMatchObject({ coins: 4, free_home: true, prices: { home: 0 } })
    const replies = await Promise.all(Array.from({ length: 10 }, () => shop.buy(avatar, 'home')))
    expect(ok(replies)).toHaveLength(1)
    expect(await balance()).toBe(4)
    expect(await free()).toBe(false)
    const log = await world.sql('SELECT type, actor_id, detail FROM audit_events WHERE subject_id = ?', avatar)
    expect(log).toEqual([{ type: 'free_home_granted', actor_id: 'alice', detail: JSON.stringify({ request_id: requestId, reason: 'deleted by accident' }) }])
  })

  test('a repeat allows nothing more, not even after the home was taken', async () => {
    expectOk(await shop.buy(avatar, 'home'))
    const requestId = uuid()
    const replies = await Promise.all(Array.from({ length: 5 }, () => allow(avatar, requestId)))
    for (const reply of replies) expect(expectOk(reply).body).toMatchObject({ granted: true, free_home: true })
    expectOk(await shop.buy(avatar, 'home'))
    expect(expectOk(await allow(avatar, requestId)).body).toMatchObject({ granted: true, free_home: false })
    expect(await shop.buy(avatar, 'home')).toMatchObject(noCoins(0, 300))
    expect(await world.auditTypes(avatar)).toEqual(['free_home_granted'])
    expect(await allow(uuid(), requestId)).toMatchObject({ status: 409, body: { code: 'REQUEST_ID_REUSED' } })
  })

  test('never leaves two open, and an early request does not count later', async () => {
    const early = uuid()
    expect(expectOk(await allow(avatar, early)).body).toMatchObject({ granted: false, free_home: true })
    expectOk(await shop.buy(avatar, 'home'))
    expect(expectOk(await allow(avatar, early)).body).toMatchObject({ granted: false, free_home: false })
    const grants = [expectOk(await allow(avatar)).body.granted, expectOk(await allow(avatar)).body.granted]
    expect(grants).toEqual([true, false])
    expectOk(await shop.buy(avatar, 'home'))
    expect(await free()).toBe(false)
    expectOk(await allow(avatar)) // lost again
    expect(await free()).toBe(true)
  })

  test('needs an operator, a reason, an avatar and a request_id', async () => {
    const body = { avatar_id: avatar, request_id: uuid(), reason: 'x' }
    expect(await world.operator('free-home', body, 'wrong')).toMatchObject({ status: 401 })
    for (const field of ['reason', 'avatar_id', 'request_id']) expect(await world.operator('free-home', { ...body, [field]: undefined })).toMatchObject({ status: 400, body: { field } })
    expect(await world.sql('SELECT * FROM home_grants')).toEqual([])
  })
})

describe('buying', () => {
  test('a repeat takes the coins once and works with an empty purse', async () => {
    await world.coins(avatar, 45)
    const requestId = uuid()
    const replies = await Promise.all(Array.from({ length: 10 }, () => shop.buy(avatar, 'jar_worm', requestId)))
    for (const reply of replies) expect(expectOk(reply).body).toEqual({ ok: true, kind: 'jar', item_code: 'jar_worm', coins: 25 })
    const reused = { status: 409, body: { code: 'REQUEST_ID_REUSED' } }
    expect(await shop.buy(avatar, 'jar_cricket', requestId)).toMatchObject(reused)
    expect(await shop.buy(uuid(), 'jar_worm', requestId)).toMatchObject(reused)
  })

  test('parallel purchases and games cannot spend the same coins twice', async () => {
    const machine = await world.spot()
    await world.coins(avatar, 5)
    expectOk(await machine.play(avatar)) // the special first game
    await world.coins(avatar, 32)
    const replies = await Promise.all(Array.from({ length: 12 }, (_, i) => (i % 2 ? machine.play(avatar, false) : shop.buy(avatar, 'soup'))))
    const spent = replies.reduce((sum, { status }, i) => sum + (status === 200 ? (i % 2 ? 5 : 10) : 0), 0)
    expect(spent).toBe(30)
    expect(await balance()).toBe(2)
  })

  test("never touches another avatar's coins", async () => {
    const friend = uuid()
    await world.coins(friend, 100)
    expect(await shop.buy(avatar, 'soup')).toMatchObject(noCoins(0, 10))
    expect(expectOk(await shop.shopQuota(friend)).body.coins).toBe(100)
  })
})
