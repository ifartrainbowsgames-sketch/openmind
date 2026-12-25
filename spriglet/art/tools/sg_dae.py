"""Minimal COLLADA 1.4.1 writer and reader for static, triangulated, multi-material meshes.

Blender 5.x removed its COLLADA exporter, and the production spec requires DAE.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

NS = "http://www.collada.org/2005/11/COLLADASchema"


def _num(a, digits=9):
    return " ".join(f"{x:.{digits}f}".rstrip("0").rstrip(".") or "0" for x in np.asarray(a, float).reshape(-1))


def _source(sid, rows, axes):
    rows = np.asarray(rows, float)
    params = "".join(f'<param name="{a}" type="float"/>' for a in axes)
    return (f'<source id="{sid}"><float_array id="{sid}-array" count="{rows.size}">{_num(rows)}</float_array>'
            f'<technique_common><accessor source="#{sid}-array" count="{len(rows)}" stride="{len(axes)}">{params}'
            f'</accessor></technique_common></source>')


def _skin(name, count, joint, height):
    """Bind every vertex 100% to one Second Life joint."""
    inverse = f"1 0 0 0 0 1 0 0 0 0 1 {-height:g} 0 0 0 1"
    return (f'<controller id="{name}-skin"><skin source="#{name}-mesh"><bind_shape_matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</bind_shape_matrix>'
            f'<source id="{name}-joints"><Name_array id="{name}-joints-array" count="1">{joint}</Name_array><technique_common>'
            f'<accessor source="#{name}-joints-array" count="1" stride="1"><param name="JOINT" type="name"/></accessor></technique_common></source>'
            f'<source id="{name}-binds"><float_array id="{name}-binds-array" count="16">{inverse}</float_array><technique_common>'
            f'<accessor source="#{name}-binds-array" count="1" stride="16"><param name="TRANSFORM" type="float4x4"/></accessor></technique_common></source>'
            f'<source id="{name}-weights"><float_array id="{name}-weights-array" count="1">1</float_array><technique_common>'
            f'<accessor source="#{name}-weights-array" count="1" stride="1"><param name="WEIGHT" type="float"/></accessor></technique_common></source>'
            f'<joints><input semantic="JOINT" source="#{name}-joints"/><input semantic="INV_BIND_MATRIX" source="#{name}-binds"/></joints>'
            f'<vertex_weights count="{count}"><input semantic="JOINT" source="#{name}-joints" offset="0"/>'
            f'<input semantic="WEIGHT" source="#{name}-weights" offset="1"/><vcount>{" ".join(["1"] * count)}</vcount>'
            f'<v>{" ".join(["0 0"] * count)}</v></vertex_weights></skin></controller>')


def write_dae(path, objects, joint=None):
    """objects: dicts with name, materials [(name, (r, g, b))], corners (T, 3, 8), slots (T,).

    joint: optional (joint name, rest height) that rigidly skins every object.
    """
    controllers = []
    mats = {}
    for o in objects:
        mats.update(dict(o["materials"]))
    out = ['<?xml version="1.0" encoding="utf-8"?>', f'<COLLADA xmlns="{NS}" version="1.4.1">',
           '<asset><contributor><authoring_tool>spriglet art pipeline</authoring_tool></contributor>'
           '<created>2026-12-24T00:00:00Z</created><modified>2026-12-24T00:00:00Z</modified>'
           '<unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>', "<library_effects>"]
    for m, rgb in mats.items():
        out.append(f'<effect id="{m}-effect"><profile_COMMON><technique sid="common"><lambert><diffuse><color>'
                   f'{_num(rgb, 4)} 1</color></diffuse></lambert></technique></profile_COMMON></effect>')
    out.append("</library_effects><library_materials>")
    out += [f'<material id="{m}" name="{m}"><instance_effect url="#{m}-effect"/></material>' for m in mats]
    out.append("</library_materials><library_geometries>")
    for o in objects:
        n, c = o["name"], np.round(o["corners"].reshape(-1, 8), 9)
        pos, ip = np.unique(c[:, :3], axis=0, return_inverse=True)
        nrm, inn = np.unique(c[:, 3:6], axis=0, return_inverse=True)
        uv, iu = np.unique(c[:, 6:], axis=0, return_inverse=True)
        idx = np.stack([ip.reshape(-1), inn.reshape(-1), iu.reshape(-1)], -1).reshape(-1, 9)
        out.append(f'<geometry id="{n}-mesh" name="{n}"><mesh>')
        out += [_source(f"{n}-positions", pos, "XYZ"), _source(f"{n}-normals", nrm, "XYZ"), _source(f"{n}-map-0", uv, "ST")]
        out.append(f'<vertices id="{n}-vertices"><input semantic="POSITION" source="#{n}-positions"/></vertices>')
        for slot, (m, _) in enumerate(o["materials"]):
            sel = idx[o["slots"] == slot]
            if len(sel):
                out.append(f'<triangles material="{m}" count="{len(sel)}"><input semantic="VERTEX" source="#{n}-vertices" offset="0"/>'
                           f'<input semantic="NORMAL" source="#{n}-normals" offset="1"/>'
                           f'<input semantic="TEXCOORD" source="#{n}-map-0" offset="2" set="0"/><p>'
                           + " ".join(map(str, sel.reshape(-1))) + "</p></triangles>")
        out.append("</mesh></geometry>")
        if joint:
            controllers.append(_skin(n, len(pos), *joint))
    out.append("</library_geometries>")
    if joint:
        out.append("<library_controllers>" + "\n".join(controllers) + "</library_controllers>")
    out.append('<library_visual_scenes><visual_scene id="Scene" name="Scene">')
    if joint:
        out.append(f'<node id="{joint[0]}" sid="{joint[0]}" name="{joint[0]}" type="JOINT"><matrix sid="transform">'
                   f'1 0 0 0 0 1 0 0 0 0 1 {joint[1]:g} 0 0 0 1</matrix></node>')
    for o in objects:
        n = o["name"]
        tag, target = ("instance_controller", "skin") if joint else ("instance_geometry", "mesh")
        skeleton = f"<skeleton>#{joint[0]}</skeleton>" if joint else ""
        bind = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m, _ in o["materials"])
        out.append(f'<node id="{n}" name="{n}" type="NODE"><matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
                   f'<{tag} url="#{n}-{target}" name="{n}">{skeleton}<bind_material><technique_common>{bind}'
                   f'</technique_common></bind_material></{tag}></node>')
    out.append('</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>')
    Path(path).write_text("\n".join(out) + "\n", "utf-8", newline="\n")


def read_dae(path):
    """Parse back what an uploader would see: {node: {materials, corners, slots}}."""
    q = {"c": NS}
    root = ET.parse(path).getroot()
    geo = {g.get("id"): g for g in root.iterfind(".//c:library_geometries/c:geometry", q)}
    skins = {c.get("id"): c for c in root.iterfind(".//c:library_controllers/c:controller", q)}
    out = {}
    for node in root.iterfind(".//c:visual_scene/c:node", q):
        joints = None
        inst = node.find("c:instance_geometry", q)
        if inst is None:
            inst = node.find("c:instance_controller", q)
            if inst is None:
                continue  # a joint
            skin = skins[inst.get("url")[1:]].find("c:skin", q)
            joints = skin.find(".//c:Name_array", q).text.split()
            g = geo[skin.get("source")[1:]]
        else:
            g = geo[inst.get("url")[1:]]
        data = {}
        for s in g.iterfind("c:mesh/c:source", q):
            stride = int(s.find(".//c:accessor", q).get("stride"))
            data[s.get("id")] = np.array(s.find("c:float_array", q).text.split(), float).reshape(-1, stride)
        verts = {v.get("id"): v.find("c:input", q).get("source")[1:] for v in g.iterfind("c:mesh/c:vertices", q)}
        names, corners, slots = [], [], []
        for t in g.iterfind("c:mesh/c:triangles", q):
            idx = np.array(t.find("c:p", q).text.split(), int).reshape(-1, 3)
            cols = []
            for inp in sorted(t.iterfind("c:input", q), key=lambda i: int(i.get("offset"))):
                src = inp.get("source")[1:]
                cols.append(data[verts.get(src, src)][idx[:, int(inp.get("offset"))]])
            block = np.concatenate(cols, -1).reshape(-1, 3, 8)
            if len(block) != int(t.get("count")):
                raise ValueError(f"{path}: triangle count mismatch in {node.get('name')}")
            corners.append(block)
            slots.append(np.full(len(block), len(names)))
            names.append(t.get("material"))
        out[node.get("name")] = {"materials": names, "corners": np.concatenate(corners), "slots": np.concatenate(slots),
                                 "joints": joints}
    return out
