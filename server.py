#!/usr/bin/env python3
"""Serve the status of every program in Rex as JSON at GET /status.json.

Programs in a Rex terminal, such as Claude Code, report a status (idle,
working, blocked, done or error) through Rex's program status protocol. This
server collects those reports from every session on the local Rex server
with the `rex` CLI, and serves them as one snapshot.

It listens on 127.0.0.1 only. Publish it on the tailnet with:

    tailscale serve --bg --https=443 http://127.0.0.1:7378
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = int(os.environ.get("REX_AGENT_FEED_PORT", "7378"))
APP_REX = ("~/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/"
           "Rex Server.app/Contents/MacOS/rex")


def find_rex():
    """$REX_BIN, rex on PATH, ~/.local/bin/rex, or the one inside the Rex app."""
    for p in (os.environ.get("REX_BIN"), shutil.which("rex"), "~/.local/bin/rex", APP_REX):
        if p and os.access(os.path.expanduser(p), os.X_OK):
            return os.path.expanduser(p)
    return "rex"


REX = find_rex()
CACHE_SECONDS = 5
DONE_TO_IDLE = 24 * 60 * 60
TERMINAL = "com.superlogical.terminal"

_lock = threading.Lock()
_cache = {"at": 0.0, "body": b""}


def rex(method, args=None):
    cmd = [REX, "--autostart=false", "api", "call", method]
    if args is not None:
        cmd.append(json.dumps(args))
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True)
    return json.loads(out.stdout)


def _age_seconds(stamp):
    try:
        then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return 0
    return (datetime.now(timezone.utc) - then).total_seconds()


def snapshot():
    agents = []
    error = None
    try:
        for session in rex("session.list")["sessions"]:
            sid = session["session_id"]
            for block in rex("session.list_blocks", {"session_id": sid})["blocks"]:
                if block.get("creator_name") != TERMINAL:
                    continue
                try:
                    status = rex("block.method", {
                        "session_id": sid,
                        "block_id": block["block_id"],
                        "method": "program_status",
                    })
                except (subprocess.SubprocessError, ValueError):
                    continue  # the block closed while we looked
                for r in status.get("records", []):
                    state = r["state"]
                    # An agent reports done when its turn ends, and never that
                    # you read the result. After a day, call it idle.
                    if state == "done" and _age_seconds(r["updated_at"]) > DONE_TO_IDLE:
                        state = "idle"
                    agents.append({
                        "session": session.get("label") or "",
                        "block": block.get("label") or "",
                        "session_id": sid,
                        "block_id": block["block_id"],
                        "app": r.get("effective_app") or r.get("app"),
                        "state": state,
                        "reported_state": r["state"],
                        "kind": r.get("kind"),
                        "title": r.get("title"),
                        "msg": r.get("msg"),
                        "progress": r.get("progress"),
                        "updated_at": r["updated_at"],
                    })
    except (subprocess.SubprocessError, ValueError, KeyError, OSError) as e:
        # Still answer 200: the widget can't be installed while this fails.
        error = f"couldn't read Rex: {type(e).__name__}"
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agents": agents,
    }
    if error:
        doc["error"] = error
    return json.dumps(doc).encode()


def cached_snapshot():
    with _lock:
        now = time.monotonic()
        if now - _cache["at"] > CACHE_SECONDS or not _cache["body"]:
            _cache["body"] = snapshot()
            _cache["at"] = now
        return _cache["body"]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/status.json", "/"):
            self._send(200, cached_snapshot(), "application/json")
        else:
            self._send(404, b"not found\n", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def log_message(self, fmt, *args):
        pass  # no per-request logging


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"rex-agent-feed on http://{HOST}:{PORT}/status.json", file=sys.stderr)
    server.serve_forever()


if __name__ == "__main__":
    main()
