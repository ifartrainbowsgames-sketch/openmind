"""Small hand net for the right hand. The grip is the pivot, so it attaches with offset zero.

Second Life's attachment axes in the T pose: +X forward, the right arm points along -Y. With the arm hanging down, -Y is down.
So the handle runs along X, the hoop lies ahead of the hand, and the bag hangs toward -Y. Built here as (x, y, z).
"""
from __future__ import annotations

import numpy as np

from alpha_kit import TAU, Atlas, axes, count, lerp, move, noise, smooth, unit, weld
from alpha_wear import P3, brim_rows  # noqa: F401
from sg_geometry import Mesh

N = Atlas("net", 512)
for _n, _c in {"ink": "#5a3a20", "wood": "#b98049", "wood2": "#8f5b2f", "wrap": "#e9788a", "leaf": "#7ea23e", "leaf2": "#a3bd55", "white": "#fff6e2", "eye": "#2a1a12", "glint": "#ffffff", "green": "#a9b545", "cheek": "#ff9d8a"}.items():
    N.swatch(_n, _c, *((1, 1) if _n in ("ink", "glint") else (.78, 1.06)), size=32)
CX, RADIUS, DEEP = .425, .125, .195                              # hoop centre ahead of the grip, radius, depth of the bag
BACK, TIP = -.105, CX - RADIUS


def bag_point(t, a, grow=0.0):
    """t: 0 at the hoop, 1 at the tip. The tip hangs a little back, like soft cloth."""
    r = (RADIUS + grow) * np.sqrt(np.clip(1 - t ** 2.3, 0, 1)) * (1 + .035 * np.sin(6 * a + 1) * smooth(.05, .4, t) * (1 - t))
    return P3(CX + r * np.cos(a) - .045 * t ** 2, -(DEEP + grow) * t, r * np.sin(a))


def bag_colour(p, t, a):
    """Cream mesh cloth: soft threads over a warm shade, with a leafy green hem."""
    u, v = a / TAU * 34, t * 13
    thread = np.maximum(1 - smooth(.10, .20, np.abs(u - np.round(u)) * (.35 + .65 * np.sqrt(np.clip(1 - t ** 2.3, 0.02, 1)))), 1 - smooth(.10, .20, np.abs(v - np.round(v))))
    c = lerp(lerp("#e3cfa4", "#d3ba88", t), "#fff8e6", thread)
    c = lerp(c, "#a3bd55", 1 - smooth(.085, .095, t))
    return c * (1 + .03 * noise(p, 60))[:, None]


N.area("bag", 512, 256, bag_point, bag_colour)


def handle(s):
    x = BACK + (TIP - BACK) * s
    return P3(x, .006 * np.sin(np.pi * s), 0 * s)


def net(lod):
    if lod == "lowest":
        g = TAU * np.arange(5) / 5
        ring, tip = P3(CX + RADIUS * np.cos(g), 0 * g, RADIUS * np.sin(g)), np.array([[CX - .04, -DEEP, 0]])
        cloth = N.solid("white", np.concatenate([ring, tip]), [q for i in range(5) for q in ((i, 5, (i + 1) % 5), (i, (i + 1) % 5, 5))])
        stick = N.solid("wood", np.array([[BACK, 0, -.016], [BACK, 0, .016], [TIP, 0, .012], [TIP, 0, -.012]]), [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)])
        return [cloth, stick]
    r, n = {"high": (10, 34), "medium": (5, 17), "low": (3, 9)}[lod]
    shell = N.mesh("bag", r, n)
    if (shell.normals() * (shell.v - [CX, -.05, 0])).sum() < 0:
        shell = N.mesh("bag", r, n, flip=True)
    inside = Mesh(shell.v - shell.normals() * .0025, [q[::-1] for q in shell.f], [q[::-1] for q in shell.uv], list(shell.m), list(shell.part))
    out = [shell, inside]
    if lod == "high":
        out.append(N.ink(shell, .0016 * smooth(0, .03, -shell.v[:, 1])))
    out.append(N.inked(N.tube("wood", lambda s: P3(CX + (RADIUS + .002) * np.cos(TAU * s), 0 * s, (RADIUS + .002) * np.sin(TAU * s)), .0085, 8, lod, 34, loop=True), lod, .0015, "high"))
    out.append(N.inked(N.tube("wood", handle, lambda s: .0125 - .0025 * s + .004 * np.exp(-((s - .02) / .05) ** 2), 9, lod, 10), lod, .0016, "high"))
    out.append(N.inked(N.tube("wrap", lambda s: handle(.10 + .34 * s), lambda s: .0152 + .0006 * np.sin(s * 60), 9, lod, 18), lod, .0014, "high"))
    out.append(N.inked(N.tube("wood2", lambda s: handle(.90 + .12 * s), .0145, 8, lod, 2), lod, .0014, "high"))
    root = np.array([TIP - .012, .012, 0])                                        # two leaves where the hoop begins
    for side, name in ((1, "leaf"), (-1, "leaf2")):
        d = unit(np.array([-.55, .42, .75 * side]))
        z = unit(np.array([.35, 1.0, -.2 * side]) - d * (np.array([.35, 1.0, -.2 * side]) @ d))
        m = np.stack([d, np.cross(z, d), z], -1)
        out.append(N.inked(N.ball(name, root + d * .034, (.036, .017, .0045), rows=4, n=9, lod=lod, m=m), lod, .0013, "high"))
    out += face(lod)
    return out


def face(lod):
    """A tiny frog patch on both sides of the bag, looking outward. The bag hangs along -Y, so up is +Y."""
    if lod == "low":
        return []
    out = []
    for side in (1, -1):
        a0 = side * np.pi / 2
        o = bag_point(np.array([.40]), np.array([a0]))[0]
        q, u = bag_point(np.array([.40]), np.array([a0 + .02]))[0], bag_point(np.array([.44]), np.array([a0]))[0]
        n = unit(np.cross(q - o, u - o))
        n = n if n[2] * side > 0 else -n
        up = unit(np.array([0, 1.0, 0]) - n[1] * n)
        x = np.cross(up, n)

        def put(name, dx, dy, size, lift, ink=0.0, rows=4, k=12):
            at = o + x * dx + up * dy + n * lift
            m = N.ball(name, at, size, rows=rows, n=k, lod=lod, m=np.stack([x, up, n], -1))
            out.append(N.inked(m, lod, ink, "high") if ink else m)
        put("green", 0, -.004, (.031, .024, .0065), .001, .0013, 5, 16)
        for s in (1, -1):
            put("green", .0165 * s, .018, (.0135, .0135, .0075), .001, .0013)
            put("eye", .0165 * s, .0185, (.0088, .0092, .0050), .0052)
            if lod == "high":
                put("glint", .0165 * s + .003, .0225, (.0030, .0030, .0015), .0100, rows=3, k=6)
                put("cheek", .0215 * s, -.004, (.0050, .0032, .0015), .0058, rows=3, k=8)
        put("white", 0, -.012, (.018, .011, .0030), .0056)
    return out


def _more(root):
    return {"attach": {"point": "Right Hand", "offset": [0, 0, 0], "rotation_degrees": [0, 0, 0],
                       "note": "Estimated, not tried in world. The grip is the middle of the box. Handle along +X, hoop ahead of the hand, bag toward -Y, which is down when the arm hangs."}}


LINKS = {"sg_net": {"build": net, "faces": ["net"], "pivot": (0, 0, 0), "looks": [{"texture": "net"}]}}
OBJECTS = {"net": {"links": ["sg_net"], "scripts": 0, "more": _more}}
TEXTURES = {"net": N.paint}
