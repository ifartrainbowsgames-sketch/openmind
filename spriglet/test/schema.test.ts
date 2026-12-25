import { afterAll, beforeAll, describe, expect, test } from 'vitest'
import { PGlite } from '@electric-sql/pglite'
import { migrate, readMigrations, type Migration } from '../src/migrate.ts'
import { expectOk, pgliteDb, World } from './harness.ts'

/** The last line of defence: what the database refuses even if the service has a bug. */
let db: Awaited<ReturnType<typeof pgliteDb>>
let world: World
let ids: { parent: string; child: string }
beforeAll(async () => {
  db = await pgliteDb()
  world = new World(db)
  const [a, b] = await world.pair()
  ids = { parent: a.memory.animalId, child: expectOk(await a.breed(b)).body.child_id }
})
afterAll(() => db.close())

test('the allele table matches the registry', async () => {
  const rows = await world.query<{ gene: string; allele: string }>('select gene, allele from spriglet.alleles')
  const registered = world.deps.contracts.genes.flatMap(({ id, order }) => order.map((allele) => `${id}:${allele}`))
  expect(rows.map((row) => `${row.gene}:${row.allele}`).sort()).toEqual(registered.sort())
})

describe('the database refuses to', () => {
  test.each([
    ['edit an audit event', `update spriglet.audit_events set type = 'x' where animal_id = $1`, 'append-only'],
    ['delete an audit event', `delete from spriglet.audit_events where animal_id = $1`, 'append-only'],
    ['change a gene', `update spriglet.animal_genes set allele_a = allele_b where animal_id = $1`, 'append-only'],
    ['delete an animal', `delete from spriglet.animals where id = $1`, 'append-only'],
    ['change a pedigree', `update spriglet.animals set generation = generation + 1 where id = $1`, 'immutable'],
    ['skip maturity', `update spriglet.animals set matures_at = matures_at - interval '1 day' where id = $1`, 'immutable'],
    ['give back a used breed', `update spriglet.animals set breeds_used = breeds_used - 1 where id = $1`, 'never go down'],
    ['rewind an epoch', `update spriglet.animals set epoch = epoch - 1 where id = $1`, 'never go down'],
  ])('%s', async (_, sql, message) => {
    await expect(world.query(sql, [ids.parent])).rejects.toThrow(message)
  })

  test('truncate the audit log', async () => {
    await expect(world.query('truncate spriglet.audit_events')).rejects.toThrow('append-only')
  })

  test('store a second active instance for one animal', async () => {
    const insert = `insert into spriglet.instances (animal_id, object_key, epoch, held_epoch, status, owner_id, region, first_seen_at, last_seen_at)
                    values ($1, $2, 9, 9, 'active', $2, 'R', now(), now())`
    await expect(world.query(insert, [ids.parent, world.uuid()])).rejects.toThrow('instances_one_active_per_animal')
  })

  test('give a child an allele that neither parent has', async () => {
    // The parents carry BC01 and BC04 only.
    const sql = `with child as (
        insert into spriglet.animals (id, origin, parent_a_id, parent_b_id, generation, born_at, matures_at, cooldown_until, owner_id, status)
        select $1, 'bred', parent_a_id, parent_b_id, 1, now(), now(), now(), owner_id, 'pending_delivery' from spriglet.animals where id = $2
        returning id)
      select id from child`
    const forged = world.uuid()
    await world.query(sql, [forged, ids.child])
    const gene = `insert into spriglet.animal_genes (animal_id, gene, allele_a, allele_b) values ($1, 'BC', $2, 'BC01')`
    await expect(world.query(gene, [forged, 'BC02'])).rejects.toThrow('not contributed by a parent')
    await world.query(gene, [forged, 'BC04'])
  })

  test('store an allele under the wrong gene', async () => {
    const id = await world.mint(world.uuid())
    await expect(
      world.query(`insert into spriglet.animal_genes (animal_id, gene, allele_a, allele_b) values ($1, 'BC', 'PT01', 'PT01')`, [id]),
    ).rejects.toThrow()
  })
})

describe('migrations', () => {
  const apply = (pg: PGlite, migrations?: Migration[]) =>
    migrate(
      (fn) => pg.transaction((tx) => fn((sql) => tx.exec(sql), async (sql, params) => (await tx.query(sql, params)).rows)),
      migrations,
    )

  test('apply once, and refuse an edited migration', async () => {
    const pg = new PGlite()
    const migrations = readMigrations()
    expect(await apply(pg)).toEqual(migrations.map((m) => m.name))
    expect(await apply(pg)).toEqual([])
    const edited = migrations.map((m) => ({ ...m, checksum: 'different' }))
    await expect(apply(pg, edited)).rejects.toThrow('edited after it was applied')
    await pg.close()
  })

  test('leave nothing behind when one fails', async () => {
    const pg = new PGlite()
    const broken = { name: '9999_broken.sql', sql: 'create table spriglet.half_done (id int); select nonsense;', checksum: 'x' }
    await expect(apply(pg, [...readMigrations(), broken])).rejects.toThrow('nonsense')
    const { rows } = await pg.query(`select 1 from pg_namespace where nspname = 'spriglet'`)
    expect(rows).toEqual([])
    await pg.close()
  })
})
