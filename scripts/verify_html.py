#!/usr/bin/env python3
"""
scripts/verify_html.py — Official HTML Integrity Verifier (Gates 2 & 4).
Official implementation conforming to Implementation Plan v2.1 §15, §17 & PROJECT.md (F24).

Enforces:
  Gate 2:
    - 100% Canonical Document IDs exist as HTML element anchors.
    - Zero external network assets/CDNs (strict offline autonomy).
    - Relative asset URLs for local file:// protocol compatibility.
    - Responsive table wrap containers (<div class="table-wrap">).
    - Emits data/reports/gate2_report.json.

  Gate 4:
    - Static portal completeness (all corpus documents + index.html).
    - Hyperlink integrity (zero broken same-page anchors or cross-page links).
    - Strict non-link restriction (0 <a> tags for cite-default and cite-ambiguous).
    - Citation graph round-trip symmetry across all directed edges A -> B:
        (a) Source anchor A exists in source HTML.
        (b) Source node A contains forward link to target anchor B.
        (c) Target node B contains backlink pointing back to source anchor A.
    - Emits data/reports/gate4_report.json.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import posixpath
import re
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlparse
from bs4 import BeautifulSoup, Tag

# Safe UTF-8 console output for Windows terminal environments
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def find_project_root() -> Path:
    """Finds the project root directory by searching upward for marker files."""
    curr = Path(__file__).resolve()
    for parent in [curr.parent, *curr.parents]:
        if (parent / "PROJECT.md").exists() or (parent / "mkdocs.yml").exists():
            return parent
    return Path.cwd().resolve()


PROJECT_ROOT = find_project_root()
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    import ids
except ImportError:
    # Fallback minimal anchor converter if ids.py cannot be imported
    class _IdsFallback:
        @staticmethod
        def to_anchor(canonical_id: str) -> str:
            return re.sub(r"[^A-Za-z0-9\-]", "_", canonical_id.replace("::", "-"))

    ids = _IdsFallback()


# ==============================================================================
# 1. HTML DOCUMENT MODEL & CACHE
# ==============================================================================

class HTMLDocument:
    """Represents a pre-parsed HTML document with an O(1) element ID index."""

    def __init__(self, path: Path, site_dir: Path):
        self.path: Path = path.resolve()
        self.rel_path: str = path.resolve().relative_to(site_dir.resolve()).as_posix()
        self.name: str = path.name
        self.content: str = path.read_text(encoding="utf-8", errors="replace")
        self.soup: BeautifulSoup = BeautifulSoup(self.content, "html.parser")

        # Fast O(1) indices for element ID and name attributes
        self.id_to_element: Dict[str, Tag] = {}
        self.all_ids: Set[str] = set()

        for el in self.soup.find_all(attrs={"id": True}):
            el_id = el["id"]
            self.all_ids.add(el_id)
            if el_id not in self.id_to_element:
                self.id_to_element[el_id] = el

        for el in self.soup.find_all(attrs={"name": True}):
            name_val = el["name"]
            self.all_ids.add(name_val)
            if name_val not in self.id_to_element:
                self.id_to_element[name_val] = el


# ==============================================================================
# 2. GATE 2 VALIDATION ENGINE
# ==============================================================================

class Gate2Verifier:
    """
    Validates Gate 2 Invariants:
      1. Canonical ID Coverage: 100% canonical IDs from data/documents/*.json exist as anchors.
      2. Strict Offline Autonomy: Zero external assets (http/https/fonts/CDNs).
      3. Relative Asset Paths: All asset paths in documentation pages are relative (file:// safe).
      4. Table Matrix Wrapping: 100% of tables wrapped in <div class="table-wrap">.
    """

    EXTERNAL_URL_REGEX = re.compile(r"^(https?:)?//", re.IGNORECASE)
    CSS_URL_PATTERN = re.compile(r"url\s*\(\s*['\"]?(https?:)?//", re.IGNORECASE)
    CSS_IMPORT_PATTERN = re.compile(r"@import\s+['\"]?(https?:)?//", re.IGNORECASE)

    RESOURCE_TAG_ATTRS = [
        ("link", "href"),
        ("script", "src"),
        ("img", "src"),
        ("iframe", "src"),
        ("source", "src"),
        ("audio", "src"),
        ("video", "src"),
        ("embed", "src"),
        ("object", "data"),
    ]

    def __init__(
        self,
        site_dir: Path,
        docs_dir: Path,
        quiet: bool = False,
    ):
        self.site_dir = site_dir.resolve()
        self.docs_dir = docs_dir.resolve()
        self.quiet = quiet
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def log(self, msg: str) -> None:
        if not self.quiet:
            print(msg)

    def verify(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        self.errors.clear()
        self.warnings.clear()

        self.log("\n" + "=" * 70)
        self.log("GATE 2 — HTML INTEGRITY & OFFLINE AUTONOMY VALIDATION")
        self.log("=" * 70)

        # 1. Canonical Anchor Coverage Check
        anchor_check_result = self._check_canonical_anchors(html_docs)

        # 2. Strict Offline Autonomy Check
        offline_check_result = self._check_offline_autonomy(html_docs)

        # 3. Relative Asset Paths Check
        relative_check_result = self._check_relative_assets(html_docs)

        # 4. Table Wrapper Check
        table_wrap_result = self._check_table_wrappers(html_docs)

        overall_passed = len(self.errors) == 0

        total_checks = 4
        passed_checks = sum(
            1 for c in (anchor_check_result, offline_check_result, relative_check_result, table_wrap_result)
            if c.get("status") == "PASS"
        )

        total_nodes = anchor_check_result.get("total_expected", 0)
        missing_nodes = anchor_check_result.get("missing_count", 0)
        coverage_pct = 100.0 if total_nodes == 0 else round((total_nodes - missing_nodes) / total_nodes * 100.0, 2)

        report = {
            "gate": "GATE_2_HTML",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "passed": overall_passed,
            "summary": {
                "total_html_files": len(html_docs),
                "total_canonical_nodes": total_nodes,
                "canonical_anchors_missing": missing_nodes,
                "canonical_anchor_coverage_percent": coverage_pct,
                "external_resource_violations": offline_check_result.get("external_resources_count", 0),
                "absolute_asset_violations": relative_check_result.get("root_relative_assets_count", 0),
                "unwrapped_tables_count": table_wrap_result.get("unwrapped_tables_count", 0),
                "total_checks_evaluated": total_checks,
                "total_checks_passed": passed_checks,
            },
            "checks": {
                "canonical_anchors": anchor_check_result,
                "offline_autonomy": offline_check_result,
                "relative_assets": relative_check_result,
                "table_wrappers": table_wrap_result,
            },
            "errors": list(self.errors),
        }

        self.log("-" * 70)
        self.log(f"Gate 2 Verdict: {'PASSED (Exit 0)' if overall_passed else 'FAILED (Exit 1)'}")
        self.log(f"  * Canonical Anchors: {total_nodes - missing_nodes}/{total_nodes} ({coverage_pct}%)")
        self.log(f"  * Offline Autonomy Violations: {len(offline_check_result.get('violations', []))}")
        self.log(f"  * Relative Asset Violations: {len(relative_check_result.get('violations', []))}")
        self.log(f"  * Table Wrappers: {table_wrap_result.get('total_tables', 0)} checked, {table_wrap_result.get('unwrapped_tables_count', 0)} unwrapped")
        self.log("-" * 70)

        return report

    def _check_canonical_anchors(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Verifies that 100% of canonical IDs in data/documents/*.json exist as element IDs in HTML."""
        total_nodes = 0
        missing_anchors = []
        breakdown = {}

        json_files = sorted(self.docs_dir.glob("*.json"))
        if not json_files:
            err = f"No canonical document JSON files found in {self.docs_dir}"
            self.errors.append(err)
            return {"status": "FAIL", "error": err}

        for jf in json_files:
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
            except Exception as e:
                err = f"Failed to parse JSON file {jf.name}: {e}"
                self.errors.append(err)
                continue

            doc_id = data.get("doc_id") or data.get("document_id") or jf.stem
            html_path = (self.site_dir / "luat-dau-tu" / f"{doc_id}.html").resolve()

            if html_path not in html_docs:
                err = f"Compiled HTML file missing for {doc_id}: {html_path}"
                self.errors.append(err)
                breakdown[doc_id] = {"total": 0, "missing": 0, "status": "FILE_MISSING"}
                continue

            doc_obj = html_docs[html_path]
            canonical_ids: List[str] = []

            def _collect_ids(node: Any) -> None:
                if not isinstance(node, dict):
                    return
                cid = node.get("canonical_id") or node.get("id")
                if cid:
                    canonical_ids.append(cid)
                for k in ("nodes", "children", "clauses", "points", "body", "sections", "articles", "items"):
                    for child in node.get(k, []):
                        _collect_ids(child)
                for b in node.get("blocks", []):
                    if isinstance(b, dict):
                        bid = b.get("id")
                        if bid:
                            canonical_ids.append(bid)
                        if b.get("kind") == "table":
                            for r in b.get("rows", []):
                                for cell in r.get("cells", []):
                                    for cb in cell.get("blocks", []):
                                        _collect_ids(cb)
                # Bảng lồng từ tầng 3 (N2, 06/12/2026: NĐ 151 PL-II::T52::T1::T1): `cb` ở trên là chính khối bảng,
                # nên phải đi tiếp các ô của nó — trước đây mã nút bảng tầng 3 không được đếm, lệch đếm lại C3
                if node.get("kind") == "table":
                    for r in node.get("rows", []):
                        for cell in r.get("cells", []):
                            for cb in cell.get("blocks", []):
                                _collect_ids(cb)

            for top in (data.get("nodes") or data.get("body") or []):
                _collect_ids(top)

            doc_missing = []
            for cid in canonical_ids:
                total_nodes += 1
                expected_anchor = ids.to_anchor(cid)
                if expected_anchor not in doc_obj.all_ids:
                    doc_missing.append({"canonical_id": cid, "expected_anchor": expected_anchor})
                    missing_anchors.append((doc_id, cid, expected_anchor))

            breakdown[doc_id] = {
                "total": len(canonical_ids),
                "missing": len(doc_missing),
                "status": "PASS" if len(doc_missing) == 0 else "FAIL",
                "missing_samples": doc_missing[:5],
            }

            if doc_missing:
                err = f"[{doc_id}] Missing {len(doc_missing)}/{len(canonical_ids)} canonical anchors in HTML. Sample: {doc_missing[:3]}"
                self.errors.append(err)

        passed = len(missing_anchors) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "total_expected": total_nodes,
            "missing_count": len(missing_anchors),
            "missing_samples": [{"doc_id": d, "canonical_id": c, "anchor": a} for d, c, a in missing_anchors[:10]],
            "breakdown_by_doc": breakdown,
        }

    @classmethod
    def _css_tai_tu_mang(cls, css: str) -> bool:
        """CSS có `url(http(s)://…)`, `url(//…)` hoặc `@import` trỏ ra máy chủ ngoài."""
        return bool(cls.CSS_URL_PATTERN.search(css) or cls.CSS_IMPORT_PATTERN.search(css))

    def _check_offline_autonomy(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Verifies zero external resources (http/https/fonts/CDNs) across all HTML, CSS, and JS assets."""
        violations = []

        # 1. HTML Resource Tags
        for path, doc in html_docs.items():
            for tag_name, attr in self.RESOURCE_TAG_ATTRS:
                for el in doc.soup.find_all(tag_name):
                    val = el.get(attr)
                    if not val:
                        continue
                    val = val.strip()
                    if (
                        self.EXTERNAL_URL_REGEX.search(val)
                        or "fonts.googleapis.com" in val
                        or "fonts.gstatic.com" in val
                        or "cdnjs.cloudflare.com" in val
                    ):
                        violations.append({
                            "file": doc.rel_path,
                            "tag": tag_name,
                            "attribute": attr,
                            "value": val,
                            "reason": "External resource leak in HTML tag",
                        })

            # Check style attributes and <style> tags.
            # CSS viết trong trang: tài nguyên ngoài nằm giữa chuỗi (`background: url(https://…)`, `@import '//…'`)
            # nên phải dùng mẫu CSS; biểu thức neo đầu chuỗi EXTERNAL_URL_REGEX không bao giờ khớp (lỗi S3, 12/11/2026).
            for el in doc.soup.find_all(attrs={"style": True}):
                style_val = el["style"]
                if self._css_tai_tu_mang(style_val):
                    violations.append({
                        "file": doc.rel_path,
                        "tag": el.name,
                        "attribute": "style",
                        "value": style_val,
                        "reason": "External url() in style attribute",
                    })

            for st in doc.soup.find_all("style"):
                content = st.get_text()  # .string trả None khi khối có hơn một nút con
                if self._css_tai_tu_mang(content):
                    violations.append({
                        "file": doc.rel_path,
                        "tag": "style",
                        "attribute": "content",
                        "value": content[:100],
                        "reason": "External url() in <style> block",
                    })

        # 2. CSS and JS Files in site/
        for asset in list(self.site_dir.rglob("*.css")) + list(self.site_dir.rglob("*.js")):
            try:
                txt = asset.read_text(encoding="utf-8", errors="ignore")
                rel_a = asset.relative_to(self.site_dir).as_posix()
                if self.CSS_URL_PATTERN.search(txt):
                    violations.append({
                        "file": rel_a,
                        "tag": "asset_file",
                        "attribute": "url()",
                        "value": "external url()",
                        "reason": "External url() found in static CSS/JS asset",
                    })
                if self.CSS_IMPORT_PATTERN.search(txt):
                    violations.append({
                        "file": rel_a,
                        "tag": "asset_file",
                        "attribute": "@import",
                        "value": "external @import",
                        "reason": "External @import found in static CSS/JS asset",
                    })
            except Exception:
                pass

        for v in violations:
            self.errors.append(f"[{v['file']}] {v['reason']}: <{v['tag']} {v['attribute']}='{v['value']}'>")

        return {
            "status": "PASS" if len(violations) == 0 else "FAIL",
            "external_resources_count": len(violations),
            "violations": violations[:20],
        }

    def _check_relative_assets(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Verifies that all asset references in documentation pages are relative (file:// compatible)."""
        violations = []

        for path, doc in html_docs.items():
            if doc.name == "404.html":
                # 404 page generated by static generators typically uses root paths; skip 404
                continue

            for tag_name, attr in self.RESOURCE_TAG_ATTRS:
                for el in doc.soup.find_all(tag_name):
                    val = el.get(attr)
                    if not val:
                        continue
                    val = val.strip()
                    # A root-relative path starts with '/' but not '//' (protocol-relative)
                    if val.startswith("/") and not val.startswith("//"):
                        violations.append({
                            "file": doc.rel_path,
                            "tag": tag_name,
                            "attribute": attr,
                            "value": val,
                            "reason": "Root-relative asset path breaks file:// protocol navigation",
                        })

        for v in violations:
            self.errors.append(f"[{v['file']}] {v['reason']}: <{v['tag']} {v['attribute']}='{v['value']}'>")

        return {
            "status": "PASS" if len(violations) == 0 else "FAIL",
            "root_relative_assets_count": len(violations),
            "violations": violations[:20],
        }

    def _check_table_wrappers(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Verifies that all <table> elements in corpus docs are enclosed in <div class="table-wrap">."""
        total_tables = 0
        unwrapped_tables = []

        for path, doc in html_docs.items():
            if "luat-dau-tu" not in doc.rel_path:
                continue

            for idx, tbl in enumerate(doc.soup.find_all("table")):
                total_tables += 1
                parent = tbl.find_parent("div", class_="table-wrap")
                if not parent:
                    unwrapped_tables.append({
                        "file": doc.rel_path,
                        "table_index": idx,
                        "table_id": tbl.get("id", f"tbl_{idx}"),
                        "reason": "Missing <div class='table-wrap'> container",
                    })
                else:
                    style = parent.get("style", "").replace(" ", "").lower()
                    if "overflow-x:auto" not in style:
                        unwrapped_tables.append({
                            "file": doc.rel_path,
                            "table_index": idx,
                            "table_id": tbl.get("id", f"tbl_{idx}"),
                            "reason": "Wrapper missing 'overflow-x:auto' style",
                        })

        for u in unwrapped_tables:
            self.errors.append(f"[{u['file']}] Table {u['table_id']}: {u['reason']}")

        return {
            "status": "PASS" if len(unwrapped_tables) == 0 else "FAIL",
            "total_tables": total_tables,
            "unwrapped_tables_count": len(unwrapped_tables),
            "violations": unwrapped_tables[:20],
        }


# ==============================================================================
# 3. GATE 4 VALIDATION ENGINE
# ==============================================================================

class Gate4Verifier:
    """
    Validates Gate 4 Invariants:
      1. Portal Completeness: index.html + all 3 corpus documents present.
      2. Hyperlink Integrity: 0 broken same-page anchors or cross-page links.
      3. Strict Non-Link Restrictions: 0 <a> ancestors/descendants for cite-default and cite-ambiguous.
      4. Graph Round-Trip Symmetry: All 865 citation graph edges A -> B verify:
           (a) Anchor A exists in source HTML.
           (b) Node A contains forward link to anchor B.
           (c) Node B contains backlink pointing back to anchor A.
    """

    TRANG_CHU = "index.html"

    def __init__(
        self,
        site_dir: Path,
        graph_path: Path,
        quiet: bool = False,
        metadata_path: Optional[Path] = None,
    ):
        self.site_dir = site_dir.resolve()
        self.graph_path = graph_path.resolve()
        self.quiet = quiet
        # Trang bắt buộc lấy từ metadata.json — mọi văn bản của kho ngữ liệu, không ghi cứng (lỗi S3, 12/11/2026).
        self.metadata_path = (metadata_path or PROJECT_ROOT / "data" / "config" / "metadata.json").resolve()
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def required_files(self) -> List[str]:
        """Trang chủ và trang của từng văn bản trong metadata.json. Không đọc được hoặc rỗng → ValueError."""
        try:
            meta = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"không đọc được danh sách văn bản {self.metadata_path}: {exc}") from exc
        if not isinstance(meta, dict) or not meta:
            raise ValueError(f"danh sách văn bản {self.metadata_path} rỗng hoặc sai dạng")
        return [self.TRANG_CHU] + [f"luat-dau-tu/{doc_id}.html" for doc_id in sorted(meta)]

    def log(self, msg: str) -> None:
        if not self.quiet:
            print(msg)

    def verify(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        self.errors.clear()
        self.warnings.clear()

        self.log("\n" + "=" * 70)
        self.log("GATE 4 — END-TO-END HYPERLINK & GRAPH SYMMETRY VALIDATION")
        self.log("=" * 70)

        # 1. Completeness Check
        completeness_result = self._check_portal_completeness()

        # 2. Hyperlink Integrity Check
        link_integrity_result = self._check_hyperlink_integrity(html_docs)

        # 3. Non-Link Restrictions Check
        non_link_result = self._check_non_link_restrictions(html_docs)

        # 4. Graph Round-Trip Symmetry Check
        graph_symmetry_result = self._check_graph_roundtrip_symmetry(html_docs)

        overall_passed = len(self.errors) == 0

        total_checks = 4
        passed_checks = sum(
            1 for c in (completeness_result, link_integrity_result, non_link_result, graph_symmetry_result)
            if c.get("status") == "PASS"
        )

        edges_total = graph_symmetry_result.get("edges_evaluated", 0)
        # FIX: count every failing edge, not the 20-item sample kept in "mismatches"
        edges_failed = graph_symmetry_result.get("edges_failed", len(graph_symmetry_result.get("mismatches", [])))
        roundtrip_pct = 100.0 if edges_total == 0 else round((edges_total - edges_failed) / edges_total * 100.0, 2)

        report = {
            "gate": "GATE_4_E2E",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "passed": overall_passed,
            "summary": {
                "portal_completeness": completeness_result.get("status") == "PASS",
                "total_documents_present": completeness_result.get("present_count", 0),
                "total_links_checked": link_integrity_result.get("total_links", 0),
                "broken_links_count": link_integrity_result.get("broken_links_count", 0),
                "cite_default_count": non_link_result.get("cite_default_count", 0),
                "cite_ambiguous_count": non_link_result.get("cite_ambiguous_count", 0),
                "forbidden_a_violations_count": non_link_result.get("forbidden_a_violations_count", 0),
                "graph_edges_total": edges_total,
                "graph_roundtrip_passed": edges_total - edges_failed,
                "graph_roundtrip_failed": edges_failed,
                "graph_roundtrip_pass_rate_percent": roundtrip_pct,
                "total_checks_evaluated": total_checks,
                "total_checks_passed": passed_checks,
            },
            "checks": {
                "completeness": completeness_result,
                "hyperlink_integrity": link_integrity_result,
                "non_link_restrictions": non_link_result,
                "graph_roundtrip_symmetry": graph_symmetry_result,
            },
            "errors": list(self.errors),
        }

        self.log("-" * 70)
        self.log(f"Gate 4 Verdict: {'PASSED (Exit 0)' if overall_passed else 'FAILED (Exit 1)'}")
        self.log(f"  * Portal Completeness: {completeness_result.get('present_count', 0)}/{completeness_result.get('required_count', 0)} required files")
        self.log(f"  * Hyperlink Integrity: {link_integrity_result.get('total_links', 0)} links checked, {link_integrity_result.get('broken_links_count', 0)} broken")
        self.log(f"  * Strict Non-Link Violations: {non_link_result.get('forbidden_a_violations_count', 0)}")
        self.log(f"  * Graph Round-Trip Symmetry: {edges_total - edges_failed}/{edges_total} edges ({roundtrip_pct}%)")
        self.log("-" * 70)

        return report

    def _check_portal_completeness(self) -> Dict[str, Any]:
        """Verifies that index.html and the page of every corpus document (metadata.json) are present in site/."""
        missing = []
        present = []

        try:
            required = self.required_files()
        except ValueError as exc:
            self.errors.append(f"Portal completeness cannot be checked: {exc}")
            return {"status": "FAIL", "required_count": 0, "present_count": 0, "required_documents": [],
                    "missing_documents": [], "error": str(exc)}

        for req in required:
            target_path = (self.site_dir / req).resolve()
            if not target_path.exists() or not target_path.is_file():
                missing.append(req)
                self.errors.append(f"Required static portal file missing: {req} ({target_path})")
            else:
                present.append(req)

        passed = len(missing) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "required_count": len(required),
            "present_count": len(present),
            "required_documents": required,
            "missing_documents": missing,
        }

    def _check_hyperlink_integrity(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Resolves all relative same-page and cross-page links against target DOM ID sets."""
        broken_links: List[Dict[str, str]] = []
        total_links = 0
        internal_hash_links = 0
        cross_page_links = 0
        external_links = 0

        # Build fast lookup dictionary keyed by absolute resolved Path
        doc_map_by_path: Dict[Path, HTMLDocument] = {doc.path: doc for doc in html_docs.values()}

        for path, doc in html_docs.items():
            for a in doc.soup.find_all("a", href=True):
                total_links += 1
                href = a["href"].strip()

                if not href or href == "#":
                    continue
                if href.startswith(("javascript:", "mailto:")):
                    continue

                parsed = urlparse(href)
                if parsed.scheme in ("http", "https") or parsed.netloc:
                    external_links += 1
                    continue

                raw_path = unquote(parsed.path)
                fragment = unquote(parsed.fragment)

                if not raw_path:
                    # Same-page anchor
                    internal_hash_links += 1
                    if fragment and fragment not in doc.all_ids:
                        broken = {
                            "source_file": doc.rel_path,
                            "href": href,
                            "target_anchor": fragment,
                            "reason": f"Same-page anchor '#{fragment}' not found in {doc.rel_path}",
                        }
                        broken_links.append(broken)
                        self.errors.append(f"[{doc.rel_path}] Broken same-page anchor: '{href}'")
                else:
                    # Cross-page link
                    cross_page_links += 1
                    if raw_path.startswith("/"):
                        target_file = (self.site_dir / raw_path.lstrip("/")).resolve()
                    else:
                        target_file = (path.parent / raw_path).resolve()

                    if target_file not in doc_map_by_path:
                        if not target_file.exists() or not target_file.is_file():
                            broken = {
                                "source_file": doc.rel_path,
                                "href": href,
                                "target_file": str(target_file),
                                "reason": "Target file does not exist",
                            }
                            broken_links.append(broken)
                            self.errors.append(f"[{doc.rel_path}] Broken cross-page file: '{href}' -> {target_file.name}")
                            continue

                    target_doc = doc_map_by_path.get(target_file)
                    if target_doc and fragment:
                        if fragment not in target_doc.all_ids:
                            broken = {
                                "source_file": doc.rel_path,
                                "href": href,
                                "target_file": target_doc.rel_path,
                                "target_anchor": fragment,
                                "reason": f"Anchor '#{fragment}' missing in target {target_doc.rel_path}",
                            }
                            broken_links.append(broken)
                            self.errors.append(f"[{doc.rel_path}] Broken cross-page anchor: '{href}' missing in {target_doc.name}")

        passed = len(broken_links) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "total_links": total_links,
            "internal_hash_links": internal_hash_links,
            "cross_page_links": cross_page_links,
            "external_links": external_links,
            "broken_links_count": len(broken_links),
            "broken_links": broken_links[:20],
        }

    def _check_non_link_restrictions(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """Asserts zero <a> tags on cite-default, cite-ambiguous, and cite-external elements."""
        violations: List[Dict[str, str]] = []
        cite_default_count = 0
        cite_ambiguous_count = 0
        cite_external_count = 0

        for path, doc in html_docs.items():
            # 1. cite-default (SAME_DOC_DEFAULT candidate mentions)
            for el in doc.soup.find_all(class_="cite-default"):
                cite_default_count += 1
                if el.name == "a":
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-default",
                        "tag": el.name,
                        "reason": "Element itself is an <a> tag",
                        "html": str(el)[:120],
                    })
                if el.find_parent("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-default",
                        "tag": el.name,
                        "reason": "Element is enclosed in an <a> tag ancestor",
                        "html": str(el)[:120],
                    })
                if el.find("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-default",
                        "tag": el.name,
                        "reason": "Element contains a descendant <a> tag",
                        "html": str(el)[:120],
                    })
                if "[~]" not in el.get_text():
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-default",
                        "tag": el.name,
                        "reason": "Missing required candidate marker '[~]'",
                        "html": str(el)[:120],
                    })

            # 2. cite-ambiguous (AMBIGUOUS mentions)
            for el in doc.soup.find_all(class_="cite-ambiguous"):
                cite_ambiguous_count += 1
                if el.name == "a":
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-ambiguous",
                        "tag": el.name,
                        "reason": "Element itself is an <a> tag",
                        "html": str(el)[:120],
                    })
                if el.find_parent("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-ambiguous",
                        "tag": el.name,
                        "reason": "Element is enclosed in an <a> tag ancestor",
                        "html": str(el)[:120],
                    })
                if el.find("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-ambiguous",
                        "tag": el.name,
                        "reason": "Element contains a descendant <a> tag",
                        "html": str(el)[:120],
                    })

            # 3. cite-external (UNRESOLVED mentions)
            for el in doc.soup.find_all(class_="cite-external"):
                cite_external_count += 1
                if el.name == "a":
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-external",
                        "tag": el.name,
                        "reason": "Element itself is an <a> tag",
                        "html": str(el)[:120],
                    })
                if el.find_parent("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-external",
                        "tag": el.name,
                        "reason": "Element is enclosed in an <a> tag ancestor",
                        "html": str(el)[:120],
                    })
                if el.find("a"):
                    violations.append({
                        "file": doc.rel_path,
                        "class": "cite-external",
                        "tag": el.name,
                        "reason": "Element contains a descendant <a> tag",
                        "html": str(el)[:120],
                    })

        for v in violations:
            self.errors.append(f"[{v['file']}] Violation on .{v['class']}: {v['reason']}")

        passed = len(violations) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "cite_default_count": cite_default_count,
            "cite_ambiguous_count": cite_ambiguous_count,
            "cite_external_count": cite_external_count,
            "forbidden_a_violations_count": len(violations),
            "violations": violations[:20],
        }

    _DOC_PREFIX_RE = re.compile(r"^[A-Z]+\d+-\d{4}-")

    @classmethod
    def _other_node_ids(cls, tag: Any, own_anchor: str) -> List[str]:
        """Canonical anchors of OTHER nodes carried by `tag` or its descendants (any element type).

        GĐ1 fix (K1 finding B1): the walk used to stop only at <span id>, but clause/point anchors are
        rendered as <a id>, so the search ran on to the end of the article and could credit a link or
        backlink of a neighbouring node to the wrong node. Own table anchors (own-T1...) do not count.
        """
        found = []
        cands = [tag] + list(tag.find_all(id=True)) if getattr(tag, "find_all", None) else []
        for el in cands:
            i = el.get("id") if hasattr(el, "get") else None
            if not i or i == own_anchor or i.startswith(f"{own_anchor}-T"):
                continue
            if cls._DOC_PREFIX_RE.match(i):
                found.append(i)
        return found

    def _check_graph_roundtrip_symmetry(self, html_docs: Dict[Path, HTMLDocument]) -> Dict[str, Any]:
        """
        Validates graph round-trip symmetry for every edge A -> B:
          (a) Source anchor A exists in source HTML.
          (b) Source node A contains an <a href> pointing to target anchor B.
          (c) Target node B contains a <details class="backlinks"> pointing back to source anchor A.
        """
        if not self.graph_path.exists():
            err = f"Citation graph not found at {self.graph_path}"
            self.errors.append(err)
            return {"status": "FAIL", "error": err}

        try:
            graph_data = json.loads(self.graph_path.read_text(encoding="utf-8"))
        except Exception as e:
            err = f"Failed to parse citation graph {self.graph_path}: {e}"
            self.errors.append(err)
            return {"status": "FAIL", "error": err}

        edges = graph_data.get("edges", [])
        mismatches: List[Dict[str, str]] = []

        # Index HTML documents by document ID
        doc_by_id: Dict[str, HTMLDocument] = {}
        for path, doc in html_docs.items():
            if "luat-dau-tu" in doc.rel_path:
                doc_by_id[doc.path.stem] = doc

        for edge in edges:
            src_id = edge.get("source") or edge.get("from")
            tgt_id = edge.get("target") or edge.get("to")
            if not src_id or not tgt_id:
                continue

            src_doc_id = src_id.split("::")[0]
            tgt_doc_id = tgt_id.split("::")[0]

            src_doc = doc_by_id.get(src_doc_id)
            tgt_doc = doc_by_id.get(tgt_doc_id)

            if not src_doc:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Source document HTML not found: {src_doc_id}",
                })
                self.errors.append(f"Graph symmetry failed: Source HTML {src_doc_id} missing")
                continue

            if not tgt_doc:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Target document HTML not found: {tgt_doc_id}",
                })
                self.errors.append(f"Graph symmetry failed: Target HTML {tgt_doc_id} missing")
                continue

            src_anchor = ids.to_anchor(src_id)
            tgt_anchor = ids.to_anchor(tgt_id)

            # (a) Source anchor exists
            el_src = src_doc.id_to_element.get(src_anchor)
            if not el_src:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Source anchor '#{src_anchor}' missing in {src_doc.name}",
                })
                self.errors.append(f"Source anchor '#{src_anchor}' missing in {src_doc.name}")
                continue

            # (b) Forward link from source node A to target anchor B
            start_tag = (
                el_src
                if el_src.name in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div")
                else el_src.find_parent(["p", "h1", "h2", "h3", "h4", "h5", "h6", "div", "table"])
                or el_src
            )

            found_fwd = False
            for a in start_tag.find_all("a", href=True):
                if a["href"].endswith(f"#{tgt_anchor}"):
                    found_fwd = True
                    break

            if not found_fwd:
                # Traverse sibling tags within this node's boundary
                curr = start_tag.next_sibling
                while curr:
                    if getattr(curr, "name", None):
                        # Stop if next heading is reached
                        if curr.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                            break
                        # Stop if another node's anchor is encountered (excluding internal table blocks)
                        if self._other_node_ids(curr, src_anchor):
                            break

                        for a in curr.find_all("a", href=True):
                            if a["href"].endswith(f"#{tgt_anchor}"):
                                found_fwd = True
                                break
                        if found_fwd:
                            break
                    curr = curr.next_sibling

            if not found_fwd:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Forward link to '#{tgt_anchor}' not found in node '{src_id}'",
                })
                self.errors.append(f"Forward link missing: node '{src_id}' -> target '#{tgt_anchor}'")

            # (c) Backlink from target node B to source anchor A
            el_tgt = tgt_doc.id_to_element.get(tgt_anchor)
            if not el_tgt:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Target anchor '#{tgt_anchor}' missing in {tgt_doc.name}",
                })
                self.errors.append(f"Target anchor '#{tgt_anchor}' missing in {tgt_doc.name}")
                continue

            tgt_start = (
                el_tgt
                if el_tgt.name in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div")
                else el_tgt.find_parent(["p", "h1", "h2", "h3", "h4", "h5", "h6", "div", "table"])
                or el_tgt
            )

            found_bl = False
            for det in tgt_start.find_all("details", class_="backlinks"):
                for a in det.find_all("a", href=True):
                    if a["href"].endswith(f"#{src_anchor}"):
                        found_bl = True
                        break
                if found_bl:
                    break

            if not found_bl:
                curr = tgt_start.next_sibling
                while curr:
                    if getattr(curr, "name", None):
                        if curr.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                            break
                        # Boundary first: never credit a backlink that sits in another node
                        if self._other_node_ids(curr, tgt_anchor):
                            break
                        if curr.name == "details" and "backlinks" in curr.get("class", []):
                            for a in curr.find_all("a", href=True):
                                if a["href"].endswith(f"#{src_anchor}"):
                                    found_bl = True
                                    break
                            if found_bl:
                                break
                        for det in curr.find_all("details", class_="backlinks"):
                            for a in det.find_all("a", href=True):
                                if a["href"].endswith(f"#{src_anchor}"):
                                    found_bl = True
                                    break
                            if found_bl:
                                break
                        if found_bl:
                            break
                    curr = curr.next_sibling

            if not found_bl:
                mismatches.append({
                    "source": src_id,
                    "target": tgt_id,
                    "reason": f"Backlink to '#{src_anchor}' not found in target node '{tgt_id}'",
                })
                self.errors.append(f"Backlink missing: target '{tgt_id}' lacking backlink to '#{src_anchor}'")

        passed = len(mismatches) == 0
        return {
            "status": "PASS" if passed else "FAIL",
            "edges_evaluated": len(edges),
            "source_anchors_missing": sum(1 for m in mismatches if "Source anchor" in m["reason"]),
            "forward_links_missing": sum(1 for m in mismatches if "Forward link" in m["reason"]),
            "backlinks_missing": sum(1 for m in mismatches if "Backlink" in m["reason"]),
            "edges_failed": len({(m["source"], m["target"]) for m in mismatches}),
            "mismatches": mismatches[:20],
        }


# ==============================================================================
# 4. ADVERSARIAL SENSITIVITY TEST SUITE (MUTATION VALIDATION)
# ==============================================================================

def run_adversarial_self_test() -> bool:
    """
    Validates that the verification engines fail as expected when deliberate defects are introduced.
    Tests 6 mutation vectors:
      1. Broken same-page anchor
      2. Illegal <a> ancestor on cite-default
      3. Illegal <a> descendant in cite-ambiguous
      4. External resource leak (Google Fonts)
      5. Root-relative asset path violating file:// protocol
      6. Missing backlink detail
    """
    import tempfile
    import shutil

    print("\n--- Running Verifier Mutation Sensitivity Self-Test (6 Vectors) ---")
    mutations_caught = 0
    total_mutations = 6

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_site = Path(tmpdir).resolve()

        # Vector 1: Broken same-page anchor
        f1 = tmp_site / "index.html"
        f1.write_text('<html><body><a href="#broken_anchor">Link</a></body></html>', encoding="utf-8")
        g4 = Gate4Verifier(site_dir=tmp_site, graph_path=tmp_site / "dummy.json", quiet=True)
        doc1 = HTMLDocument(f1, tmp_site)
        res1 = g4._check_hyperlink_integrity({f1: doc1})
        if res1["status"] == "FAIL" and any("broken_anchor" in str(b) for b in res1["broken_links"]):
            print("  [PASS] Mutation 1 Caught: Broken anchor correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 1 Missed: Broken anchor was not caught!")

        # Vector 2: Illegal <a> ancestor on cite-default
        f2 = tmp_site / "page2.html"
        f2.write_text('<html><body><a href="page2.html"><sup class="cite-default">[~]</sup></a></body></html>', encoding="utf-8")
        doc2 = HTMLDocument(f2, tmp_site)
        res2 = g4._check_non_link_restrictions({f2: doc2})
        if res2["status"] == "FAIL" and any(v["class"] == "cite-default" for v in res2["violations"]):
            print("  [PASS] Mutation 2 Caught: Illegal <a> ancestor on cite-default correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 2 Missed: Illegal <a> ancestor was not caught!")

        # Vector 3: Illegal <a> descendant in cite-ambiguous
        f3 = tmp_site / "page3.html"
        f3.write_text('<html><body><span class="cite-ambiguous"><a href="page3.html">link</a></span></body></html>', encoding="utf-8")
        doc3 = HTMLDocument(f3, tmp_site)
        res3 = g4._check_non_link_restrictions({f3: doc3})
        if res3["status"] == "FAIL" and any(v["class"] == "cite-ambiguous" for v in res3["violations"]):
            print("  [PASS] Mutation 3 Caught: Illegal <a> descendant in cite-ambiguous correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 3 Missed: Illegal <a> descendant was not caught!")

        # Vector 4: External resource leak
        f4 = tmp_site / "page4.html"
        f4.write_text('<html><head><link href="https://fonts.googleapis.com/css" rel="stylesheet"></head></html>', encoding="utf-8")
        doc4 = HTMLDocument(f4, tmp_site)
        g2 = Gate2Verifier(site_dir=tmp_site, docs_dir=tmp_site, quiet=True)
        res4 = g2._check_offline_autonomy({f4: doc4})
        if res4["status"] == "FAIL" and res4["external_resources_count"] > 0:
            print("  [PASS] Mutation 4 Caught: External CDN font resource leak correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 4 Missed: External resource leak was not caught!")

        # Vector 5: Root-relative asset path
        f5 = tmp_site / "doc.html"
        f5.write_text('<html><head><link href="/assets/style.css" rel="stylesheet"></head></html>', encoding="utf-8")
        doc5 = HTMLDocument(f5, tmp_site)
        res5 = g2._check_relative_assets({f5: doc5})
        if res5["status"] == "FAIL" and res5["root_relative_assets_count"] > 0:
            print("  [PASS] Mutation 5 Caught: Root-relative asset path correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 5 Missed: Root-relative asset path was not caught!")

        # Vector 6: Missing backlink detail in roundtrip
        src_html = tmp_site / "luat-dau-tu" / "DOC1.html"
        tgt_html = tmp_site / "luat-dau-tu" / "DOC2.html"
        src_html.parent.mkdir(parents=True, exist_ok=True)
        src_html.write_text(
            '<html><body><p><span id="DOC1-D1"></span><a href="DOC2.html#DOC2-D2">Link</a></p></body></html>',
            encoding="utf-8",
        )
        # Target node has NO backlinks details
        tgt_html.write_text('<html><body><p><span id="DOC2-D2"></span>Content</p></body></html>', encoding="utf-8")
        graph_file = tmp_site / "graph.json"
        graph_file.write_text(json.dumps({
            "edges": [{"source": "DOC1::D1", "target": "DOC2::D2"}]
        }), encoding="utf-8")

        d_src = HTMLDocument(src_html, tmp_site)
        d_tgt = HTMLDocument(tgt_html, tmp_site)
        g4_test = Gate4Verifier(site_dir=tmp_site, graph_path=graph_file, quiet=True)
        res6 = g4_test._check_graph_roundtrip_symmetry({src_html: d_src, tgt_html: d_tgt})
        if res6["status"] == "FAIL" and res6["backlinks_missing"] > 0:
            print("  [PASS] Mutation 6 Caught: Missing backlink in graph round-trip correctly detected.")
            mutations_caught += 1
        else:
            print("  [FAIL] Mutation 6 Missed: Missing backlink was not caught!")

    print(f"--- Mutation Sensitivity Result: {mutations_caught}/{total_mutations} caught ---\n")
    return mutations_caught == total_mutations


# ==============================================================================
# 5. CLI ORCHESTRATION & MAIN ENTRYPOINT
# ==============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Official HTML Integrity & Citation Graph Verifier (Gate 2 & Gate 4)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    gate_group = parser.add_argument_group("Verification Mode")
    gate_group.add_argument("--all", action="store_true", default=False, help="Run both Gate 2 and Gate 4 verifications (default)")
    gate_group.add_argument("--gate2", action="store_true", default=False, help="Run Gate 2 validation only")
    gate_group.add_argument("--gate4", action="store_true", default=False, help="Run Gate 4 validation only")
    gate_group.add_argument("--self-test", action="store_true", default=False, help="Run adversarial mutation sensitivity self-test")

    path_group = parser.add_argument_group("Path Configuration")
    path_group.add_argument("--site-dir", type=Path, default=PROJECT_ROOT / "site", help="Path to compiled static HTML site")
    path_group.add_argument("--reports-dir", type=Path, default=PROJECT_ROOT / "data" / "reports", help="Directory to save gate reports")
    path_group.add_argument("--data-dir", type=Path, default=PROJECT_ROOT / "data", help="Directory containing canonical data")

    parser.add_argument("--quiet", action="store_true", default=False, help="Quiet output mode (suppress verbose logs)")

    args = parser.parse_args()

    # Self-test execution
    if args.self_test:
        success = run_adversarial_self_test()
        sys.exit(0 if success else 1)

    # Determine gate execution flags
    run_all = args.all or (not args.gate2 and not args.gate4)
    run_gate2 = run_all or args.gate2
    run_gate4 = run_all or args.gate4

    site_dir = args.site_dir.resolve()
    reports_dir = args.reports_dir.resolve()
    data_dir = args.data_dir.resolve()
    docs_dir = data_dir / "documents"
    graph_path = data_dir / "citations" / "citation_graph.json"

    if not site_dir.exists():
        print(f"[FATAL] Compiled site directory not found: {site_dir}", file=sys.stderr)
        sys.exit(1)

    # Pre-parse all HTML files once
    t0 = time.time()
    html_files = sorted(site_dir.rglob("*.html"))
    if not html_files:
        print(f"[FATAL] No HTML files found in site directory: {site_dir}", file=sys.stderr)
        sys.exit(1)

    if not args.quiet:
        print(f"Loading and indexing {len(html_files)} HTML files in {site_dir}...")

    html_docs: Dict[Path, HTMLDocument] = {}
    for hf in html_files:
        html_docs[hf.resolve()] = HTMLDocument(hf, site_dir)

    t_indexed = time.time()
    if not args.quiet:
        print(f"Indexed {len(html_docs)} HTML documents in {t_indexed - t0:.2f}s")

    reports_dir.mkdir(parents=True, exist_ok=True)
    all_passed = True

    # 1. Execute Gate 2
    if run_gate2:
        g2_verifier = Gate2Verifier(site_dir=site_dir, docs_dir=docs_dir, quiet=args.quiet)
        g2_report = g2_verifier.verify(html_docs)
        g2_report_file = reports_dir / "gate2_report.json"
        with open(g2_report_file, "w", encoding="utf-8") as f:
            json.dump(g2_report, f, ensure_ascii=False, indent=2)
        if not args.quiet:
            print(f"Gate 2 Report written to: {g2_report_file}")
        if not g2_report["passed"]:
            all_passed = False

    # 2. Execute Gate 4
    if run_gate4:
        g4_verifier = Gate4Verifier(site_dir=site_dir, graph_path=graph_path, quiet=args.quiet,
                                    metadata_path=data_dir / "config" / "metadata.json")
        g4_report = g4_verifier.verify(html_docs)
        g4_report_file = reports_dir / "gate4_report.json"
        with open(g4_report_file, "w", encoding="utf-8") as f:
            json.dump(g4_report, f, ensure_ascii=False, indent=2)
        if not args.quiet:
            print(f"Gate 4 Report written to: {g4_report_file}")
        if not g4_report["passed"]:
            all_passed = False

    t_end = time.time()
    if not args.quiet:
        print(f"\nTotal verification elapsed time: {t_end - t0:.2f}s")
        print(f"Overall HTML Integrity Verdict: {'PASSED (Exit 0)' if all_passed else 'FAILED (Exit 1)'}\n")

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
