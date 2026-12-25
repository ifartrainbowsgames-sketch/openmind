"""Concept scene: a natural hollow mushroom. The Spriglet stays inside until he trusts you. Preview only.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_mushroom_home.py -- OUTPUT_FOLDER EYE_FOLDER
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

STEM = natural("stem_skin", 0.85, 0.55, 26, (1, 1, 0.16))
CAPS = natural("cap_skin", 0.36, 0.16, 34)
WART = natural("wart_skin", 0.90, 0.60, 60)
GILL = natural("gill_skin", 0.90, 0.10, 30)
SOIL = natural("moss_ground", 1.0, 1.0, 38)
DARK = paint("hollow", "#4a2d1b", 1.0)
KNOTS = [(0.0, .405), (0.05, .432), (0.20, .425), (0.38, .375), (0.52, .325), (0.72, .295)]


def stem_r(z):
    for (a, p), (b, q) in zip(KNOTS, KNOTS[1:]):
        if z <= b:
            t = min(max((z - a) / (b - a), 0), 1)
            return p + (q - p) * t * t * (3 - 2 * t)
    return KNOTS[-1][1]


def stem_point(z, a, s):
    c, d = math.cos(a), math.sin(a)
    r = stem_r(z) * (1 + 0.045 * nz(c + s, d, z * 2.2, 1.3)) + 0.004 * nz(c * 9 + s, d * 9, z * 2.5) + 0.05 * max(0, 0.06 - z) * (1 + math.sin(7 * a + s))
    return r * c, r * d, z


HOLE_Z, HOLE_W, HOLE_H = 0.275, 0.212, 0.190


def hole(phi, grow=0.0):
    """Outline of the opening: a soft, slightly crooked natural hollow."""
    c, s = math.cos(phi), math.sin(phi)
    k = 1 + 0.035 * math.sin(2 * phi + 0.6) + 0.025 * math.sin(3 * phi + 2)
    e = 0.86
    return (HOLE_W * k + grow) * math.copysign(abs(c) ** e, c), HOLE_Z + (HOLE_H * k + grow) * math.copysign(abs(s) ** e, s)


def mushroom(at, yaw, size=1.0, hollow=False, seed=0.0, cap_h=0.40, cap_r=0.74, tall=1.0, lean=0.0):
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(lean), 4, "X") @ Matrix.Scale(size, 4) @ Matrix.Diagonal((1, 1, tall, 1))
    pale, tan, earth = srgb("#f6e6c8"), srgb("#d9b98a"), srgb("#8d7a4a")

    def stem_colour(p):
        streak = 0.5 + 0.5 * nz(math.atan2(p.y, p.x) * 9, seed, p.z * 2)
        c = lerp(pale, tan, 0.55 * streak + 0.35 * max(0, 1 - p.z / 0.35))
        return lerp(c, earth, 0.85 * max(0, 1 - p.z / (0.10 + 0.05 * nz(p.x, p.y, seed, 9))))
    stem = grid("stem", 70, 150, lambda t, a: stem_point(0.72 * t, a, seed), STEM, stem_colour, m, ink=0, close=True)
    if hollow:
        room = ball("room", DARK, (0, 0, 0), (0.345, 0.345, 0.275), ink=0)
        room.matrix_world = m @ Matrix.Translation((0, 0, 0.29))
        n = 64
        v = [(x, *hole(TAU * i / n)) for x in (0.02, 0.62) for i in range(n)]
        f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        tunnel = add("tunnel", v, f, DARK, ink=0)
        tunnel.matrix_world = m
        for c in (room, tunnel):
            c.hide_render = True
            b = stem.modifiers.new("hollow", "BOOLEAN")
            b.operation, b.object, b.solver = "DIFFERENCE", c, "EXACT"
            b.material_mode = "TRANSFER"
        lv, lf, n, k = [], [], 96, 14                        # thick rolled lip around the opening
        for i in range(n):
            phi = TAU * i / n
            y, z = hole(phi, 0.012)
            x = math.sqrt(max(stem_r(z) ** 2 - y * y, 0)) + 0.002
            c, q = Vector((x, y, z)), 0.027 * (1 + 0.28 * nz(math.cos(phi) * 2, math.sin(phi) * 2, 4))
            out = Vector((0, y, z - HOLE_Z)).normalized()
            front = Vector((1, y / 0.42, 0)).normalized()
            for j in range(k):
                w = TAU * j / k
                lv.append(c + out * q * math.cos(w) + front * q * 0.9 * math.sin(w))
        for i in range(n):
            for j in range(k):
                lf.append((i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k))
        o = tint(add("lip", lv, lf, STEM, ink=0.0018), lambda p: lerp(srgb("#e9cfa2"), srgb("#b98d5c"), 0.40 + 0.35 * nz(p.x, p.y, p.z, 30)))
        o.matrix_world = m

    # everything above tilts back a little, so the gills show from the front
    top = m @ Matrix.Translation((0, 0, 0.64)) @ Matrix.Rotation(math.radians(-9 if hollow else -5), 4, "Y")

    def rim(a):
        return 1 + 0.030 * math.sin(3 * a + seed) + 0.018 * math.sin(5 * a + 2 * seed) + 0.012 * math.sin(9 * a)

    def cap_point(t, a):                                     # t: 0 at the rolled rim, 1 at the crown
        e = -0.22 + (math.pi / 2 + 0.22) * t
        r = max(cap_r * math.cos(e) ** 0.80, 1e-4) * (1 + (rim(a) - 1) * (1 - t))
        z = cap_h * math.sin(e) if e > 0 else 0.20 * math.sin(e)
        z += 0.022 * math.sin(3 * a + seed + 1) * (1 - t) ** 2
        w = 1 + 0.030 * nz(math.cos(a) * t + seed, math.sin(a) * t, t, 2.2)
        return r * w * math.cos(a), r * w * math.sin(a), z * w

    def cap_colour(p):
        q = math.hypot(p.x, p.y) / cap_r
        c = lerp(srgb("#a8231c"), srgb("#d9432d"), 0.75 * q ** 2.2 + 0.35 * nz(p.x + seed, p.y, p.z, 5))
        c = lerp(c, srgb("#f0a05f"), max(0, (q - 0.90) / 0.12) * 0.65)
        return lerp(c, srgb("#8e1f1c"), 0.45 * max(0, nz(math.atan2(p.y, p.x) * 10, q * 1.5, seed)))
    grid("cap", 60, 180, cap_point, CAPS, cap_colour, top, ink=0.0026)
    folds = 92

    def gill_point(t, a):
        r0 = 0.27 + (cap_r * 0.985 - 0.27) * t
        fold = (abs(((a * folds / TAU) % 1) - 0.5) * 4 - 1) * 0.020 * math.sin(math.pi * min(t * 1.05 + 0.02, 1))
        return r0 * (1 + (rim(a) - 1) * t) * math.cos(a), r0 * (1 + (rim(a) - 1) * t) * math.sin(a), 0.075 * (1 - t) ** 1.5 - 0.040 * t + fold + 0.022 * math.sin(3 * a + seed + 1) * t
    g = grid("gills", 14, folds * 6, gill_point, GILL, lambda p: lerp(srgb("#a97a50"), srgb("#f7e3bd"), 0.5 + 24 * (p.z - 0.075 * (1 - min(1, max(0, (math.hypot(p.x, p.y) - .27) / (cap_r - .27)))) ** 1.5 + 0.03)), top, ink=0)
    g.data.flip_normals()

    if hollow:                                              # ragged skirt, like a little awning over the opening
        def skirt(t, a):
            hang = 0.075 + 0.022 * nz(math.cos(a) * 3, math.sin(a) * 3, 7) + 0.010 * math.sin(17 * a)
            r = 0.300 + 0.115 * t ** 0.8 + 0.008 * math.sin(26 * a) * t
            return r * math.cos(a), r * math.sin(a), 0.635 - hang * t ** 1.6
        o = grid("skirt", 10, 208, skirt, STEM, lambda p: lerp(srgb("#d8b988"), srgb("#fdf1d8"), (math.hypot(p.x, p.y) - 0.29) / 0.09), m, ink=0)
        th = o.modifiers.new("thick", "SOLIDIFY")
        th.thickness = 0.008

    rng = random.Random(int(seed * 10) + 5)
    count = 46 if hollow else 20
    for i in range(count):                                  # raised, crumbly patches
        t = 1 - 0.90 * math.sqrt((i + 0.5) / count)
        a = i * 2.39996 + rng.uniform(-0.25, 0.25)
        p, pa, pt = (Vector(cap_point(*q)) for q in ((t, a), (t, a + 0.02), (min(t + 0.02, 1), a)))
        nrm = (pa - p).cross(pt - p).normalized()
        s = cap_r * rng.uniform(0.030, 0.078) * (0.62 + 0.5 * t)
        o = ball("wart", WART, (0, 0, 0), (s, s * rng.uniform(0.7, 1), s * 0.42), ink=0)
        for v in o.data.vertices:
            v.co *= 1 + 0.30 * nz(v.co.x / s + i, v.co.y / s, v.co.z / s, 1.7)
        tint(o, lambda c, s=s: lerp(srgb("#d9b487"), srgb("#fff4dd"), 0.25 + 2.2 * c.z / s))
        ik = o.modifiers.new("ink", "SOLIDIFY")
        ik.thickness, ik.offset, ik.use_flip_normals, ik.material_offset, ik.use_rim = 0.0018, 1.0, True, 1, False
        o.matrix_world = top @ Matrix.Translation(p) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rng.uniform(0, 6), 4, "Z")
    return m


def ground():
    def point(t, a):
        r = max((1 - t), 1e-4) * (1 + 0.06 * math.sin(3 * a + 1) + 0.04 * math.sin(5 * a))
        x, y = 1.05 * r * math.cos(a), 1.36 * r * math.sin(a)
        edge = min(1, (t * 7)) ** 0.5
        return x, y, -0.075 + 0.075 * edge + 0.016 * nz(x, y, 0, 5) * edge
    grid("ground", 60, 160, point, SOIL, lambda p: lerp(srgb("#6f7f35"), srgb("#a9b254"), 0.5 + 0.8 * nz(p.x, p.y, 3, 7) + 0.5 * nz(p.x, p.y, 9, 24)), Matrix.Translation((0.12, 0, 0)), ink=0)


scene.eevee.use_raytracing = True                             # soft contact shade inside the hollow and below the cap
for attr, value in (("use_fast_gi", True), ("fast_gi_distance", 0.6)):
    if hasattr(scene.eevee, attr):
        setattr(scene.eevee, attr, value)
bpy.data.objects["floor"].location.z = -0.08
bpy.data.objects["floor"].scale = (40, 40, 1)
ground()
mushroom((0, 0, 0), 0, hollow=True)
mushroom((-0.10, 0.80, 0), 10, 0.36, seed=2.0, cap_h=0.52, cap_r=0.66, tall=1.15, lean=-7)
mushroom((0.22, 0.98, 0), -5, 0.21, seed=3.4, cap_h=0.60, cap_r=0.62, tall=1.2, lean=-10)
mushroom((0.02, -0.82, 0), 0, 0.25, seed=5.1, cap_h=0.58, cap_r=0.64, tall=1.25, lean=9)
rng = random.Random(11)
stone = natural("stone", 0.95, 0.6, 40)
for x, y, s in ((0.60, 0.03, 0.105), (0.80, -0.06, 0.085), (0.50, -0.30, 0.045), (0.53, 0.33, 0.055), (0.58, 0.41, 0.032)):
    o = ball("stone", stone, (0, 0, 0), (s, s * 1.25, s * 0.36), ink=0.0018)
    for v in o.data.vertices:
        v.co *= 1 + 0.16 * nz(v.co.x + x, v.co.y, v.co.z + y, 14)
    tint(o, lambda c, s=s: lerp(srgb("#8f8674"), srgb("#cfc4ab"), 0.5 + 1.2 * c.z / s))
    o.matrix_world = Matrix.Translation((x, y, 0.008))
tufts = []
for i in range(46):
    a = rng.uniform(0, TAU)
    r = rng.uniform(0.50, 0.98)
    x, y = 0.12 + r * 0.98 * math.cos(a), r * 1.28 * math.sin(a)
    if not (x > 0.25 and abs(y) < 0.42):
        tufts.append((x, y))
grass(9, tufts)
moss = paint("moss_tuft", "#8c9d40", 1.0)
for i in range(60):                                         # moss creeping up the foot
    a = rng.uniform(0.62, TAU - 0.62)
    s = rng.uniform(0.018, 0.045)
    ball("moss", moss, Vector((math.cos(a), math.sin(a), 0)) * (0.425 + 0.02 * rng.random()) + Vector((0, 0, rng.uniform(0, 0.05))), (s, s, s * 0.8), ink=0)


# --- things that make it a home ----------------------------------------------------------------
def block(name, at, size, mat, yaw=0.0, tip=0.0, colour=None):
    x, y, z = (q / 2 for q in size)
    v = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, 2 * z), (x, -y, 2 * z), (x, y, 2 * z), (-x, y, 2 * z)]
    f = [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if tip:
        v += [(-x, 0, 2 * z + tip), (x, 0, 2 * z + tip)]
        f += [(5, 6, 9), (7, 4, 8), (4, 5, 9, 8), (6, 7, 8, 9)]
    else:
        f.append((4, 5, 6, 7))
    o = add(name, v, f, mat, ink=0)
    if colour:
        tint(o, lambda p: srgb(colour))
    o.data.polygons.foreach_set("use_smooth", [False] * len(f))
    bv = o.modifiers.new("soft", "BEVEL")
    bv.width, bv.segments = min(size) * 0.22, 2
    s = o.modifiers.new("ink", "SOLIDIFY")
    s.thickness, s.offset, s.use_flip_normals, s.material_offset, s.use_rim = 0.0016, 1.0, True, 1, False
    o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    return o


WOOD = natural("door_wood", 0.80, 0.55, 30, (1, 1, 0.10))
IRON = paint("iron", "#4b423c", 0.55)
TIMBER = natural("timber", 0.85, 0.5, 30, (1, 1, 0.12))
for side in (-1, 1):                                         # low crooked fence on both sides of the path
    posts = [(0.86, 0.46), (0.83, 0.56), (0.78, 0.66), (0.71, 0.76), (0.62, 0.85)]
    for i, (x, y) in enumerate(posts):
        block("picket", (x, y * side, -0.01), (0.022, 0.050, 0.125 + 0.018 * (i % 2)), TIMBER, -14 * i * side + 3 * (-1) ** i, 0.028, ("#d9b483", "#cda573")[i % 2])
    for z in (0.045, 0.098):
        tube("rail", [(x - 0.016, y * side, z) for x, y in posts], 0.009, paint("rail", "#b98a57"))
post = Vector((0.66, -0.40, 0))                               # mailbox with the flag up: a letter for him
block("post", post, (0.030, 0.030, 0.17), TIMBER, 0, 0, "#a8733f")
box = [(0.052 * math.cos(math.pi * i / 12), 0.045 + 0.052 * math.sin(math.pi * i / 12)) for i in range(13)] + [(-0.052, 0.0), (0.052, 0.0)]
n = len(box)
o = add("mailbox", [(x, y, z) for x in (-0.075, 0.075) for y, z in box], [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], paint("mail_blue", "#7fb3bd", 0.6), ink=0.002)
o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
o.matrix_world = Matrix.Translation(post + Vector((0, 0, 0.165))) @ Matrix.Rotation(math.radians(16), 4, "Z")
block("letter", post + Vector((0.074, 0.020, 0.195)), (0.006, 0.050, 0.030), paint("letter", "#fffaf0"), 16)
block("flag_pole", post + Vector((0.02, 0.062, 0.20)), (0.008, 0.006, 0.075), paint("flag", "#d8432f"), 16)
block("flag", post + Vector((0.03, 0.066, 0.255)), (0.034, 0.006, 0.024), paint("flag", "#d8432f"), 60)

out = Vector((math.cos(math.radians(-47)), math.sin(math.radians(-47)), 0))      # lantern on a curled hook
arm = [out * (0.33 + 0.17 * t) + Vector((0, 0, 0.455 + 0.030 * math.sin(math.pi * t))) for t in [i / 10 for i in range(11)]]
tube("hook", arm + [arm[-1] + Vector((0, 0, -0.018))], 0.0055, IRON)
lamp = arm[-1] + Vector((0, 0, -0.130))
lathe("lamp_foot", [(0.001, 0), (0.030, 0), (0.030, 0.012), (0.022, 0.016)], IRON, lamp, 20)
lathe("lamp_glass", [(0.020, 0.014), (0.031, 0.030), (0.033, 0.050), (0.026, 0.076)], paint("glow", "#ffd36b", glow=1.3), lamp, 20, ink=0.0012)
lathe("lamp_roof", [(0.040, 0.076), (0.034, 0.086), (0.012, 0.104), (0.006, 0.114), (0.001, 0.115)], IRON, lamp, 20)
light = bpy.data.lights.new("lamp", "POINT")
light.energy, light.color, light.shadow_soft_size = 0.9, (1.0, 0.72, 0.36), 0.04
lo = bpy.data.objects.new("lamp", light)
lo.location = lamp + Vector((0.05, 0, 0.045))
scene.collection.objects.link(lo)

stalk = paint("stalk", "#7f9a3f")
for i, (x, y, h, s, c) in enumerate(((0.52, -0.52, 0.13, 0.026, "#ffd9e0"), (0.60, -0.58, 0.095, 0.022, "#fff6e2"), (0.46, -0.61, 0.17, 0.027, "#fff6e2"), (0.50, 0.52, 0.12, 0.024, "#cfc3f0"),
                                      (0.58, 0.60, 0.16, 0.027, "#ffd9e0"), (0.66, 0.53, 0.09, 0.021, "#fff6e2"), (0.93, -0.72, 0.07, 0.020, "#cfc3f0"), (0.96, 0.70, 0.08, 0.021, "#ffd9e0"), (0.99, 0.60, 0.06, 0.018, "#fff6e2"))):
    bend = 0.02 * (-1) ** i
    tube("stalk", [(x, y + bend * t * t, h * t) for t in [j / 5 for j in range(6)]], 0.0038, stalk, 0)
    ball("leaf", stalk, (x, y + 0.016, h * 0.35), (0.020, 0.009, 0.004), (0.3, 0.6, 0.8), 0)
    blossom(Matrix.Translation((x, y + bend, h)), (0, 0, 0), (0.9, 0.1 * (-1) ** i, 0.55), s, c)
for x, y, s in ((0.97, 0.05, 0.075), (0.93, -0.16, 0.045), (0.90, 0.20, 0.050)):       # the path goes on toward you
    o = ball("stone", stone, (0, 0, 0), (s, s * 1.3, s * 0.30), ink=0.0018)
    tint(o, lambda c, s=s: lerp(srgb("#8f8674"), srgb("#cfc4ab"), 0.5 + 1.2 * c.z / s))
    o.matrix_world = Matrix.Translation((x, y, 0.002))
bowl = Vector((0.84, -0.36, 0.0))                              # berries for later
lathe("bowl", [(0.030, 0.0), (0.050, 0.012), (0.060, 0.036), (0.054, 0.036), (0.044, 0.018), (0.001, 0.014)], paint("bowl", "#c98d55"), bowl, 28)
berry = paint("berry", "#c8324a", 0.35)
for i in range(9):
    a = 2.4 * i
    r = 0.012 * math.sqrt(i) * 1.05
    ball("berry", berry, bowl + Vector((r * math.cos(a), r * math.sin(a), 0.046 - 0.012 * (r / 0.036) ** 2)), (0.0145,) * 3, ink=0.0012)

snail(Matrix.Translation((0.90, 0.36, 0.004)) @ Matrix.Rotation(math.radians(-62), 4, "Z"))     # the "big monster"

ONLY = sys.argv[sys.argv.index("--") + 3:]                   # stage names, to render in parallel
SERIOUS, BOY = EYES / "squint.png", EYES / "boy.png"
STERN = str(EYES / "body_serious")
veil = bpy.data.materials.new("shade")
veil.use_nodes = True
nodes, links = veil.node_tree.nodes, veil.node_tree.links
b = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value, b.inputs["Alpha"].default_value, b.inputs["Roughness"].default_value = srgb("#1c0f08"), 0.62, 1.0
veil.surface_render_method = "BLENDED"
shade = add("veil", [(0.335, *hole(TAU * i / 48, 0.008)) for i in range(48)], [tuple(range(48))], veil, ink=0)


def door(angle):
    """Plank door in the shape of the hollow, hinged on the right. 0 is closed."""
    ring = [hole(TAU * i / 256, -0.004) for i in range(256)]
    hinge, half = 0.236, HOLE_W * 1.0
    m = Matrix.Translation((0.392, hinge, 0)) @ Matrix.Rotation(math.radians(angle), 4, "Z")

    def ends(y):
        up = min((q for q in ring if q[1] > HOLE_Z), key=lambda q: abs(q[0] - y))[1]
        return min((q for q in ring if q[1] < HOLE_Z), key=lambda q: abs(q[0] - y))[1], up

    def slab(name, outline, x0, x1, mat, colour=None):
        n = len(outline)
        v = [(x, y - hinge, z) for x in (x0, x1) for y, z in outline]
        f = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        o = add(name, v, f, mat, ink=0.0016)
        o.data.polygons.foreach_set("use_smooth", [False] * len(f))
        if colour:
            tint(o, colour)
        o.matrix_world = m
    count, shades = 5, ("#a8703d", "#b98049", "#9c6535", "#b47a43", "#a56c3a")
    for i in range(count):
        a, b = -half + 2 * half * i / count + 0.0018, -half + 2 * half * (i + 1) / count - 0.0018
        ys = [a + (b - a) * j / 6 for j in range(7)]
        e = [ends(y) for y in ys]
        slab("plank", [(y, q[0]) for y, q in zip(ys, e)] + [(y, q[1]) for y, q in reversed(list(zip(ys, e)))], -0.012, 0.012, WOOD, lambda p, c=srgb(shades[i]): c)
    for z in (HOLE_Z - 0.095, HOLE_Z + 0.095):                 # cross bars inside, iron straps at the hinge
        w = 0.165
        slab("bar", [(-w, z - 0.017), (w, z - 0.017), (w, z + 0.017), (-w, z + 0.017)], -0.027, -0.012, WOOD, lambda p: srgb("#8d5a2f"))
        slab("strap", [(0.05, z - 0.008), (hinge, z - 0.010), (hinge, z + 0.010), (0.05, z + 0.008)], -0.031, -0.027, IRON)
        slab("strap", [(0.02, z - 0.010), (hinge, z - 0.012), (hinge, z + 0.012), (0.02, z + 0.010)], 0.012, 0.017, IRON)
    for x in (-0.034, 0.030):
        o = ball("knob", paint("brass", "#d9a441", 0.35), (0, 0, 0), (0.015,) * 3)
        o.matrix_world = m @ Matrix.Translation((x, -0.150 - hinge, HOLE_Z))


def stage(name, body, eyes, at, yaw, shy, shots, swing=122, roll=0):
    if ONLY and name not in ONLY:
        return
    before = set(bpy.data.objects)
    spriglet(name, body, eyes, 0, at, yaw, roll=roll)
    door(swing)
    shade.hide_render = not shy
    for s in shots:
        shoot(*s)
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)


def panel(name):
    return name, (0, 0, 0.44), 0, 5, 1.62, (900, 900)


stage("peek", STERN, SERIOUS, (0.17, 0, 0.035), 0, False, [("mushroom", (0, 0.03, 0.44), 6, 5, 2.45, (1800, 1130)), panel("stage2"), ("serious", (0.3, 0, 0.29), 0, 3, 0.80, (1200, 900))], roll=5)
stage("shy", STERN, SERIOUS, (0.04, 0, -0.03), 0, True, [panel("stage1")], swing=58)
stage("friend", "body_BC01_PT02", BOY, (0.72, 0.0, 0.01), 6, False, [panel("stage3")])
print("home rendered")
