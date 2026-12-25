# Spriglet protocol, pre-alpha

Rules: `docs/spriglet/game-rules-v2.md` (D-026 to D-029). The complete contract between the in-world scripts and the server in this folder. It is self-contained: for the pre-alpha, read this instead of `../docs/PROTOCOL.md`. Ruleset `2.0.0-alpha.1`, manifest `2.0.0-alpha.1`.

## Every object request

- Send an HTTPS `POST` with a JSON object of at most 4,096 bytes. Replies to objects are under 2,048 bytes, the `llHTTPRequest` default.
- The script sits in the root link, so that `llGetKey()` is the object key in the headers.
- Second Life adds `X-SecondLife-Shard` (`Production` or `Testing`), `X-SecondLife-Object-Key` and `X-SecondLife-Owner-Key`. The shard picks the grid's own database.
- IDs are lowercase UUIDs. The null key is refused. Times are Unix seconds, in UTC.
- Every reply has `ok`. A refusal also has `code`, and sometimes more detail.
- A group cannot own a frog. The server cannot tell a group from an avatar, so the script checks that `llGetObjectDetails(llGetKey(), [OBJECT_OWNER])` is not `NULL_KEY` before each request.

### Signature

Every object request except `/v1/bind` and `/v1/spot/bind` needs the header `X-Spriglet-Signature`:

```
message   = "SPRIGLET1\n" + path + "\n" + object_key + "\n" + owner_id + "\n" + body
signature = base64(HMAC-SHA256(key, message))
```

- `key` is `animal_key`, `spot_key` or, for `/v1/claim` only, the blank key. Each is 64 characters of lowercase hex text. Use the text itself; do not decode it.
- `body` is the exact string given to `llHTTPRequest`. Build it once, sign it, send it.
- In LSL: `llHMAC(key, message, "sha256")`. The script must first reproduce both entries of `../contracts/signature-vectors.v1.json`. This is not yet proven in-world.

### Signed fields

| Field | Type | Frog | Spot, claw machine, shop, post | `/v1/claim` |
| --- | --- | --- | --- | --- |
| `animal_id` | UUID | yes | no | no |
| `spot_id` | UUID | no | yes | no |
| `epoch` | integer, the one the object has stored | yes | no | no |
| `region` | string, 1 to 255 characters | yes | yes | yes |
| `sent_at` | integer, within 300 seconds of the server | yes | yes | yes |

## Frog routes

| Route | Send, besides the signed fields | Receive |
| --- | --- | --- |
| `/v1/claim` | Nothing. Signed with the blank key | State, plus `animal_key` |
| `/v1/bind` | Only `bind_token` and `region`, unsigned. Operator tokens only | State, plus `animal_key` |
| `/v1/check-in` | Nothing | State |
| `/v1/breed` | `partner_id`, `request_id`, `ruleset_version` | `child_id`, `child_name`, `child_sex`, `child_look`, `cooldown_until` |
| `/v1/resend` | `child_id` | `child_id`, `queued` (always true) |
| `/v1/gift` | `request_id`, `kind`, `item_code` | `counted`, `reason`, `trust`, `trust_level`, `hunger`, `sick`, `gifts_left`, `wearing`, `boost_until` |
| `/v1/wear` | `request_id`, `item_code` (`""` takes it off) | `wearing`, `boost_until`, `counted`, `trust`, `trust_level`, `gifts_left` |
| `/v1/release` | `request_id` | `released` (always true) |

`/v1/delivery` is gone. Parents no longer handle tokens.

### State

| Field | Meaning |
| --- | --- |
| `animal_id`, `name` | Identity. The name is `Spriglet #<serial>` |
| `epoch` | Store it, then check in again if it changed |
| `origin` | `founder`, `bred`, `starter` or `wild` |
| `generation`, `parents` | Pedigree, as names. Parent A (the one that sent the request) is first. Empty for all others than `bred` |
| `sex` | `m` or `f` |
| `look` | Gene to the allele that shows, for example `{"BC":"BC03"}` |
| `genotype` | Gene to both alleles. Public |
| `stage` | `jelly`, `baby`, `kid` or `adult` |
| `born_at`, `next_stage_at`, `matures_at` | `next_stage_at` is 0 for adults |
| `trust`, `trust_level` | Points, and level 0 to 4 |
| `hunger`, `sick` | 0 to 100 (100 is full), and true or false |
| `wearing` | Item code, or `""` |
| `boost_until` | When the boost of what he wears ends. 0 if it has none or it is over |
| `wardrobe` | List of all item codes he owns, at most 6 |
| `gifts_left` | Gifts that can still earn trust today |
| `breeds_left`, `cooldown_until` | Breeding limits. `breeds_left` 0 on an adult: grandpa or grandma |
| `undelivered` | IDs of this frog's children that have no confirmed shell |
| `server_time`, `next_check_in_s` | Clock, and seconds until the next check-in: 1,800 |
| `ruleset_version`, `manifest_version` | Contract versions in force |

### Claiming: how a blank becomes a frog

Everything born or caught waits at the server as pending for its owner. A blank that is put down calls `/v1/claim` and becomes the owner's **oldest** pending frog, whichever object handed the blank over.

- After a claim: store the identity, then check in at once. That first check-in confirms the frog.
- **Lost reply:** the same object claims again and gets the same frog and key, until its first check-in.
- **Two blanks at once** get two different frogs. If only one is waiting, the second gets `NOTHING_PENDING` and stays blank.
- A frog that was claimed but not confirmed within 10 minutes can be claimed by another blank. The first object is then dead. Until that time `NOTHING_PENDING` has `retry_in_s` above 0; otherwise `retry_in_s` is 0.
- A blank tries on rez, on touch, and after `retry_in_s`. It must not poll.
- An object that already holds a confirmed frog gets `OBJECT_IN_USE`.
- A frog with an unused operator token waits for that token and cannot be claimed until the token expires.
- At most 30 tries per owner per hour, then `CLAIM_LIMIT` with `resets_at`. Repeating a claim after a lost reply is not counted.

**The blank key** is one secret per build, 64 lowercase hex characters. It is never in the source. The server accepts a list, so an old build can go on while a new key is introduced.

**Operator tokens** work once, for one owner, for seven days. If the reply to `/v1/bind` is lost, the same object can send the same token again until its first check-in.

### Breeding

- One male and one female, both adult, same owner, both rested, both with breeds left. Otherwise `NOT_ELIGIBLE` with `reasons`. Related pairs are allowed.
- **Both must be tame:** `trust_level` 2 (Friend, 10 points) or more. Otherwise `NOT_TAME` with `animal_ids`: the one or two parents that are not, the one that sent the request first. It is checked after `NOT_ELIGIBLE` and before `PARTNER_NOT_PRESENT`. A new owner starts at 3 points or lower, so he has to tame him again.
- The partner must have checked in during the last 120 seconds, from the same region, with its current epoch.
- Founders, starters and bred frogs breed three times in their life, wild frogs once. A change of owner does not change `breeds_left`.
- Each parent then rests seven days, or five if **that** parent wears the `sheriff_hat` with a running boost at the moment of breeding. The rest is fixed then: it does not change when the boost ends or the hat comes off, and a hat put on later does not shorten it.
- `cooldown_until` in the reply is that of the frog that sent the request. The partner sees its own at its next check-in.
- `ruleset_version` is the version the player saw. Repeating a `request_id` returns the same child.
- The child goes into the post queue by itself.

### Send again

`/v1/resend` puts an unconfirmed child back into the post queue. Either parent may ask while it has the same owner as the child. Asking twice gives one blank if the post has not been there in between. Once the child is confirmed the answer is `ALREADY_DELIVERED`.

### Gifts

| `kind` | `item_code` | Trust | Effect |
| --- | --- | --- | --- |
| `food` | `fruit_fly`, `cricket`, `worm`, `moth`, `soup` | Counts | Fills him up. A bug code is a meal from the bowl, fed by hand. `soup` heals at once |
| `treat` | `fruit_fly`, `cricket`, `worm`, `moth` | Counts | Only trust: a caught bug. Does not fill him up, does not heal |
| `meal` | `fruit_fly`, `cricket`, `worm`, `moth` | Never counts, `reason` is empty | Fills him up: the bowl feeds him |
| `wear` | `strawberry_hat`, `garden_hat`, `ducky_hat`, `wizard_hat`, `sheriff_hat`, `propeller_cap` | Counts | Goes into the wardrobe and he wears it |

Any other code is a `BAD_REQUEST`.

- Three gifts count per UTC day and add one trust each. With a running `wizard_hat` boost it is four. The limit is that of what he wears after the gift. After that `counted` is false and `reason` is `DAILY_LIMIT`, but food still fills or heals him and clothes are still his.
- `HAVE_IT`: he owns this thing, and it has no boost or its boost still runs. Nothing changes. **The item must stay with the player.** The same goes for a `treat` with `DAILY_LIMIT`, because a treat only gives trust. After every other success the item is used up.
- A second copy after the boost has ended starts seven new days.
- **Healing without soup:** `food` or `meal` on two different UTC days while he is sick. Treats do not help.
- Trust levels start at 0, 3, 10, 25 and 50 points. Trust never falls, except that a new owner starts at 3, or lower if it was lower.
- Hunger falls from 100 to 0 in 72 hours, or 120 with a running `ducky_hat` boost. Sickness follows after 48 more hours at 0 (80 with that boost). At most two hours count between two signed requests, and none in the bubble.
- Repeating a `request_id` returns the same `counted` and `reason` with the current values, and changes nothing.
- The script must not offer gifts to a frog in stage `jelly`. The server does not refuse them.

### Clothes and boosts

- `/v1/wear` changes to something in the wardrobe, otherwise `NOT_IN_WARDROBE`. The first change of a UTC day into something else counts as a gift, within the daily limit. Taking off, and putting on what he already wears, never count.
- Each thing has its own seven days, which start when he first wears it. **They run on while he wears something else,** so swapping never saves or adds time. A boost works only while its thing is worn, so there is one at a time.
- `propeller_cap` has a boost time too. Its effect is only in the script.
- Clothes and boost times stay with the frog when he changes hands.

### Letting go

`/v1/release` works for every frog that is not frozen, also for the last partner. The script must ask twice, and should say so if he is the only boy or girl. Afterwards every request except a repeat with the same `request_id` gets `INSTANCE_REVOKED`.

- Babies that are still pending are not affected: a blank claims them, and the post can send again.
- It does not give back a weekly catch, and a starter is not replaced.
- Only an operator can bring him back, with `redeliver`. That is for frogs released by a thief.

## Stages

| Stage | Days since `born_at` |
| --- | --- |
| `jelly` | 0 to 2 |
| `baby` | 2 to 5 |
| `kid` | 5 to 7 |
| `adult` | 7 on |

A wild frog's `born_at` is the time of the catch, so he starts as `jelly`. Starters and founders arrive as adults. Time spent waiting as pending counts.

The server's `TIME_SCALE` (1 in production) multiplies these days and the days of rest between breeds. It does not change hunger, boosts, the gift day, the catch week or token lifetimes. Scripts must use `next_stage_at`, `matures_at` and `cooldown_until`, and never count days themselves.

## Spot, claw machine, shop and post routes

A frog spot, a claw machine, a coin shop and a frog post have the same kind of identity: `spot_id` and `spot_key`. An operator makes a token for each with `/v1/admin/spot`, and the object sends it to `/v1/spot/bind`. Give every object its own.

| Route | Send, besides the signed fields | Receive |
| --- | --- | --- |
| `/v1/spot/bind` | Only `bind_token` and `region`, unsigned | `spot_id`, `spot_key` |
| `/v1/spot/quota` | `avatar_id` | `frogs_left` (this week), `bugs_left`, `coins_left` (coin **catches** left today, not coins), `coins` (saved), `resets_at`, `pending` |
| `/v1/spot/catch` | `avatar_id`, `request_id`, `frogs` (true, or false if the account is too young) | `got`, `frogs_left`, `bugs_left`, `coins_left`, and by `got`: `frog`: `animal_id`, `name`, `sex`, `stage`, `look`. `bug`: `kind` (`treat`), `item_code`. `coin`: `coins` (saved, this one included) |
| `/v1/claw/play` | `avatar_id`, `request_id`, `hit` (true or false) | `kind`, `item_code`, `coins` (what is left) |
| `/v1/shop/quota` | `avatar_id` | `coins` (saved), `free_home` (true if the next home costs 0), `prices`: every `item_code` with its price for this avatar now |
| `/v1/shop/buy` | `avatar_id`, `request_id`, `item_code` | `kind`, `item_code`, `coins` (what is left) |
| `/v1/post/next` | Optional `sent`: JSON list of up to 5 `animal_id` | `waiting`: list of up to 5 objects with `avatar_id`, `animal_id` |
| `/v1/post/resend` | `avatar_id` | `queued`: how many of this avatar's frogs are now in the queue, 0 to 5 |

Each may be re-rezzed. It stops working for any owner other than the one it was made for.

### Catching

- Call it once for each pull that the player tapped in time. A miss needs no call. Every call gives something, until nothing is left.
- **What bites** is drawn from what this avatar still has left over all spots: 2 frogs a week, 3 bugs and 3 coin catches a UTC day. Each remaining thing is equally likely, so whoever plays on gets all of it.
- The week starts on Monday at 00:00 UTC, the day at 00:00 UTC.
- **The first two frogs ever are the starters,** a boy and a girl in random order. As long as an avatar has not caught both, a frog always comes before bugs and coins. Only the sex is fixed: a starter's genes are drawn like a founder's, so he can carry every allele. Later frogs are wild and carry common alleles only.
- **No frog bites** while `pending` is 2 or more, or if `frogs` is false. Bugs and coins still do, and the frogs stay in `frogs_left`. Starters then simply come later.
- A coin catch brings **5 coins**, so 15 a day.
- The server cannot see the age of an account. The spot checks the 30 days with `DATA_BORN` and sends `frogs`. It must be `true` or `false`; leaving it out is a `BAD_REQUEST`.
- `CATCH_LIMIT` means that nothing can bite now. It carries `resets_at`, `frogs_left` and `pending`. If `frogs_left` is above 0 and `pending` is 2 or more, say "Wake up your frogs first".
- `resets_at`, here and in the quota, is the next 00:00 UTC, when bugs and coins start again. If that is a Monday, so do the frogs.
- `pending` counts the **caught** frogs of this avatar that still wait for a blank, or whose blank has not confirmed yet. Babies and founders do not count.
- `item_code` of a bug is `fruit_fly`, `cricket` or `worm` (30% each) or `moth` (10%). Pass `kind` and `item_code` on to `/v1/gift` unchanged.
- Repeating a `request_id` returns the same catch with the current numbers, whatever `frogs` says now. Hand over the blank or item once per `request_id`. The same `request_id` with another avatar gets `REQUEST_ID_REUSED`.
- There is no limit on how many frogs an avatar owns. The homes limit that in-world, and the server does not know them.
- **With `SPOTS_ENABLED` not `true`,** `/v1/spot/quota` and `/v1/spot/catch` answer 404 `NOT_FOUND` like unknown routes. Everything else goes on, the post, the claw machine and the shop included.

### Coins

- Coins are one number per avatar on each grid. A coin catch adds 5. A claw game takes 5, and the shop takes the price. **Nothing else changes them:** no route adds, sells or moves coins, not even for operators. They do not run out and never go below 0.
- Too few coins: `NO_COINS` with `coins` and `price`. Nothing is taken.
- Claw machine and shop ask `/v1/shop/quota` for the saved coins. It works for both, also when catching is switched off.
- **`request_id`:** store it before sending, and hand over the thing once per `request_id`. Repeating it gives the same result and takes no more coins; `coins` is then the current balance. The same `request_id` with another avatar, or in the shop with another `item_code`, gets `REQUEST_ID_REUSED`.

### The claw machine

- One game costs 5 coins. Call `/v1/claw/play` once, when the game is decided: `hit` = true if the claw hit in one of the three tries, false after the third miss. A repeat gives the same prize, whatever `hit` says now.
- **Prizes of a hit:**

| Chance | `kind` | `item_code` |
| --- | --- | --- |
| 50% | `treat` | `fruit_fly`, `cricket` or `worm` (30% each) or `moth` (10%) |
| 15% | `food` | `soup` |
| 33% | `wear` | `strawberry_hat` or `garden_hat`: the one this avatar has not won yet. If both are won, `kind` is `coins`, `item_code` is `""` and the 5 coins are back in `coins` |
| 2% | `wear` | `ducky_hat`, `wizard_hat`, `sheriff_hat` or `propeller_cap` |

- `hit` = false always gives a bug.
- An avatar's **first game ever** gives the strawberry or garden hat, hit or not.
- Only hats won at a claw machine count as won, not hats from the shop.

### The coin shop

| `item_code` | `kind` | Coins |
| --- | --- | ---: |
| `home` | `home` | 0 for the first one, then 300 |
| `jar_cricket`, `jar_worm` | `jar` | 20 |
| `soup` | `food` | 10 |
| `strawberry_hat`, `garden_hat` | `wear` | 20 |
| `ducky_hat`, `wizard_hat`, `sheriff_hat`, `propeller_cap` | `wear` | 50 |

- Any other code is a `BAD_REQUEST` with `field` = `item_code`.
- Show the prices from `/v1/shop/quota`, so that they never differ from what is taken. Its `home` price is 0 or 300 for this avatar.
- The first home is free once per avatar, over all shops. For an avatar who lost it, an operator can allow one more with `/v1/admin/free-home`; `free_home` is then true again until it is taken. If handing it over failed, send the same `request_id` again and hand over once more; a new `request_id` costs 300.
- **Lost worm stick:** no server call. The shop hands out a new one if `free_home` is false. If it is true, the avatar takes the free home, which has a stick.
- Jars are for the home. `/v1/gift` does not know them. `food` and `wear` go to `/v1/gift` unchanged.

### The post

- Ask every 30 seconds. Give each `avatar_id` in `waiting` one blank, then put the `animal_id` into `sent` in the next call. Leave `sent` out if there is nothing to confirm.
- A frog listed is not listed again for 5 minutes. If it was not confirmed by then, it comes back. So a lost reply costs five minutes, and two posts do not give two blanks.
- Unknown or outdated IDs in `sent` are ignored.
- Newborns enter the queue by themselves. Caught frogs do not: the spot hands over their blank. If that fails, "Send again" at the post helps.
- `/v1/post/resend` is that "Send again": send the UUID of the avatar who touched the post, never one typed in.
- An extra blank does no harm. Without a pending frog it stays asleep.

## Public routes

These are `GET` and need no signature. Without an `X-SecondLife-Shard` header they answer for `Production`.

- `/health` answers `{"ok":true}` when the server and its database work.
- `/v1/founders` lists every released founder batch with `batch`, `approval`, `released_at`, `founder_count`, `sex_counts` and exact `allele_counts`.

## Decisions about cheating and bad luck

| Case | Answer |
| --- | --- |
| Forged owner header | Every claim is signed with the blank key and covers the owner. Without the key: `UNAUTHENTICATED` |
| Leaked blank key | Somebody can take frogs that wait for another avatar. Change the key, then `redeliver`. A frog with an operator token cannot be taken this way |
| Copied starter | The lease freezes copies, as for every frog. Two copies never earn trust or breed twice |
| Spare accounts | A frog who changes owner falls to 3 points and has to be tamed again before he can breed. There is no other rule against them |
| Seller keeps a copy and lets it go | An operator brings the frog back with `redeliver` |
| Boost collecting | Each boost runs by the calendar, one works at a time, and the rest is fixed when they breed |
| Two games or purchases at once with coins for one | One goes through, the other gets `NO_COINS`. The database itself refuses a balance below 0 |
| Lost reply of a catch, game or purchase | The same `request_id` gives the same thing again. Coins are taken once |
| Collecting frogs without waking them | No frog bites while two caught ones wait. What is not caught by Monday is gone |
| Asking for the free home twice at once, or in two shops | The first is free, the second costs 300. The database allows one free home per avatar, plus one for each that an operator allowed |
| Leaked key of a spot, claw machine, shop or post | See "When a key has leaked" below |

## Refusals

| Code | Status | What the script does |
| --- | --- | --- |
| `BAD_REQUEST` | 400 | Script bug. Report `field` and stop |
| `UNAUTHENTICATED` | 401 | The key is no longer valid. Show "needs help" and stop |
| `CLOCK_SKEW` | 401 | Correct the clock from `server_time` and retry once |
| `WRONG_GRID` | 403 | Stop |
| `OWNER_MISMATCH` | 403 | The child, token or spot belongs to someone else. Tell the owner |
| `NOT_FOUND` | 404 | Script bug, or an unknown route. Stop |
| `UNKNOWN_ANIMAL` | 404 | The partner or child does not exist, or is not related. Tell the owner |
| `NOTHING_PENDING` | 404 | No frog is waiting. Stay blank. See `retry_in_s` |
| `ALREADY_DELIVERED` | 409 | The child already lives in another shell. Drop the request |
| `ALREADY_RELEASED` | 409 | Operator route only. The founder batch went to another avatar |
| `EPOCH_AHEAD` | 409 | The server was restored from a backup. Show "needs help" and stop |
| `LEASE_REQUIRED` | 409 | Check in, then retry with the same `request_id` |
| `NOT_QUARANTINED` | 409 | Operator route only |
| `OBJECT_IN_USE` | 409 | This object already holds a frog or spot. Use a blank one |
| `REQUEST_ID_REUSED` | 409 | Forget this `request_id`. Never retry it |
| `STALE_INSTANCE` | 409 | This object has just been replaced. Wait for the next check-in |
| `BIND_TOKEN_INVALID` | 410 | Used, cancelled or expired. Ask the operator |
| `INSTANCE_REVOKED` | 410 | This copy is permanently dead, or he was let go. Show it as inactive and stop |
| `SPOT_INACTIVE` | 410 | An operator switched this spot, claw machine, shop or post off. Stop |
| `NOT_ELIGIBLE` | 422 | Show `reasons` to the owner. Nothing was used up |
| `NOT_TAME` | 422 | The frogs in `animal_ids` are not friends yet. Nothing was used up |
| `PARTNER_NOT_PRESENT` | 422 | Have the partner check in, then retry |
| `CATCH_LIMIT` | 422 | Nothing can bite now. Show `resets_at`, or "Wake up your frogs first" |
| `NO_COINS` | 422 | Not enough: see `coins` and `price`. Nothing was taken |
| `NOT_IN_WARDROBE` | 422 | He does not own this |
| `RELEASE_NOT_ALLOWED` | 422 | Operator route only. See `reason` |
| `FROZEN` | 423 | A second copy is suspected. Show "needs help" and keep the normal check-in interval |
| `CLAIM_LIMIT` | 429 | Too many blanks in one hour. Stay blank until `resets_at` |

`reasons` is always in this order: `RULESET_MISMATCH`, `SELF_PAIR`, `SAME_SEX`, `FROZEN`, `NOT_OWNER`, `IMMATURE`, `ON_COOLDOWN`, `NO_BREEDS_LEFT`.

No refusal is a 5xx, because Second Life blocks a script after five 5xx replies in 60 seconds. A 5xx means a fault: retry it.

## What the frog script must do

**Store** in linkset data, which survives resets, transfers and copying: `animal_id`, `animal_key`, the latest `epoch`, any unanswered `request_id` with its fields, and the last look. The shell must be no-modify for its owner, or the owner can add a script that reads the key.

**Live:**

1. Blank: call `/v1/claim`, or `/v1/bind` if an operator object gives it a token. Write the identity, then check in at once. That check-in completes the delivery.
2. Check in on rez, script reset, owner change and region change, before every breeding, and every `next_check_in_s`.
3. When the returned `epoch` is new, write it first, then check in again. Only then can the object breed, resend, change clothes, accept gifts or be let go.

**One lease per frog.** Each rez moves the lease to the new object and raises the epoch by one. If a replaced object speaks again after 60 seconds, or an object shows an epoch older than one already confirmed, a second copy exists. The frog is frozen until an operator chooses the survivor.

**Retry** after status 499, any 5xx, or a `NULL_KEY` from `llHTTPRequest`. Use the same `request_id` with a new `sent_at` and signature. Wait 30 seconds, then double the wait up to 30 minutes. Never make a new `request_id` because a reply did not arrive. Write a `request_id` to storage before sending it.

## Operator routes

These need `Authorization: Bearer <token>`, and `X-SecondLife-Shard` to name the grid. Each `POST` needs a `reason` of up to 500 characters, which goes into the audit log.

| Route | Body, besides `reason` | Result |
| --- | --- | --- |
| `POST /v1/admin/release-founders` | `batch`, `owner_id` | Mints the whole batch once. The only batch is `pre-alpha`: 20 adults, ten of each sex. Repeating it returns the same frogs |
| `POST /v1/admin/redeliver` | `animal_id`, optional `new_owner_id` | Kills every existing copy and returns a new `bind_token`. Also brings back a frog that was let go |
| `POST /v1/admin/resolve-quarantine` | `animal_id`, `survivor_object_key` | Keeps one in-world object and kills the rest |
| `GET /v1/admin/animals/{id}` | None | The full record for support |
| `POST /v1/admin/spot` | `owner_id`, optional `request_id` | `spot_id`, `bind_token`, `expires_at`, for a spot, claw machine, shop or post. Repeating a `request_id` replaces the token instead of making a second one |
| `POST /v1/admin/free-home` | `avatar_id`, `request_id` | `avatar_id`, `granted`, `free_home`. The next home of this avatar costs 0, once. Never adds coins. If a free home is still open, nothing changes and `granted` is false, so there is never more than one. Repeating a `request_id` returns the same `granted` and never allows a second one; `free_home` is the current state |
| `POST /v1/admin/spot/revoke` | `spot_id` | Switches a spot, claw machine, shop or post off for good. Caught frogs are not affected |

Released founders wait as pending for the avatar in `owner_id`, who can claim them with blanks. To give one to somebody else, use `redeliver` with `new_owner_id`.

No route mints a single frog or chooses its genes.

### When a key has leaked

**The key of a spot, claw machine, shop or post.** Whoever has it can act as that object for any avatar: catch, play and buy with that avatar's coins, or tell the post that blanks were sent. They gain nothing themselves: frogs wait for the avatar, coins cannot be moved, and no item comes out in-world.

1. Switch it off: `POST /v1/admin/spot/revoke` with its `spot_id`. Keep the `spot_id` from the reply that made it. The key is dead at once, and all other objects go on.
2. Take the old object away, and find out how the key got out. Its script must be no-modify, and only the creator may own it.
3. Make a new one: `POST /v1/admin/spot` with a **new** `request_id`, then give the token to a fresh object.
4. Tell players who miss a blank to use "Send again". A used free home can be allowed again with `/v1/admin/free-home`. Spent coins and used catches cannot be given back; there is no tool for that in the pre-alpha.

**A blank key:** put a new key on the server's list, give out blanks with it, remove the old key, then `redeliver` frogs that were taken. **The key of one frog:** `redeliver` him.
