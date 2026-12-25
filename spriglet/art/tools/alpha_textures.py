"""Paint the tintable textures of the pre-alpha kit and work out the tint table.

    python tools/alpha_textures.py            writes alpha/textures/*.png and alpha/work/tints.json

One skin, one belly and eight patterns are painted near white with their own shading. Second Life multiplies a
texture by the face color, so a tint from look_table.json gives every body and belly color without another upload.
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.ndimage import gaussian_filter, map_coordinates  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

import preview_look_textures as L  # noqa: E402   the lead's palette, pattern shapes and pupils
import alpha_shapes as S  # noqa: E402

B, P = L.B, L.P
mix, step, wash, rgb, SHARED = B.mix, B.step, B.wash, B.rgb, B.SHARED
OUT, WORK = S.ALPHA / "textures", S.ALPHA / "work"
SEED = P.CFG["textures"]["seed"]
BODY = ["moss", "butter", "coral", "pond-blue", "lavender", "bubblegum", "snow", "midnight"]
BELLY = ["cream", "peach", "mint", "sky"]
PATTERN = ["spots", "clear", "freckles", "bands", "hearts", "stars", "strawberry", "galaxy"]
EYES = ["cocoa", "amber", "jade", "ocean", "rose", "violet", "gold", "rainbow"]
PUPIL = ["round", "star", "heart", "moon"]


def save(rgbimg, name, alpha=None):
    img = np.clip(rgbimg, 0, 1)
    if alpha is not None:
        img = np.concatenate([img, np.clip(alpha, 0, 1)[..., None]], -1)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray((img[::-1] * 255 + .5).astype(np.uint8)).save(OUT / f"{name}.png", optimize=True)


# --- tints ------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def tones():
    """Split the eight palettes into one shared shading and one tint each: palette[color][zone] ~ tint * tone."""
    zones = ("main", "top", "low", "back")
    pal = np.array([[rgb(P.CFG["palettes"][c][z]) for z in zones] for c in BODY])
    w = np.array([.46, .24, .12, .18])[None, :, None]
    t = np.log(pal)
    tint = (t * w).sum(1, keepdims=True)
    tone = np.exp((t - tint).mean(0))
    peak = tone[[0, 1]].max(0) * 1.03                     # brightest skin becomes white; the warm hem may clip a little
    tone, tint = tone / peak, np.exp(tint[:, 0]) * peak
    return dict(zip(zones, tone)), {c: np.minimum(x, 1) for c, x in zip(BODY, tint)}


# --- surface lookup ----------------------------------------------------------------------------

def direction(ab, front):
    rho = np.linalg.norm(ab, axis=-1)
    th = rho * np.pi / 2 if front else np.pi - rho * np.pi / 2
    q = ab / np.maximum(rho, 1e-9)[..., None]
    return np.stack([np.cos(th), np.sin(th) * q[..., 0], np.sin(th) * q[..., 1]], -1)


REACH = 1.06


@lru_cache(maxsize=2)
def _surface(front, n=341):
    g = np.linspace(-REACH, REACH, n)
    a, b = np.meshgrid(g, g, indexing="xy")
    d = direction(np.stack([a, b], -1).reshape(-1, 2), front)
    s, t = S.fit()
    v = np.concatenate([P.body().hit(np.broadcast_to(P.CORE, k.shape), k) for k in np.array_split(d, 24)]) * s + t
    return v.reshape(n, n, 3)


def surface(ab, front):
    """Skin position for island coordinates, a little past the seam so both islands carry the same picture there."""
    t = _surface(front)
    k = (np.asarray(ab) + REACH) / (2 * REACH) * (len(t) - 1)
    return np.stack([map_coordinates(t[..., i], [k[:, 1], k[:, 0]], order=1, mode="nearest") for i in range(3)], -1)


def belly_alpha(p):
    """The approved cream front, without a hard end at the chin line so it can lie on the skin as its own face."""
    return B.belly_mask(p)


class Skin:
    """Every texel of an atlas that lies on the body, in the form build_textures expects."""

    def __init__(self, size, belly=False):
        g = (np.arange(size) + .5) / size
        u, v = np.meshgrid(g, g)
        self.size, self.filled, self.p = size, np.zeros((size, size), bool), []
        idx = []
        if belly:
            isl = [(True, (np.stack([u, v], -1) - .5) * S.BELLY_R / .49)]
        else:
            isl = []
            for front, name in ((True, "shell_front"), (False, "shell_back")):
                (cx, cy), (rx, ry) = P.BODY_UV[name]
                isl.append((front, np.stack([(u - cx) / rx * (1 if front else -1), (v - cy) / ry], -1)))
        for front, ab in isl:
            on = np.linalg.norm(ab, axis=-1) < REACH - .02
            if not belly:
                on &= ~self.filled
            self.p.append(surface(ab[on], front))
            idx.append(np.flatnonzero(on.reshape(-1)))
            self.filled |= on
        self.p, self.idx = np.concatenate(self.p), np.concatenate(idx)
        self.zone = {"shell": np.ones(len(self.p)), "arm": np.zeros(len(self.p)), "foot": np.zeros(len(self.p))}
        b = P.body()
        self.eye, self.mouth = P.eye_frame()[0], b.hit(np.array([0, 0, .262]), np.array([1., 0, 0]))[0]

    near = B.BodyCanvas.near

    def image(self, values, empty=0.0):
        values = np.asarray(values, float)
        out = np.full((self.size * self.size,) + values.shape[1:], empty, float)
        out[self.idx] = values
        return out.reshape((self.size, self.size) + values.shape[1:])


# --- skin and belly ---------------------------------------------------------------------------------

def foot_shade(p):
    """Soft contact near the ground. No arm or foot contour: both can move away or be hidden."""
    return .55 * step(.030, .0, p[:, 2]) + .35 * step(.030, .0, P.foot_sdf(P.foot_local(p)))


def crease(p):
    gap = P.thigh(p) - P._torso(p)
    front = step(.03, .06, p[:, 0]) * (1 - step(.055, .105, p[:, 2]))
    return np.exp(-(gap / .0026) ** 2) * front


def skin_tone(p, arm=0.0):
    t, _ = tones()
    h = p[:, 2] / P.H
    c = mix(np.broadcast_to(t["low"], p.shape), t["main"], step(-.02, .44, h))
    c = mix(c, t["top"], .8 * step(.62, .98, h))
    c = mix(c, t["back"], .65 * step(.01, -.13, p[:, 0]) * step(0, .35, h))
    c = c * (1 + .035 * wash(p, 22, SEED) + .018 * wash(p, 90, SEED + 9))[:, None]
    chest = np.exp(-((np.abs(p[:, 1]) - .115) / .05) ** 2 - ((p[:, 2] - .150) / .055) ** 2) * step(0, .07, p[:, 0])
    c = mix(c, np.array([1.05, 1.03, 1.0]), .34 * np.clip(np.maximum(arm, chest), 0, 1))
    face = np.exp(-(np.abs(p[:, 1]) / .075) ** 2) * step(.225, .262, p[:, 2]) * step(.05, .12, p[:, 0])
    return mix(c, np.array([1.05, 1.03, 1.0]), .30 * face)


def mouth(c, skin, k=1.0):
    p = c.p
    y, z = p[:, 1], p[:, 2] - c.mouth[2]
    d = np.abs(z - (.0095 * (y / .023) ** 2 - .004)) / .0026
    line = (1 - step(.7, 1.5, d)) * (1 - step(.92, 1.04, np.abs(y) / .023)) * (p[:, 0] > .05)
    return mix(skin, rgb(SHARED["line"]), .90 * line * k)


def finish(c, col):
    p = c.p
    ring = np.exp(-(np.maximum(c.near(c.eye) - P.EYE_R, 0) / .0045) ** 2)
    col = mix(col, col * [.80, .70, .55], .28 * ring)
    col = mix(col, col * [.74, .58, .44], .45 * np.clip(foot_shade(p), 0, 1))
    col = mix(col, rgb(SHARED["line"]), .45 * crease(p))
    return mouth(c, col)


def paint_skin():
    c = Skin(1024)
    img = c.image(finish(c, skin_tone(c.p)))
    filled = c.filled.copy()
    # arms: same paint, looked up on the arm mesh
    from sg_geometry import raster_uv
    for side in (1, -1):
        m = S.fitted(P._arm(side, (8, 6, 3)))
        tri, tuv, _, _ = m.triangles()
        ids, bary, _ = raster_uv(tuv, 1024)
        on = ids >= 0
        p = (m.v[tri[ids[on]]] * bary[on][..., None]).sum(1)
        at = S._arm_at(p)
        col = skin_tone(p, 1 - step(.55, .95, at) * .55)
        hand = np.linalg.norm(P._mirror_y(p) - S._arm_point(0.0), axis=1)
        col = mix(col, tones()[0]["low"] * [1.02, 1.0, .98], .35 * (1 - step(.012, .040, hand)))
        a = P.unit(S._arm_point(1.0) - S._arm_point(0.0))
        across = np.cross(a, P.body().normal(S._arm_point(0.0))[0])
        q = P._mirror_y(p) - S._arm_point(0.0)
        for o in (-.0062, .0062):
            line = (1 - step(.5, 1.5, np.abs(q @ across - o) / .0013)) * (1 - step(.007, .011, np.linalg.norm(q, axis=1)))
            col = mix(col, rgb(SHARED["line"]), .35 * line)
        img[on] = col
        filled |= on
    img[~filled] = tones()[0]["main"]
    save(B.bleed(img, filled, 14), "skin")


def paint_belly():
    c = Skin(512, belly=True)
    h = c.p[:, 2] / P.H
    ratio = np.mean([rgb(L.A["belly"][b][0]) / rgb(L.A["belly"][b][1]) for b in BELLY], 0)
    col = mix(np.broadcast_to(ratio, c.p.shape), np.ones(3), step(.10, .75, h)) * (1 + .012 * wash(c.p, 40, SEED + 4))[:, None]
    a = belly_alpha(c.p)
    m, strokes = blush(c)
    col = mix(col, rgb(SHARED["blush"]) * [1.08, 1.0, .95], .88 * m)
    col = mix(col, rgb(SHARED["blush"]) * [.88, .62, .62], .75 * strokes)
    img, al = c.image(finish(c, col), 1.0), c.image(a)
    save(B.bleed(img, c.filled, 40), "belly", al)


# --- pattern shells -------------------------------------------------------------------------------------

def blush(c):
    p = c.p
    cheek = c.eye + np.array([-.004, .012, -1.36 * P.EYE_R])
    soft = np.exp(-(c.near(cheek) / .030) ** 2)
    q = P._mirror_y(p) - P.body().hit(cheek[None] - P.EYE_AXIS * .05, P.EYE_AXIS[None])[0]
    u, v = q @ P.eye_frame()[2], q @ P.eye_frame()[3]
    line = np.zeros(len(p))
    for o in (-.011, 0.0, .011):
        s = (1 - step(.0011, .0022, np.abs(u - o - .45 * v))) * (1 - step(.0055, .0080, np.abs(v)))
        line = np.maximum(line, s * (np.abs(q @ P.EYE_AXIS) < .03))
    return soft, line


def decals(c, name):
    """The lead's hearts, stars and seeds, minus every one that the belly, an eye or the mouth would cut in half."""
    p, b = c.p, P.body()
    keep = (1 - belly_alpha(p)) * step(1.10 * P.EYE_R, 1.25 * P.EYE_R, c.near(c.eye)) * step(.030, .045, np.linalg.norm(p - c.mouth, axis=1))
    rng, out, put = np.random.default_rng(11), np.zeros(len(p)), []
    want, gap, size = {"hearts": (46, .044, .0165), "stars": (50, .042, .0165), "strawberry": (95, .031, .0072), "galaxy": (150, .017, .0040)}[name]
    s_, t_ = S.fit()
    shape = {"hearts": L.heart, "stars": L.star, "galaxy": lambda u, v: np.hypot(u, v) - 1,
             "strawberry": lambda u, v: np.hypot(u * (1.35 + .45 * v), v * .75) - 1}[name]
    for _ in range(6000):
        if len(put) >= want:
            break
        az, el = np.radians(rng.uniform(48, 312)), np.arcsin(rng.uniform(-.68, .95))
        q = b.hit(P.CORE, np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]))[0]
        if any(np.linalg.norm(q - o) < gap for o in put):
            continue
        n = b.normal(q[None])[0]
        q = q * s_ + t_
        side = P.unit(np.cross([0, 0, 1], n))
        up, tilt = np.cross(n, side), rng.uniform(-.35, .35)
        side, up = side * np.cos(tilt) + up * np.sin(tilt), up * np.cos(tilt) - side * np.sin(tilt)
        s = size * rng.uniform(.75, 1.2)
        near = np.linalg.norm(p - q, axis=1) < min(.05, s * 2.2)
        f = shape((p[near] - q) @ side / s, (p[near] - q) @ up / s)
        inside = keep[near][f < .05]
        if len(inside) and inside.min() < .75:
            continue
        put.append(q)
        out[near] = np.maximum(out[near], 1 - step(-.10, .10, f))
    return out, keep


def paint_pattern(name):
    c = Skin(1024)
    p = c.p
    col, a = np.ones(p.shape), np.zeros(len(p))
    if name in ("spots", "freckles", "bands"):
        a = .92 * L.OLD(c, name)
    elif name in ("hearts", "stars", "strawberry"):
        a = .92 * decals(c, name)[0]
    elif name == "galaxy":
        dots, keep = decals(c, name)
        w = .5 + .5 * np.clip(wash(p, 16, 5) * .9, -1, 1)
        cloud = step(.38, .80, w) * keep * .80
        pink = step(.55, .95, .5 + .5 * np.clip(wash(p, 20, 8) * .9, -1, 1))
        col = mix(np.broadcast_to(rgb("#5b43a6"), p.shape), rgb("#b45fc0"), .55 * pink)
        a = np.maximum(cloud, dots)
        col = mix(col, np.ones(3), dots)
    soft, line = blush(c)                                              # every frog blushes, so every pattern texture does
    off = 1 - belly_alpha(p)
    soft, line = .80 * soft * off, .75 * line * off
    top = np.clip(soft + a * (1 - soft), 0, 1)
    warm = np.array([1.0, .52, .40])
    col = (warm * soft[:, None] + col * (a * (1 - soft))[:, None]) / np.maximum(top, 1e-4)[:, None]
    both = np.clip(line + top * (1 - line), 0, 1)
    col = (np.array([.90, .40, .30]) * line[:, None] + col * (top * (1 - line))[:, None]) / np.maximum(both, 1e-4)[:, None]
    solid = both > .02
    base = np.array([1., 1., 1.]) if name != "galaxy" else rgb("#5b43a6")
    img = c.image(np.where(solid[:, None], col, 0))
    img = B.bleed(img, c.image(solid).astype(bool), 24)                 # colour under the clear parts, against halos
    empty = img.sum(-1) == 0
    img[empty] = base
    save(img, f"pattern_{name}", c.image(np.where(solid, both, 0)))


def paint_glitter(kind):
    """Sparkles for the glitter shell: white ones that a tint turns gold or pearl, or a rainbow."""
    import colorsys
    c = Skin(1024)
    rng = np.random.default_rng(31)
    n = 3400
    z = rng.uniform(-1, 1, n)
    a = rng.uniform(0, 2 * np.pi, n)
    d = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], -1)
    s, t = S.fit()
    q = P.body().hit(np.broadcast_to(P.CORE, d.shape), d) * s + t
    size = rng.choice([.0010, .0014, .0021], n, p=[.55, .33, .12])
    dist, k = cKDTree(q).query(c.p, k=3)
    al = (1 - step(.75, 1.25, dist / size[k])).max(1)
    al *= step(.022, .032, np.linalg.norm(c.p - c.mouth, axis=1))
    col = np.ones(c.p.shape)
    if kind == "rainbow":
        lut = np.array([colorsys.hsv_to_rgb(i / 256, .50, 1) for i in range(257)])
        col = lut[(((c.p[:, 1] * 3.2 + c.p[:, 2] * 1.5 + .6) % 1) * 256).astype(int)]
    save(c.image(col, 1.0), "glitter" if kind == "white" else "glitter_rainbow", c.image(al))


# --- eyes and lids -------------------------------------------------------------------------------------------

def _eye_cell(job):
    color, pupil = job
    P.CFG["textures"]["eye_sheet_px"] = [2048, 1024]                       # 256 px frames; only the open one is kept
    got = {}
    B.save = lambda image, name, folder=None: got.update(x=image)
    L.eye((".", "x", color, pupil))
    return got["x"][-256:, :256]


def paint_eyes(pool):
    """Two sheets of 4 x 4 open eyes: a column per eye color, a row per pupil."""
    jobs = [(e, u) for e in EYES for u in PUPIL]
    cells = dict(zip(jobs, pool.map(_eye_cell, jobs)))
    for k, name in ((0, "eyes_a"), (4, "eyes_b")):
        sheet = np.zeros((1024, 1024, 3))
        for i, e in enumerate(EYES[k:k + 4]):
            for j, u in enumerate(PUPIL):
                sheet[1024 - 256 * (j + 1):1024 - 256 * j, 256 * i:256 * (i + 1)] = cells[(e, u)]
        save(sheet, name)


LID = ["open"] * 20 + ["half", "closed", "half", "open", "closed", "happy", "sleepy", "shy", "grumpy", "sad", "squint", "peek"]


def _lid_frame(kind, n):
    g = (np.arange(n) + .5) / n
    x, y = np.meshgrid((g - .5) / P.EYE_UV_R, (g - .5) / P.EYE_UV_R)
    r, aa = np.hypot(x, y), 2.0 / n / P.EYE_UV_R
    tone = tones()[0]
    col = mix(np.broadcast_to(tone["main"], (n, n, 3)), np.ones(3), .55 * (1 - step(0, .85, np.hypot(x, y - .15))))
    line = rgb(SHARED["line"]) * .75
    if kind == "open":
        return col, np.zeros((n, n))
    if kind in ("closed", "happy"):
        col = mix(col, line, .55 * step(.955, .985, r) * (1 - step(1.03, 1.05, r)))
        bow = -.20 + .30 * (x / .70) ** 2 if kind == "closed" else .16 - .42 * (x / .70) ** 2
        arc = np.abs(y - bow) / (.055 if kind == "closed" else .062)
        k = (1 - step(1 - aa * 8, 1 + aa * 8, arc)) * (1 - step(.66, .74, np.abs(x)))
        return mix(col, line, .95 * k), np.ones((n, n))
    flat = {"half": .06, "sleepy": .16, "shy": .30, "grumpy": .34, "sad": .34, "squint": .20, "peek": -.22}[kind]
    edge = flat + {"grumpy": .30, "sad": -.30}.get(kind, 0) * x - .10 * x ** 2 + (.06 if kind != "grumpy" else 0)
    a = step(edge - aa, edge + aa, y)
    d = np.abs(y - edge)
    if kind in ("squint", "shy"):
        low = (-.42 if kind == "squint" else -.62) + .10 * x ** 2
        a = np.maximum(a, step(low + aa, low - aa, y))
        d = np.minimum(d, np.abs(y - low))
    col = mix(col, line, .95 * (1 - step(.040, .055, d)))
    col = mix(col, line, .55 * step(.955, .985, r) * (1 - step(1.03, 1.05, r)))
    return col, np.maximum(a, (d < .050) * 1.0)


def paint_lids():
    cell, hi = 128, 4
    img, al = np.ones((512, 1024, 3)), np.zeros((512, 1024))
    for i, kind in enumerate(LID):
        c, a = _lid_frame(kind, cell * hi)
        row, col = divmod(i, 8)
        y = 512 - (row + 1) * cell
        img[y:y + cell, col * cell:(col + 1) * cell] = c.reshape(cell, hi, cell, hi, 3).mean((1, 3))
        al[y:y + cell, col * cell:(col + 1) * cell] = a.reshape(cell, hi, cell, hi).mean((1, 3))
    save(img, "eyelids", al)


# --- feet and tails ----------------------------------------------------------------------------------------------

def paint_feet():
    from scipy.interpolate import LinearNDInterpolator
    n = 256
    img = np.zeros((2 * n, 2 * n, 3))
    coral, line = rgb(SHARED["foot"]), rgb(SHARED["line"])
    for style, (cx, cy) in S.FOOT_CELLS.items():
        m = S._style_foot(style, "high", 0)
        q, nz = P.foot_local(m.v), m.normals()[:, 2]
        g = (np.arange(n) + .5) / n
        u, v = np.meshgrid(g, g)
        y, x = (u - .5) * 2 * S.FOOT_REACH, (v - .5) * 2 * S.FOOT_REACH + S.FOOT_MID
        top = nz > -.05
        z = np.nan_to_num(LinearNDInterpolator(q[top][:, :2], q[top][:, 2])(np.stack([x, y], -1)), nan=.0)
        z = gaussian_filter(z, 1.2)
        px = 2 * S.FOOT_REACH / n
        c = mix(np.broadcast_to(coral * .84, (n, n, 3)), np.minimum(coral * 1.18, 1), step(.000, .018 if style == "round" else .010, z))
        solid = (z > .0025).astype(float)
        soft = gaussian_filter(z * solid, .0045 / px) / np.maximum(gaussian_filter(solid, .0045 / px), .05)
        dent = np.clip((soft - z) / .0030, 0, 1) * solid * .55
        if style == "round":
            d = np.sort(P.toe_distance(np.stack([x, y, z], -1)), -1)
            dent = np.maximum(dent * 0, np.exp(-((d[..., 1] - d[..., 0]) / .0022) ** 2) * step(.030, .044, x) * step(.008, .014, z))
        c = mix(c, line, .40 * dent)
        pts = np.stack([x, y, z], -1).reshape(-1, 3)
        img[cy * n:(cy + 1) * n, cx * n:(cx + 1) * n] = c * (1 + .02 * wash(pts, 60, SEED + 6)).reshape(n, n)[..., None]
    img[n:, n:] = line * .8
    save(img, "feet")


def paint_tails():
    h, w = 512, 1024
    n = 256
    img = np.zeros((h, w, 3))
    acc = B.paint_accents(768)
    s = {k: rgb(x) for k, x in SHARED.items()}
    for i, name in enumerate(S.FACES["sg_tail"][:3]):
        u0, v0, _, _ = P.accent_cell("spriglet_tail", i)
        x0, y0 = int(round(u0 * 768)), int(round(v0 * 768))
        put(img, name, acc[y0:y0 + n, x0:x0 + n])
    hi = 2
    g = (np.arange(n * hi) + .5) / (n * hi)
    u, v = np.meshgrid(g, g)
    x, t = (u - .5) / .40, (v - .17) / .77
    y = t * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(x, y)
    noise = (1 + .025 * wash(np.stack([u, v], -1) * .34, 60, SEED + 7))[..., None]
    full = (n * hi, n * hi, 3)
    stem = mix(np.broadcast_to(rgb("#8a9c45"), full), s["leaf_vein"], .15)

    def done(name, c, inkc, foot=stem):
        c = np.where((v < .14)[..., None], foot, c) * noise
        c[(u < .12) & (v > .88)] = inkc
        put(img, name, c.reshape(n, hi, n, hi, 3).mean((1, 3)))
    petal = rgb("#ffb3c8")
    c = mix(np.broadcast_to(petal * .86, full), np.minimum(petal * 1.06, 1), step(.12, .75, r))
    groove = np.abs(np.sin(3 * a)) ** 10 * 0 + np.exp(-((np.abs(np.cos(3 * a))) / .16) ** 2)
    c = mix(c, petal * [.78, .62, .68], .75 * groove * (1 - step(.60, .80, r)))
    c = mix(c, rgb("#f7c440"), 1.0 * ((u > .89) & (v > .89)))
    done("flower", c, rgb("#8a4458"))
    fr = np.hypot(x, t)
    fa = np.arctan2(x, t)
    c = mix(np.broadcast_to(rgb("#ff8fae"), full), rgb("#ffe9d2"), step(.02, .95, fr))
    rib = np.exp(-(np.abs(np.cos(fa * 4.04)) / .20) ** 2)
    c = mix(c, rgb("#e07a94"), .70 * rib * step(.05, .2, fr))
    c = mix(c, np.ones(3), .25 * np.abs(np.cos(fa * 4.04)) ** 4 * step(.3, .9, fr))
    done("shell", c, rgb("#9a4a62"), c)
    w5 = 2 * np.abs((a / (2 * np.pi / 5) + .5) % 1 - .5)
    c = mix(np.broadcast_to(rgb("#ffd04e"), full), rgb("#ffe894"), .8 * (1 - step(0, .45, w5)) * step(.1, .4, r))
    c = mix(c, rgb("#e39a2c"), .60 * step(.55, 1.0, w5))
    done("star", c, rgb("#8a5a1c"))
    d = np.hypot(u - .5, v - .5) / .47
    b = np.arctan2(v - .5, u - .5)
    c = mix(np.broadcast_to(rgb("#a9cc62"), full), rgb("#7fae4a"), np.clip(d, 0, 1) ** 2)
    vein = np.maximum(0, np.cos(b * 11)) ** 24 * np.minimum(1, d * 2) * (d < .90)
    c = mix(c, rgb("#d3e795"), np.clip(.7 * vein + .5 * step(.88, .91, d) * (1 - step(.93, .95, d)), 0, 1))
    c = mix(c, rgb("#4f7a35"), step(.945, .965, d)) * noise
    put(img, "lily", c.reshape(n, hi, n, hi, 3).mean((1, 3)))
    lt = (v - .08) / .84
    c = mix(np.broadcast_to(rgb("#f27fae"), full), rgb("#fbbfd6"), step(.05, .85, lt))
    c = mix(c, rgb("#e87aa6"), .5 * np.exp(-(x / .06) ** 2) * (1 - step(.5, .9, lt)))
    c = mix(c, rgb("#a84a70"), .85 * step(.60, .95, np.abs(x)) * step(.1, .3, lt))
    c = mix(c, rgb("#ffd35c"), 1.0 * ((u > .88) & (v > .88))) * noise
    put(img, "lotus", c.reshape(n, hi, n, hi, 3).mean((1, 3)))
    save(img, "tails")


def young_map(n):
    """The young tail's texture: which texels are collar (lower fifth: height and angle) and which fan (flat, in units of S.FAN)."""
    g = (np.arange(n) + .5) / n
    u, v = np.meshgrid(g, g)
    low = v < .23
    k, phi = np.clip((v[low] - .02) / .18, 0, 1), 2 * np.pi * (u[low] - .02) / .96 - np.pi / 2
    flat = np.stack([(v - .26) / .72 * 1.27 - .02, (u - .02) / .96 * 1.7 - .85], -1)
    return low, k, phi, flat


def collar_surface(k, phi):
    """S.collar_point for many texels: exact on a grid, smooth in between."""
    ks, ps = np.linspace(0, 1, 25), np.linspace(-np.pi / 2, 1.5 * np.pi, 97)
    a, b = np.meshgrid(ks, ps, indexing="ij")
    grid = S.collar_point(a.ravel(), b.ravel()).reshape(25, 97, 3)
    at = [k * 24, np.clip((phi + np.pi / 2) / (2 * np.pi), 0, 1) * 96]
    return np.stack([map_coordinates(grid[..., i], at, order=1) for i in range(3)], -1)


def paint_young():
    """Same paint as the skin, so the body tint gives the same color. Only the outer part of the lobes gets lighter."""
    n = 512
    low, k, phi, flat = young_map(n)
    p = collar_surface(k, phi)
    skin = finish(_At(p), skin_tone(p))
    flesh = skin[k < .3].mean(0)
    img = np.broadcast_to(flesh, (n, n, 3)).copy()
    img[low] = mix(skin, flesh, step(.25, .85, k))
    far = np.hypot(flat[..., 0], flat[..., 1])
    c = mix(img, np.ones(3), step(.30, 1.10, far))
    ray = .5 - .5 * np.cos(np.arctan2(flat[..., 1], flat[..., 0] + .25) * 46)
    c = c * (1 - .09 * ray ** 2 * step(.25, .7, far))[..., None]
    img[~low] = c[~low]
    al = np.ones((n, n))
    al[low] = step(.03, .38, k)                                        # the collar melts into whatever skin is under it
    save(img, "young_tail", al)


class _At:
    """Bare points in the form finish() expects."""

    def __init__(self, p):
        self.p, self.eye, self.mouth = p, P.eye_frame()[0], P.body().hit(np.array([0, 0, .262]), np.array([1., 0, 0]))[0]

    near = B.BodyCanvas.near


def scatter(rng, cand, gap):
    """Even spread: keep a candidate only if no earlier one is closer than gap."""
    keep = np.ones(len(cand), bool)
    tree = cKDTree(cand)
    for i in range(len(cand)):
        if keep[i]:
            for j in tree.query_ball_point(cand[i], gap):
                if j > i:
                    keep[j] = False
    return cand[keep]


def paint_sparkle(kind):
    """Four twinkle frames (2 x 2) of the tail's sparkle face: a pale veil toward the tips, even fine dots, stars in the outer lobes.
    All distances are real distances on the tail, so dots stay round and even everywhere."""
    import colorsys
    n, hi = 512, 2
    m = n * hi
    low, k, phi, flat = young_map(m)
    rng = np.random.default_rng(5)
    at = np.zeros((m, m, 3))
    at[~low, :2] = flat[~low] * S.FAN
    at[low] = collar_surface(k, phi) + [0, 0, 9]                       # far from the fan, so the two never mix
    fan = np.column_stack([rng.uniform([-.02, -.85], [1.25, .85], (9000, 2)) * S.FAN, np.zeros(9000)])
    x, y = np.abs(fan[:, 0] / S.FAN), np.abs(fan[:, 1] / S.FAN)
    fan = fan[(x > .38) | (y < .72 * np.interp(x, S.LOBE[:7, 0], S.LOBE[:7, 1]))]     # the round sides of the stem would stretch them
    ck, cp = rng.uniform(.5, .97, 3000), rng.uniform(-np.pi / 2, 1.5 * np.pi, 3000)
    dots = np.concatenate([scatter(rng, fan, .0085), scatter(rng, collar_surface(ck, cp) + [0, 0, 9], .0095)])
    size = rng.choice([.0009, .0014, .0021], len(dots), p=[.50, .36, .14])
    phase = rng.uniform(0, 1, len(dots))
    dist, near = (x.reshape(m, m, 2) for x in cKDTree(dots).query(at.reshape(-1, 3), k=2, workers=-1))
    fade = np.ones((m, m))
    fade[low] = step(.50, .80, k)
    far = np.hypot(flat[..., 0], flat[..., 1])
    veil = np.where(low, 0, .17 * step(.55, 1.30, far))
    stars = [(1.03, .58, .100, 0), (.80, .42, .056, 2), (1.10, .40, .044, 1), (.60, .30, .040, 3), (.88, .68, .046, 2),
             (1.05, -.52, .092, 1), (.84, -.60, .062, 3), (.92, -.28, .050, 0), (.58, -.32, .040, 2), (1.13, -.66, .038, 3), (.55, .04, .036, 1)]
    sheet, al = np.ones((2 * n, 2 * n, 3)), np.zeros((2 * n, 2 * n))
    if kind == "rainbow":
        lut = np.array([colorsys.hsv_to_rgb(i / 256, .42, 1) for i in range(257)])
        hue = lut[(((flat[..., 1] * .6 + flat[..., 0] * .5 + .6) % 1) * 256).astype(int)]
    for frame in range(4):
        glow = .62 + .38 * np.cos(2 * np.pi * (phase - frame / 4))
        a = ((1 - step(.7, 1.3, dist / size[near])) * glow[near]).max(-1) * fade
        for x0, y0, r, f in stars:
            r = r * (.62 + .38 * np.cos(2 * np.pi * (f - frame) / 4))
            x, y = np.abs(flat[..., 0] - x0) / r, np.abs(flat[..., 1] - y0) / r
            a = np.maximum(a, np.where(low, 0, 1 - step(.80, 1.10, (x ** .55 + y ** .55) ** (1 / .55))))
        a = np.maximum(a, veil).reshape(n, hi, n, hi).mean((1, 3))
        row, col = divmod(frame, 2)
        y0 = n * (1 - row)
        al[y0:y0 + n, col * n:(col + 1) * n] = a
        if kind == "rainbow":
            sheet[y0:y0 + n, col * n:(col + 1) * n] = mix(hue.reshape(n, hi, n, hi, 3).mean((1, 3)), np.ones(3), .5 * step(.75, 1, a))
    save(sheet, "young_sparkle" if kind == "white" else "young_sparkle_rainbow", al)


def paint_jelly():
    """Bubble seen from the front and from behind, as in the approved picture. A texture cannot follow the camera,
    so the rim is painted where the outline lies for someone in front of or behind him."""
    n = 512
    u, v = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n)
    a, z = 2 * np.pi * u, -np.cos(np.pi * (v - .01) / .98)
    r = np.sqrt(np.maximum(1 - z * z, 0))
    x, y = r * np.cos(a), r * np.sin(a)
    d = np.hypot(y, z)                                                   # distance from the middle of the picture
    col = mix(np.broadcast_to(rgb("#eafaff"), (n, n, 3)), rgb("#c3e6f5"), step(.45, .75, d))
    col = mix(col, rgb("#c9cdfb"), step(.74, .88, d))
    col = mix(col, rgb("#f4b0e0"), step(.86, .955, d))
    col = mix(col, rgb("#a9c4f0"), step(.965, 1.0, d))
    al = .10 + .16 * step(.50, .85, d) + .34 * step(.80, 1.0, d)
    turn, shine = np.arctan2(z, y), np.zeros((n, n))
    for a0, a1, rad, w in ((2.05, 2.75, .78, .050), (-.95, -.55, .84, .022)):
        k = np.clip((turn - a0) / (a1 - a0), 0, 1)
        shine = np.maximum(shine, 1 - step(.7, 1.1, np.abs(d - rad) / np.maximum(w * np.sin(np.pi * k) ** .6, 1e-4)))
    shine = np.maximum(shine, 1 - step(.8, 1.1, np.hypot(y + .79, z - .12) / .030))
    for sy, sz, q in ((-.44, .52, .05), (.50, .55, .07), (-.62, -.60, .06), (.66, -.40, .05)):
        shine = np.maximum(shine, 1 - step(.8, 1.1, ((np.abs(y - sy) / q) ** .55 + (np.abs(z - sz) / q) ** .55) ** (1 / .55)))
    save(mix(col, np.ones(3), shine), "jelly", np.maximum(al, .95 * shine))


def paint_speech():
    """Speech bubble laid flat: warm white, a little shade at the rim and in the tail. The corner holds the contour color."""
    n = 256
    v, u = np.meshgrid(((np.arange(n) + .5) / n - .5) / .94, ((np.arange(n) + .5) / n - .5) / .94, indexing="ij")
    x, y = (v * .768 - S.TALK["mid"]) / S.TALK["tall"], u * .828 / S.TALK["wide"]
    d = (np.abs(x) ** 3 + np.abs(y) ** 3) ** (1 / 3)
    col = mix(np.ones((n, n, 3)) * rgb("#fffaf0"), rgb("#ffe3c4"), .85 * P.smooth(.72, 1.02, d) * (1 - .45 * P.smooth(-.4, .8, x)))
    col[:14, :14] = rgb("#5a3a20")
    save(col, "speech")


def paint_wear():
    from alpha_wear import A
    A.paint().save(OUT / "wear.png")


def put(img, name, cell):
    c, r = S.TAIL_CELLS[name]
    img[r * 256:(r + 1) * 256, c * 256:(c + 1) * 256] = cell


def tint_file():
    _, t = tones()
    r = lambda c: [round(float(x), 4) for x in c]  # noqa: E731
    pal = P.CFG["palettes"]
    out = {"body": {c: r(t[c]) for c in BODY}, "outline": {c: r(rgb(pal[c]["ink"])) for c in BODY},
           "pattern": {c: r(rgb(pal[c]["mark"])) for c in BODY}, "belly": {b: r(rgb(L.A["belly"][b][1])) for b in BELLY},
           "glitter": {k: r(rgb(v)) if v.startswith("#") else [1, 1, 1] for k, v in L.A["glitter"].items()}}
    (WORK / "tints.json").write_text(json.dumps(out, indent=1), "utf-8")


def work(job):
    name, *a = job
    globals()[name](*a)
    return " ".join(job)


def main():
    only = sys.argv[1:]
    tint_file()
    jobs = [("paint_skin",), ("paint_belly",), ("paint_glitter", "white"), ("paint_glitter", "rainbow"), ("paint_lids",), ("paint_feet",), ("paint_tails",)]
    jobs += [("paint_pattern", n) for n in PATTERN]
    jobs += [("paint_young",), ("paint_sparkle", "white"), ("paint_sparkle", "rainbow"), ("paint_jelly",), ("paint_speech",), ("paint_wear",)]
    jobs = [j for j in jobs if not only or any(o in " ".join(j) for o in only)]
    with ProcessPoolExecutor(10) as pool:
        if not only or "eyes" in only:
            paint_eyes(pool)
        for r in pool.map(work, jobs):
            print("painted", r)


if __name__ == "__main__":
    main()
