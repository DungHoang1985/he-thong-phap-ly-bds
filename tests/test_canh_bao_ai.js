/**
 * tests/test_canh_bao_ai.js — QD-HT-04: trợ lý chat phải luôn hiện cảnh báo
 * "không nhập thông tin dự án" (GĐ2a, bước L2).
 *
 * Chạy docs/js/legal_ai.js trong một DOM giả tối thiểu (không cần trình duyệt, không cần mạng),
 * mở khung trợ lý ở hai trạng thái (chưa có key, đã có key) và kiểm cảnh báo:
 *   - là con trực tiếp của khung, đứng trước ô nhập câu hỏi;
 *   - có đủ ý: không nhập thông tin dự án, chỉ hỏi đáp văn bản công khai, câu hỏi gửi ra ngoài;
 *   - không bị ẩn (display none, thuộc tính hidden, aria-hidden) ở cả hai trạng thái.
 * Kiểm thử đột biến: 5 bản sửa hỏng mã (bỏ phần tử, rút chữ, ẩn khi mở, gắn hidden, đặt sau ô nhập)
 * phải đều bị bộ kiểm này bắt.
 *
 * Đ1 (rà soát 08/11/2026, anh Dũng chọn): ô chọn mô hình OpenRouter không có mô hình miễn phí (":free"),
 * không có lựa chọn/ô nhập tay; mô hình miễn phí đã lưu từ trước không được gửi đi (kiểm cả đường gửi thật
 * bằng fetch giả); mỗi câu trả lời có nguồn kèm dòng giới hạn hiệu lực do mã gắn. 4 đột biến phải bị bắt.
 *
 * K3 (13/11/2026, ngoại lệ E-K3-02, anh Dũng duyệt): từ S8 trợ lý TẮT SẴN, khóa chỉ giữ trong phiên — khóa gieo vào
 * localStorage không còn làm trợ lý «đã có key». Trạng thái «đã có key» và các phép kiểm Đ1 nay bật AI QUA GIAO DIỆN
 * (tick đã đọc cảnh báo → Bật AI cho phiên này → nhập khóa → Lưu) trước khi kiểm; câu kiểm tra giữ nguyên.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const SRC_PATH = path.resolve(__dirname, '..', 'docs', 'js', 'legal_ai.js');
const SRC = fs.readFileSync(SRC_PATH, 'utf8');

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
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this.classList = new FakeClassList(this);
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); }
  click() { (this.listeners.click || []).forEach(fn => fn({ preventDefault() {} })); }
  focus() {}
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

function makeEnv(withKey, them) {
  them = them || {};
  const body = new FakeNode('body');
  const storage = () => {
    const m = {};
    return {
      getItem: k => (Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null),
      setItem: (k, v) => { m[k] = String(v); },
      removeItem: k => { delete m[k]; }
    };
  };
  const localStorage = storage();
  // K3 (E-K3-02): «đã có key» không còn gieo vào localStorage — boot() bật AI qua giao diện (batAiQuaGiaoDien).
  Object.keys(them.local || {}).forEach(k => localStorage.setItem(k, them.local[k]));
  const sessionStorage = storage();
  Object.keys(them.session || {}).forEach(k => sessionStorage.setItem(k, them.session[k]));
  const document = {
    readyState: 'complete',
    body,
    createElement: tag => new FakeNode(tag),
    getElementById: id => {
      let hit = null;
      walk(body, n => { if (!hit && n.attrs.id === id) hit = n; });
      return hit;
    },
    addEventListener() {}
  };
  const window = { localStorage, sessionStorage, location: { href: 'file:///x/index.html', pathname: '/x/index.html' } };
  if (them.chiMuc) window.__SEARCH_INDEX__ = them.chiMuc;
  // K5b (E-K5-01): bộ tìm chung giả trả mọi Điều của chỉ mục giả — trợ lý không còn bộ tìm cũ để lùi
  if (them.chiMuc) Object.assign(window, { __CHI_MUC_TIM__: {}, __TINH_TRANG__: {},
    LoiTim: { tim: () => ({ ket_qua: them.chiMuc.docs.map((d, i) => ({ neo: d.location.split('#')[1], diem_tho: 10 - i })) }) } });
  const sandbox = { window, document, console, setTimeout, clearTimeout, globalThis: {} };
  if (them.fetch) { sandbox.fetch = them.fetch; sandbox.AbortController = AbortController; }
  sandbox.globalThis = sandbox;
  return { sandbox, body, window };
}

/** K3 (E-K3-02): bật AI qua giao diện như người dùng — tick «đã đọc cảnh báo», bấm «Bật AI cho phiên này», chọn nền
 *  tảng, nhập khóa, bấm «Lưu cài đặt». */
function batAiQuaGiaoDien(panel, nhaCungCap, khoa) {
  const tim = dk => { let hit = null; walk(panel, n => { if (!hit && dk(n)) hit = n; }); return hit; };
  const tick = tim(n => n.tagName === 'INPUT' && n.attrs.type === 'checkbox');
  const bat = tim(n => n.tagName === 'BUTTON' && /Bật AI/.test(n.textContent));
  assert.ok(tick && bat, 'không thấy ô tick và nút bật AI');
  tick.checked = true;
  bat.click();
  const chon = tim(n => n.tagName === 'SELECT' && n.options.some(o => o.attrs.value === 'openrouter'));
  if (chon && chon.value !== nhaCungCap) { chon.value = nhaCungCap; (chon.listeners.change || []).forEach(fn => fn({})); }
  const o = tim(n => n.tagName === 'INPUT' && n.attrs.type === 'password');
  const luu = tim(n => n.tagName === 'BUTTON' && /Lưu cài đặt/.test(n.textContent));
  assert.ok(o && luu, 'không thấy ô nhập khóa và nút lưu');
  o.value = khoa;
  luu.click();
}

/** Chạy mã nguồn, mở khung trợ lý; trả về {panel, api}. */
function boot(src, withKey, them) {
  them = them || {};
  const env = makeEnv(withKey, them);
  vm.runInNewContext(src, env.sandbox, { filename: 'legal_ai.js' });
  const button = env.body.children.find(n => n.attrs.id === 'legal-ai-btn');
  const panel = env.body.children.find(n => n.attrs.id === 'legal-ai-panel');
  assert.ok(button && panel, 'không dựng được nút và khung trợ lý');
  button.click(); // mở khung → setOpen(true) → updateKeyUi(false)
  if (withKey) batAiQuaGiaoDien(panel, 'gemini', 'khoa-gia-cho-kiem-thu');
  else if (them.batAi) batAiQuaGiaoDien(panel, them.batAi.nhaCungCap, them.batAi.khoa);
  return { panel, api: env.window.LegalAI, window: env.window };
}

function anDi(node) {
  let n = node;
  while (n) {
    if (n.style && n.style.display === 'none') return true;
    if (n.hasAttribute && (n.hasAttribute('hidden') || n.getAttribute('aria-hidden') === 'true')) return true;
    n = n.parentNode;
  }
  return false;
}

const Y_BAT_BUOC = [
  [/không nhập thông tin dự án/i, 'không nhập thông tin dự án'],
  [/văn bản pháp luật công khai|văn bản công khai/i, 'chỉ hỏi đáp văn bản công khai'],
  [/gửi tới máy chủ AI bên ngoài|gửi ra ngoài|bên ngoài/i, 'câu hỏi được gửi ra máy chủ bên ngoài']
];

/** Bộ kiểm cảnh báo. Trả về danh sách lỗi (rỗng = đạt). */
function kiemCanhBao(src) {
  const loi = [];
  for (const withKey of [false, true]) {
    const trangThai = withKey ? 'đã có key' : 'chưa có key';
    let panel;
    let api;
    try {
      ({ panel, api } = boot(src, withKey));
    } catch (e) {
      loi.push(trangThai + ': không chạy được mã: ' + e.message);
      continue;
    }
    const idx = panel.children.findIndex(c => c.classList.contains('lai-canh-bao'));
    const footerIdx = panel.children.findIndex(c => c.classList.contains('lai-footer'));
    if (idx < 0) { loi.push(trangThai + ': khung không có phần tử .lai-canh-bao'); continue; }
    const w = panel.children[idx];
    const chu = w.textContent;
    Y_BAT_BUOC.forEach(([re, y]) => { if (!re.test(chu)) loi.push(trangThai + ': cảnh báo thiếu ý "' + y + '"'); });
    if (anDi(w)) loi.push(trangThai + ': cảnh báo bị ẩn');
    if (footerIdx >= 0 && idx > footerIdx) loi.push(trangThai + ': cảnh báo đứng sau ô nhập câu hỏi');
    if (!api || api.CANH_BAO_DU_AN !== chu) loi.push(trangThai + ': LegalAI.CANH_BAO_DU_AN không khớp chữ hiển thị');
  }
  return loi;
}

function dotBien(ten, tu, thanh) {
  const nl = SRC.includes('\r\n') ? '\r\n' : '\n';
  const a = tu.replace(/\n/g, nl);
  const b = thanh.replace(/\n/g, nl);
  const n = SRC.split(a).length - 1;
  assert.strictEqual(n, 1, 'đột biến "' + ten + '": mẫu cần thay phải xuất hiện đúng 1 lần, thấy ' + n);
  return SRC.replace(a, b);
}

const DOT_BIEN = [
  ['bỏ phần tử khỏi khung', () => dotBien('bỏ phần tử', '[header, els.warning, els.messages', '[header, els.messages')],
  ['rút chữ "dự án"', () => dotBien('rút chữ', "'⚠ Không nhập thông tin dự án (", "'⚠ Không nhập thông tin (")],
  ['ẩn cảnh báo khi mở khung', () => dotBien('ẩn khi mở', '    els.keybox.style.display = show ? ', "    els.warning.style.display = 'none';\n    els.keybox.style.display = show ? ")],
  ['gắn thuộc tính hidden', () => dotBien('hidden', "role: 'note', text: CANH_BAO_DU_AN", "role: 'note', hidden: 'hidden', text: CANH_BAO_DU_AN")],
  ['đặt cảnh báo sau ô nhập', () => dotBien('sau ô nhập', 'els.keybox, els.footer]', 'els.keybox, els.footer, els.warning]').replace('[header, els.warning, els.messages', '[header, els.messages')]
];

console.log('=== QD-HT-04: cảnh báo không nhập thông tin dự án (legal_ai.js) ===');

runTest('mã hiện tại: cảnh báo đủ ý, luôn hiện, đứng trước ô nhập (chưa có key và đã có key)', () => {
  const loi = kiemCanhBao(SRC);
  assert.deepStrictEqual(loi, [], loi.join('; '));
});

DOT_BIEN.forEach(([ten, tao]) => {
  runTest('đột biến bị bắt: ' + ten, () => {
    const loi = kiemCanhBao(tao());
    assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"');
  });
});

// ── Đ1 (rà soát 08/11/2026): không mô hình miễn phí, không ô nhập tay, dòng giới hạn hiệu lực ──────────
const MO_HINH_MIEN_PHI_DA_LUU = 'meta-llama/llama-3.1-8b-instruct:free';
const CHI_MUC_GIA = { docs: [{ location: 'luat-dau-tu/X.html#X-D1', doc_id: 'X', title: 'Điều 1. Chuyển nhượng dự án đầu tư',
  text: 'Nhà đầu tư có quyền chuyển nhượng dự án đầu tư khi đáp ứng điều kiện.' }] };
const CHAT_CO_NGUON = JSON.stringify([{ role: 'user', text: 'Chuyển nhượng dự án?' },
  { role: 'ai', text: 'Trả lời mẫu.', sources: [{ url: './luat-dau-tu/X.html#X-D1', label: 'Điều 1 · X', title: 'X — Điều 1' }] }]);
const Y_GIOI_HAN = [[/không kiểm tình trạng hiệu lực/i, 'không kiểm tình trạng hiệu lực'], [/nguyên văn/i, 'nguyên văn khi ban hành']];

function timNut(goc, dk) { let hit = null; walk(goc, n => { if (!hit && dk(n)) hit = n; }); return hit; }
function tatCaNut(goc, dk) { const a = []; walk(goc, n => { if (dk(n)) a.push(n); }); return a; }

/** Kiểm phần đồng bộ: danh sách mô hình, hàm chọn mô hình, dòng giới hạn ở câu trả lời đã lưu. Trả về danh sách lỗi. */
function kiemMoHinhVaGioiHan(src) {
  const loi = [];
  let r;
  try {
    r = boot(src, false, { local: { legal_ai_provider: 'openrouter', openrouter_api_key: 'khoa-gia', openrouter_model: MO_HINH_MIEN_PHI_DA_LUU },
      session: { legal_ai_chat: CHAT_CO_NGUON }, batAi: { nhaCungCap: 'openrouter', khoa: 'khoa-gia' } });
  } catch (e) { return ['không chạy được mã: ' + e.message]; }
  const { panel, api } = r;
  const chon = timNut(panel, n => n.tagName === 'SELECT' && n.options.some(o => /gemini-2\.5-flash/.test(o.attrs.value || '')));
  if (!chon) loi.push('không thấy ô chọn mô hình OpenRouter');
  else {
    chon.options.forEach(o => {
      if (/:free\b/i.test(o.attrs.value || '') || /miễn phí/i.test(o.textContent)) loi.push('còn mô hình miễn phí: ' + o.attrs.value);
      if ((o.attrs.value || '') === 'custom' || /nhập tay/i.test(o.textContent)) loi.push('còn lựa chọn nhập tay mô hình');
    });
    if (/:free\b/i.test(String(chon.value))) loi.push('mô hình miễn phí đã lưu vẫn được chọn trên giao diện');
  }
  if (tatCaNut(panel, n => n.tagName === 'INPUT' && /model/i.test(n.attrs.placeholder || '')).length) loi.push('còn ô nhập mã mô hình');
  if (!api || typeof api.chonMoHinhOpenRouter !== 'function') loi.push('thiếu LegalAI.chonMoHinhOpenRouter');
  else {
    const mien = api.chonMoHinhOpenRouter(MO_HINH_MIEN_PHI_DA_LUU);
    if (/:free\b/i.test(mien)) loi.push('chonMoHinhOpenRouter nhận mô hình miễn phí');
    const la = api.chonMoHinhOpenRouter('nha-cung-cap/mo-hinh-la');
    if (!api.OR_MODELS.some(m => m[0] === la)) loi.push('chonMoHinhOpenRouter nhận mô hình ngoài danh sách: ' + la);
    if (api.chonMoHinhOpenRouter('openai/gpt-4o-mini') !== 'openai/gpt-4o-mini') loi.push('chonMoHinhOpenRouter bỏ mô hình hợp lệ');
  }
  const gh = timNut(panel, n => n.classList.contains('lai-gioi-han'));
  if (!gh) loi.push('câu trả lời có nguồn không kèm dòng giới hạn hiệu lực');
  else {
    Y_GIOI_HAN.forEach(([re, y]) => { if (!re.test(gh.textContent)) loi.push('dòng giới hạn thiếu ý "' + y + '"'); });
    if (anDi(gh)) loi.push('dòng giới hạn bị ẩn');
    if (!api || api.GIOI_HAN_HIEU_LUC !== gh.textContent) loi.push('LegalAI.GIOI_HAN_HIEU_LUC không khớp chữ hiển thị');
  }
  return loi;
}

/** Kiểm đường gửi thật (fetch giả): mô hình gửi đi không phải mô hình miễn phí đã lưu; câu trả lời mới có dòng giới hạn. */
async function kiemGuiThat(src) {
  const loi = [];
  const goi = [];
  const fetch = async (url, opt) => {
    goi.push({ url, body: JSON.parse(opt.body) });
    return { ok: true, status: 200, json: async () => ({ choices: [{ message: { content: 'Trả lời từ mô hình giả.' } }] }) };
  };
  let r;
  try {
    r = boot(src, false, { local: { legal_ai_provider: 'openrouter', openrouter_api_key: 'khoa-gia', openrouter_model: MO_HINH_MIEN_PHI_DA_LUU },
      chiMuc: CHI_MUC_GIA, fetch, batAi: { nhaCungCap: 'openrouter', khoa: 'khoa-gia' } });
  } catch (e) { return ['không chạy được mã: ' + e.message]; }
  const { panel } = r;
  const o = timNut(panel, n => n.tagName === 'TEXTAREA');
  const nut = timNut(panel, n => n.tagName === 'BUTTON' && n.classList.contains('lai-send'));
  if (!o || !nut) return ['không thấy ô nhập hoặc nút Gửi'];
  o.value = 'Điều kiện chuyển nhượng dự án đầu tư là gì?';
  nut.click();
  for (let i = 0; i < 50 && !timNut(panel, n => n.classList.contains('lai-gioi-han')); i++) await new Promise(res => setTimeout(res, 5));
  if (goi.length !== 1) loi.push('số lần gọi mô hình: ' + goi.length + ' (đợi 1)');
  else if (/:free\b/i.test(goi[0].body.model || '')) loi.push('đã gửi tới mô hình miễn phí: ' + goi[0].body.model);
  else if (!/hiệu lực/i.test(JSON.stringify(goi[0].body.messages[0]))) loi.push('lời dặn hệ thống không nhắc giới hạn hiệu lực');
  if (!timNut(panel, n => n.classList.contains('lai-gioi-han'))) loi.push('câu trả lời mới không kèm dòng giới hạn hiệu lực');
  return loi;
}

const DOT_BIEN_D1 = [
  ['thêm lại mô hình miễn phí vào danh sách', () => dotBien('thêm free', "['anthropic/claude-3-haiku', 'Claude 3 Haiku']",
    "['anthropic/claude-3-haiku', 'Claude 3 Haiku'],\n    ['qwen/qwen-2-7b-instruct:free', 'Qwen 2 7B (Miễn phí)']")],
  ['hàm chọn mô hình nhận mọi mã đã lưu', () => dotBien('nhận mọi mã', 'return ok ? saved : OR_DEFAULT_MODEL;', 'return saved || OR_DEFAULT_MODEL;')],
  ['bỏ dòng giới hạn khỏi câu trả lời', () => dotBien('bỏ giới hạn', "if (m.role === 'ai' && !m.error && m.sources && m.sources.length) {", 'if (false) {')],
  ['rút chữ dòng giới hạn', () => dotBien('rút chữ giới hạn', "'ℹ Trợ lý không kiểm tình trạng hiệu lực, sửa đổi, bãi bỏ: đoạn trích là nguyên văn khi ban hành. ' +", "'ℹ Thông tin tham khảo. ' +")]
];

async function main() {
  console.log('\n=== Đ1: không mô hình miễn phí, không nhập tay, dòng giới hạn hiệu lực (legal_ai.js) ===');
  runTest('mã hiện tại: danh sách mô hình, hàm chọn mô hình, dòng giới hạn ở câu trả lời đã lưu', () => {
    const loi = kiemMoHinhVaGioiHan(SRC);
    assert.deepStrictEqual(loi, [], loi.join('; '));
  });
  const loiGui = await kiemGuiThat(SRC);
  runTest('mã hiện tại: gửi thật (fetch giả) không dùng mô hình miễn phí đã lưu, câu trả lời mới kèm giới hạn', () => {
    assert.deepStrictEqual(loiGui, [], loiGui.join('; '));
  });
  for (const [ten, tao] of DOT_BIEN_D1) {
    const ma = tao();
    const loi = kiemMoHinhVaGioiHan(ma).concat(await kiemGuiThat(ma));
    runTest('đột biến bị bắt: ' + ten, () => {
      assert.ok(loi.length > 0, 'bộ kiểm không bắt được đột biến "' + ten + '"');
    });
  }
  console.log('\nKết quả: ' + passed + '/' + total + ' đạt');
  if (passed !== total) process.exitCode = 1;
}

main().catch(e => { console.error('FAIL: lỗi không bắt được: ' + (e && e.stack || e)); process.exitCode = 1; });
