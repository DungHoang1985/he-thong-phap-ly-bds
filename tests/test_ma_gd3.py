"""tests/test_ma_gd3.py — quy tắc mã đối tượng GĐ3 (G3A, 09/12/2026; đặc tả dac-ta/gd3/dac-ta-g3a.md mục 1).

Một nơi duy nhất (`ids.kiem_ma_gd3`); không dùng "::" để không bao giờ trùng mã nút văn bản pháp luật. Ca `dot_bien`:
mã sai dạng phải bị từ chối; mã GĐ3 không được hợp lệ như mã văn bản hay bị tách thành Điều/khoản.
"""

from __future__ import annotations

import re

import pytest

import ids

DUNG = {
    "HS-GDH01": "ho_so", "HS-GDH01-TL001": "tai_lieu", "HS-GDH01-DK001": "du_kien", "HS-GDH01-TT001": "trang_thai",
    "BD-LC1": "ban_do", "BD-LC1-DK001": "dieu_kien", "DH-LC1": "dieu_huong", "DH-LC1-B001": "buoc",
    "TH-G3-001": "tinh_huong", "PT-20261209-001": "phieu", "HS-GDM01-DK1000": "du_kien", "BD-MAU-DK12345": "dieu_kien",
}


@pytest.mark.parametrize("ma, loai", sorted(DUNG.items()))
def test_ma_dung_duoc_nhan_dung_loai(ma, loai):
    assert ids.kiem_ma_gd3(ma)["loai"] == loai
    assert ids.kiem_ma_gd3(ma, loai)["loai"] == loai


@pytest.mark.parametrize("ma", [
    "HS-GDH01::DK001",      # "::" là của mã nút văn bản
    "HS-GD-H01-DK001",      # gạch trong mã gốc
    "HS-GDH01-DK01",        # số dưới 3 chữ số
    "HS-gdh01",             # chữ thường
    "HS-GĐH01",             # chữ có dấu
    "HS-GDH01-XX001",       # mã con lạ
    "HS-G",                 # mã gốc quá ngắn
    "PT-20261332-001",      # ngày không có
    "PT-GDH01-20261209-01", # kiểu cũ của kế hoạch bản 1
    " HS-GDH01",            # khoảng trắng
    "L61-2020-QH14",        # mã văn bản
    "",
])
def test_dot_bien_ma_sai_dang_bi_tu_choi(ma):
    assert not ids.la_ma_gd3(ma)
    with pytest.raises(ValueError):
        ids.kiem_ma_gd3(ma)


def test_dot_bien_sai_loai_bi_tu_choi():
    with pytest.raises(ValueError):
        ids.kiem_ma_gd3("HS-GDH01-TL001", "du_kien")
    with pytest.raises(ValueError):
        ids.kiem_ma_gd3("BD-LC1-DK001", "du_kien")   # điều kiện của bản đồ ≠ dữ kiện của hồ sơ


def test_khu_hoi_tao_va_tach():
    for loai, goc, so in [("tai_lieu", "GDH01", 1), ("du_kien", "GDH01", 1234), ("dieu_kien", "LC1", 7),
                          ("buoc", "LC1", 2), ("tinh_huong", "G3", 15), ("phieu", "20261209", 3)]:
        ma = ids.tao_ma_gd3(loai, goc, so)
        t = ids.kiem_ma_gd3(ma, loai)
        assert int(t["so"]) == so and t["loai"] == loai
    assert ids.tao_ma_gd3("ho_so", "GDH01") == "HS-GDH01"


def test_dot_bien_tao_so_khong_hop_le():
    for so in (0, -1, None):
        with pytest.raises(ValueError):
            ids.tao_ma_gd3("du_kien", "GDH01", so)


@pytest.mark.parametrize("ma", sorted(DUNG))
def test_dot_bien_ma_gd3_khong_la_ma_van_ban_hay_ma_nut(ma):
    assert "::" not in ma
    assert not ids.la_doc_id_hop_le(ma), "mã GĐ3 không được hợp lệ như mã văn bản"
    assert not ids.la_doc_id_hop_le(ma.split("-")[0] + "1-2026-QH15"), "tiền tố GĐ3 không được thành mã loại văn bản"


def test_tien_to_gd3_khong_trung_ma_loai_van_ban():
    loai_vb = re.search(r"\^\(([A-Z|]+)\)", ids._RE_DOC_ID.pattern).group(1).split("|")
    assert loai_vb and not set(ids.TIEN_TO_GD3) & set(loai_vb), "HS, BD, DH, TH, PT cấm làm mã loại văn bản"


def test_ma_muc_phieu():
    for m in ("DK001", "GD001", "SL010", "KL1000", "R001"):
        assert ids.MAU_MA_MUC_PHIEU.fullmatch(m)
    for m in ("DK01", "dk001", "X001", "DK-001"):
        assert not ids.MAU_MA_MUC_PHIEU.fullmatch(m)
