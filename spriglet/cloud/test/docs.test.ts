import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, test } from 'vitest'
import { REFUSALS } from '../src/errors.ts'
import { objectRoutes } from '../src/routes.ts'

const protocol = readFileSync(fileURLToPath(new URL('../PROTOCOL.md', import.meta.url).href), 'utf8')

test('PROTOCOL.md documents every refusal with its status, and every object route', () => {
  for (const [code, status] of Object.entries(REFUSALS)) expect(protocol).toContain(`| \`${code}\` | ${status} |`)
  for (const route of objectRoutes(true)) expect(protocol).toContain(`| \`${route}\` |`)
})
