/**
 * tests/test_challenger_m6_it2.js
 * Empirical Challenger Test Suite for Milestone 6 Iteration 2
 * Evaluates performance, protocol compliance, snippet safety, and latency bottlenecks.
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

console.log('================================================================================');
console.log('CHALLENGER M6 IT2: INDEPENDENT EMPIRICAL VERIFICATION SUITE');
console.log('================================================================================\n');

// 1. Environment Setup
function setupVM() {
  const domElements = {};
  const windowMock = {
    location: {
      pathname: 'D:/ANTIGRAVITY/project 7/legal-portal/site/luat-dau-tu/ND96-2026-CP.html',
      hash: ''
    },
    sessionStorage: {
      _data: {},
      getItem(k) { return this._data[k] || null; },
      setItem(k, v) { this._data[k] = String(v); },
      removeItem(k) { delete this._data[k]; },
      clear() { this._data = {}; }
    },
    performance: {
      now: () => {
        const hr = process.hrtime();
        return hr[0] * 1000 + hr[1] / 1e6;
      }
    }
  };

  const documentMock = {
    readyState: 'complete',
    createElement: (tag) => {
      const el = {
        tagName: tag.toUpperCase(),
        id: '',
        className: '',
        classList: {
          _classes: new Set(),
          add(c) { this._classes.add(c); el.className = Array.from(this._classes).join(' '); },
          remove(c) { this._classes.delete(c); el.className = Array.from(this._classes).join(' '); },
          contains(c) { return this._classes.has(c); }
        },
        innerHTML: '',
        textContent: '',
        value: '',
        children: [],
        appendChild(c) {
          if (c.id) domElements[c.id] = c;
          this.children.push(c);
          return c;
        },
        addEventListener() {},
        focus() {},
        scrollIntoView() {}
      };
      return el;
    },
    getElementById: (id) => domElements[id] || null,
    // legal_search.js (createSearchUI) looks up the MkDocs header to place the search button;
    // this sandbox has no header, so the button falls back to document.body.
    querySelector: () => null,
    addEventListener: () => {},
    dispatchEvent: () => {},
    body: {
      children: [],
      appendChild(c) {
        if (c.id) domElements[c.id] = c;
        this.children.push(c);
        return c;
      }
    }
  };

  const sandbox = {
    window: windowMock,
    document: documentMock,
    sessionStorage: windowMock.sessionStorage,
    performance: windowMock.performance,
    console: console,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout
  };
  vm.createContext(sandbox);

  const indexPath = path.join(__dirname, '..', 'site', 'js', 'search_index.js');
  const searchJsPath = path.join(__dirname, '..', 'site', 'js', 'legal_search.js');
  vm.runInContext(fs.readFileSync(indexPath, 'utf-8'), sandbox);
  vm.runInContext(fs.readFileSync(searchJsPath, 'utf-8'), sandbox);

  return { sandbox, engine: sandbox.window.__LEGAL_SEARCH__, index: sandbox.window.__SEARCH_INDEX__ };
}

const { sandbox, engine, index } = setupVM();
const { stripVN, searchIndex, highlightMatches, extractSnippet, resolveResultUrl } = engine;
const docs = index.docs;

let passedTests = 0;
let totalTests = 0;

function test(name, fn) {
  totalTests++;
  try {
    fn();
    passedTests++;
    console.log(`[PASS] ${name}`);
  } catch (err) {
    console.error(`[FAIL] ${name}: ${err.message}`);
  }
}

// ── TEST SUITE 1: Single-Digit Article Query Latency & Isolation (Điều 1 - Điều 9)
console.log('\n--- 1. Single-Digit Article Isolation & Latency (< 5ms) ---');
for (let d = 1; d <= 9; d++) {
  test(`Single-digit query "Điều ${d}" latency < 5ms and zero leak`, () => {
    const q = `Điều ${d}`;
    const runs = [];
    let results = [];
    for (let i = 0; i < 10; i++) {
      const t0 = sandbox.performance.now();
      results = searchIndex(q, 30);
      runs.push(sandbox.performance.now() - t0);
    }
    const avg = runs.reduce((a, b) => a + b, 0) / runs.length;
    assert(avg < 5.0, `Latency ${avg.toFixed(3)}ms exceeded 5ms`);
    
    // Check leak
    const targetRe = new RegExp(`^Điều ${d}[\\.\\s:]`, 'i');
    const leaks = results.filter(r => !targetRe.test(r.doc.title) && !new RegExp(`(^|[^\\p{L}])Điều\\s+${d}(?![0-9])`, 'iu').test(r.doc.title));
    assert.strictEqual(leaks.length, 0, `Query "${q}" leaked non-target articles: ${leaks.map(l => l.doc.title).join(', ')}`);
    assert(results.length > 0, `Query "${q}" returned no results`);
  });
}

// ── TEST SUITE 2: Multi-space and Whitespace queries Latency (< 5ms)
console.log('\n--- 2. Multi-space Queries Performance & Stability ---');
const spaceQueries = [
  '  uu   dai   dau   tu  ',
  'Điều     14',
  '   thủ   tục    đầu    tư   ',
  '\t\tND96-2026\t\t',
  '  Điều   1  ',
  '       '
];

spaceQueries.forEach(q => {
  test(`Whitespace query [${q.replace(/\t/g, '\\t').replace(/ /g, '·')}] latency < 5ms`, () => {
    const runs = [];
    let results = [];
    for (let i = 0; i < 10; i++) {
      const t0 = sandbox.performance.now();
      results = searchIndex(q, 20);
      runs.push(sandbox.performance.now() - t0);
    }
    const avg = runs.reduce((a, b) => a + b, 0) / runs.length;
    assert(avg < 5.0, `Latency ${avg.toFixed(3)}ms exceeded 5ms`);
    if (q.trim()) {
      const normalQ = q.trim().replace(/\s+/g, ' ');
      const normalRes = searchIndex(normalQ, 20);
      assert.strictEqual(results.length, normalRes.length, `Result count mismatch for "${q}" vs "${normalQ}"`);
      if (normalRes.length > 0) {
        assert.strictEqual(results[0].doc.location, normalRes[0].doc.location, `Top result mismatch for "${q}"`);
      }
    } else {
      assert.strictEqual(results.length, 0, 'Blank query should return 0 results');
    }
  });
});

// ── TEST SUITE 3: file:// Protocol Compliance (Strict Zero Network/Worker)
console.log('\n--- 3. file:// Compliance Audit ---');
const targetFiles = [
  'docs/js/legal_search.js',
  'site/js/legal_search.js',
  'docs/js/search_index.js',
  'site/js/search_index.js',
  'docs/js/legal_nav.js',
  'site/js/legal_nav.js'
];

targetFiles.forEach(relPath => {
  test(`file:// compliance in ${relPath}`, () => {
    const fullPath = path.join(__dirname, '..', relPath);
    if (!fs.existsSync(fullPath)) return;
    const content = fs.readFileSync(fullPath, 'utf-8');
    
    // Check Web Worker
    assert(!/new\s+Worker\b/.test(content), `Found new Worker in ${relPath}`);
    // Check fetch
    assert(!/\bfetch\s*\(/.test(content), `Found fetch() in ${relPath}`);
    // Check XHR
    assert(!/\bXMLHttpRequest\b/.test(content), `Found XMLHttpRequest in ${relPath}`);
    // Check importScripts
    assert(!/\bimportScripts\b/.test(content), `Found importScripts in ${relPath}`);
    // Check external http/https (excluding comments if any, or general pattern)
    const codeWithoutComments = content.replace(/\/\*[\s\S]*?\*\/|\/\/.*/g, '');
    const httpMatches = codeWithoutComments.match(/https?:\/\/[^\s"'>]+/g);
    assert(!httpMatches, `Found remote URL in ${relPath}: ${httpMatches?.join(', ')}`);
  });
});

// ── TEST SUITE 4: Snippet Highlighting Integrity & Tag Safety
console.log('\n--- 4. Snippet Highlighting Integrity & HTML Safety ---');
const highlightScenarios = [
  {
    name: 'XSS script injection in text',
    text: 'Quy định <script>alert("pwned")</script> về an toàn dữ liệu.',
    tokens: ['quy dinh', 'script', 'an toan']
  },
  {
    name: 'Special HTML characters and entities',
    text: 'Tỷ lệ sở hữu &gt; 50% &lt; 100% "vốn" \'đầu tư\' & lợi nhuận.',
    tokens: ['ty le', 'von', 'dau tu', '50%']
  },
  {
    name: 'Surrogate pairs and emojis',
    text: 'Dự án đầu tư năng lượng sạch ⚡ và công nghệ cao 🚀 tại Việt Nam.',
    tokens: ['du an', 'nang luong', 'cong nghe cao']
  },
  {
    name: 'Consecutive adjacent tokens',
    text: 'Ưu đãi đầu tư đặc biệt áp dụng cho doanh nghiệp công nghệ cao.',
    tokens: ['uu dai', 'dau tu', 'dac biet', 'doanh nghiep', 'cong nghe cao']
  }
];

highlightScenarios.forEach(sc => {
  test(`Highlight safety: ${sc.name}`, () => {
    const norm = stripVN(sc.text);
    const highlighted = highlightMatches(sc.text, norm, sc.tokens);
    
    // 1. All < and > must only belong to <mark> or </mark>
    const stripped = highlighted.replace(/<mark>/g, '').replace(/<\/mark>/g, '');
    assert(!stripped.includes('<'), `Unescaped < in output: ${highlighted}`);
    assert(!stripped.includes('>'), `Unescaped > in output: ${highlighted}`);
    
    // 2. Tag balancing
    const opens = (highlighted.match(/<mark>/g) || []).length;
    const closes = (highlighted.match(/<\/mark>/g) || []).length;
    assert.strictEqual(opens, closes, `Mismatched <mark> tags (${opens} vs ${closes}): ${highlighted}`);
    
    // 3. No nested mark tags
    assert(!highlighted.includes('<mark><mark>'), `Nested marks: ${highlighted}`);
    assert(!highlighted.includes('</mark></mark>'), `Nested close marks: ${highlighted}`);
  });
});

// ── TEST SUITE 5: Latency Analysis of Complex / Multi-token Queries
console.log('\n--- 5. Query Latency Breakdown by Token Count ---');
const complexQueries = [
  { q: 'Điều 14', tokens: 2 },
  { q: 'uu dai dau tu', tokens: 4 },
  { q: 'thủ tục đầu tư đặc biệt', tokens: 5 },
  { q: 'chấp thuận chủ trương đầu tư', tokens: 5 },
  { q: 'khu công nghiệp công nghệ cao', tokens: 5 },
  { q: 'ngành nghề cấm đầu tư kinh doanh', tokens: 6 },
  { q: 'điều kiện đầu tư đối với nhà đầu tư nước ngoài', tokens: 10 },
  { q: 'hồ sơ thủ tục đề nghị chấp thuận chủ trương đầu tư đồng thời chấp thuận nhà đầu tư đối với dự án xây dựng hạ tầng khu công nghiệp', tokens: 23 }
];

complexQueries.forEach(item => {
  const runs = [];
  for (let i = 0; i < 15; i++) {
    const t0 = sandbox.performance.now();
    searchIndex(item.q, 25);
    runs.push(sandbox.performance.now() - t0);
  }
  runs.sort((a, b) => a - b);
  const avg = runs.reduce((a, b) => a + b, 0) / runs.length;
  const p95 = runs[Math.floor(runs.length * 0.95)];
  console.log(`[LATENCY] "${item.q.padEnd(50)}" (${item.tokens} tokens): Avg = ${avg.toFixed(3)} ms, P95 = ${p95.toFixed(3)} ms`);
});

console.log(`\n================================================================================`);
console.log(`CHALLENGER SUITE SUMMARY: ${passedTests} / ${totalTests} passed`);
console.log(`================================================================================\n`);

// A failed check must fail the run: exit code 1 unless every check passed.
process.exitCode = passedTests === totalTests ? 0 : 1;
