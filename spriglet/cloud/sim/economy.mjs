/**
 * Seeded economy simulations for ruleset 2.0.0-alpha.1, 26 weeks each.
 * Run: node spriglet/cloud/sim/economy.mjs [coins] [homes] [rooms] [pond] [--json]   (coins alone when no part is named)
 * coins: the current rules, D-029 (homes, food and hats for coins from the grass), in steps of a day.
 * homes: D-027 (a home with 2 places first, breeding only between friends), in steps of a day. Kept for comparison.
 * rooms: D-026 (starters, a separate limit on wild frogs), in steps of a day. Kept for comparison.
 * pond: D-022 (600 founders against an open pond), in steps of a week. Kept for comparison.
 */
import registry from '../../contracts/genetics/alleles.v2-alpha.json' with { type: 'json' }
import { createHash } from 'node:crypto'
import { availableParallelism } from 'node:os'
import { isMainThread, parentPort, Worker } from 'node:worker_threads'
import { founders, LOCI, wild } from '../src/genetics.ts'

const WEEKS = 26
const FOUNDERS = 600
const RUNS = 11
const CEILING = 10 * FOUNDERS
const BREEDS = { founder: 3, bred: 3, wild: 1 }
const SIZES = registry.loci.map((locus) => locus.alleles.length)
// Alleles are indexes in dominance order, so the lower index shows.
const WILD_SIZES = SIZES.map((size, gene) => (LOCI[gene] === 'GL' ? 1 : Math.ceil(size / 2)))

/**
 * residents: people at the start. players: share who use the pond. quota: share of the two weekly catches a player lands.
 * quit: share who leave each week. replaced: a newcomer without frogs takes each leaver's place.
 * usage: share of its lifetime breeds an owner means to use, as in the D-009 simulation.
 */
const base = { residents: 300, players: 0.5, quota: 0.6, quit: 0.03, replaced: false, usage: 0.5, perWeek: 2, wildBreeds: 1, hold: Infinity, singles: false, avoidWild: false }
const popular = { ...base, residents: 1000 }
const SCENARIOS = {
  'No pond (300)': { ...base, players: 0 },
  'Quiet (100)': { ...base, residents: 100, players: 0.4, quota: 0.5, quit: 0.04 },
  'Modest (300)': base,
  'Popular (1,000)': popular,
  'Hit (3,000)': { ...base, residents: 3000, players: 0.6, quota: 0.75, quit: 0.02, replaced: true },
  'All catch all (1,000)': { ...popular, players: 1, quota: 1, quit: 0 },
  'Modest, usage 75%': { ...base, usage: 0.75 },
  'Modest, founders singly': { ...base, singles: true },
  'Modest, avoid wild mates': { ...base, avoidWild: true },
  'Popular, 1 a week': { ...popular, perWeek: 1 },
  'Popular, wild cannot breed': { ...popular, wildBreeds: 0 },
  'Popular, keep 2 wild': { ...popular, hold: 2 },
  'Hit, keep 2 wild': { ...base, residents: 3000, players: 0.6, quota: 0.75, quit: 0.02, replaced: true, hold: 2 },
  'Hit, keep 2, no breeding': { ...base, residents: 3000, players: 0.6, quota: 0.75, quit: 0.02, replaced: true, hold: 2, wildBreeds: 0 },
}

const sha = (text) => createHash('sha256').update(text).digest()

/** mulberry32, seeded from SHA-256. */
function random(seed) {
  let state = sha(seed).readUInt32BE(0)
  return () => {
    state = (state + 0x6d2b79f5) | 0
    let t = Math.imul(state ^ (state >>> 15), 1 | state)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function shuffle(list, rng) {
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1))
    ;[list[i], list[j]] = [list[j], list[i]]
  }
  return list
}

/** Alleles of one animal as indexes: two entries per gene. */
const indexes = (genotype) => LOCI.flatMap((id) => genotype[id].map((allele) => Number(allele.slice(2)) - 1))

function run(options, seed) {
  const rng = random(seed)
  const chance = (p) => rng() < p
  const animals = []
  const people = []
  const join = () => people.push({ active: true, player: chance(options.players), frogs: [] })
  const add = (owner, origin, genes, sex, adultAt, generation, wildLine) => {
    const cap = origin === 'wild' ? options.wildBreeds : BREEDS[origin]
    let wants = 0
    for (let i = 0; i < cap; i++) if (chance(options.usage)) wants++
    const frog = { origin, genes, sex, readyAt: adultAt, cap, wants, used: 0, generation, wildLine, released: false }
    owner.frogs.push(frog)
    animals.push(frog)
  }
  for (let i = 0; i < options.residents; i++) join()
  founders(FOUNDERS, sha(`${seed}:founders`).toString('hex')).forEach(({ genotype, sex }, n) => {
    const at = options.singles ? Math.floor(rng() * people.length) : Math.floor(n / 2) % people.length
    add(people[at], 'founder', indexes(genotype), sex, 0, 0, false)
  })

  let crossed = null
  let atWeek20 = 0
  let released = 0
  for (let week = 0; week < WEEKS; week++) {
    for (const person of people) {
      if (!person.active) continue
      const ready = person.frogs.filter((frog) => frog.readyAt <= week && frog.used < frog.wants)
      const side = (sex) => {
        const list = shuffle(ready.filter((frog) => frog.sex === sex), rng)
        return options.avoidWild ? list.sort((a, b) => (a.origin === 'wild') - (b.origin === 'wild')) : list
      }
      const males = side('m')
      const females = side('f')
      for (let i = 0; i < Math.min(males.length, females.length); i++) {
        const pair = [males[i], females[i]]
        const genes = LOCI.flatMap((_, gene) => pair.map((parent) => parent.genes[gene * 2 + (chance(0.5) ? 1 : 0)]))
        for (const parent of pair) {
          parent.used++
          parent.readyAt = week + 1
        }
        add(person, 'bred', genes, chance(0.5) ? 'm' : 'f', week + 1, 1 + Math.max(...pair.map((p) => p.generation)), pair.some((p) => p.wildLine))
      }
      if (!person.player) continue
      for (let i = 0; i < options.perWeek; i++) {
        if (!chance(options.quota)) continue
        const held = person.frogs.filter((frog) => frog.origin === 'wild')
        if (held.length >= options.hold) {
          // Let the most used, oldest one go to make room.
          const out = held.sort((a, b) => b.used - a.used)[0]
          out.released = true
          released++
          person.frogs.splice(person.frogs.indexOf(out), 1)
        }
        const genes = WILD_SIZES.flatMap((size) => [Math.floor(rng() * size), Math.floor(rng() * size)])
        add(person, 'wild', genes, chance(0.5) ? 'm' : 'f', week + 1, 0, true)
      }
    }
    for (const person of [...people]) {
      if (person.active && chance(options.quit)) {
        person.active = false
        if (options.replaced) join()
      }
    }
    const now = animals.length - released
    if (crossed === null && now > CEILING) crossed = week + 1
    if (week + 1 === 20) atWeek20 = now
  }

  const living = animals.filter((frog) => !frog.released)
  const of = (origin) => living.filter((frog) => frog.origin === origin)
  const share = (list, test) => (list.length ? list.filter(test).length / list.length : 0)
  const hiddenAt = (frog, gene) => Math.min(frog.genes[gene * 2], frog.genes[gene * 2 + 1]) >= WILD_SIZES[gene]
  const showsHidden = (list) => (list.length ? list.reduce((sum, frog) => sum + LOCI.filter((_, gene) => hiddenAt(frog, gene)).length, 0) / list.length / LOCI.length : 0)
  const owners = people.filter((person) => person.active && person.frogs.length)
  const left = (frog) => frog.used < frog.cap
  const lonely = (test) => (person) => person.frogs.some((frog) => test(frog) && !person.frogs.some((other) => other.sex !== frog.sex && test(other)))
  const bred = of('bred')
  const founderFrogs = of('founder')
  return {
    total: living.length,
    founder: founderFrogs.length,
    bred: bred.length,
    wild: of('wild').length,
    atWeek20,
    crossed: crossed ?? Infinity,
    d009: (founderFrogs.length + bred.length) / FOUNDERS,
    all: living.length / FOUNDERS,
    activeOwners: owners.length,
    noMate: share(owners, lonely(() => true)),
    noUsableMate: share(owners, lonely(left)),
    usage: animals.reduce((sum, frog) => sum + frog.used, 0) / animals.reduce((sum, frog) => sum + frog.cap, 0),
    wildLine: share(bred, (frog) => frog.wildLine),
    hiddenFounder: showsHidden(founderFrogs),
    hiddenBred: showsHidden(bred),
    hiddenAll: showsHidden(living),
    generation: living.reduce((most, frog) => Math.max(most, frog.generation), 0),
  }
}

/**
 * How people play under game-rules-v2. All guesses. catchers: share who go on catching after the starters.
 * lands: share of the weekly catches they land. visits: chance to look after the frogs on a given day.
 * swaps: when room runs out, `spent` lets a wild frog go only after his last baby, `matchless` also when nobody can be
 * his partner, `always` lets the oldest go.
 */
const TYPICAL = { usage: 0.5, catchers: 0.5, lands: 0.6, visits: 0.5, quit: 0.03, swaps: 'spent' }
const KEEN = { usage: 0.75, catchers: 1, lands: 0.9, visits: 1, quit: 0.01, swaps: 'matchless' }
const ALL_OUT = { usage: 1, catchers: 1, lands: 1, visits: 1, quit: 0, swaps: 'matchless' }
/** starterGenes `full`: every allele equally likely. `common`: the wild pool. handOver: every baby leaves for another account at once. */
const V2 = { residents: 1000, room: 2, hat: 0.25, starterBabies: 3, bredBabies: 3, starterGenes: 'full', founders: 0, handOver: false }
const STYLES = { typical: { ...V2, ...TYPICAL }, keen: { ...V2, ...KEEN, residents: 300 }, 'all-out': { ...V2, ...ALL_OUT, residents: 30 } }

const STARTER_SCENARIOS = {}
// The base case is room 2, hat 25% and 3 babies. The first loop runs it at other sizes.
for (const residents of [100, 300, 3000]) STARTER_SCENARIOS[`typical, room 2, ${residents} residents`] = { ...STYLES.typical, residents }
for (const [style, options] of Object.entries(STYLES)) {
  for (const room of [0, 1, 2, 4]) STARTER_SCENARIOS[`${style}, room ${room}`] = { ...options, room }
  for (const hat of [0, 1]) STARTER_SCENARIOS[`${style}, hat ${hat * 100}%`] = { ...options, hat }
  for (const starterBabies of [1, 2]) STARTER_SCENARIOS[`${style}, starters ${starterBabies}`] = { ...options, starterBabies }
  STARTER_SCENARIOS[`${style}, bred 2`] = { ...options, bredBabies: 2 }
}
for (const residents of [100, 300, 1000, 3000]) {
  STARTER_SCENARIOS[`typical, common starters + 600 founders, ${residents}`] = { ...STYLES.typical, residents, starterGenes: 'common', founders: FOUNDERS }
}
STARTER_SCENARIOS['typical, always lets go'] = { ...STYLES.typical, swaps: 'always' }
STARTER_SCENARIOS['typical, common starters, no founders'] = { ...STYLES.typical, starterGenes: 'common' }
for (const room of [0, 1, 2, 4]) STARTER_SCENARIOS[`spare account, room ${room}`] = { ...STYLES['all-out'], residents: 300, room, hat: 0, handOver: true }

const GROWN = 7
const REST = 7
const REST_WITH_HAT = 5

function runStarters(options, seed) {
  const rng = random(seed)
  const chance = (p) => rng() < p
  const draw = (sizes) => sizes.flatMap((size) => [Math.floor(rng() * size), Math.floor(rng() * size)])
  const caps = { starter: options.starterBabies, founder: 3, bred: options.bredBabies, wild: 1 }
  let handedOver = 0
  let born = 0
  let caught = 0
  const add = (owner, origin, genes, sex, readyAt) => {
    const cap = caps[origin]
    let wants = 0
    for (let i = 0; i < cap; i++) if (chance(options.usage)) wants++
    const frog = { origin, genes, sex, readyAt, cap, wants, used: 0 }
    owner.frogs.push(frog)
    if (wants) owner.able.push(frog)
  }
  const people = Array.from({ length: options.residents }, () => {
    const person = { active: true, catcher: chance(options.catchers), hat: chance(options.hat), catches: 0, frogs: [], able: [] }
    for (const sex of ['m', 'f']) add(person, 'starter', draw(options.starterGenes === 'full' ? SIZES : WILD_SIZES), sex, 0)
    return person
  })
  if (options.founders) {
    founders(options.founders, sha(`${seed}:founders`).toString('hex')).forEach(({ genotype, sex }, n) => add(people[Math.floor(n / 2) % people.length], 'founder', indexes(genotype), sex, 0))
  }

  const canStill = (frog) => frog.used < frog.cap
  const hasPartner = (person, frog) => person.frogs.some((other) => other.sex !== frog.sex && canStill(other))
  const makeRoom = (person) => {
    const held = person.frogs.filter((frog) => frog.origin === 'wild')
    if (held.length < options.room) return true
    const out = held.find((frog) => !canStill(frog)) ?? (options.swaps === 'matchless' ? held.find((frog) => !hasPartner(person, frog)) : options.swaps === 'always' ? held[0] : undefined)
    if (!out) return false
    person.frogs = person.frogs.filter((frog) => frog !== out)
    person.able = person.able.filter((frog) => frog !== out)
    return true
  }

  const count = () => people.reduce((sum, person) => sum + person.frogs.length, 0)
  const start = count()
  const weekly = []
  for (let day = 0; day < WEEKS * 7; day++) {
    for (const person of people) {
      if (!person.active) continue
      // The starters are the two catches of the first week.
      if (day % 7 === 0 && day > 0 && person.catcher && options.room > 0) person.catches = [0, 1].filter(() => chance(options.lands)).length
      if (!chance(options.visits)) continue
      const ready = shuffle(person.able.filter((frog) => frog.readyAt <= day), rng)
      const males = ready.filter((frog) => frog.sex === 'm')
      const females = ready.filter((frog) => frog.sex === 'f')
      for (let i = 0; i < Math.min(males.length, females.length); i++) {
        const pair = [males[i], females[i]]
        const genes = LOCI.flatMap((_, gene) => pair.map((parent) => parent.genes[gene * 2 + (chance(0.5) ? 1 : 0)]))
        for (const parent of pair) {
          parent.used++
          parent.readyAt = day + (person.hat ? REST_WITH_HAT : REST)
        }
        born++
        if (options.handOver) handedOver++
        else add(person, 'bred', genes, chance(0.5) ? 'm' : 'f', day + GROWN)
      }
      if (males.length && females.length) person.able = person.able.filter((frog) => frog.used < frog.wants)
      while (person.catches > 0 && makeRoom(person)) {
        person.catches--
        caught++
        add(person, 'wild', draw(WILD_SIZES), chance(0.5) ? 'm' : 'f', day + GROWN)
      }
    }
    if (day % 7 === 6) {
      for (const person of people) if (person.active && chance(options.quit)) person.active = false
      weekly.push(count())
    }
  }

  const living = people.flatMap((person) => person.frogs)
  const share = (list, test) => (list.length ? list.filter(test).length / list.length : 0)
  const active = people.filter((person) => person.active)
  const hidden = (list) => (list.length ? list.reduce((sum, frog) => sum + LOCI.filter((_, gene) => Math.min(frog.genes[gene * 2], frog.genes[gene * 2 + 1]) >= WILD_SIZES[gene]).length, 0) / list.length / LOCI.length : 0)
  return {
    total: living.length,
    perResident: living.length / options.residents,
    perActive: active.reduce((sum, person) => sum + person.frogs.length, 0) / active.length,
    week4: weekly[3] / options.residents,
    week13: weekly[12] / options.residents,
    lastMonth: weekly[25] / weekly[21] - 1,
    growth: living.length / start,
    wildShare: share(living, (frog) => frog.origin === 'wild'),
    born: born / options.residents,
    caught: caught / options.residents,
    noPartner: share(active, (person) => person.frogs.some((frog) => canStill(frog) && !hasPartner(person, frog))),
    hiddenAll: hidden(living),
    hiddenBred: hidden(living.filter((frog) => frog.origin === 'bred')),
    handedOver: handedOver / options.residents,
  }
}

/**
 * D-027. gifts: per frog on a day the owner looks after them. Places at the most homes an owner will buy (homes):
 * `keep` never moves anyone, `retire` gives the place of a frog who is done to one who can still breed,
 * `swap` puts a different rested pair in every day. Moved frogs are kept, asleep. hold: days a frog must keep a new place.
 */
const HOMES = { residents: 500, hat: 0.25, homes: Infinity, starterBabies: 3, wildBabies: 1, bredBabies: 3, tameFree: false, handOver: false, hold: 0 }
const HOME_STYLES = {
  ordinary: { ...HOMES, ...TYPICAL, gifts: 2, places: 'keep' },
  keen: { ...HOMES, ...KEEN, residents: 150, gifts: 3, places: 'retire' },
  'all-out': { ...HOMES, ...ALL_OUT, residents: 20, gifts: 3, places: 'retire' },
}
const VARIANTS = { 'a rules': {}, 'b all 3 babies': { wildBabies: 3 }, 'c bred 2': { bredBabies: 2 }, 'd tame free': { tameFree: true }, 'e all 2 babies': { starterBabies: 2, wildBabies: 2, bredBabies: 2 } }
const HOME_LIMITS = [1, 2, 5, Infinity]

const HOME_SCENARIOS = {}
for (const [style, options] of Object.entries(HOME_STYLES))
  for (const [variant, change] of Object.entries(VARIANTS))
    // Tame frogs that need no place make the number of homes irrelevant after the first.
    for (const homes of change.tameFree ? [1] : HOME_LIMITS) HOME_SCENARIOS[`${style}, ${variant}, homes ${homes}`] = { ...options, ...change, homes }
for (const hold of [0, 7]) for (const homes of [1, 2, 5]) HOME_SCENARIOS[`all-out, a rules, swap, hold ${hold}, homes ${homes}`] = { ...HOME_STYLES['all-out'], homes, places: 'swap', hold }
for (const places of ['retire', 'swap']) HOME_SCENARIOS[`spare account, ${places}, homes 1`] = { ...HOME_STYLES['all-out'], residents: 100, hat: 0, homes: 1, places, handOver: true }

const PLACES = 2
const HATCHED = 2
const FRIEND = 10
const MEALS_PER_JAR = 20
const BOWL_MEALS_PER_DAY = 24 / 36

function runHomes(options, seed) {
  const rng = random(seed)
  const chance = (p) => rng() < p
  const draw = (sizes) => sizes.flatMap((size) => [Math.floor(rng() * size), Math.floor(rng() * size)])
  const caps = { starter: options.starterBabies, bred: options.bredBabies, wild: options.wildBabies }
  let born = 0
  let caught = 0
  let frogDays = 0
  let handMeals = 0
  let bowlMeals = 0
  let playerDays = 0
  const add = (person, origin, genes, sex, hatchesAt, adultAt) => {
    let wants = 0
    for (let i = 0; i < caps[origin]; i++) if (chance(options.usage)) wants++
    person.frogs.push({ origin, genes, sex, hatchesAt, adultAt, restedAt: 0, cap: caps[origin], wants, used: 0, trust: 0, placed: false, placedOn: 0 })
  }
  const people = Array.from({ length: options.residents }, () => {
    const person = { active: true, catcher: chance(options.catchers), hat: chance(options.hat), catches: 0, frogs: [], homes: 1 }
    for (const sex of ['m', 'f']) add(person, 'starter', draw(SIZES), sex, 0, 0)
    return person
  })

  const wanted = (frog) => frog.used < frog.wants
  const friend = (frog) => frog.trust >= FRIEND
  const needsPlace = (frog) => !options.tameFree || !friend(frog)

  /** Buys homes up to the owner's limit, then decides who has a place. */
  const arrange = (person, day) => {
    const adults = person.frogs.filter((frog) => frog.adultAt <= day)
    if (options.tameFree) for (const frog of adults) if (friend(frog)) frog.placed = false
    const needing = adults.filter(needsPlace)
    person.homes = Math.max(person.homes, Math.min(options.homes, Math.ceil(needing.length / PLACES)))
    const room = person.homes * PLACES
    let order = needing
    if (needing.length > room && options.places !== 'keep') {
      const rank = (frog) => {
        if (!wanted(frog)) return 3
        if (options.places === 'swap') return friend(frog) ? (frog.restedAt <= day ? 0 : 2) : 1
        return frog.placed ? 0 : 1
      }
      const held = needing.filter((frog) => frog.placed && day - frog.placedOn < options.hold)
      const free = needing.filter((frog) => !held.includes(frog))
      const bySex = (sex) => free.filter((frog) => frog.sex === sex && wanted(frog)).sort((x, y) => rank(x) - rank(y))
      const males = bySex('m')
      const females = bySex('f')
      const pairs = Math.min(males.length, females.length, Math.floor((room - held.length) / 2))
      const first = new Set([...males.slice(0, pairs), ...females.slice(0, pairs)])
      order = [...held, ...first, ...free.filter((frog) => !first.has(frog)).sort((x, y) => rank(x) - rank(y))]
    } else order = [...needing.filter((frog) => frog.placed), ...needing.filter((frog) => !frog.placed)]
    order.forEach((frog, n) => {
      if (n < room && !frog.placed) frog.placedOn = day
      frog.placed = n < room
    })
  }

  /** Nobody catches a frog who will not find a place. */
  const wantsMore = (person) => {
    if (options.homes === Infinity || options.tameFree || options.places === 'swap') return true
    const taken = options.places === 'keep' ? person.frogs : person.frogs.filter(wanted)
    return taken.length < options.homes * PLACES
  }

  const count = () => people.reduce((sum, person) => sum + person.frogs.length, 0)
  const weekly = []
  for (let day = 0; day < WEEKS * 7; day++) {
    for (const person of people) {
      if (!person.active) continue
      playerDays++
      // The starters are the two catches of the first week.
      if (day % 7 === 0 && day > 0 && person.catcher) person.catches = [0, 1].filter(() => chance(options.lands)).length
      const here = chance(options.visits)
      if (here) arrange(person, day)
      const awake = person.frogs.filter((frog) => frog.hatchesAt <= day && (frog.adultAt > day || frog.placed || !needsPlace(frog)))
      frogDays += awake.length
      bowlMeals += awake.length * BOWL_MEALS_PER_DAY
      handMeals += awake.length * (here ? options.gifts : BOWL_MEALS_PER_DAY)
      if (!here) continue
      const ready = shuffle(awake.filter((frog) => frog.adultAt <= day && friend(frog) && wanted(frog) && frog.restedAt <= day), rng)
      const males = ready.filter((frog) => frog.sex === 'm')
      const females = ready.filter((frog) => frog.sex === 'f')
      for (let i = 0; i < Math.min(males.length, females.length); i++) {
        const pair = [males[i], females[i]]
        const genes = LOCI.flatMap((_, gene) => pair.map((parent) => parent.genes[gene * 2 + (chance(0.5) ? 1 : 0)]))
        for (const parent of pair) {
          parent.used++
          parent.restedAt = day + (person.hat ? REST_WITH_HAT : REST)
        }
        born++
        if (!options.handOver) add(person, 'bred', genes, chance(0.5) ? 'm' : 'f', day + HATCHED, day + GROWN)
      }
      // Gifts come last, so ten points on day 4 allow a baby from day 5 on.
      for (const frog of awake) frog.trust += options.gifts
      while (person.catches > 0 && wantsMore(person)) {
        person.catches--
        caught++
        add(person, 'wild', draw(WILD_SIZES), chance(0.5) ? 'm' : 'f', day + HATCHED, day + GROWN)
      }
    }
    if (day % 7 === 6) {
      for (const person of people) if (person.active && chance(options.quit)) person.active = false
      weekly.push(count())
    }
  }

  const today = WEEKS * 7
  const living = people.flatMap((person) => person.frogs)
  const active = people.filter((person) => person.active)
  const share = (list, test) => (list.length ? list.filter(test).length / list.length : 0)
  const canStill = (frog) => frog.used < frog.cap
  const sexes = (person) => new Set(person.frogs.filter(canStill).map((frog) => frog.sex)).size
  const hidden = (list) => (list.length ? list.reduce((sum, frog) => sum + LOCI.filter((_, gene) => Math.min(frog.genes[gene * 2], frog.genes[gene * 2 + 1]) >= WILD_SIZES[gene]).length, 0) / list.length / LOCI.length : 0)
  const asleep = (frog) => frog.adultAt < today && needsPlace(frog) && !frog.placed
  return {
    perResident: living.length / options.residents,
    perActive: active.reduce((sum, person) => sum + person.frogs.length, 0) / active.length,
    homes: people.reduce((sum, person) => sum + person.homes, 0) / options.residents,
    week4: weekly[3] / options.residents,
    week13: weekly[12] / options.residents,
    lastMonth: weekly[25] / weekly[21] - 1,
    asleep: share(active.flatMap((person) => person.frogs), asleep),
    wildShare: share(living, (frog) => frog.origin === 'wild'),
    born: born / options.residents,
    caught: caught / options.residents,
    noPartner: share(active, (person) => sexes(person) === 1),
    hiddenAll: hidden(living),
    jarsBowl: ((bowlMeals / playerDays) * MONTH) / MEALS_PER_JAR,
    jarsHand: ((handMeals / playerDays) * MONTH) / MEALS_PER_JAR,
    awake: frogDays / playerDays,
  }
}

/**
 * D-029: the D-027 rules with a purse. Everybody stays all 26 weeks here, so the numbers are per player who keeps playing.
 * rhythm: days between visits, repeated. claw and fans: shares who play the claw once per visit and who buy a boost hat every
 * four weeks. byHand `untamed`: meals by hand only for frogs who are not friends yet, and never the bowl's last reserve.
 * `always`: every gift not covered by a caught bug is a meal by hand. grow false: only the two starters, no babies, no catching.
 */
const COINS = { residents: 100, perVisit: 15, homePrice: 300, jarPrice: 30, claw: 0.5, fans: 0.25, hits: 0.9, hold: 7, byHand: 'untamed', grow: true, handOver: false }
const RHYTHMS = { daily: [1], 'every 2nd day': [2], 'twice a week': [3, 4], 'once a week': [7] }
const COIN_STYLES = {
  ordinary: { ...COINS, usage: 0.5, catchers: 0.5, lands: 0.6, gifts: 2, places: 'keep' },
  keen: { ...COINS, usage: 0.75, catchers: 1, lands: 0.9, gifts: 3, places: 'retire' },
  'all-out': { ...COINS, usage: 1, catchers: 1, lands: 1, gifts: 3, places: 'swap', claw: 0, fans: 0 },
}
const COIN_SCENARIOS = {}
for (const [style, options] of Object.entries(COIN_STYLES)) {
  for (const [name, rhythm] of Object.entries(RHYTHMS)) COIN_SCENARIOS[`${style}, ${name}`] = { ...options, rhythm }
  for (const homePrice of [150, 600])
    for (const name of ['daily', 'every 2nd day']) COIN_SCENARIOS[`${style}, ${name}, home ${homePrice}`] = { ...options, rhythm: RHYTHMS[name], homePrice }
}
for (const [change, prices] of Object.entries({ 'jar 20': { jarPrice: 20 }, 'home 200': { homePrice: 200 }, 'jar 20, home 200': { jarPrice: 20, homePrice: 200 } })) {
  for (const [name, rhythm] of Object.entries(RHYTHMS)) COIN_SCENARIOS[`ordinary, ${name}, ${change}`] = { ...COIN_STYLES.ordinary, ...prices, rhythm }
  for (const style of ['keen', 'all-out']) COIN_SCENARIOS[`${style}, daily, ${change}`] = { ...COIN_STYLES[style], ...prices, rhythm: RHYTHMS.daily }
}
for (const name of ['twice a week', 'once a week'])
  for (const [change, more] of Object.entries({ 'no claw': { claw: 0 }, 'jar 20': { jarPrice: 20 } })) COIN_SCENARIOS[`two frogs only, ${name}, ${change}`] = { ...COIN_STYLES.ordinary, claw: 1, ...more, rhythm: RHYTHMS[name], grow: false }
for (const [name, rhythm] of Object.entries(RHYTHMS)) {
  COIN_SCENARIOS[`ordinary, ${name}, all by hand`] = { ...COIN_STYLES.ordinary, rhythm, byHand: 'always' }
  for (const byHand of ['untamed', 'always']) COIN_SCENARIOS[`two frogs only, ${name}, by hand ${byHand}`] = { ...COIN_STYLES.ordinary, rhythm, byHand, claw: 1, grow: false }
}
for (const name of ['daily', 'once a week']) COIN_SCENARIOS[`spare account, ${name}`] = { ...COIN_STYLES['all-out'], rhythm: RHYTHMS[name], handOver: true }

const HUNGRY_HOURS = 36
const SICK_HOURS = 72 + 48
const CLAW_PRICE = 5
const HAT_PRICE = 100
const HAT_EVERY = 28

function runCoins(options, seed) {
  const rng = random(seed)
  const chance = (p) => rng() < p
  const caps = { starter: 3, bred: 3, wild: 1 }
  const sum = { earned: 0, food: 0, claw: 0, hats: 0, homes: 0, clawBugs: 0, clawMeals: 0, clawHats: 0, eaten: 0, emptyDays: 0, sick: 0, awake: 0, born: 0, wild: 0 }
  const homeDays = [[], [], [], []]
  let everEmpty = 0

  const wanted = (frog) => frog.used < frog.wants
  const friend = (frog) => frog.trust >= FRIEND
  const add = (person, origin, sex, day, age) => {
    let wants = 0
    if (options.grow) for (let i = 0; i < caps[origin]; i++) if (chance(options.usage)) wants++
    person.frogs.push({ sex, hatchesAt: day + HATCHED - age, adultAt: day + GROWN - age, restedAt: 0, wants, used: 0, trust: 0, placed: false, placedOn: 0, unfed: 0, sick: false })
  }

  /** Same order as in runHomes, with the seven days a frog keeps a new place. */
  const arrange = (person, day) => {
    const adults = person.frogs.filter((frog) => frog.adultAt <= day)
    const room = person.homes * PLACES
    const held = adults.filter((frog) => frog.placed && (options.places === 'keep' || day - frog.placedOn < options.hold))
    const free = adults.filter((frog) => !held.includes(frog))
    const rank = (frog) => {
      if (!wanted(frog)) return 3
      if (options.places === 'swap' && friend(frog)) return frog.restedAt <= day ? 0 : 2
      return frog.placed ? 0 : 1
    }
    if (options.places !== 'keep') free.sort((x, y) => rank(x) - rank(y))
    const able = (sex) => free.filter((frog) => frog.sex === sex && wanted(frog))
    const males = able('m')
    const females = able('f')
    const pairs = options.places === 'keep' ? 0 : Math.max(0, Math.min(males.length, females.length, Math.floor((room - held.length) / 2)))
    const first = new Set([...males.slice(0, pairs), ...females.slice(0, pairs)])
    ;[...held, ...first, ...free.filter((frog) => !first.has(frog))].forEach((frog, n) => {
      if (n < room && !frog.placed) frog.placedOn = day
      frog.placed = n < room
    })
  }
  const awakeOf = (person, day) => person.frogs.filter((frog) => frog.hatchesAt <= day && (frog.adultAt > day || frog.placed))

  for (let n = 0; n < options.residents; n++) {
    const person = { frogs: [], homes: 1, meals: MEALS_PER_JAR, coins: 0, claw: chance(options.claw), fan: chance(options.fans), games: 0, plainHats: 0, hatOn: HAT_EVERY, catcher: options.grow && chance(options.catchers), catches: 0, week: 0 }
    for (const sex of ['m', 'f']) add(person, 'starter', sex, 0, GROWN)
    let next = 0
    let visit = 0
    let sawEmpty = false
    for (let day = 0; day < WEEKS * 7; day++) {
      if (day === next) {
        const gap = options.rhythm[visit++ % options.rhythm.length]
        next = day + gap
        person.coins += options.perVisit
        sum.earned += options.perVisit
        arrange(person, day)

        // Food first: enough until the visit after next, plus the meals by hand planned for today.
        const eaters = awakeOf(person, day)
        const reserve = eaters.length * BOWL_MEALS_PER_DAY * gap
        const planned = options.byHand === 'always' ? eaters.length * options.gifts : eaters.filter((frog) => !friend(frog)).length * options.gifts
        while (person.meals < reserve * 2 + planned && person.coins >= options.jarPrice) {
          person.coins -= options.jarPrice
          sum.food += options.jarPrice
          person.meals += MEALS_PER_JAR
        }
        let bugs = 3
        let soups = 0
        if (person.claw && person.coins >= CLAW_PRICE) {
          person.coins -= CLAW_PRICE
          sum.claw += CLAW_PRICE
          const roll = person.games++ === 0 ? 70 : chance(options.hits) ? rng() * 100 : 0
          if (roll < 50) {
            bugs++
            sum.clawBugs++
          } else if (roll < 65) soups++
          else if (roll < 98) {
            if (person.plainHats < 2) person.plainHats++
            else {
              person.coins += CLAW_PRICE
              sum.claw -= CLAW_PRICE
            }
          } else sum.clawHats++
        }
        sum.clawMeals += soups
        if (person.fan && day >= person.hatOn && person.coins >= HAT_PRICE) {
          person.coins -= HAT_PRICE
          sum.hats += HAT_PRICE
          person.hatOn = day + HAT_EVERY
        }
        // The next home, once every place is taken or spoken for. One jar's worth of coins stays in the purse.
        if (options.grow && person.frogs.length >= person.homes * PLACES && person.coins >= options.homePrice + options.jarPrice) {
          person.coins -= options.homePrice
          sum.homes += options.homePrice
          person.homes++
          person.meals += MEALS_PER_JAR
          homeDays[person.homes - 2]?.push(day + 1)
          arrange(person, day)
        }

        const awake = awakeOf(person, day)
        const pairable = awake.filter((frog) => frog.adultAt <= day && friend(frog) && wanted(frog) && frog.restedAt <= day)
        const males = pairable.filter((frog) => frog.sex === 'm')
        const females = pairable.filter((frog) => frog.sex === 'f')
        for (let i = 0; i < Math.min(males.length, females.length); i++) {
          for (const parent of [males[i], females[i]]) {
            parent.used++
            parent.restedAt = day + REST
          }
          sum.born++
          if (!options.handOver) add(person, 'bred', chance(0.5) ? 'm' : 'f', day, 0)
        }
        // Gifts: soup and bugs first, to frogs who are not friends yet, then meals by hand.
        for (const frog of [...awake].sort((a, b) => friend(a) - friend(b))) {
          for (let gift = 0; gift < options.gifts; gift++) {
            if (soups > 0) {
              soups--
              frog.unfed = 0
              frog.sick = false
            } else if (bugs > 0) bugs--
            else if (person.meals >= 1 && (options.byHand === 'always' || (!friend(frog) && person.meals - 1 >= reserve))) {
              person.meals--
              sum.eaten++
              frog.unfed = 0
            } else break
            frog.trust++
          }
        }
        // Two frogs a week, but only with a home at hand or being saved for.
        const week = Math.floor(day / 7)
        if (person.catcher && week > person.week) {
          person.week = week
          person.catches = [0, 1].filter(() => chance(options.lands)).length
        }
        const taken = () => (options.places === 'keep' ? person.frogs : person.frogs.filter(wanted)).length
        while (person.catches > 0 && taken() < (person.homes + 1) * PLACES) {
          person.catches--
          sum.wild++
          add(person, 'wild', chance(0.5) ? 'm' : 'f', day, 0)
        }
      }

      const awake = awakeOf(person, day)
      sum.awake += awake.length
      let empty = false
      for (const frog of awake) {
        frog.unfed += 24
        if (frog.unfed < HUNGRY_HOURS) continue
        if (person.meals >= 1) {
          person.meals--
          sum.eaten++
          const late = frog.unfed - HUNGRY_HOURS
          frog.unfed = late < 24 ? late : 0
          frog.sick = false
        } else {
          empty = true
          if (frog.unfed > SICK_HOURS && !frog.sick) {
            frog.sick = true
            sum.sick++
          }
        }
      }
      if (empty) sum.emptyDays++
      sawEmpty ||= empty
    }
    if (sawEmpty) everEmpty++
    sum.frogs = (sum.frogs ?? 0) + person.frogs.length
    sum.asleep = (sum.asleep ?? 0) + person.frogs.filter((frog) => frog.adultAt < WEEKS * 7 && !frog.placed).length
    sum.homeCount = (sum.homeCount ?? 0) + person.homes
    sum.left = (sum.left ?? 0) + person.coins
    sum.clawPlayers = (sum.clawPlayers ?? 0) + (person.claw ? 1 : 0)
  }

  const each = (value) => value / options.residents
  const middleDay = (days) => (days.length * 2 > options.residents ? [...days].sort((a, b) => a - b)[Math.floor(options.residents / 2)] : Infinity)
  const days = options.residents * WEEKS * 7
  return {
    perResident: each(sum.frogs),
    awake: sum.awake / days,
    asleep: sum.asleep / sum.frogs,
    homes: each(sum.homeCount),
    second: middleDay(homeDays[0]),
    secondShare: each(homeDays[0].length),
    third: middleDay(homeDays[1]),
    thirdShare: each(homeDays[1].length),
    earned: each(sum.earned),
    food: each(sum.food),
    claw: each(sum.claw),
    hats: each(sum.hats),
    homeCoins: each(sum.homes),
    left: each(sum.left),
    empty: sum.emptyDays / days,
    everEmpty: each(everEmpty),
    sick: each(sum.sick),
    eaten: each(sum.eaten),
    clawMeals: sum.clawPlayers ? sum.clawMeals / sum.clawPlayers : 0,
    clawBugs: sum.clawPlayers ? sum.clawBugs / sum.clawPlayers : 0,
    clawHats: sum.clawPlayers ? sum.clawHats / sum.clawPlayers : 0,
    born: each(sum.born),
    wild: each(sum.wild),
  }
}

const TRUST = { curious: 3, friend: 10, best: 25, family: 50 }
const BOOST_DAYS = 7
const MONTH = 30

function tables() {
  const dayOf = (needed, giftsOn) => {
    let day = 0
    for (let total = 0; total < needed; total += giftsOn(day)) day++
    return day
  }
  const reach = (giftsOn) => Object.fromEntries(Object.entries(TRUST).map(([level, needed]) => [level, dayOf(needed, giftsOn)]))
  const trust = Object.fromEntries([1, 2, 3, 4].map((gifts) => [`${gifts} a day`, reach(() => gifts)]))
  trust['one wizard hat, 4 then 3'] = reach((day) => (day <= BOOST_DAYS ? 4 : 3))
  // The bowl feeds at half empty and fills him up.
  const meals = (days, hoursToEmpty) => (days * 24) / (hoursToEmpty / 2)
  const jars = (frogs, hatDays) => Number(((frogs * (meals(hatDays, 120) + meals(MONTH - hatDays, 72))) / 20).toFixed(2))
  const food = Object.fromEntries([1, 2, 5, 10].map((frogs) => [`${frogs} frogs`, { 'no hat': jars(frogs, 0), 'one ducky hat each (7 days)': jars(frogs, BOOST_DAYS), 'boost all month': jars(frogs, MONTH) }]))
  return { trust, food }
}

/** The fast integer rules above must match what the server's module does. */
function checkRules() {
  const seen = SIZES.map(() => new Set())
  for (let i = 0; i < 500; i++) indexes(wild(sha(`check:${i}`).toString('hex')).genotype).forEach((allele, at) => seen[at >> 1].add(allele))
  seen.forEach((alleles, gene) => {
    if (alleles.size !== WILD_SIZES[gene] || Math.max(...alleles) !== WILD_SIZES[gene] - 1) throw new Error(`Wild pool differs for ${LOCI[gene]}`)
  })
}

const PARTS = {
  coins: { scenarios: COIN_SCENARIOS, once: (options, _, n) => runCoins(options, `spriglet-economy-v4:${n}`), range: 'perResident' },
  homes: { scenarios: HOME_SCENARIOS, once: (options, _, n) => runHomes(options, `spriglet-economy-v3:${n}`), range: 'perResident' },
  rooms: { scenarios: STARTER_SCENARIOS, once: (options, _, n) => runStarters(options, `spriglet-economy-v2:${n}`), range: 'perResident' },
  pond: { scenarios: SCENARIOS, once: (options, name, n) => run(options, `spriglet-economy-v1:${name}:${n}`), range: 'all' },
}
const named = Object.keys(PARTS).filter((part) => process.argv.includes(part))
const CHOSEN = named.length ? named : ['coins']
const ALL = Object.assign({}, ...CHOSEN.map((part) => PARTS[part].scenarios))

function summary(name) {
  const { scenarios, once, range } = Object.values(PARTS).find((part) => name in part.scenarios)
  const runs = Array.from({ length: RUNS }, (_, n) => once(scenarios[name], name, n))
  const spread = (key) => runs.map((one) => one[key]).sort((a, b) => a - b)
  const middle = Object.fromEntries(Object.keys(runs[0]).map((key) => [key, spread(key)[(RUNS - 1) / 2]]))
  return { ...middle, allMin: spread(range)[0], allMax: spread(range)[RUNS - 1] }
}

/** Scenarios share nothing, so a few workers take them from one queue, slowest first. */
async function runAll() {
  // All-out owners without a limit end with thousands of frogs each.
  const slow = ({ usage, homes, tameFree }) => usage === 1 && (homes === Infinity || tameFree === true)
  const queue = Object.keys(ALL).sort((a, b) => slow(ALL[b]) - slow(ALL[a]) || ALL[b].residents - ALL[a].residents)
  const results = {}
  const workers = Math.min(4, Math.max(1, availableParallelism() - 2))
  await Promise.all(
    Array.from({ length: workers }, () => new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url))
      const next = () => (queue.length ? worker.postMessage(queue.shift()) : worker.terminate().then(resolve))
      worker.on('error', reject)
      worker.on('message', ({ name, result }) => {
        results[name] = result
        next()
      })
      next()
    })),
  )
  return Object.fromEntries(Object.keys(ALL).map((name) => [name, results[name]]))
}

function print(results) {
  const percent = (value) => `${(value * 100).toFixed(1)}%`
  const columns = {
    total: (r) => r.total,
    bred: (r) => r.bred,
    wild: (r) => r.wild,
    'x all (range)': (r) => `${r.all.toFixed(1)} (${r.allMin.toFixed(1)}-${r.allMax.toFixed(1)})`,
    'x no wild': (r) => r.d009.toFixed(1),
    'x week 20': (r) => (r.atWeek20 / FOUNDERS).toFixed(1),
    'over 10x in week': (r) => (Number.isFinite(r.crossed) ? r.crossed : '-'),
    owners: (r) => r.activeOwners,
    'one sex only': (r) => percent(r.noMate),
    'no mate with breeds left': (r) => percent(r.noUsableMate),
    'breeds used': (r) => percent(r.usage),
    'bred with wild ancestor': (r) => percent(r.wildLine),
    'hidden, founders': (r) => percent(r.hiddenFounder),
    'hidden, bred': (r) => percent(r.hiddenBred),
    'hidden, all': (r) => percent(r.hiddenAll),
    generation: (r) => r.generation,
  }
  const one = (value) => value.toFixed(1)
  const starterColumns = {
    total: (r) => r.total,
    'per resident (range)': (r) => `${one(r.perResident)} (${one(r.allMin)}-${one(r.allMax)})`,
    'per active': (r) => one(r.perActive),
    'week 4': (r) => one(r.week4),
    'week 13': (r) => one(r.week13),
    'last 4 weeks': (r) => percent(r.lastMonth),
    'x start': (r) => one(r.growth),
    wild: (r) => percent(r.wildShare),
    born: (r) => one(r.born),
    caught: (r) => one(r.caught),
    'a frog without partner': (r) => percent(r.noPartner),
    'hidden, all': (r) => percent(r.hiddenAll),
    'hidden, bred': (r) => percent(r.hiddenBred),
    'handed over': (r) => one(r.handedOver),
  }
  const table = (names, cells) => {
    console.log(['scenario', ...Object.keys(cells)].join(' | '))
    for (const name of names) console.log([name, ...Object.values(cells).map((cell) => cell(results[name]))].join(' | '))
  }
  const homeColumns = {
    'per resident (range)': (r) => `${one(r.perResident)} (${one(r.allMin)}-${one(r.allMax)})`,
    'per active': (r) => one(r.perActive),
    homes: (r) => one(r.homes),
    'week 4': (r) => one(r.week4),
    'week 13': (r) => one(r.week13),
    'last 4 weeks': (r) => percent(r.lastMonth),
    asleep: (r) => percent(r.asleep),
    wild: (r) => percent(r.wildShare),
    born: (r) => one(r.born),
    caught: (r) => one(r.caught),
    'a frog without partner': (r) => percent(r.noPartner),
    'hidden, all': (r) => percent(r.hiddenAll),
    'frogs awake': (r) => one(r.awake),
    'jars, bowl only': (r) => one(r.jarsBowl),
    'jars, all gifts by hand': (r) => one(r.jarsHand),
  }
  const whole = (value) => (Number.isFinite(value) ? value.toFixed(0) : '-')
  const coinColumns = {
    'frogs (range)': (r) => `${one(r.perResident)} (${one(r.allMin)}-${one(r.allMax)})`,
    awake: (r) => one(r.awake),
    asleep: (r) => percent(r.asleep),
    homes: (r) => one(r.homes),
    '2nd home, day': (r) => `${whole(r.second)} (${percent(r.secondShare)})`,
    '3rd home, day': (r) => `${whole(r.third)} (${percent(r.thirdShare)})`,
    earned: (r) => whole(r.earned),
    food: (r) => whole(r.food),
    claw: (r) => whole(r.claw),
    hats: (r) => whole(r.hats),
    'for homes': (r) => whole(r.homeCoins),
    left: (r) => whole(r.left),
    'days bowl empty': (r) => percent(r.empty),
    'ever empty': (r) => percent(r.everEmpty),
    'times sick': (r) => r.sick.toFixed(2),
    meals: (r) => whole(r.eaten),
    'claw: soups': (r) => one(r.clawMeals),
    'claw: bugs': (r) => one(r.clawBugs),
    'claw: boost hats': (r) => one(r.clawHats),
    born: (r) => one(r.born),
    'wild caught': (r) => one(r.wild),
  }
  const cells = { coins: coinColumns, homes: homeColumns, rooms: starterColumns, pond: columns }
  for (const part of CHOSEN) table(Object.keys(PARTS[part].scenarios), cells[part])
  if (CHOSEN.includes('homes') || CHOSEN.includes('rooms')) console.log(JSON.stringify(tables()))
}

if (isMainThread) {
  checkRules()
  const started = Date.now()
  const results = await runAll()
  if (process.argv.includes('--json')) console.log(JSON.stringify({ ...results, tables: tables() }, null, 2))
  else print(results)
  console.error(`${RUNS} runs each, medians, ${((Date.now() - started) / 1000).toFixed(1)} s`)
} else {
  parentPort.on('message', (name) => parentPort.postMessage({ name, result: summary(name) }))
}
