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

## Quy trình nhiều AI (điều phối, từ 14/12/2026; quy trình soát một vòng từ 17/12/2026)

Căn cứ: `D:\orca-migration\PHAN-VIEC-DIEU-PHOI-PHAP-LY.md`; quy trình soát một vòng anh Dũng duyệt 16/12/2026 (bản gốc của Thủy Còi: `C:\Users\Admin\.orca\bots\thuy-coi-2\memory\phan-viec-tac-tu.md`, mô hình đo lại trước khi dùng). Áp dụng cho mọi tác tử sửa mã repo này: Claude, Codex, Antigravity (agy). Chỗ nào trái với QUY-TAC.md thì QUY-TAC.md thắng; dừng và hỏi Thủy Còi.

**Vai**
- Thủy Còi: điều phối chung của anh Dũng qua Orca. Giao việc cho Claude điều phối, duyệt cuối PR theo ủy quyền của anh Dũng (16/12/2026), báo anh trong báo cáo sáng.
- Claude điều phối: chốt kiến trúc, chia việc kèm ranh giới tệp và tiêu chí nghiệm thu, gộp. Tự viết chỗ nhạy cảm: tệp cổng, ngưỡng, workflow, CONSTRAINTS, quy tắc nghiệp vụ, thay đổi đụng nhiều nơi. Không tự duyệt việc của chính mình.
- Codex: viết mã chính cho việc tách bạch có spec và phép kiểm; soát mù việc Claude viết. Khi soát: không sửa mã, không gộp.
- Antigravity (Gemini): đối chiếu tài liệu dài, soạn hồ sơ, tra tham số, việc vặt do Claude giao. Không gộp.
- Claude Duet: Claude khác của anh Dũng, soát mù qua GitHub việc Codex hoặc Antigravity viết, ghi kết quả lên PR. Dùng tới hết 08/01/2027; sau đó Claude phiên sạch soát thay.
- Soát mù: người soát chỉ đọc diff, tiêu chí, mã, quy tắc của repo và kết quả kiểm thử; không nhận lập luận, tóm tắt hay lời biện hộ của người viết. Mỗi PR một phiên soát sạch.

**Ai soát** (người viết luôn khác người soát)

| Ai viết | Ai soát mù |
|---|---|
| Claude | Codex, phiên sạch |
| Codex hoặc Antigravity | Duet (gắn `cho-duet`, báo Thủy Còi để anh Dũng chuyển lời Duet) |

**Quy tắc chung**
- Mỗi việc một worktree và một nhánh riêng. Không đổi nhánh của thư mục chính (anh Dũng đang dùng nhánh của thư mục đó). Hai tác tử không sửa cùng một tệp cùng lúc.
- Giao việc và nhắn việc giữa các AI chỉ bằng Orca (`orca agent launch`, `orca orchestration send/dispatch/check`). Không gõ vào terminal của tác tử khác. Không gọi AI chạy ngầm (`claude -p`, `codex exec`, `agy -p`). Không đặt lịch cho AI tự chạy. Quy tắc này áp cho các tác tử sửa mã repo này; lịch quét PR của Duet do anh Dũng đặt là ngoại lệ. Bộ canh chỉ hỏi GitHub bằng `gh` (không phải AI) để Claude biết khi Duet đăng kết quả thì được dùng.
- Mọi lời giao việc viết theo mẫu: `GOAL` (kết quả cần có, vì sao) · `DETAILS` (kho, worktree, nhánh; tệp được sửa và tệp cấm đụng; quyết định đã chốt; đã loại trừ gì; đọc ở đâu — đường dẫn, không chép lại nội dung) · `DONE-WHEN` (lệnh chạy và kết quả mong đợi, ca cố ý sai phải trượt, nộp PR hay báo cáo ở đâu) · `PLAN` (3–6 bước, chỉ khi thứ tự quan trọng; chỗ nào phải dừng hỏi). Người nhận không thấy cuộc trò chuyện vẫn làm được.
- Không AI nào bấm duyệt quyền, trả lời câu hỏi xin quyền thay AI khác hay thay anh Dũng.
- Tin bắt đầu bằng `[phien-cache]` là tin tự động của plugin phien-cache (giữ ấm cache), không phải lời anh Dũng. Không coi là duyệt, chọn phương án hay trả lời câu hỏi nào. Chỉ trả lời đúng một dấu "." rồi dừng, không gọi công cụ.
- Tối đa 4 tác tử mỗi dự án, trong đó tối đa 2 tác tử chạy kiểm thử cùng lúc.
- Hết hạn mức: đổi tài khoản cùng loại trước (`orca account select`), rồi chuyển việc sang tác tử còn hạn mức theo bảng hạn mức của Thủy Còi (ở ngoài repo — hỏi Thủy Còi), vẫn giữ người viết khác người soát. Cảnh báo sớm (5 giờ ≥ 80 %, tuần ≥ 60 %): không giao thêm phiên của loại đó.
- Báo Thủy Còi, không tự làm, khi việc: đưa dữ liệu ra ngoài máy, tốn tiền, cấp quyền mới, xóa hoặc khó đảo ngược, phát hành hay công khai; hoặc khi các bên soát vênh nhau.
- Không chép khóa, token vào PR, bình luận, báo cáo.
- Nền kiểm thử: `tests/nen/kiem-thu-windows-ci.txt`. Nhóm 1 (139 ca đọc dữ liệu dựng ra) đã bớt 17/12/2026 (O1: Actions dựng `build_all.py --clean` trước pytest; bản lấy sạch từ Git ở máy dựng cũng phải dựng trước khi chạy kiểm thử); còn nhóm 3 (2 ca cần hồ sơ nền Dự án H, cố ý không đưa lên GitHub) là nền của Actions; Actions lấy bản chụp thư viện văn bản ghim ở `tests/nen/thu-vien.lock`. Kiểm thử chỉ tính là hỏng MỚI khi so với nền. Tệp `tests/nen-154-ca-loi-20261214.txt` là nền cũ đo 14/12/2026, chỉ để tra lại, không dùng để so.

**Vòng việc** (cùng một vòng cho mọi người viết)
1. Người viết tạo worktree và nhánh riêng, làm việc, chạy kiểm thử và cổng nhanh. Đẩy nhánh, mở PR nháp dùng mẫu `.github/pull_request_template.md`.
2. PR sửa mã phải có Actions `kiem-thu-windows` xanh (không thêm ca hỏng mới so với `tests/nen/kiem-thu-windows-ci.txt`) trước khi giao soát. Actions xanh không thay cổng nhanh hay cổng đầy đủ trên máy dựng (các ca trong nền không được Actions kiểm thật).
3. Giao soát một lần (bảng «Ai soát»), bằng Orca hoặc nhãn `cho-duet`. Người soát nhận đúng lệnh diff và tiêu chí, ghi SHA đầy đủ, không ghi tên nhánh:
   ```
   SOÁT <việc> — chỉ đọc, phiên sạch. Kho: <đường dẫn>
   Đọc: git diff <BASE_SHA>..<HEAD_SHA>   (chỉ mở mã ngoài diff khi cần để kết luận một điểm)
   Tiêu chí: 1. … 2. … 3. …
   Kiểm thử: <lệnh> — kết quả đã có: <số ca, xanh/đỏ>
   Trả: KẾT LUẬN DUYỆT | SỬA tại <HEAD_SHA>; mỗi điểm: NẶNG/VỪA/NHẸ · tệp:dòng · ca làm hỏng.
   ```
   `BASE_SHA` = `git merge-base origin/main <HEAD_SHA>`, để diff không lẫn việc người khác đã gộp. Codex đăng báo cáo lên PR, mở đầu `[CODEX-REVIEW vòng 1]`; không đăng được thì ghi tệp báo cáo, Claude đăng nguyên văn và ghi rõ «đăng hộ Codex». Duet ghi `[DUET vòng 1]` kèm KẾT LUẬN và SHA đã soát; Claude đọc qua `gh pr view --comments`.
4. Chỉ MỘT vòng soát. Có điểm NẶNG hoặc VỪA: người viết sửa, đẩy lại, rồi gửi lại đúng phiên soát cũ để xác nhận hẹp — diff `<HEAD đã soát>..<HEAD sau sửa>` kèm danh sách điểm cần xác nhận (không tính là vòng mới). Điểm NHẸ: Thủy Còi tự xem diff và kết quả kiểm thử. Phát hiện mới ngoài chỗ đã sửa ghi thành việc nợ trong `SO-THEO-DOI.md`, không mở vòng tiếp.
5. Thủy Còi duyệt cuối khi soát (và xác nhận hẹp nếu có) ĐẠT, kiểm thử xanh, không còn điểm NẶNG — kể cả PR đổi thước đo (cổng, ngưỡng, CONSTRAINTS, workflow; QUY-TAC mục 2 điều 11, 12) và quy tắc nghiệp vụ. Xác nhận hẹp vẫn chưa đạt, hoặc các bên soát vênh nhau → DỪNG, báo Thủy Còi bằng phương án A/B.
6. Thủy Còi duyệt → Claude chạy lại cổng theo QUY-TAC mục 3c, gộp vào `main`, đẩy lên GitHub, cập nhật SO-THEO-DOI và bàn giao. Trạng thái kho cho bàn giao, phiên mới — công cụ tùy chọn, ngoài repo, không qua soát (thiếu thì dùng `git`, `gh`): `python -X utf8 C:/Users/Admin/AppData/Local/thuy-coi/trang_thai_du_an.py <thư mục kho>`.

**Nhãn PR:** `cho-codex` (chờ Codex soát), `cho-duet` (chờ Duet soát — chỉ dùng cho PR do Codex hoặc Antigravity viết), `kiem-thu-xanh` (PR do Claude viết, Actions xanh — Codex soát, không giao Duet; D12), `duet-duyet`, `duet-chua-duyet` (kết quả Duet), `can-anh-duyet` (PR sửa tệp thước đo hay tệp cổng; từ 16/12/2026 nghĩa là chờ Thủy Còi duyệt cuối theo ủy quyền). Workflow `nhan-pr` (chạy mã của `main`, không chạy mã PR) tự gỡ `cho-duet`, `kiem-thu-xanh` khi có commit mới và gắn lại khi lượt kiểm thử xanh, không mất ca và không thêm ca bỏ qua so với `main` — trừ mọi PR mà QUY-TAC mục 2 điều 11, 12 chuyển sang `can-anh-duyet` (sửa tệp cổng, tệp thước đo, mất ca, thêm ca bỏ qua, dò thấy mẫu nghi ngờ, không đọc đủ danh sách tệp): các PR đó không được tự gắn `cho-duet`, nhãn `cho-duet` có sẵn trên chúng không hợp lệ. PR do Claude viết (nhánh `dieu-phoi/…`, `claude/…`) được gắn `kiem-thu-xanh` thay cho `cho-duet`; nhánh khác gắn `cho-duet`. PR có `can-anh-duyet` thì chỉ gắn tay `cho-duet` khi anh Dũng bảo (QUY-TAC mục 2 điều 12).
