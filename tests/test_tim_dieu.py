"""tests/test_tim_dieu.py
Tìm Điều theo câu hỏi (scripts/tim_dieu.py, Đ4 rà soát 08/11/2026). Kiểm trên kho giả (văn bản, danh mục, dẫn chiếu,
bảng sửa đổi, thẻ giả — không chạm thư viện): nhận tên văn bản (tên dài trước, "số/năm", văn bản chưa nạp → cảnh báo),
"khoản K Điều N <tên văn bản>" đưa thẳng lên đầu và đúng văn bản, từ thông dụng thêm thuật ngữ, tình trạng tại ngày và
hàng sửa đổi (kèm Điều sửa, Điều hiệu lực của văn bản sửa), dẫn chiếu đi và dẫn chiếu đến riêng (bỏ câu liệt kê), tối đa
mỗi văn bản, thiếu thư viện → CHƯA ĐỦ CƠ SỞ; Điều sửa văn bản khác chưa nạp → cảnh báo (bài học 5 rà soát 08/11); các ca
đột biến (bỏ một thành phần → kết quả phải đổi). Ca chạy trên kho ngữ liệu thật: "Điều 34 Luật Đầu tư", "Luật Đầu tư
công", câu C15 thuế GTGT, Điều 250 Luật Đất đai. Nhiều cách hỏi một lượt (hướng A, 11/11/2026): gộp chỉ thêm không bỏ,
ghi cách hỏi tìm ra, thứ tự, cảnh báo theo cách hỏi, một cách hỏi thì như cũ.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.tim_dieu as td
import scripts.tra_cuu as tc

A, B, C, CONG = "L1-2024-QH15", "L2-2025-QH15", "ND3-2025-CP", "L4-2024-QH15"
NGAY = date(2026, 11, 8)


def nut(ma, loai, chu="", con=(), tieu_de=None):
    n = {"id": ma, "type": loai, "blocks": [{"kind": "para", "text": chu}] if chu else [], "children": list(con)}
    if tieu_de:
        n["title"] = tieu_de
    return n


def kho_gia(tmp_path: Path, tu_thong_dung=None, dan_chieu=None, hang=None, cac_the=None, loi="", them_vb=None,
            them_dm=None) -> td.KhoTim:
    """A: Luật Rừng thiêng (3 Điều); B: luật sửa A (Điều 1 sửa, Điều 2 hiệu lực); C: nghị định hướng dẫn A;
    CONG: Luật Rừng thiêng công cộng (cũng có Điều 2)."""
    vb = {
        A: [nut(f"{A}::D1", "ARTICLE", tieu_de="Điều 1. Giấy chứng nhận khai thác rừng thiêng", con=[
                nut(f"{A}::D1::K1", "CLAUSE", "1. Người khai thác rừng thiêng phải có giấy chứng nhận khai thác."),
                nut(f"{A}::D1::K2", "CLAUSE", "2. Giấy chứng nhận khai thác cấp theo Điều 2 Luật này.")]),
            nut(f"{A}::D2", "ARTICLE", tieu_de="Điều 2. Cơ quan cấp giấy", con=[
                nut(f"{A}::D2::K1", "CLAUSE", "1. Ủy ban hòa giải cấp giấy chứng nhận khai thác.", con=[
                    nut(f"{A}::D2::K1::P-a", "POINT", "a) Trường hợp rừng nhỏ;")])]),
            nut(f"{A}::D3", "ARTICLE", "Điều 3. Phí thủy lợi rừng thiêng được miễn.", tieu_de="Điều 3. Phí")],
        B: [nut(f"{B}::D1", "ARTICLE", tieu_de="Điều 1. Sửa đổi Luật Rừng thiêng", con=[
                nut(f"{B}::D1::K1", "CLAUSE", "1. Sửa đổi khoản 1 Điều 2 như sau: “1. Bộ cấp giấy.”")]),
            nut(f"{B}::D2", "ARTICLE", tieu_de="Điều 2. Hiệu lực thi hành", con=[
                nut(f"{B}::D2::K1", "CLAUSE", "1. Luật này có hiệu lực từ ngày 01 tháng 01 năm 2027.")])],
        C: [nut(f"{C}::D5", "ARTICLE", "Hồ sơ đề nghị cấp giấy gồm đơn và bản đồ.", tieu_de="Điều 5. Hồ sơ cấp giấy"),
            nut(f"{C}::D6", "ARTICLE", "Nghị định này quy định chi tiết các Điều 1, 2, 3.", tieu_de="Điều 6. Phạm vi")],
        CONG: [nut(f"{CONG}::D2", "ARTICLE", "Rừng thiêng công cộng do xã quản lý.", tieu_de="Điều 2. Quản lý")],
    }
    vb.update(them_vb or {})
    thu_muc = tmp_path / "documents"
    thu_muc.mkdir(parents=True, exist_ok=True)
    for did, nodes in vb.items():
        (thu_muc / f"{did}.json").write_text(json.dumps({"nodes": nodes}, ensure_ascii=False), encoding="utf-8")
    registry = {"documents": [
        {"doc_id": A, "status": "IN_CORPUS", "title": "Luật Rừng thiêng", "number": "1/2024/QH15",
         "short_names": ["Luật Rừng thiêng"], "aliases": ["1/2024/QH15"], "guided_by": [C]},
        {"doc_id": B, "status": "IN_CORPUS", "title": "Luật sửa đổi Luật Rừng thiêng", "number": "2/2025/QH15"},
        {"doc_id": C, "status": "IN_CORPUS", "title": "Nghị định hướng dẫn Luật Rừng thiêng", "number": "3/2025/NĐ-CP"},
        {"doc_id": CONG, "status": "IN_CORPUS", "title": "Luật Rừng thiêng công cộng", "number": "4/2024/QH15"},
        {"doc_id": "L9-2020-QH14", "status": "KNOWN_EXTERNAL", "title": "Luật Suối nguồn", "number": "9/2020/QH14"},
    ] + list(them_dm or [])}
    metadata = {B: {"dates": {"effective": {"value": "2027-01-01", "evidence_node": f"{B}::D2::K1"}}}}
    if dan_chieu is None:
        dan_chieu = [
            {"status": "VALIDATED", "source": {"node": f"{A}::D1::K2"}, "targets": [f"{A}::D2"], "text": "Điều 2 Luật này"},
            {"status": "VALIDATED", "source": {"node": f"{C}::D5"}, "targets": [f"{A}::D1::K1"], "text": "khoản 1 Điều 1"},
            {"status": "VALIDATED", "source": {"node": f"{C}::D6"}, "targets": [f"{A}::D1", f"{A}::D2", f"{A}::D3",
                                                                              f"{A}::D2::K1"], "text": "các Điều 1, 2, 3"},
            {"status": "UNRESOLVED", "source": {"node": f"{A}::D3"}, "targets": [f"{C}::D5"], "text": "x"},
        ]
    if hang is None:
        hang = [{"bang": "2-2025-QH15", "nut": f"{A}::D2::K1", "hanh_dong": "sửa đổi", "nut_moi": f"{B}::D1::K1",
                 "ngay_hieu_luc": date(2027, 1, 1), "ghi_chu": ""}]
    if cac_the is None:
        cac_the = {d: the(d, s) for d, s in ((A, "1/2024/QH15"), (B, "2/2025/QH15"), (C, "3/2025/NĐ-CP"),
                                              (CONG, "4/2024/QH15"))}
    tu = tu_thong_dung if tu_thong_dung is not None else [{"thong_dung": "sổ đỏ", "thuat_ngu": ["giấy chứng nhận khai thác"]}]
    return td.KhoTim(tc.CayNut(thu_muc), registry, dan_chieu, metadata, tu, hang, cac_the, loi)


def the(doc_id, so_hieu, **kw):
    t = {"so_hieu": so_hieu, "loai": "Luật", "co_quan": "Quốc hội", "doc_id": doc_id, "ngay_hieu_luc": "2024-08-01",
         "ngay_het_hieu_luc": "", "tinh_trang": "còn hiệu lực", "ngay_kiem_tra": "2026-11-01", "bac_nguon": "1",
         "thay_the": [], "bi_thay_the_boi": [], "du_kien": ""}
    t.update(kw)
    return t


def ma(kq):
    return [r["ma"] for r in kq["ket_qua"]]


@pytest.fixture()
def kho(tmp_path):
    return kho_gia(tmp_path)


def test_doan_chi_duoc_cham_khi_van_ban_khong_co_dieu(tmp_path):
    # Đoạn đứng trước Điều nằm sâu trong Chương. Văn bản chỉ chia đoạn vẫn có thể có Phụ lục.
    k = kho_gia(tmp_path, hang=[], dan_chieu=[], them_vb={
        A: [nut(f"{A}::PA-1", "DOAN", "phong lan"),
            nut(f"{A}::CH-I", "CHAPTER", con=[nut(f"{A}::D1", "ARTICLE", "phong lan")])],
        C: [nut(f"{C}::PA-1", "DOAN", "phong lan"), nut(f"{C}::PL-I", "APPENDIX", "phong lan")],
    })
    assert set(ma(k.tim("phong lan", NGAY))) == {f"{A}::D1", f"{C}::PA-1", f"{C}::PL-I"}
    assert f"{A}::PA-1" not in k.don_vi_cham
    assert set(k.don_vi_cham) - set(k.don_vi) == {f"{C}::PA-1"}
    assert f"{C}::PA-1" not in ma(k.tim("đoạn", NGAY))  # không chấm nhãn tự sinh
    cm = td.xuat_chi_muc(k, {"hang": [], "nguon": "thử"}, {})
    assert f"{A}::PA-1" not in cm["nut_dieu"] and f"{C}::PA-1" in cm["nut_dieu"]
    assert [dv[3] for dv in cm["don_vi"] if dv[0] == f"{C}::PA-1"] == [""]


def test_them_doan_khong_doi_diem_dieu_va_cham_doan_theo_thong_ke_rieng(tmp_path):
    truoc = kho_gia(tmp_path)
    vb = "CV7-2026-BTC"
    m = f"{vb}::PA-1"
    sau = kho_gia(tmp_path, them_vb={vb: [nut(m, "DOAN", "rừng thiêng")]})
    assert sau.don_vi == truoc.don_vi
    assert sau.chi_muc.cham(["rừng"]) == truoc.chi_muc.cham(["rừng"])
    rieng = td.ChiMuc({m: "rừng thiêng"}, {})
    kq = sau.tim("rừng", NGAY)
    assert next(r["diem_tho"] for r in kq["ket_qua"] if r["ma"] == m) == rieng.cham(["rừng"])[m]


# ------------------------------------------------------------------ nhận tên văn bản, Điều chỉ định

def test_ten_dai_truoc_khong_nham_luat_cong_cong(kho):
    kq = kho.tim("Điều 2 Luật Rừng thiêng công cộng quy định gì?", NGAY)
    assert [x["doc_id"] for x in kq["van_ban_nhan_ra"]] == [CONG]
    assert ma(kq)[0] == f"{CONG}::D2"


def test_dot_bien_bo_sap_xep_ten_dai_truoc_thi_nham(kho):
    kho.ten = sorted(kho.ten, key=lambda kv: len(kv[0]))  # đột biến: tên ngắn trước
    kq = kho.tim("Điều 2 Luật Rừng thiêng công cộng quy định gì?", NGAY)
    assert ma(kq)[0] != f"{CONG}::D2"


def test_khoan_dieu_chi_dinh_len_dau_kem_tinh_trang_nut(kho):
    kq = kho.tim("Khoản 1 Điều 2 Luật Rừng thiêng giao ai cấp giấy?", NGAY)
    r = kq["ket_qua"][0]
    assert r["ma"] == f"{A}::D2" and r["diem"] is None and r["ly_do_chon"] == "chỉ định trong câu hỏi"
    assert r["nut_chi_dinh"] == [{"nut": f"{A}::D2::K1", "tinh_trang_nut": "nguyên văn"}]


def test_diem_khoan_dieu_chi_dinh(kho):
    kq = kho.tim("điểm a khoản 1 Điều 2 Luật Rừng thiêng", NGAY)
    assert kq["ket_qua"][0]["nut_chi_dinh"][0]["nut"] == f"{A}::D2::K1::P-a"


def test_dot_bien_dieu_chi_dinh_theo_van_ban_dung_sau_no(kho):
    kq = kho.tim("So sánh Điều 2 Luật Rừng thiêng công cộng và Điều 1 Luật Rừng thiêng", NGAY)
    assert ma(kq)[:2] == [f"{CONG}::D2", f"{A}::D1"]


def test_dieu_khong_co_thi_canh_bao(kho):
    kq = kho.tim("Điều 99 Luật Rừng thiêng", NGAY)
    assert any("không có Điều 99" in c for c in kq["canh_bao"])
    assert f"{A}::D99" not in ma(kq)


def test_so_nam_nhan_van_ban(kho):
    kq = kho.tim("Điều 1 Luật 1/2024 nói gì", NGAY)
    assert [x["doc_id"] for x in kq["van_ban_nhan_ra"]] == [A] and ma(kq)[0] == f"{A}::D1"


def test_van_ban_chua_nap_canh_bao_chua_du_co_so(kho):
    kq = kho.tim("Điều kiện theo Luật Suối nguồn là gì?", NGAY)
    assert kq["van_ban_nhan_ra"] == [{"doc_id": "L9-2020-QH14", "nhan": "Luật Suối nguồn (9/2020/QH14)", "trong_kho": False}]
    assert any("chưa nạp vào kho ngữ liệu" in c and tc.CHUA_DU in c for c in kq["canh_bao"])


def test_dot_bien_van_ban_chua_nap_doi_trang_thai_thi_het_canh_bao(tmp_path):
    k = kho_gia(tmp_path)
    k.van_ban["L9-2020-QH14"]["status"] = "IN_CORPUS"
    kq = k.tim("Điều kiện theo Luật Suối nguồn là gì?", NGAY)
    assert not any("chưa nạp" in c for c in kq["canh_bao"])


# ------------------------------------------------------------------ tìm theo chữ

def test_tu_thong_dung_them_thuat_ngu(kho):
    kq = kho.tim("Làm sổ đỏ ở đâu?", NGAY)
    assert kq["tu_thong_dung_them"] == ["giấy chứng nhận khai thác"]
    assert ma(kq)[0] == f"{A}::D1"


def test_dot_bien_bo_tu_thong_dung_thi_khong_tim_thay(tmp_path):
    kq = kho_gia(tmp_path, tu_thong_dung=[]).tim("Làm sổ đỏ ở đâu?", NGAY)
    assert f"{A}::D1" not in ma(kq)


def test_bo_dau_kieu_cu_van_khop(kho):
    assert ma(kho.tim("uỷ ban hoà giải", NGAY))[0] == f"{A}::D2"
    assert td.chuan("thuỷ lợi hoà") == td.chuan("thủy lợi hòa")


def test_tu_khong_co_trong_kho_canh_bao(kho):
    kq = kho.tim("thuế giấy chứng nhận", NGAY)
    assert any("thuế" in c and "không có ở văn bản nào" in c for c in kq["canh_bao"])


def test_khong_tim_thay_gi_thi_chua_du_co_so(kho):
    kq = kho.tim("thuế suất", NGAY)
    assert kq["ket_qua"] == [] and any(tc.CHUA_DU in c for c in kq["canh_bao"])


def test_dot_bien_toi_da_moi_van_ban(kho):
    assert len([m for m in ma(kho.tim("giấy chứng nhận cấp giấy phí", NGAY, toi_da_moi_van_ban=5)) if m.startswith(A)]) == 3
    assert len([m for m in ma(kho.tim("giấy chứng nhận cấp giấy phí", NGAY, toi_da_moi_van_ban=1)) if m.startswith(A)]) == 1


def test_cau_hoi_rong_bi_tu_choi(kho):
    with pytest.raises(td.LoiTimDieu):
        kho.tim("   ", NGAY)


# ------------------------------------------------------------------ hiệu lực, sửa đổi

def test_sua_doi_chua_hieu_luc_kem_dieu_sua_va_dieu_hieu_luc(kho):
    r = kho.tim("Điều 2 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert r["tinh_trang_van_ban"] == "còn hiệu lực"
    s = r["sua_doi"][0]
    assert (s["nut"], s["co_hieu_luc"], s["dieu_sua"], s["dieu_hieu_luc_van_ban_sua"]) == \
        (f"{A}::D2::K1", False, f"{B}::D1", f"{B}::D2")
    assert r["tinh_trang_dieu"] == "nguyên văn"


def test_dot_bien_doi_ngay_tra_qua_ngay_hieu_luc_thi_co_sua_doi(kho):
    r = kho.tim("Khoản 1 Điều 2 Luật Rừng thiêng", date(2027, 1, 1))["ket_qua"][0]
    assert r["sua_doi"][0]["co_hieu_luc"] is True
    assert r["tinh_trang_dieu"] == "có sửa đổi liên quan"
    assert r["nut_chi_dinh"] == [{"nut": f"{A}::D2::K1", "tinh_trang_nut": "đã sửa đổi"}]


def test_dot_bien_van_ban_het_hieu_luc(tmp_path):
    cac_the = {d: the(d, s) for d, s in ((A, "1/2024/QH15"), (B, "2/2025/QH15"), (C, "3/2025/NĐ-CP"), (CONG, "4/2024/QH15"))}
    cac_the[A].update(tinh_trang="hết hiệu lực", ngay_het_hieu_luc="2026-01-01")
    r = kho_gia(tmp_path, cac_the=cac_the).tim("Điều 1 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert r["tinh_trang_dieu"] == "văn bản hết hiệu lực"


def test_thieu_thu_vien_ghi_chua_du_co_so(tmp_path):
    k = kho_gia(tmp_path, loi="LoiThuVien: không thấy thư viện")
    k.hang = k.cac_the = None
    kq = k.tim("Điều 1 Luật Rừng thiêng", NGAY)
    assert kq["ket_qua"][0]["tinh_trang_dieu"] == tc.CHUA_DU
    assert any("Không tra được hiệu lực" in c for c in kq["canh_bao"])


def test_nhac_kiem_tra_qua_30_ngay(kho):
    r = kho.tim("Điều 1 Luật Rừng thiêng", NGAY, hom_nay=date(2026, 12, 31))["ket_qua"][0]
    assert any(A in n and "quá 30" in n for n in r["nhac_kiem_tra"])


# ------------------------------------------------------------------ dẫn chiếu

def test_dan_chieu_di_va_den_rieng(kho):
    r = kho.tim("Điều 1 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert [x["ma"] for x in r["dan_chieu_di"]] == [f"{A}::D2"]
    assert [x["ma"] for x in r["duoc_dan_chieu_tu"]] == [f"{C}::D5"]
    assert [x["doc_id"] for x in r["van_ban_huong_dan"]] == [C]
    assert set(kho.cac_ma(kho.tim("Điều 1 Luật Rừng thiêng", NGAY))) >= {f"{A}::D1", f"{A}::D2", f"{C}::D5"}


def test_dot_bien_cau_liet_ke_nhieu_dieu_khong_tinh_la_huong_dan_rieng(kho):
    r = kho.tim("Điều 3 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert r["duoc_dan_chieu_tu"] == []


def test_dot_bien_dan_chieu_khong_validated_bi_bo(kho):
    r = kho.tim("Điều 3 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert r["dan_chieu_di"] == []


def test_dot_bien_bo_do_thi_dan_chieu_thi_mat_mo_rong(tmp_path):
    r = kho_gia(tmp_path, dan_chieu=[]).tim("Điều 1 Luật Rừng thiêng", NGAY)["ket_qua"][0]
    assert r["dan_chieu_di"] == [] and r["duoc_dan_chieu_tu"] == []


def test_in_chu_co_cac_phan_chinh(kho):
    s = td.in_chu(kho.tim("Khoản 1 Điều 2 Luật Rừng thiêng", NGAY))
    for chu in ("Văn bản nêu trong câu hỏi", "Tình trạng tại 2026-11-08", "CHƯA có hiệu lực", "Điều sửa", "tra_cuu.py"):
        assert chu in s


# ------------------------------------------------------------------ Điều sửa văn bản khác (bài học 5 rà soát 08/11/2026)

S, DOI_MOI, DOI_CU = "L5-2025-QH15", "L11-2026-QH16", "L12-2015-QH13"


def kho_sua(tmp_path: Path, amends=(DOI_CU, "L9-2020-QH14")) -> td.KhoTim:
    """S: luật sửa nhiều luật — Điều 1 sửa Luật Suối nguồn (danh mục, chưa nạp), Điều 2 sửa luật ngoài danh mục,
    Điều 3 sửa theo khoản (số hiệu; câu "đã được sửa đổi … theo Luật số …"), Điều 4 không sửa, Điều 5 căn cứ trong ngoặc
    kép, Điều 6, 7 tên dài/tên ngắn, Điều 8 tên trùng hai văn bản, Điều 9 chỉ nêu chính S."""
    def dieu(n, tieu_de, *khoan):
        return nut(f"{S}::D{n}", "ARTICLE", tieu_de=tieu_de,
                   con=[nut(f"{S}::D{n}::K{i}", "CLAUSE", k) for i, k in enumerate(khoan, 1)])
    them_vb = {S: [
        dieu(1, "Điều 1. Sửa đổi, bổ sung một số điều của Luật Suối nguồn",
             "1. Sửa đổi khoản 2 Điều 3 như sau: “2. Luật Rừng thiêng áp dụng cho suối."),  # ngoặc đóng ở dòng sau
        dieu(2, "Điều 2. Sửa đổi, bổ sung một số điều của Luật Thuế muối", "1. Sửa đổi khoản 1 Điều 4 như sau:"),
        dieu(3, "Điều 3. Sửa đổi, bổ sung, bãi bỏ một số điều của các luật có liên quan",
             "1. Sửa đổi khoản 1 Điều 3 của Luật Rừng thiêng số 01/2024/QH15 đã được sửa đổi, bổ sung một số điều theo "
             "Luật số 9/2020/QH14 như sau:",
             "2. Bãi bỏ Điều 7 của Luật Hồ nước số 08/2019/QH14 về khai thác theo Luật Suối nguồn."),
        dieu(4, "Điều 4. Hiệu lực thi hành", "1. Luật này có hiệu lực từ ngày 01 tháng 01 năm 2026; Luật Suối nguồn hết "
             "hiệu lực."),
        dieu(5, "Điều 5. Sửa đổi căn cứ ban hành",
             "1. Sửa đổi căn cứ ban hành “Luật Suối nguồn số 9/2020/QH14” thành “Luật Rừng thiêng số 1/2024/QH15”."),
        dieu(6, "Điều 6. Sửa đổi một số điều của Luật Rừng thiêng công cộng"),
        dieu(7, "Điều 7. Sửa đổi một số điều của Luật Rừng thiêng nguyên sinh"),
        dieu(8, "Điều 8. Sửa đổi, bổ sung một số điều của Luật Đồi cát"),
        dieu(9, "Điều 9. Sửa đổi khoản 2 Điều 1 của Luật số 5/2025/QH15"),
    ]}
    them_dm = [
        {"doc_id": S, "status": "IN_CORPUS", "title": "Luật sửa đổi các luật về rừng", "number": "5/2025/QH15",
         "amends": list(amends)},
        {"doc_id": DOI_MOI, "status": "IN_CORPUS", "title": "Luật Đồi cát", "number": "11/2026/QH16"},
        {"doc_id": DOI_CU, "status": "KNOWN_EXTERNAL", "title": "Luật Đồi cát", "number": "12/2015/QH13"},
    ]
    return kho_gia(tmp_path, them_vb=them_vb, them_dm=them_dm)


def bi_sua(k, n):
    return [(x["doc_id"], x["so_hieu"], x["trong_kho"]) for x in k.van_ban_bi_sua(f"{S}::D{n}")]


def test_dieu_sua_luat_chua_nap_canh_bao_chua_du_co_so(tmp_path):
    kq = kho_sua(tmp_path).tim("Điều 1 Luật 5/2025 sửa gì?", NGAY)
    r = kq["ket_qua"][0]
    assert r["ma"] == f"{S}::D1"
    assert [(x["doc_id"], x["nhan"], x["trong_kho"]) for x in r["van_ban_bi_sua"]] == \
        [("L9-2020-QH14", "Luật Suối nguồn (9/2020/QH14)", False)]
    cb = [c for c in kq["canh_bao"] if f"{S}::D1" in c]
    assert len(cb) == 1 and "Luật Suối nguồn (9/2020/QH14)" in cb[0] and "chưa nạp vào kho ngữ liệu" in cb[0] \
        and tc.CHUA_DU in cb[0]
    s = td.in_chu(kq)
    assert "Điều này sửa văn bản: Luật Suối nguồn (9/2020/QH14) — CHƯA NẠP" in s


def test_dot_bien_luat_bi_sua_da_nap_thi_het_canh_bao(tmp_path):
    k = kho_sua(tmp_path)
    k.van_ban["L9-2020-QH14"]["status"] = "IN_CORPUS"
    kq = k.tim("Điều 1 Luật 5/2025 sửa gì?", NGAY)
    assert kq["ket_qua"][0]["van_ban_bi_sua"][0]["trong_kho"] is True
    assert not any(f"{S}::D1" in c for c in kq["canh_bao"])


def test_luat_bi_sua_ngoai_danh_muc_canh_bao_khong_nhan_ra(tmp_path):
    kq = kho_sua(tmp_path).tim("Điều 2 Luật 5/2025", NGAY)
    assert [(x["doc_id"], x["nhan"]) for x in kq["ket_qua"][0]["van_ban_bi_sua"]] == [(None, None)]
    cb = [c for c in kq["canh_bao"] if f"{S}::D2" in c]
    assert len(cb) == 1 and "không nhận ra trong danh mục" in cb[0] and "Luật Thuế muối" in cb[0] and tc.CHUA_DU in cb[0]


def test_dot_bien_cat_cau_da_duoc_sua_doi_theo(tmp_path):
    """Văn bản bị sửa là văn bản nêu trước "đã được sửa đổi … theo Luật số …"; số 0 đầu không làm lệch."""
    k = kho_sua(tmp_path)
    assert bi_sua(k, 3) == [(A, "01/2024/QH15", True), (None, "08/2019/QH14", False)]
    kq = k.tim("Điều 3 Luật 5/2025", NGAY)
    cb = [c for c in kq["canh_bao"] if f"{S}::D3" in c]
    assert len(cb) == 1 and "văn bản số 08/2019/QH14 (không có trong danh mục)" in cb[0] and "Suối nguồn" not in cb[0]


def test_dot_bien_noi_dung_trong_ngoac_kep_va_sau_nhu_sau_khong_tinh(tmp_path):
    k = kho_sua(tmp_path)
    assert bi_sua(k, 1) == [("L9-2020-QH14", "", False)]  # không có Luật Rừng thiêng trong nội dung mới
    assert bi_sua(k, 5) == []


def test_dieu_khong_sua_van_ban_khac_thi_khong_co(tmp_path):
    k = kho_sua(tmp_path)
    assert bi_sua(k, 4) == [] and bi_sua(k, 9) == []
    assert k.van_ban_bi_sua(f"{A}::D1") == [] and k.van_ban_bi_sua(f"{C}::D6") == []
    # văn bản không khai amends vẫn đọc được câu sửa (luật chính sửa luật khác ở điều khoản cuối)
    assert [(x["doc_id"], x["trong_kho"]) for x in k.van_ban_bi_sua(f"{B}::D1")] == [(A, True)]
    kq = k.tim("Điều 1 Luật 2/2025", NGAY)
    assert not any(f"{B}::D1" in c for c in kq["canh_bao"])


def test_dot_bien_ten_ngan_khong_khop_vao_ten_dai(tmp_path):
    k = kho_sua(tmp_path)
    assert bi_sua(k, 6) == [(CONG, "", True)]
    assert bi_sua(k, 7) == [(None, "", False)]  # "Luật Rừng thiêng nguyên sinh" không phải Luật Rừng thiêng


def test_dot_bien_ten_trung_chon_van_ban_trong_amends(tmp_path):
    assert bi_sua(kho_sua(tmp_path / "a"), 8) == [(DOI_CU, "", False)]
    assert bi_sua(kho_sua(tmp_path / "b", amends=()), 8) == [(DOI_MOI, "", True), (DOI_CU, "", False)]


def test_cau_sua_doi_nhan_dang_dong(tmp_path):
    assert td.cau_sua_doi("Điều 1. Phạm vi\n1. Luật này quy định về rừng.") == []
    assert td.cau_sua_doi("2. Sửa đổi khoản 3 Điều 5 như sau:") == []  # không nêu văn bản
    assert td.cau_sua_doi("1. Việc sửa đổi Luật Rừng thiêng do Quốc hội quyết định.") == []  # động từ không ở đầu
    assert td.cau_sua_doi("a) Bãi bỏ khoản 1 Điều 12 của Luật Đường sắt số 06/2017/QH14.")[0][1].endswith("06/2017/QH14.")
    assert td.cau_sua_doi("3. Bổ sung điểm c khoản 2 Điều 4 của luật sư") == []  # "luật sư" không phải tên văn bản


# ------------------------------------------------------------------ kho ngữ liệu thật (không cần thư viện)

@pytest.fixture(scope="module")
def kho_that():
    if not (ROOT / "data" / "citations" / "citations.json").exists():
        pytest.fail("chưa dựng dữ liệu: chạy build_all.py trước")
    return td.nap(ROOT)


def test_that_dieu_34_luat_dau_tu(kho_that):
    kq = kho_that.tim("Điều 34 Luật Đầu tư quy định gì?", NGAY)
    assert ma(kq)[0] == "L143-2025-QH15::D34"


def _nhan(kho, cau):
    return [x["doc_id"] for x in kho.nhan_van_ban(cau)[0]]


def test_that_ten_chung_kem_so_hieu_chi_nhan_ban_do(kho_that):
    # N3 (06/12/2026): Luật 61/2020 vào kho ngữ liệu; «Luật Đầu tư 143/2025» không được nhận cả Luật 61/2020 (bộ cu C16).
    assert _nhan(kho_that, "trước khi Luật Đầu tư 143/2025 có hiệu lực") == ["L143-2025-QH15"]
    assert _nhan(kho_that, "Luật Đầu tư số 143/2025 quy định") == ["L143-2025-QH15"]
    assert _nhan(kho_that, "Luật Đầu tư 61/2020 quy định chuyển tiếp") == ["L61-2020-QH14"]


def test_that_ten_chung_khong_kem_so_hieu_van_nhan_ca_hai(kho_that):
    # Ca cố ý sai cho phép gắn số hiệu: số hiệu không đứng liền sau tên, hoặc thuộc văn bản khác → giữ cả hai bản.
    assert set(_nhan(kho_that, "Luật Đầu tư quy định gì")) == {"L61-2020-QH14", "L143-2025-QH15"}
    assert {"L61-2020-QH14", "L143-2025-QH15"} <= set(_nhan(kho_that, "Luật Đầu tư và Nghị định 96/2026"))
    assert {"L61-2020-QH14", "L143-2025-QH15"} <= set(_nhan(kho_that, "Luật Đầu tư năm nay, xem thêm 143/2025"))
    # kiểm toán 13: số hiệu văn bản KHÁC đứng liền tên (nhánh không có bản chung), từ nối khác «số», tên kèm năm
    for cau in ("Luật Đầu tư 96/2026 quy định", "Luật Đầu tư số 96/2026 quy định"):
        assert set(_nhan(kho_that, cau)) == {"L61-2020-QH14", "L143-2025-QH15", "ND96-2026-CP"}, cau
    assert set(_nhan(kho_that, "Luật Đầu tư và 143/2025")) == {"L61-2020-QH14", "L143-2025-QH15"}
    assert _nhan(kho_that, "Luật Đầu tư 2020 quy định") == ["L61-2020-QH14"]
    assert _nhan(kho_that, "Luật Đất đai 31/2024 quy định") == ["L31-2024-QH15"]


def test_that_luat_dau_tu_cong_khong_nham_luat_dau_tu(kho_that):
    kq = kho_that.tim("Điều 18 Luật Đầu tư công", NGAY)
    # N3 (E-N3-03): Luật Đầu tư công 39/2019 vào kho ngữ liệu → tên nhận cả hai bản; «Điều 18» lấy bản có hiệu lực
    assert sorted(x["doc_id"] for x in kq["van_ban_nhan_ra"]) == ["L39-2019-QH14", "L58-2024-QH15"]
    assert ma(kq)[0] == "L58-2024-QH15::D18"
    assert ma(kho_that.tim("Điều 18 Luật Đầu tư công", date(2020, 6, 1)))[0] == "L39-2019-QH14::D18"
    assert ma(kho_that.tim("Luật Đầu tư công quy định Điều 18", NGAY))[0] == "L58-2024-QH15::D18"
    assert ma(kho_that.tim("Điều 18 Luật Đầu tư công 39/2019", NGAY))[0] == "L39-2019-QH14::D18"


def test_that_chay_dong_lenh_json(tmp_path):
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "tim_dieu.py"), "Điều 79 Luật Đất đai",
                        "--tai-ngay", "2026-11-08", "--json"], capture_output=True, text=True, encoding="utf-8",
                       cwd=tmp_path, timeout=120)
    assert p.returncode == 0, p.stderr
    kq = json.loads(p.stdout)
    assert kq["ket_qua"][0]["ma"] == "L31-2024-QH15::D79"
    assert list(tmp_path.iterdir()) == []  # không ghi tệp


def test_that_c15_thue_gtgt_canh_bao_chua_du_co_so(kho_that):
    """C15 rà soát 08/11: trả Điều 4 Luật 90/2025 (sửa Luật Thuế GTGT, chưa nạp) — phải có cảnh báo."""
    kq = kho_that.tim("Thuế suất thuế giá trị gia tăng đối với chuyển nhượng quyền sử dụng đất là bao nhiêu?", NGAY)
    assert "L90-2025-QH15::D4" in ma(kq)
    assert any("L90-2025-QH15::D4" in c and "Luật Thuế giá trị gia tăng" in c and tc.CHUA_DU in c for c in kq["canh_bao"])


def test_that_ten_nhieu_ban_chi_uu_tien_ban_co_hieu_luc(kho_that):
    # N3: «Luật Đầu tư» nhận cả 61/2020 (hết hiệu lực 01/3/2026) và 143/2025; chỉ bản có hiệu lực tại ngày tra được ưu tiên
    assert ma(kho_that.tim("Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", NGAY))[0] == "L143-2025-QH15::D30"
    cu = ma(kho_that.tim("Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", date(2025, 6, 1)))
    assert cu[0].startswith("L61-2020-QH14::"), cu[:3]



UU_TIEN_MOI_LAN_NEU = [  # kiểm toán 16: xét từng lần nêu, không chỉ lần nêu đầu của mỗi văn bản
    ("Luật Đầu tư hay 61/2020 quy định thế nào", NGAY, {"L61-2020-QH14", "L143-2025-QH15"}),
    ("Luật Đầu tư và Luật Đầu tư số 143/2025/QH15", NGAY, {"L143-2025-QH15"}),
    ("Luật Đầu tư 61/2020 quy định ký quỹ", NGAY, {"L61-2020-QH14"}),
    ("Luật Đầu tư công và 39/2019/QH14", NGAY, {"L39-2019-QH14", "L58-2024-QH15"}),
    ("Theo Luật Đầu tư thì ký quỹ thế nào", NGAY, {"L143-2025-QH15"}),
    ("Theo Luật Đầu tư thì ký quỹ thế nào", date(2020, 6, 1), {"L61-2020-QH14", "L143-2025-QH15"}),
]


@pytest.mark.parametrize("cau,ngay,mong", UU_TIEN_MOI_LAN_NEU)
def test_that_uu_tien_xet_moi_lan_neu(kho_that, cau, ngay, mong):
    nhan, _ = kho_that.nhan_van_ban(cau)
    assert kho_that._van_ban_uu_tien(nhan, ngay, None) == mong


def test_that_uu_tien_chi_lan_neu_dau_thi_sai(kho_that):
    # Ca cố ý sai: chỉ giữ lần nêu đầu (lỗi trước kiểm toán 16) thì «… hay 61/2020» mất 61/2020 → phép kiểm trên bắt được.
    nhan, _ = kho_that.nhan_van_ban(UU_TIEN_MOI_LAN_NEU[0][0])
    for x in nhan:
        x["lan_nhac"] = x["lan_nhac"][:1]
    assert kho_that._van_ban_uu_tien(nhan, NGAY, None) != UU_TIEN_MOI_LAN_NEU[0][2]

# ------------------------------------------------------------------ câu 57 (nợ E-N3-03, E-N3-04; Thủy Còi chốt 17/12/2026)

def _chi_dinh(kq):
    return [r["ma"] for r in kq["ket_qua"] if r["ly_do_chon"] == td.LY_DO_CHI_DINH]


def test_that_57_so_hieu_qua_bi_danh_khong_chu_so_thu_hep_ten_chung(kho_that):
    # (1) kiểm toán 16b: số hiệu đầy đủ liền tên chung, không có «số», nhận qua bí danh («143 2025 qh15», không có «/»)
    assert _nhan(kho_that, "Điều 1 Luật Đầu tư 143/2025/QH15") == ["L143-2025-QH15"]
    assert _nhan(kho_that, "Điều 18 Luật Đầu tư công 39/2019/QH14 quy định gì") == ["L39-2019-QH14"]
    assert _chi_dinh(kho_that.tim("Điều 1 Luật Đầu tư 143/2025/QH15", date(2025, 6, 1))) == ["L143-2025-QH15::D1"]
    assert td.la_so_hieu("143 2025 qh15") and td.la_so_hieu("61/2020") and not td.la_so_hieu("luật đầu tư")


def test_dot_bien_57_so_hieu_chi_xet_dau_gach_thi_khong_thu_hep(kho_that, monkeypatch):
    # Ca cố ý sai: chỉ coi chữ có «/» là số hiệu (lỗi 16b) → tên chung giữ cả hai bản, phép kiểm trên trượt.
    monkeypatch.setattr(td, "la_so_hieu", lambda chu: "/" in chu)
    assert _nhan(kho_that, "Điều 1 Luật Đầu tư 143/2025/QH15") != ["L143-2025-QH15"]


SO_NGOAI = "Câu hỏi nêu văn bản số {} — không có trong danh mục"


def test_that_57_so_hieu_ngoai_danh_muc_canh_bao_khong_chon_ban_khac(kho_that):
    # (2) số hiệu không có trong danh mục liền sau tên chung: không chọn Điều của bản khác, cảnh báo thiếu văn bản
    kq = kho_that.tim("Điều 1 Luật Đầu tư 67/2014", NGAY)
    assert _chi_dinh(kq) == [] and kq["van_ban_nhan_ra"] == []
    assert any(c.startswith(SO_NGOAI.format("67/2014")) and tc.CHUA_DU in c for c in kq["canh_bao"])
    kq = kho_that.tim("Luật Đầu tư số 67/2014/QH13 quy định ký quỹ thế nào", NGAY)
    assert kq["van_ban_nhan_ra"] == [] and any(c.startswith(SO_NGOAI.format("67/2014")) for c in kq["canh_bao"])
    # số hiệu đầy đủ đứng một mình (không liền tên) cũng cảnh báo; số hiệu có trong danh mục, ngày tháng thì không
    assert any(c.startswith(SO_NGOAI.format("67/2014"))
               for c in kho_that.tim("Luật số 67/2014/QH13 quy định gì về ký quỹ", NGAY)["canh_bao"])
    for cau in ("Luật số 61/2020/QH14 quy định gì về ký quỹ", "Hợp đồng ký ngày 15/6/2024 về ký quỹ",
                "Điều 1 Luật Đầu tư 61/2020"):
        assert not any(c.startswith("Câu hỏi nêu văn bản số") for c in kho_that.tim(cau, NGAY)["canh_bao"]), cau
    assert _chi_dinh(kho_that.tim("Điều 1 Luật Đầu tư 61/2020", NGAY)) == ["L61-2020-QH14::D1"]


def test_that_57_codex_v1_so_hieu_ngoai_chan_dieu_va_sai_ky_hieu(kho_that):
    # Codex vòng 1 PR #23: (NẶNG) «Điều 1» không ghép sang văn bản nêu sau số hiệu ngoài danh mục; (VỪA) xét mọi lần
    # nêu số hiệu ngoài danh mục; (VỪA) số hiệu đầy đủ sai ký hiệu là ngoài danh mục; (NHẸ) «_» trước số hiệu.
    kq = kho_that.tim("Điều 1 Luật Đầu tư 67/2014 so với Điều 18 Luật Đầu tư công 39/2019/QH14", NGAY)
    assert _chi_dinh(kq) == ["L39-2019-QH14::D18"]
    assert '"điều 1" thuộc văn bản ngoài danh mục — chưa chỉ định được.' in kq["canh_bao"]
    kq = kho_that.tim("Theo 67/2014/QH13, Điều 1 Luật Đầu tư 67/2014 quy định gì", NGAY)
    assert _chi_dinh(kq) == [] and kq["van_ban_nhan_ra"] == []
    kq = kho_that.tim("Điều 1 Luật Đầu tư 143/2025/QH99", NGAY)
    assert _chi_dinh(kq) == [] and any(c.startswith(SO_NGOAI.format("143/2025")) for c in kq["canh_bao"])
    assert _chi_dinh(kho_that.tim("Điều 30 Nghị định 31/2021/ND-CP", date(2025, 6, 1))) == ["ND31-2021-CP::D30"]
    assert not any(c.startswith("Câu hỏi nêu văn bản số") for c in kho_that.tim("_67/2014/QH13_ quy định", NGAY)["canh_bao"])


def test_dot_bien_57_khong_chan_thi_dieu_ghep_sai_van_ban(kho_that, monkeypatch):
    # Ca cố ý sai: bỏ vị trí chặn → «Điều 1» lại ghép sang Luật Đầu tư công 39/2019 (lỗi NẶNG Codex vòng 1).
    goc = kho_that._nhan_van_ban
    monkeypatch.setattr(kho_that, "_nhan_van_ban", lambda cau: goc(cau)[:3] + ([],))
    kq = kho_that.tim("Điều 1 Luật Đầu tư 67/2014 so với Điều 18 Luật Đầu tư công 39/2019/QH14", NGAY)
    assert _chi_dinh(kq) != ["L39-2019-QH14::D18"]


def test_dot_bien_57_so_hieu_ngoai_danh_muc_coi_nhu_co_thi_mat_canh_bao(kho_that, monkeypatch):
    # Ca cố ý sai: coi mọi số hiệu đầy đủ là có trong danh mục → mất cảnh báo cho «Luật số 67/2014/QH13».
    monkeypatch.setattr(kho_that, "_co_so_hieu_du", lambda so: True)
    assert not any(c.startswith(SO_NGOAI.format("67/2014"))
                   for c in kho_that.tim("Luật số 67/2014/QH13 quy định gì về ký quỹ", NGAY)["canh_bao"])


def test_that_57_khong_ban_nao_hieu_luc_tra_moi_ban_kem_canh_bao(kho_that):
    # (3) 01/6/2020: Luật Đầu tư 61/2020 (hiệu lực 01/01/2021) và 143/2025 đều chưa có hiệu lực → không tự chọn
    kq = kho_that.tim("Điều 1 Luật Đầu tư", date(2020, 6, 1))
    assert _chi_dinh(kq) == ["L143-2025-QH15::D1", "L61-2020-QH14::D1"]
    assert any("không bản nào có hiệu lực tại ngày tra" in c and "143/2025/QH15" in c and "61/2020/QH14" in c
               and tc.CHUA_DU in c for c in kq["canh_bao"])
    # đúng một bản có hiệu lực: chọn bản đó, không cảnh báo chọn thay
    kq = kho_that.tim("Điều 1 Luật Đầu tư", NGAY)
    assert _chi_dinh(kq) == ["L143-2025-QH15::D1"]
    assert not any("cùng tên" in c for c in kq["canh_bao"])


def _ca_hai_con_hieu_luc(kho, monkeypatch, cu="L61-2020-QH14"):
    """Giả định ca nhiều bản cùng có hiệu lực (dữ liệu thật không có): bản cũ coi như còn hiệu lực ở mọi ngày."""
    goc = kho._tinh_trang

    def tt(ma, ngay, hom_nay):
        r = dict(goc(ma, ngay, hom_nay))
        if ma.split("::")[0] == cu:
            r["tinh_trang_van_ban"] = "còn hiệu lực"
        return r
    monkeypatch.setattr(kho, "_tinh_trang", tt)
    monkeypatch.setattr(kho, "_het", {})


def test_that_57_nhieu_ban_cung_hieu_luc_chon_muon_nhat_kem_canh_bao(kho_that, monkeypatch):
    _ca_hai_con_hieu_luc(kho_that, monkeypatch)
    kq = kho_that.tim("Điều 1 Luật Đầu tư", NGAY)
    assert _chi_dinh(kq) == ["L143-2025-QH15::D1"]  # hiệu lực 01/3/2026, muộn hơn 01/01/2021
    assert any("cùng có hiệu lực tại ngày tra" in c and "muộn nhất Luật Đầu tư (143/2025/QH15)" in c
               and "bản khác cũng còn hiệu lực: Luật Đầu tư (61/2020/QH14)" in c for c in kq["canh_bao"])


def test_dot_bien_57_nhieu_ban_chon_som_nhat_thi_sai(kho_that, monkeypatch):
    # Ca cố ý sai: đảo ngày hiệu lực (chọn bản sớm nhất) → chọn 61/2020, phép kiểm trên trượt.
    _ca_hai_con_hieu_luc(kho_that, monkeypatch)
    goc = kho_that.ngay_hieu_luc_vb
    monkeypatch.setattr(kho_that, "ngay_hieu_luc_vb", lambda d: "".join(chr(0x7f - ord(c) + 0x20) for c in goc(d)))
    assert _chi_dinh(kho_that.tim("Điều 1 Luật Đầu tư", NGAY)) != ["L143-2025-QH15::D1"]


def test_that_luat_dat_dai_dieu_250_sua_luat_dau_tu_cu(kho_that):
    v = kho_that.van_ban_bi_sua("L31-2024-QH15::D250")
    assert [(x["doc_id"], x["trong_kho"]) for x in v] == [("L61-2020-QH14", True)]  # N3: 61/2020 đã nạp (E-N3-03)
    assert [x["doc_id"] for x in kho_that.van_ban_bi_sua("L90-2025-QH15::D7")] == ["L58-2024-QH15"]


# ------------------------------------------------------------------ thêm ngoài danh sách chính (chẩn đoán bộ ba, 11/11/2026)

X, Z, Y = "L21-2024-QH15", "L22-2024-QH15", "L23-2024-QH15"


@pytest.fixture
def tam_cho(monkeypatch):
    """Kho «đá quý» dựng cho danh sách chính 8 chỗ (trước B8 sau N1, SO_KET_QUA nâng 8 → 10, anh Dũng chọn 22/11/2026):
    các ca dùng kho này giữ đúng hình học 8 chỗ."""
    monkeypatch.setattr(td, "SO_KET_QUA", 8)


def kho_da_quy(tmp_path: Path) -> td.KhoTim:
    """X: 6 Điều giống nhau, điểm cao nhất; Z: 3 Điều điểm vừa; Y: 1 Điều điểm thấp hơn Z. Hỏi "đá quý" với 8 chỗ, trần
    5: danh sách chính = 5 Điều X + 3 Điều Z; Điều thứ 6 của X (hạng 6 chung) và Điều duy nhất của Y bị đẩy ra."""
    them_vb = {
        X: [nut(f"{X}::D{i}", "ARTICLE", "Khai thác đá quý, chế tác đá quý phải xin phép.", tieu_de=f"Điều {i}. Khai thác")
            for i in range(1, 7)],
        Z: [nut(f"{Z}::D{i}", "ARTICLE", "Vận chuyển đá quý.", tieu_de=f"Điều {i}. Vận chuyển") for i in range(1, 4)],
        Y: [nut(f"{Y}::D1", "ARTICLE", "Thuế đá quý nộp hằng năm tại kho bạc.", tieu_de="Điều 1. Thuế")],
    }
    them_dm = [{"doc_id": d, "status": "IN_CORPUS", "title": t, "number": n} for d, t, n in (
        (X, "Luật Khoáng vật", "21/2024/QH15"), (Z, "Luật Đường thủy nội bộ", "22/2024/QH15"),
        (Y, "Luật Thu ngân sách đặc thù", "23/2024/QH15"))]
    return kho_gia(tmp_path, them_vb=them_vb, them_dm=them_dm)


def ly_do(kq):
    return {r["ma"]: r["ly_do_chon"] for r in kq["ket_qua"]}


@pytest.mark.usefixtures("tam_cho")
def test_dieu_diem_cao_khong_bi_tran_moi_van_ban_chan(tmp_path):
    """N05: Điều hạng 6 chung nhưng thứ 6 trong văn bản — trần 5 không được chặn; Điều của danh sách chính giữ nguyên."""
    kq = kho_da_quy(tmp_path).tim("đá quý", NGAY)
    assert ma(kq)[:8] == [f"{X}::D{i}" for i in range(1, 6)] + [f"{Z}::D{i}" for i in range(1, 4)]
    assert ly_do(kq)[f"{X}::D6"] == td.LY_DO_VUOT_TRAN
    assert ly_do(kq)[f"{X}::D1"] == ly_do(kq)[f"{Z}::D3"] == td.LY_DO_TRUNG_CHU


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_nguoi_goi_dat_tran_thi_la_tran_cung(tmp_path):
    kq = kho_da_quy(tmp_path).tim("đá quý", NGAY, toi_da_moi_van_ban=5)
    assert f"{X}::D6" not in ma(kq) and len([m for m in ma(kq) if m.startswith(X)]) == 5


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_so_ket_qua_nho_thi_dieu_hang_6_khong_duoc_them(tmp_path):
    """Chỉ thêm Điều thuộc `so` hạng đầu chung: 5 chỗ thì hạng 6 không thuộc nhóm đầu."""
    assert f"{X}::D6" not in ma(kho_da_quy(tmp_path).tim("đá quý", NGAY, so=5))


@pytest.mark.usefixtures("tam_cho")
def test_dieu_dung_dau_van_ban_khac_co_cho(tmp_path):
    """N01: câu hỏi thuộc hai luật, luật thứ hai đứng đầu bằng một Điều nhưng hết chỗ — vẫn phải có."""
    kq = kho_da_quy(tmp_path).tim("đá quý", NGAY)
    assert ly_do(kq)[f"{Y}::D1"] == td.LY_DO_DAU_VAN_BAN
    assert len(ma(kq)) == len(set(ma(kq))) == 10
    assert f"{Y}::D1" in td.in_chu(kq) and td.LY_DO_DAU_VAN_BAN in td.in_chu(kq)


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_chi_bao_dam_hai_van_ban_thi_van_ban_thu_ba_mat_cho(tmp_path, monkeypatch):
    monkeypatch.setattr(td, "SO_VAN_BAN_BAO_DAM", 2)
    assert f"{Y}::D1" not in ma(kho_da_quy(tmp_path).tim("đá quý", NGAY))


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_diem_thap_hon_ty_le_thi_khong_bao_dam(tmp_path, monkeypatch):
    monkeypatch.setattr(td, "TY_LE_BAO_DAM", 0.99)
    kq = kho_da_quy(tmp_path).tim("đá quý", NGAY)
    assert f"{Y}::D1" not in ma(kq) and f"{X}::D6" in ma(kq)


def test_van_ban_neu_ten_kem_dieu_hieu_luc(kho):
    """N09: hỏi về một văn bản bằng lời không trùng chữ Điều hiệu lực — Điều hiệu lực của văn bản đó vẫn phải có."""
    kq = kho.tim("Bộ cấp giấy theo Luật sửa đổi Luật Rừng thiêng thì sao?", NGAY)
    assert [x["doc_id"] for x in kq["van_ban_nhan_ra"]] == [B]
    r = next(r for r in kq["ket_qua"] if r["ma"] == f"{B}::D2")
    assert r["ly_do_chon"] == td.LY_DO_HIEU_LUC and r["diem"] is None
    assert td.LY_DO_HIEU_LUC in td.in_chu(kq)


def test_dot_bien_khong_neu_ten_van_ban_thi_khong_kem_dieu_hieu_luc(kho):
    assert f"{B}::D2" not in ma(kho.tim("Bộ cấp giấy thì sao?", NGAY))


def test_dot_bien_metadata_khong_ghi_dieu_hieu_luc_thi_khong_kem(tmp_path):
    k = kho_gia(tmp_path)
    k.metadata = {}
    assert f"{B}::D2" not in ma(k.tim("Bộ cấp giấy theo Luật sửa đổi Luật Rừng thiêng thì sao?", NGAY))


def test_dieu_hieu_luc_khong_lap_khi_da_duoc_chi_dinh(kho):
    kq = kho.tim("Điều 2 Luật sửa đổi Luật Rừng thiêng", NGAY)
    assert ma(kq).count(f"{B}::D2") == 1 and kq["ket_qua"][0]["ly_do_chon"] == "chỉ định trong câu hỏi"


def test_dong_lenh_khong_dat_tran_thi_de_trong(tmp_path, monkeypatch):
    """Dòng lệnh không ghi --toi-da-moi-van-ban → tim() nhận None (trần có nới); ghi số → trần cứng."""
    nhan = []
    k = kho_gia(tmp_path)
    goc = k.tim
    monkeypatch.setattr(td, "nap", lambda **kw: k)
    monkeypatch.setattr(k, "tim", lambda *a: nhan.append(a[-1]) or goc(*a))
    for them in ([], ["--toi-da-moi-van-ban", "2"]):
        monkeypatch.setattr(sys, "argv", ["tim_dieu.py", "cấp giấy", "--tai-ngay", "2026-11-08", *them])
        assert td.main() == 0
    assert nhan == [None, 2]


def test_that_bang_tu_thong_dung_thuat_ngu_co_trong_kho(kho_that):
    """Mỗi dòng từ thông dụng: không trùng cách nói, và mỗi thuật ngữ có nguyên cụm trong ít nhất một Điều của kho
    ngữ liệu (thuật ngữ không có thật thì thêm vào câu tìm chỉ gây nhiễu)."""
    bang = json.loads((ROOT / "data" / "config" / "tu_thong_dung.json").read_text(encoding="utf-8"))["tu"]
    assert len(bang) >= 50
    cach_noi = [td.chuan(r["thong_dung"]) for r in bang]
    assert len(cach_noi) == len(set(cach_noi))
    chu = [" " + " ".join(td.tach_tu(kho_that.cay.chu(m))) + " " for m in kho_that.don_vi]
    thieu = [t for r in bang for t in r["thuat_ngu"]
             if not any(" " + " ".join(td.tach_tu(t)) + " " in c for c in chu)]
    assert thieu == []


@pytest.mark.parametrize("cau, thuat_ngu", [
    ("Cổ đông muốn sang tay cổ phần", "chuyển nhượng"),
    ("Nghị định này bắt đầu áp dụng lúc nào", "hiệu lực thi hành"),
    ("Mảnh đất đã có sổ thì góp vốn được chưa", "giấy chứng nhận quyền sử dụng đất"),
])
def test_that_loi_thuong_duoc_them_thuat_ngu(kho_that, cau, thuat_ngu):
    assert thuat_ngu in kho_that.tim(cau, NGAY)["tu_thong_dung_them"]


# ------------------------------------------------------------------ nhiều cách hỏi một lượt (hướng A, 11/11/2026)

DA_QUY = [f"{X}::D{i}" for i in range(1, 6)] + [f"{Z}::D{i}" for i in range(1, 4)] + [f"{X}::D6", f"{Y}::D1"]


def boi(kq):
    return {r["ma"]: [(b["cach_hoi"], b["hang"]) for b in r["tim_boi"]] for r in kq["ket_qua"]}


def test_mot_cach_hoi_thi_ket_qua_nhu_cu(kho):
    """Một cách hỏi (kể cả viết lặp lại, chỉ khác chữ hoa, dấu câu): đúng kết quả của tim(), không thêm trường nào."""
    mot = kho.tim("Làm sổ đỏ ở đâu?", NGAY)
    assert kho.tim_nhieu(["Làm sổ đỏ ở đâu?"], NGAY) == mot
    assert kho.tim_nhieu(["Làm sổ đỏ ở đâu?", "làm sổ đỏ ở đâu"], NGAY) == mot
    assert "cac_cach_hoi" not in mot and "tim_boi" not in mot["ket_qua"][0]


@pytest.mark.usefixtures("tam_cho")
def test_gop_chi_them_khong_bo(tmp_path):
    """Kết quả gộp chứa mọi Điều của từng cách hỏi, mỗi Điều một lần; phần mở rộng (cac_ma) cũng không mất."""
    k = kho_da_quy(tmp_path)
    cau = ["đá quý", "hồ sơ bản đồ", "ủy ban hòa giải cấp giấy"]
    rieng = [k.tim(c, NGAY) for c in cau]
    kq = k.tim_nhieu(cau, NGAY)
    assert ma(rieng[0]) == DA_QUY and f"{C}::D5" in ma(rieng[1]) and f"{A}::D2" in ma(rieng[2])
    assert len(ma(kq)) == len(set(ma(kq)))
    assert set(ma(kq)) == set().union(*(ma(r) for r in rieng))
    assert set(k.cac_ma(kq)) == set().union(*(k.cac_ma(r) for r in rieng))
    assert kq["cac_cach_hoi"] == cau and kq["cau_hoi"] == "đá quý"
    assert [x["ma"] for x in kq["theo_cach_hoi"]] == [ma(r) for r in rieng]
    assert [x["cach_hoi"] for x in kq["theo_cach_hoi"]] == [1, 2, 3]


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_bo_cach_hoi_thu_hai_thi_mat_dieu_dich(tmp_path):
    """Lời thường không trùng chữ ("giấy tờ nộp kèm") không ra Điều 5 nghị định; thêm cách hỏi bằng thuật ngữ thì ra."""
    k = kho_da_quy(tmp_path)
    assert f"{C}::D5" not in ma(k.tim_nhieu(["đá quý"], NGAY))
    kq = k.tim_nhieu(["đá quý", "hồ sơ bản đồ"], NGAY)
    assert boi(kq)[f"{C}::D5"] == [(2, 1)]


@pytest.mark.usefixtures("tam_cho")
def test_gop_ghi_cach_hoi_tim_ra_va_hang(tmp_path):
    kq = kho_da_quy(tmp_path).tim_nhieu(["đá quý", "thuế kho bạc"], NGAY)
    b = boi(kq)
    assert b[f"{Y}::D1"] == [(1, 10), (2, 1)]
    assert b[f"{X}::D1"] == [(1, 1)] and b[f"{X}::D6"] == [(1, 9)]
    r = next(r for r in kq["ket_qua"] if r["ma"] == f"{Y}::D1")
    assert [x["ly_do_chon"] for x in r["tim_boi"]] == [td.LY_DO_DAU_VAN_BAN, td.LY_DO_TRUNG_CHU]
    assert r["ly_do_chon"] == td.LY_DO_TRUNG_CHU and r["diem"] == r["tim_boi"][1]["diem"]  # bản ghi ở hạng tốt nhất


@pytest.mark.usefixtures("tam_cho")
def test_thu_tu_gop_dieu_nhieu_cach_hoi_tim_ra_dung_tren(tmp_path):
    """Điều 1 luật Y: hạng 10 ở cách hỏi 1, hạng 1 ở cách hỏi 2 → tổng 1/hạng = 1,1, đứng trên Điều hạng 1 của một
    cách hỏi (1,0); các Điều còn lại giữ thứ tự theo hạng."""
    k = kho_da_quy(tmp_path)
    kq = k.tim_nhieu(["đá quý", "thuế kho bạc"], NGAY)
    assert ma(kq)[:3] == [f"{Y}::D1", f"{X}::D1", f"{X}::D2"]
    assert [m for m in ma(kq) if m in DA_QUY[:9]] == DA_QUY[:9]


@pytest.mark.usefixtures("tam_cho")
def test_thu_tu_gop_theo_tong_1_tren_hang_khong_chi_dem_cach_hoi(tmp_path):
    """Ba Điều luật Z: hạng 6, 7, 8 ở cách hỏi 1 và hạng 1, 2, 3 ở cách hỏi 2 → tổng 1,17 · 0,64 · 0,46, xen với Điều
    luật X chỉ một cách hỏi tìm ra (1 · 0,5 · 0,33). Chỉ đếm số cách hỏi thì cả ba Điều Z đứng trên Điều 1 luật X."""
    kq = kho_da_quy(tmp_path).tim_nhieu(["đá quý", "vận chuyển"], NGAY)
    assert boi(kq)[f"{Z}::D2"] == [(1, 7), (2, 2)]
    assert ma(kq)[:6] == [f"{Z}::D1", f"{X}::D1", f"{Z}::D2", f"{X}::D2", f"{Z}::D3", f"{X}::D3"]


@pytest.mark.usefixtures("tam_cho")
def test_dot_bien_bo_cach_hoi_thi_dieu_do_ve_cuoi(tmp_path):
    assert ma(kho_da_quy(tmp_path).tim_nhieu(["đá quý"], NGAY))[-1] == f"{Y}::D1"


@pytest.mark.usefixtures("tam_cho")
def test_thu_tu_gop_bang_tong_thi_theo_so_cach_hoi_roi_ma(tmp_path):
    """Hai cách hỏi cho cùng danh sách: thứ tự giữ nguyên, mỗi Điều do cả hai tìm ra."""
    k = kho_da_quy(tmp_path)
    kq = k.tim_nhieu(["đá quý", "đá quý thì sao"], NGAY)
    assert ma(kq) == DA_QUY and all(len(v) == 2 for v in boi(kq).values())


@pytest.mark.usefixtures("tam_cho")
def test_gop_dieu_chi_dinh_o_cach_hoi_sau_van_len_dau(tmp_path):
    k = kho_da_quy(tmp_path)
    kq = k.tim_nhieu(["đá quý", "khoản 1 Điều 2 Luật Rừng thiêng"], NGAY)
    r = kq["ket_qua"][0]
    assert r["ma"] == f"{A}::D2" and r["ly_do_chon"] == td.LY_DO_CHI_DINH and r["diem"] is None
    assert r["nut_chi_dinh"] == [{"nut": f"{A}::D2::K1", "tinh_trang_nut": "nguyên văn"}]
    assert ma(kq)[1] == f"{X}::D1"


def test_gop_dieu_chi_dinh_giu_khi_cach_hoi_khac_tim_ra_bang_chu(kho):
    """Cách hỏi 1 ra Điều 2 theo chữ (hạng 1), cách hỏi 2 chỉ định khoản 1 Điều 2: vẫn là chỉ định, giữ nút chỉ định."""
    kq = kho.tim_nhieu(["ủy ban hòa giải", "khoản 1 Điều 2 Luật Rừng thiêng"], NGAY)
    r = kq["ket_qua"][0]
    assert r["ma"] == f"{A}::D2" and r["ly_do_chon"] == td.LY_DO_CHI_DINH and r["diem"] is None
    assert [n["nut"] for n in r["nut_chi_dinh"]] == [f"{A}::D2::K1"]
    assert [b["ly_do_chon"] for b in r["tim_boi"]] == [td.LY_DO_TRUNG_CHU, td.LY_DO_CHI_DINH]


def test_gop_canh_bao_rieng_ghi_so_cach_hoi(kho):
    kq = kho.tim_nhieu(["thuế suất", "Làm sổ đỏ ở đâu?", "Điều kiện theo Luật Suối nguồn"], NGAY)
    cb = kq["canh_bao"]
    assert f"Cách hỏi 1: Không tìm thấy Điều nào — {tc.CHUA_DU}." in cb
    assert not any(c.startswith("Không tìm thấy") for c in cb)
    chua_nap = [c for c in cb if "chưa nạp vào kho ngữ liệu" in c]
    assert len(chua_nap) == 1 and chua_nap[0].startswith("Cách hỏi 3: Luật Suối nguồn") and tc.CHUA_DU in chua_nap[0]
    assert [x["doc_id"] for x in kq["van_ban_nhan_ra"]] == ["L9-2020-QH14"]
    assert kq["tu_thong_dung_them"] == ["giấy chứng nhận khai thác"]
    assert f"{A}::D1" in ma(kq)


def test_dot_bien_moi_cach_hoi_deu_khong_ra_thi_chua_du_co_so_chung(kho):
    kq = kho.tim_nhieu(["thuế suất", "nhập khẩu"], NGAY)
    assert kq["ket_qua"] == [] and f"Không tìm thấy Điều nào — {tc.CHUA_DU}." in kq["canh_bao"]


def test_gop_canh_bao_chung_khong_lap(tmp_path):
    """Cảnh báo giống nhau ở mọi cách hỏi (thiếu thư viện) chỉ ghi một lần, không kèm số cách hỏi."""
    k = kho_gia(tmp_path, loi="LoiThuVien: không thấy thư viện")
    k.hang = k.cac_the = None
    kq = k.tim_nhieu(["cấp giấy", "phí thủy lợi"], NGAY)
    assert [c for c in kq["canh_bao"] if "Không tra được hiệu lực" in c] == \
        [f"Không tra được hiệu lực (LoiThuVien: không thấy thư viện) — tình trạng ghi {tc.CHUA_DU}."]


def test_gop_canh_bao_dieu_sua_van_ban_chua_nap_khong_mat(tmp_path):
    kq = kho_sua(tmp_path).tim_nhieu(["cấp giấy", "Điều 1 Luật 5/2025 sửa gì?"], NGAY)
    cb = [c for c in kq["canh_bao"] if f"{S}::D1" in c]
    assert len(cb) == 1 and cb[0].startswith("Cách hỏi 2: ") and "Luật Suối nguồn (9/2020/QH14)" in cb[0] \
        and tc.CHUA_DU in cb[0]


def test_nhieu_cach_hoi_tu_choi_rong_va_qua_nhieu(kho):
    with pytest.raises(td.LoiTimDieu):
        kho.tim_nhieu(["cấp giấy", "  "], NGAY)
    with pytest.raises(td.LoiTimDieu):
        kho.tim_nhieu([], NGAY)
    cau = [f"cấp giấy {i}" for i in range(td.TOI_DA_CACH_HOI + 1)]
    assert len(kho.tim_nhieu(cau[:-1], NGAY)["cac_cach_hoi"]) == td.TOI_DA_CACH_HOI
    with pytest.raises(td.LoiTimDieu, match="quá 6 cách hỏi"):
        kho.tim_nhieu(cau, NGAY)


@pytest.mark.usefixtures("tam_cho")
def test_nhieu_cach_hoi_giu_ngay_tra_va_tran(tmp_path):
    """Mỗi cách hỏi tìm với đúng ngày tra, số Điều và trần người gọi đặt."""
    k = kho_da_quy(tmp_path)
    kq = k.tim_nhieu(["đá quý", "Khoản 1 Điều 2 Luật Rừng thiêng"], date(2027, 1, 1), toi_da_moi_van_ban=5)
    assert kq["ngay_tra"] == "2027-01-01" and f"{X}::D6" not in ma(kq)
    assert kq["ket_qua"][0]["sua_doi"][0]["co_hieu_luc"] is True
    assert f"{X}::D6" not in ma(k.tim_nhieu(["đá quý", "cấp giấy"], NGAY, so=5))


@pytest.mark.usefixtures("tam_cho")
def test_in_chu_nhieu_cach_hoi(tmp_path):
    k = kho_da_quy(tmp_path)
    s = td.in_chu(k.tim_nhieu(["đá quý", "thuế kho bạc"], NGAY))
    assert "Cách hỏi 1: đá quý — 10 Điều" in s and "Cách hỏi 2: thuế kho bạc — 1 Điều" in s
    assert "[cách hỏi 1 (hạng 10), 2 (hạng 1)]" in s and "[cách hỏi 1 (hạng 1)]" in s
    assert "cách hỏi" not in td.in_chu(k.tim("đá quý", NGAY)).lower()


def test_that_chay_dong_lenh_nhieu_cach_hoi(tmp_path):
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "tim_dieu.py"), "Điều 79 Luật Đất đai",
                        "Điều 34 Luật Đầu tư", "--tai-ngay", "2026-11-08", "--json"], capture_output=True, text=True,
                       encoding="utf-8", cwd=tmp_path, timeout=120)
    assert p.returncode == 0, p.stderr
    kq = json.loads(p.stdout)
    assert kq["cac_cach_hoi"] == ["Điều 79 Luật Đất đai", "Điều 34 Luật Đầu tư"]
    assert [r["ma"] for r in kq["ket_qua"][:2]] == ["L31-2024-QH15::D79", "L143-2025-QH15::D34"]
    assert set(r["ma"] for r in kq["ket_qua"]) == set(sum((x["ma"] for x in kq["theo_cach_hoi"]), []))
    assert list(tmp_path.iterdir()) == []


def test_that_nhieu_cach_hoi_khong_kem_hon_tung_cach(kho_that):
    cau = ["Cổ đông muốn sang tay cổ phần", "Mảnh đất đã có sổ thì góp vốn được chưa",
           "Điều kiện chuyển nhượng dự án bất động sản"]
    kq = kho_that.tim_nhieu(cau, NGAY)
    for c in cau:
        assert set(kho_that.cac_ma(kho_that.tim(c, NGAY))) <= set(kho_that.cac_ma(kq))


# ------------------------------------------------------------------ ưu tiên văn bản còn hiệu lực (B8 sau N1, 22/11/2026)
# Anh Dũng chọn 22/11/2026: Điều của văn bản hết hiệu lực tại ngày tra được nửa điểm (trừ văn bản nêu tên trong câu
# hỏi); IDF, độ dài trung bình chỉ tính trên văn bản không có ngày hết hiệu lực trong thẻ.
CU, MOI = "ND7-2021-CP", "ND8-2026-CP"


def kho_cu_moi(tmp_path: Path, co_ban_cu: bool = True) -> td.KhoTim:
    """CU (hết hiệu lực 01/3/2026) và MOI (thay CU) có Điều 5 cùng chữ; CU thêm 30 Điều chứa «đá ong» (làm IDF đổi nếu
    tính CU vào thống kê)."""
    chu = "Điều kiện ngừng khai thác đá ong tại mỏ nhỏ."
    them_vb = {MOI: [nut(f"{MOI}::D5", "ARTICLE", chu, tieu_de="Điều 5. Ngừng khai thác")]}
    them_dm = [{"doc_id": MOI, "status": "IN_CORPUS", "title": "Nghị định khai thác mới", "number": "8/2026/NĐ-CP"}]
    cac_the = {d: the(d, s) for d, s in ((A, "1/2024/QH15"), (B, "2/2025/QH15"), (C, "3/2025/NĐ-CP"),
                                         (CONG, "4/2024/QH15"))}
    cac_the[MOI] = the(MOI, "8/2026/NĐ-CP", loai="Nghị định", ngay_hieu_luc="2026-03-01")
    if co_ban_cu:
        them_vb[CU] = [nut(f"{CU}::D5", "ARTICLE", chu, tieu_de="Điều 5. Ngừng khai thác")] + [
            nut(f"{CU}::D{i}", "ARTICLE", f"Đá ong loại {i} khai thác theo giấy phép.", tieu_de=f"Điều {i}. Loại {i}")
            for i in range(10, 40)]
        them_dm.append({"doc_id": CU, "status": "IN_CORPUS", "title": "Nghị định khai thác cũ", "number": "7/2021/NĐ-CP",
                        "short_names": ["Nghị định 7/2021"]})
        cac_the[CU] = the(CU, "7/2021/NĐ-CP", loai="Nghị định", ngay_hieu_luc="2021-03-01",
                          ngay_het_hieu_luc="2026-03-01", tinh_trang="hết hiệu lực", bi_thay_the_boi=["8/2026/NĐ-CP"])
    return kho_gia(tmp_path, them_vb=them_vb, them_dm=them_dm, cac_the=cac_the)


def diem(kq):
    return {r["ma"]: r["diem_tho"] for r in kq["ket_qua"]}


def test_van_ban_het_hieu_luc_tai_ngay_tra_duoc_nua_diem(tmp_path):
    kq = kho_cu_moi(tmp_path).tim("ngừng khai thác đá ong mỏ nhỏ", NGAY)
    r = {x["ma"]: x for x in kq["ket_qua"]}
    assert r[f"{CU}::D5"]["tinh_trang_van_ban"] == td.TINH_TRANG_HET
    assert diem(kq)[f"{CU}::D5"] == pytest.approx(td.HE_SO_HET_HIEU_LUC * diem(kq)[f"{MOI}::D5"], rel=1e-12)
    assert ma(kq).index(f"{MOI}::D5") < ma(kq).index(f"{CU}::D5")


def test_truoc_ngay_het_hieu_luc_khong_ha_diem(tmp_path):
    kq = kho_cu_moi(tmp_path).tim("ngừng khai thác đá ong mỏ nhỏ", date(2025, 6, 1))
    assert diem(kq)[f"{CU}::D5"] == diem(kq)[f"{MOI}::D5"]


def test_van_ban_het_hieu_luc_neu_ten_trong_cau_hoi_khong_ha_diem(tmp_path):
    kq = kho_cu_moi(tmp_path).tim("ngừng khai thác đá ong mỏ nhỏ theo Nghị định 7/2021", NGAY)
    assert CU in [x["doc_id"] for x in kq["van_ban_nhan_ra"]]
    assert ma(kq)[0] == f"{CU}::D5"


def test_dot_bien_he_so_1_thi_van_ban_het_hieu_luc_khong_bi_ha(tmp_path, monkeypatch):
    monkeypatch.setattr(td, "HE_SO_HET_HIEU_LUC", 1.0)
    kq = kho_cu_moi(tmp_path).tim("ngừng khai thác đá ong mỏ nhỏ", NGAY)
    assert diem(kq)[f"{CU}::D5"] == diem(kq)[f"{MOI}::D5"]


def test_nap_van_ban_co_ngay_het_hieu_luc_khong_doi_diem_van_ban_dang_ap_dung(tmp_path):
    """Thêm văn bản cũ (có ngày hết hiệu lực trong thẻ) vào kho không làm đổi điểm Điều của văn bản đang áp dụng."""
    co = kho_cu_moi(tmp_path / "co").tim("ngừng khai thác đá ong mỏ nhỏ", NGAY)
    khong = kho_cu_moi(tmp_path / "khong", co_ban_cu=False).tim("ngừng khai thác đá ong mỏ nhỏ", NGAY)
    assert CU not in {tc.doc_id_cua(m) for m in ma(khong)}
    assert diem(co)[f"{MOI}::D5"] == diem(khong)[f"{MOI}::D5"]


def test_dot_bien_tinh_ca_van_ban_het_hieu_luc_vao_thong_ke_thi_diem_doi(tmp_path):
    k = kho_cu_moi(tmp_path / "co")
    goc = diem(k.tim("ngừng khai thác đá ong mỏ nhỏ", NGAY))[f"{MOI}::D5"]
    k.chi_muc = td.ChiMuc({m: k.cay.chu(m) for m in k.don_vi}, k.tieu_de)  # đột biến: không bỏ văn bản cũ khỏi thống kê
    assert diem(k.tim("ngừng khai thác đá ong mỏ nhỏ", NGAY))[f"{MOI}::D5"] != goc


def test_bo_thong_ke_lay_tu_the_ngay_het_hieu_luc(tmp_path):
    k = kho_cu_moi(tmp_path)
    assert k.bo_thong_ke == {CU}
    assert k.chi_muc.n == len(k.don_vi) - 31


# ------------------------------------------------------------------ C4: Điều chuyển tiếp của văn bản thay thế (05/12/2026)

R = "L7-2026-QH15"


def kho_thay(tmp_path: Path, het_a: bool = True, r_hieu_luc: str = "2026-01-01", r_vb=None) -> td.KhoTim:
    """A (Luật Rừng thiêng) bị R thay thế: R có Chương «Quy định chuyển tiếp» gồm D10, D11, D12 (D12 nói về cấp giấy)
    và Điều hiệu lực thi hành D13 cũng nằm trong Chương đó; D9 tiêu đề «… trước ngày Luật này có hiệu lực»."""
    cac_the = {d: the(d, s) for d, s in ((A, "1/2024/QH15"), (B, "2/2025/QH15"), (C, "3/2025/NĐ-CP"),
                                          (CONG, "4/2024/QH15"), (R, "7/2026/QH15"))}
    if het_a:
        cac_the[A].update(tinh_trang="hết hiệu lực", ngay_het_hieu_luc="2026-01-01")
    cac_the[R].update(ngay_hieu_luc=r_hieu_luc)
    if r_vb is None:
        r_vb = [
            nut(f"{R}::D1", "ARTICLE", "Phạm vi điều chỉnh về rừng.", tieu_de="Điều 1. Phạm vi"),
            nut(f"{R}::D9", "ARTICLE", "Hợp đồng ký trước ngày đó tiếp tục thực hiện.",
                tieu_de="Điều 9. Hợp đồng ký trước ngày Luật này có hiệu lực thi hành"),
            nut(f"{R}::C5", "CHAPTER", tieu_de="Chương V. QUY ĐỊNH CHUYỂN TIẾP VÀ HIỆU LỰC", con=[
                nut(f"{R}::D10", "ARTICLE", "Hồ sơ đã nộp được giải quyết tiếp.", tieu_de="Điều 10. Hồ sơ đã nộp"),
                nut(f"{R}::D11", "ARTICLE", "Dự án đang thực hiện tiếp tục.", tieu_de="Điều 11. Dự án đang thực hiện"),
                nut(f"{R}::D12", "ARTICLE", "Cơ quan cấp giấy chứng nhận khai thác cấp lại giấy đã cấp.",
                    tieu_de="Điều 12. Giấy đã cấp"),
                nut(f"{R}::D13", "ARTICLE", "Luật này có hiệu lực từ ngày 01 tháng 01 năm 2026.",
                    tieu_de="Điều 13. Hiệu lực thi hành")])]
    k = kho_gia(tmp_path, cac_the=cac_the, them_vb={R: r_vb},
                them_dm=[{"doc_id": R, "status": "IN_CORPUS", "title": "Luật Rừng thiêng mới", "number": "7/2026/QH15"}])
    k.van_ban[A]["superseded_by"] = [R]
    k.metadata[R] = {"dates": {"effective": {"value": r_hieu_luc, "evidence_node": f"{R}::D13"}}}
    k.chuyen_tiep = k._dieu_chuyen_tiep()
    return k


def chuyen_tiep(kq):
    return [r["ma"] for r in kq["ket_qua"] if r["ly_do_chon"] == td.LY_DO_CHUYEN_TIEP]


def test_nhan_dien_dieu_chuyen_tiep_bo_dieu_hieu_luc(tmp_path):
    assert kho_thay(tmp_path).chuyen_tiep[R] == [f"{R}::D9", f"{R}::D10", f"{R}::D11", f"{R}::D12"]


def test_van_ban_neu_ten_het_hieu_luc_kem_dieu_chuyen_tiep_van_ban_thay_the(tmp_path):
    kq = kho_thay(tmp_path).tim("Cơ quan cấp giấy theo Luật Rừng thiêng", NGAY)
    # 2 Điều chọn: D12 (trùng chữ «cấp giấy», đã có ở danh sách chính nên không thêm lần nữa) rồi D9 (thứ tự văn bản)
    assert chuyen_tiep(kq) == [f"{R}::D9"] and f"{R}::D12" in ma(kq)
    assert f"{R}::D10" not in ma(kq) and f"{R}::D11" not in ma(kq)
    assert all(r["diem"] is None for r in kq["ket_qua"] if r["ly_do_chon"] == td.LY_DO_CHUYEN_TIEP)
    cb = [c for c in kq["canh_bao"] if "được thay thế bởi" in c]
    assert len(cb) == 1 and all(f"{R}::D{i}" in cb[0] for i in (9, 10, 11, 12)) and f"{R}::D13" not in cb[0]
    assert td.LY_DO_CHUYEN_TIEP in td.in_chu(kq)


def test_dot_bien_van_ban_neu_ten_con_hieu_luc_thi_khong_kem(tmp_path):
    kq = kho_thay(tmp_path, het_a=False).tim("Cơ quan cấp giấy theo Luật Rừng thiêng", NGAY)
    assert chuyen_tiep(kq) == [] and not any("được thay thế bởi" in c for c in kq["canh_bao"])


def test_dot_bien_van_ban_thay_the_chua_hieu_luc_thi_khong_kem(tmp_path):
    kq = kho_thay(tmp_path, r_hieu_luc="2027-01-01").tim("Cơ quan cấp giấy theo Luật Rừng thiêng", NGAY)
    assert chuyen_tiep(kq) == [] and not any("được thay thế bởi" in c for c in kq["canh_bao"])


def test_dot_bien_khong_neu_ten_van_ban_thi_khong_kem_chuyen_tiep(tmp_path):
    assert chuyen_tiep(kho_thay(tmp_path).tim("Cơ quan cấp giấy chứng nhận khai thác", NGAY)) == []


def test_dot_bien_so_dieu_chuyen_tiep_mot(tmp_path, monkeypatch):
    monkeypatch.setattr(td, "SO_DIEU_CHUYEN_TIEP", 1)
    kq = kho_thay(tmp_path).tim("Cơ quan cấp giấy theo Luật Rừng thiêng", NGAY)
    assert chuyen_tiep(kq) == [] and f"{R}::D9" not in ma(kq)


def test_dot_bien_bo_diem_thi_chon_theo_thu_tu(tmp_path):
    """Câu không trùng chữ Điều chuyển tiếp nào: chọn 2 Điều đầu theo thứ tự trong văn bản."""
    assert chuyen_tiep(kho_thay(tmp_path).tim("Phí theo Luật Rừng thiêng", NGAY)) == [f"{R}::D9", f"{R}::D10"]


def test_van_ban_thay_the_khong_co_dieu_chuyen_tiep_thi_chi_canh_bao(tmp_path):
    k = kho_thay(tmp_path, r_vb=[nut(f"{R}::D1", "ARTICLE", "Phạm vi.", tieu_de="Điều 1. Phạm vi"),
                                 nut(f"{R}::D13", "ARTICLE", "Hiệu lực.", tieu_de="Điều 13. Hiệu lực thi hành")])
    kq = k.tim("Cơ quan cấp giấy theo Luật Rừng thiêng", NGAY)
    assert chuyen_tiep(kq) == []
    assert any("không nhận ra Điều chuyển tiếp riêng" in c for c in kq["canh_bao"])


def test_that_nghi_dinh_31_kem_dieu_chuyen_tiep_nghi_dinh_96(kho_that):
    kq = kho_that.tim("Thủ tục chấp thuận chủ trương đầu tư theo Nghị định 31/2021", date(2026, 12, 5))
    ct = chuyen_tiep(kq)
    assert len(ct) == 2 and all(m.startswith("ND96-2026-CP::D1") for m in ct)
    # trước ngày Nghị định 31/2021 hết hiệu lực: không kèm
    assert chuyen_tiep(kho_that.tim("Thủ tục chấp thuận chủ trương đầu tư theo Nghị định 31/2021",
                                    date(2025, 6, 1))) == []
