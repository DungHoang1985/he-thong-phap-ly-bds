"""tests/test_can_cu_ngay.py
Dòng «Căn cứ» kiểu cũ ghi ngày thông qua thay số hiệu («Căn cứ Luật Đất đai ngày 29 tháng 11 năm 2013»; NĐ 35/2022,
nạp 27/11/2026 sau PĐX-2026-077). QUY-TAC mục 1: tên văn bản không số hiệu theo dòng Căn cứ trước. Máy chọn bản cùng
chuỗi thay thế, đúng tên, có ngày ban hành bằng ngày ghi ở Căn cứ; không có trong danh mục → UNRESOLVED
ban_cu_ngoai_danh_muc. Chỉ nhận tên đứng đầu một mục Căn cứ (ngày trong «Luật sửa đổi … của Luật A, Luật B và Luật C
ngày …» là của luật sửa đổi). Phản biện độc lập 27/11/2026: lọc tên chặn văn bản «anh em» cùng ngày khác tên.
"""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.citation_engine import CitationEngine, LY_DO_BAN_CU_NGOAI_DANH_MUC, LY_DO_CAN_CU_NHIEU_BAN


@pytest.fixture(scope="module")
def e():
    return CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations",
                          ngay_tra="2026-11-27")


def test_can_cu_ghi_ngay_ban_cu_ngoai_danh_muc(e):
    # Luật Đất đai 2013, Luật Xây dựng 2014 không có trong danh mục: không trỏ bản 2024, 2025
    assert e.chon_ban_theo_nguon("Luật Đất đai", "ND35-2022-CP", "L31-2024-QH15", "CORPUS") == \
        (None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC)
    assert e.chon_ban_theo_nguon("Luật Xây dựng", "ND35-2022-CP", "L135-2025-QH15", "CORPUS") == \
        (None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC)


def test_can_cu_ghi_ngay_chon_ban_dung_ngay(e):
    # «Căn cứ Luật Đầu tư ngày 17 tháng 6 năm 2020» → 61/2020 dù ngày tra 2026 Luật 143/2025 đang có hiệu lực
    assert e.chon_ban_theo_nguon("Luật Đầu tư", "ND35-2022-CP", "L143-2025-QH15", "CORPUS")[0] == "L61-2020-QH14"
    assert e.chon_ban_theo_nguon("Luật Đầu tư", "ND168-2025-CP", "L143-2025-QH15", "CORPUS")[0] == "L61-2020-QH14"
    # tên dài không bị tên ngắn nuốt: «Luật Đầu tư công ngày 13 tháng 6 năm 2019» → 39/2019
    assert e.chon_ban_theo_nguon("Luật Đầu tư công", "ND35-2022-CP", "L58-2024-QH15", "CORPUS")[0] == "L39-2019-QH14"


def test_ten_trong_ten_luat_sua_doi_khong_lay_ngay_cua_luat_sua_doi(e):
    # NĐ 168/2025: «Luật sửa đổi … của Luật Quy hoạch, Luật Đầu tư, … và Luật Đấu thầu ngày 29 tháng 11 năm 2024»
    assert "Luật Đấu thầu ngày 29 tháng 11 năm 2024" in e.can_cu["ND168-2025-CP"]
    assert e.chon_ban_theo_nguon("Luật Đấu thầu", "ND168-2025-CP", "L22-2023-QH15", "EXTERNAL")[0] == "L22-2023-QH15"


def test_loc_ten_chan_van_ban_anh_em_cung_ngay(e, monkeypatch):
    # Luật Doanh nghiệp 59/2020 cùng ngày 17/6/2020 với Luật Đầu tư 61/2020: kéo vào chuỗi vẫn chọn đúng tên
    monkeypatch.setattr(e, "_chuoi_thay_the", lambda _ma: {"L61-2020-QH14", "L59-2020-QH14", "L143-2025-QH15"})
    assert e.chon_ban_theo_nguon("Luật Đầu tư", "ND35-2022-CP", "L143-2025-QH15", "CORPUS")[0] == "L61-2020-QH14"


def test_dot_bien_bo_loc_ten_bi_bat(e, monkeypatch):
    monkeypatch.setattr(e, "_chuoi_thay_the", lambda _ma: {"L61-2020-QH14", "L59-2020-QH14", "L143-2025-QH15"})
    monkeypatch.setattr(e, "_dung_ten", lambda _ma, _ten: True)
    assert e.chon_ban_theo_nguon("Luật Đầu tư", "ND35-2022-CP", "L143-2025-QH15", "CORPUS") == \
        (None, "AMBIGUOUS", LY_DO_CAN_CU_NHIEU_BAN)


def test_dot_bien_bo_dong_can_cu_bi_bat(e, monkeypatch):
    # không đọc dòng Căn cứ → về đường «bản có hiệu lực tại ngày tra»: Luật Đất đai trỏ 31/2024 (sai)
    monkeypatch.setattr(e, "can_cu", {})
    assert e.chon_ban_theo_nguon("Luật Đất đai", "ND35-2022-CP", "L31-2024-QH15", "CORPUS")[0] == "L31-2024-QH15"
