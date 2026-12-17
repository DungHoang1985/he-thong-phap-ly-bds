#!/usr/bin/env python3
"""
scripts/kiem_bundle.py — Kiểm bundle Git khớp cây làm việc (GĐ2a, QD-HT-31).

Trên máy anh Dũng, thư mục `ma-nguon\\` không mang `.git`; lịch sử Git nằm trong một tệp bundle
(`00-ban-giao\\ma-nguon-git.bundle`). Công cụ này trả lời: bundle có đọc được không, có nhánh
`main` và các mốc bắt buộc không, và cây làm việc có giống hệt `main` của bundle không
(không tệp sửa, thiếu hay thừa — tệp thừa bỏ qua theo `.gitignore` của chính bundle).

Chạy:
    python scripts/kiem_bundle.py <đường dẫn bundle> [--cay <thư mục mã nguồn>]
                                  [--moc cong-gd1-dat --moc goc-project7 ...] [--ra ket-qua.json]

Mã thoát: 0 = khớp; 1 = không khớp; 2 = không chạy được (thiếu git, thiếu tệp).
Chỉ đọc: không ghi gì vào bundle hay cây làm việc; bản giải nén để trong thư mục tạm rồi xóa.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError) as exc:
        print(f"[CẢNH BÁO] không đặt được UTF-8 cho stdout: {exc}", file=sys.stderr)

ROOT = Path(__file__).resolve().parent.parent
MOC_MAC_DINH = ("goc-project7", "quy-tac-gd1", "cong-gd1-dat")


class KhongChayDuoc(Exception):
    """Lỗi hạ tầng (mã thoát 2)."""


def _git(*args: str, cwd: Path | None = None, env: dict | None = None) -> tuple[int, str]:
    e = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", **(env or {})}
    try:
        p = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None, env=e, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=600)
    except FileNotFoundError as exc:
        raise KhongChayDuoc("không tìm thấy lệnh git") from exc
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def kiem(bundle: Path, cay: Path, moc_bat_buoc: tuple[str, ...] = MOC_MAC_DINH,
         nhanh: str = "main") -> dict:
    """Trả về báo cáo dict; khoa "khop" là kết luận."""
    bundle, cay = Path(bundle).resolve(), Path(cay).resolve()
    if not bundle.is_file():
        raise KhongChayDuoc(f"không thấy tệp bundle: {bundle}")
    if not cay.is_dir():
        raise KhongChayDuoc(f"không thấy cây làm việc: {cay}")
    loi: list[str] = []
    bc: dict = {"bundle": str(bundle), "cay": str(cay), "nhanh": nhanh, "moc_bat_buoc": list(moc_bat_buoc)}

    tam = Path(tempfile.mkdtemp(prefix="kiem-bundle-"))
    try:
        # 1) bundle đọc được và đủ đầu mối (git bundle verify cần một kho: dùng kho rỗng tạm)
        gd = tam / "repo.git"
        rc, out = _git("init", "--quiet", "--bare", str(gd))
        if rc != 0:
            raise KhongChayDuoc("không tạo được kho tạm: " + out.strip()[:300])
        rc, out = _git("bundle", "verify", str(bundle), cwd=gd)
        bc["bundle_verify"] = rc == 0
        if rc != 0:
            dong = [x for x in out.strip().splitlines() if x.strip()]
            loi.append("bundle không đọc được: " + (dong[-1][:200] if dong else "lỗi không rõ"))
            bc.update({"khop": False, "loi": loi})
            return bc
        rc, out = _git("bundle", "list-heads", str(bundle), cwd=gd)
        dau: dict[str, str] = {}
        for dong in out.splitlines():
            phan = dong.split()
            if len(phan) == 2:
                dau[phan[1]] = phan[0]
        bc["dau_moi"] = dau
        if f"refs/heads/{nhanh}" not in dau:
            loi.append(f"bundle không có nhánh {nhanh}")
        thieu_moc = [m for m in moc_bat_buoc if f"refs/tags/{m}" not in dau]
        if thieu_moc:
            loi.append("bundle thiếu mốc: " + ", ".join(thieu_moc))
        bc["moc_thieu"] = thieu_moc
        if f"refs/heads/{nhanh}" not in dau:
            bc.update({"khop": False, "loi": loi})
            return bc

        # 2) cây làm việc so với main của bundle: git status với kho tạm, work-tree là cây thật
        rc, out = _git("fetch", "--quiet", str(bundle), f"refs/heads/{nhanh}:refs/heads/{nhanh}", cwd=gd)
        if rc != 0:  # phần đầu bundle đọc được nhưng gói dữ liệu hỏng (ví dụ tệp chép dở)
            dong = [x for x in out.strip().splitlines() if x.strip()]
            bc["bundle_verify"] = False
            loi.append("bundle hỏng, không giải được dữ liệu: " + (dong[0][:200] if dong else "lỗi không rõ"))
            bc.update({"khop": False, "loi": loi})
            return bc
        sha = dau[f"refs/heads/{nhanh}"]
        bc["commit_main"] = sha
        env = {"GIT_DIR": str(gd), "GIT_WORK_TREE": str(cay), "GIT_INDEX_FILE": str(tam / "index")}
        for lenh in (["config", "core.bare", "false"], ["config", "core.autocrlf", "false"],
                     ["config", "core.filemode", "false"], ["symbolic-ref", "HEAD", f"refs/heads/{nhanh}"],
                     ["read-tree", sha]):
            rc, out = _git(*lenh, cwd=cay, env=env)
            if rc != 0:
                raise KhongChayDuoc(f"git {' '.join(lenh)} lỗi: {out.strip()[:300]}")
        # Nếu cây làm việc có .git riêng, git status vẫn dùng kho tạm (biến môi trường thắng).
        rc, out = _git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames",
                       cwd=cay, env=env)
        if rc != 0:
            raise KhongChayDuoc("git status lỗi: " + out.strip()[:300])
        sua, thieu, thua = [], [], []
        for muc in out.split("\0"):
            if len(muc) < 4:
                continue
            ma, ten = muc[:2], muc[3:]
            if ten == ".git" or ten.startswith(".git/"):
                continue
            # cột thứ hai của mã trạng thái là cây làm việc so với main của bundle
            if ma == "??":
                thua.append(ten)
            elif ma[1] == "D":
                thieu.append(ten)
            elif ma[1] != " ":
                sua.append(ten)
        bc.update({"tep_sua": sorted(sua), "tep_thieu": sorted(thieu), "tep_thua": sorted(thua)})
        rc, out = _git("ls-tree", "-r", "--name-only", sha, cwd=cay, env=env)
        bc["so_tep_trong_bundle"] = len([x for x in out.splitlines() if x])
        if sua:
            loi.append(f"{len(sua)} tệp khác bundle")
        if thieu:
            loi.append(f"{len(thieu)} tệp có trong bundle nhưng thiếu ở cây làm việc")
        if thua:
            loi.append(f"{len(thua)} tệp thừa ở cây làm việc (chưa lưu Git, không bị .gitignore loại)")
    finally:
        shutil.rmtree(tam, ignore_errors=True)
    bc.update({"khop": not loi, "loi": loi})
    return bc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Kiểm bundle Git khớp cây làm việc")
    ap.add_argument("bundle", help="đường dẫn tệp .bundle")
    ap.add_argument("--cay", default=str(ROOT), help="thư mục mã nguồn (mặc định: thư mục chứa scripts/)")
    ap.add_argument("--moc", action="append", help="mốc bắt buộc (lặp được); mặc định: " + ", ".join(MOC_MAC_DINH))
    ap.add_argument("--nhanh", default="main")
    ap.add_argument("--ra", help="ghi báo cáo JSON ra tệp này")
    a = ap.parse_args(argv)
    try:
        bc = kiem(Path(a.bundle), Path(a.cay), tuple(a.moc) if a.moc else MOC_MAC_DINH, a.nhanh)
    except KhongChayDuoc as exc:
        print(f"KHÔNG CHẠY ĐƯỢC: {exc}", file=sys.stderr)
        return 2
    if a.ra:
        Path(a.ra).parent.mkdir(parents=True, exist_ok=True)
        Path(a.ra).write_text(json.dumps(bc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Bundle: {bc['bundle']}")
    print(f"Cây làm việc: {bc['cay']}")
    if bc.get("commit_main"):
        print(f"{bc['nhanh']} = {bc['commit_main'][:7]}; {bc.get('so_tep_trong_bundle', 0)} tệp trong bundle")
    for k, nhan in (("tep_sua", "khác"), ("tep_thieu", "thiếu"), ("tep_thua", "thừa")):
        for t in bc.get(k, [])[:20]:
            print(f"  {nhan}: {t}")
    print("KẾT LUẬN: " + ("KHỚP" if bc["khop"] else "KHÔNG KHỚP — " + "; ".join(bc["loi"])))
    return 0 if bc["khop"] else 1


if __name__ == "__main__":
    sys.exit(main())
