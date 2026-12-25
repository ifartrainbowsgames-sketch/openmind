import type { Pool } from 'pg'

export type Query = <Row = Record<string, unknown>>(sql: string, params?: unknown[]) => Promise<Row[]>

export interface Db {
  /** Commits when `fn` resolves, rolls back when it throws. */
  tx<T>(fn: (q: Query) => Promise<T>): Promise<T>
}

export function pgDb(pool: Pool): Db {
  return {
    async tx(fn) {
      const client = await pool.connect()
      let broken: Error | undefined
      try {
        await client.query('begin')
        const result = await fn(async <Row>(sql: string, params?: unknown[]) => (await client.query(sql, params)).rows as Row[])
        await client.query('commit')
        return result
      } catch (error) {
        // A client that cannot roll back must not go back into the pool.
        await client.query('rollback').catch((e: Error) => (broken = e))
        throw error
      } finally {
        client.release(broken)
      }
    },
  }
}
