# Pre-alpha specification

> Catching, food, clothes, home, bubbles, links and delivery are replaced by [game-rules-v2.md](game-rules-v2.md) (D-026).

Shared contract for everyone building the pre-alpha. Date: 2026-12-24. Where older documents disagree, this file wins for the pre-alpha. Items marked *(guess)* are starting values.

## Scope

A normal (unrigged) mesh frog moved by scripts, a jelly bubble instead of an egg, ten genes, gifts and trust, and a Cloudflare server that decides everything of value. No animesh in the first test; the animesh frog for the time in the house (D-025) comes after it. Nothing is deployed, committed or uploaded without the Product Owner.

## Genes: ruleset `2.0.0-alpha.1`

- Registry: `spriglet/contracts/genetics/alleles.v2-alpha.json`. Ten genes: BC, BL, PT, ES, EC, PU, FT, TL, GL, VO. List order is dominance, most dominant first.
- Two alleles per gene. Each parent passes one, 50/50. Complete dominance. No mutation.
- Founder draws use `seed + ":F:" + gene + ":" + copy`, wild draws `seed + ":W:" + gene + ":" + copy`, as in `genetics.ts`.
- Randomness: a 32-byte hex `seed` stored per birth. For parent `A` or `B` and gene `G`: `bit = sha256(seed + ":" + parent + ":" + G)[0] & 1` picks allele 0 or 1. `sex = sha256(seed + ":SEX")[0] & 1`, 0 = `m`, 1 = `f`.
- Breeding needs one `m` and one `f`, both adult, same owner, both present. Three breeds for life, seven days of rest. Related pairs are allowed.
- Founders: equal numbers of each sex; allele copies split as evenly as possible within each gene and sex. The pre-alpha batch is 20 (10 of each).
- **Wild frogs** (from the pond) only carry the most dominant half of each gene's alleles (rounded up), except GL, which is always `GL01`. They have **one** breed for life *(guess)*. This keeps bred and founder looks special.

## Life stages

The server derives the stage from `born_at`; the script only shows it. Days are multiplied by `TIME_SCALE` (1 in production; the test setup may use 0.01).

| Stage | Days | Shows |
| --- | --- | --- |
| `jelly` | 0 to 2 *(guess)* | 46% size. Sleeping in a jelly bubble on a lily leaf. Body color, glittering tail |
| `baby` | 2 to 5 | 60% size. The bubble pops and the finished baby frog sits on the lily leaf: eyes, feet, arms, pattern, small glitter tail |
| `kid` | 5 to 7 | 78% size. Adult tail replaces the glitter tail |
| `adult` | 7 on | 100%, girls 94% |

There are no steps between bubble and baby: the owner receives the baby when he is finished. The young one has a shiny glitter tail in his own body color, only lighter toward the tips, that grows out of his body without a visible seam. Gene GL02 to GL04 adds gold, pearl or rainbow sparkle to the skin. There is no water bowl; he lives on the leaf. Wild frogs arrive as `baby`: `born_at` = catch time minus 2 days.

## Care, trust and gifts

- Gifts: kind `food` or `wear`, with an `item_code` such as `berry`, `cricket`, `soup`, `strawberry_hat`. Three gifts per UTC day count. The same `wear` code counts once per day. Food is always used up; a wearable that did not count is kept.
- Trust: 0 shy, 3 curious, 10 friend, 25 best friend, 50 family. Never falls. A new owner starts at 3 (or lower if it was lower).
- `hunger` 0 to 100: full after food, drops to 0 in 72 hours *(guess)*. Hungry below 30. Sick at 0 for more than 48 hours; `soup` heals. He never dies. Hunger pauses when he has not checked in for more than two hours.

## Pond (parked, not in the pre-alpha, D-024)

The server keeps the pond routes switched off with `PONDS_ENABLED=false`. The script is in `spriglet/lsl/parked/`.

- An avatar can catch **two frogs per week**. The week starts Monday 00:00 UTC. A miss costs nothing. Catching and nets are always free: no payment may lead to a random frog.
- Play: touch the pond, choose Throw net, two eyes pop up somewhere for a moment, touch the pond while they are up. Three tries per cast. The pond judges the timing; the server judges the quota.
- Ponds belong to the creator or operators, are no-modify, and carry their own key.

## Server interface

Cloudflare Worker plus one SQLite Durable Object per grid (named by `X-SecondLife-Shard`: `Production` or `Testing`). Code: `spriglet/cloud/`. Keep every rule in `spriglet/docs/PROTOCOL.md` (sizes, headers, signature `SPRIGLET1`, leases, epochs, refusal codes, retry, delivery), with the changes below. Object routes use POST.

| Route | Send, besides the signed fields | Receive |
| --- | --- | --- |
| `/v1/bind` | `bind_token`, `region` | state plus `animal_key` |
| `/v1/check-in` | nothing | state |
| `/v1/breed` | `partner_id`, `request_id`, `ruleset_version` | `child_id`, `child_name`, `child_sex`, `child_look`, `cooldown_until` |
| `/v1/delivery` | `child_id` | `animal_id`, `bind_token`, `expires_at` |
| `/v1/gift` | `request_id`, `kind`, `item_code` | `counted` (bool), `reason` (`DAILY_LIMIT`, `SAME_WEAR` or empty), `trust`, `trust_level`, `hunger`, `sick` |
| `/v1/pond/bind` | `bind_token`, `region` (unsigned) | `pond_id`, `pond_key` |
| `/v1/pond/quota` | `avatar_id` | `left`, `resets_at`, `pending` (count of caught frogs not delivered) |
| `/v1/pond/catch` | `avatar_id`, `request_id` | `animal_id`, `name`, `sex`, `look`, `left` |
| `/v1/pond/deliver` | `avatar_id` | `animal_id`, `bind_token`, `expires_at` for the oldest pending frog |

Pond bodies use `pond_id` instead of `animal_id` and have no `epoch`; they are signed the same way with `pond_key`. New refusals: `SAME_SEX` (in `reasons`, after `SELF_PAIR`), `CATCH_LIMIT` (422, with `resets_at`), `NOTHING_PENDING` (404), `POND_INACTIVE` (410).

State adds to the v1 fields: `sex`, `stage`, `born_at`, `next_stage_at` (0 for adults), `trust`, `trust_level` (0 to 4), `hunger`, `sick`, `origin` (`founder`, `bred`, `wild`). `look` maps gene to allele ID, for example `{"BC":"BC03"}`.

Admin routes keep `Authorization: Bearer`, plus `POST /v1/admin/pond` (`owner_id`, `reason`; returns a one-time `bind_token`) and `POST /v1/admin/pond/revoke`. Public: `GET /v1/founders`, `GET /health`.

### Genetics module, used by the server

`spriglet/cloud/src/genetics.ts` is pure TypeScript using `node:crypto`:

```ts
export type Genotype = Record<string, [string, string]>;
export type Look = Record<string, string>;
export type Sex = "m" | "f";
export const RULESET_VERSION: string;
export const LOCI: readonly string[];
export function look(g: Genotype): Look;
export function inherit(a: Genotype, b: Genotype, seed: string): { genotype: Genotype; sex: Sex };
export function founders(count: number, seed: string): { genotype: Genotype; sex: Sex }[];
export function wild(seed: string): { genotype: Genotype; sex: Sex };
```

## Objects and links

Scripts find links by name. Textures and tints are set per face, so colors need no extra uploads.

| Link name | Faces |
| --- | --- |
| `sg_body` (root) | 0 skin (tinted by BC), 1 belly (tinted by BL), 2 pattern shell (texture by PT, tinted), 3 outline |
| `sg_eyes` | 0 round, 1 oval, 2 teardrop. Texture sheet by EC and PU, 8 x 4 frames for blinking |
| `sg_arm_l`, `sg_arm_r` | 0 skin, 1 outline |
| `sg_feet` | 0 round, 1 webbed, 2 sticky |
| `sg_tail` | 0 leaf, 1 heart-leaf, 2 sprout, 3 flower, 4 shell, 5 star |
| `sg_young` | 0 glitter tail (tinted by BC), 1 glitter tail outline, 2 jelly bubble. Bubble only for `jelly`, tail for `jelly` and `baby` |
| `sg_leaf` | 0 lily leaf. Shown for `jelly` and `baby` |

Extra faces from the mesh kit: `sg_body` 4 glitter; `sg_eyes` 3 to 5 eyelids (round, oval, teardrop); `sg_young` 3 tail sparkle, 4 tail collar. `spriglet/art/alpha/look_table.json` is the source for textures, tints, alpha modes, eye cells and eyelid frames; the scripts follow it.

The bubble stage uses the same body and eyes, eyes closed; feet and arms appear at `baby`, the adult tail at `kid`. Approved look: `spriglet/art/renders/22_baby.png`, source `spriglet/art/tools/preview_tadpole.py`. Pivots of arms, feet and tail sit at the joint. Land impact target: 5 for the adult, measured in world later. From `kid` on, `sg.life` shrinks the hidden `sg_young` and `sg_leaf` to 0.01 m inside the body, because a hidden mesh costs land impact by its size.

## Scripts: `spriglet/lsl/alpha/`

| File | In | Job |
| --- | --- | --- |
| `sg.net.lsl` | frog | Signing, bind, check-in, breed, delivery, gift, retry, storage |
| `sg.life.lsl` | frog | Size and movement |
| `sg.look.lsl` | frog | Colors, eyes, sparkle, sounds, asset IDs |
| `sg.menu.lsl` | frog | Touch menu, name tag, messages to the home |
| `sg.item.lsl` | gift | Offers itself to a frog of the same owner, dies when accepted |
| `sg.home.lsl` | mushroom home | Door by trust level, speech bubble |
| `sg.dispense.lsl` | dispenser | Hands out blank frogs; operator can enter a bind token |

Private channel: `SG_CH = -7340217`. Messages are pipe-separated, first field a verb: `SG1|BLANK` (blank frog, region say), `SG1|TOKEN|<token>`, `SG1|ITEM|<kind>|<item_code>`, `SG1|TAKEN|<item_code>`, `SG1|KEEP|<item_code>` (a wearable that did not count is not used up), `SG1|MOOD|<trust_level>|<mood>`, `SG1|SAY|<line_id>|<text>`, `SG1|PARTNER?`, `SG1|PARTNER|<animal_id>|<sex>|<stage>`. A receiver checks that the sender has the same owner (ponds and dispensers: same creator as the frog) and that gifts have the same creator.
