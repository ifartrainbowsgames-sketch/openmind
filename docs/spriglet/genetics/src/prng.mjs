// A seeded generator for simulation and tests only: xoshiro128**.
// Anyone who sees its output can predict it, so production births must use the
// backend's cryptographic generator instead.

export class Prng {
  #state

  /** @param {ArrayLike<number>} words four 32-bit words, not all zero */
  constructor(words) {
    this.#state = Uint32Array.from(words)
    if (this.#state.length !== 4 || this.#state.every((word) => word === 0)) {
      throw new Error('The seed needs four words that are not all zero.')
    }
  }

  static fromText(text) {
    // FNV-1a turns the text into one word, and splitmix32 spreads it over four.
    let hash = 0x811c9dc5
    for (let index = 0; index < text.length; index++) hash = Math.imul(hash ^ text.charCodeAt(index), 0x01000193)
    const words = Array.from({ length: 4 }, () => {
      hash = (hash + 0x9e3779b9) | 0
      let word = hash ^ (hash >>> 16)
      word = Math.imul(word, 0x21f0aaad)
      word ^= word >>> 15
      word = Math.imul(word, 0x735a2d97)
      return (word ^ (word >>> 15)) >>> 0
    })
    return new Prng(words)
  }

  /** A whole number from 0 to 2^32 - 1. */
  next() {
    const s = this.#state
    const scrambled = Math.imul(s[1], 5)
    const result = Math.imul((scrambled << 7) | (scrambled >>> 25), 9) >>> 0
    const shifted = s[1] << 9
    s[2] ^= s[0]
    s[3] ^= s[1]
    s[1] ^= s[2]
    s[0] ^= s[3]
    s[2] ^= shifted
    s[3] = (s[3] << 11) | (s[3] >>> 21)
    return result
  }

  /** A number from 0 up to but not including 1. */
  fraction() {
    return this.next() / 0x100000000
  }

  /** An unbiased whole number from 0 to limit - 1. */
  below(limit) {
    if (limit === 1) return 0
    // Keep just enough high bits to cover the range, and redraw anything above it.
    const unusedBits = Math.clz32(limit - 1)
    let value = this.next() >>> unusedBits
    while (value >= limit) value = this.next() >>> unusedBits
    return value
  }

  /** The given number of independent coin flips, as bits. Uses the high bits. */
  coinFlips(count) {
    return this.next() >>> (32 - count)
  }

  shuffle(items) {
    for (let last = items.length - 1; last > 0; last--) {
      const other = this.below(last + 1)
      const held = items[last]
      items[last] = items[other]
      items[other] = held
    }
    return items
  }
}
