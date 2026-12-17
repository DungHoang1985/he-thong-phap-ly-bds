"""
tests/test_kiem_bundle.py — kiểm thử đột biến cho scripts/kiem_bundle.py (GĐ2a, bước L2).

Dựng một kho Git nhỏ trong thư mục tạm, tạo bundle, giải ra một cây làm việc không có .git
(giống máy anh Dũng). Cây nguyên vẹn phải KHỚP; mỗi đột biến (sửa một byte, đổi xuống dòng,
xóa tệp, thêm tệp chưa lưu, bundle cũ hơn cây, bundle thiếu mốc, thiếu nhánh main, bundle hỏng)
phải KHÔNG KHỚP hoặc báo không chạy được.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kiem_bundle = __import__("kiem_bundle")


def _g(cwd, *args):
    p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout


@pytest.fixture()
def kho(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _g(repo, "init", "-q", "-b", "main")
    _g(repo, "config", "user.email", "kiem-thu@example.invalid")
    _g(repo, "config", "user.name", "kiem thu")
    _g(repo, "config", "core.autocrlf", "false")
    (repo / ".gitignore").write_text("site/\n*.pyc\n", encoding="utf-8")
    (repo / "scripts").mkdir()
    (repo / "scripts" / "a.py").write_text("print('a')\n", encoding="utf-8")
    (repo / "QUY-TAC.md").write_bytes("# Quy tắc\r\ndòng hai\r\n".encode("utf-8"))
    _g(repo, "add", "-A")
    _g(repo, "commit", "-q", "-m", "mot")
    _g(repo, "tag", "goc-project7")
    (repo / "scripts" / "b.py").write_text("print('b')\n", encoding="utf-8")
    _g(repo, "add", "-A")
    _g(repo, "commit", "-q", "-m", "hai")
    _g(repo, "tag", "cong-gd1-dat")
    bundle = tmp_path / "ma-nguon-git.bundle"
    _g(repo, "bundle", "create", str(bundle), "HEAD", "main", "--tags")
    cay = tmp_path / "ma-nguon"
    shutil.copytree(repo, cay, ignore=shutil.ignore_patterns(".git"))
    return {"repo": repo, "bundle": bundle, "cay": cay, "tmp": tmp_path}


MOC = ("goc-project7", "cong-gd1-dat")


def _kiem(k, **kw):
    return kiem_bundle.kiem(kw.get("bundle", k["bundle"]), kw.get("cay", k["cay"]), kw.get("moc", MOC))


def test_cay_nguyen_ven_khop(kho):
    bc = _kiem(kho)
    assert bc["khop"] is True, bc["loi"]
    assert bc["so_tep_trong_bundle"] == 4
    assert bc["tep_sua"] == [] and bc["tep_thieu"] == [] and bc["tep_thua"] == []


def test_tep_bi_gitignore_loai_khong_tinh_la_thua(kho):
    (kho["cay"] / "site").mkdir()
    (kho["cay"] / "site" / "index.html").write_text("x", encoding="utf-8")
    (kho["cay"] / "scripts" / "a.pyc").write_bytes(b"\0")
    assert _kiem(kho)["khop"] is True


def test_cay_co_git_rieng_van_so_voi_bundle(kho):
    """Cây làm việc là bản clone có .git: vẫn so với bundle, không với .git của cây."""
    cay2 = kho["tmp"] / "clone"
    _g(kho["tmp"], "clone", "-q", str(kho["bundle"]), str(cay2))
    assert _kiem(kho, cay=cay2)["khop"] is True
    (cay2 / "scripts" / "a.py").write_text("print('A')\n", encoding="utf-8")
    bc = _kiem(kho, cay=cay2)
    assert bc["khop"] is False and bc["tep_sua"] == ["scripts/a.py"]


def test_dot_bien_sua_mot_byte(kho):
    p = kho["cay"] / "scripts" / "a.py"
    p.write_bytes(p.read_bytes().replace(b"a", b"A", 1))
    bc = _kiem(kho)
    assert bc["khop"] is False
    assert bc["tep_sua"] == ["scripts/a.py"]


def test_dot_bien_doi_xuong_dong_crlf_thanh_lf(kho):
    p = kho["cay"] / "QUY-TAC.md"
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))
    bc = _kiem(kho)
    assert bc["khop"] is False
    assert bc["tep_sua"] == ["QUY-TAC.md"]


def test_dot_bien_xoa_tep(kho):
    (kho["cay"] / "scripts" / "b.py").unlink()
    bc = _kiem(kho)
    assert bc["khop"] is False
    assert bc["tep_thieu"] == ["scripts/b.py"]


def test_dot_bien_them_tep_chua_luu(kho):
    (kho["cay"] / "scripts" / "moi.py").write_text("print('moi')\n", encoding="utf-8")
    bc = _kiem(kho)
    assert bc["khop"] is False
    assert bc["tep_thua"] == ["scripts/moi.py"]


def test_dot_bien_bundle_cu_hon_cay(kho):
    """Cây đã có commit mới nhưng bundle chưa tạo lại."""
    (kho["repo"] / "scripts" / "c.py").write_text("print('c')\n", encoding="utf-8")
    _g(kho["repo"], "add", "-A")
    _g(kho["repo"], "commit", "-q", "-m", "ba")
    shutil.copy2(kho["repo"] / "scripts" / "c.py", kho["cay"] / "scripts" / "c.py")
    bc = _kiem(kho)
    assert bc["khop"] is False
    assert bc["tep_thua"] == ["scripts/c.py"]


def test_dot_bien_bundle_thieu_moc(kho):
    b2 = kho["tmp"] / "thieu-moc.bundle"
    _g(kho["repo"], "bundle", "create", str(b2), "HEAD", "main", "goc-project7")
    bc = _kiem(kho, bundle=b2)
    assert bc["khop"] is False
    assert bc["moc_thieu"] == ["cong-gd1-dat"]


def test_dot_bien_bundle_thieu_nhanh_main(kho):
    _g(kho["repo"], "branch", "-q", "khac")
    b2 = kho["tmp"] / "khong-main.bundle"
    _g(kho["repo"], "bundle", "create", str(b2), "khac", "--tags")
    bc = _kiem(kho, bundle=b2)
    assert bc["khop"] is False
    assert any("main" in x for x in bc["loi"])


def test_dot_bien_bundle_hong(kho):
    b2 = kho["tmp"] / "hong.bundle"
    du_lieu = kho["bundle"].read_bytes()
    b2.write_bytes(du_lieu[: len(du_lieu) // 2])
    bc = _kiem(kho, bundle=b2)
    assert bc["khop"] is False
    assert bc["bundle_verify"] is False


def test_khong_co_tep_bundle_la_khong_chay_duoc(kho):
    with pytest.raises(kiem_bundle.KhongChayDuoc):
        _kiem(kho, bundle=kho["tmp"] / "khong-co.bundle")


def test_lenh_dong_lenh_ma_thoat(kho):
    ok = subprocess.run([sys.executable, str(ROOT / "scripts" / "kiem_bundle.py"), str(kho["bundle"]),
                         "--cay", str(kho["cay"]), "--moc", "goc-project7", "--moc", "cong-gd1-dat"],
                        capture_output=True, text=True, encoding="utf-8")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    (kho["cay"] / "scripts" / "a.py").write_text("hong\n", encoding="utf-8")
    hong = subprocess.run([sys.executable, str(ROOT / "scripts" / "kiem_bundle.py"), str(kho["bundle"]),
                           "--cay", str(kho["cay"]), "--moc", "goc-project7"],
                          capture_output=True, text=True, encoding="utf-8")
    assert hong.returncode == 1
    assert "KHÔNG KHỚP" in hong.stdout

def test_cay_o_nhanh_viec_kiem_dung_nhanh_do(kho):
    """Cổng chạy trên nhánh việc (tên có «/»): bundle chứa nhánh đó, kiểm với nhánh đó thì khớp."""
    _g(kho["repo"], "checkout", "-q", "-b", "g3a/nhap")
    (kho["repo"] / "scripts" / "c.py").write_text("print('c')\n", encoding="utf-8")
    _g(kho["repo"], "add", "-A")
    _g(kho["repo"], "commit", "-q", "-m", "ba")
    b2 = kho["tmp"] / "nhanh-viec.bundle"
    _g(kho["repo"], "bundle", "create", str(b2), "HEAD", "main", "g3a/nhap", "--tags")
    shutil.copy2(kho["repo"] / "scripts" / "c.py", kho["cay"] / "scripts" / "c.py")
    bc = kiem_bundle.kiem(b2, kho["cay"], MOC, "g3a/nhap")
    assert bc["khop"] is True, bc["loi"]


def test_dot_bien_cay_o_nhanh_viec_ma_kiem_voi_main_thi_khong_khop(kho):
    """Lỗi gặp ở cổng g3a 15/12/2026: cây ở nhánh việc mà kiểm cố định main → báo thừa tệp."""
    _g(kho["repo"], "checkout", "-q", "-b", "g3a/nhap")
    (kho["repo"] / "scripts" / "c.py").write_text("print('c')\n", encoding="utf-8")
    _g(kho["repo"], "add", "-A")
    _g(kho["repo"], "commit", "-q", "-m", "ba")
    b2 = kho["tmp"] / "nhanh-viec.bundle"
    _g(kho["repo"], "bundle", "create", str(b2), "HEAD", "main", "g3a/nhap", "--tags")
    shutil.copy2(kho["repo"] / "scripts" / "c.py", kho["cay"] / "scripts" / "c.py")
    bc = kiem_bundle.kiem(b2, kho["cay"], MOC, "main")
    assert bc["khop"] is False and bc["tep_thua"] == ["scripts/c.py"]


def test_dong_lenh_in_dung_ten_nhanh_da_kiem(kho, capsys):
    """D4: kiểm nhánh việc thì dòng in ra ghi tên nhánh đó, không in cứng «main =»."""
    _g(kho["repo"], "checkout", "-q", "-b", "g3a/nhap")
    (kho["repo"] / "scripts" / "c.py").write_text("print('c')\n", encoding="utf-8")
    _g(kho["repo"], "add", "-A")
    _g(kho["repo"], "commit", "-q", "-m", "ba")
    b2 = kho["tmp"] / "nhanh-viec.bundle"
    _g(kho["repo"], "bundle", "create", str(b2), "HEAD", "main", "g3a/nhap", "--tags")
    shutil.copy2(kho["repo"] / "scripts" / "c.py", kho["cay"] / "scripts" / "c.py")
    sha = _g(kho["repo"], "rev-parse", "HEAD").strip()
    assert kiem_bundle.main([str(b2), "--cay", str(kho["cay"]), "--moc", "goc-project7", "--nhanh", "g3a/nhap"]) == 0
    out = capsys.readouterr().out
    assert f"g3a/nhap = {sha[:7]}" in out and "main = " not in out
