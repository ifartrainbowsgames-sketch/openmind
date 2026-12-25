"""One upload for the whole frog: alpha/upload/spriglet_frog{,_LOD2,_LOD1,_LOD0,_PHYS}.dae, all 8 links at their adult places.

    python tools/alpha_bundle.py
Same meshes as alpha/parts. The viewer matches LODs by object name and makes the object whose name comes FIRST IN THE ALPHABET the root
(llmeshrepository.cpp, wholeModelToLLSD). So the body is called sg__body here: "_" sorts before "a" of sg_arm_l.
"""
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402

from alpha_kit import dae_name  # noqa: E402
from sg_dae import read_dae, write_dae  # noqa: E402

A = Path(__file__).resolve().parents[1] / "alpha"
LAY = json.loads((A / "layout.json").read_text("utf-8"))
ROOT = "sg__body"
HIDDEN = {"sg_young": -.04, "sg_leaf": 0.0, "sg_wear": .04}          # not used by an adult: a tenth of the size, inside the body, at this height
SMALL = .1
UNIT = '<matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
NAMES = {k: ROOT if k == "sg_body" else k for k in LAY["links"]}


def main():
    (A / "upload").mkdir(exist_ok=True)
    order = sorted(NAMES, key=NAMES.get)
    assert NAMES[order[0]] == ROOT
    seen = where = None
    for lod in ("high", "medium", "low", "lowest", "physics"):
        objs = []
        for link in order:
            d = read_dae(A / "parts" / dae_name(link, lod))[link]
            objs.append({"name": NAMES[link], "materials": [(m, (.8, .8, .8)) for m in d["materials"]], "corners": d["corners"], "slots": d["slots"]})
        path = A / "upload" / dae_name("spriglet_frog", lod)
        write_dae(path, objs)
        t = path.read_text("utf-8")
        for link in order:                                         # the place goes into the node, so the mesh itself stays bit for bit the same
            x, y, z = (0.0, 0.0, HIDDEN[link]) if link in HIDDEN else LAY["links"][link]["offset"]
            k = SMALL if link in HIDDEN else 1                       # only the node is scaled; the uploader normalises the mesh first, so no triangle suffers
            head = f'<node id="{NAMES[link]}" name="{NAMES[link]}" type="NODE">'
            assert t.count(head + UNIT) == 1
            t = t.replace(head + UNIT, head + f'<matrix sid="transform">{k:g} 0 0 {x:.6f} 0 {k:g} 0 {y:.6f} 0 0 {k:g} {z:.6f} 0 0 0 1</matrix>')
        path.write_text(t, "utf-8", newline="\n")
        back = read_dae(path)
        assert list(back) == [NAMES[k] for k in order]
        for link in order:
            a, b = read_dae(A / "parts" / dae_name(link, lod))[link], back[NAMES[link]]
            assert a["materials"] == b["materials"] and np.array_equal(a["slots"], b["slots"]) and np.abs(a["corners"] - b["corners"]).max() < 1e-8
            half = (b["corners"][..., :3].reshape(-1, 3).max(0) - b["corners"][..., :3].reshape(-1, 3).min(0)) / 2
            assert np.allclose(half * 2, LAY["links"][link]["size"], atol=5e-5), (link, lod, half * 2)
        mats = {k: v["materials"] for k, v in back.items()}
        if lod != "physics":
            assert seen in (None, mats)
            seen = mats
        spots = re.findall(r'<node id="(\w+)" name="\w+" type="NODE"><matrix sid="transform">([^<]+)<', t)
        assert len(spots) == 8 and where in (None, spots), "a part stands elsewhere in another file"
        where = spots
        print(path.name, sum(len(v["slots"]) for v in back.values()), "triangles,", path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
