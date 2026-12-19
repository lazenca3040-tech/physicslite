# SPDX-License-Identifier: MPL-2.0
"""Build a portable catalog of bundled, synthetic frame calculations or audit it read-only."""
import argparse
import csv
from contextlib import closing
import io
import json
import math
import os
from pathlib import Path
import sqlite3

if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"

from app import EXAMPLES, ROOT, UNITS, VERSION
from bridge_api import DEMO_WARNING, respond
import showcase

DATA = ROOT / "data"
DB = "structural.sqlite3"
BRIDGE = dict(q=40, w=36, h=160, a=.055, e=0)
BASIC = {"cantilever": "懸臂梁", "axial": "斜向軸拉", "simply_supported": "均布載重簡支梁",
         "space_truss": "空間桁架"}
EXPORTS = ("cases", "sections")


def calculate():
    cases = []
    for name in (*EXAMPLES, *showcase.NAMES, "bridge"):
        key = name.removesuffix("_b")
        group = showcase.GROUPS.get(key)
        variant = ""
        label = ""
        source = f"examples/{name}.json"
        if group:
            b = name.endswith("_b")
            title, variant = group.TITLE, "B" if b else "A"
            label = group.LABEL_B if b else group.LABEL_A
            request = dict(model=showcase.pair_model(key, b))
        elif name == "bridge":
            title, source, label = "淡江大橋", "frame.py#bridge", DEMO_WARNING
            request = dict(bridge=BRIDGE)
        else:
            title = BASIC[name]
            request = dict(model=json.loads((ROOT / source).read_text(encoding="utf-8")))
        out = respond(dict(action="run", start="auto", **request))
        model, result = out["model"], out["result"]
        size = len(model["nodes"])
        cases.append(dict(
            case_id=name, title=title, variant=variant, label=label, source=source,
            question=group.QUESTION if group else None,
            metric=group.METRIC if group else "最大總位移",
            value=group.metric(model, result) if group else result["peakMM"],
            unit=group.UNIT if group else "mm",
            model_sha256=showcase.fingerprint(model),
            displ_mm=result["displ"][:size], reactions=result["reactions"],
            limit=out.get("limit"), **{k: out[k] for k in (
                "model", "bridge", "warning", "start", "probe", "history", "passed",
                "probePassed", "numerical_checks_passed", "design_capacity_checked")}))
    samples = json.loads((ROOT / "bridge_knn.json").read_text(encoding="utf-8"))
    return dict(schema="physicslite.catalog/1", version=VERSION, units=UNITS,
                scope="合成線彈性小位移靜力示範，未驗算承載力。",
                beam_nu=.30, cases=cases, sample_source="bridge_knn.json",
                sample_q_kN_m=40, sample_warning=DEMO_WARNING, mesh_samples=samples)


SCHEMA = """
CREATE TABLE metadata(version TEXT PRIMARY KEY, schema_id TEXT, scope TEXT, beam_nu REAL,
 sample_source TEXT, sample_q_kN_m REAL, sample_warning TEXT);
CREATE TABLE cases(case_id TEXT PRIMARY KEY, title TEXT, variant TEXT, label TEXT, source TEXT,
 model_sha256 TEXT, question TEXT, metric TEXT, value REAL, unit TEXT, start_n INTEGER,
 passed INTEGER, probe_passed INTEGER, numerical_checks_passed INTEGER,
 design_capacity_checked INTEGER CHECK(design_capacity_checked=0), stop_reason TEXT, warning TEXT);
CREATE TABLE bridge_inputs(case_id TEXT PRIMARY KEY REFERENCES cases,
 q_kN_m REAL, w_m REAL, h_m REAL, a_m2 REAL, e_pct REAL);
CREATE TABLE sections(case_id TEXT REFERENCES cases, section TEXT, E_GPa REAL, A_m2 REAL,
 Iy_m4 REAL, Iz_m4 REAL, J_m4 REAL, cy_m REAL, cz_m REAL, PRIMARY KEY(case_id,section));
CREATE TABLE nodes(case_id TEXT REFERENCES cases, node INTEGER, x_m REAL, y_m REAL,
 z_m REAL, support TEXT, fx_kN REAL, fy_kN REAL, fz_kN REAL, PRIMARY KEY(case_id,node));
CREATE TABLE bars(case_id TEXT REFERENCES cases, member INTEGER, i INTEGER, j INTEGER,
 section TEXT, q_kN_m REAL, PRIMARY KEY(case_id,member),
 FOREIGN KEY(case_id,i) REFERENCES nodes, FOREIGN KEY(case_id,j) REFERENCES nodes,
 FOREIGN KEY(case_id,section) REFERENCES sections);
CREATE TABLE probes(case_id TEXT PRIMARY KEY REFERENCES cases, member INTEGER, node INTEGER,
 yx REAL, yy REAL, yz REAL, convention TEXT, FOREIGN KEY(case_id,member) REFERENCES bars,
 FOREIGN KEY(case_id,node) REFERENCES nodes);
CREATE TABLE responses(case_id TEXT, node INTEGER, ux_mm REAL, uy_mm REAL, uz_mm REAL,
 rx_kN REAL, ry_kN REAL, rz_kN REAL, mx_kNm REAL, my_kNm REAL, mz_kNm REAL,
 PRIMARY KEY(case_id,node), FOREIGN KEY(case_id,node) REFERENCES nodes);
CREATE TABLE history(case_id TEXT REFERENCES cases, n INTEGER, node_count INTEGER,
 element_count INTEGER, peak_mm REAL, peak_MPa REAL, beam_MPa REAL, truss_MPa REAL,
 link_max_kN REAL, residual REAL, diff_pct REAL, my_kNm REAL, my_delta_kNm REAL,
 my_change_pct REAL, refined INTEGER, PRIMARY KEY(case_id,n));
CREATE TABLE balance(case_id TEXT, n INTEGER, axis TEXT, load_kN REAL, reaction_kN REAL,
 imbalance_kN REAL, imbalance_kNm REAL, PRIMARY KEY(case_id,n,axis),
 FOREIGN KEY(case_id,n) REFERENCES history);
CREATE TABLE slack(case_id TEXT, n INTEGER, member INTEGER, PRIMARY KEY(case_id,n,member),
 FOREIGN KEY(case_id,n) REFERENCES history, FOREIGN KEY(case_id,member) REFERENCES bars);
CREATE TABLE mesh_samples(w_m REAL,h_m REAL,a_m2 REAL,e_pct REAL,delta_ratio REAL,
 start_n INTEGER, PRIMARY KEY(w_m,h_m,a_m2,e_pct));
CREATE VIEW summary AS SELECT version, cases.*, n, node_count, element_count,
 peak_mm, peak_MPa, my_kNm, diff_pct, my_change_pct, residual
 FROM cases JOIN history USING(case_id) CROSS JOIN metadata
 WHERE n=(SELECT MAX(h.n) FROM history h WHERE h.case_id=cases.case_id);
"""


def populate(db, data):
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)

    def add(table, *fields):
        db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in fields)})", fields)

    add("metadata", *(data[k] for k in ("version", "schema", "scope", "beam_nu", "sample_source",
                                        "sample_q_kN_m", "sample_warning")))
    for c in data["cases"]:
        cid, m, p = c["case_id"], c["model"], c["probe"]
        add("cases", *(c[k] for k in (
            "case_id", "title", "variant", "label", "source", "model_sha256", "question",
            "metric", "value", "unit", "start", "passed", "probePassed",
            "numerical_checks_passed", "design_capacity_checked", "limit", "warning")))
        if c["bridge"]:
            add("bridge_inputs", cid, *(c["bridge"][k] for k in "qwhae"))
        for key, values in m["sections"].items():
            add("sections", cid, key, *values)
        for i, row in enumerate(m["nodes"]):
            add("nodes", cid, i, *row)
            add("responses", cid, i, *c["displ_mm"][i], *c["reactions"][i])
        for i, row in enumerate(m["bars"]):
            add("bars", cid, i, *row)
        if p:
            add("probes", cid, p["parent"], p["node"], *p["localY"], p["sign"])
        for step in c["history"]:
            n = step["n"]
            add("history", cid, n, *(step[k] for k in (
                "nodeCount", "elementCount", "peakMM", "peakMPa", "beamMPa", "trussMPa",
                "linkMax", "residual", "diff", "my_kNm", "myDelta_kNm", "myChangePct", "refined")))
            for i, axis in enumerate("XYZ"):
                add("balance", cid, n, axis, *(step[k][i] for k in (
                    "load_kN", "reaction_kN", "imbalance_kN", "imbalance_kNm")))
            for member in step["slack"]:
                add("slack", cid, n, member)
    for row in data["mesh_samples"]:
        add("mesh_samples", *row)
    db.commit()


def as_csv(db, name):
    sql = ("SELECT * FROM summary ORDER BY case_id" if name == "cases"
           else "SELECT * FROM sections ORDER BY case_id,section")
    cursor = db.execute(sql)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow([field[0] for field in cursor.description])
    writer.writerows(cursor)
    return stream.getvalue().encode("utf-8")


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("請指定新的空目錄，以免覆寫檔案。")
    data = calculate()
    with closing(sqlite3.connect(folder / DB)) as db:
        populate(db, data)
        for name in EXPORTS:
            (folder / (name + ".csv")).write_bytes(as_csv(db, name))
    (folder / "cases.json").write_bytes((json.dumps(
        data, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8"))


def compare(saved, fresh, key="catalog"):
    """BLAS round-off may differ across machines. Keep inputs and discrete states exact."""
    if type(saved) is type(fresh):
        if isinstance(fresh, dict) and saved.keys() == fresh.keys():
            for field in fresh:
                compare(saved[field], fresh[field], key + "." + field)
            return
        if isinstance(fresh, list) and len(saved) == len(fresh):
            for i, value in enumerate(fresh):
                compare(saved[i], value, f"{key}[{i}]")
            return
        if type(fresh) is float and any(k in key for k in (
                ".history[", ".reactions[", ".displ_mm[", ".value", ".localY[")):
            tol = 1e-4 if ".imbalance_kNm[" in key else 1e-7
            if math.isclose(saved, fresh, abs_tol=tol, rel_tol=1e-7):
                return
        elif fresh == saved:
            return
    raise ValueError(f"重算比對失敗 {key}")


def verify(folder=DATA):
    data = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
    compare(data, calculate())
    uri = (folder / DB).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, closing(sqlite3.connect(":memory:")) as ref:
        db.execute("PRAGMA trusted_schema=OFF")
        populate(ref, data)
        schema = "SELECT name,sql FROM sqlite_master ORDER BY name"
        tables = ref.execute(schema).fetchall()
        if db.execute(schema).fetchall() != tables:
            raise ValueError("SQLite schema")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
                "PRAGMA foreign_key_check").fetchall():
            raise ValueError("SQLite integrity")
        for name, sql in tables:
            if sql and sql.startswith("CREATE TABLE"):
                query = f"SELECT * FROM {name} ORDER BY rowid"
                if db.execute(query).fetchall() != ref.execute(query).fetchall():
                    raise ValueError("SQLite " + name)
        for name in EXPORTS:
            if (folder / (name + ".csv")).read_bytes() != as_csv(ref, name):
                raise ValueError(name + ".csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Build in a new or empty directory")
    args = parser.parse_args()
    if args.output:
        build(args.output)
    verify(args.output or DATA)
    print(f"OK {VERSION} | {len(BASIC)+len(showcase.NAMES)+1} cases | 81 mesh samples | JSON, SQLite, CSV")
