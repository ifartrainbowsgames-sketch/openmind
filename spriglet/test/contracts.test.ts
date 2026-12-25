import { existsSync, readFileSync } from 'node:fs'
import { describe, expect, test } from 'vitest'
import { contractErrors, readContractFiles, releaseBlockers, requiredAssets, toContracts, type ContractFiles } from '../src/contracts.ts'
import { REFUSALS } from '../src/errors.ts'
import { animalKey, sign, verify } from '../src/signing.ts'
import { MASTER_KEY, type Json } from './harness.ts'

const read = (path: string) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n')

test('the shipped contracts agree with each other', () => {
  expect(contractErrors(readContractFiles())).toEqual([])
})

describe('the asset manifest', () => {
  const { manifest } = readContractFiles()

  test('has the four links with their hidden bounds face', () => {
    const counts = Object.fromEntries(Object.entries(manifest.links).map(([name, { faces }]) => [name, faces.length]))
    expect(counts).toEqual({ spriglet_body: 2, spriglet_eyes: 4, spriglet_crest: 7, spriglet_tail: 4 })
    expect(Object.values(manifest.links).map(({ faces }) => faces.filter((face) => face.endsWith('_bounds')))).toEqual([['f1_bounds'], ['f3_bounds'], ['f3_bounds'], ['f3_bounds']])
  })

  test('has the D-011 bounds and three accessories after the crest bounds face', () => {
    expect(manifest.boundsMetres).toEqual([0.4, 0.46, 0.45])
    expect(manifest.links.spriglet_crest!.faces.slice(4)).toEqual(['f4_mushroomcap', 'f5_rainhood', 'f6_flowercrown'])
    expect(manifest.accessories.faces).toEqual({ 'mushroom-cap': 4, 'rain-hood': 5, 'flower-crown': 6 })
  })

  test('needs 16 body textures, 4 eye textures and one accent atlas', () => {
    const names = requiredAssets(readContractFiles())
    expect(names).toHaveLength(21)
    expect(names).toEqual(expect.arrayContaining(['accents', 'body_BC04_PT03', 'eyes_EC04']))
  })
})

describe('the Gate 0 scripts', () => {
  const { manifest } = readContractFiles()
  const creature = read('lsl/gate0/spriglet_g0_creature.lsl')

  test('the creature uses the bounds, links and faces of the manifest', () => {
    expect(creature.match(/REST_SIZE = <(.+)>/)?.[1]?.split(', ').map(Number)).toEqual(manifest.boundsMetres)
    const names = [...(creature.match(/list names = \[(.+)\]/)?.[1] ?? '').matchAll(/"([^"]+)"/g)].map((match) => match[1])
    expect(names).toEqual(['the root', 'spriglet_eyes', 'spriglet_crest', 'spriglet_tail'])
    const faces = ['spriglet_body', ...names.slice(1)].map((name) => manifest.links[name!]!.faces.length)
    expect(creature).toContain(`list faces = [${faces.join(', ')}];`)
    // "none", then the accessories in face order, shifted past the bounds face
    expect(creature).toContain('["none", "cap", "hood", "crown"]')
    expect(creature).toContain('choice += 3;')
    expect(Object.entries(manifest.accessories.faces)).toEqual([['mushroom-cap', 4], ['rain-hood', 5], ['flower-crown', 6]])
  })

  test.each(['creature', 'probe', 'filler'])('the %s never contacts the backend and only its owner can command it', (name) => {
    const script = read(`lsl/gate0/spriglet_g0_${name}.lsl`)
    expect(script).not.toMatch(/llHTTPRequest|llRequestURL|llHMAC|llEmail/)
    for (const [, listener] of script.matchAll(/llListen\([^,]+, "", ([^,]+),/g)) expect(listener).toBe('llGetOwner()')
  })
})

describe('contract validation catches', () => {
  const broken: [string, (files: ContractFiles) => void, string][] = [
    ['a missing bounds face', ({ manifest }) => manifest.links.spriglet_eyes!.faces.pop(), 'hidden bounds face'],
    ['a second bounds face', ({ manifest }) => manifest.links.spriglet_tail!.faces.push('f4_bounds'), 'exactly one hidden bounds face'],
    ['an accessory drawn on a crest', ({ manifest }) => (manifest.accessories.faces['rain-hood'] = 1), 'after bounds must be its accessories'],
    ['an accessory on another link', ({ manifest }) => manifest.links.spriglet_tail!.faces.push('f4_scarf'), 'after bounds must be its accessories'],
    ['a trait drawn on an accessory', ({ manifest }) => (manifest.faceVariants.CR!.faces.CR03 = 4), 'not a variant face'],
    ['a trait drawn on the bounds face', ({ manifest }) => (manifest.faceVariants.CR!.faces.CR03 = 3), 'not a variant face'],
    ['two alleles on one face', ({ manifest }) => (manifest.faceVariants.TL!.faces.TL02 = 0), 'share a face'],
    ['faces listed in the wrong order', ({ manifest }) => manifest.links.spriglet_tail!.faces.reverse(), 'in order'],
    ['a fifth link', ({ manifest }) => (manifest.links.spriglet_hat = { root: false, faces: ['f0_bounds'] }), 'links must be exactly'],
    ['a second script', ({ manifest }) => (manifest.residentScripts = 2), 'one resident script'],
    ['a gene nobody can see', ({ manifest }) => (manifest.textures.spriglet_eyes = 'eyes'), 'every gene must be visible'],
    ['mutations', ({ ruleset }) => (ruleset.mutation.enabled = true), 'mutations must stay disabled'],
    ['cross-owner pairing', ({ ruleset }) => (ruleset.pairing.sameOwnerRequired = false), 'same-owner'],
    ['a different launch batch', ({ ruleset }) => (ruleset.founders.launchBatch = 700), 'launch batch is 600'],
    ['a looser later release', ({ ruleset }) => (ruleset.founders.laterReleases.maxShareOfLaunchBatch = 0.2), 'later founder releases'],
    ['founders without approval', ({ ruleset }) => (ruleset.founders.laterReleases.producerApprovalRequired = false), 'need approval'],
    ['a breed cap out of range', ({ ruleset }) => (ruleset.numeric.lifetimeBreedCap.value = 7), 'lifetimeBreedCap'],
    ['a dominance table missing an allele', ({ dominance }) => dominance.order.BC!.pop(), 'BC: dominance'],
    ['mismatched versions', ({ dominance }) => (dominance.registryVersion = '9.9.9'), 'another registry version'],
  ]
  test.each(broken)('%s', (_, breakIt, message) => {
    const files = readContractFiles()
    breakIt(files)
    expect(contractErrors(files).join('\n')).toContain(message)
    expect(() => toContracts(files)).toThrow(message)
  })
})

test('release stays blocked until Gate 0 is measured, versions are final and assets exist', () => {
  const files = readContractFiles()
  expect(releaseBlockers(files, 'agni').join('\n')).toMatch(/Gate 0: land impact has not been measured[\s\S]*21 asset IDs are missing/)

  files.registry.registryVersion = files.dominance.registryVersion = files.ruleset.registryVersion = files.manifest.registryVersion = '1.0.0'
  files.dominance.dominanceVersion = files.ruleset.dominanceVersion = files.ruleset.rulesetVersion = files.manifest.manifestVersion = '1.0.0'
  files.manifest.gate0Evidence = { landImpact: 2, allTraitsCorrect: true, linksChangeLodTogether: true }
  for (const name of requiredAssets(files)) files.manifest.assetIds.agni[name] = '11111111-2222-4333-8444-555555555555'
  expect(releaseBlockers(files, 'agni')).toEqual([])
  expect(releaseBlockers(files, 'aditi')).toHaveLength(1) // asset IDs do not carry over between grids

  files.manifest.gate0Evidence.landImpact = 3
  expect(releaseBlockers(files, 'agni')).toEqual(['Gate 0: land impact 3 needs a Producer waiver'])
  files.manifest.gate0Evidence.landImpact = 4
  expect(releaseBlockers(files, 'agni')).toEqual(['Gate 0: land impact 4 fails'])
})

describe('signatures', () => {
  test.each((JSON.parse(read('contracts/signature-vectors.v1.json')) as { vectors: Json[] }).vectors)('match OpenSSL for region in $body', (vector) => {
    const { key, signature, ...parts } = vector as { key: string; signature: string; path: string; objectKey: string; ownerId: string; body: string }
    expect(sign(key, parts)).toBe(signature)
    expect(verify(key, parts, signature)).toBe(true)
    expect(verify(key, { ...parts, body: `${parts.body} ` }, signature)).toBe(false)
  })

  test('derive a different key per animal and per delivery, matching OpenSSL', () => {
    const id = '99999999-8888-4777-8666-555555555555'
    expect(animalKey(MASTER_KEY, id, 1)).toBe('99a127d60aa8721f081edcb5362aa726459efa7c745c5eeb81c7545b720b8d56')
    expect(animalKey(MASTER_KEY, id, 2)).not.toBe(animalKey(MASTER_KEY, id, 1))
  })
})

test('PROTOCOL.md documents every refusal with its status', () => {
  const protocol = read('docs/PROTOCOL.md')
  for (const [code, status] of Object.entries(REFUSALS)) expect(protocol).toMatch(new RegExp(`\\| \`${code}\` \\| ${status} \\|`))
})

// In a checkout of this folder alone the originals are absent, and there is nothing to compare.
const genetics = '../docs/spriglet/genetics'
describe.skipIf(!existsSync(new URL(`../${genetics}`, import.meta.url)))('vendored genetics files are unchanged copies', () => {
  test.each([
    ['contracts/genetics/alleles.v1.json', 'registry/alleles.v1.json'],
    ['contracts/genetics/dominance.v1.json', 'registry/dominance.v1.json'],
    ['contracts/genetics/ruleset.v1.json', 'rules/ruleset.v1.json'],
    ['test/fixtures/dominance.v1.json', 'fixtures/dominance.v1.json'],
    ['test/fixtures/eligibility.v1.json', 'fixtures/eligibility.v1.json'],
    ['test/fixtures/inheritance.v1.json', 'fixtures/inheritance.v1.json'],
    ['test/fixtures/transactions.v1.json', 'fixtures/transactions.v1.json'],
  ])('%s', (copy, original) => {
    expect(read(copy)).toBe(read(`${genetics}/${original}`))
  })
})
