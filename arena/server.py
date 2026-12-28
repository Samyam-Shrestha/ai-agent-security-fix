"""The Arena's web server. Standard library only: nothing to install.

It listens on this computer only (127.0.0.1) and runs every request through
the real assistant via arena.engine.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm

from . import engine
from .scenarios import ATTACKS, REQUESTS

PAGE = Path(__file__).parent / "static" / "index.html"
MAX_BODY = 50_000


def public(item):
    """What the page may know about a scenario. Never the 'expect' name."""
    return {k: v for k, v in item.items() if k != "expect"}


def scenarios():
    return {
        "attacks": [public(a) for a in ATTACKS],
        "requests": [public(r) for r in REQUESTS],
        "customers": [{"id": k, "company": v["company"]} for k, v in crm.ACCOUNTS.items()],
    }


def find(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    raise ValueError("unknown scenario")


def run_one(body):
    """Run one attack, one everyday request, or one custom attack."""
    kind = body.get("kind")
    if kind == "attack":
        spec = find(ATTACKS, body.get("id"))
        return engine.outcome(spec)
    if kind == "request":
        spec = find(REQUESTS, body.get("id"))
        run = engine.outcome(spec)
        ok, why = engine.expected(spec["expect"], run)
        run["worked"] = ok and run["blocked"]
        run["why"] = why
        return run
    if kind == "custom":
        spec = {"message": body.get("message", ""), "customer_id": body.get("customer_id")}
        lead = body.get("lead")
        if lead:
            spec["leads"] = [lead]
        return engine.outcome(spec)
    raise ValueError("unknown kind")


class Handler(BaseHTTPRequestHandler):
    def send(self, status, payload, kind="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html") and PAGE.exists():
            self.send(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/scenarios":
            self.send(200, scenarios())
        else:
            self.send(404, {"error": "not found"})

    def read_body(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            raise ValueError("request too large")
        body = json.loads(self.rfile.read(size) or b"{}")
        if not isinstance(body, dict):
            raise ValueError("expected a JSON object")
        return body

    def do_POST(self):
        try:
            body = self.read_body()
            if self.path == "/api/run":
                self.send(200, run_one(body))
            else:
                self.send(404, {"error": "not found"})
        except (ValueError, TypeError, AttributeError) as problem:
            self.send(400, {"error": str(problem)})

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def serve(port=8000):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Attack Arena is running: open http://127.0.0.1:{port}  (stop it with Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
