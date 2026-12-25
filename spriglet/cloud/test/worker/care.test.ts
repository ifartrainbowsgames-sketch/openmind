import { beforeEach, describe, expect, test } from 'vitest'
import { careAt, CLOTHES, hungerOf } from '../../src/rules.ts'
import { DAY, expectOk, T0, uuid, World, type Shell } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})
const HOUR = 3600
/** Time in the world, checking in every half hour as the script does. */
async function live(pet: Shell, hours: number) {
  for (let i = 0; i < hours * 2; i++) {
    world.now += 1800
    expectOk(await pet.checkIn())
  }
}
const makeSick = (pet: Shell) => world.sql('UPDATE animals SET sick = 1 WHERE id = ?', pet.memory.animalId)

describe('gifts and trust', () => {
  test('three gifts a UTC day count; the fourth feeds him but earns nothing', async () => {
    const pet = await world.founder()
    for (const [i, item] of ['worm', 'worm', 'cricket'].entries()) {
      expect(expectOk(await pet.gift('food', item)).body).toEqual({
        ok: true, counted: true, reason: '', trust: i + 1, trust_level: i === 2 ? 1 : 0, gifts_left: 2 - i, wearing: '', boost_until: 0, hunger: 100, sick: false,
      })
    }
    world.now = T0 + DAY - 1
    await pet.checkIn()
    expect(expectOk(await pet.gift('food', 'moth')).body).toMatchObject({ counted: false, reason: 'DAILY_LIMIT', trust: 3, hunger: 100, gifts_left: 0 })
    world.now = T0 + DAY
    expect(expectOk(await pet.gift('food', 'moth')).body).toMatchObject({ counted: true, trust: 4, gifts_left: 2 })
  })

  test('a retried gift counts once, even twenty times at once', async () => {
    const pet = await world.founder()
    const requestId = uuid()
    const replies = await Promise.all(Array.from({ length: 20 }, () => pet.gift('food', 'worm', requestId)))
    for (const reply of replies) expect(expectOk(reply).body).toMatchObject({ counted: true, reason: '', trust: 1 })
    expect((await pet.state()).trust).toBe(1)
    expect(expectOk(await pet.gift('food', 'cricket')).body.trust).toBe(2)
    const reused = { status: 409, body: { code: 'REQUEST_ID_REUSED' } }
    for (const [kind, item] of [['food', 'cricket'], ['meal', 'worm'], ['treat', 'worm'], ['wear', 'garden_hat']] as const) expect(await pet.gift(kind, item, requestId)).toMatchObject(reused)
    expect(await pet.wear('', requestId)).toMatchObject(reused)
  })

  test('parallel different gifts cannot pass the daily limit', async () => {
    const pet = await world.founder()
    const replies = await Promise.all(Array.from({ length: 10 }, () => pet.gift('food', 'worm')))
    expect(replies.filter(({ body }) => body.counted)).toHaveLength(3)
    expect((await pet.state()).trust).toBe(3)
  })

  test('levels start at 3, 10, 25 and 50, and a new owner starts at 3 or lower', async () => {
    const pet = await world.founder()
    const levels = new Map<number, number>()
    for (let day = 0; day < 17; day++) {
      world.now = T0 + day * DAY
      for (let i = 0; i < 3; i++) {
        const { trust, trust_level } = expectOk(await pet.gift('food', 'worm')).body
        if (!levels.has(trust_level)) levels.set(trust_level, trust)
      }
    }
    expect([...levels]).toEqual([[0, 1], [1, 3], [2, 10], [3, 25], [4, 50]])
    expect(expectOk(await pet.rerez(uuid()).wake()).body).toMatchObject({ trust: 3, trust_level: 1 })
    const shy = await world.founder()
    expectOk(await shy.gift('food', 'worm'))
    expect(expectOk(await shy.rerez(uuid()).wake()).body.trust).toBe(1)
  })

  test.each([
    ['kind', 'cash', 'worm'],
    ['kind', 'change', 'garden_hat'],
    ['item_code', 'food', 'berry'],
    ['item_code', 'food', 'garden_hat'],
    ['item_code', 'wear', 'worm'],
    ['item_code', 'wear', ''],
    ['item_code', 'meal', 'soup'],
    ['item_code', 'treat', 'soup'],
  ])('refuses a bad %s: %s %s', async (field, kind, item) => {
    const pet = await world.founder()
    expect(await pet.gift(kind, item)).toMatchObject({ status: 400, body: { code: 'BAD_REQUEST', field } })
  })

  test('each kind of food does its own part', async () => {
    const pet = await world.founder()
    const hungry = async () => {
      await live(pet, 2)
      return (await pet.state()).hunger as number
    }
    const before = await hungry()
    expect(before).toBeLessThan(100)
    expect(expectOk(await pet.gift('treat', 'worm')).body).toMatchObject({ counted: true, trust: 1, gifts_left: 2, hunger: before })
    expect(expectOk(await pet.gift('meal', 'worm')).body).toMatchObject({ counted: false, reason: '', trust: 1, gifts_left: 2, hunger: 100 })
    await hungry()
    expect(expectOk(await pet.gift('food', 'worm')).body).toMatchObject({ counted: true, trust: 2, gifts_left: 1, hunger: 100 })
    expectOk(await pet.gift('treat', 'moth'))
    expect(expectOk(await pet.gift('treat', 'moth')).body).toMatchObject({ counted: false, reason: 'DAILY_LIMIT', trust: 3 })
  })
})

describe('clothes', () => {
  test('a gift is worn at once, and a second one of the same is not taken', async () => {
    const pet = await world.founder()
    expect(expectOk(await pet.gift('wear', 'strawberry_hat')).body).toMatchObject({ counted: true, wearing: 'strawberry_hat', boost_until: 0, trust: 1 })
    expect(expectOk(await pet.gift('wear', 'ducky_hat')).body).toMatchObject({ counted: true, wearing: 'ducky_hat', boost_until: T0 + 7 * DAY, trust: 2 })
    for (const item of ['strawberry_hat', 'ducky_hat']) {
      expect(expectOk(await pet.gift('wear', item)).body).toMatchObject({ counted: false, reason: 'HAVE_IT', wearing: 'ducky_hat', boost_until: T0 + 7 * DAY, trust: 2, gifts_left: 1 })
    }
    expect((await pet.state()).wardrobe).toEqual(['ducky_hat', 'strawberry_hat'])
    world.now = T0 + 7 * DAY
    expect(expectOk(await pet.gift('wear', 'ducky_hat')).body).toMatchObject({ counted: true, boost_until: T0 + 14 * DAY })
    expect(expectOk(await pet.gift('wear', 'strawberry_hat')).body.reason).toBe('HAVE_IT') // it never had a boost
  })

  test('only what he owns can be put on', async () => {
    const pet = await world.founder()
    expect(await pet.wear('sheriff_hat')).toMatchObject({ status: 422, body: { ok: false, code: 'NOT_IN_WARDROBE' } })
    expect(await pet.wear('crown')).toMatchObject({ status: 400, body: { field: 'item_code' } })
    expectOk(await pet.wear(''))
  })

  test('the first real change of a day counts, and nothing else does', async () => {
    const pet = await world.founder()
    for (const item of ['strawberry_hat', 'garden_hat']) expectOk(await pet.gift('wear', item))
    world.now = T0 + DAY
    const counted = async (item: string) => expectOk(await pet.wear(item)).body.counted
    expect(await counted('garden_hat')).toBe(false) // he already wears it
    expect(await counted('')).toBe(false)
    const requestId = uuid()
    const change = expectOk(await pet.wear('strawberry_hat', requestId)).body
    expect(change).toEqual({ ok: true, wearing: 'strawberry_hat', boost_until: 0, counted: true, trust: 3, trust_level: 1, gifts_left: 2 })
    expect(await counted('garden_hat')).toBe(false)
    expect(expectOk(await pet.wear('strawberry_hat', requestId)).body).toMatchObject({ wearing: 'garden_hat', counted: true, trust: 3 }) // a late repeat changes nothing
    world.now = T0 + 2 * DAY
    for (let i = 0; i < 3; i++) expectOk(await pet.gift('food', 'worm'))
    expect(expectOk(await pet.wear('strawberry_hat')).body).toMatchObject({ wearing: 'strawberry_hat', counted: false, gifts_left: 0 })
  })

  test('swapping neither saves nor adds boost time, and only what he wears works', async () => {
    const pet = await world.founder()
    expectOk(await pet.gift('wear', 'wizard_hat'))
    world.now = T0 + 2 * DAY
    expectOk(await pet.gift('wear', 'ducky_hat'))
    expect(await pet.state()).toMatchObject({ boost_until: T0 + 9 * DAY, gifts_left: 2 }) // three a day again
    world.now = T0 + 6 * DAY
    expect(expectOk(await pet.wear('wizard_hat')).body).toMatchObject({ boost_until: T0 + 7 * DAY, gifts_left: 3 })
    world.now = T0 + 7 * DAY
    expect(await pet.state()).toMatchObject({ wearing: 'wizard_hat', boost_until: 0, gifts_left: 3 })
  })

  test('the wizard hat allows a fourth gift, itself included, only while it is worn', async () => {
    const pet = await world.founder()
    for (let i = 0; i < 3; i++) expectOk(await pet.gift('food', 'worm'))
    expect(expectOk(await pet.gift('wear', 'wizard_hat')).body).toMatchObject({ counted: true, trust: 4, gifts_left: 0 })
    expect(expectOk(await pet.gift('food', 'worm')).body).toMatchObject({ counted: false, reason: 'DAILY_LIMIT' })
    world.now = T0 + DAY
    for (let i = 0; i < 4; i++) expect(expectOk(await pet.gift('food', 'worm')).body.counted).toBe(true)
    expect(expectOk(await pet.wear('')).body.gifts_left).toBe(0)
  })

  test('wardrobe and boosts stay with him when he is sold', async () => {
    const pet = await world.founder()
    expectOk(await pet.gift('wear', 'propeller_cap'))
    expect(expectOk(await pet.rerez(uuid()).wake()).body).toMatchObject({ wardrobe: ['propeller_cap'], wearing: 'propeller_cap', boost_until: T0 + 7 * DAY })
  })

  test('every thing can be given', async () => {
    const pet = await world.founder()
    for (const item of CLOTHES) expect(expectOk(await pet.gift('wear', item)).body.wearing).toBe(item)
    expect((await pet.state()).wardrobe).toEqual([...CLOTHES].sort())
  })
})

describe('hunger', () => {
  test('falls to zero in 72 hours, sickness follows after 48 more, and soup heals', async () => {
    const pet = await world.founder()
    await live(pet, 36)
    expect((await pet.state()).hunger).toBe(50)
    await live(pet, 35.5)
    expect((await pet.state()).hunger).toBe(1)
    await live(pet, 0.5)
    expect(await pet.state()).toMatchObject({ hunger: 0, sick: false })
    await live(pet, 48)
    expect((await pet.state()).sick).toBe(false)
    world.now += 1
    expect(await pet.state()).toMatchObject({ hunger: 0, sick: true })
    expect(expectOk(await pet.gift('food', 'worm')).body).toMatchObject({ hunger: 100, sick: true })
    expect(expectOk(await pet.gift('food', 'soup')).body).toMatchObject({ hunger: 100, sick: false })
  })

  test.each([['food', 'food'], ['meal', 'meal'], ['meal', 'food']])('without soup, %s and then %s on another day heal', async (first, second) => {
    const pet = await world.founder()
    const sickAfter = async (kind: string) => expectOk(await pet.gift(kind, 'worm')).body.sick
    await makeSick(pet)
    expect([await sickAfter(first), await sickAfter(second)]).toEqual([true, true]) // the same day
    world.now = T0 + DAY
    expect(await sickAfter(second)).toBe(false)
    await makeSick(pet) // a new sickness starts from the beginning
    expect(await sickAfter(first)).toBe(true)
  })

  test('treats never heal', async () => {
    const pet = await world.founder()
    await makeSick(pet)
    for (let day = 0; day < 3; day++) {
      expect(expectOk(await pet.gift('treat', 'worm')).body.sick).toBe(true)
      world.now += DAY
    }
  })

  test('soup heals even when no more gifts count today', async () => {
    const pet = await world.founder()
    await makeSick(pet)
    for (const item of CLOTHES.slice(0, 3)) expectOk(await pet.gift('wear', item))
    expect(expectOk(await pet.gift('food', 'soup')).body).toMatchObject({ counted: false, reason: 'DAILY_LIMIT', sick: false })
  })

  test('pauses after two hours without a check-in', async () => {
    const pet = await world.founder()
    world.now += 30 * DAY
    expect(await pet.state()).toMatchObject({ hunger: Math.ceil(100 - (100 * 2) / 72), sick: false })
    world.now += 2 * HOUR
    expect((await pet.state()).hunger).toBe(Math.ceil(100 - (100 * 4) / 72))
  })

  test('starts only when he leaves the bubble', async () => {
    const [a, b] = await world.pair()
    const child = await world.deliver(a, expectOk(await a.breed(b)).body.child_id)
    await live(child, 48)
    expect(await child.state()).toMatchObject({ stage: 'baby', hunger: 100 })
    await live(child, 36)
    expect((await child.state()).hunger).toBe(50)
  })

  test('takes 120 hours with the ducky hat', async () => {
    const pet = await world.founder()
    expectOk(await pet.gift('wear', 'ducky_hat'))
    await live(pet, 119.5)
    expect((await pet.state()).hunger).toBe(1)
    await live(pet, 0.5)
    expect((await pet.state()).hunger).toBe(0)
  })

  test('is exact when the boost ends between two check-ins', () => {
    const start = 1_000_000
    const care = { born_at: 0, unfed: 0, sick: 0, care_at: start, wearing: 'ducky_hat', boost_until: start + HOUR }
    expect(careAt(care, start + 2 * HOUR, 1).unfed).toBe(HOUR * 3 + HOUR * 5)
    expect(careAt({ ...care, boost_until: start - 1 }, start + 2 * HOUR, 1).unfed).toBe(2 * HOUR * 5)
    expect(careAt({ ...care, wearing: '' }, start + 2 * HOUR, 1).unfed).toBe(2 * HOUR * 5)
    expect(hungerOf({ unfed: 72 * HOUR * 5 - 1 })).toBe(1)
  })
})
