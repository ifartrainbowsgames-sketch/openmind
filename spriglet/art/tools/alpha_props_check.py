"""Pictures of the home, the net and the small things, from the exported files only.

    blender --background --factory-startup --python tools/alpha_props_check.py -- WORK WORK ROW
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import alpha_check as K  # noqa: E402
from alpha_check import *  # noqa: E402,F403

_look, _files = {}, {}


def layout(group):
    if group not in _look:
        _look[group] = json.loads((A / group / "layout.json").read_text("utf-8"))["objects"]
    return _look[group]


def picture(group, name):
    if name not in K._pix:
        p = next((q for g in (group, "home", "things", "claw") if (q := A / g / "textures" / f"{name}.png").exists()), A / "none")
        if p.exists():
            i = bpy.data.images.load(str(p))
            i.colorspace_settings.name, i.alpha_mode = "Non-Color", "CHANNEL_PACKED"
            a = np.empty(i.size[0] * i.size[1] * 4, np.float32)
            i.pixels.foreach_get(a)
            K._pix[name] = a.reshape(i.size[1], i.size[0], 4)


def place(group, obj, at=(0, 0, 0), yaw=0, lod="high", hide=(), turn_=None, scale=1.0, shift=None, pose=None):
    """Stand an object on the ground, links from layout.json. turn_: {link: degrees around Z}. hide: {(link, face)}."""
    o = layout(group)[obj]
    pose = pose or Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Scale(scale, 4)
    for link, d in o["links"].items():
        key = (group, link, lod)
        if key not in _files:
            _files[key] = read_dae(A / group / "parts" / dae_name(link, lod))[link]
        m = _files[key]
        local = Matrix.Translation(np.array(d["offset"]) + [0, 0, o["ground_below_root"]] + np.array((shift or {}).get(link, (0, 0, 0))))
        local = local @ Matrix.Rotation(math.radians((turn_ or {}).get(link, 0)), 4, "Z")
        for face, look in enumerate(d["looks"]):
            if (link, face) in hide:
                continue
            c = m["corners"][m["slots"] == face]
            if not len(c):
                continue
            picture(group, look["texture"])
            me = bpy.data.meshes.new(link)
            me.from_pydata(c[..., :3].reshape(-1, 3).tolist(), [], np.arange(len(c) * 3).reshape(-1, 3).tolist())
            uv = c[..., 6:].reshape(-1, 2).copy()
            if "cell" in look:
                col, row, cols, rows = look["cell"]
                uv = np.stack([(col + uv[:, 0]) / cols, (rows - 1 - row + uv[:, 1]) / rows], -1)
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
            tint = look.get("tint", (1, 1, 1))
            mat = material(look["texture"], tint, look.get("alpha_mode", "none"), look.get("fullbright", False))
            if "alpha" in look:
                next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = look["alpha"]
            me.materials.append(mat)
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.normals_split_custom_set_from_vertices(c[..., 3:6].reshape(-1, 3).tolist())
            b = bpy.data.objects.new(link, me)
            b.matrix_world = pose @ local
            b.visible_shadow = "alpha" not in look
            scene.collection.objects.link(b)
    return pose


def resident(spot, home=(0, 0, 0), yaw=0, dyaw=0, scale=1.0, hop=(0, 0, 0), **k):
    """A frog on one of the home's places, from layout.json."""
    o = layout("home")["mushroom_home"]
    p = o[spot] if spot.startswith("front") else next(q for q in o["places"] if q["name"] == spot)
    f = Matrix.Translation(home) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Vector((*p["floor"][:2], p["floor"][2] + o["ground_below_root"]))
    return frog(tuple(f + Vector(hop)), yaw + p["yaw"] + dyaw, scale, **k)


R = Path(sys.argv[sys.argv.index("--") + 1])
FULL = {("sg_bowl", 1), ("sg_bowl", 2)}
JADE, ROSE = dict(BC=1, BL=1, PT=1, EC=1, PU=1, ES=1, FT=1, TL=1), dict(BC=3, BL=1, PT=5, EC=3, PU=1, ES=2, FT=3, TL=4)
if ROW.startswith("home"):
    scene.eevee.use_raytracing = True
    for attr, value in (("use_fast_gi", True), ("fast_gi_distance", .6)):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, value)
if ROW == "homemain":
    place("home", "mushroom_home", turn_={"sg_door": 110})
    resident("window", lid=30, **ROSE)
    resident("front", dyaw=-6, **JADE)
    shoot("homemain", (0, 0, .56), 8, 7, 2.75, (1800, 1000))
elif ROW == "hometwo":
    place("home", "mushroom_home", turn_={"sg_door": 110}, hide={("sg_bowl", 2)})
    resident("window", **ROSE)
    resident("door", **JADE)
    shoot("hometwo", (0, 0, .46), 0, 5, 1.75, (940, 640))
elif ROW == "homeshy":
    place("home", "mushroom_home", turn_={"sg_door": 20}, hide=FULL)
    resident("window", lid=28, **ROSE)
    resident("door", lid=28, **JADE)
    shoot("homeshy", (0, 0, .46), 0, 5, 1.75, (940, 640))
elif ROW == "homeout":                                                # both outside, from a little higher
    place("home", "mushroom_home", turn_={"sg_door": 110})
    resident("front_window", hat="garden_hat", **ROSE)
    resident("front", hat="sheriff_hat", **JADE)
    shoot("homeout", (0, 0, .46), -18, 16, 2.6, (940, 640))
elif ROW == "homeback":
    for i, y in enumerate((118, 180)):
        place("home", "mushroom_home", at=(0, 2.7 * (i - .5), 0), yaw=y, turn_={"sg_door": 95})
        resident("window", home=(0, 2.7 * (i - .5), 0), yaw=y, **ROSE)
        resident("door", home=(0, 2.7 * (i - .5), 0), yaw=y, **JADE)
    shoot("homeback", (0, 0, .5), 0, 10, 5.3, (1900, 520))
elif ROW == "homelods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        place("home", "mushroom_home", at=(0, 2.5 * (i - 1.5), 0), yaw=12, lod=l, turn_={"sg_door": 100})
    shoot("homelods", (0, 0, .55), 0, 8, 10, (1900, 300))
elif ROW == "homecut":                                                 # from above without the cap: do both fit?
    place("home", "mushroom_home", turn_={"sg_door": 0}, hide={("sg_home", 0)} | FULL)
    resident("window", hat="sheriff_hat", **ROSE)
    resident("door", hat="garden_hat", **JADE)
    cam.data.clip_start = .1
    cam.data.clip_end = 100
    a = Vector((0, 0, .40))
    bpy.data.objects["floor"].hide_render = True
    cam.location, cam.rotation_euler = Vector((0, 0, .43 + .1)), (0, 0, math.radians(90))
    cam.data.ortho_scale = 1.6
    scene.render.resolution_x, scene.render.resolution_y = 940, 640
    scene.render.filepath = str(OUT / "homecut.png")
    bpy.ops.render.render(write_still=True)
elif ROW == "stick":                                                  # hand, sleeve and cord are stand-ins, all else is exported
    from sg_geometry import Mesh
    from alpha_kit import turn

    def simple(name, v, f, col):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float, q)) for q in v], [], f)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(material("blank", col, "none", False))
        me.update()
        scene.collection.objects.link(bpy.data.objects.new(name, me))

    def rope(name, pts, r, col, n=14):
        pts = np.array(pts, float)
        d = np.gradient(pts, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        r = np.broadcast_to(r, len(pts))
        x = np.cross(d, [.98, .1, .17])
        x /= np.linalg.norm(x, axis=1)[:, None]
        y = np.cross(d, x)
        g = 2 * np.pi * np.arange(n) / n
        v = (pts[:, None] + r[:, None, None] * (np.cos(g)[None, :, None] * x[:, None] + np.sin(g)[None, :, None] * y[:, None])).reshape(-1, 3)
        f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(pts) - 1) for i in range(n)]
        simple(name, v, f, col)

    def round_(name, at, size, col, m=np.eye(3)):
        t, a = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, 13), 2 * np.pi * np.arange(20) / 20, indexing="ij")
        q = np.stack([np.cos(t) * np.cos(a), np.cos(t) * np.sin(a), np.sin(t)], -1).reshape(-1, 3) * size
        simple(name, q @ np.asarray(m).T + at, [(j * 20 + i, j * 20 + (i + 1) % 20, (j + 1) * 20 + (i + 1) % 20, (j + 1) * 20 + i) for j in range(12) for i in range(20)], col)
    spot = Vector((0, .36, 0))
    place("things", "frog_spot", at=spot, hide={("sg_spot_coin", 0)})
    grip = Vector((.36, -.86, .54))
    hold = Matrix.Translation(grip) @ Matrix.Rotation(math.radians(82), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
    place("stick", "worm_stick", pose=hold)
    o = layout("stick")["worm_stick"]["links"]["sg_tip"]["offset"]
    q = layout("things")["frog_spot"]
    start = hold @ Vector(o)
    end = spot + Vector(q["links"]["sg_spot_worm"]["offset"]) + Vector((0, 0, q["ground_below_root"]))
    s = np.linspace(0, 1, 40)[:, None]
    line = np.array(start) * (1 - s) + np.array(end) * s + np.array([0, .10, -.06]) * (4 * s * (1 - s))
    rope("cord", line, .0042, (.96, .90, .76))
    skin, cloth = (.93, .72, .57), (.47, .62, .66)
    h = np.array(grip)
    round_("palm", h + [-.012, -.004, .002], (.030, .046, .042), skin)
    for i in range(4):
        w = h + np.array(hold.to_3x3() @ Vector((-.033 + .0215 * i, 0, 0)))
        g = np.linspace(-.35, 1.35, 14) * np.pi
        rope("finger", w + np.stack([.027 * np.sin(g), 0 * g, .027 * np.cos(g)], -1), .0112 - .0010 * (i == 0), skin)
    rope("thumb", h + np.array([(-.02, .020, .028), (.004, .044, .031), (.022, .060, .018)]), np.array([.013, .013, .011]), skin)
    arm = h + np.array([(-.012, -.026, .010), (-.02, -.09, .045), (-.04, -.20, .13), (-.06, -.36, .27)])
    rope("wrist", arm[:3], np.array([.027, .026, .034]), skin)
    rope("sleeve", arm[1:] * [1, 1, 1], np.array([.044, .056, .066]), cloth, 20)
    shoot("stick", (0, -.18, .40), 4, 10, 1.92, (1700, 900))
elif ROW == "stickviews":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        t = Matrix.Translation((0, 1.06 * (i - 1.5) - .33, .06)) @ Matrix.Rotation(math.radians(82), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
        place("stick", "worm_stick", pose=t, lod=l)
    shoot("stickviews", (0, 0, .15), 0, 8, 4.3, (1700, 260))
elif ROW == "clawmain":
    place("claw", "claw_machine", shift={"sg_claw": (0, .10, -.10)}, hide={("sg_prize", i) for i in range(8) if i != 3})
    frog((.46, -.72, 0), 16, 1.0, **JADE)
    shoot("clawmain", (0, -.10, .92), -16, 8, 2.35, (1100, 1150))
elif ROW == "clawfront":
    place("claw", "claw_machine", shift={"sg_claw": (0, -.235, 0)}, hide={("sg_prize", i) for i in range(8)})
    shoot("clawfront", (0, 0, .93), 0, 3, 1.98, (1100, 1150))
elif ROW == "clawclose":
    place("claw", "claw_machine", shift={"sg_claw": (0, .02, -.33)}, hide={("sg_prize", i) for i in range(8)})
    shoot("clawclose", (0, 0, .97), 10, 14, .98, (950, 640))
elif ROW == "clawback":
    for i, yaw in enumerate((180, 62)):
        place("claw", "claw_machine", at=(0, 1.7 * (i - .5), 0), yaw=yaw, hide={("sg_prize", j) for j in range(8)})
    shoot("clawback", (0, 0, .92), 0, 12, 3.3, (950, 640))
elif ROW == "clawprizes":
    for i in range(8):
        place("claw", "claw_machine", at=(0, .30 * (i - 3.5), 0), hide={("sg_claw_machine", j) for j in range(6)} | {("sg_claw", 0)} | {("sg_prize", j) for j in range(8) if j != i})
    bpy.data.objects["floor"].location.z = layout("claw")["claw_machine"]["prize"]["z"] if "z" in layout("claw")["claw_machine"]["prize"] else .11
    shoot("clawprizes", (.4, 0, .17), 0, 18, 2.5, (1900, 260))
elif ROW == "shopmain":
    place("shop", "coin_shop")
    shoot("shopmain", (0, 0, .93), -12, 7, 2.35, (1100, 1100))
elif ROW == "shopclose":
    place("shop", "coin_shop")
    shoot("shopclose", (0, 0, .93), 6, 20, 1.55, (800, 540))
elif ROW == "shopback":
    for i, yaw in enumerate((180, 70)):
        place("shop", "coin_shop", at=(0, 1.9 * (i - .5), 0), yaw=yaw)
    shoot("shopback", (0, 0, .92), 0, 12, 3.7, (800, 540))
elif ROW == "shoplods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        place("shop", "coin_shop", at=(0, 1.9 * (i - 1.5), 0), yaw=12, lod=l)
    shoot("shoplods", (0, 0, .92), 0, 8, 7.8, (1900, 520))
elif ROW == "market":
    gap = layout("shop")["coin_shop"]["side_by_side"]
    a, b = gap["frog_spot_to_claw_machine"], gap["claw_machine_to_shop"]
    m = (b - a) / 2
    place("things", "frog_spot", at=(.12, -a - m, 0), yaw=8, hide={("sg_spot_coin", 0), ("sg_spot_worm", 0)})
    place("claw", "claw_machine", at=(0, -m, 0), shift={"sg_claw": (0, .08, -.06)}, hide={("sg_prize", i) for i in range(8) if i != 2})
    place("shop", "coin_shop", at=(0, b - m, 0), yaw=-6)
    frog((.85, .72, 0), 6, 1.0, **JADE)
    shoot("market", (0, .22, .90), 0, 8, 4.95, (1900, 860))
elif ROW == "clawlods":
    for i, l in enumerate(("high", "medium", "low", "lowest")):
        place("claw", "claw_machine", at=(0, 1.6 * (i - 1.5), 0), yaw=14, lod=l, hide={("sg_prize", j) for j in range(8) if j != 3})
    shoot("clawlods", (0, 0, .92), 0, 8, 6.6, (1900, 600))
elif ROW == "bugs":
    for i, (o, yaw, k) in enumerate((("cricket", 28, 1), ("fruit_fly", 0, 1), ("worm", 30, 1), ("moth", 38, 1))):
        place("things", o, at=(0, .20 * (i - 1.5), 0), yaw=yaw, scale=k)
    shoot("bugs", (0, 0, .092), 0, 24, .86, (1900, 500))
elif ROW == "food":
    for i, (o, yaw) in enumerate((("soup", 20), ("jar_cricket", 6), ("jar_worm", -6))):
        place("things", o, at=(0, .24 * (i - 1), 0), yaw=yaw)
    shoot("food", (0, 0, .080), 0, 20, .80, (950, 480))
elif ROW == "gifts":
    for i, o in enumerate(("strawberry_hat", "garden_hat", "ducky_hat", "wizard_hat", "sheriff_hat", "propeller_cap")):
        place("things", o, at=(0, .33 * (i % 3 - 1), 0) if i < 3 else (.42, .33 * (i % 3 - 1), 0), yaw=14)
    shoot("gifts", (.2, 0, .06), 0, 26, 1.12, (950, 480))
elif ROW == "spot":
    eyes, worm, coin = {("sg_spot_eyes", 0), ("sg_spot_eyes", 1)}, {("sg_spot_worm", 0)}, {("sg_spot_coin", 0)}
    for i, h in enumerate((eyes | worm | coin, coin, eyes | worm)):
        place("things", "frog_spot", at=(0, 1.02 * (i - 1), 0), hide=h)
    shoot("spot", (0, 0, .27), 0, 10, 3.1, (1900, 510))
elif ROW == "bait":
    for i, yaw in enumerate((0, 50, -60)):
        place("things", "frog_spot", at=(0, .26 * (i - 1), 0), yaw=yaw, hide={("sg_spot", 0), ("sg_spot_eyes", 0), ("sg_spot_eyes", 1), ("sg_spot_coin", 0)})
    place("things", "frog_spot", at=(0, .56, -.35), yaw=20, hide={("sg_spot", 0), ("sg_spot_eyes", 0), ("sg_spot_eyes", 1), ("sg_spot_worm", 0)})
    shoot("bait", (0, .12, .15), 0, 8, 1.1, (1300, 430))
elif ROW == "thinglods":
    names = ["cricket", "fruit_fly", "worm", "moth", "soup", "jar_cricket", "jar_worm", "strawberry_hat", "garden_hat", "ducky_hat", "wizard_hat", "sheriff_hat", "propeller_cap", "frog_spot"]
    for j, l in enumerate(("high", "medium", "low", "lowest")):
        for i, o in enumerate(names):
            s = max(np.array(q["offset"]).max() * 0 + max(q["size"]) for q in layout("things")[o]["links"].values())
            place("things", o, at=(0, .30 * (i - 6.5), .33 * (1.5 - j)), yaw=25, lod=l, scale=.24 / s)
    bpy.data.objects["floor"].location.z = -.6
    shoot("thinglods", (0, 0, .09), 0, 0, 4.3, (1900, 620))
print("rendered", ROW)
