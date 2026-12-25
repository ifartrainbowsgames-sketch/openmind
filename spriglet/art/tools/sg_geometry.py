"""Topology primitives for the Spriglet generator. Pure numpy: runs inside and outside Blender.

Every curved part is an all-quad "O-grid" disc (a square patch wrapped in rings), so there
are no pole fans in the editable masters. A closed part is two discs sharing one boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Mesh:
    v: np.ndarray
    f: list = field(default_factory=list)      # vertex index tuples, CCW from outside
    uv: list = field(default_factory=list)     # per face: one (u, v) per corner
    m: list = field(default_factory=list)      # per face: material slot
    part: list = field(default_factory=list)   # per face: paint region name

    @staticmethod
    def join(meshes, slots=None):
        verts, f, uv, m, part, base = [], [], [], [], [], 0
        for i, x in enumerate(meshes):
            verts.append(x.v)
            f += [tuple(int(k) + base for k in q) for q in x.f]
            uv += list(x.uv)
            m += [slots[i]] * len(x.f) if slots is not None else list(x.m)
            part += list(x.part)
            base += len(x.v)
        return Mesh(np.concatenate(verts), f, uv, m, part)

    def triangles(self):
        """Fan-triangulated (vertex ids, uvs, materials, face ids)."""
        t, tuv, tm, tf = [], [], [], []
        for i, q in enumerate(self.f):
            for k in range(1, len(q) - 1):
                t.append((q[0], q[k], q[k + 1]))
                tuv.append((self.uv[i][0], self.uv[i][k], self.uv[i][k + 1]))
                tm.append(self.m[i])
                tf.append(i)
        return np.array(t, int), np.array(tuv, float), np.array(tm, int), np.array(tf, int)

    @property
    def tri_count(self):
        return sum(len(q) - 2 for q in self.f)

    def bounds(self):
        used = np.unique(np.concatenate([np.asarray(q) for q in self.f]))
        return self.v[used].min(0), self.v[used].max(0)

    def normals(self):
        t, _, _, _ = self.triangles()
        p = self.v[t]
        fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n = np.zeros_like(self.v)
        for k in range(3):
            np.add.at(n, t[:, k], fn)
        return unit(n)


def unit(x):
    x = np.asarray(x, float)
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def ogrid(n, r):
    """Unit disc: n x n square core inside r rings. Returns points, CCW quads, CCW boundary ids."""
    m = n + 1
    s = np.linspace(-1, 1, m)
    a, b = np.meshgrid(s, s, indexing="xy")
    disc = np.stack([a * np.sqrt(1 - b * b / 2), b * np.sqrt(1 - a * a / 2)], -1).reshape(-1, 2)
    square = np.stack([a, b], -1).reshape(-1, 2) / np.sqrt(2)
    core = disc if r == 0 else (n / (n + 2 * r)) * 1.08 * (0.6 * disc + 0.4 * square)

    def at(i, j):
        return j * m + i

    quads = [(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for j in range(n) for i in range(n)]
    ring = ([at(i, 0) for i in range(n)] + [at(n, j) for j in range(n)]
            + [at(i, n) for i in range(n, 0, -1)] + [at(0, j) for j in range(n, 0, -1)])
    pts = [core]
    count, inner = len(core), core[ring]
    ang = -0.75 * np.pi + 2 * np.pi * np.arange(4 * n) / (4 * n)
    circle = np.stack([np.cos(ang), np.sin(ang)], -1)
    for j in range(1, r + 1):
        pts.append(inner + (circle - inner) * (j / r))
        new = list(range(count, count + 4 * n))
        for k in range(4 * n):
            q = (k + 1) % (4 * n)
            quads.append((ring[k], new[k], new[q], ring[q]))
        ring, count = new, count + 4 * n
    p = np.concatenate(pts)
    if n % 2:  # odd cores have no vertex on the axes: rotate so tips and notches land on one
        c = np.sqrt(0.5)
        p = p @ np.array([[c, c], [-c, c]])
    return p, quads, ring


def open_disc(n, r, pos, uvmap, mat=0, part="", skirt=None):
    """One disc. pos(ab) -> xyz. skirt(ab_boundary) -> xyz adds a buried closing ring."""
    p, quads, ring = ogrid(n, r)
    v = pos(p)
    f = list(quads)
    uv = [[tuple(uvmap(p[i])) for i in q] for q in quads]
    if skirt is not None:
        base = len(v)
        v = np.concatenate([v, skirt(p[ring])])
        k = len(ring)
        for i in range(k):
            j = (i + 1) % k
            f.append((ring[i], base + i, base + j, ring[j]))
            e0, e1 = p[ring[i]], p[ring[j]]
            uv.append([tuple(uvmap(e0)), tuple(uvmap(e0 * 1.03)), tuple(uvmap(e1 * 1.03)), tuple(uvmap(e1))])
    return Mesh(v, f, uv, [mat] * len(f), [part] * len(f))


def closed_shell(n, rf, rb, pos, uv_front, uv_back, mat=0, part=""):
    """Two discs welded at the rim. pos(ab, side) with side +1 front, -1 back."""
    pf, qf, ringf = ogrid(n, rf)
    pb, qb, ringb = ogrid(n, rb)
    rim_back = set(ringb)
    inside = [i for i in range(len(pb)) if i not in rim_back]
    remap = dict(zip(ringb, ringf))
    for k, i in enumerate(inside):
        remap[i] = len(pf) + k
    v = pos(pf, 1.0)
    if inside:
        v = np.concatenate([v, pos(pb[inside], -1.0)])
    rim = {b: pf[f] for b, f in zip(ringb, ringf)}
    f = list(qf) + [tuple(remap[i] for i in reversed(q)) for q in qb]
    uv = [[tuple(uv_front(pf[i])) for i in q] for q in qf]
    uv += [[tuple(uv_back(rim.get(i, pb[i]))) for i in reversed(q)] for q in qb]
    parts = [part + "_front"] * len(qf) + [part + "_back"] * len(qb)
    return Mesh(v, f, uv, [mat] * len(f), parts)


def fit_bounds(mesh, lo, hi):
    """Affine-fit a LOD to the reference bounds so SL does not shift or scale it on switch."""
    a, b = mesh.bounds()
    s = (np.asarray(hi) - lo) / np.maximum(b - a, 1e-9)
    mesh.v = (mesh.v - a) * s + lo
    return mesh


def edge_report(mesh):
    """(open edges, edges shared by more than two faces, edges whose faces disagree on winding)."""
    use = {}
    for q in mesh.f:
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            use.setdefault((min(a, b), max(a, b)), []).append(a < b)
    opened = [e for e, d in use.items() if len(d) == 1]
    crowded = [e for e, d in use.items() if len(d) > 2]
    flipped = [e for e, d in use.items() if len(d) == 2 and d[0] == d[1]]
    return opened, crowded, flipped


def raster_uv(uv_tris, size):
    """Rasterise UV triangles. Returns triangle id (-1 = empty), barycentrics, and coverage count."""
    ids = np.full((size, size), -1, int)
    bary = np.zeros((size, size, 3))
    hits = np.zeros((size, size), int)
    px = np.asarray(uv_tris, float) * size - 0.5
    for i, (a, b, c) in enumerate(px):
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        x0, y0 = np.maximum(np.ceil(np.min([a, b, c], 0)), 0).astype(int)
        x1, y1 = np.minimum(np.floor(np.max([a, b, c], 0)), size - 1).astype(int)
        if x1 < x0 or y1 < y0:
            continue
        x, y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w1 = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
        w0 = 1 - w1 - w2
        hit = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        strict = (w0 > 1e-3) & (w1 > 1e-3) & (w2 > 1e-3)
        ids[y0:y1 + 1, x0:x1 + 1][hit] = i
        bary[y0:y1 + 1, x0:x1 + 1][hit] = np.stack([w0, w1, w2], -1)[hit]
        hits[y0:y1 + 1, x0:x1 + 1][strict] += 1
    return ids, bary, hits
