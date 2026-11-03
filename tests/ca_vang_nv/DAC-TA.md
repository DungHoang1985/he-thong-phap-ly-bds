# Đặc tả viết mù 22 ca vàng thay ca ngữ cảnh tự đặt (câu mở 8, GĐ2b, L6d)

Lập 03/11/2026. Anh Dũng chọn: viết 22 ca mới, giữ nguyên 22 ca cũ, đánh dấu ca cũ (không sửa).

## Vì sao
22 ca cũ trong `22-ca-cu.json` (20 ca NOT_A_CITATION, 2 ca VALIDATED nhiều đích) có câu ngữ cảnh **tự đặt**, không có nguyên văn trong văn bản. Mỗi ca mới thay một ca cũ: **cùng loại, cùng tình huống kiểm**, nhưng câu ngữ cảnh chép **nguyên văn** từ văn bản thật.

## Bạn được đọc gì
Chỉ các tệp trong thư mục này: `DAC-TA.md`, `v21-muc6.md` (bảng trạng thái dẫn chiếu), `quy-tac-quyet-dinh.md` (các quyết định làm rõ), `22-ca-cu.json`, `toan-van/*.txt`.
**Không** đọc bất cứ gì trong `D:\he-thong-phap-ly-bds\ma-nguon\` hay nơi khác (mã, `data/citations/`, báo cáo máy). Đáp án phải đến từ việc đọc văn bản.

## Tệp toàn văn
`toan-van/00-DANH-SACH.txt`: mã văn bản, loại, số hiệu, tên — đây là **toàn bộ văn bản trong hệ thống** (kho ngữ liệu). Văn bản không có trong danh sách là "ngoài hệ thống".
`toan-van/<mã>.txt`: mỗi dòng `MÃ_NÚT <tab> [khoi N] <tab> chữ`. Mã nút: `<mã văn bản>::D<số điều>::K<số khoản>::P-<chữ điểm>` (điểm đ là `P-dd`); `PRE` phần mở đầu, `TRL` phần cuối, `CH-…` chương, `PL-…` phụ lục, `FM-…` mẫu. Dòng có `bang` là chữ trong ô bảng — **không dùng ô bảng** cho ca mới.

## Yêu cầu từng ca
1. `context_sentence`: chép **nguyên văn từng ký tự** một đoạn liên tục trong chữ của một dòng (một câu hoặc cả dòng), không sửa dấu, không nối hai dòng.
2. `source_node`: đúng mã nút của dòng đó; `source_doc` là phần trước `::`.
3. `span` = `mention_text`: cụm chữ nằm nguyên văn trong `context_sentence`.
4. Ca thay ca NOT_A_CITATION: span là cụm **trông giống** dẫn chiếu nhưng không phải (như ca cũ: "Điều kiện…", "điều chỉnh…", "địa điểm…", "khoản tiền…", "thời điểm", "Điều lệ công ty"…). Ưu tiên đúng cụm của ca cũ; không có thì cụm cùng kiểu. `expected_status` NOT_A_CITATION, `expected_targets` [], `reason` giữ như ca cũ (`non_citation_term` hoặc `explicit_exclusion`).
5. Ca thay GOLD-SDD-032: một cụm nhiều điểm của một khoản ("các điểm a, b và c khoản 1 Điều này" hoặc tương tự) → VALIDATED, đích là từng điểm, mọi đích phải có thật trong tệp toàn văn.
6. Ca thay GOLD-POS-041: một cụm gồm dẫn chiếu trong cùng văn bản **và** dẫn chiếu sang văn bản khác có trong hệ thống → VALIDATED, mọi đích có thật. Văn bản đích nêu bằng tên không số hiệu thì hiểu theo dòng "Căn cứ" của văn bản nguồn (xem `quy-tac-quyet-dinh.md`); không chắc thì chọn câu khác.
7. Rải nguồn: ít nhất **8 văn bản khác nhau**, không quá 4 ca một văn bản; không hai ca cùng `source_node`; không trùng câu ngữ cảnh với ca cũ.
8. `split` giữ như ca cũ. `id`: `GOLD-NV-001` … `GOLD-NV-022` theo thứ tự ca cũ; thêm trường `thay_cho` = mã ca cũ.
9. `can_cu`: 1–2 câu vì sao đáp án đúng theo `v21-muc6.md`/`quy-tac-quyet-dinh.md`, kết thúc "(Ca viết mù, chưa xem kết quả máy; 03/11/2026.)".
10. Chỉ chọn ca bạn chắc chắn. Ca nào phân vân thì chọn câu khác.

## Đầu ra (ghi trong thư mục này)
- `ca-vang-nv.json`: mảng 22 ca, khóa theo thứ tự: `id, thay_cho, category, split, source_doc, source_node, context_sentence, span, mention_text, expected_status, expected_targets, reason, can_cu` (category như ca cũ: NEGATIVE hoặc POSITIVE). UTF-8, thụt 2 dấu cách.
- `bao-cao.md`: bảng 22 dòng (mã, thay cho, văn bản nguồn, cụm, đáp án, một dòng lý do) bằng tiếng Việt dễ hiểu cho người không lập trình, cuối có mục "Ca phân vân đã bỏ".
Tự kiểm bằng một đoạn Python ngắn (chạy trong thư mục này, chỉ đọc tệp ở đây): mỗi `context_sentence` có trong chữ đúng dòng của `source_node`, `span` có trong câu, mọi đích có trong tệp toàn văn, đủ quy tắc 7.
