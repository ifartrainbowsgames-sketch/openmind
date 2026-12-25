# Spriglet Gate 0 Spike: Linked-Part Animation

Status: **authorized, not yet run**

This document defines the one test that closes Gate 0. It includes the changes made by decision D-011. The architecture is approved on paper: four linked, unrigged mesh parts and one resident LSL script. Gate 0 stays open until the measurements below are recorded and approved.

## 1. Authorization and scope

The Gate 0 spike is authorized. It is the only exception to the rule that no production implementation begins before Gate 0 passes.

- The meshes and textures may be production candidates. Those that pass may be refined and reused (D-011).
- The scripts are test tools. The resident pet script is written separately after Gate 0, and it may reuse their code.
- Do not upload while the [3D handoff note](../../spriglet/art/export/gate0/HANDOFF.md) says the files are on hold.
- Run the spike on the Second Life beta grid (Aditi) only.
- Build once. One revision is allowed after a failed or borderline result.

Out of scope: finished accessories (three placeholders are included), backend, genetics, breeding, ownership, menus, sound, final textures, and every behavior other than idle, blink, and hop.

### Question to answer

Can four unrigged links and one script look alive enough to be Spriglet, at 2 land impact (LI), with twenty of them nearby?

### Animesh

Animesh is rejected for the MVP. Test T2 is a control that checks the reason for the rejection: an expected fixed cost of about 15 LI before any triangles are counted. The decision reopens only if T2 contradicts that cost.

## 2. Roles

| Role | Assigned to | Does |
| --- | --- | --- |
| In-World Operator (required, human) | The user, unless delegated | Logs in, uploads, assembles, runs the tests, records results |
| Product Owner | The user | Gives the charm verdict in T8 |
| 3D Technical Art Lead | Claude Code | Builds the mesh files, blink texture, and control mesh |
| LSL and Backend Systems Lead | Claude Code | Writes the creature script and the probe script |
| Producer | ChatGPT lead | Reviews the evidence, grants or refuses waivers, closes Gate 0 |

The operator must be a person, because the work needs a Second Life account. To delegate, the user names the delegate in the run header (section 8). A delegate uses their own account. Never share a login or paste credentials into a document or chat.

## 3. Build specification

### 3.1 Shared bounds

All four links use the same bounding box, so they change level of detail (LOD) together and squash with one size value.

| Axis | From | To | Size |
| --- | ---: | ---: | ---: |
| X (forward is +X) | -0.23 m | +0.17 m | 0.40 m |
| Y | -0.23 m | +0.23 m | 0.46 m |
| Z | 0.00 m | 0.45 m | 0.45 m |

- D-011 set these sizes provisionally. The upload measurements may force one revision.
- The body stays 0.34 m high, centered between the feet at X = 0, Y = 0, Z = 0. D-011 makes it slightly wider than the earlier 0.36 m, and the 3D lead sets the exact width and depth.
- The extra space holds the crest, the mushroom cap, and the rain hood above, and the tail behind.
- Every mesh contains two 1 mm triangles, one at the lowest corner of the box and one at the opposite corner. They use the `bounds` material and are always transparent in-world.
- **Every LOD file and the physics file must have exactly these bounds.** The uploader fits each LOD to its own bounding box, so a mismatched file is stretched.
- The pivot of every link is the center of the box: X = -0.03 m, Y = 0, Z = 0.225 m. Scripts must compensate for this when the body squashes or tilts.

### 3.2 Links and material faces

The uploader numbers faces by sorting material names alphabetically. Use these names exactly.

| Link name | Face 0 | Face 1 | Face 2 | Face 3 | Faces 4, 5, 6 |
| --- | --- | --- | --- | --- | --- |
| `spriglet_body` (root) | `f0_body` | `f1_bounds` | | | |
| `spriglet_eyes` | `f0_round` | `f1_oval` | `f2_teardrop` | `f3_bounds` | |
| `spriglet_crest` | `f0_petal` | `f1_scallop` | `f2_twinleaf` | `f3_bounds` | `f4_mushroomcap`, `f5_rainhood`, `f6_flowercrown` |
| `spriglet_tail` | `f0_leaf` | `f1_heartleaf` | `f2_sprout` | `f3_bounds` | |

The rest of this document calls these the `body`, `eyes`, `crest`, and `tail` meshes.

- Belly, forelegs, and feet are part of `body`.
- Each eye face contains both the left and the right eye.
- Faces 4 to 6 are low-detail accessory placeholders, so that T1 measures the cost of the finished product. The script shows one crest or one accessory, never both.
- [asset-manifest.v1.json](../../spriglet/contracts/asset-manifest.v1.json) holds the same names, numbers, and sizes for the tools and scripts.
- **Every LOD file must contain every material of its mesh, with at least one triangle each.** If a lower LOD drops a material, the face numbers can shift.
- Embed each eye, crest, and tail shape at least 10 mm into the body, so squash never opens a gap.
- Do not use rigging or skin weights, except in the control mesh. Do not use glTF/PBR materials, because `llSetLinkAlpha` has no visible effect on PBR faces.

### 3.3 Triangle budget

Counts are maximums per mesh and include all hidden variants. Add two `bounds` triangles per mesh per LOD.

| Mesh | High | Medium | Low | Lowest |
| --- | ---: | ---: | ---: | ---: |
| `body` | 3,000 | 1,200 | 300 | 32 |
| `eyes` (three variants) | 1,200 | 450 | 120 | 6 |
| `crest` (three variants) | 1,200 | 450 | 120 | 6 |
| `tail` (three variants) | 1,200 | 450 | 120 | 6 |
| Three accessories, in `crest` | 900 | 300 | 90 | 12 |
| Total with bounds | 7,508 | 2,858 | 758 | 70 |

The accessory row is the 3D lead's working limit.

**Cost risk:** the 3D lead estimates a download weight of about 3.6 for the current draft, of which the accessories are about 1.4. That rounds to 4 LI, which fails T1. The 3D handoff note has the latest estimate, and T1 replaces it with a measurement.

### 3.4 Files

Export Collada DAE, one mesh per file, at real scale.

| Mesh | Files |
| --- | --- |
| `body` | `spriglet_g0_body_high.dae`, `_medium.dae`, `_low.dae`, `_lowest.dae`, `_physics.dae` |
| `eyes` | `spriglet_g0_eyes_high.dae`, `_medium.dae`, `_low.dae`, `_lowest.dae` |
| `crest` | `spriglet_g0_crest_high.dae`, `_medium.dae`, `_low.dae`, `_lowest.dae` |
| `tail` | `spriglet_g0_tail_high.dae`, `_medium.dae`, `_low.dae`, `_lowest.dae` |
| Control | `spriglet_g0_control_high.dae`, `_medium.dae`, `_low.dae`, `_lowest.dae` |
| Blink texture | `spriglet_g0_blink.png` |

The viewer matches LODs by the mesh object's name inside the file, using its own suffixes. Name the objects as follows:

| File suffix | Object name inside the file |
| --- | --- |
| `_high` | `spriglet_g0_body` |
| `_medium` | `spriglet_g0_body_LOD2` |
| `_low` | `spriglet_g0_body_LOD1` |
| `_lowest` | `spriglet_g0_body_LOD0` |
| `_physics` | `spriglet_g0_body_PHYS` |

Use the same pattern for the other meshes.

- **Physics:** one 12-triangle box that fills the shared bounds.
- **Control:** the same body geometry in all four LODs, weighted 100% to one joint named `mPelvis`.
- **Blink texture:** 1024 x 512, 8 columns by 4 rows, 32 frames. Frames are numbered from 0 at the top left. Frames 12 and 31 show closed eyes and all others show open eyes. Each eye's UVs fill the whole 0-1 space.
- **Colors:** use flat tints from the approved palette in [visual-direction.md](visual-direction.md). Textures do not affect LI.

### 3.5 Creature script

One script, in the root link: [spriglet_g0_creature.lsl](../../spriglet/lsl/gate0/spriglet_g0_creature.lsl). Its [notes](../../spriglet/lsl/gate0/README.md) explain how to use it. It must behave as follows.

- Treat the root as the body. Find `spriglet_eyes`, `spriglet_crest`, and `spriglet_tail` by link name, never by link number.
- Accept commands from the owner only, on one private channel stated in the script header.
- Let a command start with an object name, such as `pet1 idle a`. Without a name, every creature obeys.
- Store the rest size (0.40, 0.46, 0.45) as a constant. Never read it from the object, which may be mid-squash.
- Keep the home position and rotation somewhere that survives a script reset, such as linkset data.
- On rez and on reset: stop keyframed motion, restore rest size on all links, stand upright, and resume idle. On rez, the rez position becomes home.
- Never move or resize a link while keyframed motion is running. Second Life does not allow it.
- Apply each squash pose in one batched call covering all four links.
- Count every scripted pose batch for the report.

| Command | Result |
| --- | --- |
| `idle a` / `idle b` | Start that idle version |
| `hop` | One hop from where it stands |
| `hop 50` | Return home, then fifty hops, turning 180 degrees after each one, so the last hop ends at home |
| `hop loop` | Hop continuously, turning after each one, until `rest` |
| `stress` | One hop every 10 seconds, turning after each one |
| `trait E C T` | Show eye, crest, and tail variants numbered 0-2 |
| `accessory cap` / `hood` / `crown` / `none` | Show that accessory instead of the crest, or the crest again |
| `cycle` | Show all 27 combinations for 3 seconds each and announce each one |
| `rest` | Stop everything and return to the rest pose |
| `home` | After `rest`, make the current spot home. Use it after moving the creature by hand |
| `report` | Print pose batches, batches per second, hop count, last hop duration, largest landing error before correction, and current distance from home |

### 3.6 Motion values

Size values multiply the rest size. Every squash moves the root vertically so the feet stay on the floor: `vertical shift = 0.5 x 0.45 m x (Z size - 1)`.

**Hop** (forward 0.25 m, 0.10 m high, about 1 s)

| Step | Size X, Y, Z | Root shift | Time |
| --- | --- | ---: | ---: |
| Crouch | 1.06, 1.06, 0.90 | -0.0225 m | 0.15 s |
| Release | 1.00, 1.00, 1.00 | 0 | Immediately before the arc |
| Arc | Rest size, keyframed | See below | 4 x 7/45 s, plus 1/45 s so that its end is not cut off |
| Landing squash | 1.08, 1.08, 0.86 | -0.0315 m | 0.10 s |
| Overshoot | 0.98, 0.98, 1.04 | +0.009 m | 0.10 s |
| Settle | 1.00, 1.00, 1.00 | 0 | End |

Arc keyframes, each relative to the one before:

| Keyframe | Forward | Up | Pitch change |
| --- | ---: | ---: | --- |
| 1 | 0.0625 m | +0.075 m | 8 degrees nose up |
| 2 | 0.0625 m | +0.025 m | 8 degrees nose down |
| 3 | 0.0625 m | -0.025 m | 8 degrees nose down |
| 4 | 0.0625 m | -0.075 m | 8 degrees nose up |

Keyframe positions use region axes, so rotate the forward step to match the creature's heading. When the arc ends, record the landing error, stop keyframed motion, set the exact landing position, and only then apply the landing squash.

**Idle A: keyframed rock.** A looping keyframed motion on the root with no repeating script timer. Eight keyframes of 28/45 s make a 4.98 s loop. The values below are totals from rest, and positive pitch is nose up. The script converts them to steps.

| Keyframe | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Height (mm) | 0.44 | 1.50 | 2.56 | 3.00 | 2.56 | 1.50 | 0.44 | 0 |
| Pitch (degrees) | 0.71 | 1.00 | 0.71 | 0 | -0.71 | -1.00 | -0.71 | 0 |

If the motion is invisible, raise it once, to at most 6 mm and 2 degrees, by changing `ROCK` near the top of the creature script. Record the values used.

**Idle B: breathing bursts.** Every 6.0 s, apply five poses 0.2 s apart, with Z sizes 1.010, 1.020, 1.025, 1.012, and 1.000. X and Y change by half as much as Z.

**Blink, both versions.** One looping texture animation on the visible eye face: 8 x 4 frames at 4 frames per second. This gives two unevenly spaced blinks every 8 s. Restart it when the eye shape changes.

### 3.7 Probe script

A separate prim holds [spriglet_g0_probe.lsl](../../spriglet/lsl/gate0/spriglet_g0_probe.lsl), so measuring never changes the creature's own cost. On command, it reads a creature by key, or by exact name within 20 m, with `llGetObjectDetails` and prints:

- `OBJECT_PRIM_EQUIVALENCE` (land impact)
- `OBJECT_STREAMING_COST` (download), `OBJECT_PHYSICS_COST`, and `OBJECT_SERVER_COST`
- `OBJECT_TOTAL_SCRIPT_COUNT`
- `OBJECT_SCRIPT_TIME`, converted from seconds to milliseconds

Script time is reported to be an average over up to the last 30 minutes, so read it only after a 30-minute run.

## 4. Package check before handoff

The 3D and systems leads confirm every item before the operator starts.

- [ ] All 21 mesh files and the blink texture exist with the exact names in section 3.4.
- [ ] The 3D handoff note no longer says the files are on hold.
- [ ] Every LOD and physics file measures 0.40 x 0.46 x 0.45 m.
- [ ] Every LOD contains every material of its mesh.
- [ ] Triangle counts are within section 3.3 and listed in the handoff note.
- [x] Creature script and probe script are supplied as text files, plus an empty filler script for T1. They are in `spriglet/lsl/gate0/`.
- [x] The script notes state the command channel and how to use the probe.
- [ ] `REST_SIZE` in the creature script matches the final bounds.

## 5. Operator steps

Menu names are from the official Second Life viewer. Other viewers may differ.

### A. Prepare

1. In Preferences > Advanced, turn on **Show Grid Selection at login**.
2. Accept the beta-grid mesh terms at `https://secondlife.aditi.lindenlab.com/my/account/ip/accept.php`. Payment information is not needed on the beta grid. Ignore the page that asks for it afterwards.
3. Log in to **Second Life Beta Test Grid (Aditi)**. A first login may fail while the account syncs. Wait 15 seconds and try again.
4. Go to a region where you can build and that has at least 100 LI free.
5. Turn on the Advanced menu in the same Preferences tab, then turn on Advanced > Show Develop Menu (Ctrl+Alt+Q).
6. Open Advanced > Performance Tools > Statistics Bar (Ctrl+Shift+1). If time dilation is below 0.98 before you rez anything, use another region.
7. Copy the run template from section 8 to `docs/spriglet/gate-0-evidence/run-01.md` and fill in the header.

### B. Upload

Repeat for `body`, `eyes`, `crest`, and `tail`.

1. Choose Build > Upload > Model (Ctrl+Alt+U) and select the `_high` file.
2. On **Level of Detail**, set Medium, Low, and Lowest to **Load from file** and choose the matching files. Do not use a Generate option or Use LoD above.
3. On **Physics**, for `body` only, choose the `_physics` file. Skip Analyze and Simplify.
4. On **Upload options**, leave the scale at 1.0. Turn off textures, skin weight, and joint positions.
5. Check that the dimensions read 0.400 x 0.460 x 0.450. If they don't, stop and return the files to the 3D lead.
6. Click **Calculate weights & fee**. Record land impact, the three weights, and the High, Medium, Low, and Lowest download breakdown.
7. Click **Upload**. If the viewer reports mismatched materials, stop and return the files.

Upload `spriglet_g0_control` the same way, but turn **Include skin weight** on. Then upload the blink texture.

### C. Assemble

1. Rez the four meshes. Rename them `spriglet_body`, `spriglet_eyes`, `spriglet_crest`, and `spriglet_tail`.
2. Give all four the same position and zero rotation. They share bounds, so no other alignment is needed.
3. Select the eyes, crest, and tail, then select the body last. Choose Build > Link (Ctrl+L). The last one selected becomes the root.
4. Turn on **Edit linked**. On the Features tab, set Physics Shape Type to **Convex Hull** for `body` and **None** for the other three.
5. Use **Select Face** to confirm that the face numbers match section 3.2. Record any difference.
6. Apply the blink texture to the three eye shapes.
7. Take a copy into inventory named `spriglet_g0_unscripted`. T1 needs it.
8. Add the creature script. It reports a missing link, a wrong number of faces, or a wrong physics shape. Fix anything it reports, then take a copy named `spriglet_g0_master`.
9. Rez a plain box, name it `g0_probe`, and add the probe script.

To move a creature by hand, send `rest`, move it, then send `home`.

### D. Run the tests

Run them in order. Stop if T1 fails.

**T1. Cost**

1. Rez `spriglet_g0_unscripted`. Record its LI and weights using **More info** in the build window, then with the probe. The two should agree.
2. Add the creature script and record again. **This one-script result is the pass/fail value.**
3. Add one filler script and record, then add a second and record. Always add scripts; never delete them to go back, because the cost may not update correctly.

**T2. Animesh control**

1. Rez `spriglet_g0_control`. On the Features tab, turn on **Animated Mesh**.
2. Record its LI and weights, then delete it. Do not animate it.

**T3. Level of detail**

1. Turn on Develop > Render Metadata > LOD Info.
2. In Advanced > Show Debug Settings, note the current value of `RenderVolumeLODFactor`, then set it to 1.125.
3. View the creature from 1, 2, 5, 10, 20, and 25 m. Take a screenshot at each distance.
4. Move away slowly. Record the distance at which each link changes level.
5. Repeat with the factor at 2.0, then restore the original value.

Expected change distances for the shared bounds, approximately:

| LOD factor | High to Medium | Medium to Low | Low to Lowest |
| ---: | ---: | ---: | ---: |
| 1.125 | 2.0 m | 6.8 m | 13.6 m |
| 2.0 | 3.6 m | 12.1 m | 24.1 m |

**T4. Idle**

1. Rez two fresh copies of `spriglet_g0_master`. Name them `pet1` and `pet2`.
2. Send `pet1 idle a` and `pet2 idle b`.
3. Leave both running, unselected, for 30 minutes.
4. Run `report` and the probe on each. Record batches per second and script time.
5. Record 20 seconds of video of each. Note which looks better.

**T5. Hop**

1. Send `hop`. Record the duration from `report` and film it from the side at 1 m.
2. Send `hop 50`. Record the distance from home and the largest landing error before correction.
3. Send `hop loop`, then interrupt it ten times. After each one, check that the creature returns to an upright rest pose at normal size.

| Interruption | Times | How |
| --- | ---: | --- |
| Script reset | 4 | Build > Scripts > Reset Scripts during a hop |
| Take and re-rez | 3 | Take the object during a hop, then rez it |
| Selection | 3 | Open it in edit for 5 seconds during a hop, then close |

**T6. Traits**

1. Stand 1 m away and send `cycle`. Film all 27 combinations.
2. Record any gap, visible hidden variant, wrong face, or eye that stops blinking.
3. Send `accessory cap`, `accessory hood`, and `accessory crown`. Record whether each one replaces the crest completely. They are placeholders, so do not judge their looks.
4. Send `accessory none` and check that the crest returns.

**T7. Twenty creatures**

1. Clear the area. Turn off any frame-rate limit and vertical sync. Place the camera 8 m from the test area and don't move it during this test.
2. Record 2 minutes with nothing rezzed: viewer FPS, time dilation, and Sim FPS.
3. Rez 20 copies from inventory in a 5 x 4 grid, 1 m apart, and send the better idle from T4. Record 5 minutes.
4. Send `stress`. Record another 5 minutes.
5. Delete all the copies.

**T8. Charm**

1. Film one unedited 20-second clip: about 10 seconds of idle with a blink, then two hops.
2. The Product Owner watches it beside `concept-sheet-v1.png` and answers in the run file: **Does this feel like Spriglet? Yes or no, and why.**

## 6. Pass/fail criteria

| ID | Measure | Pass | Borderline | Fail |
| --- | --- | --- | --- | --- |
| T1 | LI with all variants and one script | 2 or less | 3, needs a Producer waiver | 4 or more |
| T2 | Animesh control LI | 15 or more, rejection confirmed | 6-14, Producer decides | 5 or less, decision reopens |
| T3 | Links change LOD together | Within 0.5 m of each other | More than 0.5 m apart, nothing disappears | A part disappears before the body |
| T3 | Readable as Spriglet at 10 m | Yes, at both LOD factors | None | No |
| T4 | Average idle script time per creature | 0.01 ms or less | Up to 0.02 ms | Over 0.02 ms |
| T4 | Scripted pose batches at idle | 1 per second or less | Up to 2 per second | Over 2 per second |
| T5 | Hop duration | 0.8-1.2 s | None | Outside that range |
| T5 | Distance from home after 50 hops | 2 cm or less | Up to 5 cm | Over 5 cm |
| T5 | Recovery to exact rest pose and size | 10 of 10 | None | Any stuck pose |
| T6 | Trait display at 1 m | 27 of 27 correct, no gaps | None | Any gap or wrong part |
| T7 | Time dilation with 20 creatures | 0.98 or more | 0.95-0.98 | Below 0.95 |
| T7 | Viewer FPS loss from the empty baseline | 10% or less | Up to 20% | Over 20% |
| T8 | Product Owner charm verdict | Approved | None | Rejected |

For T4, only the chosen idle version needs to pass. The LI limits come from [product-requirements.md](product-requirements.md). The other limits are Gate 0 working values. Only the Producer may change them, and only before the run they apply to.

## 7. Decision rules

1. **Everything passes:** the Producer closes Gate 0 and the four-link, one-script architecture is frozen.
2. **T1 is 3 LI:** check which weight is highest.
   - If it is download, reduce the Lowest LOD of `body`, re-upload, and retest.
   - If it is server, geometry changes won't help. Go straight to the Producer.
   - If it is still 3, the Producer may grant a waiver based on visible quality.
3. **T1 is 4 LI or more:** stop. Revise once and restart from T1. A second failure means the architecture has failed.
4. **T2 is below 15 LI:** the expected cost is contradicted. Record it and send it to the Producer before any further architecture work. At 5 LI or less, the Animesh decision reopens.
5. **Any other borderline or failed result:** make one fix, then retest that measure plus T1. If it is still borderline, the Producer decides. If it still fails, Gate 0 fails.
6. **Only T8 fails:** make one revision, which may add a fifth link such as the forelegs. It needs an LI waiver and may not exceed 3 LI. If T8 fails again, the Product Owner chooses between accepting simpler motion and moving to Animesh at its measured cost.
7. **The region is unhealthy during a test:** the run is invalid, not failed. Repeat it in another region.

All fixes share the one revision allowed in section 1. Claude agents may analyze results and recommend. They may not approve this gate.

## 8. Evidence recording

The operator creates `docs/spriglet/gate-0-evidence/` with one results file per run (`run-01.md`, then `run-02.md` for the revision) and these captures:

| File | Shows |
| --- | --- |
| `run-01-upload-body.png` (also `eyes`, `crest`, `tail`, `control`) | Upload window with weights and breakdown |
| `run-01-t1-cost.png` | More info window with one script |
| `run-01-t2-control.png` | More info window for the control |
| `run-01-t3-lod-1125-10m.png` (one per factor and distance) | LOD at that distance |
| `run-01-t4-idle-a.mp4`, `run-01-t4-idle-b.mp4` | Idle versions |
| `run-01-t5-hop.mp4` | Side view of one hop |
| `run-01-t6-traits.mp4` | All 27 combinations |
| `run-01-t7-stats.png` | Statistics Bar with 20 creatures hopping |
| `run-01-t8-charm.mp4` | Unedited charm clip |

- Write down what the viewer shows, including failures. Do not round, estimate, or fill in a missing value. Write "not measured" and say why.
- Before saving, crop out balances, private messages, and other residents' names.
- Never edit a finished run file. Record corrections and retests in a new one.
- If a video is too large to keep here, store it elsewhere and put its location in the run file.

### Run template

```markdown
# Gate 0 run 01

- Date and time:
- Operator:
- Delegated by the user? (yes/no, name, date):
- Grid and region:
- Viewer name and version:
- Graphics preset, graphics card, window size:
- Asset package version:
- Creature script version / probe script version:

## Upload

| Mesh | LI | Download | Physics | Server | High | Medium | Low | Lowest |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| body | | | | | | | | |
| eyes | | | | | | | | |
| crest | | | | | | | | |
| tail | | | | | | | | |
| control | | | | | | | | |

Face numbers match section 3.2? (yes/no, differences):

## T1 and T2

| Object | Scripts | LI | Download | Physics | Server | Probe agrees? |
| --- | --- | --- | --- | --- | --- | --- |
| Creature | 0 | | | | | |
| Creature | 1 | | | | | |
| Creature | 2 | | | | | |
| Creature | 3 | | | | | |
| Animesh control | 0 | | | | | |

## T3

| LOD factor | Change | body | eyes | crest | tail |
| --- | --- | --- | --- | --- | --- |
| 1.125 | High to Medium | | | | |
| 1.125 | Medium to Low | | | | |
| 1.125 | Low to Lowest | | | | |
| 2.0 | High to Medium | | | | |
| 2.0 | Medium to Low | | | | |
| 2.0 | Low to Lowest | | | | |

Readable at 10 m, factor 1.125 / 2.0:

## T4

| Idle | Minutes | Batches per second | Script time (ms) | Notes |
| --- | --- | --- | --- | --- |
| A | | | | |
| B | | | | |

Rock height and pitch used:
Chosen idle and reason:

## T5

- Hop duration (s):
- Distance from home after 50 hops (cm):
- Largest landing error before correction (cm):
- Script resets recovered (of 4):
- Take and re-rez recovered (of 3):
- Selections recovered (of 3):

## T6

- Correct combinations (of 27):
- Correct accessories (of 3):
- Problems seen:

## T7

| State | Viewer FPS | Time dilation | Sim FPS |
| --- | --- | --- | --- |
| Empty | | | |
| 20 idle | | | |
| 20 hopping | | | |

## T8

- Does this feel like Spriglet? (yes/no):
- Why:
- Product Owner and date:

## Result

| Test | Pass / borderline / fail | Note |
| --- | --- | --- |
| T1 | | |
| T2 | | |
| T3 | | |
| T4 | | |
| T5 | | |
| T6 | | |
| T7 | | |
| T8 | | |

- Problems or departures from the steps:
```

## 9. After the spike

1. Delete the test objects from the region.
2. The 3D and systems leads write a short recommendation in `run-01-review.md`. They do not change the operator's results.
3. The Producer records the Gate 0 decision in [decision-log.md](decision-log.md).
4. Keep the evidence. Meshes and textures that pass may be refined and reused (D-011). Beta-grid assets do not transfer to the main grid, so upload them again there.

## 10. Basis for the expected values

None of these values has been measured in-world. The simulator's numbers replace them.

| Expectation | Source | Confidence |
| --- | --- | --- |
| Animesh costs 15 LI plus 1.5 per 1,000 charged triangles | [Second Life viewer source](https://github.com/secondlife/viewer/blob/develop/indra/newview/llmeshrepository.h) | High; T2 confirms it |
| Links cannot be moved by script during keyframed motion | [llSetKeyframedMotion reference](https://create.secondlife.com/script/lsl-reference/functions/llsetkeyframedmotion/) | High |
| LODs are fitted to their own bounds; faces sort by material name | [Viewer upload source](https://github.com/secondlife/viewer/blob/develop/indra/llprimitive/llmodel.cpp) | High |
| Beta-grid upload needs no payment information | [Linden Lab support](https://lindenlab.freshdesk.com/support/solutions/articles/31000156727-uploading-mesh-on-aditi) | High |
| Server weight is 0.5 per link plus 0.25 per script, so 2.25 here | Second Life wiki, read only through a search extract | Medium; T1 checks it |
| LI rounds to the nearest whole number | Forum posts | Low; T1 checks it |
| Download weight of about 3.6, including 1.4 for accessories | The 3D lead's calculation on the current draft files | Low; T1 replaces it |
