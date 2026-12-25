/** The claw machine. The machine judges the hit; coins and prizes are decided here. */
import { randomInt } from 'node:crypto'
import type { Tx } from './animals.ts'
import { coinsOf, requireCoins } from './coins.ts'
import { Refusal } from './errors.ts'
import { BOOST_CLOTHES, BUG_ODDS, CLAW_ODDS, GAME_PRICE, pickAt, PLAIN_CLOTHES, SOUP, type PrizeGroup } from './rules.ts'

interface Prize {
  kind: 'treat' | 'food' | 'wear' | 'coins'
  /** Empty when the coins come back. */
  item_code: string
}

/** Repeating a request_id gives the same prize and takes nothing more. */
export function play(tx: Tx, machineId: string, avatarId: string, requestId: string, hit: boolean) {
  const { q } = tx
  const [previous] = q<Prize & { avatar_id: string }>('SELECT * FROM games WHERE machine_id = ? AND request_id = ?', machineId, requestId)
  if (previous && previous.avatar_id !== avatarId) throw new Refusal('REQUEST_ID_REUSED')
  if (previous) return { kind: previous.kind, item_code: previous.item_code, coins: coinsOf(tx, avatarId) }

  requireCoins(tx, avatarId, GAME_PRICE)
  const number = (q<{ n: number }>('SELECT count(*) AS n FROM games WHERE avatar_id = ?', avatarId)[0]?.n ?? 0) + 1
  const group = number === 1 ? 'simple_hat' : hit ? pickAt(CLAW_ODDS, randomInt(100)).prize : 'bug'
  const prize = draw(tx, avatarId, group)
  q(
    'INSERT INTO games (machine_id, request_id, avatar_id, number, hit, price, refund, kind, item_code, played_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
    machineId,
    requestId,
    avatarId,
    number,
    hit ? 1 : 0,
    GAME_PRICE,
    prize.kind === 'coins' ? GAME_PRICE : 0,
    prize.kind,
    prize.item_code,
    tx.now,
  )
  return { ...prize, coins: coinsOf(tx, avatarId) }
}

function draw({ q }: Tx, avatarId: string, group: PrizeGroup): Prize {
  if (group === 'bug') return { kind: 'treat', item_code: drawBug() }
  if (group === 'soup') return { kind: 'food', item_code: SOUP }
  if (group === 'boost_hat') return { kind: 'wear', item_code: oneOfThese(BOOST_CLOTHES) }
  // Each simple hat is won once. A second one would be worth nothing.
  const missing = PLAIN_CLOTHES.filter((item) => q('SELECT 1 FROM games WHERE avatar_id = ? AND item_code = ? LIMIT 1', avatarId, item).length === 0)
  return missing.length > 0 ? { kind: 'wear', item_code: oneOfThese(missing) } : { kind: 'coins', item_code: '' }
}

export const drawBug = () => pickAt(BUG_ODDS, randomInt(100)).item
const oneOfThese = (items: string[]) => items[randomInt(items.length)] as string
