"""Write alpha/parts/*.dae, alpha/layout.json, alpha/look_table.json and alpha/work/report.json.

    python tools/alpha_export.py

Geometry is written around each link's pivot. Physics for the body is a convex hull with the same bounding box;
the other links get a box of their own size, because the uploader stretches physics to the visual box. Set those
links to physics shape None in world.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402

import alpha_shapes as S  # noqa: E402
import sg_slcost as C  # noqa: E402
from alpha_kit import dae_name  # noqa: E402
from sg_dae import read_dae, write_dae  # noqa: E402
from sg_geometry import Mesh  # noqa: E402

OUT = S.ALPHA / "parts"
SHOW = {"skin": (.7, .7, .3), "belly": (1, .86, .68), "pattern": (1, .95, .8), "outline": (.2, .1, .05)}


def tidy(corners, slots):
    """Drop triangles without area: the uploader rejects them."""
    p = corners[..., :3]
    area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    ok = area > 1e-8
    return corners[ok], slots[ok], int((~ok).sum())


def squeeze(corners, slots, steps):
    """Lowest LOD: round normals and texture coordinates so the block compresses. Positions stay exact."""
    c = corners.copy()
    c[..., 3:6] = np.round(c[..., 3:6] * steps) / steps
    n = np.linalg.norm(c[..., 3:6], axis=-1, keepdims=True)
    c[..., 3:6] = c[..., 3:6] / np.maximum(n, 1e-9)
    tiny = np.linalg.norm(p_span(corners), axis=-1) < .003
    c[tiny, :, 3:6] = [0, 0, -1]
    c[tiny, :, 6:] = c[tiny, :1, 6:]
    return c, slots


def p_span(c):
    return c[..., :3].max(1) - c[..., :3].min(1)


def box(half):
    x, y, z = zip(-half, half)
    v = np.array([(x[i], y[j], z[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)])
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return Mesh(v, f, [[(0, 0), (1, 0), (1, 1), (0, 1)]] * 6, [0] * 6, ["physics"] * 6)


def hull(points, half):
    """About 20 corners of the body, pushed out so the hull has exactly the body's bounding box."""
    d = np.array([(np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)) for e in np.radians([-50, 0, 48]) for a in np.arange(6) * np.pi / 3])
    v = np.array([points[(points @ k).argmax()] for k in d])
    v = (v - (v.max(0) + v.min(0)) / 2) / ((v.max(0) - v.min(0)) / 2) * half
    h = ConvexHull(np.unique(np.round(v, 5), axis=0))
    f = [tuple(t) if np.cross(h.points[t[1]] - h.points[t[0]], h.points[t[2]] - h.points[t[0]]) @ h.points[t[0]] > 0 else tuple(t[::-1]) for t in h.simplices]
    return Mesh(h.points, f, [[(0, 0), (1, 0), (0, 1)]] * len(f), [0] * len(f), ["physics"] * len(f))


def link_job(link):
    pivot, half = S.joints()[link]
    mats = [(f"{link}_f{i}_{n}", SHOW.get(n, (.8, .8, .8))) for i, n in enumerate(S.FACES[link])]
    rep = {"pivot": pivot.tolist(), "size": (2 * half).tolist(), "lods": {}, "bytes": {}, "faces": {}}
    for lod in S.LODS:
        corners, slots = S.pack(S.BUILD[link](lod))
        corners = corners.copy()
        corners[..., :3] -= pivot
        over = np.abs(corners[..., :3]) - half
        if over.max() > .0035:
            raise SystemExit(f"{link} {lod}: sticks {over.reshape(-1, 3).max(0)} out of its box")
        corners[..., :3] = np.clip(corners[..., :3], -half, half)
        corners, slots, dropped = tidy(corners, slots)
        if lod == "lowest":
            keep = [i for i in range(len(mats)) if (np.linalg.norm(p_span(corners[slots == i]), axis=-1) < .003).any() or (link == "sg_body" and i)]
            corners = C.compact(corners, slots, keep=keep)
            corners, slots = squeeze(corners, slots, 4 if link == "sg_body" else 2)
        order = np.argsort(slots, kind="stable")
        corners, slots = corners[order], slots[order]
        lo, hi = corners[..., :3].reshape(-1, 3).min(0), corners[..., :3].reshape(-1, 3).max(0)
        if not (np.allclose(lo, -half, atol=2e-5) and np.allclose(hi, half, atol=2e-5)):
            raise SystemExit(f"{link} {lod}: box {lo} {hi} is not +-{half}")
        if sorted(set(slots.tolist())) != list(range(len(mats))):
            raise SystemExit(f"{link} {lod}: faces {sorted(set(slots.tolist()))}")
        path = OUT / dae_name(link, lod)
        write_dae(path, [{"name": link, "materials": mats, "corners": corners, "slots": slots}])
        back = read_dae(path)[link]
        if back["materials"] != [m for m, _ in mats]:
            raise SystemExit(f"{path}: material order")
        size, _ = C.lod_bytes(back["corners"], back["slots"], lo, hi)
        rep["lods"][lod], rep["bytes"][lod] = len(corners), size
        rep["faces"][lod] = [int((slots == i).sum()) for i in range(len(mats))]
        rep.setdefault("dropped", {})[lod] = dropped
    phys = hull(np.concatenate([S.body_skin("high").v] + [m.v for m, _ in S.feet("low", 5)]) - pivot, half) if link == "sg_body" else box(half)
    c, s = S.pack([(phys, None)])
    write_dae(OUT / dae_name(link, "physics"), [{"name": link, "materials": mats[:1], "corners": c, "slots": s}])
    rep["physics"] = len(c)
    w = C.download_weight(rep["bytes"], float(np.linalg.norm(half)))
    rep["download"], rep["switch"], rep["share"] = w["weight"], w["switch_distance_m"], w["weight_by_lod"]
    return link, rep


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(8) as pool:
        rep = dict(pool.map(link_job, S.FACES))
    root = np.array(rep["sg_body"]["pivot"])
    r = lambda v: [round(float(x), 5) for x in v]  # noqa: E731
    layout = {"note": "Metres and link-local axes: +X forward, +Y his left, +Z up. offset = llSetLinkPrimitiveParams PRIM_POS_LOCAL at adult boy size; "
                      "multiply offset and size by the growth scale. Rotation is zero for every link.",
              "ground_below_root": round(float(root[2]), 5),
              "links": {k: {"offset": r(np.array(v["pivot"]) - root), "size": r(v["size"]), "faces": S.FACES[k]} for k, v in rep.items()}}
    layout["growth"] = {"jelly": .46, "baby": .60, "kid": .78, "adult": 1.0, "adult_girl": .94}
    layout["baby_sg_young"] = {"note": "At baby, sg_young is smaller than in the bubble: size times factor, same offset. The growth scale comes on top, as for all links.",
                               "offset": r(S.tail_root() - root), "size": r(S.BABY_YOUNG * np.array(rep["sg_young"]["size"])), "factor": S.BABY_YOUNG}
    leaf, wear = rep["sg_leaf"], rep["sg_wear"]
    top, tip = float(S.head_top()[2]), -S.TALK["tail"][0]                          # tail tip just above the head, or above the tallest hat
    fore = float(S.head_top()[0])
    layout["talk"] = {"note": "While he talks: sg_leaf at full size, face 0 hidden, face 1 shown, this PRIM_ROT_LOCAL and PRIM_POS_LOCAL. The words are the hover text of sg_leaf: "
                              "it begins 0.6 x the local Z size above the middle. Offsets are for the adult boy; keep the size of sg_leaf at every stage, "
                              "and take growth x (offset.z - rise) + rise for others.",
                      "rotation": [0.0, -.70711, 0.0, .70711], "size": r(leaf["size"]), "rise": round(tip + .012, 5),
                      "offset": r([fore, 0, top + .012 + tip - root[2]]), "offset_with_hat": r([fore, 0, wear["pivot"][2] + wear["size"][2] / 2 - .020 + tip - root[2]])}
    home = S.ALPHA / "home" / "layout.json"
    if home.exists():                                                              # sg.home reads the places from here too
        h = json.loads(home.read_text("utf-8"))["objects"]["mushroom_home"]
        layout["home"] = {k: h[k] for k in ("ground_below_root", "places", "front", "front_window", "note_places", "door")} | {"links": {k: {"offset": v["offset"], "size": v["size"]} for k, v in h["links"].items()}}
    (S.ALPHA / "layout.json").write_text(json.dumps(layout, indent=1) + "\n", "utf-8")
    total = sum(v["download"] for v in rep.values())
    server = [C.server_weight(len(rep), n) for n in (2, 4)]
    summary = {"download": total, "server_2_scripts": server[0], "server_4_scripts": server[1], "land_impact": C.land_impact(total, server[0])}
    (S.ALPHA / "work" / "report.json").write_text(json.dumps({"links": rep, "total": summary}, indent=1), "utf-8")
    for k, v in rep.items():
        print(f"{k:9} tris {list(v['lods'].values())} lowest bytes {v['bytes']['lowest']} dl {v['download']:.2f} faces {v['faces']['high']} lowest {v['faces']['lowest']} dropped {list(v['dropped'].values())}")
    print({k: round(v, 2) for k, v in summary.items()})


if __name__ == "__main__":
    main()
