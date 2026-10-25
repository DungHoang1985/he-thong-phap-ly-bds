# Đặc tả 20 ca "tại ngày X" cấp văn bản (cổng GĐ2a, tiêu chí A4)

Ngày X do anh Dũng chọn: **2026-10-25** (cả 20 ca).

## Nguồn được dùng
Chỉ dùng: các thẻ văn bản trong `the/` (YAML đầu tệp + ghi chú dưới thẻ) và toàn văn trong `van-ban/`. Không dùng hiểu biết ngoài, không tra mạng. Thư viện chỉ gồm 12 văn bản có thẻ trong `the/`; văn bản nào không có thẻ ở đó là **không có trong thư viện**.

## Câu hỏi của mỗi ca
"Tại ngày X, văn bản `<doc_id>` ở tình trạng hiệu lực nào, theo thư viện?"

## Trường đáp án (máy sẽ trả đúng các trường này; viết đúng tên, đúng kiểu)

| Trường | Kiểu | Nghĩa |
|---|---|---|
| `co_the` | true/false | Thư viện có thẻ của văn bản này (trường `doc_id` của một thẻ trong `the/` trùng). |
| `tinh_trang` | một trong: `"chưa hiệu lực"`, `"còn hiệu lực"`, `"hết hiệu lực một phần"`, `"hết hiệu lực"`, `"CHƯA ĐỦ CƠ SỞ"` | Tình trạng tại ngày X **suy được từ thẻ** (xem quy tắc dưới). |
| `tu_ngay` | `"YYYY-MM-DD"` hoặc `""` | Ngày bắt đầu tình trạng đó: "hết hiệu lực" → ngày hết hiệu lực; "còn hiệu lực" hoặc "hết hiệu lực một phần" → ngày có hiệu lực; "chưa hiệu lực" và "CHƯA ĐỦ CƠ SỞ" → `""`. |
| `thay_the_boi` | danh sách `doc_id`, sắp xếp tăng dần | Các văn bản **có thẻ trong thư viện** thay thế văn bản này: thẻ của chính nó ghi ở `bi_thay_the_boi`, hoặc thẻ khác ghi số hiệu của nó ở `thay_the`. Số hiệu trỏ tới văn bản không có thẻ thì bỏ. Áp dụng cả khi văn bản này không có thẻ. |
| `co_the_trich_dan` | true/false | Được dùng làm căn cứ trích dẫn: có thẻ, thẻ **không** phải thẻ rút gọn (`loai_the: "rút gọn"`), và `bac_nguon` là 1–7. |
| `co_du_kien` | true/false | Thẻ có ghi thay đổi dự kiến (trường `du_kien` khác rỗng). Không có thẻ → false. |
| `ghi_chu` | chuỗi | Lý do, điều khoản dẫn (không so bằng máy). |

## Quy tắc suy tình trạng (đúng nguyên tắc dự án: không dẫn được thì "Chưa đủ cơ sở")
1. Không có thẻ → `CHƯA ĐỦ CƠ SỞ`.
2. Thẻ có `ngay_het_hieu_luc` và ngày đó ≤ X → `hết hiệu lực`.
3. Thẻ có `ngay_hieu_luc` và ngày đó > X → `chưa hiệu lực`.
4. Thẻ ghi `tinh_trang` là "còn hiệu lực" hoặc "hết hiệu lực một phần", có `ngay_kiem_tra`, và có `ngay_hieu_luc` ≤ X → đúng tình trạng thẻ ghi.
5. Còn lại (thiếu ngày, thiếu tình trạng hoặc chưa kiểm tra) → `CHƯA ĐỦ CƠ SỞ` — kể cả khi bên ngoài có thể biết.

Đọc ghi chú dưới thẻ và toàn văn để đối chiếu; nếu thấy thẻ mâu thuẫn với toàn văn trong `van-ban/` thì vẫn trả theo quy tắc trên nhưng ghi rõ mâu thuẫn ở `ghi_chu` và liệt kê ở phần báo cáo cuối.

## 20 ca (thứ tự cố định)
| Mã ca | doc_id |
|---|---|
| A4-01 | L143-2025-QH15 |
| A4-02 | ND96-2026-CP |
| A4-03 | TT55-2026-BTC |
| A4-04 | L61-2020-QH14 |
| A4-05 | ND31-2021-CP |
| A4-06 | ND19-2025-CP |
| A4-07 | TT03-2021-BKHDT |
| A4-08 | ND19-2026-CP |
| A4-09 | L39-2019-QH14 |
| A4-10 | L59-2020-QH14 |
| A4-11 | L29-2023-QH15 |
| A4-12 | ND30-2020-CP |
| A4-13 | ND239-2025-CP |
| A4-14 | TT25-2023-BKHDT |
| A4-15 | TT06-2025-BKHDT |
| A4-16 | ND110-2004-CP |
| A4-17 | ND09-2010-CP |
| A4-18 | L24-2026-QH16 |
| A4-19 | L105-2016-QH13 |
| A4-20 | L64-2025-QH15 |

Quy ước `doc_id`: mã loại (L = Luật, ND = Nghị định, TT = Thông tư) + số + năm + ký hiệu cơ quan không dấu (QH14, QH15, QH16, CP, BTC, BKHDT). Số hiệu "239/2025/NĐ-CP" ↔ `ND239-2025-CP`; "25/2023/TT-BKHĐT" ↔ `TT25-2023-BKHDT`; "143/2025/QH15" (Luật) ↔ `L143-2025-QH15`.

## Đầu ra
Tệp `ca_a4.json`:
```json
{"ngay_x": "2026-10-25", "nguoi_viet": "tác tử viết mù L4b", "ca": [
  {"ma": "A4-01", "doc_id": "L143-2025-QH15", "ngay": "2026-10-25",
   "dap_an": {"co_the": true, "tinh_trang": "...", "tu_ngay": "...", "thay_the_boi": [], "co_the_trich_dan": true, "co_du_kien": false},
   "ghi_chu": "..."}
]}
```
