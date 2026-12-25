"""Shared pieces of the concept scenes: Spriglets, egg, nest, grass, light and camera. Preview only.

Imported by the render_*.py scripts, which run as: ... --python tools/render_X.py -- OUTPUT_FOLDER EYE_FOLDER
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402

OUT, EYES = (Path(a) for a in sys.argv[sys.argv.index("--") + 1:][:2])
scene = bpy.context.scene
T = P.ART / "textures"


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1,)


def paint(name, color, rough=0.9, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.08
    if glow:
        b.inputs["Emission Color"].default_value = srgb(color)
        b.inputs["Emission Strength"].default_value = glow
    return m


INK = paint("ink_line", "#5a3a20")
INK.use_backface_culling = INK.use_backface_culling_shadow = True


def add(name, verts, faces, mat, at=(0, 0, 0), ink=0.0022):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.materials.append(INK)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    o = bpy.data.objects.new(name, me)
    o.location = at
    scene.collection.objects.link(o)
    if ink:
        s = o.modifiers.new("ink", "SOLIDIFY")
        s.thickness, s.offset, s.use_flip_normals, s.material_offset, s.use_rim = ink, 1.0, True, 1, False
    return o


def lathe(name, profile, mat, at=(0, 0, 0), n=48, ink=0.0022, wobble=0.0):
    """Turn (radius, height) pairs, listed bottom to top, around Z."""
    v, f = [], []
    for r, z in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            k = 1 + wobble * math.sin(3 * a + 1)
            v.append((r * k * math.cos(a), r * k * math.sin(a), z))
    for j in range(len(profile) - 1):
        for i in range(n):
            k = (i + 1) % n
            f.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    return add(name, v, f, mat, at, ink)


def ball(name, mat, at, size, normal=(0, 0, 1), ink=0.0018):
    pts = [(max(math.sin(math.pi * i / 16), 1e-4), -math.cos(math.pi * i / 16)) for i in range(17)]
    o = lathe(name, pts, mat, (0, 0, 0), 28, 0)
    for v in o.data.vertices:
        v.co = Vector(v.co[i] * size[i] for i in range(3))
    if ink:
        s = o.modifiers.new("ink", "SOLIDIFY")
        s.thickness, s.offset, s.use_flip_normals, s.material_offset, s.use_rim = ink, 1.0, True, 1, False
    o.matrix_world = Matrix.Translation(at) @ Vector(normal).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o


TAU = 2 * math.pi


def nz(x, y, z, f=1.0):
    return noise.noise(Vector((x * f, y * f, z * f)))


def lerp(a, b, t):
    t = min(max(t, 0), 1)
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def natural(name, rough, bump, scale, stretch=(1, 1, 1)):
    """Vertex colours plus fine surface grain."""
    m = paint(name, "#ffffff", rough)
    t, link = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in t if n.type == "BSDF_PRINCIPLED")
    b.inputs["Specular IOR Level"].default_value = 0.35 if rough < 0.6 else 0.10
    a = t.new("ShaderNodeVertexColor")
    a.layer_name = "tint"
    link.new(a.outputs["Color"], b.inputs["Base Color"])
    co, mp, n, bp = (t.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexNoise", "Bump"))
    mp.inputs["Scale"].default_value = stretch
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, 6
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = bump, 0.01
    link.new(co.outputs["Object"], mp.inputs["Vector"])
    link.new(mp.outputs["Vector"], n.inputs["Vector"])
    link.new(n.outputs["Fac"], bp.inputs["Height"])
    link.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def tint(o, colour):
    layer = o.data.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(o.data.vertices):
        layer.data[i].color = (*colour(v.co)[:3], 1)
    return o


def grid(name, rows, n, point, mat, colour, m, ink=0.0022, close=False):
    v = [point(j / (rows - 1), TAU * i / n) for j in range(rows) for i in range(n)]
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(rows - 1) for i in range(n)]
    if close:
        f += [tuple(reversed(range(n))), tuple(range((rows - 1) * n, rows * n))]
    o = tint(add(name, v, f, mat, ink=ink), colour)
    o.matrix_world = m
    return o


def tube(name, pts, r, mat, ink=0.0014, k=8):
    v, f, pts = [], [], [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.orthogonal().normalized() if i == 0 else (a - t * a.dot(t)).normalized()
        q = r(i / (len(pts) - 1)) if callable(r) else r
        v += [p + (a * math.cos(TAU * j / k) + t.cross(a) * math.sin(TAU * j / k)) * q for j in range(k)]
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(pts) - 1) for j in range(k)]
    f += [tuple(reversed(range(k))), tuple(range(len(v) - k, len(v)))]
    return add(name, v, f, mat, ink=ink)


def snail(m):
    """The "big monster"."""
    skin, shell_c = paint("snail", "#e6c79a"), paint("snail_shell", "#c67a4a", 0.5)
    body = tube("snail", [m @ Vector((x, 0, z)) for x, z in ((-0.055, 0.004), (-0.03, 0.009), (0.0, 0.012), (0.030, 0.014), (0.045, 0.028), (0.050, 0.042))], lambda t: 0.004 + 0.011 * min(1, t * 2.2), skin, 0.0014, 12)
    ball("snail_head", skin, m @ Vector((0.051, 0, 0.046)), (0.014,) * 3, ink=0.0012)
    for s in (-1, 1):
        tube("feeler", [m @ Vector(q) for q in ((0.053, 0.006 * s, 0.055), (0.058, 0.010 * s, 0.076))], 0.0022, skin, 0.0008)
        ball("snail_eye", paint("snail_eye", "#2a1a12", 0.3), m @ Vector((0.058, 0.010 * s, 0.079)), (0.0050,) * 3, ink=0)
    coil = [m @ Vector((-0.012 + 0.030 * (1 - t) * math.cos(4.4 * math.pi * t - 0.6), 0, 0.050 + 0.030 * (1 - t) * math.sin(4.4 * math.pi * t - 0.6))) for t in [i / 70 for i in range(69)]]
    tube("snail_shell", coil, lambda t: 0.017 * (1 - t) ** 0.6 + 0.004, shell_c, 0.0014, 14)


# --- the Spriglets --------------------------------------------------------------------------
parts = [o for o in bpy.data.objects if o.type == "MESH" and o.get("spriglet_link")]
for o in parts:
    o.hide_render = True


def dressed(material, image, tag):
    m = material.copy()
    m.name = f"{material.name}_{tag}"
    m.node_tree.nodes["spriglet_texture"].image = bpy.data.images.load(str(image), check_existing=True)
    return m


def islands(me):
    """Connected pieces of a mesh, as lists of vertex numbers."""
    up = list(range(len(me.vertices)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for e in me.edges:
        up[top(e.vertices[0])] = top(e.vertices[1])
    out = {}
    for i in up:
        out.setdefault(top(i), [])
    for i in range(len(up)):
        out[top(i)].append(i)
    return list(out.values())


def drop_feet(o):
    v = np.array([tuple(q.co) for q in o.data.vertices])
    gone = {i for part in islands(o.data) if (P.foot_sdf(P.foot_local(v[part])) < 0.005).all() for i in part}
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[b.verts[i] for i in gone], context="VERTS")
    b.to_mesh(o.data)
    b.free()


def feet(pose, style):
    """Webbed or sticky feet, melted together from simple volumes."""
    skin = paint("foot", "#f3805f")
    for side in (1, -1):
        c, yaw = P.FOOT["centre"], P.FOOT["yaw"]
        bits = []
        if style == "webbed":
            bits += [ball("b", skin, (-0.006, 0, 0.012), (0.044, 0.034, 0.028), ink=0), ball("b", skin, (0.040, 0, 0.0055), (0.047, 0.060, 0.0060), ink=0)]
            toes, r, tip = ((-40, 0.080), (0, 0.094), (40, 0.080)), 0.0080, (0.0105, 0.0095, 0.0095)
        else:
            bits += [ball("b", skin, (-0.008, 0, 0.012), (0.038, 0.031, 0.027), ink=0)]
            toes, r, tip = ((-42, 0.070), (0, 0.084), (42, 0.070)), 0.0085, (0.0200, 0.0200, 0.0130)
        for deg, reach in toes:
            d = Vector((math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0))
            bits += [tube("b", [d * (reach * t) + Vector((0, 0, 0.012)) for t in (0, 0.5, 1)], r, skin, 0), ball("b", skin, d * reach + Vector((0, 0, 0.012)), tip, ink=0)]
        v, f = [], []
        for o in bits:
            n = len(v)
            v += [o.matrix_basis @ q.co for q in o.data.vertices]
            f += [tuple(i + n for i in q.vertices) for q in o.data.polygons]
            bpy.data.objects.remove(o)
        place = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(yaw, 4, "Z")
        v = [place @ q for q in v]
        o = add("foot", [(q.x, q.y * side, max(q.z, 0.0004)) for q in v], f if side > 0 else [tuple(reversed(q)) for q in f], skin, ink=0)
        m = o.modifiers.new("melt", "REMESH")
        m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", 0.0021, True
        m = o.modifiers.new("soft", "SMOOTH")
        m.factor, m.iterations = 0.5, 5
        m = o.modifiers.new("ink", "SOLIDIFY")
        m.thickness, m.offset, m.use_flip_normals, m.material_offset, m.use_rim = 0.0018, 1.0, True, 1, False
        o.matrix_world = pose


def spriglet(tag, body, eyes, tail, at, yaw, scale=1.0, bud=1.0, roll=0.0, shape=0, eye_grow=1.0, foot="round"):
    pose = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(roll), 4, "X") @ Matrix.Scale(scale, 4)
    pick = {"spriglet_body": 0, "spriglet_eyes": shape, "spriglet_tail": tail}
    seats = {"spriglet_tail": P.tail_seat()[0]}
    for src in parts:
        link = src["spriglet_link"]
        if src["spriglet_lod"] != "high" or src.get("spriglet_face") != pick.get(link, "none"):
            continue
        o = src.copy()
        o.data = src.data.copy()
        o.hide_render = False
        scene.collection.objects.link(o)
        image = {"spriglet_body": T / f"{body}.png", "spriglet_eyes": eyes}.get(link)
        if image:
            for i, m in enumerate(o.data.materials):
                o.data.materials[i] = dressed(m, image, tag)
        if link == "spriglet_body" and foot != "round":
            drop_feet(o)
        if link == "spriglet_eyes" and eye_grow != 1:               # babies: the same eyes, larger on the face
            c = P.eye_frame()[0]
            for v in o.data.vertices:
                side = Vector((c[0], math.copysign(c[1], v.co.y), c[2]))
                v.co = side + (v.co - side) * eye_grow
        local = Matrix()
        if link in seats and bud != 1:
            c = Matrix.Translation(Vector(seats[link]))
            local = c @ Matrix.Scale(bud, 4) @ c.inverted()
        o.matrix_world = pose @ local
    if foot != "round":
        feet(pose, foot)
    return pose


def blossom(pose, at, normal, size, colour="#ffd9e0"):
    petal, heart = paint("blossom", colour), paint("blossom_heart", "#f2b53c")
    q = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    base = pose @ Matrix.Translation(at) @ q
    for i in range(5):
        a = 2 * math.pi * i / 5
        o = ball("petal", petal, (0, 0, 0), (size * 0.62, size * 0.50, size * 0.20))
        o.matrix_world = base @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((size * 0.62, 0, 0))
    o = ball("heart", heart, (0, 0, 0), (size * 0.36,) * 2 + (size * 0.30,))
    o.matrix_world = base @ Matrix.Translation((0, 0, size * 0.12))


def egg_profile(h, r, lo=0.0, hi=1.0, n=26):
    out = []
    for i in range(n + 1):
        t = lo + (hi - lo) * i / n
        a = math.pi * t
        out.append((max(r * math.sin(a) * (1 + 0.16 * math.cos(a)), 1e-4), h * (1 - math.cos(a)) / 2))
    return out


def egg(at, h, shell, mark, seed):
    r = h * 0.40
    lathe("egg", egg_profile(h, r), shell, at)
    rng = random.Random(seed)

    def skin(t, a):
        q = r * math.sin(math.pi * t) * (1 + 0.16 * math.cos(math.pi * t)) + 0.0008
        return at[0] + q * math.cos(a), at[1] + q * math.sin(a), at[2] + h * (1 - math.cos(math.pi * t)) / 2
    for i in range(26):                                     # spots painted onto the curve of the shell
        t, a = 0.20 + 0.62 * ((i * 0.618) % 1), i * 1.31 + rng.uniform(-0.3, 0.3)
        s, wide = h * rng.uniform(0.035, 0.085), r * math.sin(math.pi * t)
        v, f = [skin(t, a)], []
        for ring in range(1, 5):
            for k in range(20):
                b = 2 * math.pi * k / 20
                v.append(skin(t + s * ring / 4 * math.sin(b) / (h * 1.45), a + s * ring / 4 * math.cos(b) / wide))
        f += [(0, 1 + k, 1 + (k + 1) % 20) for k in range(20)]
        f += [(1 + 20 * g + k, 21 + 20 * g + k, 21 + 20 * g + (k + 1) % 20, 1 + 20 * g + (k + 1) % 20) for g in range(3) for k in range(20)]
        add("mark", v, f, mark, ink=0)


def cracked_shell(at, h, r, shell):
    """Lower half of a hatched egg with a zigzag edge."""
    n, rows, v, f = 40, 12, [], []
    for j in range(rows):
        for i in range(n):
            t = (0.46 + (0.055, 0.0, -0.045, 0.0)[i % 4] * (1 + 0.4 * math.sin(i))) * j / (rows - 1)
            a, w = 2 * math.pi * i / n, math.pi * t
            q = max(r * math.sin(w) * (1 + 0.16 * math.cos(w)), 1e-4)
            v.append((q * math.cos(a), q * math.sin(a), h * (1 - math.cos(w)) / 2))
    for j in range(rows - 1):
        for i in range(n):
            k = (i + 1) % n
            f.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    return add("cracked_shell", v, f, shell, at)


def nest(at, r):
    twig, moss = paint("twig", "#b98a50"), paint("moss_bed", "#a8b45a")
    rng = random.Random(4)
    for k in range(3):
        rr, z = r * (1.0 + 0.07 * k), r * (0.14 + 0.17 * k)
        n, m, v, f = 40, 10, [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            w = r * (0.15 + 0.025 * math.sin(5 * a + k * 2))
            for j in range(m):
                b = 2 * math.pi * j / m
                v.append(((rr + w * math.cos(b)) * math.cos(a), (rr + w * math.cos(b)) * math.sin(a), z + w * math.sin(b)))
                f.append((i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m))
        add("nest", v, f, twig, at)
    ball("bed", moss, Vector(at) + Vector((0, 0, r * 0.16)), (r * 0.98, r * 0.98, r * 0.20), ink=0)
    for i in range(9):
        a = 2 * math.pi * i / 9 + rng.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), math.sin(a), 0))
        ball("nest_leaf", moss, Vector(at) + d * r * 1.16 + Vector((0, 0, r * 0.42)), (r * 0.24, r * 0.13, r * 0.03), (d + Vector((0, 0, 0.8))))


def grass(seed, spots):
    a, b = paint("grass_a", "#93ab4c"), paint("grass_b", "#b4bd5c")
    rng = random.Random(seed)
    for x, y in spots:
        for i in range(8):
            h, w, t = rng.uniform(0.10, 0.23), rng.uniform(0.008, 0.013), rng.uniform(0, 6.28)
            lean, side = rng.uniform(0.02, 0.08), Vector((-math.sin(t), math.cos(t), 0))
            v, f, base = [], [], Vector((x + rng.uniform(-.05, .05), y + rng.uniform(-.05, .05), 0))
            for j in range(6):
                s = j / 5
                c = base + Vector((math.cos(t), math.sin(t), 0)) * lean * s * s + Vector((0, 0, h * s))
                v += [c - side * w * (1 - s ** 2), c + side * w * (1 - s ** 2) + Vector((0, 0, 1e-4))]
            f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(5)]
            add("grass", v, f, rng.choice((a, b)), ink=0)


# --- stage ------------------------------------------------------------------------------------
names = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
scene.render.engine = next(e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in names)
scene.eevee.taa_render_samples = 32
scene.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("Studio")
scene.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (1.0, 0.92, 0.82, 1), 0.85
sun = bpy.data.lights.new("Key", "SUN")
sun.energy, sun.angle = 1.6, math.radians(18)
so = bpy.data.objects.new("Key", sun)
so.rotation_euler = (-Vector((0.8, 0.45, 1.1))).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(so)
add("floor", [(-9, -9, -.001), (9, -9, -.001), (9, 9, -.001), (-9, 9, -.001)], [(0, 1, 2, 3)], paint("paper", "#f3e2bd"), ink=0)
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"


def shoot(name, target, az, el, span, size):
    a, e = math.radians(az), math.radians(el)
    out = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    cam.location, cam.rotation_euler = Vector(target) + out * 5, out.to_track_quat("Z", "Y").to_euler()
    cam.data.ortho_scale = span
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
