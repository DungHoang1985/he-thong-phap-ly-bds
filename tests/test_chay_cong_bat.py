"""tests/test_chay_cong_bat.py
Lỗi S9 của rà soát kiến trúc 12/11/2026 ở tệp cổng `..\\chay-cong.bat` (nằm cạnh thư mục mã nguồn, ngoài Git):
  - đặt lại `ma-nguon\\` theo bundle (`git reset --hard`) mà không kiểm còn thay đổi chưa lưu Git → có thể mất việc;
  - mỗi lần chạy thêm một dòng `safe.directory "*"` vào cấu hình Git TOÀN MÁY;
  - không trả mã thoát của máy kiểm cổng.

Kiểm bằng cách chạy bản sao của tệp cổng trong một cây thư mục tạm (kho Git nhỏ + bundle), với cấu hình Git toàn máy
trỏ sang tệp tạm (GIT_CONFIG_GLOBAL) để phép thử không đụng cấu hình thật. Biến CHAY_CONG_CHI_DAT_LAI=1 làm tệp cổng
dừng ngay sau bước đặt lại cây (không tạo môi trường Python, không dựng, không chạy cổng).
Tệp cổng là .bat nên kiểm thử này chỉ có nghĩa trên Windows — cổng luôn được chạy bằng chính tệp đó.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEP_CONG = ROOT.parent / "chay-cong.bat"


def git(kho: Path, *tham_so: str, env: dict | None = None) -> str:
    r = subprocess.run(["git", "-c", "user.name=Thu", "-c", "user.email=thu@example.invalid", *tham_so], cwd=kho,
                       capture_output=True, text=True, encoding="utf-8", env=env, check=False)
    assert r.returncode == 0, f"git {' '.join(tham_so)}: {r.stderr}"
    return r.stdout.strip()


@pytest.fixture()
def cay(tmp_path: Path):
    """<tmp>/chay-cong.bat, <tmp>/ma-nguon (kho Git có 1 lần lưu), <tmp>/00-ban-giao/ma-nguon-git.bundle khớp HEAD."""
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    assert TEP_CONG.is_file(), f"không thấy tệp cổng {TEP_CONG}"
    shutil.copy2(TEP_CONG, tmp_path / "chay-cong.bat")
    kho = tmp_path / "ma-nguon"
    kho.mkdir()
    (tmp_path / "00-ban-giao").mkdir()
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig-toan-may"), "GIT_CONFIG_NOSYSTEM": "1",
           "CHAY_CONG_CHI_DAT_LAI": "1"}
    env.pop("GIT_DIR", None)
    git(kho, "init", "-q", "-b", "main", env=env)
    git(kho, "config", "core.autocrlf", "false", env=env)
    (kho / "tep.txt").write_bytes(b"ban da luu\n")
    (kho / ".gitignore").write_bytes(b".venv/\n")
    git(kho, "add", "-A", env=env)
    git(kho, "commit", "-q", "-m", "lan luu 1", env=env)
    tao_bundle(kho, env)
    return {"goc": tmp_path, "kho": kho, "env": env, "toan_may": tmp_path / "gitconfig-toan-may"}


def tao_bundle(kho: Path, env: dict) -> None:
    git(kho, "bundle", "create", str(kho.parent / "00-ban-giao" / "ma-nguon-git.bundle"), "HEAD", "main", env=env)


def chay(cay: dict, **them_env: str) -> subprocess.CompletedProcess:
    env = {**cay["env"], **them_env}
    return subprocess.run(["cmd", "/c", str(cay["goc"] / "chay-cong.bat"), "thu", "tu-dong", "2b"], cwd=cay["goc"],
                          env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                          check=False)


def khong_ghi_cau_hinh_toan_may(cay: dict) -> bool:
    p = cay["toan_may"]
    return not p.exists() or "safe" not in p.read_text(encoding="utf-8", errors="replace")


# ------------------------------------------------------------------ nội dung tệp cổng

def test_tep_cong_khong_ghi_cau_hinh_git_toan_may_va_tra_ma_thoat():
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    goc = TEP_CONG.read_bytes()
    chu = goc.decode("ascii")  # tệp .bat chỉ dùng chữ không dấu
    assert "--global" not in chu, "tệp cổng không được ghi cấu hình Git toàn máy"
    assert goc.count(b"\n") == goc.count(b"\r\n") > 100, "tệp .bat phải xuống dòng kiểu Windows (CRLF) ở mọi dòng"
    dong = [d.strip() for d in chu.splitlines()]
    dat_lai = dong.index("git reset -q --hard FETCH_HEAD")
    truoc = dong[:dat_lai]
    assert any("git status --porcelain" in d for d in truoc), "phải kiểm thay đổi chưa lưu trước khi đặt lại"
    assert "git merge-base --is-ancestor HEAD FETCH_HEAD" in truoc, "phải kiểm HEAD đã nằm trong bundle trước khi đặt lại"
    assert dong.count("git reset -q --hard FETCH_HEAD") == 1
    may_kiem = next(i for i, d in enumerate(dong) if d.startswith(".venv\\Scripts\\python scripts\\kiem_cong.py"))
    assert dong[may_kiem + 1] == 'set "MA_THOAT=%errorlevel%"', "phải giữ mã thoát của kiem_cong.py ngay sau khi chạy"
    assert dong[-1] == "exit /b %MA_THOAT%"


# ------------------------------------------------------------------ hành vi: không làm mất việc đang làm

def test_dot_bien_con_thay_doi_chua_luu_thi_dung_khong_dat_lai(cay):
    (cay["kho"] / "tep.txt").write_bytes(b"dang sua do, chua luu Git\n")
    r = chay(cay)
    assert (cay["kho"] / "tep.txt").read_bytes() == b"dang sua do, chua luu Git\n", "thay đổi chưa lưu bị đặt lại mất"
    assert r.returncode != 0, r.stdout[-800:]
    assert "[DUNG]" in r.stdout and "chua luu Git" in r.stdout and "tep.txt" in r.stdout, r.stdout[-800:]
    assert khong_ghi_cau_hinh_toan_may(cay)


def test_dot_bien_tep_moi_chua_dua_vao_git_thi_dung(cay):
    (cay["kho"] / "tep-moi.py").write_bytes(b"x = 1\n")
    r = chay(cay)
    assert r.returncode != 0 and "[DUNG]" in r.stdout and "tep-moi.py" in r.stdout, r.stdout[-800:]
    assert (cay["kho"] / "tep-moi.py").exists()


def test_dot_bien_da_luu_git_nhung_chua_tao_lai_bundle_thi_dung(cay):
    (cay["kho"] / "tep.txt").write_bytes(b"lan luu 2\n")
    git(cay["kho"], "commit", "-q", "-am", "lan luu 2", env=cay["env"])
    dau = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    r = chay(cay)
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == dau, "lần lưu chưa vào bundle bị đặt lại mất"
    assert (cay["kho"] / "tep.txt").read_bytes() == b"lan luu 2\n"
    assert r.returncode != 0, r.stdout[-800:]
    assert "[DUNG]" in r.stdout and "chua nam trong" in r.stdout and "bundle" in r.stdout, r.stdout[-800:]


def test_cay_sach_va_khop_bundle_thi_dat_lai_va_thoat_0(cay):
    dau = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    r = chay(cay)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    assert "[DUNG]" not in r.stdout and "[LOI]" not in r.stdout
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == dau
    assert git(cay["kho"], "status", "--porcelain", env=cay["env"]) == ""
    assert khong_ghi_cau_hinh_toan_may(cay), "tệp cổng đã ghi safe.directory vào cấu hình Git toàn máy"
    assert not (cay["kho"] / ".venv").exists(), "CHAY_CONG_CHI_DAT_LAI phải dừng trước bước tạo môi trường"


def test_bundle_moi_hon_cay_sach_thi_dat_cay_len_ban_trong_bundle(cay):
    cu = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    (cay["kho"] / "tep.txt").write_bytes(b"lan luu 2\n")
    git(cay["kho"], "commit", "-q", "-am", "lan luu 2", env=cay["env"])
    moi = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    tao_bundle(cay["kho"], cay["env"])
    git(cay["kho"], "reset", "-q", "--hard", cu, env=cay["env"])  # cây đang ở bản cũ hơn bundle, không có gì chưa lưu
    r = chay(cay)
    assert r.returncode == 0, r.stdout[-800:]
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == moi
    assert (cay["kho"] / "tep.txt").read_bytes() == b"lan luu 2\n"


def test_thu_muc_chua_co_kho_git_thi_lay_tu_bundle(cay):
    moi = cay["goc"] / "may-khac"
    (moi / "ma-nguon").mkdir(parents=True)
    shutil.copy2(cay["goc"] / "chay-cong.bat", moi / "chay-cong.bat")
    shutil.copytree(cay["goc"] / "00-ban-giao", moi / "00-ban-giao")
    r = chay({**cay, "goc": moi})
    assert r.returncode == 0, r.stdout[-800:]
    assert (moi / "ma-nguon" / "tep.txt").read_bytes() == b"ban da luu\n"


def test_thieu_bundle_thi_bao_loi_va_ma_thoat_khac_0(cay):
    shutil.move(str(cay["goc"] / "00-ban-giao" / "ma-nguon-git.bundle"), str(cay["goc"] / "cat-di.bundle"))
    r = chay(cay)
    assert r.returncode != 0 and "[LOI]" in r.stdout and "bundle" in r.stdout, r.stdout[-600:]
    assert (cay["kho"] / "tep.txt").read_bytes() == b"ban da luu\n"
