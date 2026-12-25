import { afterAll, afterEach, beforeAll, describe, expect, test } from 'vitest'
import { inherit, picksFrom, type Genotype } from '../src/genetics.ts'
import { expectOk, pgliteDb, readFixture, T0, World, type Json, type Reply, type Shell } from './harness.ts'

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

/**
 * The Genetics lead's scenarios, run through HTTP against the real schema. Each
 * abstract step uses the real mechanism: "transfer" is a check-in by a new owner
 * and "freeze" is an actual duplicate.
 */
describe("the Genetics lead's transaction scenarios", () => {
  const { settings, founders, scenarios } = readFixture('transactions.v1.json')

  test('assume the same limits as the vendored ruleset', () => {
    const { breedCap, maturitySeconds, cooldownSeconds } = world.deps.contracts
    expect({ breedCap, maturityDays: maturitySeconds / 86_400, cooldownDays: cooldownSeconds / 86_400 }).toEqual({
      breedCap: settings.breedCap,
      maturityDays: settings.maturityDays,
      cooldownDays: settings.cooldownDays,
    })
  })

  test.each(scenarios as Json[])('$id: $description', async ({ steps, final }) => {
    const owners = new Map<string, string>()
    const owner = (name: string) => owners.get(name) ?? owners.set(name, world.uuid()).get(name)!
    const requests = new Map<string, string>()
    const requestId = (name: string) => requests.get(name) ?? requests.set(name, world.uuid()).get(name)!
    const shells = new Map<string, Shell>()
    const children: { id: string; parent: Shell }[] = []
    const seenRequests = new Set<string>()
    const realDb = world.deps.db
    let draws = 0
    let failNextDraw = false

    for (const { id, ownerId } of founders as Json[]) shells.set(id, await world.founder(owner(ownerId)))
    const childId = (name: string) => children[Number(name.split('-')[1]) - 1]!.id
    const animalId = (name: string) => shells.get(name)?.memory.animalId ?? childId(name)
    const shellOf = async (name: string) => {
      if (!shells.has(name)) {
        const { id, parent } = children[Number(name.split('-')[1]) - 1]!
        await parent.wake()
        shells.set(name, await world.deliver(parent, id))
      }
      return shells.get(name)!
    }

    const run: Record<string, (step: Json) => Promise<unknown>> = {
      async breed({ request, pair, by, at, expect: expected }) {
        world.now = T0 + at
        const [initiator, partner] = [await shellOf(pair[0]), await shellOf(pair[1])]
        await initiator.wake()
        await partner.wake()
        expect(initiator.owner).toBe(owner(by))

        const randomBytes = world.deps.randomBytes
        world.deps.randomBytes = (size) => {
          if (size !== 32) return randomBytes(size)
          if (failNextDraw) {
            failNextDraw = false
            throw new Error('The draw failed.')
          }
          draws++
          return randomBytes(size)
        }
        const reply = await initiator.breed(partner, requestId(request))
        world.deps.randomBytes = randomBytes

        if (reply.status >= 500) {
          expect(expected.throws || expected.rejected[0] === 'BACKEND_UNAVAILABLE').toBe(true)
          world.errors = []
          return
        }
        if (expected.rejected) return expect(reply.body.reasons ?? [reply.body.code]).toEqual(expected.rejected)
        expectOk(reply)
        expect(seenRequests.has(request)).toBe(expected.replayed ?? false)
        if (!seenRequests.has(request)) children.push({ id: reply.body.child_id, parent: initiator })
        seenRequests.add(request)
        expect(reply.body.child_id).toBe(childId(expected.born))
      },
      async birthsOf({ parent, expect: expected }) {
        const { body } = expectOk(await shells.get(parent)!.checkIn())
        expect(body.undelivered).toEqual(expected.map(childId))
      },
      async transfer({ animal, to }) {
        expectOk(await shells.get(animal)!.rerez(owner(to)).wake())
      },
      async freeze({ animal }) {
        const copy = shells.get(animal)!.copy()
        expectOk(await shells.get(animal)!.rerez().wake())
        expect(await copy.checkIn()).toMatchObject({ status: 423 })
      },
      async unfreeze({ animal }) {
        const { memory, objectKey } = shells.get(animal)!
        expectOk(await world.operator('resolve-quarantine', { animal_id: memory.animalId, survivor_object_key: objectKey, reason: 'test' }))
      },
      async backend({ up }) {
        world.deps.db = up ? realDb : { tx: () => Promise.reject(new Error('The database is down.')) }
      },
      async failNextDraw() {
        failNextDraw = true
      },
    }
    for (const step of steps as Json[]) await run[step.op]!(step)

    expect(children).toHaveLength(final.births)
    expect(draws).toBe(final.draws)
    for (const [name, used] of Object.entries(final.breedsUsed)) expect((await world.animal(animalId(name))).breeds_used, name).toBe(used)
    for (const [name, by] of Object.entries(final.owners ?? {})) {
      expect((await world.animal(animalId(name))).owner_id, name).toBe(owner(by as string))
    }
    const parents = founders.map((founder: Json) => animalId(founder.id))
    const [count] = await world.query('select count(*)::int as n from spriglet.breedings where initiator_id in ($1, $2, $3) or partner_id in ($1, $2, $3)', parents)
    expect(count?.n).toBe(final.births)
  })
})

describe('a birth', () => {
  test('records identity, pedigree, genes, maturity and audit events together', async () => {
    const [a, b] = await world.pair()
    const requestId = world.uuid()
    const { body } = expectOk(await a.breed(b, requestId))
    const child = await world.animal(body.child_id)
    expect(child).toMatchObject({
      origin: 'bred',
      parent_a_id: a.memory.animalId,
      parent_b_id: b.memory.animalId,
      generation: 1,
      owner_id: a.owner,
      status: 'pending_delivery',
      breeds_used: 0,
      matures_at: new Date((T0 + 7 * 86_400) * 1000),
    })
    expect(await world.auditTypes(body.child_id)).toEqual(['born'])
    for (const parent of [a, b]) expect(await world.auditTypes(parent.memory.animalId)).toContain('bred')

    const bound = await world.deliver(a, body.child_id)
    const state = expectOk(await bound.checkIn()).body
    const names = await Promise.all([a, b].map(async (p) => expectOk(await p.checkIn()).body.name))
    expect(state).toMatchObject({ name: body.child_name, parents: names, look: body.child_look, genotype: body.child_genotype, breeds_left: 3 })
  })

  test('can be recomputed from its stored seed', async () => {
    const a = await world.founder()
    const b = await world.founder(a.owner, readFixture('inheritance.v1.json').parents.mixedTwo)
    const { body } = expectOk(await a.breed(b))
    const [row] = await world.query('select seed from spriglet.breedings where id = $1', [body.breeding_id])
    const { genes } = world.deps.contracts
    const genotypes = await Promise.all([a, b].map(async (p) => expectOk(await p.checkIn()).body.genotype as Genotype))
    expect(inherit(genotypes[0]!, genotypes[1]!, picksFrom(row?.seed, genes), genes)).toEqual(body.child_genotype)
  })

  test('is not lost when both parents are re-rezzed before the reply arrives', async () => {
    const [a, b] = await world.pair()
    const requestId = world.uuid()
    const first = expectOk(await a.breed(b, requestId))
    expectOk(await a.rerez().wake())
    expect(expectOk(await a.breed(b, requestId)).body).toEqual(first.body)
  })

  test("a buyer who inherits an old request_id does not learn the seller's child", async () => {
    const [a, b] = await world.pair()
    const requestId = world.uuid()
    expectOk(await a.breed(b, requestId))
    expectOk(await a.rerez(world.uuid()).wake())
    expect(await a.breed(b, requestId)).toMatchObject({ status: 409, body: { code: 'REQUEST_ID_REUSED' } })
    expect(expectOk(await a.checkIn()).body.undelivered).toEqual([])
  })
})

describe('a pairing is refused, and costs nothing, when', () => {
  async function refused(a: Shell, b: Shell, reply: Reply, expected: Json) {
    expect(reply.body).toMatchObject(expected)
    for (const { memory } of [a, b]) expect((await world.animal(memory.animalId)).breeds_used).toBe(0)
  }

  test('the partner belongs to someone else', async () => {
    const [a, b] = [await world.founder(), await world.founder()]
    await refused(a, b, await a.breed(b), { code: 'NOT_ELIGIBLE', reasons: ['NOT_OWNER'] })
  })

  test('it is paired with itself', async () => {
    const a = await world.founder()
    await refused(a, a, await a.breed(a), { code: 'NOT_ELIGIBLE', reasons: ['SELF_PAIR'] })
  })

  test('the player confirmed under other rules', async () => {
    const [a, b] = await world.pair()
    await refused(a, b, await a.breed(b, undefined, { ruleset_version: 'older' }), { code: 'NOT_ELIGIBLE', reasons: ['RULESET_MISMATCH'] })
  })

  test('the partner is in another region', async () => {
    const [a, b] = await world.pair()
    b.region = 'Elsewhere'
    expectOk(await b.checkIn())
    await refused(a, b, await a.breed(b), { code: 'PARTNER_NOT_PRESENT' })
  })

  test('the partner has not checked in recently', async () => {
    const [a, b] = await world.pair()
    world.now += 121
    expectOk(await a.checkIn())
    await refused(a, b, await a.breed(b), { code: 'PARTNER_NOT_PRESENT' })
  })

  test('the partner does not exist', async () => {
    const [a, b] = await world.pair()
    await refused(a, b, await a.breed(b, undefined, { partner_id: world.uuid() }), { code: 'UNKNOWN_ANIMAL' })
  })

  test('the initiator changed hands and has not checked in', async () => {
    const [a, b] = await world.pair()
    a.owner = world.uuid()
    await refused(a, b, await a.breed(b), { code: 'LEASE_REQUIRED' })
  })
})
