"""Every inherited look, side by side. Preview only.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_traits.py -- OUTPUT_FOLDER EYE_FOLDER [rows]
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

ONLY = sys.argv[sys.argv.index("--") + 3:]
EYE = [T / f"eyes_EC0{i}.png" for i in (1, 2, 3, 4)]
STEP = 0.52
bpy.data.objects["floor"].scale = (40, 40, 1)


def row(name, looks, camera):
    """looks: one dict of changes per Spriglet."""
    if ONLY and name not in ONLY:
        return
    before, n = set(bpy.data.objects), len(looks)
    for i, look in enumerate(looks):
        q = dict(BC=1, PT=1, EC=1, ES=1, FT="round", TL=1, yaw=0) | look
        spriglet(f"{name}{i}", f"body_BC0{q['BC']}_PT0{q['PT']}", EYE[q["EC"] - 1], q["TL"] - 1, (0, STEP * (i - (n - 1) / 2), 0), q["yaw"], shape=q["ES"] - 1, foot=q["FT"])
    z, el, high = camera
    shoot("traits_" + name, (0, 0, z), 0, el, STEP * n, (480 * n, high))
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)


row("body", [dict(BC=i, EC=i) for i in (1, 2, 3, 4)], (0.19, 6, 440))
row("pattern", [dict(PT=i, BC=b, yaw=y) for i, b, y in ((2, 1, 62), (1, 2, 62), (4, 3, 62), (3, 4, 62))], (0.19, 12, 440))
row("eyecolor", [dict(EC=i) for i in (1, 2, 3, 4)], (0.25, 4, 250))
row("eyeshape", [dict(ES=i, BC=2) for i in (1, 2, 3)], (0.25, 4, 250))
row("feet", [dict(FT=k, BC=b, yaw=10) for k, b in (("round", 1), ("webbed", 4), ("sticky", 2))], (0.045, 34, 300))
row("tail", [dict(TL=i, BC=b, PT=1, yaw=158) for i, b in ((1, 2), (2, 1), (3, 3))], (0.19, 10, 440))
print("traits rendered")
