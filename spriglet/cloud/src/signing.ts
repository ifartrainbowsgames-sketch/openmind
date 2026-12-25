import { createHash, createHmac, timingSafeEqual } from 'node:crypto'

/** Each grid signs with its own key, so nothing learned on the beta grid works on the main one. */
export function gridKey(masterKeyHex: string, grid: string): Buffer {
  if (!/^[0-9a-f]{64}$/.test(masterKeyHex ?? '')) throw new Error('SPRIGLET_MASTER_KEY must be 32 random bytes as lowercase hex')
  return createHmac('sha256', Buffer.from(masterKeyHex, 'hex')).update(`spriglet-grid:${grid}`).digest()
}

/**
 * Per-object key. It is derived, never stored, so a database dump cannot forge a
 * request, and raising the version revokes it. The kind keeps a spot's key from
 * ever being an animal's. The hex text itself is the HMAC key, as llHMAC takes a string.
 */
export function objectKeyFor(key: Buffer, kind: 'animal' | 'spot', id: string, version: number): string {
  return createHmac('sha256', key).update(`spriglet-${kind}:${id}:${version}`).digest('hex')
}

export interface SignedParts {
  path: string
  objectKey: string
  ownerId: string
  body: string
}

/** The body is signed as sent, so neither side has to canonicalise JSON. */
export function sign(key: string, { path, objectKey, ownerId, body }: SignedParts): string {
  return createHmac('sha256', key).update(`SPRIGLET1\n${path}\n${objectKey}\n${ownerId}\n${body}`).digest('base64')
}

export function verify(key: string, parts: SignedParts, signature: string): boolean {
  return safeEqual(sign(key, parts), signature)
}

export function safeEqual(a: string, b: string): boolean {
  return timingSafeEqual(createHash('sha256').update(a).digest(), createHash('sha256').update(b).digest())
}

export function sha256Hex(value: string): string {
  return createHash('sha256').update(value).digest('hex')
}
