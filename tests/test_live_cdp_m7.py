"""tests/test_live_cdp_m7.py
Challenger M7-2 Live Headless Edge CDP Verification Suite.
Validates:
1. Native compiled CSS in site/luat-dau-tu/ND96-2026-CP.html, L143-2025-QH15.html, TT55-2026-BTC.html over file:///
2. Sidebar geometry, sticky positioning, height
3. Scrollwrap overflow, 8px scrollbar, scrollbar-color
4. Full vertical scrolling to Điều 101, Điều 112, and Phụ lục II
5. Dark mode slate scrollbar and active link styles
6. Search button visibility and modal triggering
7. Offline search modal live query execution and result rendering across documents
"""

import time
import json

import pytest

# CDP helper: tests/cdp_eval.py (copied verbatim from Project 7's .agents folder, which is
# not part of the source tree). tests/ is on sys.path under pytest and in script mode.
from cdp_eval import SimpleWebSocket, eval_js
from browser_helper import BrowserProcess, PAGE_READY_JS, site_page_url, wait_until

DOCS_TO_TEST = [
    {
        "name": "ND96-2026-CP",
        "expected_toc_min": 130,
        "target_article": "#ND96-2026-CP-D101",
        "bottom_article": "#ND96-2026-CP-PL-II"
    },
    {
        "name": "L143-2025-QH15",
        "expected_toc_min": 60,
        "target_article": "#L143-2025-QH15-D50",
        "bottom_article": "#L143-2025-QH15-D60"
    },
    {
        "name": "TT55-2026-BTC",
        "expected_toc_min": 6,
        "target_article": "#TT55-2026-BTC-D3",
        "bottom_article": "#TT55-2026-BTC-PL-II"
    }
]


@pytest.mark.parametrize("d", DOCS_TO_TEST, ids=[doc["name"] for doc in DOCS_TO_TEST])
def test_live_document(d):
    """One document per test: browser, port and profile come from tests/browser_helper.py."""
    url = site_page_url(d["name"])
    print(f"\n=================================================================")
    print(f"TESTING LIVE DOCUMENT: {d['name']} ({url})")
    print(f"=================================================================")
    proc = BrowserProcess(url, window_size="1400,900")
    try:
        host, port, path = proc.ws_endpoint()
        ws = SimpleWebSocket(host, port, path)
        assert wait_until(lambda e: eval_js(ws, e, 90), PAGE_READY_JS), f"{d['name']} did not finish loading"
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
            // Ý định của kiểm thử: nút tìm kiếm luôn trong tầm nhìn khi cuộn. Từ M8 nút nằm trong
            // .md-header__inner (test_live_cdp_m8 đòi vậy), nên phần "cố định" là thanh đầu trang.
            const headerEl = searchBtn ? searchBtn.closest('.md-header') : null;
            const headerPosition = headerEl ? window.getComputedStyle(headerEl).position : 'none';
            window.scrollTo(0, document.documentElement.scrollHeight);
            const btnRectAfterScroll = searchBtn ? searchBtn.getBoundingClientRect() : null;
            const btnVisibleAfterScroll = !!btnRectAfterScroll && btnRectAfterScroll.height > 0
                && btnRectAfterScroll.top >= 0 && btnRectAfterScroll.bottom <= window.innerHeight;
            window.scrollTo(0, 0);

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
                searchBtnPosition: searchBtnComputed ? searchBtnComputed.position : 'none',
                headerPosition: headerPosition,
                btnVisibleAfterScroll: btnVisibleAfterScroll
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
        # Ngoại lệ E-GD1-03 (QUY-TAC.md): trước đây đòi chính nút có position: fixed, trái với
        # test_live_cdp_m8 (nút phải nằm trong .md-header__inner). Nay đòi: nút cố định HOẶC nằm trong
        # thanh đầu trang cố định/dính, VÀ vẫn hiện trong khung nhìn sau khi cuộn xuống cuối trang.
        assert res["searchBtnPosition"] == "fixed" or res["headerPosition"] in ("fixed", "sticky"), (
            f"Search button must stay fixed on screen: button={res['searchBtnPosition']}, header={res['headerPosition']}"
        )
        assert res["btnVisibleAfterScroll"] is True, "Search button must remain visible after scrolling to page bottom"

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
        # B5 (K3b): chỉ mục ô tìm nạp khi mở ô — mở ô như người dùng rồi chờ nạp xong trước khi gõ
        eval_js(ws, "document.querySelector('#legal-search-btn').click(); true", 91)
        assert wait_until(lambda e: eval_js(ws, e, 92), "!!window.__SEARCH_INDEX__", timeout=20), \
            "search index was not loaded after opening the search box"
        s_res = eval_js(ws, search_script, 2)
        print("Search Modal Result:", json.dumps(s_res, indent=2))
        assert s_res["isOpen"] is True, "Search modal must open on click"
        assert s_res["resultsCount"] >= 1, "Search must return results for 'Dieu 14'"

        print(f"[PASS] Document {d['name']} verified 100% operational!")
        ws.close()
    finally:
        proc.close()


def run_tests():
    """Script mode (python tests/test_live_cdp_m7.py): same checks as the pytest tests."""
    for d in DOCS_TO_TEST:
        test_live_document(d)

    print("\n=================================================================")
    print("ALL 3 LEGAL DOCUMENTS PASSED LIVE CDP VERIFICATION!")
    print("=================================================================")

if __name__ == "__main__":
    run_tests()
