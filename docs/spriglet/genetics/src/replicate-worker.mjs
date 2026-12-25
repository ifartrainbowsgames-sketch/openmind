// Runs simulation jobs sent by replicates.mjs.
import { parentPort } from 'node:worker_threads'
import { loadPackage } from './load.mjs'
import { simulatePopulation } from './simulator.mjs'

const { genetics } = loadPackage()

parentPort?.on('message', ({ options, seeds }) => {
  parentPort?.postMessage(seeds.map((seed) => simulatePopulation({ genetics, ...options, seed })))
})
