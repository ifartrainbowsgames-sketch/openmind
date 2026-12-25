// Spreads independent runs over a few threads. Each run depends only on its own
// seed and results go back in job order, so the thread count never changes them.
import { availableParallelism } from 'node:os'
import { Worker } from 'node:worker_threads'

const SEEDS_PER_BATCH = 10
/** Leaves most of the computer free for other work. */
const THREADS = Math.max(1, Math.min(8, Math.floor(availableParallelism() / 2)))

/**
 * @param {{ options: object, seeds: string[] }[]} jobs
 * @returns {Promise<any[][]>} for each job, one result per seed
 */
export async function runReplicates(jobs, threads = THREADS) {
  const results = jobs.map(({ seeds }) => new Array(seeds.length))
  const batches = jobs.flatMap(({ options, seeds }, job) =>
    Array.from({ length: Math.ceil(seeds.length / SEEDS_PER_BATCH) }, (_, index) => {
      const start = index * SEEDS_PER_BATCH
      return { job, start, message: { options, seeds: seeds.slice(start, start + SEEDS_PER_BATCH) } }
    }),
  )

  let nextBatch = 0
  const workers = Array.from({ length: threads }, () => new Worker(new URL('./replicate-worker.mjs', import.meta.url)))
  /** @returns {Promise<void>} */
  const work = (worker) =>
    new Promise((resolve, reject) => {
      let current
      const sendNext = () => {
        current = batches[nextBatch++]
        if (current) worker.postMessage(current.message)
        else resolve()
      }
      worker.on('error', reject)
      worker.on('message', (runs) => {
        runs.forEach((run, index) => { results[current.job][current.start + index] = run })
        sendNext()
      })
      sendNext()
    })
  try {
    await Promise.all(workers.map(work))
  } finally {
    await Promise.all(workers.map((worker) => worker.terminate()))
  }
  return results
}
