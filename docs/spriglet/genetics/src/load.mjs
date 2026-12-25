// Reads the versioned data files and refuses to continue if they disagree.
import { readFileSync } from 'node:fs'
import { createGenetics } from './genetics.mjs'

/** @param {string} relativePath path inside the genetics package */
export function readJson(relativePath) {
  return JSON.parse(readFileSync(new URL(`../${relativePath}`, import.meta.url), 'utf8'))
}

/** Throws on any ruleset this MVP must not run with. */
export function validateRuleset(ruleset, registry, dominance) {
  const mutation = ruleset.mutation
  if (!mutation || mutation.enabled !== false || mutation.ratePerAllele !== 0) {
    throw new Error('Mutations must stay disabled at launch.')
  }
  if (ruleset.registryVersion !== registry.registryVersion) {
    throw new Error('The ruleset names a different allele registry version.')
  }
  if (ruleset.dominanceVersion !== dominance.dominanceVersion) {
    throw new Error('The ruleset names a different dominance table version.')
  }
  for (const [name, { value, range }] of Object.entries(ruleset.numeric)) {
    const [low, high] = range
    if (![value, low, high].every(Number.isInteger) || value < low || value > high) {
      throw new Error(`${name} must be a whole number inside its approved range.`)
    }
  }
}

export function loadPackage() {
  const registry = readJson('registry/alleles.v1.json')
  const dominance = readJson('registry/dominance.v1.json')
  const ruleset = readJson('rules/ruleset.v1.json')
  const plan = readJson('rules/simulation-plan.v1.json')
  validateRuleset(ruleset, registry, dominance)
  if (plan.founders !== ruleset.founders.launchBatch) {
    throw new Error('The simulation plan must use the approved founder batch.')
  }
  return { registry, dominance, ruleset, plan, genetics: createGenetics(registry, dominance) }
}

/** The settings the eligibility rules and the reference ledger need. */
export function settingsFrom(ruleset) {
  return {
    breedCap: ruleset.numeric.lifetimeBreedCap.value,
    maturityDays: ruleset.numeric.maturityDays.value,
    cooldownDays: ruleset.numeric.cooldownDays.value,
    rulesetVersion: ruleset.rulesetVersion,
  }
}
