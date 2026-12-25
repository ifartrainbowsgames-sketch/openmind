"""Offline ESTIMATE of Second Life land impact. Not a substitute for the uploader or an in-world reading.

Download weight follows https://wiki.secondlife.com/wiki/Mesh/Download_Weight. The four
constants were read from the installed Firestorm 7.2.5 app_settings/settings.xml. LOD byte
sizes come from serialising each LOD the way the viewer does (quantised U16 attributes in
binary LLSD, then zlib), so they are close to, but not identical to, real asset sizes.
Server weight follows https://wiki.secondlife.com/wiki/Mesh/Mesh_Server_Weight.
Physics weight is NOT modelled here.
"""
from __future__ import annotations

import math
import struct
import zlib

import numpy as np

TRIANGLE_BUDGET = 250000
BYTES_PER_TRIANGLE = 16
METADATA_DISCOUNT = 384
MINIMUM_BYTES = 16
REGION_AREA = 102932.0
MAX_DISTANCE = 512.0
LODS = ("high", "medium", "low", "lowest")


def _llsd(x):
    if isinstance(x, dict):
        return b"{" + struct.pack(">I", len(x)) + b"".join(
            b"k" + struct.pack(">I", len(k)) + k.encode() + _llsd(v) for k, v in x.items()) + b"}"
    if isinstance(x, list):
        return b"[" + struct.pack(">I", len(x)) + b"".join(map(_llsd, x)) + b"]"
    if isinstance(x, bytes):
        return b"b" + struct.pack(">I", len(x)) + x
    return b"r" + struct.pack(">d", float(np.float32(x)))   # domains are F32 widened to F64


def _quantise(a, lo, hi):
    a, lo, hi = (np.asarray(x, np.float32) for x in (a, lo, hi))   # the viewer works in F32 and truncates
    span = np.maximum(hi - lo, np.float32(1e-9))
    return np.clip((a - lo) / span * np.float32(65535), 0, 65535).astype("<u2")


def compact(corners, materials, keep=(), position_steps=51, uv_steps=255, normal_steps=6):
    """Snap a lowest LOD so its quantised bytes repeat and compress.

    65535 is divisible by 51 and 255, so a coordinate at k/51 or k/255 of its face's range is
    stored as two equal bytes. Largest position error is 1% of the face's extent. Slots in keep are
    left alone: the 1 mm bounds triangles would collapse to nothing, and the face would vanish.
    """
    out = corners.copy()
    for mat in sorted(set(materials.tolist()) - set(keep)):
        sel = materials == mat
        c = out[sel].reshape(-1, 8)
        for cols, steps in ((slice(0, 3), position_steps), (slice(6, 8), uv_steps)):
            lo, hi = c[:, cols].min(0), c[:, cols].max(0)
            span = np.maximum(hi - lo, 1e-12)
            c[:, cols] = lo + np.round((c[:, cols] - lo) / span * steps) / steps * span
        n = np.round(c[:, 3:6] * normal_steps) / normal_steps
        c[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        out[sel] = c.reshape(-1, 3, 8)
    return out


def lod_bytes(corners, materials, lo, hi):
    """Compressed size of one LOD block and its GPU vertex count.

    corners: (T, 3, 8) position, normal, uv per triangle corner. materials: (T,) face slot.
    """
    centre, size = (lo + hi) / 2, np.maximum(hi - lo, 1e-9)
    faces, vertices = [], 0
    for mat in sorted(set(materials.tolist())):
        c = corners[materials == mat].reshape(-1, 8).copy()
        c[:, :3] = (c[:, :3] - centre) / size
        uniq, index = np.unique(np.round(c, 7), axis=0, return_inverse=True)
        vertices += len(uniq)
        p, n, t = uniq[:, :3], uniq[:, 3:6], uniq[:, 6:]
        faces.append({
            "Normal": _quantise(n, -np.ones(3), np.ones(3)).tobytes(),
            "Position": _quantise(p, p.min(0), p.max(0)).tobytes(),
            "PositionDomain": {"Max": p.max(0).tolist(), "Min": p.min(0).tolist()},
            "TexCoord0": _quantise(t, t.min(0), t.max(0)).tobytes(),
            "TexCoord0Domain": {"Max": t.max(0).tolist(), "Min": t.min(0).tolist()},
            "TriangleList": index.reshape(-1).astype("<u2").tobytes(),
        })
    return len(zlib.compress(_llsd(faces))), vertices


def download_weight(bytes_by_lod, radius):
    d_mid = min(radius / 0.24, MAX_DISTANCE)
    d_low = min(radius / 0.06, MAX_DISTANCE)
    d_lowest = min(radius / 0.03, MAX_DISTANCE)
    ring = [min(math.pi * d * d, REGION_AREA) for d in (d_mid, d_low, d_lowest)]
    area = [ring[0], ring[1] - ring[0], ring[2] - ring[1], REGION_AREA - ring[2]]
    charged = [max(bytes_by_lod[k] - METADATA_DISCOUNT, MINIMUM_BYTES) / BYTES_PER_TRIANGLE for k in LODS]
    share = [a * c / REGION_AREA / TRIANGLE_BUDGET * 15000.0 for a, c in zip(area, charged)]
    return {
        "weight": sum(share),
        "weight_by_lod": dict(zip(LODS, share)),
        "charged_triangles": dict(zip(LODS, charged)),
        "switch_distance_m": {"medium": d_mid, "low": d_low, "lowest": d_lowest},
    }


def server_weight(prims, scripts):
    return min(0.5 * prims + 0.25 * scripts, float(prims))


def land_impact(download, server, physics=0.0):
    return max(1, int(math.floor(max(download, server, physics) + 0.5)))


def animesh_land_impact(charged_high_triangles):
    """https://wiki.secondlife.com/wiki/Animesh_User_Guide: +15 base, 1.5 per 1,000 charged triangles."""
    return 15.0 + 1.5 * charged_high_triangles / 1000.0
