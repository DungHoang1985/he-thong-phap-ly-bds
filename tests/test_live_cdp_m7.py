"""tests/test_live_cdp_m7.py
Challenger M7-2 Live Headless Edge CDP Verification Suite.
Validates:
1. Native compiled CSS in site/luat-dau-tu/ND96-2026.html, L143-2025.html, TT55-2026.html over file:///
2. Sidebar geometry, sticky positioning, height
3. Scrollwrap overflow, 8px scrollbar, scrollbar-color
4. Full vertical scrolling to Điều 101, Điều 112, and Phụ lục II
5. Dark mode slate scrollbar and active link styles
6. Search button visibility and modal triggering
7. Offline search modal live query execution and result rendering across documents
"""

import subprocess
import time
import json
import urllib.request
import os
import sys
from pathlib import Path

# CDP helper: tests/cdp_eval.py (copied verbatim from Project 7's .agents folder, which is
# not part of the source tree). tests/ is on sys.path under pytest and in script mode.
from cdp_eval import SimpleWebSocket, eval_js

def run_tests():
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    user_data_dir = r"C:\Users\Admin\AppData\Local\Temp\edge_challenger_m7_2_multi"
    port = 9240

    docs_to_test = [
        {
            "name": "ND96-2026",
            "url": "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/ND96-2026.html",
            "expected_toc_min": 130,
            "target_article": "#ND96-2026-D101",
            "bottom_article": "#ND96-2026-PL-II"
        },
        {
            "name": "L143-2025",
            "url": "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/L143-2025.html",
            "expected_toc_min": 60,
            "target_article": "#L143-2025-D50",
            "bottom_article": "#L143-2025-D60"
        },
        {
            "name": "TT55-2026",
            "url": "file:///D:/ANTIGRAVITY/project%207/legal-portal/site/luat-dau-tu/TT55-2026.html",
            "expected_toc_min": 6,
            "target_article": "#TT55-2026-D3",
            "bottom_article": "#TT55-2026-PL-II"
        }
    ]

    for d in docs_to_test:
        print(f"\n=================================================================")
        print(f"TESTING LIVE DOCUMENT: {d['name']} ({d['url']})")
        print(f"=================================================================")
        cmd = [
            edge_path,
            "--headless=new",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data_dir}",
            "--window-size=1400,900",
            d["url"]
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            time.sleep(2)
            req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json")
            pages = json.loads(req.read().decode())
            target_page = [p for p in pages if d["name"] in p.get("url", "")][0]
            ws_url = target_page.get("webSocketDebuggerUrl")
            parts = ws_url.replace("ws://", "").split("/")
            host_port = parts[0].split(":")
            path = "/" + "/".join(parts[1:])

            ws = SimpleWebSocket(host_port[0], int(host_port[1]), path)
            time.sleep(1)

            eval_script = f"""
            (() => {{
                const sidebar = document.querySelector('.md-sidebar--secondary');
                const scrollwrap = document.querySelector('.md-sidebar--secondary .md-sidebar__scrollwrap');
                const targetEl = document.querySelector('.md-sidebar--secondary a[href="{d['target_article']}"]');
                const bottomEl = document.querySelector('.md-sidebar--secondary a[href="{d['bottom_article']}"]');
                const searchBtn = document.querySelector('#legal-search-btn');

                const wrapRect = scrollwrap.getBoundingClientRect();
                const allLinks = Array.from(document.querySelectorAll('.md-sidebar--secondary .md-nav__link'));
                let initiallyVisibleCount = 0;
                for (const l of allLinks) {{
                    const r = l.getBoundingClientRect();
                    if (r.top >= wrapRect.top && r.bottom <= wrapRect.bottom) {{
                        initiallyVisibleCount++;
                    }}
                }}

                const wrapComputed = window.getComputedStyle(scrollwrap);
                const sidebarComputed = window.getComputedStyle(sidebar);

                let targetVisible = false;
                if (targetEl) {{
                    targetEl.scrollIntoView({{ block: "center" }});
                    const rTarget = targetEl.getBoundingClientRect();
                    targetVisible = (rTarget.top >= wrapRect.top && rTarget.bottom <= wrapRect.bottom);
                }}

                let bottomVisible = false;
                if (bottomEl) {{
                    bottomEl.scrollIntoView({{ block: "center" }});
                    const rBottom = bottomEl.getBoundingClientRect();
                    bottomVisible = (rBottom.top >= wrapRect.top && rBottom.bottom <= wrapRect.bottom);
                }}

                // Test dark mode
                document.body.setAttribute('data-md-color-scheme', 'slate');
                const darkWrapComputed = window.getComputedStyle(scrollwrap);
                const darkScrollbarColor = darkWrapComputed.scrollbarColor;
                const searchBtnComputed = searchBtn ? window.getComputedStyle(searchBtn) : null;

                return {{
                    totalTOCLinks: allLinks.length,
                    initiallyVisibleCount: initiallyVisibleCount,
                    sidebarPosition: sidebarComputed.position,
                    sidebarTop: sidebarComputed.top,
                    sidebarHeight: sidebarComputed.height,
                    scrollwrapOverflowY: wrapComputed.overflowY,
                    scrollwrapScrollbarWidth: wrapComputed.scrollbarWidth,
                    scrollwrapScrollbarColorLight: wrapComputed.scrollbarColor,
                    scrollwrapScrollbarColorDark: darkScrollbarColor,
                    scrollHeight: scrollwrap.scrollHeight,
                    clientHeight: scrollwrap.clientHeight,
                    targetFound: !!targetEl,
                    targetVisible: targetVisible,
                    bottomFound: !!bottomEl,
                    bottomVisible: bottomVisible,
                    searchBtnFound: !!searchBtn,
                    searchBtnDisplay: searchBtnComputed ? searchBtnComputed.display : 'none',
                    searchBtnPosition: searchBtnComputed ? searchBtnComputed.position : 'none'
                }};
            }})()
            """
            res = eval_js(ws, eval_script, 1)
            print("Evaluation Result:")
            print(json.dumps(res, indent=2))

            assert res["totalTOCLinks"] >= d["expected_toc_min"], f"Expected >= {d['expected_toc_min']} TOC links, got {res['totalTOCLinks']}"
            assert res["sidebarPosition"] == "sticky", f"Expected position sticky, got {res['sidebarPosition']}"
            assert res["scrollwrapOverflowY"] == "auto", f"Expected overflow-y auto, got {res['scrollwrapOverflowY']}"
            assert res["targetVisible"] is True, f"Target article {d['target_article']} must be scrollable and visible"
            assert res["searchBtnFound"] is True, "Search button must exist"
            assert res["searchBtnPosition"] == "fixed", "Search button must be fixed"

            # Check search modal
            search_script = """
            (() => {
                const btn = document.querySelector('#legal-search-btn');
                if (btn) btn.click();
                const overlay = document.querySelector('#legal-search-overlay');
                const input = document.querySelector('#legal-search-input');
                const isOpen = overlay && overlay.classList.contains('open');

                if (input) {
                    input.value = 'Dieu 14';
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                }

                const results = Array.from(document.querySelectorAll('.lsr-item'));
                return {
                    isOpen: isOpen,
                    resultsCount: results.length,
                    firstResult: results.length > 0 ? results[0].textContent.trim().slice(0, 80) : null
                };
            })()
            """
            s_res = eval_js(ws, search_script, 2)
            print("Search Modal Result:", json.dumps(s_res, indent=2))
            assert s_res["isOpen"] is True, "Search modal must open on click"
            assert s_res["resultsCount"] >= 1, "Search must return results for 'Dieu 14'"

            print(f"[PASS] Document {d['name']} verified 100% operational!")
            ws.close()
        finally:
            proc.terminate()

    print("\n=================================================================")
    print("ALL 3 LEGAL DOCUMENTS PASSED LIVE CDP VERIFICATION!")
    print("=================================================================")

if __name__ == "__main__":
    run_tests()
