"""Concept scene: full costumes, sewn as one soft shape around his body. Preview only.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_costumes.py -- OUTPUT_FOLDER EYE_FOLDER [names]

Every suit is a distance field (his body plus padding, sleeves, ears ...) with a hole for the face,
turned into one smooth mesh. Nothing is cut off with a hard edge.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403

ONLY = sys.argv[sys.argv.index("--") + 3:]
bpy.data.objects["floor"].scale = (40, 40, 1)
SKIN = {1: "#c9bd4e", 2: "#f7d774", 3: "#f69a80", 4: "#a3cfc8"}
CREAM = srgb("#fff3dc")


def plush(name, rough=0.95, bump=0.16, scale=260, sheen=0.5):
    m = natural(name, rough, bump, scale)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Sheen Weight"].default_value, b.inputs["Sheen Roughness"].default_value = sheen, 0.6
    return m


PLUSH, RUBBER, NYLON = plush("plush"), plush("rubber", 0.33, 0.0, 30, 0), plush("nylon", 0.45, 0.05, 60, 0.1)

# --- his body as a smooth distance around the core ----------------------------------------
CORE = np.asarray(P.CORE, float)
NE, NA = 91, 180
_e, _a = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, NE), TAU * np.arange(NA) / NA, indexing="ij")
_d = np.stack([np.cos(_e) * np.cos(_a), np.cos(_e) * np.sin(_a), np.sin(_e)], -1).reshape(-1, 3)
RADIUS = np.linalg.norm(P.body().hit(np.broadcast_to(CORE, _d.shape), _d) - CORE, axis=1).reshape(NE, NA)
for _ in range(10):                                                                     # padding hides the small bumps
    RADIUS = (RADIUS + np.roll(RADIUS, 1, 1) + np.roll(RADIUS, -1, 1) + np.vstack([RADIUS[:1], RADIUS[:-1]]) + np.vstack([RADIUS[1:], RADIUS[-1:]])) / 5


def polar(p):
    q = p - CORE
    r = np.maximum(np.linalg.norm(q, axis=-1), 1e-6)
    return r, np.arcsin(np.clip(q[..., 2] / r, -1, 1)), np.arctan2(q[..., 1], q[..., 0])


def padded(p):
    """Distance to his smoothed body."""
    r, e, a = polar(p)
    y, x = (e / np.pi + 0.5) * (NE - 1), (a % TAU) / TAU * NA
    i, j = np.minimum(y.astype(int), NE - 2), x.astype(int) % NA
    u, v, k = y - i, x - np.floor(x), (j + 1) % NA
    R = (RADIUS[i, j] * (1 - v) + RADIUS[i, k] * v) * (1 - u) + (RADIUS[i + 1, j] * (1 - v) + RADIUS[i + 1, k] * v) * u
    return r - R


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def egg_at(p, c, r, turn=None):
    q = p - np.asarray(c, float)
    if turn is not None:
        q = q @ np.array(turn.to_3x3())
    r = np.asarray(r, float)
    k = np.linalg.norm(q / r, axis=-1)
    return (k - 1) * r.min()


def pill(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * (b - a), axis=-1) - (ra + (rb - ra) * t)


def both(p):
    return np.stack([p[..., 0], np.abs(p[..., 1]), p[..., 2]], -1)


EYE, GAZE = (np.asarray(q, float) for q in P.eye_frame()[:2])


def face_hole(p, grow=0.0):
    """Opening that hugs both eyes and the mouth."""
    m = both(p)
    eyes = np.linalg.norm(m - EYE - GAZE * 0.012, axis=-1) - P.EYE_R * 1.17 - grow
    mouth = egg_at(p, (EYE[0] + 0.045, 0, EYE[2] - 0.004), (0.110, 0.100, P.EYE_R * 1.16 + grow))
    return smin(eyes, mouth, 0.040)


def mesh_of(f, step=0.0032, lo=(-0.27, -0.29, 0.0), hi=(0.27, 0.29, 0.50)):
    """Naive surface nets, then pulled onto the exact surface."""
    ax = [np.arange(l - 2 * step, h + 2 * step, step) for l, h in zip(lo, hi)]
    F = np.concatenate([f(np.stack(np.meshgrid(ax[0][i:i + 24], ax[1], ax[2], indexing="ij"), -1)) for i in range(0, len(ax[0]), 24)])
    inside, origin = F < 0, np.array([q[0] for q in ax])
    n = np.array(F.shape) - 1
    total, count = np.zeros((*n, 3), np.float32), np.zeros(n, np.int8)
    corner = lambda G, c: G[c[0]:c[0] + n[0], c[1]:c[1] + n[1], c[2]:c[2] + n[2]]
    for axis in range(3):
        for s in range(4):
            c = [0, 0, 0]
            c[(axis + 1) % 3], c[(axis + 2) % 3] = s & 1, s >> 1
            d = list(c)
            d[axis] = 1
            A, B = corner(F, c), corner(F, d)
            cut = (A < 0) != (B < 0)
            t = np.where(cut, A / np.where(cut, A - B, 1), 0)
            for k in range(3):
                total[..., k] += np.where(cut, t if k == axis else c[k], 0)
            count += cut
    used = count > 0
    number = np.full(n, -1)
    number[used] = np.arange(used.sum())
    v = origin + (np.argwhere(used) + total[used] / count[used][:, None]) * step
    faces = []
    for axis in range(3):
        b, c = (axis + 1) % 3, (axis + 2) % 3
        A = np.moveaxis(inside, (axis, b, c), (0, 1, 2))
        N = np.moveaxis(number, (axis, b, c), (0, 1, 2))
        a0, a1 = A[:-1, 1:-1, 1:-1], A[1:, 1:-1, 1:-1]
        i, j, k = np.nonzero(a0 != a1)
        q = np.stack([N[i, j, k], N[i, j + 1, k], N[i, j + 1, k + 1], N[i, j, k + 1]], 1)
        flip = ~a0[i, j, k]
        q[flip] = q[flip][:, ::-1]
        faces.append(q)
    for _ in range(3):
        g = np.stack([f(v + 1e-3 * np.eye(3)[i]) - f(v - 1e-3 * np.eye(3)[i]) for i in range(3)], -1) / 2e-3
        v -= np.clip(f(v)[:, None] * g / np.maximum((g * g).sum(1), 0.2)[:, None], -step, step)
    return v, np.concatenate(faces)


def sew(name, f, colour, mat, ink=0.0020, **kw):
    """colour takes all points at once and returns an array of colours."""
    v, faces = mesh_of(f, **kw)
    o = add(name, v.tolist(), faces.tolist(), mat, ink=ink)
    c = np.ones((len(v), 4), np.float32)
    c[:, :3] = colour(v)[:, :3]
    o.data.color_attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
    return o


def front_of(f, y, z, out=0.0):
    q = np.array([[x, y, z] for x in np.linspace(0.30, -0.05, 500)])
    return Vector(q[np.argmax(f(q) < 0)]) + Vector((out, 0, 0))


def flat(c):
    return lambda p: np.tile(np.array(srgb(c)), (len(p), 1))


def mix(a, b, w):
    return a * (1 - w[:, None]) + b * w[:, None]


def step(a, b, x):
    return P.smooth(a, b, x)


# --- arms: a chubby sleeve with a cuff and a round hand ------------------------------------
SHOULDER = np.array([0.055, 0.150, 0.128])


def bare_arms():
    """Take his own arms off; they sit too close to the body for a padded suit."""
    o = next(q for q in bpy.data.objects if q.get("spriglet_link") == "spriglet_body" and not q.hide_render)
    v = np.array([tuple(q.co) for q in o.data.vertices])
    gone = {i for part in islands(o.data) if len(part) < 0.4 * len(v) and np.ptp(v[part][:, 1]) < 0.15 and v[part][:, 2].mean() > 0.06 for i in part}
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[b.verts[i] for i in gone], context="VERTS")
    b.to_mesh(o.data)
    b.free()


def hands(left, right, frog, cuff, mat=None):
    skin_m = paint("hand", SKIN[frog])
    for end in (left, right):
        end = np.asarray(end, float)
        s = SHOULDER * [1, np.sign(end[1]), 1]
        d = (end - s) / np.linalg.norm(end - s)
        ball("hand", skin_m, Vector(end + d * 0.022), (0.0240, 0.0255, 0.0270), Vector(d))
        if cuff:
            q = Vector(d).to_track_quat("Z", "Y").to_matrix()
            pts = [Vector(end + d * 0.008) + q @ Vector((0.0245 * math.cos(TAU * i / 32), 0.0245 * math.sin(TAU * i / 32), 0)) for i in range(33)]
            tint(tube("cuff", pts, 0.0105, mat or PLUSH, 0.0016, 12), lambda p: srgb(cuff))


def with_arms(f, left, right, ra=0.036, rb=0.031, k=0.030):
    def g(p):
        d = f(p)
        for end in (left, right):
            d = smin(d, pill(p, SHOULDER * [1, np.sign(end[1]), 1], end, ra, rb), k)
        return d
    return g


def opened(f, hole=face_hole, soft=0.014, floor=0.016):
    """Cut the face hole and round off the bottom."""
    return lambda p: smax(smax(f(p), -hole(p), soft), floor - p[..., 2], 0.016)


def rim(hole_grow, thick):
    """Points along the edge of the face hole on the padded surface, for fur or piping."""
    pts = []
    c = CORE + np.array([0, 0, EYE[2] - CORE[2]])
    for i in range(128):
        t = TAU * i / 128
        side, up = math.cos(t), math.sin(t)
        lo, hi = 0.0, math.radians(125)
        ray = lambda th: np.array([math.cos(th), math.sin(th) * side, math.sin(th) * up])

        def on(th):
            s = np.linspace(0.02, 0.36, 170)
            q = c + ray(th) * s[:, None]
            return q[np.argmin(np.abs(padded(q) - thick))]
        for _ in range(22):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if face_hole(on(mid)[None], hole_grow)[0] < 0 else (lo, mid)
        pts.append(on(lo))
    pts = np.array(pts)
    for _ in range(4):
        pts = (np.roll(pts, 1, 0) + 2 * pts + np.roll(pts, -1, 0)) / 4
    return pts


def piping(thick, r, colour, mat, grow=0.004):
    p = rim(grow, thick)
    return tint(tube("rim", [Vector(q) for q in p] + [Vector(p[0])], r, mat, 0.0016, 14), lambda q: srgb(colour))


REST = ([0.158, 0.196, 0.092], [0.158, -0.196, 0.092])
CHEER = ([0.112, 0.214, 0.158], [0.112, -0.214, 0.158])
WAVE = (CHEER[0], REST[1])


def pumpkin():
    ribs = lambda a: np.abs(np.cos(4.5 * a)) ** 0.7

    def shell(p):
        _, e, a = polar(p)
        w = np.cos(np.clip(e, -1.5, 1.5)) ** 0.6
        return padded(p) - 0.014 - (0.020 * ribs(a) + 0.010 * (1 - np.abs(p[..., 2] - 0.12) / 0.2)) * w
    orange, deep = (np.array(srgb(c)) for c in ("#fb9a3c", "#dc6a1e"))
    sew("pumpkin", opened(shell), lambda p: mix(deep, orange, np.clip(0.1 + 1.15 * ribs(polar(p)[2]), 0, 1)), PLUSH)
    for end in CHEER:
        s = SHOULDER * [1, np.sign(end[1]), 1]
        sew("sleeve", lambda p: pill(p, s, end, 0.036, 0.030), flat("#8db54b"), PLUSH)
    hands(*CHEER, 1, "#6f9438")
    top = 0.372
    green = paint("stem", "#7d9f3c")
    sew("stem", lambda p: smin(pill(p, (-0.02, 0, top - 0.012), (-0.022, 0.016, top + 0.046), 0.020, 0.013), egg_at(p, (-0.02, 0, top - 0.010), (0.046, 0.046, 0.010)), 0.022), flat("#7d9f3c"), PLUSH, lo=(-0.09, -0.07, top - 0.03), hi=(0.05, 0.08, top + 0.07), step=0.0025)
    for s, a in ((1, 0.75), (-1, -0.55)):
        leaf(Vector((0.004, 0.018 * s, top - 0.002)), a, 0.092, green)
    tube("curl", [(-0.010 + 0.012 * math.cos(11 * t), -0.022 - 0.062 * t, top + 0.004 + 0.034 * t + 0.012 * math.sin(11 * t)) for t in [i / 60 for i in range(61)]], 0.0036, green, 0.001)


def leaf(at, turn, length, mat, droop=16):
    pts = [(length * (t + 0), 0.32 * length * math.sin(math.pi * t ** 0.8) * s, 0.10 * length * math.sin(math.pi * t) - 0.05 * length * abs(s) ** 2 * math.sin(math.pi * t)) for t in [i / 16 for i in range(17)] for s in (-1, -0.5, 0, 0.5, 1)]
    o = add("leaf", pts, [(i * 5 + j, i * 5 + 5 + j, i * 5 + 6 + j, i * 5 + 1 + j) for i in range(16) for j in range(4)], mat, ink=0)
    s = o.modifiers.new("t", "SOLIDIFY")
    s.thickness = 0.006
    o.matrix_basis = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(math.radians(droop), 4, "Y")


def belly_spot(p, w=0.080, h=0.062, z=0.088, soft=0.006):
    k = np.sqrt((p[:, 1] / w) ** 2 + ((p[:, 2] - z) / h) ** 2)
    return step(1.0, 1.0 - soft / h * 1.2, k) * (p[:, 0] > 0.03)


def dragon():
    spikes = [(math.radians(d), s) for d, s in ((74, 0.80), (100, 1.0), (126, 1.1), (152, 1.1), (178, 1.0), (203, 0.8))]
    seats = []
    for t, s in spikes:
        d = np.array([math.cos(t), 0, math.sin(t)])
        q = CORE + d * np.linspace(0.05, 0.36, 300)[:, None]
        seats.append((q[np.argmin(np.abs(padded(q) - 0.020))], d, s))

    def points(p):
        return np.min([pill(p, c - d * 0.008, c + d * 0.030 * s, 0.021 * s, 0.006) + 0 * p[..., 0] for c, d, s in seats], 0)

    def horns(p):
        m = both(p)
        return smin(pill(m, (-0.010, 0.074, 0.325), (-0.018, 0.098, 0.362), 0.0165, 0.0125), pill(m, (-0.018, 0.098, 0.362), (-0.006, 0.108, 0.392), 0.0125, 0.0050), 0.008)

    def nose(p):
        return egg_at(p, (0.108, 0, 0.300), (0.050, 0.062, 0.030))
    base = lambda p: smin(padded(p) - 0.020 - 0.010 * np.exp(-((p[..., 2] - 0.09) / 0.07) ** 2), smin(egg_at(both(p), (0.040, 0.060, 0.352), (0.027, 0.025, 0.028)), nose(p) + 0.004, 0.02), 0.030)
    f = with_arms(opened(base), *WAVE)
    teal, light, cream, line = (np.array(srgb(c)) for c in ("#5fc4ad", "#86d8c2", "#fff0c4", "#f0cf92"))

    def colour(p):
        c = mix(teal, light, step(0.05, 0.30, p[:, 2]))
        spot = belly_spot(p)
        lines = np.exp(-(((p[:, 2] - 0.020) % 0.0235 - 0.0117) / 0.0016) ** 2)
        return mix(c, mix(cream, line, lines), spot)
    sew("dragon", f, colour, PLUSH)
    sew("spikes", points, flat("#ffb066"), PLUSH, lo=(-0.29, -0.05, 0.04), hi=(0.12, 0.05, 0.42), step=0.0026)
    sew("horns", horns, flat("#fff0c4"), PLUSH, lo=(-0.05, -0.14, 0.30), hi=(0.03, 0.14, 0.41), step=0.0024)
    dot, glint = paint("dot", "#2e2320", 0.25), paint("glint", "#ffffff", glow=0.4)
    for s in (1, -1):
        ball("eye", dot, front_of(base, 0.060 * s, 0.360), (0.0125, 0.0145, 0.0055), (1, 0.25 * s, 0.25), ink=0)
        ball("glint", glint, front_of(base, 0.056 * s, 0.366, 0.0065), (0.0044,) * 3, ink=0)
        ball("nostril", paint("nostril", "#3a917e"), front_of(base, 0.016 * s, 0.326), (0.0040, 0.0050, 0.0025), (1, 0, 0.5), ink=0)
        wing(Vector((-0.115, 0.135 * s, 0.170)), s)
    hands(*WAVE, 3, "#fff0c4")


def wing(at, s):
    f = lambda p: smin(smin(egg_at(p, (0, 0.045 * s, 0.040), (0.010, 0.050, 0.024), Matrix.Rotation(math.radians(38 * s), 3, "X")), egg_at(p, (0, 0.050 * s, 0.010), (0.010, 0.046, 0.020), Matrix.Rotation(math.radians(4 * s), 3, "X")), 0.010), egg_at(p, (0, 0.038 * s, -0.014), (0.009, 0.034, 0.016), Matrix.Rotation(math.radians(-24 * s), 3, "X")), 0.010)
    sew("wing", f, flat("#ffb066"), PLUSH, lo=(-0.03, -0.12, -0.05), hi=(0.03, 0.12, 0.10), step=0.0028).location = at


def bunny():
    def ears(p):
        up = pill(p, (-0.020, 0.052, 0.320), (-0.030, 0.085, 0.440), 0.026, 0.030)
        fold = smin(pill(p, (-0.020, -0.052, 0.320), (-0.022, -0.082, 0.400), 0.026, 0.029), pill(p, (-0.022, -0.082, 0.400), (0.018, -0.150, 0.372), 0.029, 0.026), 0.016)
        flatten = 1.0
        return np.minimum(up, fold) * flatten
    base = lambda p: smin(padded(p) - 0.022 - 0.012 * np.exp(-((p[..., 2] - 0.08) / 0.07) ** 2), ears(p), 0.022)
    f = with_arms(opened(base), *REST)
    pink, cream, inner = (np.array(srgb(c)) for c in ("#ffc1cf", "#fff6ea", "#ff9db4"))

    def colour(p):
        c = np.tile(pink, (len(p), 1))
        c = mix(c, np.tile(cream, (len(p), 1)), belly_spot(p, 0.086, 0.066, 0.086))
        up = np.sqrt(((p[:, 1] - 0.052 - (p[:, 2] - 0.320) * 0.275) / 0.0165) ** 2 + ((p[:, 2] - 0.408) / 0.052) ** 2)
        tip = np.sqrt((((p[:, 1] + 0.118) * 0.92 + (p[:, 2] - 0.388) * 0.38) / 0.036) ** 2 + (((p[:, 2] - 0.388) * 0.92 - (p[:, 1] + 0.118) * 0.38) / 0.0145) ** 2)
        k = np.maximum(step(1.0, 0.86, up), step(1.0, 0.84, tip)) * (p[:, 0] > -0.016)
        return mix(c, np.tile(inner, (len(p), 1)), k)
    sew("bunny", f, colour, PLUSH)
    sew("tail", lambda p: egg_at(p, (-0.235, 0, 0.075), (0.036, 0.040, 0.038)) - 0.003 * np.sin(150 * p[..., 0]) * np.sin(150 * p[..., 1]) * np.sin(150 * p[..., 2]), flat("#fff6ea"), PLUSH, lo=(-0.28, -0.05, 0.03), hi=(-0.19, 0.05, 0.12))
    hands(*REST, 4, "#fff6ea")
    bow(Vector((0.176, 0, 0.142)), 0.030, "#8fb8f0")


def bow(at, s, colour):
    def f(p):
        m = both(p)
        loop = egg_at(m, (0, 0.80 * s, 0.10 * s), (0.36 * s, 0.74 * s, 0.50 * s), Matrix.Rotation(math.radians(14), 3, "X"))
        dent = egg_at(m, (0.34 * s, 0.78 * s, 0.10 * s), (0.20 * s, 0.44 * s, 0.20 * s))
        return smin(smax(loop, -dent, 0.2 * s), egg_at(p, (0.10 * s, 0, 0), (0.36 * s, 0.30 * s, 0.34 * s)), 0.05 * s)
    sew("bow", f, flat(colour), PLUSH, lo=(-0.6 * s, -1.8 * s, -1.0 * s), hi=(0.7 * s, 1.8 * s, 1.1 * s), step=s / 14, ink=0.0014).location = at


def snow():
    """Puffy winter coat with a furry hood."""
    def quilt(p):
        _, e, a = polar(p)
        z = p[..., 2]
        row = np.abs(np.sin(np.pi * (z - 0.012) / 0.054)) ** 0.55
        return row * (1 - step(0.165, 0.195, z)) + 0.72 * step(0.165, 0.195, z)
    base = lambda p: padded(p) - 0.013 - 0.021 * quilt(p)
    f = with_arms(opened(base), *REST, 0.041, 0.037, 0.020)
    red, deep = np.array(srgb("#7fa6ee")), np.array(srgb("#5b80d0"))
    sew("coat", f, lambda p: mix(deep, red, np.clip(0.15 + 1.1 * quilt(p), 0, 1)), NYLON)
    fur(rim(0.021, 0.032), 0.0190, "#fff8ec")
    hands(*REST, 2, None)
    for end in REST:
        s = SHOULDER * [1, np.sign(end[1]), 1]
        d = (np.array(end) - s) / np.linalg.norm(np.array(end) - s)
        q = Vector(d).to_track_quat("Z", "Y").to_matrix()
        fur(np.array([np.array(end) + d * 0.006 + np.array(q @ Vector((0.028 * math.cos(TAU * i / 40), 0.028 * math.sin(TAU * i / 40), 0))) for i in range(40)]), 0.0125, "#fff8ec")
    gold = paint("toggle", "#ffd257", 0.4)
    for z in (0.147, 0.093, 0.039):
        q = np.array([[x, 0, z] for x in np.linspace(0.08, 0.26, 200)])
        ball("toggle", gold, Vector(q[np.argmin(np.abs(base(q)))]), (0.0125, 0.0125, 0.0060), (1, 0, 0), 0.0014)


def fur(path, r, colour):
    """Fluffy trim: one soft tube with many little tufts, melted together."""
    rng = np.random.default_rng(4)
    loop = np.vstack([path, path[:1]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))])
    n = int(run[-1] / r * 11)
    centre = np.stack([np.interp(np.linspace(0, run[-1], n, endpoint=False), run, loop[:, k]) for k in range(3)], -1)
    away = rng.normal(size=(n, 3))
    tuft = centre + away / np.linalg.norm(away, axis=1)[:, None] * r * 0.62
    size = r * rng.uniform(0.40, 0.52, n)

    def f(p):
        flat_p = p.reshape(-1, 3)
        out = np.empty(len(flat_p))
        for i in range(0, len(flat_p), 40000):
            q = flat_p[i:i + 40000].astype(np.float32)
            d = np.sqrt(((q[:, None] - tuft[None]) ** 2).sum(-1)) - size
            m = d.min(1)
            out[i:i + 40000] = m - 0.10 * r * np.log(np.exp(-(d - m[:, None]) / (0.10 * r)).sum(1))      # melt the tufts
        return out.reshape(p.shape[:-1])
    sew("fur", f, flat(colour), PLUSH, ink=0.0016, step=0.0034, lo=path.min(0) - 2 * r, hi=path.max(0) + 2 * r)


def bee():
    band = lambda z: np.sin(np.pi * (z - 0.036) / 0.040)
    base = lambda p: padded(p) - 0.020 - 0.014 * np.exp(-((p[..., 2] - 0.09) / 0.07) ** 2)
    f = with_arms(opened(base), *CHEER)
    yellow, brown = np.array(srgb("#ffd35a")), np.array(srgb("#6b4630"))

    def colour(p):
        body_only = step(0.052, 0.040, padded(p))
        return mix(yellow, brown, step(-0.12, 0.12, -band(p[:, 2])) * step(0.158, 0.154, p[:, 2]) * body_only)
    sew("bee", f, colour, PLUSH)
    hands(*CHEER, 1, "#6b4630")
    dark = paint("feeler", "#6b4630")
    for s in (1, -1):
        tube("feeler", [(-0.004 + 0.030 * t * t, s * (0.042 + 0.050 * t), 0.326 + 0.085 * t - 0.018 * t * t) for t in [i / 14 for i in range(15)]], 0.0052, dark, 0.0012, 10)
        ball("feeler_tip", paint("tip", "#ffb84d"), (0.026, s * 0.092, 0.396), (0.0165,) * 3)
        wingm = paint("bee_wing", "#eaf6ff", 0.4)
        for z, k, deg in ((0.215, 1.0, 34), (0.160, 0.74, -6)):
            o = ball("wing", wingm, (0, 0, 0), (0.011 * k, 0.062 * k, 0.042 * k), ink=0.0020)
            o.matrix_basis = Matrix.Translation((-0.110, s * 0.146, z)) @ Matrix.Rotation(math.radians(deg * s), 4, "X") @ Matrix.Translation((0, s * 0.052 * k, 0))


def rain():
    def base(p):
        flare = 0.022 * step(0.13, 0.03, p[..., 2])
        a = polar(p)[2]
        return padded(p) - 0.017 - flare - 0.004 * step(0.12, 0.03, p[..., 2]) * np.sin(7 * a)
    arms_at = ([0.166, 0.196, 0.110], REST[1])
    f = with_arms(opened(base, floor=0.030), *arms_at, 0.037, 0.036)
    sew("raincoat", f, flat("#ffd23f"), RUBBER)
    piping(0.019, 0.0085, "#ffdf70", RUBBER)
    hands(*arms_at, 1, "#ffdf70", RUBBER)
    q = lambda y, z: np.array([[x, y, z] for x in np.linspace(0.06, 0.28, 240)])
    on = lambda y, z: Vector(q(y, z)[np.argmin(np.abs(base(q(y, z))))])
    tube("seam", [on(0, z) for z in np.linspace(0.042, 0.140, 24)], 0.0020, paint("seam", "#e0a42a"), 0)
    for z in (0.122, 0.090, 0.058):
        ball("button", paint("button", "#ffffff", 0.3), on(0.016, z), (0.0095, 0.0095, 0.0050), (1, 0.1, 0.1), 0.0013)
    top, hand = Vector((0.000, 0.085, 0.452)), Vector((0.186, 0.212, 0.104))
    turn = Matrix.Rotation(math.radians(-10), 4, "X") @ Matrix.Rotation(math.radians(20), 4, "Y")

    def pad(p):
        r, a = np.hypot(p[..., 0], p[..., 1]), np.arctan2(p[..., 1], p[..., 0])
        edge = 0.150 * (1 + 0.035 * np.cos(9 * a)) * (1 - 0.30 * np.exp(-((np.abs(a) - np.pi) / 0.16) ** 2))
        dome = 0.034 - 1.9 * r ** 2 + 0.0030 * np.abs(np.cos(4.5 * a)) * np.clip(r / 0.1, 0, 1)
        return smax(np.abs(p[..., 2] - dome) - 0.0055, (r - edge) * 0.8, 0.006)
    light, dark = np.array(srgb("#a9d162")), np.array(srgb("#7ca943"))
    sew("pad", pad, lambda p: mix(dark, light, np.clip(0.1 + 1.5 * np.abs(np.cos(4.5 * np.arctan2(p[:, 1], p[:, 0]))) ** 0.5 + step(0.03, 0.0, np.hypot(p[:, 0], p[:, 1])), 0, 1)), PLUSH, lo=(-0.17, -0.17, -0.04), hi=(0.17, 0.17, 0.06), step=0.0026).matrix_basis = Matrix.Translation(top) @ turn
    end = Matrix.Translation(top) @ turn @ Vector((0, 0, 0.030))
    mid = Vector((0.150, 0.250, 0.300))
    tube("stalk", [hand * (1 - t) ** 2 + mid * 2 * t * (1 - t) + end * t * t for t in [i / 30 for i in range(31)]], 0.0070, paint("stalk", "#7ca943"), 0.0016, 12)
    drop = paint("drop", "#9fd8f5", 0.15)
    for x, y, z in ((0.1, 0.250, 0.330), (0.1, -0.205, 0.420), (0.1, -0.255, 0.300)):
        ball("drop", drop, (x, y, z), (0.0085, 0.0085, 0.0115))


def sweater():
    """Chunky knit with a rolled collar."""
    ridge = lambda p: 0.0016 * np.abs(np.sin(34 * polar(p)[2])) * step(0.02, 0.05, p[..., 2])
    collar = lambda p: p[..., 2] - 0.158 - 0.10 * np.clip(-p[..., 0], -0.05, 0.2)
    base = lambda p: padded(p) - 0.012 - 0.008 * np.exp(-((p[..., 2] - 0.085) / 0.06) ** 2) - ridge(p)
    f = with_arms(lambda p: smax(smax(base(p), collar(p), 0.018), 0.022 - p[..., 2], 0.018), *REST, 0.035, 0.031)
    blue, cream = np.array(srgb("#6fb0c8")), np.array(srgb("#fff3dc"))
    bands = lambda z: np.maximum(np.exp(-((z - 0.092) / 0.0085) ** 8), np.exp(-((z - 0.064) / 0.0050) ** 8))
    sew("sweater", f, lambda p: mix(blue, cream, bands(p[:, 2]) * step(0.045, 0.034, padded(p))), PLUSH)
    ring = []
    for a in TAU * np.arange(121) / 120:
        q = np.array([[r * math.cos(a), r * math.sin(a), 0.156 + 0.10 * np.clip(-r * math.cos(a), -0.05, 0.2)] for r in np.linspace(0.08, 0.30, 260)])
        ring.append(Vector(q[np.argmin(np.abs(padded(q) - 0.007))]))
    tint(tube("collar", ring, lambda t: 0.0175 * (1 + 0.035 * math.sin(TAU * 60 * t)), PLUSH, 0.0018, 16), lambda p: srgb("#fff3dc"))
    hands(*REST, 2, "#fff3dc")
    at = front_of(base, 0, 0.122, 0.002)
    k = 0.0165
    pts = [(k * math.sin(t) ** 3, k * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16) for t in [TAU * i / 48 for i in range(48)]]
    add("heart", [at + Vector((0.003, 0, 0))] + [at + Vector((0, x, y)) for x, y in pts], [(0, i + 1, (i + 1) % 48 + 1) for i in range(48)], paint("heart", "#e8506e"), ink=0)


SUITS = [("pumpkin", pumpkin, 1, "boy", 12), ("dragon", dragon, 3, "mood_storybook", 16), ("bunny", bunny, 4, "mood_dreamy", 14),
         ("snow", snow, 2, "boy", 14), ("bee", bee, 1, "mood_starry", 14), ("raincoat", rain, 1, "boy", 12), ("sweater", sweater, 2, "boy", 14)]
for name, wear, colour, eyes, yaw in SUITS:
    if ONLY and name not in ONLY:
        continue
    before = set(bpy.data.objects)
    pose = spriglet(name, f"body_BC0{colour}_PT02", EYES / f"{eyes}.png", 0, (0, 0, 0), yaw)
    worn = set(bpy.data.objects)
    bare_arms()
    wear()
    bpy.context.view_layer.update()
    for o in set(bpy.data.objects) - worn:
        o.matrix_world = pose @ o.matrix_basis
    if name == "sweater":                                                                # belongs on the wearables sheet
        shoot("wear_sweater", (0, 0, 0.225), 0, 9, 0.56, (560, 600))
    else:
        shoot("suit_" + name, (0, 0, 0.240), 0, 9, 0.61, (840, 900))
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)
print("costumes rendered")
