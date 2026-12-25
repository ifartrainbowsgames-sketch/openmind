import { afterAll, afterEach, beforeAll, describe, expect, test } from 'vitest'
import { expectOk, pgliteDb, Shell, T0, World } from './harness.ts'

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

const invalidToken = { status: 410, body: { code: 'BIND_TOKEN_INVALID' } }
const newShell = (owner: string) => new Shell(world, owner)

async function newborn() {
  const [parent, mate] = await world.pair()
  const { body } = expectOk(await parent.breed(mate))
  return { parent, mate, childId: body.child_id as string }
}
const token = async (parent: Shell, childId: string) => expectOk(await parent.delivery(childId)).body.bind_token as string

describe('delivering a newborn', () => {
  test('either parent may ask, and the parents list it until it arrives', async () => {
    const { parent, mate, childId } = await newborn()
    expect(expectOk(await parent.checkIn()).body.undelivered).toEqual([childId])
    await world.deliver(mate, childId)
    expect(expectOk(await parent.checkIn()).body.undelivered).toEqual([])
  })

  test('a shell that bound but never confirmed still counts as undelivered', async () => {
    const { parent, childId } = await newborn()
    const shell = newShell(parent.owner)
    expectOk(await shell.bind(await token(parent, childId)))
    expect(expectOk(await parent.checkIn()).body.undelivered).toEqual([childId])
    expectOk(await shell.checkIn())
    expect(expectOk(await parent.checkIn()).body.undelivered).toEqual([])
  })

  test('one token fills one shell', async () => {
    const { parent, childId } = await newborn()
    const bindToken = await token(parent, childId)
    expectOk(await newShell(parent.owner).bind(bindToken))
    expect(await newShell(parent.owner).bind(bindToken)).toMatchObject(invalidToken)
  })

  test('a shell whose reply was lost gets the same identity again, until it has used it', async () => {
    const { parent, childId } = await newborn()
    const bindToken = await token(parent, childId)
    const shell = newShell(parent.owner)
    const first = expectOk(await shell.bind(bindToken))
    expect(expectOk(await shell.bind(bindToken)).body).toEqual(first.body)
    expectOk(await shell.checkIn())
    expect(await shell.bind(bindToken)).toMatchObject(invalidToken)
  })

  test('a shell that vanished before confirming can be replaced, and is then powerless', async () => {
    const { parent, childId } = await newborn()
    const firstToken = await token(parent, childId)
    const lost = newShell(parent.owner)
    expectOk(await lost.bind(firstToken))
    const replacement = await world.deliver(parent, childId)
    expect(await lost.checkIn()).toMatchObject({ status: 401 })
    // The old token must not reveal the replacement's key to the lost shell.
    expect(await lost.bind(firstToken)).toMatchObject(invalidToken)
    expectOk(await replacement.checkIn())
  })

  test('an old token stays dead even while the replacement is still unconfirmed', async () => {
    const { parent, childId } = await newborn()
    const firstToken = await token(parent, childId)
    const lost = newShell(parent.owner)
    expectOk(await lost.bind(firstToken))
    expectOk(await newShell(parent.owner).bind(await token(parent, childId)))
    expect(await lost.bind(firstToken)).toMatchObject(invalidToken)
  })

  test('asking again voids the previous token', async () => {
    const { parent, childId } = await newborn()
    const [first, second] = [await token(parent, childId), await token(parent, childId)]
    expect(await newShell(parent.owner).bind(first)).toMatchObject(invalidToken)
    expectOk(await newShell(parent.owner).bind(second))
  })

  test('is refused once a shell has confirmed', async () => {
    const { parent, childId } = await newborn()
    await world.deliver(parent, childId)
    expect(await parent.delivery(childId)).toMatchObject({ status: 409, body: { code: 'ALREADY_DELIVERED' } })
  })

  test('is refused for an animal that is not its child', async () => {
    const { childId } = await newborn()
    const stranger = await world.founder()
    expect(await stranger.delivery(childId)).toMatchObject({ status: 404 })
    expect(await stranger.delivery(stranger.memory.animalId)).toMatchObject({ status: 404 })
  })

  test("the child stays with the owner at birth when a parent is sold", async () => {
    const { parent, mate, childId } = await newborn()
    expectOk(await parent.rerez(world.uuid()).wake())
    expect(await parent.delivery(childId)).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
    await world.deliver(mate, childId)
  })

  test('a token expires, belongs to one owner, and is stored only as a hash', async () => {
    const { parent, childId } = await newborn()
    const bindToken = await token(parent, childId)
    expect(await newShell(world.uuid()).bind(bindToken)).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
    expect(await world.query('select 1 from spriglet.bind_tokens where token_hash = $1', [bindToken])).toEqual([])
    world.now += 3600
    expect(await newShell(parent.owner).bind(bindToken)).toMatchObject(invalidToken)
  })

  test('one object cannot hold two animals', async () => {
    const { parent, childId } = await newborn()
    expect(await parent.copy().send('/v1/bind', { bind_token: await token(parent, childId), region: 'R' }, null)).toMatchObject({ status: 200 })
    const again = await newborn()
    const busy = await world.founder(again.parent.owner)
    expect(await busy.bind(await token(again.parent, again.childId))).toMatchObject({ status: 409, body: { code: 'OBJECT_IN_USE' } })
  })
})

describe('the in-world defaults of D-010', () => {
  test('a parent token lasts one hour and an operator token seven days, to the second', async () => {
    for (const operator of [false, true]) {
      const { parent, childId } = await newborn()
      const issue = async () =>
        operator ? expectOk(await world.operator('redeliver', { animal_id: childId, reason: 'test' })).body.bind_token : token(parent, childId)
      const lifetime = operator ? 7 * 86_400 : 3600
      const issuedAt = world.now
      const late = await issue()
      world.now = issuedAt + lifetime
      expect(await newShell(parent.owner).bind(late)).toMatchObject(invalidToken)
      world.now = issuedAt
      const intime = await issue()
      world.now = issuedAt + lifetime - 1
      expectOk(await newShell(parent.owner).bind(intime))
      world.now = issuedAt
    }
  })

  test('pets check in every 30 minutes, and a partner seen exactly two minutes ago is present', async () => {
    const [a, b] = await world.pair()
    const state = expectOk(await a.checkIn()).body
    expect(state.next_check_in_s).toBe(1800)
    expect(state.name).toMatch(/^Spriglet #[0-9]+$/)
    world.now += 120
    expectOk(await a.checkIn())
    expectOk(await a.breed(b))
  })
})

describe('operator redelivery', () => {
  const redeliver = (animalId: string, extra = {}) => world.operator('redeliver', { animal_id: animalId, reason: 'lost pet', ...extra })

  test('restores a lost animal with its history and kills every older copy', async () => {
    const [pet, mate] = await world.pair()
    expectOk(await pet.breed(mate))
    const before = expectOk(await pet.checkIn()).body
    const { body } = expectOk(await redeliver(pet.memory.animalId))
    const restored = newShell(pet.owner)
    expectOk(await restored.bind(body.bind_token))
    const after = expectOk(await restored.checkIn()).body
    expect(after).toEqual({ ...before, epoch: after.epoch })
    expect(await pet.checkIn()).toMatchObject({ status: 401 })
    expect(await pet.rerez().checkIn()).toMatchObject({ status: 401 })
    expect((await world.animal(pet.memory.animalId)).status).toBe('active')
  })

  test('ends a quarantine and can return the animal to its rightful owner', async () => {
    const pet = await world.founder()
    const [victim, thief] = [pet.owner, world.uuid()]
    const copy = pet.copy(thief)
    expectOk(await copy.wake())
    world.now += 61
    expect(await pet.checkIn()).toMatchObject({ status: 423 })
    expect((await world.animal(pet.memory.animalId)).owner_id).toBe(thief)

    const { body } = expectOk(await redeliver(pet.memory.animalId, { new_owner_id: victim }))
    const restored = newShell(victim)
    expectOk(await restored.bind(body.bind_token))
    expectOk(await restored.checkIn())
    expect(await copy.checkIn()).toMatchObject({ status: 401 })
    const [incident] = await world.query('select resolution, resolved_at from spriglet.quarantine_incidents where animal_id = $1', [pet.memory.animalId])
    expect(incident).toMatchObject({ resolution: 'redelivered', resolved_at: new Date(world.now * 1000) })
  })

  test('can refill the same object after its memory was wiped', async () => {
    const pet = await world.founder()
    const animalId = pet.memory.animalId
    pet.memory = { animalId: '', key: '', epoch: 0 }
    const { body } = expectOk(await redeliver(animalId))
    expectOk(await pet.bind(body.bind_token))
    expectOk(await pet.checkIn())
    expect(pet.memory.animalId).toBe(animalId)
  })
})
