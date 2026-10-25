"""tests/test_browser_helper_du_phong.py
browser_helper: a launcher that exits with code 0 (Edge hand-off on Windows) or fails
must not stop the browser tests while another installed browser works.
"""

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import browser_helper as bh


def _fake_launcher(tmp_path, exit_code: int) -> str:
    """An executable that exits at once with `exit_code`, like a browser launcher handing off."""
    if sys.platform == "win32":
        path = tmp_path / f"fake_browser_{exit_code}.cmd"
        path.write_text(f"@exit /b {exit_code}\r\n", encoding="ascii")
    else:
        path = tmp_path / f"fake_browser_{exit_code}.sh"
        path.write_text(f"#!/bin/sh\nexit {exit_code}\n", encoding="ascii")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def _handoff_launcher(tmp_path, real: str) -> str:
    """Starts the real browser as a detached process and exits 0 at once (what Edge does on Windows)."""
    if sys.platform == "win32":
        path = tmp_path / "handoff_browser.cmd"
        path.write_text(f'@start "" "{real}" %*\r\n@exit /b 0\r\n', encoding="utf-8")
    else:
        path = tmp_path / "handoff_browser.sh"
        path.write_text(f'#!/bin/sh\n"{real}" "$@" >/dev/null 2>&1 &\nexit 0\n', encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def _profile_processes(marker: str) -> int:
    if sys.platform == "win32":
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "(" + bh.windows_profile_query(marker) + " | Measure-Object).Count"],
                             capture_output=True, text=True).stdout.strip()
        return int(out or 0)
    out = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True).stdout.split()
    return len(out)


@pytest.fixture
def reset_choice(monkeypatch):
    monkeypatch.setattr(bh, "_WORKING", None)
    monkeypatch.setattr(bh, "HANDOFF_GRACE", 1.0)
    monkeypatch.delenv(bh.ENV_VAR, raising=False)
    yield


def test_launcher_exit_0_falls_back_to_next_browser(tmp_path, monkeypatch, reset_choice):
    real = bh.require_browser()
    fake0 = _fake_launcher(tmp_path, 0)
    fake3 = _fake_launcher(tmp_path, 3)
    monkeypatch.setattr(bh, "browser_candidates", lambda: [fake0, fake3, real])
    proc = bh.BrowserProcess(bh.site_page_url("ND96-2026-CP"), startup_timeout=20.0)
    try:
        assert proc.executable == real
        assert bh._WORKING is not None and bh._WORKING[0] == real
        assert proc.page["url"].startswith("file:")
    finally:
        proc.close()
    assert not os.path.exists(proc.user_data_dir)


def test_launcher_handing_off_with_exit_0_is_accepted_and_cleaned_up(tmp_path, monkeypatch, reset_choice):
    real = bh.require_browser()
    if sys.platform != "win32" and not shutil.which("pgrep"):
        raise AssertionError("pgrep is needed to check that the relaunched browser was ended")
    monkeypatch.setattr(bh, "HANDOFF_GRACE", 15.0)
    launcher = _handoff_launcher(tmp_path, real)
    monkeypatch.setattr(bh, "browser_candidates", lambda: [launcher])
    proc = bh.BrowserProcess(bh.site_page_url("ND96-2026-CP"), startup_timeout=20.0)
    marker = Path(proc.user_data_dir).name
    try:
        assert proc.executable == launcher
        assert proc._attempt.handed_off is True
        assert _profile_processes(marker) > 0
    finally:
        proc.close()
    assert _profile_processes(marker) == 0


def test_no_working_browser_reports_every_attempt(tmp_path, monkeypatch, reset_choice):
    bh.require_browser()
    fake0 = _fake_launcher(tmp_path, 0)
    monkeypatch.setattr(bh, "browser_candidates", lambda: [fake0])
    with pytest.raises(RuntimeError) as info:
        bh.BrowserProcess(bh.site_page_url("ND96-2026-CP"), startup_timeout=5.0)
    message = str(info.value)
    assert message.count(fake0) == len(bh.HEADLESS_VARIANTS)
    assert "exited with code 0" in message


def test_windows_giu_quyen_khong_tu_ha():
    """Windows: Chromium chạy quyền quản trị tự khởi động lại và thoát (L5 lần 6) → luôn có --do-not-de-elevate."""
    assert "--do-not-de-elevate" in bh.extra_flags("win32")
    assert "--do-not-de-elevate" not in bh.extra_flags("linux")


def test_windows_truy_van_tien_trinh_loai_chinh_no():
    """PowerShell đếm/dừng tiến trình theo hồ sơ phải loại chính nó (L5 lần 7: đếm không về 0 trên máy anh)."""
    q = bh.windows_profile_query("legal_portal_browser_abc")
    assert "$_.ProcessId -ne $PID" in q
    assert "*legal_portal_browser_abc*" in q
