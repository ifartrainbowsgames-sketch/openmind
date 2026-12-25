import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { PGlite } from '@electric-sql/pglite'
import type { Deps } from '../src/animals.ts'
import { readContractFiles, toContracts } from '../src/contracts.ts'
import type { Db } from '../src/db.ts'
import { insertFounders } from '../src/founders.ts'
import type { Genotype } from '../src/genetics.ts'
import { createHandler, type HttpConfig } from '../src/http.ts'
import { migrate } from '../src/migrate.ts'
import { sha256Hex, sign } from '../src/signing.ts'

export const T0 = Date.UTC(2027, 0, 1) / 1000
export const OPERATOR_TOKEN = 'operator-token-for-tests'
export const MASTER_KEY = Buffer.alloc(32, 7)
export const REGION = 'Test Region'

// A test may read any field of a JSON reply; the assertions say what it must be.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Json = Record<string, any>
export interface Reply {
  status: number
  body: Json
  bytes: number
}

export function readFixture(name: string): Json {
  return JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), 'utf8')) as Json
}

export const GENOTYPE = readFixture('inheritance.v1.json').parents.mixedOne as Genotype

/** An in-process Postgres with the real migrations applied. */
export async function pgliteDb(): Promise<Db & { close(): Promise<void> }> {
  const pg = new PGlite()
  await migrate((fn) =>
    pg.transaction(async (tx) => {
      await fn(
        (sql) => tx.exec(sql),
        async (sql, params) => (await tx.query(sql, params)).rows,
      )
    }),
  )
  return {
    tx: (fn) => pg.transaction((tx) => fn(async <Row>(sql: string, params?: unknown[]) => (await tx.query(sql, params)).rows as Row[])),
    close: () => pg.close(),
  }
}

export class World {
  now = T0
  /** Unexpected errors the server logged. Tests that provoke one must clear it. */
  errors: unknown[] = []
  refusals: string[] = []
  readonly deps: Deps
  readonly config: HttpConfig = {
    shard: 'Testing',
    operators: { alice: sha256Hex(OPERATOR_TOKEN) },
    onError: (error) => this.errors.push(error),
    onRefusal: (path, { code }) => this.refusals.push(`${path} ${code}`),
  }
  #draws = 0
  #minted = 0

  constructor(db: Db) {
    this.deps = {
      db,
      contracts: toContracts(readContractFiles()),
      masterKey: MASTER_KEY,
      now: () => new Date(this.now * 1000),
      randomBytes: (size) => this.random(size),
    }
  }

  random(size: number): Buffer {
    return createHash('sha512').update(`draw ${this.#draws++}`).digest().subarray(0, size)
  }

  uuid(): string {
    return this.random(16).toString('hex').replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5')
  }

  query<Row = Json>(sql: string, params?: unknown[]): Promise<Row[]> {
    return this.deps.db.tx((q) => q<Row>(sql, params))
  }

  async fetch(request: Request): Promise<Reply> {
    const response = await createHandler(this.deps, this.config)(request)
    const text = await response.text()
    return { status: response.status, body: JSON.parse(text) as Json, bytes: Buffer.byteLength(text) }
  }

  operator(path: string, body?: Json, token = OPERATOR_TOKEN): Promise<Reply> {
    return this.fetch(
      new Request(`http://spriglet.test/v1/admin/${path}`, {
        method: body ? 'POST' : 'GET',
        headers: { authorization: `Bearer ${token}` },
        body: body && JSON.stringify(body),
      }),
    )
  }

  /**
   * One launch founder with chosen genes, which no route allows. The first call
   * marks the batch released, so a world that mints cannot release it for real.
   */
  async mint(ownerId: string, genotype: Genotype = GENOTYPE): Promise<string> {
    const number = ++this.#minted
    return this.deps.db.tx(async (q) => {
      if (number === 1) await q(`update spriglet.founder_batches set seed = 'test', owner_id = $1, released_at = $2 where id = 'launch'`, [ownerId, this.deps.now()])
      const [id] = await insertFounders(this.deps, q, { batch: 'launch', ownerId, founders: [{ number, genotype }], operator: 'alice', reason: 'test' })
      return id as string
    })
  }

  /** A founder that is rezzed, bound and confirmed. */
  async founder(owner = this.uuid(), genotype: Genotype = GENOTYPE): Promise<Shell> {
    const { body } = await this.operator('redeliver', { animal_id: await this.mint(owner, genotype), reason: 'first delivery' })
    const shell = new Shell(this, owner)
    expectOk(await shell.bind(body.bind_token as string))
    expectOk(await shell.checkIn())
    return shell
  }

  async pair(): Promise<[Shell, Shell]> {
    const first = await this.founder()
    return [first, await this.founder(first.owner)]
  }

  /** Delivers a newborn into a fresh shell, the way a parent's script does. */
  async deliver(parent: Shell, childId: string): Promise<Shell> {
    const { body } = expectOk(await parent.delivery(childId))
    const child = new Shell(this, parent.owner)
    expectOk(await child.bind(body.bind_token as string))
    expectOk(await child.checkIn())
    return child
  }

  async animal(id: string): Promise<Json> {
    return (await this.query('select * from spriglet.animals where id = $1', [id]))[0] as Json
  }

  async auditTypes(id: string): Promise<string[]> {
    const rows = await this.query<{ type: string }>('select type from spriglet.audit_events where animal_id = $1 order by id', [id])
    return rows.map((row) => row.type)
  }
}

/**
 * A simulated in-world object. `memory` stands for its linkset data, which
 * survives script resets, transfers and copying; `objectKey` survives none of a re-rez.
 */
export class Shell {
  readonly world: World
  owner: string
  region = REGION
  objectKey: string
  memory = { animalId: '', key: '', epoch: 0 }

  constructor(world: World, owner: string) {
    this.world = world
    this.owner = owner
    this.objectKey = world.uuid()
  }

  /** Taken into inventory and rezzed again. */
  rerez(owner = this.owner): this {
    this.objectKey = this.world.uuid()
    this.owner = owner
    return this
  }

  /** What a region rollback leaves behind: a second object with the same memory. */
  copy(owner = this.owner): Shell {
    const twin = new Shell(this.world, owner)
    twin.memory = { ...this.memory }
    return twin
  }

  async bind(token: string): Promise<Reply> {
    const reply = await this.send('/v1/bind', { bind_token: token, region: this.region }, null)
    if (reply.status === 200) this.memory = { animalId: reply.body.animal_id, key: reply.body.animal_key, epoch: reply.body.epoch }
    return reply
  }

  async checkIn({ loseReply = false } = {}): Promise<Reply> {
    const reply = await this.signed('/v1/check-in')
    if (reply.status === 200 && !loseReply) this.memory.epoch = reply.body.epoch
    return reply
  }

  /** Checks in, then proves it stored the epoch it was given. */
  async wake(): Promise<Reply> {
    const first = await this.checkIn()
    return first.status === 200 ? this.checkIn() : first
  }

  breed(partner: Shell, requestId = this.world.uuid(), extra: Json = {}): Promise<Reply> {
    return this.signed('/v1/breed', {
      partner_id: partner.memory.animalId,
      request_id: requestId,
      ruleset_version: this.world.deps.contracts.rulesetVersion,
      ...extra,
    })
  }

  delivery(childId: string): Promise<Reply> {
    return this.signed('/v1/delivery', { child_id: childId })
  }

  signed(path: string, fields: Json = {}, key = this.memory.key): Promise<Reply> {
    const common = { animal_id: this.memory.animalId, epoch: this.memory.epoch, region: this.region, sent_at: this.world.now }
    return this.send(path, { ...common, ...fields }, key)
  }

  send(path: string, fields: Json, key: string | null, headers: Record<string, string> = {}): Promise<Reply> {
    const body = JSON.stringify(fields)
    const signature = key === null ? {} : { 'x-spriglet-signature': sign(key, { path, objectKey: this.objectKey, ownerId: this.owner, body }) }
    return this.world.fetch(
      new Request(`http://spriglet.test${path}`, {
        method: 'POST',
        headers: {
          'x-secondlife-shard': 'Testing',
          'x-secondlife-object-key': this.objectKey,
          'x-secondlife-owner-key': this.owner,
          ...signature,
          ...headers,
        },
        body,
      }),
    )
  }
}

export function expectOk(reply: Reply): Reply {
  if (reply.status !== 200) throw new Error(`Expected 200, got ${reply.status} ${JSON.stringify(reply.body)}`)
  return reply
}
