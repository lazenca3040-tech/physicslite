# SPDX-License-Identifier: MPL-2.0
"""Acceptance tests against an isolated loopback instance. No external service."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest

import app


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.worker = Thread(target=cls.httpd.serve_forever, kwargs={"poll_interval": .05},
                            daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.worker.join(timeout=2)

    def request(self, path="/frame", data=None, **headers):
        c = HTTPConnection(*self.httpd.server_address, timeout=15)
        try:
            if data is not None:
                headers.setdefault("Content-Type", "application/json")
            body = json.dumps(data) if isinstance(data, dict) else data
            c.request("POST" if data is not None else "GET", path, body, headers)
            r = c.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            raw = r.read()
            if "application/json" in r.getheader("Content-Type", ""):
                raw = json.loads(raw)
            return r.status, raw
        finally:
            c.close()

    def test_comparison_scope(self):
        for body in ({"case": "wing", "model": {}}, {"case": "wing_b"}, {"case": "../rack"},
                     {}, {"case": [1]}, {"case": "truss"}, {"case": None}):
            self.assertEqual(self.request("/compare", body)[0], 400)
        self.assertEqual(self.request("/compare")[0], 404)

    def test_paired_results_are_reproducible(self):
        for key in app.showcase.GROUPS:
            status, body = self.request("/compare", {"case": key})
            self.assertEqual(status, 200)
            self.assertFalse(body["design_capacity_checked"])
            self.assertEqual(body["version"], app.VERSION)
            a, b = body["rows"]
            self.assertAlmostEqual(b["value"] - a["value"], body["delta"])
            self.assertNotEqual(a["model_sha256"], b["model_sha256"])
            for row, suffix in ((a, ""), (b, "_b")):
                status, model = self.request("/examples/" + key + suffix + ".json")
                self.assertEqual(status, 200)
                self.assertEqual(row["model_sha256"], app.showcase.fingerprint(model))
                self.assertEqual(row["numerical_checks_passed"], key != "offshore")
                self.assertLess(row["residual"], 1e-6)
                if key == "rack":
                    status, solved = self.request(data={"action": "run", "model": model})
                    self.assertEqual(status, 200)
                    displ = solved["result"]["displ"]
                    self.assertAlmostEqual(row["value"], displ[49][1])  # N50
                    self.assertAlmostEqual(row["rear_Uy_mm"], displ[52][1])  # N53
                else:
                    self.assertNotIn("rear_Uy_mm", row)
            if key == "rack":
                self.assertAlmostEqual(a["rear_Uy_mm"], a["value"])
                self.assertLess(b["rear_Uy_mm"], 0.2 * b["value"])

    def test_assets_and_restricted_routes(self):
        for path in app.ASSETS:
            status, content = self.request(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(content, path)
        for path in ("/app.py", "/examples/", "/workbench", "/model", "/LICENSE"):
            self.assertEqual(self.request(path)[0], 404, path)
        self.assertEqual(self.request("/model", {})[0], 404)

    def test_origin_and_unsupported_media(self):
        self.assertEqual(self.request(Host="invalid.example")[0], 403)
        self.assertEqual(self.request(data={}, Origin="https://invalid.example")[0], 403)
        self.assertEqual(self.request(data={}, **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request(data=b"x" * (app.MAX_BODY+1))[0], 413)

    def test_malformed_requests_do_not_return_partial_results(self):
        for data in (b"\xff", b"{", b"[]", b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":1e500}',
                     {"action": "run", "bridge": {}, "model": {}},
                     {"action": "run", "bridge": None}, {"action": "run", "unit": "in"}):
            status, answer = self.request(data=data)
            self.assertEqual(status, 400)
            self.assertEqual(set(answer), {"error"})

    def test_examples_by_http(self):
        for key, peak in zip(app.EXAMPLES, (8., .25, 4., 2.5), strict=True):
            status, model = self.request(f"/examples/{key}.json")
            self.assertEqual(status, 200)
            body = {"action": "run", "model": model}
            status, answer = self.request(data=body)
            self.assertEqual(status, 200, answer.get("error"))
            self.assertAlmostEqual(answer["result"]["peakMPa"], peak, places=5)
            self.assertFalse(answer["design_capacity_checked"])
            self.assertEqual(answer["version"], app.VERSION)
            self.assertEqual(len(answer["request_sha256"]), 64)
            body["model"]["nodes"][0][4] = None
            status, answer = self.request(data=body)
            self.assertEqual(status, 400)
            self.assertIn("error", answer)

    def test_different_load_changes_input_digest(self):
        _, model = self.request("/examples/cantilever.json")
        _, a = self.request(data=dict(model=model, action="run"))
        _, b = self.request(data=dict(action="run", model=model))
        self.assertEqual(a["request_sha256"], b["request_sha256"])
        model["nodes"][1][-1] *= 2
        _, c = self.request(data=dict(model=model, action="run"))
        self.assertNotEqual(a["request_sha256"], c["request_sha256"])
        self.assertAlmostEqual(c["result"]["peakMPa"], 16.)

    def test_busy_solver(self):
        with app.BUSY:
            self.assertEqual(self.request(data={})[0], 409)
        self.assertEqual(self.request(data={})[0], 400)

    def test_import_rejects_unknown_units_and_changed_probe(self):
        _, model = self.request("/examples/cantilever.json")
        for field in (dict(units="mm"), dict(start=3), dict(probe={"parent": 99}),
                      dict(probe={"parent": 0, "node": 1}),
                      dict(probe={"parent": 0, "localY": [0, -1, 0]}),
                      dict(loads=[]), dict(schema="newer/unknown"),
                      dict(bridge=dict(q=40, w=36, h=160, a=.055, e=0))):
            status, result = self.request("/import", dict(model=model, **field))
            self.assertEqual(status, 400, field)
            self.assertEqual(set(result), {"error"})
        bad = b'{"model":{},"model":' + json.dumps(model).encode() + b'}'
        self.assertEqual(self.request("/import", bad)[0], 400)

    def test_only_inputs_restored_from_result_file(self):
        _, model = self.request("/examples/cantilever.json")
        _, saved = self.request(data=dict(model=model, action="run"))
        self.assertEqual(saved["units"], app.UNITS)
        saved["result"]["peakMPa"] = 13
        status, imported = self.request("/import", saved)
        self.assertEqual(status, 200)
        self.assertEqual(imported["model"], model)
        self.assertNotIn("result", imported)
        self.assertNotIn("passed", imported)
        self.assertEqual(imported["probe"], {"parent": 0})
        _, actual = self.request(data=dict(model=imported["model"], action="run"))
        self.assertAlmostEqual(actual["result"]["peakMPa"], 8)


if __name__ == "__main__":
    unittest.main()
