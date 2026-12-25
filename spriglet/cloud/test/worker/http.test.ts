import { exports } from 'cloudflare:workers'
import { beforeEach, describe, expect, test } from 'vitest'
import vectors from '../../../contracts/signature-vectors.v1.json' with { type: 'json' }
import { gridKey, objectKeyFor, sign, verify } from '../../src/signing.ts'
import { CLOTHES } from '../../src/rules.ts'
import { DAY, env, expectOk, T0, uuid, World, type Reply, type Shell } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})
const unauthenticated = { status: 401, body: { ok: false, code: 'UNAUTHENTICATED' } }

describe('signatures', () => {
  test.each(vectors.vectors)('match the shared vector for $body', ({ key, signature, ...parts }) => {
    expect(sign(key, parts)).toBe(signature)
    expect(verify(key, parts, signature)).toBe(true)
    expect(verify(key, { ...parts, body: `${parts.body} ` }, signature)).toBe(false)
  })

  test('keys differ by grid, kind, ID and version', () => {
    const master = '07'.repeat(32)
    const [main, beta] = [gridKey(master, 'Production'), gridKey(master, 'Testing')]
    const keys = [objectKeyFor(main, 'animal', 'x', 1), objectKeyFor(beta, 'animal', 'x', 1), objectKeyFor(main, 'spot', 'x', 1), objectKeyFor(main, 'animal', 'y', 1), objectKeyFor(main, 'animal', 'x', 2)]
    expect(new Set(keys).size).toBe(5)
    expect(keys[0]).toMatch(/^[0-9a-f]{64}$/)
  })

  test('a non-ASCII region is signed and accepted as sent', async () => {
    const pet = await world.founder()
    pet.region = 'Café Zoë ☕'
    expectOk(await pet.checkIn())
  })
})

describe('a signed request is refused when', () => {
  test('the signature is missing, made with another key, or the owner or object header is forged', async () => {
    const [pet, other] = await world.pair()
    const before = await world.auditTypes(pet.memory.animalId)
    const send = (key: string | null, headers = {}) => pet.send('/v1/check-in', pet.common(), key, headers)
    expect(await send(null)).toMatchObject(unauthenticated)
    expect(await send(other.memory.key)).toMatchObject(unauthenticated)
    expect(await send(null, { 'x-spriglet-signature': 'not base64 at all' })).toMatchObject(unauthenticated)
    expect(await send(pet.memory.key, { 'x-secondlife-owner-key': uuid() })).toMatchObject(unauthenticated)
    expect(await send(pet.memory.key, { 'x-secondlife-object-key': uuid() })).toMatchObject(unauthenticated)
    expect(await pet.send('/v1/check-in', { ...pet.common(), animal_id: uuid() }, pet.memory.key)).toMatchObject(unauthenticated)
    expect(await world.auditTypes(pet.memory.animalId)).toEqual(before)
    expect((await world.animal(pet.memory.animalId)).owner_id).toBe(pet.owner)
  })

  test('it is older or newer than five minutes', async () => {
    const pet = await world.founder()
    for (const drift of [-301, 301]) {
      expect(await pet.signed('/v1/check-in', { sent_at: world.now + drift })).toMatchObject({ status: 401, body: { code: 'CLOCK_SKEW', server_time: world.now } })
    }
    expectOk(await pet.signed('/v1/check-in', { sent_at: world.now - 300 }))
  })
})

describe('every object route', () => {
  test('refuses an unknown grid', async () => {
    const pet = await world.founder()
    for (const shard of ['Production', '']) {
      expect(await pet.send('/v1/check-in', pet.common(), pet.memory.key, { 'x-secondlife-shard': shard })).toMatchObject({ status: 403, body: { code: 'WRONG_GRID' } })
    }
  })

  test.each([
    ['epoch', -1],
    ['epoch', 1.5],
    ['epoch', '1'],
    ['epoch', 2 ** 31],
    ['sent_at', null],
    ['region', ''],
    ['region', 'x'.repeat(256)],
    ['region', 'nul\0byte'],
    ['animal_id', "' or 1=1 --"],
    ['animal_id', '00000000-0000-0000-0000-000000000000'],
  ])('refuses %s = %j', async (field, value) => {
    const pet = await world.founder()
    expect(await pet.signed('/v1/check-in', { [field]: value })).toMatchObject({ status: 400, body: { code: 'BAD_REQUEST', field } })
  })

  test('refuses a body that is not a small JSON object', async () => {
    const post = (body: BodyInit) =>
      world.fetch(new Request('http://spriglet.test/v1/bind', { method: 'POST', headers: { 'x-secondlife-shard': world.grid, 'x-secondlife-object-key': uuid(), 'x-secondlife-owner-key': uuid() }, body }))
    const padded = (size: number) => '{"bind_token":"x","region":"R"}'.padEnd(size)
    expect(padded(4096)).toHaveLength(4096)
    for (const body of ['', '[]', 'null', '{', padded(4097), 'x'.repeat(1_000_000), new Uint8Array([0x7b, 0xff, 0x7d])]) {
      expect(await post(body)).toMatchObject({ status: 400, body: { code: 'BAD_REQUEST', field: 'body' } })
    }
    expect(await post(padded(4096))).toMatchObject({ status: 410 }) // exactly at the limit is read
  })

  test('answers in under 2048 bytes, the llHTTPRequest default', async () => {
    // The largest state there is: a bred animal with three undelivered children, all clothes and long numbers.
    const [a, b] = await world.pair()
    const child = await world.deliver(a, expectOk(await a.breed(b)).body.child_id)
    const mates: Shell[] = []
    const other = (await child.state()).sex === 'm' ? 'f' : 'm'
    for (let i = 1; i <= 3; i++) mates.push(await world.founder(a.owner, other))
    await world.tame(child, ...mates)
    const replies: Reply[] = []
    for (const [i, mate] of mates.entries()) {
      world.now = T0 + (i + 1) * 7 * DAY
      expectOk(await mate.checkIn())
      replies.push(expectOk(await child.breed(mate)))
    }
    for (const item of CLOTHES) replies.push(expectOk(await child.gift('wear', item)))
    replies.push(expectOk(await child.wear('sheriff_hat')))
    await world.sql('UPDATE animals SET trust = 99999')
    const state = expectOk(await child.checkIn())
    expect(state.body.undelivered).toHaveLength(3)
    expect(state.body.wardrobe).toHaveLength(6)
    const post = await world.spot()
    replies.push(await post.signed('/v1/post/next'), expectOk(await post.catch(child.owner)))
    replies.push(state, expectOk(await child.gift('food', 'worm')))
    // /v1/claim and /v1/bind add the key to the same state.
    // and the three names could have serials of seven digits instead of two.
    expect(state.bytes + `,"animal_key":"${'0'.repeat(64)}"`.length + 3 * 6).toBeLessThan(2048)
    for (const { bytes } of replies) expect(bytes).toBeLessThan(2048)
  })
})

describe('operator routes', () => {
  test('need a known token and a named grid', async () => {
    const request = { batch: 'pre-alpha', owner_id: uuid(), reason: 'x' }
    expect(await world.operator('release-founders', request, 'wrong')).toMatchObject(unauthenticated)
    expect(await world.operator('spot', request, '')).toMatchObject(unauthenticated)
    const noGrid = new Request('http://spriglet.test/v1/admin/spot', { method: 'POST', headers: { authorization: 'Bearer operator-token-for-tests' }, body: JSON.stringify(request) })
    expect(await world.fetch(noGrid)).toMatchObject({ status: 403, body: { code: 'WRONG_GRID' } })
  })

  test('need a reason, and record it with the operator name', async () => {
    const animal_id = await world.founderId()
    expect(await world.operator('redeliver', { animal_id })).toMatchObject({ status: 400, body: { field: 'reason' } })
    expectOk(await world.operator('redeliver', { animal_id, reason: 'sold' }))
    const { body } = expectOk(await world.operator(`animals/${animal_id}`))
    expect(body.audit[0]).toMatchObject({ type: 'delivery_opened', actor_type: 'operator', actor_id: 'alice', detail: { reason: 'sold' } })
  })
})

test('an unexpected failure answers 500 without details', async () => {
  const pet = await world.founder()
  world.env = { ...env, GRID: { idFromName: () => { throw new Error('password=hunter2') } } as never }
  const reply = await pet.checkIn()
  expect(reply).toMatchObject({ status: 500, body: { ok: false, code: 'INTERNAL' } })
  expect(JSON.stringify(reply.body)).not.toContain('hunter2')
})

test('unknown routes and methods are 404', async () => {
  const pet = await world.founder()
  expect(await pet.signed('/v1/nope')).toMatchObject({ status: 404 })
  expect(await world.get('/v1/check-in')).toMatchObject({ status: 404 })
  expect(await world.operator('nope', { reason: 'x' })).toMatchObject({ status: 404 })
})

test('the deployed entry point serves both grids and keeps them apart', async () => {
  const call = (path: string, grid: string, init: RequestInit = {}) =>
    (exports as unknown as { default: Fetcher }).default.fetch(`http://spriglet.test${path}`, { ...init, headers: { 'x-secondlife-shard': grid, authorization: 'Bearer operator-token-for-tests' } } as never)
  for (const grid of ['Production', 'Testing']) expect(await (await call('/health', grid)).json()).toEqual({ ok: true })
  expect((await call('/health', 'Elsewhere')).status).toBe(403)
  const released = await call('/v1/admin/release-founders', 'Testing', { method: 'POST', body: JSON.stringify({ batch: 'pre-alpha', owner_id: uuid(), reason: 'x' }) })
  expect(released.status).toBe(200)
  const batches = async (grid: string) => ((await (await call('/v1/founders', grid)).json()) as { batches: unknown[] }).batches.length
  expect([await batches('Testing'), await batches('Production')]).toEqual([1, 0])
})
