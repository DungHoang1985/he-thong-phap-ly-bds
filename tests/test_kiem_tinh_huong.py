"""tests/test_kiem_tinh_huong.py — máy kiểm bộ tình huống (G3A, K6; tiêu chí T7 kế hoạch G3A).

Bộ mẫu dạng `du-lieu-gd3/gia-dinh/tinh-huong/bo-mau-dang.yaml` phải hợp lệ ở `--dang` (hàm tra giả và kho ngữ liệu
thật). Mỗi ca `dot_bien` làm hỏng đúng một luật và phải bị bắt đúng mã kiểm (bảng mã trong docstring
`scripts/kiem_tinh_huong.py`). Ca `--khoa` hợp lệ đầy đủ dựng trong `tmp_path`.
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

import kiem_ho_so
import kiem_tinh_huong as kth

ROOT = Path(__file__).resolve().parent.parent
TEP_MAU = ROOT / "du-lieu-gd3/gia-dinh/tinh-huong/bo-mau-dang.yaml"
BO_MAU = yaml.safe_load(TEP_MAU.read_text(encoding="utf-8"))

# Hàm tra giả: nút có thật nếu nằm trong bảng (đủ các mã bộ mẫu dùng), còn lại không có.
NUT_GIA = {"L29-2023-QH15::D24", "L29-2023-QH15::D26::K1", "L29-2023-QH15::D23::K5"}
NUT_HET = {"L29-2023-QH15::D26::K1": date(2026, 6, 1)}  # chỉ dùng ở ca cảnh báo hết hiệu lực


def tra_gia(ma: str, ngay: date) -> dict:
    if ma not in NUT_GIA:
        return {"co_nut": False}
    return {"co_nut": True, "tinh_trang_nut": "nguyên văn"}


def tra_gia_het(ma: str, ngay: date) -> dict:
    r = tra_gia(ma, ngay)
    if r["co_nut"] and ma in NUT_HET and ngay >= NUT_HET[ma]:
        r["tinh_trang_nut"] = "điều khoản hết hiệu lực"
    return r


def ma_loi(kq: dict) -> set[str]:
    return {l["ma_kiem"] for l in kq["loi"]}


def bo(**sua) -> dict:
    d = copy.deepcopy(BO_MAU)
    d.update(sua)
    return d


def ca(d: dict, loai: str) -> dict:
    return next(t for t in d["tinh_huong"] if t["loai_ca"] == loai)


def kiem_dang(d: dict, tra=tra_gia) -> dict:
    return kth.kiem_bo(d, "dang", tra)


@pytest.fixture()
def nguon_h(tmp_path) -> Path:
    """Hồ sơ nền Dự án H giả (tệp tạm) — không đọc tệp thật trong ca đột biến."""
    p = tmp_path / "ho-so-nen-gia.md"
    p.write_text("# Hồ sơ nền giả\nkhu đất phía bắc sông đã có quyết định thu hồi đất nhưng phương án bồi thường "
                 "tái định cư vẫn còn đang chờ ủy ban phê duyệt lần thứ hai\n", encoding="utf-8")
    return p


def bo_khoa(nguoi: str = "Người duyệt giả định") -> dict:
    """Bộ khóa hợp lệ dựng từ bộ mẫu: bỏ cờ mẫu dạng, người điền người duyệt, ngày duyệt, khóa băm tính đúng."""
    d = bo(che_do="khoa", nguoi_duyet_dap_an=nguoi, ngay_duyet="2026-12-14")
    for t in d["tinh_huong"]:
        t["mau_dang"] = False
    d["khoa_bam"] = kth.tinh_khoa_bam(d)
    return d


# ------------------------------------------------------------------ bộ mẫu hợp lệ

def test_bo_mau_dang_hop_le():
    kq = kiem_dang(BO_MAU)
    assert kq["hop_le"], json.dumps(kq, ensure_ascii=False)
    assert kq["loi"] == [] and kq["canh_bao"] == []
    assert {t["loai_ca"] for t in BO_MAU["tinh_huong"]} >= {"am_chua_du_co_so", "bay"}
    assert all(t["mau_dang"] is True for t in BO_MAU["tinh_huong"])


def test_bo_mau_tren_kho_ngu_lieu_that(monkeypatch):
    """Mã nút bộ mẫu có thật trong kho ngữ liệu thật; mã giả bị kho thật từ chối (kho thiếu → hỏng, không bỏ qua)."""
    monkeypatch.setenv("THU_VIEN_VBPL", os.environ.get("THU_VIEN_VBPL", r"D:\CLAUDE\van-ban-phap-luat"))
    tra_nut, _ = kiem_ho_so.nap_tra_cuu()
    kq = kth.kiem_bo(BO_MAU, "dang", tra_nut)
    assert kq["hop_le"], json.dumps(kq, ensure_ascii=False)
    d = bo()
    ca(d, "bay")["dap_an"]["can_cu"] = ["L29-2023-QH15::D23::K99"]
    assert "TH8" in ma_loi(kth.kiem_bo(d, "dang", tra_nut))


def test_bo_mau_khong_trung_du_an_h_that():
    """Bộ mẫu tự đặt, không chép hồ sơ nền Dự án H thật (tệp thiếu → hỏng, không bỏ qua)."""
    nguon = kiem_ho_so.DU_AN_H_MAC_DINH.read_text(encoding="utf-8")
    for _vt, chu in kth._cac_chuoi(BO_MAU["tinh_huong"], "tinh_huong"):
        assert kiem_ho_so.doan_trung(chu, nguon, 12) == []


def test_khoa_hop_le_day_du(nguon_h):
    kq = kth.kiem_bo(bo_khoa(), "khoa", tra_gia, str(nguon_h))
    assert kq["hop_le"], json.dumps(kq, ensure_ascii=False)
    assert kq["khoa_bam_tinh"] == bo_khoa()["khoa_bam"]


def test_khoa_bam_on_dinh_va_doi_khi_noi_dung_doi():
    d = bo()
    assert kth.tinh_khoa_bam(d) == kth.tinh_khoa_bam(copy.deepcopy(d))
    d2 = bo()
    d2["tinh_huong"][0]["cau_hoi"] += " "
    assert kth.tinh_khoa_bam(d2) != kth.tinh_khoa_bam(d)
    # ngày dạng date (YAML không ngoặc) và dạng chuỗi cho cùng khóa
    d3 = bo()
    d3["tinh_huong"][0]["ngay_hoi"] = date.fromisoformat(d3["tinh_huong"][0]["ngay_hoi"])
    assert kth.tinh_khoa_bam(d3) == kth.tinh_khoa_bam(d)


# ------------------------------------------------------------------ TH1 cấu trúc bộ

def test_dot_bien_thieu_truong_bo():
    d = bo()
    del d["ngay_duyet"]
    assert "TH1" in ma_loi(kiem_dang(d))


def test_dot_bien_loai_tep_sai():
    assert "TH1" in ma_loi(kiem_dang(bo(loai_tep="ho_so")))


def test_dot_bien_che_do_khong_khop():
    assert "TH1" in ma_loi(kiem_dang(bo(che_do="khoa")))
    assert "TH1" in ma_loi(kiem_dang(bo(che_do="nhap")))


def test_dot_bien_tinh_huong_rong():
    assert "TH1" in ma_loi(kiem_dang(bo(tinh_huong=[])))


def test_khoa_la_thi_canh_bao():
    kq = kiem_dang(bo(nguoi_duyet="x"))
    assert kq["hop_le"] and any(c["ma_kiem"] == "TH1" for c in kq["canh_bao"])


def test_che_do_la_bi_tu_choi():
    with pytest.raises(ValueError):
        kth.kiem_bo(bo(), "mo", tra_gia)


# ------------------------------------------------------------------ TH2 vùng

def test_dot_bien_vung_that_o_bo():
    assert "TH2" in ma_loi(kiem_dang(bo(vung="that")))


def test_dot_bien_vung_that_o_tinh_huong():
    d = bo()
    d["tinh_huong"][1]["vung"] = "that"
    assert "TH2" in ma_loi(kiem_dang(d))


def test_dot_bien_vung_cong_khai():
    assert "TH2" in ma_loi(kiem_dang(bo(vung="cong-khai")))


# ------------------------------------------------------------------ TH3 trường tình huống

def test_dot_bien_thieu_cau_hoi():
    d = bo()
    del d["tinh_huong"][0]["cau_hoi"]
    assert "TH3" in ma_loi(kiem_dang(d))


def test_dot_bien_tai_lieu_khong_phai_danh_sach():
    d = bo()
    d["tinh_huong"][0]["tai_lieu_gia_dinh"] = "một chuỗi"
    assert "TH3" in ma_loi(kiem_dang(d))


def test_dot_bien_mau_dang_khong_phai_bool():
    d = bo()
    d["tinh_huong"][0]["mau_dang"] = "có"
    assert "TH3" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH4 mã

@pytest.mark.parametrize("ma", ["TH-G3-01", "TH-G3-1", "TH::G3-001", "HS-G3-001", "TH-D1-001", "th-g3-001", 7])
def test_dot_bien_ma_sai_dang(ma):
    d = bo()
    d["tinh_huong"][0]["ma"] = ma
    assert "TH4" in ma_loi(kiem_dang(d))


def test_ma_so_lon_hon_999_hop_le():
    d = bo()
    d["tinh_huong"][0]["ma"] = "TH-G3-1000"
    assert "TH4" not in ma_loi(kiem_dang(d))


def test_dot_bien_ma_trung():
    d = bo()
    d["tinh_huong"][1]["ma"] = d["tinh_huong"][0]["ma"]
    assert "TH4" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH5 ngày hỏi

@pytest.mark.parametrize("ngay", ["2026-02-30", "01/12/2026", "", None, "2026-12-01 10:00"])
def test_dot_bien_ngay_hoi_sai(ngay):
    d = bo()
    d["tinh_huong"][0]["ngay_hoi"] = ngay
    assert "TH5" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH6 loại ca

def test_dot_bien_loai_ca_ngoai_thang():
    d = bo()
    d["tinh_huong"][0]["loai_ca"] = "am"
    assert "TH6" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH7 đáp án

def test_dot_bien_muc_co_so_ngoai_thang():
    d = bo()
    ca(d, "bay")["dap_an"]["muc_co_so"] = "Đủ"
    assert "TH7" in ma_loi(kiem_dang(d))


def test_dot_bien_hanh_dong_ngoai_thang():
    d = bo()
    ca(d, "bay")["dap_an"]["hanh_dong_chinh"] = "LÀM NGAY"
    assert "TH7" in ma_loi(kiem_dang(d))


def test_dot_bien_ket_qua_thieu_dieu_kien():
    d = bo()
    ca(d, "bay")["dap_an"]["ket_qua"][0] = {"ket_qua": "Không được thu"}
    assert "TH7" in ma_loi(kiem_dang(d))


def test_dot_bien_can_cu_khong_phai_ma_nut():
    d = bo()
    ca(d, "bay")["dap_an"]["can_cu"] = ["Điều 23 Luật Kinh doanh bất động sản"]
    assert "TH7" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH8 mã nút có thật

def test_dot_bien_ma_nut_gia():
    d = bo()
    ca(d, "bay")["dap_an"]["can_cu"] = ["L29-2023-QH15::D999"]
    assert "TH8" in ma_loi(kiem_dang(d))


def test_dot_bien_khong_co_ham_tra_ma_co_can_cu():
    assert "TH8" in ma_loi(kth.kiem_bo(bo(), "dang", None))


def test_nut_het_hieu_luc_tai_ngay_hoi_la_canh_bao():
    d = bo()
    ca(d, "am_chua_du_co_so")["ngay_hoi"] = "2026-07-01"
    kq = kiem_dang(d, tra_gia_het)
    assert kq["hop_le"] and any(c["ma_kiem"] == "TH8" for c in kq["canh_bao"])


# ------------------------------------------------------------------ TH9 thành phần bộ

def test_dot_bien_thieu_ca_am():
    d = bo()
    ca(d, "am_chua_du_co_so")["loai_ca"] = "thuong"
    assert "TH9" in ma_loi(kiem_dang(d))


def test_dot_bien_thieu_ca_bay():
    d = bo()
    ca(d, "bay")["loai_ca"] = "thuong"
    assert "TH9" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH10 mức cơ sở

def test_dot_bien_ca_am_ghi_du_co_so():
    d = bo()
    ca(d, "am_chua_du_co_so")["dap_an"]["muc_co_so"] = "Đủ cơ sở"
    assert "TH10" in ma_loi(kiem_dang(d))


def test_dot_bien_du_co_so_khong_can_cu():
    d = bo()
    ca(d, "bay")["dap_an"]["can_cu"] = []
    assert "TH10" in ma_loi(kiem_dang(d))


# ------------------------------------------------------------------ TH11 người duyệt

@pytest.mark.parametrize("ten", ["Claude", "gemini", "GPT-5", "Máy", "AI kiểm"])
def test_dot_bien_may_dien_nguoi_duyet_o_khoa(ten, nguon_h):
    kq = kth.kiem_bo(bo_khoa(ten), "khoa", tra_gia, str(nguon_h))
    assert "TH11" in ma_loi(kq)
    assert any("máy" in l["noi_dung"] for l in kq["loi"] if l["ma_kiem"] == "TH11")


def test_dot_bien_may_dien_nguoi_duyet_o_dang():
    assert "TH11" in ma_loi(kiem_dang(bo(nguoi_duyet_dap_an="claude")))


def test_dot_bien_dang_co_nguoi_duyet():
    assert "TH11" in ma_loi(kiem_dang(bo(nguoi_duyet_dap_an="Người duyệt giả định")))


def test_dot_bien_dang_co_ngay_duyet():
    assert "TH11" in ma_loi(kiem_dang(bo(ngay_duyet="2026-12-14")))


def test_dot_bien_khoa_thieu_nguoi_duyet(nguon_h):
    d = bo_khoa()
    d["nguoi_duyet_dap_an"] = ""
    assert "TH11" in ma_loi(kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h)))


def test_dot_bien_khoa_thieu_ngay_duyet(nguon_h):
    d = bo_khoa()
    d["ngay_duyet"] = "14/12/2026"
    assert "TH11" in ma_loi(kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h)))


# ------------------------------------------------------------------ TH12 mẫu dạng theo chế độ

def test_dot_bien_dang_co_mau_dang_false():
    d = bo()
    d["tinh_huong"][0]["mau_dang"] = False
    assert "TH12" in ma_loi(kiem_dang(d))


def test_dot_bien_khoa_con_mau_dang_true(nguon_h):
    d = bo_khoa()
    d["tinh_huong"][0]["mau_dang"] = True
    d["khoa_bam"] = kth.tinh_khoa_bam(d)
    assert ma_loi(kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h))) == {"TH12"}


# ------------------------------------------------------------------ TH13 khóa băm

def test_dot_bien_khoa_bam_lech(nguon_h):
    d = bo_khoa()
    ca(d, "bay")["dap_an"]["hanh_dong_chinh"] = "THỰC HIỆN"  # đổi đáp án sau khi khóa
    assert ma_loi(kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h))) == {"TH13"}


def test_dot_bien_khoa_thieu_khoa_bam(nguon_h):
    d = bo_khoa()
    d["khoa_bam"] = ""
    assert "TH13" in ma_loi(kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h)))


def test_dang_co_khoa_bam_la_canh_bao():
    kq = kiem_dang(bo(khoa_bam="abc"))
    assert kq["hop_le"] and any(c["ma_kiem"] == "TH13" for c in kq["canh_bao"])


# ------------------------------------------------------------------ TH14 Dự án H

def test_dot_bien_trung_du_an_h(nguon_h):
    d = bo_khoa()
    ca(d, "bay")["mo_ta"] += (" Khu đất phía bắc sông đã có quyết định thu hồi đất nhưng phương án bồi thường tái "
                              "định cư vẫn còn đang chờ.")
    d["khoa_bam"] = kth.tinh_khoa_bam(d)
    kq = kth.kiem_bo(d, "khoa", tra_gia, str(nguon_h))
    assert ma_loi(kq) == {"TH14"}
    assert any(".mo_ta" in l["vi_tri"] for l in kq["loi"])


def test_dot_bien_du_an_h_khong_doc_duoc_o_khoa_la_loi(tmp_path):
    kq = kth.kiem_bo(bo_khoa(), "khoa", tra_gia, str(tmp_path / "khong-co.md"))
    assert ma_loi(kq) == {"TH14"} and not kq["hop_le"]


def test_dang_khong_doc_du_an_h(tmp_path):
    """Ở chế độ dạng không đối chiếu Dự án H (K7 quét cây lo phần đó) — đường dẫn hỏng không làm lỗi."""
    assert kth.kiem_bo(BO_MAU, "dang", tra_gia, str(tmp_path / "khong-co.md"))["hop_le"]


# ------------------------------------------------------------------ dòng lệnh: mã thoát 0 / 1 / 2

def chay(*ts: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.setdefault("THU_VIEN_VBPL", r"D:\CLAUDE\van-ban-phap-luat")
    return subprocess.run([sys.executable, str(ROOT / "scripts/kiem_tinh_huong.py"), *ts], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=600, check=False, env=env)


def test_dong_lenh_bo_mau_ma_0():
    r = chay(str(TEP_MAU), "--dang")
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    kq = json.loads(r.stdout)
    assert kq["hop_le"] is True and kq["che_do"] == "dang"
    r2 = chay(str(TEP_MAU))  # mặc định là --dang
    assert r2.returncode == 0, r2.stdout[-800:] + r2.stderr[-400:]


def test_dot_bien_dong_lenh_co_loi_ma_1(tmp_path):
    d = bo()
    ca(d, "bay")["loai_ca"] = "thuong"
    p = tmp_path / "bo.yaml"
    p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    r = chay(str(p), "--dang")
    assert r.returncode == 1 and "TH9" in {l["ma_kiem"] for l in json.loads(r.stdout)["loi"]}


def test_dong_lenh_khoa_hop_le_ma_0_va_khoa_lech_ma_1(tmp_path, nguon_h):
    p = tmp_path / "bo-khoa.yaml"
    d = bo_khoa()
    p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    r = chay(str(p), "--khoa", "--du-an-h", str(nguon_h))
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    d["tinh_huong"][0]["cau_hoi"] = "Câu hỏi đã bị đổi sau khi khóa?"
    p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    r = chay(str(p), "--khoa", "--du-an-h", str(nguon_h))
    assert r.returncode == 1 and "TH13" in {l["ma_kiem"] for l in json.loads(r.stdout)["loi"]}


def test_dot_bien_dong_lenh_tep_hong_ma_2(tmp_path):
    p = tmp_path / "hong.yaml"
    p.write_text("tinh_huong: [1, 2\n", encoding="utf-8")
    assert chay(str(p), "--dang").returncode == 2
    p2 = tmp_path / "danh-sach.yaml"
    p2.write_text("- a\n- b\n", encoding="utf-8")
    assert chay(str(p2), "--dang").returncode == 2
    assert chay(str(tmp_path / "khong-co.yaml"), "--dang").returncode == 2
    assert chay().returncode == 2
    assert chay(str(TEP_MAU), "--dang", "--khoa").returncode == 2
