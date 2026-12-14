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

# Sổ tay 3.3 — loại tài liệu → bậc nguồn (mỗi loại đúng một bậc; bậc khai khác là lỗi — kiểm toán 19b câu 3.5)
LOAI_TAI_LIEU: dict[str, int] = {
    "vbqppl": 1,                # văn bản quy phạm pháp luật, văn bản pháp lý chính thức
    "van_ban_hanh_chinh": 2,    # văn bản hành chính của cơ quan có thẩm quyền
    "ho_so_phap_ly_du_an": 3,   # hồ sơ pháp lý chính thức của dự án (giấy chứng nhận, giấy phép, hợp đồng…)
    "huong_dan_trao_doi": 4,    # văn bản hướng dẫn, trao đổi chính thức
    "bao_cao_noi_bo": 5,        # hồ sơ, báo cáo nội bộ có thẩm quyền
    "y_kien_tu_van": 6,         # ý kiến tư vấn, chuyên gia
    "nguon_thu_cap": 7,         # nguồn thứ cấp (tài liệu tham khảo, bài viết, tổng hợp)
}
# Sổ tay 3.6 «ba trường hợp»: không tìm thấy ≠ đã xác nhận không có
TINH_TRANG_TAI_LIEU = ("Có trong hồ sơ", "Chưa tìm thấy", "Xác nhận không có")
# Sổ tay 6.5 bước 6 — hình thức bản và tình trạng hiệu lực của chính tài liệu
HINH_THUC_BAN = ("Bản gốc", "Bản sao y", "Bản chụp", "Bản nháp")
TINH_TRANG_HIEU_LUC_TAI_LIEU = ("Còn hiệu lực", "Hết hiệu lực một phần", "Bị sửa đổi", "Bị thay thế", "Bị hủy",
                                "Hết hiệu lực", "Chưa kiểm")
# Tình trạng hiệu lực cho phép dữ kiện «Cao» (kiểm toán 19c điều kiện 2)
HIEU_LUC_CHO_CAO = ("Còn hiệu lực", "Hết hiệu lực một phần", "Bị sửa đổi")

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
# Sổ tay 7.6 — cấp kiểm chứng; ảnh hưởng Cao/Nghiêm trọng phải kiểm chứng cấp 3
CAP_KIEM_CHUNG = (1, 2, 3)
ANH_HUONG_CAP_3 = ("Cao", "Nghiêm trọng")
# Sổ tay 7.5 — sáu nhóm câu hỏi phản biện (Mẫu 6)
NHOM_PHAN_BIEN = ("Nguồn", "Phạm vi", "Điều kiện", "Ngoại lệ", "Cách hiểu", "Phía đối lập")
# Mẫu 6 «mức độ mạnh»: Sổ tay 8.4 có trường nhưng CHƯA định nghĩa thang → thang tạm, ghi là đề xuất phiếu Sổ tay.
MUC_DO_MANH_TAM = ("Mạnh", "Trung bình", "Yếu", "Chưa đánh giá")

# Nguyên tắc 1: người quyết định chỉ người điền — tên máy không được điền vào ô này.
# Tên thương hiệu: khớp ở đầu một từ (bắt cả «GPT5», «Claude4», «ClaudeCode»).
TEN_MAY = ("claude", "gpt", "chatgpt", "gemini", "antigravity", "codex", "llm", "chatbot", "copilot", "grok", "llama",
           "mistral", "deepseek", "qwen", "sonnet", "opus", "haiku", "fable", "gemma", "openai", "anthropic")
# Từ chung dễ trùng tên người («Ai», «May»): chỉ coi là máy khi đứng một mình cả ô (có thể kèm số); cụm nhiều từ
# («trợ lý ảo», «mô hình») khớp ở bất kỳ đâu.
TEN_MAY_CHUNG = ("ai", "máy", "may", "bot", "model", "assistant", "agent", "mô hình", "trợ lý ảo", "tác tử",
                 "trí tuệ nhân tạo")

# Ba vùng dữ liệu (QD-HT-34 K7)
VUNG = ("cong-khai", "gia-dinh", "that")
THU_MUC_VUNG = {"cong-khai": "du-lieu-gd3/cong-khai", "gia-dinh": "du-lieu-gd3/gia-dinh"}

# Loại tình huống (QD-HT-34 K6)
LOAI_CA_TINH_HUONG = ("thuong", "am_chua_du_co_so", "bay")

# Mẫu 1–7 (Sổ tay 8.4, bảy mẫu): phần đầu chung mọi phiếu GĐ3 + phần đầu riêng + cột bắt buộc của mỗi dòng bảng.
# Mẫu 1 dùng thêm các nhóm du_kien, gia_dinh, suy_luan, ket_luan của kiem_phieu.py (P1–P7 cũ).
DAU_CHUNG = ("ma", "mau", "ngay_hoi", "ho_so", "nguoi_lap", "nguoi_quyet_dinh", "du_lieu_con_thieu", "dau_vet",
             "quyet_dinh")
# Bảng kiểm quyết định cuối (Sổ tay 5.9, 7.6, 7.7) — khối chung mọi mẫu (kiểm toán 19c điều kiện 5).
TRUONG_QUYET_DINH = ("tinh_trang_kha_thi", "hanh_dong_chinh", "hanh_dong_kem_theo", "muc_anh_huong", "cap_kiem_chung",
                     "kiem_chung_doc_lap", "nhom_1", "nhom_2")
CO_NHOM_1 = ("a_tham_quyen_cap_khac", "b_anh_huong_nghiem_trong", "c_tranh_luan_anh_huong_cao", "d_vuot_chuyen_mon",
             "tinh_huong_gap")
TRUONG_KHONG_XIN_Y_KIEN = ("ly_do", "can_cu", "nguoi_quyet_dinh", "ngay", "dieu_kien_xem_lai")
TRUONG_SUA_LOI = ("nguyen_nhan", "bien_phap_khac_phuc", "ca_kiem_thu_hoac_quy_tac")
LOAI_PHIEU = ("phan_tich", "sua_loi")
TRUONG_MAU: dict[int, dict[str, tuple[str, ...]]] = {
    1: {"dau": ("van_de", "muc_tieu", "quy_dinh_lien_quan", "dieu_kien", "diem_chua_xac_dinh", "rui_ro",
                "kien_nghi_kiem_tra"), "dong": ()},
    2: {"dau": ("muc_tieu",),
        "dong": ("ma", "yeu_cau_phap_ly", "dieu_kien", "can_cu", "bang_chung_can_co", "hien_trang", "tu_ho_so",
                 "ket_qua_doi_chieu", "khoang_cach", "hanh_dong")},
    3: {"dau": ("pham_vi_ra_soat",),
        "dong": ("ma", "tai_lieu", "tinh_trang", "noi_dung_can_kiem_tra", "van_de", "loai_van_de", "muc_anh_huong",
                 "xu_ly")},
    4: {"dau": ("muc_tieu",),
        "dong": ("ma", "stt", "cong_viec", "can_cu", "loai_can_cu", "dieu_kien_dau_vao", "dau_ra", "phu_thuoc",
                 "chu_the", "trang_thai_thuc_hien", "tu_ho_so", "rui_ro")},
    5: {"dau": ("pham_vi",),
        "dong": ("ma", "rui_ro", "nguyen_nhan", "kha_nang", "muc_anh_huong", "uu_tien", "bien_phap_kiem_soat",
                 "nguoi_xu_ly", "dieu_kien_dong", "trang_thai")},
    6: {"dau": ("doi_tuong_phan_bien",),
        "dong": ("ma", "ket_luan_hoac_phuong_an", "nhom", "lap_luan_phan_bac", "can_cu", "muc_do_manh",
                 "diem_can_kiem_tra", "ket_qua_kiem_tra")},
    7: {"dau": ("su_viec", "thoi_diem_nhan_biet", "nguon_nhan_biet", "moc_thoi_gian", "han_phai_phan_hoi",
                "can_cu_han", "viec_lam_ngay", "ho_so_lien_quan", "nguoi_dau_moi", "nguoi_co_tham_quyen",
                "muc_anh_huong", "de_xuat_tu_van", "thong_tin_con_thieu", "trang_thai"), "dong": ()},
}
# Cột có thang đóng của từng mẫu.
# Sổ tay 5.8 — tám trạng thái thực hiện (kiểm toán 20: bản trước tự đặt 5 giá trị là sai)
TRANG_THAI_THUC_HIEN = ("Chưa bắt đầu", "Đang chuẩn bị", "Đang thực hiện", "Chờ điều kiện", "Chờ cơ quan xử lý",
                        "Hoàn thành", "Có vấn đề", "Không còn cần thực hiện")
TRANG_THAI_THUC_HIEN_KHANG_DINH = ("Hoàn thành",)
TRANG_THAI_THUC_HIEN_XONG = ("Hoàn thành", "Không còn cần thực hiện")
TRANG_THAI_THUC_HIEN_VUONG = ("Chờ điều kiện", "Có vấn đề")   # còn vướng → không THỰC HIỆN
# Sổ tay 7.8 — ưu tiên xử lý; «Chưa đánh giá» + ảnh hưởng Cao/Nghiêm trọng không được hạ dưới «Ưu tiên kiểm tra».
UU_TIEN = ("Theo dõi", "Điều chỉnh", "Ưu tiên kiểm tra", "Xử lý ngay")
UU_TIEN_TOI_THIEU_KHI_CHUA_DANH_GIA = ("Ưu tiên kiểm tra", "Xử lý ngay")
THANG_COT_MAU: dict[int, dict[str, tuple]] = {
    2: {"ket_qua_doi_chieu": KET_QUA_DOI_CHIEU},
    3: {"tinh_trang": TINH_TRANG_TAI_LIEU, "loai_van_de": LOAI_VAN_DE, "muc_anh_huong": MUC_ANH_HUONG},
    4: {"loai_can_cu": LOAI_DIEU_KIEN, "trang_thai_thuc_hien": TRANG_THAI_THUC_HIEN},
    5: {"kha_nang": KHA_NANG, "muc_anh_huong": MUC_ANH_HUONG, "uu_tien": UU_TIEN},
    6: {"nhom": NHOM_PHAN_BIEN, "muc_do_manh": MUC_DO_MANH_TAM},
}
# Giá trị «chưa chốt» của từng mẫu → dòng đó phải có trong du_lieu_con_thieu (P6 bảng, kiểm toán 19b câu 4.3).
GIA_TRI_CHUA_CHOT: dict[int, dict[str, tuple]] = {
    2: {"ket_qua_doi_chieu": ("Chưa xác định", "Có mâu thuẫn")},
    3: {"loai_van_de": ("Chưa phân loại",)},
    5: {"kha_nang": ("Chưa đánh giá",)},
    6: {"muc_do_manh": ("Chưa đánh giá",)},
}

# Cột / trường nội dung cốt lõi không được để trống (kiểm toán 20 câu 2.6).
COT_KHONG_TRONG: dict[int, tuple[str, ...]] = {
    1: ("van_de", "muc_tieu"),
    2: ("yeu_cau_phap_ly", "hien_trang"),
    3: ("tai_lieu", "noi_dung_can_kiem_tra"),
    4: ("cong_viec", "chu_the"),
    5: ("rui_ro", "nguoi_xu_ly"),
    6: ("ket_luan_hoac_phuong_an", "lap_luan_phan_bac"),
    7: ("su_viec", "viec_lam_ngay", "nguoi_co_tham_quyen", "de_xuat_tu_van"),
}
# Mẫu 1 dùng thêm các nhóm của phiếu kiểu cũ (kiem_phieu.TRUONG_PHIEU) — khuôn mau-1.yaml ghi đủ.
TRUONG_MAU_1_CU = ("cau_hoi", "du_kien", "gia_dinh", "suy_luan", "ket_luan")
