"""tests/test_gold_set_gd1.py
Kiểm thử ca vàng GĐ1 (GOLD-GD1-*) và khóa 133 ca vàng gốc của Project 7.

Căn cứ: QUY-TAC.md mục 2 (sàn 2, 3), mục 3 (C8) và mục 4 (E-GD1-01);
Kế hoạch v2.1 §5.3 (canonical JSON), §6 (trạng thái), §7 (mã chuẩn), §18 (Gold Set).

Tệp này KHÔNG chạy citation engine. Nó chỉ đối chiếu ca vàng với canonical JSON
(data/documents/*.json, sinh bằng `python scripts/ingest.py --all`).

Quy ước vị trí:
- Ca trong ô bảng có trường "o_bang" = {"block", "row", "col", "cell_block"} (chỉ số 0, tính trên
  data/documents/<doc>.json); source_node là node CHỨA bảng, đúng như
  CitationEngine.process_document gán cho mention trong ô bảng.
- Ca ngoài bảng: context_sentence nằm nguyên văn trong một đoạn (block "para") của node,
  và span xuất hiện đúng 1 lần trong toàn bộ văn bản của node.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Iterator

import pytest

ROOT = Path(__file__).resolve().parent.parent
GOLD_PATH = ROOT / "tests" / "gold_set_citations.json"
BASELINE_PATH = ROOT / "tests" / "gold_set_baseline_sha256.json"
DOCS_DIR = ROOT / "data" / "documents"

CORPUS_DOCS = tuple(json.loads((ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8")))
GD1_PREFIX = "GOLD-GD1-"
ND96_NUMBER = "96/2026/NĐ-CP"
BASELINE_COUNT = 133

CATEGORY_STATUS = {
    "POSITIVE": "VALIDATED",
    "SAME_DOC_DEFAULT": "SAME_DOC_DEFAULT",
    "AMBIGUOUS": "AMBIGUOUS",
    "UNRESOLVED": "UNRESOLVED",
    "NEGATIVE": "NOT_A_CITATION",
}
REQUIRED_KEYS = (
    "id", "category", "split", "source_doc", "source_node", "context_sentence", "span",
    "mention_text", "expected_status", "expected_targets", "reason", "can_cu",
)
O_BANG_KEYS = ("block", "row", "col", "cell_block")


# ==============================================================================
# HÀM TIỆN ÍCH
# ==============================================================================

def case_sha256(case: dict[str, Any]) -> str:
    """Mã băm một ca: sha256(json.dumps(case, sort_keys=True, ensure_ascii=False))."""
    raw = json.dumps(case, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _walk(nodes: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for n in nodes:
        yield n
        yield from _walk(n.get("children") or [])


def _table_paragraphs(table: dict[str, Any]) -> Iterator[str]:
    for row in table.get("rows", []):
        for cell in row.get("cells", []):
            for blk in cell.get("blocks", []):
                if blk.get("kind") == "para":
                    yield blk.get("text", "")
                elif blk.get("kind") == "table":
                    yield from _table_paragraphs(blk)


def node_all_texts(node: dict[str, Any]) -> list[str]:
    """Mọi đoạn văn của riêng node: đoạn trực tiếp và đoạn trong ô bảng (kể cả bảng lồng); không gồm node con."""
    out: list[str] = []
    for blk in node.get("blocks", []):
        if blk.get("kind") == "para":
            out.append(blk.get("text", ""))
        elif blk.get("kind") == "table":
            out.extend(_table_paragraphs(blk))
    return out


def node_para_texts(node: dict[str, Any]) -> list[str]:
    """Chỉ các đoạn trực tiếp (block "para") của node, không gồm ô bảng."""
    return [b.get("text", "") for b in node.get("blocks", []) if b.get("kind") == "para"]


def load_baseline() -> dict[str, Any]:
    assert BASELINE_PATH.exists(), f"Thiếu tệp mã băm {BASELINE_PATH}"
    with open(BASELINE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ==============================================================================
# FIXTURES
# ==============================================================================

@pytest.fixture(scope="module")
def gold_raw_bytes() -> bytes:
    assert GOLD_PATH.exists(), f"Thiếu tệp ca vàng {GOLD_PATH}"
    return GOLD_PATH.read_bytes()


@pytest.fixture(scope="module")
def gold_cases(gold_raw_bytes: bytes) -> list[dict[str, Any]]:
    data = json.loads(gold_raw_bytes.decode("utf-8"))
    assert isinstance(data, list), "tests/gold_set_citations.json phải là một mảng ca"
    return data


@pytest.fixture(scope="module")
def gd1_cases(gold_cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cases = [c for c in gold_cases if str(c.get("id", "")).startswith(GD1_PREFIX)]
    assert cases, "Không có ca GOLD-GD1-* nào trong tệp ca vàng"
    return cases


@pytest.fixture(scope="module")
def canonical_nodes() -> dict[str, dict[str, Any]]:
    nodes: dict[str, dict[str, Any]] = {}
    for doc_id in CORPUS_DOCS:
        path = DOCS_DIR / f"{doc_id}.json"
        assert path.exists(), f"Thiếu canonical JSON {path}; chạy: python scripts/ingest.py --all"
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for n in _walk(data.get("nodes") or []):
            nid = n.get("id") or n.get("canonical_id")
            assert nid and nid not in nodes, f"Mã node rỗng hoặc trùng: {nid!r}"
            nodes[nid] = n
    return nodes


def tai_so_sua_doi() -> list[dict[str, Any]]:
    """Các dòng của tests/gold_set_sua_doi.json theo đúng thứ tự (một ca có thể có nhiều dòng)."""
    return json.loads((ROOT / "tests" / "gold_set_sua_doi.json").read_text(encoding="utf-8"))["ca"]


def theo_chuoi_sua(so_sua: list[dict[str, Any]], ma_ca: str, tu: str, den: str) -> bool:
    """True khi đi được từ mã băm `tu` tới mã băm `den` qua các dòng sửa của ca `ma_ca`, đúng thứ tự,
    mỗi dòng có mã băm cũ bằng mã băm hiện tại của chuỗi (dòng cũ dạng sha256_khoa_gd1/sha256_moi_nhat
    cũng được nhận). Không có dòng nào khớp thì không được coi là sửa hợp lệ."""
    h = tu
    for x in so_sua:
        if x["id"] != ma_ca:
            continue
        cu = x.get("sha256_cu", x.get("sha256_khoa_gd1"))
        moi = x.get("sha256_moi", x.get("sha256_moi_nhat"))
        if cu == h and moi:
            h = moi
    return h == den and h != tu


# ==============================================================================
# 1. KHÓA 133 CA GỐC BẰNG MÃ BĂM (QUY-TAC.md mục 4, E-GD1-01)
# ==============================================================================

class TestBaseline133Locked:
    def test_baseline_file_lists_133_unique_ids(self):
        base = load_baseline()
        entries = base.get("ca", [])
        assert base.get("so_ca") == BASELINE_COUNT, f"so_ca = {base.get('so_ca')}, phải là {BASELINE_COUNT}"
        assert len(entries) == BASELINE_COUNT, f"Tệp mã băm có {len(entries)} dòng, phải là {BASELINE_COUNT}"
        ids = [e["id"] for e in entries]
        assert len(set(ids)) == BASELINE_COUNT, "Mã ca trong tệp mã băm bị trùng"
        for e in entries:
            assert re.fullmatch(r"[0-9a-f]{64}", e.get("sha256", "")), f"Mã băm không hợp lệ cho {e['id']}"

    def test_all_133_ids_exist_once_and_hashes_unchanged(self, gold_cases: list[dict[str, Any]]):
        entries = load_baseline()["ca"]
        id_counts = Counter(c.get("id") for c in gold_cases)
        duplicates = sorted(i for i, n in id_counts.items() if n > 1)
        assert not duplicates, f"Mã ca bị trùng trong tệp ca vàng: {duplicates}"
        by_id = {c.get("id"): c for c in gold_cases}
        missing = [e["id"] for e in entries if e["id"] not in by_id]
        assert not missing, f"Mất ca vàng gốc: {missing}"
        # Ca gốc chỉ được khác mã băm gốc khi có trong tests/gold_set_sua_doi.json (ngoại lệ đã duyệt
        # ở QUY-TAC.md mục 4) VÀ khớp đúng mã băm cũ và mã băm mới đã ghi: mọi sửa khác vẫn bị bắt.
        so_sua = tai_so_sua_doi()
        sua = {x["id"]: x for x in so_sua}
        changed = []
        for e in entries:
            h = case_sha256(by_id[e["id"]])
            if h == e["sha256"]:
                continue
            s = sua.get(e["id"])
            if s and theo_chuoi_sua(so_sua, e["id"], e["sha256"], h):
                continue
            changed.append(e["id"])
        assert not changed, f"Ca vàng gốc bị sửa (mã băm khác, không có trong sổ sửa đổi): {changed}"
        quy_tac = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
        for x in so_sua:
            assert x["ngoai_le"] in quy_tac, f"Sửa {x['id']} viện ngoại lệ {x['ngoai_le']} không có trong QUY-TAC.md"

    def test_original_cases_stay_first_in_original_order(self, gold_cases: list[dict[str, Any]]):
        expected_ids = [e["id"] for e in load_baseline()["ca"]]
        actual_ids = [c.get("id") for c in gold_cases[:BASELINE_COUNT]]
        assert actual_ids == expected_ids, "133 ca gốc phải giữ nguyên vị trí đầu tệp; ca mới chỉ được thêm vào cuối"

    def test_gold_file_keeps_original_formatting(self, gold_raw_bytes: bytes, gold_cases: list[dict[str, Any]]):
        expected = json.dumps(gold_cases, ensure_ascii=False, indent=2).replace("\n", "\r\n").encode("utf-8")
        assert gold_raw_bytes == expected, (
            "tests/gold_set_citations.json phải giữ định dạng gốc: indent=2, ensure_ascii=False, "
            "xuống dòng CRLF, không có dòng trống cuối tệp"
        )


# ==============================================================================
# 2. SỐ LƯỢNG TỐI THIỂU (QUY-TAC.md mục 3, C8)
# ==============================================================================

def _nd96_targets_only(case: dict[str, Any]) -> bool:
    targets = case.get("expected_targets") or []
    return bool(targets) and all(t.startswith("ND96-2026-CP::") for t in targets)


class TestGD1MinimumCounts:
    def test_at_least_10_nd_cp_cases_with_6_validated_nd96_and_2_external(self, gd1_cases: list[dict[str, Any]]):
        ndcp = [c for c in gd1_cases if "NĐ-CP" in c["span"]]
        to_nd96 = [c for c in ndcp if c["expected_status"] == "VALIDATED" and _nd96_targets_only(c)]
        external = [c for c in ndcp if c["expected_status"] == "UNRESOLVED" and ND96_NUMBER not in c["span"]]
        assert len(ndcp) >= 10, f"Chỉ có {len(ndcp)} ca GĐ1 có 'NĐ-CP' trong span (cần >= 10)"
        assert len(to_nd96) >= 6, f"Chỉ có {len(to_nd96)} ca 'NĐ-CP' VALIDATED trỏ ND96-2026-CP (cần >= 6)"
        assert len(external) >= 2, f"Chỉ có {len(external)} ca 'NĐ-CP' ngoài corpus UNRESOLVED (cần >= 2)"
        assert len({c["source_doc"] for c in ndcp}) >= 2, "Ca 'NĐ-CP' phải lấy từ hơn một văn bản nguồn"

    def test_nd_cp_cases_to_nd96_carry_full_number(self, gd1_cases: list[dict[str, Any]]):
        """Ca 'NĐ-CP' trỏ NĐ 96 phải chứa nguyên số hiệu, để đột biến bỏ chữ 'Đ' (C9) làm ca hỏng."""
        offenders = [
            c["id"] for c in gd1_cases
            if "NĐ-CP" in c["span"]
            and any(t.startswith("ND96-2026-CP::") for t in c["expected_targets"])
            and ND96_NUMBER not in c["span"]
        ]
        assert not offenders, f"Ca trỏ ND96 nhưng span thiếu '{ND96_NUMBER}': {offenders}"

    def test_tt55_cases_total_at_least_40(self, gold_cases: list[dict[str, Any]]):
        total = sum(1 for c in gold_cases if c.get("source_doc") == "TT55-2026-BTC")
        assert total >= 40, f"Chỉ có {total} ca nguồn TT55-2026-BTC (cần >= 40, tính cả 8 ca gốc)"

    def test_tt55_gd1_cases_spread_over_categories(self, gd1_cases: list[dict[str, Any]]):
        tt55 = [c for c in gd1_cases if c["source_doc"] == "TT55-2026-BTC"]
        cats = Counter(c["category"] for c in tt55)
        for cat in ("POSITIVE", "SAME_DOC_DEFAULT", "UNRESOLVED", "NEGATIVE"):
            assert cats[cat] >= 1, f"Ca GĐ1 nguồn TT55 thiếu loại {cat}: {dict(cats)}"
        target_docs = {
            t.split("::")[0] for c in tt55 if c["category"] == "POSITIVE" for t in c["expected_targets"]
        }
        missing = {"TT55-2026-BTC", "ND96-2026-CP", "L143-2025-QH15"} - target_docs
        assert not missing, f"Ca POSITIVE nguồn TT55 chưa có đích tới: {sorted(missing)}"

    def test_at_least_5_table_cell_cases(self, gd1_cases: list[dict[str, Any]]):
        n_table = sum(1 for c in gd1_cases if "o_bang" in c)
        assert n_table >= 5, f"Chỉ có {n_table} ca trong ô bảng (cần >= 5)"

    def test_both_splits_present_and_roughly_balanced(self, gd1_cases: list[dict[str, Any]]):
        splits = Counter(c["split"] for c in gd1_cases)
        assert set(splits) <= {"dev", "holdout"}, f"split lạ: {dict(splits)}"
        assert splits["dev"] >= 1 and splits["holdout"] >= 1, f"Thiếu một split: {dict(splits)}"
        total = len(gd1_cases)
        assert min(splits["dev"], splits["holdout"]) >= 0.4 * total, f"Hai split lệch quá nhiều: {dict(splits)}"


# ==============================================================================
# 3. TỪNG CA GĐ1: LƯỢC ĐỒ, NGUYÊN VĂN, ĐÍCH TỒN TẠI
# ==============================================================================

class TestGD1CaseIntegrity:
    def test_schema_status_and_targets_shape(self, gd1_cases: list[dict[str, Any]]):
        for c in gd1_cases:
            cid = c.get("id")
            for k in REQUIRED_KEYS:
                assert k in c, f"{cid}: thiếu trường {k}"
            assert re.fullmatch(r"GOLD-GD1-\d{3}", cid), f"{cid}: sai dạng mã ca"
            assert c["category"] in CATEGORY_STATUS, f"{cid}: category lạ {c['category']!r}"
            assert c["expected_status"] == CATEGORY_STATUS[c["category"]], f"{cid}: expected_status không khớp category"
            assert c["split"] in ("dev", "holdout"), f"{cid}: split lạ {c['split']!r}"
            assert c["source_doc"] in CORPUS_DOCS, f"{cid}: source_doc lạ"
            assert c["source_node"].split("::")[0] == c["source_doc"], f"{cid}: source_node không thuộc source_doc"
            assert c["mention_text"] == c["span"], f"{cid}: mention_text phải bằng span"
            targets = c["expected_targets"]
            assert isinstance(targets, list), f"{cid}: expected_targets phải là mảng"
            assert len(set(targets)) == len(targets), f"{cid}: đích bị trùng"
            if c["category"] in ("POSITIVE", "SAME_DOC_DEFAULT"):
                assert targets, f"{cid}: {c['category']} phải có đích"
            else:
                assert targets == [], f"{cid}: {c['category']} không được có đích"
            if "o_bang" in c:
                ob = c["o_bang"]
                assert isinstance(ob, dict) and set(ob) == set(O_BANG_KEYS), f"{cid}: o_bang phải có đúng {O_BANG_KEYS}"
                for k in O_BANG_KEYS:
                    assert isinstance(ob[k], int) and ob[k] >= 0, f"{cid}: o_bang.{k} phải là số nguyên >= 0"

    def test_can_cu_is_non_empty(self, gd1_cases: list[dict[str, Any]]):
        empty = [c.get("id") for c in gd1_cases if not isinstance(c.get("can_cu"), str) or not c["can_cu"].strip()]
        assert not empty, f"Ca thiếu căn cứ (can_cu): {empty}"

    def test_source_nodes_exist(self, gd1_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]):
        missing = [(c["id"], c["source_node"]) for c in gd1_cases if c["source_node"] not in canonical_nodes]
        assert not missing, f"source_node không có trong canonical JSON: {missing}"

    def test_expected_targets_exist(self, gd1_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]):
        missing = [(c["id"], t) for c in gd1_cases for t in c["expected_targets"] if t not in canonical_nodes]
        assert not missing, f"Đích không có trong canonical JSON: {missing}"

    def test_non_table_cases_verbatim_and_span_unique_in_node(
        self, gd1_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]
    ):
        for c in gd1_cases:
            if "o_bang" in c:
                continue
            cid, ctx, span = c["id"], c["context_sentence"], c["span"]
            node = canonical_nodes[c["source_node"]]
            assert ctx.strip() and span.strip(), f"{cid}: context_sentence/span rỗng"
            assert span in ctx, f"{cid}: span không nằm trong context_sentence"
            assert any(ctx in t for t in node_para_texts(node)), (
                f"{cid}: context_sentence không nằm nguyên văn trong một đoạn của {c['source_node']} "
                "(ca trong ô bảng phải có o_bang)"
            )
            count = sum(t.count(span) for t in node_all_texts(node))
            assert count == 1, f"{cid}: span xuất hiện {count} lần trong node, phải đúng 1 lần"

    def test_table_cell_cases_point_to_exact_cell_paragraph(
        self, gd1_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]
    ):
        for c in gd1_cases:
            if "o_bang" not in c:
                continue
            cid, ob = c["id"], c["o_bang"]
            assert not re.search(r"::T\d+$", c["source_node"]), f"{cid}: source_node phải là node chứa bảng, không phải mã bảng"
            node = canonical_nodes[c["source_node"]]
            blocks = node.get("blocks", [])
            assert ob["block"] < len(blocks), f"{cid}: o_bang.block vượt số block"
            table = blocks[ob["block"]]
            assert table.get("kind") == "table", f"{cid}: block {ob['block']} không phải bảng"
            assert str(table.get("id", "")).startswith(c["source_node"] + "::T"), f"{cid}: bảng không thuộc source_node"
            rows = table.get("rows", [])
            assert ob["row"] < len(rows), f"{cid}: o_bang.row vượt số hàng"
            cells = rows[ob["row"]].get("cells", [])
            assert ob["col"] < len(cells), f"{cid}: o_bang.col vượt số ô của hàng"
            cell_blocks = cells[ob["col"]].get("blocks", [])
            assert ob["cell_block"] < len(cell_blocks), f"{cid}: o_bang.cell_block vượt số đoạn trong ô"
            para = cell_blocks[ob["cell_block"]]
            assert para.get("kind") == "para", f"{cid}: đoạn trong ô không phải para"
            cell_text = para.get("text", "")
            assert c["context_sentence"] in cell_text, f"{cid}: context_sentence không nằm nguyên văn trong đoạn của ô"
            assert c["span"] in c["context_sentence"], f"{cid}: span không nằm trong context_sentence"
            assert cell_text.count(c["span"]) == 1, f"{cid}: span phải xuất hiện đúng 1 lần trong đoạn của ô"
            # Siết thêm: span duy nhất trong cả node để phép tra (source_node, span) của Gate 3 không lẫn sang ô khác.
            node_count = sum(t.count(c["span"]) for t in node_all_texts(node))
            assert node_count == 1, f"{cid}: span xuất hiện {node_count} lần trong node, phải đúng 1 lần"


# ==============================================================================
# 4. CA CŨ CÓ NGỮ CẢNH KHÔNG LẤY TỪ VĂN BẢN (K3, 25/10/2026) — CHỈ ĐƯỢC GIẢM
# ==============================================================================
# 22 ca của Project 7 dùng câu ngữ cảnh tự đặt (không có nguyên văn trong nút nguồn). Phần lớn là ca
# NEGATIVE, đạt chỉ vì không có gì để xếp sai. Danh sách bị khóa: không ca nào khác được như vậy;
# khi viết lại một ca trên văn bản thật thì bỏ ca đó khỏi danh sách (vấn đề mở GĐ2).
CA_NGU_CANH_TU_DAT = {
    "GOLD-NEG-001", "GOLD-NEG-002", "GOLD-NEG-003", "GOLD-NEG-004", "GOLD-NEG-005", "GOLD-NEG-006",
    "GOLD-NEG-007", "GOLD-NEG-008", "GOLD-NEG-009", "GOLD-NEG-010", "GOLD-NEG-011", "GOLD-NEG-012",
    "GOLD-NEG-013", "GOLD-NEG-014", "GOLD-NEG-015", "GOLD-NEG-016", "GOLD-NEG-017", "GOLD-NEG-018",
    "GOLD-NEG-019", "GOLD-NEG-020", "GOLD-POS-041", "GOLD-SDD-032",
}


def test_moi_ca_ngoai_bang_co_ngu_canh_nguyen_van_tru_danh_sach_khoa(
    gold_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]
):
    tu_dat = []
    for c in gold_cases:
        if "o_bang" in c:
            continue
        node = canonical_nodes.get(c["source_node"])
        texts = node_all_texts(node) if node else []
        if not any(c["context_sentence"] in t for t in texts) and c["context_sentence"] not in "\n".join(texts):
            tu_dat.append(c["id"])
    ngoai = sorted(set(tu_dat) - CA_NGU_CANH_TU_DAT)
    assert not ngoai, f"Ca có ngữ cảnh không lấy nguyên văn từ văn bản, ngoài danh sách khóa: {ngoai}"


# ==============================================================================
# 5. KHÓA TOÀN BỘ CA VÀNG KHI ĐÓNG GĐ1; CẤM CA TRÙNG (K1, 25/10/2026)
# ==============================================================================

def test_toan_bo_ca_vang_khoa_ma_bam_gd1(gold_cases: list[dict[str, Any]]):
    khoa = json.loads((ROOT / "tests" / "gold_set_khoa_gd1.json").read_text(encoding="utf-8"))["ca"]
    so_sua = tai_so_sua_doi()
    sua = {x["id"]: x for x in so_sua}
    by_id = {c.get("id"): c for c in gold_cases}
    mat = [e["id"] for e in khoa if e["id"] not in by_id]
    assert not mat, f"Mất ca vàng đã khóa ở GĐ1: {mat}"
    doi = [e["id"] for e in khoa if case_sha256(by_id[e["id"]]) != e["sha256"]
           and not (e["id"] in sua and theo_chuoi_sua(so_sua, e["id"], e["sha256"], case_sha256(by_id[e["id"]])))]
    assert not doi, f"Ca vàng đã khóa ở GĐ1 bị sửa mà không ghi sổ sửa đổi: {doi}"


def test_khong_co_ca_vang_trung(gold_cases: list[dict[str, Any]]):
    def khoa(c):
        return (c.get("source_node"), c.get("span"), json.dumps(c.get("o_bang"), sort_keys=True),
                c.get("context_sentence"))
    dem = Counter(khoa(c) for c in gold_cases)
    trung = sorted(c["id"] for c in gold_cases if dem[khoa(c)] > 1)
    assert not trung, f"Ca vàng trùng (cùng nút, đoạn, vị trí ô, ngữ cảnh): {trung}"


# ==============================================================================
# 6. CÂU MỞ 8 (GĐ2b, L6d): 22 CA NGUYÊN VĂN THAY 22 CA NGỮ CẢNH TỰ ĐẶT
# ==============================================================================
# Ca cũ giữ nguyên (QUY-TAC §2.2), đánh dấu bằng trường `thay_cho` của ca mới. Khóa băm ở
# tests/gold_set_khoa_nv.json (anh Dũng duyệt 03/11/2026, khóa trước lần chạy đầu của máy).

def _kiem_ca_nv(gold_cases, canonical_nodes, khoa) -> list[str]:
    loi: list[str] = []
    by_id = {c.get("id"): c for c in gold_cases}
    nv = [c for c in gold_cases if str(c.get("id", "")).startswith("GOLD-NV-")]
    if len(nv) != khoa["so_ca"] or len(khoa["ca"]) != khoa["so_ca"]:
        loi.append(f"{len(nv)} ca GOLD-NV, khóa ghi {khoa['so_ca']}")
    for e in khoa["ca"]:
        c = by_id.get(e["id"])
        if c is None:
            loi.append(f"mất {e['id']}")
            continue
        if case_sha256(c) != e["sha256"]:
            loi.append(f"{e['id']} bị sửa sau khi khóa")
        if c.get("thay_cho") != e["thay_cho"]:
            loi.append(f"{e['id']}: thay_cho {c.get('thay_cho')} ≠ khóa {e['thay_cho']}")
        cu = by_id.get(e["thay_cho"])
        if cu is None or e["thay_cho"] not in CA_NGU_CANH_TU_DAT:
            loi.append(f"{e['id']}: {e['thay_cho']} không phải ca ngữ cảnh tự đặt còn giữ")
            continue
        if (c["category"], c["expected_status"], c["reason"], c["split"]) != (
                cu["category"], cu["expected_status"], cu["reason"], cu["split"]):
            loi.append(f"{e['id']}: khác loại, trạng thái, lý do hoặc split của {e['thay_cho']}")
        node = canonical_nodes.get(c["source_node"])
        texts = node_all_texts(node) if node else []
        if not any(c["context_sentence"] in t for t in texts):
            loi.append(f"{e['id']}: câu ngữ cảnh không có nguyên văn trong {c['source_node']}")
        if c["span"] not in c["context_sentence"] or c["span"] != c["mention_text"]:
            loi.append(f"{e['id']}: span không nằm trong câu ngữ cảnh")
        thieu = [t for t in c["expected_targets"] if t not in canonical_nodes]
        if thieu:
            loi.append(f"{e['id']}: đích không có thật {thieu}")
    thay = sorted(e["thay_cho"] for e in khoa["ca"])
    if thay != sorted(CA_NGU_CANH_TU_DAT):
        loi.append(f"ca tự đặt chưa có ca thay hoặc thay hai lần: {sorted(set(CA_NGU_CANH_TU_DAT) ^ set(thay))}")
    return loi


def _khoa_nv() -> dict[str, Any]:
    return json.loads((ROOT / "tests" / "gold_set_khoa_nv.json").read_text(encoding="utf-8"))


def test_ca_vang_nguyen_van_thay_ca_tu_dat_du_va_khop_khoa(
    gold_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]]
):
    khoa = _khoa_nv()
    assert khoa.get("nguoi_duyet") and khoa.get("ngay_duyet"), "khóa ca NV phải ghi người duyệt"
    assert not _kiem_ca_nv(gold_cases, canonical_nodes, khoa)


@pytest.mark.parametrize("dot_bien", ["sua_dap_an", "bo_ca", "doi_thay_cho", "cau_tu_dat"])
def test_dot_bien_ca_vang_nguyen_van_thay_ca_tu_dat(
    gold_cases: list[dict[str, Any]], canonical_nodes: dict[str, dict[str, Any]], dot_bien: str
):
    import copy
    ca = copy.deepcopy(gold_cases)
    nv = [c for c in ca if c["id"].startswith("GOLD-NV-")]
    if dot_bien == "sua_dap_an":
        nv[0]["expected_status"] = "VALIDATED"
    elif dot_bien == "bo_ca":
        ca.remove(nv[-1])
    elif dot_bien == "doi_thay_cho":
        nv[1]["thay_cho"] = nv[0]["thay_cho"]
    else:
        nv[2]["context_sentence"] = nv[2]["context_sentence"] + " (thêm chữ)"
    assert _kiem_ca_nv(ca, canonical_nodes, _khoa_nv())
