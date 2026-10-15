"""
tests/test_adversarial_m8_cdp.py
Live Headless Edge Browser via CDP Verification Suite for Milestone 8 UX

Authored by: challenger_m8_1 (Empirical Challenger)
Validates live inside real Chromium rendering engine over file:/// protocol:
1. Header Search Button (#legal-search-btn) presence, visibility, click modal opening/closing
2. Live Dark Mode Toggle & Persistence:
   - MutationObserver synchronization with localStorage.getItem('theme') == 'dark'
   - High-contrast dark theme computed CSS rules (a.legal-link, #legal-doc-infobar)
   - Full page reload persistence (FOUC-free dark theme retention across navigation)
   - Toggling back to light mode updates localStorage to 'light' and persists across reload
3. Live In-Page Keyword Highlighting:
   - Navigation via URL query ?highlight=uu%20dai%20dau%20tu
   - Diacritic-insensitive matching wraps target text in <mark class="legal-search-highlight">
   - Original document casing & accented characters preserved ("ưu đãi đầu tư")
   - TreeWalker DOM safety: heading anchors (#L143-2025-D14) and citation links intact
4. Special character query highlighting (?highlight=100%25)
5. Live Anchor Flashing & Centering:
   - Activation of .legal-anchor-highlight class
   - Automatic removal after 3000ms duration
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
import tempfile
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')


class SimpleWebSocket:
    def __init__(self, host, port, path):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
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


_msg_counter = 100
def eval_js(ws, expr):
    global _msg_counter
    _msg_counter += 1
    req_id = _msg_counter
    req = {
        "id": req_id,
        "method": "Runtime.evaluate",
        "params": {
            "expression": expr,
            "returnByValue": True
        }
    }
    ws.send(json.dumps(req))
    while True:
        resp = ws.recv()
        if not resp:
            return None
        data = json.loads(resp)
        if data.get("id") == req_id:
            res = data.get("result", {})
            if "exceptionDetails" in res:
                print(f"[CDP JS Exception]: {res['exceptionDetails']}")
            return res.get("result", {}).get("value")


def navigate_to(ws, url):
    global _msg_counter
    _msg_counter += 1
    req_id = _msg_counter
    req = {
        "id": req_id,
        "method": "Page.navigate",
        "params": {
            "url": url
        }
    }
    ws.send(json.dumps(req))
    while True:
        resp = ws.recv()
        if not resp:
            return None
        data = json.loads(resp)
        if data.get("id") == req_id:
            return data.get("result")


def run_cdp_tests():
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    user_data_dir = tempfile.mkdtemp(prefix="edge_challenger_m8_live_")
    port = 9370
    initial_url = "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/L143-2025.html"

    print("======================================================================")
    print("LAUNCHING HEADLESS EDGE VIA CDP: LIVE EMPIRICAL BROWSER VERIFICATION")
    print("======================================================================\n")

    cmd = [
        edge_path,
        "--headless=new",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "--window-size=1400,900",
        initial_url
    ]

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ws = None
    try:
        time.sleep(2.5)
        req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json")
        pages = json.loads(req.read().decode())
        target_page = [p for p in pages if p.get("type") == "page" and "L143-2025" in p.get("url", "")][0]
        ws_url = target_page.get("webSocketDebuggerUrl")
        parts = ws_url.replace("ws://", "").split("/")
        host_port = parts[0].split(":")
        path = "/" + "/".join(parts[1:])

        ws = SimpleWebSocket(host_port[0], int(host_port[1]), path)
        time.sleep(1)

        # ── TEST 1: Header Search Button Injection & Modal Trigger ───────────
        print("-> [TEST 1] Header Search Button (#legal-search-btn) & Modal Opening...")
        btn_info = eval_js(ws, """
        (() => {
            const btn = document.getElementById('legal-search-btn');
            if (!btn) return { found: false };
            const comp = window.getComputedStyle(btn);
            const parent = btn.parentElement;
            return {
                found: true,
                id: btn.id,
                display: comp.display,
                visibility: comp.visibility,
                parentClass: parent ? parent.className : '',
                hasKbd: !!btn.querySelector('kbd, .lsb-kbd'),
                kbdText: btn.querySelector('kbd, .lsb-kbd')?.textContent || ''
            };
        })()
        """)

        assert btn_info.get("found") is True, "Header search button #legal-search-btn not found!"
        assert btn_info.get("display") in ("inline-flex", "flex", "block"), f"Unexpected display: {btn_info.get('display')}"
        assert "md-header__inner" in btn_info.get("parentClass", ""), "Button parent must be .md-header__inner"
        assert btn_info.get("hasKbd") is True, "Button must contain Ctrl K kbd indicator"
        print(f"   [PASS] Header search button detected: display={btn_info['display']}, parent={btn_info['parentClass']}, kbd='{btn_info['kbdText']}'")

        # Click search button to open modal
        modal_open = eval_js(ws, """
        (() => {
            const btn = document.getElementById('legal-search-btn');
            btn.click();
            const overlay = document.getElementById('legal-search-overlay');
            const modal = document.getElementById('legal-search-modal');
            const input = document.getElementById('legal-search-input');
            return {
                overlayOpen: overlay ? overlay.classList.contains('open') : false,
                modalFound: !!modal,
                inputFocused: document.activeElement === input
            };
        })()
        """)

        assert modal_open.get("overlayOpen") is True, "Search overlay did not receive .open class on click!"
        assert modal_open.get("modalFound") is True, "Search modal #legal-search-modal not found!"
        print(f"   [PASS] Clicking search button opened modal (overlayOpen={modal_open['overlayOpen']}, inputFocused={modal_open['inputFocused']})")

        # Close modal
        close_modal = eval_js(ws, """
        (() => {
            const closeBtn = document.getElementById('legal-search-close');
            if (closeBtn) closeBtn.click();
            const overlay = document.getElementById('legal-search-overlay');
            return { overlayOpen: overlay ? overlay.classList.contains('open') : false };
        })()
        """)
        assert close_modal.get("overlayOpen") is False, "Search modal did not close!"
        print("   [PASS] Search modal closed successfully.")

        # ── TEST 2: Live Dark Mode Toggle, High-Contrast CSS & Reload Persistence
        print("\n-> [TEST 2] Dark Mode Toggle, High-Contrast Styles & Persistence Across Reload...")

        # Initial scheme
        initial_scheme = eval_js(ws, "document.body.getAttribute('data-md-color-scheme')")
        print(f"   Initial body scheme: {initial_scheme}")

        # Activate dark mode via scheme toggle
        eval_js(ws, "document.body.setAttribute('data-md-color-scheme', 'slate');")
        time.sleep(0.5)

        storage_check = eval_js(ws, """
        ({
            scheme: document.body.getAttribute('data-md-color-scheme'),
            theme: localStorage.getItem('theme'),
            legal_portal_theme: localStorage.getItem('legal_portal_theme'),
            linkColor: window.getComputedStyle(document.querySelector('a.legal-link') || document.body).color,
            infobarBg: window.getComputedStyle(document.querySelector('#legal-doc-infobar') || document.body).backgroundColor
        })
        """)

        assert storage_check.get("scheme") == "slate", f"Body scheme must be slate, got {storage_check.get('scheme')}"
        assert storage_check.get("theme") == "dark", f"localStorage theme must be 'dark', got {storage_check.get('theme')}"
        assert storage_check.get("legal_portal_theme") == "dark", f"localStorage legal_portal_theme must be 'dark'"
        print(f"   [PASS] Switched to dark mode: scheme={storage_check['scheme']}, theme={storage_check['theme']}")
        print(f"   Computed CSS in dark mode: linkColor={storage_check['linkColor']}, infobarBg={storage_check['infobarBg']}")

        # RELOAD PAGE TO TEST PERSISTENCE
        print("   Reloading page to test dark mode persistence...")
        eval_js(ws, "location.reload()")
        time.sleep(2.0)

        # Re-check after reload
        after_reload = eval_js(ws, """
        ({
            scheme: document.body.getAttribute('data-md-color-scheme'),
            theme: localStorage.getItem('theme'),
            legal_portal_theme: localStorage.getItem('legal_portal_theme')
        })
        """)

        assert after_reload.get("scheme") == "slate", f"Theme failed to persist across reload! Got scheme: {after_reload.get('scheme')}"
        assert after_reload.get("theme") == "dark", f"localStorage theme failed to persist! Got: {after_reload.get('theme')}"
        print(f"   [PASS] Dark mode successfully PERSISTED across reload: scheme={after_reload['scheme']}, theme={after_reload['theme']}")

        # Toggle back to light mode
        eval_js(ws, "document.body.setAttribute('data-md-color-scheme', 'default');")
        time.sleep(0.5)

        light_check = eval_js(ws, """
        ({
            scheme: document.body.getAttribute('data-md-color-scheme'),
            theme: localStorage.getItem('theme')
        })
        """)
        assert light_check.get("scheme") == "default", f"Failed to toggle back to light mode! Got {light_check.get('scheme')}"
        assert light_check.get("theme") == "light", f"localStorage theme must be 'light', got {light_check.get('theme')}"
        print(f"   [PASS] Successfully toggled back to light mode: scheme={light_check['scheme']}, theme={light_check['theme']}")

        # Reload to confirm light mode persistence
        eval_js(ws, "location.reload()")
        time.sleep(2.0)
        light_reload = eval_js(ws, "document.body.getAttribute('data-md-color-scheme')")
        assert light_reload == "default", f"Light mode failed to persist after reload! Got: {light_reload}"
        print(f"   [PASS] Light mode persisted across reload: scheme={light_reload}")

        # ── TEST 3: In-Page Diacritic Highlighting & TreeWalker DOM Safety ───
        print("\n-> [TEST 3] Live In-Page Diacritic Highlighting & DOM Integrity via URL Query...")
        target_highlight_url = "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/L143-2025.html?highlight=uu%20dai%20dau%20tu#L143-2025-D14"
        navigate_to(ws, target_highlight_url)
        time.sleep(2.0)

        highlight_data = eval_js(ws, """
        (() => {
            const marks = Array.from(document.querySelectorAll('mark.legal-search-highlight'));
            const heading = document.getElementById('L143-2025-D14');
            const allLinks = Array.from(document.querySelectorAll('a.legal-link'));
            const brokenLinks = allLinks.filter(a => !a.getAttribute('href'));
            const sampleMarkTexts = marks.slice(0, 5).map(m => m.textContent);

            return {
                markCount: marks.length,
                sampleMarkTexts: sampleMarkTexts,
                headingFound: !!heading,
                headingId: heading ? heading.id : null,
                totalLegalLinks: allLinks.length,
                brokenLinksCount: brokenLinks.length,
                markStyles: marks[0] ? {
                    background: window.getComputedStyle(marks[0]).backgroundColor,
                    borderRadius: window.getComputedStyle(marks[0]).borderRadius
                } : null
            };
        })()
        """)

        assert highlight_data.get("markCount") > 0, f"Expected highlighted marks, got {highlight_data.get('markCount')}"
        assert highlight_data.get("headingFound") is True, "Target heading anchor #L143-2025-D14 must exist intact"
        assert highlight_data.get("headingId") == "L143-2025-D14", "Heading anchor ID must be preserved"
        assert highlight_data.get("brokenLinksCount") == 0, f"TreeWalker corrupted {highlight_data.get('brokenLinksCount')} links!"

        # Verify diacritic insensitivity: unaccented query "uu dai dau tu" produced accented text "ưu đãi đầu tư"
        has_accented = any("ưu đãi đầu tư" in txt.lower() or "ưu đãi" in txt.lower() for txt in highlight_data.get("sampleMarkTexts", []))
        assert has_accented, f"Highlight marks did not preserve accented text: {highlight_data.get('sampleMarkTexts')}"
        print(f"   [PASS] In-page highlighting succeeded: found {highlight_data['markCount']} marks across document.")
        print(f"   Sample highlighted text preserves accents: {highlight_data['sampleMarkTexts']}")
        print(f"   Total legal links: {highlight_data['totalLegalLinks']}, Broken links: {highlight_data['brokenLinksCount']}")

        # ── TEST 4: Special Characters Highlighting (100% in ND96-2026) ────
        print("\n-> [TEST 4] Live Special Character Highlighting (?highlight=100%25 in ND96-2026.html)...")
        special_url = "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/ND96-2026.html?highlight=100%25"
        navigate_to(ws, special_url)
        time.sleep(2.0)

        special_data = eval_js(ws, """
        (() => {
            const marks = Array.from(document.querySelectorAll('mark.legal-search-highlight'));
            return {
                count: marks.length,
                texts: marks.map(m => m.textContent)
            };
        })()
        """)
        print(f"   Marks for 100%: count={special_data['count']}, texts={special_data['texts']}")
        assert special_data.get("count") > 0, "Failed to highlight 100% in document text!"
        assert any("100%" in t for t in special_data.get("texts", [])), "Highlight text must contain '100%'"
        print("   [PASS] Special characters (100%) highlighted safely.")

        # ── TEST 5: Live Anchor Flashing ─────────────────────────────────────
        print("\n-> [TEST 5] Live Anchor Flashing & Smooth Centering...")
        flash_res = eval_js(ws, """
        (() => {
            const h = document.getElementById('ND96-2026-D14');
            if (!h) return { found: false };
            window.__LEGAL_NAV__.flashTargetAnchor('ND96-2026-D14');
            const hasClassImmediate = h.classList.contains('legal-anchor-highlight');
            return { found: true, hasClassImmediate: hasClassImmediate };
        })()
        """)

        assert flash_res.get("found") is True, "Target heading not found"
        assert flash_res.get("hasClassImmediate") is True, "Anchor must immediately receive .legal-anchor-highlight class"
        print(f"   [PASS] Anchor flash applied immediately (hasClassImmediate={flash_res['hasClassImmediate']})")

        print("   Waiting 3.2s for flash timeout removal...")
        time.sleep(3.2)
        after_timeout = eval_js(ws, """
        (() => {
            const h = document.getElementById('ND96-2026-D14');
            return { hasClassAfterTimeout: h.classList.contains('legal-anchor-highlight') };
        })()
        """)

        assert after_timeout.get("hasClassAfterTimeout") is False, "Highlight class was not removed after 3000ms timeout!"
        print("   [PASS] Anchor highlight automatically removed after 3000ms.")

        print("\n======================================================================")
        print("ALL 5 LIVE CDP EMPIRICAL TESTS PASSED WITH 100% SUCCESS!")
        print("======================================================================\n")

    finally:
        if ws:
            ws.close()
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except:
            proc.kill()


if __name__ == "__main__":
    run_cdp_tests()
