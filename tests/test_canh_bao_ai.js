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

function makeEnv(withKey) {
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
  if (withKey) localStorage.setItem('gemini_api_key', 'khoa-gia-cho-kiem-thu');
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
  const window = { localStorage, sessionStorage: storage(), location: { href: 'file:///x/index.html', pathname: '/x/index.html' } };
  const sandbox = { window, document, console, setTimeout, clearTimeout, globalThis: {} };
  sandbox.globalThis = sandbox;
  return { sandbox, body, window };
}

/** Chạy mã nguồn, mở khung trợ lý; trả về {panel, api}. */
function boot(src, withKey) {
  const env = makeEnv(withKey);
  vm.runInNewContext(src, env.sandbox, { filename: 'legal_ai.js' });
  const button = env.body.children.find(n => n.attrs.id === 'legal-ai-btn');
  const panel = env.body.children.find(n => n.attrs.id === 'legal-ai-panel');
  assert.ok(button && panel, 'không dựng được nút và khung trợ lý');
  button.click(); // mở khung → setOpen(true) → updateKeyUi(false)
  return { panel, api: env.window.LegalAI };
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

console.log('\nKết quả: ' + passed + '/' + total + ' đạt');
if (passed !== total) process.exitCode = 1;
