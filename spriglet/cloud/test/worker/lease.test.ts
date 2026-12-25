import { beforeEach, describe, expect, test } from 'vitest'
import { expectOk, ok, REGION, uuid, World, type Shell } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})

const frozen = { status: 423, body: { ok: false, code: 'FROZEN' } }
const revoked = { status: 410, body: { ok: false, code: 'INSTANCE_REVOKED' } }
const statusOf = async (shell: Shell) => (await world.animal(shell.memory.animalId)).status

describe('one object, no copies', () => {
  test('checking in again renews the lease and changes nothing', async () => {
    const pet = await world.founder()
    const before = await pet.state()
    expect(await pet.state()).toEqual(before)
    expect(before.next_check_in_s).toBe(1800)
  })

  test('a re-rez keeps the identity and moves the lease', async () => {
    const pet = await world.founder()
    const before = await pet.state()
    const after = expectOk(await pet.rerez().wake()).body
    expect(after).toEqual({ ...before, epoch: before.epoch + 1 })
    expect(await world.auditTypes(pet.memory.animalId)).toContain('lease_moved')
  })

  test('many re-rezzes in a row never look like a copy', async () => {
    const pet = await world.founder()
    for (let i = 0; i < 10; i++) {
      world.now += 5
      expectOk(await pet.rerez().wake())
    }
    expect(await statusOf(pet)).toBe('active')
  })

  test('a lost reply is harmless, even if the object is then taken and re-rezzed', async () => {
    const pet = await world.founder()
    expectOk(await pet.rerez().checkIn({ loseReply: true }))
    expectOk(await pet.wake())
    expectOk(await pet.rerez().checkIn({ loseReply: true }))
    expectOk(await pet.rerez().wake())
    expect(await statusOf(pet)).toBe('active')
  })

  test('a request that was in flight during the re-rez is refused but does not freeze', async () => {
    const pet = await world.founder()
    const old = pet.copy()
    old.objectKey = pet.objectKey
    world.now += 10
    expectOk(await pet.rerez().wake())
    expect(await old.checkIn()).toMatchObject({ status: 409, body: { code: 'STALE_INSTANCE' } })
    expect(await statusOf(pet)).toBe('active')
  })

  test('a new owner is recorded with an audit event', async () => {
    const pet = await world.founder()
    const [seller, buyer] = [pet.owner, uuid()]
    expectOk(await pet.rerez(buyer).wake())
    expect((await world.animal(pet.memory.animalId)).owner_id).toBe(buyer)
    const events = await world.sql(`SELECT detail FROM audit_events WHERE subject_id = ? AND type = 'owner_changed' ORDER BY id`, pet.memory.animalId)
    expect(JSON.parse(events.at(-1)?.detail)).toEqual({ from: seller, to: buyer })
  })

  test('an epoch the backend never issued is refused, as after a database restore', async () => {
    const pet = await world.founder()
    pet.memory.epoch += 5
    expect(await pet.checkIn()).toMatchObject({ status: 409, body: { code: 'EPOCH_AHEAD' } })
    expect(await statusOf(pet)).toBe('active')
  })
})

describe('two copies', () => {
  test('a copy rezzed after the original moved on freezes the animal', async () => {
    const pet = await world.founder()
    const copy = pet.copy()
    expectOk(await pet.rerez().wake())
    expect(await copy.checkIn()).toMatchObject(frozen)
    expect(await pet.checkIn()).toMatchObject(frozen)
    expect(await statusOf(pet)).toBe('quarantined') // the refusal kept what it wrote
  })

  test('two live copies are caught as soon as the first one speaks again', async () => {
    const pet = await world.founder()
    const copy = pet.copy()
    expectOk(await copy.wake())
    world.now += 61
    expect(await pet.checkIn()).toMatchObject(frozen)
    expect(await copy.checkIn()).toMatchObject(frozen)
  })

  test('only one copy can ever transact, before and after detection', async () => {
    const [pet, mate] = await world.pair()
    const copy = pet.copy()
    expectOk(await copy.wake())
    expect(await pet.breed(mate)).toMatchObject({ status: 409, body: { code: 'LEASE_REQUIRED' } })
    expect(await pet.gift('food', 'worm')).toMatchObject({ status: 409, body: { code: 'LEASE_REQUIRED' } })
    expectOk(await copy.breed(mate))
    world.now += 61
    expect(await pet.checkIn()).toMatchObject(frozen)
    for (const either of [pet, copy]) {
      expect(await either.breed(mate)).toMatchObject(frozen)
      expect(await either.gift('food', 'worm')).toMatchObject(frozen)
    }
  })

  test("the holder's own delayed request is not a second copy", async () => {
    const pet = await world.founder()
    const before = pet.memory.epoch
    expectOk(await pet.rerez().wake())
    expect(expectOk(await pet.signed('/v1/check-in', { epoch: before, sent_at: world.now - 5 })).body.epoch).toBe(pet.memory.epoch)
    expectOk(await pet.checkIn())
    const copy = pet.copy()
    copy.memory.epoch = before
    expect(await copy.checkIn()).toMatchObject(frozen)
  })

  test("a seller's delayed check-in does not take back a pet sold in place", async () => {
    const pet = await world.founder()
    const seller = pet.owner
    world.now += 10
    pet.owner = uuid() // buying the original keeps its object key
    const buyer = pet.owner
    expectOk(await pet.checkIn())
    pet.owner = seller
    expectOk(await pet.signed('/v1/check-in', { sent_at: world.now - 5 }))
    expect((await world.animal(pet.memory.animalId)).owner_id).toBe(buyer)
  })

  test('a re-rezzed object cannot transact on an epoch it never stored', async () => {
    const [pet, mate] = await world.pair()
    expectOk(await pet.rerez().checkIn({ loseReply: true }))
    expect(await pet.breed(mate)).toMatchObject({ status: 409, body: { code: 'LEASE_REQUIRED' } })
    expectOk(await pet.wake())
    expectOk(await pet.breed(mate))
  })

  test('copies that wake together never both hold the lease', async () => {
    const [pet, mate] = await world.pair()
    const copies = [pet.copy(), pet.copy(), pet.copy()]
    await Promise.all(copies.map((copy) => copy.checkIn()))
    expect(ok(await Promise.all(copies.map((copy) => copy.breed(mate)))).length).toBeLessThanOrEqual(1)
    expect((await world.sql(`SELECT 1 FROM instances WHERE animal_id = ? AND status = 'active'`, pet.memory.animalId)).length).toBeLessThanOrEqual(1)
  })

  test('the incident records who claimed the animal and who held it', async () => {
    const pet = await world.founder()
    const thief = pet.copy(uuid())
    expectOk(await pet.rerez().wake())
    expect(await thief.checkIn()).toMatchObject(frozen)
    const { body } = expectOk(await world.operator(`animals/${pet.memory.animalId}`))
    expect(body.incidents).toHaveLength(1)
    expect(body.incidents[0]).toMatchObject({
      reason: 'epoch_older_than_proven',
      resolved_at: null,
      evidence: { claimant: { object_key: thief.objectKey, owner_id: thief.owner, region: REGION }, holder: { object_key: pet.objectKey } },
    })
    expect(body.animal.owner_id).toBe(pet.owner) // the claim did not change ownership
  })
})

describe('resolving a quarantine', () => {
  async function duplicated() {
    const pet = await world.founder()
    const copy = pet.copy()
    expectOk(await pet.rerez().wake())
    expect(await copy.checkIn()).toMatchObject(frozen)
    return { pet, copy, id: pet.memory.animalId }
  }
  const resolve = (id: string, survivor: string) => world.operator('resolve-quarantine', { animal_id: id, survivor_object_key: survivor, reason: 'original confirmed' })

  test('the survivor carries on and every other copy is revoked for good', async () => {
    const { pet, copy, id } = await duplicated()
    expectOk(await resolve(id, pet.objectKey))
    expectOk(await pet.wake())
    expect(await copy.checkIn()).toMatchObject(revoked)
    expect(await copy.rerez().checkIn()).toMatchObject(revoked)
    expectOk(await pet.checkIn())
    expectOk(await pet.rerez().wake())
    expect(await world.auditTypes(id)).toEqual(expect.arrayContaining(['quarantined', 'quarantine_resolved', 'revoked_copy_seen']))
  })

  test('a survivor that had not confirmed its last epoch is not frozen again', async () => {
    const pet = await world.founder()
    const old = pet.copy()
    expectOk(await pet.rerez().wake())
    expectOk(await pet.rerez().checkIn())
    expect(await old.checkIn()).toMatchObject(frozen)
    expectOk(await resolve(pet.memory.animalId, pet.objectKey))
    expectOk(await pet.wake())
    expect(await old.checkIn()).toMatchObject(revoked)
  })

  test('the operator may choose the copy instead', async () => {
    const { pet, copy, id } = await duplicated()
    expectOk(await resolve(id, copy.objectKey))
    expectOk(await copy.wake())
    expect(await pet.checkIn()).toMatchObject(revoked)
  })

  test('a revoked copy re-rezzed during a second quarantine stays revoked', async () => {
    const { pet, copy, id } = await duplicated()
    expectOk(await resolve(id, pet.objectKey))
    expectOk(await pet.wake())
    const second = pet.copy()
    expectOk(await pet.rerez().wake())
    expect(await second.checkIn()).toMatchObject(frozen)
    expect(await copy.rerez().checkIn()).toMatchObject(revoked)
    expect(await resolve(id, copy.objectKey)).toMatchObject({ status: 404 })
  })

  test('needs a quarantined animal and an object that was part of it', async () => {
    const pet = await world.founder()
    expect(await resolve(pet.memory.animalId, pet.objectKey)).toMatchObject({ status: 409, body: { code: 'NOT_QUARANTINED' } })
    const { id } = await duplicated()
    expect(await resolve(id, uuid())).toMatchObject({ status: 404 })
  })
})
