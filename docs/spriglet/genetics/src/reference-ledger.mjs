// An in-memory model of the breeding rules that makes the transaction fixtures
// runnable. It is a test oracle, not the production backend: it has no storage,
// no authentication and no real concurrency.
import { breedingBlockers, DAY_SECONDS } from './eligibility.mjs'

export class ReferenceLedger {
  #animals = new Map()
  #commits = new Map()
  #births = []
  #available = true

  /** @param {{ genetics: any, settings: any, drawPicks: () => { parentA: number[], parentB: number[] } }} options */
  constructor({ genetics, settings, drawPicks }) {
    this.genetics = genetics
    this.settings = settings
    this.drawPicks = drawPicks
  }

  addFounder({ id, ownerId, genotype }) {
    if (this.#animals.has(id)) throw new Error(`${id} already exists.`)
    this.genetics.encode(genotype)
    this.#animals.set(id, newAnimal({ id, ownerId, genotype, maturesAt: 0 }))
  }

  breed({ requestId, parentA, parentB, ownerId, rulesetVersion }, now) {
    if (!this.#available) return rejected('BACKEND_UNAVAILABLE')

    // Only commits are remembered, so a refused request can be retried later.
    const earlier = this.#commits.get(requestId)
    if (earlier) {
      const same = earlier.parentA === parentA && earlier.parentB === parentB && earlier.ownerId === ownerId
      return same ? { status: 'born', childId: earlier.childId, replayed: true } : rejected('REQUEST_ID_REUSED')
    }

    const a = this.#animals.get(parentA)
    const b = this.#animals.get(parentB)
    if (!a || !b) return rejected('UNKNOWN_ANIMAL')
    const blockers = breedingBlockers(a, b, { ownerId, rulesetVersion }, this.settings, now)
    if (blockers.length > 0) return rejected(...blockers)

    // Everything that can fail happens before the first write.
    const genotype = this.genetics.inherit(a.genotype, b.genotype, this.drawPicks())
    this.genetics.auditBirth(a.genotype, b.genotype, genotype)

    const childId = `child-${this.#births.length + 1}`
    for (const parent of [a, b]) {
      parent.breedsUsed += 1
      parent.cooldownUntil = now + this.settings.cooldownDays * DAY_SECONDS
    }
    const maturesAt = now + this.settings.maturityDays * DAY_SECONDS
    this.#animals.set(childId, newAnimal({ id: childId, ownerId, genotype, maturesAt }))
    this.#births.push({ childId, parentA, parentB })
    this.#commits.set(requestId, { parentA, parentB, ownerId, childId })
    return { status: 'born', childId, replayed: false }
  }

  transfer(animalId, ownerId) {
    this.#require(animalId).ownerId = ownerId
  }

  setFrozen(animalId, frozen) {
    this.#require(animalId).frozen = frozen
  }

  setAvailable(available) {
    this.#available = available
  }

  /** Lets an object that lost its request ID find a birth it was never told about. */
  birthsOf(parentId) {
    return this.#births.filter((birth) => birth.parentA === parentId || birth.parentB === parentId).map((birth) => birth.childId)
  }

  inspect(animalId) {
    return structuredClone(this.#require(animalId))
  }

  get birthCount() {
    return this.#births.length
  }

  #require(animalId) {
    const animal = this.#animals.get(animalId)
    if (!animal) throw new Error(`${animalId} does not exist.`)
    return animal
  }
}

function newAnimal({ id, ownerId, genotype, maturesAt }) {
  return { id, ownerId, genotype: structuredClone(genotype), maturesAt, cooldownUntil: 0, breedsUsed: 0, frozen: false }
}

function rejected(...codes) {
  return { status: 'rejected', codes }
}
