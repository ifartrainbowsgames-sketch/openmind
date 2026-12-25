import { Refusal } from './errors.ts'

export type Body = Record<string, unknown>

const MAX_BODY_BYTES = 4096
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/
const NULL_KEY = '00000000-0000-0000-0000-000000000000'

/** Stops reading at the limit, so a huge body costs nothing. The text is exactly what was signed. */
export async function readBody(request: Request): Promise<string> {
  const chunks: Uint8Array[] = []
  let size = 0
  if (request.body) {
    const reader = (request.body as ReadableStream<Uint8Array>).getReader()
    for (let part = await reader.read(); !part.done; part = await reader.read()) {
      size += part.value.byteLength
      if (size > MAX_BODY_BYTES) {
        await reader.cancel()
        throw invalid('body')
      }
      chunks.push(part.value)
    }
  }
  try {
    return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(Buffer.concat(chunks))
  } catch {
    throw invalid('body')
  }
}

export function parseBody(raw: string): Body {
  try {
    const value: unknown = JSON.parse(raw)
    if (typeof value === 'object' && value !== null && !Array.isArray(value)) return value as Body
  } catch {
    // Falls through to the refusal below.
  }
  throw invalid('body')
}

export function id(body: Body, field: string): string {
  return uuidOf(body[field], field)
}

export function optionalId(body: Body, field: string): string | undefined {
  return body[field] === undefined ? undefined : id(body, field)
}

export function uuidOf(value: unknown, field: string): string {
  if (typeof value !== 'string' || !UUID.test(value) || value === NULL_KEY) throw invalid(field)
  return value
}

export function text(body: Body, field: string, maxLength: number): string {
  const value = body[field]
  if (typeof value !== 'string' || value.trim() === '' || value.length > maxLength || value.includes('\0')) throw invalid(field)
  return value
}

export function oneOf<T extends string>(body: Body, field: string, allowed: readonly T[]): T {
  const value = allowed.find((option) => option === body[field])
  if (value === undefined) throw invalid(field)
  return value
}

export function flag(body: Body, field: string): boolean {
  const value = body[field]
  if (typeof value !== 'boolean') throw invalid(field)
  return value
}

export function integer(body: Body, field: string): number {
  const value = body[field]
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0 || value > 0x7fffffff) throw invalid(field)
  return value
}

export function invalid(field: string): Refusal {
  return new Refusal('BAD_REQUEST', { field })
}
