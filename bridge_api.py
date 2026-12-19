# SPDX-License-Identifier: MPL-2.0
"""Local modelling and solution workflow. All member and node IDs are zero-based."""

from hashlib import sha256
import json
import numpy as np

from frame import (
    AXIAL, BRIDGE_WARNING, MAX_NODES, ROOT, bridge,
    element, solve, subdivides, validate,
)

DEMO_WARNING = BRIDGE_WARNING
LEVELS = (1, 2, 4, 8, 16, 32, 64)
PEAKS = ('peakMM', 'beamMPa', 'linkMax', 'peakMPa')
HISTORY = (
    'n', 'nodeCount', 'elementCount', *PEAKS, 'trussMPa', 'slack', 'residual',
    'my_kNm', 'load_kN', 'reaction_kN', 'imbalance_kN', 'imbalance_kNm',
)


def probe_info(m, p, demo):
    """A fixed original member and its start node, never the moving peak."""
    default = 2 if demo else next(
        (i for i, bar in enumerate(m['bars']) if bar[2] not in AXIAL), None
    )
    if default is None and 'probe' not in p:
        return None
    parent = p.get('probe', default)
    if type(parent) != int or not 0 <= parent < len(m['bars']):
        raise ValueError('請指定有效的梁構件作為彎矩測點。')
    i, j, key, _ = m['bars'][parent]
    if key in AXIAL:
        raise ValueError('索與鉸接軸桿僅傳遞軸力，彎矩測點請改選梁。')
    origin = m['nodes'][i][:3]
    d = np.array(m['nodes'][j][:3], float) - origin
    _, T, _ = element(d, m['sections'][key], False)
    return dict(
        parent=parent, node=i, xyz_m=origin, localY=T[1, :3].tolist(),
        sign='母梁 i 端節點作用於構件的端矩，沿局部 +y 軸依右手定則為正。',
    )


def signed_my(r, probe):
    if probe is None:
        return None
    # Mesh insertion retains original node IDs but changes child indices.
    return next(
        row[6][4] for row in r['elements']
        if row[3] == probe['parent'] and row[0] == probe['node']
    )


def advise(p):
    raw = (ROOT/'bridge_knn.json').read_bytes()
    if sha256(raw).hexdigest() != '5bb0f0f49e4209c10468738c7831084e909fcdbdef0fa086fde03e1f3a8cffe1':
        raise ValueError('網格案例庫已改變。')
    x = [p['w'], p['h'], p['a'], abs(p['e'])]
    if any(not lo <= v <= hi for v, lo, hi in zip(x, [24, 120, .025, 0], [48, 190, .105, 70])):
        return dict(start=1, neighbors=[], method='超出訓練範圍，從 1 段起算')

    def dist(row):
        return sum(((a-b)/c)**2 for a, b, c in zip(row, x, [24, 70, .08, 70]))

    nn = sorted(json.loads(raw), key=dist)[:5]
    return dict(start=2 if sum(r[-1] == 2 for r in nn) >= 3 else 1,
                neighbors=nn, method='5 近鄰 · 81 組合成橋例')


def respond(p):
    if type(p) != dict or p.get('action') not in ('build', 'run', 'check'):
        raise ValueError('請指定動作。')
    if set(p) - {'action', 'model', 'bridge', 'start', 'probe'}:
        raise ValueError('請求內含不支援的欄位。')
    if ('model' in p) == ('bridge' in p) or p.get('bridge', p.get('model')) is None:
        raise ValueError('請提供單一模型或橋梁參數。')
    params = p.get('bridge')
    demo = params is not None
    m = bridge(params) if demo else p.get('model')
    validate(m, draft=p['action'] == 'check')
    plan = advise(params) if demo else dict(start=1, neighbors=[], method='手動幾何 · 逐級覆核')
    chosen = p.get('start', 'auto')
    if chosen == 'auto':
        chosen = plan['start']
    elif type(chosen) != int or chosen not in LEVELS:
        raise ValueError('起始細分請選自動或 1、2、4、8、16、32、64。')
    out = dict(model=m, plan=plan, bridge=params, start=chosen,
               warning=DEMO_WARNING if demo else '')
    if p['action'] != 'check':
        out['probe'] = probe_info(m, p, demo)
    if p['action'] != 'run':
        return out

    hist = []
    prev = probe_passed = None
    passed = False
    count = sum(subdivides(s, q) for _, _, s, q in m['bars'])
    for n in LEVELS:
        if n < chosen:
            continue
        if len(m['nodes']) + (n-1)*count > MAX_NODES:
            if not hist:
                raise ValueError('模型過大，請降低起始分段，細分後最多 540 節點。')
            out['limit'] = '已到 540 節點限制。'
            break
        r = solve(m, n)
        r['my_kNm'] = signed_my(r, out['probe'])
        changes = err = delta = my_pct = None
        refined = prev is not None and r['nodeCount'] > prev['nodeCount']
        probe_passed = None
        if prev:
            changes = [100*abs(r[k] - prev[k])/max(abs(r[k]), 1e-9) for k in PEAKS]
            err = max(changes)
            comparable = refined and r['slack'] == prev['slack']
            passed = comparable and err <= .5
            if r['my_kNm'] is not None:
                delta = r['my_kNm'] - prev['my_kNm']
                if abs(r['my_kNm']) > 1e-7:
                    my_pct = 100*abs(delta)/abs(r['my_kNm'])
                    probe_passed = comparable and my_pct <= .5
        row = {k: r[k] for k in HISTORY}
        hist.append(dict(row, diff=err, changes=changes, refined=refined,
                         myChangePct=my_pct, myDelta_kNm=delta))
        prev = r
        if not count:
            out['limit'] = '本模型沒有可細分的構件，網格未改變，無法判定收斂。'
            break
        if passed:
            break
    if not passed and 'limit' not in out:
        out['limit'] = '已到 64 分段上限，無法確認收斂。'
    return dict(
        **out, result=prev, history=hist, passed=passed, probePassed=probe_passed,
        numerical_checks_passed=passed and probe_passed is True,
        design_capacity_checked=False,
        scope='Experimental 3D frame. No capacity check. Not an as-built bridge.',
    )
