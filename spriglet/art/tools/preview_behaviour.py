"""Behaviour film: the exported mesh kit in the mushroom garden, moved with the pose lists of sg.life.lsl. Preview only.

    blender --background --factory-startup --python tools/preview_behaviour.py -- OUTPUT_FOLDER OUTPUT_FOLDER SEGMENT[:STEP] or SEGMENT@SECONDS ...
Writes SEGMENT_0000.png and so on. Captions and speech are added by preview_behaviour_cut.py.
"""
import json
import math
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
WANT = sys.argv[sys.argv.index("--") + 3:]
sys.argv = sys.argv[:sys.argv.index("--") + 3] + ["none"]
H = {"__file__": str(HERE / "render_mushroom_home.py"), "__name__": "home"}
exec(compile((HERE / "render_mushroom_home.py").read_text("utf-8"), "home", "exec"), H)
K = {"__file__": str(HERE / "alpha_check.py"), "__name__": "kit"}
exec(compile((HERE / "alpha_check.py").read_text("utf-8").split("\nFOUR = ")[0], "kit", "exec"), K)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from scene_kit import ball, cam, lathe, paint, scene, tube  # noqa: E402

bpy.data.objects["floor"].location.z = -0.08
FPS = 20
scene.eevee.taa_render_samples = 16
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
LIFE = (HERE.parents[1] / "lsl/alpha/sg.life.lsl").read_text("utf-8")
MOVES = {n: np.array([float(x) for x in b.replace("\n", " ").split(",")]).reshape(-1, 7)
         for n, b in re.findall(r"^list ([A-Z_]+) = \[([-\d.,\s]+)\];", LIFE, re.M) if n != "SIZES"}
LAY, GROUND = K["LAY"], K["LAY"]["ground_below_root"]
REST = np.array([1, 1, 0, 0, 0, 0], float)
SLEEPING, HAPPY, SLEEPY, SAD, SQUINT = 24, 25, 26, 29, 30


class Frog:
    def __init__(self, stage="adult", scale=1.0, **genes):
        self.parts, self.scale, self.frames = [], scale, {}

        def show(link, face, mat, pose, lod, frame=None, shadow=True, small=False):
            d = K["read_cached"](link, lod)
            c = d["corners"][d["slots"] == face]
            box = d["corners"][..., :3].reshape(-1, 3)
            v = (c[..., :3] - (box.min(0) + box.max(0)) / 2).reshape(-1, 3) * (LAY["baby_sg_young"]["factor"] if small else 1)
            me = bpy.data.meshes.new(link)
            me.from_pydata(v.tolist(), [], np.arange(len(v)).reshape(-1, 3).tolist())
            uv = c[..., 6:].reshape(-1, 2).copy()
            me.uv_layers.new(name="UVMap")
            me.materials.append(mat)
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.normals_split_custom_set_from_vertices(c[..., 3:6].reshape(-1, 3).tolist())
            o = bpy.data.objects.new(link, me)
            o.visible_shadow = shadow
            scene.collection.objects.link(o)
            kind = "lid" if link == "sg_eyes" and face > 2 else "sparkle" if link == "sg_young" and face == 3 else ""
            self.parts.append((o, link, kind, uv, face))
            self.cell(o, uv, frame)
        K["show"] = show
        K["frog"]((0, 0, 0), 0, 1.0, stage, **genes)

    def cell(self, o, uv, frame):
        if frame:
            col, row, cols, rows = frame
            uv = np.stack([(col + uv[:, 0]) / cols, (rows - 1 - row + uv[:, 1]) / rows], -1)
        o.data.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())
        o.data.update()

    def set(self, t, at, yaw=0.0, pose=REST, lid=None, pitch=0.0, hide=False, scale=None, bubble=True):
        wide, tall, left, right, tail, turn = pose
        s = self.scale if scale is None else scale
        grow = Vector((wide, wide, tall)) * s
        root = Matrix.Translation(Vector(at) + Vector((0, 0, GROUND * grow.z))) @ Matrix.Rotation(math.radians(yaw + turn), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y")
        lid = int(t * 8) % 24 if lid is None else lid
        for o, link, kind, uv, face in self.parts:
            o.hide_render = hide or (link == "sg_young" and face == 2 and not bubble)
            p = LAY["links"][link]["offset"]
            turnm = Matrix()
            if link == "sg_arm_l":
                turnm = Matrix.Rotation(math.radians(left), 4, "X")
            elif link == "sg_arm_r":
                turnm = Matrix.Rotation(math.radians(-right), 4, "X")
            elif link == "sg_tail":
                turnm = Matrix.Rotation(math.radians(tail), 4, "Z")
            o.matrix_world = root @ Matrix.Translation(Vector(a * b for a, b in zip(p, grow))) @ turnm @ Matrix.Diagonal((*grow, 1))
            if kind == "lid" and self.frames.get(o.name) != lid:
                self.cell(o, uv, (lid % 8, lid // 8, 8, 4))
                self.frames[o.name] = lid
            if kind == "sparkle":
                n = int(t * 5) % 4
                self.cell(o, uv, (n % 2, n // 2, 2, 2))


def moves(t, plan, smooth=False):
    """Pose at time t. plan: (start, list name). Steps like the script; smooth stands for the animesh frog."""
    for start, name in reversed(plan):
        if t >= start:
            m, u = MOVES[name], t - start
            ends = np.cumsum(m[:, 0])
            if u >= ends[-1] + (.15 if smooth else 0):
                return REST
            if not smooth:
                return m[int(np.searchsorted(ends, u, side="right"))][1:]
            keys = np.vstack([REST, m[:, 1:], REST])
            return np.array([np.interp(u, np.concatenate([[0], ends, [ends[-1] + .15]]), keys[:, i]) for i in range(6)])
    return REST


def hopping(t, starts, at, yaw, scale=1.0, reach=1.0):
    """The hop of sg.life: crouch, four flight steps, soft landing. Returns place, pose, pitch."""
    at, d = Vector(at), Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
    pose, pitch = REST, 0.0
    for s in starts:
        u = t - s
        if u < 0:
            break
        f = min(max((u - .15) / (28 / 45), 0), 1)
        at = at + d * .25 * scale * reach * f
        if u < .15:
            pose = np.array([1.06, .90, 0, 0, 0, 0])
        elif f < 1:
            at.z += float(np.interp(f, [0, .25, .5, .75, 1], [0, .075, .1, .075, 0])) * scale
            pose, pitch = REST, float(np.interp(f, [0, .25, .75, 1], [0, -8, 8, 0]))
        else:
            v = u - .15 - 28 / 45
            pose, pitch = (np.array([1.08, .86, 0, 0, 0, 0]) if v < .1 else np.array([.98, 1.04, 0, 0, 0, 0]) if v < .2 else REST), 0.0
    return at, pose, pitch


def ease(t, a, b):
    u = min(max((t - a) / (b - a), 0), 1)
    return u * u * (3 - 2 * u)


def look(target, az, el, span):
    a, e = math.radians(az), math.radians(el)
    out = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    cam.location, cam.rotation_euler, cam.data.ortho_scale = Vector(target) + out * 5, out.to_track_quat("Z", "Y").to_euler(), span


def fly(o, t, t0, a, b, high=.22):
    u = ease(t, t0, t0 + .8)
    o.location = Vector(a).lerp(Vector(b), u) + Vector((0, 0, high * math.sin(math.pi * u)))
    o.hide_render = t < t0 - .6 or t > t0 + .95


_before = set(bpy.data.objects)
H["door"](0)
DOOR = [(o, o.matrix_world.copy()) for o in set(bpy.data.objects) - _before]
HINGE = Matrix.Translation((0.392, 0.236, 0))


def door(angle):
    for o, m in DOOR:
        o.matrix_world = HINGE @ Matrix.Rotation(math.radians(angle), 4, "Z") @ HINGE.inverted() @ m


HE = dict(BC=3, BL=1, PT=1, ES=1, EC=3, PU=1, FT=1, TL=1)
SHE = dict(BC=6, BL=3, PT=5, ES=1, EC=5, PU=3, FT=2, TL=4)
KID = dict(BC=6, BL=1, PT=5, ES=1, EC=3, PU=3)
YARD, INSIDE = (.90, 0, .012), (.17, 0, .035)
WIDE = ((0, .03, .47), 4, 5, 2.30)
_frogs = {}


def frog(key, *a, **k):
    if key not in _frogs:
        _frogs[key] = Frog(*a, **k)
    return _frogs[key]


def he():
    return frog("he", "adult", 1.0, **HE)


def berry():
    if "berry" not in _frogs:
        _frogs["berry"] = ball("gift_berry", paint("gift_berry", "#c8324a", .35), (0, 0, 0), (.026,) * 3, ink=.0016)
    return _frogs["berry"]


def soup():
    if "soup" not in _frogs:
        o = lathe("soup", [(.026, 0), (.046, .010), (.058, .036), (.052, .036), (.050, .030), (.001, .030)], paint("soup", "#7fb3bd"), (0, 0, 0), 28)
        s = lathe("soup_in", [(.050, .0305), (.001, .032)], paint("broth", "#f0a94a", .4), (0, 0, 0), 28, 0)
        s.parent = o
        _frogs["soup"], _frogs["soup_in"] = o, s
    return _frogs["soup"]


def present():
    if "present" not in _frogs:
        o = H["block"]("present", (0, 0, 0), (.085, .085, .07), paint("gift_paper", "#b99ae0"))
        for size in ((.018, .089, .072), (.089, .018, .072)):
            r = H["block"]("ribbon", (0, 0, 0), size, paint("ribbon", "#fff2c9"))
            r.parent = o
        _frogs["present"] = o
        _frogs["ribbons"] = list(o.children)
    return _frogs["present"]


# --- the film. Each segment: seconds, and what happens at time t ---------------------------------
def title(t):
    door(58 + 6 * math.sin(t * 1.5))
    he().set(t, (.04, 0, -.03), lid=SQUINT)
    look((0, .03, .47), 4, 5, 2.45 - .10 * t / 2.5)


def jelly(t):
    frog("jelly", "jelly", .46, **HE).set(t, YARD, 14, moves(t, [(.5, "WOBBLE"), (2.4, "WOBBLE")]), SLEEPING)
    look((.90, 0, .17), 6, 11, .95 - .08 * t / 4)


def pop(t):
    a, b = frog("jelly", "jelly", .46, **HE), frog("baby", "baby", .60, **HE)
    a.set(t, YARD, 14, moves(t, [(0, "WOBBLE")]), SLEEPING, hide=t >= 1)
    b.set(t, YARD, 14, moves(t, [(1.05, "HAPPY")]), HAPPY if t < 2.4 else None, hide=t < 1)
    if "drops" not in _frogs:
        _frogs["drops"] = [ball("drop", paint("drop", "#dff3ff", .2, .5), (0, 0, 0), (.009,) * 3, ink=0) for _ in range(26)]
    for i, o in enumerate(_frogs["drops"]):
        u, a1, up = t - 1, i * 2.4, -.4 + 1.4 * (i + .5) / 26
        d = Vector((math.cos(a1), math.sin(a1), up)).normalized()
        o.location = Vector((.90, -.02, .15)) + d * (.17 + .22 * u) + Vector((0, 0, -.12 * u * u))
        o.scale = (max(1 - u / 1.1, .01),) * 3
        o.hide_render = not 0 <= u < 1.1
    look((.90, 0, .17), 6, 11, .87)


def baby(t):
    frog("baby", "baby", .60, **HE).set(t, YARD, 14 + 24 * ease(t, .2, 1.2), moves(t, [(.2, "BREATHE"), (1.3, "LOOK_ABOUT")]))
    look((.90, 0, .17), 6, 11, .87)


def kid(t):
    he().set(t, YARD, 14 + 50 * ease(t, .4, 1.1), moves(t, [(.3, "BREATHE"), (1.3, "WIGGLE"), (2.1, "BREATHE")]), scale=.78)
    look((.90, 0, .19), 6, 9, 1.0)


def shy(t):
    door(58 + 5 * ease(t, .8, 1.6) - 9 * ease(t, 2.4, 2.9))
    he().set(t, (.04, 0, -.03 - .012 * ease(t, 2.4, 2.8)), -4, moves(t, [(.4, "BREATHE"), (1.6, "BREATHE"), (3, "BREATHE")], True), SQUINT)
    look((.1, .03, .33), 4, 5, 1.42)


def firstgift(t):
    door(62)
    fly(berry(), t, 1.4, (.85, -.36, .06), (.42, -.07, .20))
    he().set(t, (.06, 0, -.02), -4, moves(t, [(.2, "BREATHE"), (2.3, "EAT")], True), SQUINT if t < 2.3 else SLEEPY)
    look((.1, .03, .33), 4, 5, 1.42)


def curious(t):
    door(62 + 60 * ease(t, .2, 1.3))
    he().set(t, (.06 + .11 * ease(t, .5, 1.5), 0, -.02 + .055 * ease(t, .5, 1.5)), -8 + 14 * ease(t, 2.4, 3.2), moves(t, [(1.6, "BREATHE"), (3, "BREATHE")], True), SQUINT)
    look((.1, .03, .33), 4, 5, 1.42)


def leaves(t):
    door(122)
    at, pose, pitch = hopping(t, [1.0, 2.1, 3.0], INSIDE, 0)
    at.z += (.012 - .035) * ease(t, 1.2, 1.7)
    if t > 4:
        pose = moves(t, [(4.0, "HAPPY")])
    he().set(t, at, 0, pose, None if t < 4 else HAPPY, pitch)
    look((.1 + .1 * ease(t, 1, 4), .03, .33), 4, 5, 1.42 + .1 * ease(t, 1, 4))


def daily(t):
    door(122)
    yaw = 10 - 46 * (t >= 5.0) + 60 * (t >= 6.2)
    at, pose, pitch = hopping(t, [5.0], (.86, .06, .012), -36)
    at2, pose2, pitch2 = hopping(t, [6.2], at, 24)
    if t >= 6.2:
        at, pose, pitch = at2, pose2, pitch2
    if t < 5:
        pose = moves(t, [(.2, "BREATHE"), (1.2, "LOOK_ABOUT"), (3.4, "WIGGLE"), (4.1, "BREATHE")])
    he().set(t, at, yaw if t < 5 or t >= 6.2 else -36, pose, None, pitch)
    look((.88, .02, .21), 8, 9, 1.25)


def wave(t):
    door(122)
    he().set(t, YARD, 8, moves(t, [(.4, "WAVE"), (1.7, "WAVE")]))
    look((.90, 0, .19), 6, 8, .98)


def cuddle(t):
    door(122)
    he().set(t, YARD, 8, moves(t, [(.5, "HAPPY"), (1.4, "HAPPY")]))
    look((.90, 0, .19), 6, 8, .98)


def food(t):
    door(122)
    fly(berry(), t, .7, (1.0, -.40, .05), (1.06, -.02, .19), .16)
    he().set(t, YARD, 4, moves(t, [(1.55, "EAT"), (3.2, "BREATHE")]), None if t < 1.55 else SLEEPY)
    look((.90, 0, .19), 6, 8, .98)


def clothes(t):
    door(122)
    o = present()
    fly(o, t, .7, (1.0, -.40, .02), (1.06, -.02, .13), .16)
    for r in _frogs["ribbons"]:
        r.hide_render = o.hide_render
    he().set(t, YARD, 4, moves(t, [(1.6, "HAPPY"), (3.0, "WIGGLE")]), None if t < 1.6 else HAPPY)
    look((.90, 0, .19), 6, 8, .98)


def hungry(t):
    door(122)
    he().set(t, YARD, 4, moves(t, [(.5, "BREATHE"), (1.8, "BREATHE")]), SAD if t < 2.4 else None)
    look((.90, 0, .19), 6, 8, .98)


def sick(t):
    door(122)
    o = soup()
    fly(o, t, 1.2, (1.0, -.40, .02), (1.07, -.02, .10), .12)
    _frogs["soup_in"].hide_render = o.hide_render
    he().set(t, YARD, 4, moves(t, [(.3, "BREATHE"), (2.1, "EAT"), (3.6, "WIGGLE")]), SAD if t < 2.1 else SLEEPY)
    look((.90, 0, .19), 6, 8, .98)


def pair(t):
    door(122)
    he().set(t, (.86, -.24, .012), 32, moves(t, [(.4, "BREATHE"), (2.0, "HAPPY")]))
    frog("she", "adult", .94, **SHE).set(t + .9, (.86, .24, .012), -20, moves(t, [(.9, "BREATHE"), (2.0, "HAPPY")]))
    look((.88, 0, .20), 6, 8, 1.35)


def child(t):
    door(122)
    he().set(t, (.70, -.40, .012), 34, moves(t, [(.4, "BREATHE"), (1.8, "BREATHE")]))
    frog("she", "adult", .94, **SHE).set(t + .9, (.70, .40, .012), -32, moves(t, [(.9, "BREATHE"), (2.2, "BREATHE")]))
    frog("child", "jelly", .46, **KID).set(t, (.98, 0, .012), 12, moves(t, [(.6, "WOBBLE")]), SLEEPING)
    look((.88, 0, .21), 6, 9, 1.55)


def family(t):
    door(122)
    he().set(t, (.80, -.34, .012), 20, moves(t, [(.4, "WAVE"), (2.2, "HAPPY")]))
    frog("she", "adult", .94, **SHE).set(t + .9, (.80, .34, .012), -18, moves(t, [(.9, "WIGGLE"), (2.2, "HAPPY")]))
    frog("little", "baby", .60, **KID).set(t + .4, (.98, 0, .012), 12, moves(t, [(.7, "BREATHE"), (2.2, "HAPPY")]))
    look((.4, .03, .45), 4, 6, 2.2)


FILM = {"title": (2.5, title), "jelly": (4, jelly), "pop": (3.5, pop), "baby": (4, baby), "kid": (3, kid), "shy": (4, shy), "firstgift": (5, firstgift),
        "curious": (4.5, curious), "leaves": (5.5, leaves), "daily": (7.4, daily), "wave": (3.2, wave), "cuddle": (3, cuddle), "food": (4.8, food),
        "clothes": (4.5, clothes), "hungry": (3.5, hungry), "sick": (5, sick), "pair": (4.5, pair), "child": (3.5, child), "family": (4.5, family)}
if __name__ == "__main__":
    import time
    H["shade"].hide_render = True
    for want in WANT:
        name, _, moment = want.partition("@")                      # NAME@SECONDS renders one still
        name, _, step = name.partition(":")
        seconds, act = FILM[name]
        for v in _frogs.values():                             # everybody off, then the act brings on its own
            if isinstance(v, Frog):
                v.set(0, (0, 0, -9), hide=True)
            for o in ([v] if isinstance(v, bpy.types.Object) else v if isinstance(v, list) else []):
                o.hide_render = True
        door(122)
        H["shade"].hide_render = name not in ("title", "shy", "firstgift")
        t0, frames = time.time(), range(0, round(seconds * FPS), int(step or 1))
        if moment:
            frames = [round(float(moment) * FPS)]
        for i in frames:
            out = Path(K["OUT"]) / f"{name}_{i:04d}.png"
            if out.exists():                                  # goes on where a stopped run ended
                continue
            act(i / FPS)
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)
        print("rendered", name, len(frames), round((time.time() - t0) / len(frames), 2), "s per frame", flush=True)
