"""
tests/test_kiem_ban_chup.py — kiểm thử đột biến cho .github/scripts/kiem_ban_chup.py (bản chụp thư viện của Actions).

Ca đúng: bản chụp nguyên vẹn → mã 0. Đột biến: sửa một byte, xóa tệp, thêm tệp, danh sách khác commit ghim,
số tệp sai, thiếu danh sách → phải bắt được.
"""
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("kiem_ban_chup", ROOT / ".github" / "scripts" / "kiem_ban_chup.py")
kbc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kbc)


def _dung(tmp_path: Path) -> tuple[Path, Path]:
    goc = tmp_path / "ban-chup"
    (goc / "dau-tu" / "1-qppl" / "A").mkdir(parents=True)
    (goc / "dau-tu" / "1-qppl" / "A" / "A.md").write_bytes(b"---\ndoc_id: A\n---\r\n")
    (goc / "dau-tu" / "1-qppl" / "A" / "original.docx").write_bytes(b"PK\x03\x04 noi dung")
    (goc / "README.md").write_text("ghi chu", encoding="utf-8")
    (goc / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    (goc / ".git").mkdir()
    (goc / ".git" / "HEAD").write_text("ref", encoding="utf-8")
    tep = sorted(p for p in goc.rglob("*") if p.is_file() and ".git" not in p.relative_to(goc).parts
                 and p.name not in ("README.md", ".gitattributes"))
    ds = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(goc).as_posix()}\n" for p in tep)
    (goc / "DANH-SACH-SHA256.txt").write_text(ds, encoding="utf-8", newline="\n")
    khoa = tmp_path / "thu-vien.lock"
    khoa.write_text(f"repo=x/y\ncommit=abc\ndanh_sach_sha256={hashlib.sha256(ds.encode()).hexdigest()}\nso_tep=2\n",
                    encoding="utf-8")
    return goc, khoa


def _ma(goc: Path, khoa: Path) -> int:
    return kbc.main(["--goc", str(goc), "--khoa", str(khoa)])


def test_ban_chup_nguyen_ven_thi_khop(tmp_path):
    goc, khoa = _dung(tmp_path)
    assert _ma(goc, khoa) == 0


def test_dot_bien_sua_mot_byte_hoac_doi_xuong_dong(tmp_path):
    goc, khoa = _dung(tmp_path)
    (goc / "dau-tu" / "1-qppl" / "A" / "A.md").write_bytes(b"---\ndoc_id: A\n---\n")
    assert _ma(goc, khoa) == 1
    assert any("lệch SHA-256" in x for x in kbc.kiem(goc, kbc.doc_khoa(khoa)))


def test_dot_bien_thieu_hoac_thua_tep(tmp_path):
    goc, khoa = _dung(tmp_path)
    (goc / "dau-tu" / "1-qppl" / "A" / "original.docx").unlink()
    (goc / "dau-tu" / "1-qppl" / "A" / "original.1.doc").write_bytes(b"x")
    loi = kbc.kiem(goc, kbc.doc_khoa(khoa))
    assert any(x.startswith("thiếu:") for x in loi) and any(x.startswith("thừa:") for x in loi)
    assert _ma(goc, khoa) == 1


def test_dot_bien_danh_sach_khac_commit_ghim_hoac_so_tep_sai(tmp_path):
    goc, khoa = _dung(tmp_path)
    khoa.write_text(khoa.read_text(encoding="utf-8").replace("so_tep=2", "so_tep=3"), encoding="utf-8")
    assert any("số tệp" in x for x in kbc.kiem(goc, kbc.doc_khoa(khoa)))
    goc2, khoa2 = _dung(tmp_path / "b")
    with open(goc2 / "DANH-SACH-SHA256.txt", "a", encoding="utf-8") as f:
        f.write("")
    khoa2.write_text("danh_sach_sha256=0000\nso_tep=2\n", encoding="utf-8")
    assert _ma(goc2, khoa2) == 1


def test_dot_bien_thieu_danh_sach_hoac_thu_muc_thi_ma_2_hoac_1(tmp_path):
    goc, khoa = _dung(tmp_path)
    (goc / "DANH-SACH-SHA256.txt").unlink()
    assert _ma(goc, khoa) == 1
    assert _ma(tmp_path / "khong-co", khoa) == 2
