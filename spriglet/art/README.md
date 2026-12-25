# Spriglet 3D art package

Production candidate for the adult Spriglet: four linked, unrigged meshes with every eye, crest, and tail variant built in.

**Status:** ON HOLD. Do not upload these files. They are a stopped, half-finished D-011 draft: 14 checks fail, and the estimate is 4 land impact, which is a fail. Work resumes after the revised anatomy brief. Renders 01 to 10 still show the earlier model. Nothing has been uploaded to Second Life.

Start with the renders in `renders/`, then read [EXECUTION_CHARTER.md](EXECUTION_CHARTER.md) for open decisions and known risks.

## What is here

| Folder | Contents |
| --- | --- |
| `source/` | `spriglet_master.blend`: every component at every LOD, physics box, anchors |
| `export/production/` | 17 DAE files with the contract names |
| `export/gate0/` | 21 DAE files, the blink texture, and a handoff note for the operator |
| `export/interchange/` | GLB backups. Do not upload these |
| `textures/` | 16 body, 4 eye, and 1 accent texture |
| `motion/` | Pose and timing tables for the eight behaviors |
| `renders/` | Ten validation sheets, including a side-by-side with the concept |
| `reports/` | Validation report and a manifest with file hashes |
| `config/` | Art-only settings: sizes, budgets, palettes |
| `tools/`, `tests/` | Generators, validator, and tests |

## Rebuild and check

You need Blender 5.x and Python 3.11 with `numpy`, `Pillow`, and `scipy`. From `spriglet/art`:

```sh
python tools/run_all.py               # rebuild, render, validate, test: about 2.5 minutes
python tools/run_all.py --no-render   # skip the renders
python tools/validate_package.py      # checks only
```

Set `BLENDER` to the executable if the script does not find it. Exports and textures rebuild byte for byte. The `.blend` file does not, because Blender's save is not byte-stable.

## Edit the model

- **By hand:** edit a component in the `.blend`, then run `export_from_blend.py` and `validate_package.py`. Do not run `build_spriglet.py` or `run_all.py` afterwards, because both replace the `.blend`. Some checks and all textures use the generated shapes, so a large hand edit needs the matching change in `tools/sg_parts.py`.
- **By code:** change `tools/sg_parts.py`, then run `run_all.py`.

Link names, face names, texture names, and allele IDs come from `spriglet/contracts/`. Never repeat them in `config/`.

## Limits

- The DAE files come from a small writer in `tools/sg_dae.py`, because Blender 5.x removed Collada export. It is tested by reading files back, not by the Second Life uploader.
- The estimate leaves out physics weight.
- Texture sources are the painting code, not layered image files as the production spec asks.
- The motion tables have not been played back in LSL.
