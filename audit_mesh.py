# SPDX-License-Identifier: MPL-2.0
"""Optional reproducibility audit of the 81 synthesized mesh recommendations."""
from itertools import product
import json
import os
import math

if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"

from frame import ROOT, bridge, solve


def recreate():
    for w, h, area, ecc in product((24, 36, 48), (120, 155, 190),
                                   (.025, .055, .105), (0, 35, 70)):
        m = bridge(dict(w=w, h=h, a=area, q=40, e=ecc))
        coarse, fine = solve(m, 1), solve(m, 2)
        delta = max(abs(coarse[k]/fine[k] - 1)
                    for k in ("peakMM", "beamMPa", "linkMax"))
        yield [w, h, area, ecc, delta, 2 if delta > .02 else 1]


def main():
    rows = json.loads((ROOT / 'bridge_knn.json').read_text(encoding="utf-8"))
    maxdiff = 0.
    for i, (old, new) in enumerate(zip(rows, recreate(), strict=True), 1):
        if old[:4] != new[:4] or old[5] != new[5] or not math.isclose(
                old[4], new[4], abs_tol=1e-7, rel_tol=0):
            raise ValueError(f"Mesh recommendation mismatch at row {i}: {old} vs {new}")
        maxdiff = max(maxdiff, abs(new[4]-old[4]))
    print(f"OK. Recomputed {len(rows)} synthetic rows. Max difference: {maxdiff:.4e}")


if __name__ == "__main__":
    main()
