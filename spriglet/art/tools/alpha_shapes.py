"""Geometry of the pre-alpha link kit: eight unrigged links, four LODs, built from the approved shapes in sg_parts.

frog space: metres, +X forward, +Y the creature's left, +Z up, ground at Z = 0. A link's pivot is the centre of
its bounding box, because Second Life has no other pivot for mesh. Two 1 mm triangles ("ties") at opposite corners
of the box put that centre on the joint, and give every link the same LOD switch distance as the body.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402
from alpha_wear import HATS, seated  # noqa: E402
from alpha_wear import A as WEAR  # noqa: E402
from sg_geometry import Mesh, open_disc, unit  # noqa: E402

ALPHA = P.ART / "alpha"
LODS = ("high", "medium", "low", "lowest")
FACES = {
    "sg_body": ["skin", "belly", "pattern", "outline", "glitter", "feet_round", "feet_webbed", "feet_sticky"],
    "sg_eyes": ["round", "oval", "teardrop", "lid_round", "lid_oval", "lid_teardrop"],
    "sg_arm_l": ["skin", "outline"], "sg_arm_r": ["skin", "outline"],
    "sg_tail": ["leaf", "heart_leaf", "sprout", "flower", "shell", "star"],
    "sg_young": ["glitter_tail", "tail_outline", "jelly", "sparkle", "collar"],
    "sg_leaf": ["leaf", "speech"],
    "sg_wear": list(HATS),
}
P.BODY_GRID.update(high=(14, 11), medium=(8, 4))            # in memory only: a normal link needs fewer than the old atlas body
LOW_LIFT = {"high": (.0007, .0013, .0019), "medium": (.0010, .0017, .0024), "low": (.0014, .0022, .0030), "lowest": (.0034, .003, .004)}


# --- placement -----------------------------------------------------------------------------

@lru_cache(maxsize=1)
def fit():
    """The approved body was stretched a few percent to its exact size. Everything drawn on it moves along."""
    a, b = P._body_component("high").bounds()
    want = np.array([-P.D / 2, -P.W / 2, 0.0]), np.array([P.D / 2, P.W / 2, P.H])
    s = (want[1] - want[0]) / (b - a)
    return s, want[0] - a * s


def fitted(mesh):
    s, t = fit()
    mesh.v = mesh.v * s + t
    return mesh


@lru_cache(maxsize=1)
def joints():
    """Pivot of every link in frog space, and half the size of its box."""
    s, t = fit()
    shoulder = P.arm_curve()(np.array([.86]))[0] * s + t
    seat = P.tail_seat()[0]
    lo, hi = body_skin("high").bounds()
    lo, hi = lo - P.INK_WIDTH, hi + P.INK_WIDTH
    lo[2] = 0
    mid = (lo + hi) / 2
    lo[0], hi[0] = mid[0] - FEET_X, mid[0] + FEET_X           # room for the toes, the same on both sides so the middle stays
    eye = (P.surface("spriglet_eye_l_round", "high").bounds()[0] + P.surface("spriglet_eye_l_round", "high").bounds()[1]) / 2
    return {
        "sg_body": ((lo + hi) / 2, (hi - lo) / 2),
        "sg_eyes": (np.array([eye[0], 0, eye[2]]), np.array([.165, .195, .195])),
        "sg_arm_l": (shoulder, np.full(3, .185)), "sg_arm_r": (shoulder * [1, -1, 1], np.full(3, .185)),
        "sg_tail": (seat, np.full(3, .185)),
        "sg_young": (tail_root(), np.abs(np.array([JELLY[0] + [JELLY[1]] * 3, JELLY[0] - [JELLY[1], JELLY[1], JELLY[2]]]) - tail_root()).max(0)),
        "sg_leaf": (np.array([0, .013, LEAF_Z]), np.array([.384, .414, LEAF_Z])),
        "sg_wear": (WEAR_C + head_top(), WEAR_H),
    }


FEET_X = .190                                               # half the length of sg_body, toes included
LEAF_Z = .072                                               # half the thickness of sg_leaf, for a soft speech bubble
WEAR_C, WEAR_H = np.array([.0005, 0, .0440]), np.array([.1690, .1735, .0880])      # box of the six hats, from the top of the head


@lru_cache(maxsize=1)
def head_top():
    s, t = fit()
    return P.crest_seat(0)[0] * s + t


def ties(link, mat, uv=(.02, .02), e=.001):
    """Two tiny triangles that pin the bounding box. They face down, so they are not seen."""
    c, h = joints()[link]
    lo, hi = c - h, c + h
    v = np.array([lo, lo + [0, e, 0], lo + [e, 0, 0], hi, hi - [0, e, 0], hi - [e, 0, 0]])
    d = .0005
    q = [(uv[0], uv[1]), (uv[0] + d, uv[1]), (uv[0], uv[1] + d)]
    return Mesh(v, [(0, 1, 2), (3, 4, 5)], [q, q], [mat] * 2, ["tie"] * 2)


def dot(at, mat, uv=(.02, .02), e=.001):
    """Keeps a face number alive in a LOD that does not need the face. Hidden inside the body."""
    v = np.array([at, np.add(at, [e, 0, 0]), np.add(at, [0, e, 0])], float)
    return Mesh(v, [(0, 1, 2)], [[uv, (uv[0] + .0005, uv[1]), (uv[0], uv[1] + .0005)]], [mat], ["dot"])


def pack(parts):
    """[(mesh, normals or None)] -> (T, 3, 8) corners and face slots."""
    cs, ss = [], []
    for m, n in parts:
        t, tuv, tm, _ = m.triangles()
        n = m.normals() if n is None else n
        cs.append(np.concatenate([m.v[t], n[t], tuv], -1))
        ss.append(tm)
    return np.concatenate(cs), np.concatenate(ss)


def ink(mesh, mat, uv=(.02, .02), width=None):
    out = P.outline_shell(mesh, lambda c: uv, width)
    out.m = [mat] * len(out.f)
    return out


# --- body ------------------------------------------------------------------------------------

def _split(m, core):
    """Cut every quad along the diagonal that hugs the real surface, so the crease at the thighs stays a clean line."""
    f, uv, part = [], [], []
    quads = [i for i, q in enumerate(m.f) if len(q) == 4]
    best = {}
    if quads:
        q = m.v[np.array([m.f[i] for i in quads])]
        mid = [(q[:, 0] + q[:, 2]) / 2, (q[:, 1] + q[:, 3]) / 2]
        off = [np.linalg.norm(P.body().hit(np.broadcast_to(core, x.shape), x - core) - x, axis=1) for x in mid]
        best = dict(zip(quads, off[0] <= off[1]))
    for i, q in enumerate(m.f):
        for t in (((0, 1, 2),) if len(q) == 3 else ((0, 1, 2), (0, 2, 3)) if best[i] else ((0, 1, 3), (1, 2, 3))):
            f.append(tuple(q[k] for k in t))
            uv.append([m.uv[i][k] for k in t])
            part.append(m.part[i])
    return Mesh(m.v, f, uv, [m.m[0]] * len(f), part)


@lru_cache(maxsize=None)
def body_skin(lod):
    m = _split(P._shell(lod), P.CORE)
    if lod == "high":
        return fitted(m)
    from sg_geometry import fit_bounds
    m = fit_bounds(m, *body_skin("high").bounds())
    if lod == "lowest":                                    # on a 1/51 grid, which Second Life stores in half the bytes
        lo, hi = m.bounds()
        m.v = lo + np.round((m.v - lo) / (hi - lo) * 51) / 51 * (hi - lo)
    return m


BELLY_R = 0.98                                              # island radius that belly.png covers


def belly_uv(ab):
    return .5 + np.asarray(ab) * .49 / BELLY_R


def _patch(skin, keep, lift, mat, uvmap=None):
    """Copy of some skin quads, lifted along the skin normals: same shading, no fighting with the skin."""
    n = skin.normals()
    f = [q for q, k in zip(skin.f, keep) if k]
    uv = [u for u, k in zip(skin.uv, keep) if k]
    ids = np.unique(np.concatenate([np.array(q) for q in f]))
    new = {int(i): k for k, i in enumerate(ids)}
    v = skin.v[ids] + n[ids] * lift
    v[:, 2] = np.maximum(v[:, 2], 0)
    m = Mesh(v, [tuple(new[i] for i in q) for q in f], [[uvmap(c) for c in q] for q in uv] if uvmap else uv, [mat] * len(f), ["patch"] * len(f))
    return m, n[ids]


def _coverage(skin, mask):
    """Smallest and largest mask value over each quad."""
    lo, hi = [], []
    w = np.array([[a * b, (1 - a) * b, (1 - a) * (1 - b), a * (1 - b)] for a in np.linspace(0, 1, 5) for b in np.linspace(0, 1, 5)])
    q4 = np.array([list(q) + [q[-1]] * (4 - len(q)) for q in skin.f])
    pts = np.einsum("sk,fkd->fsd", w, skin.v[q4])
    val = mask(pts.reshape(-1, 3)).reshape(len(q4), -1)
    return val.min(1), val.max(1)


def link_body(lod):
    from alpha_textures import belly_alpha
    skin = body_skin(lod)
    lift = LOW_LIFT[lod]
    lo, hi = _coverage(skin, belly_alpha)
    front = np.array([p == "shell_front" for p in skin.part])
    (cx, cy), (rx, ry) = P.BODY_UV["shell_front"]
    cream = _patch(skin, (hi > .02) & front, lift[0], 1, lambda c: tuple(belly_uv(((c[0] - cx) / rx, (c[1] - cy) / ry))))
    parts = [(skin, None), cream]
    c, _ = joints()["sg_body"]
    if lod == "lowest":
        parts += [(ties("sg_body", k, (0, 0)), None) for k in (2, 3, 4)]
        return parts + feet(lod, 5)
    seen = np.array([max(skin.v[i][2] for i in q) > .012 for q in skin.f])         # nobody looks under him
    bare = (lo < .98) & seen
    parts += [_patch(skin, bare, lift[1], 2), _patch(skin, seen, lift[2], 4)]
    if lod in ("high", "medium"):
        parts.append((ink(skin, 3), None))
    parts.append((ties("sg_body", 3), None))
    return parts + feet(lod, 5)


# --- arms --------------------------------------------------------------------------------------

def _arm_at(v):
    s, t = fit()
    k = np.linspace(0, 1, 41)
    c = P.arm_curve()(k) * s + t
    return k[np.linalg.norm(P._mirror_y(v)[:, None] - c[None], axis=-1).argmin(1)]


def _arm_point(k):
    s, t = fit()
    return P.arm_curve()(np.array([float(k)]))[0] * s + t


def link_arm(side, lod):
    link = "sg_arm_l" if side > 0 else "sg_arm_r"
    name = link[3:]
    if lod == "lowest":
        s, t = fit()
        c = P.arm_curve()(np.array([0., .45, 1.])) * s + t
        n = unit(P.body().normal(c[1])[0])
        a = unit(np.cross(unit(c[2] - c[0]), n))
        v = np.array([c[0] + n * .012, c[1] + n * .034 + a * .032, c[2] + n * .006, c[1] + n * .034 - a * .032])
        if np.cross(v[1] - v[0], v[2] - v[0]) @ n < 0:
            v = v[[0, 3, 2, 1]]
        isl = P._island(name + "_front")
        m = Mesh(v, [(0, 1, 2, 3)], [[isl(q) for q in ((0, -.8), (.7, 0), (0, .8), (-.7, 0))]], [0], [name])
        if side < 0:
            m = P._mirror(m)
        return [(m, None), (ties(link, 1), None)]
    m = fitted(P._arm(side, {"high": (8, 5, 3), "medium": (4, 2, 1), "low": (2, 0, 0)}[lod]))
    at = _arm_at(m.v)
    w = P.smooth(.45, .90, at)[:, None]
    n = unit(m.normals() * (1 - w) + P.body().normal(m.v) * w)       # the shoulder borrows the body's shading
    out = [(m, n), (ties(link, 1), None)]
    if lod != "low":
        width = P.INK_WIDTH * .9 - .006 * P.smooth(.42, .72, at)       # the line sinks away before the shoulder
        out.append((ink(m, 1, width=width), None))
    return out


# --- eyes and lids -------------------------------------------------------------------------------

SHAPES = ("round", "oval", "teardrop")
P.EYE_GRID.update(high=(8, 3, True), medium=(4, 2, True), low=(4, 0, True))
INK_EYE = (.022, .022)


def _lid(side, shape, mat, lod):
    """A skin-coloured shell just above the eye. Its texture is clear while the eye is open."""
    eye = P._eye(side, shape, mat, lod)
    n = P.EYE_AXIS * [1, side, 1]
    c = P.eye_frame()[0] * [1, side, 1]
    m = Mesh(eye.v.copy(), list(eye.f), list(eye.uv), [mat] * len(eye.f), ["lid"] * len(eye.f))
    m.v = c + (m.v - c) * 1.045 + n * (.0030 if lod != "low" else .015)
    return m


def _far_eye(side, shape, mat):
    """Two triangles: a diamond that lies on the side of the coarsest head."""
    c, n, right, up = P.eye_frame()
    ab = np.array([[0, -1.08], [1.02, 0], [0, 1.08], [-1.02, 0]])
    tall = {"round": 1.0, "oval": .80, "teardrop": .90}[shape]
    v = c + (right * ab[:, :1] + up * ab[:, 1:] * tall) * P.EYE_R + n * np.array([-.012, -.030, .000, .022])[:, None]
    m = Mesh(v, [(0, 1, 2, 3)], [[(.5 + a * .46, .5 + b * .46) for a, b in ab]], [mat], ["eye"])
    return m if side > 0 else P._mirror(m)


def link_eyes(lod):
    parts = []
    for i, shape in enumerate(SHAPES):
        for side in (1, -1):
            m = P._eye(side, shape, i, lod)
            if lod == "low":
                m.v = m.v + P.EYE_AXIS * [1, side, 1] * .011         # clear of the coarser head
            if lod == "lowest":
                m = _far_eye(side, shape, i)
            parts.append((m, None))
            if lod in ("high", "medium"):
                parts.append((ink(m, i, INK_EYE), None))
    c, _ = joints()["sg_eyes"]
    for i, shape in enumerate(SHAPES):
        if lod == "lowest":
            parts.append((dot(c + [-.08, 0, 0], 3 + i), None))
            continue
        for side in (1, -1):
            parts.append((_lid(side, shape, 3 + i, lod), None))
    parts.append((ties("sg_eyes", 5, (.004, .996)), None))
    return parts


# --- feet ------------------------------------------------------------------------------------------

FOOT_CELLS = {"round": (0, 0), "webbed": (1, 0), "sticky": (0, 1)}   # column, row from the bottom of feet.png
FOOT_REACH = .118                                                     # half a cell, metres
FOOT_MID = .030                                                       # cell centre, metres ahead of the foot centre
FOOT_INK = (.97, .97)


def foot_uv(style, q):
    c, r = FOOT_CELLS[style]
    return np.stack([(c + .5 + q[..., 1] / FOOT_REACH * .5) / 2, (r + .5 + (q[..., 0] - FOOT_MID) / FOOT_REACH * .5) / 2], -1)


@lru_cache(maxsize=1)
def melted():
    return dict(np.load(ALPHA / "work" / "feet.npz"))


def _style_foot(style, lod, mat):
    """Left foot before the fit. Always unwrapped from above; the soles are never seen."""
    if style == "round":
        m = P._foot(1, {"high": (8, 4, 0), "medium": (6, 1, 0), "low": (3, 0, 0)}[lod], lod != "low")
        v, f = m.v, m.f
    else:
        v, f = melted()[f"{style}_{lod}_v"], [tuple(int(i) for i in t) for t in melted()[f"{style}_{lod}_t"]]
    uv = foot_uv(style, P.foot_local(v))
    return Mesh(v.copy(), list(f), [[tuple(uv[i]) for i in q] for q in f], [mat] * len(f), [style] * len(f))


def feet(lod, first):
    """Three pairs of feet, faces first to first + 2 of sg_body."""
    if lod == "lowest":                                    # one shape for all three, in the plain color of the foot: compresses well
        v = np.array([(.050, .1125, .040), (.180, .0675, 0), (.180, .180, 0), (.050, -.1125, .040), (.180, -.180, 0), (.180, -.0675, 0)])
        spot = {k: tuple((np.array(c) + .5) / 2) for k, c in FOOT_CELLS.items()}
        return [(Mesh(v, [(0, 1, 2), (3, 4, 5)], [[spot[k]] * 3] * 2, [first + i] * 2, [k] * 2), np.tile([0, 0, 1.], (6, 1))) for i, k in enumerate(FOOT_CELLS)]
    parts = []
    for i, style in enumerate(FOOT_CELLS):
        for side in (1, -1):
            m = _style_foot(style, lod, first + i)
            if side < 0:
                m = P._mirror(m)
            fitted(m)
            m.v[:, 2] = np.maximum(m.v[:, 2], 0)
            parts.append((m, None))
            if lod in ("high", "medium"):
                parts.append((ink(m, first + i, FOOT_INK), None))
    return parts


# --- tails ------------------------------------------------------------------------------------------

TAIL_CELLS = {k: (i % 4, 1 - i // 4) for i, k in enumerate(FACES["sg_tail"])} | {"lily": (2, 0), "lotus": (3, 0)}


def cell_uv(name, u, v):
    c, r = TAIL_CELLS[name]
    return (c + u) / 4, (r + v) / 2


def _polar_rim(ab, radius):
    rho, phi = np.linalg.norm(ab, axis=1), np.arctan2(ab[:, 1], ab[:, 0])
    r = rho * radius(phi - np.pi / 2)
    return r * np.cos(phi), .5 + .5 * r * np.sin(phi)


def _star(ab):
    return _polar_rim(ab, lambda a: 1 - .46 * (2 * np.abs((a / (2 * np.pi / 5) + .5) % 1 - .5)) ** .85)


def _flower(ab):
    return _polar_rim(ab, lambda a: .60 + .40 * np.abs(np.cos(3 * a)) ** .55)


def _fan(ab):
    """Scallop shell: an arc of 156 degrees with ribs, and two straight sides down to the hinge."""
    rho, phi = np.linalg.norm(ab, axis=1), np.arctan2(ab[:, 1], ab[:, 0])
    b = np.angle(np.exp(1j * (phi - np.pi / 2)))
    k = np.clip(np.abs(b) / np.radians(135), 0, 1)
    a = np.radians(78) * k
    r = (.90 + .14 * np.abs(np.cos(a * 4.04)) ** .7) * (1 - .16 * (a / 1.36) ** 2)
    side = np.clip((np.abs(b) - np.radians(135)) / np.radians(45), 0, 1)
    x, s = -np.sign(b) * r * np.sin(a) * (1 - side), r * np.cos(a) * (1 - side)
    return rho * x, .42 + rho * (s - .42)


# outline, length, half width, thickness, root point, direction, disc grids
NEW_TAILS = {
    "flower": (_flower, .144, .072, .011, (-.215, 0, .125), (.287, 0, .958), .5, {"high": (12, 2, 2), "medium": (6, 1, 0), "low": (3, 0, 0)}),
    "shell": (_fan, .114, .114, .016, (-.165, 0, .055), (-.375, 0, .927), 0., {"high": (10, 3, 2), "medium": (6, 1, 0), "low": (3, 0, 0)}),
    "star": (_star, .134, .067, .018, (-.215, 0, .125), (.287, 0, .958), .5, {"high": (10, 2, 2), "medium": (5, 1, 0), "low": (5, 0, 0)}),
}


def _new_tail(name, mat, lod):
    """The approved flower, scallop shell and star of preview_look_traits.py, as closed low-poly blades."""
    outline, length, half, thick, at, up, middle, grids = NEW_TAILS[name]
    up = unit(np.array(up, float))
    face = np.array([-up[2], 0, up[0]])
    o = np.array(at, float) - up * length * middle

    def uv(x, s):
        return cell_uv(name, .5 + .40 * x, .17 + .77 * s)
    if lod == "lowest":
        v = o + np.array([up * length * .12, up * length * .75 + [0, half * .9, 0], up * length * .75 - [0, half * .9, 0]])
        return P.two_sided(v, [uv(0, .12), uv(-.7, .7), uv(.7, .7)], mat, name)
    out = [P.blade(o, up, face, length, half, outline, thick, 0, 0, grids[lod], uv, mat, name)]
    if name != "shell":
        pts = np.array([(-.140, 0, .055), (-.182, 0, .060), (-.205, 0, .118)])

        def curve(s):
            return pts[2] * ((1 - s) ** 2)[:, None] + pts[1] * (2 * s * (1 - s))[:, None] + pts[0] * (s ** 2)[:, None]

        def stem_uv(ab):
            return cell_uv(name, .5 + .40 * ab[1], .075 + .030 * ab[0])
        out.append(P.limb(curve, np.array([-.5, 0, -.85]), lambda s: .0072 + 0 * s, 1, 1, {"high": (3, 3, 2), "medium": (2, 1, 0), "low": (2, 0, 0)}[lod],
                          stem_uv, stem_uv, mat, name, 6.0))
    if name == "flower" and lod != "low":
        out.append(P.lobe(o + up * length * .5 + face * thick * .75, face, up, .022, .022, .013, (4, 1) if lod == "high" else (2, 1),
                          lambda ab: cell_uv(name, .945 + .030 * ab[0], .945 + .022 * ab[1]), mat, name))
    return Mesh.join(out)


def _tail_line(name, m):
    """Contour width. It fades out in the notches of flower and star, where a grown shell would cut through itself."""
    if name not in ("flower", "star"):
        return None
    _, length, half, _, at, up, middle, _ = NEW_TAILS[name]
    up = unit(np.array(up, float))
    q = m.v - np.array(at, float)
    r = np.hypot(q @ up / (length / 2), q[:, 1] / half)
    n = np.linalg.norm(q - (q @ up)[:, None] * up - q * [0, 1, 0], axis=1)
    inner = (r < 1.1) & (n < .024)
    return np.where(inner, -.0025 + (P.INK_WIDTH + .0025) * P.smooth(.62, .90, r), P.INK_WIDTH)


def link_tail(lod):
    parts = []
    for i, name in enumerate(FACES["sg_tail"]):
        if i < 3:
            shape = name.replace("_", "-")
            m = P._tail(shape, i, lod)
            u0, v0, du, dv = P.accent_cell("spriglet_tail", i)
            m.uv = [[cell_uv(name, (c[0] - u0) / du, (c[1] - v0) / dv) for c in q] for q in m.uv]
        else:
            m = _new_tail(name, i, lod)
        m.m = [i] * len(m.f)
        parts.append((m, None))
        if lod in ("high", "medium"):
            parts.append((ink(m, i, cell_uv(name, .06, .94), _tail_line(name, m)), None))
    parts.append((ties("sg_tail", 5, cell_uv("star", .06, .94)), None))
    return parts


# --- young: glitter fantail, jelly bubble, lily leaf ----------------------------------------------------

TAIL, SWING = .62, .95                                      # as approved in the bubble
BABY_YOUNG = .84                                            # the approved baby has .52 / .62 of it
LILY = (np.array([0., -.02, .0005]), .380)
JELLY = (np.array([-.040, -.112, .256]), .378, .260)         # centre, radius, depth below the centre
STEM = .55                                                  # where on the tail's path the stem's first ring sits
CEN = np.array([0, 0, .150])


def _mid(t):
    t = np.asarray(t, float)
    return np.stack([-.085 - .11 * np.sin(np.pi * np.minimum(t, 1) * .62) * TAIL ** .5, -.50 * TAIL * np.maximum(t, 0) ** 1.15,
                     .115 + SWING * (.21 * t * t - .04 * np.sin(np.pi * t)) * TAIL ** .3], -1)


def _frame(t):
    f = unit(_mid(np.asarray(t) + .01) - _mid(np.maximum(np.asarray(t) - .01, 0)))
    s = unit(np.cross(f, [0, 0, 1.0]))
    return s, np.cross(s, f)


def _skin(d):
    """Skin point in direction d seen from the belly."""
    s, t = fit()
    return P.body().hit(np.broadcast_to(CEN, d.shape), d) * s + t


def _skin_normal(p):
    s, t = fit()
    return P.body().normal((p - t) / s)


# Outline of the fantail in units of FAN: (along the middle, across), from the stem around one lobe to the cleft. Mirrored for the other.
LOBE = np.array([(0, .13), (.15, .145), (.32, .23), (.50, .40), (.68, .60), (.87, .75), (1.05, .81), (1.19, .73), (1.24, .55), (1.20, .36), (1.11, .19), (1.02, .07), (.99, 0)])
ROLL = np.radians(15)
FAN, LIFT_ANGLE, OUT = .219, np.radians(54), unit(np.array([-.66, -.75, 0.]))


@lru_cache(maxsize=1)
def outline():
    """w (-1..1, even steps along the edge) -> outline point, as a smooth curve."""
    from scipy.interpolate import CubicSpline
    pts = np.concatenate([LOBE * [1, -1], LOBE[-2::-1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    fine = CubicSpline(t, pts)(np.linspace(0, t[-1], 2001))
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    return arc / arc[-1] * 2 - 1, fine, arc[-1]


def fan_flat(u, w):
    """Flat fan: u = 0 is the stem's ring, u = 1 the edge."""
    at, fine, _ = outline()
    edge = np.stack([np.interp(w, at, fine[:, i]) for i in (0, 1)], -1)
    edge = edge * (1 + .009 * np.cos(w * np.pi * 7) * P.smooth(.5, .9, np.hypot(*edge.T)))[:, None]
    top = fine[1000:][::-1]                                     # upper half, from the stem outward
    top = top[:top[:, 1].argmax() + 1]
    rim = lambda a: np.interp(a, top[:, 0], top[:, 1])  # noqa: E731
    a = u * edge[:, 0]
    share = (1 - u) * np.sin(w * np.pi / 2) + u * edge[:, 1] / rim(edge[:, 0])
    return np.stack([a, share * rim(a)], -1)                    # the rays bend with the outline and never cross it


def fan_axes():
    z = np.array([0, 0, 1.0])
    e1 = np.cos(LIFT_ANGLE) * OUT + np.sin(LIFT_ANGLE) * z
    e2, n = -np.sin(LIFT_ANGLE) * OUT + np.cos(LIFT_ANGLE) * z, unit(np.cross(OUT, z))
    return e1, np.cos(ROLL) * e2 + np.sin(ROLL) * n, np.cos(ROLL) * n - np.sin(ROLL) * e2      # rolled, so no view sees it edge-on


def tail_point(u, phi):
    """Closed tail: a small stem that opens into two thin flowing lobes. phi runs around it, front side first."""
    turn = (phi + np.pi / 2) % (2 * np.pi)
    w = np.where(turn <= np.pi, turn, 2 * np.pi - turn) / np.pi * 2 - 1
    flat = fan_flat(u, w)
    a, b = np.maximum(flat[:, 0], 0), flat[:, 1]
    far = np.hypot(a, b)
    e1, e2, n = fan_axes()
    wave = np.sin(w * np.pi * 7) * u ** 3 * P.smooth(.45, .95, far) * P.smooth(.02, .30, np.abs(w))              # regular ripple along the edge
    bend = .11 * np.sin(np.pi * 1.5 * a) * a ** .5 + .22 * b * a       # each lobe swings out and back, one lobe to each side
    thick = (.115 * (1 - P.smooth(0, .36, a)) + .0015) * np.sqrt(1 - np.minimum(u, 1) ** 3)
    side = bend + .050 * wave + thick * np.cos(phi)
    start = tail_root() + unit(_mid(STEM) - CEN) * .020 + [0, 0, .004]
    return start + FAN * (a[:, None] * e1 + b[:, None] * e2 + side[:, None] * n)


def collar_point(k, phi, lift=.0025):
    """The skin rising into the stem: k = 0 lies on the skin, k = 1 is the stem's first ring. Smooth at both ends."""
    o = np.zeros(len(phi))
    end = tail_point(o, phi)
    go = fan_axes()[0]
    a = unit(_mid(STEM) - CEN)
    d = unit(end - CEN)
    q = unit(d - (d @ a)[:, None] * a)
    th = np.arccos(np.clip(d @ a, -1, 1)) + .30
    on = lambda x: _skin(np.cos(x)[:, None] * a + np.sin(x)[:, None] * q)  # noqa: E731
    rim = on(th)
    rise = unit(on(th - .03) - rim)
    rim = rim + _skin_normal(rim) * lift
    far = np.linalg.norm(end - rim, axis=1)[:, None]
    k = np.asarray(k)[:, None]
    p = ((2 * k ** 3 - 3 * k ** 2 + 1) * rim + (k ** 3 - 2 * k ** 2 + k) * rise * far * 1.25
            + (3 * k ** 2 - 2 * k ** 3) * end + (k ** 3 - k ** 2) * go * far * 1.0)
    d = unit(p - CEN)
    low = np.maximum(lift + .003 * k[:, 0] - ((p - _skin(d)) * d).sum(1), 0)          # never dip into the skin
    return p + d * low[:, None]


def collar_uv(k, turn):
    return .02 + .96 * turn, .02 + .18 * k


def fan_uv(flat):
    """The fan is laid flat into the texture, so nothing on it is stretched."""
    return .02 + .96 * (flat[..., 1] + .85) / 1.7, .26 + .72 * (flat[..., 0] + .02) / 1.27


def _loft(rows, more, n, lift):
    """Collar, stem and fan as one closed skin with shared normals: nothing to see where one face ends and the next begins."""
    k = np.linspace(0, 1, rows + 1)[:-1]
    u = np.linspace(0, 1, more + 1)
    phi = 2 * np.pi * np.arange(n) / n - np.pi / 2
    ring = [collar_point(np.full(n, x), phi, lift) for x in k] + [tail_point(np.full(n, x), phi) for x in u]
    v = np.concatenate(ring)
    turn = np.arange(n) / n * 4
    w = np.where(turn <= 2, turn, 4 - turn) - 1
    f, uv, mat = [], [], []
    for j in range(rows + more):
        for i in range(n):
            q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            f.append(tuple(r * n + c % n for r, c in q))
            uv.append([collar_uv(r / rows, c / n) for r, c in q] if j < rows else [tuple(fan_uv(fan_flat(u[[r - rows]], w[[c % n]]))[i][0] for i in (0, 1)) for r, c in q])
            mat.append(4 if j < rows else 0)
    m = Mesh(v, f, uv, mat, ["young"] * len(f))
    c = ring[rows].mean(0)
    out = (m.normals()[rows * n:(rows + 1) * n] * (ring[rows] - c)).sum() > 0
    if not out:
        m.f, m.uv = [q[::-1] for q in m.f], [q[::-1] for q in m.uv]
    nor = m.normals()
    row = np.repeat(np.arange(rows + more + 1), n)
    x = np.clip(row / rows, 0, 1)
    keep = (1 - P.smooth(0, .45, x))[:, None]
    nor = unit(nor * (1 - keep) + _skin_normal(v) * keep)
    flat = (nor @ fan_axes()[2])[:, None]                                       # calmer light on the thin part
    calm = .55 * P.smooth(.1, .6, np.where(row > rows, (row - rows) / more, 0))[:, None]
    nor = unit(nor * (1 - calm) + np.sign(flat) * fan_axes()[2] * calm)
    return m, nor, row


def _pick(m, on, mat=None, v=None):
    on = [i for i, q in enumerate(m.f) if on(i, q)]
    return Mesh(m.v if v is None else v, [m.f[i] for i in on], [m.uv[i] for i in on], [m.m[i] if mat is None else mat for i in on], [m.part[i] for i in on])


def _rim(mesh, rim, r):
    """Thin dark line around the fin: a three-sided tube."""
    p, n = mesh.v[rim], mesh.normals()[rim]
    t = unit(np.gradient(p, axis=0))
    b = unit(np.cross(t, n))
    n = np.cross(b, t)
    ring = [p + (np.cos(a) * n + np.sin(a) * b) * r for a in (0, 2.094, 4.189)]
    v, k = np.concatenate(ring), len(p)
    f = [(c * k + i, c * k + i + 1, ((c + 1) % 3) * k + i + 1, ((c + 1) % 3) * k + i) for c in range(3) for i in range(k - 1)]
    m = Mesh(v, f, [[(.02, .02)] * 4] * len(f), [1] * len(f), ["rim"] * len(f))
    out = (m.normals() * (v - np.tile(p, (3, 1)))).sum()
    return m if out > 0 else Mesh(v, [q[::-1] for q in f], m.uv, m.m, m.part)


def _jelly(rows, n):
    c, r, down = JELLY
    k, a = np.meshgrid(np.linspace(0, 1, rows), np.arange(n) * 2 * np.pi / n, indexing="ij")
    th, a = k.reshape(-1) * np.pi, a.reshape(-1)
    z = -np.cos(th)
    q = np.sin(th) ** np.where(z < 0, .55, 1.0)            # a little heavy at the bottom, like a drop on a leaf
    v = c + np.stack([r * q * np.cos(a), r * q * np.sin(a), np.where(z < 0, down, r) * z], -1)
    f, uv = [], []
    for j in range(rows - 1):
        for i in range(n):
            e = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            if j == 0:
                e = [(0, 0), (1, i + 1), (1, i)]
            elif j == rows - 2:
                e = [(j, i), (j, i + 1), (rows - 1, 0)]
            f.append(tuple(x * n + y % n for x, y in e))
            uv.append([((y if x not in (0, rows - 1) else i + .5) / n, .01 + .98 * x / (rows - 1)) for x, y in e])
    return Mesh(v, f, uv, [2] * len(f), ["jelly"] * len(f))


def _lily(n, m):
    c, r = LILY
    notch, turn = .16, 2.4
    v, uvp = [], []
    for j in range(m + 1):
        for i in range(n + 1):
            a, q = turn + notch + (2 * np.pi - 2 * notch) * i / n, j / m
            v.append(c + [r * q * np.cos(a), r * q * np.sin(a), .004 + .030 * q ** 4])
            uvp.append(cell_uv("lily", .5 + .47 * q * np.cos(a - turn), .5 + .47 * q * np.sin(a - turn)))
    f = [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(m) for i in range(n)]
    f = [q if j_ else (q[0], q[1], q[2]) for q, j_ in zip(f, [k // n for k in range(len(f))])]
    return Mesh(np.array(v), f, [[uvp[i] for i in q] for q in f], [0] * len(f), ["lily"] * len(f))


def _lotus(at, s, rings, grid):
    out = []
    for ring, (n, tilt, q) in enumerate(rings):
        for i in range(n):
            t = 2 * np.pi * (i + .5 * ring) / n
            d = np.array([np.cos(t) * np.cos(tilt), np.sin(t) * np.cos(tilt), np.sin(tilt)])
            face = np.array([-np.cos(t) * np.sin(tilt), -np.sin(t) * np.sin(tilt), np.cos(tilt)])
            out.append(P.blade(np.asarray(at) + [0, 0, s * .06], d, face, s * .92 * q, s * .23 * q, P.leaf_outline, s * .05, .25, .10, grid,
                               lambda x, k: cell_uv("lotus", .5 + .40 * x, .08 + .84 * k), 0, "lotus"))
    out.append(P.lobe(np.asarray(at) + [0, 0, s * .12], [0, 0, 1.], [1., 0, 0], s * .15, s * .15, s * .14, (2, 0),
                      lambda ab: cell_uv("lotus", .93 + .03 * ab[0], .93 + .03 * ab[1]), 0, "lotus"))
    return Mesh.join(out)


ANCHOR = .022
LOTUS = ((.110, .310, .018), .130)


def tail_root():
    """Pivot of sg_young, just over the skin. Shrinking the link toward it for the baby keeps the collar on the body."""
    a = unit(_mid(STEM) - CEN)
    return _skin(a[None])[0] + a * ANCHOR


def _young_far():
    """Lowest LOD of sg_young, made to compress. A grown frog carries this link as a hidden speck, and a speck costs exactly
    what this file is above 384 bytes. So: corners on simple fractions of the box, normals along the axes, and three
    identical faces (outline, sparkle, collar) that hold only the box."""
    c, h = joints()["sg_young"]
    at = lambda q: c + 2 * h * np.array(q, float)  # noqa: E731
    fin = np.array([(.125, .125, 0), (-.125, -.25, .125), (0, 0, .3125)])
    uv = [(.5, .25), (0, .875), (1, .875)]
    tail = Mesh(at(np.concatenate([fin, fin])), [(0, 1, 2), (5, 4, 3)], [uv, uv[::-1]], [0, 0], ["fin"] * 2)
    side = np.sign((tail.normals()[:1] @ [1, 0, 0])) * np.array([1., 0, 0])
    ball = [(.5, 0, 0), (.125, .375, 0), (-.25, 0, 0), (.125, -.375, 0), (.125, 0, .5), (.125, 0, -.25)]
    f = [(k, (k + 1) % 4, 4) for k in range(4)] + [((k + 1) % 4, k, 5) for k in range(4)]
    spot = [(0, .5), (.5, .5), (0, .5), (.5, .5), (.25, 1), (.25, 0)]
    bubble = Mesh(at(ball), f, [[spot[k] for k in q] for q in f], [2] * 8, ["jelly"] * 8)
    return ([(tail, np.concatenate([np.tile(side, (3, 1)), np.tile(-side, (3, 1))])), (bubble, np.tile([0, 0, 1.], (6, 1)))]
            + [(ties("sg_young", k, (0, 0)), None) for k in (1, 3, 4)])


def link_young(lod):
    if lod == "lowest":
        return _young_far()
    tie = (ties("sg_young", 1), None)
    rows, more, n = {"high": (6, 10, 144), "medium": (3, 4, 60), "low": (1, 2, 20)}[lod]
    m, nor, row = _loft(rows, more, n, LOW_LIFT[lod][2] + (.0006 if lod == "high" else .001))
    first = lambda q: row[list(q)].min()  # noqa: E731
    side = np.minimum(1, 3 * np.abs(np.sin(2 * np.pi * np.tile(np.arange(n) / n, rows + more + 1))))[:, None]      # no overhang at the edge
    shine = m.v + nor * side * {"high": .0011, "medium": .002, "low": .004}[lod]
    parts = [(m, nor), tie, (_pick(m, lambda i, q: first(q) >= rows * .5, 3, shine), nor)]
    if lod != "low":
        u = np.clip((row - rows) / more, 0, 1)
        x = np.clip(row / rows, 0, 1)
        width = -.004 + (P.INK_WIDTH + .004) * .70 * P.smooth(.45, 1, x)      # the line grows out of the skin, no ring at the join
        turn = np.tile(np.arange(n) / n * 4, rows + more + 1)
        out = np.where(row > rows, fan_flat(u, np.where(turn <= 2, turn, 4 - turn) - 1)[:, 0], 0)
        width = np.where(out > 0, P.INK_WIDTH * (.10 + .90 * P.smooth(.14, .34, out)) * (1 - .8 * P.smooth(.36, .60, out)), width)          # from here the edge line takes over
        hull = _pick(m, lambda i, q: first(q) >= rows * .45 and out[list(q)].max() <= .64)
        line = ink(Mesh(m.v, hull.f, hull.uv, hull.m, hull.part), 1, width=width)
        parts.append((line, None))
        half = n // 2
        ids = [(rows + more) * n + i for i in range(half + 1)]
        arc = np.abs(np.linspace(-1, 1, half + 1))
        parts.append((_rim(m, ids, (.0016 if lod == "high" else .0020) * (1 - P.smooth(.93, 1, arc))[:, None] + 1e-5), None))
    parts.append((_jelly(*{"high": (15, 26), "medium": (8, 12), "low": (6, 8)}[lod]), None))
    return parts


# Speech bubble. It lies flat in the leaf's box: +X is its upper end, Y its width, Z its thickness. To talk, the script stands the link
# upright (local +X up, local -Z to the front). So the local Z size stays small and the hover text starts near the middle of the bubble.
TALK = {"mid": .135, "tall": .225, "wide": .395, "tail": (-.240, .028), "root": .062}


def _speech_edge(a):
    """Outline (up, side) at angle a from the upper end: a soft rounded box with one small tail."""
    k = 2 / 3.0
    c, s = np.cos(a), np.sin(a)
    x, y = TALK["tall"] * np.sign(c) * np.abs(c) ** k, TALK["wide"] * np.sign(s) * np.abs(s) ** k
    return x, y


@lru_cache(maxsize=None)
def _speech(rings, n, tip):
    """Puffy bubble: front and back dome welded at the edge. The tail is a small horn that grows out of the lower edge."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x, y = _speech_edge(a)
    q = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 2 * rings + 1))
    v, f = [], []
    for z in q:
        k = (1 - abs(z) ** 2.6) ** (1 / 2.6) if abs(z) < 1 else 0
        v.append(np.stack([TALK["mid"] + x * k, y * k, 0 * x + z * (LEAF_Z - .004)], -1))
    v = np.concatenate(v)
    for j in range(2 * rings):
        for i in range(n):
            p = [j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i]
            f += [(p[0], p[1], p[2])] if j == 2 * rings - 1 else [(p[0], p[2], p[3])] if j == 0 else [(p[0], p[1], p[2]), (p[0], p[2], p[3])]
    if tip:
        rows, sides = tip
        s = np.linspace(0, 1, rows + 1)
        base = np.array([TALK["mid"] - TALK["tall"] + .055, -.045, 0])
        end = np.array([TALK["tail"][0], TALK["tail"][1], 0])
        g = 2 * np.pi * np.arange(sides) / sides
        z0 = len(v)
        ring = [base + (end - base) * [u, u ** 1.6, 0] + (1 - u) ** .8 * np.stack([0 * g, TALK["root"] * np.cos(g), .040 * np.sin(g)], -1) for u in s[:-1]]
        v = np.concatenate([v, *ring, [end]])
        for j in range(rows - 1):
            for i in range(sides):
                p = [z0 + j * sides + i, z0 + j * sides + (i + 1) % sides, z0 + (j + 1) * sides + (i + 1) % sides, z0 + (j + 1) * sides + i]
                f += [(p[0], p[1], p[2]), (p[0], p[2], p[3])]
        f += [(z0 + (rows - 1) * sides + i, z0 + (rows - 1) * sides + (i + 1) % sides, len(v) - 1) for i in range(sides)]
    from alpha_kit import weld
    m = weld(Mesh(v, f, [[(0, 0)] * 3] * len(f), [1] * len(f), ["horn" if i >= 2 * n * (2 * rings - 1) else "speech" for i in range(len(f))]))
    n0 = m.normals()
    body = [i for i, p in enumerate(m.part) if p == "speech"]
    ids = np.unique([k for i in body for k in m.f[i]])
    if ((m.v[ids] - [TALK["mid"], 0, 0]) * n0[ids]).sum() < 0:
        m.f = [q[::-1] if p == "speech" else q for q, p in zip(m.f, m.part)]
    horn = [i for i, p in enumerate(m.part) if p == "horn"]
    if horn:
        ids = np.unique([k for i in horn for k in m.f[i]])
        axis = np.array([0, 1, 0]) * np.interp(m.v[ids][:, :1], [TALK["tail"][0], TALK["mid"] - TALK["tall"] + .055], [TALK["tail"][1], -.045])
        if ((m.v[ids] * [0, 1, 1] - axis) * n0[ids]).sum() < 0:
            m.f = [q[::-1] if p == "horn" else q for q, p in zip(m.f, m.part)]
    m.uv = [[speech_uv(m.v[k]) for k in q] for q in m.f]
    return m


def speech_uv(p):
    """The picture is laid flat over the bubble: up in the picture is up in the bubble."""
    return .5 + p[1] / .828 * .94, .5 + p[0] / .768 * .94


SPEECH_INK = (.012, .012)


def link_leaf(lod):
    """Face 0: lily leaf with lotus. A link of its own, so the young tail can shrink without it. Face 1: speech bubble."""
    if lod == "lowest":
        return _leaf_far()
    c, _ = joints()["sg_leaf"]
    m = _speech(*{"high": (7, 44, (7, 14)), "medium": (4, 24, (4, 8)), "low": (2, 12, (1, 4))}[lod])
    m = Mesh(m.v + c, m.f, m.uv, m.m, m.part)
    parts = [(ties("sg_leaf", 0, cell_uv("lily", .5, .5)), None), (m, None)]
    if lod != "low":
        parts.append((ink(m, 1, SPEECH_INK, np.full(len(m.v), .0034)), None))
    parts.append((_lily(*{"high": (32, 4), "medium": (18, 2), "low": (9, 1)}[lod]), None))
    if lod == "high":
        parts.append((_lotus(*LOTUS, [(8, .28, 1.0), (7, .62, .86), (5, 1.0, .66)], (2, 0, 0)), None))
    elif lod == "medium":
        parts.append((_lotus(*LOTUS, [(6, .45, 1.0)], (2, 0, None)), None))
    return parts


def _leaf_far():
    """Lowest LOD: a hidden speck on a grown frog, so it has to stay below 384 bytes (see _young_far)."""
    c, h = joints()["sg_leaf"]
    at = lambda q: c + 2 * h * np.array(q, float)  # noqa: E731
    leaf = Mesh(at([(.5, 0, -.375), (0, .5, -.375), (-.5, 0, -.375), (0, -.5, -.375)]), [(0, 1, 2, 3)], [[(.75, .25), (.625, .5), (.5, .25), (.625, 0)]], [0], ["lily"])
    ball = [(.5, 0, 0), (.25, .5, 0), (-.3125, 0, 0), (.25, -.5, 0), (.25, 0, .5), (.25, 0, -.5)]
    f = [(k, (k + 1) % 4, 4) for k in range(4)] + [((k + 1) % 4, k, 5) for k in range(4)]
    talk = Mesh(at(ball), f, [[(.5, .5)] * 3] * 8, [1] * 8, ["speech"] * 8)
    side = np.array([(0, 0, 1.)] * 5 + [(0, 0, -1.)])
    return [(leaf, np.tile([0, 0, 1.], (4, 1))), (talk, side), (ties("sg_leaf", 0, (.5, .25)), None)]


# --- hats ---------------------------------------------------------------------------------------------------

def _wear_far():
    """Lowest LOD: the same little tent for all six hats, each in its own color. Identical faces compress to almost nothing."""
    from alpha_wear import FAR
    c, h = joints()["sg_wear"]
    v = c + 2 * h * np.array([(.375, 0, -.375), (0, .375, -.375), (-.375, 0, -.375), (0, -.375, -.375), (0, 0, .25)])
    f = [(k, (k + 1) % 4, 4) for k in range(4)]
    n = np.tile([0, 0, 1.], (5, 1))
    parts = []
    for i, name in enumerate(HATS):
        u = tuple(float(np.round(q * 16) / 16 + 1 / 32) for q in np.array(WEAR.uv(FAR[name][0], np.pi, FAR[name][1])))
        parts += [(Mesh(v, f, [[u] * 3] * 4, [i] * 4, ["tent"] * 4), n), (ties("sg_wear", i, u), None)]
    return parts


def link_wear(lod):
    if lod == "lowest":
        return _wear_far()
    parts = []
    for i, name in enumerate(HATS):
        m = seated(name, lod, head_top())
        parts.append((Mesh(m.v, m.f, m.uv, [i] * len(m.f), m.part), None))
    return parts + [(ties("sg_wear", 0, WEAR.uv("ink", np.pi, .5)), None)]


BUILD = {"sg_body": link_body, "sg_eyes": link_eyes, "sg_arm_l": lambda l: link_arm(1, l), "sg_arm_r": lambda l: link_arm(-1, l),
         "sg_tail": link_tail, "sg_young": link_young, "sg_leaf": link_leaf, "sg_wear": link_wear}
