import { beforeEach, describe, expect, test } from 'vitest'
import registry from '../../../contracts/genetics/alleles.v2-alpha.json' with { type: 'json' }
import { founders, LOCI, type Genotype } from '../../src/genetics.ts'
import { BUG_ODDS, BUGS, pickAt } from '../../src/rules.ts'
import { DAY, env, expectOk, ok, Shell, Spot, T0, uuid, World, type Json } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})
const MONDAY = Date.UTC(2027, 0, 4) / 1000
const empty = (extra = {}) => ({ status: 422, body: { ok: false, code: 'CATCH_LIMIT', resets_at: T0 + DAY, ...extra } })
const count = (caught: Json[], got: string) => caught.filter((one) => one.got === got).length
/** The rarer half of each gene, which wild frogs never carry. */
const rare = new Set(registry.loci.flatMap(({ id, alleles }) => alleles.slice(id === 'GL' ? 1 : Math.ceil(alleles.length / 2)).map((allele) => allele.id)))
const carriesRare = (genotype: Genotype) => Object.values(genotype).flat().some((allele) => rare.has(allele))

describe('catching', () => {
  test('whoever plays on gets everything over all spots: 2 frogs, 3 bugs and 3 coins, never more', async () => {
    const [spot, other, avatar] = [await world.spot(), await world.spot(), uuid()]
    expect(expectOk(await spot.quota(avatar)).body).toEqual({ ok: true, frogs_left: 2, bugs_left: 3, coins_left: 3, coins: 0, resets_at: T0 + DAY, pending: 0 })
    const left = { frogs_left: 2, bugs_left: 3, coins_left: 3 }
    let coins = 0
    for (let i = 0; i < 8; i++) {
      const { body } = expectOk(await (i % 2 ? spot : other).catch(avatar))
      left[`${body.got as 'frog' | 'bug' | 'coin'}s_left`]--
      const detail = {
        frog: { animal_id: expect.any(String), name: expect.stringMatching(/^Spriglet #\d+$/), sex: expect.stringMatching(/^[mf]$/), stage: 'adult', look: expect.any(Object) },
        bug: { kind: 'treat', item_code: expect.any(String) },
        coin: { coins: body.got === 'coin' ? (coins += 5) : 0 },
      }[body.got as 'frog' | 'bug' | 'coin']
      expect(body).toEqual({ ok: true, got: body.got, ...detail, ...left })
      if (body.got === 'bug') expect(BUGS).toContain(body.item_code)
    }
    expect(left).toEqual({ frogs_left: 0, bugs_left: 0, coins_left: 0 })
    expect(await spot.catch(avatar)).toMatchObject(empty({ frogs_left: 0, pending: 2 }))
    expect(expectOk(await spot.quota(avatar)).body).toMatchObject({ ...left, coins: 15, pending: 2 })
    expect(expectOk(await spot.catch(uuid())).body.got).toBe('frog') // somebody else is not affected
  })

  test('bugs and coins start again every day, frogs on Monday, coins are kept', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    await world.starters(spot, avatar)
    expect(await spot.catchAll(avatar)).toHaveLength(6)
    world.now = T0 + DAY - 1
    expect(await spot.catch(avatar)).toMatchObject(empty())
    for (const [at, frogs] of [[T0 + DAY, 0], [T0 + 2 * DAY, 0], [MONDAY, 2], [MONDAY + DAY, 0]] as const) {
      world.now = at
      const caught = await spot.catchAll(avatar)
      expect(['frog', 'bug', 'coin'].map((got) => count(caught, got))).toEqual([frogs, 3, 3])
    }
    expect(expectOk(await spot.quota(avatar)).body).toMatchObject({ coins: 75, resets_at: MONDAY + 2 * DAY })
  })

  test('parallel pulls cannot pass the limits', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    const caught = ok(await Promise.all(Array.from({ length: 20 }, () => spot.catch(avatar)))).map(({ body }) => body)
    expect(['frog', 'bug', 'coin'].map((got) => count(caught, got))).toEqual([2, 3, 3])
    expect(expectOk(await spot.quota(avatar)).body.coins).toBe(15)
  })

  test('a retry gives the same thing once, for each kind, even after everything is gone', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    const first = new Map<string, Json>()
    for (let i = 0; i < 8; i++) {
      const requestId = uuid()
      const replies = await Promise.all([1, 2, 3].map(() => spot.catch(avatar, { requestId })))
      expect(new Set(replies.map((reply) => JSON.stringify(expectOk(reply).body))).size).toBe(1)
      first.set(requestId, replies[0]!.body)
    }
    expect(await spot.catch(avatar)).toMatchObject(empty())
    const none = { frogs_left: 0, bugs_left: 0, coins_left: 0 }
    for (const [requestId, body] of first) {
      expect(expectOk(await spot.catch(avatar, { requestId, frogs: false })).body).toEqual({ ...body, ...none, ...(body.got === 'coin' && { coins: 15 }) })
      expect(await spot.catch(uuid(), { requestId })).toMatchObject({ status: 409, body: { code: 'REQUEST_ID_REUSED' } })
    }
  })

  test('a young account gets bugs and coins, and its starters later', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    const caught = await spot.catchAll(avatar, { frogs: false })
    expect(['frog', 'bug', 'coin'].map((got) => count(caught, got))).toEqual([0, 3, 3])
    expect(await spot.catch(avatar, { frogs: false })).toMatchObject(empty({ frogs_left: 2, pending: 0 }))
    const pair = [expectOk(await spot.catch(avatar)).body, expectOk(await spot.catch(avatar)).body]
    expect(pair.map(({ sex }) => sex).sort()).toEqual(['f', 'm'])
    expect(await world.sql(`SELECT count(*) AS n FROM animals WHERE origin = 'starter'`)).toEqual([{ n: 2 }])
  })

  test('no frog bites while two are waiting, awake but unconfirmed ones included', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    for (let i = 0; i < 2; i++) expectOk(await spot.catch(avatar))
    world.now = MONDAY
    expect(count(await spot.catchAll(avatar), 'frog')).toBe(0)
    expect(await spot.catch(avatar)).toMatchObject({ body: { code: 'CATCH_LIMIT', resets_at: MONDAY + DAY, frogs_left: 2, pending: 2 } })
    const shell = new Shell(world, avatar)
    expectOk(await shell.claim())
    expect(await spot.catch(avatar)).toMatchObject({ status: 422 })
    expectOk(await shell.checkIn())
    expect(expectOk(await spot.catch(avatar)).body).toMatchObject({ got: 'frog', stage: 'jelly', frogs_left: 1 })
    expect(await spot.catch(avatar)).toMatchObject({ body: { code: 'CATCH_LIMIT', frogs_left: 1, pending: 2 } })
  })

  test('waiting babies and founders keep no frog away', async () => {
    const [a, b] = await world.pair()
    expectOk(await a.breed(b))
    const spare = await world.founderId()
    for (const id of [spare, await world.founderId()]) await world.sql('UPDATE animals SET owner_id = ? WHERE id = ?', a.owner, id)
    const spot = await world.spot()
    expect(expectOk(await spot.quota(a.owner)).body.pending).toBe(0)
    expect(count(await spot.catchAll(a.owner), 'frog')).toBe(2)
    expect(expectOk(await spot.quota(a.owner)).body.pending).toBe(2)
  })

  test('the moth is the rare bug: 10 in 100, the others 30 each', () => {
    const drawn = Array.from({ length: 100 }, (_, roll) => pickAt(BUG_ODDS, roll).item)
    expect(BUGS.map((bug) => drawn.filter((item) => item === bug).length)).toEqual([30, 30, 30, 10])
  })

  test.each([undefined, null, 1, 'true'])('refuses frogs = %j', async (frogs) => {
    expect(await (await world.spot()).signed('/v1/spot/catch', { avatar_id: uuid(), request_id: uuid(), frogs })).toMatchObject({ status: 400, body: { field: 'frogs' } })
  })
})

describe('starters', () => {
  test('are one boy and one girl, grown up, with three babies each', async () => {
    const spot = await world.spot()
    for (let i = 0; i < 6; i++) {
      const pair = await world.starters(spot)
      const states = [await pair[0].state(), await pair[1].state()]
      expect(states.map(({ sex }) => sex)).toEqual(['m', 'f'])
      for (const state of states) expect(state).toMatchObject({ origin: 'starter', stage: 'adult', generation: 0, parents: [], breeds_left: 3, next_stage_at: 0 })
      await world.tame(...pair)
      expectOk(await pair[0].breed(pair[1]))
    }
  })

  test('caught at the same moment are still a pair', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    const replies = await Promise.all([spot.catch(avatar), spot.catch(avatar)])
    expect(replies.map((reply) => expectOk(reply).body.sex).sort()).toEqual(['f', 'm'])
  })

  test('are a pair even if the first is let go or given away before the second is caught', async () => {
    const spot = await world.spot()
    for (const lose of [(frog: Shell) => frog.release(), (frog: Shell) => frog.rerez(uuid()).wake()]) {
      const avatar = uuid()
      const first = expectOk(await spot.catch(avatar)).body
      expectOk(await lose(await world.wakeBlank(avatar)))
      expect(expectOk(await spot.catch(avatar)).body.sex).not.toBe(first.sex)
    }
  })

  test('can carry a non-common allele, while wild frogs never do', async () => {
    const spot = await world.spot()
    const avatars = Array.from({ length: 10 }, uuid)
    for (const avatar of avatars) await world.starters(spot, avatar)
    await world.nextWeek(spot)
    for (const avatar of avatars) for (let i = 0; i < 2; i++) await spot.frog(avatar)
    const genes = async (origin: string) => (await world.sql('SELECT genotype FROM animals WHERE origin = ?', origin)).map((row) => JSON.parse(row.genotype) as Genotype)
    const [starters, wild] = [await genes('starter'), await genes('wild')]
    expect([starters.length, wild.length]).toEqual([20, 20])
    expect(starters.some(carriesRare)).toBe(true)
    expect(wild.some(carriesRare)).toBe(false)
  })

  test('are drawn from a founder batch in which each sex has every allele equally often', () => {
    const batch = founders(24, '5a'.repeat(32))
    for (const sex of ['m', 'f']) {
      for (const [index, gene] of LOCI.entries()) {
        const alleles = batch.filter((frog) => frog.sex === sex).flatMap(({ genotype }) => genotype[gene]!)
        for (const { id } of registry.loci[index]!.alleles) expect(alleles.filter((allele) => allele === id)).toHaveLength(24 / registry.loci[index]!.alleles.length)
      }
    }
  })
})

describe('wild frogs', () => {
  test('arrive in their bubble and are adult after seven days', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    await world.starters(spot, avatar)
    await world.nextWeek(spot)
    const caught = await spot.frog(avatar)
    const frog = await world.wakeBlank(avatar)
    expect(await frog.state()).toMatchObject({ origin: 'wild', name: caught.name, look: caught.look, sex: caught.sex, stage: 'jelly', born_at: MONDAY, next_stage_at: MONDAY + 2 * DAY, matures_at: MONDAY + 7 * DAY, breeds_left: 1, generation: 0 })
  })

  test('have no limit but two a week, and letting one go does not give a catch back', async () => {
    const { spot, owner, wild } = await world.wildOwner()
    for (let week = 0; week < 3; week++) {
      for (let i = 0; i < 2; i++) {
        await spot.frog(owner)
        await world.wakeBlank(owner)
      }
      await world.nextWeek(spot)
    }
    await spot.catchAll(owner)
    expectOk(await wild.release())
    expect(await spot.catch(owner)).toMatchObject({ body: { code: 'CATCH_LIMIT', frogs_left: 0 } })
  })
})

describe('spot identity', () => {
  test('a spot key cannot sign as a frog, nor a frog or blank key as a spot', async () => {
    const [spot, frog] = [await world.spot(), await world.founder()]
    const no = { status: 401, body: { code: 'UNAUTHENTICATED' } }
    expect(await frog.signed('/v1/check-in', {}, spot.memory.key)).toMatchObject(no)
    expect(await frog.signed('/v1/check-in', { animal_id: spot.memory.spotId }, spot.memory.key)).toMatchObject(no)
    for (const key of [frog.memory.key, '0b'.repeat(32)]) {
      for (const path of ['/v1/spot/quota', '/v1/spot/catch', '/v1/claw/play', '/v1/shop/quota', '/v1/shop/buy', '/v1/post/next', '/v1/post/resend']) expect(await spot.signed(path, { avatar_id: uuid() }, key)).toMatchObject(no)
      expect(await spot.signed('/v1/spot/quota', { avatar_id: uuid(), spot_id: frog.memory.animalId }, key)).toMatchObject(no)
    }
  })

  test('each kind of token fills only its own kind of object', async () => {
    const owner = uuid()
    const spotToken = expectOk(await world.operator('spot', { owner_id: owner, reason: 'x' })).body.bind_token
    const frogToken = expectOk(await world.operator('redeliver', { animal_id: await world.founderId(), new_owner_id: owner, reason: 'x' })).body.bind_token
    expect(await new Shell(world, owner).bind(spotToken)).toMatchObject({ status: 410 })
    expect(await new Spot(world, owner).bind(frogToken)).toMatchObject({ status: 410 })
  })

  test('a token works once, with a retry until the spot has used its key', async () => {
    const owner = uuid()
    const { bind_token } = expectOk(await world.operator('spot', { owner_id: owner, reason: 'x' })).body
    expect(await new Spot(world, uuid()).bind(bind_token)).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
    const spot = new Spot(world, owner)
    const first = expectOk(await spot.bind(bind_token)).body
    expect(Object.keys(first).sort()).toEqual(['ok', 'spot_id', 'spot_key'])
    expect(expectOk(await spot.bind(bind_token)).body).toEqual(first)
    expect(await new Spot(world, owner).bind(bind_token)).toMatchObject({ status: 410 })
    expectOk(await spot.quota(uuid()))
    expect(await spot.bind(bind_token)).toMatchObject({ status: 410, body: { code: 'BIND_TOKEN_INVALID' } })
  })

  test('a repeated operator request makes one spot', async () => {
    const request = { owner_id: uuid(), reason: 'x', request_id: uuid() }
    const [first, second] = [expectOk(await world.operator('spot', request)).body, expectOk(await world.operator('spot', request)).body]
    expect(second.spot_id).toBe(first.spot_id)
    const spot = new Spot(world, request.owner_id)
    expect(await spot.bind(first.bind_token)).toMatchObject({ status: 410 })
    expectOk(await spot.bind(second.bind_token))
    expect(await world.operator('spot', request)).toMatchObject({ status: 409, body: { code: 'ALREADY_DELIVERED' } })
  })

  test('a spot works after a re-rez, but not for another owner', async () => {
    const spot = await world.spot()
    spot.objectKey = uuid()
    expectOk(await spot.quota(uuid()))
    spot.owner = uuid()
    expect(await spot.catch(uuid())).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
  })

  test('a revoked spot stops, and frogs caught there still reach their owner', async () => {
    const [spot, avatar] = [await world.spot(), uuid()]
    const { animal_id } = expectOk(await spot.catch(avatar)).body
    const revoke = () => world.operator('spot/revoke', { spot_id: spot.memory.spotId, reason: 'key leaked' })
    expectOk(await revoke())
    expectOk(await revoke())
    for (const reply of [await spot.quota(avatar), await spot.catch(avatar), await spot.play(avatar), await spot.shopQuota(avatar), await spot.buy(avatar, 'home'), await spot.signed('/v1/post/next'), await spot.sendAgain(avatar)]) {
      expect(reply).toMatchObject({ status: 410, body: { code: 'SPOT_INACTIVE' } })
    }
    expect((await world.wakeBlank(avatar)).memory.animalId).toBe(animal_id)
    expect(await world.operator('spot/revoke', { spot_id: uuid(), reason: 'x' })).toMatchObject({ status: 404 })
  })
})

describe('SPOTS_ENABLED', () => {
  const caught = () => world.sql(`SELECT id FROM animals WHERE origin IN ('starter', 'wild')`)

  test('is on in the shipped settings', () => {
    expect(env.SPOTS_ENABLED).toBe('true')
  })

  test.each(['false', '', 'TRUE', '1', undefined])('%j closes catching and nothing else', async (value) => {
    const [spot, avatar] = [await world.spot(), uuid()]
    expectOk(await spot.catch(avatar))
    await world.configure({ SPOTS_ENABLED: value } as Json)
    const unknown = await spot.signed('/v1/nope')
    expect(unknown).toMatchObject({ status: 404, body: { ok: false, code: 'NOT_FOUND' } })
    expect(await spot.quota(avatar)).toEqual(unknown)
    for (const frogs of [true, false]) expect(await spot.catch(avatar, { frogs })).toEqual(unknown)
    expect(await spot.play(avatar)).toMatchObject({ body: { code: 'NO_COINS' } })
    expectOk(await spot.shopQuota(avatar))
    expectOk(await spot.buy(avatar, 'home'))
    expect(await caught()).toHaveLength(1)
    expect(await (await world.spot()).next()).toEqual([])
    expect(expectOk(await spot.sendAgain(avatar)).body.queued).toBe(1)
    expect(await (await world.wakeBlank(avatar)).state()).toMatchObject({ origin: 'starter' })
  })

  test('the Durable Object refuses on its own, even if the Worker lets a request through', async () => {
    const spot = await world.spot()
    await world.configure({ SPOTS_ENABLED: 'false' })
    world.env = { ...world.env, SPOTS_ENABLED: 'true' } // the Worker only
    expect(await spot.catch(uuid())).toMatchObject({ status: 404, body: { code: 'NOT_FOUND' } })
    expect(await caught()).toEqual([])
  })
})
