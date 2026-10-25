"""
tests/test_gate4_ranh_gioi_nut.py — Gate 4 phải xét liên kết và dẫn chiếu ngược trong ĐÚNG nút.

Phát hiện K1 (GĐ1, 25/10/2026): bước đi của Gate 4 chỉ dừng ở <span id>, còn neo khoản/điểm là
<a id>, nên một liên kết hay dẫn chiếu ngược của nút bên cạnh (cùng Điều) được tính nhầm cho nút
đang xét. Hai đột biến dưới đây trước đó vẫn cho 1434/1434; nay phải bị bắt.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GRAPH = ROOT / "data" / "citations" / "citation_graph.json"


def _verifier():
    spec = importlib.util.spec_from_file_location("verify_html", ROOT / "scripts" / "verify_html.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _chay_gate4(tmp_site: Path) -> dict:
    mod = _verifier()
    g4 = mod.Gate4Verifier(site_dir=tmp_site, graph_path=GRAPH, quiet=True)
    docs = {p.resolve(): mod.HTMLDocument(p, tmp_site) for p in tmp_site.rglob("*.html")}
    return g4._check_graph_roundtrip_symmetry(docs)


def _sao_site(tmp_path: Path) -> Path:
    dst = tmp_path / "site"
    (dst / "luat-dau-tu").mkdir(parents=True)
    for p in (SITE / "luat-dau-tu").glob("*.html"):
        shutil.copy2(p, dst / "luat-dau-tu" / p.name)
    return dst


def test_site_hien_tai_dat_gate4(tmp_path: Path):
    res = _chay_gate4(_sao_site(tmp_path))
    assert res["status"] == "PASS", res.get("mismatches", [])[:3]


def test_xoa_lien_ket_di_cua_mot_khoan_bi_bat(tmp_path: Path):
    """Bỏ liên kết từ L143 Điều 4 khoản 1 tới phần mở đầu (Điều 4 còn liên kết cùng đích ở khoản khác)."""
    site = _sao_site(tmp_path)
    f = site / "luat-dau-tu" / "L143-2025-QH15.html"
    soup = BeautifulSoup(f.read_text(encoding="utf-8"), "html.parser")
    neo = soup.find(id="L143-2025-QH15-D4-K1")
    assert neo is not None, "Không thấy neo L143-2025-QH15-D4-K1"
    doan = neo.find_parent("p") or neo.parent
    lk = [a for a in doan.find_all("a", href=True) if a["href"].endswith("#L143-2025-QH15-PRE")]
    assert lk, "Tiền điều kiện: D4 K1 phải có liên kết tới #L143-2025-QH15-PRE"
    for a in lk:
        a.unwrap()
    f.write_text(str(soup), encoding="utf-8")
    res = _chay_gate4(site)
    assert res["status"] == "FAIL", "Gate 4 không bắt được liên kết đi bị xóa ở L143 D4 K1"
    assert any(m["source"] == "L143-2025-QH15::D4::K1" and m["target"] == "L143-2025-QH15::PRE"
               for m in res.get("mismatches", [])), res.get("mismatches", [])[:5]


def test_xoa_dan_chieu_nguoc_cua_mot_diem_bi_bat(tmp_path: Path):
    """Bỏ khối "Được dẫn chiếu từ" của L143 Điều 6 khoản 1 điểm a (các nút bên cạnh vẫn có khối riêng)."""
    site = _sao_site(tmp_path)
    f = site / "luat-dau-tu" / "L143-2025-QH15.html"
    soup = BeautifulSoup(f.read_text(encoding="utf-8"), "html.parser")
    neo = soup.find(id="L143-2025-QH15-D6-K1-P-a")
    assert neo is not None, "Không thấy neo L143-2025-QH15-D6-K1-P-a"
    cur = (neo.find_parent("p") or neo).next_sibling
    khoi = None
    while cur is not None:
        if getattr(cur, "name", None):
            if cur.name == "details" and "backlinks" in (cur.get("class") or []):
                khoi = cur
                break
            if cur.get("id") or cur.find(id=True):
                break
        cur = cur.next_sibling
    assert khoi is not None, "Tiền điều kiện: D6 K1 điểm a phải có khối dẫn chiếu ngược ngay sau nội dung"
    khoi.decompose()
    f.write_text(str(soup), encoding="utf-8")
    res = _chay_gate4(site)
    assert res["status"] == "FAIL", "Gate 4 không bắt được dẫn chiếu ngược bị xóa ở L143 D6 K1 điểm a"
    assert any(m["target"] == "L143-2025-QH15::D6::K1::P-a" for m in res.get("mismatches", [])), \
        res.get("mismatches", [])[:5]
