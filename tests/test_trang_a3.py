"""Trang học từ bộ A3 (L6d phần 2, cổng GĐ2b B7): A3 ý 1 Lịch hiệu lực, ý 3 trang chủ đề có sơ đồ,
ý 7 liên kết sâu và in khổ A3; câu mở 22 nhắc ngày kiểm tra quá 30 ngày trên giao diện.

Kiểm trên trang đã dựng (`site/`), đối chiếu với dữ liệu gốc đọc độc lập (registry.json, thẻ và bảng sửa đổi của
thư viện, citations.json); phần chạy lúc xem (docs/js/legal_a3.js) chạy bằng node trong DOM giả tối thiểu.
Mỗi nhóm có ca đột biến cho thấy câu kiểm biết bắt sai.
"""

from __future__ import annotations

import copy
import functools
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import bs4
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ids
import render_a3

SITE = ROOT / "site"
LICH = SITE / "lich-hieu-luc.html"
CHU_DE = SITE / "chu-de"
A3_JS = ROOT / "docs" / "js" / "legal_a3.js"
CSS = ROOT / "docs" / "css" / "legal.css"
NODE = shutil.which("node") or "node"  # cổng luôn có node (C7)


def _soup(p: Path) -> bs4.BeautifulSoup:
    assert p.exists(), f"Chưa dựng {p.relative_to(ROOT)} (chạy build_all.py trước)"
    return bs4.BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")


@pytest.fixture(scope="module")
def du_lieu() -> dict:
    registry = json.loads((ROOT / "data" / "config" / "registry.json").read_text(encoding="utf-8"))
    cac_the, hang = render_a3.nap_tu_thu_vien()
    citations = json.loads((ROOT / "data" / "citations" / "citations.json").read_text(encoding="utf-8"))
    vb_map = render_a3.gop_van_ban(registry, cac_the)
    return {"registry": registry, "cac_the": cac_the, "hang": hang, "citations": citations, "vb_map": vb_map,
            "docs": {d["doc_id"]: d for d in registry["documents"]}, "rieng": _rieng_thu_vien()}


@functools.cache
def _rieng_thu_vien() -> dict:
    """hieu-luc-rieng.yaml của thư viện (trang lịch dựng từ đó), dạng khóa hieu_luc_rieng của bảng tình trạng
    (PĐX-2026-064)."""
    import tra_cuu
    cac_the, _ = render_a3.nap_tu_thu_vien()
    return {m: tra_cuu.dong_rieng_ra(r, "chinh")
            for m, r in sorted(render_a3.bang_tinh_trang.nap_rieng(cac_the).items())}


@pytest.fixture(scope="module")
def id_cac_trang() -> dict[Path, set[str]]:
    """id của mọi phần tử trên mọi trang đã dựng (để kiểm liên kết sâu)."""
    ra = {}
    for p in SITE.rglob("*.html"):
        s = bs4.BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
        ra[p.resolve()] = {el["id"] for el in s.find_all(attrs={"id": True})}
    return ra


def _loi_lien_ket(trang: Path, soup: bs4.BeautifulSoup, id_cac_trang: dict[Path, set[str]]) -> list[str]:
    """Mọi liên kết nội bộ của trang trỏ tới tệp có thật và neo có thật."""
    loi = []
    for a in soup.find_all("a", href=True):
        h = str(a["href"])
        if h.startswith(("http:", "https:", "mailto:", "javascript:")) or not h:
            continue
        tep, _, neo = h.partition("#")
        dich = (trang.parent / tep).resolve() if tep else trang.resolve()
        if dich not in id_cac_trang:
            loi.append(f"{h}: không có tệp")
        elif neo and neo not in id_cac_trang[dich]:
            loi.append(f"{h}: không có neo")
    return loi


def _ngay(h) -> str:
    return h["ngay_hieu_luc"].isoformat()


# ── A3 ý 1: Lịch hiệu lực ──────────────────────────────────────────────────────

def _loi_dai_moc(soup: bs4.BeautifulSoup, vb_map: dict, hang: list, rieng: dict | None = None) -> list[str]:
    """Đối chiếu dải mốc với dữ liệu gốc: mọi ngày hiệu lực, hết hiệu lực (kèm văn bản thay thế) của thẻ, mọi hàng
    bảng sửa đổi và mọi ngày hiệu lực, hết hiệu lực riêng (`rieng`: hieu-luc-rieng.yaml, mặc định của thư viện; dòng
    gắn sự kiện chưa ghi ngày không có mốc) có đúng một chỗ; không có mốc thừa; xếp theo ngày."""
    if rieng is None:
        rieng = _rieng_thu_vien()
    loi = []
    dong = soup.select("tr.moc")
    theo = {}
    for tr in dong:
        theo.setdefault((tr["data-loai"], tr["data-doc-id"], tr["data-ngay"]), []).append(tr)
    can = set()
    for did, v in vb_map.items():
        if v["ngay_hieu_luc"]:
            can.add(("hieu_luc", did, v["ngay_hieu_luc"]))
        if v["ngay_het_hieu_luc"]:
            can.add(("het_hieu_luc", did, v["ngay_het_hieu_luc"]))
            tr = theo.get(("het_hieu_luc", did, v["ngay_het_hieu_luc"]))
            if tr and tr[0]["data-boi"] != ", ".join(v["superseded_by"]):
                loi.append(f"{did}: văn bản thay thế {tr[0]['data-boi']!r} ≠ thẻ {v['superseded_by']}")
    for r in (rieng or {}).values():
        for loai, khoa in (("hieu_luc_rieng", "ngay_hieu_luc"), ("het_hieu_luc_rieng", "ngay_het_hieu_luc")):
            if r.get(khoa):
                can.add((loai, r["nut"].split("::")[0], str(r[khoa])))
    for k in can:
        if k not in theo:
            loi.append(f"thiếu mốc {k}")
    for h in hang:
        k = ("sua_doi", h["nut"].split("::")[0], _ngay(h))
        if k not in theo:
            loi.append(f"thiếu mốc sửa đổi {h['nut']} {_ngay(h)}")
            continue
        chu = " ".join(tr.get_text(" ") for tr in theo[k])
        if ids.nhan_nut(h["nut"]) not in chu or h["hanh_dong"] not in chu:
            loi.append(f"mốc {k} thiếu hàng {h['nut']} ({h['hanh_dong']})")
        if h.get("nut_moi") and not any(tr["data-boi"] == h["nut_moi"].split("::")[0] for tr in theo[k]):
            loi.append(f"mốc {k} thiếu văn bản sửa {h['nut_moi']}")
    so_hang = sum(len(tr.select("li")) for tr in dong if tr["data-loai"] == "sua_doi")
    if so_hang != len(hang):
        loi.append(f"{so_hang} hàng sửa đổi trên lịch, bảng có {len(hang)}")
    thua = [k for k in theo if k[0] != "sua_doi" and k not in can]
    loi += [f"mốc thừa {k}" for k in thua]
    ngay = [tr["data-ngay"] for tr in dong]
    if ngay != sorted(ngay):
        loi.append("dải mốc không xếp theo ngày")
    return loi


class TestLichHieuLuc:
    def test_dai_moc_khop_the_va_bang_sua_doi(self, du_lieu):
        bang = _soup(LICH).find(id="dai-moc-bang")
        assert bang is not None
        assert _loi_dai_moc(bang, du_lieu["vb_map"], du_lieu["hang"]) == []

    def test_ma_tran_linh_vuc_nam_du_moc(self, du_lieu):
        s = _soup(LICH)
        dong = {tr["id"]: tr for tr in s.find(id="dai-moc-bang").select("tr.moc")}
        o = s.select("table.ma-tran-lich a.o-moc")
        assert len(o) == len(dong) > 0
        nam = [th.get_text() for th in s.select("table.ma-tran-lich thead th")][1:]
        for a in o:
            tr = dong.get(a["href"][1:])
            assert tr is not None, a["href"]
            td = a.find_parent("td")
            cot = td.find_parent("tr").find_all("td").index(td)
            assert nam[cot] == tr["data-ngay"][:4], (a["href"], nam[cot])
            vb = du_lieu["vb_map"].get(tr["data-doc-id"]) or {}
            assert a.find_parent("tr")["data-chu-de"] == (vb.get("chu_de_chinh") or "khac")

    def test_lien_ket_tren_lich_tro_dung_nut(self, du_lieu, id_cac_trang):
        s = _soup(LICH)
        assert _loi_lien_ket(LICH, s, id_cac_trang) == []
        sau = s.select("a.lien-ket-sau-moc")
        assert sau, "lịch phải có liên kết sâu tới điều, khoản"
        for a in sau:
            assert a["href"].endswith("#" + ids.to_anchor(a["title"])), a

    def test_phan_thieu_ghi_ro(self, du_lieu):
        s = _soup(LICH)
        h = s.find(id="phan-thieu")
        assert h is not None
        chu = h.find_next("div", class_="phan-thieu").get_text(" ")
        assert "Hiệu lực riêng từng điều" in chu and "phiếu đóng L6d" in chu
        for did, v in du_lieu["vb_map"].items():
            if not v["ngay_hieu_luc"] or not v["tinh_trang"]:
                assert v["so_hieu"] in chu, f"{did} thiếu ngày hiệu lực/tình trạng nhưng không có ở Phần còn thiếu"

    def test_du_kien_tach_rieng_khong_lam_can_cu(self, du_lieu):
        s = _soup(LICH)
        h = s.find(id="du-kien")
        assert "không làm căn cứ" in h.get_text()
        chu = h.find_next("ul").get_text(" ")
        for did, v in du_lieu["vb_map"].items():
            if v["du_kien"]:
                assert v["du_kien"][:40] in chu, did

    def test_cac_moc_gop_hang_theo_ngay_va_van_ban(self):
        from datetime import date
        vb = {"A": {"ngay_hieu_luc": "2026-01-01", "ngay_het_hieu_luc": "", "superseded_by": [], "chu_de_chinh": "x"},
              "B": {"ngay_hieu_luc": "2025-01-01", "ngay_het_hieu_luc": "2026-01-01", "superseded_by": ["A"],
                    "chu_de_chinh": "x"}}
        hang = [{"nut": "B::D1", "hanh_dong": "sửa đổi", "nut_moi": "A::D2", "ngay_hieu_luc": date(2026, 2, 1), "bang": "t"},
                {"nut": "B::D3", "hanh_dong": "bãi bỏ", "nut_moi": "A::D2", "ngay_hieu_luc": date(2026, 2, 1), "bang": "t"}]
        m = render_a3.cac_moc(vb, hang, {})
        assert [(x["ngay"], x["loai"], x["doc_id"]) for x in m] == [
            ("2025-01-01", "hieu_luc", "B"), ("2026-01-01", "het_hieu_luc", "B"), ("2026-01-01", "hieu_luc", "A"),
            ("2026-02-01", "sua_doi", "B")]
        assert m[1]["boi"] == "A" and len(m[3]["chi_tiet"]) == 2 and m[3]["boi"] == "A"

    def test_dot_bien_bo_hang_sua_doi_hoac_moc_thi_lo(self, du_lieu):
        vb_map, hang, the = du_lieu["vb_map"], du_lieu["hang"], du_lieu["cac_the"]
        nut = render_a3.cac_nut_co_that(ROOT / "data" / "documents")

        def loi(moc):
            return _loi_dai_moc(bs4.BeautifulSoup(render_a3.bang_dai_moc(moc, vb_map, nut, ""), "html.parser"), vb_map, hang,
                                {})  # mốc dựng không kèm hiệu lực riêng

        assert loi(render_a3.cac_moc(vb_map, hang, the)) == []
        assert loi(render_a3.cac_moc(vb_map, hang[1:], the))  # bỏ một hàng bảng sửa đổi
        vb2 = copy.deepcopy(vb_map)
        did = next(d for d, v in vb2.items() if v["ngay_hieu_luc"])
        vb2[did]["ngay_hieu_luc"] = ""
        assert loi(render_a3.cac_moc(vb2, hang, the))  # bỏ một ngày hiệu lực
        dao = render_a3.cac_moc(vb_map, hang, the)
        dao[0], dao[-1] = dao[-1], dao[0]
        assert loi(dao)  # đảo thứ tự

    def test_dot_bien_bo_moc_hieu_luc_rieng_thi_lo(self, du_lieu):
        """PĐX-2026-064: thư viện có hieu-luc-rieng.yaml thật; lịch thiếu mốc hiệu lực riêng phải bị bắt."""
        vb_map, hang, the, rieng = du_lieu["vb_map"], du_lieu["hang"], du_lieu["cac_the"], du_lieu["rieng"]
        nut = render_a3.cac_nut_co_that(ROOT / "data" / "documents")

        def loi(moc):
            return _loi_dai_moc(bs4.BeautifulSoup(render_a3.bang_dai_moc(moc, vb_map, nut, ""), "html.parser"),
                                vb_map, hang, rieng)

        assert any(r.get("ngay_hieu_luc") for r in rieng.values()), "thư viện phải có dòng hiệu lực riêng có ngày"
        assert loi(render_a3.cac_moc(vb_map, hang, the, rieng)) == []
        assert loi(render_a3.cac_moc(vb_map, hang, the))  # bỏ mốc hiệu lực riêng


# ── A3 ý 3: trang chủ đề có sơ đồ ─────────────────────────────────────────────

def _bac(b: str) -> tuple[int, int]:
    return (0, int(b)) if b.isdigit() else (1, 0)


def _canh_mong_doi(dids: set[str], du_lieu: dict) -> dict[tuple[str, str, str], int]:
    """Cạnh tính độc lập từ registry (quan hệ trong thẻ) và citations.json (dẫn chiếu VALIDATED giữa hai văn bản)."""
    ra: dict[tuple[str, str, str], int] = {}
    for a in dids:
        d = du_lieu["docs"][a]
        cap = ([("sua_doi", a, b) for b in d.get("amends", [])] + [("sua_doi", b, a) for b in d.get("amended_by", [])]
               + [("thay_the", a, b) for b in d.get("supersedes", [])]
               + ([("thay_the", d["superseded_by"], a)] if d.get("superseded_by") else [])
               + [("huong_dan", a, b) for b in d.get("guides", [])] + [("huong_dan", b, a) for b in d.get("guided_by", [])])
        for loai, tu, den in cap:
            if tu in dids and den in dids and tu != den:
                ra[(tu, den, loai)] = 0
    for c in du_lieu["citations"]["citations"]:
        if c.get("status") != "VALIDATED" or not c.get("targets"):
            continue
        tu = c["source"]["node"].split("::")[0]
        for den in {t.split("::")[0] for t in c["targets"]}:
            if den != tu and tu in dids and den in dids:
                ra[(tu, den, "dan_chieu")] = ra.get((tu, den, "dan_chieu"), 0) + 1
    return ra


def _loi_so_do(svg: bs4.Tag, dids: set[str], du_lieu: dict) -> list[str]:
    loi = []
    nut = {g["data-doc-id"]: g for g in svg.select("g.nut-vb")}
    if set(nut) != dids:
        loi.append(f"nút sơ đồ khác văn bản của chủ đề: thừa {set(nut) - dids}, thiếu {dids - set(nut)}")
    vb = du_lieu["vb_map"]
    for d, g in nut.items():
        if d in vb and g["data-bac"] != vb[d]["thu_bac"]:
            loi.append(f"{d}: bậc {g['data-bac']} ≠ thẻ {vb[d]['thu_bac']}")
    for a in nut:
        for b in nut:
            if a in vb and b in vb and _bac(vb[a]["thu_bac"]) < _bac(vb[b]["thu_bac"]) \
                    and float(nut[a]["data-y"]) >= float(nut[b]["data-y"]):
                loi.append(f"{a} (bậc {vb[a]['thu_bac']}) không nằm trên {b} (bậc {vb[b]['thu_bac']})")
    canh = {(p["data-tu"], p["data-den"], p["data-loai"]): int(p["data-so"]) for p in svg.select("path.canh")}
    mong = _canh_mong_doi(dids, du_lieu)
    if set(canh) != set(mong):
        loi.append(f"cạnh thiếu {sorted(set(mong) - set(canh))[:5]}, thừa {sorted(set(canh) - set(mong))[:5]}")
    for k, so in mong.items():
        if k[2] == "dan_chieu" and canh.get(k) != so:
            loi.append(f"{k}: {canh.get(k)} dẫn chiếu ≠ {so}")
    return loi


def _dids_chu_de(slug: str, du_lieu: dict) -> set[str]:
    return {d for d, v in du_lieu["vb_map"].items() if v["chu_de_chinh"] == slug or slug in v["chu_de_phu"]}


class TestTrangChuDe:
    def test_moi_chu_de_cua_the_co_trang_va_so_do(self, du_lieu):
        cd = {v["chu_de_chinh"] for v in du_lieu["vb_map"].values() if v["chu_de_chinh"]} | \
             {x for v in du_lieu["vb_map"].values() for x in v["chu_de_phu"]}
        assert cd and {p.stem for p in CHU_DE.glob("*.html")} == cd
        for slug in cd:
            assert _soup(CHU_DE / f"{slug}.html").select_one(".so-do-chu-de svg.so-do") is not None, slug

    def test_so_do_dung_van_ban_thu_bac_va_quan_he(self, du_lieu):
        for p in sorted(CHU_DE.glob("*.html")):
            svg = _soup(p).select_one("svg.so-do")
            assert _loi_so_do(svg, _dids_chu_de(p.stem, du_lieu), du_lieu) == [], p.name

    def test_bang_quan_he_khop_so_do(self):
        for p in sorted(CHU_DE.glob("*.html")):
            s = _soup(p)
            a = {(t["data-tu"], t["data-den"], t["data-loai"]) for t in s.select("table.quan-he tr[data-loai]")}
            b = {(t["data-tu"], t["data-den"], t["data-loai"]) for t in s.select("svg.so-do path.canh")}
            assert a == b, p.name

    def test_nut_trong_kho_mo_duoc_trang_ngoai_kho_ghi_ro(self, du_lieu, id_cac_trang):
        for p in sorted(CHU_DE.glob("*.html")):
            s = _soup(p)
            assert _loi_lien_ket(p, s, id_cac_trang) == [], p.name
            for g in s.select("g.nut-vb"):
                v = du_lieu["vb_map"][g["data-doc-id"]]
                cha = g.find_parent("a")
                if v["trong_kho"]:
                    assert cha is not None and cha["href"].startswith(f"../{v['path']}#"), g["data-doc-id"]
                else:
                    assert cha is None and "nut-vb--ngoai-kho" in g["class"], g["data-doc-id"]

    def test_hang_ghi_nhan_thu_bac_lay_tu_du_lieu(self, du_lieu):
        s = _soup(CHU_DE / "dau-tu.html")
        nhan = [t.get_text() for t in s.select("svg.so-do text.nhan-bac")]
        bac = sorted({du_lieu["vb_map"][d]["thu_bac"] for d in _dids_chu_de("dau-tu", du_lieu)}, key=_bac)
        assert len(nhan) == len(bac)
        for n, b in zip(nhan, bac):
            assert n.startswith(f"Bậc {b}:" if b else "Thứ bậc chưa ghi:"), (n, b)

    def test_dot_bien_dao_thu_bac_hoac_bo_canh_thi_lo(self, du_lieu, monkeypatch):
        vb, dc = du_lieu["vb_map"], render_a3.dem_dan_chieu(du_lieu["citations"])
        dids = sorted(_dids_chu_de("dau-tu", du_lieu))

        def loi(dem=dc):
            canh = render_a3.cac_canh(dids, vb, dem)
            svg = bs4.BeautifulSoup(render_a3.svg_so_do(dids, vb, canh, "../"), "html.parser").select_one("svg")
            return _loi_so_do(svg, set(dids), du_lieu)

        assert loi() == []
        with monkeypatch.context() as m:
            m.setattr(render_a3, "_khoa_bac", lambda b: (0, -int(b)) if b.isdigit() else (1, 0))  # đảo thứ bậc
            assert loi()
        goc = render_a3.cac_canh
        with monkeypatch.context() as m:
            m.setattr(render_a3, "cac_canh", lambda *a: goc(*a)[1:])  # bỏ một cạnh
            assert loi()
        assert loi({k: v + 1 for k, v in dc.items()})  # đếm dẫn chiếu sai


# ── A3 ý 7: liên kết sâu, in khổ A3 ───────────────────────────────────────────

def _loi_lien_ket_sau(soup: bs4.BeautifulSoup, doc: dict) -> list[str]:
    """Mọi khoản, điểm có neo là liên kết sâu tới chính nó (rỗng chữ, có lời thường ở chú thích)."""
    loi = []
    # Bảng id → phần tử ĐẦU TIÊN mang id đó (đúng như soup.find(id=...)), dựng một lần cho cả trang: tra từng neo bằng
    # soup.find duyệt lại cả cây mỗi lần (~84 giây mỗi lượt cổng, K2).
    theo_id: dict = {}
    for el in soup.find_all(id=True):
        theo_id.setdefault(el["id"], el)

    def di(n):
        if n.get("type") in ("CLAUSE", "POINT"):
            el = theo_id.get(n["anchor"])
            if el is None or el.name != "a" or "lien-ket-sau" not in (el.get("class") or []):
                loi.append(f"{n['id']}: không có liên kết sâu")
            elif el.get("href") != "#" + n["anchor"] or ids.nhan_nut(n["id"]) not in (el.get("title") or "") \
                    or el.get_text().strip():
                loi.append(f"{n['id']}: liên kết sâu sai {el}")
        for c in n.get("children") or []:
            di(c)

    for n in doc.get("nodes") or []:
        di(n)
    for a in soup.select("a.lien-ket-sau"):  # mọi neo khác (Mục không tên, phần mở đầu…) cũng trỏ đúng chính nó
        if a.get("href") != "#" + str(a.get("id")) or a.get_text().strip():
            loi.append(f"liên kết sâu sai {a}")
    return loi


class TestLienKetSauIn:
    def test_moi_khoan_diem_co_lien_ket_sau_toi_chinh_no(self):
        so = 0
        for f in sorted((ROOT / "data" / "documents").glob("*.json")):
            doc = json.loads(f.read_text(encoding="utf-8"))
            s = _soup(SITE / doc.get("field", "luat-dau-tu") / f"{doc['doc_id']}.html")
            assert _loi_lien_ket_sau(s, doc) == [], doc["doc_id"]
            so += len(s.select("a.lien-ket-sau"))
        assert so > 10000

    def test_dieu_va_van_ban_co_dia_chi_rieng(self):
        for f in sorted((ROOT / "data" / "documents").glob("*.json")):
            doc = json.loads(f.read_text(encoding="utf-8"))
            s = _soup(SITE / doc.get("field", "luat-dau-tu") / f"{doc['doc_id']}.html")
            assert s.find(id=ids.to_anchor(doc["doc_id"])) is not None
            for n in doc["nodes"]:
                for c in [n] + n.get("children", []):
                    if c.get("type") == "ARTICLE":
                        h = s.find(id=c["anchor"])
                        assert h is not None and h.find("a", class_="headerlink", href="#" + c["anchor"]), c["id"]

    def test_moi_trang_co_nut_in_a3_va_chep_lien_ket(self):
        trang = sorted((SITE / "luat-dau-tu").glob("*.html")) + [LICH] + sorted(CHU_DE.glob("*.html"))
        assert len(trang) > 20
        for p in trang:
            s = _soup(p)
            assert s.select_one(".a3-cong-cu button.nut-in-a3") is not None, p.name
            assert s.select_one(".a3-cong-cu button.nut-chep-lien-ket") is not None, p.name
            assert any(str(x.get("src", "")).endswith("js/legal_a3.js") for x in s.find_all("script")), p.name

    def test_css_in_kho_a3(self):
        css = CSS.read_text(encoding="utf-8")
        assert re.search(r"@page\s+kho-a3\s*\{\s*size:\s*A3\s+landscape", css)
        m = re.search(r"@media print\s*\{(.*)\}\s*$", css, re.S)
        assert m, "thiếu @media print"
        assert re.search(r"body\.in-a3\s*\{\s*page:\s*kho-a3", m.group(1))
        assert re.search(r"\.md-sidebar[^{]*\{\s*display:\s*none", m.group(1))
        assert re.search(r"a\.lien-ket-sau::before\s*\{\s*content:\s*\"\\00B6\"", css)

    def test_lien_ket_sau_khong_them_chu_vao_trang(self):
        s = _soup(SITE / "luat-dau-tu" / "L143-2025-QH15.html")
        assert all(not a.get_text().strip() for a in s.select("a.lien-ket-sau"))

    def test_js_in_kho_a3_va_chep_lien_ket(self):
        _chay_node("in_a3")

    def test_dot_bien_bo_lien_ket_sau_thi_lo(self):
        f = ROOT / "data" / "documents" / "L143-2025-QH15.json"
        doc = json.loads(f.read_text(encoding="utf-8"))
        s = _soup(SITE / "luat-dau-tu" / "L143-2025-QH15.html")
        assert _loi_lien_ket_sau(s, doc) == []
        k = [a for a in s.select("a.lien-ket-sau") if re.search(r"-K\d+$", a["id"])]
        del k[0]["href"]  # khoản mất liên kết
        k[1]["class"] = []  # khoản mất lớp liên kết sâu
        loi = " ".join(_loi_lien_ket_sau(s, doc))
        assert k[0]["id"] in loi and ids.to_anchor(k[1]["id"]) in loi.replace("::", "-")

    def test_dot_bien_id_trung_dung_truoc_lien_ket_sau_thi_lo(self):
        """Tra neo bằng bảng id (K2) phải giữ nghĩa của soup.find: phần tử ĐẦU TIÊN mang id. Chèn một phần tử khác
        cùng id đứng trước liên kết sâu của một khoản → khoản đó phải bị báo."""
        f = ROOT / "data" / "documents" / "L143-2025-QH15.json"
        doc = json.loads(f.read_text(encoding="utf-8"))
        s = _soup(SITE / "luat-dau-tu" / "L143-2025-QH15.html")
        k = next(a for a in s.select("a.lien-ket-sau") if re.search(r"-K\d+$", a["id"]))
        gia = s.new_tag("span", id=k["id"])
        s.body.insert(0, gia)
        assert k["id"] in " ".join(_loi_lien_ket_sau(s, doc)).replace("::", "-")

    def test_dot_bien_in_a3_thi_lo(self, tmp_path):
        src = A3_JS.read_text(encoding="utf-8")
        for cu, moi in [("body.classList.add('in-a3')", "body.classList.add('in-a4')"),
                        ("ds[i].setAttribute('open', '');", ";"),
                        ("if (coHam(win, 'print')) win.print();", ";")]:
            assert cu in src
            p = tmp_path / "dot_bien.js"
            p.write_text(src.replace(cu, moi), encoding="utf-8")
            assert _chay_node("in_a3", p, ky_vong_dat=False) != 0, cu


# ── Câu mở 22: nhắc ngày kiểm tra quá 30 ngày trên giao diện ────────────────

HARNESS = r"""
'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const [tep, tinhHuong] = process.argv.slice(1);
class CL { constructor(){ this.s = new Set(); } add(c){ this.s.add(c); } remove(c){ this.s.delete(c); }
  contains(c){ return this.s.has(c); } }
class El {
  constructor(tag, attrs, cls){ this.tagName = tag; this.attrs = Object.assign({}, attrs || {}); this.classList = new CL();
    (cls || []).forEach(c => this.classList.add(c)); this.children = []; this.parentNode = null; this.nextSibling = null;
    this.textContent = ''; this.ls = {}; }
  set className(v){ this.classList = new CL(); String(v).split(' ').forEach(c => c && this.classList.add(c)); }
  get className(){ return [...this.classList.s].join(' '); }
  getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; }
  setAttribute(k, v){ this.attrs[k] = String(v); }
  removeAttribute(k){ delete this.attrs[k]; }
  appendChild(c){ c.parentNode = this; this.children.push(c); return c; }
  insertBefore(c, ref){ c.parentNode = this; const i = ref ? this.children.indexOf(ref) : -1;
    if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c; }
  addEventListener(t, f){ (this.ls[t] = this.ls[t] || []).push(f); }
  removeEventListener(t, f){ this.ls[t] = (this.ls[t] || []).filter(x => x !== f); }
  fire(t){ (this.ls[t] || []).slice().forEach(f => f({ type: t })); }
}
function taoDoc(bang){
  const doc = new El('#document');
  doc.body = new El('body');
  doc.readyState = 'loading';  // khởi động tự động chờ DOMContentLoaded (không bắn) → kiểm thử tự gọi từng hàm
  doc.createElement = t => new El(t);
  doc.querySelectorAll = sel => {
    if (sel === 'details:not([open])') return (bang.details || []).filter(d => d.getAttribute('open') === null);
    return bang[sel] || [];
  };
  doc.getElementById = id => (bang['#' + id] || [null])[0];
  return doc;
}
function nap(doc, win){
  const ctx = { console, Date, Math, String, Set, Promise };
  ctx.window = win; win.document = doc;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(tep, 'utf8'), ctx, { filename: tep });
  return win.__LEGAL_A3__;
}
function taoWin(){ const w = new El('#window'); w.inLan = 0; w.print = () => { w.inLan++; }; return w; }

if (tinhHuong === 'nhac') {
  const doc = taoDoc({}), api = nap(doc, taoWin());
  assert.strictEqual(api.SO_NGAY_NHAC, 30);
  assert.strictEqual(api.soNgayGiua('2026-10-01', '2026-10-31'), 30);
  assert.strictEqual(api.loiNhacKiemTra('2026-10-01', '2026-10-31'), null, '30 ngày: chưa quá');
  const l31 = api.loiNhacKiemTra('2026-10-01', '2026-11-01');
  assert.ok(l31 && l31.includes('31 ngày') && l31.includes('quá 30') && l31.includes('01/10/2026'), l31);
  assert.ok((api.loiNhacKiemTra('', '2026-11-01') || '').includes('chưa ghi ngày kiểm tra'));
  assert.ok(api.loiNhacKiemTra('2025-12-31', '2026-02-15'), 'qua năm');
  // gắn lên trang: khối hiệu lực (p bên trong), mục danh sách (span ngay sau)
  const khoiCu = new El('div', { 'data-ngay-kiem-tra': '2026-09-01' }, ['hieu-luc']);
  const khoiMoi = new El('div', { 'data-ngay-kiem-tra': '2026-10-25' }, ['hieu-luc']);
  const li = new El('li'); const sp = new El('span', { 'data-ngay-kiem-tra': '' }, ['ngay-kiem-tra']); li.appendChild(sp);
  const doc2 = taoDoc({ '[data-ngay-kiem-tra]': [khoiCu, khoiMoi, sp] });
  const so = api.apDungNhac(doc2, '2026-11-08');
  assert.strictEqual(so, 2);
  assert.strictEqual(khoiCu.children.length, 1);
  assert.ok(khoiCu.children[0].classList.contains('nhac-kiem-tra') && khoiCu.children[0].textContent.includes('68 ngày'));
  assert.strictEqual(khoiMoi.children.length, 0, 'mới kiểm tra 14 ngày: không nhắc');
  assert.strictEqual(li.children.length, 2);
  assert.ok(li.children[1].textContent.includes('chưa ghi ngày kiểm tra'));
  assert.strictEqual(api.apDungNhac(doc2, '2026-11-08'), 0, 'không gắn hai lần');
  // mốc của lịch
  assert.strictEqual(api.phanLoaiMoc('2026-11-07', '2026-11-08'), 'da-qua');
  assert.strictEqual(api.phanLoaiMoc('2026-11-08', '2026-11-08'), 'hom-nay');
  assert.strictEqual(api.phanLoaiMoc('2027-01-01', '2026-11-08'), 'sap-toi');
  const tr = new El('tr', { 'data-ngay': '2027-01-01' }, ['moc']);
  api.apDungMoc(taoDoc({ 'tr.moc[data-ngay], a.o-moc[data-ngay]': [tr] }), '2026-11-08');
  assert.ok(tr.classList.contains('moc--sap-toi'));
} else if (tinhHuong === 'in_a3') {
  const d1 = new El('details'), d2 = new El('details', { open: '' });
  const nutIn = new El('button', {}, ['nut-in-a3']), nutChep = new El('button', {}, ['nut-chep-lien-ket']);
  const doc = taoDoc({ details: [d1, d2], '.nut-in-a3': [nutIn], '.nut-chep-lien-ket': [nutChep] });
  const win = taoWin();
  let chep = null;
  win.location = { href: 'http://x/luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D6-K1' };
  win.navigator = { clipboard: { writeText: s => { chep = s; return Promise.resolve(); } } };
  const api = nap(doc, win);
  assert.strictEqual(api.ganNut(doc, win), 2);
  nutIn.fire('click');
  assert.strictEqual(win.inLan, 1, 'phải gọi in');
  assert.ok(doc.body.classList.contains('in-a3'), 'body phải có lớp in-a3');
  assert.strictEqual(d1.getAttribute('open'), '', 'khối thu gọn phải mở khi in');
  win.fire('afterprint');
  assert.ok(!doc.body.classList.contains('in-a3'), 'in xong bỏ lớp in-a3');
  assert.strictEqual(d1.getAttribute('open'), null, 'in xong đóng lại khối đã mở');
  assert.strictEqual(d2.getAttribute('open'), '', 'khối vốn mở giữ nguyên');
  nutChep.fire('click');
  assert.strictEqual(chep, 'http://x/luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D6-K1');
}
console.log('OK ' + tinhHuong);
"""


def _chay_node(tinh_huong: str, tep: Path = A3_JS, ky_vong_dat: bool = True) -> int:
    r = subprocess.run([NODE, "-e", HARNESS, str(tep), tinh_huong], capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    if ky_vong_dat:
        assert r.returncode == 0, r.stdout + r.stderr
        assert f"OK {tinh_huong}" in r.stdout
    return r.returncode


class TestNhacKiemTra:
    def test_giao_dien_nhac_kiem_tra_qua_30_ngay(self):
        _chay_node("nhac")

    def test_trang_mang_ngay_kiem_tra_cua_the_de_nhac_kiem_tra_qua_30_ngay(self, du_lieu):
        idx = _soup(SITE / "index.html")
        sp = idx.select("span.ngay-kiem-tra[data-ngay-kiem-tra]")
        trong = [d for d, v in du_lieu["docs"].items() if v.get("status") == "IN_CORPUS"]
        assert len(sp) == len(trong)
        for d in trong:
            kt = (du_lieu["docs"][d].get("hieu_luc") or {}).get("ngay_kiem_tra", "")
            s = _soup(SITE / du_lieu["docs"][d]["path"])
            k = s.select_one("div.hieu-luc")
            assert k is not None and k.get("data-ngay-kiem-tra") == kt, d
            li = next(x for x in idx.find("article").find_all("li")
                      if x.find("a", href=re.compile(re.escape(d) + r"\.html$")))
            assert li.select_one("span.ngay-kiem-tra")["data-ngay-kiem-tra"] == kt, d
        for p in sorted(CHU_DE.glob("*.html")):
            n = len(_soup(p).select("table.vb-chu-de span.ngay-kiem-tra[data-ngay-kiem-tra]"))
            assert n == len(_dids_chu_de(p.stem, du_lieu)), p.name

    def test_dot_bien_nhac_kiem_tra_qua_30_ngay(self, tmp_path):
        src = A3_JS.read_text(encoding="utf-8")
        for cu, moi in [("if (d > soNgay) {", "if (d >= soNgay) {"),
                        ("var SO_NGAY_NHAC = 30;", "var SO_NGAY_NHAC = 60;"),
                        ("nhac.className = 'nhac-kiem-tra';", "nhac.className = 'nhac';"),
                        ("if (!loi) continue;", "if (loi) continue;")]:
            assert cu in src
            p = tmp_path / "dot_bien.js"
            p.write_text(src.replace(cu, moi), encoding="utf-8")
            assert _chay_node("nhac", p, ky_vong_dat=False) != 0, cu
