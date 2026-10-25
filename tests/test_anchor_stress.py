"""tests/test_anchor_stress.py
Standalone Adversarial Test Script: Gate 1 Remediated Anchor Stress Testing.

Verifies that scripts/validate_structure.py strictly detects and rejects:
1. Injected anchor mismatch on top-level nodes (e.g. node["anchor"] = "wrong-anchor").
2. Injected duplicate anchor across different nodes (e.g. node2["anchor"] = node1["anchor"]).
3. Injected anchor mismatch on nested structural nodes (Clause and Point nodes).
4. Injected duplicate anchor across different node types (e.g. Clause duplicating Article anchor).
5. Cross-corpus verification across all 3 documents (L143-2025-QH15, ND96-2026-CP, TT55-2026-BTC).

Each corruption must cause validate_structure.py to:
- Exit with returncode == 1.
- Report "[FAIL]" with "id_uniqueness: Canonical ID duplication or anchor collision detected".
- Record "Anchor mismatches" or "Duplicate anchors detected" in gate1_report.json under id_uniqueness check.

Can be run standalone via `python tests/test_anchor_stress.py` or via `pytest`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import tests.thu_vien_tam as thu_vien_tam


def run_validator_in_isolated_env(
    mutator_fn: Callable[[Path], None],
    doc_id: str = "L143-2025-QH15",
) -> tuple[subprocess.CompletedProcess, dict[str, Any]]:
    """Copies required directories to a temporary workspace, applies mutation, runs validator,
    and returns (subprocess.CompletedProcess, report_json_dict).
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for folder in ["data", "scripts"]:
            shutil.copytree(PROJECT_ROOT / folder, tmp / folder)
        thu_vien_tam.dung_source_tam(tmp)  # tệp gốc từ thư viện của kho (L4a)

        # Apply adversarial modification
        mutator_fn(tmp)

        report_file = tmp / "data" / "reports" / "gate1_report.json"
        cmd = [
            sys.executable,
            str(tmp / "scripts" / "validate_structure.py"),
            "--doc-id", doc_id,
            "--data-dir", str(tmp / "data"),
            "--source-dir", str(tmp / "source" / "luat-dau-tu"),
            "--output", str(report_file),
        ]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True)

        report_dict: dict[str, Any] = {}
        if report_file.exists():
            with open(report_file, "r", encoding="utf-8") as f:
                report_dict = json.load(f)

        return res, report_dict


# ==============================================================================
# PYTEST TEST CLASSES
# ==============================================================================

class TestAnchorMismatchStress:
    """Stress tests verifying rejection of anchor mismatches against canonical IDs."""

    @pytest.mark.parametrize("doc_id", ["L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC"])
    def test_injected_anchor_mismatch_article(self, doc_id: str):
        """Injects node['anchor'] = 'wrong-anchor' on an Article node.
        Must cause validate_structure.py to exit with code 1 and record anchor mismatch.
        """
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / f"{doc_id}.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)

            found = False
            for n in data["nodes"]:
                if n.get("type") == "ARTICLE":
                    n["anchor"] = "wrong-anchor"
                    found = True
                    break
                for ch in n.get("children", []):
                    if ch.get("type") == "ARTICLE":
                        ch["anchor"] = "wrong-anchor"
                        found = True
                        break
                if found:
                    break

            assert found, f"No Article node found in {doc_id}.json"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res, report = run_validator_in_isolated_env(mutate, doc_id=doc_id)
        assert res.returncode == 1, (
            f"Validator failed to reject anchor mismatch for {doc_id} (exit {res.returncode}):\n{res.stdout}"
        )
        assert "FAIL" in res.stdout
        assert "id_uniqueness" in res.stdout
        # Verify in report
        check = report["documents"][doc_id]["checks"]["id_uniqueness"]
        assert check["status"] == "FAIL"
        assert "Anchor mismatches" in check.get("error", "")
        assert "wrong-anchor" in check.get("error", "")

    @pytest.mark.parametrize("doc_id", ["L143-2025-QH15", "ND96-2026-CP"])
    def test_injected_anchor_mismatch_clause(self, doc_id: str):
        """Injects node['anchor'] = 'corrupted-clause-anchor' on a nested Clause node.
        Must cause validate_structure.py to exit with code 1 and record anchor mismatch.
        """
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / f"{doc_id}.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)

            found = False
            for n in data["nodes"]:
                for art in n.get("children", []):
                    for cl in art.get("children", []):
                        if cl.get("type") == "CLAUSE":
                            cl["anchor"] = "corrupted-clause-anchor"
                            found = True
                            break
                    if found:
                        break
                if found:
                    break

            assert found, f"No Clause node found in {doc_id}.json"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res, report = run_validator_in_isolated_env(mutate, doc_id=doc_id)
        assert res.returncode == 1, (
            f"Validator failed to reject clause anchor mismatch (exit {res.returncode}):\n{res.stdout}"
        )
        assert "FAIL" in res.stdout
        assert "id_uniqueness" in res.stdout
        check = report["documents"][doc_id]["checks"]["id_uniqueness"]
        assert check["status"] == "FAIL"
        assert "Anchor mismatches" in check.get("error", "")
        assert "corrupted-clause-anchor" in check.get("error", "")

    @pytest.mark.parametrize("doc_id", ["L143-2025-QH15", "ND96-2026-CP"])
    def test_injected_anchor_mismatch_point(self, doc_id: str):
        """Injects node['anchor'] = 'corrupted-point-anchor' on a nested Point node.
        Must cause validate_structure.py to exit with code 1 and record anchor mismatch.
        """
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / f"{doc_id}.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)

            found = False
            for n in data["nodes"]:
                for art in n.get("children", []):
                    for cl in art.get("children", []):
                        for pt in cl.get("children", []):
                            if pt.get("type") == "POINT":
                                pt["anchor"] = "corrupted-point-anchor"
                                found = True
                                break
                        if found:
                            break
                    if found:
                        break
                if found:
                    break

            assert found, f"No Point node found in {doc_id}.json"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res, report = run_validator_in_isolated_env(mutate, doc_id=doc_id)
        assert res.returncode == 1, (
            f"Validator failed to reject point anchor mismatch (exit {res.returncode}):\n{res.stdout}"
        )
        assert "FAIL" in res.stdout
        assert "id_uniqueness" in res.stdout
        check = report["documents"][doc_id]["checks"]["id_uniqueness"]
        assert check["status"] == "FAIL"
        assert "Anchor mismatches" in check.get("error", "")
        assert "corrupted-point-anchor" in check.get("error", "")


class TestDuplicateAnchorStress:
    """Stress tests verifying rejection of duplicate anchors across different nodes."""

    @pytest.mark.parametrize("doc_id", ["L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC"])
    def test_injected_duplicate_anchor_same_type(self, doc_id: str):
        """Injects node2['anchor'] = node1['anchor'] across two distinct Article nodes.
        Note: Canonical IDs remain distinct, so ID check alone would NOT catch this.
        Must cause validate_structure.py to exit with code 1 and report duplicate anchors.
        """
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / f"{doc_id}.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)

            articles: list[dict[str, Any]] = []
            for n in data["nodes"]:
                if n.get("type") == "ARTICLE" and "anchor" in n:
                    articles.append(n)
                for ch in n.get("children", []):
                    if ch.get("type") == "ARTICLE" and "anchor" in ch:
                        articles.append(ch)

            assert len(articles) >= 2, f"Expected at least 2 articles in {doc_id}.json"
            target_anchor = articles[0]["anchor"]
            articles[1]["anchor"] = target_anchor

            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res, report = run_validator_in_isolated_env(mutate, doc_id=doc_id)
        assert res.returncode == 1, (
            f"Validator failed to reject duplicate anchor in {doc_id} (exit {res.returncode}):\n{res.stdout}"
        )
        assert "FAIL" in res.stdout
        assert "id_uniqueness" in res.stdout
        check = report["documents"][doc_id]["checks"]["id_uniqueness"]
        assert check["status"] == "FAIL"
        assert "Duplicate anchors detected" in check.get("error", "") or "Anchor mismatches" in check.get("error", "")

    def test_injected_duplicate_anchor_cross_type(self):
        """Injects duplicate anchor between an Article and a Clause:
        clause['anchor'] = article['anchor'].
        Must cause validate_structure.py to exit with code 1.
        """
        def mutate(tmp: Path):
            p = tmp / "data" / "documents" / "L143-2025-QH15.json"
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)

            article = None
            clause = None
            for n in data["nodes"]:
                for art in n.get("children", []):
                    if art.get("type") == "ARTICLE" and "anchor" in art:
                        article = art
                        for cl in art.get("children", []):
                            if cl.get("type") == "CLAUSE" and "anchor" in cl:
                                clause = cl
                                break
                    if article and clause:
                        break
                if article and clause:
                    break

            assert article and clause, "Could not find Article and Clause pair"
            clause["anchor"] = article["anchor"]

            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        res, report = run_validator_in_isolated_env(mutate, doc_id="L143-2025-QH15")
        assert res.returncode == 1, (
            f"Validator failed to reject cross-type duplicate anchor (exit {res.returncode}):\n{res.stdout}"
        )
        assert "FAIL" in res.stdout
        assert "id_uniqueness" in res.stdout
        check = report["documents"]["L143-2025-QH15"]["checks"]["id_uniqueness"]
        assert check["status"] == "FAIL"
        assert "Duplicate anchors detected" in check.get("error", "") or "Anchor mismatches" in check.get("error", "")


# ==============================================================================
# STANDALONE CLI RUNNER
# ==============================================================================

def run_standalone():
    """Runs all anchor stress scenarios and prints a formatted verification report."""
    print("=" * 75)
    print("STANDALONE ADVERSARIAL ANCHOR STRESS HARNESS (CHALLENGER M2 IT2)")
    print("=" * 75)

    cases: list[tuple[str, Callable[[Path], None], str]] = []

    # Case 1: L143 Article anchor mismatch
    def mut_l143_mismatch(tmp: Path):
        p = tmp / "data" / "documents" / "L143-2025-QH15.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        for n in d["nodes"]:
            for ch in n.get("children", []):
                if ch.get("type") == "ARTICLE":
                    ch["anchor"] = "wrong-l143-d1-anchor"
                    break
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 1: L143-2025-QH15 Article Anchor Mismatch ('wrong-l143-d1-anchor')", mut_l143_mismatch, "L143-2025-QH15"))

    # Case 2: ND96 Clause anchor mismatch
    def mut_nd96_clause_mismatch(tmp: Path):
        p = tmp / "data" / "documents" / "ND96-2026-CP.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        for n in d["nodes"]:
            for art in n.get("children", []):
                for cl in art.get("children", []):
                    if cl.get("type") == "CLAUSE":
                        cl["anchor"] = "wrong-clause-anchor"
                        break
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 2: ND96-2026-CP Clause Anchor Mismatch ('wrong-clause-anchor')", mut_nd96_clause_mismatch, "ND96-2026-CP"))

    # Case 3: TT55 Article anchor mismatch
    def mut_tt55_mismatch(tmp: Path):
        p = tmp / "data" / "documents" / "TT55-2026-BTC.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        for n in d["nodes"]:
            if n.get("type") == "ARTICLE":
                n["anchor"] = "wrong-tt55-d1-anchor"
                break
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 3: TT55-2026-BTC Article Anchor Mismatch ('wrong-tt55-d1-anchor')", mut_tt55_mismatch, "TT55-2026-BTC"))

    # Case 4: L143 Duplicate anchor across Articles
    def mut_l143_duplicate(tmp: Path):
        p = tmp / "data" / "documents" / "L143-2025-QH15.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        arts = []
        for n in d["nodes"]:
            for ch in n.get("children", []):
                if ch.get("type") == "ARTICLE" and "anchor" in ch:
                    arts.append(ch)
        arts[1]["anchor"] = arts[0]["anchor"]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 4: L143-2025-QH15 Duplicate Anchor Across Articles", mut_l143_duplicate, "L143-2025-QH15"))

    # Case 5: ND96 Duplicate anchor across Articles
    def mut_nd96_duplicate(tmp: Path):
        p = tmp / "data" / "documents" / "ND96-2026-CP.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        arts = []
        for n in d["nodes"]:
            for ch in n.get("children", []):
                if ch.get("type") == "ARTICLE" and "anchor" in ch:
                    arts.append(ch)
        arts[1]["anchor"] = arts[0]["anchor"]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 5: ND96-2026-CP Duplicate Anchor Across Articles", mut_nd96_duplicate, "ND96-2026-CP"))

    # Case 6: Cross-type duplicate anchor (Clause reusing Article anchor)
    def mut_cross_type_duplicate(tmp: Path):
        p = tmp / "data" / "documents" / "L143-2025-QH15.json"
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        for n in d["nodes"]:
            for ch in n.get("children", []):
                if ch.get("type") == "ARTICLE":
                    art_anc = ch.get("anchor")
                    for cl in ch.get("children", []):
                        if cl.get("type") == "CLAUSE":
                            cl["anchor"] = art_anc
                            break
                    break
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    cases.append(("Case 6: Cross-Type Duplicate Anchor (Clause reusing Article Anchor)", mut_cross_type_duplicate, "L143-2025-QH15"))

    all_passed = True
    for title, mut_fn, doc_id in cases:
        print(f"\nEvaluating {title}...")
        res, report = run_validator_in_isolated_env(mut_fn, doc_id=doc_id)
        caught = (res.returncode == 1) and ("FAIL" in res.stdout)
        check_err = report.get("documents", {}).get(doc_id, {}).get("checks", {}).get("id_uniqueness", {}).get("error", "")
        if caught and check_err:
            print(f"  -> [CAUGHT] Exit Code: {res.returncode} (Expected 1)")
            print(f"     CLI: {res.stdout.strip().splitlines()[-2]}")
            print(f"     Report Error: {check_err}")
        else:
            print(f"  -> [FAILED TO CATCH] Exit Code: {res.returncode}\n{res.stdout}")
            all_passed = False

    print("\n" + "=" * 75)
    if all_passed:
        print("OVERALL VERDICT: ALL 6 ANCHOR STRESS CASES CAUGHT (100% REJECTION RATE)")
        print("Remediated scripts/validate_structure.py is ROBUST against anchor defects.")
    else:
        print("OVERALL VERDICT: GAPS DETECTED IN ANCHOR VALIDATION")
    print("=" * 75)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(run_standalone())
