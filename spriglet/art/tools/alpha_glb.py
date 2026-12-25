"""alpha/spriglet_frog.glb: the assembled adult with textures, only what is visible, as one mesh. Built from the exported parts.

    blender --background --factory-startup --python tools/alpha_glb.py -- WORK WORK glb
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from alpha_check import *  # noqa: E402,F403

OUT_FILE = A / "spriglet_frog.glb"
if ROW == "glb":
    before = set(bpy.data.objects)
    frog((0, 0, 0), 0, **FOUR[0])
    new = [o for o in bpy.data.objects if o not in before]
    bpy.ops.object.select_all(action="DESELECT")
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = "spriglet_frog"
    bpy.ops.export_scene.gltf(filepath=str(OUT_FILE), export_format="GLB", use_selection=True, export_yup=True, export_animations=False, export_image_format="AUTO")
    print("rendered glb", len(o.data.polygons), [m.name for m in o.data.materials])
else:                                                                    # look at it again, as somebody else would open it
    bpy.ops.import_scene.gltf(filepath=str(OUT_FILE))
    o = bpy.context.selected_objects[0]
    print("objects", [x.name for x in bpy.context.selected_objects], len(o.data.polygons), len(o.data.materials))
    o.location.y -= .3
    p = o.copy()
    scene.collection.objects.link(p)
    p.location.y += .6
    p.rotation_mode = "XYZ"
    p.rotation_euler = (o.rotation_quaternion.to_matrix().to_4x4()).to_euler()
    p.rotation_euler.z += math.radians(145)
    shoot("glbcheck", (0, 0, .175), 14, 10, 1.25, (1300, 480))
    print("rendered glbcheck")
