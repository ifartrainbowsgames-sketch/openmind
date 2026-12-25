import { beforeEach, describe, expect, test } from 'vitest'
import { BOOST_CLOTHES, BUGS, CLAW_ODDS, pickAt, PLAIN_CLOTHES } from '../../src/rules.ts'
import { expectOk, ok, uuid, World, type Json, type Spot } from './harness.ts'

let world: World
let machine: Spot
let avatar: string
beforeEach(async () => {
  world = new World()
  ;[machine, avatar] = [await world.spot(), uuid()]
})
const noCoins = (coins: number) => ({ status: 422, body: { ok: false, code: 'NO_COINS', coins, price: 5 } })
const balance = async () => expectOk(await machine.quota(avatar)).body.coins
/** The first game is special, so most tests start after it. */
async function veteran(coins: number) {
  await world.coins(avatar, 5)
  expectOk(await machine.play(avatar))
  await world.coins(avatar, coins)
}

test('the odds add up to 100, and the draw follows them exactly', () => {
  expect(CLAW_ODDS.reduce((sum, { share }) => sum + share, 0)).toBe(100)
  const drawn = Array.from({ length: 100 }, (_, roll) => pickAt(CLAW_ODDS, roll).prize)
  expect(['bug', 'soup', 'simple_hat', 'boost_hat'].map((group) => drawn.filter((one) => one === group).length)).toEqual([50, 15, 33, 2])
  expect(() => pickAt(CLAW_ODDS, 100)).toThrow()
})

describe('a game', () => {
  test('costs five coins, and the first ever gives a simple hat, hit or not', async () => {
    for (const hit of [true, false]) {
      avatar = uuid()
      expect(await machine.play(avatar, hit)).toMatchObject(noCoins(0))
      await machine.catchAll(avatar)
      const { body } = expectOk(await machine.play(avatar, hit))
      expect(body).toEqual({ ok: true, kind: 'wear', item_code: expect.any(String), coins: 10 })
      expect(PLAIN_CLOTHES).toContain(body.item_code)
    }
  })

  test('without enough coins takes nothing', async () => {
    await veteran(4)
    expect(await machine.play(avatar)).toMatchObject(noCoins(4))
    expect(await balance()).toBe(4)
    expect(await world.sql('SELECT count(*) AS n FROM games')).toEqual([{ n: 1 }])
  })

  test('a miss always gives a bug', async () => {
    await veteran(150)
    for (let i = 0; i < 30; i++) {
      const { kind, item_code } = expectOk(await machine.play(avatar, false)).body
      expect([kind, BUGS.includes(item_code)]).toEqual(['treat', true])
    }
    expect(await balance()).toBe(0)
  })

  test('each simple hat is won once; after that the coins come back, and a frog takes everything else', async () => {
    await world.coins(avatar, 1000)
    const pet = await world.founder()
    const won: Json[] = []
    let coins = 1000
    // Until the coins have come back twice, which takes about nine games. A hundred is only a stop.
    while (won.filter(({ kind }) => kind === 'coins').length < 2 && won.length < 100) {
      const { body } = expectOk(await machine.play(avatar))
      if (body.kind !== 'coins') coins -= 5
      expect(body.coins).toBe(coins)
      won.push(body)
      if (body.kind === 'coins') expect(body.item_code).toBe('')
      else expectOk(await pet.gift(body.kind, body.item_code))
    }
    const items = won.filter(({ kind }) => kind === 'wear').map(({ item_code }) => item_code)
    expect(items.filter((item) => !BOOST_CLOTHES.includes(item)).sort()).toEqual([...PLAIN_CLOTHES].sort())
    expect(won.at(-1)).toMatchObject({ kind: 'coins' })
  })

  test('a repeated game that gave the coins back gives them once', async () => {
    await veteran(500)
    for (let i = 0; i < 100; i++) {
      const requestId = uuid()
      const { body } = expectOk(await machine.play(avatar, true, requestId))
      expect(expectOk(await machine.play(avatar, true, requestId)).body).toEqual(body)
      if (body.kind === 'coins') return
    }
    throw new Error('The coins never came back')
  })

  test('a retry gives the same prize and takes the coins once, whatever hit says', async () => {
    await veteran(10)
    const requestId = uuid()
    const replies = await Promise.all(Array.from({ length: 10 }, (_, i) => machine.play(avatar, i % 2 === 0, requestId)))
    expect(new Set(replies.map((reply) => JSON.stringify(expectOk(reply).body))).size).toBe(1)
    await world.coins(avatar, 0)
    expect(expectOk(await machine.play(avatar, true, requestId)).body).toEqual({ ...replies[0]!.body, coins: 0 }) // even with an empty purse
    expect(await machine.play(uuid(), true, requestId)).toMatchObject({ status: 409, body: { code: 'REQUEST_ID_REUSED' } })
  })

  test('parallel games on two machines cannot spend the same coins twice', async () => {
    const other = await world.spot()
    await veteran(11)
    const replies = await Promise.all(Array.from({ length: 10 }, (_, i) => (i % 2 ? machine : other).play(avatar, false)))
    expect(ok(replies)).toHaveLength(2)
    for (const reply of replies) if (reply.status !== 200) expect(reply).toMatchObject(noCoins(1))
    expect(await balance()).toBe(1)
  })

  test("uses only this avatar's coins", async () => {
    const friend = uuid()
    await world.coins(friend, 5)
    expect(await machine.play(avatar)).toMatchObject(noCoins(0))
    expect(expectOk(await machine.quota(friend)).body.coins).toBe(5)
  })

  test.each([undefined, 1, 'true'])('refuses hit = %j', async (hit) => {
    expect(await machine.signed('/v1/claw/play', { avatar_id: avatar, request_id: uuid(), hit })).toMatchObject({ status: 400, body: { field: 'hit' } })
  })
})

test('no operator route gives coins', async () => {
  for (const path of ['coins', 'coins/add', 'purse', 'claw/play', 'shop/buy']) {
    expect(await world.operator(path, { avatar_id: avatar, coins: 5, amount: 5, reason: 'x' })).toMatchObject({ status: 404 })
  }
  expect(await balance()).toBe(0)
})
