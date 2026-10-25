"""tests/test_ids.py
Comprehensive unit and adversarial test suite for scripts/ids.py.
Covers:
1. Point letters alphabet invariants, 23 Vietnamese legal letters, order, exclusions.
2. Traversal, sequence boundaries, and overflow after 'y'.
3. Adversarial rejections: empty strings, whitespace, multi-character substrings, accents, digits, symbols.
4. Canonical ID generation (make_id, make_canonical_id), case tolerance, and slug conversions.
5. HTML anchor conversion (to_anchor, make_anchor) and character sanitization.
6. Round-trip parsing fidelity (parse_canonical_id, parse_anchor).
7. Uniqueness assertion and anchor collision detection (assert_unique), including generator exhaustion protection.
8. Relative URL resolution (url_for) for intra- and inter-document links without .md leakage.
"""

from collections import Counter
from pathlib import Path
import posixpath
import re
import sys
import time
import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids

VIETNAMESE_ACCENTED_CHARS = [
    "á", "à", "ả", "ã", "ạ",
    "ă", "ắ", "ằ", "ẳ", "ẵ", "ặ",
    "â", "ấ", "ầ", "ẩ", "ẫ", "ậ",
    "é", "è", "ẻ", "ẽ", "ẹ",
    "ê", "ế", "ề", "ể", "ễ", "ệ",
    "í", "ì", "ỉ", "ĩ", "ị",
    "ó", "ò", "ỏ", "õ", "ọ",
    "ô", "ố", "ồ", "ổ", "ỗ", "ộ",
    "ơ", "ớ", "ờ", "ở", "ỡ", "ợ",
    "ú", "ù", "ủ", "ũ", "ụ",
    "ư", "ứ", "ừ", "ử", "ữ", "ự",
    "ý", "ỳ", "ỷ", "ỹ", "ỵ",
]


# ==============================================================================
# 1. POINT LETTERS & SEQUENCE LOGIC
# ==============================================================================

class TestPointLetters:
    """Tests for POINT_LETTERS, expected_next_point, and point_slug."""

    def test_alphabet_invariants(self):
        assert hasattr(ids, "POINT_LETTERS")
        assert len(ids.POINT_LETTERS) == 23
        assert len(set(ids.POINT_LETTERS)) == 23
        assert ids.POINT_LETTERS == "abcdđeghiklmnopqrstuvxy"

        # Position of 'đ': after 'd', before 'e'
        idx_d = ids.POINT_LETTERS.index("d")
        idx_dd = ids.POINT_LETTERS.index("đ")
        idx_e = ids.POINT_LETTERS.index("e")
        assert idx_dd == idx_d + 1
        assert idx_e == idx_dd + 1

        # Strict exclusion of f, j, w, z
        for excluded in ["f", "j", "w", "z", "F", "J", "W", "Z"]:
            assert excluded.lower() not in ids.POINT_LETTERS

    def test_sequence_traversal(self):
        curr = None
        letters = []
        for _ in range(23):
            curr = ids.expected_next_point(curr)
            letters.append(curr)
        assert "".join(letters) == "abcdđeghiklmnopqrstuvxy"

    def test_sequence_overflow_after_y(self):
        assert ids.expected_next_point("y") is None
        assert ids.expected_next_point("Y") is None
        assert ids.expected_next_point("  y  ") is None

    def test_point_slug(self):
        assert ids.point_slug("đ") == "dd"
        assert ids.point_slug("Đ") == "dd"
        assert ids.point_slug("  đ  ") == "dd"
        assert ids.point_slug("a") == "a"
        assert ids.point_slug("y") == "y"
        assert ids.point_slug("") == ""
        assert ids.point_slug(None) == ""

    def test_rejection_forbidden_latin(self):
        for ch in ["f", "j", "w", "z", "F", "J", "W", "Z"]:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(ch)

    def test_rejection_accented_characters(self):
        for accent in VIETNAMESE_ACCENTED_CHARS:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(accent)

    def test_rejection_digits_and_symbols(self):
        for item in ["0", "1", "2", "9", "10", ".", ",", "-", "_", "/", "@"]:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(item)

    def test_rejection_empty_and_whitespace(self):
        """Empty string or whitespace must NOT match substring in POINT_LETTERS."""
        for empty_val in ["", " ", "   ", "\t", "\n", "  \n\t  "]:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(empty_val)

    def test_rejection_multi_character_substrings(self):
        """Multi-character substrings must NOT bypass containment check."""
        for multi in ["aa", "dd", "ch", "th", "ng", "1a", "a1", "ab", "cd", "gh", "xy", ids.POINT_LETTERS]:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(multi)

    def test_rejection_non_string_types(self):
        """Non-string objects must raise ValueError."""
        for invalid in [123, 0, True, False, [], {}, 1.5]:
            with pytest.raises(ValueError, match=r"Invalid.*point letter"):
                ids.expected_next_point(invalid)


# ==============================================================================
# 2. CANONICAL ID & ANCHOR GENERATION
# ==============================================================================

class TestCanonicalIdGeneration:
    """Tests for make_id, make_canonical_id, to_anchor, and make_anchor."""

    def test_make_id_basic(self):
        assert ids.make_id("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.make_id("L143-2025-QH15", "CH-I") == "L143-2025-QH15::CH-I"
        assert ids.make_id("L143-2025-QH15", "D12", "K4", "P-a") == "L143-2025-QH15::D12::K4::P-a"
        assert ids.make_id("L143-2025-QH15", "PRE") == "L143-2025-QH15::PRE"
        assert ids.make_id("L143-2025-QH15", "TRL") == "L143-2025-QH15::TRL"

    def test_make_canonical_id_keywords(self):
        assert ids.make_canonical_id("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.make_canonical_id("L143-2025-QH15", article="12") == "L143-2025-QH15::D12"
        assert ids.make_canonical_id("L143-2025-QH15", article="12a") == "L143-2025-QH15::D12a"
        assert ids.make_canonical_id("L143-2025-QH15", article="dieu-12") == "L143-2025-QH15::D12"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4") == "L143-2025-QH15::D12::K4"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="khoan-4") == "L143-2025-QH15::D12::K4"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="a") == "L143-2025-QH15::D12::K4::P-a"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="diem-a") == "L143-2025-QH15::D12::K4::P-a"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="đ") == "L143-2025-QH15::D12::K4::P-dd"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="4", point="diem-đ") == "L143-2025-QH15::D12::K4::P-dd"

    def test_make_canonical_id_case_tolerance(self):
        """Lowercase 'd' or 'k' must normalize cleanly without stuttering (e.g. Dd12 or Kk4)."""
        assert ids.make_canonical_id("L143-2025-QH15", article="d12") == "L143-2025-QH15::D12"
        assert ids.make_canonical_id("L143-2025-QH15", article="d12a") == "L143-2025-QH15::D12a"
        assert ids.make_canonical_id("L143-2025-QH15", article="12", clause="k4") == "L143-2025-QH15::D12::K4"

    def test_make_canonical_id_empty_arguments(self):
        """Empty or whitespace values must not append dangling '::D' or '::K'."""
        assert ids.make_canonical_id("L143-2025-QH15", article="") == "L143-2025-QH15"
        assert ids.make_canonical_id("L143-2025-QH15", clause="   ") == "L143-2025-QH15"
        assert ids.make_canonical_id("L143-2025-QH15", point="") == "L143-2025-QH15"

    def test_to_anchor_sanitization(self):
        assert ids.to_anchor("L143-2025-QH15") == "L143-2025-QH15"
        assert ids.to_anchor("L143-2025-QH15::D12::K4::P-a") == "L143-2025-QH15-D12-K4-P-a"
        assert ids.to_anchor("L143-2025-QH15::D12::K4::P-dd") == "L143-2025-QH15-D12-K4-P-dd"

        # Special characters, dots, slashes, and spaces become '_'
        assert ids.to_anchor("TT55-2026-BTC::PL-I::FM-I.1.1") == "TT55-2026-BTC-PL-I-FM-I_1_1"
        assert ids.to_anchor("TT55-2026-BTC::PL-I::FM-I/1") == "TT55-2026-BTC-PL-I-FM-I_1"
        assert ids.to_anchor("TEST::Mẫu 1") == "TEST-M_u_1"

    def test_make_anchor(self):
        a1 = ids.make_anchor("L143-2025-QH15", article="12", clause="4", point="đ")
        assert a1 == "L143-2025-QH15-D12-K4-P-dd"
        a2 = ids.make_anchor("L143-2025-QH15::D12::K4::P-dd")
        assert a2 == "L143-2025-QH15-D12-K4-P-dd"


# ==============================================================================
# 3. ROUND-TRIP PARSING
# ==============================================================================

class TestRoundTripParsing:
    """Tests for parse_canonical_id, parse_anchor, and round-trip invariant."""

    @pytest.mark.parametrize(
        "cid,exp_type,exp_art,exp_cls,exp_pt,exp_slug",
        [
            ("L143-2025-QH15", "DOCUMENT", None, None, None, None),
            ("L143-2025-QH15::PRE", "PREAMBLE", None, None, None, None),
            ("L143-2025-QH15::TRL", "TRAILER", None, None, None, None),
            ("L143-2025-QH15::CH-I", "CHAPTER", None, None, None, None),
            ("L143-2025-QH15::CH-I::SEC-1", "SECTION", None, None, None, None),
            ("L143-2025-QH15::D12", "ARTICLE", "12", None, None, None),
            ("L143-2025-QH15::dieu-12", "ARTICLE", "12", None, None, None),
            ("L143-2025-QH15::D12a", "ARTICLE", "12a", None, None, None),
            ("L143-2025-QH15::D12::K4", "CLAUSE", "12", "4", None, None),
            ("L143-2025-QH15::D12::K4::P-a", "POINT", "12", "4", "a", "a"),
            ("L143-2025-QH15::D12::K4::P-dd", "POINT", "12", "4", "đ", "dd"),
            ("L143-2025-QH15::D12::K4::P-đ", "POINT", "12", "4", "đ", "dd"),
            ("L143-2025-QH15::D4::T1", "TABLE", "4", None, None, None),
            ("TT55-2026-BTC::PL-I", "APPENDIX", None, None, None, None),
            ("TT55-2026-BTC::PL-I::FM-I_1_1", "FORM", None, None, None, None),
        ],
    )
    def test_parse_canonical_id_fidelity(self, cid, exp_type, exp_art, exp_cls, exp_pt, exp_slug):
        res = ids.parse_canonical_id(cid)
        assert res["type"] == exp_type
        assert res["article"] == exp_art
        assert res["clause"] == exp_cls
        assert res["point"] == exp_pt
        assert res["point_slug"] == exp_slug

    def test_round_trip_reconstruction(self):
        cases = [
            ("L143-2025-QH15", None, None, None),
            ("L143-2025-QH15", "1", None, None),
            ("L143-2025-QH15", "12a", None, None),
            ("L143-2025-QH15", "12", "4", None),
            ("L143-2025-QH15", "12", "4", "a"),
            ("L143-2025-QH15", "12", "4", "đ"),
        ]
        for doc_id, art, cls, pt in cases:
            cid = ids.make_canonical_id(doc_id, article=art, clause=cls, point=pt)
            parsed = ids.parse_canonical_id(cid)
            rebuilt = ids.make_canonical_id(
                parsed["doc_id"],
                article=parsed.get("article"),
                clause=parsed.get("clause"),
                point=parsed.get("point"),
            )
            assert rebuilt == cid

    def test_parse_anchor_fidelity(self):
        p1 = ids.parse_anchor("L143-2025-QH15-D12-K4-P-dd")
        assert p1["doc_id"] == "L143-2025-QH15"
        assert p1["article"] == "12"
        assert p1["clause"] == "4"
        assert p1["point"] == "đ"
        assert p1["point_slug"] == "dd"


# ==============================================================================
# 4. UNIQUENESS & COLLISION ASSERTION
# ==============================================================================

class TestUniquenessAndCollisions:
    """Tests for assert_unique."""

    def test_assert_unique_clean(self):
        clean_ids = [
            "L143-2025-QH15",
            "L143-2025-QH15::CH-I",
            "L143-2025-QH15::D1",
            "L143-2025-QH15::D1::K1",
            "L143-2025-QH15::D1::K1::P-a",
            "L143-2025-QH15::D1::K1::P-dd",
            "L143-2025-QH15::D2",
        ]
        ids.assert_unique(clean_ids)
        ids.assert_unique([])

    def test_detect_duplicate_canonical_id(self):
        dupes = ["L143-2025-QH15::D1", "L143-2025-QH15::D2", "L143-2025-QH15::D1"]
        with pytest.raises(ValueError, match="Duplicate canonical ID detected"):
            ids.assert_unique(dupes)

    def test_detect_anchor_collision_dot_slash(self):
        collision = ["DOC::D1.1", "DOC::D1/1"]
        with pytest.raises(ValueError, match="Anchor collision detected"):
            ids.assert_unique(collision)

    def test_detect_anchor_collision_space_underscore(self):
        collision = ["DOC::SEC 1", "DOC::SEC_1"]
        with pytest.raises(ValueError, match="Anchor collision detected"):
            ids.assert_unique(collision)

    def test_generator_exhaustion_safety(self):
        """Passing a generator must not silently bypass collision check."""
        gen_collision = (x for x in ["DOC::D1.1", "DOC::D1/1"])
        with pytest.raises(ValueError, match="Anchor collision detected"):
            ids.assert_unique(gen_collision)

        gen_dupe = (x for x in ["DOC::D1", "DOC::D2", "DOC::D1"])
        with pytest.raises(ValueError, match="Duplicate canonical ID detected"):
            ids.assert_unique(gen_dupe)

    def test_scalability_o_n(self):
        large_list = [f"L143-2025-QH15::D{i // 100}::K{i % 100}" for i in range(10000)]
        t0 = time.perf_counter()
        ids.assert_unique(large_list)
        t1 = time.perf_counter()
        assert (t1 - t0) < 1.0


# ==============================================================================
# 5. URL BUILDER (url_for)
# ==============================================================================

class TestUrlFor:
    """Tests for url_for."""

    @pytest.fixture
    def registry(self):
        return {
            "L143-2025-QH15": {"path": "luat-dau-tu/L143-2025-QH15.html"},
            "ND96-2026-CP": {"path": "luat-dau-tu/ND96-2026-CP.html"},
            "TT55-2026-BTC": {"path": "luat-dau-tu/TT55-2026-BTC.html"},
        }

    def test_intra_document(self, registry):
        assert ids.url_for("L143-2025-QH15::D12::K4", from_doc_id="L143-2025-QH15", registry=registry) == "#L143-2025-QH15-D12-K4"
        assert ids.url_for("L143-2025-QH15::D12::K4", current_doc_id="L143-2025-QH15") == "#L143-2025-QH15-D12-K4"
        assert ids.url_for("L143-2025-QH15::D12::K4") == "#L143-2025-QH15-D12-K4"

    def test_inter_document(self, registry):
        url = ids.url_for("L143-2025-QH15::D12::K4", from_doc_id="ND96-2026-CP", registry=registry)
        assert url == "L143-2025-QH15.html#L143-2025-QH15-D12-K4"

    def test_subdirectories(self):
        custom_registry = {
            "DOC-A": {"path": "field-a/doc_a.html"},
            "DOC-B": {"path": "field-b/sub/doc_b.html"},
        }
        url = ids.url_for("DOC-B::D1", from_doc_id="DOC-A", registry=custom_registry)
        assert url == "../field-b/sub/doc_b.html#DOC-B-D1"

    def test_windows_backslashes_and_no_md_leak(self):
        windows_reg = {
            "DOC-A": {"path": "folder\\sub\\doc_a.html"},
            "DOC-B": {"path": "folder\\doc_b.md"},  # Malformed .md extension
        }
        url = ids.url_for("DOC-B::D1", from_doc_id="DOC-A", registry=windows_reg)
        assert "\\" not in url
        assert ".md" not in url
        assert url == "../doc_b.html#DOC-B-D1"
