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


# --- D1 (Duet PR #6): ca bỏ qua (skip, xfail) phải có trong tệp nền bỏ qua; tệp đó chỉ được bớt ---

def _chay_bq(tmp_path: Path, them: str = "", bo_qua: str = "", bo_qua_goc: str | None = None) -> tuple[int, str]:
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT.format(them=them), encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    b = tmp_path / "bq.txt"
    b.write_text("# nền bỏ qua\n" + bo_qua, encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    args = ["--junit", str(j), "--nen", str(n), "--tom-tat", str(tt), "--bo-qua", str(b)]
    if bo_qua_goc is not None:
        g = tmp_path / "bq-goc.txt"
        g.write_text("# nền bỏ qua gốc\n" + bo_qua_goc, encoding="utf-8")
        args += ["--bo-qua-goc", str(g)]
    return snkt.main(args), tt.read_text(encoding="utf-8")


def test_ca_bo_qua_co_trong_nen_bo_qua_thi_dat(tmp_path):
    ma, md = _chay_bq(tmp_path, bo_qua="tests/test_b.py::test_bo\n", bo_qua_goc="tests/test_b.py::test_bo\n")
    assert ma == 0 and "ĐẠT — không có ca bỏ qua mới" in md


def test_dot_bien_ca_bo_qua_ngoai_nen_bo_qua_thi_khong_dat(tmp_path):
    ma, md = _chay_bq(tmp_path, bo_qua_goc="")
    assert ma == 1 and "1 ca bỏ qua MỚI" in md and "`tests/test_b.py::test_bo`" in md


def test_dot_bien_xfail_ghi_la_skipped_cung_bi_bat(tmp_path):
    xf = '<testcase classname="tests.test_c" name="test_xf"><skipped type="pytest.xfail" message="x" /></testcase>'
    ma, md = _chay_bq(tmp_path, them=xf, bo_qua="tests/test_b.py::test_bo\n")
    assert ma == 1 and "`tests/test_c.py::test_xf`" in md


def test_dot_bien_ca_trung_ma_dat_truoc_bo_qua_sau_khong_nuot_duoc(tmp_path):
    trung = '<testcase classname="tests.test_a.TestLop" name="test_dat"><skipped message="s" /></testcase>'
    ma, md = _chay_bq(tmp_path, them=trung, bo_qua="tests/test_b.py::test_bo\n")
    assert ma == 1 and "`tests/test_a.py::TestLop::test_dat`" in md


def test_dot_bien_nen_bo_qua_them_ca_so_voi_goc_thi_khong_dat(tmp_path):
    ma, md = _chay_bq(tmp_path, bo_qua="tests/test_b.py::test_bo\n", bo_qua_goc="")
    assert ma == 1 and "tệp nền bỏ qua THÊM 1 ca" in md


def test_tep_nen_bo_qua_that_khong_co_ca_nao():
    assert snkt.doc_nen(ROOT / "tests" / "nen" / "bo-qua-windows-ci.txt") == set()


# --- D1b (Duet PR #8 phát hiện 1): đối chiếu junit với dòng tổng kết pytest in ra ---

def _chay_tk(tmp_path: Path, log: str, them: str = "") -> tuple[int, str]:
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT.format(them=them), encoding="utf-8")
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    lg = tmp_path / "pytest.log"
    lg.write_text(log, encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    ma = snkt.main(["--junit", str(j), "--nen", str(n), "--tom-tat", str(tt), "--log-pytest", str(lg)])
    return ma, tt.read_text(encoding="utf-8") if tt.exists() else ""


DONG_DUNG = "FAILED tests/test_a.py::TestLop::test_hong_nen[p1]\n1 failed, 2 passed, 1 skipped, 3 deselected, 1 error in 2.31s\n"


def test_junit_khop_dong_tong_ket_thi_dat(tmp_path):
    ma, md = _chay_tk(tmp_path, "....\n" + DONG_DUNG)
    assert ma == 0 and "ĐẠT — số ca junit khớp dòng tổng kết pytest" in md


def test_dot_bien_junit_bi_ghi_de_giau_ca_hong_thi_khong_dat(tmp_path):
    ma, md = _chay_tk(tmp_path, "2 failed, 2 passed, 1 skipped, 1 error in 2.31s\n")
    assert ma == 1 and "junit lệch dòng tổng kết pytest" in md and "hong: pytest in 3, junit có 2" in md


def test_dot_bien_junit_bi_cat_mat_ca_thi_khong_dat(tmp_path):
    ma, md = _chay_tk(tmp_path, "1 failed, 5 passed, 1 skipped, 1 error in 2.31s\n")
    assert ma == 1 and "tong: pytest in 8, junit có 5" in md


def test_xfail_xpass_tinh_dung_loai(tmp_path):
    xf = ('<testcase classname="tests.test_c" name="test_xf"><skipped type="pytest.xfail" message="x" /></testcase>'
          '<testcase classname="tests.test_c" name="test_xp" />')
    ma, md = _chay_tk(tmp_path, "1 failed, 2 passed, 1 skipped, 1 xfailed, 1 xpassed, 1 error in 2.3s\n", xf)
    assert ma == 0, md


def test_dot_bien_log_khong_co_dong_tong_ket_thi_ma_2(tmp_path):
    ma, _ = _chay_tk(tmp_path, "....\nkhông có tổng kết\n")
    assert ma == 2


def test_lay_dong_tong_ket_cuoi_va_doc_utf16(tmp_path):
    lg = tmp_path / "pytest.log"
    lg.write_bytes(("9 passed in 1.0s\n" + DONG_DUNG).encode("utf-16"))
    assert snkt.doc_tong_ket(lg) == {"failed": 1, "passed": 2, "skipped": 1, "deselected": 3, "error": 1}


# --- D1b vòng 2 (Duet PR #11 phát hiện 1): lỗi teardown — pytest đếm một ca hai lần, junit phải đếm khớp ---

MA_THU_TEARDOWN = '''
import pytest

@pytest.fixture
def hong_don():
    yield
    raise RuntimeError("teardown")

@pytest.fixture
def hong_dung():
    raise RuntimeError("setup")

def test_dat_hong_don(hong_don):
    pass

def test_hong_ca_don(hong_don):
    assert False

def test_hong_dung(hong_dung):
    pass

def test_dat():
    pass

def test_xf(request):
    request.node.add_marker(pytest.mark.xfail(reason="thu"))
    assert False
'''


def _pytest_that(tmp_path: Path) -> tuple[Path, Path]:
    import os
    import subprocess
    import sys
    (tmp_path / "test_td.py").write_text(MA_THU_TEARDOWN, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    kq = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path),
                         "test_td.py", f"--junitxml={tmp_path / 'kq.xml'}", "--basetemp", str(tmp_path / "bt")],
                        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    (tmp_path / "pytest.log").write_text(kq.stdout, encoding="utf-8")
    return tmp_path / "kq.xml", tmp_path / "pytest.log"


def test_loi_teardown_that_cua_pytest_van_khop(tmp_path):
    junit, log = _pytest_that(tmp_path)
    tk = snkt.doc_tong_ket(log)
    assert tk.get("error") == 3 and tk.get("failed") == 1 and tk.get("passed") == 2, log.read_text(encoding="utf-8")
    assert snkt.doi_chieu_tong_ket(tk, snkt.dem_junit(junit)) == []


def test_dot_bien_junit_that_bi_bo_mot_phan_tu_thi_lech(tmp_path):
    junit, log = _pytest_that(tmp_path)
    chu = junit.read_text(encoding="utf-8")
    dau = chu.index('<testcase classname="test_td" name="test_dat"')
    cuoi = chu.index("/>", dau) + 2
    junit.write_text(chu[:dau] + chu[cuoi:], encoding="utf-8")
    assert snkt.doi_chieu_tong_ket(snkt.doc_tong_ket(log), snkt.dem_junit(junit))



# --- D7 (Duet PR #11 vòng 2 phát hiện 1): ca bỏ qua (skip, xfail) mà teardown hỏng — không được báo lệch nhầm ---
# Junit và dòng tổng kết GHI LẠI từ một lượt pytest 9.1.1 thật (15/12/2026) trên tệp thử: fixture `yield` rồi
# `raise` ở teardown, dùng cho ca gọi skip, ca mang dấu xfail, ca gọi xfail; thêm một ca đạt.

JUNIT_BO_QUA_TEARDOWN = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="2" failures="0" skipped="4" tests="6">
<testcase classname="test_td" name="test_skip_td"><skipped type="pytest.skip" message="bo">test_td.py:9: bo</skipped>\
<error message="failed on teardown with &quot;RuntimeError: teardown&quot;">RuntimeError: teardown</error></testcase>
<testcase classname="test_td" name="test_xf_dau_td"><skipped type="pytest.xfail" message="thu" />\
<skipped type="pytest.xfail" message="thu" /></testcase>
<testcase classname="test_td" name="test_xf_goi_td"><skipped type="pytest.xfail" message="goi" />\
<error message="failed on teardown with &quot;RuntimeError: teardown&quot;">RuntimeError: teardown</error></testcase>
<testcase classname="test_td" name="test_dat" />
</testsuite></testsuites>
"""
TONG_KET_BO_QUA_TEARDOWN = "1 passed, 1 skipped, 3 xfailed, 2 errors in 0.21s\n"


def _doi_chieu_bo_qua_teardown(tmp_path: Path, junit: str) -> list[str]:
    j = tmp_path / "kq.xml"
    j.write_text(junit, encoding="utf-8")
    lg = tmp_path / "pytest.log"
    lg.write_text(TONG_KET_BO_QUA_TEARDOWN, encoding="utf-8")
    return snkt.doi_chieu_tong_ket(snkt.doc_tong_ket(lg), snkt.dem_junit(j))


def test_bo_qua_kem_loi_teardown_van_khop(tmp_path):
    # skip+teardown «1 skipped, 1 error»; xfail dấu+teardown «2 xfailed»; xfail gọi+teardown «1 xfailed, 1 error».
    assert _doi_chieu_bo_qua_teardown(tmp_path, JUNIT_BO_QUA_TEARDOWN) == []


def test_dot_bien_bo_qua_teardown_mat_phan_tu_error_thi_lech(tmp_path):
    chu = JUNIT_BO_QUA_TEARDOWN.replace(
        '<error message="failed on teardown with &quot;RuntimeError: teardown&quot;">RuntimeError: teardown</error>',
        "", 1)
    assert chu != JUNIT_BO_QUA_TEARDOWN
    assert _doi_chieu_bo_qua_teardown(tmp_path, chu)


def test_dot_bien_xfail_teardown_mat_mot_skipped_thi_lech(tmp_path):
    chu = JUNIT_BO_QUA_TEARDOWN.replace('<skipped type="pytest.xfail" message="thu" />', "", 1)
    assert chu != JUNIT_BO_QUA_TEARDOWN
    assert _doi_chieu_bo_qua_teardown(tmp_path, chu)


# --- D9 (Duet PR #12, NHẸ): ca mang dấu xfail chạy ĐẠT (xpass) mà teardown hỏng. Ghi lại từ pytest 9.1.1 thật
# (17/12/2026, tệp thử: fixture `yield` rồi `raise` ở teardown, ca mang dấu xfail `assert True`): pytest in
# «1 xfailed, 1 xpassed» nhưng junit chỉ còn MỘT phần tử <skipped> (bản ghi xpass bị phần teardown ghi đè; thuộc
# tính tests="2" của testsuite không dùng được — ở ca D7 nó cũng lệch). Junit không đủ thông tin để đếm đúng nên máy
# kiểm báo LỆCH (an toàn: chặn, không cho qua nhầm). Không sửa: sàn C11 (RE_SKIP) cấm thêm dấu xfail mới nên ca này
# không xuất hiện trong repo; ca dưới khóa hành vi an toàn đó.
JUNIT_XPASS_TEARDOWN = (
    '<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="pytest" errors="0" '
    'failures="0" skipped="1" tests="2"><testcase classname="test_d9" name="test_xpass_teardown_hong" time="0.001">'
    '<skipped type="pytest.xfail" message="thu" /></testcase></testsuite></testsuites>')
TONG_KET_XPASS_TEARDOWN = "1 xfailed, 1 xpassed in 0.18s\n"


def test_xpass_kem_loi_teardown_bao_lech_an_toan(tmp_path):
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT_XPASS_TEARDOWN, encoding="utf-8")
    lg = tmp_path / "pytest.log"
    lg.write_text(TONG_KET_XPASS_TEARDOWN, encoding="utf-8")
    lech = snkt.doi_chieu_tong_ket(snkt.doc_tong_ket(lg), snkt.dem_junit(j))
    assert lech and any(x.startswith("dat:") for x in lech), lech


def test_dot_bien_bo_qua_xpassed_trong_tong_ket_thi_khong_bat_duoc(tmp_path):
    """Ca cố ý sai: nếu dòng tổng kết không đếm xpassed vào «đạt», lệch biến mất — ca trên trượt."""
    j = tmp_path / "kq.xml"
    j.write_text(JUNIT_XPASS_TEARDOWN, encoding="utf-8")
    tk = {"xfailed": 1}  # như thể bỏ «1 xpassed»
    assert snkt.doi_chieu_tong_ket(tk, snkt.dem_junit(j)) == []
