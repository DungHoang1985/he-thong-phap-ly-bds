"""
tests/test_phan_cuoi_van_ban.py — Phần cuối văn bản (Nơi nhận, chữ ký, danh mục kèm theo) phải là
nút TRL riêng, không được gán vào khoản cuối của Điều cuối.

Phát hiện ở kiểm tay H1 (anh Dũng, 25/10/2026): NĐ 96 và TT 55 đặt khối "Nơi nhận / chữ ký" trong
một bảng, nên trình đọc chỉ nhận phần cuối khi gặp đoạn chữ đã bỏ sót; bảng Nơi nhận và bảng
"Danh mục các mẫu văn bản" của TT 55 bị gán vào khoản 3 Điều 5 (điều khoản thi hành), làm nguồn
của mọi dẫn chiếu trong bảng danh mục hiện sai là "Điều 5 khoản 3". QUY-TAC.md mục 4, E-GD1-07.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ingest import W_NS, DocumentStateMachine

DOCS = ROOT / "data" / "documents"
VAN_BAN = ("L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC")
RE_PHAN_CUOI = re.compile(r"^(Nơi nhận:|TM\.\s+CHÍNH PHỦ|THỦ TƯỚNG|KT\.\s+BỘ TRƯỞNG|BỘ TRƯỞNG|THỨ TRƯỞNG)")


def _tai(doc_id: str) -> dict:
    return json.loads((DOCS / f"{doc_id}.json").read_text(encoding="utf-8"))


def _duyet_nut(nodes):
    for n in nodes:
        yield n
        yield from _duyet_nut(n.get("children", []))


def _chu_dong_dau_bang(b: dict) -> list[str]:
    rows = b.get("rows") or []
    if not rows:
        return []
    return [x.get("text", "") for c in rows[0]["cells"] for x in c.get("blocks", []) if x.get("kind") == "para"]


@pytest.mark.parametrize("doc_id", VAN_BAN)
def test_moi_van_ban_co_dung_mot_nut_phan_cuoi(doc_id):
    d = _tai(doc_id)
    trl = [n for n in d["nodes"] if n["type"] == "TRAILER"]
    assert len(trl) == 1, f"{doc_id}: phải có đúng 1 nút phần cuối (TRL), có {len(trl)}"
    assert trl[0]["id"] == f"{doc_id}::TRL"
    # Phần cuối đứng sau mọi Điều và trước mọi Phụ lục
    loai = [n["type"] for n in d["nodes"]]
    i = loai.index("TRAILER")
    assert "ARTICLE" not in loai[i + 1:] and "CHAPTER" not in loai[i + 1:], f"{doc_id}: còn Điều sau phần cuối"
    assert "APPENDIX" not in loai[:i], f"{doc_id}: Phụ lục đứng trước phần cuối"


@pytest.mark.parametrize("doc_id", VAN_BAN)
def test_khong_nut_than_van_ban_nao_chua_bang_noi_nhan(doc_id):
    d = _tai(doc_id)
    sai = []
    for n in _duyet_nut(d["nodes"]):
        if n["type"] in ("TRAILER", "APPENDIX", "FORM", "PREAMBLE"):
            continue
        for b in n.get("blocks", []):
            if b.get("kind") == "table" and any(RE_PHAN_CUOI.match(t) for t in _chu_dong_dau_bang(b)):
                sai.append(f"{n['id']} chứa {b['id']}")
    assert not sai, f"{doc_id}: bảng Nơi nhận/chữ ký nằm trong nút thân văn bản: {sai}"


def test_tt55_dieu5_khoan3_chi_con_noi_dung_cua_khoan():
    d = _tai("TT55-2026-BTC")
    k3 = next(n for n in _duyet_nut(d["nodes"]) if n["id"] == "TT55-2026-BTC::D5::K3")
    assert [b["kind"] for b in k3["blocks"]] == ["para"], "khoản 3 Điều 5 TT 55 chỉ có một đoạn chữ"
    assert k3["blocks"][0]["text"].startswith("3. Trong quá trình thực hiện Thông tư này")


def test_tt55_danh_muc_mau_thuoc_phan_cuoi():
    d = _tai("TT55-2026-BTC")
    trl = next(n for n in d["nodes"] if n["id"] == "TT55-2026-BTC::TRL")
    chu = [b.get("text", "") for b in trl["blocks"] if b["kind"] == "para"]
    assert "DANH MỤC" in chu
    bang = [b for b in trl["blocks"] if b["kind"] == "table"]
    assert [b["id"] for b in bang] == ["TT55-2026-BTC::TRL::T1", "TT55-2026-BTC::TRL::T2"]
    assert len(bang[1]["rows"]) == 102, "bảng Danh mục mẫu có 102 dòng"


def test_nd96_dieu112_khoan3_khong_con_bang():
    d = _tai("ND96-2026-CP")
    k3 = next(n for n in _duyet_nut(d["nodes"]) if n["id"] == "ND96-2026-CP::D112::K3")
    assert all(b["kind"] == "para" for b in k3["blocks"]), "khoản 3 Điều 112 NĐ 96 không được chứa bảng"


# ---------------------------------------------------------------- đột biến trên văn bản giả

def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _p(text: str, bold: bool = False) -> etree._Element:
    p = etree.Element(_w("p"))
    r = etree.SubElement(p, _w("r"))
    if bold:
        rpr = etree.SubElement(r, _w("rPr"))
        etree.SubElement(rpr, _w("b"))
    t = etree.SubElement(r, _w("t"))
    t.text = text
    return p


def _tbl(o_dong_dau: list[str]) -> etree._Element:
    tbl = etree.Element(_w("tbl"))
    grid = etree.SubElement(tbl, _w("tblGrid"))
    for _ in o_dong_dau:
        etree.SubElement(grid, _w("gridCol"))
    tr = etree.SubElement(tbl, _w("tr"))
    for chu in o_dong_dau:
        tc = etree.SubElement(tr, _w("tc"))
        tc.append(_p(chu))
    return tbl


def _chay_gia(doc_type: str, o_bang: list[str]) -> DocumentStateMachine:
    sm = DocumentStateMachine(doc_id="GIA-2026", doc_type=doc_type, rules={})
    sm.feed_paragraph(_p("Điều 1. Hiệu lực thi hành", bold=True))
    sm.feed_paragraph(_p("1. Văn bản này có hiệu lực kể từ ngày ký."))
    sm.feed_paragraph(_p("2. Các cơ quan liên quan chịu trách nhiệm thi hành./."))
    sm.feed_table(_tbl(o_bang))
    sm.feed_paragraph(_p("DANH MỤC"))
    sm.feed_paragraph(_p("PHỤ LỤC I"))
    return sm


@pytest.mark.parametrize("doc_type,o_bang", [
    ("THONG_TU", ["Nơi nhận: - Như trên;", "KT. BỘ TRƯỞNG THỨ TRƯỞNG"]),
    ("NGHI_DINH", ["Nơi nhận: - Ban Bí thư;", "TM. CHÍNH PHỦ THỦ TƯỚNG"]),
])
def test_bang_noi_nhan_mo_nut_phan_cuoi(doc_type, o_bang):
    sm = _chay_gia(doc_type, o_bang)
    ma = [n["id"] for n in sm.nodes]
    assert ma == ["GIA-2026::PRE", "GIA-2026::D1", "GIA-2026::TRL", "GIA-2026::PL-I"], ma
    d1 = sm.nodes[1]
    k2 = d1["children"][-1]
    assert k2["id"] == "GIA-2026::D1::K2"
    assert [b["kind"] for b in k2["blocks"]] == ["para"], "khoản cuối không được nhận bảng Nơi nhận"
    trl = sm.nodes[2]
    assert [b.get("id") or b.get("text") for b in trl["blocks"]] == ["GIA-2026::TRL::T1", "DANH MỤC"]


def test_bang_thuong_cuoi_dieu_van_thuoc_khoan():
    """Đối chứng: bảng không mở bằng Nơi nhận/chữ ký vẫn thuộc khoản đang mở."""
    sm = _chay_gia("THONG_TU", ["STT", "Nội dung"])
    k2 = sm.nodes[1]["children"][-1]
    assert [b["kind"] for b in k2["blocks"]] == ["para", "table", "para"]
    assert "GIA-2026::TRL" not in [n["id"] for n in sm.nodes]
