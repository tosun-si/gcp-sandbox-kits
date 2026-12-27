"""Fake GCE metadata server for the sandbox: serves only the placeholder token, never a real one."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PLACEHOLDER = os.environ["GSK_PLACEHOLDER"]
PROJECT = os.environ["GSK_PROJECT"]
EMAIL = os.environ.get("GSK_SA_EMAIL", "sandbox@invalid")
HOST, _, PORT = os.environ.get("GSK_LISTEN", "127.0.0.1:8099").rpartition(":")
PREFIX = "/computeMetadata/v1"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = self.path.split("?")[0].rstrip("/")
        # google-auth reads the account email from .../default, then asks .../<email>/token: same account.
        path = path.replace(f"/service-accounts/{EMAIL}", "/service-accounts/default")
        routes = {
            "": "ok",
            PREFIX: "ok",
            f"{PREFIX}/project/project-id": PROJECT,
            f"{PREFIX}/instance/service-accounts/default/email": EMAIL,
            f"{PREFIX}/instance/service-accounts/default/token": json.dumps(
                {"access_token": PLACEHOLDER, "expires_in": 3600, "token_type": "Bearer"}
            ),
            f"{PREFIX}/instance/service-accounts/default/scopes": "https://www.googleapis.com/auth/cloud-platform",
        }
        if path.endswith("/instance/service-accounts/default") or path.endswith("/instance/service-accounts"):
            body = json.dumps(
                {"email": EMAIL, "scopes": ["https://www.googleapis.com/auth/cloud-platform"], "aliases": ["default"]}
            )
        elif path in routes:
            body = routes[path]
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Metadata-Flavor", "Google")
        self.send_header("Content-Type", "application/json" if body.startswith("{") else "text/plain")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, fmt: str, *args: object) -> None:
        print("metadata:", self.path, flush=True)


ThreadingHTTPServer((HOST, int(PORT)), Handler).serve_forever()
