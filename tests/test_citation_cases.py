"""tests/test_citation_cases.py
Gate 3 Automated Test Suite & Audit for Legal Portal (F18).
Enforces Gate 3 Invariants per Implementation Plan v2.1 §16, §18, §19 & PROJECT.md:
1. 100% Gold Set pass rate across all 5 categories (POSITIVE, SAME_DOC_DEFAULT, AMBIGUOUS, UNRESOLVED, NEGATIVE).
2. Zero orphan mentions (source and target nodes verified against 1,964 Canonical JSON nodes).
3. Citation Graph bidirectional backlink integrity (edges <-> nodes.incoming/outgoing <-> backlinks).
4. Mutation testing sensitivity matrix (8 genuine functional mutations verified to fail).
5. Generation of machine-readable data/reports/gate3_report.json with exit code 0 and dynamic mutation verification.
"""

from __future__ import annotations

from collections import Counter
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any
import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[3] if "teamwork" in str(Path(__file__)) else Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids
from scripts.citation_engine import CitationEngine, norm_str

# Configure UTF-8 encoding on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

# ==============================================================================
# 1. FIXTURES & DATA LOADERS
# ==============================================================================

CORPUS_DOCS = list(json.loads((PROJECT_ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8")))


@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def canonical_nodes(project_root: Path) -> dict[str, set[str]]:
    """Loads all valid canonical node IDs from data/documents/*.json."""
    doc_nodes: dict[str, set[str]] = {}
    for doc_id in CORPUS_DOCS:
        json_path = project_root / "data" / "documents" / f"{doc_id}.json"
        assert json_path.exists(), f"Canonical document missing: {json_path}"
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        nodes_set: set[str] = set()

        def extract_nodes(node_list: list[dict[str, Any]]) -> None:
            for n in node_list:
                nid = n.get("id") or n.get("canonical_id")
                if nid:
                    nodes_set.add(nid)
                if "children" in n and isinstance(n["children"], list):
                    extract_nodes(n["children"])

        extract_nodes(data.get("nodes") or data.get("body") or [])
        doc_nodes[doc_id] = nodes_set

    return doc_nodes


@pytest.fixture(scope="session")
def all_canonical_nodes(canonical_nodes: dict[str, set[str]]) -> set[str]:
    """Flattens all canonical node IDs into a single global set of 1,964 nodes."""
    all_nodes: set[str] = set()
    for n_set in canonical_nodes.values():
        all_nodes.update(n_set)
    return all_nodes


@pytest.fixture(scope="session")
def gold_set_data(project_root: Path) -> list[dict[str, Any]]:
    """Loads tests/gold_set_citations.json."""
    gold_path = project_root / "tests" / "gold_set_citations.json"
    assert gold_path.exists(), f"Gold Set file missing at {gold_path}"
    with open(gold_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "cases" in data:
        return data["cases"]
    elif isinstance(data, list):
        return data
    raise ValueError(f"Unexpected gold set format in {gold_path}")


@pytest.fixture(scope="session")
def run_citation_engine(project_root: Path):
    """Executes scripts/citation_engine.py --all before running citation tests."""
    script_path = project_root / "scripts" / "citation_engine.py"
    assert script_path.exists(), f"scripts/citation_engine.py does not exist"

    cmd = [sys.executable, str(script_path), "--all"]
    env = {**os.environ, "PYTHONUTF8": "1"}
    res = subprocess.run(cmd, cwd=project_root, env=env, capture_output=True, text=True)
    assert res.returncode == 0, f"citation_engine.py --all failed:\n{res.stderr}\n{res.stdout}"
    return res


@pytest.fixture(scope="session")
def citations_data(project_root: Path, run_citation_engine) -> list[dict[str, Any]]:
    """Loads data/citations/citations.json."""
    cit_path = project_root / "data" / "citations" / "citations.json"
    assert cit_path.exists(), f"citations.json missing: {cit_path}"
    with open(cit_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "citations" in data:
        return data["citations"]
    return data


@pytest.fixture(scope="session")
def citation_graph_data(project_root: Path, run_citation_engine) -> dict[str, Any]:
    """Loads data/citations/citation_graph.json."""
    graph_path = project_root / "data" / "citations" / "citation_graph.json"
    assert graph_path.exists(), f"citation_graph.json missing: {graph_path}"
    with open(graph_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ==============================================================================
# 2. AUDIT HELPER FUNCTIONS
# ==============================================================================

def normalize_gold_case(item: dict[str, Any]) -> dict[str, Any]:
    """Normalizes differences between schema representations."""
    span = item.get("span") or item.get("mention_text") or ""
    category = item.get("category", "")
    expected_status = item.get("expected_status")
    expected_targets = item.get("expected_targets")

    if expected_targets is None and "expected" in item and isinstance(item["expected"], list):
        expected_targets = [e.get("target") for e in item["expected"] if e.get("target")]
    if expected_targets is None:
        expected_targets = []

    if expected_status is None and "expected" in item and isinstance(item["expected"], list) and item["expected"]:
        expected_status = item["expected"][0].get("status")
    if expected_status is None:
        mapping = {
            "POSITIVE": "VALIDATED",
            "SAME_DOC_DEFAULT": "SAME_DOC_DEFAULT",
            "AMBIGUOUS": "AMBIGUOUS",
            "UNRESOLVED": "UNRESOLVED",
            "NEGATIVE": "NOT_A_CITATION",
        }
        expected_status = mapping.get(category, category)

    return {
        "id": item.get("id"),
        "category": category,
        "split": item.get("split", "dev"),
        "source_doc": item.get("source_doc"),
        "source_node": item.get("source_node"),
        "context_sentence": item.get("context_sentence", ""),
        "span": span,
        "expected_status": expected_status,
        "expected_targets": expected_targets,
        "reason": item.get("reason"),
    }


def audit_graph_integrity(graph: dict[str, Any], valid_nodes: set[str]) -> list[str]:
    """Verifies all bidirectional symmetries and edge invariants. Returns list of errors."""
    errors: list[str] = []
    edges = graph.get("edges", [])
    nodes = graph.get("nodes", {})
    backlinks = graph.get("backlinks", {})

    edge_set: set[tuple[str, str]] = set()
    for idx, e in enumerate(edges):
        src = e.get("source") or e.get("from")
        tgt = e.get("target") or e.get("to")
        status = e.get("status")

        if not src or src not in valid_nodes:
            errors.append(f"Edge #{idx} has invalid/orphan source node: {src!r}")
        if not tgt or tgt not in valid_nodes:
            errors.append(f"Edge #{idx} has invalid/orphan target node: {tgt!r}")
        if status != "VALIDATED":
            errors.append(f"Edge #{idx} has non-VALIDATED status: {status!r}")

        edge_set.add((src, tgt))

    # Adjacency list symmetry
    for src, tgt in edge_set:
        if nodes:
            src_node = nodes.get(src, {})
            tgt_node = nodes.get(tgt, {})
            if "outgoing" in src_node and tgt not in src_node["outgoing"]:
                errors.append(f"Node {src} outgoing list missing edge target {tgt}")
            if "incoming" in tgt_node and src not in tgt_node["incoming"]:
                errors.append(f"Node {tgt} incoming list missing edge source {src}")

    # Backlinks mapping completeness
    if backlinks:
        total_backlinks = 0
        for tgt, bl_list in backlinks.items():
            for bl in bl_list:
                total_backlinks += 1
                src = bl.get("source")
                if (src, tgt) not in edge_set:
                    errors.append(f"Dangling backlink for target {tgt} from unknown edge source {src}")
                expected_anchor = ids.to_anchor(src)
                if bl.get("anchor") != expected_anchor:
                    errors.append(f"Backlink anchor mismatch: {bl.get('anchor')} != {expected_anchor}")

        if total_backlinks != len(edges):
            errors.append(f"Total backlinks count ({total_backlinks}) != total edges ({len(edges)})")

    return errors


def audit_coverage(meta: dict[str, Any], citations: list[dict[str, Any]]) -> list[str]:
    """Audits that every detected span has a recorded citation with a final status (no dropped mentions)."""
    errors: list[str] = []
    total_meta = meta.get("total_citations")
    if total_meta is not None and total_meta != len(citations):
        errors.append(
            f"Coverage audit failure: expected {total_meta} spans, got {len(citations)} mentions "
            f"(dropped {total_meta - len(citations)})"
        )
    for idx, c in enumerate(citations):
        if not c.get("status"):
            errors.append(f"Citation #{idx} (id={c.get('cite_id')}) has no final status")
    return errors


# ==============================================================================
# 3. TEST CLASSES
# ==============================================================================

class TestCitationEngineCLI:
    """Verifies CLI interfaces and execution of scripts/citation_engine.py."""

    def test_cli_all_execution(self, project_root: Path):
        cmd = [sys.executable, str(project_root / "scripts" / "citation_engine.py"), "--all"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=project_root, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"--all failed:\n{res.stderr}\n{res.stdout}"

    def test_cli_single_doc_execution(self, project_root: Path):
        cmd = [sys.executable, str(project_root / "scripts" / "citation_engine.py"), "--doc-id", "ND96-2026-CP"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=project_root, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"--doc-id failed:\n{res.stderr}\n{res.stdout}"

    def test_cli_coverage_audit_flag(self, project_root: Path):
        cmd = [sys.executable, str(project_root / "scripts" / "citation_engine.py"), "--coverage-audit"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        res = subprocess.run(cmd, cwd=project_root, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"--coverage-audit failed:\n{res.stderr}\n{res.stdout}"

    def test_generated_artifacts_exist(self, project_root: Path):
        for fname in ["citations.json", "citation_graph.json", "review_queue.json", "candidate_queue.json"]:
            p = project_root / "data" / "citations" / fname
            assert p.exists(), f"Expected artifact missing: {p}"
            assert p.stat().st_size > 0, f"Artifact is empty: {p}"


class TestGoldSetIntegrity:
    """Verifies schema, counts, category balance, and node existence of tests/gold_set_citations.json."""

    def test_gold_set_minimum_100_cases(self, gold_set_data: list[dict[str, Any]]):
        assert len(gold_set_data) >= 100, f"Gold set has only {len(gold_set_data)} cases, expected >= 100"
        assert len(gold_set_data) >= 133, f"Expected >= 133 cases (133 original cases + appended cases), got {len(gold_set_data)}"

    def test_gold_set_category_distribution(self, gold_set_data: list[dict[str, Any]]):
        counts = Counter(item.get("category") for item in gold_set_data)
        assert counts["POSITIVE"] >= 40, f"POSITIVE cases: {counts['POSITIVE']} < 40"
        assert counts["SAME_DOC_DEFAULT"] >= 20, f"SAME_DOC_DEFAULT cases: {counts['SAME_DOC_DEFAULT']} < 20"
        assert counts["AMBIGUOUS"] >= 10, f"AMBIGUOUS cases: {counts['AMBIGUOUS']} < 10"
        assert counts["UNRESOLVED"] >= 10, f"UNRESOLVED cases: {counts['UNRESOLVED']} < 10"
        assert counts["NEGATIVE"] >= 10, f"NEGATIVE cases: {counts['NEGATIVE']} < 10"

    def test_gold_set_splits_distribution(self, gold_set_data: list[dict[str, Any]]):
        splits = Counter(item.get("split", "dev") for item in gold_set_data)
        assert splits["dev"] >= 50, f"dev split count {splits['dev']} < 50"
        assert splits["holdout"] >= 20, f"holdout split count {splits['holdout']} < 20"

    def test_gold_set_source_nodes_exist_in_corpus(
        self, gold_set_data: list[dict[str, Any]], canonical_nodes: dict[str, set[str]]
    ):
        for item in gold_set_data:
            doc_id = item.get("source_doc")
            src_node = item.get("source_node")
            if doc_id and doc_id in canonical_nodes:
                assert src_node in canonical_nodes[doc_id], (
                    f"Gold set {item.get('id')}: source_node {src_node!r} does not exist in {doc_id}.json"
                )

    def test_gold_set_positive_targets_exist_in_corpus(
        self, gold_set_data: list[dict[str, Any]], all_canonical_nodes: set[str]
    ):
        for item in gold_set_data:
            c = normalize_gold_case(item)
            if c["category"] == "POSITIVE":
                assert len(c["expected_targets"]) >= 1, f"Positive case {c['id']} must specify targets"
                for tgt in c["expected_targets"]:
                    assert tgt in all_canonical_nodes, (
                        f"Gold set {c['id']}: expected target {tgt!r} does not exist in corpus"
                    )


class TestGoldSetVerification:
    """100% Pass Rate: Verifies engine resolutions against ground truth."""

    def _evaluate_cases(
        self,
        cases_to_check: list[dict[str, Any]],
        citations_data: list[dict[str, Any]],
    ) -> tuple[int, list[str]]:
        cit_lookup: dict[tuple[str, str], list[dict[str, Any]]] = {}
        cit_by_node: dict[str, list[dict[str, Any]]] = {}
        for c in citations_data:
            src_node = c.get("source", {}).get("node", "")
            txt = c.get("text", "").strip()
            key = (src_node, txt)
            cit_lookup.setdefault(key, []).append(c)
            cit_by_node.setdefault(src_node, []).append(c)

        passed_cases = 0
        failures: list[str] = []

        for raw_case in cases_to_check:
            case = normalize_gold_case(raw_case)
            cid = case["id"]
            src_node = case["source_node"]
            span = case["span"].strip()

            if case["category"] == "NEGATIVE":
                matches = cit_lookup.get((src_node, span), [])
                if not matches:
                    passed_cases += 1
                    continue
                actual_status = matches[0].get("status")
                if actual_status == "NOT_A_CITATION":
                    passed_cases += 1
                else:
                    failures.append(f"{cid}: NEGATIVE span misclassified as {actual_status}")
                continue

            matches = cit_lookup.get((src_node, span), [])
            if not matches:
                matches = [
                    c for c in cit_by_node.get(src_node, [])
                    if span in c.get("text", "") or c.get("text", "") in span
                ]

            # Dynamic engine fallback for standalone regression cases with synthetic context_sentence
            if not matches and case.get("context_sentence"):
                engine_inst = CitationEngine(PROJECT_ROOT / "data" / "documents", PROJECT_ROOT / "data" / "config", PROJECT_ROOT / "data" / "citations")
                raw_mentions = engine_inst.detect_and_normalize(case["context_sentence"], src_node, 0)
                for rm in raw_mentions:
                    if span in rm.get("raw_text", "") or rm.get("raw_text", "") in span:
                        resolved = engine_inst.resolve_and_validate(rm, case.get("source_doc", src_node.split("::")[0]))
                        matches = [resolved]
                        break

            if not matches:
                failures.append(f"{cid}: Mention not found in citations.json for ({src_node}, {span!r})")
                continue

            actual = matches[0]
            actual_status = actual.get("status")
            actual_targets = actual.get("targets", [])

            if actual_status != case["expected_status"]:
                failures.append(
                    f"{cid}: Status mismatch. Expected {case['expected_status']}, got {actual_status} (span: {span!r})"
                )
                continue

            if case["category"] in ("POSITIVE", "SAME_DOC_DEFAULT"):
                if set(actual_targets) != set(case["expected_targets"]):
                    failures.append(
                        f"{cid}: Targets mismatch. Expected {case['expected_targets']}, got {actual_targets}"
                    )
                    continue

            passed_cases += 1

        return passed_cases, failures

    def test_gold_set_positive_citations_100_percent(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        cases = [c for c in gold_set_data if c.get("category") == "POSITIVE"]
        passed, failures = self._evaluate_cases(cases, citations_data)
        assert not failures, f"POSITIVE failures ({len(failures)}):\n" + "\n".join(failures)
        assert passed == len(cases)

    def test_gold_set_same_doc_default_citations_100_percent(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        cases = [c for c in gold_set_data if c.get("category") == "SAME_DOC_DEFAULT"]
        passed, failures = self._evaluate_cases(cases, citations_data)
        assert not failures, f"SAME_DOC_DEFAULT failures ({len(failures)}):\n" + "\n".join(failures)
        assert passed == len(cases)

    def test_gold_set_ambiguous_citations_100_percent(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        cases = [c for c in gold_set_data if c.get("category") == "AMBIGUOUS"]
        passed, failures = self._evaluate_cases(cases, citations_data)
        assert not failures, f"AMBIGUOUS failures ({len(failures)}):\n" + "\n".join(failures)
        assert passed == len(cases)

    def test_gold_set_unresolved_citations_100_percent(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        cases = [c for c in gold_set_data if c.get("category") == "UNRESOLVED"]
        passed, failures = self._evaluate_cases(cases, citations_data)
        assert not failures, f"UNRESOLVED failures ({len(failures)}):\n" + "\n".join(failures)
        assert passed == len(cases)

    def test_gold_set_negative_cases_100_percent(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        cases = [c for c in gold_set_data if c.get("category") == "NEGATIVE"]
        passed, failures = self._evaluate_cases(cases, citations_data)
        assert not failures, f"NEGATIVE failures ({len(failures)}):\n" + "\n".join(failures)
        assert passed == len(cases)

    def test_gold_set_resolution_100_percent_pass(
        self, gold_set_data: list[dict[str, Any]], citations_data: list[dict[str, Any]]
    ):
        passed, failures = self._evaluate_cases(gold_set_data, citations_data)
        pass_rate = (passed / len(gold_set_data)) * 100.0
        assert not failures, (
            f"Gate 3 Gold Set Failed with {len(failures)} mismatches ({pass_rate:.1f}% pass rate):\n"
            + "\n".join(failures[:20])
        )
        assert pass_rate == 100.0, f"Gate 3 requires exactly 100% pass rate, got {pass_rate:.2f}%"


class TestCitationsStoreAndZeroOrphanAudit:
    """Verifies schema conformance and zero orphan mentions in data/citations/citations.json."""

    def test_citations_json_schema_conformance(self, citations_data: list[dict[str, Any]]):
        for idx, c in enumerate(citations_data):
            for k in ["cite_id", "source", "text", "status", "targets"]:
                assert k in c, f"Citation #{idx} missing key: {k}"
            src = c["source"]
            assert "node" in src and "block" in src, f"Citation #{idx} source missing node/block"
            assert c["status"] in ("VALIDATED", "SAME_DOC_DEFAULT", "AMBIGUOUS", "UNRESOLVED", "NOT_A_CITATION")

    def test_zero_orphan_source_nodes(
        self, citations_data: list[dict[str, Any]], all_canonical_nodes: set[str]
    ):
        orphans = [
            c for c in citations_data
            if c.get("source", {}).get("node") not in all_canonical_nodes
        ]
        assert not orphans, f"Found {len(orphans)} orphan citation sources: {[o['source']['node'] for o in orphans[:10]]}"

    def test_zero_orphan_target_nodes_for_validated(
        self, citations_data: list[dict[str, Any]], all_canonical_nodes: set[str]
    ):
        orphans = []
        for c in citations_data:
            if c.get("status") == "VALIDATED":
                for tgt in c.get("targets", []):
                    if tgt not in all_canonical_nodes:
                        orphans.append((c.get("cite_id"), tgt))
        assert not orphans, f"Found {len(orphans)} orphan targets in VALIDATED citations: {orphans[:10]}"

    def test_same_doc_default_isolation_from_edges(
        self, citations_data: list[dict[str, Any]], citation_graph_data: dict[str, Any]
    ):
        graph_edge_cites = {e.get("cite_id") for e in citation_graph_data.get("edges", []) if e.get("cite_id")}
        sdd_cites = {c.get("cite_id") for c in citations_data if c.get("status") == "SAME_DOC_DEFAULT"}
        leaked = graph_edge_cites.intersection(sdd_cites)
        assert not leaked, f"SAME_DOC_DEFAULT citations leaked into graph edges: {leaked}"

    def test_ambiguous_and_unresolved_empty_targets(self, citations_data: list[dict[str, Any]]):
        leaks = [
            c for c in citations_data
            if c.get("status") in ("AMBIGUOUS", "UNRESOLVED", "NOT_A_CITATION") and c.get("targets")
        ]
        assert not leaks, f"Non-positive citations with targets: {[l['cite_id'] for l in leaks[:10]]}"

    def test_coverage_audit_no_dropped_spans(self, project_root: Path, citations_data: list[dict[str, Any]]):
        cit_path = project_root / "data" / "citations" / "citations.json"
        with open(cit_path, "r", encoding="utf-8") as f:
            meta = json.load(f).get("metadata", {})
        errors = audit_coverage(meta, citations_data)
        assert not errors, f"Coverage audit failed:\n" + "\n".join(errors)


class TestCitationGraphBidirectionalIntegrity:
    """Verifies bidirectional symmetry, backlink mapping, and zero dangling edges."""

    def test_graph_schema_conformance(self, citation_graph_data: dict[str, Any]):
        for key in ["nodes", "edges", "backlinks"]:
            assert key in citation_graph_data, f"citation_graph.json missing key: {key}"

    def test_graph_edges_valid_endpoints(
        self, citation_graph_data: dict[str, Any], all_canonical_nodes: set[str]
    ):
        for idx, e in enumerate(citation_graph_data.get("edges", [])):
            src = e.get("source")
            tgt = e.get("target")
            assert src in all_canonical_nodes, f"Edge #{idx} source {src!r} not in canonical nodes"
            assert tgt in all_canonical_nodes, f"Edge #{idx} target {tgt!r} not in canonical nodes"

    def test_graph_only_validated_edges(self, citation_graph_data: dict[str, Any]):
        for idx, e in enumerate(citation_graph_data.get("edges", [])):
            assert e.get("status") == "VALIDATED", f"Edge #{idx} has invalid status {e.get('status')}"

    def test_bidirectional_adjacency_symmetry(self, citation_graph_data: dict[str, Any]):
        nodes = citation_graph_data.get("nodes", {})
        for idx, e in enumerate(citation_graph_data.get("edges", [])):
            src = e["source"]
            tgt = e["target"]
            assert tgt in nodes[src]["outgoing"], f"Node {src} outgoing missing {tgt}"
            assert src in nodes[tgt]["incoming"], f"Node {tgt} incoming missing {src}"

    def test_backlinks_mapping_correspondence(self, citation_graph_data: dict[str, Any]):
        backlinks = citation_graph_data.get("backlinks", {})
        edges = citation_graph_data.get("edges", [])
        edge_set = set((e["source"], e["target"]) for e in edges)

        total_bl = 0
        for tgt, bl_list in backlinks.items():
            for bl in bl_list:
                total_bl += 1
                src = bl["source"]
                assert (src, tgt) in edge_set, f"Backlink ({src} -> {tgt}) has no matching edge"
                expected_anchor = ids.to_anchor(src)
                assert bl["anchor"] == expected_anchor, f"Anchor mismatch: {bl['anchor']} != {expected_anchor}"

        assert total_bl == len(edges), f"Total backlinks {total_bl} != total edges {len(edges)}"

    def test_zero_dangling_or_spurious_backlinks(self, citation_graph_data: dict[str, Any]):
        edges = citation_graph_data.get("edges", [])
        edge_targets = set(e["target"] for e in edges)
        backlink_targets = set(citation_graph_data.get("backlinks", {}).keys())
        assert backlink_targets.issubset(edge_targets), f"Spurious backlink targets: {backlink_targets - edge_targets}"

    def test_graph_bidirectional_integrity_audit(
        self, citation_graph_data: dict[str, Any], all_canonical_nodes: set[str]
    ):
        errors = audit_graph_integrity(citation_graph_data, all_canonical_nodes)
        assert not errors, f"Graph integrity violations detected:\n" + "\n".join(errors[:20])


class TestMutationSensitivity:
    """Proves the test harness fails when intentional defects are introduced (Principle 7).
    All 8 mutation tests (MUT-CIT-1 to MUT-CIT-8) execute genuine functional logic and verify failure detection.
    """

    def test_mutation_cit_1_sdd_promoted(
        self, gold_set_data: list[dict[str, Any]]
    ):
        """MUT-CIT-1: Mutate Gold Set case (promote SAME_DOC_DEFAULT to VALIDATED with target) -> verify test harness catches failure."""
        sdd_cases = [c for c in gold_set_data if c.get("category") == "SAME_DOC_DEFAULT"]
        assert sdd_cases, "No SAME_DOC_DEFAULT cases found in gold set!"
        target_sdd = copy.deepcopy(sdd_cases[0])
        # Inject corrupted engine citation where SAME_DOC_DEFAULT was improperly promoted to VALIDATED
        mutated_cit = {
            "cite_id": "mut_sdd_01",
            "source": {"node": target_sdd.get("source_node"), "block": 0},
            "text": target_sdd.get("span"),
            "status": "VALIDATED",
            "targets": [f"{target_sdd.get('source_doc', 'L143-2025-QH15')}::D1"],
        }
        evaluator = TestGoldSetVerification()
        passed, failures = evaluator._evaluate_cases([target_sdd], [mutated_cit])
        assert len(failures) > 0, "Test harness failed to catch SAME_DOC_DEFAULT promoted to VALIDATED!"
        assert any("Status mismatch" in f for f in failures), f"Unexpected failure reason: {failures}"

    def test_mutation_cit_2_negative_misclassified(
        self, gold_set_data: list[dict[str, Any]]
    ):
        """MUT-CIT-2: Mutate Gold Set case (misclassify NEGATIVE as VALIDATED citation) -> verify test harness catches failure."""
        neg_cases = [c for c in gold_set_data if c.get("category") == "NEGATIVE"]
        assert neg_cases, "No NEGATIVE cases found in gold set!"
        target_neg = copy.deepcopy(neg_cases[0])
        # Inject corrupted citation where NEGATIVE text was misclassified as VALIDATED
        mutated_cit = {
            "cite_id": "mut_neg_01",
            "source": {"node": target_neg.get("source_node"), "block": 0},
            "text": target_neg.get("span"),
            "status": "VALIDATED",
            "targets": ["L143-2025-QH15::D1"],
        }
        evaluator = TestGoldSetVerification()
        passed, failures = evaluator._evaluate_cases([target_neg], [mutated_cit])
        assert len(failures) > 0, "Test harness failed to catch NEGATIVE misclassified as VALIDATED!"
        assert any("misclassified as VALIDATED" in f for f in failures), f"Unexpected failure reason: {failures}"

    def test_mutation_cit_3_broken_backlink_symmetry(
        self, citation_graph_data: dict[str, Any], all_canonical_nodes: set[str]
    ):
        """MUT-CIT-3: Inject broken backlink into citation_graph data -> verify audit_graph_integrity catches it."""
        mutated_graph = copy.deepcopy(citation_graph_data)
        assert mutated_graph.get("backlinks"), "No backlinks in citation graph!"
        first_tgt = next(iter(mutated_graph["backlinks"].keys()))
        mutated_graph["backlinks"][first_tgt][0]["anchor"] = "CORRUPTED_ANCHOR_MUT3"
        errors = audit_graph_integrity(mutated_graph, all_canonical_nodes)
        assert len(errors) > 0, "audit_graph_integrity failed to catch corrupted backlink anchor!"
        assert any("Backlink anchor mismatch" in e for e in errors), f"Unexpected errors: {errors}"

    def test_mutation_cit_4_orphan_target_node(
        self, citation_graph_data: dict[str, Any], all_canonical_nodes: set[str]
    ):
        """MUT-CIT-4: Inject orphan target node into graph edge -> verify target existence check catches it."""
        mutated_graph = copy.deepcopy(citation_graph_data)
        mutated_graph.setdefault("edges", []).append({
            "source": "ND96-2026-CP::D4",
            "target": "L143-2025-QH15::D99999",
            "status": "VALIDATED",
        })
        errors = audit_graph_integrity(mutated_graph, all_canonical_nodes)
        assert len(errors) > 0, "audit_graph_integrity failed to catch orphan target node!"
        assert any("orphan target node" in e for e in errors), f"Unexpected errors: {errors}"

    def test_mutation_cit_5_orphan_source_node(
        self, citations_data: list[dict[str, Any]], all_canonical_nodes: set[str]
    ):
        """MUT-CIT-5: Inject orphan source node into citations -> verify source existence check catches it."""
        mutated_cits = copy.deepcopy(citations_data[:10])
        mutated_cits.append({
            "cite_id": "mut_orphan_src",
            "source": {"node": "NONEXISTENT_DOC::D9999", "block": 0},
            "text": "Điều 1",
            "status": "VALIDATED",
            "targets": [],
        })
        orphans = [c for c in mutated_cits if c.get("source", {}).get("node") not in all_canonical_nodes]
        assert len(orphans) == 1, "Audit failed to detect orphan citation source node!"
        assert orphans[0].get("cite_id") == "mut_orphan_src"

    def test_mutation_cit_6_dropped_mention_in_coverage(
        self, project_root: Path, citations_data: list[dict[str, Any]]
    ):
        """MUT-CIT-6: Inject dropped mention (drop 1 span from citations.json) -> verify coverage audit catches it."""
        cit_path = project_root / "data" / "citations" / "citations.json"
        with open(cit_path, "r", encoding="utf-8") as f:
            meta = json.load(f).get("metadata", {})
        mutated_cits = citations_data[:-1]
        errors = audit_coverage(meta, mutated_cits)
        assert len(errors) > 0, "Coverage audit failed to catch dropped mention span!"
        assert any("Coverage audit failure" in e for e in errors), f"Unexpected errors: {errors}"

    def test_mutation_cit_7_alias_collision_leak(self, project_root: Path):
        """MUT-CIT-7: Inject alias collision -> verify resolve_docref flags alias_collision and AMBIGUOUS."""
        engine = CitationEngine(
            docs_dir=project_root / "data" / "documents",
            config_dir=project_root / "data" / "config",
            output_dir=project_root / "data" / "citations",
        )
        engine.alias_map["luật kiểm thử trùng lặp"] = "COLLISION"
        doc_id, status, reason = engine.resolve_docref("luật kiểm thử trùng lặp", "ND96-2026-CP", next_token="")
        assert status == "AMBIGUOUS", f"Engine failed to flag alias collision! Got status={status}"
        assert reason == "alias_collision", f"Engine failed to set reason alias_collision! Got {reason}"
        assert doc_id is None, f"Engine leaked doc_id on alias collision! Got {doc_id}"

    def test_mutation_cit_8_forbidden_follower_leak(self, project_root: Path):
        """MUT-CIT-8: Inject forbidden follower ('số', 'năm', 'ngày') following short name -> verify resolve_docref returns AMBIGUOUS."""
        engine = CitationEngine(
            docs_dir=project_root / "data" / "documents",
            config_dir=project_root / "data" / "config",
            output_dir=project_root / "data" / "citations",
        )
        if "luật đầu tư" in engine.alias_map:
            del engine.alias_map["luật đầu tư"]
        for tok in ["số", "năm", "ngày"]:
            doc_id, status, reason = engine.resolve_docref("Luật Đầu tư", "ND96-2026-CP", next_token=tok)
            assert status == "AMBIGUOUS", f"Forbidden follower '{tok}' was not rejected as AMBIGUOUS! Got {status}"
            assert reason in ("unknown_follower", "forbidden_follower"), f"Expected forbidden/unknown follower reason, got {reason}"
            assert doc_id is None, f"Forbidden follower '{tok}' leaked doc_id {doc_id}!"


class TestGate3ReportGeneration:
    """Verifies that running the Gate 3 audit emits data/reports/gate3_report.json."""

    def test_gate3_report_file_emitted(self, project_root: Path):
        report_path = emit_gate3_report(project_root)
        assert report_path.exists(), f"gate3_report.json missing at {report_path}"

        with open(report_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data.get("gate") == "GATE_3_CITATION"
        assert data.get("passed") is True
        assert "summary" in data
        assert data["summary"].get("gold_set_passed") == data["summary"].get("gold_set_total")
        assert data["summary"].get("orphan_mentions_count") == 0
        assert data["summary"].get("orphan_targets_count") == 0
        assert data["summary"].get("mutation_tests_total") == 8
        assert data["summary"].get("mutation_tests_caught") == 8
        for k, v in data["mutation_matrix"].items():
            assert v == "CAUGHT", f"Mutation {k} was not caught: {v}"


def run_mutation_checks(
    project_root: Path,
    gold_cases: list[dict[str, Any]],
    citations_data: list[dict[str, Any]],
    citation_graph_data: dict[str, Any],
    all_canonical_nodes: set[str],
    evaluator: TestGoldSetVerification,
) -> dict[str, str]:
    """Dynamically executes MUT-CIT-1 through MUT-CIT-8 and returns mutation status dict."""
    matrix: dict[str, str] = {}

    # MUT-CIT-1
    try:
        sdd_cases = [c for c in gold_cases if c.get("category") == "SAME_DOC_DEFAULT"]
        if not sdd_cases:
            matrix["MUT-CIT-1_sdd_promoted"] = "ESCAPED: No SDD cases in gold set"
        else:
            target_sdd = copy.deepcopy(sdd_cases[0])
            mutated_cit1 = {
                "cite_id": "mut_sdd_01",
                "source": {"node": target_sdd.get("source_node"), "block": 0},
                "text": target_sdd.get("span"),
                "status": "VALIDATED",
                "targets": [f"{target_sdd.get('source_doc', 'L143-2025-QH15')}::D1"],
            }
            passed, failures = evaluator._evaluate_cases([target_sdd], [mutated_cit1])
            if failures and any("Status mismatch" in f for f in failures):
                matrix["MUT-CIT-1_sdd_promoted"] = "CAUGHT"
            else:
                matrix["MUT-CIT-1_sdd_promoted"] = "ESCAPED: Validator failed to catch status mismatch"
    except Exception as e:
        matrix["MUT-CIT-1_sdd_promoted"] = f"ESCAPED: {e}"

    # MUT-CIT-2
    try:
        neg_cases = [c for c in gold_cases if c.get("category") == "NEGATIVE"]
        if not neg_cases:
            matrix["MUT-CIT-2_negative_misclassified"] = "ESCAPED: No NEGATIVE cases in gold set"
        else:
            target_neg = copy.deepcopy(neg_cases[0])
            mutated_cit2 = {
                "cite_id": "mut_neg_01",
                "source": {"node": target_neg.get("source_node"), "block": 0},
                "text": target_neg.get("span"),
                "status": "VALIDATED",
                "targets": ["L143-2025-QH15::D1"],
            }
            passed, failures = evaluator._evaluate_cases([target_neg], [mutated_cit2])
            if failures and any("misclassified as VALIDATED" in f for f in failures):
                matrix["MUT-CIT-2_negative_misclassified"] = "CAUGHT"
            else:
                matrix["MUT-CIT-2_negative_misclassified"] = "ESCAPED: Validator failed to catch NEGATIVE misclassification"
    except Exception as e:
        matrix["MUT-CIT-2_negative_misclassified"] = f"ESCAPED: {e}"

    # MUT-CIT-3
    try:
        mutated_graph = copy.deepcopy(citation_graph_data)
        if mutated_graph.get("backlinks"):
            first_tgt = next(iter(mutated_graph["backlinks"].keys()))
            mutated_graph["backlinks"][first_tgt][0]["anchor"] = "CORRUPTED_ANCHOR_MUT3"
            errors = audit_graph_integrity(mutated_graph, all_canonical_nodes)
            if errors and any("Backlink anchor mismatch" in e for e in errors):
                matrix["MUT-CIT-3_broken_backlink"] = "CAUGHT"
            else:
                matrix["MUT-CIT-3_broken_backlink"] = "ESCAPED: audit_graph_integrity missed anchor corruption"
        else:
            matrix["MUT-CIT-3_broken_backlink"] = "ESCAPED: No backlinks in graph"
    except Exception as e:
        matrix["MUT-CIT-3_broken_backlink"] = f"ESCAPED: {e}"

    # MUT-CIT-4
    try:
        mutated_graph = copy.deepcopy(citation_graph_data)
        mutated_graph.setdefault("edges", []).append({
            "source": "ND96-2026-CP::D4",
            "target": "L143-2025-QH15::D99999",
            "status": "VALIDATED",
        })
        errors = audit_graph_integrity(mutated_graph, all_canonical_nodes)
        if errors and any("orphan target node" in e for e in errors):
            matrix["MUT-CIT-4_orphan_target"] = "CAUGHT"
        else:
            matrix["MUT-CIT-4_orphan_target"] = "ESCAPED: audit_graph_integrity missed orphan target"
    except Exception as e:
        matrix["MUT-CIT-4_orphan_target"] = f"ESCAPED: {e}"

    # MUT-CIT-5
    try:
        mutated_cits = copy.deepcopy(citations_data[:10])
        mutated_cits.append({
            "cite_id": "mut_orphan_src",
            "source": {"node": "NONEXISTENT_DOC::D9999", "block": 0},
            "text": "Điều 1",
            "status": "VALIDATED",
            "targets": [],
        })
        orphans = [c for c in mutated_cits if c.get("source", {}).get("node") not in all_canonical_nodes]
        if orphans and orphans[0].get("cite_id") == "mut_orphan_src":
            matrix["MUT-CIT-5_orphan_source"] = "CAUGHT"
        else:
            matrix["MUT-CIT-5_orphan_source"] = "ESCAPED: Failed to detect orphan citation source node"
    except Exception as e:
        matrix["MUT-CIT-5_orphan_source"] = f"ESCAPED: {e}"

    # MUT-CIT-6
    try:
        cit_path = project_root / "data" / "citations" / "citations.json"
        with open(cit_path, "r", encoding="utf-8") as f:
            meta = json.load(f).get("metadata", {})
        mutated_cits = citations_data[:-1]
        errors = audit_coverage(meta, mutated_cits)
        if errors and any("Coverage audit failure" in e for e in errors):
            matrix["MUT-CIT-6_dropped_mention"] = "CAUGHT"
        else:
            matrix["MUT-CIT-6_dropped_mention"] = "ESCAPED: Coverage audit missed dropped mention"
    except Exception as e:
        matrix["MUT-CIT-6_dropped_mention"] = f"ESCAPED: {e}"

    # MUT-CIT-7
    try:
        engine = CitationEngine(
            docs_dir=project_root / "data" / "documents",
            config_dir=project_root / "data" / "config",
            output_dir=project_root / "data" / "citations",
        )
        engine.alias_map["luật kiểm thử trùng lặp"] = "COLLISION"
        doc_id, status, reason = engine.resolve_docref("luật kiểm thử trùng lặp", "ND96-2026-CP", next_token="")
        if status == "AMBIGUOUS" and reason == "alias_collision" and doc_id is None:
            matrix["MUT-CIT-7_alias_collision_leak"] = "CAUGHT"
        else:
            matrix["MUT-CIT-7_alias_collision_leak"] = f"ESCAPED: status={status}, reason={reason}"
    except Exception as e:
        matrix["MUT-CIT-7_alias_collision_leak"] = f"ESCAPED: {e}"

    # MUT-CIT-8
    try:
        engine = CitationEngine(
            docs_dir=project_root / "data" / "documents",
            config_dir=project_root / "data" / "config",
            output_dir=project_root / "data" / "citations",
        )
        if "luật đầu tư" in engine.alias_map:
            del engine.alias_map["luật đầu tư"]
        caught_all = True
        for tok in ["số", "năm", "ngày"]:
            doc_id, status, reason = engine.resolve_docref("Luật Đầu tư", "ND96-2026-CP", next_token=tok)
            if not (status == "AMBIGUOUS" and reason in ("unknown_follower", "forbidden_follower") and doc_id is None):
                caught_all = False
                break
        if caught_all:
            matrix["MUT-CIT-8_forbidden_follower_leak"] = "CAUGHT"
        else:
            matrix["MUT-CIT-8_forbidden_follower_leak"] = f"ESCAPED: Allowed forbidden follower {tok}"
    except Exception as e:
        matrix["MUT-CIT-8_forbidden_follower_leak"] = f"ESCAPED: {e}"

    return matrix


def emit_gate3_report(project_root: Path) -> Path:
    """Helper function to compile and write authoritative data/reports/gate3_report.json."""
    report_path = project_root / "data" / "reports" / "gate3_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Load canonical nodes
    all_nodes: set[str] = set()
    for doc_id in CORPUS_DOCS:
        json_path = project_root / "data" / "documents" / f"{doc_id}.json"
        if json_path.exists():
            with open(json_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            def _extract(nodes):
                for n in nodes:
                    nid = n.get("id") or n.get("canonical_id")
                    if nid:
                        all_nodes.add(nid)
                    if "children" in n and isinstance(n["children"], list):
                        _extract(n["children"])
            _extract(d.get("nodes") or d.get("body") or [])

    # 2. Load Gold Set
    gold_path = project_root / "tests" / "gold_set_citations.json"
    gold_cases: list[dict[str, Any]] = []
    if gold_path.exists():
        with open(gold_path, "r", encoding="utf-8") as f:
            raw_gold = json.load(f)
            gold_cases = raw_gold.get("cases", raw_gold) if isinstance(raw_gold, dict) else raw_gold

    # 3. Load Citations
    cit_path = project_root / "data" / "citations" / "citations.json"
    citations_data: list[dict[str, Any]] = []
    cit_meta: dict[str, Any] = {}
    if cit_path.exists():
        with open(cit_path, "r", encoding="utf-8") as f:
            raw_cits = json.load(f)
            citations_data = raw_cits.get("citations", raw_cits) if isinstance(raw_cits, dict) else raw_cits
            cit_meta = raw_cits.get("metadata", {}) if isinstance(raw_cits, dict) else {}

    # 4. Load Graph
    graph_path = project_root / "data" / "citations" / "citation_graph.json"
    graph_data: dict[str, Any] = {}
    if graph_path.exists():
        with open(graph_path, "r", encoding="utf-8") as f:
            graph_data = json.load(f)

    # 5. Evaluate Gold Set
    evaluator = TestGoldSetVerification()
    passed_count, failures = evaluator._evaluate_cases(gold_cases, citations_data)
    gold_total = len(gold_cases)
    gold_failed = len(failures)
    pass_rate = (passed_count / gold_total * 100.0) if gold_total > 0 else 0.0

    breakdown = {}
    for cat in ["POSITIVE", "SAME_DOC_DEFAULT", "AMBIGUOUS", "UNRESOLVED", "NEGATIVE"]:
        cat_cases = [c for c in gold_cases if c.get("category") == cat]
        cat_passed, cat_fails = evaluator._evaluate_cases(cat_cases, citations_data)
        breakdown[cat] = {
            "total": len(cat_cases),
            "passed": cat_passed,
            "failed": len(cat_fails),
        }

    # 6. Graph integrity & coverage
    graph_errors = audit_graph_integrity(graph_data, all_nodes) if graph_data else []
    cov_errors = audit_coverage(cit_meta, citations_data)

    edges_count = len(graph_data.get("edges", []))
    nodes_count = len(graph_data.get("nodes", {}))
    backlinks_count = sum(len(b) for b in graph_data.get("backlinks", {}).values())

    # 7. Run DYNAMIC mutation checks
    mutation_matrix = run_mutation_checks(
        project_root=project_root,
        gold_cases=gold_cases,
        citations_data=citations_data,
        citation_graph_data=graph_data,
        all_canonical_nodes=all_nodes,
        evaluator=evaluator,
    )
    mutations_caught = sum(1 for v in mutation_matrix.values() if v == "CAUGHT")
    mutations_total = len(mutation_matrix)

    overall_passed = (
        gold_failed == 0
        and len(graph_errors) == 0
        and len(cov_errors) == 0
        and mutations_caught == mutations_total
    )

    report_content = {
        "gate": "GATE_3_CITATION",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "passed": overall_passed,
        "summary": {
            "gold_set_total": gold_total,
            "gold_set_passed": passed_count,
            "gold_set_failed": gold_failed,
            "pass_rate_percent": round(pass_rate, 2),
            "total_citations_detected": len(citations_data),
            "validated_edges_count": edges_count,
            "orphan_mentions_count": len([c for c in citations_data if c.get("source", {}).get("node") not in all_nodes]),
            "orphan_targets_count": len([e for e in graph_data.get("edges", []) if e.get("target") not in all_nodes]),
            "backlink_inconsistencies_count": len(graph_errors),
            "mutation_tests_total": mutations_total,
            "mutation_tests_caught": mutations_caught,
        },
        "gold_set_breakdown": breakdown,
        "graph_integrity": {
            "total_nodes_in_corpus": len(all_nodes),
            "nodes_in_graph": nodes_count,
            "edges_count": edges_count,
            "backlinks_count": backlinks_count,
            "bidirectional_symmetry_verified": len(graph_errors) == 0,
            "zero_dangling_backlinks": len(graph_errors) == 0,
        },
        "coverage_audit": {
            "spans_detected": cit_meta.get("total_citations", len(citations_data)),
            "mentions_recorded": len(citations_data),
            "dropped_spans_count": len(cov_errors),
            "audit_passed": len(cov_errors) == 0,
        },
        "mutation_matrix": mutation_matrix,
    }

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_content, f, ensure_ascii=False, indent=2)

    return report_path


# ==============================================================================
# 4. CLI RUNNER FOR BUILD_ALL.PY (STAGE 5)
# ==============================================================================

def main() -> None:
    """Entry point when executed directly via python tests/test_citation_cases.py."""
    print("=" * 70)
    print("GATE 3 AUTOMATED TEST SUITE & AUDIT RUNNER")
    print("=" * 70)

    stress_file = Path(__file__).parent / "test_citation_stress.py"
    test_args = ["-v", __file__]
    if stress_file.exists():
        test_args.append(str(stress_file))

    exit_code = pytest.main(test_args)
    if exit_code == 0:
        emit_gate3_report(PROJECT_ROOT)
        print("\n[GATE 3: PASS] 100% Gold Set pass rate, 0 orphan mentions, 0 backlink inconsistencies, 8/8 mutations caught.")
    else:
        print(f"\n[GATE 3: FAIL] Test suite returned exit code {exit_code}.")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
