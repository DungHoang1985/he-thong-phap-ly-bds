#!/usr/bin/env python3
"""
scripts/sinh_tinh_trang.py — Sinh trang TINH-TRANG.md (GĐ2a, K8; phương án 1.3 ý 10).

Trang tình trạng là bản dẫn xuất, không sửa tay. Máy chỉ đọc nguồn rồi viết một tệp:
  - kho D:\\CLAUDE: thẻ hồ sơ (sổ đăng ký sản phẩm), dòng phiên bản của kỹ năng, thẻ văn bản
    của thư viện (hiệu lực, ngày kiểm tra, bậc nguồn, sha256 khớp tệp), phiếu chờ duyệt và đã xử lý;
  - báo cáo cổng đầy đủ `cong_gd*.json` ở `ket-qua-*\\bao-cao\\` và `ket-qua-*\\bao-cao-may-anh\\` của Project
    (hoặc --cong); bỏ báo cáo cổng nhanh `cong_gd*_nhanh.json`;
  - mã nguồn: hàng đợi AMBIGUOUS (`data/citations`), commit;
  - sổ theo dõi: dòng cập nhật, giai đoạn, câu hỏi mở;
  - bundle Git (nếu chỉ định): chạy scripts/kiem_bundle.py.
Không đọc hồ sơ dự án; không ghi vào kho.

Chạy:
    python scripts/sinh_tinh_trang.py --kho D:\\CLAUDE --so-theo-doi ..\\SO-THEO-DOI.md
        [--bundle ..\\00-ban-giao\\ma-nguon-git.bundle] [--cong ..\\ket-qua-gd1\\bao-cao] [--ngay 2026-10-25]
        [--ra ..\\TINH-TRANG.md]
    python scripts/sinh_tinh_trang.py ... --kiem      # so tệp đang có với bản sinh lại (bỏ dòng ngày)
Mã thoát: 0 = đã sinh (hoặc --kiem: khớp); 1 = --kiem: lệch; 2 = không chạy được.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError) as exc:
        print(f"[CẢNH BÁO] không đặt được UTF-8 cho stdout: {exc}", file=sys.stderr)

ROOT = Path(__file__).resolve().parent.parent
VUNG_KHONG_HO_SO = {"RAW", ".obsidian", "_sao-luu", "_nhat-ky", "_cho-duyet", "_goi-cai-dat"}
THU_VIEN = "van-ban-phap-luat"
DONG_NGAY = "Sinh tự động ngày "
SO_NGAY_KIEM_LAI = 30


class KhongChayDuoc(Exception):
    """Lỗi hạ tầng (mã thoát 2)."""


# ------------------------------------------------------------------ đọc thẻ

def _bo_ngoac(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v.replace("\\\\", "\\").replace('\\"', '"')


def _dau_tep(p: Path) -> str | None:
    try:
        t = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None
    if not t.startswith("---"):
        return None
    end = t.find("\n---", 3)
    return t[3:end] if end > 0 else None


def doc_the_ho_so(p: Path) -> dict | None:
    head = _dau_tep(p)
    if not head or "the_ho_so" not in head:
        return None
    the: dict = {"van_ban_dan_chieu": []}
    trong_vb = False
    for line in head.splitlines():
        m = re.match(r"^  (\w+):\s*(.*)$", line)
        if m:
            trong_vb = m.group(1) == "van_ban_dan_chieu"
            if not trong_vb:
                the[m.group(1)] = _bo_ngoac(m.group(2))
            continue
        if trong_vb:
            m2 = re.match(r"^\s+-\s*ten:\s*(.*)$", line)
            if m2:
                the["van_ban_dan_chieu"].append({"ten": _bo_ngoac(m2.group(1)), "ngay_kiem_tra": ""})
            m3 = re.match(r"^\s+ngay_kiem_tra:\s*(.*)$", line)
            if m3 and the["van_ban_dan_chieu"]:
                the["van_ban_dan_chieu"][-1]["ngay_kiem_tra"] = _bo_ngoac(m3.group(1))
    return the if the.get("ma") else None


def doc_the_van_ban(p: Path) -> dict | None:
    head = _dau_tep(p)
    if not head:
        return None
    the: dict = {}
    khoa = None
    for line in head.splitlines():
        m = re.match(r"^(\w+):\s*(.*)$", line)
        if m:
            khoa, v = m.group(1), m.group(2).strip()
            if v == "[]":
                the[khoa] = []
            elif v.startswith("[") and v.endswith("]"):
                the[khoa] = [_bo_ngoac(x) for x in v[1:-1].split(",") if x.strip()]
            else:
                the[khoa] = _bo_ngoac(v) if v else ""
            continue
        m = re.match(r"^\s+-\s*(.*)$", line)
        if m and khoa:
            if not isinstance(the.get(khoa), list):
                the[khoa] = []
            the[khoa].append(_bo_ngoac(m.group(1)))
    return the if "so_hieu" in the else None


def _moi_tep(goc: Path):
    for p in sorted(goc.rglob("*")):
        if p.is_file():
            yield p.relative_to(goc).as_posix(), p


def _o(s) -> str:
    """Ô bảng Markdown: một dòng, thoát dấu |."""
    s = "" if s is None else str(s)
    return re.sub(r"\s+", " ", s).replace("|", "\\|").strip()


# ------------------------------------------------------------------ các phần

def doc_kho(kho: Path, ngay: dt.date) -> dict:
    tai_lieu, ky_nang, van_ban, cho_duyet, da_xu_ly = [], [], [], [], []
    for rel, p in _moi_tep(kho):
        parts = rel.split("/")
        if parts[0] == "_cho-duyet" and rel.endswith(".md") and parts[-1].upper().startswith("PDX-"):
            cho_duyet.append(parts[-1][:-3])
            continue
        if parts[0] == "_nhat-ky" and rel.endswith(".md") and parts[-1].upper().startswith("PDX-"):
            da_xu_ly.append(parts[-1][:-3])
            continue
        if parts[0] in VUNG_KHONG_HO_SO or not rel.endswith(".md"):
            continue
        if parts[-1] == "SKILL.md" and "references" not in parts:
            t = p.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"Phiên bản kỹ năng ([0-9.]+) · Mã ([A-Z]+-[A-Z]{2,3}-\d{2})", t)
            dong_pb = next((x for x in t.splitlines() if "Phiên bản kỹ năng" in x), "")
            ky_nang.append({"ma": m.group(2) if m else "", "ten": parts[-2], "duong_dan": rel,
                            "phien_ban": m.group(1) if m else "",
                            "chua_cai": bool(re.search(r"\bChưa cài\b", dong_pb))})
            continue
        if "references" in parts:
            continue
        if parts[0] == THU_VIEN and len(parts) == 5 and parts[-1][:-3] == parts[-2]:
            the = doc_the_van_ban(p)
            if the:
                van_ban.append(_dong_van_ban(p.parent, rel, the, ngay))
            continue
        the = doc_the_ho_so(p)
        if the:
            vbdc = the.get("van_ban_dan_chieu", [])
            tai_lieu.append({"ma": the.get("ma", ""), "ten": the.get("ten", ""), "duong_dan": rel,
                             "phien_ban": the.get("phien_ban", ""), "trang_thai": the.get("trang_thai", ""),
                             "cap_nhat": the.get("cap_nhat", ""),
                             "vb_chua_kiem": sum(1 for v in vbdc if not re.match(r"\d{4}-\d{2}-\d{2}$",
                                                                                  v.get("ngay_kiem_tra", ""))),
                             "vb_tong": len(vbdc)})
    return {"tai_lieu": sorted(tai_lieu, key=lambda x: x["ma"]), "ky_nang": sorted(ky_nang, key=lambda x: x["duong_dan"]),
            "van_ban": sorted(van_ban, key=lambda x: x["so_hieu"]), "cho_duyet": sorted(cho_duyet),
            "da_xu_ly": sorted(da_xu_ly)}


def _dong_van_ban(thu_muc: Path, rel: str, the: dict, ngay: dt.date) -> dict:
    goc = sorted(thu_muc.glob("original.*"))
    if goc:
        tep_bam = goc[0]
    else:  # văn bản không lưu tệp gốc: mã băm là của tệp toàn văn (00-QUY-CHE mục 14)
        khac = sorted(p for p in thu_muc.glob("*.md") if p.name != thu_muc.name + ".md")
        tep_bam = khac[0] if len(khac) == 1 else None
    bam_that = hashlib.sha256(tep_bam.read_bytes()).hexdigest() if tep_bam else ""
    bam_the = (the.get("sha256") or "").lower()
    if not bam_the:
        sha = "thẻ chưa ghi"
    elif not tep_bam:
        sha = "không xác định tệp để băm"
    else:
        sha = "khớp" if bam_the == bam_that else "LỆCH"
    nkt = the.get("ngay_kiem_tra", "")
    if not nkt:
        kiem = "chưa kiểm tra"
    else:
        try:
            tuoi = (ngay - dt.date.fromisoformat(nkt)).days
            kiem = nkt + (f" (quá {SO_NGAY_KIEM_LAI} ngày)" if tuoi > SO_NGAY_KIEM_LAI else "")
        except ValueError:
            kiem = f"{nkt} (sai dạng ngày)"
    return {"so_hieu": the.get("so_hieu", ""), "doc_id": the.get("doc_id", "") or "(chưa có)",
            "ten": the.get("ten", ""), "duong_dan": rel, "tinh_trang": the.get("tinh_trang", "") or "chưa ghi",
            "ngay_hieu_luc": the.get("ngay_hieu_luc", ""), "ngay_het_hieu_luc": the.get("ngay_het_hieu_luc", ""),
            "ngay_kiem_tra": kiem, "bac_nguon": the.get("bac_nguon", "") or "chưa đối chiếu", "sha256": sha}


def doc_cong(thu_muc: list[Path]) -> list[dict]:
    kq: dict[str, dict] = {}
    for d in thu_muc:
        for p in sorted(Path(d).glob("cong_gd*.json")):
            if p.stem.endswith("_nhanh"):
                continue  # cổng nhanh không có kết luận (QUY-TAC 3c): không đưa lên trang
            try:
                bc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                kq[p.name] = {"tep": p.name, "cong": p.stem, "ket_luan": f"không đọc được ({exc.__class__.__name__})"}
                continue
            if bc.get("che_do") == "nhanh":
                continue
            tc = bc.get("tieu_chi", [])
            dong = {"tep": p.name, "cong": bc.get("cong", p.stem), "ket_luan": bc.get("ket_luan_may", ""),
                    "nguoi_kiem": bc.get("ket_luan_nguoi_kiem", ""),
                    "commit": (bc.get("moi_truong", {}).get("commit") or "")[:7],
                    "thoi_diem": bc.get("thoi_diem", ""),
                    "dat": sum(1 for x in tc if x.get("ket_qua") == "ĐẠT"), "tong": len(tc),
                    "chua_dat": [f"{x.get('ma')} {x.get('ket_qua')}" for x in tc if x.get("ket_qua") != "ĐẠT"]}
            # cùng tên ở nhiều thư mục: giữ bản mới nhất theo thời điểm chạy
            if p.name not in kq or dong["thoi_diem"] > kq[p.name].get("thoi_diem", ""):
                kq[p.name] = dong
    return [kq[k] for k in sorted(kq)]


def thu_muc_cong_mac_dinh(du_an: Path) -> list[Path]:
    """Báo cáo cổng lưu ở thư mục kết quả của Project: ket-qua-*/bao-cao (cũ) và ket-qua-*/bao-cao-may-anh
    (chay-cong.bat từ K2). Không đọc data/reports của mã nguồn: build_all.py --clean xóa thư mục đó mỗi lần dựng."""
    return sorted(p for ten in ("bao-cao", "bao-cao-may-anh") for p in Path(du_an).glob(f"ket-qua-*/{ten}")
                  if p.is_dir())


def doc_hang_doi(ma_nguon: Path) -> dict:
    p = ma_nguon / "data" / "citations" / "citations.json"
    if not p.exists():
        return {"co_du_lieu": False}
    d = json.loads(p.read_text(encoding="utf-8"))
    cit = d["citations"] if isinstance(d, dict) else d
    dem: dict[str, int] = {}
    for c in cit:
        st = c.get("status") or c.get("resolution_status") or "?"
        dem[st] = dem.get(st, 0) + 1
    pd = ma_nguon / "data" / "citations" / "review_decisions.json"
    da_quyet = 0
    if pd.exists():
        r = json.loads(pd.read_text(encoding="utf-8"))
        da_quyet = len(r.get("decisions", r) if isinstance(r, dict) else r)
    return {"co_du_lieu": True, "theo_trang_thai": dict(sorted(dem.items())), "da_quyet": da_quyet}


def doc_so_theo_doi(p: Path) -> dict:
    t = p.read_text(encoding="utf-8")
    cap_nhat = next((x.split(":", 1)[1].strip() for x in t.splitlines() if x.startswith("Cập nhật lần cuối:")), "")
    gd = next((re.sub(r"^\s*-\s*\*\*Giai đoạn:\*\*\s*", "", x) for x in t.splitlines()
               if x.lstrip().startswith("- **Giai đoạn:**")), "")
    m = re.search(r"^## 3\.[^\n]*\n(.*?)(?=^## |\Z)", t, re.S | re.M)
    mo = []
    for x in (m.group(1) if m else "").splitlines():
        mm = re.match(r"^(\d+)\.\s+(.*)$", x.strip())
        if mm and not mm.group(2).startswith("~~"):
            mo.append(mm.group(1))
    return {"cap_nhat": cap_nhat, "giai_doan": gd, "cau_hoi_mo": mo}


def doc_commit(ma_nguon: Path) -> str:
    try:
        p = subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=str(ma_nguon),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


def chon_nhanh_bundle(dau: dict[str, str]) -> str:
    """Nhánh để so cây làm việc: nhánh mà HEAD của bundle trỏ tới (tệp cổng tạo bundle bằng
    `git bundle create … HEAD main <nhánh đang chạy cổng>` và kiểm cây với chính nhánh đó).
    Cố định `main` thì khi cổng chạy trên nhánh khác (vd g3a-nhap) mà main cục bộ cũ, trang báo
    KHÔNG KHỚP sai và ghi commit của main cũ (lỗi 18/12/2026: main a8504d8, cây c13a8fc).
    HEAD trùng main thì giữ main; HEAD trùng nhiều nhánh khác thì lấy tên đầu theo thứ tự chữ."""
    sha_head = dau.get("HEAD")
    if not sha_head or dau.get("refs/heads/main") == sha_head:
        return "main"
    trung = sorted(r[len("refs/heads/"):] for r, s in dau.items() if r.startswith("refs/heads/") and s == sha_head)
    return trung[0] if trung else "main"


def doc_bundle(bundle: Path, ma_nguon: Path) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    kb = __import__("kiem_bundle")
    try:
        rc, out = kb._git("bundle", "list-heads", str(Path(bundle).resolve()))
        dau = {p[1]: p[0] for p in (d.split() for d in out.splitlines()) if len(p) == 2} if rc == 0 else {}
        nhanh = chon_nhanh_bundle(dau)
        bc = kb.kiem(bundle, ma_nguon, nhanh=nhanh)
    except kb.KhongChayDuoc as exc:
        return {"ket_luan": f"không kiểm được: {exc}"}
    loi = list(bc["loi"])
    # Bundle phải luôn có main (tệp cổng gốc lấy mã máy mới từ main của bundle), kể cả khi so cây với nhánh khác.
    if "refs/heads/main" not in dau and "bundle không có nhánh main" not in loi:
        loi.insert(0, "bundle không có nhánh main")
    ket_luan = "KHỚP" if not loi else "KHÔNG KHỚP — " + "; ".join(loi)
    if nhanh != "main":
        ket_luan += f" (so với nhánh {nhanh})"
        sha_main = dau.get("refs/heads/main")
        if sha_main and sha_main != dau.get("HEAD"):
            ket_luan += (f"; ⚠ main trong bundle là {sha_main[:7]}, khác nhánh đã kiểm — kiểm main cục bộ đã cập "
                         "nhật chưa (git fetch origin main:main) trước khi lấy mã máy mới từ bundle (lấy theo main)")
    return {"ket_luan": ket_luan, "commit": (bc.get("commit_main") or "")[:7], "nhanh": nhanh, "ten": bundle.name}


# ------------------------------------------------------------------ viết trang

def viet(du_lieu: dict, ngay: dt.date) -> str:
    k, cong, hd, so, bun = (du_lieu[x] for x in ("kho", "cong", "hang_doi", "so_theo_doi", "bundle"))
    L: list[str] = []
    a = L.append
    a("# TÌNH TRẠNG HỆ THỐNG PHÁP LÝ DỰ ÁN BĐS")
    a("")
    a(f"{DONG_NGAY}{ngay.isoformat()} bằng `scripts/sinh_tinh_trang.py`. **Không sửa tay**; sinh lại khi thẻ, "
      "phiếu, cổng hay sổ theo dõi đổi. Nguồn: thẻ hồ sơ và thẻ văn bản của kho, `_cho-duyet\\`, `_nhat-ky\\`, "
      "báo cáo cổng, dữ liệu dẫn chiếu đã dựng, sổ theo dõi, bundle Git. Trang này không thay căn cứ: "
      "khi trang và thẻ khác nhau, thẻ là căn cứ.")
    a("")
    a("## 1. Tóm tắt")
    a("")
    a("| Mục | Tình trạng |")
    a("|---|---|")
    a(f"| Sổ theo dõi | cập nhật {_o(so.get('cap_nhat')) or 'không rõ'} |")
    a(f"| Giai đoạn | {_o(so.get('giai_doan')) or 'không rõ'} |")
    vb = k["van_ban"]
    a(f"| Thư viện | {len(vb)} văn bản; {sum(1 for x in vb if x['tinh_trang'] == 'chưa ghi')} chưa ghi tình trạng; "
      f"{sum(1 for x in vb if x['ngay_kiem_tra'] == 'chưa kiểm tra')} chưa kiểm tra hiệu lực; "
      f"{sum(1 for x in vb if x['sha256'] == 'LỆCH')} lệch mã băm |")
    for c in cong:
        nk = f" · người kiểm {_o(c['nguoi_kiem'])}" if c.get("nguoi_kiem") else ""
        a(f"| Cổng {_o(c['cong'])} | {_o(c['ket_luan'])}{nk} ({c.get('dat', 0)}/{c.get('tong', 0)} tiêu chí đạt; "
          f"commit {c.get('commit') or '?'}; {_o(c.get('thoi_diem'))}) |")
    if not cong:
        a("| Cổng | chưa có báo cáo cổng |")
    a(f"| Phiếu kho | {len(k['cho_duyet'])} chờ duyệt; {len(k['da_xu_ly'])} đã xử lý |")
    if hd.get("co_du_lieu"):
        a(f"| Hàng đợi AMBIGUOUS | {hd['theo_trang_thai'].get('AMBIGUOUS', 0)} chỗ dẫn chiếu; {hd['da_quyet']} quyết định đã ghi |")
    else:
        a("| Hàng đợi AMBIGUOUS | chưa dựng dữ liệu dẫn chiếu |")
    a(f"| Bundle Git | {_o(bun.get('ket_luan', 'không kiểm (không chỉ định bundle)'))} |")
    a(f"| Mã nguồn | {_o(du_lieu.get('commit')) or 'không đọc được commit (thư mục không có .git)'} |")
    a(f"| Câu hỏi mở | {len(so.get('cau_hoi_mo', []))} (số {', '.join(so.get('cau_hoi_mo', [])) or '—'}) |")
    a("")
    a("## 2. Sổ đăng ký sản phẩm")
    a("")
    a("Tài liệu và kỹ năng trong kho, sinh từ thẻ hồ sơ và dòng phiên bản kỹ năng. "
      "\"VB dẫn chiếu chưa kiểm\": số văn bản dẫn chiếu chưa có ngày kiểm tra hiệu lực.")
    a("")
    a("Sản phẩm của hệ thống (mã nguồn, bản dựng, bundle), sinh từ commit, báo cáo cổng và kết quả kiểm bundle:")
    a("")
    a("| Sản phẩm | Đường dẫn (từ thư mục Project) | Phiên bản | Trạng thái | Ngày kiểm |")
    a("|---|---|---|---|---|")
    cmt = du_lieu.get("commit") or ((bun.get("nhanh", "main") + " " + bun["commit"]) if bun.get("commit") else "không rõ")
    c_moi = max(cong, key=lambda c: c.get("thoi_diem", "")) if cong else {}
    a(f"| Mã nguồn cổng tra cứu | `ma-nguon\\` | {_o(cmt)} | "
      f"{_o(('cổng ' + c_moi['cong'] + ' ' + c_moi['ket_luan']) if c_moi else 'chưa chạy cổng')} | "
      f"{_o(c_moi.get('thoi_diem', '')[:10])} |")
    for c in cong:
        a(f"| Báo cáo cổng {_o(c['cong'])} | `{_o(c['tep'])}` | commit {_o(c.get('commit'))} | {_o(c['ket_luan'])} | "
          f"{_o(c.get('thoi_diem', '')[:10])} |")
    if bun:
        a(f"| Bundle Git | `00-ban-giao\\{_o(bun.get('ten', ''))}` | {_o(bun.get('nhanh', 'main'))} {_o(bun.get('commit'))} | "
          f"{_o(bun.get('ket_luan'))} | {ngay.isoformat()} |")
    a("")
    a("Tài liệu trong kho (cột \"Cập nhật\" là ngày cập nhật bản trong kho theo thẻ):")
    a("")
    a("| Mã | Tên | Đường dẫn (từ gốc kho) | Phiên bản | Trạng thái | Cập nhật | VB dẫn chiếu chưa kiểm |")
    a("|---|---|---|---|---|---|---|")
    for x in k["tai_lieu"]:
        a(f"| {_o(x['ma'])} | {_o(x['ten'])} | `{_o(x['duong_dan'])}` | {_o(x['phien_ban'])} | {_o(x['trang_thai'])} | "
          f"{_o(x['cap_nhat'])} | {x['vb_chua_kiem']}/{x['vb_tong']} |")
    a("")
    a("| Mã kỹ năng | Tên | Đường dẫn (từ gốc kho) | Phiên bản | Cài đặt |")
    a("|---|---|---|---|---|")
    for x in k["ky_nang"]:
        a(f"| {_o(x['ma']) or '(thiếu dòng phiên bản)'} | {_o(x['ten'])} | `{_o(x['duong_dan'])}` | "
          f"{_o(x['phien_ban'])} | {'chưa cài (chủ đích)' if x['chua_cai'] else 'theo gói cài'} |")
    a("")
    a("## 3. Thư viện văn bản pháp luật")
    a("")
    a("Theo thẻ văn bản; \"sha256\" so mã băm trong thẻ với tệp gốc (hoặc tệp toàn văn khi không lưu tệp gốc). "
      f"Ngày kiểm tra quá {SO_NGAY_KIEM_LAI} ngày được đánh dấu.")
    a("")
    a("| Số hiệu | doc_id | Tình trạng | Hiệu lực từ | Hết hiệu lực | Ngày kiểm tra | Bậc nguồn | sha256 |")
    a("|---|---|---|---|---|---|---|---|")
    for x in vb:
        a(f"| {_o(x['so_hieu'])} | `{_o(x['doc_id'])}` | {_o(x['tinh_trang'])} | {_o(x['ngay_hieu_luc'])} | "
          f"{_o(x['ngay_het_hieu_luc'])} | {_o(x['ngay_kiem_tra'])} | {_o(x['bac_nguon'])} | {x['sha256']} |")
    if not vb:
        a("| (chưa có văn bản) | | | | | | | |")
    a("")
    a("## 4. Cổng giai đoạn")
    a("")
    a("| Báo cáo | Kết luận phần máy | Tiêu chí đạt | Chưa đạt | Commit | Thời điểm chạy |")
    a("|---|---|---|---|---|---|")
    for c in cong:
        a(f"| `{_o(c['tep'])}` | {_o(c['ket_luan'])} | {c.get('dat', 0)}/{c.get('tong', 0)} | "
          f"{_o(', '.join(c.get('chua_dat', []))) or '—'} | {_o(c.get('commit'))} | {_o(c.get('thoi_diem'))} |")
    if not cong:
        a("| (chưa có) | | | | | |")
    a("")
    a("## 5. Phiếu kho")
    a("")
    a("- Chờ duyệt: " + (", ".join(f"`{x}`" for x in k["cho_duyet"]) or "không có"))
    a(f"- Đã xử lý: {len(k['da_xu_ly'])} phiếu" + (f"; mới nhất `{k['da_xu_ly'][-1]}`" if k["da_xu_ly"] else ""))
    a("")
    a("## 6. Hàng đợi dẫn chiếu")
    a("")
    if hd.get("co_du_lieu"):
        a("| Trạng thái | Số chỗ dẫn chiếu |")
        a("|---|---|")
        for st, n in hd["theo_trang_thai"].items():
            a(f"| {_o(st)} | {n} |")
        a(f"| Quyết định đã ghi (`review_decisions.json`) | {hd['da_quyet']} |")
    else:
        a("Chưa dựng dữ liệu dẫn chiếu (`python scripts/build_all.py --clean`).")
    a("")
    return "\n".join(L)


def sinh(kho: Path, so_theo_doi: Path, ma_nguon: Path = ROOT, cong: list[Path] | None = None,
         bundle: Path | None = None, ngay: dt.date | None = None) -> str:
    kho, so_theo_doi = Path(kho), Path(so_theo_doi)
    if not kho.is_dir():
        raise KhongChayDuoc(f"không thấy kho: {kho}")
    if not so_theo_doi.is_file():
        raise KhongChayDuoc(f"không thấy sổ theo dõi: {so_theo_doi}")
    ngay = ngay or dt.date.today()
    bun = doc_bundle(Path(bundle), Path(ma_nguon)) if bundle else {}
    # Có bundle thì lấy commit theo bundle (giống nhau trên máy có hay không có .git); không có thì hỏi git.
    commit = f"{bun.get('nhanh', 'main')} {bun['commit']} (theo bundle)" if bun.get("commit") else doc_commit(Path(ma_nguon))
    du_lieu = {"kho": doc_kho(kho, ngay),
               "cong": doc_cong(list(cong) if cong else thu_muc_cong_mac_dinh(Path(ma_nguon).resolve().parent)),
               "hang_doi": doc_hang_doi(Path(ma_nguon)), "so_theo_doi": doc_so_theo_doi(so_theo_doi),
               "bundle": bun, "commit": commit}
    return viet(du_lieu, ngay)


def bo_dong_ngay(s: str) -> str:
    return "\n".join(x for x in s.splitlines() if not x.startswith(DONG_NGAY))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sinh trang TINH-TRANG.md (K8)")
    ap.add_argument("--kho", required=True, help="gốc kho tri thức (D:\\CLAUDE)")
    ap.add_argument("--so-theo-doi", required=True, help="tệp SO-THEO-DOI.md")
    ap.add_argument("--ma-nguon", default=str(ROOT))
    ap.add_argument("--cong", action="append", default=[],
                    help="thư mục báo cáo cong_gd*.json (mặc định: ket-qua-*/bao-cao và ket-qua-*/bao-cao-may-anh "
                         "của thư mục Project)")
    ap.add_argument("--bundle", help="tệp bundle Git để kiểm khớp mã nguồn")
    ap.add_argument("--ngay", help="ngày sinh trang YYYY-MM-DD (mặc định hôm nay)")
    ap.add_argument("--ra", default=str(ROOT.parent / "TINH-TRANG.md"))
    ap.add_argument("--kiem", action="store_true", help="không ghi; so tệp --ra với bản sinh lại")
    a = ap.parse_args(argv)
    try:
        ngay = dt.date.fromisoformat(a.ngay) if a.ngay else None
        noi_dung = sinh(Path(a.kho), Path(a.so_theo_doi), Path(a.ma_nguon), [Path(x) for x in a.cong],
                        Path(a.bundle) if a.bundle else None, ngay)
    except (KhongChayDuoc, ValueError) as exc:
        print(f"KHÔNG CHẠY ĐƯỢC: {exc}", file=sys.stderr)
        return 2
    ra = Path(a.ra)
    if a.kiem:
        if not ra.exists():
            print(f"LỆCH: chưa có {ra}")
            return 1
        khop = bo_dong_ngay(ra.read_text(encoding="utf-8")) == bo_dong_ngay(noi_dung)
        print(("KHỚP: " if khop else "LỆCH (cần sinh lại): ") + str(ra))
        return 0 if khop else 1
    ra.parent.mkdir(parents=True, exist_ok=True)
    ra.write_text(noi_dung, encoding="utf-8", newline="\n")
    print(f"Đã sinh {ra} ({len(noi_dung.encode('utf-8'))} byte)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
