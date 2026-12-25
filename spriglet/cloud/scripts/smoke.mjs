/**
 * Plays one real signed session over HTTP against a local `wrangler dev`.
 * Usage: npm run smoke [-- http://127.0.0.1:8799]
 * It cannot show a birth, because taming takes four days of gifts. The tests in test/worker cover that.
 * It signs without the Worker's own code, so both sides have to agree on the protocol.
 */
import assert from 'node:assert/strict'
import { createHmac, randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'

const base = process.argv[2] ?? 'http://127.0.0.1:8799'
// It releases the only founder batch to a made-up avatar, which cannot be undone on a real server.
if (!['127.0.0.1', 'localhost'].includes(new URL(base).hostname)) throw new Error('The smoke test runs against a local server only')
const vars = readFileSync(new URL('../.dev.vars', import.meta.url), 'utf8')
const [token, blankKey] = ['SPRIGLET_OPERATOR_TOKEN', 'SPRIGLET_BLANK_KEYS'].map((name) => new RegExp(`^${name}=(\\w+)`, 'm').exec(vars)?.[1])
assert(token && blankKey, 'Run `npm run setup` first')

const GRID = 'Testing'
const HOLDER = '5a0e5a0e-0000-4000-8000-000000000001' // fixed, so the script can run again on the same data
const owner = randomUUID()
let steps = 0
const passed = (what) => console.log(`ok ${++steps}  ${what}`)

async function call(path, init, expected = 200) {
  const response = await fetch(base + path, init)
  const text = await response.text()
  assert.equal(response.status, expected, `${path}: ${text}`)
  if (!path.startsWith('/v1/admin/')) assert(Buffer.byteLength(text) < 2048, `${path}: reply too long`)
  return JSON.parse(text)
}
const admin = (path, body) =>
  call(`/v1/admin/${path}`, { method: 'POST', headers: { authorization: `Bearer ${token}`, 'x-secondlife-shard': GRID }, body: JSON.stringify({ reason: 'smoke test', ...body }) })

class SlObject {
  objectKey = randomUUID()
  /** What it says about itself in every signed request. */
  identity = {}

  post(path, fields = {}, { expected, forgedOwner, key = this.key } = {}) {
    const body = JSON.stringify({ ...this.identity, sent_at: Math.floor(Date.now() / 1000), region: 'Café Zoë ☕', ...fields })
    const headers = { 'x-secondlife-shard': GRID, 'x-secondlife-object-key': this.objectKey, 'x-secondlife-owner-key': forgedOwner ?? owner }
    if (key) headers['x-spriglet-signature'] = createHmac('sha256', key).update(`SPRIGLET1\n${path}\n${this.objectKey}\n${owner}\n${body}`).digest('base64')
    return call(path, { method: 'POST', headers, body }, expected)
  }
}
/** Stores the identity from a claim or bind, then confirms it. */
async function wake(frog, { animal_id, animal_key, epoch }) {
  frog.key = animal_key
  frog.identity = { animal_id, epoch }
  frog.state = await frog.post('/v1/check-in')
  return frog
}
const claim = async (frog = new SlObject()) => wake(frog, await frog.post('/v1/claim', {}, { key: blankKey }))
const gift = (frog, kind, item_code) => frog.post('/v1/gift', { request_id: randomUUID(), kind, item_code })

assert.deepEqual(await call('/health'), { ok: true })
passed('health')

const batch = await admin('release-founders', { batch: 'pre-alpha', owner_id: HOLDER })
assert.deepEqual([batch.founder_count, batch.sex_counts], [20, { m: 10, f: 10 }])
passed('20 founders released, ten of each sex')

// Spot, claw machine, shop and post have the same kind of identity, so one object plays them all.
const spot = new SlObject()
const bound = await spot.post('/v1/spot/bind', { bind_token: (await admin('spot', { owner_id: owner })).bind_token })
Object.assign(spot, { key: bound.spot_key, identity: { spot_id: bound.spot_id } })
const buy = (item_code, { request_id = randomUUID(), expected } = {}) => spot.post('/v1/shop/buy', { avatar_id: owner, request_id, item_code }, { expected })
assert.equal((await spot.post('/v1/shop/quota', { avatar_id: owner })).free_home, true)
assert.deepEqual(await buy('home'), { ok: true, kind: 'home', item_code: 'home', coins: 0 })
assert.deepEqual([(await spot.post('/v1/shop/quota', { avatar_id: owner })).prices.home, (await buy('home', { expected: 422 })).code], [300, 'NO_COINS'])
passed('the first home is free, the second is not')

const pull = (expected) => spot.post('/v1/spot/catch', { avatar_id: owner, request_id: randomUUID(), frogs: true }, { expected })
const caught = []
for (let i = 0; i < 8; i++) caught.push(await pull())
const of = (got) => caught.filter((one) => one.got === got)
const starters = caught.slice(0, 2)
assert.deepEqual(starters.map(({ sex }) => sex).sort(), ['f', 'm'])
assert.deepEqual([of('frog').length, of('bug').length, of('coin').length], [2, 3, 3])
assert.equal((await pull(422)).code, 'CATCH_LIMIT')
const quota = await spot.post('/v1/spot/quota', { avatar_id: owner })
assert.deepEqual([quota.frogs_left, quota.bugs_left, quota.coins_left, quota.coins, quota.pending], [0, 0, 0, 15, 2])
passed('the spot gives a boy and a girl first, then 3 bugs and 15 coins, then nothing')

const purchase = randomUUID()
for (let i = 0; i < 2; i++) assert.deepEqual(await buy('soup', { request_id: purchase }), { ok: true, kind: 'food', item_code: 'soup', coins: 5 })
passed('a soup costs 10 coins, once')

const game = { avatar_id: owner, request_id: randomUUID(), hit: true }
const prize = await spot.post('/v1/claw/play', game)
assert(['strawberry_hat', 'garden_hat'].includes(prize.item_code))
assert.equal(prize.coins, 0)
assert.deepEqual(await spot.post('/v1/claw/play', game), prize)
assert.equal((await spot.post('/v1/claw/play', { ...game, request_id: randomUUID() }, { expected: 422 })).code, 'NO_COINS')
passed('one claw game costs 5 coins and gives a hat, once')

assert.equal((await spot.post('/v1/post/resend', { avatar_id: owner })).queued, 2)
const { waiting } = await spot.post('/v1/post/next')
assert.deepEqual(waiting, starters.map(({ animal_id }) => ({ avatar_id: owner, animal_id })))
assert.deepEqual((await spot.post('/v1/post/next', { sent: waiting.map(({ animal_id }) => animal_id) })).waiting, [])
passed('"send again" makes the post list both once')

const thief = new SlObject()
assert.equal((await thief.post('/v1/claim', {}, { expected: 401, key: blankKey, forgedOwner: HOLDER })).code, 'UNAUTHENTICATED')
assert.equal((await thief.post('/v1/claim', {}, { expected: 401, key: '0'.repeat(64) })).code, 'UNAUTHENTICATED')
passed('a claim with a forged owner or a wrong key is refused')

const pair = await Promise.all([claim(), claim()])
assert.deepEqual(new Set(pair.map(({ identity }) => identity.animal_id)), new Set(starters.map(({ animal_id }) => animal_id)))
assert.equal((await new SlObject().post('/v1/claim', {}, { expected: 404, key: blankKey })).code, 'NOTHING_PENDING')
passed('two blanks at once wake up as the two starters, a third stays asleep')

const [father, mother] = pair
const pairing = () => ({ partner_id: mother.identity.animal_id, request_id: randomUUID(), ruleset_version: father.state.ruleset_version })
assert.equal((await father.post('/v1/breed', pairing(), { expected: 422 })).code, 'NOT_TAME')
passed('two shy frogs have no babies')

const present = { request_id: randomUUID(), kind: 'treat', item_code: 'moth' }
for (let i = 0; i < 2; i++) assert.equal((await father.post('/v1/gift', present)).trust, 1)
assert.deepEqual([(await gift(father, 'food', 'worm')).trust, (await gift(father, 'meal', 'worm')).trust], [2, 2])
const dressed = await gift(father, 'wear', 'wizard_hat')
assert.deepEqual([dressed.wearing, dressed.trust, dressed.gifts_left], ['wizard_hat', 3, 1])
assert.equal((await gift(father, 'wear', 'wizard_hat')).reason, 'HAVE_IT')
assert.equal((await father.post('/v1/wear', { request_id: randomUUID(), item_code: '' })).wearing, '')
passed('a retried gift counts once, a meal never does, and he keeps his hat')

const token1 = (await admin('redeliver', { animal_id: batch.founders[0].animal_id, new_owner_id: owner })).bind_token
const shell = new SlObject()
await wake(shell, await shell.post('/v1/bind', { bind_token: token1 }))
assert.equal(shell.state.origin, 'founder')
passed('an operator token brings a founder')

const request_id = randomUUID()
for (let i = 0; i < 2; i++) assert.equal((await shell.post('/v1/release', { request_id })).released, true)
assert.equal((await shell.post('/v1/check-in', {}, { expected: 410 })).code, 'INSTANCE_REVOKED')
passed('a frog that was let go is gone, and a repeat is fine')

console.log(`Smoke test passed: ${steps} steps`)
