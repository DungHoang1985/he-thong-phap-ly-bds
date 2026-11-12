/**
 * tests/test_nhan_van_ban.js — Đ2 (rà soát 08/11/2026): trợ lý chat lấy tên văn bản từ bảng `van_ban` của chỉ mục
 * (sinh lúc dựng), không ghi tay.
 *
 * Chạy docs/js/legal_ai.js trên một chỉ mục giả nhỏ (không cần trình duyệt, không cần mạng) và kiểm:
 *   - nhãn nguồn gửi cho AI là "<tên> (<số hiệu>)" của mọi văn bản trong bảng; văn bản ngoài bảng thì hiện mã;
 *   - nhận văn bản được gọi tên trong câu hỏi (tên, tên kèm năm, số hiệu, "<loại> <số/năm>"); không nhận nhầm
 *     "Luật Đầu tư" trong "Luật Đầu tư công", không nhận luật cùng tên của năm khác, không nhận văn bản ngoài chỉ mục,
 *     không nhận cách gọi trùng ở hai văn bản; chữ "nghị định", "thông tư" trơ trọi không gợi ý văn bản nào;
 *   - "Điều N" của văn bản được gọi tên đứng trên "Điều N" của văn bản khác; văn bản được gọi tên được ưu tiên;
 *   - lời dặn hệ thống và lời chào liệt kê đúng các văn bản của chỉ mục; mã nguồn không còn số hiệu ghi tay.
 * Kiểm thử đột biến: mỗi bản sửa hỏng mã dưới đây phải bị bộ kiểm này bắt.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const SRC_PATH = path.resolve(__dirname, '..', 'docs', 'js', 'legal_ai.js');
const SRC = fs.readFileSync(SRC_PATH, 'utf8').replace(/\r\n/g, '\n');

let passed = 0;
let total = 0;
function runTest(name, fn) {
  total++;
  try {
    fn();
    console.log('PASS: ' + name);
    passed++;
  } catch (err) {
    console.error('FAIL: ' + name);
    console.error(err && err.message ? err.message : err);
    process.exitCode = 1;
  }
}

// ── Chỉ mục giả ─────────────────────────────────────────────────────────────
const A = 'LA-2025-QH15';   // "Luật Đầu tư"
const B = 'LB-2024-QH15';   // "Luật Đầu tư công" (tên chứa tên của A)
const C = 'NDC-2026-CP';    // nghị định
const D1 = 'LD1-2024-QH15'; // hai văn bản trùng một cách gọi
const D2 = 'LD2-2025-QH15';

function vanBanGia() {
  return [
    { doc_id: A, nhan: 'Luật Đầu tư (143/2025/QH15)', ten: 'Luật Đầu tư',
      ten_goi: ['Luật Đầu tư', '143/2025/QH15', 'Luật 143/2025', 'Luật Đầu tư 2025', 'Luật Đầu tư năm 2025'] },
    { doc_id: B, nhan: 'Luật Đầu tư công (58/2024/QH15)', ten: 'Luật Đầu tư công',
      ten_goi: ['Luật Đầu tư công', '58/2024/QH15', 'Luật 58/2024', 'Luật số 58/2024', 'Luật Đầu tư công 2024'] },
    { doc_id: C, nhan: 'Nghị định hướng dẫn Luật Đầu tư (96/2026/NĐ-CP)', ten: 'Nghị định hướng dẫn Luật Đầu tư',
      ten_goi: ['Nghị định hướng dẫn Luật Đầu tư', '96/2026/NĐ-CP', 'Nghị định 96/2026'] },
    { doc_id: D1, nhan: 'Luật Thử một (11/2024/QH15)', ten: 'Luật Thử một', ten_goi: ['Luật Thử một', 'Luật Thử chung'] },
    { doc_id: D2, nhan: 'Luật Thử hai (12/2025/QH15)', ten: 'Luật Thử hai', ten_goi: ['Luật Thử hai', 'Luật Thử chung'] },
    { doc_id: 'LX-2023-QH15', nhan: 'Luật Kinh doanh bất động sản (29/2023/QH15)', ten: 'Luật Kinh doanh bất động sản',
      ten_goi: ['Luật Kinh doanh bất động sản', '29/2023/QH15'], ngoai: true },
    { doc_id: 'LY-2020-QH14', nhan: 'Luật Đầu tư (61/2020/QH14)', ten: 'Luật Đầu tư',
      ten_goi: ['Luật Đầu tư', 'Luật Đầu tư 2020', '61/2020/QH14'], ngoai: true },
    { doc_id: 'LZ-2020-QH14', nhan: 'Luật Đầu tư theo phương thức đối tác công tư (64/2020/QH14)',
      ten: 'Luật Đầu tư theo phương thức đối tác công tư', ten_goi: ['Luật Đầu tư theo phương thức đối tác công tư'], ngoai: true }
  ];
}

function muc(doc, so, ten, chu) {
  return { location: 'linh-vuc/' + doc + '.html#' + doc + '-D' + so, doc_id: doc, title: 'Điều ' + so + '. ' + ten, text: chu };
}

function chiMucGia(vanBan) {
  const docs = [
    // "Điều 34" có ở cả ba văn bản; mục của C trùng chữ câu hỏi nhiều nhất, đứng trước trong chỉ mục.
    muc(C, 34, 'Khoản giao Chính phủ quy định', 'Khoản 3 giao Chính phủ quy định chi tiết. Chính phủ quy định khoản này. Giao Chính phủ.'),
    muc(B, 34, 'Chủ trương đầu tư dự án', 'Chính phủ quy định chi tiết khoản 3 Điều này về chủ trương đầu tư dự án.'),
    muc(A, 34, 'Chuyển nhượng dự án', 'Nhà đầu tư được chuyển nhượng dự án khi đủ điều kiện.'),
    // Hai mục giống hệt nhau ở A và B: chỉ tên văn bản trong câu hỏi mới phân được thứ tự.
    muc(B, 7, 'Bảo đảm thực hiện dự án', 'Nhà đầu tư phải ký quỹ để bảo đảm thực hiện dự án.'),
    muc(A, 7, 'Bảo đảm thực hiện dự án', 'Nhà đầu tư phải ký quỹ để bảo đảm thực hiện dự án.'),
    muc('NGOAI-BANG', 9, 'Bảo đảm thực hiện dự án khác', 'Văn bản không có trong bảng tên: ký quỹ bảo đảm.')
  ];
  const ra = { docs: docs };
  if (vanBan !== null) ra.van_ban = vanBan || vanBanGia();
  return ra;
}

/** Nạp mã nguồn trong ngữ cảnh riêng với chỉ mục cho trước; trả về các hàm trợ lý xuất ra. */
function nap(src, chiMuc) {
  const module = { exports: {} };
  const sandbox = { module, console, setTimeout, clearTimeout, __SEARCH_INDEX__: chiMuc };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(src, sandbox, { filename: 'legal_ai.js' });
  return module.exports;
}

const dau = hits => hits.length ? hits[0].location.split('#')[1] : '(không có)';
const goiY = (ai, cau) => Array.from(ai.extractQuery(cau).docHints).sort().join(',');

/** Mọi câu kiểm của Đ2 trên một bản mã nguồn; trả về danh sách lỗi (rỗng = đạt). */
function kiem(src) {
  const loi = [];
  const ghi = (dung, ten) => { if (!dung) loi.push(ten); };
  let ai;
  try { ai = nap(src, chiMucGia()); } catch (e) { return ['không nạp được mã: ' + (e && e.message)]; }
  try {
    // 1. Nhãn nguồn
    const nc = ai.buildContext(ai.retrieve('ký quỹ bảo đảm thực hiện dự án', 8), '.');
    ghi(nc.indexOf(': Luật Đầu tư (143/2025/QH15) — Điều 7.') !== -1, 'nhãn nguồn của A không phải "tên (số hiệu)"');
    ghi(nc.indexOf(': Luật Đầu tư công (58/2024/QH15) — Điều 7.') !== -1, 'nhãn nguồn của B không phải "tên (số hiệu)"');
    ghi(nc.indexOf(': NGOAI-BANG — Điều 9.') !== -1, 'văn bản ngoài bảng tên không hiện bằng mã');
    ghi(nc.indexOf(': ' + A + ' — ') === -1 && nc.indexOf(': ' + B + ' — ') === -1, 'nguồn còn ghi mã thay cho tên văn bản');
    ghi(ai.nhanVanBan('LX-2023-QH15') === 'LX-2023-QH15', 'văn bản ngoài chỉ mục được ghi nhãn như văn bản của chỉ mục');

    // 2. Nhận văn bản được gọi tên
    const ca = [
      ['Khoản 3 Điều 34 Luật Đầu tư giao Chính phủ quy định gì?', A],
      ['Điều 34 luật đầu tư công nói về việc gì', B],
      ['điều 34 của luật 58/2024 quy định gì', B],
      ['Luật số 58/2024/QH15 có hiệu lực khi nào', B],
      ['theo luật đầu tư năm 2025 thì ký quỹ thế nào', A],
      ['nghị định 96/2026 quy định thủ tục gì', C],
      ['nghị định hướng dẫn luật đầu tư quy định thủ tục gì', C],
      ['Luật Đầu tư 2020 Điều 34 quy định gì', ''],
      ['Luật Đầu tư năm 2020 Điều 34 quy định gì', ''],
      ['Luật Đầu tư số 61/2020/QH14 Điều 34', ''],
      ['luật đầu tư theo phương thức đối tác công tư điều 34', ''],
      ['Luật Kinh doanh bất động sản quy định gì về ký quỹ', ''],
      ['luật 58/20240 quy định gì về ký quỹ', ''],
      ['Luật Thử chung quy định gì', ''],
      ['Luật Thử một quy định gì', D1],
      ['nghị định quy định thế nào về ký quỹ', ''],
      ['thông tư có mẫu văn bản nào', ''],
      ['ký quỹ bảo đảm thực hiện dự án', '']
    ];
    for (const [cau, mong] of ca) {
      const co = goiY(ai, cau);
      ghi(co === mong, 'nhận tên sai ở câu "' + cau + '": ra [' + co + '], mong [' + mong + ']');
    }

    // 3. Thứ tự kết quả
    ghi(dau(ai.retrieve('Khoản 3 Điều 34 Luật Đầu tư giao Chính phủ quy định gì?', 8)) === A + '-D34',
      'hỏi Điều 34 Luật Đầu tư mà Điều 34 của văn bản khác đứng đầu');
    ghi(dau(ai.retrieve('Khoản 3 Điều 34 Luật Đầu tư công giao Chính phủ quy định gì?', 8)) === B + '-D34',
      'hỏi Điều 34 Luật Đầu tư công mà Điều 34 của văn bản khác đứng đầu');
    ghi(dau(ai.retrieve('Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào', 8)) === A + '-D7',
      'gọi tên Luật Đầu tư mà mục giống hệt của văn bản khác đứng đầu');
    ghi(dau(ai.retrieve('Theo Luật Đầu tư công thì ký quỹ bảo đảm thực hiện dự án thế nào', 8)) === B + '-D7',
      'gọi tên Luật Đầu tư công mà mục giống hệt của văn bản khác đứng đầu');

    // 4. Lời dặn hệ thống, lời chào
    const dan = ai.systemPrompt();
    for (const v of vanBanGia()) {
      ghi((dan.indexOf(v.nhan) !== -1) === !v.ngoai, 'lời dặn hệ thống ' + (v.ngoai ? 'liệt kê văn bản ngoài chỉ mục ' : 'thiếu ') + v.nhan);
    }
    ghi(dan.indexOf('Hệ thống hiện có 5 văn bản') !== -1, 'lời dặn hệ thống không ghi đúng số văn bản của chỉ mục');
    ghi(dan.indexOf('pháp luật đầu tư') === -1, 'lời dặn hệ thống còn tự nhận là trợ lý riêng về pháp luật đầu tư');
    ghi(dan.indexOf('CHỈ được dựa vào các đoạn "NGUỒN"') !== -1, 'lời dặn hệ thống mất câu chỉ dựa vào nguồn');
    const chao = ai.loiChao();
    ghi(chao.indexOf('5 văn bản') !== -1 && chao.indexOf('Luật Đầu tư công') !== -1, 'lời chào không nêu số và tên văn bản của chỉ mục');
    ghi(chao.indexOf('Kinh doanh bất động sản') === -1, 'lời chào nêu văn bản ngoài chỉ mục');

    // 5. Chỉ mục cũ không có bảng tên: không hỏng, hiện mã
    const cu = nap(src, chiMucGia(null));
    ghi(cu.buildContext(cu.retrieve('ký quỹ bảo đảm thực hiện dự án', 8), '.').indexOf(': ' + A + ' — Điều 7.') !== -1,
      'chỉ mục không có bảng tên: nguồn không hiện bằng mã');
    ghi(goiY(cu, 'Điều 34 Luật Đầu tư công') === '', 'chỉ mục không có bảng tên mà vẫn nhận tên văn bản');
    ghi(/văn bản/.test(cu.loiChao()) && cu.systemPrompt().indexOf('Hệ thống hiện có') === -1, 'chỉ mục không có bảng tên: lời chào, lời dặn sai');

    // 6. Mã nguồn không còn số hiệu văn bản ghi tay
    ghi(!/\d+\/(19|20)\d\d\/(QH|NĐ|TT)/.test(src), 'legal_ai.js còn số hiệu văn bản ghi tay');
  } catch (e) {
    loi.push('lỗi khi chạy: ' + (e && e.message));
  }
  return loi;
}

function dotBien(cu, moi) {
  assert.ok(SRC.split(cu).length === 2, 'đoạn mã để đột biến không còn (hoặc lặp): ' + cu);
  return SRC.replace(cu, moi);
}

const DOT_BIEN = [
  ['nhãn nguồn luôn là mã', () => dotBien('return v ? v.nhan : doc_id;', 'return doc_id;')],
  ['ghi nhãn cả văn bản ngoài chỉ mục', () => dotBien('trong.forEach(v => { theoMa[v.doc_id] = v; });', 'ds.forEach(v => { theoMa[v.doc_id] = v; });')],
  ['bỏ chốt cách gọi lọt trong cách gọi dài hơn', () => dotBien('if (!biTrum && !k.ngoai) ra.add(k.doc_id);', 'if (!k.ngoai) ra.add(k.doc_id);')],
  ['nhận cả văn bản ngoài chỉ mục', () => dotBien('if (!biTrum && !k.ngoai) ra.add(k.doc_id);', 'if (!biTrum) ra.add(k.doc_id);')],
  ['bỏ chốt năm, số hiệu đứng sau tên', () => dotBien('if (!/^ (nam )?(so )?\\d/.test(s.slice(cuoi))) khop.push(', 'khop.push(')],
  ['giữ cách gọi trùng ở hai văn bản', () => dotBien('v.goi.filter(x => dem[x] === 1)', 'v.goi.filter(x => dem[x] >= 1)')],
  ['Điều N của văn bản được gọi tên không được ưu tiên', () => dotBien('score += dungVanBan ? 500 : 200;', 'score += 200;')],
  ['văn bản được gọi tên không được ưu tiên', () => dotBien('if (dungVanBan) score += 60;', '')],
  ['không nhận tên văn bản', () => dotBien('const docHints = nhanRaVanBan(question);', 'const docHints = new Set();')],
  ['so tên theo chuỗi con, không theo cả chữ', () => dotBien("let i = s.indexOf(' ' + g + ' ');", "let i = s.indexOf(' ' + g);")],
  ['lời dặn liệt kê cả văn bản ngoài chỉ mục', () => dotBien('function systemPrompt() {\n    const vb = getVanBan().trong;', 'function systemPrompt() {\n    const vb = getVanBan().ds;')],
  ['lời chào đếm cả văn bản ngoài chỉ mục', () => dotBien('function loiChao() {\n    const vb = getVanBan().trong;', 'function loiChao() {\n    const vb = getVanBan().ds;')],
  ['lời dặn không liệt kê văn bản', () => dotBien("dong.push('Hệ thống hiện có ' + vb.length + ' văn bản: ' + vb.map(v => v.nhan).join('; ') + '.');", '')],
  ['ghi tay lại một số hiệu', () => dotBien("const dong = ['Bạn là trợ lý tra cứu văn bản pháp luật Việt Nam, trả lời bằng tiếng Việt.'];",
    "const dong = ['Bạn là trợ lý tra cứu Luật Đầu tư 143/2025/QH15, trả lời bằng tiếng Việt.'];")]
];

console.log('\n=== Đ2: nhãn và tên văn bản lấy từ bảng van_ban của chỉ mục (legal_ai.js) ===');
runTest('mã hiện tại: nhãn nguồn, nhận tên văn bản, thứ tự kết quả, lời dặn, lời chào', () => {
  const loi = kiem(SRC);
  assert.deepStrictEqual(loi, [], loi.join('; '));
});
for (const [ten, tao] of DOT_BIEN) {
  runTest('đột biến bị bắt: ' + ten, () => {
    const ma = tao();
    new vm.Script(ma, { filename: 'dot-bien.js' }); // đột biến hỏng cú pháp không tính là "bắt"
    const loi = kiem(ma);
    assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"');
    assert.ok(!loi.some(x => /^không nạp được mã|^lỗi khi chạy/.test(x)), 'đột biến làm hỏng mã thay vì đổi hành vi: ' + loi.join('; '));
  });
}
console.log('\nKết quả: ' + passed + '/' + total + ' đạt');
if (passed !== total) process.exitCode = 1;
