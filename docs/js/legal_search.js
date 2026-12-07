/**
 * legal_search.js — Offline Full-Text Legal Search Engine & Responsive Modal UI
 *
 * Implements:
 * 1. Pure in-page main-thread full-text search under file:// protocol (no Workers, no fetch).
 * 2. 1:1 NFC Vietnamese diacritic normalization ('uu dai dau tu' <-> 'ưu đãi đầu tư').
 * 3. Multi-tier legal ranking formula:
 *    - Specific Article pattern (/^dieu\s+(\d+)/): +10,000 points.
 *    - Document precedence bonus: from index table `van_ban[].diem_cong` (data/config/uu_tien_tim.json).
 *    - Exact title phrase match: +3,000 points.
 *    - Title all tokens match: +1,500 points.
 *    - Exact text phrase match: +200 points.
 *    - Text all tokens match: +100 points.
 *    - Term frequency bonus in text.
 * 4. Ultra-responsive modal UI (<200ms latency), Ctrl+K & '/' hotkeys, snippet preview with <mark>,
 *    keyboard arrow navigation, and cross-document anchor jumping.
 */

(function () {
  'use strict';

  // ── 1. Vietnamese Diacritic Normalization (1:1 Character Length in NFC) ────
  const VN_CHAR_MAP = {
    'à':'a','á':'a','ả':'a','ã':'a','ạ':'a','ă':'a','ằ':'a','ắ':'a','ẳ':'a','ẵ':'a','ặ':'a',
    'â':'a','ầ':'a','ấ':'a','ẩ':'a','ẫ':'a','ậ':'a',
    'è':'e','é':'e','ẻ':'e','ẽ':'e','ẹ':'e','ê':'e','ề':'e','ế':'e','ể':'e','ễ':'e','ệ':'e',
    'ì':'i','í':'i','ỉ':'i','ĩ':'i','ị':'i',
    'ò':'o','ó':'o','ỏ':'o','õ':'o','ọ':'o','ô':'o','ồ':'o','ố':'o','ổ':'o','ỗ':'o','ộ':'o',
    'ơ':'o','ờ':'o','ớ':'o','ở':'o','ỡ':'o','ợ':'o',
    'ù':'u','ú':'u','ủ':'u','ũ':'u','ụ':'u','ư':'u','ừ':'u','ứ':'u','ử':'u','ữ':'u','ự':'u',
    'ỳ':'y','ý':'y','ỷ':'y','ỹ':'y','ỵ':'y',
    'đ':'d',
    'À':'a','Á':'a','Ả':'a','Ã':'a','Ạ':'a','Ă':'a','Ằ':'a','Ắ':'a','Ẳ':'a','Ẵ':'a','Ặ':'a',
    'Â':'a','Ầ':'a','Ấ':'a','Ẩ':'a','Ẫ':'a','Ậ':'a',
    'È':'e','É':'e','Ẻ':'e','Ẽ':'e','Ẹ':'e','Ê':'e','Ề':'e','Ế':'e','Ể':'e','Ễ':'e','Ệ':'e',
    'Ì':'i','Í':'i','Ỉ':'i','Ĩ':'i','Ị':'i',
    'Ò':'o','Ó':'o','Ỏ':'o','Õ':'o','Ọ':'o','Ô':'o','Ồ':'o','Ố':'o','Ổ':'o','Ỗ':'o','Ộ':'o',
    'Ơ':'o','Ờ':'o','Ớ':'o','Ở':'o','Ỡ':'o','Ợ':'o',
    'Ù':'u','Ú':'u','Ủ':'u','Ũ':'u','Ụ':'u','Ư':'u','Ừ':'u','Ứ':'u','Ử':'u','Ữ':'u','Ự':'u',
    'Ỳ':'y','Ý':'y','Ỷ':'y','Ỹ':'y','Ỵ':'y',
    'Đ':'d'
  };

  function stripVN(str) {
    if (!str) return '';
    const nfc = str.normalize('NFC');
    // Map the characters in blocks and join: same output as appending one character at a
    // time, but the result is a flat string (no chain of concatenations for the engine to
    // flatten during the first search) and every temporary array stays small and short-lived.
    const parts = [];
    for (let start = 0; start < nfc.length; start += 4096) {
      const end = Math.min(nfc.length, start + 4096);
      const block = new Array(end - start);
      for (let i = start; i < end; i++) {
        const ch = nfc[i];
        block[i - start] = VN_CHAR_MAP[ch] || ch.toLowerCase();
      }
      parts.push(block.join(''));
    }
    return parts.length === 1 ? parts[0] : parts.join('');
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // ── 2. Search Index Initialization ─────────────────────────────────────────
  let INDEX_DOCS = [];
  let isIndexed = false;
  let DIEM_CONG = {};   // doc_id -> điểm cộng thứ tự ưu tiên (xem initIndex)
  // Thứ hạng của doc theo location.localeCompare, tính một lần lúc dựng chỉ mục: so hai số
  // cho đúng thứ tự như localeCompare mà không gọi localeCompare ở mỗi lần so khi sắp xếp.
  let LOC_RANK = new Map();

  // Word index over the normalised texts, built once by initIndex():
  //   VOCAB_WORDS[id]    — each distinct whitespace-separated word of all texts;
  //   VOCAB_TEXT         — the same words joined by '\n', VOCAB_START[id] = offset of word id;
  //   VOCAB_POSTINGS[id] — [docIndex, frequency, docIndex, frequency, ...] for word id.
  // A query token never contains whitespace, so each of its occurrences in a text lies
  // inside a single word; counting occurrences word by word gives exactly the count a
  // left-to-right scan of the whole text gives, without rescanning every text per query.
  // Two such indexes are built: TEXT_VOCAB over norm_text and TITLE_VOCAB over norm_title.
  // The title index replaces `normTitle.includes(token)` for every document and token of a
  // query (count > 0 exactly when the token is a substring of the title), which was most of
  // the query time once the library passed a few thousand index entries.
  // Counts of a token depend only on the token and the index: each index keeps the last
  // COUNT_CACHE_MAX of them so a token met again (typing, repeated words across queries) is
  // not rescanned. Cached arrays are only read by searchIndex, never written.
  const COUNT_CACHE_MAX = 256;
  let TEXT_VOCAB = null;
  let TITLE_VOCAB = null;

  function buildWordIndex(field) {
    const wordId = new Map();
    const words = [];
    const postings = [];
    for (let d = 0; d < INDEX_DOCS.length; d++) {
      const freq = new Map();
      const wordRe = /\S+/g;
      let m;
      while ((m = wordRe.exec(INDEX_DOCS[d][field])) !== null) {
        freq.set(m[0], (freq.get(m[0]) || 0) + 1);
      }
      for (const [w, f] of freq) {
        let id = wordId.get(w);
        if (id === undefined) {
          id = words.length;
          wordId.set(w, id);
          words.push(w);
          postings.push([]);
        }
        postings[id].push(d, f);
      }
    }
    const start = new Array(words.length);
    let offset = 0;
    for (let id = 0; id < words.length; id++) {
      start[id] = offset;
      offset += words[id].length + 1;
    }
    return { words: words, start: start, text: words.join('\n'), postings: postings, cache: new Map() };
  }

  // Id of the word of `vocab` that contains offset `pos` of vocab.text (binary search).
  function wordAt(vocab, pos) {
    const start = vocab.start;
    let lo = 0;
    let hi = start.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (start[mid] <= pos) lo = mid; else hi = mid - 1;
    }
    return lo;
  }

  // Number of non-overlapping occurrences of `tok` (no whitespace) in each document field,
  // as the left-to-right scan `text.indexOf(tok, previous + tok.length)` would count them.
  function countIn(vocab, tok) {
    const cached = vocab.cache.get(tok);
    if (cached !== undefined) return cached;
    const counts = scanCounts(vocab, tok);
    if (vocab.cache.size >= COUNT_CACHE_MAX) vocab.cache.delete(vocab.cache.keys().next().value);
    vocab.cache.set(tok, counts);
    return counts;
  }

  function countInTexts(tok) { return countIn(TEXT_VOCAB, tok); }
  function countInTitles(tok) { return countIn(TITLE_VOCAB, tok); }

  function scanCounts(vocab, tok) {
    const counts = new Int32Array(INDEX_DOCS.length);
    let pos = vocab.text.indexOf(tok);
    while (pos !== -1) {
      const id = wordAt(vocab, pos);
      const word = vocab.words[id];
      let inWord = 0;
      let p = word.indexOf(tok);
      while (p !== -1) {
        inWord++;
        p = word.indexOf(tok, p + tok.length);
      }
      const postings = vocab.postings[id];
      for (let k = 0; k < postings.length; k += 2) {
        counts[postings[k]] += inWord * postings[k + 1];
      }
      pos = vocab.text.indexOf(tok, vocab.start[id] + word.length + 1);
    }
    return counts;
  }

  function tenTepTrang(p) {
    return String(p || '').split('#')[0].split('?')[0].split('/').pop();
  }

  function initIndex() {
    if (isIndexed) return;
    const raw = (window.__SEARCH_INDEX__ && window.__SEARCH_INDEX__.docs) || [];
    INDEX_DOCS = raw.map(doc => {
      const loc = doc.location || '';
      let docId = doc.doc_id;
      if (!docId) {
        // K5: mã văn bản lấy từ tên tệp trang (<mã>.html), không ghi cứng 3 văn bản của Project 7
        const m = /(?:^|\/)([A-Za-z]+\d+-\d{4}-[A-Za-z0-9]+)\.html/.exec(loc);
        docId = m ? m[1] : 'PORTAL';
      }
      const title = doc.title || '';
      const text = doc.text || '';
      return {
        location: loc,
        doc_id: docId,
        title: title,
        text: text,
        norm_title: stripVN(title),
        norm_text: stripVN(text)
      };
    });
    // K5b: điểm cộng thứ tự ưu tiên lấy từ bảng `van_ban` của chỉ mục (trường diem_cong, sinh từ
    // data/config/uu_tien_tim.json lúc dựng) — không ghi cứng văn bản nào trong mã.
    DIEM_CONG = {};
    const bang = (window.__SEARCH_INDEX__ && window.__SEARCH_INDEX__.van_ban) || [];
    bang.forEach(v => { if (v && v.doc_id && v.diem_cong > 0) DIEM_CONG[v.doc_id] = v.diem_cong; });
    TEXT_VOCAB = buildWordIndex('norm_text');
    TITLE_VOCAB = buildWordIndex('norm_title');
    LOC_RANK = new Map();
    const theoViTri = INDEX_DOCS.slice().sort((a, b) => a.location.localeCompare(b.location));
    for (let k = 0, hang = 0; k < theoViTri.length; k++) {
      if (k > 0 && theoViTri[k - 1].location.localeCompare(theoViTri[k].location) !== 0) hang = k;
      LOC_RANK.set(theoViTri[k], hang);
    }
    if (INDEX_DOCS.length > 0) {
      isIndexed = true;
    }
  }

  // ── 3. Multi-tier Scoring & Ranking Engine ─────────────────────────────────
  function searchIndex(query, limit = 25) {
    initIndex();
    const qNorm = stripVN(query).trim().replace(/\s+/g, ' ');
    if (!qNorm) return [];
    const qTokens = qNorm.split(/\s+/).filter(Boolean);
    if (qTokens.length === 0) return [];
    const nTokens = qTokens.length;

    // Distinct tokens, each with the number of times it occurs in the query. Every tier
    // scores a repeated token exactly like its first occurrence, so scanning a distinct
    // token once and multiplying by its weight gives the same score as scanning it once
    // per occurrence ('dieu dieu ... dieu 14' used to rescan every text 50 times).
    const uniqTokens = [];
    const tokenWeight = [];
    const tokenSlot = new Map();
    for (let j = 0; j < nTokens; j++) {
      const slot = tokenSlot.get(qTokens[j]);
      if (slot === undefined) {
        tokenSlot.set(qTokens[j], uniqTokens.length);
        uniqTokens.push(qTokens[j]);
        tokenWeight.push(1);
      } else {
        tokenWeight[slot]++;
      }
    }
    const nUniq = uniqTokens.length;

    const dieuMatch = qNorm.match(/^(?:dieu|điều)\s+(\d+)/);
    const targetDieu = dieuMatch ? String(parseInt(dieuMatch[1], 10)) : null;
    // The article patterns depend only on the query: build them once, not once per document.
    const reStart = targetDieu ? new RegExp(`^dieu\\s+${targetDieu}(?:[\\.\\s:]|$)`) : null;
    const reWord = targetDieu ? new RegExp(`\\bdieu\\s+${targetDieu}\\b`) : null;

    // Occurrence count of each distinct token in every document text (word index lookup).
    const textCounts = uniqTokens.map(countInTexts);
    const titleCounts = uniqTokens.map(countInTitles);
    const scored = [];
    const canPhrase = [];  // canPhrase[k]: scored[k] may still get the Tier 4 phrase bonus
    for (let i = 0; i < INDEX_DOCS.length; i++) {
      const doc = INDEX_DOCS[i];
      const normTitle = doc.norm_title;
      let score = 0;

      // Legal Document Hierarchy Precedence Boost:
      // Điểm cộng của văn bản lấy từ dữ liệu chỉ mục (data/config/uu_tien_tim.json).
      const docBoost = DIEM_CONG[doc.doc_id] || 0;

      // Tier 1: Target Article regex boost (+10,000 / +5,000)
      let isTargetMatch = false;
      if (targetDieu) {
        if (reStart.test(normTitle)) {
          score += 10000 + docBoost;
          isTargetMatch = true;
        } else if (reWord.test(normTitle)) {
          score += 5000 + docBoost;
          isTargetMatch = true;
        }
        // An article query only returns documents whose title names that article.
        if (!isTargetMatch) continue;
      }

      let textMatches = 0;
      for (let j = 0; j < nUniq; j++) {
        if (textCounts[j][i] > 0) textMatches += tokenWeight[j];
      }

      // Tier 3: Title token coverage (+1,500)
      let titleMatches = 0;
      for (let j = 0; j < nUniq; j++) {
        if (titleCounts[j][i] > 0) titleMatches += tokenWeight[j];
      }
      // A keyword query only returns documents whose title or text contains every token
      // (checked before the phrase tiers: a dropped document needs no phrase scan).
      if (!targetDieu && titleMatches !== nTokens && textMatches !== nTokens) continue;
      if (titleMatches === nTokens) {
        score += 1500;
      } else {
        score += titleMatches * 200;
      }

      // Tier 2: Title exact phrase match (+3,000). Every token is a substring of the phrase,
      // so the phrase can only occur in a title that contains every token.
      if (titleMatches === nTokens && normTitle.includes(qNorm)) {
        score += 3000 + docBoost;
      }

      // Tier 4: Text exact phrase match (+200) is added after the loop (see below). Every token
      // is a substring of the phrase, so the phrase can only occur in a text with every token.

      // Tier 5: Text token coverage (+100)
      if (textMatches === nTokens) {
        score += 100;
      } else {
        score += textMatches * 10;
      }

      // Tier 6: Term frequency in text (capped at 20 occurrences per token)
      for (let j = 0; j < nUniq; j++) {
        score += Math.min(textCounts[j][i], 20) * 2 * tokenWeight[j];
      }

      const matchedAll = (titleMatches === nTokens) || (textMatches === nTokens);
      // The phrase bonus never decides admission: an article match already scores >= 5000 and a
      // document matching every token already scores >= 100 (Tier 5) or 1500 (Tier 3).
      if (targetDieu) {
        if (isTargetMatch && score >= 5000) {
          scored.push({ score, doc });
          canPhrase.push(textMatches === nTokens);
        }
      } else if (!targetDieu && matchedAll && score > 50) {
        scored.push({ score, doc });
        canPhrase.push(textMatches === nTokens);
      }
    }

    // Tier 4 (+200), scanning the text only where it can change the first `limit` results.
    // cut = the limit-th best score before the bonus; the bonus only raises scores, so at least
    // `limit` results end at >= cut, and a result with score + 200 < cut stays below all of them.
    let cut = -Infinity;
    if (scored.length > limit) {
      const s = scored.map(r => r.score).sort((a, b) => b - a);
      cut = s[limit - 1];
    }
    for (let k = 0; k < scored.length; k++) {
      if (canPhrase[k] && scored[k].score + 200 >= cut && scored[k].doc.norm_text.includes(qNorm)) {
        scored[k].score += 200;
      }
    }

    // Sort by score DESC, tie-break by document priority
    scored.sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      const rA = DIEM_CONG[a.doc.doc_id] || 0;
      const rB = DIEM_CONG[b.doc.doc_id] || 0;
      if (rB !== rA) return rB - rA;
      return LOC_RANK.get(a.doc) - LOC_RANK.get(b.doc);
    });

    return scored.slice(0, limit);
  }

  // ── 4. Snippet Preview with 1:1 Character <mark> Highlighting ──────────────
  function highlightMatches(origStr, normStr, tokens) {
    if (!origStr) return '';
    const ranges = [];
    for (let i = 0; i < tokens.length; i++) {
      const tok = tokens[i];
      if (!tok) continue;
      let pos = 0;
      while ((pos = normStr.indexOf(tok, pos)) !== -1) {
        ranges.push([pos, pos + tok.length]);
        pos += tok.length;
      }
    }
    if (ranges.length === 0) return escapeHtml(origStr);

    // Merge overlapping highlight spans
    ranges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
    const merged = [ranges[0]];
    for (let i = 1; i < ranges.length; i++) {
      const prev = merged[merged.length - 1];
      const curr = ranges[i];
      if (curr[0] <= prev[1]) {
        prev[1] = Math.max(prev[1], curr[1]);
      } else {
        merged.push(curr);
      }
    }

    let out = '';
    let cursor = 0;
    for (let i = 0; i < merged.length; i++) {
      const [start, end] = merged[i];
      if (start > cursor) {
        out += escapeHtml(origStr.substring(cursor, start));
      }
      out += `<mark>${escapeHtml(origStr.substring(start, end))}</mark>`;
      cursor = Math.max(cursor, end);
    }
    if (cursor < origStr.length) {
      out += escapeHtml(origStr.substring(cursor));
    }
    return out;
  }

  function extractSnippet(origText, normText, qNorm, qTokens) {
    if (!origText) return '';
    let matchIdx = normText.indexOf(qNorm);
    let matchLen = qNorm.length;
    if (matchIdx === -1 && qTokens.length > 0) {
      for (let i = 0; i < qTokens.length; i++) {
        const idx = normText.indexOf(qTokens[i]);
        if (idx !== -1) {
          matchIdx = idx;
          matchLen = qTokens[i].length;
          break;
        }
      }
    }
    if (matchIdx === -1) matchIdx = 0;

    let start = Math.max(0, matchIdx - 65);
    if (start > 0) {
      const spaceBefore = origText.indexOf(' ', start);
      if (spaceBefore !== -1 && spaceBefore < matchIdx) {
        start = spaceBefore + 1;
      }
    }
    let end = Math.min(origText.length, matchIdx + matchLen + 115);
    if (end < origText.length) {
      const spaceAfter = origText.lastIndexOf(' ', end);
      if (spaceAfter > matchIdx + matchLen) {
        end = spaceAfter;
      }
    }

    const snippetOrig = origText.substring(start, end);
    const snippetNorm = normText.substring(start, end);

    const highlighted = highlightMatches(snippetOrig, snippetNorm, qTokens);
    const prefix = start > 0 ? '...' : '';
    const suffix = end < origText.length ? '...' : '';
    return `${prefix}${highlighted}${suffix}`;
  }

  // ── 5. Cross-Document URL Resolution (file:// compatible) ─────────────────
  // Gốc cổng tính từ trang đang mở: MkDocs ghi sẵn trong từng trang (#__config.base: '.', '..', '../..'), cùng cách
  // docs/js/legal_ai.js đang làm. Trước K1 (lỗi S6, 12/11/2026) hàm chỉ dò chuỗi "/luat-dau-tu/" trong địa chỉ nên
  // tìm từ trang chủ đề (chu-de/…) trả liên kết hỏng "chu-de/luat-dau-tu/…".
  function getBase() {
    try {
      const el = document.getElementById('__config');
      if (el) {
        const b = JSON.parse(el.textContent).base;
        if (typeof b === 'string') return b === '' ? '.' : b;
      }
    } catch (_) { /* dùng cách dự phòng bên dưới */ }
    // Dự phòng khi trang không có #__config: trang văn bản nằm trong luat-dau-tu/
    const p = (window.location && window.location.pathname) ? window.location.pathname.replace(/\\/g, '/') : '';
    return p.includes('/luat-dau-tu/') ? '..' : '.';
  }

  function resolveResultUrl(targetLoc) {
    const base = getBase();
    if (base === '.') return targetLoc;
    // Thư mục của trang đang mở, tính từ gốc cổng (số cấp '..' của base): đích cùng thư mục thì chỉ cần tên tệp
    const soCap = base.split('/').filter(function (x) { return x === '..'; }).length;
    const currentPath = (window.location && window.location.pathname) ? window.location.pathname.replace(/\\/g, '/') : '';
    const thuMuc = soCap > 0 ? currentPath.split('/').slice(0, -1).slice(-soCap).join('/') : '';
    if (thuMuc && targetLoc.startsWith(thuMuc + '/')) {
      return targetLoc.substring(thuMuc.length + 1);
    }
    return base.replace(/\/+$/, '') + '/' + targetLoc;
  }

  // N2 (K3b): nhãn văn bản lấy từ bảng `van_ban` của chỉ mục (scripts/render_md.py sinh từ registry) — không ghi
  // tay 3 văn bản của Project 7 ở đây nữa. Bảng chưa nạp thì dùng mã văn bản, không giữ kết quả rỗng.
  let VAN_BAN_THEO_MA = null;
  function vanBan(docId) {
    if (!VAN_BAN_THEO_MA) {
      const ds = (window.__SEARCH_INDEX__ && window.__SEARCH_INDEX__.van_ban) || [];
      if (!ds.length) return null;
      VAN_BAN_THEO_MA = {};
      ds.forEach(v => { VAN_BAN_THEO_MA[v.doc_id] = v; });
    }
    return VAN_BAN_THEO_MA[docId] || null;
  }

  function docBadge(docId) {
    const v = vanBan(docId);
    return (v && v.nhan_ngan) || docId;
  }

  function getDocGroupTitle(docId) {
    if (docId === 'PORTAL') return 'Cổng Tra cứu';
    const v = vanBan(docId);
    return (v && v.nhan) || docId;
  }

  function withHighlightQuery(url, query) {
    if (!query) return url;
    const hashIdx = url.indexOf('#');
    const pathPart = hashIdx !== -1 ? url.substring(0, hashIdx) : url;
    const hashPart = hashIdx !== -1 ? url.substring(hashIdx) : '';
    const delim = pathPart.includes('?') ? '&' : '?';
    return `${pathPart}${delim}highlight=${encodeURIComponent(query.trim())}${hashPart}`;
  }

  // ── 6. UI & Modal Controller ──────────────────────────────────────────────
  let overlayEl = null;
  let modalEl = null;
  let inputEl = null;
  let statusEl = null;
  let resultsEl = null;
  let currentResults = [];
  let selectedIndex = -1;

  function createSearchUI() {
    // 1. Header Trigger Button (Ctrl+K pill) if not present
    let btn = document.getElementById('legal-search-btn');
    if (!btn) {
      btn = document.createElement('button');
      btn.id = 'legal-search-btn';
      btn.type = 'button';
      if (typeof btn.setAttribute === 'function') {
        btn.setAttribute('aria-label', 'Tìm kiếm (Ctrl+K)');
        btn.setAttribute('title', 'Tra cứu toàn văn (Ctrl+K hoặc /)');
      }
      btn.title = 'Tra cứu toàn văn (Ctrl+K hoặc /)';
      btn.innerHTML = `
        <svg class="lsb-icon" viewBox="0 0 24 24" width="16" height="16">
          <path fill="currentColor" d="M9.5 3A6.5 6.5 0 0 1 16 9.5c0 1.61-.59 3.09-1.56 4.23l.27.27h.79l5 5-1.5 1.5-5-5v-.79l-.27-.27A6.52 6.52 0 0 1 9.5 16 6.5 6.5 0 0 1 3 9.5 6.5 6.5 0 0 1 9.5 3m0 2C7 5 5 7 5 9.5S7 14 9.5 14 14 12 14 9.5 12 5 9.5 5"/>
        </svg>
        <span class="lsb-text">Tìm kiếm văn bản...</span>
        <kbd class="lsb-kbd">Ctrl K</kbd>
      `;

      const headerInner = document.querySelector('.md-header__inner');
      if (headerInner) {
        const palette = headerInner.querySelector('[data-md-component="palette"]');
        const search = headerInner.querySelector('[data-md-component="search"]');
        const ref = palette || search;
        if (ref) headerInner.insertBefore(btn, ref);
        else headerInner.appendChild(btn);
      } else {
        document.body.appendChild(btn);
      }
    }
    if (!btn._searchHooked) {
      btn._searchHooked = true;
      btn.addEventListener('click', openModal);
    }

    // 2. Search Modal Overlay if not present
    if (!document.getElementById('legal-search-overlay')) {
      const overlay = document.createElement('div');
      overlay.id = 'legal-search-overlay';
      overlay.innerHTML = `
        <div id="legal-search-modal">
          <div id="legal-search-header">
            <span class="lsh-icon">🔍</span>
            <input type="text" id="legal-search-input" placeholder="Tìm kiếm Điều, Khoản, từ khóa (VD: Điều 14, uu dai dau tu)..." autocomplete="off" spellcheck="false" />
            <button id="legal-search-close" title="Đóng (Esc)">✕</button>
          </div>
          <div id="legal-search-status">Nhập từ khóa để tìm kiếm...</div>
          <div id="legal-search-results"></div>
          <div id="legal-search-footer">
            <span><kbd>↑</kbd> <kbd>↓</kbd> để di chuyển</span>
            <span><kbd>Enter</kbd> để chọn</span>
            <span><kbd>Esc</kbd> để đóng</span>
          </div>
        </div>
      `;
      document.body.appendChild(overlay);
    }

    overlayEl = document.getElementById('legal-search-overlay');
    modalEl = document.getElementById('legal-search-modal');
    inputEl = document.getElementById('legal-search-input');
    statusEl = document.getElementById('legal-search-status');
    resultsEl = document.getElementById('legal-search-results');

    // Close handlers
    const closeBtn = document.getElementById('legal-search-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', closeModal);
    }
    if (overlayEl) {
      overlayEl.addEventListener('click', e => {
        if (e.target === overlayEl) closeModal();
      });
    }

    // Input handler
    if (inputEl) {
      inputEl.addEventListener('input', () => {
        handleSearch(inputEl.value);
      });

      // Keydown inside input
      inputEl.addEventListener('keydown', e => {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          if (currentResults.length > 0) {
            selectedIndex = (selectedIndex + 1) % currentResults.length;
            updateActiveItem();
          }
        } else if (e.key === 'ArrowUp') {
          e.preventDefault();
          if (currentResults.length > 0) {
            selectedIndex = (selectedIndex - 1 + currentResults.length) % currentResults.length;
            updateActiveItem();
          }
        } else if (e.key === 'Enter') {
          e.preventDefault();
          const target = selectedIndex >= 0 ? currentResults[selectedIndex] : currentResults[0];
          if (target) {
            navigateToResult(target);
          }
        } else if (e.key === 'Escape') {
          e.preventDefault();
          closeModal();
        }
      });
    }

    // Intercept clicks on MkDocs default search inputs/buttons to trigger our modal
    document.addEventListener('click', e => {
      const mkSearch = e.target.closest('.md-search, label[for="__search"], .md-search__input');
      if (mkSearch) {
        e.preventDefault();
        e.stopPropagation();
        openModal();
      }
    });
  }

  // B5 (K3b, E-K3-04): chỉ mục KHÔNG nạp sẵn trên trang (4–5 MB mỗi lần mở trang) — nạp khi mở ô tìm lần đầu, bằng
  // thẻ <script> (chạy được dưới file://, không fetch). Chỉ mục đã có sẵn thì mọi việc chạy đồng bộ như trước.
  let dangNapChiMuc = null;

  function gocTrang() {
    try {
      const el = document.getElementById('__config');
      if (el) {
        const b = JSON.parse(el.textContent).base;
        if (typeof b === 'string') return b === '' ? '.' : b;
      }
    } catch (_) { /* tiếp */ }
    return /\/luat-dau-tu\//.test((window.location && window.location.pathname) || '') ? '..' : '.';
  }

  function napChiMuc() {
    if (window.__SEARCH_INDEX__) return Promise.resolve(window.__SEARCH_INDEX__);
    if (dangNapChiMuc) return dangNapChiMuc;
    dangNapChiMuc = new Promise((xong, loi) => {
      const s = document.createElement('script');
      s.src = gocTrang() + '/js/search_index.js';
      s.onload = () => {
        if (window.__SEARCH_INDEX__) xong(window.__SEARCH_INDEX__);
        else { dangNapChiMuc = null; loi(new Error('chỉ mục rỗng')); }
      };
      s.onerror = () => { dangNapChiMuc = null; loi(new Error('không nạp được js/search_index.js')); };
      (document.head || document.body).appendChild(s);
    });
    return dangNapChiMuc;
  }

  function openModal() {
    if (!overlayEl) createSearchUI();
    overlayEl.classList.add('open');
    inputEl.focus();
    inputEl.select();
    if (window.__SEARCH_INDEX__) {
      initIndex();
      if (inputEl.value.trim()) {
        handleSearch(inputEl.value);
      }
      return;
    }
    statusEl.textContent = 'Đang nạp chỉ mục tìm kiếm…';
    napChiMuc().then(() => {
      initIndex();
      if (inputEl.value.trim()) handleSearch(inputEl.value);
      else statusEl.textContent = 'Nhập từ khóa hoặc số Điều để tra cứu (VD: Điều 14, uu dai dau tu)...';
    }, () => { statusEl.textContent = 'Không nạp được chỉ mục tìm kiếm — dựng lại cổng tra cứu.'; });
  }

  function closeModal() {
    if (overlayEl) {
      overlayEl.classList.remove('open');
    }
  }

  function updateActiveItem() {
    const items = resultsEl.querySelectorAll('.lsr-item');
    items.forEach((item, idx) => {
      if (idx === selectedIndex) {
        item.classList.add('lsr-active');
        item.scrollIntoView({ block: 'nearest' });
      } else {
        item.classList.remove('lsr-active');
      }
    });
  }

  function renderResults(rawResults, query, elapsed) {
    if (!rawResults || rawResults.length === 0) {
      currentResults = [];
      selectedIndex = -1;
      statusEl.textContent = `Không tìm thấy kết quả phù hợp (${elapsed}ms)`;
      resultsEl.innerHTML = `<div class="lsr-empty">Không tìm thấy kết quả phù hợp cho "<strong>${escapeHtml(query)}</strong>"</div>`;
      return;
    }

    // Group results by document; groups with a priority bonus come first (highest first), the
    // others follow in order of their best-scored hit.
    const docGroups = {};
    const groupOrder = [];
    rawResults.forEach(item => {
      const docId = item.doc.doc_id || 'PORTAL';
      if (!docGroups[docId]) {
        docGroups[docId] = [];
        groupOrder.push(docId);
      }
      docGroups[docId].push(item);
    });
    // Thứ bậc theo loại văn bản (suy từ tiền tố mã: Luật/Nghị quyết > Nghị định > Thông tư > khác), rồi điểm cộng
    // của chỉ mục; cùng khóa thì giữ thứ tự xuất hiện (sort ổn định).
    const bacLoai = id => {
      const m = /^([A-Za-z]+)\d/.exec(id);
      const t = m ? m[1].toUpperCase() : '';
      return (t === 'L' || t === 'NQ') ? 3 : (t === 'ND' ? 2 : (t === 'TT' ? 1 : 0));
    };
    const khoaNhom = id => bacLoai(id) * 10000 + (DIEM_CONG[id] || 0);
    groupOrder.sort((x, y) => khoaNhom(y) - khoaNhom(x));

    // Re-order currentResults to match visual group sequence for seamless keyboard navigation
    currentResults = [];
    groupOrder.forEach(docId => {
      if (docGroups[docId]) {
        currentResults.push(...docGroups[docId]);
      }
    });

    // Compute status summary breakdown
    const summaryParts = [];
    groupOrder.forEach(docId => {
      if (docGroups[docId] && docGroups[docId].length > 0) {
        summaryParts.push(`${docId} (${docGroups[docId].length})`);
      }
    });
    statusEl.textContent = `Tìm thấy ${currentResults.length} kết quả: ${summaryParts.join(' • ')} (${elapsed}ms)`;

    const qNorm = stripVN(query);
    const qTokens = qNorm.split(/\s+/).filter(Boolean);

    resultsEl.innerHTML = '';
    let globalIndex = 0;

    groupOrder.forEach(docId => {
      const items = docGroups[docId];
      if (!items || items.length === 0) return;

      const groupDiv = document.createElement('div');
      groupDiv.className = 'lsr-group';

      const groupHeader = document.createElement('div');
      groupHeader.className = 'lsr-group-header';
      groupHeader.innerHTML = `
        <div class="lsr-group-title">
          <span class="lsr-doc lsr-doc-${docId}">${escapeHtml(docBadge(docId))}</span>
          <span>${escapeHtml(getDocGroupTitle(docId))}</span>
        </div>
        <span class="lsr-group-count">${items.length} kết quả</span>
      `;
      groupDiv.appendChild(groupHeader);

      items.forEach(item => {
        const d = item.doc;
        const targetUrl = resolveResultUrl(d.location);
        const urlWithHighlight = withHighlightQuery(targetUrl, query);
        const titleHighlighted = highlightMatches(d.title, d.norm_title, qTokens);
        const snippetHtml = extractSnippet(d.text, d.norm_text, qNorm, qTokens);

        const a = document.createElement('a');
        const thisIndex = globalIndex++;
        a.className = 'lsr-item' + (thisIndex === 0 ? ' lsr-active' : '');
        if (typeof a.setAttribute === 'function') {
          a.setAttribute('data-index', String(thisIndex));
        }
        a.href = urlWithHighlight;
        a.innerHTML = `
          <div>
            <span class="lsr-doc lsr-doc-${docId}">${escapeHtml(docBadge(d.doc_id))}</span>
            <span class="lsr-title">${titleHighlighted}</span>
          </div>
          <div class="lsr-preview">${snippetHtml || '...'}</div>
        `;

        a.addEventListener('mouseenter', () => {
          selectedIndex = thisIndex;
          updateActiveItem();
        });

        a.addEventListener('click', e => {
          e.preventDefault();
          navigateToResult(item);
        });

        groupDiv.appendChild(a);
      });

      resultsEl.appendChild(groupDiv);
    });

    selectedIndex = 0;
  }

  function handleSearch(query) {
    if (!window.__SEARCH_INDEX__) {  // B5: chỉ mục còn đang nạp — openModal chạy lại câu đang gõ khi nạp xong
      statusEl.textContent = 'Đang nạp chỉ mục tìm kiếm…';
      napChiMuc().then(() => { initIndex(); handleSearch(inputEl ? inputEl.value : query); }, () => {});
      return;
    }
    const qTrim = query.trim().replace(/\s+/g, ' ');
    if (!qTrim) {
      currentResults = [];
      selectedIndex = -1;
      statusEl.textContent = 'Nhập từ khóa hoặc số Điều để tra cứu (VD: Điều 14, uu dai dau tu)...';
      resultsEl.innerHTML = '';
      return;
    }

    const startT = performance.now();
    const rawResults = searchIndex(qTrim, 30);
    const elapsed = (performance.now() - startT).toFixed(1);

    renderResults(rawResults, qTrim, elapsed);
  }

  function navigateToResult(item) {
    const targetLoc = item.doc.location;
    const resolvedUrl = resolveResultUrl(targetLoc);
    const q = inputEl ? inputEl.value.trim() : '';

    try {
      if (q) sessionStorage.setItem('legal_search_query', q);
    } catch (_) {}

    closeModal();

    const urlWithHighlight = withHighlightQuery(resolvedUrl, q);

    const hashIdx = resolvedUrl.indexOf('#');
    const currentPath = (window.location && window.location.pathname) ? window.location.pathname.replace(/\\/g, '/') : '';
    const isCurrentDoc = (
      (currentPath.endsWith('/index.html') && resolvedUrl.startsWith('index.html')) ||
      (/\.html$/.test(tenTepTrang(currentPath)) && tenTepTrang(currentPath) === tenTepTrang(resolvedUrl))
    );

    if (isCurrentDoc && hashIdx !== -1) {
      if (window.history && typeof window.history.pushState === 'function') {
        window.history.pushState(null, '', urlWithHighlight);
      } else {
        const hash = resolvedUrl.substring(hashIdx);
        if (window.location.hash !== hash) {
          window.location.hash = hash;
        }
      }
      const anchorId = resolvedUrl.substring(hashIdx + 1);
      if (window.__LEGAL_NAV__ && typeof window.__LEGAL_NAV__.highlightInPage === 'function') {
        window.__LEGAL_NAV__.highlightInPage(q);
      }
      if (window.__LEGAL_NAV__ && typeof window.__LEGAL_NAV__.flashTargetAnchor === 'function') {
        window.__LEGAL_NAV__.flashTargetAnchor(anchorId);
      } else {
        const targetEl = document.getElementById(anchorId);
        if (targetEl) {
          if (typeof targetEl.scrollIntoView === 'function') {
            targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }
          const highlightTarget = (targetEl.tagName === 'A' && !targetEl.textContent.trim())
            ? (targetEl.nextElementSibling || targetEl.parentElement)
            : targetEl;
          if (highlightTarget) {
            highlightTarget.classList.add('legal-anchor-highlight');
            setTimeout(() => highlightTarget.classList.remove('legal-anchor-highlight'), 3000);
          }
        }
      }
    } else {
      window.location.href = urlWithHighlight;
    }
  }

  // ── 7. Global Keyboard Shortcuts ──────────────────────────────────────────
  document.addEventListener('keydown', e => {
    // Ctrl+K or Cmd+K
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (overlayEl && overlayEl.classList.contains('open')) {
        closeModal();
      } else {
        openModal();
      }
      return;
    }

    // '/' shortcut when not focused on an input or textarea
    if (e.key === '/' && !overlayEl?.classList.contains('open')) {
      const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : '';
      const isEditable = document.activeElement?.isContentEditable;
      if (activeTag !== 'input' && activeTag !== 'textarea' && !isEditable) {
        e.preventDefault();
        openModal();
      }
    }
  });

  // ── 8. Cross-Page Post-Navigation Highlight ───────────────────────────────
  function applyPostNavigationHighlight() {
    try {
      const q = sessionStorage.getItem('legal_search_query');
      if (!q) return;
      const hash = window.location.hash;
      if (hash) {
        const anchor = document.getElementById(hash.substring(1));
        if (anchor) {
          const target = anchor.nextElementSibling || anchor.parentElement;
          if (target) {
            target.classList.add('legal-anchor-highlight');
            setTimeout(() => target.classList.remove('legal-anchor-highlight'), 3500);
          }
        }
      }
    } catch (_) {}
  }

  // ── 9. Initialization on DOMContentLoaded ─────────────────────────────────
  function init() {
    createSearchUI();
    initIndex();
    applyPostNavigationHighlight();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  // Export search helper for automated testing environments
  window.__LEGAL_SEARCH__ = {
    stripVN,
    searchIndex,
    highlightMatches,
    extractSnippet,
    resolveResultUrl,
    withHighlightQuery,
    renderResults,
    openModal,
    closeModal,
    handleSearch,
    napChiMuc
  };
  window.__napChiMucTimKiem = napChiMuc;
  window.openLegalSearchModal = openModal;
})();
