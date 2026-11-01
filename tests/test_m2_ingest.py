"""tests/test_m2_ingest.py
Milestone 2 Automated Test Suite:
1. End-to-end CLI execution of scripts/ingest.py (F09, F12).
2. End-to-end CLI execution of scripts/validate_structure.py (F13, Gate 1).
3. Schema conformance of Canonical JSON (Plan v2.1 §5.3).
4. Canonical ID & Anchor validity and uniqueness via scripts/ids.py (F03).
5. Mutation Sensitivity Matrix (8 intentional mutations proving Gate 1 fails on defects).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids
import tests.thu_vien_tam as thu_vien_tam

CORPUS_DOCS = ["L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC"]


# ==============================================================================
# FIXTURES
# ==============================================================================

@pytest.fixture(scope="session")
def run_ingest_pipeline():
    """Executes ingest.py --all once for the test session."""
    cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "ingest.py"), "--all"]
    env = {**os.environ, "PYTHONUTF8": "1"}
    res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
    return res


# ==============================================================================
# 1. TEST INGEST E2E EXECUTION
# ==============================================================================

class TestIngestE2E:
    def test_ingest_all_documents_cli(self, run_ingest_pipeline):
        """Tests that ingest.py --all exits 0 and produces non-empty JSON files for all corpus documents."""
        res = run_ingest_pipeline
        assert res.returncode == 0, f"ingest.py --all failed (exit {res.returncode}):\n{res.stderr}\n{res.stdout}"

        for doc_id in CORPUS_DOCS:
            json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
            assert json_path.exists(), f"Output file missing: {json_path}"
            assert json_path.stat().st_size > 5000, f"File unexpectedly small: {json_path}"

    def test_ingest_single_document_cli(self):
        """Tests that ingest.py --doc-id <doc_id> succeeds independently."""
        doc_id = "L143-2025-QH15"
        cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "ingest.py"), "--doc-id", doc_id]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"ingest.py --doc-id {doc_id} failed:\n{res.stderr}\n{res.stdout}"


# ==============================================================================
# 2. TEST GATE 1 VALIDATOR E2E EXECUTION
# ==============================================================================

class TestGate1ValidatorE2E:
    def test_validate_structure_all_cli(self):
        """Tests that validate_structure.py --all runs successfully with exit code 0."""
        cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "validate_structure.py"), "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"validate_structure.py --all failed:\n{res.stderr}\n{res.stdout}"

    def test_gate1_report_file_integrity(self):
        """Tests that data/reports/gate1_report.json conforms to report schema with passed=true."""
        report_path = PROJECT_ROOT / "data" / "reports" / "gate1_report.json"
        assert report_path.exists(), f"Gate 1 report file missing at {report_path}"

        with open(report_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data.get("gate") == "GATE_1_INGEST"
        assert data.get("passed") is True, f"Gate 1 report overall verdict is False: {data}"
        assert "documents" in data
        with open(PROJECT_ROOT / "data" / "config" / "metadata.json", "r", encoding="utf-8") as f:
            assert len(data["documents"]) == len(json.load(f))

        for doc_id in CORPUS_DOCS:
            assert doc_id in data["documents"], f"Missing {doc_id} in gate1 report"
            doc_res = data["documents"][doc_id]
            assert doc_res["passed"] is True, f"Document {doc_id} failed in Gate 1 report"
            assert doc_res["checks"]["text_invariant"]["diff_lines_count"] == 0
            assert doc_res["checks"]["structural_continuity"]["violations_count"] == 0
            assert doc_res["checks"]["unclassified_nodes"]["unclassified_count"] == 0
            assert doc_res["checks"]["table_matrix_integrity"]["status"] == "PASS"
            assert doc_res["checks"]["id_uniqueness"]["status"] == "PASS"


# ==============================================================================
# 3. TEST CANONICAL JSON SCHEMA CONFORMANCE
# ==============================================================================

class TestCanonicalJsonSchema:
    @pytest.mark.parametrize("doc_id", CORPUS_DOCS)
    def test_schema_top_level_and_nodes(self, doc_id: str):
        """Tests Canonical JSON structure against Plan v2.1 §5.3 schema specifications."""
        json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
        with open(json_path, "r", encoding="utf-8") as f:
            doc = json.load(f)

        assert doc.get("document_id") == doc_id
        assert doc.get("doc_id") == doc_id
        assert doc.get("type") in ("LUAT", "NGHI_DINH", "THONG_TU")
        assert "title" in doc and len(doc["title"]) > 0
        assert "dates" in doc and isinstance(doc["dates"], dict)
        assert "ingest_stats" in doc and isinstance(doc["ingest_stats"], dict)

        nodes = doc.get("nodes") or doc.get("body")
        assert isinstance(nodes, list) and len(nodes) > 0

        valid_types = {
            "PREAMBLE", "CHAPTER", "SECTION", "ARTICLE", "CLAUSE",
            "POINT", "APPENDIX", "FORM", "TRAILER", "UNCLASSIFIED", "TABLE"
        }

        def check_node(n: dict[str, Any]):
            assert "id" in n, f"Node missing 'id': {n}"
            assert "canonical_id" in n, f"Node missing 'canonical_id': {n}"
            assert "anchor" in n, f"Node missing 'anchor': {n}"
            assert n.get("type") in valid_types, f"Invalid node type: {n.get('type')}"
            assert "blocks" in n, f"Node missing 'blocks': {n.get('id')}"
            assert isinstance(n["blocks"], list)

            for b in n["blocks"]:
                b_kind = b.get("kind")
                assert b_kind in ("para", "table"), f"Invalid block kind: {b_kind}"
                if b_kind == "para":
                    assert "text" in b and isinstance(b["text"], str)
                elif b_kind == "table":
                    assert "grid_cols" in b and b["grid_cols"] > 0
                    assert "rows" in b and isinstance(b["rows"], list)
                    for r in b["rows"]:
                        assert "cells" in r and isinstance(r["cells"], list)
                        for cell in r["cells"]:
                            assert "colspan" in cell and cell["colspan"] > 0
                            assert "rowspan" in cell and cell["rowspan"] > 0
                            assert "vmerge" in cell and cell["vmerge"] in ("none", "restart", "continue")
                            assert "blocks" in cell and isinstance(cell["blocks"], list)

            for child in n.get("children", []):
                check_node(child)

        for top_node in nodes:
            check_node(top_node)


# ==============================================================================
# 4. TEST CANONICAL ID & ANCHOR CONFORMANCE (scripts/ids.py)
# ==============================================================================

class TestIdConformity:
    @pytest.mark.parametrize("doc_id", CORPUS_DOCS)
    def test_canonical_ids_format_and_uniqueness(self, doc_id: str):
        """Tests validity, round-trip parsing, anchor conformity, and uniqueness via scripts/ids.py."""
        json_path = PROJECT_ROOT / "data" / "documents" / f"{doc_id}.json"
        with open(json_path, "r", encoding="utf-8") as f:
            doc = json.load(f)

        all_ids: list[str] = []

        def collect_ids(n: dict[str, Any]):
            cid = n.get("id") or n.get("canonical_id")
            if cid:
                all_ids.append(cid)
                # Verify parse_canonical_id
                parsed = ids.parse_canonical_id(cid)
                assert parsed["doc_id"] == doc_id
                # Verify to_anchor
                anchor = ids.to_anchor(cid)
                assert n.get("anchor") == anchor
                assert ids.parse_anchor(anchor)["doc_id"] == doc_id

            for b in n.get("blocks", []):
                if b.get("kind") == "table" and "id" in b:
                    tid = b["id"]
                    all_ids.append(tid)
                    assert ids.to_anchor(tid) == ids.make_anchor(tid)

            for child in n.get("children", []):
                collect_ids(child)

        nodes = doc.get("nodes") or doc.get("body") or []
        for n in nodes:
            collect_ids(n)

        # Must pass assert_unique without error (0 collisions)
        ids.assert_unique(all_ids)


# ==============================================================================
# 5. TEST MUTATION SENSITIVITY (PRINCIPLE 7: GATES MUST PROVE THEY CAN FAIL)
# ==============================================================================

class TestValidatorMutations:
    """Executes 10 intentional mutations (MUT-1 through MUT-10) in isolated temporary workspaces
    to prove that scripts/validate_structure.py fails (exit 1) on corruptions.
    """

    def _run_mutation(self, mutator_fn, doc_id: str = "L143-2025-QH15") -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for folder in ["data", "scripts"]:
                shutil.copytree(PROJECT_ROOT / folder, tmp / folder)
            thu_vien_tam.dung_source_tam(tmp)  # tệp gốc từ thư viện của kho (L4a)

            mutator_fn(tmp)

            cmd = [
                sys.executable,
                str(tmp / "scripts" / "validate_structure.py"),
                "--doc-id", doc_id,
                "--data-dir", str(tmp / "data"),
                "--source-dir", str(tmp / "source" / "luat-dau-tu"),
                "--output", str(tmp / "data" / "reports" / "gate1_report.json"),
            ]
            env = {**os.environ, "PYTHONUTF8": "1"}
            res = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True)
            return res

    def test_mutation_1_altered_character_in_text(self):
        """MUT-1: Altered character in text must cause Gate 1 to FAIL (0-diff violation)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            found = False
            for n in data["nodes"]:
                for ch in n.get("children", []):
                    if ch.get("type") == "ARTICLE" and ch.get("number") == "1":
                        ch["blocks"][0]["text"] += " (ALTERED)"
                        found = True
                        break
                if found:
                    break
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch altered text!"
        assert "diff lines detected" in res.stdout or "FAIL" in res.stdout

    def test_mutation_2_missing_article(self):
        """MUT-2: Missing Article 2 must cause Gate 1 to FAIL (article sequence break)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            for n in data["nodes"]:
                n["children"] = [
                    ch for ch in n.get("children", [])
                    if not (ch.get("type") == "ARTICLE" and ch.get("number") == "2")
                ]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch missing Article 2!"
        assert "FAIL" in res.stdout

    def test_mutation_3_dropped_table(self):
        """MUT-3: Dropped table in Appendix I must cause Gate 1 to FAIL (table count mismatch)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            for n in data["nodes"]:
                if n.get("type") == "APPENDIX":
                    n["blocks"] = [b for b in n.get("blocks", []) if b.get("kind") != "table"]
                    break
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch dropped table!"
        assert "FAIL" in res.stdout

    def test_mutation_4_clause_sequence_jump(self):
        """MUT-4: Clause sequence jump (1 -> 5) must cause Gate 1 to FAIL (clause continuity)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            modified = False
            for n in data["nodes"]:
                for art in n.get("children", []):
                    clauses = [c for c in art.get("children", []) if c.get("type") == "CLAUSE"]
                    if len(clauses) >= 2:
                        clauses[1]["number"] = "5"
                        modified = True
                        break
                if modified:
                    break
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch clause sequence jump!"
        assert "FAIL" in res.stdout

    def test_mutation_5_point_sequence_jump(self):
        """MUT-5: Point sequence jump (a -> d) must cause Gate 1 to FAIL (point continuity)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            modified = False
            for n in data["nodes"]:
                for art in n.get("children", []):
                    for cl in art.get("children", []):
                        points = [pt for pt in cl.get("children", []) if pt.get("type") == "POINT"]
                        if len(points) >= 2:
                            points[1]["number"] = "d"
                            modified = True
                            break
                    if modified:
                        break
                if modified:
                    break
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch point sequence jump!"
        assert "FAIL" in res.stdout

    def test_mutation_6_corrupted_table_grid_cols(self):
        """MUT-6: Row sum(colspan) != grid_cols must cause Gate 1 to FAIL (table matrix integrity)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            corrupted = False
            for n in data["nodes"]:
                for b in n.get("blocks", []):
                    if b.get("kind") == "table" and b.get("rows"):
                        b["rows"][0]["cells"][0]["colspan"] += 2
                        corrupted = True
                        break
                if corrupted:
                    break
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch broken table grid!"
        assert "FAIL" in res.stdout

    def test_mutation_7_corrupted_sha256(self):
        """MUT-7: Corrupted SHA-256 in metadata.json must cause Gate 1 to FAIL (source integrity)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "config" / "metadata.json"
            with open(p, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["L143-2025-QH15"]["sha256"] = "0" * 64
            with open(p, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch corrupted SHA-256!"
        assert "FAIL" in res.stdout

    def test_mutation_8_unverified_human_counts(self):
        """MUT-8: counts_verified_by_human=false without --draft must cause Gate 1 to FAIL."""
        def mutate(tmp: Path):
            p = tmp / "data" / "config" / "metadata.json"
            with open(p, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["L143-2025-QH15"]["counts_verified_by_human"] = False
            with open(p, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch unverified human counts!"
        assert "FAIL" in res.stdout

    def test_mutation_9_corrupt_chapter_sequence(self):
        """MUT-9: Corrupt Chapter sequence (I -> III) must cause Gate 1 to FAIL (chapter continuity)."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            corrupted = False
            for n in data["nodes"]:
                if n.get("type") == "CHAPTER":
                    n["number"] = "III"
                    corrupted = True
                    break
            assert corrupted, "Did not find Chapter node to corrupt!"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch corrupt chapter sequence!"
        assert "FAIL" in res.stdout

    def test_mutation_10_duplicate_anchor(self):
        """MUT-10: Injected duplicate anchor and anchor mismatch must cause Gate 1 to FAIL."""
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            articles = []
            for n in data["nodes"]:
                for ch in n.get("children", []):
                    if ch.get("type") == "ARTICLE" and "anchor" in ch:
                        articles.append(ch)
            assert len(articles) >= 2, "Expected at least 2 articles with anchors!"
            articles[1]["anchor"] = articles[0]["anchor"]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res = self._run_mutation(mutate)
        assert res.returncode != 0, "Validator failed to catch duplicate anchor / anchor mismatch!"
        assert "FAIL" in res.stdout

