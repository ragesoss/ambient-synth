"""Serve a Mode Collapse screen and a paired remote on loopback. Python 3.10+.

The room owns speaker access. Only reverse-proxy /remote/ through its controls.
See README.md here for starting the screen and checking its state.
"""

import argparse
import json
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "_site"
VERSION = (json.loads((HERE / "version.json").read_text(encoding="utf-8"))
           if (HERE / "version.json").exists() else {"contract": "collapse/1", "version": "local", "commit": None})
FRESH = 4
ACTIONS = {"play", "stop", "tune", "genre", "picture", "display", "key", "tempo", "volume",
           "evolve", "speed", "amount", "once", "undo"}


class Screen:
    """One screen, at most one request outstanding, no stored commands or audio."""

    def __init__(self):
        self.changed = threading.Condition()
        self.last = self.pending = None
        self.updated = 0.0
        self.counter = 0

    def fresh(self):
        return self.last is not None and time.monotonic() - self.updated < FRESH

    def status(self):
        with self.changed:
            if not self.fresh():
                return {"ready": False, "error": "Waiting for Mode Collapse on the TV."}
            s = self.last
            return {**s["state"], "menu": s["menu"], "screen": s["screen"], "ready": not s.get("fault"),
                    "error": s.get("fault"), "pending": self.pending is not None}

    def report(self, data):
        if not (isinstance(data.get("state"), dict) and isinstance(data.get("menu"), dict)
                and isinstance(data.get("screen"), str) and data["screen"]):
            return 400, None
        with self.changed:
            if self.last and self.last["screen"] != data["screen"] and (self.fresh() or self.pending):
                return 409, None
            self.last = data
            self.updated = time.monotonic()
            done = data.get("done")
            if self.pending and self.pending.get("sent") and isinstance(done, dict) and done.get("id") == self.pending["id"]:
                self.pending["done"] = done
                self.pending = None
                self.changed.notify_all()

            def waiting():
                return self.pending and not self.pending.get("sent")

            if self.changed.wait_for(waiting, timeout=0.75):
                command = self.pending
                command["sent"] = True
                return 200, {k: command[k] for k in ("id", "action", "value")}
            return 200, None

    def command(self, data):
        action = data.get("action")
        if not isinstance(action, str) or action not in ACTIONS:
            return 400, {"error": "Unknown TV control."}
        with self.changed:
            if not self.fresh() or self.last.get("fault") or self.last["screen"] != data.get("screen"):
                return 409, {"error": "Reconnect to the TV first."}
            if self.pending:
                return 409, {"error": "Waiting for the last change."}
            self.counter += 1
            cmd = self.pending = dict(id=self.counter, action=action, value=data.get("value"))
            self.changed.notify_all()
            if not self.changed.wait_for(lambda: "done" in cmd, timeout=11):
                self.pending = None
                return 504, {"error": "The TV didn't confirm the change. Check the display."}
            if "error" in cmd["done"]:
                return 400, {"error": cmd["done"]["error"]}
            return 200, self.status()

    def summary(self):
        with self.changed:
            s = self.status()
            # Keep the room informed through Play, the fade and the engine's
            # quiet tail. Loss of contact while active is not evidence of idle.
            if self.pending and self.pending["action"] == "play":
                state = "preparing"
            elif s.get("playing") or s.get("fading") or s.get("audio") == "running":
                state = "playing"
            elif not s["ready"] and self.last and (self.last["state"].get("audio") == "running"
                                                   or self.last["state"].get("playing")):
                state = "unknown"
            else:
                state = "idle"
            return {**VERSION, "state": state, "ready": s["ready"], "playing": s.get("playing", False),
                    "audio": s.get("audio"), "display": s.get("display"), "dropouts": s.get("dropouts")}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=str(SITE))

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass  # the screen closed during its wait for a command

    def list_directory(self, path):
        self.send_error(404)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def reply(self, status, body, mime="application/json"):
        raw = json.dumps(body).encode() if mime == "application/json" else body
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def local(self):
        return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        url = urlsplit(self.path)
        if url.path == "/remote/status":
            return self.reply(200, self.server.screen.status())
        if url.path == "/api/status":
            return self.reply(200, self.server.screen.summary())
        if url.path == "/remote/":
            return self.reply(200, (HERE / "remote.html").read_bytes(), "text/html; charset=utf-8")
        if url.path in ("/screen.js", "/remote/remote.js"):
            return self.reply(200, (HERE / Path(url.path).name).read_bytes(), "text/javascript")
        if url.path == "/" and url.query == "tv=1":
            page = (SITE / "index.html").read_bytes()
            return self.reply(200, page.replace(b"<head>", b'<head><meta name="mc-tv">', 1), "text/html; charset=utf-8")
        if url.path.startswith("/remote/share/"):
            self.path = url.path.removeprefix("/remote")
        return super().do_GET()

    def do_POST(self):
        if not self.local() or self.headers.get("X-MC") != "1" or self.headers.get_content_type() != "application/json":
            return self.send_error(403)
        if self.path not in ("/screen", "/remote/command"):
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 16384:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.send_error(400)
        screen = self.server.screen
        self.reply(*(screen.report(body) if self.path == "/screen" else screen.command(body)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8130)
    args = parser.parse_args()
    if not (SITE / "index.html").is_file():
        parser.error("Build Mode Collapse with python3 tools/build.py first.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.screen = Screen()
        base = f"http://127.0.0.1:{server.server_port}"
        print(f"Screen  {base}/?tv=1\nRemote  {base}/remote/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
