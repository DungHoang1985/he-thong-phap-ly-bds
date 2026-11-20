# Báo cáo viết mù bộ 19 ca HLR (L7)

Người viết: tác tử viết mù L7 · ngày làm: 2026-11-20.

## Cách đã làm
1. Đọc `DAC-TA.md` và `DAC-TA-B3.md` (quy tắc V, NR 1–10, cách chọn dòng áp / dòng liên quan).
2. Quy tắc V từ thẻ:
   - `the/31-2024-QH15.md`: `ngay_hieu_luc` 2024-08-01, không có ngày hết, `tinh_trang` «còn hiệu lực», `ngay_kiem_tra` 2026-10-31 → «chưa hiệu lực» khi X < 2024-08-01, «còn hiệu lực» khi X ≥ 2024-08-01.
   - `the/58-2024-QH15.md`: `ngay_hieu_luc` 2025-01-01, «còn hiệu lực», có `ngay_kiem_tra` → tại 2026-11-03 «còn hiệu lực».
3. Bảng sửa đổi: tìm chữ (Grep) mọi hàng `nut: "L31-2024-QH15…"` và `nut: "L58-2024-QH15…"` trong cả 10 tệp `sua-doi/`. Hàng của Luật 31 chỉ có ở 43/2024, 47/2024, 58/2024, 146/2025; không có hàng nào ở cấp Chương hoặc Mục của Luật 31. Hàng của Luật 58 chỉ có ở 90/2025 (có hai hàng cấp Mục: CH-II::SEC-1, CH-II::SEC-2).
4. Toàn văn: xác định nút có thật và cha con. Luật 31: Điều 1–260; Chương XIII gồm Điều 171–222 (Mục 1: 171–175, Mục 2: 176–222); Điều 60 thuộc Chương V (không có Mục); Điều 248, 251 thuộc Mục 1, Điều 252 thuộc Mục 2 Chương XVI. Luật 58: Điều 24 thuộc Mục 1 Chương II.
5. Bảng hiệu lực riêng: chỉ có tệp cho 31/2024 (6 dòng); 58/2024 không có tệp → không có dòng áp.
6. Từng ca: xét lần lượt NR1 → NR10, dừng ở quy tắc đầu tiên khớp; hai danh sách sửa đổi tính như B3, độc lập với bảng hiệu lực riêng. Chỉ chạy máy để kiểm JSON hợp lệ, không dùng máy để tính đáp án.

## Kết quả
| Mã ca | Ngày | Nút | Văn bản | Nút | Quy tắc |
|---|---|---|---|---|---|
| HLR-01 | 2024-03-15 | D190 | chưa hiệu lực | điều khoản chưa hiệu lực | NR4b |
| HLR-02 | 2024-04-01 | D190 | chưa hiệu lực | nguyên văn | NR4d → NR10 |
| HLR-03 | 2024-03-31 | D190::K1 | chưa hiệu lực | điều khoản chưa hiệu lực | NR4b (dòng của Điều 190) |
| HLR-04 | 2024-05-15 | D190::K2::P-c | chưa hiệu lực | nguyên văn | NR4d → NR10 |
| HLR-05 | 2025-08-01 | D190::K2::P-c | còn hiệu lực | sửa một phần | NR4d → NR8 |
| HLR-06 | 2024-05-15 | D248 | chưa hiệu lực | nguyên văn | NR4d → NR10 |
| HLR-07 | 2024-05-15 | D248::K1 | chưa hiệu lực | nguyên văn | NR4d → NR10 |
| HLR-08 | 2024-05-15 | D248::K2 | chưa hiệu lực | điều khoản chưa hiệu lực | NR4b (dòng riêng khoản 2 thắng) |
| HLR-09 | 2024-06-01 | D248::K2 | chưa hiệu lực | nguyên văn | NR4d → NR10 |
| HLR-10 | 2026-11-20 | D60::K9 | còn hiệu lực | CHƯA ĐỦ CƠ SỞ | NR4a |
| HLR-11 | 2026-11-20 | D60 | còn hiệu lực | nguyên văn | NR10 |
| HLR-12 | 2024-09-01 | D182::K4::P-a | còn hiệu lực | điều khoản chưa hiệu lực | NR4b |
| HLR-13 | 2026-01-01 | D182::K4::P-a | còn hiệu lực | đã bãi bỏ | NR4d → NR6 |
| HLR-14 | 2025-12-31 | D251::K2 | còn hiệu lực | đã sửa đổi | NR4d → NR7 |
| HLR-15 | 2026-01-01 | D251::K2 | còn hiệu lực | điều khoản hết hiệu lực | NR4c |
| HLR-16 | 2024-05-15 | D252 | chưa hiệu lực | văn bản chưa hiệu lực | NR5 |
| HLR-17 | 2024-05-15 | CH-XIII | chưa hiệu lực | văn bản chưa hiệu lực | NR5 |
| HLR-18 | 2024-05-15 | D999 | chưa hiệu lực | CHƯA ĐỦ CƠ SỞ | NR1 |
| HLR-19 | 2026-11-03 | L58::D24 | còn hiệu lực | đã bãi bỏ | NR6 |

## Ca khó
- **HLR-03**: hàng sửa đổi D190::K2::P-c nằm ở nhánh khoản 2, không phải tổ tiên hay con cháu của khoản 1 → không thuộc phạm vi; hai danh sách rỗng dù Điều 190 có hàng.
- **HLR-15**: NR4c dừng trước NR7, nên tình trạng là «điều khoản hết hiệu lực» dù hàng sửa đổi 43/2024 vẫn có hiệu lực và vẫn ghi ở `sua_doi_ap_dung`.
- **HLR-17**: phải xác định đủ Điều trong Chương XIII (171–222) để gom 6 hàng con cháu và 2 dòng liên quan (D182, D190); D248, D251, D60 nằm ngoài Chương XIII.
- **HLR-19**: phải xác định Điều 24 ở Mục 1 (không phải Mục 2) Chương II để đưa hàng CH-II::SEC-1 (bổ sung Điều 36a) vào `sua_doi_ap_dung` và loại hàng CH-II::SEC-2.
- Các ca đúng ngày biên (HLR-02, 09, 13, 15): áp «≤ X» tính cả ngày X cho cả ngày hiệu lực lẫn ngày hết.

## Chỗ đặc tả mơ hồ và cách đã hiểu
1. **«Tổ tiên gần nhất» với Chương, Mục**: hiểu là tính cả Mục, Chương (theo «Chương ⊃ Mục ⊃ Điều ⊃ khoản ⊃ điểm»). Bộ ca không bị ảnh hưởng vì bảng không có dòng cấp Chương, Mục.
2. **NR4d «bỏ qua quy tắc 5»** khi văn bản đã «còn hiệu lực»: NR5 vốn không khớp, nên không đổi kết quả (HLR-05, 13, 14).
3. **`hieu_luc_rieng_lien_quan` của Chương** (HLR-17): hiểu là mọi dòng có `nut` là con cháu ở bất kỳ cấp nào (Điều 182, Điều 190), không chỉ con trực tiếp.
4. **Danh sách sửa đổi khi nút «điều khoản chưa / hết hiệu lực»**: đặc tả nói «như B3, không phụ thuộc bảng hiệu lực riêng» → vẫn liệt kê đủ (HLR-01, 12, 15).
5. **Văn bản không có tệp hiệu lực riêng** (58/2024): hiểu là không có dòng áp, `hieu_luc_rieng_ap` = "" và đi theo quy tắc B3.
6. **Dòng áp có `ngay_hieu_luc` trống nhưng văn bản đã còn hiệu lực** (HLR-10): NR4a đứng trước mọi xét khác → CHƯA ĐỦ CƠ SỞ.

## Mâu thuẫn, điểm lưu ý giữa thẻ, bảng và toàn văn
- **Toàn văn Điều 252 khoản 1 ghi hiệu lực từ 01/01/2025**, còn thẻ 31/2024 ghi `ngay_hieu_luc` 2024-08-01. Không phải mâu thuẫn quy tắc: toàn văn là bản gốc, bảng 43/2024 có hàng sửa đổi D252::K1 (2024-08-01), và ghi chú đầu tệp hiệu lực riêng cũng nói khoản 1 đã được Luật 43/2024 sửa. Quy tắc V chỉ đọc thẻ, nên dùng 2024-08-01.
- Câu «Khoản 9 Điều 60 … có hiệu lực thi hành từ ngày Nghị quyết số 61/2022/QH15 hết hiệu lực» trong toàn văn là đoạn không đánh số, nằm ngay sau khoản 3 Điều 252. Hiểu là thuộc khoản 3, khớp `can_cu` D252::K3 của dòng D60::K9.
- Mọi `nut` trong bảng hiệu lực riêng (D190, D248, D60::K9, D248::K2, D182, D251) và mọi hàng sửa đổi dùng trong các ca đều có nút tương ứng trong toàn văn. **Không thấy dòng hay hàng nào trỏ tới nút không có.**
- Các dòng D248::K2, D182, D251 ghi «GIẢ ĐỊNH»; `can_cu` của D182 và D251 là D252::K1, nhưng khoản 1 chỉ nêu ngày chung, không nêu ngày riêng cho hai Điều này. Đúng như bảng tự nói (dữ liệu kiểm thử), đã tính đúng theo bảng.
- Thẻ 31/2024 ghi `bi_sua_doi_boi` gồm nhiều luật (71, 84, 93, 95, 116, 130, 142, 147/2025) không có bảng trong `sua-doi/` → nếu các luật đó sửa các nút trong bộ ca thì đáp án sẽ thiếu hàng. Ngoài phạm vi nguồn được giao; ghi để người duyệt biết.
- Thẻ 58/2024 ghi `bi_sua_doi_boi` có 135/2025/QH15, nhưng `sua-doi/` không có bảng 135/2025 → không có hàng nào của 135/2025 cho Điều 24.
