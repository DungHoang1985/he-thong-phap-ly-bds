"""scripts/luoc_do_gd3.py — lược đồ dữ liệu GĐ3 (G3A, 09/12/2026; bản nháp, khóa khi mở GĐ3).

Nơi DUY NHẤT giữ các thang giá trị đóng và danh sách trường của hồ sơ dự án, bản đồ điều kiện, bản đồ điều hướng,
tình huống, Mẫu 1–6. Lấy từ Sổ tay AI v1.3 (mục ghi ở từng hằng số). Đặc tả `dac-ta/gd3/dac-ta-g3a.md` chép lại các
bảng này trong khối ```yaml luoc-do```; `tests/test_luoc_do_gd3.py` so hai bên từng giá trị (T1).
Máy kiểm dùng: `kiem_ho_so.py`, `kiem_phieu.py` (Mẫu 1–6), `kiem_tinh_huong.py`.
"""

from __future__ import annotations

PHIEN_BAN_SO_TAY = "1.3"

# Sổ tay 3.6
TRANG_THAI_XAC_NHAN = ("Đã xác nhận", "Chưa xác nhận", "Thiếu dữ liệu", "Có mâu thuẫn", "Cần kiểm tra nguồn")
MUC_TIN_CAY = ("Cao", "Trung bình", "Thấp")
# Sổ tay 7.8
MUC_CO_SO = ("Đủ cơ sở", "Chưa đủ cơ sở", "Có tranh luận")

# Sổ tay 3.3 — loại tài liệu → dải bậc nguồn (bậc khai ngoài dải là lỗi)
LOAI_TAI_LIEU: dict[str, tuple[int, int]] = {
    "vbqppl": (1, 1),                       # văn bản quy phạm pháp luật, văn bản pháp lý chính thức
    "van_ban_hanh_chinh": (2, 3),           # quyết định, văn bản hành chính của cơ quan có thẩm quyền về dự án
    "ho_so_phap_ly_du_an": (3, 3),          # giấy chứng nhận, giấy phép, hợp đồng, hồ sơ pháp lý chính thức
    "huong_dan_trao_doi": (4, 4),           # văn bản hướng dẫn, trao đổi chính thức
    "bao_cao_noi_bo": (5, 5),               # hồ sơ, báo cáo nội bộ có thẩm quyền
    "y_kien_tu_van": (6, 6),                # ý kiến tư vấn, chuyên gia
    "nguon_thu_cap": (7, 7),                # tài liệu tham khảo, bài viết, tổng hợp
}
# Sổ tay 3.6 «ba trường hợp»: không tìm thấy ≠ đã xác nhận không có
TINH_TRANG_TAI_LIEU = ("Có trong hồ sơ", "Chưa tìm thấy", "Xác nhận không có")

# Sổ tay 5.4 — 13 nhóm hiện trạng
NHOM_TRANG_THAI = {
    "DAU_TU": "đầu tư", "DOANH_NGHIEP": "doanh nghiệp, chủ thể", "QUY_HOACH": "quy hoạch", "DAT_DAI": "đất đai",
    "GPMB": "giải phóng mặt bằng", "TAI_CHINH_DAT": "tài chính đất đai", "XAY_DUNG": "xây dựng",
    "KINH_DOANH": "kinh doanh", "NHA_O": "nhà ở", "MOI_TRUONG": "môi trường", "HA_TANG": "hạ tầng",
    "HOP_DONG": "hợp đồng", "NGHIA_VU_DAC_THU": "nghĩa vụ đặc thù",
}
# Sổ tay 3.5 (bảng hiện trạng) + 3.6
GIA_TRI_TRANG_THAI = ("Đã có", "Chưa có", "Đang thực hiện", "Thiếu dữ liệu", "Có mâu thuẫn", "Chưa xác định")
GIA_TRI_TRANG_THAI_KHANG_DINH = ("Đã có", "Chưa có", "Đang thực hiện")

# Sổ tay 5.5, 5.6
LOAI_DIEU_KIEN = ("Bắt buộc pháp lý", "Điều kiện thực tế", "Khuyến nghị quản trị", "Kinh nghiệm thực tiễn")
LOAI_PHU_THUOC = ("Phụ thuộc bắt buộc", "Phụ thuộc điều kiện", "Phụ thuộc một phần", "Song song")
TRANG_THAI_DUYET = ("nhap", "da_duyet")
TRANG_THAI_DIEU_KIEN = ("hieu_luc", "ngung_ap_dung")
# Sổ tay 5.5 (bảng khoảng cách), QT-04
KET_QUA_DOI_CHIEU = ("Đã đáp ứng", "Chưa đáp ứng", "Chưa xác định", "Có mâu thuẫn")

# Sổ tay 6.4, 6.7
LOAI_VAN_DE = ("Thiếu tài liệu", "Sai dữ liệu", "Mâu thuẫn tài liệu", "Vấn đề pháp lý", "Vấn đề trình tự, thực hiện",
               "Chưa phân loại")
MUC_ANH_HUONG = ("Thấp", "Trung bình", "Cao", "Nghiêm trọng")
# Sổ tay 7.8
KHA_NANG = ("Thấp", "Trung bình", "Cao", "Chưa đánh giá")
# Sổ tay 5.9 — tình trạng khả thi; hành động theo thứ tự thận trọng giảm dần
TINH_TRANG_KHA_THI = ("Có thể thực hiện", "Có thể thực hiện nhưng phải đáp ứng điều kiện", "Chưa thể thực hiện",
                      "Cần chuyển cấp")
HANH_DONG = ("CHUYỂN CẤP", "TẠM DỪNG", "BỔ SUNG", "THỰC HIỆN")
# Sổ tay 7.6
CAP_KIEM_CHUNG = (1, 2, 3)
# Sổ tay 7.5 — sáu nhóm câu hỏi phản biện (Mẫu 6)
NHOM_PHAN_BIEN = ("Nguồn", "Phạm vi", "Điều kiện", "Ngoại lệ", "Cách hiểu", "Phía đối lập")
# Mẫu 6 «mức độ mạnh»: Sổ tay 8.4 có trường nhưng CHƯA định nghĩa thang → thang tạm, ghi là đề xuất phiếu Sổ tay.
MUC_DO_MANH_TAM = ("Mạnh", "Trung bình", "Yếu", "Chưa đánh giá")

# Nguyên tắc 1: người quyết định chỉ người điền — tên máy không được điền vào ô này.
TEN_MAY = ("ai", "claude", "gpt", "chatgpt", "gemini", "antigravity", "codex", "máy", "may", "bot", "llm")

# Ba vùng dữ liệu (QD-HT-34 K7)
VUNG = ("cong-khai", "gia-dinh", "that")
THU_MUC_VUNG = {"cong-khai": "du-lieu-gd3/cong-khai", "gia-dinh": "du-lieu-gd3/gia-dinh"}

# Loại tình huống (QD-HT-34 K6)
LOAI_CA_TINH_HUONG = ("thuong", "am_chua_du_co_so", "bay")

# Mẫu 1–6 (Sổ tay 8.4): trường bắt buộc ở đầu phiếu và cột bắt buộc của mỗi dòng bảng.
# Mẫu 1 dùng thêm các nhóm du_kien, gia_dinh, suy_luan, ket_luan của kiem_phieu.py.
TRUONG_MAU: dict[int, dict[str, tuple[str, ...]]] = {
    1: {"dau": ("van_de", "muc_tieu", "ngay_hoi", "quy_dinh_lien_quan", "dieu_kien", "diem_chua_xac_dinh",
                "rui_ro", "kien_nghi_kiem_tra"), "dong": ()},
    2: {"dau": ("muc_tieu", "ngay_hoi"),
        "dong": ("ma", "yeu_cau_phap_ly", "dieu_kien", "can_cu", "bang_chung_can_co", "hien_trang",
                 "ket_qua_doi_chieu", "khoang_cach", "hanh_dong")},
    3: {"dau": ("pham_vi_ra_soat", "ngay_hoi"),
        "dong": ("ma", "tai_lieu", "tinh_trang", "noi_dung_can_kiem_tra", "van_de", "loai_van_de", "muc_anh_huong",
                 "xu_ly")},
    4: {"dau": ("muc_tieu", "ngay_hoi"),
        "dong": ("ma", "stt", "cong_viec", "can_cu", "dieu_kien_dau_vao", "dau_ra", "phu_thuoc", "chu_the",
                 "trang_thai_thuc_hien", "rui_ro")},
    5: {"dau": ("pham_vi", "ngay_hoi"),
        "dong": ("ma", "rui_ro", "nguyen_nhan", "kha_nang", "muc_anh_huong", "bien_phap_kiem_soat", "nguoi_xu_ly",
                 "dieu_kien_dong", "trang_thai")},
    6: {"dau": ("doi_tuong_phan_bien", "ngay_hoi"),
        "dong": ("ma", "ket_luan_hoac_phuong_an", "nhom", "lap_luan_phan_bac", "can_cu", "muc_do_manh",
                 "diem_can_kiem_tra", "ket_qua_kiem_tra")},
}
# Cột có thang đóng của từng mẫu.
THANG_COT_MAU: dict[int, dict[str, tuple]] = {
    2: {"ket_qua_doi_chieu": KET_QUA_DOI_CHIEU},
    3: {"loai_van_de": LOAI_VAN_DE, "muc_anh_huong": MUC_ANH_HUONG},
    5: {"kha_nang": KHA_NANG, "muc_anh_huong": MUC_ANH_HUONG},
    6: {"nhom": NHOM_PHAN_BIEN, "muc_do_manh": MUC_DO_MANH_TAM},
}
