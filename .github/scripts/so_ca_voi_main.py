"""
.github/scripts/so_ca_voi_main.py — so tập ca kiểm thử của lượt PR với lượt main (junit XML của Actions kiem-thu-windows).

Chạy bằng MÃ CỦA main trong workflow `nhan-pr` (QUY-TAC mục 2 điều 12): bắt PR làm ca biến mất khỏi lượt chạy
(xóa ca, gắn dấu `trinh_duyet` để `-m "not trinh_duyet"` loại đi, đổi cách thu thập) hoặc thêm ca bỏ qua
(skip, xfail — junit của pytest ghi xfail là <skipped>) so với lượt main, dù PR không sửa tệp thước đo nào.

    python .github/scripts/so_ca_voi_main.py --junit-pr pr.xml --junit-main main.xml --ra so-ca.json

Ghi JSON {"mat": [...], "bo_qua_moi": [...], "so_ca_pr": n, "so_ca_main": n, "loi": null | "..."}; luôn trả mã 0
(lỗi đầu vào ghi ở "loi" để bước chọn nhãn không gắn cho-duet). Junit của PR là dữ liệu không tin cậy: chỉ đọc
thuộc tính classname/name, trần kích thước tệp.
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TRAN_BYTE = 64 * 1024 * 1024


class DauVaoHong(Exception):
    pass


def ma_ca(classname: str, name: str) -> str:
    """Cùng cách đặt mã ca với so_nen_kiem_thu.py (nạp từ cùng thư mục — mã của main)."""
    thu_muc = str(Path(__file__).resolve().parent)
    if thu_muc not in sys.path:
        sys.path.insert(0, thu_muc)
    import so_nen_kiem_thu
    return so_nen_kiem_thu.ma_ca(classname, name)


def doc_ca(duong_dan: Path) -> tuple[set[str], set[str]]:
    """(mọi mã ca, mã ca bị bỏ qua). Ca trùng mã: bị bỏ qua ở BẤT KỲ bản nào thì tính là bỏ qua."""
    try:
        if duong_dan.stat().st_size > TRAN_BYTE:
            raise DauVaoHong(f"{duong_dan.name} quá {TRAN_BYTE} byte")
        goc = ET.parse(duong_dan).getroot()
    except (OSError, ET.ParseError) as e:
        raise DauVaoHong(f"không đọc được {duong_dan.name}: {e}") from e
    ca: set[str] = set()
    bo_qua: set[str] = set()
    for tc in goc.iter("testcase"):
        ten = ma_ca(tc.get("classname") or "", tc.get("name") or "")
        ca.add(ten)
        if tc.find("skipped") is not None:
            bo_qua.add(ten)
    if not ca:
        raise DauVaoHong(f"{duong_dan.name} không có ca kiểm thử nào")
    return ca, bo_qua


def so(junit_pr: Path, junit_main: Path) -> dict:
    try:
        ca_pr, bq_pr = doc_ca(junit_pr)
        ca_main, bq_main = doc_ca(junit_main)
    except DauVaoHong as e:
        return {"mat": [], "bo_qua_moi": [], "so_ca_pr": 0, "so_ca_main": 0, "loi": str(e)}
    return {"mat": sorted(ca_main - ca_pr), "bo_qua_moi": sorted(bq_pr - bq_main),
            "so_ca_pr": len(ca_pr), "so_ca_main": len(ca_main), "loi": None}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--junit-pr", required=True, type=Path)
    ap.add_argument("--junit-main", required=True, type=Path)
    ap.add_argument("--ra", required=True, type=Path)
    a = ap.parse_args(argv)
    kq = so(a.junit_pr, a.junit_main)
    a.ra.write_text(json.dumps(kq, ensure_ascii=False), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"so_ca_pr={kq['so_ca_pr']} so_ca_main={kq['so_ca_main']} mat={len(kq['mat'])} "
          f"bo_qua_moi={len(kq['bo_qua_moi'])} loi={kq['loi']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
