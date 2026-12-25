# Plan: trust, talking, girls, eggs and the family home

**Status:** direction chosen by the Product Owner on 2026-12-24. Items marked *(guess)* are starting values, not tested and not final. Nothing here is built in LSL or the backend yet. The pictures are Blender previews.

Pictures: `spriglet/art/renders/13_family.png`, `14_mushroom_home.png`, `15_eye_moods.png`, `16_trust_steps.png`, `17_who_is_that.png`, `18_traits.png`, `19_wearables.png`, `20_costumes.png`.

> Section 5 (eggs) and section 7 (traits) are replaced by D-022 and [pre-alpha-spec.md](pre-alpha-spec.md).

## 1. Trust

Only gifts raise trust: food, or something funny to wear. Petting raises love, not trust.

| Level | Gifts *(guess)* | What changes |
| --- | --- | --- |
| Shy | 0 | The door is only partly open. He peeks around it with one eye |
| Curious | 3 | The door is open. He squints at you with tight eyelids, like "who is that?". Does not come out |
| Friend | 10 | Comes out for the first time and smiles |
| Best friend | 25 | Secrets and longer stories |
| Family | 50 | Uses your name, own set of lines |

- Three gifts a day count *(guess)*. Family therefore takes at least 17 days.
- Some food is always free from the garden, so trust cannot only be bought.
- The same outfit counts once a day *(guess)*. This stops putting a hat on and off for points.
- Trust never falls while you own him. With a new owner he starts at Curious *(guess)*.
- Trust does not block breeding *(guess)*. Otherwise the tested breeding pace would change.

## 2. Talking

One gift gives one bubble. No gift, no words. When hungry or sick he only shows it with eyes and body.

1. You give food or clothes.
2. His eyes change (section 3).
3. The bubble pops out of the mushroom house. If no house is near, it appears above him.
4. Some lines have two answers. You tap one and he reacts.
5. The bubble fades after about 12 seconds *(guess)*.

First lines. Each pair of answers leads to one reaction.

| Moment | He says | Answers | Then |
| --- | --- | --- | --- |
| Shy | Hmpf. Is that berry for me? | Yes, for you / Maybe... | Put it down. Step back. More. |
| Shy | I am not here. | Who said that? / Okay, bye | The mushroom said it. |
| Curious | I am watching you. Very seriously. | I am nice! / Stare back | You blinked. I win. |
| Any | WAAAH! A big monster is outside! | Hide with me! / I protect you! | Oh. It was a snail. |
| Any | The moon is following me. | Wave at it / Run! | It waved back! |
| Any | I counted my toes. Too many. | Count again / Share them | Now I have even more. |
| Any | Do NOT look behind the house. | Look / Do not look | It was my snack pile. |
| Food | Is there more? Asking for a friend. | Who is it? / No | The friend is my belly. |
| Food | I ate it so fast I forgot it. | Try slowly / Again! | Nope. Forgot again. |
| Food | This berry looked at me first. | It did! / Berries can't look | I won the staring game. |
| Food | My belly says thank you. *blorp* | Blorp! / Excuse you | Blorp means love. |
| Clothes | Am I fancy now? | Very fancy / A bit silly | Fancy AND silly! |
| Clothes | Who is that handsome frog? | It's you! / No idea | I want his hat. |
| Clothes | This hat makes me 3 cm taller. | So tall! / Measure it | I am basically a tree. |
| Clothes | I will never take this off. Ever. | Promise? / And in the bath? | Especially in the bath. |
| Rain | The sky is leaking. Did you do it? | Sorry! / Not me | Do it again! |
| Night | The dark ate my shadow. | We find it / Leave it | It was under me. |
| Morning | I slept so hard I got tired. | Sleep more / Wake up! | Zzz... I am awake. |
| Egg | The egg moved! I did not touch it. | Sure... / Sing to it | I touched it a little. |
| Baby | He has my eyes. I still have mine too. | Magic! / Check again | We both have two! |
| Sick, after soup | I am very brave. Is there more soup? | More soup / So brave! | Braver with soup. |
| Best friend | Secret: I am the big monster. | I knew it! / WAAAH! | Rawr. *hides* |
| Family | If I had one berry, I'd give you half. | Aww! / Which half? | The smaller half. |

Goal for launch: about 60 lines, and no repeat within the last 10.

### How it works in Second Life

- The **mushroom house** carries the bubble, not the Spriglet. This keeps his own land impact low.
- The lines are text drawn over a bubble picture. The two answers open a small menu, for the owner only.
- The house and Spriglet talk on a private channel. The backend decides if a gift counts, so trust cannot be faked by a script.
- Other people nearby can see the bubble. They cannot answer it.

## 3. Five kinds of eyes

All five designs stay, plus a squinting pair for before he trusts you. The shape and color he inherited never change; only the drawing inside changes for a short time.

| Eyes | When | How long *(guess)* |
| --- | --- | --- |
| Anime | Everyday | Normal |
| Starry | Gets clothes or his favourite food | 10 seconds |
| Dreamy | Just ate, or sleepy | 20 seconds |
| Puppy | Hungry or lonely | Until fed or cuddled |
| Squint, tight lids and a straight mouth | Shy and Curious | Until he is a Friend |
| Storybook (wide and round) | Scared or surprised | 6 seconds |

The serious mouth needs its own small face or texture, because the smile is painted on the body today.

To avoid grey flashes, all eye drawings sit on one picture for each eye color, open and closed.

## 4. Boys and girls

| | Boy | Girl |
| --- | --- | --- |
| Extra | None | Small flower |
| Size | 100% | 94% |
| All inherited looks | All | All |

- The backend picks boy or girl at 50/50 when the egg is laid. It is not a gene and does not touch the genetics.
- The first 600 are 300 boys and 300 girls, spread evenly over the looks.
- Boy or girl is always shown before a sale.

## 5. Eggs and babies

| Step | Time | What you see |
| --- | --- | --- |
| Pair | Day 0 | Adult boy and girl, same owner, nuzzle. Always works |
| Egg | Day 0 to 1 | One egg in the nest. The shell shows his body color and pattern |
| Hatching | Start of day 2 | Wobble, cracks, pop. He sits in the broken shell and looks around |
| Baby | Day 2 to 3 | Half size, eyes a bit larger for his face, small tail |
| Kid | Day 4 to 6 | Grows a little every day |
| Adult | Day 7 | Full size, can be a parent |

- Seven days from egg to adult, the same total as today. Three eggs each for life and seven days of rest stay.
- Looks and boy or girl are fixed when the egg is laid and can be read on the egg. No surprise box.
- The egg is safe in inventory and keeps growing. Hatching waits until he is placed in the world.
- The egg still comes from the creator-owned dispenser (D-010). The nest shows it, but never contains a copyable one.

## 6. The home

- **Mushroom house:** a natural hollow mushroom, about 1.5 m wide and 1.1 m high. An adult fits inside and looks out of the opening. A small wooden door on the side of the opening, no windows. The door shows how much he trusts you. The bubble comes from here.
- **He stays inside until he is a Friend.** Without a house, he hides behind a leaf instead *(guess)*.
- **Garden** *(guess)*: fence, glowing lantern, mailbox, flowers, stone path, berry bowl. The snail by the fence is his "big monster". Gifts and new lines can arrive in the mailbox later.
- **Leaf nest:** next to the door, room for one egg.
- **Family:** one house is home for a mom, a dad and one baby *(guess)*.
- The house is a separate object. A Spriglet lives fine without one.

## 7. Traits

The bubbles on his head (the crest gene) are gone (D-018). **Feet** take that place (D-019). The other five genes keep their order. That makes 1,728 looks. Cheeks are not a trait; everybody has the same soft blush. Picture: `18_traits.png`.

- A Spriglet carries two versions of every gene and shows the stronger one. A hidden version can appear in his babies.
- Expected in every 100 of the first Spriglets, if versions are spread evenly and paired at random: 44, 31, 19 and 6 for genes with four versions, 56, 33 and 11 for genes with three.
- These are expected numbers, not promises. Publish the real founder counts, and do not use rarity labels.
- The heart leaf tail was reshaped so it looks like a heart from behind.

### New gene

| Gene | Strongest | Middle | Hidden |
| --- | --- | --- | --- |
| Feet | Round toes | Webbed | Sticky toes |

### Wearables

Gifts, never inherited. Pictures: `19_wearables.png`, `20_costumes.png`. The looks are approved (D-020). He wears one thing or one costume at a time *(guess)*, which keeps his land impact low. The head part that carried the bubbles can carry them.

| Thing | Idea *(guess)* |
| --- | --- |
| Strawberry hat, ducky hat, garden hat | Everyday gifts |
| Propeller cap, bubble tea, sheriff hat | Funny ones with their own bubble lines |
| Little wizard, fancy gentleman | Shows and special days |
| Cozy sweater, snow coat | Winter |
| Little pumpkin, baby dragon, sleepy bunny, busy bee, rainy day | Full costumes for seasons and events |

The themes come from popular frog drawings on Pinterest. The designs are our own; do not copy an artist's drawing. Full costumes cover the body, so they need more triangles than a hat. Measure them before promising them.

## 8. What must change before it is real

| Part | Change |
| --- | --- |
| Rules | New ruleset version: boy or girl, pairing needs one of each, crest gene out, feet in |
| Simulation | Run again. Needing one of each means some owners have no partner, so fewer births are expected |
| Backend | Boy or girl field, egg stage, trust and gift records with the daily limit |
| Art | Girl parts, egg, baby scaling, house and nest, all with a measured land impact |
| LSL | Gift menu, eye moods, house and bubble script |
| Tests | Old tests expect no eggs and any two adults. Update them together with the ruleset |

## 9. Build order

1. Approve the look.
2. Finish the adult and measure him in Second Life.
3. Boys, girls and eggs in the rules, then the simulation.
4. House with trust and bubbles.
5. Egg, nest and baby.
