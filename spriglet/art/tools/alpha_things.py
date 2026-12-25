"""Small things: bugs, soup, jars, the six hats as gifts and the frog spot. One mesh each, LI 1 where possible."""
from __future__ import annotations

import numpy as np

import alpha_wear as W
from alpha_kit import TAU, Atlas, axes, count, lerp, move, noise, rgb, slot, smooth, turn, unit, weld
from alpha_wear import P3
from sg_geometry import Mesh

T = Atlas("things", 512)
for _n, _c in {"ink": "#5a3a20", "eye": "#2a1a12", "glint": "#ffffff", "cricket": "#c08a48", "cricket2": "#9a6a34", "cream": "#fbe7c0", "cheek": "#ff9d8a", "worm": "#f2a3a3", "band": "#e58a92",
               "fly": "#c9954f", "red": "#d9543f", "wing": "#eef4f2", "fur": "#e9dff5", "fur2": "#b9a2d8", "wood": "#c98d55", "wood_in": "#8d5a2f", "soup": "#e9a552", "leaf": "#7ea23e", "leaf2": "#a3bd55",
               "cork": "#c9a06a", "soil": "#7a5233", "g1": "#93ab4c", "g2": "#b4bd5c", "g3": "#7b9640", "mound": "#8fa24a", "white": "#fff6e2", "pink": "#ffc7d1", "heart": "#f2b53c"}.items():
    T.swatch(_n, _c, *((1, 1) if _n in ("ink", "glint") else (.76, 1.06)), size=32)


def eyes(at, gap, r, lod, look=(1, 0, .15)):
    """Two big friendly eyes with a glint."""
    out = []
    look = unit(np.array(look, float))
    for s in (1, -1):
        c = np.asarray(at, float) + [0, gap * s, 0]
        d = unit(look + [0, .30 * s, 0])
        out.append(T.inked(T.ball("eye", c, (r, r, r), rows=6, n=10, lod=lod), lod, .0010, "high"))
        if lod == "high":
            out.append(T.ball("glint", c + d * r * .80 + [0, 0, r * .42], (r * .34,) * 3, rows=3, n=6))
            out.append(T.ball("glint", c + d * r * .88 + [0, -.0, -r * .32] + np.array([0, -r * .25, 0]), (r * .16,) * 3, rows=2, n=5))
    return out


def gem(name, at, size):
    return T.ball(name, at, size, lod="lowest")


# --- bugs ------------------------------------------------------------------------------------------------

def cricket(lod, at=(0, 0, 0), k=1.0, yaw=0):
    """About 12 cm: round head, big eyes, long feelers, strong hind legs."""
    if lod == "lowest":
        out = [gem("cricket", (-.012, 0, .030), (.050, .022, .024)), gem("cricket2", (.040, 0, .038), (.022, .022, .022))]
    else:
        w = .0015
        out = [T.inked(T.ball("cricket", (-.016, 0, .029), (.047, .0215, .0225), (0, 0, 1), 8, 14, lod), lod, w), T.inked(T.ball("cricket", (.036, 0, .039), (.0235, .0245, .0235), rows=8, n=14, lod=lod), lod, w)]
        out.append(T.ball("cream", (-.010, 0, .021), (.040, .0185, .0165), rows=5, n=12, lod=lod))
        for s in (1, -1):
            out.append(T.inked(T.ball("cricket2", (-.026, .0085 * s, .044), (.042, .0125, .0060), (-.15, .45 * s, 1), 5, 12, lod), lod, .0011, "high"))
            out.append(T.inked(T.tube("cricket2", [(-.020, .020 * s, .028), (-.040, .032 * s, .062), (-.055, .034 * s, .064)], lambda q: .0095 - .0052 * q, 7, lod, 5), lod, .0011, "high"))
            out.append(T.inked(T.tube("cricket2", [(-.054, .034 * s, .064), (-.062, .037 * s, .030), (-.058, .040 * s, .004), (-.040, .042 * s, .0035)], .0036, 6, lod, 5), lod, .0010, "high"))
            if lod != "low":
                for x in (.006, .026):
                    out.append(T.tube("cricket2", [(x, .016 * s, .024), (x + .006, .031 * s, .021), (x + .008, .035 * s, .003)], .0030, 6, lod, 3))
                out.append(T.tube("cricket2", [(.046, .010 * s, .060), (.062, .019 * s, .088), (.050, .031 * s, .106), (.030, .038 * s, .110)], lambda q: .0023 - .0010 * q, 5, lod, 8))
                out.append(T.ball("cheek", (.0525, .0160 * s, .0315), (.0048, .0034, .0014), (.8, .55 * s, -.1), 3, 8, lod))
        out += eyes((.0465, 0, .0455), .0135, .0088, lod)
        if lod == "high":
            out.append(T.tube("ink", [(.0590, -.005, .0345), (.0598, 0, .0325), (.0590, .005, .0345)], .0010, 4, lod, 4))
    m = Mesh.join(out)
    return [move(Mesh(m.v * k, m.f, m.uv, m.m, m.part), turn("z", yaw), at)]


def worm(lod, at=(0, 0, 0), k=1.0, yaw=0):
    """Earthworm: a soft S on the ground, head up, a lighter belt."""
    s0 = np.linspace(0, 1, 61)
    x = -.085 + .150 * s0
    y = .030 * np.sin(s0 * 7.2) * (1 - .55 * s0)
    z = .0115 + .050 * smooth(.70, 1.0, s0) + .012 * np.exp(-((s0 - .33) / .10) ** 2)
    pts = np.stack([x, y, z], -1)
    pts[-1] += [.004, 0, 0]
    rad = lambda q: .0115 * np.sqrt(np.minimum(1, 4.5 * q + .06)) * (1 + .05 * np.sin(q * 95) * (lod == "high"))  # noqa: E731
    if lod == "lowest":
        m = Mesh.join([gem("worm", (-.035, .01, .014), (.052, .022, .013)), gem("worm", (.052, -.002, .040), (.018, .014, .034))])
        return [move(Mesh(m.v * k, m.f, m.uv, m.m, m.part), turn("z", yaw), at)]
    out = [T.inked(T.tube("worm", pts, rad, 10, lod, {"high": 40, "medium": 28, "low": 26}[lod]), lod, .0015)]
    i = [np.interp(np.linspace(.50, .62, 4), s0, pts[:, j]) for j in range(3)]
    out.append(T.tube("band", np.stack(i, -1), .0130, 10, lod, 4))
    head = pts[-1]
    out.append(T.inked(T.ball("worm", head + [0, 0, .003], (.0155, .0150, .0150), rows=7, n=12, lod=lod), lod, .0015))
    out += eyes(head + [.0085, 0, .0075], .0072, .0052, lod)
    if lod != "low":
        for s in (1, -1):
            out.append(T.ball("cheek", head + [.0128, .0088 * s, -.0010], (.0034, .0025, .0012), (.8, .6 * s, 0), 3, 7, lod))
    if lod == "high":
        out.append(T.tube("ink", [head + [.0152, -.0034, -.0016], head + [.0158, 0, -.0032], head + [.0152, .0034, -.0016]], .0009, 4, lod, 4))
    m = Mesh.join(out)
    return [move(Mesh(m.v * k, m.f, m.uv, m.m, m.part), turn("z", yaw), at)]


def fruit_flies(lod):
    """A little cloud of seven. Each one is a round body, red eyes and two pale wings."""
    rng = np.random.default_rng(12)
    spots = [(0, 0, .060), (.055, .030, .095), (-.050, .045, .105), (.020, -.060, .110), (-.045, -.035, .070), (.050, -.015, .150), (-.010, .040, .155)]
    out = []
    for i, p in enumerate(spots):
        p, yaw = np.array(p), rng.uniform(-60, 60)
        if lod == "lowest":
            if i < 4:
                out.append(gem("fly", p * [1, 1, 1.1], (.019, .015, .013)))
            continue
        bits = [T.inked(T.ball("fly", (-.004, 0, 0), (.0170, .0120, .0118), rows=6, n=10, lod=lod), lod, .0011, "high"), T.inked(T.ball("fly", (.0135, 0, .0035), (.0088, .0095, .0088), rows=5, n=9, lod=lod), lod, .0011, "high")]
        for s in (1, -1):
            if lod != "low":
                bits.append(T.ball("red", (.0175, .0062 * s, .0062), (.0050, .0048, .0055), rows=4, n=8, lod=lod))
                if lod == "high":
                    bits.append(T.ball("glint", (.0215, .0066 * s, .0088), (.0014,) * 3, rows=2, n=5))
            d = unit(np.array([-.62, .55 * s, .50]))
            z = unit(np.array([.3, -.35 * s, 1.0]) - d * (np.array([.3, -.35 * s, 1.0]) @ d))
            bits.append(T.inked(T.ball("wing", np.array([-.002, .005 * s, .009]) + d * .0165, (.0185, .0088, .0013), rows=4, n=9, lod=lod, m=np.stack([d, np.cross(z, d), z], -1)), lod, .0009, "high"))
        out.append(move(Mesh.join(bits), turn("z", yaw) @ turn("y", -12), p))
    return out


def _wing(t, a, fore=True):
    """Outline of a moth wing around its root, a over the full circle."""
    c, s = np.cos(a), np.sin(a)
    L, w = (.066, .040) if fore else (.046, .036)
    x = L * (.5 + .5 * c) * (1 + .10 * np.cos(3 * a))
    return x, w * s * (.35 + .65 * (.5 + .5 * c)) * (1 + .06 * np.cos(9 * a))


def wing_colour(fore):
    def colour(p, t, a):
        r = 1 - t
        c = lerp("#fbf4ff", "#cdb9ea", r ** 1.6)
        c = lerp(c, "#8f74bf", .85 * smooth(.86, .97, r) * (.6 + .4 * np.sin(18 * a) ** 2))
        x, y = _wing(t, a, fore)
        cx, cy = np.mean(_wing(0, np.linspace(0, TAU, 60), fore), 1)
        q, w = (cx + (x - cx) * r) - cx * 1.25, (cy + (y - cy) * r)
        g = np.arctan2(w, q)
        k = np.abs(((g / (TAU / 5) + .5) % 1) - .5) * 2
        d = np.hypot(q, w) / ((.0145 if fore else .0105) * (1 - .52 * k ** .8))
        c = lerp(c, "#6b4fa0", 1 - smooth(1.12, 1.32, d))
        return lerp(c, "#ffd76a", 1 - smooth(.88, 1.04, d))
    return colour


T.area("wing_f", 224, 128, lambda t, a: P3(*_wing(t, a, True), 0), wing_colour(True))
T.area("wing_h", 224, 128, lambda t, a: P3(*_wing(t, a, False), 0), wing_colour(False))


def moth(lod):
    """The favourite: fluffy, lilac, a gold star on every wing."""
    c = np.array([0, 0, .050])
    if lod == "lowest":
        v = np.array([[.01, 0, .05], [.034, .067, .084], [-.028, .054, .066], [.034, -.067, .084], [-.028, -.054, .066]])
        return [T.solid("fur2", v, [(0, 1, 2), (2, 1, 0), (0, 4, 3), (3, 4, 0)]), gem("fur", (0, 0, .045), (.034, .016, .017))]
    out = []
    cols = {"high": 26, "medium": 14, "low": 8}[lod]
    for s in (1, -1):
        for fore, yaw, root, up in ((True, 74, (.012, .007, .056), 26), (False, 118, (-.012, .007, .052), 17)):
            name = "wing_f" if fore else "wing_h"
            mid = np.array([*np.mean(_wing(0, np.linspace(0, TAU, 60), fore), 1), 0])

            def pt(t, a, th=0.0):
                x, y = _wing(t, a, fore)
                r = 1 - t
                return P3(mid[0] + (x - mid[0]) * r, mid[1] + (y - mid[1]) * r, th * (1 - .9 * r) + .10 * ((mid[0] + (x - mid[0]) * r) ** 2) * 6)
            rows = {"high": 3, "medium": 2, "low": 1}[lod]
            top = T.mesh(name, rows, cols, point=lambda t, a: pt(t, a, .0012))
            if top.normals()[:, 2].sum() < 0:
                top = T.mesh(name, rows, cols, flip=True, point=lambda t, a: pt(t, a, .0012))
            low = T.mesh(name, rows, cols, point=lambda t, a: pt(t, a, -.0012))
            if low.normals()[:, 2].sum() > 0:
                low = T.mesh(name, rows, cols, flip=True, point=lambda t, a: pt(t, a, -.0012))
            w = weld(Mesh.join([top, low]), 1e-5)
            pieces = [Mesh.join([top, low])] + ([T.ink(w, .0010)] if lod != "low" else [])
            m = turn("x", 0) @ turn("z", yaw) @ turn("y", -up)
            for q in pieces:
                q = move(q, m, root)
                out.append(q if s > 0 else Mesh(q.v * [1, -1, 1], [f[::-1] for f in q.f], [f[::-1] for f in q.uv], q.m, q.part))
    out.append(T.inked(T.ball("fur", (-.014, 0, .044), (.034, .0140, .0145), rows=7, n=12, lod=lod), lod, .0014))
    out.append(T.inked(T.ball("white", (.013, 0, .051), (.0175, .0185, .0165), rows=6, n=12, lod=lod), lod, .0014))
    out.append(T.inked(T.ball("fur", (.032, 0, .055), (.0165, .0170, .0155), rows=7, n=12, lod=lod), lod, .0014))
    out += eyes((.0405, 0, .0585), .0090, .0066, lod)
    if lod != "low":
        for s in (1, -1):
            stem = [np.array(q) * [1, s, 1] for q in ((.040, .006, .069), (.052, .016, .086), (.057, .030, .096), (.054, .042, .098))]
            out.append(T.tube("fur2", stem, lambda q: .0024 - .001 * q, 5, lod, 6))
            if lod == "high":
                for q in (.35, .52, .69, .86):
                    b = np.array([np.interp(q, np.linspace(0, 1, 4), [e[i] for e in stem]) for i in range(3)])
                    for up in (1, -1):
                        out.append(T.tube("fur2", [b, b + [.004 * up + .001, .004 * s, .009 * up]], lambda z: .0015 - .0009 * z, 4, lod, 1))
            out.append(T.ball("cheek", (.0440, .0125 * s, .0500), (.0032, .0024, .0012), (.8, .6 * s, 0), 3, 7, lod))
            for x in (.012, .026):
                out.append(T.tube("fur2", [(x, .009 * s, .040), (x + .005, .017 * s, .030), (x + .001, .019 * s, .021)], .0020, 5, lod, 3))
    return out


# --- soup and jars ------------------------------------------------------------------------------------------

def lathe(name, prof, n, at=(0, 0, 0)):
    g = TAU * np.arange(n) / n
    v = np.concatenate([P3(r * np.cos(g), r * np.sin(g), np.full(n, z)) for r, z in prof]) + at
    return weld(T.solid(name, v, [q for j in range(len(prof) - 1) for i in range(n) for q in ((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n), (j * n + i, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))]))


def soup(lod):
    """Wooden bowl, golden broth, two worms that look quite happy about it, a sprig on top."""
    n = {"high": 30, "medium": 16, "low": 9, "lowest": 5}[lod]
    if lod == "lowest":
        top = T.solid("soup", P3(.088 * np.cos(TAU * np.arange(n) / n), .088 * np.sin(TAU * np.arange(n) / n), np.full(n, .064)), [(0, i, i + 1) for i in range(1, n - 1)])
        return [lathe("wood", [(.048, 0), (.092, .066)], n), top, gem("worm", (0, 0, .070), (.034, .034, .012))]
    out = [T.inked(lathe("wood", [(.0005, 0), (.046, 0), (.050, .010), (.078, .030), (.093, .064), (.090, .071), (.083, .067)], n), lod, .0019), lathe("wood_in", [(.083, .067), (.080, .056)], n), lathe("soup", [(.082, .0585), (.050, .0605), (.0005, .0605)], n)]

    def noodle(pts, r=.0088):
        return T.inked(T.tube("worm", pts, lambda q: r * np.minimum(1, 4 * np.minimum(q, 1 - q) + .5), 8, lod, {"high": 20, "medium": 24, "low": 18}[lod]), lod, .0014)
    s = np.linspace(0, 1, 41)
    out.append(noodle(np.stack([.036 * np.cos(4.6 * s + .4) - .012, .036 * np.sin(4.6 * s + .4) - .010, .059 + .014 * np.sin(np.pi * s)], -1)))
    peek = np.stack([.018 + .058 * s, .036 + .020 * s, .056 + .042 * np.sin(np.pi * .62 * s)], -1)              # this one looks over the rim
    out.append(noodle(peek))
    h = peek[-1] + [.002, 0, .002]
    out.append(T.inked(T.ball("worm", h, (.0135, .0130, .0130), rows=6, n=10, lod=lod), lod, .0014))
    out += eyes(h + [.0075, .001, .0062], .0062, .0045, lod)
    for a, name in ((.3, "leaf"), (2.0, "leaf2"), (4.3, "leaf")):
        d = np.array([np.cos(a), np.sin(a), .25])
        out.append(T.inked(T.ball(name, np.array([-.030, .034, .064]) + d * .013, (.017, .0085, .0022), rows=4, n=8, lod=lod, m=turn("z", np.degrees(a)) @ turn("y", -14)), lod, .0010, "high"))
    if lod == "high":
        for i in range(9):
            r, a = .070 * np.sqrt((i + .7) / 9), 2.4 * i + 1
            out.append(T.ball("cream", (r * np.cos(a), r * np.sin(a), .0608), (.0048, .0040, .0008), rows=2, n=8))
    return out


def label_point(t, a):
    g = (a / TAU - .5) * 1.75
    return P3(.0715 * np.cos(g), .0715 * np.sin(g), .046 + .062 * t)


def label_colour(kind):
    def colour(p, t, a):
        x, y = (a / TAU - .5) * .125, (t - .5) * .062
        c = lerp("#fff6e0", "#f3dfb6", smooth(.7, 1.1, np.hypot(x / .062, y / .031)))
        edge = np.maximum(np.abs(x) / .0625, np.abs(y) / .031)
        c = lerp(c, "#7ea23e", smooth(.86, .88, edge) * (1 - smooth(.955, .965, edge)))

        def blot(c, col, q, soft=.08):
            return lerp(c, col, 1 - smooth(1 - soft, 1 + soft, q))
        if kind == "cricket":
            for grow, k in ((.0014, "#5a3a20"), (0, "#c08a48")):
                c = blot(c, k, np.hypot((x + .006) / (.020 + grow), y / (.0095 + grow)))
                c = blot(c, k, np.hypot(x - .017, y - .004) / (.0095 + grow))
                leg = np.abs(y - (.013 - np.abs(x + .016) * 1.7)) / (.0022 + grow)
                c = np.where(((np.abs(x + .016) < .013))[:, None], blot(c, k, leg, .2), c)
            ex, ey, r = .0205, .0062, .0030
        else:
            w = .0085 * np.sin((x + .004) * 150)
            for grow, k in ((.0014, "#5a3a20"), (0, "#f2a3a3")):
                c = np.where((np.abs(x + .003) < .027 + grow)[:, None], blot(c, k, np.abs(y - w) / (.0052 + grow), .15), c)
                c = blot(c, k, np.hypot(x - .025, y + .0085) / (.0078 + grow))
            ex, ey, r = .0275, -.0065, .0026
        c = blot(c, "#2a1a12", np.hypot(x - ex, y - ey) / r, .15)
        return blot(c, "#ffffff", np.hypot(x - ex - .0009, y - ey - .0010) / (r * .38), .3)
    return colour


T.area("label_cricket", 256, 128, label_point, label_colour("cricket"))
T.area("label_worm", 256, 128, label_point, label_colour("worm"))


def jar(kind):
    def build(lod):
        """0 everything inside, lid and label, 1 the glass."""
        n = {"high": 28, "medium": 14, "low": 8, "lowest": 5}[lod]
        glass = [(.0005, .002), (.060, .002), (.069, .010), (.070, .118), (.060, .136), (.058, .146)]
        if lod == "lowest":
            g = lathe("wing", [(.067, .004), (.062, .146)], 5)
            return [slot(g, 1), slot(lathe("cork", [(.060, .142), (.060, .168), (.0005, .170)], 5), 0), slot(gem("cricket" if kind == "cricket" else "soil", (0, 0, .045), (.045, .045, .040)), 0)]
        body = lathe("wing", glass, n)
        out = [slot(body, 1)]
        cloth = lathe("leaf2", [(.074, .137), (.069, .150), (.062, .164), (.040, .171), (.0005, .172)], n)
        g = np.arctan2(cloth.v[:, 1], cloth.v[:, 0])
        cloth.v[:, 2] -= .006 * (np.cos(g * (n // 4)) > 0) * (cloth.v[:, 2] < .14)
        out.append(T.inked(cloth, lod, .0017))
        out.append(T.inked(T.tube("cheek", lambda s: P3(.0665 * np.cos(TAU * s), .0665 * np.sin(TAU * s), 0 * s + .151), .0036, 6, lod, 26, loop=True), lod, .0011, "high"))
        out.append(T.inked(T.tube("wing", lambda s: P3(.0600 * np.cos(TAU * s), .0600 * np.sin(TAU * s), 0 * s + .0035), .0034, 6, lod, 26, loop=True), lod, .0010, "high"))
        cols = {"high": 14, "medium": 8, "low": 4}[lod]
        lab = T.mesh(f"label_{kind}", 1, np.linspace(0, TAU, cols + 1), wrap=False)
        if (lab.normals()[:, 0]).sum() < 0:
            lab = T.mesh(f"label_{kind}", 1, np.linspace(0, TAU, cols + 1), wrap=False, flip=True)
        out.append(lab)
        rest = {"high": "medium", "medium": "low", "low": "low"}[lod]
        if kind == "cricket":
            out.append(lathe("leaf", [(.0005, .005), (.062, .006), (.052, .016), (.0005, .022)], n))
            for i, (x, y, z, yaw) in enumerate(((.012, -.020, .018, 150), (-.022, .020, .020, 200), (.004, .010, .072, 100), (-.016, -.018, .098, 235))):
                if lod == "low" and i > 1:
                    break
                out += cricket(rest, (x, y, z), .52, yaw)
        else:
            out.append(lathe("soil", [(.0005, .005), (.063, .006), (.0655, .012), (.0655, .060), (.050, .068), (.0005, .064)], n))
            for i, (x, y, z, yaw) in enumerate(((.004, -.022, .063, 210), (-.012, .022, .063, 120), (-.022, -.004, .066, 320))):
                if lod == "low" and i > 1:
                    break
                out += worm(rest, (x, y, z), .56, yaw)
            for i in range(0 if lod == "low" else 3):
                a = 2.1 * i + 1.9
                out.append(T.tube("worm", [(.064 * np.cos(a + q), .064 * np.sin(a + q), .032 + .010 * np.sin(q * 9 + i)) for q in np.linspace(0, .7, 7)], .0048, 6, lod, 7))
        return out
    return build


# --- hats as gifts ----------------------------------------------------------------------------------------------

def gift(name):
    def build(lod):
        if lod == "lowest":
            m = W.hat(name, "low")
            lo, hi = m.bounds()
            u = tuple(float(q) for q in W.A.uv(*[(k, np.pi, t) for k, t in [W.FAR[name]]][0])) if name != "propeller" else tuple(float(q) for q in W.A.uv("propeller", .5, .5))
            c, h = (lo + hi) / 2, (hi - lo) / 2
            v = c + h * np.array([(1, 0, -.75), (0, 1, -.75), (-1, 0, -.75), (0, -1, -.75), (.55, 0, .35), (0, .55, .35), (-.55, 0, .35), (0, -.55, .35), (0, 0, 1)])
            if name in ("garden", "sheriff", "wizard"):
                v[4:8, :2] = c[:2] + (v[4:8, :2] - c[:2]) * .85
            f = [q for i in range(4) for q in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i), (4 + i, 4 + (i + 1) % 4, 8))]
            return [Mesh(v, f, [[u] * 3] * len(f), [0] * len(f), ["far"] * len(f))]
        return [W.hat(name, lod)]
    return build


# --- frog spot ---------------------------------------------------------------------------------------------------

def spot(lod):
    """Tall grass around a hollow where two eyes can come up. 0.9 m wide."""
    rng = np.random.default_rng(21)
    out, n = [], {"high": 96, "medium": 52, "low": 26, "lowest": 7}[lod]
    k = {"high": 5, "medium": 3, "low": 2, "lowest": 1}[lod]
    if lod != "lowest":
        a = {"high": 26, "medium": 14, "low": 8}[lod]
        g = TAU * np.arange(a) / a
        v = [P3(r * np.cos(g) * (1 + .06 * np.sin(3 * g)), r * .92 * np.sin(g) * (1 + .05 * np.cos(4 * g)), np.full(a, z)) for r, z in ((.36, 0), (.30, .030), (.17, .046), (.0005, .034))]
        out.append(weld(T.solid("mound", np.concatenate(v), [q for j in range(3) for i in range(a) for q in ((j * a + i, j * a + (i + 1) % a, (j + 1) * a + (i + 1) % a), (j * a + i, (j + 1) * a + (i + 1) % a, (j + 1) * a + i))])))
    order = rng.permutation(96)
    for i in range(96):
        back = i % 3 != 0                                                    # tall behind and at the sides, short in front
        ang = rng.uniform(np.radians(62), np.radians(298)) if back else rng.uniform(np.radians(-62), np.radians(62))
        r = rng.uniform(.16, .325) if back else rng.uniform(.20, .325)
        h = rng.uniform(.26, .46) if back else rng.uniform(.10, .20)
        w = rng.uniform(.012, .019) * (1 if back else .9)
        lean, tw, name = rng.uniform(.03, .13), rng.uniform(-.7, .7), ("g1", "g2", "g3")[rng.integers(3)]
        if order[i] >= n:
            continue
        if lod in ("low", "lowest"):
            w *= {"low": 1.9, "lowest": 4.2}[lod]
        base = np.array([r * np.cos(ang), r * .92 * np.sin(ang), 0])
        out_dir = np.array([np.cos(ang + tw), np.sin(ang + tw), 0])
        side = np.array([-np.sin(ang + tw * .5), np.cos(ang + tw * .5), 0])
        s = np.linspace(0, 1, k + 1)
        mid = base + out_dir * lean * s[:, None] ** 2 + np.array([0, 0, h]) * (s - .10 * s ** 3)[:, None]
        wide = w * (1 - s ** 2.2)
        v = np.concatenate([np.concatenate([mid[:-1] - side * wide[:-1, None], mid[:-1] + side * wide[:-1, None]]), mid[-1:]])
        f = []
        for j in range(k - 1):
            f += [(j, k + j, k + j + 1), (j, k + j + 1, j + 1)]
        f.append((k - 1, 2 * k - 1, 2 * k))
        t = np.append(np.tile(s[:-1], 2), 1)
        both = Mesh(np.concatenate([v, v]), f + [tuple(2 * k + 1 + e for e in q[::-1]) for q in f], [], [0] * 2 * len(f), ["blade"] * 2 * len(f))
        t = np.tile(t, 2)
        both.uv = [[tuple(float(e) for e in T.uv(name, np.pi, .10 + .85 * t[e2])) for e2 in q] for q in both.f]
        out.append(both)
    if lod in ("high", "medium"):                                            # three small flowers and a stone, as in the approved garden
        for x, y, h, name in ((.22, -.21, .135, "white"), (.25, .18, .105, "pink"), (.06, .285, .19, "white")):
            out.append(T.tube("g3", [(x, y, 0), (x + .008, y, h * .6), (x + .02, y, h)], .0036, 5, lod, 3))
            at, z = np.array([x + .022, y, h]), unit(np.array([.8, 0, .6]))
            m0 = axes(z)
            for i in range(5):
                a = TAU * i / 5
                d = m0 @ [np.cos(a), np.sin(a), 0]
                out.append(T.inked(T.ball(name, at + d * .016, (.0165, .0130, .0050), rows=4, n=7, lod=lod, m=np.stack([d, np.cross(z, d), z], -1)), lod, .0011, "high"))
            out.append(T.ball("heart", at + z * .003, (.0095, .0095, .0075), z, 4, 7, lod))
    return out


SPOT_EYES = np.array([.02, 0, .180])


def spot_box():
    return spot_eyes("high")[-2].bounds()


def spot_eyes(lod):
    """The frog's own round eyes and the top of a head. Face 0 uses eyes_a.png, face 1 skin.png."""
    import alpha_shapes as S
    import sg_parts as P
    out = []
    for side in (1, -1):
        m = P._eye(side, "round", 0, lod if lod != "lowest" else "low")
        if lod == "lowest":
            m = S._far_eye(side, "round", 0)
        out.append(m)
        if lod in ("high", "medium"):
            out.append(S.ink(m, 0, S.INK_EYE))
    mid = np.array([0.0, 0, .247])
    out = [Mesh(m.v - mid + SPOT_EYES, m.f, m.uv, m.m, m.part) for m in out]
    skin = S.body_skin(lod)
    top = skin.v[:, 2]
    keep = [i for i, q in enumerate(skin.f) if min(top[list(q)]) > (.085 if lod != "lowest" else .06)]
    used = sorted({k for i in keep for k in skin.f[i]})
    new = {k: j for j, k in enumerate(used)}
    if lod == "lowest":                                                          # five sides, a flat top: enough from far away
        lo, hi = spot_box()
        c, h = (lo + hi) / 2, (hi - lo) / 2
        g = TAU * np.arange(4) / 4 + .785
        v = np.concatenate([c + h * P3(1.0 * np.cos(g), 1.2 * np.sin(g), 0 * g - 1), [c + h * [0, 0, 1]]])
        return out + [Mesh(v, [(i, (i + 1) % 4, 4) for i in range(4)], [[skin.uv[0][0]] * 3] * 4, [1] * 4, ["head"] * 4)]
    head = Mesh(skin.v[used] - mid + SPOT_EYES, [tuple(new[k] for k in skin.f[i]) for i in keep], [skin.uv[i] for i in keep], [1] * len(keep), ["head"] * len(keep))
    out.append(head)
    if lod in ("high", "medium"):
        out.append(S.ink(head, 0, S.INK_EYE))
    return out


def frog_face(x, z, c, line="#5a6b1f"):
    """A frog's face drawn on a flat colour. x, z: about -1 to 1. Shared with the claw machine's sign."""
    def blot(c, col, q, soft=.08):
        return lerp(c, col, 1 - smooth(1 - soft, 1 + soft, q))
    for grow, col in ((.075, line), (0, "#b5c24a")):
        c = blot(c, col, np.hypot(x / (.62 + grow), (z + .10) / (.47 + grow)))
        for s in (1, -1):
            c = blot(c, col, np.hypot(x - .34 * s, z - .32) / (.27 + grow))
    for s in (1, -1):
        c = blot(c, "#2a1a12", np.hypot(x - .34 * s, z - .33) / .185)
        c = blot(c, "#ffffff", np.hypot(x - .34 * s - .06, z - .40) / .068, .2)
        c = blot(c, "#ff9d8a", np.hypot((x - .42 * s) / .12, (z + .14) / .075), .3)
    smile = np.abs(z + .20 - .9 * x ** 2) / .034
    return np.where((np.abs(x) < .20)[:, None], blot(c, line, smile, .3), c)


COIN_R = .075


def coin_colour(p, t, a):
    x, z = a / TAU * 2 - 1, 2 * t - 1
    r = np.hypot(x, z)
    c = lerp("#f3ee96", "#b3b83a", np.clip(.55 * r + .30 * (x - z) * .7 + .10, 0, 1))
    c = lerp(c, "#a08a22", smooth(.80, .83, r) * (1 - smooth(.86, .89, r)))
    return frog_face(x / .84, (z + .02) / .84, c, "#5f6b1c")


T.area("coin", 128, 128, lambda t, a: P3(0 * t, (a / TAU * 2 - 1) * COIN_R, (2 * t - 1) * COIN_R), coin_colour)


def coin(lod):
    """Leaf coin: golden green, a frog's face on both sides, two little leaves on top."""
    n = {"high": 32, "medium": 16, "low": 9, "lowest": 6}[lod]
    g = TAU * np.arange(n) / n
    d, out = .0075, []
    for s in (1, -1):
        y, z = np.append(np.cos(g), 0) * .95, np.append(np.sin(g), 0) * .95
        v = P3(np.full(n + 1, s * d), y * COIN_R, z * COIN_R)
        f = [(i, (i + 1) % n, n)[::s] for i in range(n)]
        uv = [tuple(float(e) for e in T.uv("coin", (q * .985 + 1) / 2 * TAU, (w * .985 + 1) / 2)) for q, w in zip(y, z)]
        out.append(Mesh(v, f, [[uv[i] for i in q] for q in f], [0] * n, ["coin"] * n))
    if lod == "lowest":
        return out
    out.append(T.inked(T.tube("heart", lambda s: P3(0 * s, COIN_R * .95 * np.cos(TAU * s), COIN_R * .95 * np.sin(TAU * s)), .0098, 8, lod, 32, loop=True), lod, .0014))
    for s, name in ((1, "leaf"), (-1, "leaf2")):
        q = unit(np.array([0, .75 * s, .66]))
        z = np.array([1.0, 0, 0])
        out.append(T.inked(T.ball(name, np.array([0, 0, COIN_R + .004]) + q * .019, (.022, .0115, .0045), rows=4, n=9, lod=lod, m=np.stack([q, np.cross(z, q), z], -1)), lod, .0012, "high"))
    return out


BAIT = np.array([.31, -.075, .070])                                             # where the cord is tied, in the middle of the box


def spot_worm(lod):
    """The worm on the cord. A soft bow holds him, no hook. He hangs a little and waves."""
    s0 = np.linspace(0, 1, 61)
    q = s0 - .46
    y = .165 * q + .012 * np.sin(q * 9)
    z = -.020 * np.cos(q * 6.6) * 1.0 + .020 + .115 * np.maximum(q - .12, 0) ** 1.25 * 1.4 - .030 * np.maximum(-q - .20, 0)
    x = .020 * np.sin(q * 8.5)
    pts = np.stack([x, y, z], -1)
    if lod == "lowest":
        return [gem("worm", BAIT + [0, -.030, 0], (.016, .055, .016)), gem("worm", BAIT + pts[-1], (.022, .022, .024))]
    pts += BAIT
    rad = lambda e: .0135 * np.sqrt(np.minimum(1, 4.5 * e + .06)) * (1 + .05 * np.sin(e * 100) * (lod == "high"))  # noqa: E731
    out = [T.inked(T.tube("worm", pts, rad, 10, lod, {"high": 44, "medium": 28, "low": 24}[lod]), lod, .0015)]
    head = pts[-1] + [.002, .002, .004]
    m = turn("z", 28)                                                          # looks forward and a little to the side
    face = [T.inked(T.ball("worm", (0, 0, 0), (.0200, .0195, .0190), rows=8, n=14, lod=lod), lod, .0015)]
    face += eyes((.0110, 0, .0075), .0092, .0068, lod)
    if lod != "low":
        for s in (1, -1):
            face.append(T.ball("cheek", (.0165, .0118 * s, -.0030), (.0042, .0032, .0014), (.8, .6 * s, 0), 3, 7, lod))
    if lod == "high":
        face.append(T.tube("ink", [(.0193, -.0042, -.0030), (.0200, 0, -.0052), (.0193, .0042, -.0030)], .0011, 4, lod, 4))
    out += [move(e, m, head) for e in face]
    k = 28                                                                      # the bow sits at the middle, where the cord ends
    c, d = pts[k], unit(pts[k + 1] - pts[k - 1])
    w = axes(d)
    out.append(T.inked(T.tube("cream", lambda s: c + .0150 * (np.cos(TAU * s)[:, None] * w[:, 0] + np.sin(TAU * s)[:, None] * w[:, 1]), .0034, 6, lod, 14, loop=True), lod, .0010, "high"))
    if lod != "low":
        top = c + [.004, 0, .0175]
        for s in (1, -1):
            loop = lambda e, s=s: top + P3(.004 * np.sin(TAU * e), s * .017 * np.sin(np.pi * e), .0085 * np.sin(TAU * e) + .004 * np.sin(np.pi * e))  # noqa: E731
            out.append(T.inked(T.tube("cream", loop, .0026, 5, lod, 12), lod, .0009, "high"))
        out.append(T.inked(T.ball("cream", top, (.0050, .0050, .0045), rows=4, n=8, lod=lod), lod, .0009, "high"))
    return out


EYE_LOOK = {"texture": "eyes_a", "cell": [0, 0, 4, 4]}
THING = {"texture": "things"}
GLASS = {"texture": "blank", "tint": [.86, .95, .93], "alpha": .22, "alpha_mode": "none", "transparency_percent": 78}
LINKS = {
    "sg_cricket": {"build": cricket, "faces": ["bug"], "looks": [THING]},
    "sg_fruit_flies": {"build": fruit_flies, "faces": ["bug"], "looks": [THING]},
    "sg_worm": {"build": worm, "faces": ["bug"], "looks": [THING]},
    "sg_moth": {"build": moth, "faces": ["bug"], "looks": [THING]},
    "sg_soup": {"build": soup, "faces": ["soup"], "looks": [THING]},
    "sg_jar_cricket": {"build": jar("cricket"), "faces": ["inside", "glass"], "looks": [THING, GLASS]},
    "sg_jar_worm": {"build": jar("worm"), "faces": ["inside", "glass"], "looks": [THING, GLASS]},
    "sg_spot": {"build": spot, "faces": ["grass"], "looks": [THING]},
    "sg_spot_eyes": {"build": spot_eyes, "faces": ["eyes", "head"], "looks": [EYE_LOOK, {"texture": "skin", "tint": [0.7527, 0.6998, 0.2943]}]},
} | {
    "sg_spot_worm": {"build": spot_worm, "faces": ["worm"], "pivot": BAIT, "looks": [THING]},
    "sg_spot_coin": {"build": lambda lod: [move(m, np.eye(3), (.10, 0, .55)) for m in coin(lod)], "faces": ["coin"], "looks": [THING | {"shown_when": "it flies out of the grass"}]},
} | {f"sg_hat_{h}": {"build": gift(h), "faces": ["hat"], "looks": [{"texture": "wear"}]} for h in W.HATS}
OBJECTS = {"cricket": {"links": ["sg_cricket"]}, "fruit_fly": {"links": ["sg_fruit_flies"]}, "worm": {"links": ["sg_worm"]}, "moth": {"links": ["sg_moth"]}, "soup": {"links": ["sg_soup"]},
           "jar_cricket": {"links": ["sg_jar_cricket"]}, "jar_worm": {"links": ["sg_jar_worm"]}, "frog_spot": {"links": ["sg_spot", "sg_spot_eyes", "sg_spot_worm", "sg_spot_coin"], "more": lambda root: {"eyes_spread": .12, "note_eyes": "sg.catch SPREAD: with more than .12 the head leaves the grass."}}} | {W.CODES[h]: {"links": [f"sg_hat_{h}"], "stands": True} for h in W.HATS}
TEXTURES = {"things": T.paint}
