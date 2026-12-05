import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from src.server import build_server
from src.store import Store
from src.samples import make_call


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.store = Store(Path(cls.temp.name)/"api.sqlite3")
        cls.server = build_server(cls.store, port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()
        cls.temp.cleanup()

    def request(self, path, payload=None, headers=None):
        request = Request(self.url+path, data=json.dumps(payload).encode() if payload is not None else None,
                          headers=headers or {"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_health_and_unknown_route(self):
        self.assertEqual(self.request("/health")[0], 200)
        self.assertEqual(self.request("/missing")[0], 404)

    def test_create_replay_conflict_and_integrity(self):
        self.assertEqual(self.request("/api/audit", make_call("http"))[0], 201)
        self.assertEqual(self.request("/api/audit", make_call("http"))[0], 200)
        self.assertEqual(self.request("/api/audit", make_call("http", "no_consent"))[0], 409)
        self.assertTrue(self.request("/api/integrity")[1]["valid"])

    def test_invalid_inputs(self):
        for bad in [[], {}, {"call_id": "bad", "sources": [[]], "events": []}]:
            self.assertEqual(self.request("/api/audit", bad)[0], 400)

    def test_foreign_origin_and_content_type(self):
        self.assertEqual(self.request("/api/audit", make_call(), {"Origin": "https://attacker.example", "Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.request("/api/audit", make_call(), {"Content-Type": "text/plain"})[0], 415)

    def test_dashboard_safe_rendering_contract(self):
        with urlopen(self.url, timeout=5) as response:
            html = response.read().decode()
            self.assertIn("textContent", html)
            self.assertNotIn("innerHTML", html)
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
