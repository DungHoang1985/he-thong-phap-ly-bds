// Chạy ngoại tuyến. Thêm --bo-nhan để cố ý bỏ dòng tình trạng trong bản mã nạp vào bộ nhớ.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const LoiTim = require('../docs/js/loi_tim.js');

let src = fs.readFileSync(require.resolve('../docs/js/legal_ai.js'), 'utf8');
if (process.argv.includes('--bo-nhan')) {
  const dong = /^ + 'Tình trạng tại ' \+ .*$/gm;
  assert.equal(src.match(dong)?.length, 1);
  src = src.replace(dong, '');
}

const ngay = '2026-02-03';
const vanBan = (tu, het) => ({
  ngay_hieu_luc: tu, ngay_het_hieu_luc: het,
  doan: [['', 'chưa hiệu lực'], [tu, 'còn hiệu lực'], ...(het ? [[het, 'hết hiệu lực']] : [])]
});
const bang = {
  van_ban: { A: vanBan('2024-01-01'), B: vanBan(ngay), C: vanBan('2024-05-01', ngay), D: vanBan('2026-02-04') },
  anh_xa_van_ban_sang_nut: {
    'còn hiệu lực': 'nguyên văn', 'chưa hiệu lực': 'văn bản chưa hiệu lực',
    'hết hiệu lực': 'văn bản hết hiệu lực', 'CHƯA ĐỦ CƠ SỞ': 'CHƯA ĐỦ CƠ SỞ'
  },
  nut: {
    'A::D2': { doan: [['', 'nguyên văn', []], [ngay, 'đã sửa đổi', [0]]] },
    'A::D3': { doan: [['', 'đã bãi bỏ', [1]]] },
    'A::D4': { rieng: 'A::D4', doan: [['', 'điều khoản chưa hiệu lực', []]] }
  },
  hieu_luc_rieng: { 'A::D4': { ngay_hieu_luc: '2027-01-01' } },
  hang: [{ hanh_dong: 'sửa đổi', dieu_sua: 'B::D7', ngay_hieu_luc: ngay },
    { hanh_dong: 'bãi bỏ', ngay_hieu_luc: '2025-01-01' }]
};
const maChinh = ['A::D1', 'A::D2', 'A::D3', 'C::D1', 'D::D1', 'X::D1', 'A::D4'];
const docs = maChinh.concat('B::D7').map(ma => ({
  doc_id: ma.split('::')[0], location: 'van-ban.html#' + ma.replace('::', '-'), title: ma, text: 'Nội dung ' + ma
}));

// Chỉ giả lập thứ tự tìm. Tra tình trạng bằng đúng hàm chung của trang, kể cả Điều sửa B::D7.
function tim(cm, b, cau, ngayTra) {
  return { ket_qua: maChinh.map((ma, i) => {
    const tt = LoiTim.tinhTrangNut(b, ma, ngayTra);
    return { ma, neo: ma.replace('::', '-'), diem_tho: 10 - i, tinh_trang_dieu: tt.tinh_trang_nut,
      tinh_trang_van_ban: tt.tinh_trang_van_ban,
      sua_doi: b.hang.map((h, j) => ({ ...h, co_hieu_luc: tt.ap_dung.has(j) })) };
  }) };
}

async function gui(provider) {
  const nut = [];
  const document = {
    readyState: 'complete', body: { appendChild() {} }, getElementById: () => null,
    createElement() {
      const n = { style: {}, classList: { toggle() {}, contains: () => false }, appendChild() {}, focus() {},
        setAttribute(k, v) { if (k === 'class') this.class = v; }, addEventListener(k, fn) { this[k] = fn; } };
      nut.push(n);
      return n;
    }
  };
  const timNut = lop => nut.find(n => (n.class || '').split(' ').includes(lop));
  const window = { LoiTim: { ...LoiTim, tim }, __SEARCH_INDEX__: { docs }, __CHI_MUC_TIM__: {}, __TINH_TRANG__: bang,
    localStorage: { getItem: k => k === 'legal_ai_provider' ? provider : null, removeItem() {}, setItem() {} } };
  let body;
  const fetch = async (_, opt) => {
    body = JSON.parse(opt.body);
    return { ok: true, json: async () => ({ choices: [{ message: { content: 'Mẫu' } }],
      candidates: [{ content: { parts: [{ text: 'Mẫu' }] } }] }) };
  };
  const NgayHoi = class extends Date { constructor() { super(2026, 1, 3); } };
  vm.runInNewContext(src, { window, document, Date: NgayHoi, fetch, AbortController, setTimeout, clearTimeout });
  timNut('lai-bat-tick').checked = true;
  timNut('lai-bat-btn').click();
  timNut('lai-key-input').value = 'gia-lap';
  nut.find(n => n.textContent === 'Lưu cài đặt').click();
  timNut('lai-input').value = 'Hỏi thử về Điều 2';
  await timNut('lai-send').click();
  assert.ok(body, 'chưa gửi yêu cầu tới mô hình giả');
  const canhBao = timNut('lai-gioi-han').textContent;
  return provider === 'gemini'
    ? { canhBao, prompt: body.system_instruction.parts[0].text, text: body.contents.at(-1).parts[0].text }
    : { canhBao, prompt: body.messages[0].content, text: body.messages.at(-1).content };
}

for (const provider of ['gemini', 'openrouter']) {
  test(provider + ' gửi đúng nhãn cho cả tám nguồn tại ngày hỏi', async () => {
    const { text, prompt, canhBao } = await gui(provider);
    const dong = text.split('\n').filter(s => s.startsWith('Tình trạng tại '));
    assert.deepEqual(dong, [
      'còn hiệu lực từ 01/01/2024',
      'đã sửa đổi — theo Điều 7 (B::D7) từ 03/02/2026',
      'còn hiệu lực từ 03/02/2026',
      'đã bãi bỏ — từ 01/01/2025',
      'hết hiệu lực từ 03/02/2026',
      'chưa có hiệu lực (ngày có hiệu lực 04/02/2026)',
      'Chưa đủ cơ sở xác định hiệu lực',
      'điều khoản chưa có hiệu lực (ngày có hiệu lực 01/01/2027)'
    ].map(s => 'Tình trạng tại 03/02/2026: ' + s));
    assert.ok(text.includes('#B-D7\n' + dong[2] + '\nNội dung B::D7'));
    assert.doesNotMatch(prompt, /không kèm tình trạng hiệu lực/);
    assert.match(prompt, /phải nêu ngày tra và nhãn hiệu lực/);
    assert.match(prompt, /Không khẳng định.*bãi bỏ.*hết hiệu lực.*chưa có hiệu lực.*đang áp dụng/);
    assert.match(prompt, /Chưa đủ cơ sở xác định hiệu lực/);
    assert.match(canhBao, /nguyên văn.*nhãn hiệu lực.*03\/02\/2026.*Claude theo Sổ tay.*ngày áp dụng/);
  });
}

test('trước ngày sửa một ngày, chưa gửi Điều sửa và không gắn nhãn đã sửa đổi', () => {
  const window = { LoiTim: { ...LoiTim, tim }, __SEARCH_INDEX__: { docs }, __CHI_MUC_TIM__: {}, __TINH_TRANG__: bang };
  vm.runInNewContext(src, { window });
  const ai = window.LegalAI;
  const text = ai.buildContext(ai.retrieveLoiTim('Điều 2', '2026-02-02', 8), '.');
  assert.match(text, /#A-D2\nTình trạng tại 02\/02\/2026: còn hiệu lực từ 01\/01\/2024/);
  assert.doesNotMatch(text, /B::D7|đã sửa đổi/);
});

test('bãi bỏ một khoản giữ đúng phạm vi, không gắn nhãn bãi bỏ cả Điều', () => {
  const b = { ...bang, nut: { ...bang.nut, 'A::D3': { doan: [['', 'có sửa đổi liên quan', [1]]] } },
    hang: [bang.hang[0], { ...bang.hang[1], nut: 'A::D3::K1' }] };
  const window = { LoiTim: { ...LoiTim, tim }, __SEARCH_INDEX__: { docs }, __CHI_MUC_TIM__: {}, __TINH_TRANG__: b };
  vm.runInNewContext(src, { window });
  const ai = window.LegalAI;
  const text = ai.buildContext(ai.retrieveLoiTim('Điều 3', ngay, 8), '.');
  assert.ok(text.includes('#A-D3\nTình trạng tại 03/02/2026: có sửa đổi liên quan — bãi bỏ A::D3::K1 từ 01/01/2025'));
});
