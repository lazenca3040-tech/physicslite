# SPDX-License-Identifier: MPL-2.0
"""CPU solver, fixed-station moment and equilibrium regression checks."""
from copy import deepcopy
import unittest
from unittest.mock import patch
import numpy as np
import frame
from bridge_api import respond


P = dict(q=40, w=36, h=160, a=.055, e=0)


def beam(fz=-10):
    # Translation of the support is intentional. All moments are relative
    # to the first node. The second parent always starts 4 m from the tip.
    return dict(nodes=[[5, 2, -1, 'base', 0, 0, 0],
                       [8, 2, -1, 'free', 0, 0, 0],
                       [12, 2, -1, 'free', 0, 0, fz]],
                bars=[[0, 1, 'steel', 0], [1, 2, 'steel', 0]],
                sections=deepcopy(frame.SECTIONS))


class RefinementTests(unittest.TestCase):
    def test_substitution_and_ill_conditioned_rejection(self):
        rng = np.random.default_rng(19)
        for n in (1, 12, 75):
            A = rng.normal(size=(n, n))
            B = A.T @ A + np.eye(n)
            f = rng.normal(size=n)
            np.testing.assert_allclose(frame._solve_spd(B, f), np.linalg.solve(B, f),
                                       atol=1e-12, rtol=1e-12)
        for p in (0., -1., 1e-14):
            with self.assertRaises(ValueError):
                frame._solve_spd(np.diag([1., p]), np.ones(2))

    def test_reuse_transforms_only_inside_current_mesh(self):
        m = beam()
        with patch.object(frame, 'element', wraps=frame.element) as assemble:
            first = frame.solve(m, 4)
            # Eight children but only two distinct lengths, one orientation.
            self.assertEqual(assemble.call_count, 2)
            m['sections']['steel'][0] /= 2
            second = frame.solve(m, 4)
            self.assertEqual(assemble.call_count, 4)
            self.assertAlmostEqual(second['peakMM'], 2*first['peakMM'], places=7)

    def test_fixed_probe_motion_reversal_and_reactions(self):
        for fz in (-10, 10):
            r = respond(dict(action='run', model=beam(fz), probe=1, start=2))
            self.assertTrue(r['passed'] and r['probePassed'])
            self.assertEqual(r['probe']['xyz_m'], [8, 2, -1])
            self.assertEqual(r['probe']['localY'], [0, 1, 0])
            self.assertEqual([h['n'] for h in r['history']], [2, 4])
            self.assertAlmostEqual(r['result']['my_kNm'], 4*fz, places=8)
            self.assertAlmostEqual(r['result']['reactions'][0][4], 7*fz, places=8)
            for h in r['history']:
                self.assertAlmostEqual(h['my_kNm'], 4*fz, places=8)
                np.testing.assert_allclose(h['reaction_kN'], [0, 0, -fz], atol=1e-8)
                np.testing.assert_allclose(h['imbalance_kNm'], 0, atol=1e-8)
                np.testing.assert_allclose(h['imbalance_kN'], 0, atol=1e-8)

    def test_zero_moment_is_not_percent_convergence(self):
        m = beam()
        m['nodes'][2][4:] = [1, 0, 0]
        out = respond(dict(action='run', model=m))
        self.assertIsNone(out['history'][-1]['myChangePct'])
        self.assertIsNone(out['probePassed'])

    def test_static_mesh_does_not_claim_refinement(self):
        m = beam()
        for bar in m['bars']:
            bar[2] = 'deck'
        out = respond(dict(action='run', model=m))
        self.assertEqual(len(out['history']), 1)
        self.assertFalse(out['history'][0]['refined'])
        self.assertFalse(out['passed'])
        self.assertIsNone(out['probePassed'])
        self.assertIn('未改變', out['limit'])

    def test_cable_only_has_no_bending_result(self):
        m = dict(nodes=[[0, 0, 0, 'pin', 0, 0, 0], [1, 0, 0, 'yz', 12, 0, 0]],
                 bars=[[0, 1, 'stay', 0]], sections=deepcopy(frame.SECTIONS))
        out = respond(dict(action='run', model=m))
        self.assertIsNone(out['probe'])
        self.assertIsNone(out['result']['my_kNm'])
        self.assertAlmostEqual(out['result']['linkMax'], 12.)
        self.assertFalse(out['passed'])

    def test_bridge_station_and_source_parity(self):
        out = respond(dict(action='run', bridge=P, start='auto'))
        self.assertEqual(out['warning'], '簡化梁／索模型，非實橋驗算')
        self.assertEqual(out['probe']['parent'], 2)
        self.assertEqual(out['probe']['xyz_m'], [-375., -18., 0.])
        self.assertEqual(out['result']['slack'], [43, 44, 96, 97])
        self.assertEqual([h['n'] for h in out['history']], [1, 2, 4])
        self.assertTrue(out['passed'] and out['probePassed'])
        np.testing.assert_allclose([h['peakMM'] for h in out['history']],
                                   [369.61890996, 375.73329203, 376.22247448], rtol=1e-8)
        np.testing.assert_allclose([h['my_kNm'] for h in out['history']],
                                   [59450.60773, 58306.37297, 58020.31427], rtol=1e-8)
        self.assertAlmostEqual(out['history'][-1]['myChangePct'], .493032, places=5)
        np.testing.assert_allclose(out['result']['reaction_kN'], [0, 0, 25000], atol=1e-4)
        np.testing.assert_allclose(out['result']['imbalance_kNm'], 0, atol=1e-3)

    def test_bridge_peak_and_probe_gates_are_independent(self):
        out = respond(dict(action='run', bridge=P, probe=12))
        self.assertTrue(out['passed'])
        self.assertFalse(out['probePassed'])
        self.assertGreater(out['history'][-1]['myChangePct'], 10.)
        self.assertEqual(out['probe']['xyz_m'][0], 0.)

    def test_reject_invalid_start_or_probe(self):
        for start in (None, '1', 0, -1, 3, True):
            with self.assertRaises(ValueError):
                respond(dict(action='run', bridge=P, start=start))
        for probe in (None, True, '1', 1.5, -1, 33, 129):
            with self.assertRaises(ValueError):
                respond(dict(action='run', bridge=P, probe=probe))


if __name__ == '__main__':
    unittest.main()
