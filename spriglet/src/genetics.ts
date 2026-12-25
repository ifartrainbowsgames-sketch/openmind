/** Inheritance and eligibility. Pure functions; conformance is tested against the Genetics lead's fixtures. */
import { createHash } from 'node:crypto'
import type { Contracts } from './contracts.ts'

type Genes = Contracts['genes']
/** Gene ID to [allele from parent A, allele from parent B]. */
export type Genotype = Record<string, [string, string]>
/** Gene ID to the allele that shows. */
export type Look = Record<string, string>
/** For each gene in order, 0 passes on the parent's first stored allele and 1 the second. */
export interface Picks {
  parentA: number[]
  parentB: number[]
}

/**
 * One unbiased draw per parent per gene. The seed comes from a cryptographic
 * generator and is stored with the birth, so an audit can repeat the draw.
 */
export function picksFrom(seed: string, genes: Genes): Picks {
  const draw = (side: string) =>
    genes.map(({ id }) => createHash('sha256').update(`${seed}:${side}:${id}`).digest().readUInt8(0) & 1)
  return { parentA: draw('A'), parentB: draw('B') }
}

export function inherit(a: Genotype, b: Genotype, picks: Picks, genes: Genes): Genotype {
  return Object.fromEntries(
    genes.map(({ id }, index) => [id, [pick(a, id, picks.parentA[index]), pick(b, id, picks.parentB[index])]]),
  )
}

export function lookOf(genotype: Genotype, genes: Genes): Look {
  return Object.fromEntries(
    genes.map(({ id, order }) => [id, order.find((allele) => genotype[id]?.includes(allele)) ?? unknownGene(id)]),
  )
}

export interface Candidate {
  id: string
  ownerId: string
  maturesAt: number
  cooldownUntil: number
  breedsUsed: number
  frozen: boolean
}

/** Every reason a pair cannot breed, in the fixed order the fixtures define. */
export function breedingBlockers(
  a: Candidate,
  b: Candidate,
  request: { ownerId: string; rulesetVersion: string },
  rules: Pick<Contracts, 'rulesetVersion' | 'breedCap'>,
  now: number,
): string[] {
  const either = (test: (animal: Candidate) => boolean) => test(a) || test(b)
  const checks: [string, boolean][] = [
    ['RULESET_MISMATCH', request.rulesetVersion !== rules.rulesetVersion],
    ['SELF_PAIR', a.id === b.id],
    ['FROZEN', either((animal) => animal.frozen)],
    ['NOT_OWNER', either((animal) => animal.ownerId !== request.ownerId)],
    ['IMMATURE', either((animal) => now < animal.maturesAt)],
    ['ON_COOLDOWN', either((animal) => now < animal.cooldownUntil)],
    ['NO_BREEDS_LEFT', either((animal) => animal.breedsUsed >= rules.breedCap)],
  ]
  return checks.filter(([, blocked]) => blocked).map(([code]) => code)
}

function pick(genotype: Genotype, gene: string, which: number | undefined): string {
  return genotype[gene]?.[which as 0 | 1] ?? unknownGene(gene)
}

function unknownGene(gene: string): never {
  throw new Error(`Genotype has no usable alleles for ${gene}`)
}
