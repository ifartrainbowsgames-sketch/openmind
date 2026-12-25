"""Rebuild, render, validate and test the whole package.

    python tools/run_all.py                 # everything, about three minutes
    python tools/run_all.py --no-render     # skip the validation sheets

Set BLENDER to the executable if it is not on PATH or in the default Windows folder.
Blender runs with --factory-startup and its own throwaway user folder. The folder matters: with
--factory-startup alone, Blender deletes the Python packages of the user's installed add-ons.
Close the master .blend first, because this replaces it. Nothing is uploaded or committed.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ART = Path(__file__).resolve().parents[1]
MASTER = ART / "source" / "spriglet_master.blend"
PROFILE = Path(tempfile.gettempdir()) / "spriglet_blender_profile"
ISOLATED = {"BLENDER_USER_RESOURCES": str(PROFILE), "BLENDER_USER_EXTENSIONS": str(PROFILE / "extensions")}
RENDER_GROUPS = (("turn", "wire", "far", "acc"), ("lod", "crest", "tail"), ("body", "bodyfront", "eye"), ("combo", "motion"))


def blender():
    found = os.environ.get("BLENDER") or shutil.which("blender")
    if not found:
        installs = sorted(Path("C:/Program Files/Blender Foundation").glob("Blender */blender.exe"))
        found = str(installs[-1]) if installs else None
    if not found:
        sys.exit("Blender was not found. Install 5.x or set BLENDER to its path.")
    return found


def run(label, *command):
    start = time.time()
    p = subprocess.run([str(c) for c in command], cwd=ART, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **ISOLATED})
    print(f"{'ok  ' if p.returncode == 0 else 'FAIL'} {label} ({time.time() - start:.0f} s)", flush=True)
    if p.returncode:
        raise SystemExit((p.stdout + p.stderr)[-4000:])


def together(*jobs):
    with ThreadPoolExecutor(len(jobs)) as pool:
        for f in [pool.submit(j) for j in jobs]:
            f.result()


def main():
    app = blender()
    PROFILE.mkdir(exist_ok=True)

    def python(script, *args):
        run(script, sys.executable, *args, f"tools/{script}")

    def in_blender(script, *scene, args=()):
        run(" ".join([script, *args]), app, "--background", "--factory-startup", *scene, "--python-exit-code", "1", "--python", f"tools/{script}", "--", *args)

    together(lambda: python("build_textures.py"), lambda: python("build_motion.py"))
    in_blender("build_spriglet.py")
    in_blender("export_from_blend.py", MASTER)
    if "--no-render" not in sys.argv:
        together(*[lambda g=g: in_blender("render_validation.py", MASTER, args=g) for g in RENDER_GROUPS])
        python("render_validation.py")
        shutil.rmtree(ART / "renders" / "_frames")          # this script's own intermediate frames
    python("validate_package.py")
    together(*[lambda g=g: run(f"tests: {', '.join(g)}", sys.executable, "tests/test_spriglet_art.py", *g)
               for g in (("Package",), ("Faults",), ("Contract", "Cost", "Collada"))])


if __name__ == "__main__":
    main()
