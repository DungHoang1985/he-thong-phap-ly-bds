#!/usr/bin/env python3
"""
scripts/nhom_trinh_duyet.py — nhận nhóm kiểm thử mở trình duyệt thật bằng máy (K2, 12/11/2026).

Cổng đầy đủ chạy cả bộ kiểm thử 1 lần, riêng nhóm mở trình duyệt chạy đủ 3 lần (QUY-TAC mục 3, dòng C6; ngoại lệ
E-K2-01). Nhóm này không ghi tay: một tệp kiểm thử thuộc nhóm khi nó nhập (import) — trực tiếp hoặc qua một mô-đun
phụ trong tests/ — một trong các mô-đun mở trình duyệt: `browser_helper` (Edge/Chrome qua DevTools), `cdp_eval`,
`playwright`. Dò bằng cây cú pháp (ast) của từng tệp, nên chữ trong chú thích hay chuỗi không làm sai kết quả.

`tests/conftest.py` gắn dấu `trinh_duyet` cho mọi ca của nhóm này; máy kiểm cổng chạy `pytest -m trinh_duyet`
cho các lượt thêm và `-m "not trinh_duyet"` cho cổng nhanh.

Dòng lệnh: python scripts/nhom_trinh_duyet.py [thư mục tests]  → in tên các tệp của nhóm, mỗi dòng một tệp.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

MO_DUN_TRINH_DUYET = frozenset({"browser_helper", "cdp_eval", "playwright"})
DAU_PYTEST = "trinh_duyet"


def mo_dun_nhap(tep: Path) -> set[str]:
    """Tên gốc các mô-đun mà tệp nhập (import x.y → x; from x.y import z → x). Tệp không đọc được cú pháp → lỗi."""
    cay = ast.parse(tep.read_text(encoding="utf-8"), filename=str(tep))
    ra: set[str] = set()
    for nut in ast.walk(cay):
        if isinstance(nut, ast.Import):
            ra.update(a.name.split(".")[0] for a in nut.names)
        elif isinstance(nut, ast.ImportFrom) and nut.module and not nut.level:
            ra.add(nut.module.split(".")[0])
    return ra


def cac_tep_trinh_duyet(thu_muc: Path) -> list[str]:
    """Tên các tệp test_*.py trong `thu_muc` thuộc nhóm mở trình duyệt (kể cả nhập gián tiếp qua mô-đun phụ cùng thư
    mục). Mô-đun phụ là tệp .py trong cùng thư mục; vòng nhập lẫn nhau được xử lý bằng điểm bất động."""
    tep = {p.stem: p for p in sorted(thu_muc.glob("*.py"))}
    nhap = {ten: mo_dun_nhap(p) for ten, p in tep.items()}
    mo_trinh_duyet = {ten for ten, m in nhap.items() if m & MO_DUN_TRINH_DUYET}
    doi = True
    while doi:
        doi = False
        for ten, m in nhap.items():
            if ten not in mo_trinh_duyet and m & mo_trinh_duyet:
                mo_trinh_duyet.add(ten)
                doi = True
    return sorted(f"{ten}.py" for ten in mo_trinh_duyet if ten.startswith("test_"))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    thu_muc = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent / "tests"
    for t in cac_tep_trinh_duyet(thu_muc):
        print(t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
