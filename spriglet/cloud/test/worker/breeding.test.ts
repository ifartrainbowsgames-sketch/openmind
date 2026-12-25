import { beforeEach, describe, expect, test } from 'vitest'
import { DAY, expectOk, ok, T0, uuid, World, type Json, type Reply, type Shell } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})
const births = async () => (await world.sql('SELECT child_id FROM breedings')).length
const used = async (shell: Shell) => (await world.animal(shell.memory.animalId)).breeds_used

describe('races', () => {
  test('twenty parallel copies of one breed request make one child', async () => {
    const [a, b] = await world.pair()
    const requestId = uuid()
    const replies = await Promise.all(Array.from({ length: 20 }, () => a.breed(b, requestId)))
    expect(ok(replies)).toHaveLength(20)
    expect(new Set(replies.map((reply) => JSON.stringify(reply.body))).size).toBe(1)
    expect(await births()).toBe(1)
    expect([await used(a), await used(b)]).toEqual([1, 1])
  })

  test('twenty different requests for one pair make one child', async () => {
    const [a, b] = await world.pair()
    const replies = await Promise.all(Array.from({ length: 20 }, (_, i) => (i % 2 ? a.breed(b) : b.breed(a))))
    expect(ok(replies)).toHaveLength(1)
    for (const { status, body } of replies) if (status !== 200) expect(body).toMatchObject({ code: 'NOT_ELIGIBLE', reasons: ['ON_COOLDOWN'] })
    expect(await births()).toBe(1)
  })
})

describe('a birth', () => {
  test('is recorded on the child and both parents, and listed until it is delivered', async () => {
    const [a, b] = await world.pair()
    const { child_id } = expectOk(await a.breed(b)).body
    expect(await world.animal(child_id)).toMatchObject({ parent_a_id: a.memory.animalId, parent_b_id: b.memory.animalId, status: 'pending_delivery', owner_id: a.owner, breeds_used: 0 })
    expect(await world.auditTypes(child_id)).toEqual(['born'])
    for (const parent of [a, b]) {
      expect(await world.auditTypes(parent.memory.animalId)).toContain('bred')
      expect((await parent.state()).undelivered).toEqual([child_id])
    }
  })

  test('is not lost when the parent is re-rezzed before the reply arrives', async () => {
    const [a, b] = await world.pair()
    const requestId = uuid()
    const first = expectOk(await a.breed(b, requestId))
    expectOk(await a.rerez().wake())
    expect(expectOk(await a.breed(b, requestId)).body).toEqual(first.body)
  })

  test("a buyer who inherits an old request_id does not learn the seller's child", async () => {
    const [a, b] = await world.pair()
    const requestId = uuid()
    expectOk(await a.breed(b, requestId))
    expectOk(await a.rerez(uuid()).wake())
    expect(await a.breed(b, requestId)).toMatchObject({ status: 409, body: { code: 'REQUEST_ID_REUSED' } })
    expect((await a.state()).undelivered).toEqual([])
  })

  test('happens three times in a life, seven days apart', async () => {
    const [a, b] = await world.pair()
    const attempt = async (day: number, seconds = 0) => {
      world.now = T0 + day * DAY + seconds
      expectOk(await b.checkIn())
      return a.breed(b)
    }
    expectOk(await attempt(0))
    expect(await attempt(7, -1)).toMatchObject({ body: { reasons: ['ON_COOLDOWN'] } })
    expectOk(await attempt(7))
    expectOk(await attempt(14))
    expect(await attempt(21)).toMatchObject({ body: { reasons: ['NO_BREEDS_LEFT'] } })
    expect((await a.state()).breeds_left).toBe(0)
  })

  test('happens once for a wild frog', async () => {
    const { wild, starters, sex } = await world.wildOwner()
    const mate = starters[sex === 'm' ? 1 : 0]
    expect(await wild.state()).toMatchObject({ origin: 'wild', stage: 'adult', breeds_left: 1 })
    expectOk(await mate.checkIn())
    expectOk(await wild.breed(mate))
    world.now += 7 * DAY
    expect((await wild.state()).breeds_left).toBe(0)
    expect((await mate.state()).breeds_left).toBe(2)
    expect(await wild.breed(mate)).toMatchObject({ body: { reasons: ['NO_BREEDS_LEFT'] } })
  })

  test('may be between relatives', async () => {
    const [a, b] = await world.pair()
    const born = expectOk(await a.breed(b)).body
    const child = await world.deliver(a, born.child_id)
    world.now += 7 * DAY
    const parent = born.child_sex === 'm' ? b : a
    await world.tame(child)
    for (const shell of [child, parent]) expectOk(await shell.checkIn())
    expectOk(await child.breed(parent))
  })
})

describe('after a change of owner', () => {
  test.each([['wild', 1], ['starter', 3]] as const)('a %s frog keeps his babies, but has to be tamed again', async (origin, breeds) => {
    const { wild, starters, sex } = await world.wildOwner()
    const frog = origin === 'wild' ? wild : starters[0]
    const friend = uuid()
    const mate = await world.founder(friend, origin === 'wild' && sex === 'f' ? 'm' : 'f')
    await world.tame(mate)
    expect(expectOk(await frog.rerez(friend).wake()).body).toMatchObject({ origin, breeds_left: breeds, trust: 3, trust_level: 1 })
    expect(await mate.breed(frog)).toMatchObject({ status: 422, body: { code: 'NOT_TAME', animal_ids: [frog.memory.animalId] } })
    await world.tame(frog)
    expectOk(await mate.breed(frog))
    expect((await frog.state()).breeds_left).toBe(breeds - 1)
  })

  test('used babies do not come back', async () => {
    const { wild, starters, sex, owner } = await world.wildOwner()
    const mate = starters[sex === 'm' ? 1 : 0]
    expectOk(await mate.checkIn())
    expectOk(await wild.breed(mate))
    for (const next of [uuid(), owner]) expect(expectOk(await wild.rerez(next).wake()).body.breeds_left).toBe(0)
  })
})

describe('a pair must be tame', () => {
  test('names every parent below Friend, costs nothing, and accepts them from 10 points on', async () => {
    const a = await world.founder()
    const b = await world.founder(a.owner, 'f')
    const [idA, idB] = [a.memory.animalId, b.memory.animalId]
    const shy = async (...animal_ids: string[]) => expect(await a.breed(b)).toMatchObject({ status: 422, body: { ok: false, code: 'NOT_TAME', animal_ids } })
    await shy(idA, idB)
    await world.sql('UPDATE animals SET trust = 9 WHERE id = ?', idA)
    await world.tame(b)
    await shy(idA)
    expect([await used(a), await used(b), await births()]).toEqual([0, 0, 0])
    expect(expectOk(await a.gift('treat', 'moth')).body).toMatchObject({ trust: 10, trust_level: 2 })
    expectOk(await a.breed(b))
  })

  test('starters are friends on day four with three gifts a day', async () => {
    const [a, b] = await world.starters(await world.spot())
    for (let day = 0; day < 4; day++) {
      world.now = T0 + day * DAY
      expect((await a.breed(b)).body.code).toBe('NOT_TAME')
      expect(await births()).toBe(0)
      for (const frog of [a, b]) for (let i = 0; i < 3; i++) expectOk(await frog.gift('food', 'worm'))
    }
    expectOk(await a.breed(b))
  })

  test("other reasons come first, and nobody learns the trust of a stranger's frog", async () => {
    const a = await world.founder()
    expect(await a.breed(await world.founder(uuid(), 'f'))).toMatchObject({ body: { code: 'NOT_ELIGIBLE', reasons: ['NOT_OWNER'] } })
  })
})

describe('the sheriff hat', () => {
  test('shortens only the rest of the parent who wears it, and the rest is fixed at the breeding', async () => {
    const [a, b] = await world.pair()
    expectOk(await a.gift('wear', 'sheriff_hat'))
    expect(expectOk(await a.breed(b)).body.cooldown_until).toBe(T0 + 5 * DAY)
    expectOk(await a.wear(''))
    expectOk(await b.gift('wear', 'sheriff_hat')) // too late for this rest
    expect((await a.state()).cooldown_until).toBe(T0 + 5 * DAY)
    expect((await b.state()).cooldown_until).toBe(T0 + 7 * DAY)
  })

  test('does not lengthen a running rest when its boost ends, and does nothing afterwards', async () => {
    const [a, b] = await world.pair()
    expectOk(await a.gift('wear', 'sheriff_hat'))
    world.now = T0 + 6 * DAY
    for (const shell of [a, b]) expectOk(await shell.checkIn())
    expectOk(await a.breed(b))
    world.now = T0 + 7 * DAY // the boost ends in the middle of the rest
    expect(await a.state()).toMatchObject({ cooldown_until: T0 + 11 * DAY, wearing: 'sheriff_hat', boost_until: 0 })
    world.now = T0 + 13 * DAY
    for (const shell of [a, b]) expectOk(await shell.checkIn())
    expect(expectOk(await a.breed(b)).body.cooldown_until).toBe(T0 + 20 * DAY)
  })
})

describe('a pairing is refused, and costs nothing, when', () => {
  async function refused(a: Shell, b: Shell, reply: Reply, expected: Json) {
    expect(reply.body).toMatchObject(expected)
    expect(reply.status).toBeLessThan(500)
    expect([await used(a), await used(b), await births()]).toEqual([0, 0, 0])
  }

  test.each(['m', 'f'] as const)('both are %s', async (sex) => {
    const a = await world.founder(uuid(), sex)
    const b = await world.founder(a.owner, sex)
    await refused(a, b, await a.breed(b), { code: 'NOT_ELIGIBLE', reasons: ['SAME_SEX'] })
  })

  test('several rules are broken, listed in the fixed order', async () => {
    const [a, b] = [await world.founder(), await world.founder()]
    await refused(a, b, await a.breed(b, undefined, { ruleset_version: '1.0.0' }), { reasons: ['RULESET_MISMATCH', 'SAME_SEX', 'NOT_OWNER'] })
  })

  test('it is paired with itself', async () => {
    const a = await world.founder()
    await refused(a, a, await a.breed(a), { code: 'NOT_ELIGIBLE', reasons: ['SELF_PAIR'] })
  })

  test('the partner is in another region', async () => {
    const [a, b] = await world.pair()
    b.region = 'Elsewhere'
    expectOk(await b.checkIn())
    await refused(a, b, await a.breed(b), { code: 'PARTNER_NOT_PRESENT' })
  })

  test('the partner has not checked in for more than two minutes', async () => {
    const [a, b] = await world.pair()
    world.now += 121
    await refused(a, b, await a.breed(b), { code: 'PARTNER_NOT_PRESENT' })
    world.now -= 1
    expectOk(await a.breed(b))
  })

  test('the partner is frozen', async () => {
    const [a, b] = await world.pair()
    const copy = b.copy()
    expectOk(await b.rerez().wake())
    await copy.checkIn()
    await refused(a, b, await a.breed(b), { reasons: ['FROZEN'] })
  })

  test('the partner was let go', async () => {
    const [a, b] = await world.pair()
    expectOk(await b.release())
    await refused(a, b, await a.breed(b), { code: 'UNKNOWN_ANIMAL' })
  })

  test('the partner does not exist', async () => {
    const [a, b] = await world.pair()
    await refused(a, b, await a.breed(b, undefined, { partner_id: uuid() }), { code: 'UNKNOWN_ANIMAL' })
  })

  test('the initiator changed hands and has not checked in', async () => {
    const [a, b] = await world.pair()
    a.owner = uuid()
    await refused(a, b, await a.breed(b), { code: 'LEASE_REQUIRED' })
  })
})
