<!-- Generated from rules/simulation-plan.v1.json by scripts/generate.mjs. Do not edit by hand. -->

# Spriglet population simulation report

Ruleset `1.0.0`, registry `1.0.0`, dominance `1.0.0`, plan `1.1.0`. Mutations: off.

## Result

**The approved breed cap of 3 passes the release ceiling.** In the median medium-usage run, the population reaches 3.8x the founders by generation 10. The ceiling is 10x.

**Worst case:** if owners use every breed, a cap of 3 reaches 171x.

The values below were approved in decision D-009: a breed cap of 3, 7-day maturity, 7-day cooldown and 600 founders.

- Caps that pass: 2 and 3.
- Caps that fail: 4, 5 and 6.
- Maturity and cooldown days don't affect this result. They change how fast the population grows, not how large each generation is.

| Breed cap | Median | 5th-95th percentile | Runs over 10x | Result | Worst case | Passes only if usage stays at or below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 2.0x | 1.9x-2.0x | 0 of 101 | Pass | 11.0x | 98% |
| **3 (approved)** | 3.8x | 3.6x-4.0x | 0 of 101 | Pass | 171x | 65% |
| 4 | 11.0x | 10.3x-11.6x | 99 of 101 | **Fail** | 2,047x | 49% |
| 5 | 42.7x | 40.6x-45.0x | 101 of 101 | **Fail** | 15,894x | 39% |
| 6 | 171x | 164x-179x | 101 of 101 | **Fail** | 88,573x | 32% |

- **Usage** is the share of all lifetime breeds that owners actually use. The medium scenario assumes 50%. That is an assumption set before the first run, not a measurement.
- **Population** counts all living founders plus every offspring born, as D-009 defines it. Nothing removes an animal in the MVP.
- **Worst case** means every breed is used. It is calculated exactly, for launch founders only. Caps that stay within 10x even then: none.

## Why steady breeding still fails the ceiling

If births neither rise nor fall, each generation adds as many animals as there were founders. After 10 generations that is 11.0x, already over 10x. So any cap that passes also means fewer births every generation, unless new founders are added. D-009 allows limited later releases, covered below.

At 50% usage:

| Breed cap | Change in births each generation | Births in generation 10 per 1,000 founders | Population over time |
| --- | ---: | ---: | ---: |
| 2 | -50% | 1 | settles near 2.0x |
| 3 | -25% | 56 | settles near 4.0x |
| 4 | none | 1,000 | never stops growing |
| 5 | +25% | 9,313 | never stops growing |
| 6 | +50% | 57,665 | never stops growing |

## Every usage level

Population by generation 10, as a multiple of the founders:

| Breed cap | low (25%) | medium (50%) | high (75%) | worst (100%) |
| --- | ---: | ---: | ---: | ---: |
| 2 | 1.3x | 2.0x | 3.8x | 11.0x |
| 3 | 1.6x | 3.8x | 21.3x | 171x |
| 4 | 2.0x | 11.0x | 171x | 2,047x* |
| 5 | 2.6x | 42.7x | 1,150x* | 15,894x* |
| 6 | 3.8x | 171x | 5,985x* | 88,573x* |

Population by generation 20:

| Breed cap | low (25%) | medium (50%) | high (75%) | worst (100%) |
| --- | ---: | ---: | ---: | ---: |
| 2 | 1.3x | 2.0x | 4.0x | 21.0x |
| 3 | 1.6x | 3.9x | 87.0x | 9,974x* |
| 4 | 2.0x | 20.9x | 9,974x* | 2.1 million x* |
| 5 | 2.6x | 431x | 618,042x* | 151.6 million x* |
| 6 | 3.9x | 9,974x* | 19.9 million x* | 5.2 billion x* |

\* Calculated with the exact formula, because simulating every animal would be impractical. Other values are the median of 101 simulated runs with 600 founders each.

## Later founder releases

D-009 allows up to 60 more founders in any 90 days, starting after 90 days of live data. This table assumes the largest release every time, at the approved numbers. It still compares against the 600 launch founders.

| Usage | Day 140 (about generation 10) | Day 365 | Day 730 | Passes 10x |
| --- | ---: | ---: | ---: | ---: |
| low (25%) | 1.8x | 2.2x | 2.8x | not in 10 years |
| medium (50%) | 4.1x | 5.3x | 6.9x | day 1440 |
| high (75%) | 23.4x | 212x | 4,932x | day 77 |
| worst (100%) | 233x | 195,352x | 10.8 billion x | day 42 |

- By day 140, about when generation 10 is born, only 1 later release can have happened.
- At 50% usage, later releases don't break the ceiling at generation 10, but they do keep adding animals after it.

## Maturity and cooldown

These figures assume every pair breeds the moment it can, so real growth should be slower. All 144 maturity and cooldown combinations from 3 to 14 days, for every cap and usage level, are in [calendar-grid.csv](calendar-grid.csv).

At 50% usage:

| Breed cap | Maturity / cooldown | Day 90 | Day 180 | Day 365 | Passes 10x |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 | 3 / 3 days | 2.0x | 2.0x | 2.0x | not in 10 years |
| 2 | 7 / 7 days | 2.0x | 2.0x | 2.0x | not in 10 years |
| 2 | 14 / 14 days | 2.0x | 2.0x | 2.0x | not in 10 years |
| 3 | 3 / 3 days | 4.0x | 4.0x | 4.0x | not in 10 years |
| 3 | 7 / 7 days | 3.5x | 3.9x | 4.0x | not in 10 years |
| 3 | 14 / 14 days | 2.8x | 3.5x | 3.9x | not in 10 years |
| 4 | 3 / 3 days | 13.2x | 25.2x | 49.6x | day 66 |
| 4 | 7 / 7 days | 6.0x | 11.2x | 22.0x | day 154 |
| 4 | 14 / 14 days | 3.6x | 6.0x | 11.6x | day 308 |
| 5 | 3 / 3 days | 46.9x | 499x | 52,850x | day 42 |
| 5 | 7 / 7 days | 8.9x | 30.8x | 269x | day 98 |
| 5 | 14 / 14 days | 4.1x | 8.9x | 33.5x | day 196 |
| 6 | 3 / 3 days | 120x | 4,724x | 8.1 million x | day 36 |
| 6 | 7 / 7 days | 11.5x | 64.0x | 1,778x | day 84 |
| 6 | 14 / 14 days | 4.5x | 11.5x | 72.6x | day 168 |

Worst case, with every breed used:

| Breed cap | Maturity / cooldown | Day 90 | Day 180 | Day 365 | Passes 10x |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 | 3 / 3 days | 21.6x | 41.6x | 82.2x | day 39 |
| 2 | 7 / 7 days | 9.6x | 18.2x | 36.2x | day 91 |
| 2 | 14 / 14 days | 5.6x | 9.6x | 18.9x | day 182 |
| 3 | 3 / 3 days | 1,907x | 1.0 million x | 382.4 billion x | day 18 |
| 3 | 7 / 7 days | 41.5x | 666x | 194,000x | day 42 |
| 3 | 14 / 14 days | 10.3x | 41.5x | 822x | day 84 |
| 4 | 3 / 3 days | 19,429x | 154.6 million x | over 1,000 trillion x | day 18 |
| 4 | 7 / 7 days | 87.7x | 4,348x | 14.1 million x | day 42 |
| 4 | 14 / 14 days | 13.7x | 87.7x | 5,866x | day 84 |
| 5 | 3 / 3 days | 62,474x | 1.9 billion x | over 1,000 trillion x | day 15 |
| 5 | 7 / 7 days | 127x | 11,193x | 120.6 million x | day 35 |
| 5 | 14 / 14 days | 15.6x | 127x | 15,787x | day 70 |
| 6 | 3 / 3 days | 117,266x | 7.3 billion x | over 1,000 trillion x | day 15 |
| 6 | 7 / 7 days | 155x | 18,607x | 386.3 million x | day 35 |
| 6 | 14 / 14 days | 16.6x | 155x | 26,889x | day 70 |

With the approved cap of 3, the worst case passes 10x on:

| Maturity | 3-day cooldown | 7-day cooldown | 10-day cooldown | 14-day cooldown |
| --- | ---: | ---: | ---: | ---: |
| 3 days | day 18 | day 31 | day 39 | day 51 |
| 7 days | day 31 | day 42 | day 54 | day 63 |
| 10 days | day 39 | day 54 | day 60 | day 76 |
| 14 days | day 51 | day 63 | day 76 | day 84 |

At the approved 7-day maturity and 7-day cooldown, that is day 42.

## Genetic variety

Medians for the animals born in generation 10, at 50% usage with 600 founders:

| Breed cap | Breeding style | Births in generation 10 | Alleles missing (of 21) | Different looks (of 1,728) | Most recessive look, 4-allele genes | Most recessive look, 3-allele genes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | random | 0 | all | none | none | none |
| 2 | favors recessive looks | 0 | all | none | none | none |
| 3 | random | 31 | 0 | 30 | 6.4% | 11.4% |
| 3 | favors recessive looks | 33 | 6 | 22 | 46.5% | 79.5% |
| 4 | random | 595 | 0 | 348 | 6.2% | 11.2% |
| 4 | favors recessive looks | 599 | 1 | 117 | 45.1% | 79.4% |
| 5 | random | 5,599 | 0 | 1,009 | 6.2% | 11.2% |
| 5 | favors recessive looks | 5,554 | 0 | 256 | 46.0% | 78.5% |
| 6 | random | 34,615 | 0 | 1,485 | 6.2% | 11.1% |
| 6 | favors recessive looks | 34,515 | 0 | 406 | 46.8% | 78.2% |

- With random pairing, the most recessive look stays near 6.3% for four-allele genes and 11.1% for three-allele genes.
- When owners breed their most recessive-looking animals more often, those looks become common. This supports launching without rarity labels (D-005).

By generation 20 with random pairing:

| Breed cap | Births in generation 20 | Alleles missing (of 21) |
| --- | ---: | ---: |
| 2 | 0 | 21 |
| 3 | 0 | 21 |
| 4 | 599 | 0 |
| 5 | 52,111 | 0 |

A low cap eventually runs out of breeding animals, and their alleles go with them. Without mutations, only the later founder releases allowed by D-009 can bring a lost allele back.

## Founder batch size

Runs in which at least one of the 21 alleles was missing from generation 10, at 50% usage:

| Founders | Cap 2 | Cap 3 | Cap 4 | Cap 5 | Cap 6 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 120 | 101 of 101 | 90 of 101 | 0 of 101 | 0 of 101 | 0 of 101 |
| 300 | 101 of 101 | 16 of 101 | 0 of 101 | 0 of 101 | 0 of 101 |
| 600 | 101 of 101 | 0 of 101 | 0 of 101 | 0 of 101 | 0 of 101 |
| 1,200 | 101 of 101 | 0 of 101 | 0 of 101 | 0 of 101 | 0 of 101 |

The approved batch is 600.

## Limits of this model

- **Usage is unknown.** It matters more than any other input, and only beta data can settle it.
- **Same-owner pairing isn't modeled directly.** It makes some breeds unusable, which acts like lower usage. It would also raise inbreeding inside each owner's group, which this report doesn't measure.
- **Animals pair within their own generation.** Pairing across generations would give the same number of animals or fewer by generation 10.
- **Later releases are averages only.** They are in the calendar figures but not in the genetic results.
- **Owners quitting, trading, prices and land limits aren't modeled.** These are scenarios, not forecasts.
