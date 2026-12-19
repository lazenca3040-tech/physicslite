# SPDX-License-Identifier: MPL-2.0
"""Exercise the released database with the solver and independent SQL checks."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import catalog


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((catalog.DATA / "cases.json").read_text(encoding="utf-8"))

    def test_read_only_recalculation(self):
        catalog.verify()

    def test_relations(self):
        uri = (catalog.DATA / catalog.DB).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            rows = db.execute
            self.assertEqual(rows("SELECT count(*) FROM summary").fetchone(), (13,))
            self.assertEqual(rows("SELECT count(*) FROM mesh_samples").fetchone(), (81,))
            self.assertFalse(rows("""SELECT * FROM mesh_samples WHERE
                start_n <> CASE WHEN delta_ratio > 0.02 THEN 2 ELSE 1 END""").fetchall())
            self.assertFalse(rows("""SELECT * FROM probes JOIN bars USING(case_id,member)
                WHERE node <> i OR section IN ('stay','truss')""").fetchall())
            self.assertFalse(rows("""SELECT * FROM balance
                WHERE abs(load_kN+reaction_kN-imbalance_kN) > 1e-6""").fetchall())
            self.assertEqual(rows("""SELECT member,node,warning FROM summary JOIN probes USING(case_id)
                WHERE case_id='bridge'""").fetchone(), (2, 2, catalog.DEMO_WARNING))
            self.assertAlmostEqual(rows("""SELECT my_kNm FROM summary
                WHERE case_id='cantilever'""").fetchone()[0], -40)
            self.assertEqual(rows("SELECT sum(design_capacity_checked) FROM cases").fetchone(), (0,))
            for c in self.data["cases"]:
                cid = c["case_id"]
                with self.subTest(case=cid):
                    m = c["model"]
                    self.assertEqual(catalog.showcase.fingerprint(m), c["model_sha256"])
                    nodes = rows("""SELECT x_m,y_m,z_m,support,fx_kN,fy_kN,fz_kN
                        FROM nodes WHERE case_id=? ORDER BY node""", (cid,))
                    self.assertEqual(list(map(list, nodes)), m["nodes"])
                    bars = rows("""SELECT i,j,section,q_kN_m FROM bars
                        WHERE case_id=? ORDER BY member""", (cid,))
                    self.assertEqual(list(map(list, bars)), m["bars"])
                    sections = rows("""SELECT * FROM sections WHERE case_id=?""", (cid,))
                    self.assertEqual({s[1]: list(s[2:]) for s in sections}, m["sections"])
                    self.assertEqual(rows("SELECT count(*) FROM responses WHERE case_id=?",
                                          (cid,)).fetchone()[0], len(m["nodes"]))

    def test_reject_corruption_and_existing_output(self):
        with TemporaryDirectory() as tmp, patch.object(catalog, "calculate", return_value=self.data):
            directory = Path(tmp)
            for file in (catalog.DB, "cases.csv", "sections.csv", "cases.json"):
                shutil.copyfile(catalog.DATA / file, directory / file)
            with self.assertRaises(ValueError):
                catalog.build(directory)
            with closing(sqlite3.connect(directory / catalog.DB)) as db:
                db.execute("UPDATE history SET my_kNm=40 WHERE case_id='cantilever'")
                db.commit()
            with self.assertRaisesRegex(ValueError, "SQLite history"):
                catalog.verify(directory)
            shutil.copyfile(catalog.DATA / catalog.DB, directory / catalog.DB)
            (directory / "sections.csv").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "sections.csv"):
                catalog.verify(directory)
            copy = json.loads(json.dumps(self.data))
            copy["cases"][0]["model"]["nodes"][0][0] += 1
            (directory / "cases.json").write_text(json.dumps(copy), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "model.nodes"):
                catalog.verify(directory)


if __name__ == "__main__":
    unittest.main()
