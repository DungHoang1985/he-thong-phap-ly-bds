"""scripts/cho_may_ranh.py — đợi máy rảnh trước khi chạy cổng.

Lỗi lặp (09/12/2026): cổng hỏng vì máy bận hai lần — lượt `n3e` (phép đo tốc độ `test_search_stress.js` vượt ngưỡng
khi máy bận) và lượt `b8n2d` (WinError 1455 «paging file is too small», 1450 thiếu tài nguyên). Ngưỡng đã dùng tay
(SO-THEO-DOI mục 4, bài học B8-N2 (5) và chốt N3 (3)): CPU < 25 %, bộ nhớ ảo trống (commit còn lại) > 6 GB, ba mẫu
liền. Công cụ này đưa phép đợi đó vào máy: tệp cổng gọi trước khi chạy `kiem_cong.py`.

Mỗi mẫu: tải CPU trung bình trong một cửa sổ đo, bộ nhớ ảo trống (GlobalMemoryStatusEx.ullAvailPageFile — chính thứ
cạn khi gặp WinError 1455), và các tiến trình kiểm thử khác đang chạy (pytest, kiem_cong.py, build_all.py, kiểm thử
node). Máy rảnh khi đủ SO_MAU_LIEN mẫu liền đạt cả ba. Quá trần thời gian thì dừng, in lý do, mã thoát 4.

D13 (17/12/2026, Thủy Còi chọn A theo ủy quyền anh Dũng): chỉ tiến trình kiểm thử CỦA DỰ ÁN NÀY (dòng lệnh chứa
một dấu trong DAU_DU_AN) làm cổng chờ; kiểm thử của dự án khác (vd Kỳ Môn chạy liên tục) không chặn — trước đây làm
cổng quá trần 60 phút (mã 4). CPU, bộ nhớ ảo vẫn xét chung cả máy. Kiểm thử dự án khác đang chạy lúc bắt đầu được in
ra và ghi vào báo cáo (`kiem_thu_du_an_khac_luc_bat_dau` trong tệp --ra, nằm cạnh báo cáo cổng).

Ngưỡng là hằng số, không có tham số dòng lệnh để hạ (quy tắc: không hạ ngưỡng). Chỉ trần thời gian và nhịp đo chỉnh
được.

Mã thoát: 0 = máy rảnh, chạy được; 4 = quá trần thời gian, máy vẫn bận; 2 = lỗi tham số.

    python scripts/cho_may_ranh.py [--tran-phut 60] [--nhip-giay 10] [--ra <tệp json>]
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

NGUONG_CPU = 25.0                  # % — máy rảnh khi CPU NHỎ HƠN ngưỡng này
NGUONG_BO_NHO_AO_GB = 6.0          # GB (1024**3 byte) — máy rảnh khi bộ nhớ ảo trống LỚN HƠN ngưỡng này
SO_MAU_LIEN = 3                    # số mẫu liền phải đạt
CUA_SO_CPU_GIAY = 5.0              # mỗi mẫu đo CPU trung bình trong chừng này giây
MA_RANH, MA_THAM_SO, MA_BAN = 0, 2, 4

# Dòng lệnh được coi là kiểm thử / dựng đang chạy (của dự án này hay dự án khác).
RE_KIEM_THU_PY = re.compile(r"(-m\s+pytest\b|[\\/\s\"']pytest(\.exe)?[\s\"']|[\\/\s\"']pytest(\.exe)?$|py\.test|"
                            r"kiem_cong\.py|build_all\.py|-m\s+unittest\b)", re.I)
RE_KIEM_THU_NODE = re.compile(r"([\\/\s\"']test[_\-.][^\\/\s\"']*\.[cm]?js\b|\.(test|spec)\.[cm]?[jt]s\b|\s--test\b|"
                              r"\bjest\b|\bvitest\b|\bmocha\b|playwright(\.cmd)?\"?\s+test\b)", re.I)
TEN_PYTHON = {"python.exe", "pythonw.exe", "python3.exe", "py.exe", "pytest.exe"}
TEN_NODE = {"node.exe", "npx.exe", "npm.exe"}
# Dấu nhận dòng lệnh, thư mục làm việc thuộc dự án này (chữ thường, «\\» đổi thành «/»), so theo RANH GIỚI thư mục
# (Codex PR #20: «he-thong-phap-ly-bds-demo» không phải dự án này): thư mục dự án (môi trường .venv, mã nguồn) và các
# worktree Orca của kho mã nguồn.
DAU_DU_AN = ("he-thong-phap-ly-bds", "orca/workspaces/ma-nguon")
# Ranh giới là «/», dấu nháy, «=», «;» hoặc đầu/cuối chuỗi — KHÔNG phải khoảng trắng: tên thư mục có thể chứa khoảng
# trắng («he-thong-phap-ly-bds demo», Codex PR #20 xác nhận hẹp). Đường dẫn trần không nháy trong dòng lệnh chỉ nhận khi
# có «/» ngay sau dấu; còn lại do thư mục làm việc quyết.
_RE_DAU_DU_AN = re.compile(r"(?:^|[\"'=;:/])(?:he-thong-phap-ly-bds|[^\s\"'=;]*/orca/workspaces/ma-nguon)(?=/|[\"';]|$)")


@dataclass
class Mau:
    """Một lần đo. `kiem_thu_khac`: dòng lệnh (rút gọn) của tiến trình kiểm thử khác; `loi_tien_trinh`: không liệt
    kê được tiến trình (ghi lại, không chặn — CPU và bộ nhớ vẫn được kiểm)."""
    cpu: float
    bo_nho_ao_trong_gb: float
    kiem_thu_khac: list[str] = field(default_factory=list)
    loi_tien_trinh: str = ""
    luc: str = ""
    kiem_thu_du_an_khac: list[str] = field(default_factory=list)  # chỉ ghi lại, không làm cổng chờ (D13)


def ly_do_ban(m: Mau) -> list[str]:
    """Danh sách lý do máy chưa rảnh; rỗng = mẫu đạt."""
    ly_do = []
    if not m.cpu < NGUONG_CPU:
        ly_do.append(f"CPU {m.cpu:.0f}% (cần < {NGUONG_CPU:.0f}%)")
    if not m.bo_nho_ao_trong_gb > NGUONG_BO_NHO_AO_GB:
        ly_do.append(f"bộ nhớ ảo trống {m.bo_nho_ao_trong_gb:.1f} GB (cần > {NGUONG_BO_NHO_AO_GB:.0f} GB)")
    if m.kiem_thu_khac:
        ly_do.append(f"{len(m.kiem_thu_khac)} tiến trình kiểm thử khác của dự án đang chạy: "
                     + " | ".join(m.kiem_thu_khac[:3]))
    return ly_do


def la_kiem_thu(ten: str, dong_lenh: str) -> bool:
    ten = (ten or "").lower()
    dong_lenh = dong_lenh or ""
    if ten in TEN_PYTHON:
        return ten == "pytest.exe" or bool(RE_KIEM_THU_PY.search(dong_lenh))
    if ten in TEN_NODE:
        return bool(RE_KIEM_THU_NODE.search(dong_lenh))
    return False


def la_cua_du_an(chu: str) -> bool:
    """Dòng lệnh hoặc thư mục làm việc thuộc dự án này (D13): có một dấu DAU_DU_AN đứng trọn một tên thư mục."""
    return bool(_RE_DAU_DU_AN.search((chu or "").replace("\\", "/").lower()))


def thu_muc_lam_viec(pid: int) -> str | None:
    """Windows: thư mục làm việc hiện tại của tiến trình `pid` (đọc PEB, tiến trình 64 bit cùng người dùng); không
    đọc được thì None. Cần cho lệnh tương đối (vd `node tests/test_x.js` chạy trong worktree — Codex PR #20)."""
    try:
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        ntdll = ctypes.WinDLL("ntdll")
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                          ctypes.POINTER(ctypes.c_size_t)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        ntdll.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG,
                                                    ctypes.POINTER(wintypes.ULONG)]
        if ctypes.sizeof(ctypes.c_void_p) != 8:
            return None
        h = k32.OpenProcess(0x0400 | 0x0010, False, pid)  # QUERY_INFORMATION | VM_READ
        if not h:
            return None
        try:
            pbi = (ctypes.c_void_p * 6)()  # PROCESS_BASIC_INFORMATION: [1] = PebBaseAddress
            if ntdll.NtQueryInformationProcess(h, 0, pbi, ctypes.sizeof(pbi), None) != 0 or not pbi[1]:
                return None

            def doc(dia_chi: int, co: int) -> bytes | None:
                buf = ctypes.create_string_buffer(co)
                da = ctypes.c_size_t()
                ok = k32.ReadProcessMemory(h, ctypes.c_void_p(dia_chi), buf, co, ctypes.byref(da))
                return buf.raw[:da.value] if ok and da.value == co else None

            b = doc(pbi[1] + 0x20, 8)  # PEB.ProcessParameters
            tham_so = int.from_bytes(b, "little") if b else 0
            b = doc(tham_so + 0x38, 16) if tham_so else None  # CurrentDirectory.DosPath (UNICODE_STRING)
            if not b:
                return None
            dai, dia_chi = int.from_bytes(b[0:2], "little"), int.from_bytes(b[8:16], "little")
            if not dai or not dia_chi or dai > 4096:
                return None
            chu = doc(dia_chi, dai)
            return chu.decode("utf-16-le", errors="replace") if chu else None
        finally:
            k32.CloseHandle(h)
    except (OSError, AttributeError, ValueError):
        return None


def chia_theo_du_an(tien_trinh: list[dict], bo_qua: set[int],
                    doc_thu_muc: Callable[[int], str | None] | None = None) -> tuple[list[str], list[str]]:
    """(kiểm thử của dự án này — làm cổng chờ, kiểm thử của dự án khác — chỉ ghi lại). Thuộc dự án khi dòng lệnh
    hoặc thư mục làm việc có dấu dự án; không đọc được thư mục làm việc mà dòng lệnh không có dấu thì KHÔNG xác định
    được → coi là của dự án (an toàn: vẫn chờ như trước D13)."""
    doc_thu_muc = doc_thu_muc or thu_muc_lam_viec
    cua_du_an, khac = [], []
    for p in tien_trinh:
        if p.get("ProcessId") in bo_qua or not la_kiem_thu(p.get("Name", ""), p.get("CommandLine") or ""):
            continue
        if la_cua_du_an(p.get("CommandLine") or ""):
            cua_du_an.append(p)
            continue
        tm = doc_thu_muc(p.get("ProcessId"))
        if tm is None:
            cua_du_an.append({**p, "CommandLine": "(không đọc được thư mục làm việc) " + (p.get("CommandLine") or "")})
        elif la_cua_du_an(tm.rstrip("\\/") + "/"):
            cua_du_an.append(p)
        else:
            khac.append(p)
    return loc_kiem_thu(cua_du_an, bo_qua), loc_kiem_thu(khac, bo_qua)


def loc_kiem_thu(tien_trinh: list[dict], bo_qua: set[int]) -> list[str]:
    """tien_trinh: [{ProcessId, Name, CommandLine}]; bỏ các pid trong `bo_qua` (chính mình và tiến trình cha)."""
    ra = []
    for p in tien_trinh:
        if p.get("ProcessId") in bo_qua:
            continue
        if la_kiem_thu(p.get("Name", ""), p.get("CommandLine") or ""):
            ra.append(f"{p.get('Name')} {p.get('ProcessId')}: {(p.get('CommandLine') or '')[:140]}")
    return ra


# ------------------------------------------------------------------ đo thật (Windows)

class _TrangThaiBoNho(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def bo_nho_ao_trong_gb() -> float:
    m = _TrangThaiBoNho()
    m.dwLength = ctypes.sizeof(_TrangThaiBoNho)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise OSError("GlobalMemoryStatusEx thất bại")
    return m.ullAvailPageFile / 1024 ** 3


def _thoi_gian_he_thong() -> tuple[int, int, int]:
    nhan_roi, nhan, nguoi_dung = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(nhan_roi), ctypes.byref(nhan), ctypes.byref(nguoi_dung)):
        raise OSError("GetSystemTimes thất bại")
    return nhan_roi.value, nhan.value, nguoi_dung.value


def cpu_trung_binh(giay: float) -> float:
    """% CPU trung bình mọi lõi trong `giay` giây (thời gian nhân đã gồm thời gian rỗi)."""
    r1, k1, u1 = _thoi_gian_he_thong()
    time.sleep(giay)
    r2, k2, u2 = _thoi_gian_he_thong()
    tong = (k2 - k1) + (u2 - u1)
    return 0.0 if tong <= 0 else max(0.0, min(100.0, 100.0 * (1 - (r2 - r1) / tong)))


def liet_ke_tien_trinh() -> list[dict]:
    lenh = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%' or Name like 'node%' or Name like 'npx%' "
            "or Name like 'npm%' or Name like 'py.exe' or Name like 'pytest%'\" | "
            "Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", lenh], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=60, check=False)
    if r.returncode != 0:
        raise OSError(f"liệt kê tiến trình thất bại: {r.stderr.strip()[:200]}")
    du_lieu = json.loads(r.stdout) if r.stdout.strip() else []
    return du_lieu if isinstance(du_lieu, list) else [du_lieu]


def to_tien(tien_trinh: list[dict], pid: int) -> set[int]:
    """pid và mọi tiến trình cha của nó có trong danh sách."""
    cha = {p.get("ProcessId"): p.get("ParentProcessId") for p in tien_trinh}
    ra, cur = set(), pid
    while cur and cur not in ra:
        ra.add(cur)
        cur = cha.get(cur)
    return ra


def lay_mau_that() -> Mau:
    cpu = cpu_trung_binh(CUA_SO_CPU_GIAY)
    bo_nho = bo_nho_ao_trong_gb()
    kiem_thu, du_an_khac, loi = [], [], ""
    try:
        ds = liet_ke_tien_trinh()
        kiem_thu, du_an_khac = chia_theo_du_an(ds, to_tien(ds, os.getpid()))
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        loi = str(e)[:200]
    return Mau(round(cpu, 1), round(bo_nho, 2), kiem_thu, loi, datetime.now().isoformat(timespec="seconds"),
               du_an_khac)


# ------------------------------------------------------------------ vòng đợi

def cho(lay_mau: Callable[[], Mau], ngu: Callable[[float], None], dong_ho: Callable[[], float], tran_giay: float,
        nhip_giay: float, in_ra: Callable[[str], None] = print) -> tuple[bool, list[dict]]:
    """Lấy mẫu đến khi đủ SO_MAU_LIEN mẫu liền đạt (→ True) hoặc quá `tran_giay` (→ False). Trả kèm lịch sử mẫu."""
    bat_dau = dong_ho()
    lich_su: list[dict] = []
    lien = 0
    ly_do_cu: list[str] | None = None
    while True:
        m = lay_mau()
        ly_do = ly_do_ban(m)
        lich_su.append({**asdict(m), "ly_do_ban": ly_do})
        if len(lich_su) == 1 and m.kiem_thu_du_an_khac:
            in_ra(f"[GHI] {len(m.kiem_thu_du_an_khac)} tiến trình kiểm thử của dự án khác đang chạy (không làm cổng "
                  "chờ; CPU, bộ nhớ vẫn xét chung): " + " | ".join(m.kiem_thu_du_an_khac[:3]))
        if m.loi_tien_trinh:
            in_ra(f"[CHU Y] Không liệt kê được tiến trình ({m.loi_tien_trinh}); vẫn kiểm CPU và bộ nhớ.")
        if ly_do:
            lien = 0
            if ly_do != ly_do_cu:
                in_ra(f"[DOI] Máy bận: {'; '.join(ly_do)}. Đợi...")
            ly_do_cu = ly_do
        else:
            lien += 1
            ly_do_cu = None
            in_ra(f"Mẫu rảnh {lien}/{SO_MAU_LIEN}: CPU {m.cpu:.0f}%, bộ nhớ ảo trống {m.bo_nho_ao_trong_gb:.1f} GB.")
            if lien >= SO_MAU_LIEN:
                return True, lich_su
        if dong_ho() - bat_dau >= tran_giay:
            return False, lich_su
        ngu(nhip_giay)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Đợi máy rảnh trước khi chạy cổng (ngưỡng cố định, không hạ được).")
    ap.add_argument("--tran-phut", type=float, default=60.0, help="trần thời gian đợi, phút (mặc định 60)")
    ap.add_argument("--nhip-giay", type=float, default=10.0, help="khoảng nghỉ giữa hai mẫu, giây (mặc định 10)")
    ap.add_argument("--ra", type=Path, help="ghi lịch sử mẫu ra tệp JSON")
    a = ap.parse_args(argv)
    # Tệp cổng có thể chuyển đầu ra vào tệp (luồng cp1252): in tiếng Việt không được làm hỏng phép đợi.
    for luong in (sys.stdout, sys.stderr):
        if luong and hasattr(luong, "reconfigure"):
            try:
                luong.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    if a.tran_phut <= 0 or a.nhip_giay < 0:
        print("[LOI] --tran-phut phải > 0, --nhip-giay phải >= 0")
        return MA_THAM_SO
    if os.name != "nt":
        print("[LOI] Công cụ đo bằng API Windows; tệp cổng chỉ chạy trên Windows.")
        return MA_THAM_SO
    print(f"Kiểm máy rảnh: CPU < {NGUONG_CPU:.0f}%, bộ nhớ ảo trống > {NGUONG_BO_NHO_AO_GB:.0f} GB, không có kiểm thử "
          f"khác của dự án này; {SO_MAU_LIEN} mẫu liền; trần {a.tran_phut:g} phút.")
    sys.stdout.flush()

    def in_ra(s: str) -> None:
        print(s)
        sys.stdout.flush()

    ranh, lich_su = cho(lay_mau_that, time.sleep, time.monotonic, a.tran_phut * 60, a.nhip_giay, in_ra)
    if a.ra:
        a.ra.parent.mkdir(parents=True, exist_ok=True)
        bao_cao = {"ranh": ranh, "nguong": {"cpu_nho_hon": NGUONG_CPU, "bo_nho_ao_trong_lon_hon_gb": NGUONG_BO_NHO_AO_GB,
                                           "so_mau_lien": SO_MAU_LIEN}, "tran_phut": a.tran_phut,
                   "so_mau": len(lich_su), "mau": lich_su[-60:],
                   "kiem_thu_du_an_khac_luc_bat_dau": lich_su[0]["kiem_thu_du_an_khac"] if lich_su else []}
        a.ra.write_bytes(json.dumps(bao_cao, ensure_ascii=False, indent=1).encode("utf-8"))
    if ranh:
        print("Máy rảnh: bắt đầu chạy cổng.")
        return MA_RANH
    cuoi = lich_su[-1]["ly_do_ban"] if lich_su else []
    print(f"[DUNG] Quá trần {a.tran_phut:g} phút mà máy vẫn bận: {'; '.join(cuoi)}. Chưa chạy cổng. "
          "Đóng bớt ứng dụng hoặc đợi kiểm thử khác xong rồi chạy lại.")
    return MA_BAN


if __name__ == "__main__":
    sys.exit(main())
