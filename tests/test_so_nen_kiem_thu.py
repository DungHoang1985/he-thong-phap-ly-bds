"""
tests/test_so_nen_kiem_thu.py — kiểm thử đột biến cho .github/scripts/so_nen_kiem_thu.py (Actions kiem-thu-windows).

Ca đúng: không có ca hỏng mới → mã 0. Đột biến: thêm một ca hỏng ngoài nền, ca lỗi (error) ngoài nền,
junit rỗng, junit hỏng, tệp nền thiếu → phải bắt được (mã 1 hoặc 2).
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("so_nen_kiem_thu", ROOT / ".github" / "scripts" / "so_nen_kiem_thu.py")
snkt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(snkt)

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="5">
<testcase classname="tests.test_a.TestLop" name="test_dat" />
<testcase classname="tests.test_a.TestLop" name="test_hong_nen[p1]"><failure message="x">x</failure></testcase>
<testcase classname="tests.test_b" name="test_loi_nen"><error message="e">e</error></testcase>
<testcase classname="tests.test_b" name="test_bo"><skipped message="s" /></testcase>
<testcase classname="tests.test_b" name="test_nen_da_sua" />
{them}
</testsuite></testsuites>
"""
NEN = """# nền thử
tests/test_a.py::TestLop::test_hong_nen[p1]
tests/test_b.py::test_loi_nen
tests/test_b.py::test_nen_da_sua

tests/test_c.py::test_khong_chay
"""


def _chay(tmp_path: Path, them: str = "", nen: str = NEN) -> tuple[int, str]:
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT.format(them=them), encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(nen, encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    ma = snkt.main(["--junit", str(j), "--nen", str(n), "--tom-tat", str(tt)])
    return ma, tt.read_text(encoding="utf-8") if tt.exists() else ""


def test_ma_ca_doi_tu_junit_sang_ma_pytest():
    assert snkt.ma_ca("tests.test_a.TestLop", "test_x[L1-2]") == "tests/test_a.py::TestLop::test_x[L1-2]"
    assert snkt.ma_ca("tests.test_b", "test_y") == "tests/test_b.py::test_y"


def test_khong_co_ca_hong_moi_thi_dat_va_dem_dung(tmp_path):
    ma, md = _chay(tmp_path)
    assert ma == 0
    assert "| 5 | 2 | 2 | 2 | 0 | 1 |" in md
    assert "ĐẠT — không có ca hỏng mới" in md
    assert "`tests/test_b.py::test_nen_da_sua`" in md, "ca nền nay đạt phải được liệt kê"
    assert "Ca nền không có trong lượt chạy này: 1." in md


def test_dot_bien_them_ca_hong_ngoai_nen_thi_khong_dat(tmp_path):
    ma, md = _chay(tmp_path, '<testcase classname="tests.test_c" name="test_moi"><failure message="m">m</failure></testcase>')
    assert ma == 1
    assert "KHÔNG ĐẠT — 1 ca hỏng MỚI" in md and "`tests/test_c.py::test_moi`" in md
    assert "| 6 | 2 | 3 | 2 | 1 | 1 |" in md


def test_dot_bien_ca_loi_error_ngoai_nen_cung_la_hong_moi(tmp_path):
    ma, md = _chay(tmp_path, '<testcase classname="tests.test_c.TestK" name="test_e"><error message="e">e</error></testcase>')
    assert ma == 1 and "`tests/test_c.py::TestK::test_e`" in md


def test_dot_bien_ca_vua_failure_vua_error_dem_mot_lan(tmp_path):
    them = ('<testcase classname="tests.test_c" name="test_td"><failure message="f">f</failure></testcase>'
            '<testcase classname="tests.test_c" name="test_td"><error message="teardown">t</error></testcase>')
    ma, md = _chay(tmp_path, them)
    assert ma == 1 and md.count("`tests/test_c.py::test_td`") == 1


def test_dot_bien_junit_khong_co_ca_nao_thi_ma_2(tmp_path):
    j = tmp_path / "rong.xml"
    j.write_text('<testsuites><testsuite name="pytest" tests="0"></testsuite></testsuites>', encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    assert snkt.main(["--junit", str(j), "--nen", str(n), "--tom-tat", str(tmp_path / "t.md")]) == 2


def test_dot_bien_junit_hong_hoac_thieu_tep_nen_thi_ma_2(tmp_path):
    j = tmp_path / "hong.xml"
    j.write_text("<testsuites><testsuite", encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    assert snkt.main(["--junit", str(j), "--nen", str(n), "--tom-tat", str(tmp_path / "t.md")]) == 2
    j.write_text(JUNIT.format(them=""), encoding="utf-8")
    assert snkt.main(["--junit", str(j), "--nen", str(tmp_path / "khong-co.txt"),
                      "--tom-tat", str(tmp_path / "t.md")]) == 2


def test_tep_nen_xuong_dong_crlf_va_bom_van_doc_dung(tmp_path):
    ma, _ = _chay(tmp_path, nen="﻿" + NEN.replace("\n", "\r\n"))
    assert ma == 0


def test_khong_co_ban_goc_thi_bo_qua_phep_nen_chi_bot(tmp_path):
    ma, md = _chay(tmp_path)
    assert ma == 0 and "bản gốc chưa có tệp nền" in md
    assert "Không được Actions kiểm thật: 4 ca" in md


def _chay_goc(tmp_path: Path, nen_goc: str) -> tuple[int, str]:
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT.format(them=""), encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    g = tmp_path / "nen-goc.txt"
    g.write_text(nen_goc, encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    ma = snkt.main(["--junit", str(j), "--nen", str(n), "--nen-goc", str(g), "--tom-tat", str(tt)])
    return ma, tt.read_text(encoding="utf-8")


def test_nen_bot_hoac_giu_nguyen_so_voi_ban_goc_thi_dat(tmp_path):
    ma, md = _chay_goc(tmp_path, NEN + "tests/test_d.py::test_da_sua_xong\n")
    assert ma == 0 and "đạt (không thêm ca so với bản gốc)" in md


def test_dot_bien_nen_them_ca_so_voi_ban_goc_thi_khong_dat(tmp_path):
    """Duet PR #5 vòng 1: PR tự thêm ca hỏng vào nền để có lượt xanh phải bị chặn."""
    goc = NEN.replace("tests/test_b.py::test_loi_nen\n", "")
    ma, md = _chay_goc(tmp_path, goc)
    assert ma == 1
    assert "tệp nền THÊM 1 ca" in md and "`tests/test_b.py::test_loi_nen`" in md


def test_nen_go_ca_so_voi_ban_goc_thi_dat_va_liet_ke_ca_go(tmp_path):
    ma, md = _chay_goc(tmp_path, NEN + "tests/test_d.py::test_da_sua_xong\n")
    assert ma == 0
    assert "Tệp nền GỠ 1 ca" in md and "`tests/test_d.py::test_da_sua_xong`" in md
