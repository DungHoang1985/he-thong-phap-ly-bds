"""tests/test_canh_bao_sua_doi.py
Lỗi S1 của rà soát kiến trúc 12/11/2026 (kiểm thử N5 "nội dung pháp lý"): khung đỏ cảnh báo sửa đổi trên trang văn
bản không lấy từ bảng sửa đổi của thư viện (sua-doi.yaml) mà đoán theo "có văn bản nào tên chứa chữ «sửa đổi» dẫn
chiếu tới đây" — số đo 12/11/2026: 32 khung, chỉ 6 nằm ở nút bị sửa thật; 240 nút bị sửa thật chỉ 6 có khung.

Cách hiển thị (scripts/render_md.py):
  - Khung `div.canh-bao-sua-doi[data-nut]` đặt Ở CHÍNH NÚT bị sửa (Điều, khoản, điểm, Chương, Mục, Phụ lục), ngay sau
    chữ của nút; mỗi hàng của bảng là một dòng ghi hành động, văn bản sửa (liên kết tới nút sửa), ngày hiệu lực của lần
    sửa (`span.sua-doi-ngay` mang data-hanh-dong, data-nut-moi, data-ngay-hieu-luc).
  - Điều có khoản, điểm bị sửa có thêm dòng chỉ dẫn `p.sua-doi-ben-trong[data-nut]` liên kết tới từng khoản, điểm đó.
  - Trang là tĩnh: không ghi kết luận "đã/chưa có hiệu lực"; docs/js/legal_a3.js đánh dấu lần sửa chưa có hiệu lực
    theo ngày MỞ TRANG.
Kiểm hai chiều trên trang đã dựng (site/): mỗi hàng của bảng có nút trong kho ngữ liệu ↔ đúng một dòng cảnh báo.
"""

from __future__ import annotations

from datetime import date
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

import ids
import render_md
import thu_vien
import tra_cuu

SITE = ROOT / "site" / "luat-dau-tu"
A3_JS = ROOT / "docs" / "js" / "legal_a3.js"
NODE = shutil.which("node") or "node"
NHAN = {"sửa đổi": "Sửa đổi", "bổ sung": "Bổ sung", "bãi bỏ": "Bãi bỏ", "thay cụm từ": "Thay cụm từ"}


@pytest.fixture(scope="module")
def cay():
    return tra_cuu.CayNut()


@pytest.fixture(scope="module")
def hang():
    return tra_cuu.doc_bang(tra_cuu.cac_tep_bang(thu_vien.goc_thu_vien()))


def khoa(h: dict) -> tuple[str, str, str, str]:
    return h["nut"], h["hanh_dong"], h["nut_moi"], h["ngay_hieu_luc"].isoformat()


def doc_trang(thu_muc: Path, neo_nut: dict[str, str]) -> dict:
    """Đọc mọi trang văn bản đã dựng → khung cảnh báo, dòng cảnh báo, dòng chỉ dẫn, khung kiểu cũ."""
    khung, dong, chi_dan, kieu_cu, vi_tri_sai = [], [], [], [], []
    cac_id: dict[str, set[str]] = {}
    for p in sorted(thu_muc.glob("*.html")):
        soup = BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
        cac_id[p.name] = {el["id"] for el in soup.find_all(id=True)}
        nut_truoc = None
        for el in soup.find_all(True):
            if el.get("id") in neo_nut:
                nut_truoc = neo_nut[el["id"]]
            lop = el.get("class") or []
            if el.name == "div" and "canh-bao-sua-doi" in lop:
                nut = el.get("data-nut", "")
                khung.append({"nut": nut, "trang": p.name, "chu": el.get_text(" ", strip=True), "html": str(el)})
                if nut_truoc != nut or p.stem != nut.split("::")[0]:
                    vi_tri_sai.append(f"{p.name}: khung của {nut} nằm sau {nut_truoc}")
                for li in el.find_all("li"):
                    sp = li.find("span", class_="sua-doi-ngay")
                    a = li.find("a")
                    dong.append({"nut": nut, "trang": p.name, "chu": li.get_text(" ", strip=True),
                                 "hanh_dong": sp.get("data-hanh-dong") if sp else None,
                                 "nut_moi": sp.get("data-nut-moi") if sp else None,
                                 "ngay": sp.get("data-ngay-hieu-luc") if sp else None,
                                 "chu_ngay": sp.get_text(" ", strip=True) if sp else "",
                                 "href": a.get("href") if a else None, "title": a.get("title") if a else None})
            elif el.name == "div" and "admonition" in lop and "danger" in lop:
                kieu_cu.append(f"{p.name}: {el.get_text(' ', strip=True)[:80]}")
            elif el.name == "p" and "sua-doi-ben-trong" in lop:
                chi_dan.append({"nut": el.get("data-nut", ""), "trang": p.name, "nut_truoc": nut_truoc,
                                "dich": [(a.get("href"), a.get("title")) for a in el.find_all("a")]})
    return {"khung": khung, "dong": dong, "chi_dan": chi_dan, "kieu_cu": kieu_cu, "vi_tri_sai": vi_tri_sai,
            "cac_id": cac_id}


@pytest.fixture(scope="module")
def trang(cay):
    assert SITE.is_dir(), "chưa dựng site/"
    return doc_trang(SITE, {ids.to_anchor(m): m for m in cay.nut})


def so_sanh(hang: list[dict], dong: list[dict], cay) -> list[str]:
    """Hai chiều: hàng của bảng (nút có trong kho ngữ liệu) ↔ dòng cảnh báo trên trang. Trả danh sách lỗi."""
    can = [khoa(h) for h in hang if cay.co(h["nut"])]
    co = [(d["nut"], d["hanh_dong"], d["nut_moi"], d["ngay"]) for d in dong]
    loi = [f"thiếu cảnh báo cho hàng {k}" for k in sorted(set(can) - set(co))]
    loi += [f"cảnh báo không khớp hàng nào của bảng: {k}" for k in sorted(set(co) - set(can), key=str)]
    loi += [f"cảnh báo lặp: {k}" for k in sorted({k for k in co if co.count(k) > 1}, key=str)]
    return loi


# ------------------------------------------------------------------ trang đã dựng ↔ bảng sửa đổi

def test_moi_hang_bang_sua_doi_co_canh_bao_va_moi_canh_bao_khop_mot_hang(hang, trang, cay):
    trong_kho = [h for h in hang if cay.co(h["nut"])]
    assert len(trong_kho) >= 200, "bảng sửa đổi của thư viện phải có việc để kiểm"
    loi = so_sanh(hang, trang["dong"], cay)
    assert not loi, f"{len(loi)} lỗi:\n" + "\n".join(loi[:20])
    assert len(trang["dong"]) == len({khoa(h) for h in trong_kho})


def test_moi_nut_bi_sua_co_dung_mot_khung_o_chinh_nut_do(hang, trang, cay):
    bi_sua = {h["nut"] for h in hang if cay.co(h["nut"])}
    co_khung = [k["nut"] for k in trang["khung"]]
    assert sorted(co_khung) == sorted(bi_sua), (sorted(bi_sua - set(co_khung))[:5], sorted(set(co_khung) - bi_sua)[:5])
    assert not trang["vi_tri_sai"], trang["vi_tri_sai"][:5]
    assert all(k["trang"] == k["nut"].split("::")[0] + ".html" for k in trang["khung"])


def test_khong_con_khung_doan_theo_ten_van_ban(trang):
    assert not trang["kieu_cu"], trang["kieu_cu"][:5]
    assert not [k for k in trang["khung"] if "ĐÃ BỊ SỬA ĐỔI" in k["chu"]]


def test_dong_canh_bao_ghi_hanh_dong_van_ban_sua_va_ngay_hieu_luc(hang, trang, cay):
    registry = {d["doc_id"]: d for d in json.loads(
        (ROOT / "data" / "config" / "registry.json").read_text(encoding="utf-8"))["documents"]}
    assert {d["hanh_dong"] for d in trang["dong"]} <= set(NHAN) and len({d["hanh_dong"] for d in trang["dong"]}) >= 3
    for d in trang["dong"]:
        assert d["chu"].startswith(NHAN[d["hanh_dong"]]), d
        assert render_md.ngay_vn(d["ngay"]) in d["chu_ngay"] and "có hiệu lực từ" in d["chu_ngay"], d
        if not d["nut_moi"]:  # hàng không ghi nút sửa: nêu văn bản giữ bảng, không liên kết
            bang = {h["bang"] for h in hang if khoa(h) == (d["nut"], d["hanh_dong"], "", d["ngay"])}
            assert len(bang) == 1, d
            so_hieu = next(v["number"] for v in registry.values() if v["the_van_ban"]["thu_muc"] in bang)
            assert so_hieu in d["chu"] and "không ghi điều khoản sửa" in d["chu"] and d["href"] is None, d
            continue
        ma_vb = d["nut_moi"].split("::")[0]
        so_hieu = (registry.get(ma_vb) or {}).get("number") or ma_vb
        assert so_hieu in d["chu"], d
        if cay.co(d["nut_moi"]):  # nút sửa có trong kho ngữ liệu → liên kết tới đúng nút, đích có thật
            assert d["title"] == d["nut_moi"], d
            tep, _, neo = d["href"].partition("#")
            trang_dich = (tep or d["trang"]).rsplit("/", 1)[-1]
            assert trang_dich == ma_vb + ".html" and neo == ids.to_anchor(d["nut_moi"]), d
            assert neo in trang["cac_id"][trang_dich], d
        else:
            assert d["href"] is None, d


def test_trang_tinh_khong_ghi_ket_luan_phu_thuoc_ngay_mo_trang(trang, hang):
    cam = ("chưa có hiệu lực", "đã có hiệu lực", "ĐÃ BỊ", "đã bị sửa", "hôm nay")
    for k in trang["khung"]:
        assert not [c for c in cam if c.lower() in k["chu"].lower()], k["chu"][:200]
        assert "CẢNH BÁO" in k["chu"] and "nguyên văn" in k["chu"].lower()
    # bảng có cả lần sửa trước và sau ngày viết kiểm thử — trang không được tách sẵn theo ngày dựng
    ngay = {h["ngay_hieu_luc"] for h in hang}
    assert min(ngay) < date(2026, 11, 12) < max(ngay)


def test_dieu_co_khoan_diem_bi_sua_co_dong_chi_dan(hang, trang, cay):
    can: dict[str, set[str]] = {}
    for h in hang:
        if not cay.co(h["nut"]):
            continue
        dieu = next((t for t in cay.to_tien(h["nut"]) if cay.nut[t].get("type") == "ARTICLE"), None)
        if dieu:
            can.setdefault(dieu, set()).add(h["nut"])
    assert len(can) >= 50
    co = {c["nut"]: c for c in trang["chi_dan"]}
    assert sorted(co) == sorted(can) and len(trang["chi_dan"]) == len(co)
    for dieu, cac_nut in can.items():
        c = co[dieu]
        assert c["nut_truoc"] == dieu and c["trang"] == dieu.split("::")[0] + ".html"
        assert sorted(t for _, t in c["dich"]) == sorted(cac_nut), dieu
        assert all(h == "#" + ids.to_anchor(t) and h[1:] in trang["cac_id"][c["trang"]] for h, t in c["dich"]), dieu


def test_vi_du_cua_bao_cao_khoan_1_dieu_252_luat_dat_dai(trang, hang):
    nut = "L31-2024-QH15::D252::K1"
    assert [h for h in hang if h["nut"] == nut], "bảng sửa đổi không còn hàng cho ví dụ này — chọn ví dụ khác"
    assert [k for k in trang["khung"] if k["nut"] == nut]
    assert [c for c in trang["chi_dan"] if c["nut"] == "L31-2024-QH15::D252"]


# ------------------------------------------------------------------ đột biến trên phép so và trên hàm dựng

def test_dot_bien_bo_mot_hang_hoac_them_canh_bao_la_thi_lo(hang, trang, cay):
    assert so_sanh(hang, trang["dong"], cay) == []
    assert any("cảnh báo không khớp" in x for x in so_sanh(hang[1:], trang["dong"], cay))
    assert any("thiếu cảnh báo" in x for x in so_sanh(hang, trang["dong"][1:], cay))
    doi = [dict(d) for d in trang["dong"]]
    doi[0]["ngay"] = "1999-01-01"
    assert len(so_sanh(hang, doi, cay)) == 2
    doi = [dict(d) for d in trang["dong"]]
    doi[0]["hanh_dong"] = "bãi bỏ" if doi[0]["hanh_dong"] != "bãi bỏ" else "sửa đổi"
    assert so_sanh(hang, doi, cay)
    assert any("lặp" in x for x in so_sanh(hang, trang["dong"] + [trang["dong"][0]], cay))


HANG_GIA = [
    {"bang": "x", "nut": "L31-2024-QH15::D252::K1", "hanh_dong": "sửa đổi", "nut_moi": "L43-2024-QH15::D1::K1",
     "ngay_hieu_luc": date(2024, 8, 1), "ghi_chu": ""},
    {"bang": "x", "nut": "L31-2024-QH15::D252::K1", "hanh_dong": "bãi bỏ", "nut_moi": "L999-2030-QH17::D2",
     "ngay_hieu_luc": date(2031, 1, 1), "ghi_chu": ""},
    {"bang": "x", "nut": "L31-2024-QH15::D3", "hanh_dong": "bổ sung", "nut_moi": "L43-2024-QH15::D1::K2",
     "ngay_hieu_luc": date(2024, 8, 1), "ghi_chu": ""},
]


def test_ham_dung_khung_tu_bang_khong_tu_ten_van_ban():
    ban_do = render_md.lap_ban_do_sua_doi(HANG_GIA)
    assert sorted(ban_do) == ["L31-2024-QH15::D252::K1", "L31-2024-QH15::D3"]
    registry_map = {"L43-2024-QH15": {"number": "43/2024/QH15", "title": "Luật sửa đổi, bổ sung một số điều"}}
    co_that = {"L43-2024-QH15::D1::K1", "L43-2024-QH15::D1::K2"}
    chu = "\n".join(render_md.render_canh_bao_sua_doi("L31-2024-QH15::D252::K1", "L31-2024-QH15",
                                                      ban_do["L31-2024-QH15::D252::K1"], registry_map, co_that))
    assert 'class="admonition danger canh-bao-sua-doi"' in chu and 'data-nut="L31-2024-QH15::D252::K1"' in chu
    # hai lần sửa, xếp theo ngày hiệu lực; lần sửa tương lai vẫn ghi kèm ngày, không ghi kết luận
    assert chu.index('data-ngay-hieu-luc="2024-08-01"') < chu.index('data-ngay-hieu-luc="2031-01-01"')
    assert "**Sửa đổi**" in chu and "**Bãi bỏ**" in chu and "01/8/2024" in chu and "01/1/2031" in chu
    assert '"L43-2024-QH15::D1::K1")' in chu and "43/2024/QH15" in chu
    assert "L999-2030-QH17" in chu and "](" not in chu.split("**Bãi bỏ**")[1].split("\n")[0]  # nút sửa ngoài kho: không liên kết
    assert "chưa có hiệu lực" not in chu.lower()
    # nút không có hàng nào thì không có khung, dù có văn bản tên «sửa đổi» dẫn chiếu tới
    assert render_md.render_canh_bao_sua_doi("L31-2024-QH15::D9", "L31-2024-QH15", [], registry_map, co_that) == []
    cu = render_md.render_backlinks("L31-2024-QH15", ["L43-2024-QH15::D1::K1"], registry_map)
    assert "CẢNH BÁO" not in "\n".join(cu) and "danger" not in "\n".join(cu)


def test_o_duoc_dan_chieu_tu_van_chua_moi_canh_den():
    den = ["L43-2024-QH15::D1::K1", "L43-2024-QH15::D1::K2", "ND96-2026-CP::D5::K1"]
    chu = "\n".join(render_md.render_backlinks("L31-2024-QH15", den, {
        "L43-2024-QH15": {"number": "43/2024/QH15", "title": "Luật sửa đổi, bổ sung một số điều"}}))
    assert "<summary>Được dẫn chiếu từ (3)</summary>" in chu
    assert all(f'"{m}")' in chu for m in den)


# ------------------------------------------------------------------ đánh dấu theo ngày mở trang (legal_a3.js)

HARNESS = r"""
'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const tep = process.argv[1];
class CL { constructor(){ this.s = new Set(); } add(c){ this.s.add(c); } contains(c){ return this.s.has(c); } }
class El {
  constructor(attrs, chu){ this.attrs = Object.assign({}, attrs || {}); this.classList = new CL(); this.children = [];
    this.textContent = chu || ''; }
  getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; }
  setAttribute(k, v){ this.attrs[k] = String(v); }
  appendChild(c){ this.children.push(c); return c; }
  set className(v){ String(v).split(' ').forEach(c => c && this.classList.add(c)); }
}
function taoDoc(ds){
  return { readyState: 'loading', addEventListener(){}, createElement(){ return new El(); },
           querySelectorAll(sel){ return sel === '.sua-doi-ngay[data-ngay-hieu-luc]' ? ds : []; } };
}
const win = {}; const doc0 = taoDoc([]); win.document = doc0;
const ctx = { console, Date, Math, String, Set, Promise, window: win };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(tep, 'utf8'), ctx, { filename: tep });
const api = win.__LEGAL_A3__;
assert.strictEqual(api.phanLoaiSuaDoi('2026-11-13', '2026-11-12'), 'chua');
assert.strictEqual(api.phanLoaiSuaDoi('2026-11-12', '2026-11-12'), 'da', 'đúng ngày hiệu lực là đã có hiệu lực');
assert.strictEqual(api.phanLoaiSuaDoi('2024-08-01', '2026-11-12'), 'da');
assert.strictEqual(api.phanLoaiSuaDoi('khong-phai-ngay', '2026-11-12'), null);
const cu = new El({ 'data-ngay-hieu-luc': '2024-08-01' }, 'lần sửa này có hiệu lực từ ngày 01/8/2024');
const moi = new El({ 'data-ngay-hieu-luc': '2027-01-01' }, 'lần sửa này có hiệu lực từ ngày 01/1/2027');
const hong = new El({ 'data-ngay-hieu-luc': '' }, 'x');
const doc = taoDoc([cu, moi, hong]);
assert.strictEqual(api.apDungSuaDoi(doc, '2026-11-12'), 2);
assert.ok(cu.classList.contains('sua-doi-ngay--da') && !cu.classList.contains('sua-doi-ngay--chua'));
assert.ok(moi.classList.contains('sua-doi-ngay--chua') && !moi.classList.contains('sua-doi-ngay--da'));
assert.strictEqual(moi.children.length, 1);
assert.ok(moi.children[0].textContent.includes('CHƯA có hiệu lực') && moi.children[0].textContent.includes('12/11/2026'),
          moi.children[0].textContent);
assert.ok(cu.children[0].textContent.includes('đã có hiệu lực') && !cu.children[0].textContent.includes('CHƯA'));
assert.strictEqual(hong.children.length, 0);
assert.strictEqual(api.apDungSuaDoi(doc, '2026-11-12'), 0, 'không gắn hai lần');
// mở trang sau ngày hiệu lực thì lần sửa đó chuyển sang đã có hiệu lực
const moi2 = new El({ 'data-ngay-hieu-luc': '2027-01-01' }, 'x');
api.apDungSuaDoi(taoDoc([moi2]), '2027-01-01');
assert.ok(moi2.classList.contains('sua-doi-ngay--da'));
const kq = api.khoiDong(taoDoc([new El({ 'data-ngay-hieu-luc': '2027-01-01' }, 'x')]), win, '2026-11-12');
assert.strictEqual(kq.sua_doi, 1, 'khoiDong phải gọi apDungSuaDoi');
console.log('OK sua_doi');
"""


def chay_node(tep: Path) -> subprocess.CompletedProcess:
    return subprocess.run([NODE, "-e", HARNESS, str(tep)], capture_output=True, text=True, encoding="utf-8",
                          timeout=120, check=False)


def test_js_danh_dau_lan_sua_chua_hieu_luc_theo_ngay_mo_trang():
    r = chay_node(A3_JS)
    assert r.returncode == 0 and "OK sua_doi" in r.stdout, r.stdout + r.stderr


def test_dot_bien_js_dao_dau_so_sanh_ngay_thi_lo(tmp_path):
    ma = A3_JS.read_text(encoding="utf-8")
    cu = "return d > 0 ? 'chua' : 'da';"
    assert ma.count(cu) == 1
    for moi in ("return d > 0 ? 'da' : 'chua';", "return d >= 0 ? 'chua' : 'da';", "return 'da';"):
        p = tmp_path / "legal_a3.js"
        p.write_bytes(ma.replace(cu, moi).encode("utf-8"))
        assert chay_node(p).returncode != 0, moi
