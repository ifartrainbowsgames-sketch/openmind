# Spriglet genetics package

The MVP genetics rules, test fixtures and population simulator. It has no dependencies and isn't connected to the OpenMind app around it.

**Status:** version 1.0.0, frozen by decision D-009. The approved breed cap of 3 passes the 10x population ceiling. Start with the [rules](rules/BREEDING-AND-ECONOMY-RULES.md), then the [simulation report](reports/SIMULATION-REPORT.md).

## Commands

Run these from this folder with Node 22 or later. No install is needed.

| Command | What it does |
| --- | --- |
| `npm test` | Runs every test, including a full rerun of the simulation. Takes about 15 seconds on a fast computer. |
| `npm run generate` | Rebuilds every generated file |
| `npm run check` | Confirms the generated files are current without changing them |

## Contents

| Path | What it is |
| --- | --- |
| `registry/alleles.v1.json` | Allele IDs and names |
| `registry/dominance.v1.json` | The approved dominance order |
| `registry/DOMINANCE-TABLE.md` | Both of the above as readable tables (generated) |
| `rules/ruleset.v1.json` | Breeding rules, numbers and ranges |
| `rules/BREEDING-AND-ECONOMY-RULES.md` | The rules explained |
| `rules/simulation-plan.v1.json` | Simulation assumptions |
| `fixtures/` | Test cases that any implementation can use |
| `reports/` | Simulation report, full results and calendar grid (generated) |
| `QA-RELEASE-MATRIX.md` | What each gate needs, and its status |
| `src/` | Genetics engine, reference model and simulator |

## Using the fixtures

- **Hand-written:** `dominance`, `inheritance`, `eligibility` and `transactions`. Never update these just to make an implementation pass.
- **Calculated:** `crosses`, using a formula that is separate from the engine.
- `src/reference-ledger.mjs` is a small in-memory model that proves the transaction fixtures are consistent. It is not the production backend.

## Changing something

The registry, dominance table and ruleset are frozen. Changing them after release needs a new version, a migration analysis, regenerated fixtures, a new simulation and the Producer's approval.

1. Get the approval, then edit the JSON in `registry/` or `rules/` and raise its version.
2. Update the hand-written fixtures by hand if the change affects them.
3. Run `npm run generate`, then `npm test`.
4. Update the copies in `spriglet/contracts/genetics/` and `spriglet/test/fixtures/`. A test fails while they differ. If the registry version changed, `spriglet/contracts/asset-manifest.v1.json` must name the new one.

Display names may change, but allele IDs never do.
