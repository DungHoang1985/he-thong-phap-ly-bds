"""tests/test_hieu_luc_rieng.py — L7 (20/11/2026): tệp hieu-luc-rieng.yaml (00-QUY-CHE KHO-02 1.11.0 mục 14, QD-HT-66).

1. Đọc, kiểm dạng (scripts/hieu_luc_rieng.py): tệp hỏng → lỗi nêu tệp, dòng, lý do — mỗi dạng lỗi một ca đột biến.
2. Quy tắc NR khi tra tại ngày (scripts/tra_cuu.py) trên văn bản giả: ngày riêng thắng ngày chung, kế thừa, khoản thắng
   Điều, sự kiện chưa ghi ngày → CHƯA ĐỦ CƠ SỞ, ngày hết riêng, văn bản hết hiệu lực / chưa đủ cơ sở vẫn thắng.
3. Bộ 19 ca viết mù đã khóa (tests/ca_tai_ngay_hlr.json) đạt, và mỗi đột biến của quy tắc bị bộ ca bắt.
4. Bảng tình trạng chung = tra_cuu ở mọi mốc khi có hiệu lực riêng; không có tệp thì bảng không đổi.
5. Trang văn bản, lịch hiệu lực, máy kiểm phiếu, ô Tìm Điều, máy chủ MCP dùng cùng bảng hiệu lực riêng.
"""

from __future__ import annotations

import copy
from datetime import date, timedelta
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import scripts.bang_tinh_trang as bt
import scripts.hieu_luc_rieng as hr
import scripts.kiem_phieu as kp
import scripts.render_a3 as ra3
import scripts.render_md as rmd
import scripts.tra_cuu as tc
from tests.test_tra_cuu import A, B, HANG, cac_the, van_ban_gia

HOM_NAY = date(2026, 11, 3)
DUYET = 'nguoi_duyet: "Dũng"\nso_phieu: "PĐX-TEST"\n'


def dong(nut, ngay="2024-04-01", dieu_kien="", het="", can_cu=f"{A}::D2::K1", ghi_chu=""):
    return {"nut": nut, "ngay_hieu_luc": ngay, "dieu_kien": dieu_kien, "ngay_het_hieu_luc": het, "can_cu": can_cu,
            "ghi_chu": ghi_chu}


def ghi_tep(p: Path, cac_dong, cuoi: str = DUYET) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    s = "hieu_luc_rieng:\n" + "".join(
        "  - " + "\n    ".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n"
        for d in cac_dong)
    p.write_text(s + cuoi, encoding="utf-8")
    return p


def rieng_cua(tmp_path, cac_dong):
    return {r["nut"]: r for r in hr.doc_tep(ghi_tep(tmp_path / "hlr" / "A.yaml", cac_dong), A, "A")}


@pytest.fixture()
def cay(tmp_path):
    return tc.CayNut(van_ban_gia(tmp_path / "documents"))


def tra(cay, ma, ngay, rieng, h=HANG, **sua_the):
    return tc.tai_ngay(ma, ngay, cay, h, cac_the(**sua_the), hom_nay=HOM_NAY, rieng=rieng)


# ------------------------------------------------------------------ 1. đọc, kiểm dạng

def test_doc_tep_dung_dang(tmp_path):
    r = hr.doc_tep(ghi_tep(tmp_path / "A.yaml", [dong(f"{A}::D1"), dong(f"{A}::D2::K1", "", "từ ngày X hết hiệu lực")]),
                   A, "A")
    assert [x["nut"] for x in r] == [f"{A}::D1", f"{A}::D2::K1"]
    assert r[0]["ngay_hieu_luc"] == date(2024, 4, 1) and r[0]["ngay_het_hieu_luc"] is None
    assert r[1]["ngay_hieu_luc"] is None and r[1]["dieu_kien"] == "từ ngày X hết hiệu lực"


def _sua_dong(**kw):
    d = dong(f"{A}::D1")
    d.update(kw)
    return d


TEP_HONG = {
    "thieu_truong": ([{k: v for k, v in dong(f"{A}::D1").items() if k != "ghi_chu"}], DUYET, "dòng 1: thiếu trường"),
    "truong_la": ([_sua_dong(ngay_ap_dung="2024-01-01")], DUYET, "dòng 1: trường lạ"),
    "ngay_sai_dang": ([_sua_dong(ngay_hieu_luc="01/4/2024")], DUYET, "không phải ngày"),
    "ngay_het_sai_dang": ([_sua_dong(ngay_het_hieu_luc="2024-13-01")], DUYET, "ngay_het_hieu_luc"),
    "nut_trung": ([dong(f"{A}::D1"), dong(f"{A}::D1", "2024-05-01")], DUYET, "dòng 2: nut L1-2024-QH15::D1 trùng dòng 1"),
    "nut_khac_van_ban": ([dong(f"{B}::D1")], DUYET, "không thuộc văn bản"),
    "nut_sai_dang": ([_sua_dong(nut="D1")], DUYET, "không đúng dạng"),
    "can_cu_sai_dang": ([_sua_dong(can_cu="")], DUYET, "can_cu"),
    "trong_ngay_khong_dieu_kien": ([_sua_dong(ngay_hieu_luc="")], DUYET, "phải ghi dieu_kien"),
    "het_khong_sau_hieu_luc": ([_sua_dong(ngay_het_hieu_luc="2024-04-01")], DUYET, "phải sau ngay_hieu_luc"),
    "thieu_nguoi_duyet": ([dong(f"{A}::D1")], 'so_phieu: "PĐX-TEST"\n', "thiếu nguoi_duyet"),
    "thieu_so_phieu": ([dong(f"{A}::D1")], 'nguoi_duyet: "Dũng"\n', "thiếu so_phieu"),
    "danh_sach_rong": ([], DUYET, "ít nhất một dòng"),
    "khoa_la_o_goc": ([dong(f"{A}::D1")], DUYET + "ghi_chu_tep: x\n", "khóa lạ"),
}


@pytest.mark.parametrize("ten", sorted(TEP_HONG))
def test_dot_bien_tep_hong_bi_bat_va_neu_ro_ly_do(tmp_path, ten):
    cac_dong, cuoi, loi = TEP_HONG[ten]
    p = ghi_tep(tmp_path / "A.yaml", cac_dong, cuoi)
    if ten == "danh_sach_rong":
        p.write_text("hieu_luc_rieng: []\n" + cuoi, encoding="utf-8")
    with pytest.raises(hr.LoiHieuLucRieng, match="^A") as e:
        hr.doc_tep(p, A, "A")
    assert loi in str(e.value), str(e.value)


def test_dot_bien_yaml_hong_va_khong_phai_bang(tmp_path):
    p = tmp_path / "A.yaml"
    p.write_text("hieu_luc_rieng: [\n", encoding="utf-8")
    with pytest.raises(hr.LoiHieuLucRieng, match="không đọc được YAML"):
        hr.doc_tep(p, A, "A")
    p.write_text("- 1\n", encoding="utf-8")
    with pytest.raises(hr.LoiHieuLucRieng, match="bảng YAML"):
        hr.doc_tep(p, A, "A")


def _thu_vien(tmp_path, cac_dong=None, them_the=True):
    """Thư viện giả: lv/1-qppl/1-2024-QH15/ có thẻ và hieu-luc-rieng.yaml."""
    tm = tmp_path / "tv" / "lv" / "1-qppl" / "1-2024-QH15"
    tm.mkdir(parents=True)
    the = {**cac_the()[A], "_tep": tm / "1-2024-QH15.md"}
    ghi_tep(tm / hr.TEN_TEP, cac_dong or [dong(f"{A}::D1")])
    return tmp_path / "tv", ({A: the} if them_the else {})


def test_thu_vien_doc_theo_the_cung_thu_muc(tmp_path):
    goc, cac = _thu_vien(tmp_path)
    assert hr.cac_tep(goc) == [goc / "lv" / "1-qppl" / "1-2024-QH15" / hr.TEN_TEP]
    assert list(hr.nap_mac_dinh(goc, cac)) == [f"{A}::D1"]


def test_dot_bien_tep_khong_co_the_cung_cho(tmp_path):
    goc, cac = _thu_vien(tmp_path, them_the=False)
    with pytest.raises(hr.LoiHieuLucRieng, match="không có thẻ văn bản cùng chỗ"):
        hr.nap_mac_dinh(goc, cac)


def test_dot_bien_tep_cua_van_ban_nay_ghi_nut_van_ban_khac(tmp_path):
    goc, cac = _thu_vien(tmp_path, [dong(f"{B}::D1")])
    with pytest.raises(hr.LoiHieuLucRieng, match="không thuộc văn bản"):
        hr.nap_mac_dinh(goc, cac)


def test_kiem_dong_lenh_thu_vien_khong_co_tep(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["hieu_luc_rieng.py", "--kiem", "--kho", str(tmp_path)])
    monkeypatch.setattr(hr.thu_vien, "doc_tat_ca_the", lambda: {})
    assert hr.main() == 0
    assert json.loads(capsys.readouterr().out) == {"dat": True, "so_tep": 0, "so_dong": 0}


# ------------------------------------------------------------------ 2. quy tắc NR trên văn bản giả (thẻ A: 2024-08-01)

def test_ngay_rieng_som_hon_ngay_chung_va_ke_thua(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-04-01")])
    for ma in (f"{A}::D1", f"{A}::D1::K1", f"{A}::D1::K1::P-a"):
        assert tra(cay, ma, "2024-03-31", r)["tinh_trang_nut"] == "điều khoản chưa hiệu lực", ma
        k = tra(cay, ma, "2024-04-01", r)
        assert k["tinh_trang_nut"] == "nguyên văn" and k["tinh_trang_van_ban"] == "chưa hiệu lực", ma
        assert k["hieu_luc_rieng_ap"] == f"{A}::D1" and "hiệu lực riêng" in k["ly_do"], ma
    assert tra(cay, f"{A}::D2::K1", "2024-05-01", r)["tinh_trang_nut"] == "văn bản chưa hiệu lực"


def test_dot_bien_khoan_co_dong_rieng_thang_dong_cua_dieu(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-04-01"), dong(f"{A}::D1::K2", "2024-06-01")])
    assert tra(cay, f"{A}::D1::K2", "2024-05-01", r)["tinh_trang_nut"] == "điều khoản chưa hiệu lực"
    assert tra(cay, f"{A}::D1::K1", "2024-05-01", r)["tinh_trang_nut"] == "nguyên văn"
    k = tra(cay, f"{A}::D1", "2024-05-01", r)
    assert k["tinh_trang_nut"] == "nguyên văn" and k["hieu_luc_rieng_lien_quan"] == [f"{A}::D1::K2"]


def test_dot_bien_ngay_rieng_muon_hon_ngay_chung(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D2", "2027-01-01")])
    k = tra(cay, f"{A}::D2::K1", "2026-11-03", r)
    assert k["tinh_trang_van_ban"] == "còn hiệu lực" and k["tinh_trang_nut"] == "điều khoản chưa hiệu lực"
    assert k["sua_doi_chua_hieu_luc"] == [] and k["sua_doi_ap_dung"] == [f"{A}::D2|bổ sung|2026-01-01"]
    assert tra(cay, f"{A}::D2::K1", "2027-01-01", r)["tinh_trang_nut"] == "có sửa đổi liên quan"


def test_dot_bien_su_kien_chua_ghi_ngay_la_chua_du_co_so(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D2::K1", "", "từ ngày Nghị quyết X hết hiệu lực")])
    for x in ("2024-09-01", "2030-01-01"):
        k = tra(cay, f"{A}::D2::K1", x, r)
        assert k["tinh_trang_nut"] == tc.CHUA_DU and "Nghị quyết X" in k["ly_do"]
    assert tra(cay, f"{A}::D2", "2024-09-01", r)["tinh_trang_nut"] == "nguyên văn"


def test_dot_bien_ngay_het_rieng(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-08-01", het="2026-01-01")])
    assert tra(cay, f"{A}::D1::K2", "2025-12-31", r)["tinh_trang_nut"] == "đã sửa đổi"
    for x in ("2026-01-01", "2026-11-03"):
        assert tra(cay, f"{A}::D1::K2", x, r)["tinh_trang_nut"] == "điều khoản hết hiệu lực"


def test_dot_bien_van_ban_het_hieu_luc_hoac_chua_du_co_so_van_thang(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-04-01")])
    assert tra(cay, f"{A}::D1", "2026-07-01", r, ngay_het_hieu_luc="2026-06-01")["tinh_trang_nut"] == "văn bản hết hiệu lực"
    # thẻ thiếu ngày kiểm tra: văn bản CHƯA ĐỦ CƠ SỞ từ ngày hiệu lực chung (quy tắc V5) — nút có ngày riêng cũng vậy
    assert tra(cay, f"{A}::D1", "2024-09-01", r, ngay_kiem_tra="")["tinh_trang_nut"] == tc.CHUA_DU


def test_khong_co_bang_rieng_ket_qua_nhu_truoc(cay):
    for ma in sorted(cay.nut):
        for x in ("2024-03-31", "2024-08-01", "2025-07-01", "2026-11-03"):
            a = tc.tai_ngay(ma, x, cay, HANG, cac_the(), hom_nay=HOM_NAY)
            b = tc.tai_ngay(ma, x, cay, HANG, cac_the(), hom_nay=HOM_NAY, rieng={})
            assert a == b
            assert a["hieu_luc_rieng_ap"] == "" and a["hieu_luc_rieng"] == [] and a["hieu_luc_rieng_lien_quan"] == []


def test_ban_ghep_co_chu_dieu_khoan_thi_hanh(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-04-01", can_cu=f"{A}::D2::K1")])
    k = tc.tai_ngay(f"{A}::D1::K1", "2024-05-01", cay, HANG, cac_the(), hom_nay=HOM_NAY, kem_chu=True, rieng=r)
    cc = k["ban_ghep"]["hieu_luc_rieng_can_cu"]
    assert cc == [{"nut": f"{A}::D1", "can_cu": f"{A}::D2::K1", "chu_can_cu": "1. Điều hai khoản một."}]
    assert k["hieu_luc_rieng"][0]["quan_he"] == "to_tien" and k["hieu_luc_rieng"][0]["ngay_hieu_luc"] == "2024-04-01"


# ------------------------------------------------------------------ 3. bộ 19 ca viết mù đã khóa

@pytest.fixture(scope="module")
def ban_chup():
    cay, hang, cac = tc.doc_ban_chup(ROOT / "tests" / "the_gd2b_b3")
    return cay, hang, cac, tc.doc_rieng_ban_chup(ROOT / "tests" / "the_l7_hlr", cac)


def kiem_hlr(ban_chup, rieng=None):
    cay, hang, cac, r = ban_chup
    return tc.kiem_ca(ROOT / "tests" / "ca_tai_ngay_hlr.json", ROOT / "tests" / "ca_tai_ngay_hlr_khoa.json", cay, hang,
                      cac, tc.SO_CA_HLR, r if rieng is None else rieng, tc.TRUONG_SO_HLR)


def test_bo_ca_hlr_da_khoa_dat(ban_chup):
    bc = kiem_hlr(ban_chup)
    assert bc["dat"] and bc["so_ca"] == 19 and bc["so_dat"] == 19 and bc["khoa_khop"], bc["loi"]


def _doi(r, **kw):
    return {m: {**d, **{k: f(d) for k, f in kw.items()}} for m, d in r.items()}


DOT_BIEN_DU_LIEU = {
    "bo_ca_bang": lambda r: {},
    "bo_dong_su_kien": lambda r: {m: d for m, d in r.items() if d["ngay_hieu_luc"]},
    "bo_ngay_het": lambda r: _doi(r, ngay_het_hieu_luc=lambda d: None),
    "ngay_hieu_luc_lech_mot_ngay": lambda r: _doi(r, ngay_hieu_luc=lambda d: d["ngay_hieu_luc"] and d["ngay_hieu_luc"] + timedelta(days=1)),
    "ngay_het_lech_mot_ngay": lambda r: _doi(r, ngay_het_hieu_luc=lambda d: d["ngay_het_hieu_luc"] and d["ngay_het_hieu_luc"] + timedelta(days=1)),
}


@pytest.mark.parametrize("ten", sorted(DOT_BIEN_DU_LIEU))
def test_dot_bien_du_lieu_bi_bo_ca_bat(ban_chup, ten):
    assert not kiem_hlr(ban_chup, DOT_BIEN_DU_LIEU[ten](ban_chup[3]))["dat"]


def _ap_chi_chinh_nut(ma, cay, rieng):
    return (rieng or {}).get(ma)


def _ap_to_tien_xa_nhat(ma, cay, rieng):
    for m in reversed([ma, *cay.to_tien(ma)]):
        if m in (rieng or {}):
            return rieng[m]
    return None


@pytest.mark.parametrize("ten,ham", [("bo_ke_thua", _ap_chi_chinh_nut), ("to_tien_xa_thang", _ap_to_tien_xa_nhat)])
def test_dot_bien_cach_chon_dong_ap_bi_bo_ca_bat(ban_chup, monkeypatch, ten, ham):
    monkeypatch.setattr(tc, "dong_rieng_ap", ham)
    assert not kiem_hlr(ban_chup)["dat"], ten


def test_dot_bien_quy_tac_van_ban_chua_hieu_luc_chay_truoc_bi_bo_ca_bat(ban_chup, monkeypatch):
    goc = tc.tai_ngay

    def sai(*a, **kw):
        k = goc(*a, **kw)
        if k["tinh_trang_van_ban"] == "chưa hiệu lực" and k["tinh_trang_nut"] not in (tc.CHUA_DU,):
            k["tinh_trang_nut"] = "văn bản chưa hiệu lực"
        return k
    monkeypatch.setattr(tc, "tai_ngay", sai)
    assert not kiem_hlr(ban_chup)["dat"]


# ------------------------------------------------------------------ 4. bảng tình trạng chung

MOC_THU = ("2024-03-31", "2024-04-01", "2024-05-31", "2024-06-01", "2024-07-31", "2024-08-01", "2025-06-30",
           "2025-07-01", "2025-12-31", "2026-01-01", "2026-11-03", "2027-01-01")


def test_bang_khong_co_rieng_giong_het(cay):
    a = bt.lap_bang(cac_the(), HANG, cay)
    assert a == bt.lap_bang(cac_the(), HANG, cay, rieng={}) and "hieu_luc_rieng" not in a
    assert "hieu_luc_rieng" not in a["nguon"]


def test_dot_bien_bang_ngang_hang_tra_cuu_khi_co_hieu_luc_rieng(cay, tmp_path):
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2024-04-01"), dong(f"{A}::D1::K2", "2024-06-01", het="2026-01-01"),
                             dong(f"{A}::D2::K1", "", "khi sự kiện X xảy ra")])
    bang = bt.lap_bang(cac_the(), HANG, cay, rieng=r)
    assert bang["nut"][f"{A}::D1::K1::P-a"]["rieng"] == f"{A}::D1" and set(bang["hieu_luc_rieng"]) == set(r)
    loi = []
    for ma in sorted(cay.nut):
        for x in MOC_THU:
            a = tc.tai_ngay(ma, x, cay, HANG, cac_the(), hom_nay=date.fromisoformat(x), rieng=r)
            m = bt.tra_nut(bang, ma, x, set(cay.nut))
            for t in (*tc.TRUONG_SO, "hieu_luc_rieng_ap"):
                if (sorted(a[t]) if isinstance(a[t], list) else a[t]) != (sorted(m[t]) if isinstance(m[t], list) else m[t]):
                    loi.append((ma, x, t, a[t], m[t]))
    assert not loi, loi[:5]


# ------------------------------------------------------------------ 5. trang, lịch, kiểm phiếu, Tìm Điều, MCP

def _dong_bang(**kw):
    d = {"nut": f"{A}::D1", "quan_he": "chinh", "bang": "A", "ngay_hieu_luc": "2024-04-01", "dieu_kien": "",
         "ngay_het_hieu_luc": "", "can_cu": f"{A}::D2::K1", "ghi_chu": ""}
    d.update(kw)
    return d


def test_trang_van_ban_ghi_dong_hieu_luc_rieng_tai_nut():
    assert rmd.render_hieu_luc_rieng(f"{A}::D1", A, None, set()) == []
    s = "\n".join(rmd.render_hieu_luc_rieng(f"{A}::D1", A, _dong_bang(ngay_het_hieu_luc="2026-01-01"), {f"{A}::D2::K1"}))
    assert 'class="hieu-luc-rieng"' in s and "có hiệu lực riêng từ ngày 01/4/2024" in s
    assert "hết hiệu lực riêng từ ngày 01/1/2026" in s and f'"{A}::D2::K1"' in s and "](" in s
    s2 = "\n".join(rmd.render_hieu_luc_rieng(f"{A}::D1", A, _dong_bang(ngay_hieu_luc="", dieu_kien="khi X xảy ra"), set()))
    assert "khi X xảy ra" in s2 and "chưa đủ cơ sở" in s2 and "](" not in s2


def test_lich_co_moc_hieu_luc_rieng_va_phan_thieu_tinh_tu_du_lieu():
    r = {f"{A}::D1": _dong_bang(ngay_het_hieu_luc="2026-01-01"),
         f"{A}::D2::K1": _dong_bang(nut=f"{A}::D2::K1", ngay_hieu_luc="", dieu_kien="khi X xảy ra")}
    moc = ra3.cac_moc({}, [], {}, r)
    assert sorted((m["loai"], m["ngay"]) for m in moc) == [("het_hieu_luc_rieng", "2026-01-01"),
                                                          ("hieu_luc_rieng", "2024-04-01")]
    o = ra3._o_moc(next(m for m in moc if m["loai"] == "hieu_luc_rieng"), {}, set(), "")
    assert "có hiệu lực riêng" in o and "Điều 1" in o
    assert "chưa văn bản nào có tệp" in "\n".join(ra3.phan_thieu_rieng({}, {}))
    s = "\n".join(ra3.phan_thieu_rieng({}, r))
    assert "1 văn bản có tệp" in s and "2 dòng" in s and "(1): " in s and "khi X xảy ra" in s
    assert ra3.cac_moc({}, [], {}) == ra3.cac_moc({}, [], {}, {}) == []


def test_dot_bien_kiem_phieu_can_cu_dieu_khoan_chua_hieu_luc_rieng_la_loi_p3(cay, tmp_path):
    from tests.test_kiem_phieu import PHIEU
    p = copy.deepcopy(PHIEU)
    assert kp.kiem(p, cay, HANG, cac_the(), HOM_NAY)["hop_le"]
    r = rieng_cua(tmp_path, [dong(f"{A}::D1", "2027-01-01")])
    kq = kp.kiem(p, cay, HANG, cac_the(), HOM_NAY, r)
    assert not kq["hop_le"] and any(l["ma_kiem"] == "P3" and "điều khoản chưa hiệu lực" in l["noi_dung"]
                                    for l in kq["loi"]), kq["loi"]


def test_tim_dieu_va_may_chu_mcp_dung_bang_hieu_luc_rieng(tmp_path):
    from tests.test_may_chu_mcp import A as A_MCP, ghi_goc_gia, nap_gia
    import may_chu_mcp as mc
    kho = nap_gia(ghi_goc_gia(tmp_path / "goc"))[0]
    truoc = kho._tinh_trang(f"{A_MCP}::D2::K1", date(2027, 3, 1), HOM_NAY)["tinh_trang_nut"]
    kho.rieng = {f"{A_MCP}::D2": {"bang": "x", "nut": f"{A_MCP}::D2", "ngay_hieu_luc": date(2030, 1, 1),
                                  "dieu_kien": "", "ngay_het_hieu_luc": None, "can_cu": f"{A_MCP}::D2::K1",
                                  "ghi_chu": ""}}
    assert truoc != "điều khoản chưa hiệu lực"
    assert kho._tinh_trang(f"{A_MCP}::D2::K1", date(2027, 3, 1), HOM_NAY)["tinh_trang_nut"] == "điều khoản chưa hiệu lực"
    kq = json.loads(mc.cong_cu_tra_cuu(kho, {"ma_nut": [f"{A_MCP}::D2::K1"], "tai_ngay": "2027-03-01",
                                            "kem_chu": False}, HOM_NAY))["ket_qua"][0]
    assert kq["tinh_trang_nut"] == "điều khoản chưa hiệu lực" and kq["hieu_luc_rieng_ap"] == f"{A_MCP}::D2"


def test_dot_bien_may_chu_mcp_nap_lai_khi_tep_hieu_luc_rieng_doi(tmp_path, monkeypatch):
    import may_chu_mcp as mc
    goc_tv, _ = _thu_vien(tmp_path)
    monkeypatch.setenv("THU_VIEN_VBPL", str(goc_tv))
    from tests.test_may_chu_mcp import ghi_goc_gia
    goc = ghi_goc_gia(tmp_path / "goc")
    dv = mc.dau_vet_tep(goc)
    assert any(x[0].endswith(hr.TEN_TEP) for x in dv[1:])
    p = hr.cac_tep(goc_tv)[0]
    p.write_text(p.read_text(encoding="utf-8") + "# sửa\n", encoding="utf-8")
    assert mc.dau_vet_tep(goc) != dv


# ------------------------------------------------------------------ 6. cổng: B2, B3 mở rộng (kiem_cong.py)

def _cong_gia(tmp_path, cac_dong=None, cuoi=DUYET):
    """Gốc mã nguồn giả (kho ngữ liệu có A::D1, A::D1::K1, A::D2) và kho giả có sua-doi.yaml đúng; thêm
    hieu-luc-rieng.yaml khi `cac_dong` khác None."""
    goc, kho = tmp_path / "goc", tmp_path / "kho"
    (goc / "data" / "documents").mkdir(parents=True)
    (goc / "data" / "documents" / f"{A}.json").write_text(json.dumps(
        {"nodes": [{"id": f"{A}::D1", "children": [{"id": f"{A}::D1::K1"}]}, {"id": f"{A}::D2"}]}), encoding="utf-8")
    tm = kho / "van-ban-phap-luat" / "lv" / "1-qppl" / "1-2024-QH15"
    tm.mkdir(parents=True)
    (tm / "sua-doi.yaml").write_text(f'tac_dong:\n  - nut: "{A}::D1"\n    nut_moi: "{A}::D2"\n' + DUYET, encoding="utf-8")
    if cac_dong is not None:
        ghi_tep(tm / hr.TEN_TEP, cac_dong, cuoi)
    return goc, kho


def test_b2_khong_co_tep_hieu_luc_rieng_van_dat(tmp_path):
    import kiem_cong as kc
    r = kc.b2_ma_nut_sua_doi(*reversed(_cong_gia(tmp_path)))
    assert r["ket_qua"] == kc.DAT and r["bang_chung"]["hieu_luc_rieng"]["so_tep"] == 0


def test_b2_tep_hieu_luc_rieng_dung_thi_dat(tmp_path):
    import kiem_cong as kc
    goc, kho = _cong_gia(tmp_path, [dong(f"{A}::D1::K1", can_cu=f"{A}::D2")])
    r = kc.b2_ma_nut_sua_doi(kho, goc)
    assert r["ket_qua"] == kc.DAT and r["bang_chung"]["hieu_luc_rieng"]["so_ma_nut"] == 2, r["bang_chung"]


@pytest.mark.parametrize("ten,cac_dong,cuoi,loi", [
    ("nut_khong_co_that", [dong(f"{A}::D9", can_cu=f"{A}::D2")], DUYET, "mã nút không có thật"),
    ("can_cu_khong_co_that", [dong(f"{A}::D1", can_cu=f"{A}::D2::K7")], DUYET, "mã nút không có thật"),
    ("van_ban_ngoai_kho_ngu_lieu", [dong(f"{A}::D1", can_cu="L9-2020-QH14::D1")], DUYET, "chưa vào kho ngữ liệu"),
    ("thieu_nguoi_duyet", [dong(f"{A}::D1", can_cu=f"{A}::D2")], 'so_phieu: "PĐX-TEST"\n', "sai dạng"),
    ("ngay_trong_khong_dieu_kien", [dong(f"{A}::D1", "", can_cu=f"{A}::D2")], DUYET, "sai dạng"),
])
def test_dot_bien_b2_tep_hieu_luc_rieng_sai_khong_dat(tmp_path, ten, cac_dong, cuoi, loi):
    import kiem_cong as kc
    goc, kho = _cong_gia(tmp_path, cac_dong, cuoi)
    r = kc.b2_ma_nut_sua_doi(kho, goc)
    assert r["ket_qua"] == kc.KHONG_DAT and any(loi in x for x in r["bang_chung"]["loi"]), (ten, r["bang_chung"]["loi"])


def test_dot_bien_b3_thieu_bo_ca_hieu_luc_rieng_khong_dat(tmp_path):
    import shutil
    import kiem_cong as kc
    goc = tmp_path / "goc"
    (goc / "tests").mkdir(parents=True)
    shutil.copytree(ROOT / "data" / "documents", goc / "data" / "documents")
    shutil.copytree(ROOT / kc.THU_MUC_BAN_CHUP_B3, goc / kc.THU_MUC_BAN_CHUP_B3)
    for t in (kc.TEP_CA_B3, kc.TEP_KHOA_B3):
        shutil.copyfile(ROOT / t, goc / t)
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == kc.KHONG_DAT and r["bang_chung"]["so_dat"] == 26
    assert "thiếu bộ ca hiệu lực riêng" in r["bang_chung"]["ly_do"]
    # đủ bộ ca nhưng bảng hiệu lực riêng kiểm thử bị sửa sau khi khóa → không đạt
    shutil.copytree(ROOT / kc.THU_MUC_BAN_CHUP_HLR, goc / kc.THU_MUC_BAN_CHUP_HLR)
    for t in (kc.TEP_CA_HLR, kc.TEP_KHOA_HLR):
        shutil.copyfile(ROOT / t, goc / t)
    assert kc.b3_tai_ngay_dieu_khoan(None, goc)["ket_qua"] == kc.DAT
    f = goc / kc.THU_MUC_BAN_CHUP_HLR / "hieu-luc-rieng" / "31-2024-QH15.yaml"
    f.write_bytes(f.read_bytes() + b"\n")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == kc.KHONG_DAT and "lệch mã băm" in r["bang_chung"]["ly_do"]
