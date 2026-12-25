"""Pose and timing tables for the eight MVP behaviors: motion/motion_tables.v1.json and .md.

Design data for the systems lead, not a script. Gate 0 values (idle, blink, hop) are copied from
docs/spriglet/gate-0-spike.md section 3.6. The other five are proposals. Nothing here has been
played back in Second Life.

Every value is a TOTAL measured from the rest pose, never a step. Offsets are meters in the
creature's rest frame (forward, left, up). Pitch is positive nose up, yaw positive to its left,
roll positive onto its right side. `rotation` is the same pose as an LSL quaternion (x, y, z, s).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import sg_parts as P  # noqa: E402

FRAME = 1 / 45            # keyframed motion advances in 1/45 s steps
MIN_KEY = 6               # shorter keyframes are unreliable (llSetKeyframedMotion caveats)
PIVOT = (P.BOX_LO + P.BOX_HI) / 2
REST_SIZE = P.BOX_HI - P.BOX_LO


def quaternion(pitch, yaw, roll):
    """Yaw about up, then nose-up pitch, then roll about forward, as (x, y, z, s)."""
    def q(axis, deg):
        a = np.radians(deg) / 2
        return np.array([*(np.array(axis, float) * np.sin(a)), np.cos(a)])

    def mul(a, b):
        ax, ay, az, aw = a
        bx, by, bz, bw = b
        return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                         aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])
    return mul(mul(q((0, 0, 1), yaw), q((0, -1, 0), pitch)), q((1, 0, 0), roll))


def rotate(q, v):
    u, s = q[:3], q[3]
    t = 2 * np.cross(u, v)
    return v + s * t + np.cross(u, t)


def lowest_point(pose):
    """Height of the lowest body vertex above the floor in this pose."""
    v = (P.component(P.ROOT, "high").v - PIVOT) * pose["size"]
    return float((rotate(np.array(pose["rotation"]), v) + PIVOT)[:, 2].min() + pose["offset"][2])


def pose(size=(1, 1, 1), forward=0.0, left=0.0, up=0.0, pitch=0.0, yaw=0.0, roll=0.0, grounded=False):
    """grounded=True adds whatever lift keeps the lowest point of the body exactly on the floor."""
    p = {"size": [float(x) for x in size], "offset": [forward, left, up], "pitch": pitch, "yaw": yaw, "roll": roll,
         "rotation": [round(float(x), 6) for x in quaternion(pitch, yaw, roll)]}
    if grounded:
        p["offset"][2] = up - lowest_point({**p, "offset": [0, 0, 0]})
    p["offset"] = [round(float(x), 5) for x in p["offset"]]
    return p


def squash(z, xy=None, **kw):
    """Scale about the box centre. The root shift, half the box height times (z - 1), keeps the box on the floor."""
    xy = 1 - (z - 1) * 0.6 if xy is None else xy
    return pose((xy, xy, z), up=kw.pop("up", 0) + 0.5 * REST_SIZE[2] * (z - 1), **kw)


def poses(*rows):
    """Scripted size changes: [(seconds to hold, pose)]. One batched call each, all four links."""
    return {"type": "poses", "steps": [{"hold": h, **p} for h, p in rows]}


def keys(*rows):
    """Keyframed motion on the root: [(frames, pose)]. No size changes and no script-moved links."""
    return {"type": "keyframed", "keys": [{"frames": f, "seconds": round(f * FRAME, 5), **p} for f, p in rows]}


REST = pose()


def clips():
    lift = [0.44, 1.50, 2.56, 3.00, 2.56, 1.50, 0.44, 0.0]
    rock = [0.71, 1.00, 0.71, 0.0, -0.71, -1.00, -0.71, 0.0]
    out = []

    def add(name, loop, source, eyes, segments, note, show):
        out.append({"name": name, "loop": loop, "source": source, "eyes": eyes, "segments": segments, "note": note, "show": show})

    add("idle_breathe", True, "gate-0-spike.md, idle A", "blink",
        [keys(*[(28, pose(up=h / 1000, pitch=a)) for h, a in zip(lift, rock)])],
        "Gate 0 chooses between this and idle_breathe_b.", (0, 2, 4, 6))
    add("idle_breathe_b", True, "gate-0-spike.md, idle B", "blink",
        [poses(*[(h, squash(z, 1 + (z - 1) / 2)) for h, z in ((0.2, 1.010), (0.2, 1.020), (0.2, 1.025), (0.2, 1.012), (5.2, 1.0))])],
        "Alternative to idle_breathe, not a ninth behavior.", (0, 2, 4))
    add("idle_blink", True, "gate-0-spike.md, blink", "blink", [],
        "Texture animation only: 8 x 4 frames at 4 fps on the visible eye face. Frames 12 and 31 are closed.", ())
    add("idle_look", True, "proposal", "blink",
        [keys((30, pose(yaw=16, roll=1.5, grounded=True)), (62, pose(yaw=16, roll=1.5, grounded=True)),
              (44, pose(yaw=-13, roll=-1.5, grounded=True)), (62, pose(yaw=-13, roll=-1.5, grounded=True)),
              (30, REST), (45, REST))],
        "Turns the whole body. Pauses carry the curiosity; keep them.", (0, 2, 4))
    add("hop_forward", False, "gate-0-spike.md, hop", "blink",
        [poses((0.15, squash(0.90, 1.06)), (0.0, REST)),
         keys((7, pose(forward=0.0625, up=0.075, pitch=8)), (7, pose(forward=0.125, up=0.100)),
              (7, pose(forward=0.1875, up=0.075, pitch=-8)), (7, pose(forward=0.25))),
         poses((0.10, squash(0.86, 1.08, forward=0.25)), (0.10, squash(1.04, 0.98, forward=0.25)), (0.0, pose(forward=0.25)))],
        "The only behavior that travels. Its end position becomes the new rest position.", (0, 2, 3, 4, 6))
    nod, half = pose(forward=0.012, pitch=-11, grounded=True), pose(forward=0.008, pitch=-5, grounded=True)
    add("eat", False, "proposal", "blink",
        [poses((0.14, squash(0.96)), (0.0, REST)), keys((20, nod), (11, half), (11, nod), (11, half), (11, nod), (22, REST)),
         poses((0.14, squash(0.97)), (0.12, squash(1.015)), (0.0, REST))],
        "Three nibbles and a satisfied settle.", (0, 2, 3, 8))
    low = 0.93
    add("sleep", True, "proposal", "closed",
        [keys(*[(35, squash(low, up=h / 1000, pitch=a * 0.8)) for h, a in zip(lift, rock)])],
        "Enter with sizes 0.98, 0.955, 0.93 held 0.25 s each, set the eye texture to frame 12, then start the loop. "
        "Size stays constant while the loop runs. Leave with 0.955, 0.98, 1.0 and restart the blink.", (0, 3, 5))
    up1, up2 = pose(up=0.034, roll=7), pose(up=0.034, roll=-7)
    add("happy", False, "proposal", "blink",
        [poses((0.12, squash(0.93)), (0.0, REST)), keys((9, up1), (9, REST), (9, up2), (9, REST), (9, up1), (9, REST)),
         poses((0.12, squash(0.92)), (0.12, squash(1.03)), (0.0, REST))],
        "Three small bounces that tip side to side.", (0, 2, 4, 8))
    add("breed_nuzzle", False, "proposal", "blink",
        [keys((24, pose(forward=0.020, pitch=-6, grounded=True)), (24, pose(forward=0.022, pitch=-6, roll=5, yaw=4, grounded=True)),
              (32, pose(forward=0.022, pitch=-6, roll=-5, yaw=-4, grounded=True)),
              (32, pose(forward=0.022, pitch=-6, roll=5, yaw=4, grounded=True)), (18, pose(forward=0.020, pitch=-6, grounded=True)),
              (26, REST))],
        "Both partners face each other and start together, about 0.34 m apart centre to centre. Gentle lean and sway only.", (0, 1, 2, 5))
    for c in out:
        flat = [(s["type"], st) for s in c["segments"] for st in s.get("steps", s.get("keys", []))]
        c["duration_s"] = round(sum(st.get("hold", st.get("seconds", 0)) for _, st in flat), 3) if flat else 8.0
        c["scripted_pose_batches"] = sum(t == "poses" for t, _ in flat)
        shown = c.pop("show")
        c["preview"] = [{"label": f"{t[:-1] if t == 'poses' else 'key'} {i + 1}", "size": flat[i][1]["size"], "offset": flat[i][1]["offset"],
                         "rotation": flat[i][1]["rotation"], "eyes": c["eyes"]} for i in shown for t in [flat[i][0]]]
        if not flat:
            c["preview"] = [{"label": label, "size": REST["size"], "offset": REST["offset"], "rotation": REST["rotation"], "eyes": eyes}
                            for label, eyes in (("frame 0", "blink"), ("frame 12", "closed"))]
    return out


def markdown(doc):
    lines = ["# Spriglet motion tables", "", "Generated by `tools/build_motion.py`. Do not edit by hand.", "",
             "Design data for the systems lead. Idle, blink, and hop copy the Gate 0 values; the rest are proposals. "
             "None of it has been played back in Second Life.", "", "All values are totals from the rest pose, not steps. "
             f"The pivot is the shared box centre ({PIVOT[0]:g}, {PIVOT[1]:g}, {PIVOT[2]:g}) m.", ""]
    for c in doc["clips"]:
        lines += [f"## {c['name']}", "", f"{'Loop' if c['loop'] else 'Once'}, {c['duration_s']:g} s. Eyes: {c['eyes']}. Source: {c['source']}.",
                  "", c["note"], ""]
        for s in c["segments"]:
            timing = "Hold (s)" if s["type"] == "poses" else "Time (s)"
            lines += [f"**{'Scripted poses' if s['type'] == 'poses' else 'Keyframed motion'}**", "",
                      f"| # | {timing} | Size X, Y, Z | Forward, left, up (mm) | Pitch | Yaw | Roll |", "| ---: | ---: | --- | --- | ---: | ---: | ---: |"]
            for i, p in enumerate(s.get("steps", s.get("keys"))):
                t = p.get("hold", p.get("seconds"))
                lines.append(f"| {i + 1} | {t:.3f} | {', '.join(f'{x:.3f}' for x in p['size'])} | "
                             f"{', '.join(f'{x * 1000:.1f}' for x in p['offset'])} | {p['pitch']:g} | {p['yaw']:g} | {p['roll']:g} |")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main():
    doc = {"schema": "spriglet.motion/1", "status": "Design proposal. Not played back in Second Life.",
           "rest_size_m": REST_SIZE.round(4).tolist(), "pivot_m": PIVOT.round(4).tolist(), "frame_s": round(FRAME, 6), "clips": clips()}
    out = P.ART / "motion"
    out.mkdir(exist_ok=True)
    (out / "motion_tables.v1.json").write_text(json.dumps(doc, indent=1) + "\n", "utf-8", newline="\n")
    (out / "motion_tables.v1.md").write_text(markdown(doc), "utf-8", newline="\n")
    print("wrote", len(doc["clips"]), "clips")


if __name__ == "__main__":
    main()
