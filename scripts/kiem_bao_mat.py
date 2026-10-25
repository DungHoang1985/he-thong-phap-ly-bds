#!/usr/bin/env python3
"""
scripts/kiem_bao_mat.py — Máy kiểm bảo mật (GĐ2a, K7; QUY-TAC 2.6, 2.7; QD-HT-04).

Quét cây mã nguồn (và thư mục thêm nếu chỉ định) theo 5 quy tắc:
  B1 khóa bí mật   — khóa API (Google, OpenRouter, OpenAI, Anthropic, GitHub), khóa riêng, mật khẩu ghi thẳng;
  B2 mạng ngoài    — trong mã chạy (scripts/, docs/js, docs/css, docs/assets, mkdocs.yml): địa chỉ http(s)
                     tới máy chủ ngoài danh sách, thư viện mạng Python, API mạng JS ngoài tệp được phép;
  B3 từ cấm        — từ trong danh sách anh Dũng giữ ở vùng dữ liệu thật (ngoài Project và kho),
                     so không phân biệt hoa thường và dấu; danh sách nằm trong vùng quét cũng là vi phạm;
  B4 dữ liệu cá nhân — email, số điện thoại di động, số CCCD trong tệp viết tay (không quét văn bản luật đã dựng);
  B5 cảnh báo QD-HT-04 — trợ lý chat còn cảnh báo "không nhập thông tin dự án".
Máy chỉ đọc; báo cáo che bớt chuỗi bị bắt (không in nguyên khóa hay từ cấm).

Chạy:
    python scripts/kiem_bao_mat.py [--tu-cam <tệp>] [--quet <thư mục> ...] [--ra ket-qua.json]
Danh sách từ cấm: tham số --tu-cam hoặc biến môi trường LEGAL_TU_CAM; mỗi dòng một từ, dòng bắt đầu "#" là ghi chú.
Mã thoát: 0 = 0 vi phạm; 1 = có vi phạm; 2 = không chạy được.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError) as exc:
        print(f"[CẢNH BÁO] không đặt được UTF-8 cho stdout: {exc}", file=sys.stderr)

ROOT = Path(__file__).resolve().parent.parent
CAU_HINH = Path("data") / "config" / "bao_mat.json"

THU_MUC_BO = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "site", ".agents"}
DUOI_VAN_BAN = {".py", ".js", ".json", ".md", ".txt", ".yml", ".yaml", ".css", ".html", ".htm", ".csv",
                ".toml", ".cfg", ".ini", ".lock", ".gitignore", ".python-version", ".sh", ".ps1", ".bat"}
CO_TOI_DA = 30 * 1024 * 1024

# B1
MAU_KHOA = [
    ("khoa-google", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("khoa-openrouter", re.compile(r"sk-or-v1-[0-9a-fA-F]{32,}")),
    ("khoa-anthropic", re.compile(r"sk-ant-[0-9A-Za-z_\-]{20,}")),
    ("khoa-openai", re.compile(r"\bsk-(?:proj-)?[0-9A-Za-z]{32,}")),
    ("khoa-github", re.compile(r"\bgh[pousr]_[0-9A-Za-z]{36,}")),
    ("khoa-rieng", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("mat-khau-ghi-thang", re.compile(
        r"""(?i)\b(?:password|passwd|mat_khau|api_key|apikey|secret)\b["']?\s*[:=]\s*["'][^"'\s]{6,}["']""")),
]
# B2
MAU_URL = re.compile(r"\b(?:https?|wss?)://([A-Za-z0-9\-._~%]+)")
MAU_THU_VIEN_MANG_PY = re.compile(
    r"^\s*(?:import|from)\s+(requests|httpx|aiohttp|urllib3|urllib\.request|http\.client|socket|websocket|"
    r"websockets|ftplib|smtplib|telnetlib)\b", re.M)
MAU_API_MANG_JS = re.compile(r"\bfetch\s*\(|XMLHttpRequest|new\s+WebSocket\b|sendBeacon\s*\(|new\s+EventSource\b")
# B4
MAU_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@([A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,})\b")
# Số đứng riêng (không dính chữ, số, dấu chấm): bỏ qua chuỗi băm hex, số thập phân, mã nút.
MAU_DIEN_THOAI = re.compile(r"(?<![0-9A-Za-z.])(?:\+84|0)(?:3|5|7|8|9)\d{8}(?![0-9A-Za-z.])")
MAU_CCCD = re.compile(r"(?<![0-9A-Za-z.])0\d{11}(?![0-9A-Za-z.])")
# Tệp dẫn xuất từ văn bản luật công khai: không quét B4 (số trong văn bản luật không phải dữ liệu cá nhân).
DAN_XUAT_VAN_BAN = ("data/documents/", "data/citations/", "data/reports/", "docs/luat-dau-tu/",
                    "docs/js/search_index.js", "docs/index.md")


def bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.casefold())


def che(s: str) -> str:
    s = s.strip()
    return s[:2] + "…" + (f"({len(s)} ký tự)") if len(s) > 2 else "…"


def doc_cau_hinh(goc: Path) -> dict:
    p = goc / CAU_HINH
    if not p.exists():
        raise KhongChayDuoc(f"thiếu tệp cấu hình {CAU_HINH.as_posix()}")
    return json.loads(p.read_text(encoding="utf-8"))


class KhongChayDuoc(Exception):
    """Lỗi hạ tầng (mã thoát 2)."""


def doc_tu_cam(p: Path) -> list[str]:
    if not p.is_file():
        raise KhongChayDuoc(f"không thấy danh sách từ cấm: {p}")
    tu = []
    for dong in p.read_text(encoding="utf-8-sig").splitlines():
        d = dong.strip()
        if d and not d.startswith("#"):
            tu.append(d)
    return tu


def liet_ke_tep(goc: Path) -> list[Path]:
    kq = []
    for dp, dn, fn in os.walk(goc):
        dn[:] = sorted(x for x in dn if x not in THU_MUC_BO)
        for f in sorted(fn):
            p = Path(dp) / f
            if p.suffix.lower() in DUOI_VAN_BAN or f in DUOI_VAN_BAN:
                try:
                    if p.stat().st_size <= CO_TOI_DA:
                        kq.append(p)
                except OSError:
                    continue
    return kq


def la_ma_chay(rel: str) -> bool:
    return (rel.startswith("scripts/") and rel.endswith(".py")) or \
        (rel.startswith("docs/js/") and rel.endswith(".js") and rel != "docs/js/search_index.js") or \
        (rel.startswith(("docs/css/", "docs/assets/")) and rel.endswith(".css")) or rel == "mkdocs.yml"


def ben_trong(p: Path, thu_muc: Path) -> bool:
    try:
        p.resolve().relative_to(thu_muc.resolve())
        return True
    except ValueError:
        return False


def quet(goc: Path, them: list[Path] | None = None, tu_cam: Path | None = None,
         vung_cam_dat_tu_cam: list[Path] | None = None) -> dict:
    """Trả về báo cáo dict; khóa "vi_pham" là danh sách vi phạm."""
    goc = Path(goc).resolve()
    cfg = doc_cau_hinh(goc)
    host_chung = set(cfg.get("host_luon_duoc_phep", []))
    host_tep = {k: set(v.get("hosts", [])) for k, v in cfg.get("host_duoc_phep", {}).items()}
    api_tep = set(cfg.get("api_mang_duoc_phep", {}))
    mien_email = set(cfg.get("mien_du_lieu_ca_nhan", {}).get("ten_mien_email_du_tru", []))

    vi_pham: list[dict] = []
    canh_bao: list[str] = []

    def ghi(quy_tac, tep, dong, chi_tiet):
        vi_pham.append({"quy_tac": quy_tac, "tep": tep, "dong": dong, "chi_tiet": chi_tiet})

    tu = []
    if tu_cam is not None:
        tu = doc_tu_cam(Path(tu_cam))
        if not tu:
            canh_bao.append("danh sách từ cấm rỗng")
        vung = [goc, *(them or []), *(vung_cam_dat_tu_cam or [])]
        for v in vung:
            if ben_trong(Path(tu_cam), v):
                ghi("B3-vi-tri-danh-sach", str(tu_cam), 0,
                    f"danh sách từ cấm phải ở vùng dữ liệu thật, ngoài {v} (K7)")
    else:
        canh_bao.append("chưa nạp danh sách từ cấm (--tu-cam hoặc LEGAL_TU_CAM): bỏ qua B3")
    tu_chuan = [(t, bo_dau(t)) for t in tu]
    mau_tu = [(t, re.compile(r"(?<![0-9a-z])" + re.escape(c) + r"(?![0-9a-z])")) for t, c in tu_chuan if c]

    cac_goc = [(goc, "")] + [(Path(t).resolve(), Path(t).resolve().name + ":") for t in (them or [])]
    so_tep = 0
    for g, tien_to in cac_goc:
        for p in liet_ke_tep(g):
            if tu_cam is not None and p.resolve() == Path(tu_cam).resolve():
                continue
            rel = tien_to + p.relative_to(g).as_posix()
            try:
                noi_dung = p.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                canh_bao.append(f"không đọc được {rel}: {exc}")
                continue
            so_tep += 1
            dong_cua = noi_dung.splitlines()
            ma_chay = not tien_to and la_ma_chay(rel)
            viet_tay = not tien_to and not rel.startswith(DAN_XUAT_VAN_BAN) or bool(tien_to)
            for i, d in enumerate(dong_cua, 1):
                for ten, mau in MAU_KHOA:
                    for m in mau.finditer(d):
                        ghi("B1-" + ten, rel, i, che(m.group(0)))
                if ma_chay:
                    for m in MAU_URL.finditer(d):
                        host = m.group(1).lower().split(":")[0]
                        if host not in host_chung and host not in host_tep.get(rel, set()):
                            ghi("B2-may-chu-ngoai", rel, i, host)
                    if rel.endswith(".js") and rel not in api_tep and MAU_API_MANG_JS.search(d):
                        ghi("B2-api-mang-js", rel, i, MAU_API_MANG_JS.search(d).group(0))
                if viet_tay:
                    for m in MAU_EMAIL.finditer(d):
                        if m.group(1).lower() not in mien_email:
                            ghi("B4-email", rel, i, che(m.group(0)))
                    for m in MAU_DIEN_THOAI.finditer(d):
                        ghi("B4-dien-thoai", rel, i, che(m.group(0)))
                    for m in MAU_CCCD.finditer(d):
                        ghi("B4-cccd", rel, i, che(m.group(0)))
            if ma_chay and rel.endswith(".py"):
                for m in MAU_THU_VIEN_MANG_PY.finditer(noi_dung):
                    ghi("B2-thu-vien-mang-py", rel, noi_dung[:m.start()].count("\n") + 1, m.group(1))
            if mau_tu:
                for i, d in enumerate(dong_cua, 1):
                    dc = bo_dau(d)
                    for t, mau in mau_tu:
                        if mau.search(dc):
                            ghi("B3-tu-cam", rel, i, che(t))

    # B5: trợ lý chat còn cảnh báo QD-HT-04
    ai = goc / "docs" / "js" / "legal_ai.js"
    if ai.exists():
        s = ai.read_text(encoding="utf-8")
        thieu = [y for y, ok in (
            ("hằng CANH_BAO_DU_AN", "const CANH_BAO_DU_AN" in s),
            ("chữ 'Không nhập thông tin dự án'", "Không nhập thông tin dự án" in s),
            ("phần tử els.warning trong khung", re.search(r"\[header,\s*els\.warning,", s) is not None),
        ) if not ok]
        if thieu:
            ghi("B5-canh-bao-qd-ht-04", "docs/js/legal_ai.js", 0, "thiếu: " + ", ".join(thieu))

    theo_quy_tac: dict[str, int] = {}
    for v in vi_pham:
        k = v["quy_tac"].split("-")[0]
        theo_quy_tac[k] = theo_quy_tac.get(k, 0) + 1
    return {"goc": str(goc), "thu_muc_them": [str(t) for t in (them or [])], "so_tep_da_quet": so_tep,
            "tu_cam_da_nap": tu_cam is not None, "so_tu_cam": len(tu),
            "so_vi_pham": len(vi_pham), "theo_quy_tac": theo_quy_tac, "vi_pham": vi_pham, "canh_bao": canh_bao}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Máy kiểm bảo mật (K7)")
    ap.add_argument("--goc", default=str(ROOT), help="thư mục mã nguồn (mặc định: thư mục chứa scripts/)")
    ap.add_argument("--quet", action="append", default=[], help="thư mục quét thêm (lặp được)")
    ap.add_argument("--tu-cam", default=os.environ.get("LEGAL_TU_CAM") or None, help="tệp danh sách từ cấm")
    ap.add_argument("--vung-cam", action="append", default=[],
                    help="thư mục danh sách từ cấm không được nằm trong (mặc định: thư mục Project chứa mã nguồn)")
    ap.add_argument("--ra", help="ghi báo cáo JSON ra tệp này")
    a = ap.parse_args(argv)
    goc = Path(a.goc).resolve()
    vung = [Path(x) for x in a.vung_cam] or [goc.parent]
    try:
        bc = quet(goc, [Path(x) for x in a.quet], Path(a.tu_cam) if a.tu_cam else None, vung)
    except KhongChayDuoc as exc:
        print(f"KHÔNG CHẠY ĐƯỢC: {exc}", file=sys.stderr)
        return 2
    if a.ra:
        Path(a.ra).parent.mkdir(parents=True, exist_ok=True)
        Path(a.ra).write_text(json.dumps(bc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã quét {bc['so_tep_da_quet']} tệp; từ cấm: "
          + (f"{bc['so_tu_cam']} từ" if bc["tu_cam_da_nap"] else "chưa nạp"))
    for v in bc["vi_pham"][:50]:
        print(f"  {v['quy_tac']}: {v['tep']}:{v['dong']} — {v['chi_tiet']}")
    for c in bc["canh_bao"]:
        print(f"  [cảnh báo] {c}")
    print(f"KẾT LUẬN: {bc['so_vi_pham']} vi phạm")
    return 0 if bc["so_vi_pham"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
