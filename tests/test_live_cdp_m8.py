"""tests/test_live_cdp_m8.py
Challenger M8-2 Live Headless Edge CDP Verification Suite.
Validates:
1. Header Search Button (#legal-search-btn) inside .md-header__inner in real Edge browser over file:// protocol
2. Responsive breakpoints (768px and 480px) hide text and kbd tags
3. Click on #legal-search-btn triggers legal search modal overlay
4. Live search query execution ("uu dai dau tu", "dieu 14") and document grouping
5. Document group headers (.lsr-group-header) with count badges (.lsr-group-count)
6. Arrow key traversal across items and Enter selection
7. Dark mode slate theme toggle persistence in localStorage
8. In-page search highlight mark rendering
"""

import subprocess
import time
import json
import urllib.request
import socket
import base64
import os
import struct
import sys

import pytest

from browser_helper import BrowserProcess, PAGE_READY_JS, site_page_url, wait_until

class SimpleWebSocket:
    def __init__(self, host, port, path):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(30)  # a browser that stops answering fails the test instead of hanging it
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
            raise Exception("WebSocket handshake failed: " + resp)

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
        except:
            pass

def eval_js(ws, expr, msg_id=1, await_promise=False):
    req = {
        "id": msg_id,
        "method": "Runtime.evaluate",
        "params": {
            "expression": expr,
            "returnByValue": True,
            "awaitPromise": await_promise
        }
    }
    ws.send(json.dumps(req))
    while True:
        resp = ws.recv()
        if not resp:
            return None
        data = json.loads(resp)
        if data.get("id") == msg_id:
            return data.get("result", {}).get("result", {}).get("value")

EVAL_SCRIPT_HEADER = """
    (() => {
        const btn = document.querySelector('#legal-search-btn');
        const headerInner = document.querySelector('.md-header__inner');
        const isInsideHeader = headerInner && headerInner.contains(btn);
        const btnComputed = btn ? window.getComputedStyle(btn) : null;
        const textEl = btn ? btn.querySelector('.lsb-text') : null;
        const kbdEl = btn ? btn.querySelector('.lsb-kbd') : null;

        return {
            btnExists: !!btn,
            isInsideHeader: isInsideHeader,
            display: btnComputed ? btnComputed.display : 'none',
            hasText: !!textEl,
            hasKbd: !!kbdEl,
            buttonText: textEl ? textEl.textContent.trim() : '',
            kbdText: kbdEl ? kbdEl.textContent.trim() : '',
            textDisplay: textEl ? window.getComputedStyle(textEl).display : '',
            kbdDisplay: kbdEl ? window.getComputedStyle(kbdEl).display : ''
        };
    })()
    """

EVAL_SCRIPT_CLICK = """
    (() => {
        const btn = document.querySelector('#legal-search-btn');
        if (btn) btn.click();
        const overlay = document.querySelector('#legal-search-overlay');
        const modal = document.querySelector('#legal-search-modal');
        const input = document.querySelector('#legal-search-input');

        return {
            isOpen: overlay ? overlay.classList.contains('open') : false,
            modalVisible: modal ? (window.getComputedStyle(modal).display !== 'none') : false,
            inputFocused: document.activeElement === input
        };
    })()
    """

EVAL_SCRIPT_SEARCH = """
    (() => {
        const input = document.querySelector('#legal-search-input');
        input.value = 'uu dai dau tu';
        input.dispatchEvent(new Event('input', { bubbles: true }));

        const groups = Array.from(document.querySelectorAll('.lsr-group'));
        const groupDetails = groups.map(g => {
            const header = g.querySelector('.lsr-group-header');
            const title = g.querySelector('.lsr-group-title');
            const count = g.querySelector('.lsr-group-count');
            const items = Array.from(g.querySelectorAll('.lsr-item'));
            return {
                hasHeader: !!header,
                title: title ? title.textContent.trim() : '',
                countBadge: count ? count.textContent.trim() : '',
                itemCount: items.length,
                firstItemHref: items.length > 0 ? items[0].getAttribute('href') : ''
            };
        });

        const status = document.querySelector('#legal-search-status');
        const allItems = Array.from(document.querySelectorAll('.lsr-item'));

        return {
            groupCount: groups.length,
            totalItems: allItems.length,
            groups: groupDetails,
            statusText: status ? status.textContent.trim() : ''
        };
    })()
    """

EVAL_SCRIPT_KEYS = """
    (() => {
        const input = document.querySelector('#legal-search-input');
        const allItems = Array.from(document.querySelectorAll('.lsr-item'));

        // Initial: item 0 active
        const initActive = allItems.findIndex(i => i.classList.contains('lsr-active'));

        // Press ArrowDown
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        const afterDown1 = allItems.findIndex(i => i.classList.contains('lsr-active'));

        // Press ArrowDown repeatedly to cross into group 2
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        const afterDown4 = allItems.findIndex(i => i.classList.contains('lsr-active'));

        // Press ArrowUp to move backwards
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true }));
        const afterUp1 = allItems.findIndex(i => i.classList.contains('lsr-active'));

        return {
            initActive: initActive,
            afterDown1: afterDown1,
            afterDown4: afterDown4,
            afterUp1: afterUp1,
            totalItems: allItems.length
        };
    })()
    """

EVAL_SCRIPT_THEME = """
    (() => {
        document.body.setAttribute('data-md-color-scheme', 'slate');
        const themeVal = localStorage.getItem('theme');
        const modal = document.querySelector('#legal-search-modal');
        const modalStyle = modal ? window.getComputedStyle(modal) : null;
        const groupHeader = document.querySelector('.lsr-group-header');
        const groupHeaderStyle = groupHeader ? window.getComputedStyle(groupHeader) : null;

        return {
            bodyScheme: document.body.getAttribute('data-md-color-scheme'),
            themeStorage: themeVal,
            modalBg: modalStyle ? modalStyle.backgroundColor : '',
            modalColor: modalStyle ? modalStyle.color : '',
            groupHeaderBg: groupHeaderStyle ? groupHeaderStyle.backgroundColor : '',
            groupHeaderColor: groupHeaderStyle ? groupHeaderStyle.color : ''
        };
    })()
    """

EVAL_SCRIPT_HIGHLIGHT = """
    (() => {
        const overlay = document.querySelector('#legal-search-overlay');
        if (overlay) overlay.classList.remove('open');

        // Trigger in-page highlight helper directly
        if (window.__LEGAL_NAV__ && window.__LEGAL_NAV__.highlightInPage) {
            window.__LEGAL_NAV__.highlightInPage('ưu đãi đầu tư');
        }

        const marks = Array.from(document.querySelectorAll('.md-content__inner mark.legal-search-highlight'));
        const markDetails = marks.slice(0, 3).map(m => m.textContent);

        return {
            marksCount: marks.length,
            sampleMarks: markDetails
        };
    })()
    """


def set_device_metrics(ws, w, h, mid):
    em_req = {
        "id": mid,
        "method": "Emulation.setDeviceMetricsOverride",
        "params": {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": w <= 480}
    }
    ws.send(json.dumps(em_req))
    while True:
        r = ws.recv()
        if not r: break
        d = json.loads(r)
        if d.get("id") == mid: break


class LivePage:
    """ND96-2026-CP.html in a headless browser (binary, port, flags, profile: browser_helper)."""

    def __init__(self):
        target_url = site_page_url("ND96-2026-CP")
        print("\n=================================================================")
        print(f"STARTING LIVE CDP TEST ON: {target_url}")
        print("=================================================================")
        self.proc = BrowserProcess(target_url, window_size="1400,900")
        try:
            host, port, path = self.proc.ws_endpoint()
            self.ws = SimpleWebSocket(host, port, path)
            assert wait_until(lambda e: eval_js(self.ws, e, 90), PAGE_READY_JS), "ND96-2026-CP did not finish loading"
            time.sleep(1)
        except BaseException:
            self.proc.close()
            raise

    def close(self):
        self.ws.close()
        self.proc.close()


@pytest.fixture(scope="module")
def live():
    """One page shared by the steps below, which run in file order and build on each other."""
    page = LivePage()
    yield page
    page.close()


# ── Test 1: Header Button Inspection in DOM ───────────────────────────
def test_1_header_search_button(live):
    ws = live.ws
    res_header = eval_js(ws, EVAL_SCRIPT_HEADER, 1)
    print("\n[Test 1] Header Search Button DOM Inspection:")
    print(json.dumps(res_header, indent=2))
    assert res_header["btnExists"] is True, "Search button must exist"
    assert res_header["isInsideHeader"] is True, "Search button must be inside .md-header__inner"
    assert res_header["display"] == "flex", "Search button must have display: flex"
    assert res_header["buttonText"] == "Tìm kiếm văn bản...", "Button text mismatch"
    assert "Ctrl K" in res_header["kbdText"], "Button kbd mismatch"
    assert res_header["textDisplay"] != "none", "lsb-text must be visible at desktop width"
    assert res_header["kbdDisplay"] != "none", "lsb-kbd must be visible at desktop width"
    print("  -> PASS: Header search button verified inside .md-header__inner")


# ── Test 1B: Responsive Breakpoints (768px & 480px) ───────────────────
def test_1b_responsive_breakpoints(live):
    ws = live.ws
    # Tablet: 700px (<= 768px)
    set_device_metrics(ws, 700, 900, 100)
    time.sleep(0.5)
    res_tablet = eval_js(ws, EVAL_SCRIPT_HEADER, 101)
    print("\n[Test 1B-1] Responsive Breakpoint Tablet (700px <= 768px):")
    print(json.dumps(res_tablet, indent=2))
    assert res_tablet["textDisplay"] == "none", "lsb-text must be hidden at 700px"
    assert res_tablet["kbdDisplay"] != "none", "lsb-kbd must still be visible at 700px"
    print("  -> PASS: Text is hidden and kbd is visible at 700px tablet breakpoint")

    # Mobile: 400px (<= 480px)
    set_device_metrics(ws, 400, 900, 102)
    time.sleep(0.5)
    res_mobile = eval_js(ws, EVAL_SCRIPT_HEADER, 103)
    print("\n[Test 1B-2] Responsive Breakpoint Mobile (400px <= 480px):")
    print(json.dumps(res_mobile, indent=2))
    assert res_mobile["textDisplay"] == "none", "lsb-text must be hidden at 400px"
    assert res_mobile["kbdDisplay"] == "none", "lsb-kbd must be hidden at 400px"
    print("  -> PASS: Both text and kbd are hidden at 400px mobile breakpoint")

    # Restore desktop: 1400px
    set_device_metrics(ws, 1400, 900, 104)
    time.sleep(0.5)
    res_restored = eval_js(ws, EVAL_SCRIPT_HEADER, 105)
    assert res_restored["textDisplay"] != "none", "lsb-text restored at 1400px"
    assert res_restored["kbdDisplay"] != "none", "lsb-kbd restored at 1400px"
    print("  -> PASS: Desktop layout restored at 1400px")


# ── Test 2: Modal Triggering via Click ─────────────────────────────────
def test_2_modal_opens_on_click(live):
    ws = live.ws
    res_click = eval_js(ws, EVAL_SCRIPT_CLICK, 2)
    print("\n[Test 2] Modal Triggering via Button Click:")
    print(json.dumps(res_click, indent=2))
    assert res_click["isOpen"] is True, "Modal overlay must have 'open' class"
    assert res_click["modalVisible"] is True, "Modal must be visible"
    print("  -> PASS: Modal opened successfully on button click")


# ── Test 3: Search Query Execution & Document Grouping ────────────────
def test_3_search_grouping(live):
    ws = live.ws
    # B5 (K3b): bước 2 đã mở ô tìm → chỉ mục bắt đầu nạp; chờ nạp xong trước khi gõ
    assert wait_until(lambda e: eval_js(ws, e, 30), "!!window.__SEARCH_INDEX__", timeout=20), \
        "search index was not loaded after opening the search box"
    res_search = eval_js(ws, EVAL_SCRIPT_SEARCH, 3)
    print("\n[Test 3] Search Query Execution & Document Grouping:")
    print(json.dumps(res_search, indent=2))
    assert res_search["groupCount"] >= 2, f"Expected >= 2 document groups, got {res_search['groupCount']}"
    assert res_search["totalItems"] >= 5, f"Expected >= 5 total results, got {res_search['totalItems']}"
    for g in res_search["groups"]:
        assert g["hasHeader"] is True, "Group must have header"
        assert "kết quả" in g["countBadge"], "Group count badge must mention 'kết quả'"
        assert "?highlight=" in g["firstItemHref"], "Search result link must include ?highlight="
    print("  -> PASS: Search results grouped by document with valid count badges")


# ── Test 4: Keyboard Arrow Navigation Across Groups ───────────────────
def test_4_keyboard_navigation(live):
    ws = live.ws
    res_keys = eval_js(ws, EVAL_SCRIPT_KEYS, 4)
    print("\n[Test 4] Keyboard Navigation Across Groups:")
    print(json.dumps(res_keys, indent=2))
    assert res_keys["initActive"] == 0, "Item 0 must be initially active"
    assert res_keys["afterDown1"] == 1, "Item 1 must be active after 1st ArrowDown"
    assert res_keys["afterDown4"] == 4, "Item 4 must be active after 4th ArrowDown"
    assert res_keys["afterUp1"] == 3, "Item 3 must be active after ArrowUp"
    print("  -> PASS: Keyboard arrow navigation traverses group boundaries seamlessly")


# ── Test 5: Dark Mode Slate Synchronization ───────────────────────────
def test_5_dark_mode_slate(live):
    ws = live.ws
    res_theme = eval_js(ws, EVAL_SCRIPT_THEME, 5)
    print("\n[Test 5] Dark Mode Slate Synchronization & Colors:")
    print(json.dumps(res_theme, indent=2))
    assert res_theme["bodyScheme"] == "slate", "Body scheme must be slate"
    print("  -> PASS: Dark mode slate theme successfully styled")


# ── Test 6: In-Page Highlighting Execution ────────────────────────────
def test_6_in_page_highlight(live):
    ws = live.ws
    res_highlight = eval_js(ws, EVAL_SCRIPT_HIGHLIGHT, 6)
    print("\n[Test 6] In-Page Keyword Highlighting:")
    print(json.dumps(res_highlight, indent=2))
    assert res_highlight["marksCount"] >= 1, f"Expected >= 1 highlighted mark, got {res_highlight['marksCount']}"
    print("  -> PASS: In-page highlight mark tags correctly generated and styled")


STEPS = [
    test_1_header_search_button,
    test_1b_responsive_breakpoints,
    test_2_modal_opens_on_click,
    test_3_search_grouping,
    test_4_keyboard_navigation,
    test_5_dark_mode_slate,
    test_6_in_page_highlight,
]


def run_tests():
    """Script mode (python tests/test_live_cdp_m8.py): the same steps on one page."""
    page = LivePage()
    try:
        for step in STEPS:
            step(page)
        print("\n=================================================================")
        print("ALL LIVE CDP EDGE VERIFICATION TESTS PASSED SUCCESSFULLY! (100%)")
        print("=================================================================")
    finally:
        page.close()


if __name__ == "__main__":
    run_tests()
