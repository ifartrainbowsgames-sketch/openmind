import { beforeEach, describe, expect, test } from 'vitest'
import { BLANK_KEY, DAY, expectOk, NEWER_BLANK_KEY, ok, Shell, T0, uuid, World } from './harness.ts'

let world: World
beforeEach(() => {
  world = new World()
})
const invalidToken = { status: 410, body: { code: 'BIND_TOKEN_INVALID' } }
const unauthenticated = { status: 401, body: { ok: false, code: 'UNAUTHENTICATED' } }
const nothing = (retry_in_s = 0) => ({ status: 404, body: { ok: false, code: 'NOTHING_PENDING', retry_in_s } })
const blank = (owner: string) => new Shell(world, owner)
async function newborn() {
  const [parent, mate] = await world.pair()
  return { parent, mate, owner: parent.owner, childId: expectOk(await parent.breed(mate)).body.child_id as string }
}
/** An avatar with two starters waiting, oldest first. */
async function twoWaiting() {
  const [spot, owner] = [await world.spot(), uuid()]
  const ids: string[] = [expectOk(await spot.catch(owner)).body.animal_id, expectOk(await spot.catch(owner)).body.animal_id]
  return { spot, owner, ids }
}

describe('claiming', () => {
  test('a blank becomes the oldest waiting frog, and stays unproven until its first check-in', async () => {
    const { parent, mate, owner, childId } = await newborn()
    const shell = blank(owner)
    const { body } = expectOk(await shell.claim())
    expect(body).toMatchObject({ animal_id: childId, stage: 'jelly', animal_key: expect.stringMatching(/^[0-9a-f]{64}$/) })
    expect((await parent.state()).undelivered).toEqual([childId])
    expectOk(await shell.checkIn())
    for (const either of [parent, mate]) expect((await either.state()).undelivered).toEqual([])
    expect(await blank(owner).claim()).toMatchObject(nothing())
  })

  test('two blanks at once get two different frogs, oldest first', async () => {
    const { owner, ids } = await twoWaiting()
    const shells = [blank(owner), blank(owner)]
    await Promise.all(shells.map(async (shell) => expectOk(await shell.claim())))
    expect(shells.map(({ memory }) => memory.animalId).sort()).toEqual([...ids].sort())
    for (const shell of shells) expectOk(await shell.checkIn())
  })

  test('one after the other, they come in the order of catching', async () => {
    const { owner, ids } = await twoWaiting()
    expect([(await world.wakeBlank(owner)).memory.animalId, (await world.wakeBlank(owner)).memory.animalId]).toEqual(ids)
  })

  test('ten blanks racing for one frog: one wins, the others learn when to try again', async () => {
    const { owner } = await newborn()
    const replies = await Promise.all(Array.from({ length: 10 }, () => blank(owner).claim()))
    expect(ok(replies)).toHaveLength(1)
    for (const reply of replies) if (reply.status !== 200) expect(reply).toMatchObject(nothing(600))
  })

  test('after a lost reply the same object gets the same frog and key, until it has used it', async () => {
    const { owner } = await twoWaiting()
    const shell = blank(owner)
    const first = expectOk(await shell.claim()).body
    world.now += 60
    expect(expectOk(await shell.claim()).body).toEqual({ ...first, server_time: world.now })
    expectOk(await shell.checkIn())
    expect(await shell.claim()).toMatchObject({ status: 409, body: { code: 'OBJECT_IN_USE' } })
  })

  test('a shell that vanished before confirming is replaced after ten minutes, and is then powerless', async () => {
    const { owner, childId } = await newborn()
    const lost = blank(owner)
    expectOk(await lost.claim())
    world.now += 599
    expect(await blank(owner).claim()).toMatchObject(nothing(1))
    world.now += 1
    const replacement = await world.wakeBlank(owner)
    expect(replacement.memory.animalId).toBe(childId)
    expect(await lost.checkIn()).toMatchObject(unauthenticated)
    expect(await lost.claim()).toMatchObject(nothing())
    expectOk(await replacement.checkIn())
  })

  test('a waiting second frog is not held up by an unconfirmed first one', async () => {
    const { owner, ids } = await twoWaiting()
    expectOk(await blank(owner).claim())
    expect((await world.wakeBlank(owner)).memory.animalId).toBe(ids[1])
  })

  test('only frogs of the avatar who owns the blank can be claimed', async () => {
    await newborn()
    expect(await blank(uuid()).claim()).toMatchObject(nothing())
  })

  test('needs a blank key: a forged owner header, a frog key or a stale signature gets nothing', async () => {
    const { parent, owner, childId } = await newborn()
    const thief = blank(uuid())
    expect(await thief.claim(BLANK_KEY, { 'x-secondlife-owner-key': owner })).toMatchObject(unauthenticated)
    const pretender = blank(owner)
    expect(await pretender.claim('ab'.repeat(32))).toMatchObject(unauthenticated)
    expect(await pretender.claim(parent.memory.key)).toMatchObject(unauthenticated)
    expect(await pretender.send('/v1/claim', { region: 'R', sent_at: world.now }, null)).toMatchObject(unauthenticated)
    expect(await pretender.send('/v1/claim', { region: 'R', sent_at: world.now - 301 }, BLANK_KEY)).toMatchObject({ status: 401, body: { code: 'CLOCK_SKEW' } })
    expect((await world.animal(childId)).status).toBe('pending_delivery')
    expect(await world.sql('SELECT * FROM claim_tries')).toEqual([]) // strangers cannot use up his tries
  })

  test('a blank key opens no other route', async () => {
    const pet = await world.founder()
    expect(await pet.signed('/v1/check-in', {}, BLANK_KEY)).toMatchObject(unauthenticated)
  })

  test('every key on the list works, and a removed one stops', async () => {
    const { owner } = await twoWaiting()
    expectOk(await blank(owner).claim(BLANK_KEY))
    await world.configure({ SPRIGLET_BLANK_KEYS: NEWER_BLANK_KEY })
    expect(await blank(owner).claim(BLANK_KEY)).toMatchObject(unauthenticated)
    expectOk(await blank(owner).claim(NEWER_BLANK_KEY))
  })

  test.each(['', 'short', `${BLANK_KEY},`])('a bad key list %j is a fault, never an open door', async (keys) => {
    await world.configure({ SPRIGLET_BLANK_KEYS: keys })
    expect(await blank(uuid()).claim('')).toMatchObject({ status: 500, body: { code: 'INTERNAL' } })
  })

  test('thirty tries an hour, then a pause; repeating after a lost reply is free', async () => {
    const { owner } = await newborn()
    const shell = blank(owner)
    for (let i = 0; i < 35; i++) expectOk(await shell.claim())
    for (let i = 0; i < 29; i++) expect(await blank(owner).claim()).toMatchObject(nothing(600))
    const limit = { status: 429, body: { ok: false, code: 'CLAIM_LIMIT', resets_at: T0 + 3600 } }
    expect(await blank(owner).claim()).toMatchObject(limit)
    expectOk(await shell.claim())
    expect(await blank(uuid()).claim()).toMatchObject(nothing()) // somebody else is not affected
    world.now = T0 + 3599
    expect(await blank(owner).claim()).toMatchObject(limit)
    world.now = T0 + 3600
    expectOk(await blank(owner).claim())
  })

  test('a child stays with the owner at birth when a parent is sold', async () => {
    const { parent, owner, childId } = await newborn()
    const buyer = uuid()
    expectOk(await parent.rerez(buyer).wake())
    expect(await blank(buyer).claim()).toMatchObject(nothing())
    expect(await parent.resend(childId)).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
    expect((await world.wakeBlank(owner)).memory.animalId).toBe(childId)
  })
})

describe('the frog post', () => {
  test('lists a newborn once, keeps quiet once told, and forgets him when he is awake', async () => {
    const { owner, childId } = await newborn()
    const post = await world.spot()
    expect(await post.next()).toEqual([{ avatar_id: owner, animal_id: childId }])
    expect(await post.next([childId])).toEqual([])
    world.now += DAY
    expect(await post.next()).toEqual([])
    expect((await world.wakeBlank(owner)).memory.animalId).toBe(childId)
  })

  test('two posts do not both send a blank, and what is not confirmed comes back after five minutes', async () => {
    const { childId } = await newborn()
    const [post, other] = [await world.spot(), await world.spot()]
    const lists = await Promise.all([post.next(), other.next()])
    expect(lists.flat()).toHaveLength(1)
    world.now += 299
    expect(await other.next()).toEqual([])
    world.now += 1
    expect((await other.next()).map(({ animal_id }) => animal_id)).toEqual([childId])
  })

  test('does not send a blank for a frog that has woken up in another one', async () => {
    const { owner } = await newborn()
    const post = await world.spot()
    await world.wakeBlank(owner)
    expect(await post.next()).toEqual([])
  })

  test('sends at most five at a time, longest waiting first', async () => {
    const post = await world.spot()
    const born: string[] = []
    for (let i = 0; i < 7; i++) {
      born.push((await newborn()).childId)
      world.now += 1
    }
    const ids = async (sent?: string[]) => (await post.next(sent)).map(({ animal_id }) => animal_id)
    const first = await ids()
    expect(first).toEqual(born.slice(0, 5))
    expect(await ids(first)).toEqual(born.slice(5))
  })

  test('caught frogs are not listed, unless their owner asks at the post', async () => {
    const { spot: post, owner, ids } = await twoWaiting()
    expect(await post.next()).toEqual([])
    expect(expectOk(await post.sendAgain(owner)).body).toEqual({ ok: true, queued: 2 })
    expect((await post.next()).map(({ animal_id }) => animal_id)).toEqual(ids)
    expect(expectOk(await post.sendAgain(uuid())).body.queued).toBe(0)
  })

  test('a parent can ask again, twice is once, and a late confirmation does not cancel it', async () => {
    const { parent, mate, childId } = await newborn()
    const post = await world.spot()
    await post.next()
    await post.next([childId])
    for (const either of [parent, mate]) expect(expectOk(await either.resend(childId)).body).toEqual({ ok: true, child_id: childId, queued: true })
    expect(await post.next([childId])).toHaveLength(1)
    expect(await post.next([childId])).toEqual([])
  })

  test('asking again is refused for a frog that is awake or not a child', async () => {
    const { parent, childId } = await newborn()
    const stranger = await world.founder()
    for (const id of [childId, stranger.memory.animalId, uuid()]) expect(await stranger.resend(id)).toMatchObject({ status: 404, body: { code: 'UNKNOWN_ANIMAL' } })
    await world.deliver(parent, childId)
    expect(await parent.resend(childId)).toMatchObject({ status: 409, body: { code: 'ALREADY_DELIVERED' } })
  })

  test.each([['text', 'x'], ['a bad ID', ['x']], ['six IDs', Array.from({ length: 6 }, uuid)]])('refuses %s in sent', async (_, sent) => {
    expect(await (await world.spot()).signed('/v1/post/next', { sent })).toMatchObject({ status: 400, body: { field: 'sent' } })
  })

  test('ignores unknown IDs in sent', async () => {
    expect(await (await world.spot()).next([uuid()])).toEqual([])
  })
})

describe('letting go', () => {
  const revoked = { status: 410, body: { ok: false, code: 'INSTANCE_REVOKED' } }

  test('ends every request, for him and for every copy, and a repeat after a lost reply is fine', async () => {
    const [pet, mate] = await world.pair()
    const copy = pet.copy()
    const requestId = uuid()
    expect(expectOk(await pet.release(requestId)).body).toEqual({ ok: true, released: true })
    expectOk(await pet.release(requestId))
    for (const reply of [await pet.release(), await pet.checkIn(), await pet.breed(mate), await pet.gift('food', 'worm'), await pet.wear(''), await copy.checkIn(), await copy.rerez().checkIn()]) {
      expect(reply).toMatchObject(revoked)
    }
    expect(await blank(pet.owner).claim()).toMatchObject(nothing())
    expect((await world.auditTypes(pet.memory.animalId)).filter((type) => type === 'released')).toHaveLength(1)
  })

  test('leaves a waiting baby alone, even when both parents go', async () => {
    const { parent, mate, owner, childId } = await newborn()
    const post = await world.spot()
    for (const either of [parent, mate]) expectOk(await either.release())
    expect(await post.next()).toEqual([{ avatar_id: owner, animal_id: childId }])
    const child = await world.wakeBlank(owner)
    expect(await child.state()).toMatchObject({ animal_id: childId, origin: 'bred', parents: [expect.any(String), expect.any(String)] })
  })

  test('is not possible for a frozen frog, or for a copy without the lease', async () => {
    const pet = await world.founder()
    const copy = pet.copy()
    expectOk(await pet.rerez().wake())
    expect(await copy.release()).toMatchObject({ status: 409, body: { code: 'LEASE_REQUIRED' } })
    await copy.checkIn()
    expect(await pet.release()).toMatchObject({ status: 423, body: { code: 'FROZEN' } })
  })

  test('can be undone by an operator only', async () => {
    const pet = await world.founder()
    expectOk(await pet.gift('food', 'worm'))
    expectOk(await pet.release())
    const { bind_token } = expectOk(await world.operator('redeliver', { animal_id: pet.memory.animalId, reason: 'released by a thief' })).body
    expect(await (await world.hatch(bind_token, pet.owner)).state()).toMatchObject({ animal_id: pet.memory.animalId, trust: 1 })
    expect(await pet.checkIn()).toMatchObject({ status: 401 })
  })
})

describe('operator redelivery', () => {
  const redeliver = (animalId: string, extra = {}) => world.operator('redeliver', { animal_id: animalId, reason: 'lost pet', ...extra })
  const token = async (animalId: string, extra = {}) => expectOk(await redeliver(animalId, extra)).body.bind_token as string

  test('restores a lost animal with its history and kills every older copy', async () => {
    const [pet, mate] = await world.pair()
    expectOk(await pet.breed(mate))
    expectOk(await pet.gift('wear', 'wizard_hat'))
    const before = await pet.state()
    const restored = await world.hatch(await token(pet.memory.animalId), pet.owner)
    const after = await restored.state()
    expect(after).toEqual({ ...before, epoch: after.epoch })
    expect(await pet.checkIn()).toMatchObject({ status: 401 })
    expect(await pet.rerez().checkIn()).toMatchObject({ status: 401 })
  })

  test('ends a quarantine and can return the animal to its rightful owner', async () => {
    const pet = await world.founder()
    const copy = pet.copy(uuid())
    expectOk(await copy.wake())
    world.now += 61
    expect(await pet.checkIn()).toMatchObject({ status: 423 })
    await world.hatch(await token(pet.memory.animalId, { new_owner_id: pet.owner }), pet.owner)
    expect(await copy.checkIn()).toMatchObject({ status: 401 })
    expect(await world.sql('SELECT resolution, resolved_at FROM quarantine_incidents')).toEqual([{ resolution: 'redelivered', resolved_at: world.now }])
  })

  test('can refill the same object after its memory was wiped', async () => {
    const pet = await world.founder()
    const { animalId } = pet.memory
    pet.memory = { animalId: '', key: '', epoch: 0 }
    expectOk(await pet.bind(await token(animalId)))
    expectOk(await pet.checkIn())
    expect(pet.memory.animalId).toBe(animalId)
  })

  test('its token works once, for one object of one owner, and is stored only as a hash', async () => {
    const [id, owner] = [await world.founderId(), uuid()]
    const [old, bindToken] = [await token(id, { new_owner_id: owner }), await token(id)]
    expect(await blank(owner).bind(old)).toMatchObject(invalidToken)
    expect(await blank(uuid()).bind(bindToken)).toMatchObject({ status: 403, body: { code: 'OWNER_MISMATCH' } })
    expect(await (await world.founder(owner)).bind(bindToken)).toMatchObject({ status: 409, body: { code: 'OBJECT_IN_USE' } })
    expect(await world.sql('SELECT 1 FROM bind_tokens WHERE token_hash = ?', bindToken)).toEqual([])
    const shells = Array.from({ length: 10 }, () => blank(owner))
    const replies = await Promise.all(shells.map((shell) => shell.bind(bindToken)))
    expect(ok(replies)).toHaveLength(1)
    for (const reply of replies) if (reply.status !== 200) expect(reply).toMatchObject(invalidToken)
    const winner = shells[replies.findIndex(({ status }) => status === 200)] as Shell
    expect(expectOk(await winner.bind(bindToken)).body).toEqual(ok(replies)[0]!.body) // its reply was lost
    expectOk(await winner.checkIn())
    expect(await winner.bind(bindToken)).toMatchObject(invalidToken)
  })

  test('a frog with an unused token waits for it, for seven days, and can be claimed afterwards', async () => {
    const { owner, childId } = await newborn()
    const bindToken = await token(childId)
    world.now = T0 + 7 * DAY - 1
    expect(await blank(owner).claim()).toMatchObject(nothing())
    world.now += 1
    expect(await blank(owner).bind(bindToken)).toMatchObject(invalidToken)
    expect((await world.wakeBlank(owner)).memory.animalId).toBe(childId)
  })
})
