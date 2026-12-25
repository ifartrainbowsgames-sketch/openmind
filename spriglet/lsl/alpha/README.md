# Pre-alpha scripts

For the normal, unrigged mesh frog. The rules are [game-rules-v2.md](../../../docs/spriglet/game-rules-v2.md), the server contract is [cloud/PROTOCOL.md](../../cloud/PROTOCOL.md). **None of this has run in Second Life yet.** There are no keys in the source; the key in the self-test is the published test key.

**Everything is free (D-029).** Coins are a number at the server. No script may deal with L$, and `check_lsl.py` fails if one does.

| Script | Put it in | Job |
| --- | --- | --- |
| `sg.net` | frog, root | The only one that talks to the server. Claims, checks in, gifts, clothes, breeding, letting go, retries |
| `sg.life` | frog, root | Size, movement, the speech bubble's place, his place in a home, partners nearby. The only one that moves links |
| `sg.look` | frog, root | Colors, textures, eyes, clothes, sounds, pop, demo. **All asset IDs are in its ART CONFIG block** |
| `sg.menu` | frog, root | Menus and everything he says |
| `sg.item` | bug, soup, clothes, jar | Looks for the nearest frog or bowl and offers itself |
| `sg.home` | mushroom home, root | Worm stick, two places, bowl, board, door |
| `sg.catch` | frog spot, root | Worm, eyes, catch: frog, bug or coins |
| `sg.stick` | worm stick, root | Draws the cord to the worm in the grass |
| `sg.claw` | claw machine, root | Five coins, three tries, one prize |
| `sg.shop` | Coin shop, root | Homes, food and clothes for coins. The first home and a new worm stick are free |
| `sg.post` | frog post, root | Sends a blank to everybody whose baby is waiting. Operator tokens |

## Build

Do all of this with one avatar, the creator. Every Spriglet object must have the same creator.

### Texture IDs without typing

1. Upload the 23 pictures in `art/alpha/textures` with Bulk Upload. Leave the names as they are.
2. Make a plain box, open Contents, and drag [tools/sg.artkit.lsl](../tools/sg.artkit.lsl) as a script and all 23 textures into it.
3. Touch the box. It tells only you the finished lines, in two or three blocks, and which files are missing or not full permission.
4. Copy each block from the chat over the same lines in the ART CONFIG block of `sg.look`. Leave the `VOICES` and `POP` lines alone. Save.
5. With `cord.png` in the box you also get the line for `sg.stick`. Put these IDs in before you make copies.
6. Delete the box. It never goes to players.

The home, spot, shop, claw machine and gifts have no texture lines in their scripts. Put their pictures on the faces by hand, as their `layout.json` says.

### Frog

1. Upload meshes and textures as [art/alpha/MANIFEST.md](../../art/alpha/MANIFEST.md) says. To try only the scripts, eight plain boxes do as well.
2. Name the links `sg_body`, `sg_eyes`, `sg_arm_l`, `sg_arm_r`, `sg_wear`, `sg_tail`, `sg_young`, `sg_leaf`. Put them close together with rotation zero, forward is +X. Select the body last and link, so that it is the root.
3. Enter the texture UUIDs in the ART CONFIG block of `sg.look`, best with the helper above. `T_SKIN` is `skin.png`, `T_WEAR` is `wear.png`, `T_SPEECH` is `speech.png`, and so on. See-through layers stay hidden while their texture is blank. Without `T_SPEECH` he talks in plain floating words.
4. Set `SERVER` in `sg.net`. Put the four scripts into the root and save them with **Mono**. `sg.life` gives every link its place, size and physics shape.
5. Name it `Spriglet frog` and set the next owner's permissions (below).
6. **Blank key:** touch the blank. Only its creator gets the text box, and only while it has no key. Paste the key, then take the frog into your inventory **at once**: he claims a frog the next time he is put down. The key is in his linkset data and is deleted when he gets a name. This copy is the one for the spot and the post. Never put a frog that already has a name in there.

### Frog spot, claw machine, Coin shop and frog post

1. Set `SERVER` in `sg.catch`, `sg.claw`, `sg.shop` and `sg.post`.
2. Spot: put in one blank frog and four bugs, each an object with `sg.item`, named exactly `Spriglet fruit fly`, `Spriglet cricket`, `Spriglet worm`, `Spriglet moth`. Players see these names in their inventory. Optional links `sg_spot_eyes`, `sg_spot_worm`, `sg_spot_coin`, built where they belong. The script remembers those places at its first start; if you move a link later, delete `spot.eyes` or `spot.worm` from the linkset data. `CROAK` takes a sound.
3. Claw machine: put in the same four bugs, `Spriglet soup`, and the six hats: `Spriglet strawberry hat`, `Spriglet garden hat`, `Spriglet ducky hat`, `Spriglet wizard hat`, `Spriglet sheriff hat`, `Spriglet propeller cap`. The places in its SETTINGS block are from `art/alpha/claw/layout.json`. `sg_claw` moves, `sg_prize` shows the prize.
4. Coin shop: put in the worm stick and one object for each thing: `Spriglet home`, `Spriglet jar cricket`, `Spriglet jar worm`, `Spriglet soup` and the six hats. The name is always "Spriglet" and the item code with spaces. The prices come from the server.
5. Post: only the blank frog. It has no model yet, so use a plain box for the first test.
6. Get a token for each from `/v1/admin/spot`. Touch the spot, the machine or the shop, or choose Connect at the post, and paste it.

### Home

1. Links `sg_door` (pivot at the hinge, built shut) and `sg_bowl` are optional.
2. Put in `sg.home` and the worm stick, an object named exactly `Spriglet worm stick` with `sg.stick`. Its optional link `sg_tip` is where the cord begins.
3. `INSIDE` and `OUTSIDE` in the SETTINGS block are from `art/alpha/home/layout.json`: the floor under his feet, from the middle of the root, and a turn in degrees.

4. **The home for the shop:** a new home has 20 cricket meals in the bowl, once. Whoever gets it from its creator starts with exactly these 20, also if you tried it out before. Later owners, resets and rezzing bring no more.

### Gifts, food and clothes

The object description says what it is: `treat|cricket` for a caught bug, `food|soup`, `wear|ducky_hat`, `jar|cricket|20`. Set the description before you add `sg.item`.

## Permissions

| Object | Next owner |
| --- | --- |
| Blank frog, and every script in it | **No modify, no copy**, transfer. With modify, the owner could add a script that reads the key |
| Bugs in the frog spot | No modify, **no copy** |
| Everything in the claw machine and the Coin shop, homes and jars too | No modify, no copy, **no transfer** |
| Worm stick | Copy, no modify, no transfer |
| Spot, claw machine, Coin shop, post | Stay with the creator. What is inside must be copyable for the creator |

The machine and the shop say at every start which object is missing or has the wrong permission. If one is missing when the server has already answered, the player gets it as soon as you put it in.

Objects must not be deeded or set to a group. A group-owned frog sends nothing.

## Places in a home

- The home speaks every minute and is heard within 20 m. A grown-up without a place asks for one, gets it if one of the two is free, and remembers it. Both sides store it, so resets and rezzing keep it.
- He takes a place in another home only when his own has been silent for 200 seconds, or 10 seconds after he was put down.
- Shy or Curious: he goes in once after he was put down. At Friend he comes out once. If his owner drags him, he stays there until he is put down again.
- "Make room" works 7 days after he moved in (`STAY`), also if he was let go, given away or moved. The time is stored. Afterwards he cannot come back for 10 minutes, so another frog can move in.
- Little ones take no place. They eat from any home of their owner within 20 m.
- A sleeping frog without a place **does not check in** every half hour. The server does not know the homes and counts at most two hours of hunger between two requests, so this is what keeps him well.

## Speech bubble

Checked in the viewer's source, not in-world. Hover text starts 0.6 times the link's **local** Z size above its middle, in world direction, whatever the link's rotation. It is drawn in front of the link and grows upward. Its letters keep their size on the screen. So the picture frames the words only when the camera is close, about 3 m; from farther away the words are larger than the picture, but readable.

For the mesh this means: the bubble lies flat in the box of `sg_leaf`, with a small local Z size, and the script stands it up, as `talk` in `layout.json` says. The size is the same at every stage.

## Commands

| Say | Who hears it | Result |
| --- | --- | --- |
| `/7340 selftest` | `sg.life` | Checks both signature vectors: PASS or FAIL |
| `/7340 checkin` | `sg.net` | Checks in now |
| `/7340 demo adult f BC05 PT03 GL02 ducky_hat` | `sg.look`, blank frogs only | Shows a stage, sex, look and clothes without a server. A reset ends it |
| `/7340 rest` | `sg.life` | Stand still at full size. Say it again to go on |

## Messages between the objects

Channel -7340217. Every receiver checks the sender's owner and creator.

| From | Message | To |
| --- | --- | --- |
| Blank | `SG1|BLANK` | Post, which may answer `SG1|TOKEN|<bind_token>` |
| Gift, frog | `SG1|PARTNER?` | Frogs, which answer `SG1|PARTNER|<animal_id>|<sex>|<stage>|<mood>`. The mood is `asleep`, `shy`, `away` (from his home) or `ready` to breed |
| Gift | `SG1|ITEM|<kind>|<item_code>` | Nearest frog |
| Frog | `SG1|TAKEN|<item_code>`: used up. `SG1|KEEP|<item_code>`: he has it already | Gift |
| Frog spot | `SG1|CORD|<key of the worm link>`, or nothing after the last bar to stop | The worn worm stick. It checks only the creator |
| Jar | `SG1|BOWL?` | Houses, which answer `SG1|BOWL` |
| Jar | `SG1|JAR|<item_code>|<meals>` | Nearest house, which answers with TAKEN or KEEP |
| Frog | `SG1|PLACE?` after a start and when he grows up | Houses, which answer `HOME?` at once |
| House | `SG1|HOME?|<home_id>` every minute | Frogs, which answer `SG1|FROG|<animal_id>|<home_id of his place, or empty>|<sg.state>` |
| House | `SG1|PLACE|<home_id>|<inside>|<rotation>|<outside>|<rotation>`, in region coordinates | A grown-up who has or gets a place |
| House | `SG1|FULL|<home_id>`: no place here | A grown-up |
| House | `SG1|MEAL|<item_code>|<meal_id>|<meal or food>` | A frog below 50, or one who asked |
| Frog | `SG1|FEED|<animal_id>`: one meal, by hand | His house, which answers with MEAL or `SG1|EMPTY` |
| Frog | `SG1|GONE|<animal_id>`: he was let go | His house |
| Frog | `SG1|ATE|<meal_id>`: take it out of the bowl. `SG1|KEEP|<meal_id>`: not eaten | House |

The house chooses the `meal_id` and keeps it until the frog answers. The frog uses it as `request_id`. So a lost message or reply neither wastes a meal nor gives a free one.

## Checks without Second Life

```
python spriglet/lsl/tools/check_lsl.py
python spriglet/lsl/tools/check_lsl.py --self-test
ENV/Scripts/python spriglet/lsl/tools/sim_lsl.py [part of a test name]
```

`check_lsl.py` needs the VS Code extension `sekkmer.vscode-lsl-lsp` and node. It checks syntax, types, functions and memory, every message, route, field and refusal code against the documents, and tints, textures, faces, places and sizes against the mesh kit. Run it after every change to the kit. `sim_lsl.py` runs the scripts in a small simulated region with a fake server; its first lines say how to set it up.

### Memory

Free of 65,536 bytes under Mono, as estimated by the extension from the code. It does not count what lists and replies need while running.

| Script | Bytes free |
| --- | ---: |
| `sg.net` | 12,200 |
| `sg.life` | 13,100 |
| `sg.look` | 26,900 |
| `sg.menu` | 10,500 |
| `sg.item` | 53,100 |
| `sg.home` | 23,400 |
| `sg.catch` | 14,900 |
| `sg.post` | 32,800 |
| `sg.claw` | 23,100 |
| `sg.shop` | 26,300 |
| `sg.stick` | 58,000 |

`sg.menu` is nearly full: new words for his owner go into `sg.look`, as the chat lines about trust and babies already do. Measure `sg.net` and `sg.menu` with `llGetFreeMemory()` after a check-in and a gift before adding anything to them.

## In-world checklist

Use the test grid if possible. Stop at the first failure in part 1.

**1. Must work first**

- [ ] All eleven scripts save under Mono without errors.
- [ ] `/7340 selftest` says PASS.
- [ ] With the server address set, a blank claims a waiting frog. This proves that the `X-Spriglet-Signature` header is allowed and that the JSON arrives as signed.
- [ ] A blank with a key, passed to a second avatar, still has the key and claims for that avatar. He gets his name, although he is no-modify.

**2. Look and movement, without a server**

- [ ] `/7340 demo jelly m`, `baby`, `kid`, `adult`: the right parts, sizes 46, 60, 78 and 100%, adult girls 94%.
- [ ] Hidden faces are really gone, also those with alpha mode None. Nothing flickers between belly, pattern, glitter and bubble.
- [ ] All `EC`, `PU`, `ES`, `FT` and all six clothes. No hat cuts into the eyes.
- [ ] Touch him as another avatar: both arms rise the right way.
- [ ] He hops on flat ground, not off an edge or through a wall. Drag him while he moves: he stays where you put him. The size does not drift after resets.
- [ ] Specks at every stage: the land impact goes down and nothing shows through.

**3. The first week, with the server**

- [ ] Coin shop: the first home is free and arrives once, its bowl says 20 meals. The second costs coins. After the first there is a free worm stick in the menu.
- [ ] Reset the shop right after a choice: one object, not two and not none.
- [ ] Touch the home, Worm stick. Without it the spot says that you need one. With it on, you can catch, also as a second avatar.
- [ ] **The cord:** it runs from the tip of the stick to the worm, seen by you and by somebody else, while you turn and walk. It follows the pull and ends after the turn. The viewer's source looks a target up by its key without asking for a root, but how a ribbon from an attachment looks was not checked. A ribbon is flat: if it cannot be seen from the side, turn `sg_tip`. If it is missing, try the worm as its own root object.
- [ ] The worm flies in, the eyes come up where you can see them, and a tap in time works with your connection. Too early and too late cost nothing.
- [ ] A frog, a bug and a coin each show or arrive. Afterwards the spot says when to come back.
- [ ] An account younger than 30 days gets bugs and coins only.
- [ ] Claw machine: the claw glides evenly, a touch lowers it where you see it, also with a slow connection (`HIT`, `ROUND`). Three misses give a bug. Coins go down by 5 once. The prize hangs on the claw, then lies in the tray.
- [ ] Reset the machine right after a hit: one prize, not two and not none.
- [ ] Put him near the home: he goes to his place **inside, on the floor, looking out**. Correct `INSIDE` and `OUTSIDE`.
- [ ] Reset him, reset the home, take and rez both: same place, no jump.
- [ ] Two homes side by side: each frog takes one place, not one in both.
- [ ] The first time he is awake he tells you in chat how to win his trust, once. With the tenth gift he says that he is your friend now.
- [ ] A third grown-up sleeps with closed eyes and says that he needs a home.
- [ ] Jar near the bowl, Feed: one meal less, he talks, the words stand above him and fit the bubble at 3 m. Look at it from all sides, with a hat, and as a baby.
- [ ] At Friend he comes out, stands in front of the door and hops.
- [ ] Two friends breed. The bubble arrives by the post. Set `TIME_SCALE` small and watch the pop.
- [ ] The same hat twice, and a treat as fourth gift: both stay with you and say why.
- [ ] Make room is not offered before day 7.
- [ ] Let go: second question, last hops, gone.
- [ ] Stop the server during a claim, a gift and a breed: everything goes on when it is back, once.
- [ ] Give him to a second avatar: asleep until there is a home, and shy again.
- [ ] Region restart: he keeps his place.

**4. Cost**

- [ ] Script time, memory and land impact of the adult: at rest, with somebody near, with a hat, while talking.
