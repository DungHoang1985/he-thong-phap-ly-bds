"""Tên luật không số hiệu, không có ở dòng "Căn cứ": chọn bản đang có hiệu lực tại ngày tra, ngày tra kẹp
vào thời gian văn bản nguồn còn hiệu lực (anh Dũng, 03/11/2026; QUY-TAC mục 1).

Không phải ca vàng: câu chép từ văn bản, đáp án kiểm cách xử lý của quy tắc.
"""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.citation_engine import CitationEngine, LY_DO_BAN_CU_NGOAI_DANH_MUC, la_dan_chieu_tinh

DOCS_DIR = PROJECT_ROOT / "data" / "documents"
CONFIG_DIR = PROJECT_ROOT / "data" / "config"
CITATIONS_DIR = PROJECT_ROOT / "data" / "citations"

CAU_143 = (
    "c) Việc triển khai dự án đầu tư xây dựng, nhà ở, khu đô thị thực hiện theo quy định của Luật Xây dựng, "
    "Luật Nhà ở và Luật Kinh doanh bất động sản sau khi đã được cơ quan có thẩm quyền chấp thuận chủ trương đầu tư;"
)
NUT_143 = "L143-2025-QH15::D4::K3::P-c"
CAU_27 = (
    "trường hợp đấu giá quyền sử dụng đất để đầu tư dự án đầu tư xây dựng nhà ở theo quy định của Luật Đất đai "
    "thì chủ đầu tư dự án đầu tư xây dựng nhà ở phải xây dựng nhà ở để bán, cho thuê mua, cho thuê."
)
NUT_27 = "L27-2023-QH15::D5::K5"


def _engine(ngay_tra):
    return CitationEngine(DOCS_DIR, CONFIG_DIR, CITATIONS_DIR, ngay_tra=ngay_tra)


@pytest.fixture(scope="module")
def hom_nay():
    return _engine("2026-11-03")


@pytest.fixture(scope="module")
def thang_5():
    return _engine("2026-05-01")


def _mot(engine, text, node, cum):
    doc = node.split("::")[0]
    ket_qua = [engine.resolve_and_validate(m, doc) for m in engine.detect_and_normalize(text, node, 0)]
    chon = [c for c in ket_qua if c["text"] == cum]
    assert len(chon) == 1, [c["text"] for c in ket_qua]
    return chon[0]


class TestBanDangCoHieuLuc:
    def test_luat_143_dan_luat_xay_dung_moi_khi_da_co_hieu_luc(self, hom_nay):
        c = _mot(hom_nay, CAU_143, NUT_143, "Luật Xây dựng")
        assert c["status"] == "VALIDATED"
        assert c["targets"] == ["L135-2025-QH15::PRE"]

    def test_truoc_ngay_luat_135_co_hieu_luc_khong_tro_ban_moi(self, thang_5):
        # 01/5/2026: Luật 143 đã có hiệu lực, Luật Xây dựng 135/2025 chưa (01/7/2026) — bản 50/2014 ngoài danh mục.
        c = _mot(thang_5, CAU_143, NUT_143, "Luật Xây dựng")
        assert c["status"] == "UNRESOLVED"
        assert c["targets"] == []
        assert c["reason"] == LY_DO_BAN_CU_NGOAI_DANH_MUC

    def test_luat_nha_o_dan_luat_dat_dai_dang_co_hieu_luc(self, hom_nay):
        c = _mot(hom_nay, CAU_27, NUT_27, "Luật Đất đai")
        assert c["status"] == "VALIDATED"
        assert c["targets"] == ["L31-2024-QH15::PRE"]

    def test_ten_ngan_tro_ban_cu_van_tim_ra_ban_moi(self, hom_nay):
        # "Luật Đầu tư công" là tên ngắn của 39/2019 trong danh mục; bản đang có hiệu lực là 58/2024.
        cau = ("a) Thẩm quyền, trình tự, thủ tục đầu tư công và việc quản lý, sử dụng vốn đầu tư công "
               "thực hiện theo quy định của Luật Đầu tư công;")
        c = _mot(hom_nay, cau, "L143-2025-QH15::D4::K3::P-a", "Luật Đầu tư công")
        assert c["targets"] == ["L58-2024-QH15::PRE"]


class TestKepNgayTra:
    def test_nguon_con_hieu_luc_lay_ngay_tra(self, hom_nay):
        assert hom_nay.ngay_ap_dung("L143-2025-QH15") == "2026-11-03"

    def test_nguon_chua_co_hieu_luc_lay_ngay_bat_dau(self, hom_nay):
        assert hom_nay.ngay_ap_dung("L24-2026-QH16") == "2027-03-01"

    def test_nguon_het_hieu_luc_lay_ngay_cuoi(self, hom_nay):
        assert hom_nay.ngay_ap_dung("L39-2019-QH14") == "2024-12-31"

    def test_nguon_het_hieu_luc_dan_ban_hieu_luc_luc_do(self, monkeypatch):
        # Giả định Luật Nhà ở 27/2023 hết hiệu lực từ 01/7/2024: khi ấy Luật Đất đai 31/2024 chưa có hiệu lực.
        e = _engine("2026-11-03")
        monkeypatch.setitem(e.doc_map["L27-2023-QH15"]["hieu_luc"], "ngay_het_hieu_luc", "2024-07-01")
        c = _mot(e, CAU_27, NUT_27, "Luật Đất đai")
        assert c["targets"] == []
        assert c["reason"] == LY_DO_BAN_CU_NGOAI_DANH_MUC

    def test_ngay_tra_ghi_vao_ket_qua(self, hom_nay):
        assert hom_nay.ngay_tra == "2026-11-03"


class TestGiuCachCu:
    def test_dan_dieu_khoan_khong_tro_so_dieu_ban_moi(self, hom_nay):
        # Luật 67/2025 (ban hành 14/6/2025) dẫn khoản 2 Điều 20 Luật Đầu tư 61/2020 (ưu đãi đầu tư đặc biệt);
        # khoản 2 Điều 20 Luật 143/2025 là nội dung khác.
        cau = ("h) Dự án đầu tư thuộc đối tượng ưu đãi và hỗ trợ đầu tư đặc biệt quy định tại "
               "khoản 2 Điều 20 của Luật Đầu tư.")
        c = _mot(hom_nay, cau, "L67-2025-QH15::D12::K2::P-h", "khoản 2 Điều 20 của Luật Đầu tư")
        assert "L143-2025-QH15::D20::K2" not in c["targets"]
        # E-N3-02: Luật 61/2020 vào kho ngữ liệu (đợt N3) → nay trỏ đúng khoản 2 Điều 20 bản 61/2020.
        assert (c["status"], c["doc_ref"], c["targets"]) == ("VALIDATED", "L61-2020-QH14", ["L61-2020-QH14::D20::K2"])

    def test_dan_dieu_khong_co_trong_ban_cu_khong_lien_ket(self, hom_nay):
        # E-N3-02, ca cố ý sai (kiểm toán 12): Điều không có trong bản 61/2020 → không VALIDATED, không đích,
        # cũng không nhảy sang Luật 143/2025.
        c = _mot(hom_nay, "h) Dự án quy định tại khoản 2 Điều 999 của Luật Đầu tư.", "L67-2025-QH15::D12::K2::P-h",
                 "khoản 2 Điều 999 của Luật Đầu tư")
        assert (c["status"], c["doc_ref"], c["targets"]) == ("AMBIGUOUS", "L61-2020-QH14", [])
        assert c["reason"] == "target_not_found"

    def test_cum_chung_viet_thuong_khong_theo_hieu_luc(self, hom_nay):
        cau = ("Việc lập, thẩm định, phê duyệt quy hoạch phân khu được tiếp tục thực hiện theo quy định của "
               "pháp luật về quy hoạch đô thị, pháp luật xây dựng trước ngày Luật này có hiệu lực thi hành.")
        doc = "L47-2024-QH15"
        ket_qua = [hom_nay.resolve_and_validate(m, doc)
                   for m in hom_nay.detect_and_normalize(cau, "L47-2024-QH15::D59::K8", 0)]
        assert all("L135-2025-QH15::PRE" not in c["targets"] for c in ket_qua)


class TestDanChieuTinh:
    """Văn bản bị sửa đổi, bãi bỏ, cụm từ cũ bị thay: bản mới nhất đã ban hành tới ngày ban hành văn bản nguồn
    (kiểm B4 20/11/2026, dòng 24 và 40; anh Dũng chọn «Ghi Sai, sửa máy»)."""

    CAU_47_K8 = ("8. Sửa đổi, thay thế cụm từ “Quy hoạch xây dựng khu đô thị, khu dân cư, khu chức năng, cụm công "
                 "nghiệp quy định tại Luật Xây dựng và pháp luật có liên quan” bằng cụm từ “Quy hoạch theo pháp luật "
                 "về quy hoạch đô thị và nông thôn đối với khu đô thị, khu dân cư, khu chức năng, cụm công nghiệp” "
                 "tại khoản 2 Điều 63 của Luật Viễn thông số 24/2023/QH15.")

    def test_dieu_sua_doi_luat_dau_tu_tro_ban_bi_sua(self, hom_nay):
        # Luật 90/2025 (25/6/2025) sửa Điều 16, 19, 20, 36a… của Luật Đầu tư 61/2020 — không phải Luật 143/2025
        # (ban hành 11/12/2025). E-N3-02: bản 61/2020 vào kho ngữ liệu đợt N3 → liên kết tới chính bản 61/2020.
        c = _mot(hom_nay, "Điều 6. Sửa đổi, bổ sung một số điều của Luật Đầu tư", "L90-2025-QH15::D6", "Luật Đầu tư")
        assert c["targets"] == ["L61-2020-QH14::PRE"]
        assert c["status"] == "VALIDATED"
        assert c["doc_ref"] == "L61-2020-QH14"

    def test_dieu_sua_doi_ten_ngan_tro_ban_cu_lan_xuoi(self, hom_nay):
        # «Luật Đầu tư công» là tên ngắn của 39/2019; bản đã ban hành tới 25/6/2025 mới nhất là 58/2024 (Luật 90 sửa).
        c = _mot(hom_nay, "Điều 7. Sửa đổi, bổ sung một số điều của Luật Đầu tư công", "L90-2025-QH15::D7",
                 "Luật Đầu tư công")
        assert c["targets"] == ["L58-2024-QH15::PRE"]

    def test_cum_tu_cu_bi_thay_khong_tro_luat_ban_hanh_sau(self, hom_nay):
        # Cụm từ cũ của Luật Viễn thông 2023 nói Luật Xây dựng 50/2014; Luật 47/2024 không thể chỉ Luật 135/2025.
        c = _mot(hom_nay, self.CAU_47_K8, "L47-2024-QH15::D57::K8", "Luật Xây dựng")
        assert c["targets"] == []
        assert c["reason"] == LY_DO_BAN_CU_NGOAI_DANH_MUC

    @pytest.mark.parametrize("cau, tim, mong_doi", [
        ("Sửa đổi, bổ sung, bãi bỏ một số điều, khoản của Luật Đầu tư công", "Luật Đầu tư công", True),
        ("thay thế cụm từ “theo quy định của Luật Xây dựng” bằng cụm từ “theo Luật Nhà ở”", "Luật Xây dựng", True),
        ("bỏ cụm từ “và Luật Xây dựng” tại khoản 2", "Luật Xây dựng", True),
        # Cụm từ mới, đoạn chữ mới trong ngoặc kép là chữ của văn bản bị sửa: vẫn là dẫn chiếu động.
        ("thay thế cụm từ “theo Luật Nhà ở” bằng cụm từ “theo quy định của Luật Xây dựng”", "Luật Xây dựng", False),
        ("Sửa đổi, bổ sung khoản 1 Điều 19 như sau: “1. … còn phải thực hiện theo quy định của Luật Nhà ở.”",
         "Luật Nhà ở", False),
        ("nhà đầu tư bổ sung hồ sơ theo quy định của Luật Đầu tư", "Luật Đầu tư", False),
        ("thực hiện theo quy định của Luật Xây dựng", "Luật Xây dựng", False),
    ])
    def test_nhan_dien_dan_chieu_tinh(self, cau, tim, mong_doi):
        assert la_dan_chieu_tinh(cau, cau.index(tim)) is mong_doi

    def test_dan_chieu_dong_khong_doi(self, hom_nay):
        # Đột biến ngược: câu dẫn chiếu động của Luật 143 vẫn theo bản đang có hiệu lực.
        c = _mot(hom_nay, CAU_143, NUT_143, "Luật Xây dựng")
        assert c["targets"] == ["L135-2025-QH15::PRE"]
