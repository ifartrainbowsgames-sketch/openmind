"""Concept scene: things to wear, given as gifts. Preview only.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_wearables.py -- OUTPUT_FOLDER EYE_FOLDER [names]
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

ONLY = sys.argv[sys.argv.index("--") + 3:]
bpy.data.objects["floor"].scale = (40, 40, 1)
TOP = Vector(P.crest_seat(0)[0])
CLOTH = natural("cloth", 0.95, 0.5, 90)


def put(objects, m):
    for o in objects:
        o.matrix_world = m @ o.matrix_basis


def on_head(build, sink=0.018, tilt=(0, -4), at=(0.0, 0.0)):
    """Build around the origin, then seat it on top of the head."""
    def go(pose):
        before = set(bpy.data.objects)
        build()
        bpy.context.view_layer.update()
        m = pose @ Matrix.Translation(TOP + Vector((at[0], at[1], -sink))) @ Matrix.Rotation(math.radians(tilt[0]), 4, "X") @ Matrix.Rotation(math.radians(tilt[1]), 4, "Y")
        put(set(bpy.data.objects) - before, m)
    return go


def turned(name, profile, n, colour, mat, ink=0.0022):
    o = lathe(name, profile, mat, n=n, ink=ink)
    return tint(o, colour)


def fine(profile, k=6):
    return [tuple(a + (b - a) * j / k for a, b in zip(p, q)) for p, q in zip(profile, profile[1:]) for j in range(k)] + [profile[-1]]


CREAM, STRAW, FELT = srgb("#fff3dc"), natural("straw", 0.95, 0.9, 60, (1, 1, 6)), natural("felt", 0.95, 0.25, 70)
I = Matrix()


def star(name, at, normal, r, mat, thick=0.004):
    pts = [((r if i % 2 == 0 else r * 0.5) * math.sin(math.pi * i / 5), (r if i % 2 == 0 else r * 0.5) * math.cos(math.pi * i / 5)) for i in range(10)]
    v = [(x, y, z) for z in (0, thick) for x, y in pts]
    o = add(name, v, [tuple(reversed(range(10))), tuple(range(10, 20))] + [(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i) for i in range(10)], mat, ink=0.0011)
    o.matrix_basis = Matrix.Translation(at) @ Vector(normal).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o


def wizard():
    """Bent, wrinkly hat with a wide wavy brim."""
    violet, deep = srgb("#7a63b8"), srgb("#5c4796")
    grid("brim", 10, 72, lambda t, a: ((0.050 + 0.112 * t) * math.cos(a), (0.050 + 0.112 * t) * math.sin(a), 0.004 + 0.011 * t * math.sin(3 * a + 0.8) - 0.010 * t * t), FELT, lambda p: lerp(violet, deep, (math.hypot(p.x, p.y) - 0.10) / 0.06), I, ink=0).modifiers.new("t", "SOLIDIFY").thickness = 0.006

    def cone(t, a):
        r = 0.088 * (1 - t) ** 0.85 * (1 + 0.05 * math.sin(26 * t)) + 0.004
        bend = max(0, t - 0.42)
        return r * math.cos(a) - 0.05 * bend, r * math.sin(a) + 0.30 * bend ** 1.6, 0.002 + 0.185 * t - 0.16 * bend ** 2
    grid("cone", 40, 48, cone, FELT, lambda p: lerp(deep, violet, 0.4 + p.z / 0.09), I)
    gold = paint("gold", "#ffcf4d", 0.45)
    tube("band", [(0.0905 * math.cos(TAU * i / 40), 0.0905 * math.sin(TAU * i / 40), 0.013) for i in range(41)], 0.0075, gold)
    for t, a, r in ((0.27, 0.15, 0.017), (0.24, -0.95, 0.012), (0.50, -0.35, 0.012), (0.33, 1.15, 0.011), (0.66, 0.35, 0.009)):
        p, q, u = (Vector(cone(*c)) for c in ((t, a), (t, a + 0.05), (t + 0.02, a)))
        n = (q - p).cross(u - p).normalized()
        star("star", p + n * 0.0005, n, r, gold)
    ball("tip", gold, Vector(cone(1, 0)), (0.011,) * 3)


def cowboy():
    tan, dark = srgb("#b9773f"), srgb("#8f5529")
    grid("brim", 12, 80, lambda t, a: ((0.060 + 0.090 * t) * math.cos(a) * 1.02, (0.060 + 0.112 * t) * math.sin(a), 0.004 + 0.052 * (t * abs(math.sin(a))) ** 2.2 - 0.010 * t * math.cos(a) ** 2), FELT, lambda p: lerp(tan, dark, (math.hypot(p.x, p.y) - 0.12) / 0.06), I, ink=0.002).modifiers.new("t", "SOLIDIFY").thickness = 0.005

    def crown(t, a):
        e = math.pi / 2 * t
        c, s = math.cos(a), math.sin(a)
        r = 0.088 * math.cos(e) ** 0.55
        dent = 0.030 * math.exp(-((r * s) / 0.022) ** 2) * t ** 2 + 0.012 * max(0, c) ** 4 * math.exp(-((t - 0.55) / 0.25) ** 2)
        return r * c * 0.98, r * s * 0.88, 0.004 + 0.092 * math.sin(e) - dent
    grid("crown", 28, 72, crown, FELT, lambda p: lerp(dark, tan, 0.35 + p.z / 0.07), I)
    tube("band", [(0.088 * math.cos(TAU * i / 48), 0.0795 * math.sin(TAU * i / 48), 0.016) for i in range(49)], 0.0072, paint("band", "#5b3218"))
    star("badge", (0.090, 0, 0.018), (1, 0, 0.05), 0.019, paint("gold", "#ffcf4d", 0.4), 0.006)


def strawberry():
    red = srgb("#e8475a")

    def cap(t, a):
        e = math.pi / 2 * t
        r = 0.112 * math.cos(e) ** 0.75 * (1 - 0.10 * t)
        return r * math.cos(a) * 0.95, r * math.sin(a), 0.004 + 0.100 * math.sin(e)
    grid("berry_cap", 30, 72, cap, CLOTH, lambda p: lerp(red, srgb("#f2707a"), p.z / 0.12), I)
    seed = paint("seed", "#ffe9a3")
    for j, (t, n) in enumerate(((0.16, 13), (0.36, 11), (0.56, 8))):
        for i in range(n):
            a = TAU * (i + 0.5 * (j % 2)) / n
            p, q, u = (Vector(cap(*c)) for c in ((t, a), (t, a + 0.05), (t + 0.02, a)))
            ball("seed", seed, p, (0.0036, 0.0060, 0.0024), (q - p).cross(u - p), 0.0007)
    tube("hem", [Vector(cap(0, TAU * i / 60)) * 1.01 for i in range(61)], lambda t: 0.0088 + 0.0010 * math.sin(120 * t), paint("hem", "#fff3dc"))
    leaf = paint("leaf_top", "#7ea23e")
    for i in range(6):
        a = TAU * i / 6 + 0.3
        d = Vector((math.cos(a), math.sin(a), 0))
        ball("sepal", leaf, d * 0.026 + Vector((0, 0, 0.1035)), (0.031, 0.013, 0.0042), d * 0.42 + Vector((0, 0, 1)), 0.0014).matrix_basis = Matrix.Translation(d * 0.028 + Vector((0, 0, 0.1010))) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(17), 4, "Y")
    tube("stem", [(0, 0, 0.100), (0.002, 0.003, 0.118), (0.008, 0.010, 0.132)], 0.0058, leaf)


def propeller():
    c = [srgb(q) for q in ("#e9503f", "#ffcf4d", "#4d9fd6", "#6fb554")]
    dome = lambda t, a: (0.092 * math.cos(math.pi / 2 * t) ** 0.8 * math.cos(a), 0.092 * math.cos(math.pi / 2 * t) ** 0.8 * math.sin(a), 0.004 + 0.070 * math.sin(math.pi / 2 * t))
    panels(grid("beanie", 26, 96, dome, CLOTH, lambda p: c[0], I), lambda p: c[int((math.atan2(p.y, p.x) / TAU + 0.5) * 8) % 4])
    v = [(0.030, 0.082 * math.sin(b), 0.012) for b in [math.pi * (i / 24 - 0.5) for i in range(25)]] + [(0.040 + 0.092 * math.cos(b) ** 0.7, 0.086 * math.sin(b), 0.004 - 0.010 * math.cos(b)) for b in [math.pi * (i / 24 - 0.5) for i in range(25)]]
    o = add("visor", v, [(i, i + 25, i + 26, i + 1) for i in range(24)], paint("visor", "#e9503f"), ink=0)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.007
    tube("pin", [(0, 0, 0.070), (0, 0, 0.100)], 0.0042, paint("pin", "#ffcf4d"))
    for s in (1, -1):
        b = ball("blade", paint("blade", "#ffcf4d" if s > 0 else "#4d9fd6"), (0, 0, 0), (0.017, 0.040, 0.0042), ink=0.0014)
        b.matrix_basis = Matrix.Translation((0, 0, 0.101)) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Translation((0, 0.038 * s, 0)) @ Matrix.Rotation(math.radians(24 * s), 4, "Y")
    ball("nut", paint("nut", "#e9503f"), (0, 0, 0.102), (0.0095,) * 3)


def straw_hat():
    pale, gold = srgb("#f3d58c"), srgb("#d9ab55")
    weave = lambda p: lerp(gold, pale, 0.5 + 0.5 * math.sin(math.hypot(p.x, p.y) * 900 + 0.6 * math.sin(math.atan2(p.y, p.x) * 40)) * 0.8 + p.z)
    grid("brim", 46, 96, lambda t, a: ((0.070 + 0.098 * t) * math.cos(a), (0.070 + 0.098 * t) * math.sin(a), 0.006 + 0.007 * t * math.sin(2 * a + 0.5) - 0.012 * t * t), STRAW, weave, I, ink=0.002).modifiers.new("t", "SOLIDIFY").thickness = 0.005
    grid("crown", 40, 72, lambda t, a: (0.086 * math.cos(math.pi / 2 * t) ** 0.5 * math.cos(a), 0.086 * math.cos(math.pi / 2 * t) ** 0.5 * math.sin(a), 0.004 + 0.068 * math.sin(math.pi / 2 * t)), STRAW, weave, I)
    tube("ribbon", [(0.0885 * math.cos(TAU * i / 48), 0.0885 * math.sin(TAU * i / 48), 0.017) for i in range(49)], 0.0088, paint("ribbon", "#e9788a"))
    for a, s, c in ((-0.50, 0.026, "#fff6e2"), (-0.18, 0.019, "#ffc7d1"), (-0.80, 0.017, "#cfc3f0")):
        blossom(I, Vector((0.097 * math.cos(a), 0.097 * math.sin(a), 0.020)), (math.cos(a), math.sin(a), 0.35), s, c)


def ducky():
    y = srgb("#ffd34f")

    def cap(t, a):
        e = math.pi / 2 * t
        r = 0.110 * math.cos(e) ** 0.72
        return r * math.cos(a) * 0.95, r * math.sin(a), 0.004 + 0.090 * math.sin(e)
    grid("duck", 28, 72, cap, CLOTH, lambda p: y, I)
    tube("hem", [Vector(cap(0, TAU * i / 60)) * 1.01 for i in range(61)], lambda t: 0.0085 + 0.0010 * math.sin(120 * t), paint("hem_y", "#f6bb35"))
    beak = paint("beak", "#f58a3c")
    ball("beak", beak, (0.112, 0, 0.034), (0.028, 0.032, 0.0085), (-0.12, 0, 1))
    ball("beak", beak, (0.106, 0, 0.026), (0.022, 0.025, 0.0070), (0.12, 0, 1))
    for s in (1, -1):
        ball("eye", paint("eye", "#2a1a12", 0.25), (0.089, 0.036 * s, 0.056), (0.0085, 0.0085, 0.0085), ink=0)
        ball("glint", paint("glint", "#ffffff", glow=0.4), (0.0965, 0.0345 * s, 0.0595), (0.0026,) * 3, ink=0)
        ball("cheek", paint("cheek", "#ff9d8a"), (0.080, 0.058 * s, 0.040), (0.010, 0.007, 0.0025), (0.8, 0.6 * s, 0.25), 0)
    for i, (dy, h) in enumerate(((-0.008, 0.020), (0.0, 0.030), (0.009, 0.019))):
        tube("tuft", [(-0.002 * t, dy + dy * 1.4 * t, 0.090 + h * t) for t in (0, 0.5, 1)], lambda t: 0.0062 * (1 - 0.6 * t), paint("tuft", "#ffd34f"))


def boba(pose):
    before = set(bpy.data.objects)
    tea = paint("tea", "#d9a878", 0.3)
    lathe("cup", [(0.001, 0), (0.026, 0), (0.028, 0.004), (0.0355, 0.078), (0.001, 0.078)], tea, n=40)
    lathe("milk", [(0.0345, 0.060), (0.0362, 0.079), (0.034, 0.081), (0.001, 0.081)], paint("milk", "#fff1da", 0.4), n=40, ink=0.0016)
    lathe("lid", [(0.0385, 0.081), (0.0385, 0.086), (0.030, 0.098), (0.001, 0.103)], paint("lid", "#f7b7c2", 0.4), n=40)
    pearl = paint("pearl", "#4a2a1a", 0.25)
    for j, z in enumerate((0.009, 0.020, 0.031)):
        for i in range(11 - 2 * j):
            a = TAU * i / (11 - 2 * j) + j
            r = 0.0275 + 0.0075 * z / 0.078
            ball("pearl", pearl, (r * math.cos(a), r * math.sin(a), z), (0.0062,) * 3, ink=0)
    tube("straw", [(0, 0, 0.09), (-0.006, 0.004, 0.150)], 0.0068, paint("straw_pink", "#e9788a"))
    bpy.context.view_layer.update()
    put(set(bpy.data.objects) - before, pose @ Matrix.Translation((0.196, 0.030, 0.052)) @ Matrix.Rotation(math.radians(-8), 4, "X"))


def panels(o, colour):
    """One colour per face, so stripes and panels get clean edges."""
    me = o.data
    me.color_attributes.remove(me.color_attributes["tint"])
    layer = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
    for p in me.polygons:
        c = (*colour(p.center)[:3], 1)
        for k in p.loop_indices:
            layer.data[k].color = c
    return o


def gentleman(pose):
    def hat():
        k = paint("silk", "#3f3a4f", 0.5)
        lathe("top_hat", [(0.050, 0.0), (0.104, 0.002), (0.112, 0.008), (0.108, 0.012), (0.070, 0.008), (0.066, 0.016), (0.068, 0.070), (0.075, 0.112), (0.070, 0.117), (0.001, 0.117)], k, n=56)
        tube("band", [(0.0675 * math.cos(TAU * i / 40), 0.0675 * math.sin(TAU * i / 40), 0.022) for i in range(41)], 0.0085, paint("band_red", "#d9485c"))
    on_head(hat, 0.010, (-10, -4), (0, 0.016))(pose)
    before = set(bpy.data.objects)
    red = paint("bow", "#d9485c")
    for s in (1, -1):
        o = grid("bow", 14, 28, lambda t, a, s=s: (0.013 * math.cos(a) * (0.35 + 0.65 * t), s * (0.006 + 0.040 * t), 0.024 * math.sin(a) * (0.30 + 0.70 * t ** 0.8)), red, lambda p: CREAM, I)
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        ball("bow_end", red, (0, 0.045 * s, 0), (0.0125, 0.007, 0.0235))
    ball("bow_knot", red, (0.003, 0, 0), (0.013, 0.011, 0.012))
    bpy.context.view_layer.update()
    spot = Vector(P.body().hit(np.array([0, 0, 0.172]), np.array([1.0, 0, 0]))[0])
    put(set(bpy.data.objects) - before, pose @ Matrix.Translation(spot + Vector((0.008, 0, 0))))


WARES = [("wizard", on_head(wizard, 0.012, (0, -5)), 4, "mood_starry", 16), ("cowboy", on_head(cowboy, 0.012, (0, -5)), 2, "squint", 14), ("strawberry", on_head(strawberry, 0.026, (0, -5)), 3, "girl", 16),
         ("straw", on_head(straw_hat, 0.012, (0, -6)), 1, "boy", 18), ("propeller", on_head(propeller, 0.020, (0, -4)), 4, "mood_storybook", 20), ("ducky", on_head(ducky, 0.026, (0, -5)), 1, "boy", 16),
         ("boba", boba, 3, "mood_dreamy", 14), ("gentleman", gentleman, 1, "boy", 12)]
for name, wear, colour, eyes, yaw in WARES:
    if ONLY and name not in ONLY:
        continue
    before = set(bpy.data.objects)
    pose = spriglet(name, str(EYES / "body_serious") if name == "cowboy" else f"body_BC0{colour}_PT02", EYES / f"{eyes}.png", 0, (0, 0, 0), yaw)
    wear(pose)
    shoot("wear_" + name, (0, 0, 0.225), 0, 9, 0.56, (560, 600))
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)
print("wearables rendered")
