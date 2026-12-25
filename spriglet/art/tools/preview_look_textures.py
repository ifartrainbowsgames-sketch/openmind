"""Paint preview textures for the new pre-alpha looks: python preview_look_textures.py OUTPUT_FOLDER. Preview only."""
import json, sys, colorsys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import build_textures as B
from PIL import Image

P = B.P
A = json.loads((P.ART / "config" / "looks_alpha.json").read_text("utf-8"))
P.CFG["palettes"].update(A["body"])
P.CFG["eye_palettes"].update(A["eyes"])
OLD = B.pattern_mask


def heart(u, v):
    u = np.abs(u)
    return (u ** 2 + (1.15 * v + .15 - .62 * np.sqrt(u + 1e-6)) ** 2) ** .5 - .95


def star(u, v, k=5, deep=.45):
    a, r = np.arctan2(u, v), np.hypot(u, v)
    t = np.abs(((a / (2 * np.pi / k) + .5) % 1) - .5) * 2
    return r - (1.05 - (1 - deep) * t ** .8)


def moon(u, v):
    return np.maximum(np.hypot(u, v) - .95, .82 - np.hypot(u - .48, v - .22))


def shapes(c, name):
    p, b = c.p, P.body()
    keep = (1 - B.belly_mask(p)) * c.zone["shell"]
    keep = keep * B.step(1.10 * P.EYE_R, 1.25 * P.EYE_R, c.near(c.eye)) * B.step(.030, .045, np.linalg.norm(p - c.mouth, axis=1))
    rng, out, put = np.random.default_rng(11), np.zeros(len(p)), []
    want, gap, size = {"hearts": (46, .044, .0165), "stars": (50, .042, .0165), "strawberry": (95, .031, .0072), "galaxy": (150, .017, .0040)}[name]
    tries = 0
    while len(put) < want and tries < 6000:
        tries += 1
        az, el = np.radians(rng.uniform(48, 312)), np.arcsin(rng.uniform(-.68, .95))
        d = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
        q = b.hit(P.CORE, d)[0]
        if any(np.linalg.norm(q - o) < gap for o in put):
            continue
        put.append(q)
        n = b.normal(q[None])[0]
        side = np.cross([0, 0, 1], n); side /= np.linalg.norm(side) + 1e-9
        up = np.cross(n, side)
        tilt = rng.uniform(-.35, .35)
        side, up = side * np.cos(tilt) + up * np.sin(tilt), up * np.cos(tilt) - side * np.sin(tilt)
        near = np.linalg.norm(p - q, axis=1) < .05
        s = size * rng.uniform(.75, 1.2)
        u, v = (p[near] - q) @ side / s, (p[near] - q) @ up / s
        f = {"hearts": heart, "stars": star, "galaxy": lambda u, v: np.hypot(u, v) - 1,
             "strawberry": lambda u, v: np.hypot(u * (1.35 + .45 * v), v * .75) - 1}[name](u, v)
        out[near] = np.maximum(out[near], 1 - B.step(-.10, .10, f))
    return out * keep, keep


def mask(c, name):
    if name not in ("hearts", "stars", "strawberry", "galaxy"):
        return OLD(c, name)
    m, keep = shapes(c, name)
    if name == "galaxy":
        c.dots = m
        w = .5 + .5 * np.clip(B.wash(c.p, 16, 5) * .9, -1, 1)
        return np.clip(B.step(.42, .80, w), 0, 1) * keep * .8
    return m


B.pattern_mask = mask


def body(job):
    out, name, color, belly, pattern, size = job
    if pattern == "galaxy":
        P.CFG["palettes"][color] = dict(P.CFG["palettes"][color], mark="#5b43a6")
    B.SHARED["belly"], B.SHARED["belly_light"] = A["belly"][belly]
    c = B.BodyCanvas(size)
    img = B.paint_body(c, color, pattern)
    if pattern == "galaxy":
        s = img[c.filled]
        img[c.filled] = s + (np.array([1, .97, .9]) - s) * c.dots[:, None]
    B.save(img, name, Path(out))


def eye(job):
    out, name, color, pupil = job
    w, h = P.CFG["textures"]["eye_sheet_px"]
    b = P.CFG["blink_sheet"]
    cell, hi = w // b["columns"], 4
    n = cell * hi
    g = (np.arange(n) + .5) / n
    x, y = np.meshgrid((g - .5) / P.EYE_UV_R, (g - .5) / P.EYE_UV_R)
    f = B.paint_eye_frame(n, color, False, "anime")
    if color == "rainbow":
        r, a = np.hypot(x + .1, y), (np.arctan2(y, x + .1) / (2 * np.pi)) % 1
        hue = np.array([colorsys.hsv_to_rgb(k / 256, .62, 1.0) for k in range(257)])[(a * 256).astype(int)]
        glass = (1 - B.step(.80, .86, r)) * (1 - np.maximum(B._blob(x + .10, y, -.25, .34, .235, .27, .02, .35), B._blob(x + .10, y, .29, -.34, .12, .105, .02, .35)))
        lum = f.mean(-1, keepdims=True)
        f = B.mix(f, np.clip(hue * (lum * .95 + .16), 0, 1), glass)
    if pupil != "round":
        u, v = (x + .02) / .37, (y + .13) / .37
        d = {"star": lambda: star(u * .92, v * .92), "heart": lambda: heart(u, v), "moon": lambda: moon(u, v)}[pupil]()
        pal = {k: B.rgb(q) for k, q in P.CFG["eye_palettes"][color].items()}
        tone = np.minimum(pal["glow"] * 1.35 + .18, 1) if color != "rainbow" else np.array([1, .95, .75])
        white = np.array([1., .98, .94])
        base = B.mix(f, pal["main"] * .20, (1 - B.step(.50, .56, np.hypot(x + .10, y - .03))))
        f = B.mix(base, tone, 1 - B.step(-.05, .05, d))
        for cx, cy, rx, ry in ((-.35, .37, .205, .235), (.24, -.40, .095, .085)):
            f = B.mix(f, white, B._blob(x, y, cx, cy, rx, ry, 2.2 / n / P.EYE_UV_R, .35))
    frames = [q.reshape(cell, hi, cell, hi, 3).mean((1, 3)) for q in (f, B.paint_eye_frame(n, color, True, "anime"))]
    sheet = np.zeros((h, w, 3))
    for i in range(b["columns"] * b["rows"]):
        row, col = divmod(i, b["columns"])
        y0 = h - (row + 1) * cell
        sheet[y0:y0 + cell, col * cell:(col + 1) * cell] = frames[i in b["closed_frames"]]
    B.save(sheet, name, Path(out))


COLORS = ("moss", "butter", "coral", "pond-blue", "lavender", "bubblegum", "snow", "midnight")
ON = {"spots": "moss", "clear": "butter", "freckles": "coral", "bands": "pond-blue", "hearts": "bubblegum", "stars": "midnight", "strawberry": "coral", "galaxy": "lavender"}

if __name__ == "__main__":
    out = sys.argv[1]
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 768
    bodies = [(out, f"c_{c}", c, "cream", "clear", size) for c in COLORS]
    bodies += [(out, f"p_{p}", c, "cream", p, size) for p, c in ON.items()]
    bodies += [(out, f"b_{b}", c, b, "clear", size) for b, c in (("cream", "moss"), ("peach", "butter"), ("mint", "bubblegum"), ("sky", "lavender"))]
    eyes = [(out, f"e_{c}", c, "round") for c in ("cocoa", "amber", "jade", "ocean", "rose", "violet", "gold", "rainbow")]
    eyes += [(out, f"u_{p}", c, p) for p, c in (("round", "cocoa"), ("star", "violet"), ("heart", "rose"), ("moon", "ocean"))]
    with ProcessPoolExecutor(6) as pool:
        a, b = pool.map(body, bodies), pool.map(eye, eyes)
        list(a), list(b)
    print("painted", len(bodies) + len(eyes))
