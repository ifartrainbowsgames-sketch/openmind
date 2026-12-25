"""Pre-alpha traits side by side: blender ... --python tools/preview_look_traits.py -- OUT EYES TEXTURES row [row ...]. Preview only."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from scene_kit import *  # noqa: E402,F403
_a = sys.argv[sys.argv.index("--") + 3:]
TX, ONLY = Path(_a[0]), _a[1:]
STEP = 0.52
bpy.data.objects["floor"].scale = (40, 40, 1)


def sparkle(o, kind):
    """tiny glittering dots on the skin"""
    for m in o.data.materials:
        if not m or not m.node_tree or "spriglet_texture" not in m.node_tree.nodes:
            continue
        t, l = m.node_tree.nodes, m.node_tree.links
        b = next(n for n in t if n.type == "BSDF_PRINCIPLED")
        co, total = t.new("ShaderNodeTexCoord"), t.new("ShaderNodeMath")
        total.operation = "MAXIMUM"
        for k, (scale, cut, size) in enumerate(((75, .62, .24), (150, .66, .30))):
            v, s = t.new("ShaderNodeTexVoronoi"), t.new("ShaderNodeSeparateColor")
            v.inputs["Scale"].default_value = scale
            l.new(co.outputs["Object"], v.inputs["Vector"]); l.new(v.outputs["Color"], s.inputs["Color"])
            a, d, p = (t.new("ShaderNodeMath") for _ in range(3))
            a.operation, d.operation, p.operation = "GREATER_THAN", "LESS_THAN", "MULTIPLY"
            l.new(s.outputs[0], a.inputs[0]); a.inputs[1].default_value = cut
            l.new(v.outputs["Distance"], d.inputs[0]); d.inputs[1].default_value = size
            l.new(a.outputs[0], p.inputs[0]); l.new(d.outputs[0], p.inputs[1]); l.new(p.outputs[0], total.inputs[k])
            if kind == "rainbow" and k == 0:
                h = t.new("ShaderNodeCombineColor"); h.mode = "HSV"; h.inputs[1].default_value, h.inputs[2].default_value = .65, 1
                sep = t.new("ShaderNodeSeparateXYZ"); l.new(co.outputs["Object"], sep.inputs["Vector"])
                q = t.new("ShaderNodeMath"); q.operation = "MULTIPLY_ADD"; q.inputs[1].default_value, q.inputs[2].default_value = 3.2, .6
                l.new(sep.outputs["Y"], q.inputs[0]); w = t.new("ShaderNodeMath"); w.operation = "FRACT"; l.new(q.outputs[0], w.inputs[0]); l.new(w.outputs[0], h.inputs[0])
                l.new(h.outputs["Color"], b.inputs["Emission Color"])
        if kind != "rainbow":
            b.inputs["Emission Color"].default_value = srgb({"gold": "#ffcf4a", "pearl": "#ffffff"}[kind])
        g = t.new("ShaderNodeMath"); g.operation = "MULTIPLY"; g.inputs[1].default_value = (1.0 if kind != "rainbow" else .8)
        l.new(total.outputs[0], g.inputs[0]); l.new(g.outputs[0], b.inputs["Emission Strength"])


def new_tail(pose, kind):
    stem = paint("stem", "#8a9c45")
    c, nrm = Vector((-.215, 0, .125)), Vector((-1, 0, .30)).normalized()
    if kind != "shell":
        tube("stem", [pose @ Vector(p) for p in ((-.140, 0, .055), (-.175, 0, .062), (-.200, 0, .090), (-.208, 0, .120))], .0075, stem, .0014)
    base = pose @ Matrix.Translation(c) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
    if kind == "flower":
        a, h = paint("petal6", "#ffb3c8"), paint("heart6", "#f7c440")
        for i in range(6):
            o = ball("petal", a, (0, 0, 0), (.034, .025, .010), ink=.0018); o.matrix_world = base @ Matrix.Rotation(TAU * i / 6, 4, "Z") @ Matrix.Translation((.036, 0, 0))
        o = ball("heart", h, (0, 0, 0), (.021, .021, .014), ink=.0014); o.matrix_world = base @ Matrix.Translation((0, 0, .008))
    if kind == "star":
        v, f, n = [], [], 60
        for j, (k, z) in enumerate(((.02, .021), (.45, .018), (.85, .008), (1, 0), (.85, -.008), (.02, -.012))):
            for i in range(n):
                a = TAU * i / n; w = abs(((a / (TAU / 5) + .5) % 1) - .5) * 2; r = .066 * (1 - .46 * w ** .85) * k
                v.append((r * math.cos(a), r * math.sin(a), z * (1 - .3 * w)))
        f = [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(5) for i in range(n)]
        o = add("star", v, f, paint("startail", "#ffd04e", .5), ink=.0020); o.matrix_world = base @ Matrix.Rotation(math.pi / 2, 4, "Z")
    if kind == "shell":
        n, v, m = 90, [], 14
        for j in range(m + 1):
            for i in range(n + 1):
                a = math.radians(-78 + 156 * i / n); q = j / m; rib = abs(math.cos(a * 4.04)) ** .7
                r = .112 * q * (.90 + .16 * rib * q) * (1 - .16 * abs(a / 1.36) ** 2)
                v.append((r * math.cos(a), r * math.sin(a), .026 * math.sin(math.pi * min(q * .9 + .06, 1)) * (.25 + .75 * rib)))
        f = [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(m) for i in range(n)]
        mat = natural("shelltail", .4, .02, 40); mat.use_backface_culling = False
        o = add("shell", v, f, mat, ink=.0020)
        tint(o, lambda p: lerp(srgb("#ff8fae"), srgb("#ffe9d2"), math.hypot(p.x, p.y) / .118))
        up = pose @ Matrix.Translation((-.165, 0, .055)) @ Matrix(((0, 0, -1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))) @ Matrix.Rotation(math.radians(-22), 4, "Y")
        o.matrix_world = up


def row(name, looks, camera):
    if ONLY and name not in ONLY:
        return
    before, n = set(bpy.data.objects), len(looks)
    for i, look in enumerate(looks):
        q = dict(body="c_moss", eye="e_cocoa", ES=0, FT="round", TL=0, yaw=0, GL=None) | look
        had = set(bpy.data.objects)
        pose = spriglet(f"{name}{i}", str(TX / q["body"]), TX / f"{q['eye']}.png", q["TL"] if isinstance(q["TL"], int) else 9, (0, STEP * (i - (n - 1) / 2), 0), q["yaw"], shape=q["ES"], foot=q["FT"])
        if isinstance(q["TL"], str):
            new_tail(pose, q["TL"])
        if q["GL"]:
            for o in set(bpy.data.objects) - had:
                if o.get("spriglet_link") == "spriglet_body":
                    sparkle(o, q["GL"])
    z, el, high = camera
    shoot("alpha_" + name, (0, 0, z), 0, el, STEP * n, (440 * n, high))
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)


FULL, FACE = (.19, 6, 400), (.25, 4, 235)
C = ("moss", "butter", "coral", "pond-blue", "lavender", "bubblegum", "snow", "midnight")
E = ("cocoa", "amber", "jade", "ocean", "rose", "violet", "gold", "rainbow")
K = ("spots", "clear", "freckles", "bands", "hearts", "stars", "strawberry", "galaxy")
row("color1", [dict(body=f"c_{c}", eye=f"e_{e}") for c, e in zip(C[:4], E)], FULL)
row("color2", [dict(body=f"c_{c}", eye=f"e_{e}") for c, e in zip(C[4:], ("violet", "rose", "ocean", "gold"))], FULL)
row("belly", [dict(body=f"b_{b}", eye=e) for b, e in (("cream", "e_cocoa"), ("peach", "e_amber"), ("mint", "e_rose"), ("sky", "e_violet"))], FULL)
row("pattern1", [dict(body=f"p_{k}", yaw=62) for k in K[:4]], (.19, 12, 400))
row("pattern2", [dict(body=f"p_{k}", yaw=62, eye=e) for k, e in zip(K[4:], ("e_rose", "e_gold", "e_jade", "e_violet"))], (.19, 12, 400))
row("glitter", [dict(body="c_lavender", eye="e_violet"), dict(body="c_coral", GL="gold"), dict(body="c_pond-blue", eye="e_ocean", GL="pearl"), dict(body="p_stars", eye="e_rainbow", GL="rainbow")], FULL)
row("eye1", [dict(eye=f"e_{e}", body="c_butter") for e in E[:4]], FACE)
row("eye2", [dict(eye=f"e_{e}", body="c_butter") for e in E[4:]], FACE)
row("pupil", [dict(eye=f"u_{p}", body=b) for p, b in (("round", "c_moss"), ("star", "c_lavender"), ("heart", "c_bubblegum"), ("moon", "c_pond-blue"))], FACE)
row("shape", [dict(ES=i) for i in range(3)], FACE)
row("feet", [dict(FT=k, body=b, yaw=10) for k, b in (("round", "c_moss"), ("webbed", "c_pond-blue"), ("sticky", "c_butter"))], (.045, 34, 300))
row("tail1", [dict(TL=i, body=b, yaw=158) for i, b in ((0, "c_butter"), (1, "c_moss"), (2, "c_coral"))], (.19, 10, 400))
row("tail2", [dict(TL=k, body=b, yaw=158) for k, b in (("flower", "c_pond-blue"), ("shell", "c_lavender"), ("star", "c_midnight"))], (.19, 10, 400))
print("rendered")
