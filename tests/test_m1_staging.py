"""Milestone 1 Verification Test Suite & Quality Gate (Staging, Config, ids.py).

This test suite verifies all Milestone 1 deliverables:
1. scripts/ids.py:
   - 23-letter alphabet verification (including 'đ' -> 'dd', no f, j, w, z).
   - Canonical ID generation (doc, chapter, section, article, clause, point).
   - Anchor generation and sanitization (to_anchor, make_anchor).
   - Uniqueness check and collision detection (assert_unique).
   - Round-trip parsing (parse_canonical_id, parse_anchor).
   - Relative URL construction (url_for).
2. Staged DOCX source files:
   - Existence and non-emptiness of original.docx in the kho library (scripts/thu_vien.py).
   - Exact SHA-256 match against input miner survey baseline.
   - WordprocessingML zip integrity and independent paragraph extraction.
   - XML warning checks (textbox=0, deleted_runs=0, fallback=0).
3. Configuration and store files:
   - metadata.json: required fields, dates, expected_counts, counts_verified_by_human == True.
   - registry.json: IN_CORPUS presence, HTML path extension, collision-free whitelist,
     zero intra-document duplicates, zero cross-field collisions.
   - ingest_rules.json: syntax validity of all regex patterns for LUAT, NGHI_DINH, THONG_TU.
   - citation_rules.json: FOLLOWERS_CLOSE integrity, strictly forbidding 'số', 'năm', 'ngày'.
   - review_decisions.json: strict store initialization schema adhering to Plan v2.1 §5.6.
"""

from collections import Counter
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
import zipfile

import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Baseline Constants from Input Miner & Plan v2.1
CORPUS_DOCS = {
    "L143-2025-QH15": {
        "filename": "143_2025_QH15_681550.docx",
        "sha256": "a80da45926e36d1013fa631c7e62ca3a788a4c816d94477dd7bc669837ecc414",
        "size_bytes": 72121,
        "type": "LUAT",
        "number": "143/2025/QH15",
        "expected_counts": {
            "chapters": 7,
            "sections": 3,
            "articles": 52,
            "appendices": 4,
            "tables_total": 11,
        },
        "raw_paragraphs": 2296,
    },
    "ND96-2026-CP": {
        "filename": "96_2026_ND-CP_690303.docx",
        "sha256": "1372042ac97e6881057fd26a195bb35fc4bb358d5fa2951f777dc64c3a5041db",
        "size_bytes": 93140,
        "type": "NGHI_DINH",
        "number": "96/2026/NĐ-CP",
        "expected_counts": {
            "chapters": 8,
            "sections": 14,
            "articles": 112,
            "appendices": 2,
            "tables_total": 2,
        },
        "raw_paragraphs": 1584,
    },
    "TT55-2026-BTC": {
        "filename": "55_2026_TT-BTC_705723.docx",
        "sha256": "e7d0eda99ef1b877122ef22824d0e57276884838ca5bb70241860b4b6c6f86e9",
        "size_bytes": 372269,
        "type": "THONG_TU",
        "number": "55/2026/TT-BTC",
        "expected_counts": {
            "chapters": 0,
            "sections": 0,
            "articles": 5,
            "appendices": 2,
            "tables_total": 230,
        },
        "raw_paragraphs": 5354,
    },
}

FORBIDDEN_FOLLOWERS = ["số", "năm", "ngày"]
REQUIRED_FOLLOWERS_PUNCTUATION = [".", ",", ";", ":", ")", "]"]
REQUIRED_FOLLOWERS_CONNECTORS = ["và", "hoặc", "này", "về", "quy định", "có", "thì", "nếu", "được", "để", "của"]


# Helper for SHA-256 calculation
def compute_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest().lower()


# ============================================================================
# 1. UNIT TESTS: scripts/ids.py
# ============================================================================

class TestIdsAlphabet:
    """Tests for POINT_LETTERS and slug operations in scripts/ids.py."""

    def test_point_letters_length_and_uniqueness(self):
        try:
            import scripts.ids as ids
        except ImportError:
            pytest.fail("scripts/ids.py is not yet implemented")

        assert hasattr(ids, "POINT_LETTERS"), "ids.py must define POINT_LETTERS"
        assert len(ids.POINT_LETTERS) == 23, "POINT_LETTERS must have exactly 23 characters"
        assert len(set(ids.POINT_LETTERS)) == 23, "All 23 characters in POINT_LETTERS must be distinct"

    def test_point_letters_content_and_order(self):
        import scripts.ids as ids
        expected_alphabet = "abcdđeghiklmnopqrstuvxy"
        assert ids.POINT_LETTERS == expected_alphabet, f"POINT_LETTERS must equal {expected_alphabet!r}"

        # Position of 'đ': must be right after 'd' and right before 'e'
        idx_d = ids.POINT_LETTERS.index("d")
        idx_dd = ids.POINT_LETTERS.index("đ")
        idx_e = ids.POINT_LETTERS.index("e")
        assert idx_dd == idx_d + 1, "'đ' must directly follow 'd'"
        assert idx_e == idx_dd + 1, "'e' must directly follow 'đ'"

        # Exclusions: f, j, w, z must NOT be present
        for excluded in ["f", "j", "w", "z"]:
            assert excluded not in ids.POINT_LETTERS, f"Letter {excluded!r} must not be in POINT_LETTERS"

    def test_point_slug(self):
        import scripts.ids as ids
        assert ids.point_slug("đ") == "dd", "'đ' must slug to 'dd'"
        assert ids.point_slug("a") == "a"
        assert ids.point_slug("d") == "d"
        assert ids.point_slug("e") == "e"
        assert ids.point_slug("y") == "y"

    def test_expected_next_point(self):
        import scripts.ids as ids
        assert ids.expected_next_point(None) == "a", "First point after None must be 'a'"
        assert ids.expected_next_point("a") == "b"
        assert ids.expected_next_point("d") == "đ"
        assert ids.expected_next_point("đ") == "e"
        assert ids.expected_next_point("x") == "y"
        assert ids.expected_next_point("y") is None, "Last point 'y' has no successor"

    @pytest.mark.parametrize(
        "invalid_input",
        [
            "",              # Empty string
            " ",             # Single space
            "   ",           # Multiple whitespace
            "\t",            # Tab
            "\n",            # Newline
            " \t\n ",        # Mixed whitespace
            "ab",            # Multi-character Latin string
            "dd",            # Multi-character slug
            "abc",           # Multi-character string
            "diem-a",        # Prefixed string
            "1",             # Numeric digit
            "12",            # Multi-digit string
            "@",             # Symbol
            "-",             # Hyphen
            "f",             # Excluded letter 'f'
            "j",             # Excluded letter 'j'
            "w",             # Excluded letter 'w'
            "z",             # Excluded letter 'z'
        ],
    )
    def test_expected_next_point_rejects_invalid_inputs(self, invalid_input):
        """Mutation & adversarial hardening: expected_next_point must raise ValueError
        for empty string, whitespace, multi-char strings, symbols, and excluded letters."""
        import scripts.ids as ids
        with pytest.raises(ValueError, match="Invalid point letter"):
            ids.expected_next_point(invalid_input)


class TestIdsCanonicalIdGeneration:
    """Tests for make_id, make_canonical_id, make_anchor, to_anchor."""

    def test_make_id_arbitrary_segments(self):
        import scripts.ids as ids
        assert ids.make_id("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.make_id("L143-2025-QH15", "CH-I") == "L143-2025-QH15::CH-I"
        assert ids.make_id("L143-2025-QH15", "D12", "K4", "P-a") == "L143-2025-QH15::D12::K4::P-a"
        assert ids.make_id("L143-2025-QH15", "D12", "K4", "P-dd") == "L143-2025-QH15::D12::K4::P-dd"
        assert ids.make_id("L143-2025-QH15", "D4", "T1") == "L143-2025-QH15::D4::T1"
        assert ids.make_id("TT55-2026-BTC", "PL-I", "FM-I.1.1") == "TT55-2026-BTC::PL-I::FM-I.1.1"
        assert ids.make_id("L143-2025-QH15", "PRE") == "L143-2025-QH15::PRE"
        assert ids.make_id("L143-2025-QH15", "TRL") == "L143-2025-QH15::TRL"

    def test_make_canonical_id_helper(self):
        import scripts.ids as ids
        assert ids.make_canonical_id("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.make_canonical_id("L143-2025-QH15", article="12") == "L143-2025-QH15::D12"
        assert ids.make_canonical_id("L143-2025-QH15", article="12a") == "L143-2025-QH15::D12a"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4") == "L143-2025-QH15::D12::K4"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="a") == "L143-2025-QH15::D12::K4::P-a"
        # Automatic 'đ' -> 'dd' conversion
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="đ") == "L143-2025-QH15::D12::K4::P-dd"

    def test_to_anchor_delimiter_and_sanitization(self):
        import scripts.ids as ids
        assert ids.to_anchor("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.to_anchor("L143-2025-QH15::CH-I") == "L143-2025-QH15-CH-I"
        assert ids.to_anchor("L143-2025-QH15::D12") == "L143-2025-QH15-D12"
        assert ids.to_anchor("L143-2025-QH15::D12::K4") == "L143-2025-QH15-D12-K4"
        assert ids.to_anchor("L143-2025-QH15::D12::K4::P-a") == "L143-2025-QH15-D12-K4-P-a"
        assert ids.to_anchor("L143-2025-QH15::D12::K4::P-dd") == "L143-2025-QH15-D12-K4-P-dd"

        # Sanitization: dots, slashes, spaces converted to underscore '_'
        assert ids.to_anchor("TT55-2026-BTC::PL-I::FM-I.1.1") == "TT55-2026-BTC-PL-I-FM-I_1_1"
        assert ids.to_anchor("TT55-2026-BTC::PL-I::FM-I/1") == "TT55-2026-BTC-PL-I-FM-I_1"
        assert ids.to_anchor("TEST::Mẫu 1") == "TEST-M_u_1"

    def test_make_anchor_helper(self):
        import scripts.ids as ids
        assert ids.make_anchor("L143-2025-QH15", article="12", clause="4", point="đ") == "L143-2025-QH15-D12-K4-P-dd"


class TestIdsUniquenessAndCollisions:
    """Tests for assert_unique in scripts/ids.py."""

    def test_assert_unique_success(self):
        import scripts.ids as ids
        canonical_ids = [
            "L143-2025-QH15",
            "L143-2025-QH15::CH-I",
            "L143-2025-QH15::D1",
            "L143-2025-QH15::D1::K1",
            "L143-2025-QH15::D1::K1::P-a",
            "L143-2025-QH15::D1::K1::P-dd",
            "L143-2025-QH15::D2",
        ]
        # Should not raise
        ids.assert_unique(canonical_ids)

    def test_assert_unique_detects_duplicate_canonical_id(self):
        import scripts.ids as ids
        duplicate_list = [
            "L143-2025-QH15::D12",
            "L143-2025-QH15::D13",
            "L143-2025-QH15::D12",  # Duplicate
        ]
        with pytest.raises(ValueError, match="Duplicate canonical ID"):
            ids.assert_unique(duplicate_list)

    def test_assert_unique_detects_anchor_collision(self):
        import scripts.ids as ids
        # Two distinct canonical IDs that produce identical HTML anchors
        colliding_list = [
            "TT55-2026-BTC::PL-I::FM-I.1",  # to_anchor -> TT55-2026-BTC-PL-I-FM-I_1
            "TT55-2026-BTC::PL-I::FM-I_1",  # to_anchor -> TT55-2026-BTC-PL-I-FM-I_1
        ]
        with pytest.raises(ValueError, match="Anchor collision"):
            ids.assert_unique(colliding_list)


class TestIdsRoundTripParsing:
    """Tests for parse_canonical_id and parse_anchor."""

    def test_parse_canonical_id(self):
        import scripts.ids as ids
        p1 = ids.parse_canonical_id("L143-2025-QH15")
        assert p1["doc_id"] == "L143-2025-QH15"
        assert p1.get("article") is None

        p2 = ids.parse_canonical_id("L143-2025-QH15::D12")
        assert p2["doc_id"] == "L143-2025-QH15"
        assert p2["article"] == "12"
        assert p2.get("clause") is None

        p3 = ids.parse_canonical_id("L143-2025-QH15::D12::K4")
        assert p3["doc_id"] == "L143-2025-QH15"
        assert p3["article"] == "12"
        assert p3["clause"] == "4"
        assert p3.get("point") is None

        p4 = ids.parse_canonical_id("L143-2025-QH15::D12::K4::P-a")
        assert p4["doc_id"] == "L143-2025-QH15"
        assert p4["article"] == "12"
        assert p4["clause"] == "4"
        assert p4["point"] == "a"

        p5 = ids.parse_canonical_id("L143-2025-QH15::D12::K4::P-dd")
        assert p5["doc_id"] == "L143-2025-QH15"
        assert p5["article"] == "12"
        assert p5["clause"] == "4"
        assert p5["point"] == "đ", "Slug 'dd' must restore back to 'đ' on parse"

    def test_parse_anchor(self):
        import scripts.ids as ids
        p = ids.parse_anchor("L143-2025-QH15-D12-K4-P-dd")
        assert p["doc_id"] == "L143-2025-QH15"
        assert p["article"] == "12"
        assert p["clause"] == "4"
        assert p["point"] == "đ"

    def test_round_trip_invariant(self):
        import scripts.ids as ids
        cases = [
            ("L143-2025-QH15", None, None, None),
            ("L143-2025-QH15", "5", None, None),
            ("L143-2025-QH15", "12a", None, None),
            ("L143-2025-QH15", "12", "4", None),
            ("L143-2025-QH15", "12", "4", "a"),
            ("L143-2025-QH15", "12", "4", "đ"),
        ]
        for doc_id, art, cls, pt in cases:
            cid = ids.make_canonical_id(doc_id, article=art, clause=cls, point=pt)
            parsed = ids.parse_canonical_id(cid)
            assert parsed["doc_id"] == doc_id
            assert parsed.get("article") == art
            assert parsed.get("clause") == cls
            assert parsed.get("point") == pt
            # Reconstruct
            rebuilt = ids.make_canonical_id(
                parsed["doc_id"],
                article=parsed.get("article"),
                clause=parsed.get("clause"),
                point=parsed.get("point"),
            )
            assert rebuilt == cid


class TestIdsUrlFor:
    """Tests for url_for in scripts/ids.py."""

    @pytest.fixture
    def sample_registry(self):
        return {
            "L143-2025-QH15": {"path": "luat-dau-tu/L143-2025-QH15.html"},
            "ND96-2026-CP": {"path": "luat-dau-tu/ND96-2026-CP.html"},
            "TT55-2026-BTC": {"path": "luat-dau-tu/TT55-2026-BTC.html"},
        }

    def test_url_for_same_document(self, sample_registry):
        import scripts.ids as ids
        url = ids.url_for("L143-2025-QH15::D12::K4", from_doc_id="L143-2025-QH15", registry=sample_registry)
        assert url == "#L143-2025-QH15-D12-K4", "Same document must produce a pure fragment '#anchor'"

    def test_url_for_different_document_same_directory(self, sample_registry):
        import scripts.ids as ids
        url = ids.url_for("L143-2025-QH15::D12::K4", from_doc_id="ND96-2026-CP", registry=sample_registry)
        assert url == "L143-2025-QH15.html#L143-2025-QH15-D12-K4"
        assert not url.startswith("/"), "Must be relative for offline file:// compatibility"
        assert not url.endswith(".md"), "Must point to .html, NEVER .md"

    def test_url_for_subdirectories(self):
        import scripts.ids as ids
        custom_registry = {
            "DOC-A": {"path": "field-a/DOC-A.html"},
            "DOC-B": {"path": "field-b/sub/DOC-B.html"},
        }
        url = ids.url_for("DOC-B::D1", from_doc_id="DOC-A", registry=custom_registry)
        assert url == "../field-b/sub/DOC-B.html#DOC-B-D1"


# ============================================================================
# 2. VALIDATION TESTS: Staged DOCX Files
# ============================================================================

def tep_goc_thu_vien(doc_id: str) -> Path:
    """Tệp gốc của văn bản trong thư viện của kho (KHO-02 mục 14): đường ống đọc từ đây, không giữ bản riêng
    (L4a, 25/10/2026; trước đó: source/luat-dau-tu/<doc_id>/original.docx)."""
    import scripts.thu_vien as thu_vien
    return thu_vien.tep_goc_theo_doc_id(doc_id)


class TestStagedDocxFiles:
    """Tests verifying the 3 DOCX source files of the corpus (in the kho library, see tep_goc_thu_vien)."""

    @pytest.mark.parametrize("doc_id,meta", CORPUS_DOCS.items())
    def test_staged_file_exists_and_non_empty(self, doc_id, meta):
        staged_path = tep_goc_thu_vien(doc_id)
        assert staged_path.exists(), f"Staged file missing at {staged_path}"
        assert staged_path.is_file(), f"{staged_path} must be a regular file"
        assert staged_path.stat().st_size == meta["size_bytes"], (
            f"Size mismatch for {doc_id}: expected {meta['size_bytes']} bytes, got {staged_path.stat().st_size}"
        )

    @pytest.mark.parametrize("doc_id,meta", CORPUS_DOCS.items())
    def test_staged_file_sha256_integrity(self, doc_id, meta):
        staged_path = tep_goc_thu_vien(doc_id)
        actual_sha = compute_sha256(staged_path)
        assert actual_sha == meta["sha256"], (
            f"SHA-256 hash mismatch for {doc_id}!\n"
            f"Expected: {meta['sha256']}\n"
            f"Actual:   {actual_sha}"
        )

    @pytest.mark.parametrize("doc_id", CORPUS_DOCS.keys())
    def test_docx_zip_structure_integrity(self, doc_id):
        staged_path = tep_goc_thu_vien(doc_id)
        assert zipfile.is_zipfile(staged_path), f"{staged_path} is not a valid zip archive"
        with zipfile.ZipFile(staged_path) as z:
            namelist = z.namelist()
            assert "word/document.xml" in namelist, f"word/document.xml missing in {doc_id}"
            assert "[Content_Types].xml" in namelist, f"[Content_Types].xml missing in {doc_id}"

    @pytest.mark.parametrize("doc_id,meta", CORPUS_DOCS.items())
    def test_docx_raw_paragraphs_and_xml_cleanliness(self, doc_id, meta):
        """Verifies Gate 1 #5 and Gate 1 #9 baseline on staged DOCX files."""
        try:
            from scripts.docx_text import raw_paragraphs
        except ImportError:
            pytest.fail("scripts/docx_text.py is missing or cannot be imported")

        staged_path = tep_goc_thu_vien(doc_id)
        paragraphs, warnings = raw_paragraphs(str(staged_path))

        # Check paragraph count
        assert len(paragraphs) == meta["raw_paragraphs"], (
            f"Paragraph count mismatch for {doc_id}: expected {meta['raw_paragraphs']}, got {len(paragraphs)}"
        )

        # Gate 1 #9: XML Warning checks
        assert warnings["textbox"] == 0, f"Dangerous textbox elements found in {doc_id}"
        assert warnings["deleted_runs"] == 0, f"Unaccepted tracked changes (deleted_runs) in {doc_id}"
        assert warnings["fallback"] == 0, f"Fallback elements found in {doc_id}"
        assert warnings["drawings"] == 0, f"Drawing elements found in {doc_id}"
        assert warnings["footnotes_ref"] == 0, f"Footnote references found in {doc_id}"

        # Gate 1 #6 baseline: Table count check
        assert warnings["tables_total"] == meta["expected_counts"]["tables_total"], (
            f"Table count mismatch for {doc_id}: expected {meta['expected_counts']['tables_total']}, "
            f"got {warnings['tables_total']}"
        )


# ============================================================================
# 3. SCHEMA VALIDATION TESTS: Configuration & Store Files
# ============================================================================

class TestMetadataConfig:
    """Tests validating metadata.json schema and verified counts."""

    @pytest.mark.parametrize("doc_id,expected_meta", CORPUS_DOCS.items())
    def test_metadata_file_schema_and_values(self, doc_id, expected_meta):
        # Support per-doc metadata.json or consolidated data/config/metadata.json
        per_doc_path = PROJECT_ROOT / "source" / "luat-dau-tu" / doc_id / "metadata.json"
        consolidated_path = PROJECT_ROOT / "data" / "config" / "metadata.json"

        data = None
        if per_doc_path.exists():
            with open(per_doc_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        elif consolidated_path.exists():
            with open(consolidated_path, "r", encoding="utf-8") as f:
                cons = json.load(f)
                data = cons.get(doc_id) if isinstance(cons, dict) else next((d for d in cons if d.get("document_id") == doc_id), None)

        assert data is not None, f"metadata.json for {doc_id} not found at {per_doc_path} or {consolidated_path}"

        # Required fields validation
        assert data.get("document_id") == doc_id
        assert data.get("field") == "luat-dau-tu"
        assert data.get("type") == expected_meta["type"]
        assert data.get("number") == expected_meta["number"]
        assert data.get("sha256") == expected_meta["sha256"]

        # Date validations
        dates = data.get("dates", {})
        assert "promulgated" in dates, f"dates.promulgated missing in {doc_id}"
        assert "effective" in dates, f"dates.effective missing in {doc_id}"
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", dates["promulgated"]["value"]), "Invalid date format"
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", dates["effective"]["value"]), "Invalid date format"
        assert dates["promulgated"].get("evidence_node"), "evidence_node required for promulgated date"
        assert dates["effective"].get("evidence_node"), "evidence_node required for effective date"

        # Expected counts validation
        counts = data.get("expected_counts", {})
        for k, v in expected_meta["expected_counts"].items():
            assert counts.get(k) == v, f"Count {k} for {doc_id} mismatch: expected {v}, got {counts.get(k)}"

        # CRITICAL GATE 1 #0 CONDITION: counts_verified_by_human MUST be True!
        assert data.get("counts_verified_by_human") is True, (
            f"counts_verified_by_human MUST be True in {doc_id} metadata.json (Gate 1 #0 requirement)"
        )


class TestRegistryConfig:
    """Tests validating data/config/registry.json."""

    @pytest.fixture
    def registry_data(self):
        # Support both data/registry.json and data/config/registry.json
        p1 = PROJECT_ROOT / "data" / "config" / "registry.json"
        p2 = PROJECT_ROOT / "data" / "registry.json"
        target = p1 if p1.exists() else p2
        assert target.exists(), f"registry.json missing at {p1} or {p2}"
        with open(target, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_registry_contains_all_corpus_documents(self, registry_data):
        docs = registry_data.get("documents", [])
        assert isinstance(docs, list), "registry.json 'documents' must be a list"

        doc_ids = {d.get("doc_id") for d in docs}
        for expected_id in CORPUS_DOCS.keys():
            assert expected_id in doc_ids, f"Required corpus document {expected_id} missing from registry.json"

    def test_registry_in_corpus_entries_attributes(self, registry_data):
        docs = registry_data.get("documents", [])
        for d in docs:
            doc_id = d.get("doc_id")
            if doc_id in CORPUS_DOCS:
                assert d.get("status") == "IN_CORPUS", f"{doc_id} must have status IN_CORPUS"
                assert d.get("type") == CORPUS_DOCS[doc_id]["type"]
                path = d.get("path", "")
                assert path.endswith(".html"), f"Registry path for {doc_id} must end in .html, got {path}"
                assert not path.endswith(".md"), f"Registry path for {doc_id} must NOT be .md"
                assert isinstance(d.get("aliases"), list), f"{doc_id} aliases must be a list"
                assert len(d.get("aliases")) > 0, f"{doc_id} must have at least one alias"

    def test_registry_no_intra_document_duplicate_aliases(self, registry_data):
        """Ensures no document has duplicate aliases within its own alias list (Mutation C2)."""
        for d in registry_data.get("documents", []):
            doc_id = d.get("doc_id")
            aliases = [a.strip().lower() for a in d.get("aliases", [])]
            counts = Counter(aliases)
            dupes = [a for a, c in counts.items() if c > 1]
            assert not dupes, f"Document {doc_id} contains duplicate aliases: {dupes}"

    def test_registry_no_unflagged_alias_collisions(self, registry_data):
        """Checks that no two distinct documents share an identical alias or short name (Mutation C1, C3),
        and ensures no document contains intra-document duplicate aliases (Mutation C2)."""
        # 1. Intra-document duplicate detection via Counter
        for d in registry_data.get("documents", []):
            doc_id = d.get("doc_id")
            aliases = [a.strip().lower() for a in d.get("aliases", [])]
            counts = Counter(aliases)
            intra_dupes = [a for a, c in counts.items() if c > 1]
            assert not intra_dupes, f"Document {doc_id} contains intra-document duplicate aliases: {intra_dupes}"

        # 2. Cross-document and cross-field collision check between short_names and aliases
        name_to_docs = {}
        for d in registry_data.get("documents", []):
            doc_id = d.get("doc_id")
            all_names = d.get("aliases", []) + d.get("short_names", [])
            for name in all_names:
                name_norm = name.strip().lower()
                name_to_docs.setdefault(name_norm, []).append(doc_id)

        collisions = {a: ids for a, ids in name_to_docs.items() if len(set(ids)) > 1}
        assert not collisions, f"Unresolved alias collision in registry.json: {collisions}"

    def test_registry_zero_short_name_and_alias_cross_collisions(self, registry_data):
        """Verifies zero collision between short_names of any document and aliases of any other distinct document."""
        docs = registry_data.get("documents", [])
        for i, d1 in enumerate(docs):
            doc1_id = d1.get("doc_id")
            s1 = {s.strip().lower() for s in d1.get("short_names", [])}
            for j, d2 in enumerate(docs):
                if i == j:
                    continue
                doc2_id = d2.get("doc_id")
                a2 = {a.strip().lower() for a in d2.get("aliases", [])}
                inter = s1 & a2
                assert not inter, (
                    f"Cross-field collision: short_name in {doc1_id} collides with alias in {doc2_id}: {inter}"
                )


class TestIngestRulesConfig:
    """Tests validating data/config/ingest_rules.json."""

    @pytest.fixture
    def ingest_rules(self):
        path = PROJECT_ROOT / "data" / "config" / "ingest_rules.json"
        assert path.exists(), f"ingest_rules.json missing at {path}"
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_ingest_rules_regex_compilation(self, ingest_rules):
        """All regex patterns in ingest_rules.json must compile without error."""
        def check_patterns(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k.endswith("_pattern") and isinstance(v, str):
                        try:
                            re.compile(v)
                        except re.error as e:
                            pytest.fail(f"Invalid regex for {k}: {v!r} ({e})")
                    else:
                        check_patterns(v)
            elif isinstance(node, list):
                for item in node:
                    check_patterns(item)

        check_patterns(ingest_rules)

    def test_ingest_rules_cover_document_types(self, ingest_rules):
        # Must define patterns for LUAT, NGHI_DINH, THONG_TU (either top-level or under by_type)
        covered_types = set()
        if "by_type" in ingest_rules:
            covered_types = set(ingest_rules["by_type"].keys())
        else:
            covered_types = {k for k in ingest_rules.keys() if k in ["LUAT", "NGHI_DINH", "THONG_TU"]}

        for expected_type in ["LUAT", "NGHI_DINH", "THONG_TU"]:
            assert expected_type in covered_types, f"Ingest rules missing definition for type {expected_type}"


class TestCitationRulesConfig:
    """Tests validating data/config/citation_rules.json."""

    @pytest.fixture
    def citation_rules(self):
        path = PROJECT_ROOT / "data" / "config" / "citation_rules.json"
        assert path.exists(), f"citation_rules.json missing at {path}"
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_followers_close_requirements(self, citation_rules):
        followers = citation_rules.get("followers_close", [])
        assert isinstance(followers, list), "followers_close must be a list"

        # Must include standard punctuation and connectors
        for p in REQUIRED_FOLLOWERS_PUNCTUATION:
            assert p in followers, f"Punctuation {p!r} missing from followers_close"
        for c in REQUIRED_FOLLOWERS_CONNECTORS:
            assert c in followers, f"Connector {c!r} missing from followers_close"

    def test_followers_close_strictly_forbids_number_year_day(self, citation_rules):
        """LOCKED INVARIANT §11.3: FOLLOWERS_CLOSE must NOT contain 'số', 'năm', 'ngày'."""
        followers = citation_rules.get("followers_close", [])
        for forbidden in FORBIDDEN_FOLLOWERS:
            assert forbidden not in followers, (
                f"FATAL INVARIANT VIOLATION: '{forbidden}' MUST NOT be in followers_close! "
                f"It would cause short names like 'Luật Đầu tư số 61/2020' to resolve erroneously to L143."
            )

        # followers_forbidden should explicitly list them
        forbidden_list = citation_rules.get("followers_forbidden", [])
        for f in FORBIDDEN_FOLLOWERS:
            assert f in forbidden_list, f"followers_forbidden should list '{f}'"


class TestReviewDecisionsStore:
    """Tests validating data/citations/review_decisions.json."""

    def test_review_decisions_schema(self):
        path = PROJECT_ROOT / "data" / "citations" / "review_decisions.json"
        assert path.exists(), f"review_decisions.json missing at {path}"
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert isinstance(data, dict), (
            f"review_decisions.json must be a JSON object root per Plan v2.1 §5.6, got {type(data).__name__}"
        )
        assert "decisions" in data, "review_decisions.json dict must contain 'decisions' key"
        assert isinstance(data["decisions"], list), "'decisions' must be a list"

        # Validate each item schema if decisions are present
        for idx, item in enumerate(data["decisions"]):
            assert isinstance(item, dict), f"Decision item #{idx} must be a dict"
            for req_key in ["key", "source_node", "decision", "note"]:
                assert req_key in item, f"Decision item #{idx} missing required key '{req_key}'"
            assert isinstance(item["key"], str) and item["key"], (
                f"Decision item #{idx} 'key' must be non-empty string"
            )
            assert isinstance(item["source_node"], str) and item["source_node"], (
                f"Decision item #{idx} 'source_node' must be non-empty string"
            )
            assert isinstance(item["note"], str), f"Decision item #{idx} 'note' must be string"
            dec = item["decision"]
            assert isinstance(dec, dict), f"Decision item #{idx} 'decision' field must be a dict"
            assert "status" in dec and isinstance(dec["status"], str), (
                f"Decision item #{idx} 'decision.status' must be string"
            )
            assert "targets" in dec and isinstance(dec["targets"], list), (
                f"Decision item #{idx} 'decision.targets' must be list"
            )


if __name__ == "__main__":
    pytest.main(["-v", __file__])
