"""
tests/test_ma_dan_chieu.py — Mã định danh dẫn chiếu (cite_id) phải xác định duy nhất một lần nhắc.

v2.1 §5.4: cite_id = sha1(source_node + block_index + start + end). Dẫn chiếu trong ô bảng (thêm ở
bản vá 9 chỗ, mục 7) có start/end tính lại từ đầu mỗi ô, nên công thức gốc cho cùng một mã cho nhiều
lần nhắc khác nhau trong cùng bảng (đo ngày 15/10/2026: 14 mã dùng chung cho 218 bản ghi). Các kiểm
thử dựa trên tập cite_id (ví dụ cách ly SAME_DOC_DEFAULT khỏi cạnh đồ thị) khi đó mất khả năng phân biệt.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CITATIONS = ROOT / "data" / "citations" / "citations.json"
GRAPH = ROOT / "data" / "citations" / "citation_graph.json"


def _sha1(raw: str) -> str:
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


@pytest.fixture(scope="module")
def citations() -> list[dict]:
    assert CITATIONS.exists(), "Chưa có data/citations/citations.json: chạy scripts/build_all.py trước"
    with open(CITATIONS, encoding="utf-8") as f:
        data = json.load(f)
    return data["citations"] if isinstance(data, dict) else data


@pytest.fixture(scope="module")
def graph() -> dict:
    assert GRAPH.exists(), "Chưa có data/citations/citation_graph.json: chạy scripts/build_all.py trước"
    with open(GRAPH, encoding="utf-8") as f:
        return json.load(f)


def test_cite_id_duy_nhat(citations):
    dem = Counter(c["cite_id"] for c in citations)
    trung = {k: v for k, v in dem.items() if v > 1}
    assert not trung, f"{len(trung)} cite_id dùng chung cho {sum(trung.values())} bản ghi, ví dụ {list(trung)[:3]}"


def test_cite_id_ngoai_bang_giu_cong_thuc_v21(citations):
    ngoai_bang = [c for c in citations if "cell" not in c["source"]]
    assert ngoai_bang, "Không có dẫn chiếu ngoài bảng để kiểm"
    sai = [c["cite_id"] for c in ngoai_bang
           if c["cite_id"] != _sha1(f"{c['source']['node']}:{c['source']['block']}:{c['source']['start']}:{c['source']['end']}")]
    assert not sai, f"{len(sai)} cite_id ngoài bảng không theo công thức v2.1 §5.4, ví dụ {sai[:3]}"


def test_cite_id_trong_bang_gom_vi_tri_o(citations):
    trong_bang = [c for c in citations if "cell" in c["source"]]
    assert trong_bang, "Không có dẫn chiếu trong ô bảng để kiểm"
    sai = []
    for c in trong_bang:
        s = c["source"]
        r, col, cb = s["cell"]
        if c["cite_id"] != _sha1(f"{s['node']}:{s['block']}:{r}:{col}:{cb}:{s['start']}:{s['end']}"):
            sai.append(c["cite_id"])
    assert not sai, f"{len(sai)} cite_id trong ô bảng không gồm vị trí ô, ví dụ {sai[:3]}"


def test_moi_canh_khop_dung_mot_dan_chieu(citations, graph):
    theo_id: dict[str, list[dict]] = {}
    for c in citations:
        theo_id.setdefault(c["cite_id"], []).append(c)
    loi = []
    for e in graph.get("edges", []):
        khop = [c for c in theo_id.get(e.get("cite_id"), [])
                if c.get("status") == "VALIDATED" and e["target"] in (c.get("targets") or [])
                and c["source"]["node"] == e["source"] and c.get("text") == e.get("text")]
        if len(khop) != 1:
            loi.append((e.get("cite_id"), e["source"], e["target"], len(khop)))
    assert not loi, f"{len(loi)} cạnh không khớp đúng một dẫn chiếu, ví dụ {loi[:3]}"
