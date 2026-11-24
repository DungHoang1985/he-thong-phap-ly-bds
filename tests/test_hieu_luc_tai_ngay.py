"""tests/test_hieu_luc_tai_ngay.py
Hiệu lực cấp văn bản tại ngày X (scripts/hieu_luc.py, cổng GĐ2a A4). Kiểm quy tắc trên thẻ giả (không chạm thư viện),
các ca đột biến (đổi ngày, xóa tình trạng, thẻ rút gọn, bỏ quan hệ thay thế → kết quả phải đổi), và máy so ca khóa băm:
sửa 1 byte tệp ca sau khi khóa, thiếu người duyệt, thiếu ca, đáp án sai → không đạt.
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

import scripts.hieu_luc as hl


def the(**kw):
    t = {"so_hieu": "1/2026/NĐ-CP", "loai": "Nghị định", "co_quan": "Chính phủ", "doc_id": "ND1-2026-CP",
         "ngay_hieu_luc": "2026-03-01", "ngay_het_hieu_luc": "", "tinh_trang": "còn hiệu lực", "ngay_kiem_tra": "2026-10-25",
         "bac_nguon": "1", "thay_the": [], "bi_thay_the_boi": [], "du_kien": ""}
    t.update(kw)
    return t


def bo(*ts):
    return {t["doc_id"]: t for t in ts}


X = "2026-10-25"


def test_con_hieu_luc_theo_the():
    r = hl.tai_ngay("ND1-2026-CP", X, bo(the()))
    assert (r["co_the"], r["tinh_trang"], r["tu_ngay"], r["co_the_trich_dan"]) == (True, "còn hiệu lực", "2026-03-01", True)


def test_khong_co_the_la_chua_du_co_so():
    r = hl.tai_ngay("ND9-2020-CP", X, bo(the()))
    assert r["co_the"] is False and r["tinh_trang"] == hl.CHUA_DU and r["tu_ngay"] == ""
    assert r["co_the_trich_dan"] is False and r["co_du_kien"] is False


def test_doc_id_sai_quy_tac_bi_tu_choi():
    with pytest.raises(Exception):
        hl.tai_ngay("ND9-2020", X, bo(the()))


def test_dot_bien_ngay_het_hieu_luc_truoc_x():
    r = hl.tai_ngay("ND1-2026-CP", X, bo(the(ngay_het_hieu_luc="2026-10-25")))
    assert r["tinh_trang"] == "hết hiệu lực" and r["tu_ngay"] == "2026-10-25"
    r2 = hl.tai_ngay("ND1-2026-CP", X, bo(the(ngay_het_hieu_luc="2026-10-26")))
    assert r2["tinh_trang"] == "còn hiệu lực"


def test_dot_bien_ngay_hieu_luc_sau_x():
    r = hl.tai_ngay("ND1-2026-CP", X, bo(the(ngay_hieu_luc="2026-10-26")))
    assert r["tinh_trang"] == "chưa hiệu lực" and r["tu_ngay"] == ""


@pytest.mark.parametrize("sua", [{"tinh_trang": ""}, {"ngay_kiem_tra": ""}, {"ngay_hieu_luc": ""}])
def test_dot_bien_thieu_du_lieu_la_chua_du_co_so(sua):
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(**sua)))["tinh_trang"] == hl.CHUA_DU


def test_het_hieu_luc_mot_phan_theo_the():
    r = hl.tai_ngay("ND1-2026-CP", X, bo(the(tinh_trang="hết hiệu lực một phần")))
    assert r["tinh_trang"] == "hết hiệu lực một phần" and r["tu_ngay"] == "2026-03-01"


def test_the_het_hieu_luc_tra_ngay_truoc_khi_het_cau_48():
    """Câu mở 48 (24/11/2026): thẻ ghi «hết hiệu lực» kèm ngày hết sau X, ngày hiệu lực ≤ X → còn hiệu lực tại X."""
    t = the(tinh_trang="hết hiệu lực", ngay_hieu_luc="2021-03-26", ngay_het_hieu_luc="2026-03-01")
    r = hl.tai_ngay("ND1-2026-CP", "2025-10-01", bo(t))
    assert (r["tinh_trang"], r["tu_ngay"]) == ("còn hiệu lực", "2021-03-26")
    assert hl.tai_ngay("ND1-2026-CP", "2026-03-01", bo(t))["tinh_trang"] == "hết hiệu lực"
    assert hl.tai_ngay("ND1-2026-CP", "2021-03-25", bo(t))["tinh_trang"] == "chưa hiệu lực"


@pytest.mark.parametrize("sua", [{"ngay_het_hieu_luc": ""}, {"ngay_kiem_tra": ""}, {"ngay_hieu_luc": ""}])
def test_dot_bien_the_het_hieu_luc_thieu_du_lieu_cau_48(sua):
    """Thiếu ngày hết, ngày kiểm tra hoặc ngày hiệu lực → vẫn CHƯA ĐỦ CƠ SỞ (không đoán)."""
    t = the(tinh_trang="hết hiệu lực", ngay_hieu_luc="2021-03-26", ngay_het_hieu_luc="2026-03-01")
    t.update(sua)
    assert hl.tai_ngay("ND1-2026-CP", "2025-10-01", bo(t))["tinh_trang"] == hl.CHUA_DU


def test_dot_bien_the_rut_gon_khong_trich_dan():
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(loai_the="rút gọn")))["co_the_trich_dan"] is False
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(bac_nguon="")))["co_the_trich_dan"] is False
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(bac_nguon="8")))["co_the_trich_dan"] is False


def test_dot_bien_du_kien():
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(du_kien="Từ 01/3/2027 bị sửa")))["co_du_kien"] is True
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the()))["co_du_kien"] is False


def test_thay_the_hai_chieu_va_dot_bien():
    moi = the(so_hieu="2/2026/NĐ-CP", doc_id="ND2-2026-CP", thay_the=["1/2025/NĐ-CP", "1/2026/NĐ-CP"])
    cu = the(ngay_het_hieu_luc="2026-05-01")
    assert hl.tai_ngay("ND1-2026-CP", X, bo(cu, moi))["thay_the_boi"] == ["ND2-2026-CP"]
    # văn bản không có thẻ vẫn tìm được văn bản thay thế có thẻ
    assert hl.tai_ngay("ND1-2025-CP", X, bo(cu, moi))["thay_the_boi"] == ["ND2-2026-CP"]
    # chiều bi_thay_the_boi
    cu2 = the(bi_thay_the_boi=["2/2026/NĐ-CP"])
    moi2 = the(so_hieu="2/2026/NĐ-CP", doc_id="ND2-2026-CP")
    assert hl.tai_ngay("ND1-2026-CP", X, bo(cu2, moi2))["thay_the_boi"] == ["ND2-2026-CP"]
    # đột biến: bỏ quan hệ → rỗng; số hiệu trỏ văn bản không có thẻ bị bỏ
    assert hl.tai_ngay("ND1-2026-CP", X, bo(cu, the(so_hieu="2/2026/NĐ-CP", doc_id="ND2-2026-CP")))["thay_the_boi"] == []
    assert hl.tai_ngay("ND1-2026-CP", X, bo(the(bi_thay_the_boi=["7/2026/NĐ-CP"])))["thay_the_boi"] == []


# ------------------------------------------------------------------ máy so ca khóa băm

def _dung_ca(tmp: Path, cac_the, so=20):
    ca = []
    for i in range(so):
        r = hl.tai_ngay("ND1-2026-CP", X, cac_the)
        ca.append({"ma": f"A4-{i + 1:02d}", "doc_id": "ND1-2026-CP", "ngay": X,
                   "dap_an": {k: r[k] for k in hl.TRUONG_SO}})
    p = tmp / "ca.json"
    p.write_text(json.dumps({"ca": ca}, ensure_ascii=False), encoding="utf-8")
    k = tmp / "khoa.json"
    k.write_text(json.dumps({"sha256": hl.sha256_tep(p), "nguoi_duyet": "Dũng", "ngay_duyet": X,
                             "khoa_luc": "2026-10-25T18:00:00+07:00", "nguoi_viet": "tác tử viết mù"}), encoding="utf-8")
    return p, k


def test_kiem_ca_dat(tmp_path):
    t = bo(the())
    p, k = _dung_ca(tmp_path, t)
    bc = hl.kiem_ca(p, k, t)
    assert bc["dat"] and bc["so_dat"] == 20 and bc["khoa_khop"]


def test_dot_bien_sua_tep_ca_sau_khi_khoa(tmp_path):
    t = bo(the())
    p, k = _dung_ca(tmp_path, t)
    p.write_bytes(p.read_bytes() + b" ")
    bc = hl.kiem_ca(p, k, t)
    assert not bc["dat"] and not bc["khoa_khop"]


def test_dot_bien_thieu_nguoi_duyet(tmp_path):
    t = bo(the())
    p, k = _dung_ca(tmp_path, t)
    d = json.loads(k.read_text(encoding="utf-8"))
    d["nguoi_duyet"] = ""
    k.write_text(json.dumps(d), encoding="utf-8")
    assert not hl.kiem_ca(p, k, t)["dat"]


def test_dot_bien_thieu_ca(tmp_path):
    t = bo(the())
    p, k = _dung_ca(tmp_path, t, so=19)
    assert not hl.kiem_ca(p, k, t)["dat"]


def test_dot_bien_the_doi_sau_khi_khoa(tmp_path):
    t = bo(the())
    p, k = _dung_ca(tmp_path, t)
    t2 = copy.deepcopy(t)
    t2["ND1-2026-CP"]["ngay_het_hieu_luc"] = "2026-06-01"
    bc = hl.kiem_ca(p, k, t2)
    assert not bc["dat"] and bc["so_dat"] == 0
    assert bc["ca"][0]["lech"]["tinh_trang"] == {"dap_an": "còn hiệu lực", "may": "hết hiệu lực"}
