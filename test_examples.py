# SPDX-License-Identifier: MPL-2.0
"""Check the shipped JSON models against closed-form static solutions."""
import json
import math
from pathlib import Path
import unittest

import numpy as np

from bridge_api import respond


def model(name):
    source = Path(__file__).resolve().parent / "examples" / (name + ".json")
    return json.loads(source.read_text(encoding="utf-8"))


class ExampleTests(unittest.TestCase):
    def calculate(self, m):
        out = respond({"action": "run", "model": m, "start": 1})
        r = out["result"]
        self.assertIs(out["design_capacity_checked"], False)
        self.assertEqual(out["numerical_checks_passed"],
                         out["passed"] and out["probePassed"] is True)

        # Independent audit of the *input* resultant and support reactions.
        # Place each distributed load at its midpoint, about the global origin.
        xyz = np.array([node[:3] for node in m["nodes"]], float)
        forces = np.array([node[4:] for node in m["nodes"]], float)
        moment = np.cross(xyz, forces).sum(axis=0)
        force = forces.sum(axis=0)
        for i, j, _, q in m["bars"]:
            load = np.array([0, 0, -q * math.dist(xyz[i], xyz[j])])
            force += load
            moment += np.cross((xyz[i] + xyz[j]) / 2, load)
        R = np.array(r["reactions"])
        np.testing.assert_allclose(r["load_kN"], force, atol=1e-8)
        np.testing.assert_allclose(force + R[:, :3].sum(axis=0), 0, atol=1e-7)
        moment += (np.cross(xyz, R[:, :3]) + R[:, 3:]).sum(axis=0)
        np.testing.assert_allclose(moment, 0, atol=1e-7)
        return out

    def test_cantilever(self):
        out = self.calculate(model("cantilever"))
        r = out["result"]
        self.assertTrue(out["passed"] and out["probePassed"])
        self.assertAlmostEqual(r["my_kNm"], -40)
        self.assertAlmostEqual(r["peakMPa"], 8)
        self.assertAlmostEqual(r["displ"][1][2], -8 / 9)
        np.testing.assert_allclose(r["reactions"][0], [0, 0, 10, 0, -40, 0], atol=1e-8)

    def test_axial(self):
        out = self.calculate(model("axial"))
        r = out["result"]
        self.assertTrue(out["passed"])
        self.assertIsNone(out["probePassed"])  # A zero moment has no relative change.
        self.assertAlmostEqual(r["my_kNm"], 0)
        self.assertAlmostEqual(r["peakMPa"], 0.25)
        self.assertAlmostEqual(r["peakMM"], 0.00625)
        np.testing.assert_allclose(r["displ"][1], [0.00375, 0.005, 0], atol=1e-10)
        np.testing.assert_allclose(r["reactions"][0], [-6, -8, 0, 0, 0, 0], atol=1e-8)

    def test_simply_supported(self):
        out = self.calculate(model("simply_supported"))
        r = out["result"]
        self.assertTrue(out["passed"])
        self.assertIsNone(out["probePassed"])
        self.assertAlmostEqual(r["my_kNm"], 0)
        self.assertAlmostEqual(r["peakMPa"], 4, places=5)
        exact_mm = 5 * 10 * 4**4 * 1000 / (384 * 200e6 * 0.0012)
        self.assertLess(abs(r["peakMM"] / exact_mm - 1), 0.001)
        self.assertEqual(r["points"][r["at"]], [2, 0, 0])
        for row in r["reactions"]:
            np.testing.assert_allclose(row, [0, 0, 20, 0, 0, 0], atol=1e-7)

    def test_space_truss(self):
        out = self.calculate(model("space_truss"))
        r = out["result"]
        self.assertFalse(out["passed"])  # No beam elements can be refined.
        self.assertIsNone(out["probe"])
        self.assertIsNone(r["my_kNm"])
        self.assertEqual(r["slack"], [])
        self.assertAlmostEqual(r["peakMPa"], 2.5)
        self.assertAlmostEqual(r["trussMPa"], 2.5)
        self.assertAlmostEqual(r["beamMPa"], 0)
        np.testing.assert_allclose(r["displ"][3], [0, 0, -0.078125], atol=1e-10)
        np.testing.assert_allclose([e[4] for e in r["elements"]], [-10]*3, atol=1e-9)
        np.testing.assert_allclose(r["axialStress_MPa"], [-2.5]*3, atol=1e-9)
        y = 3 * math.sqrt(3)
        expected = [[-6, 0, 8], [3, -y, 8], [3, y, 8]]
        np.testing.assert_allclose(np.array(r["reactions"])[:3, :3], expected, atol=1e-8)

    def test_space_truss_reverses_load(self):
        m = model("space_truss")
        m["nodes"][3][6] *= -1
        r = self.calculate(m)["result"]
        self.assertAlmostEqual(r["displ"][3][2], 0.078125)
        np.testing.assert_allclose([e[4] for e in r["elements"]], [10]*3, atol=1e-9)
        np.testing.assert_allclose(r["axialStress_MPa"], [2.5]*3, atol=1e-9)

    def test_space_truss_mixed_tension_and_compression(self):
        m = model("space_truss")
        m["nodes"][3][4] = 27
        r = self.calculate(m)["result"]
        np.testing.assert_allclose(r["displ"][3], [0.3125, 0, -0.078125], atol=1e-10)
        np.testing.assert_allclose([e[4] for e in r["elements"]], [-40, 5, 5], atol=1e-9)
        np.testing.assert_allclose(r["axialStress_MPa"], [-10, 1.25, 1.25], atol=1e-9)
        np.testing.assert_allclose([row[2] for row in r["reactions"]], [32, -4, -4, 0], atol=1e-8)


if __name__ == "__main__":
    unittest.main()
