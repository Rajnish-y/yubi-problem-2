import json
import sys
import threading
import unittest
from pathlib import Path
from http.client import HTTPConnection
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.cli import sample_valuation, valuation_from_mapping
from valusure.web import MAX_REQUEST_BYTES, create_server
SAMPLE = ROOT / "data" / "sample" / "valuation_case.json"
CONFIG = ROOT / "configs" / "default.json"


class ReviewerWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request_json(self, method, path, body=None, content_type="application/json"):
        data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={} if content_type is None else {"Content-Type": content_type},
        )
        with urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())

    def request_error(self, method, path, body=None, content_type="application/json"):
        data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={} if content_type is None else {"Content-Type": content_type},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        return caught.exception.code, json.loads(caught.exception.read())

    def test_server_binds_only_to_ipv4_loopback(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_sample_endpoint_exactly_matches_existing_engine_output(self):
        status, output = self.request_json("GET", "/api/v1/sample")
        expected = sample_valuation(SAMPLE, CONFIG)
        self.assertEqual(status, 200)
        self.assertEqual(output, expected)
        self.assertEqual(output["status"], "LOW_DATA_SUPPORT")

    def test_benchmark_endpoint_matches_committed_report(self):
        with urlopen(self.base_url + "/api/v1/benchmark", timeout=5) as response:
            actual = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "application/json")
            self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
        expected = json.loads((ROOT / "reports" / "benchmark.json").read_text(encoding="utf-8"))
        self.assertEqual(actual, expected)
        self.assertEqual(actual["data_origin"], "synthetic only")
    def test_valid_uploaded_case_matches_python_engine_and_is_user_supplied(self):
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        status, output = self.request_json("POST", "/api/v1/valuations", raw)
        expected = valuation_from_mapping(raw, CONFIG)
        self.assertEqual(status, 200)
        self.assertEqual(output, expected)
        self.assertEqual(output["input_metadata"]["data_origin"], "user supplied")

    def test_no_compatible_peers_returns_not_estimable(self):
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        raw["comparables"] = []
        status, output = self.request_json("POST", "/api/v1/valuations", raw)
        self.assertEqual(status, 200)
        self.assertEqual(output["status"], "NOT_ESTIMABLE")
        self.assertIsNone(output["estimated_clean_price"])
        self.assertIsNone(output["prediction_interval"])

    def test_malformed_json_has_readable_400_response(self):
        status, payload = self.request_error("POST", "/api/v1/valuations", b"{", "application/json")
        self.assertEqual(status, 400)
        self.assertIn("error", payload)

    def test_invalid_schema_has_readable_400_response(self):
        status, payload = self.request_error(
            "POST", "/api/v1/valuations", {"schema_version": 1}, "application/json"
        )
        self.assertEqual(status, 400)
        self.assertIn("bond", payload["error"])

    def test_non_json_request_is_rejected(self):
        status, payload = self.request_error("POST", "/api/v1/valuations", b"{}", "text/plain")
        self.assertEqual(status, 415)
        self.assertIn("application/json", payload["error"])

    def test_request_over_limit_is_rejected_before_reading_body(self):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        connection.putrequest("POST", "/api/v1/valuations")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(MAX_REQUEST_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        payload = json.loads(response.read())
        connection.close()
        self.assertEqual(response.status, 413)
        self.assertIn("2 MiB", payload["error"])
    def test_invalid_utf8_upload_is_rejected(self):
        status, payload = self.request_error(
            "POST", "/api/v1/valuations", b"\xff", "application/json"
        )
        self.assertEqual(status, 400)
        self.assertIn("UTF-8 JSON", payload["error"])
    def test_non_standard_nan_json_is_rejected(self):
        status, payload = self.request_error(
            "POST", "/api/v1/valuations", b'{"schema_version":NaN}', "application/json"
        )
        self.assertEqual(status, 400)
        self.assertIn("JSON", payload["error"])

    def test_invalid_metadata_type_is_rejected(self):
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        raw["sample_note"] = 14
        status, payload = self.request_error("POST", "/api/v1/valuations", raw)
        self.assertEqual(status, 400)
        self.assertIn("sample_note", payload["error"])
    def test_analyst_workspace_exposes_functional_sections_and_local_only_assets(self):
        html = urlopen(self.base_url + "/", timeout=5).read().decode("utf-8")
        script = urlopen(self.base_url + "/app.js", timeout=5).read().decode("utf-8")
        stylesheet = urlopen(self.base_url + "/app.css", timeout=5).read().decode("utf-8")
        for section_id in ("workspace", "methodology", "benchmarks", "system-info"):
            self.assertIn(f'id="{section_id}"', html)
            self.assertIn(f'href="#{section_id}"', html)
        for control_id in ("run-sample", "case-file", "dropzone", "peer-filter", "sort-peers", "copy-output"):
            self.assertIn(f'id="{control_id}"', html)
        self.assertIn("/api/v1/benchmark", script)
        self.assertIn("LOW_DATA_SUPPORT", script)
        self.assertIn("NOT_ESTIMABLE", script)
        self.assertNotRegex(html + script + stylesheet, r"https?://")
        self.assertNotIn("localStorage", script)
        self.assertNotIn("sessionStorage", script)
    def test_ui_serves_local_assets_without_cross_origin_access(self):
        with urlopen(self.base_url + "/", timeout=5) as response:
            html = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
        self.assertIn('accept=".json,application/json"', html)
        self.assertIn("synthetic", html.lower())
        script = urlopen(self.base_url + "/app.js", timeout=5).read().decode("utf-8")
        self.assertIn("LOW_DATA_SUPPORT", script)
        self.assertIn("NOT_ESTIMABLE", script)
        self.assertNotRegex(script, r"https?://")


if __name__ == "__main__":
    unittest.main()