import { afterAll, beforeAll, describe, expect, test } from 'vitest'
import { readContractFiles, toContracts } from '../src/contracts.ts'
import { dealFounders } from '../src/founders.ts'
import type { Genotype } from '../src/genetics.ts'
import { expectOk, pgliteDb, Shell, World, type Json } from './harness.ts'

const DAY = 86_400
const { genes } = toContracts(readContractFiles())

test('the shipped rules are the values frozen by D-009', async () => {
  const { ruleset } = readContractFiles()
  expect(toContracts(readContractFiles())).toMatchObject({ rulesetVersion: '1.0.0', breedCap: 3, maturitySeconds: 7 * DAY, cooldownSeconds: 7 * DAY })
  expect(ruleset.founders).toMatchObject({ launchBatch: 600, releasedAs: 'adult' })
})

describe('the deal', () => {
  test('is fixed for a given seed, so a stored release can always be recomputed', () => {
    // Computed with sha256sum and sort, not with this code.
    const dealt = dealFounders('spriglet-golden-seed', 5, genes)
    expect(dealt.flatMap((genotype) => genotype.BC)).toEqual('BC01 BC02 BC02 BC03 BC04 BC01 BC02 BC01 BC04 BC03'.split(' '))
    expect(dealt.flatMap((genotype) => genotype.ES)).toEqual('ES02 ES01 ES03 ES02 ES02 ES01 ES03 ES03 ES01 ES01'.split(' '))
  })

  test('differs by at most one copy when the copies do not divide evenly', () => {
    const counts = genes.map(({ id, order }) => {
      const copies = dealFounders('seed', 5, genes).flatMap((genotype) => genotype[id])
      return order.map((allele) => copies.filter((copy) => copy === allele).length)
    })
    for (const perAllele of counts) expect(Math.max(...perAllele) - Math.min(...perAllele)).toBeLessThanOrEqual(1)
  })
})

describe('the launch batch', () => {
  let db: Awaited<ReturnType<typeof pgliteDb>>
  let world: World
  let owner: string
  let launch: Json
  const release = (fields: Json = {}) => world.operator('release-founders', { batch: 'launch', owner_id: owner, reason: 'launch', ...fields })
  beforeAll(async () => {
    db = await pgliteDb()
    world = new World(db)
    owner = world.uuid()
    launch = expectOk(await release()).body
  })
  afterAll(async () => {
    expect(world.errors).toEqual([])
    await db.close()
  })

  test('is the 600 adults of D-009, with every allele split evenly', async () => {
    expect(launch).toMatchObject({ batch: 'launch', founder_count: 600, released_at: world.now })
    expect(launch.allele_counts).toEqual({
      BC: { BC01: 300, BC02: 300, BC03: 300, BC04: 300 },
      PT: { PT01: 300, PT02: 300, PT03: 300, PT04: 300 },
      ES: { ES01: 400, ES02: 400, ES03: 400 },
      EC: { EC01: 300, EC02: 300, EC03: 300, EC04: 300 },
      CR: { CR01: 400, CR02: 400, CR03: 400 },
      TL: { TL01: 400, TL02: 400, TL03: 400 },
    })
    const now = new Date(world.now * 1000)
    expect(
      await world.query(
        `select generation, breeds_used, matures_at, cooldown_until, owner_id, status, count(*)::int as n
         from spriglet.animals where origin = 'founder' group by 1, 2, 3, 4, 5, 6`,
      ),
    ).toEqual([{ generation: 0, breeds_used: 0, matures_at: now, cooldown_until: now, owner_id: owner, status: 'pending_delivery', n: 600 }])
  })

  test('matches a deal repeated from the stored seed', async () => {
    const [batch] = await world.query(`select seed from spriglet.founder_batches where id = 'launch'`)
    expect(launch.founders.map((founder: Json) => founder.genotype as Genotype)).toEqual(dealFounders(batch?.seed, 600, genes))
  })

  test('is published to anyone, with its exact counts and no owner or animal IDs', async () => {
    const reply = await world.fetch(new Request('http://spriglet.test/v1/founders'))
    const { allele_counts, released_at } = launch
    expect(reply).toMatchObject({ status: 200, body: { batches: [{ batch: 'launch', approval: 'D-009', released_at, founder_count: 600, allele_counts }] } })
    expect(JSON.stringify(reply.body)).not.toContain(owner)
  })

  test('is minted once: repeating the request returns the same animals', async () => {
    expect(expectOk(await release()).body).toEqual(launch)
    expect(await release({ owner_id: world.uuid() })).toMatchObject({ status: 409, body: { code: 'ALREADY_RELEASED' } })
    const [count] = await world.query(`select count(*)::int as n from spriglet.animals`)
    expect(count?.n).toBe(600)
  })

  test('is the only batch, and no route mints an animal with chosen genes', async () => {
    expect(await release({ batch: 'second' })).toMatchObject({ status: 404 })
    expect(await world.operator('founders', { owner_id: owner, genotype: launch.founders[0].genotype, reason: 'x' })).toMatchObject({ status: 404 })
  })

  test('puts the operator and the reason on every founder', async () => {
    const [row] = await world.query(
      `select count(*)::int as n from spriglet.audit_events
       where type = 'founder_created' and actor_type = 'operator' and actor_id = 'alice' and detail->>'reason' = 'launch'`,
    )
    expect(row?.n).toBe(600)
  })

  test('sells an adult that breeds at once, three times, seven days apart', async () => {
    const buyer = world.uuid()
    const shells: Shell[] = []
    for (const { animal_id } of launch.founders.slice(0, 2)) {
      const { body } = expectOk(await world.operator('redeliver', { animal_id, new_owner_id: buyer, reason: 'sold' }))
      const shell = new Shell(world, buyer)
      expect(expectOk(await shell.bind(body.bind_token)).body.breeds_left).toBe(3)
      shells.push(shell)
    }
    const [a, b] = shells as [Shell, Shell]
    const start = world.now
    const attempt = async (day: number, seconds = 0) => {
      world.now = start + day * DAY + seconds
      for (const shell of shells) expectOk(await shell.wake())
      return a.breed(b)
    }
    expectOk(await attempt(0))
    expect(await attempt(7, -1)).toMatchObject({ body: { reasons: ['ON_COOLDOWN'] } })
    expectOk(await attempt(7))
    expectOk(await attempt(14))
    expect(await attempt(21)).toMatchObject({ body: { reasons: ['NO_BREEDS_LEFT'] } })
    world.now = start
  })

  test.each([
    ['mint a 601st founder', `insert into spriglet.animals (id, origin, founder_batch, founder_number, generation, born_at, matures_at, cooldown_until, owner_id, status)
      values (gen_random_uuid(), 'founder', 'launch', 601, 0, now(), now(), now(), gen_random_uuid(), 'pending_delivery')`, 'is full'],
    ['mint a founder twice', `insert into spriglet.animals (id, origin, founder_batch, founder_number, generation, born_at, matures_at, cooldown_until, owner_id, status)
      values (gen_random_uuid(), 'founder', 'launch', 600, 0, now(), now(), now(), gen_random_uuid(), 'pending_delivery')`, 'founder_batch_founder_number'],
    ['enlarge the batch', `update spriglet.founder_batches set size = 700 where id = 'launch'`, 'never changes'],
    ['release it again', `update spriglet.founder_batches set released_at = null, seed = null, owner_id = null where id = 'launch'`, 'never changes'],
    ['delete it', `delete from spriglet.founder_batches where id = 'launch'`, 'append-only'],
  ])('the database refuses to %s', async (_, sql, message) => {
    await expect(world.query(sql)).rejects.toThrow(message)
  })
})

describe('later founder releases (D-009)', () => {
  let db: Awaited<ReturnType<typeof pgliteDb>>
  let world: World
  let start: number
  // What an approved migration would add. The API has no way to do this.
  const propose = (id: string, size: number, approval: string) =>
    world.query('insert into spriglet.founder_batches (id, size, approval) values ($1, $2, $3)', [id, size, approval])
  const release = (batch: string, day: number, seconds = 0) => {
    world.now = start + day * DAY + seconds
    return world.operator('release-founders', { batch, owner_id: '99999999-8888-4777-8666-555555555555', reason: 'test' })
  }
  const refused = (reason: string) => ({ status: 422, body: { code: 'RELEASE_NOT_ALLOWED', reason } })
  const tooEarly = refused('NEEDS_90_DAYS_OF_LIVE_DATA')
  const tooMany = refused('OVER_10_PERCENT_IN_90_DAYS')
  beforeAll(async () => {
    db = await pgliteDb()
    world = new World(db)
    start = world.now
    await propose('sixty', 60, 'D-901')
    await propose('one', 1, 'D-902')
    await propose('sixty-one', 61, 'D-903')
  })
  afterAll(async () => {
    expect(world.errors).toEqual([])
    await db.close()
  })

  test('need 90 days since the first pet went live, to the second', async () => {
    await world.mint(world.uuid())
    expect(await release('sixty', 400)).toMatchObject(tooEarly) // minted, but no pet has ever been live
    start += 400 * DAY
    world.now = start
    await world.founder()
    expect(await release('sixty', 90, -1)).toMatchObject(tooEarly)
    const { body } = expectOk(await release('sixty', 90))
    expect(body.founder_count).toBe(60)
    expect(body.allele_counts).toMatchObject({ BC: { BC01: 30, BC02: 30, BC03: 30, BC04: 30 }, TL: { TL01: 40, TL02: 40, TL03: 40 } })
  })

  test('never exceed 60 founders in any rolling 90 days', async () => {
    expect(await release('one', 90)).toMatchObject(tooMany)
    expect(await release('one', 180, -1)).toMatchObject(tooMany)
    expectOk(await release('one', 180))
    expect(await release('sixty-one', 1000)).toMatchObject(tooMany) // too big on its own, however long you wait
  })

  test('are published with their approval', async () => {
    const { body } = await world.fetch(new Request('http://spriglet.test/v1/founders'))
    expect(body.batches.map(({ batch, approval, founder_count }: Json) => [batch, approval, founder_count])).toEqual([
      ['launch', 'D-009', 600],
      ['sixty', 'D-901', 60],
      ['one', 'D-902', 1],
    ])
  })

  test.each([
    ['release a batch early, even without the service', `update spriglet.founder_batches set seed = 'x', owner_id = gen_random_uuid(), released_at = '2027-01-02' where id = 'sixty-one'`, 'NEEDS_90_DAYS_OF_LIVE_DATA'],
    ['add a batch that is already released', `insert into spriglet.founder_batches values ('x', 1, 'D-904', 'x', gen_random_uuid(), now())`, 'starts unreleased'],
    ['reuse an approval', `insert into spriglet.founder_batches (id, size, approval) values ('x', 1, 'D-009')`, 'approval'],
    ['accept a batch without a decision number', `insert into spriglet.founder_batches (id, size, approval) values ('x', 1, 'the boss said so')`, 'approval'],
    ['mint into an unreleased batch', `insert into spriglet.animals (id, origin, founder_batch, founder_number, generation, born_at, matures_at, cooldown_until, owner_id, status)
      values (gen_random_uuid(), 'founder', 'sixty-one', 1, 0, now(), now(), now(), gen_random_uuid(), 'pending_delivery')`, 'is not released'],
  ])('the database refuses to %s', async (_, sql, message) => {
    await expect(world.query(sql)).rejects.toThrow(message)
  })
})
