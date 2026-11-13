/**
 * legal_nav.js — Legal Portal Navigation Enhancement v3
 *
 * Features:
 *  1. Inline document infobar (no fixed positioning — won't overlap sidebars)
 *  2. Navigation history: centered pill at bottom, expands on click
 *  3. TOC active highlight fix
 *  4. Anchor flash on hash navigation
 */

(function () {
  'use strict';

  const MAX_HISTORY = 8;
  const HISTORY_KEY = 'legal_nav_history';

  // ── Helpers ──────────────────────────────────────────────────────────────
  function getMeta(name) {
    if (typeof document === 'undefined' || typeof document.querySelector !== 'function') return null;
    const el = document.querySelector(`meta[name="${name}"]`);
    return el ? el.content : null;
  }

  function getDocId()    { return getMeta('doc-id'); }
  function getDocTitle() {
    return getMeta('doc-title') ||
           ((typeof document !== 'undefined' && typeof document.querySelector === 'function' && document.querySelector('.md-content h1')) || {}).textContent?.trim() ||
           (typeof document !== 'undefined' ? document.title : '');
  }

  // S8 (K3, 13/11/2026): mục lịch sử đọc từ sessionStorage — có thể bị mã cùng nguồn khác ghi vào. Chỉ giữ mục có
  // đường dẫn cùng nguồn với trang (bắt đầu bằng đúng một «/», không «//», không «\», không ký tự điều khiển, cùng
  // giao thức và máy chủ với trang); mọi chữ hiển thị dựng bằng textContent, không ghép HTML.
  function laDuongDanCungNguon(href) {
    if (typeof href !== 'string' || !/^\/(?![/\\])/.test(href) || /[\\\u0000-\u001f\u007f]/.test(href)) return false;
    try {
      const u = new URL(href, window.location.href);
      return u.protocol === window.location.protocol && u.host === window.location.host;
    } catch (e) {
      return false;
    }
  }

  function loadHistory() {
    let h;
    try { h = JSON.parse(sessionStorage.getItem(HISTORY_KEY) || '[]'); }
    catch { return []; }
    return Array.isArray(h) ? h.filter(e => e && typeof e === 'object' && laDuongDanCungNguon(e.href)) : [];
  }
  function saveHistory(h) {
    sessionStorage.setItem(HISTORY_KEY, JSON.stringify(h));
  }
  function pushHistory(entry) {
    const h = loadHistory();
    const last = h[h.length - 1];
    if (last && last.href === entry.href) return h;
    h.push(entry);
    if (h.length > MAX_HISTORY) h.shift();
    saveHistory(h);
    return h;
  }

  // ── Anchor → readable label ─────────────────────────────────────────────
  function anchorToLabel(anchor) {
    if (!anchor) return '';
    // L143-2025-QH15-D8-K2-P-a → bỏ tiền tố văn bản (mã loại, số, năm, cơ quan, tỉnh theo quy tắc K1),
    // giữ từ phần cấu trúc đầu tiên (CH, SEC, D<n>, K<n>, P, PL, FM, T<n>, PRE, TRL).
    const m = anchor.match(/^[A-Z]{1,4}\d+-\d{4}-(.+)$/);
    if (!m) return anchor;
    const parts = m[1].split('-');
    const isStruct = p => /^(CH|SEC|PL|FM|PRE|TRL|P)$/.test(p) || /^[DKT]\d+[a-z]?$/.test(p);
    const start = parts.findIndex(isStruct);
    if (start < 0) return anchor;
    return parts.slice(start).map(p => {
      if (p.startsWith('D') && /^\d+$/.test(p.slice(1)))  return 'Điều ' + p.slice(1);
      if (p.startsWith('K') && /^\d+$/.test(p.slice(1)))  return 'Khoản ' + p.slice(1);
      if (p === 'P') return null; // handled with next part
      if (p.startsWith('P') && p.length === 1)            return 'Điểm';
      if (/^[a-zđ]{1,3}$/.test(p))                        return p + ')';
      if (p === 'CH')  return 'Chương';
      if (p === 'PRE') return 'Lời mở đầu';
      if (p === 'TRL') return 'Phần ký kết';
      if (p === 'PL')  return 'Phụ lục';
      return p;
    }).filter(Boolean).join(' › ');
  }

  // ── 1. Inline Document Infobar ───────────────────────────────────────────
  function createDocInfobar() {
    const docId = getDocId();
    if (!docId) return;

    if (typeof document === 'undefined' || typeof document.querySelector !== 'function') return;
    const content = document.querySelector('.md-content__inner, article.md-content__inner, .md-typeset');
    if (!content) return;

    const bar = document.createElement('div');
    bar.id = 'legal-doc-infobar';
    bar.innerHTML = `
      <span class="ldi-icon">📄</span>
      <span class="ldi-doc">${docId}</span>
      <span class="ldi-title">${getDocTitle()}</span>
    `;

    // Insert after H1 if exists, else prepend
    const h1 = content.querySelector('h1');
    if (h1 && h1.nextSibling) {
      h1.parentNode.insertBefore(bar, h1.nextSibling);
    } else {
      content.prepend(bar);
    }
  }

  // ── 2. History Panel (centered bottom pill) ──────────────────────────────
  function renderHistoryPanel() {
    const existing = (typeof document !== 'undefined' && typeof document.getElementById === 'function')
      ? document.getElementById('legal-nav-history')
      : null;
    if (existing && typeof existing.remove === 'function') existing.remove();

    const history = loadHistory();
    if (history.length < 2) return;

    const panel = document.createElement('div');
    panel.id = 'legal-nav-history';
    panel.classList.add('lnh-collapsed'); // start collapsed as pill

    const entryCount = history.length;
    const currentEntry = history[entryCount - 1];
    const currentLabel = currentEntry.fragment || currentEntry.docTitle || '';

    // Header (always visible — acts as pill when collapsed). S8: dựng bằng textContent, không ghép HTML.
    const header = document.createElement('div');
    header.className = 'lnh-header';
    const chu = (tag, text, attrs) => {
      const n = document.createElement(tag);
      n.textContent = String(text == null ? '' : text);
      Object.keys(attrs || {}).forEach(k => n.setAttribute(k, attrs[k]));
      return n;
    };
    header.appendChild(chu('span', '🗂'));
    header.appendChild(chu('span', currentLabel ? String(currentLabel).substring(0, 40) : 'Lịch sử', { id: 'lnh-pill-label' }));
    header.appendChild(chu('span', '(' + entryCount + ')', { style: 'opacity:0.7;font-size:0.7rem' }));
    header.appendChild(chu('button', '✕', { class: 'lnh-clear', title: 'Xoá lịch sử' }));
    panel.appendChild(header);

    // List
    const list = document.createElement('ol');
    list.className = 'lnh-list';

    history.forEach((entry, idx) => {
      const li = document.createElement('li');
      const isCurrent = idx === entryCount - 1;
      const docSpan = chu('span', entry.docId || '?', { class: 'lnh-doc' });
      const fragSpan = chu('span', entry.fragment || entry.docTitle || entry.href, { class: 'lnh-frag' });

      if (isCurrent) {
        li.className = 'lnh-current';
        li.appendChild(chu('span', '▶', { class: 'lnh-arrow' }));
        li.appendChild(docSpan);
        li.appendChild(fragSpan);
      } else {
        const a = document.createElement('a');
        a.className = 'lnh-link';
        a.href = entry.href; // loadHistory đã chỉ giữ đường dẫn cùng nguồn
        a.appendChild(docSpan);
        a.appendChild(fragSpan);
        li.appendChild(a);
      }
      list.appendChild(li);
    });
    panel.appendChild(list);

    // Clear button
    header.querySelector('.lnh-clear').addEventListener('click', e => {
      e.stopPropagation();
      saveHistory([]);
      panel.remove();
    });

    // Toggle expand/collapse on header click
    header.addEventListener('click', e => {
      if (e.target.classList.contains('lnh-clear')) return;
      panel.classList.toggle('lnh-collapsed');
    });

    document.body.appendChild(panel);
  }

  // ── 3. Intercept legal-link clicks ──────────────────────────────────────
  function interceptLinks() {
    document.addEventListener('click', e => {
      const link = e.target.closest('a.legal-link, .lnh-link');
      if (!link) return;

      const href = link.getAttribute('href');
      if (!href) return;

      // Record current position
      const curHref = window.location.pathname + window.location.hash;
      const curFrag = anchorToLabel(window.location.hash.replace('#', ''));
      pushHistory({
        href: curHref,
        docId: getDocId(),
        docTitle: getDocTitle(),
        fragment: curFrag || getDocTitle(),
      });

      // After same-page navigation, also record destination
      if (!href.includes('.md') && !href.includes('.html')) {
        // hash-only link — record destination on hashchange
        window.addEventListener('hashchange', function onhash() {
          window.removeEventListener('hashchange', onhash);
          const destFrag = anchorToLabel(window.location.hash.replace('#', ''));
          pushHistory({
            href: window.location.pathname + window.location.hash,
            docId: getDocId(),
            docTitle: getDocTitle(),
            fragment: destFrag,
          });
          renderHistoryPanel();
        }, { once: true });
      }
    });

    // Also capture any hashchange
    window.addEventListener('hashchange', () => {
      const frag = anchorToLabel(window.location.hash.replace('#', ''));
      pushHistory({
        href: window.location.pathname + window.location.hash,
        docId: getDocId(),
        docTitle: getDocTitle(),
        fragment: frag,
      });
      renderHistoryPanel();
    });
  }

  // ── 4. Anchor Flash & Target Centering ──────────────────────────────────
  function flashTargetAnchor(anchorId) {
    if (!anchorId) return;
    const cleanId = anchorId.split('?')[0].replace('#', '');
    if (!cleanId) return;
    const el = document.getElementById(cleanId);
    if (!el) return;

    const target = (el.tagName === 'A' && !el.textContent.trim())
      ? (el.nextElementSibling || el.parentElement)
      : el;

    if (target) {
      document.querySelectorAll('.legal-anchor-highlight').forEach(e =>
        e.classList.remove('legal-anchor-highlight'));
      target.classList.add('legal-anchor-highlight');
      if (typeof target.scrollIntoView === 'function') {
        // K3b (B5): đưa chỗ được dẫn tới lên ĐẦU vùng đọc (dưới thanh tiêu đề, theo scroll-margin của Material), không
        // vào giữa màn hình — khi plugin search tắt, mục lục «theo chỗ đang đọc» của Material chạy đúng dưới file:// và
        // tô Điều có tiêu đề ở đầu vùng đọc; cuộn vào giữa làm mục lục tô Điều liền trước Điều vừa bấm.
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      setTimeout(() => target.classList.remove('legal-anchor-highlight'), 3000);
    }
  }

  function highlightAnchor() {
    const flash = () => {
      const hash = window.location.hash;
      if (!hash) return;
      flashTargetAnchor(hash.slice(1));
    };
    window.addEventListener('hashchange', flash);
    if (window.location.hash) flash();
  }

  // ── 5. Theme State Synchronization (Dark Mode) ───────────────────────────
  function initThemeSync() {
    const applyScheme = (scheme) => {
      if (!document.body) return;
      if (scheme === 'slate') {
        if (document.body.getAttribute('data-md-color-scheme') !== 'slate') {
          document.body.setAttribute('data-md-color-scheme', 'slate');
        }
        try {
          localStorage.setItem('theme', 'dark');
          localStorage.setItem('legal_portal_theme', 'dark');
        } catch (_) {}
      } else {
        if (document.body.getAttribute('data-md-color-scheme') === 'slate') {
          document.body.setAttribute('data-md-color-scheme', 'default');
        }
        try {
          localStorage.setItem('theme', 'light');
          localStorage.setItem('legal_portal_theme', 'light');
        } catch (_) {}
      }
    };

    // Initial check from localStorage
    try {
      const saved = localStorage.getItem('theme') || localStorage.getItem('legal_portal_theme');
      if (saved === 'dark') {
        if (document.body && document.body.getAttribute('data-md-color-scheme') !== 'slate') {
          document.body.setAttribute('data-md-color-scheme', 'slate');
        }
      } else if (saved === 'light') {
        if (document.body && document.body.getAttribute('data-md-color-scheme') === 'slate') {
          document.body.setAttribute('data-md-color-scheme', 'default');
        }
      }
    } catch (_) {}

    // Observe data-md-color-scheme on body
    if (typeof MutationObserver !== 'undefined' && document.body) {
      const observer = new MutationObserver(() => {
        const currentScheme = document.body.getAttribute('data-md-color-scheme');
        if (currentScheme === 'slate') {
          try {
            localStorage.setItem('theme', 'dark');
            localStorage.setItem('legal_portal_theme', 'dark');
          } catch (_) {}
        } else {
          try {
            localStorage.setItem('theme', 'light');
            localStorage.setItem('legal_portal_theme', 'light');
          } catch (_) {}
        }
      });
      observer.observe(document.body, { attributes: true, attributeFilter: ['data-md-color-scheme'] });
    }

    // Listen for storage changes across tabs or tests
    window.addEventListener('storage', (e) => {
      if (e.key === 'theme' || e.key === 'legal_portal_theme') {
        if (e.newValue === 'dark') applyScheme('slate');
        else if (e.newValue === 'light') applyScheme('default');
      }
    });
  }

  // ── 6. Fixed Header Search Button Injection ──────────────────────────────
  function injectHeaderSearchButton(openSearchCallback) {
    if (typeof document === 'undefined' || typeof document.querySelector !== 'function') return;
    const headerInner = document.querySelector('.md-header__inner');
    if (!headerInner) return;

    let btn = (typeof document.getElementById === 'function' && document.getElementById('legal-search-btn')) ||
              (headerInner.children && Array.from(headerInner.children).find(c => c && c.id === 'legal-search-btn')) ||
              (typeof headerInner.querySelector === 'function' && headerInner.querySelector('#legal-search-btn'));

    if (!btn) {
      btn = document.createElement('button');
      btn.id = 'legal-search-btn';
      btn.type = 'button';
      if (typeof btn.setAttribute === 'function') {
        btn.setAttribute('aria-label', 'Tìm kiếm (Ctrl+K)');
        btn.setAttribute('title', 'Tìm kiếm toàn văn (Ctrl+K hoặc /)');
      }
      btn.title = 'Tìm kiếm toàn văn (Ctrl+K hoặc /)';
      btn.innerHTML = `
        <svg class="lsb-icon" viewBox="0 0 24 24" width="16" height="16">
          <path fill="currentColor" d="M9.5 3A6.5 6.5 0 0 1 16 9.5c0 1.61-.59 3.09-1.56 4.23l.27.27h.79l5 5-1.5 1.5-5-5v-.79l-.27-.27A6.52 6.52 0 0 1 9.5 16 6.5 6.5 0 0 1 3 9.5 6.5 6.5 0 0 1 9.5 3m0 2C7 5 5 7 5 9.5S7 14 9.5 14 14 12 14 9.5 12 5 9.5 5"/>
        </svg>
        <span class="lsb-text">Tìm kiếm văn bản...</span>
        <kbd class="lsb-kbd">Ctrl K</kbd>
      `;

      const paletteForm = headerInner.querySelector ? headerInner.querySelector('[data-md-component="palette"]') : null;
      const searchContainer = headerInner.querySelector ? headerInner.querySelector('[data-md-component="search"]') : null;
      const insertRef = paletteForm || searchContainer;

      if (insertRef && typeof headerInner.insertBefore === 'function') {
        headerInner.insertBefore(btn, insertRef);
      } else if (typeof headerInner.appendChild === 'function') {
        headerInner.appendChild(btn);
      }
    } else if (btn.parentElement && btn.parentElement !== headerInner) {
      // Move into header if it was previously created outside
      const paletteForm = headerInner.querySelector ? headerInner.querySelector('[data-md-component="palette"]') : null;
      const searchContainer = headerInner.querySelector ? headerInner.querySelector('[data-md-component="search"]') : null;
      const insertRef = paletteForm || searchContainer;
      if (insertRef && typeof headerInner.insertBefore === 'function') {
        headerInner.insertBefore(btn, insertRef);
      } else if (typeof headerInner.appendChild === 'function') {
        headerInner.appendChild(btn);
      }
    }

    if (!btn._legalHooked && typeof btn.addEventListener === 'function') {
      btn._legalHooked = true;
      btn.addEventListener('click', (e) => {
        if (e && typeof e.preventDefault === 'function') e.preventDefault();
        const openFn = openSearchCallback || (typeof window !== 'undefined' && window.__LEGAL_SEARCH__ && window.__LEGAL_SEARCH__.openModal) || (typeof window !== 'undefined' && window.openLegalSearchModal);
        if (typeof openFn === 'function') openFn();
      });
    }

    // Also hook native Material search button label
    const nativeSearchLabel = document.querySelector('label[for="__search"]');
    if (nativeSearchLabel && !nativeSearchLabel._legalHooked && typeof nativeSearchLabel.addEventListener === 'function') {
      nativeSearchLabel._legalHooked = true;
      nativeSearchLabel.addEventListener('click', (e) => {
        if (e && typeof e.preventDefault === 'function') e.preventDefault();
        if (e && typeof e.stopPropagation === 'function') e.stopPropagation();
        const openFn = openSearchCallback || (typeof window !== 'undefined' && window.__LEGAL_SEARCH__ && window.__LEGAL_SEARCH__.openModal) || (typeof window !== 'undefined' && window.openLegalSearchModal);
        if (typeof openFn === 'function') openFn();
      });
    }
  }

  // ── 7. Vietnamese Regex Builder & In-Page Text Highlighter ────────────────
  const VN_BASE_MAP = {
    'à':'a','á':'a','ả':'a','ã':'a','ạ':'a','ă':'a','ằ':'a','ắ':'a','ẳ':'a','ẵ':'a','ặ':'a',
    'â':'a','ầ':'a','ấ':'a','ẩ':'a','ẫ':'a','ậ':'a',
    'è':'e','é':'e','ẻ':'e','ẽ':'e','ẹ':'e','ê':'e','ề':'e','ế':'e','ể':'e','ễ':'e','ệ':'e',
    'ì':'i','í':'i','ỉ':'i','ĩ':'i','ị':'i',
    'ò':'o','ó':'o','ỏ':'o','õ':'o','ọ':'o','ô':'o','ồ':'o','ố':'o','ổ':'o','ỗ':'o','ộ':'o',
    'ơ':'o','ờ':'o','ớ':'o','ở':'o','ỡ':'o','ợ':'o',
    'ù':'u','ú':'u','ủ':'u','ũ':'u','ụ':'u','ư':'u','ừ':'u','ứ':'u','ử':'u','ữ':'u','ự':'u',
    'ỳ':'y','ý':'y','ỷ':'y','ỹ':'y','ỵ':'y',
    'đ':'d'
  };

  const VN_CHAR_MAP = {
    'a': '[aAàÀảẢãÃáÁạẠăĂằẰẳẲẵẴắẮặẶâÂầẦẩẨẫẪấẤậẬ]',
    'd': '[dDđĐ]',
    'e': '[eEèÈẻẺẽẼéÉẹẸêÊềỀểỂễỄếẾệỆ]',
    'i': '[iIìÌỉỈĩĨíÍịỊ]',
    'o': '[oOòÒỏỎõÕóÓọỌôÔồỒổỔỗỖốỐộỘơƠờỜởỞỡỠớỚợỢ]',
    'u': '[uUùÙủỦũŨúÚụỤưƯừỪửỬữỮứỨựỰ]',
    'y': '[yYỳỲỷỶỹỸýÝỵỴ]',
  };

  function buildVnRegex(query) {
    if (!query) return null;
    const norm = query.trim().replace(/\s+/g, ' ');
    if (!norm) return null;
    let pattern = '';
    for (const ch of norm) {
      const lower = ch.normalize('NFC').toLowerCase();
      const base = VN_BASE_MAP[lower] || lower;
      if (VN_CHAR_MAP[base]) {
        pattern += VN_CHAR_MAP[base];
      } else if (/\s/.test(ch)) {
        pattern += '\\s+';
      } else {
        pattern += ch.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      }
    }
    const re = new RegExp(pattern, 'gi');
    const nativeTest = re.test.bind(re);
    re.test = function (str) {
      this.lastIndex = 0;
      const res = nativeTest(str);
      this.lastIndex = 0;
      return res;
    };
    return re;
  }

  function highlightInPage(query) {
    if (!query || query.trim().length < 2) return;
    const container = document.querySelector('.md-content__inner') || document.querySelector('.md-typeset');
    if (!container) return;

    // Remove previous highlights to avoid nesting
    if (typeof container.querySelectorAll === 'function') {
      container.querySelectorAll('mark.legal-search-highlight').forEach(mark => {
        const parent = mark.parentNode;
        if (parent) {
          parent.replaceChild(document.createTextNode(mark.textContent), mark);
          parent.normalize();
        }
      });
    }

    const pattern = buildVnRegex(query);
    if (!pattern) return;

    if (typeof document.createTreeWalker !== 'function') return;

    const walker = document.createTreeWalker(
      container,
      NodeFilter.SHOW_TEXT,
      {
        acceptNode(node) {
          const parent = node.parentElement;
          if (!parent) return NodeFilter.FILTER_REJECT;
          if (['SCRIPT', 'STYLE', 'MARK', 'HEAD', 'TITLE'].includes(parent.tagName)) return NodeFilter.FILTER_REJECT;
          if (parent.closest && parent.closest('#legal-search-modal, #legal-nav-history, #legal-doc-infobar')) {
            return NodeFilter.FILTER_REJECT;
          }
          if (!node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
          return NodeFilter.FILTER_ACCEPT;
        }
      }
    );

    const textNodes = [];
    while (walker.nextNode()) textNodes.push(walker.currentNode);

    for (const node of textNodes) {
      const text = node.nodeValue;
      pattern.lastIndex = 0;
      if (!pattern.test(text)) continue;

      pattern.lastIndex = 0;
      const fragment = document.createDocumentFragment();
      let lastIdx = 0;
      let m;
      while ((m = pattern.exec(text)) !== null) {
        if (m.index > lastIdx) {
          fragment.appendChild(document.createTextNode(text.substring(lastIdx, m.index)));
        }
        const mark = document.createElement('mark');
        mark.className = 'legal-search-highlight';
        mark.textContent = m[0];
        fragment.appendChild(mark);
        lastIdx = pattern.lastIndex;
      }
      if (lastIdx < text.length) {
        fragment.appendChild(document.createTextNode(text.substring(lastIdx)));
      }
      if (node.parentNode) {
        node.parentNode.replaceChild(fragment, node);
      }
    }
  }

  function processUrlHighlightAndAnchor() {
    let query = null;
    try {
      if (window.location && window.location.search) {
        const params = new URLSearchParams(window.location.search);
        query = params.get('highlight');
      }
    } catch (_) {}

    if (!query) {
      try { query = sessionStorage.getItem('legal_search_query'); } catch (_) {}
    }

    if (query) {
      highlightInPage(query);
    }

    if (window.location && window.location.hash) {
      flashTargetAnchor(window.location.hash.slice(1));
    }
  }

  // ── Mục lục bên phải: đủ tên khi rê chuột (câu mở 13, GĐ2b) ───────────────
  // Mỗi mục chỉ hiện 2 dòng để vừa màn hình; chú thích title mang đủ tên, CSS mở hết
  // chữ khi rê chuột, khi chọn bằng bàn phím và ở mục đang đọc.
  function addTocTitles() {
    if (typeof document.querySelectorAll !== 'function') return;  // môi trường giả lập DOM tối giản
    document.querySelectorAll('.md-sidebar--secondary .md-nav__link').forEach(a => {
      if (!a || typeof a.getAttribute !== 'function' || typeof a.setAttribute !== 'function') return;
      const full = (a.textContent || '').replace(/\s+/g, ' ').trim();
      if (full && !a.getAttribute('title')) a.setAttribute('title', full);
    });
  }

  // ── Init ─────────────────────────────────────────────────────────────────
  function init() {
    addTocTitles();
    initThemeSync();

    const docId = getDocId();

    // Record initial page in history
    const initFrag = anchorToLabel(window.location.hash.replace('#', ''));
    pushHistory({
      href: window.location.pathname + window.location.hash,
      docId: docId,
      docTitle: getDocTitle(),
      fragment: initFrag || getDocTitle(),
    });

    createDocInfobar();
    renderHistoryPanel();
    interceptLinks();
    highlightAnchor();
    injectHeaderSearchButton();
    processUrlHighlightAndAnchor();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  // Export helpers for unit testing and cross-script coordination
  window.__LEGAL_NAV__ = {
    initThemeSync,
    injectHeaderSearchButton,
    buildVnRegex,
    highlightInPage,
    flashTargetAnchor,
    anchorToLabel,
    addTocTitles,
    laDuongDanCungNguon,
    loadHistory,
    renderHistoryPanel
  };
})();
