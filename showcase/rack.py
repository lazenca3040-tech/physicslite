# SPDX-License-Identifier: MPL-2.0
"""Two synthetic equipment bays under the same lateral handling load."""

TITLE = "雙聯伺服器機架"
QUESTION = "背面加斜撐，前後排能減少一樣多的側移嗎？"
LABEL_A = "無背撐"
LABEL_B = "背面交叉撐"
METRIC = "前側頂層中柱 Uy"
UNIT = "mm"


def build(variant=False):
    """Generate the unbraced frame (A), or the same frame with eight braces (B)."""
    nodes, bars = [], []
    for level in range(9):
        z = level * .25
        # Front left to front right, then rear left to rear right.
        for x in (-.5, .5):
            for y in (-.7, 0., .7):
                fy = (.02 if y == 0 else .01) if level else 0.
                nodes.append([x, y, z, 'free' if level else 'base', 0., fy, 0.])
        if not level:
            continue
        top = level * 6
        for j in range(6):
            bars.append([top - 6 + j, top + j, 'steel', 0.])
        for j in range(3):
            bars.append([top + j, top + 3 + j, 'steel', 0.])
        for j in (0, 1, 3, 4):
            bars.append([top + j, top + j + 1, 'steel', 0.])

    # Idealized hollow square. Thin-wall J uses the median contour.
    b, t = .04, .0025
    a = b**2 - (b - 2*t)**2
    i = (b**4 - (b - 2*t)**4) / 12
    properties = (a, i, i, t*(b - t)**3)
    sections = {'steel': [200., *(round(d, 16) for d in properties), b/2, b/2]}
    if variant:
        sections['truss'] = [200., .00014, 0., 0., 0., 0., 0.]
        for level in (0, 4):
            for j in (0, 1):
                left = level*6 + 3 + j
                above = left + 4*6
                # Every X spans four rail pitches. No node at the crossing.
                bars.extend([[left, above + 1, 'truss', 0.],
                             [left + 1, above, 'truss', 0.]])
    return dict(nodes=nodes, bars=bars, sections=sections)


def metric(model, result):
    """Signed global Y displacement at the front mid-post, top level."""
    idx = next(i for i, node in enumerate(model['nodes']) if node[:3] == [-.5, 0., 2.])
    return float(result['displ'][idx][1])
