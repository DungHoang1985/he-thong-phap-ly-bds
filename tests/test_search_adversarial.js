/**
 * tests/test_search_adversarial.js
 * Adversarial Stress-Test Suite for Milestone 6 Offline Legal Search Engine
 * Authored by: challenger_m6_1
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

// Setup mock DOM environment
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

  // Load index and search engine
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

console.log('===============================================================');
console.log('STARTING EMPIRICAL ADVERSARIAL STRESS TEST SUITE (Node.js)');
console.log('===============================================================\n');

const testResults = [];
function recordTest(category, name, passed, details) {
  testResults.push({ category, name, passed, details });
  const mark = passed ? '✓ PASS' : '✗ FAIL';
  console.log(`[${mark}] [${category}] ${name}`);
  if (details) {
    console.log(`       Details: ${details}`);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Category 1: Vietnamese Diacritics and Character Edge Cases
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 1. Vietnamese Diacritics & Casing Edge Cases ---');

// 1.1 Mixed casing on Article query
const caseQueries = ['ĐIỀU 14', 'Điều 14', 'điều 14', 'dieu 14', 'DiEu 14', 'đIỀu 14'];
let allCasesMatchedTop1 = true;
let caseMismatches = [];
caseQueries.forEach(q => {
  const res = searchIndex(q, 5);
  if (!res || res.length === 0) {
    allCasesMatchedTop1 = false;
    caseMismatches.push(`${q}: no results`);
  } else if (res[0].doc.doc_id !== 'L143-2025-QH15' || !res[0].doc.title.includes('Điều 14')) {
    allCasesMatchedTop1 = false;
    caseMismatches.push(`${q} -> top 1 was [${res[0].doc.doc_id}] ${res[0].doc.title}`);
  }
});
recordTest('Diacritics', 'Mixed casing "ĐIỀU 14" variants all resolve to L143 Điều 14 top-1', allCasesMatchedTop1, caseMismatches.join('; '));

// 1.2 Special vowels with tones: ơ, ờ, ớ, ở, ỡ, ợ, ư, ừ, ứ, ử, ữ, ự, đ, Đ
const specialChars = ['ơ', 'ờ', 'ớ', 'ở', 'ỡ', 'ợ', 'ư', 'ừ', 'ứ', 'ử', 'ữ', 'ự', 'đ', 'Đ'];
const expectedNorm = ['o', 'o', 'o', 'o', 'o', 'o', 'u', 'u', 'u', 'u', 'u', 'u', 'd', 'd'];
let charsNormPassed = true;
let charFails = [];
specialChars.forEach((ch, idx) => {
  const norm = stripVN(ch);
  if (norm !== expectedNorm[idx]) {
    charsNormPassed = false;
    charFails.push(`char '${ch}' -> expected '${expectedNorm[idx]}', got '${norm}'`);
  }
});
recordTest('Diacritics', 'Special vowels (ơ, ư series) and đ/Đ normalize to expected ASCII base', charsNormPassed, charFails.join(', '));

// 1.3 1:1 length invariant across full Vietnamese alphabet
const testAlphabet = 'aàáảãạăằắẳẵặâầấẩẫậeèéẻẽẹêềếểễệiìíỉĩịoòóỏõọôồốổỗộơờớởỡợuùúủũụưừứửữựyỳýỷỹỵđAÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬEÈÉẺẼẸÊỀẾỂỄỆIÌÍỈĨỊOÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢUÙÚỦŨỤƯỪỨỬỮỰYỲÝỶỸỴĐ';
const normAlphabet = stripVN(testAlphabet);
const lengthEqual = testAlphabet.length === normAlphabet.length;
recordTest('Diacritics', '1:1 Length preservation across full Vietnamese character matrix', lengthEqual, `orig len=${testAlphabet.length}, norm len=${normAlphabet.length}`);

// 1.4 NFD (decomposed) vs NFC Unicode representation
const nfcStr = 'ưu đãi đầu tư';
const nfdStr = nfcStr.normalize('NFD');
const normNfc = stripVN(nfcStr);
const normNfd = stripVN(nfdStr);
recordTest('Diacritics', 'NFD decomposed input normalizes identically to NFC', normNfc === normNfd, `NFC=${normNfc}, NFD=${normNfd}`);

// ─────────────────────────────────────────────────────────────────────────────
// Category 2: Whitespace, Punctuation, and Adversarial Input Strings
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 2. Whitespace, Punctuation & Adversarial Queries ---');

// 2.1 Extra whitespace queries: "  uu   dai   dau   tu  "
const resNormal = searchIndex('uu dai dau tu', 20);
const resExtraSpaces = searchIndex('  uu   dai   dau   tu  ', 20);
const sameCountWithSpaces = resExtraSpaces.length === resNormal.length;
const sameTop1WithSpaces = resExtraSpaces.length > 0 && resNormal.length > 0 && resExtraSpaces[0].doc.location === resNormal[0].doc.location;
recordTest('Whitespace', 'Extra whitespace query "  uu   dai   dau   tu  " yields results', resExtraSpaces.length >= 5, `found ${resExtraSpaces.length} results (normal=${resNormal.length})`);
recordTest('Whitespace', 'Extra whitespace query produces identical top result as trimmed query', sameTop1WithSpaces, 
  sameTop1WithSpaces 
    ? 'Identical top result'
    : `DRIFT DETECTED: Extra spaces top 1 = [${resExtraSpaces[0]?.doc?.doc_id}] ${resExtraSpaces[0]?.doc?.title} vs Normal top 1 = [${resNormal[0]?.doc?.doc_id}] ${resNormal[0]?.doc?.title}`);

// 2.2 Tab and newline whitespace
const resTabNewline = searchIndex('\tuu\t\tdai\n dau \r\n tu\t', 20);
recordTest('Whitespace', 'Tab/newline whitespace query does not crash and returns results', resTabNewline.length >= 5, `found ${resTabNewline.length} results`);

// 2.3 Punctuation in queries: "ưu đãi, đầu tư!", "Điều 14.", "Điều 14:"
const resPunct1 = searchIndex('Điều 14.', 10);
const punct1Ok = resPunct1.length > 0 && resPunct1[0].doc.doc_id === 'L143-2025-QH15' && resPunct1[0].doc.title.includes('Điều 14');
recordTest('Punctuation', 'Trailing dot query "Điều 14." resolves to L143 Điều 14', punct1Ok, resPunct1[0]?.doc?.title);

const resPunct2 = searchIndex('Điều 14:', 10);
const punct2Ok = resPunct2.length > 0 && resPunct2[0].doc.doc_id === 'L143-2025-QH15' && resPunct2[0].doc.title.includes('Điều 14');
recordTest('Punctuation', 'Trailing colon query "Điều 14:" resolves to L143 Điều 14', punct2Ok, resPunct2[0]?.doc?.title);

const resPhraseDot = searchIndex('ưu đãi đầu tư.', 20);
recordTest('Punctuation', 'General phrase with trailing dot "ưu đãi đầu tư." returns results', resPhraseDot.length >= 5, `found ${resPhraseDot.length} results`);

// 2.4 Single-character and short queries: "đ", "luật", "nghị định", "1", "a"
const resD = searchIndex('đ', 25);
recordTest('ShortQuery', 'Single-char query "đ" does not crash and returns results', resD.length > 0, `Returned ${resD.length} results`);

const resLuat = searchIndex('luật', 25);
recordTest('ShortQuery', 'Query "luật" returns relevant legal documents', resLuat.length >= 5, `Returned ${resLuat.length} results`);

const resNghiDinh = searchIndex('nghị định', 25);
recordTest('ShortQuery', 'Query "nghị định" returns relevant decree documents', resNghiDinh.length >= 5, `Returned ${resNghiDinh.length} results`);

const resOne = searchIndex('1', 25);
recordTest('ShortQuery', 'Single-digit query "1" does not crash and returns results', resOne.length > 0, `Returned ${resOne.length} results`);

// 2.5 Empty and whitespace-only queries
const resEmpty = searchIndex('', 10);
const resBlank = searchIndex('     ', 10);
recordTest('Adversarial', 'Empty string query returns empty array', resEmpty.length === 0, `Returned ${resEmpty.length}`);
recordTest('Adversarial', 'Whitespace-only query returns empty array', resBlank.length === 0, `Returned ${resBlank.length}`);

// 2.6 Non-existent queries
const resNonExistent = searchIndex('xyz12345nonexistent', 10);
recordTest('Adversarial', 'Non-existent query "xyz12345nonexistent" returns 0 results', resNonExistent.length === 0, `Returned ${resNonExistent.length}`);

// 2.7 Regex special chars in query (XSS / ReDoS attack prevention)
const regexAdversarialQueries = ['(.*)', '[a-z]+', '(?=.*)', '.*', '\\', 'Điều (14|15)', '<b>test</b>', '<script>alert(1)</script>'];
let regexSafe = true;
let regexErrors = [];
regexAdversarialQueries.forEach(q => {
  try {
    const res = searchIndex(q, 5);
  } catch (err) {
    regexSafe = false;
    regexErrors.push(`${q} threw: ${err.message}`);
  }
});
recordTest('Adversarial', 'Adversarial regex & HTML query strings do not crash engine', regexSafe, regexErrors.join('; '));

// ─────────────────────────────────────────────────────────────────────────────
// Category 3: Ranking Stability and Article Isolation
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 3. Ranking Stability & Article Isolation ---');

// 3.1 Does "Điều 1" return Điều 1 L143 as top result?
const resD1 = searchIndex('Điều 1', 25);
const d1Top1IsL143D1 = resD1.length > 0 && resD1[0].doc.doc_id === 'L143-2025-QH15' && resD1[0].doc.location.endsWith('#L143-2025-QH15-D1');
recordTest('Ranking', '"Điều 1" returns Điều 1 L143-2025-QH15 as top #1 result', d1Top1IsL143D1, `Top 1: [${resD1[0]?.doc?.doc_id}] ${resD1[0]?.doc?.title} (${resD1[0]?.doc?.location})`);

// 3.2 Does "Điều 1" match Điều 10, Điều 11? Check Article number boundary isolation
const d10Matches = resD1.filter(r => r.doc.title.match(/Điều 10[\.\s:]/i));
const d11Matches = resD1.filter(r => r.doc.title.match(/Điều 11[\.\s:]/i));
const d12Matches = resD1.filter(r => r.doc.title.match(/Điều 12[\.\s:]/i));
const hasLeakD10D11 = d10Matches.length > 0 || d11Matches.length > 0 || d12Matches.length > 0;
recordTest('Ranking', 'Article boundary isolation: "Điều 1" does not match Điều 10, Điều 11', !hasLeakD10D11, 
  hasLeakD10D11 
    ? `LEAK DETECTED: ${d10Matches.length} matches for Điều 10, ${d11Matches.length} matches for Điều 11 found in "Điều 1" results!`
    : 'No leak detected: only Điều 1 articles matched');

// 3.3 Systematic Article Number Boundary Leak Test across Điều 1 to Điều 9
console.log('\nSystematic Article Number Boundary Leak Analysis (Điều 1 .. Điều 9):');
const articleLeakSummary = [];
for (let num = 1; num <= 9; num++) {
  const q = `Điều ${num}`;
  const results = searchIndex(q, 30);
  const targetRegex = new RegExp(`^Điều ${num}[\\.\\s:]`, 'i');
  const exactMatches = results.filter(r => targetRegex.test(r.doc.title));
  const falseMatches = results.filter(r => !targetRegex.test(r.doc.title) && !new RegExp(`(^|[^\\p{L}])Điều\\s+${num}(?![0-9])`, 'iu').test(r.doc.title));
  articleLeakSummary.push({
    article: num,
    total: results.length,
    exact: exactMatches.length,
    leaks: falseMatches.length,
    sampleLeaks: falseMatches.slice(0, 3).map(r => r.doc.title)
  });
  console.log(`   Query "${q}": ${exactMatches.length} valid target matches, ${falseMatches.length} LEAKED matches (total=${results.length})`);
  if (falseMatches.length > 0) {
    console.log(`     Sample leaks: ${falseMatches.slice(0, 2).map(r => r.doc.title).join(' | ')}`);
  }
}
const totalLeaks = articleLeakSummary.reduce((sum, item) => sum + item.leaks, 0);
recordTest('Ranking', 'Single-digit Article queries (Điều 1-9) do not leak two-digit articles (Điều 10-99)', totalLeaks === 0,
  totalLeaks > 0 ? `Total leaked false article matches across Điều 1-9: ${totalLeaks}` : 'Zero leaks across all single-digit articles');

// 3.4 Does "Điều 14" cleanly distinguish from "Điều 140" or "khoản 14"?
const resD14 = searchIndex('Điều 14', 25);
const d140Matches = resD14.filter(r => r.doc.title.match(/Điều 140[\.\s:]/i));
const d14Leak = d140Matches.length > 0;
recordTest('Ranking', '"Điều 14" cleanly distinguishes from non-existent "Điều 140"', !d14Leak, d14Leak ? 'Điều 140 matched' : 'Clean distinction');

// 3.5 Check ranking order: Law L143 > Decree ND96 > Circular TT55 for Điều 1
const d1Docs = resD1.filter(r => r.doc.title.match(/Điều 1[\.\s:]/i));
const d1OrderCorrect = d1Docs.length >= 2 && d1Docs[0].doc.doc_id === 'L143-2025-QH15' && (d1Docs[1].doc.doc_id === 'ND96-2026-CP' || d1Docs[1].doc.doc_id === 'TT55-2026-BTC');
recordTest('Ranking', 'Document hierarchy precedence for Điều 1: Law > Decree > Circular', d1OrderCorrect, `Order: ${d1Docs.map(d => d.doc.doc_id).join(' > ')}`);

// 3.6 Check relevance order: Điều > Khoản
const resUuDai = searchIndex('ưu đãi đầu tư', 5000);
const d14Idx = resUuDai.findIndex(r => r.doc.doc_id === 'L143-2025-QH15' && r.doc.title.includes('Điều 14'));
const clauseOnlyIdx = resUuDai.findIndex(r => !r.doc.title.toLowerCase().includes('ưu đãi') && r.doc.text.toLowerCase().includes('ưu đãi'));
const dieuAboveKhoan = d14Idx !== -1 && clauseOnlyIdx !== -1 && d14Idx < clauseOnlyIdx;
recordTest('Ranking', 'Relevance order: Title match (Điều) ranks strictly above body match (Khoản)', dieuAboveKhoan, `Title rank: #${d14Idx+1}, Body rank: #${clauseOnlyIdx+1}`);

// ─────────────────────────────────────────────────────────────────────────────
// Category 4: Highlighting and Snippet Integrity
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 4. Highlighting & Snippet Integrity ---');

// 4.1 XSS Escaping in Snippet and Highlighting
const maliciousSnippetOrig = 'Nội dung có <script>alert("xss")</script> & <b>bold</b>.';
const maliciousSnippetNorm = stripVN(maliciousSnippetOrig);
const snippetOut = highlightMatches(maliciousSnippetOrig, maliciousSnippetNorm, ['xss', 'bold']);
const xssProtected = !snippetOut.includes('<script>') && snippetOut.includes('&lt;script&gt;') && snippetOut.includes('&amp;');
recordTest('Highlighting', 'XSS tags in source text are properly HTML-escaped', xssProtected, snippetOut);

// 4.2 Multi-word highlighting with diacritics
const sampleSnippet = 'Thủ tướng Chính phủ quy định chi tiết về ưu đãi đầu tư đặc biệt.';
const sampleSnippetNorm = stripVN(sampleSnippet);
const multiHighlight = highlightMatches(sampleSnippet, sampleSnippetNorm, ['uu dai dau tu dac biet']);
const hasExactMark = multiHighlight.includes('<mark>ưu đãi đầu tư đặc biệt</mark>');
recordTest('Highlighting', 'Multi-word diacritic phrase enclosed in single <mark> without byte drift', hasExactMark, multiHighlight);

// 4.3 Regex special characters inside snippet text
const specialRegexSnippetOrig = 'Quy định tại điểm a khoản 1 Điều 14 (về 100% vốn nước ngoài).';
const specialRegexSnippetNorm = stripVN(specialRegexSnippetOrig);
const regexMarkSnippet = highlightMatches(specialRegexSnippetOrig, specialRegexSnippetNorm, ['100%']);
recordTest('Highlighting', 'Special character search token (e.g. 100%) highlights safely', regexMarkSnippet.includes('<mark>100%</mark>'), regexMarkSnippet);

// ─────────────────────────────────────────────────────────────────────────────
// Category 5: file:// Protocol Compliance (0 Network / 0 Fetch / 0 Worker)
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 5. file:// Protocol Compliance Verification ---');

const searchJsCode = fs.readFileSync(path.resolve(__dirname, '../docs/js/legal_search.js'), 'utf-8');
const searchIndexJsCode = fs.readFileSync(path.resolve(__dirname, '../docs/js/search_index.js'), 'utf-8');

const hasWorker = /new\s+Worker\b/.test(searchJsCode);
const hasFetch = /\bfetch\s*\(/.test(searchJsCode);
const hasXhr = /XMLHttpRequest\b/.test(searchJsCode);
const hasHttp = /https?:\/\//i.test(searchJsCode);
const hasImportScripts = /importScripts\b/.test(searchJsCode);

recordTest('Protocol', 'Zero Web Workers (new Worker)', !hasWorker, hasWorker ? 'FOUND new Worker' : '0 workers');
recordTest('Protocol', 'Zero fetch() calls', !hasFetch, hasFetch ? 'FOUND fetch()' : '0 fetch');
recordTest('Protocol', 'Zero XMLHttpRequest calls', !hasXhr, hasXhr ? 'FOUND XMLHttpRequest' : '0 XHR');
recordTest('Protocol', 'Zero remote HTTP/HTTPS dependencies in JS', !hasHttp, hasHttp ? 'FOUND http(s) URL' : '0 remote URLs');
recordTest('Protocol', 'Zero importScripts calls', !hasImportScripts, hasImportScripts ? 'FOUND importScripts' : '0 importScripts');

// ─────────────────────────────────────────────────────────────────────────────
// Category 6: Performance & Latency Stress Test
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n--- 6. Performance & Latency Stress Test ---');

const testQueries = [
  'Điều 14', 'uu dai dau tu', 'thủ tục đầu tư', 'đầu tư ra nước ngoài',
  'chính sách ưu đãi', 'thuế thu nhập doanh nghiệp', 'nghị định 96',
  'thông tư 55', 'giấy chứng nhận đăng ký đầu tư', 'Điều 1', 'Điều 101'
];

const latencies = [];
for (let iter = 0; iter < 100; iter++) {
  const q = testQueries[iter % testQueries.length];
  const t0 = process.hrtime.bigint();
  const res = searchIndex(q, 25);
  const t1 = process.hrtime.bigint();
  latencies.push(Number(t1 - t0) / 1e6); // ms
}

const avgLatency = (latencies.reduce((a, b) => a + b, 0) / latencies.length).toFixed(3);
const maxLatency = Math.max(...latencies).toFixed(3);
const minLatency = Math.min(...latencies).toFixed(3);
console.log(`100 queries completed: Avg = ${avgLatency}ms, Min = ${minLatency}ms, Max = ${maxLatency}ms`);
recordTest('Performance', 'Search latency well within ≤ 200ms budget', Number(maxLatency) < 200, `Max latency = ${maxLatency}ms (Budget = 200ms)`);

// ─────────────────────────────────────────────────────────────────────────────
// Summary
// ─────────────────────────────────────────────────────────────────────────────
console.log('\n===============================================================');
console.log('STRESS TEST SUMMARY');
console.log('===============================================================');
const passedCount = testResults.filter(t => t.passed).length;
const failedCount = testResults.filter(t => !t.passed).length;
console.log(`Total tests run: ${testResults.length}`);
console.log(`Passed: ${passedCount}`);
console.log(`Failed: ${failedCount}`);

if (failedCount > 0) {
  console.log('\nFAILED TESTS:');
  testResults.filter(t => !t.passed).forEach(t => {
    console.log(`- [${t.category}] ${t.name}: ${t.details}`);
  });
}
console.log('===============================================================\n');

// Exit code indicates pass/fail status
process.exit(failedCount > 0 ? 1 : 0);
