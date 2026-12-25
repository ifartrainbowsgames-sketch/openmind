"""Webbed and sticky feet: melt the approved preview volumes together and reduce them to game meshes.

    blender --background --factory-startup --python tools/alpha_feet.py -- WORK_FOLDER WORK_FOLDER
Writes WORK_FOLDER/feet.npz (left foot only; alpha_shapes.py mirrors it).
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

TARGET = {"high": 900, "medium": 260, "low": 60}
out = {}
for style in ("webbed", "sticky"):
    before = set(bpy.data.objects)
    feet(Matrix(), style)
    for o in set(bpy.data.objects) - before:
        if max(v.co.y for v in o.data.vertices) < 0:
            continue
        o.modifiers.remove(o.modifiers["ink"])
        o.hide_render = False
        full = len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().loop_triangles)
        for lod, n in TARGET.items():
            d = o.modifiers.new("less", "DECIMATE")
            d.ratio = n / full
            me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            me.calc_loop_triangles()
            out[f"{style}_{lod}_v"] = np.array([v.co[:] for v in me.vertices])
            out[f"{style}_{lod}_t"] = np.array([t.vertices[:] for t in me.loop_triangles])
            print("foot", style, lod, len(me.loop_triangles), "of", full)
            o.modifiers.remove(d)
np.savez(OUT / "feet.npz", **out)
