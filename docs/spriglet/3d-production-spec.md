# Spriglet 3D Production Specification

Status: approved concept, MVP production target. The architecture is approved: four linked, unrigged mesh parts and one resident LSL script. In-world proof is pending in [gate-0-spike.md](gate-0-spike.md).

## Product goal

Spriglet is a small, round, breedable fantasy companion for Second Life. The production model must preserve the approved soft storybook silhouette while remaining lightweight, animation-friendly, and modular enough to express inherited traits without replacing the entire body mesh.

The first release contains one species and one life stage (adult). Baby and egg stages may be added after the adult pipeline is proven in-world.

## Visual identity

- Squat pear-shaped body with a cream belly.
- Wide-set glossy eyes and a very small smiling mouth.
- Small folded forelegs and tiny webbed feet.
- Short back crest and leaf-shaped tail nub.
- Soft, hand-painted color transitions; no photoreal skin.
- Accessories sit over the base creature and never permanently alter it.

Proportions, palette, and pattern intent are defined in [visual-direction.md](visual-direction.md).

The attached references establish mood only. The production model must follow the original Spriglet concept and must not reproduce another artist's exact character, markings, or costumes.

## In-world scale

- Adult height: 0.34 m without crest or accessory.
- Adult width: approximately 0.36 m.
- Adult depth: approximately 0.30 m.
- Authoring origin: centered between the feet at Z = 0. Second Life ignores this origin and pivots each mesh around the center of its bounding box, so scripts must keep the feet on the floor.
- Forward direction: local +X.
- Neutral pose: seated, facing forward, forelegs relaxed against the belly.

Create and test at real Second Life scale. Do not compensate for scale during upload.

## In-world architecture

- One linked object made of exactly four unrigged mesh links.
- One resident LSL script in the root link.
- No Animesh, skeleton, or skin weights.

Animesh carries an expected fixed cost of about 15 land impact, far above the MVP limit. The decision reopens only if the Gate 0 control test contradicts that cost.

Each extra link or script adds land impact. Adding either one needs a Producer waiver.

## Mesh structure

Every variant is already in the object, because a script cannot change the shape of a mesh link. The script shows one variant per trait link and hides the others with transparency.

| Link | Contents | Faces in order | Genetic or swappable |
| --- | --- | --- | --- |
| `spriglet_body` (root) | Body, belly, forelegs, feet | body, bounds | Texture only |
| `spriglet_eyes` | Left and right eye together | round, oval, teardrop, bounds | Eye shape |
| `spriglet_crest` | Back crest | petal, scallop, twin-leaf, bounds | Crest shape; also holds accessories |
| `spriglet_tail` | Tail tip | leaf, heart-leaf, sprout, bounds | Tail shape |

Rules:

- **Shared bounds:** all four links have the same bounding box in every LOD, set by two tiny triangles on an always-hidden `bounds` face. This makes the links change LOD together and squash with one size value.
- **Complete materials:** every LOD of a mesh contains every material of that mesh. If one is missing, face numbers can shift.
- **Face order:** the uploader sorts faces by material name. Prefix the names `f0_`, `f1_`, and so on, as shown in [gate-0-spike.md](gate-0-spike.md).
- **Overlap:** eyes, crest, and tail sit at least 10 mm inside the body, so squash never opens a gap.
- The forelegs, feet, and head do not move separately from the body in the MVP.

Keep the mouth and nostril details in the texture unless animation tests prove that geometry is necessary.

## Geometry budget

Targets apply to the complete naked adult and count every hidden eye, crest, and tail variant.

| LOD | Target triangles | Purpose |
| --- | ---: | --- |
| High | 5,000-7,500 | Close view and product photography |
| Medium | 2,000-3,000 | Normal nearby view |
| Low | 500-900 | Parcel-scale view |
| Lowest | 60 or fewer | Distant silhouette |

Starting split per mesh, not counting the two `bounds` triangles in each LOD:

| Mesh | High | Medium | Low | Lowest |
| --- | ---: | ---: | ---: | ---: |
| `spriglet_body` | 3,000 | 1,200 | 300 | 32 |
| `spriglet_eyes` | 1,200 | 450 | 120 | 6 |
| `spriglet_crest` | 1,200 | 450 | 120 | 6 |
| `spriglet_tail` | 1,200 | 450 | 120 | 6 |

At this size the Lowest LOD drives almost all of the download cost, so its limit matters most. Adjust the split after the Gate 0 measurement.

Additional requirements:

- Build every LOD intentionally; do not rely on automatic upload-generated LODs.
- Preserve the body, eye, crest, and leaf-tail silhouette at all distances.
- Remove toes, finger separations, and small surface forms first.
- Use one simple convex hull or a purpose-built low-poly physics mesh on the body. Set the physics shape of the other three links to None.
- Land impact for the complete adult at the approved scale, with all variants and the resident script: 2 is the target, 3 needs an explicit Producer waiver, and 4 or more fails.
- Wearing an accessory must not add a link or raise the land impact.

## Materials and UVs

Use no more than three textures and four visible faces on the naked adult:

1. Body and limbs
2. Eyes
3. Crest and tail accents, shared by both links

Hidden variant faces and `bounds` faces do not count toward the visible limit. One mesh can have at most eight faces.

Use classic diffuse materials on trait faces, not glTF/PBR. The usual transparency call has no visible effect on PBR faces.

Texture targets:

- One 1024 x 1024 body atlas for production masters.
- One 512 x 512 eye atlas. It must also hold the blink frames, so confirm its size and layout after Gate 0.
- Downscale common variants to 512 x 512 when visual testing allows it.
- Use mirrored UVs only where inherited markings do not require asymmetry.
- Keep at least 16 px padding at 1024 resolution.
- Place the cream belly, cheeks, back, and limb regions in clearly separated UV islands.
- Deliver layered source files plus flattened PNG exports.

The MVP should use diffuse/base-color textures first. Add normal or specular maps only when they create a visible benefit in Second Life and do not materially increase download cost.

## Genetics-ready trait system

Each trait uses stable internal IDs. Display names may change later without breaking saved animals.

| Gene family | MVP alleles | Implementation |
| --- | --- | --- |
| Base color | moss, butter, coral, pond-blue | Baked body texture |
| Pattern | spots, clear, freckles, bands | Baked body texture |
| Eye shape | round, oval, teardrop | Visible face on `spriglet_eyes` |
| Eye color | cocoa, amber, jade, midnight | Eye texture variant |
| Crest | petal, scallop, twin-leaf | Visible face on `spriglet_crest` |
| Tail | leaf, heart-leaf, sprout | Visible face on `spriglet_tail` |

Crest and tail colors are fixed by shape and are not separate genes.

Second Life has no texture overlay layer. Base color and pattern are therefore baked together: 4 colors x 4 patterns = 16 body textures. A creature uses only one at a time.

Pattern definitions:

- `spots` is the canonical first pattern: a small number of large, soft-edged, blotchy shapes. Paint and approve it before the other patterns.
- `freckles` is a separate approved allele: fine marks that stay visible after downscaling. It is not a small version of `spots`, and the two must be easy to tell apart.
- `bands` are broad and follow the body volume.
- `clear` has no markings.

Rare mutation slots reserved for later releases, and disabled at launch:

- Subtle bioluminescent freckles.
- Seasonal blossom crest.

Do not model size as a genetic trait in the MVP. Variable physical scale complicates animation, accessories, collision, and pairing.

## Skeleton

The MVP has no skeleton, skin weights, or animation files.

If Animesh is ever reopened, the rig must use joints from Second Life's own skeleton. The uploader rejects custom joint names.

## MVP animation set

The eight names below are scripted behaviors. The 3D lead delivers a pose and timing table for each one, and the systems lead plays it back in LSL.

| Animation | Loop | Suggested duration | Method |
| --- | --- | ---: | --- |
| idle_breathe | Yes | 4-6 s | Tiny keyframed rock or short squash bursts; Gate 0 chooses one |
| idle_blink | Yes, sparse | 3-5 s between blinks | Texture animation with unevenly spaced blinks |
| idle_look | Yes | 5-8 s | Small turns of the whole body, with pauses |
| hop_forward | No | 0.8-1.2 s | Crouch, keyframed arc, landing squash |
| eat | No | 2-3 s | Forward tilts with light squash |
| sleep | Yes | 5-8 s | Closed eyes, lowered pose, slow breathing |
| happy | No | 1.5-2.5 s | Small bounces with a side tilt |
| breed_nuzzle | No | 3-4 s | Lean and slow sway toward the partner |

Animations should be gentle and readable rather than physically realistic. Movement scripts control in-world displacement.

Motion rules:

- A looping animation may move the root slightly, but each loop must end exactly where it began.
- Second Life does not let a script move or resize any link while keyframed motion is running. Squash happens before and after the hop arc, never during it.
- Apply each squash pose to all four links in one batched call.
- Average no more than one scripted pose update per second while idle.
- Every behavior must return to the exact rest pose and size, including after a script reset, a re-rez, or an interruption.

## Accessory system

First accessory set:

- Mushroom cap
- Rain hood
- Flower crown

Rezzed objects have no attachment points, so accessories are built into the crest link. All three designs cover the crest, so the script shows either the crest or one accessory. This layout is provisional until Gate 2.

Every accessory must:

- Be a separate face on `spriglet_crest`, placed after the `bounds` face so the crest face numbers do not change.
- Avoid clipping throughout idle, hop, eat, sleep, and nuzzle animations.
- Be removable without changing the inherited genotype. Removing it shows the inherited crest again.
- Have its own triangles in all four LODs. It needs no physics.
- Use one material face. Three crests, three accessories, and `bounds` use seven of the eight faces.

Accessories may need larger shared bounds on all four links. Repeat the cost and LOD tests whenever the bounds change.

## Blender delivery setup

- Units: Metric, unit scale 1.0.
- Apply object scale and rotation before export.
- Keep all mesh objects at scale 1,1,1.
- Triangulate only in a controlled export copy; retain editable quad-based masters.
- Keep modifiers non-destructive in the master file.
- Name meshes with the `spriglet_` prefix and lowercase snake case.
- Export each LOD and the physics mesh with unambiguous suffixes: `_high`, `_medium`, `_low`, `_lowest`, `_physics`.
- Export one mesh per file. Every file uses the shared bounds, and every LOD file contains all of the mesh's materials. The viewer matches LODs by the mesh object's name inside the file, using the suffixes `_LOD2` (medium), `_LOD1` (low), `_LOD0` (lowest), and `_PHYS`.
- Export Collada DAE for the Second Life upload pipeline; retain FBX or glTF only as interchange backups.

## Acceptance checklist

The adult asset is ready for production scripting only when all of the following pass:

- Silhouette matches the approved concept from front, side, back, and three-quarter views.
- No visible gaps, clipping, or stuck poses during all eight MVP animations.
- Eyes, crest, and tail variants can be swapped without gaps or intersections.
- All four links change LOD together, without any part disappearing or collapsing.
- Physics shape allows predictable placement and touch interaction.
- The complete adult with its resident script is 2 land impact at production scale, or 3 with a recorded Producer waiver.
- Texture memory, visible faces, and triangle counts meet the targets above.
- All source, export, and texture files follow stable names.
- The asset survives re-rezzing, copying in a test inventory, and script reset integration tests once scripting begins.

## Production sequence

1. Pass Gate 0 with the throwaway blockout in [gate-0-spike.md](gate-0-spike.md). None of its assets are reused.
2. Block out the high-LOD body and approve the silhouette.
3. Upload the blockout with draft LODs to the Second Life beta grid and confirm its land impact before adding detail.
4. Build the final high mesh, UVs, and the moss `spots` base texture.
5. Create all eye, crest, and tail variants against the frozen body, then the remaining body textures.
6. Hand-build medium, low, lowest, and physics meshes.
7. Write the pose and timing tables for the eight MVP animations.
8. Upload a naked adult to the beta grid and measure land impact.
9. Correct LOD, seam, and material issues before making accessories.
10. Build and validate the three accessories.
11. The In-World Operator uploads the approved package to the main grid and repeats the land-impact check.
12. Freeze the main-grid asset IDs and hand the package to the LSL systems developer. Beta-grid asset IDs do not carry over.

## Deferred until after MVP validation

- Egg and baby life stages.
- Size genetics.
- All rare mutations. Two slots are reserved above.
- Complex facial morphs or lip-sync.
- Separate foreleg, foot, or head motion.
- Animesh, unless Gate 0 reopens the decision.
- Permanent death or sickness visuals.
- More than three launch accessories.
