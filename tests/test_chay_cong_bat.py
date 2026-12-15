"""tests/test_chay_cong_bat.py
Lỗi S9 của rà soát kiến trúc 12/11/2026 ở tệp cổng `..\\chay-cong.bat` (nằm cạnh thư mục mã nguồn, ngoài Git):
  - đặt lại `ma-nguon\\` theo bundle (`git reset --hard`) mà không kiểm còn thay đổi chưa lưu Git → có thể mất việc;
  - mỗi lần chạy thêm một dòng `safe.directory "*"` vào cấu hình Git TOÀN MÁY;
  - không trả mã thoát của máy kiểm cổng.

K2 (12/11/2026, ngoại lệ E-K2-04, anh Dũng chọn «Bỏ cả bốn»): tệp cổng KHÔNG còn đặt lại cây theo bundle — cổng chạy
thẳng trên cây làm việc; cổng đầy đủ dừng nếu còn thay đổi chưa lưu Git, cổng nhanh (E-K2-02) chạy được và ghi chú;
bundle chỉ là bản sao lưu, tạo lại và kiểm sau khi phần máy đạt; máy chưa có kho Git thì lấy mã từ bundle một lần;
chỉ tải Chromium (cần mạng) khi máy chưa có. Ba ca "đặt cây theo bundle / dừng khi chưa tạo bundle / thiếu bundle là
lỗi" đổi thành ca của hành vi mới.

Kiểm bằng cách chạy bản sao của tệp cổng trong một cây thư mục tạm (kho Git nhỏ + bundle), với cấu hình Git toàn máy
trỏ sang tệp tạm (GIT_CONFIG_GLOBAL) để phép thử không đụng cấu hình thật. Biến CHAY_CONG_CHI_KIEM_GIT=1 làm tệp cổng
dừng ngay sau bước Git (không tạo môi trường Python, không dựng, không chạy cổng).
Tệp cổng là .bat nên kiểm thử này chỉ có nghĩa trên Windows — cổng luôn được chạy bằng chính tệp đó.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEP_CONG = ROOT / "scripts" / "chay-cong.bat"
TEP_GOI = ROOT / "scripts" / "chay-cong-goi.bat"
DONG_MAY_KIEM = ".venv\\Scripts\\python scripts\\kiem_cong.py"


def git(kho: Path, *tham_so: str, env: dict | None = None) -> str:
    r = subprocess.run(["git", "-c", "user.name=Thu", "-c", "user.email=thu@example.invalid", *tham_so], cwd=kho,
                       capture_output=True, text=True, encoding="utf-8", env=env, check=False)
    assert r.returncode == 0, f"git {' '.join(tham_so)}: {r.stderr}"
    return r.stdout.strip()


@pytest.fixture()
def cay(tmp_path: Path):
    """<tmp>/chay-cong.bat (tệp gọi từ mẫu), <tmp>/ma-nguon (kho Git có scripts/chay-cong.bat đã lưu),
    <tmp>/00-ban-giao/ma-nguon-git.bundle khớp HEAD."""
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    assert TEP_CONG.is_file(), f"không thấy tệp cổng {TEP_CONG}"
    assert TEP_GOI.is_file(), f"không thấy mẫu tệp gọi {TEP_GOI}"
    shutil.copy2(TEP_GOI, tmp_path / "chay-cong.bat")
    kho = tmp_path / "ma-nguon"
    (kho / "scripts").mkdir(parents=True)
    shutil.copy2(TEP_CONG, kho / "scripts" / "chay-cong.bat")
    (tmp_path / "00-ban-giao").mkdir()
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig-toan-may"), "GIT_CONFIG_NOSYSTEM": "1",
           "CHAY_CONG_CHI_KIEM_GIT": "1"}
    env.pop("GIT_DIR", None)
    git(kho, "init", "-q", "-b", "main", env=env)
    git(kho, "config", "core.autocrlf", "false", env=env)
    (kho / "tep.txt").write_bytes(b"ban da luu\n")
    (kho / ".gitignore").write_bytes(b".venv/\n")
    git(kho, "add", "-A", env=env)
    git(kho, "commit", "-q", "-m", "lan luu 1", env=env)
    tao_bundle(kho, env)
    return {"goc": tmp_path, "kho": kho, "env": env, "toan_may": tmp_path / "gitconfig-toan-may"}


def tao_bundle(kho: Path, env: dict) -> None:
    git(kho, "bundle", "create", str(kho.parent / "00-ban-giao" / "ma-nguon-git.bundle"), "HEAD", "main", env=env)


def chay(cay: dict, *tham_so: str, **them_env: str) -> subprocess.CompletedProcess:
    env = {**cay["env"], **them_env}
    return subprocess.run(["cmd", "/c", str(cay["goc"] / "chay-cong.bat"), "thu", *(tham_so or ("tu-dong", "2b"))],
                          cwd=cay["goc"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=600, check=False)


def khong_ghi_cau_hinh_toan_may(cay: dict) -> bool:
    p = cay["toan_may"]
    return not p.exists() or "safe" not in p.read_text(encoding="utf-8", errors="replace")


def dong_tep_cong() -> list[str]:
    return [d.strip() for d in TEP_CONG.read_bytes().decode("ascii").splitlines()]


# ------------------------------------------------------------------ nội dung tệp cổng

def test_tep_cong_khong_ghi_cau_hinh_git_toan_may_va_tra_ma_thoat():
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    goc = TEP_CONG.read_bytes()
    chu = goc.decode("ascii")  # tệp .bat chỉ dùng chữ không dấu
    assert "--global" not in chu, "tệp cổng không được ghi cấu hình Git toàn máy"
    assert goc.count(b"\n") == goc.count(b"\r\n") > 100, "tệp .bat phải xuống dòng kiểu Windows (CRLF) ở mọi dòng"
    dong = [d.strip() for d in chu.splitlines()]
    assert dong.count("git reset -q --hard FETCH_HEAD") == 1, "chỉ đặt cây theo bundle khi máy chưa có kho Git"
    dat_lai = dong.index("git reset -q --hard FETCH_HEAD")
    assert "if not defined KHO_MOI goto co_kho" in dong[:dat_lai], "đặt theo bundle chỉ ở nhánh máy chưa có kho Git"
    kiem_sach = next(i for i, d in enumerate(dong) if "git status --porcelain" in d)
    may_kiem = next(i for i, d in enumerate(dong) if d.startswith(DONG_MAY_KIEM))
    assert dat_lai < kiem_sach < may_kiem, "phải kiểm cây sạch trước khi chạy cổng"
    assert "merge-base" not in chu
    assert dong[may_kiem + 1] == 'set "MA_THOAT=%errorlevel%"', "phải giữ mã thoát của kiem_cong.py ngay sau khi chạy"
    assert dong[-1] == "exit /b %MA_THOAT%"


def test_tep_cong_chi_tai_chromium_khi_may_chua_co():
    dong = dong_tep_cong()
    tai = [i for i, d in enumerate(dong) if "playwright install chromium" in d]
    assert len(tai) == 1, "chỉ một chỗ tải Chromium"
    truoc = dong[:tai[0]]
    co_roi = next(i for i, d in enumerate(truoc) if d.startswith("if defined LEGAL_PORTAL_BROWSER if exist")
                  and d.endswith("goto co_trinh_duyet"))
    assert any(d == "call :tim_trinh_duyet" for d in truoc[:co_roi]), "phải dò trình duyệt đã có trước khi tải"
    assert dong.index(":co_trinh_duyet") > tai[0]


def test_tep_cong_bundle_chi_la_ban_sao_luu_sau_khi_phan_may_dat():
    dong = dong_tep_cong()
    may_kiem = next(i for i, d in enumerate(dong) if d.startswith(DONG_MAY_KIEM))
    tao = [i for i, d in enumerate(dong)
           if d.startswith('git bundle create "%GOC_DU_AN%00-ban-giao\\ma-nguon-git.bundle"')]
    assert len(tao) == 1 and tao[0] > may_kiem, "bundle tạo lại sau lượt cổng, không phải trước"
    giua = dong[may_kiem:tao[0]]
    assert "if defined NHANH goto sau_bundle" in giua and 'if not "%MA_THOAT%"=="0" goto sau_bundle' in giua
    assert any(d.startswith('.venv\\Scripts\\python scripts\\kiem_bundle.py "%GOC_DU_AN%00-ban-giao\\ma-nguon-git.bundle" --cay .')
               for d in dong[tao[0]:]), "bundle sao lưu phải được kiểm khớp cây"
    tao_dong = dong[tao[0]]
    assert "%REF_THEM%" in tao_dong, "bundle phải chứa cả nhánh Git đang chạy cổng"
    lay_nhanh = [d for d in dong[may_kiem:tao[0]] if "git rev-parse --abbrev-ref HEAD" in d and "NHANH_GIT" in d]
    assert len(lay_nhanh) == 1, "tên nhánh Git lấy từ HEAD của cây đang chạy cổng"
    assert any(d.startswith('.venv\\Scripts\\python scripts\\kiem_bundle.py') and '--nhanh "%NHANH_GIT%"' in d
               for d in dong[tao[0]:]), "kiểm bundle với nhánh đang chạy, không cố định main (lỗi cổng g3a 15/12/2026)"
    sinh = next(i for i, d in enumerate(dong) if "scripts\\sinh_tinh_trang.py" in d)
    assert sinh > may_kiem, "TINH-TRANG.md sinh lại sau lượt cổng"
    assert not any("build_all.py" in d for d in dong), "tệp cổng không dựng riêng trước máy kiểm (máy kiểm dựng ở C1)"


# ------------------------------------------------------------------ hành vi: không làm mất việc đang làm

def test_dot_bien_con_thay_doi_chua_luu_thi_dung_khong_dat_lai(cay):
    (cay["kho"] / "tep.txt").write_bytes(b"dang sua do, chua luu Git\n")
    r = chay(cay)
    assert (cay["kho"] / "tep.txt").read_bytes() == b"dang sua do, chua luu Git\n", "thay đổi chưa lưu bị đặt lại mất"
    assert r.returncode != 0, r.stdout[-800:]
    assert "[DUNG]" in r.stdout and "chua luu Git" in r.stdout and "tep.txt" in r.stdout, r.stdout[-800:]
    assert khong_ghi_cau_hinh_toan_may(cay)


def test_dot_bien_tep_moi_chua_dua_vao_git_thi_dung(cay):
    (cay["kho"] / "tep-moi.py").write_bytes(b"x = 1\n")
    r = chay(cay)
    assert r.returncode != 0 and "[DUNG]" in r.stdout and "tep-moi.py" in r.stdout, r.stdout[-800:]
    assert (cay["kho"] / "tep-moi.py").exists()


def test_cong_nhanh_chay_duoc_khi_con_thay_doi_chua_luu(cay):
    (cay["kho"] / "tep.txt").write_bytes(b"dang sua do\n")
    for tham_so in (("tu-dong", "2b", "nhanh"), ("nhanh", "2b", "tu-dong")):
        r = chay(cay, *tham_so)
        assert r.returncode == 0, r.stdout[-800:]
        assert "[DUNG]" not in r.stdout and "[CHU Y]" in r.stdout and "CONG NHANH GD2b" in r.stdout, r.stdout[-800:]
        assert (cay["kho"] / "tep.txt").read_bytes() == b"dang sua do\n"


def test_cay_sach_va_khop_bundle_thi_dat_lai_va_thoat_0(cay):
    dau = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    r = chay(cay)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    assert "[DUNG]" not in r.stdout and "[LOI]" not in r.stdout
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == dau
    assert git(cay["kho"], "status", "--porcelain", env=cay["env"]) == ""
    assert khong_ghi_cau_hinh_toan_may(cay), "tệp cổng đã ghi safe.directory vào cấu hình Git toàn máy"
    assert not (cay["kho"] / ".venv").exists(), "CHAY_CONG_CHI_KIEM_GIT phải dừng trước bước tạo môi trường"


def test_da_luu_git_chua_tao_lai_bundle_van_chay_va_cay_giu_nguyen(cay):
    (cay["kho"] / "tep.txt").write_bytes(b"lan luu 2\n")
    git(cay["kho"], "commit", "-q", "-am", "lan luu 2", env=cay["env"])
    dau = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    r = chay(cay)
    assert r.returncode == 0 and "[DUNG]" not in r.stdout, r.stdout[-800:]
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == dau, "cây không được đặt lại theo bundle cũ"
    assert (cay["kho"] / "tep.txt").read_bytes() == b"lan luu 2\n"


def test_dot_bien_bundle_moi_hon_cay_thi_cay_van_giu_nguyen(cay):
    cu = git(cay["kho"], "rev-parse", "HEAD", env=cay["env"])
    (cay["kho"] / "tep.txt").write_bytes(b"lan luu 2\n")
    git(cay["kho"], "commit", "-q", "-am", "lan luu 2", env=cay["env"])
    tao_bundle(cay["kho"], cay["env"])
    git(cay["kho"], "reset", "-q", "--hard", cu, env=cay["env"])  # cây ở bản cũ hơn bundle, không có gì chưa lưu
    r = chay(cay)
    assert r.returncode == 0, r.stdout[-800:]
    assert git(cay["kho"], "rev-parse", "HEAD", env=cay["env"]) == cu, "cổng chạy trên cây, không đặt theo bundle"
    assert (cay["kho"] / "tep.txt").read_bytes() == b"ban da luu\n"


def test_co_kho_git_thi_khong_can_bundle(cay):
    shutil.move(str(cay["goc"] / "00-ban-giao" / "ma-nguon-git.bundle"), str(cay["goc"] / "cat-di.bundle"))
    r = chay(cay)
    assert r.returncode == 0 and "[LOI]" not in r.stdout, r.stdout[-600:]
    assert (cay["kho"] / "tep.txt").read_bytes() == b"ban da luu\n"


def test_thu_muc_chua_co_kho_git_thi_lay_tu_bundle(cay):
    moi = cay["goc"] / "may-khac"
    (moi / "ma-nguon").mkdir(parents=True)
    shutil.copy2(cay["goc"] / "chay-cong.bat", moi / "chay-cong.bat")
    shutil.copytree(cay["goc"] / "00-ban-giao", moi / "00-ban-giao")
    r = chay({**cay, "goc": moi})
    assert r.returncode == 0, r.stdout[-800:]
    assert (moi / "ma-nguon" / "tep.txt").read_bytes() == b"ban da luu\n"


def test_dot_bien_may_moi_khong_co_bundle_thi_bao_loi(cay):
    moi = cay["goc"] / "may-trong"
    (moi / "ma-nguon").mkdir(parents=True)
    (moi / "00-ban-giao").mkdir()
    shutil.copy2(cay["goc"] / "chay-cong.bat", moi / "chay-cong.bat")
    r = chay({**cay, "goc": moi})
    assert r.returncode != 0 and "[LOI]" in r.stdout and "bundle" in r.stdout, r.stdout[-600:]


# ------------------------------------------------------------------ đợi máy rảnh (09/12/2026, lỗi lặp n3e, b8n2d)

DONG_CHO_MAY = ".venv\\Scripts\\python scripts\\cho_may_ranh.py"


def test_tep_cong_doi_may_ranh_truoc_may_kiem_va_sau_buoc_git():
    dong = dong_tep_cong()
    cho = [i for i, d in enumerate(dong) if d.startswith(DONG_CHO_MAY)]
    assert len(cho) == 1, "tệp cổng phải gọi cho_may_ranh.py đúng một lần"
    may_kiem = next(i for i, d in enumerate(dong) if d.startswith(DONG_MAY_KIEM))
    nhay_git = dong.index("if defined CHAY_CONG_CHI_KIEM_GIT goto chi_kiem_git")
    assert nhay_git < cho[0] < may_kiem, "đợi máy rảnh sau bước Git (kiểm thử tệp cổng không phải đợi), trước máy kiểm"
    assert dong[cho[0] + 1] == "if errorlevel 4 goto loi_may_ban"
    assert dong[cho[0] + 2] == "if errorlevel 1 goto loi_cho_may"
    nhan = dong.index(":loi_may_ban")
    assert 'set "MA_THOAT=4"' in dong[nhan:nhan + 5] and "goto het" in dong[nhan:nhan + 5]
    assert "--nguong" not in dong[cho[0]] and "--cpu" not in dong[cho[0]], "không truyền tham số hạ ngưỡng"


def _doan_cho_may(dong: list[str]) -> tuple[list[str], list[str]]:
    """Trích đúng các dòng của tệp cổng: lời gọi đợi máy + hai dòng errorlevel; hai nhãn xử lý."""
    i = next(i for i, d in enumerate(dong) if d.startswith(DONG_CHO_MAY))
    goi = [dong[i]]
    while dong[i + len(goi)].startswith("if errorlevel"):
        goi.append(dong[i + len(goi)])
    j = dong.index(":loi_may_ban")
    k = dong.index(":loi_cho_may")
    nhan = dong[j:k] + dong[k:dong.index("goto het", k) + 1]
    return goi, nhan


@pytest.mark.parametrize("ma_gia, ma_thoat, chu, chay_cong", [
    (0, 0, "", True),
    (4, 4, "[DUNG] May ban", False),
    (1, 2, "[LOI] Khong kiem duoc tai may", False),
])
def test_dot_bien_tep_cong_may_ban_thi_dung_ma_4_khong_chay_cong(tmp_path: Path, ma_gia, ma_thoat, chu, chay_cong):
    """Chạy thật các dòng đợi máy của tệp cổng với một cho_may_ranh.py giả trả mã cho trước."""
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    venv = ROOT / ".venv" if (ROOT / ".venv" / "pyvenv.cfg").is_file() else Path(sys.executable).parent.parent
    (tmp_path / ".venv" / "Scripts").mkdir(parents=True)
    shutil.copy2(venv / "pyvenv.cfg", tmp_path / ".venv" / "pyvenv.cfg")
    shutil.copy2(venv / "Scripts" / "python.exe", tmp_path / ".venv" / "Scripts" / "python.exe")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "cho_may_ranh.py").write_bytes(b"import os, sys\nsys.exit(int(os.environ['MA_GIA']))\n")
    goi, nhan = _doan_cho_may(dong_tep_cong())
    bat = ["@echo off", 'set "MA_THOAT=2"', 'set "DOT=thu"', *goi, "echo DANG CHAY CONG", 'set "MA_THOAT=0"',
           "goto het", *nhan, ":het", "exit /b %MA_THOAT%"]
    (tmp_path / "thu.bat").write_bytes(("\r\n".join(bat) + "\r\n").encode("ascii"))
    r = subprocess.run(["cmd", "/c", str(tmp_path / "thu.bat")], cwd=tmp_path, env={**os.environ, "MA_GIA": str(ma_gia)},
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    assert r.returncode == ma_thoat, r.stdout + r.stderr
    assert ("DANG CHAY CONG" in r.stdout) == chay_cong, r.stdout
    assert chu in r.stdout, r.stdout


# ------------------------------------------------------------------ tệp gọi mỏng và bản chính trong mã nguồn

def test_mau_tep_goi_ascii_crlf_khong_ghi_cau_hinh_toan_may():
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    goc = TEP_GOI.read_bytes()
    chu = goc.decode("ascii")
    assert "--global" not in chu, "tệp gọi không được ghi cấu hình Git toàn máy"
    assert goc.count(b"\n") == goc.count(b"\r\n") > 5, "tệp gọi .bat phải xuống dòng kiểu Windows (CRLF) ở mọi dòng"
    dong = [d.strip() for d in chu.splitlines()]
    assert "setlocal" in dong, "tệp gọi phải có setlocal để không rò rỉ biến môi trường ra cửa sổ cmd"
    assert dong.index("setlocal") < dong.index('set "GOC_DU_AN=%~dp0"')
    assert 'set "GOC_DU_AN=%~dp0"' in dong
    goi = dong.index('call "%GOC_DU_AN%ma-nguon\\scripts\\chay-cong.bat" %*')
    assert dong[goi + 1] == "exit /b %errorlevel%", "tệp gọi phải trả ngay mã thoát của bản chính"


@pytest.mark.parametrize("ma_thoat", [0, 1, 2, 3, 4, 7])
def test_tep_goi_tra_dung_ma_thoat_va_truyen_goc_du_an(tmp_path: Path, ma_thoat: int):
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    shutil.copy2(TEP_GOI, tmp_path / "chay-cong.bat")
    ban_chinh = tmp_path / "ma-nguon" / "scripts" / "chay-cong.bat"
    ban_chinh.parent.mkdir(parents=True)
    ban_chinh.write_bytes(
        f"@echo off\r\necho GOC=%GOC_DU_AN%\r\necho THAM=%*\r\nexit /b {ma_thoat}\r\n".encode("ascii")
    )
    r = subprocess.run(["cmd", "/c", str(tmp_path / "chay-cong.bat"), "dot-thu", "tu-dong", "2b", "nhanh"],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120, check=False)
    assert r.returncode == ma_thoat, r.stdout + r.stderr
    assert f"GOC={tmp_path}\\" in r.stdout, r.stdout
    assert "THAM=dot-thu tu-dong 2b nhanh" in r.stdout, r.stdout


@pytest.mark.parametrize("ma_loi", [1, 2, 3, 4])
def test_dot_bien_ban_chinh_tra_ma_khac_0_thi_tep_goi_khong_duoc_nuot_ma_thoat(tmp_path: Path, ma_loi: int):
    """Ca cố ý sai: bản chính trả mã khác 0 thì tệp gọi cũng phải trả khác 0 (và đúng mã đó); trượt nếu tệp gọi nuốt mã thoát."""
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    shutil.copy2(TEP_GOI, tmp_path / "chay-cong.bat")
    ban_chinh = tmp_path / "ma-nguon" / "scripts" / "chay-cong.bat"
    ban_chinh.parent.mkdir(parents=True)
    ban_chinh.write_bytes(f"@echo off\r\nexit /b {ma_loi}\r\n".encode("ascii"))
    r = subprocess.run(["cmd", "/c", str(tmp_path / "chay-cong.bat"), "thu", "tu-dong", "2b"],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120, check=False)
    assert r.returncode != 0, f"tệp gọi đã nuốt mã thoát {ma_loi} thành 0"
    assert r.returncode == ma_loi, f"đợi mã thoát {ma_loi}, nhận {r.returncode}"


def test_ban_chinh_tu_tinh_goc_du_an_khi_chua_dat_bien(cay):
    env = {**cay["env"]}
    env.pop("GOC_DU_AN", None)
    r = subprocess.run(["cmd", "/c", str(cay["kho"] / "scripts" / "chay-cong.bat"), "thu", "tu-dong", "2b"],
                       cwd=cay["kho"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, check=False)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    assert "[DUNG]" not in r.stdout and "[LOI]" not in r.stdout
    assert (cay["goc"] / "tam-cong").is_dir()

    # Cũng nhận GOC_DU_AN không có dấu gạch chéo cuối
    r2 = subprocess.run(["cmd", "/c", str(cay["kho"] / "scripts" / "chay-cong.bat"), "thu", "tu-dong", "2b"],
                        cwd=cay["kho"], env={**env, "GOC_DU_AN": str(cay["goc"])},
                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, check=False)
    assert r2.returncode == 0, r2.stdout[-800:] + r2.stderr[-400:]
    assert "[DUNG]" not in r2.stdout and "[LOI]" not in r2.stdout


def test_dot_bien_may_da_co_kho_git_nhung_thieu_ban_chinh_khong_dat_lai_cay(cay):
    """Nếu ma-nguon đã có kho Git nhưng thiếu scripts/chay-cong.bat, tệp gọi phải báo lỗi chứ không được reset từ bundle."""
    (cay["kho"] / "scripts" / "chay-cong.bat").unlink()
    (cay["kho"] / "tep.txt").write_bytes(b"dang sua do, khong duoc mat\n")
    r = chay(cay)
    assert r.returncode != 0 and "[LOI]" in r.stdout, r.stdout[-600:]
    assert (cay["kho"] / "tep.txt").read_bytes() == b"dang sua do, khong duoc mat\n"
    assert khong_ghi_cau_hinh_toan_may(cay)


def test_dot_bien_tep_goi_khong_ro_ri_bien_goc_du_an_ra_cua_so_cmd(tmp_path: Path):
    """Chạy tệp gọi trong cmd /c rồi in GOC_DU_AN trong cùng cửa sổ: biến không được còn lại (trượt nếu bỏ setlocal)."""
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    shutil.copy2(TEP_GOI, tmp_path / "chay-cong.bat")
    ban_chinh = tmp_path / "ma-nguon" / "scripts" / "chay-cong.bat"
    ban_chinh.parent.mkdir(parents=True)
    ban_chinh.write_bytes(b"@echo off\r\necho TRONG=[%GOC_DU_AN%]\r\nexit /b 3\r\n")
    cua_so = tmp_path / "cua_so.bat"
    cua_so.write_bytes(
        b"@echo off\r\n"
        b'call "%~dp0chay-cong.bat" thu tu-dong 2b\r\n'
        b'set "MA=%errorlevel%"\r\n'
        b"if defined GOC_DU_AN (echo SAU=CON:%GOC_DU_AN%) else (echo SAU=TRONG)\r\n"
        b"echo MA=%MA%\r\n"
        b"exit /b %MA%\r\n"
    )
    env = {**os.environ}
    env.pop("GOC_DU_AN", None)
    r = subprocess.run(["cmd", "/c", str(cua_so)], cwd=tmp_path, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, check=False)
    assert r.returncode == 3, r.stdout + r.stderr
    assert f"TRONG=[{tmp_path}\\]" in r.stdout, r.stdout + r.stderr
    assert "MA=3" in r.stdout, r.stdout + r.stderr
    assert "SAU=TRONG" in r.stdout, f"GOC_DU_AN bị rò rỉ ra cửa sổ cmd: {r.stdout!r}"


# ------------------------------------------------------------------ hành vi: bundle sao lưu theo nhánh đang chạy cổng

def doan_tao_bundle() -> list[str]:
    """Đoạn thật của tệp cổng: từ chỗ lấy tên nhánh tới lệnh tạo bundle (không chép tay)."""
    dong = TEP_CONG.read_bytes().decode("ascii").split("\r\n")
    dau = dong.index('set "NHANH_GIT=main"')
    cuoi = next(i for i, d in enumerate(dong) if d.startswith('git bundle create "%GOC_DU_AN%00-ban-giao'))
    return dong[dau:cuoi + 1]


def chay_doan_tao_bundle(tmp_path: Path, kho: Path) -> tuple[subprocess.CompletedProcess, set[str]]:
    (tmp_path / "00-ban-giao").mkdir(exist_ok=True)
    bat = tmp_path / "doan.bat"
    noi_dung = ["@echo off", f'set "GOC_DU_AN={tmp_path}\\"', *doan_tao_bundle(),
                "if errorlevel 1 exit /b 3", "set NHANH_GIT", "exit /b 0"]
    bat.write_bytes(("\r\n".join(noi_dung) + "\r\n").encode("ascii"))
    r = subprocess.run(["cmd", "/c", str(bat)], cwd=kho, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, check=False)
    dau = set()
    if r.returncode == 0:
        ds = git(kho, "bundle", "list-heads", str(tmp_path / "00-ban-giao" / "ma-nguon-git.bundle"))
        dau = {d.split(" ", 1)[1] for d in ds.splitlines() if " " in d}
    return r, dau


@pytest.mark.parametrize("ten_nhanh", ["dieu-phoi/thu", "nhanh&thu", "p%t%q"])
def test_doan_tao_bundle_chua_nhanh_dang_chay_ke_ca_ky_tu_dac_biet_cmd(tmp_path, ten_nhanh):
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    kho = tmp_path / "kho"
    kho.mkdir()
    git(kho, "init", "-q", "-b", "main")
    git(kho, "commit", "-q", "--allow-empty", "-m", "mot")
    git(kho, "checkout", "-q", "-b", ten_nhanh)
    r, dau = chay_doan_tao_bundle(tmp_path, kho)
    assert r.returncode == 0, r.stdout + r.stderr
    assert dau == {"HEAD", "refs/heads/main", f"refs/heads/{ten_nhanh}"}, dau
    assert f"NHANH_GIT={ten_nhanh}" in r.stdout


@pytest.mark.parametrize("tach_roi", [False, True])
def test_doan_tao_bundle_tren_main_hoac_head_tach_roi_chi_co_head_main(tmp_path, tach_roi):
    assert os.name == "nt", "tệp cổng là .bat — kiểm thử này chạy trên Windows"
    kho = tmp_path / "kho"
    kho.mkdir()
    git(kho, "init", "-q", "-b", "main")
    git(kho, "commit", "-q", "--allow-empty", "-m", "mot")
    if tach_roi:
        git(kho, "checkout", "-q", "--detach")
    r, dau = chay_doan_tao_bundle(tmp_path, kho)
    assert r.returncode == 0, r.stdout + r.stderr
    assert dau == {"HEAD", "refs/heads/main"}, dau
    assert "NHANH_GIT=main" in r.stdout
    assert ("[CHU Y] HEAD tach roi" in r.stdout) == tach_roi, "HEAD tách rời phải được báo rõ (Duet PR #4 vòng 1)"


def test_tao_hoac_kiem_bundle_hong_thi_ma_thoat_3():
    dong = dong_tep_cong()
    nhan = dong.index(":loi_tao_bundle")
    sau = dong[nhan:]
    dat = next(i for i, d in enumerate(sau) if d.startswith("set "))
    assert sau[dat] == 'set "MA_THOAT=3"', "lỗi tạo hoặc kiểm bundle sao lưu phải trả mã 3"
    tao = next(i for i, d in enumerate(dong) if d.startswith('git bundle create "%GOC_DU_AN%00-ban-giao'))
    assert dong[tao + 1] == "if errorlevel 1 goto loi_tao_bundle"
    kiem = next(i for i, d in enumerate(dong) if d.startswith(".venv\\Scripts\\python scripts\\kiem_bundle.py"))
    assert dong[kiem + 1] == "if errorlevel 1 goto loi_tao_bundle"
