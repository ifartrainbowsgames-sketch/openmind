"""Concept scene: the chibi family, egg and five eye moods. Blender preview, not Second Life content.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_family.py -- OUTPUT_FOLDER EYE_FOLDER
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

BOY, GIRL = EYES / "boy.png", EYES / "girl.png"
shell, mark = paint("shell", "#ffe9c4"), paint("shell_mark", "#ef9a78")
TILT = Vector((0.42, 0.30, 0.86)).normalized()
BLOOM = (Vector(P.body().seat(P.CORE + [0, 0.030, 0], list(TILT))[0]) + TILT * 0.006, TILT, 0.031)

# line-up, left to right in the picture (camera looks along -X, so left is -Y)
spriglet("boy", "body_BC01_PT02", BOY, 0, (0, -0.78, 0), 8)
g = spriglet("girl", "body_BC03_PT02", GIRL, 1, (0, -0.32, 0), 2, 0.94)
blossom(g, *BLOOM)
egg((0, 0.06, 0), 0.22, shell, mark, 3)
cracked_shell((0, 0.36, 0), 0.26, 0.108, shell)
spriglet("hatching", "body_BC03_PT02", GIRL, 2, (0.0, 0.36, 0.050), 0, 0.43, 0.75, eye_grow=1.14)
spriglet("baby", "body_BC03_PT02", GIRL, 2, (0.0, 0.74, 0), -8, 0.56, 0.75, eye_grow=1.14)
shoot("lineup", (0, -0.05, 0.17), 0, 8, 2.05, (2050, 640))



def clear():
    for o in [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and o.name != "floor"]:
        bpy.data.objects.remove(o)


clear()
for i, style in enumerate(("storybook", "puppy", "anime", "starry", "dreamy")):
    spriglet(style, "body_BC01_PT02", EYES / f"mood_{style}.png", 0, (0, 0.47 * (i - 2), 0), 0)
shoot("moods", (0, 0, 0.17), 0, 8, 2.36, (2360, 520))
print("family rendered")
