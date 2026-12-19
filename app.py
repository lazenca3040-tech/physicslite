# SPDX-License-Identifier: MPL-2.0
"""PhysicsLite Structural. Local UI and strict JSON-only entry point."""
from __future__ import annotations

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
from threading import Lock
import webbrowser

from bridge_api import LEVELS, probe_info, respond
from frame import bridge
import showcase

ROOT = Path(__file__).resolve().parent
VERSION = "0.1.0-rc.2"
EXAMPLES = ("cantilever", "axial", "simply_supported", "space_truss")
ASSETS = {
    "/": ("frame.html", "text/html"),
    "/frame": ("frame.html", "text/html"),
    "/frame/": ("frame.html", "text/html"),
    "/frame.css": ("frame.css", "text/css"),
    "/frame.js": ("frame.js", "text/javascript"),
}
for name in EXAMPLES + showcase.NAMES:
    ASSETS[f"/examples/{name}.json"] = (f"examples/{name}.json", "application/json")

# Use one solver at a time, so several open browser tabs can't multiply
# the memory footprint of the dense stiffness matrix.
BUSY = Lock()
MAX_BODY = 256 * 1024
MAX_FILE = 2_100_000
SCHEMA = "physicslite.structural/v1"
UNITS = dict(position="m", force="kN", line_load="kN/m", modulus="GPa",
             section_area="m2", inertia="m4", offset="m")


def finite_number(text):
    x = float(text)
    if not math.isfinite(x):
        raise ValueError("請輸入有限數值。")
    return x


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("JSON 有重複欄位，請逐一確認。")
        obj[key] = value
    return obj


def parse_document(raw):
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=finite_number, parse_float=finite_number)


def read_model(raw):
    """Validate the whole envelope, keeping only inputs. Never restore a saved result."""
    item = parse_document(raw)
    if type(item) is not dict:
        raise ValueError("模型須為 JSON 物件。")
    if "model" not in item:
        item = {"model": item}
    keys = {"model", "bridge", "warning", "probe", "start", "schema", "units", "version"}
    if "result" in item:
        keys.update(("result", "plan", "history", "passed", "probePassed", "limit",
                     "numerical_checks_passed", "design_capacity_checked", "scope",
                     "request_sha256"))
    if set(item) - keys:
        raise ValueError("模型外層包含未支援的欄位，請核對載重與單位。")
    if item.get("schema", SCHEMA) != SCHEMA or item.get("units", UNITS) != UNITS:
        raise ValueError("模型版本或單位不相容。請先換成 m、kN、GPa，並核對截面單位。")
    m = item["model"]
    respond(dict(action="check", model=m))
    params = item.get("bridge")
    if params is not None:
        expected = bridge(params)
        if (expected["nodes"] != m["nodes"] or expected["bars"] != m["bars"] or
                any(expected["sections"][k] != v for k, v in m["sections"].items())):
            raise ValueError("橋梁參數與模型不一致。請確認是否要以手動模型匯入。")
    start = item.get("start", "auto")
    if start != "auto" and (type(start) != int or start not in LEVELS):
        raise ValueError("原檔起始分段無效，請核對後再載入。")
    probe = item.get("probe")
    if probe is not None:
        if (type(probe) is not dict or "parent" not in probe
                or set(probe) - {"parent", "node", "xyz_m", "localY", "sign"}):
            raise ValueError("原檔的彎矩測點格式無效。")
        current = probe_info(m, {"probe": probe["parent"]}, False)
        if any(k in probe and probe[k] != current[k] for k in ("node", "xyz_m")):
            raise ValueError("原檔測點與目前梁端位置不一致。")
        if "localY" in probe:
            y = probe["localY"]
            if (type(y) is not list or len(y) != 3 or any(
                    type(v) not in (float, int) or not math.isclose(v, ref, abs_tol=1e-10)
                    for v, ref in zip(y, current["localY"]))):
                raise ValueError("原檔的測點方向已改變。")
        probe = {"parent": current["parent"]}
    clean = dict(model=m, bridge=params, start=start, probe=probe,
                 warning=item.get("warning") if isinstance(item.get("warning"), str) else "")
    return json.dumps(clean, ensure_ascii=True, allow_nan=False).encode()


def run_request(raw):
    p = parse_document(raw)
    result = respond(p)
    # Semantic digest is independent of member key order or JSON indentation.
    normalized = json.dumps(p, sort_keys=True, ensure_ascii=True,
                            separators=(",", ":"), allow_nan=False)
    result.update(version=VERSION, schema=SCHEMA, units=UNITS,
                  request_sha256=sha256(normalized.encode()).hexdigest(),
                  design_capacity_checked=False)
    return json.dumps(result, ensure_ascii=False, allow_nan=False).encode()


class Handler(BaseHTTPRequestHandler):
    server_version = "PhysicsLiteStructural/" + VERSION
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def log_message(self, *args):
        # Do not persist request bodies, local paths, or model data.
        pass

    def origin_ok(self):
        host = self.headers.get("Host")
        return (
            len(self.headers.get_all("Host", [])) == 1
            and host in (f"127.0.0.1:{self.server.server_port}",
                         f"localhost:{self.server.server_port}")
            and len(self.headers.get_all("Origin", [])) <= 1
            and self.headers.get("Origin") in (None, "http://" + host)
            and self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin")
        )

    def send(self, status, body=b"", typ="application/json"):
        self.close_connection = True
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", typ + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "connect-src 'self'; img-src 'self' data: blob:; "
                         "frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def reject(self, code, message):
        self.send(code, json.dumps({"error": message}, ensure_ascii=False).encode())
        # Drain bounded, unconsumed POST bytes to avoid connection resets on Windows.
        if getattr(self, "consumed", False):
            return
        size = self.headers.get("Content-Length", "")
        if size.isascii() and size.isdigit() and len(size) <= 8:
            self.connection.settimeout(.25)
            try:
                self.rfile.read(min(int(size), MAX_BODY + 1))
            except OSError:
                pass

    def do_GET(self):
        if not self.origin_ok():
            return self.reject(403, "只接受同來源的本機連線。")
        if self.headers.get("Transfer-Encoding") or self.headers.get_all("Content-Length", []) not in ([], ["0"]):
            return self.reject(400, "讀取網頁不需要附加資料。")
        if self.path == "/favicon.ico":
            return self.send(204)
        if self.path not in ASSETS:
            return self.reject(404, "沒有這項資源。")
        filename, mime = ASSETS[self.path]
        try:
            content = (ROOT / filename).read_bytes()
        except OSError:
            return self.reject(500, "缺少檔案，請完整解壓後執行 Verify.cmd。")
        self.send(200, content, mime)

    def do_POST(self):
        if not self.origin_ok():
            return self.reject(403, "只接受同來源的本機連線。")
        if self.path not in ("/frame", "/import", "/compare"):
            return self.reject(404, "沒有這項工具。")
        if (self.headers.get_content_type() != "application/json"
                or len(self.headers.get_all("Content-Type", [])) != 1
                or self.headers.get("Transfer-Encoding") is not None):
            return self.reject(415, "請使用 UTF-8 JSON。")
        ns = self.headers.get_all("Content-Length", [])
        limit = MAX_FILE if self.path == "/import" else MAX_BODY
        if (len(ns) != 1 or len(ns[0]) > 8 or not ns[0].isascii()
                or not ns[0].isdigit() or not 0 < int(ns[0]) <= limit):
            return self.reject(413, f"需要完整輸入，大小上限 {limit} bytes。")
        raw = self.rfile.read(int(ns[0]))
        self.consumed = True
        if len(raw) != int(ns[0]):
            return self.reject(400, "資料傳輸不完整。")
        if not BUSY.acquire(blocking=False):
            return self.reject(409, "另一項分析正在執行，待完成後請再試。")
        try:
            if self.path == "/compare":
                query = parse_document(raw)
                if type(query) is not dict or set(query) != {"case"}:
                    raise ValueError("比較限定指定的原始 A、B 算例。")
                pair = showcase.compare(query["case"])
                data = json.dumps(dict(pair, version=VERSION), ensure_ascii=False, allow_nan=False).encode()
            else:
                data = read_model(raw) if self.path == "/import" else run_request(raw)
        except (UnicodeError, json.JSONDecodeError, RecursionError, OverflowError, TypeError, KeyError, IndexError):
            return self.reject(400, "模型格式、欄位、單位或數值範圍錯誤。")
        except ValueError as error:
            return self.reject(400, str(error))
        except Exception:
            return self.reject(500, "分析中止，請核對模型並執行 Verify.cmd。")
        finally:
            BUSY.release()
        self.send(200, data)


def serve():
    args = argparse.ArgumentParser(description="PhysicsLite Structural " + VERSION)
    args.add_argument("--no-browser", action="store_true")
    opts = args.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/frame"
        print(f"PhysicsLite Structural {VERSION}  |  CPU  |  Ctrl+C to stop\n{url}", flush=True)
        if not opts.no_browser:
            try:
                webbrowser.open(url)
            except (OSError, webbrowser.Error):
                print("Open the URL above in your browser.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    serve()
