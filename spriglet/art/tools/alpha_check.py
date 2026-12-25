"""Assemble the exported .dae files the way Second Life will, dress them from look_table.json, and render.

    blender --background --factory-startup --python tools/alpha_check.py -- alpha/work alpha/work ROW
Reads only alpha/parts, alpha/textures, layout.json and look_table.json. ROW: front, back, side, young, lods or close.
"""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403
from alpha_kit import dae_name  # noqa: E402
from sg_dae import read_dae  # noqa: E402

from mathutils import Quaternion  # noqa: E402

for o in [o for o in bpy.data.objects if o.name in ("Cube", "Light")]:
    bpy.data.objects.remove(o)
A = P.ART / "alpha"
LOOK, LAY = (json.loads((A / f).read_text("utf-8")) for f in ("look_table.json", "layout.json"))
ROW = sys.argv[sys.argv.index("--") + 3]
TAG = ROW
bpy.data.objects["floor"].scale = (40, 40, 1)
_mats, _pix = {}, {}


def pixels(name):
    if name not in _pix:
        i = bpy.data.images.load(str(A / "textures" / f"{name}.png"))
        i.colorspace_settings.name = "Non-Color"
        i.alpha_mode = "CHANNEL_PACKED"
        a = np.empty(i.size[0] * i.size[1] * 4, np.float32)
        i.pixels.foreach_get(a)
        _pix[name] = a.reshape(i.size[1], i.size[0], 4)
    return _pix[name]


def material(texture, tint, mode="none", bright=False):
    """texture * tint in display space, which is how the viewer multiplies a face color."""
    key = (texture, tuple(tint), mode, bright)
    if key in _mats:
        return _mats[key]
    m = paint("face", "#ffffff")
    m.use_backface_culling = m.use_backface_culling_shadow = True
    t, l = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in t if n.type == "BSDF_PRINCIPLED")
    a = (np.ones((4, 4, 4), np.float32) if texture == "blank" else pixels(texture).copy())
    a[..., :3] *= np.array(tint[:3], np.float32)
    im = bpy.data.images.new("tinted", a.shape[1], a.shape[0], alpha=True)
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(a.ravel())
    im.update()
    n = t.new("ShaderNodeTexImage")
    n.image = im
    l.new(n.outputs["Color"], b.inputs["Base Color"])
    if mode == "blend":
        l.new(n.outputs["Alpha"], b.inputs["Alpha"])
    if mode.startswith("mask"):
        g = t.new("ShaderNodeMath")
        g.operation, g.inputs[1].default_value = "GREATER_THAN", .5
        l.new(n.outputs["Alpha"], g.inputs[0])
        l.new(g.outputs[0], b.inputs["Alpha"])
    if texture in ("speech", "home") and bright:                                # full bright: only the picture's own colors
        l.remove(b.inputs["Base Color"].links[0])
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    if texture == "jelly":
        m.surface_render_method = "BLENDED"
    if bright:
        l.new(n.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.0 if texture in ("speech", "home") else .9
    _mats[key] = m
    return m


def show(link, face, mat, pose, lod, frame=None, shadow=True, small=False, stand=None):
    if f"{link}:{face}" in os.environ.get("SG_HIDE", "").split(","):          # to find which face draws a fault
        return
    d = read_cached(link, lod)
    corners = d["corners"][d["slots"] == face]
    lo, hi = d["corners"][..., :3].reshape(-1, 3).min(0), d["corners"][..., :3].reshape(-1, 3).max(0)
    at = np.array(LAY["links"][link]["offset"]) + [0, 0, LAY["ground_below_root"]]
    q = 1.0
    if small:
        at, q = np.array(LAY["baby_sg_young"]["offset"]) + [0, 0, LAY["ground_below_root"]], LAY["baby_sg_young"]["factor"]
    v = (corners[..., :3] - (lo + hi) / 2).reshape(-1, 3) * q + at               # Second Life puts the box centre at the link position
    nor = corners[..., 3:6].reshape(-1, 3)
    if stand:                                                                     # offset and rotation of the talking bubble, as the script sets them
        r = np.array(Quaternion((stand[1][3], *stand[1][:3])).to_matrix())
        v, nor = (corners[..., :3] - (lo + hi) / 2).reshape(-1, 3) @ r.T + np.array(stand[0]) + [0, 0, LAY["ground_below_root"]], nor @ r.T
    me = bpy.data.meshes.new(link)
    me.from_pydata(v.tolist(), [], np.arange(len(v)).reshape(-1, 3).tolist())
    uv = corners[..., 6:].reshape(-1, 2).copy()
    if frame:
        col, row, cols, rows = frame
        uv = np.stack([(col + uv[:, 0]) / cols, (rows - 1 - row + uv[:, 1]) / rows], -1)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(nor.tolist())
    o = bpy.data.objects.new(link, me)
    o.matrix_world = pose
    o.visible_shadow = shadow
    scene.collection.objects.link(o)


_dae = {}


def read_cached(link, lod):
    if (link, lod) not in _dae:
        _dae[(link, lod)] = read_dae(A / "parts" / dae_name(link, lod))[link]
    return _dae[(link, lod)]


def frog(at, yaw, scale=1.0, stage="adult", lod="high", lid=None, tilt=0, hat=None, talk=False, **g):
    q = dict(BC=1, BL=1, PT=1, ES=1, EC=1, PU=1, FT=1, TL=1, GL=1) | g
    pick = {k: LOOK[k][f"{k}{v:02d}"] for k, v in q.items()}
    pose = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Scale(scale, 4)
    bc = pick["BC"]
    skin, line = material("skin", bc["skin_tint"]), material("blank", bc["outline_tint"])

    def s(link, face, mat, **k):
        show(link, face, mat, pose, lod, small=stage == "baby" and link == "sg_young", **k)
    s("sg_body", 0, skin)
    s("sg_body", 1, material("belly", pick["BL"]["tint"], "blend"), shadow=False)
    pattern = pick["PT"]["texture"] if stage != "jelly" else "pattern_clear"
    s("sg_body", 2, material(pattern, bc["pattern_tint"], "blend"), shadow=False)
    s("sg_body", 3, line)
    if q["GL"] > 1 and stage != "jelly":
        s("sg_body", 4, material(pick["GL"]["body_glitter"], pick["GL"]["tint"], "blend", True), shadow=False)
    e = pick["ES"]
    s("sg_eyes", e["eye_face"], material(pick["EC"]["texture"], (1, 1, 1)), frame=(pick["EC"]["column"], pick["PU"]["row"], 4, 4))
    f = lid if lid is not None else (24 if stage == "jelly" else 0)
    s("sg_eyes", e["lid_face"], material("eyelids", bc["skin_tint"], "mask"), frame=(f % 8, f // 8, 8, 4), shadow=False)
    if stage != "jelly":
        for a in ("sg_arm_l", "sg_arm_r"):
            s(a, 0, skin)
            s(a, 1, line)
        s("sg_body", pick["FT"]["face"], material("feet", (1, 1, 1)))
    if hat:
        s("sg_wear", LOOK["WEAR"][hat]["face"], material("wear", (1, 1, 1)))
    if talk:
        t = LAY["talk"]
        show("sg_leaf", 1, material("speech", (1, 1, 1), bright=True), pose, lod, stand=(t["offset_with_hat"] if hat else t["offset"], t["rotation"]))
    if stage == "adult":
        s("sg_tail", pick["TL"]["face"], material("tails", (1, 1, 1)))
    else:
        s("sg_young", 0, material("young_tail", bc["skin_tint"]))
        s("sg_young", 4, material("young_tail", bc["skin_tint"], "blend"), shadow=False)
        s("sg_young", 1, line)
        s("sg_leaf", 0, material("tails", (1, 1, 1)))
        s("sg_young", 3, material(pick["GL"]["tail_sparkle"], pick["GL"]["tint"], "blend", True), frame=(0, 0, 2, 2), shadow=False)
        if stage == "jelly":
            s("sg_young", 2, material("jelly", (1, 1, 1), "blend"), shadow=False)
    return pose


FOUR = [dict(BC=1, BL=1, PT=1, EC=1, PU=1, ES=1, FT=1, TL=1), dict(BC=6, BL=3, PT=5, EC=5, PU=3, ES=1, FT=2, TL=4),
        dict(BC=8, BL=4, PT=6, EC=7, PU=2, ES=2, FT=3, TL=6, GL=4), dict(BC=3, BL=2, PT=7, EC=3, PU=1, ES=3, FT=1, TL=5, GL=2)]
STEP = .52
scene.eevee.taa_render_samples = 64
if ROW in ("front", "back", "side"):
    yaw = {"front": 8, "back": 158, "side": 62}[ROW]
    for i, k in enumerate(FOUR):
        frog((0, STEP * (i - 1.5), 0), yaw, **k)
    shoot(TAG, (0, 0, .175), 0, 12, STEP * 4, (1920, 440))
elif ROW == "hats":
    for i, k in enumerate(LOOK["WEAR"]):
        frog((0, .46 * (i - 2.5), 0), 10, .94 if i % 2 == 0 else 1, hat=k, BC=(3, 1, 2, 4, 1, 5)[i], BL=1, PT=(1, 3, 2, 6, 4, 5)[i], ES=1 + (i + i // 3) % 3, EC=(3, 1, 1, 5, 2, 6)[i], PU=1 + i % 3, FT=1 + i % 3, TL=1 + i)
    shoot("hats", (0, 0, .225), 0, 9, .46 * 6, (1920, 390))
elif ROW == "hatsback":
    for i, k in enumerate(LOOK["WEAR"]):
        frog((0, .46 * (i - 2.5), 0), (70, 110, 150, 180, -70, -40)[i], hat=k, BC=(3, 1, 2, 4, 1, 5)[i], ES=1 + (i + 1) % 3, TL=1 + i)
    shoot("hatsback", (0, 0, .225), 0, 9, .46 * 6, (1920, 390))
elif ROW == "hatlods":
    for i in range(8):
        frog((0, .345 * (i - 3.5), 0), 25, .74, lod=("high", "medium", "low", "lowest")[i % 4], hat=("wizard_hat", "garden_hat")[i // 4], BC=4 - i // 4 * 3)
    shoot("hatlods", (0, 0, .17), 0, 9, .345 * 8, (1920, 300))
elif ROW == "talk":
    for i, (yaw, hat) in enumerate(((8, None), (8, "sheriff_hat"), (65, None), (180, "wizard_hat"))):
        frog((0, .94 * (i - 1.5), 0), yaw, hat=hat, talk=True, **FOUR[i])
        lines = (("Hmpf. Is that cricket", "for me?"), ("Am I fancy now?",), ("The moon is following me.",), ("I will never take this", "off. Ever."))[i]
        z = LAY["ground_below_root"] + LAY["talk"]["offset_with_hat" if hat else "offset"][2] + .6 * LAY["links"]["sg_leaf"]["size"][2]
        for j, line in enumerate(reversed(lines)):                  # stands in for the hover text, which begins 0.6 of the local Z size above the middle
            cu = bpy.data.curves.new("words", "FONT")
            cu.body, cu.size, cu.align_x = line, .062, "CENTER"
            o = bpy.data.objects.new("words", cu)
            o.matrix_world = Matrix.Translation((.7, .94 * (i - 1.5), z + .062 * j + .7 * math.tan(math.radians(6)))) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
            scene.collection.objects.link(o)
            o.data.materials.append(paint("words", "#5a3a20"))
            o.visible_shadow = False
    shoot("talk", (0, 0, .52), 0, 6, .94 * 4, (1920, 560))
elif ROW == "talklods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        frog((0, .94 * (i - 1.5), 0), 25, lod=l, talk=True, **FOUR[2])
    shoot("talklods", (0, 0, .47), 0, 6, .94 * 4, (1920, 500))
elif ROW == "young":
    frog((0, -.86, 0), 20, .60, "jelly", BC=3)
    frog((0, -.10, 0), 12, .78, "baby", BC=3, BL=1, PT=1, EC=3)
    frog((0, .72, 0), 150, .78, "baby", BC=5, BL=4, PT=8, EC=6, GL=3)
    shoot(TAG, (0, -.05, .19), 0, 14, 2.45, (1920, 520))
elif ROW == "big":
    frog((0, 0, 0), 38, 1.0, "baby", BC=3, BL=1, PT=1, EC=3)
    shoot("big", (0, -.06, .19), 0, 12, .98, (1920, 960))
elif ROW == "views":
    for i, yaw in enumerate((12, 90, 142, 180)):
        frog((0, .86 * (i - 1.5), 0), yaw, 1.0, "baby", BC=3, BL=1, PT=2, EC=3)
    shoot("views", (0, 0, .19), 0, 12, .86 * 4, (1920, 420))
elif ROW == "jellylods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        frog((0, .86 * (i - 1.5), 0), 30, 1.0, "jelly", lod=l, BC=3, BL=1, PT=2, EC=3)
    shoot("jellylods", (0, 0, .27), 0, 12, .86 * 4, (1920, 460))
elif ROW == "younglods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        frog((0, .86 * (i - 1.5), 0), 30, 1.0, "baby", lod=l, BC=3, BL=1, PT=2, EC=3)
    shoot("younglods", (0, 0, .19), 0, 12, .86 * 4, (1920, 420))
elif ROW == "join":
    for i, k in enumerate((dict(BC=3, BL=1, PT=2, EC=3), dict(BC=8, BL=4, PT=6, EC=7, GL=3), dict(BC=2, BL=3, PT=1, EC=1))):
        for j, yaw in enumerate((68, 142)):
            at = (0, 3 * (2 * i + j), 0)
            pose = frog(at, yaw, 1.0, "baby", **k)
            root = pose @ Vector(np.array(LAY["links"]["sg_young"]["offset"]) + [0, 0, LAY["ground_below_root"]])
            shoot(f"join{2 * i + j}", (0, root.y - .01, .19), 0, 12, .46, (640, 440))
elif ROW == "lods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        frog((0, STEP * (i - 1.5), 0), 40, lod=l, **FOUR[1])
    shoot(TAG, (0, 0, .175), 0, 12, STEP * 4, (1920, 440))
elif ROW == "lids":
    for i, f in enumerate((20, 24, 25, 28)):
        frog((0, STEP * (i - 1.5), 0), 8, lid=f, **dict(FOUR[(i * 2 + 1) % 4], ES=1 + i % 3))
    shoot(TAG, (0, 0, .175), 0, 12, STEP * 4, (1920, 440))
elif ROW == "close":
    frog((0, 0, 0), 32, **dict(FOUR[0]))
    shoot("close", (0, 0, .17), 0, 12, .50, (1000, 900))
    frog((0, 3, 0), 60, .74, "baby", BC=3, PT=1, EC=3)
    shoot("close_young", (0, 3, .16), 0, 12, .62, (1000, 900))
print("rendered", ROW)
