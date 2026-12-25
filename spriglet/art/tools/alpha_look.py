"""Write alpha/look_table.json: allele ID -> texture, repeats, offset and tint, for the script authors."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from alpha_wear import CODES  # noqa: E402

ART = Path(__file__).resolve().parents[1]
A = ART / "alpha"
T = json.loads((A / "work" / "tints.json").read_text("utf-8"))
REG = json.loads((ART.parent / "contracts" / "genetics" / "alleles.v2-alpha.json").read_text("utf-8"))
NAMES = {g["id"]: {a["id"]: a["displayName"] for a in g["alleles"]} for g in REG["loci"]}
WHITE = [1.0, 1.0, 1.0]


def cell(col, row, cols, rows):
    """PRIM_TEXTURE offset of a cell counted from the top left."""
    return [round((col + .5) / cols - .5, 5), round(.5 - (row + .5) / rows, 5)]


out = {
    "note": "Tints are LSL colors (0 to 1). Second Life multiplies them with the texture. Upload each texture once.",
    "BC": {i: {"name": n, "skin_tint": T["body"][n], "outline_tint": T["outline"][n], "pattern_tint": T["pattern"][n]} for i, n in NAMES["BC"].items()},
    "BL": {i: {"name": n, "tint": T["belly"][n]} for i, n in NAMES["BL"].items()},
    "PT": {i: {"name": n, "texture": f"pattern_{n}"} for i, n in NAMES["PT"].items()},
    "ES": {i: {"name": n, "eye_face": k, "lid_face": k + 3} for k, (i, n) in enumerate(NAMES["ES"].items())},
    "EC": {i: {"name": n, "texture": "eyes_a" if k < 4 else "eyes_b", "column": k % 4} for k, (i, n) in enumerate(NAMES["EC"].items())},
    "PU": {i: {"name": n, "row": k} for k, (i, n) in enumerate(NAMES["PU"].items())},
    "FT": {i: {"name": n, "face": k + 5} for k, (i, n) in enumerate(NAMES["FT"].items())},
    "TL": {i: {"name": n, "face": k} for k, (i, n) in enumerate(NAMES["TL"].items())},
    "GL": {i: {"name": n, "body_glitter": None if n == "none" else ("glitter_rainbow" if n == "rainbow" else "glitter"),
               "tail_sparkle": "young_sparkle_rainbow" if n == "rainbow" else "young_sparkle", "tint": T["glitter"][n]} for i, n in NAMES["GL"].items()},
    "WEAR": {code: {"name": n, "face": k} for k, (n, code) in enumerate(CODES.items())},
    "eye_cells": {"repeats": [.25, .25], "offset_by_EC_PU": {f"{e}_{p}": cell(i % 4, j, 4, 4) for i, e in enumerate(NAMES["EC"]) for j, p in enumerate(NAMES["PU"])}},
    "eyelids": {"texture": "eyelids", "tint": "BC skin_tint", "columns": 8, "rows": 4, "blink_loop": {"start": 0, "length": 24, "fps": 8},
                "still_frames": {k: 24 + i for i, k in enumerate(("sleeping", "happy", "sleepy", "shy", "grumpy", "sad", "squint", "peek"))}},
    "tail_sparkle_anim": {"columns": 2, "rows": 2, "fps": 5},
    "faces": {
        "sg_body": [{"texture": "skin", "tint": "BC skin_tint", "alpha_mode": "none"}, {"texture": "belly", "tint": "BL tint", "alpha_mode": "blend"},
                    {"texture": "PT texture", "tint": "BC pattern_tint", "alpha_mode": "blend"}, {"texture": "blank", "tint": "BC outline_tint", "alpha_mode": "none", "fullbright": False},
                    {"texture": "GL body_glitter", "tint": "GL tint", "alpha_mode": "blend", "fullbright": True, "hidden_when": "GL01"}]
                   + [{"texture": "feet", "tint": WHITE, "alpha_mode": "none", "shown_when": "FT"}] * 3,
        "sg_eyes": [{"texture": "EC texture", "tint": WHITE, "cell": "eye_cells", "alpha_mode": "none", "shown_when": "ES"}] * 3
                   + [{"texture": "eyelids", "tint": "BC skin_tint", "alpha_mode": "mask 128", "shown_when": "ES"}] * 3,
        "sg_arm_l": [{"texture": "skin", "tint": "BC skin_tint", "alpha_mode": "none"}, {"texture": "blank", "tint": "BC outline_tint", "alpha_mode": "none"}],
        "sg_arm_r": [{"texture": "skin", "tint": "BC skin_tint", "alpha_mode": "none"}, {"texture": "blank", "tint": "BC outline_tint", "alpha_mode": "none"}],
        "sg_tail": [{"texture": "tails", "tint": WHITE, "alpha_mode": "none", "shown_when": "TL"}] * 6,
        "sg_young": [{"texture": "young_tail", "tint": "BC skin_tint", "alpha_mode": "none"}, {"texture": "blank", "tint": "BC outline_tint", "alpha_mode": "none"},
                     {"texture": "jelly", "tint": WHITE, "alpha_mode": "blend", "shown_when": "jelly"},
                     {"texture": "GL tail_sparkle", "tint": "GL tint", "alpha_mode": "blend", "fullbright": True},
                     {"texture": "young_tail", "tint": "BC skin_tint", "alpha_mode": "blend"}],
        "sg_leaf": [{"texture": "tails", "tint": WHITE, "alpha_mode": "none", "shown_when": "jelly, baby"},
                    {"texture": "speech", "tint": WHITE, "alpha_mode": "none", "fullbright": True, "shown_when": "talking"}],
        "sg_wear": [{"texture": "wear", "tint": WHITE, "alpha_mode": "none", "shown_when": "WEAR"}] * 6,
    },
}
(A / "look_table.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8")
print("look table written")
