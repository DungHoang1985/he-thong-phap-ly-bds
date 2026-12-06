"""tests/test_verify_html_k1.py
Lỗi S3 của rà soát kiến trúc 12/11/2026 ở scripts/verify_html.py:
  (a) Gate 2 "trang không tải gì từ mạng": phần CSS viết ngay trong trang (thuộc tính style="" và khối <style>) dùng
      nhầm biểu thức neo đầu chuỗi nên không bao giờ bắt được `url(https://…)` hay `@import`;
  (b) Gate 4 "đủ trang": danh sách trang bắt buộc ghi cứng 3 văn bản của Project 7, trong khi kho ngữ liệu có nhiều
      hơn — thiếu trang của văn bản khác cổng vẫn báo đủ.
Các ca dưới đây dựng trang giả trong thư mục tạm (đột biến) và kiểm trên trang đã dựng thật.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
METADATA = ROOT / "data" / "config" / "metadata.json"
MAY_NGOAI = "may-chu-ngoai.invalid"  # tên miền .invalid không bao giờ có thật


def nap_verify_html():
    spec = importlib.util.spec_from_file_location("verify_html_k1", ROOT / "scripts" / "verify_html.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


VH = nap_verify_html()


def kiem_offline(tmp_path: Path, html: str) -> dict:
    tep = tmp_path / "trang.html"
    tep.write_text(html, encoding="utf-8")
    g2 = VH.Gate2Verifier(site_dir=tmp_path, docs_dir=tmp_path, quiet=True)
    return g2._check_offline_autonomy({tep.resolve(): VH.HTMLDocument(tep, tmp_path)})


# ------------------------------------------------------------------ (a) CSS trong trang

@pytest.mark.parametrize("css", [
    f"background: url(https://{MAY_NGOAI}/anh.png)",
    f"background:url( 'http://{MAY_NGOAI}/anh.png' )",
    f'color: red; background-image: URL("//{MAY_NGOAI}/anh.png")',
])
def test_dot_bien_style_thuoc_tinh_tai_anh_tu_mang_bi_bat(tmp_path, css):
    nhay = "'" if '"' in css else '"'  # dấu nháy của thuộc tính: loại không có trong CSS
    kq = kiem_offline(tmp_path, f"<html><body><p style={nhay}{css}{nhay}>x</p></body></html>")
    assert kq["status"] == "FAIL" and kq["external_resources_count"] == 1
    assert kq["violations"][0]["attribute"] == "style"


@pytest.mark.parametrize("css", [
    f"body {{ background: url(https://{MAY_NGOAI}/nen.png); }}",
    f"@font-face {{ font-family: X; src: url('//{MAY_NGOAI}/chu.woff2'); }}",
    f"@import 'https://{MAY_NGOAI}/kieu.css';",
    f'@import url("https://{MAY_NGOAI}/kieu.css");',
    f"/* ghi chú */\n@import \"//{MAY_NGOAI}/kieu.css\";\nbody {{ color: red; }}",
])
def test_dot_bien_khoi_style_tai_tu_mang_bi_bat(tmp_path, css):
    kq = kiem_offline(tmp_path, f"<html><head><style>{css}</style></head><body>x</body></html>")
    assert kq["status"] == "FAIL" and kq["external_resources_count"] >= 1
    assert all(v["tag"] == "style" for v in kq["violations"])


def test_khoi_style_co_ghi_chu_html_ben_trong_van_bi_bat(tmp_path):
    # <style> có hơn một nút con (chữ + ghi chú): .string của BeautifulSoup trả None, phải đọc hết chữ
    kq = kiem_offline(tmp_path, "<html><head><style>p { color: red; }<!-- x -->"
                                f"div {{ background: url(https://{MAY_NGOAI}/a.png); }}</style></head></html>")
    assert kq["status"] == "FAIL"


@pytest.mark.parametrize("html", [
    "<p style='background: url(anh/nen.png); overflow-x:auto'>x</p>",
    "<p style='background: url(data:image/png;base64,AAAA)'>x</p>",
    "<style>@import 'kieu.css'; body { background: url(../assets/nen.svg); }</style>",
    "<style>.a::before { content: 'xem http://… trong văn bản'; }</style>",
])
def test_css_noi_bo_khong_bi_bat_nham(tmp_path, html):
    kq = kiem_offline(tmp_path, f"<html><body>{html}</body></html>")
    assert kq["status"] == "PASS" and kq["external_resources_count"] == 0


def test_trang_da_dung_khong_co_css_tai_tu_mang():
    cac_trang = sorted(SITE.rglob("*.html"))
    assert len(cac_trang) >= 20
    g2 = VH.Gate2Verifier(site_dir=SITE, docs_dir=ROOT / "data" / "documents", quiet=True)
    kq = g2._check_offline_autonomy({p.resolve(): VH.HTMLDocument(p, SITE) for p in cac_trang})
    assert kq["status"] == "PASS", kq["violations"][:5]
    # phép kiểm có việc để làm thật: trang đã dựng có CSS viết trong trang
    co_style = sum(1 for p in cac_trang if "<style" in p.read_text(encoding="utf-8", errors="replace")
                   or ' style="' in p.read_text(encoding="utf-8", errors="replace"))
    assert co_style > 0


# ------------------------------------------------------------------ (b) đủ trang theo metadata.json

def cac_van_ban() -> list[str]:
    return sorted(json.loads(METADATA.read_text(encoding="utf-8")))


def test_trang_bat_buoc_lay_tu_metadata_du_moi_van_ban():
    g4 = VH.Gate4Verifier(site_dir=SITE, graph_path=ROOT / "data" / "citations" / "citation_graph.json", quiet=True)
    kq = g4._check_portal_completeness()
    vb = cac_van_ban()
    assert len(vb) >= 18
    assert kq["status"] == "PASS", kq
    assert kq["required_count"] == kq["present_count"] == len(vb) + 1  # mọi văn bản + trang chủ
    assert sorted(kq["required_documents"]) == sorted(["index.html"] + [f"luat-dau-tu/{d}.html" for d in vb])


def trang_gia(tmp_path: Path, cac_ma: list[str]) -> tuple[Path, Path]:
    site = tmp_path / "site"
    (site / "luat-dau-tu").mkdir(parents=True)
    (site / "index.html").write_text("<html></html>", encoding="utf-8")
    for ma in cac_ma:
        (site / "luat-dau-tu" / f"{ma}.html").write_text("<html></html>", encoding="utf-8")
    meta = tmp_path / "metadata.json"
    meta.write_text(json.dumps({ma: {"doc_id": ma} for ma in cac_ma}), encoding="utf-8")
    return site, meta


def test_dot_bien_thieu_trang_cua_van_ban_ngoai_ba_van_ban_cu_bi_bat(tmp_path):
    cac_ma = ["L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC", "L31-2024-QH15", "L27-2023-QH15"]
    site, meta = trang_gia(tmp_path, cac_ma)
    g4 = VH.Gate4Verifier(site_dir=site, graph_path=tmp_path / "khong-co.json", quiet=True, metadata_path=meta)
    assert g4._check_portal_completeness()["status"] == "PASS"

    thieu = site / "luat-dau-tu" / "L31-2024-QH15.html"
    shutil.move(str(thieu), str(tmp_path / "cat-di.html"))  # ba văn bản cũ vẫn đủ, thiếu Luật Đất đai
    g4 = VH.Gate4Verifier(site_dir=site, graph_path=tmp_path / "khong-co.json", quiet=True, metadata_path=meta)
    kq = g4._check_portal_completeness()
    assert kq["status"] == "FAIL" and kq["missing_documents"] == ["luat-dau-tu/L31-2024-QH15.html"]
    assert kq["required_count"] == 6 and kq["present_count"] == 5
    assert any("L31-2024-QH15" in e for e in g4.errors)


def test_dot_bien_khong_doc_duoc_metadata_thi_khong_dat(tmp_path):
    site, meta = trang_gia(tmp_path, ["L143-2025-QH15"])
    for noi_dung in ("{}", "khong phai json"):
        meta.write_text(noi_dung, encoding="utf-8")
        g4 = VH.Gate4Verifier(site_dir=site, graph_path=tmp_path / "khong-co.json", quiet=True, metadata_path=meta)
        assert g4._check_portal_completeness()["status"] == "FAIL"
    g4 = VH.Gate4Verifier(site_dir=site, graph_path=tmp_path / "khong-co.json", quiet=True,
                          metadata_path=tmp_path / "khong-co-metadata.json")
    assert g4._check_portal_completeness()["status"] == "FAIL"


# ------------------------------------------------------------------ (c) bảng lồng tầng 3 (N2, 06/12/2026)
# NĐ 151/2025 Phụ lục II có bảng lồng ba tầng (PL-II::T52::T1::T1); bộ đếm neo Gate 2 trước đây không đi vào ô của
# bảng tầng 2 nên bỏ sót mã nút tầng 3 — C3 báo lệch 1 so với đếm lại từ dữ liệu.

def _bang(ma: str, con: list) -> dict:
    return {"kind": "table", "id": ma, "rows": [{"cells": [{"blocks": con}]}]}


def _kiem_neo_long(tmp_path: Path, neo: list[str]) -> dict:
    vb = "VBX-2026-CP"
    du_lieu = {"doc_id": vb, "nodes": [{"id": f"{vb}::D1", "blocks": [
        _bang(f"{vb}::D1::T1", [_bang(f"{vb}::D1::T1::T1", [_bang(f"{vb}::D1::T1::T1::T1", [])])])]}]}
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / f"{vb}.json").write_text(json.dumps(du_lieu), encoding="utf-8")
    trang = tmp_path / "site" / "luat-dau-tu" / f"{vb}.html"
    trang.parent.mkdir(parents=True)
    trang.write_text("<html><body>" + "".join(f'<div id="{a}">x</div>' for a in neo) + "</body></html>",
                     encoding="utf-8")
    g2 = VH.Gate2Verifier(site_dir=tmp_path / "site", docs_dir=tmp_path / "docs", quiet=True)
    return g2._check_canonical_anchors({trang.resolve(): VH.HTMLDocument(trang, tmp_path / "site")})


def test_bang_long_tang_3_duoc_dem_va_thieu_neo_bi_bat(tmp_path):
    du = ["VBX-2026-CP-D1", "VBX-2026-CP-D1-T1", "VBX-2026-CP-D1-T1-T1", "VBX-2026-CP-D1-T1-T1-T1"]
    kq = _kiem_neo_long(tmp_path, du)
    assert kq["total_expected"] == 4, kq
    # đột biến: trang thiếu neo của bảng tầng 3 → phải bị bắt
    (tmp_path / "dot-bien").mkdir()
    kq2 = _kiem_neo_long(tmp_path / "dot-bien", du[:-1])
    assert kq2["total_expected"] == 4 and kq2["status"] == "FAIL", kq2

