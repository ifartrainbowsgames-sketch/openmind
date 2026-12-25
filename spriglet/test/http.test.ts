import { afterAll, afterEach, beforeAll, describe, expect, test } from 'vitest'
import { expectOk, pgliteDb, Shell, T0, World, type Json } from './harness.ts'

let db: Awaited<ReturnType<typeof pgliteDb>>
let world: World
beforeAll(async () => {
  db = await pgliteDb()
  world = new World(db)
})
afterAll(() => db.close())
afterEach(() => {
  expect(world.errors).toEqual([])
  world.now = T0
})

const unauthenticated = { status: 401, body: { ok: false, code: 'UNAUTHENTICATED' } }
const common = (pet: Shell): Json => ({ animal_id: pet.memory.animalId, epoch: pet.memory.epoch, region: pet.region, sent_at: world.now })

describe('a signed request is refused when', () => {
  test('the signature is missing, made with another key, or covers something else', async () => {
    const [pet, other] = await world.pair()
    const body = common(pet)
    expect(await pet.send('/v1/check-in', body, null)).toMatchObject(unauthenticated)
    expect(await pet.send('/v1/check-in', body, other.memory.key)).toMatchObject(unauthenticated)
    expect(await pet.send('/v1/check-in', body, null, { 'x-spriglet-signature': 'not base64 at all' })).toMatchObject(unauthenticated)
    // Headers that say "I am someone else" are covered by the signature.
    expect(await pet.send('/v1/check-in', body, pet.memory.key, { 'x-secondlife-owner-key': world.uuid() })).toMatchObject(unauthenticated)
    expect(await pet.send('/v1/check-in', body, pet.memory.key, { 'x-secondlife-object-key': world.uuid() })).toMatchObject(unauthenticated)
  })

  test('the animal does not exist, with the same answer as a bad signature', async () => {
    const pet = await world.founder()
    expect(await pet.send('/v1/check-in', { ...common(pet), animal_id: world.uuid() }, pet.memory.key)).toMatchObject(unauthenticated)
  })

  test('it is older or newer than five minutes', async () => {
    const pet = await world.founder()
    for (const drift of [-301, 301]) {
      const reply = await pet.signed('/v1/check-in', { sent_at: world.now + drift })
      expect(reply).toMatchObject({ status: 401, body: { code: 'CLOCK_SKEW', server_time: world.now } })
    }
    expectOk(await pet.signed('/v1/check-in', { sent_at: world.now - 300 }))
  })

  test('it leaves no trace in the audit log when unauthenticated', async () => {
    const pet = await world.founder()
    const before = await world.auditTypes(pet.memory.animalId)
    await pet.send('/v1/check-in', common(pet), null)
    expect(await world.auditTypes(pet.memory.animalId)).toEqual(before)
  })
})

describe('every object route', () => {
  test('refuses the wrong grid, so beta objects cannot touch live animals', async () => {
    const pet = await world.founder()
    for (const shard of ['Production', '']) {
      const reply = await pet.send('/v1/check-in', common(pet), pet.memory.key, { 'x-secondlife-shard': shard })
      expect(reply).toMatchObject({ status: 403, body: { code: 'WRONG_GRID' } })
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
    const pet = await world.founder()
    const post = (body: string) =>
      world.fetch(
        new Request('http://spriglet.test/v1/bind', {
          method: 'POST',
          headers: { 'x-secondlife-shard': 'Testing', 'x-secondlife-object-key': pet.objectKey, 'x-secondlife-owner-key': pet.owner },
          body,
        }),
      )
    for (const body of ['', '[]', 'null', '{', JSON.stringify({ region: 'x'.repeat(5000) })]) {
      expect(await post(body)).toMatchObject({ status: 400, body: { code: 'BAD_REQUEST', field: 'body' } })
    }
  })

  test('answers in under 2048 bytes, the default llHTTPRequest limit', async () => {
    // The largest state there is: a bred animal whose three children are all undelivered.
    const [a, b] = await world.pair()
    const child = await world.deliver(a, expectOk(await a.breed(b)).body.child_id)
    for (let i = 1; i <= 3; i++) {
      world.now += 7 * 86_400
      expectOk(await b.checkIn())
      expectOk(await child.checkIn())
      const mate = i < 3 ? b : await world.founder(a.owner)
      expect(expectOk(await child.breed(mate)).bytes).toBeLessThan(2048)
    }
    const reply = expectOk(await child.checkIn())
    expect(reply.body).toMatchObject({ breeds_left: 0, parents: [expect.any(String), expect.any(String)] })
    expect(reply.body.undelivered).toHaveLength(3)
    expect(reply.bytes).toBeLessThan(2048)
  })
})

describe('operator routes', () => {
  test('need a known token', async () => {
    const request = { batch: 'launch', owner_id: world.uuid(), reason: 'x' }
    expect(await world.operator('release-founders', request, 'wrong')).toMatchObject(unauthenticated)
    expect(await world.operator(`animals/${world.uuid()}`, undefined, '')).toMatchObject(unauthenticated)
  })

  test('need a reason, and record it with the operator name', async () => {
    const animalId = await world.mint(world.uuid())
    expect(await world.operator('redeliver', { animal_id: animalId })).toMatchObject({ status: 400, body: { field: 'reason' } })
    expectOk(await world.operator('redeliver', { animal_id: animalId, reason: 'sold' }))
    const inspected = expectOk(await world.operator(`animals/${animalId}`)).body
    expect(inspected.audit[0]).toMatchObject({ type: 'delivery_opened', actor_type: 'operator', actor_id: 'alice', detail: { reason: 'sold' } })
  })
})

test('an unexpected failure answers 500 without details and is logged', async () => {
  const pet = await world.founder()
  const { db: realDb } = world.deps
  world.deps.db = { tx: () => Promise.reject(new Error('password=hunter2')) }
  const reply = await pet.checkIn()
  world.deps.db = realDb
  expect(reply).toMatchObject({ status: 500, body: { ok: false, code: 'INTERNAL' } })
  expect(JSON.stringify(reply.body)).not.toContain('hunter2')
  expect(world.errors).toHaveLength(1)
  world.errors = []
})

test('every refusal is reported by path and code, so a sudden rise can be seen', async () => {
  const pet = await world.founder()
  world.refusals = []
  await pet.breed(pet)
  await pet.signed('/v1/check-in', { epoch: -1 })
  expect(world.refusals).toEqual(['/v1/breed NOT_ELIGIBLE', '/v1/check-in BAD_REQUEST'])
})

test('unknown routes and methods are 404, and the health check reaches the database', async () => {
  const get = (path: string) => world.fetch(new Request(`http://spriglet.test${path}`))
  expect(await get('/healthz')).toMatchObject({ status: 200, body: { ok: true } })
  expect(await get('/v1/check-in')).toMatchObject({ status: 404 })
  const pet = await world.founder()
  expect(await pet.signed('/v1/nope')).toMatchObject({ status: 404 })
})
