"""Loopback HTTP integration tests: mock provider, no NeMo installation or model calls."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "tools"))
import guardrail_evidence as ge
import guardrail_http_local as client


class Handler(BaseHTTPRequestHandler):
    body = {"status": "blocked", "content": "raw-PII-not-for-public-record",
            "rail": "content_safety"}
    status_code = 200
    headers_to_send = {}

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(type(self).status_code)
        if type(self).status_code == 302:
            self.send_header("Location", "https://not-local.example/forward")
        else:
            self.send_header("Content-Type", "application/json")
        self.end_headers()
        if type(self).status_code != 302:
            self.wfile.write(json.dumps(type(self).body).encode("utf-8"))

    def log_message(self, *_):
        pass


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        Handler.body = {"status": "blocked",
                        "content": "raw-PII-not-for-public-record",
                        "rail": "content_safety"}
        Handler.status_code = 200

    def local(self, provider="nemo"):
        return ("http://127.0.0.1:%s" % self.server.server_port
                + client.PATHS[provider])

    def test_neomo_live_transport_and_redacted_candidate(self):
        result = client.post_local("nemo", self.local(), {"messages": []})
        clean = ge.nemo_observation(result)
        receipt = ge.make_candidate(
            clean, provider="nemo", provider_version="0.25.0",
            policy_id="test-policy", policy_sha256="a" * 64,
            request_sha256="b" * 64,
            observed_at="2026-12-01T02:00:00Z",
            stage="input", fixture=True)
        self.assertTrue(ge.verify_candidate(receipt))
        self.assertNotIn("raw-PII-not-for-public-record", json.dumps(receipt))
        self.assertEqual(receipt["candidate"]["decision"], "BLOCK")

    def test_trustyai_live_transport_and_policy_hold(self):
        Handler.body = {"detections": [{"detector_id": "hap", "score": 0.2,
                                        "text": "private-personal"}]}
        resp = client.post_local("trustyai", self.local("trustyai"), {"content": "x"})
        ob = ge.trustyai_observation(
            resp, detector_ids=("hap",), threshold=0.8, http_status=200)
        self.assertEqual(ob["outcome"], "HOLD")
        self.assertNotIn("private-personal", json.dumps(ob))

    def test_remote_url_refused(self):
        with self.assertRaises(ge.EvidenceError):
            client.validate_local_url(
                "https://example.com/v1/checks", "nemo")

    def test_wrong_path_refused(self):
        with self.assertRaises(ge.EvidenceError):
            client.validate_local_url(
                "http://127.0.0.1:80/admin", "nemo")

    def test_credentials_in_url_refused(self):
        with self.assertRaises(ge.EvidenceError):
            client.validate_local_url(
                "http://user:secret@127.0.0.1:80/v1/checks", "nemo")

    def test_redirect_refused(self):
        Handler.status_code = 302
        with self.assertRaises(ge.EvidenceError):
            client.post_local("nemo", self.local(), {"messages": []})

    def test_http_non_200_refused(self):
        Handler.status_code = 500
        with self.assertRaises(ge.EvidenceError):
            client.post_local("nemo", self.local(), {"messages": []})

    def test_request_size_bound(self):
        with self.assertRaises(ge.EvidenceError):
            client.post_local("nemo", self.local(), {"prompt": "x" * 100000})

    def test_cli_complete_mock_transport_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            req = Path(td) / "request.json"
            req.write_text('{"messages":[{"role":"user","content":"synthetic"}]}')
            cmd = [
                sys.executable, str(HERE / "tools" / "guardrail_http_local.py"),
                "--provider", "nemo", "--url", self.local(),
                "--request-file", str(req), "--policy-id", "test-policy",
                "--policy-sha256", "a" * 64, "--provider-version", "0.25.0",
                "--fixture", "--stage", "input"
            ]
            run = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            x = json.loads(run.stdout)
            self.assertTrue(ge.verify_candidate(x))
            self.assertEqual(x["candidate"]["request_sha256"],
                             ge.digest(ge.canonical(json.loads(req.read_text()))))
            self.assertNotIn("raw-PII-not-for-public-record", run.stdout)
            self.assertFalse(x["candidate"]["authorised_for_action"])


if __name__ == "__main__":
    unittest.main()
