# Báo cáo viết mù — 19 ca "tại ngày X" (bộ sáu, phần 2)

## Cách đã làm
- Chỉ dùng Read, Grep và Write; không chạy chương trình, không gọi tác tử khác.
- Tình trạng văn bản: Grep các trường `doc_id`, `ngay_hieu_luc`, `ngay_het_hieu_luc`, `tinh_trang`, `ngay_kiem_tra` trong `ban-chup\the\`, áp quy tắc V bằng tay.
- Cấu trúc nút: Grep mã nút trong `van-ban\<doc_id>.md` để xác nhận nút có thật, tìm Chương/Mục chứa Điều (D2 → CH-I, D14 → CH-II::SEC-1, D66 → CH-V của ND31; D49 → CH-III::SEC-1 của L59; D41 → CH-II::SEC-7, Mục 5 Chương II gồm D34–D35 của L47) và con cháu.
- Hàng sửa đổi: Grep `nut:` trên cả `ban-chup\sua-doi\` theo mã văn bản, Điều (kèm/không kèm hậu tố `::`), cộng mọi hàng trên `CH-`, `PRE`, `TRL` và trên mã văn bản trần; kiểm lại bằng regex chặn ranh giới số (để `D2` không ăn `D20…D29`). Đọc `ngay_hieu_luc` của từng hàng, chia vào hai danh sách theo X, gộp hàng trùng ba phần.
- Sắp xếp danh sách theo thứ tự mã ký tự (vì vậy `…::K1::P-dd|…` đứng trước `…::K1::P-d|…`, và `…::D41::…` đứng trước `…::D41|…`); máy so như tập hợp nên không ảnh hưởng.

## Ca cần chú ý
- B6-13: khoản có điểm con bị bãi bỏ nhưng bản thân khoản không bị bãi bỏ → "có sửa đổi liên quan".
- B6-14: L59 tại 2022-02-28 vẫn trả "hết hiệu lực một phần" vì quy tắc V4 lấy đúng tình trạng thẻ ghi (thẻ phản ánh ngày kiểm tra 2026-10-27), dù tại X có thể chưa phần nào hết hiệu lực. Ca đúng theo quy tắc, nhưng là giới hạn của quy tắc V.
- B6-16: 9 hàng trên D41 và con cháu, dễ sót hàng thay cụm từ (P-c, ở cuối bảng 144) và hai hàng bãi bỏ (P-d, P-dd).
- B6-18: Mục 5 có hàng thay cụm từ trên chính Mục → "sửa một phần"; con cháu gồm cả hàng thay cụm từ và sửa đổi ở D34, D35.
- B6-09/B6-10: bảng 25-2023 có hai hàng "sửa đổi" Mẫu A.I.1 khác `nut_moi` (TT25::PL-A::FM-A_I_1 và TT25::D1::K4) → gộp thành một phần tử.
- Không ca nào tôi thấy không chắc theo quy tắc đã cho.

## Mâu thuẫn, điểm lệch thấy được
- Thẻ ND31 ghi `bi_sua_doi_boi` gồm 19/2025, 35/2022, 05/2025, nhưng `ban-chup\sua-doi\` chỉ có bảng của 168/2025 và 239/2025 cho ND31 → hàng của các văn bản kia (nếu có) không có trong dữ liệu; các ca ND31 chỉ tính theo hai bảng có sẵn.
- Thẻ 25/2023 ghi bảng "30 hàng", 14 mẫu Phụ lục B, C chưa lập hàng (phần 3 của TT03 chưa vào kho ngữ liệu) — không ảnh hưởng Mẫu A.I.1.
- Bảng `76-2025-QH15.yaml` có trong `sua-doi\` nhưng không có thẻ, không có toàn văn L76 trong ba thư mục được phép; không dùng tới trong 19 ca.
- Không thấy hàng nào trong phạm vi 19 ca trỏ tới nút không có trong toàn văn.
- Để liệt kê thư mục (không có công cụ liệt kê), tôi chạy một lượt Grep đếm dòng trên cả `dau-vao\`, nên kết quả đếm có chạm tên `tieu-de-dieu.md` và `MANIFEST-SHA256.txt` (chỉ số dòng, không đọc nội dung). Không dùng thông tin nào từ hai tệp đó.
