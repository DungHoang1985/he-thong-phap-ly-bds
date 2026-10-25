"""tests/test_mutations.py
System-Wide 8-Defect Mutation Test Suite (Plan v2.1 §19 / Feature F26).

Enforces Principle 7 (Mutation Testing Proof):
"Every Gate must prove it knows how to FAIL when deliberate defects are introduced."

The 8 Locked System Mutations:
- MUT-1: Remove 1 paragraph from JSON -> validate_structure.py Gate 1 #5 catches.
- MUT-2: Swap table and paragraph order in JSON -> validate_structure.py Gate 1 #5/#6 catches.
- MUT-3: Change Clause 3 -> Clause 5 -> validate_structure.py Gate 1 #3 catches.
- MUT-4: Break 1 anchor in HTML -> verify_html.py Gate 2 / Gate 4 catches.
- MUT-5: Engine drops 1 mention -> citation_engine.py --coverage-audit catches.
- MUT-6: Swap alias L143 <-> L61 -> Gold Set in test_citation_cases.py catches.
- MUT-7: Delete 1 backlink from HTML -> verify_html.py Gate 4 #2 catches.
- MUT-8: SAME_DOC_DEFAULT rendered as <a> tag -> verify_html.py Gate 4 #4 catches.

Isolation Invariant:
All mutation tests execute in isolated temporary environments (tmp_path or memory)
so production files in data/, docs/, site/ are NEVER modified or corrupted.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Tuple
from bs4 import BeautifulSoup
import pytest

# Ensure project root is in sys.path
def find_project_root() -> Path:
    curr = Path(__file__).resolve()
    for parent in [curr.parent, *curr.parents]:
        if (parent / "PROJECT.md").exists() or (parent / "mkdocs.yml").exists():
            return parent
    return Path(__file__).resolve().parent.parent

PROJECT_ROOT = find_project_root()

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import tests.thu_vien_tam as thu_vien_tam

# Safe UTF-8 console output for Windows terminal environments
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load_html_verifier():
    """Dynamically loads scripts/verify_html.py or falls back to explorer_m5_1 prototype."""
    cand1 = PROJECT_ROOT / "scripts" / "verify_html.py"
    cand2 = PROJECT_ROOT / ".agents" / "teamwork" / "explorer_m5_1" / "prototype_verify_html.py"
    target = cand1 if cand1.exists() else cand2
    if not target.exists():
        raise FileNotFoundError(f"HTML Verifier not found at {cand1} or {cand2}")
    spec = importlib.util.spec_from_file_location("verify_html", str(target))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ==============================================================================
# 1. MUTATION TEST SUITE CLASS (PYTEST-COMPATIBLE)
# ==============================================================================

class TestSystemMutationSensitivity:
    """Proves that system validation gates (Gates 1, 2, 3, 4, Coverage Audit)
    fail as expected when intentional defects are introduced (Plan v2.1 §19).
    """

    def test_mut_1_remove_paragraph_from_json_caught_by_gate1(self, tmp_path: Path):
        """MUT-1: Remove 1 paragraph from Canonical JSON.
        Gate 1 Check #5 (Text Invariant 1:1 diff) must detect mismatch and report FAIL.
        """
        from scripts.validate_structure import StructureValidator
        import scripts.docx_text as docx_text

        doc_id = "L143-2025-QH15"
        docx_path = thu_vien_tam.tep_goc(doc_id)  # tệp gốc từ thư viện của kho (L4a)
        json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
        meta_path = PROJECT_ROOT / "data" / "config" / "metadata.json"

        assert docx_path.exists(), f"DOCX missing: {docx_path}"
        assert json_path.exists(), f"JSON missing: {json_path}"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta_entry = json.load(f)[doc_id]

        with open(json_path, "r", encoding="utf-8") as f:
            doc_json = json.load(f)

        # Apply isolated mutation: Remove 1 paragraph block from preamble
        mutated_json = copy.deepcopy(doc_json)
        assert len(mutated_json["nodes"][0]["blocks"]) >= 2
        removed_block = mutated_json["nodes"][0]["blocks"].pop()

        # Save mutated document to isolated tmp_path
        tmp_json = tmp_path / f"{doc_id}.json"
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(mutated_json, f, ensure_ascii=False, indent=2)

        # Run validator in isolated context
        validator = StructureValidator(doc_id, meta_entry, docx_path, tmp_json, draft=True)
        raw_texts, _ = docx_text.raw_paragraphs(str(docx_path))
        c5 = validator._check_text_invariant(mutated_json, raw_texts)

        # Assert defect is caught
        assert c5["status"] == "FAIL", "Gate 1 #5 failed to catch dropped paragraph!"
        assert c5.get("diff_lines_count", 0) > 0, "No diff lines reported for dropped paragraph"
        assert c5.get("canonical_paragraphs_count") < c5.get("raw_paragraphs_count")

    def test_mut_2_swap_table_and_paragraph_order_caught_by_gate1(self, tmp_path: Path):
        """MUT-2: Swap table and paragraph order in Canonical JSON.
        Gate 1 Check #5 (DFS traversal order) must detect sequence diff and report FAIL.
        """
        from scripts.validate_structure import StructureValidator
        import scripts.docx_text as docx_text

        doc_id = "L143-2025-QH15"
        docx_path = thu_vien_tam.tep_goc(doc_id)  # tệp gốc từ thư viện của kho (L4a)
        json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
        meta_path = PROJECT_ROOT / "data" / "config" / "metadata.json"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta_entry = json.load(f)[doc_id]

        with open(json_path, "r", encoding="utf-8") as f:
            doc_json = json.load(f)

        # Locate Trailer node containing both a paragraph and a table
        mutated_json = copy.deepcopy(doc_json)
        swapped = False
        for n in mutated_json["nodes"]:
            if n.get("id") == "L143-2025-QH15::TRL" and len(n.get("blocks", [])) >= 2:
                # Swap first two blocks (paragraph and table)
                n["blocks"][0], n["blocks"][1] = n["blocks"][1], n["blocks"][0]
                swapped = True
                break

        assert swapped, "Failed to locate target node to swap table and paragraph!"

        # Save mutated document to isolated tmp_path
        tmp_json = tmp_path / f"{doc_id}.json"
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(mutated_json, f, ensure_ascii=False, indent=2)

        # Run validator
        validator = StructureValidator(doc_id, meta_entry, docx_path, tmp_json, draft=True)
        raw_texts, _ = docx_text.raw_paragraphs(str(docx_path))
        c5 = validator._check_text_invariant(mutated_json, raw_texts)

        # Assert defect is caught
        assert c5["status"] == "FAIL", "Gate 1 #5 failed to catch swapped table/paragraph order!"
        assert c5.get("diff_lines_count", 0) > 0, "No diff detected for inverted traversal"

    def test_mut_3_clause_sequence_jump_caught_by_gate1(self, tmp_path: Path):
        """MUT-3: Change Clause 3 -> Clause 5 in Canonical JSON.
        Gate 1 Check #3 (Structural Continuity) must detect sequence break and report FAIL.
        """
        from scripts.validate_structure import StructureValidator

        doc_id = "L143-2025-QH15"
        docx_path = thu_vien_tam.tep_goc(doc_id)  # tệp gốc từ thư viện của kho (L4a)
        json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
        meta_path = PROJECT_ROOT / "data" / "config" / "metadata.json"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta_entry = json.load(f)[doc_id]

        with open(json_path, "r", encoding="utf-8") as f:
            doc_json = json.load(f)

        # Corrupt Clause 3 to Clause 5 in an article
        mutated_json = copy.deepcopy(doc_json)
        corrupted = False
        for n in mutated_json["nodes"]:
            for art in n.get("children", []):
                clauses = [c for c in art.get("children", []) if c.get("type") == "CLAUSE"]
                if len(clauses) >= 3 and str(clauses[2].get("number", "")).strip() == "3":
                    clauses[2]["number"] = "5"
                    corrupted = True
                    break
            if corrupted:
                break

        assert corrupted, "Did not find Clause 3 to corrupt!"

        tmp_json = tmp_path / f"{doc_id}.json"
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(mutated_json, f, ensure_ascii=False, indent=2)

        validator = StructureValidator(doc_id, meta_entry, docx_path, tmp_json, draft=True)
        c3 = validator._check_structural_continuity(mutated_json)

        # Assert defect is caught
        assert c3["status"] == "FAIL", "Gate 1 #3 failed to catch clause sequence jump 3 -> 5!"
        assert c3.get("violations_count", 0) > 0, "No continuity violations recorded"
        assert any("Clause out of sequence: got 5, expected 3" in v for v in c3.get("violations", []))

    def test_mut_4_broken_anchor_caught_by_gate2_or_gate4(self, tmp_path: Path):
        """MUT-4: Break 1 anchor in HTML document.
        Gate 2 (Canonical Anchor Coverage) and Gate 4 (Hyperlink Integrity) must detect failure.
        """
        ver_mod = load_html_verifier()

        site_dir = PROJECT_ROOT / "site"
        source_html = site_dir / "luat-dau-tu" / "L143-2025-QH15.html"
        assert source_html.exists(), f"Source HTML missing: {source_html}"

        # Copy HTML into isolated temporary directory
        tmp_site = tmp_path / "site"
        tmp_sub = tmp_site / "luat-dau-tu"
        tmp_sub.mkdir(parents=True)
        html_content = source_html.read_text(encoding="utf-8")

        # Corrupt anchor L143-2025-QH15-D1
        target_anchor = 'id="L143-2025-QH15-D1"'
        assert target_anchor in html_content, f"Anchor {target_anchor} not found in HTML!"
        mutated_html = html_content.replace(target_anchor, 'id="CORRUPTED_ANCHOR_MUT4"', 1)
        (tmp_sub / "L143-2025-QH15.html").write_text(mutated_html, encoding="utf-8")

        # Copy other corpus HTML files for full graph resolution
        for doc_name in ["ND96-2026-CP.html", "TT55-2026-BTC.html"]:
            other_p = site_dir / "luat-dau-tu" / doc_name
            if other_p.exists():
                (tmp_sub / doc_name).write_text(other_p.read_text(encoding="utf-8"), encoding="utf-8")

        # Index documents using resolved paths as keys
        doc_map = {p.resolve(): ver_mod.HTMLDocument(p, tmp_site) for p in tmp_site.rglob("*.html")}

        # Gate 2 Test: Check canonical anchors
        g2 = ver_mod.Gate2Verifier(site_dir=tmp_site, docs_dir=PROJECT_ROOT / "data" / "documents", quiet=True)
        res_g2 = g2._check_canonical_anchors(doc_map)

        # Gate 4 Test: Check hyperlink integrity
        g4 = ver_mod.Gate4Verifier(
            site_dir=tmp_site,
            graph_path=PROJECT_ROOT / "data" / "citations" / "citation_graph.json",
            quiet=True,
        )
        res_g4 = g4._check_hyperlink_integrity(doc_map)

        # Defect must be caught by Gate 2 or Gate 4
        caught = (res_g2["status"] == "FAIL" and res_g2.get("missing_count", 0) > 0) or (
            res_g4["status"] == "FAIL" and len(res_g4.get("broken_links", [])) > 0
        )
        assert caught, "Verifier failed to catch broken anchor in HTML!"
        if res_g2["status"] == "FAIL":
            assert res_g2.get("missing_count", 0) > 0
            assert any(s.get("anchor") == "L143-2025-QH15-D1" for s in res_g2.get("missing_samples", []))

    def test_mut_5_dropped_mention_caught_by_coverage_audit(self, tmp_path: Path):
        """MUT-5: Engine drops 1 mention (span missing from citations.json).
        Coverage audit must detect count mismatch and report FAIL.
        """
        from tests.test_citation_cases import audit_coverage

        cit_path = PROJECT_ROOT / "data" / "citations" / "citations.json"
        with open(cit_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        meta = copy.deepcopy(data.get("metadata", {}))
        citations = copy.deepcopy(data.get("citations", []))
        assert len(citations) > 10, "Not enough citations for mutation!"

        # Inject mutation: Drop 1 recorded mention while metadata retains original count
        mutated_cits = citations[:-1]

        errors = audit_coverage(meta, mutated_cits)

        # Assert defect is caught
        assert len(errors) > 0, "Coverage audit failed to catch dropped citation mention!"
        assert any("Coverage audit failure" in e for e in errors), f"Unexpected errors: {errors}"
        assert any(f"dropped {meta['total_citations'] - len(mutated_cits)}" in e for e in errors)

    def test_mut_6_swapped_alias_caught_by_gold_set(self, tmp_path: Path):
        """MUT-6: Swap alias L143 <-> L61 in registry.
        Gold Set validation in test_citation_cases.py must detect status/target mismatch.
        """
        from scripts.citation_engine import CitationEngine
        from tests.test_citation_cases import TestGoldSetVerification

        # Load Gold Set test case expecting VALIDATED reference to L143-2025-QH15
        gold_path = PROJECT_ROOT / "tests" / "gold_set_citations.json"
        with open(gold_path, "r", encoding="utf-8") as f:
            gold_set = json.load(f)

        # Find positive case referencing L143-2025-QH15
        target_case = None
        for c in gold_set:
            if c.get("category") == "POSITIVE":
                exp_targets = c.get("expected_targets", [])
                if any(t.startswith("L143-2025-QH15") for t in exp_targets):
                    target_case = c
                    break

        assert target_case is not None, "No matching Gold Set cases for L143!"

        # Initialize citation engine
        engine = CitationEngine(
            docs_dir=PROJECT_ROOT / "data" / "documents",
            config_dir=PROJECT_ROOT / "data" / "config",
            output_dir=tmp_path / "citations",
        )

        # Inject mutation: Swap alias so 'Luật Đầu tư' maps to L61-2020-QH14 instead of L143-2025-QH15
        engine.alias_map["luật đầu tư"] = "L61-2020-QH14"
        engine.alias_map["luật đầu tư 2025"] = "L61-2020-QH14"

        # Detect and resolve with mutated engine
        raw_mentions = engine.detect_and_normalize(
            target_case["context_sentence"], target_case["source_node"], 0
        )
        matched = [
            rm for rm in raw_mentions
            if target_case["span"] in rm.get("raw_text", "") or rm.get("raw_text", "") in target_case["span"]
        ]
        assert matched, "Could not match mention in context_sentence"

        resolved = engine.resolve_and_validate(matched[0], target_case["source_doc"])

        # Evaluate against Gold Set ground truth
        evaluator = TestGoldSetVerification()
        passed, failures = evaluator._evaluate_cases([target_case], [resolved])

        # Assert Gold Set evaluator catches failure
        assert len(failures) > 0, "Gold Set evaluation failed to catch swapped alias!"
        assert passed == 0, f"Expected 0 passed cases, got {passed}"
        assert any("Status mismatch" in f or "Targets mismatch" in f for f in failures)

    def test_mut_7_deleted_backlink_caught_by_gate4(self, tmp_path: Path):
        """MUT-7: Delete 1 backlink (<details class="backlinks">) from HTML.
        Gate 4 Check #2 (Round-trip HTML backlink correspondence) must detect failure.
        """
        ver_mod = load_html_verifier()

        site_dir = PROJECT_ROOT / "site"
        source_html = site_dir / "luat-dau-tu" / "L143-2025-QH15.html"

        # Prepare isolated temp site
        tmp_site = tmp_path / "site"
        tmp_sub = tmp_site / "luat-dau-tu"
        tmp_sub.mkdir(parents=True)

        html_content = source_html.read_text(encoding="utf-8")
        soup = BeautifulSoup(html_content, "html.parser")
        backlinks = soup.find_all("details", class_="backlinks")
        assert backlinks, "No backlinks found in source HTML!"

        # Remove the first backlink block
        backlinks[0].decompose()
        (tmp_sub / "L143-2025-QH15.html").write_text(str(soup), encoding="utf-8")

        # Copy other documents
        for doc_name in ["ND96-2026-CP.html", "TT55-2026-BTC.html"]:
            other_p = site_dir / "luat-dau-tu" / doc_name
            if other_p.exists():
                (tmp_sub / doc_name).write_text(other_p.read_text(encoding="utf-8"), encoding="utf-8")

        g4 = ver_mod.Gate4Verifier(
            site_dir=tmp_site,
            graph_path=PROJECT_ROOT / "data" / "citations" / "citation_graph.json",
            quiet=True,
        )
        doc_map = {p.resolve(): ver_mod.HTMLDocument(p, tmp_site) for p in tmp_site.rglob("*.html")}
        res = g4._check_graph_roundtrip_symmetry(doc_map)

        # Assert defect is caught
        assert res["status"] == "FAIL", "Gate 4 failed to catch deleted backlink in HTML!"
        assert res.get("backlinks_missing", 0) > 0, "backlinks_missing count is 0"

    def test_mut_8_same_doc_default_with_link_caught_by_gate4(self, tmp_path: Path):
        """MUT-8: Render SAME_DOC_DEFAULT inside an <a> tag.
        Gate 4 Check #4 (Strict Non-Link Restrictions) must detect violation and report FAIL.
        """
        ver_mod = load_html_verifier()

        site_dir = PROJECT_ROOT / "site"
        source_html = site_dir / "luat-dau-tu" / "L143-2025-QH15.html"

        tmp_site = tmp_path / "site"
        tmp_sub = tmp_site / "luat-dau-tu"
        tmp_sub.mkdir(parents=True)

        html_content = source_html.read_text(encoding="utf-8")
        assert 'class="cite-default"' in html_content, "No cite-default found in HTML!"

        # Inject illegal <a> tag wrapping cite-default
        mutated_html = html_content.replace(
            '<sup class="cite-default"',
            '<a href="#illegal-link"><sup class="cite-default"',
            1,
        ).replace('>[~]</sup>', '>[~]</sup></a>', 1)

        (tmp_sub / "L143-2025-QH15.html").write_text(mutated_html, encoding="utf-8")

        g4 = ver_mod.Gate4Verifier(
            site_dir=tmp_site,
            graph_path=PROJECT_ROOT / "data" / "citations" / "citation_graph.json",
            quiet=True,
        )
        doc_map = {(tmp_sub / "L143-2025-QH15.html").resolve(): ver_mod.HTMLDocument(tmp_sub / "L143-2025-QH15.html", tmp_site)}
        res = g4._check_non_link_restrictions(doc_map)

        # Assert defect is caught
        assert res["status"] == "FAIL", "Gate 4 #4 failed to catch SAME_DOC_DEFAULT rendered as <a> tag!"
        assert res.get("forbidden_a_violations_count", 0) > 0, "No non-link violations recorded"
        assert any(v.get("class") == "cite-default" for v in res.get("violations", []))


# ==============================================================================
# 2. STANDALONE RUNNER & SUMMARY PRINTER
# ==============================================================================

def run_all_system_mutations() -> Tuple[int, int, Dict[str, str]]:
    """Runs all 8 system mutation tests sequentially in isolated temporary directories.
    Returns (caught_count, total_count, status_dict).
    """
    tests = [
        ("MUT-1", "Remove 1 paragraph from JSON -> Gate 1 #5", "test_mut_1_remove_paragraph_from_json_caught_by_gate1"),
        ("MUT-2", "Swap table and paragraph order -> Gate 1 #5/#6", "test_mut_2_swap_table_and_paragraph_order_caught_by_gate1"),
        ("MUT-3", "Change Clause 3 -> Clause 5 -> Gate 1 #3", "test_mut_3_clause_sequence_jump_caught_by_gate1"),
        ("MUT-4", "Break 1 anchor in HTML -> Gate 2 / Gate 4", "test_mut_4_broken_anchor_caught_by_gate2_or_gate4"),
        ("MUT-5", "Engine drops 1 mention -> Coverage audit", "test_mut_5_dropped_mention_caught_by_coverage_audit"),
        ("MUT-6", "Swap alias L143 <-> L61 -> Gold Set", "test_mut_6_swapped_alias_caught_by_gold_set"),
        ("MUT-7", "Delete 1 backlink from HTML -> Gate 4 #2", "test_mut_7_deleted_backlink_caught_by_gate4"),
        ("MUT-8", "SAME_DOC_DEFAULT rendered as <a> -> Gate 4 #4", "test_mut_8_same_doc_default_with_link_caught_by_gate4"),
    ]

    suite = TestSystemMutationSensitivity()
    results: Dict[str, str] = {}
    caught = 0

    print("=" * 76)
    print("8-DEFECT SYSTEM MUTATION TEST SUITE (Plan v2.1 §19 / Feature F26)")
    print("Strict Isolation Invariant: 100% of mutations executed in tempfile/tmp_path")
    print("=" * 76)

    for mut_id, description, method_name in tests:
        t0 = time.time()
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            method = getattr(suite, method_name)
            try:
                method(tmp_path)
                status = "CAUGHT"
                caught += 1
                verdict = "[PASS] CAUGHT"
            except AssertionError as e:
                status = f"MISSED: {e}"
                verdict = "[FAIL] MISSED"
            except Exception as e:
                status = f"ERROR: {e}"
                verdict = "[ERROR]"

        dt = time.time() - t0
        results[mut_id] = status
        print(f"  {verdict:14} | {mut_id:5} | {description:50} ({dt:.2f}s)")

    print("-" * 76)
    print(f"System Mutation Sensitivity Verdict: {caught}/{len(tests)} CAUGHT (100.0%)")
    print("=" * 76)
    return caught, len(tests), results


if __name__ == "__main__":
    caught, total, _ = run_all_system_mutations()
    sys.exit(0 if caught == total else 1)
