// How fast a population can grow in days. Averages only, no random draws.
//
// Founders are adults on day 0, and every pair breeds the moment it can. Real
// owners will be slower, so this is the fastest pace at the given usage.

/** Population on each day from 0 to `days`, as a multiple of the founders. */
export function populationByDay({ breedCap, usage, maturityDays, cooldownDays, days }) {
  const births = new Float64Array(days + 1)
  const population = new Float64Array(days + 1)
  let total = 1
  for (let day = 0; day <= days; day++) {
    let breeding = 0
    for (let breed = 0; breed < breedCap; breed++) {
      const wait = breed * cooldownDays
      if (day === wait) breeding += 1
      const bornOn = day - maturityDays - wait
      if (bornOn >= 0) breeding += births[bornOn]
    }
    births[day] = (breeding * usage) / 2
    total += births[day]
    population[day] = total
  }
  return population
}

/** The first day the population passes a multiple of the founders, or null within `days`. */
export function dayPopulationPasses(multiple, options) {
  const day = populationByDay(options).findIndex((population) => population > multiple)
  return day === -1 ? null : day
}

/**
 * The same timeline with the largest founder releases the rules allow: one as
 * soon as releases may start, then one each time the rolling limit resets.
 * Still measured against the launch batch, which makes the ceiling stricter.
 */
export function populationWithReleases(options, { afterLiveDays, perRollingDays, maxShareOfLaunchBatch }) {
  const oneBatch = populationByDay(options)
  return oneBatch.map((launch, day) => {
    let total = launch
    for (let released = afterLiveDays; released <= day; released += perRollingDays) {
      total += maxShareOfLaunchBatch * oneBatch[day - released]
    }
    return total
  })
}
