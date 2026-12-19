# SPDX-License-Identifier: MPL-2.0
"""Independent resultant, cut and reciprocal-work checks for the tapered wing."""
import json
from pathlib import Path
import unittest

import numpy as np

from bridge_api import respond
from frame import solve
from showcase.wing import build, metric


class WingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent / "examples"
        cls.pairs = []
        for name in ("wing", "wing_b"):
            model = json.loads((root/f"{name}.json").read_text(encoding="utf8"))
            out = respond({"model": model, "action": "run"})
            cls.pairs.append((model, out))

    def test_recreate_and_only_move_lift(self):
        (a, _), (b, _) = self.pairs
        self.assertEqual(a, build())
        self.assertEqual(b, build(True))
        self.assertEqual(len(a["nodes"]), 72)
        self.assertEqual(len(a["bars"]), 170)
        self.assertEqual(a["bars"], b["bars"])
        self.assertEqual(a["sections"], b["sections"])
        self.assertEqual([v[:6] for v in a["nodes"]], [v[:6] for v in b["nodes"]])
        for station in range(1, 9):
            for model, share in ((a, .75), (b, .25)):
                loads = [row[-1] for row in model["nodes"][8*station:8*station+8]]
                f = (9-station)/5
                np.testing.assert_allclose(loads, [share*f, (1-share)*f]+[0]*6)

    def test_support_force_and_moment_about_root_axis(self):
        # Sum *all eight* reactions and their moments about the global origin,
        # including the force lever arms. Do not use the solver's imbalance output.
        for (m, out), mx in zip(self.pairs, (2.7, -2.7)):
            xyz = np.array([n[:3] for n in m["nodes"][:8]])
            r = np.array(out["result"]["reactions"][:8])
            np.testing.assert_allclose(r[:, :3].sum(0), [0, 0, -7.2], atol=1e-8)
            net = (np.cross(xyz, r[:, :3]) + r[:, 3:]).sum(0)
            np.testing.assert_allclose(net, [mx, 24, 0], atol=1e-8)

    def test_outboard_free_body_at_midspan(self):
        # Standalone reconstruction of a cut just outside the 4 m station.
        # Sections point outboard. End actions on the outboard members are at i.
        for (_, out), mx in zip(self.pairs, (.55, -.55)):
            r = out["result"]
            xyz = np.array(r["points"])
            forces, moments = [], []
            for i, j, _, _, _, _, end in r["elements"]:
                if not xyz[i, 0] == 4 < xyz[j, 0]:
                    continue
                axis = xyz[j] - xyz[i]
                axis /= np.linalg.norm(axis)
                lateral = np.array([-axis[1], axis[0], 0])
                lateral /= np.linalg.norm(lateral)
                # All cut members here are non-vertical.
                axes = np.array([axis, lateral, np.cross(axis, lateral)])
                force = np.array(end[:3]) @ axes
                forces.append(force)
                moments.append(np.array(end[3:6]) @ axes +
                               np.cross(xyz[i] - [4, 0, 0], force))
            self.assertEqual(len(forces), 10)
            np.testing.assert_allclose(np.sum(forces, axis=0), [0, 0, -2], atol=1e-8)
            np.testing.assert_allclose(np.sum(moments, axis=0), [mx, 4, 0], atol=1e-8)

    def test_twist_reversal_and_reciprocal_work(self):
        # Independent loading pattern: +1 kN at N66 and -1 kN at N65.
        # The reciprocal-work check uses the same solver, not a second code.
        virtual = build()
        for node in virtual["nodes"]:
            node[6] = 0
        virtual["nodes"][65][6] = 1
        virtual["nodes"][64][6] = -1
        u = solve(virtual, 1)["displ"]
        for (m, out), tip in zip(self.pairs, (-4.75063373, 4.56383380)):
            self.assertTrue(out["numerical_checks_passed"])
            self.assertFalse(out["design_capacity_checked"])
            self.assertEqual(out["probe"]["parent"], 0)
            self.assertEqual([h["n"] for h in out["history"]], [1, 2])
            diff = metric(m, out["result"])
            self.assertAlmostEqual(diff, tip, places=6)
            work = sum(node[6]*disp[2] for node, disp in zip(m["nodes"], u))
            self.assertAlmostEqual(diff, work, places=7)
            self.assertAlmostEqual(metric(m, solve(m, 4)), diff, places=7)

    def test_missing_wing_load_and_unrestrained_root(self):
        m = build()
        m["nodes"][8][6] = None
        with self.assertRaises(ValueError):
            respond({"model": m, "action": "run"})
        m = build()
        for node in m["nodes"][:8]:
            node[3] = "free"
        with self.assertRaises(ValueError):
            respond({"model": m, "action": "run"})
