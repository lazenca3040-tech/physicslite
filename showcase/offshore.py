# SPDX-License-Identifier: MPL-2.0
"""Synthetic three-dimensional jacket and two-level equipment deck."""

TITLE = "海上能源導管架"
QUESTION = "拆掉一支斜撐，偏載會轉移到哪裡？"
LABEL_A = "完整 X 撐"
LABEL_B = "少一支底層斜撐"
METRIC = "N1–N6 斜撐軸力"
UNIT = "kN"


def build(variant=False):
    """Create the intact jacket or remove only the bottom N2–N5 brace."""
    nodes, bars = [], []

    def node(x, y, z, support="free", fx=0, fy=0, fz=0):
        nodes.append([x, y, z, support, fx, fy, fz])
        return len(nodes) - 1

    def bar(i, j):
        bars.append([i, j, "truss", 0])

    levels = []
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for k in range(5):
        a, b = 10 - 1.25*k, 9 - 1.25*k
        ring = [node(sx*a, sy*b, 7*k, "pin" if k == 0 else "free")
                for sx, sy in corners]
        if k:
            below = levels[-1]
            for i in range(4):
                j = (i+1) % 4
                bar(below[i], ring[i])
                bar(below[i], ring[j])
                bar(below[j], ring[i])
                bar(ring[i], ring[j])
            bar(ring[0], ring[2])
            bar(ring[1], ring[3])
        levels.append(ring)

    # The negative-Y edge carries the horizontal force. Both decks have
    # triangulated horizontal bays. X braces cross without a joint.
    decks = []
    for z in (31, 33):
        grid = [[node(x, y, z, fx=75 if z == 33 and y < 0 else 0,
                      fz=-100 if z == 33 else 0)
                 for x in (-9, 0, 9)] for y in (-7, 0, 7)]
        for r in range(3):
            for c in range(3):
                if r < 2:
                    bar(grid[r][c], grid[r+1][c])
                if c < 2:
                    bar(grid[r][c], grid[r][c+1])
                if r < 2 and c < 2:
                    bar(grid[r][c], grid[r+1][c+1])
                    bar(grid[r+1][c], grid[r][c+1])
        decks.append(grid)

    lower, upper = decks
    # Four legs fan out into the four bays beneath the equipment deck.
    for leg, (sx, sy) in zip(levels[-1], corners):
        for r in (1, 1+sy):
            for c in (1, 1+sx):
                bar(leg, lower[r][c])
    for r in range(3):
        for c in range(3):
            bar(lower[r][c], upper[r][c])
            if r < 2:
                bar(lower[r][c], upper[r+1][c])
                bar(lower[r+1][c], upper[r][c])
            if c < 2:
                bar(lower[r][c], upper[r][c+1])
                bar(lower[r][c+1], upper[r][c])

    if variant:
        bars.remove([1, 4, "truss", 0])
    return {"nodes": nodes, "bars": bars,
            "sections": {"truss": [200, 0.020, 0, 0, 0, 0, 0]}}


def metric(model, result):
    """Signed axial force in the same surviving brace, in kN (tension positive)."""
    index = next(i for i, b in enumerate(model["bars"]) if set(b[:2]) == {0, 5})
    return float(next(row[4] for row in result["elements"] if row[3] == index))

if __name__ == "__main__":
    from pathlib import Path
    import json

    target = Path(__file__).resolve().parents[1] / "examples"
    for suffix, variant in (("", False), ("_b", True)):
        data = json.dumps(build(variant), separators=(",", ":")) + "\n"
        (target / f"offshore{suffix}.json").write_bytes(data.encode("utf-8"))
