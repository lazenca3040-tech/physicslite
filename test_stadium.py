# SPDX-License-Identifier: MPL-2.0
"""Canopy checks from projected pressure, stay extension and elastic work."""
import json
from pathlib import Path
import unittest

import numpy as np

from bridge_api import respond
from showcase.stadium import build, metric


class StadiumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = [build(False), build(True)]
        cls.outputs = [respond({"action": "run", "model": m}) for m in cls.models]

    def test_rebuild_and_single_pressure_patch(self):
        root = Path(__file__).resolve().parent / "examples"
        for name, m in zip(("stadium", "stadium_b"), self.models):
            self.assertEqual(json.loads((root / (name + ".json")).read_text("utf-8")), m)
            self.assertEqual((len(m["nodes"]), len(m["bars"])), (70, 119))
            self.assertEqual({b[2] for b in m["bars"]}, set(m["sections"]))
        a, b = self.models
        self.assertEqual(a["sections"], b["sections"])
        self.assertEqual(a["bars"], b["bars"])
        for before, after in zip(a["nodes"], b["nodes"]):
            self.assertEqual(before[:6], after[:6])
            x, y, _ = before[:3]
            # Tributary area of each corner on the uplift rectangle, in m².
            dx = {12: 2, 16: 4, 20: 4, 24: 2}.get(x, 0)
            dy = {-8: 4, 0: 8, 8: 4}.get(y, 0)
            self.assertAlmostEqual(after[6]-before[6], dx*dy, places=9)

    def test_projected_load_balance_about_origin(self):
        for m, out, extra in zip(self.models, self.outputs, (0, 192)):
            # Base footprint 24×48 at x=12, additional 12×16 at x=18.
            weight = 24*48*.30
            f = np.array([0., 0., -weight+extra])
            moment = [0., 12*weight-18*extra, 0.]
            xyz = np.array([node[:3] for node in m["nodes"]])
            loads = np.array([node[4:] for node in m["nodes"]])
            reactions = np.array(out["result"]["reactions"])
            np.testing.assert_allclose(loads.sum(0), f, atol=1e-9)
            np.testing.assert_allclose(np.cross(xyz, loads).sum(0), moment, atol=1e-9)
            np.testing.assert_allclose(reactions[:, :3].sum(0)+f, 0., atol=1e-6)
            rm = np.cross(xyz, reactions[:, :3]) + reactions[:, 3:]
            np.testing.assert_allclose(rm.sum(0)+moment, 0., atol=1e-5)

    def test_tension_only_compatibility(self):
        expected = (set(), {9, 10, 11, 20, 21, 22, 31, 32, 33, 43, 54})
        for m, out, slack_ids in zip(self.models, self.outputs, expected):
            r = out["result"]
            self.assertEqual({i+1 for i in r["slack"]}, slack_ids)
            xyz = np.array([node[:3] for node in m["nodes"]])
            u = np.array(r["displ"]) / 1000.
            for i, j, kind, p, axial, stress, _ in r["elements"]:
                if kind != "stay":
                    continue
                d = xyz[j]-xyz[i]
                strain = d @ (u[j]-u[i]) / (d @ d)
                self.assertEqual(bool(strain < 0), p+1 in slack_ids)
                # E = 195 GPa, A = 1300 mm²; compression must never be retained.
                self.assertAlmostEqual(axial, 195e6*.0013*max(strain, 0.), places=7)
                self.assertAlmostEqual(stress, axial/.0013/1000., places=7)

    def test_elastic_work_from_member_end_forces(self):
        # No member line loads here. N and T are constant and M is linear.
        # This evaluates strain energy without assembling a stiffness matrix.
        for m, out in zip(self.models, self.outputs):
            r = out["result"]
            xyz = np.array(r["points"])
            energy = 0.
            for i, j, key, _, n, _, f in r["elements"]:
                e, area, iy, iz, torsion, *_ = m["sections"][key]
                e *= 1e6
                density = n*n/(e*area)
                if key != "stay":
                    density += f[3]**2/((e/2.6)*torsion)
                    for k, inertia in ((4, iy), (5, iz)):
                        a, b = f[k], f[k+6]
                        density += (a*a-a*b+b*b)/(3*e*inertia)
                energy += .5 * np.linalg.norm(xyz[j]-xyz[i]) * density
            forces = np.array([n[4:] for n in m["nodes"]])
            work = .5*np.sum(forces*np.array(r["displ"][:len(forces)])) / 1000
            self.assertAlmostEqual(energy, work, places=7)

    def test_eave_displacement_and_transfer_of_peak(self):
        for k, (m, out) in enumerate(zip(self.models, self.outputs)):
            r = out["result"]
            self.assertTrue(out["numerical_checks_passed"])
            self.assertFalse(out["design_capacity_checked"])
            self.assertEqual(out["probe"]["parent"], 0)
            self.assertAlmostEqual(metric(m, r), (-43.403339, 69.749655)[k], places=5)
            self.assertAlmostEqual(r["my_kNm"], (-172.631972, 215.217434)[k], places=5)
            peak = {p+1 for _, _, _, p, _, stress, _ in r["elements"]
                    if abs(stress-r["peakMPa"]) < 1e-6}
            self.assertEqual(peak, ({11}, {98, 105})[k])
            self.assertLess(r["displ"][56][2], 0.)
            for i, j in ((16, 26), (36, 46), (56, 66)):
                self.assertAlmostEqual(r["displ"][i][2], r["displ"][j][2], places=6)


if __name__ == "__main__":
    unittest.main()
