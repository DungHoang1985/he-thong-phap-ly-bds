"""tests/browser_helper.py
Shared helper for the real-browser (Chrome DevTools Protocol) tests.

One place decides which browser binary runs, which debugging port it listens on and
which flags it needs, so the browser tests run unchanged on Windows (Edge or Chrome
installed in the usual place) and on Linux/macOS (Chromium-family browser on PATH or
the Playwright Chromium at /opt/pw-browsers/chromium).

Browser lookup order:
  1. environment variable LEGAL_PORTAL_BROWSER (must point to an existing file);
  2. Windows: Microsoft Edge in "Program Files (x86)" then "Program Files";
  3. Windows: Google Chrome in "Program Files", "Program Files (x86)", %LOCALAPPDATA%;
  4. shutil.which: msedge, google-chrome, chromium, chromium-browser;
  5. /opt/pw-browsers/chromium.
When nothing is found, require_browser() calls pytest.skip with an explicit reason.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SITE_DOCS_DIR = PROJECT_ROOT / "site" / "luat-dau-tu"
ENV_VAR = "LEGAL_PORTAL_BROWSER"
PLAYWRIGHT_CHROMIUM = "/opt/pw-browsers/chromium"
PATH_NAMES = ("msedge", "google-chrome", "chromium", "chromium-browser")


def _windows_candidates() -> list[str]:
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
    ]
    if local:
        candidates.append(os.path.join(local, "Google", "Chrome", "Application", "chrome.exe"))
    return candidates


def find_browser() -> str | None:
    """Return the browser executable to use, or None if this machine has none.

    An explicitly configured LEGAL_PORTAL_BROWSER that does not exist is a
    configuration error, reported as such instead of silently falling back.
    """
    configured = os.environ.get(ENV_VAR, "").strip()
    if configured:
        if not os.path.isfile(configured):
            raise FileNotFoundError(f"{ENV_VAR}={configured!r} does not point to an existing file")
        return configured
    if sys.platform == "win32":
        for candidate in _windows_candidates():
            if os.path.isfile(candidate):
                return candidate
    for name in PATH_NAMES:
        found = shutil.which(name)
        if found:
            return found
    if os.path.isfile(PLAYWRIGHT_CHROMIUM):
        return PLAYWRIGHT_CHROMIUM
    return None


def require_browser() -> str:
    """Browser executable, or pytest.skip with the reason when the machine has none."""
    browser = find_browser()
    if browser is None:
        pytest.skip(
            "No Chromium-family browser available: set LEGAL_PORTAL_BROWSER, or install "
            "Edge/Chrome (Windows), msedge/google-chrome/chromium on PATH, or "
            f"{PLAYWRIGHT_CHROMIUM}"
        )
    return browser


def free_port() -> int:
    """A TCP port that is free right now (the OS picks it), so parallel runs never collide."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def extra_flags() -> list[str]:
    """Flags the platform needs: Chromium refuses to start as root on POSIX without --no-sandbox."""
    if os.name == "posix" and hasattr(os, "geteuid") and os.geteuid() == 0:
        return ["--no-sandbox"]
    return []


def file_url(path: str | os.PathLike) -> str:
    """file:// URL of a local file (spaces and Windows drive letters encoded correctly)."""
    return Path(path).resolve().as_uri()


def site_page_url(doc_name: str, query: str = "", fragment: str = "") -> str:
    """URL of site/luat-dau-tu/<doc_name>.html with an optional ?query and #fragment."""
    url = file_url(SITE_DOCS_DIR / f"{doc_name}.html")
    if query:
        url += "?" + query
    if fragment:
        url += "#" + fragment
    return url


class BrowserProcess:
    """A headless browser started for one test, with its own profile and debugging port."""

    def __init__(self, url: str, window_size: str = "1400,900", startup_timeout: float = 20.0):
        self.executable = require_browser()
        self.port = free_port()
        self.user_data_dir = tempfile.mkdtemp(prefix="legal_portal_browser_")
        self.url = url
        cmd = [
            self.executable,
            "--headless=new",
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            f"--window-size={window_size}",
            *extra_flags(),
            url,
        ]
        # stderr goes to a file, not a pipe: an unread pipe can fill up and block the browser.
        self._stderr = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=self._stderr)
        self.page = self._wait_for_page(startup_timeout)

    def _wait_for_page(self, timeout: float) -> dict:
        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                self._stderr.seek(0)
                stderr = self._stderr.read().decode("utf-8", errors="replace")
                self.close()
                raise RuntimeError(f"Browser exited with code {self.proc.returncode} before DevTools was ready:\n{stderr[-2000:]}")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=2) as resp:
                    pages = json.loads(resp.read().decode())
                for page in pages:
                    if page.get("type") == "page" and page.get("url", "").startswith("file:"):
                        return page
            except OSError as exc:
                last_error = exc
            time.sleep(0.2)
        self.close()
        raise RuntimeError(f"No DevTools page target for {self.url} within {timeout}s (last error: {last_error})")

    def ws_endpoint(self) -> tuple[str, int, str]:
        """(host, port, path) of the page's DevTools WebSocket."""
        ws_url = self.page["webSocketDebuggerUrl"]
        parts = ws_url.replace("ws://", "").split("/")
        host, port = parts[0].split(":")
        return host, int(port), "/" + "/".join(parts[1:])

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self._stderr.close()
        shutil.rmtree(self.user_data_dir, ignore_errors=True)


def wait_until(evaluate, expression: str, timeout: float = 10.0, interval: float = 0.1) -> bool:
    """Poll `evaluate(expression)` until it returns True; return whether it did in time."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if evaluate(expression) is True:
            return True
        time.sleep(interval)
    return False


PAGE_READY_JS = "document.readyState === 'complete' && !!document.getElementById('legal-search-btn')"
