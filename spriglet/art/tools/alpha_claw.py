"""The claw machine: a mushroom with a glass front, gifts inside, a frog's hand for a claw and a big red button.

Space: metres, +X is the front, +Z up, ground at Z = 0. The player stands in front, so +Y is on the player's right.
"""
from __future__ import annotations

import numpy as np

import alpha_home as Hm
import alpha_things as Th
import alpha_wear as Wr
from alpha_kit import TAU, Atlas, axes, count, lerp, move, noise, slot, smooth, turn, unit, weld
from alpha_wear import P3
from sg_geometry import Mesh

C = Atlas("claw", 1024)
for _n, _c in {"ink": "#5a3a20", "wart": "#fdf0d6", "wood": "#b98049", "wood2": "#8f5b2f", "wood_in": "#7a4c28", "moss": "#93a545", "moss2": "#a9ba55", "brass": "#e6b44e", "red": "#d9402f", "dark": "#4a2c1a",
               "green": "#b9c44e", "pad": "#ff9a72", "cord": "#fff3d6", "leaf": "#7ea23e", "leaf2": "#a3bd55", "cream": "#f6e3bf", "stem": "#f3dfba", "pink": "#e9788a"}.items():
    C.swatch(_n, _c, *((1, 1) if _n == "ink" else (.76, 1.05)))
SILL, TOP, RX, RY, UX, UY, E = .66, 1.31, .405, .490, .365, .450, .74                # lower body, upper part, how boxy the outline is
OPEN = np.radians(78)                                                                 # the glass goes from -78 to 78 degrees
RAIL_X, RAIL_Y, DROP = .055, .235, .33
KN = np.array([(0, 1.13), (.05, 1.08), (.16, 1.015), (.35, 1.0), (.55, .985), (SILL, 1.0)])


def edged(mesh, lod, width, last="high"):
    return C.inked(mesh, lod, width, last)


def round_box(a, x, y):
    c, s = np.cos(a), np.sin(a)
    return x * np.sign(c) * np.abs(c) ** E, y * np.sign(s) * np.abs(s) ** E


def low(a, z, grow=0.0):
    k = np.interp(z, *KN.T) * (1 + .055 * np.maximum(0, np.cos(6 * a + .7)) * (1 - smooth(0, .15, z)))
    x, y = round_box(a, RX * k + grow, RY * k + grow)
    return P3(x, y, np.broadcast_to(z, np.shape(x)))


def up(a, z, grow=0.0):
    x, y = round_box(a, UX + grow, UY + grow)
    return P3(x, y, np.broadcast_to(z, np.shape(x)))


def front(y, z, out=0.0):
    """Point on the front of the lower body, its outward normal, and the frame (right for the player, up, out)."""
    k = np.interp(z, *KN.T)
    a = np.arcsin(np.sign(y) * (abs(y) / (RY * k)) ** (1 / E))
    p = low(np.array([a]), z)[0]
    d = low(np.array([a + .02]), z)[0] - low(np.array([a - .02]), z)[0]
    r = unit(np.array([d[0], d[1], 0]))
    n = np.array([r[1], -r[0], 0])
    return p + n * out, np.stack([r, [0, 0, 1.0], n], -1)


def stem_colour(p, t, a):
    c = lerp("#efd9b2", "#fbeed2", .5 + .5 * noise(P3(np.cos(a) * 3, np.sin(a) * 3, t * .6), 2.4))
    c = lerp(c, "#d9b98a", .45 * smooth(.15, .7, noise(P3(np.cos(a) * 9, np.sin(a) * 9, t * .8), 2.2, 1)))
    c = lerp(c, "#b9b060", .70 * (1 - smooth(.02, .20 + .05 * np.sin(5 * a), t)))
    return lerp(c, "#cfa873", .5 * smooth(.92, 1, t))


C.area("stem", 1024, 256, lambda t, a: low(a, t * SILL), stem_colour)
C.area("back", 512, 192, lambda t, a: up(OPEN + a / TAU * (TAU - 2 * OPEN), SILL + t * (TOP - SILL)), lambda p, t, a: lerp(stem_colour(p, .5 + 0 * t, a), "#d9b98a", .5 * smooth(.8, 1, t)))


def inner_colour(p, t, a):
    """Soft evening green with little pale hearts and dots, so the gifts stand out."""
    c = lerp("#b9cf9a", "#dbe6bb", smooth(0, 1, t))
    u, v = a / TAU * 16, t * 6
    i = np.floor(v)
    x, y = (u + .5 * (i % 2)) % 1 - .5, v % 1 - .5
    c = lerp(c, "#f4f3d2", (1 - smooth(.10, .13, np.hypot(x, y))) * .9)
    return c * (1 + .02 * noise(p, 30))[:, None]


C.area("inner", 512, 192, lambda t, a: up(OPEN + a / TAU * (TAU - 2 * OPEN), SILL + t * (TOP - SILL), -.030), inner_colour)
CAPS = np.array([.70, .665, 1.03])
CAP_AT = TOP + .055


def under_point(t, a):
    q = Hm.cap_point(np.zeros_like(a), a) * CAPS + [0, 0, CAP_AT]
    w = up(a, TOP - .005, -.01)
    return w + (q * [.988, .988, 1] - w) * np.asarray(t)[..., None]


C.area("gills", 1024, 64, under_point, lambda p, t, a: lerp(lerp("#e2c393", "#fdf1d8", .5 + .5 * np.sin(a * 84)), "#c9a06a", .55 * (1 - smooth(0, .5, t))))


def sheet(name, lod, rows, cols, outward, wrap=True):
    m = C.mesh(name, rows, cols if wrap else np.linspace(0, TAU, cols + 1), wrap=wrap)
    side = (m.normals()[:, :2] * m.v[:, :2]).sum()
    return m if side * outward > 0 else C.mesh(name, rows, cols if wrap else np.linspace(0, TAU, cols + 1), wrap=wrap, flip=True)


def port(m, src, dst):
    """The same swatches, read from another atlas."""
    names = {tuple(round(float(e), 5) for e in src.uv(n, np.pi, .5)): n for n in ("ink", "wart")}
    keys = np.array(list(names))
    out = []
    for q in m.uv:
        c = np.mean(q, 0)
        n = names[tuple(keys[np.argmin(((keys - c) ** 2).sum(1))])]
        d = np.array(dst.uv(n, np.pi, .5), float) - np.array(src.uv(n, np.pi, .5), float)
        out.append([tuple(float(e) for e in np.array(w) + d) for w in q])
    return Mesh(m.v, m.f, out, m.m, m.part)


def cap(lod):
    out = []
    for m in Hm.cap(lod):
        v = (m.v - [0, 0, Hm.CAP_Z]) @ turn("y", Hm.CAP_TILT) * CAPS + [0, 0, CAP_AT]
        m = Mesh(v, m.f, m.uv, m.m, m.part)
        out.append(port(m, Hm.H, C) if set(m.m) == {1} else m)
    return out


def loop(fn, z, r, lod, grow=0.0, name="wood", n=40):
    return edged(C.tube(name, lambda s: fn(TAU * s, np.full(np.shape(s), z), grow), r, 8, lod, n, loop=True), lod, .0022)


def disc(name, fn, z, n, down=False, grow=0.0):
    a = TAU * np.arange(n) / n
    v = np.concatenate([fn(a, np.full(n, z), grow), [[0, 0, z]]])
    f = [(i, (i + 1) % n, n) for i in range(n)]
    return C.solid(name, v, [q[::-1] for q in f] if down else f)


# --- gifts ------------------------------------------------------------------------------------------

def on(m, at, yaw=0, k=1.0, lean=(0, 0), face=None):
    """Stand a piece on its lowest point, then lean and turn it."""
    m = Mesh.join(m) if isinstance(m, list) else m
    v = m.v @ (turn("z", yaw) @ turn("y", lean[0]) @ turn("x", lean[1])).T * k
    v = v - [0, 0, v[:, 2].min()] + at
    return Mesh(v, m.f, m.uv, [m.m[i] if face is None else face for i in range(len(m.f))], m.part)


HATS_IN = (("strawberry", (.10, -.255), 14, .78, (4, 0), 0), ("wizard", (-.125, -.130), -12, .80, (0, 0), .0), ("garden", (-.150, .185), 6, .80, (32, -8), .02), ("ducky", (.150, .265), -16, .72, (0, 0), 0),
           ("sheriff", (-.02, .06), 24, .62, (8, 6), 0), ("propeller", (-.150, -.350), 20, .66, (0, 0), 0))


def gifts(lod):
    g = {"high": "medium", "medium": "low", "low": "lowest", "lowest": "lowest"}[lod]
    z = SILL + .030
    if lod == "lowest":
        return [slot(Th.gem("red", (.40, .15, z + .07), (.05, .13, .07)), 2), on(Th.gift("strawberry")("lowest"), (.34, -.16, z), 0, .85, face=3)]
    out = [on(Th.gift(n)(g), (x, y, z + dz), yaw, k, lean, 3) for n, (x, y), yaw, k, lean, dz in HATS_IN]
    fine = "high" if lod == "high" else g
    out.append(on(Th.soup(fine), (.205, .035, z), 25, .86, face=2))
    if lod != "low":
        out.append(on(Th.cricket(fine), (.235, -.120, z), 24, .95, face=2))
        out.append(on(Th.worm(fine), (.245, .165, z), 12, .72, face=2))
        out.append(on(Th.moth(fine), (.02, .345, z + .01), 10, .85, face=2))
    return out


# --- cabinet ----------------------------------------------------------------------------------------

SIGN = (-.135, .505, .40, .200)                                                        # y, z, width, height
HATCH = (-.115, .225)
BUTTON = (.285, .500)
SLOT = (.265, .275)


def lathe_at(name, prof, n, p, m):
    return move(Hm_lathe(name, prof, n), m, p)


def Hm_lathe(name, prof, n):
    g = TAU * np.arange(n) / n
    v = np.concatenate([P3(r * np.cos(g), r * np.sin(g), np.full(n, z)) for r, z in prof])
    return weld(C.solid(name, v, [q for j in range(len(prof) - 1) for i in range(n) for q in ((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n), (j * n + i, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))]))


def board(lod):
    """The wooden sign. Its own face, so the words can be changed without a new mesh."""
    p, m = front(SIGN[0], SIGN[1], .030)
    w, h = SIGN[2] / 2, SIGN[3] / 2
    v = p + np.array([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)]) @ m.T
    face = Mesh(v, [(0, 1, 2), (0, 2, 3)], [[(.0, .0), (1.0, .0), (1.0, 1.0)], [(.0, .0), (1.0, 1.0), (.0, 1.0)]], [5, 5], ["sign"] * 2)
    out = [face]
    if lod in ("high", "medium"):
        g = np.array([(-w, -h), (w, -h), (w, h), (-w, h)]) * [1.035, 1.07]
        block = np.concatenate([np.c_[g, np.full(4, -.045)], np.c_[g, np.full(4, -.0015)]])
        q = [(4, 5, 6), (4, 6, 7)] + [e for i in range(4) for e in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i))]
        out.append(edged(C.solid("wood2", p + block @ m.T, q, True), lod, .0020))
        for x in (-1, 1):
            for y in (-1, 1):
                out.append(C.ball("brass", p + m @ [x * w * .955, y * h * .90, .001], (.007, .007, .004), m[:, 2], 3, 8, lod))
    return [m if m is face else slot(m, 1) for m in out]


def button(lod):
    p, m = front(*BUTTON, .040)
    tip = turn("y", 0)
    z = unit(m[:, 2] + [0, 0, .42])
    q = np.stack([m[:, 0], np.cross(z, m[:, 0]), z], -1) @ tip
    n = {"high": 28, "medium": 14, "low": 8}[lod]
    out = [edged(lathe_at("wood", [(.098, -.070), (.104, .018), (.094, .030), (.082, .030), (.080, .016)], n, p, q), lod, .0020),
           edged(lathe_at("red", [(.077, .012), (.079, .034), (.068, .056), (.040, .070), (.0005, .074)], n, p, q), lod, .0018)]
    if lod != "low":
        for r, a, s in ((0, 0, .017), (.048, .5, .013), (.050, 1.75, .011), (.047, 3.0, .013), (.052, 4.2, .011), (.047, 5.3, .013)):
            h = .074 - .0075 * (r / .040) ** 2 if r < .04 else .0635
            nn = unit(np.array([np.cos(a) * r * 9, np.sin(a) * r * 9, 1]))
            out.append(edged(C.ball("wart", p + q @ [r * np.cos(a), r * np.sin(a), h - .0015], (s, s, .0045), q @ nn, 4, 10, lod), lod, .0010, "high"))
    return out


def hatch(lod):
    """A dark hollow with a wooden tray in front of it. The prize lands in the tray."""
    p, m = front(*HATCH)
    n = {"high": 30, "medium": 16, "low": 9}[lod]
    a = TAU * np.arange(n) / n
    ring = lambda a, k, out: p + np.stack([.168 * k * np.cos(a), .118 * k * np.sin(a) + .018, np.broadcast_to(out, np.shape(a))], -1) @ m.T  # noqa: E731
    v = np.concatenate([ring(a, 1.0, .026), [p + m @ [0, .018, .010]]])
    out = [C.solid("dark", v, [(i, (i + 1) % n, n) for i in range(n)]), edged(C.tube("wood", lambda s: ring(TAU * s, 1.04, .024), .021, 8, lod, 34, loop=True), lod, .0020)]
    t = lathe_at("wood", [(.0005, 0), (.075, 0), (.104, .010), (.128, .034), (.122, .039)], n, (0, 0, 0), np.eye(3))
    ins = lathe_at("wood_in", [(.122, .039), (.098, .018), (.0005, .015)], n, (0, 0, 0), np.eye(3))
    for piece in (edged(t, lod, .0020), ins):
        out.append(move(Mesh(piece.v * [.92, 1.14, 1], piece.f, piece.uv, piece.m, piece.part), np.eye(3), TRAY - [0, 0, .016]))
    return out


_p, _m = front(*HATCH)
TRAY = np.array([_p[0] + .080, _p[1], .118])                                            # bottom of the tray, where a prize stands


def coin_slot(lod):
    p, m = front(*SLOT)
    n = {"high": 26, "medium": 14, "low": 8}[lod]
    out = [edged(lathe_at("brass", [(.066, -.03), (.066, .010), (.058, .016), (.0005, .016)], n, p, m), lod, .0018)]
    if lod != "low":
        out.append(C.solid("dark", p + np.array([(-.006, -.036, .0172), (.006, -.036, .0172), (.006, .036, .0172), (-.006, .036, .0172)]) @ m.T, [(0, 1, 2), (0, 2, 3)]))
    return out


def cabinet(lod):
    if lod == "lowest":
        a = TAU * np.arange(6) / 6 + TAU / 12
        out = [m for m in cap("lowest")]
        x, y = np.cos(a), np.sin(a)
        v = np.concatenate([P3(x * RX * 1.14, y * RY * 1.12, 0 * a), P3(x * UX * 1.08, y * UY * 1.08, 0 * a + TOP + .02)])
        out.append(slot(C.solid("cream", v, [q for i in range(6) for q in ((i, (i + 1) % 6, 6 + (i + 1) % 6), (i, 6 + (i + 1) % 6, 6 + i))]), 1))
        for name, x, face in (("moss2", .425, 1), ("cream", .50, 4)):                      # the window, and the glass before it
            g = np.array([(x, -.33, SILL), (x, .33, SILL), (x - .05, .33, TOP - .05), (x - .05, -.33, TOP - .05)])
            out.append(slot(C.solid(name, g, [(0, 1, 2), (0, 2, 3)]), face))
        p, _ = front(*BUTTON)
        out.append(slot(C.ball("red", p + [.03, 0, 0], (.05, .08, .08), lod="lowest"), 1))
        return out + board(lod) + gifts(lod)
    out = cap(lod)
    n = {"high": 64, "medium": 28, "low": 12}[lod]
    r = {"high": 9, "medium": 4, "low": 2}[lod]
    body = sheet("stem", lod, r, n, 1)
    parts = [edged(body, lod, .0026, "medium"), sheet("back", lod, 1, {"high": 30, "medium": 14, "low": 6}[lod], 1, False), sheet("inner", lod, 1, {"high": 30, "medium": 14, "low": 6}[lod], -1, False)]
    parts.append(disc("moss2", low, SILL + .022, n, grow=-.012))
    gills = C.mesh("gills", 1, {"high": 44, "medium": 24, "low": 12}[lod])
    if gills.normals()[:, 2].sum() > 0:
        gills = C.mesh("gills", 1, {"high": 44, "medium": 24, "low": 12}[lod], flip=True)
    parts += [gills, disc("cream", up, TOP - .006, n, True)]
    parts += [loop(low, SILL + .004, .027, lod), loop(up, TOP - .004, .024, lod, .004)]
    for s in (1, -1):                                                                   # posts where the glass begins
        b, t = up(np.array([OPEN * s]), SILL, -.012)[0], up(np.array([OPEN * s]), TOP, -.012)[0]
        parts.append(edged(C.tube("wood", lambda q, b=b, t=t: b + (t - b) * q[:, None] + P3(0 * q, .005 * np.sin(9 * q), 0 * q), lambda q: .026 + .003 * np.cos(q * TAU), 9, lod, 6), lod, .0022))
    for x in (-.030, .030):
        parts.append(edged(C.tube("brass", [(RAIL_X + x, -UY + .02, TOP - .045), (RAIL_X + x, UY - .02, TOP - .045)], .008, 7, lod, 1), lod, .0015, "high"))
    parts += button(lod) + hatch(lod) + coin_slot(lod)
    if lod != "low":
        rng = np.random.default_rng(4)
        for a in (.95, 1.35, 1.9, 2.5, 3.0, 3.6, 4.1, 4.6, 5.05, 5.45):
            s = rng.uniform(.035, .062)
            parts.append(edged(C.ball("moss" if rng.random() < .5 else "moss2", low(np.array([a]), 0.0, .012)[0] + [0, 0, s * .25], (s, s * 1.15, s * .75), rows=5, n=10, lod=lod), lod, .0018, "high"))
        for y, z0, h, k in ((.415, 0, .13, 1.0), (.470, 0, .080, .72)):                   # two small friends beside the machine
            q = np.array([.300, y, 0])
            parts.append(edged(C.tube("cream", [q, q + [.004, .004, h * .5], q + [0, 0, h]], lambda s, k=k: (.021 - .006 * s) * k, 8, lod, 3), lod, .0014))
            parts.append(edged(C.ball("red", q + [0, 0, h], (.052 * k, .052 * k, .036 * k), rows=6, n=14, lod=lod), lod, .0015))
            for a in (.2, 1.6, 2.9, 4.4, -.5):
                w = np.array([np.cos(a) * .72, np.sin(a) * .72, .69])
                parts.append(C.ball("wart", q + [0, 0, h] + w * [.052 * k, .052 * k, .036 * k], (.0095 * k, .0095 * k, .003 * k), w, 3, 7, lod))
    out += [slot(m, 1) for m in parts] + board(lod)
    k = {"high": 20, "medium": 10, "low": 5}[lod]
    a = np.linspace(-OPEN, OPEN, k + 1)
    v = np.concatenate([up(a, np.full(k + 1, SILL + .01), -.006), up(a, np.full(k + 1, TOP - .01), -.006)])
    out.append(slot(C.solid("cream", v, [q for i in range(k) for q in ((i, i + 1, k + 2 + i), (i, k + 2 + i, k + 1 + i))]), 4))
    return out + gifts(lod)


# --- claw -------------------------------------------------------------------------------------------------

HAND_Z = TOP - .118                                                                    # middle of the palm at rest


def claw(lod):
    """A frog's hand on a cord: soft palm, three fingers with round pads, a leaf collar. The cord reaches up into the cap."""
    c = np.array([RAIL_X, 0, HAND_Z])
    if lod == "lowest":
        cord = c + np.array([(0, -.006, .03), (0, .006, .03), (0, 0, .03 + DROP + .06)])
        return [C.solid("cord", cord, [(0, 1, 2), (2, 1, 0)]), C.ball("green", c + [0, 0, -.03], (.075, .075, .085), lod="lowest")]
    out = [C.tube("cord", [c + [0, 0, .03], c + [0, 0, .03 + DROP + .06]], .0055, 6, lod, 1), edged(C.ball("green", c, (.056, .056, .040), rows=8, n=18, lod=lod), lod, .0018)]
    out.append(edged(C.ball("brass", c + [0, 0, .044], (.018, .018, .014), rows=5, n=12, lod=lod), lod, .0014, "high"))
    for i in range(4):
        a = 1.55 + 1.06 * i                                                             # none in front, it would hang over the eyes
        d = unit(np.array([np.cos(a), np.sin(a), -.18]))
        z = unit(np.array([np.cos(a) * .25, np.sin(a) * .25, 1]) - d * (np.array([np.cos(a) * .25, np.sin(a) * .25, 1]) @ d))
        if lod != "low":
            out.append(edged(C.ball("leaf" if i % 2 else "leaf2", c + [0, 0, .038] + d * .034, (.036, .018, .005), rows=4, n=10, lod=lod, m=np.stack([d, np.cross(z, d), z], -1)), lod, .0013, "high"))
    for i in range(3):
        a = TAU * i / 3 + TAU / 6
        e = np.array([np.cos(a), np.sin(a), 0])
        at = lambda r, z, e=e: c + e * r + [0, 0, z]  # noqa: E731
        q = np.linspace(0, 1, 9)
        r = np.interp(q, [0, .3, .6, 1], [.034, .078, .086, .052])
        z = np.interp(q, [0, .3, .6, 1], [-.010, -.036, -.075, -.118])
        r, z = (np.convolve(np.pad(w, 1, "edge"), [.25, .5, .25], "valid") for w in (r, z))
        out.append(edged(C.tube("green", np.array([at(x, y) for x, y in zip(r, z)]), lambda s: .0165 - .0035 * s, 9, lod, 9), lod, .0016))
        out.append(edged(C.ball("pad", at(.050, -.124), (.0205, .0205, .0190), rows=6, n=12, lod=lod), lod, .0016))
    for s in (1, -1):                                                                    # it is a little frog itself: two eyes and a smile
        out.append(edged(C.ball("green", c + [.030, .027 * s, .030], (.0195, .0195, .0195), rows=6, n=12, lod=lod), lod, .0014))
        if lod != "low":
            out.append(C.ball("dark", c + [.0405, .0285 * s, .0325], (.0115, .0125, .0130), (1, .25 * s, .1), 5, 10, lod))
        if lod == "high":
            out.append(C.ball("wart", c + [.0505, .0285 * s + .003, .0370], (.0025, .0038, .0040), (1, 0, 0), 3, 7))
            out.append(C.ball("pad", c + [.0475, .030 * s, .006], (.0040, .0075, .0050), (1, .5 * s, 0), 3, 8))
    if lod == "high":
        out.append(C.tube("dark", [c + [.0560, -.011, .003], c + [.0572, 0, -.002], c + [.0560, .011, .003]], .0014, 5, lod, 4))
    return out


# --- prize ----------------------------------------------------------------------------------------------------

PRIZE = .70
PRIZES = ("bug", "soup", *Wr.HATS)


def prize(lod):
    if lod == "lowest":                                                                   # one small gem each: from there it is a dot of colour
        far = [Th.gem("cricket", (0, 0, .03), (.05, .03, .03)), Th.gem("soup", (0, 0, .03), (.08, .08, .03))]
        for h in Wr.HATS:
            m = Th.gift(h)("lowest")[0]
            far.append(Mesh(far[0].v * [1.5, 2.4, 1.1], far[0].f, [[m.uv[0][0]] * 3] * len(far[0].f), far[0].m, far[0].part))
        return [move(slot(m, i), np.eye(3), TRAY) for i, m in enumerate(far)]
    out = [on(Th.cricket(lod), (0, 0, 0), 0, 1.0, face=0), on(Th.soup(lod), (0, 0, 0), 0, .85, face=1)]
    for i, h in enumerate(Wr.HATS):
        out.append(on(Th.gift(h)(lod), (0, 0, 0), 0, PRIZE, face=2 + i))
    return [move(m, np.eye(3), TRAY) for m in out]


# --- physics, words and places ------------------------------------------------------------------------------------

def physics():
    g = TAU * np.arange(8) / 8 + TAU / 16
    v, f = [], []
    for z0, z1, r0, r1 in ((0, TOP + .02, (RX * 1.12, RY * 1.12), (RX, RY)), (TOP + .03, 1.79, (.60, .64), (.36, .38))):
        n = len(v)
        v.extend([(r[0] * np.cos(a), r[1] * np.sin(a), z) for z, r in ((z0, r0), (z1, r1)) for a in g])
        f.extend([(n + i, n + (i + 1) % 8, n + 8 + (i + 1) % 8, n + 8 + i) for i in range(8)])
        f.extend([tuple(n + i for i in range(8))[::-1], tuple(n + 8 + i for i in range(8))])
    return Mesh(np.array(v), f, [[(0, 0)] * len(q) for q in f], [0] * len(f), ["physics"] * len(f))


def paint_sign():
    from PIL import Image, ImageDraw, ImageFont
    w, h = 1024, 512
    y, x = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w, indexing="ij")
    p = P3(x.ravel() * 2, y.ravel(), 0 * x.ravel())
    c = lerp("#e9c58c", "#f8e2b6", .5 + .5 * noise(p * [1.2, 14, 1], 1.0))
    c = lerp(c, "#c4955a", (np.abs((y.ravel() * 3) % 1 - .5) > .488) * .55)
    img = Image.fromarray((np.clip(c, 0, 1).reshape(h, w, 3) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    bold, plain = (lambda s, f=f: ImageFont.truetype(f"C:/Windows/Fonts/{f}.ttf", s) for f in ("segoeuib", "segoeui"))
    ink = (90, 54, 30)
    d.text((512, 62), "5 coins, 3 tries", font=bold(84), fill=ink, anchor="mm")
    for i, (a, b) in enumerate((("50%", "a bug"), ("15%", "worm soup"), ("33%", "strawberry or garden hat"), ("2%", "one of four special hats"))):
        d.text((228, 168 + 66 * i), a, font=bold(56), fill=(196, 62, 48), anchor="rm")
        d.text((256, 168 + 66 * i), b, font=plain(56), fill=ink, anchor="lm")
    d.text((512, 452), "Three misses? You still get a bug.", font=bold(46), fill=(94, 122, 42), anchor="mm")
    return img.resize((512, 256), Image.LANCZOS)


def _more(root):
    q = lambda p: [round(float(x), 5) for x in np.array(p) - root]  # noqa: E731
    lo = np.min([m.v.min(0) for m in claw("high")], 0)
    hi = np.max([m.v.max(0) for m in claw("high")], 0)
    mid = (lo + hi) / 2
    tip = HAND_Z - .143
    return {"note_places": "All relative to the root, for the middle of the link named. The player stands in front, at +X; +Y is on the right.",
            "claw": {"rail_left": q([mid[0], -RAIL_Y, mid[2]]), "rail_right": q([mid[0], RAIL_Y, mid[2]]), "lowest_z": round(float(mid[2] - DROP - root[2]), 5), "drop": DROP, "gifts_at": [.22, .57, .95], "note_gifts": "Wizard hat, soup and ducky hat, as parts of the way from rail_left (0) to rail_right (1).", "finger_tips_below_middle": round(float(mid[2] - tip), 5)},
            "prize": {"in_the_tray": "the offset of sg_prize", "under_the_claw": [0.0, 0.0, round(float(tip - mid[2] - .035), 5)], "note": "under_the_claw = middle of sg_prize from the middle of sg_claw, while the claw carries it. In the machine it hides behind nothing, so show it only then.", "size": "built size", "faces": list(PRIZES)},
            "sign": "Face 5 of the root. The words are in claw_sign.png.", "tray_bottom": q(TRAY)}


PRIZE_LOOK = [{"texture": "things"}] * 2 + [{"texture": "wear"}] * 6
LINKS = {
    "sg_claw_machine": {"build": cabinet, "faces": ["cap", "body", "gifts", "gift_hats", "glass", "sign"], "physics": physics,
                        "looks": [{"texture": "home_cap"}, {"texture": "claw"}, {"texture": "things"}, {"texture": "wear"}, Th.GLASS | {"alpha": .08, "transparency_percent": 92}, {"texture": "claw_sign"}]},
    "sg_claw": {"build": claw, "faces": ["claw"], "looks": [{"texture": "claw"}]},
    "sg_prize": {"build": prize, "faces": list(PRIZES), "looks": PRIZE_LOOK},
}
OBJECTS = {"claw_machine": {"links": ["sg_claw_machine", "sg_claw", "sg_prize"], "more": _more}}
TEXTURES = {"claw": C.paint, "claw_sign": paint_sign}
