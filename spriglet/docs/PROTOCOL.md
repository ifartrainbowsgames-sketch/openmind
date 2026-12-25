# Spriglet protocol, version 1

This is the contract between the in-world script and the backend. The resident pet script is not written yet: the scripts in `lsl/gate0/` only test animation and cost, and never contact the backend. The pet script must follow this document, and the tests in `test/` run the same exchanges.

## Rules for every request

- Send HTTPS `POST` with a JSON object of at most 4,096 bytes. Every reply to an object is under 2,048 bytes, the `llHTTPRequest` default.
- The script must sit in the root link, so that `llGetKey()` is the object key Second Life puts in the headers.
- Second Life adds `X-SecondLife-Shard`, `X-SecondLife-Object-Key` and `X-SecondLife-Owner-Key`. Anyone can forge these outside Second Life, so they count only when the signature covers them.
- IDs are lowercase UUIDs. The null key is refused.
- Every reply has `ok`. A refusal also has `code`, and sometimes more detail.

### Signature

Every request except `/v1/bind` needs the header `X-Spriglet-Signature`:

```
message   = "SPRIGLET1\n" + path + "\n" + object_key + "\n" + owner_id + "\n" + body
signature = base64(HMAC-SHA256(animal_key, message))
```

- `animal_key` is the 64-character hex text itself. Do not decode it.
- `body` is the exact string passed to `llHTTPRequest`. Build it once, sign it, then send it.
- In LSL this should be `llHMAC(animal_key, message, "sha256")`. **This is not proven in-world yet.** The script must first reproduce both entries in [signature-vectors.v1.json](../contracts/signature-vectors.v1.json), including the one with a non-ASCII region name.

Signed bodies always contain these fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `animal_id` | UUID | The animal this object represents |
| `epoch` | integer | The epoch the object has stored |
| `region` | string, up to 255 characters | Current region name |
| `sent_at` | integer | Unix time, within 300 seconds of the server |

### Ownership

Groups cannot own Spriglets (D-010). Before every request, the script checks that `llGetObjectDetails(llGetKey(), [OBJECT_OWNER])` does not return `NULL_KEY`, which is what Second Life returns for a group-owned object. If it does, the script sends nothing and tells people nearby that a group cannot own this pet. **The backend cannot check this,** because a group's ID looks the same as an avatar's.

## Object routes

### `POST /v1/bind`

Turns a blank shell into an animal. The token is the credential, so this route has no signature.

- **Send:** `bind_token`, `region`
- **Receive:** the state below, plus `animal_key`

A token works once, for one owner. If the reply is lost, the same shell can send the same token again until its first check-in. Tokens a parent asks for last one hour. Tokens an operator issues last seven days.

### `POST /v1/check-in`

Renews the object's lease, records its owner and region, and returns the state:

| Field | Meaning |
| --- | --- |
| `animal_id`, `name` | Identity. The name is `Spriglet #<serial>` |
| `epoch` | Store this value, then check in again if it changed |
| `generation`, `parents` | Pedigree. Parent A is first |
| `look` | The allele to show for each gene |
| `genotype` | Both alleles for each gene. Genotypes are public (D-003) |
| `breeds_left`, `matures_at`, `cooldown_until` | Breeding limits. Times are Unix seconds |
| `undelivered` | IDs of this animal's children that have no confirmed shell |
| `server_time`, `next_check_in_s` | Clock, and seconds until the next check-in: 1,800 (30 minutes) |
| `ruleset_version`, `manifest_version` | Contract versions in force |

If the lease holder's own request arrives late, the reply is the current state and nothing is changed.

### `POST /v1/breed`

- **Send:** `partner_id`, `request_id`, `ruleset_version`
- **Receive:** `breeding_id`, `child_id`, `child_name`, `child_look`, `child_genotype`, `cooldown_until`

The partner must have checked in within the last 120 seconds, from the same region. `ruleset_version` is the version the player saw when they confirmed. Repeating a `request_id` returns the same child.

### `POST /v1/delivery`

- **Send:** `child_id`
- **Receive:** `animal_id`, `bind_token`, `expires_at`

Either parent may ask while it has the same owner as the child. Each call cancels every earlier token and unconfirmed shell for that child. It is refused once a shell has confirmed.

## Public route

`GET /v1/founders` needs no signature. It returns every released founder batch with its approval number, release time, founder count and exact allele counts. This is how the counts are published, as D-005 and D-009 require.

## Refusals

| Code | Status | What the script does |
| --- | --- | --- |
| `BAD_REQUEST` | 400 | Script bug. Report `field` and stop |
| `UNAUTHENTICATED` | 401 | The key is no longer valid. Show "needs help" and stop |
| `CLOCK_SKEW` | 401 | Correct the clock from `server_time` and retry once |
| `WRONG_GRID` | 403 | Stop. This object belongs to the other grid |
| `OWNER_MISMATCH` | 403 | The child or token belongs to someone else. Tell the owner |
| `NOT_FOUND` | 404 | Script bug, or an unknown route. Stop |
| `UNKNOWN_ANIMAL` | 404 | The partner or child does not exist, or is not related. Tell the owner |
| `ALREADY_DELIVERED` | 409 | The child already lives in another shell. Drop the request |
| `ALREADY_RELEASED` | 409 | Operator route only |
| `EPOCH_AHEAD` | 409 | The backend was restored from a backup. Show "needs help" and stop |
| `LEASE_REQUIRED` | 409 | Check in, then retry with the same `request_id` |
| `NOT_QUARANTINED` | 409 | Operator route only |
| `OBJECT_IN_USE` | 409 | This shell already holds an animal. Use a blank one |
| `REQUEST_ID_REUSED` | 409 | Forget this `request_id`. Never retry it |
| `STALE_INSTANCE` | 409 | This object has just been replaced. Wait for the next check-in |
| `BIND_TOKEN_INVALID` | 410 | Used, cancelled or expired. A parent must ask for a new one |
| `INSTANCE_REVOKED` | 410 | This copy is permanently dead. Show it as inactive and stop |
| `NOT_ELIGIBLE` | 422 | Show `reasons` to the owner. Nothing was used up |
| `PARTNER_NOT_PRESENT` | 422 | Have the partner check in, then retry |
| `RELEASE_NOT_ALLOWED` | 422 | Operator route only. `reason` names the D-009 limit |
| `FROZEN` | 423 | A second copy is suspected. Show "needs help" and keep the normal check-in interval |

`reasons` uses the Genetics lead's codes in their fixed order: `RULESET_MISMATCH`, `SELF_PAIR`, `FROZEN`, `NOT_OWNER`, `IMMATURE`, `ON_COOLDOWN`, `NO_BREEDS_LEFT`.

No refusal is a 5xx, because Second Life blocks a script after five 5xx replies in 60 seconds.

## What the script must do

### Memory

Keep these in linkset data. It survives script resets, transfers and copying, so it identifies the animal and not the object.

| Key | Value |
| --- | --- |
| `sg.id`, `sg.key`, `sg.epoch` | Identity from `/v1/bind`, and the latest epoch |
| `sg.breed` | `request_id`, partner and ruleset version of an unanswered breed request |
| `sg.look` | The last look, so that traits show before the backend answers |

The shell must be no-modify for its owner. Otherwise the owner can add a script that reads the key.

### Life of an object

1. **Blank:** wait for a bind token. See [delivering a newborn](#delivering-a-newborn).
2. **Bind:** call `/v1/bind`. Write `sg.id`, `sg.key` and `sg.epoch`, then check in at once. That check-in completes the delivery.
3. **Check in** on rez, script reset, owner change and region change, before every breeding, and every `next_check_in_s`.
4. **When the returned epoch is new:** write it first, then check in again. The object can transact only after it has stored the new epoch.
5. **Show the traits** from `look` after every check-in, using the face numbers in [asset-manifest.v1.json](../contracts/asset-manifest.v1.json). The bounds faces stay hidden. If `manifest_version` is not the one the script was built for, keep the last look and ask for an update.

### Breeding

1. The owner chooses two animals. Both check in.
2. The initiator shows the rules and asks for confirmation.
3. It creates a `request_id`, writes `sg.breed`, and only then sends the request.
4. After success or a final refusal, it deletes `sg.breed`.
5. If the script finds `sg.breed` after a reset, it sends the same request again.
6. If `sg.breed` is lost as well, the child still appears in `undelivered`.

### Delivering a newborn

A dispenser owned by the creator gives out blank shells. A nest owned by a player holds none (D-010).

1. The parent asks for `/v1/delivery` and keeps the token in memory.
2. The owner touches the dispenser, which gives them one blank shell. The shell is no-copy and no-modify for them.
3. The owner rezzes the shell near the parent. The shell announces itself on a private channel with `llRegionSay`.
4. The parent checks that the shell has the same owner, then sends the token to that one object with `llRegionSayTo`.
5. The shell binds and checks in.

A blank shell has no authority, so an extra or lost one costs nothing. The dispenser never contacts the backend and never sees a token. An operator's token follows the same path, with an operator object in place of the parent.

### Retrying

- **When:** after status 499, any 5xx, or a `NULL_KEY` from `llHTTPRequest`.
- **How:** use the same `request_id` with a new `sent_at` and signature. Wait 30 seconds, then double the wait up to 30 minutes.
- **Never** create a new `request_id` because a reply did not arrive.
- **During an outage** the pet keeps its last look and all cosmetic behavior. Only breeding and delivery stop. Waiting times keep running on the server.

## Operator routes

These need `Authorization: Bearer <token>` instead of a signature. Each `POST` needs a `reason`, which goes into the audit log.

| Route | Body | Result |
| --- | --- | --- |
| `POST /v1/admin/release-founders` | `batch`, `owner_id` | Mints a whole approved batch once. Returns the exact allele counts and each founder's look. Refuses a later batch that breaks a D-009 limit |
| `POST /v1/admin/redeliver` | `animal_id`, optional `new_owner_id` | Kills every existing copy and returns a new bind token |
| `POST /v1/admin/resolve-quarantine` | `animal_id`, `survivor_object_key` | Keeps one in-world object and kills the rest |
| `GET /v1/admin/animals/{id}` | None | The full record for support |

There is deliberately no route that mints one animal, chooses genes or adds a founder batch.

## Changing this contract

Adding a reply field is compatible. Anything else needs `/v2/`, because old shells stay in inventories for years and cannot all be updated.
