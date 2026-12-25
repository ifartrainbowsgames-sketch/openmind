// Exact averages, worked out separately from the simulator so each can check the other.
//
// Each birth uses one breed from each parent, so an animal with `breedCap`
// breeds, of which a share `usage` is used, accounts for breedCap * usage / 2 births.

export function growthPerGeneration(breedCap, usage) {
  return (breedCap * usage) / 2
}

/** Births in one generation, as a multiple of the founders. */
export function birthMultiple(breedCap, usage, generation) {
  let births = 1
  for (let g = 0; g < generation; g++) births *= growthPerGeneration(breedCap, usage)
  return births
}

/** Everyone ever born up to a generation plus the founders, as a multiple of the founders. */
export function populationMultiple(breedCap, usage, generation) {
  let total = 0
  for (let g = 0; g <= generation; g++) total += birthMultiple(breedCap, usage, g)
  return total
}

/** The highest usage that keeps the population at or under the ceiling. At most 1. */
export function highestSafeUsage(breedCap, generation, ceiling) {
  if (populationMultiple(breedCap, 1, generation) <= ceiling) return 1
  let safe = 0
  let unsafe = 1
  for (let step = 0; step < 50; step++) {
    const middle = (safe + unsafe) / 2
    if (populationMultiple(breedCap, middle, generation) <= ceiling) safe = middle
    else unsafe = middle
  }
  return safe
}

/**
 * How often each look appears in every possible single-gene cross, out of four
 * children. A child shows rank r or lower only if both its alleles are r or
 * lower, so the counts come from multiplying two tallies, with no Punnett square.
 */
export function singleGeneCrosses(genes) {
  return genes.flatMap((gene) => {
    const pairs = gene.order.flatMap((first, i) => gene.order.slice(i).map((second) => [first, second]))
    return pairs.flatMap((parentA, i) =>
      pairs.slice(i).map((parentB) => {
        const bothAtOrBelow = (rank) => {
          const tally = (parent) => parent.filter((id) => gene.order.indexOf(id) >= rank).length
          return tally(parentA) * tally(parentB)
        }
        const counts = gene.order.map((id, rank) => [id, bothAtOrBelow(rank) - bothAtOrBelow(rank + 1)])
        return { gene: gene.id, parentA, parentB, looksOutOf4: Object.fromEntries(counts.filter(([, n]) => n > 0)) }
      }),
    )
  })
}
