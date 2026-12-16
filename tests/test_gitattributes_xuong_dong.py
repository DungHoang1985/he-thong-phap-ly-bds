"""tests/test_gitattributes_xuong_dong.py — D8 (16/12/2026): `.gitattributes` chặn CRLF lọt vào tệp lưu LF khi lưu Git.

Chạy Git trong kho tạm với đúng `.gitattributes` của repo, `core.autocrlf=false` như máy dựng và Actions.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
THUOC_TINH = (ROOT / ".gitattributes").read_bytes()


def _git(kho: Path, *args: str) -> bytes:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=kho, env=env, check=True, capture_output=True, timeout=60).stdout


def _luu_roi_ghi_crlf(kho: Path, ten: str, thuoc_tinh: bytes | None) -> bytes:
    """Lưu một tệp LF 200 dòng, ghi lại nó bằng CRLF kèm 1 dòng mới, `git add`, trả về bản Git sẽ lưu."""
    _git(kho, "init", "-q")
    if thuoc_tinh is not None:
        (kho / ".gitattributes").write_bytes(thuoc_tinh)
    dong = [f"dong {i}" for i in range(200)]
    (kho / ten).write_bytes(("\n".join(dong) + "\n").encode())
    _git(kho, "add", "-A")
    _git(kho, "commit", "-q", "-m", "goc")
    (kho / ten).write_bytes(("\r\n".join(dong + ["dong moi"]) + "\r\n").encode())
    _git(kho, "add", "-A")
    return _git(kho, "diff", "--cached", "--numstat", "--", ten)


@pytest.mark.parametrize("ten", ["QUY-TAC.md", "cong_cu.py"])
def test_ghi_crlf_vao_tep_lf_chi_ra_mot_dong_khac(tmp_path, ten):
    assert _luu_roi_ghi_crlf(tmp_path, ten, THUOC_TINH).split()[:2] == [b"1", b"0"]


def test_dot_bien_khong_co_gitattributes_thi_diff_ca_tep(tmp_path):
    assert _luu_roi_ghi_crlf(tmp_path, "QUY-TAC.md", None).split()[:2] == [b"201", b"200"]


def _lay_ra_tu_ban_clone(tmp: Path, ten: str, thuoc_tinh: bytes) -> bytes:
    """Lưu một tệp LF vào kho gốc, clone sang thư mục mới, trả về byte của tệp trên đĩa bản clone."""
    goc, ban = tmp / "goc", tmp / "ban"
    (goc / ten).parent.mkdir(parents=True)
    _git(goc, "init", "-q")
    (goc / ".gitattributes").write_bytes(thuoc_tinh)
    (goc / ten).write_bytes(b"@echo off\necho mot\necho hai\n")
    _git(goc, "add", "-A")
    _git(goc, "commit", "-q", "-m", "goc")
    assert _git(goc, "cat-file", "blob", f"HEAD:{ten}") == b"@echo off\necho mot\necho hai\n"
    _git(tmp, "clone", "-q", "--no-local", str(goc), str(ban))
    return (ban / ten).read_bytes()


def _kiem_lay_ra_la_crlf(tmp: Path, ten: str, thuoc_tinh: bytes) -> None:
    ra = _lay_ra_tu_ban_clone(tmp, ten, thuoc_tinh)
    assert ra == b"@echo off\r\necho mot\r\necho hai\r\n", f"{ten} lay ra khong phai CRLF: {ra!r}"


@pytest.mark.parametrize("ten", ["scripts/chay-cong.bat", "scripts/chay-cong-goi.bat", "khac.bat"])
def test_tep_bat_lay_ra_van_la_crlf(tmp_path, ten):
    _kiem_lay_ra_la_crlf(tmp_path, ten, THUOC_TINH)


def test_dot_bien_bo_luat_bat_thi_phep_kiem_crlf_truot(tmp_path):
    khong_luat_bat = b"".join(d for d in THUOC_TINH.splitlines(keepends=True) if b".bat" not in d)
    assert khong_luat_bat != THUOC_TINH
    with pytest.raises(AssertionError, match="khac.bat lay ra khong phai CRLF"):
        _kiem_lay_ra_la_crlf(tmp_path, "khac.bat", khong_luat_bat)
