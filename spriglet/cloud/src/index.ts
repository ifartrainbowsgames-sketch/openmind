import { DurableObject } from 'cloudflare:workers'
import type { Query } from './animals.ts'
import { Refusal, REFUSALS } from './errors.ts'
import { readBody, uuidOf } from './input.ts'
import { BIND_ROUTES, dispatch, objectRoutes, type Call } from './routes.ts'
import { migrate } from './schema.ts'
import { gridKey, safeEqual, sha256Hex } from './signing.ts'

export interface Env {
  GRID: DurableObjectNamespace<Grid>
  TIME_SCALE: string
  /** Only "true" opens catching at the spots. */
  SPOTS_ENABLED: string
  SPRIGLET_MASTER_KEY: string
  /** "name:sha256hex" of each operator's token, separated by commas. */
  SPRIGLET_OPERATORS: string
  /** The keys of all blank frogs in use, separated by commas. */
  SPRIGLET_BLANK_KEYS: string
}

export interface Answer {
  status: number
  body: string
}

/** The X-SecondLife-Shard values: the main grid and the beta grid. Each has its own Durable Object. */
const GRIDS = ['Production', 'Testing']
/** Base64 of 32 bytes. */
const SIGNATURE = /^[A-Za-z0-9+/]{43}=$/

const spotsEnabled = (env: Env) => env.SPOTS_ENABLED === 'true'

function blankKeys(env: Env): string[] {
  const keys = (env.SPRIGLET_BLANK_KEYS ?? '').split(',').map((key) => key.trim())
  if (!keys.every((key) => /^[0-9a-f]{64}$/.test(key))) throw new Error('SPRIGLET_BLANK_KEYS must be 32 random bytes as lowercase hex, or several with commas')
  return keys
}

/** Everything one grid knows. One object handles one request at a time, and each request is one transaction. */
export class Grid extends DurableObject<Env> {
  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env)
    void ctx.blockConcurrencyWhile(async () => migrate(ctx.storage))
  }

  handle(grid: string, call: Call): Answer {
    try {
      const { storage } = this.ctx
      const timeScale = Number(this.env.TIME_SCALE)
      if (!(timeScale > 0 && timeScale <= 1)) throw new Error('TIME_SCALE must be above 0 and at most 1')
      const key = gridKey(this.env.SPRIGLET_MASTER_KEY, grid)
      const q: Query = <Row>(sql: string, ...params: (string | number | null)[]) => storage.sql.exec(sql, ...params).toArray() as Row[]
      const now = Math.floor(Date.now() / 1000)
      const tx = { q, now, key, timeScale, spotsEnabled: spotsEnabled(this.env), blankKeys: blankKeys(this.env) }
      const result = storage.transactionSync(() => dispatch(tx, call))
      return result instanceof Refusal ? refused(call.path, result) : answer(200, { ok: true, ...result })
    } catch (error) {
      return failed(call.path, error)
    }
  }
}

export default {
  fetch: (request, env) => serve(request, env),
} satisfies ExportedHandler<Env>

/** Turns away whatever can be judged without the database, so that junk never reaches it. */
export async function serve(request: Request, env: Env, grids = GRIDS): Promise<Response> {
  const path = new URL(request.url).pathname
  let result: Answer
  try {
    const { grid, call } = await parse(request, path, env, grids)
    result = await env.GRID.get(env.GRID.idFromName(grid)).handle(grid, call)
  } catch (error) {
    result = failed(path, error)
  }
  return new Response(result.body, {
    status: result.status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  })
}

async function parse(request: Request, path: string, env: Env, grids: string[]): Promise<{ grid: string; call: Call }> {
  const { method, headers } = request
  const shard = headers.get('x-secondlife-shard')
  const gridFrom = (value: string | null) => {
    if (value === null || !grids.includes(value)) throw new Refusal('WRONG_GRID')
    return value
  }
  if (method === 'GET' && (path === '/health' || path === '/v1/founders')) {
    return { grid: gridFrom(shard ?? 'Production'), call: { kind: 'public', path } }
  }
  if (path.startsWith('/v1/admin/')) {
    const operator = operatorOf(env, headers)
    // An operator names the grid on every request. Guessing it could change the wrong frogs.
    return { grid: gridFrom(shard), call: { kind: 'operator', path, method, operator, body: await readBody(request) } }
  }
  if (method !== 'POST' || !objectRoutes(spotsEnabled(env)).includes(path)) throw new Refusal('NOT_FOUND')

  const grid = gridFrom(shard)
  const objectKey = uuidOf(headers.get('x-secondlife-object-key'), 'X-SecondLife-Object-Key')
  const ownerId = uuidOf(headers.get('x-secondlife-owner-key'), 'X-SecondLife-Owner-Key')
  const signature = headers.get('x-spriglet-signature') ?? ''
  if (!BIND_ROUTES.includes(path) && !SIGNATURE.test(signature)) throw new Refusal('UNAUTHENTICATED')
  return { grid, call: { kind: 'object', path, objectKey, ownerId, signature, body: await readBody(request) } }
}

function operatorOf(env: Env, headers: Headers): string {
  const presented = sha256Hex(/^Bearer (.+)$/.exec(headers.get('authorization') ?? '')?.[1] ?? '')
  for (const entry of (env.SPRIGLET_OPERATORS ?? '').split(',')) {
    const [name, tokenHash] = entry.trim().split(':')
    if (!name || !tokenHash || !/^[0-9a-f]{64}$/.test(tokenHash)) throw new Error('SPRIGLET_OPERATORS must be name:sha256hex,...')
    if (safeEqual(tokenHash, presented)) return name
  }
  throw new Refusal('UNAUTHENTICATED')
}

function answer(status: number, body: object): Answer {
  return { status, body: JSON.stringify(body) }
}

function refused(path: string, { code, detail }: Refusal): Answer {
  console.log(JSON.stringify({ level: 'info', path, refused: code, reasons: detail.reasons }))
  return answer(REFUSALS[code], { ok: false, code, ...detail })
}

/** Logs the stack only: request bodies carry bind tokens. */
function failed(path: string, error: unknown): Answer {
  if (error instanceof Refusal) return refused(path, error)
  console.error(JSON.stringify({ level: 'error', path, message: error instanceof Error ? error.stack : String(error) }))
  return answer(500, { ok: false, code: 'INTERNAL' })
}
