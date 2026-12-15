"""tests/test_kiem_phieu_gd3.py — máy kiểm phiếu GĐ3 Mẫu 1–7 (G3A, 14/12/2026; kế hoạch ke-hoach-G3A.md bản 3 mục 3,
mục 8 điều kiện 4, 5; T4, T5, T6).

Tám phiếu mẫu giả định ở `du-lieu-gd3/gia-dinh/phieu/` (Mẫu 1–7 và một phiếu sửa lỗi) phải hợp lệ và dấu vết không lệch.
Mỗi ca `dot_bien` làm hỏng đúng một luật và phải bị bắt đúng mã kiểm. Kho ngữ liệu thật (đã dựng trong data/) — thiếu
thì kiểm thử HỎNG, không bỏ qua (Sàn 2.1).
"""

from __future__ import annotations

import copy
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

import dau_vet
import hieu_luc_rieng
import kiem_phieu as kp
import kiem_phieu_gd3 as kg
import tra_cuu

ROOT = Path(__file__).resolve().parent.parent

THU_MUC_PHIEU = ROOT / "du-lieu-gd3/gia-dinh/phieu"
HOM_NAY = date(2026, 12, 14)
GIT_CO_DINH = {"commit": "0" * 40, "cay_sach": True}


@pytest.fixture(scope="module")
def kho():
    goc = Path(os.environ.get("THU_VIEN_VBPL") or r"D:\CLAUDE\van-ban-phap-luat")
    cay, hang, the = tra_cuu.nap_mac_dinh(goc)
    return cay, hang, the, hieu_luc_rieng.nap_mac_dinh(goc, the)


def doc(ma: str) -> dict:
    return yaml.safe_load((THU_MUC_PHIEU / f"{ma}.yaml").read_text(encoding="utf-8"))


def du_lieu_cua(p: dict) -> tuple[dict, dict, dict]:
    m = dau_vet.thu_ma_gd3(p)
    tep = dau_vet.tim_tep(m["ho_so"] + m["ban_do"])
    d = {k: yaml.safe_load(v.read_text(encoding="utf-8")) for k, v in tep.items()}
    return ({k: v for k, v in d.items() if k.startswith("HS-")}, {k: v for k, v in d.items() if k.startswith("BD-")},
            tep)


def chay(kho, p: dict, ho_so=None, ban_do=None, hien_trang=None, tinh_hien_trang=True) -> dict:
    cay, hang, the, rieng = kho
    hs, bd, tep = du_lieu_cua(p)
    hs = hs if ho_so is None else ho_so
    bd = bd if ban_do is None else ban_do
    if hien_trang is None and tinh_hien_trang:
        hien_trang = dau_vet.lap(p, cay, hang, the, rieng, tep, GIT_CO_DINH, dau_vet.SO_TAY_HIEN_HANH)
    return kp.kiem(p, cay, hang, the, HOM_NAY, rieng, ho_so=hs, ban_do=bd, hien_trang=hien_trang)


def ma_loi(kq: dict) -> set[str]:
    return {x["ma_kiem"] for x in kq["loi"]}


CAC_PHIEU = sorted(f.stem for f in THU_MUC_PHIEU.glob("PT-*.yaml"))


# ------------------------------------------------------------------ phiếu mẫu hợp lệ, đủ bảy mẫu

def test_du_bay_mau_va_phieu_sua_loi():
    mau = {doc(m)["mau"] for m in CAC_PHIEU}
    assert mau == set(range(1, 8)), mau
    assert any(doc(m).get("loai") == "sua_loi" for m in CAC_PHIEU), "nguyên tắc 11 cần một phiếu sửa lỗi chạy thật"
    hd = {doc(m)["quyet_dinh"]["hanh_dong_chinh"] for m in CAC_PHIEU}
    assert hd == {"CHUYỂN CẤP", "TẠM DỪNG", "BỔ SUNG", "THỰC HIỆN"}, hd


@pytest.mark.parametrize("ma", CAC_PHIEU)
def test_phieu_mau_hop_le_va_dau_vet_khong_lech(kho, ma):
    kq = chay(kho, doc(ma))
    assert kq["loi"] == [], json.dumps(kq["loi"], ensure_ascii=False)[:1200]
    lech = [c for c in kq["canh_bao"] if c["ma_kiem"] == "P8" and "QT-08" in c["noi_dung"]]
    assert lech == [], lech


def test_nhan_dien_phieu_gd3_khong_bat_tien_to_tran():
    assert not kg.la_phieu_gd3({"ma": "PT-TEST-01"}), "phiếu mẫu cũ PT-TEST-01 phải giữ hành vi cũ (19b câu 4.1)"
    assert kg.la_phieu_gd3({"ma": "PT-20261214-001"})
    assert kg.la_phieu_gd3({"ma": "PT-SAI", "mau": 1})
    assert kg.la_phieu_gd3({"ma": "PT-SAI", "dau_vet": {}}), "19c điều kiện 4: có dấu vết thì là phiếu GĐ3"


@pytest.mark.parametrize("ma", ["PT-2026121-001", "pt-20261214-001", "PT-20261214-1"])
def test_dot_bien_ma_phieu_go_sai_khong_ne_duoc_nhanh_gd3(kho, ma):
    """Phản biện 14/12: mã gõ sai từng làm phiếu rơi về đường cũ, né mọi luật GĐ3."""
    p = doc("PT-20261214-005")
    p.pop("mau")
    p.pop("dau_vet")
    p["ma"] = ma
    assert kg.la_phieu_gd3(p)
    kq = chay(kho, p, tinh_hien_trang=False)
    assert not kq["hop_le"] and "P1" in ma_loi(kq), "mã sai, thiếu mẫu: phải bị chặn, không rơi về đường cũ"


# ------------------------------------------------------------------ P1 cấu trúc

@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-001", lambda p: p.update(mau=8)),
    ("PT-20261214-001", lambda p: p.pop("nguoi_lap")),
    ("PT-20261214-001", lambda p: p.update(ma="PT-20261332-001")),
    ("PT-20261214-002", lambda p: p["dong"][0].pop("khoang_cach")),
    ("PT-20261214-002", lambda p: p["dong"][0].update(ket_qua_doi_chieu="Đạt")),
    ("PT-20261214-003", lambda p: p["dong"][0].update(ma="X1")),
    ("PT-20261214-004", lambda p: p["dong"][0].update(phu_thuoc=["R003"])),   # vòng R001→R003→R002→R001
    ("PT-20261214-005", lambda p: p.update(dong=[])),
    ("PT-20261214-006", lambda p: p["quyet_dinh"].pop("nhom_2")),
])
def test_dot_bien_cau_truc(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "P1" in ma_loi(chay(kho, p, tinh_hien_trang=False))


# ------------------------------------------------------------------ P2–P4 căn cứ ba dạng

@pytest.mark.parametrize("ma, sua, ma_kiem", [
    ("PT-20261214-002", lambda p: p["dong"][1]["can_cu"].append("chuỗi tự do"), "P2"),
    ("PT-20261214-002", lambda p: p["dong"][1]["can_cu"].append("BD-MAU-DKN099"), "P2"),
    ("PT-20261214-002", lambda p: p["dong"][1]["tu_ho_so"].append("HS-GDM01-DK099"), "P2"),
    ("PT-20261214-004", lambda p: p["dong"][1].update(can_cu=["HS-GDM01-TL001"]), "P2"),   # «Bắt buộc pháp lý» không mã nút
    ("PT-20261214-002", lambda p: p["dong"][1]["can_cu"].append("L61-2020-QH14::D41"), "P3"),
    ("PT-20261214-004", lambda p: p["dong"][0].update(can_cu=["HS-GDM01-TL005"]), "P4"),   # ý kiến tư vấn bậc 6
    ("PT-20261214-003", lambda p: p["dong"][0].update(tai_lieu="HS-GDM01-TL099"), "P2"),
])
def test_dot_bien_can_cu(kho, ma, sua, ma_kiem):
    p = doc(ma)
    sua(p)
    assert ma_kiem in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_dieu_kien_het_khoang_ap_dung(kho):
    """Kiểm toán 20 câu 3.1: tách riêng — nút luật trong điều kiện CÒN hiệu lực, chỉ khoảng áp dụng đã hết."""
    p = doc("PT-20261214-002")
    p["dong"][1]["can_cu"].append("BD-MAU-DKN003")
    _hs, bd, _t = du_lieu_cua(doc("PT-20261214-001"))
    bd = copy.deepcopy(bd)
    bd["BD-MAU"]["dieu_kien"][2]["can_cu"] = ["L143-2025-QH15::D33"]
    kq = chay(kho, p, ban_do=bd, tinh_hien_trang=False)
    assert any(x["ma_kiem"] == "P3" and "không áp dụng tại" in x["noi_dung"] for x in kq["loi"]), kq["loi"]


def test_dot_bien_ho_so_khong_doc_duoc(kho):
    assert "P2" in ma_loi(chay(kho, doc("PT-20261214-001"), ho_so={}, tinh_hien_trang=False))


def test_nut_luat_trong_dieu_kien_ban_do_duoc_kiem(kho):
    """Căn cứ BD-…-DKN… chạy P2–P4 lên nút luật bên trong (19c điều kiện 4)."""
    p = doc("PT-20261214-002")
    p["dong"][1]["can_cu"].append("BD-MAU-DKN001")
    _hs, bd, _t = du_lieu_cua(p)
    bd = copy.deepcopy(bd)
    bd["BD-MAU"]["dieu_kien"][0]["can_cu"] = ["L143-2025-QH15::D999"]
    assert "P2" in ma_loi(chay(kho, p, ban_do=bd, tinh_hien_trang=False))


# ------------------------------------------------------------------ P5, P6 bảng

def test_dot_bien_da_dap_ung_dua_du_kien_mau_thuan(kho):
    p = doc("PT-20261214-002")
    p["dong"][1]["ket_qua_doi_chieu"] = "Đã đáp ứng"
    assert "P5" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def dong_khang_dinh(p: dict) -> dict:
    """Dòng R001 Mẫu 2 thành «Đã đáp ứng», cột điều kiện là chữ (không dẫn bản đồ nháp) — tách riêng luật đang kiểm."""
    p["dong"][0].update(ket_qua_doi_chieu="Đã đáp ứng", dieu_kien="Có chấp thuận chủ trương đầu tư")
    return p


def test_dong_khang_dinh_hop_le_khi_dua_du_kien_da_xac_nhan(kho):
    assert ma_loi(chay(kho, dong_khang_dinh(doc("PT-20261214-002")), tinh_hien_trang=False)) == set()


def test_dot_bien_da_dap_ung_khong_dan_ho_so(kho):
    p = dong_khang_dinh(doc("PT-20261214-002"))
    p["dong"][0]["tu_ho_so"] = []
    assert "P5" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_du_kien_phieu_lech_ho_so(kho):
    p = doc("PT-20261214-001")
    p["du_kien"][1]["trang_thai_xac_nhan"] = "Đã xác nhận"
    assert "P5" in ma_loi(chay(kho, p, tinh_hien_trang=False))


@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-002", lambda p: p.update(du_lieu_con_thieu=["điều khác"])),
    ("PT-20261214-005", lambda p: p["dong"][1].update(uu_tien="Theo dõi")),
    ("PT-20261214-006", lambda p: p.update(du_lieu_con_thieu=["điều khác"])),
    ("PT-20261214-007", lambda p: p.update(du_lieu_con_thieu=[])),
])
def test_dot_bien_khoang_trong_bang(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "P6" in ma_loi(chay(kho, p, tinh_hien_trang=False))


# ------------------------------------------------------------------ P8 dấu vết

def test_dot_bien_thieu_dau_vet(kho):
    p = doc("PT-20261214-001")
    p.pop("dau_vet")
    assert "P8" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_dau_vet_lech_ngay_hoi(kho):
    p = doc("PT-20261214-001")
    p["dau_vet"]["ngay_hoi"] = "2026-12-01"
    assert "P8" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_can_cu_doi_thi_canh_bao_xem_lai(kho):
    p = doc("PT-20261214-001")
    p["dau_vet"]["can_cu"][0]["sha256"] = "0" * 64
    kq = chay(kho, p)
    assert kq["loi"] == [] and any(c["ma_kiem"] == "P8" and "QT-08" in c["noi_dung"] for c in kq["canh_bao"])


def test_dot_bien_ho_so_doi_thi_canh_bao_xem_lai(kho):
    p = doc("PT-20261214-001")
    p["dau_vet"]["ho_so"][0]["sha256"] = "1" * 64
    kq = chay(kho, p)
    assert any(c["vi_tri"] == "dau_vet.ho_so" for c in kq["canh_bao"])


def test_cay_ban_chi_canh_bao(kho):
    p = doc("PT-20261214-001")
    p["dau_vet"]["cay_sach"] = False
    kq = chay(kho, p)
    assert kq["loi"] == [] and any(c["vi_tri"] == "dau_vet.cay_sach" for c in kq["canh_bao"])


# ------------------------------------------------------------------ Q1, Q7 người

@pytest.mark.parametrize("ten", ["Claude", "gpt-5", "Trợ lý ảo", "tro ly ao", "Gemini (Antigravity)"])
def test_dot_bien_nguoi_quyet_dinh_la_may(kho, ten):
    p = doc("PT-20261214-002")
    p["nguoi_quyet_dinh"] = ten
    assert "Q1" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_nguoi_that_khong_bi_nham_la_may(kho):
    for ten in ("Nguyễn Văn Mai", "Trần Thị Aiko", "Lê Bảo"):
        p = doc("PT-20261214-002")
        p["nguoi_quyet_dinh"] = ten
        assert "Q1" not in ma_loi(chay(kho, p, tinh_hien_trang=False)), ten


def test_dot_bien_da_quyet_dinh_khong_ghi_nguoi(kho):
    p = doc("PT-20261214-002")
    p["da_quyet_dinh"] = True
    assert "Q1" in ma_loi(chay(kho, p, tinh_hien_trang=False))


@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(cap_kiem_chung=2)),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(kiem_chung_doc_lap="Chuyên viên pháp lý A (giả định)")),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(kiem_chung_doc_lap="Claude")),
    ("PT-20261214-008", lambda p: p["quyet_dinh"].update(cap_kiem_chung=3)),   # THỰC HIỆN cấp 3 chưa kiểm chứng độc lập
])
def test_dot_bien_kiem_chung(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "Q7" in ma_loi(chay(kho, p, tinh_hien_trang=False))


# ------------------------------------------------------------------ Q8 chuyển cấp

@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-007", lambda p: p["quyet_dinh"]["nhom_1"].update(tinh_huong_gap=False)),
    ("PT-20261214-005", lambda p: p["dong"][0].update(muc_anh_huong="Nghiêm trọng")),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(nhom_2=False)),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(hanh_dong_chinh="BỔ SUNG", tinh_trang_kha_thi=
                                                        "Có thể thực hiện nhưng phải đáp ứng điều kiện",
                                                        hanh_dong_kem_theo=[])),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(khong_xin_y_kien={"ly_do": "x"})),
    ("PT-20261214-007", lambda p: p["quyet_dinh"].update(khong_xin_y_kien={
        "ly_do": "x", "can_cu": "y", "nguoi_quyet_dinh": "Ông B", "ngay": "2026-12-14", "dieu_kien_xem_lai": "z"})),
])
def test_dot_bien_chuyen_cap(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "Q8" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def vi_tri(kq: dict, ma: str) -> set[str]:
    return {x["vi_tri"] for x in kq["loi"] if x["ma_kiem"] == ma}


def test_dot_bien_co_tranh_luan_anh_huong_cao_may_gan_co_c(kho):
    p = doc("PT-20261214-001")
    p["ket_luan"][0]["muc_co_so"] = "Có tranh luận"
    p["quyet_dinh"].update(muc_anh_huong="Cao", cap_kiem_chung=3, nhom_2=True)
    assert "quyet_dinh.nhom_1.c_tranh_luan_anh_huong_cao" in vi_tri(chay(kho, p, tinh_hien_trang=False), "Q8")


def test_dot_bien_anh_huong_nghiem_trong_may_gan_co_b(kho):
    p = doc("PT-20261214-005")
    p["dong"][0]["muc_anh_huong"] = "Nghiêm trọng"
    p["quyet_dinh"]["muc_anh_huong"] = "Nghiêm trọng"
    assert "quyet_dinh.nhom_1.b_anh_huong_nghiem_trong" in vi_tri(chay(kho, p, tinh_hien_trang=False), "Q8")


@pytest.mark.parametrize("yk", [
    {"nguoi": "Claude", "ngay": "2026-12-14", "noi_dung": "đồng ý"},
    {"nguoi": "Chuyên viên pháp lý A (giả định)", "ngay": "2026-12-14", "noi_dung": "đồng ý"},
    {"nguoi": "Tổng giám đốc (giả định)", "ngay": "ngày mai", "noi_dung": "đồng ý"},
    {"nguoi": "Tổng giám đốc (giả định)", "ngay": "2026-12-20", "noi_dung": "đồng ý"},
])
def test_dot_bien_y_kien_cap_tren_khong_dung_duoc(kho, yk):
    p = doc("PT-20261214-007")
    p["quyet_dinh"].update(hanh_dong_chinh="TẠM DỪNG", tinh_trang_kha_thi="Chưa thể thực hiện", y_kien_cap_tren=yk)
    assert "quyet_dinh.y_kien_cap_tren" in vi_tri(chay(kho, p, tinh_hien_trang=False), "Q8")


def test_nhom_1_da_co_y_kien_cap_tren_thi_khong_buoc_chuyen_cap(kho):
    p = doc("PT-20261214-007")
    p["quyet_dinh"].update(hanh_dong_chinh="TẠM DỪNG", tinh_trang_kha_thi="Chưa thể thực hiện",
                           y_kien_cap_tren={"nguoi": "Tổng giám đốc (giả định)", "ngay": "2026-12-14",
                                            "noi_dung": "Tạm dừng thi công hạng mục liên quan"})
    assert "Q8" not in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_nhom_2_khong_xin_y_kien_du_nam_noi_dung_thi_dat(kho):
    p = doc("PT-20261214-003")
    p["quyet_dinh"].update(hanh_dong_chinh="BỔ SUNG", tinh_trang_kha_thi="Có thể thực hiện nhưng phải đáp ứng điều kiện",
                           hanh_dong_kem_theo=[], kiem_chung_doc_lap="Chuyên viên B (giả định)",
                           khong_xin_y_kien={"ly_do": "Phân công nội bộ cho phép", "can_cu": "Quy chế nội bộ (giả định)",
                                             "nguoi_quyet_dinh": "Trưởng phòng (giả định)", "ngay": "2026-12-14",
                                             "dieu_kien_xem_lai": "Khi có dữ kiện mới"})
    assert {"Q7", "Q8"}.isdisjoint(ma_loi(chay(kho, p, tinh_hien_trang=False)))


# ------------------------------------------------------------------ Q9 điểm quyết định

@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-002", lambda p: p["quyet_dinh"].update(hanh_dong_chinh="LÀM")),
    ("PT-20261214-002", lambda p: p["quyet_dinh"].update(hanh_dong_kem_theo=[
        {"hanh_dong": "TẠM DỪNG", "nguoi": "A", "han": "2026-12-31"}])),
    ("PT-20261214-001", lambda p: p["quyet_dinh"]["hanh_dong_kem_theo"][0].pop("han")),
    ("PT-20261214-001", lambda p: p["quyet_dinh"].update(hanh_dong_chinh="THỰC HIỆN", hanh_dong_kem_theo=[])),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(hanh_dong_chinh="BỔ SUNG", hanh_dong_kem_theo=[])),
    ("PT-20261214-008", lambda p: p["quyet_dinh"].update(tinh_trang_kha_thi="Chưa thể thực hiện")),
])
def test_dot_bien_diem_quyet_dinh(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "Q9" in ma_loi(chay(kho, p, tinh_hien_trang=False))


# ------------------------------------------------------------------ Q11 sửa lỗi, Q12 C5

@pytest.mark.parametrize("k", ["nguyen_nhan", "bien_phap_khac_phuc", "ca_kiem_thu_hoac_quy_tac"])
def test_dot_bien_phieu_sua_loi_thieu_noi_dung(kho, k):
    p = doc("PT-20261214-008")
    p[k] = ""
    assert "Q11" in ma_loi(chay(kho, p, tinh_hien_trang=False))


@pytest.mark.parametrize("ma, sua", [
    ("PT-20261214-001", lambda p: p["ket_luan"][0].update(tu_du_kien=[], tu_suy_luan=[])),
    ("PT-20261214-001", lambda p: p["ket_luan"][0].update(tu_du_kien=["DK009"])),
    ("PT-20261214-008", lambda p: p["du_kien"][0].update(trang_thai_xac_nhan="Chưa xác nhận")),
    ("PT-20261214-008", lambda p: p["ket_luan"][0].update(tu_gia_dinh=["GD001"])),
    ("PT-20261214-001", lambda p: p["ket_luan"][0].pop("pham_vi")),
])
def test_dot_bien_tieu_chi_c5(kho, ma, sua):
    p = doc(ma)
    sua(p)
    assert "Q12" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_du_co_so_dua_ban_do_nhap(kho):
    """Bản đồ nháp không làm căn cứ «Đủ cơ sở»; bản đồ đã duyệt thì được (luồng khẳng định, bản đồ giả lập trong tests)."""
    p = doc("PT-20261214-008")
    p["dieu_kien"] = ["BD-MAU-DKN001"]
    _hs, bd, _t = du_lieu_cua(doc("PT-20261214-001"))
    assert "Q12" in ma_loi(chay(kho, p, ban_do=bd, tinh_hien_trang=False))
    duyet = copy.deepcopy(bd)
    duyet["BD-MAU"].update(trang_thai_duyet="da_duyet", nguoi_duyet="Người duyệt (giả lập)", ngay_duyet="2026-12-14")
    assert "Q12" not in ma_loi(chay(kho, p, ban_do=duyet, tinh_hien_trang=False))


def test_dot_bien_da_dap_ung_dua_ban_do_nhap(kho):
    p = dong_khang_dinh(doc("PT-20261214-002"))
    p["dong"][0]["can_cu"].append("BD-MAU-DKN001")
    assert "Q12" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_pham_vi_ket_luan_vuot_du_kien(kho):
    p = doc("PT-20261214-001")
    p["ket_luan"][0]["tu_du_kien"] = ["DK001"]
    hs, _bd, _t = du_lieu_cua(p)
    hs = copy.deepcopy(hs)
    next(x for x in hs["HS-GDM01"]["du_kien"] if x["ma"] == "HS-GDM01-DK001")["pham_vi"] = "phan-ky-1"
    assert "Q12" in ma_loi(chay(kho, p, ho_so=hs, tinh_hien_trang=False))
    p["ket_luan"][0]["pham_vi"] = ["phan-ky-1"]
    assert "Q12" not in ma_loi(chay(kho, p, ho_so=hs, tinh_hien_trang=False))


# ------------------------------------------------------------------ dòng lệnh: 0 / 1 / 2

def chay_lenh(tep: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "THU_VIEN_VBPL": os.environ.get("THU_VIEN_VBPL") or r"D:\CLAUDE\van-ban-phap-luat"}
    env.pop("PYTHONUTF8", None)
    env.pop("PYTHONIOENCODING", None)   # luồng ra cp1252 vẫn phải in được tiếng Việt
    return subprocess.run([sys.executable, str(ROOT / "scripts/kiem_phieu.py"), str(tep), "--hom-nay", "2026-12-14"],
                          capture_output=True, timeout=300, check=False, env=env)


def test_dong_lenh_phieu_gd3(tmp_path):
    r = chay_lenh(THU_MUC_PHIEU / "PT-20261214-004.yaml")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]
    kq = json.loads(r.stdout.decode("utf-8"))
    assert kq["hop_le"] and not [c for c in kq["canh_bao"] if "QT-08" in c["noi_dung"]]
    p = doc("PT-20261214-004")
    p["quyet_dinh"]["hanh_dong_chinh"] = "LÀM"
    sai = tmp_path / "PT-20261214-004.yaml"
    sai.write_bytes(yaml.safe_dump(p, allow_unicode=True).encode("utf-8"))
    assert chay_lenh(sai).returncode == 1
    hong = tmp_path / "hong.yaml"
    hong.write_bytes(b"ma: [1, 2\n")
    assert chay_lenh(hong).returncode == 2


# ------------------------------------------------------------------ bổ sung theo kiểm toán 20 và phản biện chỉ đọc

def test_dot_bien_du_lieu_con_thieu_chi_nhac_ma_dai_hon(kho):
    p = doc("PT-20261214-002")
    p["du_lieu_con_thieu"] = ["R0020: dòng khác"]
    assert "P6" in ma_loi(chay(kho, p, tinh_hien_trang=False)), "R0020 không phải R002"


def test_dot_bien_dan_du_kien_da_bi_thay(kho):
    p = doc("PT-20261214-002")
    hs, _bd, _t = du_lieu_cua(p)
    hs = copy.deepcopy(hs)
    moi = copy.deepcopy(next(x for x in hs["HS-GDM01"]["du_kien"] if x["ma"] == "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK009", "thay_the": "HS-GDM01-DK001"})
    hs["HS-GDM01"]["du_kien"].append(moi)
    assert "P5" in ma_loi(chay(kho, p, ho_so=hs, tinh_hien_trang=False))


@pytest.mark.parametrize("tu", [["HS-GDM01-TL001"], ["HS-GDM01-DK001", "HS-GDM01-TL003"]])
def test_dot_bien_khang_dinh_chi_dua_tai_lieu_hoac_tai_lieu_chua_tim_thay(kho, tu):
    p = dong_khang_dinh(doc("PT-20261214-002"))
    p["dong"][0]["tu_ho_so"] = tu
    assert "P5" in ma_loi(chay(kho, p, tinh_hien_trang=False))


@pytest.mark.parametrize("ma, sua, ma_kiem", [
    ("PT-20261214-002", lambda p: p["dong"][0].update(dieu_kien="BD-MAU-DKN099"), "P2"),
    ("PT-20261214-001", lambda p: p["quy_dinh_lien_quan"].append("Luật Đầu tư"), "P2"),
    ("PT-20261214-001", lambda p: p["dieu_kien"].append("điều kiện tự do"), "P2"),
    ("PT-20261214-004", lambda p: p["dong"][1].update(can_cu=["BD-MAU-DKN004"]), "P2"),   # khuyến nghị làm căn cứ BB
    ("PT-20261214-004", lambda p: p["dong"][1].update(trang_thai_thuc_hien="Hoàn thành"), "P1"),  # bước trước chưa xong
    ("PT-20261214-007", lambda p: p.update(han_phai_phan_hoi="2026-12-17"), "P2"),       # hạn không kèm căn cứ
    ("PT-20261214-005", lambda p: p["dong"][0].update(rui_ro=""), "P1"),
    ("PT-20261214-007", lambda p: p.update(de_xuat_tu_van=""), "P1"),
    ("PT-20261214-008", lambda p: p["du_kien"][0].update(nguon="Mô tả trong phiếu nháp"), "P5"),
    ("PT-20261214-002", lambda p: p["quyet_dinh"].update(hanh_dong_chinh="THỰC HIỆN", tinh_trang_kha_thi=
                                                        "Có thể thực hiện", du_lieu_con_thieu=[]), "Q9"),
    ("PT-20261214-001", lambda p: p["dau_vet"].pop("can_cu"), "P8"),
    ("PT-20261214-003", lambda p: p["quyet_dinh"].update(kiem_chung_doc_lap="chuyên viên pháp lý a (giả định)."), "Q7"),
])
def test_dot_bien_bo_sung_kiem_toan_20(kho, ma, sua, ma_kiem):
    p = doc(ma)
    sua(p)
    assert ma_kiem in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_bat_buoc_phap_ly_dan_dieu_kien_cung_loai_duoc(kho):
    p = doc("PT-20261214-004")
    p["dong"][1]["can_cu"] = ["BD-MAU-DKN002"]
    assert "P2" not in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_pham_vi_ket_luan_tron_toan_du_an_va_phan_ky(kho):
    """Kiểm toán 20 câu 1.6: dữ kiện «toan-du-an» không nới phạm vi vượt dữ kiện hẹp cùng dẫn."""
    p = doc("PT-20261214-001")
    hs, _bd, _t = du_lieu_cua(p)
    hs = copy.deepcopy(hs)
    next(x for x in hs["HS-GDM01"]["du_kien"] if x["ma"] == "HS-GDM01-DK002")["pham_vi"] = "phan-ky-1"
    p["ket_luan"][0]["pham_vi"] = ["toan-du-an"]
    assert "Q12" in ma_loi(chay(kho, p, ho_so=hs, tinh_hien_trang=False))
    p["ket_luan"][0]["pham_vi"] = ["phan-ky-1"]
    assert "Q12" not in ma_loi(chay(kho, p, ho_so=hs, tinh_hien_trang=False))


@pytest.mark.parametrize("ma", CAC_PHIEU)
def test_dong_lenh_moi_phieu_mau_ma_0(ma):
    r = chay_lenh(THU_MUC_PHIEU / f"{ma}.yaml")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]


def test_dot_bien_dong_lenh_dau_vet_hong_ma_2(tmp_path):
    p = doc("PT-20261214-001")
    p["ngay_hoi"] = "ngày hỏi sai"
    t = tmp_path / "PT-20261214-001.yaml"
    t.write_bytes(yaml.safe_dump(p, allow_unicode=True).encode("utf-8"))
    r = chay_lenh(t)
    assert r.returncode == 2 and b"Traceback" not in r.stderr, r.stderr.decode("utf-8", "replace")[-600:]


# ------------------------------------------------------------------ bổ sung theo kiểm toán 20b

@pytest.mark.parametrize("tt", ["Có mâu thuẫn", "Cần kiểm tra nguồn"])
def test_dot_bien_thuc_hien_khi_con_du_kien_chua_chac(kho, tt):
    p = doc("PT-20261214-008")
    p["du_kien"].append({"ma": "DK002", "noi_dung": "Dữ kiện phụ", "nguon": "L143-2025-QH15::D51",
                         "trang_thai_xac_nhan": tt, "muc_tin_cay": "Thấp"})
    assert "Q9" in ma_loi(chay(kho, p, tinh_hien_trang=False))


def test_dot_bien_thuc_hien_mau_4_dan_tai_lieu_chua_tim_thay(kho):
    p = doc("PT-20261214-004")
    p["quyet_dinh"].update(hanh_dong_chinh="THỰC HIỆN", tinh_trang_kha_thi="Có thể thực hiện")
    assert "P5" in ma_loi(chay(kho, p, tinh_hien_trang=False)), "R001 dẫn HS-GDM01-TL003 «Chưa tìm thấy»"


def test_ket_luan_chi_dan_suy_luan_khong_bi_chan_oan_pham_vi(kho):
    p = doc("PT-20261214-001")
    p["ket_luan"][0].update(tu_du_kien=[], tu_suy_luan=["SL001"], pham_vi=["phan-ky-1"])
    assert "Q12" not in ma_loi(chay(kho, p, tinh_hien_trang=False))
    p["ket_luan"][0]["pham_vi"] = ["phan-ky-9"]
    assert "Q12" in ma_loi(chay(kho, p, tinh_hien_trang=False))


@pytest.mark.parametrize("ma, sua, ma_kiem", [
    ("PT-20261214-001", lambda p: p.update(mau=True), "P1"),
    ("PT-20261214-002", lambda p: p["quyet_dinh"].update(cap_kiem_chung=True), "Q7"),
    ("PT-20261214-001", lambda p: p.update(quy_dinh_lien_quan="L143-2025-QH15::D33"), "P1"),
    ("PT-20261214-004", lambda p: p["dong"][1].update(phu_thuoc="R001"), "P1"),
    ("PT-20261214-002", lambda p: p["quyet_dinh"].update(hanh_dong_kem_theo={"hanh_dong": "BỔ SUNG"}), "Q9"),
    ("PT-20261214-002", lambda p: p["dong"][1].update(dieu_kien="bd-mau-dkn099"), "P2"),
    ("PT-20261214-003", lambda p: p["dong"][0].update(tai_lieu="hs-gdm01-tl099"), "P2"),
])
def test_dot_bien_kieu_du_lieu_va_ma_go_thuong(kho, ma, sua, ma_kiem):
    p = doc(ma)
    sua(p)
    assert ma_kiem in ma_loi(chay(kho, p, tinh_hien_trang=False))
