/**
 * docs/js/legal_a3.js — phần chạy lúc xem của các ý học từ bộ A3 (L6d phần 2, cổng GĐ2b B7).
 *
 *  - Câu mở 22: mọi phần tử có data-ngay-kiem-tra (khối hiệu lực trang văn bản, danh sách trang chủ, bảng trang
 *    chủ đề) được gắn lời nhắc khi ngày kiểm tra thẻ quá 30 ngày so với ngày MỞ TRANG, hoặc thẻ chưa ghi ngày.
 *    Tính lúc xem vì cổng là trang tĩnh, mở lại nhiều ngày sau khi dựng.
 *  - Ý 1: dòng mốc (data-ngay) được đánh dấu đã qua / hôm nay / sắp tới theo ngày mở trang.
 *  - Cảnh báo sửa đổi (K1, lỗi S1): mỗi lần sửa trong khung cảnh báo (span.sua-doi-ngay[data-ngay-hieu-luc]) được
 *    đánh dấu "đã có hiệu lực" / "CHƯA có hiệu lực" theo ngày MỞ TRANG — trang tĩnh chỉ ghi ngày hiệu lực.
 *  - N1 (K3b): mọi phần tử .tinh-trang-tai-ngay[data-doc-id] (khối hiệu lực trang văn bản, trang chủ, trang chủ đề)
 *    được ghi tình trạng TẠI NGÀY MỞ TRANG, tra từ bảng chung window.__TINH_TRANG__ (docs/js/tinh_trang.js, sinh
 *    bởi scripts/bang_tinh_trang.py). Tệp này chỉ tra đoạn (doanTai), không chứa quy tắc hiệu lực nào.
 *  - Ý 7: nút "In khổ A3" (gắn lớp in-a3 cho body → CSS @page kho-a3, mở mọi khối thu gọn rồi in) và
 *    "Chép liên kết" (chép địa chỉ đầy đủ, kể cả #neo của chỗ đang xem).
 *
 * Hàm thuần (soNgayGiua, loiNhacKiemTra, phanLoaiMoc) xuất qua window.__LEGAL_A3__ và module.exports để kiểm thử
 * (tests/test_trang_a3.py chạy tệp này bằng node trong DOM giả tối thiểu).
 */
(function (root) {
  'use strict';

  var SO_NGAY_NHAC = 30;
  var RE_NGAY = /^(\d{4})-(\d{2})-(\d{2})$/;

  function ngayUtc(iso) {
    var m = RE_NGAY.exec(String(iso || '').trim());
    return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : null;
  }

  function ngayIsoHomNay(d) {
    d = d || new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }

  function ngayVn(iso) {
    var m = RE_NGAY.exec(String(iso || '').trim());
    return m ? m[3] + '/' + (+m[2]) + '/' + m[1] : String(iso || '');
  }

  /** Số ngày từ isoA tới isoB (B − A); null nếu một trong hai không phải ngày. */
  function soNgayGiua(isoA, isoB) {
    var a = ngayUtc(isoA), b = ngayUtc(isoB);
    if (a === null || b === null) return null;
    return Math.round((b - a) / 86400000);
  }

  /** Câu mở 22: lời nhắc khi thẻ quá soNgay ngày chưa kiểm tra (hoặc chưa ghi ngày); không cần nhắc → null. */
  function loiNhacKiemTra(isoKiemTra, isoHomNay, soNgay) {
    soNgay = typeof soNgay === 'number' ? soNgay : SO_NGAY_NHAC;
    if (!String(isoKiemTra || '').trim()) {
      return 'Thẻ chưa ghi ngày kiểm tra tình trạng — kiểm tra lại tình trạng hiệu lực trước khi dùng.';
    }
    var d = soNgayGiua(isoKiemTra, isoHomNay);
    if (d === null) return 'Ngày kiểm tra tình trạng không đọc được — kiểm tra lại tình trạng hiệu lực trước khi dùng.';
    if (d > soNgay) {
      return 'Tình trạng kiểm tra ngày ' + ngayVn(isoKiemTra) + ', đã ' + d + ' ngày (quá ' + soNgay +
             ' ngày) — kiểm tra lại tình trạng hiệu lực trước khi dùng.';
    }
    return null;
  }

  /** Ý 1: 'da-qua' | 'hom-nay' | 'sap-toi' (null nếu ngày không đọc được). */
  function phanLoaiMoc(isoMoc, isoHomNay) {
    var d = soNgayGiua(isoHomNay, isoMoc);
    if (d === null) return null;
    return d < 0 ? 'da-qua' : (d === 0 ? 'hom-nay' : 'sap-toi');
  }

  /** Lần sửa có hiệu lực từ isoNgay: 'chua' khi ngày mở trang còn trước ngày đó, 'da' khi từ ngày đó trở đi. */
  function phanLoaiSuaDoi(isoNgay, isoHomNay) {
    var d = soNgayGiua(isoHomNay, isoNgay);
    if (d === null) return null;
    return d > 0 ? 'chua' : 'da';
  }

  function coHam(o, ten) { return o && typeof o[ten] === 'function'; }

  /** N1: đoạn [từ ngày, ...] áp dụng tại isoNgay — đoạn cuối cùng có từ ngày ≤ isoNgay ('' = từ trước mọi mốc).
   *  So chuỗi YYYY-MM-DD như bang_tinh_trang._doan_tai (Python). Không có đoạn → null. */
  function doanTai(doan, isoNgay) {
    if (!doan || !doan.length) return null;
    var chon = doan[0];
    for (var i = 0; i < doan.length; i++) {
      if (doan[i][0] <= isoNgay) chon = doan[i];
      else break;
    }
    return chon;
  }

  /** N1: tình trạng cấp văn bản tại isoNgay, chỉ đọc bảng: {tinh_trang, lop, nhan}. Văn bản không có trong bảng =
   *  không có thẻ → "CHƯA ĐỦ CƠ SỞ" (như hieu_luc.py). Không có bảng → null. */
  function tinhTrangVanBan(bang, docId, isoNgay) {
    if (!bang || !bang.van_ban || !bang.nhan_van_ban) return null;
    var v = bang.van_ban[docId];
    var d = v ? doanTai(v.doan, isoNgay) : null;
    var tt = d ? d[1] : 'CHƯA ĐỦ CƠ SỞ';
    var nhan = bang.nhan_van_ban[tt] || [ 'chua-du', tt ];
    return { tinh_trang: tt, lop: nhan[0], nhan: nhan[1] };
  }

  /** Ghi tình trạng tại ngày mở trang vào mọi .tinh-trang-tai-ngay[data-doc-id]. Trả số phần tử đã ghi. */
  function apDungTinhTrang(doc, isoHomNay, bang) {
    if (!coHam(doc, 'querySelectorAll') || !bang) return 0;
    var ds = doc.querySelectorAll('.tinh-trang-tai-ngay[data-doc-id]');
    var so = 0;
    for (var i = 0; i < ds.length; i++) {
      var el = ds[i];
      if (!coHam(el, 'getAttribute') || el.getAttribute('data-da-ghi') === '1') continue;
      var kq = tinhTrangVanBan(bang, el.getAttribute('data-doc-id'), isoHomNay);
      if (!kq) continue;
      el.textContent = 'Tại ngày xem (' + ngayVn(isoHomNay) + '): ' + kq.nhan;
      if (el.classList) el.classList.add('tinh-trang-tai-ngay--' + kq.lop);
      if (coHam(el, 'setAttribute')) { el.setAttribute('data-da-ghi', '1'); el.setAttribute('data-tinh-trang', kq.tinh_trang); }
      so++;
    }
    return so;
  }

  /** Đánh dấu từng lần sửa trong khung cảnh báo theo ngày mở trang. Trả số lần sửa đã đánh dấu. */
  function apDungSuaDoi(doc, isoHomNay) {
    if (!coHam(doc, 'querySelectorAll')) return 0;
    var ds = doc.querySelectorAll('.sua-doi-ngay[data-ngay-hieu-luc]');
    var so = 0;
    for (var i = 0; i < ds.length; i++) {
      var el = ds[i];
      if (!coHam(el, 'getAttribute') || el.getAttribute('data-da-danh-dau') === '1') continue;
      var loai = phanLoaiSuaDoi(el.getAttribute('data-ngay-hieu-luc'), isoHomNay);
      if (!loai) continue;
      if (el.classList) el.classList.add('sua-doi-ngay--' + loai);
      var nhan = doc.createElement('span');
      nhan.className = 'sua-doi-nhan sua-doi-nhan--' + loai;
      nhan.textContent = (loai === 'chua' ? ' — CHƯA có hiệu lực' : ' — đã có hiệu lực') +
                         ' vào hôm nay (' + ngayVn(isoHomNay) + ')';
      el.appendChild(nhan);
      if (coHam(el, 'setAttribute')) el.setAttribute('data-da-danh-dau', '1');
      so++;
    }
    return so;
  }

  /** Gắn lời nhắc vào mọi phần tử [data-ngay-kiem-tra]. Trả số lời nhắc đã gắn. */
  function apDungNhac(doc, isoHomNay) {
    if (!coHam(doc, 'querySelectorAll')) return 0;
    var ds = doc.querySelectorAll('[data-ngay-kiem-tra]');
    var so = 0;
    for (var i = 0; i < ds.length; i++) {
      var el = ds[i];
      if (!coHam(el, 'getAttribute') || el.getAttribute('data-da-nhac') === '1') continue;
      var loi = loiNhacKiemTra(el.getAttribute('data-ngay-kiem-tra'), isoHomNay);
      if (!loi) continue;
      var khoi = !!(el.classList && coHam(el.classList, 'contains') && el.classList.contains('hieu-luc'));
      var nhac = doc.createElement(khoi ? 'p' : 'span');
      nhac.className = 'nhac-kiem-tra';
      nhac.setAttribute('role', 'note');
      nhac.textContent = (khoi ? '' : ' ') + '⏰ ' + loi;
      if (coHam(el, 'setAttribute')) el.setAttribute('data-da-nhac', '1');
      if (khoi) el.appendChild(nhac);
      else if (el.parentNode && coHam(el.parentNode, 'insertBefore')) el.parentNode.insertBefore(nhac, el.nextSibling || null);
      else el.appendChild(nhac);
      so++;
    }
    return so;
  }

  /** Đánh dấu dòng mốc và ô ma trận theo ngày mở trang. */
  function apDungMoc(doc, isoHomNay) {
    if (!coHam(doc, 'querySelectorAll')) return 0;
    var ds = doc.querySelectorAll('tr.moc[data-ngay], a.o-moc[data-ngay]');
    for (var i = 0; i < ds.length; i++) {
      var lop = phanLoaiMoc(ds[i].getAttribute('data-ngay'), isoHomNay);
      if (lop && ds[i].classList) ds[i].classList.add('moc--' + lop);
    }
    var nhan = coHam(doc, 'getElementById') ? doc.getElementById('lich-hom-nay') : null;
    if (nhan) {
      nhan.textContent = 'Hôm nay ' + ngayVn(isoHomNay) + ': mốc đã qua hiện chữ nhạt, mốc sắp tới tô đậm.';
    }
    return ds.length;
  }

  function moCacKhoiThuGon(doc) {
    var da = [];
    if (!coHam(doc, 'querySelectorAll')) return da;
    var ds = doc.querySelectorAll('details:not([open])');
    for (var i = 0; i < ds.length; i++) {
      ds[i].setAttribute('open', '');
      da.push(ds[i]);
    }
    return da;
  }

  function inKhoA3(doc, win) {
    var body = doc.body;
    var daMo = moCacKhoiThuGon(doc);
    if (body && body.classList) body.classList.add('in-a3');
    var xong = function () {
      if (body && body.classList) body.classList.remove('in-a3');
      for (var i = 0; i < daMo.length; i++) daMo[i].removeAttribute('open');
      if (coHam(win, 'removeEventListener')) win.removeEventListener('afterprint', xong);
    };
    if (coHam(win, 'addEventListener')) win.addEventListener('afterprint', xong);
    if (coHam(win, 'print')) win.print();
    return xong;
  }

  function chepLienKet(win, nut) {
    var dia = win && win.location ? String(win.location.href) : '';
    var bao = function (chu) { if (nut) { nut.textContent = chu; } };
    var nav = win && win.navigator;
    if (nav && nav.clipboard && coHam(nav.clipboard, 'writeText')) {
      return nav.clipboard.writeText(dia).then(function () { bao('Đã chép liên kết'); },
        function () { if (coHam(win, 'prompt')) win.prompt('Chép liên kết:', dia); });
    }
    if (coHam(win, 'prompt')) win.prompt('Chép liên kết:', dia);
    return null;
  }

  function ganNut(doc, win) {
    if (!coHam(doc, 'querySelectorAll')) return 0;
    var so = 0;
    var inA3 = doc.querySelectorAll('.nut-in-a3');
    for (var i = 0; i < inA3.length; i++) {
      inA3[i].addEventListener('click', function () { inKhoA3(doc, win); });
      so++;
    }
    var chep = doc.querySelectorAll('.nut-chep-lien-ket');
    for (var j = 0; j < chep.length; j++) {
      (function (nut) { nut.addEventListener('click', function () { chepLienKet(win, nut); }); })(chep[j]);
      so++;
    }
    // In bằng Ctrl+P cũng mở các khối thu gọn ("Được dẫn chiếu từ") để bản in đủ nội dung
    if (coHam(win, 'addEventListener')) {
      var daMo = [];
      win.addEventListener('beforeprint', function () { daMo = moCacKhoiThuGon(doc); });
      win.addEventListener('afterprint', function () {
        for (var k = 0; k < daMo.length; k++) daMo[k].removeAttribute('open');
        daMo = [];
      });
    }
    return so;
  }

  function khoiDong(doc, win, isoHomNay) {
    isoHomNay = isoHomNay || ngayIsoHomNay();
    return { nhac: apDungNhac(doc, isoHomNay), moc: apDungMoc(doc, isoHomNay),
             sua_doi: apDungSuaDoi(doc, isoHomNay), nut: ganNut(doc, win),
             tinh_trang: apDungTinhTrang(doc, isoHomNay, win && win.__TINH_TRANG__) };
  }

  var api = {
    SO_NGAY_NHAC: SO_NGAY_NHAC, soNgayGiua: soNgayGiua, loiNhacKiemTra: loiNhacKiemTra, phanLoaiMoc: phanLoaiMoc,
    ngayVn: ngayVn, ngayIsoHomNay: ngayIsoHomNay, apDungNhac: apDungNhac, apDungMoc: apDungMoc, inKhoA3: inKhoA3,
    chepLienKet: chepLienKet, ganNut: ganNut, khoiDong: khoiDong, phanLoaiSuaDoi: phanLoaiSuaDoi,
    apDungSuaDoi: apDungSuaDoi, doanTai: doanTai, tinhTrangVanBan: tinhTrangVanBan, apDungTinhTrang: apDungTinhTrang
  };
  if (root) root.__LEGAL_A3__ = api;
  if (typeof module === 'object' && module && module.exports) module.exports = api;

  var doc = root && root.document;
  if (doc && coHam(doc, 'addEventListener') && coHam(doc, 'querySelectorAll')) {
    if (doc.readyState === 'loading') {
      doc.addEventListener('DOMContentLoaded', function () { khoiDong(doc, root); });
    } else {
      khoiDong(doc, root);
    }
  }
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
