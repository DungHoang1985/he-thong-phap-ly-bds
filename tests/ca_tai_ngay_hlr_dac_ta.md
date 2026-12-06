# Đặc tả 19 ca "tại ngày X" có hiệu lực riêng từng điều, khoản (L7, chuẩn bị GĐ3)

Căn cứ: 00-QUY-CHE (KHO-02 1.11.0) mục 14 «Hiệu lực riêng từng điều, khoản»; QD-HT-66. Lựa chọn của anh Dũng ngày 20/11/2026: (1) ngày riêng thắng ngày chung ở cấp nút, thêm hai tình trạng «điều khoản chưa hiệu lực», «điều khoản hết hiệu lực»; (2) hiệu lực gắn sự kiện mà tệp chưa ghi ngày → «CHƯA ĐỦ CƠ SỞ»; (3) ca viết mù, anh duyệt đáp án.

Bộ ca này **mở rộng** đặc tả B3 (`tests/ca_tai_ngay_b3_dac_ta.md`): mọi quy tắc B3 giữ nguyên khi không có dòng hiệu lực riêng nào áp cho nút.

## Nguồn được dùng
Chỉ dùng bốn thư mục được giao: `the/` (thẻ văn bản), `sua-doi/` (bảng sửa đổi cấp điều khoản), `hieu-luc-rieng/` (bảng hiệu lực riêng) và `van-ban/` (toàn văn dạng chữ của các văn bản **đã vào kho ngữ liệu** mà bộ ca cần). Không dùng hiểu biết ngoài, không tra mạng, không đọc mã nguồn, không chạy chương trình nào để tính đáp án.

**Lưu ý dữ liệu:** bảng `hieu-luc-rieng/31-2024-QH15.yaml` là dữ liệu **kiểm thử**: các dòng ghi «GIẢ ĐỊNH» trong `ghi_chu` là dòng đặt ra để thử quy tắc, không phải nội dung của Luật. Cứ tính đúng theo bảng như bảng ghi.

## Câu hỏi của mỗi ca
"Tại ngày X, nút `<mã nút>` ở tình trạng nào, theo thư viện, các bảng sửa đổi và bảng hiệu lực riêng?"

## Mã nút, nút có thật, quan hệ cha con
Như đặc tả B3 (mục «Mã nút», «Quan hệ cha, con»). Tóm tắt: `<doc_id>::<đường dẫn>`; `D<n>` Điều, `K<n>` khoản, `P-<chữ>` điểm (đ → `dd`), `CH-<số La Mã>` Chương, `CH-…::SEC-<n>` Mục. Mã Điều không chứa Chương, Mục. Nút có thật khi văn bản có toàn văn trong `van-ban/` và có đúng nút đó; văn bản không có tệp trong `van-ban/` → mọi nút của nó coi là không có. Chương ⊃ Mục ⊃ Điều ⊃ khoản ⊃ điểm.

## Bảng sửa đổi
Như đặc tả B3: hàng `tac_dong` (`nut`, `hanh_dong`, `nut_moi`, `ngay_hieu_luc`, `ghi_chu`); hàng **thuộc phạm vi** của nút N khi `nut` là N, tổ tiên hoặc con cháu của N; "có hiệu lực tại X" khi `ngay_hieu_luc` ≤ X.

## Bảng hiệu lực riêng
Tệp `hieu-luc-rieng/<thư mục văn bản>.yaml`, danh sách `hieu_luc_rieng`, mỗi dòng một nút **của chính văn bản đó**:

| Trường | Nghĩa |
|---|---|
| `nut` | Mã nút có ngày hiệu lực riêng |
| `ngay_hieu_luc` | YYYY-MM-DD; **trống** khi hiệu lực gắn với một sự kiện chưa ghi được ngày |
| `dieu_kien` | Nguyên văn sự kiện (bắt buộc khi `ngay_hieu_luc` trống) |
| `ngay_het_hieu_luc` | YYYY-MM-DD nếu điều khoản thi hành đặt ngày hết riêng; trống nếu không |
| `can_cu` | Mã nút của điều khoản thi hành đặt ngày riêng |
| `ghi_chu` | Ghi chú |

Cuối tệp: `nguoi_duyet`, `so_phieu`.

**Dòng áp cho nút N:** dòng có `nut` là chính N; nếu không có thì dòng của **tổ tiên gần nhất** của N có dòng. Không có → N không có dòng áp. (Điều có dòng → mọi khoản, điểm trong Điều theo dòng đó, trừ khoản, điểm có dòng riêng của mình: dòng gần hơn thắng.)

**Dòng liên quan của N:** các dòng có `nut` là **con cháu** của N. Chỉ để báo, không đổi tình trạng của N.

## Trường đáp án (máy trả đúng các trường này; viết đúng tên, đúng kiểu)

| Trường | Kiểu | Nghĩa |
|---|---|---|
| `co_nut` | true/false | Nút có thật |
| `tinh_trang_van_ban` | `"chưa hiệu lực"` · `"còn hiệu lực"` · `"hết hiệu lực một phần"` · `"hết hiệu lực"` · `"CHƯA ĐỦ CƠ SỞ"` | Tình trạng **cả văn bản** theo quy tắc V của đặc tả B3 (chỉ theo thẻ; **không** xét bảng hiệu lực riêng) |
| `tinh_trang_nut` | `"CHƯA ĐỦ CƠ SỞ"` · `"văn bản chưa hiệu lực"` · `"văn bản hết hiệu lực"` · `"điều khoản chưa hiệu lực"` · `"điều khoản hết hiệu lực"` · `"đã bãi bỏ"` · `"đã sửa đổi"` · `"sửa một phần"` · `"có sửa đổi liên quan"` · `"nguyên văn"` | Theo quy tắc NR dưới đây |
| `sua_doi_ap_dung` | danh sách `"<nut>\|<hanh_dong>\|<ngay_hieu_luc>"`, không trùng, tăng dần | Như B3 (không phụ thuộc bảng hiệu lực riêng). Nút không có thật → `[]` |
| `sua_doi_chua_hieu_luc` | như trên | Như B3. Nút không có thật → `[]` |
| `hieu_luc_rieng_ap` | chuỗi | Mã `nut` của dòng áp cho nút; `""` khi không có dòng áp hoặc nút không có thật |
| `hieu_luc_rieng_lien_quan` | danh sách chuỗi, tăng dần | Mã `nut` của các dòng liên quan (con cháu); `[]` khi không có hoặc nút không có thật |
| `ghi_chu` | chuỗi | Lý do (không so bằng máy) |

## Quy tắc NR — tình trạng nút (xét lần lượt, dừng ở quy tắc đầu tiên khớp)
1. Nút không có thật → `CHƯA ĐỦ CƠ SỞ`.
2. `tinh_trang_van_ban` là `CHƯA ĐỦ CƠ SỞ` → `CHƯA ĐỦ CƠ SỞ`.
3. `tinh_trang_van_ban` là `hết hiệu lực` → `văn bản hết hiệu lực`.
4. Nút có dòng áp:
   - a. `ngay_hieu_luc` của dòng trống → `CHƯA ĐỦ CƠ SỞ`;
   - b. `ngay_hieu_luc` > X → `điều khoản chưa hiệu lực`;
   - c. `ngay_het_hieu_luc` có và ≤ X → `điều khoản hết hiệu lực`;
   - d. còn lại → **bỏ qua quy tắc 5**, xét tiếp từ quy tắc 6.
5. `tinh_trang_van_ban` là `chưa hiệu lực` → `văn bản chưa hiệu lực`.
6. Có hàng `bãi bỏ` có hiệu lực tại X mà `nut` là chính nút hoặc tổ tiên → `đã bãi bỏ`. Ngoại lệ như quy tắc N5 của `ca_tai_ngay_b3_dac_ta.md` (E-N2-04): hàng `bãi bỏ` trên chính nút không tính khi có hàng `sửa đổi` có hiệu lực tại X trên đúng nút đó, muộn hơn; bãi bỏ ở tổ tiên vẫn tính.
7. Có hàng `sửa đổi` có hiệu lực tại X mà `nut` là chính nút → `đã sửa đổi`.
8. Có hàng `thay cụm từ` hoặc `bổ sung` có hiệu lực tại X mà `nut` là chính nút → `sửa một phần`.
9. Còn hàng nào có hiệu lực tại X thuộc phạm vi của nút → `có sửa đổi liên quan`.
10. Còn lại → `nguyên văn`.

Ngày so sánh: «≤ X» tính cả đúng ngày X (ngày hiệu lực là ngày đầu tiên có hiệu lực; ngày hết hiệu lực là ngày đầu tiên không còn hiệu lực).

Nếu thấy bảng mâu thuẫn với toàn văn (dòng trỏ nút không có), vẫn trả theo quy tắc nhưng ghi rõ ở `ghi_chu` và liệt kê ở báo cáo cuối.

## 19 ca (thứ tự cố định)
| Mã ca | Ngày X | Mã nút |
|---|---|---|
| HLR-01 | 2024-03-15 | L31-2024-QH15::D190 |
| HLR-02 | 2024-04-01 | L31-2024-QH15::D190 |
| HLR-03 | 2024-03-31 | L31-2024-QH15::D190::K1 |
| HLR-04 | 2024-05-15 | L31-2024-QH15::D190::K2::P-c |
| HLR-05 | 2025-08-01 | L31-2024-QH15::D190::K2::P-c |
| HLR-06 | 2024-05-15 | L31-2024-QH15::D248 |
| HLR-07 | 2024-05-15 | L31-2024-QH15::D248::K1 |
| HLR-08 | 2024-05-15 | L31-2024-QH15::D248::K2 |
| HLR-09 | 2024-06-01 | L31-2024-QH15::D248::K2 |
| HLR-10 | 2026-11-20 | L31-2024-QH15::D60::K9 |
| HLR-11 | 2026-11-20 | L31-2024-QH15::D60 |
| HLR-12 | 2024-09-01 | L31-2024-QH15::D182::K4::P-a |
| HLR-13 | 2026-01-01 | L31-2024-QH15::D182::K4::P-a |
| HLR-14 | 2025-12-31 | L31-2024-QH15::D251::K2 |
| HLR-15 | 2026-01-01 | L31-2024-QH15::D251::K2 |
| HLR-16 | 2024-05-15 | L31-2024-QH15::D252 |
| HLR-17 | 2024-05-15 | L31-2024-QH15::CH-XIII |
| HLR-18 | 2024-05-15 | L31-2024-QH15::D999 |
| HLR-19 | 2026-11-03 | L58-2024-QH15::D24 |

## Đầu ra
Tệp `ca_hlr.json`:
```json
{"nguoi_viet": "tác tử viết mù L7", "ca": [
  {"ma": "HLR-01", "nut": "L31-2024-QH15::D190", "ngay": "2024-03-15",
   "dap_an": {"co_nut": true, "tinh_trang_van_ban": "...", "tinh_trang_nut": "...",
              "sua_doi_ap_dung": [], "sua_doi_chua_hieu_luc": ["..."],
              "hieu_luc_rieng_ap": "...", "hieu_luc_rieng_lien_quan": []},
   "ghi_chu": "..."}
]}
```
Cuối cùng viết `bao-cao.md`: cách đã làm, ca nào khó, chỗ đặc tả mơ hồ, mâu thuẫn thấy được giữa thẻ, các bảng và toàn văn.

## Giới hạn đã biết (không phải lỗi của ca)
- Tình trạng cả văn bản (quy tắc V) không xét bảng hiệu lực riêng; văn bản «chưa hiệu lực» vẫn có thể có điều, khoản đã có hiệu lực theo ngày riêng (quy tắc NR 4d).
- Bộ ca không chấm chữ nguyên văn hay chữ sau sửa.
