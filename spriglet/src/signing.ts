import { createHash, createHmac, timingSafeEqual } from 'node:crypto'

/**
 * Per-animal key. Nothing secret is stored in the database: a dump without the
 * master key cannot forge a request, and bumping key_version revokes a key.
 * The hex text itself is the HMAC key, because LSL's llHMAC takes a string.
 */
export function animalKey(masterKey: Buffer, animalId: string, keyVersion: number): string {
  return createHmac('sha256', masterKey).update(`spriglet-animal:${animalId}:${keyVersion}`).digest('hex')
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
