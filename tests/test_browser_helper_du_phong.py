"""tests/test_browser_helper_du_phong.py
browser_helper: a launcher that exits with code 0 (Edge hand-off on Windows) or fails
must not stop the browser tests while another installed browser works.
"""

import os
import shutil
import stat
import subprocess
import sys
import time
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


_HANDOFF_SPAWNER = """
import subprocess, sys
# The real browser becomes a detached grandchild; this process exits 0 at once.
flags = 0
kw = {}
if sys.platform == "win32":
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
else:
    kw["start_new_session"] = True
subprocess.Popen([REAL, *sys.argv[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags, **kw)
"""


def _handoff_launcher(tmp_path, real: str) -> str:
    """Starts the real browser as a detached process and exits 0 at once (what Edge does on Windows).

    The browser is started by a small Python script, not by cmd.exe `start`: on Windows `start`
    goes through ShellExecute and can return only after the browser is up, so the launcher
    outlived the DevTools start-up and the hand-off went unnoticed (L5 lần 8 on anh's machine).
    """
    spawner = tmp_path / "handoff_spawner.py"
    spawner.write_bytes((f"REAL = {real!r}\n" + _HANDOFF_SPAWNER).encode("utf-8"))
    if sys.platform == "win32":
        path = tmp_path / "handoff_browser.cmd"
        path.write_bytes(f'@"{sys.executable}" "{spawner}" %*\r\n@exit /b 0\r\n'.encode("utf-8"))
    else:
        path = tmp_path / "handoff_browser.sh"
        path.write_bytes(f'#!/bin/sh\nexec "{sys.executable}" "{spawner}" "$@"\n'.encode("utf-8"))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


@pytest.fixture
def reset_choice(monkeypatch):
    """Fresh browser choice; yields the real browser of this run (LEGAL_PORTAL_BROWSER when set,
    read before the variable is removed so the fallback tests use the same browser as the suite)."""
    real = bh.require_browser()
    monkeypatch.setattr(bh, "_WORKING", None)
    monkeypatch.setattr(bh, "HANDOFF_GRACE", 1.0)
    monkeypatch.delenv(bh.ENV_VAR, raising=False)
    yield real


def test_launcher_exit_0_falls_back_to_next_browser(tmp_path, monkeypatch, reset_choice):
    real = reset_choice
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
    real = reset_choice
    if sys.platform != "win32" and not shutil.which("ps"):
        raise AssertionError("ps is needed to check that the relaunched browser was ended")
    monkeypatch.setattr(bh, "HANDOFF_GRACE", 15.0)
    launcher = _handoff_launcher(tmp_path, real)
    monkeypatch.setattr(bh, "browser_candidates", lambda: [launcher])
    proc = bh.BrowserProcess(bh.site_page_url("ND96-2026-CP"), startup_timeout=20.0)
    marker = Path(proc.user_data_dir).name
    # The exited launcher (cmd.exe on Windows) also has the profile in its command line: not the browser.
    launcher_pid = proc.proc.pid
    try:
        assert proc.executable == launcher
        # The launcher must really hand off: exit 0 on its own, whether before or after DevTools answered.
        try:
            code = proc.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            raise AssertionError("launcher still running 10 s after DevTools answered — it waits for the "
                                 "browser instead of handing off\n" + proc._attempt.timeline())
        assert code == 0, f"launcher exited with {code}\n" + proc._attempt.timeline()
        alive = bh.profile_processes(marker, exclude_pids=[launcher_pid])
        assert len(alive) > 0, "relaunched browser not found by profile\n" + proc._attempt.timeline()
    finally:
        proc.close()
    assert proc._attempt.handed_off is True, proc._attempt.timeline()
    left = bh.profile_processes(marker, exclude_pids=[launcher_pid])
    assert left == [], ("browser processes still alive after close():\n" + bh.describe_processes(left)
                        + "\nreported by close():\n" + bh.describe_processes(proc._attempt.leftover)
                        + "\n" + proc._attempt.timeline())


def test_no_working_browser_reports_every_attempt(tmp_path, monkeypatch, reset_choice):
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


_RESPAWNER = """
import subprocess, sys, time
marker = sys.argv[1]
child = None
while True:
    if child is None or child.poll() is not None:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "--type=renderer", marker])
    time.sleep(0.02)
"""


def _start_respawning_browser(tmp_path) -> tuple[subprocess.Popen, str]:
    """A fake browser: a main process that restarts its child as soon as the child ends (like Chromium)."""
    marker = f"legal_portal_browser_gia_{os.getpid()}_{tmp_path.name}"
    script = tmp_path / "respawner.py"
    script.write_bytes(_RESPAWNER.encode("utf-8"))
    main = subprocess.Popen([sys.executable, str(script), marker])
    deadline = time.monotonic() + 10
    while len(bh.profile_processes(marker)) < 2 and time.monotonic() < deadline:
        time.sleep(0.1)
    assert len(bh.profile_processes(marker)) >= 2, "fake browser did not start its child"
    return main, marker


def _end(main: subprocess.Popen, marker: str) -> None:
    for p in bh.profile_processes(marker):
        bh._kill_one(p["pid"])
    main.kill()
    main.wait(timeout=10)


def test_kill_by_profile_ends_main_first_and_rechecks(tmp_path):
    """L5 lần 8: một lượt dừng + chờ 0,5 s để sót tiến trình; bản mới dừng tiến trình chính trước, lặp tới khi hết."""
    main, marker = _start_respawning_browser(tmp_path)
    try:
        left = bh._kill_by_profile(str(tmp_path / marker))
        assert left == [], bh.describe_processes(left)
        assert bh.profile_processes(marker) == []
    finally:
        _end(main, marker)


def _kill_one_no_tree(pid: int) -> None:
    """End one process only, as the old clean-up did (Stop-Process per PID). `bh._kill_one` ends the
    whole tree on Windows (taskkill /T), which would also end the child a main process had just
    restarted and hide the mutation (L5 lần 8 on anh's machine)."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=30, check=False)
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def test_dot_bien_kill_one_pass_children_first_is_caught(tmp_path):
    """Đột biến (cách dọn cũ): một lượt, từng tiến trình, con trước, chờ cố định 0,5 s, không kiểm lại
    → phải còn sót, tức kiểm thử trên bắt được cách dọn cũ."""
    main, marker = _start_respawning_browser(tmp_path)
    try:
        procs = bh.profile_processes(marker)
        for p in sorted(procs, key=lambda p: "--type=" not in p["cmd"]):
            _kill_one_no_tree(p["pid"])
            time.sleep(0.3)
        time.sleep(0.5)
        left = bh.profile_processes(marker)
        assert left != [], ("mutation not caught: one pass left nothing behind\nbefore:\n"
                            + bh.describe_processes(procs))
    finally:
        _end(main, marker)


def test_profile_processes_bo_qua_tien_trinh_chi_dinh(tmp_path):
    """Tiến trình trong exclude_pids (trình chạy đã thoát) không bị tính là trình duyệt còn sống."""
    main, marker = _start_respawning_browser(tmp_path)
    try:
        assert main.pid in {p["pid"] for p in bh.profile_processes(marker)}
        assert main.pid not in {p["pid"] for p in bh.profile_processes(marker, exclude_pids=[main.pid])}
    finally:
        _end(main, marker)
