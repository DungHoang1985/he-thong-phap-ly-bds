/**
 * tests/test_challenger_m8_2.js
 * Adversarial Challenger & Empirical Verification Suite for Milestone 8
 *
 * Scope:
 *  1. Header Search Button (#legal-search-btn) lifecycle, idempotence, reparenting, fallback, & accessibility.
 *  2. CSS Responsive Breakpoints (768px, 480px), styling rules, and Slate Dark Mode contrast overrides.
 *  3. Document Grouping Engine (L143-2025-QH15, ND96-2026-CP, TT55-2026-BTC, PORTAL), badges, and counts breakdown.
 *  4. Keyboard Arrow Navigation (ArrowDown, ArrowUp, Enter, boundary wrapping, cross-group traversal, mouseenter sync).
 *  5. Query Parameter Injection (?highlight=) & Fragment URL safety under special characters.
 *  6. Offline Search Engine & Index Integrity against real data.
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const PROJECT_ROOT = path.resolve(__dirname, '..');

console.log('===============================================================');
console.log('RUNNING CHALLENGER M8-2 EMPIRICAL ADVERSARIAL TEST HARNESS');
console.log('===============================================================\n');

let passCount = 0;
let failCount = 0;

function challenge(title, fn) {
  try {
    fn();
    console.log(`  [PASS] ${title}`);
    passCount++;
  } catch (err) {
    console.error(`  [FAIL] ${title}`);
    console.error(`         ${err.message}`);
    if (err.stack) {
      console.error(err.stack.split('\n').slice(1, 4).join('\n'));
    }
    failCount++;
    process.exitCode = 1;
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 1. HEADER SEARCH BUTTON (#legal-search-btn) LIFECYCLE & DOM STRESS
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 1: Header Search Button Lifecycle, Idempotence & DOM Resilience ---');

challenge('injectHeaderSearchButton is strictly idempotent on repeated calls', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  const headerChildren = [];
  const headerInner = {
    children: headerChildren,
    appendChild(el) { headerChildren.push(el); return el; },
    insertBefore(newEl, ref) {
      const idx = headerChildren.indexOf(ref);
      if (idx !== -1) headerChildren.splice(idx, 0, newEl);
      else headerChildren.push(newEl);
      return newEl;
    },
    querySelector(sel) {
      return headerChildren.find(c => c && (c.id === sel.replace('#', '') || c[sel]));
    }
  };

  const paletteMock = { id: 'palette-mock', attributes: { 'data-md-component': 'palette' } };
  headerChildren.push(paletteMock);

  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: {
      readyState: 'complete',
      addEventListener() {},
      getElementById(id) {
        return headerChildren.find(c => c && c.id === id) || null;
      },
      querySelector(sel) {
        if (sel === '.md-header__inner') return headerInner;
        if (sel.includes('data-md-component="palette"')) return paletteMock;
        return null;
      },
      createElement(tag) {
        return {
          tagName: tag.toUpperCase(),
          id: '',
          type: '',
          innerHTML: '',
          attributes: {},
          setAttribute(k, v) { this.attributes[k] = v; },
          addEventListener(evt, fn) { this['on' + evt] = fn; }
        };
      }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { injectHeaderSearchButton } = sandbox.window.__LEGAL_NAV__;

  // Call 10 times in a row
  for (let i = 0; i < 10; i++) {
    injectHeaderSearchButton();
  }

  const buttons = headerChildren.filter(c => c && c.id === 'legal-search-btn');
  assert.strictEqual(buttons.length, 1, `Expected exactly 1 button after 10 calls, got ${buttons.length}`);
});

challenge('injectHeaderSearchButton handles missing reference nodes gracefully without error', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  const headerChildren = [];
  const headerInner = {
    children: headerChildren,
    appendChild(el) { headerChildren.push(el); return el; },
    insertBefore(newEl, ref) {
      if (!ref) { headerChildren.push(newEl); return newEl; }
      const idx = headerChildren.indexOf(ref);
      if (idx !== -1) headerChildren.splice(idx, 0, newEl);
      else headerChildren.push(newEl);
      return newEl;
    },
    querySelector() { return null; } // No palette, no search
  };

  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: {
      readyState: 'complete',
      addEventListener() {},
      getElementById(id) { return null; },
      querySelector(sel) {
        if (sel === '.md-header__inner') return headerInner;
        return null;
      },
      createElement(tag) {
        return {
          tagName: tag.toUpperCase(),
          id: '',
          type: '',
          innerHTML: '',
          attributes: {},
          setAttribute(k, v) { this.attributes[k] = v; },
          addEventListener() {}
        };
      }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { injectHeaderSearchButton } = sandbox.window.__LEGAL_NAV__;
  assert.doesNotThrow(() => injectHeaderSearchButton());
  assert.strictEqual(headerChildren.length, 1, 'Button must be appended even without reference elements');
  assert.strictEqual(headerChildren[0].id, 'legal-search-btn');
});

challenge('injectHeaderSearchButton handles missing .md-header__inner without throwing', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: {
      readyState: 'complete',
      addEventListener() {},
      getElementById() { return null; },
      querySelector() { return null; }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { injectHeaderSearchButton } = sandbox.window.__LEGAL_NAV__;
  assert.doesNotThrow(() => injectHeaderSearchButton());
});

challenge('injectHeaderSearchButton reparents misplaced button into header', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  const bodyChildren = [];
  const headerChildren = [];

  const existingBtn = {
    id: 'legal-search-btn',
    parentElement: null,
    attributes: {},
    setAttribute(k, v) { this.attributes[k] = v; }
  };
  existingBtn.parentElement = { id: 'body' };
  bodyChildren.push(existingBtn);

  const headerInner = {
    children: headerChildren,
    appendChild(el) { headerChildren.push(el); el.parentElement = headerInner; return el; },
    insertBefore(newEl, ref) { headerChildren.push(newEl); newEl.parentElement = headerInner; return newEl; },
    querySelector() { return null; }
  };

  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: {
      readyState: 'complete',
      addEventListener() {},
      getElementById(id) {
        if (id === 'legal-search-btn') return existingBtn;
        return null;
      },
      querySelector(sel) {
        if (sel === '.md-header__inner') return headerInner;
        return null;
      }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { injectHeaderSearchButton } = sandbox.window.__LEGAL_NAV__;
  injectHeaderSearchButton();

  assert.strictEqual(existingBtn.parentElement, headerInner, 'Existing button must be moved into headerInner');
  assert.strictEqual(headerChildren.includes(existingBtn), true);
});

challenge('Header search button and native Material label both hook openSearch callback', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  let modalOpenCount = 0;
  let nativeLabelHooked = false;

  const headerChildren = [];
  const headerInner = {
    children: headerChildren,
    appendChild(el) { headerChildren.push(el); return el; },
    insertBefore(newEl, ref) { headerChildren.push(newEl); return newEl; },
    querySelector() { return null; }
  };

  const nativeSearchLabel = {
    addEventListener(evt, fn) {
      if (evt === 'click') {
        this.onclick = fn;
        nativeLabelHooked = true;
      }
    }
  };

  const sandbox = {
    window: {
      location: { pathname: '', search: '', hash: '' },
      addEventListener() {},
      openLegalSearchModal: () => { modalOpenCount++; }
    },
    document: {
      readyState: 'complete',
      addEventListener() {},
      getElementById() { return null; },
      querySelector(sel) {
        if (sel === '.md-header__inner') return headerInner;
        if (sel === 'label[for="__search"]') return nativeSearchLabel;
        return null;
      },
      createElement(tag) {
        return {
          tagName: tag.toUpperCase(),
          id: '',
          type: '',
          innerHTML: '',
          attributes: {},
          setAttribute(k, v) { this.attributes[k] = v; },
          addEventListener(evt, fn) { this['on' + evt] = fn; }
        };
      }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { injectHeaderSearchButton } = sandbox.window.__LEGAL_NAV__;
  injectHeaderSearchButton();

  // Test button click
  const btn = headerChildren[0];
  assert(btn.onclick, 'Button must have click listener');
  btn.onclick({ preventDefault() {} });
  assert.strictEqual(modalOpenCount, 1, 'Clicking button should increment open count to 1');

  // Test native search label click
  assert(nativeLabelHooked, 'Native search label must be hooked');
  nativeSearchLabel.onclick({ preventDefault() {}, stopPropagation() {} });
  assert.strictEqual(modalOpenCount, 2, 'Clicking native search label should increment open count to 2');
});


// ─────────────────────────────────────────────────────────────────────────────
// 2. CSS RESPONSIVE BREAKPOINTS & DARK MODE STYLING INTEGRITY
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 2: CSS Responsive Breakpoints & Slate Theme Contrast ---');

challenge('docs/css/legal.css responsive rules enforce text hiding at 768px and kbd at 480px', () => {
  const css = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'css', 'legal.css'), 'utf8');

  // Breakpoint 768px
  assert(css.includes('@media screen and (max-width: 768px)'), 'Must find media query for max-width: 768px');
  const mq768Index = css.indexOf('@media screen and (max-width: 768px)');
  const mq768Block = css.substring(mq768Index, mq768Index + 250);
  assert(mq768Block.includes('.lsb-text'), '768px rule must target .lsb-text');
  assert(mq768Block.includes('display: none'), '768px rule must set display: none on .lsb-text');

  // Breakpoint 480px
  assert(css.includes('@media screen and (max-width: 480px)'), 'Must find media query for max-width: 480px');
  const mq480Index = css.indexOf('@media screen and (max-width: 480px)');
  const mq480Block = css.substring(mq480Index, mq480Index + 250);
  assert(mq480Block.includes('.lsb-kbd') || mq480Block.includes('kbd'), '480px rule must target .lsb-kbd');
  assert(mq480Block.includes('display: none'), '480px rule must set display: none on .lsb-kbd');
  assert(mq480Block.includes('border-radius: 50%'), '480px rule must make button circular for mobile touch');
});

challenge('docs/css/legal.css provides high-contrast WCAG-compliant slate theme overrides', () => {
  const css = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'css', 'legal.css'), 'utf8');

  const requiredSelectors = [
    '[data-md-color-scheme="slate"] a.legal-link',
    '[data-md-color-scheme="slate"] span.cite-candidate',
    '[data-md-color-scheme="slate"] span.cite-ambiguous',
    '[data-md-color-scheme="slate"] .legal-anchor-highlight',
    '[data-md-color-scheme="slate"] mark.legal-search-highlight',
    '[data-md-color-scheme="slate"] #legal-search-btn',
    '[data-md-color-scheme="slate"] #legal-doc-infobar',
    '[data-md-color-scheme="slate"] #legal-nav-history',
    '[data-md-color-scheme="slate"] #legal-search-modal',
    '[data-md-color-scheme="slate"] .lsr-group-header',
    '[data-md-color-scheme="slate"] .lsr-group-count',
    '[data-md-color-scheme="slate"] .lsr-item',
    '[data-md-color-scheme="slate"] .lsr-preview mark'
  ];

  for (const sel of requiredSelectors) {
    assert(css.includes(sel), `Missing dark mode selector: ${sel}`);
  }
});

challenge('CSS files in docs/ and site/ are strictly identical bit-for-bit', () => {
  const docsCss = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'css', 'legal.css'));
  const siteCss = fs.readFileSync(path.join(PROJECT_ROOT, 'site', 'css', 'legal.css'));
  assert.strictEqual(docsCss.compare(siteCss), 0, 'site/css/legal.css differs from docs/css/legal.css');
});


// ─────────────────────────────────────────────────────────────────────────────
// 3. SEARCH MODAL RESULT GROUPING & COUNT BADGES ENGINE
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 3: Search Modal Result Grouping, Badges & Empty State Handling ---');

class MockClassList {
  constructor(el) {
    this.el = el;
    this._set = new Set();
  }
  _sync() {
    this.el.className = Array.from(this._set).join(' ');
  }
  _refresh() {
    this._set = new Set((this.el.className || '').split(/\s+/).filter(Boolean));
  }
  add(...classes) {
    this._refresh();
    classes.forEach(c => this._set.add(c));
    this._sync();
  }
  remove(...classes) {
    this._refresh();
    classes.forEach(c => this._set.delete(c));
    this._sync();
  }
  contains(c) {
    this._refresh();
    return this._set.has(c);
  }
  toggle(c) {
    this._refresh();
    if (this._set.has(c)) this._set.delete(c);
    else this._set.add(c);
    this._sync();
  }
}

class MockElement {
  constructor(tagName) {
    this.tagName = tagName.toUpperCase();
    this.className = '';
    this.classList = new MockClassList(this);
    this.children = [];
    this.attributes = {};
    this.innerHTML = '';
    this.textContent = '';
    this.href = '';
    this.eventListeners = {};
    this.parentElement = null;
  }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k] || null; }
  appendChild(child) {
    this.children.push(child);
    child.parentElement = this;
    return child;
  }
  querySelectorAll(sel) {
    const results = [];
    const cleanSel = sel.replace(/^\./, '');
    function traverse(el) {
      for (const c of el.children) {
        if (c.className && c.className.split(/\s+/).includes(cleanSel)) {
          results.push(c);
        }
        traverse(c);
      }
    }
    traverse(this);
    return results;
  }
  addEventListener(evt, fn) {
    this.eventListeners[evt] = fn;
  }
  trigger(evt, payload = {}) {
    if (this.eventListeners[evt]) this.eventListeners[evt](payload);
  }
  scrollIntoView() {}
}

function createSearchHarness() {
  const searchCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_search.js'), 'utf8');

  const resultsContainer = new MockElement('div');
  const statusEl = new MockElement('div');
  const inputEl = new MockElement('input');
  inputEl.value = '';

  const domStore = {
    'legal-search-results': resultsContainer,
    'legal-search-status': statusEl,
    'legal-search-input': inputEl
  };

  const sandbox = {
    window: {
      location: { pathname: 'luat-dau-tu/L143-2025-QH15.html', search: '', hash: '' },
      addEventListener() {}
    },
    document: {
      readyState: 'complete',
      getElementById(id) { return domStore[id] || null; },
      querySelector() { return null; },
      addEventListener() {},
      createElement(tag) { return new MockElement(tag); },
      body: new MockElement('body')
    },
    performance: { now: () => 42 },
    sessionStorage: {
      _data: {},
      getItem(k) { return this._data[k] || null; },
      setItem(k, v) { this._data[k] = String(v); }
    }
  };

  vm.createContext(sandbox);
  vm.runInContext(searchCode, sandbox);

  return {
    window: sandbox.window,
    search: sandbox.window.__LEGAL_SEARCH__,
    resultsContainer,
    statusEl,
    inputEl,
    MockElement
  };
}

challenge('renderResults groups results into legal hierarchy (L143-2025-QH15 -> ND96-2026-CP -> TT55-2026-BTC)', () => {
  const { search, resultsContainer, statusEl } = createSearchHarness();

  // Adversarially feed unordered items: TT55 first, ND96 second, L143 third
  const mockResults = [
    {
      doc: {
        location: 'luat-dau-tu/TT55-2026-BTC.html#TT55-2026-BTC-D1',
        doc_id: 'TT55-2026-BTC',
        title: 'Điều 1. Phạm vi điều chỉnh TT55',
        text: 'Nội dung thông tư.',
        norm_title: 'dieu 1. pham vi dieu chinh tt55',
        norm_text: 'noi dung thong tu.'
      },
      score: 100
    },
    {
      doc: {
        location: 'luat-dau-tu/ND96-2026-CP.html#ND96-2026-CP-D10',
        doc_id: 'ND96-2026-CP',
        title: 'Điều 10. Nguyên tắc ND96',
        text: 'Nội dung nghị định.',
        norm_title: 'dieu 10. nguyen tac nd96',
        norm_text: 'noi dung nghi dinh.'
      },
      score: 200
    },
    {
      doc: {
        location: 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D5',
        doc_id: 'L143-2025-QH15',
        title: 'Điều 5. Chính sách đầu tư L143',
        text: 'Nội dung luật đầu tư.',
        norm_title: 'dieu 5. chinh sach dau tu l143',
        norm_text: 'noi dung luat dau tu.'
      },
      score: 300
    }
  ];

  search.renderResults(mockResults, 'dau tu', '0.8');

  // Verify group ordering
  const groups = resultsContainer.children.filter(c => c.className === 'lsr-group');
  assert.strictEqual(groups.length, 3, `Expected 3 groups, found ${groups.length}`);

  // Group 0 must be L143-2025-QH15
  const g0Header = groups[0].children.find(c => c.className === 'lsr-group-header');
  assert(g0Header, 'Group 0 must have header');
  assert(g0Header.innerHTML.includes('L143-2025-QH15'), `Group 0 header must include L143-2025-QH15: ${g0Header.innerHTML}`);
  assert(g0Header.innerHTML.includes('1 kết quả'), `Group 0 count badge must say 1 kết quả`);

  // Group 1 must be ND96-2026-CP
  const g1Header = groups[1].children.find(c => c.className === 'lsr-group-header');
  assert(g1Header, 'Group 1 must have header');
  assert(g1Header.innerHTML.includes('ND96-2026-CP'), `Group 1 header must include ND96-2026-CP: ${g1Header.innerHTML}`);
  assert(g1Header.innerHTML.includes('1 kết quả'), `Group 1 count badge must say 1 kết quả`);

  // Group 2 must be TT55-2026-BTC
  const g2Header = groups[2].children.find(c => c.className === 'lsr-group-header');
  assert(g2Header, 'Group 2 must have header');
  assert(g2Header.innerHTML.includes('TT55-2026-BTC'), `Group 2 header must include TT55-2026-BTC: ${g2Header.innerHTML}`);
  assert(g2Header.innerHTML.includes('1 kết quả'), `Group 2 count badge must say 1 kết quả`);

  // Verify status summary includes counts of all 3
  assert(statusEl.textContent.includes('Tìm thấy 3 kết quả: L143-2025-QH15 (1) • ND96-2026-CP (1) • TT55-2026-BTC (1)'), `Status mismatch: ${statusEl.textContent}`);
});

challenge('renderResults handles empty search results with .lsr-empty and escapes special chars', () => {
  const { search, resultsContainer, statusEl } = createSearchHarness();

  const xssQuery = '<script>alert("xss")</script>';
  search.renderResults([], xssQuery, '0.1');

  assert.strictEqual(resultsContainer.children.length, 0, 'No group containers when results are empty');
  assert(resultsContainer.innerHTML.includes('lsr-empty'), 'Must render .lsr-empty markup');
  assert(!resultsContainer.innerHTML.includes('<script>'), 'Must escape script tags in empty query display');
  assert(resultsContainer.innerHTML.includes('&lt;script&gt;'), 'Must HTML-escape query string');
  assert(statusEl.textContent.includes('Không tìm thấy kết quả phù hợp'), 'Status bar must show no results found message');
});


// ─────────────────────────────────────────────────────────────────────────────
// 4. KEYBOARD ARROW NAVIGATION ACROSS GROUPS & ENTER SELECTION
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 4: Keyboard Arrow Navigation Across Group Boundaries ---');

challenge('Keyboard navigation seamlessly crosses document group boundaries', () => {
  const harness = createSearchHarness();
  const { search, resultsContainer, inputEl } = harness;

  // Create 2 groups: Group 1 (L143) with 2 items, Group 2 (ND96) with 2 items
  const mockResults = [
    {
      doc: {
        location: 'luat-dau-tu/L143-2025-QH15.html#D1',
        doc_id: 'L143-2025-QH15',
        title: 'L143 Điều 1',
        text: 'Nội dung điều 1',
        norm_title: 'l143 dieu 1',
        norm_text: 'noi dung dieu 1'
      }
    },
    {
      doc: {
        location: 'luat-dau-tu/L143-2025-QH15.html#D2',
        doc_id: 'L143-2025-QH15',
        title: 'L143 Điều 2',
        text: 'Nội dung điều 2',
        norm_title: 'l143 dieu 2',
        norm_text: 'noi dung dieu 2'
      }
    },
    {
      doc: {
        location: 'luat-dau-tu/ND96-2026-CP.html#D10',
        doc_id: 'ND96-2026-CP',
        title: 'ND96 Điều 10',
        text: 'Nội dung điều 10',
        norm_title: 'nd96 dieu 10',
        norm_text: 'noi dung dieu 10'
      }
    },
    {
      doc: {
        location: 'luat-dau-tu/ND96-2026-CP.html#D11',
        doc_id: 'ND96-2026-CP',
        title: 'ND96 Điều 11',
        text: 'Nội dung điều 11',
        norm_title: 'nd96 dieu 11',
        norm_text: 'noi dung dieu 11'
      }
    }
  ];

  search.renderResults(mockResults, 'dieu', '0.5');

  const items = resultsContainer.querySelectorAll('.lsr-item');
  assert.strictEqual(items.length, 4, `Expected 4 items across 2 groups, got ${items.length}`);

  // Verify data-index attributes are sequential: 0, 1, 2, 3
  for (let i = 0; i < 4; i++) {
    assert.strictEqual(items[i].getAttribute('data-index'), String(i), `Item ${i} must have data-index="${i}"`);
  }

  // Initial state: index 0 is active
  assert(items[0].className.includes('lsr-active'), 'First item must initially be active');
  assert(!items[1].className.includes('lsr-active'), 'Second item must not be active');

  // Trigger ArrowDown on inputEl
  inputEl.trigger('keydown', { key: 'ArrowDown', preventDefault() {} });
  assert(!items[0].className.includes('lsr-active'), 'Item 0 no longer active');
  assert(items[1].className.includes('lsr-active'), 'Item 1 active after 1st ArrowDown');

  // Trigger ArrowDown again: moves across group boundary from Group 1 (index 1) to Group 2 (index 2)!
  inputEl.trigger('keydown', { key: 'ArrowDown', preventDefault() {} });
  assert(!items[1].className.includes('lsr-active'), 'Item 1 no longer active');
  assert(items[2].className.includes('lsr-active'), 'Item 2 (Group 2 first item) active after crossing group boundary!');

  // Trigger ArrowDown again: moves to index 3 (last item)
  inputEl.trigger('keydown', { key: 'ArrowDown', preventDefault() {} });
  assert(items[3].className.includes('lsr-active'), 'Item 3 active');

  // Trigger ArrowDown at end: wraps around back to index 0!
  inputEl.trigger('keydown', { key: 'ArrowDown', preventDefault() {} });
  assert(items[0].className.includes('lsr-active'), 'ArrowDown at bottom wraps back to index 0!');

  // Trigger ArrowUp at top: wraps around to index 3 (last item)!
  inputEl.trigger('keydown', { key: 'ArrowUp', preventDefault() {} });
  assert(items[3].className.includes('lsr-active'), 'ArrowUp at top wraps to index 3!');

  // Trigger ArrowUp: moves from Group 2 (index 2) back to Group 1 (index 1)!
  inputEl.trigger('keydown', { key: 'ArrowUp', preventDefault() {} });
  assert(items[2].className.includes('lsr-active'), 'Item 2 active');
  inputEl.trigger('keydown', { key: 'ArrowUp', preventDefault() {} });
  assert(items[1].className.includes('lsr-active'), 'Item 1 active (reverse boundary crossing)');
});

challenge('Mouseenter hover updates active index and keyboard continues smoothly from hovered item', () => {
  const harness = createSearchHarness();
  const { search, resultsContainer, inputEl } = harness;

  const mockResults = [
    { doc: { location: 'L143-2025-QH15.html#D1', doc_id: 'L143-2025-QH15', title: 'D1', text: 'T1', norm_title: 'd1', norm_text: 't1' } },
    { doc: { location: 'L143-2025-QH15.html#D2', doc_id: 'L143-2025-QH15', title: 'D2', text: 'T2', norm_title: 'd2', norm_text: 't2' } },
    { doc: { location: 'ND96-2026-CP.html#D3', doc_id: 'ND96-2026-CP', title: 'D3', text: 'T3', norm_title: 'd3', norm_text: 't3' } }
  ];

  search.renderResults(mockResults, 'd', '0.2');
  const items = resultsContainer.querySelectorAll('.lsr-item');

  // Hover over item at index 2 (ND96)
  items[2].trigger('mouseenter');
  assert(items[2].className.includes('lsr-active'), 'Hovered item 2 must gain lsr-active');
  assert(!items[0].className.includes('lsr-active'), 'Item 0 must lose lsr-active');

  // Press ArrowDown: must proceed from index 2 -> wraps to index 0
  inputEl.trigger('keydown', { key: 'ArrowDown', preventDefault() {} });
  assert(items[0].className.includes('lsr-active'), 'ArrowDown after hover on item 2 wraps to index 0');
});

challenge('Enter key navigates to selected item without throwing when results are empty', () => {
  const harness = createSearchHarness();
  const { inputEl } = harness;

  // Press Enter with 0 results
  assert.doesNotThrow(() => {
    inputEl.trigger('keydown', { key: 'Enter', preventDefault() {} });
  }, 'Pressing Enter with empty results must not throw error');
});


// ─────────────────────────────────────────────────────────────────────────────
// 5. QUERY PARAMETER INJECTION (?highlight=) & URL / FRAGMENT SAFETY
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 5: Query Parameter Injection & URL Safety Under Special Characters ---');

challenge('withHighlightQuery correctly places ?highlight= before #anchor fragment', () => {
  const { search } = createSearchHarness();

  const testCases = [
    {
      url: 'ND96-2026-CP.html#ND96-2026-CP-D14',
      q: 'uu dai',
      expected: 'ND96-2026-CP.html?highlight=uu%20dai#ND96-2026-CP-D14'
    },
    {
      url: 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D1',
      q: 'ưu đãi đầu tư',
      expected: 'luat-dau-tu/L143-2025-QH15.html?highlight=%C6%B0u%20%C4%91%C3%A3i%20%C4%91%E1%BA%A7u%20t%C6%B0#L143-2025-QH15-D1'
    },
    {
      url: 'doc.html?filter=all#frag',
      q: 'test',
      expected: 'doc.html?filter=all&highlight=test#frag'
    },
    {
      url: 'doc.html',
      q: 'simple',
      expected: 'doc.html?highlight=simple'
    },
    {
      url: 'doc.html#frag',
      q: '',
      expected: 'doc.html#frag'
    }
  ];

  for (const tc of testCases) {
    const res = search.withHighlightQuery(tc.url, tc.q);
    assert.strictEqual(res, tc.expected, `Mismatch for ${tc.url} + "${tc.q}"`);
  }
});

challenge('withHighlightQuery handles adversarial query strings safely', () => {
  const { search } = createSearchHarness();

  const complexQuery = 'Điều 14 & "đầu tư" <mới> 100% #1';
  const url = 'doc.html#anchor';
  const res = search.withHighlightQuery(url, complexQuery);

  // Must not have unencoded &, ", <, >, %, # inside query parameter
  assert(res.endsWith('#anchor'), 'Anchor hash must remain at the very end');
  const queryPart = res.substring(res.indexOf('?highlight=') + 11, res.indexOf('#anchor'));
  assert(!queryPart.includes(' '), 'Spaces must be encoded (%20)');
  assert(!queryPart.includes('#'), 'Hash must be encoded or separated');
  assert(!queryPart.includes('<'), 'Angles must be encoded');
  assert(!queryPart.includes('"'), 'Quotes must be encoded');
});


// ─────────────────────────────────────────────────────────────────────────────
// 6. REAL OFFLINE SEARCH ENGINE & INDEX INTEGRITY
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 6: Real Offline Search Engine & Index Integrity ---');

challenge('Search index site/js/search_index.js exists, >= 1.8MB, valid index, contains all 3 documents (B5 K3b: MkDocs JSON gone)', () => {
  // E-K3-04 (K3b B5): plugin search của MkDocs tắt — chỉ mục duy nhất là site/js/search_index.js của ô tìm
  const indexPath = path.join(PROJECT_ROOT, 'site', 'js', 'search_index.js');
  assert(fs.existsSync(indexPath) && !fs.existsSync(path.join(PROJECT_ROOT, 'site', 'search', 'search_index.json')), `search_index.js not found at ${indexPath} or MkDocs search_index.json still built`);
  const stats = fs.statSync(indexPath);
  assert(stats.size >= 1800000, `search_index.js size too small: ${stats.size} bytes (expected >= 1.8MB)`);

  const parsed = JSON.parse(fs.readFileSync(indexPath, 'utf8').replace(/^window\.__SEARCH_INDEX__ = /, '').replace(/;\s*$/, ''));
  assert(parsed.docs && Array.isArray(parsed.docs), 'search_index.js must contain docs array');
  assert(parsed.docs.length > 200, `Expected > 200 documents, got ${parsed.docs.length}`);

  const hasL143 = parsed.docs.some(d => (d.location || '').includes('L143'));
  const hasND96 = parsed.docs.some(d => (d.location || '').includes('ND96'));
  const hasTT55 = parsed.docs.some(d => (d.location || '').includes('TT55'));

  assert(hasL143, 'search_index.json must contain L143-2025-QH15 entries');
  assert(hasND96, 'search_index.json must contain ND96-2026-CP entries');
  assert(hasTT55, 'search_index.json must contain TT55-2026-BTC entries');
});

challenge('Live search on search_index.js generates multi-document groups with correct count badges', () => {
  // Load real search_index.js and real legal_search.js
  const searchIndexPath = path.join(PROJECT_ROOT, 'site', 'js', 'search_index.js');
  const searchIndexCode = fs.readFileSync(searchIndexPath, 'utf8');
  const legalSearchCode = fs.readFileSync(path.join(PROJECT_ROOT, 'site', 'js', 'legal_search.js'), 'utf8');

  const harness = createSearchHarness();
  const sandbox = {
    window: harness.window,
    document: {
      readyState: 'complete',
      getElementById(id) {
        if (id === 'legal-search-results') return harness.resultsContainer;
        if (id === 'legal-search-status') return harness.statusEl;
        if (id === 'legal-search-input') return harness.inputEl;
        return null;
      },
      querySelector() { return null; },
      addEventListener() {},
      createElement(tag) { return new harness.MockElement(tag); },
      body: new harness.MockElement('body')
    },
    performance: { now: () => 100 },
    sessionStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(searchIndexCode, sandbox);
  vm.runInContext(legalSearchCode, sandbox);

  const { searchIndex, renderResults } = sandbox.window.__LEGAL_SEARCH__;
  const results = searchIndex('uu dai dau tu', 25);
  assert(results.length >= 5, `Expected >= 5 search results for 'uu dai dau tu', got ${results.length}`);

  renderResults(results, 'uu dai dau tu', '1.5');

  const groups = harness.resultsContainer.children.filter(c => c.className === 'lsr-group');
  assert(groups.length >= 2, `Expected >= 2 document groups for 'uu dai dau tu', found ${groups.length}`);

  // Check each group has a header and count badge
  let totalItemsInGroups = 0;
  for (const g of groups) {
    const header = g.children.find(c => c.className === 'lsr-group-header');
    assert(header, 'Each group must have a .lsr-group-header');
    assert(header.innerHTML.includes('lsr-group-count'), 'Header must contain lsr-group-count element');
    assert(header.innerHTML.includes('kết quả'), `Count badge must say 'kết quả', got: ${header.innerHTML}`);

    const groupItems = g.querySelectorAll('.lsr-item');
    assert(groupItems.length > 0, 'Group must contain at least 1 item');
    totalItemsInGroups += groupItems.length;
  }
  assert.strictEqual(totalItemsInGroups, results.length, 'Sum of group items must match total search results count');
});

console.log('\n===============================================================');
console.log(`CHALLENGER M8-2 VERDICT: ${passCount} PASSED, ${failCount} FAILED`);
console.log('===============================================================\n');

if (failCount > 0) {
  process.exit(1);
}
