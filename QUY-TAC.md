# QUY TẮC KỸ THUẬT — mã nguồn cổng tra cứu (kế thừa Project 7)

Áp dụng cho mọi người và mọi tác tử AI sửa mã trong thư mục này.
**Không sửa tệp này để một thay đổi qua được cổng.** Siết quy tắc thì được làm lặng lẽ; nới quy tắc phải ghi rõ trong bảng Ngoại lệ và có người duyệt.

Lập: 15/10/2026 · Kỹ sư trưởng: Claude · Người giao việc: anh Dũng (không lập trình, không duyệt từng bước; duyệt kết quả ở cổng).

## 1. Chuẩn

1. Chuẩn kỹ thuật là **Kế hoạch v2.1 của Project 7** (bản chụp trong kho: `D:\CLAUDE\phap-ly-du-an-bds\3-ban-giao\he-thong-phap-ly\ke-hoach-v2-1.md`, mã PLDA-BG-05).
2. Kiểm thử và v2.1 khác nhau thì theo v2.1. v2.1 không nói thì giữ hành vi hiện có và ghi lý do trong thông điệp lưu Git.
3. Ưu tiên sửa mã cho mọi kiểm thử hiện có đều đạt mà không phải sửa kiểm thử. Chỉ sửa kiểm thử khi (a) hai kiểm thử đòi hai điều trái nhau, (b) kiểm thử trái v2.1, hoặc (c) kiểm thử phụ thuộc máy cụ thể (đường dẫn Windows, trình duyệt cố định). Mọi lần sửa kiểm thử theo (a), (b) phải có dòng trong bảng Ngoại lệ (mục 4).
4. Mục tiêu và lộ trình: phương án hệ thống bản 1.2 (Claude Doc), sổ theo dõi `D:\he-thong-phap-ly-bds\SO-THEO-DOI.md`.
5. Quyết định làm rõ hoặc lệch v2.1 (người quyết định ghi trong ngoặc):
   - "khoản N Điều này", "điểm a khoản này": VALIDATED, có liên kết và dẫn chiếu ngược — đúng v2.1 §6 (anh Dũng, 24/10/2026).
   - "Điều này", "khoản này", "điểm này" đứng một mình: không liên kết, không gắn [~]; ghi NOT_A_CITATION với reason `self_reference` — lệch v2.1 §6 vì liên kết trỏ về chính chỗ đang đọc (anh Dũng, 25/10/2026).
   - Mã biểu mẫu nêu trần ("Mẫu II.2.2") trong cùng văn bản: SAME_DOC_DEFAULT (kỹ sư trưởng phân xử, đội kiểm soát K2 đồng ý).
   - Trong Điều sửa đổi đúng một văn bản có tên ("Điều 1. Sửa đổi, bổ sung một số điều của Luật Thủy sản"), dẫn chiếu không nêu văn bản hoặc nêu "Luật này" chỉ văn bản bị sửa: UNRESOLVED, reason `trong_dieu_sua_doi`, không liên kết về văn bản đang đọc; đại từ đứng một mình vẫn NOT_A_CITATION. Điều sửa "các luật có liên quan" giữ nguyên xử lý, vì mỗi khoản sửa một luật. Liên kết tới văn bản bị sửa làm ở bảng sửa đổi (kỹ sư trưởng, siết quy tắc, 02/11/2026).
   - Tên văn bản không số hiệu ("Luật Đầu tư"): theo dòng "Căn cứ" đầu văn bản nguồn (anh Dũng, 02/11/2026). Không có ở Căn cứ: nhắc cả văn bản bằng tên riêng viết hoa thì lấy bản đang có hiệu lực tại ngày tra — ngày dựng trang, `--ngay-tra` để đổi; ngày tra kẹp vào thời gian văn bản nguồn còn hiệu lực (nguồn chưa có hiệu lực: ngày bắt đầu; đã hết: ngày cuối còn hiệu lực), lần theo chuỗi thay thế cả hai chiều (anh Dũng, 03/11/2026). Nhắc kèm điều, khoản ("khoản 2 Điều 20 của Luật Đầu tư") hoặc cụm chung viết thường ("pháp luật xây dựng"): lấy bản đã ban hành tại thời điểm ban hành văn bản nguồn, lần ngược theo `supersedes` — số điều bản mới không tương ứng. Bản chọn được ngoài kho ngữ liệu hoặc không tra được: UNRESOLVED. Kiểm thử: `tests/test_dan_chieu_hieu_luc.py`.
   - Tiêu đề điều của mẫu hợp đồng, quyết định trong biểu mẫu ("Điều 4. Quyền và nghĩa vụ…"): NOT_A_CITATION, explicit_exclusion (kỹ sư trưởng, theo tinh thần loại trừ văn bản tư của v2.1).
   - Dẫn chiếu nội bộ trong biểu mẫu (nằm trong một Mẫu ở phụ lục, trỏ vào khoản, điểm, điều của chính mẫu: "điểm a khoản này", "khoản 1 Điều này"): NOT_A_CITATION, reason `bieu_mau_noi_bo`; "Thông tư này", điều khoản văn bản khác trong mẫu xử lý như cũ (anh Dũng, 03/11/2026; kiểm thử `tests/test_giao_dien_gd2b.py`).
   - Hiển thị v2.1 §12 (L6d, 03/11/2026): AMBIGUOUS là `<span class="cite-ambiguous" title="Cần xác minh">text</span>`, dấu ⚠️ vẽ bằng CSS `::before` để chữ trong trang giữ nguyên văn bản gốc khi chép, tìm (kỹ sư trưởng, lệch hình thức v2.1, giữ nguyên hình hiển thị). UNRESOLVED là `<em class="cite-external">`; title "Văn bản ngoài hệ thống", riêng reason `trong_dieu_sua_doi` là "Văn bản bị sửa đổi — liên kết ở bảng sửa đổi". Chữ đoạn văn thoát ký tự Markdown và đầu dòng theo §12. Ô "Được dẫn chiếu từ" ghi lời thường (`ids.nhan_nut`), mã chuẩn ở chú thích. Phần cuối văn bản có tiêu đề "Phần cuối văn bản" để mục lục có mục riêng.
   - Trang học từ bộ A3 (L6d phần 2, 08/11/2026; `scripts/render_a3.py`, gọi từ `render_md.py`): `docs/lich-hieu-luc.md` (ý 1: ma trận lĩnh vực × năm, dải mốc, dự kiến, "Phần còn thiếu") và `docs/chu-de/<chủ đề>.md` (ý 3: sơ đồ SVG vẽ sẵn, hàng theo `thu_bac` của thẻ, cạnh từ quan hệ trong thẻ và dẫn chiếu VALIDATED) sinh từ registry, thẻ và `sua-doi.yaml` của thư viện, `citations.json` — không ghi tay nội dung pháp lý trong mã. Ý 7: neo khoản, điểm (và nút không tiêu đề) là liên kết sâu rỗng chữ `<a id=X class="lien-ket-sau" href="#X">`, dấu ¶ do CSS vẽ; nút "In khổ A3" (`body.in-a3` → `@page kho-a3` A3 ngang) và "Chép liên kết" ở `docs/js/legal_a3.js`. Câu mở 22 trên giao diện: phần tử `data-ngay-kiem-tra` được `legal_a3.js` gắn lời nhắc khi quá 30 ngày tính theo ngày mở trang (trang tĩnh). Kiểm thử: `tests/test_trang_a3.py`.

## 2. Sàn — luôn áp dụng, không ngoại lệ trừ khi có dòng ở mục 4

1. Không xóa kiểm thử, không thêm bỏ qua (`pytest.skip`, `skipif`, `xfail`, `.skip(` trong JS), không rút bớt điều kiện kiểm tra. Kiểm thử chỉ được bỏ qua khi máy không có điều kiện chạy (ví dụ không có trình duyệt) và phải nêu lý do; cổng GĐ1 yêu cầu **0 kiểm thử bị bỏ qua** trên máy dựng.
2. Không xóa, không sửa ca kiểm thử vàng đã có (133 ca của Project 7 và ca thêm sau). Chỉ được thêm ca.
3. Ca vàng mới: ngữ cảnh và đoạn dẫn chiếu chép nguyên văn từ văn bản (canonical JSON); đáp án viết từ việc đọc văn bản **trước khi** chạy máy; người viết đáp án không đọc `data/citations/`, `data/reports/` hay kết quả máy cho tới khi đáp án đã lưu Git. Mỗi ca ghi căn cứ ở trường `can_cu`.
4. Không thêm chú thích tắt kiểm tra (`# noqa`, `# type: ignore`, `pragma: no cover`, `eslint-disable`), không để mã dở (`TODO`, `NotImplementedError`, `except: pass`, `except Exception: pass` mới).
5. Không hạ ngưỡng nào trong tệp này, trong kiểm thử, trong báo cáo cổng. Không đổi cách đếm để số đẹp hơn (bài học Gate 4: 97,69% báo cáo, thực tế 32/865).
6. Không dùng mạng ngoài trong mã và trong cổng tra cứu (chạy offline). Không đưa khóa API, mật khẩu vào mã. Ngoại lệ duy nhất: trợ lý chat của cổng (`docs/js/legal_ai.js`) theo quyết định 4 của phương án (xem E-GD1-05).
7. Không đưa dữ liệu dự án thật vào mã, kiểm thử, ca vàng. Chỉ dùng văn bản pháp luật công khai.
8. Mã gốc tại `D:\ANTIGRAVITY\project 7\legal-portal` chỉ đọc.
9. Mỗi thay đổi một lần lưu Git. Thông điệp tiếng Việt nêu: sửa gì, vì sao, căn cứ (mục v2.1, tên kiểm thử).
10. Số liệu báo cáo phải đo từ lần chạy thật, kèm lệnh tái tạo. Không chép số liệu từ báo cáo cũ.

## 3. Cổng giai đoạn 1 — máy kiểm bằng `python scripts/kiem_cong.py`

| Mã | Tiêu chí | Ngưỡng | Nguồn đo |
|---|---|---|---|
| C1 | Đường ống 8 công đoạn từ 3 tệp Word | 8/8 đạt, mã thoát 0 | `scripts/build_all.py --clean` |
| C2 | Gate 1 cấu trúc | đạt | `data/reports/gate1_report.json` |
| C3 | Gate 2 neo mã chuẩn, khung bảng, offline | 100% neo; 0 bảng thiếu khung; 0 tài nguyên ngoài | `gate2_report.json` |
| C4 | Gate 3 ca vàng | 100% ca đạt; 0 ca mồ côi | `gate3_report.json` |
| C5 | Gate 4 liên kết hai chiều | 100% trên **toàn bộ** cạnh; 0 liên kết hỏng | `gate4_report.json` |
| C6 | Kiểm thử Python, kể cả kiểm thử trình duyệt thật | 0 lỗi, 0 bỏ qua; 3 lần chạy liền cho cùng kết quả | `pytest tests` |
| C7 | Kiểm thử JavaScript | mọi tệp `tests/*.js` thoát 0 | `node` |
| C8 | Ca vàng mới | ≥ 10 ca có "NĐ-CP"; ≥ 40 ca nguồn TT 55; ≥ 5 ca trong ô bảng; 133 ca cũ nguyên vẹn | `kiem_cong.py` |
| C9 | Kiểm thử biết bắt sai cho "NĐ-CP" | bỏ chữ "Đ" trong biểu thức số hiệu → mọi ca "NĐ-CP" trỏ NĐ 96 phải hỏng; báo tỉ lệ ca hỏng | `kiem_cong.py` |
| C10 | Dựng lại cho cùng kết quả | 2 lần dựng sạch: dữ liệu, Markdown giống hệt (bỏ dấu thời gian) | `kiem_cong.py` |
| C11 | Sàn quy tắc so với mốc `goc-project7` | 0 vi phạm ngoài bảng Ngoại lệ | `kiem_cong.py` |
| H1 | Anh Dũng kiểm tay 30 liên kết chọn ngẫu nhiên | 0 sai | trang kiểm tay trong `ket-qua-gd1` |

Phần chênh đã biết: v2.1 (Gate 3 #4) đòi duyệt tay ≥ 50 cạnh mỗi cặp văn bản; GĐ1 kiểm 30 liên kết theo phương án 1.2. Ghi ở vấn đề mở của sổ theo dõi, tính lại ở GĐ2.

## 3a. Cổng giai đoạn 2a — máy kiểm bằng `python scripts/kiem_cong.py --gd 2a`

Theo phương án 1.3 (bảng cổng GĐ2a). Máy chạy lại toàn bộ C1–C11 và H1 của mục 3, rồi các tiêu chí dưới. "CHƯA KIỂM" tính là chưa đạt; tiêu chí làm ở bước sau báo "CHƯA KIỂM" cho tới khi có máy kiểm. Báo cáo: `data/reports/cong_gd2a.json`.

| Mã | Tiêu chí | Ngưỡng | Nguồn đo |
|---|---|---|---|
| A1 | C1–C11 của GĐ1 vẫn đạt khi đọc văn bản từ thư viện | C1–C11 đạt; `ingest_rules.json` có khóa `thu_vien.duong_dan`; mọi canonical JSON ghi `nguon_tep.nguon = thu_vien`, sha256 khớp metadata | `kiem_cong.py` |
| A2 | `registry.json`, `metadata.json` khớp thẻ văn bản | 100% khớp (`sinh_registry.py --kiem`); ca đột biến của `tests/test_sinh_registry.py` đạt mọi lần chạy | `kiem_cong.py` |
| A3 | Thẻ văn bản của mọi văn bản trong kho ngữ liệu đủ trường, `sha256` khớp tệp gốc, `bac_nguon` 1–7 và `nguon_tep` ghi việc đối chiếu, có `ngay_kiem_tra` | mọi văn bản trong `metadata.json` | `kiem_cong.py` |
| A4 | 20 ca "tại ngày X" cấp văn bản: anh chọn ngày, người chưa xem kết quả máy viết đáp án, anh duyệt, khóa băm trước lần chạy đầu | 20/20 đạt (`scripts/hieu_luc.py` so 6 trường mỗi ca); `tests/ca_tai_ngay_a4.json` khớp mã băm trong `tests/ca_tai_ngay_a4_khoa.json` (có người duyệt); ca đột biến của `tests/test_hieu_luc_tai_ngay.py` đạt mọi lần chạy | `kiem_cong.py` |
| A5 | `kiem_bao_mat.py` | 0 vi phạm; đã nạp danh sách từ cấm (ở vùng dữ liệu thật, ngoài Project và kho) | `kiem_bao_mat.py --tu-cam` |
| A6 | Mỗi công cụ mới có kiểm thử đột biến | mọi công cụ trong `CONG_CU_MOI` có tệp kiểm thử có ca đột biến, đạt mọi lần chạy; công cụ mới chưa đăng ký → không đạt | `kiem_cong.py` |
| A7 | Bundle Git khớp cây làm việc | KHỚP (nhánh `main`, mốc `goc-project7`, `quy-tac-gd1`, `cong-gd1-dat`; 0 tệp khác, thiếu, thừa) | `kiem_bundle.py` |
| A8 | `TINH-TRANG.md` tự sinh, khớp nguồn | `sinh_tinh_trang.py --kiem` khớp | `sinh_tinh_trang.py` |

## 3a-1. Đọc bản chuyển đổi và văn bản nhiều phần (L6b)

- Đường ống đọc theo thứ tự: `ban-chuyen-doi[.N].docx`, không có thì `original[.N].docx` (`thu_vien.tep_may_doc`). Số tệp phải bằng số tệp gốc; mỗi tệp có mã băm trong `sha256_cac_phan`, ghi vào `metadata.json` khóa `tep_doc`.
- Nối hai số Công báo: đầu số báo tới dòng "(Tiếp theo Công báo số …)", dòng "(Xem tiếp Công báo số …)" và tiêu đề Chương in lại giữ nguyên chữ, đánh dấu `noi_cong_bao`, không dựng cấu trúc, không dò dẫn chiếu. Thiếu dòng nối thì dừng, không đoán.
- Tiêu đề Chương, Mục, Điều nhận khi in đậm hoặc đúng số kế tiếp trong dãy. Khung chữ, Fallback chỉ chặn ở Gate 1 khi có chữ bên trong.

## 3b. Cổng giai đoạn 2b — máy kiểm bằng `python scripts/kiem_cong.py --gd 2b`

Theo `ke-hoach-L6.md` mục 5 (anh Dũng duyệt 31/10/2026). Máy chạy lại C1–C11, H1, A1–A8 rồi các tiêu chí dưới. **Đã có máy kiểm B0–B7** (B1, B5 ở L6b; B2, B3, B6 ở L6c; B0, B4, B7 ở L6d, 03/11/2026). "CHƯA KIỂM" tính là chưa đạt. B0: mọi C1–C11, H1, A1–A8 của cùng lượt chạy đạt. B4: `kiem-tay/gd2b-60-lien-ket.json` đủ 60 dòng, 0 sai, danh sách khớp danh sách `scripts/chon_lien_ket_kiem_tay.py --so 60 --phan-tang lon-nho` chọn lại trên dữ liệu hiện tại cùng hạt giống (mỗi cặp văn bản từ 50 liên kết trở lên lấy 2 dòng; phần còn lại rút ngẫu nhiên mỗi cặp nhỏ 1 dòng, cặp giữa hai văn bản khác nhau trước). B7: mỗi việc trong `BAN_DO_B7` của `kiem_cong.py` có kiểm thử và đạt ở mọi lần chạy pytest. B5 đo mở trang bằng Playwright (biến `LEGAL_PORTAL_PYTHON` hoặc môi trường trình duyệt kiểm thử), 5 lần, lấy lần chậm nhất; không đo được thì CHƯA KIỂM. Báo cáo: `data/reports/cong_gd2b.json`. B3: 26 ca cấp điều khoản ở 4 ngày X anh Dũng chọn (15/7/2024, 01/3/2025, 03/11/2026, 01/6/2027), tác tử mới viết mù theo `tests/ca_tai_ngay_b3_dac_ta.md` trên bản chụp `tests/the_gd2b_b3/` (thẻ, bảng sửa đổi, khóa băm từng tệp ở `MANIFEST-SHA256.txt`), anh duyệt, khóa ở `tests/ca_tai_ngay_b3_khoa.json` và lưu Git trước lần chạy đầu của `scripts/tra_cuu.py`; máy so 5 trường mỗi ca (hai danh sách so như tập hợp), cộng ca đột biến của `tests/test_tra_cuu.py`. B6: ca đột biến của `tests/test_tra_cuu.py`, `tests/test_kiem_phieu.py` đạt mọi lần chạy pytest. Sửa tệp ca hoặc bản chụp phải lập ngoại lệ mục 4. Bản chụp giữ nguyên từng byte nên, như `tests/the_gd2a/`, không đổi mã cũ trong ghi chú thẻ (`scripts/doi_ma.py`, `THU_MUC_LICH_SU`).

| Mã | Tiêu chí | Ngưỡng | Máy kiểm lập ở |
|---|---|---|---|
| B0 | C1–C11, H1, A1–A8 vẫn đạt trên kho ngữ liệu mới | đạt hết | L6d |
| B1 | Văn bản mới qua Gate 1–4; đếm máy hai cách khớp; mẫu người kiểm | 100% | L6b |
| B2 | Mã nút trong mọi sua-doi.yaml có thật; anh duyệt bảng | 100% | L6c |
| B3 | Ca tại ngày X cấp điều khoản, viết mù, khóa băm | ≥ 20 ca, đạt hết | L6c |
| B4 | Kiểm tay theo cặp, mẫu phân tầng | tổng 60 liên kết; 0 sai | L6d |
| B5 | Kích thước chỉ mục, thời gian mở trang | chỉ mục ≤ 10 MB (anh Dũng chốt 01/11/2026); trang nặng nhất mở ≤ 3 giây | L6b |
| B6 | tra_cuu.py, kiem_phieu.py có kiểm thử đột biến | đạt mọi lần chạy | L6c |
| B7 | Câu mở 8, 9, 13, 14, 22, 23; A3 ý 1, 3, 7 | mỗi việc có kiểm thử | L6d |

Bộ nạp theo nhóm thư viện (L6a): nhóm 1 dựng Chương/Điều/Khoản/Điểm; nhóm 2, 3 và mọi Công văn chỉ tách đoạn — mỗi đoạn, mỗi bảng là một nút `DOAN`, mã `<doc_id>::PA-<n>`, đếm liên tục từ 1, không lẫn nút Điều, Chương (Gate 1 kiểm). `metadata.json` mang trường `nhom` lấy từ thẻ.

## 4. Ngoại lệ đã duyệt

Mỗi dòng: kiểm thử hoặc quy tắc bị nới, lý do, điều kiện thay thế (phải chặt bằng hoặc hơn về nội dung), người duyệt.

| Mã | Tệp · kiểm thử | Thay đổi | Lý do | Điều kiện thay thế | Người duyệt | Ngày |
|---|---|---|---|---|---|---|
| E-GD1-01 | `tests/test_citation_cases.py` · `TestGoldSetIntegrity::test_gold_set_minimum_100_cases` | `len in (130, 133)` → `len >= 133` (giữ nguyên `>= 100`) | Thêm ca vàng GĐ1 (GOLD-GD1-*); chỉ thêm, không sửa ca cũ | 133 ca cũ được khóa bằng mã băm SHA-256 trong `tests/test_gold_set_gd1.py` (danh sách mã băm: `tests/gold_set_baseline_sha256.json`), kèm kiểm giữ thứ tự và định dạng tệp | Đội kiểm soát K1, 25/10/2026 | 15/10/2026 |
| E-GD1-02 | `tests/gold_set_citations.json` (22 ca gốc: GOLD-SDD-003…032, liệt kê ở `tests/gold_set_sua_doi.json`); `tests/test_citation_stress.py` · `test_relative_mention_tai_khoan_1_dieu_nay`; `tests/test_gold_set_gd1.py` · `test_all_133_ids_exist_once_and_hashes_unchanged` | 21 ca "khoản N Điều này" SAME_DOC_DEFAULT → VALIDATED; GOLD-SDD-026 → AMBIGUOUS; kiểm thử ứng suất đòi VALIDATED và đúng một cạnh thay vì "không cạnh"; kiểm thử khóa chấp nhận ca có trong sổ sửa đổi | Đáp án cũ trái v2.1 §6 (CAUTION); anh Dũng chọn "bấm được" ngày 24/10/2026; GOLD-SDD-026 trỏ sai đích ("PHỤ LỤC 1" không tồn tại) | Mỗi ca sửa ghi mã băm cũ và mới; mọi sửa khác vẫn bị kiểm thử khóa bắt; kiểm thử ứng suất kiểm cả trạng thái, đích và số cạnh | Đội kiểm soát K1, 25/10/2026 (giới hạn: 22 ca liệt kê, kiểm thử ứng suất, cơ chế khóa) | 24/10/2026 |
| E-GD1-03 | `tests/test_live_cdp_m7.py` · kiểm vị trí nút tìm kiếm (3 kiểm thử) | Đòi `position: fixed` của chính nút → đòi nút cố định HOẶC nằm trong thanh đầu trang `fixed`/`sticky`, và còn hiện sau khi cuộn xuống cuối trang | Hai kiểm thử trái nhau (QUY-TAC 1.3a): `test_live_cdp_m8` (đợt M8, sau) đòi nút nằm trong `.md-header__inner` | Thêm kiểm tra thực tế: nút vẫn trong khung nhìn sau khi cuộn hết trang | Đội kiểm soát K1, 25/10/2026 | 24/10/2026 |
| E-GD1-04 | `tests/gold_set_citations.json` · bỏ GOLD-GD1-039, GOLD-GD1-047, GOLD-GD1-049 | Bỏ 3 ca GĐ1 chưa từng được duyệt | 039: hai đội giải độc lập cho hai đáp án (AMBIGUOUS / NOT_A_CITATION), v2.1 không có quy tắc cho tham chiếu nội bộ biểu mẫu nên không đủ chắc làm ca vàng; 047, 049 trùng nguyên văn ca 027, 026 (K1, B2) | 2 ca SAME_DOC_DEFAULT mới do đội kiểm soát K2 viết độc lập, chưa xem kết quả máy (GD1-050, 051; ca thứ ba GD1-052 không lấy vì dùng lại nút nguồn đã có); trường reason của GD1-045, 046, 048 đổi implicit_article → null cho thống nhất; toàn bộ 181 ca khóa mã băm (`tests/gold_set_khoa_gd1.json`), có kiểm thử cấm ca trùng | K1 (k1/ket-qua-k1.md), 25/10/2026 | 25/10/2026 |
| E-GD1-05 | QUY-TAC §2.6 · `docs/js/legal_ai.js` | Trợ lý chat của cổng được gọi dịch vụ AI qua mạng | Quyết định 4 của phương án (12/10/2026): giữ trợ lý cho hỏi đáp văn bản công khai, có cảnh báo không nhập thông tin dự án, bật chặn huấn luyện trên OpenRouter | Phần tra cứu, liên kết, tìm kiếm vẫn chạy offline (Gate 2 đếm 0 tài nguyên ngoài); trợ lý không gửi gì khi chưa có khóa do người dùng nhập | anh Dũng (quyết định phương án 12/10/2026) | 25/10/2026 |
| E-GD1-06 | `tests/test_toc_scroll.py` · `test_mkdocs_clean_build` | Bỏ `assert os.path.exists(MKDOCS_BIN)` (đường dẫn `.venv/Scripts/mkdocs.exe` chỉ có trên Windows) | Phụ thuộc máy cụ thể (QUY-TAC 1.3c) | Chạy mkdocs bằng chính Python đang chạy kiểm thử, vẫn đòi dựng thành công | K1 (k1/ket-qua-k1.md), 25/10/2026 | 25/10/2026 |
| E-GD1-07 | `tests/gold_set_citations.json` (11 ca: GOLD-SDD-026…030, GOLD-GD1-001, 016, 018, 021, 028, 029, liệt kê ở `tests/gold_set_sua_doi.json`); `tests/test_gold_set_gd1.py` · `test_all_133_ids_exist_once_and_hashes_unchanged`, `test_toan_bo_ca_vang_khoa_ma_bam_gd1` | Nút nguồn `TT55-2026::D5::K3` → `TT55-2026::TRL`; vị trí bảng `o_bang.block` 4 → 3 (6 ca trong ô bảng); sửa câu căn cứ GD1-001. Hai kiểm thử khóa nhận ca sửa nhiều lần nếu các dòng sổ sửa đổi nối đúng mã băm | Kiểm tay H1 (25/10/2026) bắt sai 5/30: bảng Danh mục mẫu và khối Nơi nhận của TT 55 bị gán vào khoản 3 Điều 5 (điều khoản thi hành); ca vàng đã chép theo cấu trúc sai này. Đích và trạng thái của 11 ca không đổi | Mỗi bước sửa ghi mã băm cũ, mới; máy kiểm cổng đòi mọi bước viện ngoại lệ đã duyệt; thêm `tests/test_phan_cuoi_van_ban.py` (12 kiểm thử, cả đột biến trên văn bản giả) — chạy trên mã cũ thì 9/12 hỏng (3 còn đạt: 2 kiểm thử của Luật 143 và 1 kiểm thử đối chứng) | anh Dũng, 25/10/2026 | 25/10/2026 |
| E-GD2-09 | `tests/test_doi_ma.py` · `test_so_sua_doi_ca_vang_ghi_du_181_dong_e_gd2_01` | `len(dong) == len(ca) == 181` → 181 dòng E-GD2-01 khớp đúng tập ca trừ 22 ca GOLD-NV, `len(ca) == 181 + 22` | Câu mở 8: thêm 22 ca GOLD-NV viết mù thay 22 ca ngữ cảnh tự đặt (ca cũ giữ nguyên); kiểm thử ghi cứng tổng số ca bằng số ca của đợt đổi mã | Chặt hơn: so cả tập mã ca, không chỉ số lượng; 22 ca mới khóa băm ở `tests/gold_set_khoa_nv.json`, kiểm ở `tests/test_gold_set_gd1.py` (có đột biến) | anh Dũng, 03/11/2026 | 03/11/2026 |
| E-GD2-08 | `tests/test_toc_adversarial_m7.py` · `test_cross_document_browser` | Số mục mục lục ghi cứng 66 → 67 (Luật 143), 7 → 8 (TT 55) | Câu mở 13 (anh duyệt kế hoạch L6): mỗi văn bản có thêm mục "Phần cuối văn bản"; kiểm thử ghi cứng số mục cũ (QUY-TAC 1.3a) | Thêm câu kiểm đúng 1 mục mới trỏ phần cuối (`-TRL`); mọi câu kiểm khác giữ nguyên | anh Dũng, 03/11/2026 | 03/11/2026 |
| E-GD2-07 | `tests/gold_set_citations.json` · GOLD-UNR-001; `tests/test_dan_chieu_noi_bo.py` · `test_khong_tim_duoc_ban_cu_thi_khong_lien_ket` → `test_ca_luat_theo_ban_dang_co_hieu_luc` | Ca vàng: kết quả đợi UNRESOLVED → VALIDATED, đích `L58-2024-QH15::PRE`; chuỗi băm ở `tests/gold_set_sua_doi.json`. Kiểm thử: Luật Nhà ở nhắc "Luật Đất đai" đợi VALIDATED `L31-2024-QH15::PRE` thay vì không liên kết | Anh chốt quy tắc mới ở mục 1: nhắc cả luật, không có ở Căn cứ → bản đang có hiệu lực tại ngày tra, kẹp vào thời gian văn bản nguồn còn hiệu lực; hai câu kiểm cũ theo quy tắc 02/11 | Giữ nguyên câu ngữ cảnh, nút nguồn, span; ý "không tìm được bản cũ thì không liên kết" kiểm ở `tests/test_dan_chieu_hieu_luc.py` (nguồn hết hiệu lực, ngày tra trước khi bản mới có hiệu lực) | anh Dũng, 03/11/2026 | 03/11/2026 |
| E-GD2-06 | `tests/gold_set_citations.json` · GOLD-UNR-002 | Kết quả đợi UNRESOLVED → VALIDATED, đích `L135-2025-QH15::PRE`; chuỗi băm ở `tests/gold_set_sua_doi.json` | Ca đợi không tra được chỉ vì Luật Xây dựng ngoài kho ngữ liệu; nạp Luật 135/2025 (03/11/2026) nên máy tra được. Anh chốt: Luật 143 dẫn luật chuyên ngành theo bản đang có hiệu lực, tại ngày tra là 135/2025 | Giữ nguyên câu ngữ cảnh, nút nguồn, span; 1 ca | anh Dũng, 03/11/2026 | 03/11/2026 |
| E-GD2-05 | `tests/gold_set_citations.json` · GOLD-AMB-001…006, 011…020 (16 ca) | `span`, `mention_text` "điểm a" → "điểm a khoản này"; kết quả đợi AMBIGUOUS → VALIDATED, đích là điểm cùng khoản; chuỗi băm ở `tests/gold_set_sua_doi.json` | Ca cũ trái quyết định ở mục 1.5 ("điểm a khoản này" là VALIDATED, đúng v2.1 §6); máy cũ tách "điểm a" khỏi "khoản này" | Giữ nguyên câu ngữ cảnh, nút nguồn; thêm `tests/test_dan_chieu_noi_bo.py`; điểm không có thật vẫn AMBIGUOUS, không liên kết | anh Dũng, 02/11/2026 | 02/11/2026 |
| E-GD2-04 | `tests/test_doi_ma.py` (2 ca), `tests/test_gold_set_gd1.py`, `tests/test_kiem_cong_gd.py` · `test_a3_dat_voi_the_that`, `tests/test_sinh_registry.py` (2 ca), `tests/test_final_acceptance.py`, `.js` (kích thước chỉ mục; mở rộng: `Relevance precedence` tìm rộng hơn 25 kết quả, `Single-digit` coi tiêu đề nhắc đúng số là không lọt), `tests/test_m2_ingest.py`, `tests/test_e2e_portal.py` (3 ca), `tests/test_challenger_m6_it2.js`, `tests/test_search_adversarial.js`, `tests/test_search_challenger_it2.js` (cùng cách; điều không tồn tại đổi 113, 200 → 261, 500; mở rộng 03/11/2026, anh duyệt: "Điều 52" tìm rộng 25 kết quả khi thêm Luật 135/2025, thêm câu kiểm mọi kết quả khớp thẳng đứng trên dẫn chiếu chéo) | Danh sách, số văn bản ghi cứng 3 → đọc `metadata.json`, `tep_doc`; trần chỉ mục 2,5 MB → 10 MB | Kho ngữ liệu mở rộng theo `ke-hoach-L6.md`; câu kiểm tra giữ nguyên ý | Ngưỡng B5 chốt lại nếu chỉ mục vượt 10 MB | anh Dũng, 01/11/2026 | 01/11/2026 |
| E-GD2-03 | `tests/gold_set_citations.json` · GOLD-UNR-008, GOLD-UNR-009, GOLD-UNR-017, GOLD-GD1-042 | Kết quả đợi UNRESOLVED → VALIDATED, đích trong L67-2025-QH15, L31-2024-QH15, ND19-2026-CP; chuỗi băm ở `tests/gold_set_sua_doi.json` | Ca đợi không tra được chỉ vì văn bản đích ngoài kho ngữ liệu; L6b đưa văn bản vào nên máy tra đúng | anh Dũng, 01/11/2026 | 01/11/2026 | 4 ca |
| E-GD2-02 | `tests/test_kiem_cong_gd.py` · `test_dot_bien_gd_khong_co_bi_tu_choi` | Giá trị thử `--gd 2b` → `--gd 3`; giữ nguyên câu kiểm tra | Kiểm thử trái việc đã duyệt ở `ke-hoach-L6.md` (QUY-TAC 1.3a): nó đòi `2b` bị từ chối trong khi L6a phải thêm bộ `--gd 2b` | Vẫn đòi giai đoạn chưa khai báo bị từ chối, mã thoát 2; thêm các ca đột biến khung GĐ2b trong cùng tệp | anh Dũng, 01/11/2026 | 01/11/2026 |
| E-GD2-01 | Đổi mã văn bản một lần (GĐ2a): `tests/cdp_eval.py`, `tests/gold_set_citations.json`, `tests/test_adversarial_m8.js`, `tests/test_adversarial_m8_cdp.py`, `tests/test_anchor_stress.py`, `tests/test_challenger_m6_it2.js`, `tests/test_challenger_m8_2.js`, `tests/test_citation_cases.py`, `tests/test_citation_stress.py`, `tests/test_e2e_portal.py`, `tests/test_final_acceptance.js`, `tests/test_final_acceptance.py`, `tests/test_gate4_ranh_gioi_nut.py`, `tests/test_gold_set_gd1.py`, `tests/test_ids.py`, `tests/test_kiem_bao_mat.py`, `tests/test_live_cdp_m7.py`, `tests/test_live_cdp_m8.py`, `tests/test_m1_staging.py`, `tests/test_m2_ingest.py`, `tests/test_m4_render.py`, `tests/test_mutations.py`, `tests/test_offline_search.py`, `tests/test_phan_cuoi_van_ban.py`, `tests/test_search.js`, `tests/test_search_adversarial.js`, `tests/test_search_challenger_it2.js`, `tests/test_search_stress.js`, `tests/test_toc.js`, `tests/test_toc_adversarial_m7.py`, `tests/test_toc_scroll.py`, `tests/test_ux.js`, `tests/test_ux_enhancements.py`, `tests/verify_m1_mutations.py`; `tests/test_gold_set_gd1.py` · `test_all_133_ids_exist_once_and_hashes_unchanged`, `test_toan_bo_ca_vang_khoa_ma_bam_gd1`; mọi tệp mã nguồn, cấu hình, JS | Mã kiểu cũ của Project 7 (`L143-2025`, `ND96-2026`, `TT55-2026`, `L61-2020`, `LDTC`, `LDN-2020`, `LKDBDS-2023`, `ND31-2021`, `ND19-2025`, `ND19-2026`, `ND239-2025`, `TT03-2021`, `TT25-2023`, `TT06-2025`) → mã K1 có cơ quan ban hành (`L143-2025-QH15`, `ND96-2026-CP`, `TT55-2026-BTC`, `L61-2020-QH14`, `L39-2019-QH14`, `L59-2020-QH14`, `L29-2023-QH15`, `ND31-2021-CP`, `ND19-2025-CP`, `ND19-2026-CP`, `ND239-2025-CP`, `TT03-2021-BKHDT`, `TT25-2023-BKHDT`, `TT06-2025-BKHDT`) bằng `scripts/doi_ma.py` theo bảng `ids.MA_CU`; 181 ca vàng đổi mã trong `source_doc`, `source_node`, `expected_targets`, khóa băm lại; câu kiểm tra có mã cũ trong các tệp kiểm thử trên đổi theo cùng cách | KHO-02 1.4.0 mục 14 (quyết định L0, 25/10/2026): mã phải đọc ra cơ quan ban hành; ngoại lệ duy nhất cho phép đổi mã đã cấp là đợt đổi này | Chỉ thay nguyên văn mã theo bảng ánh xạ, không đổi ngữ cảnh, đích, trạng thái, số câu kiểm tra; mỗi ca vàng ghi mã băm cũ và mới vào `tests/gold_set_sua_doi.json`; `doi_ma.py --kiem` đòi 0 mã cũ còn lại ngoài tệp lịch sử; `tests/test_ma_k1.py` đòi mọi `doc_id` theo K1 và khớp thẻ thư viện; cổng GĐ1 chạy lại phải đạt 12/12 | anh Dũng (duyệt nguyên tắc 25/10/2026; xác nhận lần cuối 25/10/2026, cuộc L4b) | 25/10/2026 |

Anh Dũng xác nhận cả 6 ngoại lệ E-GD1-01 … 06 ngày 25/10/2026. Anh Dũng duyệt E-GD1-07 ngày 25/10/2026 (sau kiểm tay H1 lần 1). Anh Dũng xác nhận lần cuối E-GD2-01 ngày 25/10/2026 (cuộc L4b). Anh Dũng xác nhận E-GD2-02 ngày 01/11/2026.

## 5. Mốc so sánh

- `goc-project7`: mã gốc chép nguyên trạng ngày 15/10/2026.
- `va-9-cho`: sau khi áp tệp vá 9 chỗ (bàn giao 13/10/2026).

## 6. Cách chạy

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.lock      (Windows)
.venv/bin/pip install -r requirements.lock          (Linux, macOS)
python scripts/build_all.py --clean
python scripts/kiem_cong.py                          (cổng GĐ1 đầy đủ)
python scripts/kiem_cong.py --gd 2a --tu-cam <tệp>   (cổng GĐ2a)
python scripts/kiem_cong.py --gd 2b --tu-cam <tệp>   (cổng GĐ2b, B0–B7)
python scripts/sinh_registry.py --ghi | --kiem        (registry.json, metadata.json từ thẻ thư viện)
python scripts/doi_ma.py --kiem                      (0 mã văn bản kiểu cũ còn lại)
python scripts/hieu_luc.py --doc-id <doc_id> --ngay YYYY-MM-DD   (hiệu lực cấp văn bản tại ngày X, từ thẻ)
python scripts/hieu_luc.py --kiem-ca tests/ca_tai_ngay_a4.json --khoa tests/ca_tai_ngay_a4_khoa.json   (A4)
python scripts/kiem_bundle.py <bundle> --cay .       (bundle khớp cây làm việc)
python scripts/kiem_bao_mat.py --tu-cam <tệp>        (bảo mật)
python scripts/sinh_tinh_trang.py --kho D:\CLAUDE --so-theo-doi ..\SO-THEO-DOI.md --bundle ..\00-ban-giao\ma-nguon-git.bundle
```

Đường ống đọc tệp gốc từ thư viện `D:\CLAUDE\van-ban-phap-luat` (khóa `thu_vien.duong_dan` trong `ingest_rules.json`); máy khác đặt biến môi trường `THU_VIEN_VBPL` trỏ tới bản sao thư viện. Thẻ bổ sung (bản xem trước phiếu chưa thực hiện) khai tạm ở `thu_vien.them`; hiện không dùng (bỏ ở L4b sau PĐX-2026-016).

Kiểm thử trình duyệt dùng Edge hoặc Chrome. Đặt biến môi trường `LEGAL_PORTAL_BROWSER` trỏ tới tệp chạy trình duyệt nếu máy không ở chỗ mặc định. `tests/browser_helper.py` thử lần lượt mọi trình duyệt tìm thấy (Edge, Chrome, trên PATH, Chromium của Playwright) với `--headless=new` rồi `--headless`, nhớ cách chạy được cho cả lượt kiểm thử; trình chạy thoát mã 0 (Edge trên Windows chuyển sang tiến trình khác) vẫn được chờ thêm 8 giây (L5, 25/10/2026). Trên Windows luôn thêm `--do-not-de-elevate`: chạy dưới quyền quản trị, Chromium tự khởi động lại không quyền và thoát, mất DevTools (L5 lần 6, 25/10/2026). Truy vấn PowerShell tìm tiến trình theo hồ sơ phải loại chính nó (`$PID`), vì dòng lệnh của nó cũng chứa tên hồ sơ (L5 lần 7, 26/10/2026). Dọn trình duyệt sau khi chuyển tiến trình: dừng tiến trình chính (không có `--type=`) trước, lặp lại tới khi không còn tiến trình nào theo hồ sơ (tối đa 15 giây), không tính trình chạy đã thoát; kiểm thử hỏng phải in danh sách tiến trình còn sót; cổng giữ lại `junit-c6-*.xml` và thông báo lỗi trong báo cáo (L5 lần 8, 26/10/2026). Hand-off được xác định bằng việc tiến trình đã khởi động tự thoát mã 0 — trước hay sau khi DevTools trả lời đều tính, không dựa vào thứ tự thời gian; `close()` luôn dọn theo hồ sơ dù có hand-off hay không. Kiểm thử mô phỏng hand-off khởi động trình duyệt bằng Python tách tiến trình, không dùng `start` của cmd.exe (qua ShellExecute, có thể chỉ trả về khi trình duyệt đã lên); kiểm thử đột biến cách dọn cũ dừng từng PID, không dừng cả cây (`taskkill /T` dọn luôn con mới sinh làm đột biến không lộ) (L5 lần 9, 26/10/2026). Kiểm thử có Git hoặc so byte phải ghi tệp bằng byte và đặt `core.autocrlf false` (Windows đổi xuống dòng).
