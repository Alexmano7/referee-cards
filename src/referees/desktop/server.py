"""The app's local web server: the page, its tables and the update controls.

It listens on 127.0.0.1 only (nothing outside this PC can reach it). Tables and the update
controls also need a random per-start token in a request header: other web pages open in a
browser can't send that header to it, so they can't read the data or start an update.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from referees.config import PROJECT_ROOT
from referees.desktop.icon import ICON_FILE
from referees.desktop.update import TABLES_DIR, Updater

HERE = Path(__file__).resolve().parent
PAGE_FILE = PROJECT_ROOT / "dashboard" / "index.html"
# d3 (the chart library the page uses), the version the claude.ai dashboard loads.
D3_URL = "https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"
D3_LOCAL = HERE / "vendor" / "d3.v7.9.0.min.js"
TABLE_NAME = re.compile(r"^[a-z0-9_]+$")


def compose_page(token: str, page_file: Path = PAGE_FILE) -> str:
    """The dashboard page wrapped in the app shell (tokens, d3, runtime, status panel)."""
    page = page_file.read_text(encoding="utf-8").replace(
        '<meta name="dash-one-writer">', ""
    )
    d3 = "/d3.js" if D3_LOCAL.exists() else D3_URL
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Referee cards</title>
<link rel="stylesheet" href="/shell.css">
<script>window.__RC_TOKEN = {json.dumps(token)};</script>
<script src="{d3}"></script>
<script src="/runtime.js"></script>
<script src="/shell.js"></script>
</head>
<body>
<div id="dash-root">
{page}
</div>
<aside id="rcapp-status" data-state="ok" aria-live="polite" aria-label="Data status">
  <span class="rcapp-dot" aria-hidden="true"></span>
  <span id="rcapp-when">Loading…</span>
  <button id="rcapp-update" type="button">Update now</button>
  <button id="rcapp-hide" type="button" aria-label="Show or hide details" title="Show or hide details">⤡</button>
  <span id="rcapp-line" hidden></span>
  <span id="rcapp-errors" hidden></span>
</aside>
</body>
</html>
"""


def load_tables(tables_dir: Path = TABLES_DIR) -> dict[str, list]:
    out = {}
    for f in sorted(tables_dir.glob("*.json")):
        if TABLE_NAME.match(f.stem):
            try:
                out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue  # half-written or broken: the page shows that table as missing
    return out


class AppServer:
    def __init__(
        self,
        updater: Updater | None = None,
        tables_dir: Path = TABLES_DIR,
        page_file: Path = PAGE_FILE,
    ):
        self.token = secrets.token_urlsafe(24)
        self.updater = updater or Updater(tables_dir=tables_dir)
        self.tables_dir = tables_dir
        self.page_file = page_file
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.httpd.daemon_threads = True

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/"

    def start(self) -> None:
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def _handler(self):
        app = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep quiet (pythonw has no console)
                pass

            def _send(self, body: bytes | str, ctype: str, code: int = 200) -> None:
                data = body.encode("utf-8") if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(data)

            def _json(self, obj, code: int = 200) -> None:
                self._send(
                    json.dumps(obj, ensure_ascii=False, default=str),
                    "application/json; charset=utf-8",
                    code,
                )

            def _authorised(self) -> bool:
                if secrets.compare_digest(
                    self.headers.get("X-RC-Token", ""), app.token
                ):
                    return True
                self._json({"error": "forbidden"}, HTTPStatus.FORBIDDEN)
                return False

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path == "/":
                    self._send(
                        compose_page(app.token, app.page_file),
                        "text/html; charset=utf-8",
                    )
                elif path in ("/runtime.js", "/shell.js"):
                    self._send(
                        (HERE / path[1:]).read_bytes(), "text/javascript; charset=utf-8"
                    )
                elif path == "/shell.css":
                    self._send(
                        (HERE / "shell.css").read_bytes(), "text/css; charset=utf-8"
                    )
                elif path == "/favicon.ico" and ICON_FILE.exists():
                    self._send(ICON_FILE.read_bytes(), "image/x-icon")
                elif path == "/d3.js" and D3_LOCAL.exists():
                    self._send(D3_LOCAL.read_bytes(), "text/javascript; charset=utf-8")
                elif path == "/data/all.json":
                    if self._authorised():
                        self._json(load_tables(app.tables_dir))
                elif path == "/api/status":
                    if self._authorised():
                        self._json(app.updater.snapshot())
                else:
                    self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

            def do_POST(self):
                if self.path == "/api/update":
                    if self._authorised():
                        app.updater.start()
                        self._json(app.updater.snapshot())
                elif self.path == "/api/note":
                    if self._authorised():
                        size = min(int(self.headers.get("Content-Length") or 0), 4000)
                        text = self.rfile.read(size).decode("utf-8", errors="replace")
                        app.updater.log("PAGE: " + text.replace("\n", " "))
                        self._json({"ok": True})
                else:
                    self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        return Handler
