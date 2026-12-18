/**
 * docs/js/loi_tim.js — lõi «Tìm Điều theo câu hỏi» trên web (N2, K3b 13/11/2026; rà soát kiến trúc 12/11/2026 mục 3.2).
 *
 * MỘT lõi tìm: chỉ mục do scripts/tim_dieu.py xuất thẳng từ trạng thái KhoTim (xuat_chi_muc → docs/js/chi_muc_tim.js,
 * window.__CHI_MUC_TIM__) — từ của từng Điều, tiêu đề, bảng IDF tính sẵn theo số đơn vị chứa từ (JS không gọi Math.log
 * nên điểm trùng từng bit với Python), từ để hỏi, bảng dấu cũ, tên văn bản, từ thông dụng, Điều hiệu lực thi hành,
 * phần mở rộng (dẫn chiếu, sửa đổi, văn bản bị sửa). Tệp này CHỈ chấm điểm và chọn, theo đúng thứ tự phép tính của
 * KhoTim.tim (tim_dieu.py); tình trạng tại ngày đọc bảng chung window.__TINH_TRANG__ (scripts/bang_tinh_trang.py, N1).
 * Không gọi mạng, không gọi AI. Kiểm thử ngang hàng: tests/test_loi_tim.py (62 câu của 5 bộ + đầu vào sinh tự động +
 * đột biến) đòi kết quả giống hệt tim_dieu.py.
 */
(function (root) {
  'use strict';

  var RE_TU = /[\p{L}\p{N}_]+/gu;  // \w của Python (Unicode): chữ, số, gạch dưới

  function taoReDauCu(dauCu) {
    var k = Object.keys(dauCu).map(function (x) { return x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); });
    return new RegExp('(' + k.join('|') + ')(?![\\p{L}\\p{N}_])', 'gu');
  }

  function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  /** Làm tròn 2 chữ số như round(x, 2) của Python (giá trị nhị phân đúng, hòa thì chẵn). */
  function lamTron2(x) {
    if (x === null || x === undefined) return null;
    var s = x.toFixed(2);
    // hòa đúng (x = m/8, m lẻ → chữ số thứ ba là 5 và x biểu diễn chính xác): toFixed lấy số lớn hơn, Python lấy chẵn
    if (Number.isInteger(x * 8) && !Number.isInteger(x * 4)) {
      var duoi = Math.floor(x * 100), tren = duoi + 1;
      var chon = (duoi % 2 === 0) ? duoi : tren;
      return chon / 100;
    }
    return Number(s);
  }

  // ------------------------------------------------------------------ nạp chỉ mục

  function giaiMa(s) { return s ? s.split(' ').map(function (x) { return parseInt(x, 36); }) : []; }

  /** Chuẩn bị chỉ mục (một lần): giải mã dãy mã từ, bảng tra. */
  function chuanBi(cm) {
    if (cm.__da_chuan_bi) return cm;
    cm.reDauCu = taoReDauCu(cm.dau_cu);
    cm.tuDung = new Set(cm.tu_dung);
    cm.maTu = new Map();
    cm.tu_dien.forEach(function (t, i) { cm.maTu.set(t, i); });
    cm.dv = cm.don_vi.map(function (d, i) {
      var tu = giaiMa(d[2]), td = giaiMa(d[3]);
      var tdSet = new Set();
      for (var j = 0; j < td.length; j++) {
        tdSet.add(cm.tu_dien[td[j]]);
        if (j + 1 < td.length) tdSet.add(cm.tu_dien[td[j]] + ' ' + cm.tu_dien[td[j + 1]]);
      }
      return { ma: d[0], tieu_de: d[1], tu: tu, td: tdSet, i: i };
    });
    cm.chiSo = new Map();
    cm.dv.forEach(function (d, i) { cm.chiSo.set(d.ma, i); });
    cm.vb = new Map();
    cm.van_ban.forEach(function (v) { cm.vb.set(v.doc_id, v); });
    // đơn vị của văn bản có ngày hết hiệu lực trong thẻ: chấm điểm nhưng không tính vào số đơn vị chứa từ (IDF)
    var boTk = new Set(cm.bo_thong_ke || []);
    cm.ngoaiTk = new Uint8Array(cm.dv.length);
    cm.dv.forEach(function (d, i) { if (boTk.has(d.ma.split('::')[0])) cm.ngoaiTk[i] = 1; });
    // Python xuất Điều, Phụ lục trước, các đoạn sau. Hai nhóm dùng chung từ điển, thống kê BM25 riêng.
    function nhom(tu, den, tk) {
      return { dv: cm.dv.slice(tu, den), ngoaiTk: cm.ngoaiTk.subarray(tu, den),
               idf: tk.idf, dai_tb: tk.dai_tb, maTu: cm.maTu, hang_so: cm.hang_so };
    }
    var moc = cm.doan ? cm.doan.bat_dau : cm.dv.length;
    cm.nhom = [nhom(0, moc, cm)];
    if (moc < cm.dv.length) cm.nhom.push(nhom(moc, cm.dv.length, cm.doan));
    cm.nutDieu = new Set(cm.nut_dieu);
    cm.coTuDon = new Uint8Array(cm.tu_dien.length);  // từ có trong chữ của ít nhất một đơn vị (KhoTim.chi_muc.co_tu)
    cm.dv.forEach(function (d) { for (var j = 0; j < d.tu.length; j++) cm.coTuDon[d.tu[j]] = 1; });
    cm.__da_chuan_bi = true;
    return cm;
  }

  // ------------------------------------------------------------------ chữ (tim_dieu.chuan, tach_tu, cap_tu)

  function chuan(cm, s) {
    s = String(s || '').normalize('NFC').toLowerCase();
    return s.replace(cm.reDauCu, function (m, g) { return cm.dau_cu[g]; });
  }

  function tachTu(cm, s) { return chuan(cm, s).match(RE_TU) || []; }

  function tuCauHoi(cm, tu) {
    var don = tu.filter(function (t) { return !cm.tuDung.has(t); });
    var cap = [];
    for (var i = 0; i + 1 < tu.length; i++) {
      if (!cm.tuDung.has(tu[i]) && !cm.tuDung.has(tu[i + 1])) cap.push(tu[i] + ' ' + tu[i + 1]);
    }
    return Array.from(new Set(don.concat(cap)));
  }

  // ------------------------------------------------------------------ BM25 (tim_dieu.ChiMuc.cham)

  function cham(cm, tuTim) {
    var hs = cm.hang_so;
    // tf của từng từ / cặp từ trong câu ở từng đơn vị: một lượt qua dãy mã từ
    var don = new Map(), cap = new Map();
    tuTim.forEach(function (t, k) {
      var p = t.split(' ');
      if (p.length === 1) { if (cm.maTu.has(t)) don.set(cm.maTu.get(t), k); }
      else if (p.length === 2 && cm.maTu.has(p[0]) && cm.maTu.has(p[1])) {
        cap.set(cm.maTu.get(p[0]) * 1048576 + cm.maTu.get(p[1]), k);
      }
    });
    var dang = tuTim.map(function () { return []; });  // [[i, n]] theo thứ tự đơn vị tăng dần
    for (var i = 0; i < cm.dv.length; i++) {
      var tu = cm.dv[i].tu, dem = new Map();
      for (var j = 0; j < tu.length; j++) {
        if (don.has(tu[j])) { var a = don.get(tu[j]); dem.set(a, (dem.get(a) || 0) + 1); }
        if (j + 1 < tu.length) {
          var kc = tu[j] * 1048576 + tu[j + 1];
          if (cap.has(kc)) { var b = cap.get(kc); dem.set(b, (dem.get(b) || 0) + 1); }
        }
      }
      dem.forEach(function (n, k) { dang[k].push([i, n]); });
    }
    var diem = new Map();
    for (var k = 0; k < tuTim.length; k++) {
      var df = 0;
      for (var z = 0; z < dang[k].length; z++) if (!cm.ngoaiTk[dang[k][z][0]]) df++;
      var w = cm.idf[df];
      for (var x = 0; x < dang[k].length; x++) {
        var ii = dang[k][x][0], n = dang[k][x][1];
        var dai = cm.dv[ii].tu.length;
        diem.set(ii, (diem.get(ii) || 0) + w * n * (hs.K1 + 1) / (n + hs.K1 * (1 - hs.B + hs.B * dai / cm.dai_tb)));
      }
      for (var y = 0; y < cm.dv.length; y++) {
        if (cm.dv[y].td.has(tuTim[k])) diem.set(y, (diem.get(y) || 0) + hs.HE_SO_TIEU_DE * w);
      }
    }
    var ra = new Map();
    diem.forEach(function (d, i2) { if (d > 0) ra.set(cm.dv[i2].ma, d); });
    return ra;
  }

  // ------------------------------------------------------------------ tên văn bản (KhoTim.nhan_van_ban)

  /** tim_dieu.la_so_hieu: mục nhận tên là số hiệu («143/2025», bí danh «143 2025 qh15») (câu 57, kiểm toán 16b). */
  function laSoHieu(chu) { return chu.indexOf('/') !== -1 || /^\p{Nd}{1,4} \p{Nd}{4}(?: |$)/u.test(chu); }

  /** KhoTim._co_so_hieu_du: số hiệu đầy đủ có trong danh mục (so cả ký hiệu; bỏ số 0 đầu, chữ thường, «đ» = «d»). */
  function khoaSoHieu(cm, x) {
    return chuan(cm, x).replace(/ð/g, 'đ').trim().replace(/^0+(?=\d)/, '').replace(/đ/g, 'd');
  }
  function coSoHieuDu(cm, soDu) {
    var k = khoaSoHieu(cm, soDu);
    return cm.van_ban.some(function (v) { return khoaSoHieu(cm, v.so_bo_0) === k; });
  }

  /** KhoTim._nhan_van_ban: thêm soNgoai (số hiệu nêu trong câu mà không có trong danh mục) và chan (vị trí các lần
   *  nêu đó, chặn «Điều N» ghép sang văn bản nêu sau) — câu 57. */
  function nhanVanBan(cm, cau) {
    var tu = tachTu(cm, cau);
    var s = ' ' + tu.join(' ') + ' ';
    var dung = new Array(s.length).fill(false);
    var c3 = chuan(cm, cau), dauTu = new Map(), pTu = 1, iTu = 0, mt;
    var reTu = new RegExp(RE_TU.source, 'gu');
    while ((mt = reTu.exec(c3)) !== null) { dauTu.set(mt.index, pTu); pTu += tu[iTu].length + 1; iTu++; }
    var soDu = new Map();  // vị trí trong s → [«N/YYYY», có trong danh mục cả ký hiệu không]
    var reDu = /(?<![\p{L}\p{N}_\/])(\p{Nd}{1,4})\/(\p{Nd}{4})\/(\p{L}[^\s,;:()“”"]*)/gu, m3;
    while ((m3 = reDu.exec(c3)) !== null) {
      if (dauTu.has(m3.index)) {
        var kyHieu = m3[3].replace(/\.+$/, '');
        soDu.set(dauTu.get(m3.index), [String(parseInt(m3[1], 10)) + '/' + m3[2],
          coSoHieuDu(cm, m3[1] + '/' + m3[2] + '/' + kyHieu)]);
      }
    }
    var ra = [];
    function trong(a, b) { for (var i = a; i < b; i++) if (dung[i]) return true; return false; }
    function danh(a, b) { for (var i = a; i < b; i++) dung[i] = true; }
    cm.ten.forEach(function (kv) {
      var k = kv[0], ids = kv[1], kim = ' ' + k + ' ', from = 0, at;
      while ((at = s.indexOf(kim, from)) !== -1) {  // re.finditer: không chồng nhau, tiếp sau chỗ khớp
        var a = at + 1, b = at + kim.length - 1;
        from = at + kim.length;
        if (trong(a, b)) continue;
        danh(a, b);
        ra.push({ ids: ids.slice().sort(), vi_tri: a, chu: k });
      }
    });
    var ngoai = [];  // mọi lần nêu số hiệu ngoài danh mục: [«N/YYYY», vị trí trong s]
    var re = /(?<= )(\p{Nd}{1,4}) (\p{Nd}{4})(?= )/gu, m;
    while ((m = re.exec(s)) !== null) {
      var a2 = m.index, b2 = m.index + m[0].length;
      var so = String(parseInt(m[1], 10)) + '/' + m[2] + '/';
      var ids2 = cm.van_ban.filter(function (v) { return v.so_bo_0.indexOf(so) === 0; })
        .map(function (v) { return v.doc_id; }).sort();
      if (soDu.has(a2) && !soDu.get(a2)[1]) ids2 = [];  // số hiệu đầy đủ sai ký hiệu: không nhận theo số/năm
      if (ids2.length && !trong(a2, b2)) {
        danh(a2, b2);
        ra.push({ ids: ids2, vi_tri: a2, chu: m[0].replace(' ', '/') });
      } else if (!ids2.length && !trong(a2, b2)) {
        ngoai.push([so.slice(0, -1), a2]);
      }
    }
    // Tên chung nhiều bản đi liền số hiệu («… 143/2025», «… số 143/2025») → tên chỉ còn bản có số hiệu đó
    // (như tim_dieu.py, N3 kiểm toán 13); số hiệu của văn bản khác thì giữ nguyên cả hai.
    // Số hiệu nhận qua bí danh không có «/» cũng là số hiệu; tên đi liền số hiệu ngoài danh mục thì bỏ tên (câu 57).
    var soNgoai = new Set(), chan = new Set();
    ngoai.forEach(function (x) { if (soDu.has(x[1]) && !soDu.get(x[1])[1]) { soNgoai.add(x[0]); chan.add(x[1]); } });
    ra.forEach(function (r) {
      if (laSoHieu(r.chu)) return;
      var sau = r.vi_tri + r.chu.length + 1;
      if (s.slice(sau - 1, sau) !== ' ') return;
      ngoai.forEach(function (x) {
        var vt = x[1];
        if ((vt === sau || vt === sau + 'số '.length) && ['', 'số '].indexOf(s.slice(sau, vt)) !== -1) {
          soNgoai.add(x[0]);
          chan.add(vt);
          r.ids = [];
        }
      });
      if (r.ids.length < 2) return;
      ra.forEach(function (r2) {
        if (laSoHieu(r2.chu) && (r2.vi_tri === sau || r2.vi_tri === sau + 'số '.length) &&
            ['', 'số '].indexOf(s.slice(sau, r2.vi_tri)) !== -1) {
          var chung = r.ids.filter(function (i) { return r2.ids.indexOf(i) !== -1; });
          if (chung.length) { r.ids = chung; }
        }
      });
    });
    var nhan = [];
    ra.forEach(function (r) {
      if (!r.ids.length) return;
      var trongKho = r.ids.filter(function (i) { return cm.vb.get(i) && cm.vb.get(i).trong_kho; });
      (trongKho.length ? trongKho : r.ids).forEach(function (did) {
        var x = nhan.find(function (y) { return y.doc_id === did; });
        if (!x) {
          var v = cm.vb.get(did) || {};
          x = { doc_id: did, trong_kho: !!v.trong_kho, vi_tri: r.vi_tri, chu: r.chu, nhan: v.nhan || did, lan_nhac: [] };
          nhan.push(x);
        } else if (x.vi_tri === null) {
          x.vi_tri = r.vi_tri;
        }
        // Mọi lần nêu giữ nhóm bản ở đúng chỗ đó — vanBanUuTien (như tim_dieu.py, kiểm toán 16).
        x.lan_nhac.push(trongKho.length ? trongKho : r.ids);
      });
    });
    var conLai = '';
    for (var i = 0; i < s.length; i++) conLai += dung[i] ? ' ' : s[i];
    var soNgoaiDs = Array.from(soNgoai).sort(function (a, b) {
      var pa = a.split('/').map(Number), pb = b.split('/').map(Number);
      return pa[1] - pb[1] || pa[0] - pb[0];
    });
    return { nhan: nhan, conLai: conLai, soNgoai: soNgoaiDs,
             chan: Array.from(chan).sort(function (a, b) { return a - b; }) };
  }

  function nhanVb(cm, did) { var v = cm.vb.get(did); return v ? v.nhan : did; }

  // ------------------------------------------------------------------ "Điều N" (KhoTim._dieu_chi_dinh)

  function donViCua(cm, ma) {
    // Mã chỉ định có dạng <doc>::D<n>[::K<k>[::P-<x>]] (đã kiểm có trong kho): đơn vị là <doc>::D<n> (xuất chỉ mục
    // đòi mọi nút dạng này có đơn vị đúng như vậy — tim_dieu.xuat_chi_muc).
    var p = ma.split('::');
    return p[0] + '::' + p[1];
  }

  /** KhoTim._chon_cung_ten → {ids, canhBao}: đúng một bản có hiệu lực tại ngày tra → bản đó; nhiều bản → bản có ngày
   *  hiệu lực muộn nhất (bằng nhau: mã lớn hơn) kèm cảnh báo nêu bản khác; không bản nào → mọi bản kèm cảnh báo (câu 57). */
  function chonCungTen(cm, bang, cung, ngay, dieu) {
    if (cung.length === 1) return { ids: [cung[0].doc_id], canhBao: null };
    var dung = cung.filter(function (x) {
      return cm.tinh_trang_da_co_hieu_luc.indexOf(tinhTrangNut(bang, x.doc_id + '::', ngay).tinh_trang_van_ban) !== -1;
    }).map(function (x) { return x.doc_id; });
    if (dung.length === 1) return { ids: dung, canhBao: null };
    function ngayHl(d) { var v = cm.vb.get(d); return (v && v.ngay_hieu_luc) || ''; }
    if (dung.length) {
      var chon = dung.reduce(function (a, b) {
        var na = ngayHl(a), nb = ngayHl(b);
        return (nb > na || (nb === na && b > a)) ? b : a;
      });
      var khac = dung.slice().sort().filter(function (d) { return d !== chon; })
        .map(function (d) { return nhanVb(cm, d); }).join('; ');
      return { ids: [chon], canhBao: '«' + dieu + '»: nhiều văn bản cùng tên cùng có hiệu lực tại ngày tra — lấy bản có ' +
        'hiệu lực muộn nhất ' + nhanVb(cm, chon) + '; bản khác cũng còn hiệu lực: ' + khac + '. Xác định văn bản áp ' +
        'dụng trước khi kết luận.' };
    }
    var tatCa = cung.map(function (x) { return x.doc_id; }).sort();
    return { ids: tatCa, canhBao: '«' + dieu + '»: không bản nào có hiệu lực tại ngày tra trong các văn bản cùng tên (' +
      tatCa.map(function (d) { return nhanVb(cm, d); }).join('; ') + ') — trả Điều của mọi bản; ' + cm.chua_du +
      ' cho tới khi xác định được văn bản áp dụng.' };
  }

  /** KhoTim._van_ban_uu_tien: xét từng lần nêu — nêu đích danh một bản thì bản đó luôn được ưu tiên; một tên nhiều bản
   *  trong kho mà đúng một bản có hiệu lực tại ngày tra → chỉ bản đó; không thì cả nhóm (kiểm toán 16). */
  function vanBanUuTien(cm, bang, nhan, ngay) {
    var trong = new Set(nhan.filter(function (x) { return x.trong_kho; }).map(function (x) { return x.doc_id; }));
    var ra = new Set();
    nhan.forEach(function (x) {
      x.lan_nhac.forEach(function (ids) {
        var cung = ids.filter(function (i) { return trong.has(i); });
        var dung = cung.length > 1 ? cung.filter(function (i) {
          return cm.tinh_trang_da_co_hieu_luc.indexOf(tinhTrangNut(bang, i + '::', ngay).tinh_trang_van_ban) !== -1;
        }) : [];
        (dung.length === 1 ? dung : cung).forEach(function (i) { ra.add(i); });
      });
    });
    return ra;
  }

  function dieuChiDinh(cm, bang, conLai, nhan, canhBao, ngay, chan) {
    chan = chan || [];
    var trongKho = nhan.filter(function (x) { return x.trong_kho; });
    var ra = [];
    var re = /(?:điểm ([\p{L}\p{N}_]) )?(?:khoản (\p{Nd}+) )?điều (\p{Nd}+[a-zđ]?)(?![\p{L}\p{N}_])/gu, m;
    while ((m = re.exec(conLai)) !== null) {
      var het = m.index + m[0].length;
      var sau = trongKho.filter(function (x) { return x.vi_tri !== null && x.vi_tri >= het; })
        .sort(function (a, b) { return a.vi_tri - b.vi_tri; });
      var chanSau = chan.filter(function (p) { return p >= het; });
      if (chanSau.length && (!sau.length || Math.min.apply(null, chanSau) < sau[0].vi_tri)) {
        // văn bản nêu ngay sau «Điều N» là số hiệu ngoài danh mục (câu 57): không ghép sang văn bản nêu sau nữa
        canhBao.push('"' + m[0] + '" thuộc văn bản ngoài danh mục — chưa chỉ định được.');
        continue;
      }
      var cung = [];
      if (sau.length) {
        cung = sau.filter(function (x) { return x.vi_tri === sau[0].vi_tri; });
      } else if (!chan.length && trongKho.length && new Set(trongKho.map(function (x) { return x.vi_tri; })).size === 1) {
        cung = trongKho;
      }
      if (!cung.length) {
        if (!nhan.some(function (x) { return !x.trong_kho; })) {
          canhBao.push('"' + m[0] + '" không nêu văn bản nào trong kho ngữ liệu — chưa chỉ định được.');
        }
        continue;
      }
      var ch = chonCungTen(cm, bang, cung, ngay, m[0]);
      if (ch.canhBao && canhBao.indexOf(ch.canhBao) === -1) canhBao.push(ch.canhBao);
      ch.ids.forEach(function (did) {
        var ma = did + '::D' + m[3];
        if (!cm.nutDieu.has(ma)) {
          canhBao.push(nhanVb(cm, did) + ' không có Điều ' + m[3] + ' trong kho ngữ liệu.');
          return;
        }
        if (m[2] && cm.nutDieu.has(ma + '::K' + m[2])) {
          ma = ma + '::K' + m[2];
          if (m[1] && cm.nutDieu.has(ma + '::P-' + m[1])) ma = ma + '::P-' + m[1];
        }
        ra.push(ma);
      });
    }
    return { ra: Array.from(new Set(ra)), conLai: conLai.replace(re, ' ') };
  }

  // ------------------------------------------------------------------ tình trạng tại ngày (bảng chung N1)

  function doanTai(doan, x) {
    if (!doan || !doan.length) return null;
    var chon = doan[0];
    for (var i = 0; i < doan.length; i++) { if (doan[i][0] <= x) chon = doan[i]; else break; }
    return chon;
  }

  /** bang_tinh_trang.tra_van_ban / tra_nut — chỉ đọc bảng. */
  function tinhTrangNut(bang, ma, x) {
    var did = ma.split('::')[0];
    var v = bang.van_ban[did];
    var dv = v ? doanTai(v.doan, x) : null;
    var tvb = dv ? dv[1] : 'CHƯA ĐỦ CƠ SỞ';
    var n = bang.nut[ma];
    if (!n) return { tinh_trang_van_ban: tvb, tinh_trang_nut: bang.anh_xa_van_ban_sang_nut[tvb], ap_dung: new Set() };
    var d = doanTai(n.doan, x);
    return { tinh_trang_van_ban: tvb, tinh_trang_nut: d[1], ap_dung: new Set(d[2]) };
  }

  // ------------------------------------------------------------------ chọn (KhoTim.tim, _them_ngoai_danh_sach)

  function themNgoaiDanhSach(cm, xep, daChon, so, tranCung, vbNhan) {
    var hs = cm.hang_so, ly = cm.ly_do;
    var them = [], co = new Set(daChon);
    function ghi(m, d, lyDo) { if (!co.has(m)) { co.add(m); them.push([m, d, lyDo]); } }
    if (!tranCung) xep.slice(0, so).forEach(function (md) { ghi(md[0], md[1], ly.VUOT_TRAN); });
    if (xep.length) {
      var dau = new Map();
      for (var i = 0; i < xep.length; i++) {
        var did = xep[i][0].split('::')[0];
        if (!dau.has(did)) dau.set(did, xep[i]);
        if (dau.size >= hs.SO_VAN_BAN_BAO_DAM) break;
      }
      dau.forEach(function (md) { if (md[1] >= hs.TY_LE_BAO_DAM * xep[0][1]) ghi(md[0], md[1], ly.DAU_VAN_BAN); });
    }
    Array.from(vbNhan).sort().forEach(function (did) {
      var v = cm.vb.get(did);
      if (v && v.dieu_hieu_luc) ghi(v.dieu_hieu_luc, null, ly.HIEU_LUC);
    });
    return them;
  }

  /** KhoTim._them_chuyen_tiep (C4): văn bản nêu tên hết hiệu lực tại ngày tra → Điều chuyển tiếp của văn bản thay thế. */
  function themChuyenTiep(cm, bang, nhan, diem, ngay, daChon, canhBao) {
    var them = [], co = new Set(daChon);
    nhan.forEach(function (x) {
      if (tinhTrangNut(bang, x.doc_id + '::', ngay).tinh_trang_van_ban !== cm.tinh_trang_het) return;
      var v = cm.vb.get(x.doc_id);
      ((v && v.thay_the) || []).forEach(function (moi) {
        if (cm.tinh_trang_da_co_hieu_luc.indexOf(tinhTrangNut(bang, moi + '::', ngay).tinh_trang_van_ban) === -1) return;
        var ds = (cm.vb.get(moi) || {}).chuyen_tiep || [];
        if (ds.length) {
          canhBao.push(x.nhan + ' hết hiệu lực tại ngày tra, được thay thế bởi ' + nhanVb(cm, moi) + ' — ' +
                       'đọc quy định chuyển tiếp (' + ds.join(', ') + ') trước khi áp dụng văn bản cũ.');
        } else {
          canhBao.push(x.nhan + ' hết hiệu lực tại ngày tra, được thay thế bởi ' + nhanVb(cm, moi) + ' — ' +
                       'không nhận ra Điều chuyển tiếp riêng; đọc Điều hiệu lực thi hành của văn bản thay thế trước ' +
                       'khi áp dụng văn bản cũ.');
        }
        var xep = ds.map(function (m, i) { return [m, diem.has(m) ? diem.get(m) : 0, i]; });
        xep.sort(function (a, b) { return a[1] !== b[1] ? b[1] - a[1] : a[2] - b[2]; });
        xep.slice(0, cm.hang_so.SO_DIEU_CHUYEN_TIEP).forEach(function (t) {
          if (!co.has(t[0])) { co.add(t[0]); them.push([t[0], null, cm.ly_do.CHUYEN_TIEP]); }
        });
      });
    });
    return them;
  }

  /**
   * Tìm một câu hỏi tại ngày tra (YYYY-MM-DD). Kết quả cùng dạng phần so được của KhoTim.tim: van_ban_nhan_ra, tu_tim,
   * tu_thong_dung_them, canh_bao, ket_qua [{ma, van_ban, tieu_de, diem, diem_tho, ly_do_chon, tinh_trang_van_ban,
   * tinh_trang_dieu, nut_chi_dinh, sua_doi, van_ban_bi_sua, dan_chieu_di, duoc_dan_chieu_tu, trang, neo}], cac_ma.
   */
  function tim(cmGoc, bang, cau, ngay, opts) {
    var cm = chuanBi(cmGoc), hs = cm.hang_so, ly = cm.ly_do, CHUA_DU = cm.chua_du;
    opts = opts || {};
    var so = opts.so || hs.SO_KET_QUA;
    var tranCung = opts.toi_da_moi_van_ban !== undefined && opts.toi_da_moi_van_ban !== null;
    var tran = tranCung ? opts.toi_da_moi_van_ban : hs.TOI_DA_MOI_VAN_BAN;
    if (!String(cau || '').trim()) throw new Error('câu hỏi rỗng');
    var nv = nhanVanBan(cm, cau), nhan = nv.nhan;
    var canhBao = nv.soNgoai.map(function (so) {
      return 'Câu hỏi nêu văn bản số ' + so + ' — không có trong danh mục văn bản của thư viện; phần hỏi về văn bản ' +
        'này: ' + CHUA_DU + '.';
    });
    nhan.forEach(function (x) {
      if (!x.trong_kho) {
        canhBao.push(x.nhan + ' có trong danh mục nhưng chưa nạp vào kho ngữ liệu — không tìm được Điều của văn bản ' +
                     'này; phần hỏi về văn bản này: ' + CHUA_DU + '.');
      }
    });
    var cd = dieuChiDinh(cm, bang, nv.conLai, nhan, canhBao, ngay, nv.chan), chiDinh = cd.ra;

    var tu = tachTu(cm, cd.conLai);
    var them = [];
    var s = ' ' + tachTu(cm, cau).join(' ') + ' ';
    cm.tu_thong_dung.forEach(function (r) {
      if (s.indexOf(' ' + tachTu(cm, r[0]).join(' ') + ' ') !== -1) r[1].forEach(function (t) { them.push(t); });
    });
    var cauTim = tuCauHoi(cm, tu);
    them.forEach(function (t) {
      tuCauHoi(cm, tachTu(cm, t)).forEach(function (x) { if (cauTim.indexOf(x) === -1) cauTim.push(x); });
    });
    var diem = new Map();
    if (cauTim.length) cm.nhom.forEach(function (nhom) {
      cham(nhom, cauTim).forEach(function (d, m) { diem.set(m, d); });
    });
    var vbNhan = new Set(nhan.filter(function (x) { return x.trong_kho; }).map(function (x) { return x.doc_id; }));
    var vbUuTien = vanBanUuTien(cm, bang, nhan, ngay);
    if (vbUuTien.size) {
      var d2 = new Map();
      diem.forEach(function (d, m) { d2.set(m, d * (vbUuTien.has(m.split('::')[0]) ? hs.HE_SO_VAN_BAN_NHAN_RA : 1.0)); });
      diem = d2;
    }
    // ưu tiên văn bản còn hiệu lực tại ngày tra (KhoTim.tim, HE_SO_HET_HIEU_LUC): văn bản không nêu tên → nửa điểm
    var d3 = new Map();
    diem.forEach(function (d, m) {
      var het = !vbUuTien.has(m.split('::')[0]) && tinhTrangNut(bang, m, ngay).tinh_trang_van_ban === cm.tinh_trang_het;
      d3.set(m, het ? d * hs.HE_SO_HET_HIEU_LUC : d);
    });
    diem = d3;
    var chon = [];
    Array.from(new Set(chiDinh.map(function (n) { return donViCua(cm, n); }))).forEach(function (m) {
      chon.push([m, null, ly.CHI_DINH]);
    });
    var dem = new Map();
    chon.forEach(function (c) { var did = c[0].split('::')[0]; dem.set(did, (dem.get(did) || 0) + 1); });
    var xep = Array.from(diem.entries()).sort(function (a, b) {
      return a[1] !== b[1] ? b[1] - a[1] : (a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0));
    });
    for (var i = 0; i < xep.length; i++) {
      if (chon.length >= Math.max(so, chiDinh.length)) break;
      var m = xep[i][0], did = m.split('::')[0];
      if (chon.some(function (c) { return c[0] === m; }) || (dem.get(did) || 0) >= tran) continue;
      chon.push([m, xep[i][1], ly.TRUNG_CHU]);
      dem.set(did, (dem.get(did) || 0) + 1);
    }
    chon = chon.concat(themNgoaiDanhSach(cm, xep, chon.map(function (c) { return c[0]; }), so, tranCung, vbNhan));
    chon = chon.concat(themChuyenTiep(cm, bang, nhan, diem, ngay, chon.map(function (c) { return c[0]; }), canhBao));

    var thieu = Array.from(new Set(tu.filter(function (t) {
      return !cm.tuDung.has(t) && !/^\p{Nd}+$/u.test(t) && !(cm.maTu.has(t) && cm.coTuDon[cm.maTu.get(t)]);
    }))).sort();
    if (thieu.length) canhBao.push('Từ trong câu hỏi không có ở văn bản nào của kho ngữ liệu: ' + thieu.join(', ') + '.');
    if (!chon.length) canhBao.push('Không tìm thấy Điều nào — ' + CHUA_DU + '.');

    var ketQua = chon.map(function (c) {
      return moRong(cm, bang, c[0], c[1], c[2], ngay, chiDinh.filter(function (n) { return donViCua(cm, n) === c[0]; }));
    });
    ketQua.forEach(function (r) { canhBao = canhBao.concat(canhBaoBiSua(r)); });
    var kq = {
      cau_hoi: cau, ngay_tra: ngay,
      van_ban_nhan_ra: nhan.map(function (x) { return { doc_id: x.doc_id, nhan: x.nhan, trong_kho: x.trong_kho }; }),
      tu_tim: cauTim, tu_thong_dung_them: them, canh_bao: canhBao, ket_qua: ketQua
    };
    kq.cac_ma = cacMa(kq);
    return kq;
  }

  function moRong(cm, bang, m, diem, lyDo, ngay, nutChiDinh) {
    var did = m.split('::')[0], v = cm.vb.get(did) || {};
    if (m.indexOf('::PA-') !== -1) lyDo = lyDo.replace('Điều', 'Đoạn');
    var mr = cm.mo_rong[m] || {};
    var tt = tinhTrangNut(bang, m, ngay);
    var sua = (mr.sua || []).map(function (h) {
      // [nut, hanh_dong, nut_moi, ngay_hieu_luc, quan_he, dieu_sua, dieu_hieu_luc_van_ban_sua, chỉ số hàng ở bảng N1]
      var r = { nut: h[0], hanh_dong: h[1], nut_moi: h[2], ngay_hieu_luc: h[3], co_hieu_luc: tt.ap_dung.has(h[7]),
                quan_he: h[4] };
      if (h[2]) { r.dieu_sua = h[5]; r.dieu_hieu_luc_van_ban_sua = h[6]; }
      return r;
    });
    var chiDinh = [];
    nutChiDinh.forEach(function (n) {
      if (n !== m) chiDinh.push({ nut: n, tinh_trang_nut: tinhTrangNut(bang, n, ngay).tinh_trang_nut });
    });
    function dv(ma2) {
      var i = cm.chiSo.get(ma2);
      return { ma: ma2, van_ban: nhanVb(cm, ma2.split('::')[0]), tieu_de: i === undefined ? ma2 : cm.dv[i].tieu_de };
    }
    var i = cm.chiSo.get(m);
    return {
      ma: m, van_ban: nhanVb(cm, did), tieu_de: cm.dv[i].tieu_de, diem: lamTron2(diem), diem_tho: diem,
      ly_do_chon: lyDo, nut_chi_dinh: chiDinh, tinh_trang_van_ban: tt.tinh_trang_van_ban, tinh_trang_dieu: tt.tinh_trang_nut,
      sua_doi: sua, van_ban_bi_sua: mr.bi_sua || [],
      dan_chieu_di: (mr.di || []).map(dv), duoc_dan_chieu_tu: (mr.den || []).map(dv),
      van_ban_huong_dan: (v.huong_dan || []).map(function (g) {
        var w = cm.vb.get(g) || {};
        return { doc_id: g, nhan: w.nhan || g, trong_kho: !!w.trong_kho };
      }),
      trang: v.trang || '', neo: m.replace(/::/g, '-')
    };
  }

  function canhBaoBiSua(r) {
    var ngoai = r.van_ban_bi_sua.filter(function (x) { return x.nhan && !x.trong_kho; });
    var la = r.van_ban_bi_sua.filter(function (x) { return !x.nhan; });
    var ra = [], CHUA_DU = 'CHƯA ĐỦ CƠ SỞ';
    if (ngoai.length) {
      ra.push(r.ma + ' (' + r.van_ban + ') sửa đổi văn bản chưa nạp vào kho ngữ liệu: ' +
              ngoai.map(function (x) { return x.nhan; }).join('; ') +
              ' — không đối chiếu được nguyên văn phần bị sửa và các Điều khác của văn bản đó; ' +
              'phần hỏi về văn bản đó: ' + CHUA_DU + '.');
    }
    if (la.length) {
      ra.push(r.ma + ' (' + r.van_ban + ') sửa đổi văn bản không nhận ra trong danh mục (' +
              la.map(function (x) {
                var c = Array.from(x.cau);  // len() của Python đếm ký tự, không đếm đơn vị UTF-16
                return '«' + (c.length <= 160 ? x.cau : c.slice(0, 157).join('') + '…') + '»';
              }).join('; ') +
              ') — coi như chưa nạp vào kho ngữ liệu; phần hỏi về văn bản đó: ' + CHUA_DU + '.');
    }
    return ra;
  }

  /** KhoTim.cac_ma: mọi mã đơn vị trong kết quả (để đo "Điều đích lọt"). */
  function cacMa(kq) {
    var ra = [];
    kq.ket_qua.forEach(function (r) {
      ra.push(r.ma);
      r.sua_doi.forEach(function (s) {
        [s.dieu_sua, s.dieu_hieu_luc_van_ban_sua].forEach(function (x) { if (x) ra.push(x); });
      });
      r.dan_chieu_di.concat(r.duoc_dan_chieu_tu).forEach(function (x) { ra.push(x.ma); });
    });
    return Array.from(new Set(ra));
  }

  var api = { tim: tim, chuan: chuan, tachTu: tachTu, cham: cham, nhanVanBan: nhanVanBan, lamTron2: lamTron2,
              tinhTrangNut: tinhTrangNut, doanTai: doanTai, chuanBi: chuanBi, cacMa: cacMa };
  if (root) root.LoiTim = api;
  if (typeof module === 'object' && module && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
