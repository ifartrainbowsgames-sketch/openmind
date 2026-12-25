import { runInDurableObject } from 'cloudflare:test'
import { env as bindings } from 'cloudflare:workers'
import { afterEach, beforeEach, vi } from 'vitest'
import { RULESET_VERSION, type Sex } from '../../src/genetics.ts'
import { serve, type Env, type Grid } from '../../src/index.ts'
import { sign } from '../../src/signing.ts'

export const env = bindings as unknown as Env
/** Friday 1 January 2027, 00:00 UTC. The week began on Monday 28 December. */
export const T0 = Date.UTC(2027, 0, 1) / 1000
export const DAY = 86_400
export const OPERATOR_TOKEN = 'operator-token-for-tests'
/** The keys of two builds of the blank, as in vitest.config.ts. */
export const [BLANK_KEY, NEWER_BLANK_KEY] = ['0b'.repeat(32), '0c'.repeat(32)] as const
export const REGION = 'Test Region'

// A test may read any field of a JSON reply; the assertions say what it must be.
export type Json = Record<string, any>
export interface Reply {
  status: number
  body: Json
  bytes: number
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: T0 * 1000 })
})
afterEach(() => {
  vi.useRealTimers()
})

export const uuid = () => crypto.randomUUID() as string

/** A grid of its own, so tests cannot see each other's animals. */
export class World {
  readonly grid = `Test-${uuid()}`
  env: Env = env
  #founders: Record<Sex, string[]> | undefined

  /** Changes settings for this grid, in the Worker and inside its Durable Object. */
  async configure(vars: Partial<Env>): Promise<void> {
    this.env = Object.assign(Object.create(null), this.env, vars) as Env
    await runInDurableObject(env.GRID.get(env.GRID.idFromName(this.grid)), (instance) => {
      Object.defineProperty(instance, 'env', { value: this.env, configurable: true })
    })
  }

  get now(): number {
    return Math.floor(Date.now() / 1000)
  }
  set now(seconds: number) {
    vi.setSystemTime(seconds * 1000)
  }

  async fetch(request: Request): Promise<Reply> {
    const response = await serve(request, this.env, [this.grid])
    const text = await response.text()
    return { status: response.status, body: JSON.parse(text) as Json, bytes: new TextEncoder().encode(text).length }
  }

  get(path: string): Promise<Reply> {
    return this.fetch(new Request(`http://spriglet.test${path}`, { headers: { 'x-secondlife-shard': this.grid } }))
  }

  operator(path: string, body?: Json, token = OPERATOR_TOKEN): Promise<Reply> {
    return this.fetch(
      new Request(`http://spriglet.test/v1/admin/${path}`, {
        method: body ? 'POST' : 'GET',
        headers: { authorization: `Bearer ${token}`, 'x-secondlife-shard': this.grid },
        body: body && JSON.stringify(body),
      }),
    )
  }

  /** Reads or damages the database directly, behind the service's back. */
  sql<Row = Json>(sql: string, ...params: (string | number | null)[]): Promise<Row[]> {
    const stub = env.GRID.get(env.GRID.idFromName(this.grid))
    return runInDurableObject(stub, (_: Grid, state) => state.storage.sql.exec(sql, ...params).toArray() as Row[])
  }

  /** An unsold founder of the pre-alpha batch, which is released on first use. */
  async founderId(sex: Sex = 'm'): Promise<string> {
    if (!this.#founders) {
      const { body } = expectOk(await this.operator('release-founders', { batch: 'pre-alpha', owner_id: uuid(), reason: 'test' }))
      const of = (wanted: Sex) => body.founders.filter((f: Json) => f.sex === wanted).map((f: Json) => f.animal_id)
      this.#founders = { m: of('m'), f: of('f') }
    }
    return this.#founders[sex].pop() as string
  }

  /** A founder that is sold, rezzed, bound and confirmed. */
  async founder(owner = uuid(), sex: Sex = 'm'): Promise<Shell> {
    return this.adopt(await this.founderId(sex), owner)
  }

  async adopt(animalId: string, owner: string): Promise<Shell> {
    const { body } = expectOk(await this.operator('redeliver', { animal_id: animalId, new_owner_id: owner, reason: 'sold' }))
    return this.hatch(body.bind_token, owner)
  }

  /** Fills a fresh shell with a token. */
  async hatch(token: string, owner: string): Promise<Shell> {
    const shell = new Shell(this, owner)
    expectOk(await shell.bind(token))
    expectOk(await shell.checkIn())
    return shell
  }

  /** A tame pair of founders, the boy first. */
  async pair(): Promise<[Shell, Shell]> {
    const first = await this.founder()
    const second = await this.founder(first.owner, 'f')
    await this.tame(first, second)
    return [first, second]
  }

  /** Friends at once. The real way takes four days of gifts. */
  async tame(...shells: Shell[]): Promise<void> {
    for (const { memory } of shells) await this.sql('UPDATE animals SET trust = max(trust, 10) WHERE id = ?', memory.animalId)
  }

  /** The post brings a blank and the owner puts it down. */
  async deliver(parent: Shell, childId: string): Promise<Shell> {
    const shell = await this.wakeBlank(parent.owner)
    if (shell.memory.animalId !== childId) throw new Error('Another frog was waiting longer')
    return shell
  }

  /** A blank that claims its owner's oldest waiting frog and confirms. */
  async wakeBlank(owner: string): Promise<Shell> {
    const shell = new Shell(this, owner)
    expectOk(await shell.claim())
    expectOk(await shell.checkIn())
    return shell
  }

  /** A bound frog spot. A frog post is the same thing. */
  async spot(owner = uuid()): Promise<Spot> {
    const spot = new Spot(this, owner)
    expectOk(await spot.bind(expectOk(await this.operator('spot', { owner_id: owner, reason: 'test' })).body.bind_token))
    return spot
  }

  /** Both starters of an avatar, awake: the boy first. */
  async starters(spot: Spot, avatar = uuid()): Promise<[Shell, Shell]> {
    const caught = [await spot.frog(avatar), await spot.frog(avatar)]
    const shells = [await this.wakeBlank(avatar), await this.wakeBlank(avatar)] as [Shell, Shell]
    return caught[0]!.sex === 'm' ? shells : [shells[1], shells[0]]
  }

  /** Moves on to the next Monday, when everybody may catch again. */
  async nextWeek(spot: Spot): Promise<void> {
    do this.now = expectOk(await spot.quota(uuid())).body.resets_at
    while (new Date(this.now * 1000).getUTCDay() !== 1)
  }

  /** An avatar with both starters and one grown wild frog, all tame. */
  async wildOwner(): Promise<{ spot: Spot; owner: string; starters: [Shell, Shell]; wild: Shell; sex: Sex }> {
    const [spot, owner] = [await this.spot(), uuid()]
    const starters = await this.starters(spot, owner)
    await this.nextWeek(spot)
    const { sex } = await spot.frog(owner)
    const wild = await this.wakeBlank(owner)
    this.now += 7 * DAY
    await this.tame(...starters, wild)
    return { spot, owner, starters, wild, sex }
  }

  /** Coins at once. The real way brings 15 a day. */
  async coins(avatar: string, coins: number): Promise<void> {
    await this.sql('INSERT INTO purses (avatar_id, coins) VALUES (?1, ?2) ON CONFLICT (avatar_id) DO UPDATE SET coins = ?2', avatar, coins)
  }

  async animal(id: string): Promise<Json> {
    return (await this.sql('SELECT * FROM animals WHERE id = ?', id))[0] as Json
  }

  async auditTypes(id: string): Promise<string[]> {
    return (await this.sql<{ type: string }>('SELECT type FROM audit_events WHERE subject_id = ? ORDER BY id', id)).map((row) => row.type)
  }
}

abstract class SignedObject {
  readonly world: World
  owner: string
  region = REGION
  objectKey = uuid()

  constructor(world: World, owner: string) {
    this.world = world
    this.owner = owner
  }

  send(path: string, fields: Json, key: string | null, headers: Record<string, string> = {}): Promise<Reply> {
    const body = JSON.stringify(fields)
    const signature: Record<string, string> = key === null ? {} : { 'x-spriglet-signature': sign(key, { path, objectKey: this.objectKey, ownerId: this.owner, body }) }
    return this.world.fetch(
      new Request(`http://spriglet.test${path}`, {
        method: 'POST',
        headers: {
          'x-secondlife-shard': this.world.grid,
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

/** A frog. `memory` stands for its linkset data, which survives resets, transfers and copying. */
export class Shell extends SignedObject {
  memory = { animalId: '', key: '', epoch: 0 }

  /** Taken into inventory and rezzed again. */
  rerez(owner = this.owner): this {
    this.objectKey = uuid()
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

  async state(): Promise<Json> {
    return expectOk(await this.checkIn()).body
  }

  breed(partner: Shell, requestId = uuid(), extra: Json = {}): Promise<Reply> {
    return this.signed('/v1/breed', { partner_id: partner.memory.animalId, request_id: requestId, ruleset_version: RULESET_VERSION, ...extra })
  }

  /** A blank frog asks which animal it is to become. */
  async claim(key: string = BLANK_KEY, headers: Record<string, string> = {}): Promise<Reply> {
    const reply = await this.send('/v1/claim', { region: this.region, sent_at: this.world.now }, key, headers)
    if (reply.status === 200) this.memory = { animalId: reply.body.animal_id, key: reply.body.animal_key, epoch: reply.body.epoch }
    return reply
  }

  resend(childId: string): Promise<Reply> {
    return this.signed('/v1/resend', { child_id: childId })
  }

  wear(itemCode: string, requestId = uuid()): Promise<Reply> {
    return this.signed('/v1/wear', { request_id: requestId, item_code: itemCode })
  }

  release(requestId = uuid()): Promise<Reply> {
    return this.signed('/v1/release', { request_id: requestId })
  }

  gift(kind: string, itemCode: string, requestId = uuid()): Promise<Reply> {
    return this.signed('/v1/gift', { request_id: requestId, kind, item_code: itemCode })
  }

  common(): Json {
    return { animal_id: this.memory.animalId, epoch: this.memory.epoch, region: this.region, sent_at: this.world.now }
  }

  signed(path: string, fields: Json = {}, key = this.memory.key): Promise<Reply> {
    return this.send(path, { ...this.common(), ...fields }, key)
  }
}

/** A frog spot, claw machine, coin shop or frog post. */
export class Spot extends SignedObject {
  memory = { spotId: '', key: '' }

  async bind(token: string): Promise<Reply> {
    const reply = await this.send('/v1/spot/bind', { bind_token: token, region: this.region }, null)
    if (reply.status === 200) this.memory = { spotId: reply.body.spot_id, key: reply.body.spot_key }
    return reply
  }

  quota(avatarId: string): Promise<Reply> {
    return this.signed('/v1/spot/quota', { avatar_id: avatarId })
  }

  catch(avatarId: string, { frogs = true, requestId = uuid() } = {}): Promise<Reply> {
    return this.signed('/v1/spot/catch', { avatar_id: avatarId, request_id: requestId, frogs })
  }

  /** Plays on until nothing bites, and returns everything caught. */
  async catchAll(avatarId: string, options = {}): Promise<Json[]> {
    const caught: Json[] = []
    for (;;) {
      const { status, body } = await this.catch(avatarId, options)
      if (status !== 200) return caught
      caught.push(body)
    }
  }

  /** Plays on until a frog bites. */
  async frog(avatarId: string): Promise<Json> {
    for (;;) {
      const { body } = expectOk(await this.catch(avatarId))
      if (body.got === 'frog') return body
    }
  }

  play(avatarId: string, hit = true, requestId = uuid()): Promise<Reply> {
    return this.signed('/v1/claw/play', { avatar_id: avatarId, request_id: requestId, hit })
  }

  shopQuota(avatarId: string): Promise<Reply> {
    return this.signed('/v1/shop/quota', { avatar_id: avatarId })
  }

  buy(avatarId: string, itemCode: string, requestId = uuid()): Promise<Reply> {
    return this.signed('/v1/shop/buy', { avatar_id: avatarId, request_id: requestId, item_code: itemCode })
  }

  /** What the post does every 30 seconds. */
  async next(sent?: string[]): Promise<Json[]> {
    return expectOk(await this.signed('/v1/post/next', sent && { sent })).body.waiting
  }

  sendAgain(avatarId: string): Promise<Reply> {
    return this.signed('/v1/post/resend', { avatar_id: avatarId })
  }

  signed(path: string, fields: Json = {}, key = this.memory.key): Promise<Reply> {
    return this.send(path, { spot_id: this.memory.spotId, region: this.region, sent_at: this.world.now, ...fields }, key)
  }
}

export function expectOk(reply: Reply): Reply {
  if (reply.status !== 200) throw new Error(`Expected 200, got ${reply.status} ${JSON.stringify(reply.body)}`)
  return reply
}

export const ok = (replies: Reply[]) => replies.filter((reply) => reply.status === 200)
