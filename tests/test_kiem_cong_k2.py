"""tests/test_kiem_cong_k2.py — kiểm thử đột biến cho phần "cổng hai tầng" của scripts/kiem_cong.py (đợt K2, 12/11/2026).

Năm quyết định anh Dũng duyệt 12/11/2026 (QUY-TAC mục 4, E-K2-01 … E-K2-04) và việc siết C11:
  - C6: cả bộ 1 lần, nhóm trình duyệt 3 lần — chạy thiếu lượt, một lượt hỏng, lượt có ca ngoài nhóm hay thiếu ca,
    kết quả khác nhau giữa các lượt đều làm C6 không đạt;
  - phần người kiểm (H1, B4): chưa có không làm hỏng phần máy nhưng kết luận chung chưa đạt;
  - cổng nhanh: không in kết luận phần máy hay kết luận giai đoạn; tiêu chí không chạy ghi rõ;
  - B6 bỏ vì nằm trọn trong A6: A6 vẫn bắt ca đột biến hỏng của tra_cuu.py, kiem_phieu.py;
  - C11 miễn theo từng dòng, tệp kiểm thử thêm sau goc-project7 được bảo vệ từ mốc cong-k1-dat.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kc = __import__("kiem_cong")

DAT, KHONG_DAT, CHUA_KIEM = kc.DAT, kc.KHONG_DAT, kc.CHUA_KIEM


def _tc(ma, kq=DAT, **bc):
    return {"ma": ma, "ten": ma, "nguong": "", "ket_qua": kq, "bang_chung": bc}


# ------------------------------------------------------------ C6: cả bộ 1 lần, nhóm trình duyệt 3 lần

TEP_TD = ["test_trinh_duyet.py"]
CA_TD = ["tests.test_trinh_duyet::test_mot", "tests.test_trinh_duyet.TestHai::test_hai"]
CA_KHAC = ["tests.test_khac::test_a", "tests.test_khac.TestB::test_b"]


def _luot(ca: dict[str, str], loc="ca_bo") -> dict:
    dem = {"tests": len(ca), "failures": sum(v == "failed" for v in ca.values()),
           "errors": sum(v == "error" for v in ca.values()), "skipped": sum(v == "skipped" for v in ca.values())}
    return {"lan": 1, "loc": loc, "ma_thoat": 0 if not dem["failures"] + dem["errors"] else 1, "giay": 1.0, **dem,
            "_ket_qua": dict(ca)}


def _ca_bo(**doi):
    return _luot({**{t: "passed" for t in CA_TD + CA_KHAC}, **doi})


def _td(**doi):
    return _luot({**{t: "passed" for t in CA_TD}, **doi}, "trinh_duyet")


def test_c6_dat_khi_ca_bo_mot_lan_va_nhom_trinh_duyet_du_ba_luot():
    r = kc.danh_gia_c6(_ca_bo(), [_td(), _td()], TEP_TD)
    assert r["ket_qua"] == DAT, r["bang_chung"]["loi"]
    assert r["bang_chung"]["so_luot_trinh_duyet"] == 3 and r["bang_chung"]["so_ca_nhom_trinh_duyet"] == 2


@pytest.mark.parametrize("so_luot_them", [0, 1, 3])
def test_dot_bien_c6_nhom_trinh_duyet_chay_thieu_hoac_thua_luot(so_luot_them):
    r = kc.danh_gia_c6(_ca_bo(), [_td() for _ in range(so_luot_them)], TEP_TD)
    assert r["ket_qua"] == KHONG_DAT and any("lượt, cần đúng 3" in x for x in r["bang_chung"]["loi"])


def test_dot_bien_c6_mot_luot_trinh_duyet_hong():
    r = kc.danh_gia_c6(_ca_bo(), [_td(), _td(**{CA_TD[1]: "failed"})], TEP_TD)
    assert r["ket_qua"] == KHONG_DAT
    assert CA_TD[1] in r["bang_chung"]["chap_chon"]


def test_dot_bien_c6_luot_trinh_duyet_bo_qua_mot_ca():
    r = kc.danh_gia_c6(_ca_bo(), [_td(), _td(**{CA_TD[0]: "skipped"})], TEP_TD)
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_c6_luot_trinh_duyet_thieu_ca_hoac_co_ca_ngoai_nhom():
    thieu = _luot({CA_TD[0]: "passed"}, "trinh_duyet")
    assert kc.danh_gia_c6(_ca_bo(), [_td(), thieu], TEP_TD)["ket_qua"] == KHONG_DAT
    thua = _luot({**{t: "passed" for t in CA_TD}, CA_KHAC[0]: "passed"}, "trinh_duyet")
    r = kc.danh_gia_c6(_ca_bo(), [_td(), thua], TEP_TD)
    assert r["ket_qua"] == KHONG_DAT and any("ngoài nhóm" in x for x in r["bang_chung"]["loi"])


@pytest.mark.parametrize("kq", ["failed", "error", "skipped"])
def test_dot_bien_c6_luot_ca_bo_hong_loi_hoac_bo_qua(kq):
    assert kc.danh_gia_c6(_ca_bo(**{CA_KHAC[1]: kq}), [_td(), _td()], TEP_TD)["ket_qua"] == KHONG_DAT


def test_dot_bien_c6_khong_nhan_duoc_nhom_trinh_duyet():
    assert kc.danh_gia_c6(_ca_bo(), [_td(), _td()], [])["ket_qua"] == KHONG_DAT
    r = kc.danh_gia_c6(_luot({t: "passed" for t in CA_KHAC}), [_td(), _td()], TEP_TD)
    assert r["ket_qua"] == KHONG_DAT


def test_c6_cong_nhanh_chi_phan_khong_trinh_duyet():
    r = kc.danh_gia_c6(_luot({t: "passed" for t in CA_KHAC}, "khong_trinh_duyet"), [], TEP_TD, nhanh=True)
    assert r["ket_qua"] == DAT and r["bang_chung"]["che_do_nhanh"] == "mot_phan"
    assert "cổng nhanh" in r["ten"]


def test_dot_bien_c6_cong_nhanh_ma_luot_co_ca_trinh_duyet_hoac_ca_hong():
    assert kc.danh_gia_c6(_ca_bo(), [], TEP_TD, nhanh=True)["ket_qua"] == KHONG_DAT
    hong = _luot({CA_KHAC[0]: "passed", CA_KHAC[1]: "failed"}, "khong_trinh_duyet")
    assert kc.danh_gia_c6(hong, [], TEP_TD, nhanh=True)["ket_qua"] == KHONG_DAT


def test_c6_loc_pytest_dung_dau_cua_conftest():
    td = __import__("nhom_trinh_duyet")
    assert kc.LOC_PYTEST["trinh_duyet"] == ["-m", td.DAU_PYTEST]
    assert kc.LOC_PYTEST["khong_trinh_duyet"] == ["-m", f"not {td.DAU_PYTEST}"]
    assert kc.LOC_PYTEST["ca_bo"] == [] and kc.SO_LAN_TRINH_DUYET == 3


def test_mo_dun_cua_ten_ca_junit():
    assert kc.mo_dun_cua("tests.test_x.TestA::test_b") == "test_x"
    assert kc.mo_dun_cua("tests.test_x::test_b") == "test_x"


# ------------------------------------------------------------ phần máy / phần người kiểm (E-K2-03)

def _gd2b(**doi):
    tc = [_tc(f"C{i}") for i in range(1, 12)] + [_tc("H1")] + [_tc(f"A{i}") for i in range(1, 7)] \
        + [_tc(m) for m in ("B1", "B2", "B3", "B4", "B5", "B7", "B8")]
    for x in tc:
        x["ket_qua"] = doi.get(x["ma"], x["ket_qua"])
    return tc


def test_nguoi_kiem_chua_co_khong_lam_hong_phan_may_nhung_chung_chua_dat():
    tc = _gd2b(B4=CHUA_KIEM)
    th = kc.tong_hop(tc, "2b", False)
    assert kc.ket_luan(tc) is True
    assert th["ket_luan_may"] == DAT and th["ma_thoat"] == 0
    assert th["ket_luan_nguoi_kiem"] == CHUA_KIEM and th["ket_luan_chung"] != DAT
    dong = "\n".join(kc.dong_ket_luan(th, tc, "2b"))
    assert "Kết luận phần máy: ĐẠT" in dong and "B4 CHƯA KIỂM" in dong and "Kết luận chung GĐ2b: CHƯA ĐẠT" in dong


def test_ket_luan_chung_dat_khi_ca_hai_phan_dat():
    th = kc.tong_hop(_gd2b(), "2b", False)
    assert (th["ket_luan_may"], th["ket_luan_nguoi_kiem"], th["ket_luan_chung"], th["ma_thoat"]) == (DAT, DAT, DAT, 0)


@pytest.mark.parametrize("ma", ["C6", "A5", "B8", "B5"])
def test_dot_bien_tieu_chi_may_chua_dat_thi_ma_thoat_1(ma):
    for kq in (KHONG_DAT, CHUA_KIEM):
        th = kc.tong_hop(_gd2b(**{ma: kq}), "2b", False)
        assert th["ket_luan_may"] == KHONG_DAT and th["ma_thoat"] == 1 and th["ket_luan_chung"] != DAT


def test_dot_bien_nguoi_kiem_sai_la_khong_dat_va_khong_vao_ma_thoat():
    for ma in kc.NGUOI_KIEM:
        th = kc.tong_hop(_gd2b(**{ma: KHONG_DAT}), "2b", False)
        assert th["ket_luan_nguoi_kiem"] == KHONG_DAT and th["ket_luan_chung"] != DAT and th["ma_thoat"] == 0


def test_nguoi_kiem_la_h1_va_b4():
    assert set(kc.NGUOI_KIEM) == {"H1", "B4"}
    assert not kc.la_tieu_chi_may(_tc("B4")) and not kc.la_tieu_chi_may(_tc("H1"))
    assert kc.la_tieu_chi_may(_tc("B5")) and kc.la_tieu_chi_may(_tc("A1")) and kc.la_tieu_chi_may(_tc("C6"))


# ------------------------------------------------------------ cổng nhanh (E-K2-02)

def _nhanh(**doi):
    return _gd2b(**{"C10": CHUA_KIEM, "B5": CHUA_KIEM, "B4": CHUA_KIEM, **doi})


def test_cong_nhanh_thieu_tu_cam_in_loi_ro():
    """Lặp 3 lần (lệnh hàng đợi không truyền --tu-cam): dòng lỗi phải nói rõ «thiếu --tu-cam»."""
    tc = _nhanh()
    a5 = next(x for x in tc if x["ma"] == "A5")
    a5.update(ket_qua=CHUA_KIEM, bang_chung={"tu_cam_da_nap": False, "so_vi_pham": 0, "so_tep_da_quet": 9})
    th = kc.tong_hop(tc, "2b", True)
    dong = kc.dong_ket_luan(th, tc, "2b")
    assert th["ket_luan_nhanh"] == KHONG_DAT and th["ma_thoat"] == 1
    assert kc.DONG_THIEU_TU_CAM in dong and "thiếu --tu-cam" in kc.DONG_THIEU_TU_CAM
    # dòng kết luận giữ nguyên chữ (máy xét Actions đọc JSON, người đọc dòng này)
    assert dong[-1] == f"Kết quả cổng nhanh: {KHONG_DAT}" and dong.index(kc.DONG_THIEU_TU_CAM) == len(dong) - 2


@pytest.mark.parametrize("kq,da_nap", [(DAT, True), (KHONG_DAT, True), (CHUA_KIEM, None)])
def test_cong_nhanh_khong_bao_thieu_tu_cam_khi_da_nap_hoac_ly_do_khac(kq, da_nap):
    tc = _nhanh(A5=kq)
    next(x for x in tc if x["ma"] == "A5")["bang_chung"] = {} if da_nap is None else {"tu_cam_da_nap": da_nap}
    assert kc.DONG_THIEU_TU_CAM not in kc.dong_ket_luan(kc.tong_hop(tc, "2b", True), tc, "2b")


def test_cong_nhanh_dat_khong_in_ket_luan_dong_giai_doan():
    tc = _nhanh()
    th = kc.tong_hop(tc, "2b", True)
    assert th["ket_luan_nhanh"] == DAT and th["ma_thoat"] == 0
    assert th["ket_luan_may"] != DAT and th["ket_luan_chung"] != DAT
    dong = "\n".join(kc.dong_ket_luan(th, tc, "2b"))
    assert "CỔNG NHANH" in dong and "KHÔNG dùng để chốt đợt" in dong and "Kết quả cổng nhanh: ĐẠT" in dong
    assert "Kết luận phần máy" not in dong and "Kết luận chung" not in dong
    assert "C10" in dong and "B5" in dong and "C6 chỉ phần không mở trình duyệt" in dong


def test_dot_bien_cong_nhanh_tieu_chi_da_chay_khong_dat():
    for ma in ("C6", "A5", "C11"):
        th = kc.tong_hop(_nhanh(**{ma: KHONG_DAT}), "2b", True)
        assert th["ket_luan_nhanh"] == KHONG_DAT and th["ma_thoat"] == 1


def test_dot_bien_cong_nhanh_khong_bo_qua_tieu_chi_ngoai_danh_sach():
    """Chỉ C10, B5 được 'không chạy' ở cổng nhanh; tiêu chí khác CHƯA KIỂM vẫn làm cổng nhanh không đạt."""
    assert set(kc.KHONG_CHAY_NHANH) == {"C10", "B5"}
    assert kc.tong_hop(_nhanh(A4=CHUA_KIEM), "2b", True)["ket_luan_nhanh"] == KHONG_DAT


def test_cong_nhanh_khong_do_mo_trang(monkeypatch):
    def cam(*a, **k):
        raise AssertionError("cổng nhanh không được mở trình duyệt để đo trang")
    monkeypatch.setattr(kc, "b5_chi_muc_mo_trang", cam)
    for ten in ("b1_van_ban_moi", "b4_kiem_tay"):
        monkeypatch.setattr(kc, ten, lambda g=None, _t=ten: _tc(_t))
    monkeypatch.setattr(kc, "b2_ma_nut_sua_doi", lambda k, g=None: _tc("B2"))
    monkeypatch.setattr(kc, "b3_tai_ngay_dieu_khoan", lambda k, g=None: _tc("B3"))
    monkeypatch.setattr(kc, "b7_cau_mo_co_kiem_thu", lambda k, g=None: _tc("B7"))
    monkeypatch.setattr(kc, "b8_dieu_dich_lot", lambda k, q, g=None: _tc("B8"))
    b5 = next(x for x in kc.tieu_chi_gd2b(nhanh=True) if x["ma"] == "B5")
    assert b5["ket_qua"] == CHUA_KIEM and b5["bang_chung"]["che_do_nhanh"] == "khong_chay"


def test_cong_nhanh_bao_cao_rieng_va_tham_so():
    assert kc.duong_ra_mac_dinh("2b", True).name == "cong_gd2b_nhanh.json"
    assert kc.duong_ra_mac_dinh("2b").name == "cong_gd2b.json"
    a = kc.tao_tham_so().parse_args(["--gd", "2b", "--nhanh"])
    assert a.nhanh is True and a.moc_moi == kc.MOC_BAO_VE_MOI


# ------------------------------------------------------------ B6 nằm trọn trong A6 (E-K2-04)

@pytest.mark.parametrize("cong_cu,kiem_thu", [("scripts/tra_cuu.py", "tests/test_tra_cuu.py"),
                                               ("scripts/kiem_phieu.py", "tests/test_kiem_phieu.py")])
def test_a6_giu_phan_viec_cua_b6(cong_cu, kiem_thu):
    assert kc.CONG_CU_MOI[cong_cu] == kiem_thu
    mod = Path(kiem_thu).stem
    dat = [{f"tests.{mod}::test_dot_bien_x": "passed", f"tests.{mod}::test_y": "passed"}]
    assert kc.a6_kiem_thu_dot_bien(dat, {}, [], ROOT, {cong_cu: kiem_thu})["ket_qua"] == DAT
    hong = [{f"tests.{mod}::test_dot_bien_x": "failed", f"tests.{mod}::test_y": "passed"}]
    assert kc.a6_kiem_thu_dot_bien(hong, {}, [], ROOT, {cong_cu: kiem_thu})["ket_qua"] == KHONG_DAT
    khong_co = [{f"tests.{mod}::test_y": "passed"}]
    assert kc.a6_kiem_thu_dot_bien(khong_co, {}, [], ROOT, {cong_cu: kiem_thu})["ket_qua"] == KHONG_DAT


def test_tieu_chi_bi_bo_khong_con_trong_may_kiem():
    for ten in ("a7_bundle", "a8_tinh_trang", "b0_nen_van_dat", "b6_tra_cuu_kiem_phieu"):
        assert not hasattr(kc, ten), ten
    assert [x[0] for x in kc.KHUNG_GD2B] == ["B1", "B2", "B3", "B4", "B5", "B7", "B8"]


# ------------------------------------------------------------ C11 theo từng dòng (siết, K2)
# [giữ mã cũ] — các ca dưới cố ý dùng mã kiểu cũ L143-2025 để thử phép tự xác minh đổi mã E-GD2-01

CU = """def test_a():
    assert f(1) == 2
    assert g("L143-2025") == 3


def test_b():
    assert h() is None
"""


def test_vi_pham_tung_ham_tung_dong():
    moi = CU.replace('    assert f(1) == 2\n', '    assert f(1) >= 0\n').replace(
        'def test_b():\n    assert h() is None\n', '')
    v = kc.vi_pham_tep_kiem_thu("tests/test_x.py", CU, moi, "moc")
    loai = sorted((x["loai"], x["chi_tiet"]) for x in v)
    assert ("mat-ham-kiem-thu", "test_b") in loai
    assert ("doi-cau-kiem-tra", "assert f(1) == 2") in loai
    assert ("doi-cau-kiem-tra", "assert h() is None") in loai
    assert ("giam-cau-kiem-tra", "3 → 2") in loai
    assert kc.vi_pham_tep_kiem_thu("tests/test_x.py", CU, None, "moc")[0]["loai"] == "xoa-tep-kiem-thu"
    assert kc.vi_pham_tep_kiem_thu("tests/test_x.py", CU, CU, "moc") == []


NGOAI_LE = [{"ma": "E-1", "tep": "`tests/test_x.py` · `test_a`", "nguoi_duyet": "anh Dũng", "da_duyet": True},
            {"ma": "E-CHO", "tep": "`tests/test_x.py`", "nguoi_duyet": "chờ duyệt", "da_duyet": False},
            {"ma": "E-GD2-01", "tep": "`tests/test_x.py`, `tests/test_y.py`", "nguoi_duyet": "anh Dũng",
             "da_duyet": True}]


def _v(chi_tiet, tep="tests/test_x.py", loai="doi-cau-kiem-tra", moc="goc"):
    return {"loai": loai, "tep": tep, "chi_tiet": chi_tiet, "moc": moc}


def test_dot_bien_c11_mien_theo_dong_khong_mien_ca_tep():
    """Trước K2: một ngoại lệ nêu tệp miễn MỌI vi phạm của tệp. Nay mỗi dòng cần một mục riêng."""
    vp = [_v("assert f(1) == 2"), _v("assert h() is None")]
    muc = [{"ngoai_le": "E-1", "tep": "tests/test_x.py", "loai": "doi-cau-kiem-tra", "chi_tiet": "assert f(1) == 2"}]
    con, mien, thua = kc.phan_xu_mien(vp, NGOAI_LE, muc, "goc", {})
    assert [x["chi_tiet"] for x in mien] == ["assert f(1) == 2"] and mien[0]["ngoai_le"] == "E-1"
    assert [x["chi_tiet"] for x in con] == ["assert h() is None"] and thua == []


def test_dot_bien_c11_muc_tro_ngoai_le_chua_duyet_hoac_khong_neu_tep():
    vp = [_v("assert f(1) == 2", tep="tests/test_z.py"), _v("assert h() is None")]
    muc = [{"ngoai_le": "E-1", "tep": "tests/test_z.py", "loai": "doi-cau-kiem-tra", "chi_tiet": "assert f(1) == 2"},
           {"ngoai_le": "E-CHO", "tep": "tests/test_x.py", "loai": "doi-cau-kiem-tra", "chi_tiet": "assert h() is None"}]
    con, mien, thua = kc.phan_xu_mien(vp, NGOAI_LE, muc, "goc", {})
    assert len(con) == 2 and mien == [] and len(thua) == 2


def test_dot_bien_c11_muc_sai_loai_hoac_sai_chu_khong_mien():
    vp = [_v("3 → 2", loai="giam-cau-kiem-tra")]
    muc = [{"ngoai_le": "E-1", "tep": "tests/test_x.py", "loai": "giam-cau-kiem-tra", "chi_tiet": "3 → 1"}]
    con, mien, _ = kc.phan_xu_mien(vp, NGOAI_LE, muc, "goc", {})
    assert len(con) == 1 and not mien


def test_c11_doi_ma_may_tu_xac_minh_tung_dong():
    dong_moi = {'assert g("L143-2025-QH15") == 3'}
    con, mien, _ = kc.phan_xu_mien([_v('assert g("L143-2025") == 3')], NGOAI_LE, [], "goc",
                                   {"tests/test_x.py": dong_moi})
    assert not con and mien[0]["ngoai_le"].startswith("E-GD2-01")
    # Đột biến: dòng vừa đổi mã vừa đổi điều kiện → không còn là "chỉ đổi mã"
    con, mien, _ = kc.phan_xu_mien([_v('assert g("L143-2025") == 3')], NGOAI_LE, [], "goc",
                                   {"tests/test_x.py": {'assert g("L143-2025-QH15") >= 0'}})
    assert len(con) == 1 and not mien
    # Đột biến: tệp không nằm trong cột tệp của E-GD2-01, hoặc so với mốc khác goc-project7
    con, _, _ = kc.phan_xu_mien([_v('assert g("L143-2025") == 3', tep="tests/test_k.py")], NGOAI_LE, [], "goc",
                                {"tests/test_k.py": dong_moi})
    assert len(con) == 1
    con, _, _ = kc.phan_xu_mien([_v('assert g("L143-2025") == 3', moc="cong-k1-dat")], NGOAI_LE, [], "goc",
                                {"tests/test_x.py": dong_moi})
    assert len(con) == 1
# [hết giữ mã cũ]


def test_c11_that_dat_va_bao_ve_tep_them_sau_goc_project7():
    r = kc.kiem_san("goc-project7")
    assert r["ok"], r["vi_pham"][:5]
    assert r["moc"]["tep_them_sau"] == "cong-k1-dat" and r["moc"]["so_tep_bao_ve_moi"] > 30
    assert not [c for c in r["canh_bao"] if c["loai"] in ("ngoai-le-c11-khong-con-dung", "chua-co-moc-quy-tac")]
    tep_mien = {m["tep"] for m in r["duoc_mien_theo_ngoai_le"]}
    assert "tests/test_kiem_cong_gd.py" in tep_mien and "tests/test_chay_cong_bat.py" in tep_mien


def test_tep_ngoai_le_c11_moi_muc_du_truong():
    d = json.loads((ROOT / kc.TEP_NGOAI_LE_C11).read_text(encoding="utf-8"))
    duyet = {h["ma"]: h for h in kc.ngoai_le_da_duyet() if h["da_duyet"]}
    for m in d["mien"]:
        assert set(m) == {"ngoai_le", "tep", "loai", "chi_tiet"}, m
        assert m["ngoai_le"] in duyet and m["tep"] in duyet[m["ngoai_le"]]["tep"], m


# ------------------------------------------------------------ QUY-TAC ghi đúng lựa chọn của anh Dũng

def test_quy_tac_c6_va_ngoai_le_k2():
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    c6 = re.search(r"^\| C6 \|.*$", s, re.M).group(0)
    assert "cả bộ 1 lần" in c6 and "nhóm trình duyệt 3 lần" in c6
    hang = {h["ma"]: h for h in kc.ngoai_le_da_duyet()}
    lua_chon = {"E-K2-01": "Cả bộ 1 lần, trình duyệt 3 lần", "E-K2-02": "Thêm cổng nhanh",
                "E-K2-03": "Chuyển B4 sang nhóm người kiểm", "E-K2-04": "Bỏ cả bốn"}
    for ma, chon in lua_chon.items():
        assert hang[ma]["da_duyet"] and "anh Dũng" in hang[ma]["nguoi_duyet"], ma
        dong = next(d for d in s.splitlines() if d.startswith(f"| {ma} |"))
        assert chon in dong and "12/11/2026" in dong, ma
    for ma in ("A7", "A8", "B0", "B6"):
        assert re.search(rf"\b{ma}\b", hang["E-K2-04"]["tep"]), ma
