const fs = require('fs');
const path = require('path');
const vm = require('vm');

function testFix() {
  const windowMock = {
    location: { pathname: 'site/index.html', hash: '' },
    sessionStorage: { getItem(){}, setItem(){} },
    performance: { now: () => Date.now() }
  };
  const documentMock = {
    readyState: 'complete',
    createElement: () => ({ classList: { add(){}, remove(){} }, style: {}, appendChild(){}, addEventListener(){} }),
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
    body: { appendChild: () => {} }
  };
  const sandbox = { window: windowMock, document: documentMock, console };
  vm.createContext(sandbox);

  let searchCode = fs.readFileSync(path.resolve(__dirname, '../docs/js/legal_search.js'), 'utf-8');

  // Apply proposed fix:
  // 1. Whitespace collapsing
  searchCode = searchCode.replace(
    'const qNorm = stripVN(query).trim();',
    'const qNorm = stripVN(query).trim().replace(/\\s+/g, " ");'
  );

  // 2. Strict article matching
  searchCode = searchCode.replace(
    `      if (targetDieu) {
        const reStart = new RegExp(\`^dieu\\\\s+\${targetDieu}[\\\\.\\\\s:]\`);
        const reWord = new RegExp(\`\\\\bdieu\\\\s+\${targetDieu}\\\\b\`);
        if (reStart.test(doc.norm_title)) {
          score += 10000 + docBoost;
        } else if (reWord.test(doc.norm_title)) {
          score += 5000 + docBoost;
        }
      }`,
    `      let isTargetMatch = false;
      if (targetDieu) {
        const reStart = new RegExp(\`^dieu\\\\s+\${targetDieu}[\\\\.\\\\s:]\`);
        const reWord = new RegExp(\`\\\\bdieu\\\\s+\${targetDieu}\\\\b\`);
        if (reStart.test(doc.norm_title)) {
          score += 10000 + docBoost;
          isTargetMatch = true;
        } else if (reWord.test(doc.norm_title)) {
          score += 5000 + docBoost;
          isTargetMatch = true;
        }
      }`
  );

  searchCode = searchCode.replace(
    'if (targetDieu && score >= 5000) {',
    'if (targetDieu && isTargetMatch && score >= 5000) {'
  );

  vm.runInContext(fs.readFileSync(path.resolve(__dirname, '../docs/js/search_index.js'), 'utf-8'), sandbox);
  vm.runInContext(searchCode, sandbox);

  const { searchIndex } = sandbox.window.__LEGAL_SEARCH__;

  console.log('=== TEST PROPOSED FIX ===');
  console.log('\n1. Test "Điều 1":');
  const resD1 = searchIndex('Điều 1', 25);
  console.log(`Results count for "Điều 1": ${resD1.length}`);
  resD1.forEach((r, i) => console.log(`   ${i+1}. [${r.score}] (${r.doc.doc_id}) ${r.doc.title}`));

  console.log('\n2. Test "uu dai dau tu" vs "  uu   dai   dau   tu  ":');
  const resNormal = searchIndex('uu dai dau tu', 5);
  const resSpaces = searchIndex('  uu   dai   dau   tu  ', 5);
  console.log(`Normal top 1: [${resNormal[0].score}] (${resNormal[0].doc.doc_id}) ${resNormal[0].doc.title}`);
  console.log(`Spaces top 1: [${resSpaces[0].score}] (${resSpaces[0].doc.doc_id}) ${resSpaces[0].doc.title}`);
  console.log(`Identical top 1: ${resNormal[0].doc.location === resSpaces[0].doc.location}`);
  console.log(`Identical scores: ${resNormal[0].score === resSpaces[0].score}`);

  console.log('\n3. Test Single-digit Article queries (Điều 1 .. Điều 9):');
  for (let num = 1; num <= 9; num++) {
    const q = `Điều ${num}`;
    const results = searchIndex(q, 30);
    const targetRegex = new RegExp(`^Điều ${num}[\\.\\s:]`, 'i');
    const exactMatches = results.filter(r => targetRegex.test(r.doc.title));
    const falseMatches = results.filter(r => !targetRegex.test(r.doc.title));
    console.log(`   Query "${q}": exact=${exactMatches.length}, leaked=${falseMatches.length} (total=${results.length})`);
  }
}

testFix();
