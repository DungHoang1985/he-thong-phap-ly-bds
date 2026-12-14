<!-- Bản chép của CLAUDE.md cho Codex và Antigravity (agy), lập 14/12/2026. Sửa CLAUDE.md trước, rồi chép lại nguyên văn vào đây; hai tệp phải giống nhau từ dòng dưới trở đi. -->

# Hướng dẫn cho tác tử AI — mã nguồn cổng tra cứu

Quy tắc chung của dự án ở `..\CLAUDE.md` (Claude Code tự nạp cả tệp đó khi mở phiên ở đây).

- Kiến trúc đường ống: `PROJECT.md`; điều phối bằng `scripts/build_all.py` (kỹ năng `chay-pipeline`).
- Đọc `QUY-TAC.md` trước khi sửa mã. Không làm yếu quy tắc, kiểm thử hay ngưỡng để một thay đổi qua cổng; ngoại lệ chỉ theo mục 4.
- Kiểm cổng hai tầng (QUY-TAC mục 3c, kỹ năng `vuot-gate`), ưu tiên tệp cổng ở thư mục cha (lo Git, bundle sao lưu, `TINH-TRANG.md`), luôn giai đoạn `2b`:
  - sau mỗi lần sửa — cổng nhanh: `cmd //c 'D:\he-thong-phap-ly-bds\chay-cong.bat' <dot> tu-dong 2b nhanh`
  - chốt đợt, sau nhập thư viện, đóng giai đoạn — cổng đầy đủ, trên cây đã lưu Git sạch: `cmd //c 'D:\he-thong-phap-ly-bds\chay-cong.bat' <dot> tu-dong 2b`
- Báo đúng kết quả máy in ra, tách phần máy và phần người kiểm. Cổng nhanh không dùng để báo xong một đợt.
- Python: `.venv\`; biến `THU_VIEN_VBPL=D:\CLAUDE\van-ban-phap-luat`.
- Người giao việc (anh Dũng) không lập trình: báo cáo bằng lời thường, không bắt đọc mã.
