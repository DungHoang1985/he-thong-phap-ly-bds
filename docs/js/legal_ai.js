/**
 * legal_ai.js — AI chat assistant for the offline Legal Portal (Step 1: engine + UI logic)
 *
 * Flow:
 *   question → local retrieval (top-K provisions from window.__SEARCH_INDEX__)
 *            → Gemini/OpenRouter API (chỉ khi người dùng chủ động bật AI cho phiên; khóa chỉ giữ trong phiên)
 *            → Markdown answer whose citations are hyperlinks into this portal.
 *
 * Notes:
 *  - Works under file:// (no workers, no fetch of local files). Only the AI call needs internet.
 *  - S8 (K3, 13/11/2026; anh Dũng chọn «chỉ trong phiên»): AI TẮT SẴN — mở trang, mở khung, gõ câu hỏi đều không
 *    gửi gì ra mạng. Bật là thao tác chủ động: tick «đã đọc cảnh báo» (QD-HT-04) rồi bấm bật; cờ bật và khóa API chỉ
 *    giữ ở sessionStorage (đóng thẻ là mất); khóa cũ còn trong localStorage bị xoá khi nạp trang. Lệnh gọi AI không
 *    gửi Referer (trước đây lộ đường dẫn thư mục máy và chữ đã gõ ở ô tìm), không gửi cookie; OpenRouter chỉ dùng nhà
 *    cung cấp không thu dữ liệu (provider.data_collection = deny — điều kiện của E-GD1-05).
 *  - Styling hooks (classes/ids) are defined here; the stylesheet is added in Step 2.
 *  - Pure helpers are exported on window.LegalAI (and module.exports under Node) for testing.
 */
(function () {
  'use strict';

  // ── Config ───────────────────────────────────────────────────────────────
  const KEY_STORAGE = 'gemini_api_key';
  const OR_KEY_STORAGE = 'openrouter_api_key';
  const PROVIDER_STORAGE = 'legal_ai_provider';
  const OR_MODEL_STORAGE = 'openrouter_model';
  const MODEL_STORAGE = 'gemini_model';
  const CHAT_STORAGE = 'legal_ai_chat';
  const OPEN_STORAGE = 'legal_ai_open';
  const BAT_AI_STORAGE = 'legal_ai_bat'; // S8: cờ «đã bật AI cho phiên này» — chỉ ở sessionStorage
  const API_ROOT = 'https://generativelanguage.googleapis.com/v1beta/models/';
  const OR_API_ROOT = 'https://openrouter.ai/api/v1/chat/completions';
  const MODEL_CANDIDATES = ['gemini-3.8-flash', 'gemini-3.5-flash', 'gemini-2.5-flash'];

  // Đ1 (rà soát 08/11/2026, anh Dũng chọn): chỉ cho chọn mô hình trả phí trong danh sách cố định;
  // không mô hình miễn phí (":free"), không ô nhập tay. Mô hình đã lưu ngoài danh sách → dùng mặc định.
  const OR_MODELS = [
    ['google/gemini-2.5-flash', 'Gemini 2.5 Flash'],
    ['google/gemini-2.5-pro', 'Gemini 2.5 Pro'],
    ['openai/gpt-4o-mini', 'GPT-4o Mini'],
    ['anthropic/claude-3-haiku', 'Claude 3 Haiku']
  ];
  const OR_DEFAULT_MODEL = OR_MODELS[0][0];

  /** Mô hình OpenRouter được phép dùng: đúng một mã trong OR_MODELS và không phải mô hình miễn phí. */
  function chonMoHinhOpenRouter(saved) {
    const ok = typeof saved === 'string' && !/:free\b/i.test(saved) && OR_MODELS.some(m => m[0] === saved);
    return ok ? saved : OR_DEFAULT_MODEL;
  }

  // Câu trả lời đã lưu từ trước khi gửi nhãn không có ngày tra. Giữ cảnh báo cũ cho các câu đó.
  const GIOI_HAN_HIEU_LUC =
    'ℹ Trợ lý không kiểm tình trạng hiệu lực, sửa đổi, bãi bỏ: đoạn trích là nguyên văn khi ban hành. ' +
    'Cần kiểm tra hiệu lực tại ngày áp dụng (hỏi Claude theo Sổ tay) trước khi dùng.';

  function canhBaoHieuLuc(ngay) {
    if (typeof ngay !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(ngay)) return GIOI_HAN_HIEU_LUC;
    return 'ℹ Đoạn trích là nguyên văn khi ban hành. AI nhận nhãn hiệu lực tại ngày ' + ngayVn(ngay) +
      ' theo dữ liệu của cổng. Trước khi dùng, hãy hỏi Claude theo Sổ tay để kiểm tra hiệu lực tại ngày áp dụng.';
  }

  const TOP_K = 8;
  const BAO_CHUA_NAP_BO_TIM = 'Chưa nạp được bộ tìm của trang nên chưa gửi câu hỏi cho AI. Hãy tải lại trang rồi hỏi lại.';
  const MAX_ENTRY_CHARS = 7000;
  const MAX_CONTEXT_CHARS = 48000;
  const MAX_HISTORY_TURNS = 4;
  const MAX_STORED_MESSAGES = 30;
  const REQUEST_TIMEOUT_MS = 60000;

  // QD-HT-04: trợ lý chỉ hỏi đáp văn bản công khai; câu hỏi được gửi ra máy chủ AI bên ngoài.
  const CANH_BAO_DU_AN =
    '⚠ Không nhập thông tin dự án (tên dự án, địa điểm, công ty, người, số liệu). ' +
    'Trợ lý chỉ dùng để hỏi đáp văn bản pháp luật công khai; câu hỏi được gửi tới máy chủ AI bên ngoài.';

  // ── Safe storage (falls back to memory when the browser blocks Web Storage) ──
  const memory = {};
  function makeStore(kind) {
    const area = () => (typeof window !== 'undefined' ? window : globalThis)[kind];
    return {
      get(k) {
        let v = null;
        try { v = area().getItem(k); } catch (e) { /* blocked */ }
        return v != null ? v : (Object.prototype.hasOwnProperty.call(memory, kind + k) ? memory[kind + k] : null);
      },
      set(k, v) {
        try { area().setItem(k, v); } catch (e) { /* blocked */ }
        memory[kind + k] = v;
      },
      del(k) {
        try { area().removeItem(k); } catch (e) { /* blocked */ }
        delete memory[kind + k];
      }
    };
  }
  const store = { local: makeStore('localStorage'), session: makeStore('sessionStorage') };

  // Đ2 (rà soát 08/11/2026): tên, nhãn và cách gọi của từng văn bản lấy từ bảng `van_ban` của chỉ mục
  // (scripts/render_md.py sinh lúc dựng từ registry) — không ghi tay ở đây.
  let VAN_BAN = null;

  /** Chuỗi để so tên văn bản: bỏ dấu, chữ thường, mọi dấu câu thành một khoảng trắng. */
  function chuanTen(s) {
    return tokenize(stripVN(s)).join(' ');
  }

  function getVanBan() {
    if (VAN_BAN) return VAN_BAN;
    const g = typeof window !== 'undefined' ? window : globalThis;
    const raw = (g.__SEARCH_INDEX__ && g.__SEARCH_INDEX__.van_ban) || [];
    if (!raw.length) return { ds: [], trong: [], theoMa: {} };  // B5: chỉ mục chưa nạp — không giữ kết quả rỗng
    const ds = raw.filter(v => v && v.doc_id && v.nhan).map(v => ({
      doc_id: v.doc_id,
      nhan: v.nhan,
      ten: v.ten || v.nhan,
      ngoai: !!v.ngoai, // văn bản chưa nạp vào chỉ mục: chỉ dùng để khỏi nhận nhầm, không ghi nhãn, không ưu tiên
      goi: Array.from(new Set((v.ten_goi || []).map(chuanTen).filter(Boolean)))
    }));
    // Một cách gọi trùng ở hai văn bản của chỉ mục thì không dùng để nhận (không đoán văn bản nào).
    const trong = ds.filter(v => !v.ngoai);
    const dem = {};
    trong.forEach(v => v.goi.forEach(x => { dem[x] = (dem[x] || 0) + 1; }));
    const theoMa = {};
    trong.forEach(v => { v.goi = v.goi.filter(x => dem[x] === 1); });
    trong.forEach(v => { theoMa[v.doc_id] = v; });
    VAN_BAN = { ds, trong, theoMa };
    return VAN_BAN;
  }

  /** Nhãn gửi cho AI và hiện ở ô nguồn: "<tên văn bản> (<số hiệu>)"; văn bản không có trong bảng thì trả mã. */
  function nhanVanBan(doc_id) {
    const v = getVanBan().theoMa[doc_id];
    return v ? v.nhan : doc_id;
  }

  /**
   * Văn bản được gọi tên trong câu hỏi (theo tên, tên gọi tắt, bí danh, số hiệu). Hai chốt chống nhận nhầm:
   *  - cách gọi nằm lọt trong một cách gọi dài hơn của văn bản khác thì bỏ ("Luật Đầu tư" trong "Luật Đầu tư công");
   *  - ngay sau cách gọi là năm hoặc số hiệu mà không thuộc cách gọi đó thì bỏ (người hỏi đang gọi một văn bản khác
   *    cùng tên, ví dụ luật cùng tên của năm khác).
   */
  function nhanRaVanBan(question) {
    const s = ' ' + chuanTen(question) + ' ';
    const khop = [];
    for (const v of getVanBan().ds) {
      for (const g of v.goi) {
        let i = s.indexOf(' ' + g + ' ');
        while (i !== -1) {
          const cuoi = i + g.length + 1;
          if (!/^ (nam )?(so )?\d/.test(s.slice(cuoi))) khop.push({ doc_id: v.doc_id, ngoai: v.ngoai, dau: i, cuoi: cuoi });
          i = s.indexOf(' ' + g + ' ', i + 1);
        }
      }
    }
    const ra = new Set();
    for (const k of khop) {
      const biTrum = khop.some(o => o.doc_id !== k.doc_id && o.dau <= k.dau && o.cuoi >= k.cuoi &&
        (o.cuoi - o.dau) > (k.cuoi - k.dau));
      if (!biTrum && !k.ngoai) ra.add(k.doc_id);
    }
    return ra;
  }

  /** Lời dặn hệ thống; danh sách văn bản sinh từ bảng `van_ban`. */
  function systemPrompt() {
    const vb = getVanBan().trong;
    const dong = ['Bạn là trợ lý tra cứu văn bản pháp luật Việt Nam, trả lời bằng tiếng Việt.'];
    if (vb.length) {
      dong.push('Hệ thống hiện có ' + vb.length + ' văn bản: ' + vb.map(v => v.nhan).join('; ') + '.');
      dong.push('Dòng tiêu đề của mỗi "NGUỒN" ghi tên và số hiệu văn bản. Các văn bản có tên gần giống nhau là những văn bản khác nhau: khi trích dẫn ghi đúng tên văn bản của nguồn, không lấy quy định của văn bản này để trả lời cho văn bản khác.');
      dong.push('Nếu người dùng hỏi về một văn bản không có trong danh sách trên, nói rõ hệ thống chưa có văn bản đó.');
    }
    return dong.concat([
      'Bạn CHỈ được dựa vào các đoạn "NGUỒN" trong phần NGỮ CẢNH của mỗi câu hỏi. Tuyệt đối không bịa điều, khoản hay số liệu.',
      'Nếu ngữ cảnh không đủ để trả lời, hãy nói rõ là chưa tìm thấy quy định trong các văn bản hiện có và gợi ý người dùng đặt câu hỏi cụ thể hơn.',
      'Mỗi ý quan trọng phải kèm trích dẫn dưới dạng hyperlink Markdown [Điều X Khoản Y — tên văn bản](LINK), trong đó LINK phải COPY NGUYÊN VĂN từ dòng "LINK:" của nguồn tương ứng. Không tự chế hay sửa đường dẫn.',
      'Chỉ trích Khoản/Điểm khi thấy rõ trong nội dung nguồn; nếu không chắc, chỉ trích đến cấp Điều.',
      'Khi dẫn quy định nào, phải nêu ngày tra và nhãn hiệu lực trên dòng "Tình trạng tại" của chính nguồn đó, kể cả Điều sửa và ngày có hiệu lực nếu có.',
      'Không khẳng định quy định đã bãi bỏ, hết hiệu lực hoặc chưa có hiệu lực là đang áp dụng. Nếu nhãn ghi "Chưa đủ cơ sở xác định hiệu lực", nói rõ điều đó. Không suy diễn hiệu lực sang ngày khác.',
      'Đoạn trích là nguyên văn khi ban hành. Nếu có sửa đổi hoặc các nguồn mâu thuẫn, nêu rõ và đối chiếu Điều sửa trước khi dùng. Nếu thiếu nội dung sửa đổi, nói rõ giới hạn này.',
      'Trình bày ngắn gọn, ưu tiên danh sách gạch đầu dòng. Khi các văn bản liên quan (Luật, Nghị định hướng dẫn, Thông tư biểu mẫu), nêu rõ mối liên hệ.',
      'Kết thúc bằng một dòng nhắc ngắn: đây là thông tin tra cứu tham khảo, cần đối chiếu văn bản gốc.'
    ]).join('\n');
  }

  /** Lời chào: số văn bản và vài tên ngắn, sinh từ bảng `van_ban`. */
  function loiChao() {
    const vb = getVanBan().trong;
    if (!vb.length) return 'Xin chào! Tôi trả lời dựa trên các văn bản trong hệ thống, kèm liên kết đến đúng Điều/Khoản.';
    const ngan = vb.map(v => v.ten).filter(t => t.length <= 45);
    const neu = ngan.slice(0, 6);
    return 'Xin chào! Tôi trả lời dựa trên ' + vb.length + ' văn bản trong hệ thống' +
      (neu.length ? ' (' + neu.join(', ') + (vb.length > neu.length ? ' và các văn bản khác' : '') + ')' : '') +
      ', kèm liên kết đến đúng Điều/Khoản.';
  }

  // ── Text helpers ─────────────────────────────────────────────────────────
  /** Lowercase + strip Vietnamese diacritics; keeps string length (so positions align). */
  function stripVN(str) {
    if (!str) return '';
    const nfc = String(str).normalize('NFC');
    let out = '';
    for (const ch of nfc) {
      if (ch === 'đ' || ch === 'Đ') out += 'd';
      else out += ch.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    }
    return out;
  }

  function escapeHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  // S8 (K3, 13/11/2026): danh sách CHO PHÉP thay danh sách cấm (bộ lọc cũ lọt ký tự điều khiển đứng đầu, «//máy-chủ»,
  // «/\máy-chủ», mọi địa chỉ https ngoài). Chỉ nhận đường dẫn tương đối tới một trang của cổng, đúng dạng chỉ mục sinh ra
  // («<base>/<thư mục>/<tệp>.html#<neo>»); khi đã có chỉ mục thì vị trí phải có trong chỉ mục. Còn lại hiện thành chữ.
  const RE_LIEN_KET_NOI_BO = /^(?:\.{1,2}\/)*(?:[a-z0-9-]+\/)*[A-Za-z0-9-]+\.html(?:#[A-Za-z0-9-]+)?$/;
  let VI_TRI = null;

  function viTriTrongChiMuc() {
    if (VI_TRI) return VI_TRI;
    const g = typeof window !== 'undefined' ? window : globalThis;
    const docs = (g.__SEARCH_INDEX__ && g.__SEARCH_INDEX__.docs) || [];
    if (docs.length) VI_TRI = new Set(docs.map(d => d && d.location).filter(Boolean));
    return VI_TRI;
  }

  function isSafeUrl(url) {
    if (typeof url !== 'string' || !RE_LIEN_KET_NOI_BO.test(url)) return false;
    const viTri = viTriTrongChiMuc();
    return !viTri || viTri.has(url.replace(/^(?:\.{1,2}\/)+/, ''));
  }

  const STOP_WORDS = new Set((
    'la va cua cho the nao gi co khong duoc nhung cac mot nhu khi thi de trong voi ve theo hay hoac ' +
    'nay do bi tai o ra vao den tu xin hoi toi muon biet can phai nhu quy dinh ' +
    'bao nhieu sao nhu the nao'
  ).split(' '));

  function tokenize(normText) {
    return normText.replace(/[^a-z0-9]+/g, ' ').trim().split(' ').filter(Boolean);
  }

  function wordRegex(tok) {
    return new RegExp('(?<![a-z0-9])' + tok + '(?![a-z0-9])', 'g');
  }

  // ── Index access & retrieval ─────────────────────────────────────────────
  let INDEX = null;

  function getIndex() {
    if (INDEX) return INDEX;
    const g = typeof window !== 'undefined' ? window : globalThis;
    const raw = (g.__SEARCH_INDEX__ && g.__SEARCH_INDEX__.docs) || [];
    if (!raw.length) return [];  // B5: chỉ mục chưa nạp — không giữ kết quả rỗng
    INDEX = raw
      .filter(d => d && d.doc_id && d.doc_id !== 'PORTAL' && d.location && d.location.indexOf('#') !== -1)
      // chapter-level entries duplicate the articles they contain → skip
      .filter(d => d.location.indexOf('-CH-') === -1)
      .map(d => ({
        location: d.location,
        doc_id: d.doc_id,
        title: d.title || '',
        text: d.text || '',
        nt: stripVN(d.title || ''),
        nx: stripVN(d.text || '')
      }));
    return INDEX;
  }

  function extractQuery(question) {
    const nq = stripVN(question);
    const all = tokenize(nq);
    let tokens = all.filter(t => !STOP_WORDS.has(t));
    if (!tokens.length) tokens = all;
    tokens = Array.from(new Set(tokens));

    const bigrams = [];
    const seq = all.filter(t => !STOP_WORDS.has(t));
    for (let i = 0; i + 1 < seq.length; i++) bigrams.push(seq[i] + ' ' + seq[i + 1]);

    const dieuRefs = [];
    const re = /dieu\s+(\d+[a-z]?)/g;
    let m;
    while ((m = re.exec(nq))) dieuRefs.push(m[1]);

    const docHints = nhanRaVanBan(question);

    return { tokens, bigrams, dieuRefs, docHints };
  }

  /** Window of the entry text around the first strong match, capped at MAX_ENTRY_CHARS. */
  function excerpt(d, q) {
    if (d.text.length <= MAX_ENTRY_CHARS) return d.text;
    let pos = -1;
    for (const b of q.bigrams) {
      pos = d.nx.indexOf(b);
      if (pos !== -1) break;
    }
    if (pos === -1) {
      for (const t of q.tokens) {
        const m = wordRegex(t).exec(d.nx);
        if (m) { pos = m.index; break; }
      }
    }
    const start = Math.max(0, (pos === -1 ? 0 : pos) - 500);
    const end = Math.min(d.text.length, start + MAX_ENTRY_CHARS);
    return (start > 0 ? '… ' : '') + d.text.slice(start, end) + (end < d.text.length ? ' …' : '');
  }

  /** N2 (K3b): ngữ cảnh cho AI tùy chọn lấy từ LÕI CHUNG (docs/js/loi_tim.js — cùng kết quả với scripts/tim_dieu.py):
   *  `limit` Điều đầu của danh sách chính tại ngày `ngay`, chữ lấy từ chỉ mục ô tìm. Lõi hoặc chỉ mục chưa nạp → null
   *  (K5b, E-K5-01: không còn bộ tìm cũ để lùi — trợ lý báo chưa nạp được bộ tìm, không gọi AI). */
  function retrieveLoiTim(question, ngay, limit) {
    const g = typeof window !== 'undefined' ? window : globalThis;
    if (!g.LoiTim || !g.__CHI_MUC_TIM__ || !g.__TINH_TRANG__) return null;
    let kq;
    try { kq = g.LoiTim.tim(g.__CHI_MUC_TIM__, g.__TINH_TRANG__, question, ngay); } catch (e) { return null; }
    const theoNeo = new Map();
    getIndex().forEach(d => theoNeo.set(d.location.split('#')[1], d));
    const q = extractQuery(question);
    // Thứ tự ngữ cảnh (B8 sau đợt nạp N1, anh Dũng chọn 22/11/2026): Điều chỉ định trong câu hỏi trước, rồi theo điểm
    // (kể cả Điều thêm ngoài trần mỗi văn bản), Điều không có điểm (hiệu lực thi hành) sau cùng; ngay sau mỗi Điều là
    // Điều sửa đổi nó đang có hiệu lực tại ngày hỏi — AI đọc đúng chữ đã sửa.
    const ly = g.__CHI_MUC_TIM__.ly_do || {};
    const chiDinh = kq.ket_qua.filter(r => r.ly_do_chon === ly.CHI_DINH);
    const coDiem = kq.ket_qua.filter(r => r.ly_do_chon !== ly.CHI_DINH && r.diem_tho !== null && r.diem_tho !== undefined)
      .map((r, i) => [r, i]).sort((a, b) => (b[0].diem_tho - a[0].diem_tho) || (a[1] - b[1])).map(x => x[0]);
    const conLai = kq.ket_qua.filter(r => chiDinh.indexOf(r) === -1 && coDiem.indexOf(r) === -1);
    const theoKetQua = new Map(kq.ket_qua.map(r => [r.neo, r]));
    const neo = new Map();
    chiDinh.concat(coDiem, conLai).forEach(r => {
      neo.set(r.neo, r.ma);
      (r.sua_doi || []).forEach(s => {
        if (s.co_hieu_luc && s.dieu_sua) neo.set(s.dieu_sua.replace(/::/g, '-'), s.dieu_sua);
      });
    });
    return Array.from(neo.keys()).filter(n => theoNeo.has(n)).slice(0, limit || TOP_K).map(n => {
      const d = theoNeo.get(n);
      return { doc_id: d.doc_id, location: d.location, title: d.title, text: excerpt(d, q), ngay,
        tinhTrang: nhanHieuLuc(g, d.doc_id, neo.get(n), theoKetQua.get(n), ngay) };
    });
  }

  function ngayVn(iso) {
    return iso.split('-').reverse().join('/');
  }

  const CHUA_DU = 'Chưa đủ cơ sở xác định hiệu lực';

  function nhanHieuLuc(g, docId, ma, r, ngay) {
    const bang = g.__TINH_TRANG__;
    const vb = (bang.van_ban || {})[docId];
    // Điều sửa chèn thêm có thể nằm ngoài kết quả chính. Tra chính nó trên cùng bảng N1.
    if (!r && vb && g.LoiTim.tinhTrangNut) {
      const tt = g.LoiTim.tinhTrangNut(bang, ma, ngay);
      r = { tinh_trang_dieu: tt.tinh_trang_nut, tinh_trang_van_ban: tt.tinh_trang_van_ban,
        sua_doi: Array.from(tt.ap_dung, i => ({ ...bang.hang[i], co_hieu_luc: true })) };
    }
    if (!r || !r.tinh_trang_dieu || !r.tinh_trang_van_ban ||
        r.tinh_trang_dieu === 'CHƯA ĐỦ CƠ SỞ' || r.tinh_trang_van_ban === 'CHƯA ĐỦ CƠ SỞ') return CHUA_DU;

    const tt = r.tinh_trang_dieu;
    const nut = (bang.nut || {})[ma];
    const rieng = nut && nut.rieng && (bang.hieu_luc_rieng || {})[nut.rieng];
    const moc = rieng || vb || {};
    const tu = iso => iso ? ' từ ' + ngayVn(iso) : '';
    const chua = iso => 'chưa có hiệu lực' + (iso ? ' (ngày có hiệu lực ' + ngayVn(iso) + ')' : '');
    if (tt === 'văn bản hết hiệu lực') return 'hết hiệu lực' + tu(vb && vb.ngay_het_hieu_luc);
    if (tt === 'văn bản chưa hiệu lực') return chua(vb && vb.ngay_hieu_luc);
    if (tt === 'điều khoản hết hiệu lực') return tt + tu(rieng && rieng.ngay_het_hieu_luc);
    if (tt === 'điều khoản chưa hiệu lực') return 'điều khoản ' + chua(rieng && rieng.ngay_hieu_luc);
    if (tt === 'nguyên văn') {
      const phan = r.tinh_trang_van_ban === 'hết hiệu lực một phần' ? ' (văn bản hết hiệu lực một phần)' : '';
      return 'còn hiệu lực' + tu(moc.ngay_hieu_luc) + phan;
    }
    const sua = new Set();
    (r.sua_doi || []).forEach(s => {
      if (!s.co_hieu_luc) return;
      const nguon = s.dieu_sua || s.nut_moi || '';
      const dieu = nguon.match(/::D(\d+[a-z]?)(?:::|$)/i);
      const nhan = dieu ? 'Điều ' + dieu[1] + ' (' + nguon + ')' : nguon;
      const dich = s.nut && s.nut !== ma ? ' ' + s.nut : '';
      const tacDong = s.hanh_dong && (dich || tt !== 'đã ' + s.hanh_dong) ? s.hanh_dong + dich : '';
      const chiTiet = tacDong + (nhan ? ' theo ' + nhan : '') + tu(s.ngay_hieu_luc);
      if (chiTiet) sua.add(chiTiet.trim());
    });
    return tt + (sua.size ? ' — ' + Array.from(sua).join(', ') : '');
  }

  function ngayHomNay() {
    const d = new Date(), p = n => (n < 10 ? '0' : '') + n;
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }

  // ── Link building & context ──────────────────────────────────────────────
  function getBase() {
    try {
      if (typeof document !== 'undefined') {
        const el = document.getElementById('__config');
        if (el) {
          const b = JSON.parse(el.textContent).base;
          if (typeof b === 'string') return b === '' ? '.' : b;
        }
      }
    } catch (e) { /* fall through */ }
    if (typeof location !== 'undefined' && /\/luat-dau-tu\//.test(location.pathname)) return '..';
    return '.';
  }

  function buildUrl(base, loc) {
    return base.replace(/\/+$/, '') + '/' + loc.replace(/^\/+/, '');
  }

  function buildContext(hits, base) {
    const parts = [];
    let total = 0;
    hits.forEach((h, i) => {
      const label = nhanVanBan(h.doc_id);
      const block =
        '### NGUỒN ' + (i + 1) + ': ' + label + ' — ' + h.title + '\n' +
        'LINK: ' + buildUrl(base, h.location) + '\n' +
        'Tình trạng tại ' + ngayVn(h.ngay || ngayHomNay()) + ': ' + (h.tinhTrang || CHUA_DU) + '\n' +
        h.text;
      if (total + block.length > MAX_CONTEXT_CHARS && parts.length) return;
      parts.push(block);
      total += block.length;
    });
    return parts.join('\n\n---\n\n');
  }

  // ── Markdown rendering (safe subset) ─────────────────────────────────────
  function inlineFormat(s) {
    return s
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
  }

  function renderMarkdown(md) {
    let html = escapeHtml(md);
    html = html.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, text, url) => {
      if (!isSafeUrl(url)) return text;
      return '<a class="lai-link" href="' + url + '">' + text + '</a>';
    });

    const out = [];
    let list = null;
    const closeList = () => { if (list) { out.push('</' + list + '>'); list = null; } };

    for (const line of html.split('\n')) {
      let m;
      if ((m = line.match(/^\s*[-*•]\s+(.*)$/))) {
        if (list !== 'ul') { closeList(); out.push('<ul>'); list = 'ul'; }
        out.push('<li>' + inlineFormat(m[1]) + '</li>');
      } else if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
        if (list !== 'ol') { closeList(); out.push('<ol>'); list = 'ol'; }
        out.push('<li>' + inlineFormat(m[1]) + '</li>');
      } else if ((m = line.match(/^\s*#{1,6}\s+(.*)$/))) {
        closeList();
        out.push('<p><strong>' + inlineFormat(m[1]) + '</strong></p>');
      } else if (!line.trim()) {
        closeList();
      } else {
        closeList();
        out.push('<p>' + inlineFormat(line) + '</p>');
      }
    }
    closeList();
    return out.join('');
  }

  // ── Gemini API ───────────────────────────────────────────────────────────
  class ApiError extends Error {
    constructor(kind, message) { super(message); this.kind = kind; }
  }

  function classifyHttpError(status, message) {
    const msg = message || '';
    if (status === 429) return new ApiError('quota', 'Đã vượt hạn mức miễn phí của Gemini (quá nhiều yêu cầu). Hãy thử lại sau ít phút.');
    if (status === 401 || status === 403 || (status === 400 && /api key/i.test(msg))) {
      return new ApiError('key', 'API key không hợp lệ hoặc không có quyền. Hãy bấm ⚙ để nhập lại key.');
    }
    if (status === 404) return new ApiError('model', 'Model không khả dụng.');
    if (status >= 500) return new ApiError('server', 'Máy chủ Gemini đang gặp sự cố (' + status + '). Hãy thử lại sau.');
    return new ApiError('other', 'Lỗi từ Gemini (' + status + '): ' + msg);
  }

  async function callModel(model, apiKey, history, userText) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), REQUEST_TIMEOUT_MS);
    let res;
    try {
      res = await fetch(API_ROOT + model + ':generateContent', {
        method: 'POST',
        referrerPolicy: 'no-referrer',
        credentials: 'omit',
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': apiKey },
        signal: ctrl.signal,
        body: JSON.stringify({
          system_instruction: { parts: [{ text: systemPrompt() }] },
          contents: history.concat([{ role: 'user', parts: [{ text: userText }] }]),
          generationConfig: { temperature: 0.2 }
        })
      });
    } catch (e) {
      if (e && e.name === 'AbortError') throw new ApiError('network', 'Gemini phản hồi quá lâu (quá 60 giây). Hãy thử lại.');
      throw new ApiError('network', 'Không kết nối được tới Gemini. Hãy kiểm tra kết nối Internet (trợ lý AI cần mạng; tra cứu văn bản vẫn dùng offline bình thường).');
    } finally {
      clearTimeout(timer);
    }

    let data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON body */ }
    if (!res.ok) {
      throw classifyHttpError(res.status, data && data.error && data.error.message);
    }

    const cand = data && data.candidates && data.candidates[0];
    const parts = (cand && cand.content && cand.content.parts) || [];
    const text = parts.filter(p => p && !p.thought && typeof p.text === 'string').map(p => p.text).join('').trim();
    if (!text) {
      const block = data && data.promptFeedback && data.promptFeedback.blockReason;
      throw new ApiError('blocked', block
        ? 'Gemini từ chối trả lời câu hỏi này (' + block + '). Hãy diễn đạt lại.'
        : 'Gemini không trả về nội dung. Hãy thử lại hoặc diễn đạt lại câu hỏi.');
    }
    return text;
  }

  async function askGemini(apiKey, history, userText) {
    const saved = store.local.get(MODEL_STORAGE);
    const order = (saved ? [saved] : []).concat(MODEL_CANDIDATES.filter(m => m !== saved));
    let lastErr = null;
    for (const model of order) {
      try {
        const text = await callModel(model, apiKey, history, userText);
        store.local.set(MODEL_STORAGE, model);
        return text;
      } catch (e) {
        lastErr = e;
        if (!(e instanceof ApiError) || e.kind !== 'model') throw e; // only 404 → try next model
      }
    }
    throw lastErr || new ApiError('model', 'Không có model Gemini nào khả dụng với key này.');
  }

async function askOpenRouter(apiKey, modelId, history, userText) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), REQUEST_TIMEOUT_MS);
    let res;
    try {
      const msgs = [{ role: 'system', content: systemPrompt() }];
      for (const m of history) {
        msgs.push({ role: m.role === 'model' ? 'assistant' : 'user', content: m.parts[0].text });
      }
      msgs.push({ role: 'user', content: userText });

      res = await fetch(OR_API_ROOT, {
        method: 'POST',
        referrerPolicy: 'no-referrer',
        credentials: 'omit',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + apiKey,
          'X-Title': 'Legal Portal AI'
        },
        signal: ctrl.signal,
        body: JSON.stringify({
          model: chonMoHinhOpenRouter(modelId),
          messages: msgs,
          temperature: 0.2,
          provider: { data_collection: 'deny' }
        })
      });
    } catch (e) {
      if (e && e.name === 'AbortError') throw new ApiError('network', 'OpenRouter phản hồi quá lâu (quá 60 giây).');
      throw new ApiError('network', 'Không kết nối được tới OpenRouter. Hãy kiểm tra Internet.');
    } finally {
      clearTimeout(timer);
    }

    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) throw new ApiError('key', 'API key OpenRouter không hợp lệ.');
      if (res.status === 402) throw new ApiError('quota', 'Tài khoản OpenRouter của bạn đã hết số dư.');
      throw new ApiError('other', 'Lỗi OpenRouter (' + res.status + '): ' + (data && data.error && data.error.message || ''));
    }

    const text = data && data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
    if (!text) throw new ApiError('other', 'OpenRouter không trả về nội dung.');
    return text.trim();
  }

  // ── Chat state ───────────────────────────────────────────────────────────
  let messages = [];
  let sending = false;

  function loadMessages() {
    try { messages = JSON.parse(store.session.get(CHAT_STORAGE) || '[]'); }
    catch (e) { messages = []; }
  }
  function saveMessages() {
    try { store.session.set(CHAT_STORAGE, JSON.stringify(messages.slice(-MAX_STORED_MESSAGES))); }
    catch (e) { /* storage full or blocked */ }
  }

  function buildHistory() {
    const turns = [];
    for (let i = 0; i + 1 < messages.length; i++) {
      if (messages[i].role === 'user' && messages[i + 1].role === 'ai' && !messages[i + 1].error) {
        turns.push([messages[i].text, messages[i + 1].text]);
      }
    }
    const recent = turns.slice(-MAX_HISTORY_TURNS);
    const out = [];
    for (const [q, a] of recent) {
      out.push({ role: 'user', parts: [{ text: q }] });
      out.push({ role: 'model', parts: [{ text: a }] });
    }
    return out;
  }

  function lastUserQuestion() {
    for (let i = messages.length - 1; i >= 0; i--) if (messages[i].role === 'user') return messages[i].text;
    return '';
  }

  // ── UI ───────────────────────────────────────────────────────────────────
  let els = {};

  function el(tag, attrs, children) {
    const n = document.createElement(tag);
    for (const k in attrs || {}) {
      if (k === 'text') n.textContent = attrs[k];
      else if (k === 'html') n.innerHTML = attrs[k];
      else n.setAttribute(k, attrs[k]);
    }
    (children || []).forEach(c => n.appendChild(c));
    return n;
  }

  function getProvider() { return store.local.get(PROVIDER_STORAGE) || 'gemini'; }
  // S8: AI chỉ chạy khi người dùng đã bật cho phiên này VÀ có khóa của phiên (sessionStorage).
  function aiDaBat() { return store.session.get(BAT_AI_STORAGE) === '1'; }
  function khoaPhien(provider) { return store.session.get(provider === 'openrouter' ? OR_KEY_STORAGE : KEY_STORAGE); }
  function hasKey() { return aiDaBat() && !!khoaPhien(getProvider()); }

  function renderMessages() {
    const box = els.messages;
    box.innerHTML = '';
    if (!messages.length) {
      const welcome = el('div', { class: 'lai-msg lai-ai lai-welcome' });
      welcome.innerHTML = '<p>' + escapeHtml(loiChao()) + '</p><p>Ví dụ bạn có thể hỏi:</p>';
      const chips = el('div', { class: 'lai-chips' });
      [
        'Thủ tục cấp Giấy chứng nhận đăng ký đầu tư gồm những bước nào?',
        'Ưu đãi đầu tư được áp dụng cho đối tượng nào?',
        'Hồ sơ đề nghị chấp thuận chủ trương đầu tư gồm gì?'
      ].forEach(q => {
        const b = el('button', { type: 'button', class: 'lai-chip', text: q });
        b.addEventListener('click', () => { els.input.value = q; if (hasKey()) send(); else updateKeyUi(false); });
        chips.appendChild(b);
      });
      welcome.appendChild(chips);
      box.appendChild(welcome);
    }

    messages.forEach(m => {
      const cls = 'lai-msg ' + (m.role === 'user' ? 'lai-user' : (m.error ? 'lai-ai lai-error' : 'lai-ai'));
      const div = el('div', { class: cls });
      if (m.role === 'user') div.textContent = m.text;
      else div.innerHTML = m.error ? '<p>' + escapeHtml(m.text) + '</p>' : renderMarkdown(m.text);

      if (m.role === 'ai' && !m.error && m.sources && m.sources.length) {
        div.appendChild(el('div', { class: 'lai-gioi-han', role: 'note', text: canhBaoHieuLuc(m.ngayTra) }));
      }

      if (m.role === 'ai' && m.sources && m.sources.length) {
        const src = el('div', { class: 'lai-sources' });
        src.appendChild(el('span', { class: 'lai-sources-label', text: 'Nguồn tham khảo:' }));
        m.sources.forEach(s => {
          src.appendChild(isSafeUrl(s && s.url)
            ? el('a', { class: 'lai-source', href: s.url, text: s.label, title: s.title })
            : el('span', { class: 'lai-source', text: s && s.label, title: s && s.title }));
        });
        div.appendChild(src);
      }
      box.appendChild(div);
    });

    if (sending) {
      box.appendChild(el('div', { class: 'lai-msg lai-ai lai-typing', text: 'Đang tra cứu và soạn câu trả lời…' }));
    }
    box.scrollTop = box.scrollHeight;
  }

  function updateKeyUi(forceShow) {
    const bat = aiDaBat();
    const show = bat && (forceShow || !hasKey());
    els.batbox.style.display = bat ? 'none' : 'block';
    els.keybox.style.display = show ? 'block' : 'none';
    els.messages.style.display = !bat || show ? 'none' : '';
    els.footer.style.display = !bat || show ? 'none' : '';
    if (show) els.keyInput.focus();
  }

  /** S8: tắt AI — xoá cờ bật và khóa của phiên; khung trở về trạng thái tắt. */
  function tatAi() {
    store.session.del(BAT_AI_STORAGE);
    store.session.del(KEY_STORAGE);
    store.session.del(OR_KEY_STORAGE);
    if (els.batTick) els.batTick.checked = false;
    if (els.keyInput) els.keyInput.value = '';
    updateKeyUi(false);
  }

  function setOpen(open) {
    els.panel.classList.toggle('open', open);
    els.btn.classList.toggle('open', open);
    try { store.session.set(OPEN_STORAGE, open ? '1' : '0'); } catch (e) { /* ignore */ }
    if (open) {
      updateKeyUi(false);
      renderMessages();
      if (hasKey()) els.input.focus();
    }
  }

  function shortLabel(doc_id, title) {
    const m = (title || '').match(/^(Điều\s+\d+[a-z]?)/i);
    return (m ? m[1] : (title || '').slice(0, 24)) + ' · ' + doc_id;
  }

  async function send() {
    if (sending) return;
    const question = els.input.value.trim();
    if (!question) return;
    const provider = getProvider();
    const apiKey = aiDaBat() ? khoaPhien(provider) : null;
    if (!apiKey) { updateKeyUi(true); return; } // AI tắt hoặc chưa có khóa của phiên: không gửi gì

    els.input.value = '';
    // short follow-ups ("còn ... thì sao?") borrow the previous question for retrieval
    const retrievalQuery = tokenize(stripVN(question)).length < 4 ? (lastUserQuestion() + ' ' + question) : question;
    const history = buildHistory();
    messages.push({ role: 'user', text: question });
    sending = true;
    renderMessages();

    const base = getBase();
    // B5: chỉ mục ô tìm nạp khi cần (không nạp sẵn trên trang)
    try { if (typeof window !== 'undefined' && window.__napChiMucTimKiem) await window.__napChiMucTimKiem(); } catch (e) { /* báo khi không tìm thấy */ }
    // N2: lõi chung (ô «Tìm Điều» nạp chỉ mục khi cần). K5b (E-K5-01): chưa nạp được thì báo rõ, không gọi AI
    try { if (typeof window !== 'undefined' && window.TimDieuWeb) await window.TimDieuWeb.napChiMuc(document); } catch (e) { /* báo bên dưới */ }
    const hits = retrieveLoiTim(retrievalQuery, ngayHomNay(), TOP_K);
    try {
      if (hits === null) {
        messages.push({ role: 'ai', text: BAO_CHUA_NAP_BO_TIM });
      } else if (!hits.length) {
        messages.push({
          role: 'ai',
          text: 'Tôi chưa tìm thấy quy định liên quan trong các văn bản hiện có. Hãy thử đặt câu hỏi cụ thể hơn (ví dụ nêu tên thủ tục, đối tượng hoặc số Điều).'
        });
      } else {
        const userText =
          'NGỮ CẢNH (các đoạn trích từ văn bản trong hệ thống):\n\n' + buildContext(hits, base) +
          '\n\n=====\nCÂU HỎI CỦA NGƯỜI DÙNG: ' + question;
        let answer;
        if (provider === 'openrouter') {
          const modelId = chonMoHinhOpenRouter(store.local.get(OR_MODEL_STORAGE));
          answer = await askOpenRouter(apiKey, modelId, history, userText);
        } else {
          answer = await askGemini(apiKey, history, userText);
        }
        messages.push({
          role: 'ai',
          text: answer,
          ngayTra: hits[0].ngay,
          sources: hits.map(h => ({
            url: buildUrl(base, h.location),
            label: shortLabel(h.doc_id, h.title),
            title: nhanVanBan(h.doc_id) + ' — ' + h.title
          }))
        });
      }
    } catch (e) {
      messages.push({ role: 'ai', error: true, text: (e && e.message) || 'Đã xảy ra lỗi không xác định.' });
      if (e instanceof ApiError && e.kind === 'key') updateKeyUi(true);
    } finally {
      sending = false;
      saveMessages();
      renderMessages();
      if (els.panel.classList.contains('open') && hasKey()) els.input.focus();
    }
  }

  function buildUi() {
    els.btn = el('button', { id: 'legal-ai-btn', type: 'button', 'aria-label': 'Hỏi trợ lý AI', title: 'Hỏi trợ lý AI về văn bản', text: '💬' });

    const title = el('span', { class: 'lai-title', text: '🤖 Trợ lý Pháp lý AI' });
    const keyBtn = el('button', { type: 'button', class: 'lai-icon-btn', title: 'Cài đặt API key', 'aria-label': 'Cài đặt API key', text: '⚙' });
    els.tatBtn = el('button', { type: 'button', class: 'lai-icon-btn lai-tat-ai', title: 'Tắt AI (xoá khóa của phiên)', 'aria-label': 'Tắt AI', text: '⏻' });
    const clearBtn = el('button', { type: 'button', class: 'lai-icon-btn', title: 'Xoá cuộc trò chuyện', 'aria-label': 'Xoá cuộc trò chuyện', text: '🗑' });
    const closeBtn = el('button', { type: 'button', class: 'lai-icon-btn', title: 'Đóng', 'aria-label': 'Đóng', text: '✕' });
    const header = el('div', { class: 'lai-header' }, [title, els.tatBtn, keyBtn, clearBtn, closeBtn]);

    els.messages = el('div', { class: 'lai-messages', 'aria-live': 'polite' });
    els.warning = el('div', { class: 'lai-canh-bao', role: 'note', text: CANH_BAO_DU_AN });

    // S8: AI tắt sẵn. Bật là thao tác chủ động: tick «đã đọc cảnh báo» rồi bấm bật (QD-HT-04, E-GD1-05).
    els.batTick = el('input', { type: 'checkbox', class: 'lai-bat-tick', id: 'lai-bat-tick' });
    els.batBtn = el('button', { type: 'button', class: 'lai-btn lai-btn-primary lai-bat-btn', text: 'Bật AI cho phiên này' });
    els.batMsg = el('div', { class: 'lai-key-msg' });
    els.batbox = el('div', { class: 'lai-batbox' }, [
      el('p', { class: 'lai-bat-trang-thai', text: 'Trợ lý AI đang tắt: trang không gửi gì ra mạng. Tra cứu, tìm kiếm văn bản vẫn chạy offline.' }),
      el('label', { class: 'lai-bat-nhan', for: 'lai-bat-tick' }, [els.batTick,
        el('span', { text: ' Tôi đã đọc cảnh báo ở trên: không nhập thông tin dự án; câu hỏi sẽ được gửi tới máy chủ AI bên ngoài.' })]),
      el('div', { class: 'lai-key-actions' }, [els.batBtn]),
      els.batMsg
    ]);

    els.providerSelect = el('select', { class: 'lai-select' }, [
      el('option', { value: 'gemini', text: 'Google Gemini (Mặc định)' }),
      el('option', { value: 'openrouter', text: 'OpenRouter (Nhiều model)' })
    ]);
    
    els.providerDesc = el('p', { html: '', style: 'margin-bottom: 8px;' });
    els.keyInput = el('input', { type: 'password', class: 'lai-key-input', placeholder: 'API key…', autocomplete: 'off', spellcheck: 'false' });
    els.orModelSelect = el('select', { class: 'lai-select', style: 'margin-top: 8px; display: none;' },
      OR_MODELS.map(m => el('option', { value: m[0], text: m[1] })));

    const saveBtn = el('button', { type: 'button', class: 'lai-btn lai-btn-primary', text: 'Lưu cài đặt' });
    const delKeyBtn = el('button', { type: 'button', class: 'lai-btn', text: 'Xoá key' });
    els.keyMsg = el('div', { class: 'lai-key-msg' });
    
    els.keybox = el('div', { class: 'lai-keybox' }, [
      el('label', { class: 'lai-form-label', text: 'Nền tảng API:' }),
      els.providerSelect,
      els.providerDesc,
      els.keyInput,
      els.orModelSelect,
      el('div', { class: 'lai-key-actions' }, [saveBtn, delKeyBtn]),
      els.keyMsg,
      el('p', { class: 'lai-key-note', text: 'Key chỉ giữ trong phiên này (sessionStorage, đóng thẻ là mất) và chỉ được gửi tới máy chủ tương ứng khi đặt câu hỏi.' })
    ]);

    const updateProviderUi = () => {
      const p = els.providerSelect.value;
      if (p === 'openrouter') {
        els.providerDesc.innerHTML = 'Nhập <strong>OpenRouter API key</strong>. Lấy tại <a href="https://openrouter.ai/keys" target="_blank" rel="noopener noreferrer">openrouter.ai</a>.';
        els.keyInput.placeholder = 'Dán OpenRouter API key...';
        els.orModelSelect.style.display = 'block';
        
        els.orModelSelect.value = chonMoHinhOpenRouter(store.local.get(OR_MODEL_STORAGE));
        els.keyInput.value = store.session.get(OR_KEY_STORAGE) || '';
      } else {
        els.providerDesc.innerHTML = 'Nhập <strong>Gemini API key</strong>. Lấy tại <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">aistudio.google.com</a>.';
        els.keyInput.placeholder = 'Dán Gemini API key...';
        els.orModelSelect.style.display = 'none';
        els.keyInput.value = store.session.get(KEY_STORAGE) || '';
      }
      els.keyMsg.textContent = '';
    };

    els.providerSelect.addEventListener('change', () => {
      store.local.set(PROVIDER_STORAGE, els.providerSelect.value);
      updateProviderUi();
    });
    
    // Set initial state
    els.providerSelect.value = getProvider();
    updateProviderUi();

    els.input = el('textarea', { class: 'lai-input', rows: '2', placeholder: 'Nhập câu hỏi… (Enter để gửi, Shift+Enter xuống dòng)' });
    const sendBtn = el('button', { type: 'button', class: 'lai-btn lai-btn-primary lai-send', text: 'Gửi' });
    els.footer = el('div', { class: 'lai-footer' }, [els.input, sendBtn]);

    els.panel = el('div', { id: 'legal-ai-panel', role: 'dialog', 'aria-label': 'Trợ lý Pháp lý AI' }, [header, els.warning, els.messages, els.batbox, els.keybox, els.footer]);

    document.body.appendChild(els.btn);
    document.body.appendChild(els.panel);

    els.btn.addEventListener('click', () => setOpen(!els.panel.classList.contains('open')));
    closeBtn.addEventListener('click', () => setOpen(false));
    keyBtn.addEventListener('click', () => updateKeyUi(true));
    els.tatBtn.addEventListener('click', tatAi);
    els.batBtn.addEventListener('click', () => {
      if (!els.batTick.checked) {
        els.batMsg.textContent = 'Hãy đánh dấu ô «Tôi đã đọc cảnh báo» trước khi bật AI.';
        return;
      }
      store.session.set(BAT_AI_STORAGE, '1');
      els.batMsg.textContent = '';
      updateKeyUi(false);
      renderMessages();
    });
    clearBtn.addEventListener('click', () => { messages = []; saveMessages(); renderMessages(); });
    sendBtn.addEventListener('click', send);

    els.input.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
    });
    els.panel.addEventListener('keydown', e => { if (e.key === 'Escape') setOpen(false); });

    const saveKey = () => {
      const v = els.keyInput.value.trim();
      const p = els.providerSelect.value;
      if (!v) { els.keyMsg.textContent = 'Vui lòng dán API key.'; return; }
      
      if (!aiDaBat()) { updateKeyUi(false); return; } // chưa bật AI thì không nhận khóa
      store.local.set(PROVIDER_STORAGE, p);
      if (p === 'openrouter') {
        store.session.set(OR_KEY_STORAGE, v);
        store.local.set(OR_MODEL_STORAGE, chonMoHinhOpenRouter(els.orModelSelect.value));
      } else {
        store.session.set(KEY_STORAGE, v);
      }
      
      els.keyMsg.textContent = '';
      updateKeyUi(false);
      renderMessages();
      els.input.focus();
    };
    saveBtn.addEventListener('click', saveKey);
    els.keyInput.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); saveKey(); } });
    
    delKeyBtn.addEventListener('click', () => {
      const p = els.providerSelect.value;
      if (p === 'openrouter') {
        store.session.del(OR_KEY_STORAGE);
      } else {
        store.session.del(KEY_STORAGE);
        store.local.del(MODEL_STORAGE);
      }
      els.keyInput.value = '';
      els.keyMsg.textContent = 'Đã xoá key cho ' + (p === 'openrouter' ? 'OpenRouter' : 'Gemini') + '.';
      updateKeyUi(true);
    });
  }

  function init() {
    if (document.getElementById('legal-ai-btn')) return;
    // S8: khóa API kiểu cũ lưu lâu dài trong localStorage → xoá; từ nay khóa chỉ giữ trong phiên.
    store.local.del(KEY_STORAGE);
    store.local.del(OR_KEY_STORAGE);
    loadMessages();
    buildUi();
    let wasOpen = false;
    try { wasOpen = store.session.get(OPEN_STORAGE) === '1'; } catch (e) { /* ignore */ }
    if (wasOpen) setOpen(true);
  }

  // ── Exports & bootstrap ──────────────────────────────────────────────────
  const api = { stripVN, extractQuery, retrieveLoiTim, BAO_CHUA_NAP_BO_TIM, buildContext, buildUrl, renderMarkdown, isSafeUrl, classifyHttpError, systemPrompt, loiChao, nhanVanBan, nhanRaVanBan, CANH_BAO_DU_AN,
    OR_MODELS, chonMoHinhOpenRouter, GIOI_HAN_HIEU_LUC };
  if (typeof window !== 'undefined') window.LegalAI = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
  }
})();
