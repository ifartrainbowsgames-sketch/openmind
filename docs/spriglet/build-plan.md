# Spriglet build plan

Status: partly replaced on 2026-12-24 by D-022 and [pre-alpha-spec.md](pre-alpha-spec.md): normal mesh instead of animesh, tadpole instead of egg, ten genes, pond. The Cloudflare design and the Product Owner's tasks still apply. Written 2026-12-24 from four specialist plans (3D, server, scripts, genetics). Nothing here has been tested in Second Life. "Guess" marks a number we have not measured.

## The whole system

```mermaid
flowchart LR
  Pet["Frog (animesh)<br/>looks, moods, walking"] <-->|signed messages| Server["Cloudflare server<br/>genes, births, trust, ownership"]
  Home["Mushroom home<br/>door, bubble, nest"] <--> Pet
  Gifts["Food and clothes"] --> Pet
  Dispenser["Egg dispenser"] --> Pet
  Server --> Page["Public page<br/>looks and family tree"]
```

The server decides everything that has value: genes, sex, births, trust and who owns whom. The frog only shows it. A copied or hacked frog cannot breed.

## Decisions needed before building

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | Animesh costs about 21 land impact per frog (guess), against about 4 without. About 5 frogs fit on a 512 m² parcel (117 land impact) | Accept, because only animesh moves arms and squashes softly. Cancel if the first test shows more than 25 |
| 2 | Frogs without a partner: with only your own frogs, 92% of simulated owners have a frog without a mate after 4 weeks | Add a partner board and make trading easy |
| 3 | Breeding slows down. With 3 eggs each and half of them used, the population stops near 3.4 times the founders | Keep 3 at launch, watch real numbers, release new founders under D-009 |
| 4 | How the first 600 are sold | 300 boy and girl pairs. All looks are shown and the buyer chooses |
| 5 | Related frogs | Allowed, with a note before breeding |

## Conflicts between the specialist plans, settled

| Topic | Decision |
| --- | --- |
| Growing up | Object scale does not change an animesh skeleton. First choice: a rig in which animations set the size of every part. Fallback: separate baby and adult meshes. The first test decides |
| Clothes | The frog stays no-modify, so nobody can take him apart or add scripts. That rules out linking clothes on demand. Launch with 3 hats built in, about 1 land impact each (guess). Costumes come second: he moves into a costumed body through the server's existing redelivery. This needs its own test |
| Hunger and love | Stored on the server and paused while he is in inventory or the server is down |
| Clothes ownership | Per frog, because he received the gift. They travel with him when he is sold |
| Eye shape | Painted in the texture instead of modeled, which saves triangles. Needs a look approval |
| Protocol | Change version 1 directly. No object has shipped |

## 1. Frog

- One skeleton of 32 joints. Each part hangs in a small cage of four joints, so animations can move, squash and scale it.
- One invisible root, two rigged meshes, one egg. About 4,050 triangles for the naked adult.
- 14 animations: breathe, look around, sleep, sick, lonely, hungry, shy peek, hop, baby wobble, eat, happy, nuzzle, scared, hatch. Up to 5 sizes each, so up to 70 files and about L$700 in upload fees (guess).
- Upload as Collada from our own writer. Rigged GLB upload exists, but its release notes list a problem with joint positions.

Land impact = 15 + 1.5 per 1,000 charged triangles. 4,050 triangles give 21.1.

## 2. Cloudflare server

- One Worker with one Durable Object per grid, using its built-in SQLite. One writer at a time means a birth cannot happen twice.
- Why not D1: it has no interactive transactions, and breeding must read, decide and write as one step. Why not hosted Postgres: more code survives, but it costs about $20 more a month and adds a second vendor.
- The backend's rules and test scenarios are ported. Baseline before the port: 193 tests pass, 7 are skipped.
- Cost: about $5 a month for 600 frogs and about $8 for 10,000, plus a domain. Assumes one check-in every 30 minutes with every frog in world.
- New: sex, egg to adult stages, gifts and trust, hunger, clothes, public page. The page never shows owners or locations.
- Operator login through Cloudflare Access. Secrets live in Cloudflare, never in files.

## 3. Random traits

- Six genes: body, pattern, eye shape, eye color, feet, tail. Each parent passes on one of its two versions, 50/50. Boy or girl is also 50/50.
- The server draws from a stored secret seed, so every birth can be checked later and never redrawn.
- In 56 of 100 eggs from random founders, the baby shows something neither parent shows.
- New ruleset 2.0.0. Version 1 files stay unchanged.
- The simulation ran 101 times per case. How many breeds owners really use is an assumption, not data.

## 4. Scripts

| Object | Scripts | Job |
| --- | --- | --- |
| Frog | `sg.net`, `sg.life` | Server messages; looks, moods, walking, menus |
| Mushroom home | `sg.home` | Door, bubble, nest |
| Gift item | `sg.item` | Offers itself, disappears when accepted |
| Dispenser | `sg.dispense` | Hands out blank eggs |

- Bubble: ready-drawn textures on a bubble, only after a counted gift.
- If the server is down he keeps living and walking. Gifts are not used up, and breeding waits.
- Sold as no-copy, no-modify, transfer.

## Build order

| Step | Build | Done when | Who |
| --- | --- | --- | --- |
| 1 | Small animesh test: one blob, two animations, one hat | Half size works, land impact is recorded, face hiding works | Claude builds, Product Owner uploads to the beta grid |
| 2 | Small server test: one message from Second Life to Cloudflare | Certificate accepted, signatures match | Claude builds, Product Owner logs in to Cloudflare |
| 3 | Rules 2.0.0 with sex and feet, simulation, founder pairs | All fixtures pass, exactly 300 boys and 300 girls | Claude |
| 4 | Server port to Cloudflare | Old scenarios pass; 20 parallel breeds give one child | Claude |
| 5 | Eggs, stages, gifts, trust, hunger | 4th gift of a day does not count; a retry counts once | Claude |
| 6 | Real frog: rig, meshes, textures, animations | Matches the approved pictures; at most 22 land impact | Claude, then upload |
| 7 | Frog scripts | Looks, moods and walking survive re-rez and reset | Claude, then test |
| 8 | Home, gifts, bubbles, dispenser | One gift gives one bubble | Claude, then test |
| 9 | Breeding in world | Boy and girl lay an egg, it hatches with the right traits | Both |
| 10 | Clothes, public page, partner board | Everything links to the right frog | Claude, then test |
| 11 | Beta with friends, security review, then main grid | A copied frog is caught; a server restore is practiced | Both |

Steps 3 to 5 do not depend on the animesh test and can start at once.

## What only the Product Owner can do

1. Create a Cloudflare account, turn on two-step login, choose the $5 plan, and add a domain.
2. Run `wrangler login` on this PC.
3. Get access to the Second Life beta grid and upload the test files.
4. Test with a second avatar.
5. Before anything is committed: the repository is public. Decide where Spriglet should live.

## Biggest risks

1. The size trick fails. Then growth needs extra meshes.
2. Second Life refuses Cloudflare's certificate or gets blocked by bot protection. Step 2 shows it early.
3. Land impact is higher than estimated.
4. Owners get stuck without partners.
5. Old frogs in inventories cannot be updated, so the messages between frog and server must be right before the first sale.

## Sources

[Animesh guide](https://wiki.secondlife.com/wiki/Animesh_User_Guide), [Second Life limits](https://wiki.secondlife.com/wiki/Limits), [llHTTPRequest](https://wiki.secondlife.com/wiki/LlHTTPRequest), [viewer 7.2.0 notes](https://releasenotes.secondlife.com/viewer/7.2.0.16729091892.html), [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/), [Durable Objects pricing](https://developers.cloudflare.com/durable-objects/platform/pricing/), [Durable Objects storage](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/), [D1 batch](https://developers.cloudflare.com/d1/worker-api/d1-database/#batch).
