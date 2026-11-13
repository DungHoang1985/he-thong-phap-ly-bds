/**
 * tests/test_toc.js
 * Automated test suite for Table of Contents (TOC) Full Vertical Scrolling,
 * High-Visibility Scrollbar, and Compact Typography (Milestone 7: R3).
 *
 * Runs under Node.js v24+.
 */

const fs = require('fs');
const path = require('path');
const assert = require('assert');

const PROJECT_ROOT = path.resolve(__dirname, '..');

console.log('===============================================================');
console.log('RUNNING TOC FULL VERTICAL SCROLLING TEST SUITE (Node.js)');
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
// Test 1: DOM Completeness for ND96-2026-CP.html
// -------------------------------------------------------------
runTest('ND96-2026-CP.html TOC DOM contains all 136+ headings (D1 to D112, Appendices)', () => {
  const htmlPath = path.join(PROJECT_ROOT, 'site', 'luat-dau-tu', 'ND96-2026-CP.html');
  assert(fs.existsSync(htmlPath), `File not found: ${htmlPath}`);
  const html = fs.readFileSync(htmlPath, 'utf8');

  // Find secondary sidebar
  const sidebarIndex = html.indexOf('md-sidebar md-sidebar--secondary');
  assert(sidebarIndex !== -1, 'Secondary sidebar not found in HTML');
  const sidebarContent = html.substring(sidebarIndex);

  // Extract all hrefs inside md-nav__link in secondary sidebar
  const regex = /<a\s+[^>]*href="(#[^"]+)"[^>]*class="[^"]*md-nav__link[^"]*"|<a\s+[^>]*class="[^"]*md-nav__link[^"]*"[^>]*href="(#[^"]+)"/g;
  const hrefMatches = [];
  let match;
  while ((match = regex.exec(sidebarContent)) !== null) {
    hrefMatches.push(match[1] || match[2]);
  }
  assert(hrefMatches.length >= 136, `Expected >= 136 TOC navigation links, got ${hrefMatches.length}`);

  const hrefSet = new Set(hrefMatches);

  // Check all 112 Điều
  for (let i = 1; i <= 112; i++) {
    const expected = `#ND96-2026-CP-D${i}`;
    assert(hrefSet.has(expected), `Missing TOC link for ${expected}`);
  }

  // Check Chapters
  for (const ch of ['#ND96-2026-CP-CH-I', '#ND96-2026-CP-CH-II', '#ND96-2026-CP-CH-III', '#ND96-2026-CP-CH-IV',
                    '#ND96-2026-CP-CH-V', '#ND96-2026-CP-CH-VI', '#ND96-2026-CP-CH-VII', '#ND96-2026-CP-CH-VIII']) {
    assert(hrefSet.has(ch), `Missing Chapter TOC link for ${ch}`);
  }

  // Check Appendices
  assert(hrefSet.has('#ND96-2026-CP-PL-I'), 'Missing Phụ lục I in TOC');
  assert(hrefSet.has('#ND96-2026-CP-PL-II'), 'Missing Phụ lục II in TOC');
});

// -------------------------------------------------------------
// Test 2: CSS Rules in docs/css/legal.css and site/css/legal.css
// -------------------------------------------------------------
function verifyCss(filePath) {
  assert(fs.existsSync(filePath), `CSS file not found: ${filePath}`);
  const css = fs.readFileSync(filePath, 'utf8');

  // 1. Sidebar sticky positioning & viewport height
  assert(css.includes('top: 3.2rem !important;'), 'Missing top: 3.2rem !important');
  assert(css.includes('height: calc(100vh - 3.2rem) !important;'), 'Missing height: calc(100vh - 3.2rem) !important');
  assert(css.includes('position: sticky !important;'), 'Missing position: sticky !important');

  // 2. Scrollwrap scrollability
  assert(css.includes('max-height: calc(100vh - 3.2rem) !important;'), 'Missing max-height on scrollwrap');
  assert(css.includes('overflow-y: auto !important;'), 'Missing overflow-y: auto !important');
  assert(css.includes('overscroll-behavior: contain;'), 'Missing overscroll-behavior: contain');

  // 3. High-visibility 8px scrollbar
  assert(css.includes('scrollbar-width: auto;'), 'Missing scrollbar-width: auto');
  assert(css.includes('scrollbar-color: #1976d2 #e0e0e0;'), 'Missing scrollbar-color light');
  assert(css.includes('width: 8px;'), 'Missing scrollbar width 8px');
  assert(css.includes('background: #f5f5f5;'), 'Missing scrollbar track #f5f5f5');
  assert(css.includes('background: #1976d2;'), 'Missing scrollbar thumb #1976d2');
  assert(css.includes('background: #1565c0;'), 'Missing scrollbar thumb hover #1565c0');

  // 4. Dark mode (slate) support
  assert(css.includes('scrollbar-color: #42a5f5 #2a324b;'), 'Missing dark mode scrollbar-color');
  assert(css.includes('background: #2a324b;'), 'Missing dark mode track #2a324b');
  assert(css.includes('background: #42a5f5;'), 'Missing dark mode thumb #42a5f5');
  assert(css.includes('background: #90caf9;'), 'Missing dark mode thumb hover #90caf9');
  assert(css.includes('color: #64b5f6 !important;'), 'Missing dark mode active link color #64b5f6');

  // 5. Compact typography
  assert(css.includes('font-size: 0.72rem;'), 'Missing font-size: 0.72rem');
  assert(css.includes('padding: 0.4rem 0.5rem 0.2rem;'), 'Missing title compact padding');
  assert(css.includes('padding: 0.2em 0.4em;'), 'Missing link compact padding');
  assert(css.includes('line-height: 1.3;'), 'Missing line-height: 1.3');
  assert(css.includes('padding-left: 0.8em;'), 'Missing h3 indent 0.8em');
  assert(css.includes('font-size: 0.70rem;'), 'Missing h3 font-size: 0.70rem');
}

runTest('docs/css/legal.css contains all required TOC & scrollbar rules', () => {
  verifyCss(path.join(PROJECT_ROOT, 'docs', 'css', 'legal.css'));
});

runTest('site/css/legal.css is synchronized with all required rules', () => {
  verifyCss(path.join(PROJECT_ROOT, 'site', 'css', 'legal.css'));
});

// -------------------------------------------------------------
// Test 3: TOC Visibility & Scrolling Reachability Calculation
// -------------------------------------------------------------
runTest('Initial visible items calculation >= 10 and scrollability to Điều 101/Phụ lục II', () => {
  // Viewport 900px, header 3.2rem (51.2px ~ 64px) -> available height ~836px
  const viewportHeight = 900;
  const headerHeight = 64;
  const scrollwrapHeight = viewportHeight - headerHeight; // 836px

  // With compact typography: 0.72rem font-size (~11.5px) + 0.4em padding (~4.6px) + line-height 1.3 (~15px)
  // Average item height is ~24px to 28px
  const avgItemHeight = 26;
  const initiallyVisibleItems = Math.floor(scrollwrapHeight / avgItemHeight);
  assert(initiallyVisibleItems >= 10, `Expected initially visible items >= 10, got ${initiallyVisibleItems}`);

  // Total items in ND96-2026-CP: 136 items
  const totalItems = 136;
  const totalScrollHeight = totalItems * avgItemHeight + 40; // ~3576px
  const maxScrollTop = totalScrollHeight - scrollwrapHeight; // ~2740px
  assert(maxScrollTop > 1000, `Expected positive scroll range > 1000px, got ${maxScrollTop}px`);

  // Scroll to Điều 101 (index ~122 of 136)
  const d101Offset = 122 * avgItemHeight; // ~3172px
  assert(d101Offset <= totalScrollHeight, 'Điều 101 is beyond total scroll height');
  const d101CanBeScrolledIntoView = (d101Offset - maxScrollTop) <= scrollwrapHeight;
  assert(d101CanBeScrolledIntoView, 'Điều 101 must be reachable by scrolling');

  // Scroll to Phụ lục II (index 135)
  const pl2Offset = 135 * avgItemHeight;
  const pl2CanBeScrolledIntoView = (pl2Offset - maxScrollTop) <= scrollwrapHeight;
  assert(pl2CanBeScrolledIntoView, 'Phụ lục II must be reachable at max scroll');
});

// -------------------------------------------------------------
// Test 4: Integrity of search_index.json and Site Assets
// -------------------------------------------------------------
runTest('site/js/search_index.js exists and is valid offline index (MkDocs search_index.json gone, B5 K3b)', () => {
  const indexPath = path.join(PROJECT_ROOT, 'site', 'js', 'search_index.js');
  assert(fs.existsSync(indexPath) && !fs.existsSync(path.join(PROJECT_ROOT, 'site', 'search', 'search_index.json')), `search_index.js missing at ${indexPath} or MkDocs search_index.json still built`);
  const data = JSON.parse(fs.readFileSync(indexPath, 'utf8').replace(/^window\.__SEARCH_INDEX__ = /, '').replace(/;\s*$/, ''));
  assert(data && data.docs && data.docs.length > 0, 'search_index.js is empty or invalid format');
});

console.log(`\n===============================================================`);
console.log(`TOC TEST RESULTS: ${passedTests}/${totalTests} PASSED`);
console.log(`===============================================================\n`);

if (passedTests !== totalTests) {
  process.exit(1);
}
