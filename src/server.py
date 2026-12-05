"""Local review API. Bind to localhost; deploy behind authenticated TLS ingress."""
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .engine import InvalidCall, load_policy
from .store import Conflict


def build_server(store, host="127.0.0.1", port=8080):
    policy = load_policy()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def send(self, status, payload, content_type="application/json"):
            body = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                return self.send(200, Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8"), "text/html")
            if path == "/api/calls":
                return self.send(200, store.list())
            if path == "/api/summary":
                return self.send(200, store.summary())
            if path == "/api/integrity":
                return self.send(200, store.verify())
            if path == "/api/policy":
                return self.send(200, policy)
            if path == "/health":
                return self.send(200, {"status": "ok"})
            self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/audit":
                return self.send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2_000_000:
                    return self.send(413, {"error": "request must be between 1 and 2000000 bytes"})
                # Drain bounded bodies before rejection: closing a socket with unread
                # request bytes can reset it on Windows and hide the error response.
                body = self.rfile.read(length)
                if len(body) != length:
                    return self.send(400, {"error": "incomplete request body"})
                origin = self.headers.get("Origin")
                if origin and origin != "http://" + self.headers.get("Host", ""):
                    return self.send(403, {"error": "foreign origin rejected"})
                if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                    return self.send(415, {"error": "Content-Type must be application/json"})
                call = json.loads(body)
                result, created = store.ingest(call, policy)
                self.send(201 if created else 200, result)
            except Conflict as exc:
                self.send(409, {"error": str(exc)})
            except (InvalidCall, ValueError, UnicodeError, RecursionError) as exc:
                self.send(400, {"error": str(exc)})
            except sqlite3.OperationalError:
                self.send(503, {"error": "storage temporarily unavailable; retry with the same call_id"})
            except TimeoutError:
                self.send(408, {"error": "request body timed out"})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


def serve(store, host="127.0.0.1", port=8080):
    server = build_server(store, host, port)
    print(f"CallGuard dashboard: http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
