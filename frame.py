# SPDX-License-Identifier: MPL-2.0
"""3D small-displacement Euler–Bernoulli frames, trusses and tension-only links.

Global right-handed XYZ. Each node has translations and rotations in that order.
Geometry in m, load in kN, E in GPa. Section properties use m throughout.
"""

from pathlib import Path
import math

import numpy as np


ROOT = Path(__file__).parent
MAX_NODES = 540
AXIAL = frozenset(('stay', 'truss'))
FIX = {
    'free': (), 'base': (0, 1, 2, 3, 4, 5), 'pin': (0, 1, 2),
    'pinRx': (0, 1, 2, 3), 'z': (2,), 'xy': (0, 1), 'yz': (1, 2), 'y': (1,),
}
# E, A, Iy, Iz, J, cy, cz. No flexural or torsional stiffness for axial links.
SECTIONS = {
    'deck': [200, 1.8, 6, 42, 9, 8, 2.1],
    'rib': [200, .25, .52, .15, .12, .8, 1.4],
    'tower': [35, 70, 1850, 1350, 1600, 6, 7],
    'stay': [195, .055, 0, 0, 0, 0, 0],
    'truss': [200, .04, 0, 0, 0, 0, 0],
    'steel': [200, .04, .0012, .0006, .0003, .18, .24],
}
BRIDGE_WARNING = '簡化梁／索模型，非實橋驗算'


def number(value, lo, hi, label='數值'):
    """Reject booleans, blanks, non-finite values and out-of-bounds numbers."""
    if type(value) not in (int, float) or not lo <= value <= hi or not math.isfinite(value):
        raise ValueError(f'{label}須填入 {lo:g} 到 {hi:g} 之間的有限數值。')
    return float(value)


def bridge(p):
    """A synthetic, idealised two-span demo. Not an as-built bridge."""
    if not isinstance(p, dict):
        raise ValueError('請指定橋梁參數。')
    if set(p) - {'q', 'w', 'h', 'a', 'e'}:
        raise ValueError('橋梁參數僅接受 q、w、h、a、e。')
    q, w, h, a, e = [
        number(p.get(k), lo, hi, label)
        for k, lo, hi, label in (
            ('q', 1, 400, '線載重 (kN/m)'), ('w', 20, 50, '梁距 (m)'),
            ('h', 115, 195, '塔高 (m)'), ('a', .02, .12, '索截面積 (m²)'),
            ('e', -75, 75, '偏載率 (%)'),
        )
    ]
    nodes, bars = [], []

    def node(x, y, z, support='free'):
        nodes.append([x, y, z, support, 0, 0, 0])
        return len(nodes) - 1

    def bar(i, j, section, load=0):
        bars.append([i, j, section, load])

    # Paired bearings at ends. No vertical support below the deck at x = 0.
    sides = []
    stations = [37.5*j for j in range(-12, 1)] + [175*j/8 for j in range(1, 9)]
    for sign in (-1, 1):
        y = sign*w/2
        line = [
            node(x, y, 0, 'z' if i in (0, 20) else ('xy' if i == 12 else 'free'))
            for i, x in enumerate(stations)
        ]
        for i, j in zip(line, line[1:]):
            bar(i, j, 'deck', q*(1 + sign*e/100)/2)
        mast = [node(0, y*1.38, -32, 'base'), node(0, y*1.16, 0)]
        for k in range(1, 13):
            r = .35 + .65*k/12
            mast.append(node(0, y*(1.16 - .98*r), h*r))
        for i, j in zip(mast, mast[1:]):
            bar(i, j, 'tower')
        for k in range(1, 13):
            bar(line[12-k], mast[k+1], 'stay')
        for k in range(1, 9):
            bar(line[12+k], mast[round(k*1.5)+1], 'stay')
        sides.append((line, mast))
    for i, j in zip(sides[0][0], sides[1][0]):
        bar(i, j, 'rib')
    for k in (2, 13):
        bar(sides[0][1][k], sides[1][1][k], 'tower')
    sections = {key: values.copy() for key, values in SECTIONS.items()}
    sections['stay'][1] = a
    return dict(nodes=nodes, bars=bars, sections=sections)


def validate(m, draft=False):
    """Drafts may have isolated nodes or lack supports and loads, solves may not."""
    if not isinstance(m, dict):
        raise ValueError('缺少模型。')
    nodes, bars, sec = m.get('nodes'), m.get('bars'), m.get('sections')
    if set(m) - {'nodes', 'bars', 'sections'}:
        raise ValueError('模型只接受 nodes、bars、sections。請核對單位及欄位。')
    if type(nodes) != list or type(bars) != list:
        raise ValueError('請提供節點與構件清單。')
    if not (0 if draft else 2) <= len(nodes) <= 150 or not (0 if draft else 1) <= len(bars) <= 260:
        raise ValueError('需要 2–150 個節點與 1–260 個構件。')
    if not isinstance(sec, dict) or not sec or not sec.keys() <= SECTIONS.keys():
        raise ValueError('斷面庫空白或含不支援的斷面名稱。')
    for name, s in sec.items():
        if type(s) != list or len(s) != 7:
            raise ValueError(f'{name} 斷面須填 E、A、Iy、Iz、J、cy、cz。')
        number(s[0], .01, 500, f'{name} E (GPa)')
        number(s[1], 1e-6, 1e4, f'{name} A (m²)')
        for field, val in zip(('Iy', 'Iz', 'J', 'cy', 'cz'), s[2:]):
            lo, hi = (0, 0) if name in AXIAL else (1e-10, 1e7)
            number(val, lo, hi, f'{name} {field}')

    used, pairs, pts = set(), set(), set()
    for idx, row in enumerate(nodes, 1):
        if type(row) != list or len(row) != 7:
            raise ValueError(f'N{idx} 須提供 XYZ、支承及三向節點力。')
        if type(row[3]) != str or row[3] not in FIX:
            raise ValueError(f'N{idx} 請指定支承或明確選擇自由。')
        for axis, coord, load in zip('XYZ', row[:3], row[4:]):
            number(coord, -5000, 5000, f'N{idx} {axis} (m)')
            number(load, -1e6, 1e6, f'N{idx} F{axis} (kN)')
        xyz = tuple(row[:3])
        if xyz in pts:
            raise ValueError(f'N{idx} 節點座標重複。')
        pts.add(xyz)
    for idx, bar in enumerate(bars, 1):
        if type(bar) != list or len(bar) != 4:
            raise ValueError(f'M{idx} 須提供起點、終點、斷面與線載重。')
        i, j, key, q = bar
        if any(type(k) != int or not 0 <= k < len(nodes) for k in (i, j)):
            raise ValueError(f'M{idx} 節點不存在。')
        if type(key) != str or key not in sec:
            raise ValueError(f'M{idx} 斷面不存在。')
        if math.dist(nodes[i][:3], nodes[j][:3]) < .001:
            raise ValueError(f'M{idx} 構件長度須至少 1 mm。')
        pair = tuple(sorted((i, j)))
        if pair in pairs:
            raise ValueError(f'M{idx} 相同節點間有重複構件。')
        used.update(pair)
        pairs.add(pair)
        number(q, -1e5, 1e5, f'M{idx} 線載重 (kN/m)')
        if key in AXIAL and q:
            raise ValueError(f'M{idx} 軸桿與索不接受線載，請改用節點力。')
    if draft:
        return
    if len(used) != len(nodes):
        raise ValueError('有孤立節點，請連接或刪除。')
    if not any(n[3] != 'free' for n in nodes):
        raise ValueError('尚未設定支承。')
    if not any(any(n[4:]) for n in nodes) and not any(b[3] for b in bars):
        raise ValueError('尚未施加荷載。')


def subdivides(section, q):
    """Only loaded beams and general steel beams are mesh-refined."""
    return section not in AXIAL and (q != 0 or section == 'steel')


def element(d, section, link):
    """Return the local stiffness, global-to-local transform, and length."""
    length = np.linalg.norm(d)
    x = d/length
    ref = [0, 0, 1] if abs(x[2]) < .9999 else [0, 1, 0]
    y = np.cross(ref, x)
    y /= np.linalg.norm(y)
    T = np.kron(np.eye(4), np.array([x, y, np.cross(x, y)]))
    E, A, Iy, Iz, J, cy, cz = section
    E *= 1e6  # GPa to kN/m²
    k = np.zeros((12, 12))
    k[np.ix_([0, 6], [0, 6])] = E*A/length*np.array([[1, -1], [-1, 1]])
    if not link:
        # G = E / [2 (1 + nu)] with nu fixed to 0.30.
        k[np.ix_([3, 9], [3, 9])] = E*J/(2.6*length)*np.array([[1, -1], [-1, 1]])
        for ids, I, sign in (([1, 5, 7, 11], Iz, 1), ([2, 4, 8, 10], Iy, -1)):
            u, v = sign*6*length, length**2
            k[np.ix_(ids, ids)] = E*I/length**3*np.array([
                [12, u, -12, u], [u, 4*v, -u, 2*v],
                [-12, -u, 12, -u], [u, 2*v, -u, 4*v],
            ])
    return k, T, length


def _solve_spd(B, b):
    """Check scaled pivots and reuse the same Cholesky factor for both solves."""
    try:
        L = np.linalg.cholesky(B)
        if np.any(np.diag(L) < 1e-6):
            raise np.linalg.LinAlgError()
    except np.linalg.LinAlgError:
        raise ValueError('結構不穩定或剛度病態，請檢查支承與連接。') from None
    x = b.copy()
    for i in range(len(x)):
        x[i] = (x[i] - L[i, :i] @ x[:i])/L[i, i]
    for i in range(len(x)-1, -1, -1):
        x[i] /= L[i, i]
        x[:i] -= x[i]*L[i, :i]
    return x


def solve(m, n):
    """Solve one specified mesh. n counts subdivisions per refinable beam."""
    validate(m)
    if type(n) != int or not 1 <= n <= 64:
        raise ValueError('每支梁分段數須為 1 到 64 的整數。')
    pts = [r[:3] for r in m['nodes']]
    elems = []
    for parent, (i, j, key, q) in enumerate(m['bars']):
        count = n if subdivides(key, q) else 1
        last = i
        for u in range(1, count+1):
            end = j
            if u < count:
                end = len(pts)
                pts.append([a + (b-a)*u/count for a, b in zip(pts[i], pts[j])])
            elems.append((last, end, key, q, parent))
            last = end

    N = len(pts)
    if N > MAX_NODES:
        raise ValueError('細分後超過 540 節點，請減少構件數或細分層級。')
    P = np.array(pts, float)
    K = np.zeros((N*6, N*6))
    F = np.zeros(N*6)
    fixed = np.zeros(N*6, bool)
    rigid, data = set(), []
    for i, row in enumerate(m['nodes']):
        F[6*i:6*i+3] = row[4:]
        for j in FIX[row[3]]:
            fixed[6*i+j] = True

    # Cache only exact matching element vectors and sections in the same mesh.
    library = {}
    for i, j, key, q, parent in elems:
        section = m['sections'][key]
        link = key in AXIAL
        if not link:
            rigid.update((i, j))
        d = P[j] - P[i]
        typ = (key, *d)
        if typ not in library:
            k, T, length = element(d, section, link)
            library[typ] = (k, T, length, T.T @ k @ T)
        k, T, length, kg = library[typ]
        ix = np.array([6*i+r for r in range(6)] + [6*j+r for r in range(6)])
        # Global -Z line load, lumped at the two ends of each child.
        F[[i*6+2, j*6+2]] -= q*length/2
        data.append((ix, k, T, section, kg))

    # An axial-only joint has no rotational DOFs. Unrestrained translations
    # must still be checked by the factorisation, even if the load is axial.
    for i in set(range(N)) - rigid:
        fixed[6*i+3:6*i+6] = True
    free = ~fixed
    dofs = np.flatnonzero(free)
    U = np.zeros_like(F)
    ref = max(1e-12, np.linalg.norm(F, 1))
    arm = P - P[0]
    slack = set()
    for iteration in range(11):
        K.fill(0.)
        for (*_, parent), (ix, k, T, s, kg) in zip(elems, data):
            if parent not in slack:
                K[ix[:, None], ix] += kg
        B = K[dofs[:, None], dofs]
        scale = np.sqrt(np.maximum(np.diag(B), 1e-30))
        B /= scale[:, None]
        B /= scale
        U[free] = _solve_spd(B, F[free]/scale)/scale
        del B
        R = K @ U - F
        reactions = np.where(fixed, R, 0).reshape(-1, 6)
        loads = F.reshape(-1, 6)
        f = loads + reactions
        force = f[:, :3].sum(0)
        moment = np.sum(np.cross(arm, f[:, :3]) + f[:, 3:], axis=0)
        balance = max(
            np.linalg.norm(force),
            np.linalg.norm(moment)/max(1, np.ptp(P, axis=0).max()),
            np.max(np.abs(R[free]), initial=0),
        )/ref
        if not np.isfinite(balance) or balance > 1e-6:
            raise ValueError('平衡殘差過高，請檢查單位或支承。')
        # Re-evaluate all cables, including slack ones, using their trial force.
        # A truss bar remains active in both tension and compression.
        inactive = {
            parent for (_, _, key, _, parent), (ix, k, T, s, kg) in zip(elems, data)
            if key == 'stay' and (k @ (T @ U[ix]))[6] < 0.0
        }
        if inactive == slack:
            break
        slack = inactive
    else:
        raise ValueError('受拉索啟閉未收斂。')

    rows, links, signed = [], [], []
    sig, peak, truss = 0., 0., 0.
    worst = -1
    for (i, j, key, q, parent), (ix, k, T, s, kg) in zip(elems, data):
        end = k @ (T @ U[ix])
        if parent in slack:
            end[:] = 0.
        axial = float(end[6])
        signed.append(axial/s[1]/1000)
        # Outer-fibre bound at each beam end, not a von Mises field.
        stress = abs(axial/s[1])
        if key not in AXIAL:
            stress += max(
                abs(end[t+4])*s[6]/s[2] + abs(end[t+5])*s[5]/s[3]
                for t in (0, 6)
            )
        stress = float(stress/1000)
        if key == 'stay':
            links.append(axial)
        elif key == 'truss':
            truss = max(truss, stress)
        elif stress > sig:
            sig, worst = stress, parent
        peak = max(peak, stress)
        rows.append([i, j, key, parent, axial, stress, end.tolist()])
    mm = U.reshape(-1, 6)[:, :3]*1000
    mag = np.linalg.norm(mm, axis=1)
    return dict(
        n=n, points=pts, displ=mm.tolist(), rot=U.reshape(-1, 6)[:, 3:].tolist(),
        elements=rows, axialStress_MPa=signed, trussMPa=truss,
        reactions=reactions[:len(m['nodes'])].tolist(),
        load_kN=loads[:, :3].sum(0).tolist(),
        reaction_kN=reactions[:, :3].sum(0).tolist(),
        imbalance_kN=force.tolist(), imbalance_kNm=moment.tolist(),
        momentOrigin_m=pts[0],
        peakMM=float(mag.max()), at=int(mag.argmax()), beamMPa=sig, critical=worst,
        peakMPa=peak, linkMax=max(links, default=0), linkMin=min(links, default=0),
        slack=sorted(slack), iterations=iteration+1, neg=sum(t < 0 for t in links),
        residual=float(balance), loadZ=float(F[2::6].sum()),
        dofs=int(free.sum()), nodeCount=N, elementCount=len(rows),
    )
