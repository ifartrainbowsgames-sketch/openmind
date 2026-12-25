/** What the Durable Object does with a request the Worker has already checked for size, grid and headers. */
import { inspect, redeliver, resolveQuarantine } from './admin.ts'
import { findAnimal, type Caller, type Tx } from './animals.ts'
import { breed } from './breeding.ts'
import { play } from './claw.ts'
import { bind, claim, nextForPost, resend, resendAll } from './delivery.ts'
import { Refusal } from './errors.ts'
import { publishedFounders, releaseFounders } from './founders.ts'
import { gift, wear } from './gifts.ts'
import { flag, id, integer, invalid, oneOf, optionalId, parseBody, text, uuidOf, type Body } from './input.ts'
import { checkIn, release } from './lease.ts'
import { BUGS, CLOTHES, POST_BATCH, SHOP, SOUP } from './rules.ts'
import { buy, grantFreeHome, shopQuota } from './shop.ts'
import { bindSpot, catchOne, createSpot, findSpot, quota, requireSpot, revokeSpot, spotKey, type SpotCaller } from './spots.ts'
import { objectKeyFor, verify } from './signing.ts'

export type Call =
  | { kind: 'public'; path: string }
  | { kind: 'operator'; path: string; method: string; operator: string; body: string }
  | { kind: 'object'; path: string; objectKey: string; ownerId: string; signature: string; body: string }
type ObjectCall = Extract<Call, { kind: 'object' }>

const MAX_CLOCK_SKEW_S = 300
const GIFTS: Record<string, string[]> = { food: [...BUGS, SOUP], treat: BUGS, meal: BUGS, wear: CLOTHES }

/** Routes whose token is the credential. */
export const BIND_ROUTES = ['/v1/bind', '/v1/spot/bind']

const ANIMAL_ROUTES: Record<string, (tx: Tx, caller: Caller, body: Body) => object> = {
  '/v1/check-in': checkIn,
  '/v1/breed': (tx, caller, body) =>
    breed(tx, caller, { partnerId: id(body, 'partner_id'), requestId: id(body, 'request_id'), rulesetVersion: text(body, 'ruleset_version', 64) }),
  '/v1/resend': (tx, caller, body) => resend(tx, caller, id(body, 'child_id')),
  '/v1/gift': (tx, caller, body) => {
    const kind = oneOf(body, 'kind', ['food', 'treat', 'meal', 'wear'] as const)
    return gift(tx, caller, { requestId: id(body, 'request_id'), kind, itemCode: oneOf(body, 'item_code', GIFTS[kind] ?? []) })
  },
  '/v1/wear': (tx, caller, body) => wear(tx, caller, id(body, 'request_id'), oneOf(body, 'item_code', ['', ...CLOTHES])),
  '/v1/release': (tx, caller, body) => release(tx, caller, id(body, 'request_id')),
}

const SPOT_ROUTES: Record<string, (tx: Tx, caller: SpotCaller, body: Body) => object> = {
  '/v1/spot/quota': (tx, _, body) => quota(tx, id(body, 'avatar_id')),
  '/v1/spot/catch': (tx, caller, body) => catchOne(tx, caller, { avatarId: id(body, 'avatar_id'), requestId: id(body, 'request_id'), frogs: flag(body, 'frogs') }),
  '/v1/claw/play': (tx, { spotId }, body) => play(tx, spotId, id(body, 'avatar_id'), id(body, 'request_id'), flag(body, 'hit')),
  '/v1/shop/quota': (tx, _, body) => shopQuota(tx, id(body, 'avatar_id')),
  '/v1/shop/buy': (tx, { spotId }, body) => buy(tx, spotId, id(body, 'avatar_id'), id(body, 'request_id'), oneOf(body, 'item_code', Object.keys(SHOP))),
  '/v1/post/next': (tx, _, body) => nextForPost(tx, sentIds(body)),
  '/v1/post/resend': (tx, _, body) => resendAll(tx, id(body, 'avatar_id')),
}

const CLAIM_ROUTE = '/v1/claim'
const OBJECT_ROUTES = [...BIND_ROUTES, CLAIM_ROUTE, ...Object.keys(ANIMAL_ROUTES), ...Object.keys(SPOT_ROUTES)]
/** Closed with SPOTS_ENABLED off. The post, the claw machine, the shop and all identities go on. */
const CATCH_ROUTES = ['/v1/spot/quota', '/v1/spot/catch']
export const objectRoutes = (spotsEnabled: boolean) => OBJECT_ROUTES.filter((path) => spotsEnabled || !CATCH_ROUTES.includes(path))

function sentIds(body: Body): string[] {
  const { sent = [] } = body
  if (!Array.isArray(sent) || sent.length > POST_BATCH) throw invalid('sent')
  return sent.map((value: unknown) => uuidOf(value, 'sent'))
}

/** Returns a reply, or a Refusal whose writes must be kept. A thrown Refusal undoes everything. */
export function dispatch(tx: Tx, call: Call): object {
  if (call.kind === 'public') return call.path === '/health' ? {} : publishedFounders(tx)
  if (call.kind === 'operator') return operatorRoute(tx, call)

  const { path, objectKey, ownerId } = call
  if (!objectRoutes(tx.spotsEnabled).includes(path)) throw new Refusal('NOT_FOUND')
  const body = parseBody(call.body)
  if (BIND_ROUTES.includes(path)) {
    const request = { token: text(body, 'bind_token', 64), objectKey, ownerId, region: text(body, 'region', 255) }
    return path === '/v1/bind' ? bind(tx, request) : bindSpot(tx, request)
  }
  if (path === CLAIM_ROUTE) {
    authenticate(tx, call, body, tx.blankKeys)
    return claim(tx, { objectKey, ownerId, region: text(body, 'region', 255) })
  }
  const spotRoute = SPOT_ROUTES[path]
  if (spotRoute) {
    const spotId = id(body, 'spot_id')
    authenticate(tx, call, body, findSpot(tx, spotId) ? [spotKey(tx, spotId)] : [])
    const caller = { spotId, objectKey, ownerId, region: text(body, 'region', 255) }
    requireSpot(tx, caller)
    return spotRoute(tx, caller, body)
  }
  const animalRoute = ANIMAL_ROUTES[path]
  if (!animalRoute) throw new Refusal('NOT_FOUND')
  const animalId = id(body, 'animal_id')
  const animal = findAnimal(tx, animalId)
  const sentAt = authenticate(tx, call, body, animal ? [objectKeyFor(tx.key, 'animal', animalId, animal.key_version)] : [])
  return animalRoute(tx, { animalId, objectKey, ownerId, region: text(body, 'region', 255), epoch: integer(body, 'epoch'), sentAt }, body)
}

/**
 * The X-SecondLife-* headers can be typed by anyone, so they prove nothing until a
 * signature covers them. An unknown ID gets the same answer as a bad signature, and
 * neither writes anything: strangers must not be able to fill the audit log.
 */
function authenticate(tx: Tx, { path, objectKey, ownerId, body: raw, signature }: ObjectCall, body: Body, keys: string[]): number {
  if (!keys.some((key) => verify(key, { path, objectKey, ownerId, body: raw }, signature))) throw new Refusal('UNAUTHENTICATED')
  const sentAt = integer(body, 'sent_at')
  if (Math.abs(sentAt - tx.now) > MAX_CLOCK_SKEW_S) throw new Refusal('CLOCK_SKEW', { server_time: tx.now })
  return sentAt
}

function operatorRoute(tx: Tx, { path, method, operator, body: raw }: Extract<Call, { kind: 'operator' }>): object {
  const animalPath = /^\/v1\/admin\/animals\/([^/]+)$/.exec(path)
  if (method === 'GET' && animalPath) return inspect(tx, uuidOf(animalPath[1], 'animal id'))
  if (method !== 'POST') throw new Refusal('NOT_FOUND')

  const body = parseBody(raw)
  const reason = text(body, 'reason', 500)
  switch (path) {
    case '/v1/admin/release-founders':
      return releaseFounders(tx, operator, { batch: text(body, 'batch', 64), ownerId: id(body, 'owner_id'), reason })
    case '/v1/admin/redeliver':
      return redeliver(tx, operator, id(body, 'animal_id'), reason, optionalId(body, 'new_owner_id'))
    case '/v1/admin/resolve-quarantine':
      return resolveQuarantine(tx, operator, id(body, 'animal_id'), id(body, 'survivor_object_key'), reason)
    case '/v1/admin/spot':
      return createSpot(tx, operator, { ownerId: id(body, 'owner_id'), reason, requestId: optionalId(body, 'request_id') })
    case '/v1/admin/free-home':
      return grantFreeHome(tx, operator, { avatarId: id(body, 'avatar_id'), requestId: id(body, 'request_id'), reason })
    case '/v1/admin/spot/revoke':
      return revokeSpot(tx, operator, id(body, 'spot_id'), reason)
    default:
      throw new Refusal('NOT_FOUND')
  }
}
