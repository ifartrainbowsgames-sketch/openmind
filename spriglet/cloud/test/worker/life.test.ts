import { expect, test } from 'vitest'
import { inherit, wild } from '../../src/genetics.ts'
import { starterGenes } from '../../src/spots.ts'
import { DAY, expectOk, T0, World, type Json } from './harness.ts'

test('a full life: founders, bind, check-in, a birth, delivery and every stage up to adult', async () => {
  const world = new World()
  const [father, mother] = await world.pair()
  expect(await father.state()).toMatchObject({ origin: 'founder', sex: 'm', stage: 'adult', next_stage_at: 0, generation: 0, parents: [], breeds_left: 3, trust: 10, trust_level: 2, hunger: 100, sick: false })
  expect(await mother.state()).toMatchObject({ origin: 'founder', sex: 'f', stage: 'adult' })

  const born = expectOk(await father.breed(mother)).body
  expect(Object.keys(born).sort()).toEqual(['child_id', 'child_look', 'child_name', 'child_sex', 'cooldown_until', 'ok'])
  expect(born.cooldown_until).toBe(T0 + 7 * DAY)
  const child = await world.deliver(father, born.child_id)
  const state = await child.state()
  expect(state).toMatchObject({
    animal_id: born.child_id,
    name: born.child_name,
    sex: born.child_sex,
    look: born.child_look,
    origin: 'bred',
    generation: 1,
    parents: [(await father.state()).name, (await mother.state()).name],
    born_at: T0,
    matures_at: T0 + 7 * DAY,
    breeds_left: 3,
  })

  const stages: [number, string, number][] = [[0, 'jelly', 2], [2, 'baby', 5], [5, 'kid', 7], [7, 'adult', 0]]
  for (const [day, stage, next] of stages) {
    if (day > 0) {
      world.now = T0 + day * DAY - 1
      expect((await child.state()).stage).not.toBe(stage)
    }
    world.now = T0 + day * DAY
    expect(await child.state()).toMatchObject({ stage, next_stage_at: next && T0 + next * DAY })
  }

  // The grown child can now have young of its own.
  const mate = await world.founder(father.owner, state.sex === 'm' ? 'f' : 'm')
  await world.tame(child, mate)
  const grandchild = expectOk(await child.breed(mate)).body
  expect(await world.animal(grandchild.child_id)).toMatchObject({ generation: 2 })
})

test('a child cannot breed one second before it is adult', async () => {
  const world = new World()
  const [father, mother] = await world.pair()
  const child = await world.deliver(father, expectOk(await father.breed(mother)).body.child_id)
  const mate = await world.founder(father.owner, (await child.state()).sex === 'm' ? 'f' : 'm')
  world.now = T0 + 7 * DAY - 1
  await child.checkIn()
  await mate.checkIn()
  expect(await child.breed(mate)).toMatchObject({ status: 422, body: { reasons: ['IMMATURE'] } })
})

test('TIME_SCALE shortens growing up and resting; founders stay adult', async () => {
  const world = new World()
  await world.configure({ TIME_SCALE: '0.01' })
  const [father, mother] = await world.pair()
  expect((await father.state()).stage).toBe('adult')
  const born = expectOk(await father.breed(mother)).body
  expect(born.cooldown_until).toBe(T0 + 6048)
  const child = await world.deliver(father, born.child_id)
  expect(await child.state()).toMatchObject({ stage: 'jelly', next_stage_at: T0 + 1728, matures_at: T0 + 6048 })
  world.now = T0 + 6048
  expect((await child.state()).stage).toBe('adult')
  const spot = await world.spot()
  await world.starters(spot, father.owner)
  await world.nextWeek(spot)
  await spot.frog(father.owner)
  expect(await (await world.wakeBlank(father.owner)).state()).toMatchObject({ origin: 'wild', stage: 'jelly', born_at: world.now, matures_at: world.now + 6048 })
})

test('every birth and catch can be recomputed from its stored seed', async () => {
  const world = new World()
  const [a, b] = await world.pair()
  const { child_id } = expectOk(await a.breed(b)).body
  const [{ seed }] = (await world.sql('SELECT seed FROM breedings')) as [Json]
  const genes = async (id: string) => JSON.parse((await world.animal(id)).genotype)
  const redrawn = inherit(await genes(a.memory.animalId), await genes(b.memory.animalId), seed)
  expect(redrawn).toEqual({ genotype: await genes(child_id), sex: (await world.animal(child_id)).sex })

  const spot = await world.spot()
  await world.deliver(a, child_id)
  await world.starters(spot, a.owner)
  await world.nextWeek(spot)
  await spot.frog(a.owner)
  const caught = await world.sql(`SELECT c.seed, a.origin, a.sex, a.genotype FROM catches c JOIN animals a ON a.id = c.animal_id ORDER BY a.serial`)
  expect(caught.map(({ origin }) => origin)).toEqual(['starter', 'starter', 'wild'])
  for (const { seed: drawn, origin, sex, genotype } of caught) {
    expect(JSON.parse(genotype)).toEqual(origin === 'wild' ? wild(drawn).genotype : starterGenes(drawn, sex))
    if (origin === 'wild') expect(sex).toBe(wild(drawn).sex)
  }
})
