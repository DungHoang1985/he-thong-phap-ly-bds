/**
 * tests/test_search.js
 * Comprehensive automated test suite for Offline Full-Text Search & Vietnamese Diacritics/Ranking
 * Runs under Node.js v24+ simulating the browser environment on file:// protocol.
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

console.log('===============================================================');
console.log('RUNNING OFFLINE LEGAL SEARCH ACCEPTANCE TEST SUITE (Node.js)');
console.log('===============================================================\n');

// 1. Setup DOM / Browser Simulation Environment
const windowMock = {
  location: {
    pathname: 'D:/ANTIGRAVITY/project 7/legal-portal/site/luat-dau-tu/L143-2025-QH15.html',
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
    now: () => Date.now()
  }
};

const domElements = {};
const documentMock = {
  readyState: 'complete',
  createElement(tag) {
    const el = {
      tagName: tag.toUpperCase(),
      id: '',
      className: '',
      classList: {
        _classes: new Set(),
        add(c) { this._classes.add(c); },
        remove(c) { this._classes.delete(c); },
        contains(c) { return this._classes.has(c); },
        toggle(c) { if (this.contains(c)) this.remove(c); else this.add(c); }
      },
      innerHTML: '',
      textContent: '',
      value: '',
      style: {},
      children: [],
      appendChild(child) {
        this.children.push(child);
        return child;
      },
      addEventListener(evt, fn) {
        if (!this._listeners) this._listeners = {};
        if (!this._listeners[evt]) this._listeners[evt] = [];
        this._listeners[evt].push(fn);
      },
      focus() {},
      select() {},
      scrollIntoView() {},
      querySelectorAll(sel) {
        return this.children.filter(c => c.className && c.className.includes(sel.replace('.', '')));
      }
    };
    return el;
  },
  getElementById(id) {
    return domElements[id] || null;
  },
  querySelector(sel) {
    return null;
  },
  querySelectorAll(sel) {
    return [];
  },
  addEventListener(evt, fn) {},
  body: {
    children: [],
    appendChild(child) {
      if (child.id) domElements[child.id] = child;
      this.children.push(child);
      return child;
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

// 2. Load site/js/search_index.js
const indexPath = path.resolve(__dirname, '../site/js/search_index.js');
console.log(`[TEST 1] Loading search index from: ${indexPath}`);
assert(fs.existsSync(indexPath), `search_index.js not found at ${indexPath}`);
const indexCode = fs.readFileSync(indexPath, 'utf-8');
vm.runInContext(indexCode, sandbox);

assert(sandbox.window.__SEARCH_INDEX__, 'window.__SEARCH_INDEX__ must be defined');
assert(Array.isArray(sandbox.window.__SEARCH_INDEX__.docs), 'window.__SEARCH_INDEX__.docs must be an array');
const docsCount = sandbox.window.__SEARCH_INDEX__.docs.length;
console.log(`✓ Search index loaded successfully with ${docsCount} documents`);
assert(docsCount >= 200, `Expected at least 200 documents, found ${docsCount}`);

// Verify all 3 document codes are present in the index
const docIds = new Set(sandbox.window.__SEARCH_INDEX__.docs.map(d => d.doc_id));
console.log(`  Indexed document IDs: ${Array.from(docIds).join(', ')}`);
assert(docIds.has('L143-2025-QH15'), 'L143-2025-QH15 must be present in index');
assert(docIds.has('ND96-2026-CP'), 'ND96-2026-CP must be present in index');
assert(docIds.has('TT55-2026-BTC'), 'TT55-2026-BTC must be present in index');
console.log('✓ All 3 legal documents present in search index');

// 3. Load site/js/legal_search.js
const searchCodePath = path.resolve(__dirname, '../site/js/legal_search.js');
console.log(`\n[TEST 2] Loading legal search engine from: ${searchCodePath}`);
assert(fs.existsSync(searchCodePath), `legal_search.js not found at ${searchCodePath}`);
const searchCode = fs.readFileSync(searchCodePath, 'utf-8');
vm.runInContext(searchCode, sandbox);

assert(sandbox.window.__LEGAL_SEARCH__, 'window.__LEGAL_SEARCH__ helper must be exported');
const { stripVN, searchIndex, highlightMatches, extractSnippet, resolveResultUrl } = sandbox.window.__LEGAL_SEARCH__;
console.log('✓ Legal search engine initialized in runtime context');

// 4. Test Acceptance Condition 1: "Điều 14" -> Result #1 is Điều 14 in L143-2025-QH15
console.log('\n[TEST 3] Acceptance Condition 1: Query "Điều 14"');
const resDieu14 = searchIndex('Điều 14', 10);
assert(resDieu14.length > 0, 'Search for "Điều 14" must return results');
const top1 = resDieu14[0];
console.log(`  Top result #1: [Score ${top1.score}] (${top1.doc.doc_id}) ${top1.doc.title}`);
console.log(`  Location: ${top1.doc.location}`);
assert.strictEqual(top1.doc.doc_id, 'L143-2025-QH15', 'Result #1 must be in Law L143-2025-QH15');
assert(top1.doc.title.includes('Điều 14'), 'Result #1 title must contain Điều 14');
assert.strictEqual(top1.doc.location, 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14', 'Result #1 location must match L143-2025-QH15-D14');
console.log('✓ Acceptance Condition 1 PASSED: "Điều 14" -> result #1 is Điều 14 in L143-2025-QH15');

// Also test lowercase unaccented "dieu 14"
const resDieu14Lower = searchIndex('dieu 14', 10);
assert.strictEqual(resDieu14Lower[0].doc.doc_id, 'L143-2025-QH15', 'Unaccented "dieu 14" result #1 must be in Law L143-2025-QH15');
assert.strictEqual(resDieu14Lower[0].doc.location, 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');
console.log('✓ Unaccented "dieu 14" identical top match: PASSED');

// 5. Test Acceptance Condition 2: "uu dai dau tu" (unaccented) -> >= 5 results from >= 2 documents
console.log('\n[TEST 4] Acceptance Condition 2: Query "uu dai dau tu" (unaccented)');
const resUnaccented = searchIndex('uu dai dau tu', 20);
const uniqueDocsUnaccented = new Set(resUnaccented.map(r => r.doc.doc_id));
console.log(`  Found ${resUnaccented.length} results across ${uniqueDocsUnaccented.size} documents: ${Array.from(uniqueDocsUnaccented).join(', ')}`);
for (let i = 0; i < Math.min(5, resUnaccented.length); i++) {
  const r = resUnaccented[i];
  console.log(`   [${i+1}] (${r.doc.doc_id}) ${r.doc.title}`);
}
assert(resUnaccented.length >= 5, `Expected >= 5 results for "uu dai dau tu", got ${resUnaccented.length}`);
assert(uniqueDocsUnaccented.size >= 2, `Expected >= 2 documents, got ${uniqueDocsUnaccented.size}`);
console.log('✓ Acceptance Condition 2 PASSED: >= 5 results across >= 2 documents');

// 6. Test Acceptance Condition 3: "ưu đãi đầu tư" (accented) -> identical matches to unaccented query without lost results
console.log('\n[TEST 5] Acceptance Condition 3: Query "ưu đãi đầu tư" (with diacritics)');
const resAccented = searchIndex('ưu đãi đầu tư', 20);
const uniqueDocsAccented = new Set(resAccented.map(r => r.doc.doc_id));
console.log(`  Found ${resAccented.length} results across ${uniqueDocsAccented.size} documents: ${Array.from(uniqueDocsAccented).join(', ')}`);

assert.strictEqual(resAccented.length, resUnaccented.length, 'Results count must match exactly between accented and unaccented');
for (let i = 0; i < resAccented.length; i++) {
  assert.strictEqual(resAccented[i].doc.location, resUnaccented[i].doc.location, `Result #${i+1} location mismatch`);
  assert.strictEqual(resAccented[i].score, resUnaccented[i].score, `Result #${i+1} score mismatch`);
}
console.log('✓ Acceptance Condition 3 PASSED: Accented query matches unaccented query identically 1:1');

// 7. Test 1:1 Character NFC Diacritic Normalization and <mark> Highlight Preservation
console.log('\n[TEST 6] 1:1 Character-Length Highlighting');
const sampleOrig = 'Thủ tục áp dụng ưu đãi đầu tư đối với nhà đầu tư nước ngoài tại Việt Nam.';
const sampleNorm = stripVN(sampleOrig);
console.log(`  Original:   "${sampleOrig}" (len: ${sampleOrig.length})`);
console.log(`  Normalized: "${sampleNorm}" (len: ${sampleNorm.length})`);
assert.strictEqual(sampleOrig.length, sampleNorm.length, 'Normalized length must exactly equal original NFC length!');

const queryToks = ['uu', 'dai', 'dau', 'tu'];
const highlightedSnippet = highlightMatches(sampleOrig, sampleNorm, ['uu dai dau tu']);
console.log(`  Highlighted: ${highlightedSnippet}`);
assert(highlightedSnippet.includes('<mark>ưu đãi đầu tư</mark>'), 'Exact original accented characters must be enclosed in <mark>');
console.log('✓ Highlighting 1:1 mapping assertion: SUCCESS!');

// 8. Test Relative URL Resolution under file:// protocol
console.log('\n[TEST 7] URL Resolution on file:// Protocol');
// Case A: From a subpage (e.g. luat-dau-tu/L143-2025-QH15.html)
windowMock.location.pathname = 'D:/ANTIGRAVITY/project 7/legal-portal/site/luat-dau-tu/L143-2025-QH15.html';
const urlSubSame = resolveResultUrl('luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');
const urlSubDiff = resolveResultUrl('luat-dau-tu/ND96-2026-CP.html#ND96-2026-CP-D14');
const urlSubRoot = resolveResultUrl('index.html');
console.log(`  Subpage -> same dir doc:  ${urlSubDiff}`);
console.log(`  Subpage -> root doc:      ${urlSubRoot}`);
assert.strictEqual(urlSubDiff, 'ND96-2026-CP.html#ND96-2026-CP-D14');
assert.strictEqual(urlSubRoot, '../index.html');

// Case B: From root page (e.g. index.html)
windowMock.location.pathname = 'D:/ANTIGRAVITY/project 7/legal-portal/site/index.html';
const urlRootSub = resolveResultUrl('luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');
console.log(`  Root page -> subpage doc: ${urlRootSub}`);
assert.strictEqual(urlRootSub, 'luat-dau-tu/L143-2025-QH15.html#L143-2025-QH15-D14');
console.log('✓ URL resolution on file:// protocol PASSED');

// 9. Test Multi-tier Legal Ranking: Law > Decree > Circular
console.log('\n[TEST 8] Legal Hierarchy Precedence Ranking');
// 9.1 Article 14 exists in both L143-2025-QH15 and ND96-2026-CP: L143 must rank higher than ND96
const resD14Both = searchIndex('Điều 14', 10);
const d14L143Index = resD14Both.findIndex(r => r.doc.doc_id === 'L143-2025-QH15' && r.doc.title.includes('Điều 14'));
const d14ND96Index = resD14Both.findIndex(r => r.doc.doc_id === 'ND96-2026-CP' && r.doc.title.includes('Điều 14'));
console.log(`  Điều 14 rank: L143-2025-QH15 is #${d14L143Index + 1} (Score ${resD14Both[d14L143Index].score}), ND96-2026-CP is #${d14ND96Index + 1} (Score ${resD14Both[d14ND96Index].score})`);
assert(d14L143Index !== -1, 'L143 Điều 14 must be found');
assert(d14ND96Index !== -1, 'ND96 Điều 14 must be found');
assert(d14L143Index < d14ND96Index, 'Law L143 Điều 14 must rank strictly higher than Decree ND96 Điều 14');
assert(resD14Both[d14L143Index].score > resD14Both[d14ND96Index].score, 'Law L143 Điều 14 score must be greater than ND96 score');

// 9.2 General query: across 100 results, L143 precedence (+500) places L143 ahead of ND96 (+300)
const resGeneric = searchIndex('đầu tư', 100);
const l143Rank = resGeneric.findIndex(r => r.doc.doc_id === 'L143-2025-QH15');
const nd96Rank = resGeneric.findIndex(r => r.doc.doc_id === 'ND96-2026-CP');
console.log(`  Generic term "đầu tư": first L143 rank is #${l143Rank + 1}, first ND96 rank is #${nd96Rank + 1}`);
assert(l143Rank !== -1 && nd96Rank !== -1, 'Both L143 and ND96 must appear in results');
assert(l143Rank < nd96Rank, 'Law L143 must appear before Decree ND96 due to +500 vs +300 document precedence boost');
console.log('✓ Document precedence ranking verified');

console.log('\n===============================================================');
console.log('ALL NODE.JS TESTS PASSED SUCCESSFULLY! (100% PASS)');
console.log('===============================================================\n');
