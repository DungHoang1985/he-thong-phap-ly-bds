# Báo cáo viết mù B3 (26 ca)

## Cách làm
- Đọc `dac-ta.md`. Tìm thẻ theo trường `doc_id` trong YAML đầu tệp `the/*.md`, lấy `ngay_hieu_luc`, `ngay_het_hieu_luc`, `tinh_trang`, `ngay_kiem_tra`, rồi áp quy tắc V.
- Lấy mọi hàng `tac_dong` trong `sua-doi/*.yaml` của từng văn bản (grep theo tiền tố `doc_id`), gồm cả hàng Chương/Mục/Phụ lục/PRE.
- Đọc toàn văn trong `van-ban/` để kiểm nút có thật (Điều, khoản, điểm, Phụ lục) và xác định Điều nằm trong Chương/Mục nào (đối chiếu dòng tiêu đề "Chương", "Mục", "Điều N.").
- Áp quy tắc N theo thứ tự; lập hai danh sách theo ngày X, bỏ phần tử trùng ba phần, sắp xếp tăng dần.
- Chỉ dùng Python để kiểm JSON hợp lệ (đếm 26 ca), không dùng để tính đáp án.

## Ca khó hoặc cần lưu ý
- **B3-18** (ND19::D23::K1): phải đọc toàn văn để thấy Điều 23 nằm trong Mục 4 Chương IV (Điều 22–24). Hàng bãi bỏ Mục 4 có hiệu lực → "đã bãi bỏ" dù không có hàng nào nêu Điều 23.
- **B3-11, B3-13, B3-14** (L58): Điều 18 và Điều 24 nằm trong Mục 1 Chương II. Hàng "bổ sung" Mục 1 (Điều 36a) thuộc phạm vi nên vào danh sách. B3-14: hàng bãi bỏ chỉ nằm ở con cháu (điểm c khoản 7), nên không xếp "đã bãi bỏ". Có hàng bổ sung chính khoản 7, nên xếp "sửa một phần".
- **B3-24** (L143::PL-IV): ghi chú của hàng nói Phụ lục "chưa dựng nút riêng", nhưng toàn văn có "PHỤ LỤC IV". Theo đặc tả, tôi coi nút là có thật → "đã sửa đổi".
- **B3-02, B3-19** (L59::D25): có ba hàng trên D25 (một bổ sung, hai sửa đổi). Hai hàng sửa đổi trùng ba phần nên chỉ ghi một lần.
- **B3-26** (L61): có thẻ nhưng không có toàn văn → co_nut false, nhưng tình trạng văn bản vẫn là "hết hiệu lực" (theo V2).

## Mâu thuẫn và giới hạn thấy được
1. **Thẻ L59 dùng tình trạng hiện tại cho ngày đã qua** (B3-02, B3-03, B3-06). Thẻ ghi "hết hiệu lực một phần" (kiểm 2026-10-27). Quy tắc V4 áp tình trạng này cho cả X = 2024-07-15, trong khi các hàng sửa của Luật 76/2025 chỉ có hiệu lực từ 2025-07-01. Tại 2024-07-15, tình trạng này có thể chưa đúng (thẻ không cho biết ngày bắt đầu hết hiệu lực một phần). Đây là giới hạn của quy tắc V, không phải lỗi ca.
2. **L143 Phụ lục IV và Điều 7 có ngày hiệu lực riêng**: thẻ ghi 01/7/2026, trong khi thẻ cả văn bản ghi 01/3/2026. Quy tắc chưa xét hiệu lực riêng từng phần (đặc tả đã ghi đây là giới hạn đã biết). B3-24 không bị ảnh hưởng vì X = 2027-06-01.
3. **L27 Điều 197 khoản 1**: nguyên văn ghi hiệu lực từ 01/01/2025, còn thẻ ghi `ngay_hieu_luc` 2024-08-01, theo bản đã sửa của Luật 43/2024. Hai nguồn khớp nhau nếu tính cả sửa đổi; cần lưu ý khi đọc riêng toàn văn. Tương tự, thẻ L31 ghi 2024-08-01.
4. **Ghi chú hàng PL-IV** ("chưa dựng nút riêng") lệch với toàn văn (Phụ lục IV có thật).
5. **Không thấy hàng trỏ tới nút không có** trong các văn bản thuộc 26 ca. Các nút trong bảng mà tôi đã kiểm đều có trong toàn văn: L31 D251 K2, D67 K4 điểm a, D67 K1 điểm a, D182 K4 điểm a, D66 K4; L59 D25, D26 K3; L27 D197 K1, D33 K3 điểm b; L58 D18 K7 điểm c, D24; L67 D12 K2 điểm h; L135 D88 K1, K2; L143 D6, D6 K1, PL-IV; ND19 CH-IV Mục 4.
6. Hàng `L58-2024-QH15::D60::K1` ("bãi bỏ số «24,»") chỉ dẫn chiếu tới Điều 24, không thuộc phạm vi của D24 theo quy tắc cha, con. Tôi không đưa hàng này vào B3-11 và B3-13.
