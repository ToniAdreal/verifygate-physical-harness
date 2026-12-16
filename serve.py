"""Minimal stdlib HTTP server exposing POST /solve for the harness.

Request JSON: a task object (task_id, prompt, expected_unit, bounds).
Response JSON: the verdict object from harness.solve_task.
Run: python3 serve.py [port]   (default 8765)
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(__file__))
from harness import solve_task  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/solve":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            task = json.loads(self.rfile.read(length) or b"{}")
            result = solve_task(task)
            body = json.dumps(result).encode()
            self.send_response(200)
        except Exception as exc:  # malformed task -> structured 400
            body = json.dumps({"error": str(exc)}).encode()
            self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
