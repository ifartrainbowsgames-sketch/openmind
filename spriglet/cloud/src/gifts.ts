import { careState, countedToday, getAnimal, trustState, type Animal, type Caller, type Tx } from './animals.ts'
import { Refusal } from './errors.ts'
import { requireLease } from './lease.ts'
import { boostEnd, dayOf, giftsPerDay, SOUP, type Worn } from './rules.ts'

type Kind = 'food' | 'treat' | 'meal' | 'wear' | 'change'
type Reason = '' | 'DAILY_LIMIT' | 'HAVE_IT'
interface Entry {
  requestId: string
  kind: Kind
  /** Empty only for a change that takes everything off. */
  itemCode: string
}
interface Outcome {
  counted: boolean
  reason: Reason
}
export interface GiftRequest extends Entry {
  kind: Exclude<Kind, 'change'>
}

/** `food` fills him up and counts, `treat` only counts, `meal` only fills. The daily limit is only about trust. */
export function gift(tx: Tx, caller: Caller, request: GiftRequest) {
  const outcome = once(tx, caller, request, (animal) => {
    if (request.kind === 'wear') return dressNew(tx, animal, request.itemCode)
    if (request.kind !== 'treat') eat(tx, animal, request.itemCode)
    return request.kind === 'meal' ? { counted: false, reason: '' } : earn(tx, animal, animal)
  })
  return { ...outcome, ...careState(tx, getAnimal(tx, caller.animalId)) }
}

/** Puts on something he owns, or takes everything off. */
export function wear(tx: Tx, caller: Caller, requestId: string, itemCode: string) {
  const { counted } = once(tx, caller, { requestId, kind: 'change', itemCode }, (animal) => {
    const nothing: Outcome = { counted: false, reason: '' }
    if (itemCode === '') {
      putOn(tx, animal.id, { wearing: '', boost_until: 0 })
      return nothing
    }
    const owned = ownedBoost(tx, animal.id, itemCode)
    if (owned === undefined) throw new Refusal('NOT_IN_WARDROBE')
    if (animal.wearing === itemCode) return nothing
    const worn = { wearing: itemCode, boost_until: owned }
    putOn(tx, animal.id, worn)
    const again = tx.q(`SELECT 1 FROM gifts WHERE animal_id = ? AND day = ? AND kind = 'change' AND counted = 1`, animal.id, dayOf(tx.now)).length > 0
    return again ? nothing : earn(tx, animal, worn)
  })
  return { counted, ...trustState(tx, getAnimal(tx, caller.animalId)) }
}

/** Runs `act` for a new request_id only. A repeat gets the first outcome and changes nothing. */
function once(tx: Tx, caller: Caller, { requestId, kind, itemCode }: Entry, act: (animal: Animal) => Outcome): Outcome {
  const animal = requireLease(tx, caller)
  const [previous] = tx.q<{ owner_id: string; kind: Kind; item_code: string; counted: number; reason: Reason }>(
    'SELECT * FROM gifts WHERE animal_id = ? AND request_id = ?',
    animal.id,
    requestId,
  )
  if (previous) {
    const same = previous.owner_id === caller.ownerId && previous.kind === kind && previous.item_code === itemCode
    if (!same) throw new Refusal('REQUEST_ID_REUSED')
    return { counted: previous.counted === 1, reason: previous.reason }
  }
  const outcome = act(animal)
  tx.q(
    'INSERT INTO gifts (animal_id, request_id, owner_id, kind, item_code, counted, reason, day, given_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
    animal.id,
    requestId,
    caller.ownerId,
    kind,
    itemCode,
    outcome.counted ? 1 : 0,
    outcome.reason,
    dayOf(tx.now),
    tx.now,
  )
  return outcome
}

/** One trust point, within the limit of what he wears after the gift. */
function earn(tx: Tx, animal: Animal, worn: Worn): Outcome {
  if (countedToday(tx, animal.id) >= giftsPerDay(worn, tx.now)) return { counted: false, reason: 'DAILY_LIMIT' }
  tx.q('UPDATE animals SET trust = trust + 1 WHERE id = ?', animal.id)
  return { counted: true, reason: '' }
}

/** Soup heals at once. Without it, meals on two different days do, by hand or from the bowl. */
function eat(tx: Tx, animal: Animal, itemCode: string): void {
  let { sick, fed_day: fedDay } = animal
  if (sick) {
    const today = dayOf(tx.now)
    if (itemCode === SOUP || (fedDay !== null && fedDay !== today)) sick = 0
    fedDay = sick ? today : null
  }
  tx.q('UPDATE animals SET unfed = 0, sick = ?, fed_day = ? WHERE id = ?', sick, fedDay, animal.id)
}

/** A second copy is worth something only after the boost of the first has ended. */
function dressNew(tx: Tx, animal: Animal, itemCode: string): Outcome {
  const boost_until = boostEnd(itemCode, tx.now)
  const owned = ownedBoost(tx, animal.id, itemCode)
  if (owned !== undefined && (boost_until === 0 || owned > tx.now)) return { counted: false, reason: 'HAVE_IT' }
  tx.q(
    `INSERT INTO wardrobe (animal_id, item_code, boost_until) VALUES (?, ?, ?)
     ON CONFLICT (animal_id, item_code) DO UPDATE SET boost_until = excluded.boost_until`,
    animal.id,
    itemCode,
    boost_until,
  )
  const worn = { wearing: itemCode, boost_until }
  putOn(tx, animal.id, worn)
  return earn(tx, animal, worn)
}

function ownedBoost({ q }: Tx, animalId: string, itemCode: string): number | undefined {
  return q<{ boost_until: number }>('SELECT boost_until FROM wardrobe WHERE animal_id = ? AND item_code = ?', animalId, itemCode)[0]?.boost_until
}

function putOn({ q }: Tx, animalId: string, { wearing, boost_until }: Worn): void {
  q('UPDATE animals SET wearing = ?, boost_until = ? WHERE id = ?', wearing, boost_until, animalId)
}
