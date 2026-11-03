"""Giao diện GĐ2b (L6d phần 1): câu mở 9 (dạng hiển thị v2.1 §12, dẫn chiếu nội bộ biểu mẫu),
13 (mục lục), 14 (ô "Được dẫn chiếu từ" bằng lời thường).

Kiểm trên trang đã dựng (`site/`) và trên hàm dựng; mỗi nhóm có ca đột biến cho thấy câu kiểm
biết bắt sai.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

import bs4
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import ids
import render_md

SITE = ROOT / "site" / "luat-dau-tu"
CSS = ROOT / "docs" / "css" / "legal.css"
NAV_JS = ROOT / "docs" / "js" / "legal_nav.js"


def _trang() -> list[Path]:
    ds = sorted(SITE.glob("*.html"))
    assert ds, "Chưa dựng site/ (chạy build_all.py trước)"
    return ds


def _noi_dung(p: Path) -> bs4.Tag:
    s = bs4.BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
    art = s.find("article")
    assert art is not None, p.name
    return art


def _cit(status: str, reason=None, targets=None) -> dict:
    return {"source": {"start": 4, "end": 13}, "status": status, "reason": reason, "targets": targets or []}


# ── Câu 9: dạng hiển thị v2.1 §12 ───────────────────────────────────────────────

class TestDangHienThi:
    def test_ambiguous_dung_mau_v21(self):
        out = render_md.inject_citations("tại Phụ lục 9 này", [_cit("AMBIGUOUS", "target_not_found")], "X")
        assert out == 'tại <span class="cite-ambiguous" title="Cần xác minh">Phụ lục 9</span> này'

    def test_dau_canh_bao_ve_bang_css(self):
        css = CSS.read_text(encoding="utf-8")
        assert re.search(r'span\.cite-ambiguous::before\s*\{\s*content:\s*"\\26A0\\FE0F', css)

    def test_unresolved_in_nghieng_khong_lien_ket(self):
        out = render_md.inject_citations("tại Luật số 1 khác", [_cit("UNRESOLVED", "not_in_registry")], "X")
        assert out == 'tại <em class="cite-external" title="Văn bản ngoài hệ thống">Luật số 1</em> khác'

    def test_unresolved_trong_dieu_sua_doi_co_chu_thich_rieng(self):
        out = render_md.inject_citations("tại Luật số 1 khác", [_cit("UNRESOLVED", "trong_dieu_sua_doi")], "X")
        assert 'title="Văn bản bị sửa đổi — liên kết ở bảng sửa đổi"' in out

    def test_moi_unresolved_tren_trang_deu_in_nghieng(self):
        import json
        cs = json.loads((ROOT / "data" / "citations" / "citations.json").read_text(encoding="utf-8"))["citations"]
        can = sum(1 for c in cs if c["status"] == "UNRESOLVED")
        co = sum(len(_noi_dung(p).find_all("em", class_="cite-external")) for p in _trang())
        assert co == can, f"{co} chỗ in nghiêng trên trang, {can} dẫn chiếu UNRESOLVED"

    def test_khong_the_a_trong_hai_dang(self):
        for p in _trang():
            for el in _noi_dung(p).select("span.cite-ambiguous, em.cite-external"):
                assert el.find("a") is None and el.find_parent("a") is None, (p.name, str(el)[:120])

    @pytest.mark.parametrize("vao, ra", [
        ("a*b_c", r"a\*b\_c"), ("[x]", r"\[x\]"), ("x | y", r"x \| y"), ("<y>", "&lt;y&gt;"),
        ("a\\b", "a\\\\b"), ("`m`", r"\`m\`"),
    ])
    def test_thoat_ky_tu_markdown(self, vao, ra):
        assert render_md._md_escape(vao) == ra

    @pytest.mark.parametrize("vao, ra", [
        ("3. Nhà đầu tư", r"3\. Nhà đầu tư"), ("12) Ghi", r"12\) Ghi"), ("- Cột 6", r"\- Cột 6"),
        ("# x", r"\# x"), ("+ y", r"\+ y"), ("Điều 3. Giải", "Điều 3. Giải"),
    ])
    def test_dau_dong_khong_thanh_danh_sach(self, vao, ra):
        assert render_md._md_line_start(vao) == ra

    def test_khong_doan_nao_thanh_danh_sach_danh_so_lai(self):
        """Trước L6d, 278 đoạn "2.", "3." ở Thông tư 55 bị đổi thành danh sách đánh số lại từ 1."""
        loi = [(p.name, len(_noi_dung(p).find_all("ol"))) for p in _trang() if _noi_dung(p).find_all("ol")]
        assert not loi, loi

    def test_dot_bien_bo_thoat_dau_dong_thi_lo(self, monkeypatch, tmp_path):
        """Đột biến: bỏ _md_line_start → Markdown dựng <ol>, câu kiểm trên phải bắt."""
        import markdown
        doan = render_md._md_line_start(render_md.inject_citations("2. Đối với doanh nghiệp", [], "X"))
        assert "<ol>" not in markdown.markdown(doan)
        assert "<ol>" in markdown.markdown(render_md.inject_citations("2. Đối với doanh nghiệp", [], "X"))


# ── Câu 9: dẫn chiếu nội bộ trong biểu mẫu ────────────────────────────────────

@pytest.fixture(scope="module")
def engine():
    from scripts.citation_engine import CitationEngine
    return CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations")


class TestBieuMauNoiBo:
    @staticmethod
    def _dc(engine, text, node):
        doc = node.split("::")[0]
        return [engine.resolve_and_validate(m, doc) for m in engine.detect_and_normalize(text, node, 0)]

    def test_diem_a_khoan_nay_trong_mau_khong_phai_dan_chieu(self, engine):
        ds = self._dc(engine, "b) Đối với các dự án đầu tư xây dựng không thuộc trường hợp quy định tại "
                              "điểm a khoản này: bổ sung dự kiến phân chia dự án thành phần (nếu có).",
                      "TT55-2026-BTC::PL-I::FM-I_1_2")
        c = [x for x in ds if x["text"] == "điểm a khoản này"]
        assert len(c) == 1 and c[0]["status"] == "NOT_A_CITATION" and c[0]["reason"] == "bieu_mau_noi_bo"
        assert c[0]["targets"] == []

    def test_thong_tu_nay_trong_mau_van_lien_ket(self, engine):
        ds = self._dc(engine, "Kê khai theo Mẫu I.1.1 Thông tư này.", "TT55-2026-BTC::PL-I::FM-I_1_8")
        assert any(x["status"] == "VALIDATED" for x in ds), ds

    def test_dieu_khoan_van_ban_khac_trong_mau_van_lien_ket(self, engine):
        ds = self._dc(engine, "theo khoản 2 Điều 20 của Luật Đầu tư số 143/2025/QH15", "TT55-2026-BTC::PL-I::FM-I_1_2")
        assert [x["status"] for x in ds] == ["VALIDATED"], ds

    def test_ngoai_bieu_mau_khong_doi(self, engine):
        ds = self._dc(engine, "b) Có tổ chức kinh tế quy định tại điểm a khoản này nắm giữ trên 50% vốn điều lệ;",
                      "L143-2025-QH15::D20::K1::P-b")
        assert [(x["status"], x["targets"]) for x in ds] == [("VALIDATED", ["L143-2025-QH15::D20::K1::P-a"])]


# ── Câu 14: ô "Được dẫn chiếu từ" ────────────────────────────────────────────────

class TestDuocDanChieuTu:
    @pytest.mark.parametrize("ma, loi", [
        ("ND96-2026-CP::D25::K2::P-a", "Điều 25 khoản 2 điểm a"),
        ("ND96-2026-CP::D25::K2::P-dd", "Điều 25 khoản 2 điểm đ"),
        ("TT55-2026-BTC::PL-I::FM-I_1_8", "Phụ lục I, Mẫu I.1.8"),
        ("TT55-2026-BTC::TRL", "Phần cuối"),
        ("TT55-2026-BTC::PRE", "Phần mở đầu"),
        ("L31-2024-QH15::CH-II", "Chương II"),
        ("CV1-2026-BXD::PA-3", "Đoạn 3"),
        ("L31-2024-QH15", "Cả văn bản"),
    ])
    def test_nhan_nut(self, ma, loi):
        assert ids.nhan_nut(ma) == loi

    def test_khong_con_ma_tho_tren_trang(self):
        loi = []
        for p in _trang():
            for d in _noi_dung(p).find_all("details", class_="backlinks"):
                for a in d.find_all("a"):
                    if "::" in a.get_text():
                        loi.append((p.name, a.get_text()))
        assert not loi, loi[:5]

    def test_moi_lien_ket_nguoc_giu_ma_chuan_o_chu_thich(self):
        """Lời thường hiện ra, mã chuẩn giữ ở title để tra lại; neo khớp mã."""
        dem = 0
        for p in _trang():
            for d in _noi_dung(p).find_all("details", class_="backlinks"):
                for a in d.find_all("a", href=True):
                    ma = a.get("title", "")
                    assert "::" in ma and a["href"].endswith("#" + ids.to_anchor(ma)), (p.name, str(a))
                    assert a.get_text() == ids.nhan_nut(ma)
                    dem += 1
        assert dem > 1000

    def test_dot_bien_nhan_tho_thi_lo(self):
        lines = render_md.render_backlinks("X", ["L143-2025-QH15::D4::K1"], {})
        assert any("[Điều 4 khoản 1]" in x for x in lines)
        assert not any("[L143" in x for x in lines)


# ── Câu 13: mục lục ──────────────────────────────────────────────────────────────

class TestMucLuc:
    def test_moi_trang_co_phan_cuoi_trong_muc_luc(self):
        for p in _trang():
            s = bs4.BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
            if s.find(id=re.compile(r"-TRL$")):
                muc = s.select('.md-sidebar--secondary a.md-nav__link[href$="-TRL"]')
                assert muc and "Phần cuối" in muc[0].get_text(), p.name

    def test_phan_cuoi_la_tieu_de_rieng(self):
        """Đọc bảng Danh mục mẫu của TT 55 thì mục lục tô "Phần cuối", không tô Điều 5."""
        s = bs4.BeautifulSoup((SITE / "TT55-2026-BTC.html").read_text(encoding="utf-8"), "html.parser")
        h = s.find(id="TT55-2026-BTC-TRL")
        assert h is not None and h.name == "h2"
        bang = s.find(id="TT55-2026-BTC-TRL-T1")
        assert bang is not None and bang.find_previous(["h2", "h3"]) is h

    def test_ru_chuot_hien_du_ten(self):
        css = CSS.read_text(encoding="utf-8")
        khoi = re.search(r"\.md-nav__link:hover \.md-ellipsis[^{]*\{([^}]*)\}", css)
        assert khoi and "line-clamp: unset" in khoi.group(1)
        js = NAV_JS.read_text(encoding="utf-8")
        assert "function addTocTitles" in js and re.search(r"addTocTitles\(\);", js)
        assert "setAttribute('title', full)" in js
