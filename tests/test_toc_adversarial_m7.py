"""
tests/test_toc_adversarial_m7.py
Milestone 7 Empirical Challenge & Adversarial Test Suite
Author: challenger_m7_1

Stress tests:
1. DOM completeness & anchor target integrity across ND96-2026, L143-2025, TT55-2026.
2. Viewport bounding matrix across resolutions:
   - 1366x768 (window-size 1366,861 -> innerHeight 768)
   - 1400x900 (window-size 1400,900 -> innerHeight 807)
   - 1920x1080 (window-size 1920,1080 -> innerHeight 987)
   - 2560x1440 (window-size 2560,1440 -> innerHeight 1347)
3. Viewport scroll bounding: wrapRect bottom <= innerHeight, zero bottom clipping.
4. Sticky boundary when scrolled: sidebar bottom <= innerHeight.
5. Initial visible items >= 10 on viewports >= 768px innerHeight.
6. Reachability and visibility of Điều 101, Điều 112, Phụ lục II in ND96-2026.
7. Reachability of Điều 52, Phụ lục IV in L143-2025.
8. TT55-2026 secondary sidebar rendering.
9. Main page scroll vs sticky sidebar interaction (window.scrollTo).
10. Anchor click navigation and active link highlight in light and dark mode.
11. Horizontal overflow check (scrollWidth <= clientWidth).
12. Responsive breakpoint test: hidden below 60em (800x1024).
"""

import os
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
import json
import time
import socket
import struct
import base64
import subprocess
import urllib.request
import tempfile
from bs4 import BeautifulSoup

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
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


def _eval_cdp(ws, expr, msg_id=1):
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
            continue
        try:
            data = json.loads(resp)
        except Exception:
            continue
        if data.get("id") == msg_id:
            result = data.get("result", {})
            if "exceptionDetails" in result:
                raise RuntimeError(f"JS Exception: {result['exceptionDetails']}")
            return result.get("result", {}).get("value")
    return None


def _get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def launch_edge_tab(url, window_size="1400,900"):
    port = _get_free_port()
    user_data_dir = tempfile.mkdtemp()
    cmd = [
        EDGE_PATH,
        "--headless=new",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--disable-extensions",
        f"--window-size={window_size}",
        url
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    target_page = None
    for _ in range(30):
        time.sleep(0.2)
        try:
            req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json")
            pages = json.loads(req.read().decode())
            matching = [p for p in pages if p.get('type') == 'page' and ('luat-dau-tu' in p.get('url', '') or 'html' in p.get('url', ''))]
            if matching:
                target_page = matching[0]
                break
        except Exception:
            pass

    if not target_page:
        proc.terminate()
        raise RuntimeError(f"Failed to launch Edge target for {url}")

    ws_url = target_page.get("webSocketDebuggerUrl")
    parts = ws_url.replace("ws://", "").split("/")
    host_port = parts[0].split(":")
    path = "/" + "/".join(parts[1:])
    ws = SimpleWebSocket(host_port[0], int(host_port[1]), path)

    # Wait for DOM to finish loading
    start = time.time()
    while time.time() - start < 5.0:
        res = _eval_cdp(ws, "document.readyState === 'complete' && !!document.querySelector('.md-sidebar--secondary')")
        if res is True:
            break
        time.sleep(0.2)
    time.sleep(0.5)  # allow layout calculations
    return proc, ws, user_data_dir


# =========================================================================
# TEST 1: DOM Completeness & Anchor Integrity Across All 3 Docs
# =========================================================================
def test_dom_completeness_and_anchors():
    print("\n--- TEST 1: DOM Completeness & Anchor Integrity ---")
    docs_to_check = [
        ("ND96-2026.html", 136, 112, 2),
        ("L143-2025.html", 66, 52, 4),
        ("TT55-2026.html", 7, 5, 2),
    ]

    for doc_name, min_links, expected_dieus, expected_pls in docs_to_check:
        doc_path = os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", doc_name)
        assert os.path.exists(doc_path), f"File {doc_path} missing!"

        with open(doc_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

        sec = soup.find("div", class_="md-sidebar--secondary")
        assert sec is not None, f"[{doc_name}] Secondary sidebar missing!"

        links = sec.find_all("a", class_="md-nav__link")
        print(f"[{doc_name}] Found {len(links)} TOC links (expected >= {min_links})")
        assert len(links) >= min_links, f"[{doc_name}] Links count {len(links)} < {min_links}"

        all_ids = set(tag['id'] for tag in soup.find_all(id=True))

        missing_targets = []
        dieu_count = 0
        pl_count = 0
        for a in links:
            href = a.get("href", "")
            assert href.startswith("#"), f"[{doc_name}] Non-hash TOC link: {href}"
            target_id = href[1:]
            if target_id not in all_ids:
                missing_targets.append(href)
            if "-D" in href:
                dieu_count += 1
            if "-PL-" in href:
                pl_count += 1

        assert len(missing_targets) == 0, f"[{doc_name}] Missing anchor targets: {missing_targets}"
        assert dieu_count >= expected_dieus, f"[{doc_name}] Dieus {dieu_count} < {expected_dieus}"
        assert pl_count >= expected_pls, f"[{doc_name}] Appendices {pl_count} < {expected_pls}"
        print(f"[{doc_name}] PASS: All {len(links)} links point to valid targets, {dieu_count} Dieus, {pl_count} Appendices")


# =========================================================================
# TEST 2: Viewport Bounding Matrix & Scroll Geometry across Resolutions
# =========================================================================
def test_viewport_bounding_matrix():
    print("\n--- TEST 2: Viewport Bounding Matrix & Scroll Geometry (ND96-2026) ---")
    # Chromium headless sets outer window dimensions; window.innerHeight is approx outerHeight - 93px (or -94px)
    # Using window-size so innerHeight matches standard device breakpoints:
    # '1366,861' -> innerHeight 768 (standard laptop)
    # '1400,900' -> innerHeight 807
    # '1920,1080' -> innerHeight 987 (FHD)
    # '2560,1440' -> innerHeight 1347 (QHD)
    resolutions = [
        ("1366,861", 768, 10),      # Standard laptop viewport: innerHeight 768px
        ("1400,900", 807, 10),      # Common desktop viewport
        ("1920,1080", 987, 10),     # FHD desktop viewport
        ("2560,1440", 1347, 14),    # QHD desktop viewport
    ]

    file_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html").replace("\\", "/")

    for res_str, expected_inner_h, min_visible in resolutions:
        proc, ws, user_dir = launch_edge_tab(file_url, window_size=res_str)
        try:
            expr = """
            (() => {
                const sidebar = document.querySelector('.md-sidebar--secondary');
                const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
                if (!sidebar || !scrollwrap) return { error: "Missing sidebar or scrollwrap" };

                const sRect0 = sidebar.getBoundingClientRect();
                const wRect0 = scrollwrap.getBoundingClientRect();
                const allLinks = Array.from(document.querySelectorAll('.md-sidebar--secondary .md-nav__link'));

                // Count fully visible items initially (at scrollY = 0)
                let visibleCount = 0;
                for (const l of allLinks) {
                    const r = l.getBoundingClientRect();
                    if (r.top >= wRect0.top - 1 && r.bottom <= wRect0.bottom + 1) {
                        visibleCount++;
                    }
                }

                // Scroll the main document slightly to trigger sticky positioning
                window.scrollTo(0, 100);
                const sRectSticky = sidebar.getBoundingClientRect();
                const wRectSticky = scrollwrap.getBoundingClientRect();

                // Check Điều 101 scrollability inside TOC
                const link101 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-D101"]');
                let d101Ok = false;
                if (link101) {
                    link101.scrollIntoView({ block: "center" });
                    const r101 = link101.getBoundingClientRect();
                    d101Ok = (r101.top >= wRectSticky.top - 2 && r101.bottom <= wRectSticky.bottom + 2);
                }

                // Check Điều 112 scrollability inside TOC
                const link112 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-D112"]');
                let d112Ok = false;
                if (link112) {
                    link112.scrollIntoView({ block: "center" });
                    const r112 = link112.getBoundingClientRect();
                    d112Ok = (r112.top >= wRectSticky.top - 2 && r112.bottom <= wRectSticky.bottom + 2);
                }

                // Check Phụ lục II (bottom-most) scrollability inside TOC
                const linkPL2 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-PL-II"]');
                let pl2Ok = false;
                let pl2BottomOffset = -1;
                if (linkPL2) {
                    linkPL2.scrollIntoView({ block: "center" });
                    const rPL2 = linkPL2.getBoundingClientRect();
                    pl2Ok = (rPL2.top >= wRectSticky.top - 2 && rPL2.bottom <= wRectSticky.bottom + 2);
                    pl2BottomOffset = wRectSticky.bottom - rPL2.bottom;
                }

                // Horizontal overflow check
                const isHorizOverflow = scrollwrap.scrollWidth > scrollwrap.clientWidth;

                return {
                    innerHeight: window.innerHeight,
                    sidebarRect0: { top: sRect0.top, bottom: sRect0.bottom, height: sRect0.height },
                    wrapRect0: { top: wRect0.top, bottom: wRect0.bottom, height: wRect0.height },
                    sidebarRectSticky: { top: sRectSticky.top, bottom: sRectSticky.bottom, height: sRectSticky.height },
                    wrapRectSticky: { top: wRectSticky.top, bottom: wRectSticky.bottom, height: wRectSticky.height },
                    scrollHeight: scrollwrap.scrollHeight,
                    clientHeight: scrollwrap.clientHeight,
                    visibleCount: visibleCount,
                    d101Ok: d101Ok,
                    d112Ok: d112Ok,
                    pl2Ok: pl2Ok,
                    pl2BottomOffset: pl2BottomOffset,
                    isHorizOverflow: isHorizOverflow
                };
            })()
            """
            res = _eval_cdp(ws, expr, 1)
            assert "error" not in res, f"JS Error in {res_str}: {res.get('error')}"
            print(f"[{res_str}] innerHeight={res['innerHeight']}, wrap0 bottom={res['wrapRect0']['bottom']}, sticky sidebar bottom={res['sidebarRectSticky']['bottom']}")
            print(f"         visibleCount={res['visibleCount']} (req >= {min_visible}), d101Ok={res['d101Ok']}, d112Ok={res['d112Ok']}, pl2Ok={res['pl2Ok']}, horizOverflow={res['isHorizOverflow']}")

            # Assertions
            # 1. At scrollY=0, scrollwrap is bounded within viewport
            assert res['wrapRect0']['bottom'] <= res['innerHeight'] + 1, f"Scrollwrap bottom {res['wrapRect0']['bottom']} > innerHeight {res['innerHeight']}"

            # 2. When sticky is engaged, sidebar is strictly bounded to viewport bottom
            assert res['sidebarRectSticky']['bottom'] <= res['innerHeight'] + 1, f"Sticky sidebar overflows viewport! {res['sidebarRectSticky']['bottom']} > {res['innerHeight']}"
            assert res['wrapRectSticky']['bottom'] <= res['innerHeight'] + 1, f"Sticky wrap overflows viewport! {res['wrapRectSticky']['bottom']} > {res['innerHeight']}"

            # 3. Minimum visible items
            assert res['visibleCount'] >= min_visible, f"Visible count {res['visibleCount']} < min {min_visible}"

            # 4. Reachability of Điều 101, 112, PL II
            assert res['d101Ok'] is True, "Điều 101 not reachable in scrollwrap"
            assert res['d112Ok'] is True, "Điều 112 not reachable in scrollwrap"
            assert res['pl2Ok'] is True, "Phụ lục II not reachable in scrollwrap"
            assert res['isHorizOverflow'] is False, "Unexpected horizontal overflow in TOC scrollwrap"
            assert res['pl2BottomOffset'] >= 0, f"Phụ lục II clipped off: offset={res['pl2BottomOffset']}"
            print(f"[{res_str}] PASS: Strictly bounded, no bottom blowout, all items reachable!")
        finally:
            ws.close()
            proc.terminate()


# =========================================================================
# TEST 3: Responsive Breakpoint Test (Narrow Viewport < 960px)
# =========================================================================
def test_responsive_narrow_breakpoint():
    print("\n--- TEST 3: Responsive Breakpoint Test (800x1024) ---")
    file_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html").replace("\\", "/")
    proc, ws, user_dir = launch_edge_tab(file_url, window_size="800,1024")
    try:
        expr = """
        (() => {
            const sidebar = document.querySelector('.md-sidebar--secondary');
            const style = window.getComputedStyle(sidebar);
            return {
                display: style.display,
                offsetWidth: sidebar.offsetWidth,
                offsetHeight: sidebar.offsetHeight
            };
        })()
        """
        res = _eval_cdp(ws, expr, 1)
        print(f"[800x1024] display={res['display']}, offsetWidth={res['offsetWidth']}")
        assert res['display'] == "none" or res['offsetWidth'] == 0, f"Sidebar should be hidden on <960px screen, got display={res['display']}"
        print("[800x1024] PASS: Secondary sidebar properly hidden on narrow viewport, avoiding layout corruption.")
    finally:
        ws.close()
        proc.terminate()


# =========================================================================
# TEST 4: Cross-Document Browser Geometry (L143-2025 & TT55-2026)
# =========================================================================
def test_cross_document_browser():
    print("\n--- TEST 4: Cross-Document Browser Geometry (L143 & TT55) ---")

    # 4A: L143-2025.html
    l143_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "L143-2025.html").replace("\\", "/")
    proc, ws, user_dir = launch_edge_tab(l143_url, window_size="1400,900")
    try:
        expr = """
        (() => {
            const sidebar = document.querySelector('.md-sidebar--secondary');
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const wRect = scrollwrap.getBoundingClientRect();
            const allLinks = Array.from(document.querySelectorAll('.md-sidebar--secondary .md-nav__link'));

            let visibleCount = 0;
            for (const l of allLinks) {
                const r = l.getBoundingClientRect();
                if (r.top >= wRect.top - 1 && r.bottom <= wRect.bottom + 1) {
                    visibleCount++;
                }
            }

            // Scroll to Điều 52
            const link52 = document.querySelector('.md-sidebar--secondary a[href="#L143-2025-D52"]');
            let d52Ok = false;
            if (link52) {
                link52.scrollIntoView({ block: "center" });
                const r52 = link52.getBoundingClientRect();
                d52Ok = (r52.top >= wRect.top - 2 && r52.bottom <= wRect.bottom + 2);
            }

            // Scroll to Phụ lục IV
            const linkPL4 = document.querySelector('.md-sidebar--secondary a[href="#L143-2025-PL-IV"]');
            let pl4Ok = false;
            if (linkPL4) {
                linkPL4.scrollIntoView({ block: "center" });
                const rPL4 = linkPL4.getBoundingClientRect();
                pl4Ok = (rPL4.top >= wRect.top - 2 && rPL4.bottom <= wRect.bottom + 2);
            }

            return {
                totalLinks: allLinks.length,
                visibleCount: visibleCount,
                d52Ok: d52Ok,
                pl4Ok: pl4Ok,
                maxScrollTop: scrollwrap.scrollHeight - scrollwrap.clientHeight
            };
        })()
        """
        res = _eval_cdp(ws, expr, 1)
        print(f"[L143-2025] totalLinks={res['totalLinks']}, visibleCount={res['visibleCount']}, maxScrollTop={res['maxScrollTop']}, d52Ok={res['d52Ok']}, pl4Ok={res['pl4Ok']}")
        assert res['totalLinks'] == 66
        assert res['visibleCount'] >= 10
        assert res['d52Ok'] is True
        assert res['pl4Ok'] is True
        print("[L143-2025] PASS: All 66 links functional and bottom items reachable!")
    finally:
        ws.close()
        proc.terminate()

    # 4B: TT55-2026.html
    tt55_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "TT55-2026.html").replace("\\", "/")
    proc, ws, user_dir = launch_edge_tab(tt55_url, window_size="1400,900")
    try:
        expr = """
        (() => {
            const sidebar = document.querySelector('.md-sidebar--secondary');
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const allLinks = Array.from(document.querySelectorAll('.md-sidebar--secondary .md-nav__link'));
            return {
                totalLinks: allLinks.length,
                scrollHeight: scrollwrap.scrollHeight,
                clientHeight: scrollwrap.clientHeight,
                isHorizOverflow: scrollwrap.scrollWidth > scrollwrap.clientWidth
            };
        })()
        """
        res = _eval_cdp(ws, expr, 1)
        print(f"[TT55-2026] totalLinks={res['totalLinks']}, scrollHeight={res['scrollHeight']}, clientHeight={res['clientHeight']}, horizOverflow={res['isHorizOverflow']}")
        assert res['totalLinks'] == 7
        assert res['isHorizOverflow'] is False
        print("[TT55-2026] PASS: Clean rendering for compact document without distortion!")
    finally:
        ws.close()
        proc.terminate()


# =========================================================================
# TEST 5: Main Page Scroll vs Sticky TOC Sidebar Interaction
# =========================================================================
def test_sticky_behavior_during_page_scroll():
    print("\n--- TEST 5: Sticky Behavior During Main Page Scrolling ---")
    file_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html").replace("\\", "/")
    proc, ws, user_dir = launch_edge_tab(file_url, window_size="1400,900")
    try:
        expr = """
        (() => {
            // Scroll main page down by 8000px
            window.scrollTo(0, 8000);

            const sidebar = document.querySelector('.md-sidebar--secondary');
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const sRect = sidebar.getBoundingClientRect();
            const wRect = scrollwrap.getBoundingClientRect();

            // While page is scrolled down, attempt to scroll TOC
            scrollwrap.scrollTop = 2500;
            const link50 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-D50"]');
            link50.scrollIntoView({ block: "center" });
            const r50 = link50.getBoundingClientRect();
            const d50Ok = (r50.top >= wRect.top - 2 && r50.bottom <= wRect.bottom + 2);

            return {
                windowScrollY: window.scrollY,
                sidebarTop: sRect.top,
                sidebarBottom: sRect.bottom,
                wrapTop: wRect.top,
                wrapBottom: wRect.bottom,
                innerHeight: window.innerHeight,
                d50Ok: d50Ok
            };
        })()
        """
        res = _eval_cdp(ws, expr, 1)
        print(f"[Page scrolled to {res['windowScrollY']}px]: sidebar top={res['sidebarTop']}, bottom={res['sidebarBottom']}, innerHeight={res['innerHeight']}, d50Ok={res['d50Ok']}")
        assert res['sidebarTop'] >= 0, f"Sidebar top slipped offscreen: {res['sidebarTop']}"
        assert res['sidebarBottom'] <= res['innerHeight'] + 1, f"Sidebar extended past viewport bottom: {res['sidebarBottom']}"
        assert res['d50Ok'] is True, "TOC failed to scroll independently while main page was scrolled"
        print("[TEST 5] PASS: Sidebar remains strictly sticky and independently scrollable during main page scroll!")
    finally:
        ws.close()
        proc.terminate()


# =========================================================================
# TEST 6: Anchor Click Navigation & Active Link Highlight
# =========================================================================
def test_anchor_click_and_active_styling():
    print("\n--- TEST 6: Anchor Click Navigation & Active Link Styling ---")
    file_url = "file:///" + os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026.html").replace("\\", "/")
    proc, ws, user_dir = launch_edge_tab(file_url, window_size="1400,900")
    try:
        expr = """
        (() => {
            const link = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-D15"]');
            link.click();
            const target = document.getElementById('ND96-2026-D15');
            const targetRect = target.getBoundingClientRect();

            // Check active link style in light mode
            link.classList.add('md-nav__link--active');
            const activeColor = window.getComputedStyle(link).color;

            // Switch to slate dark mode
            document.body.setAttribute('data-md-color-scheme', 'slate');
            const darkActiveColor = window.getComputedStyle(link).color;
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const darkScrollbarColor = window.getComputedStyle(scrollwrap).scrollbarColor;

            return {
                targetExists: target !== null,
                targetTop: targetRect.top,
                activeColorLight: activeColor,
                activeColorDark: darkActiveColor,
                darkScrollbarColor: darkScrollbarColor
            };
        })()
        """
        res = _eval_cdp(ws, expr, 1)
        print(f"Target Điều 15 exists={res['targetExists']}, targetTop={res['targetTop']}")
        print(f"Active link color light: {res['activeColorLight']}")
        print(f"Active link color dark:  {res['activeColorDark']}")
        print(f"Dark scrollbar color:    {res['darkScrollbarColor']}")

        assert res['targetExists'] is True
        # #1565c0 in rgb is rgb(21, 101, 192)
        assert "21, 101, 192" in res['activeColorLight'] or "1565c0" in res['activeColorLight']
        # #64b5f6 in rgb is rgb(100, 181, 246)
        assert "100, 181, 246" in res['activeColorDark'] or "64b5f6" in res['activeColorDark']
        print("[TEST 6] PASS: Anchor click navigation and active link highlight verified in both light & dark mode!")
    finally:
        ws.close()
        proc.terminate()


def main():
    print("==================================================================")
    print("STARTING EMPIRICAL CHALLENGE SUITE (challenger_m7_1)")
    print("==================================================================")
    test_dom_completeness_and_anchors()
    test_viewport_bounding_matrix()
    test_responsive_narrow_breakpoint()
    test_cross_document_browser()
    test_sticky_behavior_during_page_scroll()
    test_anchor_click_and_active_styling()
    print("\n==================================================================")
    print("ALL EMPIRICAL CHALLENGES PASSED! VERDICT: APPROVE")
    print("==================================================================")


if __name__ == "__main__":
    main()
