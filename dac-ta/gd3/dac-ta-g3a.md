# ĐẶC TẢ G3A — khung máy GĐ3 (hồ sơ dự án, bản đồ điều kiện, phiếu Mẫu 1–7)

Lập 14/12/2026 theo kế hoạch `ke-hoach-G3A.md` bản 3 (duyệt theo ủy quyền, kiểm toán Gemini 19c ĐẠT CÓ ĐIỀU KIỆN).
**Bản nháp** — quy tắc mã và lược đồ chỉ cấp mã cho tệp mẫu vùng giả định; **khóa khi mở GĐ3** sau khi anh Dũng chốt.
Nguồn thang giá trị: Sổ tay AI v1.3 (mục ghi trong `scripts/luoc_do_gd3.py`). Phụ lục A là bảng chữ cho người đọc;
`tests/test_luoc_do_gd3.py` tách bảng đó và so hai chiều với hằng số trong mã (T1).

## 1. Quy tắc mã (K1) — `ids.kiem_ma_gd3`
- Không dùng `::` (chỉ dành cho mã nút văn bản pháp luật). Mã gốc `[A-Z][A-Z0-9]{1,15}`, không được trùng phân đoạn mã nút
  (`D1`, `K1`, `T1`, `P`, `PA`, `PL`, `PRE`, `TRL`, `SEC`, `CH…`, `FM`); số ≥ 3 chữ số.
- Bốn dạng: `HS-GDH01`, `BD-LC1`, `DH-LC1` · `HS-GDH01-TL001` (tài liệu), `-DK001` (dữ kiện), `-TT001` (trạng thái),
  `BD-LC1-DKN001` (điều kiện), `DH-LC1-B001` (bước) · `TH-G3-001` (tình huống) · `PT-<yyyymmdd>-<số>` (phiếu; ngày lập,
  phải là ngày lịch). Mã bất biến: đổi giá trị → mã mới, `thay_the` trỏ mã cũ. Tiền tố HS, BD, DH, TH, PT cấm làm mã loại
  văn bản (kiểm lúc nạp `ids.py`). Trùng mã giữa các tệp `du-lieu-gd3/` → lỗi VG5.

## 2. Hồ sơ dự án, bản đồ (K2) — `scripts/kiem_ho_so.py`
Mã kiểm: HS1 cấu trúc, HS2 tài liệu (bậc cố định theo loại, hình thức bản, hiệu lực tài liệu, xác thực bậc 4–5),
HS3 nguồn dữ kiện theo trạng thái xác nhận (đúng một nguồn chính; không bản nháp; dữ kiện đối chọi cùng nội dung cùng phạm
vi), HS4 tin cậy (điều kiện CẦN cho «Cao» theo Sổ tay 3.6, không ép ghi «Cao»; «Thấp» bắt buộc khi bậc 6–7, chỉ lời nói,
mâu thuẫn, thiếu dữ liệu; nhận định AI có cấp yêu cầu 7.6), HS5 trạng thái kế thừa (khẳng định chỉ từ dữ kiện đã xác nhận;
thời điểm; phạm vi), HS6 thay thế. BD1–BD5: cấu trúc, căn cứ «Bắt buộc pháp lý» là mã nút; ba loại kia được dẫn căn cứ
(mã nút, mã tài liệu, mã điều kiện) kèm `co_so`; mã nút ở `can_cu` và `tham_chieu` kiểm có thật và hiệu lực tại
`ap_dung_tu`, `ap_dung_den − 1 ngày`, và `ngay_lap` chỉ khi điều kiện `hieu_luc`, không có `ap_dung_den`, `ngay_lap ≥
ap_dung_tu`; phụ thuộc không vòng, một cặp không vừa song song vừa có hướng; duyệt chỉ người điền. DH1: bước có `thu_tu`
không trùng, chủ đề thuộc danh mục thư viện, văn bản có thật, `chi_dieu_huong: true`.

## 3. Dấu vết (K3) — `scripts/dau_vet.py`
Băm `tra_cuu.tai_ngay(..., kem_chu=True, rieng=…, hom_nay=ngày hỏi)` bỏ `nhac_kiem_tra`; băm tệp hồ sơ, bản đồ (chuẩn hóa
xuống dòng); phiên bản Sổ tay; commit, cây sạch. P8 ở `kiem_phieu_gd3.py`.

## 4. Phiếu Mẫu 1–7 và 12 nguyên tắc (K4, K5) — `scripts/kiem_phieu_gd3.py`
Phiếu GĐ3 = có `mau` hoặc `dau_vet`, hoặc mã `PT-<yyyymmdd>-<số>`; phiếu cũ (`PT-TEST-01`) giữ hành vi cũ. Mã kiểm P1–P8,
Q1, Q7, Q8, Q9, Q11, Q12 — bảng ở docstring tệp. Ma trận: `du-lieu-gd3/cong-khai/ma-tran-12-nguyen-tac.yaml` (12/12 dòng có
vế máy chạy thật). Khuôn mẫu: `du-lieu-gd3/cong-khai/mau/mau-N.yaml` (sinh từ hằng số). Mẫu 6 «mức độ mạnh»: thang tạm,
đề xuất phiếu Sổ tay (câu mở 59).

## 5. Bộ tình huống (K6) — `scripts/kiem_tinh_huong.py`
`--dang` (G3A: kiểm dạng, ca âm, ca bẫy, `mau_dang: true`, người duyệt trống) và `--khoa` (G3B: khóa băm, người duyệt do
người điền, không trùng Dự án H). Mã TH1–TH14 ở docstring.

## 6. Ba vùng (K7)
`du-lieu-gd3/cong-khai/` (mẫu, ma trận, bản đồ — chỉ mã nút), `du-lieu-gd3/gia-dinh/` (hồ sơ, phiếu, tình huống giả định);
vùng thật ngoài mã nguồn và kho. Quét toàn cây (`kiem_ho_so.py --tat-ca`): VG1 vùng, VG2 tệp lạ, VG3 trùng ≥ 12 từ hồ sơ nền
Dự án H (không đọc được → lỗi), VG4 chép ≥ 30 từ nguyên văn kho ngữ liệu (sau chuẩn hóa dãy từ; `doan_trich_goc` ≤ 60 từ),
VG5 trùng mã. A5 (`kiem_bao_mat.py`) vẫn quét thư mục này.

## 7. Để lại cho G3B, mở GĐ3
Bản đồ điều kiện thật lát cắt 1 (anh duyệt từng điều kiện), bộ tình huống viết mù + anh duyệt đáp án, khóa quy tắc mã,
tiêu chí cổng GĐ3 (`--gd 3`) — lập và kiểm toán khi mở GĐ3.

## Phụ lục A — thang giá trị và trường (bảng chữ, máy đối chiếu hai chiều)

| Hằng số | Giá trị (thứ tự giữ nguyên) |
|---|---|
| `TRANG_THAI_XAC_NHAN` | Đã xác nhận · Chưa xác nhận · Thiếu dữ liệu · Có mâu thuẫn · Cần kiểm tra nguồn |
| `MUC_TIN_CAY` | Cao · Trung bình · Thấp |
| `MUC_CO_SO` | Đủ cơ sở · Chưa đủ cơ sở · Có tranh luận |
| `LOAI_TAI_LIEU` | vbqppl=1 · van_ban_hanh_chinh=2 · ho_so_phap_ly_du_an=3 · huong_dan_trao_doi=4 · bao_cao_noi_bo=5 · y_kien_tu_van=6 · nguon_thu_cap=7 |
| `ANH_HUONG_CAP_3` | Cao · Nghiêm trọng |
| `CAP_KIEM_CHUNG` | 1 · 2 · 3 |
| `COT_KHONG_TRONG` | 1=van_de/muc_tieu · 2=yeu_cau_phap_ly/hien_trang · 3=tai_lieu/noi_dung_can_kiem_tra · 4=cong_viec/chu_the · 5=rui_ro/nguoi_xu_ly · 6=ket_luan_hoac_phuong_an/lap_luan_phan_bac · 7=su_viec/viec_lam_ngay/nguoi_co_tham_quyen/de_xuat_tu_van |
| `CO_NHOM_1` | a_tham_quyen_cap_khac · b_anh_huong_nghiem_trong · c_tranh_luan_anh_huong_cao · d_vuot_chuyen_mon · tinh_huong_gap |
| `DAU_CHUNG` | ma · mau · ngay_hoi · ho_so · nguoi_lap · nguoi_quyet_dinh · du_lieu_con_thieu · dau_vet · quyet_dinh |
| `GIA_TRI_CHUA_CHOT` | 2=ket_qua_doi_chieu:Chưa xác định/Có mâu thuẫn · 3=loai_van_de:Chưa phân loại · 5=kha_nang:Chưa đánh giá · 6=muc_do_manh:Chưa đánh giá |
| `GIA_TRI_TRANG_THAI` | Đã có · Chưa có · Đang thực hiện · Thiếu dữ liệu · Có mâu thuẫn · Chưa xác định |
| `GIA_TRI_TRANG_THAI_KHANG_DINH` | Đã có · Chưa có · Đang thực hiện |
| `HANH_DONG` | CHUYỂN CẤP · TẠM DỪNG · BỔ SUNG · THỰC HIỆN |
| `HIEU_LUC_CHO_CAO` | Còn hiệu lực · Hết hiệu lực một phần · Bị sửa đổi |
| `HINH_THUC_BAN` | Bản gốc · Bản sao y · Bản chụp · Bản nháp |
| `KET_QUA_DOI_CHIEU` | Đã đáp ứng · Chưa đáp ứng · Chưa xác định · Có mâu thuẫn |
| `KHA_NANG` | Thấp · Trung bình · Cao · Chưa đánh giá |
| `LOAI_CA_TINH_HUONG` | thuong · am_chua_du_co_so · bay |
| `LOAI_DIEU_KIEN` | Bắt buộc pháp lý · Điều kiện thực tế · Khuyến nghị quản trị · Kinh nghiệm thực tiễn |
| `LOAI_PHIEU` | phan_tich · sua_loi |
| `LOAI_PHU_THUOC` | Phụ thuộc bắt buộc · Phụ thuộc điều kiện · Phụ thuộc một phần · Song song |
| `LOAI_VAN_DE` | Thiếu tài liệu · Sai dữ liệu · Mâu thuẫn tài liệu · Vấn đề pháp lý · Vấn đề trình tự, thực hiện · Chưa phân loại |
| `MUC_ANH_HUONG` | Thấp · Trung bình · Cao · Nghiêm trọng |
| `MUC_DO_MANH_TAM` | Mạnh · Trung bình · Yếu · Chưa đánh giá |
| `NHOM_PHAN_BIEN` | Nguồn · Phạm vi · Điều kiện · Ngoại lệ · Cách hiểu · Phía đối lập |
| `NHOM_TRANG_THAI` | DAU_TU=đầu tư · DOANH_NGHIEP=doanh nghiệp, chủ thể · QUY_HOACH=quy hoạch · DAT_DAI=đất đai · GPMB=giải phóng mặt bằng · TAI_CHINH_DAT=tài chính đất đai · XAY_DUNG=xây dựng · KINH_DOANH=kinh doanh · NHA_O=nhà ở · MOI_TRUONG=môi trường · HA_TANG=hạ tầng · HOP_DONG=hợp đồng · NGHIA_VU_DAC_THU=nghĩa vụ đặc thù |
| `TEN_MAY` | claude · gpt · chatgpt · gemini · antigravity · codex · llm · chatbot · copilot · grok · llama · mistral · deepseek · qwen · sonnet · opus · haiku · fable · gemma · openai · anthropic |
| `TEN_MAY_CHUNG` | ai · máy · may · bot · model · assistant · agent · mô hình · trợ lý ảo · tác tử · trí tuệ nhân tạo |
| `THANG_COT_MAU` | 2=ket_qua_doi_chieu:KET_QUA_DOI_CHIEU · 3=tinh_trang:TINH_TRANG_TAI_LIEU; loai_van_de:LOAI_VAN_DE; muc_anh_huong:MUC_ANH_HUONG · 4=loai_can_cu:LOAI_DIEU_KIEN; trang_thai_thuc_hien:TRANG_THAI_THUC_HIEN · 5=kha_nang:KHA_NANG; muc_anh_huong:MUC_ANH_HUONG; uu_tien:UU_TIEN · 6=nhom:NHOM_PHAN_BIEN; muc_do_manh:MUC_DO_MANH_TAM |
| `THU_MUC_VUNG` | cong-khai=du-lieu-gd3/cong-khai · gia-dinh=du-lieu-gd3/gia-dinh |
| `TINH_TRANG_HIEU_LUC_TAI_LIEU` | Còn hiệu lực · Hết hiệu lực một phần · Bị sửa đổi · Bị thay thế · Bị hủy · Hết hiệu lực · Chưa kiểm |
| `TINH_TRANG_KHA_THI` | Có thể thực hiện · Có thể thực hiện nhưng phải đáp ứng điều kiện · Chưa thể thực hiện · Cần chuyển cấp |
| `TINH_TRANG_TAI_LIEU` | Có trong hồ sơ · Chưa tìm thấy · Xác nhận không có |
| `TRANG_THAI_DIEU_KIEN` | hieu_luc · ngung_ap_dung |
| `TRANG_THAI_DUYET` | nhap · da_duyet |
| `TRANG_THAI_THUC_HIEN` | Chưa bắt đầu · Đang chuẩn bị · Đang thực hiện · Chờ điều kiện · Chờ cơ quan xử lý · Hoàn thành · Có vấn đề · Không còn cần thực hiện |
| `TRANG_THAI_THUC_HIEN_KHANG_DINH` | Hoàn thành |
| `TRANG_THAI_THUC_HIEN_VUONG` | Chờ điều kiện · Có vấn đề |
| `TRANG_THAI_THUC_HIEN_XONG` | Hoàn thành · Không còn cần thực hiện |
| `TRUONG_KHONG_XIN_Y_KIEN` | ly_do · can_cu · nguoi_quyet_dinh · ngay · dieu_kien_xem_lai |
| `TRUONG_MAU_1_CU` | cau_hoi · du_kien · gia_dinh · suy_luan · ket_luan |
| `TRUONG_QUYET_DINH` | tinh_trang_kha_thi · hanh_dong_chinh · hanh_dong_kem_theo · muc_anh_huong · cap_kiem_chung · kiem_chung_doc_lap · nhom_1 · nhom_2 |
| `TRUONG_SUA_LOI` | nguyen_nhan · bien_phap_khac_phuc · ca_kiem_thu_hoac_quy_tac |
| `UU_TIEN` | Theo dõi · Điều chỉnh · Ưu tiên kiểm tra · Xử lý ngay |
| `UU_TIEN_TOI_THIEU_KHI_CHUA_DANH_GIA` | Ưu tiên kiểm tra · Xử lý ngay |
| `VUNG` | cong-khai · gia-dinh · that |

| Mẫu | Phần đầu riêng | Cột bảng |
|---|---|---|
| 1 | van_de · muc_tieu · quy_dinh_lien_quan · dieu_kien · diem_chua_xac_dinh · rui_ro · kien_nghi_kiem_tra | — |
| 2 | muc_tieu | ma · yeu_cau_phap_ly · dieu_kien · can_cu · bang_chung_can_co · hien_trang · tu_ho_so · ket_qua_doi_chieu · khoang_cach · hanh_dong |
| 3 | pham_vi_ra_soat | ma · tai_lieu · tinh_trang · noi_dung_can_kiem_tra · van_de · loai_van_de · muc_anh_huong · xu_ly |
| 4 | muc_tieu | ma · stt · cong_viec · can_cu · loai_can_cu · dieu_kien_dau_vao · dau_ra · phu_thuoc · chu_the · trang_thai_thuc_hien · tu_ho_so · rui_ro |
| 5 | pham_vi | ma · rui_ro · nguyen_nhan · kha_nang · muc_anh_huong · uu_tien · bien_phap_kiem_soat · nguoi_xu_ly · dieu_kien_dong · trang_thai |
| 6 | doi_tuong_phan_bien | ma · ket_luan_hoac_phuong_an · nhom · lap_luan_phan_bac · can_cu · muc_do_manh · diem_can_kiem_tra · ket_qua_kiem_tra |
| 7 | su_viec · thoi_diem_nhan_biet · nguon_nhan_biet · moc_thoi_gian · han_phai_phan_hoi · can_cu_han · viec_lam_ngay · ho_so_lien_quan · nguoi_dau_moi · nguoi_co_tham_quyen · muc_anh_huong · de_xuat_tu_van · thong_tin_con_thieu · trang_thai | — |
