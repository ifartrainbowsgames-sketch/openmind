# Gate 0 scripts

Test scripts for [the Gate 0 spike](../../../docs/spriglet/gate-0-spike.md). They compile with Linden Lab's own LSL compiler and passed a simulation. **They have never run in Second Life.** They contain no secrets and never contact the backend.

| File | Put it in | Channel |
| --- | --- | --- |
| `spriglet_g0_creature.lsl` | The root link of the creature (the body). It is the only script there | 7704 |
| `spriglet_g0_probe.lsl` | A separate box named `g0_probe` | 7705 |
| `spriglet_g0_filler.lsl` | The creature, during T1 only | None |

In Second Life, make a new script, replace its text with the file's text, and save with **Mono** ticked. Only the owner of an object can command it.

## Creature commands

Type `/7704` and a command. Every creature in hearing range (20 m) obeys. To reach one, put its object name first: `/7704 pet1 idle a`.

| Command | Result |
| --- | --- |
| `idle a`, `idle b` | Start that idle |
| `hop` | One hop forward from where it stands |
| `hop 50` | Return home, then 50 hops, turning after each one. Any number works. Even numbers end at home |
| `hop loop` | Return home, then hop until `rest` |
| `stress` | Return home, then one hop every 10 seconds. It stands still in between |
| `trait 0 1 2` | Show an eye, crest and tail shape, each 0 to 2 |
| `accessory cap`, `hood`, `crown`, `none` | Show an accessory instead of the crest, or the crest again |
| `cycle` | Show all 27 trait combinations, 3 seconds each |
| `rest` | Stop everything and stand still with open eyes |
| `home` | After `rest`, make this spot home |
| `report` | Print the measurements |

- After hops or a cycle, the creature goes back to its last idle, or to rest.
- After a reset or a rez it starts idle A and keeps its traits.
- **To move a creature by hand,** send `rest`, move it, then send `home`. Otherwise it jumps back.
- **To make copies,** rez them from inventory. Shift-dragging moves the original without telling its script.

## Reading the report

- The numbers start again at each `idle`, `hop` or `stress` command.
- A hop that was paused by selecting the creature does not count toward the largest landing error. The report says how many were left out.
- During idle A, the distance from home includes the rocking itself, up to 0.3 cm.

## Using the probe

Type `/7705` and the object's exact name: `/7705 pet1`. An object key also works. The name search covers 20 m, so stand the probe near the creatures. Use the name shown in the build window, because renaming an item in inventory may not rename the object.

Read script time only after 30 minutes without a reset.

## Changing a value

- **Bounds:** if they change, edit `REST_SIZE` in the creature script and `boundsMetres` in [asset-manifest.v1.json](../../contracts/asset-manifest.v1.json). A test fails if they differ.
- **Idle A strength:** edit `ROCK`, to 2.0 at most (6 mm and 2 degrees).

## Check these in-world

The simulation had to assume them:

1. A hop leans nose up first, and does so facing any direction. Turn the creature a quarter turn and hop again.
2. The feet touch the floor after a take in mid-hop and a new rez. A creature taken while tilted might stand up to 3 cm too high.
3. Idle A does not creep away from home over 30 minutes.
4. Resting eyes show one open eye, not the whole sheet of frames.
