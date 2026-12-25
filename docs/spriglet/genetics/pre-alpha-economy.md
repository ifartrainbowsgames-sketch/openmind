# Pre-alpha economy

Date: 2026-12-24. Tests the coin budget of D-029 in [game-rules-v2.md](../game-rules-v2.md) over 26 weeks. Medians of 11 seeded runs with 100 players each. Run again: `node spriglet/cloud/sim/economy.mjs` (about 7 seconds; add `homes`, `rooms` or `pond` for the earlier rules). No rule was changed.

## Recommendation

1. **Jar of food: 20 coins instead of 30.** At 30, a player who comes once a week and likes the claw cannot feed two frogs. At 20 they can, and nobody else gets out of hand.
2. **Next home: keep 300.** It holds frogs back without stopping anyone who plays daily.
3. **Boost hats: 50 coins each instead of 80 to 100** (judgement, not simulated). 100 coins are a week of daily play for a boost of one week. A ducky hat saves about 2 meals, worth 3 coins.
4. **Keep 15 coins a day, the claw at 5 coins, and no extra rule against spare accounts.**

Rule of thumb: **an awake frog eats 1 coin a day** (two thirds of a coin with a jar at 20). So 15 coins a day feed at most 15 awake frogs, and food becomes the second brake after homes.

## Results with the prices as they are

Per player who stays all 26 weeks. "Awake" is the average over the time; "frogs" counts everyone at the end, also those asleep without a place.

| Player | Plays | Frogs | Awake | Homes | Second home | Third home | Days with an empty bowl |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| Ordinary | daily | 7.3 | 4.7 | 3.6 | about day 30 | day 72 | 0% |
| | every 2nd day | 5.3 | 3.0 | 2.2 | day 85 | 26% get it | 0% |
| | twice a week | 4.4 | 2.2 | 1.4 | 38% get it | nobody | 0.1% |
| | once a week | 4.1 | 2.1 | 1.0 | nobody | nobody | 8% |
| Keen | daily | 51 | 6.3 | 3.7 | day 37 | day 84 | 0.2% |
| | every 2nd day | 24 | 3.3 | 1.9 | day 105 | 14% get it | 0.1% |
| | twice a week | 15 | 2.4 | 1.2 | 16% get it | nobody | 0.1% |
| | once a week | 10 | 2.2 | 1.0 | nobody | nobody | 15% |
| All-out | daily | 70 | 7.6 | 4.1 | day 26 | day 62 | 0.7% |
| | every 2nd day | 30 | 4.1 | 2.3 | day 71 | 26% get it | 0% |
| | twice a week | 17 | 2.5 | 1.2 | 20% get it | nobody | 0% |
| | once a week | 10 | 2.2 | 1.0 | nobody | nobody | 6% |

The day is when half of the players have that home; if fewer than half get it, the table shows how many do. About 80% of keen and all-out frogs are asleep.

| Coins, playing daily | Earned | Food | Claw | Boost hats | Homes | Left |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary | 2,730 | 764 | 328 | 156 | 774 | 760 |
| Keen | 2,730 | 1,333 | 330 | 147 | 816 | 111 |
| All-out (no claw, no hats) | 2,730 | 1,731 | 0 | 0 | 942 | 52 |

Every second day earns 1,365 coins, twice a week 780, once a week 390. Claw and hats are averages: half of the ordinary and keen players use the claw and a quarter buy hats.

**Claw:** a player who uses it daily pays about 650 coins in 26 weeks, after the coins that come back. That brings 24 soups, 99 bugs and 3 boost hats. The soups are worth about one jar (24 meals), and bugs do not fill a frog. The claw is fun, not food.

## Can a player who comes once or twice a week feed two frogs?

Two frogs need 14 coins a week. No babies, no more catches:

| Plays | Earns a week | Jar 30, with claw | Jar 30, no claw | Jar 20, with claw |
| --- | ---: | --- | --- | --- |
| Twice a week | 30 | Yes, bowl empty 0.1% of days | Yes | Yes |
| Once a week | 15 | **No: empty 14% of days, each owner sees a frog fall sick 7 times** | Just enough | Yes, never empty |

The free 20 meals last two frogs about two weeks. Frogs asleep without a place eat nothing.

## Does the home price hold frogs back?

| Playing daily | Home 150 | Home 300 | Home 600 |
| --- | --- | --- | --- |
| Ordinary: frogs / awake / homes | 8.8 / 6.1 / 4.2 | 7.3 / 4.7 / 3.6 | 6.0 / 3.5 / 2.8 |
| Keen | 66 / 8.2 / 4.3 | 51 / 6.3 / 3.7 | 35 / 4.5 / 2.8 |
| All-out | 94 / 9.6 / 4.3 | 70 / 7.6 / 4.1 | 47 / 5.4 / 3.2 |
| Second home, ordinary | day 14 | about day 30 | day 64 |
| Owners who ever had an empty bowl, keen / all-out | 46% / 83% | 11% / 32% | 0% / 0% |

Yes. At 150, eager players buy more homes than they can feed. At 600, a player who comes every second day waits 165 days for a second home. At 300 that wait is still long (85 days), and babies sleep meanwhile.

## Other prices

| | Jar 30, home 300 | **Jar 20, home 300** | Jar 30, home 200 | Jar 20, home 200 |
| --- | ---: | ---: | ---: | ---: |
| Frogs: ordinary / keen / all-out, daily | 7.3 / 51 / 70 | 8.3 / 62 / 83 | 8.4 / 62 / 84 | 9.8 / 77 / 107 |
| Awake: ordinary / keen / all-out, daily | 4.7 / 6.3 / 7.6 | 5.0 / 7.5 / 8.8 | 5.6 / 7.5 / 8.8 | 6.4 / 9.1 / 10.7 |
| Second home, ordinary every 2nd day | day 85 | day 73 | day 61 | day 49 |
| Empty bowl, ordinary once a week | 8% | 0% | 8% | 0% |

If waiting for the second home feels too long in testing, lower the home to 200 next.

## Spare accounts

Homes, food, hats and coins stay with the account, so only frogs can move.

- **What it can pass on in 26 weeks:** the 2 starters with 3 babies each and up to 50 wild frogs with 1 baby each, without spending a coin. Or, run daily as a full second household, about 22 bred babies.
- **What the main account cannot do with them:** keep more frogs awake. Every two grown-ups need a home for 300 coins of its own, and each eats 1 coin a day from its own purse.
- **So:** a spare gives more choice, not a bigger family. The one real gain is a second free home with its own 15 coins a day, for the work of playing twice.

## What is assumption

All behavior is guessed. Players take all three coin catches on every day they play. Spending order: food, claw, hats, home. Food is bought early enough to last past the next visit, all bowls of an owner count as one, and a bowl holds more than 20 meals. Frogs stay out all the time. Boosts are not modeled. Only frogs who are not friends yet get meals by hand. Giving every gift by hand costs a daily player 76% more food (1,348 coins).

| | Breeds they mean to use | Go on catching | Catches landed | Gifts per frog and visit | Claw / hats | When homes are full |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Ordinary | 50% | 50% | 60% | 2 | 50% / 25%, one hat in 4 weeks | Everyone keeps his place |
| Keen | 75% | all | 90% | 3 | 50% / 25% | Frogs who are done make room after 7 days |
| All-out | 100% | all | 100% | 3 | none | A rested pair moves in, places kept 7 days |

## Earlier results, for comparison

| Rules | Frogs after 26 weeks |
| --- | --- |
| D-022: open pond, 600 founders | 4x the founders with 100 residents, 28x with 1,000, 170x with 3,000 |
| D-026: room for 2 wild frogs, no homes | Per resident: ordinary 5.0, keen 33, all-out 1,510 |
| D-027: homes at no cost, player stops at 1 / 2 / 5 homes | Ordinary 3.0 / 4.1 / 6.7, keen 8 / 18 / 72, all-out 25 / 45 / 145 |
| D-027, no limit on homes | Ordinary 17.9, keen 173, all-out 1,901 |
| D-029: homes for coins, played daily | Ordinary 7.3, keen 51, all-out 70 |

D-027 also counts players who leave (1 to 3% a week). It settled the current numbers: starters 3 babies, wild 1, bred 3, tame frogs keep their place, and a new place is kept for 7 days. Without those 7 days one home was enough for 200 frogs. Hidden looks fell from 25% of genes with one home to 13% with five in ordinary play; coins were not tested for that.
