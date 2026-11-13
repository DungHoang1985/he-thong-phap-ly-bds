"""
tests/test_final_acceptance.py
Unified Master E2E Python/Pytest Acceptance Test Suite for Milestone 9

Validates 100% of user acceptance criteria:
  - Clean Master Build & Asset Synchronization (search_index.json ~1.9MB, SHA-256 byte sync)
  - R1: Offline Full-Text Search on file:// protocol (0 workers, 0 fetch, 0 XHR, <200ms latency)
  - R2: Vietnamese Diacritics & Ranking ("Điều 14" -> L143 #1, 1:1 diacritics, boundary isolation)
  - R3: TOC Full Scrollability (136+ headings, 8px high-contrast scrollbar, compact typography, >=10 visible)
  - R4: UX Enhancements (Dual palette dark mode, header search button, TreeWalker highlight, grouped results)
"""

import os
import re
import json
import hashlib
import subprocess
import pytest
from bs4 import BeautifulSoup

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PYTHON_BIN = os.path.join(PROJECT_ROOT, ".venv", "Scripts", "python.exe")
MKDOCS_BIN = os.path.join(PROJECT_ROOT, ".venv", "Scripts", "mkdocs.exe")


# =============================================================================
# AREA 0: MASTER CLEAN BUILD & ASSET INTEGRITY
# =============================================================================

def test_clean_build_search_index_json_preserved():
    """Verify site/js/search_index.js (the only search index — MkDocs search plugin off, B5 K3b E-K3-04) is a valid
    index and is at most 10 MB; site/search/search_index.json is not built any more."""
    index_path = os.path.join(PROJECT_ROOT, "site", "js", "search_index.js")
    assert os.path.exists(index_path) and not os.path.exists(os.path.join(PROJECT_ROOT, "site", "search", "search_index.json")), f"search_index.js missing at {index_path} or MkDocs search_index.json still built"

    size = os.path.getsize(index_path)
    assert 1_500_000 < size <= 10_000_000, f"search_index.js size {size} bytes outside 1.5–10 MB (ngưỡng B5, anh Dũng chốt L6b)"

    with open(index_path, "r", encoding="utf-8") as f:
        data = json.loads(f.read().removeprefix("window.__SEARCH_INDEX__ = ").rstrip().removesuffix(";"))

    assert "docs" in data, "search_index.js missing 'docs' key"
    assert len(data["docs"]) >= 200, f"Expected >= 200 indexed documents, got {len(data['docs'])}"


def test_clean_build_asset_sha256_byte_synchronization():
    """Verify byte-for-byte SHA-256 synchronization between docs/ and site/."""
    assets = [
        "css/legal.css",
        "js/legal_nav.js",
        "js/legal_search.js",
        "js/search_index.js",
    ]
    for rel in assets:
        docs_path = os.path.join(PROJECT_ROOT, "docs", rel)
        site_path = os.path.join(PROJECT_ROOT, "site", rel)

        assert os.path.exists(docs_path), f"Missing docs asset: {docs_path}"
        assert os.path.exists(site_path), f"Missing site asset: {site_path}"

        with open(docs_path, "rb") as f:
            d_hash = hashlib.sha256(f.read()).hexdigest()
        with open(site_path, "rb") as f:
            s_hash = hashlib.sha256(f.read()).hexdigest()

        assert d_hash == s_hash, f"Asset {rel} hash mismatch: docs={d_hash[:8]} vs site={s_hash[:8]}"


def test_mkdocs_offline_configuration():
    """Verify mkdocs.yml enforces directory URLs disabled and zero remote fonts."""
    yml_path = os.path.join(PROJECT_ROOT, "mkdocs.yml")
    assert os.path.exists(yml_path), "mkdocs.yml not found"

    with open(yml_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "use_directory_urls: false" in content, "mkdocs.yml must have use_directory_urls: false"
    assert "font: false" in content, "mkdocs.yml must disable remote fonts (font: false)"
    assert "plugins: []" in content, "mkdocs.yml must disable the MkDocs search plugin (own search box js/legal_search.js; B5 K3b)"


# =============================================================================
# AREA 1: R1 OFFLINE FULL-TEXT SEARCH
# =============================================================================

def test_r1_offline_protocol_compliance():
    """Verify 0 workers, 0 fetch, 0 XHR, 0 remote HTTP(S) dependencies in client scripts."""
    scripts_to_check = ["site/js/legal_search.js", "site/js/legal_nav.js"]
    for rel in scripts_to_check:
        full_path = os.path.join(PROJECT_ROOT, rel)
        assert os.path.exists(full_path), f"File {full_path} missing"

        with open(full_path, "r", encoding="utf-8") as f:
            code = f.read()

        assert not re.search(r"new\s+Worker\b", code), f"Found new Worker in {rel}"
        assert not re.search(r"\bfetch\s*\(", code), f"Found fetch() in {rel}"
        assert not re.search(r"XMLHttpRequest\b", code), f"Found XMLHttpRequest in {rel}"
        assert not re.search(r"https?://", code, re.IGNORECASE), f"Found remote HTTP(S) URL in {rel}"
        assert not re.search(r"importScripts\b", code), f"Found importScripts in {rel}"

    # search_index.js must have 0 network calls or workers
    index_path = os.path.join(PROJECT_ROOT, "site/js/search_index.js")
    with open(index_path, "r", encoding="utf-8") as f:
        idx_code = f.read()
    assert not re.search(r"new\s+Worker\b", idx_code), "Found new Worker in search_index.js"
    assert not re.search(r"\bfetch\s*\(", idx_code), "Found fetch() in search_index.js"
    assert not re.search(r"XMLHttpRequest\b", idx_code), "Found XMLHttpRequest in search_index.js"


def test_r1_offline_html_pages_have_zero_external_requests():
    """Verify built HTML pages contain no external font or script requests."""
    pages = [
        "site/index.html",
        "site/luat-dau-tu/L143-2025-QH15.html",
        "site/luat-dau-tu/ND96-2026-CP.html",
        "site/luat-dau-tu/TT55-2026-BTC.html",
    ]
    for rel in pages:
        p = os.path.join(PROJECT_ROOT, rel)
        assert os.path.exists(p), f"HTML page {p} missing"
        with open(p, "r", encoding="utf-8") as f:
            html = f.read()

        assert "fonts.googleapis.com" not in html, f"External Google Font in {rel}"
        assert "fonts.gstatic.com" not in html, f"External Google Font Static in {rel}"


# =============================================================================
# AREA 2: R2 VIETNAMESE DIACRITICS & RANKING
# =============================================================================

def test_r2_vietnamese_diacritics_and_article_isolation_via_node():
    """Execute Node search engine tests to verify R2 diacritic matching and boundary isolation."""
    node_script = """
    const fs = require('fs');
    const path = require('path');
    const vm = require('vm');
    const assert = require('assert');

    const sandbox = {
      window: { location: { pathname: 'luat-dau-tu/L143-2025-QH15.html' } },
      document: { readyState: 'complete', addEventListener: () => {}, querySelector: () => null, querySelectorAll: () => [], createElement: () => ({ classList: { add() {} }, addEventListener: () => {} }), body: { appendChild() {} }, getElementById: () => null },
      sessionStorage: { getItem: () => null, setItem: () => {} },
      performance: { now: () => Date.now() },
      console: console
    };
    vm.createContext(sandbox);

    vm.runInContext(fs.readFileSync('site/js/search_index.js', 'utf8'), sandbox);
    vm.runInContext(fs.readFileSync('site/js/legal_search.js', 'utf8'), sandbox);

    const { searchIndex } = sandbox.window.__LEGAL_SEARCH__;

    // 1. "Điều 14" top 1 is L143-2025-QH15 Điều 14
    const resD14 = searchIndex('Điều 14', 10);
    assert(resD14.length > 0, 'No results for Điều 14');
    assert.strictEqual(resD14[0].doc.doc_id, 'L143-2025-QH15');
    assert.strictEqual(resD14[0].doc.location, 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');

    // 2. Unaccented vs accented exact parity
    const unacc = searchIndex('uu dai dau tu', 25);
    const acc = searchIndex('ưu đãi đầu tư', 25);
    assert(unacc.length >= 5, 'Expected >=5 results for uu dai dau tu');
    assert.strictEqual(unacc.length, acc.length, 'Count mismatch');
    for (let i = 0; i < unacc.length; i++) {
      assert.strictEqual(unacc[i].doc.location, acc[i].doc.location);
    }

    // 3. Single-digit article boundary isolation (0 leaks across Điều 1-9)
    for (let d = 1; d <= 9; d++) {
      const q = 'Điều ' + d;
      const res = searchIndex(q, 30);
      const targetRegex = new RegExp('^Điều ' + d + '[\\\\.\\\\s:]', 'i');
      for (const r of res) {
        if (!targetRegex.test(r.doc.title)) {
          const leak = r.doc.title.match(/^Điều\\\\s+(\\\\d+)/i);
          if (leak && leak[1] !== String(d)) {
            throw new Error('Leak: ' + q + ' matched ' + r.doc.title);
          }
        }
      }
    }
    console.log('R2_NODE_TESTS_OK');
    """
    res = subprocess.run(
        ["node", "-e", node_script],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    assert res.returncode == 0, f"Node R2 test failed:\n{res.stderr}\n{res.stdout}"
    assert "R2_NODE_TESTS_OK" in res.stdout


# =============================================================================
# AREA 3: R3 TOC FULL SCROLLABILITY
# =============================================================================

def test_r3_toc_nd96_all_136_headings_present():
    """Verify site/luat-dau-tu/ND96-2026-CP.html contains all 136+ headings down to Điều 112 & Phụ lục II."""
    html_path = os.path.join(PROJECT_ROOT, "site", "luat-dau-tu", "ND96-2026-CP.html")
    assert os.path.exists(html_path), "ND96-2026-CP.html missing"

    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    secondary = soup.find("div", class_="md-sidebar--secondary")
    assert secondary is not None, "Secondary sidebar (.md-sidebar--secondary) not found"

    toc_links = secondary.find_all("a", class_="md-nav__link")
    assert len(toc_links) >= 136, f"Expected >= 136 TOC headings, found {len(toc_links)}"

    hrefs = {a.get("href") for a in toc_links}

    # All 112 Điều
    for i in range(1, 113):
        assert f"#ND96-2026-CP-D{i}" in hrefs, f"Missing #ND96-2026-CP-D{i} in TOC"

    # All 8 Chapters
    for roman in ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]:
        assert f"#ND96-2026-CP-CH-{roman}" in hrefs, f"Missing Chapter {roman} in TOC"

    # Both Appendices
    assert "#ND96-2026-CP-PL-I" in hrefs, "Missing Phụ lục I in TOC"
    assert "#ND96-2026-CP-PL-II" in hrefs, "Missing Phụ lục II in TOC"


def test_r3_toc_css_scrollability_and_scrollbar_rules():
    """Verify CSS rules for vertical scrollability, 8px high-contrast scrollbar, and compact typography."""
    for rel in ["docs/css/legal.css", "site/css/legal.css"]:
        p = os.path.join(PROJECT_ROOT, rel)
        assert os.path.exists(p), f"Missing CSS file: {p}"
        with open(p, "r", encoding="utf-8") as f:
            css = f.read()

        # Vertical scrollability & sticky positioning
        assert "position: sticky !important;" in css
        assert "top: 3.2rem !important;" in css
        assert "height: calc(100vh - 3.2rem) !important;" in css
        assert "max-height: calc(100vh - 3.2rem) !important;" in css
        assert "overflow-y: auto !important;" in css
        assert "overscroll-behavior: contain;" in css

        # 8px high-contrast scrollbar
        assert "scrollbar-width: auto;" in css
        assert "scrollbar-color: #1976d2 #e0e0e0;" in css
        assert "width: 8px;" in css
        assert "background: #1976d2;" in css
        assert "scrollbar-color: #42a5f5 #2a324b;" in css
        assert "background: #42a5f5;" in css

        # Compact typography
        assert "font-size: 0.72rem;" in css
        assert "line-height: 1.3;" in css
        assert "padding: 0.2em 0.4em;" in css


# =============================================================================
# AREA 4: R4 UX ENHANCEMENTS
# =============================================================================

def test_r4_ux_dark_mode_and_dual_palette_config():
    """Verify dual palette configuration in mkdocs.yml and scoped dark mode CSS styles."""
    yml_path = os.path.join(PROJECT_ROOT, "mkdocs.yml")
    with open(yml_path, "r", encoding="utf-8") as f:
        yml = f.read()

    assert "scheme: default" in yml, "default palette missing in mkdocs.yml"
    assert "scheme: slate" in yml, "slate palette missing in mkdocs.yml"
    assert "material/weather-night" in yml, "weather-night icon missing in mkdocs.yml"
    assert "material/weather-sunny" in yml, "weather-sunny icon missing in mkdocs.yml"

    css_path = os.path.join(PROJECT_ROOT, "site", "css", "legal.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()

    assert '[data-md-color-scheme="slate"] a.legal-link' in css
    assert '[data-md-color-scheme="slate"] span.cite-candidate' in css
    assert '[data-md-color-scheme="slate"] span.cite-ambiguous' in css
    assert '[data-md-color-scheme="slate"] #legal-search-btn' in css
    assert '[data-md-color-scheme="slate"] #legal-doc-infobar' in css
    assert '[data-md-color-scheme="slate"] #legal-nav-history' in css
    assert '[data-md-color-scheme="slate"] #legal-search-modal' in css


def test_r4_ux_header_search_and_grouping_css():
    """Verify CSS for #legal-search-btn responsive breakpoints and grouped search results."""
    css_path = os.path.join(PROJECT_ROOT, "site", "css", "legal.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()

    # Search button & responsive queries
    assert "#legal-search-btn" in css
    assert ".lsb-icon" in css
    assert "@media screen and (max-width: 768px)" in css
    assert "@media screen and (max-width: 480px)" in css

    # Grouping classes
    assert ".lsr-group" in css
    assert ".lsr-group-header" in css
    assert ".lsr-group-count" in css
    assert ".lsr-doc-L143-2025-QH15" in css
    assert ".lsr-doc-ND96-2026-CP" in css
    assert ".lsr-doc-TT55-2026-BTC" in css
    assert "mark.legal-search-highlight" in css


def test_master_js_acceptance_suite_execution():
    """Execute tests/test_final_acceptance.js and assert 23/23 tests pass."""
    res = subprocess.run(
        ["node", "tests/test_final_acceptance.js"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    print(res.stdout)
    if res.stderr:
        print(res.stderr)
    assert res.returncode == 0, f"test_final_acceptance.js failed with code {res.returncode}:\n{res.stdout}\n{res.stderr}"
    assert "FINAL E2E ACCEPTANCE SUMMARY: 23/23 TESTS PASSED" in res.stdout
    assert "STATUS: 100% PASS" in res.stdout
