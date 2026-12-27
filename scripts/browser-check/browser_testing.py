"""Stand-in for tests/browser_testing.py that drives any browser over the DevTools WebSocket."""

from __future__ import annotations

import json
import mimetypes
import os
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from websockets.sync.client import connect

OB = os.environ["BROWSER_CMD"]  # with {port}
DEFAULT_BROWSER_TIMEOUT = 30
_KEY_CODES = {
    "Backspace": 8,
    "Tab": 9,
    "Enter": 13,
    " ": 32,
    "ArrowRight": 39,
    "ArrowDown": 40,
    "Delete": 46,
}


def require_chromium() -> str:
    return OB


@contextmanager
def _server(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    Path(tmp_path).mkdir(parents=True, exist_ok=True)
    log = open(Path(tmp_path) / "browser.log", "wb")
    args = OB.replace("{port}", str(port)).split()
    p = subprocess.Popen(args, stdout=log, stderr=log)
    try:
        for _ in range(200):
            try:
                info = json.load(
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2)
                )
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise AssertionError("The browser did not start")
        yield info["webSocketDebuggerUrl"]
    finally:
        p.kill()
        p.wait()
        log.close()


class _Files(BaseHTTPRequestHandler):
    """The file tree over HTTP; file:// addresses in pages point here too."""

    def do_GET(self):
        path = Path(urllib.parse.unquote(self.path.split("?")[0]))
        if not path.is_file():
            self.send_error(404)
            return
        body = path.read_bytes()
        if path.suffix == ".html":
            body = body.replace(b"file://", b"")
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


_http = ThreadingHTTPServer(("127.0.0.1", 0), _Files)
threading.Thread(target=_http.serve_forever, daemon=True).start()


def _over_http(url):
    return url.replace("file://", f"http://127.0.0.1:{_http.server_port}", 1)


class ChromiumSession:
    def __init__(self, ws, url, init_script):
        self._ws, self._id, self._session, self.events = ws, 0, "", []
        t = self._send("Target.createTarget", {"url": "about:blank"})["targetId"]
        self._session = self._send("Target.attachToTarget", {"targetId": t, "flatten": True})[
            "sessionId"
        ]
        self._send("Page.enable", {})
        self._send("Runtime.enable", {})
        self._send(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1600, "height": 900, "deviceScaleFactor": 1, "mobile": False},
        )
        if init_script:
            self._send("Page.addScriptToEvaluateOnNewDocument", {"source": init_script})
        self.events.clear()
        nav = self._send("Page.navigate", {"url": url})
        assert not nav.get("errorText"), f"navigation: {nav}"
        while not any(e.get("method") == "Page.loadEventFired" for e in self.events):
            self.events.append(self._read())

    def _read(self):
        return json.loads(self._ws.recv(timeout=DEFAULT_BROWSER_TIMEOUT))

    def _send(self, method, params):
        self._id += 1
        m = {"id": self._id, "method": method, "params": params}
        if self._session:
            m["sessionId"] = self._session
        self._ws.send(json.dumps(m))
        while (r := self._read()).get("id") != self._id:
            self.events.append(r)
        assert isinstance(r.get("result"), dict), r
        return r["result"]

    def evaluate(self, expression):
        r = self._send(
            "Runtime.evaluate",
            {"expression": expression, "awaitPromise": True, "returnByValue": True},
        )
        assert "exceptionDetails" not in r, r["exceptionDetails"]
        return r["result"].get("value")

    def press(self, key):
        e = {"key": key}
        if key in _KEY_CODES:
            e["windowsVirtualKeyCode"] = _KEY_CODES[key]
        text = "\r" if key == "Enter" else key if len(key) == 1 else ""
        self._send("Input.dispatchKeyEvent", {**e, "type": "keyDown", "text": text})
        self._send("Input.dispatchKeyEvent", {**e, "type": "keyUp"})


@contextmanager
def chromium_session(chromium, page, tmp_path, *, init_script=""):
    with _server(tmp_path) as url, connect(url, max_size=None) as ws:
        yield ChromiumSession(
            ws, _over_http(page if isinstance(page, str) else page.as_uri()), init_script
        )


def run_headless_chromium(
    chromium, page, tmp_path, *, virtual_time_budget=3000, timeout=30, url_query=""
):
    with chromium_session(chromium, page.as_uri() + url_query, tmp_path) as b:
        # At least the budget, then until the page has not changed for 1.5 s, at most 20 s.
        start = same = time.monotonic()
        html = ""
        while time.monotonic() - start < 20:
            time.sleep(0.25)
            now = b.evaluate("document.documentElement.outerHTML")
            if now != html:
                html, same = now, time.monotonic()
            elif (
                time.monotonic() - start > virtual_time_budget / 1000
                and time.monotonic() - same > 1.5
            ):
                break
        wanted = ("Runtime.exceptionThrown", "Runtime.consoleAPICalled")
        errs = [e for e in b.events if e.get("method") in wanted]
    return subprocess.CompletedProcess([], 0, html, json.dumps(errs)[:3000])
