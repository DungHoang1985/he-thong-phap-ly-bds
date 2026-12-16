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


def test_tep_bat_lay_ra_van_la_crlf(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitattributes").write_bytes(THUOC_TINH)
    assert b"eol: crlf" in _git(tmp_path, "check-attr", "eol", "--", "scripts/chay-cong.bat")
    assert b"eol: crlf" in _git(tmp_path, "check-attr", "eol", "--", "khac.bat")
    assert b"eol: lf" in _git(tmp_path, "check-attr", "eol", "--", "QUY-TAC.md")
