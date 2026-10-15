/**
 * legal_search.js — Offline Full-Text Legal Search Engine & Responsive Modal UI
 *
 * Implements:
 * 1. Pure in-page main-thread full-text search under file:// protocol (no Workers, no fetch).
 * 2. 1:1 NFC Vietnamese diacritic normalization ('uu dai dau tu' <-> 'ưu đãi đầu tư').
 * 3. Multi-tier legal ranking formula:
 *    - Specific Article pattern (/^dieu\s+(\d+)/): +10,000 points.
 *    - Document precedence bonus: Law L143 (+500) > Decree ND96 (+300) > Circular TT55 (+100).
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
    let res = '';
    for (let i = 0; i < nfc.length; i++) {
      const ch = nfc[i];
      res += VN_CHAR_MAP[ch] || ch.toLowerCase();
    }
    return res;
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

  function initIndex() {
    if (isIndexed) return;
    const raw = (window.__SEARCH_INDEX__ && window.__SEARCH_INDEX__.docs) || [];
    INDEX_DOCS = raw.map(doc => {
      const loc = doc.location || '';
      let docId = doc.doc_id;
      if (!docId) {
        if (loc.includes('L143')) docId = 'L143-2025';
        else if (loc.includes('ND96')) docId = 'ND96-2026';
        else if (loc.includes('TT55')) docId = 'TT55-2026';
        else docId = 'PORTAL';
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

    const dieuMatch = qNorm.match(/^(?:dieu|điều)\s+(\d+)/);
    const targetDieu = dieuMatch ? String(parseInt(dieuMatch[1], 10)) : null;

    const scored = [];
    for (let i = 0; i < INDEX_DOCS.length; i++) {
      const doc = INDEX_DOCS[i];
      let score = 0;

      // Legal Document Hierarchy Precedence Boost:
      // Law (L143-2025: +500) > Decree (ND96-2026: +300) > Circular (TT55-2026: +100)
      const docBoost = doc.doc_id === 'L143-2025' ? 500 : (doc.doc_id === 'ND96-2026' ? 300 : (doc.doc_id === 'TT55-2026' ? 100 : 0));

      // Tier 1: Target Article regex boost (+10,000 / +5,000)
      let isTargetMatch = false;
      if (targetDieu) {
        const reStart = new RegExp(`^dieu\\s+${targetDieu}(?:[\\.\\s:]|$)`);
        const reWord = new RegExp(`\\bdieu\\s+${targetDieu}\\b`);
        if (reStart.test(doc.norm_title)) {
          score += 10000 + docBoost;
          isTargetMatch = true;
        } else if (reWord.test(doc.norm_title)) {
          score += 5000 + docBoost;
          isTargetMatch = true;
        }
      }

      // Tier 2: Title exact phrase match (+3,000)
      if (doc.norm_title.includes(qNorm)) {
        score += 3000 + docBoost;
      }

      // Tier 3: Title token coverage (+1,500)
      let titleMatches = 0;
      for (let j = 0; j < qTokens.length; j++) {
        if (doc.norm_title.includes(qTokens[j])) titleMatches++;
      }
      if (titleMatches === qTokens.length) {
        score += 1500;
      } else {
        score += titleMatches * 200;
      }

      // Tier 4: Text exact phrase match (+200)
      if (doc.norm_text.includes(qNorm)) {
        score += 200;
      }

      // Tier 5: Text token coverage (+100)
      let textMatches = 0;
      for (let j = 0; j < qTokens.length; j++) {
        if (doc.norm_text.includes(qTokens[j])) textMatches++;
      }
      if (textMatches === qTokens.length) {
        score += 100;
      } else {
        score += textMatches * 10;
      }

      // Tier 6: Term frequency in text (capped at 20 occurrences per token)
      for (let j = 0; j < qTokens.length; j++) {
        const tok = qTokens[j];
        let count = 0;
        let pos = 0;
        while ((pos = doc.norm_text.indexOf(tok, pos)) !== -1) {
          count++;
          pos += tok.length;
          if (count >= 20) break;
        }
        score += count * 2;
      }

      const matchedAll = (titleMatches === qTokens.length) || (textMatches === qTokens.length);
      if (targetDieu) {
        if (isTargetMatch && score >= 5000) {
          scored.push({ score, doc });
        }
      } else if (!targetDieu && matchedAll && score > 50) {
        scored.push({ score, doc });
      }
    }

    // Sort by score DESC, tie-break by document priority
    const docRank = { 'L143-2025': 3, 'ND96-2026': 2, 'TT55-2026': 1, 'PORTAL': 0 };
    scored.sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      const rA = docRank[a.doc.doc_id] || 0;
      const rB = docRank[b.doc.doc_id] || 0;
      if (rB !== rA) return rB - rA;
      return a.doc.location.localeCompare(b.doc.location);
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
  function resolveResultUrl(targetLoc) {
    const currentPath = window.location.pathname.replace(/\\/g, '/');
    const isInLuatDauTu = currentPath.includes('/luat-dau-tu/');
    if (isInLuatDauTu) {
      if (targetLoc.startsWith('luat-dau-tu/')) {
        return targetLoc.substring('luat-dau-tu/'.length);
      } else {
        return '../' + targetLoc;
      }
    } else {
      return targetLoc;
    }
  }

  function docBadge(docId) {
    if (docId === 'L143-2025') return 'L143';
    if (docId === 'ND96-2026') return 'NĐ96';
    if (docId === 'TT55-2026') return 'TT55';
    return docId;
  }

  const DOC_TITLES = {
    'L143-2025': 'Luật Đầu tư (L143-2025)',
    'ND96-2026': 'Nghị định 96/2026/NĐ-CP',
    'TT55-2026': 'Thông tư 55/2026/TT-BKHĐT',
    'PORTAL':    'Cổng Tra cứu'
  };

  function getDocGroupTitle(docId) {
    return DOC_TITLES[docId] || docId;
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

  function openModal() {
    if (!overlayEl) createSearchUI();
    initIndex();
    overlayEl.classList.add('open');
    inputEl.focus();
    inputEl.select();
    if (inputEl.value.trim()) {
      handleSearch(inputEl.value);
    }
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

    // Group results by document (L143-2025, ND96-2026, TT55-2026)
    const docGroups = {};
    const groupOrder = ['L143-2025', 'ND96-2026', 'TT55-2026'];
    rawResults.forEach(item => {
      const docId = item.doc.doc_id || 'PORTAL';
      if (!docGroups[docId]) {
        docGroups[docId] = [];
        if (!groupOrder.includes(docId)) groupOrder.push(docId);
      }
      docGroups[docId].push(item);
    });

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
      (currentPath.includes('L143-2025.html') && resolvedUrl.includes('L143-2025.html')) ||
      (currentPath.includes('ND96-2026.html') && resolvedUrl.includes('ND96-2026.html')) ||
      (currentPath.includes('TT55-2026.html') && resolvedUrl.includes('TT55-2026.html'))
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
    handleSearch
  };
  window.openLegalSearchModal = openModal;
})();
