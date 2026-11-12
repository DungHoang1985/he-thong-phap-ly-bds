"""tests/test_gate1_mot_con_so.py
Lỗi S5 của rà soát kiến trúc 12/11/2026: Gate 1 (scripts/validate_structure.py) chấp nhận HAI con số cho NĐ 96
(523 hoặc 520 khoản; 615 hoặc 610 điểm) và TT 55 (182 hoặc 91 mẫu), ghi cứng theo mã văn bản — số khai sai mà cổng
vẫn đạt.

Nay mỗi loại nút chỉ có một con số kỳ vọng: `expected_counts` đếm theo cấu trúc (số nút trong cây). Con số đếm theo
số lần nhắc của bản kiểm đếm GĐ1 được khai riêng ở `dem_theo_so_lan_nhac` (số nhắc = số nút + số nằm ngoài cấu trúc)
và Gate 1 kiểm phép cộng đó. Siết ngưỡng, không nới.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.validate_structure as vs

METADATA = ROOT / "data" / "config" / "metadata.json"
CAU_TRUC = ROOT / "data" / "config" / "cau_truc_van_ban.json"
DOCS = ROOT / "data" / "documents"
LOAI_NUT = {"chapters": "CHAPTER", "sections": "SECTION", "articles": "ARTICLE", "clauses": "CLAUSE",
            "points": "POINT", "appendices": "APPENDIX", "forms": "FORM", "doan": "DOAN"}
# (văn bản, loại nút, số nút trong cây, số đếm theo số lần nhắc mà Gate 1 cũ cũng chấp nhận)
HAI_CON_SO_CU = [("ND96-2026-CP", "clauses", 520, 523), ("ND96-2026-CP", "points", 610, 615),
                 ("TT55-2026-BTC", "forms", 91, 182)]


def doc(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def metadata():
    return doc(METADATA)


def kiem_dem(doc_id: str, meta_entry: dict) -> dict:
    """Chạy riêng phép kiểm số lượng cấu trúc của Gate 1 trên canonical JSON đã dựng."""
    doc_json = doc(DOCS / f"{doc_id}.json")
    v = vs.StructureValidator(doc_id, meta_entry, DOCS / "khong-dung.docx", DOCS / f"{doc_id}.json")
    return v._check_structural_counts(doc_json, {"tables_total": vs.count_tables_recursive(doc_json)})


def dem_nut(doc_id: str) -> dict[str, int]:
    nut = vs.collect_all_nodes(doc(DOCS / f"{doc_id}.json"))
    return {k: sum(1 for n in nut if n.get("type") == loai) for k, loai in LOAI_NUT.items()}


def test_moi_van_ban_so_khai_bang_dung_so_nut_trong_cay(metadata):
    assert len(metadata) >= 18
    for doc_id, m in sorted(metadata.items()):
        that = dem_nut(doc_id)
        for k, so_khai in m["expected_counts"].items():
            if k in that:
                assert so_khai == that[k], f"{doc_id} {k}: khai {so_khai}, cây có {that[k]}"
        kq = kiem_dem(doc_id, m)
        assert kq["status"] == "PASS" and kq["mismatches"] == [], (doc_id, kq)


@pytest.mark.parametrize("doc_id,loai,so_nut,so_nhac", HAI_CON_SO_CU)
def test_dot_bien_con_so_thu_hai_khong_con_duoc_chap_nhan(metadata, doc_id, loai, so_nut, so_nhac):
    assert dem_nut(doc_id)[loai] == so_nut
    assert metadata[doc_id]["expected_counts"][loai] == so_nut  # số khai là số đếm theo cấu trúc
    for sai in (so_nhac, so_nut - 1, so_nut + 1):
        m = copy.deepcopy(metadata[doc_id])
        m["expected_counts"][loai] = sai
        m.pop("dem_theo_so_lan_nhac", None)
        kq = kiem_dem(doc_id, m)
        assert kq["status"] == "FAIL", f"{doc_id} {loai}: khai {sai} mà cây có {so_nut} vẫn đạt"
        assert any(x.startswith(f"{loai}: expected {sai}, got {so_nut}") for x in kq["mismatches"]), kq["mismatches"]


@pytest.mark.parametrize("doc_id,loai,so_nut,so_nhac", HAI_CON_SO_CU)
def test_so_dem_theo_so_lan_nhac_khai_rieng_va_cong_dung(metadata, doc_id, loai, so_nut, so_nhac):
    for nguon in (metadata[doc_id], doc(CAU_TRUC)["van_ban"][doc_id]):
        nhac = nguon["dem_theo_so_lan_nhac"][loai]
        assert nhac["so"] == so_nhac and nhac["ngoai_cau_truc"] == so_nhac - so_nut
        assert nhac["ghi_chu"].strip()
        assert nguon["expected_counts"][loai] == so_nut


@pytest.mark.parametrize("doc_id,loai,so_nut,so_nhac", HAI_CON_SO_CU)
def test_dot_bien_so_dem_theo_so_lan_nhac_cong_sai_bi_bat(metadata, doc_id, loai, so_nut, so_nhac):
    for truong, gia_tri in (("so", so_nhac + 1), ("ngoai_cau_truc", so_nhac - so_nut + 1)):
        m = copy.deepcopy(metadata[doc_id])
        m["dem_theo_so_lan_nhac"][loai][truong] = gia_tri
        kq = kiem_dem(doc_id, m)
        assert kq["status"] == "FAIL" and any("dem_theo_so_lan_nhac" in x for x in kq["mismatches"]), kq
    m = copy.deepcopy(metadata[doc_id])
    m["dem_theo_so_lan_nhac"]["loai_khong_co"] = {"so": 1, "ngoai_cau_truc": 1, "ghi_chu": "x"}
    assert kiem_dem(doc_id, m)["status"] == "FAIL"


def test_gate1_khong_ghi_cung_ma_van_ban_nao():
    ma_nguon = (ROOT / "scripts" / "validate_structure.py").read_text(encoding="utf-8")
    for doc_id in doc(METADATA):
        assert doc_id not in ma_nguon, f"validate_structure.py còn ghi cứng {doc_id}"
