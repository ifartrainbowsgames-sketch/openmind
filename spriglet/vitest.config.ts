import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'node',
    include: ['test/**/*.test.ts'],
    // Each file boots its own in-process Postgres.
    hookTimeout: 60_000,
    testTimeout: 30_000,
  },
})
