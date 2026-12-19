# SPDX-License-Identifier: MPL-2.0
"""Independent force-method check of the offshore equipment platform."""

import json
from pathlib import Path
import unittest

import numpy as np

from bridge_api import respond
from showcase.offshore import build, metric


def force_method(model):
    """Minimum complementary energy at equilibrium, independent of frame.py.

    Assemble the axial compatibility operator C directly from node coordinates.
    The unknowns of the first rectangular least-squares problem are scaled
    member forces, not nodal displacements. No element rotations or global
    displacement stiffness matrix are used.
    """
    nodes = model["nodes"]
    xyz = np.array([row[:3] for row in nodes], float)
    load = np.array([row[4:] for row in nodes], float).ravel()
    free = np.repeat([row[3] == "free" for row in nodes], 3)
    n = len(model["bars"])
    C = np.zeros((n, len(nodes), 3))
    H = np.empty(n)
    for e, (i, j, key, _) in enumerate(model["bars"]):
        d = xyz[j] - xyz[i]
        L = np.linalg.norm(d)
        E, A = model["sections"][key][:2]
        H[e] = 1e6 * E * A / L
        C[e, i], C[e, j] = -d / L, d / L
    C = C.reshape(n, -1)
    B = C[:, free]
    weights = np.sqrt(H)
    # Minimize sum(N**2 / H) subject to B.T N = load_free.
    y, _, rank, _ = np.linalg.lstsq(B.T * weights, load[free], rcond=None)
    forces = weights * y
    disp_m = np.zeros(load.size)
    disp_m[free] = np.linalg.lstsq(B, forces / H, rcond=None)[0]
    reactions = (C.T @ forces - load).reshape(-1, 3)
    return forces, disp_m.reshape(-1, 3) * 1e3, reactions, rank


class OffshoreTests(unittest.TestCase):
    def test_rebuild_and_single_change(self):
        intact, missing = build(), build(True)
        for case, model in (("offshore", intact), ("offshore_b", missing)):
            path = Path(__file__).parent / "examples" / (case + ".json")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), model)
            self.assertEqual(len(model["nodes"]), 38)
            self.assertEqual(set(model["sections"]), {"truss"})
        self.assertEqual(len(intact["bars"]), 161)
        self.assertEqual(intact["bars"].pop(2), [1, 4, "truss", 0])
        self.assertEqual(intact, missing)

    def test_minimum_complementary_energy_and_statics(self):
        for variant in (False, True):
            with self.subTest(variant=variant):
                model = build(variant)
                output = respond(dict(action="run", model=model))
                r = output["result"]
                force, disp_mm, reactions, rank = force_method(model)
                self.assertEqual(rank, 102)  # all 34 unrestrained joints stable
                np.testing.assert_allclose([e[4] for e in r["elements"]], force,
                                           rtol=0, atol=1e-7)
                np.testing.assert_allclose(r["displ"], disp_mm, rtol=0, atol=1e-9)
                solver_R = np.array(r["reactions"])[:, :3]
                np.testing.assert_allclose(solver_R, reactions, rtol=0, atol=1e-7)
                coords = np.array([n[:3] for n in model["nodes"]], float)
                np.testing.assert_allclose(solver_R.sum(axis=0), [-225, 0, 900],
                                           rtol=0, atol=1e-7)
                np.testing.assert_allclose(np.cross(coords, solver_R).sum(axis=0),
                                           [0, -7425, -1575], rtol=0, atol=1e-6)
                self.assertEqual(len(output["history"]), 1)
                self.assertFalse(output["passed"])
                self.assertFalse(output["numerical_checks_passed"])
                self.assertIsNone(output["probe"])
                self.assertIsNone(r["my_kNm"])

    def test_load_transfer_tracks_endpoints(self):
        values, peaks = [], []
        for variant in (False, True):
            m = build(variant)
            r = respond(dict(action="run", model=m))["result"]
            values.append(metric(m, r))
            peaks.append(r["peakMPa"])
        np.testing.assert_allclose(values, [30.04459511, 72.32434089], rtol=0, atol=1e-6)
        self.assertGreater(values[1] / values[0], 2.4)
        self.assertLess(peaks[1] / peaks[0], 1.025)
        # Reordering the member list must not silently change the monitored brace.
        m["bars"].reverse()
        self.assertAlmostEqual(metric(m, respond(dict(action="run", model=m))["result"]),
                               values[1], places=7)


if __name__ == "__main__":
    unittest.main()
