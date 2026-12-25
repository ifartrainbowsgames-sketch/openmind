# 3D execution charter

Owner: 3D Technical Art Lead (Claude Code). Final approval: ChatGPT Producer, Design, and Review Lead.

## Charter

- **Deliver:** one adult Spriglet that matches the approved concept, shows every launch trait, and costs 2 land impact (LI) with one resident script.
- **Build:** four unrigged links with shared bounds. Variants are faces that the script shows or hides. No Animesh and no skin weights, except in the Gate 0 control mesh.
- **Own:** meshes, UVs, textures, LODs, physics shape, accessory shapes, pose and timing tables, and their checks.
- **Do not own:** uploads, in-world measurements, scripts, genetics rules, or gate approval.
- **Report honestly:** an offline estimate is never recorded as a measurement.

## Decisions needed

| # | Decision | Why it matters | Recommendation |
| --- | --- | --- | --- |
| 1 | How accessories fit in 2 LI | Three extra crest faces raise the estimated download weight from 2.0 to about 2.8, which rounds to 3 LI. The spec says an accessory must not raise LI | Add three placeholder faces to the Gate 0 crest, so T1 measures the real case |
| 2 | Final shared bounds | Scaled from the concept, the mushroom cap is about 0.45 m wide and the rain hood 0.42 m. The box is 0.36 m wide. A larger box needs a new cost and LOD test | Choose the final box before the operator uploads |
| 3 | Gate 0 geometry | The spike says none of its assets are reused. These Gate 0 files share geometry with the production candidate, so the measurement applies to the real model | Allow the shared geometry, or ask me for a separate blockout |
| 4 | Silhouette | The spec is narrower and shallower than the concept: width to height 1.06 against 1.14, depth to height 0.88 against 1.03. I followed the spec | Compare them in `renders/10_concept_comparison.png` and confirm |
| 5 | Eye size | Concept eyes are about 31% of body height. The direction says 18%. I used 18% for the iris and 26% for the whole eye | Confirm, or give one number for the whole eye |

## Dependencies

| Needs | From | Blocks |
| --- | --- | --- |
| Decisions 1-3 | Producer | Gate 0 upload |
| Creature, probe, and filler scripts | Systems lead | Gate 0 tests |
| Beta-grid upload and run file | Human operator | Frozen face order, bounds, and budgets |
| T1 cost and T3 LOD results | Human operator | Final triangle split |
| T4 idle choice | Producer | `idle_breathe` |
| Silhouette approval, decisions 4-5 | Producer | Final sculpt and textures |
| Trait and face contract | Systems and genetics leads | Any renaming |

## Deliverables after Gate 0

1. Correct whatever the uploader or T1-T8 finds, within the one revision allowed.
2. Approved High mesh, with Medium, Low, and Lowest retuned to the measured cost.
3. Final body textures, `spots` first, tested at 512 x 512 in-world.
4. Final eye, crest, and tail variants, checked in-world in all 27 combinations.
5. Physics shape confirmed in-world for the body. The other three links use None.
6. Motion tables tuned with the systems lead after playback.
7. Mushroom cap, rain hood, and flower crown as crest faces after `bounds`, with their own triangles in all four LODs.
8. Production DAE set, textures, `.blend`, manifest with hashes, and a new validation report.
9. Main-grid package for the operator. Beta-grid asset IDs do not carry over.

## Technical flags

**Cost**

- LI 2 needs exactly four links and one script. Server weight is then 2.25. A second script or a fifth link rounds to 3.
- The Lowest LOD causes most of the download cost, at roughly 0.06 LI per charged triangle. The first spec's 80-180 Lowest triangles could not reach 2 LI. The current limit of 60 can.
- Estimated headroom is about 0.5 download weight. The estimate leaves out physics weight.

**Upload**

- Blender 5.x has no Collada export, so this package writes its own DAE files. The real uploader has not read them yet. That is the first thing Gate 0 will prove.
- The first spec's custom bone names could not have been uploaded. The unrigged design removes that problem.

**Behavior**

- `visual-direction.md` no longer asks for foreleg motion, which is correct: the forelegs are part of the body mesh and cannot move alone.
- A script cannot resize or move any link while keyframed motion runs. The tables keep size constant during those parts.
- `sleep` holds a squashed size while its loop runs, so an interrupted sleep must restore the rest size.

**Look**

- One flat leaf cannot look broad from both the back and the side, as the concept shows. The tail leaf is deeply folded along its midrib instead.
- At the Lowest LOD each crest is a single upright fin. It reads from the side and nearly disappears from the front.
- The physics box is larger than the body, as the spike specifies. Residents may click or bump slightly outside the visible shape. The operator sets the body to Convex Hull.
- The spec asks for a 512 x 512 eye atlas. The blink layout needs 1024 x 512 to keep 128 pixels per frame.

## Trait image artifacts

The trait matrix shows two tails at once and leaves coral petals on the twin-leaf crest. Neither is in the model. Each variant is one separate face, and a test checks it.

## Sources

- [Mesh download weight](https://wiki.secondlife.com/wiki/Mesh/Download_Weight), with cost constants read from the installed Firestorm 7.2.5
- [Mesh server weight](https://wiki.secondlife.com/wiki/Mesh/Mesh_Server_Weight)
- [Animesh user guide](https://wiki.secondlife.com/wiki/Animesh_User_Guide)
- [llSetKeyframedMotion](https://wiki.secondlife.com/wiki/LlSetKeyframedMotion)
- [Blender Collada status](https://devtalk.blender.org/t/moving-collada-i-o-to-legacy-status/34621)
