"""What the uploader's preview shows: the .dae files read again with their node matrices, grey, every part visible.

    blender --background --factory-startup --python tools/alpha_preview.py -- WORK WORK ROW
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import alpha_check as K  # noqa: E402
from alpha_check import *  # noqa: E402,F403


def load(path, at=(0, 0, 0), yaw=0, dressed=False, scale=1.0):
    text = path.read_text("utf-8")
    nodes = {n: np.array(m.split(), float).reshape(4, 4) for n, m in re.findall(r'<node id="(\w+)" name="\w+" type="NODE"><matrix sid="transform">([^<]+)<', text)}
    images = dict(re.findall(r'<image id="(\w+)-image" name="[^"]+"><init_from>([^<]+)</init_from>', text))
    got, low = [], 9
    for name, d in read_dae(path).items():
        m = nodes[name]
        v = d["corners"][..., :3].reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        if name == "sg__body" or low == 9:                                          # stand him on his feet, not on the box of an arm
            low = v[:, 2].min()
        got.append((name, d, v))
    pose = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Scale(scale, 4) @ Matrix.Translation((0, 0, -low))
    for name, d, v in got:
        for s, mat in enumerate(d["materials"]):
            on = np.repeat(d["slots"] == s, 3)
            me = bpy.data.meshes.new(name)
            me.from_pydata(v[on].tolist(), [], np.arange(on.sum()).reshape(-1, 3).tolist())
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", d["corners"][..., 6:].reshape(-1, 2)[on].astype(np.float32).ravel())
            if dressed:
                key = images[mat]
                if key not in K._pix:
                    i = bpy.data.images.load(str(path.parent / key))
                    i.colorspace_settings.name = "Non-Color"
                    a = np.empty(i.size[0] * i.size[1] * 4, np.float32)
                    i.pixels.foreach_get(a)
                    K._pix[key] = a.reshape(i.size[1], i.size[0], 4)
                me.materials.append(material(key, (1, 1, 1)))
            else:
                me.materials.append(material("blank", (.72, .72, .74)))
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.normals_split_custom_set_from_vertices(d["corners"][..., 3:6].reshape(-1, 3)[on].tolist())
            o = bpy.data.objects.new(name, me)
            o.matrix_world = pose
            scene.collection.objects.link(o)


LODS = ("high", "medium", "low", "lowest")
SHOW = ("frog", "pink", "galaxy", "coral")
if ROW == "previewgame":
    for i, (l, yaw) in enumerate((("high", 25), ("high", 150), ("medium", 25), ("low", 25), ("lowest", 25), ("physics", 25))):
        load(A / "upload" / dae_name("spriglet_frog", l), (0, .52 * (i - 2.5), 0), yaw)
    shoot(ROW, (0, 0, .175), 0, 12, 3.2, (1900, 330))
elif ROW == "previewshow":
    for i, (l, yaw) in enumerate((("high", 25), ("high", 150), ("medium", 25), ("low", 25), ("lowest", 25), ("physics", 25))):
        load(A / "show" / dae_name("spriglet_show_frog", l), (0, .52 * (i - 2.5), 0), yaw)
    shoot(ROW, (0, 0, .175), 0, 12, 3.2, (1900, 330))
elif ROW in ("dressedfront", "dressedback"):
    for i, n in enumerate(SHOW):
        load(A / "show" / dae_name(f"spriglet_show_{n}", "high"), (0, .52 * (i - 1.5), 0), 8 if ROW == "dressedfront" else 158, True)
    shoot(ROW, (0, 0, .175), 0, 12, 2.08, (1900, 435))
elif ROW == "dressedlods":
    for i, l in enumerate(LODS):
        load(A / "show" / dae_name("spriglet_show_frog", l), (0, .52 * (i - 3.5), 0), 25, True)
        load(A / "show" / dae_name("spriglet_show_galaxy", l), (0, .52 * (i + .5), 0), 25, True)
    shoot(ROW, (0, 0, .175), 0, 12, 4.2, (1900, 260))
print("rendered", ROW)
