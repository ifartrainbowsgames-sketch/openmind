# Spriglet operations runbook

Run all commands from `spriglet/`. Use one deployment, database and master key per grid.

## Setup

| Variable | Value |
| --- | --- |
| `SPRIGLET_DATABASE_URL` | Postgres connection string |
| `SPRIGLET_MASTER_KEY` | 64 lowercase hex characters, from `openssl rand -hex 32` |
| `SPRIGLET_SHARD` | `Testing` for the beta grid, `Production` for the main grid |
| `SPRIGLET_OPERATORS` | `name:sha256hex`, separated by commas. One entry per person |
| `PORT` | Optional. The default is 8080 |

- **Make an operator token:** run `openssl rand -hex 32` and give the result to that person privately. Put only its hash in the variable: `printf %s "$TOKEN" | sha256sum`.
- **Back up the master key** apart from the database. If it is lost, every pet has to be redelivered.
- **HTTPS is required.** The service speaks plain HTTP and must sit behind a proxy that adds TLS and a rate limit.

## Deploy

1. `npm ci`
2. `npm run typecheck && npm test`
3. `npm run check:release -- agni` for the main grid, or `aditi` for beta. Do not launch while it prints `BLOCKED`.
4. `npm run migrate`. It is safe to repeat, and it refuses a migration that was edited after it ran.
5. `npm start`, then check that `GET /healthz` answers `{"ok":true}`.

### Race tests

These need a real Postgres server and are skipped without one. The login must be allowed to create databases. Each run creates its own database and drops it afterwards.

```sh
SPRIGLET_TEST_DATABASE_URL=postgres://user:password@127.0.0.1:5432/postgres npm test
```

## Operator requests

```sh
curl -sS "$SPRIGLET_URL/v1/admin/redeliver" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"animal_id":"...","reason":"Lost after region crash, ticket 123"}'
```

Look at the animal first: `GET /v1/admin/animals/{id}` shows its owner, every object that has spoken for it, incidents, children and the last 100 audit events.

### Release the launch founders

**This happens once per grid and cannot be undone.** Confirm the approval, the grid and the holding avatar before you start.

1. Send `POST /v1/admin/release-founders` with `{"batch":"launch","owner_id":"<holding avatar>","reason":"..."}`.
2. Save the reply. It has the exact allele counts and each founder's traits. If the reply is lost, send the same request again.
3. Check that `GET /v1/founders` shows the counts. The service publishes them itself (D-005).
4. For each sale, use `redeliver` with `new_owner_id`, and pass the token to the buyer's shell.

### Release a later batch

1. Get a Producer decision. Each batch needs its own decision number.
2. Add a new migration that inserts the row into `spriglet.founder_batches` with that number. No API can do this.
3. Release it like the launch batch.

D-009 sets the limits, and the database enforces them. A release that breaks one gets `RELEASE_NOT_ALLOWED`, and nothing is minted:

| `reason` | Meaning |
| --- | --- |
| `NEEDS_90_DAYS_OF_LIVE_DATA` | Fewer than 90 days have passed since the first pet was bound to an in-world object |
| `OVER_10_PERCENT_IN_90_DAYS` | This batch would bring later founders above 60 in the last 90 days |

### Lost or broken pet

Use `redeliver`. The pet keeps its identity, genes, pedigree, cooldown and breeds used. Every older copy stops working. The token lasts seven days, and asking again cancels it.

### Frozen pet

1. Open the animal and read the incident. It names the object that made the claim, the object that held the lease, both owners and both regions.
2. **Same owner, usually a region rollback:** ask which object they want to keep. Have that object check in once more, then use `resolve-quarantine` with its key.
3. **Different owners:** compare `owner_changed` events with the sale record. Use `redeliver` with `new_owner_id` for the rightful owner.
4. If you are unsure, leave it frozen. Nothing is lost, and its waiting times keep running.

### Leaked animal key

Use `redeliver`. It replaces the key.

### Leaked operator token

Remove the entry from `SPRIGLET_OPERATORS`, restart, and review what it did:

```sql
select at, type, animal_id, detail from spriglet.audit_events
where actor_type = 'operator' and actor_id = '<name>' order by id desc;
```

### Leaked master key

Anyone holding it can sign for every animal.

1. Stop the service.
2. Replace `SPRIGLET_MASTER_KEY`. Every pet now gets `UNAUTHENTICATED`.
3. Review births and owner changes since the leak.
4. Redeliver every animal. No bulk tool exists for this yet.

## Outages and backups

**If the service is down,** pets keep moving and showing their traits. Breeding and delivery wait. Nothing is lost, and scripts retry with the same request ID.

**Use continuous backup (point-in-time recovery).** Restoring an old copy is dangerous, because every birth after it disappears and a retried request could then produce a different child. Lost identity and duplicate birth both block a release (D-007).

After any restore:

1. Keep the service stopped until you know how much was lost.
2. Pets re-rezzed after the backup get `EPOCH_AHEAD`. Pets delivered after it get `UNAUTHENTICATED`. Redeliver both.
3. Children born after the backup are gone from the database and cannot be recreated exactly. Tell the Producer before you reopen.

**Practice a restore before launch.** This has not been done.

## What to watch

| Check | Why |
| --- | --- |
| Any `level: error` line in the log | Five 5xx replies in a minute make Second Life block a script |
| Open incidents | A copy exists, or a region was rolled back |
| Log lines with `refused`, counted by code | A sudden rise means abuse or confusing rules |
| Total animals against founders | The ceiling is 10x by generation 10 |

```sql
-- Open incidents, oldest first
select animal_id, opened_at, reason from spriglet.quarantine_incidents where resolved_at is null order by opened_at;

-- Population as a multiple of founders
select count(*) as animals, round(count(*)::numeric / nullif(count(*) filter (where origin = 'founder'), 0), 2) as multiple
from spriglet.animals;

-- Share of lifetime breeds used, by birth month. With a cap of 3, act above 65%.
select date_trunc('month', born_at) as born, round(avg(breeds_used) / 3.0, 3) as share_used
from spriglet.animals group by 1 order by 1;

-- Allele copies in animals that can still breed. Act when one falls below 5% of its gene.
select g.gene, allele, count(*) as copies
from spriglet.animal_genes g
join spriglet.animals a on a.id = g.animal_id and a.breeds_used < 3
cross join lateral (values (g.allele_a), (g.allele_b)) as v (allele)
group by 1, 2 order by 1, 2;

-- Children waiting for a shell for more than a day
select id, serial, owner_id, born_at from spriglet.animals
where origin = 'bred' and status = 'pending_delivery' and born_at < now() - interval '1 day';
```
