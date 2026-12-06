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


class TestCapCoDauPhay:
    """Kiểu viết có dấu phẩy giữa các cấp («Điểm g, khoản 2, Điều 92»; Thông tư 03/2021, 25/2023, 55/2026): một chỗ được
    dẫn, không sinh thêm đích ở nút cha (B4 lượt 4, 05/12/2026: dòng 51, 52 trỏ khoản 3, Điều 92 thay cho điểm). Chỉ gộp
    mảnh thiếu cấp trên với mảnh liền sau chỉ có cấp trên, cách nhau đúng một dấu phẩy; mục ngang hàng giữ nguyên."""

    def test_diem_khoan_dieu_co_dau_phay(self, engine):
        assert engine.parse_items("Điểm g, khoản 2, Điều 92") == [{"article": "92", "clause": "2", "point": "g"}]
        assert engine.parse_items("điểm a, khoản 3, Điều 101") == [{"article": "101", "clause": "3", "point": "a"}]

    def test_khoan_dieu_co_dau_phay(self, engine):
        assert engine.parse_items("khoản 2, Điều 72") == [{"article": "72", "clause": "2"}]

    def test_nhieu_diem_khoan_dieu_co_dau_phay(self, engine):
        assert engine.parse_items("điểm a, b khoản 1, Điều 3") == [
            {"article": "3", "clause": "1", "point": p} for p in ("a", "b")]

    def test_ngang_hang_giu_nguyen(self, engine):
        # GOLD-GD1-055, GOLD-NV-022: dấu phẩy nối hai mục cùng cấp — không gộp
        assert engine.parse_items("điểm a khoản 2, khoản 3 Điều 9") == [
            {"article": "9", "clause": "2", "point": "a"}, {"article": "9", "clause": "3"}]
        assert engine.parse_items("khoản 4, khoản 5 Điều 8") == [
            {"article": "8", "clause": "4"}, {"article": "8", "clause": "5"}]
        assert engine.parse_items("điểm a, điểm b khoản 2 Điều 17") == [
            {"article": "17", "clause": "2", "point": p} for p in ("a", "b")]
        assert engine.parse_items("Điều 5, khoản 2 Điều 6") == [{"article": "5"}, {"article": "6", "clause": "2"}]

    def test_noi_bang_va_khong_gop(self, engine):
        # «và» nối hai mục: khoản 1 vẫn là một đích riêng (hành vi cũ giữ nguyên)
        assert engine.parse_items("điểm a, khoản 1 và khoản 2 Điều 3") == [
            {"article": "3", "clause": "1", "point": "a"}, {"article": "3", "clause": "2"}]

    @pytest.mark.parametrize("cau, muc", [
        # Câu GPT kiểm toán nêu (05/12/2026) là có thể gộp sai — máy đọc đúng, khóa lại
        ("khoản 1, Điều 5 và Điều 6", [("5", "1"), ("6",)]),
        ("Điều 5, Điều 6", [("5",), ("6",)]),
        ("khoản 3, Điều 5 và khoản 2, Điều 7", [("5", "3"), ("7", "2")]),
        ("điểm a, khoản 1, khoản 2 Điều 3", [("3", "1", "a"), ("3", "2")]),
        ("khoản 1, khoản 2, Điều 3", [("3", "1"), ("3", "2")]),
        ("điểm a, điểm b, khoản 1, Điều 3", [("3", "1", "a"), ("3", "1", "b")]),
        ("Điều 5, 6, khoản 2 Điều 7", [("5",), ("6",), ("7", "2")]),
    ])
    def test_cau_kiem_toan_nghi_gop_sai(self, engine, cau, muc):
        ra = [tuple(m[k] for k in ("article", "clause", "point") if k in m) for m in engine.parse_items(cau)]
        assert ra == muc

    @pytest.mark.parametrize("cau, node, dich", [
        # Gemini kiểm toán 05/12/2026: 77e0d78 làm mất đích thứ hai khi mảnh trước đã neo «khoản này»
        ("theo quy định tại điểm a khoản này, khoản 2 Điều 12 của Luật này", "L143-2025-QH15::D23::K1::P-b",
         ["L143-2025-QH15::D23::K1::P-a", "L143-2025-QH15::D12::K2"]),
        ("theo quy định tại điểm a khoản này, khoản 2", "L143-2025-QH15::D23::K1::P-b",
         ["L143-2025-QH15::D23::K1::P-a", "L143-2025-QH15::D23::K2"]),
        # Lỗi cũ cùng lượt kiểm toán: điểm của khoản này bị ghép nhầm sang khoản 2; kiểu dấu phẩy với cấp trên tương đối
        ("theo điểm a khoản này, khoản 2 Điều này", "L143-2025-QH15::D23::K1::P-b",
         ["L143-2025-QH15::D23::K1::P-a", "L143-2025-QH15::D23::K2"]),
        ("theo quy định tại điểm a, khoản này", "L143-2025-QH15::D23::K1::P-b", ["L143-2025-QH15::D23::K1::P-a"]),
        ("theo quy định tại khoản 1, Điều này", "L143-2025-QH15::D23::K2", ["L143-2025-QH15::D23::K1"]),
    ])
    def test_cap_tuong_doi_khong_mat_dich(self, engine, cau, node, dich):
        ra = [t for c in _dan_chieu(engine, cau, node) for t in c["targets"]]
        assert ra == dich

    def test_ca_that_mot_dich(self, engine):
        c = _mot(engine, "(Điểm g, khoản 2, Điều 92 Nghị định số 31/2021/NĐ-CP)", "TT03-2021-BKHDT::TRL",
                 "Điểm g, khoản 2, Điều 92 Nghị định số 31/2021/NĐ-CP")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["ND31-2021-CP::D92::K2::P-g"])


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
        # E-N3-02: Luật 61/2020 vào kho ngữ liệu (đợt N3) → trỏ đúng Điều 12 bản 61/2020, không sang Luật 143/2025.
        c = _mot(engine, "theo quy định tại Điều 12 Luật Đầu tư;", "ND19-2026-CP::D98::K2", "Điều 12 Luật Đầu tư")
        assert (c["status"], c["doc_ref"], c["targets"]) == ("VALIDATED", "L61-2020-QH14", ["L61-2020-QH14::D12"])

    def test_ten_dai_hon_khong_nham_luat_khac(self, engine):
        c = _mot(engine, "theo khoản 10 Điều 83 Luật Đầu tư công;", "ND19-2026-CP::D98::K2", "khoản 10 Điều 83 Luật Đầu tư công")
        assert (c["status"], c["doc_ref"]) == ("VALIDATED", "L58-2024-QH15")

    def test_nghi_dinh_can_cu_luat_moi_giu_lien_ket(self, engine):
        c = _mot(engine, "theo khoản 1 Điều 30 Luật Đầu tư;", "ND96-2026-CP::D1", "khoản 1 Điều 30 Luật Đầu tư")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L143-2025-QH15::D30::K1"])

    @pytest.mark.parametrize("nut", ["L27-2023-QH15::D5", "L31-2024-QH15::D5", "L67-2025-QH15::D5", "L59-2020-QH14::D5"])
    def test_luat_ban_hanh_truoc_143_chi_luat_61(self, engine, nut):
        # E-N3-02: Luật 61/2020 vào kho ngữ liệu → khoản 2 Điều 20 bản 61/2020, không phải khoản 2 Điều 20 Luật 143/2025.
        c = _mot(engine, "theo khoản 2 Điều 20 của Luật Đầu tư;", nut, "khoản 2 Điều 20 của Luật Đầu tư")
        assert (c["status"], c["doc_ref"], c["targets"]) == ("VALIDATED", "L61-2020-QH14", ["L61-2020-QH14::D20::K2"])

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


class TestTenKemNamTheoCanCu:
    """«Luật X năm YYYY» không số hiệu (N3, 06/12/2026 — kiểm toán Gemini 10 chọn C): chỉ tra theo dòng Căn cứ của văn
    bản nguồn (mục Căn cứ bắt đầu bằng đúng tên, số hiệu hoặc ngày thông qua mang năm đó); không có → AMBIGUOUS."""

    def test_can_cu_so_hieu_cung_nam(self, engine):
        c = _mot(engine, "quy định tại khoản 3 Điều 157 Luật Đất đai năm 2024, trong quá trình",
                 "ND291-2025-CP::D1::K5::P-c", "khoản 3 Điều 157 Luật Đất đai năm 2024")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L31-2024-QH15::D157::K3"])

    def test_can_cu_ngay_thong_qua_cung_nam(self, engine):
        c = _mot(engine, "theo quy định tại Điều 20 Luật Doanh nghiệp năm 2020;", "ND168-2025-CP::D24::K2",
                 "Điều 20 Luật Doanh nghiệp năm 2020")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L59-2020-QH14::D20"])

    def test_can_cu_van_ban_tach_doan(self, engine):
        # QĐ 222/QĐ-TTg tách thành đoạn PA-n, Căn cứ không nằm ở nút PRE (GOLD-N2-090)
        assert "Luật Đất đai ngày 18 tháng 01 năm 2024" in engine.can_cu["QD222-2024-TTG"]
        assert "Căn cứ quy định của Luật Đất đai" not in engine.can_cu["QD222-2024-TTG"]
        c = _mot(engine, "nhiệm vụ được giao tại Điều 190 Luật Đất đai năm 2024:", "QD222-2024-TTG::PA-41",
                 "Điều 190 Luật Đất đai năm 2024")
        assert (c["status"], c["targets"]) == ("VALIDATED", ["L31-2024-QH15::D190"])

    def test_nam_khac_can_cu_la_mo_ho(self, engine):
        c = _mot(engine, "theo khoản 2 Điều 3 Luật Đất đai năm 2013;", "ND291-2025-CP::D3::K1",
                 "khoản 2 Điều 3 Luật Đất đai năm 2013")
        assert (c["status"], c["reason"], c["targets"]) == ("AMBIGUOUS", "unknown_follower", [])

    def test_ten_nam_trong_ten_luat_sua_doi_o_can_cu_khong_tinh(self, engine):
        # Ca cố ý sai: tên chỉ nằm giữa «Luật số 43/2024/QH15 sửa đổi … của Luật Đất đai số 31/2024/QH15» → không nhận.
        engine.can_cu["__THU__"] = "Căn cứ Luật số 43/2024/QH15 sửa đổi, bổ sung một số điều của Luật Đất đai số 31/2024/QH15"
        try:
            assert engine._ten_nam_theo_can_cu("Luật Đất đai", "2024", "__THU__") == (None, "AMBIGUOUS", "unknown_follower")
            engine.can_cu["__THU__"] = "Căn cứ Luật Đất đai số 31/2024/QH15;"
            assert engine._ten_nam_theo_can_cu("Luật Đất đai", "2024", "__THU__") == ("L31-2024-QH15", "CORPUS", None)
        finally:
            del engine.can_cu["__THU__"]

    def test_bi_danh_nam_khong_vuot_can_cu_khi_van_ban_vao_kho(self):
        # GOLD-AMB-009, 010: Căn cứ Luật 143/2025 không nêu Luật Đầu tư 2020 → giữ AMBIGUOUS kể cả khi L61-2020-QH14 vào kho
        # ngữ liệu (thẻ có bí danh «Luật Đầu tư năm 2020»).
        e = CitationEngine(DOCS_DIR, CONFIG_DIR, CITATIONS_DIR)
        e.doc_map["L61-2020-QH14"] = dict(e.doc_map["L61-2020-QH14"], status="IN_CORPUS")
        c = _mot(e, "quy định tại Luật Đầu tư năm 2020 nhưng", "L143-2025-QH15::D52::K15", "Luật Đầu tư năm 2020")
        assert (c["status"], c["reason"]) == ("AMBIGUOUS", "unknown_follower")


class TestDanhSachKhoanDieuNay:
    """«khoản 1, khoản 2 Điều này»: mọi khoản cùng cấp đứng trước nhận «Điều này» (GOLD-N2-054; kiểm toán 10)."""

    @pytest.mark.parametrize("cum,dich", [
        ("khoản 1, khoản 2 Điều này", ["K1", "K2"]),
        ("khoản 2 hoặc khoản 3 Điều này", ["K2", "K3"]),
        ("khoản 1, khoản 2 và khoản 3 Điều này", ["K1", "K2", "K3"]),
    ])
    def test_validated_du_dich(self, engine, cum, dich):
        c = _mot(engine, f"theo quy định tại {cum} thì", "ND49-2026-CP::D5::K3", cum)
        assert (c["status"], c["targets"]) == ("VALIDATED", [f"ND49-2026-CP::D5::{k}" for k in dich])

    def test_khoan_da_co_dieu_khong_bi_ghi_de(self, engine):
        cum = "khoản 1 Điều 4, khoản 2 Điều này"
        c = _mot(engine, f"theo quy định tại {cum} thì", "ND49-2026-CP::D5::K3", cum)
        assert c["targets"] == ["ND49-2026-CP::D4::K1", "ND49-2026-CP::D5::K2"]


class TestChoTrongPhuLuc:
    """«khoản 10 Mục II nội dung A Phần V Phụ lục I ban hành kèm theo Nghị định số 151/2025/NĐ-CP»: một bản ghi tới
    Phụ lục, không tách «khoản 10» thành dẫn chiếu tới văn bản đang đọc (GOLD-N2-100; kiểm toán 10)."""

    def test_mot_ban_ghi_toi_phu_luc(self, engine):
        cum = "khoản 10 Mục II nội dung A Phần V Phụ lục I ban hành kèm theo Nghị định số 151/2025/NĐ-CP"
        kq = _dan_chieu(engine, f"không tính thời gian thực hiện các công việc quy định tại {cum}.",
                        "CV1153-2026-BNNMT-QLDD::PA-356")
        assert [(c["text"], c["status"], c["targets"]) for c in kq] == [(cum, "VALIDATED", ["ND151-2025-CP::PL-I"])]

    @pytest.mark.parametrize("cum,gop", [
        ("khoản 10 Mục II nội dung A Phần V Phụ lục I", True),
        ("điểm a khoản 2 Phụ lục II", True),
        ("Mục 2 Phần B Phụ lục I", True),
        # ca cố ý sai: dấu phẩy, «và», «Điều …» chen giữa → không phải một chỗ trong phụ lục
        ("khoản 3, Phụ lục I", False),
        ("khoản 3 và Mục II Phụ lục I", False),
        ("khoản 3 Điều 5 Phụ lục I", False),
    ])
    def test_chi_gop_khi_cac_cap_cach_nhau_bang_khoang_trang(self, engine, cum, gop):
        import re
        assert bool(re.fullmatch(engine.app_path_pat, cum)) is gop
