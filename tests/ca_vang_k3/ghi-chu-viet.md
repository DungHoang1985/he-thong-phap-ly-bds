# Ghi chú viết ca vàng K3 — lỗi «tên luật dài bị cắt»

Ngày viết: 13/11/2026 · Người viết: tác tử viết ca mù (Claude), theo QUY-TAC mục 2.3 · Tệp ca: `tests/ca_vang_k3/ca_vang_k3.json`
(bản đầu 36 ca; sau lượt rà soát 13/11/2026 còn **39 ca: 25 ca nhóm A, 10 ca nhóm B, 4 ca nhóm C**, mã GOLD-K3-001…035 và
037…040 — mã 036 đã bỏ, không đánh lại số; xem mục «Rà soát» cuối tệp) · Chưa khóa băm, chưa lưu Git, chưa có người duyệt.

## 1. Giữ quy tắc mù

- Đã đọc: `QUY-TAC.md` (mục 1.5, 2, 4), `tests/ca_vang_k1/ca_vang_k1.json`, `tests/gold_set_citations.json`, `tests/test_ten_luat_k1.py`,
  `tests/test_citation_cases.py` (hàm chấm), `data/config/registry.json`, `citation_rules.json`, `metadata.json`, cây `nodes` của 18 tệp
  `data/documents/*.json`, kế hoạch v2.1 (§5.2–5.4, §6, §11); dò bằng grep riêng phần kiểm ca trùng trong `tests/test_gold_set_gd1.py`
  (`test_khong_co_ca_vang_trung`) — tệp kiểm thử, không phải kết quả máy.
- Không đọc, không liệt kê: `data/citations/`, `data/reports/`, `site/`, `docs/`, `scripts/`, `kiem-tay/`, `ket-qua-*`, `_ra-soat/`,
  `00-ban-giao/`, `SO-THEO-DOI.md`, `TINH-TRANG.md`. Không chạy máy dẫn chiếu, pytest, `build_all.py`, `kiem_cong.py`, `tim_dieu.py`,
  `tra_cuu.py` hay tệp nào trong `scripts/`; không xem `git log/show/diff`.
- Không cần mở thẻ văn bản trong thư viện: số hiệu, ngày ban hành lấy từ `registry.json` và dòng «Căn cứ» của văn bản nguồn.

## 2. Cách làm

1. Script nhỏ (để ở thư mục tạm, chỉ đọc `data/documents` và `data/config`) đi hết cây `nodes` của 18 văn bản, liệt kê mọi chỗ có ba tên (A)
   trong khối para, trong ô bảng và trong trường `title`, so khớp không phân biệt hoa thường để không sót biến thể: **37 chỗ** —
   35 trong khối para trực tiếp của nút, 2 ở trường `title` (Điều 2, Điều 8 Luật 90/2025/QH15 — cùng chữ với khối 0 của nút), 0 trong ô bảng.
   Dò thêm các cách viết khác («đối tác công tư», «Luật … tài sản công», «Luật Cán bộ», «Luật PPP»): không có biến thể nào khác.
2. Dò tên (B): (a) mọi cụm «Luật <tên> số NN/YYYY/QHxx» (lấy chữ «Luật» gần nhất trước số hiệu) — bằng chứng tên liền số hiệu;
   (b) mọi «Luật <chữ hoa>…» gom theo bốn từ đầu, đọc tay các tên có dấu phẩy, có từ nối viết thường hoặc mở bằng tên một luật ngắn hơn;
   (c) đọc các khối có tên nằm trong danh sách mà mỗi mục đều mở bằng «Luật».
3. Với mỗi lần nhắc: đọc cả khối, tiêu đề Điều và khoản cha (để biết có phải Điều sửa đổi đúng một văn bản có tên), các khối «Căn cứ …»
   của nút PRE văn bản nguồn; tra `registry.json` theo cả tên và số hiệu.
4. Sinh tệp ca bằng script lấy chữ khối thẳng từ cây `nodes` (context_sentence trùng từng ký tự), khẳng định đoạn là chuỗi con và đếm số lần
   đoạn xuất hiện trong khối; tự kiểm ở mục 7.

## 3. Quy ước đã áp dụng (học từ tệp vàng)

| Điểm | Quy ước | Ca vàng làm mẫu |
|---|---|---|
| Đầu đoạn | Sau «theo quy định của», «quy định tại», «Căn cứ», «một số điều của»: đoạn bắt đầu ở tên văn bản | GOLD-K1-005…011, GOLD-GD1-030, GOLD-GD1-034, GOLD-GD1-042 |
| Kèm điều khoản | Lấy cả cụm điều khoản + từ nối + tên; nhiều mục dùng chung tên văn bản ở cuối là một đoạn; mục có tên văn bản riêng là đoạn riêng; «một số điểm của» (không có chữ cái điểm) không thuộc đoạn | GOLD-POS-001, -004, -025, GOLD-GD1-006, -013, -016, -021, GOLD-UNR-012 (đầu đoạn) |
| Số hiệu | Số hiệu đi liền sau tên thuộc đoạn, lấy đủ; đoạn dừng trước «đã được sửa đổi…», «như sau», «ngày …» | GOLD-UNR-017, GOLD-GD1-034, `test_ten_luat_k1.py` («Luật Giao dịch điện tử số 20/2023/QH15») |
| Văn bản ngoài danh mục | Không có trong `registry.json` (so cả tên và số hiệu) → UNRESOLVED, `not_in_registry`, đích rỗng, category UNRESOLVED | GOLD-K1-005…010, GOLD-UNR-003…016 |
| Văn bản trong kho | Nhắc cả văn bản → VALIDATED, đích nút PRE; kèm Điều → nút Điều; category POSITIVE, reason null | GOLD-K1-011, GOLD-UNR-001, GOLD-GD1-042, GOLD-NV-022 |
| Tên không số hiệu | Theo dòng «Căn cứ» của văn bản nguồn; không có ở Căn cứ thì theo ngày tra (QUY-TAC 1.5) — với ba tên (A) không có bản nào trong registry nên ngày tra nào cũng ngoài danh mục | QUY-TAC 1.5, GOLD-NV-022 |
| Điều sửa đổi đúng một văn bản | Dẫn chiếu nêu tên văn bản khác xử lý như thường; `trong_dieu_sua_doi` chỉ cho dẫn chiếu không nêu văn bản hoặc nêu «Luật này» | QUY-TAC 1.5 |
| Hai lần nhắc cùng chữ trong một khối | Chỉ viết được một ca: định dạng ca không có trường vị trí, hai ca giống hệt không phân biệt được, tệp vàng cấm hai ca cùng nút–đoạn–ngữ cảnh (`test_khong_co_ca_vang_trung`). Ca chỉ bảo đảm có ít nhất một bản ghi đúng chữ và mọi bản ghi đúng chữ đều đúng — `cham_dung_doan` chỉ xét bản ghi có chữ đúng bằng đoạn, nên lần nhắc còn lại bị cắt sẽ không bị bắt; kiểm thử K3 phải đếm (mục 8 ý 3). *(Sửa ở lượt rà soát: lời cũ «một ca phủ cả hai» sai.)* | — |

## 4. Bảng mọi lần nhắc ở (A)

Cột «khối» là chỉ số trong `blocks` của nút. Chữ đậm là tên được nhắc.

| Văn bản | Nút | Khối | Đoạn | Mã ca hoặc lý do bỏ qua |
|---|---|---|---|---|
| L135-2025-QH15 | `L135-2025-QH15::D4::K2` | 0 | …y định về hợp đồng trong Luật Đấu thầu, **Luật Đầu tư theo phương thức đối tác công tư** và Bộ luật Dân sự. | GOLD-K3-001 |
| L135-2025-QH15 | `L135-2025-QH15::D29::K2` | 0 | … công thuộc dự án PPP theo quy định của **Luật Đầu tư theo phương thức đối tác công tư** được quản lý như dự án thành … | GOLD-K3-002 (khối có 2 lần nhắc cùng chữ, viết một ca; lần nhắc còn lại chỉ được kiểm khi kiểm thử K3 đếm số bản ghi — mục 8 ý 3) |
| L135-2025-QH15 | `L135-2025-QH15::D29::K2` | 0 | …án xây dựng thực hiện theo quy định của **Luật Đầu tư theo phương thức đối tác công tư**. | GOLD-K3-002 (khối có 2 lần nhắc cùng chữ, viết một ca; lần nhắc còn lại chỉ được kiểm khi kiểm thử K3 đếm số bản ghi — mục 8 ý 3) |
| L143-2025-QH15 | `L143-2025-QH15::D4::K3::P-b` | 0 | …tác công tư thực hiện theo quy định của **Luật Đầu tư theo phương thức đối tác công tư**; | GOLD-K3-003 |
| L146-2025-QH15 | `L146-2025-QH15::D8::K5` | 4 | …định của Luật Đầu tư, Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**, Luật Dầu khí thì văn bản chấ… | GOLD-K3-004 |
| L27-2023-QH15 | `L27-2023-QH15::D13::K2` | 0 | …uy định thì thực hiện theo quy định của **Luật Quản lý, sử dụng tài sản công**. | GOLD-K3-005 |
| L31-2024-QH15 | `L31-2024-QH15::D22::K5` | 0 | …àm công tác địa chính theo quy định của **Luật Cán bộ, công chức**. Công chức làm công tác địa c… | GOLD-K3-006 |
| L31-2024-QH15 | `L31-2024-QH15::D122::K1` | 0 | …định của Luật Đầu tư, Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**, Luật Dầu khí; Hội đồng nhân … | GOLD-K3-007 (khối có 2 lần nhắc cùng chữ, viết một ca; lần nhắc còn lại chỉ được kiểm khi kiểm thử K3 đếm số bản ghi — mục 8 ý 3) |
| L31-2024-QH15 | `L31-2024-QH15::D122::K1` | 0 | … tư theo quy định của Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**. | GOLD-K3-007 (khối có 2 lần nhắc cùng chữ, viết một ca; lần nhắc còn lại chỉ được kiểm khi kiểm thử K3 đếm số bản ghi — mục 8 ý 3) |
| L31-2024-QH15 | `L31-2024-QH15::D207::K4` | 0 | …phải tuân theo quy định của Luật này và **Luật Đầu tư theo phương thức đối tác công tư**. | GOLD-K3-008 |
| L31-2024-QH15 | `L31-2024-QH15::D248::K5` | 2 | …định của Luật Đầu tư, Luật đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**, Luật Dầu khí.”. | GOLD-K3-009 |
| L31-2024-QH15 | `L31-2024-QH15::D251::K1::P-a` | 0 | … khoản 3 Điều 36 và khoản 2 Điều 86 của **Luật Quản lý, sử dụng tài sản công** số 15/2017/QH14 đã được sửa đ… | GOLD-K3-010 |
| L59-2020-QH14 | `L59-2020-QH14::D17::K2::P-b` | 0 | … công chức, viên chức theo quy định của **Luật Cán bộ, công chức** và Luật Viên chức; | GOLD-K3-011 |
| L59-2020-QH14 | `L59-2020-QH14::D17::K3::P-b` | 0 | … vốn vào doanh nghiệp theo quy định của **Luật Cán bộ, công chức**, Luật Viên chức, Luật Phòng, … | GOLD-K3-012 |
| L76-2025-QH15 | `L76-2025-QH15::D1::K6::P-a` | 1 | … công chức, viên chức theo quy định của **Luật Cán bộ, công chức** và Luật Viên chức, trừ trường… | GOLD-K3-013 |
| L76-2025-QH15 | `L76-2025-QH15::D1::K6::P-c` | 1 | … vốn vào doanh nghiệp theo quy định của **Luật Cán bộ, công chức**, Luật Viên chức và Luật Phòng… | GOLD-K3-014 |
| L90-2025-QH15 | `L90-2025-QH15::PRE` | 3 | **LUẬT ĐẦU TƯ THEO PHƯƠNG THỨC ĐỐI TÁC CÔNG TƯ**, LUẬT | bỏ qua: tiêu đề văn bản (dòng tên Luật 90/2025/QH15 in hoa ở phần mở đầu), không phải dẫn chiếu |
| L90-2025-QH15 | `L90-2025-QH15::PRE` | 5 | **LUẬT QUẢN LÝ, SỬ DỤNG TÀI SẢN CÔNG** | bỏ qua: tiêu đề văn bản (dòng tên Luật 90/2025/QH15 in hoa ở phần mở đầu), không phải dẫn chiếu |
| L90-2025-QH15 | `L90-2025-QH15::PRE` | 7 | … một số điều theo Luật số 57/2024/QH15, **Luật Đầu tư theo phương thức đối tác công tư** số 64/2020/QH14 đã được sửa đ… | bỏ qua: câu ban hành «Quốc hội ban hành Luật sửa đổi, bổ sung một số điều của Luật Đấu thầu số …, …» — tên nằm trong tên đầy đủ (kèm số hiệu các luật bị sửa) của chính Luật 90/2025/QH15; tệp vàng chưa có ca nào ở câu ban hành nên không có quy ước chắc chắn |
| L90-2025-QH15 | `L90-2025-QH15::PRE` | 7 | …QH15, Luật Đầu tư công số 58/2024/QH15, **Luật Quản lý, sử dụng tài sản công** số 15/2017/QH14 đã được sửa đ… | bỏ qua: như dòng trên (câu ban hành) |
| L90-2025-QH15 | `L90-2025-QH15::D2` | 0 | …iều 2. Sửa đổi, bổ sung một số điều của **Luật Đầu tư theo phương thức đối tác công tư** | GOLD-K3-037 (thêm ở lượt rà soát: khối 0 là khối para chép tiêu đề Điều 2, khác trường title; tiền lệ GOLD-GD1-042) |
| L90-2025-QH15 | `L90-2025-QH15::D8` | 0 | …iều 8. Sửa đổi, bổ sung một số điều của **Luật Quản lý, sử dụng tài sản công** | GOLD-K3-038 (thêm ở lượt rà soát: khối 0 là khối para chép tiêu đề Điều 8, khác trường title; tiền lệ GOLD-GD1-042) |
| L90-2025-QH15 | `L90-2025-QH15::D10::K2` | 0 | …uyển tiếp các quy định sửa đổi, bổ sung **Luật Đầu tư theo phương thức đối tác công tư** như sau: | GOLD-K3-015 |
| ND19-2026-CP | `ND19-2026-CP::PRE` | 9 | Căn cứ **Luật Đầu tư theo phương thức đối tác công tư** số 64/2020/QH14; | GOLD-K3-016 |
| ND19-2026-CP | `ND19-2026-CP::PRE` | 11 | … sung một số điều của Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**, Luật Đầu tư, Luật Nhà ở, Luậ… | bỏ qua: nằm trong tên đầy đủ của luật sửa đổi số 03/2022/QH15 (dòng Căn cứ); luật này KNOWN_EXTERNAL — lý do trái quy ước nên cũng không viết ca (B) |
| ND19-2026-CP | `ND19-2026-CP::PRE` | 12 | …ố điều của Luật Quy hoạch, Luật Đầu tư, **Luật Đầu tư theo phương thức đối tác công tư** và Luật Đấu thầu số 57/2024/Q… | bỏ qua: nằm trong tên đầy đủ của luật sửa đổi số 57/2024/QH15 (dòng Căn cứ); luật này KNOWN_EXTERNAL — lý do trái quy ước nên cũng không viết ca (B) |
| ND19-2026-CP | `ND19-2026-CP::PRE` | 13 | … bổ sung một số điều của Luật Đấu thầu, **Luật Đầu tư theo phương thức đối tác công tư**, Luật Hải quan, Luật Thuế giá… | bỏ qua: nằm trong tên đầy đủ của luật sửa đổi số 90/2025/QH15 (dòng Căn cứ) — đoạn đúng là tên luật sửa đổi, viết ở ca (B) GOLD-K3-032 |
| ND19-2026-CP | `ND19-2026-CP::PRE` | 13 | …ập khẩu, Luật Đầu tư, Luật Đầu tư công, **Luật Quản lý, sử dụng tài sản công** số 90/2025/QH15; | bỏ qua: như dòng trên (tên luật sửa đổi 90/2025/QH15, ca GOLD-K3-032) |
| ND19-2026-CP | `ND19-2026-CP::D1::K1` | 0 | … tư theo quy định tại Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**; trình tự, thủ tục thẩm định,… | GOLD-K3-017 |
| ND19-2026-CP | `ND19-2026-CP::D2::K1` | 0 | … tư theo quy định tại Luật Đầu tư công, **Luật Đầu tư theo phương thức đối tác công tư**; dự án do Quốc hội chấp thuận… | GOLD-K3-018 |
| ND19-2026-CP | `ND19-2026-CP::D3::K20` | 0 | …ịnh chủ trương đầu tư theo quy định tại **Luật Đầu tư theo phương thức đối tác công tư**; dự án do Quốc hội chấp thuận… | GOLD-K3-019 |
| ND19-2026-CP | `ND19-2026-CP::D17::K3` | 0 | …ức PPP quy định tại khoản 1 Điều 14 của **Luật Đầu tư theo phương thức đối tác công tư**. | GOLD-K3-020 |
| ND19-2026-CP | `ND19-2026-CP::D53::K4` | 0 | …ác theo quy định tại Điều 86 và Điều 87 **Luật Đầu tư theo phương thức đối tác công tư**. | GOLD-K3-021 |
| ND19-2026-CP | `ND19-2026-CP::D98::K2` | 0 | …nh tại Điều 8 Luật Đầu tư công, Điều 12 **Luật Đầu tư theo phương thức đối tác công tư** và Điều 30 Luật Đầu tư, được … | GOLD-K3-022 |
| ND19-2026-CP | `ND19-2026-CP::D98::K3` | 0 | …ại Điều 8 của Luật Đầu tư công, Điều 12 **Luật Đầu tư theo phương thức đối tác công tư** được thực hiện như sau: | GOLD-K3-023 |

Ngoài 35 dòng trên, trường `title` của `L90-2025-QH15::D2` và `L90-2025-QH15::D8` cũng chứa tên (cùng chữ khối 0): bỏ qua (tiêu đề nút —
trường title không có chỉ số khối nên không chấm được; lần nhắc này đã có ca ở khối 0 của nút: 037, 038).

Tổng: 35 lần nhắc trong khối para → 27 lần nhắc có ca (25 ca), 8 lần nhắc bỏ qua (bản đầu: 25 lần nhắc có ca, 23 ca, 10 bỏ qua;
lượt rà soát thêm 037, 038). Lượt rà soát tự liệt kê lại bằng script riêng: đúng 35 chỗ trong khối para, 2 ở trường title, 0 trong ô bảng.

| Tên (A) | Lần nhắc trong khối para | Có ca | Bỏ qua | Ca |
|---|---|---|---|---|
| Luật Đầu tư theo phương thức đối tác công tư | 24 | 19 (17 ca) | 5 | 001–004, 007–009, 015–023, 037 |
| Luật Cán bộ, công chức | 5 | 5 | 0 | 006, 011–014 |
| Luật Quản lý, sử dụng tài sản công | 6 | 3 | 3 | 005, 010, 038 |

Bằng chứng tên (A): «Luật Đầu tư theo phương thức đối tác công tư số 64/2020/QH14» (`ND19-2026-CP::PRE` khối 9; câu ban hành Luật 90/2025/QH15);
«Luật Cán bộ, công chức» trong danh sách mở bằng «Luật»: «Luật Cán bộ, công chức và Luật Viên chức» (`L59-2020-QH14::D17::K2::P-b`),
«Luật Cán bộ, công chức, Luật Viên chức, Luật Phòng, chống tham nhũng» (`L59-2020-QH14::D17::K3::P-b`); «Luật Quản lý, sử dụng tài sản công số
15/2017/QH14» (`L31-2024-QH15::D251::K1::P-a`; câu ban hành Luật 90/2025/QH15). Không có bản nào của ba luật này trong `registry.json`
(không mục nào mang các số hiệu 64/2020/QH14, 15/2017/QH14 hay tên này) nên mọi ca (A) là UNRESOLVED, `not_in_registry`, đích rỗng.

## 5. Tên (B)

| Ca | Tên | Họ lỗi | Bằng chứng nguyên văn | Lần nhắc chọn | Đáp án |
|---|---|---|---|---|---|
| GOLD-K3-024 | Luật Phòng, chống tham nhũng | dấu phẩy | «… các điều 3, 20, 30, 34, 39 và 61 của Luật Phòng, chống tham nhũng số 36/2018/QH14» (`L59-2020-QH14::D217::K3`); danh sách «Luật Phá sản, Luật Phòng, chống tham nhũng», «Luật Cán bộ, công chức, Luật Viên chức, Luật Phòng, chống tham nhũng» | `L59-2020-QH14::D17::K2::P-e` khối 0 (văn bản thân) | UNRESOLVED, not_in_registry |
| GOLD-K3-025 | Luật Tài nguyên, môi trường biển và hải đảo | dấu phẩy + «và» | «… số 82/2015/QH13» (câu ban hành Luật 146/2025/QH15, `L146-2025-QH15::PRE` khối 5); danh sách «Luật Biển Việt Nam, Luật Tài nguyên, môi trường biển và hải đảo» | `L31-2024-QH15::D189::K3` khối 0 (văn bản thân; tên dừng trước «và luật khác có liên quan») | UNRESOLVED, not_in_registry |
| GOLD-K3-026 | Luật Phòng, chống thiên tai | dấu phẩy | «… số 33/2013/QH13» (chính khối; câu ban hành Luật 146/2025/QH15) | `L47-2024-QH15::D57::K11` khối 0 (chỉ có lần nhắc ở Điều sửa «các luật có liên quan»; tiêu đề Điều 9 Luật 146 bỏ qua — lượt rà soát: khối tiêu đề nay trong phạm vi, nhưng mỗi tên một ca và khối đã chọn có cả số hiệu nên giữ) | UNRESOLVED, not_in_registry |
| GOLD-K3-027 | Luật Phòng cháy, chữa cháy và cứu nạn, cứu hộ | hai dấu phẩy + «và» | «… số 55/2024/QH15» (chính khối) | `L135-2025-QH15::D93::K2` khối 0 (lần nhắc duy nhất; kèm «khoản 1 Điều 17 của») | UNRESOLVED, not_in_registry |
| GOLD-K3-028 | Luật Quản lý, sử dụng vũ khí, vật liệu nổ và công cụ hỗ trợ | dấu phẩy + «và»; cùng phần đầu «Luật Quản lý, sử dụng» với tên (A) | «… số 14/2017/QH14» (chính khối) | `L59-2020-QH14::D217::K3` khối 0 (lần nhắc duy nhất; kèm «điểm a khoản 2 Điều 43 của») | UNRESOLVED, not_in_registry |
| GOLD-K3-029 | Luật Quản lý và đầu tư vốn nhà nước tại doanh nghiệp | từ nối «và», «tại» | «Căn cứ … số 68/2025/QH15;» (chính khối) | `ND19-2026-CP::PRE` khối 7 (lần nhắc duy nhất) | UNRESOLVED, not_in_registry |
| GOLD-K3-030 | Luật Thực hiện dân chủ ở cơ sở | từ nối «ở» (không có trong `ten_luat_co_tu_noi`) | «… số 10/2022/QH15» (chính khối) | `L47-2024-QH15::D57::K3` khối 0 (lần nhắc duy nhất) | UNRESOLVED, not_in_registry |
| GOLD-K3-031 | Luật Quy hoạch đô thị | phần đầu trùng «Luật Quy hoạch» (kho ghi «Luật Quy hoạch số 21/2017/QH14») | «Luật Quy hoạch đô thị số 30/2009/QH12» (chính khối) | `L47-2024-QH15::D58::K2` khối 0 (lần nhắc duy nhất) | UNRESOLVED, not_in_registry |
| GOLD-K3-032 | Luật sửa đổi, bổ sung một số điều của Luật Đấu thầu, Luật Đầu tư theo phương thức đối tác công tư, Luật Hải quan, Luật Thuế giá trị gia tăng, Luật Thuế xuất khẩu, thuế nhập khẩu, Luật Đầu tư, Luật Đầu tư công, Luật Quản lý, sử dụng tài sản công | tên luật sửa đổi: nhiều dấu phẩy, «của», chứa cả hai tên (A) | liền «số 90/2025/QH15» (chính khối); trùng đúng tên L90-2025-QH15 trong `registry.json` | `ND19-2026-CP::PRE` khối 13 (dòng Căn cứ) | VALIDATED, `L90-2025-QH15::PRE` |
| GOLD-K3-039 *(thêm ở lượt rà soát)* | Luật Thuế xuất khẩu, thuế nhập khẩu | dấu phẩy, phần sau viết thường | «… số 107/2016/QH13» (câu ban hành Luật 90/2025/QH15, `L90-2025-QH15::PRE` khối 7); danh sách mở bằng «Luật» trong dòng Căn cứ ND19 PRE khối 13 | `L90-2025-QH15::D5` khối 0 (khối para chép tiêu đề Điều 5 — chỗ duy nhất không phải bỏ qua) | UNRESOLVED, not_in_registry |

Tên đã xét nhưng không viết ca:

- «Luật Thuế xuất khẩu, thuế nhập khẩu»: bản đầu bỏ vì mọi lần nhắc đều ở chỗ phải bỏ qua — dòng tên in hoa (`L90-2025-QH15::PRE` khối 4), câu ban
  hành (khối 7), tiêu đề Điều 5 Luật 90, bên trong tên luật sửa đổi 90/2025 (ND19 PRE khối 13). Lượt rà soát tính khối 0 chép tiêu đề Điều vào
  phạm vi (mục 8 ý 4) nên đã viết ca GOLD-K3-039 ở đó.
- «Luật Quản lý, sử dụng vốn nhà nước đầu tư vào sản xuất, kinh doanh tại doanh nghiệp» (thêm ở lượt rà soát; hai dấu phẩy, từ nối «vào», «tại»,
  cùng phần đầu «Luật Quản lý, sử dụng» với tên (A) và ca 028): hai lần nhắc, `L59-2020-QH14::D92::K2::P-a` khối 0 («… theo quy định tại Luật Quản
  lý, sử dụng vốn nhà nước đầu tư vào sản xuất, kinh doanh tại doanh nghiệp;») và `L59-2020-QH14::D99::K2` khối 0; các chỗ khác chỉ là «pháp luật
  về quản lý, sử dụng vốn …» viết thường. Không chỗ nào ghi tên liền số hiệu (tìm «69/2014» trong mọi khối para, ô bảng, tiêu đề và registry: không
  có), không nằm trong danh sách mở bằng «Luật» → thiếu bằng chứng nguyên văn, không viết ca. Người sửa máy lưu ý: khi sửa cho «Luật Quản lý, sử dụng
  tài sản công» thì tên này cũng không được bị cắt thành «Luật Quản lý» hay «Luật Quản lý, sử dụng vốn nhà nước».
- «Luật Khoa học, công nghệ và đổi mới sáng tạo» (`L67-2025-QH15::D12::K2::P-e`) và «Luật Quản lý, bảo vệ công trình quốc phòng và khu quân sự»
  (`L31-2024-QH15::D210::K4` khối 1): trong kho không có số hiệu đi kèm, không nằm trong danh sách mở bằng «Luật» → thiếu bằng chứng nguyên văn
  (hiểu biết riêng về tên luật không đủ).
- Tên luật sửa đổi 03/2022/QH15 và 57/2024/QH15 (dòng Căn cứ ND19 PRE khối 11, 12): có bằng chứng (liền số hiệu) nhưng hai luật này là KNOWN_EXTERNAL;
  tệp vàng có hai quy ước lý do (mục 8, ý 1) → bỏ.
- Câu ban hành tự nêu tên luật sửa đổi (L24 PRE khối 3, L43 PRE khối 4, L76 PRE khối 4, L87 PRE khối 5, L90 PRE khối 7, L146 PRE khối 5): tệp vàng
  chưa có quy ước cho câu ban hành → bỏ.
- Tên đã ở `ten_luat_co_tu_noi` (gặp trong kho: Bảo vệ và kiểm dịch thực vật; Đo đạc và bản đồ; Phí và lệ phí; Địa chất và khoáng sản; Hôn nhân và
  gia đình; Khoa học và công nghệ; Hỗ trợ doanh nghiệp nhỏ và vừa; Hoạt động giám sát của Quốc hội và Hội đồng nhân dân): không viết theo đề.
- «Luật Quy hoạch đô thị và nông thôn» (tên L47 trong registry): đã có GOLD-K1-011; lần nhắc khác chỉ ở phần mở đầu chính Luật 47 (dòng tên, câu ban hành).
- «Luật Đầu tư công» (tên L58, phần đầu trùng «Luật Đầu tư»): đã có GOLD-UNR-001, GOLD-NV-022; dùng làm đối chứng (C).
- Tên kèm năm («Luật Đất đai năm 1993», «Luật Đầu tư năm 2020»): không thuộc họ lỗi này; tệp vàng lại có hai quy ước (GOLD-AMB-010 ghi AMBIGUOUS,
  `unknown_follower` cho «Luật Đầu tư năm 2020», trong khi registry có bí danh «Luật Đầu tư năm 2020» của L61-2020-QH14).

## 6. Ca đối chứng (C)

| Ca | Khối | Tên ngắn cạnh tên dài (A) | Căn cứ đích (QUY-TAC 1.5) | Đáp án |
|---|---|---|---|---|
| GOLD-K3-033 | `ND19-2026-CP::D1::K1` khối 0 | «Luật Đầu tư công» ngay trước «, Luật Đầu tư theo phương thức đối tác công tư» (ca 017) | Tên không số hiệu → dòng «Căn cứ Luật Đầu tư công số 58/2024/QH15» (ND19 PRE khối 5) → L58-2024-QH15, IN_CORPUS; nhắc cả luật → PRE (như GOLD-NV-022) | VALIDATED, `L58-2024-QH15::PRE` |
| GOLD-K3-034 | `ND19-2026-CP::D98::K2` khối 0 | «Điều 8 Luật Đầu tư công» ngay trước «, Điều 12 Luật Đầu tư theo phương thức…» (ca 022) | Cùng dòng Căn cứ → L58; Điều 8 có thật («Tiêu chí phân loại dự án quan trọng quốc gia», khớp nội dung câu) | VALIDATED, `L58-2024-QH15::D8` |
| GOLD-K3-035 | `ND19-2026-CP::D98::K3` khối 0 | «Điều 8 của Luật Đầu tư công» ngay trước ca 023 | Như trên | VALIDATED, `L58-2024-QH15::D8` |
| GOLD-K3-040 *(thêm ở lượt rà soát, thay 036)* | `ND19-2026-CP::D2::K1` khối 0 | «Luật Đầu tư công» ngay trước «, Luật Đầu tư theo phương thức đối tác công tư» (ca 018) | Như ca 033: dòng «Căn cứ Luật Đầu tư công số 58/2024/QH15» (ND19 PRE khối 5) → L58-2024-QH15, IN_CORPUS; nhắc cả luật → PRE | VALIDATED, `L58-2024-QH15::PRE` |

GOLD-K3-036 («Luật số 64/2020/QH14» ở `L31-2024-QH15::D251::K1::P-a` khối 0, UNRESOLVED, not_in_registry) đã **bỏ** ở lượt rà soát: đáp án đúng
nhưng đó là dẫn chiếu bằng số hiệu, không phải tên luật ngắn, và không đứng ngay cạnh tên dài (giữa hai bên còn «số 15/2017/QH14 đã được sửa đổi,
bổ sung một số điều theo») — không đúng định nghĩa (C), cũng không thuộc (A), (B). Việc đoạn tên dài không nuốt tiếp «đã được sửa đổi… theo Luật
số …» đã có ca 010 kiểm (đoạn 010 phải dừng đúng ở «số 15/2017/QH14»).

Không chọn: «Luật Đầu tư», «Điều 30 Luật Đầu tư» ở ND19 (Căn cứ là Luật Đầu tư số 61/2020/QH14 — KNOWN_EXTERNAL, lý do trái quy ước);
«Luật Đầu tư», «Luật Đầu tư công», «Luật Dầu khí» ở L146 Điều 8, L31 Điều 122, 248; «Luật Đấu thầu», «Bộ luật Dân sự» ở L135 Điều 4;
«Luật Viên chức» ở L59, L76 — nhắc cả luật, văn bản nguồn chỉ có dòng Căn cứ Hiến pháp → phụ thuộc ngày tra, đề (C) không cho chọn.

## 7. Tự kiểm (script, không chạy máy dẫn chiếu)

*(Số liệu mục này là của bản đầu 36 ca. Bản sau rà soát (39 ca) đã tự kiểm lại — xem mục «Rà soát».)*

Kết quả: không lỗi. Đã kiểm:

- context_sentence trùng từng ký tự chữ khối `blocks[o_khoi]` của nút (36/36); khối là `para` trực tiếp trong `blocks`, không phải khối trùng `title`.
- span là chuỗi con, `mention_text` = span; ký tự trước và sau đoạn không phải chữ/số (không cắt giữa từ, không bỏ sót số hiệu đi liền sau).
- Số lần đoạn xuất hiện trong khối đúng như đã đọc (2 lần ở ca 002 và 007, 1 lần ở các ca khác).
- source_node có thật, thuộc source_doc; đích có thật trong cây nodes (`L90-2025-QH15::PRE`, `L58-2024-QH15::PRE`, `L58-2024-QH15::D8`).
- Mã ca GOLD-K3-001…036 liên tục, không trùng; không có hai ca cùng nút–khối–đoạn.
- Trường đúng tên và thứ tự như `tests/ca_vang_k1/ca_vang_k1.json`; category khớp trạng thái; reason null khi và chỉ khi VALIDATED; ca UNRESOLVED
  có đích rỗng; split = dev; can_cu kết thúc bằng câu ghi ca viết mù.
- Tên trong ca 032 (bỏ « số 90/2025/QH15») trùng đúng trường `title` của L90-2025-QH15 trong `registry.json`.
- Tệp UTF-8, `ensure_ascii=False`, thụt 2, xuống dòng LF, có dòng trống cuối.

## 8. Điều còn băn khoăn

1. **Lý do cho văn bản KNOWN_EXTERNAL**: GOLD-GD1-040 ghi `KNOWN_EXTERNAL`, còn GOLD-GD1-030, 031, 032, 033, 041, 043 ghi `not_in_registry` cho văn bản nay đã
   là KNOWN_EXTERNAL trong registry (viết khi các văn bản đó chưa có trong registry). Vì hai quy ước trái nhau, không viết ca nào có đích KNOWN_EXTERNAL
   (luật sửa đổi 03/2022, 57/2024; «Luật Đầu tư» trong ND19 trỏ 61/2020). *Lượt rà soát kiểm lại: đúng là hai quy ước (GD1-040 «KNOWN_EXTERNAL»;
   GD1-030…033, 041, 043 «not_in_registry» cho ND166-2025-CP, TT25-2023-BKHDT, TT06-2025-BKHDT, QD36-2025-TTG, ND19-2025-CP, ND38-2003-CP — nay đều
   KNOWN_EXTERNAL); v2.1 §11.3 tách «khớp alias KNOWN_EXTERNAL → UNRESOLVED» khỏi «không khớp registry → not_in_registry» mà không nêu lý do cho
   dòng đầu, bảng `disambiguation_decision_table` (`full_doc_known_external`) cũng không có reason, danh sách reason ở v2.1 §5.4 không có
   «KNOWN_EXTERNAL». Giữ bỏ qua; chờ anh Dũng chốt một lý do, sửa ca cũ lệch qua bảng ngoại lệ (QUY-TAC mục 4), rồi thêm ca: tên luật sửa đổi
   03/2022/QH15 (`ND19-2026-CP::PRE` khối 11) và 57/2024/QH15 (khối 12) — UNRESOLVED, đích rỗng, đoạn là cả tên luật sửa đổi kèm số hiệu; đối
   chứng «Điều 30 Luật Đầu tư» (`ND19-2026-CP::D98::K2`, Căn cứ trỏ 61/2020/QH14).*
2. **Lý do khi tên theo dòng Căn cứ trỏ bản ngoài danh mục** (ca 016–023 ở ND19): QUY-TAC 1.5 chỉ nói «UNRESOLVED», không nêu lý do; ca ghi
   `not_in_registry` theo bảng lý do v2.1 §5.4 và các ca K1. Nếu máy dùng lý do khác cho trường hợp này, các ca chỉ sai ở trường reason.
3. **Hai lần nhắc cùng chữ trong một khối** (ca 002, 007): viết một ca thay vì hai ca giống hệt (hàm chấm không phân biệt được; tệp vàng cấm ca trùng).
   *Sửa ở lượt rà soát:* ca **không** phủ cả hai lần nhắc. `cham_dung_doan` (tests/test_ten_luat_k1.py) chỉ lấy bản ghi có `text == span` rồi chỉ
   báo lỗi khi tập đó rỗng hoặc có bản ghi sai trạng thái, đích, lý do; hàm cũ `_evaluate_cases` chỉ lấy `matches[0]`. Nếu một lần nhắc bị cắt
   (ví dụ còn «Luật Đầu tư»), bản ghi đó khác chữ nên không bị xét, ca vẫn đạt nhờ lần nhắc kia. **Kiểm thử K3 phải thêm điều kiện**: với ca
   không phải NEGATIVE, số bản ghi cùng nút, cùng khối có `text == span` bằng `context_sentence.count(span)` — bằng 2 ở ca 002, 007, bằng 1 ở
   37 ca còn lại (đã đếm khi tự kiểm, không ca nào có đoạn nằm lọt trong một dẫn chiếu dài hơn cùng khối). Không làm được thì ghi giới hạn này
   vào việc còn mở của K3.
4. **Tiêu đề Điều**: bản đầu bỏ hai lần nhắc ở tiêu đề Điều 2, Điều 8 Luật 90 theo chữ «tiêu đề» của đề, dù tệp vàng có GOLD-GD1-042 lấy dẫn chiếu
   ở khối tiêu đề Điều 99 Nghị định 96. *Lượt rà soát đã thêm ca 037, 038 (và 039 cho tên (B) ở tiêu đề Điều 5)*: đề tự giải nghĩa phần loại trừ là
   «tiêu đề nút (trường title)»; khối 0 là khối para nằm trực tiếp trong `blocks` (cùng cấu trúc với `ND96-2026-CP::D99` của GD1-042: trường title
   và khối 0 trùng chữ); đáp án chắc chắn. Nếu người giao việc hiểu «tiêu đề» là cả khối chép tiêu đề Điều thì bỏ 037, 038, 039 — ba ca tách
   riêng, bỏ không ảnh hưởng ca khác.
5. **Câu ban hành** (L90 PRE khối 7) bỏ vì chưa có quy ước: có thể đọc là tên chính Luật 90, cũng có thể đọc là dẫn chiếu tới từng luật bị sửa (mỗi tên có số hiệu riêng).
6. GOLD-UNR-012 có đoạn «… Luật Dược số 105» (cắt giữa số hiệu), trái các ca khác lấy đủ số hiệu; ca K3 lấy đủ số hiệu theo đề.
7. Ca đối chứng 036 là dẫn chiếu bằng số hiệu («Luật số 64/2020/QH14»), không phải tên ngắn; chọn để thêm dạng khác ngoài ba ca «Luật Đầu tư công».
   *Lượt rà soát đã bỏ 036 và thay bằng 040* («Luật Đầu tư công» ở `ND19-2026-CP::D2::K1` khối 0, VALIDATED, `L58-2024-QH15::PRE`) — mục 6.
8. Ngoài phạm vi: khối `L31-2024-QH15::D248::K5` khối 2 có «Luật đầu tư công» viết thường chữ «đầu» (lỗi chữ của văn bản gốc); theo quy tắc K1
   (chữ đầu của tên phải viết hoa) đoạn này sẽ không được nhận là tên — không viết ca, chỉ ghi lại.
9. **Số hiệu chỉ có trong trường quan hệ**: 64/2020/QH14, 15/2017/QH14 (ca A), 82/2015/QH13, 33/2013/QH13, 55/2024/QH15, 10/2022/QH15, 30/2009/QH12
   (ca B) không phải mục nào của `registry.json`, chỉ xuất hiện dưới dạng mã văn bản trong `amends`, `amended_by`, `supersedes` của mục khác
   (ví dụ L64-2020-QH14 trong `amends` của L90, L03, L57; L30-2009-QH12 trong `supersedes` của L47). Ca coi chúng là ngoài registry
   (`not_in_registry`) theo v2.1 §5.2 (registry là danh sách mục có `status`). Tên «… đối tác công tư», «… tài sản công» cũng chỉ có trong
   tên các luật sửa đổi L90, L03, L57, không có mục riêng.
10. **Chỉ số khối có bảng đứng trước**: ở `ND19-2026-CP::PRE`, khối 0 là bảng quốc hiệu, nên ba ca 016, 029, 032 có `o_khoi` 9, 7, 13 tính cả bảng
    (đúng cách `test_ten_luat_k1.py` đọc `blocks[o_khoi]`, và như `o_bang.block` của tệp vàng). Ca K1 chưa có ca nào có bảng đứng trước khối, nên
    nếu máy đánh số khối bỏ qua bảng thì ba ca này hỏng vì vị trí, không phải vì đoạn.
11. **Câu chữ QUY-TAC mục 1.5 (gạch K1) chưa khớp ca** *(thêm ở lượt rà soát)*: gạch K1 ghi tên dừng ở từ nối («và», «theo»…), tên luật thật có từ
    nối phải khai ở `ten_luat_co_tu_noi` hoặc là tên văn bản trong registry, và không nói gì về dấu phẩy trong tên. `ten_luat_co_tu_noi` hiện chỉ có
    8 tên, không tên K3 nào; chỉ tên luật sửa đổi của ca 032 là tên văn bản trong registry (L90). Ca không sai — đáp án theo nguyên văn, có bằng chứng
    số hiệu hoặc danh sách — nhưng người đọc câu chữ quy tắc có thể tưởng ca trái quy tắc. Khi sửa máy ở K3: khai các tên đã có bằng chứng vào
    `ten_luat_co_tu_noi` (Luật Đầu tư theo phương thức đối tác công tư; Luật Cán bộ, công chức; Luật Quản lý, sử dụng tài sản công; Luật Phòng, chống
    tham nhũng; Luật Tài nguyên, môi trường biển và hải đảo; Luật Phòng, chống thiên tai; Luật Phòng cháy, chữa cháy và cứu nạn, cứu hộ; Luật Quản
    lý, sử dụng vũ khí, vật liệu nổ và công cụ hỗ trợ; Luật Quản lý và đầu tư vốn nhà nước tại doanh nghiệp; Luật Thực hiện dân chủ ở cơ sở; Luật
    Thuế xuất khẩu, thuế nhập khẩu) hoặc mở rộng quy tắc (nới quy tắc thì phải có dòng ngoại lệ và người duyệt), rồi ghi một dòng ở QUY-TAC mục 1.5
    cho quy tắc và ca khớp nhau. **Không dùng quy tắc chung «tên kéo qua dấu phẩy + chữ thường»**: kho có rất nhiều chỗ phần sau dấu phẩy không
    thuộc tên — «Luật Đầu tư, nhà đầu tư…» (hàng chục khối ở ND96), «Luật Đầu tư công, điều ước quốc tế, thỏa thuận quốc tế» (tiêu đề
    `L58-2024-QH15::D3`).
12. **Vị trí khối tiêu đề** *(thêm ở lượt rà soát)*: ca 037, 038, 039 có `o_khoi` 0 — khối para chép tiêu đề Điều, trùng chữ trường title. Nếu máy
    ghi dẫn chiếu của tiêu đề vào chỗ khác (ví dụ lấy từ trường title, không có chỉ số khối) thì ba ca hỏng vì vị trí, không phải vì đoạn — cùng
    loại rủi ro với ý 10; GD1-042 chấm bằng hàm cũ (không xét khối) nên chưa cho biết máy ghi khối nào.

## Rà soát

Lượt hoàn thiện sau hai lượt rà độc lập (góc «nguyen-van»: đối chiếu nguyên văn, độ phủ; góc «dap-an»: đối chiếu đáp án với quy tắc), 13/11/2026.
Giữ quy tắc mù như mục 1: chỉ đọc cây `nodes` của 18 văn bản, `registry.json`, `citation_rules.json`, QUY-TAC, kế hoạch v2.1 (§5.2, §5.4, §6, §11),
tệp vàng, `tests/test_ten_luat_k1.py`, `tests/test_citation_cases.py`; không đọc kết quả máy, không chạy máy dẫn chiếu hay tệp nào trong `scripts/`,
không lưu Git. Mỗi ý của người rà được đối chiếu lại bằng script riêng ở thư mục tạm (`…\scratchpad\k3-ca-vang\hoan-thien\`), không dựa vào lời
người rà; ba tên (A) được liệt kê lại từ đầu (đúng 35 chỗ trong khối para, 2 ở trường title, 0 trong ô bảng — khớp mục 4).

| Góc rà | Ca | Vấn đề | Quyết định | Lý do |
|---|---|---|---|---|
| nguyen-van, dap-an | GOLD-K3-002, 007 | can_cu ghi «một ca phủ cả hai vì hàm chấm xét mọi bản ghi có đúng chữ này trong khối» | **Sửa** can_cu 002, 007; mục 3, mục 4, mục 8 ý 3 | Người rà đúng: `cham_dung_doan` lấy `dung = [r … if r["text"] == c["span"]]` rồi chỉ lặp trong `dung`; `_evaluate_cases` chỉ lấy `matches[0]`. Lần nhắc bị cắt có chữ khác đoạn nên không bị xét. Không thêm ca trùng (không phân biệt được). Ghi yêu cầu cho kiểm thử K3: số bản ghi đúng chữ = `context_sentence.count(span)` (2 ở 002, 007; 1 ở 37 ca khác). Đoạn, trạng thái, đích, lý do giữ nguyên. |
| nguyen-van, dap-an | GOLD-K3-036 | Không đúng định nghĩa (C): «Luật số 64/2020/QH14» là dẫn chiếu bằng số hiệu, không phải tên ngắn, không đứng ngay cạnh tên dài | **Sửa**: bỏ 036 khỏi tệp, thêm GOLD-K3-040 | Người rà đúng theo chữ đề (C); 036 cũng không thuộc (A), (B) nên ngoài phạm vi; việc nó kiểm (tên dài không nuốt tiếp «… theo Luật số …») đã có ca 010 kiểm. 040 («Luật Đầu tư công», `ND19-2026-CP::D2::K1` khối 0) đúng (C): đứng ngay trước tên PPP của ca 018; đích chắc chắn theo dòng «Căn cứ Luật Đầu tư công số 58/2024/QH15» (PRE khối 5), L58 IN_CORPUS; nhắc cả luật → PRE (như 033, GOLD-NV-022). Không đánh lại số ca khác. |
| nguyen-van | (không có ca) | Mục 5 không nhắc «Luật Quản lý, sử dụng vốn nhà nước đầu tư vào sản xuất, kinh doanh tại doanh nghiệp» | **Sửa** ghi chú mục 5; không thêm ca | Người rà đúng: hai lần nhắc ở L59 (`D92::K2::P-a`, `D99::K2`), không chỗ nào liền số hiệu (không có «69/2014» trong khối para, ô bảng, tiêu đề, registry), không nằm trong danh sách mở bằng «Luật» → thiếu bằng chứng theo đề. |
| nguyen-van | GOLD-K3-010 | can_cu lấy GOLD-UNR-017 làm mẫu cho «hai mục nối «và» dùng chung tên» nhưng đoạn UNR-017 chỉ có một mục | **Sửa** can_cu 010 | Người rà đúng: đoạn UNR-017 «điểm h khoản 2 Điều 12 của Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15» (một mục); mẫu hai mục là GD1-013, GD1-006, POS-025. Nay ghi UNR-017 làm mẫu cho «số hiệu thuộc đoạn». Đáp án giữ nguyên. |
| dap-an | GOLD-K3-001…030 (tên có «theo», «và», «tại», «ở», dấu phẩy) | Câu chữ gạch K1 ở QUY-TAC 1.5 chưa khớp ca | **Sửa** ghi chú (mục 8 ý 11); không sửa ca | Người rà đúng: `ten_luat_co_tu_noi` chỉ có 8 tên, không tên K3 nào; quy tắc không nói về dấu phẩy. Ca đúng theo nguyên văn; việc phải làm thuộc bước sửa máy (khai tên hoặc mở rộng quy tắc có duyệt, ghi dòng ở QUY-TAC 1.5). Thêm cảnh báo không dùng quy tắc chung «kéo qua dấu phẩy + chữ thường». |
| dap-an | chung (KNOWN_EXTERNAL) | Tệp vàng dùng hai lý do cho văn bản KNOWN_EXTERNAL | **Bác ở lượt này** — giữ bỏ qua | Phát hiện đúng (đã kiểm GD1-040 «KNOWN_EXTERNAL» với GD1-030…033, 041, 043 «not_in_registry»; v2.1 §11.3, §5.4; `disambiguation_decision_table`). Đề: «không chắc thì bỏ» → chưa viết ca; chờ anh Dũng chốt (mục 8 ý 1 ghi các ca sẽ thêm). |
| dap-an (lần nhắc thiếu) | `L90-2025-QH15::D2` khối 0 | Tên (A) ở khối chép tiêu đề Điều 2 chưa có ca | **Sửa**: thêm GOLD-K3-037 | Đề loại «tiêu đề nút (trường title)»; khối 0 là khối para trực tiếp trong `blocks`, khác trường title; tiền lệ GD1-042 (cùng cấu trúc ở `ND96-2026-CP::D99`); đáp án chắc chắn (người viết mục 8 ý 4 cũng nêu đúng đáp án này): đoạn = tên, UNRESOLVED, not_in_registry. Góc nguyen-van coi việc bỏ là hợp lệ theo chữ «tiêu đề»; em theo phần giải nghĩa trong ngoặc của đề. Nếu người giao việc đọc khác thì bỏ 037–039 (mục 8 ý 4). |
| dap-an (lần nhắc thiếu) | `L90-2025-QH15::D8` khối 0 | Tên (A) ở khối chép tiêu đề Điều 8 chưa có ca | **Sửa**: thêm GOLD-K3-038 | Như dòng trên; tên này trước chỉ có 2 ca (005, 010). |
| dap-an (lần nhắc thiếu) | `L90-2025-QH15::D5` khối 0 | Tên (B) «Luật Thuế xuất khẩu, thuế nhập khẩu» chưa có ca | **Sửa**: thêm GOLD-K3-039 | Theo cùng cách đọc phạm vi. Bằng chứng: «… số 107/2016/QH13» (L90 PRE khối 7); danh sách mở bằng «Luật» ở dòng Căn cứ ND19 PRE khối 13. Không có trong `ten_luat_co_tu_noi`; 107/2016/QH13 không phải mục registry → UNRESOLVED, not_in_registry. Đây là chỗ duy nhất không phải bỏ qua. Soát lại độ phủ (B) bằng script riêng (mọi tên liền «số …/QHxx» có dấu phẩy, từ nối hoặc mở bằng tên luật ngắn hơn): không thiếu tên nào khác. |
| dap-an (lần nhắc thiếu) | `ND19-2026-CP::PRE` khối 11, 12 | Tên luật sửa đổi 03/2022/QH15, 57/2024/QH15 chưa có ca | **Bác ở lượt này** | Văn bản KNOWN_EXTERNAL, lý do chưa chốt (dòng KNOWN_EXTERNAL ở trên); chính người rà cũng đề nghị chỉ thêm sau khi chốt. Ghi ở mục 8 ý 1. |
| nguyen-van | 10 lần nhắc (A) bỏ qua | Coi cả 10 lý do bỏ qua là hợp lệ | **Sửa một phần** | Giữ 8 (dòng tên in hoa PRE khối 3, 5; câu ban hành PRE khối 7 ×2; tên trong tên luật sửa đổi ở dòng Căn cứ ND19 khối 11, 12, 13 ×2); 2 lần nhắc ở khối tiêu đề Điều 2, Điều 8 thành ca 037, 038 (xem trên). |

**Tự kiểm sau rà soát** (script `tu_kiem.py`; thử 8 kiểu đột biến — sửa chữ ngữ cảnh, đoạn không phải chuỗi con, cắt giữa số hiệu, đích không có thật,
mã trùng, reason sai, CRLF, nút sai — đều bị bắt). Kết quả: **không lỗi**.

- 39 ca; mã GOLD-K3-001…035, 037…040 (036 đã bỏ, không đánh lại số), không trùng, tăng dần; 34 UNRESOLVED, 5 VALIDATED.
- Phân nhóm: (A) 25 ca — 001–023, 037, 038; (B) 10 ca — 024–032, 039; (C) 4 ca — 033, 034, 035, 040.
- context_sentence trùng từng ký tự `blocks[o_khoi].text` (39/39); khối là `para` trực tiếp trong `blocks`; khối của 037–039 trùng chữ trường title (cố ý).
- span là chuỗi con, bằng mention_text, không khoảng trắng thừa hay ký tự ẩn; ký tự đứng trước và sau đoạn không phải chữ, số hay «/».
- Số lần đoạn xuất hiện trong khối: 2 ở 002, 007; 1 ở 37 ca còn lại.
- Nút có thật, thuộc source_doc; đích có thật (`L90-2025-QH15::PRE`, `L58-2024-QH15::PRE`, `L58-2024-QH15::D8`).
- Trường và thứ tự trường giống `ca_vang_k1.json`; category khớp trạng thái; reason null khi và chỉ khi VALIDATED; UNRESOLVED có đích rỗng;
  split dev; can_cu kết thúc bằng câu ghi ca viết mù; không có hai ca cùng nút–khối–đoạn.
- Tệp UTF-8 không BOM, `ensure_ascii=False`, thụt 2, chỉ LF, kết thúc bằng `]` và một dòng trống cuối. Bản trước rà soát lưu ở thư mục tạm
  (`ca_vang_k3.truoc-ra-soat.json`, `ghi-chu-viet.truoc-ra-soat.md`).

Còn mở: (1) chốt lý do cho văn bản KNOWN_EXTERNAL (mục 8 ý 1); (2) kiểm thử K3 thêm phép đếm bản ghi (mục 8 ý 3); (3) cách đọc «tiêu đề» —
đọc khác thì bỏ 037–039 (mục 8 ý 4); (4) khai tên, ghi dòng quy tắc khi sửa máy (mục 8 ý 11); (5) rủi ro vị trí khối (mục 8 ý 10, 12).
Chưa khóa băm, chưa lưu Git, chưa có người duyệt.
