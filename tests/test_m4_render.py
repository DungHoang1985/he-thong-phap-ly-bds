"""tests/test_m4_render.py
Automated Milestone 4 Test Suite for Legal Portal (F19, F20, F21, F22, F23).
Enforces:
1. Markdown Projection generation & escaping (docs/index.md, docs/assets/legal.css, docs/**/*.md).
2. MkDocs strict offline compilation (mkdocs build --strict -> exit code 0, 0 warnings).
3. Static site HTML DOM anchor coverage (100% canonical IDs mapped to DOM elements).
4. Strict Hyperlink Restriction (EXACTLY ZERO <a> tags for SAME_DOC_DEFAULT and AMBIGUOUS).
5. Backlinks details integrity (<details class="backlinks"> for nodes with incoming citations).
6. Table Matrix HTML representation (243 tables, <div class="table-wrap">, colspan, rowspan).
7. Complete offline enforcement (zero external Google Fonts or CDN requests).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
import bs4
import pytest
import yaml

# Determine legal-portal project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids

CORPUS_DOCS = ["L143-2025", "ND96-2026", "TT55-2026"]
EXPECTED_TABLE_COUNTS = {
    "L143-2025": 11,
    "ND96-2026": 2,
    "TT55-2026": 230,
}
TOTAL_EXPECTED_TABLES = 243
EXPECTED_COLSPAN_CELLS = 92
EXPECTED_ROWSPAN_CELLS = 192


def get_doc_md_path(docs_dir: Path, doc_id: str) -> Path:
    """Resolves Markdown document path per registry/PROJECT.md or fallback."""
    cand_sub = docs_dir / "luat-dau-tu" / f"{doc_id}.md"
    if cand_sub.exists():
        return cand_sub
    cand_root = docs_dir / f"{doc_id}.md"
    if cand_root.exists():
        return cand_root
    return cand_sub


def get_doc_html_path(site_dir: Path, doc_id: str) -> Path:
    """Resolves compiled HTML document path per registry/PROJECT.md or fallback."""
    cand_sub = site_dir / "luat-dau-tu" / f"{doc_id}.html"
    if cand_sub.exists():
        return cand_sub
    cand_root = site_dir / f"{doc_id}.html"
    if cand_root.exists():
        return cand_root
    return cand_sub


# ==============================================================================
# FIXTURES
# ==============================================================================

@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def docs_dir(project_root: Path) -> Path:
    return project_root / "docs"


@pytest.fixture(scope="session")
def site_dir(project_root: Path) -> Path:
    return project_root / "site"


@pytest.fixture(scope="session")
def mkdocs_config(project_root: Path) -> dict[str, Any]:
    cfg_file = project_root / "mkdocs.yml"
    assert cfg_file.exists(), f"mkdocs.yml not found at {cfg_file}"
    with open(cfg_file, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="session")
def registry_data(project_root: Path) -> dict[str, Any]:
    reg_file = project_root / "data" / "config" / "registry.json"
    with open(reg_file, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def citation_graph_data(project_root: Path) -> dict[str, Any]:
    graph_file = project_root / "data" / "citations" / "citation_graph.json"
    with open(graph_file, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def canonical_documents(project_root: Path) -> dict[str, dict[str, Any]]:
    docs = {}
    for doc_id in CORPUS_DOCS:
        doc_file = project_root / "data" / "documents" / f"{doc_id}.json"
        assert doc_file.exists(), f"Canonical document missing: {doc_file}"
        with open(doc_file, "r", encoding="utf-8") as f:
            docs[doc_id] = json.load(f)
    return docs


@pytest.fixture(scope="session")
def build_portal(project_root: Path, docs_dir: Path, site_dir: Path) -> subprocess.CompletedProcess:
    """Ensures render_md.py and mkdocs build --strict execute cleanly before tests."""
    render_script = project_root / "scripts" / "render_md.py"
    env = {**os.environ, "PYTHONUTF8": "1"}

    # 1. Run render_md.py if available
    if render_script.exists():
        r_render = subprocess.run(
            [sys.executable, str(render_script)],
            cwd=project_root,
            env=env,
            capture_output=True,
            text=True,
        )
        assert r_render.returncode == 0, f"scripts/render_md.py failed:\n{r_render.stderr}\n{r_render.stdout}"

    # 2. Run mkdocs build --strict
    r_build = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
    )
    return r_build


# ==============================================================================
# 1. CONFIGURATION & PRECONDITIONS (F22)
# ==============================================================================

class TestMkdocsConfiguration:
    """Verifies mkdocs.yml offline invariants and strict validation rules."""

    def test_mkdocs_file_exists(self, project_root: Path):
        cfg = project_root / "mkdocs.yml"
        assert cfg.exists(), "mkdocs.yml is missing from project root!"

    def test_offline_mode_invariants(self, mkdocs_config: dict[str, Any]):
        """Strictly enforces use_directory_urls: false and font: false for offline file:// support."""
        assert mkdocs_config.get("use_directory_urls") is False, (
            "use_directory_urls MUST be false for offline file:// browsing!"
        )
        assert mkdocs_config.get("strict") is True, (
            "strict MUST be true to fail on broken links or warnings!"
        )
        theme = mkdocs_config.get("theme", {})
        assert theme.get("name") == "material", "Theme must be 'material'"
        assert theme.get("language") == "vi", "Theme language must be 'vi'"
        assert theme.get("font") is False, (
            "theme.font MUST be false to prevent external Google Fonts requests!"
        )

    def test_link_validation_settings(self, mkdocs_config: dict[str, Any]):
        """Verifies validation settings to allow Plan v2.1 §12 compliant relative .html links."""
        val = mkdocs_config.get("validation", {})
        links = val.get("links", {})
        assert links.get("anchors") == "warn", (
            "validation.links.anchors must be 'warn' so --strict catches broken anchors!"
        )
        assert links.get("not_found") == "ignore", (
            "validation.links.not_found must be 'ignore' to allow .html cross-doc links!"
        )

    def test_assets_and_plugins(self, mkdocs_config: dict[str, Any]):
        extra_css = mkdocs_config.get("extra_css", [])
        assert any("legal.css" in css for css in extra_css), "assets/legal.css must be in extra_css!"
        exts = mkdocs_config.get("markdown_extensions", [])
        ext_names = [e if isinstance(e, str) else list(e.keys())[0] for e in exts]
        assert "attr_list" in ext_names, "attr_list extension required for anchor IDs"
        assert "md_in_html" in ext_names, "md_in_html extension required"

    def test_legal_css_assets_exist(self, docs_dir: Path):
        css_file = docs_dir / "assets" / "legal.css"
        assert css_file.exists(), f"docs/assets/legal.css missing at {css_file}"
        css_content = css_file.read_text(encoding="utf-8")
        assert ".cite-default" in css_content
        assert ".cite-ambiguous" in css_content
        assert ".cite-external" in css_content
        assert ".table-wrap" in css_content
        assert "details.backlinks" in css_content
        assert "scroll-margin-top" in css_content, "Scroll margin required for sticky header offset"

    def test_index_markdown_exists(self, docs_dir: Path):
        idx_file = docs_dir / "index.md"
        assert idx_file.exists(), f"docs/index.md missing at {idx_file}"
        idx_text = idx_file.read_text(encoding="utf-8")
        assert len(idx_text) > 500, "docs/index.md unexpectedly short!"
        for doc_id in CORPUS_DOCS:
            assert doc_id in idx_text, f"{doc_id} must be cataloged in index.md"


# ==============================================================================
# 2. STRICT STATIC SITE BUILD (F23)
# ==============================================================================

class TestMkdocsStrictBuild:
    """Verifies that mkdocs build --strict succeeds with exit code 0 and zero warnings."""

    def test_strict_build_execution(self, build_portal: subprocess.CompletedProcess):
        res = build_portal
        assert res.returncode == 0, (
            f"mkdocs build --strict FAILED with exit code {res.returncode}!\n"
            f"STDERR:\n{res.stderr}\nSTDOUT:\n{res.stdout}"
        )
        assert "Aborted with" not in res.stderr, f"Build aborted with warnings: {res.stderr}"

    def test_all_html_files_generated(self, site_dir: Path):
        idx_html = site_dir / "index.html"
        assert idx_html.exists(), f"site/index.html missing at {idx_html}"
        for doc_id in CORPUS_DOCS:
            doc_html = get_doc_html_path(site_dir, doc_id)
            assert doc_html.exists(), f"Generated HTML for {doc_id} missing at {doc_html}"
            assert doc_html.stat().st_size > 10000, f"HTML file unexpectedly small: {doc_html}"

    def test_strict_offline_zero_external_requests(self, site_dir: Path):
        """Assures zero CDN requests or remote fonts are present in any generated HTML."""
        for doc_id in ["index"] + CORPUS_DOCS:
            if doc_id == "index":
                html_path = site_dir / "index.html"
            else:
                html_path = get_doc_html_path(site_dir, doc_id)
            
            soup = bs4.BeautifulSoup(html_path.read_bytes(), "html.parser")
            external_links = []
            for tag in soup.find_all(["link", "script", "img"]):
                uri = tag.get("href") or tag.get("src") or ""
                if uri.startswith("http://") or uri.startswith("https://") or uri.startswith("//"):
                    external_links.append((tag.name, uri))

            assert len(external_links) == 0, (
                f"External CDN link detected in {html_path.name}: {external_links}. "
                "Must be 100% offline!"
            )


# ==============================================================================
# 3. DOM FRAGMENT ANCHORS INTEGRITY (F20)
# ==============================================================================

class TestDomFragmentAnchors:
    """Verifies that all Canonical JSON elements have corresponding DOM anchors."""

    def _collect_canonical_anchors(self, node: dict[str, Any]) -> list[str]:
        anchors = []
        nid = node.get("canonical_id") or node.get("id")
        if nid:
            anchors.append(ids.to_anchor(nid))
        for block in node.get("blocks", []):
            if block.get("kind") == "table" and block.get("id"):
                anchors.append(ids.to_anchor(block["id"]))
        for child in node.get("children", []):
            anchors.extend(self._collect_canonical_anchors(child))
        return anchors

    def test_all_canonical_anchors_present_in_dom(
        self, site_dir: Path, canonical_documents: dict[str, dict[str, Any]]
    ):
        for doc_id in CORPUS_DOCS:
            doc_json = canonical_documents[doc_id]
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")

            # Collect all expected anchors from Canonical JSON
            expected_anchors: list[str] = [ids.to_anchor(doc_id)]
            for node in doc_json.get("nodes", []):
                expected_anchors.extend(self._collect_canonical_anchors(node))

            # Query DOM for IDs
            dom_ids = set()
            for el in soup.find_all(id=True):
                dom_ids.add(el["id"])

            missing = [a for a in expected_anchors if a not in dom_ids]
            assert len(missing) == 0, (
                f"Missing {len(missing)} anchors in {doc_id}.html! Sample missing: {missing[:10]}"
            )


# ==============================================================================
# 4. STRICT HYPERLINK RESTRICTIONS (F21)
# ==============================================================================

class TestStrictHyperlinkRestrictions:
    """Enforces zero <a> tags for SAME_DOC_DEFAULT and AMBIGUOUS citations."""

    def test_zero_forbidden_a_tags_across_portal(self, site_dir: Path):
        total_cite_default = 0
        total_cite_ambiguous = 0
        total_cite_external = 0
        forbidden_a_tags: list[str] = []

        for doc_id in CORPUS_DOCS:
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")

            # 1. Inspect SAME_DOC_DEFAULT
            for sup in soup.find_all(class_="cite-default"):
                total_cite_default += 1
                if sup.name == "a":
                    forbidden_a_tags.append(f"{doc_id}: sup.cite-default is an <a> tag")
                if sup.find("a"):
                    forbidden_a_tags.append(f"{doc_id}: sup.cite-default contains <a> tag: {sup}")
                if sup.find_parent("a"):
                    forbidden_a_tags.append(f"{doc_id}: sup.cite-default wrapped in <a> tag: {sup}")
                assert "[~]" in sup.text, f"sup.cite-default missing '[~]' marker in {doc_id}"

            # 2. Inspect AMBIGUOUS
            for sp in soup.find_all(class_="cite-ambiguous"):
                total_cite_ambiguous += 1
                if sp.name == "a":
                    forbidden_a_tags.append(f"{doc_id}: span.cite-ambiguous is an <a> tag")
                if sp.find("a"):
                    forbidden_a_tags.append(f"{doc_id}: span.cite-ambiguous contains <a> tag: {sp}")
                if sp.find_parent("a"):
                    forbidden_a_tags.append(f"{doc_id}: span.cite-ambiguous wrapped in <a> tag: {sp}")

            # 3. Inspect UNRESOLVED
            for em in soup.find_all(class_="cite-external"):
                total_cite_external += 1
                if em.name == "a":
                    forbidden_a_tags.append(f"{doc_id}: em.cite-external is an <a> tag")
                if em.find("a"):
                    forbidden_a_tags.append(f"{doc_id}: em.cite-external contains <a> tag: {em}")
                if em.find_parent("a"):
                    forbidden_a_tags.append(f"{doc_id}: em.cite-external wrapped in <a> tag: {em}")

        assert len(forbidden_a_tags) == 0, (
            f"Strict Hyperlink Restriction VIOLATED! Found {len(forbidden_a_tags)} forbidden <a> tags:\n"
            + "\n".join(forbidden_a_tags[:10])
        )
        assert total_cite_default > 0, "Expected non-zero SAME_DOC_DEFAULT citations"
        assert total_cite_ambiguous > 0, "Expected non-zero AMBIGUOUS citations"


# ==============================================================================
# 5. BACKLINKS DETAILS BLOCK INTEGRITY (F20)
# ==============================================================================

class TestBacklinksDetails:
    """Verifies <details class="backlinks"> rendering for nodes with incoming citations."""

    def test_backlinks_present_on_target_nodes(
        self, site_dir: Path, citation_graph_data: dict[str, Any]
    ):
        backlinks_map = citation_graph_data.get("backlinks", {})
        assert len(backlinks_map) > 0, "citation_graph.json has empty backlinks!"

        # Group by target document
        by_doc: dict[str, list[str]] = {d: [] for d in CORPUS_DOCS}
        for target_id, bl_list in backlinks_map.items():
            if bl_list:
                doc_id = target_id.split("::")[0]
                if doc_id in by_doc:
                    by_doc[doc_id].append(target_id)

        for doc_id, targets in by_doc.items():
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")
            bl_blocks = soup.find_all("details", class_="backlinks")
            assert len(bl_blocks) > 0, f"No backlinks blocks rendered in {doc_id}.html!"

            # For each target node, verify summary text format
            for bl in bl_blocks:
                summary = bl.find("summary")
                assert summary is not None, f"Missing summary inside backlinks in {doc_id}"
                assert "Được dẫn chiếu từ" in summary.text
                links = bl.find_all("a", href=True)
                assert len(links) > 0, f"Backlinks details container has zero <a> links in {doc_id}"


# ==============================================================================
# 6. TABLE MATRIX HTML ARCHITECTURE (F11, F20)
# ==============================================================================

class TestTableMatrixRendering:
    """Verifies that all 243 tables are rendered with table-wrap, colspan, and rowspan."""

    def test_all_corpus_tables_rendered_with_wrapper(self, site_dir: Path):
        total_tables = 0
        total_wrappers = 0

        for doc_id in CORPUS_DOCS:
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")

            tables = soup.find_all("table")
            wrappers = soup.find_all("div", class_="table-wrap")

            assert len(tables) == EXPECTED_TABLE_COUNTS[doc_id], (
                f"Expected {EXPECTED_TABLE_COUNTS[doc_id]} tables in {doc_id}.html, got {len(tables)}"
            )
            assert len(tables) == len(wrappers), (
                f"Mismatch in {doc_id}.html: {len(tables)} tables vs {len(wrappers)} table-wraps"
            )

            for wrap in wrappers:
                assert wrap.get("style") == "overflow-x:auto;", (
                    f"Wrapper missing style='overflow-x:auto;' in {doc_id}"
                )
                tbl = wrap.find("table")
                assert tbl is not None, f"Wrapper does not contain table in {doc_id}"

            total_tables += len(tables)
            total_wrappers += len(wrappers)

        assert total_tables == TOTAL_EXPECTED_TABLES
        assert total_wrappers == TOTAL_EXPECTED_TABLES

    def test_table_matrix_colspan_and_rowspan(self, site_dir: Path):
        total_colspan = 0
        total_rowspan = 0

        for doc_id in CORPUS_DOCS:
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")

            for td in soup.find_all(["td", "th"]):
                if td.has_attr("colspan") and int(td["colspan"]) > 1:
                    total_colspan += 1
                if td.has_attr("rowspan") and int(td["rowspan"]) > 1:
                    total_rowspan += 1

        assert total_colspan == EXPECTED_COLSPAN_CELLS, (
            f"Expected {EXPECTED_COLSPAN_CELLS} cells with colspan > 1, got {total_colspan}"
        )
        assert total_rowspan == EXPECTED_ROWSPAN_CELLS, (
            f"Expected {EXPECTED_ROWSPAN_CELLS} cells with rowspan > 1, got {total_rowspan}"
        )

    def test_table_cell_citation_hyperlinks(self, site_dir: Path):
        """Verifies citations inside table cells obey hyperlink restrictions."""
        table_active_links = 0
        table_cite_default = 0

        for doc_id in CORPUS_DOCS:
            doc_html_path = get_doc_html_path(site_dir, doc_id)
            soup = bs4.BeautifulSoup(doc_html_path.read_bytes(), "html.parser")

            for wrap in soup.find_all("div", class_="table-wrap"):
                for td in wrap.find_all(["td", "th"]):
                    for a in td.find_all("a", href=True):
                        table_active_links += 1
                    for sup in td.find_all("sup", class_="cite-default"):
                        table_cite_default += 1
                        assert sup.name != "a" and sup.find("a") is None and sup.find_parent("a") is None

        assert table_active_links > 0, "Expected active <a> links inside table cells"
        assert table_cite_default > 0, "Expected cite-default elements inside table cells"
