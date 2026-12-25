"""Show frogs: a finished grown-up as ONE mesh with two faces and two solid textures. No script, no alpha, no hidden parts.

    python tools/alpha_show.py [frog pink galaxy coral]
Writes alpha/show/spriglet_show_<name>{,_LOD2,_LOD1,_LOD0,_PHYS}.dae and the two PNG files they refer to.
Belly, pattern, blush, glitter and the open eyelid are painted into the pictures; the feet, the tail and the eyes share the second one.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402

import sg_parts as P  # noqa: E402
import sg_slcost as C  # noqa: E402
from alpha_shapes import FOOT_CELLS, TAIL_CELLS, belly_uv  # noqa: E402
from alpha_kit import dae_name  # noqa: E402
from sg_dae import read_dae, write_dae  # noqa: E402

A = Path(__file__).resolve().parents[1] / "alpha"
OUT = A / "show"
LAY, LOOK = (json.loads((A / f).read_text("utf-8")) for f in ("layout.json", "look_table.json"))
# the four frogs of check.png
FROGS = {"frog": dict(BC=1, BL=1, PT=1, EC=1, PU=1, ES=1, FT=1, TL=1, GL=1), "pink": dict(BC=6, BL=3, PT=5, EC=5, PU=3, ES=1, FT=2, TL=4, GL=1),
         "galaxy": dict(BC=8, BL=4, PT=6, EC=7, PU=2, ES=2, FT=3, TL=6, GL=4), "coral": dict(BC=3, BL=2, PT=7, EC=3, PU=1, ES=3, FT=1, TL=5, GL=2)}
LODS = ("high", "medium", "low", "lowest")
N = 1024


def pick(name):
    return {k: LOOK[k][f"{k}{v:02d}"] for k, v in FROGS[name].items()}


def picture(name):
    """float, row 0 at the bottom, always four channels."""
    return np.asarray(Image.open(A / "textures" / f"{name}.png").convert("RGBA"), float)[::-1] / 255


def sample(img, u, v):
    h, w = img.shape[:2]
    x, y = np.clip(u * w - .5, 0, w - 1.001), np.clip(v * h - .5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[..., None], (y - j)[..., None]
    return (img[j, i] * (1 - a) + img[j, i + 1] * a) * (1 - b) + (img[j + 1, i] * (1 - a) + img[j + 1, i + 1] * a) * b


def over(base, rgb, alpha):
    return base + (rgb - base) * alpha[..., None]


def part(link, lod):
    d = read_dae(A / "parts" / dae_name(link, lod))[link]
    return d["corners"], d["slots"]


def bare(face):
    """1 where this body layer has skin under it, 0 where it was left out: full belly and underside."""
    c, s = part("sg_body", "high")
    key = lambda t: {tuple(q) for q in np.round(t[..., 6:].mean(1), 5)}  # noqa: E731
    have = key(c[s == face])
    img = Image.new("L", (N, N), 255)
    d = ImageDraw.Draw(img)
    for t in c[s == 0][..., 6:]:
        if tuple(np.round(t.mean(0), 5)) not in have:
            d.polygon([(float(u * N), float((1 - v) * N)) for u, v in t], fill=0)
    return np.asarray(img, float)[::-1] / 255


def body_picture(k):
    y, x = np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij")
    img = picture("skin")[..., :3] * k["BC"]["skin_tint"]
    (cx, cy), (rx, ry) = P.BODY_UV["shell_front"]
    a, b = (x - cx) / rx, (y - cy) / ry
    m = sample(picture("belly"), belly_uv(a), belly_uv(b))
    img = over(img, m[..., :3] * k["BL"]["tint"], m[..., 3] * (np.hypot(a, b) < 1.04))
    m = picture(k["PT"]["texture"])
    img = over(img, m[..., :3] * k["BC"]["pattern_tint"], m[..., 3] * bare(2))
    if k["GL"]["body_glitter"]:
        m = picture(k["GL"]["body_glitter"])
        img = over(img, np.clip(m[..., :3] * k["GL"]["tint"] * 1.12, 0, 1), m[..., 3] * bare(4))
    return img


def cell(img, col, row, cols, rows, size):
    """One cell, row counted from the bottom."""
    h, w = img.shape[0] // rows, img.shape[1] // cols
    c = Image.fromarray((img[row * h:(row + 1) * h, col * w:(col + 1) * w] * 255 + .5).astype(np.uint8))
    return np.asarray(c.resize((size, size), Image.LANCZOS), float) / 255


def detail_picture(k):
    """Left half: the eye. Right half: tail and foot below, outline colour above."""
    out = np.ones((512, 1024, 3)) * k["BC"]["outline_tint"]
    eye = cell(picture(k["EC"]["texture"]), k["EC"]["column"], 3 - k["PU"]["row"], 4, 4, 512)
    lid = cell(picture("eyelids"), 0, 3, 8, 4, 512)                                  # first frame of the blink: open
    y, x = np.meshgrid((np.arange(512) + .5) / 512 - .5, (np.arange(512) + .5) / 512 - .5, indexing="ij")
    out[:, :512] = over(eye[..., :3], lid[..., :3] * k["BC"]["skin_tint"], np.clip((lid[..., 3] - .5) * 6 + .5, 0, 1) * (np.hypot(x, y) < .485))
    out[:256, 512:768] = cell(picture("tails"), *TAIL[k["TL"]["face"]], 4, 2, 256)[..., :3]
    out[:256, 768:] = cell(picture("feet"), *FOOT[k["FT"]["name"]], 2, 2, 256)[..., :3]
    return out


TAIL = {i: q for i, q in enumerate(TAIL_CELLS.values()) if i < 6}
FOOT = FOOT_CELLS
INK = (.75, .75)


def to_cell(uv, col, row, cols, rows, x, y, w, h):
    return np.stack([x + (uv[..., 0] * cols - col) * w, y + (uv[..., 1] * rows - row) * h], -1)


def corners(name, lod):
    """Every visible triangle, in the frog's own space, with its new face and texture place."""
    k = pick(name)
    f = {"tail": k["TL"]["face"], "foot": k["FT"]["face"], "eye": k["ES"]["eye_face"]}
    jobs = [("sg_body", 0, "skin"), ("sg_body", 3, "ink"), ("sg_body", f["foot"], "foot"), ("sg_arm_l", 0, "skin"), ("sg_arm_l", 1, "ink"), ("sg_arm_r", 0, "skin"), ("sg_arm_r", 1, "ink"),
            ("sg_eyes", f["eye"], "eye"), ("sg_tail", f["tail"], "tail")]
    out, slots = [], []
    for link, face, kind in jobs:
        c, s = part(link, lod)
        lo, hi = c[..., :3].reshape(-1, 3).min(0), c[..., :3].reshape(-1, 3).max(0)
        c = c[s == face].copy()
        near = np.minimum(np.abs(c[..., :3] - lo), np.abs(c[..., :3] - hi)).max((1, 2)) < .0030     # the helpers that hold a box open
        size = np.linalg.norm(c[..., :3] - np.roll(c[..., :3], 1, 1), axis=-1).max(1)
        c = c[~(near & (size < .0045))]
        c[..., :3] += LAY["links"][link]["offset"]
        uv = c[..., 6:]
        if kind == "eye":
            c[..., 6:] = uv * [.5, 1]
        elif kind == "tail":
            c[..., 6:] = to_cell(uv, *TAIL[f["tail"]], 4, 2, .5, 0, .25, .5)
        elif kind == "foot":
            ink = (uv > .955).all(-1).all(-1)
            c[..., 6:] = np.where(ink[:, None, None], INK, to_cell(uv, *FOOT[k["FT"]["name"]], 2, 2, .75, 0, .25, .5))
        elif kind == "ink":
            c[..., 6:] = INK
        out.append(c)
        slots.append(np.full(len(c), 0 if kind == "skin" else 1))
    return np.concatenate(out), np.concatenate(slots)


def textured(path, names, files):
    """Replace the plain colours by pictures. The viewer wants <surface> as the first newparam (LLDAELoader::profileToMaterial)."""
    t = path.read_text("utf-8")
    lib = "<library_images>" + "".join(f'<image id="{m}-image" name="{m}-image"><init_from>{f}</init_from></image>' for m, f in zip(names, files)) + "</library_images>"
    for m in names:
        a = t.index(f'<effect id="{m}-effect">')
        b = t.index("</effect>", a)
        t = t[:a] + (f'<effect id="{m}-effect"><profile_COMMON><newparam sid="{m}-surface"><surface type="2D"><init_from>{m}-image</init_from></surface></newparam>'
                     f'<newparam sid="{m}-sampler"><sampler2D><source>{m}-surface</source></sampler2D></newparam><technique sid="common"><lambert><diffuse>'
                     f'<texture texture="{m}-sampler" texcoord="UVMap"/></diffuse></lambert></technique></profile_COMMON>') + t[b:]
        t = t.replace(f'<instance_material symbol="{m}" target="#{m}"/>', f'<instance_material symbol="{m}" target="#{m}"><bind_vertex_input semantic="UVMap" input_semantic="TEXCOORD" input_set="0"/></instance_material>')
    t = t.replace("<library_effects>", lib + "<library_effects>", 1)
    path.write_text(t, "utf-8", newline="\n")


def make(name):
    OUT.mkdir(exist_ok=True)
    k, base = pick(name), f"spriglet_show_{name}"
    files = [f"{base}_body.png", f"{base}_details.png"]
    for img, f in ((body_picture(k), files[0]), (detail_picture(k), files[1])):
        Image.fromarray((np.clip(img, 0, 1)[::-1] * 255 + .5).astype(np.uint8)).save(OUT / f)
    names = [f"{base}_body", f"{base}_details"]
    box, bytes_, tris = None, {}, {}
    for lod in LODS:
        c, s = corners(name, lod)
        p = c[..., :3].reshape(-1, 3)
        lo, hi = p.min(0), p.max(0)
        if box is None:
            box = lo, hi
            mid = (lo + hi) / 2
        drift = max(np.abs(lo - box[0]).max(), np.abs(hi - box[1]).max())
        c[..., :3] = box[0] + (c[..., :3] - lo) / (hi - lo) * (box[1] - box[0]) - mid           # same box in every LOD, no helper triangles
        order = np.argsort(s, kind="stable")
        c, s = c[order], s[order]
        if lod == "lowest":
            c = C.compact(c, s, normal_steps=2)
        area = np.linalg.norm(np.cross(c[:, 1, :3] - c[:, 0, :3], c[:, 2, :3] - c[:, 0, :3]), axis=1)
        c, s = c[area > 1e-12], s[area > 1e-12]
        path = OUT / dae_name(base, lod)
        write_dae(path, [{"name": base, "materials": [(m, (1, 1, 1)) for m in names], "corners": c, "slots": s}])
        textured(path, names, files)
        d = read_dae(path)[base]
        assert d["materials"] == names and len(d["corners"]) == len(c)
        uv = d["corners"][..., 6:]
        assert uv.min() >= 0 and uv.max() <= 1, (name, lod, uv.min(), uv.max())
        bytes_[lod], tris[lod] = C.lod_bytes(d["corners"], d["slots"], box[0] - mid, box[1] - mid)[0], len(c)
        if lod == "high":
            q = c[..., :3].reshape(-1, 3)
            dirs = np.array([[np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)] for e in (-1.57, -.9, -.4, 0, .4, .9, 1.57) for a in np.linspace(0, 2 * np.pi, 9)[:-1]] + [[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]])
            pts = np.unique(np.round(q[(q @ dirs.T).argmax(0)], 6), axis=0)
        print(name, lod, len(c), "triangles", bytes_[lod], "bytes, box drift before fitting", round(float(drift), 4))
    h = ConvexHull(pts)
    tri = pts[h.simplices]
    flip = np.einsum("ij,ij->i", np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), h.equations[:, :3]) < 0
    tri[flip] = tri[flip][:, ::-1]
    c = np.zeros((len(tri), 3, 8))
    c[..., :3], c[..., 3:6] = tri, h.equations[:, None, :3]
    write_dae(OUT / dae_name(base, "physics"), [{"name": base, "materials": [(names[0], (.8, .8, .8))], "corners": c, "slots": np.zeros(len(tri), int)}])
    pq = c[..., :3].reshape(-1, 3)
    assert np.allclose(pq.min(0), box[0] - mid, atol=2e-5) and np.allclose(pq.max(0), box[1] - mid, atol=2e-5)
    w = C.download_weight(bytes_, float(np.linalg.norm(box[1] - box[0]) / 2))
    print(name, "size", np.round(box[1] - box[0], 3), "download", round(w["weight"], 2), "physics", len(tri), "LI", C.land_impact(w["weight"], C.server_weight(1, 0)))
    return name, {"triangles": tris | {"physics": len(tri)}, "size": [round(float(x), 4) for x in box[1] - box[0]], "download": round(w["weight"], 2), "land_impact": C.land_impact(w["weight"], C.server_weight(1, 0)), "textures": files}


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        rep = dict(pool.map(make, sys.argv[1:] or list(FROGS)))
    (A / "work" / "report_show.json").write_text(json.dumps(rep, indent=1) + "\n", "utf-8")
