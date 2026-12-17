"""
tests/test_chon_nhan.py — kiểm thử đột biến cho .github/scripts/chon_nhan.py (nhãn PR sau Actions kiem-thu-windows).

Ca đúng: PR sửa mã thường, Actions xanh → cho-duet. Đột biến: PR thêm ca vào tệp nền, sửa workflow, sửa công cụ
Actions, sửa tệp cổng, sửa CODEOWNERS → can-anh-duyet, không cho-duet; Actions đỏ → không gắn cho-duet.
"""
import importlib.util
import io
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("chon_nhan", ROOT / ".github" / "scripts" / "chon_nhan.py")
cn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cn)


def test_pr_ma_thuong_xanh_thi_gan_cho_duet():
    kq = cn.chon("success", ["scripts/ingest.py", "tests/test_x.py", "QUY-TAC.md"])
    assert kq["them"] == ["cho-duet"] and kq["go"] == []


def test_dot_bien_pr_sua_tep_nen_hoac_workflow_thi_can_anh_duyet_khong_cho_duet():
    for tep in ("tests/nen/kiem-thu-windows-ci.txt", "tests/nen/thu-vien.lock", ".github/workflows/kiem-thu-windows.yml",
                ".github/scripts/so_nen_kiem_thu.py", ".github/CODEOWNERS", "scripts/chay-cong.bat",
                "scripts/chay-cong-goi.bat"):
        kq = cn.chon("success", ["scripts/ingest.py", tep])
        assert kq["them"] == ["can-anh-duyet"] and "cho-duet" in kq["go"], tep
        assert kq["thuoc_do"] == [tep]


def test_dot_bien_actions_do_thi_khong_gan_cho_duet():
    for kq_chay in ("failure", "cancelled", ""):
        kq = cn.chon(kq_chay, ["scripts/ingest.py"])
        assert "cho-duet" not in kq["them"] and "cho-duet" in kq["go"]


def test_ten_gan_giong_khong_bi_nham_la_thuoc_do():
    kq = cn.chon("success", ["tests/nen-154-ca-loi-20261214.txt", "scripts/chay-cong-khac.py", "github/workflows/x.yml"])
    assert kq["them"] == ["cho-duet"]


def test_dong_lenh_doc_stdin_in_json(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(".github/workflows/kiem-thu-windows.yml\n"))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert cn.main(["--ket-qua", "success"]) == 0
    assert json.loads(capsys.readouterr().out)["them"] == ["can-anh-duyet"]


# --- D1 (Duet PR #6): cấu hình pytest, conftest, requirements.lock là thước đo; so tập ca với main ---

def test_dot_bien_pr_sua_cau_hinh_pytest_o_moi_cap_thu_muc_thi_can_anh_duyet():
    for tep in ("tests/conftest.py", "conftest.py", "tests/con/conftest.py", "requirements.lock", "pytest.ini",
                "tests/pytest.ini", "tests/tox.ini", "pyproject.toml", "setup.cfg", "tests/pytest.toml",
                "scripts/nhom_trinh_duyet.py", "tests/browser_helper.py", "sitecustomize.py", "pytest.py",
                "_pytest/main.py", "Tests/Conftest.py", "REQUIREMENTS.LOCK", "TESTS/NEN/x.txt", ".GitHub/Workflows/a.yml"):
        kq = cn.chon("success", ["scripts/ingest.py", tep])
        assert kq["them"] == ["can-anh-duyet"] and "cho-duet" in kq["go"], tep


def test_doi_ten_khoi_conftest_van_bi_bat_vi_xet_ca_ten_cu():
    ten, so = cn.doc_tep(['{"f": "tests/vo_hai.py", "p": "tests/conftest.py"}', '{"f": "scripts/a.py", "p": null}'])
    assert so == 2 and "tests/conftest.py" in ten
    kq = cn.chon("success", ten, so, 2)
    assert kq["them"] == ["can-anh-duyet"]


def test_ten_tep_co_ky_tu_xuong_dong_doc_qua_json_khong_vo():
    ten, so = cn.doc_tep(['{"f": "tests/a\\nb.py", "p": null}'])
    assert so == 1 and ten == ["tests/a\nb.py"]


def test_dot_bien_danh_sach_tep_khong_du_thi_can_anh_duyet():
    assert cn.chon("success", ["scripts/a.py"], 1, 2)["them"] == ["can-anh-duyet"]
    assert cn.chon("success", ["scripts/a.py"] * 3000, 3000, 3000)["them"] == ["can-anh-duyet"]
    assert cn.chon("success", ["scripts/a.py"], 1, 1)["them"] == ["cho-duet"]


def test_dot_bien_mat_ca_hoac_them_ca_bo_qua_so_voi_main_thi_can_anh_duyet():
    sach = {"mat": [], "bo_qua_moi": [], "loi": None}
    assert cn.chon("success", ["scripts/a.py"], 1, 1, sach)["them"] == ["cho-duet"]
    for so_ca in ({"mat": ["tests/test_a.py::t"], "bo_qua_moi": [], "loi": None},
                  {"mat": [], "bo_qua_moi": ["tests/test_a.py::t"], "loi": None}):
        kq = cn.chon("success", ["scripts/a.py"], 1, 1, so_ca)
        assert kq["them"] == ["can-anh-duyet"] and "cho-duet" in kq["go"]


def test_chua_so_duoc_tap_ca_thi_khong_gan_cho_duet():
    kq = cn.chon("success", ["scripts/a.py"], 1, 1, {"mat": [], "bo_qua_moi": [], "loi": "thiếu junit"})
    assert kq["them"] == [] and "cho-duet" in kq["go"]


def test_main_doc_stdin_json_va_tep_so_ca(tmp_path, monkeypatch, capsys):
    sc = tmp_path / "so-ca.json"
    sc.write_text(json.dumps({"mat": [], "bo_qua_moi": ["tests/test_a.py::t"], "loi": None}), encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b'{"f": "scripts/a.py", "p": null}\n'), encoding="utf-8"))
    assert cn.main(["--ket-qua", "success", "--so-tep-pr", "1", "--so-ca", str(sc)]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["them"] == ["can-anh-duyet"]


# --- D1b (Duet PR #8 phát hiện 1): mã PR thêm có thể ghi đè junit sau khi pytest chạy → can-anh-duyet ---

def _dong(ten, patch, trang_thai="modified"):
    return json.dumps({"f": ten, "p": None, "s": trang_thai, "d": patch})


def test_dot_bien_test_thuong_them_atexit_hoac_ghi_junit_thi_can_anh_duyet():
    for them in ("+import atexit", "+    os._exit(0)", "+    p = sys.argv[sys.argv.index('--junitxml') + 1]",
                 "+open(r'D:\\a\\_temp\\kiem-thu.xml', 'w')", "+def pytest_sessionfinish(session):",
                 "+pytest_plugins = ['x']", "+ATEXIT.register(f)"):
        dong = [_dong("tests/test_vo_hai.py", "@@ -1 +1,2 @@\n x = 1\n" + them)]
        dh = cn.dau_hieu_ghi_de(dong)
        assert dh and dh[0].startswith("tests/test_vo_hai.py"), them
        kq = cn.chon("success", ["tests/test_vo_hai.py"], 1, 1, {"mat": [], "bo_qua_moi": [], "loi": None}, dh)
        assert kq["them"] == ["can-anh-duyet"] and "cho-duet" in kq["go"], them


def test_dong_xoa_hoac_tep_khong_phai_ma_khong_tinh():
    assert cn.dau_hieu_ghi_de([_dong("tests/test_a.py", "@@ -1,2 +1 @@\n-import atexit\n x = 1")]) == []
    assert cn.dau_hieu_ghi_de([_dong("docs/huong-dan.md", "@@ -0,0 +1 @@\n+atexit, junit")]) == []
    assert cn.dau_hieu_ghi_de([_dong("tests/test_a.py", None, "removed")]) == []
    assert cn.dau_hieu_ghi_de([_dong("tests/test_a.py", "@@ -1 +1 @@\n-x = 1\n+x = 2")]) == []


def test_dot_bien_tep_ma_khong_co_diff_thi_tinh_la_dau_hieu():
    dh = cn.dau_hieu_ghi_de([_dong("scripts/lon.py", None)])
    assert dh and "không dò được" in dh[0]


def test_pr_sach_van_cho_duet_khi_khong_co_dau_hieu():
    dong = [_dong("scripts/ingest.py", "@@ -1 +1 @@\n-x = 1\n+x = 2")]
    kq = cn.chon("success", ["scripts/ingest.py"], 1, 1, {"mat": [], "bo_qua_moi": [], "loi": None},
                 cn.dau_hieu_ghi_de(dong))
    assert kq["them"] == ["cho-duet"]


# ------------------------------------------------------------------ D12 (Duet PR #18 điểm 5): tách nhãn theo người viết
# PR do Claude viết (nhánh dieu-phoi/…, claude/…) do Codex soát → xanh thì gắn kiem-thu-xanh, không gắn cho-duet
# (cho-duet là «chờ Duet», chỉ cho PR do Codex hoặc Antigravity viết).

SACH = {"mat": [], "bo_qua_moi": [], "loi": None}


@pytest.mark.parametrize("nhanh", ["dieu-phoi/d12-d13", "claude/x", "Dieu-Phoi/X"])
def test_pr_claude_xanh_thi_gan_kiem_thu_xanh_khong_cho_duet(nhanh):
    kq = cn.chon("success", ["scripts/a.py"], 1, 1, SACH, [], nhanh)
    assert kq["them"] == ["kiem-thu-xanh"] and "cho-duet" in kq["go"]


@pytest.mark.parametrize("nhanh", ["codex/viec", "antigravity/tiep-noi", "", "nhanh-dieu-phoi/x"])
def test_pr_codex_antigravity_xanh_van_gan_cho_duet(nhanh):
    kq = cn.chon("success", ["scripts/a.py"], 1, 1, SACH, [], nhanh)
    assert kq["them"] == ["cho-duet"] and "kiem-thu-xanh" in kq["go"]


@pytest.mark.parametrize("ca", ["do", "thuoc_do", "mat_ca"])
def test_dot_bien_nhanh_claude_khong_bo_duoc_can_anh_duyet_hay_gan_nhan_khi_do(ca):
    """Tên nhánh do người mở PR đặt: chỉ đổi nhãn báo hiệu, không làm mất can-anh-duyet, không gắn gì khi Actions đỏ."""
    nhanh = "dieu-phoi/x"
    if ca == "do":
        kq = cn.chon("failure", ["scripts/a.py"], 1, 1, SACH, [], nhanh)
        assert kq["them"] == [] and {"cho-duet", "kiem-thu-xanh"} <= set(kq["go"])
    elif ca == "thuoc_do":
        kq = cn.chon("success", [".github/workflows/nhan-pr.yml"], 1, 1, SACH, [], nhanh)
        assert kq["them"] == ["can-anh-duyet"] and {"cho-duet", "kiem-thu-xanh"} <= set(kq["go"])
    else:
        kq = cn.chon("success", ["scripts/a.py"], 1, 1, {"mat": ["t::a"], "bo_qua_moi": [], "loi": None}, [], nhanh)
        assert kq["them"] == ["can-anh-duyet"]


def test_khong_co_ten_nhanh_thi_giu_cach_cu():
    assert cn.chon("success", ["scripts/a.py"], 1, 1, SACH, [])["them"] == ["cho-duet"]
    assert "kiem-thu-xanh" not in cn.chon("success", ["scripts/a.py"], 1, 1, SACH, [])["go"]


def test_dot_bien_bo_nhan_nhanh_claude_thi_pr_claude_bi_giao_duet(monkeypatch):
    """Ca cố ý sai: không nhận nhánh Claude (bản trước D12) thì PR Claude viết bị gắn cho-duet — ca trên trượt."""
    monkeypatch.setattr(cn, "la_nhanh_claude", lambda nhanh: False)
    assert cn.chon("success", ["scripts/a.py"], 1, 1, SACH, [], "dieu-phoi/x")["them"] == ["cho-duet"]


def test_main_doc_ten_nhanh_tu_tep(tmp_path, monkeypatch, capsys):
    nhanh = tmp_path / "nhanh.txt"
    nhanh.write_text("dieu-phoi/d12-d13\n", encoding="utf-8")
    so_ca = tmp_path / "so-ca.json"
    so_ca.write_text(json.dumps(SACH), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b'{"f": "scripts/a.py", "p": null}\n'),
                                                      encoding="utf-8"))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert cn.main(["--ket-qua", "success", "--so-tep-pr", "1", "--so-ca", str(so_ca), "--nhanh-tep", str(nhanh)]) == 0
    assert json.loads(capsys.readouterr().out)["them"] == ["kiem-thu-xanh"]
