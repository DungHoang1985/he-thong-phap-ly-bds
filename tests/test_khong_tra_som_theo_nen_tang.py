"""tests/test_khong_tra_som_theo_nen_tang.py — phép kiểm tĩnh: ca kiểm thử không được «return» trống sau điều kiện
nền tảng (os.name, sys.platform, platform.system()).

Lỗi gốc (PR #19, Codex xác nhận hẹp và Thủy Còi, 17/12/2026, gặp hai lần): ca chỉ chạy trên Windows viết
`if os.name != "nt": return` nên trên nền khác pytest tính ĐẠT dù không kiểm gì. Cách đúng: khai báo ca trong khối
`if os.name == "nt":` (nơi khác không thu thập). Không dùng skipif (sàn C11).
"""

from __future__ import annotations

import ast
from pathlib import Path

TESTS = Path(__file__).resolve().parent
TU_NEN_TANG = ("os.name", "sys.platform", "platform.system")


def _la_dieu_kien_nen_tang(nut: ast.expr) -> bool:
    return any(t in ast.unparse(nut) for t in TU_NEN_TANG)


def tra_som_theo_nen_tang(nguon: str, ten_tep: str = "<mã>") -> list[str]:
    """Các ca test_* có `if <điều kiện nền tảng>: return` (return trống) ở bất kỳ đâu trong thân."""
    loi: list[str] = []
    for ham in ast.walk(ast.parse(nguon)):
        if not isinstance(ham, (ast.FunctionDef, ast.AsyncFunctionDef)) or not ham.name.startswith("test_"):
            continue
        for nut in ast.walk(ham):
            if isinstance(nut, ast.If) and _la_dieu_kien_nen_tang(nut.test):
                if any(isinstance(c, ast.Return) and c.value is None for c in nut.body + nut.orelse):
                    loi.append(f"{ten_tep}:{nut.lineno} {ham.name}")
    return loi


def test_khong_ca_nao_tra_som_theo_nen_tang():
    loi = []
    for p in sorted(TESTS.glob("test_*.py")):
        loi += tra_som_theo_nen_tang(p.read_text(encoding="utf-8"), p.name)
    assert loi == [], "ca kiểm thử return sớm theo nền tảng (đạt giả nơi khác) — khai báo trong khối if: " + str(loi)


def test_dot_bien_return_som_bi_bat():
    """Ca cố ý sai: đoạn mã có return sớm theo os.name, sys.platform phải bị bắt."""
    ma = (
        "import os, sys\n"
        "def test_a():\n"
        "    if os.name != 'nt':\n"
        "        return  # chỉ Windows\n"
        "    assert 1\n"
        "def test_b():\n"
        "    '''tài liệu'''\n"
        "    if sys.platform.startswith('linux'):\n"
        "        return\n"
    )
    assert tra_som_theo_nen_tang(ma) == ["<mã>:3 test_a", "<mã>:8 test_b"]


def test_khai_bao_trong_khoi_if_khong_bi_bat():
    ma = (
        "import os\n"
        "if os.name == 'nt':\n"
        "    def test_a():\n"
        "        assert 1\n"
        "def test_b():\n"
        "    if os.name == 'nt':\n"
        "        assert 1\n"
        "    return_value = 2\n"
        "def _phu():\n"
        "    if os.name != 'nt':\n"
        "        return\n"
    )
    assert tra_som_theo_nen_tang(ma) == []
