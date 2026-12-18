# Khuôn trả lời pháp lý trong chat và máy kiểm `kiem_tra_loi` (PA1)

Lập 18/12/2026 theo đề bài PA1 (việc 4) — bổ sung máy kiểm tự động cho câu trả lời pháp lý viết trong khung chat
qua MCP `vbpl`, song hành với `scripts/kiem_phieu.py` (dành cho tệp phiếu YAML/JSON).

## 1. Khuôn cố định (không đổi tên mục, thứ tự, thang giá trị)

```markdown
### Trả lời pháp lý
**Tại ngày:** dd/mm/yyyy
**Câu hỏi:** <một dòng>
**Kết luận:** <đoạn ngắn>
**Mức cơ sở:** Đủ cơ sở | Chưa đủ cơ sở | Có tranh luận
**Độ tin cậy:** Cao | Trung bình | Thấp

#### Căn cứ
| # | Mã nút | Văn bản, Điều, khoản | Hiệu lực tại ngày | Trích nguyên văn |
|---|---|---|---|---|
| 1 | `<mã nút>` | <tên ngắn> | <nhãn> | «<câu trích>» |

#### Còn thiếu
- <dữ liệu cần bổ sung; văn bản chưa nạp> (hoặc «Không»)

#### Người quyết định
(để trống — người điền)
```

Thang giá trị dùng chung nguồn duy nhất trong mã (không chép lại):
- **Mức cơ sở** (`kiem_phieu.MUC_CO_SO`): `Đủ cơ sở` · `Chưa đủ cơ sở` · `Có tranh luận`
- **Độ tin cậy** (`kiem_phieu.MUC_TIN_CAY`): `Cao` · `Trung bình` · `Thấp`
- **Hiệu lực tại ngày** (`tra_cuu.TINH_TRANG_NUT`): `CHƯA ĐỦ CƠ SỞ` · `văn bản chưa hiệu lực` · `văn bản hết hiệu lực` ·
  `điều khoản chưa hiệu lực` · `điều khoản hết hiệu lực` · `đã bãi bỏ` · `đã sửa đổi` · `sửa một phần` ·
  `có sửa đổi liên quan` · `nguyên văn`

## 2. Sáu phép kiểm máy (K1–K6) và nhắc thẻ 30 ngày (K22)

- **K1 Cấu trúc:** đủ cả 9 mục đúng thứ tự trên, không lặp mục; `**Tại ngày:**` đúng dạng `dd/mm/yyyy` và là ngày lịch
  có thật; bảng `#### Căn cứ` đúng 5 cột; thang `Mức cơ sở`, `Độ tin cậy`, `Hiệu lực tại ngày` hợp lệ; mục `Còn thiếu`
  không bỏ trống.
- **K2 Truy nguyên:** mọi mã nút trong bảng `Căn cứ` có thật trong kho ngữ liệu (`tra_cuu` + `kiem_phieu` P2).
- **K3 Hiệu lực:** nhãn ghi trong bảng trùng đúng nhãn `tra_cuu.tai_ngay` tính tại ngày hỏi (lệch → lỗi kèm nhãn đúng);
  nhãn thuộc `kiem_phieu.NUT_LOI` mà kết luận vẫn «Đủ cơ sở» chỉ dựa trên căn cứ đó → lỗi; nhãn thuộc
  `kiem_phieu.NUT_CANH_BAO` → cảnh báo kèm nút sửa đổi.
- **K4 Trích dẫn:** câu trích (bỏ một cặp `«»` bao ngoài, chuẩn hóa khoảng trắng và Unicode NFC) phải là chuỗi con của
  nguyên văn nút hoặc nội dung nút sửa đổi đang có hiệu lực tại ngày hỏi (lấy từ `ban_ghep` của `tra_cuu`).
- **K5 Không lấp khoảng trống:** «Đủ cơ sở» phải có ≥ 1 căn cứ; «Chưa đủ cơ sở» thì mục «Còn thiếu» không được là
  «Không» (dùng lại P6 của `kiem_phieu`).
- **K6 Người quyết định:** mục có mặt và để trống (rỗng hoặc đúng chữ `(để trống — người điền)`). Máy điền nội dung
  khác → lỗi.
- **K22 Độ tươi thẻ:** nhắc cảnh báo khi thẻ văn bản căn cứ quá 30 ngày chưa kiểm hiệu lực (dùng lại cơ chế
  `kiem_phieu` / `tra_cuu`).

## 3. Cách gọi

- **Dòng lệnh** (`scripts/kiem_tra_loi.py`):
  ```bash
  python scripts/kiem_tra_loi.py cau_tra_loi.md [--tai-ngay 2026-12-18] [--hom-nay 2026-12-18]
  cat cau_tra_loi.md | python scripts/kiem_tra_loi.py
  ```
  In JSON (gồm trường `tom_tat` tiếng Việt; dùng `--chi-tom-tat` để chỉ in phần tóm tắt). Mã thoát: `0` đạt, `1` có lỗi,
  `2` không đọc được khuôn hoặc lỗi tham số/dữ liệu.
- **MCP `vbpl`** (công cụ `kiem_tra_loi` trong `scripts/may_chu_mcp.py`):
  Tham số `cau_tra_loi` (bắt buộc) và `tai_ngay` (tùy chọn `YYYY-MM-DD` để ghi đè). Trả cùng kết quả JSON với dòng lệnh.
  Gọi trước khi gửi câu trả lời pháp lý cho người dùng; sửa hết lỗi (`hop_le: true`) rồi mới gửi.
