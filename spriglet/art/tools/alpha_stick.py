"""Spriglet worm stick for the right hand. No hook and no cord mesh: the cord is a particle ribbon from sg_tip to the worm.

Same axes as every right hand attachment: +X forward, the arm along -Y, so +Y is up while the arm hangs. The grip is the pivot.
"""
from __future__ import annotations

import numpy as np

from alpha_kit import TAU, Atlas, lerp, noise, smooth, unit
from alpha_wear import P3

W = Atlas("stick", 512)
for _n, _c in {"ink": "#5a3a20", "wood": "#b98049", "wood2": "#8f5b2f", "wrap": "#e9788a", "leaf": "#7ea23e", "leaf2": "#a3bd55", "cord": "#fff3d6", "cut": "#e3bd84"}.items():
    W.swatch(_n, _c, *((1, 1) if _n == "ink" else (.78, 1.06)), size=32)
KNOTS = np.array([(-.13, -.022), (-.06, -.004), (.02, .002), (.12, .000), (.24, .040), (.33, .052), (.44, .118), (.55, .138), (.64, .200), (.73, .252), (.80, .262)])
SIDE = np.array([0, 0, 0, 0, .012, -.010, -.016, .012, .016, -.004, 0])
TIP = np.array([.812, .262, 0.0])


def path(s):
    """Crooked, but smooth at every bend."""
    from scipy.interpolate import PchipInterpolator
    q = np.linspace(0, 1, len(KNOTS))
    return np.stack([PchipInterpolator(q, KNOTS[:, 0])(s), PchipInterpolator(q, KNOTS[:, 1])(s), PchipInterpolator(q, SIDE)(s)], -1)


def thick(s):
    s = np.asarray(s, float)
    knots = sum(.0030 * np.exp(-((s - c) / .018) ** 2) for c in (.40, .60, .78))
    return .0165 - .0085 * s + knots


def bark(p, t, a):
    c = lerp("#9c6637", "#c98f56", .5 + .5 * noise(P3(np.cos(a) * 2, np.sin(a) * 2, t * 9), 1.6))
    c = lerp(c, "#7d4d27", .55 * smooth(.25, .75, noise(P3(np.cos(a) * 5, np.sin(a) * 5, t * 14), 1.3, 2)))
    for k, b in ((.40, 1.2), (.60, 3.6), (.78, 5.2)):
        d = np.hypot((t - k) / .012, (np.abs(a - b)) / .55)
        c = lerp(c, "#6b4122", (1 - smooth(.8, 1.1, d)) * .8)
        c = lerp(c, "#dcae74", 1 - smooth(.35, .55, d))
    return c


def bark_point(t, a):
    t = np.asarray(t, float)
    p, d = path(t), None
    q = path(np.clip(t + .004, 0, 1)) - path(np.clip(t - .004, 0, 1))
    d = unit(q)
    z = np.broadcast_to([0.0, 0, 1], d.shape)
    x = unit(np.cross(z, d))
    y = np.cross(d, x)
    r = thick(t)[..., None]
    return p + r * (np.cos(a)[..., None] * x + np.sin(a)[..., None] * y)


W.area("bark", 512, 384, bark_point, bark)


def leaf(name, at, d, up, size, lod, last="high"):
    d = unit(np.array(d, float))
    z = unit(np.array(up, float) - d * (np.array(up, float) @ d))
    return W.inked(W.ball(name, np.array(at) + d * size[0] * .95, size, rows=5, n=10, lod=lod, m=np.stack([d, np.cross(z, d), z], -1)), lod, .0013, last)


def stick(lod):
    if lod == "lowest":
        p = path(np.array([0, .35, 1]))
        v = np.concatenate([p + [0, .013, 0], p - [0, .013, 0]])
        q = [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4)]
        return [W.solid("wood", v, q + [e[::-1] for e in q])]
    rows, n = {"high": (52, 10), "medium": (18, 6), "low": (9, 4)}[lod]
    m = W.mesh("bark", rows, n)
    if (m.normals() * (m.v - path(np.clip((m.v[:, 0] + .13) / .93, 0, 1)))).sum() < 0:
        m = W.mesh("bark", rows, n, flip=True)
    out = [W.inked(m, lod, .0016)]
    out.append(W.inked(W.ball("cut", path(np.array([0.0]))[0], (.0050, .0168, .0168), rows=4, n=10, lod=lod), lod, .0012, "high"))
    out.append(W.inked(W.tube("wrap", lambda s: path(.055 + .20 * s), lambda s: thick(.055 + .20 * s) + .0032 + .0008 * np.sin(s * 62), 10, lod, 26), lod, .0014))
    for k in (.055, .255):
        if lod != "low":
            out.append(W.tube("cord", lambda s, k=k: path(np.array([k]))[0] + (thick(k) + .0036) * P3(0 * s + .0, np.cos(TAU * s), np.sin(TAU * s)), .0026, 6, lod, 14, loop=True))
    b = path(np.array([.60]))[0]                                                 # a twig with two leaves
    out.append(W.inked(W.tube("wood", [b, b + [.012, .030, .004], b + [.034, .052, .006]], lambda s: .0055 - .0022 * s, 6, lod, 4), lod, .0012, "high"))
    out.append(leaf("leaf", b + [.034, .052, .006], (.85, .55, .25), (-.4, .8, .45), (.038, .018, .0045), lod, "medium"))
    out.append(leaf("leaf2", b + [.024, .044, .005], (-.35, .85, -.35), (.8, .4, .4), (.030, .0145, .0042), lod))
    if lod != "low":
        w = path(np.array([.955]))[0]
        for i in range(3):                                                        # the cord wound around the end
            out.append(W.tube("cord", lambda s, i=i: w + P3(.0052 * (i - 1) + 0 * s, .0112 * np.cos(TAU * s), .0112 * np.sin(TAU * s)), .0028, 6, lod, 12, loop=True))
    return out


def tip(lod):
    """A round bud. The middle of this link is where the ribbon starts."""
    if lod == "lowest":
        return [W.ball("leaf", TIP, (.012, .012, .012), lod="lowest")]
    out = [W.inked(W.ball("leaf", TIP, (.0145, .0135, .0135), (1, 0, 0), 7, 12, lod), lod, .0012, "high")]
    if lod != "low":
        out.append(W.ball("leaf2", TIP + [.0075, .0030, 0], (.0085, .0090, .0090), (1, 0, 0), 5, 10, lod))
    return out


def paint_cord():
    """Twisted cream cord for the particle ribbon. It tiles in both directions of the cord, soft at the two edges."""
    from PIL import Image
    n = 64
    y, x = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n, indexing="ij")
    s = (y + .5 * (x - .5)) * 4 % 1
    shade = np.sin(np.pi * s) ** .6 * np.sqrt(np.clip(1 - ((x - .5) / .5) ** 2, 0, 1)) ** .5
    c = lerp("#b98d5a", "#fff3d6", shade.ravel()).reshape(n, n, 3)
    alpha = np.clip((.5 - np.abs(x - .5)) * n / 5, 0, 1)
    return Image.fromarray((np.clip(np.dstack([c, alpha]), 0, 1) * 255 + .5).astype(np.uint8))


def _more(root):
    return {"attach": {"point": "Right Hand", "offset": [0, 0, 0], "rotation_degrees": [0, 0, 0],
                       "note": "Estimated, not tried in world. The middle of the root's box is the middle of the grip. The stick runs along +X and rises toward +Y, which is up while the arm hangs."},
            "cord": {"from": "sg_tip", "to": "sg_spot_worm of the Frog spot", "texture": "cord",
                     "note": "Particle ribbon. It starts in the middle of sg_tip and ends in the middle of sg_spot_worm, at the bow."}}


LINKS = {"sg_stick": {"build": stick, "faces": ["stick"], "pivot": (0, 0, 0), "looks": [{"texture": "stick"}]},
         "sg_tip": {"build": tip, "faces": ["bud"], "pivot": TIP, "looks": [{"texture": "stick"}]}}
OBJECTS = {"worm_stick": {"links": ["sg_stick", "sg_tip"], "more": _more}}
TEXTURES = {"stick": W.paint, "cord": paint_cord}
