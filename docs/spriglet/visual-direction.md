# Spriglet Visual Direction

Status: boss-approved direction for production

Canonical references:

- `concept-sheet-v1.png` defines species identity, silhouette, orthographic intent, and launch accessories.
- `trait-matrix-v1.png` defines the visual intent for the approved genetic variants. It is a design reference, not a texture atlas or exact geometric blueprint.

Known concept-art artifacts must not enter the model: the tail row visually repeats the base leaf tail beside the variant, and the twin-leaf crest retains small petal shapes. Production uses exactly one selected tail variant and exactly one selected crest variant.

## Design principles

1. **Readable at a glance.** The body is one calm pear-shaped mass. Eyes, crest, and tail provide the strongest inherited silhouette changes.
2. **Soft, not shapeless.** Curves are generous, but the brow, belly boundary, forelegs, feet, crest, and tail remain readable.
3. **Creature before costume.** A naked Spriglet must feel complete. Accessories never carry the character identity by themselves.
4. **Storybook material.** Color transitions feel hand-painted and slightly warm. Avoid plastic shine, wet amphibian skin, heavy noise, and photoreal pores.
5. **Original identity.** Preserve the leaf-tail, tiny folded forelegs, petal-like crest family, cream belly, and subtle smile. Do not recreate the exact features or costumes of mood-board characters.

## Proportions

- Overall adult body height: 0.34 m before crest.
- Width-to-height ratio: approximately 1.05:1.
- Depth-to-height ratio: approximately 0.88:1.
- Eye diameter: approximately 18% of body height.
- Eye centers: approximately 48% of body width apart.
- Cream belly occupies approximately 48% of the front silhouette.
- Forelegs end above the lowest 20% of the body.
- Feet remain small and must not widen the silhouette more than 4% on either side.
- Tail is visible from front three-quarter views but does not exceed 24% of body width.

These ratios are starting constraints. The boss approves the final silhouette from rendered front, side, back, and three-quarter views.

## Approved palette

Production textures may vary slightly for material response, but should remain close to these anchors.

| Role | Name | Hex anchor |
| --- | --- | --- |
| Body | Moss | `#9DA64F` |
| Body | Butter | `#E4BE58` |
| Body | Coral | `#D97B68` |
| Body | Pond blue | `#7FAEB0` |
| Belly | Warm cream | `#F0D8A4` |
| Accent | Petal coral | `#C96858` |
| Accent | Leaf green | `#7F943F` |
| Eye | Cocoa | `#4A2E20` |
| Eye | Amber | `#A86624` |
| Eye | Jade | `#58743A` |
| Eye | Midnight | `#25283B` |
| Blush | Soft rose | `#D9897C` |

## Trait presentation

- Change one inherited family at a time in catalog images.
- Body pattern respects the belly boundary and never crosses the eyes or mouth.
- Spots use a small number of large, soft-edged shapes.
- Freckles are fine but remain visible after texture downscaling.
- Bands are broad and follow body volume.
- Eye-shape variants retain the same perceived pupil direction and highlight placement.
- Crest and tail variants must share stable attachment seams and compatible animation clearance.
- Crest and tail colors are intrinsic to their shape and are not separate genes.

## Expression and motion

The neutral face is calm and friendly. The four-link MVP cannot articulate the forelegs, head, or eyes independently. Emotion therefore comes from whole-body motion, texture animation, and timing:

- Breathing is slow and shallow.
- Blinks are quick and slightly irregular.
- Looking uses a restrained whole-body tilt; the eye texture may shift gaze only if it remains compatible with blinking.
- Hopping compresses the body before lift and settles softly.
- Happiness reads through a small whole-body bounce, not a large mouth change.
- Breeding interaction is a gentle nuzzle with no sexualized motion.

## Review checklist

- Is the leaf-tail identity visible?
- Does the model remain appealing without accessories?
- Are all four body colors equally readable against the cream belly?
- Can every genetic change be identified from a normal camera distance?
- Do variants look like one species rather than separate characters?
- Does the result avoid copying any mood-board character?
- Does the asset preserve its silhouette through every production LOD?
