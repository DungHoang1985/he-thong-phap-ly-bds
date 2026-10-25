import json
import time
import socket
import base64
import os
import struct

from browser_helper import BrowserProcess, site_page_url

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
        self.sock.close()

def eval_js(ws, expr, msg_id=1):
    req = {
        "id": msg_id,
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
        if data.get("id") == msg_id:
            return data.get("result", {}).get("result", {}).get("value")

def main():
    # Manual layout probe (python tests/cdp_eval.py). Importing this module only provides
    # SimpleWebSocket and eval_js; the browser, port and profile come from browser_helper.
    proc = BrowserProcess(site_page_url("ND96-2026-CP"), window_size="1400,900")
    try:
        host, port, path = proc.ws_endpoint()
        ws = SimpleWebSocket(host, port, path)
    
        # Wait for page to fully load and Material JS to run
        time.sleep(1)
    
        js_query = """
        (() => {
            const sidebar = document.querySelector('.md-sidebar--secondary');
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const lastLink = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-CP-D112"]');
            const link101 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-CP-D101"]');
        
            return {
                sidebarStyle: sidebar ? {
                    display: window.getComputedStyle(sidebar).display,
                    position: window.getComputedStyle(sidebar).position,
                    top: window.getComputedStyle(sidebar).top,
                    height: window.getComputedStyle(sidebar).height,
                    inlineHeight: sidebar.style.height,
                    inlineTop: sidebar.style.top,
                    rect: sidebar.getBoundingClientRect()
                } : null,
                scrollwrapStyle: scrollwrap ? {
                    height: window.getComputedStyle(scrollwrap).height,
                    maxHeight: window.getComputedStyle(scrollwrap).maxHeight,
                    overflowY: window.getComputedStyle(scrollwrap).overflowY,
                    scrollHeight: scrollwrap.scrollHeight,
                    clientHeight: scrollwrap.clientHeight,
                    inlineHeight: scrollwrap.style.height
                } : null,
                hasD112: !!lastLink,
                hasD101: !!link101,
                totalLinks: document.querySelectorAll('.md-sidebar--secondary .md-nav__link').length
            };
        })()
        """
    
        res = eval_js(ws, js_query, 1)
        print("Initial Layout:", json.dumps(res, indent=2))
    
        # Now test scrolling the scrollwrap specifically to Điều 101
        scroll_test = """
        (() => {
            const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
            const link101 = document.querySelector('.md-sidebar--secondary a[href="#ND96-2026-CP-D101"]');
            if (!scrollwrap || !link101) return { error: "no scrollwrap or link101" };
        
            link101.scrollIntoView({ block: "center" });
        
            const wrapRect = {
                top: scrollwrap.getBoundingClientRect().top,
                bottom: scrollwrap.getBoundingClientRect().bottom,
                height: scrollwrap.getBoundingClientRect().height
            };
            const r101 = {
                top: link101.getBoundingClientRect().top,
                bottom: link101.getBoundingClientRect().bottom,
                text: link101.textContent.trim()
            };
        
            return {
                scrollTop: scrollwrap.scrollTop,
                maxScroll: scrollwrap.scrollHeight - scrollwrap.clientHeight,
                is101Visible: (r101.top >= wrapRect.top && r101.bottom <= wrapRect.bottom),
                r101: r101,
                wrapRect: wrapRect
            };
        })()
        """
        res_scroll = eval_js(ws, scroll_test, 2)
        print("Scroll to D101:", json.dumps(res_scroll, indent=2))
    
        ws.close()
    finally:
        proc.close()


if __name__ == "__main__":
    main()
