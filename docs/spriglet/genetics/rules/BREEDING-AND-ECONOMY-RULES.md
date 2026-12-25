# Spriglet breeding and economy rules

- **Status:** version 1.0.0, frozen by decision D-009.
- **Authority:** the [decision log](../../decision-log.md). If this file disagrees with it, the log wins.
- **Machine-readable version:** [ruleset.v1.json](ruleset.v1.json)

## Inheritance

1. Every Spriglet has two alleles for each of six genes. See the [dominance table](../registry/DOMINANCE-TABLE.md).
2. Each parent passes on one of its two alleles per gene, with equal chance. Genes are inherited independently.
3. The animal shows the more dominant of its two alleles. The order they are stored in doesn't matter.
4. A child stores parent A's allele first and parent B's second, so any birth can be checked against its parents.
5. There are no mutations. The code has no mutation path, and a ruleset that turns mutations on is refused.
6. The backend makes all 12 draws with a cryptographic random generator. The seeded generator in this package is predictable and is only for simulation and tests.
7. Accessories are never part of the genotype.

## Who can breed

A pair is eligible when none of these apply. Reasons are always reported in this order.

| Code | Reason |
| --- | --- |
| `RULESET_MISMATCH` | The request was made under a different ruleset version |
| `SELF_PAIR` | Both parents are the same animal |
| `FROZEN` | Either parent is frozen as a suspected duplicate |
| `NOT_OWNER` | The requester doesn't own both parents |
| `IMMATURE` | Either parent hasn't finished its maturity wait |
| `ON_COOLDOWN` | Either parent is still on cooldown |
| `NO_BREEDS_LEFT` | Either parent has reached the lifetime breed cap |

Related pairs are allowed. There are no sexes.

Three more codes refuse the request itself: `BACKEND_UNAVAILABLE`, `UNKNOWN_ANIMAL` and `REQUEST_ID_REUSED`. Bad genetic data raises `UNKNOWN_ALLELE`, `MALFORMED_GENOTYPE` or `ALLELE_NOT_IN_PARENT`.

## What a breeding does

1. An eligible pair always succeeds and produces exactly one offspring. There is no egg.
2. The birth, the cooldowns and the breeds used are saved together or not at all.
3. A failure before the save costs nothing.
4. After the save, repeating the same request returns the same child. It never draws again.
5. Each parent uses one breed and starts a full cooldown.
6. The offspring can breed once its maturity wait ends.

## Frozen numbers

| Setting | Value | Compared in simulation | Why |
| --- | ---: | ---: | --- |
| Lifetime breed cap | 3 | 2-6 | The highest cap that stays within the 10x ceiling |
| Maturity wait | 7 days | 3-14 days | Sets the pace only |
| Breeding cooldown | 7 days per parent | 3-14 days | Sets the pace only |

- **The ceiling:** all living founders plus every offspring born must stay within 10x the launch founders by generation 10, in the median scenario.
- **The result:** 3.8x in the median scenario. The worst case, with every breed used, is 171x.
- **The main risk:** a cap of 3 only stays within the ceiling if owners use 65% of all breeds or less. The simulation assumes 50%, and only live data can confirm it.

Details are in the [simulation report](../reports/SIMULATION-REPORT.md).

## Founders

The launch batch is 600 adults with visible traits. Each gene has 1,200 allele copies, which divide exactly:

| Genes | Copies of each allele |
| --- | ---: |
| Base color, pattern, eye color (four alleles each) | 300 |
| Eye shape, crest, tail (three alleles each) | 400 |

Later releases must meet all of these conditions:

1. At least 90 days of live data exist.
2. The Producer approves the release.
3. Its exact allele counts are published.
4. No more than 60 later founders are released in any rolling 90 days. That is 10% of the launch batch.

## Economy

- There are no rarity labels. Publish actual founder and allele counts instead.
- Food and care are cosmetic. They never affect breeding.

## Operational details

D-009 approved these nine rules. The fixtures depend on them.

| Detail | Rule |
| --- | --- |
| Exact limits | A wait is over at its exact end second |
| Refused requests | Not remembered, so the same request ID can be retried later |
| Reused request ID | Refused if the pair or requester is different |
| Offspring's owner | Whoever owned both parents when the birth was saved |
| Transfers | Breeds used and cooldown stay with the animal |
| Changed waiting times | End times are saved at the birth, so a later rule change doesn't move them |
| Changed breed cap | Applies to every animal at once, because only breeds used are stored |
| Suspected duplicates | The animal's one backend record is frozen, which stops both copies until it is released |
| Founders | Released as adults, with the same breed cap as everyone else |

## Changing a frozen value

After release, any change needs a new version, a migration analysis, regenerated fixtures, a new simulation and the Producer's approval.
