# Game rules 2: catching, food, clothes and an easy home

Date: 2026-12-24. **This file wins over [pre-alpha-spec.md](pre-alpha-spec.md) and every older document.** What it does not mention stays as it is. Items marked *(guess)* are starting values. Nothing here is deployed.

The aim: a new player understands everything in one minute. **Get a home. Catch with the worm. Win his trust. Make babies.**

**Everything is free. There is no L$ anywhere in this game**, not from us and not for coins (Product Owner, D-029). Where this file says "cost", it means coins that people find in the grass.

The idea, from the Product Owner: it is like an aquarium. First you get the home, then you catch the frogs for it. A wild frog lives inside until he trusts you. Then he comes out, is tame, and can have babies.

## The player's first week

1. Get your free **home** at the **Coin shop** and put it down on land where you may leave things (home and two frogs: about 17 land impact, an estimate). The bowl already has 20 meals. Touch it: it gives you your **worm stick**.
2. Wear the stick and touch a **Frog spot**. The worm flies into the grass on its cord. When something pulls, tap. The first two frogs are a grown-up boy and a grown-up girl.
3. Each frog arrives in the inventory. Put him down near the home. He wakes up and goes inside.
4. He is shy and stays inside. In chat he tells you once how to win his trust. Three gifts a day win his trust. All words appear above him.
5. Day 4: he is your **friend**. He says so, comes out and is tame. When both are tame, choose Breed. A bubble arrives in the inventory.
6. Coins come out of the grass too. Take them to the **claw machine** and win a hat.
7. Two days after breeding: pop, a baby. Five days after that he is grown up and wants a home of his own.

## Fixed answers

| Question | Answer |
| --- | --- |
| Do they die? | Never. Without food he only gets sad, then sick. Food or soup makes it good again |
| How long until he can breed? | When he is grown up **and** your friend. A starter: day 4 with three gifts a day. A bubble: 7 days (2 in the bubble, 5 growing up), and he can become a friend in that time |
| How long between babies? | 7 days |
| How many babies? | 3 in a lifetime. Later wild frogs: 1 |
| What happens after the last baby? | He is a grandpa or she is a grandma. Lives on, still talks and wears clothes |
| How long until he trusts me? | Three gifts a day count for each frog. With all three: Curious on day 1, Friend on day 4, Best friend on day 9, Family on day 17 |
| Does trust block breeding? | Yes. Both parents must be at least Friend. With a new owner he has to become a friend again |
| Can a caught frog have babies? | Yes, also with a new owner, as long as he has babies left |
| Do I need the home? | Yes. No home, no worm stick and no place for a frog |
| How many frogs in a home? | 2 grown-up ones. Little ones stay with their parents until they are grown up |
| Do I need to pay? | No, never. The first home is free. More homes, food and boost clothes cost coins, and coins are found in the grass |

## Catching

- **Worm stick:** a stick with a cord and a worm. No hook: he simply never lets go of a worm. Comes with the home, one per person, not for transfer. The home hands it out from its menu, also again if it is lost. The spot looks whether the avatar wears it. Without it the spot says: "You need a worm stick. It comes with your free home from the Coin shop."
- **Frog spot:** creator-owned patch of grass, `sg.catch`. No pond. Nothing changes the luck of a catch.
- **The game, two touches:** touch the grass, and the worm flies in on its cord. Now and then a croak. After a few seconds two eyes peek out and the cord pulls. Tap in time, and the catch flies out on the cord. Too early or too late: he lets go and hides, try again. A miss costs nothing. No menu and no choice before.
- **What bites:** every pull gives something. The server draws from what this avatar still has left: the frogs of this week, 3 bugs and 3 coin catches a day *(guess)*. Who plays on gets all of it, so luck only decides the order. The first two pulls ever are always the two starters. No frog bites while two **caught** ones are still waiting to be put down (babies do not count), or while the account is too young.
- **Two frogs a week** per avatar over all spots, Monday 00:00 UTC.
- **Starters:** the first two frogs an avatar ever catches are adults, one boy and one girl, order random. They have 3 babies. Their genes are drawn like a founder's, so every look can turn up, also hidden.
- **After that:** a wild frog in a bubble, `born_at` = catch time. Common looks only, as in the spec. 1 baby.
- **Room:** the homes are the limit. There is no separate limit for wild frogs.
- **Bugs and coins** are per person, not per frog. Flies, crickets and worms 30% each, the moth 10%.
- **Spare accounts** each need a home of their own, and a frog who changes owner has to be tamed again. No other rule against them.
- **What to watch:** frogs per active resident. If it runs away, bred frogs go from 3 babies to 2 first. In the [simulation](genetics/pre-alpha-economy.md) ordinary players end with 3 to 7 frogs in 1 to 5 homes; its player behaviour is assumed. This replaces the 10x ceiling.
- An avatar account must be 30 days old *(guess)* to catch frogs. Bugs and coins are for everyone. The spot checks this.
- **Let go:** in the frog's menu, with a second question. He hops away for good. Works for every frog.
- A second home costs coins, so a big family needs time and not money.

## Coins

- One coin catch brings **5 coins**, so 15 a day *(guess)*. A leaf coin with a frog face.
- Coins are only a number at the server for each avatar, no object in the inventory. **They can never be bought, sold, given away or turned into L$.** They do not run out.
- They are for two things: the Coin shop and the claw machine.

### Coin shop

Creator-owned object, `sg.shop`. Touch it, choose, done. Everything it hands out cannot be given to other people and cannot be copied.

| Thing | `item_code` | Coins *(guess)* |
| --- | --- | ---: |
| First home, with 20 meals and the worm stick | `home` | 0 |
| Every further home | `home` | 300 |
| Jar of crickets or worms, 20 meals | `jar_cricket`, `jar_worm` | 20 |
| Worm soup | `soup` | 10 |
| Strawberry hat, garden hat | `strawberry_hat`, `garden_hat` | 20 |
| Propeller cap | `propeller_cap` | 50 |
| Ducky hat | `ducky_hat` | 50 |
| Little wizard, sheriff frog | `wizard_hat`, `sheriff_hat` | 50 |

- **Lost worm stick:** the shop and every home hand out a new one for free, to everybody who has had the first home.
- **Lost first home:** an operator can allow one more free home for that avatar, with a reason in the audit log. Everything else that is lost is lost.

Jars at 20 and homes at 300 come from the [economy simulation](genetics/pre-alpha-economy.md): who plays once a week can feed two frogs, and a second home takes about a month of daily play. The bowl holds up to 200 meals.

### Claw machine

- Creator-owned object, `sg.claw`, stands next to the Frog spots. One game costs 5 coins.
- **The game, two touches:** touch to start, and the claw glides back and forth over the gifts. Touch again, and it goes down. Three tries for each game. Whoever misses three times still gets a bug.
- The script judges the hit. The server takes the coins and picks the gift. Nothing is taken when the server does not answer.
- **Gifts, first guess, written on the machine:** a bug 50%, worm soup 15%, strawberry or garden hat 33%, one of the four boost hats 2%. The first game ever always gives the strawberry or the garden hat. Of these two he gets the one he has not won yet; who has won both gets the 5 coins back instead. Prizes cannot be given to other people.
- Never in the shop or the machine: frogs, L$, more catches, more babies, better looks.
- **Rules of Second Life:** the [wagering policy](https://wiki.secondlife.com/wiki/Linden_Lab_Official:Policy_Regarding_Wagering_in_Second_Life) is about games of chance that somebody pays for and that pay out L$ or something of value. Here nobody pays and nothing pays out. This holds only as long as nothing of ours is sold for L$.

## Getting a frog into the inventory

- Everything that is born or caught waits at the server as **pending** for its owner.
- The spot hands over one blank after a catch. For babies the **Frog post** does it: a creator-owned object with `sg.post` asks the server every 30 seconds who is waiting and gives each one blank with `llGiveInventory`. This works across the grid.
- A blank that is put down **claims** the oldest pending frog of its owner. No parent, spot or token has to be near.
- Lost blank: "Send again" in the parent's menu and at the post. Tokens stay for operators only.

## Food: what frogs really eat

| Code | Name | How |
| --- | --- | --- |
| `fruit_fly` | Fruit flies | Caught |
| `cricket` | Cricket | Caught, or a jar from the Coin shop |
| `worm` | Earthworm | Caught, or a jar from the Coin shop |
| `moth` | Moth | Caught. The favourite: starry reaction |
| `soup` | Worm soup | Coin shop, claw machine. Heals |

Berries are gone. The snail is a friend and never food.

- **Caught bugs are treats:** they win trust but do not fill him up (`treat`). Real food comes from the Coin shop.
- **Bowl:** a jar holds 20 meals. Put it near the home, and the bowl takes it. The bowl feeds the frogs of this home within 20 m when they drop below 50. That is one meal in about 36 hours, so a jar lasts one frog about 30 days. These meals (`meal`) fill him up but do not raise trust.
- **Feed by hand:** in the frog's menu. He takes one meal out of the bowl. It fills him up and counts as a gift (`food`). So trust never depends on luck at the spot.
- **Sick:** soup heals at once. Bowl food on two different days heals too *(guess)*.
- Nobody dies. Without food he is sad, then sick, and waits.

## Clothes

Put it near him, he takes it into his wardrobe and wears it. Change it in his menu. Clothes stay with him, also when he is given away. Getting new clothes, or changing them once a day, counts as one gift.

| Code | Name | How | Boost for 7 days after first wearing it |
| --- | --- | --- | --- |
| `strawberry_hat` | Strawberry hat | Claw machine, Coin shop | None |
| `garden_hat` | Garden hat | Claw machine, Coin shop | None |
| `ducky_hat` | Ducky hat | Coin shop | **Big belly:** full lasts 5 days instead of 3 |
| `wizard_hat` | Little wizard | Coin shop | **Big heart:** 4 gifts a day count instead of 3 |
| `sheriff_hat` | Sheriff frog | Coin shop | **Short rest:** 5 days instead of 7, if worn while breeding |
| `propeller_cap` | Propeller cap | Coin shop | **Jumpy:** hops and wiggles more. Only fun |

- A boost works only while he wears that thing. One at a time. Afterwards the thing stays as a look. A second copy starts 7 new days.
- **Coins never change:** looks, odds, number of babies, number of catches.

## The home

One object, one script `sg.home`. It never talks to the server and never talks to people in bubbles. Like an aquarium: **2 places for grown-up frogs.** More frogs need another home. No copy, no transfer. A new home comes with 20 meals in the bowl.

1. **Worm stick:** hands it out.
2. **Places:** a frog who wakes up near a home of his owner gets a free place and keeps it. The home tells him where it is. "Make room" in the menu frees a place, but only 7 days after that frog moved in; the board says how long. This also holds when he was given away, let go or is simply not there. Without it one home could serve a new pair every day (economy test). One exception: two homes side by side both offer him a place when he wakes up. The one he does not take is free again at once. Little ones (bubble, baby, kid) take none and stay beside the home.
3. **Bowl:** stores meals, feeds its frogs, shows how full it is.
4. **Board:** touch the home and see each frog: name, tummy, trust, gifts left today, can breed or when.
5. **Door:** nearly shut while the frogs are shy. Opens with trust.

| Frog | What he does |
| --- | --- |
| Shy or Curious | Sits inside at his place, looks out, does not hop |
| Friend and more | Comes out by himself, hops around, may go anywhere, is tame |
| Grown up, no place | Falls asleep and says he needs a home. No food, no gifts, no babies, but he stays well |

- Breed needs both parents grown up, Friend or more, and with a place in a home nearby. The server checks trust. The frogs check the home.
- **No animesh, also not inside** (lead's choice, replaces D-025): he is the same normal mesh object inside and outside, so nothing has to be swapped and he stays near 5 land impact. He still blinks, breathes and waves in there.

## Words

**All bubbles are above the frog, never at the house.** The frog picks his own line after a counted gift, now and then a small sign (hungry, sick), and the owner gets the two answers. Lines: those of the old home script with berry changed to bug, plus lines for bubble, pop, new clothes, new friend, last baby. His owner alone reads in chat what a new trust level brings and what to do with a new baby. The name comes first at Family. The bubble picture is a face on `sg_leaf`; the words are floating text in front of it. Without the picture the words still show.

## Links: 8, so the land impact stays 5

| Link | Faces |
| --- | --- |
| `sg_body` | 0 to 4 as before, **5 feet round, 6 feet webbed, 7 feet sticky**. The link `sg_feet` is gone |
| `sg_eyes`, `sg_arm_l`, `sg_arm_r`, `sg_tail`, `sg_young` | As before |
| `sg_leaf` | 0 lily leaf, **1 speech bubble** |
| `sg_wear` | **0 strawberry, 1 garden, 2 ducky, 3 wizard, 4 sheriff, 5 propeller.** One picture `wear.png` for all |

What is not in use is a speck inside the body. Goal: adult download weight below 5.5 without clothes, and below 6.5 with a hat or while talking.

## Scripts

| Object | Script | Notes |
| --- | --- | --- |
| Frog: bubble, baby, kid and adult are the same object | `sg.net`, `sg.life`, `sg.look`, `sg.menu` | The baby needs no script of its own |
| Home | `sg.home` | Worm stick, 2 places, bowl, board, door. Contains the stick |
| Worm stick | `sg.stick` | Worn in the hand. Draws the cord to the worm in the grass. Nothing else |
| Bug, hat, jar | `sg.item` | Description `treat\|cricket`, `food\|soup`, `wear\|ducky_hat`, `jar\|cricket\|20` |
| Frog spot | `sg.catch` | Worm, eyes, catch |
| Claw machine | `sg.claw` | Coins and gifts |
| Frog post | `sg.post` | Replaces `sg.dispense`; keeps the operator token entry |
| Coin shop | `sg.shop` | Coins for homes, food and clothes |

## Server

Same envelope and signature. `pond` is renamed `spot` everywhere; nothing is deployed, so no old names stay. Switch `SPOTS_ENABLED`, on.

| Route | Send | Receive |
| --- | --- | --- |
| `/v1/claim` | `region`, `sent_at`; signed with the blank key | As `/v1/bind`, for the owner's oldest pending frog. `NOTHING_PENDING` if there is none |
| `/v1/spot/quota` | `avatar_id` | `frogs_left`, `bugs_left`, `coins_left` (today), `coins` (saved), `resets_at`, `pending` |
| `/v1/spot/catch` | `avatar_id`, `request_id`, `frogs` (false when the account is too young) | `got` = `frog` (`animal_id`, `name`, `sex`, `stage`, `look`), `bug` (`kind` `treat`, `item_code`) or `coin` (`coins`), always with the three `_left` numbers. `CATCH_LIMIT` with `resets_at` when nothing is left |
| `/v1/shop/buy` | `avatar_id`, `request_id`, `item_code` | `kind`, `item_code`, `coins`. `NO_COINS` (422) takes nothing. Same identity as a spot |
| `/v1/claw/play` | `avatar_id`, `request_id`, `hit` | `kind` (`treat`, `food`, `wear`, or `coins` when the coins come back), `item_code`, `coins`. `NO_COINS` (422). Same identity as a spot |
| `/v1/post/next` | Nothing more | `waiting`: up to 5 of `avatar_id`, `animal_id`. Each is listed once; `sent` in the next call confirms |
| `/v1/resend` (frog) | `child_id` | Puts the child back into the post queue |
| `/v1/gift` | As before; `kind` is `food` (fills and counts), `treat` (only counts), `meal` (only fills), `wear` | As before. New reason `HAVE_IT` for clothes he owns whose boost still runs |
| `/v1/wear` | `request_id`, `item_code` or empty | `wearing`, `boost_until`, `counted`, `trust`, `trust_level`, `gifts_left` |
| `/v1/release` | `request_id` | `released`. The frog is gone for good |

State adds `wearing`, `boost_until`, `wardrobe` (list of codes), `gifts_left`; `origin` adds `starter`. New refusals: `NOT_TAME` (422, breeding below Friend), `NO_COINS` (422), `NOT_IN_WARDROBE` (422).

**Blank key:** one secret per build, set by the operator in the blank frog's script in-world and in the server's secrets. Never in the source. The server accepts a list, so it can be changed. With a leaked key somebody could at worst take a waiting frog; an operator can redeliver it. Claims are rate limited per owner.
