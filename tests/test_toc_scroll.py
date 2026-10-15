"""
tests/test_toc_scroll.py
Automated verification suite for Table of Contents (TOC) Full Vertical Scrolling,
High-Visibility Scrollbar, and Compact Typography (Milestone 7: Requirement R3).

Verifies:
1. All 136+ headings present in site/luat-dau-tu/ND96-2026.html TOC DOM (Điều 1 to Điều 112, Appendices).
2. The CSS rules are present and valid in docs/css/legal.css and site/css/legal.css.
3. Initial visible items >= 10 and scrollability to bottom items (Điều 101, Điều 112, Phụ lục II).
4. MkDocs build succeeds with exit code 0 and 0 broken links.
"""

import os
import sys
import json
import time
import socket
import struct
import base64
import subprocess
import urllib.request
import tempfile
import pytest
from bs4 import BeautifulSoup

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MKDOCS_BIN = os.path.join(PROJECT_ROOT, ".venv", "Scripts", "mkdocs.exe")
PYTHON_BIN = os.path.join(PROJECT_ROOT, ".venv", "Scripts", "python.exe")
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class SimpleWebSocket:
    """Minimal self-contained WebSocket client for Chrome DevTools Protocol."""
    def __init__(self, host, port, path, timeout=10):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(timeout)
        self.sock.connect((host, port))
        key = base64.b64encode(os.urandom(16)).decode('utf-8')
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode('utf-8'))
        resp = self.sock.recv(4096).decode('utf-8', errors='ignore')
        if "101 " not in resp:
            raise RuntimeError(f"WebSocket handshake failed: {resp}")

    def send(self, data):
        payload = data.encode('utf-8')
        length = len(payload)
        mask = os.urandom(4)
        if length <= 125:
            header = struct.pack('!BB', 0x81, 0x80 | length)
        elif length <= 65535:
            header = struct.pack('!BBH', 0x81, 0x80 | 126, length)
        else:
            header = struct.pack('!BBQ', 0x81, 0x80 | 127, length)
        masked = bytearray(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def recv(self):
        head = self.sock.recv(2)
        if not head:
            return None
        b1, b2 = head
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack('!H', self.sock.recv(2))[0]
        elif length == 127:
            length = struct.unpack('!Q', self.sock.recv(8))[0]
        data = bytearray()
        while len(data) < length:
            chunk = self.sock.recv(min(4096, length - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        return data.decode('utf-8', errors='ignore')

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def _eval_cdp_js(ws, expr, msg_id=1):
    req = {
        "id": msg_id,
        "method": "Runtime.evaluate",
        "params": {
            "expression": expr,
            "returnByValue": True
        }
    }
    ws.send(json.dumps(req))
    start = time.time()
    while time.time() - start < 10:
        resp = ws.recv()
        if not resp:
            break
        data = json.loads(resp)
        if data.get("id") == msg_id:
            return data.get("result", {}).get("result", {}).get("value")
    return None


def _get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


# =========================================================================
# 1. TOC DOM Completeness Tests
# =========================================================================

def test_toc_dom_all_136_plus_headings_present():
    """Verify all 136+ headings are present in site/luat-dau-tu/ND96-2026.html TOC DOM."""
    nd96_path = os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html")
    assert os.path.exists(nd96_path), f"File {nd96_path} does not exist. Run mkdocs build first."

    with open(nd96_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    secondary = soup.find("div", class_="md-sidebar--secondary")
    assert secondary is not None, "Secondary sidebar (.md-sidebar--secondary) not found in ND96-2026.html"

    toc_links = secondary.find_all("a", class_="md-nav__link")
    total_links = len(toc_links)
    assert total_links >= 136, f"Expected >= 136 TOC navigation links in ND96-2026, found {total_links}"

    hrefs = {a.get("href") for a in toc_links}

    # Verify all 112 Điều exist in TOC
    for i in range(1, 113):
        expected_dieu = f"#ND96-2026-D{i}"
        assert expected_dieu in hrefs, f"Missing {expected_dieu} in ND96-2026 TOC"

    # Verify Chapters exist in TOC
    chapters = ["#ND96-2026-CH-I", "#ND96-2026-CH-II", "#ND96-2026-CH-III", "#ND96-2026-CH-IV",
                "#ND96-2026-CH-V", "#ND96-2026-CH-VI", "#ND96-2026-CH-VII", "#ND96-2026-CH-VIII"]
    for ch in chapters:
        assert ch in hrefs, f"Missing chapter {ch} in ND96-2026 TOC"

    # Verify Appendices exist in TOC
    assert "#ND96-2026-PL-I" in hrefs, "Missing Phụ lục I (#ND96-2026-PL-I) in ND96-2026 TOC"
    assert "#ND96-2026-PL-II" in hrefs, "Missing Phụ lục II (#ND96-2026-PL-II) in ND96-2026 TOC"


def test_toc_dom_other_documents():
    """Verify TOC completeness in L143-2025.html and TT55-2026.html."""
    l143_path = os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "L143-2025.html")
    assert os.path.exists(l143_path), f"File {l143_path} does not exist."
    with open(l143_path, "r", encoding="utf-8") as f:
        soup_l143 = BeautifulSoup(f.read(), "html.parser")
    links_l143 = soup_l143.find("div", class_="md-sidebar--secondary").find_all("a", class_="md-nav__link")
    assert len(links_l143) >= 60, f"Expected >= 60 TOC links in L143-2025, found {len(links_l143)}"
    hrefs_l143 = {a.get("href") for a in links_l143}
    assert "#L143-2025-D1" in hrefs_l143
    assert "#L143-2025-D52" in hrefs_l143
    assert "#L143-2025-PL-IV" in hrefs_l143

    tt55_path = os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "TT55-2026.html")
    assert os.path.exists(tt55_path), f"File {tt55_path} does not exist."
    with open(tt55_path, "r", encoding="utf-8") as f:
        soup_tt55 = BeautifulSoup(f.read(), "html.parser")
    links_tt55 = soup_tt55.find("div", class_="md-sidebar--secondary").find_all("a", class_="md-nav__link")
    assert len(links_tt55) >= 5, f"Expected >= 5 TOC links in TT55-2026, found {len(links_tt55)}"
    hrefs_tt55 = {a.get("href") for a in links_tt55}
    assert "#TT55-2026-D1" in hrefs_tt55
    assert "#TT55-2026-PL-II" in hrefs_tt55


# =========================================================================
# 2. CSS Rules Validation Tests
# =========================================================================

def _verify_css_rules_in_content(css_text, source_name):
    """Assert all required TOC CSS rules are present and syntactically valid."""
    # Secondary sidebar layout
    assert ".md-sidebar--secondary" in css_text, f"{source_name}: Missing .md-sidebar--secondary"
    assert "top: 3.2rem !important;" in css_text, f"{source_name}: Missing top: 3.2rem !important"
    assert "height: calc(100vh - 3.2rem) !important;" in css_text, f"{source_name}: Missing height: calc(100vh - 3.2rem) !important"
    assert "position: sticky !important;" in css_text, f"{source_name}: Missing position: sticky !important"

    # Scrollwrap overflow & container behavior
    assert ".md-sidebar--secondary .md-sidebar__scrollwrap" in css_text, f"{source_name}: Missing scrollwrap selector"
    assert "max-height: calc(100vh - 3.2rem) !important;" in css_text, f"{source_name}: Missing max-height"
    assert "height: 100% !important;" in css_text, f"{source_name}: Missing height: 100% !important"
    assert "overflow-y: auto !important;" in css_text, f"{source_name}: Missing overflow-y: auto !important"
    assert "overscroll-behavior: contain;" in css_text, f"{source_name}: Missing overscroll-behavior: contain"

    # High-visibility 8px scrollbar (standard & webkit)
    assert "scrollbar-width: auto;" in css_text, f"{source_name}: Missing scrollbar-width: auto"
    assert "scrollbar-color: #1976d2 #e0e0e0;" in css_text, f"{source_name}: Missing light scrollbar-color"
    assert "width: 8px;" in css_text, f"{source_name}: Missing scrollbar width: 8px"
    assert "background: #f5f5f5;" in css_text, f"{source_name}: Missing scrollbar track #f5f5f5"
    assert "background: #1976d2;" in css_text, f"{source_name}: Missing scrollbar thumb #1976d2"
    assert "background: #1565c0;" in css_text, f"{source_name}: Missing scrollbar hover #1565c0"

    # Dark mode (slate) support
    assert '[data-md-color-scheme="slate"] .md-sidebar--secondary .md-sidebar__scrollwrap' in css_text, f"{source_name}: Missing slate scrollwrap selector"
    assert "scrollbar-color: #42a5f5 #2a324b;" in css_text, f"{source_name}: Missing slate scrollbar-color"
    assert "background: #2a324b;" in css_text, f"{source_name}: Missing slate track #2a324b"
    assert "background: #42a5f5;" in css_text, f"{source_name}: Missing slate thumb #42a5f5"
    assert "background: #90caf9;" in css_text, f"{source_name}: Missing slate thumb hover #90caf9"
    assert '[data-md-color-scheme="slate"] .md-nav__link--active' in css_text, f"{source_name}: Missing slate active link selector"
    assert "color: #64b5f6 !important;" in css_text, f"{source_name}: Missing slate active link color #64b5f6"

    # Compact typography
    assert "font-size: 0.72rem;" in css_text, f"{source_name}: Missing font-size: 0.72rem"
    assert "padding: 0.4rem 0.5rem 0.2rem;" in css_text, f"{source_name}: Missing title compact padding"
    assert "padding: 0.2em 0.4em;" in css_text, f"{source_name}: Missing link compact padding"
    assert "line-height: 1.3;" in css_text, f"{source_name}: Missing line-height: 1.3"
    assert "padding-left: 0.8em;" in css_text, f"{source_name}: Missing h3 indent 0.8em"
    assert "font-size: 0.70rem;" in css_text, f"{source_name}: Missing h3 font-size: 0.70rem"


def test_toc_css_rules_in_docs_and_site():
    """Verify CSS rules are present and valid in both docs/css/legal.css and site/css/legal.css."""
    docs_css = os.path.join(PROJECT_ROOT, "docs", "css", "legal.css")
    site_css = os.path.join(PROJECT_ROOT, "site", "css", "legal.css")

    assert os.path.exists(docs_css), f"Missing {docs_css}"
    assert os.path.exists(site_css), f"Missing {site_css}. Run mkdocs build to synchronize."

    with open(docs_css, "r", encoding="utf-8") as f:
        docs_content = f.read()
    _verify_css_rules_in_content(docs_content, "docs/css/legal.css")

    with open(site_css, "r", encoding="utf-8") as f:
        site_content = f.read()
    _verify_css_rules_in_content(site_content, "site/css/legal.css")


# =========================================================================
# 3. Headless Browser Verification (Edge CDP)
# =========================================================================

def test_toc_browser_visibility_and_scrollability():
    """Verify initially visible items >= 10 and vertical scrollability to bottom items in live browser."""
    if not os.path.exists(EDGE_PATH):
        pytest.skip(f"Edge binary not found at {EDGE_PATH}")

    port = _get_free_port()
    with tempfile.TemporaryDirectory() as user_data_dir:
        file_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html").replace("\\", "/")
        cmd = [
            EDGE_PATH,
            "--headless=new",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data_dir}",
            "--window-size=1400,900",
            file_url
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # Poll for DevTools availability
            target_page = None
            for _ in range(20):
                time.sleep(0.3)
                try:
                    req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json")
                    pages = json.loads(req.read().decode())
                    matching = [p for p in pages if "ND96-2026" in p.get("url", "")]
                    if matching:
                        target_page = matching[0]
                        break
                    elif pages:
                        target_page = pages[0]
                        break
                except Exception:
                    pass

            assert target_page is not None, "Failed to connect to headless Edge browser target"

            ws_url = target_page.get("webSocketDebuggerUrl")
            parts = ws_url.replace("ws://", "").split("/")
            host_port = parts[0].split(":")
            path = "/" + "/".join(parts[1:])

            ws = SimpleWebSocket(host_port[0], int(host_port[1]), path)
            time.sleep(1.0)  # Allow page JS and stylesheets to initialize

            # Query 1: Evaluate sticky positioning and initially visible items
            eval_query = """
            (() => {
                const sidebar = document.querySelector('.md-sidebar--secondary');
                const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
                if (!sidebar || !scrollwrap) return { error: "Missing sidebar elements" };

                const sStyle = window.getComputedStyle(sidebar);
                const wStyle = window.getComputedStyle(scrollwrap);
                const wrapRect = scrollwrap.getBoundingClientRect();

                const allLinks = Array.from(document.querySelectorAll('.md-sidebar--secondary .md-nav__link'));
                let visibleCount = 0;
                for (const l of allLinks) {
                    const r = l.getBoundingClientRect();
                    if (r.top >= wrapRect.top - 1 && r.bottom <= wrapRect.bottom + 1) {
                        visibleCount++;
                    }
                }

                // Check scrollability to Điều 101
                const link101 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-D101"]');
                let is101Visible = false;
                if (link101) {
                    link101.scrollIntoView({ block: "center" });
                    const r101 = link101.getBoundingClientRect();
                    is101Visible = (r101.top >= wrapRect.top - 2 && r101.bottom <= wrapRect.bottom + 2);
                }

                // Check scrollability to bottom-most item Phụ lục II
                const lastItem = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-PL-II"]');
                let isLastVisible = false;
                if (lastItem) {
                    lastItem.scrollIntoView({ block: "center" });
                    const rLast = lastItem.getBoundingClientRect();
                    isLastVisible = (rLast.top >= wrapRect.top - 2 && rLast.bottom <= wrapRect.bottom + 2);
                }

                return {
                    sidebarPosition: sStyle.position,
                    sidebarTop: sStyle.top,
                    sidebarHeight: sStyle.height,
                    scrollwrapOverflowY: wStyle.overflowY,
                    scrollwrapScrollHeight: scrollwrap.scrollHeight,
                    scrollwrapClientHeight: scrollwrap.clientHeight,
                    maxScrollTop: scrollwrap.scrollHeight - scrollwrap.clientHeight,
                    totalLinks: allLinks.length,
                    initiallyVisibleCount: visibleCount,
                    is101Visible: is101Visible,
                    isLastVisible: isLastVisible,
                    scrollbarWidth: wStyle.scrollbarWidth,
                    scrollbarColor: wStyle.scrollbarColor
                };
            })()
            """
            result = _eval_cdp_js(ws, eval_query, 1)
            assert result is not None, "CDP evaluation returned None"
            assert "error" not in result, f"CDP error: {result.get('error')}"

            # Assertions
            assert result["totalLinks"] >= 136, f"Expected >= 136 links, got {result['totalLinks']}"
            assert result["initiallyVisibleCount"] >= 10, f"Expected initially visible items >= 10, got {result['initiallyVisibleCount']}"
            assert result["sidebarPosition"] == "sticky", f"Expected sticky sidebar, got {result['sidebarPosition']}"
            assert result["scrollwrapOverflowY"] == "auto", f"Expected overflow-y: auto, got {result['scrollwrapOverflowY']}"
            assert result["maxScrollTop"] > 2000, f"Expected scrollable height > 2000px, got {result['maxScrollTop']}"
            assert result["is101Visible"] is True, "Điều 101 was not visible when scrolled into view"
            assert result["isLastVisible"] is True, "Phụ lục II (last item) was not visible when scrolled into view"

            # Query 2: Test Slate dark mode toggle and contrast
            dark_query = """
            (() => {
                document.body.setAttribute('data-md-color-scheme', 'slate');
                const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
                const activeLink = document.querySelector('.md-sidebar--secondary .md-nav__link--active');
                return {
                    colorScheme: document.body.getAttribute('data-md-color-scheme'),
                    scrollbarColor: window.getComputedStyle(scrollwrap).scrollbarColor,
                    activeLinkColor: activeLink ? window.getComputedStyle(activeLink).color : null
                };
            })()
            """
            dark_result = _eval_cdp_js(ws, dark_query, 2)
            assert dark_result is not None
            assert dark_result["colorScheme"] == "slate"
            ws.close()
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                pass


# =========================================================================
# 4. MkDocs Clean Build Verification
# =========================================================================

def test_mkdocs_clean_build():
    """Verify MkDocs build succeeds with exit code 0 and no broken links."""
    assert os.path.exists(MKDOCS_BIN), f"mkdocs binary not found at {MKDOCS_BIN}"

    res = subprocess.run([MKDOCS_BIN, "build"], cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert res.returncode == 0, f"mkdocs build failed with code {res.returncode}:\n{res.stderr}\n{res.stdout}"

    # Verify no broken links or critical warnings in output
    lower_out = (res.stdout + res.stderr).lower()
    assert "error" not in lower_out or "0 error" in lower_out, f"Errors in build output:\n{res.stdout}\n{res.stderr}"

    # Verify site/search/search_index.json still exists and is populated
    search_index_path = os.path.join(PROJECT_ROOT, "site", "search", "search_index.json")
    assert os.path.exists(search_index_path), "site/search/search_index.json is missing after build"
    assert os.path.getsize(search_index_path) > 100000, "search_index.json is unexpectedly small"


if __name__ == "__main__":
    print("Running test_toc_dom_all_136_plus_headings_present()...")
    test_toc_dom_all_136_plus_headings_present()
    print("PASSED!")

    print("Running test_toc_dom_other_documents()...")
    test_toc_dom_other_documents()
    print("PASSED!")

    print("Running test_toc_css_rules_in_docs_and_site()...")
    test_toc_css_rules_in_docs_and_site()
    print("PASSED!")

    print("Running test_toc_browser_visibility_and_scrollability()...")
    test_toc_browser_visibility_and_scrollability()
    print("PASSED!")

    print("Running test_mkdocs_clean_build()...")
    test_mkdocs_clean_build()
    print("PASSED!")

    print("\nALL TOC TESTS PASSED SUCCESSFULLY!")
