"""tests/test_nhom_trinh_duyet.py — nhóm kiểm thử mở trình duyệt nhận bằng máy (scripts/nhom_trinh_duyet.py, K2).

C6 mới (E-K2-01): cả bộ 1 lần, nhóm trình duyệt 3 lần. Nếu nhóm nhận thiếu một tệp, tệp đó chỉ chạy 1 lần — nên
mỗi cách lọt có ca đột biến: nhập trực tiếp, nhập qua mô-đun phụ, nhập playwright, chữ "browser_helper" chỉ nằm
trong chú thích (không được tính), và đối chiếu chéo bằng cách dò chữ trên bộ kiểm thử thật.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import nhom_trinh_duyet as ntd


def _tep(thu_muc: Path, ten: str, noi_dung: str) -> None:
    (thu_muc / ten).write_text(noi_dung, encoding="utf-8")


def test_dot_bien_nhap_truc_tiep_gian_tiep_va_playwright(tmp_path):
    _tep(tmp_path, "browser_helper.py", "import subprocess\n")
    _tep(tmp_path, "cau_noi.py", "from browser_helper import x\n")
    _tep(tmp_path, "test_a.py", "import browser_helper\n")
    _tep(tmp_path, "test_b.py", "import cau_noi\n")
    _tep(tmp_path, "test_c.py", "from playwright.sync_api import sync_playwright\n")
    _tep(tmp_path, "test_d.py", "import json\n# browser_helper chỉ nhắc trong chú thích\nX = 'cdp_eval'\n")
    _tep(tmp_path, "test_e.py", "def f():\n    import cdp_eval\n")
    assert ntd.cac_tep_trinh_duyet(tmp_path) == ["test_a.py", "test_b.py", "test_c.py", "test_e.py"]


def test_dot_bien_vong_nhap_lan_nhau_van_dung(tmp_path):
    _tep(tmp_path, "phu_1.py", "import phu_2\n")
    _tep(tmp_path, "phu_2.py", "import phu_1\nimport playwright\n")
    _tep(tmp_path, "test_x.py", "import phu_1\n")
    _tep(tmp_path, "test_y.py", "import phu_9\n")
    assert ntd.cac_tep_trinh_duyet(tmp_path) == ["test_x.py"]


def test_nhom_that_khop_doi_chieu_bang_do_chu():
    """Đối chiếu chéo bằng cách khác (dò chữ): mọi tệp kiểm thử có chữ của mô-đun trình duyệt đều trong nhóm; mọi
    tệp trong nhóm có ít nhất một dòng nhập mô-đun trình duyệt hoặc mô-đun phụ của nhóm."""
    nhom = set(ntd.cac_tep_trinh_duyet(ROOT / "tests"))
    assert {"test_live_cdp_m7.py", "test_live_cdp_m8.py", "test_browser_helper_du_phong.py"} <= nhom
    mau = re.compile(r"^\s*(?:import|from)\s+(?:browser_helper|cdp_eval|playwright)\b", re.M)
    co_chu = {p.name for p in (ROOT / "tests").glob("test_*.py") if mau.search(p.read_text(encoding="utf-8"))}
    assert co_chu == nhom


def test_pytest_gan_dau_trinh_duyet_dung_nhom():
    r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider", "--collect-only",
                        "-m", ntd.DAU_PYTEST], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
    tep = {d.split("::")[0].split("/")[-1] for d in r.stdout.splitlines() if "::" in d}
    assert tep == set(ntd.cac_tep_trinh_duyet(ROOT / "tests"))


def test_dong_lenh_in_nhom():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "nhom_trinh_duyet.py")], capture_output=True,
                       text=True, encoding="utf-8")
    assert r.returncode == 0
    assert r.stdout.split() == ntd.cac_tep_trinh_duyet(ROOT / "tests")
