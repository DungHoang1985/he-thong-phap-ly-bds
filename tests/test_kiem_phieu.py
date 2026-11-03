"""tests/test_kiem_phieu.py
Máy kiểm phiếu phân tích (scripts/kiem_phieu.py, cổng GĐ2b B6). Phiếu mẫu hợp lệ trên văn bản giả của
tests/test_tra_cuu.py; mỗi ca đột biến làm hỏng đúng một nguyên tắc (P1–P7, nhắc kiểm tra) và phải bị bắt đúng mã
kiểm; dòng lệnh in JSON, mã thoát 0 / 1 / 2.
"""

from __future__ import annotations

import copy
from datetime import date
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.kiem_phieu as kp
import scripts.tra_cuu as tc
from tests.test_tra_cuu import A, B, HANG, cac_the, van_ban_gia

HOM_NAY = date(2026, 11, 3)

PHIEU = {
    "ma": "PT-TEST-01",
    "ngay_hoi": "2026-11-03",
    "cau_hoi": "Câu hỏi giả định",
    "du_kien": [{"ma": "DK-01", "noi_dung": "Dữ kiện giả định", "nguon": "Hồ sơ giả định số 1",
                 "trang_thai_xac_nhan": "Đã xác nhận", "muc_tin_cay": "Cao", "ly_do_tin_cay": "bản chính"}],
    "gia_dinh": [{"ma": "GD-01", "noi_dung": "Giả định"}],
    "suy_luan": [{"ma": "SL-01", "noi_dung": "Suy luận", "can_cu": [f"{A}::D2::K1"]}],
    "ket_luan": [{"ma": "KL-01", "noi_dung": "Kết luận", "can_cu": [f"{A}::D1::K1::P-b"],
                  "muc_co_so": "Đủ cơ sở", "muc_tin_cay": "Cao", "ly_do_tin_cay": "bậc 1, đã kiểm hiệu lực"}],
    "du_lieu_con_thieu": [],
    "nguoi_quyet_dinh": "",
}


@pytest.fixture()
def cay(tmp_path):
    return tc.CayNut(van_ban_gia(tmp_path / "documents"))


def kiem(cay, phieu, the=None, hom_nay=HOM_NAY):
    return kp.kiem(phieu, cay, HANG, the or cac_the(), hom_nay)


def ma_loi(r):
    return sorted({l["ma_kiem"] for l in r["loi"]})


def sua(**kw):
    p = copy.deepcopy(PHIEU)
    p.update(kw)
    return p


def test_phieu_mau_hop_le(cay):
    r = kiem(cay, PHIEU)
    assert r["hop_le"] and r["loi"] == [] and r["phieu"] == "PT-TEST-01"
    # D2::K1 có hàng bổ sung ở Điều 2 (tổ tiên) → cảnh báo P3, không phải lỗi
    assert [c["ma_kiem"] for c in r["canh_bao"]] == ["P3"]
    assert {c["nut"] for c in r["can_cu"]} == {f"{A}::D2::K1", f"{A}::D1::K1::P-b"}


# ------------------------------------------------------------------ P1 cấu trúc

@pytest.mark.parametrize("truong", kp.TRUONG_PHIEU)
def test_dot_bien_p1_thieu_truong_phieu(cay, truong):
    p = copy.deepcopy(PHIEU)
    del p[truong]
    assert "P1" in ma_loi(kiem(cay, p))


@pytest.mark.parametrize("nhom,truong", [(n, t) for n, ts in kp.TRUONG_MUC.items() for t in ts])
def test_dot_bien_p1_thieu_truong_muc(cay, nhom, truong):
    p = copy.deepcopy(PHIEU)
    del p[nhom][0][truong]
    assert "P1" in ma_loi(kiem(cay, p)), (nhom, truong)


@pytest.mark.parametrize("nhom,truong,gia_tri", [("du_kien", "trang_thai_xac_nhan", "Đã kiểm"),
                                                 ("du_kien", "muc_tin_cay", "Rất cao"),
                                                 ("ket_luan", "muc_co_so", "Đúng")])
def test_dot_bien_p1_gia_tri_ngoai_thang_so_tay(cay, nhom, truong, gia_tri):
    p = copy.deepcopy(PHIEU)
    p[nhom][0][truong] = gia_tri
    assert "P1" in ma_loi(kiem(cay, p))


def test_dot_bien_p1_ngay_hoi_sai_va_ma_trung(cay):
    assert "P1" in ma_loi(kiem(cay, sua(ngay_hoi="03/11/2026")))
    p = copy.deepcopy(PHIEU)
    p["gia_dinh"][0]["ma"] = "DK-01"
    assert "P1" in ma_loi(kiem(cay, p))


# ------------------------------------------------------------------ P2 truy nguyên

def test_dot_bien_p2_ma_nut_khong_co_that(cay):
    p = copy.deepcopy(PHIEU)
    p["ket_luan"][0]["can_cu"] = [f"{A}::D9::K1"]
    r = kiem(cay, p)
    assert "P2" in ma_loi(r) and not r["hop_le"]


def test_dot_bien_p2_can_cu_khong_phai_ma_nut(cay):
    p = copy.deepcopy(PHIEU)
    p["suy_luan"][0]["can_cu"] = ["Điều 1 Luật giả"]
    assert "P2" in ma_loi(kiem(cay, p))


def test_dot_bien_p2_nguon_du_kien_dang_ma_nut_cung_bi_kiem(cay):
    p = copy.deepcopy(PHIEU)
    p["du_kien"][0]["nguon"] = f"{A}::D7"
    assert "P2" in ma_loi(kiem(cay, p))


# ------------------------------------------------------------------ P3 thời điểm áp dụng

def test_dot_bien_p3_can_cu_bi_bai_bo_tai_ngay_hoi(cay):
    p = copy.deepcopy(PHIEU)
    p["ket_luan"][0]["can_cu"] = [f"{A}::D1::K1::P-b"]
    h = HANG + [{"bang": "x", "nut": f"{A}::D1::K1", "hanh_dong": "bãi bỏ", "nut_moi": "",
                 "ngay_hieu_luc": date(2026, 1, 1), "ghi_chu": ""}]
    r = kp.kiem(p, cay, h, cac_the(), HOM_NAY)
    assert "P3" in ma_loi(r)
    r = kp.kiem(sua(ngay_hoi="2025-12-31"), cay, h, cac_the(), HOM_NAY)
    assert "P3" not in ma_loi(r)


def test_dot_bien_p3_van_ban_chua_hieu_luc_tai_ngay_hoi(cay):
    assert "P3" in ma_loi(kiem(cay, sua(ngay_hoi="2024-07-31")))
    assert "P3" not in ma_loi(kiem(cay, sua(ngay_hoi="2024-08-01")))


def test_dot_bien_p3_can_cu_da_sua_doi_la_canh_bao(cay):
    p = copy.deepcopy(PHIEU)
    p["ket_luan"][0]["can_cu"] = [f"{A}::D1::K2"]
    r = kiem(cay, p)
    assert r["hop_le"] and any(c["ma_kiem"] == "P3" and f"{B}::D1::K1" in c["noi_dung"] for c in r["canh_bao"])


# ------------------------------------------------------------------ P4 thứ bậc nguồn

@pytest.mark.parametrize("sua_the,ky_vong", [({"bac_nguon": "6"}, True), ({"bac_nguon": "7"}, True),
                                             ({"loai_the": "rút gọn"}, True), ({"bac_nguon": "5"}, False)])
def test_dot_bien_p4_bac_nguon(cay, sua_the, ky_vong):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], muc_tin_cay="Thấp")], suy_luan=[])
    assert ("P4" in ma_loi(kiem(cay, p, cac_the(**sua_the)))) is ky_vong


# ------------------------------------------------------------------ P5 tách bạch

def test_dot_bien_p5_suy_luan_ghi_da_xac_nhan(cay):
    p = copy.deepcopy(PHIEU)
    p["suy_luan"][0]["trang_thai_xac_nhan"] = "Đã xác nhận"
    assert "P5" in ma_loi(kiem(cay, p))


def test_dot_bien_p5_muc_cao_voi_can_cu_bac_4(cay):
    assert "P5" in ma_loi(kiem(cay, PHIEU, cac_the(bac_nguon="4")))
    assert "P5" not in ma_loi(kiem(cay, PHIEU, cac_the(bac_nguon="3")))


def test_dot_bien_p5_muc_cao_khong_can_cu(cay):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], can_cu=[], muc_co_so="Chưa đủ cơ sở")],
            du_lieu_con_thieu=["hồ sơ giả định"])
    assert "P5" in ma_loi(kiem(cay, p))


# ------------------------------------------------------------------ P6 không lấp khoảng trống

def test_chua_du_co_so_kem_du_lieu_con_thieu_hop_le(cay):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], can_cu=[], muc_co_so="Chưa đủ cơ sở", muc_tin_cay="Thấp")],
            du_lieu_con_thieu=["quyết định giao đất (giả định)"])
    assert kiem(cay, p)["hop_le"]


def test_dot_bien_p6_du_co_so_khong_can_cu(cay):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], can_cu=[], muc_tin_cay="Thấp")], du_lieu_con_thieu=["x"])
    assert "P6" in ma_loi(kiem(cay, p))


def test_dot_bien_p6_co_tranh_luan_khong_can_cu(cay):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], can_cu=[], muc_co_so="Có tranh luận", muc_tin_cay="Thấp")],
            du_lieu_con_thieu=["x"])
    assert "P6" in ma_loi(kiem(cay, p))


def test_dot_bien_p6_chua_du_co_so_khong_ghi_du_lieu_thieu(cay):
    p = sua(ket_luan=[dict(PHIEU["ket_luan"][0], muc_co_so="Chưa đủ cơ sở")])
    assert "P6" in ma_loi(kiem(cay, p))


def test_dot_bien_p6_du_kien_thieu_du_lieu_khong_ghi(cay):
    p = copy.deepcopy(PHIEU)
    p["du_kien"][0].update(trang_thai_xac_nhan="Thiếu dữ liệu", muc_tin_cay="Thấp")
    assert "P6" in ma_loi(kiem(cay, p))
    p["du_lieu_con_thieu"] = ["dữ kiện DK-01"]
    assert "P6" not in ma_loi(kiem(cay, p))


# ------------------------------------------------------------------ P7, nhắc kiểm tra

def test_dot_bien_p7_nguoi_quyet_dinh_da_dien_la_canh_bao(cay):
    r = kiem(cay, sua(nguoi_quyet_dinh="Ai đó"))
    assert r["hop_le"] and "P7" in [c["ma_kiem"] for c in r["canh_bao"]]


def test_dot_bien_nhac_kiem_tra_qua_30_ngay(cay):
    assert "K22" not in [c["ma_kiem"] for c in kiem(cay, PHIEU)["canh_bao"]]
    r = kiem(cay, PHIEU, hom_nay=date(2026, 12, 15))
    assert r["hop_le"] and "K22" in [c["ma_kiem"] for c in r["canh_bao"]]


# ------------------------------------------------------------------ dòng lệnh

def test_dong_lenh_in_json_va_ma_thoat(tmp_path):
    hop_le = tmp_path / "phieu.yaml"
    hop_le.write_text("ma: X\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "scripts/kiem_phieu.py", str(hop_le)], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8")
    assert r.returncode == 1 and json.loads(r.stdout)["hop_le"] is False
    hong = tmp_path / "hong.yaml"
    hong.write_text("ma: [\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "scripts/kiem_phieu.py", str(hong)], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8")
    assert r.returncode == 2 and "loi" in json.loads(r.stderr)
