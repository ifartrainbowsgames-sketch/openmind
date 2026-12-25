# Spriglet pre-alpha server

A Cloudflare Worker with one SQLite Durable Object per grid. It decides everything of value: genes, births, stages, trust, catches and ownership. [PROTOCOL.md](PROTOCOL.md) is the contract with the scripts.

## Run it locally

Needs Node 22.19 or newer. Run everything from this folder.

```sh
npm ci
npm run setup      # writes .dev.vars with random secrets; never commit it
npm run dev        # http://127.0.0.1:8799
npm run smoke      # in a second terminal: one real signed session
```

- Local data is in `.wrangler/state`. Delete that folder to start again.
- To make a frog day last about 15 minutes, use `npm run dev -- --var TIME_SCALE:0.01`.
- After an update, run `npm run setup` again. It adds missing secrets and changes nothing else.
- `npm test` runs the tests inside the Workers runtime. `npm run typecheck` checks the types.

## Settings

| Name | Kind | Value |
| --- | --- | --- |
| `SPRIGLET_MASTER_KEY` | Secret | 64 lowercase hex characters |
| `SPRIGLET_OPERATORS` | Secret | `name:sha256hex` of each operator's token, separated by commas |
| `TIME_SCALE` | Variable in `wrangler.jsonc` | Above 0, at most 1. It applies to both grids |
| `SPRIGLET_BLANK_KEYS` | Secret | 64 lowercase hex characters: the blank key. Several with commas while old builds are still in use |
| `SPOTS_ENABLED` | Variable in `wrangler.jsonc` | `true` opens catching. Anything else closes it; claw machines, shops, posts, claims and frogs go on. To stop one object, use `spot/revoke` |

**Back up the master key somewhere safe.** If it is lost or changed, every frog, spot and post needs a new token from an operator. If it leaks, anyone can act as any frog.

**The blank key** is also written into the script of the blank frog, in-world, never into a source file. Whoever has it can take frogs that are waiting for somebody else. To change it: add the new key to the list, hand out blanks with the new one, then remove the old one. Blanks with a removed key stay asleep.

Set `TIME_SCALE` before the first frog and leave it. Stages are worked out from the birthday, so raising it later makes grown frogs young again.

## Deploy

Deploying publishes the server on the internet. SQLite Durable Objects work on the Workers Free plan. That plan allows 100,000 written rows a day, and a check-in writes at least two, so move to the Paid plan before the pre-alpha grows beyond a few hundred frogs.

1. Run `npx wrangler login` once, and choose the Cloudflare account.
2. Make the master key: `openssl rand -hex 32`. Save it in a password manager.
3. Make an operator token: `openssl rand -hex 32`. Save it too. Get its hash with `printf %s "TOKEN" | sha256sum`.
4. Make the blank key: `openssl rand -hex 32`. Save it; the blank frog's script needs it.
5. Put the secrets in a file outside this repository, for example `~/spriglet-secrets.env`:
   ```
   SPRIGLET_MASTER_KEY=<master key>
   SPRIGLET_OPERATORS=<your name>:<hash>
   SPRIGLET_BLANK_KEYS=<blank key>
   ```
6. Run `npm test` and `npm run typecheck`.
7. Run `npx wrangler deploy --secrets-file ~/spriglet-secrets.env`, then delete the file. Later deployments keep the secrets, so `npm run deploy` is enough.
8. Open `https://<the address it printed>/health`. It must answer `{"ok":true}`.
9. Put that address in the scripts.

To change a secret later, use `npx wrangler secret put <NAME>`.

## First operator actions

**For the first test, do not release the founders.** Nobody needs them: the first two frogs of every player are drawn by the frog spot. Once released, every blank frog that the avatar in `owner_id` puts down becomes a founder, so your own catches and test frogs would get mixed up with them. The only thing the first test needs is a token for each object, `/v1/admin/spot` below.

To release the founders later:

```sh
curl -sS "$URL/v1/admin/release-founders" -H "Authorization: Bearer $TOKEN" -H "X-SecondLife-Shard: Testing" \
  -d '{"batch":"pre-alpha","owner_id":"<avatar key>","reason":"pre-alpha start"}'
```

- **The founder batch is released once per grid and cannot be undone.** Check the grid and the avatar key first. Save the reply.
- The founders wait for the avatar in `owner_id`, whose blanks become them one by one. `redeliver` with `animal_id` and `new_owner_id` gives a token for one founder for somebody else. Enter it at the post.
- `spot` with `owner_id` gives a token for one frog spot, claw machine, coin shop or frog post. The owner is the avatar who puts it down. Keep its `spot_id`: you need it to switch the object off.
- `free-home` with `avatar_id` and a new `request_id` allows one more free home for somebody who lost theirs.

## Code

| File | Purpose |
| --- | --- |
| `src/index.ts` | Worker entry, size and header checks, operator login, the Durable Object |
| `src/routes.ts` | Routes, input checks and signatures |
| `src/lease.ts` | Check-in, lease and quarantine |
| `src/breeding.ts`, `src/delivery.ts`, `src/gifts.ts`, `src/spots.ts`, `src/claw.ts`, `src/shop.ts`, `src/coins.ts`, `src/founders.ts`, `src/admin.ts` | One file per subject |
| `src/rules.ts` | Every number of the specification: stages, hunger, trust, clothes, limits |
| `src/schema.ts` | Tables, and triggers for the rules that must never break |
| `src/genetics.ts` | Inheritance, founders and wild frogs, as pure functions |

Each request is one synchronous transaction, so requests to a grid never overlap.
