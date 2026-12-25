import * as admin from './admin.ts'
import type { Caller, Deps } from './animals.ts'
import { breed } from './breeding.ts'
import { bind, requestDelivery } from './delivery.ts'
import { Refusal } from './errors.ts'
import { publishedFounders, releaseFounders } from './founders.ts'
import { checkIn } from './lease.ts'
import { animalKey, safeEqual, sha256Hex, verify } from './signing.ts'

export interface HttpConfig {
  /** X-SecondLife-Shard to accept: "Production" is the main grid, "Testing" is Aditi. */
  shard: string
  /** Operator name to the SHA-256 hex of their bearer token. */
  operators: Record<string, string>
  onError: (error: unknown) => void
  onRefusal: (path: string, refusal: Refusal) => void
}

type Body = Record<string, unknown>

const MAX_BODY_BYTES = 4096
const MAX_CLOCK_SKEW_S = 300
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/
const NULL_KEY = '00000000-0000-0000-0000-000000000000'

export function createHandler(deps: Deps, config: HttpConfig): (request: Request) => Promise<Response> {
  return async (request) => {
    try {
      return reply(200, { ok: true, ...(await route(deps, config, request)) })
    } catch (error) {
      if (error instanceof Refusal) {
        config.onRefusal(new URL(request.url).pathname, error)
        return reply(error.status, { ok: false, code: error.code, ...error.detail })
      }
      config.onError(error)
      return reply(500, { ok: false, code: 'INTERNAL' })
    }
  }
}

async function route(deps: Deps, config: HttpConfig, request: Request): Promise<object> {
  const path = new URL(request.url).pathname
  if (request.method === 'GET' && path === '/healthz') {
    await deps.db.tx((q) => q('select 1'))
    return {}
  }
  if (request.method === 'GET' && path === '/v1/founders') return publishedFounders(deps)
  if (path.startsWith('/v1/admin/')) return operatorRoute(deps, operatorOf(config, request), path, request)
  if (request.method !== 'POST') throw new Refusal('NOT_FOUND')

  if (request.headers.get('x-secondlife-shard') !== config.shard) throw new Refusal('WRONG_GRID')
  const objectKey = uuidOf(request.headers.get('x-secondlife-object-key'), 'X-SecondLife-Object-Key')
  const ownerId = uuidOf(request.headers.get('x-secondlife-owner-key'), 'X-SecondLife-Owner-Key')
  const raw = await request.text()
  const body = parseBody(raw)

  if (path === '/v1/bind') {
    return bind(deps, { token: text(body, 'bind_token', 64), objectKey, ownerId, region: text(body, 'region', 255) })
  }

  const signature = request.headers.get('x-spriglet-signature') ?? ''
  const caller = await authenticate(deps, { path, objectKey, ownerId, body: raw }, body, signature)
  switch (path) {
    case '/v1/check-in':
      return checkIn(deps, caller)
    case '/v1/breed':
      return breed(deps, caller, { partnerId: id(body, 'partner_id'), requestId: id(body, 'request_id'), rulesetVersion: text(body, 'ruleset_version', 64) })
    case '/v1/delivery':
      return requestDelivery(deps, caller, id(body, 'child_id'))
    default:
      throw new Refusal('NOT_FOUND')
  }
}

async function operatorRoute(deps: Deps, operator: string, path: string, request: Request): Promise<object> {
  const animalPath = /^\/v1\/admin\/animals\/([^/]+)$/.exec(path)
  if (request.method === 'GET' && animalPath) return admin.inspect(deps, uuidOf(animalPath[1], 'animal id'))
  if (request.method !== 'POST') throw new Refusal('NOT_FOUND')

  const body = parseBody(await request.text())
  const reason = text(body, 'reason', 500)
  switch (path) {
    case '/v1/admin/release-founders':
      return releaseFounders(deps, operator, { batch: text(body, 'batch', 64), ownerId: id(body, 'owner_id'), reason })
    case '/v1/admin/redeliver':
      return admin.redeliver(deps, operator, id(body, 'animal_id'), reason, body.new_owner_id === undefined ? undefined : id(body, 'new_owner_id'))
    case '/v1/admin/resolve-quarantine':
      return admin.resolveQuarantine(deps, operator, id(body, 'animal_id'), id(body, 'survivor_object_key'), reason)
    default:
      throw new Refusal('NOT_FOUND')
  }
}

/**
 * The X-SecondLife-* headers can be typed by anyone, so they prove nothing until
 * a signature made with this animal's key covers them. A failed signature is not
 * written to the database: strangers must not be able to fill the audit log.
 */
async function authenticate(
  deps: Deps,
  parts: { path: string; objectKey: string; ownerId: string; body: string },
  body: Body,
  signature: string,
): Promise<Caller> {
  const animalId = id(body, 'animal_id')
  const [row] = await deps.db.tx((q) => q<{ key_version: number }>('select key_version from spriglet.animals where id = $1', [animalId]))
  if (!row || !verify(animalKey(deps.masterKey, animalId, row.key_version), parts, signature)) throw new Refusal('UNAUTHENTICATED')

  const sentAt = new Date(integer(body, 'sent_at') * 1000)
  if (Math.abs(sentAt.getTime() - deps.now().getTime()) > MAX_CLOCK_SKEW_S * 1000) {
    throw new Refusal('CLOCK_SKEW', { server_time: Math.floor(deps.now().getTime() / 1000) })
  }
  return { animalId, objectKey: parts.objectKey, ownerId: parts.ownerId, region: text(body, 'region', 255), epoch: integer(body, 'epoch'), sentAt }
}

function operatorOf(config: HttpConfig, request: Request): string {
  const presented = sha256Hex(/^Bearer (.+)$/.exec(request.headers.get('authorization') ?? '')?.[1] ?? '')
  const match = Object.entries(config.operators).find(([, tokenHash]) => safeEqual(tokenHash, presented))
  if (!match) throw new Refusal('UNAUTHENTICATED')
  return match[0]
}

function parseBody(raw: string): Body {
  if (Buffer.byteLength(raw) > MAX_BODY_BYTES) throw invalid('body')
  try {
    const value: unknown = JSON.parse(raw)
    if (typeof value === 'object' && value !== null && !Array.isArray(value)) return value as Body
  } catch {
    // Falls through to the refusal below.
  }
  throw invalid('body')
}

function id(body: Body, field: string): string {
  return uuidOf(body[field], field)
}

function uuidOf(value: unknown, field: string): string {
  if (typeof value !== 'string' || !UUID.test(value) || value === NULL_KEY) throw invalid(field)
  return value
}

function text(body: Body, field: string, maxLength: number): string {
  const value = body[field]
  // Postgres text cannot store NUL.
  if (typeof value !== 'string' || value.trim() === '' || value.length > maxLength || value.includes('\0')) throw invalid(field)
  return value
}

function integer(body: Body, field: string): number {
  const value = body[field]
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0 || value > 0x7fffffff) throw invalid(field)
  return value
}

function invalid(field: string): Refusal {
  return new Refusal('BAD_REQUEST', { field })
}

function reply(status: number, body: object): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  })
}
