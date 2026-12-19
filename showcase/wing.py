# SPDX-License-Identifier: MPL-2.0
"""Synthetic tapered semi-wing. Regenerate with python -B -m showcase.wing."""
import json
from pathlib import Path

TITLE = "雙梁翼盒"
QUESTION = "總升力不變，作用線移到後梁，翼尖扭轉會反向嗎？"
LABEL_A = "前梁分擔 75%"
LABEL_B = "前梁分擔 25%"
METRIC = "翼尖後減前高差"
UNIT = "mm"

# Node order within each rib. X outboard, Y aft, Z upward.
FRONT, REAR, FRONT_LOWER, REAR_LOWER, SHOULDER, NOSE, CHIN, TAIL = range(8)
BAYS, STRIDE = 8, 8
TIP_FRONT, TIP_REAR = BAYS * STRIDE + FRONT, BAYS * STRIDE + REAR


def _tube(width, wall):
    """Square tube, all dimensions in m. Thin closed-wall torsion estimate."""
    inner = width - 2 * wall
    area = width**2 - inner**2
    inertia = (width**4 - inner**4) / 12
    torsion = wall * (width - wall)**3
    return [70, *(round(v, 14) for v in (area, inertia, inertia, torsion)),
            width / 2, width / 2]


def build(variant=False):
    """Only change the chordwise split of the nodal lift at each station."""
    share = .25 if variant else .75
    nodes, bars = [], []
    profile = ((-1, .22), (1, .22), (-1, -.22), (1, -.22),
               (-1.60, .16), (-1.85, 0), (-1.60, -.16), (2.55, 0))
    for station in range(BAYS+1):
        b = 1 - .075 * station
        lift = .2 * (9-station) if station else 0
        for j, (y, z) in enumerate(profile):
            fraction = {FRONT: share, REAR: 1-share}.get(j, 0)
            nodes.append([station, round(b*y, 7), round(b*z, 7),
                          'free' if station else 'base', 0, 0, round(lift*fraction, 7)])

    for bay in range(BAYS):
        a, b = bay*STRIDE, (bay+1)*STRIDE
        # Four longitudinal spar caps and two edge stringers.
        for k in (FRONT, REAR, FRONT_LOWER, REAR_LOWER):
            bars.append([a+k, b+k, 'steel', 0])
        for k in (NOSE, TAIL):
            bars.append([a+k, b+k, 'rib', 0])
        # Alternating shear braces in the spar webs and the upper/lower planes.
        for u, v in ((FRONT, FRONT_LOWER), (REAR, REAR_LOWER),
                     (FRONT, REAR), (FRONT_LOWER, REAR_LOWER)):
            if bay % 2:
                u, v = v, u
            bars.append([a+u, b+v, 'truss', 0])

    for station in range(BAYS+1):
        a = station * STRIDE
        outline = (FRONT, REAR, TAIL, REAR_LOWER, FRONT_LOWER, CHIN,
                   NOSE, SHOULDER, FRONT)
        for u, v in zip(outline, outline[1:]):
            bars.append([a+u, a+v, 'rib', 0])
        for u, v in ((FRONT, FRONT_LOWER), (REAR, REAR_LOWER)):
            bars.append([a+u, a+v, 'rib', 0])

    return dict(nodes=nodes, bars=bars, sections={
        'steel': _tube(.07, .005),
        'rib': _tube(.022, .002),
        'truss': [70, .00025, 0, 0, 0, 0, 0],
    })


def metric(model, result):
    """Relative vertical tip motion in mm. Positive when the rear cap rises more."""
    disp = result["displ"]
    return float(disp[TIP_REAR][2] - disp[TIP_FRONT][2])


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "examples"
    for suffix, variant in (("", False), ("_b", True)):
        text = json.dumps(build(variant), separators=(",", ":")) + "\n"
        (target / f"wing{suffix}.json").write_bytes(text.encode("utf-8"))
