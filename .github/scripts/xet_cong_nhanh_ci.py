"""
.github/scripts/xet_cong_nhanh_ci.py — xét báo cáo cổng nhanh 2b (scripts/kiem_cong.py --gd 2b --nhanh) chạy trên Actions (O2).

Anh Dũng duyệt 17/12/2026: bộ kiểm đầy đủ chạy ở Actions; cổng gộp = Actions xanh trên head cuối + phần chỉ chạy được
trên máy (A5: danh sách từ cấm ở D:\\BAO-MAT, cố ý không đưa lên GitHub).

Luật xét (chặt, không suy diễn):
- Báo cáo phải là cổng nhanh (`che_do` = "nhanh") và có đủ mọi tiêu chí máy trong TIEU_CHI_CAN.
- Mọi tiêu chí máy phải ĐẠT, trừ:
  - CHO_PHEP_CHUA_KIEM (A5, C10, B5): được ĐẠT hoặc CHƯA KIỂM, không được KHÔNG ĐẠT. A5 CHƯA KIỂM chỉ hợp lệ khi
    báo cáo ghi chưa nạp danh sách từ cấm và 0 vi phạm.
  - XET_O_JOB_KHAC (C6): kiểm thử Python do job kiem-thu-windows so với tệp nền (2 ca nhóm 3 cần hồ sơ Dự án H);
    ở đây chỉ ghi lại, không xét.
- H1, B4 là phần người kiểm: chỉ ghi lại, không xét.
Ra mã 0 khi đạt, 1 khi không đạt hoặc báo cáo hỏng; ghi bảng vào GITHUB_STEP_SUMMARY nếu có.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DAT, KHONG_DAT, CHUA_KIEM = "ĐẠT", "KHÔNG ĐẠT", "CHƯA KIỂM"

TIEU_CHI_CAN = ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12",
                "A1", "A2", "A3", "A4", "A5", "A6", "B1", "B2", "B3", "B5", "B7", "B8")
CHO_PHEP_CHUA_KIEM = {
    "A5": "danh sách từ cấm (D:\\BAO-MAT) không đưa lên GitHub — A5 kiểm ở cổng đầy đủ trên máy dựng",
    "C10": "cổng nhanh dựng một lần, không so hai lần dựng",
    "B5": "cổng nhanh không đo thời gian mở trang",
}
XET_O_JOB_KHAC = {"C6": "job kiem-thu-windows xét kiểm thử Python so với tệp nền tests/nen/kiem-thu-windows-ci.txt"}
NGUOI_KIEM = ("H1", "B4")


def xet(bao_cao: dict) -> tuple[list[str], list[tuple[str, str, str]]]:
    """Trả (lỗi, bảng); bảng: (mã, kết quả, ghi chú). Không có lỗi = đạt."""
    loi: list[str] = []
    bang: list[tuple[str, str, str]] = []
    if bao_cao.get("che_do") != "nhanh":
        loi.append(f"báo cáo không phải cổng nhanh (che_do = {bao_cao.get('che_do')!r})")
    tc = bao_cao.get("tieu_chi")
    if not isinstance(tc, list):
        return loi + ["báo cáo không có danh sách tieu_chi"], bang
    theo_ma: dict[str, dict] = {}
    for x in tc:
        ma = x.get("ma") if isinstance(x, dict) else None
        if not ma:
            loi.append(f"tiêu chí không có mã: {x!r}"[:200])
            continue
        if ma in theo_ma:
            loi.append(f"{ma} lặp trong báo cáo")
        theo_ma[ma] = x
    for ma in TIEU_CHI_CAN:
        if ma not in theo_ma:
            loi.append(f"thiếu tiêu chí {ma}")
    for ma, x in theo_ma.items():
        kq = x.get("ket_qua")
        if ma in NGUOI_KIEM:
            bang.append((ma, str(kq), "phần người kiểm — không xét ở Actions"))
            continue
        if ma in XET_O_JOB_KHAC:
            bang.append((ma, str(kq), XET_O_JOB_KHAC[ma]))
            continue
        if ma in CHO_PHEP_CHUA_KIEM:
            ghi = CHO_PHEP_CHUA_KIEM[ma]
            if kq not in (DAT, CHUA_KIEM):
                loi.append(f"{ma} {kq}")
            elif ma == "A5" and kq == CHUA_KIEM:
                bc = x.get("bang_chung") or {}
                if bc.get("tu_cam_da_nap") is not False or bc.get("so_vi_pham") != 0:
                    loi.append("A5 CHƯA KIỂM nhưng bằng chứng không ghi «chưa nạp danh sách từ cấm, 0 vi phạm»")
            bang.append((ma, str(kq), ghi))
            continue
        if kq != DAT:
            loi.append(f"{ma} {kq}")
        bang.append((ma, str(kq), ""))
    return loi, bang


def bang_markdown(loi: list[str], bang: list[tuple[str, str, str]]) -> str:
    dong = ["## Cổng nhanh 2b trên Actions (O2)", "",
            "**Kết luận: " + ("ĐẠT" if not loi else "KHÔNG ĐẠT") + "**", "",
            "| Tiêu chí | Kết quả | Ghi chú |", "|---|---|---|"]
    dong += [f"| {ma} | {kq} | {ghi} |" for ma, kq, ghi in bang]
    if loi:
        dong += ["", "Lỗi:"] + [f"- {l}" for l in loi]
    return "\n".join(dong) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--bao-cao", required=True, help="tệp cong_gd2b_nhanh.json do kiem_cong.py ghi")
    a = ap.parse_args(argv)
    try:
        bao_cao = json.loads(Path(a.bao_cao).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"::error::Không đọc được báo cáo cổng nhanh {a.bao_cao}: {e}")
        return 1
    if not isinstance(bao_cao, dict):
        print("::error::Báo cáo cổng nhanh không phải đối tượng JSON")
        return 1
    loi, bang = xet(bao_cao)
    md = bang_markdown(loi, bang)
    tom_tat = os.environ.get("GITHUB_STEP_SUMMARY")
    if tom_tat:
        with open(tom_tat, "a", encoding="utf-8") as f:
            f.write(md)
    sys.stdout.write(md)
    for l in loi:
        print(f"::error::Cổng nhanh trên Actions: {l}")
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
