import { readContractFiles, releaseBlockers } from './contracts.ts'

const grid = process.argv[2] ?? 'agni'
if (grid !== 'agni' && grid !== 'aditi') throw new Error('Usage: npm run check:release -- [agni|aditi]')

const blockers = releaseBlockers(readContractFiles(), grid)
for (const blocker of blockers) console.log(`BLOCKED  ${blocker}`)
if (blockers.length === 0) console.log(`Contracts are releasable on ${grid}`)
process.exitCode = blockers.length === 0 ? 0 : 1
