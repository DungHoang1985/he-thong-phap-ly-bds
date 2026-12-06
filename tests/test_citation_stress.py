"""Permanent Stress Test Suite for Milestone 3 Citation Engine.
File: tests/test_citation_stress.py
Integrated from: .agents/teamwork/challenger_m3_it2_1/test_stress_cases.py
Author: Explorer 3 & Challenger 1
Coverage: 20 Adversarial Stress Tests across 5 Categories.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import pytest

# Portable project root resolution
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.citation_engine import CitationEngine, norm_str
import scripts.ids as ids

DOCS_DIR = PROJECT_ROOT / "data" / "documents"
CONFIG_DIR = PROJECT_ROOT / "data" / "config"
CITATIONS_DIR = PROJECT_ROOT / "data" / "citations"


@pytest.fixture(scope="module")
def engine():
    return CitationEngine(DOCS_DIR, CONFIG_DIR, CITATIONS_DIR)


# ==============================================================================
# SUITE 1: NEGATIVE TERMS & EXCLUSIONS (6 tests)
# ==============================================================================

class TestNegativeTerms:
    """Verify negative legal/business terms and private contract exclusions are NOT extracted as legal citations."""

    def test_negative_phrase_dieu_kien_dau_tu(self, engine):
        text = "Nhà đầu tư phải đáp ứng điều kiện đầu tư theo quy định đối với ngành nghề kinh doanh."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_negative_phrase_khoan_tien_giai_ngan(self, engine):
        text = "Khoản tiền giải ngân cho dự án phải được chuyển vào tài khoản vốn đầu tư trực tiếp."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_negative_phrase_luat_su_tu_van(self, engine):
        text = "Căn cứ ý kiến của Luật sư tư vấn, doanh nghiệp thực hiện thủ tục đăng ký."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_negative_phrase_luat_tuc(self, engine):
        text = "Áp dụng luật tục trong cộng đồng dân tộc thiểu số tại địa phương."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_negative_starters_comprehensive(self, engine):
        phrases = [
            "khoản đầu tư nước ngoài", "khoản vốn đăng ký", "khoản chi hợp lý",
            "khoản thu tài chính", "khoản nợ đến hạn", "khoản vay trung hạn",
            "điều chỉnh dự án", "điều hành hoạt động", "điều tra khảo sát",
            "thời điểm có hiệu lực", "quan điểm chỉ đạo", "địa điểm thực hiện dự án"
        ]
        for p in phrases:
            m = engine.detect_and_normalize(f"Xem xét {p} của nhà đầu tư.", "L143-2025-QH15::D5", 0)
            assert len(m) == 0, f"False positive extraction on: '{p}': {m}"

    def test_private_contract_exclusion(self, engine):
        text = "Các bên thực hiện theo quy định tại Điều 5 của Hợp đồng hợp tác kinh doanh (BCC)."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "L143-2025-QH15")
        assert res["status"] == "NOT_A_CITATION", f"Expected NOT_A_CITATION, got: {res}"
        assert res["method"] == "EXCLUSION_RULE"
        assert res["targets"] == []


# ==============================================================================
# SUITE 2: AMBIGUOUS MENTIONS (3 tests)
# ==============================================================================

class TestAmbiguousMentions:
    """Verify general mentions are handled gracefully without crashing."""

    def test_ambiguous_phrase_theo_quy_dinh_phap_luat(self, engine):
        text = "Doanh nghiệp có nghĩa vụ nộp thuế theo quy định của pháp luật."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_ambiguous_phrase_theo_quy_dinh_hien_hanh(self, engine):
        text = "Trình tự thủ tục được thực hiện theo quy định hiện hành."
        mentions = engine.detect_and_normalize(text, "L143-2025-QH15::D5", 0)
        assert len(mentions) == 0, f"Expected 0 citations, got: {mentions}"

    def test_ambiguous_phrase_in_context_of_valid_citation(self, engine):
        text = "Thực hiện theo quy định tại Điều 5 theo quy định của pháp luật hiện hành."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "ND96-2026-CP")
        assert res["status"] == "SAME_DOC_DEFAULT"
        assert res["targets"] == ["ND96-2026-CP::D5"]


# ==============================================================================
# SUITE 3: FOLLOWER BOUNDARY TRAPS (3 tests)
# ==============================================================================

class TestFollowerBoundaryTraps:
    """Verify provision number parsing does NOT swallow 'số', 'năm', 'ngày' into numbers."""

    def test_trap_dieu_so(self, engine):
        text = "Căn cứ quy định tại Điều 3 số 143/2025/QH15 của Quốc hội."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        m = mentions[0]
        assert m["items_part"] == "Điều 3"
        assert "số" not in m["items_part"]
        res = engine.resolve_and_validate(m, "ND96-2026-CP")
        assert res["status"] == "VALIDATED"
        assert res["targets"] == ["L143-2025-QH15::D3"]

    def test_trap_khoan_ngay(self, engine):
        text = "Hồ sơ quy định tại khoản 2 ngày 11/12/2025 được phê duyệt."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        m = mentions[0]
        assert m["items_part"] == "khoan 2" or m["items_part"] == "khoản 2"
        assert m["next_token"] == "ngày"
        assert "ngày" not in m["items_part"]
        res = engine.resolve_and_validate(m, "ND96-2026-CP")
        assert res["status"] == "SAME_DOC_DEFAULT"
        assert res["targets"] == ["ND96-2026-CP::D1::K2"]

    def test_trap_dieu_nam(self, engine):
        text = "Dự án quy định tại Điều 5 năm 2026 thuộc thẩm quyền Thủ tướng."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        m = mentions[0]
        assert m["items_part"] == "Điều 5"
        assert m["next_token"] == "năm"
        assert "năm" not in m["items_part"]
        res = engine.resolve_and_validate(m, "ND96-2026-CP")
        assert res["status"] == "SAME_DOC_DEFAULT"
        assert res["targets"] == ["ND96-2026-CP::D5"]


# ==============================================================================
# SUITE 4: SAME-DOC ISOLATION & RELATIVE MENTIONS (4 tests)
# ==============================================================================

class TestSameDocIsolation:
    """Stress-test relative citations and intra-document edge isolation."""

    def test_relative_mention_tai_khoan_1_dieu_nay(self, engine):
        """Relative mention ('tại khoản 1 Điều này') MUST resolve to current document context
        and NEVER leak as graph edges.
        """
        text = "Hồ sơ quy định tại khoản 1 Điều này được nộp cho cơ quan đăng ký đầu tư."
        source_node = "L143-2025-QH15::D5::K2"
        mentions = engine.detect_and_normalize(text, source_node, 0)

        cites = [engine.resolve_and_validate(m, "L143-2025-QH15") for m in mentions]
        graph = engine.generate_graph(cites)

        # 1. Must resolve to current document context (L143-2025-QH15)
        for c in cites:
            doc_ref = c.get("doc_ref")
            assert doc_ref == "L143-2025-QH15" or any(t.startswith("L143-2025-QH15") for t in c.get("targets", []))

        # 2. v2.1 §6 CAUTION: "khoản 1 Điều này" is an explicit structural reference -> VALIDATED,
        #    exactly one edge to clause 1 of the CURRENT article (D5), never to another article/document.
        #    (Changed 2026-10-24, exception E-GD1-02 in QUY-TAC.md: previously asserted "no edge".)
        assert [c.get("status") for c in cites] == ["VALIDATED"], cites
        assert cites[0].get("targets") == ["L143-2025-QH15::D5::K1"], cites[0]
        edges = [(e["source"], e["target"]) for e in graph.get("edges", [])]
        assert edges == [("L143-2025-QH15::D5::K2", "L143-2025-QH15::D5::K1")], (
            f"Expected exactly one edge D5::K2 -> D5::K1, got {edges}"
        )

    def test_relative_mention_compound_decomposition_integrity(self, engine):
        """Test compound relative citation: 'khoản 1 Điều này và khoản 2 Điều 10 của Luật Đầu tư'
        Verifies that 'khoản 2 Điều 10' is not silently dropped when 'Điều này' is present.
        """
        text = "Thực hiện theo quy định tại khoản 1 Điều này và khoản 2 Điều 10 của Luật Đầu tư."
        source_node = "ND96-2026-CP::D1"
        mentions = engine.detect_and_normalize(text, source_node, 0)
        cites = [engine.resolve_and_validate(m, "ND96-2026-CP") for m in mentions]

        all_targets = []
        for c in cites:
            all_targets.extend(c.get("targets", []))

        # Expected to include L143-2025-QH15::D10::K2 from external reference
        assert "L143-2025-QH15::D10::K2" in all_targets, (
            f"SILENT DROPPING DEFECT: External target 'L143-2025-QH15::D10::K2' was dropped from compound citation! "
            f"Got targets: {all_targets}"
        )

    def test_production_graph_zero_same_doc_default_edges(self):
        """Verify production data/citations/citation_graph.json has 0 SAME_DOC_DEFAULT edges."""
        graph_path = CITATIONS_DIR / "citation_graph.json"
        cites_path = CITATIONS_DIR / "citations.json"
        if not graph_path.exists() or not cites_path.exists():
            pytest.skip("Production artifacts not yet generated")

        with open(graph_path, "r", encoding="utf-8") as f:
            graph = json.load(f)
        with open(cites_path, "r", encoding="utf-8") as f:
            cites_data = json.load(f)

        cites = cites_data.get("citations", [])
        sdd_cite_ids = {c["cite_id"] for c in cites if c.get("status") == "SAME_DOC_DEFAULT"}
        edge_cite_ids = {e.get("cite_id") for e in graph.get("edges", []) if e.get("cite_id")}

        leaked = sdd_cite_ids.intersection(edge_cite_ids)
        assert len(leaked) == 0, f"SAME_DOC_DEFAULT leaked into production graph edges: {leaked}"

    def test_production_graph_audit_leaked_pronoun_edges(self):
        """Audit production data/citations/citation_graph.json for leaked pronoun edges.
        Fails if 'Điều này', 'khoản này', or 'điểm này' edges exist.
        """
        graph_path = CITATIONS_DIR / "citation_graph.json"
        if not graph_path.exists():
            pytest.skip("citation_graph.json does not exist yet")

        with open(graph_path, "r", encoding="utf-8") as f:
            graph = json.load(f)

        pronoun_edges = [
            e for e in graph.get("edges", [])
            if e.get("text") in ("Điều này", "khoản này", "điểm này")
        ]
        assert len(pronoun_edges) == 0, (
            f"PRODUCTION GRAPH LEAK: Found {len(pronoun_edges)} self-referential pronoun edges in "
            f"citation_graph.json (e.g. {pronoun_edges[:5]})"
        )


# ==============================================================================
# SUITE 5: SUPERSEDED LAW REFERENCES (4 tests)
# ==============================================================================

class TestSupersededLawReferences:
    """Verify references to superseded laws resolve to AMBIGUOUS and do NOT link to active law."""

    def test_superseded_luat_dau_tu_2020(self, engine):
        text = "Áp dụng ưu đãi đầu tư theo quy định của Luật Đầu tư năm 2020 và các văn bản hướng dẫn."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "ND96-2026-CP")
        assert res["status"] == "AMBIGUOUS"
        assert res["reason"] == "unknown_follower"
        assert res["targets"] == []
        assert res["doc_ref"] is None

    def test_superseded_with_article_luat_dau_tu_2020(self, engine):
        text = "Thực hiện thủ tục theo Điều 5 của Luật Đầu tư năm 2020."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "ND96-2026-CP")
        assert res["status"] == "AMBIGUOUS"
        assert res["reason"] == "unknown_follower"
        assert res["targets"] == []

    def test_superseded_with_official_number_61_2020(self, engine):
        text = "Căn cứ Điều 10 của Luật Đầu tư số 61/2020/QH14 của Quốc hội."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "ND96-2026-CP")
        # E-N3-01: L61-2020-QH14 vào kho ngữ liệu ở đợt N3 — số hiệu luật cũ vẫn trỏ đúng luật cũ, không sang L143.
        assert res["status"] == "VALIDATED"
        assert res["doc_ref"] == "L61-2020-QH14"
        assert res["targets"] == ["L61-2020-QH14::D10"]

    def test_active_luat_dau_tu_2025(self, engine):
        """'Luật Đầu tư năm 2025' was added as an alias in registry.json for L143-2025-QH15.
        It should resolve to L143-2025-QH15.
        """
        text = "Căn cứ quy định tại Điều 10 của Luật Đầu tư năm 2025."
        mentions = engine.detect_and_normalize(text, "ND96-2026-CP::D1", 0)
        assert len(mentions) == 1
        res = engine.resolve_and_validate(mentions[0], "ND96-2026-CP")
        assert res["status"] == "VALIDATED", f"Expected VALIDATED, got: {res}"
        assert res["doc_ref"] == "L143-2025-QH15"
        assert res["targets"] == ["L143-2025-QH15::D10"]


if __name__ == "__main__":
    sys.exit(pytest.main(["-v", __file__]))
