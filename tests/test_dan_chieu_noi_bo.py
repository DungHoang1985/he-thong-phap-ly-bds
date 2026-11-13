"""Dẫn chiếu nội bộ: "điểm a khoản này", dãy điểm trước khoản, và điều sửa đổi văn bản khác.

Không phải ca vàng: câu chép từ văn bản, đáp án kiểm cách xử lý của quy tắc (QUY-TAC mục 1.5).
"""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.citation_engine import CitationEngine, LY_DO_DIEU_SUA_DOI

DOCS_DIR = PROJECT_ROOT / "data" / "documents"
CONFIG_DIR = PROJECT_ROOT / "data" / "config"
CITATIONS_DIR = PROJECT_ROOT / "data" / "citations"


@pytest.fixture(scope="module")
def engine():
    return CitationEngine(DOCS_DIR, CONFIG_DIR, CITATIONS_DIR)


def _dan_chieu(engine, text, node):
    doc = node.split("::")[0]
    return [engine.resolve_and_validate(m, doc) for m in engine.detect_and_normalize(text, node, 0)]


def _mot(engine, text, node, cum):
    ket_qua = [c for c in _dan_chieu(engine, text, node) if c["text"] == cum]
    assert len(ket_qua) == 1, [c["text"] for c in _dan_chieu(engine, text, node)]
    return ket_qua[0]


class TestDiemKhoanNay:
    def test_diem_a_khoan_nay_la_mot_dan_chieu_toi_diem_cung_khoan(self, engine):
        c = _mot(
            engine,
            "b) Có tổ chức kinh tế quy định tại điểm a khoản này nắm giữ trên 50% vốn điều lệ;",
            "L143-2025-QH15::D20::K1::P-b",
            "điểm a khoản này",
        )
        assert c["status"] == "VALIDATED"
        assert c["targets"] == ["L143-2025-QH15::D20::K1::P-a"]

    def test_khong_con_cum_khoan_nay_tach_rieng(self, engine):
        ds = _dan_chieu(
            engine,
            "b) Có tổ chức kinh tế quy định tại điểm a khoản này nắm giữ trên 50% vốn điều lệ;",
            "L143-2025-QH15::D20::K1::P-b",
        )
        assert [c["text"] for c in ds] == ["điểm a khoản này"]

    def test_diem_a_cua_khoan_nay(self, engine):
        c = _mot(engine, "theo điểm a của khoản này;", "L143-2025-QH15::D20::K1::P-b", "điểm a của khoản này")
        assert c["targets"] == ["L143-2025-QH15::D20::K1::P-a"]

    def test_nhieu_diem_mot_cum(self, engine):
        muc = engine.parse_items("các điểm a, b và c khoản này")
        assert muc == [{"clause": "this_clause", "point": p} for p in ("a", "b", "c")]

    def test_diem_rieng_truoc_diem_khoan_nay(self, engine):
        muc = engine.parse_items("điểm a và điểm b khoản này")
        assert muc == [{"clause": "this_clause", "point": p} for p in ("a", "b")]

    def test_khoan_nay_dung_mot_minh_van_khong_lien_ket(self, engine):
        c = _mot(engine, "trường hợp quy định tại khoản này;", "L143-2025-QH15::D20::K1", "khoản này")
        assert (c["status"], c["reason"], c["targets"]) == ("NOT_A_CITATION", "self_reference", [])

    def test_diem_khong_co_that_khong_tao_lien_ket(self, engine):
        c = _mot(engine, "theo điểm z khoản này;", "L143-2025-QH15::D20::K1::P-b", "điểm z khoản này")
        assert (c["status"], c["targets"]) == ("AMBIGUOUS", [])


class TestDayDiemTruocKhoan:
    def test_hai_diem_cung_khoan_dieu_nay(self, engine):
        c = _mot(
            engine,
            "theo quy định tại điểm a và điểm b khoản 1 Điều này được thực hiện sau khi chấp thuận",
            "L143-2025-QH15::D23::K2",
            "điểm a và điểm b khoản 1 Điều này",
        )
        assert c["status"] == "VALIDATED"
        assert c["targets"] == ["L143-2025-QH15::D23::K1::P-a", "L143-2025-QH15::D23::K1::P-b"]

    def test_diem_doi_voi_khoan_co_dieu_ten_so_giu_nguyen(self, engine):
        muc = engine.parse_items("điểm a, điểm b khoản 2 Điều 17")
        assert muc == [{"article": "17", "clause": "2", "point": p} for p in ("a", "b")]

    def test_diem_doi_voi_khoan_khong_co_dieu(self, engine):
        muc = engine.parse_items("điểm a và điểm b khoản 2")
        assert muc == [{"clause": "2", "point": p} for p in ("a", "b")]


class TestDieuSuaDoiVanBanKhac:
    NODE = "L146-2025-QH15::D1::K4"

    @pytest.mark.parametrize("cau, cum, node", [
        ("Đối tượng quy định tại khoản 1 Điều này không phải thực hiện", "khoản 1 Điều này", NODE),
        ("thuộc trường hợp quy định tại khoản 3 Điều 15 của Luật này;", "khoản 3 Điều 15 của Luật này",
         "L146-2025-QH15::D1::K2"),
        ("Sửa đổi, bổ sung khoản 37 Điều 3 như sau:", "khoản 37 Điều 3", "L146-2025-QH15::D1::K1"),
        ("theo điểm a khoản này;", "điểm a khoản này", NODE),
    ])
    def test_dan_chieu_noi_bo_khong_tro_ve_luat_sua(self, engine, cau, cum, node):
        c = _mot(engine, cau, node, cum)
        assert (c["status"], c["reason"], c["targets"]) == ("UNRESOLVED", LY_DO_DIEU_SUA_DOI, [])

    def test_khong_tao_canh_trong_do_thi(self, engine):
        ds = _dan_chieu(engine, "theo khoản 1 Điều này.", self.NODE)
        assert engine.generate_graph(ds)["edges"] == []

    def test_dai_tu_dung_mot_minh_khong_lien_ket(self, engine):
        c = _mot(engine, "quy định tại khoản này;", "L146-2025-QH15::D1::K15::P-b", "khoản này")
        assert (c["status"], c["reason"], c["targets"]) == ("NOT_A_CITATION", "self_reference", [])

    def test_ten_van_ban_ro_rang_van_lien_ket(self, engine):
        c = _mot(
            engine,
            "theo điểm h khoản 2 Điều 12 của Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15;",
            self.NODE,
            "điểm h khoản 2 Điều 12 của Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15",
        )
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L67-2025-QH15::D12::K2::P-h"])

    def test_dieu_sua_nhieu_luat_chua_biet_dich_giu_ambiguous(self, engine):
        c = _mot(engine, "a) Sửa đổi, bổ sung điểm c khoản 3 Điều 24 như sau:",
                 "L143-2025-QH15::D50::K3::P-a", "điểm c khoản 3 Điều 24")
        assert (c["status"], c["reason"]) == ("AMBIGUOUS", "target_not_found")

    @pytest.mark.parametrize("dieu, vao_danh_sach", [
        ("L146-2025-QH15::D1", True),
        ("L76-2025-QH15::D1", True),
        ("ND96-2026-CP::D99", True),
        ("L143-2025-QH15::D50", False),  # "các luật có liên quan": mỗi khoản sửa một luật
        ("L47-2024-QH15::D57", False),
        ("L64-2025-QH15::D8", False),  # nói chung về văn bản, không sửa văn bản nào
        ("ND96-2026-CP::D14", False),  # "Đề xuất sửa đổi, bổ sung ngành, nghề"
        ("ND96-2026-CP::D25", False),
    ])
    def test_nhan_dien_theo_tieu_de(self, engine, dieu, vao_danh_sach):
        assert (dieu in engine.dieu_sua_doi) is vao_danh_sach

    def test_dieu_thuong_khong_doi(self, engine):
        c = _mot(engine, "Quy định tại khoản 2 Điều này không áp dụng", "L143-2025-QH15::D12::K3", "khoản 2 Điều này")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L143-2025-QH15::D12::K2"])


class TestTenLuatTheoCanCuVaThoiDiem:
    """Tên luật không số hiệu: theo phần Căn cứ (anh Dũng, 02/11/2026); nhắc kèm điều, khoản theo thời điểm
    ban hành; nhắc cả luật theo bản đang có hiệu lực tại ngày tra (anh Dũng, 03/11/2026)."""

    def test_nghi_dinh_can_cu_luat_cu(self, engine):
        c = _mot(engine, "theo quy định tại Điều 12 Luật Đầu tư;", "ND19-2026-CP::D98::K2", "Điều 12 Luật Đầu tư")
        assert (c["status"], c["doc_ref"], c["targets"]) == ("UNRESOLVED", "L61-2020-QH14", [])

    def test_ten_dai_hon_khong_nham_luat_khac(self, engine):
        c = _mot(engine, "theo khoản 10 Điều 83 Luật Đầu tư công;", "ND19-2026-CP::D98::K2", "khoản 10 Điều 83 Luật Đầu tư công")
        assert (c["status"], c["doc_ref"]) == ("VALIDATED", "L58-2024-QH15")

    def test_nghi_dinh_can_cu_luat_moi_giu_lien_ket(self, engine):
        c = _mot(engine, "theo khoản 1 Điều 30 Luật Đầu tư;", "ND96-2026-CP::D1", "khoản 1 Điều 30 Luật Đầu tư")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L143-2025-QH15::D30::K1"])

    @pytest.mark.parametrize("nut", ["L27-2023-QH15::D5", "L31-2024-QH15::D5", "L67-2025-QH15::D5", "L59-2020-QH14::D5"])
    def test_luat_ban_hanh_truoc_143_chi_luat_61(self, engine, nut):
        c = _mot(engine, "theo khoản 2 Điều 20 của Luật Đầu tư;", nut, "khoản 2 Điều 20 của Luật Đầu tư")
        assert (c["status"], c["doc_ref"], c["targets"]) == ("UNRESOLVED", "L61-2020-QH14", [])

    def test_luat_ban_hanh_sau_giu_lien_ket(self, engine):
        c = _mot(engine, "theo quy định của Luật Đất đai;", "L143-2025-QH15::D5", "Luật Đất đai")
        assert (c["status"], c["doc_ref"]) == ("VALIDATED", "L31-2024-QH15")

    def test_ca_luat_theo_ban_dang_co_hieu_luc(self, engine):
        # E-GD2-07 (anh Dũng, 03/11/2026): nhắc cả luật, không có ở Căn cứ → bản đang có hiệu lực tại ngày tra.
        # Trường hợp không tìm được bản cũ thì không liên kết: tests/test_dan_chieu_hieu_luc.py.
        c = _mot(engine, "theo quy định của Luật Đất đai;", "L27-2023-QH15::D5", "Luật Đất đai")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L31-2024-QH15::PRE"])

    def test_co_so_hieu_thi_theo_so_hieu(self, engine):
        # E-K3-01 (anh Dũng, 13/11/2026): máy nay lấy đủ số hiệu vào đoạn (v2.1 §11.3: tên có số hiệu tra theo số
        # hiệu) — đoạn tìm đổi từ «Luật Đất đai» sang cả «… số 31/2024/QH15»; câu kiểm giữ nguyên.
        c = _mot(engine, "theo Luật Đất đai số 31/2024/QH15;", "L27-2023-QH15::D5", "Luật Đất đai số 31/2024/QH15")
        assert (c["status"], c["doc_ref"]) == ("VALIDATED", "L31-2024-QH15")
