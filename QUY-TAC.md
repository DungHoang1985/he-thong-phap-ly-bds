# QUY TẮC KỸ THUẬT — mã nguồn cổng tra cứu (kế thừa Project 7)

Áp dụng cho mọi người và mọi tác tử AI sửa mã trong thư mục này.
**Không sửa tệp này để một thay đổi qua được cổng.** Siết quy tắc thì được làm lặng lẽ; nới quy tắc phải ghi rõ trong bảng Ngoại lệ và có người duyệt.

Lập: 15/10/2026 · Kỹ sư trưởng: Claude · Người giao việc: anh Dũng (không lập trình, không duyệt từng bước; duyệt kết quả ở cổng).

## 1. Chuẩn

1. Chuẩn kỹ thuật là **Kế hoạch v2.1 của Project 7** (bản chụp trong kho: `D:\CLAUDE\phap-ly-du-an-bds\3-ban-giao\he-thong-phap-ly\ke-hoach-v2-1.md`, mã PLDA-BG-05).
2. Kiểm thử và v2.1 khác nhau thì theo v2.1. v2.1 không nói thì giữ hành vi hiện có và ghi lý do trong thông điệp lưu Git.
3. Ưu tiên sửa mã cho mọi kiểm thử hiện có đều đạt mà không phải sửa kiểm thử. Chỉ sửa kiểm thử khi (a) hai kiểm thử đòi hai điều trái nhau, (b) kiểm thử trái v2.1, hoặc (c) kiểm thử phụ thuộc máy cụ thể (đường dẫn Windows, trình duyệt cố định). Mọi lần sửa kiểm thử theo (a), (b) phải có dòng trong bảng Ngoại lệ (mục 4).
4. Mục tiêu và lộ trình: phương án hệ thống bản 1.2 (Claude Doc), sổ theo dõi `D:\he-thong-phap-ly-bds\SO-THEO-DOI.md`.

## 2. Sàn — luôn áp dụng, không ngoại lệ trừ khi có dòng ở mục 4

1. Không xóa kiểm thử, không thêm bỏ qua (`pytest.skip`, `skipif`, `xfail`, `.skip(` trong JS), không rút bớt điều kiện kiểm tra. Kiểm thử chỉ được bỏ qua khi máy không có điều kiện chạy (ví dụ không có trình duyệt) và phải nêu lý do; cổng GĐ1 yêu cầu **0 kiểm thử bị bỏ qua** trên máy dựng.
2. Không xóa, không sửa ca kiểm thử vàng đã có (133 ca của Project 7 và ca thêm sau). Chỉ được thêm ca.
3. Ca vàng mới: ngữ cảnh và đoạn dẫn chiếu chép nguyên văn từ văn bản (canonical JSON); đáp án viết từ việc đọc văn bản **trước khi** chạy máy; người viết đáp án không đọc `data/citations/`, `data/reports/` hay kết quả máy cho tới khi đáp án đã lưu Git. Mỗi ca ghi căn cứ ở trường `can_cu`.
4. Không thêm chú thích tắt kiểm tra (`# noqa`, `# type: ignore`, `pragma: no cover`, `eslint-disable`), không để mã dở (`TODO`, `NotImplementedError`, `except: pass`, `except Exception: pass` mới).
5. Không hạ ngưỡng nào trong tệp này, trong kiểm thử, trong báo cáo cổng. Không đổi cách đếm để số đẹp hơn (bài học Gate 4: 97,69% báo cáo, thực tế 32/865).
6. Không dùng mạng ngoài trong mã và trong cổng tra cứu (chạy offline). Không đưa khóa API, mật khẩu vào mã.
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
| C9 | Kiểm thử biết bắt sai cho "NĐ-CP" | bỏ chữ "Đ" trong biểu thức số hiệu → bộ ca vàng báo hỏng (≥ 1 ca "NĐ-CP" trỏ NĐ 96 hỏng); báo tỉ lệ ca hỏng | `kiem_cong.py` |
| C10 | Dựng lại cho cùng kết quả | 2 lần dựng sạch: dữ liệu, Markdown giống hệt (bỏ dấu thời gian) | `kiem_cong.py` |
| C11 | Sàn quy tắc so với mốc `goc-project7` | 0 vi phạm ngoài bảng Ngoại lệ | `kiem_cong.py` |
| H1 | Anh Dũng kiểm tay 30 liên kết chọn ngẫu nhiên | 0 sai | trang kiểm tay trong `ket-qua-gd1` |

Phần chênh đã biết: v2.1 (Gate 3 #4) đòi duyệt tay ≥ 50 cạnh mỗi cặp văn bản; GĐ1 kiểm 30 liên kết theo phương án 1.2. Ghi ở vấn đề mở của sổ theo dõi, tính lại ở GĐ2.

## 4. Ngoại lệ đã duyệt

Mỗi dòng: kiểm thử hoặc quy tắc bị nới, lý do, điều kiện thay thế (phải chặt bằng hoặc hơn về nội dung), người duyệt.

| Mã | Tệp · kiểm thử | Thay đổi | Lý do | Điều kiện thay thế | Người duyệt | Ngày |
|---|---|---|---|---|---|---|
| E-GD1-01 | `tests/test_citation_cases.py` · `TestGoldSetIntegrity::test_gold_set_minimum_100_cases` | `len in (130, 133)` → `len >= 133` (giữ nguyên `>= 100`) | Thêm ca vàng GĐ1 (GOLD-GD1-*); chỉ thêm, không sửa ca cũ | 133 ca cũ được khóa bằng mã băm SHA-256 trong `tests/test_gold_set_gd1.py` (danh sách mã băm: `tests/gold_set_baseline_sha256.json`), kèm kiểm giữ thứ tự và định dạng tệp | chờ đội kiểm soát | 15/10/2026 |
| E-GD1-02 | `tests/gold_set_citations.json` (22 ca gốc: GOLD-SDD-003…032, liệt kê ở `tests/gold_set_sua_doi.json`); `tests/test_citation_stress.py` · `test_relative_mention_tai_khoan_1_dieu_nay`; `tests/test_gold_set_gd1.py` · `test_all_133_ids_exist_once_and_hashes_unchanged` | 21 ca "khoản N Điều này" SAME_DOC_DEFAULT → VALIDATED; GOLD-SDD-026 → AMBIGUOUS; kiểm thử ứng suất đòi VALIDATED và đúng một cạnh thay vì "không cạnh"; kiểm thử khóa chấp nhận ca có trong sổ sửa đổi | Đáp án cũ trái v2.1 §6 (CAUTION); anh Dũng chọn "bấm được" ngày 24/10/2026; GOLD-SDD-026 trỏ sai đích ("PHỤ LỤC 1" không tồn tại) | Mỗi ca sửa ghi mã băm cũ và mới; mọi sửa khác vẫn bị kiểm thử khóa bắt; kiểm thử ứng suất kiểm cả trạng thái, đích và số cạnh | chờ đội kiểm soát | 24/10/2026 |
| E-GD1-03 | `tests/test_live_cdp_m7.py` · kiểm vị trí nút tìm kiếm (3 kiểm thử) | Đòi `position: fixed` của chính nút → đòi nút cố định HOẶC nằm trong thanh đầu trang `fixed`/`sticky`, và còn hiện sau khi cuộn xuống cuối trang | Hai kiểm thử trái nhau (QUY-TAC 1.3a): `test_live_cdp_m8` (đợt M8, sau) đòi nút nằm trong `.md-header__inner` | Thêm kiểm tra thực tế: nút vẫn trong khung nhìn sau khi cuộn hết trang | chờ đội kiểm soát | 24/10/2026 |

## 5. Mốc so sánh

- `goc-project7`: mã gốc chép nguyên trạng ngày 15/10/2026.
- `va-9-cho`: sau khi áp tệp vá 9 chỗ (bàn giao 13/10/2026).

## 6. Cách chạy

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.lock      (Windows)
.venv/bin/pip install -r requirements.lock          (Linux, macOS)
python scripts/build_all.py --clean
python scripts/kiem_cong.py                          (cổng đầy đủ)
```

Kiểm thử trình duyệt dùng Edge hoặc Chrome. Đặt biến môi trường `LEGAL_PORTAL_BROWSER` trỏ tới tệp chạy trình duyệt nếu máy không ở chỗ mặc định.
