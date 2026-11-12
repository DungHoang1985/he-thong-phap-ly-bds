"""tests/conftest.py — gắn dấu `trinh_duyet` cho mọi ca của nhóm kiểm thử mở trình duyệt thật (K2, 12/11/2026).

Nhóm do `scripts/nhom_trinh_duyet.py` dò bằng máy (tệp nhập browser_helper, cdp_eval hoặc playwright, kể cả gián
tiếp), không ghi tay. Máy kiểm cổng chạy cả bộ 1 lần rồi `-m trinh_duyet` thêm 2 lần (QUY-TAC C6, E-K2-01);
cổng nhanh chạy `-m "not trinh_duyet"`.
"""

from __future__ import annotations

import sys
from pathlib import Path

_THU_MUC = Path(__file__).resolve().parent
sys.path.insert(0, str(_THU_MUC.parent / "scripts"))

import nhom_trinh_duyet

_NHOM = set(nhom_trinh_duyet.cac_tep_trinh_duyet(_THU_MUC))


def pytest_configure(config):
    config.addinivalue_line("markers", f"{nhom_trinh_duyet.DAU_PYTEST}: kiểm thử mở trình duyệt thật (dò bằng máy)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if Path(str(item.fspath)).name in _NHOM:
            item.add_marker(nhom_trinh_duyet.DAU_PYTEST)
