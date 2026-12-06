"""scripts/validate_structure.py
Gate 1 Validator: Independent structural and content validation of Canonical JSON.
Enforces Gate 1 Invariants per Implementation Plan v2.1 §14 & PROJECT.md.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.docx_text as docx_text
import scripts.ids as ids
import scripts.thu_vien as thu_vien

# ==============================================================================
# 1. HELPER UTILITIES
# ==============================================================================

ROMAN_MAP = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s: str) -> int:
    """Converts a Roman numeral string to an integer."""
    clean = str(s).strip().upper()
    total = 0
    prev = 0
    for char in reversed(clean):
        val = ROMAN_MAP.get(char, 0)
        if val >= prev:
            total += val
            prev = val
        else:
            total -= val
    return total


def extract_canonical_texts(doc_json: dict[str, Any]) -> list[str]:
    """Extracts all text blocks in DFS order from Canonical JSON, including table cells."""
    texts: list[str] = []
    nodes = doc_json.get("nodes") or doc_json.get("body") or []

    def visit_block(b: dict[str, Any]) -> None:
        kind = b.get("kind")
        if kind == "para":
            raw_t = b.get("text", "")
            t = docx_text.norm_text(raw_t)
            if t:
                texts.append(t)
        elif kind == "table":
            for row in b.get("rows", []):
                for cell in row.get("cells", []):
                    for cell_block in cell.get("blocks", []):
                        visit_block(cell_block)

    def visit_node(n: dict[str, Any]) -> None:
        for b in n.get("blocks", []):
            visit_block(b)
        if n.get("type") == "TABLE":
            for row in n.get("rows", []):
                for cell in row.get("cells", []):
                    for cell_block in cell.get("blocks", []):
                        visit_block(cell_block)
        for child in n.get("children", []):
            visit_node(child)

    for node in nodes:
        visit_node(node)

    return texts


def collect_all_nodes(doc_json: dict[str, Any]) -> list[dict[str, Any]]:
    """Recursively collects all nodes in the document tree in DFS order."""
    out: list[dict[str, Any]] = []
    nodes = doc_json.get("nodes") or doc_json.get("body") or []

    def _rec(n: dict[str, Any]) -> None:
        out.append(n)
        for child in n.get("children", []):
            _rec(child)

    for n in nodes:
        _rec(n)
    return out


def count_tables_recursive(doc_json: dict[str, Any]) -> int:
    """Counts total table blocks recursively across the document tree."""
    count = 0
    nodes = doc_json.get("nodes") or doc_json.get("body") or []

    def count_in_block(b: dict[str, Any]) -> None:
        nonlocal count
        if b.get("kind") == "table":
            count += 1
            for row in b.get("rows", []):
                for cell in row.get("cells", []):
                    for cell_block in cell.get("blocks", []):
                        count_in_block(cell_block)

    def count_in_node(n: dict[str, Any]) -> None:
        nonlocal count
        if n.get("type") == "TABLE":
            count += 1
        for b in n.get("blocks", []):
            count_in_block(b)
        for child in n.get("children", []):
            count_in_node(child)

    for n in nodes:
        count_in_node(n)
    return count


# ==============================================================================
# 2. STRUCTURE VALIDATOR (GATE 1 CORE)
# ==============================================================================

class StructureValidator:
    """Validates a single document's Canonical JSON against Gate 1 invariants."""

    def __init__(
        self,
        doc_id: str,
        meta_entry: dict[str, Any],
        docx_path: Path,
        json_path: Path,
        draft: bool = False,
        cac_tep: list[tuple[Path, str]] | None = None,
    ):
        self.doc_id = doc_id
        self.meta = meta_entry
        self.docx_path = docx_path
        self.cac_tep = cac_tep if cac_tep is not None else [(docx_path, meta_entry.get("sha256", ""))]
        self.json_path = json_path
        self.draft = draft

    def validate(self) -> dict[str, Any]:
        """Runs all Gate 1 validation criteria for the document."""
        checks: dict[str, Any] = {}
        all_passed = True

        # Check 0: Human Verification
        c0 = self._check_human_verification()
        checks["human_verification"] = c0
        if c0["status"] == "FAIL":
            all_passed = False

        # Check 1: SHA-256 & Source Integrity
        c1 = self._check_sha256_integrity()
        checks["sha256_integrity"] = c1
        if c1["status"] == "FAIL":
            all_passed = False

        # Read Canonical JSON
        if not self.json_path.exists():
            checks["file_existence"] = {
                "status": "FAIL",
                "message": f"Canonical JSON file does not exist: {self.json_path}",
            }
            return {"doc_id": self.doc_id, "passed": False, "checks": checks}

        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                doc_json = json.load(f)
        except Exception as e:
            checks["json_parse"] = {"status": "FAIL", "message": f"Failed to parse JSON: {e}"}
            return {"doc_id": self.doc_id, "passed": False, "checks": checks}

        # Extract raw paragraphs from source DOCX via docx_text
        try:
            raw_texts, warnings = docx_text.raw_paragraphs_nhieu([t for t, _ in self.cac_tep])
        except Exception as e:
            checks["docx_extraction"] = {"status": "FAIL", "message": f"Failed to read DOCX: {e}"}
            return {"doc_id": self.doc_id, "passed": False, "checks": checks}

        # Check 9: XML Warnings
        c9 = self._check_xml_warnings(warnings)
        checks["xml_warnings"] = c9
        if c9["status"] == "FAIL":
            all_passed = False

        # Check 5: Text Invariant (0-diff)
        c5 = self._check_text_invariant(doc_json, raw_texts)
        checks["text_invariant"] = c5
        if c5["status"] == "FAIL":
            all_passed = False

        # Check 2: Structural Counts
        c2 = self._check_structural_counts(doc_json, warnings)
        checks["structural_counts"] = c2
        if c2["status"] == "FAIL":
            all_passed = False

        # Check 3: Structural Continuity
        c3 = self._check_structural_continuity(doc_json)
        checks["structural_continuity"] = c3
        if c3["status"] == "FAIL":
            all_passed = False

        # Check 4: Unclassified Nodes
        c4 = self._check_unclassified_nodes(doc_json)
        checks["unclassified_nodes"] = c4
        if c4["status"] == "FAIL":
            all_passed = False

        # Check 6: Table Matrix Integrity
        c6 = self._check_table_matrix(doc_json)
        checks["table_matrix_integrity"] = c6
        if c6["status"] == "FAIL":
            all_passed = False

        # Check 7: Canonical ID Uniqueness
        c7 = self._check_id_uniqueness(doc_json)
        checks["id_uniqueness"] = c7
        if c7["status"] == "FAIL":
            all_passed = False

        return {"doc_id": self.doc_id, "passed": all_passed, "checks": checks}

    # --------------------------------------------------------------------------
    # INDIVIDUAL CHECKS
    # --------------------------------------------------------------------------

    def _check_human_verification(self) -> dict[str, Any]:
        verified = self.meta.get("counts_verified_by_human", False)
        if not verified and not self.draft:
            return {
                "status": "FAIL",
                "verified": False,
                "message": "counts_verified_by_human is False. Gate 1 requires human verification or --draft mode.",
            }
        return {
            "status": "PASS" if verified else "WARN",
            "verified": verified,
            "draft_mode": self.draft,
        }

    def _check_sha256_integrity(self) -> dict[str, Any]:
        for tep, expected_sha in self.cac_tep:
            if not tep.exists():
                return {"status": "FAIL", "message": f"Source DOCX does not exist: {tep}"}
            h = hashlib.sha256()
            with open(tep, "rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            actual_sha = h.hexdigest()
            if actual_sha.lower() != expected_sha.lower():
                return {
                    "status": "FAIL",
                    "expected": expected_sha,
                    "actual": actual_sha,
                    "message": f"SHA-256 mismatch for {tep.name}",
                }
        return {"status": "PASS", "expected": expected_sha, "actual": actual_sha}

    def _check_xml_warnings(self, warnings: dict[str, Any]) -> dict[str, Any]:
        # Khung chữ, Fallback rỗng (đường kẻ trang trí) không giấu chữ: chỉ chặn khi có chữ bên trong.
        tb = warnings.get("textbox_co_chu", warnings.get("textbox", 0))
        del_r = warnings.get("deleted_runs", 0)
        fb = warnings.get("fallback_co_chu", warnings.get("fallback", 0))
        # Khung chữ có chữ chỉ qua khi văn bản khai đúng nguyên văn từng khung, đúng thứ tự (cau_truc_van_ban.json,
        # khung_chu_da_kiem.chu — người đã đối chiếu với bản gốc; N2, NĐ 151/2025). Thiếu, thừa, sai chữ → vẫn chặn.
        khai = (self.meta.get("khung_chu_da_kiem") or {}).get("chu")
        khung_da_kiem = bool(khai) and tb > 0 and khai == warnings.get("khung_chu") and len(khai) == tb
        if (tb > 0 and not khung_da_kiem) or del_r > 0 or fb > 0 or (khai and not khung_da_kiem):
            return {
                "status": "FAIL",
                "textbox": tb,
                "deleted_runs": del_r,
                "fallback": fb,
                "khung_chu": warnings.get("khung_chu", []),
                "khung_chu_da_kiem": khai or [],
                "message": "Critical XML warnings present: textbox/deleted_runs/fallback > 0"
                           + (" (khung_chu_da_kiem không khớp chữ khung trong tệp)" if khai else ""),
            }
        return {
            "status": "PASS",
            "textbox": tb,
            "khung_chu_da_kiem": len(khai) if khung_da_kiem else 0,
            "deleted_runs": del_r,
            "fallback": fb,
            "drawings": warnings.get("drawings", 0),
            "footnotes_ref": warnings.get("footnotes_ref", 0),
        }

    def _check_text_invariant(self, doc_json: dict[str, Any], raw_texts: list[str]) -> dict[str, Any]:
        canon_texts = extract_canonical_texts(doc_json)
        if canon_texts == raw_texts:
            return {
                "status": "PASS",
                "raw_paragraphs_count": len(raw_texts),
                "canonical_paragraphs_count": len(canon_texts),
                "diff_lines_count": 0,
                "diff_sample": [],
            }
        diff = docx_text.diff_sequences(canon_texts, raw_texts, limit=20)
        return {
            "status": "FAIL",
            "raw_paragraphs_count": len(raw_texts),
            "canonical_paragraphs_count": len(canon_texts),
            "diff_lines_count": len(diff),
            "diff_sample": diff,
            "message": f"Text sequence differs from DOCX! {len(diff)} diff lines detected.",
        }

    def _check_structural_counts(self, doc_json: dict[str, Any], warnings: dict[str, Any]) -> dict[str, Any]:
        expected = self.meta.get("expected_counts", {})
        all_nodes = collect_all_nodes(doc_json)

        actual_counts = {
            "chapters": len([n for n in all_nodes if n.get("type") == "CHAPTER"]),
            "sections": len([n for n in all_nodes if n.get("type") == "SECTION"]),
            "articles": len([n for n in all_nodes if n.get("type") == "ARTICLE"]),
            "clauses": len([n for n in all_nodes if n.get("type") == "CLAUSE"]),
            "points": len([n for n in all_nodes if n.get("type") == "POINT"]),
            "appendices": len([n for n in all_nodes if n.get("type") == "APPENDIX"]),
            "forms": len([n for n in all_nodes if n.get("type") == "FORM"]),
            "doan": len([n for n in all_nodes if n.get("type") == "DOAN"]),
            "tables_total": count_tables_recursive(doc_json),
        }

        mismatches: list[str] = []
        for key, exp_val in expected.items():
            if key not in actual_counts:
                continue
            act_val = actual_counts[key]

            # Một con số cho mỗi loại nút: expected_counts đếm theo cấu trúc (số nút trong cây). Không có ngoại lệ
            # theo mã văn bản (lỗi S5, rà soát 12/11/2026: trước đây chấp nhận cả số đếm theo số lần nhắc).
            if act_val != exp_val:
                mismatches.append(f"{key}: expected {exp_val}, got {act_val}")

        # Số đếm theo số lần nhắc (bản kiểm đếm cũ) khai riêng: phải bằng số nút + số nằm ngoài cấu trúc.
        nhac = self.meta.get("dem_theo_so_lan_nhac") or {}
        for key, d in nhac.items():
            if key not in actual_counts or key not in expected or not isinstance(d, dict):
                mismatches.append(f"dem_theo_so_lan_nhac.{key}: không ứng với loại nút nào trong expected_counts")
                continue
            so, ngoai = d.get("so"), d.get("ngoai_cau_truc")
            if not isinstance(so, int) or not isinstance(ngoai, int) or ngoai < 0 or so != actual_counts[key] + ngoai:
                mismatches.append(f"dem_theo_so_lan_nhac.{key}: khai {so} = số nút + {ngoai} ngoài cấu trúc, "
                                  f"cây có {actual_counts[key]} nút")

        exp_tbl = warnings.get("tables_total", 0)
        if actual_counts["tables_total"] != exp_tbl:
            mismatches.append(f"tables_total vs docx_text: expected {exp_tbl}, got {actual_counts['tables_total']}")

        if mismatches:
            return {
                "status": "FAIL",
                "expected": expected,
                "actual": actual_counts,
                "mismatches": mismatches,
                "message": f"Structural count mismatches: {', '.join(mismatches)}",
            }
        return {"status": "PASS", "expected": expected, "actual": actual_counts, "mismatches": []}

    def _check_structural_continuity(self, doc_json: dict[str, Any]) -> dict[str, Any]:
        all_nodes = collect_all_nodes(doc_json)
        violations: list[str] = []

        # 1. Chapters (Roman numerals I, II, III...)
        ch_nodes = [n for n in all_nodes if n.get("type") == "CHAPTER"]
        for idx, ch in enumerate(ch_nodes):
            exp_val = idx + 1
            num_str = str(ch.get("number", "")).strip()
            val = roman_to_int(num_str)
            if val != exp_val:
                violations.append(f"Chapter out of sequence: got {num_str} ({val}), expected {exp_val}")

        # 2. Articles (Continuous 1..N across document)
        art_nodes = [n for n in all_nodes if n.get("type") == "ARTICLE"]
        for idx, art in enumerate(art_nodes):
            exp_val = idx + 1
            num_str = str(art.get("number", "")).strip()
            m = re.match(r"^(\d+)", num_str)
            if not m:
                violations.append(f"Article invalid number format: {num_str}")
                continue
            val = int(m.group(1))
            if val != exp_val:
                violations.append(f"Article out of sequence: got Điều {num_str}, expected Điều {exp_val}")

        # Đoạn (1..N, chế độ chỉ tách đoạn: không lẫn Điều, Chương)
        doan_nodes = [n for n in all_nodes if n.get("type") == "DOAN"]
        for idx, dn in enumerate(doan_nodes):
            if str(dn.get("number", "")).strip() != str(idx + 1):
                violations.append(f"Paragraph out of sequence: got {dn.get('number')}, expected {idx + 1}")
        if doan_nodes and (art_nodes or ch_nodes):
            violations.append("DOAN nodes mixed with ARTICLE/CHAPTER nodes")

        # 3. Clauses (1..n within each Article)
        bo_chu = self.meta.get("diem_bo_chu") or {}
        bo_chu_da_gap: set[tuple[str, str]] = set()
        for art in art_nodes:
            clauses = [c for c in art.get("children", []) if c.get("type") == "CLAUSE"]
            for c_idx, cl in enumerate(clauses):
                exp_c = c_idx + 1
                c_num_str = str(cl.get("number", "")).strip()
                if not c_num_str.isdigit() or int(c_num_str) != exp_c:
                    violations.append(f"In {art.get('id')}: Clause out of sequence: got {c_num_str}, expected {exp_c}")

                # 4. Points (Continuous 23-letter alphabet within each Clause)
                points = [p for p in cl.get("children", []) if p.get("type") == "POINT"]
                expected_p: str | None = None
                for p_node in points:
                    p_num = str(p_node.get("number", "")).strip().lower()
                    if expected_p is None:
                        if p_num != "a":
                            violations.append(f"In {cl.get('id')}: First point must be 'a', got {p_num!r}")
                    else:
                        # Văn bản gốc in thiếu một chữ điểm (NĐ 103/2024 Điều 39 khoản 3: d) rồi e)) — chỉ chấp nhận
                        # khi cau_truc_van_ban.json khai diem_bo_chu {"D<điều>::K<khoản>": ["<chữ bị bỏ>"]}; mã giữ chữ in.
                        khoa = f"D{art.get('number')}::K{c_num_str}"
                        if p_num != expected_p and expected_p in bo_chu.get(khoa, []):
                            bo_chu_da_gap.add((khoa, expected_p))
                            expected_p = ids.expected_next_point(expected_p)
                        if p_num != expected_p:
                            violations.append(
                                f"In {cl.get('id')}: Point out of sequence: got {p_num!r}, expected {expected_p!r}"
                            )
                    try:
                        expected_p = ids.expected_next_point(p_num)
                    except ValueError:
                        violations.append(f"In {cl.get('id')}: Invalid point letter {p_num!r}")
                        expected_p = None

        khai_bo_chu = {(k, c) for k, ds in bo_chu.items() for c in ds}
        if khai_bo_chu - bo_chu_da_gap:
            violations.append(f"diem_bo_chu khai chỗ không bỏ chữ: {sorted(khai_bo_chu - bo_chu_da_gap)}")

        if violations:
            return {
                "status": "FAIL",
                "violations_count": len(violations),
                "violations": violations[:20],
                "message": f"Detected {len(violations)} structural continuity violations",
            }
        return {"status": "PASS", "violations_count": 0, "violations": []}

    def _check_unclassified_nodes(self, doc_json: dict[str, Any]) -> dict[str, Any]:
        all_nodes = collect_all_nodes(doc_json)
        unclassified = [n for n in all_nodes if n.get("type") == "UNCLASSIFIED"]
        if unclassified:
            return {
                "status": "FAIL",
                "unclassified_count": len(unclassified),
                "nodes": [n.get("id", "unknown") for n in unclassified[:10]],
                "message": f"Forbidden UNCLASSIFIED nodes detected: {len(unclassified)}",
            }
        return {"status": "PASS", "unclassified_count": 0, "nodes": []}

    def _check_table_matrix(self, doc_json: dict[str, Any]) -> dict[str, Any]:
        nodes = doc_json.get("nodes") or doc_json.get("body") or []
        mismatches: list[str] = []
        tables_checked = 0

        def check_tbl(t_obj: dict[str, Any], table_id: str) -> None:
            nonlocal tables_checked
            tables_checked += 1
            grid_cols = t_obj.get("grid_cols")
            if not isinstance(grid_cols, int) or grid_cols <= 0:
                mismatches.append(f"Table {table_id} has invalid grid_cols: {grid_cols}")
                return
            for r_idx, row in enumerate(t_obj.get("rows", [])):
                row_colspan = sum(c.get("colspan", 1) for c in row.get("cells", []))
                if row_colspan != grid_cols:
                    mismatches.append(
                        f"Table {table_id} row {r_idx}: sum(colspan)={row_colspan} != grid_cols={grid_cols}"
                    )
                for cell in row.get("cells", []):
                    for cb in cell.get("blocks", []):
                        if cb.get("kind") == "table":
                            check_tbl(cb, cb.get("id", f"{table_id}::nested"))

        def visit(n: dict[str, Any]) -> None:
            if n.get("type") == "TABLE":
                check_tbl(n, n.get("id", "TABLE"))
            for b in n.get("blocks", []):
                if b.get("kind") == "table":
                    check_tbl(b, b.get("id", "table_block"))
            for child in n.get("children", []):
                visit(child)

        for n in nodes:
            visit(n)

        if mismatches:
            return {
                "status": "FAIL",
                "tables_checked": tables_checked,
                "grid_cols_mismatches": mismatches[:20],
                "message": f"Table matrix violations detected: {len(mismatches)}",
            }
        return {"status": "PASS", "tables_checked": tables_checked, "grid_cols_mismatches": []}

    def _check_id_uniqueness(self, doc_json: dict[str, Any]) -> dict[str, Any]:
        all_nodes = collect_all_nodes(doc_json)
        all_ids: list[str] = []
        all_anchors: list[str] = []
        anchor_mismatches: list[str] = []
        for n in all_nodes:
            cid = n.get("id") or n.get("canonical_id")
            anchor = n.get("anchor")
            if cid:
                all_ids.append(cid)
                expected_anchor = ids.to_anchor(cid)
                if anchor and anchor != expected_anchor:
                    anchor_mismatches.append(f"Node {cid} anchor mismatch: got '{anchor}', expected '{expected_anchor}'")
            if anchor:
                all_anchors.append(anchor)
            for b in n.get("blocks", []):
                if b.get("kind") == "table" and "id" in b:
                    all_ids.append(b["id"])
                    if "anchor" in b:
                        all_anchors.append(b["anchor"])

        dupe_anchors = [a for a, count in Counter(all_anchors).items() if count > 1]
        if dupe_anchors or anchor_mismatches:
            err_parts = []
            if dupe_anchors:
                err_parts.append(f"Duplicate anchors detected: {dupe_anchors[:10]}")
            if anchor_mismatches:
                err_parts.append(f"Anchor mismatches: {anchor_mismatches[:10]}")
            return {
                "status": "FAIL",
                "total_ids": len(all_ids),
                "total_anchors": len(all_anchors),
                "error": "; ".join(err_parts),
                "message": "Canonical ID duplication or anchor collision detected",
            }

        try:
            ids.assert_unique(all_ids)
            return {"status": "PASS", "total_ids": len(all_ids), "duplicate_ids": [], "anchor_collisions": []}
        except ValueError as e:
            return {
                "status": "FAIL",
                "total_ids": len(all_ids),
                "error": str(e),
                "message": "Canonical ID duplication or anchor collision detected",
            }


# ==============================================================================
# 3. CLI & MAIN RUNNER
# ==============================================================================

def run_validation(
    doc_id: str | None = None,
    validate_all: bool = False,
    draft: bool = False,
    report_path: Path | None = None,
    data_dir: Path | None = None,
    source_dir: Path | None = None,
    docs_dir: Path | None = None,
) -> int:
    """Executes Gate 1 validation across targeted documents."""
    base_data = data_dir or (PROJECT_ROOT / "data")
    base_source = source_dir  # None → tệp gốc đọc từ thư viện của kho (scripts/thu_vien.py)
    base_docs = docs_dir or (base_data / "documents")
    rep_file = report_path or (base_data / "reports" / "gate1_report.json")

    metadata_path = base_data / "config" / "metadata.json"
    if not metadata_path.exists():
        print(f"ERROR: Metadata configuration not found at {metadata_path}", file=sys.stderr)
        return 2

    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    target_docs: list[str] = []
    if validate_all:
        target_docs = list(metadata.keys())
    elif doc_id:
        if doc_id not in metadata:
            print(f"ERROR: Document '{doc_id}' not found in metadata.json", file=sys.stderr)
            return 2
        target_docs = [doc_id]
    else:
        print("ERROR: Specify either --doc-id <doc_id> or --all", file=sys.stderr)
        return 2

    overall_passed = True
    doc_results: dict[str, Any] = {}
    passed_docs_count = 0
    total_checks_evaluated = 0
    total_checks_passed = 0

    print("=" * 70)
    print("GATE 1: INGEST & CANONICAL STRUCTURE VALIDATOR")
    print(f"Target Documents: {', '.join(target_docs)}")
    print(f"Draft Mode: {draft}")
    print("=" * 70)

    for d_id in target_docs:
        meta_entry = metadata[d_id]
        try:
            cac_tep = thu_vien.tep_doc_theo_meta(d_id, meta_entry, base_source)
        except thu_vien.LoiThuVien as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        json_file = base_docs / f"{d_id}.json"

        validator = StructureValidator(
            doc_id=d_id,
            meta_entry=meta_entry,
            docx_path=cac_tep[0][0],
            json_path=json_file,
            draft=draft,
            cac_tep=cac_tep,
        )

        res = validator.validate()
        doc_results[d_id] = res

        for check_name, check_data in res["checks"].items():
            total_checks_evaluated += 1
            if check_data.get("status") in ("PASS", "WARN"):
                total_checks_passed += 1

        if res["passed"]:
            passed_docs_count += 1
            print(f"[PASS] {d_id:<12} (All Gate 1 invariants satisfied)")
        else:
            overall_passed = False
            print(f"[FAIL] {d_id:<12} (Gate 1 invariant violations detected)")
            for c_name, c_data in res["checks"].items():
                if c_data.get("status") == "FAIL":
                    msg = c_data.get("message") or c_data.get("error") or "Failed"
                    print(f"   -> {c_name}: {msg}")

    # Generate Gate 1 JSON Report
    rep_file.parent.mkdir(parents=True, exist_ok=True)
    report_data = {
        "gate": "GATE_1_INGEST",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "passed": overall_passed,
        "summary": {
            "total_documents": len(target_docs),
            "passed_documents": passed_docs_count,
            "failed_documents": len(target_docs) - passed_docs_count,
            "total_checks_evaluated": total_checks_evaluated,
            "total_checks_passed": total_checks_passed,
        },
        "documents": doc_results,
        "manual_checks": [],
    }

    with open(rep_file, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)

    print("=" * 70)
    print(f"Gate 1 Report saved to: {rep_file}")
    print(f"Overall Gate 1 Verdict: {'PASSED (Exit 0)' if overall_passed else 'FAILED (Exit 1)'}")
    print("=" * 70)

    return 0 if overall_passed else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Gate 1 Structure & Content Validator")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Validate all documents in corpus")
    group.add_argument("--doc-id", "--doc", dest="doc_id", type=str, help="Validate a single document ID")

    parser.add_argument("--draft", action="store_true", help="Allow unverified human counts (draft mode)")
    parser.add_argument("--output", "--report", dest="report", type=Path, default=None, help="Path to write gate1_report.json")
    parser.add_argument("--data-dir", type=Path, default=None, help="Path to data directory")
    parser.add_argument("--docs-dir", type=Path, default=None, help="Path to canonical documents directory")
    parser.add_argument("--source-dir", type=Path, default=None, help="Path to source directory")

    args = parser.parse_args()
    code = run_validation(
        doc_id=args.doc_id,
        validate_all=args.all,
        draft=args.draft,
        report_path=args.report,
        data_dir=args.data_dir,
        source_dir=args.source_dir,
        docs_dir=args.docs_dir,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
