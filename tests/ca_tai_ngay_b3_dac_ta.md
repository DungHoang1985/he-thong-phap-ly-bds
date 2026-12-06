# Đặc tả 26 ca "tại ngày X" cấp điều khoản (cổng GĐ2b, tiêu chí B3)

Ngày X do anh Dũng chọn (03/11/2026): **2024-07-15**, **2025-03-01**, **2026-11-03**, **2027-06-01**.

## Nguồn được dùng
Chỉ dùng ba thư mục được giao: `the/` (thẻ văn bản: YAML đầu tệp + ghi chú dưới thẻ), `sua-doi/` (bảng sửa đổi cấp điều khoản, mỗi tệp một văn bản sửa) và `van-ban/` (toàn văn dạng chữ của các văn bản **đã vào kho ngữ liệu**). Không dùng hiểu biết ngoài, không tra mạng, không đọc mã nguồn, không chạy chương trình nào để tính đáp án.

## Câu hỏi của mỗi ca
"Tại ngày X, nút `<mã nút>` ở tình trạng nào, theo thư viện và các bảng sửa đổi?"

## Mã nút
`<doc_id>::<đường dẫn>`. `doc_id` như `L31-2024-QH15` (Luật 31/2024/QH15), `ND19-2026-CP` (Nghị định 19/2026/NĐ-CP). Đường dẫn ghép bằng `::`:
- `D<n>` Điều n; `K<n>` khoản n (khoản có chữ như 2a → `K2a`); `P-<chữ>` điểm (đ → `dd`), ví dụ `L31-2024-QH15::D67::K4::P-a` là điểm a khoản 4 Điều 67.
- `CH-<số La Mã>` Chương; `CH-IV::SEC-4` Mục 4 Chương IV; `PL-<số La Mã>` Phụ lục; `PRE` phần mở đầu (căn cứ); `TRL` phần cuối văn bản.
- Mã Điều **không** chứa Chương, Mục: `ND19-2026-CP::D23` vẫn là Điều 23 dù Điều 23 nằm trong Mục nào đó.

**Nút có thật** khi văn bản có toàn văn trong `van-ban/` và trong toàn văn có đúng Điều, khoản, điểm (Chương, Mục, Phụ lục) đó. Văn bản không có tệp trong `van-ban/` → mọi nút của nó coi là không có.

## Quan hệ cha, con
Theo cấu trúc văn bản (đọc toàn văn): Chương chứa các Mục và Điều trong nó; Mục chứa các Điều trong nó; Điều chứa khoản; khoản chứa điểm. Nút A là **tổ tiên** của B khi A chứa B (trực tiếp hoặc qua nhiều cấp); khi đó B là **con cháu** của A. Ví dụ: Mục 4 Chương IV là tổ tiên của mọi Điều, khoản, điểm nằm trong Mục 4.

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
5. Còn lại → `CHƯA ĐỦ CƠ SỞ`.

## Quy tắc N — tình trạng nút (xét lần lượt, dừng ở quy tắc đầu tiên khớp)
1. Nút không có thật → `CHƯA ĐỦ CƠ SỞ`.
2. `tinh_trang_van_ban` là `CHƯA ĐỦ CƠ SỞ` → `CHƯA ĐỦ CƠ SỞ`.
3. `tinh_trang_van_ban` là `chưa hiệu lực` → `văn bản chưa hiệu lực`.
4. `tinh_trang_van_ban` là `hết hiệu lực` → `văn bản hết hiệu lực`.
5. Có hàng `bãi bỏ` có hiệu lực tại X mà `nut` là chính nút hoặc tổ tiên của nút → `đã bãi bỏ`. Ngoại lệ (N2, 06/12/2026, E-N2-04): hàng `bãi bỏ` trên **chính nút** không tính khi có hàng `sửa đổi` có hiệu lực tại X trên đúng nút đó với ngày hiệu lực **muộn hơn** (nút bị bãi bỏ rồi được ban hành lại cùng số, ví dụ Điều 23 NĐ 102/2024: hết hiệu lực 01/7/2025 theo NĐ 151/2025, NĐ 226/2025 bổ sung Điều 23 mới từ 15/8/2025); hàng `bãi bỏ` ở tổ tiên vẫn tính (nút con cũ không được phục hồi); hàng `bổ sung` không gỡ bãi bỏ.
6. Có hàng `sửa đổi` có hiệu lực tại X mà `nut` là **chính nút** → `đã sửa đổi`.
7. Có hàng `thay cụm từ` hoặc `bổ sung` có hiệu lực tại X mà `nut` là chính nút → `sửa một phần`.
8. Còn hàng nào có hiệu lực tại X thuộc phạm vi của nút (trên tổ tiên hoặc con cháu) → `có sửa đổi liên quan`.
9. Còn lại → `nguyên văn`.

Quy tắc đọc bảng đúng như bảng ghi; nếu thấy bảng mâu thuẫn với toàn văn (ví dụ hàng trỏ tới nút không có), vẫn trả theo quy tắc trên nhưng ghi rõ ở `ghi_chu` và liệt kê ở phần báo cáo cuối.

## 26 ca (thứ tự cố định)
| Mã ca | Ngày X | Mã nút |
|---|---|---|
| B3-01 | 2024-07-15 | L31-2024-QH15::D251::K2 |
| B3-02 | 2024-07-15 | L59-2020-QH14::D25 |
| B3-03 | 2024-07-15 | L59-2020-QH14::D26::K3 |
| B3-04 | 2024-07-15 | L27-2023-QH15::D197::K1 |
| B3-05 | 2024-07-15 | L64-2025-QH15::D1 |
| B3-06 | 2024-07-15 | L59-2020-QH14::D999 |
| B3-07 | 2025-03-01 | L31-2024-QH15::D251::K2 |
| B3-08 | 2025-03-01 | L31-2024-QH15::D251 |
| B3-09 | 2025-03-01 | L31-2024-QH15::D67::K4::P-a |
| B3-10 | 2025-03-01 | L31-2024-QH15::D67::K1::P-a |
| B3-11 | 2025-03-01 | L58-2024-QH15::D24 |
| B3-12 | 2025-03-01 | L67-2025-QH15::D12::K2::P-h |
| B3-13 | 2026-11-03 | L58-2024-QH15::D24 |
| B3-14 | 2026-11-03 | L58-2024-QH15::D18::K7 |
| B3-15 | 2026-11-03 | L31-2024-QH15::D182::K4::P-a |
| B3-16 | 2026-11-03 | L31-2024-QH15::D66::K4 |
| B3-17 | 2026-11-03 | L67-2025-QH15::D12::K2::P-h |
| B3-18 | 2026-11-03 | ND19-2026-CP::D23::K1 |
| B3-19 | 2026-11-03 | L59-2020-QH14::D25::K1 |
| B3-20 | 2026-11-03 | L135-2025-QH15::D88::K1 |
| B3-21 | 2027-06-01 | L143-2025-QH15::D6 |
| B3-22 | 2027-06-01 | L143-2025-QH15::D6::K1 |
| B3-23 | 2027-06-01 | L135-2025-QH15::D88 |
| B3-24 | 2027-06-01 | L143-2025-QH15::PL-IV |
| B3-25 | 2027-06-01 | L27-2023-QH15::D33::K3::P-b |
| B3-26 | 2027-06-01 | L61-2020-QH14::D1 |

## Đầu ra
Tệp `ca_b3.json`:
```json
{"nguoi_viet": "tác tử viết mù L6c", "ca": [
  {"ma": "B3-01", "nut": "L31-2024-QH15::D251::K2", "ngay": "2024-07-15",
   "dap_an": {"co_nut": true, "tinh_trang_van_ban": "...", "tinh_trang_nut": "...",
              "sua_doi_ap_dung": [], "sua_doi_chua_hieu_luc": ["..."]},
   "ghi_chu": "..."}
]}
```
Cuối cùng viết `bao-cao.md`: cách đã làm, ca nào khó, mâu thuẫn thấy được giữa thẻ, bảng và toàn văn.

## Giới hạn đã biết (không phải lỗi của ca)
- Bảng chỉ ghi nút bị tác động và loại tác động; "sửa đổi" có thể chỉ sửa một phần nút (ghi ở `ghi_chu` của hàng). Bộ ca không chấm nội dung chữ sau sửa.
- Hiệu lực riêng của từng điều trong một văn bản (ví dụ điều có hiệu lực muộn hơn) chưa có trong thẻ, nên chưa xét.
