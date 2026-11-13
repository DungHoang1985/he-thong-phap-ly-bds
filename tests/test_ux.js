/**
 * tests/test_ux.js
 * Automated Verification Suite for Milestone 8 (R4: UX Enhancements)
 *
 * Verifies:
 * 1. mkdocs.yml dual palette & font: false configuration
 * 2. Scoped [data-md-color-scheme="slate"] CSS rules & grouping styles in legal.css
 * 3. legal_nav.js theme synchronization (localStorage <-> data-md-color-scheme)
 * 4. In-page diacritic-insensitive keyword highlighting (buildVnRegex & highlightInPage)
 * 5. Header search button (#legal-search-btn) dynamic injection & click handler
 * 6. Grouped search results with document count badges & ?highlight= URL generation
 *
 * Runs under Node.js v24+.
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const PROJECT_ROOT = path.resolve(__dirname, '..');

console.log('===============================================================');
console.log('RUNNING MILESTONE 8 UX ENHANCEMENTS TEST SUITE (Node.js)');
console.log('===============================================================\n');

let passedTests = 0;
let totalTests = 0;

function runTest(name, fn) {
  totalTests++;
  try {
    fn();
    console.log(`PASS: ${name}`);
    passedTests++;
  } catch (err) {
    console.error(`FAIL: ${name}`);
    console.error(err);
    process.exitCode = 1;
  }
}

// -------------------------------------------------------------
// Test 1: mkdocs.yml Configuration Verification
// -------------------------------------------------------------
runTest('mkdocs.yml contains dual palette (default & slate) and font: false', () => {
  const mkdocsPath = path.join(PROJECT_ROOT, 'mkdocs.yml');
  assert(fs.existsSync(mkdocsPath), `mkdocs.yml not found at ${mkdocsPath}`);
  const content = fs.readFileSync(mkdocsPath, 'utf8');

  assert(content.includes('font: false'), 'mkdocs.yml must have font: false');
  assert(content.includes('scheme: default'), 'mkdocs.yml must include default light palette');
  assert(content.includes('scheme: slate'), 'mkdocs.yml must include slate dark palette');
  assert(content.includes('material/weather-night'), 'mkdocs.yml must include weather-night icon for light mode toggle');
  assert(content.includes('material/weather-sunny'), 'mkdocs.yml must include weather-sunny icon for dark mode toggle');
  assert(content.includes('extra_javascript:'), 'mkdocs.yml must define extra_javascript');
  assert(!content.includes('js/search_index.js'), 'mkdocs.yml must NOT preload js/search_index.js (B5 K3b: loaded when the search box opens)');
  assert(content.includes('js/legal_search.js'), 'mkdocs.yml must register js/legal_search.js');
  assert(content.includes('js/legal_nav.js'), 'mkdocs.yml must register js/legal_nav.js');
});

// -------------------------------------------------------------
// Test 2: CSS Rules Validation in docs/css/legal.css & site/css/legal.css
// -------------------------------------------------------------
function verifyUxCss(filePath) {
  assert(fs.existsSync(filePath), `CSS file not found: ${filePath}`);
  const css = fs.readFileSync(filePath, 'utf8');

  // 1. #legal-search-btn & responsive queries
  assert(css.includes('#legal-search-btn {'), 'Missing #legal-search-btn styling');
  assert(css.includes('#legal-search-btn .lsb-icon'), 'Missing #legal-search-btn .lsb-icon');
  assert(css.includes('#legal-search-btn .lsb-kbd'), 'Missing #legal-search-btn .lsb-kbd');
  assert(css.includes('@media screen and (max-width: 768px)'), 'Missing 768px responsive query');
  assert(css.includes('@media screen and (max-width: 480px)'), 'Missing 480px responsive query');

  // 2. Grouping classes & badges
  assert(css.includes('.lsr-group {'), 'Missing .lsr-group styling');
  assert(css.includes('.lsr-group-header {'), 'Missing .lsr-group-header styling');
  assert(css.includes('.lsr-group-title {'), 'Missing .lsr-group-title styling');
  assert(css.includes('.lsr-group-count {'), 'Missing .lsr-group-count styling');
  assert(css.includes('.lsr-doc-L143-2025-QH15'), 'Missing .lsr-doc-L143-2025-QH15 badge');
  assert(css.includes('.lsr-doc-ND96-2026-CP'), 'Missing .lsr-doc-ND96-2026-CP badge');
  assert(css.includes('.lsr-doc-TT55-2026-BTC'), 'Missing .lsr-doc-TT55-2026-BTC badge');

  // 3. In-page search highlight mark
  assert(css.includes('mark.legal-search-highlight'), 'Missing mark.legal-search-highlight styling');

  // 4. Slate dark mode overrides
  assert(css.includes('[data-md-color-scheme="slate"] a.legal-link'), 'Missing slate citation link styling');
  assert(css.includes('[data-md-color-scheme="slate"] span.cite-candidate'), 'Missing slate candidate link styling');
  assert(css.includes('[data-md-color-scheme="slate"] span.cite-ambiguous'), 'Missing slate ambiguous link styling');
  assert(css.includes('[data-md-color-scheme="slate"] .legal-anchor-highlight'), 'Missing slate anchor highlight');
  assert(css.includes('[data-md-color-scheme="slate"] mark.legal-search-highlight'), 'Missing slate mark highlight');
  assert(css.includes('[data-md-color-scheme="slate"] #legal-search-btn'), 'Missing slate header search button');
  assert(css.includes('[data-md-color-scheme="slate"] #legal-doc-infobar'), 'Missing slate infobar');
  assert(css.includes('[data-md-color-scheme="slate"] #legal-nav-history'), 'Missing slate nav history');
  assert(css.includes('[data-md-color-scheme="slate"] .md-typeset .admonition.note'), 'Missing slate admonitions');
  assert(css.includes('[data-md-color-scheme="slate"] #legal-search-modal'), 'Missing slate search modal');
  assert(css.includes('[data-md-color-scheme="slate"] .lsr-group-header'), 'Missing slate group header');
  assert(css.includes('[data-md-color-scheme="slate"] #legal-search-footer'), 'Missing slate search footer');
}

runTest('docs/css/legal.css contains all required UX & Dark Mode rules', () => {
  verifyUxCss(path.join(PROJECT_ROOT, 'docs', 'css', 'legal.css'));
});

runTest('site/css/legal.css is synchronized with all required UX & Dark Mode rules', () => {
  verifyUxCss(path.join(PROJECT_ROOT, 'site', 'css', 'legal.css'));
});

// -------------------------------------------------------------
// Test 3: Vietnamese Diacritic Regular Expression Builder (legal_nav.js)
// -------------------------------------------------------------
runTest('buildVnRegex correctly matches Vietnamese diacritics and consonants', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  // Create isolated sandbox
  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: { readyState: 'complete', addEventListener() {}, querySelector() { return null; } },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  assert(sandbox.window.__LEGAL_NAV__, 'window.__LEGAL_NAV__ must be exported');
  const { buildVnRegex } = sandbox.window.__LEGAL_NAV__;
  assert.strictEqual(typeof buildVnRegex, 'function', 'buildVnRegex must be a function');

  // Test 1: Unaccented query matches accented text
  const re1 = buildVnRegex('uu dai dau tu');
  assert(re1.test('ưu đãi đầu tư'), 'Unaccented "uu dai dau tu" must match "ưu đãi đầu tư"');
  assert(re1.test('Ưu đãi đầu tư'), 'Must match capitalized "Ưu đãi đầu tư"');
  assert(re1.test('ƯU ĐÃI ĐẦU TƯ'), 'Must match uppercase "ƯU ĐÃI ĐẦU TƯ"');

  // Test 2: Consonant 'd' matches 'đ' and 'd'
  const re2 = buildVnRegex('dieu 14');
  assert(re2.test('Điều 14'), 'Unaccented "dieu 14" must match "Điều 14"');
  assert(re2.test('điều 14'), 'Must match lowercase "điều 14"');

  // Test 3: Multiple spaces matching
  const re3 = buildVnRegex('uu  dai');
  assert(re3.test('ưu   đãi'), 'Multi-space pattern must match multiple spaces');

  // Test 4: Returns null on empty
  assert.strictEqual(buildVnRegex(''), null, 'Empty string must return null');
});

// -------------------------------------------------------------
// Test 4: In-Page Keyword Highlighting via TreeWalker
// -------------------------------------------------------------
runTest('highlightInPage wraps text node matches in mark.legal-search-highlight', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js'), 'utf8');

  // Setup DOM mock with TreeWalker
  class MockTextNode {
    constructor(text, parent) {
      this.nodeType = 3;
      this.nodeValue = text;
      this.textContent = text;
      this.parentElement = parent;
      this.parentNode = parent;
    }
  }

  class MockElement {
    constructor(tagName, parent = null) {
      this.nodeType = 1;
      this.tagName = tagName.toUpperCase();
      this.className = '';
      this.children = [];
      this.parentElement = parent;
      this.parentNode = parent;
    }
    appendChild(child) {
      child.parentElement = this;
      child.parentNode = this;
      this.children.push(child);
      return child;
    }
    replaceChild(newChild, oldChild) {
      const idx = this.children.indexOf(oldChild);
      if (idx !== -1) {
        if (newChild.nodeType === 11) { // DocumentFragment
          this.children.splice(idx, 1, ...newChild.children);
          newChild.children.forEach(c => { c.parentElement = this; c.parentNode = this; });
        } else {
          this.children.splice(idx, 1, newChild);
          newChild.parentElement = this;
          newChild.parentNode = this;
        }
      }
    }
    querySelectorAll(sel) {
      const results = [];
      for (const c of this.children) {
        if (c.nodeType === 1) {
          if (c.className && c.className.includes(sel.replace('mark.', '').replace('.', ''))) {
            results.push(c);
          }
          results.push(...c.querySelectorAll(sel));
        }
      }
      return results;
    }
    normalize() {}
    closest(sel) { return null; }
  }

  class MockFragment {
    constructor() {
      this.nodeType = 11;
      this.children = [];
    }
    appendChild(child) {
      this.children.push(child);
      return child;
    }
  }

  const container = new MockElement('div');
  container.className = 'md-content__inner';

  const p1 = new MockElement('p', container);
  container.appendChild(p1);
  const t1 = new MockTextNode('Chính sách ưu đãi đầu tư đối với doanh nghiệp công nghệ cao.', p1);
  p1.appendChild(t1);

  const documentMock = {
    readyState: 'complete',
    addEventListener() {},
    querySelector(sel) {
      if (sel.includes('.md-content__inner')) return container;
      return null;
    },
    createElement(tag) {
      return new MockElement(tag);
    },
    createTextNode(text) {
      return new MockTextNode(text, null);
    },
    createDocumentFragment() {
      return new MockFragment();
    },
    createTreeWalker(root, whatToShow, filter) {
      const collected = [];
      function walk(node) {
        for (const child of node.children) {
          if (child.nodeType === 3) {
            if (!filter || filter.acceptNode(child) === 1) {
              collected.push(child);
            }
          } else if (child.nodeType === 1) {
            walk(child);
          }
        }
      }
      walk(root);
      let idx = -1;
      return {
        nextNode() {
          idx++;
          if (idx < collected.length) {
            this.currentNode = collected[idx];
            return true;
          }
          this.currentNode = null;
          return false;
        },
        currentNode: null
      };
    }
  };

  const sandbox = {
    window: { location: { pathname: '', search: '', hash: '' }, addEventListener() {} },
    document: documentMock,
    NodeFilter: { SHOW_TEXT: 4, FILTER_ACCEPT: 1, FILTER_REJECT: 2 },
    sessionStorage: { getItem() { return null; }, setItem() {} },
    localStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { highlightInPage } = sandbox.window.__LEGAL_NAV__;
  highlightInPage('uu dai dau tu');

  // Verify that the paragraph now contains mark.legal-search-highlight
  const marks = container.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(marks.length, 1, `Expected 1 highlighted mark, found ${marks.length}`);
  assert.strictEqual(marks[0].textContent, 'ưu đãi đầu tư', 'Mark must preserve original accented text');
});

// -------------------------------------------------------------
// Test 5: Theme Synchronization (Dark Mode localStorage <-> data-md-color-scheme)
// -------------------------------------------------------------
runTest('initThemeSync bi-directionally synchronizes theme with localStorage', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js/legal_nav.js'), 'utf8');

  let observedCallback = null;
  class MockMutationObserver {
    constructor(cb) {
      observedCallback = cb;
    }
    observe() {}
    disconnect() {}
  }

  const localStorageStore = {};
  const bodyMock = {
    _attrs: { 'data-md-color-scheme': 'default' },
    getAttribute(name) { return this._attrs[name] || null; },
    setAttribute(name, val) { this._attrs[name] = val; }
  };

  const windowListeners = {};
  const sandbox = {
    window: {
      location: { pathname: '', search: '', hash: '' },
      addEventListener(evt, fn) { windowListeners[evt] = fn; }
    },
    document: {
      readyState: 'complete',
      body: bodyMock,
      addEventListener() {},
      querySelector() { return null; }
    },
    MutationObserver: MockMutationObserver,
    localStorage: {
      getItem(k) { return localStorageStore[k] || null; },
      setItem(k, v) { localStorageStore[k] = String(v); }
    },
    sessionStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);

  const { initThemeSync } = sandbox.window.__LEGAL_NAV__;
  initThemeSync();

  // Test A: Initial toggle to slate sets localStorage 'theme' to 'dark'
  bodyMock.setAttribute('data-md-color-scheme', 'slate');
  assert(observedCallback, 'MutationObserver callback must be registered');
  observedCallback();
  assert.strictEqual(localStorageStore['theme'], 'dark', 'localStorage theme must be updated to dark');
  assert.strictEqual(localStorageStore['legal_portal_theme'], 'dark', 'localStorage legal_portal_theme must be dark');

  // Test B: Toggle back to default sets localStorage 'theme' to 'light'
  bodyMock.setAttribute('data-md-color-scheme', 'default');
  observedCallback();
  assert.strictEqual(localStorageStore['theme'], 'light', 'localStorage theme must be updated to light');

  // Test C: External storage event triggers scheme change on body
  assert(windowListeners['storage'], 'storage event listener must be hooked');
  windowListeners['storage']({ key: 'theme', newValue: 'dark' });
  assert.strictEqual(bodyMock.getAttribute('data-md-color-scheme'), 'slate', 'body scheme must sync to slate on storage event');
});

// -------------------------------------------------------------
// Test 6: Header Search Button Injection into .md-header__inner
// -------------------------------------------------------------
runTest('injectHeaderSearchButton injects #legal-search-btn into .md-header__inner', () => {
  const navCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js/legal_nav.js'), 'utf8');

  let modalOpened = false;
  const headerInner = {
    children: [],
    appendChild(el) { this.children.push(el); return el; },
    insertBefore(newEl, ref) {
      const idx = this.children.indexOf(ref);
      if (idx !== -1) this.children.splice(idx, 0, newEl);
      else this.children.push(newEl);
      return newEl;
    },
    querySelector(sel) { return null; }
  };

  const sandbox = {
    window: {
      location: { pathname: '', search: '', hash: '' },
      addEventListener() {},
      openLegalSearchModal: () => { modalOpened = true; }
    },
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
          setAttribute(k, v) { this[k] = v; },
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

  assert.strictEqual(headerInner.children.length, 1, 'Search button must be inserted into header');
  const btn = headerInner.children[0];
  assert.strictEqual(btn.id, 'legal-search-btn', 'Button id must be legal-search-btn');
  assert(btn.innerHTML.includes('Ctrl K'), 'Button must show Ctrl K badge');

  // Trigger button click
  btn.onclick({ preventDefault() {} });
  assert.strictEqual(modalOpened, true, 'Clicking header button must call openLegalSearchModal');
});

// -------------------------------------------------------------
// Test 7: Grouped Search Results & withHighlightQuery Link Generation
// -------------------------------------------------------------
runTest('renderResults groups results by document with badges & counts, and appends ?highlight=', () => {
  const searchCode = fs.readFileSync(path.join(PROJECT_ROOT, 'docs', 'js/legal_search.js'), 'utf8');

  // Mock DOM elements for search UI
  const resultsContainer = {
    children: [],
    innerHTML: '',
    appendChild(child) { this.children.push(child); return child; },
    querySelectorAll(sel) {
      const list = [];
      function gather(el) {
        for (const c of el.children || []) {
          if (c.className && c.className.includes(sel.replace('.', ''))) list.push(c);
          gather(c);
        }
      }
      gather(resultsContainer);
      return list;
    }
  };

  const statusEl = { textContent: '' };

  const domElements = {
    'legal-search-results': resultsContainer,
    'legal-search-status': statusEl
  };

  const sandbox = {
    window: {
      location: { pathname: 'D:/ANTIGRAVITY/project 7/legal-portal/site/luat-dau-tu/L143-2025-QH15.html', hash: '' },
      addEventListener() {}
    },
    document: {
      readyState: 'complete',
      getElementById(id) { return domElements[id] || null; },
      querySelector() { return null; },
      addEventListener() {},
      createElement(tag) {
        return {
          tagName: tag.toUpperCase(),
          className: '',
          href: '',
          innerHTML: '',
          children: [],
          attributes: {},
          setAttribute(k, v) { this.attributes[k] = v; },
          appendChild(c) { this.children.push(c); return c; },
          addEventListener() {}
        };
      },
      body: { appendChild() {} }
    },
    performance: { now: () => 100 },
    sessionStorage: { getItem() { return null; }, setItem() {} }
  };
  vm.createContext(sandbox);
  vm.runInContext(searchCode, sandbox);

  const { renderResults, withHighlightQuery } = sandbox.window.__LEGAL_SEARCH__;
  assert.strictEqual(typeof withHighlightQuery, 'function', 'withHighlightQuery must be exported');

  // Test URL with highlight
  const url1 = withHighlightQuery('ND96-2026-CP.html#ND96-2026-CP-D14', 'uu dai dau tu');
  assert.strictEqual(url1, 'ND96-2026-CP.html?highlight=uu%20dai%20dau%20tu#ND96-2026-CP-D14');

  const url2 = withHighlightQuery('../index.html', 'uu dai');
  assert.strictEqual(url2, '../index.html?highlight=uu%20dai');

  // Mock search results spanning 2 documents: L143-2025-QH15 and ND96-2026-CP
  const mockResults = [
    {
      doc: {
        location: 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14',
        doc_id: 'L143-2025-QH15',
        title: 'Điều 14. Ưu đãi đầu tư',
        text: 'Chính sách ưu đãi đầu tư đối với dự án.',
        norm_title: 'dieu 14. uu dai dau tu',
        norm_text: 'chinh sach uu dai dau tu doi voi du an.'
      },
      score: 15820
    },
    {
      doc: {
        location: 'luat-dau-tu/ND96-2026-CP.html#ND96-2026-CP-D20',
        doc_id: 'ND96-2026-CP',
        title: 'Điều 20. Nguyên tắc áp dụng ưu đãi',
        text: 'Nguyên tắc ưu đãi đầu tư và thủ tục.',
        norm_title: 'dieu 20. nguyen tac ap dung uu dai',
        norm_text: 'nguyen tac uu dai dau tu va thu tuc.'
      },
      score: 15200
    },
    {
      doc: {
        location: 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D15',
        doc_id: 'L143-2025-QH15',
        title: 'Điều 15. Ngành nghề ưu đãi đầu tư',
        text: 'Danh mục ngành nghề ưu đãi đầu tư.',
        norm_title: 'dieu 15. nganh nghe uu dai dau tu',
        norm_text: 'danh muc nganh nghe uu dai dau tu.'
      },
      score: 14500
    }
  ];

  renderResults(mockResults, 'uu dai dau tu', '1.2');

  // Verify grouping container and headers
  const groups = resultsContainer.children.filter(c => c.className === 'lsr-group');
  assert.strictEqual(groups.length, 2, `Expected 2 document groups (L143 and ND96), found ${groups.length}`);

  // Group 1: L143-2025-QH15 with 2 items
  const g1Header = groups[0].children.find(c => c.className === 'lsr-group-header');
  assert(g1Header, 'Group 1 must contain a .lsr-group-header');
  assert(g1Header.innerHTML.includes('2 kết quả'), 'Group 1 count badge must show 2 kết quả');
  assert(g1Header.innerHTML.includes('L143'), 'Group 1 badge must include L143');

  // Group 2: ND96-2026-CP with 1 item
  const g2Header = groups[1].children.find(c => c.className === 'lsr-group-header');
  assert(g2Header, 'Group 2 must contain a .lsr-group-header');
  assert(g2Header.innerHTML.includes('1 kết quả'), 'Group 2 count badge must show 1 kết quả');

  // Verify all item links have ?highlight=
  const allItems = resultsContainer.querySelectorAll('.lsr-item');
  assert.strictEqual(allItems.length, 3, `Expected 3 total items, found ${allItems.length}`);
  for (const item of allItems) {
    assert(item.href.includes('?highlight=uu%20dai%20dau%20tu'), `Item href must contain ?highlight= param: ${item.href}`);
  }

  // Verify status bar summary
  assert(statusEl.textContent.includes('L143-2025-QH15 (2)'), 'Status must include L143-2025-QH15 (2)');
  assert(statusEl.textContent.includes('ND96-2026-CP (1)'), 'Status must include ND96-2026-CP (1)');
});

console.log(`\n===============================================================`);
console.log(`MILESTONE 8 TEST RESULTS: ${passedTests}/${totalTests} PASSED`);
console.log(`===============================================================\n`);

if (passedTests !== totalTests) {
  process.exit(1);
}
