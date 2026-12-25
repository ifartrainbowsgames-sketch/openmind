// Runs the simulation plan and builds every generated file as text.
import { dayPopulationPasses, populationByDay, populationWithReleases } from './calendar.mjs'
import { birthMultiple, growthPerGeneration, highestSafeUsage, populationMultiple, singleGeneCrosses } from './expected.mjs'
import { loadPackage } from './load.mjs'
import { runReplicates } from './replicates.mjs'

const TEN_YEARS = 3650

export async function generatedFiles() {
  const loaded = loadPackage()
  const results = await runPlan(loaded)
  return {
    'registry/DOMINANCE-TABLE.md': dominanceTable(loaded),
    'fixtures/crosses.v1.json': crossesFile(loaded),
    'reports/simulation-results.json': `${JSON.stringify(results, null, 2)}\n`,
    'reports/calendar-grid.csv': calendarGrid(loaded),
    'reports/SIMULATION-REPORT.md': simulationReport(loaded, results),
  }
}

// ---------- Running the plan ----------

export async function runPlan({ genetics, ruleset, plan }) {
  const caps = wholeNumbers(ruleset.numeric.lifetimeBreedCap.range)
  const ceiling = ruleset.releaseCeiling
  const end = ceiling.generation
  const medium = plan.usageScenarios.find(({ id }) => id === ceiling.scenario).usage

  /** The longest run whose last generation stays a practical size, or null. */
  const practicalLength = (breedCap, usage) =>
    [...plan.reportGenerations].reverse().find(
      (generation) => plan.founders * birthMultiple(breedCap, usage, generation) <= plan.maxSimulatedCohort,
    ) ?? null

  const populationCells = caps.flatMap((breedCap) =>
    plan.usageScenarios.map(({ id, usage }) => ({ breedCap, scenario: id, usage, generations: practicalLength(breedCap, usage) })))
  const simulatedCells = populationCells.filter(({ generations }) => generations)
  const batchCells = plan.founderBatchSizes.flatMap((founders) => caps.map((breedCap) => ({ founders, breedCap })))

  const job = (founders, breedCap, usage, generations, selection) => ({
    options: {
      founders, breedCap, usage, generations, selection,
      detailAt: plan.reportGenerations.filter((generation) => generation <= generations),
    },
    seeds: Array.from({ length: plan.replicates }, (_, index) =>
      [plan.baseSeed, founders, breedCap, usage, generations, selection, index + 1].join('|')),
  })
  const runs = await runReplicates([
    ...simulatedCells.map(({ breedCap, usage, generations }) => job(plan.founders, breedCap, usage, generations, 'random')),
    ...caps.map((breedCap) => job(plan.founders, breedCap, medium, practicalLength(breedCap, medium), 'favor-recessive')),
    ...batchCells.map(({ founders, breedCap }) => job(founders, breedCap, medium, end, 'random')),
  ])
  const populationRuns = new Map(simulatedCells.map((cell, index) => [cell, runs[index]]))
  const favorRuns = runs.slice(simulatedCells.length)
  const batchRuns = favorRuns.slice(caps.length)

  const population = populationCells.map((cell) => {
    const { breedCap, scenario, usage, generations } = cell
    const cellRuns = populationRuns.get(cell) ?? null
    const at = (generation) => ({
      calculated: rounded(populationMultiple(breedCap, usage, generation)),
      simulated: cellRuns && generation <= generations
        ? spread(cellRuns.map((run) => run.populations[generation] / plan.founders))
        : null,
    })
    return {
      breedCap, scenario, usage,
      growthPerGeneration: growthPerGeneration(breedCap, usage),
      runsOverCeiling: cellRuns && cellRuns.filter((run) => run.populations[end] / plan.founders > ceiling.maxPopulationMultiple).length,
      populationMultiple: Object.fromEntries(plan.reportGenerations.map((generation) => [generation, at(generation)])),
      birthsInCeilingGeneration: rounded(birthMultiple(breedCap, usage, end)),
      genetics: cellRuns && scenario === ceiling.scenario ? geneticSummary(genetics, cellRuns) : null,
    }
  })

  const founderBatches = batchCells.map(({ founders, breedCap }, index) => ({
    founders, breedCap, usage: medium,
    runsMissingAnAllele: batchRuns[index].filter((run) => run.details[end].allelesMissing > 0).length,
    birthsInCeilingGeneration: spread(batchRuns[index].map((run) => run.births[end])),
  }))

  return {
    versions: {
      registry: ruleset.registryVersion, dominance: ruleset.dominanceVersion,
      ruleset: ruleset.rulesetVersion, plan: plan.planVersion,
    },
    mutationsEnabled: ruleset.mutation.enabled,
    replicates: plan.replicates,
    founders: plan.founders,
    ceiling,
    highestSafeUsage: Object.fromEntries(
      caps.map((cap) => [cap, rounded(highestSafeUsage(cap, end, ceiling.maxPopulationMultiple))]),
    ),
    population,
    favorRecessive: caps.map((breedCap, index) => ({ breedCap, usage: medium, genetics: geneticSummary(genetics, favorRuns[index]) })),
    founderBatches,
  }
}

function geneticSummary(genetics, runs) {
  return Object.fromEntries(
    Object.keys(runs[0].details).map((generation) => {
      const details = runs.map((run) => run.details[generation])
      const shareFor = (alleleCount) => {
        const shares = details.filter((detail) => detail.size > 0).map((detail) => {
          const chosen = detail.mostRecessiveShare.filter((_, gene) => genetics.genes[gene].order.length === alleleCount)
          return chosen.reduce((sum, share) => sum + share, 0) / chosen.length
        })
        return shares.length > 0 ? spread(shares).median : null
      }
      return [generation, {
        births: spread(details.map((detail) => detail.size)),
        allelesMissing: spread(details.map((detail) => detail.allelesMissing)),
        distinctLooks: spread(details.map((detail) => detail.distinctLooks)),
        mostRecessiveShareFourAlleles: shareFor(4),
        mostRecessiveShareThreeAlleles: shareFor(3),
      }]
    }),
  )
}

/** The median and the 5th to 95th percentile. */
function spread(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const at = (share) => rounded(sorted[Math.round((sorted.length - 1) * share)])
  return { median: at(0.5), low: at(0.05), high: at(0.95) }
}

const rounded = (value) => Number(value.toPrecision(6))

function wholeNumbers([low, high]) {
  return Array.from({ length: high - low + 1 }, (_, index) => low + index)
}

function calendarGrid({ ruleset, plan }) {
  const { lifetimeBreedCap, maturityDays, cooldownDays } = ruleset.numeric
  const ceiling = ruleset.releaseCeiling.maxPopulationMultiple
  const lines = [`breed_cap,usage,maturity_days,cooldown_days,${plan.calendarDays.map((day) => `population_x_day_${day}`).join()},first_day_over_${ceiling}x`]
  for (const breedCap of wholeNumbers(lifetimeBreedCap.range)) {
    for (const { usage } of plan.usageScenarios) {
      for (const maturity of wholeNumbers(maturityDays.range)) {
        for (const cooldown of wholeNumbers(cooldownDays.range)) {
          const row = calendarRow({ breedCap, usage, maturityDays: maturity, cooldownDays: cooldown }, plan, ceiling)
          lines.push([breedCap, usage, maturity, cooldown, ...row.multiples, row.passes ?? ''].join())
        }
      }
    }
  }
  return `${lines.join('\n')}\n`
}

function calendarRow(options, plan, ceiling) {
  const population = populationByDay({ ...options, days: Math.max(...plan.calendarDays) })
  return {
    multiples: plan.calendarDays.map((day) => rounded(population[day])),
    passes: dayPopulationPasses(ceiling, { ...options, days: TEN_YEARS }),
  }
}

// ---------- Writing the files ----------

const generatedNote = (source) => `<!-- Generated from ${source} by scripts/generate.mjs. Do not edit by hand. -->`

function dominanceTable({ registry, dominance, genetics }) {
  const alleles = new Map(registry.loci.flatMap((locus) => locus.alleles.map((allele) => [allele.id, allele])))
  const sections = genetics.genes.map((gene) => {
    const name = (id) => alleles.get(id).displayName
    const hasColor = gene.order.some((id) => alleles.get(id).fixedColor)
    const list = table(
      ['Rank', 'ID', 'Name', ...(hasColor ? ['Fixed color'] : [])],
      gene.order.map((id, rank) => [rank + 1, `\`${id}\``, name(id), ...(hasColor ? [alleles.get(id).fixedColor] : [])]),
    )
    const grid = table(
      ['Shows', ...gene.order.map(name)],
      gene.order.map((row, i) => [`**${name(row)}**`, ...gene.order.map((_, j) => name(gene.order[Math.min(i, j)]))]),
    )
    return `## ${gene.name} (\`${gene.id}\`)\n\n${list}\n\nWhat an animal shows for each pair of alleles:\n\n${grid}`
  })
  return `${generatedNote('registry/*.v1.json')}

# Spriglet allele registry and dominance table

- Registry version: \`${registry.registryVersion}\`
- Dominance version: \`${dominance.dominanceVersion}\`

Rank 1 is the most dominant. The order of the two alleles never changes what shows.
${registry.idPolicy}

${sections.join('\n\n')}
`
}

function crossesFile({ registry, dominance, genetics }) {
  const cases = singleGeneCrosses(genetics.genes)
  return `{
  "fixtureVersion": "1.0.0",
  "registryVersion": "${registry.registryVersion}",
  "dominanceVersion": "${dominance.dominanceVersion}",
  "origin": "Calculated by a formula that is separate from the inheritance engine. Do not edit by hand.",
  "meaning": "Every possible single-gene cross, and how many of the four equally likely children show each allele.",
  "cases": [
${cases.map((entry) => `    ${JSON.stringify(entry)}`).join(',\n')}
  ]
}
`
}

function table(headers, rows, numeric = false) {
  const divider = headers.map((_, index) => (numeric && index > 0 ? '---:' : '---'))
  return [headers, divider, ...rows].map((row) => `| ${row.join(' | ')} |`).join('\n')
}

function times(value) {
  /** @type {[number, string][]} */
  const scales = [[1e12, ' trillion'], [1e9, ' billion'], [1e6, ' million']]
  if (value >= 1e15) return 'over 1,000 trillion x'
  for (const [size, word] of scales) if (value >= size) return `${(value / size).toFixed(1)}${word} x`
  return value >= 100 ? `${Math.round(value).toLocaleString('en-US')}x` : `${value.toFixed(1)}x`
}

const percent = (share, digits = 0) => `${(share * 100).toFixed(digits)}%`
const joinWords = (items) => (items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`)
const passDay = (day) => (day === null ? 'not in 10 years' : `day ${day}`)

function simulationReport({ ruleset, plan }, results) {
  const { ceiling } = results
  const limit = ceiling.maxPopulationMultiple
  const end = ceiling.generation
  const caps = wholeNumbers(ruleset.numeric.lifetimeBreedCap.range)
  const approved = ruleset.numeric.lifetimeBreedCap.value
  const approvedDays = [ruleset.numeric.maturityDays.value, ruleset.numeric.cooldownDays.value]
  const cell = (cap, scenario) => results.population.find((entry) => entry.breedCap === cap && entry.scenario === scenario)
  const mediumOf = (cap) => cell(cap, ceiling.scenario)
  const medianOf = (cap) => mediumOf(cap).populationMultiple[end].simulated.median
  const passing = caps.filter((cap) => medianOf(cap) <= limit)
  const failing = caps.filter((cap) => medianOf(cap) > limit)
  const usage = mediumOf(approved).usage
  const safeInWorst = caps.filter((cap) => cell(cap, 'worst').populationMultiple[end].calculated <= limit)
  const verdict = (cap) => (medianOf(cap) <= limit ? 'Pass' : '**Fail**')
  const calendar = (cap, share, maturityDays, cooldownDays) =>
    calendarRow({ breedCap: cap, usage: share, maturityDays, cooldownDays }, plan, limit)

  const withReleases = (share) => populationWithReleases(
    { breedCap: approved, usage: share, maturityDays: approvedDays[0], cooldownDays: approvedDays[1], days: TEN_YEARS },
    ruleset.founders.laterReleases,
  )

  const ceilingTable = table(
    ['Breed cap', 'Median', '5th-95th percentile', `Runs over ${limit}x`, 'Result', 'Worst case', 'Passes only if usage stays at or below'],
    caps.map((cap) => {
      const { simulated } = mediumOf(cap).populationMultiple[end]
      return [
        cap === approved ? `**${cap} (approved)**` : cap, times(simulated.median), `${times(simulated.low)}-${times(simulated.high)}`,
        `${mediumOf(cap).runsOverCeiling} of ${results.replicates}`, verdict(cap),
        times(cell(cap, 'worst').populationMultiple[end].calculated),
        // Rounded down, so the printed figure is itself safe.
        percent(Math.floor(results.highestSafeUsage[cap] * 100) / 100),
      ]
    }), true)

  const usageTable = (generation) => table(
    ['Breed cap', ...plan.usageScenarios.map(({ id, usage: share }) => `${id} (${percent(share)})`)],
    caps.map((cap) => [cap, ...plan.usageScenarios.map(({ id }) => {
      const { calculated, simulated } = cell(cap, id).populationMultiple[generation]
      return simulated ? times(simulated.median) : `${times(calculated)}*`
    })]), true)

  const steadinessTable = table(
    ['Breed cap', 'Change in births each generation', `Births in generation ${end} per 1,000 founders`, 'Population over time'],
    caps.map((cap) => {
      const growth = mediumOf(cap).growthPerGeneration
      const change = growth === 1 ? 'none' : `${growth > 1 ? '+' : '-'}${percent(Math.abs(growth - 1))}`
      const settles = growth < 1 ? `settles near ${times(1 / (1 - growth))}` : 'never stops growing'
      return [cap, change, Math.round(mediumOf(cap).birthsInCeilingGeneration * 1000).toLocaleString('en-US'), settles]
    }), true)

  const paceTable = (share) => table(
    ['Breed cap', 'Maturity / cooldown', ...plan.calendarDays.map((day) => `Day ${day}`), `Passes ${limit}x`],
    caps.flatMap((cap) => [[3, 3], [7, 7], [14, 14]].map(([maturity, cooldown]) => {
      const row = calendar(cap, share, maturity, cooldown)
      return [cap, `${maturity} / ${cooldown} days`, ...row.multiples.map(times), passDay(row.passes)]
    })), true)

  const samples = [3, 7, 10, 14]
  const waitTable = table(
    ['Maturity', ...samples.map((days) => `${days}-day cooldown`)],
    samples.map((maturity) => [`${maturity} days`, ...samples.map((cooldown) => passDay(calendar(approved, 1, maturity, cooldown).passes))]),
    true)

  const geneticsTable = table(
    ['Breed cap', 'Breeding style', `Births in generation ${end}`, 'Alleles missing (of 21)', 'Different looks (of 1,728)', 'Most recessive look, 4-allele genes', 'Most recessive look, 3-allele genes'],
    caps.flatMap((cap) => [
      ['random', mediumOf(cap).genetics[end]],
      ['favors recessive looks', results.favorRecessive.find((entry) => entry.breedCap === cap).genetics[end]],
    ].map(([style, summary]) => [
      cap, style, summary.births.median.toLocaleString('en-US'),
      ...(summary.births.median === 0 ? ['all', 'none', 'none', 'none'] : [
        summary.allelesMissing.median, summary.distinctLooks.median.toLocaleString('en-US'),
        percent(summary.mostRecessiveShareFourAlleles, 1), percent(summary.mostRecessiveShareThreeAlleles, 1),
      ]),
    ])), true)

  const lateRows = caps.filter((cap) => mediumOf(cap).genetics[20]).map((cap) => {
    const summary = mediumOf(cap).genetics[20]
    return [cap, summary.births.median.toLocaleString('en-US'), summary.allelesMissing.median]
  })

  const batchTable = table(
    ['Founders', ...caps.map((cap) => `Cap ${cap}`)],
    plan.founderBatchSizes.map((founders) => [founders.toLocaleString('en-US'), ...caps.map((cap) => {
      const entry = results.founderBatches.find((batch) => batch.founders === founders && batch.breedCap === cap)
      return `${entry.runsMissingAnAllele} of ${results.replicates}`
    })]), true)

  // Generation 10 on a calendar: ten times the average age of a parent at a birth.
  const generationDays = approvedDays[0] + ((approved - 1) / 2) * approvedDays[1]
  const endDay = Math.round(end * generationDays)
  const { launchBatch, laterReleases } = ruleset.founders
  const releaseSize = launchBatch * laterReleases.maxShareOfLaunchBatch
  const releaseDays = [endDay, 365, 730]
  const releaseTable = table(
    ['Usage', ...releaseDays.map((day, index) => (index === 0 ? `Day ${day} (about generation ${end})` : `Day ${day}`)), `Passes ${limit}x`],
    plan.usageScenarios.map(({ id, usage: share }) => {
      const days = withReleases(share)
      const passes = days.findIndex((multiple) => multiple > limit)
      return [`${id} (${percent(share)})`, ...releaseDays.map((day) => times(days[day])), passDay(passes === -1 ? null : passes)]
    }), true)
  const releasedBy = (day) => Math.max(0, Math.floor((day - laterReleases.afterLiveDays) / laterReleases.perRollingDays) + 1)

  return `${generatedNote('rules/simulation-plan.v1.json')}

# Spriglet population simulation report

Ruleset \`${results.versions.ruleset}\`, registry \`${results.versions.registry}\`, dominance \`${results.versions.dominance}\`, plan \`${results.versions.plan}\`. Mutations: ${results.mutationsEnabled ? 'ON' : 'off'}.

## Result

**The approved breed cap of ${approved} ${passing.includes(approved) ? 'passes' : 'FAILS'} the release ceiling.** In the median ${ceiling.scenario}-usage run, the population reaches ${times(medianOf(approved))} the founders by generation ${end}. The ceiling is ${limit}x.

**Worst case:** if owners use every breed, a cap of ${approved} reaches ${times(cell(approved, 'worst').populationMultiple[end].calculated)}.

The values below were approved in decision D-009: a breed cap of ${approved}, ${approvedDays[0]}-day maturity, ${approvedDays[1]}-day cooldown and ${launchBatch} founders.

- Caps that pass: ${passing.length > 0 ? joinWords(passing) : 'none'}.
- Caps that fail: ${failing.length > 0 ? joinWords(failing) : 'none'}.
- Maturity and cooldown days don't affect this result. They change how fast the population grows, not how large each generation is.

${ceilingTable}

- **Usage** is the share of all lifetime breeds that owners actually use. The ${ceiling.scenario} scenario assumes ${percent(usage)}. That is an assumption set before the first run, not a measurement.
- **Population** counts all living founders plus every offspring born, as D-009 defines it. Nothing removes an animal in the MVP.
- **Worst case** means every breed is used. It is calculated exactly, for launch founders only. Caps that stay within ${limit}x even then: ${joinWords(safeInWorst) || 'none'}.

## Why steady breeding still fails the ceiling

If births neither rise nor fall, each generation adds as many animals as there were founders. After ${end} generations that is ${times(end + 1)}, already over ${limit}x. So any cap that passes also means fewer births every generation, unless new founders are added. D-009 allows limited later releases, covered below.

At ${percent(usage)} usage:

${steadinessTable}

## Every usage level

Population by generation 10, as a multiple of the founders:

${usageTable(10)}

Population by generation 20:

${usageTable(20)}

\\* Calculated with the exact formula, because simulating every animal would be impractical. Other values are the median of ${results.replicates} simulated runs with ${results.founders.toLocaleString('en-US')} founders each.

## Later founder releases

D-009 allows up to ${releaseSize} more founders in any ${laterReleases.perRollingDays} days, starting after ${laterReleases.afterLiveDays} days of live data. This table assumes the largest release every time, at the approved numbers. It still compares against the ${launchBatch} launch founders.

${releaseTable}

- By day ${endDay}, about when generation ${end} is born, only ${releasedBy(endDay)} later release${releasedBy(endDay) === 1 ? '' : 's'} can have happened.
- At ${percent(usage)} usage, later releases ${withReleases(usage)[endDay] <= limit ? `don't break the ceiling at generation ${end}, but they do keep adding animals after it` : `BREAK the ceiling at generation ${end}`}.

## Maturity and cooldown

These figures assume every pair breeds the moment it can, so real growth should be slower. All 144 maturity and cooldown combinations from 3 to 14 days, for every cap and usage level, are in [calendar-grid.csv](calendar-grid.csv).

At ${percent(usage)} usage:

${paceTable(usage)}

Worst case, with every breed used:

${paceTable(1)}

With the approved cap of ${approved}, the worst case passes ${limit}x on:

${waitTable}

At the approved ${approvedDays[0]}-day maturity and ${approvedDays[1]}-day cooldown, that is ${passDay(calendar(approved, 1, ...approvedDays).passes)}.

## Genetic variety

Medians for the animals born in generation ${end}, at ${percent(usage)} usage with ${results.founders.toLocaleString('en-US')} founders:

${geneticsTable}

- With random pairing, the most recessive look stays near 6.3% for four-allele genes and 11.1% for three-allele genes.
- When owners breed their most recessive-looking animals more often, those looks become common. This supports launching without rarity labels (D-005).

By generation 20 with random pairing:

${table(['Breed cap', 'Births in generation 20', 'Alleles missing (of 21)'], lateRows, true)}

A low cap eventually runs out of breeding animals, and their alleles go with them. Without mutations, only the later founder releases allowed by D-009 can bring a lost allele back.

## Founder batch size

Runs in which at least one of the 21 alleles was missing from generation ${end}, at ${percent(usage)} usage:

${batchTable}

The approved batch is ${launchBatch}.

## Limits of this model

- **Usage is unknown.** It matters more than any other input, and only beta data can settle it.
- **Same-owner pairing isn't modeled directly.** It makes some breeds unusable, which acts like lower usage. It would also raise inbreeding inside each owner's group, which this report doesn't measure.
- **Animals pair within their own generation.** Pairing across generations would give the same number of animals or fewer by generation ${end}.
- **Later releases are averages only.** They are in the calendar figures but not in the genetic results.
- **Owners quitting, trading, prices and land limits aren't modeled.** These are scenarios, not forecasts.
`
}
