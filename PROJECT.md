# Project: Offline Legal Portal (Hệ thống Tra cứu Pháp lý Offline)

## Architecture

The system transforms raw legal DOCX documents into an offline, fully linked, static hypertext portal (MkDocs HTML) following the locked specifications of `Implementation Plan v2.1`.

```mermaid
graph TD
    DOCX[Source DOCX: luat dau tu] --> STAGE[source/luat-dau-tu/<doc_id>/original.docx]
    STAGE --> INGEST[scripts/ingest.py]
    INGEST --> CANONICAL[data/documents/<doc_id>.json]
    CANONICAL --> GATE1[scripts/validate_structure.py - Gate 1]
    CANONICAL --> CITE_ENG[scripts/citation_engine.py]
    CONFIG[data/config/*.json] --> CITE_ENG
    GOLD[tests/gold_set_citations.json] --> GATE3[tests/test_citation_cases.py - Gate 3]
    CITE_ENG --> GRAPH[data/citations/citations.json & citation_graph.json]
    CANONICAL --> RENDER[scripts/render_md.py]
    GRAPH --> RENDER
    RENDER --> DOCS[docs/luat-dau-tu/*.md]
    DOCS --> MKDOCS[mkdocs build --strict]
    MKDOCS --> SITE[site/ HTML]
    SITE --> GATE2_4[scripts/verify_html.py - Gate 2 & 4]
    BUILD_ALL[scripts/build_all.py] -->|1-Command Master Pipeline| SITE
```

### The 10 Invariant Locked Principles
1. **DUAL SOURCE OF TRUTH**: Canonical JSON is the sole source of truth for legal content/structure; `citations.json` & `citation_graph.json` are the sole sources of truth for cross-references. Markdown files in `docs/` are disposable projections.
2. **MARKDOWN AS PROJECTION ONLY**: Markdown files are never edited by hand and can be wiped and re-rendered idempotently at any time.
3. **NO UNSUPPORTED LINKING**: Only validated citations produce active `<a>` links. Unresolved or candidate citations must never generate unverified links.
4. **SAME_DOC_DEFAULT IS A CANDIDATE ONLY**: Intra-document citations without explicit document names remain candidates; rendered as text with `<sup class="cite-default">[~]</sup>` without `<a>` tags unless human-approved.
5. **REGISTRY AS WHITELIST**: Only documents cataloged in `registry.json` can be resolved as link targets.
6. **100% AUTOMATED GATES WITH MACHINE-READABLE REPORTS**: Every gate generates `gate_report.json` with machine-verifiable exit codes.
7. **MUTATION TESTING PROOF**: Test harnesses are validated by 8 mutation tests to prove they fail when intentional defects are introduced.
8. **DETERMINISTIC REPRODUCIBILITY**: `build_all.py` produces byte-identical outputs from identical inputs across executions.
9. **SINGLE SOURCE OF IDS (`ids.py`)**: All scripts share `ids.py` for canonical ID generation, anchor sanitization, and URL encoding.
10. **EVIDENCE-BACKED METADATA**: Every metadata property in `metadata.json` is backed by an explicit evidence node in the document text.

---

## Code Layout

```
legal-portal/
├── .python-version
├── requirements.txt
├── mkdocs.yml
├── data/
│   ├── config/
│   │   ├── metadata.json
│   │   ├── registry.json
│   │   ├── ingest_rules.json
│   │   └── citation_rules.json
│   ├── documents/
│   │   ├── L143-2025-QH15.json
│   │   ├── ND96-2026-CP.json
│   │   └── TT55-2026-BTC.json
│   ├── citations/
│   │   ├── citations.json
│   │   ├── citation_graph.json
│   │   └── review_decisions.json
│   └── reports/
│       ├── gate1_report.json
│       ├── gate2_report.json
│       ├── gate3_report.json
│       └── gate4_report.json
├── docs/
│   ├── index.md
│   ├── assets/
│   │   └── extra.css
│   └── luat-dau-tu/
│       ├── L143-2025-QH15.md
│       ├── ND96-2026-CP.md
│       └── TT55-2026-BTC.md
├── scripts/
│   ├── ids.py
│   ├── docx_text.py
│   ├── ingest.py
│   ├── citation_engine.py
│   ├── render_md.py
│   ├── validate_structure.py
│   ├── verify_html.py
│   └── build_all.py
├── source/
│   └── luat-dau-tu/
│       ├── L143-2025-QH15/original.docx
│       ├── ND96-2026-CP/original.docx
│       └── TT55-2026-BTC/original.docx
├── tests/
│   ├── gold_set_citations.json
│   ├── test_citation_cases.py
│   ├── test_mutations.py
│   └── e2e/
└── site/ (generated static HTML)
```

---

## Feature Inventory

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F01 | Source DOCX Staging | Staging raw DOCX files from `luat dau tu/` to `source/luat-dau-tu/<doc_id>/original.docx` | M1 | Survey / Plan v2.1 §4 |
| F02 | Virtual Environment & Deps | Setting up `.venv` with `mkdocs`, `mkdocs-material`, `pytest`, `python-docx`, `lxml`, `beautifulsoup4` | M1 | Survey / Plan v2.1 §3 |
| F03 | Canonical ID Module | Implementing `scripts/ids.py` with 23-letter alphabet, delimiter `::`, anchor `-`, and URL builders | M1 | Survey / Plan v2.1 §7-8 |
| F04 | Metadata Auto-Generation | Generating `data/config/metadata.json` with official identifiers, gazette dates, and verified counts | M1 | ORIGINAL_REQUEST R1 |
| F05 | Registry Auto-Generation | Generating `data/config/registry.json` whitelist with short names, aliases, and document paths | M1 | ORIGINAL_REQUEST R1 |
| F06 | Ingest Rules Generation | Generating `data/config/ingest_rules.json` with regex patterns, table rules, and quote handling | M1 | ORIGINAL_REQUEST R1 |
| F07 | Citation Rules Generation | Generating `data/config/citation_rules.json` with prefix patterns and disambiguation configs | M1 | ORIGINAL_REQUEST R1 |
| F08 | Review Decisions Store | Initializing `data/citations/review_decisions.json` schema for human-approved candidate overrides | M1 | Plan v2.1 §5.6 |
| F09 | WordprocessingML Ingest Engine | Implementing `scripts/ingest.py` state machine strictly matching `docx_text.py` DFS traversal order | M2 | Plan v2.1 §10 |
| F10 | Quote & Appendix Handling | Handling quote continuation blocks (e.g. `“...`) and appendix state switches without breaking clause continuity | M2 | Survey / Edge Cases |
| F11 | Table Extraction & Matrix Format | Extracting Word tables into Canonical JSON matrix representation preserving row/col order | M2 | Survey / Plan v2.1 §5.3 |
| F12 | Canonical JSON Generator | Producing `data/documents/<doc_id>.json` conforming to Canonical Document Schema | M2 | Plan v2.1 §5.3 |
| F13 | Independent Structure Validator | Implementing `scripts/validate_structure.py` for Gate 1 (1:1 text diff vs docx_text, hierarchy continuity, table count) | M2 | ORIGINAL_REQUEST Gate 1 |
| F14 | Gold Set Test Corpus | Generating `tests/gold_set_citations.json` with >=100 real examples covering POSITIVE, SAME_DOC_DEFAULT, AMBIGUOUS, UNRESOLVED, NEGATIVE | M3 | ORIGINAL_REQUEST R2 |
| F15 | 5-Stage Citation Engine | Implementing `scripts/citation_engine.py` (DETECT, NORMALIZE, RESOLVE, VALIDATE, GRAPH) | M3 | Plan v2.1 §11 |
| F16 | Disambiguation & Follower Rules | Enforcing 13-row resolve table and `FOLLOWERS_CLOSE` safety rule (excluding "số", "năm", "ngày") | M3 | Survey / Plan v2.1 §11.3 |
| F17 | Citation Graph Generator | Constructing `data/citations/citations.json` and `data/citations/citation_graph.json` with bidirectional backlinks | M3 | Plan v2.1 §5.4-5.5 |
| F18 | Citation Test Suite & Audit | Implementing `tests/test_citation_cases.py` achieving 100% Gold Set pass rate and 0 orphan mentions | M3 | ORIGINAL_REQUEST Gate 3 |
| F19 | Markdown Projection Engine | Implementing `scripts/render_md.py` projecting Canonical JSON + Citation Graph into `docs/` Markdown | M4 | Plan v2.1 §12 |
| F20 | Anchor Spans & Backlinks Details | Rendering HTML span anchors `<span id="..."></span>`, backlinks `<details class="backlinks">`, and `<div class="table-wrap">` | M4 | Plan v2.1 §12 |
| F21 | Hyperlink Restriction Enforcement | Strict rule: SAME_DOC_DEFAULT renders `<sup class="cite-default">[~]</sup>` without `<a>`; AMBIGUOUS renders `<span class="cite-ambiguous">` without `<a>` | M4 | ORIGINAL_REQUEST Gate 2&4 |
| F22 | Offline MkDocs Configuration | Authoring `mkdocs.yml` with `use_directory_urls: false`, Material theme, navigation, and offline CSS | M4 | Plan v2.1 §13 |
| F23 | Strict Static Site Generation | Executing `mkdocs build --strict` generating complete static HTML portal into `site/` | M4 | ORIGINAL_REQUEST Gate 2 |
| F24 | HTML Integrity Verifier | Implementing `scripts/verify_html.py` validating local hrefs, anchors, backlinks, and asserting 0 forbidden `<a>` tags | M5 | ORIGINAL_REQUEST Gate 2&4 |
| F25 | 1-Command Pipeline Orchestrator | Implementing `scripts/build_all.py` (PATH-safe, sys.executable, UTF-8, exit code 0 across 8 stages) | M5 | ORIGINAL_REQUEST AC1 |
| F26 | Mutation Testing Verification | Implementing `tests/test_mutations.py` to verify Gate 1-4 sensitivity against 8 deliberate defects | M5 | Plan v2.1 §19 |
| F28 | Offline Search Index Packaging | Generating `docs/js/search_index.js` exporting `window.__SEARCH_INDEX__` to bypass `file://` CORS/fetch | M6 | Follow-up R1 |
| F29 | In-Page Search Engine & Diacritic Normalization | Pure JS main-thread search with 1:1 NFC Vietnamese diacritic normalization and multi-tier ranking | M6 | Follow-up R1 & R2 |
| F30 | Responsive Search Modal UI | Modal UI (<200ms opening, `Ctrl+K` / `/` hotkeys, Up/Down/Enter nav, snippet `<mark>` highlight, anchor jump) | M6 | Follow-up R1 |
| F31 | TOC Secondary Sidebar Full Scrollability | CSS override `.md-sidebar--secondary` and `.md-sidebar__scrollwrap` enabling scrolling to all 136+ items | M7 | Follow-up R3 |
| F32 | High-Visibility Scrollbar & Compact TOC Typography | 8px-10px visible scrollbar with high contrast in light/dark mode and compact `0.72rem` typography | M7 | Follow-up R3 |
| F33 | Dark Mode Palette Toggle & Persistence | Dual palette in `mkdocs.yml` (`default` & `slate`) with weather icons and `localStorage` sync in `legal_nav.js` | M8 | Follow-up R4 |
| F34 | Dark Mode Stylesheet Overrides | Scoped `[data-md-color-scheme="slate"]` styles for high contrast citations, badges, backlinks, and modal | M8 | Follow-up R4 |
| F35 | In-Page Search Keyword Highlight & Anchor Flash | Diacritic-insensitive TreeWalker highlighting terms across page, and flashing target Article heading in viewport | M8 | Follow-up R4 |
| F36 | Header Search Button & Grouped Results | Permanent `#legal-search-btn` in header toolbar and search results grouped by document with counts | M8 | Follow-up R4 |
| F37 | Master Integration, Clean Build & E2E Validation | Clean build (`render_md.py` & `mkdocs build` exit 0, `search_index.json` preserved) and 100% E2E acceptance tests | M9 | Follow-up AC |

---

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Environment & Config Staging (R1, Slice 0a) | F01, F02, F03, F04, F05, F06, F07, F08 | None | DONE |
| M2 | Ingest Engine & Gate 1 Structural Validation (Slice 0, 1, 2) | F09, F10, F11, F12, F13 | M1 | DONE |
| M3 | Citation Engine & Gate 3 Gold Set Validation (R2, Slice 1, 2) | F14, F15, F16, F17, F18 | M1, M2 | DONE |
| M4 | Markdown Renderer & Static Site Build (Slice 0, 3) | F19, F20, F21, F22, F23 | M2, M3 | DONE |
| M5 | HTML Verification, Master Pipeline & Adversarial Hardening (Gates 2, 4) | F24, F25, F26, F27 | M4, E2E | DONE |
| E2E | Opaque-Box E2E Testing Track | Test infra, Tier 1-4 test cases, TEST_READY.md | None (Derived from ORIGINAL_REQUEST.md) | DONE |
| M6 | Offline Search Engine & Index Generation (R1, R2) | F28, F29, F30 | M4, M5 | DONE (Iteration 2 Gate PASS: 33/33 adversarial tests, 0 leaks, 2.08ms latency, clean audit) |
| M7 | TOC Secondary Sidebar Full Scrollability (R3) | F31, F32 | M4 | DONE (Iteration 1 Gate PASS: 136/136 headings scrollable, 8px high-contrast scrollbar, clean audit) |
| M8 | UX Enhancements (Dark Mode, Header Search, In-Page Highlight) (R4) | F33, F34, F35, F36 | M6, M7 | DONE (Iteration 1 Gate PASS: dark mode, header search button, TreeWalker highlight, grouping, clean audit) |
| M9 | Master Integration, Clean Build & E2E Verification (AC) | F37 | M6, M7, M8 | IN_PROGRESS |

---

## Interface Contracts

### 1. `scripts/ids.py` Interface
```python
def make_canonical_id(doc_id: str, article: str = None, clause: str = None, point: str = None) -> str: ...
def make_anchor(doc_id: str, article: str = None, clause: str = None, point: str = None) -> str: ...
def parse_canonical_id(canonical_id: str) -> dict: ...
def parse_anchor(anchor: str) -> dict: ...
def url_for(canonical_id: str, current_doc_id: str = None) -> str: ...
```

### 2. Canonical JSON Schema (`data/documents/<doc_id>.json`)
```json
{
  "doc_id": "L143-2025-QH15",
  "meta": { "title": "Luật Đầu tư", "official_number": "143/2025/QH15", "issue_date": "2025-12-11" },
  "body": [
    {
      "type": "CHAPTER | SECTION | ARTICLE | TABLE | APPENDIX",
      "canonical_id": "L143-2025-QH15::dieu-1",
      "anchor": "L143-2025-QH15-dieu-1",
      "title": "Điều 1. Phạm vi điều chỉnh",
      "text": "...",
      "clauses": [
        {
          "type": "CLAUSE",
          "canonical_id": "L143-2025-QH15::dieu-1::khoan-1",
          "anchor": "L143-2025-QH15-dieu-1-khoan-1",
          "number": "1",
          "text": "...",
          "points": [...]
        }
      ]
    }
  ]
}
```

### 3. Citation Graph Schema (`data/citations/citation_graph.json`)
```json
{
  "nodes": {
    "L143-2025-QH15::dieu-12::khoan-4": { "title": "Khoản 4 Điều 12 Luật Đầu tư", "doc_id": "L143-2025-QH15" }
  },
  "edges": [
    {
      "source": "ND96-2026-CP::dieu-5::khoan-1",
      "target": "L143-2025-QH15::dieu-12::khoan-4",
      "status": "VALIDATED",
      "text": "khoản 4 Điều 12 Luật Đầu tư"
    }
  ],
  "backlinks": {
    "L143-2025-QH15::dieu-12::khoan-4": [
      {
        "source": "ND96-2026-CP::dieu-5::khoan-1",
        "anchor": "ND96-2026-CP-dieu-5-khoan-1",
        "doc_id": "ND96-2026-CP",
        "citation_text": "khoản 4 Điều 12 Luật Đầu tư"
      }
    ]
  }
}
```

### 4. Gate Verification Contracts
- **Gate 1 (`scripts/validate_structure.py`)**: Reads Canonical JSON and compares normalized paragraphs 1:1 against `docx_text.raw_paragraphs()`. Emits `data/reports/gate1_report.json` with `"passed": true`.
- **Gate 2 & 4 (`scripts/verify_html.py`)**: Traverses generated `site/**/*.html`, parses DOM, verifies every local anchor exists, verifies backlinks match graph, and asserts 0 `<a>` tags for `.cite-default` and `.cite-ambiguous`. Emits `data/reports/gate2_report.json` and `data/reports/gate4_report.json`.
- **Gate 3 (`tests/test_citation_cases.py`)**: Tests `citation_engine.py` against `tests/gold_set_citations.json`. Emits `data/reports/gate3_report.json` confirming 100% pass rate.
