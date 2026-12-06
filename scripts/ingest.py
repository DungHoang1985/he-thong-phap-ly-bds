"""scripts/ingest.py
WordprocessingML Ingest Engine for Legal Portal.
Traverses word/document.xml body elements (w:p and w:tbl) matching docx_text.py DFS order.
Generates Canonical JSON files conforming to Implementation Plan v2.1 §5.3 & PROJECT.md.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
import zipfile
from lxml import etree

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.docx_text as docx_text
import scripts.ids as ids
import scripts.thu_vien as thu_vien

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"
# Nhóm 2, 3 của thư viện và mọi Công văn không dựng Chương/Điều/Khoản: mỗi đoạn, mỗi bảng là một nút DOAN (ke-hoach-L6.md mục 4).
NHOM_CHI_TACH_DOAN = ("2-van-ban-ap-dung", "3-huong-dan-giai-dap")
# Văn bản đăng nhiều số Công báo: mỗi phần sau mở bằng đầu số báo tới dòng này, mỗi phần trước kết bằng dòng kia.
RE_TIEP_THEO = re.compile(r"^\(Tiếp theo Công báo số")
RE_XEM_TIEP = re.compile(r"^\(Xem tiếp Công báo số")


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def chi_tach_doan(doc_type: str, nhom: str | None) -> bool:
    """True khi văn bản chỉ tách đoạn: thuộc nhóm 2, 3 hoặc là Công văn."""
    return doc_type == "CONG_VAN" or nhom in NHOM_CHI_TACH_DOAN


def la_khoan_dinh_lien(text: str) -> re.Match | None:
    """Đầu khoản gõ thiếu dấu cách sau dấu chấm ("32.Sửa đổi…", Luật 144/2025 Điều 1): số, dấu chấm, rồi chữ in
    hoa. Số thập phân, ngày ("2.5", "1.1.2026") hay chữ thường không phải đầu khoản."""
    m = re.match(r"^(\d+)\.(?=\S)", text)
    return m if m and text[m.end()].isupper() else None


def so_la_ma(s: str) -> int:
    """'XIV' → 14 (số Chương)."""
    gt = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    so = [gt[c] for c in s.upper()]
    return sum(-a if a < b else a for a, b in zip(so, so[1:] + [0]))


def con_than_van_ban(goc: etree._Element) -> list[etree._Element]:
    """Đoạn và bảng trực tiếp của thân văn bản; nội dung bọc trong w:sdt (khối Word) được mở ra, đúng thứ tự."""
    ra: list[etree._Element] = []
    for c in goc:
        if c.tag in (_w("tbl"), _w("p")):
            ra.append(c)
        elif c.tag == _w("sdt"):
            noi_dung = c.find(_w("sdtContent"))
            if noi_dung is not None:
                ra += con_than_van_ban(noi_dung)
    return ra


def tim_noi_cong_bao(cac_con: list[etree._Element], phan: int, so_phan: int) -> tuple[int, int]:
    """(dau, cuoi): cac_con[:dau] là đầu số báo, cac_con[cuoi:] là dòng chuyển số; phần giữa là thân văn bản.
    Văn bản nhiều phần không có dòng nối đúng chỗ → ValueError: không đoán chỗ nối."""
    chu = [XmlHelper.extract_p_text(c) if c.tag == _w("p") else "" for c in cac_con]
    dau, cuoi = 0, len(cac_con)
    if phan > 0:
        khop = [i for i, t in enumerate(chu) if RE_TIEP_THEO.match(t)]
        if not khop:
            raise ValueError(f"Phần {phan + 1}/{so_phan} không có dòng '(Tiếp theo Công báo số …)'")
        dau = khop[0] + 1
    if phan < so_phan - 1:
        cuoi_co_chu = max((i for i, t in enumerate(chu) if t), default=-1)
        if cuoi_co_chu < 0 or not RE_XEM_TIEP.match(chu[cuoi_co_chu]):
            raise ValueError(f"Phần {phan + 1}/{so_phan} không kết bằng dòng '(Xem tiếp Công báo số …)'")
        cuoi = cuoi_co_chu
    return dau, cuoi


# ==============================================================================
# 1. XML HELPER
# ==============================================================================

class XmlHelper:
    """Helper methods for extracting text, properties, and table structures from WordprocessingML."""

    @staticmethod
    def extract_p_text(p: etree._Element) -> str:
        """Extract text from paragraph element, matching docx_text.py exactly."""
        if any(a.tag == f"{{{MC_NS}}}Fallback" for a in p.iterancestors()):
            return ""
        return docx_text.chu_doan(p)

    @staticmethod
    def doan_khung(p: etree._Element) -> list[etree._Element]:
        """Đoạn nằm trong khung chữ của đoạn p, đúng thứ tự — đọc thành đoạn riêng ngay sau p (E-N2-03)."""
        return [q for q in p.iter(_w("p")) if q is not p]

    @staticmethod
    def is_p_bold(p: etree._Element) -> bool:
        """Checks if a paragraph or its leading text run is bold."""
        p_b = p.find(f"./{_w('pPr')}/{_w('rPr')}/{_w('b')}")
        if p_b is not None and p_b.get(_w("val"), "true") not in ("0", "false"):
            return True
        p_bCs = p.find(f"./{_w('pPr')}/{_w('rPr')}/{_w('bCs')}")
        if p_bCs is not None and p_bCs.get(_w("val"), "true") not in ("0", "false"):
            return True
        for r in p.findall(f".//{_w('r')}"):
            t = r.find(f"./{_w('t')}")
            if t is not None and t.text and t.text.strip():
                rPr = r.find(f"./{_w('rPr')}")
                if rPr is not None:
                    b = rPr.find(f"./{_w('b')}")
                    if b is not None and b.get(_w("val"), "true") not in ("0", "false"):
                        return True
                    bCs = rPr.find(f"./{_w('bCs')}")
                    if bCs is not None and bCs.get(_w("val"), "true") not in ("0", "false"):
                        return True
                return False
        return False

    @staticmethod
    def parse_table_xml(tbl_elem: etree._Element, table_id: str, table_counters: dict[str, int]) -> dict[str, Any]:
        """Extracts Word table element to Canonical Table Block matrix format.
        Preserves grid_cols, colspan (gridSpan), rowspan (vMerge calculation), and row-major cell paragraphs.
        """
        grid = tbl_elem.find(_w("tblGrid"))
        grid_cols = len(grid.findall(_w("gridCol"))) if grid is not None else 0

        rows_data: list[dict[str, Any]] = []
        active_vmerge: dict[int, dict[str, Any]] = {}

        for r_idx, tr in enumerate(tbl_elem.findall(_w("tr"))):
            row_cells: list[dict[str, Any]] = []
            col_cursor = 0

            # Ô lưới bỏ trống đầu, cuối dòng (w:gridBefore, w:gridAfter): giữ thành ô rỗng để dòng đủ cột.
            def o_trong(ten: str) -> dict[str, Any] | None:
                el = tr.find(f"{_w('trPr')}/{_w(ten)}")
                so = int(el.get(_w("val"), "0")) if el is not None else 0
                return {"colspan": so, "rowspan": 1, "vmerge": "none", "blocks": []} if so else None

            truoc = o_trong("gridBefore")
            if truoc:
                row_cells.append(truoc)
                col_cursor += truoc["colspan"]

            for c_idx, tc in enumerate(tr.findall(_w("tc"))):
                tcPr = tc.find(_w("tcPr"))
                colspan = 1
                vmerge_status = "none"

                if tcPr is not None:
                    gs = tcPr.find(_w("gridSpan"))
                    if gs is not None:
                        val = gs.get(_w("val"))
                        if val and val.isdigit():
                            colspan = int(val)

                    vm = tcPr.find(_w("vMerge"))
                    if vm is not None:
                        val = vm.get(_w("val"))
                        if val == "restart":
                            vmerge_status = "restart"
                        else:
                            vmerge_status = "continue"

                cell_blocks: list[dict[str, Any]] = []
                for child in tc:
                    if child.tag == _w("p"):
                        if any(a.tag == f"{{{MC_NS}}}Fallback" for a in child.iterancestors()):
                            continue
                        for q in [child, *XmlHelper.doan_khung(child)]:
                            t = XmlHelper.extract_p_text(q)
                            if t:
                                cell_blocks.append({"kind": "para", "text": t, "bullet": False})
                    elif child.tag == _w("tbl"):
                        table_counters[table_id] = table_counters.get(table_id, 0) + 1
                        nested_id = ids.make_id(table_id, f"T{table_counters[table_id]}")
                        nested_tbl = XmlHelper.parse_table_xml(child, nested_id, table_counters)
                        cell_blocks.append(nested_tbl)

                cell_dict: dict[str, Any] = {
                    "colspan": colspan,
                    "rowspan": 1,
                    "vmerge": vmerge_status,
                    "blocks": cell_blocks,
                }

                if vmerge_status == "restart":
                    for c in range(col_cursor, col_cursor + colspan):
                        active_vmerge[c] = cell_dict
                elif vmerge_status == "continue":
                    target = active_vmerge.get(col_cursor)
                    if target is not None:
                        target["rowspan"] += 1
                else:
                    for c in range(col_cursor, col_cursor + colspan):
                        active_vmerge.pop(c, None)

                col_cursor += colspan
                row_cells.append(cell_dict)

            sau = o_trong("gridAfter")
            if sau:
                row_cells.append(sau)
                col_cursor += sau["colspan"]

            if grid_cols == 0:
                grid_cols = col_cursor

            assert sum(c["colspan"] for c in row_cells) == grid_cols, (
                f"Table {table_id} row {r_idx}: sum(colspan) != grid_cols ({grid_cols})"
            )

            rows_data.append({"cells": row_cells})

        return {
            "kind": "table",
            "id": table_id,
            "grid_cols": grid_cols,
            "rows": rows_data,
        }


# ==============================================================================
# 2. QUOTATION TRACKER
# ==============================================================================

class QuotationTracker:
    """Tracks multi-paragraph quotation amendment blocks in amending laws (e.g. L143 Điều 50, ND96 Điều 99).
    Prevents quoted clauses/points/articles from triggering top-level structural node creation.
    """

    def __init__(self, ngoac_thieu_dong: list[dict[str, str]] | None = None) -> None:
        self.in_quotation: bool = False
        # Đoạn cuối của đoạn trích mà văn bản gốc quên dấu đóng ngoặc (cau_truc_van_ban.json, khóa ngoac_thieu_dong):
        # coi như có dấu đóng ở cuối đoạn đó; chữ giữ nguyên. Mỗi mục phải khớp đúng một đoạn (ingest kiểm).
        self.doan_dong = {docx_text.norm_text(x["doan"]): x for x in (ngoac_thieu_dong or [])}
        self.da_dung: set[str] = set()

    def feed(self, text: str) -> bool:
        """Processes paragraph text.
        Returns True if paragraph is part of a quotation continuation block.
        """
        khai = docx_text.norm_text(text)
        has_close_quote = any(q in text for q in ["”", "»"])
        if khai in self.doan_dong and (self.in_quotation or text.startswith(("“", '"', "«"))):
            if has_close_quote or khai in self.da_dung:
                raise ValueError(f"ngoac_thieu_dong khai sai hoặc trùng: {text[:60]!r}")
            self.da_dung.add(khai)
            has_close_quote = True

        if self.in_quotation:
            if has_close_quote:
                self.in_quotation = False
            return True

        starts_open_quote = text.startswith("“") or text.startswith('"') or text.startswith("«")
        if starts_open_quote:
            if not has_close_quote:
                self.in_quotation = True
            return True

        return False


# ==============================================================================
# 3. DOCUMENT STATE MACHINE
# ==============================================================================

class DocumentStateMachine:
    """State machine processing paragraphs and tables sequentially according to legal hierarchy."""

    def __init__(self, doc_id: str, doc_type: str, rules: dict[str, Any], tach_doan: bool = False,
                 khoan_lech_so: dict[str, dict[str, str]] | None = None,
                 ngoac_thieu_dong: list[dict[str, str]] | None = None, phu_luc_chu_thuong: bool = False,
                 khoan_khong_tach_diem: list[str] | None = None):
        self.doc_id = doc_id
        # Khoản có tiểu mục «1.1.», «1.2.» mỗi tiểu mục đánh điểm a), b) lại từ đầu (NĐ 103/2024 Điều 14, 36 khoản 1):
        # cau_truc_van_ban.json khai "D<điều>::K<khoản>" — trong khoản đó không dựng nút điểm, chữ giữ trong nút khoản.
        # Mỗi mục khai phải gặp đúng một khoản (ingest kiểm sau khi đọc hết văn bản).
        self.khoan_khong_tach_diem = set(khoan_khong_tach_diem or [])
        self.khoan_khong_tach_diem_da_gap: set[str] = set()
        self.khoan_khong_tach_diem_chu: dict[str, list[str]] = {}  # chữ điểm gặp trong từng khoản khai
        self.doc_type = doc_type
        self.rules = rules
        self.tach_doan = tach_doan
        self.so_doan = 0
        # Khoản văn bản in sai số (cau_truc_van_ban.json): {Điều: {khoản đứng trước: số dùng cho mã}}; chữ giữ nguyên.
        self.khoan_lech_so = khoan_lech_so or {}
        self.so_dieu_cuoi: int | None = None  # số Điều vừa dựng; giữ qua Chương, Mục mới để xét Điều kế tiếp
        self.dang_noi = False  # đang đọc đoạn nối giữa hai số Công báo: giữ chữ, không dựng cấu trúc

        self.nodes: list[dict[str, Any]] = []
        self.preamble_node: dict[str, Any] = {
            "id": ids.make_id(doc_id, "PRE"),
            "canonical_id": ids.make_id(doc_id, "PRE"),
            "anchor": ids.to_anchor(ids.make_id(doc_id, "PRE")),
            "type": "PREAMBLE",
            "blocks": [],
            "children": [],
        }
        self.nodes.append(self.preamble_node)

        self.current_chapter: dict[str, Any] | None = None
        self.current_section: dict[str, Any] | None = None
        self.current_article: dict[str, Any] | None = None
        self.current_clause: dict[str, Any] | None = None
        self.current_point: dict[str, Any] | None = None
        self.current_appendix: dict[str, Any] | None = None
        self.current_form: dict[str, Any] | None = None
        self.current_trailer: dict[str, Any] | None = None

        self.in_appendix: bool = False
        self.in_trailer: bool = False
        self.pending_chapter_title: bool = False
        self.quote_tracker = QuotationTracker(ngoac_thieu_dong)
        self.phu_luc_chu_thuong = phu_luc_chu_thuong

        self.table_counters: dict[str, int] = {}
        self.unclassified_nodes: list[dict[str, Any]] = []

    def get_current_container_node(self) -> dict[str, Any]:
        """Returns the deepest active structural node to receive blocks."""
        if self.current_trailer:
            return self.current_trailer
        if self.current_form:
            return self.current_form
        if self.current_appendix:
            return self.current_appendix
        if self.current_point:
            return self.current_point
        if self.current_clause:
            return self.current_clause
        if self.current_article:
            return self.current_article
        if self.current_section:
            return self.current_section
        if self.current_chapter:
            return self.current_chapter
        return self.preamble_node

    def la_tieu_de(self, bold: bool, so: int, so_truoc: int | None) -> bool:
        """Tiêu đề Chương, Mục, Điều: chữ đậm, hoặc đúng số kế tiếp trong dãy (bản Công báo có tiêu đề in đậm bằng kiểu
        chữ hoặc chỉ đậm một phần, đọc không ra; đoạn trích sửa đổi đã bị bộ theo dõi ngoặc kép giữ lại trước đó)."""
        return bold or so == (so_truoc or 0) + 1

    def so_lap_dau_phan(self, cac_con: list[etree._Element], dau: int) -> int:
        """Công báo in lại "Chương V" và tên chương đầu số báo mới khi chương còn tiếp: số phần tử lặp cần coi là đoạn nối."""
        chu = [(i, XmlHelper.extract_p_text(c)) for i, c in enumerate(cac_con) if i >= dau and c.tag == _w("p")]
        chu = [(i, t) for i, t in chu if t][:2]
        m = re.match(r"^Chương\s+([IVXLC]+)$", chu[0][1]) if chu else None
        if m and self.current_chapter and m.group(1).upper() == self.current_chapter["number"]:
            return chu[-1][0] + 1 - dau
        return 0

    def is_trailer_start(self, text: str) -> bool:
        """True khi đoạn chữ mở phần cuối văn bản (Nơi nhận, chữ ký) theo loại văn bản."""
        if self.doc_type == "LUAT":
            return bool(re.match(r"^(Luật này (?:đã )?được Quốc hội|CHỦ TỊCH QUỐC HỘI)", text))
        if self.doc_type == "NGHI_DINH":
            return bool(re.match(r"^(Nơi nhận:|TM\.\s+CHÍNH PHỦ|THỦ TƯỚNG)", text))
        if self.doc_type == "THONG_TU":
            return bool(re.match(r"^(Nơi nhận:|BỘ TRƯỞNG|KT\.\s+BỘ TRƯỞNG|THỨ TRƯỞNG)", text))
        # Tên cơ quan ban hành đứng cả ở đầu văn bản ("THỦ TƯỚNG CHÍNH PHỦ"): chỉ tính sau khi đã có Điều.
        if self.current_article is None:
            return False
        if self.doc_type == "NGHI_QUYET":
            return bool(re.match(r"^(Nơi nhận:|Nghị quyết này (?:đã )?được Quốc hội|CHỦ TỊCH QUỐC HỘI|TM\.\s)", text))
        if self.doc_type == "QUYET_DINH":
            return bool(re.match(r"^(Nơi nhận:|(?:KT|TM|TL|Q)\.\s|THỦ TƯỚNG|BỘ TRƯỞNG|CHỦ TỊCH)", text))
        return False

    def them_doan(self) -> dict[str, Any]:
        """Thêm một nút DOAN mới vào cuối văn bản (chế độ chỉ tách đoạn)."""
        self.so_doan += 1
        pa_id = ids.make_id(self.doc_id, f"PA-{self.so_doan}")
        nut = {
            "id": pa_id,
            "canonical_id": pa_id,
            "anchor": ids.to_anchor(pa_id),
            "type": "DOAN",
            "number": str(self.so_doan),
            "blocks": [],
            "children": [],
        }
        self.nodes.append(nut)
        return nut

    def start_trailer(self, first_blocks: list[dict[str, Any]]) -> None:
        """Mở nút phần cuối (TRL) và đóng mọi nút thân văn bản đang mở."""
        self.in_trailer = True
        trl_id = ids.make_id(self.doc_id, "TRL")
        self.current_trailer = {
            "id": trl_id,
            "canonical_id": trl_id,
            "anchor": ids.to_anchor(trl_id),
            "type": "TRAILER",
            "blocks": list(first_blocks),
            "children": [],
        }
        self.nodes.append(self.current_trailer)
        self.current_chapter = None
        self.current_section = None
        self.current_article = None
        self.current_clause = None
        self.current_point = None

    def feed_table(self, tbl_elem: etree._Element) -> None:
        """Processes a top-level table element in the document body."""
        if self.dang_noi:
            parent = self.nodes[-1] if self.tach_doan else self.get_current_container_node()
            self.table_counters[parent["id"]] = self.table_counters.get(parent["id"], 0) + 1
            t_id = ids.make_id(parent["id"], f"T{self.table_counters[parent['id']]}")
            parent["blocks"].append({**XmlHelper.parse_table_xml(tbl_elem, t_id, self.table_counters), "noi_cong_bao": True})
            return
        if self.tach_doan:
            nut = self.them_doan()
            self.table_counters[nut["id"]] = 1
            nut["blocks"].append(XmlHelper.parse_table_xml(tbl_elem, ids.make_id(nut["id"], "T1"), self.table_counters))
            return
        # Bảng "Nơi nhận / chữ ký" (NĐ 96, TT 55 đặt phần cuối trong bảng) mở nút TRL,
        # để phần cuối và danh mục kèm theo không bị gán vào khoản cuối của Điều cuối.
        if not self.in_appendix and not self.in_trailer:
            first_tr = tbl_elem.find(f"./{_w('tr')}")
            if first_tr is not None:
                first_row_texts = [XmlHelper.extract_p_text(p) for p in first_tr.iter(_w("p"))]
                if any(t and self.is_trailer_start(t) for t in first_row_texts):
                    self.start_trailer([])
        parent = self.get_current_container_node()
        parent_id = parent["id"]
        self.table_counters[parent_id] = self.table_counters.get(parent_id, 0) + 1
        t_id = ids.make_id(parent_id, f"T{self.table_counters[parent_id]}")

        tbl_block = XmlHelper.parse_table_xml(tbl_elem, t_id, self.table_counters)
        parent["blocks"].append(tbl_block)

    def loi_khoan_khong_tach_diem(self) -> str:
        """Khai sai khoan_khong_tach_diem: khoản khai không có đoạn điểm nào, hoặc không có chữ điểm lặp lại (chỉ nhận
        khoản thật sự đánh điểm lại — điều kiện kiểm toán Gemini 06/12/2026, E-N2-01). Rỗng = khai đúng."""
        khong_gap = sorted(self.khoan_khong_tach_diem - self.khoan_khong_tach_diem_da_gap)
        khong_lap = sorted(k for k, c in self.khoan_khong_tach_diem_chu.items() if len(set(c)) == len(c))
        return "; ".join(x for x in (f"khoản không có đoạn điểm nào: {khong_gap}" if khong_gap else "",
                                     f"khoản không có chữ điểm lặp lại: {khong_lap}" if khong_lap else "") if x)

    def khong_tach_diem(self, chu: str = "") -> bool:
        """True khi khoản đang đọc được khai khoan_khong_tach_diem (đoạn «a)», «b)» giữ làm chữ của khoản)."""
        khoa = f"D{self.current_article['number']}::K{self.current_clause['number']}"
        if khoa in self.khoan_khong_tach_diem:
            self.khoan_khong_tach_diem_da_gap.add(khoa)
            self.khoan_khong_tach_diem_chu.setdefault(khoa, []).append(chu)
            return True
        return False

    def so_phu_luc(self, text: str) -> str | None:
        """Số Phụ lục của đoạn tiêu đề, hoặc None. "PHỤ LỤC I", "PHỤ LỤC A", "PHỤ LỤC B:"; "Phụ lục I" (chữ thường,
        đứng một mình) chỉ khi văn bản khai phu_luc_chu_thuong trong cau_truc_van_ban.json — TT 55/2026, NĐ 19/2026
        có dòng như vậy không phải tiêu đề phụ lục."""
        m = re.match(r"^PHỤ LỤC\s+([IVXLC]+)\b", text) or re.match(r"^PHỤ LỤC\s+([A-Z])(?=\s*(?::|$))", text)
        if m is None and self.phu_luc_chu_thuong:
            m = re.match(r"^Phụ lục\s+([IVXLC]+)\s*$", text)
        return m.group(1).upper() if m else None

    def feed_paragraph(self, p_elem: etree._Element) -> None:
        """Processes a paragraph element in the document body."""
        text = XmlHelper.extract_p_text(p_elem)
        if not text:
            return
        if self.dang_noi:
            nut = self.nodes[-1] if self.tach_doan else self.get_current_container_node()
            nut["blocks"].append({"kind": "para", "text": text, "bullet": False, "noi_cong_bao": True})
            return
        if self.tach_doan:
            self.them_doan()["blocks"].append({"kind": "para", "text": text, "bullet": False})
            return
        bold = XmlHelper.is_p_bold(p_elem)

        # 1. Trailer detection (only before appendices or at end)
        if not self.in_appendix and not self.in_trailer:
            if self.is_trailer_start(text):
                self.start_trailer([{"kind": "para", "text": text, "bullet": False}])
                return

        so_pl = self.so_phu_luc(text)
        if self.in_trailer and so_pl is None:
            self.current_trailer["blocks"].append({"kind": "para", "text": text, "bullet": False})
            return

        # 2. Appendix detection (e.g. PHỤ LỤC I)
        if so_pl is not None:
            rom = so_pl
            self.in_appendix = True
            self.in_trailer = False
            self.current_trailer = None
            app_id = ids.make_id(self.doc_id, f"PL-{rom}")
            cu = next((n for n in self.nodes if n.get("id") == app_id), None)
            if cu is not None:
                # Tiêu đề phụ lục in lại ở đầu số Công báo sau (TT 03/2021, 25/2023): nối tiếp phụ lục đã có.
                # Chữ giữ đúng thứ tự: vào cuối mẫu cuối cùng của phụ lục (nếu có), các đoạn sau tiếp tục ở đó
                # cho tới tiêu đề mẫu kế tiếp.
                self.current_appendix = cu
                self.current_form = cu["children"][-1] if cu["children"] else None
                (self.current_form or cu)["blocks"].append({"kind": "para", "text": text, "bullet": False})
                return
            self.current_appendix = {
                "id": app_id,
                "canonical_id": app_id,
                "anchor": ids.to_anchor(app_id),
                "type": "APPENDIX",
                "number": rom,
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            self.nodes.append(self.current_appendix)
            self.current_chapter = None
            self.current_section = None
            self.current_article = None
            self.current_clause = None
            self.current_point = None
            self.current_form = None
            return

        # Handle contents inside Appendix
        if self.in_appendix:
            # Form detection in Appendix (e.g. for TT55)
            if self.doc_type == "THONG_TU" and re.match(r"^Mẫu\s+(?:số\s+)?([A-Za-z0-9_\-\.]+)", text):
                m_fm = re.match(r"^Mẫu\s+(?:số\s+)?([A-Za-z0-9_\-\.]+)", text)
                fm_raw = m_fm.group(1)
                fm_slug = fm_raw.replace(".", "_")
                fm_id = ids.make_id(self.current_appendix["id"], f"FM-{fm_slug}")
                self.current_form = {
                    "id": fm_id,
                    "canonical_id": fm_id,
                    "anchor": ids.to_anchor(fm_id),
                    "type": "FORM",
                    "number": fm_raw,
                    "title": text,
                    "blocks": [{"kind": "para", "text": text, "bullet": False}],
                    "children": [],
                }
                self.current_appendix["children"].append(self.current_form)
                return

            if self.current_form:
                self.current_form["blocks"].append({"kind": "para", "text": text, "bullet": False})
            else:
                self.current_appendix["blocks"].append({"kind": "para", "text": text, "bullet": False})
            return

        # 3. Chapter title line (immediately following Chương [ROMAN] header)
        if self.pending_chapter_title and self.current_chapter is not None:
            self.current_chapter["title"] = text
            self.current_chapter["blocks"].append({"kind": "para", "text": text, "bullet": False})
            self.pending_chapter_title = False
            return

        # 4. Chapter header (Chương [ROMAN])
        m_ch = re.match(r"^Chương\s+([IVXLC]+)\b", text)
        if m_ch and self.la_tieu_de(bold, so_la_ma(m_ch.group(1)),
                                    so_la_ma(self.current_chapter["number"]) if self.current_chapter else None):
            m_ch = re.match(r"^Chương\s+([IVXLC]+)\b", text)
            ch_num = m_ch.group(1).upper()
            ch_id = ids.make_id(self.doc_id, f"CH-{ch_num}")
            self.current_chapter = {
                "id": ch_id,
                "canonical_id": ch_id,
                "anchor": ids.to_anchor(ch_id),
                "type": "CHAPTER",
                "number": ch_num,
                "title": re.sub(r"^Chương\s+[IVXLC]+\b[\s.:–-]*", "", text),
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            self.nodes.append(self.current_chapter)
            self.current_section = None
            self.current_article = None
            self.current_clause = None
            self.current_point = None
            # Tên chương cùng đoạn với "Chương I" (ngắt dòng trong đoạn) thì không chờ đoạn sau, nếu không sẽ nuốt Điều đầu chương.
            self.pending_chapter_title = not self.current_chapter["title"]
            return

        # 5. Section header (Mục [NUMBER])
        m_sec = re.match(r"^Mục\s+(\d+)\b", text)
        if m_sec and self.la_tieu_de(bold, int(m_sec.group(1)),
                                     int(self.current_section["number"]) if self.current_section else None):
            m_sec = re.match(r"^Mục\s+(\d+)(?:\.|\b)\s*(.*)", text)
            sec_num = m_sec.group(1)
            sec_title = m_sec.group(2).strip()
            ch_scope = self.current_chapter["id"] if self.current_chapter else self.doc_id
            sec_id = ids.make_id(ch_scope, f"SEC-{sec_num}")
            self.current_section = {
                "id": sec_id,
                "canonical_id": sec_id,
                "anchor": ids.to_anchor(sec_id),
                "type": "SECTION",
                "number": sec_num,
                "title": sec_title,
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            if self.current_chapter:
                self.current_chapter["children"].append(self.current_section)
            else:
                self.nodes.append(self.current_section)
            self.current_article = None
            self.current_clause = None
            self.current_point = None
            return

        # 6. Quotation Tracker feed for amending laws
        if self.quote_tracker.feed(text):
            self.get_current_container_node()["blocks"].append({"kind": "para", "text": text, "bullet": False})
            return

        # 7. Article header (Điều [NUMBER])
        # In THONG_TU, articles are not bold; in LUAT/NGHI_DINH, they are bold
        m_art = re.match(r"^Điều\s+(\d+)([a-z]?)\.\s*", text)
        so_truoc = int(re.match(r"\d+", self.current_article["number"]).group()) if self.current_article else self.so_dieu_cuoi
        if m_art and (self.doc_type == "THONG_TU" or self.la_tieu_de(bold, int(m_art.group(1)), so_truoc)):
            m_art = re.match(r"^Điều\s+(\d+[a-z]?)\.\s*(.*)", text)
            art_num = m_art.group(1)
            art_title = text
            self.so_dieu_cuoi = int(re.match(r"\d+", art_num).group())
            art_id = ids.make_canonical_id(self.doc_id, article=art_num)
            self.current_article = {
                "id": art_id,
                "canonical_id": art_id,
                "anchor": ids.to_anchor(art_id),
                "type": "ARTICLE",
                "number": art_num,
                "title": art_title,
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            if self.current_section:
                self.current_section["children"].append(self.current_article)
            elif self.current_chapter:
                self.current_chapter["children"].append(self.current_article)
            else:
                self.nodes.append(self.current_article)
            self.current_clause = None
            self.current_point = None
            return

        # 8. Clause header (1., 2., ...)
        m_cl = re.match(r"^(\d+)\.\s+", text) or la_khoan_dinh_lien(text)
        if self.current_article is not None and m_cl:
            cl_num = m_cl.group(1)
            so_in = cl_num
            if self.current_clause is not None:
                cl_num = self.khoan_lech_so.get(self.current_article["number"], {}).get(self.current_clause["number"], cl_num)
            cl_id = ids.make_canonical_id(self.doc_id, article=self.current_article["number"], clause=cl_num)
            self.current_clause = {
                "id": cl_id,
                "canonical_id": cl_id,
                "anchor": ids.to_anchor(cl_id),
                "type": "CLAUSE",
                "number": cl_num,
                **({"so_in": so_in} if so_in != cl_num else {}),
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            self.current_article["children"].append(self.current_clause)
            self.current_point = None
            return

        # 9. Point header (a), b), ...)
        if (self.current_clause is not None and re.match(r"^([a-zđ])\)\s+", text)
                and not self.khong_tach_diem(text[0])):
            m_pt = re.match(r"^([a-zđ])\)\s+", text)
            pt_letter = m_pt.group(1)
            pt_id = ids.make_canonical_id(
                self.doc_id,
                article=self.current_article["number"],
                clause=self.current_clause["number"],
                point=pt_letter,
            )
            self.current_point = {
                "id": pt_id,
                "canonical_id": pt_id,
                "anchor": ids.to_anchor(pt_id),
                "type": "POINT",
                "number": pt_letter,
                "blocks": [{"kind": "para", "text": text, "bullet": False}],
                "children": [],
            }
            self.current_clause["children"].append(self.current_point)
            return

        # 10. Continuation block
        self.get_current_container_node()["blocks"].append({"kind": "para", "text": text, "bullet": False})


# ==============================================================================
# 4. INGEST ENGINE
# ==============================================================================

class IngestEngine:
    """Main orchestrator for ingesting DOCX to Canonical JSON."""

    def __init__(self, source_dir: Path | None, output_dir: Path, draft: bool = False):
        """source_dir None → đọc từ thư viện văn bản pháp luật của kho (scripts/thu_vien.py, A1 cổng GĐ2a);
        có source_dir → đọc <source_dir>/<doc_id>/ (kiểm thử với bản sao tạm)."""
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.draft = draft
        self._cac_the: dict[str, dict[str, Any]] | None = None

    def cac_tep_doc(self, doc_id: str, meta: dict[str, Any]) -> tuple[list[tuple[Path, str]], str]:
        """([(đường dẫn, sha256)] theo thứ tự phần, nguồn: 'thu_vien' hoặc 'source_dir')."""
        if self.source_dir is not None:
            return thu_vien.tep_doc_theo_meta(doc_id, meta, self.source_dir), "source_dir"
        if self._cac_the is None:
            self._cac_the = thu_vien.doc_tat_ca_the()
        return thu_vien.tep_doc_theo_meta(doc_id, meta, cac_the=self._cac_the), "thu_vien"

    def flatten_canonical_text(self, nodes: list[dict[str, Any]]) -> list[str]:
        """DFS traversal extracting all text blocks from Canonical JSON for 1:1 diff verification."""
        texts: list[str] = []

        def walk_block(b: dict[str, Any]) -> None:
            if b.get("kind") == "para":
                t = docx_text.norm_text(b.get("text", ""))
                if t:
                    texts.append(t)
            elif b.get("kind") == "table":
                for row in b.get("rows", []):
                    for cell in row.get("cells", []):
                        for cb in cell.get("blocks", []):
                            walk_block(cb)

        def walk_node(n: dict[str, Any]) -> None:
            for b in n.get("blocks", []):
                walk_block(b)
            for ch in n.get("children", []):
                walk_node(ch)

        for n in nodes:
            walk_node(n)

        return texts

    def ingest_document(self, doc_id: str, meta: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
        """Ingests a single DOCX document into Canonical JSON."""
        cac_tep, nguon = self.cac_tep_doc(doc_id, meta)
        docx_path = cac_tep[0][0]

        # 1. SHA-256 Checksum verification
        for tep, expected_sha in cac_tep:
            if not tep.exists():
                raise FileNotFoundError(f"Source DOCX not found: {tep}")
            with open(tep, "rb") as f:
                actual_sha = hashlib.sha256(f.read()).hexdigest()
            if actual_sha.lower() != expected_sha.lower():
                raise ValueError(f"DOCX SHA-256 mismatch for {doc_id}: expected {expected_sha}, got {actual_sha}")

        # 2. Extract baseline paragraphs using docx_text
        raw_paras, warnings = docx_text.raw_paragraphs_nhieu([t for t, _ in cac_tep])

        # 3. Parse XML body elements
        doc_type = meta.get("type") or meta.get("document_type") or "LUAT"
        sm = DocumentStateMachine(doc_id=doc_id, doc_type=doc_type, rules=rules,
                                  tach_doan=chi_tach_doan(doc_type, meta.get("nhom")),
                                  khoan_lech_so=meta.get("khoan_lech_so"),
                                  ngoac_thieu_dong=meta.get("ngoac_thieu_dong"),
                                  phu_luc_chu_thuong=bool(meta.get("phu_luc_chu_thuong")),
                                  khoan_khong_tach_diem=meta.get("khoan_khong_tach_diem"))

        for phan, (tep, _) in enumerate(cac_tep):
            with zipfile.ZipFile(tep) as z:
                xml_bytes = z.read("word/document.xml")
            root = etree.fromstring(xml_bytes)
            body = root.find(_w("body"))
            if body is None:
                raise ValueError(f"word/document.xml has no <w:body> element in {doc_id}")
            cac_con = con_than_van_ban(body)
            dau, cuoi = tim_noi_cong_bao(cac_con, phan, len(cac_tep))
            if phan > 0:
                dau += sm.so_lap_dau_phan(cac_con, dau)
            for i, child in enumerate(cac_con):
                sm.dang_noi = i < dau or i >= cuoi
                if child.tag == _w("tbl"):
                    sm.feed_table(child)
                else:
                    for q in [child, *XmlHelper.doan_khung(child)]:
                        sm.feed_paragraph(q)
        sm.dang_noi = False
        thua = set(sm.quote_tracker.doan_dong) - sm.quote_tracker.da_dung
        if thua:
            raise ValueError(f"ngoac_thieu_dong của {doc_id} có {len(thua)} đoạn không gặp trong đoạn trích: "
                             + "; ".join(x[:60] for x in thua))

        loi = sm.loi_khoan_khong_tach_diem()
        if loi:
            raise ValueError(f"khoan_khong_tach_diem của {doc_id}: {loi}")

        # 4. Self-verification: 1:1 text diff vs docx_text
        json_texts = self.flatten_canonical_text(sm.nodes)
        diff = docx_text.diff_sequences(json_texts, raw_paras)
        if diff:
            raise ValueError(
                f"Gate 1 Invariant Violated for {doc_id}: text differs by {len(diff)} diff lines!\n"
                f"Sample diff:\n" + "\n".join(diff[:10])
            )

        # 5. Canonical ID uniqueness verification
        all_canonical_ids: list[str] = []

        def collect_ids(node: dict[str, Any]) -> None:
            if "id" in node:
                all_canonical_ids.append(node["id"])
            for b in node.get("blocks", []):
                if b.get("kind") == "table" and "id" in b:
                    all_canonical_ids.append(b["id"])
            for child in node.get("children", []):
                collect_ids(child)

        for n in sm.nodes:
            collect_ids(n)

        ids.assert_unique(all_canonical_ids)

        # 6. Construct Canonical Document JSON
        doc_json: dict[str, Any] = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "document_id": doc_id,
            "doc_id": doc_id,
            "field": meta.get("field", "luat-dau-tu"),
            "type": doc_type,
            "title": meta.get("title", ""),
            "official_number": meta.get("official_number") or meta.get("number", ""),
            "number": meta.get("number", ""),
            "dates": meta.get("dates", {}),
            "nguon_tep": {"nguon": nguon, "duong_dan": str(docx_path),
                          "sha256": meta["sha256"] if "tep_doc" in meta else actual_sha,
                          **({"cac_phan": meta["tep_doc"]} if "tep_doc" in meta else {}),
                          **({"trong_thu_vien": thu_vien.duong_dan_tuong_doi(docx_path)} if nguon == "thu_vien" else {})},
            "ingest_stats": {
                "raw_paragraphs_count": len(raw_paras),
                "canonical_paragraphs_count": len(json_texts),
                "diff_lines_count": len(diff),
                "tables_count": warnings.get("tables_total", 0),
                "nodes_count": len(all_canonical_ids),
                "unclassified_count": len(sm.unclassified_nodes),
            },
            "nodes": sm.nodes,
            "body": sm.nodes,
        }

        # 7. Write to output file
        self.output_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.output_dir / f"{doc_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(doc_json, f, ensure_ascii=False, indent=2)

        return doc_json


# ==============================================================================
# 5. CLI & MAIN RUNNER
# ==============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="Legal Document Ingest Engine")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Ingest all documents in corpus")
    group.add_argument("--doc-id", "--doc", dest="doc_id", type=str, help="Ingest a single document ID")

    parser.add_argument("--source-dir", type=Path, default=None,
                        help="Thư mục <doc_id>/original.docx thay cho thư viện (chỉ dùng cho kiểm thử). Mặc định: thư viện của kho")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "data" / "documents")
    parser.add_argument("--draft", action="store_true", help="Allow unverified human counts")

    args = parser.parse_args()

    metadata_path = PROJECT_ROOT / "data" / "config" / "metadata.json"
    rules_path = PROJECT_ROOT / "data" / "config" / "ingest_rules.json"

    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    with open(rules_path, "r", encoding="utf-8") as f:
        rules = json.load(f)

    target_docs: list[str] = []
    if args.all:
        target_docs = list(metadata.keys())
    else:
        if args.doc_id not in metadata:
            print(f"ERROR: Document '{args.doc_id}' not found in metadata.json", file=sys.stderr)
            sys.exit(1)
        target_docs = [args.doc_id]

    engine = IngestEngine(source_dir=args.source_dir, output_dir=args.output_dir, draft=args.draft)

    print("=" * 70)
    print("WORDPROCESSINGML INGEST ENGINE")
    print(f"Target Documents: {', '.join(target_docs)}")
    print(f"Output Directory: {args.output_dir}")
    print("=" * 70)

    for doc_id in target_docs:
        meta = metadata[doc_id]
        if not meta.get("counts_verified_by_human", False) and not args.draft:
            print(f"ERROR: counts_verified_by_human is False for {doc_id}. Use --draft to bypass.", file=sys.stderr)
            sys.exit(1)

        try:
            print(f"Ingesting {doc_id}...", end=" ", flush=True)
            doc_json = engine.ingest_document(doc_id=doc_id, meta=meta, rules=rules)
            stats = doc_json["ingest_stats"]
            print(f"SUCCESS (Paras: {stats['canonical_paragraphs_count']}, Tables: {stats['tables_count']}, Diff: {stats['diff_lines_count']})")
        except Exception as e:
            print(f"FAILED!\nError: {e}", file=sys.stderr)
            sys.exit(1)

    print("=" * 70)
    print("All documents ingested successfully.")
    print("=" * 70)


if __name__ == "__main__":
    main()
