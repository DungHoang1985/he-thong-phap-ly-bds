"""tests/test_offline_search.py
Automated Verification Suite for Milestone 6: Offline Full-Text Search and Vietnamese Diacritics/Ranking (R1 & R2).

Verifies:
1. Generation and validity of docs/js/search_index.js and site/js/search_index.js.
2. Index content: all 3 documents (L143-2025-QH15, ND96-2026-CP, TT55-2026-BTC) indexed with location, title, clean text.
3. MkDocs configuration extra_javascript registration.
4. Generated HTML script tag injection with relative paths.
5. End-to-end acceptance conditions via Node.js runtime simulation:
   - Condition 1: 'Điều 14' -> result #1 is Điều 14 in L143-2025-QH15.
   - Condition 2: 'uu dai dau tu' -> >= 5 results from >= 2 documents.
   - Condition 3: 'ưu đãi đầu tư' -> identical ranked results to unaccented query without lost results.
   - 1:1 NFC character-length preservation and <mark> keyword highlighting.
   - Legal document precedence hierarchy (L143 > ND96 > TT55).
   - Relative URL resolution under file:// protocol.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import pytest
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_search_index_js_files_exist():
    """Verify search_index.js exists in docs/js and site/js."""
    docs_idx = PROJECT_ROOT / "docs" / "js" / "search_index.js"
    site_idx = PROJECT_ROOT / "site" / "js" / "search_index.js"

    assert docs_idx.exists(), f"docs/js/search_index.js missing at {docs_idx}"
    assert site_idx.exists(), f"site/js/search_index.js missing at {site_idx}"
    assert docs_idx.stat().st_size > 100_000, "docs/js/search_index.js unexpectedly small"
    assert site_idx.stat().st_size > 100_000, "site/js/search_index.js unexpectedly small"


def test_search_index_payload_validity():
    """Verify window.__SEARCH_INDEX__ contains valid JSON with all 3 documents."""
    docs_idx = PROJECT_ROOT / "docs" / "js" / "search_index.js"
    content = docs_idx.read_text(encoding="utf-8")

    prefix = "window.__SEARCH_INDEX__ = "
    assert content.startswith(prefix), "File must begin with 'window.__SEARCH_INDEX__ = '"
    json_str = content[len(prefix):].rstrip().rstrip(";")
    data = json.loads(json_str)

    assert "docs" in data, "Index payload must contain 'docs' key"
    docs = data["docs"]
    assert len(docs) >= 200, f"Expected >= 200 docs, found {len(docs)}"

    doc_ids = set(d.get("doc_id") for d in docs)
    assert "L143-2025-QH15" in doc_ids, "L143-2025-QH15 must be in indexed doc_ids"
    assert "ND96-2026-CP" in doc_ids, "ND96-2026-CP must be in indexed doc_ids"
    assert "TT55-2026-BTC" in doc_ids, "TT55-2026-BTC must be in indexed doc_ids"

    # Spot-check Article 14
    d14_matches = [d for d in docs if "Điều 14" in d.get("title", "") and d.get("doc_id") == "L143-2025-QH15"]
    assert len(d14_matches) == 1, "Must find exactly 1 Điều 14 entry in L143-2025-QH15"
    d14 = d14_matches[0]
    assert d14["location"] == "luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14"
    assert "ưu đãi đầu tư" in d14["title"].lower()

    # Verify no raw HTML tags in indexed text
    for d in docs[:50]:
        assert not re.search(r"<(?:p|div|span|table|tr|td|a\b)[^>]*>", d.get("text", "")), (
            f"Found unstripped HTML tag in doc {d['location']}"
        )


def test_legal_search_js_files_exist():
    """Verify legal_search.js exists in docs/js and site/js."""
    docs_js = PROJECT_ROOT / "docs" / "js" / "legal_search.js"
    site_js = PROJECT_ROOT / "site" / "js" / "legal_search.js"

    assert docs_js.exists(), f"docs/js/legal_search.js missing at {docs_js}"
    assert site_js.exists(), f"site/js/legal_search.js missing at {site_js}"

    content = docs_js.read_text(encoding="utf-8")
    assert "stripVN" in content
    assert "searchIndex" in content
    assert "legal-search-modal" in content
    assert "legal-search-btn" in content


def test_mkdocs_extra_javascript_registered():
    """Verify mkdocs.yml extra_javascript includes search scripts."""
    mkdocs_file = PROJECT_ROOT / "mkdocs.yml"
    with open(mkdocs_file, encoding="utf-8") as f:
        conf = yaml.safe_load(f)

    extra_js = conf.get("extra_javascript", [])
    assert "js/search_index.js" not in extra_js, "js/search_index.js must NOT be preloaded (B5 K3b: legal_search.js loads it when the box opens)"
    assert "js/legal_search.js" in extra_js, "js/legal_search.js must be registered in mkdocs.yml"


def test_built_html_script_tags():
    """Verify built HTML pages include script tags with proper relative paths."""
    subpage_file = PROJECT_ROOT / "site" / "luat-dau-tu" / "L143-2025-QH15.html"
    index_file = PROJECT_ROOT / "site" / "index.html"

    assert subpage_file.exists(), f"Missing {subpage_file}"
    assert index_file.exists(), f"Missing {index_file}"

    subpage_html = subpage_file.read_text(encoding="utf-8")
    assert '<script src="../js/search_index.js">' not in subpage_html and "js/search_index.js" in (PROJECT_ROOT / "site" / "js" / "legal_search.js").read_text(encoding="utf-8")
    assert '<script src="../js/legal_search.js">' in subpage_html

    index_html = index_file.read_text(encoding="utf-8")
    assert '<script src="js/search_index.js">' not in index_html
    assert '<script src="js/legal_search.js">' in index_html


def test_node_search_suite_execution():
    """Execute Node.js test suite to verify runtime in-page search engine & ranking."""
    test_js = PROJECT_ROOT / "tests" / "test_search.js"
    assert test_js.exists(), f"Missing {test_js}"

    res = subprocess.run(
        ["node", str(test_js)],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    print(res.stdout)
    if res.stderr:
        print("STDERR:", res.stderr)

    assert res.returncode == 0, f"Node.js test suite failed with return code {res.returncode}:\n{res.stderr}"
    assert "ALL NODE.JS TESTS PASSED SUCCESSFULLY!" in res.stdout
    assert "Acceptance Condition 1 PASSED" in res.stdout
    assert "Acceptance Condition 2 PASSED" in res.stdout
    assert "Acceptance Condition 3 PASSED" in res.stdout
    assert "Highlighting 1:1 mapping assertion: SUCCESS!" in res.stdout
    assert "Document precedence ranking verified" in res.stdout


def test_node_search_stress_execution():
    """Execute Node.js adversarial stress harness (<200ms modal, <5ms search, Appendix I, ReDoS, slicing, file://)."""
    stress_js = PROJECT_ROOT / "tests" / "test_search_stress.js"
    assert stress_js.exists(), f"Missing {stress_js}"

    res = subprocess.run(
        ["node", str(stress_js)],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    print(res.stdout)
    if res.stderr:
        print("STDERR:", res.stderr)

    assert res.returncode == 0, f"Stress harness failed with return code {res.returncode}:\n{res.stderr}"
    assert "ALL EMPIRICAL CHALLENGER STRESS TESTS COMPLETED SUCCESSFULLY" in res.stdout
    assert "BENCHMARK 1: Modal Open Latency" in res.stdout
    assert "BENCHMARK 2: Search Query Execution Latency" in res.stdout
    assert "BENCHMARK 3: Appendix I of TT55-2026-BTC" in res.stdout
    assert "BENCHMARK 4: Highlighting & Character Slice Integrity" in res.stdout
    assert "BENCHMARK 5: Cross-Document URL Resolution" in res.stdout
    assert "BENCHMARK 6: Multi-tier Legal Hierarchy Precedence" in res.stdout
    assert "BENCHMARK 7: UI Keyboard Navigation" in res.stdout

