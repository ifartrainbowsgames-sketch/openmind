"""Assemble links from the master .blend and export them.

    blender --background --factory-startup source/spriglet_master.blend --python tools/export_from_blend.py

Writes export/production (candidate files), export/gate0 (the throwaway spike set, exact names
from docs/spriglet/gate-0-spike.md) and reports/blend_inspection.json. Uploads nothing.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE
sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402
import sg_slcost as C  # noqa: E402
from sg_dae import write_dae  # noqa: E402

PROD, GATE0, GLB = (P.ART / "export" / d for d in ("production", "gate0", "interchange"))
SUFFIX = P.CFG["lod_name_suffix"]
PELVIS = ("mPelvis", 1.067)  # rest height in the viewer's avatar_skeleton.xml
TINT = {"body": (0.616, 0.651, 0.310), "eyes": (0.290, 0.180, 0.125), "crest": (0.788, 0.408, 0.345), "tail": (0.498, 0.580, 0.247)}


def read(ob, slot_of):
    """(T, 3, 8) position, normal, uv corners and the contract face slot of each triangle."""
    me = ob.data
    me.calc_loop_triangles()
    loops = np.array([t.loops[:] for t in me.loop_triangles], int)
    co = np.array([v.co[:] for v in me.vertices], float)
    vid = np.array([l.vertex_index for l in me.loops], int)
    nrm = np.array([n.vector[:] for n in me.corner_normals], float)
    uv = np.array([u.vector[:] for u in me.uv_layers["UVMap"].uv], float)
    slots = np.array([slot_of(me.materials[t.material_index].name) for t in me.loop_triangles], int)
    return np.concatenate([co[vid[loops]], nrm[loops], uv[loops]], -1), slots


def assemble(link, lod):
    """Join a link's components in contract order. The lowest LOD is snapped to compress better."""
    names = [f"{n}_{lod}" for n, (l, _, _) in P.component_index().items() if l == link]
    parts = [read(bpy.data.objects[n], P.FACES[link].index) for n in names]
    corners, slots = np.concatenate([c for c, _ in parts]), np.concatenate([s for _, s in parts])
    if lod == "lowest":
        corners = C.compact(corners, slots, keep=(P.BOUNDS_SLOT[link],))
    return corners, slots


def inspect():
    rows = []
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        sizes = [len(p.vertices) for p in ob.data.polygons]
        rows.append({
            "name": ob.name, "link": ob.get("spriglet_link"), "lod": ob.get("spriglet_lod"),
            "scale": list(ob.scale), "rotation": list(ob.rotation_euler), "location": list(ob.location),
            "quads": sizes.count(4), "tris": sizes.count(3), "ngons": sum(s > 4 for s in sizes),
            "uv_layers": len(ob.data.uv_layers), "vertex_groups": len(ob.vertex_groups),
            "armature": any(m.type == "ARMATURE" for m in ob.modifiers),
        })
    s = bpy.context.scene.unit_settings
    return {"blender": bpy.app.version_string, "unit_system": s.system, "unit_scale": s.scale_length,
            "armatures": len(bpy.data.armatures), "objects": rows,
            "anchors": {o.name: [round(x, 5) for x in o.location] for o in bpy.data.objects if o.type == "EMPTY"}}


def main():
    for d in (PROD, GATE0, GLB):
        d.mkdir(parents=True, exist_ok=True)
        for old in [*d.glob("spriglet_*.dae"), *d.glob("spriglet_*.glb")]:
            old.unlink()
    for link in P.LINKS:
        short = link.replace("spriglet_", "")
        mats = [(f, (1, 1, 1) if f.endswith("_bounds") else TINT[short]) for f in P.FACES[link]]
        for lod in P.LODS:
            corners, slots = assemble(link, lod)
            for folder, stem in ((PROD, link), (GATE0, f"spriglet_g0_{short}")):
                write_dae(folder / f"{stem}_{lod}.dae",
                          [{"name": stem + SUFFIX[lod], "materials": mats, "corners": corners, "slots": slots}])
        if link == P.ROOT:
            corners, slots = read(bpy.data.objects["spriglet_body_physics"], lambda _: 0)
            for folder, stem in ((PROD, link), (GATE0, f"spriglet_g0_{short}")):
                write_dae(folder / f"{stem}_physics.dae",
                          [{"name": stem + SUFFIX["physics"], "materials": mats[:1], "corners": corners, "slots": slots}])
            corners, slots = assemble(link, "high")
            for lod in P.LODS:
                write_dae(GATE0 / f"spriglet_g0_control_{lod}.dae",
                          [{"name": "spriglet_g0_control" + SUFFIX[lod], "materials": mats, "corners": corners, "slots": slots}], PELVIS)

    report = P.ART / "reports"
    report.mkdir(exist_ok=True)
    (report / "blend_inspection.json").write_text(json.dumps(inspect(), indent=1) + "\n", "utf-8", newline="\n")

    for lod in P.LODS:  # interchange backup only; Second Life receives the DAE files
        for ob in bpy.data.objects:
            ob.hide_viewport = ob.hide_render = not (ob.type == "MESH" and ob.get("spriglet_lod") == lod)
            ob.select_set(not ob.hide_viewport)
        bpy.ops.export_scene.gltf(filepath=str(GLB / f"spriglet_components_{lod}.glb"), export_format="GLB", use_selection=True,
                                  export_apply=False, export_yup=True, export_image_format="NONE", export_extras=True)
    print("exported", len(list(PROD.glob("*.dae"))), "production and", len(list(GATE0.glob("*.dae"))), "gate0 DAE files")


main()
