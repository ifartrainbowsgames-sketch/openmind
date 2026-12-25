import { createHash } from 'node:crypto'
import { cloudflareTest } from '@cloudflare/vitest-plugin'
import { defineConfig } from 'vitest/config'

const OPERATOR_TOKEN = 'operator-token-for-tests'
const bindings = {
  TIME_SCALE: '1',
  SPRIGLET_MASTER_KEY: '07'.repeat(32),
  SPRIGLET_BLANK_KEYS: `${'0b'.repeat(32)}, ${'0c'.repeat(32)}`,
  SPRIGLET_OPERATORS: `alice:${createHash('sha256').update(OPERATOR_TOKEN).digest('hex')}`,
}

export default defineConfig({
  test: {
    projects: [
      { test: { name: 'node', include: ['test/genetics.test.ts', 'test/docs.test.ts'] } },
      {
        // Inside the real Workers runtime, against the real SQLite storage. Values here win over .dev.vars.
        plugins: [cloudflareTest({ wrangler: { configPath: './wrangler.jsonc' }, miniflare: { bindings } })],
        test: { name: 'worker', include: ['test/worker/**/*.test.ts'], testTimeout: 30_000 },
      },
    ],
  },
})
