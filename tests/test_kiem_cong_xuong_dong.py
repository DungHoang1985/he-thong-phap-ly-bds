"""tests/test_kiem_cong_xuong_dong.py — C12 của cổng nhanh: tệp đã sửa giữ kiểu xuống dòng của bản trong Git (D8 phần B).

Lỗi lặp 08/12 và 15/12/2026: Python trên Windows ghi lại tệp bằng CRLF, diff thành cả tệp. Mọi ca chạy trên kho Git tạm,
cả khi chưa có và khi đã có `.gitattributes` của D8 phần A (`* text=auto eol=lf`).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kc = __import__("kiem_cong")

LF = b"mot\nhai\nba\n"
CRLF = LF.replace(b"\n", b"\r\n")
CHI_BAT = b"*.bat text eol=crlf\n"
PHAN_A = b"* text=auto eol=lf\n*.bat text eol=crlf\n"


def _git(goc: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=goc, check=True, capture_output=True)


def _kho(goc: Path, thuoc_tinh: bytes, tep: dict[str, bytes]) -> Path:
    """Kho tạm có sẵn `tep` trong Git đúng từng byte; `.gitattributes` thêm ở lần lưu sau, như D8 phần A trên kho thật."""
    _git(goc, "init", "-q")
    for k, v in (("core.autocrlf", "false"), ("core.safecrlf", "false"),
                 ("user.name", "kiem-thu"), ("user.email", "kiem-thu"), ("commit.gpgsign", "false")):
        _git(goc, "config", k, v)
    for ten, b in tep.items():
        (goc / ten).write_bytes(b)
    _git(goc, "add", "-A")
    _git(goc, "commit", "-qm", "tep")
    (goc / ".gitattributes").write_bytes(thuoc_tinh)
    _git(goc, "add", ".gitattributes")
    _git(goc, "commit", "-qm", "thuoc tinh")
    return goc


def test_dot_bien_ghi_crlf_vao_tep_lf_la_khong_dat(tmp_path):
    goc = _kho(tmp_path, CHI_BAT, {"QUY-TAC.md": LF})
    (goc / "QUY-TAC.md").write_bytes(CRLF + b"them\r\n")
    r = kc.kiem_xuong_dong(goc)
    assert r["ket_qua"] == kc.KHONG_DAT
    assert r["bang_chung"]["tep_lech"] == [{"tep": "QUY-TAC.md", "trong_git": "LF", "tren_dia": "CRLF", "eol": "unspecified"}]
    assert "QUY-TAC.md" in r["bang_chung"]["ly_do"]


@pytest.mark.parametrize("thuoc_tinh", [CHI_BAT, PHAN_A], ids=["chua-co-phan-a", "co-phan-a"])
def test_dot_bien_ghi_lf_vao_tep_luu_crlf_la_khong_dat(tmp_path, thuoc_tinh):
    goc = _kho(tmp_path, thuoc_tinh, {"registry.json": CRLF})
    (goc / "registry.json").write_bytes(LF)
    r = kc.kiem_xuong_dong(goc)
    assert r["ket_qua"] == kc.KHONG_DAT
    assert [x["tep"] for x in r["bang_chung"]["tep_lech"]] == ["registry.json"]


def test_dot_bien_tron_hai_kieu_la_khong_dat(tmp_path):
    goc = _kho(tmp_path, CHI_BAT, {"a.py": LF})
    (goc / "a.py").write_bytes(LF + b"them\r\n")
    assert kc.kiem_xuong_dong(goc)["bang_chung"]["tep_lech"][0]["tren_dia"] == "trộn"


def test_dot_bien_da_dua_vao_vung_cho_luu_van_bi_bat(tmp_path):
    goc = _kho(tmp_path, CHI_BAT, {"a.py": LF})
    (goc / "a.py").write_bytes(CRLF)
    _git(goc, "add", "a.py")
    assert kc.kiem_xuong_dong(goc)["ket_qua"] == kc.KHONG_DAT


def test_liet_ke_moi_tep_lech_ke_ca_ten_co_dau(tmp_path):
    goc = _kho(tmp_path, CHI_BAT, {"a.py": LF, "tệp hai.md": LF, "c.py": LF})
    (goc / "a.py").write_bytes(CRLF)
    (goc / "tệp hai.md").write_bytes(CRLF)
    (goc / "c.py").write_bytes(LF + b"them\n")
    r = kc.kiem_xuong_dong(goc)
    assert sorted(x["tep"] for x in r["bang_chung"]["tep_lech"]) == sorted(["a.py", "tệp hai.md"])


@pytest.mark.parametrize("cu, moi", [(LF, LF + b"them\n"), (CRLF, CRLF + b"them\r\n")], ids=["lf", "crlf"])
def test_sua_noi_dung_giu_kieu_thi_dat(tmp_path, cu, moi):
    goc = _kho(tmp_path, CHI_BAT, {"a.txt": cu})
    (goc / "a.txt").write_bytes(moi)
    assert kc.kiem_xuong_dong(goc)["ket_qua"] == kc.DAT


@pytest.mark.parametrize("thuoc_tinh, ten", [(CHI_BAT, "chay.bat"), (PHAN_A, "QUY-TAC.md")], ids=["bat", "phan-a"])
def test_tep_co_eol_luu_lf_thi_mien(tmp_path, thuoc_tinh, ten):
    goc = _kho(tmp_path, thuoc_tinh, {ten: LF})
    (goc / ten).write_bytes(CRLF + b"them\r\n")
    r = kc.kiem_xuong_dong(goc)
    assert r["ket_qua"] == kc.DAT
    assert [x["tep"] for x in r["bang_chung"]["tep_mien_theo_eol"]] == [ten]


def test_tep_moi_tep_xoa_tep_nhi_phan_khong_xet(tmp_path):
    goc = _kho(tmp_path, CHI_BAT, {"xoa.py": LF, "anh.bin": b"\0" + LF})
    (goc / "xoa.py").unlink()
    (goc / "moi.py").write_bytes(CRLF)
    (goc / "anh.bin").write_bytes(b"\0" + CRLF)
    assert kc.kiem_xuong_dong(goc)["ket_qua"] == kc.DAT


def test_c12_khong_dat_lam_cong_nhanh_khong_dat():
    tc = [kc.tieu_chi("C1", "", "", kc.DAT, {}), kc.tieu_chi("C12", "", "", kc.KHONG_DAT, {})]
    assert kc.tong_hop(tc, "2b", True)["ma_thoat"] == 1
