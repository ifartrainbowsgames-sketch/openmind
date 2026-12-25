"""Measure the exported package against the contracts. Writes reports/ and the Gate 0 handoff note.

    python tools/validate_package.py      # exit code 1 if any check fails

Reads the finished files (DAE, PNG, JSON), not the generator's intentions. It cannot measure
anything in Second Life: land impact here is an estimate and is labelled as one.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
import build_motion as M  # noqa: E402
import build_textures as T  # noqa: E402
import sg_parts as P  # noqa: E402
import sg_slcost as C  # noqa: E402
from sg_dae import read_dae  # noqa: E402
from sg_geometry import edge_report, raster_uv, unit  # noqa: E402

ART, CFG, LODS = P.ART, P.CFG, P.LODS
PROD, GATE0, REPORTS = ART / "export" / "production", ART / "export" / "gate0", ART / "reports"
SUFFIX, BUDGET = CFG["lod_name_suffix"], CFG["budgets"]
SHORT = {link: link.replace("spriglet_", "") for link in P.LINKS}
CREST_LINK, ACCESSORY_LINK = "spriglet_crest", CFG["accessories"]["link"]
BOX = P.BOX_HI - P.BOX_LO
BOX_TEXT = " x ".join(f"{x:.2f}" for x in BOX) + " m"
EPS = 2e-6                                      # meters; the DAE text carries nine decimals
SIDES = {"front": 0, "three-quarter": 38, "side": 90, "back": 180}


class Report:
    def __init__(self):
        self.rows = []

    def check(self, area, name, ok, measured, required):
        self.rows.append({"area": area, "check": name, "status": "pass" if ok else "FAIL", "measured": measured, "required": required})
        return ok

    def note(self, area, name, measured, status="info"):
        self.rows.append({"area": area, "check": name, "status": status, "measured": measured, "required": ""})

    @property
    def failures(self):
        return [r for r in self.rows if r["status"] == "FAIL"]


# --- geometry helpers -----------------------------------------------------------------------

def area(corners):
    p = corners[..., :3]
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2


def mesh_depth(points, tris):
    """Signed distance to a triangle mesh, positive inside. Inside means winding number above one half."""
    p, (a, b, c) = np.asarray(points, float)[:, None], (tris[None, :, k] for k in range(3))
    va, vb, vc = a - p, b - p, c - p
    la, lb, lc = (np.linalg.norm(x, axis=-1) for x in (va, vb, vc))
    top = np.einsum("ijk,ijk->ij", va, np.cross(vb, vc))
    low = la * lb * lc + (va * vb).sum(-1) * lc + (vb * vc).sum(-1) * la + (vc * va).sum(-1) * lb
    inside = np.arctan2(top, low).sum(1) / (2 * np.pi) > 0.5

    def segment(s, e):
        d = e - s
        t = np.clip(((p - s) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-18), 0, 1)
        return np.linalg.norm(p - s - d * t[..., None], axis=-1)
    dist = np.minimum(np.minimum(segment(a, b), segment(b, c)), segment(c, a))
    n = np.cross(b - a, c - a)
    nn = np.maximum((n * n).sum(-1), 1e-24)
    w = [(np.cross(e - s, p - s) * n).sum(-1) / nn for s, e in ((a, b), (b, c), (c, a))]
    over = (w[0] >= 0) & (w[1] >= 0) & (w[2] >= 0)
    plane = np.abs(((p - a) * n).sum(-1)) / np.sqrt(nn)
    return np.where(over, np.minimum(plane, dist), dist).min(1) * np.where(inside, 1, -1)


def shells(mesh):
    """Vertex sets of the separate closed or open pieces of a component."""
    parent = list(range(len(mesh.v)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for q in mesh.f:
        for k in q[1:]:
            parent[find(k)] = find(q[0])
    groups = {}
    for i in {i for q in mesh.f for i in q}:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def outline(corners, azimuth, size=360, span=0.50):
    """Orthographic silhouette mask from a compass direction, camera level."""
    a = np.radians(azimuth)
    right = np.array([-np.sin(a), np.cos(a), 0])
    p = corners[..., :3]
    return raster_uv(np.stack([(p @ right) / span + 0.5, p[..., 2] / span + 0.05], -1), size)[0] >= 0


def paint_depth(layers, azimuth, base=None, size=300, span=0.50):
    """Hidden-surface removal seen from a compass direction. layers: (corners, is_eye). Returns (depth, kind)."""
    a = np.radians(azimuth)
    out, right = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
    depth, kind = (x.copy() for x in base) if base else (np.full((size, size), -9.0), np.zeros((size, size), int))
    limit = P.EYE_UV_R * P.PROP["eye_iris_diameter_ratio"] / P.PROP["eye_outer_diameter_ratio"]
    for corners, is_eye in layers:
        p = corners[..., :3]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) @ out
        for c in corners[n > 0]:
            px = np.stack([(c[:, :3] @ right) / span + 0.5, c[:, 2] / span + 0.05], -1) * size - 0.5
            x0, y0 = np.maximum(np.ceil(px.min(0)), 0).astype(int)
            x1, y1 = np.minimum(np.floor(px.max(0)), size - 1).astype(int)
            if x1 < x0 or y1 < y0:
                continue
            x, y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            e, f = px[1] - px[0], px[2] - px[0]
            det = e[0] * f[1] - e[1] * f[0]
            w1, w2 = ((x - px[0, 0]) * f[1] - (y - px[0, 1]) * f[0]) / det, (e[0] * (y - px[0, 1]) - e[1] * (x - px[0, 0])) / det
            w = np.stack([1 - w1 - w2, w1, w2], -1)
            z = w @ (c[:, :3] @ out)
            hit = (w >= -1e-6).all(-1) & (z > depth[y0:y1 + 1, x0:x1 + 1])
            depth[y0:y1 + 1, x0:x1 + 1][hit] = z[hit]
            tag = 1 + (np.linalg.norm(w @ c[:, 6:] - 0.5, axis=-1) <= limit) if is_eye else np.zeros(z.shape, int)
            kind[y0:y1 + 1, x0:x1 + 1][hit] = tag[hit]
    return depth, kind


def visible_iris(body, eye, azimuth, base=None):
    """Pixels of eye left in view: (iris, whole eye)."""
    kind = paint_depth(((eye, True),), azimuth, base or paint_depth(((body, False),), azimuth))[1]
    return int((kind == 2).sum()), int((kind > 0).sum())


def iou(a, b):
    return float((a & b).sum() / max((a | b).sum(), 1))


# --- checks ---------------------------------------------------------------------------------

def load(folder, stem):
    """{(link, lod): parsed file} for one export set."""
    return {(link, lod): read_dae(folder / f"{stem.format(link=link, short=SHORT[link])}_{lod}.dae") for link in P.LINKS for lod in LODS}


def check_mesh_file(r, label, nodes, name, materials, bounds_slot):
    """Naming, material order, finite data and exact shared bounds for one file."""
    if not r.check("files", f"{label}: one object, named for the uploader", list(nodes) == [name], ", ".join(nodes), name):
        return None
    m = nodes[name]
    r.check("faces", f"{label}: every material, in face order", m["materials"] == materials, ", ".join(m["materials"]), ", ".join(materials))
    r.check("faces", f"{label}: names sort into face order", sorted(m["materials"]) == m["materials"], "sorted" if sorted(m["materials"]) == m["materials"] else "not sorted",
            "alphabetical")
    c = m["corners"]
    off = float(max(np.abs(c[..., :3].min((0, 1)) - P.BOX_LO).max(), np.abs(c[..., :3].max((0, 1)) - P.BOX_HI).max()))
    r.check("bounds", f"{label}: shared box", off <= EPS, f"off by {off * 1000:.4f} mm", f"{BOX_TEXT} at the D-011 corners")
    clean = np.isfinite(c).all() and np.abs(np.linalg.norm(c[..., 3:6], axis=-1) - 1).max() < 1e-3 and area(c).min() > 1e-10
    r.check("geometry", f"{label}: finite, unit normals, no zero-area triangles", bool(clean), f"smallest triangle {area(c).min() * 1e6:.3f} mm2", "all clean")
    uv = c[..., 6:]
    r.check("uv", f"{label}: UVs inside 0-1", bool(uv.min() >= 0 and uv.max() <= 1), f"{uv.min():.3f} to {uv.max():.3f}", "0 to 1")
    if bounds_slot is not None:
        n = int((m["slots"] == bounds_slot).sum())
        r.check("bounds", f"{label}: bounds face", n == 2, f"{n} triangles", "2 triangles")
    return m


def check_exports(r, prod, gate0):
    for (link, lod), nodes in prod.items():
        check_mesh_file(r, f"{link}_{lod}", nodes, link + SUFFIX[lod], P.FACES[link], P.BOUNDS_SLOT[link])
    for (link, lod), nodes in gate0.items():
        stem = f"spriglet_g0_{SHORT[link]}"
        check_mesh_file(r, f"{stem}_{lod}", nodes, stem + SUFFIX[lod], P.FACES[link], P.BOUNDS_SLOT[link])
    for folder, stem in ((PROD, P.ROOT), (GATE0, "spriglet_g0_body")):
        m = check_mesh_file(r, f"{stem}_physics", read_dae(folder / f"{stem}_physics.dae"), stem + SUFFIX["physics"], P.FACES[P.ROOT][:1], None)
        if m:
            r.check("physics", f"{stem}_physics: box", len(m["slots"]) == 12, f"{len(m['slots'])} triangles", "12 triangles")
    rigged = [k for k, n in {**prod, **gate0}.items() if any(o["joints"] for o in n.values())]
    r.check("files", "no skin weights on the four links", not rigged, f"{len(rigged)} rigged files", "none")
    body = gate0[P.ROOT, "high"]["spriglet_g0_body"]
    for lod in LODS:
        nodes = read_dae(GATE0 / f"spriglet_g0_control_{lod}.dae")
        m = nodes.get("spriglet_g0_control" + SUFFIX[lod])
        same = m is not None and np.array_equal(m["corners"], body["corners"])
        r.check("files", f"spriglet_g0_control_{lod}: High body geometry on one joint", bool(same and m["joints"] == ["mPelvis"]),
                f"joints {m and m['joints']}, geometry {'identical' if same else 'differs'}", "mPelvis, identical to High")


def check_contract(r, manifest):
    """D-011 is newer than the contract manifest. Accept the known old values or the new ones, nothing else."""
    old, new = CFG["shared_bounds_m"]["superseded_size"], [round(float(x), 4) for x in BOX]
    have = manifest["boundsMetres"]
    r.check("contract", "manifest bounds", have in (old, new), have, f"{new} (D-011) or {old} until the manifest is updated")
    ours, theirs = P.FACES[ACCESSORY_LINK], manifest["links"][ACCESSORY_LINK]["faces"]
    r.check("contract", "manifest crest faces", theirs in (ours, ours[:4]), ", ".join(theirs), f"{', '.join(ours)}, or the first four until the manifest is updated")
    if have != new or theirs != ours:
        r.note("contract", "manifest still needs the D-011 update", "see DOC_CORRECTIONS.md", "pending")


def check_visibility(r):
    """Every look shows one face per link and never the bounds face."""
    seen, bad = set(), 0
    for e, k, t, a in itertools.product(range(3), range(3), range(3), (None, *P.ACCESSORIES)):
        shown = P.visible_faces(e, k, t, a)
        bad += set(shown) != set(P.LINKS) or any(shown[x] == P.BOUNDS_SLOT[x] or not 0 <= shown[x] < len(P.FACES[x]) for x in P.LINKS)
        bad += a is not None and P.FACES[ACCESSORY_LINK][shown[ACCESSORY_LINK]] != P.ACCESSORIES[a]
        bad += a is None and shown[CREST_LINK] != k
        seen.add(tuple(shown.values()))
    r.check("accessory", "exactly one crest or accessory face in every look", bad == 0 and len(seen) == 27 + 9 * len(P.ACCESSORIES), f"{len(seen)} distinct looks, {bad} wrong",
            "27 naked looks plus 9 per accessory, one visible face per link")
    slots = [P.FACES[ACCESSORY_LINK].index(m) for m in P.ACCESSORIES.values()]
    r.check("accessory", "faces come after bounds", min(slots) > P.BOUNDS_SLOT[ACCESSORY_LINK] and max(slots) < 8, ", ".join(map(str, slots)), "4, 5, 6: crest numbers stay put, 8 faces at most")


def check_budgets(r, prod):
    table = {}
    for lod in LODS:
        total = 0
        for link in P.LINKS:
            m = prod[link, lod][link + SUFFIX[lod]]
            extra = [P.FACES[link].index(f) for f in P.ACCESSORIES.values()] if link == ACCESSORY_LINK else []
            n = int((~np.isin(m["slots"], [P.BOUNDS_SLOT[link], *extra])).sum())
            if extra:
                k = int(np.isin(m["slots"], extra).sum())
                table.setdefault("accessories", {})[lod] = k
                cap = CFG["accessories"]["max_triangles"][lod]
                r.check("budget", f"three accessories {lod}", k <= cap, k, f"at most {cap}")
            table.setdefault(link, {})[lod] = n
            total += n
            cap = BUDGET["link_max_triangles"][link][lod]
            r.check("budget", f"{link} {lod}", n <= cap, n, f"at most {cap}")
        lo, hi = BUDGET["total_triangles"][lod]
        r.check("budget", f"naked adult {lod}", lo <= total <= hi, total, f"{lo}-{hi}" if lo > 1 else f"at most {hi}")
        table.setdefault("naked adult", {})[lod] = total
        table.setdefault("total", {})[lod] = total + table["accessories"][lod]
    return table


def check_shape(r, prod):
    want = {"X": P.D, "Y": P.W, "Z": P.H}
    tol = CFG["dimensions_m"]["tolerance_ratio"]
    solid = {}
    for lod in LODS:
        m = prod[P.ROOT, lod][P.ROOT + SUFFIX[lod]]
        c = m["corners"][m["slots"] == 0][..., :3]
        solid[lod] = c
        size = c.max((0, 1)) - c.min((0, 1))
        r.check("shape", f"body size, {lod}", all(abs(s / w - 1) <= tol for s, w in zip(size, want.values())),
                " x ".join(f"{x:.3f}" for x in size) + " m", f"{P.D:.3f} x {P.W:.3f} x {P.H:.3f} m, within {tol:.0%}")
    need = CFG["embed_min_m"]
    for name, (link, _, allele) in P.component_index().items():
        if allele is None:
            continue
        worst, floating, exposed = 9.0, 0, 0
        extra = allele in P.ACCESSORIES                       # drape over the head, so the Lowest shape only covers it
        levels = LODS[:-1] if extra else LODS
        for lod in levels:
            m = P.component(name, lod)
            used = np.unique(np.concatenate([np.asarray(q) for q in m.f]))
            depth = np.full(len(m.v), -9.0)
            depth[used] = mesh_depth(m.v[used], solid[lod])
            worst = min(worst, float(depth.max()))
            groups = shells(m)
            for g in groups:                       # each piece must enter the body or touch a sibling piece
                others = [i for h in groups if h is not g for i in h]
                gap = min((np.linalg.norm(m.v[g][:, None] - m.v[others][None], axis=-1).min() if others else 9.0), 9.0)
                floating += depth[g].max() < 0 and gap > 0.006
            if lod != "lowest" and not (extra and lod == "low"):
                exposed += sum(depth[i] < 0 for i in {i for e in edge_report(m)[0] for i in e})
        r.check("shape", f"{name}: embedded at {'High to Low' if extra else 'every LOD'}", worst >= need, f"{worst * 1000:.1f} mm at the shallowest LOD", f"at least {need * 1000:.0f} mm")
        r.check("shape", f"{name}: no loose piece, no open rim showing", floating == 0 and exposed == 0,
                f"{floating} loose, {exposed} exposed rim vertices", "0 and 0")
    crowded = flipped = holes = 0
    for lod in LODS:
        for name, (link, slot, m) in P.components(lod).items():
            o, c, f = edge_report(m)
            crowded += len(c)
            flipped += len(f)
            holes += len(o) if link == P.ROOT and slot == 0 and lod in ("high", "medium") else 0
    r.check("geometry", "clean topology in every component", crowded == flipped == 0, f"{crowded} crowded, {flipped} flipped edges", "0 and 0")
    r.check("geometry", "body watertight at High and Medium", holes == 0, f"{holes} open edges", "0")


def check_proportions(r, prod):
    m = P.component(P.ROOT, "high")
    tri, _, _, tf = m.triangles()
    part = np.array(m.part)[tf]
    order = np.argsort(m.v[tri][:, :, 0].mean(1))               # paint back to front, seen from +X
    c = m.v[tri][order]
    ids, bary, _ = raster_uv(np.stack([c[..., 1] / 0.46 + 0.5, c[..., 2] / 0.46 + 0.05], -1), 500)
    seen = ids >= 0
    p = (c[ids[seen]] * bary[seen][..., None]).sum(1)
    belly = T.belly_mask(p) * np.char.startswith(part[order][ids[seen]], "shell")
    lo, hi = P.PROP["belly_front_ratio"]
    ratio = float((belly > 0.5).mean())
    r.check("proportion", "cream belly share of the front", lo <= ratio <= hi, f"{ratio:.1%}", f"{lo:.0%}-{hi:.0%} (direction: about 48%)")
    ids_of = lambda key: np.unique(tri[np.char.startswith(part, key)])  # noqa: E731
    shell, foot, arm = (m.v[ids_of(k)] for k in ("shell", "foot", "arm"))
    over = float((np.abs(foot[:, 1]).max() - np.abs(shell[:, 1]).max()) / P.W)
    r.check("proportion", "feet beyond the silhouette, each side", over <= P.PROP["foot_overhang_ratio_max"], f"{max(over, 0):.1%}", "at most 4%")
    low = float(arm[:, 2].min() / P.H)
    r.check("proportion", "forelegs end above the lowest 20%", low >= P.PROP["foreleg_min_height_ratio"], f"{low:.1%} of body height", "at least 20%")
    for name, (link, _, _) in P.component_index().items():
        if link == "spriglet_tail" and "bounds" not in name:
            a, b = P.component(name, "high").bounds()
            r.check("proportion", f"{name} width", (b - a)[1] / P.W <= P.PROP["tail_width_ratio_max"] + 1e-6, f"{(b - a)[1] / P.W:.1%} of body width", "at most 24%")
    eye = P.component("spriglet_eye_l_round", "high")
    r.note("proportion", "eye", f"iris {P.PROP['eye_iris_diameter_ratio']:.0%} and rim {P.PROP['eye_outer_diameter_ratio']:.0%} of body height, "
           f"centers {2 * P.eye_frame()[0][1] / P.W:.0%} of body width apart; rim top at {eye.bounds()[1][2]:.3f} m")


def check_silhouettes(r, prod):
    faces = {}
    for (link, lod), nodes in prod.items():
        m = nodes[link + SUFFIX[lod]]
        for slot in set(m["slots"].tolist()) - {P.BOUNDS_SLOT[link]}:
            faces[lod, link, slot] = {v: outline(m["corners"][m["slots"] == slot], az) for v, az in SIDES.items()}
    out = {}
    for lod in LODS[1:]:
        worst = (2.0, "")
        for e, k, t in itertools.product(range(3), repeat=3):
            pick = ((P.ROOT, 0), ("spriglet_eyes", e), ("spriglet_crest", k), ("spriglet_tail", t))
            for v in SIDES:
                a, b = (np.logical_or.reduce([faces[level, link, s][v] for link, s in pick]) for level in ("high", lod))
                worst = min(worst, (iou(a, b), f"{v}, traits {e}{k}{t}"))
        need = BUDGET["silhouette_iou_min"][lod]
        out[lod] = worst[0]
        r.check("silhouette", f"{lod} against High, worst of 27 combinations x 4 views", worst[0] >= need, f"{worst[0]:.3f} ({worst[1]})", f"at least {need}")
    def part(link, lod, slot):
        m = prod[link, lod][link + SUFFIX[lod]]
        return m["corners"][m["slots"] == slot]
    looks = ("front", "three-quarter")
    base = {(lod, v): paint_depth(((part(P.ROOT, lod, 0), False),), SIDES[v]) for lod in LODS for v in looks}
    eyes = {(slot, lod): [visible_iris(None, part("spriglet_eyes", lod, slot), SIDES[v], base[lod, v]) for v in looks]
            for slot in range(3) for lod in LODS}
    for slot, allele in enumerate(P.VARIANTS["spriglet_eyes"]):
        for lod in LODS[1:]:
            iris, whole = ([a[k] / b[k] for a, b in zip(eyes[slot, lod], eyes[slot, "high"])] for k in (0, 1))
            ok = all(0.6 <= x <= 1.4 for x in iris) and (lod == "lowest" or all(x >= 0.7 for x in whole))
            r.check("silhouette", f"{allele} eyes stay readable, {lod}", ok, "iris " + " / ".join(f"{x:.0%}" for x in iris) + ", whole eye "
                    + " / ".join(f"{x:.0%}" for x in whole) + " of High (front / three-quarter)", "iris 60-140%, whole eye at least 70% above lowest")
    for name, material in P.ACCESSORIES.items():
        slot = P.FACES[ACCESSORY_LINK].index(material)
        shown, match = {}, {}
        for lod in LODS:
            worn = part(ACCESSORY_LINK, lod, slot)
            left = [visible_iris(None, part("spriglet_eyes", lod, 0), SIDES[v], paint_depth(((worn, False),), SIDES[v], base[lod, v]))[0] for v in looks]
            shown[lod] = min(x / y[0] for x, y in zip(left, eyes[0, lod]))
            pick = lambda level, v: np.logical_or.reduce([faces[level, k, s][v] for k, s in ((P.ROOT, 0), ("spriglet_eyes", 0), (ACCESSORY_LINK, slot), ("spriglet_tail", 0))])  # noqa: E731
            match[lod] = min(iou(pick("high", v), pick(lod, v)) for v in SIDES)
        r.check("accessory", f"{name}: eyes stay clear", all(shown[k] >= 0.85 for k in LODS[:3]) and shown["lowest"] >= 0.5,
                ", ".join(f"{k} {x:.0%}" for k, x in shown.items()) + " of the iris", "at least 85%, lowest 50%")
        need = CFG["accessories"]["silhouette_iou_min"]
        r.check("accessory", f"{name}: silhouette against High", all(match[k] >= need[k] for k in need), ", ".join(f"{k} {match[k]:.3f}" for k in need),
                ", ".join(f"{k} {x:g}" for k, x in need.items()))
    for link in ("spriglet_crest", "spriglet_tail"):
        for slot, allele in enumerate(P.VARIANTS[link]):
            peek = {lod: max(int((faces[lod, link, slot][v] & ~faces[lod, P.ROOT, 0][v]).sum()) for v in SIDES) for lod in LODS}
            keep = min(peek[lod] / peek["high"] for lod in LODS[1:])
            r.check("silhouette", f"{SHORT[link]} {allele} still breaks the outline at every LOD", keep >= 0.4,
                    f"{keep:.0%} of its High area at worst", "at least 40%")
    return out


def check_uv(r, prod):
    size = 1024
    m = P.component(P.ROOT, "high")
    _, tuv, _, tf = m.triangles()
    ids, _, hits = raster_uv(tuv, size)
    r.check("uv", "body atlas overlap", int((hits > 1).sum()) == 0, f"{int((hits > 1).sum())} texels", "0")
    names = np.array(m.part)[tf]
    label = np.zeros((size, size), int)
    islands = sorted(set(names.tolist()))
    for i, n in enumerate(islands, 1):
        label[np.isin(ids, np.flatnonzero(names == n))] = i
    gap = size
    for i in range(1, len(islands) + 1):
        d = ndimage.distance_transform_edt(label != i)
        gap = min(gap, float(d[(label != i) & (label > 0)].min()))
    y, x = np.nonzero(label)
    edge = int(min(x.min(), y.min(), size - 1 - x.max(), size - 1 - y.max()))
    pad = BUDGET["uv_padding_px_at_1024"]
    r.check("uv", "body atlas island padding", gap - 1 >= pad and edge >= pad, f"{gap - 1:.0f} px between islands, {edge} px to the edge", f"at least {pad} px at 1024")
    r.note("uv", "body atlas use", f"{(label > 0).mean():.0%} of texels, {len(islands)} islands")
    rows = {"spriglet_crest": ("spriglet_crest", (0, 1, 2)), "spriglet_tail": ("spriglet_tail", (0, 1, 2)),
            "accessory": (ACCESSORY_LINK, [P.FACES[ACCESSORY_LINK].index(m) for m in P.ACCESSORIES.values()])}
    for row, (link, slots) in rows.items():
        worst = 9.0
        for lod in LODS:
            f = prod[link, lod][link + SUFFIX[lod]]
            for i, slot in enumerate(slots):
                u0, v0, du, dv = P.accent_cell(row, i)
                uv = f["corners"][f["slots"] == slot][..., 6:]
                worst = min(worst, float(min(uv[..., 0].min() - u0, u0 + du - uv[..., 0].max(), uv[..., 1].min() - v0, v0 + dv - uv[..., 1].max())))
        r.check("uv", f"{row}: each variant inside its own atlas cell", worst * size >= pad / 2, f"{worst * size:.0f} px margin at 1024 scale",
                f"at least {pad // 2} px, so neighbours are {pad} px apart")


def read_png(path):
    return np.asarray(Image.open(path).convert("RGB"), float)


def check_textures(r):
    t, manifest = CFG["textures"], P.MANIFEST["textures"]
    want = {}
    for template, size in ((manifest["spriglet_body"], (t["body_px"],) * 2), (manifest["spriglet_eyes"], tuple(t["eye_sheet_px"])),
                           (manifest["spriglet_crest"], (t["accents_px"],) * 2)):
        want.update({n: size for n, _ in T.expand(template)})
    have = {p.stem: Image.open(p).size for p in (ART / "textures").glob("*.png")}
    r.check("texture", "names and sizes match the contract", have == want, f"{len(have)} files, {len(set(have.items()) ^ set(want.items()))} differences", f"{len(want)} files")
    r.check("texture", "textures on one naked adult", len(set(manifest.values())) <= 3, len(set(manifest.values())), "at most 3")
    direction = (ART.parents[1] / "docs" / "spriglet" / "visual-direction.md").read_text("utf-8")
    anchor = {m[0].lower().replace(" ", "-"): T.rgb(m[1]) * 255 for m in re.findall(r"\| (?:Body|Belly) \| ([\w ]+?) \| `(#\w{6})` \|", direction)}
    canvas = T.BodyCanvas(256)
    p, belly = canvas.p, T.belly_mask(canvas.p)
    zone = {"skin": canvas.zone["shell"] & (belly < 0.01) & (p[:, 2] > 0.05) & (p[:, 2] < 0.30), "belly": canvas.zone["shell"] & (belly > 0.99) & (p[:, 2] > 0.05)}
    clear = next(k for k, v in P.ALLELES["PT"].items() if v == "clear")
    for bc, color in P.ALLELES["BC"].items():
        name = manifest["spriglet_body"].replace("{BC}", bc).replace("{PT}", clear)
        img = np.asarray(Image.open(ART / "textures" / f"{name}.png").convert("RGB").resize((256, 256), Image.BOX), float)[::-1][canvas.filled]
        off = [float(np.abs(img[zone[z]].mean(0) - anchor[a]).max()) for z, a in (("skin", color), ("belly", "warm-cream"))]
        r.check("texture", f"{color}: average color near the approved anchor", max(off) <= 12, f"skin off by {off[0]:.0f}, belly by {off[1]:.0f} levels", "at most 12 of 255 levels")
    b = CFG["blink_sheet"]
    sheets = [ART / "textures" / f"{n}.png" for n, _ in T.expand(manifest["spriglet_eyes"])] + [GATE0 / "spriglet_g0_blink.png"]
    for path in sheets:
        img = read_png(path)
        h, w = img.shape[0] // b["rows"], img.shape[1] // b["columns"]
        frame = [img[i // b["columns"] * h:, i % b["columns"] * w:][:h, :w] for i in range(b["rows"] * b["columns"])]
        shut = [i for i, f in enumerate(frame) if np.abs(f - frame[0]).mean() > 1]
        r.check("texture", f"{path.stem}: closed frames", shut == b["closed_frames"] and img.shape == (512, 1024, 3), f"frames {shut}, {img.shape[1]} x {img.shape[0]}",
                f"frames {b['closed_frames']}, 1024 x 512")
    pt = {v: k for k, v in P.ALLELES["PT"].items()}
    covered = T.raster_uv(P.component(P.ROOT, "high").triangles()[1], 512)[0] >= 0

    def half(bc, pattern):
        n = manifest["spriglet_body"].replace("{BC}", bc).replace("{PT}", pt[pattern])
        return np.asarray(Image.open(ART / "textures" / f"{n}.png").convert("RGB").resize((512, 512), Image.BOX), float)[::-1]
    for bc, color in P.ALLELES["BC"].items():
        base, marks = half(bc, "clear"), {}
        for pattern in ("spots", "bands", "freckles"):
            d = np.abs(half(bc, pattern) - base).mean(-1)[covered]
            marks[pattern] = (float((d > 12).mean()), float(np.percentile(d, 99.5)))
        r.check("texture", f"{color}: patterns still visible at 512 px", all(v[1] >= 20 for v in marks.values()),
                ", ".join(f"{k} {v[1]:.0f} levels, {v[0]:.0%} of skin" for k, v in marks.items()), "strongest marks at least 20 of 255 levels")
    size = {}
    for pattern in ("spots", "freckles"):                      # size of a mark, measured on the texture
        d = np.zeros((512, 512))
        d[covered] = np.abs(half("BC01", pattern) - half("BC01", "clear")).mean(-1)[covered]
        lab, n = ndimage.label(d > 15)
        counts = np.bincount(lab.ravel())[1:]
        size[pattern] = float(np.median(counts[counts > 6]))
    r.check("texture", "spots and freckles are easy to tell apart", size["spots"] >= 6 * size["freckles"],
            f"median mark {size['spots']:.0f} px against {size['freckles']:.0f} px at 512", "spots at least 6 times larger")


def check_blend(r, info):
    objs = info["objects"]
    r.check("source", "metric scene at unit scale 1", info["unit_system"] == "METRIC" and abs(info["unit_scale"] - 1) < 1e-6, f"{info['unit_system']}, {info['unit_scale']:g}", "METRIC, 1")
    moved = [o["name"] for o in objs if max(map(abs, (*o["location"], *o["rotation"], *(s - 1 for s in o["scale"])))) > 1e-6]
    r.check("source", "applied transforms", not moved, f"{len(moved)} objects off", "0")
    rigged = [o["name"] for o in objs if o["armature"] or o["vertex_groups"]]
    r.check("source", "no skeleton or weights", not rigged and info["armatures"] == 0, f"{len(rigged)} rigged objects, {info['armatures']} armatures", "none")
    want = {f"{n}_{lod}" for n in P.component_index() for lod in LODS} | {"spriglet_body_physics"}
    names = {o["name"] for o in objs}
    r.check("source", "every component at every LOD", names == want, f"{len(names)} meshes, {len(names ^ want)} differences", f"{len(want)} meshes")
    r.check("source", "stable names", all(re.fullmatch(r"spriglet_[a-z0-9_]+", n) for n in [*names, *info["anchors"]]), "lower snake case" , "spriglet_ prefix, lower snake case")
    r.check("source", "editable masters", sum(o["ngons"] for o in objs) == 0 and all(o["uv_layers"] == 1 for o in objs),
            f"{sum(o['quads'] for o in objs)} quads, {sum(o['tris'] for o in objs)} triangles, {sum(o['ngons'] for o in objs)} n-gons", "no n-gons, one UV map each")
    r.check("source", "accessory anchor present", CFG["accessory_anchor"]["name"] in info["anchors"], ", ".join(info["anchors"]), CFG["accessory_anchor"]["name"])


def estimate_cost(r, sets):
    out = {}
    for label, prod, stem in sets:
        radius = float(np.linalg.norm(P.BOX_HI - P.BOX_LO) / 2)
        links, total = {}, 0.0
        for link in P.LINKS:
            size = {}
            for lod in LODS:
                m = prod[link, lod][stem.format(link=link, short=SHORT[link]) + SUFFIX[lod]]
                size[lod] = C.lod_bytes(m["corners"], m["slots"], P.BOX_LO, P.BOX_HI)[0]
            w = C.download_weight(size, radius)
            links[link] = {"bytes": size, "download": round(w["weight"], 3), "by_lod": {k: round(v, 3) for k, v in w["weight_by_lod"].items()}}
            total += w["weight"]
        server = C.server_weight(len(P.LINKS), P.MANIFEST["residentScripts"])
        li = C.land_impact(total, server)
        bare = {}
        for lod in LODS:
            m = prod[ACCESSORY_LINK, lod][stem.format(link=ACCESSORY_LINK, short=SHORT[ACCESSORY_LINK]) + SUFFIX[lod]]
            keep = m["slots"] <= P.BOUNDS_SLOT[ACCESSORY_LINK]
            bare[lod] = C.lod_bytes(m["corners"][keep], m["slots"][keep], P.BOX_LO, P.BOX_HI)[0]
        share = links[ACCESSORY_LINK]["download"] - C.download_weight(bare, radius)["weight"]
        r.note("cost", f"{label}: accessory share of download", f"{share:.2f}")
        out[label] = {"accessory_share": round(share, 3), "links": links, "download": round(total, 3), "server": server, "estimated_land_impact": li}
        r.check("cost", f"{label}: ESTIMATED land impact", li < CFG["land_impact_fail_at"], f"{li} (download {total:.2f}, server {server:.2f}, physics not modelled)",
                f"target {P.MANIFEST['landImpact']['target']}, waiver {P.MANIFEST['landImpact']['waiver']}, fails at {CFG['land_impact_fail_at']}")
    r.note("cost", "land impact measured in Second Life", "not measured: Gate 0 is open until the human operator uploads", "not measured")
    return out


def check_motion(r, doc):
    need = {"idle_breathe", "idle_blink", "idle_look", "hop_forward", "eat", "sleep", "happy", "breed_nuzzle"}
    clips = {c["name"]: c for c in doc["clips"]}
    r.check("motion", "all eight behaviors", need <= set(clips), ", ".join(sorted(clips)), ", ".join(sorted(need)))
    limits = {"idle_breathe": (4, 6), "idle_breathe_b": (4, 6), "idle_look": (5, 8), "hop_forward": (0.8, 1.2), "eat": (2, 3), "sleep": (5, 8), "happy": (1.5, 2.5), "breed_nuzzle": (3, 4)}
    for n, (lo, hi) in limits.items():
        r.check("motion", f"{n}: duration", lo <= clips[n]["duration_s"] <= hi, f"{clips[n]['duration_s']:.2f} s", f"{lo:g}-{hi:g} s")
    b = CFG["blink_sheet"]
    n, shut = b["columns"] * b["rows"], b["closed_frames"]
    gaps = [((y - x) % n) / b["fps"] for x, y in zip(shut, shut[1:] + shut[:1])]
    r.check("motion", "idle_blink: time between blinks", all(3 <= g <= 5 for g in gaps) and len(set(gaps)) > 1, ", ".join(f"{g:.2f} s" for g in gaps), "3-5 s, uneven")
    for c in clips.values():
        if not c["segments"]:
            continue
        bad, sink, lift = [], 0.0, 0.0
        for s in c["segments"]:
            rows = s.get("keys", s.get("steps"))
            if s["type"] == "keyframed":
                bad += [k for k in rows if k["frames"] < M.MIN_KEY or abs(k["seconds"] * 45 - k["frames"]) > 1e-3]
                bad += [k for k in rows if k["size"] != rows[0]["size"]]                  # no resizing while keyframed motion runs
            heights = [M.lowest_point(k) for k in rows]
            sink = min([sink, *heights])
            lift = max([lift, *heights])
        last = (c["segments"][-1].get("keys") or c["segments"][-1]["steps"])[-1]
        home = [0.25, 0, 0] if c["name"] == "hop_forward" else [0, 0, 0]
        rest = [0.93] * 3 if c["name"] == "sleep" else [1.0] * 3
        ends = np.allclose(last["offset"][:2], home[:2]) and np.allclose(last["rotation"], [0, 0, 0, 1]) and abs(last["size"][2] - rest[2]) < 1e-9
        ends = ends and abs(last["offset"][2] - BOX[2] / 2 * (rest[2] - 1)) < 2e-5
        r.check("motion", f"{c['name']}: valid keys, ends where it should", not bad and ends, f"{len(bad)} bad keys, ends {'at rest' if ends else 'away from rest'}",
                "keys at least 6/45 s, constant size while keyframed, exact end pose")
        r.check("motion", f"{c['name']}: stays on the floor", sink >= -0.004 and (lift <= 0.004 or c["name"] in ("hop_forward", "happy")),
                f"sinks {-sink * 1000:.1f} mm, lifts {lift * 1000:.1f} mm", "at most 4 mm either way, except hops")
        if c["name"].startswith("idle"):
            rate = c["scripted_pose_batches"] / c["duration_s"]
            r.check("motion", f"{c['name']}: scripted poses", rate <= 1, f"{rate:.2f} per second", "at most 1 per second")


# --- output ---------------------------------------------------------------------------------

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_manifest():
    files = [p for d in ("config", "export", "motion", "source", "textures", "tools", "tests") for p in sorted((ART / d).rglob("*"))
             if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".blend1" and p.name != "HANDOFF.md"]
    return {"schema": "spriglet.art.package/1", "status": "Production candidate. Gate 0 open. Nothing uploaded.",
            "files": {p.relative_to(ART).as_posix(): {"bytes": p.stat().st_size, "sha256": digest(p)} for p in files}}


def switch_distances(factor):
    """Expected LOD change distances for the shared box, scaled from the spike's T3 table."""
    radius = float(np.linalg.norm(BOX) / 2)
    return [radius * factor / x for x in CFG["lod_switch_ratios"]]


def face_table():
    """What the script needs to show one look."""
    return {"schema": "spriglet.art.faces/1", "rule": "One face per link is opaque. All others, and every bounds face, stay transparent. An accessory replaces the crest.",
            "bounds_size_m": [round(float(x), 4) for x in BOX], "pivot_m": [round(float(x), 4) for x in (P.BOX_LO + P.BOX_HI) / 2],
            "faces": P.FACES, "always_hidden": P.BOUNDS_SLOT, "traits": {g: v for g, v in P.MANIFEST["faceVariants"].items()},
            "accessories": {a: {"link": ACCESSORY_LINK, "face": P.FACES[ACCESSORY_LINK].index(m)} for a, m in P.ACCESSORIES.items()}}


def handoff(table, cost, blink):
    head = "| Mesh | " + " | ".join(x.capitalize() for x in LODS) + " |\n| --- |" + " ---: |" * 4
    rows = "\n".join(f"| `{SHORT[k]}` | " + " | ".join(str(table[k][lod] + 2 + (table['accessories'][lod] if k == ACCESSORY_LINK else 0)) for lod in LODS) + " |" for k in P.LINKS)
    both = " | ".join(str(table["total"][lod] + 2 * len(P.LINKS)) for lod in LODS)
    files = "\n".join(f"- `{p.name}`" for p in sorted(GATE0.glob("spriglet_g0_*")))
    faces = "\n".join(f"| `{SHORT[k]}` | " + ", ".join(f"{i} `{f}`" for i, f in enumerate(v)) + " |" for k, v in P.FACES.items())
    dist = "\n".join(f"| {f:g} | " + " | ".join(f"{d:.1f} m" for d in switch_distances(f)) + " |" for f in (1.125, 2.0))
    size, pivot = " x ".join(f"{x:.3f}" for x in BOX), ", ".join(f"{x:g}" for x in ((P.BOX_LO + P.BOX_HI) / 2).round(4))
    half = BOX[2] / 2
    return f"""# Gate 0 handoff note: 3D files

Generated by `tools/validate_package.py`. Follow the operator steps in `docs/spriglet/gate-0-spike.md`. Where they differ, this note is newer: it applies decision D-011.

**Nothing here has been uploaded.** These files passed offline checks only. No Second Life uploader has read them yet.

## Changed by D-011

| Item | Old value in the spike | Use this |
| --- | --- | --- |
| Dimensions of every mesh | 0.400 x 0.360 x 0.400 m | **{size} m** |
| Rest size constant in the script | (0.40, 0.36, 0.40) | ({', '.join(f'{x:.2f}' for x in BOX)}) |
| Pivot | (-0.04, 0, 0.20) | ({pivot}) |
| Crest link | 4 faces | 7 faces. 4, 5, and 6 are accessories |
| Reuse | Throwaway only | These files may be refined and reused |

If a mesh shows other dimensions in the uploader, stop and return the files.

Squash root shift is now `{half:g} m x (Z size - 1)`: {half * -0.10 * 1000:.1f} mm for the crouch, {half * -0.14 * 1000:.1f} mm for the landing squash, and +{half * 0.04 * 1000:.1f} mm for the overshoot.

## Faces

| Mesh | Face numbers |
| --- | --- |
{faces}

Show exactly one face on each mesh and hide the rest, always including `bounds`. **On the crest, show either one crest or one accessory, never both.** At rest the accessories are hidden. For T6, also check faces 4, 5, and 6 with one crest hidden behind each. `export/face_table.v1.json` holds the same table for the script.

The accessories are low-detail placeholders. They are here so T1 measures the cost of the finished product. Do not judge their looks in T8.

## Triangles, including the two `bounds` triangles

{head}
{rows}
| Total | {both} |

The physics file is a 12-triangle box. Each control file repeats the High body.

## Expected LOD change distances for T3

| LOD factor | High to Medium | Medium to Low | Low to Lowest |
| ---: | ---: | ---: | ---: |
{dist}

## Estimated cost

- Total download weight of about {cost['download']:.1f}, of which the accessories are about {cost['accessory_share']:.1f}. That rounds to {cost['estimated_land_impact']} land impact with one script.
- T1 replaces this estimate. Physics weight is not included.

## Blink texture

Closed eyes are on frames {blink[0]} and {blink[1]}.

## Not in this folder

The systems lead supplies the creature script, probe script, filler script, command channel, and probe instructions.

## Files

{files}
"""


def markdown(doc):
    counts = doc["summary"]
    lines = ["# Spriglet 3D package validation", "", "Generated by `tools/validate_package.py`. Do not edit by hand.", "",
             f"**{counts['pass']} checks pass, {counts['fail']} fail.** These are offline checks. Land impact is an estimate; nothing has been uploaded to Second Life.", ""]
    bad = [r for r in doc["checks"] if r["status"] == "FAIL"]
    if bad:
        lines += ["## Failures", ""] + [f"- **{r['area']}: {r['check']}** measured {r['measured']}; required {r['required']}" for r in bad] + [""]
    lines += ["## Triangles per link, without bounds triangles", "", "| Link | " + " | ".join(LODS) + " |", "| --- |" + " ---: |" * 4]
    lines += [f"| {k} | " + " | ".join(str(v[lod]) for lod in LODS) + " |" for k, v in doc["triangles"].items()]
    lines += ["", "## Estimated download weight", "", "| Set | " + " | ".join(SHORT.values()) + " | Total | Server | Estimated LI |", "| --- |" + " ---: |" * 7]
    lines += [f"| {k} | " + " | ".join(f"{x['download']:.2f}" for x in v["links"].values()) + f" | {v['download']:.2f} | {v['server']:.2f} | {v['estimated_land_impact']} |"
              for k, v in doc["cost_estimate"].items()]
    for a in dict.fromkeys(r["area"] for r in doc["checks"]):
        lines += ["", f"## {a.capitalize()}", "", "| Check | Status | Measured | Required |", "| --- | --- | --- | --- |"]
        rows = [r for r in doc["checks"] if r["area"] == a]
        lines += [f"| {r['check']} | {r['status']} | {r['measured']} | {r['required']} |" for r in rows]
    return "\n".join(lines) + "\n"


def validate():
    r = Report()
    for folder, count in ((PROD, 17), (GATE0, 21)):
        n = len(list(folder.glob("*.dae")))
        r.check("files", f"{folder.name}: file count", n == count, n, count)
    prod, gate0 = load(PROD, "{link}"), load(GATE0, "spriglet_g0_{short}")
    check_exports(r, prod, gate0)
    check_contract(r, P.MANIFEST)
    check_visibility(r)
    table = check_budgets(r, prod)
    check_shape(r, prod)
    check_proportions(r, prod)
    silhouettes = check_silhouettes(r, prod)
    check_uv(r, prod)
    check_textures(r)
    check_blend(r, json.loads((REPORTS / "blend_inspection.json").read_text("utf-8")))
    cost = estimate_cost(r, (("production", prod, "{link}"), ("gate0", gate0, "spriglet_g0_{short}")))
    check_motion(r, json.loads((ART / "motion" / "motion_tables.v1.json").read_text("utf-8")))
    count = lambda s: sum(x["status"] == s for x in r.rows)  # noqa: E731
    return r, {"schema": "spriglet.art.validation/1", "scope": "Offline checks of exported files. Nothing was uploaded to Second Life.",
               "summary": {"pass": count("pass"), "fail": count("FAIL"), "not_measured": count("not measured")},
               "triangles": table, "silhouette_iou_worst": {k: round(v, 4) for k, v in silhouettes.items()}, "cost_estimate": cost, "checks": r.rows}


def main():
    r, doc = validate()
    REPORTS.mkdir(exist_ok=True)

    def put(path, text):
        path.write_text(text, "utf-8", newline="\n")
    put(REPORTS / "validation_report.json", json.dumps(doc, indent=1, default=str) + "\n")
    put(REPORTS / "validation_report.md", markdown(doc))
    put(GATE0 / "HANDOFF.md", handoff(doc["triangles"], doc["cost_estimate"]["gate0"], CFG["blink_sheet"]["closed_frames"]))
    put(ART / "export" / "face_table.v1.json", json.dumps(face_table(), indent=1) + "\n")
    put(REPORTS / "package_manifest.json", json.dumps(package_manifest(), indent=1) + "\n")
    for x in r.failures:
        print(f"FAIL {x['area']}: {x['check']} | measured {x['measured']} | required {x['required']}")
    print(doc["summary"])
    return 1 if r.failures else 0


if __name__ == "__main__":
    sys.exit(main())
