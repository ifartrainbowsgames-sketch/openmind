# Spriglet genetics, economy and QA release matrix

Release approval belongs to the ChatGPT Producer. This matrix is evidence and a recommendation only.

**Current recommendation:** the genetics and economy part of Gate 2 is complete under decision D-009. Gate 2 as a whole still needs a final asset manifest, which depends on Gate 0. The build isn't ready for release.

**Status meanings**

- **Passed here:** an automated test in this package passes. It proves the rules and reference model, not the live service or anything in Second Life.
- **Passed in service tests:** the Systems lead's automated tests pass over HTTP on an embedded database. That is not a live deployment, and nothing was tested in Second Life.
- **Approved:** the Producer decided it in the decision log.
- **Missing:** required, but not built yet.
- **Waiting:** not tested yet. The owner needs to supply the evidence.

## Gate 0: animation architecture

| ID | Check | Owner | Evidence needed | Status |
| --- | --- | --- | --- | --- |
| G0-1 | Land impact of the four-part body with its script is 2 or less | 3D | Beta-grid measurement. The published server-weight formula gives 2.25, so this depends on rounding. | Waiting |
| G0-2 | One script can show each eye, crest and tail shape and hide the others | 3D and Systems | Beta-grid recording | Waiting |

## Gate 1: product rules

| ID | Check | Owner | Evidence | Status |
| --- | --- | --- | --- | --- |
| G1-1 | The registry and dominance order match decision D-003 | Genetics | `registry.test.mjs` | Passed here |
| G1-2 | The eligibility rules match decisions D-004 and D-005 | Genetics | `breeding.test.mjs`, ELG-01 to ELG-16 | Passed here |
| G1-3 | The nine operational details and the meaning of the ceiling are settled | Producer | D-009 | Approved |

## Gate 2: contracts

| ID | Check | Owner | Evidence | Status |
| --- | --- | --- | --- | --- |
| G2-1 | All 48 allele pairs show the right allele | Genetics | `genetics.test.mjs` | Passed here |
| G2-2 | All 228 single-gene crosses are correct | Genetics | `genetics.test.mjs` | Passed here |
| G2-3 | Genes are independent across all 4,096 draws | Genetics | `genetics.test.mjs` | Passed here |
| G2-4 | A ruleset with mutations on is refused | Genetics | `registry.test.mjs` | Passed here |
| G2-5 | The service's contract and fixture copies match this package | Genetics and Systems | `report.test.mjs` | Passed here |
| G2-6 | Breed caps 2-6 and waits of 3-14 days are simulated, with the worst case reported | Genetics | [Simulation report](reports/SIMULATION-REPORT.md) | Passed here |
| G2-7 | The median population stays within 10x by generation 10 at the approved cap of 3 | Genetics | [Simulation report](reports/SIMULATION-REPORT.md): 3.8x, or about 4.1x with the largest later founder release | Passed here |
| G2-8 | Final cap, maturity, cooldown and founder plan are approved | Producer | D-009 | Approved |
| G2-9 | The 600 launch founders carry exactly even allele copies | Genetics | `simulator.test.mjs` | Passed here |
| G2-10 | Every allele has a face or texture rule in the asset manifest | 3D and Systems | `spriglet/test/contracts.test.ts` | Passed in service tests |
| G2-11 | The asset manifest is final, with every asset ID filled in | 3D and Systems | `npm run check:release` in `spriglet/` | Waiting |

## Gate 3: vertical slice

The reference model and the service run the same fixtures. Gate 3 also needs them to pass on a deployed service with a real Spriglet.

| ID | Check | Fixtures | Reference model | Service |
| --- | --- | --- | --- | --- |
| G3-1 | A repeated request returns the same child | TXN-01 | Passed here | Passed in service tests |
| G3-2 | Truly simultaneous requests for one parent give one birth | TXN-02 | One after another only | Waiting: the six real-server concurrency tests were skipped |
| G3-3 | A lost reply or script reset never creates a second child | TXN-03 | Passed here | Passed in service tests |
| G3-4 | Transfers before and after the birth give the right owner | TXN-04, TXN-05 | Passed here | Passed in service tests |
| G3-5 | A suspected duplicate can't breed | TXN-06 | Passed here | Passed in service tests |
| G3-6 | A region rollback can't repeat a birth | TXN-07 | Passed here | Passed in service tests |
| G3-7 | An outage costs nothing, and waits keep running | TXN-08, TXN-09 | Passed here | Passed in service tests |
| G3-8 | A failure before the save changes nothing | TXN-10 | Passed here | Passed in service tests |
| G3-9 | A request ID can't be reused for another pair | TXN-11 | Passed here | Passed in service tests |
| G3-10 | Maturity and the breed cap are enforced | TXN-12, TXN-13 | Passed here | Passed in service tests |
| G3-11 | Production draws use a cryptographic generator and are fair over 100,000 births | None | Seeded generator only | One-off check passed: within 0.5 points of 50%. Not automated. |
| G3-12 | The traits shown in-world match the stored genotype after a rez and a script reset | None | Not applicable | Waiting |
| G3-13 | The service refuses founders beyond the launch batch of 600 and the later-release limits | None | Not covered | **Missing** |

## Gate 4: content

| ID | Check | Owner | Status |
| --- | --- | --- | --- |
| G4-1 | All 16 color and pattern bodies, 12 eye combinations, 3 crests and 3 tails look right | 3D | Waiting |
| G4-2 | Every pair of traits appears together in at least one checked animal | 3D and QA | Waiting |
| G4-3 | Look-alike traits can be told apart at normal distance: spots and freckles, cocoa and midnight eyes | 3D and QA | Waiting |
| G4-4 | Accessories don't clip through any crest or tail in the eight animations | 3D and QA | Waiting |
| G4-5 | Adding or removing an accessory never changes the stored genotype | Systems and QA | Waiting |

## Gate 5: release

| ID | Check | Owner | Status |
| --- | --- | --- | --- |
| G5-1 | Every test in this package and in the service passes on the release build | QA | Waiting |
| G5-2 | The release build has mutations off and uses the approved ruleset version | QA | Waiting |
| G5-3 | The simulation has been rerun with the final numbers and founder plan | Genetics | Passed here |
| G5-4 | No critical defect is open | QA | Waiting |
| G5-5 | The Producer has signed off | Producer | Waiting |

## Automatic release blockers

Any one of these stops the release (D-007):

- A duplicate birth
- A lost identity
- An unauthorized breeding
- Incorrect inheritance
- A shown trait that doesn't match the genotype
- Any mutation

## What to measure after launch

| Measure | Why | Act when |
| --- | --- | --- |
| Share of lifetime breeds used, by birth month | This is the simulation's biggest unknown | It goes above 65%, the safe level for a cap of 3 |
| Total animals as a multiple of founders | This is the release ceiling itself | It is on course to pass 10x by generation 10 |
| Copies of each allele in animals that can still breed | A lost allele can't return without new founders | Any allele falls below 5% of its gene |
| Share of breedable animals held by the top 10 owners | Shows supply concentrating | The Producer sets the limit |
| Refused breedings by code | Shows confusing rules or abuse | One code rises suddenly |
| Animals frozen as duplicates | Shows copying or rollback problems | Any case |
