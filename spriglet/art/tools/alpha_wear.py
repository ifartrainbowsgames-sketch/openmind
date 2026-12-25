"""The six approved hats of render_wearables.py as low-poly meshes that share wear.png.

Built around the origin, then seated on the head with the approved sink and tilt. Order = face number on sg_wear.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from alpha_kit import TAU, Atlas, count, lerp, move, noise, rgb, smooth, turn, unit
from sg_geometry import Mesh

HATS = ("strawberry", "garden", "ducky", "wizard", "sheriff", "propeller")
CODES = {"strawberry": "strawberry_hat", "garden": "garden_hat", "ducky": "ducky_hat", "wizard": "wizard_hat", "sheriff": "sheriff_hat", "propeller": "propeller_cap"}
SEAT = {"strawberry": (.026, -5), "garden": (.012, -6), "ducky": (.026, -5), "wizard": (.012, -5), "sheriff": (.012, -5), "propeller": (.020, -4)}   # sink, tilt
A = Atlas("wear", 1024)
for _n, _c in {"ink": "#5a3a20", "gold": "#ffcf4d", "band": "#5b3218", "seed": "#ffe9a3", "hem": "#fff3dc", "leaf": "#7ea23e", "red": "#e9503f", "yellow": "#ffcf4d",
               "blue": "#4d9fd6", "ribbon": "#e9788a", "white": "#fff6e2", "pink": "#ffc7d1", "lilac": "#cfc3f0", "heart": "#f2b53c", "duck": "#ffd34f", "duck_hem": "#f6bb35",
               "beak": "#f58a3c", "eye": "#2a1a12", "glint": "#ffffff", "duck_rim": "#ffd34f"}.items():
    A.swatch(_n, _c, *((1, 1) if _n in ("ink", "glint") else (.8, 1.05)))


def P3(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1).astype(float)


def plate(top, thick):
    """Brim: up side out to the rim (t = .5), underside back in."""
    def point(t, a):
        p = top(1 - np.abs(2 * t - 1), a)
        p[:, 2] -= thick * smooth(.46, .54, t)
        return p
    return point


def brim_rows(lod, n):
    k = count(lod, n, 2)
    return np.concatenate([np.linspace(0, .475, k + 1), [.5, .525], [1]] if lod != "low" else [[0, .5, 1]])


def cloth(c, p, f=90, k=.035):
    return c * (1 + k * noise(p, f)[:, None] + k * .8 * noise(p, f * .35, 3)[:, None])


# --- painted surfaces ----------------------------------------------------------------------------

def berry_cap(t, a):
    e = np.pi / 2 * t
    r = .112 * np.maximum(np.cos(e), 0) ** .75 * (1 - .10 * t)
    return P3(r * np.cos(a) * .95, r * np.sin(a), .004 + .100 * np.sin(e))


SEEDS = [(t, TAU * (i + .5 * (j % 2)) / n) for j, (t, n) in enumerate(((.16, 13), (.36, 11), (.56, 8))) for i in range(n)]


def frame_on(surface, t, a):
    p, q, u = (surface(np.array([x]), np.array([y]))[0] for x, y in ((t, a), (t, a + .05), (t + .02, a)))
    n = unit(np.cross(q - p, u - p))
    x = unit(q - p)
    return p, x, np.cross(n, x), n


def berry_colour(p, t, a):
    c = cloth(lerp("#e8475a", "#f2707a", p[:, 2] / .12), p)
    for s in SEEDS:
        o, x, y, _ = frame_on(berry_cap, *s)
        d = np.hypot((p - o) @ x / .0036, (p - o) @ y / .0060)
        far = np.linalg.norm(p - o, axis=1) < .02
        c = lerp(c, "#7a2430", (1 - smooth(1.15, 1.45, d)) * far * .8)
        c = lerp(c, "#ffe9a3", (1 - smooth(.85, 1.1, d)) * far)
    return c


def straw_brim(q, a):
    r = .070 + .098 * q
    return P3(r * np.cos(a), r * np.sin(a), .006 + .007 * q * np.sin(2 * a + .5) - .012 * q * q)


def straw_crown(t, a):
    r = .086 * np.maximum(np.cos(np.pi / 2 * t), 0) ** .5
    return P3(r * np.cos(a), r * np.sin(a), .004 + .068 * np.sin(np.pi / 2 * t))


def weave(p, t, a):
    r = np.hypot(p[:, 0], p[:, 1])
    w = .5 + .5 * np.sin((r + .6 * p[:, 2]) * 900 + .6 * np.sin(a * 40)) * .8 + p[:, 2]
    return lerp("#dcb05b", "#f5d993", w) * (1 + .05 * noise(P3(a * 30, r * 150, 0 * r), 1)[:, None])


def weave_crown(p, t, a):
    w = .5 + .5 * np.sin(t * 95 + .5 * np.sin(a * 24)) * .8 + p[:, 2]
    return lerp("#dcb05b", "#f5d993", w) * (1 + .05 * noise(P3(a * 30, t * 15, 0 * t), 1)[:, None])


def weave_brim(p, t, a):
    return weave(p, t, a) * (1 - .16 * smooth(.5, .54, t))[:, None] * (1 - .14 * (1 - smooth(.10, .20, t)))[:, None]


def duck_cap(t, a):
    e = np.pi / 2 * t
    r = .110 * np.maximum(np.cos(e), 0) ** .72
    return P3(r * np.cos(a) * .95, r * np.sin(a), .004 + .090 * np.sin(e))


def duck_colour(p, t, a):
    c = cloth(lerp("#f9c843", "#ffd955", p[:, 2] / .05), p)
    for s in (1, -1):
        d = np.linalg.norm((p - [.080, .058 * s, .040]) / [.014, .011, .010], axis=1)
        c = lerp(c, "#ff9d8a", 1 - smooth(.75, 1.05, d))
        c = lerp(c, "#2a1a12", 1 - smooth(.8, 1.0, np.linalg.norm((p - [.089, .036 * s, .056]) / .0085, axis=1)))
    return lerp(c, "#f58a3c", 1 - smooth(.85, 1.05, np.linalg.norm((p - [.100, 0, .032]) / [.03, .027, .008], axis=1)))


def wizard_brim(q, a):
    r = .050 + .112 * q
    return P3(r * np.cos(a), r * np.sin(a), .007 + .011 * q * np.sin(3 * a + .8) - .010 * q * q)


def wizard_cone(t, a):
    r = .088 * np.maximum(1 - t, 0) ** .85 * (1 + .05 * np.sin(26 * t)) + .004
    b = np.maximum(0, t - .42)
    return P3(r * np.cos(a) - .05 * b, r * np.sin(a) + .30 * b ** 1.6, .002 + .185 * t - .16 * b ** 2)


STARS = ((.27, .15, .017), (.24, -.95, .012), (.50, -.35, .012), (.33, 1.15, .011), (.66, .35, .009), (.30, 2.5, .014), (.45, 3.4, .011), (.22, 4.2, .012))


def cone_colour(p, t, a):
    c = cloth(lerp("#5c4796", "#7f68be", .4 + p[:, 2] / .09), p, 70, .025)
    c *= (1 + .07 * np.sin(26 * t))[:, None]
    for u, b, r in STARS:
        o, x, y, _ = frame_on(wizard_cone, u, b)
        dx, dy = (p - o) @ x, (p - o) @ y
        g = np.arctan2(dx, dy)
        k = np.abs(((g / (TAU / 5) + .5) % 1) - .5) * 2
        d = np.hypot(dx, dy) / (r * (1 - .5 * k ** .8))
        near = np.linalg.norm(p - o, axis=1) < .03
        c = lerp(c, "#4a3417", (1 - smooth(1.08, 1.25, d)) * near * .8)
        c = lerp(c, "#ffcf4d", (1 - smooth(.88, 1.0, d)) * near)
    return c


def felt_brim(light, dark, r0, r1):
    def colour(p, t, a):
        c = cloth(lerp(light, dark, (np.hypot(p[:, 0], p[:, 1]) - r0) / (r1 - r0)), p, 70, .03)
        return c * (1 - .22 * smooth(.5, .54, t))[:, None] * (1 - .16 * (1 - smooth(.12, .24, t)))[:, None]
    return colour


def sheriff_brim(q, a):
    return P3((.060 + .090 * q) * np.cos(a) * 1.02, (.060 + .112 * q) * np.sin(a), .006 + .052 * (q * np.abs(np.sin(a))) ** 2.2 - .010 * q * np.cos(a) ** 2)


def sheriff_crown(t, a):
    e = np.pi / 2 * t
    c, s = np.cos(a), np.sin(a)
    r = .088 * np.maximum(np.cos(e), 0) ** .55
    dent = .030 * np.exp(-((r * s) / .022) ** 2) * t ** 2 + .012 * np.maximum(0, c) ** 4 * np.exp(-((t - .55) / .25) ** 2)
    return P3(r * c * .98, r * s * .88, .004 + .092 * np.sin(e) - dent)


def sheriff_colour(p, t, a):
    c = cloth(lerp("#8f5529", "#bd7c43", .35 + p[:, 2] / .07), p, 70, .03)
    return c * (1 - .20 * np.exp(-(p[:, 1] / .016) ** 2) * smooth(.55, .9, t))[:, None]


def beanie(t, a):
    r = .092 * np.maximum(np.cos(np.pi / 2 * t), 0) ** .8
    return P3(r * np.cos(a), r * np.sin(a), .004 + .070 * np.sin(np.pi / 2 * t))


PANELS = [rgb(q) for q in ("#e9503f", "#ffcf4d", "#4d9fd6", "#6fb554")]


def panel_colour(p, t, a):
    k = ((a / TAU + .5) % 1) * 8
    c = np.array(PANELS)[np.floor(k).astype(int) % 4]
    edge = np.abs(k - np.round(k)) * TAU / 8 * np.maximum(np.hypot(p[:, 0], p[:, 1]), .01)
    return cloth(c, p) * (1 - .22 * (1 - smooth(.0005, .0022, edge)))[:, None]


for _a in (("berry", 768, 200, berry_cap, berry_colour), ("propeller", 512, 144, beanie, panel_colour), ("duck", 512, 192, duck_cap, duck_colour),
           ("straw", 512, 112, straw_crown, weave_crown), ("straw_brim", 512, 160, plate(straw_brim, .005), weave_brim),
           ("cone", 512, 200, wizard_cone, cone_colour), ("wizard_brim", 512, 112, plate(wizard_brim, .006), felt_brim("#7a63b8", "#5c4796", .10, .16)),
           ("crown", 512, 144, sheriff_crown, sheriff_colour), ("sheriff_brim", 512, 112, plate(sheriff_brim, .005), felt_brim("#b9773f", "#8f5529", .12, .18))):
    A.area(*_a)


# --- shapes --------------------------------------------------------------------------------------------

def circle(rx, ry, z, wave=0.0):
    return lambda s: P3(rx * np.cos(TAU * s), ry * np.sin(TAU * s), z + wave * np.sin(3 * TAU * s))


def band(name, rx, ry, z, r, lod, n=32):
    return A.tube(name, circle(rx, ry, z), r, 6, lod, n, loop=True)


def hem(name, cap, lod):
    return A.tube(name, lambda s: cap(0 * s, TAU * s) * [1.01, 1.01, 1], .0088, 7, lod, 36, loop=True)


def seat_on(at, normal, r, colour, lod):
    z = unit(np.asarray(normal, float))
    x = unit(np.cross([0, 0, 1.0], z))
    y = np.cross(z, x)
    out = []
    for i in range(5):
        a = TAU * i / 5 + .3
        d = np.cos(a) * x + np.sin(a) * y
        m = np.stack([d, np.cross(z, d), z], -1)
        out.append(A.inked(A.ball(colour, at + d * r * .62, (r * .62, r * .50, r * .20), rows=4, n=8, lod=lod, m=m), lod, .0014, "high"))
    out.append(A.inked(A.ball("heart", at + z * r * .12, (r * .36, r * .36, r * .30), z, 4, 8, lod), lod, .0012, "high"))
    return out


def strawberry(lod):
    n = {"high": (10, 32), "medium": (5, 16), "low": (2, 8)}[lod]
    out = [A.inked(A.mesh("berry", *n), lod), A.inked(hem("hem", berry_cap, lod), lod)]
    if lod == "high":
        for s in SEEDS:
            o, x, y, z = frame_on(berry_cap, *s)
            v = [o + x * .0036, o + y * .006, o - x * .0036, o - y * .006, o + z * .0026]
            out.append(A.solid("seed", np.array(v), [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]))
    for i in range(6):
        a = TAU * i / 6 + .3
        d = np.array([np.cos(a), np.sin(a), 0])
        m = turn("z", np.degrees(a)) @ turn("y", 17)
        out.append(A.inked(A.ball("leaf", d * .028 + [0, 0, .1010], (.031, .013, .0042), rows=4, n=8, lod=lod, m=m), lod, .0014, "high"))
    out.append(A.inked(A.tube("leaf", [(0, 0, .100), (.002, .003, .118), (.008, .010, .132)], .0058, 7, lod, 4), lod, .0014))
    return out


def garden(lod):
    c, r = {"high": (32, 6), "medium": (18, 3), "low": (8, 1)}[lod], {"high": 8, "medium": 4, "low": 2}[lod]
    out = [A.inked(A.mesh("straw_brim", brim_rows(lod, 4), c[0], flip=True), lod), A.inked(A.mesh("straw", r, c[0]), lod), A.inked(band("ribbon", .0885, .0885, .017, .0088, lod), lod, .0014)]
    for a, s, k in ((-.50, .026, "white"), (-.18, .019, "pink"), (-.80, .017, "lilac")):
        d = np.array([np.cos(a), np.sin(a), 0])
        if lod == "low":
            out.append(A.ball(k, d * .098 + [0, 0, .020], (s, s, s * .3), d + [0, 0, .35], 2, 5, "high"))
        else:
            out += seat_on(d * .097 + [0, 0, .020], d + [0, 0, .35], s, k, lod)
    return out


def ducky(lod):
    n = {"high": (9, 32), "medium": (5, 16), "low": (2, 8)}[lod]
    out = [A.inked(A.mesh("duck", *n), lod), A.inked(hem("duck_hem", duck_cap, lod), lod)]
    out.append(A.inked(A.ball("beak", (.112, 0, .034), (.028, .032, .0085), (-.12, 0, 1), 6, 14, lod), lod, .0016))
    if lod != "low":
        out.append(A.inked(A.ball("beak", (.106, 0, .026), (.022, .025, .0070), (.12, 0, 1), 5, 12, lod), lod, .0016))
        for s in (1, -1):
            out.append(A.ball("eye", (.089, .036 * s, .056), (.0085,) * 3, rows=6, n=10, lod=lod))
            if lod == "high":
                out.append(A.ball("glint", (.0965, .0345 * s, .0595), (.0026,) * 3, rows=3, n=6))
    for dy, h in ((-.008, .020), (0., .030), (.009, .019)):
        out.append(A.inked(A.tube("duck", [(-.002 * t, dy + dy * 1.4 * t, .088 + h * t) for t in (0, .5, 1)], lambda s: .0062 * (1 - .6 * s), 6, lod, 2), lod, .0014, "high"))
    return out


def wizard(lod):
    c, r = {"high": 32, "medium": 18, "low": 9}[lod], {"high": 18, "medium": 10, "low": 5}[lod]
    out = [A.inked(A.mesh("wizard_brim", brim_rows(lod, 4), c, flip=True), lod), A.inked(A.mesh("cone", r, {"high": 22, "medium": 12, "low": 6}[lod]), lod), A.inked(band("gold", .0905, .0905, .015, .0075, lod), lod, .0014)]
    if lod != "low":
        for t, a, s in STARS:
            p, _, _, n = frame_on(wizard_cone, t, a)
            out.append(A.inked(A.star("gold", p - n * .0010, n, s, .0045), lod, .0011, "high"))
    out.append(A.inked(A.ball("gold", wizard_cone(np.array([1.]), np.array([0.]))[0], (.011,) * 3, rows=6, n=10, lod=lod), lod, .0016))
    return out


def sheriff(lod):
    c, r = {"high": 36, "medium": 20, "low": 8}[lod], {"high": 11, "medium": 7, "low": 3}[lod]
    return [A.inked(A.mesh("sheriff_brim", brim_rows(lod, 5), c, flip=True), lod), A.inked(A.mesh("crown", r, {"high": 34, "medium": 20, "low": 8}[lod]), lod),
            A.inked(band("band", .088, .0795, .016, .0072, lod), lod, .0014), A.inked(A.star("gold", np.array([.0915, 0, .018]), (1, 0, .05), .019, .006), lod, .0011, "medium")]


def propeller(lod):
    n = {"high": (8, 32), "medium": (4, 16), "low": (2, 8)}[lod]
    out = [A.inked(A.mesh("propeller", *n), lod)]
    k = {"high": 16, "medium": 8, "low": 4}[lod]
    b = np.pi * (np.arange(k + 1) / k - .5)
    inner, outer = P3(0 * b + .030, .082 * np.sin(b), .013), P3(.040 + .092 * np.maximum(np.cos(b), 0) ** .7, .086 * np.sin(b), .005 - .010 * np.cos(b))
    v = np.concatenate([inner, outer, inner - [0, 0, .007], outer - [0, 0, .007]])
    m = k + 1
    f = []
    for i in range(k):
        f += [(i, m + i, m + i + 1), (i, m + i + 1, i + 1), (2 * m + i, 3 * m + i + 1, 3 * m + i), (2 * m + i, 2 * m + i + 1, 3 * m + i + 1), (m + i, 3 * m + i, 3 * m + i + 1), (m + i, 3 * m + i + 1, m + i + 1)]
    out.append(A.inked(A.solid("red", v, f), lod))
    out.append(A.inked(A.tube("yellow", [(0, 0, .070), (0, 0, .100)], .0042, 6, lod, 1), lod, .0014))
    for s in (1, -1):
        z = turn("z", 24)
        out.append(A.inked(A.ball("yellow" if s > 0 else "blue", z @ [0, .038 * s, 0] + [0, 0, .101], (.017, .040, .0042), rows=4, n=12, lod=lod, m=z @ turn("y", 24 * s)), lod, .0014))
    out.append(A.inked(A.ball("red", (0, 0, .102), (.0095,) * 3, rows=5, n=8, lod=lod), lod, .0014))
    return out


FAR = {"strawberry": ("berry", .5), "garden": ("straw", .5), "ducky": ("duck", .75), "wizard": ("cone", .06), "sheriff": ("crown", .5), "propeller": ("propeller", .5)}


@lru_cache(maxsize=None)
def hat(name, lod):
    """One hat around the origin, brim or hem at z = 0."""
    return Mesh.join(globals()[name](lod))


def seated(name, lod, top):
    sink, tilt = SEAT[name]
    return move(hat(name, lod), turn("y", tilt), np.asarray(top) - [0, 0, sink])


if __name__ == "__main__":
    from sg_parts import ART
    A.paint().save(ART / "alpha" / "textures" / "wear.png")
    for h in HATS:
        print(h, [hat(h, k).tri_count for k in ("high", "medium", "low")], hat(h, "high").bounds())
