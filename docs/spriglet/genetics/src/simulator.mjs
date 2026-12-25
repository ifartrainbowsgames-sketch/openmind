// Simulates every animal, one generation at a time.
//
// Animals pair at random with others of the same generation. That is the
// cautious choice: pairing across generations gives fewer animals by any given
// generation, because a child counts as one generation after its later parent.
import { inheritInto } from './genetics.mjs'
import { Prng } from './prng.mjs'

/**
 * @param {object} options
 * @param {any} options.genetics
 * @param {number} options.founders
 * @param {number} options.breedCap
 * @param {number} options.usage share of each animal's lifetime breeds that gets used, 0 to 1
 * @param {number} options.generations
 * @param {string} options.seed the same seed and options always give the same result
 * @param {'random' | 'favor-recessive'} [options.selection]
 * @param {number[]} [options.detailAt] generations to describe genetically
 */
export function simulatePopulation({
  genetics, founders, breedCap, usage, generations, seed, selection = 'random', detailAt = [],
}) {
  const random = Prng.fromText(seed)
  const width = genetics.geneCount * 2
  let cohort = dealFounders(genetics, founders, random)
  let population = founders
  const births = [founders]
  const populations = [founders]
  const details = {}
  if (detailAt.includes(0)) details[0] = describeCohort(genetics, cohort)

  for (let generation = 1; generation <= generations; generation++) {
    const chances = usageChances(genetics, cohort, usage, selection, random)
    const parents = pairUp(drawSlots(chances, breedCap, random), random)
    const next = new Uint8Array((parents.length / 2) * width)
    for (let child = 0; child * 2 < parents.length; child++) {
      inheritInto(
        cohort, parents[child * 2] * width, parents[child * 2 + 1] * width,
        genetics.geneCount, random.coinFlips(width), next, child * width,
      )
    }
    cohort = next
    population += parents.length / 2
    births.push(parents.length / 2)
    populations.push(population)
    if (detailAt.includes(generation)) details[generation] = describeCohort(genetics, cohort)
  }
  return { births, populations, details }
}

/** Splits each gene's founder alleles as evenly as possible, then deals them out. */
export function dealFounders(genetics, founders, random) {
  const cohort = new Uint8Array(founders * genetics.geneCount * 2)
  genetics.genes.forEach((gene, index) => {
    const pool = Uint8Array.from({ length: founders * 2 }, (_, copy) => copy % gene.order.length)
    random.shuffle(pool)
    for (let animal = 0; animal < founders; animal++) {
      const at = animal * genetics.geneCount * 2 + index * 2
      cohort[at] = pool[animal * 2]
      cohort[at + 1] = pool[animal * 2 + 1]
    }
  })
  return cohort
}

/** The chance that each animal's breeds get used. Selection moves it between animals but keeps the average. */
function usageChances(genetics, cohort, usage, selection, random) {
  const size = cohort.length / (genetics.geneCount * 2)
  const chances = new Float64Array(size).fill(usage)
  if (selection === 'random') return chances
  if (selection !== 'favor-recessive') throw new Error(`Unknown selection: ${selection}`)

  // Each key is the animal's score, then its place in a random order to settle ties.
  const order = random.shuffle(Uint32Array.from({ length: size }, (_, animal) => animal))
  const keys = Float64Array.from(order, (animal, place) => recessiveScore(genetics, cohort, animal) * size + place).sort()
  keys.forEach((key, position) => {
    const standing = (position + 0.5) / size
    chances[order[key % size]] = usage <= 0.5 ? 2 * usage * standing : 1 - 2 * (1 - usage) * (1 - standing)
  })
  return chances
}

/** Each gene adds 0 for its most dominant look and 6 for its most recessive, in whole steps. */
function recessiveScore({ genes, geneCount }, cohort, animal) {
  let score = 0
  for (let gene = 0, at = animal * geneCount * 2; gene < geneCount; gene++, at += 2) {
    score += Math.min(cohort[at], cohort[at + 1]) * (6 / (genes[gene].order.length - 1))
  }
  return score
}

/** Lists each animal once for every breed it will use. */
function drawSlots(chances, breedCap, random) {
  const slots = new Uint32Array(chances.length * breedCap)
  let used = 0
  for (let animal = 0; animal < chances.length; animal++) {
    for (let breed = 0; breed < breedCap; breed++) if (random.fraction() < chances[animal]) slots[used++] = animal
  }
  return slots.subarray(0, used)
}

/**
 * Turns the list into random pairs: [a, b, a, b, ...]. A breed left without a
 * partner goes unused, and no animal is ever paired with itself.
 *
 * @param {Uint32Array} slots reordered in place
 */
export function pairUp(slots, random) {
  random.shuffle(slots)
  const pairs = slots.length >>> 1
  for (let pair = 0; pair < pairs; pair++) {
    const animal = slots[pair * 2]
    if (animal === slots[pair * 2 + 1]) {
      const start = random.below(pairs)
      for (let step = 0; step < pairs; step++) {
        const other = ((start + step) % pairs) * 2
        if (slots[other] !== animal && slots[other + 1] !== animal) {
          slots[pair * 2 + 1] = slots[other]
          slots[other] = animal
          break
        }
      }
    }
  }
  let kept = 0
  for (let pair = 0; pair < pairs; pair++) {
    if (slots[pair * 2] !== slots[pair * 2 + 1]) {
      slots[kept++] = slots[pair * 2]
      slots[kept++] = slots[pair * 2 + 1]
    }
  }
  return slots.subarray(0, kept)
}

export function describeCohort(genetics, cohort) {
  const { genes, geneCount } = genetics
  const size = cohort.length / (geneCount * 2)
  const alleleCounts = genes.map((gene) => gene.order.length)
  const present = alleleCounts.map((count) => new Uint8Array(count))
  const mostRecessive = new Array(geneCount).fill(0)
  const looks = new Uint8Array(alleleCounts.reduce((product, count) => product * count, 1))
  for (let animal = 0, at = 0; animal < size; animal++) {
    let look = 0
    for (let gene = 0; gene < geneCount; gene++, at += 2) {
      present[gene][cohort[at]] = 1
      present[gene][cohort[at + 1]] = 1
      const shown = Math.min(cohort[at], cohort[at + 1])
      if (shown === alleleCounts[gene] - 1) mostRecessive[gene]++
      look = look * alleleCounts[gene] + shown
    }
    looks[look] = 1
  }
  const sum = (marks) => marks.reduce((total, mark) => total + mark, 0)
  return {
    size,
    allelesMissing: present.reduce((missing, marks) => missing + marks.length - sum(Array.from(marks)), 0),
    distinctLooks: sum(Array.from(looks)),
    mostRecessiveShare: size === 0 ? null : mostRecessive.map((count) => count / size),
  }
}
