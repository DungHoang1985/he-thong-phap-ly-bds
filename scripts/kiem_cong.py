#!/usr/bin/env python3
"""
scripts/kiem_cong.py — Máy kiểm cổng theo giai đoạn: GĐ1 (QUY-TAC.md mục 3), GĐ2a (mục 3a), GĐ2b (mục 3b).

Chạy từ thư mục gốc mã nguồn:
    python scripts/kiem_cong.py                 # cổng GĐ1 đầy đủ (dựng 2 lần; pytest cả bộ 1 lần, nhóm trình duyệt 3 lần)
    python scripts/kiem_cong.py --gd 2a         # cổng GĐ2a: chạy lại C1–C11, H1 rồi A1–A6
    python scripts/kiem_cong.py --gd 2b         # cổng GĐ2b: thêm B1–B5, B7, B8
    python scripts/kiem_cong.py --gd 2b --nhanh # cổng nhanh: dựng 1 lần, pytest không mở trình duyệt, tiêu chí tĩnh
    python scripts/kiem_cong.py --ra duong/dan/ket-qua.json
Báo cáo mặc định: data/reports/cong_gd<giai đoạn>.json (cổng nhanh: cong_gd<giai đoạn>_nhanh.json).

Kết luận tách hai phần (K2, E-K2-03): phần máy (C…, A…, B… trừ B4) và phần người kiểm (H1, B4). Kết luận chung của
giai đoạn chỉ ĐẠT khi cả hai phần đạt. Cổng đầy đủ chỉ chạy trên cây làm việc đã lưu Git sạch (E-K2-04).
Cổng nhanh (E-K2-02) chỉ để kiểm sau mỗi lần sửa: không in kết luận phần máy hay kết luận giai đoạn.

Mã thoát: 0 = phần máy đạt (cổng nhanh: mọi tiêu chí đã chạy đạt); 1 = có tiêu chí không đạt; 2 = không chạy được.

Nguyên tắc: máy này không tin số liệu tự báo. Mẫu số (tổng nút, tổng cạnh) được đếm lại
từ dữ liệu gốc rồi so với báo cáo cổng; kiểm thử chạy lại nhiều lần để bắt kiểm thử chập chờn;
bộ kiểm thử so với mốc Git để bắt việc làm yếu kiểm thử.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception as exc:  # môi trường không cho đổi mã hóa: in cảnh báo, chạy tiếp
        print(f"[CẢNH BÁO] không đặt được UTF-8 cho stdout: {exc}", file=sys.stderr)

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
DAT, KHONG_DAT, CHUA_KIEM = "ĐẠT", "KHÔNG ĐẠT", "CHƯA KIỂM"
TIMESTAMP_KEYS = {"timestamp", "generated_at", "created_at", "build_time", "generated"}
STAGES = ["INGEST", "GATE1", "CITE", "AUDIT", "GATE3", "RENDER", "BUILD", "GATE2_4"]


class KhongChayDuoc(Exception):
    """Lỗi hạ tầng: không thể kiểm (mã thoát 2)."""


# ------------------------------------------------------------------ tiện ích

CHO_ONG_SAU_KHI_DIET_GIAY = 30  # quá giờ, đã diệt cây: chờ ống ra đóng tối đa chừng này rồi lấy phần đã đọc
CHO_ONG_SAU_KHI_THOAT_GIAY = 60  # lệnh thoát trong hạn: chờ cháu in nốt tối đa chừng này (Duet PR #17 vòng 2)
SO_LUOT_QUET_LAI = 3  # sau khi diệt: quét lại cây tối đa chừng này lượt để bắt tiến trình sinh muộn (Codex PR #17 vòng 3)


def _chay_taskkill(pid: int) -> int:
    return subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=120).returncode


def _hau_due_windows(goc: int, them: tuple | list | dict | set = ()) -> list[int]:
    """Mọi tiến trình con cháu của `goc` và của các PID trong `them` (Windows, ảnh chụp Toolhelp32; không cần lệnh
    ngoài). `them`: PID đã biết trong cây — tiến trình đã thoát không còn trong ảnh chụp nhưng con của nó vẫn ghi
    PID cha cũ, nên quét lại phải đi từ cả các PID này."""
    import ctypes
    from ctypes import wintypes

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PE)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot lỗi")
    con: dict[int, list[int]] = {}
    try:
        pe = PE()
        pe.dwSize = ctypes.sizeof(PE)
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            if pe.th32ProcessID != pe.th32ParentProcessID:
                con.setdefault(pe.th32ParentProcessID, []).append(pe.th32ProcessID)
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        k32.CloseHandle(snap)
    goc_quet = {goc, *them}
    da, hang = set(goc_quet), list(goc_quet)
    while hang:
        for c in con.get(hang.pop(), []):
            if c not in da:
                da.add(c)
                hang.append(c)
    return sorted(da - goc_quet)


def _k32():
    """kernel32 đã khai kiểu cho các hàm quản lý tiến trình, Job Object (Windows)."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                            ctypes.POINTER(wintypes.DWORD)]
    return k


def _tao_job(p: subprocess.Popen) -> tuple[int | None, str]:
    """Windows: tạo Job Object và gán tiến trình gốc vào ngay sau khi khởi chạy (Codex PR #17 vòng 3). Mọi tiến
    trình con cháu sinh sau đó tự vào job, kể cả khi cha đã thoát, nên diệt job là diệt cả cây — không phụ thuộc
    ảnh chụp danh sách. Con sinh trước khi gán (khoảng rất ngắn) vẫn do ảnh chụp và quét lại của giet_cay lo.
    Trả (job, "") hoặc (None, lý do) — không ném lỗi: thiếu job thì giet_cay vẫn còn đường diệt theo danh sách."""
    import ctypes
    try:
        k = _k32()
        job = k.CreateJobObjectW(None, None)
        if not job:
            return None, f"không tạo được Job Object (lỗi {ctypes.get_last_error()})"
        if not k.AssignProcessToJobObject(job, int(p._handle)):
            ma = ctypes.get_last_error()
            k.CloseHandle(job)
            return None, f"không gán được tiến trình vào Job Object (lỗi {ma})"
        return job, ""
    except Exception as exc:
        return None, f"không tạo được Job Object: {type(exc).__name__}: {exc}"


def _dong_tay_nam(h) -> None:
    try:
        _k32().CloseHandle(h)
    except Exception:  # đóng tay nắm là bước dọn cuối: lỗi không làm đổi kết quả
        pass


def _diet_job(job) -> None:
    """Windows: TerminateJobObject — diệt mọi tiến trình trong job cùng lúc."""
    import ctypes
    if not _k32().TerminateJobObject(job, 1):
        raise OSError(ctypes.get_last_error(), "TerminateJobObject lỗi")


def _job_con_chay(job, cho_giay: float = 5.0) -> int:
    """Windows: số tiến trình còn chạy trong job, chờ tối đa `cho_giay` giây cho về 0."""
    import ctypes
    from ctypes import wintypes

    class BAI(ctypes.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                    ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

    k = _k32()
    het = time.monotonic() + cho_giay
    while True:
        tt = BAI()
        if not k.QueryInformationJobObject(job, 1, ctypes.byref(tt), ctypes.sizeof(tt), None):
            raise OSError(ctypes.get_last_error(), "QueryInformationJobObject lỗi")
        if tt.ActiveProcesses == 0 or time.monotonic() >= het:
            return int(tt.ActiveProcesses)
        time.sleep(0.1)


def _mo_tien_trinh(pid: int) -> tuple[int | None, bool]:
    """Windows: mở tay nắm (diệt, chờ, hỏi trạng thái) cho `pid`. Trả (tay nắm, bị từ chối quyền).
    Giữ tay nắm thì Windows không cấp lại PID đó cho tiến trình khác (Duet PR #17 vòng 2, Codex vòng 3)."""
    import ctypes
    h = _k32().OpenProcess(0x0001 | 0x00100000 | 0x1000, False, pid)  # TERMINATE | SYNCHRONIZE | QUERY_LIMITED
    if h:
        return h, False
    return None, ctypes.get_last_error() == 5  # 5: bị từ chối; khác: tiến trình đã thoát


def _diet(h) -> None:
    """Windows: TerminateProcess theo tay nắm rồi chờ thoát tối đa 5 giây."""
    k = _k32()
    k.TerminateProcess(h, 1)
    k.WaitForSingleObject(h, 5000)


def _con_song(h, cho_ms: int = 3000) -> bool:
    """Windows: tiến trình của tay nắm `h` còn chạy sau khi chờ tối đa `cho_ms` — TerminateProcess,
    TerminateJobObject là bất đồng bộ, máy chậm (runner Actions) cần chờ tiến trình chết hẳn."""
    return _k32().WaitForSingleObject(h, cho_ms) == 0x102  # WAIT_TIMEOUT


def _giet_cay_windows(p: subprocess.Popen, loi: list[str]) -> list[str]:
    """Phần Windows của giet_cay. Trả danh sách điều chưa xác minh được (rỗng: đã dọn hết)."""
    job = getattr(p, "_kc_job", None)
    tay: dict[int, int] = {}  # PID → tay nắm, giữ tới cuối hàm
    tu_choi: list[int] = []
    chua_xac_minh: list[str] = []

    def nhan(pids: list[int]) -> list[int]:
        """Mở tay nắm cho các PID mới, rồi chụp lại cây khi đã giữ tay nắm: PID không còn trong cây (đã thoát
        và bị cấp lại cho tiến trình khác giữa lúc chụp và lúc mở) thì bỏ, không diệt nhầm."""
        moi: dict[int, int] = {}
        try:
            for pid in pids:
                if pid in tay or pid in tu_choi:
                    continue
                h, bi_tu_choi = _mo_tien_trinh(pid)
                if h:
                    moi[pid] = h
                elif bi_tu_choi:
                    tu_choi.append(pid)
            if moi:
                trong_cay = set(_hau_due_windows(p.pid, list(tay)))
                for pid in list(moi):
                    if pid not in trong_cay:
                        _dong_tay_nam(moi.pop(pid))
                tay.update(moi)
                da_giao = list(moi)
                moi = {}
                return da_giao
            return []
        finally:  # chụp xác minh lỗi: đóng các tay nắm chưa giao cho `tay` (Codex PR #19 vòng 1)
            for h in moi.values():
                _dong_tay_nam(h)

    try:
        return _giet_cay_windows_trong(p, loi, job, tay, nhan, tu_choi, chua_xac_minh)
    finally:
        for h in tay.values():
            _dong_tay_nam(h)


def _canh_bao_khong_job(p) -> str:
    """Không có Job Object: cháu của một tiến trình đã thoát (PID cha không còn trong cây) không lần ra được bằng
    ảnh chụp hay taskkill /T — không xác minh được cả cây (Codex PR #19 vòng 1)."""
    return (f"không có Job Object ({getattr(p, '_kc_job_loi', '') or 'không rõ lý do'}): "
            "chỉ kiểm được cây theo ảnh chụp, cháu của tiến trình đã thoát có thể sót")


def _canh_bao_het_luot() -> str:
    return f"sau {SO_LUOT_QUET_LAI} lượt quét lại vẫn có tiến trình mới sinh"


def _giet_cay_windows_trong(p, loi, job, tay, nhan, tu_choi, chua_xac_minh) -> list[str]:
    if not job and _canh_bao_khong_job(p):
        chua_xac_minh.append(_canh_bao_khong_job(p))
    try:
        nhan(_hau_due_windows(p.pid))
    except Exception as exc:  # ghi vào ghi chú, không che quá giờ
        loi.append(f"không liệt kê được cây: {type(exc).__name__}: {exc}")
        chua_xac_minh.append("không liệt kê được cây")
    if job:
        try:
            _diet_job(job)
            _job_con_chay(job, 5.0)  # TerminateJobObject bất đồng bộ: chờ các tiến trình trong job chết hẳn
        except Exception as exc:
            loi.append(f"không diệt được Job Object: {type(exc).__name__}: {exc}")
    try:
        rc = _chay_taskkill(p.pid)
        if rc != 0:
            loi.append(f"taskkill trả mã {rc}")
    except Exception as exc:
        loi.append(f"không chạy được taskkill: {type(exc).__name__}: {exc}")
    for pid, h in list(tay.items()):
        try:
            _diet(h)
        except Exception as exc:
            loi.append(f"không diệt được PID {pid}: {type(exc).__name__}: {exc}")
    try:
        p.kill()
    except OSError:
        pass
    # Quét lại có giới hạn: tiến trình sinh ra trong lúc taskkill chạy (gốc còn sống) — Codex PR #17 vòng 3.
    # Popen còn giữ tay nắm gốc và hàm này giữ tay nắm các PID đã biết, nên các PID đó không bị cấp lại.
    con_moi = False
    for _ in range(SO_LUOT_QUET_LAI):
        try:
            moi = nhan([x for x in _hau_due_windows(p.pid, list(tay)) if x not in tay])
        except Exception as exc:
            loi.append(f"không quét lại được cây: {type(exc).__name__}: {exc}")
            chua_xac_minh.append("không quét lại được cây")
            break
        con_moi = bool(moi)
        if not con_moi:
            break
        for pid in moi:
            try:
                _diet(tay[pid])
            except Exception as exc:
                loi.append(f"không diệt được PID {pid}: {type(exc).__name__}: {exc}")
    if con_moi and _canh_bao_het_luot():
        chua_xac_minh.append(_canh_bao_het_luot())
    try:
        con_song = [pid for pid, h in tay.items() if _con_song(h)]
    except Exception as exc:
        con_song = []
        chua_xac_minh.append(f"không kiểm được tiến trình còn sống: {type(exc).__name__}: {exc}")
    if con_song:
        chua_xac_minh.insert(0, f"còn sống PID {con_song}")
    if tu_choi:
        chua_xac_minh.append(f"không mở được PID {tu_choi} (bị từ chối quyền)")
    if job:
        try:
            n = _job_con_chay(job)
            if n:
                chua_xac_minh.append(f"Job Object còn {n} tiến trình chạy")
        except Exception as exc:
            chua_xac_minh.append(f"không kiểm được Job Object: {type(exc).__name__}: {exc}")
    return chua_xac_minh


def giet_cay(p: subprocess.Popen) -> str:
    """Diệt tiến trình `p` cùng mọi tiến trình con cháu của nó (D10b, Duet PR #15 vòng 1). Không ném lỗi.

    Windows (D10c, Codex PR #17 vòng 3): chụp danh sách con cháu (Toolhelp32) và giữ tay nắm từng tiến trình trước
    khi diệt (không diệt nhầm PID bị cấp lại); diệt Job Object gán lúc khởi chạy (chay) — cả cây, kể cả tiến trình
    sinh muộn; chạy `taskkill /T /F`; TerminateProcess từng tay nắm; sau đó quét lại tối đa SO_LUOT_QUET_LAI lượt để
    bắt tiến trình sinh trong lúc đang diệt. Mỗi bước dự phòng cho bước kia: job hỏng, taskkill bị từ chối, quá hạn
    hay trả mã lỗi thì các bước còn lại vẫn dọn. Nơi khác: diệt cả nhóm phiên (start_new_session). Luôn `p.kill()`.
    Trả "" khi đã xác minh dọn hết; ngược lại một dòng «[kiem_cong] dọn cây tiến trình chưa hết (…)» để chay_pytest
    đưa vào báo cáo C6. Mỗi bước bọc riêng và ghi lỗi vào ghi chú: đây là bước dọn sau quá giờ, lỗi của nó không
    được che TimeoutExpired của lệnh gốc."""
    loi: list[str] = []
    if os.name == "nt":
        try:
            chua = _giet_cay_windows(p, loi)
        except Exception as exc:  # lưới cuối: không để lỗi bước dọn thoát ra
            chua = [f"lỗi khi dọn cây: {type(exc).__name__}: {exc}"]
            try:
                p.kill()
            except OSError:
                pass
        if chua:
            return f"[kiem_cong] dọn cây tiến trình chưa hết ({'; '.join(chua + loi)})\n"
        return ""
    import signal
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception as exc:
        loi.append(f"không diệt được nhóm tiến trình: {type(exc).__name__}: {exc}")
    try:
        p.kill()
    except OSError:
        pass
    return f"[kiem_cong] dọn cây tiến trình chưa hết ({'; '.join(loi)})\n" if loi else ""


def _doc_ong(ong, khoi: list) -> None:
    """Luồng đọc một ống ra tới khi ống đóng (mọi tiến trình giữ đầu ghi đã thoát)."""
    try:
        while True:
            k = ong.read1(65536)
            if not k:
                return
            khoi.append(k)
    except (OSError, ValueError):
        return


def _cho_luong(luong: list, han_giay: float) -> bool:
    """Chờ các luồng đọc xong trong tối đa `han_giay` giây. Trả True nếu còn luồng chưa xong (ống còn mở)."""
    het = time.monotonic() + max(0.0, han_giay)
    for t in luong:
        t.join(max(0.0, het - time.monotonic()))
    return any(t.is_alive() for t in luong)


def _giai_ma(b: bytes) -> str:
    """Như `text=True` của subprocess: utf-8 thay ký tự lỗi, đổi \\r\\n, \\r thành \\n."""
    return b.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def chay(cmd: list[str], timeout: int = 1800, env: dict | None = None, cwd: Path | None = None):
    """Chạy lệnh, trả (mã thoát, stdout + stderr, giây). Quá `timeout` giây: diệt cả cây tiến trình rồi ném
    `subprocess.TimeoutExpired` (kèm phần ra đã có).

    D10b (Duet PR #15 vòng 1): không dùng `subprocess.run(capture_output=True, timeout=…)` — trên Windows khi quá
    giờ, run() chỉ diệt tiến trình con rồi chờ ống ra đóng không hạn; tiến trình cháu (trình điều khiển trình duyệt
    do kiểm thử mở) còn giữ ống thì máy kiểm treo, không ra báo cáo «quá giờ». Nay ống ra đọc bằng luồng riêng;
    quá giờ thì diệt cả cây rồi chờ ống đóng tối đa CHO_ONG_SAU_KHI_DIET_GIAY giây. Lệnh thoát trong hạn thì vẫn
    chờ ống đóng như run() cũ (cháu in sau khi con thoát vẫn được lấy, Codex PR #17 vòng 1) nhưng không quá hạn
    `timeout` tính từ lúc bắt đầu và không quá CHO_ONG_SAU_KHI_THOAT_GIAY giây sau khi lệnh thoát (Duet PR #17
    vòng 2). Hết hạn mà ống còn mở thì trả phần đã đọc kèm một dòng ghi chú.
    D10c: Windows gán tiến trình gốc vào một Job Object ngay khi khởi chạy để giet_cay diệt được cả cây; quá giờ thì
    các ghi chú «[kiem_cong] …» vừa nối vào phần ra (luôn đứng đầu dòng), vừa gắn riêng ở `ghi_chu_kiem_cong`.
    Kiểm thử: tests/test_kiem_cong_qua_gio.py."""
    e = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    kw: dict = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                else {"start_new_session": True})
    t0 = time.time()
    bat_dau = time.monotonic()
    p = subprocess.Popen(cmd, cwd=str(cwd or ROOT), env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, **kw)
    if os.name == "nt":
        p._kc_job, p._kc_job_loi = _tao_job(p)  # D10c: quản lý cả cây từ lúc khởi chạy
    ra: list[bytes] = []
    loi: list[bytes] = []
    luong = [threading.Thread(target=_doc_ong, args=(p.stdout, ra), daemon=True),
             threading.Thread(target=_doc_ong, args=(p.stderr, loi), daemon=True)]
    for t in luong:
        t.start()

    def phan_ra() -> str:
        return _giai_ma(b"".join(list(ra))) + _giai_ma(b"".join(list(loi)))

    try:
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            ghi_chu = giet_cay(p) or ""
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                ghi_chu += "[kiem_cong] tiến trình gốc chưa thoát sau khi diệt\n"
            if _cho_luong(luong, CHO_ONG_SAU_KHI_DIET_GIAY):
                ghi_chu += (f"[kiem_cong] ống ra vẫn mở {CHO_ONG_SAU_KHI_DIET_GIAY} giây sau khi diệt cây; "
                            "bỏ phần ra sau đó\n")
            out = phan_ra()
            if ghi_chu and out and not out.endswith("\n"):
                out += "\n"  # pytest bị cắt giữa dòng: ghi chú vẫn đứng đầu dòng riêng (Codex PR #17 vòng 3)
            exc = subprocess.TimeoutExpired(cmd, timeout, output=out + ghi_chu)
            exc.ghi_chu_kiem_cong = ghi_chu  # chay_pytest đọc thẳng, không lọc lại từ phần ra
            raise exc from None
        except BaseException:  # Ctrl+C, lỗi khác: không để cây tiến trình mồ côi chạy tiếp
            giet_cay(p)
            raise
        con_lai = timeout - (time.monotonic() - bat_dau)
        han = min(con_lai, CHO_ONG_SAU_KHI_THOAT_GIAY)
        con_mo = _cho_luong(luong, han)
        out = phan_ra()
        if con_mo:
            if out and not out.endswith("\n"):
                out += "\n"
            out += ("[kiem_cong] lệnh đã thoát nhưng ống ra vẫn mở tới hết trần (tiến trình cháu còn giữ); "
                    "bỏ phần ra sau đó\n" if han >= con_lai else
                    f"[kiem_cong] lệnh đã thoát nhưng ống ra vẫn mở {CHO_ONG_SAU_KHI_THOAT_GIAY} giây sau đó "
                    "(tiến trình cháu còn giữ); bỏ phần ra sau đó\n")
        return rc, out, round(time.time() - t0, 2)
    finally:
        if getattr(p, "_kc_job", None):
            _dong_tay_nam(p._kc_job)


def doc_json(p: Path):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bo_dau_thoi_gian(o):
    if isinstance(o, dict):
        return {k: bo_dau_thoi_gian(v) for k, v in o.items()
                if k not in TIMESTAMP_KEYS and not k.startswith("elapsed") and not k.startswith("duration")}
    if isinstance(o, list):
        return [bo_dau_thoi_gian(x) for x in o]
    return o


def bam(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(*args: str) -> str:
    rc, out, _ = chay(["git", *args], timeout=120)
    if rc != 0:
        raise KhongChayDuoc(f"git {' '.join(args)} lỗi: {out.strip()[:300]}")
    return out


def tieu_chi(ma, ten, nguong, ket_qua, bang_chung):
    return {"ma": ma, "ten": ten, "nguong": nguong, "ket_qua": ket_qua, "bang_chung": bang_chung}


# ------------------------------------------------------------------ C1–C5

def dung(lan: int) -> tuple[dict, str]:
    rc, out, giay = chay([PY, "scripts/build_all.py", "--clean"], timeout=1800)
    dat = [s for s in STAGES if f"[{s}: PASS]" in out]
    bc = {"lan": lan, "ma_thoat": rc, "cong_doan_dat": len(dat), "cong_doan_tong": len(STAGES),
          "cong_doan_khong_dat": [s for s in STAGES if s not in dat], "giay": giay}
    return bc, out


def dem_nut_chuan() -> int:
    """Đếm lại mẫu số Gate 2 từ dữ liệu: số mã chuẩn (dạng 'VB::...') trong canonical JSON."""
    tong = 0
    for p in sorted((ROOT / "data" / "documents").glob("*.json")):
        d = doc_json(p)
        ids: set[str] = set()

        def duyet(o):
            if isinstance(o, dict):
                for k in ("id", "canonical_id"):
                    v = o.get(k)
                    if isinstance(v, str) and "::" in v:
                        ids.add(v)
                for x in o.values():
                    duyet(x)
            elif isinstance(o, list):
                for x in o:
                    duyet(x)
        duyet(d.get("nodes") or d.get("body") or [])
        tong += len(ids)
    return tong


def kiem_bao_cao_cong() -> list[dict]:
    rp = ROOT / "data" / "reports"
    kq = []
    try:
        g1, g2, g3, g4 = (doc_json(rp / f"gate{i}_report.json") for i in (1, 2, 3, 4))
    except FileNotFoundError as exc:
        raise KhongChayDuoc(f"thiếu báo cáo cổng: {exc}") from exc

    kq.append(tieu_chi("C2", "Gate 1 cấu trúc", "đạt",
                       DAT if g1.get("passed") is True else KHONG_DAT,
                       {"passed": g1.get("passed")}))

    s2 = g2.get("summary", {})
    tong_nut_bc = s2.get("total_canonical_nodes")
    tong_nut_dem_lai = dem_nut_chuan()
    ok2 = (g2.get("passed") is True and s2.get("canonical_anchors_missing") == 0
           and tong_nut_bc == tong_nut_dem_lai
           and s2.get("unwrapped_tables_count") == 0 and s2.get("external_resource_violations") == 0
           and s2.get("absolute_asset_violations") == 0)
    kq.append(tieu_chi("C3", "Gate 2 neo mã chuẩn, khung bảng, offline",
                       "100% neo; 0 bảng thiếu khung; 0 tài nguyên ngoài",
                       DAT if ok2 else KHONG_DAT,
                       {"tong_ma_chuan_bao_cao": tong_nut_bc,
                        "tong_ma_chuan_dem_lai": tong_nut_dem_lai,
                        "neo_thieu": s2.get("canonical_anchors_missing"),
                        "bang_thieu_khung": s2.get("unwrapped_tables_count"),
                        "tai_nguyen_ngoai": s2.get("external_resource_violations"),
                        "duong_dan_tuyet_doi": s2.get("absolute_asset_violations")}))

    s3 = g3.get("summary", {})
    ok3 = (g3.get("passed") is True and s3.get("gold_set_failed") == 0
           and s3.get("gold_set_passed") == s3.get("gold_set_total")
           and s3.get("orphan_mentions_count") == 0 and s3.get("orphan_targets_count") == 0
           and s3.get("backlink_inconsistencies_count") == 0
           and s3.get("mutation_tests_caught") == s3.get("mutation_tests_total"))
    kq.append(tieu_chi("C4", "Gate 3 ca vàng", "100% ca đạt; 0 ca mồ côi",
                       DAT if ok3 else KHONG_DAT,
                       {k: s3.get(k) for k in ("gold_set_total", "gold_set_passed", "gold_set_failed",
                                               "orphan_mentions_count", "orphan_targets_count",
                                               "mutation_tests_total", "mutation_tests_caught",
                                               "total_citations_detected", "validated_edges_count")}))

    s4 = g4.get("summary", {})
    graph = doc_json(ROOT / "data" / "citations" / "citation_graph.json")
    so_canh_that = len(graph.get("edges", []))
    ok4 = (g4.get("passed") is True and s4.get("graph_roundtrip_failed") == 0
           and s4.get("graph_roundtrip_passed") == s4.get("graph_edges_total")
           and s4.get("graph_edges_total") == so_canh_that
           and s4.get("broken_links_count") == 0 and s4.get("forbidden_a_violations_count") == 0)
    kq.append(tieu_chi("C5", "Gate 4 liên kết hai chiều", "100% trên toàn bộ cạnh; 0 liên kết hỏng",
                       DAT if ok4 else KHONG_DAT,
                       {"canh_trong_do_thi_dem_lai": so_canh_that,
                        "canh_bao_cao": s4.get("graph_edges_total"),
                        "canh_dat": s4.get("graph_roundtrip_passed"),
                        "canh_khong_dat": s4.get("graph_roundtrip_failed"),
                        "lien_ket_da_kiem": s4.get("total_links_checked"),
                        "lien_ket_hong": s4.get("broken_links_count"),
                        "the_a_cam": s4.get("forbidden_a_violations_count")}))
    return kq


# ------------------------------------------------------------------ C10

def anh_san_pham() -> dict[str, str]:
    """Mã băm sản phẩm dựng (JSON bỏ dấu thời gian; Markdown, JS, HTML giữ nguyên byte)."""
    out: dict[str, str] = {}
    for p in sorted((ROOT / "data" / "documents").glob("*.json")) + \
            sorted((ROOT / "data" / "citations").glob("*.json")) + \
            [ROOT / "data" / "reports" / "unresolved_docs.json", ROOT / "data" / "hieu_luc" / "bang_tinh_trang.json"]:
        if p.exists():
            out[p.relative_to(ROOT).as_posix()] = bam(json.dumps(bo_dau_thoi_gian(doc_json(p)),
                                                                 sort_keys=True, ensure_ascii=False).encode())
    for p in sorted((ROOT / "docs" / "luat-dau-tu").glob("*.md")) + [ROOT / "docs" / "js" / "search_index.js", ROOT / "docs" / "js" / "tinh_trang.js",
                                                          ROOT / "docs" / "js" / "chi_muc_tim.js"] + \
            sorted((ROOT / "site" / "luat-dau-tu").glob("*.html")):
        if p.exists():
            out[p.relative_to(ROOT).as_posix()] = bam(p.read_bytes())
    return out


# ------------------------------------------------------------------ C6, C7

SO_LAN_TRINH_DUYET = 3  # C6 (E-K2-01): nhóm mở trình duyệt chạy đủ 3 lần liền, kể cả lượt cả bộ
TRAN_PYTEST_GIAY = 5400  # C6 (E-D10-01): trần thời gian của một lượt pytest
LOC_PYTEST = {"ca_bo": [], "trinh_duyet": ["-m", "trinh_duyet"], "khong_trinh_duyet": ["-m", "not trinh_duyet"]}


def ghi_chu_qua_gio(exc: subprocess.TimeoutExpired) -> list[str]:
    """Các ghi chú «[kiem_cong] …» của chay khi quá giờ. Đọc trường `ghi_chu_kiem_cong` chay gắn riêng; không có
    (lỗi giả trong kiểm thử, bản chay khác) thì tìm trong phần ra ở bất kỳ vị trí nào của dòng."""
    rieng = getattr(exc, "ghi_chu_kiem_cong", None)
    chu = rieng if rieng is not None else str(exc.output or "")
    return [m.strip() for m in re.findall(r"\[kiem_cong\][^\n]*", chu)]


def chay_pytest(lan: int, thu_muc_tam: Path, giu_lai: Path | None = None, loc: str = "ca_bo") -> dict:
    """Một lần pytest. `giu_lai`: thư mục chép junit-c6-<lần>.xml để còn bằng chứng khi hỏng (L5 lần 8).
    `loc`: ca_bo (cả bộ), trinh_duyet (chỉ nhóm mở trình duyệt), khong_trinh_duyet (cổng nhanh).
    --basetemp riêng mỗi lần: pytest không dọn thư mục chung pytest-current (WinError 5 trên máy anh)."""
    xml = thu_muc_tam / f"junit-{lan}.xml"
    t0 = time.time()
    try:
        rc, out, giay = chay([PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider", *LOC_PYTEST[loc],
                              f"--basetemp={thu_muc_tam / f'pt-{lan}'}", f"--junitxml={xml}"], timeout=TRAN_PYTEST_GIAY)
    except subprocess.TimeoutExpired as exc:
        # D10 (E-D10-01): quá trần là C6 không đạt, có báo cáo — không để máy kiểm ngã. Lượt bị cắt không có kết quả ca nào.
        # D10b (Codex PR #17 vòng 2): ghi chú «dọn cây chưa hết» của chay đưa vào lý do C6 để người vận hành biết.
        # D10c (Codex PR #17 vòng 3): mọi ghi chú của chay (dọn cây, gốc chưa thoát, ống còn mở), kể cả khi pytest
        # bị cắt giữa dòng.
        don = ghi_chu_qua_gio(exc)
        return {"lan": lan, "loc": loc, "ma_thoat": None, "giay": round(time.time() - t0, 2),
                "qua_gio": f"pytest lần {lan} ({loc}) vượt trần {TRAN_PYTEST_GIAY} giây, bị cắt"
                           + "".join(f"; {d}" for d in don),
                "tests": 0, "failures": 0, "errors": 0, "skipped": 0,
                "khong_dat": [], "bo_qua": {}, "chi_tiet_loi": {}, "_ket_qua": {}}
    if not xml.exists():
        raise KhongChayDuoc(f"pytest không sinh {xml.name}: {out[-800:]}")
    if giu_lai is not None:
        giu_lai.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(xml, giu_lai / f"junit-c6-{lan}.xml")
    goc = ET.parse(xml).getroot()
    suites = [goc] if goc.tag == "testsuite" else list(goc.iter("testsuite"))
    ket_qua: dict[str, str] = {}
    bo_qua: dict[str, str] = {}
    chi_tiet_loi: dict[str, str] = {}
    for tc in goc.iter("testcase"):
        ten = f"{tc.get('classname')}::{tc.get('name')}"
        loi = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
        if loi is not None:
            chi_tiet_loi[ten] = ((loi.get("message") or "") + "\n" + (loi.text or ""))[-1500:]
        if tc.find("failure") is not None:
            ket_qua[ten] = "failed"
        elif tc.find("error") is not None:
            ket_qua[ten] = "error"
        elif tc.find("skipped") is not None:
            ket_qua[ten] = "skipped"
            bo_qua[ten] = (tc.find("skipped").get("message") or "")[:200]
        else:
            ket_qua[ten] = "passed"
    dem = {k: sum(int(s.get(k, 0)) for s in suites) for k in ("tests", "failures", "errors", "skipped")}
    return {"lan": lan, "loc": loc, "ma_thoat": rc, "giay": giay, **dem,
            "khong_dat": sorted(t for t, v in ket_qua.items() if v in ("failed", "error")),
            "bo_qua": bo_qua, "chi_tiet_loi": chi_tiet_loi, "_ket_qua": ket_qua}


def mo_dun_cua(ten_ca: str) -> str:
    """'tests.test_x.TestA::test_b' → 'test_x' (tên tệp kiểm thử không đuôi)."""
    phan = ten_ca.split("::")[0].split(".")
    return phan[1] if len(phan) > 1 and phan[0] == "tests" else phan[0]


def danh_gia_c6(ca_bo: dict, cac_lan_td: list[dict], tep_td: list[str], nhanh: bool = False,
                so_lan_td: int = SO_LAN_TRINH_DUYET) -> dict:
    """C6 (QUY-TAC mục 3, E-K2-01). Cổng đầy đủ: lượt cả bộ 0 hỏng, 0 lỗi, 0 bỏ qua; nhóm trình duyệt (`tep_td`, dò
    bằng máy) chạy đủ `so_lan_td` lượt liền — lượt cả bộ là lượt 1, `cac_lan_td` là các lượt chỉ nhóm đó — mỗi lượt
    đúng tập ca của nhóm, 0 hỏng, 0 bỏ qua, cùng kết quả. Cổng nhanh: lượt cả bộ không có ca nào của nhóm trình duyệt
    (chạy -m "not trinh_duyet") và 0 hỏng, 0 lỗi, 0 bỏ qua; tiêu chí ghi rõ chỉ là một phần của C6."""
    qua_gio = [r["qua_gio"] for r in [ca_bo, *cac_lan_td] if r.get("qua_gio")]
    if qua_gio:
        bo = lambda r: {k: v for k, v in r.items() if k != "_ket_qua"}
        return tieu_chi("C6", "Kiểm thử Python", "0 lỗi, 0 bỏ qua, xong trong trần thời gian", KHONG_DAT,
                        {"ly_do": "không đạt – quá giờ: " + "; ".join(qua_gio), "loi": qua_gio,
                         "luot_ca_bo": bo(ca_bo), "cac_luot_trinh_duyet": [bo(r) for r in cac_lan_td]})
    mod_td = {Path(t).stem for t in tep_td}
    kq_ca_bo = ca_bo.get("_ket_qua", {})
    loi: list[str] = []
    if not (ca_bo.get("tests", 0) > 0 and ca_bo.get("failures") == 0 and ca_bo.get("errors") == 0
            and ca_bo.get("skipped") == 0):
        loi.append(f"lượt cả bộ: {ca_bo.get('tests')} ca, {ca_bo.get('failures')} hỏng, {ca_bo.get('errors')} lỗi, "
                   f"{ca_bo.get('skipped')} bỏ qua")
    td_ca_bo = {t: v for t, v in kq_ca_bo.items() if mo_dun_cua(t) in mod_td}
    bc: dict = {"luot_ca_bo": {k: v for k, v in ca_bo.items() if k != "_ket_qua"},
                "nhom_trinh_duyet": sorted(tep_td), "so_ca_nhom_trinh_duyet": len(td_ca_bo)}
    if nhanh:
        if td_ca_bo:
            loi.append(f"cổng nhanh nhưng lượt cả bộ có {len(td_ca_bo)} ca mở trình duyệt")
        bc.update({"che_do_nhanh": "mot_phan", "ly_do_mot_phan": "cổng nhanh: chưa chạy nhóm mở trình duyệt", "loi": loi})
        return tieu_chi("C6", "Kiểm thử Python — cổng nhanh, chỉ phần không mở trình duyệt",
                        "0 lỗi, 0 bỏ qua (nhóm trình duyệt chưa chạy)", KHONG_DAT if loi else DAT, bc)
    if not mod_td or not td_ca_bo:
        loi.append("không nhận được nhóm kiểm thử mở trình duyệt trong lượt cả bộ")
    luot = [td_ca_bo] + [r.get("_ket_qua", {}) for r in cac_lan_td]
    if len(luot) != so_lan_td:
        loi.append(f"nhóm trình duyệt chạy {len(luot)} lượt, cần đúng {so_lan_td}")
    for i, r in enumerate(cac_lan_td, 2):
        kq = r.get("_ket_qua", {})
        if not (r.get("failures") == 0 and r.get("errors") == 0 and r.get("skipped") == 0 and kq):
            loi.append(f"lượt trình duyệt {i}: {r.get('tests')} ca, {r.get('failures')} hỏng, {r.get('errors')} lỗi, "
                       f"{r.get('skipped')} bỏ qua")
        ngoai = sorted(t for t in kq if mo_dun_cua(t) not in mod_td)
        if ngoai:
            loi.append(f"lượt trình duyệt {i} có ca ngoài nhóm: {ngoai[:5]}")
        if set(kq) != set(td_ca_bo):
            loi.append(f"lượt trình duyệt {i} khác tập ca của nhóm: thiếu {sorted(set(td_ca_bo) - set(kq))[:5]}, "
                       f"thừa {sorted(set(kq) - set(td_ca_bo))[:5]}")
    chap_chon = sorted(t for t in set().union(*luot) if len({x.get(t) for x in luot}) > 1)
    if chap_chon:
        loi.append(f"nhóm trình duyệt cho kết quả khác nhau giữa các lượt: {chap_chon[:5]}")
    bc.update({"cac_luot_trinh_duyet": [{k: v for k, v in r.items() if k != "_ket_qua"} for r in cac_lan_td],
               "so_luot_trinh_duyet": len(luot), "chap_chon": chap_chon, "loi": loi})
    return tieu_chi("C6", "Kiểm thử Python, kể cả trình duyệt thật",
                    f"0 lỗi, 0 bỏ qua; cả bộ 1 lần, nhóm trình duyệt {so_lan_td} lần cùng kết quả",
                    KHONG_DAT if loi else DAT, bc)


def chay_node() -> dict:
    tep = sorted((ROOT / "tests").glob("*.js"))
    kq = {}
    for t in tep:
        rc, out, giay = chay(["node", str(t)], timeout=900)
        kq[t.name] = {"ma_thoat": rc, "giay": giay, "cuoi": out.strip().splitlines()[-1:] if out.strip() else []}
    return kq


# ------------------------------------------------------------------ C8, C9

def tai_ca_vang() -> list[dict]:
    return doc_json(ROOT / "tests" / "gold_set_citations.json")


def la_ca_trong_bang(ca: dict) -> bool:
    """Ca trong ô bảng mang trường "o_bang" (block, row, col, cell_block); source_node là nút chứa bảng."""
    o = ca.get("o_bang")
    return isinstance(o, dict) and all(isinstance(o.get(k), int) for k in ("block", "row", "col", "cell_block"))


def kiem_ca_vang(moc: str) -> dict:
    ca = tai_ca_vang()
    goc = json.loads(git("show", f"{moc}:tests/gold_set_citations.json"))
    theo_id = {c.get("id"): c for c in ca}
    # Ca gốc được khác bản mốc chỉ khi có trong tests/gold_set_sua_doi.json, khớp đúng mã băm mới,
    # và viện một ngoại lệ ĐÃ DUYỆT (cột Người duyệt không còn "chờ") ở QUY-TAC.md mục 4.
    duyet = {h["ma"] for h in ngoai_le_da_duyet() if h["da_duyet"]}
    p_sua = ROOT / "tests" / "gold_set_sua_doi.json"
    so_sua = doc_json(p_sua)["ca"] if p_sua.exists() else []

    def bam_ca(c):
        return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def chuoi_da_duyet(ma: str, tu: str, den: str) -> bool:
        # Một ca có thể sửa nhiều lần: mỗi dòng sửa phải nối đúng mã băm dòng trước và viện ngoại lệ đã duyệt.
        h, buoc = tu, 0
        for x in so_sua:
            if x.get("id") != ma or x.get("sha256_cu") != h:
                continue
            if x.get("ngoai_le") not in duyet:
                return False
            h, buoc = x.get("sha256_moi"), buoc + 1
        return buoc > 0 and h == den
    mat_hoac_doi, sua_da_duyet = [], []
    for c in goc:
        moi = theo_id.get(c.get("id"))
        if moi == c:
            continue
        if moi is not None and chuoi_da_duyet(c.get("id"), bam_ca(c), bam_ca(moi)):
            sua_da_duyet.append(c.get("id"))
        else:
            mat_hoac_doi.append(c.get("id"))
    ndcp = [c for c in ca if "NĐ-CP" in (c.get("span") or c.get("mention_text") or "")]
    ndcp_nd96 = [c for c in ndcp if c.get("expected_status") == "VALIDATED"
                 and any(str(t).startswith("ND96-2026-CP") for t in c.get("expected_targets") or [])]
    ndcp_ngoai = [c for c in ndcp if c.get("expected_status") == "UNRESOLVED"]
    tt55 = [c for c in ca if c.get("source_doc") == "TT55-2026-BTC"]
    bang = [c for c in ca if la_ca_trong_bang(c)]
    ok = (len(ndcp) >= 10 and len(ndcp_nd96) >= 6 and len(ndcp_ngoai) >= 2 and len(tt55) >= 40
          and len(bang) >= 5 and not mat_hoac_doi and len(goc) == 133)
    return {"ok": ok, "tong_ca": len(ca), "ca_goc": len(goc), "ca_goc_mat_hoac_doi": mat_hoac_doi,
            "ca_goc_sua_theo_ngoai_le": len(sua_da_duyet),
            "ca_ndcp": len(ndcp), "ca_ndcp_tro_nd96": len(ndcp_nd96), "ca_ndcp_ngoai_kho": len(ndcp_ngoai),
            "ca_nguon_tt55": len(tt55), "ca_trong_o_bang": len(bang),
            "_ids_ndcp_nd96": [c.get("id") for c in ndcp_nd96]}


def kiem_do_nhay_ndcp(ids_ndcp_nd96: list[str]) -> dict:
    """C9: bỏ chữ Đ trong biểu thức số hiệu ở bản sao tạm, chạy lại máy dẫn chiếu, các ca NĐ-CP phải hỏng."""
    if not ids_ndcp_nd96:
        return {"ok": False, "ly_do": "không có ca NĐ-CP trỏ NĐ 96 để thử"}
    tam = Path(tempfile.mkdtemp(prefix="kiem-cong-c9-"))
    try:
        for ten in ("scripts", "tests", "data"):
            shutil.copytree(ROOT / ten, tam / ten, ignore=shutil.ignore_patterns("__pycache__"))
        for ten in ("PROJECT.md", "mkdocs.yml"):
            if (ROOT / ten).exists():
                shutil.copy2(ROOT / ten, tam / ten)
        so_cho = 0
        for rel in ("scripts/citation_engine.py", "data/config/citation_rules.json"):
            p = tam / rel
            s = p.read_text(encoding="utf-8")
            s2, n = re.subn(r"A-Z0-9Đ", "A-Z0-9", s)
            so_cho += n
            p.write_text(s2, encoding="utf-8")
        if so_cho == 0:
            return {"ok": False, "ly_do": "không tìm thấy chỗ 'A-Z0-9Đ' để gây đột biến"}
        rc, out, _ = chay([PY, "scripts/citation_engine.py", "--all"], cwd=tam, timeout=900)
        if rc != 0:
            return {"ok": False, "ly_do": f"máy dẫn chiếu đột biến không chạy được: {out[-400:]}"}
        ma = (
            "import json,sys\n"
            "sys.path.insert(0,'tests')\n"
            "import test_citation_cases as t\n"
            "ids=set(json.loads(sys.argv[1]))\n"
            "gold=[c for c in json.load(open('tests/gold_set_citations.json',encoding='utf-8')) if c.get('id') in ids]\n"
            "cit=json.load(open('data/citations/citations.json',encoding='utf-8'))\n"
            "cit=cit['citations'] if isinstance(cit,dict) else cit\n"
            "ok,loi=t.TestGoldSetVerification()._evaluate_cases(gold,cit)\n"
            "print(json.dumps({'dat':ok,'hong':[l.split(':')[0] for l in loi]}))\n"
        )
        rc, out, _ = chay([PY, "-c", ma, json.dumps(ids_ndcp_nd96)], cwd=tam, timeout=900)
        if rc != 0:
            return {"ok": False, "ly_do": f"không chấm được ca: {out[-400:]}"}
        kq = json.loads(out.strip().splitlines()[-1])
        hong = sorted(set(kq["hong"]))
        return {"ok": len(hong) == len(ids_ndcp_nd96), "so_cho_dot_bien": so_cho, "ca_thu": len(ids_ndcp_nd96),
                "ca_hong_khi_dot_bien": len(hong), "ti_le_hong": round(len(hong) / len(ids_ndcp_nd96), 3),
                "ca_khong_bat_duoc": sorted(set(ids_ndcp_nd96) - set(hong))}
    finally:
        shutil.rmtree(tam, ignore_errors=True)


# ------------------------------------------------------------------ C11

RE_SKIP = re.compile(r"pytest\.skip\(|@pytest\.mark\.(skip|skipif|xfail)|pytest\.xfail\(|\b(it|describe|test)\.skip\(|\bxit\(|\bxdescribe\(")
RE_TAT = re.compile(r"#\s*noqa|#\s*type:\s*ignore|pragma:\s*no cover|eslint-disable|@ts-ignore|istanbul ignore")
RE_DO_DANG = re.compile(r"\bTODO\b|\bFIXME\b|NotImplementedError|except[^:\n]*:\s*pass\b")
RE_ASSERT_PY = re.compile(r"^\s*assert\b|pytest\.raises\(|\.assert\w*\(|self\.fail\(", re.M)
RE_ASSERT_JS = re.compile(r"\bassert(\.\w+)?\s*\(")
RE_TEST_PY = re.compile(r"^\s*def (test_\w+)", re.M)
NOI_DUOC_BO_QUA = {"tests/browser_helper.py"}  # chỗ duy nhất được gọi pytest.skip (không có trình duyệt)
# C11 (K2, siết quy tắc): tệp kiểm thử thêm sau mốc goc-project7 được bảo vệ từ mốc này — lần lưu Git cc4c57f, lượt
# cổng k1 đạt mọi tiêu chí máy (12/11/2026). Tệp có ở goc-project7 vẫn so với goc-project7.
MOC_BAO_VE_MOI = "cong-k1-dat"
# Ngoại lệ theo từng dòng: mỗi vi phạm được miễn phải có đúng một mục (tệp, loại, chi tiết nguyên văn) trỏ một ngoại lệ
# đã duyệt ở QUY-TAC mục 4 mà cột "Tệp · kiểm thử" nêu tệp đó. Riêng E-GD2-01 (đổi mã một lần) máy tự xác minh từng
# dòng: đổi mã cũ trong dòng của mốc bằng scripts/doi_ma.py phải ra đúng một dòng có trong tệp hiện tại.
TEP_NGOAI_LE_C11 = "tests/ngoai_le_c11.json"
MA_NGOAI_LE_DOI_MA = "E-GD2-01"


def ngoai_le_da_duyet(goc: Path = ROOT) -> list[dict]:
    s = (goc / "QUY-TAC.md").read_text(encoding="utf-8")
    m = re.search(r"## 4\..*?\n(.*?)(\n## |\Z)", s, re.S)
    hang = []
    for dong in (m.group(1) if m else "").splitlines():
        o = [x.strip() for x in dong.strip().strip("|").split("|")]
        if len(o) >= 7 and o[0] and not o[0].startswith("Mã") and not set(o[0]) <= set("-: "):
            hang.append({"ma": o[0], "tep": o[1], "nguoi_duyet": o[5],
                         "da_duyet": bool(o[5]) and "chờ" not in o[5].lower()})
    return hang


def doc_ngoai_le_dong(goc: Path = ROOT) -> list[dict]:
    p = goc / TEP_NGOAI_LE_C11
    return doc_json(p)["mien"] if p.exists() else []


def vi_pham_tep_kiem_thu(t: str, cu: str, moi: str | None, moc: str) -> list[dict]:
    """So một tệp kiểm thử với bản ở mốc: tệp bị xóa, mất hàm kiểm thử (từng hàm), số câu kiểm tra giảm, câu kiểm tra
    của bản mốc không còn nguyên văn (từng dòng). `moi` None = tệp không còn."""
    if moi is None:
        return [{"loai": "xoa-tep-kiem-thu", "tep": t, "chi_tiet": "tệp kiểm thử bị xóa", "moc": moc}]
    ra = []
    if t.endswith(".py"):
        for ham in sorted(set(RE_TEST_PY.findall(cu)) - set(RE_TEST_PY.findall(moi))):
            ra.append({"loai": "mat-ham-kiem-thu", "tep": t, "chi_tiet": ham, "moc": moc})
        re_cau = RE_ASSERT_PY
    elif t.endswith(".js"):
        re_cau = RE_ASSERT_JS
    else:
        return ra
    a_cu, a_moi = len(re_cau.findall(cu)), len(re_cau.findall(moi))
    if a_moi < a_cu:
        ra.append({"loai": "giam-cau-kiem-tra", "tep": t, "chi_tiet": f"{a_cu} → {a_moi}", "moc": moc})
    # Câu kiểm tra bị sửa hoặc bỏ (K1, M5): dòng kiểm tra của bản mốc phải còn nguyên văn
    dong_moi = {d.strip() for d in moi.splitlines()}
    for d in cu.splitlines():
        if re_cau.search(d) and d.strip() and d.strip() not in dong_moi:
            ra.append({"loai": "doi-cau-kiem-tra", "tep": t, "chi_tiet": d.strip(), "moc": moc})
    return ra


def chi_doi_ma(v: dict, dong_moi: set[str]) -> bool:
    """Câu kiểm tra của mốc goc-project7 chỉ khác vì đợt đổi mã E-GD2-01: đổi mã cũ thì ra đúng một dòng hiện có."""
    if v["loai"] != "doi-cau-kiem-tra":
        return False
    doi, so = nap_cong_cu("doi_ma").doi_trong_van_ban(v["chi_tiet"])
    return so > 0 and doi.strip() in dong_moi


def phan_xu_mien(vi_pham_tho: list[dict], ngoai_le: list[dict], dong_mien: list[dict], moc_goc: str,
                 dong_hien_tai: dict[str, set[str]]) -> tuple[list[dict], list[dict], list[dict]]:
    """Chia vi phạm thô thành (vi phạm, được miễn, mục miễn không còn dùng). Miễn theo từng dòng: E-GD2-01 tự xác
    minh; các ngoại lệ khác cần một mục khớp đúng (tệp, loại, chi tiết) trong tests/ngoai_le_c11.json, ngoại lệ đã
    duyệt và cột "Tệp · kiểm thử" của ngoại lệ nêu tệp đó."""
    duyet = {h["ma"]: h for h in ngoai_le if h["da_duyet"]}
    da_dung: set[int] = set()
    vi_pham, mien = [], []

    def tim(v: dict) -> str | None:
        h = duyet.get(MA_NGOAI_LE_DOI_MA)
        if v.get("moc") == moc_goc and h and v["tep"] in h["tep"] \
                and chi_doi_ma(v, dong_hien_tai.get(v["tep"], set())):
            return MA_NGOAI_LE_DOI_MA + " (máy xác minh: chỉ đổi mã)"
        for i, m in enumerate(dong_mien):
            if (m.get("tep"), m.get("loai"), m.get("chi_tiet")) == (v["tep"], v["loai"], v["chi_tiet"]):
                h = duyet.get(m.get("ngoai_le"))
                if h and v["tep"] in h["tep"]:
                    da_dung.add(i)
                    return m["ngoai_le"]
        return None

    for v in vi_pham_tho:
        m = tim(v)
        (mien if m else vi_pham).append({**v, "chi_tiet": v["chi_tiet"][:300], **({"ngoai_le": m} if m else {})})
    return vi_pham, mien, [m for i, m in enumerate(dong_mien) if i not in da_dung]


def kiem_san(moc: str, moc_moi: str = MOC_BAO_VE_MOI, goc: Path = ROOT) -> dict:
    ngoai_le = ngoai_le_da_duyet(goc)
    duyet = {h["ma"]: h for h in ngoai_le if h["da_duyet"]}
    tho: list[dict] = []
    vi_pham_khac, canh_bao, mien_khac = [], [], []
    dong_hien_tai: dict[str, set[str]] = {}

    # 1) tệp kiểm thử: tệp có ở goc-project7 so với goc-project7; tệp thêm sau đó so với mốc bảo vệ mới
    tep_moc = [t for t in git("ls-tree", "-r", "--name-only", moc, "tests/").splitlines() if t]
    try:
        tep_moc_moi = [t for t in git("ls-tree", "-r", "--name-only", moc_moi, "tests/").splitlines()
                       if t and t not in set(tep_moc)]
    except KhongChayDuoc:
        tep_moc_moi = []
        vi_pham_khac.append({"loai": "chua-co-moc-bao-ve", "tep": "tests/", "chi_tiet": f"không có mốc Git {moc_moi}"})
    for m, ds in ((moc, tep_moc), (moc_moi, tep_moc_moi)):
        for t in ds:
            if not (t.endswith(".py") or t.endswith(".js")):
                continue
            p = goc / t
            moi = p.read_text(encoding="utf-8", errors="replace") if p.exists() else None
            dong_hien_tai[t] = {d.strip() for d in (moi or "").splitlines()}
            tho += vi_pham_tep_kiem_thu(t, git("show", f"{m}:{t}"), moi, m)

    # 2) dòng thêm mới: bỏ qua, tắt kiểm tra, mã dở
    diff = git("diff", "--unified=0", "--no-color", moc, "--", "scripts", "tests", "docs/js", "mkdocs.yml")
    tep_hien = ""
    them: list[tuple[str, str]] = []
    for dong in diff.splitlines():
        if dong.startswith("+++ "):
            tep_hien = dong[6:] if dong.startswith("+++ b/") else ""
        elif dong.startswith("+") and not dong.startswith("+++") and tep_hien:
            them.append((tep_hien, dong[1:]))
    chua_theo_doi = [t for t in git("ls-files", "--others", "--exclude-standard",
                                    "scripts", "tests", "docs/js").splitlines() if t]
    for t in chua_theo_doi:
        canh_bao.append({"loai": "tep-chua-luu-git", "tep": t})
        for d in (goc / t).read_text(encoding="utf-8", errors="replace").splitlines():
            them.append((t, d))
    for tep, d in them:
        if tep == "scripts/kiem_cong.py":  # chính máy kiểm chứa các mẫu tìm kiếm
            continue
        if tep.startswith("tests/") and RE_SKIP.search(d) and tep not in NOI_DUOC_BO_QUA:
            tho.append({"loai": "them-bo-qua", "tep": tep, "chi_tiet": d.strip()})
        if RE_TAT.search(d):
            tho.append({"loai": "tat-kiem-tra", "tep": tep, "chi_tiet": d.strip()})
        if RE_DO_DANG.search(d):
            tho.append({"loai": "ma-do-dang", "tep": tep, "chi_tiet": d.strip()})

    # 3) bảng ngưỡng của QUY-TAC.md không được mất dòng nào: C, H so với mốc quy-tac-gd1; A, B so với mốc bảo vệ mới
    #    (bỏ tiêu chí A, B chỉ được khi một ngoại lệ đã duyệt nêu QUY-TAC và mã tiêu chí ở cột "Tệp · kiểm thử").
    qt_moi = (goc / "QUY-TAC.md").read_text(encoding="utf-8")
    for moc_qt, mau in (("quy-tac-gd1", r"C\d+|H\d+"), (moc_moi, r"A\d+|B\d+")):
        try:
            qt_cu = git("show", f"{moc_qt}:QUY-TAC.md")
        except KhongChayDuoc:
            canh_bao.append({"loai": "chua-co-moc-quy-tac", "tep": "QUY-TAC.md", "chi_tiet": moc_qt})
            continue
        cu, moi = hang_tieu_chi(qt_cu, mau), hang_tieu_chi(qt_moi, mau)
        for ma in cu:
            if ma not in moi:
                bo = [h["ma"] for h in duyet.values() if "QUY-TAC" in h["tep"] and re.search(rf"\b{ma}\b", h["tep"])]
                (mien_khac if bo else vi_pham_khac).append({"loai": "xoa-tieu-chi", "tep": "QUY-TAC.md", "chi_tiet": ma,
                                                            **({"ngoai_le": bo[0]} if bo else {})})
            elif cu[ma] != moi[ma]:
                canh_bao.append({"loai": "doi-tieu-chi-can-xem", "tep": "QUY-TAC.md", "chi_tiet": moi[ma][:160]})

    vi_pham, mien, thua = phan_xu_mien(tho, ngoai_le, doc_ngoai_le_dong(goc), moc, dong_hien_tai)
    for m in thua:
        canh_bao.append({"loai": "ngoai-le-c11-khong-con-dung", "tep": m.get("tep"),
                         "chi_tiet": str(m.get("chi_tiet"))[:160]})
    vi_pham += vi_pham_khac
    return {"ok": not vi_pham, "vi_pham": vi_pham, "duoc_mien_theo_ngoai_le": mien + mien_khac,
            "canh_bao": canh_bao, "ngoai_le": ngoai_le,
            "moc": {"tep_co_o_moc_goc": moc, "tep_them_sau": moc_moi, "so_tep_bao_ve_moi": len(tep_moc_moi)}}


def hang_tieu_chi(s: str, mau: str) -> dict[str, str]:
    return {m.group(1): m.group(0) for m in re.finditer(rf"^\| ({mau}) \|.*$", s, re.M)}


# ------------------------------------------------------------------ C12 (D8 phần B, chỉ cổng nhanh)

def kieu_xuong_dong(b: bytes) -> str | None:
    """'LF', 'CRLF' hoặc 'trộn'; None khi tệp nhị phân hay không có dòng nào kết thúc."""
    if b"\0" in b[:8000]:
        return None
    crlf = b.count(b"\r\n")
    lf = b.count(b"\n") - crlf
    if crlf and lf:
        return "trộn"
    return "CRLF" if crlf else "LF" if lf else None


def git_byte(goc: Path, *args: str) -> bytes:
    """Như git() nhưng trả byte: chế độ chữ của subprocess đổi CRLF thành LF."""
    p = subprocess.run(["git", *args], cwd=str(goc), capture_output=True, timeout=120)
    if p.returncode != 0:
        raise KhongChayDuoc(f"git {' '.join(args)} lỗi: {p.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return p.stdout


def kiem_xuong_dong(goc: Path = ROOT) -> dict:
    """C12 (D8): tệp đã sửa so với HEAD phải giữ kiểu xuống dòng của bản trong Git. Miễn tệp có thuộc tính `eol` mà bản
    trong Git là LF: Git tự đưa về LF lúc lưu. Bản trong Git là CRLF thì không miễn dù có `eol` — với
    `* text=auto eol=lf` Git không chuẩn hóa tệp đã lưu CRLF, ghi lại thành LF vẫn ra diff cả tệp."""
    sua = [t.decode("utf-8") for t in
           git_byte(goc, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=M", "HEAD").split(b"\0") if t]
    lech, mien = [], []
    for t in sua:
        p = goc / t
        if p.is_symlink() or not p.is_file():
            continue
        cu, moi = kieu_xuong_dong(git_byte(goc, "cat-file", "blob", f"HEAD:{t}")), kieu_xuong_dong(p.read_bytes())
        if cu is None or moi is None or cu == moi:
            continue
        eol = git_byte(goc, "check-attr", "-z", "eol", "--", t).split(b"\0")[2].decode("utf-8")
        (mien if cu == "LF" and eol in ("lf", "crlf") else lech).append(
            {"tep": t, "trong_git": cu, "tren_dia": moi, "eol": eol})
    bc: dict = {"so_tep_da_sua": len(sua), "tep_lech": lech, "tep_mien_theo_eol": mien}
    if lech:
        bc["ly_do"] = "kiểu xuống dòng khác bản trong Git: " + "; ".join(
            f"{x['tep']} (Git {x['trong_git']}, trên đĩa {x['tren_dia']})" for x in lech)
    return tieu_chi("C12", "Kiểu xuống dòng của tệp đã sửa giữ như bản trong Git",
                    "0 tệp đã sửa khác kiểu xuống dòng (trừ tệp có thuộc tính eol, bản trong Git là LF)",
                    KHONG_DAT if lech else DAT, bc)


# ------------------------------------------------------------------ H1

def kiem_tay() -> dict:
    p = ROOT / "kiem-tay" / "gd1-30-lien-ket.json"
    if not p.exists():
        return {"ket_qua": CHUA_KIEM, "ly_do": f"chưa có {p.relative_to(ROOT).as_posix()}"}
    d = doc_json(p)
    ds = d.get("ket_qua", [])
    sai = [x for x in ds if not x.get("dung")]
    ok = len(ds) == 30 and not sai
    return {"ket_qua": DAT if ok else KHONG_DAT, "so_lien_ket": len(ds), "so_sai": len(sai),
            "nguoi_kiem": d.get("nguoi_kiem"), "ngay": d.get("ngay")}


# ------------------------------------------------------------------ GĐ2a (QUY-TAC.md mục 3a)

GIAI_DOAN = ("1", "2a", "2b")
MOC_GD2A = "cong-gd1-dat"
# Công cụ mới của GĐ2a → tệp kiểm thử đột biến. Công cụ mới trong scripts/ không có ở đây thì A6 không đạt.
CONG_CU_MOI = {
    "scripts/kiem_bundle.py": "tests/test_kiem_bundle.py",
    "scripts/kiem_bao_mat.py": "tests/test_kiem_bao_mat.py",
    "scripts/sinh_tinh_trang.py": "tests/test_sinh_tinh_trang.py",
    "docs/js/legal_ai.js": "tests/test_canh_bao_ai.js",
    "scripts/kiem_cong.py": "tests/test_kiem_cong_gd.py",
    # L4a
    "scripts/thu_vien.py": "tests/test_ma_k1.py",
    "scripts/doi_ma.py": "tests/test_doi_ma.py",
    "scripts/sinh_registry.py": "tests/test_sinh_registry.py",
    "tests/thu_vien_tam.py": "tests/test_doi_ma.py",
    # L4b
    "scripts/hieu_luc.py": "tests/test_hieu_luc_tai_ngay.py",
    # L6a
    "scripts/so_tu_dong.py": "tests/test_so_tu_dong.py",
    "scripts/ingest.py": "tests/test_nap_nhom_2_3.py",
    # Chuyển tệp thô
    "scripts/chuyen_doi_tep.py": "tests/test_chuyen_doi_tep.py",
    # L6c
    "scripts/tra_cuu.py": "tests/test_tra_cuu.py",
    "scripts/kiem_phieu.py": "tests/test_kiem_phieu.py",
    # Đ4 (rà soát 08/11/2026)
    "scripts/tim_dieu.py": "tests/test_tim_dieu.py",
    # L6d phần 2 (A3 ý 1, 3, 7)
    "scripts/render_a3.py": "tests/test_trang_a3.py",
    # K3b N1: bảng tình trạng hiệu lực dùng chung
    "scripts/bang_tinh_trang.py": "tests/test_bang_tinh_trang.py",
    # K3b N2: một lõi tìm — ô «Tìm Điều» trên web (kiểm thử ngang hàng với tim_dieu.py, có đột biến)
    "docs/js/loi_tim.js": "tests/test_loi_tim.py",
    "docs/js/tim_dieu_web.js": "tests/test_loi_tim.py",
    # Đ3 (rà soát 08/11/2026): thước đo Điều đích lọt ngữ cảnh, cổng GĐ2b B8
    "scripts/do_dieu_dich.py": "tests/test_do_dieu_dich.py",
    # K2: nhóm kiểm thử mở trình duyệt (C6 mới, E-K2-01)
    "scripts/nhom_trinh_duyet.py": "tests/test_nhom_trinh_duyet.py",
    # K4: máy chủ MCP tra cứu (tim_dieu, tra_cuu) — kiểm thử ngang hàng với công cụ dòng lệnh, có đột biến
    "scripts/may_chu_mcp.py": "tests/test_may_chu_mcp.py",
    # L7: đọc, kiểm dạng hieu-luc-rieng.yaml (KHO-02 1.11.0 mục 14, QD-HT-66)
    "scripts/hieu_luc_rieng.py": "tests/test_hieu_luc_rieng.py",
    # 09/12/2026 (lỗi lặp n3e, b8n2d): tệp cổng đợi máy rảnh trước khi chạy máy kiểm
    "scripts/cho_may_ranh.py": "tests/test_cho_may_ranh.py",
    # G3A (14/12/2026, kế hoạch ke-hoach-G3A.md bản 3): khung máy GĐ3 — chưa mở GĐ3
    "scripts/luoc_do_gd3.py": "tests/test_luoc_do_gd3.py",
    "scripts/kiem_ho_so.py": "tests/test_kiem_ho_so.py",
    "scripts/dau_vet.py": "tests/test_dau_vet.py",
    "scripts/kiem_tinh_huong.py": "tests/test_kiem_tinh_huong.py",
    "scripts/kiem_phieu_gd3.py": "tests/test_kiem_phieu_gd3.py",
    # D2 (17/12/2026): chụp, kiểm bản chụp thư viện văn bản (tests/nen/thu-vien.lock)
    "scripts/ban_chup_thu_vien.py": "tests/test_ban_chup_thu_vien.py",
}
TEP_CA_A4 = "tests/ca_tai_ngay_a4.json"
TEP_KHOA_A4 = "tests/ca_tai_ngay_a4_khoa.json"
# Ca A4 viết mù theo thẻ thư viện tại mốc cong-gd2a-dat; từ PĐX-2026-018 (đợt T1) thẻ thư viện đổi nên A4 đọc bản chụp này
# (anh Dũng chọn 27/10/2026). Mã băm từng thẻ khóa ở MANIFEST-SHA256.txt.
THU_MUC_THE_A4 = "tests/the_gd2a"
# Ca B3 (GĐ2b) viết mù trên bản chụp thẻ và bảng sửa đổi ngày 03/11/2026; mã băm từng tệp khóa ở MANIFEST-SHA256.txt.
TEP_CA_B3 = "tests/ca_tai_ngay_b3.json"
# Ca hiệu lực riêng (L7, 20/11/2026): viết mù trên bản chụp B3 + bảng hiệu lực riêng kiểm thử; B3 chạy cả bộ này.
TEP_CA_HLR = "tests/ca_tai_ngay_hlr.json"
TEP_KHOA_HLR = "tests/ca_tai_ngay_hlr_khoa.json"
THU_MUC_BAN_CHUP_HLR = "tests/the_l7_hlr"
TEP_KHOA_B3 = "tests/ca_tai_ngay_b3_khoa.json"
THU_MUC_BAN_CHUP_B3 = "tests/the_gd2b_b3"
# Ca bộ sáu (N1 (d), anh Dũng duyệt 25/11/2026): 19 ca viết mù trên bản chụp N1 (thẻ + 7 bảng sửa đổi), khóa ở 9c78fcc.
TEP_CA_B6 = "tests/ca_tai_ngay_b6.json"
TEP_KHOA_B6 = "tests/ca_tai_ngay_b6_khoa.json"
THU_MUC_BAN_CHUP_B6 = "tests/the_b6"
SO_CA_B6 = 19
RE_TEN_DOT_BIEN = re.compile(r"dot_bien|đột biến", re.I)


def nap_cong_cu(ten: str):
    """Nạp công cụ cùng thư mục với máy kiểm này (không nạp từ cây đang kiểm, không ghi gì vào cây đó)."""
    tm = str(Path(__file__).resolve().parent)
    if tm not in sys.path:
        sys.path.insert(0, tm)
    return __import__(ten)


def dat_ngay_tra_cua_luot(moi_truong: dict) -> None:
    """S10 (K3, 13/11/2026): một ngày tra cho cả lượt cổng — đặt LEGAL_NGAY_TRA trước mọi lần dựng (C1, C10) và pytest
    (C6), ghi vào báo cáo. Ngày tra quyết định đích của dẫn chiếu «Luật X» không số hiệu (QUY-TAC mục 1.5); trước đây
    mỗi lần dựng tự lấy «hôm nay» và không nơi nào giữ lại."""
    moi_truong["ngay_tra"], moi_truong["nguon_ngay_tra"] = nap_cong_cu("citation_engine").chon_ngay_tra(None)
    os.environ["LEGAL_NGAY_TRA"] = moi_truong["ngay_tra"]


def duong_ra_mac_dinh(gd: str, nhanh: bool = False) -> Path:
    return ROOT / "data" / "reports" / f"cong_gd{gd}{'_nhanh' if nhanh else ''}.json"


# Phần người kiểm (K2, E-K2-03): anh Dũng kiểm tay; không vào kết luận phần máy, vào kết luận chung của giai đoạn.
NGUOI_KIEM = ("H1", "B4")
# Cổng nhanh (E-K2-02) không chạy các tiêu chí này; C6 chỉ chạy phần không mở trình duyệt.
KHONG_CHAY_NHANH = {"C10": "cổng nhanh dựng 1 lần, không so hai lần dựng",
                    "B5": "đo thời gian mở trang cần trình duyệt thật"}
LOI_NHAN_CONG_NHANH = ("CỔNG NHANH — chỉ để kiểm sau mỗi lần sửa. KHÔNG dùng để chốt đợt, nhập thư viện hay đóng giai "
                       "đoạn: những việc đó cần cổng đầy đủ.")


def la_tieu_chi_may(x: dict) -> bool:
    return x["ma"][0] in "CAB" and x["ma"] not in NGUOI_KIEM


def ket_luan(tc: list[dict]) -> bool:
    """Phần máy đạt khi mọi tiêu chí máy (C…, A…, B… trừ B4) ĐẠT; CHƯA KIỂM là chưa đạt. H1, B4 là người kiểm."""
    may = [x for x in tc if la_tieu_chi_may(x)]
    return bool(may) and all(x["ket_qua"] == DAT for x in may)


def ket_luan_nguoi_kiem(tc: list[dict]) -> str:
    """ĐẠT khi mọi tiêu chí người kiểm có trong lượt đều ĐẠT; có cái KHÔNG ĐẠT → KHÔNG ĐẠT; còn lại CHƯA KIỂM."""
    nk = [x for x in tc if x["ma"] in NGUOI_KIEM]
    if any(x["ket_qua"] == KHONG_DAT for x in nk):
        return KHONG_DAT
    return DAT if nk and all(x["ket_qua"] == DAT for x in nk) else CHUA_KIEM


def tong_hop(tc: list[dict], gd: str, nhanh: bool) -> dict:
    """Kết luận của lượt cổng và mã thoát. Cổng đầy đủ: phần máy, phần người kiểm, kết luận chung (chỉ ĐẠT khi cả hai
    phần đạt); mã thoát theo phần máy. Cổng nhanh: chỉ 'kết quả cổng nhanh' (mọi tiêu chí máy đã chạy đều ĐẠT), không
    có kết luận phần máy hay kết luận giai đoạn; mã thoát theo kết quả cổng nhanh."""
    nk = ket_luan_nguoi_kiem(tc)
    if nhanh:
        da_chay = [x for x in tc if la_tieu_chi_may(x) and x["ma"] not in KHONG_CHAY_NHANH]
        dat = bool(da_chay) and all(x["ket_qua"] == DAT for x in da_chay)
        return {"che_do": "nhanh", "ket_luan_may": "KHÔNG ÁP DỤNG (cổng nhanh)",
                "ket_luan_nhanh": DAT if dat else KHONG_DAT, "ket_luan_nguoi_kiem": nk,
                "ket_luan_chung": "KHÔNG ÁP DỤNG (cổng nhanh)",
                "khong_chay_o_cong_nhanh": dict(KHONG_CHAY_NHANH),
                "ma_thoat": 0 if dat else 1}
    may = ket_luan(tc)
    chung = DAT if may and nk == DAT else "CHƯA ĐẠT"
    return {"che_do": "day_du", "ket_luan_may": DAT if may else KHONG_DAT, "ket_luan_nguoi_kiem": nk,
            "ket_luan_chung": chung, "ma_thoat": 0 if may else 1}


DONG_THIEU_TU_CAM = ("[LỖI] A5 CHƯA KIỂM vì thiếu --tu-cam: lệnh chạy cổng không truyền đường dẫn danh sách từ cấm "
                     "(chay-cong.bat và tam-cong\\mot-cong-nhanh-hang-doi.sh truyền sẵn). Chạy lại bằng một trong hai "
                     "lệnh đó; kết quả cổng nhanh không đạt chỉ vì A5 thì không phải lỗi của thay đổi.")


def thieu_tu_cam(tc: list[dict]) -> bool:
    """A5 CHƯA KIỂM do không nạp danh sách từ cấm (lặp 3 lần ở lệnh hàng đợi 17–18/12/2026: #21, câu 57, #26)."""
    return any(x["ma"] == "A5" and x["ket_qua"] == CHUA_KIEM and x.get("bang_chung", {}).get("tu_cam_da_nap") is False
               for x in tc)


def dong_ket_luan(th: dict, tc: list[dict], gd: str) -> list[str]:
    """Các dòng kết luận in cuối báo cáo. Cổng nhanh không in kết luận phần máy hay kết luận giai đoạn."""
    nk_chua = [f"{x['ma']} {x['ket_qua']}" for x in tc if x["ma"] in NGUOI_KIEM and x["ket_qua"] != DAT]
    if th["che_do"] == "nhanh":
        return [LOI_NHAN_CONG_NHANH,
                "Không chạy ở cổng nhanh: " + "; ".join(f"{m} ({l})" for m, l in KHONG_CHAY_NHANH.items())
                + "; C6 chỉ phần không mở trình duyệt.",
                *([DONG_THIEU_TU_CAM] if thieu_tu_cam(tc) else []),
                f"Kết quả cổng nhanh: {th['ket_luan_nhanh']}"]
    return [f"Kết luận phần máy: {th['ket_luan_may']}",
            f"Phần người kiểm ({', '.join(NGUOI_KIEM)}): {th['ket_luan_nguoi_kiem']}"
            + (f" — {', '.join(nk_chua)}" if nk_chua else ""),
            f"Kết luận chung GĐ{gd}: {th['ket_luan_chung']}"
            + ("" if th["ket_luan_chung"] == DAT else " (cần cả phần máy và phần người kiểm đạt)")]


def thu_tu(x: dict):
    return ({"C": 0, "H": 1, "A": 2, "B": 3}.get(x["ma"][0], 4), int(x["ma"][1:]))


def a1_gd1_doc_thu_vien(goc: Path = ROOT) -> dict:
    """A1: đường ống đọc tệp gốc từ thư viện: ingest_rules.json có khóa thu_vien.duong_dan; mỗi văn bản trong
    metadata.json có data/documents/<doc_id>.json ghi nguon_tep.nguon == "thu_vien" và sha256 khớp metadata.
    Phần "C1–C11 vẫn đạt" bỏ ở K2 (E-K2-04): C1–C11 nằm trong cùng lượt và đã vào kết luận phần máy."""
    try:
        quy = doc_json(goc / "data" / "config" / "ingest_rules.json")
    except (OSError, ValueError):
        quy = {}
    tv = quy.get("thu_vien") if isinstance(quy, dict) else None
    thu_vien = isinstance(tv, dict) and bool(tv.get("duong_dan"))
    try:
        meta = doc_json(goc / "data" / "config" / "metadata.json")
    except (OSError, ValueError):
        meta = {}
    van_ban_khong_tu_thu_vien, thieu_tep = [], []
    for did, m in (meta.items() if isinstance(meta, dict) else []):
        try:
            d = doc_json(goc / "data" / "documents" / f"{did}.json")
        except (OSError, ValueError):
            thieu_tep.append(did)
            continue
        nt = d.get("nguon_tep") or {}
        if nt.get("nguon") != "thu_vien" or nt.get("sha256") != m.get("sha256") or nt.get("cac_phan") != m.get("tep_doc"):
            van_ban_khong_tu_thu_vien.append(did)
    bc = {"khoa_thu_vien": thu_vien, "so_van_ban": len(meta),
          "van_ban_khong_tu_thu_vien": van_ban_khong_tu_thu_vien, "thieu_canonical_json": thieu_tep}
    if not thu_vien:
        kq, bc["ly_do"] = CHUA_KIEM, "ingest_rules.json chưa có khóa thu_vien.duong_dan (đường ống chưa đọc thư viện)"
    elif not meta or thieu_tep:
        kq, bc["ly_do"] = CHUA_KIEM, "thiếu metadata.json hoặc data/documents/*.json — chạy build_all.py --clean"
    elif van_ban_khong_tu_thu_vien:
        kq, bc["ly_do"] = KHONG_DAT, "canonical JSON không ghi nguồn thư viện hoặc sha256 lệch metadata"
    else:
        kq = DAT
    return tieu_chi("A1", "Đường ống đọc văn bản từ thư viện",
                    "khóa thu_vien; mọi canonical JSON ghi nguồn thư viện, sha256 khớp", kq, bc)


def kiem_thu_dot_bien_dat(ket_qua_py: list[dict], tep_test: str) -> dict:
    """Các kiểm thử tên có 'dot_bien' của một tệp kiểm thử: số ca và ca không đạt qua mọi lần chạy pytest."""
    mod = tep_test[len("tests/"):-3]
    cua_tep = [{t: v for t, v in kq.items() if mod in t.split("::")[0].split(".") and RE_TEN_DOT_BIEN.search(t)}
               for kq in ket_qua_py]
    so = [len(x) for x in cua_tep]
    hong = sorted({t for x in cua_tep for t, v in x.items() if v != "passed"})
    return {"tep": tep_test, "so_ca_dot_bien_moi_lan": so, "khong_dat": hong,
            "ok": bool(so) and min(so) > 0 and not hong}


def a2_registry_khop_the(ket_qua_py: list[dict], goc: Path = ROOT) -> dict:
    """A2: registry.json, metadata.json bằng đúng bản sinh từ thẻ thư viện (sinh_registry.py --kiem) và các ca đột biến
    của tests/test_sinh_registry.py đạt ở mọi lần chạy."""
    ten, nguong = "registry.json, metadata.json khớp thẻ văn bản", "100% khớp; kiểm thử đột biến bị bắt"
    sr = nap_cong_cu("sinh_registry")
    try:
        bc = sr.kiem(goc / "data" / "config")
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi("A2", ten, nguong, KHONG_DAT, {"ly_do": f"sinh_registry.kiem lỗi: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_sinh_registry.py")
    kq = DAT if bc.get("khop") and db["ok"] else KHONG_DAT
    return tieu_chi("A2", ten, nguong, kq, {"sinh_registry": bc, "dot_bien": db})


def a3_the_van_ban(goc: Path = ROOT) -> dict:
    """A3: mỗi văn bản trong kho ngữ liệu có thẻ đủ trường, sha256 trong thẻ khớp tệp gốc, bac_nguon ghi theo nguồn
    đã đối chiếu (nguon_tep nêu việc đối chiếu)."""
    ten, nguong = "Thẻ văn bản đủ trường, sha256 khớp tệp, bac_nguon theo nguồn đã đối chiếu", "mọi văn bản trong kho ngữ liệu"
    tv = nap_cong_cu("thu_vien")
    try:
        meta = doc_json(goc / "data" / "config" / "metadata.json")
        cac_the = tv.doc_tat_ca_the(tv.doc_quy_tac(goc / "data" / "config" / "ingest_rules.json"))
    except Exception as exc:
        return tieu_chi("A3", ten, nguong, KHONG_DAT, {"ly_do": str(exc)})
    chi_tiet, loi = {}, []
    for did in meta:
        the = cac_the.get(did)
        if not the:
            loi.append(f"{did}: không có thẻ")
            continue
        d: dict = {"thieu_truong": tv.kiem_the(the)}
        tep = tv.tep_mang_sha256(the)
        d["co_tep_goc"] = tep is not None
        d["sha256_khop"] = tep is not None and sha256_tep(tep) == str(the.get("sha256", "")).lower()
        thu_muc = Path(the["_tep"]).parent
        d["cac_phan_lech"] = [ten for ten, bam in tv.bam_cac_phan(the).items()
                              if not (thu_muc / ten).is_file() or sha256_tep(thu_muc / ten) != bam.lower()]
        d["bac_nguon"] = str(the.get("bac_nguon", ""))
        d["da_doi_chieu"] = "đối chiếu" in str(the.get("nguon_tep", "")).lower()
        d["ngay_kiem_tra"] = str(the.get("ngay_kiem_tra", ""))
        if d["thieu_truong"]:
            loi.append(f"{did}: thẻ sai {d['thieu_truong']}")
        if not d["sha256_khop"]:
            loi.append(f"{did}: sha256 không khớp tệp gốc")
        if d["cac_phan_lech"]:
            loi.append(f"{did}: sha256_cac_phan không khớp {d['cac_phan_lech']}")
        if d["bac_nguon"] not in {str(i) for i in range(1, 8)}:
            loi.append(f"{did}: bac_nguon {d['bac_nguon']!r} không hợp lệ")
        if not d["da_doi_chieu"]:
            loi.append(f"{did}: nguon_tep không ghi việc đối chiếu")
        if not d["ngay_kiem_tra"]:
            loi.append(f"{did}: thiếu ngay_kiem_tra")
        chi_tiet[did] = d
    kq = DAT if meta and not loi else KHONG_DAT
    return tieu_chi("A3", ten, nguong, kq, {"so_van_ban": len(meta), "van_ban": chi_tiet, "loi": loi})


def sha256_tep(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def a_chua_lam(ma: str, ten: str, nguong: str, buoc: str) -> dict:
    return tieu_chi(ma, ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có máy kiểm — làm ở {buoc}"})


def kiem_ban_chup_the_a4(thu_muc: Path) -> list[str]:
    """So mọi thẻ trong bản chụp A4 với MANIFEST-SHA256.txt: thiếu, thừa hoặc lệch mã băm → lỗi."""
    manifest = thu_muc / "MANIFEST-SHA256.txt"
    if not manifest.is_file():
        return [f"không có {manifest}"]
    ky_vong = {}
    for dong in manifest.read_text(encoding="utf-8").splitlines():
        if dong.strip():
            bam, ten = dong.split(maxsplit=1)
            ky_vong[ten.strip()] = bam.lower()
    thuc = {p.relative_to(thu_muc).as_posix(): sha256_tep(p) for p in thu_muc.rglob("*.md") if p.name != "GHI-CHU.md"}
    loi = [f"thiếu {t}" for t in sorted(set(ky_vong) - set(thuc))]
    loi += [f"thừa {t}" for t in sorted(set(thuc) - set(ky_vong))]
    loi += [f"lệch mã băm {t}" for t in sorted(set(ky_vong) & set(thuc)) if ky_vong[t] != thuc[t]]
    return loi


def a4_tai_ngay(ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """A4: 20 ca "tại ngày X" cấp văn bản — tệp ca khớp mã băm đã khóa (có người duyệt), máy (scripts/hieu_luc.py) trả
    đúng mọi trường so sánh ở 20/20 ca; các ca đột biến của tests/test_hieu_luc_tai_ngay.py đạt mọi lần chạy."""
    ten = "20 ca \"tại ngày X\" cấp văn bản, viết mù, khóa băm trước lần chạy đầu"
    nguong = "20/20 đạt; khóa băm khớp, có người duyệt; kiểm thử đột biến bị bắt"
    ca, khoa = goc / TEP_CA_A4, goc / TEP_KHOA_A4
    if not ca.exists() or not khoa.exists():
        return tieu_chi("A4", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_CA_A4} hoặc {TEP_KHOA_A4}"})
    hl = nap_cong_cu("hieu_luc")
    tv = nap_cong_cu("thu_vien")
    try:
        ban_chup = goc / THU_MUC_THE_A4 if (goc / THU_MUC_THE_A4).is_dir() else ROOT / THU_MUC_THE_A4
        loi_chup = kiem_ban_chup_the_a4(ban_chup)
        if loi_chup:
            raise ValueError("bản chụp thẻ A4 lệch MANIFEST-SHA256.txt: " + "; ".join(loi_chup))
        cac_the = tv.doc_tat_ca_the(tv.doc_quy_tac(goc / "data" / "config" / "ingest_rules.json"), goc=ban_chup, them=[])
        bc = hl.kiem_ca(ca, khoa, cac_the)
    except Exception as exc:
        return tieu_chi("A4", ten, nguong, KHONG_DAT, {"ly_do": f"hieu_luc.kiem_ca lỗi: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_hieu_luc_tai_ngay.py") if ket_qua_py is not None else None
    ok = bc["dat"] and (db is None or db["ok"])
    gon = {k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi")}
    gon["ca_sai"] = [c for c in bc["ca"] if not c["dung"]]
    gon["dot_bien"] = db
    if not ok:
        gon["ly_do"] = "; ".join(bc["loi"]) or f"{bc['so_dat']}/{bc['so_ca']} ca đúng"
    return tieu_chi("A4", ten, nguong, DAT if ok else KHONG_DAT, gon)


def a5_bao_mat(goc: Path = ROOT, tu_cam: Path | None = None) -> dict:
    kbm = nap_cong_cu("kiem_bao_mat")
    try:
        bc = kbm.quet(goc, None, tu_cam, [goc.parent])
    except kbm.KhongChayDuoc as exc:
        return tieu_chi("A5", "kiem_bao_mat.py 0 vi phạm", "0 vi phạm, đã nạp danh sách từ cấm", KHONG_DAT,
                        {"ly_do": str(exc)})
    gon = {k: bc[k] for k in ("so_tep_da_quet", "tu_cam_da_nap", "so_tu_cam", "so_vi_pham", "theo_quy_tac", "canh_bao")}
    gon["vi_pham"] = bc["vi_pham"][:30]
    if bc["so_vi_pham"]:
        kq = KHONG_DAT
    elif not bc["tu_cam_da_nap"]:
        kq, gon["ly_do"] = CHUA_KIEM, "chưa nạp danh sách từ cấm (--tu-cam hoặc LEGAL_TU_CAM)"
    else:
        kq = DAT
    return tieu_chi("A5", "kiem_bao_mat.py 0 vi phạm", "0 vi phạm, đã nạp danh sách từ cấm", kq, gon)


def a6_kiem_thu_dot_bien(ket_qua_py: list[dict], js: dict, tep_moi: list[str], goc: Path = ROOT,
                         cong_cu: dict | None = None) -> dict:
    """Mỗi công cụ mới có tệp kiểm thử chứa ca đột biến, và mọi kiểm thử của tệp đó đạt ở mọi lần chạy."""
    cong_cu = CONG_CU_MOI if cong_cu is None else cong_cu
    chi_tiet, loi = {}, []
    for tool, test in sorted(cong_cu.items()):
        d: dict = {"kiem_thu": test}
        if not (goc / tool).exists():
            loi.append(f"thiếu công cụ {tool}")
        p = goc / test
        if not p.exists():
            loi.append(f"thiếu kiểm thử {test}")
            chi_tiet[tool] = d
            continue
        s = p.read_text(encoding="utf-8", errors="replace")
        if not RE_TEN_DOT_BIEN.search(s):
            loi.append(f"{test} không có ca đột biến")
        if test.endswith(".py"):
            mod = test[len("tests/"):-3]
            cua_tep = [{t: v for t, v in kq.items() if mod in t.split("::")[0].split(".")} for kq in ket_qua_py]
            so = [len(x) for x in cua_tep]
            hong = sorted({t for x in cua_tep for t, v in x.items() if v != "passed"})
            co_dot_bien = sum(1 for t in (cua_tep[0] if cua_tep else {}) if RE_TEN_DOT_BIEN.search(t))
            d.update({"so_kiem_thu_moi_lan": so, "khong_dat": hong, "so_ca_dot_bien": co_dot_bien})
            if not so or min(so) == 0:
                loi.append(f"{test} không chạy trong pytest")
            if hong:
                loi.append(f"{test} có kiểm thử không đạt: {hong[:5]}")
            if co_dot_bien == 0:
                loi.append(f"{test} không có kiểm thử đột biến nào chạy")
        else:
            r = js.get(Path(test).name)
            d["node"] = r
            if not r or r.get("ma_thoat") != 0:
                loi.append(f"{test} không đạt khi chạy node")
        chi_tiet[tool] = d
    chua_dang_ky = sorted(t for t in tep_moi if t.startswith("scripts/") and t.endswith(".py") and t not in cong_cu)
    if chua_dang_ky:
        loi.append("công cụ mới chưa đăng ký kiểm thử đột biến (CONG_CU_MOI): " + ", ".join(chua_dang_ky))
    return tieu_chi("A6", "Mỗi công cụ mới có kiểm thử đột biến", "mọi công cụ mới có kiểm thử đột biến, đạt mọi lần chạy",
                    KHONG_DAT if loi else DAT, {"cong_cu": chi_tiet, "tep_moi_tu_moc": tep_moi, "loi": loi})


def tep_moi_tu_moc(moc: str = MOC_GD2A) -> list[str]:
    try:
        them = git("diff", "--name-only", "--diff-filter=A", moc, "--", "scripts", "docs/js").splitlines()
    except KhongChayDuoc:
        return []
    chua = git("ls-files", "--others", "--exclude-standard", "scripts", "docs/js").splitlines()
    return sorted({t for t in them + chua if t})


def tieu_chi_gd2a(ket_qua_py: list[dict], js: dict, a) -> list[dict]:
    """A1–A6. A7 (bundle khớp cây), A8 (TINH-TRANG khớp nguồn) bỏ ở K2 (E-K2-04): tệp cổng không còn đặt cây theo
    bundle — cổng chạy thẳng trên cây đã lưu Git sạch, bundle là bản sao lưu tạo sau khi cổng đạt; TINH-TRANG.md vẫn
    sinh tự động sau mỗi lượt cổng."""
    return [
        a1_gd1_doc_thu_vien(),
        a2_registry_khop_the(ket_qua_py),
        a3_the_van_ban(),
        a4_tai_ngay(ket_qua_py),
        a5_bao_mat(ROOT, Path(a.tu_cam) if a.tu_cam else None),
        a6_kiem_thu_dot_bien(ket_qua_py, js, tep_moi_tu_moc()),
    ]


# Khung cổng GĐ2b (QUY-TAC.md mục 3b, ke-hoach-L6.md mục 5): (mã, tiêu chí, ngưỡng, bước làm máy kiểm).
# B0 (gộp lại kết luận C, H, A) và B6 (nằm trọn trong A6: tra_cuu.py, kiem_phieu.py có trong CONG_CU_MOI) bỏ ở K2.
KHUNG_GD2B = (
    ("B1", "Văn bản mới qua Gate 1–4; đếm máy hai cách khớp; mẫu người kiểm", "100%", "L6b"),
    ("B2", "Mã nút trong mọi sua-doi.yaml có thật; anh duyệt bảng", "100%", "L6c"),
    ("B3", "Ca tại ngày X cấp điều khoản, viết mù, khóa băm", "≥ 20 ca, đạt hết", "L6c"),
    ("B4", "Kiểm tay theo cặp, mẫu phân tầng", "tổng max(60, 2 × số cặp lớn + 12) liên kết (mỗi cặp lớn 2); 0 sai (E-N2-07)", "L6d"),
    ("B5", "Kích thước chỉ mục, thời gian mở trang", "theo ngưỡng chốt ở L6b", "L6b"),
    ("B7", "Câu mở 8, 9, 13, 14, 22, 23; A3 ý 1, 3, 7", "mỗi việc có kiểm thử", "L6d"),
    ("B8", "Điều đích lọt ngữ cảnh trên các bộ câu hỏi kiểm đã khóa",
     "tim_dieu.py: bộ cũ 25/25, bộ mới ≥ 80%, bộ ba ≥ 15/16, bộ bốn ≥ 10/16, bộ năm ≥ 13/14, bộ sáu ≥ 19/22, "
     "bộ bảy ≥ 59/73; ô Tìm Điều cùng sàn và kiểm thử ngang hàng với tim_dieu.py đạt (E-K3-03); ngữ cảnh AI tùy chọn "
     "không tụt (E-K3-06): bộ cũ ≥ 20/25, bộ mới ≥ 12/13, bộ ba ≥ 13/16, bộ bốn ≥ 9/16, bộ năm ≥ 12/14, bộ sáu ≥ 16/22, "
     "bộ bảy ≥ 48/73 (E-N2-05, E-N2-10, E-N3-03)", "Đ3"),
)


NGUONG_CHI_MUC_BYTE = 10 * 1024 * 1024  # B5: anh Dũng chốt 01/11/2026
NGUONG_MO_TRANG_MS = 3000               # B5: trang nặng nhất mở ≤ 3 giây
NGUONG_MO_O_TIM_MS = 3000               # B5 (K3b, anh Dũng chọn 13/11/2026): mở ô tìm lần đầu → có kết quả ≤ 3 giây
SO_LAN_DO_TRANG = 5
# B5 (K3b, E-K3-04): chỉ mục của hai ô tìm — bắt buộc có, ≤ 10 MB, KHÔNG nạp sẵn trên trang (nạp khi mở ô)
CHI_MUC_B5 = ("js/search_index.js", "js/chi_muc_tim.js")
JSON_MKDOCS = "search/search_index.json"  # plugin search của MkDocs đã tắt — tệp này phải không còn
# Mỗi lần đo một ngữ cảnh mới: thời gian mở trang (loadEventEnd); rồi mở ô tìm Ctrl+K và ô «Tìm Điều» lần đầu, gõ câu,
# đo tới khi có kết quả (kể cả thời gian nạp chỉ mục).
MA_DO_TRANG = """import sys, json, statistics
from playwright.sync_api import sync_playwright
uri, n = sys.argv[1], int(sys.argv[2])
O_TIM = ("async () => { const t0 = performance.now(); window.openLegalSearchModal();"
         " const o = document.getElementById('legal-search-input');"
         " o.value = 'chủ trương đầu tư'; o.dispatchEvent(new Event('input', { bubbles: true }));"
         " for (let i = 0; i < 400 && !document.querySelector('.lsr-item'); i++) await new Promise(r => setTimeout(r, 25));"
         " return document.querySelector('.lsr-item') ? performance.now() - t0 : -1; }")
TIM_DIEU = ("async () => { const t0 = performance.now(); document.getElementById('tim-dieu-btn').click();"
            " const p = document.getElementById('tim-dieu-panel');"
            " p.querySelector('.td-cau').value = 'Thẩm quyền chấp thuận chủ trương đầu tư';"
            " p.querySelector('.td-nut-tim').click();"
            " for (let i = 0; i < 400 && !p.querySelector('.td-dieu'); i++) await new Promise(r => setTimeout(r, 25));"
            " return p.querySelector('.td-dieu') ? performance.now() - t0 : -1; }")
ms, o, td = [], [], []
with sync_playwright() as p:
    b = p.chromium.launch()
    for _ in range(n):
        c = b.new_context()
        g = c.new_page()
        g.goto(uri, wait_until="load")
        ms.append(g.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd"))
        o.append(g.evaluate(O_TIM))
        g.keyboard.press("Escape")
        td.append(g.evaluate(TIM_DIEU))
        c.close()
    b.close()
lon = lambda x: float("inf") if min(x) < 0 else max(x)
print(json.dumps({"max_ms": max(ms), "trung_vi_ms": statistics.median(ms), "o_tim_max_ms": lon(o),
                  "tim_dieu_max_ms": lon(td)}))
"""


def python_trinh_duyet() -> Path | None:
    """Python có Playwright: biến LEGAL_PORTAL_PYTHON, hoặc môi trường trình duyệt kiểm thử của dự án."""
    ung_vien = [os.environ.get("LEGAL_PORTAL_PYTHON") or "",
                str(Path(os.environ.get("LOCALAPPDATA", "")) / "he-thong-phap-ly-bds" / "trinh-duyet-venv"
                    / "Scripts" / "python.exe")]
    return next((Path(x) for x in ung_vien if x and Path(x).is_file()), None)


def do_mo_trang(trang: Path, so_lan: int = SO_LAN_DO_TRANG) -> dict:
    py = python_trinh_duyet()
    if py is None:
        raise KhongChayDuoc("không có Python kèm Playwright (đặt LEGAL_PORTAL_PYTHON)")
    kq = subprocess.run([str(py), "-I", "-c", MA_DO_TRANG, trang.as_uri(), str(so_lan)],
                        capture_output=True, text=True, timeout=300)
    if kq.returncode != 0:
        raise KhongChayDuoc(f"đo mở trang lỗi: {kq.stderr.strip()[-300:]}")
    return json.loads(kq.stdout.strip().splitlines()[-1])


def b5_chi_muc_mo_trang(goc: Path = ROOT, do=do_mo_trang) -> dict:
    """B5 (K3b, E-K3-04): chỉ mục của hai ô tìm (site/js) có, ≤ 10 MB; tệp chỉ mục MkDocs không còn; không trang nào
    nạp sẵn chỉ mục; trang nặng nhất mở ≤ 3 giây; nếu `do` trả số đo mở ô tìm (máy đo thật luôn trả) thì mỗi ô ≤ 3 giây."""
    ten = "Kích thước chỉ mục, thời gian mở trang"
    nguong = ("chỉ mục ≤ 10 MB, không nạp sẵn trên trang, không còn chỉ mục MkDocs; trang nặng nhất mở ≤ 3 giây; "
              "mở ô tìm lần đầu → có kết quả ≤ 3 giây")
    site = goc / "site"
    chi_muc = [site / x for x in CHI_MUC_B5]
    thieu = [str(x.relative_to(goc)) for x in chi_muc if not x.is_file()]
    trang = sorted(site.glob("*/*.html"), key=lambda x: -x.stat().st_size)
    if thieu or not trang:
        return tieu_chi("B5", ten, nguong, KHONG_DAT, {"ly_do": f"thiếu chỉ mục hoặc trang: {thieu or 'không có trang'}"})
    json_mk = site / JSON_MKDOCS
    kich_thuoc = {str(x.relative_to(goc)): x.stat().st_size for x in chi_muc + ([json_mk] if json_mk.is_file() else [])}
    nap_san = sorted(p.relative_to(site).as_posix() for p in site.rglob("*.html")
                     if re.search(r'<script[^>]+src="[^"]*js/(?:search_index|chi_muc_tim)\.js"',
                                  p.read_text(encoding="utf-8", errors="replace")))
    bc: dict = {"chi_muc_byte": kich_thuoc, "trang_nang_nhat": trang[0].name, "byte_trang_nang_nhat": trang[0].stat().st_size,
                "con_chi_muc_mkdocs": json_mk.is_file(), "trang_nap_san_chi_muc": nap_san}
    ok_muc = max(kich_thuoc.values()) <= NGUONG_CHI_MUC_BYTE and not json_mk.is_file() and not nap_san
    try:
        bc["mo_trang"] = do(trang[0])
    except KhongChayDuoc as exc:
        return tieu_chi("B5", ten, nguong, CHUA_KIEM, {**bc, "ly_do": str(exc)})
    ok_trang = bc["mo_trang"]["max_ms"] <= NGUONG_MO_TRANG_MS
    ok_o = all(bc["mo_trang"][k] <= NGUONG_MO_O_TIM_MS for k in ("o_tim_max_ms", "tim_dieu_max_ms") if k in bc["mo_trang"])
    bc.update({"chi_muc_dat": ok_muc, "mo_trang_dat": ok_trang, "mo_o_tim_dat": ok_o})
    return tieu_chi("B5", ten, nguong, DAT if ok_muc and ok_trang and ok_o else KHONG_DAT, bc)


def b1_van_ban_moi(goc: Path = ROOT) -> dict:
    """Mọi văn bản trong kho ngữ liệu qua Gate 1–4; đếm hai cách (số khai ↔ số máy dựng) khớp; ghi nhận mẫu người kiểm."""
    ten, nguong = "Văn bản mới qua Gate 1–4; đếm máy hai cách khớp; mẫu người kiểm", "100%"
    rp = goc / "data" / "reports"
    try:
        g = [doc_json(rp / f"gate{i}_report.json") for i in (1, 2, 3, 4)]
        khai = doc_json(goc / "data" / "config" / "cau_truc_van_ban.json")["van_ban"]
    except FileNotFoundError as exc:
        return tieu_chi("B1", ten, nguong, KHONG_DAT, {"ly_do": f"thiếu {exc.filename}"})
    docs = g[0].get("documents", {})
    loi = [f"Gate {i + 1} không đạt" for i in range(4) if g[i].get("passed") is not True]
    khong_khop, chua_xac_nhan, chua_ghi_chu = [], [], []
    for ma in sorted(khai):
        d = docs.get(ma)
        if d is None:
            loi.append(f"{ma} không có trong báo cáo Gate 1")
            continue
        c = d.get("checks", {})
        if not d.get("passed") or c.get("structural_counts", {}).get("status") != "PASS":
            khong_khop.append(ma)
        if khai[ma].get("counts_verified_by_human") is not True or c.get("human_verification", {}).get("status") != "PASS":
            chua_xac_nhan.append(ma)
        if "ghi_chu_kiem_dem" not in khai[ma]:
            chua_ghi_chu.append(ma)
    if khong_khop:
        loi.append(f"đếm hai cách không khớp: {khong_khop}")
    if chua_xac_nhan:
        loi.append(f"chưa xác nhận kiểm đếm: {chua_xac_nhan}")
    # Văn bản cũ (GĐ1) được kiểm tay từ trước; chỉ văn bản L6b trở đi bắt buộc có ghi chú kiểm đếm.
    co_ghi_chu = sorted(set(khai) - set(chua_ghi_chu))
    nguoi_kiem_tay = [m for m in co_ghi_chu if "Chưa có mẫu người kiểm tay" not in khai[m]["ghi_chu_kiem_dem"]]
    return tieu_chi("B1", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_van_ban": len(khai), "so_van_ban_ghi_chu_kiem_dem": len(co_ghi_chu),
                     "dem_hai_cach_khop": len(khai) - len(khong_khop),
                     "mau_nguoi_kiem_tay": nguoi_kiem_tay or "chưa có — anh Dũng giao Claude tự kiểm (01/11/2026)",
                     "loi": loi})


RE_NUT_SUA_DOI = re.compile(r'^\s*(?:-\s*)?nut(?:_moi)?:\s*"([^"]+)"', re.M)


def ma_nut_cua_van_ban(goc: Path) -> dict[str, set[str]]:
    """Mã nút có thật của từng văn bản trong kho ngữ liệu (data/documents/*.json)."""
    def di(o, tap):
        if isinstance(o, dict):
            if isinstance(o.get("id"), str):
                tap.add(o["id"])
            for v in o.values():
                di(v, tap)
        elif isinstance(o, list):
            for v in o:
                di(v, tap)
    ra: dict[str, set[str]] = {}
    for f in sorted((goc / "data" / "documents").glob("*.json")):
        tap: set[str] = set()
        di(doc_json(f), tap)
        ra[f.stem] = tap
    return ra


def b2_hieu_luc_rieng(kho: Path, co: dict[str, set[str]]) -> dict:
    """Phần hiệu lực riêng của B2 (L7): mọi hieu-luc-rieng.yaml của thư viện đúng dạng (hieu_luc_rieng.kiem_noi_dung:
    đủ trường, ngày, điều kiện, người duyệt, số phiếu), mọi mã nút (cột nut, can_cu) có thật trong kho ngữ liệu.
    Không có tệp nào là hợp lệ (mọi điều, khoản theo ngày chung)."""
    import yaml

    hlr = nap_cong_cu("hieu_luc_rieng")
    tep = hlr.cac_tep(kho / "van-ban-phap-luat")
    so_nut, nut_sai, ngoai_kho, loi_dang = 0, [], {}, []
    for f in tep:
        ten_bang = f.parent.name
        try:
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
        except Exception as exc:
            loi_dang.append(f"{ten_bang}: không đọc được YAML ({exc})")
            continue
        loi_dang += hlr.kiem_noi_dung(d, ten_bang)
        for r in (d.get(hlr.KHOA_DS) if isinstance(d, dict) else None) or []:
            for k in ("nut", "can_cu"):
                ma = str((r or {}).get(k) or "").strip() if isinstance(r, dict) else ""
                if not ma:
                    continue
                so_nut += 1
                van_ban = ma.split("::")[0]
                if van_ban not in co:
                    ngoai_kho.setdefault(van_ban, []).append(ma)
                elif ma not in co[van_ban]:
                    nut_sai.append(f"{ten_bang}: {ma}")
    loi = []
    if loi_dang:
        loi.append(f"hieu-luc-rieng.yaml sai dạng: {loi_dang}")
    if nut_sai:
        loi.append(f"hieu-luc-rieng.yaml có mã nút không có thật: {nut_sai}")
    if ngoai_kho:
        loi.append(f"hieu-luc-rieng.yaml của văn bản chưa vào kho ngữ liệu: {sorted(ngoai_kho)}")
    return {"so_tep": len(tep), "so_ma_nut": so_nut, "nut_khong_co_that": nut_sai,
            "van_ban_ngoai_kho_ngu_lieu": ngoai_kho, "loi_dang": loi_dang, "loi": loi}


def b2_ma_nut_sua_doi(kho: Path | None, goc: Path = ROOT) -> dict:
    """Mọi mã nút trong sua-doi.yaml (cột nut, nut_moi) có thật trong kho ngữ liệu; bảng có người duyệt và số phiếu.
    Từ L7 (20/11/2026) kiểm thêm mọi hieu-luc-rieng.yaml (b2_hieu_luc_rieng); tên, ngưỡng tiêu chí giữ nguyên."""
    ten, nguong = "Mã nút trong mọi sua-doi.yaml có thật; anh duyệt bảng", "100%"
    if kho is None or not (kho / "van-ban-phap-luat").is_dir():
        return tieu_chi("B2", ten, nguong, CHUA_KIEM, {"ly_do": "không có kho (--kho)"})
    co = ma_nut_cua_van_ban(goc)
    bang = sorted((kho / "van-ban-phap-luat").glob("*/1-qppl/*/sua-doi.yaml"))
    so_nut, nut_sai, ngoai_kho, chua_duyet = 0, [], {}, []
    for f in bang:
        txt = f.read_text(encoding="utf-8")
        ten_bang = f.parent.name
        if not re.search(r'^nguoi_duyet:\s*"\S', txt, re.M) or not re.search(r'^so_phieu:\s*"\S', txt, re.M):
            chua_duyet.append(ten_bang)
        for ma in RE_NUT_SUA_DOI.findall(txt):
            so_nut += 1
            van_ban = ma.split("::")[0]
            if van_ban not in co:
                ngoai_kho.setdefault(van_ban, []).append(ma)
            elif ma not in co[van_ban]:
                nut_sai.append(f"{ten_bang}: {ma}")
    loi = []
    if not bang:
        loi.append("không có sua-doi.yaml nào")
    if nut_sai:
        loi.append(f"mã nút không có thật: {nut_sai}")
    if ngoai_kho:
        loi.append(f"văn bản chưa vào kho ngữ liệu: {sorted(ngoai_kho)}")
    if chua_duyet:
        loi.append(f"bảng thiếu người duyệt hoặc số phiếu: {chua_duyet}")
    try:
        hlr = b2_hieu_luc_rieng(kho, co)
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        hlr = {"loi": [f"hieu_luc_rieng lỗi: {exc}"]}
    loi += hlr["loi"]
    return tieu_chi("B2", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_bang": len(bang), "so_ma_nut": so_nut, "nut_khong_co_that": nut_sai,
                     "van_ban_ngoai_kho_ngu_lieu": ngoai_kho, "bang_chua_duyet": chua_duyet,
                     "hieu_luc_rieng": hlr, "loi": loi})


def kiem_ban_chup_b3(thu_muc: Path, mau: tuple[tuple[str, str], ...] = (("the", "*.md"), ("sua-doi", "*.yaml"))
                     ) -> list[str]:
    """So mọi tệp the/*.md, sua-doi/*.yaml của bản chụp B3 (hoặc các thư mục `mau` của bản chụp khác, như
    hieu-luc-rieng/*.yaml của bản chụp L7) với MANIFEST-SHA256.txt: thiếu, thừa, lệch → lỗi."""
    manifest = thu_muc / "MANIFEST-SHA256.txt"
    if not manifest.is_file():
        return [f"không có {manifest}"]
    ky_vong = {}
    for dong in manifest.read_text(encoding="utf-8").splitlines():
        if dong.strip():
            bam, ten = dong.split(maxsplit=1)
            ky_vong[ten.strip().lstrip("*")] = bam.lower()
    thuc = {p.relative_to(thu_muc).as_posix(): sha256_tep(p)
            for tm, duoi in mau for p in sorted((thu_muc / tm).glob(duoi))}
    loi = [f"thiếu {t}" for t in sorted(set(ky_vong) - set(thuc))]
    loi += [f"thừa {t}" for t in sorted(set(thuc) - set(ky_vong))]
    loi += [f"lệch mã băm {t}" for t in sorted(set(ky_vong) & set(thuc)) if ky_vong[t] != thuc[t]]
    return loi


def b3_tai_ngay_dieu_khoan(ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """B3: ≥ 20 ca "tại ngày X" cấp điều khoản, nhiều ngày X — tệp ca và bản chụp khớp mã băm đã khóa (có người
    duyệt), máy (scripts/tra_cuu.py) trả đúng mọi trường so sánh ở mọi ca; ca đột biến của tests/test_tra_cuu.py
    đạt mọi lần chạy."""
    ten, nguong = "Ca tại ngày X cấp điều khoản, viết mù, khóa băm", "≥ 20 ca, đạt hết"
    ca, khoa, chup = goc / TEP_CA_B3, goc / TEP_KHOA_B3, goc / THU_MUC_BAN_CHUP_B3
    if not ca.exists() or not khoa.exists() or not chup.is_dir():
        return tieu_chi("B3", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_CA_B3}, {TEP_KHOA_B3} hoặc bản chụp"})
    tc_mod = nap_cong_cu("tra_cuu")
    try:
        loi_chup = kiem_ban_chup_b3(chup)
        k = json.loads(khoa.read_text(encoding="utf-8"))
        if sha256_tep(chup / "MANIFEST-SHA256.txt") != k.get("ban_chup_manifest_sha256"):
            loi_chup.append("MANIFEST-SHA256.txt khác mã băm đã khóa")
        if loi_chup:
            raise ValueError("bản chụp B3 lệch: " + "; ".join(loi_chup))
        _, hang, cac_the = tc_mod.doc_ban_chup(chup)
        cay = tc_mod.CayNut(goc / "data" / "documents")
        bc = tc_mod.kiem_ca(ca, khoa, cay, hang, cac_the)
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi("B3", ten, nguong, KHONG_DAT, {"ly_do": f"tra_cuu.kiem_ca lỗi: {exc}"})
    hlr = b3_hieu_luc_rieng(tc_mod, cay, hang, cac_the, goc)
    b6 = b3_bo_sau(tc_mod, cay, goc)
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_tra_cuu.py") if ket_qua_py is not None else None
    ok = bc["dat"] and hlr["dat"] and (b6 is None or b6["dat"]) and (db is None or db["ok"])
    gon = {k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi")}
    gon["so_ngay_x"] = len({c["ngay"] for c in bc["ca"] if "ngay" in c})
    gon["ca_sai"] = [c for c in bc["ca"] if not c["dung"]]
    gon["dot_bien"] = db
    gon["hieu_luc_rieng"] = hlr
    gon["bo_sau"] = b6
    if not ok:
        gon["ly_do"] = "; ".join([*bc["loi"], *hlr["loi"], *((b6 or {}).get("loi") or [])]) or (
            f"{(b6 or {}).get('so_dat', 0)}/{(b6 or {}).get('so_ca', 0)} ca bộ sáu đúng; " if b6 and not b6["dat"] else "") + (
            f"{bc['so_dat']}/{bc['so_ca']} ca B3 đúng, {hlr.get('so_dat', 0)}/{hlr.get('so_ca', 0)} ca hiệu lực riêng đúng")
    return tieu_chi("B3", ten, nguong, DAT if ok else KHONG_DAT, gon)


def b3_hieu_luc_rieng(tc_mod, cay, hang: list[dict], cac_the: dict, goc: Path = ROOT) -> dict:
    """Phần hiệu lực riêng của B3 (L7): 19 ca viết mù (tests/ca_tai_ngay_hlr_dac_ta.md) trên bản chụp B3 + bảng hiệu
    lực riêng kiểm thử; tệp ca, hai bản chụp khớp mã băm đã khóa (có người duyệt); máy trả đúng 7 trường mỗi ca.
    Thiếu bộ ca → không đạt (bộ ca đã khóa ở b5c54a0, không được mất)."""
    ca, khoa, chup = goc / TEP_CA_HLR, goc / TEP_KHOA_HLR, goc / THU_MUC_BAN_CHUP_HLR
    if not ca.exists() or not khoa.exists() or not chup.is_dir():
        return {"dat": False, "loi": [f"thiếu bộ ca hiệu lực riêng ({TEP_CA_HLR}, {TEP_KHOA_HLR}, {THU_MUC_BAN_CHUP_HLR})"]}
    try:
        loi = kiem_ban_chup_b3(chup, (("hieu-luc-rieng", "*.yaml"),))
        k = json.loads(khoa.read_text(encoding="utf-8"))
        if sha256_tep(chup / "MANIFEST-SHA256.txt") != k.get("ban_chup_hieu_luc_rieng_manifest_sha256"):
            loi.append("MANIFEST-SHA256.txt của bản chụp hiệu lực riêng khác mã băm đã khóa")
        if sha256_tep(goc / THU_MUC_BAN_CHUP_B3 / "MANIFEST-SHA256.txt") != k.get("ban_chup_manifest_sha256"):
            loi.append("MANIFEST-SHA256.txt của bản chụp B3 khác mã băm khóa của bộ ca hiệu lực riêng")
        if loi:
            return {"dat": False, "loi": ["bản chụp hiệu lực riêng lệch: " + "; ".join(loi)]}
        rieng = tc_mod.doc_rieng_ban_chup(chup, cac_the)
        bc = tc_mod.kiem_ca(ca, khoa, cay, hang, cac_the, tc_mod.SO_CA_HLR, rieng, tc_mod.TRUONG_SO_HLR)
    except Exception as exc:  # công cụ hỏng thì không đạt, không làm sập máy kiểm
        return {"dat": False, "loi": [f"tra_cuu.kiem_ca (hiệu lực riêng) lỗi: {exc}"]}
    return {**{k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi", "dat")},
            "ca_sai": [c for c in bc["ca"] if not c["dung"]]}


def b3_bo_sau(tc_mod, cay, goc: Path = ROOT) -> dict | None:
    """Phần bộ sáu của B3 (N1 (d), 25/11/2026): 19 ca viết mù (tests/ca_tai_ngay_b6_dac_ta.md) trên bản chụp N1
    tests/the_b6 (thẻ 9 văn bản N1 và văn bản liên quan, 7 bảng sửa đổi); tệp ca và bản chụp khớp mã băm đã khóa (có
    người duyệt); máy trả đúng mọi trường so sánh ở mọi ca. Cây không có bộ ca (thư mục tạm của kiểm thử cũ) → None;
    cây thật phải có — tests/test_kiem_cong_gd.py · test_b3_bo_sau_tren_cay_that_dat_19_ca bắt khi bị mất."""
    ca, khoa, chup = goc / TEP_CA_B6, goc / TEP_KHOA_B6, goc / THU_MUC_BAN_CHUP_B6
    if not ca.exists() and not khoa.exists() and not chup.exists():
        return None
    if not ca.exists() or not khoa.exists() or not chup.is_dir():
        return {"dat": False, "loi": [f"bộ ca bộ sáu thiếu tệp ({TEP_CA_B6}, {TEP_KHOA_B6}, {THU_MUC_BAN_CHUP_B6})"]}
    try:
        loi = kiem_ban_chup_b3(chup)
        k = json.loads(khoa.read_text(encoding="utf-8"))
        if sha256_tep(chup / "MANIFEST-SHA256.txt") != k.get("ban_chup_manifest_sha256"):
            loi.append("MANIFEST-SHA256.txt của bản chụp bộ sáu khác mã băm đã khóa")
        if loi:
            return {"dat": False, "loi": ["bản chụp bộ sáu lệch: " + "; ".join(loi)]}
        _, hang, cac_the = tc_mod.doc_ban_chup(chup)
        bc = tc_mod.kiem_ca(ca, khoa, cay, hang, cac_the, SO_CA_B6)
    except Exception as exc:  # công cụ hỏng thì không đạt, không làm sập máy kiểm
        return {"dat": False, "loi": [f"tra_cuu.kiem_ca (bộ sáu) lỗi: {exc}"]}
    return {**{k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi", "dat")},
            "ca_sai": [c for c in bc["ca"] if not c["dung"]]}


TEP_KIEM_TAY_B4 = "kiem-tay/gd2b-60-lien-ket.json"
SO_LIEN_KET_B4 = 60  # tối thiểu; tổng thật = chon_lien_ket_kiem_tay.so_mau_lon_nho (E-N2-07)


def b4_kiem_tay(goc: Path = ROOT) -> dict:
    """B4: anh Dũng kiểm tay 60 liên kết chọn theo cặp văn bản (chon_lien_ket_kiem_tay.py --phan-tang lon-nho).
    Đạt khi đủ 60 dòng, 0 sai, và danh sách đã kiểm đúng bằng danh sách máy chọn lại trên dữ liệu hiện tại
    (cùng hạt giống): dữ liệu đổi sau khi kiểm thì phải kiểm lại các dòng đổi."""
    ten = "Kiểm tay theo cặp, mẫu phân tầng"
    nguong = f"tổng max({SO_LIEN_KET_B4}, 2 × số cặp lớn + 12) liên kết (mỗi cặp lớn 2); 0 sai"
    p = goc / TEP_KIEM_TAY_B4
    if not p.exists():
        return tieu_chi("B4", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_KIEM_TAY_B4} (anh chưa kiểm tay)"})
    d = doc_json(p)
    ds = d.get("ket_qua", [])
    sai = [x.get("stt") for x in ds if x.get("dung") is not True]
    loi = []
    if sai:
        loi.append(f"dòng sai hoặc chưa kiểm: {sai}")
    try:
        ck = nap_cong_cu("chon_lien_ket_kiem_tay")
        moi, tk = ck.chon(None, int(d["hat"]), "lon-nho")
        if len(ds) != len(moi):
            loi.append(f"{len(ds)} dòng, cần {len(moi)}")
        lech = sorted({(x["stt"], x["cite_id"]) for x in moi} ^ {(x.get("stt"), x.get("cite_id")) for x in ds})
        if lech:
            loi.append(f"danh sách đã kiểm khác danh sách máy chọn trên dữ liệu hiện tại: {lech[:6]}")
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        loi.append(f"không chọn lại được danh sách: {exc}")
        tk = {}
    return tieu_chi("B4", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_lien_ket": len(ds), "so_sai": len(sai), "nguoi_kiem": d.get("nguoi_kiem"),
                     "ngay": d.get("ngay"), "so_cap": tk.get("so_cap"), "loi": loi})


# B7: mỗi việc (câu mở, ý A3) → các kiểm thử phải có và đạt ở mọi lần chạy pytest của cổng.
# Mỗi mục: (tệp kiểm thử, đoạn tên kiểm thử). Việc chưa làm thì chưa có kiểm thử → B7 không đạt.
BAN_DO_B7 = {
    "câu 8 (22 ca vàng mới thay ca ngữ cảnh tự đặt)": [("tests/test_gold_set_gd1.py", "ca_vang_nguyen_van_thay_ca_tu_dat")],
    "câu 9 (dạng hiển thị v2.1 §12, biểu mẫu nội bộ)": [("tests/test_giao_dien_gd2b.py", "TestDangHienThi::"),
                                                          ("tests/test_giao_dien_gd2b.py", "TestBieuMauNoiBo::")],
    "câu 13 (mục lục)": [("tests/test_giao_dien_gd2b.py", "TestMucLuc::")],
    "câu 14 (ô Được dẫn chiếu từ)": [("tests/test_giao_dien_gd2b.py", "TestDuocDanChieuTu::")],
    "câu 22 (nhắc ngày kiểm tra quá 30 ngày)": [("tests/test_tra_cuu.py", "nhac_kiem_tra_qua_30_ngay"),
                                                ("tests/test_kiem_phieu.py", "nhac_kiem_tra_qua_30_ngay"),
                                                ("tests/test_trang_a3.py", "nhac_kiem_tra_qua_30_ngay")],
    "câu 23 (B3 nhiều ngày X)": [("tests/test_kiem_cong_gd.py", "test_b3_dat_tren_bo_ca_da_khoa")],
    "A3 ý 1 (Lịch hiệu lực)": [("tests/test_trang_a3.py", "TestLichHieuLuc::")],
    "A3 ý 3 (trang chủ đề có sơ đồ)": [("tests/test_trang_a3.py", "TestTrangChuDe::")],
    "A3 ý 7 (liên kết sâu, in khổ lớn)": [("tests/test_trang_a3.py", "TestLienKetSauIn::")],
}


def b7_cau_mo_co_kiem_thu(ket_qua_py: list[dict] | None, goc: Path = ROOT, ban_do: dict = BAN_DO_B7) -> dict:
    """B7: mỗi việc trong BAN_DO_B7 có kiểm thử (tệp có thật, ≥ 1 ca khớp tên ở mỗi lần chạy) và mọi ca đạt."""
    ten, nguong = "Câu mở 8, 9, 13, 14, 22, 23; A3 ý 1, 3, 7", "mỗi việc có kiểm thử"
    if not ket_qua_py:
        return tieu_chi("B7", ten, nguong, CHUA_KIEM, {"ly_do": "không có kết quả pytest"})
    viec: dict[str, dict] = {}
    for muc, ds in ban_do.items():
        loi: list[str] = []
        so: list[int] = []
        for tep, doan in ds:
            if not (goc / tep).exists():
                loi.append(f"thiếu {tep}")
                continue
            mod = tep[len("tests/"):-3]
            for lan, kq in enumerate(ket_qua_py, 1):
                khop = {t: v for t, v in kq.items() if mod in t.split("::")[0].split(".") and doan in t}
                so.append(len(khop))
                if not khop:
                    loi.append(f"{tep}: không có kiểm thử '{doan}' (lần {lan})")
                loi += [f"{t}: {v} (lần {lan})" for t, v in sorted(khop.items()) if v != "passed"]
        viec[muc] = {"so_ca_moi_lan": so, "loi": sorted(set(loi))}
    chua = [m for m, v in viec.items() if v["loi"]]
    return tieu_chi("B7", ten, nguong, KHONG_DAT if chua else DAT, {"viec": viec, "chua_dat": chua})


def kiem_thu_ngang_hang_dat(ket_qua_py: list[dict], tep_test: str = "tests/test_loi_tim.py") -> dict:
    """E-K3-03: các kiểm thử tên có 'ngang_hang' của tệp kiểm thử lõi web — có ở mọi lần chạy và đạt hết."""
    mod = tep_test[len("tests/"):-3]
    cua_tep = [{t: v for t, v in kq.items() if mod in t.split("::")[0].split(".") and "ngang_hang" in t}
               for kq in ket_qua_py]
    so = [len(x) for x in cua_tep]
    hong = sorted({t for x in cua_tep for t, v in x.items() if v != "passed"})
    return {"tep": tep_test, "so_ca_ngang_hang_moi_lan": so, "khong_dat": hong, "ok": bool(so) and min(so) > 0 and not hong}


def b8_dieu_dich_lot(kho: Path | None, ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """B8 (Đ3 rà soát 08/11/2026): hai bộ câu hỏi kiểm khớp mã băm đã khóa; số Điều đích lọt ngữ cảnh của
    scripts/tim_dieu.py và của trợ lý chat đạt ngưỡng anh Dũng chọn 10/11/2026 (scripts/do_dieu_dich.py: NGUONG);
    ca đột biến của tests/test_do_dieu_dich.py đạt mọi lần chạy pytest. Cần thư viện (bảng sửa đổi, thẻ) của kho."""
    ma, ten, nguong, _ = next(x for x in KHUNG_GD2B if x[0] == "B8")
    if kho is None or not (kho / "van-ban-phap-luat").is_dir():
        return tieu_chi(ma, ten, nguong, CHUA_KIEM, {"ly_do": "không có kho (--kho)"})
    try:
        dd = nap_cong_cu("do_dieu_dich")
        bc = dd.kiem(goc, kho / "van-ban-phap-luat")
        web = dd.kiem_o_tim_dieu(goc)  # E-K3-03 (K3b N2): ô «Tìm Điều», cùng sàn với tim_dieu.py
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi(ma, ten, nguong, KHONG_DAT, {"ly_do": f"do_dieu_dich.kiem lỗi: {type(exc).__name__}: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_do_dieu_dich.py") if ket_qua_py is not None else None
    nh = kiem_thu_ngang_hang_dat(ket_qua_py) if ket_qua_py is not None else None
    ok = bc["dat"] and web["dat"] and (db is None or db["ok"]) and (nh is None or nh["ok"])
    bc["dot_bien"], bc["o_tim_dieu"], bc["ngang_hang"] = db, web, nh
    if not ok:
        bc["ly_do"] = ("; ".join(bc["loi"] + web["loi"])
                       or ("ca đột biến của tests/test_do_dieu_dich.py không đạt" if db and not db["ok"] else "")
                       or "kiểm thử ngang hàng ô Tìm Điều ↔ tim_dieu.py (tests/test_loi_tim.py) thiếu hoặc không đạt")
    return tieu_chi(ma, ten, nguong, DAT if ok else KHONG_DAT, bc)


def b5_khong_chay_nhanh(goc: Path = ROOT) -> dict:
    ma, ten, nguong, _ = next(x for x in KHUNG_GD2B if x[0] == "B5")
    return tieu_chi(ma, ten, nguong, CHUA_KIEM, {"ly_do": "cổng nhanh: " + KHONG_CHAY_NHANH["B5"],
                                                 "che_do_nhanh": "khong_chay"})


def tieu_chi_gd2b(goc: Path = ROOT, kho: Path | None = None, ket_qua_py: list[dict] | None = None,
                  nhanh: bool = False) -> list[dict]:
    """B1–B5, B7, B8 đều có máy kiểm (B4, B7 từ L6d; B8 từ Đ3). B4 là tiêu chí người kiểm (E-K2-03).
    Cổng nhanh không đo mở trang (B5)."""
    co = {"B8": lambda g: b8_dieu_dich_lot(kho, ket_qua_py, g), "B4": b4_kiem_tay,
          "B7": lambda g: b7_cau_mo_co_kiem_thu(ket_qua_py, g), "B1": b1_van_ban_moi,
          "B2": lambda g: b2_ma_nut_sua_doi(kho, g), "B5": b5_khong_chay_nhanh if nhanh else b5_chi_muc_mo_trang,
          "B3": lambda g: b3_tai_ngay_dieu_khoan(ket_qua_py, g)}
    return [co[ma](goc) if ma in co else a_chua_lam(ma, ten, nguong, buoc) for ma, ten, nguong, buoc in KHUNG_GD2B]


def tieu_chi_theo_gd(gd: str, ket_qua_py: list[dict], js: dict, a, nhanh: bool = False) -> list[dict]:
    """Tiêu chí thêm sau C1–C11, H1: GĐ2a thêm A1–A6; GĐ2b thêm A1–A6 rồi B1–B5, B7, B8."""
    if gd == "1":
        return []
    ra = tieu_chi_gd2a(ket_qua_py, js, a)
    return ra + tieu_chi_gd2b(kho=Path(a.kho) if getattr(a, "kho", None) else None,
                              ket_qua_py=ket_qua_py, nhanh=nhanh) if gd == "2b" else ra


def tao_tham_so() -> argparse.ArgumentParser:
    kho_md = Path("D:/CLAUDE")
    ap = argparse.ArgumentParser(description="Máy kiểm cổng theo giai đoạn (QUY-TAC.md mục 3, 3a, 3b)")
    ap.add_argument("--gd", choices=GIAI_DOAN, default="1", help="giai đoạn: 1 (mặc định), 2a hoặc 2b")
    ap.add_argument("--nhanh", action="store_true",
                    help="cổng nhanh: dựng 1 lần, pytest không mở trình duyệt, tiêu chí tĩnh; không dùng để chốt đợt")
    ap.add_argument("--moc", default="goc-project7", help="mốc Git để so kiểm thử (mặc định goc-project7)")
    ap.add_argument("--moc-moi", default=MOC_BAO_VE_MOI,
                    help=f"C11: mốc so cho tệp kiểm thử thêm sau --moc (mặc định {MOC_BAO_VE_MOI})")
    ap.add_argument("--ra", default=None, help="tệp báo cáo (mặc định data/reports/cong_gd<gd>[_nhanh].json)")
    ap.add_argument("--kho", default=str(kho_md) if kho_md.is_dir() else None, help="GĐ2b B2, B8: gốc kho")
    ap.add_argument("--tu-cam", default=os.environ.get("LEGAL_TU_CAM") or None, help="GĐ2a A5: danh sách từ cấm")
    return ap


def cay_co_thay_doi_chua_luu() -> list[str]:
    """Các dòng `git status --porcelain` (kể cả tệp mới chưa đưa vào Git, trừ tệp bị .gitignore)."""
    return [d for d in git("status", "--porcelain").splitlines() if d.strip()]


# ------------------------------------------------------------------ chính

def main() -> int:
    a = tao_tham_so().parse_args()
    a.ra = a.ra or str(duong_ra_mac_dinh(a.gd, a.nhanh))
    bat_dau = time.time()
    tc: list[dict] = []
    chua_luu = cay_co_thay_doi_chua_luu()
    if chua_luu and not a.nhanh:
        # E-K2-04: cổng đầy đủ chạy thẳng trên cây làm việc — kết quả chỉ có nghĩa cho đúng một lần lưu Git.
        raise KhongChayDuoc("cổng đầy đủ chỉ chạy trên cây đã lưu Git sạch; còn thay đổi chưa lưu:\n  "
                            + "\n  ".join(chua_luu[:20]))
    moi_truong = {"python": sys.version.split()[0], "nen_tang": sys.platform,
                  "commit": git("rev-parse", "HEAD").strip(),
                  "co_thay_doi_chua_luu": bool(chua_luu), "thay_doi_chua_luu": chua_luu[:50],
                  "trinh_duyet": os.environ.get("LEGAL_PORTAL_BROWSER", "(tự dò)")}
    dat_ngay_tra_cua_luot(moi_truong)
    if a.nhanh:
        print(LOI_NHAN_CONG_NHANH, flush=True)

    # C1 + C10
    b1, log1 = dung(1)
    print(f"C1 dựng lần 1: {b1['cong_doan_dat']}/8, mã thoát {b1['ma_thoat']}", flush=True)
    if b1["ma_thoat"] != 0 or b1["cong_doan_dat"] != 8:
        print(log1[-3000:], flush=True)
    tc.append(tieu_chi("C1", "Đường ống 8 công đoạn từ 3 tệp Word", "8/8 đạt, mã thoát 0",
                       DAT if b1["ma_thoat"] == 0 and b1["cong_doan_dat"] == 8 else KHONG_DAT, b1))
    if b1["ma_thoat"] == 0:
        tc.extend(kiem_bao_cao_cong())
    else:
        for ma, ten in (("C2", "Gate 1"), ("C3", "Gate 2"), ("C4", "Gate 3"), ("C5", "Gate 4")):
            tc.append(tieu_chi(ma, ten, "xem QUY-TAC", KHONG_DAT, {"ly_do": "đường ống không chạy hết"}))
    if not a.nhanh:
        anh1 = anh_san_pham()
        b2, _ = dung(2)
        anh2 = anh_san_pham()
        khac = sorted(k for k in set(anh1) | set(anh2) if anh1.get(k) != anh2.get(k))
        tc.append(tieu_chi("C10", "Dựng lại cho cùng kết quả", "2 lần dựng sạch giống hệt (bỏ dấu thời gian)",
                           DAT if (b2["ma_thoat"] == 0 and not khac and anh1) else KHONG_DAT,
                           {"so_tep_so_sanh": len(anh1), "tep_khac": khac, "lan_2": b2}))
        print(f"C10 dựng lần 2: {len(anh1)} tệp so sánh, {len(khac)} tệp khác", flush=True)
    else:
        tc.append(tieu_chi("C10", "Dựng lại cho cùng kết quả", "2 lần dựng sạch giống hệt", CHUA_KIEM,
                           {"ly_do": "cổng nhanh: " + KHONG_CHAY_NHANH["C10"], "che_do_nhanh": "khong_chay"}))

    # C6 (E-K2-01): cả bộ 1 lần; nhóm trình duyệt (dò bằng máy) thêm SO_LAN_TRINH_DUYET - 1 lần.
    # Cổng nhanh: chỉ phần không mở trình duyệt, 1 lần.
    tep_td = nap_cong_cu("nhom_trinh_duyet").cac_tep_trinh_duyet(ROOT / "tests")
    giu_lai = Path(a.ra).resolve().parent
    # ignore_cleanup_errors: sau một lượt quá giờ, tiến trình con còn sót có thể giữ tệp trong thư mục tạm
    with tempfile.TemporaryDirectory(prefix="kiem-cong-", ignore_cleanup_errors=True) as tmp:
        ca_bo = chay_pytest(1, Path(tmp), giu_lai, "khong_trinh_duyet" if a.nhanh else "ca_bo")
        print(f"C6 {ca_bo['qua_gio']}" if ca_bo.get("qua_gio") else
              f"C6 pytest lần 1 ({ca_bo['loc']}): {ca_bo['tests']} kiểm thử, {ca_bo['failures']} hỏng, "
              f"{ca_bo['errors']} lỗi, {ca_bo['skipped']} bỏ qua ({ca_bo['giay']} giây)", flush=True)
        cac_lan_td = []
        for i in range(2, (1 if a.nhanh else SO_LAN_TRINH_DUYET) + 1):
            if any(x.get("qua_gio") for x in [ca_bo, *cac_lan_td]):
                break  # C6 đã không đạt vì quá giờ: không chạy thêm lượt, đi tiếp để ghi báo cáo
            r = chay_pytest(i, Path(tmp), giu_lai, "trinh_duyet")
            print(f"C6 {r['qua_gio']}" if r.get("qua_gio") else
                  f"C6 pytest lần {i} (nhóm trình duyệt): {r['tests']} kiểm thử, {r['failures']} hỏng, "
                  f"{r['errors']} lỗi, {r['skipped']} bỏ qua ({r['giay']} giây)", flush=True)
            cac_lan_td.append(r)
    tc.append(danh_gia_c6(ca_bo, cac_lan_td, tep_td, nhanh=a.nhanh))
    # Các tiêu chí đọc kết quả pytest (A2, A4, A6, B3, B7, B8) xét lượt cả bộ — lượt duy nhất có mọi tệp kiểm thử;
    # độ ổn định của nhóm trình duyệt do C6 kiểm.
    ket_qua_cac_lan = [ca_bo.pop("_ket_qua")]
    for r in cac_lan_td:
        r.pop("_ket_qua", None)

    # C7
    js = chay_node()
    hong_js = [t for t, v in js.items() if v["ma_thoat"] != 0]
    tc.append(tieu_chi("C7", "Kiểm thử JavaScript", "mọi tệp tests/*.js thoát 0",
                       DAT if js and not hong_js else KHONG_DAT, {"so_tep": len(js), "hong": hong_js, "chi_tiet": js}))
    print(f"C7 JS: {len(js) - len(hong_js)}/{len(js)} tệp đạt", flush=True)

    # C8, C9
    cv = kiem_ca_vang(a.moc)
    ids = cv.pop("_ids_ndcp_nd96")
    tc.append(tieu_chi("C8", "Ca vàng mới",
                       "≥10 ca NĐ-CP (≥6 trỏ NĐ 96, ≥2 ngoài kho); ≥40 ca nguồn TT 55; ≥5 ca trong ô bảng; 133 ca cũ nguyên vẹn",
                       DAT if cv.pop("ok") else KHONG_DAT, cv))
    c9 = kiem_do_nhay_ndcp(ids)
    tc.append(tieu_chi("C9", "Kiểm thử biết bắt sai cho NĐ-CP",
                       "bỏ chữ Đ → mọi ca NĐ-CP trỏ NĐ 96 phải hỏng; báo tỉ lệ",
                       DAT if c9.pop("ok") else KHONG_DAT, c9))
    print(f"C8 ca vàng: {cv}", flush=True)
    print(f"C9 độ nhạy NĐ-CP: {c9}", flush=True)

    # C11
    san = kiem_san(a.moc, a.moc_moi)
    tc.append(tieu_chi("C11", "Sàn quy tắc so với mốc", "0 vi phạm ngoài bảng Ngoại lệ",
                       DAT if san.pop("ok") else KHONG_DAT, san))
    print(f"C11 sàn: {len(san['vi_pham'])} vi phạm, {len(san['duoc_mien_theo_ngoai_le'])} được miễn, "
          f"{len(san['canh_bao'])} cảnh báo", flush=True)

    if a.nhanh:  # cổng đầy đủ chạy trên cây sạch: không có tệp đã sửa để xét
        c12 = kiem_xuong_dong()
        tc.append(c12)
        print(f"C12 xuống dòng: {len(c12['bang_chung']['tep_lech'])} tệp lệch / "
              f"{c12['bang_chung']['so_tep_da_sua']} tệp đã sửa", flush=True)

    h1 = kiem_tay()
    tc.append(tieu_chi("H1", "Anh Dũng kiểm tay 30 liên kết", "0 sai", h1.pop("ket_qua"), h1))

    tc.extend(tieu_chi_theo_gd(a.gd, ket_qua_cac_lan, js, a, nhanh=a.nhanh))
    tc.sort(key=thu_tu)
    for x in tc:
        x["nhom"] = "nguoi_kiem" if x["ma"] in NGUOI_KIEM else "may"
    th = tong_hop(tc, a.gd, a.nhanh)
    bao_cao = {"cong": "GĐ" + a.gd + (" (cổng nhanh)" if a.nhanh else ""),
               "thoi_diem": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "moi_truong": moi_truong, **{k: v for k, v in th.items() if k != "ma_thoat"},
               "tong_giay": round(time.time() - bat_dau, 1), "tieu_chi": tc}
    ra = Path(a.ra)
    ra.parent.mkdir(parents=True, exist_ok=True)
    ra.write_text(json.dumps(bao_cao, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 72)
    print(f"{'CỔNG NHANH' if a.nhanh else 'CỔNG'} GĐ{a.gd} — commit {moi_truong['commit'][:7]}"
          + (" (có thay đổi chưa lưu)" if moi_truong["co_thay_doi_chua_luu"] else ""))
    print("=" * 72)
    for nhom, tieu_de in (("may", "Phần máy"), ("nguoi_kiem", "Phần người kiểm")):
        print(f"  {tieu_de}:")
        for x in (y for y in tc if y["nhom"] == nhom):
            ly_do = x["bang_chung"].get("ly_do") if isinstance(x.get("bang_chung"), dict) else None
            print(f"    {x['ma']:<4} {x['ket_qua']:<10} {x['ten']}"
                  + (f" — {ly_do}" if ly_do and x["ket_qua"] != DAT else ""))
    print("-" * 72)
    for d in dong_ket_luan(th, tc, a.gd):
        print(d)
    print(f"Báo cáo: {ra} · tổng {bao_cao['tong_giay']} giây")
    return th["ma_thoat"]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KhongChayDuoc as exc:
        print(f"KHÔNG CHẠY ĐƯỢC: {exc}", file=sys.stderr)
        sys.exit(2)
