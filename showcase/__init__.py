# SPDX-License-Identifier: MPL-2.0
"""Original paired static tests. All dimensions and loads are synthetic."""
from hashlib import sha256
import json
from pathlib import Path

from bridge_api import respond
from . import wing, offshore, stadium, rack

ROOT = Path(__file__).resolve().parent.parent
GROUPS = {"wing": wing, "offshore": offshore, "stadium": stadium, "rack": rack}
NAMES = tuple(key + suffix for key in GROUPS for suffix in ("", "_b"))


def fingerprint(m):
    return sha256(json.dumps(m, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def pair_model(key, variant):
    name = key + ("_b" if variant else "")
    data = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
    if data != GROUPS[key].build(variant):
        raise ValueError("算例檔與生成程式不一致，請核對套件或改以手動模式分析。")
    return data


def compare(key):
    """Always run both bundled models at default settings. Never accept file paths."""
    if not isinstance(key, str) or key not in GROUPS:
        raise ValueError("請選擇內建的比較題。")
    case = GROUPS[key]
    rows = []
    for i, label in enumerate((case.LABEL_A, case.LABEL_B)):
        m = pair_model(key, bool(i))
        out = respond({"action": "run", "model": m, "start": "auto"})
        r = out["result"]
        rows.append(dict(variant="AB"[i], label=label, model_sha256=fingerprint(m),
                         value=case.metric(m, r), peak_abs_MPa=r["peakMPa"], peak_mm=r["peakMM"],
                         slack_members=[j+1 for j in r["slack"]], residual=r["residual"],
                         force_residual_kN=r["imbalance_kN"], moment_residual_kNm=r["imbalance_kNm"],
                         probe=out["probe"], peak_pass=out["passed"], probe_pass=out["probePassed"],
                         numerical_checks_passed=out["numerical_checks_passed"],
                         history=out["history"]))
        if key == "rack":
            # Include the rear post N53 alongside N50, the primary control point.
            rows[-1]["rear_Uy_mm"] = float(r["displ"][52][1])
    return dict(case=key, question=case.QUESTION, metric=case.METRIC, unit=case.UNIT,
                rows=rows, delta=rows[1]["value"]-rows[0]["value"],
                design_capacity_checked=False, scope="Synthetic A/B comparison. Default mesh and first beam probe.")
