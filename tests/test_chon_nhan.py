"""
tests/test_chon_nhan.py — kiểm thử đột biến cho .github/scripts/chon_nhan.py (nhãn PR sau Actions kiem-thu-windows).

Ca đúng: PR sửa mã thường, Actions xanh → cho-duet. Đột biến: PR thêm ca vào tệp nền, sửa workflow, sửa công cụ
Actions, sửa tệp cổng, sửa CODEOWNERS → can-anh-duyet, không cho-duet; Actions đỏ → không gắn cho-duet.
"""
import importlib.util
import io
import json
from pathlib import Path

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
