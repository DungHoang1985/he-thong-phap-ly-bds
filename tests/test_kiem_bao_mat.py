"""
tests/test_kiem_bao_mat.py — kiểm thử đột biến cho scripts/kiem_bao_mat.py (GĐ2a, K7, bước L2).

Chép mã chạy và cấu hình sang thư mục tạm, cấy từng loại vi phạm và đòi máy kiểm bắt đúng quy tắc;
mã hiện tại phải 0 vi phạm. Mọi khóa, từ cấm, số liệu dưới đây là giả định, viết cho kiểm thử.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kbm = __import__("kiem_bao_mat")

# Chuỗi giả: ghép lúc chạy để chính tệp kiểm thử này không mang mẫu khóa nguyên vẹn.
KHOA_GOOGLE = "AI" + "za" + "Sy" + "A" * 33
KHOA_OPENROUTER = "sk-" + "or-v1-" + "0123456789abcdef" * 4
TU_CAM = ["Công ty Cổ phần Ánh Dương " + "Giả Định", "Dự án Khu Đô Thị Sao Mai " + "Giả Định"]
DT = "09" + "12345678"
CCCD = "0012" + "03004567"
EMAIL = "nguyen.van.a" + "@" + "congtygia.vn"


def _quet(goc, **kw):
    bc = kbm.quet(goc, kw.get("them"), kw.get("tu_cam"), kw.get("vung"))
    return bc, sorted({v["quy_tac"] for v in bc["vi_pham"]})


@pytest.fixture()
def cay(tmp_path):
    goc = tmp_path / "ma-nguon"
    for ten in ("scripts", "docs/js", "docs/css", "docs/assets", "data/config"):
        shutil.copytree(ROOT / ten, goc / ten, ignore=shutil.ignore_patterns("__pycache__", "search_index.js"))
    shutil.copy2(ROOT / "mkdocs.yml", goc / "mkdocs.yml")
    (goc / "tests").mkdir()
    (goc / "kiem-tay").mkdir()
    ds = tmp_path / "vung-that" / "tu-cam.txt"
    ds.parent.mkdir()
    ds.write_text("# danh sách giả định cho kiểm thử\n" + "\n".join(TU_CAM) + "\n", encoding="utf-8")
    return {"goc": goc, "tu_cam": ds, "tmp": tmp_path}


def _them(p: Path, dong: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    cu = p.read_text(encoding="utf-8") if p.exists() else ""
    p.write_text(cu + "\n" + dong + "\n", encoding="utf-8")


def test_ma_hien_tai_khong_vi_pham(cay):
    bc, qt = _quet(cay["goc"], tu_cam=cay["tu_cam"], vung=[cay["goc"].parent / "khong-lien-quan"])
    assert qt == [], bc["vi_pham"]
    assert bc["tu_cam_da_nap"] is True and bc["so_tu_cam"] == 2


def test_toan_bo_ma_nguon_that_khong_vi_pham(tmp_path):
    ds = tmp_path / "tu-cam.txt"
    ds.write_text("\n".join(TU_CAM), encoding="utf-8")
    bc, qt = _quet(ROOT, tu_cam=ds)
    assert qt == [], bc["vi_pham"][:10]


@pytest.mark.parametrize("tep,dong,quy_tac", [
    ("scripts/x.py", f"KEY = '{KHOA_GOOGLE}'", "B1-khoa-google"),
    ("tests/y.py", f"k = '{KHOA_OPENROUTER}'", "B1-khoa-openrouter"),
    ("docs/luat-dau-tu/a.md", f"khóa {KHOA_GOOGLE}", "B1-khoa-google"),
    ("kiem-tay/k.md", "-----BEGIN " + "PRIVATE KEY-----", "B1-khoa-rieng"),
    ("data/config/c.json", '{"pass' + 'word": "matkhau-gia-123"}', "B1-mat-khau-ghi-thang"),
])
def test_dot_bien_khoa_bi_mat(cay, tep, dong, quy_tac):
    _them(cay["goc"] / tep, dong)
    _, qt = _quet(cay["goc"])
    assert quy_tac in qt


def test_bao_cao_che_khoa(cay, tmp_path):
    _them(cay["goc"] / "scripts" / "x.py", f"KEY = '{KHOA_GOOGLE}'")
    bc, _ = _quet(cay["goc"])
    assert KHOA_GOOGLE not in json.dumps(bc, ensure_ascii=False)


@pytest.mark.parametrize("tep,dong,quy_tac", [
    ("docs/js/legal_nav.js", "const U = 'https://may-chu-la.example.org/thu';", "B2-may-chu-ngoai"),
    ("docs/js/legal_nav.js", "const U = 'https://openrouter.ai/x';", "B2-may-chu-ngoai"),
    ("docs/js/legal_search.js", "fetch('/x');", "B2-api-mang-js"),
    ("docs/js/legal_nav.js", "navigator.sendBeacon('/x', 'y');", "B2-api-mang-js"),
    ("scripts/build_all.py", "import requests", "B2-thu-vien-mang-py"),
    ("scripts/ingest.py", "from urllib.request import urlopen", "B2-thu-vien-mang-py"),
    ("docs/css/legal.css", "@import url('https://fonts.example.net/a.css');", "B2-may-chu-ngoai"),
    ("mkdocs.yml", "extra_javascript_ngoai: https://cdn.example.com/x.js", "B2-may-chu-ngoai"),
])
def test_dot_bien_mang_ngoai(cay, tep, dong, quy_tac):
    _them(cay["goc"] / tep, dong)
    _, qt = _quet(cay["goc"])
    assert quy_tac in qt


def test_mang_ngoai_chi_xet_ma_chay(cay):
    """Địa chỉ ngoài trong kiểm thử hay tài liệu không phải mã chạy: không tính B2."""
    _them(cay["goc"] / "tests" / "t.py", "U = 'https://may-chu-la.example.org/'")
    _them(cay["goc"] / "kiem-tay" / "ghi-chu.md", "xem https://may-chu-la.example.org/")
    _, qt = _quet(cay["goc"])
    assert qt == []


@pytest.mark.parametrize("dong", [
    TU_CAM[0],
    kbm.bo_dau(TU_CAM[0]).upper(),
    "khách: " + kbm.bo_dau(TU_CAM[0]).replace(" ", "  ") + ".",
    TU_CAM[1].lower(),
])
def test_dot_bien_tu_cam_khong_phan_biet_hoa_thuong_va_dau(cay, dong):
    _them(cay["goc"] / "kiem-tay" / "k.json", json.dumps({"ghi_chu": dong}, ensure_ascii=False))
    bc, qt = _quet(cay["goc"], tu_cam=cay["tu_cam"])
    assert "B3-tu-cam" in qt
    assert all(t not in json.dumps(bc, ensure_ascii=False) for t in TU_CAM)


def test_tu_cam_khong_bat_chuoi_con_cua_tu_khac(cay):
    ds = cay["tmp"] / "vung-that" / "ngan.txt"
    ds.write_text("Sao Mai\n", encoding="utf-8")
    _them(cay["goc"] / "kiem-tay" / "k.md", "saomaiz là từ khác")
    _, qt = _quet(cay["goc"], tu_cam=ds)
    assert "B3-tu-cam" not in qt


def test_tu_cam_quet_ca_thu_muc_them(cay):
    them = cay["tmp"] / "du-an-gia-dinh"
    _them(them / "ghi-chu.md", TU_CAM[1])
    _, qt = _quet(cay["goc"], them=[them], tu_cam=cay["tu_cam"])
    assert "B3-tu-cam" in qt


def test_dot_bien_danh_sach_tu_cam_nam_trong_vung_quet(cay):
    trong = cay["goc"] / "data" / "tu-cam.txt"
    shutil.copy2(cay["tu_cam"], trong)
    _, qt = _quet(cay["goc"], tu_cam=trong)
    assert "B3-vi-tri-danh-sach" in qt


def test_dot_bien_danh_sach_tu_cam_nam_trong_project(cay):
    _, qt = _quet(cay["goc"], tu_cam=cay["tu_cam"], vung=[cay["tmp"]])
    assert "B3-vi-tri-danh-sach" in qt


@pytest.mark.parametrize("dong,quy_tac", [
    ("liên hệ " + EMAIL, "B4-email"),
    ("điện thoại " + DT, "B4-dien-thoai"),
    ("điện thoại +84" + DT[1:], "B4-dien-thoai"),
    ("CCCD " + CCCD, "B4-cccd"),
])
def test_dot_bien_du_lieu_ca_nhan(cay, dong, quy_tac):
    _them(cay["goc"] / "tests" / "du-lieu.md", dong)
    _, qt = _quet(cay["goc"])
    assert quy_tac in qt


@pytest.mark.parametrize("dong", [
    "kiem-thu@example.invalid",
    "sha256 a0912345678b0012030045670f",
    "giá trị 0.912345678",
    "mã nút TT55-2026-BTC::D5::K3 trang 0912345678.5",
])
def test_du_lieu_ca_nhan_khong_bat_nham(cay, dong):
    _them(cay["goc"] / "tests" / "du-lieu.md", dong)
    _, qt = _quet(cay["goc"])
    assert qt == []


def test_so_trong_van_ban_luat_da_dung_khong_tinh_b4(cay):
    _them(cay["goc"] / "docs" / "luat-dau-tu" / "nd96.md", "số " + DT + " trong văn bản luật")
    _them(cay["goc"] / "data" / "documents" / "x.json", '{"t": "' + CCCD + '"}')
    _, qt = _quet(cay["goc"])
    assert qt == []


@pytest.mark.parametrize("tu,thanh", [
    ("const CANH_BAO_DU_AN =", "const CANH_BAO_KHAC ="),
    ("Không nhập thông tin dự án", "Không nhập thông tin"),
    ("[header, els.warning, els.messages", "[header, els.messages"),
])
def test_dot_bien_bo_canh_bao_qd_ht_04(cay, tu, thanh):
    p = cay["goc"] / "docs" / "js" / "legal_ai.js"
    s = p.read_text(encoding="utf-8")
    assert s.count(tu) >= 1
    p.write_text(s.replace(tu, thanh), encoding="utf-8")
    _, qt = _quet(cay["goc"])
    assert "B5-canh-bao-qd-ht-04" in qt


def test_dong_lenh_mac_dinh_cam_danh_sach_trong_project(cay):
    """Mặc định: danh sách từ cấm không được nằm trong thư mục Project (thư mục cha của mã nguồn)."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "kiem_bao_mat.py"), "--goc", str(cay["goc"]),
                        "--tu-cam", str(cay["tu_cam"])], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "B3-vi-tri-danh-sach" in r.stdout


def test_dong_lenh_ma_thoat(cay):
    lenh = [sys.executable, str(ROOT / "scripts" / "kiem_bao_mat.py"), "--goc", str(cay["goc"]),
            "--vung-cam", str(cay["goc"])]
    ok = subprocess.run(lenh + ["--tu-cam", str(cay["tu_cam"])], capture_output=True, text=True, encoding="utf-8")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    thieu = subprocess.run(lenh + ["--tu-cam", str(cay["tmp"] / "khong-co.txt")],
                           capture_output=True, text=True, encoding="utf-8")
    assert thieu.returncode == 2
    _them(cay["goc"] / "scripts" / "x.py", f"KEY = '{KHOA_GOOGLE}'")
    hong = subprocess.run(lenh, capture_output=True, text=True, encoding="utf-8")
    assert hong.returncode == 1
    assert KHOA_GOOGLE not in hong.stdout
