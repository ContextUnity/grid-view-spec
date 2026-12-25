"""Shared configuration and runner for browser tests."""

from __future__ import annotations

import json
import os
import select
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from grid_view_spec.types.json import JsonValue

DEFAULT_BROWSER_TIMEOUT = 30


def require_chromium() -> str:
    """Return a Chromium or Google Chrome executable path or skip the calling test."""
    for candidate in (
        "google-chrome-stable",
        "google-chrome",
        "chromium",
        "chromium-browser",
        "chrome",
    ):
        path = shutil.which(candidate)
        if path:
            return path
    pytest.skip("Chromium or Google Chrome is required for browser rendering")


@contextmanager
def _chromium_env() -> Generator[dict[str, str], None, None]:
    """Environment of one Chromium run, with a ``TMPDIR`` of its own that is removed after it."""
    env = {k: v for k, v in os.environ.items() if k != "DBUS_SESSION_BUS_ADDRESS"}
    # Chromium leaves `org.chromium.Chromium.*` directories in TMPDIR. The path is kept short
    # because it holds a unix socket.
    with tempfile.TemporaryDirectory(prefix="gv-chromium-", ignore_cleanup_errors=True) as scratch:
        yield {**env, "TMPDIR": scratch}


def run_headless_chromium(
    chromium: str,
    page: Path,
    tmp_path: Path,
    *,
    virtual_time_budget: int = 3000,
    timeout: int = DEFAULT_BROWSER_TIMEOUT,
    url_query: str = "",
) -> subprocess.CompletedProcess[str]:
    """Execute Chromium headlessly with required isolation and non-interactive flags."""
    profile_dir = tmp_path / "chromium-profile"
    with _chromium_env() as env:
        return subprocess.run(
            [
                chromium,
                "--headless",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--no-zygote",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--no-default-browser-check",
                "--allow-file-access-from-files",
                "--password-store=basic",
                "--use-mock-keychain",
                f"--user-data-dir={profile_dir}",
                f"--virtual-time-budget={virtual_time_budget}",
                "--dump-dom",
                page.as_uri() + url_query,
            ],
            env=env,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )


_KEY_CODES = {
    "Backspace": 8,
    "Tab": 9,
    "Enter": 13,
    " ": 32,
    "ArrowRight": 39,
    "ArrowDown": 40,
    "Delete": 46,
}


class ChromiumSession:
    """One headless page driven over the DevTools pipe, for real keyboard input."""

    def __init__(self, browser: subprocess.Popen[bytes], url: str, init_script: str) -> None:
        self._browser = browser
        self._buffer = b""
        self._message_id = 0
        self._session = ""
        target = self._send("Target.createTarget", {"url": "about:blank"})["targetId"]
        attached = self._send("Target.attachToTarget", {"targetId": target, "flatten": True})
        self._session = str(attached["sessionId"])
        self._send("Page.enable", {})
        self._send("Page.addScriptToEvaluateOnNewDocument", {"source": init_script})
        self._send("Page.navigate", {"url": url})
        while self._read().get("method") != "Page.loadEventFired":
            pass

    def _read(self) -> dict[str, JsonValue]:
        """Return the next answer or event of the browser."""
        assert self._browser.stdout is not None
        while b"\0" not in self._buffer:
            ready, _, _ = select.select([self._browser.stdout], [], [], DEFAULT_BROWSER_TIMEOUT)
            assert ready, "Chromium did not answer"
            chunk = os.read(self._browser.stdout.fileno(), 65536)
            assert chunk, "Chromium closed the DevTools pipe"
            self._buffer += chunk
        raw, self._buffer = self._buffer.split(b"\0", 1)
        message: JsonValue = json.loads(raw)
        assert isinstance(message, dict), message
        return message

    def _send(self, method: str, params: dict[str, JsonValue]) -> dict[str, JsonValue]:
        assert self._browser.stdin is not None
        self._message_id += 1
        message: dict[str, JsonValue] = {"id": self._message_id, "method": method, "params": params}
        if self._session:
            message["sessionId"] = self._session
        self._browser.stdin.write(json.dumps(message).encode() + b"\0")
        self._browser.stdin.flush()
        while (reply := self._read()).get("id") != self._message_id:
            pass
        result = reply.get("result")
        assert isinstance(result, dict), reply
        return result

    def evaluate(self, expression: str) -> JsonValue:
        """Run JavaScript in the page and return its (awaited) value."""
        reply = self._send(
            "Runtime.evaluate",
            {"expression": expression, "awaitPromise": True, "returnByValue": True},
        )
        assert "exceptionDetails" not in reply, reply["exceptionDetails"]
        result = reply["result"]
        assert isinstance(result, dict)
        return result.get("value")

    def press(self, key: str) -> None:
        """Press one key: a character, or a name from ``_KEY_CODES``."""
        event: dict[str, JsonValue] = {"key": key}
        if key in _KEY_CODES:
            event["windowsVirtualKeyCode"] = _KEY_CODES[key]
        text = "\r" if key == "Enter" else key if len(key) == 1 else ""
        self._send("Input.dispatchKeyEvent", {**event, "type": "keyDown", "text": text})
        self._send("Input.dispatchKeyEvent", {**event, "type": "keyUp"})


@contextmanager
def chromium_session(
    chromium: str, page: Path | str, tmp_path: Path, *, init_script: str = ""
) -> Generator[ChromiumSession, None, None]:
    """Open ``page``, a file or a URL, in headless Chromium for the duration of the block.

    ``init_script`` runs before the scripts of the page; no Content Security Policy applies to it.
    """
    with (
        _chromium_env() as env,
        subprocess.Popen(
            [
                # The DevTools pipe is file descriptors 3 (commands) and 4 (answers).
                "sh",
                "-c",
                'exec "$0" "$@" 3<&0 4>&1 1>&2',
                chromium,
                "--headless",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--no-zygote",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--no-default-browser-check",
                "--allow-file-access-from-files",
                "--password-store=basic",
                "--use-mock-keychain",
                "--lang=en-US",
                "--window-size=1600,900",
                "--remote-debugging-pipe",
                f"--user-data-dir={tmp_path / 'chromium-profile'}",
            ],
            env={**env, "LANGUAGE": "en_US"},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        ) as browser,
    ):
        try:
            url = page if isinstance(page, str) else page.as_uri()
            yield ChromiumSession(browser, url, init_script)
        finally:
            # The whole group: a helper process left running would write into TMPDIR again.
            os.killpg(browser.pid, signal.SIGKILL)
            browser.wait(timeout=DEFAULT_BROWSER_TIMEOUT)
