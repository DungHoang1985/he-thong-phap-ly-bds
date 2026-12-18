/**
 * docs/js/tim_dieu_web.js — ô «Tìm Điều theo câu hỏi» (N2, K3b 13/11/2026; anh Dũng chọn 13/11/2026 «Đổi thành
 * Tìm Điều, AI tắt sẵn»): KHÔNG gọi AI, không gọi mạng. Câu hỏi → danh sách Điều (lõi chung docs/js/loi_tim.js, cùng
 * kết quả với scripts/tim_dieu.py), mỗi Điều kèm tình trạng hiệu lực TẠI NGÀY TRA (bảng chung docs/js/tinh_trang.js)
 * và liên kết tới đúng chỗ trên trang; phần mở rộng (sửa đổi, dẫn chiếu) và cảnh báo «chưa đủ cơ sở».
 * Chỉ mục (docs/js/chi_muc_tim.js) nạp khi mở ô lần đầu, bằng thẻ <script> (chạy được dưới file://, không fetch).
 * Gọi AI vẫn là tùy chọn riêng, tắt sẵn (trợ lý AI riêng, S8).
 */
(function (root) {
  'use strict';

  var TEP_CHI_MUC = 'js/chi_muc_tim.js';
  var CHUA_DU = 'CHƯA ĐỦ CƠ SỞ';
  var dangNap = null;

  function ngayIsoHomNay(d) {
    d = d || new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }

  function ngayVn(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
    return m ? m[3] + '/' + (+m[2]) + '/' + m[1] : String(iso || '');
  }

  function goc(doc) {
    try {
      var el = doc.getElementById('__config');
      if (el) {
        var b = JSON.parse(el.textContent).base;
        if (typeof b === 'string') return b === '' ? '.' : b;
      }
    } catch (e) { /* tiếp */ }
    return /\/luat-dau-tu\//.test(String((root.location || {}).pathname || '')) ? '..' : '.';
  }

  /** Nạp chỉ mục một lần bằng thẻ <script>; trả Promise. Đã có sẵn thì xong ngay (không đụng tới document.head). */
  function napChiMuc(doc) {
    if (root.__CHI_MUC_TIM__) return Promise.resolve(root.__CHI_MUC_TIM__);
    if (dangNap) return dangNap;
    dangNap = new Promise(function (xong, loi) {
      var s = doc.createElement('script');
      s.src = goc(doc) + '/' + TEP_CHI_MUC;
      s.onload = function () {
        if (root.__CHI_MUC_TIM__) xong(root.__CHI_MUC_TIM__);
        else { dangNap = null; loi(new Error('chỉ mục rỗng')); }
      };
      s.onerror = function () { dangNap = null; loi(new Error('không nạp được ' + TEP_CHI_MUC)); };
      (doc.head || doc.body || doc.documentElement).appendChild(s);
    });
    return dangNap;
  }

  function el(doc, tag, thuoc, con) {
    var e = doc.createElement(tag);
    Object.keys(thuoc || {}).forEach(function (k) {
      if (k === 'text') e.textContent = thuoc[k];
      else if (k === 'class') e.className = thuoc[k];
      else e.setAttribute(k, thuoc[k]);
    });
    (con || []).forEach(function (c) { if (c) e.appendChild(c); });
    return e;
  }

  function nhanTinhTrang(bang, loai, tt) {
    if (!bang) return tt;
    if (loai === 'van_ban') return (bang.nhan_van_ban[tt] || [ '', tt ])[1];
    return bang.nhan_nut[tt] || tt;
  }

  /** Vẽ kết quả (thuần: chỉ dùng doc.createElement) — để kiểm thử bằng DOM giả. */
  function veKetQua(doc, kq, bang, base) {
    var hop = el(doc, 'div', { class: 'td-ket-qua' });
    hop.appendChild(el(doc, 'p', { class: 'td-tom-tat',
      text: kq.ket_qua.length + ' kết quả — tình trạng tại ngày ' + ngayVn(kq.ngay_tra) + '. Công cụ chỉ tìm theo chữ, ' +
            'không kết luận: đọc nguyên văn trước khi dùng.' }));
    kq.canh_bao.forEach(function (c) { hop.appendChild(el(doc, 'p', { class: 'td-canh-bao', role: 'note', text: '⚠ ' + c })); });
    var ds = el(doc, 'ol', { class: 'td-danh-sach' });
    kq.ket_qua.forEach(function (r) {
      var li = el(doc, 'li', { class: 'td-dieu', 'data-ma': r.ma });
      var href = r.trang ? base + '/' + r.trang + '#' + r.neo : null;
      li.appendChild(href ? el(doc, 'a', { class: 'td-lien-ket', href: href, text: r.tieu_de, title: r.ma })
                          : el(doc, 'span', { text: r.tieu_de }));
      li.appendChild(el(doc, 'span', { class: 'td-van-ban', text: ' — ' + r.van_ban }));
      var tt = r.tinh_trang_dieu === CHUA_DU || r.tinh_trang_van_ban === CHUA_DU ? ' td-tt--chua-du' : '';
      var loai = r.ma.indexOf('::PA-') !== -1 ? 'Đoạn' : 'Điều';
      li.appendChild(el(doc, 'div', { class: 'td-tinh-trang' + tt,
        text: 'Tại ' + ngayVn(kq.ngay_tra) + ': văn bản ' + nhanTinhTrang(bang, 'van_ban', r.tinh_trang_van_ban) +
              '; ' + loai + ': ' + nhanTinhTrang(bang, 'nut', r.tinh_trang_dieu) }));
      r.nut_chi_dinh.forEach(function (n) {
        li.appendChild(el(doc, 'div', { class: 'td-chi-dinh',
          text: 'Nút nêu trong câu hỏi ' + n.nut + ': ' + nhanTinhTrang(bang, 'nut', n.tinh_trang_nut) }));
      });
      r.sua_doi.forEach(function (s) {
        li.appendChild(el(doc, 'div', { class: 'td-sua-doi' + (s.co_hieu_luc ? '' : ' td-sua-doi--chua'),
          text: '✎ ' + s.hanh_dong + ' ' + s.nut + (s.nut_moi ? ' bởi ' + s.nut_moi : '') + ' từ ' + ngayVn(s.ngay_hieu_luc) +
                (s.co_hieu_luc ? ' — đã có hiệu lực tại ngày tra' : ' — CHƯA có hiệu lực tại ngày tra') }));
      });
      if (r.dan_chieu_di.length || r.duoc_dan_chieu_tu.length) {
        li.appendChild(el(doc, 'div', { class: 'td-dan-chieu',
          text: (r.dan_chieu_di.length ? 'Dẫn chiếu tới: ' + r.dan_chieu_di.map(function (x) { return x.ma; }).join('; ') : '') +
                (r.dan_chieu_di.length && r.duoc_dan_chieu_tu.length ? ' · ' : '') +
                (r.duoc_dan_chieu_tu.length ? 'Được dẫn chiếu riêng từ: ' +
                  r.duoc_dan_chieu_tu.map(function (x) { return x.ma; }).join('; ') : '') }));
      }
      ds.appendChild(li);
    });
    hop.appendChild(ds);
    return hop;
  }

  var els = {};

  function chay(doc) {
    var cau = els.cau.value.trim();
    if (!cau) return Promise.resolve(null);
    var ngay = els.ngay.value || ngayIsoHomNay();
    els.ket.textContent = 'Đang nạp chỉ mục và tìm…';
    return napChiMuc(doc).then(function (cm) {
      var kq = root.LoiTim.tim(cm, root.__TINH_TRANG__, cau, ngay);
      els.ket.textContent = '';
      els.ket.appendChild(veKetQua(doc, kq, root.__TINH_TRANG__, goc(doc)));
      return kq;
    }, function (e) {
      els.ket.textContent = 'Không nạp được chỉ mục tìm (' + e.message + '). Dựng lại cổng tra cứu.';
      return null;
    });
  }

  function dung(doc) {
    if (doc.getElementById('tim-dieu-btn')) return;
    els.btn = el(doc, 'button', { id: 'tim-dieu-btn', type: 'button', 'aria-label': 'Tìm Điều theo câu hỏi',
                                  title: 'Tìm Điều theo câu hỏi (không gọi AI)', text: '⚖' });
    els.cau = el(doc, 'textarea', { class: 'td-cau', rows: '3', 'aria-label': 'Câu hỏi',
                                    placeholder: 'Gõ câu hỏi (tiếng Việt có dấu), ví dụ: Thu hồi đất để thực hiện dự án đầu tư thì ai quyết định?' });
    els.ngay = el(doc, 'input', { class: 'td-ngay', type: 'date', 'aria-label': 'Ngày tra' });
    els.ngay.value = ngayIsoHomNay();
    els.nut = el(doc, 'button', { class: 'td-nut-tim', type: 'button', text: 'Tìm Điều' });
    els.ket = el(doc, 'div', { class: 'td-ket', 'aria-live': 'polite' });
    var dong = el(doc, 'button', { class: 'td-dong', type: 'button', 'aria-label': 'Đóng', text: '✕' });
    els.panel = el(doc, 'div', { id: 'tim-dieu-panel', role: 'dialog', 'aria-label': 'Tìm Điều theo câu hỏi' }, [
      el(doc, 'div', { class: 'td-dau' }, [el(doc, 'span', { class: 'td-tieu-de', text: '⚖ Tìm Điều theo câu hỏi' }), dong]),
      el(doc, 'p', { class: 'td-ghi-chu', text: 'Không gọi AI, không gửi câu hỏi đi đâu: tìm trong kho ngữ liệu trên máy, ' +
                     'ghi tình trạng hiệu lực tại ngày tra. Kết quả để đọc nguyên văn, không phải kết luận pháp lý.' }),
      el(doc, 'div', { class: 'td-form' }, [els.cau, el(doc, 'label', { class: 'td-nhan-ngay', text: 'Ngày tra ' }, [els.ngay]),
                                             els.nut]),
      els.ket
    ]);
    els.btn.addEventListener('click', function () {
      var mo = !els.panel.classList.contains('open');
      els.panel.classList.toggle('open', mo);
      if (mo) { els.cau.focus(); napChiMuc(doc).catch(function () { /* báo khi tìm */ }); }
    });
    dong.addEventListener('click', function () { els.panel.classList.remove('open'); });
    els.nut.addEventListener('click', function () { chay(doc); });
    els.cau.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); chay(doc); }
    });
    doc.body.appendChild(els.btn);
    doc.body.appendChild(els.panel);
  }

  var api = { napChiMuc: napChiMuc, veKetQua: veKetQua, chay: chay, ngayVn: ngayVn };
  if (root) root.TimDieuWeb = api;
  if (typeof module === 'object' && module && module.exports) module.exports = api;

  var doc = root && root.document;
  if (doc && typeof doc.addEventListener === 'function' && typeof doc.getElementById === 'function') {
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', function () { dung(doc); });
    else dung(doc);
  }
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
