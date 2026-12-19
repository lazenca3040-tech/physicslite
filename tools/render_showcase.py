# SPDX-License-Identifier: MPL-2.0
"""Generate GitHub figures from the eight solved inputs, without plotting dependencies."""
import argparse
import math
import sys
from html import escape
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from showcase import GROUPS, pair_model
from bridge_api import respond

# Projection, monitored nodes, domain, measurement, load labels
style = {
    "wing": (-.51, .87, [65, 66], "WING BOX", "翼尖高差   ΔUz  ·  N66 − N65", "前梁分擔 75%", "前梁分擔 25%"),
    "offshore": (-.43, .19, [1, 6], "JACKET", "斜撐軸力   N1 → N6", "斜撐完整", "移除 N2 → N5"),
    "stadium": (.85, .43, [7], "GRANDSTAND", "中央簷口   Uz  ·  N7", "全棚向下", "中央局部上掀"),
    "rack": (1.06, .35, [50, 53], "SERVER RACK", "前側頂層   Uy  ·  N50", "原始框架", "背面加八支斜撐"),
}
palette = ["#4694e6", "#21dccd", "#c0eb85", "#ffc64d", "#ff7255"]
ink = "#0a1c30"
mint = "#63e8d4"
soft = "#b5cee4"


def shade(t):
    t = max(0., min(t, .999999)) * 4
    i = int(t)
    a, b = palette[i:i + 2]
    def channel(k):
        x, y = (int(c[k:k+2], 16) for c in (a, b))
        return round(x + (y - x) * (t - i))
    return '#' + ''.join(f'{channel(k):02x}' for k in (1, 3, 5))


def text(x, y, body, size=20, col="white", weight=500, align="start", track=0):
    return (f'<text x="{x}" y="{y}" fill="{col}" text-anchor="{align}" '
            f'font-weight="{weight}" font-size="{size}" letter-spacing="{track}">{escape(body)}</text>')


def start(w, h, title):
    stops = ''.join(f'<stop offset="{i/4}" stop-color="{c}"/>' for i, c in enumerate(palette))
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="Arial,Microsoft JhengHei,Noto Sans CJK TC,sans-serif" role="img">',
            '<!-- SPDX-License-Identifier: MPL-2.0 -->',
            f'<title>{escape(title)}</title>',
            f'<defs><linearGradient id="scale">{stops}</linearGradient>',
            '<pattern id="dots" patternUnits="userSpaceOnUse" width="24" height="24">'
            '<circle cx="1" cy="1" r="1" fill="#294057"/></pattern></defs>',
            f'<rect width="{w}" height="{h}" fill="{ink}"/>',
            f'<rect width="{w}" height="{h}" fill="url(#dots)"/>']


def frame(key, result, peak, x, y, w, h, mark=True):
    az, el, targets = style[key][:3]
    C, S, c, s = math.cos(az), math.sin(az), math.cos(el), math.sin(el)
    xyz = np.asarray(result["points"])
    coords = xyz @ np.array([[C, S, 0], [S*s, -C*s, -c], [S*c, -C*c, s]]).T
    xy = coords[:, :2]
    xy = (xy - .5*(xy.max(0)+xy.min(0))) * min(np.array([w, h])/np.ptp(xy, axis=0)) + [x+w/2, y+h/2]
    lines = ['<g stroke-linecap="round" stroke-linejoin="round">']
    for i, j, kind, parent, _, stress, *_ in sorted(
            result['elements'], key=lambda e: coords[e[0], 2] + coords[e[1], 2]):
        (a, b), (d, e) = xy[[i, j]]
        path = f'M{a:.1f},{b:.1f}L{d:.1f},{e:.1f}'
        width = 2.2 if kind in ('truss', 'stay') else 3.6
        if parent in result["slack"]:
            lines.append(f'<path d="{path}" stroke="#e2e5ea" stroke-width="2" stroke-dasharray="4 6"/>')
        else:
            lines += [f'<path d="{path}" stroke="{ink}" stroke-width="{width+1.8}"/>',
                      f'<path d="{path}" stroke="{shade(abs(stress)/peak)}" stroke-width="{width}"/>']
    if mark:
        for n in targets:
            a, b = xy[n-1]
            lines.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="6.3" fill="{ink}" stroke="white" stroke-width="3"/>')
    return lines + ['</g>']


def card(index, key, pair):
    _, _, _, domain, label, *states = style[key]
    case = GROUPS[key]
    high = max(r["peakMPa"] for m, r in pair)
    svg = start(1280, 532, case.QUESTION)
    svg += [text(40, 47, f'0{index}    /    {domain}', 21, mint, 700, track=2),
            text(1240, 47, label, 23, soft, 600, "end"),
            '<path d="M40 72H1240 M640 95V436 M40 462H1240" stroke="#30485e"/>']
    for i, (m, r) in enumerate(pair):
        offset = 626*i
        value = case.metric(m, r)
        val = f'{value:+.4f}' if key == 'rack' else f'{value:+.3f}'
        note = ''
        if key == 'stadium':
            note = f'  ·  鬆弛 {len(r["slack"])} 索'
        if key == 'rack':
            note = f'  ·  N53 {r["displ"][52][1]:+.4f} mm'
        svg += [text(offset+44, 118, 'AB'[i], 28, mint, 700),
                text(offset+84, 117, states[i], 23, 'white', 600),
                text(offset+607, 119, val + ' ' + case.UNIT, 33, 'white', 700, "end")]
        svg += frame(key, r, high, offset+60, 146, 532, 245)
        svg += [text(offset+324, 436, f'峰值 |σ|   {r["peakMPa"]:.3f} MPa'+note, 20, soft, 500, 'middle')]
    desc = '虛線為鬆弛索   ·   ' if key == "stadium" else ''
    svg += [text(42, 507, '|σ|   0', 19, soft, 600),
            '<rect x="111" y="493" width="202" height="12" rx="6" fill="url(#scale)"/>',
            text(330, 507, f'{high:.3f} MPa', 19, soft, 600),
            text(1238, 507, desc+'白圈為測點   ·   未變形幾何   ·   合成靜力模型', 19, soft, 500, 'end')]
    return svg + ['</svg>']


def cover(pair):
    svg = start(1280, 640, 'PhysicsLite Structural | Four experiments in load paths')
    svg += [text(56, 77, 'PHYSICSLITE     /     STRUCTURAL', 24, mint, 700, track=3),
            text(1220, 77, '3D   •   STATIC   •   MPL 2.0', 18, soft, 600, 'end', 2),
            '<path d="M56 111H1224 M56 525H1224" stroke="#395368"/>',
            text(54, 241, 'Follow the', 77, 'white', 700),
            text(54, 323, 'load path.', 77, mint, 700),
            text(60, 397, '四個領域，八組可重算模型', 31, 'white', 600),
            text(60, 446, '3D 梁   /   桁架   /   僅受拉索', 24, soft)]
    r = pair[1][1]
    svg += frame("wing", r, r['peakMPa'], 562, 162, 630, 313, False)
    svg += [text(56, 586, 'WING BOX   /   B', 19, 'white', 700, track=2),
            text(350, 586, 'Synthetic static model', 20, soft),
            text(791, 586, '|σ|   0', 19, soft, 600),
            '<rect x="860" y="572" width="205" height="12" rx="6" fill="url(#scale)"/>',
            text(1220, 586, f'{r["peakMPa"]:.3f} MPa', 20, 'white', 600, 'end')]
    return svg + ['</svg>']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New or empty directory')
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("Use a new or empty directory.")
    for index, key in enumerate(GROUPS, 1):
        models = [pair_model(key, flag) for flag in (False, True)]
        pair = [(m, respond(dict(action="run", model=m, start="auto"))["result"]) for m in models]
        assets = {key: card(index, key, pair)}
        if key == "wing":
            assets['cover'] = cover(pair)
        for name, lines in assets.items():
            (out / (name+'.svg')).write_bytes(('\n'.join(lines)+'\n').encode())


if __name__ == '__main__':
    main()
