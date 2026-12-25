import { readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { Pool } from 'pg'
import { pgDb } from './db.ts'
import { sha256Hex } from './signing.ts'

export interface Migration {
  name: string
  sql: string
  checksum: string
}

export function readMigrations(): Migration[] {
  const dir = new URL('../migrations/', import.meta.url)
  return readdirSync(dir)
    .filter((name) => name.endsWith('.sql'))
    .sort()
    .map((name) => {
      // Checksums must not depend on whether git checked the file out as CRLF.
      const sql = readFileSync(new URL(name, dir), 'utf8').replaceAll('\r\n', '\n')
      return { name, sql, checksum: sha256Hex(sql) }
    })
}

/** `exec` runs multi-statement SQL; `tx` wraps the whole run in one transaction. */
export async function migrate(
  tx: (fn: (exec: (sql: string) => Promise<unknown>, q: (sql: string, params?: unknown[]) => Promise<unknown[]>) => Promise<void>) => Promise<void>,
  migrations = readMigrations(),
): Promise<string[]> {
  const applied: string[] = []
  await tx(async (exec, q) => {
    await exec(`
      select pg_advisory_xact_lock(7763521);
      create schema if not exists spriglet;
      create table if not exists spriglet.migrations (
        name text primary key, checksum text not null, applied_at timestamptz not null default now()
      );
      alter table spriglet.migrations enable row level security;
    `)
    const rows = (await q('select name, checksum from spriglet.migrations')) as { name: string; checksum: string }[]
    const done = new Map(rows.map((row) => [row.name, row.checksum]))
    for (const { name, sql, checksum } of migrations) {
      const previous = done.get(name)
      if (previous === checksum) continue
      if (previous) throw new Error(`Migration ${name} was edited after it was applied; add a new migration instead`)
      await exec(sql)
      await q('insert into spriglet.migrations (name, checksum) values ($1, $2)', [name, checksum])
      applied.push(name)
    }
  })
  return applied
}

export async function migratePool(pool: Pool): Promise<string[]> {
  return migrate((fn) => pgDb(pool).tx((q) => fn((sql) => q(sql), q)))
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const connectionString = process.env.SPRIGLET_DATABASE_URL
  if (!connectionString) throw new Error('SPRIGLET_DATABASE_URL is required')
  const pool = new Pool({ connectionString })
  try {
    const applied = await migratePool(pool)
    console.log(applied.length > 0 ? `Applied ${applied.join(', ')}` : 'Already up to date')
  } finally {
    await pool.end()
  }
}
