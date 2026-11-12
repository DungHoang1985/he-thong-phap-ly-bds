/**
 * legal_ai.js — AI chat assistant for the offline Legal Portal (Step 1: engine + UI logic)
 *
 * Flow:
 *   question → local retrieval (top-K provisions from window.__SEARCH_INDEX__)
 *            → Gemini API (key supplied by the user, stored in localStorage)
 *            → Markdown answer whose citations are hyperlinks into this portal.
 *
 * Notes:
 *  - Works under file:// (no workers, no fetch of local files). Only the Gemini call needs internet.
 *  - The API key lives in localStorage ('gemini_api_key'); it is only ever sent to Google.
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

  // Đ1: trợ lý chỉ đọc nguyên văn ban hành; dòng này do mã gắn vào mọi câu trả lời, không phụ thuộc mô hình.
  const GIOI_HAN_HIEU_LUC =
    'ℹ Trợ lý không kiểm tình trạng hiệu lực, sửa đổi, bãi bỏ: đoạn trích là nguyên văn khi ban hành. ' +
    'Cần kiểm tra hiệu lực tại ngày áp dụng (hỏi Claude theo Sổ tay) trước khi dùng.';

  const TOP_K = 8;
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
      'Nguồn là nguyên văn khi ban hành, không kèm tình trạng hiệu lực hay sửa đổi: không khẳng định một quy định đang có hiệu lực; nếu các nguồn mâu thuẫn hoặc có văn bản sửa đổi, nêu rõ và để người dùng kiểm tra.',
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

  function isSafeUrl(url) {
    return !/^\s*(javascript|data|vbscript):/i.test(url || '');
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

  function scoreEntry(d, q) {
    let titleScore = 0;
    let textScore = 0;
    let matched = 0;

    for (const t of q.tokens) {
      const re = wordRegex(t);
      let hit = false;
      if (re.test(d.nt)) { titleScore += 30; hit = true; }
      const c = (d.nx.match(wordRegex(t)) || []).length;
      if (c) { textScore += Math.min(c, 5) * 3 + 5; hit = true; }
      if (hit) matched++;
    }
    if (!matched) return 0;
    if (matched < Math.ceil(q.tokens.length / 3)) return 0;

    for (const b of q.bigrams) {
      if (d.nt.indexOf(b) !== -1) titleScore += 40;
      if (d.nx.indexOf(b) !== -1) textScore += 15;
    }

    let score = titleScore + textScore / Math.log2(2 + d.nx.length / 1500);
    score += (matched / q.tokens.length) * 60;

    // Đ2: văn bản được gọi tên trong câu hỏi được ưu tiên; "Điều N" của đúng văn bản đó đứng trên "Điều N" của
    // các văn bản khác.
    const dungVanBan = q.docHints.has(d.doc_id);
    for (const ref of q.dieuRefs) {
      if (new RegExp('^dieu\\s+' + ref + '(?![a-z0-9])').test(d.nt)) score += dungVanBan ? 500 : 200;
    }
    if (dungVanBan) score += 60;
    return score;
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

  function retrieve(question, limit) {
    const q = extractQuery(question);
    if (!q.tokens.length) return [];
    const scored = [];
    for (const d of getIndex()) {
      const s = scoreEntry(d, q);
      if (s > 0) scored.push({ d, s });
    }
    scored.sort((a, b) => b.s - a.s);
    return scored.slice(0, limit || TOP_K).map(x => ({
      doc_id: x.d.doc_id,
      location: x.d.location,
      title: x.d.title,
      score: x.s,
      text: excerpt(x.d, q)
    }));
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
      const external = /^https?:/i.test(url);
      return '<a class="lai-link" href="' + url + '"' +
        (external ? ' target="_blank" rel="noopener noreferrer"' : '') + '>' + text + '</a>';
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
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + apiKey,
          'HTTP-Referer': typeof window !== 'undefined' ? window.location.href : '',
          'X-Title': 'Legal Portal AI'
        },
        signal: ctrl.signal,
        body: JSON.stringify({
          model: chonMoHinhOpenRouter(modelId),
          messages: msgs,
          temperature: 0.2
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
  function hasKey() { return !!store.local.get(getProvider() === 'openrouter' ? OR_KEY_STORAGE : KEY_STORAGE); }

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
        b.addEventListener('click', () => { els.input.value = q; send(); });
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
        div.appendChild(el('div', { class: 'lai-gioi-han', role: 'note', text: GIOI_HAN_HIEU_LUC }));
      }

      if (m.role === 'ai' && m.sources && m.sources.length) {
        const src = el('div', { class: 'lai-sources' });
        src.appendChild(el('span', { class: 'lai-sources-label', text: 'Nguồn tham khảo:' }));
        m.sources.forEach(s => {
          src.appendChild(el('a', { class: 'lai-source', href: s.url, text: s.label, title: s.title }));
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
    const show = forceShow || !hasKey();
    els.keybox.style.display = show ? 'block' : 'none';
    els.messages.style.display = show ? 'none' : '';
    els.footer.style.display = show ? 'none' : '';
    if (show) els.keyInput.focus();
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
    const apiKey = store.local.get(provider === 'openrouter' ? OR_KEY_STORAGE : KEY_STORAGE);
    if (!apiKey) { updateKeyUi(true); return; }

    els.input.value = '';
    // short follow-ups ("còn ... thì sao?") borrow the previous question for retrieval
    const retrievalQuery = tokenize(stripVN(question)).length < 4 ? (lastUserQuestion() + ' ' + question) : question;
    const history = buildHistory();
    messages.push({ role: 'user', text: question });
    sending = true;
    renderMessages();

    const base = getBase();
    const hits = retrieve(retrievalQuery, TOP_K);
    try {
      if (!hits.length) {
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
    const clearBtn = el('button', { type: 'button', class: 'lai-icon-btn', title: 'Xoá cuộc trò chuyện', 'aria-label': 'Xoá cuộc trò chuyện', text: '🗑' });
    const closeBtn = el('button', { type: 'button', class: 'lai-icon-btn', title: 'Đóng', 'aria-label': 'Đóng', text: '✕' });
    const header = el('div', { class: 'lai-header' }, [title, keyBtn, clearBtn, closeBtn]);

    els.messages = el('div', { class: 'lai-messages', 'aria-live': 'polite' });
    els.warning = el('div', { class: 'lai-canh-bao', role: 'note', text: CANH_BAO_DU_AN });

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
      el('p', { class: 'lai-key-note', text: 'Key chỉ lưu trên trình duyệt này (localStorage) và chỉ được gửi tới máy chủ tương ứng khi đặt câu hỏi.' })
    ]);

    const updateProviderUi = () => {
      const p = els.providerSelect.value;
      if (p === 'openrouter') {
        els.providerDesc.innerHTML = 'Nhập <strong>OpenRouter API key</strong>. Lấy tại <a href="https://openrouter.ai/keys" target="_blank" rel="noopener noreferrer">openrouter.ai</a>.';
        els.keyInput.placeholder = 'Dán OpenRouter API key...';
        els.orModelSelect.style.display = 'block';
        
        els.orModelSelect.value = chonMoHinhOpenRouter(store.local.get(OR_MODEL_STORAGE));
        els.keyInput.value = store.local.get(OR_KEY_STORAGE) || '';
      } else {
        els.providerDesc.innerHTML = 'Nhập <strong>Gemini API key</strong>. Lấy tại <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">aistudio.google.com</a>.';
        els.keyInput.placeholder = 'Dán Gemini API key...';
        els.orModelSelect.style.display = 'none';
        els.keyInput.value = store.local.get(KEY_STORAGE) || '';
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

    els.panel = el('div', { id: 'legal-ai-panel', role: 'dialog', 'aria-label': 'Trợ lý Pháp lý AI' }, [header, els.warning, els.messages, els.keybox, els.footer]);

    document.body.appendChild(els.btn);
    document.body.appendChild(els.panel);

    els.btn.addEventListener('click', () => setOpen(!els.panel.classList.contains('open')));
    closeBtn.addEventListener('click', () => setOpen(false));
    keyBtn.addEventListener('click', () => updateKeyUi(true));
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
      
      store.local.set(PROVIDER_STORAGE, p);
      if (p === 'openrouter') {
        store.local.set(OR_KEY_STORAGE, v);
        store.local.set(OR_MODEL_STORAGE, chonMoHinhOpenRouter(els.orModelSelect.value));
      } else {
        store.local.set(KEY_STORAGE, v);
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
        store.local.del(OR_KEY_STORAGE);
      } else {
        store.local.del(KEY_STORAGE);
        store.local.del(MODEL_STORAGE);
      }
      els.keyInput.value = '';
      els.keyMsg.textContent = 'Đã xoá key cho ' + (p === 'openrouter' ? 'OpenRouter' : 'Gemini') + '.';
      updateKeyUi(true);
    });
  }

  function init() {
    if (document.getElementById('legal-ai-btn')) return;
    loadMessages();
    buildUi();
    let wasOpen = false;
    try { wasOpen = store.session.get(OPEN_STORAGE) === '1'; } catch (e) { /* ignore */ }
    if (wasOpen) setOpen(true);
  }

  // ── Exports & bootstrap ──────────────────────────────────────────────────
  const api = { stripVN, extractQuery, retrieve, buildContext, buildUrl, renderMarkdown, isSafeUrl, classifyHttpError, systemPrompt, loiChao, nhanVanBan, nhanRaVanBan, CANH_BAO_DU_AN,
    OR_MODELS, chonMoHinhOpenRouter, GIOI_HAN_HIEU_LUC };
  if (typeof window !== 'undefined') window.LegalAI = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
  }
})();
