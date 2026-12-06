"""tests/test_tra_cuu.py
Tra nút tại ngày X theo bảng sửa đổi (scripts/tra_cuu.py, cổng GĐ2b B3, B6). Kiểm từng quy tắc trên văn bản giả và
thẻ giả (không chạm thư viện, kho ngữ liệu), các ca đột biến (đổi ngày hiệu lực của hàng, đổi hành động, chuyển hàng
sang nút cha hoặc con, bỏ nút khỏi cây, đổi thẻ → kết quả phải đổi), bản ghép không ghi tệp, nhắc ngày kiểm tra
quá 30 ngày (câu mở 22), và máy so ca khóa băm: sửa 1 byte tệp ca sau khi khóa, thiếu người duyệt, thiếu ca,
một ngày X, đáp án sai → không đạt.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.hieu_luc as hl
import scripts.tra_cuu as tc

A, B = "L1-2024-QH15", "L2-2025-QH15"


def nut(ma, loai, chu="", con=()):
    return {"id": ma, "type": loai, "blocks": [{"kind": "para", "text": chu}] if chu else [], "children": list(con)}


def van_ban_gia(thu_muc: Path) -> Path:
    """Văn bản A: Chương I ⊃ Mục 1 ⊃ Điều 1 (khoản 1 có điểm a, b; khoản 2); Điều 2 ngoài Mục. Văn bản B sửa A."""
    a = {"nodes": [nut(f"{A}::CH-I", "CHAPTER", con=[
        nut(f"{A}::CH-I::SEC-1", "SECTION", con=[
            nut(f"{A}::D1", "ARTICLE", con=[
                nut(f"{A}::D1::K1", "CLAUSE", "1. Khoản một.", con=[
                    nut(f"{A}::D1::K1::P-a", "POINT", "a) Điểm a;"),
                    nut(f"{A}::D1::K1::P-b", "POINT", "b) Điểm b.")]),
                nut(f"{A}::D1::K2", "CLAUSE", "2. Khoản hai.")])]),
        nut(f"{A}::D2", "ARTICLE", con=[nut(f"{A}::D2::K1", "CLAUSE", "1. Điều hai khoản một.")])])]}
    b = {"nodes": [nut(f"{B}::D1", "ARTICLE", con=[
        nut(f"{B}::D1::K1", "CLAUSE", "1. Sửa đổi khoản 2 Điều 1 như sau: “2. Khoản hai mới.”"),
        nut(f"{B}::D1::K2", "CLAUSE", "2. Bãi bỏ Mục 1 Chương I.")])]}
    thu_muc.mkdir(parents=True, exist_ok=True)
    (thu_muc / f"{A}.json").write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
    (thu_muc / f"{B}.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    return thu_muc


def the(doc_id, so_hieu, **kw):
    t = {"so_hieu": so_hieu, "loai": "Luật", "co_quan": "Quốc hội", "doc_id": doc_id, "ngay_hieu_luc": "2024-08-01",
         "ngay_het_hieu_luc": "", "tinh_trang": "còn hiệu lực", "ngay_kiem_tra": "2026-10-31", "bac_nguon": "1",
         "thay_the": [], "bi_thay_the_boi": [], "du_kien": ""}
    t.update(kw)
    return t


def cac_the(**sua_a):
    return {A: the(A, "1/2024/QH15", **sua_a), B: the(B, "2/2025/QH15", ngay_hieu_luc="2025-07-01")}


def hang(nut_bi, hanh_dong, ngay, nut_moi=f"{B}::D1::K1"):
    return {"bang": "2-2025-QH15", "nut": nut_bi, "hanh_dong": hanh_dong, "nut_moi": nut_moi,
            "ngay_hieu_luc": date.fromisoformat(ngay), "ghi_chu": ""}


@pytest.fixture()
def cay(tmp_path):
    return tc.CayNut(van_ban_gia(tmp_path / "documents"))


HANG = [hang(f"{A}::D1::K2", "sửa đổi", "2025-07-01"),
        hang(f"{A}::D1::K1::P-a", "thay cụm từ", "2025-07-01"),
        hang(f"{A}::D2", "bổ sung", "2026-01-01")]


def tra(cay, ma, ngay, h=HANG, **sua_the):
    return tc.tai_ngay(ma, ngay, cay, h, cac_the(**sua_the), hom_nay=date(2026, 11, 3))


# ------------------------------------------------------------------ cây

def test_cay_to_tien_qua_chuong_muc(cay):
    assert cay.to_tien(f"{A}::D1::K1::P-a") == [f"{A}::D1::K1", f"{A}::D1", f"{A}::CH-I::SEC-1", f"{A}::CH-I"]
    assert set(cay.con_chau(f"{A}::CH-I::SEC-1")) == {f"{A}::D1", f"{A}::D1::K1", f"{A}::D1::K1::P-a",
                                                      f"{A}::D1::K1::P-b", f"{A}::D1::K2"}
    assert cay.co(f"{A}::D2::K1") and not cay.co(f"{A}::D9")


# ------------------------------------------------------------------ quy tắc N

def test_nguyen_van_truoc_ngay_hieu_luc_cua_hang(cay):
    r = tra(cay, f"{A}::D1::K2", "2025-06-30")
    assert r["tinh_trang_nut"] == "nguyên văn" and r["sua_doi_ap_dung"] == []
    assert r["sua_doi_chua_hieu_luc"] == [f"{A}::D1::K2|sửa đổi|2025-07-01"]


def test_da_sua_doi_tu_ngay_hieu_luc(cay):
    r = tra(cay, f"{A}::D1::K2", "2025-07-01")
    assert r["tinh_trang_nut"] == "đã sửa đổi" and r["sua_doi_ap_dung"] == [f"{A}::D1::K2|sửa đổi|2025-07-01"]
    assert r["sua_doi_chua_hieu_luc"] == []


def test_sua_mot_phan_khi_thay_cum_tu_tren_chinh_nut(cay):
    assert tra(cay, f"{A}::D1::K1::P-a", "2026-11-03")["tinh_trang_nut"] == "sửa một phần"


def test_co_sua_doi_lien_quan_o_nut_cha_va_nut_con(cay):
    cha = tra(cay, f"{A}::D1", "2026-11-03")
    assert cha["tinh_trang_nut"] == "có sửa đổi liên quan"
    assert set(cha["sua_doi_ap_dung"]) == {f"{A}::D1::K2|sửa đổi|2025-07-01", f"{A}::D1::K1::P-a|thay cụm từ|2025-07-01"}
    con = tra(cay, f"{A}::D2::K1", "2026-11-03")  # bổ sung ở Điều 2 (tổ tiên)
    assert con["tinh_trang_nut"] == "có sửa đổi liên quan"
    assert con["sua_doi_ap_dung"] == [f"{A}::D2|bổ sung|2026-01-01"]


def test_nut_anh_em_khong_thuoc_pham_vi(cay):
    r = tra(cay, f"{A}::D1::K1::P-b", "2026-11-03")
    assert r["tinh_trang_nut"] == "nguyên văn" and r["sua_doi_ap_dung"] == []


def test_khong_co_nut_la_chua_du_co_so(cay):
    r = tra(cay, f"{A}::D9", "2026-11-03")
    assert (r["co_nut"], r["tinh_trang_nut"], r["sua_doi_ap_dung"], r["sua_doi_chua_hieu_luc"]) == (False, tc.CHUA_DU, [], [])
    assert r["tinh_trang_van_ban"] == "còn hiệu lực"


def test_van_ban_chua_hieu_luc_va_het_hieu_luc(cay):
    assert tra(cay, f"{A}::D1::K2", "2024-07-15")["tinh_trang_nut"] == "văn bản chưa hiệu lực"
    r = tra(cay, f"{A}::D1::K2", "2026-11-03", ngay_het_hieu_luc="2026-01-01")
    assert (r["tinh_trang_van_ban"], r["tinh_trang_nut"]) == ("hết hiệu lực", "văn bản hết hiệu lực")


def test_the_thieu_ngay_kiem_tra_la_chua_du_co_so(cay):
    r = tra(cay, f"{A}::D1::K2", "2026-11-03", ngay_kiem_tra="")
    assert (r["tinh_trang_van_ban"], r["tinh_trang_nut"]) == (tc.CHUA_DU, tc.CHUA_DU)


def test_ma_nut_sai_dang_bi_tu_choi(cay):
    with pytest.raises(tc.LoiTraCuu):
        tra(cay, A, "2026-11-03")


# ------------------------------------------------------------------ đột biến

def test_dot_bien_bai_bo_muc_lan_xuong_dieu_khoan_diem(cay):
    h = HANG + [hang(f"{A}::CH-I::SEC-1", "bãi bỏ", "2026-03-31", f"{B}::D1::K2")]
    for ma in (f"{A}::D1", f"{A}::D1::K1::P-a", f"{A}::D1::K2"):
        assert tra(cay, ma, "2026-11-03", h)["tinh_trang_nut"] == "đã bãi bỏ", ma
        assert tra(cay, ma, "2026-03-30", h)["tinh_trang_nut"] != "đã bãi bỏ", ma
    assert tra(cay, f"{A}::D2::K1", "2026-11-03", h)["tinh_trang_nut"] == "có sửa đổi liên quan"  # ngoài Mục 1


def test_dot_bien_bai_bo_o_nut_con_khong_lam_cha_bai_bo(cay):
    h = [hang(f"{A}::D1::K1::P-a", "bãi bỏ", "2025-07-01", "")]
    assert tra(cay, f"{A}::D1::K1", "2026-11-03", h)["tinh_trang_nut"] == "có sửa đổi liên quan"
    assert tra(cay, f"{A}::D1::K1::P-a", "2026-11-03", h)["tinh_trang_nut"] == "đã bãi bỏ"


def test_dot_bien_doi_ngay_hieu_luc_cua_hang(cay):
    h = [hang(f"{A}::D1::K2", "sửa đổi", "2026-11-04")]
    r = tra(cay, f"{A}::D1::K2", "2026-11-03", h)
    assert r["tinh_trang_nut"] == "nguyên văn" and r["sua_doi_chua_hieu_luc"] == [f"{A}::D1::K2|sửa đổi|2026-11-04"]


@pytest.mark.parametrize("hanh_dong,ky_vong", [("sửa đổi", "đã sửa đổi"), ("bổ sung", "sửa một phần"),
                                               ("thay cụm từ", "sửa một phần"), ("bãi bỏ", "đã bãi bỏ")])
def test_dot_bien_doi_hanh_dong(cay, hanh_dong, ky_vong):
    assert tra(cay, f"{A}::D1::K2", "2026-11-03", [hang(f"{A}::D1::K2", hanh_dong, "2025-07-01")])["tinh_trang_nut"] == ky_vong


def test_dot_bien_sua_doi_o_nut_cha_khong_la_da_sua_doi(cay):
    h = [hang(f"{A}::D1", "sửa đổi", "2025-07-01")]
    assert tra(cay, f"{A}::D1::K2", "2026-11-03", h)["tinh_trang_nut"] == "có sửa đổi liên quan"


def test_dot_bien_thu_tu_uu_tien_bai_bo_truoc_sua_doi(cay):
    h = [hang(f"{A}::D1::K2", "sửa đổi", "2025-07-01"), hang(f"{A}::D1", "bãi bỏ", "2026-01-01", "")]
    assert tra(cay, f"{A}::D1::K2", "2026-11-03", h)["tinh_trang_nut"] == "đã bãi bỏ"
    assert tra(cay, f"{A}::D1::K2", "2025-12-31", h)["tinh_trang_nut"] == "đã sửa đổi"


def test_dot_bien_hang_trung_chi_ghi_mot_lan(cay):
    h = [hang(f"{A}::D1::K2", "sửa đổi", "2025-07-01", f"{B}::D1::K1"),
         hang(f"{A}::D1::K2", "sửa đổi", "2025-07-01", f"{B}::D1::K2")]
    r = tra(cay, f"{A}::D1::K2", "2026-11-03", h)
    assert r["sua_doi_ap_dung"] == [f"{A}::D1::K2|sửa đổi|2025-07-01"] and len(r["chi_tiet_hang"]) == 2


def test_dot_bien_nut_bi_bo_khoi_cay(tmp_path):
    thu_muc = van_ban_gia(tmp_path / "documents")
    p = thu_muc / f"{A}.json"
    p.write_text(p.read_text(encoding="utf-8").replace(f'"{A}::D1::K2"', f'"{A}::D1::K3"'), encoding="utf-8")
    r = tc.tai_ngay(f"{A}::D1::K2", "2026-11-03", tc.CayNut(thu_muc), HANG, cac_the())
    assert r["co_nut"] is False and r["tinh_trang_nut"] == tc.CHUA_DU


# ------------------------------------------------------------------ bảng, bản ghép, nhắc kiểm tra

def test_doc_bang_va_hang_loi(tmp_path):
    f = tmp_path / "2-2025-QH15" / "sua-doi.yaml"
    f.parent.mkdir()
    f.write_text('tac_dong:\n  - nut: "L1-2024-QH15::D1::K2"\n    hanh_dong: "sửa đổi"\n    nut_moi: ""\n'
                 '    ngay_hieu_luc: "2025-07-01"\n    ghi_chu: ""\n', encoding="utf-8")
    h = tc.doc_bang([f])
    assert h[0]["bang"] == "2-2025-QH15" and h[0]["ngay_hieu_luc"] == date(2025, 7, 1)
    for sai in ('hanh_dong: "sửa"', 'ngay_hieu_luc: "2025-13-01"'):
        g = tmp_path / "sai.yaml"
        g.write_text(f.read_text(encoding="utf-8").replace(sai.split(":")[0] + ': "' + (
            "sửa đổi" if sai.startswith("hanh") else "2025-07-01") + '"', sai), encoding="utf-8")
        with pytest.raises(tc.LoiTraCuu):
            tc.doc_bang([g])


def test_ban_ghep_co_chu_nguyen_van_va_nut_sua_khong_ghi_tep(cay, tmp_path):
    truoc = sorted(p.name for p in tmp_path.rglob("*"))
    r = tc.tai_ngay(f"{A}::D1::K2", "2026-11-03", cay, HANG, cac_the(), kem_chu=True)
    assert r["ban_ghep"]["nguyen_van"] == "2. Khoản hai."
    assert "Khoản hai mới" in r["ban_ghep"]["sua_doi_da_ap_dung"][0]["chu_nut_moi"]
    assert sorted(p.name for p in tmp_path.rglob("*")) == truoc
    k1 = tc.tai_ngay(f"{A}::D1::K1", "2026-11-03", cay, HANG, cac_the(), kem_chu=True)["ban_ghep"]["nguyen_van"]
    assert k1.splitlines() == ["1. Khoản một.", "a) Điểm a;", "b) Điểm b."]  # chữ nút gồm cả nút con


def test_dot_bien_nhac_kiem_tra_qua_30_ngay(cay):
    r = tc.tai_ngay(f"{A}::D1::K2", "2026-11-03", cay, HANG, cac_the(), hom_nay=date(2026, 11, 30))
    assert r["nhac_kiem_tra"] == []  # 30 ngày: chưa quá
    r = tc.tai_ngay(f"{A}::D1::K2", "2026-11-03", cay, HANG, cac_the(), hom_nay=date(2026, 12, 1))
    assert [n.split(":")[0] for n in r["nhac_kiem_tra"]] == [A, B]  # văn bản của nút và văn bản sửa
    r = tc.tai_ngay(f"{A}::D1::K2", "2026-11-03", cay, HANG, cac_the(ngay_kiem_tra=""), hom_nay=date(2026, 11, 3))
    assert any("chưa ghi ngay_kiem_tra" in n for n in r["nhac_kiem_tra"])


# ------------------------------------------------------------------ máy so ca khóa băm

def bo_ca(cay):
    ca = []
    for i, (ma, ngay) in enumerate([(f"{A}::D1::K2", "2025-06-30"), (f"{A}::D1::K2", "2026-11-03"),
                                    (f"{A}::D1", "2026-11-03"), (f"{A}::D9", "2024-07-15")] * 5, 1):
        may = tra(cay, ma, ngay)
        ca.append({"ma": f"T-{i:02d}", "nut": ma, "ngay": ngay,
                   "dap_an": {k: (list(reversed(may[k])) if k in tc.TRUONG_TAP else may[k]) for k in tc.TRUONG_SO}})
    return {"nguoi_viet": "kiểm thử", "ca": ca}


def ghi_va_khoa(tmp_path, d, **sua_khoa):
    p = tmp_path / "ca.json"
    p.write_bytes(json.dumps(d, ensure_ascii=False).encode("utf-8"))
    k = {"sha256": hl.sha256_tep(p), "nguoi_duyet": "Dũng", "ngay_duyet": "2026-11-03", "khoa_luc": "x",
         "nguoi_viet": "kiểm thử"}
    k.update(sua_khoa)
    kp = tmp_path / "khoa.json"
    kp.write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    return p, kp


def kiem(cay, p, kp, so=20):
    return tc.kiem_ca(p, kp, cay, HANG, cac_the(), so_ca_toi_thieu=so)


def test_kiem_ca_dat_va_so_danh_sach_nhu_tap_hop(cay, tmp_path):
    bc = kiem(cay, *ghi_va_khoa(tmp_path, bo_ca(cay)))
    assert bc["dat"] and bc["so_dat"] == 20 and bc["khoa_khop"]


def test_dot_bien_sua_tep_ca_sau_khi_khoa(cay, tmp_path):
    p, kp = ghi_va_khoa(tmp_path, bo_ca(cay))
    p.write_bytes(p.read_bytes() + b" ")
    bc = kiem(cay, p, kp)
    assert not bc["dat"] and not bc["khoa_khop"]


def test_dot_bien_thieu_nguoi_duyet(cay, tmp_path):
    bc = kiem(cay, *ghi_va_khoa(tmp_path, bo_ca(cay), nguoi_duyet=""))
    assert not bc["dat"] and any("nguoi_duyet" in l for l in bc["loi"])


def test_dot_bien_thieu_ca_va_mot_ngay(cay, tmp_path):
    d = bo_ca(cay)
    d["ca"] = [c for c in d["ca"] if c["ngay"] == "2026-11-03"]
    bc = kiem(cay, *ghi_va_khoa(tmp_path, d))
    assert not bc["dat"] and any("cần ≥ 20" in l for l in bc["loi"])
    bc = kiem(cay, *ghi_va_khoa(tmp_path, d), so=1)
    assert not bc["dat"] and any("nhiều ngày X" in l for l in bc["loi"])


@pytest.mark.parametrize("truong,gia_tri", [("tinh_trang_nut", "nguyên văn"), ("co_nut", False),
                                            ("tinh_trang_van_ban", "hết hiệu lực"), ("sua_doi_ap_dung", []),
                                            ("sua_doi_chua_hieu_luc", ["x|sửa đổi|2027-01-01"])])
def test_dot_bien_dap_an_sai_bi_bat(cay, tmp_path, truong, gia_tri):
    d = bo_ca(cay)
    c = d["ca"][1]  # A::D1::K2 tại 2026-11-03: đã sửa đổi, có hàng áp dụng, không hàng chưa hiệu lực
    assert c["dap_an"][truong] != gia_tri
    c["dap_an"][truong] = gia_tri
    bc = kiem(cay, *ghi_va_khoa(tmp_path, d))
    assert not bc["dat"] and bc["so_dat"] == 19 and truong in [x for x in bc["ca"] if not x["dung"]][0]["lech"]


def test_dot_bien_thieu_truong_dap_an(cay, tmp_path):
    d = bo_ca(cay)
    del d["ca"][0]["dap_an"]["sua_doi_chua_hieu_luc"]
    bc = kiem(cay, *ghi_va_khoa(tmp_path, d))
    assert not bc["dat"] and bc["ca"][0]["thieu_truong"] == ["sua_doi_chua_hieu_luc"]


# ------------------------------------------------------------------ bảng căn cứ (C2, 05/12/2026)

def bang(cay, cac_ma, ngay="2026-03-01"):
    kq = tc.tra_nhieu(cac_ma, ngay, cay, HANG, cac_the(), hom_nay=date(2026, 11, 3))
    return tc.bang_can_cu(kq, cay, cac_the()).split("\n")


def o(dong):
    return [x.strip() for x in dong.strip("|").split(" | ")]


def test_bang_can_cu_moi_ma_mot_dong_du_cot_vai_tro_trong(cay):
    d = bang(cay, [f"{A}::D1::K2", f"{A}::D2", f"{A}::D9", "sai"])
    assert len(d) == 2 + 4 and o(d[0]) == list(tc.COT_BANG_CAN_CU)
    k2, d2, d9, sai = (o(x) for x in d[2:])
    assert all(len(x) == len(tc.COT_BANG_CAN_CU) for x in (k2, d2, d9, sai))
    assert k2[0] == f"{A}::D1::K2" and k2[1] == f"{A} (1/2024/QH15)" and k2[4] == "đã sửa đổi"
    assert k2[5] == f"[chính nút] sửa đổi {A}::D1::K2 bởi {B}::D1::K1 từ 2025-07-01" and k2[6] == "" and k2[-1] == ""
    assert d2[5] == f"[chính nút] bổ sung {A}::D2 bởi {B}::D1::K1 từ 2026-01-01" and d2[6] == ""
    assert d9[4].startswith(tc.CHUA_DU) and "không có trong kho ngữ liệu" in d9[4]
    assert sai[4].startswith("LỖI:")


def test_dot_bien_ngay_tra_truoc_hang_thi_sua_doi_sang_cot_chua_hieu_luc(cay):
    k2 = o(bang(cay, [f"{A}::D1::K2"], "2025-01-01")[2])
    assert k2[4] == "nguyên văn" and k2[5] == "" and k2[6].startswith(f"[chính nút] sửa đổi {A}::D1::K2")


def test_bang_can_cu_ghi_quan_he_hang_cha_con(cay):
    """Hàng trên nút cha và nút con ghi rõ quan hệ, không lẫn với hàng trên chính nút."""
    k1, d1 = (o(x) for x in bang(cay, [f"{A}::D1::K1::P-a", f"{A}::D1"])[2:])
    assert k1[5] == f"[chính nút] thay cụm từ {A}::D1::K1::P-a bởi {B}::D1::K1 từ 2025-07-01"
    assert f"[nút con] sửa đổi {A}::D1::K2" in d1[5] and f"[nút con] thay cụm từ {A}::D1::K1::P-a" in d1[5]
    assert "[chính nút]" not in d1[5]
    k = o(bang(cay, [f"{A}::D2::K1"])[2])
    assert k[5] == f"[nút cha] bổ sung {A}::D2 bởi {B}::D1::K1 từ 2026-01-01"


def test_bang_can_cu_khong_trich_chu_va_khong_vo_bang_khi_o_co_dau_gach(cay):
    d = bang(cay, [f"{A}::D1::K1::P-a"])
    assert "Điểm a" not in "\n".join(d)  # không trích chữ của nút
    h = dict(HANG[1], ghi_chu="x")
    kq = tc.tra_nhieu([f"{A}::D1::K1::P-a"], "2026-03-01", cay, [h], cac_the(), hom_nay=date(2026, 11, 3))
    kq[0]["nhac_kiem_tra"] = ["a | b"]
    assert len(o(tc.bang_can_cu(kq, cay, cac_the()).split("\n")[2])) == len(tc.COT_BANG_CAN_CU)


# ------------------------------------------------------------------ bãi bỏ rồi ban hành lại cùng số (N2, kiểm toán 04)
# NĐ 151/2025 làm hết hiệu lực Điều 23 NĐ 102/2024 từ 01/7/2025; NĐ 226/2025 «Bổ sung Điều 23 vào sau Điều 22» từ
# 15/8/2025 → hàng «sửa đổi» trên chính mã cũ gỡ hàng bãi bỏ trước đó cho CHÍNH nút; nút con cũ vẫn đã bãi bỏ.

BAN_HANH_LAI = [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"),
                hang(f"{A}::D1", "sửa đổi", "2025-08-15")]


@pytest.mark.parametrize("ngay,trang_thai", [("2025-06-30", "nguyên văn"), ("2025-07-01", "đã bãi bỏ"),
                                             ("2025-08-14", "đã bãi bỏ"), ("2025-08-15", "đã sửa đổi"),
                                             ("2026-11-03", "đã sửa đổi")])
def test_ban_hanh_lai_cung_so_theo_moc(cay, ngay, trang_thai):
    r = tra(cay, f"{A}::D1", ngay, BAN_HANH_LAI)
    assert r["tinh_trang_nut"] == trang_thai
    assert ("ban hành lại cùng số" in r["ly_do"]) == (trang_thai == "đã sửa đổi")


def test_ban_hanh_lai_khong_phuc_hoi_nut_con_cu(cay):
    r = tra(cay, f"{A}::D1::K1", "2026-11-03", BAN_HANH_LAI)
    assert r["tinh_trang_nut"] == "đã bãi bỏ" and "không phục hồi nút con cũ" in r["ly_do"]


def test_dot_bien_bai_bo_lai_sau_khi_ban_hanh_lai(cay):
    h = BAN_HANH_LAI + [hang(f"{A}::D1", "bãi bỏ", "2026-01-31", f"{B}::D1::K2")]
    assert tra(cay, f"{A}::D1", "2026-01-30", h)["tinh_trang_nut"] == "đã sửa đổi"
    assert tra(cay, f"{A}::D1", "2026-01-31", h)["tinh_trang_nut"] == "đã bãi bỏ"


@pytest.mark.parametrize("h", [
    [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::D1", "sửa đổi", "2025-07-01")],  # cùng ngày
    [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::D1", "sửa đổi", "2025-06-01")],  # sửa trước
    [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::D1", "bổ sung", "2025-08-15")],  # bổ sung
    [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::D1::K1", "sửa đổi", "2025-08-15")],
    [hang(f"{A}::CH-I::SEC-1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::D1", "sửa đổi", "2025-08-15")],
    [hang(f"{A}::D1", "bãi bỏ", "2025-07-01", f"{B}::D1::K2"), hang(f"{A}::CH-I::SEC-1", "sửa đổi", "2025-08-15")],
])
def test_dot_bien_khong_go_bai_bo_khi_khong_dung_nut_hoac_khong_muon_hon(cay, h):
    assert tra(cay, f"{A}::D1", "2026-11-03", h)["tinh_trang_nut"] == "đã bãi bỏ"
