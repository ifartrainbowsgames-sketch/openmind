import { randomBytes } from 'node:crypto'
import { createServer, type IncomingMessage } from 'node:http'
import { Pool } from 'pg'
import { readContractFiles, toContracts } from './contracts.ts'
import { pgDb } from './db.ts'
import { createHandler } from './http.ts'

const MAX_READ_BYTES = 16_384

const env = (name: string): string => {
  const value = process.env[name]
  if (!value) throw new Error(`${name} is required`)
  return value
}

const masterKeyHex = env('SPRIGLET_MASTER_KEY')
if (!/^[0-9a-f]{64}$/.test(masterKeyHex)) throw new Error('SPRIGLET_MASTER_KEY must be 32 random bytes as lowercase hex')

const shard = env('SPRIGLET_SHARD')
if (shard !== 'Production' && shard !== 'Testing') throw new Error('SPRIGLET_SHARD must be Production or Testing')

const operators = Object.fromEntries(
  env('SPRIGLET_OPERATORS')
    .split(',')
    .map((entry) => {
      const [name, tokenHash] = entry.trim().split(':')
      if (!name || !tokenHash || !/^[0-9a-f]{64}$/.test(tokenHash)) throw new Error('SPRIGLET_OPERATORS must be name:sha256hex,...')
      return [name, tokenHash]
    }),
)

const pool = new Pool({ connectionString: env('SPRIGLET_DATABASE_URL') })
pool.on('error', logError)

const handle = createHandler(
  { db: pgDb(pool), contracts: toContracts(readContractFiles()), masterKey: Buffer.from(masterKeyHex, 'hex'), now: () => new Date(), randomBytes },
  {
    shard,
    operators,
    onError: logError,
    onRefusal: (path, { code, detail }) => console.log(JSON.stringify({ level: 'info', path, refused: code, reasons: detail.reasons })),
  },
)

const server = createServer(async (incoming, outgoing) => {
  try {
    const response = await handle(await toRequest(incoming))
    outgoing.writeHead(response.status, Object.fromEntries(response.headers)).end(await response.text())
  } catch (error) {
    // Only a malformed or oversized HTTP message gets here. It is the sender's
    // fault, so it must not raise the error alert.
    console.log(JSON.stringify({ level: 'info', refused: 'UNREADABLE_REQUEST', message: String(error) }))
    outgoing.writeHead(400, { connection: 'close' }).end()
  }
})
server.listen(Number(process.env.PORT ?? 8080), () => console.log(JSON.stringify({ level: 'info', message: 'listening', shard })))

process.once('SIGTERM', () => server.close(() => void pool.end()))

async function toRequest(incoming: IncomingMessage): Promise<Request> {
  const chunks: Buffer[] = []
  let size = 0
  for await (const chunk of incoming as AsyncIterable<Buffer>) {
    size += chunk.length
    if (size > MAX_READ_BYTES) throw new Error('Request body too large')
    chunks.push(chunk)
  }
  const headers = new Headers()
  for (const [name, value] of Object.entries(incoming.headers)) if (value !== undefined) headers.set(name, String(value))
  const method = incoming.method ?? 'GET'
  const body = method === 'GET' || method === 'HEAD' ? undefined : Buffer.concat(chunks).toString('utf8')
  return new Request(new URL(incoming.url ?? '/', 'http://localhost'), { method, headers, body })
}

/** Stack and message only: request bodies carry bind tokens. */
function logError(error: unknown): void {
  console.error(JSON.stringify({ level: 'error', message: error instanceof Error ? error.stack : String(error) }))
}
