"""Small modelling kit for hats, bugs, jars and the home: closed low-poly pieces that share one painted atlas.

An Atlas knows where every painted area lies and how to paint it, so shapes and textures can not drift apart.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from sg_geometry import Mesh, unit  # noqa: E402

TAU = 2 * np.pi
Q = {"high": 1.0, "medium": .5, "low": .27, "lowest": .0}
PAD = 2.0


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def lerp(a, b, t):
    a, b = (rgb(x) if isinstance(x, str) else np.asarray(x) for x in (a, b))
    t = np.clip(np.asarray(t, float), 0, 1)[..., None]
    return a + (b - a) * t


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(p, f=1.0, seed=0):
    """Smooth noise, about -1 to 1. p: (N, 3)."""
    p = np.asarray(p, float) * f + 100 + 17.3 * seed
    i = np.floor(p).astype(np.int64)
    w = p - i
    w = w * w * (3 - 2 * w)
    out = 0
    for k in range(8):
        o = np.array([k & 1, k >> 1 & 1, k >> 2 & 1])
        c = i + o
        h = (c[:, 0] * 73856093 ^ c[:, 1] * 19349663 ^ c[:, 2] * 83492791) & 0xFFFFFFF
        h = (h * (h * h % 1000003 * 15731 + 789221) + 1376312589) & 0x7FFFFFFF
        out = out + (h / 0x3FFFFFFF - 1) * np.prod(np.where(o, w, 1 - w), 1)
    return out


def count(lod, n, least=3):
    return max(least, int(round(n * Q[lod])))


# --- atlas ---------------------------------------------------------------------------------------

class Atlas:
    def __init__(self, name, size=1024):
        self.name, self.size, self.areas, self.shelf = name, size, {}, [0, 0, 0]

    def _room(self, w, h):
        x, y, tall = self.shelf
        if x + w > self.size:
            x, y, tall = 0, y + tall, 0
        if y + h > self.size:
            raise SystemExit(f"atlas {self.name} is full")
        self.shelf = [x + w, y, max(tall, h)]
        return x, y, w, h

    def area(self, name, w, h, point, colour):
        """point(t, a) -> xyz, colour(p, t, a) -> rgb. t runs up the picture, a (0 to TAU) runs along it."""
        self.areas[name] = (self._room(w, h), point, colour)

    def swatch(self, name, colour, dark=.80, light=1.06, size=24):
        self.areas[name] = (self._room(size, size), None, (rgb(colour), dark, light))

    def uv(self, name, a, t):
        x, y, w, h = self.areas[name][0]
        return ((x + PAD + (w - 2 * PAD) * np.asarray(a, float) / TAU) / self.size, (y + PAD + (h - 2 * PAD) * np.asarray(t, float)) / self.size)

    def paint(self, over=2):
        from PIL import Image
        n = self.size
        img = np.ones((n, n, 3)) * .8
        for (x, y, w, h), point, colour in self.areas.values():
            if point is None:
                c, dark, light = colour
                v = np.clip((np.arange(h) + .5 - PAD) / (h - 2 * PAD), 0, 1)
                k = dark + (light - dark) * smooth(0, 1, v)
                warm = c[None] * k[:, None] + (1 - np.minimum(k, 1))[:, None] * np.array([.05, .0, .02])
                img[y:y + h, x:x + w] = np.clip(warm, 0, 1)[:, None]
                continue
            a = np.clip(((np.arange(w * over) + .5) / over - PAD) / (w - 2 * PAD), 0, 1) * TAU
            t = np.clip(((np.arange(h * over) + .5) / over - PAD) / (h - 2 * PAD), 0, 1)
            t, a = (q.ravel() for q in np.meshgrid(t, a, indexing="ij"))
            c = np.clip(colour(point(t, a), t, a), 0, 1).reshape(h, over, w, over, 3).mean((1, 3))
            img[y:y + h, x:x + w] = c
        return Image.fromarray((np.clip(img, 0, 1)[::-1] * 255 + .5).astype(np.uint8))

    # --- pieces -------------------------------------------------------------------------------

    def mesh(self, name, rows, cols, wrap=True, flip=False, point=None):
        """Grid over a painted area. rows: number or list of t. cols: number or list of a."""
        point = point or self.areas[name][1]
        t = np.linspace(0, 1, rows + 1) if np.isscalar(rows) else np.asarray(rows, float)
        a = np.linspace(0, TAU, cols + 1) if np.isscalar(cols) else np.asarray(cols, float)
        nr, nc = len(t), len(a) - (1 if wrap else 0)
        tt, aa = (q.ravel() for q in np.meshgrid(t, a[:nc], indexing="ij"))
        v = point(tt, aa)
        f, uv = [], []
        for j in range(nr - 1):
            for i in range(len(a) - 1):
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                q = q[::-1] if flip else q
                for k in ((0, 1, 2), (0, 2, 3)):
                    f.append(tuple(q[z][0] * nc + q[z][1] % nc for z in k))
                    uv.append([tuple(float(e) for e in self.uv(name, a[q[z][1]], t[q[z][0]])) for z in k])
        return weld(Mesh(v, f, uv, [0] * len(f), [name] * len(f)))

    def solid(self, name, v, f, flat=False):
        """A plain piece. The swatch gets lighter where the surface looks up."""
        v = np.asarray(v, float)
        if flat:
            v, f = np.concatenate([v[list(q)] for q in f]), _runs(f)
        m = Mesh(v, [tuple(q) for q in f], [], [0] * len(f), [name] * len(f))
        m.uv = [[(0, 0)] * len(q) for q in m.f]
        n = m.normals()
        m.uv = [[tuple(float(e) for e in self.uv(name, np.pi, .5 + .5 * n[i][2])) for i in q] for q in m.f]
        return m

    def ball(self, name, at, size, normal=(0, 0, 1), rows=6, n=10, lod="high", m=None):
        rows, n = (2, 4) if lod == "lowest" else (count(lod, rows, 2), count(lod, n, 4))
        th, a = np.meshgrid(np.linspace(0, np.pi, rows + 1), TAU * np.arange(n) / n, indexing="ij")
        th, a = th.ravel(), a.ravel()
        v = np.stack([np.sin(th) * np.cos(a), np.sin(th) * np.sin(a), -np.cos(th)], -1) * size
        v = (v @ (axes(normal).T if m is None else np.asarray(m).T)) + at
        return weld(self.solid(name, v, [q for j in range(rows) for i in range(n) for q in _quad(j, i, n)]))

    def tube(self, name, pts, r, k=8, lod="high", rows=None, loop=False, ends=True):
        """pts: list of points or curve(s). r: number or function of s."""
        rows = rows or (len(pts) - 1 if not callable(pts) else 8)
        rows, k = (max(1, count(lod, rows, 1)), count(lod, k, 3))
        if loop:
            rows = max(rows, 5)
        s = np.linspace(0, 1, rows + 1)
        if callable(pts):
            p = pts(s)
            fine = pts(np.clip(s[:, None] + np.array([-.01, .01]), None if loop else 0, None if loop else 1).ravel()).reshape(-1, 2, 3)
            d = unit(fine[:, 1] - fine[:, 0])
        else:
            q = np.asarray(pts, float)
            p = np.stack([np.interp(s, np.linspace(0, 1, len(q)), q[:, i]) for i in range(3)], -1)
            d = unit(np.gradient(p, axis=0))
        rr = np.broadcast_to(r(s) if callable(r) else r, s.shape)
        b = np.zeros_like(p)
        x = np.cross(d[0], [0, 0, 1.0] if abs(d[0][2]) < .9 else [1.0, 0, 0])
        for i in range(len(p)):
            x = unit(x - (x @ d[i]) * d[i])
            b[i] = x
        c = np.cross(d, b)
        g = TAU * np.arange(k) / k
        v = (p[:, None] + (b[:, None] * np.cos(g)[None, :, None] + c[:, None] * np.sin(g)[None, :, None]) * rr[:, None, None]).reshape(-1, 3)
        f = [q for j in range(rows) for i in range(k) for q in _quad(j, i, k)]
        if loop:
            v, f = v[:-k], [tuple(i % (rows * k) for i in q) for q in f]
        elif ends:
            z = len(v)
            v = np.concatenate([v, [p[0], p[-1]]])
            f += [(z, (i + 1) % k, i) for i in range(k)] + [(z + 1, rows * k + i, rows * k + (i + 1) % k) for i in range(k)]
        return weld(self.solid(name, v, f))

    def slab(self, name, outline, m, thick, flat=True):
        """Flat plate: outline (x, y) counter-clockwise, placed by matrix columns (x, y, normal, origin)."""
        o = np.asarray(outline, float)
        n = len(o)
        x, y, z, at = (np.asarray(q, float) for q in m)
        low = at + o[:, :1] * x + o[:, 1:] * y
        v = np.concatenate([low, low + z * thick])
        c = np.array([o.mean(0)])
        v = np.concatenate([v, at + c[:, :1] * x + c[:, 1:] * y, at + c[:, :1] * x + c[:, 1:] * y + z * thick])
        f = [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)] + [(2 * n, (i + 1) % n, i) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            f += [(i, j, n + j), (i, n + j, n + i)]
        return self.solid(name, v, f, flat)

    def star(self, name, at, normal, r, thick, up=(0, 0, 1), tip=5, inner=.5):
        z = unit(np.asarray(normal, float))
        y = unit(np.asarray(up, float) - (np.asarray(up, float) @ z) * z)
        a = np.arange(2 * tip) * np.pi / tip
        q = np.where(np.arange(2 * tip) % 2 == 0, r, r * inner)
        return self.slab(name, np.stack([-q * np.sin(a), q * np.cos(a)], -1), (np.cross(y, z), y, z, at), thick)

    def ink(self, mesh, width=.0019, name="ink"):
        u = tuple(float(q) for q in self.uv(name, np.pi, .5))
        s = weld(Mesh(mesh.v, mesh.f, mesh.uv, mesh.m, mesh.part))              # one shared shell, also around flat pieces
        return Mesh(s.v + s.normals() * np.asarray(width).reshape(-1, 1), [q[::-1] for q in s.f], [[u] * len(q) for q in s.f], list(mesh.m), ["ink"] * len(mesh.f))

    def inked(self, mesh, lod, width=.0019, last="medium"):
        order = ("high", "medium", "low", "lowest")
        return Mesh.join([mesh, self.ink(mesh, width)]) if order.index(lod) <= order.index(last) else mesh


def _runs(f):
    out, k = [], 0
    for q in f:
        out.append(tuple(range(k, k + len(q))))
        k += len(q)
    return out


def _quad(j, i, n):
    a, b, c, d = j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i
    return (a, b, c), (a, c, d)


def weld(m, eps=1e-6):
    """Join corners at the same place and drop triangles that lost their area, for example at a pole."""
    _, first, new = np.unique(np.round(m.v / eps).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    new = new.reshape(-1)
    keep = [i for i, q in enumerate(m.f) if len({int(new[k]) for k in q}) == len(q)]
    return Mesh(m.v[first], [tuple(int(new[k]) for k in m.f[i]) for i in keep], [m.uv[i] for i in keep], [m.m[i] for i in keep], [m.part[i] for i in keep])


def axes(normal):
    """Matrix whose third column is the normal."""
    z = unit(np.asarray(normal, float))
    x = unit(np.cross([0, 1.0, 0] if abs(z[1]) < .9 else [0, 0, 1.0], z))
    return np.stack([x, np.cross(z, x), z], -1)


def turn(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])}[axis]


def move(mesh, m=np.eye(3), at=(0, 0, 0)):
    return Mesh(mesh.v @ np.asarray(m).T + at, mesh.f, mesh.uv, mesh.m, mesh.part)


def slot(mesh, i):
    return Mesh(mesh.v, mesh.f, mesh.uv, [i] * len(mesh.f), mesh.part)


def box_ties(lo, hi, mat, uv=(0, 0), e=.001):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    v = np.array([lo, lo + [0, e, 0], lo + [e, 0, 0], hi, hi - [0, e, 0], hi - [e, 0, 0]])
    return Mesh(v, [(0, 1, 2), (3, 4, 5)], [[uv] * 3] * 2, [mat] * 2, ["tie"] * 2)


# Firestorm finds the other files by itself when they carry these endings (lookupLODModelFiles, default settings).
DAE_END = {"high": "", "medium": "_LOD2", "low": "_LOD1", "lowest": "_LOD0", "physics": "_PHYS"}


def dae_name(stem: str, lod: str) -> str:
    return f"{stem}{DAE_END[lod]}.dae"
