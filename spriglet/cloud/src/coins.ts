/**
 * One balance per avatar. Nothing here writes it: triggers in schema.ts change it when a
 * coin catch, a game or a purchase is recorded, so none of these exists without its coins.
 */
import type { Tx } from './animals.ts'
import { Refusal } from './errors.ts'

export function coinsOf({ q }: Tx, avatarId: string): number {
  return q<{ coins: number }>('SELECT coins FROM purses WHERE avatar_id = ?', avatarId)[0]?.coins ?? 0
}

export function requireCoins(tx: Tx, avatarId: string, price: number): void {
  const coins = coinsOf(tx, avatarId)
  if (coins < price) throw new Refusal('NO_COINS', { coins, price })
}
