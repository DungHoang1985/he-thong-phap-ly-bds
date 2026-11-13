"""
tests/test_ux_enhancements.py
Automated Python/Pytest Verification Suite for Milestone 8 (R4: UX Enhancements)

Verifies:
1. mkdocs.yml dual palette (default & slate), weather icons, and font: false.
2. CSS rule definitions in docs/css/legal.css and synchronization with site/css/legal.css.
3. Compiled HTML files in site/ for palette configuration, script inclusion, and offline compliance.
4. JavaScript functions in legal_nav.js and legal_search.js via Node execution bridge or regex parsing.
5. Preservation of site/search/search_index.json.
"""

import os
import re
import json
import subprocess
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_mkdocs_dual_palette_and_font_config():
    """Verify mkdocs.yml has dual palette with weather icons and font: false."""
    mkdocs_file = os.path.join(PROJECT_ROOT, "mkdocs.yml")
    assert os.path.exists(mkdocs_file), "mkdocs.yml not found"

    with open(mkdocs_file, "r", encoding="utf-8") as f:
        content = f.read()

    assert "font: false" in content, "mkdocs.yml must specify font: false"
    assert "scheme: default" in content, "mkdocs.yml must have default scheme"
    assert "scheme: slate" in content, "mkdocs.yml must have slate scheme"
    assert "material/weather-night" in content, "mkdocs.yml must have weather-night icon"
    assert "material/weather-sunny" in content, "mkdocs.yml must have weather-sunny icon"
    assert "js/search_index.js" not in content, "search_index.js must NOT be in extra_javascript (B5 K3b: loaded when the search box opens)"
    assert "js/legal_search.js" in content, "legal_search.js must be in extra_javascript"
    assert "js/legal_nav.js" in content, "legal_nav.js must be in extra_javascript"
    assert "css/legal.css" in content, "legal.css must be in extra_css"


def test_css_ux_enhancements_and_dark_mode():
    """Verify docs/css/legal.css and site/css/legal.css contain all required selectors."""
    for css_rel in ["docs/css/legal.css", "site/css/legal.css"]:
        css_path = os.path.join(PROJECT_ROOT, css_rel)
        assert os.path.exists(css_path), f"CSS file {css_path} not found"
        with open(css_path, "r", encoding="utf-8") as f:
            css = f.read()

        # 1. Header search button
        assert "#legal-search-btn" in css, f"Missing #legal-search-btn in {css_rel}"
        assert ".lsb-icon" in css, f"Missing .lsb-icon in {css_rel}"
        assert ".lsb-kbd" in css or "kbd" in css, f"Missing .lsb-kbd in {css_rel}"
        assert "@media screen and (max-width: 768px)" in css, f"Missing 768px media query in {css_rel}"
        assert "@media screen and (max-width: 480px)" in css, f"Missing 480px media query in {css_rel}"

        # 2. Search grouping
        assert ".lsr-group" in css, f"Missing .lsr-group in {css_rel}"
        assert ".lsr-group-header" in css, f"Missing .lsr-group-header in {css_rel}"
        assert ".lsr-group-title" in css, f"Missing .lsr-group-title in {css_rel}"
        assert ".lsr-group-count" in css, f"Missing .lsr-group-count in {css_rel}"
        assert ".lsr-doc-L143-2025-QH15" in css, f"Missing L143 badge class in {css_rel}"
        assert ".lsr-doc-ND96-2026-CP" in css, f"Missing ND96 badge class in {css_rel}"
        assert ".lsr-doc-TT55-2026-BTC" in css, f"Missing TT55 badge class in {css_rel}"

        # 3. In-page search highlight mark
        assert "mark.legal-search-highlight" in css, f"Missing mark.legal-search-highlight in {css_rel}"

        # 4. Slate dark mode overrides
        assert '[data-md-color-scheme="slate"] a.legal-link' in css, f"Missing slate legal-link in {css_rel}"
        assert '[data-md-color-scheme="slate"] span.cite-candidate' in css, f"Missing slate candidate in {css_rel}"
        assert '[data-md-color-scheme="slate"] span.cite-ambiguous' in css, f"Missing slate ambiguous in {css_rel}"
        assert '[data-md-color-scheme="slate"] #legal-search-btn' in css, f"Missing slate search button in {css_rel}"
        assert '[data-md-color-scheme="slate"] #legal-doc-infobar' in css, f"Missing slate infobar in {css_rel}"
        assert '[data-md-color-scheme="slate"] #legal-nav-history' in css, f"Missing slate nav history in {css_rel}"
        assert '[data-md-color-scheme="slate"] .md-typeset .admonition.note' in css, f"Missing slate note in {css_rel}"
        assert '[data-md-color-scheme="slate"] #legal-search-modal' in css, f"Missing slate search modal in {css_rel}"
        assert '[data-md-color-scheme="slate"] .lsr-group-header' in css, f"Missing slate group header in {css_rel}"


def test_site_html_offline_and_dark_mode_compliance():
    """Verify built HTML files in site/ for palette toggles, script inclusion, and no external font calls."""
    html_files = [
        "site/index.html",
        "site/luat-dau-tu/L143-2025-QH15.html",
        "site/luat-dau-tu/ND96-2026-CP.html",
        "site/luat-dau-tu/TT55-2026-BTC.html"
    ]
    for rel in html_files:
        p = os.path.join(PROJECT_ROOT, rel)
        assert os.path.exists(p), f"HTML file {p} does not exist"
        with open(p, "r", encoding="utf-8") as f:
            html = f.read()

        # No Google Fonts external dependency
        assert "fonts.googleapis.com" not in html, f"Google Fonts found in {rel}"
        assert "fonts.gstatic.com" not in html, f"Google Fonts static found in {rel}"

        # Script tags present
        assert "js/search_index.js" not in html, f"search_index.js preloaded in {rel} (B5 K3b: load when the search box opens)"
        assert "js/legal_search.js" in html, f"legal_search.js not linked in {rel}"
        assert "js/legal_nav.js" in html, f"legal_nav.js not linked in {rel}"

        # Palette switcher forms generated by Material
        assert 'data-md-component="palette"' in html or '__palette' in html, f"Palette config missing in {rel}"


def test_site_search_index_json_preserved():
    """Verify site/js/search_index.js (only search index, B5 K3b) exists and is larger than 1.5 MB; MkDocs
    site/search/search_index.json is not built any more."""
    index_path = os.path.join(PROJECT_ROOT, "site", "js", "search_index.js")
    assert os.path.exists(index_path) and not os.path.exists(os.path.join(PROJECT_ROOT, "site", "search", "search_index.json")), "site/js/search_index.js missing or MkDocs search_index.json still built"
    size = os.path.getsize(index_path)
    assert size > 1_500_000, f"search_index.js is too small ({size} bytes)"

    with open(index_path, "r", encoding="utf-8") as f:
        data = json.loads(f.read().removeprefix("window.__SEARCH_INDEX__ = ").rstrip().removesuffix(";"))
    assert "docs" in data, "search_index.js must contain 'docs' array"
    assert len(data["docs"]) > 100, f"Expected >100 docs in index, found {len(data['docs'])}"


def test_node_ux_verification_suite():
    """Run node tests/test_ux.js and assert exit code 0."""
    result = subprocess.run(
        ["node", "tests/test_ux.js"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    assert result.returncode == 0, f"tests/test_ux.js failed with exit code {result.returncode}:\n{result.stdout}\n{result.stderr}"
    assert "MILESTONE 8 TEST RESULTS: 8/8 PASSED" in result.stdout
