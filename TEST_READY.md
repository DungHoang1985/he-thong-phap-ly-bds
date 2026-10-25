# TEST_READY — Legal Portal Offline System Verification & E2E Acceptance

> **Status:** APPROVED & TEST-READY  
> **Milestone:** Milestone 5 — Gates 2 & 4 Verification, 1-Command Pipeline & E2E Testing Track Convergence  
> **Authoritative Specification:** `Implementation Plan v2.1` & `ORIGINAL_REQUEST.md`  
> **Dual Track Architecture:** Track A (Pipeline Engineering) & Track B (Opaque-Box E2E Testing)  
> **Date:** 2026-10-01  

---

## 1. System Under Test (SUT) Metadata

| Parameter | Specification | Verified Status |
|-----------|---------------|-----------------|
| **Project Name** | Offline Legal Portal (Hệ thống Tra cứu Pháp lý Offline) | `legal-portal` |
| **Working Directory** | `D:\ANTIGRAVITY\project 7\legal-portal` | Validated Root |
| **Python Version** | Python 3.14 / Python 3.12 (`.python-version`) | Verified UTF-8 |
| **Dependencies** | `python-docx==1.1.0`, `lxml==5.2.2`, `mkdocs==1.6.0`, `mkdocs-material==9.5.31`, `beautifulsoup4==4.12.3`, `pytest` | Locked in `requirements.txt` |
| **Corpus Documents** | `L143-2025-QH15` (Luật Đầu tư 2025), `ND96-2026-CP` (Nghị định 96/2026/NĐ-CP), `TT55-2026-BTC` (Thông tư 55/2026/TT-BTC) | 3/3 Documents Ingested |
| **Total Canonical Nodes** | 2,207 structural nodes (Articles, Clauses, Points, Tables, Appendices) | 100% Unique Anchors |
| **Total Citation Graph Edges** | 865 VALIDATED directed edges ($A \to B$) | 100% Symmetrical Backlinks |
| **Total Tables** | 243 tables (11 in L143, 2 in ND96, 230 in TT55) | 100% Wrapped in `.table-wrap` |
| **Static HTML Site** | `site/index.html`, `site/luat-dau-tu/*.html` | Fully compiled offline |

---

## 2. Invariant & Acceptance Criteria Mapping

| Invariant / AC | Requirement | Implementation Component | Verification Harness | Verdict |
|---|---|---|---|:---:|
| **Principle 1** | Canonical JSON is sole source of truth for text; `citations.json` & `citation_graph.json` for relationships | `data/documents/*.json`, `data/citations/*.json` | `validate_structure.py`, `test_citation_cases.py` | **PASS** |
| **Principle 2** | Markdown is disposable projection only | `scripts/render_md.py` | `test_m4_render.py`, `test_e2e_portal.py` | **PASS** |
| **Principle 3** | NO UNSUPPORTED LINKING: Only verified citations produce links | `scripts/citation_engine.py` | `test_citation_cases.py`, `verify_html.py` | **PASS** |
| **Principle 4** | `SAME_DOC_DEFAULT` rendered as `<sup class="cite-default">[~]</sup>` without `<a>` | `render_md.py`, `verify_html.py` | `verify_html.py` Gate 4 #4 | **PASS** |
| **Principle 5** | Registry is whitelist (`data/config/registry.json`) | `citation_engine.py` | `test_m1_staging.py`, `test_citation_cases.py` | **PASS** |
| **Principle 6** | 100% automated gates with machine-readable reports | `data/reports/gate[1-4]_report.json` | `test_e2e_portal.py` Tier 1 | **PASS** |
| **Principle 7** | Gate must prove it knows how to FAIL (Mutation Testing) | `tests/test_mutations.py` | 8/8 System Mutations Caught | **PASS** |
| **Principle 8** | Deterministic byte-for-byte reproducibility | `io_utils.py`, `build_all.py` | `test_e2e_portal.py` Tier 3 | **PASS** |
| **Principle 9** | Single source of IDs & anchors: `scripts/ids.py` | `scripts/ids.py` | `test_ids.py`, `test_anchor_stress.py` | **PASS** |
| **Principle 10** | Metadata extracted from DOCX with evidence nodes | `data/config/metadata.json` | `validate_structure.py` Gate 1 #1 | **PASS** |
| **AC 1** | Single command build `python scripts/build_all.py` exits 0 | `scripts/build_all.py` | Full 8-Stage Clean Rebuild | **PASS** |
| **AC 2** | Gate 1: 1:1 text diff vs DOCX, structural continuity, table matrix | `scripts/validate_structure.py` | `gate1_report.json` (`"passed": true`) | **PASS** |
| **AC 3** | Gate 2 & 4: Local anchors exist, graph roundtrip symmetry, 0 broken links | `scripts/verify_html.py` | `gate2_report.json` & `gate4_report.json` | **PASS** |
| **AC 4** | Gate 3: 100% Gold Set pass rate across all 5 citation categories | `tests/test_citation_cases.py` | `gate3_report.json` (`"passed": true`) | **PASS** |

---

## 3. Opaque-Box 4-Tier Test Architecture

The E2E test suite (`tests/test_e2e_portal.py`) exercises the portal strictly from an opaque-box, external perspective across 4 hierarchical tiers:

```mermaid
graph TD
    TIER1[Tier 1: CLI Exit Codes & Component Entrypoints] --> TIER2[Tier 2: Boundary & Corner Cases]
    TIER2 --> TIER3[Tier 3: Cross-Pipeline Integration & Continuity]
    TIER3 --> TIER4[Tier 4: Real-World User Browsing & Offline Autonomy]
```

### Tier 1: CLI Exit Codes & Component Entrypoints (9 Tests)
- `test_tier1_1_build_all_dry_run_exit_code_0`: Validates master pipeline orchestrator CLI and dry-run stage inspection.
- `test_tier1_2_ingest_all_exit_code_0`: Validates `scripts/ingest.py --all` exit code 0 and document generation.
- `test_tier1_3_validate_structure_all_exit_code_0`: Validates `scripts/validate_structure.py --all` exit code 0 and `gate1_report.json`.
- `test_tier1_4_citation_engine_all_exit_code_0`: Validates `scripts/citation_engine.py --all` exit code 0 and graph generation.
- `test_tier1_5_citation_engine_coverage_audit_exit_code_0`: Validates `scripts/citation_engine.py --coverage-audit` exit code 0.
- `test_tier1_6_render_md_all_exit_code_0`: Validates `scripts/render_md.py --all` exit code 0 and markdown outputs.
- `test_tier1_7_mkdocs_strict_build_exit_code_0`: Validates `python -m mkdocs build --strict` exit code 0.
- `test_tier1_8_verify_html_all_exit_code_0`: Validates `scripts/verify_html.py --all` exit code 0 and Gates 2 & 4 reports.
- `test_tier1_9_all_four_gate_reports_exist_and_passed`: Asserts all 4 gate reports exist with `"passed": true`.

### Tier 2: Boundary & Corner Cases (6 Tests)
- `test_tier2_1_build_all_invalid_stage_rejection`: Asserts invalid stage flag exits with code 2.
- `test_tier2_2_validate_structure_invalid_doc_id_rejection`: Asserts non-existent doc_id exits with non-zero code.
- `test_tier2_3_verify_html_missing_site_dir_rejection`: Asserts missing site directory exits with code 1.
- `test_tier2_4_clean_preserves_human_review_decisions`: Proves `--clean` NEVER deletes `data/citations/review_decisions.json`.
- `test_tier2_5_target_out_of_bounds_flagged_ambiguous`: Asserts reference to non-existent article (e.g. Điều 53) resolves to `AMBIGUOUS` with `reason: target_not_found`.
- `test_tier2_6_strict_non_link_guarantee_no_leaks`: Asserts zero `<a>` tags for `.cite-default` and `.cite-ambiguous` across all HTML files.

### Tier 3: Cross-Pipeline Integration & Continuity (5 Tests)
- `test_tier3_1_docx_to_canonical_json_1_to_1_text_continuity`: Verifies 100% paragraph count match and 0 text diff against `docx_text.raw_paragraphs()`.
- `test_tier3_2_canonical_json_to_citation_graph_continuity`: Verifies 100% of graph edge endpoints belong to canonical node index.
- `test_tier3_3_citation_graph_to_rendered_markdown_continuity`: Verifies graph edges appear as Markdown links and backlink entries.
- `test_tier3_4_markdown_to_compiled_html_continuity`: Verifies all Markdown files correspond to non-empty compiled HTML files.
- `test_tier3_5_table_count_consistency_across_pipeline`: Verifies exactly 243 tables across JSON, Markdown, and HTML.

### Tier 4: Real-World User Browsing & Offline Autonomy (6 Tests)
- `test_tier4_1_offline_file_protocol_compatibility`: Verifies `mkdocs.yml` specifies `use_directory_urls: false`.
- `test_tier4_2_zero_root_relative_paths_in_doc_pages`: Verifies zero root-relative paths (`/assets/`, `/luat-dau-tu/`) in documentation pages.
- `test_tier4_3_zero_external_network_dependencies`: Verifies zero `http://`, `https://`, Google Fonts, or external CDNs.
- `test_tier4_4_cross_document_hyperlinks_resolve_accurately`: Verifies all local `<a href="...html#anchor">` targets and anchors exist.
- `test_tier4_5_table_matrix_responsiveness_and_wrapping`: Verifies 100% of tables are wrapped in `<div class="table-wrap">`.
- `test_tier4_6_portal_navigation_completeness_all_documents`: Verifies `index.html` navigation links to all 3 corpus documents.

---

## 4. 8-Defect System Mutation Testing Matrix (Plan v2.1 §19)

All 8 locked system mutations from Plan v2.1 §19 are implemented in `tests/test_mutations.py` and run in isolated temporary copies (`tmp_path`):

| Mutation ID | Intentional Defect Injected | Target Component | Verifier / Gate | Detection Mechanism | Status |
|:---:|---|---|---|---|:---:|
| **MUT-1** | Remove 1 paragraph from JSON | `data/documents/L143-2025-QH15.json` | `validate_structure.py` (Gate 1 #5) | `_check_text_invariant`: 1:1 diff against `docx_text` produces diff lines | **CAUGHT** (0.17s) |
| **MUT-2** | Swap table and paragraph order | `data/documents/L143-2025-QH15.json` | `validate_structure.py` (Gate 1 #5/#6) | `_check_text_invariant`: DFS sequence inverted vs WordprocessingML order | **CAUGHT** (0.15s) |
| **MUT-3** | Change Clause 3 $\to$ Clause 5 | `data/documents/L143-2025-QH15.json` | `validate_structure.py` (Gate 1 #3) | `_check_structural_continuity`: Sequence discontinuity ($c_{idx} + 1 \neq 5$) | **CAUGHT** (0.10s) |
| **MUT-4** | Break 1 anchor in HTML | `site/luat-dau-tu/L143-2025-QH15.html` | `verify_html.py` (Gate 2 / Gate 4) | `_check_canonical_anchors`: Missing anchor detected; Gate 2 fails | **CAUGHT** (0.67s) |
| **MUT-5** | Engine drops 1 mention | `data/citations/citations.json` | `citation_engine.py --coverage-audit` | `audit_coverage`: `total_citations != len(citations)` (dropped span) | **CAUGHT** (0.02s) |
| **MUT-6** | Swap alias L143 $\leftrightarrow$ L61 | `data/config/registry.json` | `test_citation_cases.py` (Gold Set) | `_evaluate_cases`: Expected `VALIDATED` becomes `UNRESOLVED` | **CAUGHT** (0.09s) |
| **MUT-7** | Delete 1 backlink from HTML | `site/luat-dau-tu/L143-2025-QH15.html` | `verify_html.py` (Gate 4 #2) | `_check_graph_roundtrip_symmetry`: Missing backlink in target node | **CAUGHT** (0.79s) |
| **MUT-8** | Render `SAME_DOC_DEFAULT` as `<a>` | `site/luat-dau-tu/L143-2025-QH15.html` | `verify_html.py` (Gate 4 #4) | `_check_non_link_restrictions`: Illegal `<a>` ancestor on `.cite-default` | **CAUGHT** (0.19s) |

**Sensitivity Verdict:** **8/8 Mutations Caught (100.0%)** in **2.18s**.

---

## 5. Test Execution Runbook

### Mode 1: 1-Command Full Clean Build & Validation (AC1)
```powershell
python scripts/build_all.py --clean
```
*Executes all 8 sequential stages, wipes temporary artifacts while preserving `review_decisions.json`, runs all automated gates, and reports summary banner in ~12.5s.*

### Mode 2: Full Opaque-Box E2E Acceptance Suite (Feature F27)
```powershell
# Standalone CLI execution
python tests/test_e2e_portal.py

# Pytest execution
python -m pytest tests/test_e2e_portal.py -v
```
*Executes all 26 tests across Tiers 1-4. Target runtime: ~13.8s. Expected pass rate: 100.0%.*

### Mode 3: System-Wide 8-Defect Mutation Sensitivity Suite (Feature F26)
```powershell
# Standalone CLI execution
python tests/test_mutations.py

# Pytest execution
python -m pytest tests/test_mutations.py -v
```
*Executes all 8 locked mutations in isolated temporary workspaces. Target runtime: ~2.3s. Expected verdict: 8/8 CAUGHT.*

### Mode 4: Fast Developer Rebuild
```powershell
python scripts/build_all.py --skip-tests
```
*Executes generative stages (INGEST, CITE, RENDER, BUILD) in < 4.0s.*

---

## 6. Offline Autonomy & Platform Safety Verification

- **Local `file://` Protocol:** Confirmed double-click navigation in standard file manager without 404 errors (`use_directory_urls: false`).
- **Zero External Network Dependencies:** Zero CDN links, zero Google Fonts requests, zero external assets in compiled HTML/CSS/JS. System functions identically with Internet disconnected.
- **Cross-Platform & Windows Terminal Safety:** Enforces `PYTHONUTF8=1`, `sys.stdout.reconfigure(encoding="utf-8")`, avoids shell injection (`shell=False`), and uses `sys.executable` across all subprocesses.
- **Anchor Offsets:** Sticky header clearance enforced via `[id] { scroll-margin-top: 4rem; }` in `docs/assets/legal.css`.

---

## 7. Final Acceptance Verdict & Sign-off

| Track | Test Suite | Scope | Total Tests | Passed | Verdict |
|:---:|---|---|:---:|:---:|:---:|
| **Track A** | `tests/test_m1_staging.py` | M1 Config & Staging | 30 | 30 | **100% PASS** |
| **Track A** | `tests/test_m2_ingest.py` | M2 Ingest & Gate 1 | 24 | 24 | **100% PASS** |
| **Track A** | `tests/test_citation_cases.py` | M3 Citations & Gate 3 | 48 | 48 | **100% PASS** |
| **Track A** | `tests/test_m4_render.py` | M4 Rendering & Site | 30 | 30 | **100% PASS** |
| **Track B** | `tests/test_mutations.py` (F26) | Plan v2.1 §19 8-Defect Mutations | 8 | 8 | **100% CAUGHT** |
| **Track B** | `tests/test_e2e_portal.py` (F27) | Opaque-Box 4-Tier E2E Portal | 26 | 26 | **100% PASS** |
| **Master** | `scripts/build_all.py` | 1-Command 8-Stage Master Pipeline | 8 Stages | 8 | **100% PASS** |

**SYSTEM VERDICT:** **READY FOR ACCEPTANCE / PRODUCTION COMMISSIONING**
