"""
tests/test_so_ca_voi_main.py — kiểm thử đột biến cho .github/scripts/so_ca_voi_main.py (so tập ca lượt PR với main).

Ca đúng: cùng tập ca → không mất, không bỏ qua mới. Đột biến: PR làm mất ca (xóa, bị loại bằng dấu trinh_duyet),
thêm skip/xfail, ca trùng mã nuốt skip, junit hỏng/rỗng/thiếu → phải bắt được.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("so_ca_voi_main", ROOT / ".github" / "scripts" / "so_ca_voi_main.py")
scm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scm)

CA = {
    "a": '<testcase classname="tests.test_a" name="test_1" />',
    "b": '<testcase classname="tests.test_a.Lop" name="test_2[p]" />',
    "c": '<testcase classname="tests.test_b" name="test_3"><failure message="f" /></testcase>',
}


def _junit(tmp_path: Path, ten: str, *ca: str) -> Path:
    p = tmp_path / ten
    p.write_text('<?xml version="1.0"?><testsuites><testsuite>' + "".join(ca) + "</testsuite></testsuites>", encoding="utf-8")
    return p


def test_cung_tap_ca_thi_sach(tmp_path):
    kq = scm.so(_junit(tmp_path, "pr.xml", *CA.values()), _junit(tmp_path, "main.xml", *CA.values()))
    assert kq == {"mat": [], "bo_qua_moi": [], "so_ca_pr": 3, "so_ca_main": 3, "loi": None}


def test_pr_them_ca_moi_khong_phai_mat(tmp_path):
    moi = '<testcase classname="tests.test_c" name="test_moi" />'
    kq = scm.so(_junit(tmp_path, "pr.xml", *CA.values(), moi), _junit(tmp_path, "main.xml", *CA.values()))
    assert kq["mat"] == [] and kq["bo_qua_moi"] == []


def test_dot_bien_pr_lam_mat_ca_thi_bat(tmp_path):
    kq = scm.so(_junit(tmp_path, "pr.xml", CA["a"], CA["c"]), _junit(tmp_path, "main.xml", *CA.values()))
    assert kq["mat"] == ["tests/test_a.py::Lop::test_2[p]"]


def test_dot_bien_pr_them_skip_hoac_xfail_thi_bat(tmp_path):
    sk = '<testcase classname="tests.test_a" name="test_1"><skipped type="pytest.xfail" message="x" /></testcase>'
    kq = scm.so(_junit(tmp_path, "pr.xml", sk, CA["b"], CA["c"]), _junit(tmp_path, "main.xml", *CA.values()))
    assert kq["bo_qua_moi"] == ["tests/test_a.py::test_1"] and kq["mat"] == []


def test_dot_bien_ca_trung_ma_khong_nuot_skip(tmp_path):
    sk = '<testcase classname="tests.test_a" name="test_1"><skipped message="s" /></testcase>'
    kq = scm.so(_junit(tmp_path, "pr.xml", *CA.values(), sk), _junit(tmp_path, "main.xml", *CA.values()))
    assert kq["bo_qua_moi"] == ["tests/test_a.py::test_1"]


def test_skip_co_san_o_main_khong_tinh_la_moi(tmp_path):
    sk = '<testcase classname="tests.test_a" name="test_1"><skipped message="s" /></testcase>'
    kq = scm.so(_junit(tmp_path, "pr.xml", sk, CA["b"]), _junit(tmp_path, "main.xml", sk, CA["b"]))
    assert kq["bo_qua_moi"] == []


def test_dot_bien_junit_thieu_hong_hoac_rong_thi_ghi_loi(tmp_path):
    tot = _junit(tmp_path, "main.xml", *CA.values())
    hong = tmp_path / "hong.xml"
    hong.write_text("<testsuites><testsuite>", encoding="utf-8")
    for pr in (tmp_path / "khong-co.xml", hong, _junit(tmp_path, "rong.xml")):
        kq = scm.so(pr, tot)
        assert kq["loi"], pr.name
    assert scm.so(tot, tmp_path / "khong-co.xml")["loi"]


def test_main_ghi_json_va_luon_ma_0(tmp_path):
    ra = tmp_path / "so-ca.json"
    assert scm.main(["--junit-pr", str(tmp_path / "x.xml"), "--junit-main", str(tmp_path / "y.xml"), "--ra", str(ra)]) == 0
    assert json.loads(ra.read_text(encoding="utf-8"))["loi"]


def test_thu_nghiem_thu_them_ca_bo_qua():
    import pytest
    pytest.skip("THỬ nghiệm thu PR #8: Actions phải đỏ vì ca bỏ qua mới")
