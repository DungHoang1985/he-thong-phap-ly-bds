"""tests/test_bang_tinh_trang.py
N1 (K3b, 13/11/2026; rà soát kiến trúc 12/11/2026 mục 3.2): MỘT nguồn hiệu lực — scripts/bang_tinh_trang.py.

Trước K3b, tình trạng hiệu lực tính ở 7 nơi và lệch nhau thật: NĐ 30/2020 (hieu_luc.py: CHƯA ĐỦ CƠ SỞ; máy dẫn chiếu:
còn hiệu lực), 90 nút nằm trong nút bị bãi bỏ (tra_cuu: «đã bãi bỏ») không có gì trên trang tại chính nút, ba cách gộp
hàng sửa đổi trùng. Kiểm ở đây:
  1. Ngang hàng: bảng = hieu_luc.tai_ngay (văn bản) và tra_cuu.tai_ngay (nút) tại MỌI mốc ±1 ngày — bảng chỉ gọi lại
     hai hàm giữ quy tắc, không viết lại quy tắc.
  2. A4 (20 ca) và B3 (26 ca) đã khóa băm, chạy QUA BẢNG dựng trên bản chụp tests/the_gd2a, tests/the_gd2b_b3.
  3. Tệp đã ghi (data/hieu_luc/bang_tinh_trang.json, docs/js/tinh_trang.js) khớp bảng tính lại; trang có dòng báo ở
     mọi nút nằm trong nút bị bãi bỏ (hai chiều), chỗ ghi tình trạng tại ngày xem ở mọi trang văn bản, trang chủ.
  4. JS (legal_a3.js) tra đoạn đúng như Python trên bảng thật; NĐ 30/2020 hiện «Chưa đủ cơ sở» theo ngày mở trang
     (anh Dũng chọn 13/11/2026).
  5. Máy dẫn chiếu dùng cùng quy tắc (anh Dũng chọn 13/11/2026 «Dùng chung quy tắc»): NĐ 30/2020 → None.
Từ PĐX-2026-075 (27/11/2026) thẻ NĐ 30/2020 có tình trạng; ý 4, 5 kiểm trên bản giả xóa tình trạng của thẻ đó trong bộ
nhớ (E-P077-01), phần so JS với Python vẫn chạy trên bảng thật.
Các ca đột biến (tên có dot_bien) làm hỏng bảng, JS, trang, máy dẫn chiếu theo từng cách và đòi kiểm thử bắt được.
"""

from __future__ import annotations

import copy
from datetime import date, timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys

from bs4 import BeautifulSoup
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import bang_tinh_trang as bt
import hieu_luc
import ids
import thu_vien
import tra_cuu

SITE = ROOT / "site"
A3_JS = ROOT / "docs" / "js" / "legal_a3.js"
NODE = shutil.which("node") or "node"
XA = (date(1990, 1, 1), date(2100, 1, 1))


@pytest.fixture(scope="module")
def nguon():
    return bt.nap()


@pytest.fixture(scope="module")
def bang(nguon):
    cac_the, hang, cay = nguon
    return bt.lap_bang(cac_the, hang, cay, rieng=bt.nap_rieng(cac_the))  # như --ghi, RENDER (PĐX-2026-064)


def cac_moc(bang: dict, did: str, ma: str | None = None) -> list[date]:
    """Mốc của văn bản (và của nút nếu có đoạn riêng), mỗi mốc ±1 ngày, cộng hai ngày xa."""
    moc = {date.fromisoformat(d[0]) for d in (bang["van_ban"].get(did) or {"doan": []})["doan"] if d[0]}
    if ma and ma in bang["nut"]:
        moc |= {date.fromisoformat(bang["hang"][i]["ngay_hieu_luc"]) for i in bang["nut"][ma]["pham_vi"]}
        moc |= {date.fromisoformat(d[0]) for d in bang["nut"][ma]["doan"] if d[0]}
    return sorted({m + timedelta(days=k) for m in moc for k in (-1, 0, 1)} | set(XA))


def lech_van_ban(bang: dict, cac_the: dict, dids) -> list[str]:
    loi = []
    for did in dids:
        for x in cac_moc(bang, did):
            a, m = hieu_luc.tai_ngay(did, x, cac_the), bt.tra_van_ban(bang, did, x)
            k = [t for t in hieu_luc.TRUONG_SO if a[t] != m[t]]
            if k:
                loi.append(f"{did} tại {x}: {[(t, a[t], m[t]) for t in k]}")
    return loi


def _chuan(v):
    return sorted(set(v)) if isinstance(v, list) else v


def lech_nut(bang: dict, nguon, cac_ma) -> list[str]:
    cac_the, hang, cay = nguon
    loi, cac_nut = [], set(cay.nut)
    rieng = bt.nap_rieng(cac_the)  # cùng hieu-luc-rieng.yaml bảng đã dùng (PĐX-2026-064)
    for ma in cac_ma:
        for x in cac_moc(bang, tra_cuu.doc_id_cua(ma), ma):
            a = tra_cuu.tai_ngay(ma, x, cay, hang, cac_the, hom_nay=x, rieng=rieng)
            m = bt.tra_nut(bang, ma, x, cac_nut)
            k = [t for t in tra_cuu.TRUONG_SO if _chuan(a[t]) != _chuan(m[t])]
            if k:
                loi.append(f"{ma} tại {x}: {[(t, a[t], m[t]) for t in k]}")
    return loi


# ------------------------------------------------------------------ 1. ngang hàng với hai hàm giữ quy tắc

def test_ngang_hang_van_ban_moi_moc(bang, nguon):
    cac_the = nguon[0]
    assert len(bang["van_ban"]) >= len(cac_the)
    loi = lech_van_ban(bang, cac_the, sorted(bang["van_ban"]))
    assert not loi, f"{len(loi)} lệch:\n" + "\n".join(loi[:10])


def test_ngang_hang_nut_co_doan_rieng_moi_moc(bang, nguon):
    assert len(bang["nut"]) >= 1000, "bảng phải có nút có hàng sửa đổi trong phạm vi"
    loi = lech_nut(bang, nguon, sorted(bang["nut"]))
    assert not loi, f"{len(loi)} lệch:\n" + "\n".join(loi[:10])


def test_nut_khong_co_doan_rieng_khong_co_hang_trong_pham_vi_va_suy_dung_tu_van_ban(bang, nguon):
    cac_the, hang, cay = nguon
    rieng = set(bang["nut"])
    con_lai = sorted(m for m in cay.nut if m not in rieng)
    assert len(con_lai) > 10000
    for ma in con_lai:
        kq = tra_cuu.tai_ngay(ma, XA[1], cay, hang, cac_the, hom_nay=XA[1])
        assert not kq["chi_tiet_hang"], (ma, kq["chi_tiet_hang"][:2])
    # mỗi văn bản: một nút không có đoạn riêng, ở mọi mốc của văn bản
    mot_nut = {}
    for ma in con_lai:
        mot_nut.setdefault(tra_cuu.doc_id_cua(ma), ma)
    loi = lech_nut(bang, nguon, sorted(mot_nut.values()))
    assert not loi, loi[:10]


def test_mot_cach_gop_hang_trung_cho_trang_lich_va_bang(bang, nguon):
    """L59-2020-QH14::D25 có 3 hàng cùng ngày 2025-07-01 (hai «sửa đổi» khác nút sửa, một «bổ sung»): trang và lịch
    đều 3 dòng (theo khoa_hien_thi), tra_cuu gộp tình trạng còn 2 khóa (B3-02, B3-19)."""
    hang = nguon[1]
    d25 = [h for h in bang["hang"] if h["nut"] == "L59-2020-QH14::D25" and h["ngay_hieu_luc"] == "2025-07-01"]
    assert len(d25) == 3 and len({h["khoa"] for h in d25}) == 2
    import render_a3
    import render_md
    assert [bt.khoa_hien_thi(h) for h in render_md.lap_ban_do_sua_doi(hang)["L59-2020-QH14::D25"]] == \
        [bt.khoa_hien_thi(h) for h in bt.gop_hang(hang) if h["nut"] == "L59-2020-QH14::D25"]
    lich = [h for m in render_a3.cac_moc({}, hang, nguon[0]) for h in m["chi_tiet"]]
    assert sorted(map(bt.khoa_hien_thi, lich)) == sorted(map(bt.khoa_hien_thi, bt.gop_hang(hang)))
    assert len(bang["hang"]) == len({bt.khoa_hien_thi(h) for h in hang})


# ------------------------------------------------------------------ 2. A4, B3 qua bảng (bản chụp)

def _the_a4():
    tm = ROOT / "tests" / "the_gd2a"
    return thu_vien.doc_tat_ca_the(thu_vien.doc_quy_tac(ROOT / "data" / "config" / "ingest_rules.json"), goc=tm, them=[])


def test_a4_hai_muoi_ca_qua_bang_tren_ban_chup():
    cac_the = _the_a4()
    ca = json.loads((ROOT / "tests" / "ca_tai_ngay_a4.json").read_text(encoding="utf-8"))["ca"]
    bang = bt.lap_bang(cac_the, [], tra_cuu.CayNut(), them_doc_id=[c["doc_id"] for c in ca])
    dat = [c["ma"] for c in ca if all(bt.tra_van_ban(bang, c["doc_id"], c["ngay"])[k] == c["dap_an"][k]
                                     for k in hieu_luc.TRUONG_SO)]
    assert len(ca) == 20 and len(dat) == 20, sorted(set(c["ma"] for c in ca) - set(dat))


def _b3():
    cay, hang, cac_the = tra_cuu.doc_ban_chup(ROOT / "tests" / "the_gd2b_b3")
    ca = json.loads((ROOT / "tests" / "ca_tai_ngay_b3.json").read_text(encoding="utf-8"))["ca"]
    return cay, hang, cac_the, ca


def _dat_b3(bang, cay, ca) -> list[str]:
    cac_nut = set(cay.nut)
    ra = []
    for c in ca:
        m = bt.tra_nut(bang, c["nut"], c["ngay"], cac_nut)
        lech, thieu = tra_cuu.so_dap_an(c["dap_an"], m)
        if not lech and not thieu:
            ra.append(c["ma"])
    return ra


def test_b3_hai_muoi_sau_ca_qua_bang_tren_ban_chup():
    cay, hang, cac_the, ca = _b3()
    bang = bt.lap_bang(cac_the, hang, cay)
    dat = _dat_b3(bang, cay, ca)
    assert len(ca) == 26 and len(dat) == 26, sorted(set(c["ma"] for c in ca) - set(dat))


# ------------------------------------------------------------------ 3. tệp đã ghi, trang đã dựng

def test_tep_da_ghi_khop_bang_tinh_lai(bang):
    assert bt.kiem(bang) == [], "chạy lại đường ống (RENDER ghi bảng) — tệp bảng lệch thư viện hiện tại"
    j = json.loads(bt.TEP_BANG.read_text(encoding="utf-8"))
    assert "ngay_dung" not in json.dumps(j) and j["phien_ban"] == bt.PHIEN_BAN


def doc_dong_bai_bo(site: Path) -> dict[str, dict]:
    ra = {}
    for p in sorted((site / "luat-dau-tu").glob("*.html")):
        soup = BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
        for el in soup.select("p.bai-bo-nut-chua"):
            ra[el["data-nut"]] = {"trang": p.name, "lien_ket": [a.get("title") for a in el.find_all("a")],
                                  "ngay": [s.get("data-ngay-hieu-luc") for s in el.select("span.sua-doi-ngay")],
                                  "chu": el.get_text(" ", strip=True)}
    return ra


def so_bai_bo(bang: dict, dong: dict) -> list[str]:
    can = bang["bai_bo_nut_chua"]
    loi = [f"thiếu dòng báo ở {m}" for m in sorted(set(can) - set(dong))]
    loi += [f"dòng báo thừa ở {m}" for m in sorted(set(dong) - set(can))]
    for m in sorted(set(can) & set(dong)):
        hang = [bang["hang"][i] for i in can[m]]
        if dong[m]["trang"] != m.split("::")[0] + ".html":
            loi.append(f"{m}: sai trang {dong[m]['trang']}")
        if sorted(dong[m]["ngay"]) != sorted(h["ngay_hieu_luc"] for h in hang):
            loi.append(f"{m}: ngày {dong[m]['ngay']}")
        if not all(h["nut"] in dong[m]["lien_ket"] for h in hang):
            loi.append(f"{m}: thiếu liên kết tới nút bị bãi bỏ")
    return loi


@pytest.fixture(scope="module")
def dong_bai_bo():
    assert (SITE / "luat-dau-tu").is_dir(), "chưa dựng site/"
    return doc_dong_bai_bo(SITE)


def test_moi_nut_nam_trong_nut_bi_bai_bo_co_dong_bao_tai_chinh_nut(bang, dong_bai_bo, nguon):
    cac_the, hang, cay = nguon
    assert len(bang["bai_bo_nut_chua"]) >= 90
    # đúng tập nút mà tra_cuu trả «đã bãi bỏ» vì hàng bãi bỏ ở nút chứa nó
    for m in bang["bai_bo_nut_chua"]:
        kq = tra_cuu.tai_ngay(m, XA[1], cay, hang, cac_the, hom_nay=XA[1])
        assert any(r["hanh_dong"] == "bãi bỏ" and r["quan_he"] == "to_tien" for r in kq["chi_tiet_hang"]), m
    loi = so_bai_bo(bang, dong_bai_bo)
    assert not loi, loi[:10]
    cam = ("chưa có hiệu lực", "đã có hiệu lực", "hôm nay")
    assert not [m for m, d in dong_bai_bo.items() if any(c in d["chu"].lower() for c in cam)]


def test_cho_ghi_tinh_trang_tai_ngay_xem_o_moi_trang_van_ban_va_trang_chu(nguon):
    cay = nguon[2]
    dids = sorted({m.split("::")[0] for m in cay.nut})
    for did in dids:
        soup = BeautifulSoup((SITE / "luat-dau-tu" / f"{did}.html").read_text(encoding="utf-8"), "html.parser")
        el = soup.select(f'div.hieu-luc .tinh-trang-tai-ngay[data-doc-id="{did}"]')
        assert len(el) == 1 and el[0].get_text(strip=True) == "", did  # trang tĩnh không ghi sẵn kết luận
    chu = BeautifulSoup((SITE / "index.html").read_text(encoding="utf-8"), "html.parser")
    assert sorted(e["data-doc-id"] for e in chu.select(".tinh-trang-tai-ngay")) == dids
    yml = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert yml.index("js/tinh_trang.js") < yml.index("js/legal_a3.js"), "bảng phải nạp trước legal_a3.js"


# ------------------------------------------------------------------ 4. JS tra đoạn

HARNESS_JS = r"""
'use strict';
const fs = require('fs'), vm = require('vm');
const [a3, bangTep, ngayTep] = process.argv.slice(1);
const win = {};
const ctx = { console, Date, Math, String, Set, Promise, window: win };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(bangTep, 'utf8'), ctx, { filename: bangTep });
vm.runInContext(fs.readFileSync(a3, 'utf8'), ctx, { filename: a3 });
const api = win.__LEGAL_A3__, bang = win.__TINH_TRANG__;
const hoi = JSON.parse(fs.readFileSync(ngayTep, 'utf8'));
const ra = hoi.map(([did, x]) => { const k = api.tinhTrangVanBan(bang, did, x); return k && k.tinh_trang; });
class El { constructor(a){ this.a = a; this.classList = { s: new Set(), add(c){ this.s.add(c); } }; this.textContent = ''; }
  getAttribute(k){ return k in this.a ? this.a[k] : null; } setAttribute(k, v){ this.a[k] = String(v); } }
const els = [new El({ 'data-doc-id': 'ND30-2020-CP' }), new El({ 'data-doc-id': 'L143-2025-QH15' })];
const doc = { querySelectorAll(sel){ return sel === '.tinh-trang-tai-ngay[data-doc-id]' ? els : []; } };
const so = api.apDungTinhTrang(doc, '2026-11-13', bang);
console.log(JSON.stringify({ ra, so, chu: els.map(e => e.textContent), tt: els.map(e => e.a['data-tinh-trang']) }));
"""


def chay_js(tep_bang: Path, hoi: list, tmp_path: Path, tep_a3: Path = A3_JS) -> dict:
    t = tmp_path / "hoi.json"
    t.write_text(json.dumps(hoi, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([NODE, "-e", HARNESS_JS, str(tep_a3), str(tep_bang), str(t)], capture_output=True, text=True,
                       encoding="utf-8", timeout=180, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _hoi_js(bang: dict) -> list:
    return [[did, x.isoformat()] for did in sorted(bang["van_ban"]) for x in cac_moc(bang, did)] + \
        [["KHONG-CO-1999-XX", "2026-11-13"]]


def _the_thieu_tinh_trang(cac_the: dict, did: str = "ND30-2020-CP") -> dict:
    """Bản chép thẻ thật, xóa tình trạng và ngày kiểm tra của một văn bản: mẫu «thẻ thiếu tình trạng» (E-P077-01).
    NĐ 30/2020 có tình trạng từ PĐX-2026-075 nên thư viện thật không còn mẫu này."""
    gia = copy.deepcopy(cac_the)
    gia[did]["tinh_trang"], gia[did]["ngay_kiem_tra"] = "", ""
    return gia


def test_js_tra_doan_nhu_python_moi_van_ban_moi_moc(bang, nguon, tmp_path):
    hoi = _hoi_js(bang)
    kq = chay_js(bt.TEP_JS, hoi, tmp_path)
    mong = [bt.tra_van_ban(bang, did, x)["tinh_trang"] for did, x in hoi]
    lech = [(h, a, b) for h, a, b in zip(hoi, kq["ra"], mong) if a != b]
    assert not lech, lech[:10]
    assert kq["so"] == 2 and kq["tt"][0] == bt.tra_van_ban(bang, "ND30-2020-CP", "2026-11-13")["tinh_trang"]
    # Thẻ thiếu tình trạng, ngày kiểm tra (bản giả): trang hiện «Chưa đủ cơ sở» tại ngày xem
    cac_the, hang, cay = nguon
    gia = _the_thieu_tinh_trang(cac_the)
    bang_gia = bt.lap_bang(gia, hang, cay, rieng=bt.nap_rieng(gia))
    bt.ghi(bang_gia, tmp_path / "bang_gia.json", tmp_path / "tinh_trang_gia.js")
    kq = chay_js(tmp_path / "tinh_trang_gia.js", [["ND30-2020-CP", "2026-11-13"]], tmp_path)
    assert kq["so"] == 2 and kq["tt"][0] == bt.CHUA_DU and "Chưa đủ cơ sở" in kq["chu"][0]
    assert "13/11/2026" in kq["chu"][0] and kq["tt"][1] == "còn hiệu lực"


# ------------------------------------------------------------------ 5. máy dẫn chiếu: cùng quy tắc

def _thieu_tinh_trang_trong_registry(e, did: str = "ND30-2020-CP") -> None:
    """Máy dẫn chiếu thấy NĐ 30/2020 như thẻ thiếu tình trạng, ngày kiểm tra (bản giả trong bộ nhớ, E-P077-01)."""
    hl = dict(e.doc_map[did].get("hieu_luc") or {})
    hl["tinh_trang"], hl["ngay_kiem_tra"] = "", ""
    e.doc_map[did] = {**e.doc_map[did], "hieu_luc": hl}


def test_may_dan_chieu_dung_chung_quy_tac_nd30_la_chua_du_co_so(nguon):
    from scripts.citation_engine import CitationEngine
    e = CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations",
                       ngay_tra="2026-11-13")
    _thieu_tinh_trang_trong_registry(e)
    assert e._co_hieu_luc_tai("ND30-2020-CP", "2026-11-13") is None
    assert e._co_hieu_luc_tai("L143-2025-QH15", "2026-11-13") is True
    assert e._co_hieu_luc_tai("L61-2020-QH14", "2026-11-13") is False
    # thẻ rút từ registry cho cùng kết quả với thẻ thật của thư viện, ở mọi mốc của mọi văn bản
    cac_the = nguon[0]
    the_reg = bt.the_tu_registry(e.registry)
    lech = [(d, x) for d in sorted(set(cac_the) | set(the_reg))
            for x in ("1990-01-01", "2024-08-01", "2026-11-13", "2027-03-01", "2100-01-01")
            if bt.co_hieu_luc(d, x, cac_the) != bt.co_hieu_luc(d, x, the_reg)]
    assert not lech, lech[:10]


# ------------------------------------------------------------------ đột biến

def test_dot_bien_bang_bo_mot_doan_bi_bat(bang, nguon):
    ma = next(m for m, n in sorted(bang["nut"].items()) if len(n["doan"]) >= 3)
    b = copy.deepcopy(bang)
    del b["nut"][ma]["doan"][1]
    assert lech_nut(b, nguon, [ma])


def test_dot_bien_bang_doi_tinh_trang_mot_doan_bi_bat(bang, nguon):
    ma = next(m for m, n in sorted(bang["nut"].items()) if any(d[1] == "đã bãi bỏ" for d in n["doan"]))
    b = copy.deepcopy(bang)
    for d in b["nut"][ma]["doan"]:
        if d[1] == "đã bãi bỏ":
            d[1] = "nguyên văn"
    assert lech_nut(b, nguon, [ma])


def test_dot_bien_bang_bot_hang_trong_pham_vi_bi_bat(bang, nguon):
    ma = next(m for m, n in sorted(bang["nut"].items()) if len(n["pham_vi"]) >= 2)
    b = copy.deepcopy(bang)
    b["nut"][ma]["pham_vi"] = b["nut"][ma]["pham_vi"][1:]
    assert lech_nut(b, nguon, [ma])


def test_dot_bien_van_ban_het_hieu_luc_lui_ngay_bi_bat(bang, nguon):
    did = next(d for d, v in sorted(bang["van_ban"].items()) if any(x[1] == "hết hiệu lực" for x in v["doan"]))
    b = copy.deepcopy(bang)
    for x in b["van_ban"][did]["doan"]:
        if x[1] == "hết hiệu lực":
            x[0] = (date.fromisoformat(x[0]) + timedelta(days=1)).isoformat()
    assert lech_van_ban(b, nguon[0], [did])


def test_dot_bien_gop_hang_theo_khoa_ba_phan_bi_bat(nguon, monkeypatch):
    hang = nguon[1]
    monkeypatch.setattr(bt, "khoa_hien_thi", lambda h: tra_cuu.khoa_hang(h))
    d25 = [h for h in bt.gop_hang(hang) if h["nut"] == "L59-2020-QH14::D25"]
    assert len(d25) != 3, "gộp theo khóa ba phần (nút|hành động|ngày) làm mất một dòng khung của Điều 25"


def test_dot_bien_b3_qua_bang_bat_hang_sua_doi_bi_bo():
    cay, hang, cac_the, ca = _b3()
    bang = bt.lap_bang(cac_the, hang[1:], cay)
    assert len(_dat_b3(bang, cay, ca)) < 26


def test_dot_bien_trang_thieu_dong_bao_bai_bo_bi_bat(bang, dong_bai_bo):
    d = dict(dong_bai_bo)
    d.pop(sorted(d)[0])
    assert so_bai_bo(bang, d)
    d2 = copy.deepcopy(dong_bai_bo)
    m = sorted(d2)[0]
    d2[m]["ngay"] = ["2099-01-01"]
    assert so_bai_bo(bang, d2)


def test_dot_bien_js_so_sanh_ngat_bi_bat(bang, tmp_path):
    goc = A3_JS.read_text(encoding="utf-8")
    cu = "if (doan[i][0] <= isoNgay) chon = doan[i];"
    assert goc.count(cu) == 1
    hong = tmp_path / "legal_a3_hong.js"
    hong.write_text(goc.replace(cu, "if (doan[i][0] < isoNgay) chon = doan[i];"), encoding="utf-8")
    hoi = _hoi_js(bang)
    kq = chay_js(bt.TEP_JS, hoi, tmp_path, hong)
    mong = [bt.tra_van_ban(bang, did, x)["tinh_trang"] for did, x in hoi]
    assert [h for h, a, b in zip(hoi, kq["ra"], mong) if a != b], "đột biến < thay ≤ phải làm lệch ở đúng ngày mốc"


def test_may_dan_chieu_khong_chon_ban_thay_the_co_the_thieu_truong():
    """Cùng quy tắc với hieu_luc.py: văn bản thay thế mà thẻ thiếu tình trạng, ngày kiểm tra → CHƯA ĐỦ CƠ SỞ → không
    được chọn làm bản đang có hiệu lực (hàm cũ chỉ xét ngày nên chọn)."""
    from scripts.citation_engine import CitationEngine
    e = CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations",
                       ngay_tra="2027-07-01")
    e.doc_map["L99-2027-QH15"] = {"doc_id": "L99-2027-QH15", "number": "99/2027/QH15", "status": "IN_CORPUS",
                                  "hieu_luc": {"ngay_hieu_luc": "2027-07-01"}}
    assert e._co_hieu_luc_tai("L99-2027-QH15", "2027-07-01") is None
    e2 = CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations",
                        ngay_tra="2027-07-01")
    e2.doc_map["L99-2027-QH15"] = {"doc_id": "L99-2027-QH15", "number": "99/2027/QH15", "status": "IN_CORPUS",
                                   "hieu_luc": {"ngay_hieu_luc": "2027-07-01", "tinh_trang": "còn hiệu lực",
                                                "ngay_kiem_tra": "2027-07-01"}}
    assert e2._co_hieu_luc_tai("L99-2027-QH15", "2027-07-01") is True


def test_dot_bien_may_dan_chieu_chi_xet_ngay_bi_bat(monkeypatch):
    from scripts.citation_engine import CitationEngine

    def cu(self, doc_id, ngay):  # hàm trước K3b
        info = self.doc_map.get(doc_id, {})
        hl = info.get("hieu_luc") or {}
        bd = hl.get("ngay_hieu_luc") or info.get("effective_date") or ""
        het = hl.get("ngay_het_hieu_luc") or ""
        return None if not bd else (bd <= ngay and (not het or ngay < het))

    monkeypatch.setattr(CitationEngine, "_co_hieu_luc_tai", cu)
    e = CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations",
                       ngay_tra="2026-11-13")
    _thieu_tinh_trang_trong_registry(e)
    assert e._co_hieu_luc_tai("ND30-2020-CP", "2026-11-13") is not None, "hàm cũ coi NĐ 30/2020 là có hiệu lực"
