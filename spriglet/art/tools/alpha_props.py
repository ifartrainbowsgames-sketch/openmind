"""Export everything that is not the frog, with own LODs: the home, the net, small things.

    python tools/alpha_props.py home net things            meshes, layout.json and LI estimates
    python tools/alpha_props.py --paint home net things    their textures
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402

import sg_slcost as C  # noqa: E402
from alpha_kit import box_ties, dae_name  # noqa: E402
from sg_dae import read_dae, write_dae  # noqa: E402
from sg_geometry import Mesh  # noqa: E402

A = Path(__file__).resolve().parents[1] / "alpha"
LODS = ("high", "medium", "low", "lowest")


def pack(parts):
    cs, ss = [], []
    for m in parts:
        t, tuv, tm, _ = m.triangles()
        cs.append(np.concatenate([m.v[t], m.normals()[t], tuv], -1))
        ss.append(tm)
    c, s = np.concatenate(cs), np.concatenate(ss)
    p = c[..., :3]
    ok = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2 > 1e-8
    return c[ok], s[ok]


def one(job):
    group, link = job
    spec = import_module(f"alpha_{group}").LINKS[link]
    faces, build = spec["faces"], spec["build"]
    raw = {k: pack(build(k)) for k in LODS}
    p = raw["high"][0][..., :3].reshape(-1, 3)
    lo, hi = p.min(0), p.max(0)
    if spec.get("pivot") is not None:                             # the box grows until its middle is the hinge or the grip
        piv = np.asarray(spec["pivot"], float)
        half = np.abs(np.stack([lo - piv, hi - piv])).max(0) + .0012
    else:
        piv, half = (lo + hi) / 2, (hi - lo) / 2
    rep = {"pivot": piv.tolist(), "size": (2 * half).tolist(), "tris": {}, "bytes": {}}
    mats = [(f"{link}_f{i}_{n}", (.8, .8, .8)) for i, n in enumerate(faces)]
    out = A / group
    (out / "parts").mkdir(parents=True, exist_ok=True)
    for lod in LODS:
        c, s = raw[lod]
        c = c.copy()
        c[..., :3] -= piv
        over = (np.abs(c[..., :3]) - half).reshape(-1, 3).max(0)
        if over.max() > max(.012, .06 * half.max() * 2):
            raise SystemExit(f"{link} {lod}: sticks {over} out of the box")
        c[..., :3] = np.clip(c[..., :3], -half, half)
        if lod == "lowest":
            c = C.compact(c, s, normal_steps=2)
        missing = [i for i in range(len(faces)) if i not in set(s.tolist())]
        tie, ts = pack([box_ties(-half, half, i, (0, 0)) for i in (missing or [0])])
        c, s = np.concatenate([c, tie]), np.concatenate([s, ts])
        order = np.argsort(s, kind="stable")
        c, s = c[order], s[order]
        path = out / "parts" / dae_name(link, lod)
        write_dae(path, [{"name": link, "materials": mats, "corners": c, "slots": s}])
        back = read_dae(path)[link]
        q = back["corners"][..., :3].reshape(-1, 3)
        assert back["materials"] == [m for m, _ in mats] and np.allclose(q.min(0), -half, atol=2e-5) and np.allclose(q.max(0), half, atol=2e-5), (link, lod)
        rep["tris"][lod], rep["bytes"][lod] = len(c), C.lod_bytes(back["corners"], back["slots"], -half, half)[0]
    ph = spec.get("physics")
    if ph is None:
        x, y, z = zip(-half, half)
        v = np.array([(x[i], y[j], z[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)])
        m = Mesh(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], [[(0, 0)] * 4] * 6, [0] * 6, ["p"] * 6)
        c, s = pack([m])
    else:
        c, s = pack([ph()])
        c[..., :3] -= piv
        over = (np.abs(c[..., :3]) - half).max()
        assert over < .03, (link, "physics sticks out", over)
        c[..., :3] = np.clip(c[..., :3], -half, half)
        t, ts = pack([box_ties(-half, half, 0, (0, 0), .004)])
        c, s = np.concatenate([c, t]), np.concatenate([s, ts])
    write_dae(out / "parts" / dae_name(link, "physics"), [{"name": link, "materials": mats[:1], "corners": c, "slots": s}])
    rep["tris"]["physics"] = len(c)
    w = C.download_weight(rep["bytes"], float(np.linalg.norm(half)))
    rep["download"], rep["by_lod"], rep["switch"] = w["weight"], w["weight_by_lod"], w["switch_distance_m"]
    return group, link, rep


UNIT = '<matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'


def bundle(group, name, links, rep):
    """One Collada scene per LOD: the root's name must come first in the alphabet, see alpha_bundle.py."""
    out = A / group / "upload"
    out.mkdir(exist_ok=True)
    root = np.array(rep[links[0]]["pivot"])
    names = {k: ("sg__" + k[3:] if i == 0 else k) for i, k in enumerate(links)}
    assert sorted(names.values())[0] == names[links[0]]
    for lod in (*LODS, "physics"):
        objs = []
        for k in links:
            d = read_dae(A / group / "parts" / dae_name(k, lod))[k]
            objs.append({"name": names[k], "materials": [(m, (.8, .8, .8)) for m in d["materials"]], "corners": d["corners"], "slots": d["slots"]})
        path = out / dae_name(name, lod)
        write_dae(path, objs)
        t = path.read_text("utf-8")
        for k in links:
            x, y, z = np.array(rep[k]["pivot"]) - root
            head = f'<node id="{names[k]}" name="{names[k]}" type="NODE">'
            assert t.count(head + UNIT) == 1
            t = t.replace(head + UNIT, head + f'<matrix sid="transform">1 0 0 {x:.6g} 0 1 0 {y:.6g} 0 0 1 {z:.6g} 0 0 0 1</matrix>')
        path.write_text(t, "utf-8", newline="\n")
    return names


def main():
    args = sys.argv[1:]
    groups = [a for a in args if a != "--paint"]
    mods = {g: import_module(f"alpha_{g}") for g in groups}
    if "--paint" in args:
        for g, m in mods.items():
            (A / g / "textures").mkdir(parents=True, exist_ok=True)
            for name, fn in m.TEXTURES.items():
                fn().save(A / g / "textures" / f"{name}.png")
                print("painted", g, name)
        return
    jobs = [(g, k) for g, m in mods.items() for k in m.LINKS]
    got = {g: {} for g in groups}
    with ProcessPoolExecutor(8) as pool:
        for g, k, r in pool.map(one, jobs):
            got[g][k] = r
            print(f"{g:7}{k:20} tris {list(r['tris'].values())} bytes {list(r['bytes'].values())} dl {r['download']:.2f} {[round(x, 2) for x in r['by_lod'].values()]} size {np.round(r['size'], 3)}")
    r5 = lambda v: [round(float(x), 5) for x in v]  # noqa: E731
    for g, m in mods.items():
        rep = got[g]
        lay = {"note": "Metres. +X is the front, +Z up. offset = PRIM_POS_LOCAL from the root, rotation zero.", "objects": {}}
        for name, o in m.OBJECTS.items():
            root = np.array(rep[o["links"][0]]["pivot"])
            dl = sum(rep[k]["download"] for k in o["links"])
            server = C.server_weight(len(o["links"]), o.get("scripts", 1))
            lay["objects"][name] = {"ground_below_root": round(float(rep[o["links"][0]]["size"][2] / 2 if o.get("stands") else root[2]), 5), "links": {
                k: {"offset": r5(np.array(rep[k]["pivot"]) - root), "size": r5(rep[k]["size"]), "faces": m.LINKS[k]["faces"], "looks": m.LINKS[k]["looks"]} for k in o["links"]},
                "estimate": {"download": round(dl, 2), "server": server, "land_impact": C.land_impact(dl, server)}} | o.get("more", lambda root: {})(root)
            if len(o["links"]) > 1:
                lay["objects"][name]["upload_names"] = bundle(g, name, o["links"], rep)
            print(g, name, lay["objects"][name]["estimate"])
        (A / g / "layout.json").write_text(json.dumps(lay, indent=1) + "\n", "utf-8")
        (A / "work" / f"report_{g}.json").write_text(json.dumps(rep, indent=1), "utf-8")


if __name__ == "__main__":
    main()
