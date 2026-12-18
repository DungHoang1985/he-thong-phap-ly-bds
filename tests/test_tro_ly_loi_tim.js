/**
 * tests/test_tro_ly_loi_tim.js — K5b (17/11/2026), ngoại lệ E-K5-01 (anh Dũng duyệt): gỡ bộ tìm cũ `retrieve` của
 * trợ lý AI (docs/js/legal_ai.js). Bốn câu thứ tự trước đây chạy trên chỉ mục giả bằng bộ cũ
 * (tests/test_nhan_van_ban.js) nay chạy bằng đúng đường trợ lý đang dùng — `retrieveLoiTim` (lõi chung
 * docs/js/loi_tim.js) — trên chỉ mục THẬT của cổng (docs/js/search_index.js, chi_muc_tim.js, tinh_trang.js).
 *
 * Kiểm:
 *   1. «Điều N» của văn bản được gọi tên đứng đầu: Luật Đầu tư → L143 Điều 34; Luật Đầu tư công → L58 Điều 34.
 *   2. Văn bản được gọi tên được ưu tiên: «ký quỹ … Luật Đầu tư» → L143 Điều 30 đứng đầu (bộ cũ ra NĐ 96 Điều 105);
 *      «ký quỹ … Luật Đầu tư công» → kết quả đầu không phải của Luật Đầu tư (không nhận nhầm tên ngắn trong tên dài).
 *   3. Thiếu lõi chung (chưa nạp) → `retrieveLoiTim` trả null; legal_ai.js không còn `retrieve`, `scoreEntry`.
 *   4. Đột biến: bỏ gán «Điều N» theo văn bản được gọi tên, bỏ hệ số văn bản được gọi tên ở loi_tim.js → bộ kiểm hỏng.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..');
const JS = t => path.join(ROOT, 'docs', 'js', t);
const AI_SRC = fs.readFileSync(JS('legal_ai.js'), 'utf8');
const LOI_SRC = fs.readFileSync(JS('loi_tim.js'), 'utf8');
const NGAY = '2026-11-17';

const docDuLieu = (tep, ten) => JSON.parse(fs.readFileSync(JS(tep), 'utf8')
  .replace(new RegExp('^window\\.' + ten + ' = '), '').replace(/;\s*$/, ''));
const SEARCH_INDEX = docDuLieu('search_index.js', '__SEARCH_INDEX__');
const CHI_MUC_TIM = docDuLieu('chi_muc_tim.js', '__CHI_MUC_TIM__');
const TINH_TRANG = docDuLieu('tinh_trang.js', '__TINH_TRANG__');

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

/** Nạp lõi chung (bản `loiSrc`, null = không nạp) và trợ lý trong ngữ cảnh riêng; trả về các hàm trợ lý xuất ra. */
function nap(loiSrc) {
  const module = { exports: {} };
  const sandbox = { module, console, setTimeout, clearTimeout, __SEARCH_INDEX__: SEARCH_INDEX };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  if (loiSrc !== null) {
    const m2 = { exports: {} };
    vm.runInContext('(function (module, exports) {' + loiSrc + '\n})', sandbox, { filename: 'loi_tim.js' })(m2, m2.exports);
    if (!sandbox.LoiTim) sandbox.LoiTim = m2.exports;
    sandbox.__CHI_MUC_TIM__ = CHI_MUC_TIM;
    sandbox.__TINH_TRANG__ = TINH_TRANG;
  }
  vm.runInContext(AI_SRC, sandbox, { filename: 'legal_ai.js' });
  return module.exports;
}

const dau = hits => (hits && hits.length ? hits[0].location.split('#')[1] : '(không có)');

/** Bốn câu thứ tự trên dữ liệu thật; trả về danh sách lỗi (rỗng = đạt). */
function kiemThuTu(loiSrc) {
  const loi = [];
  const ghi = (dung, ten) => { if (!dung) loi.push(ten); };
  let ai;
  try { ai = nap(loiSrc); } catch (e) { return ['không nạp được mã: ' + (e && e.message)]; }
  try {
    const tim = cau => dau(ai.retrieveLoiTim(cau, NGAY, 8));
    let r = tim('Khoản 3 Điều 34 Luật Đầu tư giao Chính phủ quy định gì?');
    ghi(r === 'L143-2025-QH15-D34', 'hỏi Điều 34 Luật Đầu tư mà kết quả đầu là ' + r);
    r = tim('Khoản 3 Điều 34 Luật Đầu tư công giao Chính phủ quy định gì?');
    ghi(r === 'L58-2024-QH15-D34', 'hỏi Điều 34 Luật Đầu tư công mà kết quả đầu là ' + r);
    r = tim('Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào');
    ghi(r === 'L143-2025-QH15-D30', 'gọi tên Luật Đầu tư (ký quỹ) mà kết quả đầu là ' + r);
    r = tim('Theo Luật Đầu tư công thì ký quỹ bảo đảm thực hiện dự án thế nào');
    ghi(r !== '(không có)' && !r.startsWith('L143-2025-QH15-'), 'gọi tên Luật Đầu tư công (ký quỹ) mà kết quả đầu là ' + r);
  } catch (e) {
    loi.push('lỗi khi chạy: ' + (e && e.message));
  }
  return loi;
}

function dotBien(cu, moi) {
  assert.ok(LOI_SRC.split(cu).length === 2, 'đoạn mã để đột biến không còn (hoặc lặp): ' + cu);
  return LOI_SRC.replace(cu, moi);
}

const DOT_BIEN = [
  ['«Điều N» không gán theo văn bản được gọi tên',
    () => dotBien('var trongKho = nhan.filter(function (x) { return x.trong_kho; });', 'var trongKho = [];')],
  ['văn bản được gọi tên không được ưu tiên', () => dotBien('hs.HE_SO_VAN_BAN_NHAN_RA : 1.0', '1.0 : 1.0')]
];

console.log('\n=== K5b (E-K5-01): trợ lý AI chỉ dùng bộ tìm chung — thứ tự trên dữ liệu thật ===');
runTest('mã hiện tại: «Điều N» và văn bản được gọi tên đứng đầu (4 câu, dữ liệu thật)', () => {
  const loi = kiemThuTu(LOI_SRC);
  assert.deepStrictEqual(loi, [], loi.join('; '));
});
runTest('trợ lý lấy đúng nguyên văn và liên kết của đoạn CV 1153 và NQ 17', () => {
  const ai = nap(LOI_SRC);
  for (const [cau, neo] of [
    ['Ghi diện tích của thửa đất bằng số Ả Rập, được làm tròn số đến một chữ số thập phân', 'CV1153-2026-BNNMT-QLDD-PA-892'],
    ['không để lãng phí tài sản của nhà nước, người dân, doanh nghiệp kéo dài', 'NQ17-2026-CP-PA-12']
  ]) {
    const hit = ai.retrieveLoiTim(cau, NGAY, 8).find(r => r.location.endsWith('#' + neo));
    assert.ok(hit && hit.text.includes(cau), neo);
  }
});
runTest('thiếu lõi chung: retrieveLoiTim trả null; không còn bộ tìm cũ', () => {
  const ai = nap(null);
  assert.strictEqual(ai.retrieveLoiTim('Điều 34 Luật Đầu tư', NGAY, 8), null);
  assert.strictEqual(ai.retrieve, undefined, 'legal_ai.js còn xuất retrieve');
  assert.ok(!/function\s+(retrieve|scoreEntry)\s*\(/.test(AI_SRC), 'legal_ai.js còn hàm retrieve hoặc scoreEntry');
  assert.ok(typeof ai.BAO_CHUA_NAP_BO_TIM === 'string' && /tải lại trang/.test(ai.BAO_CHUA_NAP_BO_TIM),
    'thiếu lời báo chưa nạp được bộ tìm');
});
for (const [ten, tao] of DOT_BIEN) {
  runTest('đột biến bị bắt: ' + ten, () => {
    const ma = tao();
    new vm.Script(ma, { filename: 'dot-bien.js' });
    const loi = kiemThuTu(ma);
    assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"');
    assert.ok(!loi.some(x => /^không nạp được mã|^lỗi khi chạy/.test(x)), 'đột biến làm hỏng mã thay vì đổi hành vi: ' + loi.join('; '));
  });
}
console.log('\nKết quả: ' + passed + '/' + total + ' đạt');
if (passed !== total) process.exitCode = 1;
