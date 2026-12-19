# SPDX-License-Identifier: MPL-2.0
"""Equipment frame checks from original inputs, support forces, and end actions."""

import json
import math
from pathlib import Path
import unittest

from bridge_api import respond
from showcase.rack import build, metric


def _internal_work(model, result):
    """Twice the strain energy in kN m, integrated without the solver's stiffness."""
    total = 0.
    for i, j, kind, _, axial, _, end in result["elements"]:
        length = math.dist(result["points"][i], result["points"][j])
        e, area, iy, iz, torsion, _, _ = model["sections"][kind]
        e *= 1e6  # GPa to kN/m²
        total += length * axial**2 / (e * area)
        if kind == "truss":
            continue
        total += length * end[3]**2 / ((e / 2.6) * torsion)
        # No member loads. Internal bending moments vary linearly from
        # -end[i] to +end[j], so the cross term has a negative sign.
        for position, inertia in ((4, iy), (5, iz)):
            a, b = end[position], end[position + 6]
            total += length * (a*a - a*b + b*b) / (3*e*inertia)
    return total


class RackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).resolve().parent / "examples"
        cls.models = [json.loads((folder / name).read_text(encoding="utf-8"))
                      for name in ("rack.json", "rack_b.json")]
        cls.outputs = [respond(dict(model=m, action="run")) for m in cls.models]

    def test_rack_only_braces_change(self):
        a, b = self.models
        self.assertEqual([build(False), build(True)], self.models)
        self.assertEqual(len(a["nodes"]), 54)
        self.assertEqual(a["nodes"], b["nodes"])
        self.assertEqual(a["sections"]["steel"], b["sections"]["steel"])
        self.assertEqual(len(a["bars"]), 104)
        self.assertEqual(len(b["bars"]), 112)
        self.assertEqual(a["bars"], b["bars"][:104])
        for i, j, kind, q in b["bars"][104:]:
            self.assertEqual((kind, q), ("truss", 0))
            lower, upper = b["nodes"][i], b["nodes"][j]
            self.assertEqual((lower[0], upper[0]), (.5, .5))
            self.assertAlmostEqual(abs(upper[1] - lower[1]), .7)
            self.assertAlmostEqual(upper[2] - lower[2], 1.)

    def test_rack_base_shear_and_overturning(self):
        # Eight levels, each with +0.08 kN along Y at a pitch of 0.25 m.
        # Taking moments at the bottom centre gives the load moment -0.72 kN m.
        for m, out in zip(self.models, self.outputs):
            base = out["result"]["reactions"][:6]
            for axis, expected in enumerate((0., -.64, 0.)):
                self.assertAlmostEqual(sum(r[axis] for r in base), expected, places=8)
            mx = sum(r[3] + node[1]*r[2] for r, node in zip(base, m["nodes"]))
            self.assertAlmostEqual(mx, .72, places=8)
            self.assertTrue(out["numerical_checks_passed"])
            self.assertFalse(out["design_capacity_checked"])
            self.assertEqual(out["probe"]["localY"], [1., 0., 0.])

    def test_rack_internal_and_external_work(self):
        for m, out in zip(self.models, self.outputs):
            self.assertTrue(all(b[3] == 0 for b in m["bars"]))
            r = out["result"]
            external = sum(node[5] * u[1] / 1000
                           for node, u in zip(m["nodes"], r["displ"]))
            self.assertGreater(external, 0.)
            self.assertAlmostEqual(_internal_work(m, r) / external, 1., places=8)

    def test_rack_asymmetric_stiffening(self):
        a, b = (out["result"] for out in self.outputs)
        self.assertAlmostEqual(metric(self.models[0], a), .165944378, places=7)
        self.assertAlmostEqual(metric(self.models[1], b), .123851314, places=7)
        self.assertAlmostEqual(a["displ"][49][1], a["displ"][52][1], places=8)
        self.assertAlmostEqual(b["displ"][52][1], .019847820, places=7)
        self.assertAlmostEqual(b["displ"][49][1] - b["displ"][52][1],
                               .104003494, places=7)
        n = [row[4] for row in b["elements"] if row[2] == "truss"]
        self.assertEqual(sum(force < 0 for force in n), 4)
        self.assertEqual(sum(force > 0 for force in n), 4)


if __name__ == "__main__":
    unittest.main()
