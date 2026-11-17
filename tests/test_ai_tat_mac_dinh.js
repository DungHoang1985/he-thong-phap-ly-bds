/**
 * tests/test_ai_tat_mac_dinh.js — S8 của đợt K3 (13/11/2026; anh Dũng chọn «AI tắt sẵn», «khóa chỉ trong phiên»).
 *
 * Rà soát kiến trúc 12/11/2026 (S8): trợ lý gửi đường dẫn tệp trên máy (và chữ đã gõ ở ô tìm) cho OpenRouter qua
 * tiêu đề HTTP-Referer; khóa API lưu chữ thường lâu dài trong localStorage; bộ lọc liên kết theo danh sách cấm có kẽ hở;
 * legal_nav.js chèn lịch sử điều hướng (sessionStorage) thẳng vào innerHTML và href.
 *
 * Kiểm (chạy docs/js/legal_ai.js, legal_nav.js trong DOM giả, fetch giả — không mạng, không trình duyệt):
 *   1. Mặc định không gọi mạng: nạp trang (kể cả khi localStorage còn khóa kiểu cũ), mở khung, gõ rồi Enter, bấm Gửi,
 *      bấm câu ví dụ → 0 lần gọi; khóa kiểu cũ bị xoá khỏi localStorage.
 *   2. Bật là thao tác chủ động: chưa tick «đã đọc cảnh báo» thì bấm bật không có tác dụng; tick + bật + nhập khóa →
 *      gửi đúng 1 lần; lệnh gọi không có HTTP-Referer, có referrerPolicy 'no-referrer', credentials 'omit';
 *      OpenRouter gửi provider.data_collection = 'deny'; không giá trị nào trong localStorage chứa khóa; khóa nằm ở
 *      sessionStorage. Bấm «Tắt AI» → xoá khóa của phiên, gửi lại → 0 lần gọi.
 *   3. Liên kết trong câu trả lời và ô nguồn: chỉ đường dẫn nội bộ có trong chỉ mục mới thành <a>.
 *   4. legal_nav.js: lịch sử gieo độc trong sessionStorage không sinh href ra ngoài, không sinh thẻ từ dữ liệu.
 *   5. Đột biến: mỗi bản sửa hỏng mã dưới đây phải làm bộ kiểm hỏng (và chạy trên mã trước S8 thì hỏng).
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const AI_PATH = path.resolve(__dirname, '..', 'docs', 'js', 'legal_ai.js');
const NAV_PATH = path.resolve(__dirname, '..', 'docs', 'js', 'legal_nav.js');
const AI_SRC = fs.readFileSync(AI_PATH, 'utf8');
const NAV_SRC = fs.readFileSync(NAV_PATH, 'utf8');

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

// ── DOM giả tối thiểu ───────────────────────────────────────────────────────
class FakeClassList {
  constructor(node) { this.node = node; }
  _get() { return (this.node.attrs['class'] || '').split(/\s+/).filter(Boolean); }
  _set(a) { this.node.attrs['class'] = a.join(' '); }
  contains(c) { return this._get().includes(c); }
  add(c) { const a = this._get(); if (!a.includes(c)) { a.push(c); this._set(a); } }
  remove(c) { this._set(this._get().filter(x => x !== c)); }
  toggle(c, force) {
    const on = force === undefined ? !this.contains(c) : !!force;
    if (on) this.add(c); else this.remove(c);
    return on;
  }
}

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parentNode = null;
    this.style = {};
    this.listeners = {};
    this._text = '';
    this._html = '';
    this.value = '';
    this.checked = false;
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this.classList = new FakeClassList(this);
  }
  set className(v) { this.attrs['class'] = String(v); }
  get className() { return this.attrs['class'] || ''; }
  set id(v) { this.attrs.id = String(v); }
  get id() { return this.attrs.id || ''; }
  set href(v) { this.attrs.href = String(v); }
  get href() { return this.attrs.href || ''; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  remove() { if (this.parentNode) this.parentNode.children = this.parentNode.children.filter(c => c !== this); }
  addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); }
  dispatch(ev, extra) {
    (this.listeners[ev] || []).forEach(fn => fn(Object.assign({ preventDefault() {}, stopPropagation() {} }, extra || {})));
  }
  click() { this.dispatch('click'); }
  focus() {}
  querySelector(sel) {
    const cls = sel.startsWith('.') ? sel.slice(1) : null;
    let hit = null;
    walk(this, n => { if (!hit && n !== this && cls && n.classList.contains(cls)) hit = n; });
    return hit;
  }
  get options() { return this.children.filter(c => c.tagName === 'OPTION'); }
  set textContent(v) { this._text = String(v); this._html = ''; this.children = []; }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  set innerHTML(v) { this._html = String(v); this._text = ''; this.children = []; }
  get innerHTML() { return this._html; }
}

function walk(node, fn) {
  fn(node);
  node.children.forEach(c => walk(c, fn));
}
function timNut(goc, dk) { let hit = null; walk(goc, n => { if (!hit && dk(n)) hit = n; }); return hit; }
function tatCaNut(goc, dk) { const a = []; walk(goc, n => { if (dk(n)) a.push(n); }); return a; }

function makeStorage(dau) {
  const m = Object.assign({}, dau || {});
  return {
    _m: m,
    getItem: k => (Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null),
    setItem: (k, v) => { m[k] = String(v); },
    removeItem: k => { delete m[k]; }
  };
}

const CHI_MUC = {
  docs: [
    { location: 'luat-dau-tu/X.html#X-D1', doc_id: 'X', title: 'Điều 1. Chuyển nhượng dự án đầu tư',
      text: 'Nhà đầu tư có quyền chuyển nhượng dự án đầu tư khi đáp ứng điều kiện.' },
    { location: 'luat-dau-tu/X.html#X-D2', doc_id: 'X', title: 'Điều 2. Điều kiện chuyển nhượng',
      text: 'Điều kiện chuyển nhượng dự án đầu tư gồm các điều kiện sau.' }
  ]
};

/** K5b (E-K5-01): bộ tìm chung giả (LoiTim, chỉ mục, bảng tình trạng) trả mọi Điều của CHI_MUC — trợ lý không còn
 *  bộ tìm cũ để lùi, chưa nạp được bộ tìm thì không gọi AI. */
function boTimGia() {
  return {
    __CHI_MUC_TIM__: {}, __TINH_TRANG__: {},
    LoiTim: { tim: () => ({ ket_qua: CHI_MUC.docs.map((d, i) => ({ neo: d.location.split('#')[1], diem_tho: 10 - i })) }) }
  };
}

/** Dựng legal_ai.js trong môi trường giả. Trả về {body, panel, window, goi, nut(), o(), cho()} */
function bootAi(src, them) {
  them = them || {};
  const body = new FakeNode('body');
  const localStorage = makeStorage(them.local);
  const sessionStorage = makeStorage(them.session);
  const document = {
    readyState: 'complete', body,
    createElement: tag => new FakeNode(tag),
    getElementById: id => timNut(body, n => n.attrs.id === id),
    addEventListener() {}
  };
  const goi = [];
  const fetch = async (url, opt) => {
    goi.push({ url, opt, body: JSON.parse(opt.body) });
    const giaGemini = { candidates: [{ content: { parts: [{ text: 'Trả lời giả.' }] } }] };
    const giaOR = { choices: [{ message: { content: 'Trả lời giả.' } }] };
    return { ok: true, status: 200, json: async () => (/openrouter/.test(url) ? giaOR : giaGemini) };
  };
  const window = {
    localStorage, sessionStorage, __SEARCH_INDEX__: CHI_MUC,
    ...(them.khongBoTim ? {} : boTimGia()),
    location: { href: 'file:///D:/may-nguoi-dung/site/luat-dau-tu/X.html?highlight=cau-da-go#X-D1', pathname: '/D:/may-nguoi-dung/site/luat-dau-tu/X.html' }
  };
  const sandbox = { window, document, console, setTimeout, clearTimeout, fetch, AbortController, globalThis: {} };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(src, sandbox, { filename: 'legal_ai.js' });
  const button = body.children.find(n => n.attrs.id === 'legal-ai-btn');
  const panel = body.children.find(n => n.attrs.id === 'legal-ai-panel');
  assert.ok(button && panel, 'không dựng được nút và khung trợ lý');
  button.click();
  const nut = dk => timNut(panel, dk);
  return {
    body, panel, window, goi, localStorage, sessionStorage,
    o: () => nut(n => n.tagName === 'TEXTAREA'),
    gui: () => nut(n => n.tagName === 'BUTTON' && n.classList.contains('lai-send')),
    tick: () => nut(n => n.tagName === 'INPUT' && n.attrs.type === 'checkbox'),
    batBtn: () => nut(n => n.tagName === 'BUTTON' && /Bật AI/.test(n.textContent)),
    tatBtn: () => nut(n => n.tagName === 'BUTTON' && n.getAttribute('aria-label') === 'Tắt AI'),
    khoa: () => nut(n => n.tagName === 'INPUT' && n.attrs.type === 'password'),
    nhaCungCap: () => nut(n => n.tagName === 'SELECT' && n.options.some(o => o.attrs.value === 'openrouter')),
    luu: () => nut(n => n.tagName === 'BUTTON' && /Lưu cài đặt/.test(n.textContent)),
    chip: () => nut(n => n.tagName === 'BUTTON' && n.classList.contains('lai-chip')),
    api: window.LegalAI
  };
}

const cho = () => new Promise(res => setTimeout(res, 20));

/** Gửi một câu: cach 'enter' (phím Enter trong ô nhập) hoặc 'nut' (bấm Gửi). */
async function guiCau(r, cau, cach) {
  const o = r.o();
  if (!o) return;
  o.value = cau;
  if (cach === 'enter') o.dispatch('keydown', { key: 'Enter', shiftKey: false, isComposing: false });
  else { const g = r.gui(); if (g) g.click(); }
  await cho();
}

function batQuaGiaoDien(r, nhaCungCap, khoa) {
  const t = r.tick();
  const b = r.batBtn();
  if (!t || !b) return false;
  t.checked = true;
  b.click();
  const chon = r.nhaCungCap();
  if (chon && nhaCungCap) { chon.value = nhaCungCap; chon.dispatch('change'); }
  const k = r.khoa();
  const l = r.luu();
  if (!k || !l) return false;
  k.value = khoa;
  l.click();
  return true;
}

const KHOA_CU = 'khoa-cu-trong-localstorage';
const KHOA_MOI = 'khoa-moi-cua-phien-xyz';

/** 1. Mặc định không gọi mạng. Trả về danh sách lỗi. */
async function kiemMacDinhKhongGoiMang(src) {
  const loi = [];
  let r;
  try {
    // khóa kiểu cũ ở localStorage, và cả khóa còn sót trong phiên nhưng CHƯA có cờ bật → vẫn không được gọi mạng
    r = bootAi(src, { local: { gemini_api_key: KHOA_CU, openrouter_api_key: KHOA_CU, legal_ai_provider: 'openrouter' },
      session: { openrouter_api_key: KHOA_CU, gemini_api_key: KHOA_CU } });
  } catch (e) { return ['không chạy được mã: ' + e.message]; }
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'enter');
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'nut');
  const c = r.chip();
  if (c) { c.click(); await cho(); }
  if (r.goi.length) loi.push('AI chưa bật mà đã gọi mạng ' + r.goi.length + ' lần');
  if (Object.values(r.localStorage._m).some(v => String(v).includes(KHOA_CU))) loi.push('khóa kiểu cũ còn trong localStorage');
  const batbox = timNut(r.panel, n => n.classList.contains('lai-batbox'));
  if (!batbox || batbox.style.display === 'none') loi.push('không hiện hộp «AI đang tắt» khi mở khung');
  return loi;
}

/** 2. Bật chủ động, gửi đúng 1 lần, không lộ thông tin máy, khóa chỉ trong phiên; tắt AI thì hết gửi. */
async function kiemBatChuDong(src, nhaCungCap) {
  const loi = [];
  let r;
  try { r = bootAi(src, {}); } catch (e) { return ['không chạy được mã: ' + e.message]; }
  // bấm bật khi CHƯA tick → không bật
  const b = r.batBtn();
  if (!b) return ['không thấy nút «Bật AI cho phiên này»'];
  b.click();
  if (r.sessionStorage.getItem('legal_ai_bat') === '1') loi.push('chưa tick đã đọc cảnh báo mà bấm bật vẫn bật');
  const k0 = r.khoa();
  if (k0 && r.luu()) { k0.value = KHOA_MOI; r.luu().click(); }
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'enter');
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'nut');
  if (r.goi.length) loi.push('chưa bật mà nhập khóa rồi gửi vẫn gọi mạng');
  // tick + bật + khóa → gửi 1 lần
  if (!batQuaGiaoDien(r, nhaCungCap, KHOA_MOI)) return loi.concat(['không bật được AI qua giao diện']);
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'nut');
  if (r.goi.length !== 1) loi.push('số lần gọi sau khi bật: ' + r.goi.length + ' (đợi 1)');
  else {
    const g = r.goi[0];
    const tieuDe = Object.keys((g.opt && g.opt.headers) || {}).map(x => x.toLowerCase());
    if (tieuDe.some(x => x.includes('referer'))) loi.push('lệnh gọi còn tiêu đề Referer');
    if (JSON.stringify(g.opt).includes('may-nguoi-dung') || JSON.stringify(g.opt).includes('cau-da-go')) loi.push('lệnh gọi chứa đường dẫn máy hoặc chữ đã gõ ở ô tìm');
    if (g.opt.referrerPolicy !== 'no-referrer') loi.push('thiếu referrerPolicy no-referrer');
    if (g.opt.credentials !== 'omit') loi.push('thiếu credentials omit');
    if (nhaCungCap === 'openrouter' && !(g.body.provider && g.body.provider.data_collection === 'deny')) loi.push('OpenRouter thiếu provider.data_collection = deny');
  }
  if (Object.values(r.localStorage._m).some(v => String(v).includes(KHOA_MOI))) loi.push('khóa nằm trong localStorage');
  if (!Object.values(r.sessionStorage._m).some(v => String(v).includes(KHOA_MOI))) loi.push('khóa không nằm trong sessionStorage');
  // tắt AI → xoá khóa của phiên, gửi lại không gọi
  const t = r.tatBtn();
  if (!t) return loi.concat(['không thấy nút «Tắt AI»']);
  t.click();
  if (Object.values(r.sessionStorage._m).some(v => String(v).includes(KHOA_MOI))) loi.push('tắt AI mà khóa còn trong sessionStorage');
  const truoc = r.goi.length;
  await guiCau(r, 'Hồ sơ đề nghị chấp thuận chủ trương đầu tư gồm gì?', 'nut');
  if (r.goi.length !== truoc) loi.push('đã tắt AI mà vẫn gọi mạng');
  return loi;
}

/** K5b (E-K5-01): chưa nạp được bộ tìm chung → đã bật AI, có khóa mà gửi vẫn 0 lần gọi mạng, hiện lời báo. */
async function kiemThieuBoTim(src) {
  const loi = [];
  let r;
  try { r = bootAi(src, { khongBoTim: true }); } catch (e) { return ['không chạy được mã: ' + e.message]; }
  if (!batQuaGiaoDien(r, 'gemini', KHOA_MOI)) return ['không bật được AI qua giao diện'];
  await guiCau(r, 'Điều kiện chuyển nhượng dự án đầu tư là gì?', 'nut');
  if (r.goi.length) loi.push('chưa nạp được bộ tìm mà vẫn gọi AI ' + r.goi.length + ' lần');
  const coBao = tatCaNut(r.panel, n => /Chưa nạp được bộ tìm/.test((n.textContent || '') + (n.innerHTML || ''))).length > 0;
  if (!coBao) loi.push('chưa nạp được bộ tìm mà không hiện lời báo');
  return loi;
}

/** 3.Liên kết: danh sách cho phép. */
function kiemLienKet(src) {
  const loi = [];
  let r;
  try { r = bootAi(src, { session: { legal_ai_chat: JSON.stringify([{ role: 'user', text: 'Hỏi' },
    { role: 'ai', text: 'Đáp', sources: [{ url: 'javascript:alert(1)', label: 'Nguồn độc', title: 'x' },
      { url: '../luat-dau-tu/X.html#X-D1', label: 'Điều 1 · X', title: 'X — Điều 1' }] }]) } }); }
  catch (e) { return ['không chạy được mã: ' + e.message]; }
  const md = r.api.renderMarkdown;
  const xau = [
    '[a](\u0001javascript:alert(1))', '[b](//may-chu-la.example/x)', '[c](/\\may-chu-la.example/x)',
    '[d](https://may-chu-la.example/x)', '[e](javascript:alert(1))', '[f](data:text/html;base64,PHNjcmlwdD4=)',
    '[g](../luat-dau-tu/KHONG-CO.html#KHONG-CO-D9)'
  ];
  xau.forEach(x => { if (/<a\b/.test(md(x))) loi.push('liên kết lọt qua bộ lọc: ' + JSON.stringify(x)); });
  if (!/<a\b[^>]*href="\.\.\/luat-dau-tu\/X\.html#X-D1"/.test(md('[Điều 1](../luat-dau-tu/X.html#X-D1)'))) loi.push('liên kết nội bộ hợp lệ bị bỏ');
  if (!/<a\b/.test(md('[Điều 2](./luat-dau-tu/X.html#X-D2)'))) loi.push('liên kết nội bộ hợp lệ (base .) bị bỏ');
  const nguon = tatCaNut(r.panel, n => n.classList.contains('lai-source'));
  if (nguon.some(n => n.tagName === 'A' && /javascript:/i.test(n.attrs.href || ''))) loi.push('nguồn javascript: đọc lại từ phiên thành liên kết');
  if (!nguon.some(n => n.tagName === 'A' && n.attrs.href === '../luat-dau-tu/X.html#X-D1')) loi.push('nguồn hợp lệ không thành liên kết');
  return loi;
}

/** 4. legal_nav.js: lịch sử gieo độc. */
function kiemLichSu(src) {
  const loi = [];
  const body = new FakeNode('body');
  const docAll = [];
  const document = {
    readyState: 'loading', body, title: 'Trang thử', // 'loading': không chạy init đầy đủ, gọi thẳng renderHistoryPanel
    createElement: tag => { const n = new FakeNode(tag); docAll.push(n); return n; },
    getElementById: id => timNut(body, n => n.attrs.id === id),
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {}
  };
  const doc = [
    { href: '/D:/site/a.html#A-D1', docId: 'A', docTitle: 'Văn bản A', fragment: 'Điều 1' },
    { href: 'javascript:alert(document.title)', docId: '<img src=x onerror=alert(1)>', fragment: '<b>x</b>' },
    { href: '//may-chu-la.example/x', docId: 'B', fragment: 'B' },
    { href: '/\\may-chu-la.example/x', docId: 'C', fragment: 'C' },
    { href: '/D:/site/b.html#B-D2', docId: '<img src=x onerror=alert(2)>', docTitle: 'Văn bản B', fragment: '<svg onload=alert(3)>' }
  ];
  const sessionStorage = makeStorage({ legal_nav_history: JSON.stringify(doc) });
  const window = { location: { href: 'file:///D:/site/b.html#B-D2', pathname: '/D:/site/b.html', hash: '#B-D2', protocol: 'file:', host: '' },
    addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) };
  const sandbox = { window, document, sessionStorage, localStorage: makeStorage(), console, setTimeout, clearTimeout, URL,
    MutationObserver: class { observe() {} }, globalThis: {} };
  sandbox.globalThis = sandbox;
  try {
    vm.runInNewContext(src, sandbox, { filename: 'legal_nav.js' });
    const nav = window.__LEGAL_NAV__;
    if (!nav || typeof nav.renderHistoryPanel !== 'function') return ['legal_nav.js không xuất renderHistoryPanel'];
    nav.renderHistoryPanel();
  } catch (e) { return ['không chạy được legal_nav.js: ' + e.message]; }
  const panel = timNut(body, n => n.attrs.id === 'legal-nav-history') || docAll.find(n => n.attrs.id === 'legal-nav-history');
  if (!panel) return ['không dựng bảng lịch sử'];
  const html = [];
  walk(panel, n => { if (n.innerHTML) html.push(n.innerHTML); });
  if (html.some(h => /<img|<svg|<b>|onerror|onload/i.test(h))) loi.push('bảng lịch sử ghép HTML từ dữ liệu phiên');
  const lk = tatCaNut(panel, n => n.tagName === 'A');
  lk.forEach(a => {
    const h = a.attrs.href || '';
    if (!/^\/(?![/\\])/.test(h) || /^javascript:/i.test(h)) loi.push('href lạ trong bảng lịch sử: ' + h);
  });
  return loi;
}

// ── Đột biến ────────────────────────────────────────────────────────────────
function dotBien(src, ten, tu, thanh) {
  const nl = src.includes('\r\n') ? '\r\n' : '\n';
  const a = tu.replace(/\n/g, nl);
  const b = thanh.replace(/\n/g, nl);
  const n = src.split(a).length - 1;
  assert.strictEqual(n, 1, 'đột biến "' + ten + '": mẫu cần thay phải xuất hiện đúng 1 lần, thấy ' + n);
  return src.replace(a, b);
}

const DOT_BIEN_AI = [
  ['send không đòi cờ bật', () => dotBien(AI_SRC, 'bỏ cờ', 'const apiKey = aiDaBat() ? khoaPhien(provider) : null;',
    "const apiKey = khoaPhien(provider) || store.local.get(provider === 'openrouter' ? OR_KEY_STORAGE : KEY_STORAGE);")],
  ['không xoá khóa kiểu cũ', () => dotBien(AI_SRC, 'giữ khóa cũ', '    store.local.del(KEY_STORAGE);\n    store.local.del(OR_KEY_STORAGE);\n    loadMessages();',
    '    loadMessages();')],
  ['trả lại HTTP-Referer', () => dotBien(AI_SRC, 'referer', "          'X-Title': 'Legal Portal AI'",
    "          'HTTP-Referer': typeof window !== 'undefined' ? window.location.href : '',\n          'X-Title': 'Legal Portal AI'")],
  ['bỏ chặn thu dữ liệu OpenRouter', () => dotBien(AI_SRC, 'data_collection', "          provider: { data_collection: 'deny' }\n", '')
    .replace("temperature: 0.2,\n        })".replace(/\n/g, AI_SRC.includes('\r\n') ? '\r\n' : '\n'), "temperature: 0.2\n        })".replace(/\n/g, AI_SRC.includes('\r\n') ? '\r\n' : '\n'))],
  ['ghi khóa vào localStorage', () => dotBien(AI_SRC, 'khóa local', '        store.session.set(OR_KEY_STORAGE, v);', '        store.local.set(OR_KEY_STORAGE, v); store.session.set(OR_KEY_STORAGE, v);')],
  ['bỏ bước tick', () => dotBien(AI_SRC, 'bỏ tick', '      if (!els.batTick.checked) {', '      if (false) {')],
  ['trả lại bộ lọc danh sách cấm', () => dotBien(AI_SRC, 'danh sách cấm',
    "    if (typeof url !== 'string' || !RE_LIEN_KET_NOI_BO.test(url)) return false;",
    "    return !/^\\s*(javascript|data|vbscript):/i.test(url || '');")],
  ['nguồn không qua bộ lọc', () => dotBien(AI_SRC, 'nguồn', '          src.appendChild(isSafeUrl(s && s.url)', '          src.appendChild(true')],
  ['tắt AI không xoá khóa', () => dotBien(AI_SRC, 'tắt giữ khóa', '    store.session.del(OR_KEY_STORAGE);\n    if (els.batTick)', '    if (els.batTick)')]
];
// K5b (E-K5-01): trả lại đường lùi lặng lẽ (gửi AI ngữ cảnh lấy thẳng từ chỉ mục ô tìm khi chưa có bộ tìm chung)
const DOT_BIEN_BO_TIM = [
  ['lùi lặng lẽ khi chưa nạp bộ tìm', () => dotBien(AI_SRC, 'lùi lặng lẽ',
    '    const hits = retrieveLoiTim(retrievalQuery, ngayHomNay(), TOP_K);',
    '    const hits = retrieveLoiTim(retrievalQuery, ngayHomNay(), TOP_K) || getIndex().slice(0, TOP_K).map(d => ({ doc_id: d.doc_id, location: d.location, title: d.title, text: d.text }));')]
];
const DOT_BIEN_NAV = [
  ['lịch sử ghép HTML', () => dotBien(NAV_SRC, 'innerHTML', "      const docSpan = chu('span', entry.docId || '?', { class: 'lnh-doc' });",
    "      const docSpan = document.createElement('span'); docSpan.innerHTML = entry.docId || '?';")],
  ['lịch sử nhận mọi href', () => dotBien(NAV_SRC, 'href', "    return Array.isArray(h) ? h.filter(e => e && typeof e === 'object' && laDuongDanCungNguon(e.href)) : [];",
    '    return Array.isArray(h) ? h : [];')]
];

async function main() {
  console.log('=== S8 (K3): trợ lý AI tắt sẵn, không lộ thông tin máy, lọc liên kết (legal_ai.js, legal_nav.js) ===');
  const l1 = await kiemMacDinhKhongGoiMang(AI_SRC);
  runTest('mặc định không gọi mạng; khóa kiểu cũ bị xoá; hiện hộp «AI đang tắt»', () => assert.deepStrictEqual(l1, [], l1.join('; ')));
  for (const ncc of ['gemini', 'openrouter']) {
    const l2 = await kiemBatChuDong(AI_SRC, ncc);
    runTest('bật chủ động rồi gửi 1 lần, không Referer, khóa chỉ trong phiên, tắt thì hết gửi (' + ncc + ')',
      () => assert.deepStrictEqual(l2, [], l2.join('; ')));
  }
  const l5 = await kiemThieuBoTim(AI_SRC);
  runTest('K5b: chưa nạp được bộ tìm chung thì không gọi AI, hiện lời báo', () => assert.deepStrictEqual(l5, [], l5.join('; ')));
  for (const [ten, tao] of DOT_BIEN_BO_TIM) {
    const loi = await kiemThieuBoTim(tao());
    runTest('đột biến bị bắt: ' + ten, () => assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"'));
  }
  const l3 = kiemLienKet(AI_SRC);
  runTest('liên kết trong câu trả lời và ô nguồn theo danh sách cho phép', () => assert.deepStrictEqual(l3, [], l3.join('; ')));
  const l4 = kiemLichSu(NAV_SRC);
  runTest('bảng lịch sử điều hướng không ghép HTML, không href ra ngoài', () => assert.deepStrictEqual(l4, [], l4.join('; ')));

  for (const [ten, tao] of DOT_BIEN_AI) {
    const ma = tao();
    let loi = (await kiemMacDinhKhongGoiMang(ma)).concat(kiemLienKet(ma));
    for (const ncc of ['gemini', 'openrouter']) loi = loi.concat(await kiemBatChuDong(ma, ncc));
    runTest('đột biến bị bắt: ' + ten, () => assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"'));
  }
  for (const [ten, tao] of DOT_BIEN_NAV) {
    const loi = kiemLichSu(tao());
    runTest('đột biến bị bắt: ' + ten, () => assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"'));
  }
  console.log('\nKết quả: ' + passed + '/' + total + ' đạt');
  if (passed !== total) process.exitCode = 1;
}

main().catch(e => { console.error('FAIL: lỗi không bắt được: ' + (e && e.stack || e)); process.exitCode = 1; });
