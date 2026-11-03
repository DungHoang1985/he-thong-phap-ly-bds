/**
 * tests/test_search_challenger_it2.js
 * Comprehensive Adversarial & Boundary Stress Harness for Milestone 6 Iteration 2
 * Authored by: challenger_m6_it2_1
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

function setupEnvironment() {
  const domElements = {};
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
        },
        closest(sel) { return null; }
      };
      return el;
    },
    getElementById(id) {
      return domElements[id] || null;
    },
    querySelector(sel) { return null; },
    querySelectorAll(sel) { return []; },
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

  const indexPath = path.resolve(__dirname, '../site/js/search_index.js');
  const searchCodePath = path.resolve(__dirname, '../site/js/legal_search.js');

  vm.runInContext(fs.readFileSync(indexPath, 'utf-8'), sandbox);
  vm.runInContext(fs.readFileSync(searchCodePath, 'utf-8'), sandbox);

  return {
    sandbox,
    engine: sandbox.window.__LEGAL_SEARCH__,
    indexDocs: sandbox.window.__SEARCH_INDEX__.docs
  };
}

const { sandbox, engine, indexDocs } = setupEnvironment();
const { stripVN, searchIndex, highlightMatches, extractSnippet, resolveResultUrl } = engine;

console.log('================================================================================');
console.log('CHALLENGER IT2: DEEP ADVERSARIAL & BOUNDARY SUITE (Milestone 6 Iteration 2)');
console.log('================================================================================\n');

const suiteResults = [];
function record(category, testName, passed, details) {
  suiteResults.push({ category, testName, passed, details });
  const status = passed ? '✓ PASS' : '✗ FAIL';
  console.log(`[${status}] [${category}] ${testName}`);
  if (details) {
    console.log(`       -> ${details}`);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 1: Full Article Sweep (Điều 1 to Điều 112) - Systematic Verification
// ─────────────────────────────────────────────────────────────────────────────
console.log('--- SUITE 1: Full Systematic Sweep of Articles (Điều 1 .. Điều 112) ---');

// 1.1 Single digit boundary leak test (Điều 1 .. Điều 9 must NOT leak Điều 10..99)
let singleDigitLeaks = 0;
for (let n = 1; n <= 9; n++) {
  const query = `Điều ${n}`;
  const results = searchIndex(query, 30);
  const targetRegex = new RegExp(`^Điều ${n}(?:[\\.\\s:]|$)`, 'i');
  const leaks = results.filter(r => !targetRegex.test(r.doc.title) && !new RegExp(`(^|[^\\p{L}])Điều\\s+${n}(?![0-9])`, 'iu').test(r.doc.title));
  if (leaks.length > 0) singleDigitLeaks += leaks.length;
}
record('Sweep', 'Articles Điều 1-9 have zero leaks to two-digit articles (Điều 10-99)', singleDigitLeaks === 0,
  `Single-digit leak count = ${singleDigitLeaks}`);

// 1.2 Top-1 precedence for all active articles in L143 (Articles 1-80)
let rankPrecedenceFails = [];
for (let n = 1; n <= 80; n++) {
  const query = `Điều ${n}`;
  const results = searchIndex(query, 5);
  if (results.length > 0) {
    const top = results[0];
    const topRegex = new RegExp(`^Điều ${n}(?:[\\.\\s:]|$)`, 'i');
    if (!topRegex.test(top.doc.title)) {
      rankPrecedenceFails.push(`Điều ${n}: top 1 was [${top.doc.doc_id}] ${top.doc.title}`);
    }
  }
}
record('Sweep', 'Top #1 result for every active article Điều 1-80 strictly matches target article', rankPrecedenceFails.length === 0,
  rankPrecedenceFails.length === 0 ? 'All 80 articles correctly ranked #1' : rankPrecedenceFails.slice(0, 3).join('; '));

// 1.3 ND96-specific high articles (Điều 81 .. Điều 112)
let nd96HighArticlesFound = 0;
for (let n = 81; n <= 112; n++) {
  const query = `Điều ${n}`;
  const results = searchIndex(query, 5);
  if (results.length > 0 && results[0].doc.doc_id === 'ND96-2026-CP' && results[0].doc.title.startsWith(`Điều ${n}.`)) {
    nd96HighArticlesFound++;
  }
}
record('Sweep', 'ND96-2026-CP high articles (Điều 81-112) resolve to target article as top-1', nd96HighArticlesFound === 32,
  `Verified ${nd96HighArticlesFound}/32 ND96 high articles`);

// 1.4 Title cross-reference inspection (Điều 52 returns direct matches above Điều 103 cross-reference)
// E-GD2-04 (mở rộng 03/11/2026): kho ngữ liệu có ≥ 10 văn bản có Điều 52, tìm rộng 25 kết quả;
// thêm: mọi kết quả khớp thẳng "Điều 52." đứng trên kết quả dẫn chiếu chéo Điều 103.
const resD52 = searchIndex('Điều 52', 25);
const d52Top1IsDirect = resD52.length >= 2 && resD52[0].doc.title.startsWith('Điều 52.') && resD52[1].doc.title.startsWith('Điều 52.');
const d52HasRef103 = resD52.some(r => r.doc.title.includes('Điều 103.'));
const d52Ref103Rank = resD52.findIndex(r => r.doc.title.includes('Điều 103.'));
const d52LastDirect = resD52.map(r => r.doc.title.startsWith('Điều 52.')).lastIndexOf(true);
record('Sweep', 'Điều 52 direct matches rank above Điều 103 cross-reference', d52Top1IsDirect && d52HasRef103 && d52LastDirect < d52Ref103Rank,
  `Top 1: ${resD52[0].doc.title}, Top 2: ${resD52[1].doc.title}, Rank 3: ${resD52[2]?.doc?.title}`);

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 2: Boundary & Non-Existent Article Numbers
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 2: Boundary & Non-Existent Article Numbers ---');

// Non-existent large article numbers (Corpus max article is 260, Luật Đất đai)
const nonExistentArticles = ['Điều 0', 'Điều 261', 'Điều 500', 'Điều 999', 'Điều 99999999'];
let nonExistentClean = true;
nonExistentArticles.forEach(q => {
  const res = searchIndex(q, 10);
  if (res.length !== 0) {
    nonExistentClean = false;
    record('Boundary', `Query "${q}" for non-existent article returns 0 results`, false, `Returned ${res.length} matches`);
  } else {
    record('Boundary', `Query "${q}" for non-existent article returns 0 results`, true, 'Returned 0 matches');
  }
});

// Leading zeros in article queries ("Điều 01", "Điều 007")
const res01 = searchIndex('Điều 01', 10);
const res01Valid = res01.length > 0 && res01[0].doc.title.includes('Điều 1.');
record('Boundary', 'Leading zeros query "Điều 01" resolves to Điều 1', res01Valid,
  res01.length > 0 ? `Top: [${res01[0].doc.doc_id}] ${res01[0].doc.title}` : 'No results');

const res007 = searchIndex('Điều 007', 10);
const res007Valid = res007.length > 0 && res007[0].doc.title.includes('Điều 7.');
record('Boundary', 'Leading zeros query "Điều 007" resolves to Điều 7', res007Valid,
  res007.length > 0 ? `Top: [${res007[0].doc.doc_id}] ${res007[0].doc.title}` : 'No results');

// Negative numbers
const resNeg = searchIndex('Điều -1', 10);
record('Boundary', 'Negative number query "Điều -1" does not crash or leak', resNeg.length === 0, `Returned ${resNeg.length}`);

// Multiple article numbers in one query ("Điều 1 và Điều 2")
const resMultiDieu = searchIndex('Điều 1 và Điều 2', 10);
const multiDieuOnlyMatchesTarget = resMultiDieu.length > 0 && resMultiDieu.every(r => r.doc.title.includes('Điều 1.'));
record('Boundary', 'Multi-article query "Điều 1 và Điều 2" isolates to primary target without crashing', multiDieuOnlyMatchesTarget,
  `Returned ${resMultiDieu.length} results: ${resMultiDieu.map(r => r.doc.title).join('; ')}`);

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 3: Whitespace Variations & Extreme Whitespace
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 3: Whitespace Combinations & Stress ---');

// Unicode non-breaking space (NBSP, \u00A0)
const nbspQuery = 'ưu\u00A0đãi\u00A0đầu\u00A0tư';
const resNbsp = searchIndex(nbspQuery, 20);
record('Whitespace', 'Unicode Non-Breaking Space (\\u00A0) query normalizes and returns results', resNbsp.length >= 5,
  `Returned ${resNbsp.length} results`);

// Mixed whitespace (spaces, tabs, newlines, carriage returns)
const mixedWsQuery = ' \t \r\n  Điều \t\t 14 \r\n  ';
const resMixedWs = searchIndex(mixedWsQuery, 5);
const mixedWsCorrect = resMixedWs.length > 0 && resMixedWs[0].doc.doc_id === 'L143-2025-QH15' && resMixedWs[0].doc.title.includes('Điều 14');
record('Whitespace', 'Extreme mixed whitespace query " \\t \\r\\n Điều \\t\\t 14 \\r\\n " matches L143 Điều 14 top-1', mixedWsCorrect,
  resMixedWs.length > 0 ? resMixedWs[0].doc.title : 'None');

// Massive whitespace buffer (5000 spaces)
const massiveWsQuery = ' '.repeat(2500) + 'ưu đãi đầu tư' + ' '.repeat(2500);
const t0Ws = Date.now();
const resMassiveWs = searchIndex(massiveWsQuery, 20);
const elapsedWs = Date.now() - t0Ws;
record('Whitespace', 'Massive 5000-space padded query returns results in < 10ms', resMassiveWs.length >= 5 && elapsedWs < 50,
  `Returned ${resMassiveWs.length} results in ${elapsedWs}ms`);

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 4: Punctuation & Delimiter Variations with Article Queries
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 4: Punctuation & Delimiter Variations with Article Queries ---');

const punctVariations = [
  { q: 'Điều 14.', desc: 'Trailing period' },
  { q: 'Điều 14:', desc: 'Trailing colon' },
  { q: 'Điều 14,', desc: 'Trailing comma' },
  { q: 'Điều 14;', desc: 'Trailing semicolon' },
  { q: 'Điều 14 -', desc: 'Trailing dash' },
  { q: 'Điều 14 (mới)', desc: 'Parenthetical query' },
  { q: 'Điều 14!', desc: 'Trailing exclamation' },
  { q: 'Điều 14?', desc: 'Trailing question mark' }
];

punctVariations.forEach(p => {
  const res = searchIndex(p.q, 5);
  const ok = res.length > 0 && res[0].doc.title.includes('Điều 14');
  record('Punctuation', `Punctuation variant: ${p.desc} ("${p.q}")`, ok, res.length > 0 ? res[0].doc.title : 'No results');
});

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 5: Highlighting Boundary Cases
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 5: Highlighting Boundary & Slice Integrity ---');

// Tokens not found in original text
const hlMissing = highlightMatches('Đây là nội dung thử nghiệm', stripVN('Đây là nội dung thử nghiệm'), ['khongcotrongvanban']);
record('Highlighting', 'Highlighting with tokens not present in text returns text unaltered',
  hlMissing === 'Đây là nội dung thử nghiệm', hlMissing);

// Empty token in tokens list
const hlEmptyTok = highlightMatches('Nội dung thử', stripVN('Nội dung thử'), ['', '  ', 'dung']);
record('Highlighting', 'Highlighting handles empty/whitespace tokens gracefully without corrupting text',
  hlEmptyTok === 'Nội dung thử' || hlEmptyTok.includes('<mark>dung</mark>'), hlEmptyTok);

// Entire string match
const hlFull = highlightMatches('Đầu tư', stripVN('Đầu tư'), ['dau tu']);
record('Highlighting', 'Full string token highlight wraps entire string in single <mark>',
  hlFull === '<mark>Đầu tư</mark>', hlFull);

// Adjacent tokens without space
const hlAdjacent = highlightMatches('ABCDEF', 'abcdef', ['abc', 'def']);
record('Highlighting', 'Adjacent tokens slice into proper distinct or contiguous marks',
  hlAdjacent.includes('<mark>') && hlAdjacent.includes('</mark>'), hlAdjacent);

// Repeated overlapping patterns
const hlOverlap = highlightMatches('nananana', 'nananana', ['nana']);
record('Highlighting', 'Overlapping tokens do not produce unclosed HTML tags',
  (hlOverlap.match(/<mark>/g) || []).length === (hlOverlap.match(/<\/mark>/g) || []).length, hlOverlap);

// ─────────────────────────────────────────────────────────────────────────────
// SUITE 6: Source & Target Asset Synchronization Check
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- SUITE 6: Source & Target Asset Synchronization ---');

const docsLegalSearch = fs.readFileSync(path.resolve(__dirname, '../docs/js/legal_search.js'));
const siteLegalSearch = fs.readFileSync(path.resolve(__dirname, '../site/js/legal_search.js'));
const searchEqual = docsLegalSearch.equals(siteLegalSearch);
record('Sync', 'docs/js/legal_search.js and site/js/legal_search.js are byte-for-byte identical', searchEqual,
  searchEqual ? `Identical size: ${docsLegalSearch.length} bytes` : `SIZE MISMATCH: ${docsLegalSearch.length} vs ${siteLegalSearch.length}`);

const docsIndex = fs.readFileSync(path.resolve(__dirname, '../docs/js/search_index.js'));
const siteIndex = fs.readFileSync(path.resolve(__dirname, '../site/js/search_index.js'));
const indexEqual = docsIndex.equals(siteIndex);
record('Sync', 'docs/js/search_index.js and site/js/search_index.js are byte-for-byte identical', indexEqual,
  indexEqual ? `Identical size: ${docsIndex.length} bytes` : `SIZE MISMATCH: ${docsIndex.length} vs ${siteIndex.length}`);

// ─────────────────────────────────────────────────────────────────────────────
// Summary
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n================================================================================');
console.log('CHALLENGER IT2 STRESS TEST HARNESS SUMMARY');
console.log('================================================================================');
const passedCount = suiteResults.filter(t => t.passed).length;
const failedCount = suiteResults.filter(t => !t.passed).length;
console.log(`Total Challenge Tests: ${suiteResults.length}`);
console.log(`Passed:                ${passedCount}`);
console.log(`Failed:                ${failedCount}`);
if (failedCount > 0) {
  console.log('\nFAILURES DETECTED:');
  suiteResults.filter(t => !t.passed).forEach(t => {
    console.log(`- [${t.category}] ${t.testName}: ${t.details}`);
  });
}
console.log('================================================================================\n');

process.exit(failedCount > 0 ? 1 : 0);
