"""Tests for the art package. Run from spriglet/art: python -m unittest discover -s tests

Half of these break the package on purpose and require the validator to notice.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ART = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ART / "tools"))
import sg_parts as P  # noqa: E402
import sg_slcost as C  # noqa: E402
import validate_package as V  # noqa: E402
from sg_dae import read_dae, write_dae  # noqa: E402
from sg_geometry import Mesh  # noqa: E402


def failures(check, *args):
    r = V.Report()
    check(r, *args)
    return [f"{x['area']}: {x['check']}" for x in r.failures]


class Package(unittest.TestCase):
    """The files on disk are current and pass every check."""

    @classmethod
    def setUpClass(cls):
        cls.report, cls.doc = V.validate()

    def test_every_check_passes(self):
        self.assertEqual([], [f"{x['check']}: {x['measured']}" for x in self.report.failures])

    def test_land_impact_is_never_claimed_as_measured(self):
        rows = [x for x in self.report.rows if x["area"] == "cost"]
        self.assertTrue(any(x["status"] == "not measured" for x in rows))
        self.assertTrue(all("ESTIMATED" in x["check"] or x["status"] == "not measured" for x in rows))

    def test_exports_match_the_generator(self):
        for link in P.LINKS:
            for lod in ("high", "medium", "low"):            # Lowest is snapped on export
                m = read_dae(V.PROD / f"{link}_{lod}.dae")[link + V.SUFFIX[lod]]
                want = P.link_mesh(link, P.components(lod))
                points = lambda a: np.unique(np.round(a.reshape(-1, 3), 5), axis=0)  # noqa: E731
                got, expect = points(m["corners"][..., :3]), points(want.v[want.triangles()[0]])
                self.assertEqual(got.shape, expect.shape, f"{link} {lod}")
                self.assertLess(np.abs(got - expect).max(), 2.1e-5, f"{link} {lod}")

    def test_manifest_hashes_match(self):
        listed = json.loads((V.REPORTS / "package_manifest.json").read_text("utf-8"))["files"]
        stale = [n for n, x in listed.items() if n.split("/")[0] in ("export", "textures", "motion") and V.digest(ART / n) != x["sha256"]]
        self.assertEqual([], stale)


class Contract(unittest.TestCase):
    def test_face_order_follows_the_allele_registry(self):
        for gene, link in (("ES", "spriglet_eyes"), ("CR", "spriglet_crest"), ("TL", "spriglet_tail")):
            slots = P.MANIFEST["faceVariants"][gene]["faces"]
            for allele, slot in slots.items():
                material = P.FACES[link][slot].split("_", 1)[1]
                self.assertEqual(P.ALLELES[gene][allele].replace("-", ""), material)

    def test_one_tail_and_one_crest_per_creature(self):
        """The trait matrix image shows two tails at once. Each variant must be its own face."""
        for link in ("spriglet_crest", "spriglet_tail"):
            slots = [s for l, s, a in P.component_index().values() if l == link and a]
            self.assertEqual([0, 1, 2], slots)

    def test_twin_leaf_uses_only_its_own_green_cell(self):
        m = P.component("spriglet_crest_twin_leaf", "high")
        u0, _, du, _ = P.accent_cell("spriglet_crest", P.VARIANTS["spriglet_crest"].index("twin-leaf"))
        u = np.concatenate([np.array(q)[:, 0] for q in m.uv])
        self.assertTrue((u >= u0).all() and (u <= u0 + du).all())


class Faults(unittest.TestCase):
    """Each test plants one defect that would break the upload or the look."""

    @classmethod
    def setUpClass(cls):
        cls.prod = V.load(V.PROD, "{link}")
        cls.motion = json.loads((ART / "motion" / "motion_tables.v1.json").read_text("utf-8"))

    def broken(self, link, lod, change):
        nodes = copy.deepcopy(self.prod[link, lod])
        name = link + V.SUFFIX[lod]
        change(nodes[name])
        return failures(V.check_mesh_file, "x", nodes, name, P.FACES[link], P.BOUNDS_SLOT[link])

    def test_clean_file_has_no_failures(self):
        self.assertEqual([], self.broken("spriglet_crest", "lowest", lambda m: None))

    def test_missing_material(self):
        self.assertIn("faces: x: every material, in face order", self.broken("spriglet_crest", "lowest", lambda m: m["materials"].pop(1)))

    def test_swapped_faces(self):
        self.assertIn("faces: x: names sort into face order", self.broken("spriglet_eyes", "low", lambda m: m["materials"].reverse()))

    def test_bounds_off_by_a_tenth_of_a_millimeter(self):
        def shrink(m):
            m["corners"][..., 0] *= 0.99975
        self.assertIn("bounds: x: shared box", self.broken("spriglet_tail", "medium", shrink))

    def test_collapsed_bounds_triangle(self):
        """Regression: snapping the Lowest LOD once flattened these to zero area."""
        def flatten(m):
            m["corners"][m["slots"] == P.BOUNDS_SLOT["spriglet_tail"]] = m["corners"][-1, 0]
        self.assertIn("geometry: x: finite, unit normals, no zero-area triangles", self.broken("spriglet_tail", "lowest", flatten))

    def test_over_budget(self):
        prod = copy.deepcopy(self.prod)
        m = prod["spriglet_body", "lowest"]["spriglet_body_LOD0"]
        m["slots"] = np.concatenate([m["slots"], np.zeros(20, int)])
        found = failures(V.check_budgets, prod)
        self.assertIn("budget: spriglet_body lowest", found)
        self.assertIn("budget: all links lowest", found)

    def test_floating_trait(self):
        real = P.component

        def lifted(name, lod):
            m = real(name, lod)
            return Mesh(m.v + [0, 0, 0.030], m.f, m.uv, m.m, m.part) if name == "spriglet_crest_petal" and lod == "low" else m
        with mock.patch.object(P, "component", lifted):
            found = failures(V.check_shape, self.prod)
        self.assertIn("shape: spriglet_crest_petal: embedded at every LOD", found)
        self.assertFalse([x for x in found if "scallop" in x])

    def test_hidden_eyes(self):
        """Regression: the Lowest eyes were once sunk so deep that 11% of the iris showed."""
        prod = copy.deepcopy(self.prod)
        prod["spriglet_eyes", "lowest"]["spriglet_eyes_LOD0"]["corners"][..., 0] -= 0.030
        self.assertIn("silhouette: round eyes stay readable, lowest", failures(V.check_silhouettes, prod))

    def broken_clip(self, name, change):
        doc = copy.deepcopy(self.motion)
        change(next(c for c in doc["clips"] if c["name"] == name))
        return failures(V.check_motion, doc)

    def test_loop_that_drifts(self):
        self.assertIn("motion: idle_look: valid keys, ends where it should",
                      self.broken_clip("idle_look", lambda c: c["segments"][-1]["keys"][-1]["offset"].__setitem__(0, 0.002)))

    def test_keyframe_too_short(self):
        def shorten(c):
            c["segments"][0]["keys"][0].update(frames=4, seconds=4 / 45)
        self.assertIn("motion: sleep: valid keys, ends where it should", self.broken_clip("sleep", shorten))

    def test_resize_during_keyframed_motion(self):
        self.assertIn("motion: hop_forward: valid keys, ends where it should",
                      self.broken_clip("hop_forward", lambda c: c["segments"][1]["keys"][1].update(size=[1.1, 1.1, 0.9])))

    def test_sinking_through_the_floor(self):
        self.assertIn("motion: eat: stays on the floor",
                      self.broken_clip("eat", lambda c: c["segments"][1]["keys"][0]["offset"].__setitem__(2, -0.01)))


class Cost(unittest.TestCase):
    def test_server_weight(self):
        self.assertEqual(2.25, C.server_weight(4, 1))
        self.assertEqual(2, C.land_impact(0, C.server_weight(4, 1)))
        self.assertEqual(3, C.land_impact(0, C.server_weight(4, 2)))           # a second script breaks the target
        self.assertEqual(3, C.land_impact(0, C.server_weight(5, 1)))           # so does a fifth link

    def test_equal_lods_cost_the_same_at_any_size(self):
        """With one size in every LOD the areas cancel: n / 250000 x 15000."""
        same = {k: 384 + 16 * 100 for k in C.LODS}
        for radius in (0.05, 0.335, 4.0, 40.0):
            self.assertAlmostEqual(6.0, C.download_weight(same, radius)["weight"], places=6)

    def test_animesh_base(self):
        self.assertEqual(15.0, C.animesh_land_impact(0))
        self.assertEqual(18.0, C.animesh_land_impact(2000))

    def test_snapping_moves_nothing_far_and_spares_bounds(self):
        m = P.link_mesh("spriglet_crest", P.components("lowest"))
        t, uv, slots, _ = m.triangles()
        c = np.concatenate([m.v[t], np.broadcast_to([0, 0, 1.0], (len(t), 3, 3)), uv], -1)
        keep = P.BOUNDS_SLOT["spriglet_crest"]
        out = C.compact(c, slots, keep=(keep,))
        for s in set(slots.tolist()):
            a, b = c[slots == s][..., :3], out[slots == s][..., :3]
            extent = a.max((0, 1)) - a.min((0, 1))
            self.assertTrue((np.abs(a - b).max((0, 1)) <= extent / 102 + 1e-9).all())
        np.testing.assert_array_equal(c[slots == keep], out[slots == keep])


class Collada(unittest.TestCase):
    def test_round_trip(self):
        m = P.link_mesh("spriglet_tail", P.components("low"))
        t, uv, slots, _ = m.triangles()
        c = np.concatenate([m.v[t], m.normals()[t], uv], -1)
        mats = [(f, (1, 1, 1)) for f in P.FACES["spriglet_tail"]]
        with tempfile.TemporaryDirectory() as d:
            for joint in (None, ("mPelvis", 1.067)):
                path = Path(d) / "x.dae"
                write_dae(path, [{"name": "spriglet_tail_LOD1", "materials": mats, "corners": c, "slots": slots}], joint)
                got = read_dae(path)["spriglet_tail_LOD1"]
                order = np.argsort(slots, kind="stable")
                np.testing.assert_allclose(got["corners"], c[order], atol=1e-8)
                np.testing.assert_array_equal(got["slots"], slots[order])
                self.assertEqual(got["joints"], [joint[0]] if joint else None)


if __name__ == "__main__":
    unittest.main()
