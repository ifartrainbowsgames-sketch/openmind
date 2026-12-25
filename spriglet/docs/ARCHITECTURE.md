# Spriglet backend architecture

## Who decides what

```mermaid
flowchart LR
  subgraph SL["Second Life (not trusted)"]
    Shell["Pet object<br/>one script, linkset data"]
    Owner["Owner's inventory"]
  end
  subgraph BE["Spriglet backend (trusted)"]
    API["HTTP API"]
    DB[("Postgres")]
  end
  Operator["Operator"]
  Shell <-->|"signed HTTPS"| API
  Owner -->|"rez, take, transfer"| Shell
  Operator -->|"bearer token"| API
  API --> DB
```

| Question | Who decides |
| --- | --- |
| Which animal this is, its genes, pedigree, limits and births | Backend |
| Which object may act for an animal | Backend, through the lease |
| Who owns the object | Second Life. The backend records what the object reports |
| Which traits show | Backend. The script only displays them |
| Movement, sound, food and care | Script. None of it affects breeding |
| Rules and allele IDs | Genetics lead's files, copied unchanged into `contracts/genetics` |
| Links and faces | `contracts/asset-manifest.v1.json` |

## Four ideas behind the design

**1. One lease per animal.** Second Life gives an object a new key each time it is rezzed. A copy carries the same linkset data, including the key that signs requests, so no secret can tell two copies apart. Instead, each rez moves a single lease forward by one *epoch*. Only the object holding the current epoch can breed or request a delivery. If a replaced object speaks again after 60 seconds, or an object shows an epoch older than one already confirmed, a second copy exists and the animal is frozen.

**2. A birth and its delivery are separate.** Second Life cannot confirm that an item arrived. The birth is saved once, in one transaction. Delivery can be repeated, because each attempt cancels the earlier ones and only one shell can bind.

**3. The database enforces the rules that must never break.** Even if the service has a bug, Postgres refuses:

- a second active object for one animal
- an allele that neither parent has
- a change to a pedigree or birth
- an epoch or breed count that goes down
- a founder beyond an approved batch, or a later batch that breaks the D-009 limits
- an edit to the audit log

**4. Every draw can be repeated.** A cryptographic seed is stored with each birth and with each founder batch. An audit can recompute the genes from it.

## States of an animal

```mermaid
stateDiagram-v2
  [*] --> pending_delivery: birth or founder release
  pending_delivery --> active: a shell binds
  pending_delivery --> pending_delivery: new token, older ones cancelled
  active --> active: re-rez or transfer, epoch + 1
  active --> pending_delivery: operator redelivers, or a parent replaces an unconfirmed shell
  active --> quarantined: second copy seen
  quarantined --> active: operator picks the survivor
  quarantined --> pending_delivery: operator redelivers
```

## Code map

| File | Purpose |
| --- | --- |
| `src/http.ts` | Routes, input checks, signatures and operator login |
| `src/lease.ts` | Check-in, lease and quarantine |
| `src/breeding.ts` | The birth transaction |
| `src/delivery.ts` | Bind tokens and shells |
| `src/founders.ts` | Approved founder batches |
| `src/admin.ts` | Redelivery, quarantine decisions and support view |
| `src/genetics.ts` | Inheritance, dominance and eligibility, as pure functions |
| `src/contracts.ts`, `src/check-release.ts` | Contract checks and release blockers |
| `migrations/` | Schema and database rules |
| `lsl/gate0/` | Gate 0 creature, probe and filler scripts. They never contact the backend |

Every write to an animal happens while its row is locked. Rows are locked in ID order, so births that share parents cannot deadlock.

## Limits of the design

- A same-owner duplicate looks exactly like the original. An operator has to choose which one survives.
- Someone who keeps an old copy can freeze the animal until an operator resolves it. They cannot breed with it or profit from it.
- If a rollback ever left two objects with the *same* key in different regions, the backend would see one object. We have not checked whether Second Life allows this.
- A sale is recorded only when the buyer rezzes the pet. Until then the backend shows the seller as owner.
- Groups cannot own Spriglets (D-010), but only the script can check it. The backend cannot tell a group from an avatar.

## First vertical slice

One owner, two founders, one birth, on the beta grid.

| Deliverable | Owner | State |
| --- | --- | --- |
| Backend, schema, protocol and tests | Systems | In this package |
| Frozen rules and fixtures | Genetics | Done (D-009) |
| Gate 0 creature, probe and filler scripts | Systems | Written and tested offline. Never run in Second Life |
| Gate 0 measurements | Human operator | Waiting |
| Link and face contract at 1.0.0 | 3D and Systems | Draft until Gate 0 passes |
| Signature vectors reproduced in LSL | Systems and operator | Waiting |
| Resident pet script | Systems | Waiting for Gate 0 |
| Newborn shell dispenser | Systems | Design decided (D-010). Not started |
| Beta deployment with HTTPS | Systems and Product Owner | Not started |

**The slice passes when**, on the beta grid:

1. Two founders bind, show the correct traits, breed, and deliver one child.
2. The child shows the traits the backend stored, after a re-rez and after a script reset.
3. A reply lost on purpose returns the same child.
4. A deliberate duplicate is frozen, and an operator resolves it.
5. A transfer changes the owner and keeps cooldown and breeds used.
6. An outage during breeding costs nothing.
