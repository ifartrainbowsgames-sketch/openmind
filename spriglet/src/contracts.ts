import { readFileSync } from 'node:fs'

export type Grid = 'aditi' | 'agni'

/** The Genetics lead's files, vendored unchanged under contracts/genetics. */
export interface AlleleRegistry {
  registryVersion: string
  loci: { id: string; alleles: { id: string }[] }[]
}
export interface DominanceTable {
  dominanceVersion: string
  registryVersion: string
  model: string
  /** Most dominant allele first. */
  order: Record<string, string[]>
}
export interface Ruleset {
  rulesetVersion: string
  registryVersion: string
  dominanceVersion: string
  mutation: { enabled: boolean; ratePerAllele: number }
  pairing: { sexes: boolean; selfPairingAllowed: boolean; relatedPairsAllowed: boolean; sameOwnerRequired: boolean }
  birth: { offspringPerBreeding: number; breedsUsedPerParent: number; eggObject: boolean }
  numeric: Record<'lifetimeBreedCap' | 'maturityDays' | 'cooldownDays', { value: number; range: number[] }>
  founders: {
    launchBatch: number
    releasedAs: string
    laterReleases: { afterLiveDays: number; maxShareOfLaunchBatch: number; perRollingDays: number; producerApprovalRequired: boolean; exactAlleleCountsPublished: boolean }
  }
}

export interface AssetManifest {
  manifestVersion: string
  registryVersion: string
  residentScripts: number
  boundsMetres: number[]
  links: Record<string, { root: boolean; faces: string[] }>
  faceVariants: Record<string, { link: string; faces: Record<string, number> }>
  /** Shown instead of the crest. Cosmetic, so never part of the genes. */
  accessories: { link: string; faces: Record<string, number> }
  /** Link name to asset name; `{gene}` is replaced by the visible allele. */
  textures: Record<string, string>
  assetIds: Record<Grid, Record<string, string>>
  landImpact: { target: number; waiver: number }
  gate0Evidence: { landImpact: number | null; allTraitsCorrect: boolean | null; linksChangeLodTogether: boolean | null }
}

export interface ContractFiles {
  registry: AlleleRegistry
  dominance: DominanceTable
  ruleset: Ruleset
  manifest: AssetManifest
}

/** What the service runs on, once the files are known to agree. */
export interface Contracts {
  /** In registry order, which is also the order of the inheritance draws. */
  genes: { id: string; order: string[] }[]
  rulesetVersion: string
  manifestVersion: string
  breedCap: number
  maturitySeconds: number
  cooldownSeconds: number
}

const DAY_SECONDS = 86_400
const LINKS = ['spriglet_body', 'spriglet_eyes', 'spriglet_crest', 'spriglet_tail']
const ACCESSORIES = ['mushroom-cap', 'rain-hood', 'flower-crown']
const MAX_FACES_PER_LINK = 8 // Second Life limit for one mesh
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/

export function contractErrors({ registry, dominance, ruleset, manifest }: ContractFiles): string[] {
  const errors: string[] = []
  const expect = (ok: boolean, message: string) => {
    if (!ok) errors.push(message)
  }
  const genes = registry.loci.map((locus) => locus.id)
  const allelesOf = (gene: string) => registry.loci.find((locus) => locus.id === gene)?.alleles.map((allele) => allele.id) ?? []

  expect(dominance.registryVersion === registry.registryVersion, 'the dominance table names another registry version')
  expect(ruleset.registryVersion === registry.registryVersion, 'the ruleset names another registry version')
  expect(ruleset.dominanceVersion === dominance.dominanceVersion, 'the ruleset names another dominance version')
  expect(manifest.registryVersion === registry.registryVersion, 'the manifest names another registry version')
  expect(dominance.model === 'complete', 'only complete dominance is implemented')
  expect(sameSet(Object.keys(dominance.order), genes), 'the dominance table must cover every gene')
  for (const gene of genes) expect(sameSet(dominance.order[gene] ?? [], allelesOf(gene)), `${gene}: dominance must list each allele once`)

  // The service implements exactly these rules. Any other value would be ignored silently.
  expect(!ruleset.mutation.enabled && ruleset.mutation.ratePerAllele === 0, 'mutations must stay disabled')
  expect(!ruleset.pairing.sexes && !ruleset.pairing.selfPairingAllowed, 'sexes and self-pairing are not supported')
  expect(ruleset.pairing.relatedPairsAllowed, 'blocking related pairs is not implemented')
  expect(ruleset.pairing.sameOwnerRequired, 'the MVP supports same-owner pairing only')
  expect(ruleset.birth.offspringPerBreeding === 1 && ruleset.birth.breedsUsedPerParent === 1, 'one breed gives one child')
  // The founder limits live in the database (migrations/0001_init.sql).
  const { launchBatch, releasedAs, laterReleases: later } = ruleset.founders
  expect(launchBatch === 600 && releasedAs === 'adult', 'the launch batch is 600 adults')
  expect(later.afterLiveDays === 90 && later.perRollingDays === 90 && later.maxShareOfLaunchBatch === 0.1, 'later founder releases follow D-009')
  expect(later.producerApprovalRequired && later.exactAlleleCountsPublished, 'later founders need approval and published counts')
  for (const [name, { value, range }] of Object.entries(ruleset.numeric)) {
    const [low = NaN, high = NaN] = range
    expect(Number.isInteger(value) && value > 0 && value >= low && value <= high, `${name} is outside its approved range`)
  }

  expect(manifest.residentScripts === 1, 'the approved architecture has one resident script')
  expect(manifest.boundsMetres.length === 3 && manifest.boundsMetres.every((size) => size > 0), 'the shared bounds need three sizes')
  expect(sameSet(Object.keys(manifest.links), LINKS), `links must be exactly ${LINKS.join(', ')}`)
  expect(sameSet(Object.keys(manifest.textures), LINKS), 'every link needs a texture rule')
  for (const [name, { root, faces }] of Object.entries(manifest.links)) {
    expect(root === (name === 'spriglet_body'), `${name}: only spriglet_body is the root`)
    expect(faces.length <= MAX_FACES_PER_LINK, `${name}: a mesh link has at most ${MAX_FACES_PER_LINK} faces`)
    // The uploader numbers faces by sorting material names, so the list must already be sorted.
    expect(faces.every((face, index) => face.startsWith(`f${index}_`)), `${name}: face names must be f0_, f1_, ... in order`)
    expect(faces.filter(isBounds).length === 1, `${name}: needs exactly one hidden bounds face`)
  }

  const visible = new Set(Object.values(manifest.textures).flatMap(genesIn))
  for (const [gene, { link, faces }] of Object.entries(manifest.faceVariants)) {
    visible.add(gene)
    const numbers = Object.values(faces)
    const boundsFace = manifest.links[link]?.faces.findIndex(isBounds) ?? 0
    expect(sameSet(Object.keys(faces), allelesOf(gene)), `${gene}: faces must cover each allele once`)
    expect(new Set(numbers).size === numbers.length, `${gene}: two alleles share a face`)
    expect(numbers.every((face) => face >= 0 && face < boundsFace), `${gene}: face number is not a variant face of ${link}`)
  }
  // Accessories come after the bounds face, so adding one never renumbers a trait.
  const { link: hatLink, faces: hats } = manifest.accessories
  expect(hatLink === 'spriglet_crest' && sameSet(Object.keys(hats), ACCESSORIES), `accessories must be ${ACCESSORIES.join(', ')} on spriglet_crest`)
  for (const [name, { faces }] of Object.entries(manifest.links)) {
    const extra = faces.map((_, index) => index).slice(faces.findIndex(isBounds) + 1)
    expect(sameSet(extra, name === hatLink ? Object.values(hats) : []), `${name}: the faces after bounds must be its accessories`)
  }
  expect(sameSet([...visible], genes), 'every gene must be visible through a face or a texture')
  for (const [grid, ids] of Object.entries(manifest.assetIds)) {
    for (const [name, id] of Object.entries(ids)) expect(UUID.test(id), `${grid}.${name} is not a lowercase UUID`)
  }
  return errors
}

/** Everything still standing between these files and a release on `grid`. */
export function releaseBlockers(files: ContractFiles, grid: Grid): string[] {
  const { registry, dominance, ruleset, manifest } = files
  const blockers = contractErrors(files)
  const versions = { registry: registry.registryVersion, dominance: dominance.dominanceVersion, ruleset: ruleset.rulesetVersion, manifest: manifest.manifestVersion }
  for (const [name, version] of Object.entries(versions)) {
    if (version.includes('-')) blockers.push(`Gate 2: ${name} ${version} is a pre-release version`)
  }

  const { landImpact, allTraitsCorrect, linksChangeLodTogether } = manifest.gate0Evidence
  if (landImpact === null) blockers.push('Gate 0: land impact has not been measured in-world')
  else if (landImpact > manifest.landImpact.waiver) blockers.push(`Gate 0: land impact ${landImpact} fails`)
  else if (landImpact > manifest.landImpact.target) blockers.push(`Gate 0: land impact ${landImpact} needs a Producer waiver`)
  if (!allTraitsCorrect) blockers.push('Gate 0: the 27 trait combinations are not confirmed (T6)')
  if (!linksChangeLodTogether) blockers.push('Gate 0: shared bounds are not confirmed (T3)')

  const missing = requiredAssets(files).filter((name) => !manifest.assetIds[grid][name])
  if (missing.length > 0) blockers.push(`${missing.length} asset IDs are missing on ${grid}: ${missing.join(', ')}`)
  return blockers
}

export function requiredAssets({ registry, manifest }: ContractFiles): string[] {
  const names = Object.values(manifest.textures).flatMap((template) =>
    genesIn(template).reduce(
      (partial, gene) => {
        const alleles = registry.loci.find((locus) => locus.id === gene)?.alleles ?? []
        return partial.flatMap((name) => alleles.map((allele) => name.replace(`{${gene}}`, allele.id)))
      },
      [template],
    ),
  )
  return [...new Set(names)].sort()
}

export function readContractFiles(): ContractFiles {
  return {
    registry: readJson('genetics/alleles.v1.json') as AlleleRegistry,
    dominance: readJson('genetics/dominance.v1.json') as DominanceTable,
    ruleset: readJson('genetics/ruleset.v1.json') as Ruleset,
    manifest: readJson('asset-manifest.v1.json') as AssetManifest,
  }
}

export function toContracts(files: ContractFiles): Contracts {
  const errors = contractErrors(files)
  if (errors.length > 0) throw new Error(`Invalid Spriglet contracts:\n- ${errors.join('\n- ')}`)
  const { registry, dominance, ruleset, manifest } = files
  return {
    genes: registry.loci.map(({ id }) => ({ id, order: dominance.order[id] ?? [] })),
    rulesetVersion: ruleset.rulesetVersion,
    manifestVersion: manifest.manifestVersion,
    breedCap: ruleset.numeric.lifetimeBreedCap.value,
    maturitySeconds: ruleset.numeric.maturityDays.value * DAY_SECONDS,
    cooldownSeconds: ruleset.numeric.cooldownDays.value * DAY_SECONDS,
  }
}

function readJson(name: string): unknown {
  return JSON.parse(readFileSync(new URL(`../contracts/${name}`, import.meta.url), 'utf8'))
}

function genesIn(template: string): string[] {
  return [...template.matchAll(/\{(\w+)\}/g)].map((match) => match[1] ?? '')
}

const isBounds = (face: string) => face.endsWith('_bounds')

function sameSet<T>(a: readonly T[], b: readonly T[]): boolean {
  return a.length === b.length && new Set([...a, ...b]).size === a.length
}
