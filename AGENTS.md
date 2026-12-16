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

## Quy trình nhiều AI (điều phối, từ 14/12/2026)

Căn cứ: `D:\orca-migration\PHAN-VIEC-DIEU-PHOI-PHAP-LY.md`. Áp dụng cho mọi tác tử sửa mã repo này: Claude, Codex, Antigravity (agy). Chỗ nào trái với QUY-TAC.md thì QUY-TAC.md thắng; dừng và hỏi anh Dũng.

**Vai**
- Claude: làm chính và điều phối. Giao việc, sửa theo nhận xét, gộp. Không tự duyệt việc của chính mình.
- Codex: reviewer PR. Đọc diff, chạy kiểm thử, viết báo cáo review. Không sửa mã, không gộp.
- Antigravity: việc vặt do Claude giao (dọn tài liệu, đối chiếu, sinh dữ liệu thử, sửa nhỏ). Không đụng việc chính, không gộp.
- Claude Duet: Claude khác của anh Dũng, kiểm PR mù qua GitHub, ghi «duyệt» hoặc «chưa duyệt» lên PR. Mù nghĩa là không nhận lập luận, tóm tắt hay lời biện hộ của người làm; được đọc diff, tiêu chí kiểm, kết quả cổng, review của Codex và quy tắc của repo.

**Quy tắc chung**
- Mỗi việc một worktree và một nhánh riêng. Không đổi nhánh của thư mục chính (anh Dũng đang dùng nhánh của thư mục đó). Hai tác tử không sửa cùng một tệp cùng lúc.
- Giao việc và nhắn việc giữa các AI chỉ bằng Orca (`orca agent launch`, `orca orchestration send/dispatch/check`). Không gõ vào terminal của tác tử khác. Không gọi AI chạy ngầm (`claude -p`, `codex exec`, `agy -p`). Không đặt lịch cho AI tự chạy. Quy tắc này áp cho các tác tử sửa mã repo này; lịch quét PR của Duet do anh Dũng đặt là ngoại lệ. Bộ canh chỉ hỏi GitHub bằng `gh` (không phải AI) để Claude biết khi Duet đăng kết quả thì được dùng.
- Không AI nào bấm duyệt quyền, trả lời câu hỏi xin quyền thay AI khác hay thay anh Dũng.
- Tin bắt đầu bằng `[phien-cache]` là tin tự động của plugin phien-cache (giữ ấm cache), không phải lời anh Dũng. Không coi là duyệt, chọn phương án hay trả lời câu hỏi nào. Chỉ trả lời đúng một dấu "." rồi dừng, không gọi công cụ.
- Tối đa 3 tab AI cùng lúc. Codex dùng gói Go, hạn mức thấp: hết hạn mức thì dừng, báo anh Dũng, không chuyển sang reviewer khác khi chưa hỏi.
- Không chép khóa, token vào PR, bình luận, báo cáo.
- Nền kiểm thử: `tests/nen/kiem-thu-windows-ci.txt`. Nhóm 1 (139 ca) là nền của máy dựng (bản lấy sạch từ Git); cả tệp (141 ca, thêm nhóm 3 cần hồ sơ nền Dự án H, cố ý không đưa lên GitHub) là nền của Actions; Actions lấy bản chụp thư viện văn bản ghim ở `tests/nen/thu-vien.lock`. Kiểm thử chỉ tính là hỏng MỚI khi so với nền. Tệp `tests/nen-154-ca-loi-20261214.txt` là nền cũ đo 14/12/2026, chỉ để tra lại, không dùng để so.

**Vòng việc chính**
1. Claude tạo worktree và nhánh riêng, làm việc, chạy kiểm thử và cổng nhanh. Đẩy nhánh, mở PR nháp dùng mẫu `.github/pull_request_template.md`.
2. Claude giao Codex review bằng Orca, chỉ gửi số PR và tiêu chí. Codex đăng báo cáo lên PR, mở đầu `[CODEX-REVIEW vòng N]`. Nếu Codex không đăng được lên GitHub: Codex ghi tệp báo cáo, Claude đăng nguyên văn và ghi rõ «đăng hộ Codex».
3. Claude sửa theo review của Codex, đẩy lại.
4. PR sửa mã phải có Actions `kiem-thu-windows` xanh (không thêm ca hỏng mới so với `tests/nen/kiem-thu-windows-ci.txt`) trước khi gắn `cho-duet`. Actions xanh không thay cổng nhanh hay cổng đầy đủ trên máy dựng (các ca trong nền không được Actions kiểm thật). Workflow `nhan-pr` (chạy mã của `main`, không chạy mã PR) tự gỡ `cho-duet` khi có commit mới và gắn lại khi lượt kiểm thử xanh, không mất ca và không thêm ca bỏ qua so với `main`; PR sửa tệp thước đo hay tệp cổng (QUY-TAC mục 2 điều 11, 12) được gắn `can-anh-duyet` thay vì `cho-duet` — khi đó Claude chỉ gắn tay `cho-duet` nếu anh Dũng bảo. Claude báo anh Dũng một dòng: số PR và đường dẫn. Duet ghi kết quả lên PR, mở đầu `[DUET vòng N]`.
5. Claude đọc kết quả Duet qua GitHub (`gh pr view --comments`).
6. Đúng một vòng nữa: sửa theo Duet → Codex review vòng 2 → Duet kiểm vòng 2.
7. Duet duyệt ở vòng 2 → Claude chạy lại cổng theo QUY-TAC mục 3c, rồi gộp vào `main`, đẩy lên GitHub, cập nhật SO-THEO-DOI và bàn giao. Duet vẫn chưa duyệt sau vòng 2 → DỪNG, báo anh Dũng bằng phương án A/B, không tự chạy vòng 3.

**Vòng việc vặt (Antigravity làm)**
1. Claude giao việc cho Antigravity bằng Orca, kèm worktree, nhánh riêng và phạm vi tệp được đụng.
2. Antigravity làm xong, đẩy nhánh, mở PR.
3. Codex review một lần, rồi Duet kiểm mù một lần (như vòng chính, bước 2–5).
4. Antigravity sửa theo cả hai nhận xét, đẩy lại, báo Claude.
5. Claude nhận lại, kiểm cổng, gộp (hoặc gộp vào nhánh việc chính nếu là phần phụ của nó).

**Nhãn PR:** `cho-codex` (chờ Codex review), `cho-duet` (chờ Duet kiểm), `duet-duyet`, `duet-chua-duyet` (kết quả Duet), `can-anh-duyet` (PR sửa tệp thước đo hay tệp cổng, chờ anh Dũng).
