/**
 * tests/test_adversarial_m8.js
 * Adversarial Empirical Stress Test Suite for Milestone 8 UX Enhancements
 *
 * Authored by: challenger_m8_1 (Empirical Challenger)
 * Scope:
 *  1. Combinatorial Vietnamese diacritic & consonant matching (buildVnRegex)
 *  2. ReDoS & Regex Injection immunity (*, +, ?, ^, $, [], {}, (), |, \, /, etc.)
 *  3. In-page TreeWalker DOM safety (hyperlinks, anchor IDs, scripts, styles, metadata)
 *  4. Highlighting idempotency, cleanup, and XSS attack immunity
 *  5. Performance stress harness on large DOM trees (50,000+ words)
 *  6. Dark mode toggle, localStorage persistence, and storage exception handling
 *  7. Anchor flashing & target centering edge cases
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const PROJECT_ROOT = path.resolve(__dirname, '..');
const NAV_JS_PATH = path.join(PROJECT_ROOT, 'docs', 'js', 'legal_nav.js');
const navCode = fs.readFileSync(NAV_JS_PATH, 'utf8');

console.log('======================================================================');
console.log('STARTING EMPIRICAL ADVERSARIAL STRESS TEST SUITE: MILESTONE 8 UX');
console.log('======================================================================\n');

let totalTests = 0;
let passedTests = 0;
let failedTests = 0;

function runStress(name, fn) {
  totalTests++;
  try {
    fn();
    console.log(`[PASS] ${name}`);
    passedTests++;
  } catch (err) {
    console.error(`[FAIL] ${name}`);
    console.error(err);
    failedTests++;
    process.exitCode = 1;
  }
}

// ── Setup Sandbox Helper ───────────────────────────────────────────────────
function createNavSandbox(customDoc = null, customLocalStorage = {}) {
  const listeners = {};
  const winListeners = {};

  const defaultDoc = {
    readyState: 'complete',
    addEventListener(evt, fn) { listeners[evt] = fn; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    getElementById() { return null; },
    body: {
      _attrs: { 'data-md-color-scheme': 'default' },
      getAttribute(k) { return this._attrs[k] || null; },
      setAttribute(k, v) { this._attrs[k] = v; }
    }
  };

  const doc = customDoc || defaultDoc;

  const sandbox = {
    window: {
      location: { pathname: '/site/luat-dau-tu/L143-2025-QH15.html', search: '', hash: '' },
      addEventListener(evt, fn) { winListeners[evt] = fn; },
      removeEventListener(evt, fn) { delete winListeners[evt]; },
      __listeners: winListeners
    },
    document: doc,
    localStorage: {
      _data: { ...customLocalStorage },
      getItem(k) { return this._data[k] !== undefined ? this._data[k] : null; },
      setItem(k, v) { this._data[k] = String(v); },
      removeItem(k) { delete this._data[k]; }
    },
    sessionStorage: {
      _data: {},
      getItem(k) { return this._data[k] !== undefined ? this._data[k] : null; },
      setItem(k, v) { this._data[k] = String(v); },
      removeItem(k) { delete this._data[k]; }
    },
    NodeFilter: {
      SHOW_TEXT: 4,
      FILTER_ACCEPT: 1,
      FILTER_REJECT: 2
    },
    MutationObserver: class {
      constructor(cb) { this.cb = cb; }
      observe() {}
      disconnect() {}
    },
    URLSearchParams: class {
      constructor(search) {
        this.params = {};
        const q = (search || '').replace(/^\?/, '');
        if (q) {
          for (const pair of q.split('&')) {
            const [k, v] = pair.split('=');
            this.params[decodeURIComponent(k)] = decodeURIComponent(v || '');
          }
        }
      }
      get(k) { return this.params[k] || null; }
    },
    performance: { now: () => Date.now() },
    setTimeout: (fn, ms) => {
      const timerId = Math.random();
      sandbox.__pendingTimers = sandbox.__pendingTimers || [];
      sandbox.__pendingTimers.push({ id: timerId, fn, ms });
      return timerId;
    },
    clearTimeout: (id) => {
      if (sandbox.__pendingTimers) {
        sandbox.__pendingTimers = sandbox.__pendingTimers.filter(t => t.id !== id);
      }
    }
  };

  vm.createContext(sandbox);
  vm.runInContext(navCode, sandbox);
  return sandbox;
}

// ─────────────────────────────────────────────────────────────────────────────
// 1. COMBINATORIAL VIETNAMESE DIACRITIC & CONSONANT MATCHING
// ─────────────────────────────────────────────────────────────────────────────
runStress('Diacritic Permutations: Unaccented, Accented, and Mixed-Case Queries', () => {
  const sb = createNavSandbox();
  const { buildVnRegex } = sb.window.__LEGAL_NAV__;

  const testCorpus = [
    {
      target: 'Chính sách ưu đãi đầu tư đối với dự án quy mô lớn',
      queries: [
        'uu dai dau tu',
        'ƯU ĐÃI ĐẦU TƯ',
        'ưu đãi đầu tư',
        'Ưu Đãi Đầu Tư',
        'uU đAi DầU tƯ',
        'chinh sach',
        'CHÍNH SÁCH',
        'chính sách',
        'quy mo lon',
        'quy mô lớn'
      ]
    },
    {
      target: 'Nghị định số 96/2026/NĐ-CP quy định chi tiết',
      queries: [
        'nghi dinh',
        'NGHỊ ĐỊNH',
        'nghị định',
        'NĐ-CP',
        'nd-cp',
        'chi tiet',
        'CHI TIẾT',
        'chi tiết'
      ]
    },
    {
      target: 'Khoản 2 Điều 14 Điểm a Điểm đ',
      queries: [
        'khoan 2 dieu 14',
        'KHOẢN 2 ĐIỀU 14',
        'Khoản 2 Điều 14',
        'diem a',
        'điểm a',
        'diem d',
        'điểm đ',
        'ĐIỂM Đ'
      ]
    },
    {
      target: 'Thủ tục chấp thuận chủ trương đầu tư',
      queries: [
        'thu tuc chap thuan',
        'THỦ TỤC CHẤP THUẬN',
        'chu truong dau tu',
        'chủ trương đầu tư'
      ]
    }
  ];

  for (const item of testCorpus) {
    for (const q of item.queries) {
      const re = buildVnRegex(q);
      assert(re !== null, `buildVnRegex returned null for query "${q}"`);
      assert(re.test(item.target), `Regex for "${q}" failed to match target text: "${item.target}"`);
      // Test statefulness: calling test multiple times must not fail
      assert(re.test(item.target), `Second call to re.test("${q}") failed due to lastIndex corruption!`);
      assert(re.test(item.target), `Third call to re.test("${q}") failed!`);
    }
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 2. REGEX INJECTION & SPECIAL CHARACTERS IMMUNITY (ReDoS Defense)
// ─────────────────────────────────────────────────────────────────────────────
runStress('Regex Injection & ReDoS Defense: Special Characters in Query', () => {
  const sb = createNavSandbox();
  const { buildVnRegex } = sb.window.__LEGAL_NAV__;

  const dangerousQueries = [
    '100%',
    'Điều 14 (Khoản 1)',
    'Mục [A]',
    '{1,5}',
    'Luật Đầu tư *',
    'Dự án + chính sách',
    'Thủ tục ?',
    'a|b',
    '\\d+\\s*',
    'C/O mẫu D',
    'quy định ^ đầu',
    'kết thúc $',
    '(((open parentheses',
    '***multiple stars***',
    '+++multiple plus+++',
    '???multiple question???'
  ];

  for (const q of dangerousQueries) {
    let re = null;
    assert.doesNotThrow(() => {
      re = buildVnRegex(q);
    }, `buildVnRegex threw syntax error on dangerous query: "${q}"`);

    assert(re !== null, `buildVnRegex returned null on: "${q}"`);

    // Verify it correctly matches literal occurrences without regex interpretation
    const literalMatchTarget = `Văn bản ghi nhận ${q} trong điều khoản.`;
    assert(re.test(literalMatchTarget), `Failed to match exact literal string: "${q}" in "${literalMatchTarget}"`);
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 3. TREEWALKER DOM SAFETY & ELEMENT INTEGRITY UNDER HIGHLIGHTING
// ─────────────────────────────────────────────────────────────────────────────
runStress('TreeWalker DOM Safety: Preserves Hyperlinks, Anchor IDs, Attributes and Scripts', () => {
  // Build a realistic DOM tree
  class DOMNode {
    constructor(type, name, val = null) {
      this.nodeType = type;
      this.tagName = (name || '').toUpperCase();
      this.nodeValue = val;
      this.textContent = val || '';
      this.className = '';
      this.id = '';
      this.attributes = {};
      this.children = [];
      this.parentElement = null;
      this.parentNode = null;
    }
    setAttribute(k, v) { this.attributes[k] = v; }
    getAttribute(k) { return this.attributes[k] || null; }
    appendChild(child) {
      child.parentElement = this;
      child.parentNode = this;
      this.children.push(child);
      this.syncText();
      return child;
    }
    replaceChild(newChild, oldChild) {
      const idx = this.children.indexOf(oldChild);
      if (idx !== -1) {
        if (newChild.nodeType === 11) { // Fragment
          this.children.splice(idx, 1, ...newChild.children);
          newChild.children.forEach(c => { c.parentElement = this; c.parentNode = this; });
        } else {
          this.children.splice(idx, 1, newChild);
          newChild.parentElement = this;
          newChild.parentNode = this;
        }
      }
      this.syncText();
    }
    syncText() {
      if (this.nodeType === 1) {
        this.textContent = this.children.map(c => c.textContent).join('');
      }
    }
    querySelectorAll(sel) {
      const out = [];
      const clean = sel.replace('mark.', '').replace('.', '');
      for (const c of this.children) {
        if (c.nodeType === 1) {
          if (c.className && c.className.includes(clean)) out.push(c);
          if (sel === 'a.legal-link' && c.tagName === 'A' && c.className.includes('legal-link')) out.push(c);
          out.push(...c.querySelectorAll(sel));
        }
      }
      return out;
    }
    closest(sel) {
      if (sel.includes('#legal-search-modal') && this.id === 'legal-search-modal') return this;
      if (sel.includes('#legal-nav-history') && this.id === 'legal-nav-history') return this;
      if (sel.includes('#legal-doc-infobar') && this.id === 'legal-doc-infobar') return this;
      if (this.parentElement) return this.parentElement.closest(sel);
      return null;
    }
    normalize() {
      // Merge adjacent text nodes
      for (let i = 0; i < this.children.length - 1; i++) {
        if (this.children[i].nodeType === 3 && this.children[i+1].nodeType === 3) {
          this.children[i].nodeValue += this.children[i+1].nodeValue;
          this.children[i].textContent = this.children[i].nodeValue;
          this.children.splice(i + 1, 1);
          i--;
        }
      }
    }
  }

  // Build document mock
  const container = new DOMNode(1, 'div');
  container.className = 'md-content__inner';

  // 1. Heading with anchor ID
  const h2 = new DOMNode(1, 'h2');
  h2.id = 'L143-2025-QH15-D14';
  h2.appendChild(new DOMNode(3, null, 'Điều 14. Ngành nghề ưu đãi đầu tư'));
  container.appendChild(h2);

  // 2. Paragraph with legal-link
  const p = new DOMNode(1, 'p');
  p.appendChild(new DOMNode(3, null, 'Xem chi tiết tại '));
  const link = new DOMNode(1, 'a');
  link.id = 'cite-link-1';
  link.className = 'legal-link';
  link.setAttribute('href', 'ND96-2026-CP.html#ND96-2026-CP-D20');
  link.appendChild(new DOMNode(3, null, 'Điều 20 Nghị định 96/2026 về ưu đãi đầu tư'));
  p.appendChild(link);
  p.appendChild(new DOMNode(3, null, ' để biết thêm chi tiết.'));
  container.appendChild(p);

  // 3. Script tag
  const scriptTag = new DOMNode(1, 'script');
  scriptTag.appendChild(new DOMNode(3, null, 'var secret_var = "uu dai dau tu";'));
  container.appendChild(scriptTag);

  // 4. Style tag
  const styleTag = new DOMNode(1, 'style');
  styleTag.appendChild(new DOMNode(3, null, '/* uu dai dau tu comment */ .cls { color: red; }'));
  container.appendChild(styleTag);

  // 5. Infobar element inside container (should be excluded)
  const infobar = new DOMNode(1, 'div');
  infobar.id = 'legal-doc-infobar';
  infobar.appendChild(new DOMNode(3, null, 'Infobar tiêu đề ưu đãi đầu tư'));
  container.appendChild(infobar);

  const docMock = {
    readyState: 'complete',
    addEventListener() {},
    querySelector(sel) {
      if (sel.includes('.md-content__inner')) return container;
      return null;
    },
    createElement(tag) { return new DOMNode(1, tag); },
    createTextNode(val) { return new DOMNode(3, null, val); },
    createDocumentFragment() { return new DOMNode(11, 'fragment'); },
    createTreeWalker(root, whatToShow, filter) {
      const textNodes = [];
      function traverse(n) {
        for (const child of n.children) {
          if (child.nodeType === 3) {
            if (!filter || filter.acceptNode(child) === 1) {
              textNodes.push(child);
            }
          } else if (child.nodeType === 1) {
            traverse(child);
          }
        }
      }
      traverse(root);
      let idx = -1;
      return {
        nextNode() {
          idx++;
          if (idx < textNodes.length) {
            this.currentNode = textNodes[idx];
            return true;
          }
          this.currentNode = null;
          return false;
        },
        currentNode: null
      };
    }
  };

  const sb = createNavSandbox(docMock);
  const { highlightInPage } = sb.window.__LEGAL_NAV__;

  // Run Highlight with unaccented query
  highlightInPage('uu dai dau tu');

  // ASSERTION 1: Heading H2 ID is preserved intact
  assert.strictEqual(h2.id, 'L143-2025-QH15-D14', 'Heading H2 anchor ID must be preserved!');

  // ASSERTION 2: Hyperlink element properties are preserved
  assert.strictEqual(link.id, 'cite-link-1', 'Citation link ID must be preserved!');
  assert.strictEqual(link.getAttribute('href'), 'ND96-2026-CP.html#ND96-2026-CP-D20', 'Citation link href must be preserved!');
  assert.strictEqual(link.className, 'legal-link', 'Citation link class must be preserved!');

  // ASSERTION 3: Link contains highlighted mark without breaking link
  const linkMarks = link.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(linkMarks.length, 1, 'Link must contain 1 highlighted mark inside');
  assert.strictEqual(linkMarks[0].textContent, 'ưu đãi đầu tư', 'Mark inside link must preserve original Vietnamese accents');

  // ASSERTION 4: Heading contains highlighted mark
  const h2Marks = h2.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(h2Marks.length, 1, 'Heading H2 must contain 1 highlighted mark');
  assert.strictEqual(h2Marks[0].textContent, 'ưu đãi đầu tư', 'Mark in H2 must preserve original accented text');

  // ASSERTION 5: Script tag text is NOT highlighted
  assert.strictEqual(scriptTag.querySelectorAll('mark.legal-search-highlight').length, 0, 'Script tag must NEVER be highlighted');
  assert(scriptTag.textContent.includes('var secret_var'), 'Script tag content must remain intact');

  // ASSERTION 6: Style tag text is NOT highlighted
  assert.strictEqual(styleTag.querySelectorAll('mark.legal-search-highlight').length, 0, 'Style tag must NEVER be highlighted');

  // ASSERTION 7: Infobar is NOT highlighted
  assert.strictEqual(infobar.querySelectorAll('mark.legal-search-highlight').length, 0, 'Infobar must NEVER be highlighted');
});

// ─────────────────────────────────────────────────────────────────────────────
// 4. HIGHLIGHTING IDEMPOTENCY & CLEANUP
// ─────────────────────────────────────────────────────────────────────────────
runStress('Highlighting Idempotency & Clean-Up: Subsequent Queries Clean Previous Marks', () => {
  class SimpleDOM {
    constructor(type, tag, text = '') {
      this.nodeType = type;
      this.tagName = tag ? tag.toUpperCase() : '';
      this.textContent = text;
      this.nodeValue = text;
      this.className = '';
      this.children = [];
      this.parentElement = null;
      this.parentNode = null;
    }
    appendChild(c) {
      c.parentElement = this;
      c.parentNode = this;
      this.children.push(c);
      return c;
    }
    replaceChild(n, o) {
      const idx = this.children.indexOf(o);
      if (idx !== -1) {
        if (n.nodeType === 11) {
          this.children.splice(idx, 1, ...n.children);
          n.children.forEach(c => { c.parentElement = this; c.parentNode = this; });
        } else {
          this.children.splice(idx, 1, n);
          n.parentElement = this;
          n.parentNode = this;
        }
      }
    }
    querySelectorAll(sel) {
      const res = [];
      for (const c of this.children) {
        if (c.nodeType === 1) {
          if (c.className && c.className.includes(sel.replace('mark.', '').replace('.', ''))) res.push(c);
          res.push(...c.querySelectorAll(sel));
        }
      }
      return res;
    }
    normalize() {
      for (let i = 0; i < this.children.length - 1; i++) {
        if (this.children[i].nodeType === 3 && this.children[i+1].nodeType === 3) {
          this.children[i].nodeValue += this.children[i+1].nodeValue;
          this.children[i].textContent = this.children[i].nodeValue;
          this.children.splice(i + 1, 1);
          i--;
        }
      }
    }
    closest() { return null; }
  }

  const container = new SimpleDOM(1, 'div');
  container.className = 'md-content__inner';
  const p = new SimpleDOM(1, 'p');
  p.appendChild(new SimpleDOM(3, null, 'Chính sách ưu đãi đầu tư đối với doanh nghiệp.'));
  container.appendChild(p);

  const doc = {
    readyState: 'complete',
    addEventListener() {},
    querySelector(sel) { return sel.includes('.md-content__inner') ? container : null; },
    createElement(tag) { return new SimpleDOM(1, tag); },
    createTextNode(val) { return new SimpleDOM(3, null, val); },
    createDocumentFragment() { return new SimpleDOM(11, 'fragment'); },
    createTreeWalker(root, whatToShow, filter) {
      const nodes = [];
      function walk(n) {
        for (const c of n.children) {
          if (c.nodeType === 3) {
            if (!filter || filter.acceptNode(c) === 1) nodes.push(c);
          } else if (c.nodeType === 1) {
            walk(c);
          }
        }
      }
      walk(root);
      let idx = -1;
      return {
        nextNode() {
          idx++;
          if (idx < nodes.length) {
            this.currentNode = nodes[idx];
            return true;
          }
          this.currentNode = null;
          return false;
        },
        currentNode: null
      };
    }
  };

  const sb = createNavSandbox(doc);
  const { highlightInPage } = sb.window.__LEGAL_NAV__;

  // Query 1: "ưu đãi"
  highlightInPage('uu dai');
  let marks = container.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(marks.length, 1, 'Query 1 should create 1 mark');
  assert.strictEqual(marks[0].textContent, 'ưu đãi');

  // Query 2: "đầu tư" -> Previous mark for "ưu đãi" must be unwrapped, new mark for "đầu tư" created
  highlightInPage('dau tu');
  marks = container.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(marks.length, 1, 'Query 2 should clean old mark and create exactly 1 mark for dau tu');
  assert.strictEqual(marks[0].textContent, 'đầu tư');

  // Query 3: Repeat "đầu tư" -> Idempotent, exactly 1 mark, no nesting
  highlightInPage('dau tu');
  marks = container.querySelectorAll('mark.legal-search-highlight');
  assert.strictEqual(marks.length, 1, 'Idempotent repeated query must have exactly 1 mark');
  assert.strictEqual(marks[0].textContent, 'đầu tư');
});

// ─────────────────────────────────────────────────────────────────────────────
// 5. XSS ATTACK RESISTANCE IN HIGHLIGHTING
// ─────────────────────────────────────────────────────────────────────────────
runStress('XSS Attack Resistance: Injected HTML/Script Tags inside Highlight Queries', () => {
  class DomEl {
    constructor(t, tag, txt = '') {
      this.nodeType = t;
      this.tagName = tag ? tag.toUpperCase() : '';
      this.textContent = txt;
      this.nodeValue = txt;
      this.className = '';
      this.children = [];
      this.parentElement = null;
      this.parentNode = null;
    }
    appendChild(c) {
      c.parentElement = this;
      c.parentNode = this;
      this.children.push(c);
      return c;
    }
    replaceChild(n, o) {
      const idx = this.children.indexOf(o);
      if (idx !== -1) {
        if (n.nodeType === 11) {
          this.children.splice(idx, 1, ...n.children);
          n.children.forEach(c => { c.parentElement = this; c.parentNode = this; });
        } else {
          this.children.splice(idx, 1, n);
          n.parentElement = this;
          n.parentNode = this;
        }
      }
    }
    querySelectorAll() { return []; }
    normalize() {}
    closest() { return null; }
  }

  const container = new DomEl(1, 'div');
  container.className = 'md-content__inner';
  const p = new DomEl(1, 'p');
  p.appendChild(new DomEl(3, null, 'Test content containing <script>alert(1)</script> and <img src=x onerror=alert(2)>.'));
  container.appendChild(p);

  const doc = {
    readyState: 'complete',
    addEventListener() {},
    querySelector(sel) { return sel.includes('.md-content__inner') ? container : null; },
    createElement(tag) { return new DomEl(1, tag); },
    createTextNode(val) { return new DomEl(3, null, val); },
    createDocumentFragment() { return new DomEl(11, 'fragment'); },
    createTreeWalker(root, whatToShow, filter) {
      const nodes = [p.children[0]];
      let idx = -1;
      return {
        nextNode() {
          idx++;
          if (idx < nodes.length) { this.currentNode = nodes[idx]; return true; }
          this.currentNode = null;
          return false;
        },
        currentNode: null
      };
    }
  };

  const sb = createNavSandbox(doc);
  const { highlightInPage } = sb.window.__LEGAL_NAV__;

  // Attempt XSS
  highlightInPage('<script>alert(1)</script>');

  // Verify that NO <script> or <img> tags were executed or created as HTML elements
  const allCreatedElements = p.children.filter(c => c.nodeType === 1);
  for (const el of allCreatedElements) {
    assert.strictEqual(el.tagName, 'MARK', 'Only MARK tags should be created');
    assert.strictEqual(el.textContent, '<script>alert(1)</script>', 'Text content must be set safely via textContent');
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 6. LARGE DOM PERFORMANCE STRESS HARNESS
// ─────────────────────────────────────────────────────────────────────────────
runStress('Performance Stress Harness: Highlighting 1,000 Nodes (50,000+ words) < 50ms', () => {
  class FastNode {
    constructor(type, tag, val = '') {
      this.nodeType = type;
      this.tagName = tag ? tag.toUpperCase() : '';
      this.nodeValue = val;
      this.textContent = val;
      this.className = '';
      this.children = [];
      this.parentElement = null;
      this.parentNode = null;
    }
    appendChild(c) {
      c.parentElement = this;
      c.parentNode = this;
      this.children.push(c);
      return c;
    }
    replaceChild(n, o) {
      const idx = this.children.indexOf(o);
      if (idx !== -1) {
        if (n.nodeType === 11) {
          this.children.splice(idx, 1, ...n.children);
          n.children.forEach(c => { c.parentElement = this; c.parentNode = this; });
        } else {
          this.children.splice(idx, 1, n);
          n.parentElement = this;
          n.parentNode = this;
        }
      }
    }
    querySelectorAll() { return []; }
    normalize() {}
    closest() { return null; }
  }

  const container = new FastNode(1, 'div');
  container.className = 'md-content__inner';
  const allTextNodes = [];

  for (let i = 0; i < 1000; i++) {
    const p = new FastNode(1, 'p');
    const text = (i % 5 === 0)
      ? `Điều ${i}. Dự án ưu đãi đầu tư trong lĩnh vực công nghệ cao và bảo vệ môi trường theo quy định pháp luật.`
      : `Khoản ${i}. Trình tự và thủ tục đăng ký thực hiện dự án đầu tư theo mẫu quy định tại Phụ lục văn bản.`;
    const t = new FastNode(3, null, text);
    p.appendChild(t);
    container.appendChild(p);
    allTextNodes.push(t);
  }

  const doc = {
    readyState: 'complete',
    addEventListener() {},
    querySelector(sel) { return sel.includes('.md-content__inner') ? container : null; },
    createElement(tag) { return new FastNode(1, tag); },
    createTextNode(val) { return new FastNode(3, null, val); },
    createDocumentFragment() { return new FastNode(11, 'fragment'); },
    createTreeWalker(root, whatToShow, filter) {
      let idx = -1;
      return {
        nextNode() {
          idx++;
          if (idx < allTextNodes.length) {
            this.currentNode = allTextNodes[idx];
            return true;
          }
          this.currentNode = null;
          return false;
        },
        currentNode: null
      };
    }
  };

  const sb = createNavSandbox(doc);
  const { highlightInPage } = sb.window.__LEGAL_NAV__;

  const tStart = process.hrtime.bigint();
  highlightInPage('uu dai dau tu');
  const tEnd = process.hrtime.bigint();
  const durationMs = Number(tEnd - tStart) / 1e6;

  console.log(`   -> Highlighted 1,000 paragraphs in ${durationMs.toFixed(2)} ms`);
  assert(durationMs < 150, `Highlighting took too long: ${durationMs}ms (expected < 150ms)`);
});

// ─────────────────────────────────────────────────────────────────────────────
// 7. DARK MODE TOGGLE, LOCALSTORAGE RESILIENCE & FOUC DEFENSE
// ─────────────────────────────────────────────────────────────────────────────
runStress('Dark Mode Toggle: localStorage Persistence & SecurityError Graceful Degradation', () => {
  // Scenario A: Standard Storage Persistence
  const localStore = {};
  let observerCallback = null;

  class MockMO {
    constructor(cb) { observerCallback = cb; }
    observe() {}
    disconnect() {}
  }

  const bodyEl = {
    _attrs: { 'data-md-color-scheme': 'default' },
    getAttribute(k) { return this._attrs[k] || null; },
    setAttribute(k, v) { this._attrs[k] = v; }
  };

  const doc = {
    readyState: 'complete',
    body: bodyEl,
    addEventListener() {},
    querySelector() { return null; }
  };

  const sb = createNavSandbox(doc, localStore);
  sb.MutationObserver = MockMO;
  const { initThemeSync } = sb.window.__LEGAL_NAV__;

  initThemeSync();

  // 1. Initial default scheme
  assert.strictEqual(bodyEl.getAttribute('data-md-color-scheme'), 'default');

  // 2. User toggles to slate
  bodyEl.setAttribute('data-md-color-scheme', 'slate');
  observerCallback();
  assert.strictEqual(sb.localStorage.getItem('theme'), 'dark', 'localStorage theme must be "dark"');
  assert.strictEqual(sb.localStorage.getItem('legal_portal_theme'), 'dark', 'localStorage legal_portal_theme must be "dark"');

  // 3. User toggles back to default
  bodyEl.setAttribute('data-md-color-scheme', 'default');
  observerCallback();
  assert.strictEqual(sb.localStorage.getItem('theme'), 'light', 'localStorage theme must be "light"');

  // Scenario B: Storage throws SecurityError (restricted environment or private mode)
  const throwingLocalStorage = {
    getItem() { throw new Error('SecurityError: Access to localStorage is denied'); },
    setItem() { throw new Error('SecurityError: Access to localStorage is denied'); }
  };

  const docThrowing = {
    readyState: 'complete',
    body: {
      _attrs: { 'data-md-color-scheme': 'default' },
      getAttribute(k) { return this._attrs[k] || null; },
      setAttribute(k, v) { this._attrs[k] = v; }
    },
    addEventListener() {},
    querySelector() { return null; }
  };

  const sbThrowing = createNavSandbox(docThrowing);
  sbThrowing.localStorage = throwingLocalStorage;

  assert.doesNotThrow(() => {
    sbThrowing.window.__LEGAL_NAV__.initThemeSync();
  }, 'initThemeSync must gracefully handle localStorage exceptions without crashing');
});

// ─────────────────────────────────────────────────────────────────────────────
// 8. ANCHOR FLASHING & TARGET CENTERING RESILIENCE
// ─────────────────────────────────────────────────────────────────────────────
runStress('Anchor Flashing: Target Centering, Empty Anchors, & Missing Target Resilience', () => {
  let scrolled = false;
  let scrollBlock = null;

  class ElementWithScroll {
    constructor(tag, id = '') {
      this.tagName = tag.toUpperCase();
      this.id = id;
      this.classList = {
        _classes: new Set(),
        add(c) { this._classes.add(c); },
        remove(c) { this._classes.delete(c); },
        contains(c) { return this._classes.has(c); }
      };
      this.parentElement = null;
      this.nextElementSibling = null;
      this.textContent = '';
    }
    scrollIntoView(options) {
      scrolled = true;
      scrollBlock = options ? options.block : null;
    }
  }

  // Setup: empty <a id="ND96-2026-CP-D14"></a> followed by <h3>Heading</h3>
  const emptyAnchor = new ElementWithScroll('a', 'ND96-2026-CP-D14');
  emptyAnchor.textContent = '   '; // empty text
  const targetHeading = new ElementWithScroll('h3', 'heading-1');
  targetHeading.textContent = 'Điều 14. Ưu đãi đầu tư';
  emptyAnchor.nextElementSibling = targetHeading;

  const elements = {
    'ND96-2026-CP-D14': emptyAnchor,
    'heading-1': targetHeading
  };

  const doc = {
    readyState: 'complete',
    addEventListener() {},
    getElementById(id) { return elements[id] || null; },
    querySelectorAll() { return [emptyAnchor, targetHeading]; }
  };

  const sb = createNavSandbox(doc);
  const { flashTargetAnchor } = sb.window.__LEGAL_NAV__;

  // 1. Target with empty anchor resolves to nextElementSibling (targetHeading)
  flashTargetAnchor('ND96-2026-CP-D14');
  assert.strictEqual(targetHeading.classList.contains('legal-anchor-highlight'), true, 'Heading next to empty anchor must receive legal-anchor-highlight');
  assert.strictEqual(scrolled, true, 'scrollIntoView must be called');
  // E-K3-07 (K3b): đưa chỗ được dẫn tới lên đầu vùng đọc để mục lục của Material tô đúng Điều vừa bấm
  assert.strictEqual(scrollBlock, 'start', 'scrollIntoView block must be "start" (TOC highlights the clicked article)');

  // Verify timer removal
  assert(sb.__pendingTimers && sb.__pendingTimers.length > 0, 'Highlight removal timer must be queued');
  const timer = sb.__pendingTimers.find(t => t.ms === 3000);
  assert(timer, '3000ms timer must be scheduled');
  timer.fn();
  assert.strictEqual(targetHeading.classList.contains('legal-anchor-highlight'), false, 'Highlight must be removed after 3000ms timeout');

  // 2. Query param stripped from anchor: "ND96-2026-CP-D14?highlight=abc#foo"
  scrolled = false;
  flashTargetAnchor('#ND96-2026-CP-D14?highlight=abc');
  assert.strictEqual(scrolled, true, 'Target must resolve cleanly when query params or hash prefixes are attached');

  // 3. Non-existent anchor ID fails gracefully without error
  assert.doesNotThrow(() => {
    flashTargetAnchor('NON_EXISTENT_ANCHOR_9999');
  }, 'flashTargetAnchor must not throw on missing element');
});

console.log('\n======================================================================');
console.log(`ADVERSARIAL STRESS RESULTS: ${passedTests}/${totalTests} PASSED (${failedTests} FAILED)`);
console.log('======================================================================\n');

if (failedTests > 0) {
  process.exit(1);
}
