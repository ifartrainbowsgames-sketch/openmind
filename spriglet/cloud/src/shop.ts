/** The coin shop. Everything costs coins from the grass; the first home is free. */
import { audit, type Tx } from './animals.ts'
import { coinsOf, requireCoins } from './coins.ts'
import { Refusal } from './errors.ts'
import { SHOP } from './rules.ts'

export function shopQuota(tx: Tx, avatarId: string) {
  const prices = Object.fromEntries(Object.keys(SHOP).map((item) => [item, priceOf(tx, avatarId, item)]))
  return { coins: coinsOf(tx, avatarId), free_home: prices.home === 0, prices }
}

/** Repeating a request_id gives the same thing and takes nothing more. `itemCode` is a key of SHOP. */
export function buy(tx: Tx, shopId: string, avatarId: string, requestId: string, itemCode: string) {
  const { q } = tx
  const [previous] = q<{ avatar_id: string; item_code: string }>('SELECT * FROM purchases WHERE shop_id = ? AND request_id = ?', shopId, requestId)
  if (previous && (previous.avatar_id !== avatarId || previous.item_code !== itemCode)) throw new Refusal('REQUEST_ID_REUSED')
  if (!previous) {
    const price = priceOf(tx, avatarId, itemCode)
    requireCoins(tx, avatarId, price)
    q('INSERT INTO purchases (shop_id, request_id, avatar_id, item_code, price, bought_at) VALUES (?, ?, ?, ?, ?, ?)', shopId, requestId, avatarId, itemCode, price, tx.now)
  }
  return { kind: entry(itemCode).kind, item_code: itemCode, coins: coinsOf(tx, avatarId) }
}

function priceOf(tx: Tx, avatarId: string, itemCode: string): number {
  return itemCode === 'home' && freeHome(tx, avatarId) ? 0 : entry(itemCode).price
}

/** One for everybody, and one more for each that an operator granted. */
function freeHome({ q }: Tx, avatarId: string): boolean {
  const [row] = q<{ taken: number; granted: number }>(
    `SELECT (SELECT count(*) FROM purchases WHERE avatar_id = ?1 AND item_code = 'home' AND price = 0) AS taken,
            (SELECT count(*) FROM home_grants WHERE avatar_id = ?1 AND granted = 1) AS granted`,
    avatarId,
  )
  return row !== undefined && row.taken < 1 + row.granted
}

/** For an avatar who lost the first home. Never leaves more than one free home open, and never adds coins. */
export function grantFreeHome(tx: Tx, operator: string, { avatarId, requestId, reason }: { avatarId: string; requestId: string; reason: string }) {
  const { q, now } = tx
  const [previous] = q<{ avatar_id: string; granted: number }>('SELECT * FROM home_grants WHERE request_id = ?', requestId)
  if (previous && previous.avatar_id !== avatarId) throw new Refusal('REQUEST_ID_REUSED')
  const granted = previous ? previous.granted === 1 : !freeHome(tx, avatarId)
  if (!previous) {
    q('INSERT INTO home_grants (request_id, avatar_id, granted, granted_at) VALUES (?, ?, ?, ?)', requestId, avatarId, granted ? 1 : 0, now)
    if (granted) audit(tx, 'free_home_granted', avatarId, { type: 'operator', id: operator }, { request_id: requestId, reason })
  }
  return { avatar_id: avatarId, granted, free_home: freeHome(tx, avatarId) }
}

const entry = (itemCode: string) => SHOP[itemCode] as (typeof SHOP)[string]
