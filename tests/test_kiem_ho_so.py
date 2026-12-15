"""tests/test_kiem_ho_so.py — máy kiểm hồ sơ dự án, bản đồ điều kiện, bản đồ điều hướng, vùng dữ liệu (G3A, 09/12/2026).

Mẫu khép kín ở `du-lieu-gd3/` phải hợp lệ; mỗi ca `dot_bien` làm hỏng đúng một luật của đặc tả
(`dac-ta/gd3/dac-ta-g3a.md` mục 2, 3) và phải bị bắt đúng mã kiểm. Căn cứ bản đồ tra bằng hàm giả (không phụ thuộc
kho), thêm một ca trên kho ngữ liệu thật.
"""

from __future__ import annotations

import copy
from datetime import date
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

import kiem_ho_so as khs

ROOT = Path(__file__).resolve().parent.parent
DU_LIEU = ROOT / "du-lieu-gd3"
HS = yaml.safe_load((DU_LIEU / "gia-dinh/ho-so/HS-GDM01.yaml").read_text(encoding="utf-8"))
BD = yaml.safe_load((DU_LIEU / "cong-khai/ban-do/BD-MAU.yaml").read_text(encoding="utf-8"))
DH = yaml.safe_load((DU_LIEU / "cong-khai/dieu-huong/DH-MAU.yaml").read_text(encoding="utf-8"))

# Hàm tra giả: nút có thật nếu nằm trong bảng; hiệu lực theo khoảng [tu, den).
NUT_GIA = {"L143-2025-QH15::D33": (date(2026, 3, 1), None), "ND96-2026-CP::D64": (date(2026, 3, 31), None),
           "L61-2020-QH14::D41": (date(2021, 1, 1), date(2026, 3, 1))}


def tra_gia(ma: str, ngay: date) -> dict:
    if ma not in NUT_GIA:
        return {"co_nut": False}
    tu, den = NUT_GIA[ma]
    if ngay < tu:
        return {"co_nut": True, "tinh_trang_nut": "văn bản chưa hiệu lực"}
    if den and ngay >= den:
        return {"co_nut": True, "tinh_trang_nut": "văn bản hết hiệu lực"}
    return {"co_nut": True, "tinh_trang_nut": "nguyên văn"}


def ma_loi(kq: dict) -> list[str]:
    return sorted({l["ma_kiem"] for l in kq["loi"]})


def hs(**sua) -> dict:
    d = copy.deepcopy(HS)
    d.update(sua)
    return d


def dk(d: dict, ma: str) -> dict:
    return next(x for x in d["du_kien"] if x["ma"] == ma)


# ------------------------------------------------------------------ mẫu khép kín hợp lệ

def test_mau_khep_kin_hop_le():
    assert khs.kiem_ho_so(HS)["loi"] == []
    assert khs.kiem_ban_do(BD, tra_gia)["loi"] == []
    assert khs.kiem_dieu_huong(DH, lambda d: True)["loi"] == []


def test_mau_khep_kin_du_cac_ca_kho():
    """Mẫu phải có đủ ca khó (kế hoạch G3A mục 3), không phải mẫu 1–2 dòng đạt hình thức."""
    tt = {x["trang_thai_xac_nhan"] for x in HS["du_kien"]}
    assert {"Đã xác nhận", "Có mâu thuẫn", "Thiếu dữ liệu", "Chưa xác nhận", "Cần kiểm tra nguồn"} <= tt
    assert {t["tinh_trang_tai_lieu"] for t in HS["tai_lieu"]} >= {"Có trong hồ sơ", "Chưa tìm thấy"}
    assert {t["bac_nguon"] for t in HS["tai_lieu"]} >= {2, 5, 6}
    assert any(x.get("nguon_loi_noi") for x in HS["du_kien"])
    assert {d["loai"] for d in BD["dieu_kien"]} >= {"Bắt buộc pháp lý", "Khuyến nghị quản trị"}
    assert any(d.get("ap_dung_den") for d in BD["dieu_kien"]), "cần một điều kiện theo quy định cũ (có ap_dung_den)"
    assert any(len(d["phu_thuoc"]) >= 2 for d in BD["dieu_kien"])


# ------------------------------------------------------------------ HS1 cấu trúc và mã

def test_dot_bien_ma_ho_so_sai_dang():
    assert "HS1" in ma_loi(khs.kiem_ho_so(hs(ma="HS-GDM-01")))


def test_dot_bien_ma_du_kien_khong_thuoc_ho_so():
    d = hs()
    d["du_kien"][0]["ma"] = "HS-KHAC01-DK001"
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_ma_trung():
    d = hs()
    d["du_kien"][1]["ma"] = d["du_kien"][0]["ma"]
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_thieu_truong():
    d = hs()
    del d["du_kien"][0]["muc_dich"]
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_ngoai_thang():
    d = hs()
    dk(d, "HS-GDM01-DK001")["trang_thai_xac_nhan"] = "Chắc chắn"
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_nhom_trang_thai_ngoai_13_nhom():
    d = hs()
    d["trang_thai"][0]["nhom"] = "PHAP_LY_CHUNG"
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


# ------------------------------------------------------------------ HS2 tài liệu, bậc nguồn

def test_dot_bien_bac_ngoai_dai_cua_loai():
    d = hs()
    d["tai_lieu"][4]["bac_nguon"] = 1   # ý kiến tư vấn khai bậc 1
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_loai_tai_lieu_la():
    d = hs()
    d["tai_lieu"][0]["loai"] = "giay_to_khac"
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


# ------------------------------------------------------------------ HS3 nguồn theo trạng thái xác nhận

def test_dot_bien_da_xac_nhan_khong_co_nguon():
    d = hs()
    dk(d, "HS-GDM01-DK001")["nguon"] = []
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_xac_nhan_khong_chi_nguon_chinh():
    d = hs()
    dk(d, "HS-GDM01-DK001")["nguon"][0]["la_nguon_chinh"] = False
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_xac_nhan_dan_tai_lieu_chua_tim_thay():
    d = hs()
    x = dk(d, "HS-GDM01-DK003")
    x.update({"trang_thai_xac_nhan": "Đã xác nhận", "nguon": [{"tai_lieu": "HS-GDM01-TL003", "vi_tri": "Điều 1",
                                                                "la_nguon_chinh": True}], "muc_tin_cay": "Thấp"})
    assert "HS3" in ma_loi(khs.kiem_ho_so(d)), "không thấy giấy thì không được xác nhận (Sổ tay 3.6)"


def test_dot_bien_da_xac_nhan_nguon_chinh_bac_6():
    d = hs()
    dk(d, "HS-GDM01-DK006").update({"trang_thai_xac_nhan": "Đã xác nhận"})
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_xac_nhan_bang_loi_noi():
    d = hs()
    x = dk(d, "HS-GDM01-DK001")
    x["nguon_loi_noi"] = {"nguoi": "Cán bộ", "ngay": "2026-12-01"}
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_co_mau_thuan_chi_mot_nguon():
    d = hs()
    dk(d, "HS-GDM01-DK002")["nguon"] = dk(d, "HS-GDM01-DK002")["nguon"][:1]
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_co_mau_thuan_hai_nguon_cung_gia_tri():
    d = hs()
    for n in dk(d, "HS-GDM01-DK002")["nguon"]:
        n["gia_tri_theo_nguon"] = "8,5 ha"
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_thieu_du_lieu_khong_ghi_ly_do():
    d = hs()
    dk(d, "HS-GDM01-DK003")["ly_do_thieu"] = ""
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_chua_xac_nhan_khong_nguon_khong_loi_noi():
    d = hs()
    del dk(d, "HS-GDM01-DK005")["nguon_loi_noi"]
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_nguon_tro_tai_lieu_khong_co():
    d = hs()
    dk(d, "HS-GDM01-DK001")["nguon"][0]["tai_lieu"] = "HS-GDM01-TL999"
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_du_kien_doi_chon_ma_van_da_xac_nhan():
    d = hs()
    moi = copy.deepcopy(dk(d, "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK007", "gia_tri": "không"})
    d["du_kien"].append(moi)
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_thay_the_hop_le_thi_khong_con_doi_chon():
    d = hs()
    moi = copy.deepcopy(dk(d, "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK007", "gia_tri": "có, đã điều chỉnh", "thay_the": "HS-GDM01-DK001"})
    d["du_kien"].append(moi)
    d["trang_thai"][0]["tu_du_kien"] = ["HS-GDM01-DK007"]
    assert khs.kiem_ho_so(d)["loi"] == []


# ------------------------------------------------------------------ HS4 tin cậy hai chiều

def test_dot_bien_cao_khi_nguon_bac_5():
    d = hs()
    dk(d, "HS-GDM01-DK004")["muc_tin_cay"] = "Cao"
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_cao_khi_chua_kiem_hieu_luc():
    d = hs()
    d["tai_lieu"][0]["da_kiem_hieu_luc"] = False
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_cao_khi_thieu_co_quan():
    d = hs()
    d["tai_lieu"][0]["co_quan"] = ""
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trung_binh_khi_co_mau_thuan():
    d = hs()
    dk(d, "HS-GDM01-DK002")["muc_tin_cay"] = "Trung bình"
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trung_binh_khi_nguon_bac_6():
    d = hs()
    dk(d, "HS-GDM01-DK006")["muc_tin_cay"] = "Trung bình"
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_khong_ghi_ly_do_tin_cay():
    d = hs()
    dk(d, "HS-GDM01-DK001")["ly_do_tin_cay"] = ""
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


# ------------------------------------------------------------------ HS5 trạng thái kế thừa, HS6 thay thế

def test_dot_bien_trang_thai_khang_dinh_tu_du_kien_chua_xac_nhan():
    d = hs()
    d["trang_thai"][2]["gia_tri"] = "Đang thực hiện"   # dẫn DK004 «Chưa xác nhận»
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_chua_co_tu_thieu_du_lieu():
    d = hs()
    d["trang_thai"][1]["gia_tri"] = "Chưa có"          # không thấy giấy ≠ chưa giao đất
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_mau_thuan_nhung_trang_thai_khac():
    d = hs()
    d["trang_thai"][3]["gia_tri"] = "Chưa xác định"
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_khong_dan_du_kien():
    d = hs()
    d["trang_thai"][0]["tu_du_kien"] = []
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_thay_the_tro_ma_khong_co():
    d = hs()
    dk(d, "HS-GDM01-DK004")["thay_the"] = "HS-GDM01-DK999"
    assert "HS6" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_dan_du_kien_da_bi_thay():
    d = hs()
    moi = copy.deepcopy(dk(d, "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK007", "thay_the": "HS-GDM01-DK001"})
    d["du_kien"].append(moi)
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


# ------------------------------------------------------------------ bản đồ điều kiện

def bd(**sua) -> dict:
    d = copy.deepcopy(BD)
    d.update(sua)
    return d


def test_dot_bien_bat_buoc_phap_ly_khong_can_cu():
    d = bd()
    d["dieu_kien"][0]["can_cu"] = []
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_can_cu_ma_nut_khong_co_that():
    d = bd()
    d["dieu_kien"][0]["can_cu"] = ["L143-2025-QH15::D999"]
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_can_cu_het_hieu_luc_trong_khoang_ap_dung():
    d = bd()
    d["dieu_kien"][2]["ap_dung_den"] = "2026-06-01"     # Luật 61/2020 hết 01/3/2026
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_can_cu_chua_hieu_luc_tai_ngay_bat_dau():
    d = bd()
    d["dieu_kien"][1]["ap_dung_tu"] = "2026-03-01"      # NĐ 96/2026 có hiệu lực 31/3/2026
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_quy_dinh_cu_kiem_trong_khoang_khong_tai_ngay_lap():
    """Điều kiện theo luật cũ (ap_dung_den quá khứ) không bị từ chối chỉ vì nay luật đã hết hiệu lực."""
    assert khs.ngay_kiem_can_cu(BD["dieu_kien"][2], date(2026, 12, 9)) == [date(2021, 1, 1), date(2026, 2, 28)]


def test_khuyen_nghi_duoc_dan_can_cu_kem_co_so():
    """Sổ tay 5.5, 5.10: căn cứ kèm loại — loại không bắt buộc được dẫn căn cứ (kiểm toán 19b câu 3.1)."""
    d = bd()
    d["dieu_kien"][3]["can_cu"] = ["L143-2025-QH15::D33", "HS-GDM01-TL001", "BD-MAU-DKN001"]
    assert khs.kiem_ban_do(d, tra_gia)["loi"] == []


@pytest.mark.parametrize("cc", [["chuỗi tự do"], ["BD-MAU-DKN099"], ["L143-2025-QH15::D999"]])
def test_dot_bien_khuyen_nghi_can_cu_sai(cc):
    d = bd()
    d["dieu_kien"][3]["can_cu"] = cc
    assert "BD3" in ma_loi(khs.kiem_ban_do(d, tra_gia)), "căn cứ sai của loại không bắt buộc báo BD3"


def test_dot_bien_bat_buoc_phap_ly_can_cu_la_ma_tai_lieu():
    d = bd()
    d["dieu_kien"][0]["can_cu"] = ["L143-2025-QH15::D33", "HS-GDM01-TL001"]
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_tham_chieu_ma_nut_khong_co_that():
    d = bd()
    d["dieu_kien"][3]["tham_chieu"] = ["L143-2025-QH15::D999"]
    assert "BD3" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_ngay_kiem_can_cu_theo_khoang_va_ngay_lap():
    """19c điều kiện 1a: ngay_lap chỉ kiểm khi hieu_luc, không có ap_dung_den và ngay_lap ≥ ap_dung_tu."""
    nl = date(2026, 12, 14)
    f = khs.ngay_kiem_can_cu
    assert f({"ap_dung_tu": "2026-03-01", "trang_thai_dieu_kien": "hieu_luc"}, nl) == [date(2026, 3, 1), nl]
    assert f({"ap_dung_tu": "2027-03-01", "trang_thai_dieu_kien": "hieu_luc"}, nl) == [date(2027, 3, 1)]
    assert f({"trang_thai_dieu_kien": "hieu_luc"}, nl) == [nl]
    assert f({"ap_dung_tu": "2021-01-01", "ap_dung_den": "2026-03-01", "trang_thai_dieu_kien": "hieu_luc"}, nl) == \
        [date(2021, 1, 1), date(2026, 2, 28)]
    assert f({"ap_dung_tu": "2026-03-01", "trang_thai_dieu_kien": "ngung_ap_dung"}, nl) == [date(2026, 3, 1)]


def test_dot_bien_can_cu_bi_bai_bo_sau_ap_dung_tu_truoc_ngay_lap():
    """19b câu 3.4: căn cứ bãi bỏ sau ap_dung_tu nhưng trước ngày lập phải bị bắt."""
    def tra(ma, ngay):
        r = tra_gia(ma, ngay)
        if ma == "L143-2025-QH15::D33" and ngay >= date(2026, 6, 1):
            return {"co_nut": True, "tinh_trang_nut": "đã bãi bỏ"}
        return r
    assert "BD2" in ma_loi(khs.kiem_ban_do(bd(), tra))


def test_dot_bien_cap_vua_song_song_vua_co_huong():
    d = bd()
    d["dieu_kien"][3]["phu_thuoc"].append({"dieu_kien": "BD-MAU-DKN001", "loai": "Phụ thuộc bắt buộc"})
    assert "BD4" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_khuyen_nghi_khong_co_co_so():
    d = bd()
    d["dieu_kien"][3]["co_so"] = ""
    assert "BD3" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_loai_dieu_kien_la():
    d = bd()
    d["dieu_kien"][0]["loai"] = "Bắt buộc"
    assert "BD1" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_phu_thuoc_tro_ma_khong_co():
    d = bd()
    d["dieu_kien"][1]["phu_thuoc"] = [{"dieu_kien": "BD-MAU-DKN099", "loai": "Phụ thuộc bắt buộc"}]
    assert "BD4" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_loai_phu_thuoc_la():
    d = bd()
    d["dieu_kien"][1]["phu_thuoc"][0]["loai"] = "trước sau"
    assert "BD4" in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_phu_thuoc_tao_vong():
    d = bd()
    d["dieu_kien"][0]["phu_thuoc"] = [{"dieu_kien": "BD-MAU-DKN004", "loai": "Phụ thuộc bắt buộc"}]
    assert "BD4" in ma_loi(khs.kiem_ban_do(d, tra_gia)), "DK001 → DK004 → DK002 → DK001"


def test_song_song_khong_tinh_vong():
    d = bd()
    d["dieu_kien"][0]["phu_thuoc"] = [{"dieu_kien": "BD-MAU-DKN004", "loai": "Song song"}]
    assert "BD4" not in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_bang_chung_khong_cau_truc():
    d = bd()
    d["dieu_kien"][0]["bang_chung_can_co"] = ["quyết định chủ trương"]
    assert "BD1" in ma_loi(khs.kiem_ban_do(d, tra_gia))


@pytest.mark.parametrize("sua", [
    {"trang_thai_duyet": "da_duyet", "nguoi_duyet": "", "ngay_duyet": ""},
    {"trang_thai_duyet": "da_duyet", "nguoi_duyet": "Claude", "ngay_duyet": "2026-12-09"},
    {"trang_thai_duyet": "nhap", "nguoi_duyet": "Dũng", "ngay_duyet": ""},
    {"trang_thai_duyet": "chua_xem"},
])
def test_dot_bien_duyet_ban_do(sua):
    assert "BD5" in ma_loi(khs.kiem_ban_do(bd(**sua), tra_gia))


def test_nguoi_duyet_la_nguoi_thi_dat():
    assert khs.kiem_ban_do(bd(trang_thai_duyet="da_duyet", nguoi_duyet="Dũng", ngay_duyet="2026-12-10"),
                           tra_gia)["loi"] == []


def test_ten_may():
    assert khs.la_ten_may("Claude") and khs.la_ten_may("AI tổng hợp") and khs.la_ten_may("gemini")
    assert not khs.la_ten_may("Dũng") and not khs.la_ten_may("Đào Mai") and not khs.la_ten_may("")


@pytest.mark.parametrize("ten", ["GPT5", "Claude4", "Gemini3", "Opus4", "ClaudeCode", "AI", "máy", "Trợ lý ảo Z",
                                 "tro ly ao", "bot 2"])
def test_dot_bien_ten_may_dinh_so_hoac_chu_van_bi_bat(ten):
    """Phản biện chỉ đọc 14/12: «GPT5», «Claude4» từng lọt vì ranh giới từ quá chặt."""
    assert khs.la_ten_may(ten), ten


@pytest.mark.parametrize("ten", ["Nguyễn Văn Ai", "Lê Thị May", "Trần Bảo", "Phạm Mai Anh"])
def test_ten_nguoi_that_khong_bi_nham_la_may(ten):
    assert not khs.la_ten_may(ten), ten


# ------------------------------------------------------------------ bản đồ điều hướng

def test_dot_bien_dieu_huong_khong_ghi_chi_dieu_huong():
    d = copy.deepcopy(DH)
    d["chi_dieu_huong"] = False
    assert "DH1" in ma_loi(khs.kiem_dieu_huong(d, lambda x: True))


def test_dot_bien_dieu_huong_van_ban_khong_co():
    d = copy.deepcopy(DH)
    d["buoc"][0]["van_ban"] = ["L999-2030-QH16"]
    assert "DH1" in ma_loi(khs.kiem_dieu_huong(d, lambda x: x != "L999-2030-QH16"))


def test_dot_bien_dieu_huong_ma_van_ban_sai_dang():
    d = copy.deepcopy(DH)
    d["buoc"][0]["van_ban"] = ["Luật Đầu tư"]
    assert "DH1" in ma_loi(khs.kiem_dieu_huong(d, None))


# ------------------------------------------------------------------ vùng dữ liệu (K7), quét toàn cây

@pytest.fixture()
def cay_tam(tmp_path):
    goc = tmp_path / "ma-nguon"
    shutil.copytree(DU_LIEU, goc / "du-lieu-gd3")
    return goc


@pytest.fixture(scope="module")
def kho_that():
    """Kho ngữ liệu thật (đã dựng trong data/); thiếu thì kiểm thử HỎNG, không bỏ qua (Sàn 2.1)."""
    cu = os.environ.get("THU_VIEN_VBPL")
    os.environ["THU_VIEN_VBPL"] = cu or r"D:\CLAUDE\van-ban-phap-luat"
    try:
        tra_nut, co_vb = khs.nap_tra_cuu()
        return tra_nut, co_vb, co_vb.van_ban_luat()
    finally:
        if cu is None:
            os.environ.pop("THU_VIEN_VBPL", None)


def test_quet_toan_cay_that_hop_le(kho_that):
    """Quét đủ: kho thật (mã nút, chủ đề, chống chép luật) và hồ sơ nền Dự án H thật (19b câu 4.5)."""
    tra_nut, co_vb, luat = kho_that
    assert khs.DU_AN_H_MAC_DINH.is_file(), "thiếu hồ sơ nền Dự án H — không đối chiếu được VG3"
    kq = khs.quet_tat_ca(DU_LIEU, tra_nut, co_vb, khs.DU_AN_H_MAC_DINH, van_ban_luat=luat)
    assert kq["hop_le"], json.dumps(kq, ensure_ascii=False)[:1500]
    assert kq["so_tep"] >= 3 and len(luat) > 100


def test_dot_bien_vung_that_bi_tu_choi(cay_tam):
    p = cay_tam / "du-lieu-gd3/gia-dinh/ho-so/HS-GDM01.yaml"
    p.write_bytes(p.read_bytes().replace(b"vung: gia-dinh", b"vung: that"))
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam)
    assert not kq["hop_le"] and any(l["ma_kiem"] == "VG1" for t in kq["tep"] for l in t["loi"])


def test_dot_bien_tep_sai_thu_muc_vung(cay_tam):
    nguon = cay_tam / "du-lieu-gd3/gia-dinh/ho-so/HS-GDM01.yaml"
    dich = cay_tam / "du-lieu-gd3/cong-khai/HS-GDM01.yaml"
    shutil.move(str(nguon), str(dich))
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam)
    assert any(l["ma_kiem"] == "VG1" for t in kq["tep"] for l in t["loi"])


def test_dot_bien_tep_la_trong_vung(cay_tam):
    (cay_tam / "du-lieu-gd3/gia-dinh/ho-so-that.pdf").write_bytes(b"%PDF")
    (cay_tam / "du-lieu-gd3/gia-dinh/ghi-chu.md").write_bytes(b"x")
    (cay_tam / "du-lieu-gd3/gia-dinh/khong-ro.yaml").write_bytes(b"a: 1\n")
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam)
    vt = {l["vi_tri"] for l in kq["loi_chung"]} | {l["vi_tri"] for t in kq["tep"] for l in t["loi"]
                                                   if l["ma_kiem"] == "VG2"}
    assert sum(1 for v in vt if v.endswith(("ho-so-that.pdf", "ghi-chu.md", "khong-ro.yaml"))) == 3


def test_dot_bien_chep_ho_so_du_an_h(cay_tam, tmp_path):
    nguon_h = tmp_path / "ho-so-nen.md"
    cau = "dự án khu đô thị phía tây đã được giao đất giai đoạn một nhưng phần còn lại vẫn chưa hoàn thành bồi thường"
    nguon_h.write_text("# Hồ sơ nền\n" + cau + "\n", encoding="utf-8")
    p = cay_tam / "du-lieu-gd3/gia-dinh/ho-so/HS-GDM01.yaml"
    p.write_bytes(p.read_bytes() + ("# " + cau + "\n").encode("utf-8"))
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", du_an_h=nguon_h, goc=cay_tam)
    assert any(l["ma_kiem"] == "VG3" for t in kq["tep"] for l in t["loi"])


def test_dot_bien_khong_doc_duoc_du_an_h_thi_loi(cay_tam, tmp_path):
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", du_an_h=tmp_path / "khong-co.md", goc=cay_tam)
    assert not kq["hop_le"] and any(c["ma_kiem"] == "VG3" for c in kq["loi_chung"])


def test_dot_bien_chep_toan_van_luat(cay_tam, kho_that):
    """VG4: chép ≥ 30 từ nguyên văn kho ngữ liệu (kể cả xuống dòng, dấu câu khác) bị bắt."""
    _t, _c, luat = kho_that
    van = next(x for x in luat if len(khs._tu(x)) > 80)
    doan = " ".join(khs._tu(van)[10:50])
    doan = doan.replace(" ", ",\n   ", 3)   # đổi dấu câu, xuống dòng — vẫn phải bị bắt
    p = cay_tam / "du-lieu-gd3/cong-khai/ban-do/BD-MAU.yaml"
    p.write_bytes(p.read_bytes() + ("ghi_chu: |\n  " + doan + "\n").encode("utf-8"))
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam, van_ban_luat=luat)
    assert any(l["ma_kiem"] == "VG4" for t in kq["tep"] for l in t["loi"])


def test_doan_chep_ngan_hon_nguong_khong_bao():
    assert khs.doan_chep_luat(["một hai ba bốn năm"], ["một hai ba bốn năm sáu bảy"]) == []
    luat = [" ".join(f"t{i}" for i in range(40))]
    assert khs.doan_chep_luat([" ".join(f"t{i}" for i in range(5, 36))], luat)


def test_dot_bien_doan_trich_goc_qua_dai(cay_tam):
    p = cay_tam / "du-lieu-gd3/gia-dinh/ho-so/HS-GDM01.yaml"
    dai = " ".join(["chữ"] * 61)
    p.write_bytes(p.read_bytes().replace("doan_trich_goc: \"Chấp thuận chủ trương đầu tư dự án\"".encode("utf-8"),
                                         f"doan_trich_goc: \"{dai}\"".encode("utf-8")))
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam)
    assert any(l["ma_kiem"] == "VG4" for t in kq["tep"] for l in t["loi"])


def test_dot_bien_trung_ma_giua_hai_tep(cay_tam):
    nguon = cay_tam / "du-lieu-gd3/cong-khai/ban-do/BD-MAU.yaml"
    (cay_tam / "du-lieu-gd3/cong-khai/ban-do/BD-MAU-ban-sao.yaml").write_bytes(nguon.read_bytes())
    kq = khs.quet_tat_ca(cay_tam / "du-lieu-gd3", goc=cay_tam)
    assert any(l["ma_kiem"] == "VG5" for t in kq["tep"] for l in t["loi"])


# ------------------------------------------------------------------ dòng lệnh: mã thoát 0 / 1 / 2

def chay(*ts: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/kiem_ho_so.py"), *ts], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300, check=False)


def test_dong_lenh_mau_hop_le_ma_0():
    r = chay("--khong-tra-kho", str(DU_LIEU / "gia-dinh/ho-so/HS-GDM01.yaml"))
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    assert json.loads(r.stdout)["hop_le"] is True


def test_dot_bien_dong_lenh_co_loi_ma_1(tmp_path):
    d = hs()
    d["trang_thai"][1]["gia_tri"] = "Chưa có"
    p = tmp_path / "hs.yaml"
    p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    assert chay("--khong-tra-kho", str(p)).returncode == 1


def test_dot_bien_dong_lenh_tep_hong_ma_2(tmp_path):
    p = tmp_path / "hong.yaml"
    p.write_text("a: [1, 2\n", encoding="utf-8")
    assert chay("--khong-tra-kho", str(p)).returncode == 2
    assert chay().returncode == 2


def test_ban_do_mau_tren_kho_ngu_lieu_that(kho_that):
    tra_nut, co_vb, _l = kho_that
    assert khs.kiem_ban_do(BD, tra_nut)["loi"] == []
    assert khs.kiem_dieu_huong(DH, co_vb, co_vb.chu_de)["loi"] == []
    dh = copy.deepcopy(DH)
    dh["buoc"][0]["chu_de"] = "chu-de-khong-co"
    assert "DH1" in ma_loi(khs.kiem_dieu_huong(dh, co_vb, co_vb.chu_de))
    d = bd()
    d["dieu_kien"][0]["can_cu"] = ["L143-2025-QH15::D999"]
    assert "BD2" in ma_loi(khs.kiem_ban_do(d, tra_nut)), "mã nút giả phải bị kho thật từ chối"


# ------------------------------------------------------------------ bổ sung theo kiểm toán 19b, 19c (K2)

def tl(d: dict, ma: str) -> dict:
    return next(x for x in d["tai_lieu"] if x["ma"] == ma)


def test_dot_bien_hinh_thuc_ban_ngoai_thang():
    d = hs()
    tl(d, "HS-GDM01-TL001")["hinh_thuc_ban"] = "Bản photo"
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_tinh_trang_hieu_luc_tai_lieu_ngoai_thang():
    d = hs()
    tl(d, "HS-GDM01-TL001")["tinh_trang_hieu_luc_tai_lieu"] = "Còn"
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_kiem_hieu_luc_ma_ghi_chua_kiem():
    d = hs()
    tl(d, "HS-GDM01-TL001")["tinh_trang_hieu_luc_tai_lieu"] = "Chưa kiểm"
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_bac_5_khong_ghi_da_xac_thuc():
    d = hs()
    tl(d, "HS-GDM01-TL004").pop("da_xac_thuc")
    assert "HS2" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_xac_nhan_nguon_chinh_bac_5_chua_xac_thuc():
    d = hs()
    dk(d, "HS-GDM01-DK004").update({"trang_thai_xac_nhan": "Đã xác nhận"})
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_bac_5_da_xac_thuc_thi_duoc_xac_nhan():
    d = hs()
    tl(d, "HS-GDM01-TL004")["da_xac_thuc"] = True
    dk(d, "HS-GDM01-DK004").update({"trang_thai_xac_nhan": "Đã xác nhận"})
    assert "HS3" not in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_da_xac_nhan_dua_ban_nhap():
    d = hs()
    tl(d, "HS-GDM01-TL001")["hinh_thuc_ban"] = "Bản nháp"
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_hai_nguon_chinh():
    d = hs()
    dk(d, "HS-GDM01-DK001")["nguon"].append({"tai_lieu": "HS-GDM01-TL002", "vi_tri": "phụ lục", "la_nguon_chinh": True})
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


@pytest.mark.parametrize("sua, ly_do", [
    ({"da_doi_chieu_nguon_khac": False}, "chưa đối chiếu nguồn khác"),
    ({"trang_thai_xac_nhan": "Chưa xác nhận"}, "chưa xác nhận"),
    ({"la_nhan_dinh_ai": True, "cap_yeu_cau": 2, "cap_kiem_chung": 1}, "nhận định AI chưa kiểm đủ cấp"),
])
def test_dot_bien_cao_chua_du_dieu_kien_3_6(sua, ly_do):
    d = hs()
    dk(d, "HS-GDM01-DK001").update(sua)
    assert "HS4" in ma_loi(khs.kiem_ho_so(d)), ly_do


@pytest.mark.parametrize("hl", ["Hết hiệu lực", "Bị thay thế", "Bị hủy"])
def test_dot_bien_cao_khi_tai_lieu_khong_con_hieu_luc(hl):
    d = hs()
    tl(d, "HS-GDM01-TL001")["tinh_trang_hieu_luc_tai_lieu"] = hl
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_du_dieu_kien_cao_may_khong_ep_ghi_cao():
    d = hs()
    dk(d, "HS-GDM01-DK001")["muc_tin_cay"] = "Trung bình"
    assert "HS4" not in ma_loi(khs.kiem_ho_so(d)), "điều kiện 3.6 là điều kiện cần, người được ghi thấp hơn"


def test_dot_bien_nhan_dinh_ai_anh_huong_cao_khong_cap_3():
    d = hs()
    dk(d, "HS-GDM01-DK004").update({"la_nhan_dinh_ai": True, "cap_yeu_cau": 2, "muc_anh_huong": "Cao"})
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_chi_loi_noi_ma_trung_binh():
    d = hs()
    dk(d, "HS-GDM01-DK005")["muc_tin_cay"] = "Trung bình"
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_thieu_nguon_chinh_lay_bac_yeu_nhat():
    """19b câu 3.2: không gắn nguồn chính thì lấy bậc yếu nhất — nguồn bậc 2 + bậc 6 → «Thấp»."""
    d = hs()
    dk(d, "HS-GDM01-DK006")["nguon"] = [{"tai_lieu": "HS-GDM01-TL001", "vi_tri": "Điều 1"},
                                         {"tai_lieu": "HS-GDM01-TL005", "vi_tri": "trang 2"}]
    dk(d, "HS-GDM01-DK006").update({"trang_thai_xac_nhan": "Chưa xác nhận", "muc_tin_cay": "Trung bình"})
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_doi_chon_khac_pham_vi_khong_bao():
    d = hs()
    moi = copy.deepcopy(dk(d, "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK007", "gia_tri": "có, ngày 01/6/2025", "pham_vi": "phan-ky-1"})
    d["du_kien"].append(moi)
    assert "HS3" not in ma_loi(khs.kiem_ho_so(d))
    moi["pham_vi"] = "toan-du-an"
    assert "HS3" in ma_loi(khs.kiem_ho_so(d)), "cùng phạm vi, giá trị khác → đối chọi"


def test_dot_bien_pham_vi_ngoai_danh_sach():
    d = hs()
    dk(d, "HS-GDM01-DK001")["pham_vi"] = "phan-ky-9"
    assert "HS1" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_tu_can_kiem_tra_nguon_ghi_mau_thuan():
    d = hs()
    d["trang_thai"].append({"ma": "HS-GDM01-TT005", "nhom": "DAU_TU", "gia_tri": "Có mâu thuẫn",
                            "tu_du_kien": ["HS-GDM01-DK006"], "tai_ngay": "2026-12-09", "pham_vi": "toan-du-an"})
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_truoc_ngay_su_kien():
    d = hs()
    d["trang_thai"][0]["tai_ngay"] = "2024-01-01"
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_trang_thai_khac_pham_vi_du_kien():
    d = hs()
    dk(d, "HS-GDM01-DK001")["pham_vi"] = "phan-ky-1"
    assert "HS5" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_dieu_huong_thu_tu_trung():
    dh = copy.deepcopy(DH)
    dh["buoc"][1]["thu_tu"] = dh["buoc"][0]["thu_tu"]
    assert "DH1" in ma_loi(khs.kiem_dieu_huong(dh))


def test_dot_bien_vbqppl_hieu_luc_sau_ngay_su_kien_khong_duoc_cao():
    d = hs()
    tl(d, "HS-GDM01-TL001").update({"loai": "vbqppl", "bac_nguon": 1, "ngay_hieu_luc": "2024-06-01"})
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_chung_tu_du_an_ban_hanh_sau_su_kien_khong_chan_cao():
    """Kiểm toán 20 câu 2.2: chứng từ dự án ban hành sau để xác nhận sự kiện trước — không chặn «Cao»."""
    d = hs()
    tl(d, "HS-GDM01-TL001").update({"ngay_ban_hanh": "2024-06-01", "ngay_hieu_luc": "2024-06-01"})
    assert "HS4" not in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_chi_tai_lieu_chua_tim_thay_ma_trung_binh():
    d = hs()
    dk(d, "HS-GDM01-DK004").update({"nguon": [{"tai_lieu": "HS-GDM01-TL003", "vi_tri": "toàn văn"}],
                                    "muc_tin_cay": "Trung bình"})
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_thieu_nguon_chinh_bac_2_va_5_khong_duoc_cao():
    d = hs()
    tl(d, "HS-GDM01-TL004")["da_xac_thuc"] = True
    x = dk(d, "HS-GDM01-DK001")
    x["nguon"] = [{"tai_lieu": "HS-GDM01-TL001", "vi_tri": "Điều 1"}, {"tai_lieu": "HS-GDM01-TL004", "vi_tri": "mục 1"}]
    x["trang_thai_xac_nhan"] = "Chưa xác nhận"
    kq = khs.kiem_ho_so(d)
    assert any(l["ma_kiem"] == "HS4" and "bậc 4–5" in l["noi_dung"] for l in kq["loi"]), \
        "thiếu nguồn chính → bậc yếu nhất (5) → tối đa «Trung bình» (kiểm toán 20b: khẳng định đúng lý do)"


def test_dot_bien_da_xac_nhan_hai_nguon_khac_gia_tri():
    d = hs()
    x = dk(d, "HS-GDM01-DK001")
    x["nguon"][0]["gia_tri_theo_nguon"] = "10/5/2024"
    x["nguon"].append({"tai_lieu": "HS-GDM01-TL002", "vi_tri": "phụ lục", "gia_tri_theo_nguon": "12/5/2024"})
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_nguon_chinh_bi_huy():
    d = hs()
    tl(d, "HS-GDM01-TL001")["tinh_trang_hieu_luc_tai_lieu"] = "Bị hủy"
    assert "HS3" in ma_loi(khs.kiem_ho_so(d))


def test_du_kien_cung_noi_dung_khac_thoi_diem_la_lich_su_khong_doi_chon():
    d = hs()
    moi = copy.deepcopy(dk(d, "HS-GDM01-DK001"))
    moi.update({"ma": "HS-GDM01-DK007", "gia_tri": "có, điều chỉnh ngày 01/6/2025", "ngay_su_kien": "2025-06-01"})
    d["du_kien"].append(moi)
    assert "HS3" not in ma_loi(khs.kiem_ho_so(d))


def test_xac_nhan_khong_co_khong_can_hinh_thuc_ban():
    d = hs()
    tl(d, "HS-GDM01-TL003").update({"tinh_trang_tai_lieu": "Xác nhận không có", "hinh_thuc_ban": ""})
    assert "HS2" not in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_khuyen_nghi_tu_tro_chinh_minh():
    d = bd()
    d["dieu_kien"][3]["can_cu"] = ["BD-MAU-DKN004"]
    kq = khs.kiem_ban_do(d, tra_gia)
    assert any(l["ma_kiem"] == "BD3" and "tự trỏ" in l["noi_dung"] for l in kq["loi"])


def test_khuyen_nghi_dan_du_kien_ho_so_duoc():
    d = bd()
    d["dieu_kien"][3]["can_cu"] = ["HS-GDM01-DK001"]
    assert khs.kiem_ban_do(d, tra_gia)["loi"] == []


def test_dot_bien_dieu_kien_bi_thay_van_hieu_luc():
    d = bd()
    moi = copy.deepcopy(d["dieu_kien"][3])
    moi.update({"ma": "BD-MAU-DKN005", "thay_the": "BD-MAU-DKN004"})
    d["dieu_kien"].append(moi)
    assert "BD1" in ma_loi(khs.kiem_ban_do(d, tra_gia))
    d["dieu_kien"][3]["trang_thai_dieu_kien"] = "ngung_ap_dung"
    assert "BD1" not in ma_loi(khs.kiem_ban_do(d, tra_gia))


def test_dot_bien_vung_that_ngoai_du_lieu_gd3_cung_bi_tu_choi(tmp_path):
    p = tmp_path / "hs.yaml"
    d = hs(vung="that")
    p.write_bytes(yaml.safe_dump(d, allow_unicode=True).encode("utf-8"))
    assert any(l["ma_kiem"] == "VG1" for l in khs.kiem_tep(p)["loi"])


@pytest.mark.parametrize("sua", [lambda x: x.update(la_nhan_dinh_ai=True, cap_yeu_cau=True),
                                 lambda x: x.update(la_nhan_dinh_ai=True, cap_yeu_cau=4)])
def test_dot_bien_cap_yeu_cau_sai_kieu(sua):
    d = hs()
    sua(dk(d, "HS-GDM01-DK004"))
    assert "HS4" in ma_loi(khs.kiem_ho_so(d))


def test_dot_bien_phu_thuoc_ban_do_khong_phai_danh_sach():
    d = bd()
    d["dieu_kien"][1]["phu_thuoc"] = "BD-MAU-DKN001"
    assert "BD4" in ma_loi(khs.kiem_ban_do(d, tra_gia))
