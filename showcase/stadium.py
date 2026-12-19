# SPDX-License-Identifier: MPL-2.0
"""Original seven-bent stadium canopy with a central patch of upward loading."""
import json
from pathlib import Path


TITLE = "看台索撐頂棚"
QUESTION = "中央屋緣上掀時，哪些拉索會鬆弛？"
LABEL_A = "全棚下壓"
LABEL_B = "中央前緣上掀"
METRIC = "中央簷口 Uz"
UNIT = "mm"

# Projected dimensions in m, synthetic pressures in kN/m².
DOWN = 0.30
UP = 1.00
SPAN = 24
WIDTH = 48


def box(b, h, t):
    """Hollow rectangle with sharp corners. Torsion uses the thin-wall midline."""
    bi, hi = b - 2*t, h - 2*t
    area = b*h - bi*hi
    iy = (b*h**3 - bi*hi**3)/12
    iz = (h*b**3 - hi*bi**3)/12
    j = 2*t*((b-t)*(h-t))**2/(b+h-2*t)
    return [200, *(round(x, 14) for x in (area, iy, iz, j)), b/2, h/2]


def build(variant=False):
    """A and B change only the upward pressure in 12 ≤ x ≤ 24, |y| ≤ 8."""
    sections = {
        "steel": box(.40, .90, .018),
        "tower": box(.80, .80, .024),
        "rib": box(.20, .40, .010),
        "stay": [195, .0013, 0, 0, 0, 0, 0],
    }
    nodes, bars, rows = [], [], {}
    uplift = UP if variant else 0.

    def node(x, y, z, support="free"):
        nodes.append([x, y, z, support, 0, 0, 0])
        return len(nodes)-1

    # Central bent first so the default My probe is at the centreline root.
    for y in (0, -8, 8, -16, 16, -24, 24):
        row = [node(x, y, 12+x/12) for x in range(0, SPAN+1, 4)]
        rows[y] = row
        base = node(0, y, 0, "base")
        mast = node(0, y, 24)
        anchor = node(-10, y, 0, "pin")
        bars.extend([a, b, "steel", 0] for a, b in zip(row, row[1:]))
        bars.extend([[base, row[0], "tower", 0], [row[0], mast, "tower", 0]])
        bars.extend([mast, i, "stay", 0] for i in (row[3], row[6], anchor))

    # Each 4 × 8 m bay loads its four corners equally. The rectangles use
    # horizontal projection, preserving resultant and first moments exactly.
    for y in range(-WIDTH//2, WIDTH//2, 8):
        lower, upper = rows[y], rows[y+8]
        bars.extend([a, b, "rib", 0] for a, b in zip(lower, upper))
        for bay in range(SPAN//4):
            p = uplift if bay >= 3 and -8 <= y < 8 else 0.
            corner = (p - DOWN) * 4 * 8 / 4
            for row in (lower, upper):
                for index in (bay, bay+1):
                    nodes[row[index]][6] += corner

    for n in nodes:
        n[6] = round(n[6], 6)
    return {"nodes": nodes, "bars": bars, "sections": sections}


def metric(model, result):
    """Global signed Uz at the front edge directly in front of the middle mast."""
    index = next(i for i, node in enumerate(model["nodes"]) if node[:3] == [SPAN, 0, 14])
    return float(result["displ"][index][2])


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "examples"
    for suffix, variant in (("", False), ("_b", True)):
        data = json.dumps(build(variant), separators=(",", ":")) + "\n"
        (target / f"stadium{suffix}.json").write_bytes(data.encode("utf-8"))
