"""The mushroom home for Second Life, with places for two grown-up frogs side by side. Low-poly, own LODs.

Home space: metres, +X is the front, +Z up, ground at Z = 0. Look: the approved render_mushroom_home.py, wider, with a round window beside the door.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from alpha_kit import TAU, Atlas, axes, count, lerp, move, noise, rgb, slot, smooth, turn, unit, weld
from alpha_wear import P3
from sg_geometry import Mesh

RX, RY, TALL = .50, .645, .80                                   # stem: half depth, half width, height
FLOOR, WALL = .050, .055
KNOTS = np.array([(0, 1.02), (.05, 1.06), (.25, 1.04), (.46, .985), (.62, .88), (.80, .76)])
CAP_X, CAP_Y, CAP_H, CAP_Z, CAP_TILT = .92, 1.03, .43, .735, -7
PLACES = {"door": ((.070, .245, FLOOR), 5.0), "window": ((.070, -.245, FLOOR), -5.0)}          # floor point, yaw
FRONT = ((1.02, .34, 0.0), 0.0)
FRONT_WINDOW = ((1.08, -.36, 0.0), 0.0)                         # for the one who lives behind the window, clear of the bowl
H = Atlas("home", 1024)
CAP = Atlas("home_cap", 1024)
for _n, _c in {"ink": "#5a3a20", "lip": "#d9b98a", "iron": "#4b423c", "brass": "#e0ab48", "stone": "#c3b89f", "stone2": "#aba08a", "moss": "#93a545", "wart": "#fdf0d6", "glow": "#ffdc7d",
               "wood": "#b07a45", "wood2": "#96632f", "bowl": "#c98d55", "bowl_in": "#8d5a2f", "worm": "#f0a0a0", "bug": "#a9773a", "bug2": "#8f9a45", "leaf": "#7ea23e",
               "white": "#fff6e2", "heart": "#f2b53c"}.items():
    H.swatch(_n, _c, *((1, 1) if _n in ("ink", "glow") else (.76, 1.05)))


# --- walls -------------------------------------------------------------------------------------------

def ellipse(a, k, grow=0.0):
    return (RX * k + grow) * np.cos(a), (RY * k + grow) * np.sin(a)


class Opening:
    """A round hole in the wall. Around it the wall is flat, so the rim and the door lie flat too."""

    def __init__(self, side, y, half, zc, high, crooked):
        k = np.interp(zc, *KNOTS.T)
        self.side, self.half, self.zc, self.high, self.crooked = side, half, zc, high, crooked
        ends = []
        for q in (y - half * .94, y + half * .94):
            ends.append(np.array([RX * k * np.sqrt(1 - (q / (RY * k)) ** 2), q]))
        self.t = unit(ends[1] - ends[0])                            # along the wall, toward +Y
        self.n = np.array([self.t[1], -self.t[0]])
        self.c = (ends[0] + ends[1]) / 2 + self.n * .008

    def edge(self, phi, grow=0.0):
        """Outline (along the wall, up): a soft, slightly crooked hollow."""
        c, s = np.cos(phi), np.sin(phi)
        k = 1 + self.crooked * (.028 * np.sin(2 * phi + .6) + .020 * np.sin(3 * phi + 2))
        e = .88
        return (self.half * k + grow) * np.sign(c) * np.abs(c) ** e, self.zc + (self.high * k + grow) * np.sign(s) * np.abs(s) ** e

    def at(self, s, z, out=0.0):
        s, z = np.broadcast_arrays(np.asarray(s, float), np.asarray(z, float))
        p = self.c + s[..., None] * self.t + np.asarray(out)[..., None] * self.n
        return np.concatenate([p, z[..., None]], -1)

    def flat(self, p, back):
        """Pull wall points near the hole into its plane."""
        d = p[:, :2] - self.c
        s, n = d @ self.t, d @ self.n
        q = np.hypot(s / self.half, (p[:, 2] - self.zc) / self.high)
        w = np.where(n > -.4, 1 - smooth(1.06, 1.55, q), 0)
        p = p.copy()
        p[:, :2] += (w * (-back - n))[:, None] * self.n
        return p


DOOR = Opening(1, .285, .232, .275, .212, 1)
WINDOW = Opening(-1, -.280, .196, .300, .180, 0)


def wall(a, z, seed=.4):
    k = np.interp(z, *KNOTS.T) * (1 + .010 * np.sin(5 * a + seed) + .006 * np.sin(11 * a + 2))
    x, y = ellipse(a, k)
    p = P3(x, y, z)
    foot = np.maximum(0, .07 - z) * (1 + np.sin(7 * a + 1)) * .35
    p[:, :2] += unit(p[:, :2]) * foot[:, None]
    return WINDOW.flat(DOOR.flat(p, 0), 0)


def room(a, z):
    """Inside of the wall, with a domed ceiling."""
    k = np.interp(np.minimum(z, .42), *KNOTS.T) * np.sqrt(np.clip(1 - np.maximum(z - .42, 0) ** 2 / .24 ** 2, 0, 1))
    x, y = ellipse(a, k)
    s = np.clip(k * 3, 0, 1)
    p = P3(x - WALL * s * np.cos(a), y - WALL * s * np.sin(a), z)
    return WINDOW.flat(DOOR.flat(p, WALL), WALL)


def _solve(hole, s, z):
    """Wall angle of the points that lie s along the hole's plane."""
    lo, hi = np.zeros_like(s), np.full_like(s, np.pi / 2)
    for _ in range(30):
        m = (lo + hi) / 2
        k = np.interp(z, *KNOTS.T)
        x, y = ellipse(m * hole.side, k)
        big = (np.stack([x, y], -1) - hole.c) @ hole.t * hole.side > s * hole.side
        lo, hi = np.where(big, lo, m), np.where(big, m, hi)
    return (lo + hi) / 2 * hole.side


SIDE = np.radians(66)


def walls(surface, name, z0, z1, rays, rows, back, flip):
    """Wall with two holes: a fan of quads around each hole, a plain grid behind."""
    out, rims = [], []
    nz = max(2, rays // 6)
    for hole in (DOOR, WINDOW):
        na = max(2, rays // 3)
        a0, a1 = (0, SIDE) if hole.side > 0 else (-SIDE, 0)
        zz, aa = np.linspace(z0, z1, nz + 1), np.linspace(a0, a1, na + 1)
        edge = np.concatenate([np.stack([np.full(nz, a1), zz[:-1]], -1), np.stack([aa[::-1][:-1], np.full(na, z1)], -1),
                               np.stack([np.full(nz, a0), zz[::-1][:-1]], -1), np.stack([aa[:-1], np.full(na, z0)], -1)])
        mid = np.array([_solve(hole, np.zeros(1), np.array([hole.zc]))[0], hole.zc])
        d = (edge - mid) / [.40, .27]
        phi = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        phi = .5 * phi + .5 * (phi[0] + np.arange(len(phi)) * TAU / len(phi))          # even steps around the hole
        s, z = hole.edge(phi)
        inner = np.stack([_solve(hole, s, z), z], -1)
        t = np.linspace(0, 1, rows + 1) ** 1.25
        g = inner[None] + (edge - inner)[None] * t[:, None, None]
        n = len(edge)
        flatg = g.reshape(-1, 2)
        v = surface(flatg[:, 0], flatg[:, 1])
        v[:n] = hole.at(s, z, -WALL if surface is room else 0.0)
        out.append(_faces(v, flatg, rows, n, name, True, flip))
        rims.append((hole, s, z))
    a = np.linspace(SIDE, TAU - SIDE, back + 1)
    zz = np.linspace(z0, z1, nz + 1)
    g = np.stack(np.meshgrid(zz, a, indexing="ij"), -1)[..., ::-1].reshape(-1, 2)
    v = surface(np.where(g[:, 0] > np.pi, g[:, 0] - TAU, g[:, 0]), g[:, 1])
    m = _faces(v, g, nz, back + 1, name, False, not flip)
    out.append(m)
    return out, rims, np.concatenate([np.linspace(-SIDE, 0, max(2, rays // 3) + 1), np.linspace(0, SIDE, max(2, rays // 3) + 1)[1:], a[1:]])


def _faces(v, az, rows, n, name, loop, flip):
    f, uv = [], []
    lo, hi = (FLOOR, .50) if name == "inside" else (0, TALL)
    u = np.stack(H.uv(name, az[:, 0] % TAU if name != "inside" else (az[:, 0] + np.pi) % TAU, np.clip((az[:, 1] - lo) / (hi - lo), 0, 1)), -1)
    for j in range(rows):
        for i in range(n if loop else n - 1):
            k = (i + 1) % n
            q = [j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i]
            q = q[::-1] if flip else q
            for t in ((0, 1, 2), (0, 2, 3)):
                c = [q[x] for x in t]
                w = [list(u[x]) for x in c]
                span = max(x[0] for x in w) - min(x[0] for x in w)
                if span > .4:                                         # corner on the picture's seam
                    x0, _, width, _ = H.areas[name][0]
                    for x in w:
                        if x[0] < (x0 + width / 2) / 1024:
                            x[0] = (x0 + width - 2) / 1024
                f.append(tuple(c))
                uv.append([tuple(float(e) for e in x) for x in w])
    return Mesh(v, f, uv, [1] * len(f), [name] * len(f))


# --- paint ---------------------------------------------------------------------------------------------

def wall_colour(p, t, a):
    streak = .5 + .5 * noise(P3(np.cos(a) * 5, np.sin(a) * 5, p[:, 2] * 1.6), 1.6)
    fine = noise(P3(np.cos(a) * 26, np.sin(a) * 26, p[:, 2] * 5), 1.0, 2)
    c = lerp("#f8ead0", "#dcbf92", .55 * streak + .12 * fine + .40 * np.maximum(0, 1 - p[:, 2] / .35))
    c = lerp(c, "#8d8a4a", .75 * np.maximum(0, 1 - p[:, 2] / (.085 + .035 * noise(p, 9))))
    c = lerp(c, "#c49a68", .55 * smooth(.62, .74, p[:, 2]))                              # shade under the skirt
    for hole in (DOOR, WINDOW):
        d = p[:, :2] - hole.c
        q = np.hypot(d @ hole.t / hole.half, (p[:, 2] - hole.zc) / hole.high)
        c = lerp(c, "#c79f6c", .60 * (1 - smooth(1.05, 1.42, q)) * (d @ hole.n > -.3))
    return c


def inside_colour(p, t, a):
    grain = .5 + .5 * noise(P3(np.cos(a) * 9, np.sin(a) * 9, p[:, 2] * 2.5), 1.5)
    c = lerp("#a9774a", "#8f6038", grain)
    return lerp(c, "#5b3a22", .30 * (1 - smooth(0, .22, t)) + .75 * smooth(.45, 1.0, t))


def floor_point(t, a):
    k = np.interp(FLOOR, *KNOTS.T)
    x, y = ellipse(a, k)
    return P3((x - (WALL - .012) * np.cos(a)) * t, (y - (WALL - .012) * np.sin(a)) * t, 0 * t + FLOOR)


def floor_colour(p, t, a):
    c = lerp("#a97b4c", "#8c6038", .5 + .5 * noise(P3(p[:, 0] * 14, p[:, 1] * 60, 0 * t), 1))
    c = lerp(c, "#5b3a22", .55 * smooth(.72, 1, t))
    for (x, y, _), _ in PLACES.values():                                    # a mossy cushion for each frog
        r = np.hypot((p[:, 0] - x + .02) / .215, (p[:, 1] - y) / .205) * (1 + .05 * np.sin(9 * np.arctan2(p[:, 1] - y, p[:, 0] - x)))
        c = lerp(c, lerp("#a9b65a", "#8a9b43", .5 + .5 * noise(p, 60)), 1 - smooth(.88, 1.0, r))
    return c


def gill_point(t, a):
    r = .60 + .368 * t
    x, y = CAP_X * r * np.cos(a) * _rim(a, t), CAP_Y * r * np.sin(a) * _rim(a, t)
    return P3(x, y, .070 * (1 - t) ** 1.5 - .040 * t + .018 * np.sin(3 * a + 1) * t)


def _rim(a, t=1.0):
    return 1 + (.020 * np.sin(3 * a) + .012 * np.sin(5 * a) + .006 * np.sin(9 * a)) * t


def gill_colour(p, t, a):
    fold = np.abs(((a * 104 / TAU) % 1) - .5) * 2
    c = lerp("#b98d60", "#fbeccb", .25 + .75 * fold)
    return lerp(c, "#9b7048", .55 * (1 - smooth(0, .45, t)))


def skirt_point(t, a):
    hang = .082 + .010 * np.sin(3 * a + 1) + .013 * np.cos(20 * a)
    k = np.interp(.72, *KNOTS.T)
    r = .02 + .115 * t ** .8 + .007 * np.cos(20 * a) * t
    return P3((RX * k + r) * np.cos(a), (RY * k + r) * np.sin(a), .725 - hang * t ** 1.6)


def skirt_colour(p, t, a):
    return lerp(lerp("#cfa977", "#fff3dc", t * 1.2), "#e2c79a", .40 * (.5 - .5 * np.cos(20 * a)) * (1 - .5 * t))


def plank_colour(x, z, seed=0):
    """Wooden boards: x across in boards, z along the grain."""
    i = np.floor(x)
    tone = np.array([rgb(q) for q in ("#a8703d", "#bd8650", "#9f6838", "#b67d47", "#a8703e")])[i.astype(int) % 5]
    grain = noise(P3(x * 9 + i * 7, z * 7, seed + 0 * x), 1)
    c = tone * (1 + .10 * grain + .05 * noise(P3(x * 30, z * 12, 3 + 0 * x), 1))[:, None]
    return lerp(c, "#5a3a20", .85 * (1 - smooth(.015, .055, np.abs(x - np.round(x)))))


def door_colour(p, t, a):
    return plank_colour((p[:, 1] / (DOOR.half * 2) + .5) * 5, p[:, 2] * 5)


def door_point(t, a):
    return P3(0 * t, (a / TAU - .5) * 2 * (DOOR.half + .01), DOOR.zc + (t - .5) * 2 * (DOOR.high + .01))


def sign_point(t, a):
    return P3(0 * t, (a / TAU - .5) * .34, (t - .5) * .21)


def sign_colour(p, t, a):
    """Two boards with a painted frog face and a heart."""
    y, z = p[:, 1] / .105, p[:, 2] / .105
    c = lerp(plank_colour(z * 1.0 + 1.0, y * 1.2, 5), "#f0cf98", .45)

    def blot(col, q, base, soft=.10):
        return lerp(base, col, 1 - smooth(1 - soft, 1 + soft, q))
    x = y + .48
    for grow, col in ((.09, "#5a3a20"), (0, "#a9b545")):
        body = np.hypot(x / (.62 + grow), (z + .12) / (.50 + grow))
        eyes = np.minimum(np.hypot(x - .33, z - .36), np.hypot(x + .33, z - .36)) / (.27 + grow)
        c = blot(col, np.minimum(body, eyes), c, .05)
    c = blot("#fbe3b4", np.hypot(x / .36, (z + .36) / .24), c)
    for s in (1, -1):
        c = blot("#2a1a12", np.hypot(x - .33 * s, z - .36) / .185, c)
        c = blot("#ffffff", np.hypot(x - .33 * s - .06, z - .44) / .065, c, .2)
        c = blot("#f59078", np.hypot((x - .42 * s) / .11, (z + .10) / .07), c, .3)
    c = lerp(c, "#5a3a20", (np.abs(z + .02 - .30 * x ** 2 * 2) < .030) & (np.abs(x) < .20))
    hx, hz = (y - .85) / .42, (z + .02) / .42
    r = np.hypot(hx, hz)
    ang = np.abs(np.arctan2(hx, hz)) / np.pi
    edge = (13 * ang - 22 * ang ** 2 + 10 * ang ** 3) / (6 - 5 * ang)
    c = blot("#5a3a20", r / (edge * 1.25 + .16), c, .06)
    return blot("#e8566a", r / (edge * 1.25 + .02), c, .06)


H.area("wall", 1024, 288, lambda t, a: wall(np.where(a > np.pi, a - TAU, a), t * TALL), wall_colour)
H.area("inside", 1024, 128, lambda t, a: room(np.where(a > TAU, a, a) - np.pi, FLOOR + t * (.50 - FLOOR)), inside_colour)
H.area("gills", 1024, 64, gill_point, gill_colour)
H.area("skirt", 1024, 40, skirt_point, skirt_colour)
H.area("door", 256, 232, door_point, door_colour)
H.area("sign", 320, 200, sign_point, sign_colour)
H.area("floor", 320, 232, lambda t, a: P3(.56 * (2 * t - 1), .69 * (a / TAU * 2 - 1), 0 * t + FLOOR), lambda p, t, a: floor_colour(p, np.hypot(p[:, 0] / .50, p[:, 1] / .645), a))


# --- cap -----------------------------------------------------------------------------------------------------

def cap_point(t, a):
    e = -.22 + (np.pi / 2 + .22) * t
    r = np.maximum(np.cos(e), 0) ** .80
    z = np.where(e > 0, CAP_H, .20) * np.sin(e) + .018 * np.sin(3 * a + 1) * (1 - t) ** 2
    k = _rim(a, 1 - t) * (1 + .022 * noise(P3(np.cos(a) * (1 - t), np.sin(a) * (1 - t), t), 2.2))
    return P3(CAP_X * r * k * np.cos(a), CAP_Y * r * k * np.sin(a), z * (1 + .02 * noise(P3(np.cos(a) * (1 - t), np.sin(a) * (1 - t), t), 2.0, 1)))


def warts():
    rng = np.random.default_rng(5)
    out = []
    n = 44
    for i in range(n):
        t = 1 - .90 * np.sqrt((i + .5) / n)
        out.append((t, (i * 2.39996 + rng.uniform(-.25, .25)) % TAU, rng.uniform(.027, .062) * (.70 + .5 * t), rng.uniform(.75, 1), rng.uniform(0, TAU)))
    return out


WARTS = warts()


def frames(t, a):
    t, a = np.atleast_1d(t).astype(float), np.atleast_1d(a).astype(float)
    p, q, u = cap_point(t, a), cap_point(t, a + .02), cap_point(np.minimum(t + .02, 1), a)
    n = unit(np.cross(q - p, u - p))
    x = unit(q - p)
    return p, x, np.cross(n, x), n


def cap_uv(t, a):
    r = .485 * (1 - np.asarray(t)) ** .85
    return .5 + r * np.cos(a), .5 + r * np.sin(a)


def paint_cap():
    from PIL import Image
    n = 1024
    y, x = np.meshgrid((np.arange(n) + .5) / n - .5, (np.arange(n) + .5) / n - .5, indexing="ij")
    r = np.hypot(x, y).ravel()
    a = np.arctan2(y, x).ravel() % TAU
    t = np.clip(1 - (r / .485) ** (1 / .85), 0, 1)
    p = cap_point(t, a)
    q = np.hypot(p[:, 0] / CAP_X, p[:, 1] / CAP_Y)
    c = lerp("#b3261e", "#de4630", .80 * q ** 2 + .30 * noise(p, 5))
    c = lerp(c, "#f39a5c", .80 * smooth(.80, 1.02, q) + .10 * noise(p, 7, 3))
    c = lerp(c, "#97211d", .35 * np.maximum(0, noise(P3(np.cos(a) * 6, np.sin(a) * 6, q), 1.5)) * smooth(.15, .4, q))
    c = c * (1 + .02 * noise(p, 60))[:, None]
    for u, b, s, k, spin in WARTS:
        o, ex, ey, _ = (z[0] for z in frames(u, b))
        d = p - o
        near = np.linalg.norm(d, axis=1) < s * 1.6
        X, Y = d @ ex, d @ ey
        X, Y = X * np.cos(spin) + Y * np.sin(spin), -X * np.sin(spin) + Y * np.cos(spin)
        g = np.arctan2(Y / k, X)
        w = np.hypot(X, Y / k) / (s * (1 + .07 * np.sin(5 * g + spin)))
        c = lerp(c, "#7c1c18", (1 - smooth(1.0, 1.14, w)) * near * .75)
        c = lerp(c, lerp("#e6c79b", "#fff6e2", 1.5 - 1.2 * w), (1 - smooth(.93, 1.0, w)) * near)
    img = np.clip(c.reshape(n, n, 3), 0, 1)
    return Image.fromarray((img[::-1] * 255 + .5).astype(np.uint8))


def tilt(m):
    return move(m, turn("y", CAP_TILT), (0, 0, CAP_Z))


def cap(lod):
    rows, n = {"high": (14, 44), "medium": (7, 24), "low": (3, 12), "lowest": (2, 6)}[lod]
    t = np.linspace(0, 1, rows + 1) if lod != "lowest" else np.array([0, .45, 1])
    tt, aa = (q.ravel() for q in np.meshgrid(t, TAU * np.arange(n) / n, indexing="ij"))
    v = cap_point(tt, aa)
    u = np.stack(cap_uv(tt, aa), -1)
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(rows) for i in range(n)]
    tri = [q[:3] for q in f] + [(q[0], q[2], q[3]) for q in f]
    m = weld(Mesh(v, tri, [[tuple(float(e) for e in u[i]) for i in q] for q in tri], [0] * len(tri), ["cap"] * len(tri)))
    out = [tilt(m)]
    if lod in ("high", "medium"):
        k = 15 if lod == "high" else 5
        for w, b, s, flat, spin in WARTS[: 44 if lod == "high" else 22]:
            o, ex, ey, ez = (z[0] for z in frames(w, b))
            g = TAU * np.arange(k) / k
            rim = s * (1 + .07 * np.sin(5 * g + spin))
            X, Y = rim * np.cos(g), rim * flat * np.sin(g)
            X, Y = X * np.cos(spin) - Y * np.sin(spin), X * np.sin(spin) + Y * np.cos(spin)
            ring = o + X[:, None] * ex + Y[:, None] * ey - ez * .006
            mid = o + .62 * (X[:, None] * ex + Y[:, None] * ey) + ez * s * .26
            v = np.concatenate([ring, mid, [o + ez * s * .34]]) if lod == "high" else np.concatenate([ring, [o + ez * s * .30]])
            f = [q for i in range(k) for q in ((i, (i + 1) % k, k + (i + 1) % k), (i, k + (i + 1) % k, k + i), (k + i, k + (i + 1) % k, 2 * k))] if lod == "high" else [(i, (i + 1) % k, k) for i in range(k)]
            piece = slot(H.solid("wart", v, f), 1)
            out.append(tilt(H.inked(piece, lod, .0028, "high")))
    if lod == "high":
        out.append(slot(H.ink(tilt(m), .0032), 1))
    return out


# --- house -------------------------------------------------------------------------------------------------------

def ring_tube(hole, r, grow, out, lod, n=34, name="lip"):
    def path(s):
        x, z = hole.edge(TAU * s, grow)
        return hole.at(x, z, out)
    return H.tube(name, path, lambda s: r * (1 + .10 * np.sin(TAU * 3 * s + 1) * hole.crooked), 8, lod, n, loop=True)


def blob(name, at, size, lod, seed=0, rows=5, n=10):
    m = H.ball(name, (0, 0, 0), size, rows=rows, n=n, lod=lod)
    m.v = m.v * (1 + .10 * noise(m.v / np.max(size) + seed, 1.7))[:, None] + at
    m.v[:, 2] = np.maximum(m.v[:, 2], 0)
    return m


LAMP = np.array([.375, -.665, 0])


def house(lod):
    parts = cap(lod)
    if lod == "lowest":
        return parts + _far()
    c = {"high": dict(rays=30, rows=4, back=22), "medium": dict(rays=12, rows=2, back=10), "low": dict(rays=9, rows=1, back=5)}[lod]
    outer, rims, a = walls(wall, "wall", 0, .76, c["rays"], c["rows"], c["back"], True)
    shell = weld(Mesh.join(outer))
    parts.append(shell)
    inner, _, a = walls(room, "inside", FLOOR, .50, c["rays"], max(1, c["rows"] - 1), c["back"], False)
    n = len(a)
    zz = [.50, .585, .645, .66] if lod == "high" else [.50, .62, .66]
    v = np.concatenate([room(np.where(a > np.pi, a - TAU, a), np.full(n, z)) for z in zz])
    g = np.stack([np.tile(a, len(zz)), np.repeat(np.minimum(zz, .50), n)], -1)
    inner.append(_faces(v, g, len(zz) - 1, n, "inside", False, True))
    parts.append(weld(Mesh.join(inner)))
    ring = floor_point(np.ones(n - 1), a[:-1])
    fv = np.concatenate([ring, [[0, 0, FLOOR]]])
    uvf = lambda p: tuple(float(e) for e in H.uv("floor", (p[1] / .69 + 1) / 2 * TAU, (p[0] / .56 + 1) / 2))  # noqa: E731
    f = [(i, (i + 1) % (n - 1), n - 1) for i in range(n - 1)]
    parts.append(Mesh(fv, f, [[uvf(fv[k]) for k in q] for q in f], [1] * len(f), ["floor"] * len(f)))
    for hole, s, z in rims:                                                     # thickness of the wall
        k = len(s)
        v = np.concatenate([hole.at(s, z, 0.0), hole.at(s, z, -WALL)])
        f = [q for i in range(k) for q in (((i + 1) % k, i, k + i), ((i + 1) % k, k + i, k + (i + 1) % k))]
        if lod != "low":
            parts.append(slot(H.solid("lip", v, f), 1))
        r = .030 if hole is DOOR else .026
        parts.append(slot(H.inked(ring_tube(hole, r, .010, .004, lod), lod, .0024, "high"), 1))
    cols = {"high": 120, "medium": 30, "low": 12}[lod]
    skirt = H.mesh("skirt", {"high": 4, "medium": 2, "low": 1}[lod], cols, flip=True)
    under = Mesh(skirt.v - [0, 0, .006], [q[::-1] for q in skirt.f], [q[::-1] for q in skirt.uv], list(skirt.m), list(skirt.part))
    parts += [slot(skirt, 1)] + ([slot(under, 1)] if lod != "low" else [])
    g = H.mesh("gills", {"high": 3, "medium": 2, "low": 1}[lod], {"high": 44, "medium": 24, "low": 12}[lod], flip=True)
    parts.append(tilt(slot(g, 1)))
    extra = [blob("stone", (.690, .385, .006), (.150, .185, .036), lod, 1), blob("stone2", (.905, .30, .002), (.085, .110, .026), lod, 4)]
    rng = np.random.default_rng(3)
    if lod != "low":
        for i in range(16 if lod == "high" else 9):
            b = rng.uniform(1.25, TAU - 1.35)
            q = wall(np.array([b if b < np.pi else b - TAU]), np.array([.0]))[0]
            s = rng.uniform(.024, .055)
            extra.append(blob("moss", q + [0, 0, rng.uniform(0, .025)], (s * 1.2, s * 1.2, s), lod, i, 4, 8))
    parts += [slot(H.inked(m, lod, .0022, "high"), 1) for m in extra]
    return parts + lamp(lod)


def lamp(lod):
    base = np.array([.250, -.545, .515])
    top = np.array([LAMP[0], LAMP[1], .560])
    s = np.linspace(0, 1, 9)
    arm = base + (top - base) * s[:, None] + np.array([0, 0, .045]) * np.sin(np.pi * s)[:, None]
    out = [slot(H.inked(H.tube("iron", np.concatenate([arm, [top - [0, 0, .03]]]), .0075, 6, lod, 9), lod, .0016, "high"), 1)]
    at = top - [0, 0, .150]
    n = {"high": 14, "medium": 8, "low": 5}[lod]

    def turned(name, prof, face, ink=True):
        g = TAU * np.arange(n) / n
        v = np.concatenate([P3(r * np.cos(g), r * np.sin(g), np.full(n, z)) for r, z in prof]) + at
        f = [q for j in range(len(prof) - 1) for i in range(n) for q in ((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n), (j * n + i, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))]
        m = weld(H.solid(name, v, f))
        out.append(slot(H.inked(m, lod, .0018, "high") if ink else m, face))
    turned("iron", [(.0005, 0), (.040, 0), (.040, .014), (.028, .020), (.0005, .020)], 1)
    turned("glow", [(.026, .018), (.041, .038), (.044, .064), (.034, .096)], 2, False)
    turned("iron", [(.0005, .092), (.054, .092), (.046, .104), (.018, .128), (.0005, .142)], 1)
    return out


def _far():
    """Lowest: stem with two dark hollows, cap underside, a lamp dot."""
    n = 6
    g = TAU * (np.arange(n) + .5) / n
    v = np.concatenate([P3(.51 * np.cos(g), .66 * np.sin(g), 0 * g), P3(.42 * np.cos(g), .54 * np.sin(g), 0 * g + .75)])
    k = [tuple(float(e) for e in H.uv("wall", np.pi, t)) for t in (.25, .6)]
    f = [q for i in range(n) for q in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))]
    stem = Mesh(v, f, [[k[i >= n] for i in q] for q in f], [1] * len(f), ["wall"] * len(f))
    dark = tuple(float(e) for e in H.uv("inside", np.pi, .95))
    holes = []
    for hole in (DOOR, WINDOW):
        phi = np.radians([0, 90, 180, 270])
        s, z = hole.edge(phi)
        p = hole.at(s, z, .035)
        holes.append(Mesh(p, [(0, 1, 2), (0, 2, 3)], [[dark] * 3] * 2, [1, 1], ["hole"] * 2))
    w = tuple(float(e) for e in H.uv("gills", np.pi, .6))
    ring = tilt(Mesh(cap_point(np.zeros(6), TAU * np.arange(6) / 6), [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 5, 4)], [[w] * 3] * 4, [1] * 4, ["gills"] * 4))
    glow = tuple(float(e) for e in H.uv("glow", np.pi, .5))
    o = LAMP + [0, 0, .465]
    lampdot = Mesh(np.array([o + [0, -.05, 0], o + [0, .05, 0], o + [0, 0, .09]]), [(0, 1, 2)], [[glow] * 3], [2], ["glow"])
    return [stem, *holes, ring, lampdot]


# --- door -----------------------------------------------------------------------------------------------------------

DOOR_OUT = .040                                                                       # the leaf lies just in front of the rim
PEEP_Z, PEEP_R = .318, .074
HINGE = DOOR.at(np.array(DOOR.half + .012), np.array(DOOR.zc), DOOR_OUT)


def door(lod):
    """Shut. Plank leaf with a little round window at eye height, turning around HINGE."""
    n = {"high": 40, "medium": 20, "low": 10, "lowest": 6}[lod]
    phi = TAU * np.arange(n) / n
    s, z = DOOR.edge(phi, .006)
    ps, pz = PEEP_R * np.cos(phi), PEEP_Z + PEEP_R * np.sin(phi)
    if lod == "lowest":
        m = Mesh(DOOR.at(s, z, DOOR_OUT), [(0, i, i + 1) for i in range(1, n - 1)] + [(0, i + 1, i) for i in range(1, n - 1)], [], [0] * 8, ["door"] * 8)
        u = tuple(float(e) for e in H.uv("wood", np.pi, .5))
        m.uv = [[u] * 3] * 8
        return [m]
    d = .013
    front, back = [np.concatenate([DOOR.at(s, z, DOOR_OUT + k), DOOR.at(ps, pz, DOOR_OUT + k)]) for k in (d, -d)]
    uv = lambda q: tuple(float(e) for e in H.uv("door", (q[0] / (2 * (DOOR.half + .01)) + .5) * TAU, (q[1] - DOOR.zc) / (2 * (DOOR.high + .01)) + .5))  # noqa: E731
    flat = np.concatenate([np.stack([s, z], -1), np.stack([ps, pz], -1)])
    v, f, t = np.concatenate([front, back]), [], []
    for i in range(n):
        j = (i + 1) % n
        for q in ((i, j, n + j), (i, n + j, n + i)):
            f.append(q)
            f.append(tuple(2 * n + k for k in q[::-1]))
    if ((np.cross(v[f[0][1]] - v[f[0][0]], v[f[0][2]] - v[f[0][0]]))[:2] @ DOOR.n) < 0:
        f = [q[::-1] for q in f]
    face = Mesh(v, f, [[uv(flat[k % (2 * n)]) for k in q] for q in f], [0] * len(f), ["door"] * len(f))
    out = [face]
    for inner in (False, True):
        k = n if inner else 0
        e = [q for i in range(n) for q in ((k + i, 2 * n + k + i, 2 * n + k + (i + 1) % n), (k + i, 2 * n + k + (i + 1) % n, k + (i + 1) % n))]
        ids = sorted({x for q in e for x in q})
        new = {x: y for y, x in enumerate(ids)}
        m = H.solid("wood2", v[ids], [tuple(new[x] for x in q) for q in e])
        mid = DOOR.at(np.array(0.), np.array(PEEP_Z if inner else DOOR.zc), DOOR_OUT)
        if ((m.normals() * (m.v - mid)).sum() < 0) != inner:
            m.f, m.uv = [q[::-1] for q in m.f], [q[::-1] for q in m.uv]
        out.append(m)
    if lod == "high":
        # contour: the leaf a little larger, inside out
        s2, z2 = DOOR.edge(phi, .0085)
        w = np.concatenate([DOOR.at(s2, z2, DOOR_OUT + d + .0002), DOOR.at(s2, z2, DOOR_OUT - d - .0002)])
        e = [q for i in range(n) for q in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))]
        shell = H.solid("ink", w, e)
        if (shell.normals() * (w - w.mean(0))).sum() > 0:
            shell = H.solid("ink", w, [q[::-1] for q in e])
        lid = [np.concatenate([DOOR.at(s2, z2, DOOR_OUT + k), DOOR.at(s, z, DOOR_OUT + k)]) for k in (d - .001, -d + .001)]
        band = [q for i in range(n) for q in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))]
        for k, l in enumerate(lid):
            m = H.solid("ink", l, band)
            if (m.normals()[:, :2] @ DOOR.n).sum() * (1 if k == 0 else -1) < 0:
                m = H.solid("ink", l, [q[::-1] for q in band])
            out.append(m)
    peep = H.tube("lip", lambda q: DOOR.at(PEEP_R * np.cos(TAU * q), PEEP_Z + PEEP_R * np.sin(TAU * q), DOOR_OUT), .0165, 6, lod, 22, loop=True)
    out.append(H.inked(peep, lod, .0018, "high"))
    x3, z3 = np.append(DOOR.t, 0), np.array([0, 0, 1.])
    n3 = np.append(DOOR.n, 0)
    if lod != "low":
        for zz in (DOOR.zc - .118, DOOR.zc + .125):                                  # iron straps to the hinge
            o = [(.030, -.011), (DOOR.half + .012, -.013), (DOOR.half + .012, .013), (.030, .011), (.018, 0)]
            for side in (1, -1):
                m = H.slab("iron", o, (x3, z3, n3, DOOR.at(np.array(0.), np.array(zz), DOOR_OUT + (d if side > 0 else -d - .004))), .004)
                if (m.normals() * (m.v - m.v.mean(0))).sum() < 0:
                    m.f, m.uv = [q[::-1] for q in m.f], [q[::-1] for q in m.uv]
                out.append(H.inked(m, lod, .0012, "high"))
    for k in (1, -1):
        out.append(H.inked(H.ball("brass", DOOR.at(np.array(-.165), np.array(.245), DOOR_OUT + k * .025), (.0155,) * 3, rows=6, n=10, lod=lod), lod, .0016, "high"))
    return out


# --- bowl and sign -----------------------------------------------------------------------------------------------------

BOWL_AT, SIGN_AT = np.array([.70, -.18, 0]), np.array([.50, -.93, 0])


def lathe(name, prof, n, at=(0, 0, 0)):
    g = TAU * np.arange(n) / n
    v = np.concatenate([P3(r * np.cos(g), r * np.sin(g), np.full(n, z)) for r, z in prof]) + at
    f = [q for j in range(len(prof) - 1) for i in range(n) for q in ((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n), (j * n + i, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))]
    return weld(H.solid(name, v, f))


def worm_loop(at, r, spin, lod, swatch="worm", h=.020):
    s0 = np.linspace(0, 1, 9)
    pts = np.stack([r * np.cos(spin + 4.2 * s0), r * np.sin(spin + 4.2 * s0), h * np.sin(np.pi * s0)], -1) + at
    return H.tube(swatch, pts, lambda s: .0085 * np.minimum(1, 3.2 * np.minimum(s, 1 - s) + .45), 6, lod, 10)


def bowl(lod):
    """0 bowl, 1 a few meals, 2 heaped full."""
    n = {"high": 26, "medium": 14, "low": 8, "lowest": 5}[lod]
    if lod == "lowest":
        u = lathe("bowl", [(.055, 0), (.098, .058)], n, BOWL_AT)
        top = H.solid("bowl_in", P3(.098 * np.cos(TAU * np.arange(n) / n), .098 * np.sin(TAU * np.arange(n) / n), np.full(n, .056)) + BOWL_AT, [(0, i, i + 1) for i in range(1, n - 1)])
        a = H.solid("bug", P3(.08 * np.cos(TAU * np.arange(4) / 4), .08 * np.sin(TAU * np.arange(4) / 4), np.full(4, .058)) + BOWL_AT, [(0, 1, 2), (0, 2, 3)])
        b = H.solid("bug", np.concatenate([a.v, [BOWL_AT + [0, 0, .095]]]), [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
        return [slot(u, 0), slot(top, 0), slot(a, 1), slot(b, 2)]
    out = [slot(H.inked(lathe("bowl", [(.0005, 0), (.052, 0), (.080, .020), (.098, .055), (.095, .061), (.087, .057)], n, BOWL_AT), lod, .0019), 0),
           slot(lathe("bowl_in", [(.087, .057), (.070, .026), (.0005, .017)], n, BOWL_AT), 0)]
    rng = np.random.default_rng(8)
    for face, count_, z0, wide in ((1, 7, .030, .046), (2, 17, .056, .066)):
        if face == 2:
            out.append(slot(lathe("bug", [(.082, .046), (.060, .064), (.0005, .076)], n, BOWL_AT), 2))
        for i in range(count_ if lod == "high" else count_ // 2 + 1 if lod == "medium" else 3):
            r, a = wide * np.sqrt((i + .5) / count_), 2.4 * i
            rise = (.022 if face == 2 else .006) * (1 - (r / wide) ** 2)
            at = BOWL_AT + [r * np.cos(a), r * np.sin(a), z0 + rise]
            if i % 6 == 2:
                m = worm_loop(at, .020, a, lod)
            elif i % 6 == 4:
                m = H.ball("leaf", at + [0, 0, .010], (.022, .012, .003), (rng.uniform(-.4, .4), rng.uniform(-.4, .4), 1), 4, 8, lod)
            else:
                d = unit(np.array([rng.uniform(-1, 1), rng.uniform(-1, 1), .15]))
                m = H.ball(("bug", "bug2")[i % 2], at, (.0125, .0125, .0185), d, 5, 8, lod)
            out.append(slot(H.inked(m, lod, .0013, "high"), face))
    return out


def sign(lod):
    """Small wooden sign on a post. Turned a little to the front."""
    m3 = turn("z", 14)
    out = []

    def put(m, ink=.0019, last="medium"):
        out.append(move(H.inked(m, lod, ink, last), m3, SIGN_AT))
    if lod == "lowest":
        v = P3(0, np.array([-.17, .17, .17, -.17]), np.array([.24, .24, .45, .45]))
        k = [tuple(float(e) for e in H.uv("sign", a, t)) for a, t in ((0, 0), (TAU, 0), (TAU, 1), (0, 1))]
        u = tuple(float(e) for e in H.uv("wood", np.pi, .5))
        p = P3(-.01, np.array([-.03, .03, 0]), np.array([0, 0, .3]))
        ms = [Mesh(v, [(0, 1, 2), (0, 2, 3)], [[k[0], k[1], k[2]], [k[0], k[2], k[3]]], [0] * 2, ["s"] * 2), Mesh(v, [(2, 1, 0), (3, 2, 0)], [[u] * 3] * 2, [0] * 2, ["s"] * 2),
              Mesh(p, [(0, 1, 2), (2, 1, 0)], [[u] * 3] * 2, [0] * 2, ["p"] * 2)]
        return [move(m, m3, SIGN_AT) for m in ms]
    post = H.tube("wood2", [(-.024, 0, 0), (-.024, .004, .24), (-.024, 0, .485)], .017, 7, lod, 2)
    put(post)
    k = {"high": 5, "medium": 2, "low": 1}[lod]
    y = np.linspace(-.17, .17, 2 * k + 1)
    wob = lambda q, s: .004 * np.sin(q * 40 + s)  # noqa: E731
    o = [(q, .240 + wob(q, 0)) for q in y] + [(q, .450 + wob(q, 2)) for q in y[::-1]]
    plate = H.slab("wood", o, ((0, 1., 0), (0, 0, 1.), (1., 0, 0), (-.010, 0, 0)), .022)
    put(plate)
    n = len(o)
    fv = np.array([(.0125, q, z) for q, z in o])
    f = [(0, i, i + 1) for i in range(1, n - 1)]
    f = [(i, i + 1, n - 2 - i) for i in range(2 * k)] + [(i, n - 2 - i, n - 1 - i) for i in range(2 * k)]
    uv = lambda p: tuple(float(e) for e in H.uv("sign", (p[1] / .34 + .5) * TAU, (p[2] - .345) / .21 + .5))  # noqa: E731
    out.append(move(Mesh(fv, f, [[uv(fv[i]) for i in q] for q in f], [0] * len(f), ["sign"] * len(f)), m3, SIGN_AT))
    if lod == "high":
        for q in (-.150, .150):
            for z in (.262, .428):
                put(H.ball("iron", (.013, q, z), (.0045,) * 3, rows=3, n=6), .0008, "high")
    return out


def physics():
    """Hollow: floor, wall with both openings left free, and the cap. Few large triangles."""
    v, f = [], []

    def box(a0, a1, z0, z1):
        q = np.radians([a0, a1])
        p = [(r[0] * np.cos(a), r[1] * np.sin(a), z) for z in (z0, z1) for r in ((RX * 1.04, RY * 1.04), (RX * .86, RY * .88)) for a in q]
        n = len(v)
        v.extend(p)
        f.extend([tuple(n + i for i in t) for t in ((0, 1, 5, 4), (3, 2, 6, 7), (2, 0, 4, 6), (1, 3, 7, 5), (0, 2, 3, 1), (4, 5, 7, 6))])
    for a0, a1 in ((57, 100), (100, 143), (143, 180), (180, 217), (217, 260), (260, 303), (-3, 3)):
        box(a0, a1, FLOOR, .74)
    g = TAU * np.arange(8) / 8
    for z0, z1, r0, r1, sx, sy in ((0, FLOOR, 1.05, 1.05, RX, RY), (.735, .98, 1.0, .72, CAP_X * .97, CAP_Y * .97)):
        n = len(v)
        v.extend([(sx * r * np.cos(a), sy * r * np.sin(a), z) for z, r in ((z0, r0), (z1, r1)) for a in g])
        f.extend([(n + i, n + (i + 1) % 8, n + 8 + (i + 1) % 8, n + 8 + i) for i in range(8)])
        f.extend([tuple(n + i for i in range(8))[::-1], tuple(n + 8 + i for i in range(8))])
    return Mesh(np.array(v), f, [[(0, 0)] * len(q) for q in f], [0] * len(f), ["physics"] * len(f))


def _places(root):
    q = lambda p: [round(float(x), 5) for x in np.array(p) - root]  # noqa: E731
    return {"places": [{"name": k, "floor": q(p), "yaw": yaw} for k, (p, yaw) in PLACES.items()], "front": {"floor": q(FRONT[0]), "yaw": FRONT[1]}, "front_window": {"floor": q(FRONT_WINDOW[0]), "yaw": FRONT_WINDOW[1]},
            "note_places": "floor = point under the frog's feet, relative to the middle of the home's root link; his root sits ground_below_root x size above it. yaw in degrees around +Z, added to the home's own rotation.",
            "door": {"shut_yaw": 0.0, "opens": "positive degrees around +Z", "nearly_shut": 20, "wide_open": 110}}


HOME = {"texture": "home"}
LINKS = {
    "sg_home": {"build": house, "faces": ["cap", "house", "lamp"], "physics": physics, "looks": [{"texture": "home_cap"}, HOME, {"texture": "home", "fullbright": True}]},
    "sg_door": {"build": door, "faces": ["door"], "pivot": HINGE, "looks": [HOME]},
    "sg_bowl": {"build": bowl, "faces": ["bowl", "some_meals", "full"], "looks": [HOME, HOME | {"shown_when": "1 meal or more"}, HOME | {"shown_when": "more than half full"}]},
    "sg_board": {"build": sign, "faces": ["sign"], "looks": [HOME]},
}
OBJECTS = {"mushroom_home": {"links": ["sg_home", "sg_door", "sg_bowl", "sg_board"], "more": _places}}
TEXTURES = {"home": H.paint, "home_cap": paint_cap}
