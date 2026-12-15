"""
.github/scripts/kiem_ban_chup.py — kiểm bản chụp thư viện văn bản pháp luật mà Actions vừa lấy về.

    python .github/scripts/kiem_ban_chup.py --goc <thư mục bản chụp> --khoa tests/nen/thu-vien.lock

Tệp khóa (`tests/nen/thu-vien.lock`, dòng `khóa=giá trị`): `repo`, `commit` (commit của repo thư viện, workflow
lấy đúng commit này), `danh_sach_sha256` (SHA-256 của tệp `DANH-SACH-SHA256.txt` trong bản chụp), `so_tep`.
Kiểm: mã băm tệp danh sách khớp khóa; mọi tệp trong danh sách có mặt và đúng SHA-256; không có tệp thừa
(trừ README.md, .gitattributes, chính tệp danh sách, thư mục .git); số tệp khớp khóa.
Mã thoát: 0 — khớp; 1 — lệch (in từng chỗ lệch); 2 — đầu vào hỏng. Chỉ đọc.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

DANH_SACH = "DANH-SACH-SHA256.txt"
BO_QUA = {DANH_SACH, "README.md", ".gitattributes"}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def doc_khoa(p: Path) -> dict[str, str]:
    kq = {}
    for d in p.read_text(encoding="utf-8").splitlines():
        d = d.strip()
        if d and not d.startswith("#") and "=" in d:
            k, v = d.split("=", 1)
            kq[k.strip()] = v.strip()
    return kq


def kiem(goc: Path, khoa: dict[str, str]) -> list[str]:
    loi: list[str] = []
    ds = goc / DANH_SACH
    if not ds.is_file():
        return [f"thiếu {DANH_SACH} trong bản chụp"]
    if sha256(ds) != khoa.get("danh_sach_sha256"):
        loi.append(f"{DANH_SACH} không khớp tệp khóa (bản chụp khác commit đã ghim?)")
    mong: dict[str, str] = {}
    for d in ds.read_text(encoding="utf-8").splitlines():
        if d.strip():
            h, ten = d.split("  ", 1)
            mong[ten] = h
    co = {p.relative_to(goc).as_posix(): p for p in goc.rglob("*")
          if p.is_file() and ".git" not in p.relative_to(goc).parts and p.relative_to(goc).as_posix() not in BO_QUA}
    for ten in sorted(set(mong) - set(co)):
        loi.append(f"thiếu: {ten}")
    for ten in sorted(set(co) - set(mong)):
        loi.append(f"thừa: {ten}")
    for ten in sorted(set(mong) & set(co)):
        if sha256(co[ten]) != mong[ten]:
            loi.append(f"lệch SHA-256: {ten}")
    if str(len(mong)) != khoa.get("so_tep"):
        loi.append(f"số tệp trong danh sách {len(mong)} khác tệp khóa {khoa.get('so_tep')}")
    return loi


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--goc", required=True, type=Path)
    ap.add_argument("--khoa", required=True, type=Path)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if not a.goc.is_dir() or not a.khoa.is_file():
        print(f"[LOI] không thấy thư mục bản chụp {a.goc} hoặc tệp khóa {a.khoa}")
        return 2
    loi = kiem(a.goc, doc_khoa(a.khoa))
    if loi:
        print(f"[LOI] bản chụp thư viện lệch ({len(loi)} chỗ):")
        for x in loi[:50]:
            print("  - " + x)
        return 1
    print(f"Bản chụp thư viện khớp tệp khóa: {doc_khoa(a.khoa).get('so_tep')} tệp, SHA-256 đúng từng tệp.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
