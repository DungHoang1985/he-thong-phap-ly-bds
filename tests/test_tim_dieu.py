"""tests/test_tim_dieu.py
Tìm Điều theo câu hỏi (scripts/tim_dieu.py, Đ4 rà soát 08/11/2026). Kiểm trên kho giả (văn bản, danh mục, dẫn chiếu,
bảng sửa đổi, thẻ giả — không chạm thư viện): nhận tên văn bản (tên dài trước, "số/năm", văn bản chưa nạp → cảnh báo),
"khoản K Điều N <tên văn bản>" đưa thẳng lên đầu và đúng văn bản, từ thông dụng thêm thuật ngữ, tình trạng tại ngày và
hàng sửa đổi (kèm Điều sửa, Điều hiệu lực của văn bản sửa), dẫn chiếu đi và dẫn chiếu đến riêng (bỏ câu liệt kê), tối đa
mỗi văn bản, thiếu thư viện → CHƯA ĐỦ CƠ SỞ; các ca đột biến (bỏ một thành phần → kết quả phải đổi). Hai ca chạy trên kho
ngữ liệu thật: "Điều 34 Luật Đầu tư", "Luật Đầu tư công".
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


def kho_gia(tmp_path: Path, tu_thong_dung=None, dan_chieu=None, hang=None, cac_the=None, loi="") -> td.KhoTim:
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
    ]}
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


# ------------------------------------------------------------------ kho ngữ liệu thật (không cần thư viện)

@pytest.fixture(scope="module")
def kho_that():
    if not (ROOT / "data" / "citations" / "citations.json").exists():
        pytest.fail("chưa dựng dữ liệu: chạy build_all.py trước")
    return td.nap(ROOT)


def test_that_dieu_34_luat_dau_tu(kho_that):
    kq = kho_that.tim("Điều 34 Luật Đầu tư quy định gì?", NGAY)
    assert ma(kq)[0] == "L143-2025-QH15::D34"


def test_that_luat_dau_tu_cong_khong_nham_luat_dau_tu(kho_that):
    kq = kho_that.tim("Điều 18 Luật Đầu tư công", NGAY)
    assert [x["doc_id"] for x in kq["van_ban_nhan_ra"]] == ["L58-2024-QH15"]
    assert ma(kq)[0] == "L58-2024-QH15::D18"


def test_that_chay_dong_lenh_json(tmp_path):
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "tim_dieu.py"), "Điều 79 Luật Đất đai",
                        "--tai-ngay", "2026-11-08", "--json"], capture_output=True, text=True, encoding="utf-8",
                       cwd=tmp_path, timeout=120)
    assert p.returncode == 0, p.stderr
    kq = json.loads(p.stdout)
    assert kq["ket_qua"][0]["ma"] == "L31-2024-QH15::D79"
    assert list(tmp_path.iterdir()) == []  # không ghi tệp
