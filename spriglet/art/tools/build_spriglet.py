"""Build source/spriglet_master.blend from the shape definitions.

    blender --background --factory-startup --python tools/build_spriglet.py

The master holds one quad-based object per component per LOD. Links are assembled only at
export (export_from_blend.py), so an artist can edit any component and simply re-export.
WARNING: running this again replaces the master, including hand edits.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE
sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402

SOURCE = P.ART / "source" / "spriglet_master.blend"


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def material(name, texture, sheet=None):
    """Matte diffuse preview material. sheet = (columns, rows) shows frame 0 only, as in-world."""
    m = bpy.data.materials.new(name)
    m.use_backface_culling = m.use_backface_culling_shadow = True      # as in Second Life; the contour shells rely on it
    if not m.node_tree:
        m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.45 if sheet else 0.9
    bsdf.inputs["Specular IOR Level"].default_value = 0.05 if sheet else 0.05
    if texture is None:
        bsdf.inputs["Alpha"].default_value = 0.0
        m.diffuse_color = (1, 1, 1, 0)
        return m
    tex = nodes.new("ShaderNodeTexImage")
    tex.name = "spriglet_texture"
    tex.image = bpy.data.images.load(str(P.ART / "textures" / f"{texture}.png"), check_existing=True)
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if sheet:
        mapping, coord = nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexCoord")
        mapping.name = "spriglet_frame"
        mapping.inputs["Scale"].default_value = (1 / sheet[0], 1 / sheet[1], 1)
        mapping.inputs["Location"].default_value = (0, 1 - 1 / sheet[1], 0)
        links.new(coord.outputs["UV"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    return m


def mesh_object(name, m, mats, target, normals=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(m.v.tolist(), [], [tuple(int(i) for i in f) for f in m.f])
    uv = data.uv_layers.new(name="UVMap")
    uv.uv.foreach_set("vector", np.array([c for face in m.uv for c in face], np.float32).reshape(-1))
    used = sorted(set(m.m))
    for slot in used:
        data.materials.append(mats[slot])
    data.polygons.foreach_set("material_index", [used.index(s) for s in m.m])
    data.polygons.foreach_set("use_smooth", [True] * len(m.f))
    if data.validate():
        raise RuntimeError(f"{name}: Blender had to repair the mesh")
    # seams where the UV islands split, so the layout can be edited by hand
    corner = {}
    for poly in data.polygons:
        for li in poly.loop_indices:
            corner[poly.index, data.loops[li].vertex_index] = tuple(round(x, 5) for x in uv.uv[li].vector)
    faces = {}
    for poly in data.polygons:
        for key in poly.edge_keys:
            faces.setdefault(key, []).append(poly.index)
    for e in data.edges:
        f = faces.get(tuple(sorted(e.vertices)), [])
        e.use_seam = len(f) == 2 and any(corner[f[0], v] != corner[f[1], v] for v in e.vertices)
    data.update()
    if normals is not None:
        data.normals_split_custom_set_from_vertices(normals.tolist())
    ob = bpy.data.objects.new(name, data)
    target.objects.link(ob)
    return ob


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Spriglet"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    first = {g: next(iter(a)) for g, a in P.ALLELES.items()}
    first["PT"] = next(k for k, v in P.ALLELES["PT"].items() if v == "spots")  # canonical first pattern
    sheet = (P.CFG["blink_sheet"]["columns"], P.CFG["blink_sheet"]["rows"])
    mats = {}
    for link, faces in P.FACES.items():
        texture = P.MANIFEST["textures"][link]
        for g, a in first.items():
            texture = texture.replace("{" + g + "}", a)
        for i, face in enumerate(faces):
            hidden = i == P.BOUNDS_SLOT[link]
            if face not in bpy.data.materials:
                material(face, None if hidden else texture, sheet if link == "spriglet_eyes" and not hidden else None)
            mats[link, i] = bpy.data.materials[face]

    root = collection("SPRIGLET")
    for lod in P.LODS:
        group = collection(f"LOD_{lod.upper()}", root)
        for name, (link, slot, mesh) in P.components(lod).items():
            ob = mesh_object(f"{name}_{lod}", mesh, {i: mats[link, i] for i in range(len(P.FACES[link]))}, group,
                             P.soft_normals(mesh) if name == P.ROOT and lod != "lowest" else None)
            ob["spriglet_link"], ob["spriglet_face"], ob["spriglet_lod"] = link, slot, lod
            shown = lod == "high" and slot == 0
            ob.hide_render = ob.hide_viewport = not shown

    phys = collection("PHYSICS", root)
    box = mesh_object("spriglet_body_physics", P.physics_box(), {0: mats[P.ROOT, 0]}, phys)
    box["spriglet_link"], box["spriglet_lod"] = P.ROOT, "physics"
    box.display_type = "WIRE"
    box.hide_render = box.hide_viewport = True

    anchors = collection("ANCHORS", root)
    for name, (position, normal) in P.anchors().items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_type, e.empty_display_size = "SINGLE_ARROW", 0.04
        e.location = Vector(position)
        e.rotation_mode = "QUATERNION"
        e.rotation_quaternion = Vector(normal).to_track_quat("Z", "Y")
        anchors.objects.link(e)

    SOURCE.parent.mkdir(exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE), relative_remap=False)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print(f"saved {SOURCE} with {len(bpy.data.objects)} objects")


main()
