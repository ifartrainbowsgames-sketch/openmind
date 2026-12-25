# Spriglet MVP Product Requirements

## Product promise

Spriglet is a small, charming Second Life companion whose visible traits are inherited through transparent breeding rules. It should feel alive without imposing the land-impact cost of Animesh, and it must never create uncertainty about identity, ownership, or whether a breeding transaction succeeded.

## MVP user experience

A player can:

1. Rez a Spriglet and see its stable name, generation, parents, visible traits, and inherited alleles.
2. Watch it idle, blink, look, hop, eat, sleep, celebrate, and nuzzle another eligible Spriglet.
3. Pair two mature Spriglets they own.
4. See eligibility, remaining breed uses, and cooldown before confirming.
5. Receive exactly one recorded offspring from a successful transaction.
6. Take, re-rez, reset, or recover a Spriglet without changing its identity or genes.
7. Add or remove one of three cosmetic accessories without affecting inheritance.

## Product rules

- Each Spriglet has an immutable backend-issued identity.
- The backend is authoritative for owner, genotype, phenotype mapping, pedigree, maturity, cooldown, breed uses, and birth history.
- The in-world object may cache presentation state but cannot create an authoritative birth or reroll genes.
- Genetic rules are public and versioned.
- Launch mutations are disabled.
- Pairing requires two distinct, mature, eligible Spriglets owned by the same Second Life account.
- Related pairings are allowed; pedigree remains visible.
- One valid request produces one child. Retrying the same request returns the same result.
- Food and care are expressive interactions only in the MVP.

## Launch content

### Genetic families

- Four base colors.
- Four body patterns.
- Three eye shapes.
- Four eye colors.
- Three back crests.
- Three leaf-tail shapes.

This produces 1,728 visible phenotype combinations before accessories.

### Accessories

- Mushroom cap.
- Rain hood.
- Flower crown.

Accessories are removable cosmetics and never enter the genotype.

### Motion

- Idle breathing/rock.
- Blink.
- Look.
- Hop.
- Eat.
- Sleep.
- Happy.
- Breeding nuzzle.

The MVP uses four linked unrigged mesh parts and one resident LSL script. Animesh is rejected unless the beta-grid control test produces materially different measured cost.

## Performance requirements

- Target land impact: 2.
- Land impact 3 requires an explicit producer waiver based on visible quality gain.
- Land impact 4 or more fails the MVP architecture.
- Only one resident script may ship in the base animal.
- Intentional High, Medium, Low, Lowest, and physics meshes are required.
- Twenty nearby Spriglets must remain usable under the Gate 0 load test.
- Trait parts must transition LOD together and never disappear before the body at normal settings.

## Integrity requirements

Release is blocked by any of the following:

- Duplicate birth.
- Lost or changed identity after reset or re-rez.
- Unauthorized breeding or ownership mutation.
- A child allele not contributed by a parent.
- Mismatch between stored phenotype and displayed asset.
- Two duplicate object instances both able to transact.
- A mutation appearing in the launch build.
- A committed breeding operation consuming uses without allowing recovery of the same child.

## Economy requirements

- Founder supply is finite and exactly counted.
- Traits and inherited alleles are visible before a sale.
- No launch rarity labels; publish counts instead.
- Version-1 values are frozen at three lifetime breeds, seven-day maturity, and seven-day cooldown.
- The median modeled population must remain at or below ten times founder population by generation ten.
- Worst-case growth is always reported, even when it exceeds the target.

## Deferred features

- Eggs and babies as separate objects.
- Sex or gender restrictions.
- Cross-owner breeding.
- Genetic size.
- Sickness, death, or consumable food economy.
- Mutations.
- Additional species.
- Marketplace, auction, or rarity-ranking UI.

## Definition of done

The workspace deliverable is complete when source assets, reproducible generation scripts, LSL, backend, schemas, fixtures, simulator, automated tests, QA matrix, deployment instructions, and operator runbooks are present and reviewed.

The released product is complete only after the Product Owner performs the documented Second Life beta-grid and main-grid operations, records measured results, and approves the in-world charm test. Local tooling cannot substitute for those account-bound actions.
