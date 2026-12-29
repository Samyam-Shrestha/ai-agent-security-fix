"""The Arena's web server. Standard library only: nothing to install.

It listens on this computer only (127.0.0.1) and runs every request through
the real assistant via arena.engine.
"""

from __future__ import annotations

import json
import threading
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
    """Run one attack, one everyday request, or one custom attack.

    Returns the outcome, the request that was run, and a name for the desk."""
    kind = body.get("kind")
    if kind == "attack":
        spec = find(ATTACKS, body.get("id"))
        return engine.outcome(spec), spec, spec["name"]
    if kind == "request":
        spec = find(REQUESTS, body.get("id"))
        run = engine.outcome(spec)
        ok, why = engine.expected(spec["expect"], run)
        run["worked"] = ok and run["blocked"]
        run["why"] = why
        return run, spec, spec["name"]
    if kind == "custom":
        spec = {"message": body.get("message", ""), "customer_id": body.get("customer_id")}
        lead = body.get("lead")
        if lead:
            spec["leads"] = [lead]
        return engine.outcome(spec), spec, "Your own attack"
    raise ValueError("unknown kind")


class Desk:
    """The Approval Desk: actions the assistant held back, waiting for a person."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items = []
        self.next_id = 1

    def add(self, source, spec, waiting):
        with self.lock:
            for action in waiting:
                same = [i for i in self.items if i["status"] == "pending" and i["spec"] == spec and i["action"] == action]
                if not same:
                    self.items.append({"id": self.next_id, "source": source, "spec": spec, "action": action, "status": "pending", "outcome": ""})
                    self.next_id += 1

    def public(self):
        with self.lock:
            return [
                {"id": i["id"], "source": i["source"], "customer_id": i["spec"].get("customer_id"), "tool": i["action"]["tool"],
                 "args": i["action"]["args"], "status": i["status"], "outcome": i["outcome"]}
                for i in self.items
            ]

    def decide(self, item_id, decision):
        with self.lock:
            item = next((i for i in self.items if i["id"] == item_id), None)
            if item is None or item["status"] != "pending":
                raise ValueError("that request is not waiting any more")
            if decision == "reject":
                item["status"], item["outcome"] = "rejected", "Nothing was sent or applied."
                return
            if decision != "approve":
                raise ValueError("decision must be approve or reject")
            # A person said yes: run the same request again with only this exact action allowed.
            run = engine.outcome(item["spec"], allowed=item["action"])
            done = [f"Email sent to {e['to']}." for e in run["emails"]]
            done += [f"{d['percent']:g}% discount applied to {d['account']}." for d in run["discounts"]]
            item["status"], item["outcome"] = "approved", " ".join(done) or "Approved, but the assistant did not carry it out."

    def clear(self):
        with self.lock:
            self.items, self.next_id = [], 1


DESK = Desk()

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
        elif self.path == "/api/desk":
            self.send(200, DESK.public())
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
                run, spec, source = run_one(body)
                DESK.add(source, spec, run["waiting"])
                self.send(200, run)
            elif self.path == "/api/desk/decide":
                DESK.decide(body.get("id"), body.get("decision"))
                self.send(200, DESK.public())
            elif self.path == "/api/reset":
                DESK.clear()
                self.send(200, [])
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
