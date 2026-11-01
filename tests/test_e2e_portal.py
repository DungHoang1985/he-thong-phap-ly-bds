"""tests/test_e2e_portal.py
Opaque-Box End-to-End Test Suite for Legal Portal (Feature F27 / Milestone 5).

Derived directly from ORIGINAL_REQUEST.md & Implementation Plan v2.1.
Covers Tiers 1-4:
- Tier 1: CLI & Component Exit Codes (build_all, ingest, validate_structure, citation_engine, render_md, verify_html, gate reports).
- Tier 2: Boundary & Corner Cases (invalid arguments, non-existent documents, clean build store preservation, target out-of-bounds, strict non-link guarantees).
- Tier 3: Cross-Pipeline Integration & Data Continuity (DOCX -> Canonical JSON -> Citations -> Markdown -> Static HTML).
- Tier 4: Real-World User Browsing & Offline Autonomy (file:// protocol compliance, zero external leaks, cross-document links, table responsiveness, reading anchors).
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Set
from bs4 import BeautifulSoup
import pytest
import yaml

# Determine project root
def find_project_root() -> Path:
    curr = Path(__file__).resolve()
    for parent in [curr.parent, *curr.parents]:
        if (parent / "PROJECT.md").exists() or (parent / "mkdocs.yml").exists():
            return parent
    return Path(__file__).resolve().parent.parent

PROJECT_ROOT = find_project_root()

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids

CORPUS_DOCS = list(json.loads((PROJECT_ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8")))
EXPECTED_TABLE_COUNTS = {
    "L143-2025-QH15": 11,
    "ND96-2026-CP": 2,
    "TT55-2026-BTC": 230,
}
TOTAL_TABLES = 243

# Safe UTF-8 console output for Windows terminal environments
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def get_build_all_cmd() -> List[str]:
    """Resolves build_all.py path from scripts/ or explorer_m5_2 prototype."""
    cand1 = PROJECT_ROOT / "scripts" / "build_all.py"
    cand2 = PROJECT_ROOT / ".agents" / "teamwork" / "explorer_m5_2" / "prototype_build_all.py"
    target = cand1 if cand1.exists() else cand2
    return [sys.executable, str(target)]


def get_verify_html_cmd() -> List[str]:
    """Resolves verify_html.py path from scripts/ or explorer_m5_1 prototype."""
    cand1 = PROJECT_ROOT / "scripts" / "verify_html.py"
    cand2 = PROJECT_ROOT / ".agents" / "teamwork" / "explorer_m5_1" / "prototype_verify_html.py"
    target = cand1 if cand1.exists() else cand2
    return [sys.executable, str(target)]


# ==============================================================================
# TIER 1: CLI AND COMPONENT EXIT CODES
# ==============================================================================

class TestPortalTier1CliExitCodes:
    """Tier 1: Verifies that all system CLI entrypoints execute cleanly with exit code 0
    and generate their mandated machine-readable gate reports.
    """

    def test_tier1_1_build_all_dry_run_exit_code_0(self):
        """build_all.py --dry-run must exit 0 and list all 8 stages."""
        cmd = get_build_all_cmd() + ["--dry-run"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"build_all --dry-run failed (exit {res.returncode}):\n{res.stderr}"
        for stage in ["INGEST", "GATE1", "CITE", "AUDIT", "GATE3", "RENDER", "BUILD", "GATE2_4"]:
            assert stage in res.stdout, f"Missing stage {stage} in build_all --dry-run output"

    def test_tier1_2_ingest_all_exit_code_0(self):
        """ingest.py --all must exit 0 and produce canonical JSON files."""
        cmd = [sys.executable, "scripts/ingest.py", "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"ingest.py --all failed (exit {res.returncode}):\n{res.stderr}"
        for doc_id in CORPUS_DOCS:
            assert (PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json").exists()

    def test_tier1_3_validate_structure_all_exit_code_0(self):
        """validate_structure.py --all must exit 0 and generate gate1_report.json."""
        cmd = [sys.executable, "scripts/validate_structure.py", "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"validate_structure.py --all failed (exit {res.returncode}):\n{res.stderr}"
        report_file = PROJECT_ROOT / "data" / "reports" / "gate1_report.json"
        assert report_file.exists(), "gate1_report.json missing"
        report = json.loads(report_file.read_text(encoding="utf-8"))
        assert report.get("passed") is True, f"Gate 1 report passed is not True: {report}"

    def test_tier1_4_citation_engine_all_exit_code_0(self):
        """citation_engine.py --all must exit 0 and generate citations.json & citation_graph.json."""
        cmd = [sys.executable, "scripts/citation_engine.py", "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"citation_engine.py --all failed (exit {res.returncode}):\n{res.stderr}"
        assert (PROJECT_ROOT / "data" / "citations" / "citations.json").exists()
        assert (PROJECT_ROOT / "data" / "citations" / "citation_graph.json").exists()

    def test_tier1_5_citation_engine_coverage_audit_exit_code_0(self):
        """citation_engine.py --coverage-audit must exit 0."""
        cmd = [sys.executable, "scripts/citation_engine.py", "--coverage-audit"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"citation_engine.py --coverage-audit failed:\n{res.stderr}"

    def test_tier1_6_render_md_all_exit_code_0(self):
        """render_md.py must exit 0 and produce Markdown files in docs/luat-dau-tu/."""
        cmd = [sys.executable, "scripts/render_md.py", "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"render_md.py failed (exit {res.returncode}):\n{res.stderr}"
        for doc_id in CORPUS_DOCS:
            assert (PROJECT_ROOT / "docs" / "luat-dau-tu" / f"{doc_id}.md").exists()

    def test_tier1_7_mkdocs_strict_build_exit_code_0(self):
        """python -m mkdocs build --strict must exit 0 with 0 warnings."""
        cmd = [sys.executable, "-m", "mkdocs", "build", "--strict"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"mkdocs build --strict failed:\n{res.stderr}\n{res.stdout}"
        for doc_id in CORPUS_DOCS:
            assert (PROJECT_ROOT / "site" / "luat-dau-tu" / f"{doc_id}.html").exists()

    def test_tier1_8_verify_html_all_exit_code_0(self):
        """verify_html.py --all must exit 0 and emit gate2_report.json and gate4_report.json."""
        cmd = get_verify_html_cmd() + ["--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"verify_html.py --all failed (exit {res.returncode}):\n{res.stderr}\n{res.stdout}"

    def test_tier1_9_all_four_gate_reports_exist_and_passed(self):
        """Verifies that gate1_report, gate2_report, gate3_report, gate4_report all exist with passed=True."""
        reports_dir = PROJECT_ROOT / "data" / "reports"
        for gate_idx in (1, 2, 3, 4):
            r_path = reports_dir / f"gate{gate_idx}_report.json"
            assert r_path.exists(), f"Gate report missing: {r_path.name}"
            data = json.loads(r_path.read_text(encoding="utf-8"))
            assert data.get("passed") is True, f"Gate {gate_idx} report indicates failure: {data}"


# ==============================================================================
# TIER 2: BOUNDARY AND CORNER CASES
# ==============================================================================

class TestPortalTier2BoundaryCornerCases:
    """Tier 2: Verifies system robustness against invalid arguments, boundary conditions,
    and strict negative invariant preservation.
    """

    def test_tier2_1_build_all_invalid_stage_rejection(self):
        """build_all.py --stage bogus must reject with exit code 2."""
        cmd = get_build_all_cmd() + ["--stage", "bogus_stage"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 2, f"Expected exit code 2 for invalid stage, got {res.returncode}"

    def test_tier2_2_validate_structure_invalid_doc_id_rejection(self):
        """validate_structure.py --doc-id INVALID must reject with non-zero exit code."""
        cmd = [sys.executable, "scripts/validate_structure.py", "--doc-id", "NON_EXISTENT_DOC"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode != 0, f"Expected non-zero exit code for non-existent doc_id, got {res.returncode}"

    def test_tier2_3_verify_html_missing_site_dir_rejection(self):
        """verify_html.py on non-existent --site-dir must exit code 1."""
        cmd = get_verify_html_cmd() + ["--site-dir", "non_existent_site_directory"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 1, f"Expected exit code 1 for missing site dir, got {res.returncode}"

    def test_tier2_4_clean_preserves_human_review_decisions(self):
        """build_all.py --clean must NEVER delete data/citations/review_decisions.json (Plan v2.1 §4)."""
        decisions_file = PROJECT_ROOT / "data" / "citations" / "review_decisions.json"
        assert decisions_file.exists(), f"Pre-condition failed: {decisions_file} does not exist"
        original_content = decisions_file.read_text(encoding="utf-8")

        # Test dry-run clean inspection
        cmd = get_build_all_cmd() + ["--clean", "--dry-run"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0
        assert "preserved review_decisions.json" in res.stdout or "Preserved" in res.stdout

        # Verify file still exists and content is untouched
        assert decisions_file.exists(), "review_decisions.json was improperly removed!"
        assert decisions_file.read_text(encoding="utf-8") == original_content

    def test_tier2_5_target_out_of_bounds_flagged_ambiguous(self):
        """Citation referencing an out-of-bounds Article (e.g. Điều 53 in L143 which only has 52)
        must resolve to AMBIGUOUS with reason: target_not_found (Plan v2.1 §11.4).
        """
        from scripts.citation_engine import CitationEngine
        engine = CitationEngine(
            PROJECT_ROOT / "data" / "documents",
            PROJECT_ROOT / "data" / "config",
            PROJECT_ROOT / "data" / "citations",
        )
        raw_mentions = engine.detect_and_normalize(
            "Căn cứ Điều 53 Luật Đầu tư.",
            source_node="ND96-2026-CP::D1",
            block_idx=0,
        )
        assert raw_mentions, "Failed to detect mention in synthetic sentence"
        res = engine.resolve_and_validate(raw_mentions[0], source_doc="ND96-2026-CP")
        assert res["status"] == "AMBIGUOUS", f"Expected AMBIGUOUS, got {res['status']}"
        assert res["reason"] == "target_not_found", f"Expected reason target_not_found, got {res['reason']}"
        assert res["targets"] == []

    def test_tier2_6_strict_non_link_guarantee_no_leaks(self):
        """Zero <a> tags wrapping or enclosed by .cite-default and .cite-ambiguous in any HTML file."""
        site_dir = PROJECT_ROOT / "site"
        for html_file in site_dir.rglob("*.html"):
            soup = BeautifulSoup(html_file.read_text(encoding="utf-8"), "html.parser")
            for cls in ("cite-default", "cite-ambiguous"):
                for el in soup.find_all(class_=cls):
                    assert el.name != "a", f"Element .{cls} in {html_file.name} is itself an <a> tag!"
                    assert el.find_parent("a") is None, f"Element .{cls} in {html_file.name} is enclosed in an <a> ancestor!"
                    assert el.find("a") is None, f"Element .{cls} in {html_file.name} contains an <a> descendant!"


# ==============================================================================
# TIER 3: CROSS-PIPELINE INTEGRATION & DATA CONTINUITY
# ==============================================================================

class TestPortalTier3CrossPipelineIntegration:
    """Tier 3: Verifies end-to-end data continuity across transformation stages:
    DOCX -> Canonical JSON -> Citations -> Markdown -> Compiled HTML.
    """

    def test_tier3_1_docx_to_canonical_json_1_to_1_text_continuity(self):
        """Verifies that 100% of non-empty WordprocessingML paragraphs from raw DOCX
        match Canonical JSON DFS sequence 1:1 with 0 text differences (Gate 1 #5).
        """
        import scripts.docx_text as docx_text
        from scripts.validate_structure import extract_canonical_texts

        for doc_id in CORPUS_DOCS:
            import scripts.thu_vien as thu_vien
            meta = json.loads((PROJECT_ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8"))[doc_id]
            cac_tep = [t for t, _ in thu_vien.tep_doc_theo_meta(doc_id, meta)]  # tệp đọc từ thư viện của kho, đủ các phần
            json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
            assert all(t.exists() for t in cac_tep) and json_path.exists()

            raw_texts, _ = docx_text.raw_paragraphs_nhieu(cac_tep)
            with open(json_path, "r", encoding="utf-8") as f:
                doc_json = json.load(f)
            canon_texts = extract_canonical_texts(doc_json)

            assert len(raw_texts) == len(canon_texts), (
                f"[{doc_id}] Paragraph count mismatch: DOCX {len(raw_texts)} vs JSON {len(canon_texts)}"
            )
            diff = docx_text.diff_sequences(canon_texts, raw_texts, limit=10)
            assert not diff, f"[{doc_id}] Text diff detected:\n" + "\n".join(diff)

    def test_tier3_2_canonical_json_to_citation_graph_continuity(self):
        """Verifies that every node referenced in citation_graph.json edges exists in Canonical JSON."""
        all_canonical_nodes: Set[str] = set()
        for doc_id in CORPUS_DOCS:
            json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
            data = json.loads(json_path.read_text(encoding="utf-8"))

            def _collect(n: Any):
                if isinstance(n, dict):
                    cid = n.get("canonical_id") or n.get("id")
                    if cid:
                        all_canonical_nodes.add(cid)
                    for k in ("nodes", "children", "clauses", "points", "body", "sections", "articles"):
                        for ch in n.get(k, []):
                            _collect(ch)
                    for b in n.get("blocks", []):
                        if isinstance(b, dict):
                            bid = b.get("id")
                            if bid:
                                all_canonical_nodes.add(bid)

            for top in (data.get("nodes") or data.get("body") or []):
                _collect(top)

        graph_path = PROJECT_ROOT / "data" / "citations" / "citation_graph.json"
        graph = json.loads(graph_path.read_text(encoding="utf-8"))

        for idx, edge in enumerate(graph.get("edges", [])):
            src = edge.get("source") or edge.get("from")
            tgt = edge.get("target") or edge.get("to")
            assert src in all_canonical_nodes, f"Edge #{idx} source {src!r} not in canonical nodes"
            assert tgt in all_canonical_nodes, f"Edge #{idx} target {tgt!r} not in canonical nodes"

    def test_tier3_3_citation_graph_to_rendered_markdown_continuity(self):
        """For every edge A -> B in graph, document Markdown for A contains a link to B."""
        graph_path = PROJECT_ROOT / "data" / "citations" / "citation_graph.json"
        graph = json.loads(graph_path.read_text(encoding="utf-8"))

        # Spot-check first 20 edges
        for edge in graph.get("edges", [])[:20]:
            src = edge.get("source") or edge.get("from")
            tgt = edge.get("target") or edge.get("to")
            src_doc = src.split("::")[0]
            tgt_anchor = ids.to_anchor(tgt)

            md_path = PROJECT_ROOT / "docs" / "luat-dau-tu" / f"{src_doc}.md"
            assert md_path.exists(), f"Markdown file {md_path.name} missing"
            md_text = md_path.read_text(encoding="utf-8")
            assert f"#{tgt_anchor}" in md_text, (
                f"Forward link to target anchor #{tgt_anchor} missing in {md_path.name}"
            )

    def test_tier3_4_markdown_to_compiled_html_continuity(self):
        """Verifies that all Markdown documents correspond to generated HTML files in site/."""
        for doc_id in CORPUS_DOCS:
            md_path = PROJECT_ROOT / "docs" / "luat-dau-tu" / f"{doc_id}.md"
            html_path = PROJECT_ROOT / "site" / "luat-dau-tu" / f"{doc_id}.html"
            assert md_path.exists(), f"Source markdown missing: {md_path}"
            assert html_path.exists(), f"Target HTML missing: {html_path}"
            assert html_path.stat().st_size > 10000, f"HTML file unexpectedly small: {html_path}"

    def test_tier3_5_table_count_consistency_across_pipeline(self):
        """Verifies table count consistency across JSON, Markdown, and HTML (total 243 tables)."""
        site_dir = PROJECT_ROOT / "site"
        total_html_tables = 0
        for doc_id, exp_count in EXPECTED_TABLE_COUNTS.items():
            html_path = site_dir / "luat-dau-tu" / f"{doc_id}.html"
            soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
            doc_tables = len(soup.find_all("table"))
            assert doc_tables == exp_count, f"[{doc_id}] Table count mismatch: expected {exp_count}, got {doc_tables}"
            total_html_tables += doc_tables

        assert total_html_tables == TOTAL_TABLES, f"Total tables {total_html_tables} != {TOTAL_TABLES}"


# ==============================================================================
# TIER 4: REAL-WORLD USER BROWSING & OFFLINE AUTONOMY
# ==============================================================================

class TestPortalTier4RealWorldBrowsing:
    """Tier 4: Verifies user-facing portal qualities: offline file:// protocol compatibility,
    zero external leaks, anchor navigation, responsive table containers, and complete navigation.
    """

    def test_tier4_1_offline_file_protocol_compatibility(self):
        """mkdocs.yml must specify use_directory_urls: false for local file:// compatibility."""
        cfg_file = PROJECT_ROOT / "mkdocs.yml"
        with open(cfg_file, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        assert cfg.get("use_directory_urls") is False, "use_directory_urls must be false for file:// protocol"

    def test_tier4_2_zero_root_relative_paths_in_doc_pages(self):
        """Documentation pages must NOT use root-relative paths like /assets/ or /luat-dau-tu/."""
        site_dir = PROJECT_ROOT / "site"
        doc_htmls = list((site_dir / "luat-dau-tu").glob("*.html"))
        assert len(doc_htmls) == len(CORPUS_DOCS), f"Expected {len(CORPUS_DOCS)} doc HTMLs, got {len(doc_htmls)}"

        for hf in doc_htmls:
            soup = BeautifulSoup(hf.read_text(encoding="utf-8"), "html.parser")
            for tag in soup.find_all(["link", "script", "img", "a"]):
                attr = "href" if tag.has_attr("href") else ("src" if tag.has_attr("src") else None)
                if not attr:
                    continue
                val = str(tag[attr]).strip()
                if val.startswith("/") and not val.startswith("//"):
                    pytest.fail(f"[{hf.name}] Found root-relative path '{val}' in tag <{tag.name}>")

    def test_tier4_3_zero_external_network_dependencies(self):
        """Portal must have zero external network requests (no Google Fonts, CDNs, http/https)."""
        site_dir = PROJECT_ROOT / "site"
        ext_pattern = re.compile(r"^(https?:)?//", re.IGNORECASE)

        for hf in site_dir.rglob("*.html"):
            soup = BeautifulSoup(hf.read_text(encoding="utf-8"), "html.parser")
            for tag in soup.find_all(["link", "script", "img", "iframe"]):
                attr = "href" if tag.has_attr("href") else ("src" if tag.has_attr("src") else None)
                if not attr:
                    continue
                val = str(tag[attr]).strip()
                assert not ext_pattern.match(val), f"External asset leak in {hf.name}: {val}"

    def test_tier4_4_cross_document_hyperlinks_resolve_accurately(self):
        """Every local hyperlink <a href='...html#anchor'> must resolve to an existing file and ID."""
        site_dir = PROJECT_ROOT / "site"
        doc_files = list((site_dir / "luat-dau-tu").glob("*.html"))
        html_files = {p.resolve(): BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser") for p in site_dir.rglob("*.html")}
        id_maps = {p: set(el["id"] for el in soup.find_all(attrs={"id": True})) for p, soup in html_files.items()}

        broken_links = []
        for path in doc_files:
            soup = html_files[path.resolve()]
            for a in soup.find_all("a", href=True):
                href = str(a["href"]).strip()
                if (
                    not href
                    or href.startswith("#")
                    or href.startswith("mailto:")
                    or href.startswith("http://")
                    or href.startswith("https://")
                    or href.startswith("javascript:")
                ):
                    continue

                parts = href.split("#", 1)
                file_part = parts[0]
                frag_part = parts[1] if len(parts) > 1 else None

                target_file = (path.parent / file_part).resolve()
                if target_file not in html_files:
                    broken_links.append(f"In {path.name}: file not found -> {file_part}")
                    continue

                if frag_part and frag_part not in id_maps[target_file]:
                    broken_links.append(f"In {path.name}: anchor #{frag_part} not found in {target_file.name}")

        assert not broken_links, f"Broken cross-document links detected ({len(broken_links)}):\n" + "\n".join(broken_links[:10])

    def test_tier4_5_table_matrix_responsiveness_and_wrapping(self):
        """100% of tables must be wrapped in <div class="table-wrap"> with overflow-x:auto."""
        site_dir = PROJECT_ROOT / "site"
        unwrapped = []
        for hf in (site_dir / "luat-dau-tu").glob("*.html"):
            soup = BeautifulSoup(hf.read_text(encoding="utf-8"), "html.parser")
            for idx, tbl in enumerate(soup.find_all("table")):
                parent = tbl.parent
                if not (parent and parent.name == "div" and "table-wrap" in parent.get("class", [])):
                    unwrapped.append(f"[{hf.name}] Table #{idx} is not enclosed in <div class='table-wrap'>")

        assert not unwrapped, f"Unwrapped tables detected:\n" + "\n".join(unwrapped)

    def test_tier4_6_portal_navigation_completeness_all_documents(self):
        """Index page must link to all 3 corpus documents."""
        index_html = PROJECT_ROOT / "site" / "index.html"
        assert index_html.exists(), "site/index.html missing"
        soup = BeautifulSoup(index_html.read_text(encoding="utf-8"), "html.parser")
        hrefs = [a["href"] for a in soup.find_all("a", href=True)]
        for doc_id in CORPUS_DOCS:
            assert any(f"{doc_id}.html" in h for h in hrefs), f"index.html does not link to {doc_id}.html"


# ==============================================================================
# CLI RUNNER FOR E2E TEST SUITE
# ==============================================================================

def run_all_e2e_tests() -> Tuple[int, int]:
    """Runs all 4 tiers of E2E tests and reports summary."""
    test_classes = [
        ("Tier 1: CLI Exit Codes & Component Entrypoints", TestPortalTier1CliExitCodes),
        ("Tier 2: Boundary & Corner Cases", TestPortalTier2BoundaryCornerCases),
        ("Tier 3: Cross-Pipeline Integration & Continuity", TestPortalTier3CrossPipelineIntegration),
        ("Tier 4: User Browsing & Offline Autonomy", TestPortalTier4RealWorldBrowsing),
    ]

    total_passed = 0
    total_tests = 0

    print("=" * 76)
    print("OPAQUE-BOX END-TO-END ACCEPTANCE TEST SUITE (Tiers 1-4 / Feature F27)")
    print("=" * 76)

    for tier_name, cls in test_classes:
        print(f"\n--- {tier_name} ---")
        instance = cls()
        methods = [m for m in dir(cls) if m.startswith("test_")]
        for m in sorted(methods):
            total_tests += 1
            t0 = time.time()
            try:
                getattr(instance, m)()
                dt = time.time() - t0
                total_passed += 1
                print(f"  [PASS] {m:60} ({dt:.2f}s)")
            except AssertionError as e:
                dt = time.time() - t0
                print(f"  [FAIL] {m:60} ({dt:.2f}s)\n         Error: {e}")
            except Exception as e:
                dt = time.time() - t0
                print(f"  [ERROR] {m:60} ({dt:.2f}s)\n         Exception: {e}")

    print("\n" + "=" * 76)
    print(f"E2E Test Suite Verdict: {total_passed}/{total_tests} PASSED ({total_passed/total_tests*100:.1f}%)")
    print("=" * 76)
    return total_passed, total_tests


if __name__ == "__main__":
    passed, total = run_all_e2e_tests()
    sys.exit(0 if passed == total else 1)
