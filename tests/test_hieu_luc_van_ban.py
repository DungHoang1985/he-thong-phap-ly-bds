"""tests/test_hieu_luc_van_ban.py
Hiệu lực cấp văn bản trên cổng (GĐ2a, L4a): trang mỗi văn bản và trang chủ hiện tình trạng, ngày ban hành, ngày hiệu lực,
ngày kiểm tra, bậc nguồn và dự kiến (tách riêng, không dùng làm căn cứ) — lấy từ thẻ văn bản qua registry.json.
Đột biến: registry thiếu khối hieu_luc, tình trạng hết hiệu lực, dự kiến rỗng → khối đổi đúng.
Cần site/ đã dựng (python scripts/build_all.py --clean).
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.render_md as rm

REG = json.loads((ROOT / "data" / "config" / "registry.json").read_text(encoding="utf-8"))
REG_MAP = {d["doc_id"]: d for d in REG["documents"]}
CORPUS = [d["doc_id"] for d in REG["documents"] if d["status"] == "IN_CORPUS"]


def test_ngay_vn():
    assert rm.ngay_vn("2026-03-01") == "01/3/2026"
    assert rm.ngay_vn("") == "" and rm.ngay_vn("x") == "x"


@pytest.mark.parametrize("doc_id", CORPUS)
def test_khoi_hieu_luc_theo_the(doc_id):
    hl = REG_MAP[doc_id]["hieu_luc"]
    html = "\n".join(rm.render_hieu_luc(doc_id, REG_MAP))
    assert f'data-tinh-trang="{hl["tinh_trang"]}"' in html
    assert rm.NHAN_TINH_TRANG[hl["tinh_trang"]][1] in html
    assert rm.ngay_vn(hl["ngay_ban_hanh"]) in html and rm.ngay_vn(hl["ngay_hieu_luc"]) in html
    assert f"Kiểm tra tình trạng:</b> {rm.ngay_vn(hl['ngay_kiem_tra'])}" in html
    if hl.get("du_kien"):
        assert "không dùng làm căn cứ" in html and hl["du_kien"] in html
    else:
        assert "hieu-luc__du-kien" not in html


@pytest.mark.parametrize("doc_id", CORPUS)
def test_trang_html_co_khoi_hieu_luc(doc_id):
    p = ROOT / "site" / "luat-dau-tu" / f"{doc_id}.html"
    assert p.exists(), "chạy python scripts/build_all.py --clean trước"
    html = p.read_text(encoding="utf-8")
    m = re.search(r'<div class="hieu-luc hieu-luc--([a-z-]+)" data-tinh-trang="([^"]*)"', html)
    assert m, "trang văn bản thiếu khối hiệu lực"
    assert m.group(2) == REG_MAP[doc_id]["hieu_luc"]["tinh_trang"]
    # khối nằm trước Điều đầu tiên / phần mở đầu
    assert html.index('class="hieu-luc') < html.index('id="' + doc_id + '-PRE"')


def test_trang_chu_ghi_tinh_trang_tung_van_ban():
    idx = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for did in CORPUS:
        hl = REG_MAP[did]["hieu_luc"]
        nhan = rm.NHAN_TINH_TRANG[hl["tinh_trang"]][1]
        assert re.search(re.escape(did) + r".{0,400}" + re.escape(nhan), idx, re.S), did


def test_css_co_lop_hieu_luc():
    css = (ROOT / "docs" / "css" / "legal.css").read_text(encoding="utf-8")
    for lop, _ in rm.NHAN_TINH_TRANG.values():
        assert f".hieu-luc--{lop}" in css


# ------------------------------------------------------------------ đột biến

def test_dot_bien_registry_thieu_hieu_luc_bao_thieu():
    reg = {"L1-2026-QH16": {"doc_id": "L1-2026-QH16"}}
    html = "\n".join(rm.render_hieu_luc("L1-2026-QH16", reg))
    assert "hieu-luc--thieu" in html and "Chưa có thẻ hiệu lực" in html
    assert "hieu-luc--thieu" in "\n".join(rm.render_hieu_luc("L2-2026-QH16", reg))


def test_dot_bien_het_hieu_luc_doi_lop_va_nhan():
    reg = {"L1-2026-QH16": {"hieu_luc": {"tinh_trang": "hết hiệu lực", "ngay_ban_hanh": "2020-06-17", "ngay_hieu_luc": "2021-01-01",
                                          "ngay_het_hieu_luc": "2026-03-01", "ngay_kiem_tra": "2026-10-25", "bac_nguon": "1"}}}
    html = "\n".join(rm.render_hieu_luc("L1-2026-QH16", reg))
    assert "hieu-luc--het-hieu-luc" in html and "Hết hiệu lực</span>" in html and "Hết hiệu lực:</b> 01/3/2026" in html
    assert "hieu-luc__du-kien" not in html


def test_dot_bien_tinh_trang_rong_la_chua_kiem_tra():
    reg = {"L1-2026-QH16": {"hieu_luc": {"tinh_trang": "", "ngay_ban_hanh": "", "ngay_hieu_luc": "", "ngay_kiem_tra": ""}}}
    html = "\n".join(rm.render_hieu_luc("L1-2026-QH16", reg))
    assert "hieu-luc--chua-ro" in html and "Chưa kiểm tra tình trạng" in html
