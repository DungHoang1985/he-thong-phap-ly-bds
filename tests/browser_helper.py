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


def extra_flags(platform: str | None = None) -> list[str]:
    """Flags the platform needs.

    POSIX as root: Chromium refuses to start without --no-sandbox.
    Windows: a browser started with administrator rights relaunches itself without them
    and the first process exits (auto de-elevation, L5 lần 6, 25/10/2026); the relaunched
    browser is not ours and DevTools is lost. --do-not-de-elevate keeps it in our process.
    """
    platform = platform or sys.platform
    if platform == "win32":
        return ["--do-not-de-elevate"]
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


# (executable, headless flag) that last started successfully, so later tests skip the search.
_WORKING: tuple[str, str] | None = None
HEADLESS_VARIANTS = ("--headless=new", "--headless")
HANDOFF_GRACE = 8.0  # seconds to keep polling after the launcher exits 0 (Windows hand-off)


def browser_candidates() -> list[str]:
    """Every usable browser, best first. LEGAL_PORTAL_BROWSER, when set, is the only one."""
    configured = os.environ.get(ENV_VAR, "").strip()
    if configured:
        return [find_browser()]
    found: list[str] = []
    if sys.platform == "win32":
        found += [c for c in _windows_candidates() if os.path.isfile(c)]
    for name in PATH_NAMES:
        hit = shutil.which(name)
        if hit:
            found.append(hit)
    if os.path.isfile(PLAYWRIGHT_CHROMIUM):
        found.append(PLAYWRIGHT_CHROMIUM)
    unique: list[str] = []
    for item in found:
        if os.path.normcase(item) not in {os.path.normcase(u) for u in unique}:
            unique.append(item)
    return unique


def windows_profile_query(marker: str) -> str:
    """PowerShell pipeline listing processes whose command line holds `marker`.

    The PowerShell process running this query has `marker` in its own command line, so
    it excludes itself ($PID); otherwise a count never reaches 0 and Stop-Process may end
    the query before the browser (L5 lần 7, 26/10/2026).
    """
    marker = marker.replace("'", "")
    return ("Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and "
            "$_.CommandLine -like '*" + marker + "*' }")


def _kill_by_profile(user_data_dir: str) -> None:
    """End browser processes started with this profile (a relaunched browser is not our child)."""
    marker = Path(user_data_dir).name.replace("'", "")
    if sys.platform == "win32":
        script = (windows_profile_query(marker)
                  + " | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        cmd = ["powershell", "-NoProfile", "-Command", script]
    elif shutil.which("pkill"):
        cmd = ["pkill", "-f", marker]
    else:
        return
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
    time.sleep(0.5)


class _Attempt:
    """One browser start: process, profile, port; `page` is the DevTools page target once ready."""

    def __init__(self, executable: str, headless: str, url: str, window_size: str):
        self.executable = executable
        self.headless = headless
        self.port = free_port()
        self.user_data_dir = tempfile.mkdtemp(prefix="legal_portal_browser_")
        self.handed_off = False
        cmd = [
            executable,
            headless,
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
        self.stderr_file = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=self.stderr_file)

    def stderr_tail(self) -> str:
        self.stderr_file.seek(0)
        return self.stderr_file.read().decode("utf-8", errors="replace")[-1500:]

    def wait_for_page(self, timeout: float) -> tuple[dict | None, str]:
        """(page target, "") when DevTools answers; (None, reason) otherwise.

        A launcher that exits with code 0 may have handed the work to a new browser
        process (seen with Edge on Windows), so polling goes on for HANDOFF_GRACE seconds.
        """
        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            code = self.proc.poll()
            if code is not None and not self.handed_off:
                if code != 0:
                    return None, f"exited with code {code}: {self.stderr_tail()}"
                self.handed_off = True
                deadline = min(deadline, time.monotonic() + HANDOFF_GRACE)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=2) as resp:
                    pages = json.loads(resp.read().decode())
                for page in pages:
                    if page.get("type") == "page" and page.get("url", "").startswith("file:"):
                        return page, ""
            except OSError as exc:
                last_error = exc
            time.sleep(0.2)
        if self.handed_off:
            return None, f"exited with code 0 and no DevTools within {HANDOFF_GRACE}s: {self.stderr_tail()}"
        return None, f"no DevTools page target within {timeout}s (last error: {last_error})"

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if self.handed_off:
            _kill_by_profile(self.user_data_dir)
        self.stderr_file.close()
        shutil.rmtree(self.user_data_dir, ignore_errors=True)


class BrowserProcess:
    """A headless browser started for one test, with its own profile and debugging port.

    Tries every installed browser and both headless flags until one serves DevTools,
    then remembers that choice for the rest of the run. Raises RuntimeError listing
    every attempt when none works.
    """

    def __init__(self, url: str, window_size: str = "1400,900", startup_timeout: float = 20.0):
        global _WORKING
        require_browser()
        self.url = url
        if _WORKING is not None:
            plan = [_WORKING]
        else:
            plan = [(exe, flag) for exe in browser_candidates() for flag in HEADLESS_VARIANTS]
        failures = []
        for executable, headless in plan:
            attempt = _Attempt(executable, headless, url, window_size)
            page, reason = attempt.wait_for_page(startup_timeout)
            if page is not None:
                _WORKING = (executable, headless)
                self._attempt = attempt
                self.executable, self.port, self.page = executable, attempt.port, page
                self.proc, self.user_data_dir = attempt.proc, attempt.user_data_dir
                return
            attempt.close()
            failures.append(f"{executable} {headless}: {reason}")
        raise RuntimeError(f"No browser served DevTools for {url}:\n" + "\n".join(failures))

    def ws_endpoint(self) -> tuple[str, int, str]:
        """(host, port, path) of the page's DevTools WebSocket."""
        ws_url = self.page["webSocketDebuggerUrl"]
        parts = ws_url.replace("ws://", "").split("/")
        host, port = parts[0].split(":")
        return host, int(port), "/" + "/".join(parts[1:])

    def close(self) -> None:
        self._attempt.close()


def wait_until(evaluate, expression: str, timeout: float = 10.0, interval: float = 0.1) -> bool:
    """Poll `evaluate(expression)` until it returns True; return whether it did in time."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if evaluate(expression) is True:
            return True
        time.sleep(interval)
    return False


PAGE_READY_JS = "document.readyState === 'complete' && !!document.getElementById('legal-search-btn')"
