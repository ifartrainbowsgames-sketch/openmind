# Spriglet Boss Decision Log

Authority: ChatGPT Producer, Design, and Review Lead

## D-001 — Team structure

All specialist research, production, implementation, and testing is assigned to Claude Code using Claude Opus 5.6 with extra-high reasoning. ChatGPT remains the sole product boss, design owner, integrator, and final reviewer.

## D-002 — MVP scope

The MVP contains one adult Spriglet species, six gene families, eight animations, and three removable cosmetic accessories. It does not contain eggs, babies, sexes, sickness, death, genetic size, or launch mutations.

## D-003 — Genetics

- Inheritance is diploid and independent by locus.
- Each parent contributes one allele per locus with equal probability.
- Phenotypes use complete dominance.
- Dominance order:
  - Base color: moss, butter, coral, pond-blue.
  - Pattern: spots, clear, freckles, bands.
  - Eye shape: round, oval, teardrop.
  - Eye color: cocoa, amber, jade, midnight.
  - Crest: petal, scallop, twin-leaf.
  - Tail: leaf, heart-leaf, sprout.
- Crest and tail colors are fixed by shape.
- Genotypes are publicly inspectable.
- The backend performs all inheritance draws.
- Mutations are disabled at launch.

## D-004 — Pairing and lifecycle

- Spriglets have no sex; any two eligible adults may pair.
- Self-pairing is blocked; related pairs are allowed and pedigree is recorded.
- MVP breeding is limited to Spriglets owned by the same owner.
- Offspring have no egg object and become usable adults after a seven-day maturity period.
- Backend time continues while an animal is in inventory or offline.
- Food and care are cosmetic in the MVP.

## D-005 — Breeding economy

- Provisional lifetime breed cap: four uses per Spriglet. Simulation must compare caps two through six before Gate 2 locks the value.
- Provisional maturity and breeding cooldown: seven days. Simulation must compare three through fourteen days.
- An eligible pairing succeeds. A failure before commit consumes nothing; recovery after commit returns the same child and never rerolls it.
- Founder supply is a finite, explicitly counted batch with traits visible before purchase.
- Launch uses no qualitative rarity labels; actual founder and allele counts are published.
- Release target: the median modeled scenario must remain at or below ten times the founder population by generation ten. Worst-case growth must always be reported explicitly.

## D-006 — Gate sequencing

Gate 1 freezes rules and allowed numeric ranges. Gate 2 freezes final cooldown and breed-cap values after simulation. Technical architecture must be proven before final topology, rigging, or LSL movement implementation.

## D-007 — Integrity and release authority

Duplicate births, lost identity, unauthorized breeding, incorrect inheritance, phenotype mismatch, or any launch mutation are automatic release blockers. Claude agents may recommend and implement, but cannot approve their own deliverables for release.

## D-008 — MVP animation architecture

The MVP uses four linked, unrigged mesh parts and one resident LSL script:

1. Root body containing body, belly, forelegs, and feet.
2. One eye link containing all eye-shape variants as separately visible faces.
3. One crest link containing all crest variants as separately visible faces.
4. One tail link containing all tail variants as separately visible faces.

Animesh is rejected for the MVP because its expected base land-impact cost conflicts with the product density target. Gate 0 remains open until a throwaway beta-grid spike measures land impact, LOD behavior, script performance, recovery, trait display, and charm. The user is Product Owner and the default human In-World Operator unless they delegate that account-bound work. The spike is explicitly authorized before final production implementation.

## D-009 — Gate 2 genetics and economy values

Simulation defines the population ceiling as all living founders plus every offspring born; it is not limited to births in the final generation.

- Lifetime breed cap: three uses per Spriglet.
- Maturity period: seven days.
- Breeding cooldown: seven days per parent.
- Launch founder batch: 600 adults with allele copies distributed as evenly as mathematically possible across every locus.
- Later founder releases are permitted only after 90 days of live data, require Producer approval, publish their exact allele counts, and may not exceed 10% of the original founder batch in any rolling 90-day period.
- The nine operational details documented in `genetics/rules/BREEDING-AND-ECONOMY-RULES.md` are approved: exact-second eligibility, retryable refused requests, strict request-ID reuse, ownership at commit, transfer of cooldown/breed state with the animal, frozen birth timestamps, global cap changes based on uses consumed, backend-record freezing for duplicates, and adult founders under ordinary limits.

These values freeze the version-1 ruleset and allele IDs. Changing them after release requires a new version, migration analysis, regenerated fixtures, simulation, and Producer approval.

## D-010 — Delivery, ownership, and in-world defaults

- Newborn shells are delivered from a creator-owned dispenser. User-owned nests do not contain copyable authoritative shells.
- Groups cannot own Spriglets in the MVP; ownership resolves to one Second Life account.
- Both parents must be in the same region, and the partner must have checked in within two minutes.
- Active pets check in every 30 minutes.
- Parent-issued delivery tokens last one hour; operator recovery tokens last seven days.
- Pet display names use `Spriglet #<number>` by default and may gain a separately stored user-facing nickname later.
- Threat-model and operations documents remain local and uncommitted until the Product Owner deliberately chooses a repository and visibility. No deployment secrets may enter version control.

## D-011 — Gate 0 art revision

- The existing model is approved as the technical base, not as the final visual sign-off.
- Revise the body slightly wider and less upright, target whole-eye diameter near 30% of body height, and make the forelegs shorter and more compact while preserving the four-link contract.
- Gate 0 must include three low-detail accessory placeholder faces in the crest link so measured cost reflects the intended product.
- Shared bounds are frozen provisionally at 0.40 m depth, 0.46 m width, and 0.45 m height to contain the mushroom cap and rain hood. Gate 0 upload measurements may force one bounded revision.
- Gate 0 may use the production-candidate geometry. Passing assets may be refined and reused; they are not required to be discarded solely because they participated in the spike.

## D-012 — Chibi anime style

Decided by the Product Owner on 2026-12-24. Everything uses a chibi anime look: big head, big eyes, small feet, soft outline. This replaces the eye size target in D-011. Final model sign-off is still open.

## D-013 — Trust and talking

Decided by the Product Owner on 2026-12-24.

- Trust is gained only through gifts: food or something funny to wear.
- He talks in a speech bubble only after a gift. The lines are funny and can be answered.
- The bubble can come from his mushroom house.

This replaces "food and care are cosmetic" in D-004. Levels, limits and lines are proposals in `family-trust-plan.md`.

## D-014 — Boys and girls

Requested by the Product Owner on 2026-12-24. There are male and female Spriglets. This replaces "no sex; any two eligible adults may pair" in D-004 and "no sexes" in D-002. A 50/50 split set by the backend is proposed. It needs a new ruleset version and a new simulation run under D-009 before release.

## D-015 — Eggs, babies and the family home

Requested by the Product Owner on 2026-12-24. The female lays an egg, a baby hatches, and the family has a home. This replaces "no eggs, babies" in D-002 and "no egg object" in D-004. The seven-day maturity, seven-day cooldown and three lifetime breeds from D-009 do not change.

## D-016 — Five eye moods

Decided by the Product Owner on 2026-12-24. All five eye designs are kept as reactions, for example when he eats or receives something. Which design belongs to which moment is a proposal in `family-trust-plan.md`.

## D-017 — He stays inside until he trusts you

Decided by the Product Owner on 2026-12-24.

- The home is a more realistic mushroom that he fits inside. It has a small open door. This replaces the first house.
- Before he trusts you he does not come out. He looks at you with tight eyelids, like "who is that?".
- No special eyelashes for the girl.

## D-018 — No bubbles on his head

Decided by the Product Owner on 2026-12-24. The crest is removed from the look, so the head is smooth and free for wearables. The Product Owner left the replacement traits open. Feet in place of the crest and cheeks as a seventh gene are proposed in `family-trust-plan.md`.

This changes the six gene families in D-002 and D-003 and the frozen allele registry in D-009. Before release it needs new registry, dominance and ruleset versions, regenerated fixtures and a new simulation run. The registry files are not changed yet.

## D-019 — Feet yes, cheeks no, new wearables

Decided by the Product Owner on 2026-12-24.

- Feet are a trait: round toes, webbed, sticky toes. They take the place of the crest gene.
- Cheeks are not a trait. The proposal in D-018 is dropped.
- The first nine wearables are rejected. New ones take their themes from popular frog drawings on Pinterest, with our own designs. The new set is a proposal in `family-trust-plan.md`.

## D-020 — Wearables and costumes approved

Approved by the Product Owner on 2026-12-24 ("they are great, lets go"): the looks in `19_wearables.png` and `20_costumes.png`. The first stiff costumes were rejected; costumes are soft one-piece suits with a hood around the face. The approval covers the look. Triangle counts, land impact and prices are still open.

## D-021 — Animesh and Cloudflare

Decided by the Product Owner on 2026-12-24.

- The frog becomes animesh. This replaces the unrigged four-link build. The cost of about 21 land impact is an estimate and is not accepted yet.
- The web server runs on Cloudflare.
- Traits are bred at random by the server.

How this is built is a proposal in `build-plan.md`, which waits for approval.

## D-022 — Normal mesh, tadpoles, pond and more traits

Decided by the Product Owner on 2026-12-24.

- Animesh is rejected because about 21 land impact is too much. The frog is a normal mesh moved by scripts. This replaces the animesh part of D-021.
- A jelly bubble and tadpole replace the egg in D-015. The baby lives on a lily leaf, without a bowl. His tail glitters, has his body color and grows out of him without a seam. Look: `22_baby.png`.
- Residents can catch a frog at a pond, twice a week. Look proposal: `26_pond.png`.
- More traits were requested. Ten genes are proposed in `pre-alpha-spec.md`, with the looks in `23_traits_skin.png` and `24_traits_eyes_tail.png`. They wait for approval.
- The pre-alpha may be built. Contract: `pre-alpha-spec.md`.

Open: the simulation in `genetics/pre-alpha-economy.md` shows that ponds can flood the market. It recommends at most two wild frogs per resident.

## D-023 — Bubble, then the finished baby

Decided by the Product Owner on 2026-12-24. Only pictures 1 and 4 of the first tadpole sheet stay: the jelly bubble and the baby frog. There are no tadpole or first-feet stages in between, because owners receive the baby when he is finished. This replaces the stages in D-022. Two days in the bubble is a guess.

## D-024 — No pond

Decided by the Product Owner on 2026-12-24 ("no pond needed"). Frogs are not caught at a pond. New frogs come only from parents and founder releases. This replaces the pond in D-022 and closes its open question about wild frogs. The work is parked, not deleted.

## D-025 — Animesh in the house, normal mesh outside

Decided by the Product Owner on 2026-12-24. He is animesh while he lives in his mushroom house. When he leaves it, as a Friend with 10 gifts, he no longer needs it and becomes the normal mesh frog. This replaces "no animesh" in D-022 for the house only.

Estimates: about 21 land impact inside, about 5 outside. Not built. Open: these are two separate objects, so the server must move his identity from one to the other without leaving a living copy, and the house has to become a Second Life object first. The first in-world test still uses the normal frog.

## D-026 — Catching, bought food and clothes, words above the frog

Asked for by the Product Owner on 2026-12-24: something to catch frogs with, at most two a week for everyone; first catches are adults so people can make babies; babies arrive in the inventory; gifts and clothes can be caught too; food and boosting clothes are for sale; food a frog really eats; bubbles always above the pet; as easy as possible. This replaces D-024.

Lead's choices to answer the open questions, still to be confirmed: the frog is not locked in the house and there is no animesh (replaces D-017 and D-025; the Product Owner said "or maybe cut that"); the house becomes bowl, board and door; starters are one boy and one girl; two more wild frogs per person; boosts last 7 days and never touch looks, odds, number of babies or catches; starters carry every look like founders; caught frogs have no babies left with another owner; frogs per active resident replaces the 10x ceiling. Details: [game-rules-v2.md](game-rules-v2.md).

## D-027 — Like an aquarium: home first, then catch, tame, breed

Decided by the Product Owner on 2026-12-24: people buy a home first and then catch frogs for it; at most 2 frogs in one home; a frog who is out of the home and a friend is tame and can breed; caught frogs can have babies, also after they were given away. This replaces "house optional", "breed at once" and the no-babies-after-a-change-of-owner rule in D-026.

The Product Owner left the way of catching open ("a net or a pond, idk"). Lead's choices, still to be confirmed: a net that comes with the home, used at a grass spot; only grown-up frogs take a place; tame frogs keep their place, so more frogs need more homes; a place can be freed 7 days after a frog moved in; caught bugs are treats and real food is bought; no animesh inside either.

## D-028 — A worm on a cord, coins and a claw machine

Decided by the Product Owner on 2026-12-24: frogs are caught with a stick that has a worm on a cord. It catches frogs and also coins. Coins are used on a claw machine that gives gifts. This replaces the net in D-027.

Lead's choices, still to be confirmed: no hook; the server draws from what the avatar has left (2 frogs a week, 3 bugs and 3 coins a day), so everybody can get the same; one claw game costs 3 coins; the strawberry and garden hats move from the grass to the claw machine; a boost hat in 2% of games; coins can never be bought, sold or turned into L$.

## D-029 — Everything is free

Decided by the Product Owner on 2026-12-24: nothing is sold, everything is free. Coins are free too. They cannot be exchanged for Linden dollars or sold for them. No gacha.

This replaces everything about selling homes, food and clothes for L$. Lead's choices, still to be confirmed: "buying" now means paying with coins from the grass; the first home is free and has a full bowl; further homes, jars and boost hats cost coins at a Coin shop; prices as in game-rules-v2.md. Open: frogs can be given to friends, and Second Life lets people sell between themselves whatever they can give away.
