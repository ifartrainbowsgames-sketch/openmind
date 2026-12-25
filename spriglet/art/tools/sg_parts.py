"""Spriglet shapes: every component at every LOD, built from one analytic body surface.

Local space is meters, +X forward, +Y the creature's left, +Z up, ground at Z = 0.
Each LOD is constructed at its own density (toes, flank petals and stems are dropped on
purpose), then fitted to the High bounds so links do not shift or rescale on LOD switch.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from sg_geometry import Mesh, closed_shell, fit_bounds, ogrid, open_disc, unit

ART = Path(__file__).resolve().parents[1]
CFG = json.loads((ART / "config" / "spriglet_config.json").read_text("utf-8"))
MANIFEST = json.loads((ART.parent / "contracts" / "asset-manifest.v1.json").read_text("utf-8"))
REGISTRY = json.loads((ART.parent / "contracts" / "genetics" / "alleles.v1.json").read_text("utf-8"))
ALLELES = {g["id"]: {a["id"]: a["displayName"] for a in g["alleles"]} for g in REGISTRY["loci"]}

LODS = CFG["lods"]
LINKS = list(MANIFEST["links"])
ROOT = next(k for k, v in MANIFEST["links"].items() if v["root"])
FACES = {k: list(v["faces"]) for k, v in MANIFEST["links"].items()}              # material name per face slot
ACCESSORIES = CFG["accessories"]["faces"]                                         # {accessory: material name}
# D-011 adds these to the crest link. The contract manifest may not list them yet; add only what is missing.
FACES[CFG["accessories"]["link"]] += [f for f in ACCESSORIES.values() if f not in FACES[CFG["accessories"]["link"]]]
BOUNDS_SLOT = {k: next(i for i, f in enumerate(v) if f.endswith("_bounds")) for k, v in FACES.items()}
VARIANTS = {v["link"]: [ALLELES[gene][a] for a, _ in sorted(v["faces"].items(), key=lambda kv: kv[1])]
            for gene, v in MANIFEST["faceVariants"].items()}
BOX_LO, BOX_HI = (np.array(CFG["shared_bounds_m"][k]) for k in ("min", "max"))
H, W, D = (CFG["dimensions_m"][k] for k in ("height", "width", "depth"))
PROP = CFG["proportions"]
CORE = np.array([0.0, 0.0, 0.15])  # every point of the body surface is visible from here


def snake(allele):
    return allele.replace("-", "_")


# --- body surface -----------------------------------------------------------------------

def _ellipsoid(p, c, r):
    q = (p - np.asarray(c)) / np.asarray(r)
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / np.asarray(r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def _smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


# Traced from the approved concept sheet: pixel row, half width (front view), front edge and back edge (side view).
# Eyes, crest, arms and tail are left out of the trace; they are separate volumes below.
TRACE = np.array([
    (142.5, 0, 966, 966), (146, 26, 944, 990), (150, 44, 926, 1003), (156, 60, 909, 1014), (164, 74, 899, 1025), (172, 84, 891, 1034),
    (180, 91, 884, 1042), (196, 99, 874, 1058), (212, 105, 867, 1072), (228, 110, 864.5, 1085), (244, 117, 864, 1095),
    (260, 125, 866, 1102), (276, 131, 867, 1108), (292, 133, 867, 1110), (308, 132, 870, 1110), (324, 127, 877, 1107),
    (340, 117, 888, 1099), (356, 99, 906, 1086), (366, 80, 922, 1068), (374, 56, 944, 1035)], float)[::-1]
PX_Z, PX_Y, PX_X = H / 231.5, W / 273.0, D / 246.0
SECTION = 2.08                                             # superellipse exponent of a horizontal slice

EYE_YAW, EYE_PITCH = np.radians(29), np.radians(9)
EYE_AXIS = np.array([np.cos(EYE_YAW) * np.cos(EYE_PITCH), np.sin(EYE_YAW) * np.cos(EYE_PITCH), np.sin(EYE_PITCH)])
EYE_C = np.array([0.106, PROP["eye_spacing_ratio"] * W / 2, PROP["eye_height_ratio"] * H])
HAUNCH = (np.array([0.030, 0.117, 0.076]), np.array([0.112, 0.076, 0.084]))      # center, radii
SHOULDER = (np.array([0.070, 0.108, 0.146]), np.array([0.052, 0.052, 0.048]), 0.050)


def _curve_table():
    """Trace -> dense (z, half width, x center, x half depth). Interpolated in angle, so the crown closes round."""
    z = (374 - TRACE[:, 0]) * PX_Z
    t = np.arccos(np.clip(1 - 2 * z / H, -1, 1))
    front, back = D / 2 - (TRACE[:, 2] - 864) * PX_X, D / 2 - (TRACE[:, 3] - 864) * PX_X
    y = np.stack([TRACE[:, 1] * PX_Y, (front + back) / 2, (front - back) / 2], -1)
    g = np.linspace(0, np.pi, 721)
    dense = np.stack([np.interp(g, t, c) for c in y.T], -1)
    k = np.hanning(63)
    pad = np.concatenate([2 * dense[:1] - dense[31:0:-1], dense, 2 * dense[-1:] - dense[-2:-33:-1]])
    smooth = np.stack([np.convolve(c, k / k.sum(), "valid") for c in pad.T], -1)
    return g, smooth


CURVES = _curve_table()


def _mirror_y(p):
    return p * np.array([1, 0, 1]) + np.abs(p) * np.array([0, 1, 0])


def _torso(p):
    """The traced pear: positive outside, roughly in meters."""
    g, c = CURVES
    z = p[..., 2]
    t = np.arccos(np.clip(1 - 2 * z / H, -1, 1))
    ry, cx, rx = (np.interp(t, g, c[:, i]) for i in range(3))
    ry = ry - 0.004 * (1 - smooth(0.060, 0.130, z))        # leave room at the hips for the thighs
    ry, rx = np.maximum(ry, 1e-4), np.maximum(rx, 1e-4)
    k = ((np.abs(p[..., 0] - cx) / rx) ** SECTION + (np.abs(p[..., 1]) / ry) ** SECTION) ** (1 / SECTION)
    d = (k - 1) * np.minimum(rx, ry)
    return np.maximum(d, np.maximum(z - H, -z))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def thigh(p):
    return _ellipsoid(_mirror_y(p), *HAUNCH)


def _raw_sdf(p):
    m = _mirror_y(p)
    f = _smin(_torso(p), thigh(p), 0.012 + 0.030 * (1 - smooth(-0.030, 0.075, p[..., 0])) + 0.016 * smooth(0.090, 0.150, p[..., 2]))   # crisp against the belly only
    f = _smin(f, _ellipsoid(m, *SHOULDER[:2]), SHOULDER[2])
    f = _smin(f, np.linalg.norm(m - (EYE_C - EYE_AXIS * 0.064 + np.array([0, 0, -0.004])), axis=-1) - 0.0770, 0.034)      # the head swells up to the eye rim
    return -_smin(-f, p[..., 2] - 0.001, 0.020)                                               # flat where it sits


class Body:
    def __init__(self, samples=161):
        self.s, self.t = np.ones(3), np.zeros(3)
        g = np.linspace(0, 1, samples)
        th, ph = np.meshgrid(np.arccos(1 - 2 * g), 2 * np.pi * g)
        d = np.stack([np.cos(th), np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph)], -1).reshape(-1, 3)
        p = self.hit(np.broadcast_to(CORE, d.shape), d)
        lo, hi = p.min(0), p.max(0)
        want_lo, want_hi = np.array([-D / 2, -W / 2, 0.0]), np.array([D / 2, W / 2, H])
        self.s = (want_hi - want_lo) / (hi - lo)
        self.t = want_lo - lo * self.s

    def sdf(self, p):
        return _raw_sdf((np.asarray(p, float) - self.t) / self.s) * self.s.min()

    def hit(self, o, d):
        """First exit point of rays that start inside the body."""
        o, d = np.atleast_2d(o).astype(float), unit(np.atleast_2d(d))
        step = np.linspace(0, 0.42, 141)
        f = self.sdf(o[:, None] + d[:, None] * step[None, :, None])
        k = np.argmax(f > 0, axis=1)
        lo, hi = step[np.maximum(k - 1, 0)], step[k]
        for _ in range(30):
            mid = (lo + hi) / 2
            out = self.sdf(o + d * mid[:, None]) > 0
            lo, hi = np.where(out, lo, mid), np.where(out, mid, hi)
        return o + d * ((lo + hi) / 2)[:, None]

    def normal(self, p):
        p = np.atleast_2d(p)
        e = 1e-4
        g = np.stack([self.sdf(p + e * np.eye(3)[i]) - self.sdf(p - e * np.eye(3)[i]) for i in range(3)], -1)
        return unit(g)

    def seat(self, o, d):
        p = self.hit(o, d)
        return p[0], self.normal(p)[0]


@lru_cache(maxsize=1)
def body():
    return Body()


# --- UV layout (fractions of each atlas, V up) --------------------------------------------

BODY_UV = {
    "shell_front": ((0.295, 0.705), (0.278, 0.278)), "shell_back": ((0.705, 0.295), (0.278, 0.278)),
    "arm_l_front": ((0.075, 0.150), (0.056, 0.128)), "arm_r_front": ((0.207, 0.150), (0.056, 0.128)),
    "arm_l_back": ((0.315, 0.095), (0.032, 0.073)), "arm_r_back": ((0.315, 0.262), (0.032, 0.073)),
    "foot_l_front": ((0.690, 0.890), (0.090, 0.090)), "foot_r_front": ((0.890, 0.890), (0.090, 0.090)),
    "foot_l_back": ((0.660, 0.720), (0.050, 0.050)), "foot_r_back": ((0.790, 0.720), (0.050, 0.050)),
}


def _island(name, flip=1.0):
    (cx, cy), (rx, ry) = BODY_UV[name]
    return lambda ab: (cx + flip * ab[0] * rx, cy + ab[1] * ry)


def accent_cell(row, index):
    """(u0, v0, du, dv) in the accents atlas: crest variants on top, then tail variants, then accessories."""
    return index / 3, {"spriglet_crest": 2, "spriglet_tail": 1, "accessory": 0}[row] / 3, 1 / 3, 1 / 3


# --- reusable shells --------------------------------------------------------------------

def _mirror(mesh):
    mesh.v = mesh.v * np.array([1, -1, 1])
    mesh.f = [tuple(reversed(q)) for q in mesh.f]
    mesh.uv = [list(reversed(q)) for q in mesh.uv]
    return mesh


def _across(ab):
    return np.clip(ab[:, 0] / np.maximum(np.sqrt(np.maximum(1 - ab[:, 1] ** 2, 0)), 1e-6), -1, 1)


def shell(grid, pos, uv_front, uv_back, mat, part):
    """Closed shell, or only the visible half when the back ring count is None."""
    n, rf, rb = grid
    if rb is None:
        return open_disc(n, rf, lambda ab: pos(ab, 1.0), uv_front, mat, part + "_front")
    return closed_shell(n, rf, rb, pos, uv_front, uv_back, mat, part)


def limb(curve, normal, width, front, back, grid, uv_front, uv_back, mat, part, ends=3.0, fingers=0.0):
    """Closed tapered sausage along curve(s); s = 0 at the free end, 1 at the root."""
    def pos(ab, side):
        b, an = ab[:, 1], _across(ab)
        s = (b + 1) / 2
        t = unit(curve(np.minimum(s + 1e-3, 1)) - curve(np.maximum(s - 1e-3, 0)))
        n = unit(normal - t * (t @ normal)[:, None])
        a = np.cross(t, n)
        cap = np.maximum(1 - np.abs(b) ** ends, 0) ** (1 / ends)
        w = width(s) * cap
        depth = (front if side > 0 else back) * width(s) * cap * np.sqrt(np.maximum(1 - an ** 2, 0))
        tip = fingers * (0.5 + 0.5 * np.cos(3 * np.pi * an)) * (1 - smooth(0.0, 0.34, s))      # three soft fingertips
        return curve(s) + a * (an * w)[:, None] + n * (side * depth)[:, None] - t * tip[:, None]
    return shell(grid, pos, uv_front, uv_back, mat, part)


def blade(o, up, normal, length, half, outline, thick, fold, bend, grid, uvmap, mat, part):
    """Closed thin leaf. outline(ab) -> (x in -1..1, s in 0..1); s runs from root to tip."""
    up = unit(up)
    normal = unit(normal - up * (up @ normal))
    side_axis = np.cross(up, normal)

    def pos(ab, side):
        x, s = outline(ab)
        rho2 = np.minimum((ab ** 2).sum(1), 1)
        lift = side * thick * np.sqrt(1 - rho2) + fold * half * np.abs(x) + bend * length * s ** 2
        return o + up * (s * length)[:, None] + side_axis * (x * half)[:, None] + normal * lift[:, None]

    def uv(ab):
        x, s = outline(np.atleast_2d(np.asarray(ab, float)))
        return uvmap(float(x[0]), float(s[0]))
    return shell(grid, pos, uv, uv, mat, part)


def leaf_outline(ab):
    """Disc -> pointed leaf, scaled about its middle so the rim stays a clean curve."""
    rho, phi = np.linalg.norm(ab, axis=1), np.arctan2(ab[:, 1], ab[:, 0])
    rim = (np.sin(phi) + 1) / 2
    x = np.sign(np.cos(phi)) * np.sin(np.pi * np.clip(rim, 0, 1) ** 0.70) ** 0.78
    x = np.where(np.abs(np.cos(phi)) < 1e-9, 0, x)
    return rho * x, 0.42 + rho * (rim - 0.42)


def heart_outline(ab):
    rho = np.linalg.norm(ab, axis=1)
    t = np.pi / 2 - np.arctan2(ab[:, 1], ab[:, 0])
    x = np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    s = (y + 17) / 28.92
    return rho * x, 0.56 + rho * (s - 0.56)


def lobe(p, up, forward, rf, rs, h, grid, uvmap, mat, part):
    """Open petal dome whose rim is buried below its seat p."""
    up = unit(up)
    f = unit(forward - up * (up @ forward))
    s = np.cross(up, f)
    c = p - up * 0.001

    def pos(ab):
        rho = np.linalg.norm(ab, axis=1)
        th = rho * np.radians(114)
        k = np.where(rho > 1e-9, np.sin(th) / np.maximum(rho, 1e-9), 0)
        drop = np.maximum(-np.cos(th), 0) / -np.cos(np.radians(114)) * 0.016
        return (c + f * (ab[:, 0] * k * rf)[:, None] + s * (ab[:, 1] * k * rs)[:, None]
                + up * (h * np.maximum(np.cos(th), 0) - drop)[:, None])
    return open_disc(*grid, pos, uvmap, mat, part)


def two_sided(tri, uvs, mat, part):
    """One triangle seen from both sides: the whole lowest-LOD budget of a trait variant."""
    v = np.array(list(tri) + list(tri), float)
    return Mesh(v, [(0, 1, 2), (5, 4, 3)], [list(uvs), list(reversed(uvs))], [mat] * 2, [part] * 2)


# --- body component -----------------------------------------------------------------------

BODY_GRID = {"high": (16, 14), "medium": (10, 6), "low": (5, 2)}


def _shell_uv(d):
    """Island coordinates of a surface direction: (front ab, back ab)."""
    th = np.arccos(np.clip(d[0], -1, 1))
    q = np.array([d[1], d[2]]) / max(np.hypot(d[1], d[2]), 1e-9)
    return q * th / (np.pi / 2), q * (np.pi - th) / (np.pi / 2)


def _shell_lowest():
    """Thirty triangles: three six-sided rings and a cap. The underside is open on purpose."""
    b = body()
    around = np.radians([90, 38, -38, -90, -142, 142])                       # +Y, front pair, -Y, back pair
    dirs = [np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
            for e in np.radians([-46, -6, 50]) for a in around] + [np.array([0, 0, 1.0])]
    v = b.hit(np.broadcast_to(CORE, (len(dirs), 3)), np.array(dirs))
    f, uv, part = [], [], []
    for k in range(6):
        j, front = (k + 1) % 6, k < 3
        for q in [(r * 6 + j, r * 6 + k, r * 6 + 6 + k, r * 6 + 6 + j) for r in (0, 1)] + [(12 + j, 12 + k, 18)]:
            f.append(q)
            isl = _island("shell_front") if front else _island("shell_back", -1.0)
            uv.append([isl(_shell_uv(dirs[i])[0 if front else 1]) for i in q])
            part.append("shell_front" if front else "shell_back")
    return Mesh(v, f, uv, [0] * len(f), part)


def _shell(lod):
    if lod == "lowest":
        return _shell_lowest()
    n, r = BODY_GRID[lod]
    b = body()

    def pos(ab, side):
        rho = np.linalg.norm(ab, axis=1)
        th = rho * np.pi / 2 if side > 0 else np.pi - rho * np.pi / 2
        q = ab / np.maximum(rho, 1e-9)[:, None]
        d = np.stack([np.cos(th), np.sin(th) * q[:, 0], np.sin(th) * q[:, 1]], -1)
        return b.hit(np.broadcast_to(CORE, d.shape), d)
    return closed_shell(n, r, r, pos, _island("shell_front"), _island("shell_back", -1.0), 0, "shell")


def arm_curve():
    """Hand (s = 0) to shoulder (s = 1), lying on the belly."""
    b = body()
    pts = []
    for y, z, off in ((0.074, 0.088, 0.012), (0.110, 0.092, 0.026), (0.137, 0.164, -0.026)):
        p, n = b.seat(np.array([0.0, y, z]), np.array([1.0, 0.0, 0.0]))
        pts.append(p + n * off)
    hand, elbow, shoulder = pts
    return lambda s: (hand * ((1 - s) ** 2)[:, None] + elbow * (2 * s * (1 - s))[:, None] + shoulder * (s ** 2)[:, None])


def _arm(side, grid):
    curve = arm_curve()
    mid = curve(np.array([0.45]))[0]
    normal = body().normal(mid)[0]
    name = "arm_l" if side > 0 else "arm_r"
    flip = 1.0 if side > 0 else -1.0
    m = limb(curve, normal, lambda s: 0.0250 + 0.0130 * s, 0.95, 0.70, grid,
             _island(name + "_front", flip), _island(name + "_back", -flip), 0, name)
    return m if side > 0 else _mirror(m)


FOOT = {"centre": np.array([0.092, 0.114]), "yaw": np.radians(16)}
# In the foot's own frame (forward, outward, up): center, radii. One pad and three round toes.
FOOT_PAD = ((-0.006, 0.0, 0.010), (0.046, 0.035, 0.029))
TOES = (((0.036, -0.0320, 0.0160), (0.0215, 0.0172, 0.0180)), ((0.047, 0.0, 0.0185), (0.0235, 0.0195, 0.0205)),
        ((0.032, 0.0325, 0.0160), (0.0215, 0.0172, 0.0180)))


def foot_local(p):
    """World points on either side -> the left foot's frame."""
    q = _mirror_y(np.asarray(p, float))
    x, y = q[..., 0] - FOOT["centre"][0], q[..., 1] - FOOT["centre"][1]
    c, s = np.cos(FOOT["yaw"]), np.sin(FOOT["yaw"])
    return np.stack([x * c + y * s, -x * s + y * c, q[..., 2]], -1)


def toe_distance(q):
    return np.stack([_ellipsoid(q, *t) for t in TOES], -1)


def foot_sdf(q, toes=True):
    f = _ellipsoid(q, *FOOT_PAD)
    d = toe_distance(q)
    if toes:
        for i in range(3):
            f = _smin(f, d[..., i], 0.005)
    else:
        f = _smin(f, _ellipsoid(q, (0.032, 0, 0.015), (0.034, 0.045, 0.018)), 0.010)
    return np.maximum(f, 0.0005 - q[..., 2])


def _foot(side, grid, toes):
    c, yaw = FOOT["centre"], FOOT["yaw"]
    name = "foot_l" if side > 0 else "foot_r"
    flip = 1.0 if side > 0 else -1.0
    core = np.array([0.010, 0.0, 0.006])

    def pos(ab, s):
        rho = np.linalg.norm(ab, axis=1)
        q = ab / np.maximum(rho, 1e-9)[:, None]
        el = (1 - rho) * np.pi / 2 if s > 0 else -(1 - rho) * np.pi / 2
        d = np.stack([np.cos(el) * q[:, 0], np.cos(el) * q[:, 1], np.sin(el)], -1)
        lo, hi = np.zeros(len(d)), np.full(len(d), 0.09)
        for _ in range(34):
            mid = (lo + hi) / 2
            out = foot_sdf(core + d * mid[:, None], toes) > 0
            lo, hi = np.where(out, lo, mid), np.where(out, mid, hi)
        v = core + d * lo[:, None]
        return np.stack([c[0] + v[:, 0] * np.cos(yaw) - v[:, 1] * np.sin(yaw), c[1] + v[:, 0] * np.sin(yaw) + v[:, 1] * np.cos(yaw), v[:, 2]], -1)

    def uv(island, mirror):
        (cx, cy), (rx, ry) = BODY_UV[island]
        return lambda ab: (cx - mirror * ab[1] * rx, cy + ab[0] * ry)
    m = shell(grid, pos, uv(name + "_front", flip), uv(name + "_back", -flip), 0, name)
    return m if side > 0 else _mirror(m)


LIMB_GRID = {
    "high": {"arm": (8, 6, 3), "foot": (8, 5, 0)},
    "medium": {"arm": (3, 2, 0), "foot": (4, 2, 0)},
    "low": {"arm": (2, 0, None), "foot": (2, 0, None)},
}


def _body_component(lod):
    parts = [_shell(lod)]
    if lod in LIMB_GRID:
        g = LIMB_GRID[lod]
        for side in (1, -1):
            parts += [_arm(side, g["arm"]), _foot(side, g["foot"], lod in ("high", "medium"))]
    return Mesh.join(parts)


def soft_normals(mesh):
    """Vertex normals that let the shoulder end of each arm borrow the body's shading, hiding the join."""
    n, b = mesh.normals(), body()
    arm = np.unique([i for q, part in zip(mesh.f, mesh.part) if part.startswith("arm") for i in q])
    if len(arm):
        s = np.linspace(0, 1, 41)
        c = arm_curve()(s)
        at = s[np.linalg.norm(_mirror_y(mesh.v[arm])[:, None] - c[None], axis=-1).argmin(1)]
        w = smooth(0.45, 0.90, at)[:, None]
        n[arm] = unit(n[arm] * (1 - w) + b.normal(mesh.v[arm]) * w)
    return n


INK_UV = (0.970, 0.030)                                    # a dark patch in the free corner of the body atlas
INK_WIDTH = 0.0019


def outline_shell(mesh, uvmap, width=None):
    """The drawing's contour: the same surface, slightly larger and inside out, so only its rim shows.

    Second Life culls back faces, which is all this needs. uvmap(corner uv) returns a dark texel.
    """
    w = np.full(len(mesh.v), INK_WIDTH) if width is None else width
    v = mesh.v + mesh.normals() * w[:, None]
    v[:, 2] = np.maximum(v[:, 2], 0.0)
    return Mesh(v, [tuple(reversed(q)) for q in mesh.f], [[uvmap(c) for c in q] for q in mesh.uv], list(mesh.m), ["ink"] * len(mesh.f))


def _body_ink(mesh):
    """Full contour, fading out where the arms flow into the shoulders."""
    w = np.full(len(mesh.v), INK_WIDTH)
    arm = np.unique([i for q, part in zip(mesh.f, mesh.part) if part.startswith("arm") for i in q])
    s = np.linspace(0, 1, 41)
    at = s[np.linalg.norm(_mirror_y(mesh.v[arm])[:, None] - arm_curve()(s)[None], axis=-1).argmin(1)]
    w[arm] = INK_WIDTH * 0.9 - 0.006 * smooth(0.42, 0.72, at)
    return outline_shell(mesh, lambda uv: INK_UV, w)


# --- eyes ---------------------------------------------------------------------------------

EYE_R = PROP["eye_outer_diameter_ratio"] * H / 2


def eye_frame():
    """Rim plane of the left eye: center, gaze, outer side, up."""
    n = EYE_AXIS
    p = body().hit(EYE_C - n * 0.060, n)[0]
    right = unit(np.cross([0, 0, 1.0], n))
    return p, n, right, np.cross(n, right)


def eye_outline(shape, ab):
    """Disc -> eye plane in units of EYE_R. +x is the outer side of the left eye."""
    rho, phi = np.linalg.norm(ab, axis=1), np.arctan2(ab[:, 1], ab[:, 0])
    if shape == "round":
        return ab
    if shape == "oval":
        tilt, p = np.radians(24), np.stack([np.cos(phi), 0.70 * np.sin(phi)], -1)
    else:
        tilt = np.radians(34)
        p = np.stack([1.0 * np.cos(phi) - 0.02, 0.92 * np.sin(phi) * np.abs(np.sin(phi / 2)) ** 0.62], -1)
    r = np.array([[np.cos(tilt), np.sin(tilt)], [-np.sin(tilt), np.cos(tilt)]])
    turn = (np.stack([np.cos(phi), np.sin(phi)], -1) @ r.T)
    if shape == "oval":
        ang = np.arctan2(turn[:, 1], turn[:, 0])
        p = np.stack([np.cos(ang), 0.70 * np.sin(ang)], -1)
    else:
        ang = np.arctan2(turn[:, 1], turn[:, 0])
        p = np.stack([np.cos(ang) - 0.02, 0.92 * np.sin(ang) * np.abs(np.sin(ang / 2)) ** 0.62], -1)
    return (p @ r) * rho[:, None]


LOWEST_EYE_DEPTH = np.array([-0.030, 0.032, 0.032])      # tuned with visible_iris() in validate_package.py
LOW_EYE = {"widen": 0.30, "lift": 0.024, "sink": 0.016, "uv_power": 0.70}   # tuned the same way
EYE_GRID = {"high": (8, 5, True), "medium": (5, 2, True), "low": (3, 0, False)}
EYE_UV_R = 0.47
EYE_DOME = 0.0125
EYE_WIDE = 1.08                                            # the drawn eyes are a touch wider than round


def _eye(side, shape, index, lod):
    c, normal, right, up = eye_frame()

    def place(xy, depth):
        """Lay the eye disc on the curved head, then lift or sink it along the gaze."""
        flat = c + (right * xy[:, :1] * EYE_WIDE + up * xy[:, 1:]) * EYE_R
        start = flat - normal * 0.050
        skin = ((body().hit(start, normal[None]) - start) @ normal) - 0.050
        return flat + normal * (np.clip(skin, -0.045, 0.004) + np.asarray(depth))[:, None]

    flip = 1.0 if side > 0 else -1.0
    if lod == "lowest":  # one triangle, point down: the point is sunk into the head, the top edge stands clear of it
        ab = np.array([[0.0, -1.06], [1.02, 0.73], [-1.02, 0.73]])
        squash = {"round": 1.0, "oval": 0.88, "teardrop": 0.94}[shape]
        v = c + (right * ab[:, :1] + up * ab[:, 1:] * squash) * EYE_R + normal * LOWEST_EYE_DEPTH[:, None]
        m = Mesh(v, [(0, 1, 2)], [[(0.5 + a * EYE_UV_R, 0.5 + b * EYE_UV_R) for a, b in ab]], [index], ["eye"])
        return m if side > 0 else _mirror(m)
    n, r, skirt = EYE_GRID[lod]

    def pos(ab):
        rho2 = np.minimum((ab ** 2).sum(1), 1)
        if skirt:
            return place(eye_outline(shape, ab), 0.0015 + EYE_DOME * np.sqrt(1 - rho2))
        # no skirt at Low: a wider rim sinks deep enough to stay inside the faceted head
        q = LOW_EYE
        return place(eye_outline(shape, ab) * (1 + q["widen"] * rho2[:, None]), q["lift"] - (q["lift"] + q["sink"]) * rho2 ** 2)

    def back(ab):
        return place(eye_outline(shape, ab) * 0.93, np.full(len(ab), -0.018))

    def uv(ab):
        rho = max(np.hypot(*ab), 1e-9)
        k = min(1.0, 1.0 / rho) if skirt else rho ** (LOW_EYE["uv_power"] - 1)
        return 0.5 + ab[0] * k * EYE_UV_R, 0.5 + ab[1] * k * EYE_UV_R
    m = open_disc(n, r, pos, uv, index, "eye", back if skirt else None)
    return m if side > 0 else _mirror(m)


# --- crest --------------------------------------------------------------------------------

def crest_seat(angle_deg, y=0.0):
    a = np.radians(angle_deg)
    return body().seat(CORE + np.array([0, y, 0]), np.array([-np.sin(a), 0, np.cos(a)]))


FORWARD = np.array([1.0, 0.0, 0.0])
PETALS = [(4, 0.0, 0.035, 0.025, 0.040), (26, 0.0, 0.037, 0.026, 0.043), (47, 0.0, 0.033, 0.023, 0.037),
          (65, 0.0, 0.025, 0.018, 0.027)]                          # angle, side offset, half length, half width, height
FLANKS = [(3, 0.034, 0.021, 0.018, 0.022), (3, -0.034, 0.021, 0.018, 0.022)]
SCALLOPS = [(-9 + 12.0 * i, 0.0, 0.0205, 0.020, h) for i, h in enumerate((0.024, 0.030, 0.033, 0.033, 0.030, 0.026, 0.020))]


def _dome_uv(cell):
    u0, v0, du, dv = cell
    return lambda ab: (u0 + du * (0.5 + 0.40 * ab[0]), v0 + dv * 0.5 + du * 0.40 * ab[1])


def _leaf_uv(cell):
    u0, v0, du, dv = cell
    return lambda x, s: (u0 + du * (0.5 + 0.40 * x), v0 + dv * (0.17 + 0.77 * s))


def _stem_uv(cell):
    u0, v0, du, dv = cell
    return lambda ab: (u0 + du * (0.5 + 0.40 * ab[1]), v0 + dv * (0.075 + 0.030 * ab[0]))


def _lobes(rows, grid, uvmap, mat, part):
    out = []
    for angle, y, rf, rs, h in rows:
        p, n = crest_seat(angle, y)
        out.append(lobe(p, n + np.array([0, np.sign(y) * 0.45, 0]), FORWARD, rf, rs, h, grid, uvmap, mat, part))
    return out


def _crest(shape, index, lod):
    cell = accent_cell("spriglet_crest", index)
    part = "crest_" + snake(shape)
    if shape == "twin-leaf":
        p, n = crest_seat(10)
        root = p - n * (0.034 if lod == "lowest" else 0.013)       # the lowest body is flatter on top
        if lod == "lowest":
            tip = np.array([-0.012, 0.044, 0.094])
            tri = [root, root + tip, root + tip * [1, -1, 1]]
            return two_sided(tri, [_leaf_uv(cell)(x, y) for x, y in ((0, 0.1), (0.7, 0.6), (-0.7, 0.6))], index, part)
        grid, small = {"high": ((6, 3, 2), (4, 3, 1)), "medium": ((4, 1, 0), (2, 1, 0)), "low": ((2, 0, 0), None)}[lod]
        out = []
        for s in (1, -1):
            up = np.array([-0.10 * s - 0.12, 0.52 * s, 0.86])
            out.append(blade(root + np.array([0.004 * s, 0.006 * s, 0]), up, np.array([1.0, 0.45 * s, 0.1]), 0.078, 0.0215,
                             leaf_outline, 0.0035, 0.30, -0.10, grid, _leaf_uv(cell), index, part))
        if small:
            p2, n2 = crest_seat(24)
            out.append(blade(p2 - n2 * 0.012, np.array([-0.62, 0.0, 0.78]), np.array([0.78, 0, 0.62]), 0.054, 0.0150,
                             leaf_outline, 0.003, 0.30, -0.10, small, _leaf_uv(cell), index, part))
        return Mesh.join(out)
    uvmap = _dome_uv(cell)
    rows = PETALS if shape == "petal" else SCALLOPS
    if lod == "lowest":  # a fin along the spine, readable from both sides
        (pf, nf), (pr, nr) = crest_seat(rows[0][0]), crest_seat(rows[-1][0])
        pm, nm = crest_seat((rows[0][0] + rows[-1][0]) / 2 - 6)
        tri = [pr - nr * 0.024, pf - nf * 0.026 + FORWARD * 0.020, pm + nm * max(r[4] for r in rows) * 1.5]
        return two_sided(tri, [uvmap(c) for c in ((-0.6, -0.4), (0.6, -0.4), (0.0, 0.5))], index, part)
    if shape == "petal":
        rows, grid = {"high": (PETALS + FLANKS, (6, 4)), "medium": (PETALS + FLANKS, (3, 2)), "low": (PETALS, (2, 0))}[lod]
    else:
        rows, grid = {"high": (SCALLOPS, (5, 4)), "medium": (SCALLOPS, (3, 1)), "low": (SCALLOPS[::2], (2, 0))}[lod]
        if lod == "low":
            rows = [(a, y, rf * 1.45, rs, h) for a, y, rf, rs, h in rows]
    return Mesh.join(_lobes(rows, grid, uvmap, index, part))


# --- accessories --------------------------------------------------------------------------
# Low-detail placeholders (D-011). They exist so Gate 0 measures the cost of the finished product.

def ring_strip(n, r, pos, uvmap, mat, part, outward=True):
    """Band of n x r quads. pos(turn, t) and uvmap(turn, t) take turn in 0..1 and t in 0..1."""
    turn, t = np.meshgrid(np.arange(n) / n, np.arange(r + 1) / r)
    v = pos(turn.reshape(-1), t.reshape(-1))
    f, uv = [], []
    for j in range(r):
        for i in range(n):
            k = (i + 1) % n
            q = [(j * n + i, i, j), (j * n + k, i + 1, j), ((j + 1) * n + k, i + 1, j + 1), ((j + 1) * n + i, i, j + 1)]
            q = q if outward else q[::-1]
            f.append(tuple(x[0] for x in q))
            uv.append([uvmap(x[1] / n, x[2] / r) for x in q])
    return Mesh(v, f, uv, [mat] * len(f), [part] * len(f))


def pyramid(apex, front, left, back, right, uvs, mat, part):
    """Four triangles for the lowest LOD. All three accessories share this topology, so it compresses well."""
    v = np.array([apex, front, left, back, right], float)
    f = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)]
    return Mesh(v, f, [[uvs[i] for i in q] for q in f], [mat] * 4, [part] * 4)


def _polar(cell, radius, turn):
    a = 2 * np.pi * turn
    return cell[0] + cell[2] * (0.5 + radius * np.sin(a)), cell[1] + cell[3] * (0.5 - radius * np.cos(a))


CAP = {"center": (-0.034, 0.0), "radii": (0.186, 0.222), "rim": 0.283, "tilt": 0.17, "top": 0.444}
CAP_UV = (0.36, 0.46)                                     # radius of the brim edge and of the buried end of the gills


def _mushroom_cap(index, lod, mat, part):
    cell = accent_cell("accessory", index)
    (cx, cy), (rx, ry) = CAP["center"], CAP["radii"]

    def rim_z(x):
        return CAP["rim"] + CAP["tilt"] * (x - cx)        # higher in front, so the eyes stay clear

    def pos(ab):
        rho = np.minimum(np.linalg.norm(ab, axis=1), 1)
        x, y = cx + ab[:, 0] * rx, cy + ab[:, 1] * ry
        return np.stack([x, y, rim_z(x) + (CAP["top"] - CAP["rim"]) * (1 - rho ** 2.4) ** 0.8], -1)

    def gills(ab):
        return np.stack([0.008 + 0.062 * ab[:, 0], 0.056 * ab[:, 1], np.full(len(ab), 0.312)], -1)

    def uv(ab):
        rho = max(np.hypot(*ab), 1e-9)
        k = CAP_UV[0] if rho <= 1.001 else CAP_UV[1] / rho
        return cell[0] + cell[2] * (0.5 + k * ab[1]), cell[1] + cell[3] * (0.5 - k * ab[0])
    if lod == "lowest":
        ab = np.array([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1.0]])
        return pyramid(*pos(ab), [uv(a) for a in ab], mat, part)
    return open_disc(*{"high": (5, 3), "medium": (3, 1), "low": (2, 0)}[lod], pos, uv, mat, part, gills)


HOOD_UV = (0.17, 0.46)                                    # radius of the face opening and of the hem


def _hood_point(turn, t, lift):
    """Cloth over the body. turn: 0 = chin, 0.5 = crown. t: 0 = face opening, 1 = hem."""
    a = 2 * np.pi * np.asarray(turn, float)
    side = np.sin(a)
    opening = unit(np.stack([np.full_like(a, 0.62), 0.74 * side, 0.36 - 0.52 * np.cos(a)], -1))
    around = np.where(side >= 0, 1, -1) * np.pi * (1 - np.abs(1 - 2 * np.asarray(turn, float)))
    hem_z = -0.16 + 0.10 * (1 - np.cos(around)) / 2       # the hem rises at the back to clear the tail
    hem = unit(np.stack([np.cos(around), np.sin(around), hem_z], -1))
    gap = np.arccos(np.clip((opening * hem).sum(-1), -1, 1))[:, None]
    t = np.asarray(t, float)[:, None]
    d = (np.sin((1 - t) * gap) * opening + np.sin(t * gap) * hem) / np.maximum(np.sin(gap), 1e-6)
    p = body().hit(np.broadcast_to(CORE, d.shape), d)
    p = p + unit(d) * np.asarray(lift, float).reshape(-1, 1) * np.ones((len(p), 1))
    p[:, 0] = np.minimum(p[:, 0], BOX_HI[0] - 0.002)      # the belly nearly reaches the front of the shared box
    return p


def _rain_hood(index, lod, mat, part):
    cell = accent_cell("accessory", index)

    def lift(turn, t):
        return 0.014 + 0.016 * np.sin(np.pi * t) + 0.018 * t * (1 - np.cos(2 * np.pi * turn)) / 2 * (1 - t) * 4 + 0.010 * t

    def uv(turn, t):
        return _polar(cell, HOOD_UV[0] + (HOOD_UV[1] - HOOD_UV[0]) * t, turn)
    if lod == "lowest":
        turn, t = np.array([0.5, 0.5, 0.25, 0.5, 0.75]), np.array([0.42, 0.0, 1.0, 1.0, 1.0])
        v = _hood_point(turn, t, np.array([0.055, 0.030, 0.020, 0.012, 0.020]))
        return pyramid(*v, [uv(a, b) for a, b in zip(turn, t)], mat, part)
    n, r, hem = {"high": (16, 4, True), "medium": (10, 2, True), "low": (8, 1, False)}[lod]
    out = [ring_strip(n, r, lambda a, t: _hood_point(a, t, lift(a, t)), uv, mat, part, outward=False)]
    # folds that turn back into the body at the opening and the hem
    out.append(ring_strip(n, 1, lambda a, t: _hood_point(a, 0 * t, lift(a, 0 * t) * (1 - t) - 0.016 * t),
                          lambda a, t: _polar(cell, HOOD_UV[0] - 0.05 * t, a), mat, part))
    if hem:
        out.append(ring_strip(n, 1, lambda a, t: _hood_point(a, 0 * t + 1, lift(a, 0 * t + 1) * (1 - t) - 0.016 * t),
                              lambda a, t: _polar(cell, HOOD_UV[1] - 0.05 * t, a), mat, part, outward=False))
    return Mesh.join(out)


FLOWERS = [(-23, 0.050, 0.036, 0), (23, 0.050, 0.036, 1), (-56, 0.034, 0.026, 1), (56, 0.034, 0.026, 0)]   # angle, radius, height, kind
FLOWER_UV = ((0.27, 0.71), (0.73, 0.71), 0.19)            # white center, coral center, radius, within the cell
CROWN_LEAVES = [(0, 1.0), (-40, 0.8), (40, 0.8), (-78, 0.7), (78, 0.7)]                                    # angle, size


def _crown_seat(angle):
    a = np.radians(angle)
    return body().seat(CORE, np.array([0.16, np.sin(a), np.cos(a)]))


def _flower_crown(index, lod, mat, part):
    cell = accent_cell("accessory", index)

    def at(cu, cv):
        return cell[0] + cell[2] * cu, cell[1] + cell[3] * cv
    if lod == "lowest":
        v = [(0.02, 0, 0.424), (0.105, 0, 0.335), (0.03, 0.165, 0.300), (-0.060, 0, 0.335), (0.03, -0.165, 0.300)]
        return pyramid(*v, [at(0.5, 0.71), at(0.5, 0.54), at(0.90, 0.71), at(0.5, 0.88), at(0.10, 0.71)], mat, part)
    grid = {"high": (3, 1), "medium": (2, 0), "low": (2, 0)}[lod]
    out = []
    for angle, r, h, kind in FLOWERS:
        p, n = _crown_seat(angle)
        c = FLOWER_UV[kind]
        out.append(lobe(p, n + np.array([0.25, 0, 0]), FORWARD, r, r, h, grid,
                        lambda ab, c=c: at(c[0] + FLOWER_UV[2] * ab[0], c[1] + FLOWER_UV[2] * ab[1]), mat, part))
    for angle, k in {"high": CROWN_LEAVES, "medium": CROWN_LEAVES[:3], "low": []}[lod]:
        p, n = _crown_seat(angle)
        a = np.radians(angle)
        up = np.array([-0.45, np.sin(a) * 1.1, 0.75 + 0.25 * np.cos(a)]) if angle else np.array([-0.55, 0, 0.85])
        out.append(blade(p - n * 0.013, up, n + np.array([0.6, 0, 0]), 0.080 * k, 0.022 * k, leaf_outline, 0.003, 0.30, 0.10, (2, 0, 0),
                         lambda x, t: at(0.5 + 0.20 * x, 0.05 + 0.40 * t), mat, part))
    return Mesh.join(out)


def _accessory(name, mat, lod):
    index = list(ACCESSORIES).index(name)
    build = {"mushroom-cap": _mushroom_cap, "rain-hood": _rain_hood, "flower-crown": _flower_crown}[name]
    return build(index, lod, mat, "accessory_" + snake(name))


# --- tail ---------------------------------------------------------------------------------

def tail_seat():
    return body().seat(np.array([0.0, 0.0, 0.054]), np.array([-1.0, 0.0, 0.0]))


# The concept shows a broad leaf from the back AND the side; a deep midrib fold gives both, symmetrically.
TAIL_HALF = PROP["tail_width_ratio_max"] * W / 2 * 0.99


def _tail(shape, index, lod):
    cell = accent_cell("spriglet_tail", index)
    part = "tail_" + snake(shape)
    p, _ = tail_seat()
    root = p + np.array([0.028 if lod == "lowest" else 0.016, 0, 0.0])
    grid, stem_grid = {"high": ((8, 4, 2), (3, 3, 2)), "medium": ((4, 2, 0), (2, 1, 0)),
                       "low": ((2, 0, 0), (2, 0, 0)), "lowest": (None, None)}[lod]
    lean = np.radians(33)
    up, face = np.array([-np.sin(lean), 0, np.cos(lean)]), np.array([-np.cos(lean), 0, -np.sin(lean)])
    leaf_uv, stem_uv = _leaf_uv(cell), _stem_uv(cell)
    if lod == "lowest":
        reach, s = {"leaf": (0.140, 0.55), "heart-leaf": (0.118, 0.78), "sprout": (0.104, 0.90)}[shape]
        corner = root + up * reach * s + (face * 0.8 + np.array([0, 0.6, 0])) * TAIL_HALF   # turned to show from back and side
        return two_sided([root, corner, root + up * reach], [leaf_uv(0, 0.12), leaf_uv(0.62, s), leaf_uv(0, 0.95)], index, part)

    def stem(tip, sag, radius):
        a, c = tip, root
        m = (a + c) / 2 + np.array([-0.004, 0, -sag])
        return limb(lambda s: a * ((1 - s) ** 2)[:, None] + m * (2 * s * (1 - s))[:, None] + c * (s ** 2)[:, None],
                    np.array([0, 1.0, 0]) if lod == "low" else np.array([-0.5, 0, -0.85]),
                    lambda s: radius * (0.8 + 0.5 * s), 1.0, 1.0, stem_grid, stem_uv, stem_uv, index, part + "_stem", 6.0)

    if shape == "leaf":
        out = [blade(p + np.array([-0.006, 0, 0.012]), up, face, 0.146, TAIL_HALF, leaf_outline, 0.0090, 0.62, 0.03, grid, leaf_uv,
                     index, part)]
        if lod in ("high", "medium", "low"):
            out.append(stem(p + np.array([-0.006, 0, 0.012]) + up * 0.030, 0.006, 0.0062))
        return Mesh.join(out)
    if shape == "heart-leaf":
        tip = p + np.array([-0.028, 0, 0.022])
        a = np.radians(20)                                    # more upright and flatter than the leaf, so the heart reads
        hu, hf = np.array([-np.sin(a), 0, np.cos(a)]), np.array([-np.cos(a), 0, -np.sin(a)])
        out = [blade(tip - up * 0.006, hu, hf, 0.118, TAIL_HALF, heart_outline, 0.009, 0.20, 0.00, grid, leaf_uv, index, part)]
        out.append(stem(tip + up * 0.004, 0.010, 0.0058))
        return Mesh.join(out)
    tip = p + np.array([-0.036, 0, 0.034])
    out = []
    small = {"high": (6, 3, 2), "medium": (4, 1, 0), "low": (2, 0, 0)}[lod]
    for s in (1, -1):
        d = unit(up + np.array([0, 0.62 * s, 0]))
        out.append(blade(tip - d * 0.005, d, face + np.array([0, -0.25 * s, 0]), 0.070, 0.0170, leaf_outline, 0.0035, 0.60, 0.08, small,
                         leaf_uv, index, part))
    out.append(stem(tip + up * 0.003, 0.012, 0.0055))
    return Mesh.join(out)


# --- shared bounds, physics, anchors --------------------------------------------------------

def bounds_triangles(link):
    """Two 1 mm triangles at opposite corners of the shared box, on the always-hidden bounds face.

    SL picks each link's LOD from that link's own size, so all four links must share one box.
    """
    e = CFG["shared_bounds_m"]["corner_triangle"]
    lo = [BOX_LO, BOX_LO + [e, 0, 0], BOX_LO + [0, e, 0]]
    hi = [BOX_HI, BOX_HI - [e, 0, 0], BOX_HI - [0, e, 0]]
    v = np.array(lo + hi)
    uv = [(0.0, 0.0), (0.01, 0.0), (0.0, 0.01)]
    return Mesh(v, [(0, 1, 2), (3, 4, 5)], [uv, uv], [BOUNDS_SLOT[link]] * 2, ["bounds"] * 2)


def physics_box():
    """Twelve triangles filling the shared bounds, as the Gate 0 spike specifies."""
    x, y, z = zip(BOX_LO, BOX_HI)
    v = np.array([(x[i], y[j], z[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)])
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    uv = [[(0, 0), (1, 0), (1, 1), (0, 1)]] * 6
    return Mesh(v, f, uv, [0] * 6, ["physics"] * 6)


def anchors():
    p, n = crest_seat(0)
    c, en, right, up = eye_frame()
    t, tn = tail_seat()
    return {
        CFG["accessory_anchor"]["name"]: (np.array([p[0], 0, H]), np.array([0, 0, 1.0])),
        "spriglet_anchor_eye_l": (c, en),
        "spriglet_anchor_eye_r": (c * [1, -1, 1], en * [1, -1, 1]),
        "spriglet_anchor_crest": (p, n),
        "spriglet_anchor_tail": (t, tn),
        "spriglet_anchor_ground": (np.zeros(3), np.array([0, 0, 1.0])),
    }


# --- public API -----------------------------------------------------------------------------

@lru_cache(maxsize=1)
def component_index():
    """{component: (link, face slot, display name of the allele or None)} in link and face order."""
    out = {ROOT: (ROOT, 0, None)}
    for link, alleles in VARIANTS.items():
        for i, a in enumerate(alleles):
            names = ([f"spriglet_eye_{s}_{snake(a)}" for s in "lr"] if link == "spriglet_eyes" else [f"{link}_{snake(a)}"])
            out.update({n: (link, i, a) for n in names})
    link = CFG["accessories"]["link"]
    out.update({f"spriglet_accessory_{snake(a)}": (link, FACES[link].index(f), a) for a, f in ACCESSORIES.items()})
    for link in LINKS:
        out[link.replace("spriglet_", "spriglet_bounds_")] = (link, BOUNDS_SLOT[link], None)
    return out


@lru_cache(maxsize=None)
def surface(name, lod):
    """A component without its contour."""
    link, i, allele = component_index()[name]
    if name.startswith("spriglet_bounds_"):
        return bounds_triangles(link)
    if link == ROOT:
        return fit_bounds(_body_component(lod), np.array([-D / 2, -W / 2, 0.0]), np.array([D / 2, W / 2, H]))
    if name.startswith("spriglet_accessory_"):
        return _accessory(allele, i, lod)
    if link == "spriglet_eyes":
        return _eye(1 if "_eye_l_" in name else -1, allele, i, lod)
    m = (_crest if link == "spriglet_crest" else _tail)(allele, i, lod)
    if lod in ("medium", "low"):
        fit_bounds(m, *surface(name, "high").bounds())
    return m


@lru_cache(maxsize=None)
def component(name, lod):
    m = surface(name, lod)
    link, i, allele = component_index()[name]
    if lod not in CFG["ink_lods"] or allele in ACCESSORIES or name.startswith("spriglet_bounds_"):
        return m
    if link == ROOT:
        ink = _body_ink(m)
    elif link == "spriglet_eyes":
        ink = outline_shell(m, lambda uv: (0.022, 0.022))
    else:
        u0, v0, du, dv = accent_cell(link, i)
        ink = outline_shell(m, lambda uv: (u0 + du * 0.06, v0 + dv * 0.94))
    return Mesh.join([m, ink])


def components(lod):
    return {k: (link, slot, component(k, lod)) for k, (link, slot, _) in component_index().items()}


def visible_faces(eyes=0, crest=0, tail=0, accessory=None):
    """{link: the one face number shown}. An accessory replaces the crest and never touches the genes."""
    out = {"spriglet_body": 0, "spriglet_eyes": eyes, "spriglet_crest": crest, "spriglet_tail": tail}
    if accessory is not None:
        out[CFG["accessories"]["link"]] = FACES[CFG["accessories"]["link"]].index(ACCESSORIES[accessory])
    return out


def link_mesh(link, comps):
    """Concatenate a link's components. Material slot equals the contract face number."""
    return Mesh.join([m for l, _, m in comps.values() if l == link])
