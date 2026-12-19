# SPDX-License-Identifier: MPL-2.0
"""Guard against mismatched inputs and false convergence in standalone solves."""

from copy import deepcopy
import json
import unittest

import numpy as np

from bridge_api import respond
from frame import SECTIONS, bridge, solve, validate


PARAMS = dict(q=40, w=36, h=160, a=.055, e=0)


def beam():
    return dict(
        nodes=[[0, 0, 0, 'base', 0, 0, 0], [4, 0, 0, 'free', 0, 0, -10]],
        bars=[[0, 1, 'steel', 0]],
        sections={'steel': SECTIONS['steel'].copy()},
    )


def axial(key='truss', fx=10):
    return dict(
        nodes=[[0, 0, 0, 'pin', 0, 0, 0], [1, 0, 0, 'yz', fx, 0, 0]],
        bars=[[0, 1, key, 0]],
        sections={key: SECTIONS[key].copy()},
    )


class SolverTests(unittest.TestCase):
    def test_unknown_units_and_model_sources_are_not_ignored(self):
        for request in (
            dict(model=beam(), units='mm'),
            dict(model=beam() | {'moments': [4, 0, 0]}),
            dict(bridge=PARAMS | {'units': 'mm'}),
            dict(model=beam(), bridge=PARAMS),
            dict(model=beam(), bridge=None),
            dict(model=None),
            {},
        ):
            with self.subTest(fields=list(request)), self.assertRaises(ValueError):
                respond(dict(action='run', **request))

    def test_no_defaults_for_load_support_or_material(self):
        for bad in (None, '', True, '0', float('nan'), float('inf'), -float('inf')):
            for source, index in (('nodes', 2), ('nodes', 3), ('nodes', 4),
                                  ('bars', 0), ('bars', 2), ('bars', 3), ('steel', 0)):
                m = beam()
                row = m['sections']['steel'] if source == 'steel' else m[source][0]
                row[index] = bad
                with self.subTest(source=source, index=index, bad=bad), self.assertRaises(ValueError):
                    solve(m, 1)
        for field in (0, 1, 2, 3, 4, 5, 6):
            m = beam()
            m['sections']['steel'][field] = 0
            with self.subTest(field=field), self.assertRaises(ValueError):
                solve(m, 1)

    def test_draft_not_a_solvable_model(self):
        for mode in ('no_support', 'no_load', 'orphan', 'hinged_mechanism'):
            m = beam()
            if mode == 'no_support':
                m['nodes'][0][3] = 'free'
            elif mode == 'no_load':
                m['nodes'][1][6] = 0
            elif mode == 'orphan':
                m['nodes'].append([1, 1, 1, 'free', 0, 0, 0])
            else:
                m['nodes'][0][3] = 'pin'
            validate(m, draft=True)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                respond(dict(action='run', model=m))

    def test_degenerate_connectivity(self):
        for x in (0, 0.00099):
            m = beam()
            m['nodes'][1][0] = x
            with self.assertRaises(ValueError):
                solve(m, 1)
        m = beam()
        m['bars'].append([1, 0, 'steel', 0])
        with self.assertRaises(ValueError):
            validate(m, draft=True)
        m = axial()
        m['nodes'][1][3] = 'free'
        with self.assertRaises(ValueError):
            solve(m, 1)  # axial stiffness alone cannot restrain transverse motion

    def test_axial_only_element_contract(self):
        for key in ('stay', 'truss'):
            m = axial(key)
            with self.assertRaises(ValueError):
                respond(dict(action='run', model=m, probe=0))
            m['bars'][0][3] = 1
            with self.assertRaises(ValueError):
                solve(m, 1)
            m['bars'][0][3] = 0
            m['sections'][key][2] = .0012
            with self.assertRaises(ValueError):
                solve(m, 1)

    def test_stay_cannot_substitute_for_compression_bar(self):
        for fx in (-10, -1e-12):
            with self.subTest(fx=fx), self.assertRaises(ValueError):
                solve(axial('stay', fx), 1)  # slack cable leaves a free mechanism
            r = solve(axial('truss', fx), 1)
            self.assertAlmostEqual(r['axialStress_MPa'][0] / (fx/.04/1000), 1)
            self.assertEqual(r['slack'], [])
            self.assertEqual(r['linkMax'], 0)

    def test_slack_redistributes_to_other_bar(self):
        m = axial('stay', -10)
        m['sections']['truss'] = SECTIONS['truss'].copy()
        m['nodes'].append([2, 0, 0, 'pin', 0, 0, 0])
        m['bars'].append([1, 2, 'truss', 0])
        r = solve(m, 1)
        self.assertEqual(r['slack'], [0])
        self.assertEqual(r['iterations'], 2)
        np.testing.assert_allclose(r['axialStress_MPa'], [0, .25], atol=1e-12)
        np.testing.assert_allclose([row[0] for row in r['reactions']], [0, 0, 10])
        self.assertEqual(r['trussMPa'], r['peakMPa'])
        self.assertEqual(r['beamMPa'], 0)
        m['nodes'][1][4] = 10
        r = solve(m, 1)
        self.assertEqual(r['slack'], [])
        self.assertGreater(r['linkMax'], 0)
        self.assertLess(r['axialStress_MPa'][1], 0)
        self.assertLess(r['residual'], 1e-12)

    def test_combined_axial_and_bending(self):
        m = beam()
        m['nodes'][1][4:] = [-20, 12, -10]
        out = respond(dict(action='run', model=m))
        r = out['result']
        # The bounds for this section are evaluated at the built-in end.
        expected = (20/.04 + 40*.24/.0012 + 48*.18/.0006)/1000
        self.assertAlmostEqual(r['peakMPa'], expected)
        self.assertAlmostEqual(r['axialStress_MPa'][0], -.5)
        np.testing.assert_allclose(r['reactions'][0], [20, -12, 10, 0, -40, -48], atol=1e-9)
        self.assertTrue(out['numerical_checks_passed'])
        self.assertFalse(out['design_capacity_checked'])
        json.dumps(out, allow_nan=False)

    def test_local_axes_on_vertical_beam(self):
        m = beam()
        m['nodes'][1] = [0, 0, 4, 'free', 0, -10, 0]
        out = respond(dict(action='run', model=m))
        np.testing.assert_allclose(out['probe']['localY'], [1, 0, 0])
        self.assertAlmostEqual(out['result']['my_kNm'], -40)
        self.assertAlmostEqual(out['result']['beamMPa'], 8)

    def test_limits_and_no_convergence_without_a_comparison(self):
        for n in (0, 65, True, 2.5, 10**8):
            with self.assertRaises(ValueError):
                solve(beam(), n)
        with self.assertRaises(ValueError):
            respond(dict(action='run', bridge=PARAMS, start=16))
        out = respond(dict(action='run', model=beam(), start=64))
        self.assertEqual(len(out['history']), 1)
        self.assertFalse(out['passed'])
        self.assertFalse(out['numerical_checks_passed'])
        self.assertIsNone(out['probePassed'])
        self.assertIn('64', out['limit'])

    def test_confirmed_peak_does_not_imply_local_pass(self):
        out = respond(dict(action='run', bridge=PARAMS, probe=12))
        self.assertTrue(out['passed'])
        self.assertFalse(out['numerical_checks_passed'])
        self.assertFalse(out['design_capacity_checked'])
        out = respond(dict(action='run', model=axial()))
        self.assertIsNone(out['probe'])
        self.assertIsNone(out['result']['my_kNm'])
        self.assertFalse(out['numerical_checks_passed'])

    def test_model_edits_do_not_mutate_defaults(self):
        original = deepcopy(SECTIONS)
        m = bridge(PARAMS)
        m['sections']['deck'][0] = 13
        self.assertEqual(bridge(PARAMS)['sections'], original)
        self.assertEqual(SECTIONS, original)


if __name__ == '__main__':
    unittest.main()
