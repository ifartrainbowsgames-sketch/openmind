"""Validation renders. Two stages in one file so the shot list lives in one place.

    blender --background --factory-startup source/spriglet_master.blend --python tools/render_validation.py -- [group ...]
    python tools/render_validation.py            # composes the sheets with Pillow

Stage one renders frames from the master .blend into renders/_frames. Stage two labels them.
These are Blender previews of the source assets, not Second Life screenshots.
"""
import itertools
import json
import math
import os
import sys
from pathlib import Path

ART = Path(__file__).resolve().parents[1]
FRAMES, OUT = ART / "renders" / "_frames", ART / "renders"
sys.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE
sys.path.insert(0, str(Path(__file__).parent))

VIEWS = {"front": (0, 4), "three_quarter": (38, 12), "side": (90, 4), "back": (180, 4), "back_quarter": (142, 14)}
LODS = ("high", "medium", "low", "lowest")
# Expected change distances at LOD factor 1.125 are about 2.0, 6.8 and 13.6 m for the D-011 box (export/gate0/HANDOFF.md)
DISTANCES = ((1.0, "high"), (2.5, "medium"), (5.0, "medium"), (7.0, "low"), (10.0, "low"), (14.0, "lowest"), (20.0, "lowest"))


def shots(P):
    """name -> settings. Anything omitted uses the default animal, High LOD, orthographic."""
    s = {"hero": dict(view=(56, 12), px=900, zoom=1.0, up=0.195), "hero_low": dict(view=(24, 6), px=900, zoom=1.0, up=0.195)}
    bc, pt, ec = (list(P.ALLELES[g]) for g in ("BC", "PT", "EC"))
    for v in VIEWS:
        s[f"turn_{v}"] = dict(view=v, px=640)
        s[f"wire_{v}"] = dict(view=v, px=640, wire=True)
    for lod in LODS:
        for v in ("three_quarter", "side", "front", "back"):
            s[f"lod_{lod}_{v}"] = dict(view=v, px=420, lod=lod)
    for d, lod in DISTANCES:
        s[f"far_{d:g}"] = dict(view="three_quarter", px=300, lod=lod, distance=d)
    for c, p in itertools.product(bc, pt):
        s[f"body_{c}_{p}"] = dict(view=(112, 14), px=300, BC=c, PT=p)
    for c in bc:
        s[f"bodyfront_{c}"] = dict(view="three_quarter", px=300, BC=c)
    for e, c in itertools.product(range(3), ec):
        s[f"eye_{e}_{c}"] = dict(view=(20, 6), px=300, eyes=e, EC=c, zoom=0.62, up=0.235)
    for e in range(3):
        s[f"eye_{e}_closed"] = dict(view=(20, 6), px=300, eyes=e, frame=12, zoom=0.62, up=0.235)
    for k, v in itertools.product(range(3), ("front", "side", "three_quarter")):
        s[f"crest_{k}_{v}"] = dict(view=v, px=300, crest=k)
    for k, v in itertools.product(range(3), ("back", "side", "back_quarter")):
        s[f"tail_{k}_{v}"] = dict(view=v, px=300, tail=k)
    for a, face in P.ACCESSORIES.items():
        k = P.FACES[P.CFG["accessories"]["link"]].index(face)
        for v in VIEWS:
            s[f"acc_{P.snake(a)}_{v}"] = dict(view=v, px=300, crest=k)
        for lod in LODS[1:]:
            s[f"acc_{P.snake(a)}_{lod}"] = dict(view="three_quarter", px=300, crest=k, lod=lod)
    for e, c, t in itertools.product(range(3), repeat=3):
        s[f"combo_{e}{c}{t}"] = dict(view=(62, 12), px=220, eyes=e, crest=c, tail=t)
    samples = os.environ.get("SPRIGLET_EYE_SAMPLES")            # folder of alternative eye sheets to compare
    for f in sorted(Path(samples).glob("*.png")) if samples else ():
        s[f"sample_{f.stem}_front"] = dict(view=(0, 4), px=640, eyetex=str(f.with_suffix("")), zoom=0.86, up=0.20)
        s[f"sample_{f.stem}_turn"] = dict(view=(34, 8), px=640, eyetex=str(f.with_suffix("")), zoom=0.95, up=0.20)
    motion = ART / "motion" / "motion_tables.v1.json"
    if motion.exists():
        for clip in json.loads(motion.read_text("utf-8"))["clips"]:
            for i, pose in enumerate(clip["preview"]):
                hop = clip["name"] == "hop_forward"              # the only clip that travels: pull back and center its path
                s[f"motion_{clip['name']}_{i}"] = dict(view=(74, 8), px=240, pose=pose, zoom=1.7 if hop else 1.25, up=0.24 if hop else 0.21,
                                                        ahead=0.125 if hop else 0)
    return s


# --- stage one: Blender ---------------------------------------------------------------------

def render(groups):
    import bpy
    import numpy as np
    from mathutils import Matrix, Quaternion, Vector
    import sg_parts as P

    scene = bpy.context.scene
    names = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
    scene.render.engine = next(e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in names)
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (1.0, 0.90, 0.78, 1)
    bg.inputs["Strength"].default_value = 0.78

    def light(name, energy, direction, angle):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.angle = energy, math.radians(angle)
        o = bpy.data.objects.new(name, d)
        o.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)
        return o
    key = light("Key", 1.75, (0.5, 0.45, 1.0), 18)
    floor_mesh = bpy.data.meshes.new("Floor")
    floor_mesh.from_pydata([(-9, -9, -0.0006), (9, -9, -0.0006), (9, 9, -0.0006), (-9, 9, -0.0006)], [], [(0, 1, 2, 3)])
    paper = bpy.data.materials.new("Paper")
    paper.use_nodes = True
    pb = next(n for n in paper.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    pb.inputs["Base Color"].default_value = (0.93, 0.80, 0.62, 1)
    pb.inputs["Roughness"].default_value = 1.0
    pb.inputs["Specular IOR Level"].default_value = 0.0
    floor_mesh.materials.append(paper)
    floor = bpy.data.objects.new("Floor", floor_mesh)
    scene.collection.objects.link(floor)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    line = bpy.data.materials.new("Wire")
    line.use_nodes = True
    lb = next(n for n in line.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    lb.inputs["Base Color"].default_value = (0.05, 0.03, 0.02, 1)
    parts = [o for o in bpy.data.objects if o.type == "MESH" and o.get("spriglet_link")]
    rest = {o.name: o.matrix_world.copy() for o in parts}
    images = {}

    def swap(face, texture):
        node = bpy.data.materials[face].node_tree.nodes["spriglet_texture"]
        if texture not in images:
            images[texture] = bpy.data.images.load(str(ART / "textures" / f"{texture}.png"), check_existing=True)
        node.image = images[texture]

    FRAMES.mkdir(parents=True, exist_ok=True)
    default = {"BC": "BC01", "PT": next(k for k, v in P.ALLELES["PT"].items() if v == "spots"), "EC": "EC01"}
    count = 0
    for name, s in shots(P).items():
        if groups and name.split("_")[0] not in groups:
            continue
        g = {**default, **{k: s[k] for k in ("BC", "PT", "EC") if k in s}}
        swap("f0_body", f"body_{g['BC']}_{g['PT']}")
        pick = {"spriglet_body": 0, "spriglet_eyes": s.get("eyes", 0), "spriglet_crest": s.get("crest", 0), "spriglet_tail": s.get("tail", 0)}
        pose = s.get("pose")
        frame = s.get("frame", 12 if pose and pose.get("eyes") == "closed" else 0)
        col, row = frame % 8, frame // 8
        for f in P.FACES["spriglet_eyes"][:3]:
            swap(f, s.get("eyetex") or f"eyes_{g['EC']}")
            bpy.data.materials[f].node_tree.nodes["spriglet_frame"].inputs["Location"].default_value = (col / 8, 1 - (row + 1) / 4, 0)
        lod = s.get("lod", "high")
        move = Matrix()
        if pose:
            pivot = Vector(P.BOX_LO + P.BOX_HI) / 2
            w, x, y, z = pose["rotation"][3], *pose["rotation"][:3]
            move = (Matrix.Translation(pivot + Vector(pose["offset"])) @ Quaternion((w, x, y, z)).to_matrix().to_4x4()
                    @ Matrix.Diagonal((*pose["size"], 1)) @ Matrix.Translation(-pivot))
        wires = []
        for o in parts:
            show = o["spriglet_lod"] == lod and o.get("spriglet_face") == pick[o["spriglet_link"]]
            o.hide_render = o.hide_viewport = not show
            o.matrix_world = move @ rest[o.name]
            if show and s.get("wire"):
                w = o.copy()
                w.data = o.data.copy()
                w.data.materials.clear()
                w.data.materials.append(line)
                for poly in w.data.polygons:
                    poly.material_index = 0
                m = w.modifiers.new("Wire", "WIREFRAME")
                m.thickness, m.use_even_offset, m.offset = 0.0009, False, 1.0
                scene.collection.objects.link(w)
                wires.append(w)
        az, el = (math.radians(a) for a in (VIEWS[s["view"]] if isinstance(s["view"], str) else s["view"]))
        out = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        target = Vector((-0.02 + s.get("ahead", 0), 0, s.get("up", 0.19)))
        cam.rotation_euler = out.to_track_quat("Z", "Y").to_euler()
        key.rotation_euler = (-(Matrix.Rotation(az, 3, "Z") @ Vector((0.55, 0.50, 1.0)))).to_track_quat("-Z", "Y").to_euler()
        if "distance" in s:  # what a 1080p window with SL's default 60 degree view would show, cropped 1:1
            cam.data.type = "PERSP"
            cam.data.sensor_fit = "VERTICAL"
            cam.data.angle = 2 * math.atan(math.tan(math.radians(30)) * s["px"] / 1080)
            cam.location = target + out * s["distance"]
        else:
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = 0.56 * s.get("zoom", 1.0)
            cam.location = target + out * 3
        scene.render.resolution_x = scene.render.resolution_y = s["px"]
        scene.render.filepath = str(FRAMES / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        for w in wires:
            bpy.data.objects.remove(w)
        count += 1
    print("rendered", count, "frames")


# --- stage two: Pillow ------------------------------------------------------------------------

def compose():
    from PIL import Image, ImageDraw, ImageFont
    import sg_parts as P

    def font(size):
        for f in ("georgia.ttf", "DejaVuSerif.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default(size)

    def sheet(filename, title, rows, cell, note=""):
        """rows: [(row label, [(frame, caption)])]"""
        left = 150 if any(r[0] for r in rows) else 16
        width = left + max(len(r[1]) for r in rows) * (cell + 10) + 16
        height = 92 + len(rows) * (cell + 40) + 10
        im = Image.new("RGB", (width, height), "#fbf1df")
        d = ImageDraw.Draw(im)
        d.text((18, 14), title, "#4a2e20", font(28))
        d.text((18, 54), note, "#7a5a44", font(16))
        for j, (label, items) in enumerate(rows):
            y = 88 + j * (cell + 40)
            d.text((18, y + cell // 2 - 10), label, "#4a2e20", font(18))
            for i, (frame, caption) in enumerate(items):
                x = left + i * (cell + 10)
                f = Image.open(FRAMES / f"{frame}.png").convert("RGB")
                im.paste(f if f.width == cell else f.resize((cell, cell), Image.LANCZOS), (x, y))
                d.text((x + 4, y + cell + 6), caption, "#7a5a44", font(16))
        im.save(OUT / filename, optimize=True)
        print("wrote", filename, im.size)

    A = P.ALLELES
    pretty = {"three_quarter": "three-quarter", "back_quarter": "back quarter"}
    preview = "Blender preview of the source asset. Not a Second Life capture."
    sheet("01_turnaround.png", "Spriglet adult: turnaround (moss, spots, round, cocoa, petal, leaf)",
          [("", [(f"turn_{v}", pretty.get(v, v)) for v in VIEWS])], 420, preview)
    sheet("02_wireframe.png", "High LOD topology", [("", [(f"wire_{v}", pretty.get(v, v)) for v in VIEWS])], 420,
          "Quad O-grid shells. Triangulated only in the export copy.")
    sheet("03_lods.png", "Intentional LODs at equal size", [(lod, [(f"lod_{lod}_{v}", pretty.get(v, v)) for v in
          ("three_quarter", "side", "front", "back")]) for lod in LODS], 300, "Enlarged for inspection. See the next sheet for real apparent size.")
    sheet("04_lod_distance.png", "Apparent size at distance", [("", [(f"far_{d:g}", f"{d:g} m, {lod}") for d, lod in DISTANCES])], 300,
          "1:1 pixels from a 1080p view at 60 degrees. LODs follow the expected distances at LOD factor 1.125; not measured in-world.")
    sheet("05_body_colors_patterns.png", "Sixteen body textures", [(A["BC"][c], [(f"bodyfront_{c}", "front, spots")] +
          [(f"body_{c}_{p}", A["PT"][p]) for p in A["PT"]]) for c in A["BC"]], 260, preview)
    sheet("06_eyes.png", "Eye shapes and colors", [(P.VARIANTS["spriglet_eyes"][e], [(f"eye_{e}_{c}", A["EC"][c]) for c in A["EC"]] +
          [(f"eye_{e}_closed", "blink frame 12")]) for e in range(3)], 260, preview)
    sheet("07_crest_tail.png", "Crest and tail variants", [(f"crest: {P.VARIANTS['spriglet_crest'][k]}", [(f"crest_{k}_{v}", pretty.get(v, v))
          for v in ("front", "side", "three_quarter")]) for k in range(3)] + [(f"tail: {P.VARIANTS['spriglet_tail'][k]}",
          [(f"tail_{k}_{v}", pretty.get(v, v)) for v in ("back", "side", "back_quarter")]) for k in range(3)], 260, preview)
    sheet("08_all_27_combinations.png", "All 27 shape combinations", [(f"eyes: {P.VARIANTS['spriglet_eyes'][e]}",
          [(f"combo_{e}{c}{t}", f"{P.VARIANTS['spriglet_crest'][c]} / {P.VARIANTS['spriglet_tail'][t]}") for c in range(3) for t in range(3)])
          for e in range(3)], 200, preview)
    sheet("11_accessory_placeholders.png", "Accessory placeholders on the crest link", [(a, [(f"acc_{P.snake(a)}_{v}", pretty.get(v, v)) for v in VIEWS] +
          [(f"acc_{P.snake(a)}_{lod}", lod) for lod in LODS[1:]]) for a in P.ACCESSORIES], 220,
          "Low-detail stand-ins so Gate 0 measures the intended cost. Each replaces the crest. Final designs come later.")
    motion = ART / "motion" / "motion_tables.v1.json"
    if motion.exists():
        clips = json.loads(motion.read_text("utf-8"))["clips"]
        sheet("09_motion_poses.png", "Key poses for the eight behaviors", [(c["name"], [(f"motion_{c['name']}_{i}", p["label"])
              for i, p in enumerate(c["preview"])]) for c in clips], 200, "Poses taken from motion_tables.v1.json. Playback in LSL is not tested here.")
    concept = Image.open(ART.parents[1] / "docs" / "spriglet" / "concept-sheet-v1.png").convert("RGB")
    crops = {"three_quarter": (40, 40, 510, 410), "front": (530, 100, 845, 395), "side": (845, 100, 1190, 395), "back": (1180, 100, 1490, 395)}
    im = Image.new("RGB", (4 * 430 + 20, 960), "#fbf1df")
    d = ImageDraw.Draw(im)
    d.text((18, 14), "Concept sheet (top) against the model (bottom)", "#4a2e20", font(28))
    for i, (v, box) in enumerate(crops.items()):
        c = concept.crop(box)
        if v == "side":
            c = c.transpose(Image.FLIP_LEFT_RIGHT)                   # the concept side view faces the other way
        c.thumbnail((420, 420))
        im.paste(c, (14 + i * 430, 60 + (420 - c.height)))
        im.paste(Image.open(FRAMES / f"turn_{v}.png").convert("RGB").resize((420, 420), Image.LANCZOS), (14 + i * 430, 500))
        d.text((20 + i * 430, 928), pretty.get(v, v), "#7a5a44", font(18))
    im.save(OUT / "10_concept_comparison.png", optimize=True)
    print("wrote 10_concept_comparison.png")


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
    except ImportError:
        compose()
    else:
        render(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
