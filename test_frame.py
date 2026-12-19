# SPDX-License-Identifier: MPL-2.0
"""Independent analytical checks and integration tests."""
import unittest,copy
import numpy as np
from frame import SECTIONS, bridge, solve, validate
from bridge_api import respond, advise
P=dict(w=36,h=160,a=.055,q=40,e=0)
def cant(axis=0):
    end=[0,0,0];end[axis]=4
    return dict(nodes=[[0,0,0,'base',0,0,0],end+['free',0,0,-10]],bars=[[0,1,'steel',0]],sections=copy.deepcopy(SECTIONS))
class FrameTests(unittest.TestCase):
    def test_z_bending(self):
        m=cant();r=solve(m,4)
        self.assertAlmostEqual(r['peakMM'],10*4**3/3/200e6/.0012*1000)
        self.assertAlmostEqual(r['beamMPa'],40*.24/.0012/1000)
        np.testing.assert_allclose(r['reactions'][0],[0,0,10,0,-40,0],atol=1e-8)
    def test_y_bending(self):
        m=cant();m['nodes'][1][4:]=[0,12,0]
        self.assertAlmostEqual(solve(m,2)['peakMM'],12*4**3/3/200e6/.0006*1000)
    def test_inclined_axial(self):
        m=cant();m['nodes'][1]=[3,4,0,'free',6,8,0]
        r=solve(m,2)
        self.assertAlmostEqual(r['peakMM'],10*5/200e6/.04*1000)
        self.assertAlmostEqual(r['beamMPa'],.25)
    def test_vertical(self):
        self.assertAlmostEqual(solve(cant(2),1)['peakMM'],10*4/200e6/.04*1000)
    def test_pin_beam(self):
        m = cant()
        m['nodes'][1] = [4, 0, 0, 'yz', 0, 0, 0]
        # Suppress only the free rigid rotation about the beam axis.
        m['nodes'][0][3] = 'pinRx'
        m['bars'][0][3] = 10
        r = solve(m, 32)
        self.assertAlmostEqual(r['beamMPa'], 10*4**2/8*.24/.0012/1000, places=5)
        self.assertLess(abs(r['peakMM']/(5*10*4**4/384/200e6/.0012*1000)-1), .002)
    def test_line_load_convergence(self):
        m=cant();m['nodes'][1][-1]=0;m['bars'][0][3]=4
        r=respond(dict(action='run',model=m))
        self.assertTrue(r['passed'])
        self.assertLess(abs(r['result']['peakMM']/(4*4**4/8/200e6/.0012*1000)-1),.002)
    def test_unstable(self):
        m=cant();m['nodes'][0][3]='pin'
        with self.assertRaises(ValueError):solve(m,1)
    def test_invalid(self):
        for value in (float('nan'),True,'20',None,-1,500):
            with self.assertRaises(ValueError):bridge(P|dict(q=value))
        for field,value in [('nodes',[]),('bars',[[0,0,'steel',0]]),('bars',[[0,1,'steel',0],[1,0,'steel',0]]),('sections',{})]:
            with self.assertRaises(ValueError):validate(cant()|{field:value})
    def test_bridge(self):
        out=respond(dict(action='run',bridge=P))
        self.assertTrue(out['passed'])
        r=out['result']
        self.assertEqual(r['neg'],0);self.assertEqual(len(r['slack']),4)
        self.assertAlmostEqual(r['loadZ'],-625*40)
        self.assertAlmostEqual(sum(x[2] for x in r['reactions']),25000,places=4)
        for i in [12,47]:self.assertEqual(r['reactions'][i][2],0)
        np.testing.assert_allclose(np.array(r['displ'])[:35,2],np.array(r['displ'])[35:70,2],atol=1e-6)
        fine=solve(out['model'],8)
        for key in ('beamMPa','peakMM','linkMax'):
            self.assertLess(abs(r[key]/fine[key]-1),.005)
    def test_mirror(self):
        r,l=[solve(bridge(P|dict(e=e)),2) for e in [-35,35]]
        self.assertAlmostEqual(r['peakMM'],l['peakMM'],places=5)
        self.assertAlmostEqual(r['linkMax'],l['linkMax'],places=4)
    def test_knn(self):
        self.assertEqual(advise(P)['start'],1)
        self.assertEqual(len(advise(P)['neighbors']),5)
        self.assertEqual(advise(P|dict(w=20))['neighbors'],[])
if __name__=='__main__':unittest.main()
