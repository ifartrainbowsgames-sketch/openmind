// Inheritance and appearance. There is no mutation path in this file.
//
// Inside the engine an allele is its dominance rank within its gene, with 0 the
// most dominant. The allele an animal shows is then the smaller of its two ranks.
// A genotype is two ranks per gene, in gene order: [BC, BC, PT, PT, ...].

export class GenotypeError extends Error {
  constructor(code, message) {
    super(message)
    this.name = 'GenotypeError'
    this.code = code
  }
}

/**
 * Copies one inherited allele per gene from each parent. The simulator and the
 * fixtures both go through this function, so the fixtures test what the simulator runs.
 *
 * `picks` holds one bit per draw: bit g is parent A's draw for gene g, and
 * bit g + geneCount is parent B's.
 */
export function inheritInto(source, offsetA, offsetB, geneCount, picks, target, offset) {
  for (let gene = 0; gene < geneCount; gene++) {
    target[offset + 2 * gene] = source[offsetA + 2 * gene + ((picks >>> gene) & 1)]
    target[offset + 2 * gene + 1] = source[offsetB + 2 * gene + ((picks >>> (gene + geneCount)) & 1)]
  }
}

export function createGenetics(registry, dominance) {
  if (dominance.registryVersion !== registry.registryVersion) {
    throw new Error('The dominance table names a different allele registry version.')
  }
  if (dominance.model !== 'complete') throw new Error('Only complete dominance is approved (D-003).')

  const seen = new Set()
  const genes = registry.loci.map((locus) => {
    const registered = locus.alleles.map((allele) => allele.id)
    for (const id of registered) {
      if (seen.has(id)) throw new Error(`Allele ${id} is registered twice.`)
      seen.add(id)
    }
    const order = dominance.order[locus.id] ?? []
    if (order.length !== registered.length || [...order].sort().join() !== [...registered].sort().join()) {
      throw new Error(`The dominance order for ${locus.id} must list each registered allele once.`)
    }
    return { id: locus.id, name: locus.name, order, rank: new Map(order.map((id, rank) => [id, rank])) }
  })
  if (Object.keys(dominance.order).length !== genes.length) {
    throw new Error('The dominance table has a gene that is not registered.')
  }
  const geneCount = genes.length

  function encode(genotype) {
    const extra = Object.keys(genotype).find((id) => !genes.some((gene) => gene.id === id))
    if (extra) throw new GenotypeError('MALFORMED_GENOTYPE', `${extra} is not a gene.`)
    const ranks = new Uint8Array(geneCount * 2)
    genes.forEach((gene, index) => {
      const pair = genotype[gene.id]
      if (!Array.isArray(pair) || pair.length !== 2) {
        throw new GenotypeError('MALFORMED_GENOTYPE', `${gene.id} needs exactly two alleles.`)
      }
      pair.forEach((id, side) => {
        const rank = gene.rank.get(id)
        if (rank === undefined) throw new GenotypeError('UNKNOWN_ALLELE', `${id} is not a ${gene.id} allele.`)
        ranks[2 * index + side] = rank
      })
    })
    return ranks
  }

  function decode(ranks) {
    return Object.fromEntries(
      genes.map((gene, index) => [gene.id, [gene.order[ranks[2 * index]], gene.order[ranks[2 * index + 1]]]]),
    )
  }

  function look(genotype) {
    const ranks = encode(genotype)
    return Object.fromEntries(
      genes.map((gene, index) => [gene.id, gene.order[Math.min(ranks[2 * index], ranks[2 * index + 1])]]),
    )
  }

  /** @param {{ parentA: number[], parentB: number[] }} picks 0 or 1 per gene, in gene order */
  function inherit(parentA, parentB, picks) {
    const parents = new Uint8Array(geneCount * 4)
    parents.set(encode(parentA), 0)
    parents.set(encode(parentB), geneCount * 2)
    const child = new Uint8Array(geneCount * 2)
    inheritInto(parents, 0, geneCount * 2, geneCount, packPicks(picks), child, 0)
    return decode(child)
  }

  function packPicks({ parentA, parentB }) {
    const all = [...parentA, ...parentB]
    if (parentA.length !== geneCount || parentB.length !== geneCount || all.some((pick) => pick !== 0 && pick !== 1)) {
      throw new Error(`Picks must be ${geneCount} zeros or ones for each parent.`)
    }
    return all.reduce((bits, pick, index) => bits | (pick << index), 0)
  }

  /** Throws unless each parent could have passed on the allele stored on its side. */
  function auditBirth(parentA, parentB, child) {
    const [a, b, c] = [parentA, parentB, child].map(encode)
    genes.forEach((gene, index) => {
      for (const [side, parent] of [a, b].entries()) {
        const allele = c[2 * index + side]
        if (allele !== parent[2 * index] && allele !== parent[2 * index + 1]) {
          throw new GenotypeError(
            'ALLELE_NOT_IN_PARENT',
            `${gene.order[allele]} is not in parent ${side === 0 ? 'A' : 'B'}.`,
          )
        }
      }
    })
  }

  return { genes, geneCount, encode, decode, look, inherit, auditBirth }
}
