# Spriglet backend

The authoritative service for Spriglet, a breedable companion in Second Life. It decides identity, genes, pedigree, births and which in-world object may act for each animal. It is independent of the rest of this repository.

**Status:** backend and protocol for the first vertical slice, plus the Gate 0 test scripts. The resident pet script is not written yet, and Gate 0 is still open.

## Run it

You need Node 22.18 or newer. The tests start their own in-process Postgres.

```sh
npm ci
npm run typecheck
npm test
npm run check:release -- agni   # lists what still blocks a launch
```

To deploy it, or to run the race tests on a real server, follow the [runbook](docs/RUNBOOK.md).

## Rules in force

Frozen by decision D-009: three breeds per animal, seven days to mature, seven days of cooldown, and one launch batch of 600 adult founders with alleles split evenly. Later batches need 90 days of live data and their own approval, and may add at most 60 founders in any 90 days.

## Read next

| Document | For |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) | Who decides what, how duplicates are caught, and the vertical slice |
| [Protocol](docs/PROTOCOL.md) | Writing the in-world script |
| [Threat model](docs/THREAT-MODEL.md) | Reviewing security |
| [Runbook](docs/RUNBOOK.md) | Operating the service |
| [Gate 0 scripts](lsl/gate0/README.md) | Running the in-world animation test |

## Shared files

- `contracts/genetics` and `test/fixtures` are exact copies of the Genetics lead's files in `docs/spriglet/genetics`. Change them there first. A test fails if they differ.
- `contracts/asset-manifest.v1.json` is also read by the 3D tools in `art/`.
- `art/` belongs to the 3D lead.
