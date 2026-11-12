/**
 * tests/test_tim_tu_trang_chu_de.js
 * Lỗi S6 của rà soát kiến trúc 12/11/2026: ô tìm kiếm mở từ trang chủ đề (site/chu-de/*.html) trả liên kết hỏng
 * (chu-de/luat-dau-tu/…) vì resolveResultUrl của docs/js/legal_search.js chỉ dò chuỗi "/luat-dau-tu/" trong địa chỉ.
 *
 * Nay đường dẫn kết quả tính theo gốc cổng mà MkDocs ghi sẵn trong từng trang (#__config.base). Kiểm:
 *  1. Trên TỪNG trang đã dựng (trang chủ, lịch hiệu lực, 7 trang chủ đề, mọi trang văn bản), với gốc đọc từ chính
 *     trang đó, đường dẫn tới mọi trang có trong chỉ mục tìm kiếm phải trỏ đúng một tệp có thật trong site/.
 *  2. Các kết quả cũ phải giữ nguyên (trang văn bản → trang cùng thư mục; trang chủ).
 *  3. Thư mục con sâu hơn một cấp, và trang không có #__config (dự phòng).
 *  4. Đột biến: trả lại cách tính cũ thì bước 1 phải lộ lỗi.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const GOC = path.resolve(__dirname, '..');
const SITE = path.join(GOC, 'site');
const MA_NGUON = fs.readFileSync(path.join(GOC, 'docs', 'js', 'legal_search.js'), 'utf8');

/** Nạp legal_search.js trong môi trường giả: trang ở `pathname`, #__config có base `base` (undefined = không có). */
function nap(ma, pathname, base) {
  const win = { location: { pathname: pathname, hash: '' }, sessionStorage: { getItem() { return null; }, setItem() {} },
                performance: { now: () => 0 } };
  const doc = {
    readyState: 'loading',  // không dựng giao diện; chỉ lấy hàm
    addEventListener() {},
    getElementById(id) {
      if (id === '__config' && base !== undefined) return { textContent: JSON.stringify({ base: base, features: [] }) };
      return null;
    },
    querySelector() { return null; }, querySelectorAll() { return []; }, createElement() { return {}; }, body: {}
  };
  const sandbox = { window: win, document: doc, sessionStorage: win.sessionStorage, performance: win.performance,
                    console: console, setTimeout: setTimeout, clearTimeout: clearTimeout };
  vm.createContext(sandbox);
  vm.runInContext(ma, sandbox);
  assert(win.__LEGAL_SEARCH__ && typeof win.__LEGAL_SEARCH__.resolveResultUrl === 'function');
  return win.__LEGAL_SEARCH__.resolveResultUrl;
}

function lietKeTrang(thuMuc, tuGoc) {
  let ra = [];
  for (const e of fs.readdirSync(thuMuc, { withFileTypes: true })) {
    const p = path.join(thuMuc, e.name), rel = tuGoc ? tuGoc + '/' + e.name : e.name;
    if (e.isDirectory()) {
      if (!['assets', 'js', 'css', 'search'].includes(e.name)) ra = ra.concat(lietKeTrang(p, rel));
    } else if (e.name.endsWith('.html') && e.name !== '404.html') ra.push(rel);
  }
  return ra;
}

function gocCuaTrang(rel) {
  const m = /<script id="__config" type="application\/json">(.*?)<\/script>/.exec(fs.readFileSync(path.join(SITE, rel), 'utf8'));
  assert(m, 'trang ' + rel + ' không có #__config');
  return JSON.parse(m[1]).base;
}

// Chỉ mục tìm kiếm đã dựng → các tệp đích khác nhau
const sb = { window: {} };
vm.createContext(sb);
vm.runInContext(fs.readFileSync(path.join(SITE, 'js', 'search_index.js'), 'utf8'), sb);
const cacDich = Array.from(new Set(sb.window.__SEARCH_INDEX__.docs.map(d => d.location)));
const tepDich = Array.from(new Set(cacDich.map(l => l.split('#')[0])));
assert(tepDich.length >= 19, 'chỉ mục phải có trang của mọi văn bản: ' + tepDich.length);
assert(tepDich.some(t => t.startsWith('luat-dau-tu/')));

const cacTrang = lietKeTrang(SITE, '');
const trangChuDe = cacTrang.filter(t => t.startsWith('chu-de/'));
assert(trangChuDe.length >= 7, 'phải có các trang chủ đề: ' + trangChuDe.length);
assert(cacTrang.includes('index.html') && cacTrang.includes('lich-hieu-luc.html'));

/** Bước 1: trả danh sách liên kết hỏng khi tìm từ mọi trang đã dựng. */
function lienKetHong(ma) {
  const hong = [];
  for (const trang of cacTrang) {
    const tinh = nap(ma, '/' + SITE.replace(/\\/g, '/') + '/' + trang, gocCuaTrang(trang));
    const thuMucTrang = path.dirname(path.join(SITE, trang));
    for (const dich of tepDich) {
      const url = tinh(dich + '#neo');
      assert(url.endsWith('#neo'), 'mất neo: ' + url);
      const tep = path.resolve(thuMucTrang, url.split('#')[0]);
      if (!fs.existsSync(tep) || path.resolve(SITE, dich) !== tep) hong.push(trang + ' → ' + url);
    }
  }
  return hong;
}

const hong = lienKetHong(MA_NGUON);
assert.strictEqual(hong.length, 0, hong.length + ' liên kết hỏng, ví dụ: ' + hong.slice(0, 5).join(' | '));
console.log('✓ ' + cacTrang.length + ' trang × ' + tepDich.length + ' tệp đích: mọi kết quả tìm mở đúng trang');

// Ví dụ của báo cáo: từ trang chủ đề
let tinh = nap(MA_NGUON, '/D:/cong/site/chu-de/dat-dai.html', '..');
assert.strictEqual(tinh('luat-dau-tu/L31-2024-QH15.html#L31-2024-QH15-D79'), '../luat-dau-tu/L31-2024-QH15.html#L31-2024-QH15-D79');
assert.strictEqual(tinh('index.html'), '../index.html');
assert.strictEqual(tinh('lich-hieu-luc.html'), '../lich-hieu-luc.html');
assert.strictEqual(tinh('chu-de/nha-o.html#so-do'), 'nha-o.html#so-do');
console.log('✓ từ trang chủ đề: ../luat-dau-tu/…, không còn chu-de/luat-dau-tu/…');

// 2. Kết quả cũ giữ nguyên
tinh = nap(MA_NGUON, 'D:/ANTIGRAVITY/project 7/legal-portal/site/luat-dau-tu/L143-2025-QH15.html', '..');
assert.strictEqual(tinh('luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14'), 'L143-2025-QH15.html#L143-2025-QH15-D14');
assert.strictEqual(tinh('luat-dau-tu/ND96-2026-CP.html#ND96-2026-CP-D14'), 'ND96-2026-CP.html#ND96-2026-CP-D14');
assert.strictEqual(tinh('index.html'), '../index.html');
assert.strictEqual(tinh('chu-de/dat-dai.html'), '../chu-de/dat-dai.html');
tinh = nap(MA_NGUON, 'D:/cong/site/index.html', '.');
assert.strictEqual(tinh('luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14'), 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');
assert.strictEqual(tinh('index.html'), 'index.html');
// địa chỉ dùng dấu \ của Windows
tinh = nap(MA_NGUON, 'D:\\cong\\site\\chu-de\\nha-o.html', '..');
assert.strictEqual(tinh('luat-dau-tu/L27-2023-QH15.html#x'), '../luat-dau-tu/L27-2023-QH15.html#x');
console.log('✓ trang văn bản và trang chủ cho kết quả như cũ');

// 3. Thư mục sâu hơn một cấp; trang không có #__config
tinh = nap(MA_NGUON, '/cong/site/a/b/trang.html', '../..');
assert.strictEqual(tinh('luat-dau-tu/L31-2024-QH15.html#x'), '../../luat-dau-tu/L31-2024-QH15.html#x');
assert.strictEqual(tinh('a/b/khac.html'), 'khac.html');
assert.strictEqual(tinh('a/c/khac.html'), '../../a/c/khac.html');
tinh = nap(MA_NGUON, '/cong/site/luat-dau-tu/L31-2024-QH15.html', undefined);
assert.strictEqual(tinh('luat-dau-tu/ND96-2026-CP.html#x'), 'ND96-2026-CP.html#x');
assert.strictEqual(tinh('index.html'), '../index.html');
tinh = nap(MA_NGUON, '/cong/site/index.html', undefined);
assert.strictEqual(tinh('luat-dau-tu/ND96-2026-CP.html#x'), 'luat-dau-tu/ND96-2026-CP.html#x');
console.log('✓ thư mục sâu hơn và trang không có #__config');

// 4. Đột biến: cách tính cũ (chỉ nhận thư mục luat-dau-tu) phải lộ lỗi ở trang chủ đề
const CU = "return base.replace(/\\/+$/, '') + '/' + targetLoc;";
assert.strictEqual(MA_NGUON.split(CU).length - 1, 1, 'không tìm thấy dòng để gây đột biến');
const dotBien = [
  MA_NGUON.replace(CU, "return (thuMuc === 'luat-dau-tu' ? '../' : '') + targetLoc;"),
  MA_NGUON.replace(CU, 'return targetLoc;'),
];
for (const ma of dotBien) {
  const h = lienKetHong(ma);
  assert(h.length > 0, 'đột biến không bị bắt');
  assert(h.some(x => x.startsWith('chu-de/')), 'đột biến phải lộ ở trang chủ đề');
}
console.log('✓ đột biến (dot_bien) trả cách tính cũ bị bắt ở trang chủ đề');
console.log('OK test_tim_tu_trang_chu_de');
