"""The Coin shop: a stump for a counter, a mushroom roof on four crooked posts, and a frog who keeps the shop.

Built from the parts and textures of the claw machine, the small things and the hats. New is only the picture on the round sign.
Space: metres, +X is the front, +Z up, ground at Z = 0.
"""
from __future__ import annotations

import numpy as np

import alpha_claw as Cl
import alpha_things as Th
from alpha_claw import C, edged, on, sheet
from alpha_kit import TAU, lerp, move, noise, slot, smooth
from alpha_wear import P3
from sg_geometry import Mesh

DESK, ROOF = .74, 1.45                                                       # counter height, where the roof begins
BODY = np.array([1.06, 1.46, DESK / Cl.SILL])                                 # the stump of the claw machine, wider
ROOF_K = np.array([1.13, 1.27, .92])
HOLE, HEAD = np.array([-.170, 0.0]), np.array([-.190, 0.0, DESK - .020])
POSTS = ((.205, .655), (.205, -.655), (-.265, .590), (-.265, -.590))
SIGN_Z, SIGN_R = .400, .245
SIGN_X = float(Cl.low(np.array([0.0]), SIGN_Z / BODY[2])[0][0] * BODY[0])


def scaled(m, k, at=(0, 0, 0)):
    return Mesh(m.v * k + at, m.f, m.uv, m.m, m.part)


def roof(m):
    return scaled(Mesh(m.v - [0, 0, Cl.CAP_AT], m.f, m.uv, m.m, m.part), ROOF_K, (0, 0, ROOF))


def rim(a, z, grow=0.0):
    return Cl.low(a, Cl.SILL, grow) * [BODY[0], BODY[1], 0] + P3(0 * a, 0 * a, 0 * a + z)


def flat(name, ring, z, n):
    """A flat, upward piece. ring(a) -> x, y."""
    a = TAU * np.arange(n) / n
    p = ring(a)
    v = np.concatenate([p, [p.mean(0)]])
    v[:, 2] = z
    return C.solid(name, v, [(i, (i + 1) % n, n) for i in range(n)])


def little_home(lod, at, yaw):
    """The home as a model, 24 cm wide."""
    g = {"high": "medium", "medium": "low", "low": "lowest"}[lod]
    n = {"high": 26, "medium": 12, "low": 6}[lod]
    stem = scaled(sheet("stem", lod, {"high": 5, "medium": 2, "low": 1}[lod], n, 1), np.array([.215, .215, .165]))
    out = [slot(edged(stem, lod, .0013), 1)]
    for m in Cl.cap(g):
        out.append(scaled(Mesh(m.v - [0, 0, Cl.CAP_AT], m.f, m.uv, m.m, m.part), np.array([.215, .215, .185]), (0, 0, .118)))
    if lod != "low":
        x = .405 * .215 + .0015
        for y, r, inner in ((-.043, .025, "brass"), (.036, .034, "wood")):
            z = .060 if r < .03 else .046
            ring = lambda a, k, y=y, r=r, z=z: P3(0 * a + x, y + r * k * np.cos(a), z + r * k * np.sin(a))  # noqa: E731
            a = TAU * np.arange(12) / 12
            v = np.concatenate([ring(a, 1), [[x, y, z]]])
            out.append(slot(C.solid(inner, v, [(i, (i + 1) % 12, 12) for i in range(12)]), 1))
            out.append(slot(edged(C.tube("wood2", lambda s, ring=ring: ring(TAU * s, 1.05), .0045, 6, lod, 18, loop=True), lod, .0009), 1))
        out.append(slot(C.ball("cream", (x + .003, .018, .045), (.004, .004, .004), rows=3, n=6, lod=lod), 1))
    from alpha_kit import turn
    return [move(m, turn("z", yaw), at) for m in out]


def goods(lod):
    z = DESK + .004
    if lod == "low":                                                             # small and far away: only colours and outlines
        jar = on(Th.jar("cricket")("lowest"), (.165, -.225, z), 0, .92)
        jar.m = [4 if i == 1 else 2 for i in jar.m]
        home = [scaled(Mesh(m.v - [0, 0, Cl.CAP_AT], m.f, m.uv, m.m, m.part), np.array([.215, .215, .185]), (.05, -.445, z + .118)) for m in Cl.cap("lowest")]
        a = TAU * np.arange(5) / 5
        v = np.concatenate([P3(.05 + .095 * np.cos(a), -.445 + .105 * np.sin(a), 0 * a + q) for q in (z, z + .13)])
        home.append(slot(C.solid("cream", v, [e for i in range(5) for e in ((i, (i + 1) % 5, 5 + (i + 1) % 5), (i, 5 + (i + 1) % 5, 5 + i))]), 1))
        return [jar, on(Th.soup("lowest"), (.235, .035, z), 20, .80, face=2), on(Th.gift("strawberry")("lowest"), (.170, .285, z), -10, .80, face=3), on(Th.gift("wizard")("lowest"), (-.060, .470, z), -16, .92, face=3)] + home
    g, fine = ("high", "high") if lod == "high" else ("low", "low")
    jar = on(Th.jar("cricket")(fine), (.165, -.225, z), 8, .92)
    jar.m = [4 if i == 1 else 2 for i in jar.m]
    out = [jar, on(Th.soup(fine), (.235, .035, z), 20, .80, face=2), on(Th.gift("strawberry")(g), (.170, .285, z), -10, .80, face=3)]
    out.append(on(Th.gift("wizard")(g), (-.060, .470, z), -16, .92, face=3))
    if lod == "high":
        out.append(on(Th.cricket(lod), (.285, -.115, z), 28, .62, face=2))
    return out + little_home(lod, np.array([.050, -.445, z]), 10)


def sign(lod):
    """Round, with its own face: the words can change without a new mesh."""
    n = {"high": 40, "medium": 20, "low": 10, "lowest": 6}[lod]
    a = TAU * np.arange(n) / n
    c, s = np.cos(a), np.sin(a)
    x = SIGN_X + (.050 if lod == "low" else .032)
    v = np.concatenate([P3(0 * a + x, SIGN_R * c, SIGN_Z + SIGN_R * s), [[x, 0, SIGN_Z]]])
    uv = [(float(.5 + .492 * p), float(.5 + .492 * q)) for p, q in zip(c, s)] + [(.5, .5)]
    f = [(i, (i + 1) % n, n) for i in range(n)]
    out = [Mesh(v, f, [[uv[i] for i in q] for q in f], [5] * n, ["sign"] * n)]
    if lod != "lowest":
        out.append(slot(edged(C.tube("wood2", lambda s: P3(0 * s + SIGN_X + (.036 if lod == "low" else .018), (SIGN_R + .006) * np.cos(TAU * s), SIGN_Z + (SIGN_R + .006) * np.sin(TAU * s)), .021, 8, lod, 40, loop=True), lod, .0021), 1))
    return out


def stall(lod):
    if lod == "lowest":
        a = TAU * np.arange(6) / 6 + TAU / 12
        x, y = np.cos(a), np.sin(a)
        out = [roof(m) for m in Cl.cap("lowest")]
        v = np.concatenate([P3(x * .49, y * .80, 0 * a), P3(x * .43, y * .76, 0 * a + DESK), [[0, 0, DESK]]])
        out.append(slot(C.solid("stem" if "stem" not in C.areas else "cream", v, [q for i in range(6) for q in ((i, (i + 1) % 6, 6 + (i + 1) % 6), (i, 6 + (i + 1) % 6, 6 + i), (6 + i, 6 + (i + 1) % 6, 12))]), 1))
        for s in (1, -1):
            p = np.array([(.0, .60 * s - .035, DESK), (.0, .60 * s + .035, DESK), (.0, .60 * s, ROOF + .05)])
            out.append(slot(C.solid("wood", p, [(0, 1, 2), (2, 1, 0)]), 1))
        out.append(slot(Th.gem("soup", (.10, -.25, DESK + .07), (.07, .12, .07)), 2))
        hat = Th.gift("strawberry")("lowest")[0]
        out.append(slot(Mesh(Th.gem("red", (.10, .32, DESK + .06), (.09, .14, .08)).v, Th.gem("red", (0, 0, 0), (1, 1, 1)).f, [[hat.uv[0][0]] * 3] * 8, [3] * 8, ["hat"] * 8), 3))
        out.append(slot(C.solid("cream", np.array([(.18, -.30, DESK), (.18, -.20, DESK), (.18, -.25, DESK + .12)]), [(0, 1, 2)]), 4))
        return out + sign(lod)
    out = [roof(m) for m in Cl.cap(lod)]
    k = {"high": 64, "medium": 24, "low": 10}[lod]
    n = {"high": 44, "medium": 24, "low": 12}[lod]
    gills = C.mesh("gills", 1, n)
    if gills.normals()[:, 2].sum() > 0:
        gills = C.mesh("gills", 1, n, flip=True)
    parts = [edged(scaled(sheet("stem", lod, {"high": 9, "medium": 3, "low": 2}[lod], k, 1), BODY), lod, .0026, "medium"), roof(gills), roof(Cl.disc("cream", Cl.up, Cl.TOP - .006, n, True))]
    parts.append(flat("cream", lambda a: rim(a, 0, -.004), DESK, k))
    if lod == "high":                                                             # year rings of the stump
        for i, q in enumerate((.90, .74, .57)):
            m = 48
            a = TAU * np.arange(m) / m
            p = rim(a, DESK + .0015) * [q, q, 1] * (1 + .012 * np.sin(5 * a + i))[:, None] ** [1, 1, 0]
            w = p * [1 - .014 / q, 1 - .009 / q, 1]
            v = np.concatenate([p, w])
            parts.append(C.solid("stem" if "stem" not in C.areas else "wood", v, [e for j in range(m) for e in ((j, (j + 1) % m, m + (j + 1) % m), (j, m + (j + 1) % m, m + j))]))
    parts.append(edged(C.tube("wood", lambda s: rim(TAU * s, DESK - .010, .004), .027, 8, lod, 48, loop=True), lod, .0022))
    hole = lambda a, q=1.0: P3(HOLE[0] + .186 * q * np.cos(a), HOLE[1] + .216 * q * np.sin(a), 0 * a + DESK + .008)  # noqa: E731
    parts.append(flat("dark", hole, DESK + .004, {"high": 32, "medium": 16, "low": 8}[lod]))
    parts.append(edged(C.tube("moss", lambda s: hole(TAU * s, 1.03) * (1 + .010 * np.sin(TAU * 7 * s))[:, None] ** [1, 1, 0], lambda s: .019 + .003 * np.sin(TAU * 5 * s), 7, lod, 34, loop=True), lod, .0018))
    for i, (x, y) in enumerate(POSTS):
        if lod == "low" and x < 0:
            continue
        b, t = np.array([x, y, DESK - .03]), np.array([x * .86, y * .84, ROOF - .015])
        side = np.array([.6 * (-1) ** i, 1.0 if y > 0 else -1.0, 0])
        parts.append(edged(C.tube("wood", lambda s, b=b, t=t, side=side, i=i: b + (t - b) * s[:, None] + side * (.013 * np.sin(5.5 * s + i) * np.sin(np.pi * s))[:, None], lambda s, i=i: .024 + .003 * np.cos(9 * s + i), 9 if lod != "low" else 6, lod, 10), lod, .0022))
    b, e = np.array([.205, -.575, ROOF - .105]), np.array([.205, .575, ROOF - .105])      # little flags under the roof
    line = lambda s: b + (e - b) * np.asarray(s)[..., None] - P3(0 * np.asarray(s), 0 * np.asarray(s), .075 * np.sin(np.pi * np.asarray(s)))  # noqa: E731
    if lod != "low":
        parts.append(C.tube("cord", line, .0036, 5, lod, 18))
    for i, s in enumerate(np.linspace(.08, .92, 9 if lod != "low" else 5)):
        c, w, h = line(np.array([s]))[0], .036 if lod != "low" else .055, .070
        v = np.array([(.004, -w, 0), (.004, w, 0), (.004, 0, -h), (-.004, -w, 0), (-.004, w, 0), (-.004, 0, -h)]) + c
        parts.append(edged(C.solid(("pink", "leaf2", "brass")[i % 3], v, [(1, 0, 2), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)], True), lod, .0013))
    if lod != "low":
        rng = np.random.default_rng(9)
        for a in (.62, 1.1, 1.55, 2.1, 2.7, 3.3, 3.9, 4.6, 5.1, 5.6):
            s = rng.uniform(.035, .060)
            p = Cl.low(np.array([a]), 0.0, .012)[0] * BODY
            parts.append(edged(C.ball("moss" if rng.random() < .5 else "moss2", p + [0, 0, s * .25], (s, s * 1.15, s * .75), rows=5, n=10, lod=lod), lod, .0018))
        for y, h, q in ((-.600, .135, 1.0), (-.660, .082, .72)):
            p = np.array([.360, y, 0])
            parts.append(edged(C.tube("cream", [p, p + [.004, -.004, h * .5], p + [0, 0, h]], lambda s, q=q: (.021 - .006 * s) * q, 8, lod, 3), lod, .0014))
            parts.append(edged(C.ball("red", p + [0, 0, h], (.052 * q, .052 * q, .036 * q), rows=6, n=14, lod=lod), lod, .0015))
            for a in (.2, 1.6, 2.9, 4.4, -.5):
                w = np.array([np.cos(a) * .72, np.sin(a) * .72, .69])
                parts.append(C.ball("wart", p + [0, 0, h] + w * [.052 * q, .052 * q, .036 * q], (.0095 * q, .0095 * q, .003 * q), w, 3, 7, lod))
    return out + [slot(m, 1) for m in parts] + sign(lod) + goods(lod)


def keeper(lod):
    return [move(m, np.eye(3), HEAD) for m in Th.spot_eyes(lod)]


def physics():
    g = TAU * np.arange(8) / 8 + TAU / 16
    v, f = [], []
    for z0, z1, r0, r1 in ((0, DESK, (.47, .78), (.43, .74)), (ROOF - .03, 1.86, (.66, .80), (.38, .46))):
        n = len(v)
        v.extend([(r[0] * np.cos(a), r[1] * np.sin(a), z) for z, r in ((z0, r0), (z1, r1)) for a in g])
        f.extend([(n + i, n + (i + 1) % 8, n + 8 + (i + 1) % 8, n + 8 + i) for i in range(8)])
        f.extend([tuple(n + i for i in range(8))[::-1], tuple(n + 8 + i for i in range(8))])
    return Mesh(np.array(v), f, [[(0, 0)] * len(q) for q in f], [0] * len(f), ["physics"] * len(f))


def paint_sign():
    from PIL import Image, ImageDraw, ImageFont
    n = 1024
    y, x = (q.ravel() for q in np.meshgrid(1 - (np.arange(n) + .5) / n * 2, (np.arange(n) + .5) / n * 2 - 1, indexing="ij"))
    p = P3(x, y, 0 * x)
    c = lerp("#e9c58c", "#f8e2b6", .5 + .5 * noise(p * [1.2, 9, 1], 1.0))
    c = lerp(c, "#c4955a", (np.abs((y * 2.2) % 1 - .5) > .490) * .5)
    r = np.hypot(x, y)
    c = lerp(c, "#b88650", .6 * smooth(.88, 1.0, r))
    u, v = x / .43, (y - .36) / .43                                                  # the leaf coin, drawn like the real one
    q = np.hypot(u, v)
    for s in (1, -1):                                                                # two leaves on top
        d = np.array([.75 * s, .66])
        lx, ly = (u - .27 * s) * d[0] + (v - 1.20) * d[1], -(u - .27 * s) * d[1] + (v - 1.20) * d[0]
        for grow, col in ((.05, "#5a3a20"), (0, "#7ea23e" if s > 0 else "#a3bd55")):
            c = lerp(c, col, 1 - smooth(.95, 1.05, np.hypot(lx / (.30 + grow), ly / (.155 + grow))))
    face = Th.coin_colour(None, np.clip((v / .90 + 1) / 2, 0, 1), np.clip((u / .90 + 1) / 2, 0, 1) * TAU)
    c = lerp(c, "#5a3a20", 1 - smooth(1.03, 1.05, q))
    c = lerp(c, lerp("#ffd35f", "#d9952c", np.clip(.5 - .5 * v, 0, 1)), 1 - smooth(.985, 1.0, q))
    w = (1 - smooth(.87, .89, q))[:, None]
    c = c * (1 - w) + face * w
    img = Image.fromarray((np.clip(c, 0, 1).reshape(n, n, 3) * 255 + .5).astype(np.uint8))
    d = ImageDraw.Draw(img)
    bold = lambda s: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", s)  # noqa: E731
    d.text((512, 640), "Coin shop", font=bold(150), fill=(90, 54, 30), anchor="mm")
    d.text((512, 770), "Your first home", font=bold(78), fill=(94, 122, 42), anchor="mm")
    d.text((512, 858), "is free", font=bold(78), fill=(94, 122, 42), anchor="mm")
    return img.resize((512, 512), Image.LANCZOS)


def _more(root):
    q = lambda p: [round(float(x), 5) for x in np.array(p) - root]  # noqa: E731
    return {"sign": "Face 5 of the root. The words are in shop_sign.png. No prices on it.", "counter_top": q([.20, 0, DESK]),
            "keeper": {"built": "looking out", "hidden_z_drop": .30, "note": "sg_shop_keeper sits in the hollow of the stump. Moved down by hidden_z_drop he is gone inside; half of it leaves the eyes over the moss."},
            "side_by_side": {"note": "Distance between the middles, all facing the same way, for a comfortable row.", "frog_spot_to_claw_machine": 1.45, "claw_machine_to_shop": 1.75}}


LINKS = {
    "sg_shop": {"build": stall, "faces": ["cap", "body", "goods", "hats", "glass", "sign"], "physics": physics,
                "looks": [{"texture": "home_cap"}, {"texture": "claw"}, {"texture": "things"}, {"texture": "wear"}, Th.GLASS, {"texture": "shop_sign"}]},
    "sg_shop_keeper": {"build": keeper, "faces": ["eyes", "head"], "looks": Th.LINKS["sg_spot_eyes"]["looks"]},
}
OBJECTS = {"coin_shop": {"links": ["sg_shop", "sg_shop_keeper"], "more": _more}}
TEXTURES = {"shop_sign": paint_sign}
