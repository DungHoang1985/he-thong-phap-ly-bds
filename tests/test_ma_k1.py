"""tests/test_ma_k1.py
Kiểm thử quy tắc mã văn bản K1 (KHO-02 1.4.0 mục 14; quyết định L0 25/10/2026) và việc đọc thư viện.

- Hàm duy nhất `scripts/ids.py` đổi số hiệu ↔ doc_id ↔ thư mục.
- Mọi thẻ văn bản trong thư viện: doc_id, tên thư mục khớp hàm; thẻ là căn cứ khi khác nhau.
- Mọi doc_id trong registry.json, metadata.json theo quy tắc K1 (bài học L0).
- Ca đột biến: thẻ sai doc_id, mã kiểu cũ, mã viết thường, tỉnh lạ, loại lạ → bị bắt.

Cần thư viện: biến môi trường THU_VIEN_VBPL hoặc thu_vien.duong_dan trong ingest_rules.json.
Không có thư viện là KHÔNG ĐẠT (không bỏ qua), vì đường ống đọc văn bản từ thư viện (A1).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import ids
import thu_vien


@pytest.fixture(scope="module")
def cac_the() -> dict[str, dict]:
    return thu_vien.doc_tat_ca_the()


# ------------------------------------------------------------------ 1. số hiệu → doc_id → thư mục

VI_DU_QUY_CHE = [
    # (số hiệu, loại, địa giới, doc_id, thư mục) — ví dụ trong KHO-02 mục 14 và quyết định L0
    ("143/2025/QH15", "Luật", "toàn quốc", "L143-2025-QH15", "143-2025-QH15"),
    ("96/2026/NĐ-CP", "Nghị định", "toàn quốc", "ND96-2026-CP", "96-2026-ND-CP"),
    ("55/2026/TT-BTC", "Thông tư", "toàn quốc", "TT55-2026-BTC", "55-2026-TT-BTC"),
    ("05/2026/TTLT-BTC-BXD", "Thông tư liên tịch", "toàn quốc", "TTLT05-2026-BTC-BXD", "05-2026-TTLT-BTC-BXD"),
    ("12/2026/QĐ-TTg", "Quyết định", "toàn quốc", "QD12-2026-TTG", "12-2026-QD-TTG"),
    ("12/2026/QĐ-UBND", "Quyết định", "Hà Nội", "QD12-2026-UBND-HN", "12-2026-QD-UBND"),
    ("08/2026/NQ-HĐND", "Nghị quyết", "Thành phố Hồ Chí Minh", "NQ08-2026-HDND-HCM", "08-2026-NQ-HDND"),
    ("03/2021/TT-BKHĐT", "Thông tư", "toàn quốc", "TT03-2021-BKHDT", "03-2021-TT-BKHDT"),
    ("39/2019/QH14", "Luật", "toàn quốc", "L39-2019-QH14", "39-2019-QH14"),
    ("30/2020/NĐ-CP", "Nghị định", "toàn quốc", "ND30-2020-CP", "30-2020-ND-CP"),
    ("07/2026/QĐ-UBND", "Quyết định", "Đồng Nai", "QD07-2026-UBND-DNAI", "07-2026-QD-UBND"),
    ("07/2026/QĐ-UBND", "Quyết định", "Cần Thơ", "QD07-2026-UBND-CT", "07-2026-QD-UBND"),
]


@pytest.mark.parametrize("so_hieu,loai,dia_gioi,doc_id,thu_muc", VI_DU_QUY_CHE)
def test_doc_id_va_thu_muc_theo_vi_du_quy_che(so_hieu, loai, dia_gioi, doc_id, thu_muc):
    assert ids.doc_id_tu_so_hieu(so_hieu, loai, dia_gioi) == doc_id
    assert ids.thu_muc_tu_so_hieu(so_hieu) == thu_muc
    assert ids.thu_muc_tu_doc_id(doc_id) == thu_muc
    assert ids.la_doc_id_hop_le(doc_id)


def test_cong_van_khong_co_nam_dung_nam_ban_hanh():
    assert ids.doc_id_tu_so_hieu("1234/BXD-QLN", "Công văn", nam_ban_hanh="2026-05-01") == "CV1234-2026-BXD-QLN"
    assert ids.thu_muc_tu_so_hieu("1234/BXD-QLN", "2026") == "1234-2026-BXD-QLN"
    assert ids.thu_muc_tu_doc_id("CV1234-2026-BXD-QLN") == "1234-2026-BXD-QLN"
    with pytest.raises(ValueError):
        ids.doc_id_tu_so_hieu("1234/BXD-QLN", "Công văn")


def test_hau_to_trung_ma():
    assert ids.doc_id_tu_so_hieu("1234/BXD-QLN", "Công văn", nam_ban_hanh="2026", hau_to="2") == "CV1234-2026-BXD-QLN-2"
    assert ids.phan_tich_doc_id("CV1234-2026-BXD-QLN-2")["hau_to"] == "2"


def test_phan_tich_doc_id():
    assert ids.phan_tich_doc_id("QD12-2026-UBND-HN") == {
        "ma_loai": "QD", "so": "12", "nam": "2026", "co_quan": "UBND", "ma_tinh": "HN", "hau_to": None}
    assert ids.phan_tich_doc_id("L143-2025-QH15")["ma_tinh"] is None


@pytest.mark.parametrize("xau", [  # [giữ mã cũ]
    "L143-2025", "ND96-2026", "TT55-2026", "LDTC", "LDN-2020", "LKDBDS-2023",   # mã kiểu cũ Project 7
    "nd96-2026-cp", "ND96-2026-cp", "ND96_2026_CP", "ND96-26-CP", "96-2026-ND-CP",  # sai hình thức
    "X1-2026-CP", "QD12-2026-UBND-XYZ-", "", "L143-2025-QH15::D1",
])  # [hết giữ mã cũ]
def test_ma_khong_hop_le_bi_bat(xau):
    assert not ids.la_doc_id_hop_le(xau)
    with pytest.raises(ValueError):
        ids.kiem_doc_id(xau)


def test_loai_la_va_tinh_la_bi_bat():
    with pytest.raises(ValueError):
        ids.doc_id_tu_so_hieu("01/2026/QĐ-UBND", "Quyết định", "Lâm Đồng")
    with pytest.raises(ValueError):
        ids.doc_id_tu_so_hieu("01/2026/KL-BXD", "Kết luận")
    with pytest.raises(ValueError):
        ids.phan_tich_so_hieu("Luật Đầu tư")


def test_bang_ma_cu_chi_tro_ma_hop_le_va_khong_trung():
    assert len(set(ids.MA_CU.values())) == len(ids.MA_CU)
    for cu, moi in ids.MA_CU.items():
        assert not ids.la_doc_id_hop_le(cu), cu
        assert ids.la_doc_id_hop_le(moi), moi
    # [giữ mã cũ]
    assert ids.MA_CU["L143-2025"] == "L143-2025-QH15"
    assert ids.MA_CU["LDTC"] == "L39-2019-QH14"
    # [hết giữ mã cũ]


def test_neo_html_tach_dung_doc_id_co_co_quan_va_tinh():
    for did in ("L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC", "QD12-2026-UBND-DNAI", "NQ08-2026-HDND-CT",
                "TT03-2021-BKHDT", "CV1234-2026-BXD-QLN"):
        cid = ids.make_canonical_id(did, article="12", clause="4", point="đ")
        p = ids.parse_anchor(ids.to_anchor(cid))
        assert p["doc_id"] == did, (did, p)
        assert (p["article"], p["clause"], p["point"]) == ("12", "4", "đ")
        assert ids.parse_anchor(ids.to_anchor(ids.make_id(did, "TRL")))["doc_id"] == did
        assert ids.parse_anchor(ids.to_anchor(ids.make_id(did, "PL-II")))["doc_id"] == did


# ------------------------------------------------------------------ 2. thẻ thư viện là căn cứ

def test_thu_vien_doc_duoc_va_co_the(cac_the):
    assert cac_the, "thư viện không có thẻ"
    for did in ("L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC"):
        assert did in cac_the, f"thiếu thẻ {did} trong thư viện"


def test_moi_the_doc_id_khop_ham_va_hop_le(cac_the):
    lech = []
    for did, the in cac_the.items():
        tinh = ids.doc_id_tu_the(the)
        if tinh != did or not ids.la_doc_id_hop_le(did):
            lech.append((did, tinh, str(the["_tep"])))
    assert not lech, f"doc_id trong thẻ khác hàm (thẻ là căn cứ; sửa hàm hoặc lập phiếu): {lech}"


def test_moi_the_thu_muc_khop_ham(cac_the):
    lech = []
    for did, the in cac_the.items():
        tm = Path(the["_tep"]).parent.name
        tu_so_hieu = ids.thu_muc_tu_so_hieu(the["so_hieu"], the.get("ngay_ban_hanh") or None)
        tu_doc_id = ids.thu_muc_tu_doc_id(did)
        if not (tm == tu_so_hieu == tu_doc_id):
            lech.append((did, tm, tu_so_hieu, tu_doc_id))
    assert not lech, f"tên thư mục khác hàm: {lech}"


def test_the_dot_bien_bi_bat(cac_the, tmp_path):
    """Đột biến: chép một thẻ thật, đổi doc_id sang mã kiểu cũ hoặc đổi số hiệu → hàm phải phát hiện."""
    the = dict(cac_the["ND96-2026-CP"])
    # [giữ mã cũ]
    xau = dict(the, doc_id="ND96-2026")
    # [hết giữ mã cũ]
    assert ids.doc_id_tu_the(xau) != xau["doc_id"] and not ids.la_doc_id_hop_le(xau["doc_id"])
    xau2 = dict(the, so_hieu="96/2026/NĐ-BTC")
    assert ids.doc_id_tu_the(xau2) != the["doc_id"]
    xau3 = dict(the, dia_gioi="Hà Nội")
    assert ids.doc_id_tu_the(xau3) == "ND96-2026-CP-HN" != the["doc_id"]
    # Thẻ thiếu trường → kiem_the bắt
    thieu = {k: v for k, v in the.items() if k != "tinh_trang"}
    assert any("tinh_trang" in x for x in thu_vien.kiem_the(thieu))
    # Thẻ đặt sai thư mục → kiem_the bắt
    sai_tm = tmp_path / "dau-tu" / "1-qppl" / "96-2026-ND-CP"
    sai_tm.mkdir(parents=True)
    tep = sai_tm / "khac-ten.md"
    tep.write_text("---\nso_hieu: x\n---\n", encoding="utf-8")
    assert any("khác tên thư mục" in x for x in thu_vien.kiem_the(dict(the, _tep=tep)))


def test_trung_doc_id_o_hai_noi_bi_bat(cac_the, tmp_path, monkeypatch):
    goc2 = tmp_path / "them" / "dau-tu" / "1-qppl" / "96-2026-ND-CP"
    goc2.mkdir(parents=True)
    nguon = Path(cac_the["ND96-2026-CP"]["_tep"])
    (goc2 / nguon.name).write_bytes(nguon.read_bytes())
    with pytest.raises(thu_vien.LoiThuVien, match="hai nơi"):
        thu_vien.doc_tat_ca_the(them=[tmp_path / "them"])


def test_khong_co_thu_vien_la_loi_ro(monkeypatch, tmp_path):
    monkeypatch.setenv(thu_vien.BIEN_MOI_TRUONG, str(tmp_path / "khong-co"))
    with pytest.raises(thu_vien.LoiThuVien, match="Không thấy thư viện"):
        thu_vien.goc_thu_vien()
    with pytest.raises(thu_vien.LoiThuVien, match="thu_vien"):
        thu_vien.cau_hinh({"common": {}})


# ------------------------------------------------------------------ 3. registry, metadata chỉ dùng mã K1

def _doc_ids_trong_cau_hinh() -> list[str]:
    reg = json.loads((ROOT / "data" / "config" / "registry.json").read_text(encoding="utf-8"))
    meta = json.loads((ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8"))
    ra = [d["doc_id"] for d in reg["documents"]]
    for d in reg["documents"]:
        ra += list(d.get("supersedes") or []) + ([d["superseded_by"]] if d.get("superseded_by") else [])
    ra += list(meta.keys()) + [m["document_id"] for m in meta.values()]
    return ra


def test_moi_doc_id_trong_registry_metadata_theo_k1():
    sai = sorted({x for x in _doc_ids_trong_cau_hinh() if not ids.la_doc_id_hop_le(x)})
    assert not sai, f"doc_id không theo quy tắc K1 (bài học L0): {sai}"
