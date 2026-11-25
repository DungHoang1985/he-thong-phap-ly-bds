# Đặc tả bộ câu hỏi kiểm thứ sáu, phần 2 — 19 ca "tại ngày X" cấp điều khoản (viết mù, 25/11/2026)

Bộ ca kiểm 9 văn bản vừa nạp (đợt N1) và 2 luật chúng sửa. Viết theo đúng quy tắc dưới; **không** chạy chương trình nào để tính đáp án.

## Nguồn được dùng
Chỉ dùng ba thư mục trong `D:\he-thong-phap-ly-bds\_ra-soat\bo-6\dau-vao\`: `ban-chup\the\` (thẻ văn bản: YAML đầu tệp + ghi chú dưới thẻ), `ban-chup\sua-doi\` (bảng sửa đổi cấp điều khoản, mỗi tệp một văn bản sửa) và `van-ban\` (toàn văn của 11 văn bản; mỗi nút mở đầu bằng mã nút trong ngoặc vuông, ví dụ `[ND31-2021-CP::D2::K7]`, lùi đầu dòng theo cấp). Không đọc tệp nào khác (cấm `ma-nguon\`, các thư mục khác của `_ra-soat\`, `luu-tru\`, sổ theo dõi, `CLAUDE.md`), không tra mạng, không dùng hiểu biết ngoài, không chạy chương trình nào (kể cả `tra_cuu.py`), không gọi tác tử khác. Được dùng Read, Grep (chỉ trong ba thư mục trên) và Write.

## Câu hỏi của mỗi ca
"Tại ngày X, nút `<mã nút>` ở tình trạng nào, theo thư viện và các bảng sửa đổi?"

## Mã nút
`<doc_id>::<đường dẫn>`. `doc_id` như `L31-2024-QH15` (Luật 31/2024/QH15), `ND19-2026-CP` (Nghị định 19/2026/NĐ-CP). Đường dẫn ghép bằng `::`:
- `D<n>` Điều n; `K<n>` khoản n (khoản có chữ như 2a → `K2a`); `P-<chữ>` điểm (đ → `dd`), ví dụ `L31-2024-QH15::D67::K4::P-a` là điểm a khoản 4 Điều 67.
- `CH-<số La Mã>` Chương; `CH-IV::SEC-4` Mục 4 Chương IV; `PL-<số La Mã>` Phụ lục; `PRE` phần mở đầu (căn cứ); `TRL` phần cuối văn bản.
- Mã Điều **không** chứa Chương, Mục: `ND19-2026-CP::D23` vẫn là Điều 23 dù Điều 23 nằm trong Mục nào đó.

- Biểu mẫu trong Phụ lục: `PL-A::FM-A_I_1` (mẫu A.I.1 của Phụ lục A).

**Nút có thật** khi trong `van-ban/` có dòng mở đầu bằng đúng mã nút đó trong ngoặc vuông. Văn bản không có tệp trong `van-ban/` → mọi nút của nó coi là không có.

## Quan hệ cha, con
Theo cấu trúc văn bản (đọc toàn văn; mức lùi đầu dòng của mã nút cho biết cấp): Chương chứa các Mục và Điều trong nó; Mục chứa các Điều trong nó; Điều chứa khoản; khoản chứa điểm. Nút A là **tổ tiên** của B khi A chứa B (trực tiếp hoặc qua nhiều cấp); khi đó B là **con cháu** của A. Ví dụ: Mục 4 Chương IV là tổ tiên của mọi Điều, khoản, điểm nằm trong Mục 4.

## Hàng của bảng sửa đổi
Mỗi hàng trong `sua-doi/*.yaml` (danh sách `tac_dong`) có: `nut` (nút bị tác động), `hanh_dong` (`sửa đổi`, `bổ sung`, `bãi bỏ`, `thay cụm từ`), `nut_moi` (nút của văn bản sửa, có thể rỗng), `ngay_hieu_luc`, `ghi_chu`. Hàng **thuộc phạm vi** của nút N khi `nut` của hàng là N, là tổ tiên của N, hoặc là con cháu của N. Hàng "có hiệu lực tại X" khi `ngay_hieu_luc` ≤ X.

## Trường đáp án (máy trả đúng các trường này; viết đúng tên, đúng kiểu)

| Trường | Kiểu | Nghĩa |
|---|---|---|
| `co_nut` | true/false | Nút có thật (mục "Mã nút"). |
| `tinh_trang_van_ban` | một trong: `"chưa hiệu lực"`, `"còn hiệu lực"`, `"hết hiệu lực một phần"`, `"hết hiệu lực"`, `"CHƯA ĐỦ CƠ SỞ"` | Tình trạng **cả văn bản** chứa nút tại X, suy từ thẻ theo quy tắc V dưới đây (tính cả khi nút không có thật). |
| `tinh_trang_nut` | một trong: `"CHƯA ĐỦ CƠ SỞ"`, `"văn bản chưa hiệu lực"`, `"văn bản hết hiệu lực"`, `"đã bãi bỏ"`, `"đã sửa đổi"`, `"sửa một phần"`, `"có sửa đổi liên quan"`, `"nguyên văn"` | Theo quy tắc N dưới đây. |
| `sua_doi_ap_dung` | danh sách chuỗi `"<nut>\|<hanh_dong>\|<ngay_hieu_luc>"`, không trùng, sắp xếp tăng dần | Các hàng thuộc phạm vi của nút, có hiệu lực tại X. Nút không có thật → `[]`. |
| `sua_doi_chua_hieu_luc` | như trên | Các hàng thuộc phạm vi của nút, `ngay_hieu_luc` > X. Nút không có thật → `[]`. |
| `ghi_chu` | chuỗi | Lý do, hàng, điều khoản dẫn (không so bằng máy). |

Hai danh sách máy so như tập hợp (thứ tự không tính), nhưng vẫn viết sắp xếp. Ví dụ một phần tử: `"L31-2024-QH15::D251::K2|sửa đổi|2024-08-01"`. Hai hàng giống hệt ba phần này chỉ ghi một lần.

## Quy tắc V — tình trạng cả văn bản (như bộ ca A4)
1. Không có thẻ → `CHƯA ĐỦ CƠ SỞ`.
2. Thẻ có `ngay_het_hieu_luc` và ngày đó ≤ X → `hết hiệu lực`.
3. Thẻ có `ngay_hieu_luc` và ngày đó > X → `chưa hiệu lực`.
4. Thẻ ghi `tinh_trang` là "còn hiệu lực" hoặc "hết hiệu lực một phần", có `ngay_kiem_tra`, và có `ngay_hieu_luc` ≤ X → đúng tình trạng thẻ ghi.
4b. Thẻ ghi `tinh_trang` là "hết hiệu lực", có `ngay_het_hieu_luc` (khi tới đây thì ngày đó > X), có `ngay_kiem_tra`, và có `ngay_hieu_luc` ≤ X → `còn hiệu lực`.
5. Còn lại → `CHƯA ĐỦ CƠ SỞ`.

## Quy tắc N — tình trạng nút (xét lần lượt, dừng ở quy tắc đầu tiên khớp)
1. Nút không có thật → `CHƯA ĐỦ CƠ SỞ`.
2. `tinh_trang_van_ban` là `CHƯA ĐỦ CƠ SỞ` → `CHƯA ĐỦ CƠ SỞ`.
3. `tinh_trang_van_ban` là `chưa hiệu lực` → `văn bản chưa hiệu lực`.
4. `tinh_trang_van_ban` là `hết hiệu lực` → `văn bản hết hiệu lực`.
5. Có hàng `bãi bỏ` có hiệu lực tại X mà `nut` là chính nút hoặc tổ tiên của nút → `đã bãi bỏ`.
6. Có hàng `sửa đổi` có hiệu lực tại X mà `nut` là **chính nút** → `đã sửa đổi`.
7. Có hàng `thay cụm từ` hoặc `bổ sung` có hiệu lực tại X mà `nut` là chính nút → `sửa một phần`.
8. Còn hàng nào có hiệu lực tại X thuộc phạm vi của nút (trên tổ tiên hoặc con cháu) → `có sửa đổi liên quan`.
9. Còn lại → `nguyên văn`.

Quy tắc đọc bảng đúng như bảng ghi; nếu thấy bảng mâu thuẫn với toàn văn (ví dụ hàng trỏ tới nút không có), vẫn trả theo quy tắc trên nhưng ghi rõ ở `ghi_chu` và liệt kê ở phần báo cáo cuối.

## 19 ca (thứ tự cố định)
| Mã ca | Ngày X | Mã nút |
|---|---|---|
| B6-01 | 2025-06-30 | ND31-2021-CP::D66::K2::P-a |
| B6-02 | 2025-07-15 | ND31-2021-CP::D66::K2::P-a |
| B6-03 | 2025-09-02 | ND31-2021-CP::D2::K7 |
| B6-04 | 2025-10-01 | ND31-2021-CP::D2::K7 |
| B6-05 | 2026-03-01 | ND31-2021-CP::D2::K7 |
| B6-06 | 2025-10-01 | ND31-2021-CP::D14 |
| B6-07 | 2025-10-01 | ND31-2021-CP::D999 |
| B6-08 | 2020-12-31 | ND31-2021-CP::D2 |
| B6-09 | 2024-02-14 | TT03-2021-BKHDT::PL-A::FM-A_I_1 |
| B6-10 | 2024-02-15 | TT03-2021-BKHDT::PL-A::FM-A_I_1 |
| B6-11 | 2024-06-01 | TT25-2023-BKHDT::D1 |
| B6-12 | 2025-07-01 | ND29-2025-CP::D2::K12::P-c |
| B6-13 | 2025-07-01 | ND29-2025-CP::D2::K12 |
| B6-14 | 2022-02-28 | L59-2020-QH14::D49::K1 |
| B6-15 | 2025-08-01 | L59-2020-QH14::D49::K1 |
| B6-16 | 2025-12-31 | L47-2024-QH15::D41 |
| B6-17 | 2026-01-01 | L47-2024-QH15::D41::K1::P-dd |
| B6-18 | 2026-01-01 | L47-2024-QH15::CH-II::SEC-5 |
| B6-19 | 2025-10-01 | ND239-2025-CP::D1::K1 |

## Đầu ra
Ghi bằng Write hai tệp trong `D:\he-thong-phap-ly-bds\_ra-soat\bo-6\`:
1. `ca-tai-ngay-nhap.json`:
```json
{"nguoi_viet": "tác tử viết mù bộ sáu", "ca": [
  {"ma": "B6-01", "nut": "ND31-2021-CP::D66::K2::P-a", "ngay": "2025-06-30",
   "dap_an": {"co_nut": true, "tinh_trang_van_ban": "...", "tinh_trang_nut": "...",
              "sua_doi_ap_dung": [], "sua_doi_chua_hieu_luc": ["..."]},
   "ghi_chu": "..."}
]}
```
2. `ca-tai-ngay-bao-cao.md`: cách đã làm, ca nào khó, mâu thuẫn thấy được giữa thẻ, bảng và toàn văn.

Xong thì trả lời ngắn: số ca, ca không chắc (nếu có). **Không chép đáp án vào câu trả lời.**

## Giới hạn đã biết (không phải lỗi của ca)
- Bảng chỉ ghi nút bị tác động và loại tác động; "sửa đổi" có thể chỉ sửa một phần nút. Bộ ca không chấm nội dung chữ sau sửa.
- Hiệu lực riêng của từng điều, khoản không xét ở bộ này.
- Bảng thay cụm từ có thể sinh rất nhiều hàng trên một nút lớn: liệt kê đủ mọi hàng thuộc phạm vi (dùng Grep trên `ban-chup\sua-doi\` theo mã văn bản và số Điều để không sót; nhớ cả hàng trên Chương, Mục chứa nút và trên con cháu của nút).
