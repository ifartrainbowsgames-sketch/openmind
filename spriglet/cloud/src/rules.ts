/** The numbers of docs/spriglet/game-rules-v2.md, as pure functions of time. All times are Unix seconds. */
const HOUR = 3600
export const DAY = 24 * HOUR
const WEEK = 7 * DAY

export type Origin = 'founder' | 'bred' | 'starter' | 'wild'

const BUBBLE_DAYS = 2
const STAGES = [
  { name: 'jelly', until: BUBBLE_DAYS },
  { name: 'baby', until: 5 },
  { name: 'kid', until: 7 },
] as const
export const ADULT_DAYS = 7

/** What can be caught, given and worn. Anything else is refused. */
/** In the grass and in the claw machine, out of 100. */
export const BUG_ODDS = [
  { item: 'fruit_fly', share: 30 },
  { item: 'cricket', share: 30 },
  { item: 'worm', share: 30 },
  { item: 'moth', share: 10 },
]
export const BUGS = BUG_ODDS.map(({ item }) => item)
export const SOUP = 'soup'
export const PLAIN_CLOTHES = ['strawberry_hat', 'garden_hat']
export const BOOST_CLOTHES = ['ducky_hat', 'wizard_hat', 'sheriff_hat', 'propeller_cap']
export const CLOTHES = [...PLAIN_CLOTHES, ...BOOST_CLOTHES]
const BOOST_S = 7 * DAY
/** 0 for clothes that are only pretty. */
export const boostEnd = (itemCode: string, now: number) => (PLAIN_CLOTHES.includes(itemCode) ? 0 : now + BOOST_S)

export interface Worn {
  wearing: string
  /** When the boost of what he wears ends, or 0. */
  boost_until: number
}
const boosted = ({ wearing, boost_until }: Worn, itemCode: string, now: number) => wearing === itemCode && now < boost_until

export const breedsLeft = ({ origin, breeds_used }: { origin: Origin; breeds_used: number }) => (origin === 'wild' ? 1 : 3) - breeds_used

/** TIME_SCALE shortens growing up and the rest between breeds. Everything on a calendar stays real. */
export const scaled = (days: number, timeScale: number) => Math.round(days * DAY * timeScale)
/** Decided at the moment of breeding, by what that parent wears then. */
export const restSeconds = (parent: Worn, now: number, timeScale: number) => scaled(boosted(parent, 'sheriff_hat', now) ? 5 : 7, timeScale)

export function stageAt(bornAt: number, now: number, timeScale: number) {
  const current = STAGES.find(({ until }) => now < bornAt + scaled(until, timeScale))
  return { stage: current?.name ?? 'adult', nextStageAt: current ? bornAt + scaled(current.until, timeScale) : 0 }
}

export const FROGS_PER_WEEK = 2
export const BUGS_PER_DAY = 3
export const COIN_CATCHES_PER_DAY = 3
export const COINS_PER_CATCH = 5
export const STARTERS = 2
/** No frog bites while this many caught ones are waiting for a blank. */
export const MAX_WAITING = 2

export const GAME_PRICE = 5
/** Out of 100 games that hit. Printed on the claw machine: a change here needs a new sign there. */
export const CLAW_ODDS = [
  { prize: 'bug', share: 50 },
  { prize: 'soup', share: 15 },
  { prize: 'simple_hat', share: 33 },
  { prize: 'boost_hat', share: 2 },
] as const
export type PrizeGroup = (typeof CLAW_ODDS)[number]['prize']

/** In coins. An avatar's first home is free. */
export const SHOP: Record<string, { kind: 'home' | 'jar' | 'food' | 'wear'; price: number }> = {
  home: { kind: 'home', price: 300 },
  jar_cricket: { kind: 'jar', price: 20 },
  jar_worm: { kind: 'jar', price: 20 },
  soup: { kind: 'food', price: 10 },
  strawberry_hat: { kind: 'wear', price: 20 },
  garden_hat: { kind: 'wear', price: 20 },
  propeller_cap: { kind: 'wear', price: 50 },
  ducky_hat: { kind: 'wear', price: 50 },
  wizard_hat: { kind: 'wear', price: 50 },
  sheriff_hat: { kind: 'wear', price: 50 },
}

/** `roll` is a whole number from 0 up to the sum of all shares. */
export function pickAt<T extends { share: number }>(options: readonly T[], roll: number): T {
  let left = roll
  for (const option of options) {
    if (left < option.share) return option
    left -= option.share
  }
  throw new Error('The roll is outside the table')
}

/** 1970 began on a Thursday; the first Monday was four days later. */
export function weekOf(now: number) {
  const start = Math.floor((now - 4 * DAY) / WEEK) * WEEK + 4 * DAY
  return { start, resetsAt: start + WEEK }
}
export const dayOf = (now: number) => Math.floor(now / DAY)
export const nextDayAt = (now: number) => (dayOf(now) + 1) * DAY

/** How long a claimed frog waits for its first check-in before another blank may have it. */
export const CLAIM_GRACE_S = 600
export const CLAIMS_PER_HOUR = 30
export const hourOf = (now: number) => Math.floor(now / HOUR)
export const OPERATOR_TOKEN_TTL_S = 7 * DAY

export const POST_BATCH = 5
/** How long the post has to confirm before a frog is listed again. */
export const POST_RETRY_S = 300

export const giftsPerDay = (worn: Worn, now: number) => (boosted(worn, 'wizard_hat', now) ? 4 : 3)

const TRUST_LEVELS = [3, 10, 25, 50]
export const trustLevel = (trust: number) => TRUST_LEVELS.filter((needed) => trust >= needed).length
/** Friend. Below it he is shy and has no babies. */
export const isTame = (trust: number) => trustLevel(trust) >= 2
export const trustForNewOwner = (trust: number) => Math.min(trust, 3)

/** Hunger grows by 5 units a second, or by 3 with the ducky hat: 72 hours become 120 without any rounding. */
const HUNGER_RATE = 5
const DUCKY_RATE = 3
const EMPTY_AT = 72 * HOUR * HUNGER_RATE
const SICK_ABOVE = EMPTY_AT + 48 * HOUR * HUNGER_RATE
/** Time out of the world does not make him hungry: at most this much counts between two sightings. */
const LONGEST_GAP = 2 * HOUR

export interface Care extends Worn {
  born_at: number
  /** Hunger units since his last meal. */
  unfed: number
  /** Stays 1 until he is healed, whatever else he eats. */
  sick: number
  /** When `unfed` was last brought up to date. Null while he has no shell. */
  care_at: number | null
}

export function careAt(care: Care, now: number, timeScale: number): Pick<Care, 'unfed' | 'sick' | 'care_at'> {
  const { care_at } = care
  if (care_at === null) return care
  const end = Math.min(now, care_at + LONGEST_GAP)
  // He sleeps in the bubble and needs nothing.
  const start = Math.max(care_at, care.born_at + scaled(BUBBLE_DAYS, timeScale))
  const awake = Math.max(0, end - start)
  const saving = care.wearing === 'ducky_hat' ? Math.max(0, Math.min(end, care.boost_until) - start) : 0
  const unfed = care.unfed + awake * HUNGER_RATE - saving * (HUNGER_RATE - DUCKY_RATE)
  return { unfed, sick: care.sick || unfed > SICK_ABOVE ? 1 : 0, care_at: Math.max(now, care_at) }
}

export const hungerOf = ({ unfed }: Pick<Care, 'unfed'>) => Math.max(0, Math.ceil(100 * (1 - unfed / EMPTY_AT)))
