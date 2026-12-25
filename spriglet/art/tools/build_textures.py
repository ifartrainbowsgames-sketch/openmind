"""Paint every Spriglet texture. Needs numpy and Pillow; no Blender.

Body textures are painted in 3D: each texel is looked up on the High mesh and colored by its
position on the creature, so markings cross UV seams cleanly and never drift from the shape.
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")  # parallelism comes from the worker processes

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402
from sg_geometry import raster_uv  # noqa: E402

OUT = P.ART / "textures"
SHARED = P.CFG["shared_palette"]
SEED = P.CFG["textures"]["seed"]


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]


def wash(p, scale, seed, waves=28):
    """Smooth painterly variation in -1..1: a fixed sum of plane waves, continuous in 3D."""
    rng = np.random.default_rng(seed)
    k = rng.normal(size=(waves, p.shape[-1])) * scale
    return np.sin(p @ k.T + rng.uniform(0, 2 * np.pi, waves)).sum(-1) / np.sqrt(waves)


def save(image, name, folder=OUT):
    folder.mkdir(parents=True, exist_ok=True)
    data = np.clip(image[::-1] * 255 + 0.5, 0, 255).astype(np.uint8)  # row 0 is the top, V points up
    Image.fromarray(data).save(folder / f"{name}.png", optimize=True)


def bleed(image, filled, passes):
    """Grow painted texels outward so mipmaps never pull in background."""
    image, filled = image.copy(), filled.copy()
    for _ in range(passes):
        total, count = np.zeros_like(image), np.zeros(filled.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            f = np.roll(filled, (dy, dx), (0, 1))
            total += np.roll(image, (dy, dx), (0, 1)) * f[..., None]
            count += f
        new = ~filled & (count > 0)
        image[new] = total[new] / count[new][:, None]
        filled |= new
    return image


# --- body ---------------------------------------------------------------------------------

class BodyCanvas:
    def __init__(self, size):
        m = P.surface(P.ROOT, "high")
        tri, tuv, _, tf = m.triangles()
        ids, bary, _ = raster_uv(tuv, size)
        self.filled = ids >= 0
        t = ids[self.filled]
        self.p = (m.v[tri[t]] * bary[self.filled][..., None]).sum(1)
        names = np.array(m.part)[tf][t]
        self.zone = {k: np.char.startswith(names, k) for k in ("shell", "arm", "foot")}
        self.uv = (tuv[t] * bary[self.filled][..., None]).sum(1)
        self.size = size
        b = P.body()
        self.eye = P.eye_frame()[0]
        self.mouth = b.hit(np.array([0.0, 0, 0.262]), np.array([1.0, 0, 0]))[0]
        s = np.linspace(0, 1, 25)
        self.arm = P.arm_curve()(s)
        self.light()

    def light(self):
        """Bake what the drawing shows with ink and wash: soft occlusion, and a contour where forms meet."""
        b, p, n = P.body(), self.p, np.zeros_like(self.p)
        for i in range(0, len(p), 60000):
            n[i:i + 60000] = b.normal(p[i:i + 60000])
        s = np.linspace(0, 1, 25)
        radius = (0.0250 + 0.0130 * s) * np.maximum(1 - np.abs(2 * s - 1) ** 3, 0) ** (1 / 3)   # as limb() builds it

        def arm(q):
            m = q * [1, 0, 1] + np.abs(q) * [0, 1, 0]
            d = np.linalg.norm(m[:, None] - self.arm[None], axis=-1)
            k = d.argmin(1)
            return d[np.arange(len(m)), k] - radius[k], s[k]

        def foot(q):
            return P.foot_sdf(P.foot_local(q))
        shell, limb, sole = (self.zone[k] for k in ("shell", "arm", "foot"))
        self.ao, self.ink, self.crease = np.zeros(len(p)), np.zeros(len(p)), np.zeros(len(p))
        idx = np.flatnonzero(shell)
        for i in np.array_split(idx, max(1, len(idx) // 40000)):
            q, m = p[i], n[i]
            total = np.zeros(len(i))
            for h, w in ((0.008, 0.40), (0.018, 0.35), (0.036, 0.25)):
                probe = q + m * h
                d, at = arm(probe)
                near = np.minimum(np.where(at < 0.85, d, 1.0), foot(probe))
                near = np.minimum(near, probe[:, 2] * 1.6)
                total += w * np.clip(1 - near / h, 0, 1)
            self.ao[i] = total
            d, at = arm(q)
            fade = 1 - step(0.45, 0.72, at)
            under = step(0.004, -0.010, q[:, 2] - np.interp(at, s, self.arm[:, 2]))       # the drawing inks the underside only
            self.ink[i] = np.maximum(np.exp(-(d / 0.0018) ** 2) * fade * np.maximum(under, 1 - step(0.12, 0.40, at)),
                                     np.exp(-(foot(q) / 0.0018) ** 2))
            gap = P.thigh(q) - P._torso(q)
            front = step(0.03, 0.06, q[:, 0]) * (1 - step(0.055, 0.105, q[:, 2]))
            self.crease[i] = np.exp(-(gap / 0.0026) ** 2) * front
        self.thigh = np.zeros(len(p))
        self.thigh[idx] = step(0.004, -0.004, P.thigh(p[idx]) - P._torso(p[idx]))
        self.ao[limb | sole] = 0.5 * step(0.012, 0.0, p[limb | sole][:, 2])

    def near(self, points):
        """Distance from every texel to a mirrored polyline of points."""
        q = self.p * [1, 0, 1] + np.abs(self.p) * [0, 1, 0]
        return np.min([np.linalg.norm(q - c, axis=1) for c in np.atleast_2d(points)], axis=0)


def belly_mask(p):
    """Cream front: soft under the chin and at the flanks, cut cleanly by the thighs."""
    y, z = np.abs(p[:, 1]) / 0.130, np.abs(p[:, 2] - 0.100) / np.where(p[:, 2] > 0.100, 0.152, 0.150)
    e = (y ** 2.4 + z ** 2.4) ** (1 / 2.4) + 0.012 * wash(p, 28, SEED + 5)
    thigh = step(0.0015, -0.0015, P.thigh(p) - P._torso(p)) * (1 - step(0.100, 0.150, p[:, 2]))
    return (1 - step(0.80, 1.10, e)) * step(0.02, 0.05, p[:, 0]) * (1 - thigh)


def pattern_mask(c, name):
    """0..1 marking coverage. Every marking respects the belly, eyes and mouth."""
    p, b = c.p, P.body()
    keep = (1 - belly_mask(p)) * c.zone["shell"]
    keep = keep * step(1.18 * P.EYE_R, 1.45 * P.EYE_R, c.near(c.eye)) * step(0.030, 0.045, np.linalg.norm(p - c.mouth, axis=1))
    out = np.zeros(len(p))
    if name == "clear":
        return out

    def on(azimuth, elevation):
        a, e = np.radians(azimuth), np.radians(elevation)
        return b.hit(P.CORE, np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]))[0]
    if name == "spots":  # few, large, soft-edged, slightly blotchy
        spots = [(112, -4, .029), (118, 34, .027), (150, 14, .024), (-112, -2, .030), (-122, 36, .027), (-152, 16, .025), (76, 4, .012),
                 (-78, 2, .012), (94, 14, .010), (-95, 15, .011), (132, 12, .009), (-134, 10, .009), (128, -32, .017), (-128, -30, .018),
                 (98, -34, .014), (-100, -34, .013), (156, -26, .015), (-158, -28, .014), (166, 36, .010), (-168, 2, .011)]
        wob = 0.10 * wash(p, 55, SEED + 1)
        for az, el, r in spots:
            r = r * 1.14
            out = np.maximum(out, 1 - step(0.80, 1.12, np.linalg.norm(p - on(az, el), axis=1) / r + wob))
    elif name == "freckles":  # many, small, still at least 4 px across at 512
        rng = np.random.default_rng(SEED + 2)
        placed = []
        while len(placed) < 150:
            az, el = rng.uniform(62, 298), np.degrees(np.arcsin(rng.uniform(-0.62, 0.86)))
            q = on(az, el)
            if all(np.linalg.norm(q - o) > 0.0155 for o in placed):
                placed.append(q)
        for q in placed:
            r = rng.uniform(0.0036, 0.0058)
            out = np.maximum(out, 1 - step(0.75, 1.20, np.linalg.norm(p - q, axis=1) / r))
    else:  # bands: broad, wrapping the volume, tapering before the belly
        a = np.arctan2(p[:, 1], -p[:, 0])
        z = p[:, 2] + 0.010 * np.sin(3 * a) + 0.004 * wash(p, 18, SEED + 3)
        taper = 1 - 0.55 * step(0.9, 2.1, np.abs(a))
        for centre, half in ((0.068, 0.0165), (0.142, 0.0175), (0.216, 0.0150)):
            out = np.maximum(out, 1 - step(0.80, 1.10, np.abs(z - centre) / (half * taper)))
    return out * keep


def paint_body(c, color, pattern, smile=1.0):
    pal, p = {k: rgb(v) for k, v in P.CFG["palettes"][color].items()}, c.p
    h = p[:, 2] / P.H
    skin = mix(np.broadcast_to(pal["low"], p.shape), pal["main"], step(-0.02, 0.44, h))
    skin = mix(skin, pal["top"], 0.8 * step(0.62, 0.98, h))
    skin = mix(skin, pal["back"], 0.65 * step(0.01, -0.13, p[:, 0]) * step(0.0, 0.35, h))
    skin = skin * (1 + 0.035 * wash(p, 22, SEED) + 0.018 * wash(p, 90, SEED + 9))[:, None]
    skin = mix(skin, pal["mark"], 0.92 * pattern_mask(c, pattern))

    gold = c.zone["arm"] + np.exp(-((np.abs(p[:, 1]) - 0.115) / 0.05) ** 2 - ((p[:, 2] - 0.150) / 0.055) ** 2) * step(0.0, 0.07, p[:, 0]) * c.zone["shell"]
    skin = mix(skin, pal["mark"], 0.34 * np.clip(gold, 0, 1))                                  # the lit golden chest and arms
    shell = c.zone["shell"]
    belly = belly_mask(p) * shell
    cream = mix(np.broadcast_to(rgb(SHARED["belly"]), p.shape), rgb(SHARED["belly_light"]), step(0.10, 0.75, h))
    skin = mix(skin, cream * (1 + 0.012 * wash(p, 40, SEED + 4))[:, None], belly)
    warm = c.thigh * step(0.150, 0.040, p[:, 2]) * step(0.0, 0.10, p[:, 0])                    # peach wash on the thighs
    skin = mix(skin, mix(np.broadcast_to(pal["low"], p.shape), rgb(SHARED["blush"]), 0.18), 0.38 * warm * shell)
    face = np.exp(-(np.abs(p[:, 1]) / 0.075) ** 2) * step(0.225, 0.262, p[:, 2]) * step(0.05, 0.12, p[:, 0])
    skin = mix(skin, pal["mark"], 0.30 * face * shell)                                         # lighter brow
    ring = np.exp(-(np.maximum(c.near(c.eye) - 1.00 * P.EYE_R, 0) / 0.0045) ** 2)
    skin = mix(skin, skin * np.array([0.80, 0.70, 0.55]), 0.28 * ring * shell)                 # contact under the eye rim
    cheek = c.eye + np.array([-0.004, 0.012, -1.36 * P.EYE_R])
    skin = mix(skin, rgb(SHARED["blush"]), 0.88 * np.exp(-(c.near(cheek) / 0.030) ** 2) * shell)
    q = p * [1, 0, 1] + np.abs(p) * [0, 1, 0] - P.body().hit(cheek[None] - P.EYE_AXIS * 0.05, P.EYE_AXIS[None])[0]
    u, v = q @ P.eye_frame()[2], q @ P.eye_frame()[3]
    for o in (-0.011, 0.0, 0.011):                                                             # manga blush strokes
        stroke = (1 - step(0.0011, 0.0022, np.abs(u - o - 0.45 * v))) * (1 - step(0.0055, 0.0080, np.abs(v)))
        skin = mix(skin, rgb(SHARED["blush"]) * np.array([0.88, 0.62, 0.62]), 0.75 * stroke * shell * (np.abs(q @ P.EYE_AXIS) < 0.03))
    skin = mix(skin, skin * np.array([0.74, 0.58, 0.44]), 0.45 * np.clip(c.ao, 0, 1))
    skin = mix(skin, rgb(SHARED["line"]), 0.45 * c.crease * shell)
    skin = mix(skin, rgb(SHARED["line"]), 0.70 * c.ink * shell)

    # mouth: one small, slightly curved line
    y, z = p[:, 1], p[:, 2] - c.mouth[2]
    d = np.abs(z - smile * (0.0095 * (y / 0.023) ** 2 - 0.004)) / 0.0026
    line = (1 - step(0.7, 1.5, d)) * (1 - step(0.92, 1.04, np.abs(y) / 0.023)) * (p[:, 0] > 0.05) * shell
    skin = mix(skin, rgb(SHARED["line"]), 0.90 * line)

    # forelegs: paler hands with two finger creases
    hand = np.linalg.norm(p * [1, 0, 1] + np.abs(p) * [0, 1, 0] - c.arm[0], axis=1)
    paw = c.zone["arm"]
    skin = mix(skin, mix(np.broadcast_to(pal["low"], p.shape), rgb(SHARED["belly"]), 0.35), 0.60 * paw * (1 - step(0.012, 0.040, hand)))
    along = P.unit(c.arm[2] - c.arm[0])
    across = np.cross(along, P.body().normal(c.arm[0])[0])
    q = p * [1, 0, 1] + np.abs(p) * [0, 1, 0] - c.arm[0]
    for o in (-0.0062, 0.0062):
        crease = (1 - step(0.5, 1.5, np.abs(q @ across - o) / 0.0013)) * (1 - step(0.007, 0.011, np.linalg.norm(q, axis=1)))
        skin = mix(skin, rgb(SHARED["line"]), 0.35 * crease * paw)

    # feet: coral, lighter on top, creased between the toes
    foot = c.zone["foot"]
    d = np.sort(P.toe_distance(P.foot_local(p)), -1)
    coral = rgb(SHARED["foot"])
    toes = mix(np.broadcast_to(coral * 0.80, p.shape), np.minimum(coral * 1.16, 1), step(0.002, 0.026, p[:, 2]))
    groove = np.exp(-((d[:, 1] - d[:, 0]) / 0.0022) ** 2) * step(0.004, -0.001, d[:, 0]) * step(0.028, 0.042, P.foot_local(p)[:, 0])
    toes = mix(toes, rgb(SHARED["line"]), 0.42 * groove)
    skin = np.where(foot[:, None], toes * (1 + 0.02 * wash(p, 60, SEED + 6))[:, None], skin)

    img = np.zeros((c.size, c.size, 3))
    img[...] = pal["main"]
    img[c.filled] = np.clip(skin, 0, 1)
    pad = P.CFG["budgets"]["uv_padding_px_at_1024"] * c.size // 1024
    img = bleed(img, c.filled, pad)
    iu, iv = (int(k * c.size) for k in P.INK_UV)
    r = c.size // 48
    img[max(iv - r, 0):iv + r, iu - r:iu + r] = pal["ink"]
    return img


# --- eyes ---------------------------------------------------------------------------------

def _blob(x, y, cx, cy, rx, ry, aa, tilt=0.0):
    c, t = np.cos(tilt), np.sin(tilt)
    u, v = (x - cx) * c + (y - cy) * t, -(x - cx) * t + (y - cy) * c
    return 1 - step(1 - aa / min(rx, ry), 1 + aa / min(rx, ry), np.hypot(u / rx, v / ry))


def _star(x, y, cx, cy, r, aa):
    """Four soft concave points, like a drawn twinkle."""
    d = (np.abs(x - cx) ** 0.62 + np.abs(y - cy) ** 0.62) ** (1 / 0.62)
    return 1 - step(r - 2 * aa, r + 2 * aa, d)


# Five looks. Each keeps the gold frog ring, so genetics (iris color) and the blink frames work the same in all.
EYE_STYLES = {
    "storybook": {"iris": 0.76, "pupil": 0.50, "glow": 0.75, "lights": [(-0.24, 0.30, 0.155, 0.175, 1.0), (0.24, -0.30, 0.060, 0.060, 0.75)]},
    "puppy": {"iris": 0.85, "pupil": 0.72, "glow": 0.95, "lights": [(-0.25, 0.34, 0.215, 0.250, 1.0), (0.30, -0.30, 0.105, 0.105, 0.90)]},
    "anime": {"iris": 0.86, "pupil": 0.42, "glow": 1.0, "lash": 0.13, "lights": [(-0.25, 0.34, 0.215, 0.250, 1.0), (0.29, -0.34, 0.105, 0.090, 0.95)]},
    "serious": {"iris": 0.84, "pupil": 0.46, "glow": 0.85, "frown": (0.40, 0.17), "lights": [(-0.22, 0.02, 0.150, 0.130, 1.0), (0.27, -0.38, 0.080, 0.070, 0.85)]},
    "squint": {"iris": 0.84, "pupil": 0.46, "glow": 0.85, "frown": (0.24, 0.10), "under": -0.36, "lights": [(-0.20, 0.00, 0.120, 0.105, 1.0), (0.24, -0.22, 0.055, 0.050, 0.85)]},
    "starry": {"iris": 0.86, "pupil": 0.60, "glow": 0.90, "stars": [(-0.20, 0.26, 0.46), (0.32, -0.22, 0.24)],
               "lights": [(0.20, 0.42, 0.045, 0.045, 0.9), (-0.36, -0.22, 0.045, 0.045, 0.8), (0.02, -0.52, 0.035, 0.035, 0.7)]},
    "dreamy": {"iris": 0.82, "pupil": 0.58, "glow": 0.95, "lid": 0.23, "lights": [(-0.24, 0.12, 0.170, 0.150, 1.0), (0.26, -0.34, 0.080, 0.080, 0.85)]},
}


def paint_eye_frame(size, color, closed, style=None):
    """One frame. The outline of each eye shape is mapped to the same disc, so one sheet fits all three."""
    k = EYE_STYLES[style or P.CFG["eye_style"]]
    g = (np.arange(size) + 0.5) / size
    x, y = np.meshgrid((g - 0.5) / P.EYE_UV_R, (g - 0.5) / P.EYE_UV_R)
    r, pal = np.hypot(x, y), {n: rgb(v) for n, v in P.CFG["eye_palettes"][color].items()}
    rim, dark, ink = rgb(SHARED["eye_rim"]), rgb(SHARED["eye_rim_dark"]), rgb(SHARED["eye_ink"])
    aa = 2.2 / size / P.EYE_UV_R
    img = mix(np.broadcast_to(rim, (size, size, 3)), dark, 0.40 * step(0.90, 1.0, r))
    img = mix(img, np.minimum(rim * 1.08, 1), 0.7 * step(0.2, 0.9, y) * (1 - step(0.86, 0.95, r)))
    img = mix(img, ink, step(1.02, 1.05, r))
    if closed:
        img = mix(img, np.minimum(rim * 1.05, 1), 0.7 * (1 - step(0.0, 0.8, r)))
        arc = np.abs(y - (-0.20 + 0.30 * (x / 0.70) ** 2)) / 0.055
        line = (1 - step(1 - aa * 8, 1 + aa * 8, arc)) * (1 - step(0.66, 0.74, np.abs(x)))
        return mix(img, rgb(SHARED["line"]), 0.92 * line)
    ir = k["iris"]
    full, x = x, x + 0.10                                                     # look inward a little: both eyes meet the viewer
    down = step(0.35 * ir, -0.80 * ir, y)                                     # 0 at the top, 1 at the bottom
    deep = pal["main"] * 0.42
    iris = mix(np.broadcast_to(deep, (size, size, 3)), pal["main"], down)
    crescent = down * step(0.40 * ir, 0.92 * ir, np.hypot(x, y - 0.10))
    iris = mix(iris, np.minimum(pal["glow"] * 1.25, 1), k["glow"] * crescent)
    if "lash" in k:                                                          # fine rays, only in the lit half
        ray = 0.5 + 0.5 * np.cos(np.arctan2(y, x) * 26)
        iris = mix(iris, np.minimum(pal["glow"] * 1.5, 1), 0.35 * ray * down * step(0.42, 0.62, r))
    iris = mix(iris, pal["main"] * 0.20, 0.96 * (1 - step(k["pupil"] - 0.07, k["pupil"] + 0.05, np.hypot(x, y - 0.03))))
    ri = np.hypot(x, y)
    iris = mix(iris, pal["main"] * 0.35, 0.85 * step(ir - 0.055, ir - 0.015, ri))
    img = mix(img, ink, 0.55 * np.exp(-(np.maximum(ri - ir, 0) / 0.030) ** 2))
    img = mix(img, iris, (1 - step(ir - aa, ir + aa, ri)) * (1 - step(0.97, 0.99, r)))
    white = np.array([1.0, 0.98, 0.94])
    for cx, cy, rx, ry, a in k["lights"]:
        img = mix(img, white, a * _blob(x, y, cx, cy, rx, ry, aa, 0.35))
    for cx, cy, rad in k.get("stars", ()):
        img = mix(img, white, _star(x, y, cx, cy, rad, aa))
    x = full
    if "lash" in k:                                                          # thick upper lash with a small outer flick
        w = k["lash"] * step(0.15, 0.95, 0.80 * y + 0.60 * x)
        img = mix(img, rgb(SHARED["line"]) * 0.55, step(1.0 - w - aa, 1.0 - w + aa, r) * (w > 0.004) * (1 - step(1.02, 1.05, r)))
    if "lid" in k or "frown" in k:                                           # soft heavy lid, or a straight one that dips toward the nose
        if "frown" in k:
            edge = k["frown"][0] + k["frown"][1] * x
        else:
            edge = 1 - 2 * k["lid"] + 0.34 * (1 - x ** 2) - 0.20 - 0.26 * x
        lid = step(edge - aa, edge + aa, y)
        img = mix(img, mix(np.broadcast_to(rim, img.shape), dark, 0.35 * step(edge + 0.5, edge, y)), lid)
        img = mix(img, rgb(SHARED["line"]) * 0.7, (np.abs(y - edge) < 0.045) * (r < 0.99))
        if "under" in k:                                                     # lower lid pushed up: "who is that?"
            low = k["under"] - 0.16 * x ** 2
            img = mix(img, mix(np.broadcast_to(rim, img.shape), dark, 0.40 * step(low - 0.35, low, y)), step(low + aa, low - aa, y))
            img = mix(img, rgb(SHARED["line"]) * 0.7, (np.abs(y - low) < 0.030) * (r < 0.99))
            for lid_line, reach in ((edge + 0.20, 0.62), (low - 0.17, 0.50)):    # tight folds above and below
                img = mix(img, dark * 0.75, 0.75 * (np.abs(y - lid_line + 0.10 * x ** 2) < 0.018) * (np.abs(x) < reach))
        img = mix(img, ink, step(1.02, 1.05, r))
    return img


def paint_eyes(color, style=None):
    w, h = P.CFG["textures"]["eye_sheet_px"]
    b = P.CFG["blink_sheet"]
    cell = w // b["columns"]
    hi = 4
    frames = []
    for closed in (False, True):
        f = paint_eye_frame(cell * hi, color, closed, style)
        frames.append(f.reshape(cell, hi, cell, hi, 3).mean((1, 3)))
    sheet = np.zeros((h, w, 3))
    for i in range(b["columns"] * b["rows"]):
        row, col = divmod(i, b["columns"])
        y0 = h - (row + 1) * cell                                   # frame 0 is the top-left cell
        sheet[y0:y0 + cell, col * cell:(col + 1) * cell] = frames[i in b["closed_frames"]]
    return sheet


# --- crest, tail and accessories ------------------------------------------------------------

def paint_accents(size):
    g = (np.arange(size) + 0.5) / size
    u, v = np.meshgrid(g, g)
    img = np.zeros((size, size, 3))
    s = {k: rgb(x) for k, x in SHARED.items()}
    noise = wash(np.stack([u, v], -1) * 0.34, 60, SEED + 7)

    def cell(link, i):
        u0, v0, du, dv = P.accent_cell(link, i)
        inside = (u >= u0) & (u < u0 + du) & (v >= v0) & (v < v0 + dv)
        return inside, (u - u0) / du, (v - v0) / dv

    def dome(link, i, base, light):
        inside, cu, cv = cell(link, i)
        r = np.hypot((cu - 0.5) / 0.40, (cv - 0.5) / 0.40 * P.accent_cell(link, i)[3] * 3)
        c = mix(np.broadcast_to(light, img.shape), base, step(0.05, 0.75, r))
        c = mix(c, base * 0.74, 0.8 * step(0.62, 1.05, r))
        img[inside] = (c * (1 + 0.03 * noise)[..., None])[inside]

    def leaf(link, i, base, light, tip=None, root=None):
        inside, cu, cv = cell(link, i)
        x, t = (cu - 0.5) / 0.40, (cv - 0.17) / 0.77
        c = mix(np.broadcast_to(base, img.shape), light, 0.75 * step(0.05, 0.85, t))
        if tip is not None:
            c = mix(c, tip, step(0.10, 0.45, t))
        if root is not None:
            c = mix(c, root, 0.8 * (1 - step(0.02, 0.24, t)))
        c = mix(c, base * 0.72, 0.45 * step(0.55, 1.0, np.abs(x)))
        vein = 1 - step(0.018, 0.050, np.abs(x) * (0.55 + 0.6 * t))
        side = np.abs(((t - 0.42 * np.abs(x)) * 6.0) % 1.0 - 0.5) / 6.0
        ribs = (1 - step(0.004, 0.013, side)) * step(0.03, 0.10, np.abs(x)) * (1 - step(0.45, 0.80, np.abs(x))) * step(0.10, 0.2, t) * (1 - step(0.72, 0.86, t))
        c = mix(c, s["leaf_vein"], 0.80 * np.maximum(vein * (1 - step(0.82, 0.96, t)), 0.62 * ribs))
        stem = cv < 0.14
        c[stem] = mix(np.broadcast_to(base, img.shape), s["leaf_vein"], 0.35)[stem]
        img[inside] = (c * (1 + 0.03 * noise)[..., None])[inside]

    def ground(cu, cv, base):
        inside, x, y = cell("accessory", list(P.ACCESSORIES).index(base))
        return inside, x - cu, y - cv

    def put(inside, c):
        img[inside] = (c * (1 + 0.03 * noise)[..., None])[inside]

    def mushroom():
        inside, x, y = ground(0.5, 0.5, "mushroom-cap")
        r, a = np.hypot(x, y), np.arctan2(y, x)
        edge = P.CAP_UV[0]
        c = mix(np.broadcast_to(s["cap"] * 1.10, img.shape), s["cap"] * 0.86, step(0.15, 1.0, r / edge))
        for px, py, pr in ((0.02, 0.03, .062), (-.17, .09, .050), (.16, .13, .046), (.12, -.15, .052), (-.10, -.17, .044), (-.27, -.08, .036), (.27, -.03, .036), (0, .25, .036)):
            c = mix(c, s["cap_spot"], 1 - step(0.84, 1.10, np.hypot(x - px, y - py) / pr))
        gill = mix(np.broadcast_to(s["gill"], img.shape), s["gill"] * 0.80, 0.5 + 0.5 * np.sin(a * 40))
        put(inside, mix(c, gill, step(edge * 1.01, edge * 1.03, r)))

    def hood():
        inside, x, y = ground(0.5, 0.5, "rain-hood")
        r, a = np.hypot(x, y), np.arctan2(x, -y)
        lo, hi = P.HOOD_UV
        t = (r - lo) / (hi - lo)
        c = mix(np.broadcast_to(s["hood"], img.shape), s["hood"] * 0.84, step(0.55, 1.0, t))
        for i in range(34):
            ta, tt = i * 2.39996, 0.16 + 0.74 * ((i * 0.618) % 1)
            dr, da = r - (lo + (hi - lo) * tt), np.angle(np.exp(1j * (a - ta))) * r
            c = mix(c, s["hood_drop"], 1 - step(0.7, 1.1, np.hypot(dr / 0.020, da / (0.010 * (1.25 - np.clip(dr / 0.020, -1, 1) * 0.5)))))
        c = mix(c, s["hood"] * 1.12, np.exp(-((t - 0.05) / 0.05) ** 2))
        put(inside, mix(c, s["hood_dark"], 1 - step(-0.06, 0.0, t)))

    def crown():
        inside, x, y = ground(0.0, 0.0, "flower-crown")
        c = mix(np.broadcast_to(s["leaf_green"], img.shape), s["leaf_light"], 0.6 * step(0.05, 0.42, y))
        c = mix(c, s["leaf_vein"], 0.7 * (1 - step(0.006, 0.014, np.abs(x - 0.5))) * (y < 0.42))
        (white, coral, radius) = P.FLOWER_UV
        for (px, py), petal in ((white, s["flower_white"]), (coral, s["flower_coral"])):
            r, a = np.hypot(x - px, y - py) / radius, np.arctan2(y - py, x - px)
            reach = 0.70 + 0.26 * np.sqrt(np.abs(np.cos(2.5 * a)))
            tone = mix(np.broadcast_to(petal, img.shape), petal * 0.80, 0.8 * (1 - step(0.20, 0.62, r)))
            c = mix(c, tone, 1 - step(reach - 0.03, reach + 0.03, r))
            c = mix(c, s["flower_eye"], 1 - step(0.20, 0.26, r))
        put(inside, c)

    crest, tail = P.VARIANTS["spriglet_crest"], P.VARIANTS["spriglet_tail"]
    dome("spriglet_crest", crest.index("petal"), s["petal_coral"], s["petal_light"])
    dome("spriglet_crest", crest.index("scallop"), s["scallop"], s["scallop_light"])
    leaf("spriglet_crest", crest.index("twin-leaf"), s["leaf_green"], s["leaf_light"])
    leaf("spriglet_tail", tail.index("leaf"), s["leaf_olive"], s["leaf_gold"], None, s["leaf_root"])
    leaf("spriglet_tail", tail.index("heart-leaf"), s["leaf_green"], s["heart_light"], s["heart"], s["leaf_green"])
    leaf("spriglet_tail", tail.index("sprout"), s["leaf_green"], s["leaf_light"])
    mushroom()
    hood()
    crown()
    for link in ("spriglet_crest", "spriglet_tail"):               # contour color, in a corner no surface uses
        for i in range(3):
            inside, x, y = cell(link, i)
            leafy = link == "spriglet_tail" or i == crest.index("twin-leaf")
            img[inside & (x < 0.12) & (y > 0.88)] = s["leaf_ink" if leafy else "petal_ink"]
    return np.clip(img, 0, 1)


def expand(template):
    """[(texture name, {gene: display name})] for a contract template such as body_{BC}_{PT}."""
    out = [(template, {})]
    for gene, alleles in P.ALLELES.items():
        if "{" + gene + "}" in template:
            out = [(n.replace("{" + gene + "}", a), {**g, gene: d}) for n, g in out for a, d in alleles.items()]
    return out


_canvas = None


def _work(job):
    global _canvas
    kind, name, genes = job
    if kind == "body":
        _canvas = _canvas or BodyCanvas(int(os.environ.get("SPRIGLET_BODY_PX") or P.CFG["textures"]["body_px"]))   # smaller only for quick looks
        image = paint_body(_canvas, genes["BC"], genes["PT"])
    elif kind == "eyes":
        image = paint_eyes(genes["EC"])
        if name == P.CFG["blink_sheet"]["gate0_source"]:
            save(image, "spriglet_g0_blink", P.ART / "export" / "gate0")
    else:
        image = paint_accents(P.CFG["textures"]["accents_px"])
    save(image, name)
    return name


def main():
    t = P.MANIFEST["textures"]
    jobs = [("body", n, g) for n, g in expand(t["spriglet_body"])]
    jobs += [("eyes", n, g) for n, g in expand(t["spriglet_eyes"])] + [("accents", t["spriglet_crest"], {})]
    only = os.environ.get("SPRIGLET_ONLY")                       # comma list of names, for a quick look
    jobs = [j for j in jobs if not only or j[1] in only.split(",")]
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        done = list(pool.map(_work, jobs))
    print(f"painted {len(done)} textures")


if __name__ == "__main__":
    main()
