"""tests/test_kiem_cong_qua_gio.py — C6 khi một lượt pytest vượt trần thời gian (D10, ngoại lệ E-D10-01, 16/12/2026).

Lỗi gốc: cổng `main-d7` ngày 16/12 bị cắt ở trần 3600 giây, `subprocess.TimeoutExpired` không được bắt nên
`kiem_cong.py` ngã, không có báo cáo. Nay: trần 5400 giây; quá trần thì C6 KHÔNG ĐẠT «quá giờ» và báo cáo vẫn được ghi.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kc = __import__("kiem_cong")


def _qua_gio(cmd, timeout=1800, env=None, cwd=None):
    raise subprocess.TimeoutExpired(cmd, timeout)


def _luot_dat(loc: str, lan: int = 1) -> dict:
    return {"lan": lan, "loc": loc, "ma_thoat": 0, "giay": 1.0, "tests": 1, "failures": 0, "errors": 0, "skipped": 0,
            "_ket_qua": {"tests.test_td::test_a": "passed"}}


def test_tran_truyen_cho_pytest_la_5400_giay(monkeypatch, tmp_path):
    thay = []

    def gia(cmd, timeout=1800, env=None, cwd=None):
        thay.append(timeout)
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(kc, "chay", gia)
    kc.chay_pytest(1, tmp_path)
    assert thay == [5400]


@pytest.mark.parametrize("loc", sorted(kc.LOC_PYTEST))
def test_chay_pytest_qua_gio_tra_ket_qua_thay_vi_nga(monkeypatch, tmp_path, loc):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    r = kc.chay_pytest(2, tmp_path, loc=loc)
    assert "vượt trần 5400 giây" in r["qua_gio"] and loc in r["qua_gio"]
    assert r["_ket_qua"] == {}


def test_loi_khac_khong_bi_coi_la_qua_gio(monkeypatch, tmp_path):
    monkeypatch.setattr(kc, "chay", lambda *a, **k: (3, "hỏng", 1.0))
    with pytest.raises(kc.KhongChayDuoc, match="pytest không sinh"):
        kc.chay_pytest(1, tmp_path)


@pytest.mark.parametrize("nhanh", [False, True])
def test_dot_bien_c6_luot_ca_bo_qua_gio_la_khong_dat(monkeypatch, tmp_path, nhanh):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    tc = kc.danh_gia_c6(kc.chay_pytest(1, tmp_path), [], ["test_td.py"], nhanh=nhanh)
    assert tc["ket_qua"] == kc.KHONG_DAT
    assert tc["bang_chung"]["ly_do"].startswith("không đạt – quá giờ")


@pytest.mark.parametrize("cho_qua_gio", [0, 1])
def test_dot_bien_c6_luot_trinh_duyet_qua_gio_la_khong_dat(monkeypatch, tmp_path, cho_qua_gio):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    cac = [_luot_dat("trinh_duyet", 2), _luot_dat("trinh_duyet", 3)]
    cac[cho_qua_gio] = kc.chay_pytest(2 + cho_qua_gio, tmp_path, loc="trinh_duyet")
    tc = kc.danh_gia_c6(_luot_dat("ca_bo"), cac, ["test_td.py"])
    assert tc["ket_qua"] == kc.KHONG_DAT and "quá giờ" in tc["bang_chung"]["ly_do"]


@pytest.mark.parametrize("qua_gio_o_lan", [1, 2])
def test_main_qua_gio_van_ghi_bao_cao_va_thoat_ma_1(monkeypatch, tmp_path, capsys, qua_gio_o_lan):
    """Chạy `main()` thật, chỉ giả các bước nặng: quá giờ ở lượt nào cũng ra báo cáo và không chạy lượt pytest sau đó."""
    ra = tmp_path / "cong.json"
    monkeypatch.setattr(sys, "argv", ["kiem_cong.py", "--gd", "1", "--ra", str(ra)])
    monkeypatch.setenv("LEGAL_NGAY_TRA", "2026-12-16")
    monkeypatch.setattr(kc, "cay_co_thay_doi_chua_luu", lambda: [])
    monkeypatch.setattr(kc, "git", lambda *a: "0" * 40)
    monkeypatch.setattr(kc, "dat_ngay_tra_cua_luot", lambda m: None)
    monkeypatch.setattr(kc, "dung", lambda lan: ({"ma_thoat": 0, "cong_doan_dat": 8}, ""))
    monkeypatch.setattr(kc, "kiem_bao_cao_cong", lambda: [])
    monkeypatch.setattr(kc, "anh_san_pham", lambda: {"a": "1"})
    monkeypatch.setattr(kc, "chay_node", lambda: {"t.js": {"ma_thoat": 0}})
    monkeypatch.setattr(kc, "kiem_ca_vang", lambda moc: {"ok": True, "_ids_ndcp_nd96": []})
    monkeypatch.setattr(kc, "kiem_do_nhay_ndcp", lambda ids: {"ok": True})
    monkeypatch.setattr(kc, "kiem_san", lambda *a: {"ok": True, "vi_pham": [], "duoc_mien_theo_ngoai_le": [],
                                                     "canh_bao": []})
    monkeypatch.setattr(kc, "kiem_tay", lambda: {"ket_qua": kc.DAT})
    da_chay = []
    that = kc.chay_pytest

    def luot(lan, thu_muc, giu_lai=None, loc="ca_bo"):
        da_chay.append(lan)
        if lan != qua_gio_o_lan:
            return _luot_dat(loc, lan)
        with monkeypatch.context() as m:
            m.setattr(kc, "chay", _qua_gio)
            return that(lan, thu_muc, giu_lai, loc)

    monkeypatch.setattr(kc, "chay_pytest", luot)
    assert kc.main() == 1
    assert da_chay == list(range(1, qua_gio_o_lan + 1))
    bc = json.loads(ra.read_text(encoding="utf-8"))
    c6 = next(x for x in bc["tieu_chi"] if x["ma"] == "C6")
    assert c6["ket_qua"] == kc.KHONG_DAT and "quá giờ" in c6["bang_chung"]["ly_do"]
    assert bc["ket_luan_may"] == kc.KHONG_DAT
    assert "không đạt – quá giờ" in capsys.readouterr().out
