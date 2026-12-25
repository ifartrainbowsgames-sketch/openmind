# Spriglet threat model

Covers the backend in this package and the protocol it expects from the in-world script. The resident pet script does not exist yet, so its controls are requirements and not evidence. The Gate 0 scripts hold no secrets and never contact the backend.

**Keep this file and the runbook local and uncommitted** until the Product Owner chooses a repository and its visibility (D-010). Deployment secrets never go into version control.

## What we protect

1. **Uniqueness:** one animal, one acting object, one birth per request.
2. **Genes and pedigree:** correct, permanent and recomputable.
3. **Supply:** no animal exists outside an approved founder batch or a recorded birth.
4. **Rightful ownership,** as far as Second Life reports it.
5. **Secrets:** the master key, animal keys, bind tokens and operator tokens.

## Who we don't trust

- **Any request.** The `X-SecondLife-*` headers can be typed by anyone, and we found no documented way to prove that a request came from a Second Life simulator.
- **Owners.** They can copy, roll back, reset, delete and transfer objects.
- **Buyers and sellers.** Either may try to keep what they sold.
- **Operators, partly.** They are trusted to act, but every action is named and logged.

## Threats

| Threat | Control | What remains |
| --- | --- | --- |
| Forged request | HMAC signature over path, object, owner and body, with a key per animal | Whoever reads an animal's key can act for that one animal until it is redelivered |
| Key read from the pet | The shell must be no-modify | Depends on correct in-world permissions. Test it on each release |
| Bind token overheard | One use, short life, one owner, stored only as a hash | None for other avatars, unless they forge the owner header outside Second Life. See below |
| Replayed request | Signed `sent_at` within 300 seconds. `request_id` makes births idempotent. Epoch must match | Replaying the newest check-in refreshes its last-seen time. Older ones change nothing |
| Double breeding by retry or race | Row locks, unique `(initiator, request_id)`, one transaction | None known. Tested with 20 simultaneous requests |
| Copy through region rollback or permission bug | Lease and epoch. Both copies freeze when the second one speaks | Detection waits until both copies have spoken. Until then only one can breed |
| Freezing someone's pet on purpose | Only a holder of an old copy can do it. Once an operator resolves it, that copy is dead for good | A nuisance until resolved. Watch for repeat offenders |
| Seller keeps a copy | The buyer's first check-in moves the lease. The seller's copy then freezes the animal | An operator restores the buyer |
| Choosing a child's genes | The server draws them. Replays never draw again, and a refusal reveals nothing | None known |
| Unapproved founders | Whole batches only. The database refuses a batch without its own decision number, a founder outside its batch, and a later batch that breaks the D-009 limits | Someone who can run migrations can add a batch or change these rules. Require review |
| Group-owned pet | The script refuses to act (D-010) | The backend cannot tell a group from an avatar |
| Empty shells taken from the dispenser | A blank shell has no authority and no secret | Clutter only |
| Rogue or stolen operator token | Named tokens, stored as hashes, with a reason on each action | A token can redirect any pet. Keep few tokens, and rotate them |
| Database leak | No animal keys, bind tokens or operator tokens are stored | Owner IDs, pedigrees and region history leak |
| Master key leak | Kept only in the environment | **Total loss of authentication.** See the runbook |
| SQL injection | Every value is a parameter. IDs must match a strict pattern | None known |
| Log leaks | Request bodies are never logged. Failed signatures are not written to the database | None known |
| Flooding | 4 KB body limit. A bad signature costs one indexed read | The service has no rate limit. The proxy needs one |
| Beta-grid objects reaching live animals | The shard header must match. Each grid has its own database and master key | A forged header still needs a valid signature |

### Bind tokens

`/v1/bind` checks the owner from a header that can be forged outside Second Life. Anyone who learns an unused token **and** the owner's avatar key could take the animal's key. Both must therefore stay off public chat. Send a token by start parameter or `llRegionSayTo` to one object, never by `llSay`, and never through a web page. If it happens, the real shell is refused with `BIND_TOKEN_INVALID`, and a redelivery makes the stolen key worthless.

## Needed before launch

1. An HTTPS proxy with a rate limit. Many pets share one simulator's address, so limit by path and address generously.
2. A test that proves an owner cannot read linkset data from the finished shell.
3. The signature vectors reproduced in-world.
4. The Product Owner's choice of repository and visibility. The current repository is public on GitHub.
5. An independent security review. The author of this code wrote this document.
