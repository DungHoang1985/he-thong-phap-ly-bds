"""
tests/test_sinh_tinh_trang.py — kiểm thử đột biến cho scripts/sinh_tinh_trang.py (GĐ2a, K8, bước L2).

Dựng một kho nhỏ giả định (2 thẻ hồ sơ, 1 kỹ năng, 1 thẻ văn bản, phiếu), một sổ theo dõi và báo cáo cổng
trong thư mục tạm. Trang sinh ra phải phản ánh đúng nguồn; mỗi đột biến ở nguồn (đổi phiên bản, bỏ thẻ,
lệch mã băm, quá hạn kiểm tra, thêm phiếu, cổng hỏng, đóng câu hỏi mở) phải làm trang đổi đúng chỗ;
chế độ --kiem phải bắt trang cũ. Máy không được ghi vào kho.
"""

import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
stt = __import__("sinh_tinh_trang")

NGAY = dt.date(2026, 10, 25)

THE_TT = """---
the_ho_so:
  ma: GD-TT-01
  ten: "Tài liệu giả định một"
  phien_ban: "1.2.0"
  trang_thai: "đã khóa"
  ban_goc: "Kho"
  cap_nhat: "2026-10-20"
  nguoi_duyet: "Người duyệt giả định · PĐX-2026-900"
  van_ban_dan_chieu:
    - ten: "Luật giả định"
      ngay_kiem_tra: "chưa kiểm tra"
    - ten: "Nghị định giả định"
      ngay_kiem_tra: "2026-10-01"
---

# Nội dung
"""

THE_BG = """---
the_ho_so:
  ma: GD-BG-01
  ten: "Bàn giao giả định"
  phien_ban: "Bản chụp 01/10/2026"
  trang_thai: "đang soạn"
  ban_goc: "Bản chụp"
  cap_nhat: "2026-10-01"
  nguoi_duyet: "Người duyệt giả định · PĐX-2026-901"
  van_ban_dan_chieu: []
---
"""

KY_NANG = "---\nname: ky-nang-gia-dinh\n---\n\nPhiên bản kỹ năng 2.1.0 · Mã GD-KN-01\n"

SO = """# SỔ THEO DÕI

Cập nhật lần cuối: 25/10/2026 09:00 — cuộc giả định.

## 1. Đang ở đâu

- **Giai đoạn:** GĐ giả định đang chạy.

## 3. Câu hỏi mở

4. ~~Đã đóng~~ — đóng.
5. Câu hỏi giả định năm.
7. Câu hỏi giả định bảy.

## 4. Lưu ý
"""


def _the_van_ban(sha, ngay_kiem="2026-10-10", tinh_trang="còn hiệu lực"):
    return f"""---
so_hieu: "99/2026/NĐ-CP"
ten: "Nghị định giả định"
loai: "Nghị định"
co_quan: "Chính phủ"
doc_id: "ND99-2026-CP"
ngay_ban_hanh: "2026-01-01"
ngay_hieu_luc: "2026-02-01"
ngay_het_hieu_luc: ""
tinh_trang: "{tinh_trang}"
nhom: "1-qppl"
chu_de_chinh: "dau-tu"
chu_de_phu: []
bac_nguon: "1"
sha256: "{sha}"
ngay_kiem_tra: "{ngay_kiem}"
---
"""


@pytest.fixture()
def nguon(tmp_path):
    kho = tmp_path / "kho"
    (kho / "hs" / "1-tri-thuc").mkdir(parents=True)
    (kho / "hs" / "1-tri-thuc" / "tai-lieu.md").write_text(THE_TT, encoding="utf-8")
    (kho / "hs" / "3-ban-giao").mkdir(parents=True)
    (kho / "hs" / "3-ban-giao" / "ban-giao.md").write_text(THE_BG, encoding="utf-8")
    (kho / "hs" / "2-ky-nang" / "ky-nang-gia-dinh" / "references").mkdir(parents=True)
    (kho / "hs" / "2-ky-nang" / "ky-nang-gia-dinh" / "SKILL.md").write_text(KY_NANG, encoding="utf-8")
    # bản sao trong references/ không phải bản gốc: không được vào sổ đăng ký
    (kho / "hs" / "2-ky-nang" / "ky-nang-gia-dinh" / "references" / "ban-sao.md").write_text(
        THE_TT.replace("GD-TT-01", "GD-TT-77"), encoding="utf-8")
    vb = kho / "van-ban-phap-luat" / "dau-tu" / "1-qppl" / "99-2026-ND-CP"
    vb.mkdir(parents=True)
    (vb / "original.docx").write_bytes(b"tep goc gia dinh")
    (vb / "99-2026-ND-CP.md").write_text(_the_van_ban(hashlib.sha256(b"tep goc gia dinh").hexdigest()),
                                         encoding="utf-8")
    for d in ("_cho-duyet", "_nhat-ky", "RAW"):
        (kho / d).mkdir()
    (kho / "_nhat-ky" / "PDX-2026-900_mot.md").write_text("x", encoding="utf-8")
    (kho / "_nhat-ky" / "PDX-2026-901_hai.md").write_text("x", encoding="utf-8")
    (kho / "RAW" / "ghi.md").write_text(THE_TT.replace("GD-TT-01", "GD-TT-88"), encoding="utf-8")
    so = tmp_path / "SO-THEO-DOI.md"
    so.write_text(SO, encoding="utf-8")
    mn = tmp_path / "ma-nguon"
    (tmp_path / "ket-qua-gd1" / "bao-cao").mkdir(parents=True)
    (mn / "data" / "citations").mkdir(parents=True)
    (tmp_path / "ket-qua-gd1" / "bao-cao" / "cong_gd1.json").write_text(json.dumps({
        "cong": "GĐ1", "thoi_diem": "2026-10-25T01:00:00+00:00", "moi_truong": {"commit": "abcdef1234"},
        "ket_luan_may": "ĐẠT", "tieu_chi": [{"ma": "C1", "ket_qua": "ĐẠT"}, {"ma": "C2", "ket_qua": "ĐẠT"}]},
        ensure_ascii=False), encoding="utf-8")
    (mn / "data" / "citations" / "citations.json").write_text(json.dumps({"citations": [
        {"status": "AMBIGUOUS"}, {"status": "AMBIGUOUS"}, {"status": "VALIDATED"}]}), encoding="utf-8")
    (mn / "data" / "citations" / "review_decisions.json").write_text('{"decisions": [{"a": 1}]}', encoding="utf-8")
    return {"kho": kho, "so": so, "mn": mn, "tmp": tmp_path, "vb": vb}


def _sinh(n):
    return stt.sinh(n["kho"], n["so"], n["mn"], ngay=NGAY)


def _bam_cay(goc: Path) -> dict:
    return {p.relative_to(goc).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(goc.rglob("*")) if p.is_file()}


def test_trang_phan_anh_dung_nguon(nguon):
    t = _sinh(nguon)
    assert "| GD-TT-01 | Tài liệu giả định một | `hs/1-tri-thuc/tai-lieu.md` | 1.2.0 | đã khóa | 2026-10-20 | 1/2 |" in t
    assert "| GD-BG-01 |" in t
    assert "| GD-KN-01 | ky-nang-gia-dinh |" in t and "| 2.1.0 | theo gói cài |" in t
    assert "| 99/2026/NĐ-CP | `ND99-2026-CP` | còn hiệu lực | 2026-02-01 |  | 2026-10-10 | 1 | khớp |" in t
    assert "| Cổng GĐ1 | ĐẠT (2/2 tiêu chí đạt; commit abcdef1;" in t
    assert "0 chờ duyệt; 2 đã xử lý" in t and "mới nhất `PDX-2026-901_hai`" in t
    assert "| Hàng đợi AMBIGUOUS | 2 chỗ dẫn chiếu; 1 quyết định đã ghi |" in t
    assert "| Câu hỏi mở | 2 (số 5, 7) |" in t
    assert "GĐ giả định đang chạy." in t


def test_khong_lay_ban_sao_references_va_raw(nguon):
    t = _sinh(nguon)
    assert "GD-TT-77" not in t and "GD-TT-88" not in t


def test_sinh_hai_lan_giong_het_va_khong_ghi_vao_kho(nguon):
    truoc = _bam_cay(nguon["kho"])
    assert _sinh(nguon) == _sinh(nguon)
    assert _bam_cay(nguon["kho"]) == truoc


def test_dot_bien_doi_phien_ban_trong_the(nguon):
    p = nguon["kho"] / "hs" / "1-tri-thuc" / "tai-lieu.md"
    p.write_text(THE_TT.replace('"1.2.0"', '"1.3.0"'), encoding="utf-8")
    t = _sinh(nguon)
    assert "| 1.3.0 | đã khóa |" in t and "| 1.2.0 |" not in t


def test_dot_bien_bo_the_tai_lieu(nguon):
    (nguon["kho"] / "hs" / "3-ban-giao" / "ban-giao.md").write_text("# không có thẻ\n", encoding="utf-8")
    assert "GD-BG-01" not in _sinh(nguon)


def test_dot_bien_lech_ma_bam(nguon):
    (nguon["vb"] / "original.docx").write_bytes(b"tep goc da bi sua")
    t = _sinh(nguon)
    assert "| LỆCH |" in t and "1 lệch mã băm" in t


def test_dot_bien_qua_han_va_chua_kiem_tra(nguon):
    the = nguon["vb"] / "99-2026-ND-CP.md"
    sha = hashlib.sha256(b"tep goc gia dinh").hexdigest()
    the.write_text(_the_van_ban(sha, ngay_kiem="2026-08-01"), encoding="utf-8")
    assert "2026-08-01 (quá 30 ngày)" in _sinh(nguon)
    the.write_text(_the_van_ban(sha, ngay_kiem="", tinh_trang=""), encoding="utf-8")
    t = _sinh(nguon)
    assert "| chưa ghi |" in t and "| chưa kiểm tra |" in t
    assert "1 chưa ghi tình trạng; 1 chưa kiểm tra hiệu lực" in t


def test_dot_bien_them_phieu_cho_duyet(nguon):
    (nguon["kho"] / "_cho-duyet" / "PDX-2026-902_ba.md").write_text("x", encoding="utf-8")
    t = _sinh(nguon)
    assert "1 chờ duyệt" in t and "`PDX-2026-902_ba`" in t


def test_dot_bien_cong_khong_dat(nguon):
    p = nguon["tmp"] / "ket-qua-gd1" / "bao-cao" / "cong_gd1.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["ket_luan_may"] = "KHÔNG ĐẠT"
    d["tieu_chi"][1]["ket_qua"] = "KHÔNG ĐẠT"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    t = _sinh(nguon)
    assert "KHÔNG ĐẠT (1/2 tiêu chí đạt" in t and "C2 KHÔNG ĐẠT" in t


def test_cong_hai_noi_lay_ban_moi_nhat(nguon):
    them = nguon["tmp"] / "bao-cao"
    them.mkdir()
    (them / "cong_gd1.json").write_text(json.dumps({
        "cong": "GĐ1", "thoi_diem": "2026-10-26T01:00:00+00:00", "moi_truong": {"commit": "9999999aaa"},
        "ket_luan_may": "ĐẠT", "tieu_chi": [{"ma": "C1", "ket_qua": "ĐẠT"}]}, ensure_ascii=False), encoding="utf-8")
    t = stt.sinh(nguon["kho"], nguon["so"], nguon["mn"], cong=[nguon["tmp"] / "ket-qua-gd1" / "bao-cao", them],
                 ngay=NGAY)
    assert "commit 9999999" in t and "commit abcdef1" not in t


def _ghi_cong(thu_muc: Path, ten: str, **them):
    thu_muc.mkdir(parents=True, exist_ok=True)
    (thu_muc / ten).write_text(json.dumps({
        "thoi_diem": "2026-11-22T21:10:33+00:00", "moi_truong": {"commit": "c6b6e92abc"},
        "ket_luan_may": "ĐẠT", "tieu_chi": [{"ma": "B2", "ket_qua": "ĐẠT"}], **them}, ensure_ascii=False),
        encoding="utf-8")


def test_doc_bao_cao_may_anh_cua_chay_cong(nguon):
    """chay-cong.bat từ K2 ghi báo cáo vào ket-qua-<đợt>/bao-cao-may-anh: trang phải đọc mặc định, kèm kết luận
    người kiểm (lỗi 24/11/2026: trang còn ghi cổng GĐ2a sau khi GĐ2b đóng)."""
    _ghi_cong(nguon["tmp"] / "ket-qua-p071b" / "bao-cao-may-anh", "cong_gd2b.json",
              cong="GĐ2b", che_do="day_du", ket_luan_nguoi_kiem="ĐẠT")
    t = _sinh(nguon)
    assert "| Cổng GĐ2b | ĐẠT · người kiểm ĐẠT (1/1 tiêu chí đạt; commit c6b6e92;" in t
    assert "| Mã nguồn cổng tra cứu | `ma-nguon\\` |" in t and "cổng GĐ2b ĐẠT | 2026-11-22 |" in t


def test_bo_bao_cao_cong_nhanh(nguon):
    """Cổng nhanh không có kết luận (QUY-TAC 3c): không đưa lên trang, theo tên tệp hay theo che_do."""
    bc = nguon["tmp"] / "ket-qua-gd1" / "bao-cao"
    _ghi_cong(bc, "cong_gd2b_nhanh.json", cong="GĐ2b (cổng nhanh)", che_do="nhanh",
              ket_luan_may="KHÔNG ÁP DỤNG (cổng nhanh)")
    _ghi_cong(bc, "cong_gd2c.json", cong="GĐ2c thử", che_do="nhanh")
    t = _sinh(nguon)
    assert "cổng nhanh" not in t and "GĐ2c" not in t and "| Cổng GĐ1 | ĐẠT" in t


def test_dot_bien_dong_cau_hoi_mo(nguon):
    nguon["so"].write_text(SO.replace("5. Câu hỏi giả định năm.", "5. ~~Câu hỏi giả định năm~~ — đóng."),
                           encoding="utf-8")
    assert "| Câu hỏi mở | 1 (số 7) |" in _sinh(nguon)


def test_khong_doc_bao_cao_trong_data_reports_cua_ma_nguon(nguon):
    """data/reports bị build_all --clean xóa: trang không được phụ thuộc vào đó."""
    (nguon["mn"] / "data" / "reports").mkdir(parents=True)
    (nguon["mn"] / "data" / "reports" / "cong_gd9.json").write_text('{"cong": "GĐ9", "tieu_chi": []}',
                                                                   encoding="utf-8")
    assert "GĐ9" not in _sinh(nguon)


def test_o_bang_thoat_dau_gach_dung(nguon):
    p = nguon["kho"] / "hs" / "1-tri-thuc" / "tai-lieu.md"
    p.write_text(THE_TT.replace("Tài liệu giả định một", "Tài liệu | có gạch"), encoding="utf-8")
    assert "Tài liệu \\| có gạch" in _sinh(nguon)


def test_bundle_khong_khop_hien_tren_trang(nguon, tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    for lenh in (["init", "-q", "-b", "main"], ["config", "user.email", "kiem-thu@example.invalid"],
                 ["config", "user.name", "kiem thu"], ["config", "core.autocrlf", "false"]):
        subprocess.run(["git", *lenh], cwd=repo, check=True, capture_output=True)
    # ghi byte: write_text trên Windows đổi "\n" thành "\r\n", cây và bundle lệch ngay từ đầu
    (repo / "a.txt").write_bytes(b"a\n")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "a"], cwd=repo, check=True, capture_output=True)
    for m in ("goc-project7", "quy-tac-gd1", "cong-gd1-dat"):
        subprocess.run(["git", "tag", m], cwd=repo, check=True, capture_output=True)
    b = tmp_path / "ma-nguon-git.bundle"
    subprocess.run(["git", "bundle", "create", str(b), "HEAD", "main", "--tags"], cwd=repo, check=True,
                   capture_output=True)
    cay = tmp_path / "cay"
    shutil.copytree(repo, cay, ignore=shutil.ignore_patterns(".git"))
    t = stt.sinh(nguon["kho"], nguon["so"], cay, bundle=b, ngay=NGAY)
    assert "| Bundle Git | KHỚP |" in t
    sha = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=repo, capture_output=True,
                         text=True).stdout.strip()
    # cây không có .git: commit lấy theo bundle, giống trên máy có .git
    assert f"| Mã nguồn | main {sha} (theo bundle) |" in t
    (cay / "a.txt").write_bytes(b"b\n")
    assert "| Bundle Git | KHÔNG KHỚP" in stt.sinh(nguon["kho"], nguon["so"], cay, bundle=b, ngay=NGAY)


def test_bundle_so_voi_nhanh_cua_head_khi_main_cu(nguon, tmp_path):
    """Lỗi 18/12/2026: cổng chạy trên nhánh g3a-nhap, main cục bộ cũ; bundle chứa HEAD, main, g3a-nhap và khớp
    g3a-nhap, nhưng trang so với main nên báo KHÔNG KHỚP và ghi commit main cũ. Trang phải so với nhánh của HEAD
    và nhắc main trong bundle cũ."""
    repo = tmp_path / "repo"
    repo.mkdir()
    for lenh in (["init", "-q", "-b", "main"], ["config", "user.email", "kiem-thu@example.invalid"],
                 ["config", "user.name", "kiem thu"], ["config", "core.autocrlf", "false"]):
        subprocess.run(["git", *lenh], cwd=repo, check=True, capture_output=True)
    (repo / "a.txt").write_bytes(b"a\n")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "a"], cwd=repo, check=True, capture_output=True)
    sha_main = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=repo, capture_output=True,
                              text=True).stdout.strip()
    for m in ("goc-project7", "quy-tac-gd1", "cong-gd1-dat"):
        subprocess.run(["git", "tag", m], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-q", "-b", "g3a-nhap"], cwd=repo, check=True, capture_output=True)
    (repo / "a.txt").write_bytes(b"b\n")
    subprocess.run(["git", "commit", "-q", "-am", "b"], cwd=repo, check=True, capture_output=True)
    sha = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=repo, capture_output=True,
                         text=True).stdout.strip()
    b = tmp_path / "ma-nguon-git.bundle"
    subprocess.run(["git", "bundle", "create", str(b), "HEAD", "main", "g3a-nhap", "--tags"], cwd=repo,
                   check=True, capture_output=True)
    cay = tmp_path / "cay"
    shutil.copytree(repo, cay, ignore=shutil.ignore_patterns(".git"))
    t = stt.sinh(nguon["kho"], nguon["so"], cay, bundle=b, ngay=NGAY)
    assert "| Bundle Git | KHỚP (so với nhánh g3a-nhap); ⚠ main trong bundle là " + sha_main in t
    assert f"| Mã nguồn | g3a-nhap {sha} (theo bundle) |" in t
    assert "KHÔNG KHỚP" not in t
    # ca cố ý sai: so cố định với main (hành vi cũ) thì cùng bundle, cùng cây phải KHÔNG KHỚP
    import kiem_bundle
    assert not kiem_bundle.kiem(b, cay, nhanh="main")["khop"]
    # Codex PR #26 vòng 1 (VỪA): bundle thiếu main vẫn phải KHÔNG KHỚP dù cây khớp nhánh của HEAD
    b2 = tmp_path / "thieu-main.bundle"
    subprocess.run(["git", "bundle", "create", str(b2), "HEAD", "g3a-nhap", "--tags"], cwd=repo, check=True,
                   capture_output=True)
    t2 = stt.sinh(nguon["kho"], nguon["so"], cay, bundle=b2, ngay=NGAY)
    assert "| Bundle Git | KHÔNG KHỚP — bundle không có nhánh main (so với nhánh g3a-nhap) |" in t2
    # cây sửa sau bundle vẫn bị bắt khi so với nhánh của HEAD
    (cay / "a.txt").write_bytes(b"c\n")
    assert "| Bundle Git | KHÔNG KHỚP" in stt.sinh(nguon["kho"], nguon["so"], cay, bundle=b, ngay=NGAY)


def test_chon_nhanh_bundle():
    assert stt.chon_nhanh_bundle({}) == "main"
    assert stt.chon_nhanh_bundle({"HEAD": "a", "refs/heads/main": "a", "refs/heads/x": "a"}) == "main"
    assert stt.chon_nhanh_bundle({"HEAD": "b", "refs/heads/main": "a", "refs/heads/y": "b",
                                  "refs/heads/x": "b"}) == "x"
    assert stt.chon_nhanh_bundle({"HEAD": "c", "refs/heads/main": "a"}) == "main"


def test_dong_lenh_kiem_bat_trang_cu(nguon):
    ra = nguon["tmp"] / "TINH-TRANG.md"
    goc = [sys.executable, str(ROOT / "scripts" / "sinh_tinh_trang.py"), "--kho", str(nguon["kho"]),
           "--so-theo-doi", str(nguon["so"]), "--ma-nguon", str(nguon["mn"]), "--ra", str(ra)]
    chua = subprocess.run(goc + ["--kiem"], capture_output=True, text=True, encoding="utf-8")
    assert chua.returncode == 1
    r = subprocess.run(goc + ["--ngay", "2026-10-25"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    # khác ngày sinh nhưng nguồn không đổi: vẫn khớp
    k = subprocess.run(goc + ["--kiem", "--ngay", "2026-10-26"], capture_output=True, text=True, encoding="utf-8")
    assert k.returncode == 0, k.stdout
    (nguon["kho"] / "_cho-duyet" / "PDX-2026-903_bon.md").write_text("x", encoding="utf-8")
    lech = subprocess.run(goc + ["--kiem"], capture_output=True, text=True, encoding="utf-8")
    assert lech.returncode == 1 and "LỆCH" in lech.stdout
    # sửa tay trang cũng là lệch
    subprocess.run(goc, capture_output=True, text=True, encoding="utf-8")
    ra.write_text(ra.read_text(encoding="utf-8").replace("| 1.2.0 |", "| 9.9.9 |"), encoding="utf-8")
    assert subprocess.run(goc + ["--kiem"], capture_output=True, text=True, encoding="utf-8").returncode == 1


def test_khong_co_kho_la_khong_chay_duoc(nguon):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "sinh_tinh_trang.py"), "--kho",
                        str(nguon["tmp"] / "khong-co"), "--so-theo-doi", str(nguon["so"]),
                        "--ra", str(nguon["tmp"] / "x.md")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2
