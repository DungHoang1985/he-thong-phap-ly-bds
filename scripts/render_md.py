"""
render_md.py — Legal Portal Markdown Renderer (v3 - final)

The ingest.py canonical JSON uses a TREE structure:
  CHAPTER → children: [ARTICLE → children: [CLAUSE → children: [POINT]]]

Every node at every level has:
  - id:     e.g. L143-2025-QH15::D8::K2
  - anchor: e.g. L143-2025-QH15-D8-K2   (already correct!)
  - blocks: list of {kind, text} or {kind, rows}
  - children: list of sub-nodes (same structure, recursive)

The citation_map keys are (doc_id, node_id, block_idx).
"""
import html
import json
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ids  # FIX: single source for anchors/URLs (Plan v2.1 principle 9)
import render_a3  # A3 ý 1, 3, 7 (L6d phần 2)
import bang_tinh_trang  # N1 (K3b): một nguồn hiệu lực
import tra_cuu
from pathlib import Path
from collections import defaultdict

BASE_DIR = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DOCS_DIR = BASE_DIR / "data" / "documents"
CITATIONS_FILE = BASE_DIR / "data" / "citations" / "citations.json"
GRAPH_FILE = BASE_DIR / "data" / "citations" / "citation_graph.json"
REGISTRY_FILE = BASE_DIR / "data" / "config" / "registry.json"
DOCS_DIR = BASE_DIR / "docs"


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_maps(citations_data, graph_data):
    """
    citation_map: {(doc_id, node_id, block_idx): [sorted citations]}
    backlink_map: {node_id: [incoming_node_ids]}
    """
    citation_map = defaultdict(list)
    for c in citations_data.get("citations", []):
        node_id = c["source"]["node"]
        doc_id = node_id.split("::")[0]  # FIX: source document, not doc_ref (target)
        block_idx = c["source"]["block"]
        cell = c["source"].get("cell")
        key = (doc_id, node_id, block_idx) if cell is None else (doc_id, node_id, block_idx, tuple(cell))
        citation_map[key].append(c)

    for key in citation_map:
        citation_map[key].sort(key=lambda x: x["source"]["start"], reverse=True)

    backlink_map = {}
    for node_id, node_data in graph_data.get("nodes", {}).items():
        incoming = node_data.get("incoming", [])
        if incoming:
            backlink_map[node_id] = incoming

    return citation_map, backlink_map


REGISTRY = None

def _href(target_id, doc_id):
    return ids.url_for(target_id, from_doc_id=doc_id, registry=REGISTRY)

def _md_escape(s: str) -> str:
    """v2.1 §12: escape Markdown specials of source text in a Markdown paragraph.

    Backslash, * _ [ ] | and backtick get a backslash; < > become entities (Python-Markdown
    has no backslash escape for "<"). Line starts ("1.", "1)", "-", "#", ">") are handled by
    _md_line_start on the whole paragraph, after the citation markup is in place.
    """
    s = re.sub(r"([\\*_\[\]|`])", r"\\\1", s)
    return s.replace("<", "&lt;").replace(">", "&gt;")


def _md_line_start(s: str) -> str:
    """v2.1 §12: a paragraph starting with "1.", "1)", "-", "+", "#" must stay a paragraph
    (otherwise "3. ..." of a clause becomes an ordered list renumbered from 1)."""
    s = re.sub(r"^(\d+)([.)])", r"\1\\\2", s)
    return re.sub(r"^([-+#])", r"\\\1", s)


def _html_text(s: str) -> str:
    """Text inside a raw-HTML block is not processed by Markdown: escape it."""
    return html.escape(s, quote=False)


def inject_citations(text: str, citations: list, doc_id: str, escape=_md_escape) -> str:
    """Wrap each citation span of `text` in its v2.1 §12 markup.

    Spans are applied left to right on the original text, so the offsets
    recorded in citations.json stay valid; `escape` is applied only to the
    text pieces (Markdown escaping in paragraphs, HTML escaping in tables).
    """
    out = []
    pos = 0
    for c in sorted(citations, key=lambda x: x["source"]["start"]):
        start = c["source"]["start"]
        end = c["source"]["end"]
        if start < pos:
            raise ValueError(f"Overlapping citation spans at {c['source']}")
        out.append(escape(text[pos:start]))
        orig = escape(text[start:end])
        status = c.get("status", "")

        if status == "VALIDATED" and c.get("targets"):
            target_id = c["targets"][0]
            replacement = f'<a href="{_href(target_id, doc_id)}" class="legal-link">{orig}</a>'
            if len(c["targets"]) > 1:  # FIX: one mention, several targets -> link every target
                extra = " ".join(f'<a href="{_href(t, doc_id)}" class="legal-link legal-link-extra" title="{t}">[{i}]</a>'
                                 for i, t in enumerate(c["targets"][1:], start=2))
                replacement += f'<sup class="cite-more">{extra}</sup>'
        elif status == "SAME_DOC_DEFAULT":
            # v2.1 §12 (literal form): candidate only, never inside/around an <a>
            replacement = f'{orig}<sup class="cite-default" title="Dẫn chiếu chưa xác nhận">[~]</sup>'
        elif status == "AMBIGUOUS":
            # v2.1 §12: <span class="cite-ambiguous" title="Cần xác minh">⚠️ text</span>. Dấu ⚠️ do CSS
            # (::before) vẽ để chữ trong trang giữ nguyên văn bản gốc khi chép, tìm (QUY-TAC.md mục 1).
            replacement = f'<span class="cite-ambiguous" title="Cần xác minh">{orig}</span>'
        elif status == "UNRESOLVED":
            # v2.1 §12: văn bản ngoài hệ thống in nghiêng, không liên kết. Trong Điều sửa đổi, văn bản
            # bị sửa có trong hệ thống nhưng liên kết làm ở bảng sửa đổi (QUY-TAC.md mục 1).
            tieu_de = ("Văn bản bị sửa đổi — liên kết ở bảng sửa đổi" if c.get("reason") == "trong_dieu_sua_doi"
                       else "Văn bản ngoài hệ thống")
            replacement = f'<em class="cite-external" title="{tieu_de}">{orig}</em>'
        else:
            replacement = orig

        out.append(replacement)
        pos = end
    out.append(escape(text[pos:]))
    return "".join(out)


def _table_html(block: dict, cell_cites: dict, doc_id: str) -> list:
    """HTML lines of one canonical table block (v2.1 §5.3 grid, §12 render).

    colspan/rowspan come from the JSON (ingest computes rowspan from
    w:vMerge). A cell with vmerge == "continue" is covered by the rowspan of
    the "restart" cell above it, so it is not emitted. Cell citations are
    keyed (row, index in row["cells"], block) as citation_engine records them.
    """
    tid = block.get("id")
    id_attr = f' id="{ids.to_anchor(tid)}"' if tid else ""
    out = ['<div class="table-wrap" style="overflow-x:auto;">', f"<table{id_attr}>", "<tbody>"]
    for i, row in enumerate(block.get("rows", [])):
        tds = []
        for j, cell in enumerate(row.get("cells", [])):
            if cell.get("vmerge") == "continue":
                if cell.get("blocks"):
                    raise ValueError(f"{tid} row {i} cell {j}: vMerge-continue cell has content")
                continue
            attrs = ""
            colspan = int(cell.get("colspan", 1))
            rowspan = int(cell.get("rowspan", 1))
            if colspan > 1:
                attrs += f' colspan="{colspan}"'
            if rowspan > 1:
                attrs += f' rowspan="{rowspan}"'
            parts = []
            for k, b in enumerate(cell.get("blocks", [])):
                if b.get("kind") == "table":  # nested table (v2.1 §5.3)
                    parts.append("".join(_table_html(b, {}, doc_id)))
                else:
                    parts.append(inject_citations(b.get("text", ""), cell_cites.get((i, j, k), []),
                                                  doc_id, escape=_html_text))
            tds.append(f"<td{attrs}>{'<br>'.join(parts)}</td>")
        out.append("<tr>" + "".join(tds) + "</tr>")
    out.extend(["</tbody>", "</table>", "</div>"])
    return out


def render_table(block: dict, cell_cites=None, doc_id: str = "") -> list:
    """v2.1 §12: one raw-HTML block per table, no blank line inside it,
    separated from the surrounding Markdown by blank lines."""
    if not block.get("rows"):
        return []
    return ["", *_table_html(block, cell_cites or {}, doc_id), ""]


def _md_text(text: str) -> str:
    """Escape Markdown inline specials in generated link text (v2.1 §12: \\ * _ [ ] < > |)."""
    return re.sub(r"([\\*_\[\]<>|`])", r"\\\1", text)


def render_backlinks(doc_id: str, incoming: list, registry_map: dict) -> list:
    """Backlinks of one node, derived only from the citation graph (v2.1 §5.5, §12).

    <details class="backlinks" markdown="1"><summary>Được dẫn chiếu từ (n)</summary>
    then one group per source document (registry order), each source node linked
    through ids.url_for. n = number of distinct source nodes.
    """
    if not incoming:
        return []
    lines = [""]

    # Khung cảnh báo sửa đổi KHÔNG dựng ở đây: trước K1 (12/11/2026) nó đoán theo "văn bản dẫn chiếu tới có tên chứa
    # chữ «sửa đổi»" (lỗi S1). Nay dựng từ bảng sửa đổi của thư viện ở render_canh_bao_sua_doi. Ô dưới đây vẫn chứa
    # mọi cạnh đến của đồ thị.
    by_doc: dict = {}
    for bl in incoming:
        by_doc.setdefault(bl.split("::")[0], []).append(bl)
    order = [d for d in registry_map if d in by_doc] + sorted(d for d in by_doc if d not in registry_map)

    lines.append('<details class="backlinks" markdown="1">')
    lines.append(f"<summary>Được dẫn chiếu từ ({len(incoming)})</summary>")
    lines.append("")
    for src_doc in order:
        entry = registry_map.get(src_doc, {})
        label = entry.get("title") or src_doc
        if entry.get("number"):
            label = f"{label} ({entry['number']})"
        lines.append(f"**{_md_text(label)}**")
        lines.append("")
        for bl in by_doc[src_doc]:
            # Câu mở 14: lời thường ("Điều 5 khoản 2"); mã chuẩn giữ ở chú thích khi rê chuột
            lines.append(f'- [{_md_text(ids.nhan_nut(bl))}]({_href(bl, doc_id)} "{bl}")')
        lines.append("")
    lines.append("</details>")
    lines.append("")
    return lines


NHAN_HANH_DONG = {"sửa đổi": "Sửa đổi", "bổ sung": "Bổ sung", "bãi bỏ": "Bãi bỏ", "thay cụm từ": "Thay cụm từ"}
TIEU_DE_CANH_BAO = "CẢNH BÁO: CÓ SỬA ĐỔI, BỔ SUNG"


def lap_ban_do_sua_doi(hang: list) -> dict:
    """Bảng sửa đổi của thư viện (tra_cuu.doc_bang) → {mã nút bị sửa: các hàng}, mỗi hàng một lần, xếp theo ngày
    hiệu lực rồi nút sửa, hành động — thứ tự cố định để dựng lại cho cùng kết quả. Gộp hàng trùng bằng
    bang_tinh_trang.gop_hang (N1: một cách gộp cho khung cảnh báo và lịch)."""
    ban_do: dict = {}
    for h in bang_tinh_trang.gop_hang(hang):
        ban_do.setdefault(h["nut"], []).append(h)
    return ban_do


def render_canh_bao_sua_doi(node_id: str, doc_id: str, hang_cua_nut: list, registry_map: dict,
                            nut_co_that, cac_the: dict | None = None) -> list:
    """Khung cảnh báo của MỘT nút, dựng từ các hàng sua-doi.yaml có `nut` là chính nút đó (lỗi S1, rà soát kiến
    trúc 12/11/2026). Mỗi hàng một dòng: hành động, văn bản sửa (liên kết tới nút sửa nếu nút đó có trong kho ngữ
    liệu), ngày hiệu lực của lần sửa. Trang là tĩnh nên KHÔNG ghi "đã/chưa có hiệu lực": chỉ ghi ngày; phần tử
    span.sua-doi-ngay mang data-ngay-hieu-luc để docs/js/legal_a3.js đánh dấu theo ngày mở trang."""
    if not hang_cua_nut:
        return []
    lines = ["",
             f'<div class="admonition danger canh-bao-sua-doi" data-nut="{html.escape(node_id, quote=True)}" markdown="1">',
             f'<p class="admonition-title">{TIEU_DE_CANH_BAO}</p>',
             "",
             "Nội dung tại đây có văn bản sửa đổi, bổ sung, bãi bỏ hoặc thay cụm từ. Chữ hiển thị là nguyên văn lúc ban "
             "hành, chưa ghép nội dung sửa. Mỗi lần sửa có ngày hiệu lực riêng — so với ngày cần tra:",
             ""]
    for h in hang_cua_nut:
        nut_moi = h["nut_moi"]
        ngay = h["ngay_hieu_luc"].isoformat()
        ma_vb = nut_moi.split("::")[0] if nut_moi else ""
        e = registry_map.get(ma_vb, {})
        vb = e.get("number") or e.get("title") or ma_vb
        if nut_moi and nut_moi in nut_co_that:
            nguon = f'bởi [{_md_text(vb + " — " + ids.nhan_nut(nut_moi))}]({_href(nut_moi, doc_id)} "{nut_moi}")'
        elif nut_moi:
            nguon = f"bởi {_md_text(vb + ' — ' + ids.nhan_nut(nut_moi))} (văn bản sửa chưa có trong cổng tra cứu)"
        else:
            # Hàng không ghi nút sửa: văn bản sửa là văn bản giữ bảng (bảng nằm trong thư mục thẻ của văn bản sửa).
            # N1: giải bằng bang_tinh_trang.van_ban_sua (cùng cách với lịch); không có thẻ thì theo registry.
            ma_sua = bang_tinh_trang.van_ban_sua(h, cac_the) if cac_the else ""
            e = registry_map.get(ma_sua) or next((d for d in registry_map.values()
                                                  if (d.get("the_van_ban") or {}).get("thu_muc") == h["bang"]), {})
            vb = e.get("number") or e.get("title") or h["bang"]
            nguon = f"bởi {_md_text(vb)} (bảng sửa đổi không ghi điều khoản sửa)"
        lines.append(
            f'- **{NHAN_HANH_DONG.get(h["hanh_dong"], h["hanh_dong"])}** {nguon} — '
            f'<span class="sua-doi-ngay" data-hanh-dong="{html.escape(h["hanh_dong"], quote=True)}" '
            f'data-nut-moi="{html.escape(nut_moi, quote=True)}" data-ngay-hieu-luc="{ngay}">'
            f'lần sửa này có hiệu lực từ ngày {ngay_vn(ngay)}</span>')
    lines += ["", "</div>", ""]
    return lines


def render_chi_dan_sua_doi(node: dict, sua_doi_map: dict) -> list:
    """Dòng chỉ dẫn ở Điều: liệt kê khoản, điểm bên trong có hàng sửa đổi (khung cảnh báo nằm ở từng khoản, điểm)."""
    ben_trong: list = []

    def di(n: dict) -> None:
        for c in n.get("children", []):
            if isinstance(c, dict):
                if c.get("id") in sua_doi_map:
                    ben_trong.append(c)
                di(c)

    di(node)
    if not ben_trong:
        return []
    lk = ", ".join(f'[{_md_text(ids.nhan_nut(c["id"]))}](#{c.get("anchor") or ids.to_anchor(c["id"])} "{c["id"]}")'
                   for c in ben_trong)
    return ["", f'<p class="sua-doi-ben-trong" data-nut="{html.escape(node["id"], quote=True)}" markdown="1">'
                f'⚠ Trong Điều này có phần bị sửa đổi, bổ sung (xem cảnh báo tại chỗ): {lk}</p>', ""]


def render_bai_bo_nut_chua(node_id: str, doc_id: str, hang_bai_bo: list, registry_map: dict, nut_co_that) -> list:
    """N1 (K3b): nút nằm trong nút bị bãi bỏ (hàng bãi bỏ ở nút chứa nó) — tra_cuu trả "đã bãi bỏ" cho chính nút này,
    nên trang ghi một dòng ngay tại nút (người mở liên kết tới nút không thấy khung ở tiêu đề nút chứa). Không phải
    khung cảnh báo (khung chỉ ở nút có hàng); trang tĩnh chỉ ghi ngày, legal_a3.js đánh dấu theo ngày mở trang."""
    if not hang_bai_bo:
        return []
    phan = []
    for h in hang_bai_bo:
        chua, nut_moi, ngay = h["nut"], h["nut_moi"], h["ngay_hieu_luc"]
        lk_chua = f'[{_md_text(ids.nhan_nut(chua))}]({_href(chua, doc_id)} "{chua}")'
        e = registry_map.get(h.get("van_ban_sua") or "", {})
        vb = e.get("number") or e.get("title") or h.get("van_ban_sua") or h["bang"]
        if nut_moi and nut_moi in nut_co_that:
            boi = f'[{_md_text(vb + " — " + ids.nhan_nut(nut_moi))}]({_href(nut_moi, doc_id)} "{nut_moi}")'
        else:
            boi = _md_text(vb + (" — " + ids.nhan_nut(nut_moi) if nut_moi else ""))
        phan.append(f'nằm trong {lk_chua} bị bãi bỏ bởi {boi} — <span class="sua-doi-ngay" data-hanh-dong="bãi bỏ" '
                    f'data-nut-moi="{html.escape(nut_moi, quote=True)}" data-ngay-hieu-luc="{ngay}">'
                    f'lần sửa này có hiệu lực từ ngày {ngay_vn(ngay)}</span>')
    return ["", f'<p class="bai-bo-nut-chua" data-nut="{html.escape(node_id, quote=True)}" markdown="1">'
                f'⚠ Phần này {"; ".join(phan)}.</p>', ""]


def render_hieu_luc_rieng(node_id: str, doc_id: str, dong: dict | None, nut_co_that) -> list:
    """L7: nút có dòng trong hieu-luc-rieng.yaml của văn bản (bảng tình trạng, khóa `hieu_luc_rieng`) — một dòng ngay
    tại nút: ngày hiệu lực riêng (hoặc sự kiện), ngày hết riêng, điều khoản thi hành đặt ngày. Nút con kế thừa dòng nên
    chỉ ghi ở nút có dòng; tình trạng tại ngày của từng nút con vẫn tra từ bảng chung."""
    if not dong:
        return []
    if dong["ngay_hieu_luc"]:
        phan = f'có hiệu lực riêng từ ngày {ngay_vn(dong["ngay_hieu_luc"])}'
    else:
        phan = f'có hiệu lực riêng {_md_text(dong["dieu_kien"])} (chưa ghi được ngày — chưa đủ cơ sở xác định)'
    if dong["ngay_het_hieu_luc"]:
        phan += f', hết hiệu lực riêng từ ngày {ngay_vn(dong["ngay_het_hieu_luc"])}'
    cc = dong["can_cu"]
    theo = (f'[{_md_text(ids.nhan_nut(cc))}]({_href(cc, doc_id)} "{cc}")' if cc in (nut_co_that or ())
            else _md_text(ids.nhan_nut(cc)))
    return ["", f'<p class="hieu-luc-rieng" data-nut="{html.escape(node_id, quote=True)}" '
                f'data-ngay-hieu-luc="{dong["ngay_hieu_luc"]}" data-ngay-het-hieu-luc="{dong["ngay_het_hieu_luc"]}" '
                f'markdown="1">ⓘ Phần này {phan} (theo {theo}), khác ngày hiệu lực chung của văn bản.</p>', ""]


def render_node_recursive(node: dict, doc_id: str, citation_map, backlink_map, registry_map,
                           depth: int = 0, sua_doi_map: dict | None = None, nut_co_that=None,
                           bai_bo_map: dict | None = None, cac_the: dict | None = None,
                           rieng_map: dict | None = None) -> list:
    """
    Recursively render a node and all its children to a list of Markdown lines.
    depth=0: CHAPTER/PREAMBLE/APPENDIX/TRAILER
    depth=1: ARTICLE (Điều)
    depth=2: CLAUSE (Khoản)
    depth=3: POINT (Điểm)
    """
    lines = []
    node_id = node.get("id", "")
    anchor = node.get("anchor", "")
    t = node.get("type", "")
    title = node.get("title", "")
    children = node.get("children", [])

    # ── Heading ─────────────────────────────────────────────────────────────
    heading_text = title.strip() if title else ""

    # For nodes without a title field, try first text block
    if not heading_text and node.get("blocks"):
        for b in node["blocks"][:2]:
            if b.get("kind") == "para" and b.get("text", "").strip():
                heading_text = b["text"].strip()
                break

    heading_line = None
    if t == "CHAPTER":
        # Prefix with chapter number from first block (e.g. "Chương I")
        ch_prefix = ""
        for b in node.get("blocks", [])[:1]:
            if b.get("kind") == "para":
                ch_prefix = b.get("text", "").strip()
        display = f"{ch_prefix} — {heading_text}" if ch_prefix and heading_text else (heading_text or ch_prefix)
        if display:
            heading_line = f"## {_md_escape(display)}"
    elif t == "APPENDIX":
        # Use first block text for appendix label
        display = heading_text
        if not display and node.get("blocks"):
            for b in node["blocks"][:1]:
                display = b.get("text", "").strip()
        heading_line = f"## 📎 {_md_escape(display or node_id)}"
    elif t == "TRAILER":
        # Câu mở 13: phần cuối có tiêu đề riêng để mục lục có mục "Phần cuối" và tô đúng chỗ đang đọc
        lines.append("---")
        lines.append("")
        heading_line = "## Phần cuối văn bản" + (f" — {_md_escape(heading_text)}" if heading_text else "")
    elif t in ("SECTION", "ARTICLE"):
        # Tên Điều/Mục có thể chứa dẫn chiếu (ví dụ ND96 Điều 103 "... theo quy định tại khoản 5
        # Điều 52 của Luật Đầu tư"): khối đầu trùng tên bị bỏ ở phần thân, nên dẫn chiếu của nó phải
        # được gắn vào chính dòng tiêu đề, nếu không liên kết đi bị mất (K1, GĐ1).
        shown = _md_escape(heading_text)
        for bidx, b in enumerate(node.get("blocks", [])[:2]):
            if b.get("kind") == "para" and b.get("text", "").strip() == heading_text.strip():
                hcites = citation_map.get((doc_id, node_id, bidx), [])
                if hcites:
                    shown = inject_citations(b["text"], hcites, doc_id).strip()
                break
        if heading_text:
            heading_line = (f"### 〔Mục〕 {shown}" if t == "SECTION" else f"### {shown}")

    if heading_line:
        if anchor:
            heading_line += f" {{: #{anchor} }}"
        lines.append(heading_line)
    elif anchor:
        # Nút không có tiêu đề (khoản, điểm…): neo đồng thời là liên kết sâu tới chính nó (A3 ý 7). Neo rỗng
        # (dấu ¶ do CSS vẽ khi rê chuột) để chữ trong trang giữ nguyên văn bản gốc khi chép, tìm.
        lines.append(f'<a id="{anchor}" class="lien-ket-sau" href="#{anchor}" '
                     f'title="Liên kết sâu tới {html.escape(ids.nhan_nut(node_id), quote=True)}"></a>')

    # ── Blocks ──────────────────────────────────────────────────────────────
    # For nodes that have a proper heading rendered above, skip the first
    # block(s) that duplicate the heading text to avoid redundancy.
    skip_heading_blocks = set()
    if t in ("ARTICLE", "SECTION") and heading_text:
        # The first block of ARTICLE/SECTION nodes duplicates the title text
        for bidx, b in enumerate(node.get("blocks", [])[:2]):
            if b.get("kind") == "para" and b.get("text", "").strip() == heading_text.strip():
                skip_heading_blocks.add(bidx)
                break
    if t == "CHAPTER":
        # Skip the "Chương I" label block (first block) — already in heading
        skip_heading_blocks.add(0)

    for block_idx, block in enumerate(node.get("blocks", [])):
        if block_idx in skip_heading_blocks:
            continue
        cites = citation_map.get((doc_id, node_id, block_idx), [])
        if block.get("noi_cong_bao") and block["kind"] == "para":
            lines.append(f'<p class="noi-cong-bao">{html.escape(block.get("text", ""))}</p>')
            lines.append("")
        elif block["kind"] == "para":
            text = block.get("text", "")
            if text.strip():
                text = _md_line_start(inject_citations(text, cites, doc_id))
                lines.append(text)
                lines.append("")
        elif block["kind"] == "table":
            cell_cites = {k[3]: v for k, v in citation_map.items()
                          if len(k) == 4 and k[0] == doc_id and k[1] == node_id and k[2] == block_idx}
            lines.extend(render_table(block, cell_cites, doc_id))

    # ── Cảnh báo sửa đổi (từ bảng sửa đổi của thư viện) ───────────────────────
    if sua_doi_map:
        lines.extend(render_canh_bao_sua_doi(node_id, doc_id, sua_doi_map.get(node_id, []), registry_map,
                                             nut_co_that or (), cac_the))
        if t == "ARTICLE":
            lines.extend(render_chi_dan_sua_doi(node, sua_doi_map))
    if bai_bo_map:
        lines.extend(render_bai_bo_nut_chua(node_id, doc_id, bai_bo_map.get(node_id, []), registry_map,
                                            nut_co_that or ()))
    if rieng_map:
        lines.extend(render_hieu_luc_rieng(node_id, doc_id, rieng_map.get(node_id), nut_co_that))

    # ── Backlinks ────────────────────────────────────────────────────────────
    lines.extend(render_backlinks(doc_id, backlink_map.get(node_id, []), registry_map))

    # ── Children ─────────────────────────────────────────────────────────────
    for child in children:
        child_lines = render_node_recursive(child, doc_id, citation_map,
                                            backlink_map, registry_map, depth + 1, sua_doi_map, nut_co_that,
                                            bai_bo_map, cac_the, rieng_map)
        lines.extend(child_lines)

    return lines


# N1: từ vựng tình trạng ở một chỗ (bang_tinh_trang.NHAN_VAN_BAN); nhãn tĩnh của thẻ không có "chưa đủ cơ sở".
NHAN_TINH_TRANG = {k: v for k, v in bang_tinh_trang.NHAN_VAN_BAN.items() if k != bang_tinh_trang.CHUA_DU}


def span_tai_ngay_xem(doc_id: str, the: str = "span") -> str:
    """N1 (anh Dũng chọn 13/11/2026 «Hiện Chưa đủ cơ sở»): chỗ trống để legal_a3.js ghi tình trạng TẠI NGÀY MỞ TRANG
    tra từ docs/js/tinh_trang.js (bảng chung). Trang tĩnh không ghi chữ nào ở đây."""
    return f'<{the} class="tinh-trang-tai-ngay" data-doc-id="{html.escape(doc_id, quote=True)}"></{the}>'


def ngay_vn(iso: str) -> str:
    """'2026-03-01' → '01/3/2026' (rỗng giữ rỗng)."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", (iso or "").strip())
    if not m:
        return iso or ""
    return f"{m.group(3)}/{int(m.group(2))}/{m.group(1)}"


def render_hieu_luc(doc_id: str, registry_map: dict) -> list:
    """Khối hiệu lực cấp văn bản (GĐ2a, L4a): lấy từ thẻ văn bản trong thư viện qua registry.json (khối `hieu_luc`).
    Tình trạng là tại ngày kiểm tra ghi trên thẻ, không phải tại thời điểm xem; dự kiến tách riêng, không dùng làm căn cứ."""
    hl = (registry_map.get(doc_id) or {}).get("hieu_luc") or {}
    if not hl:
        return [f'<div class="hieu-luc hieu-luc--thieu" data-tinh-trang="">Chưa có thẻ hiệu lực trong thư viện cho {doc_id}.</div>', ""]
    tt = (hl.get("tinh_trang") or "").strip()
    lop, nhan = NHAN_TINH_TRANG.get(tt, ("chua-ro", "Chưa kiểm tra tình trạng"))
    dong = [f'<div class="hieu-luc hieu-luc--{lop}" data-tinh-trang="{tt}" data-ngay-kiem-tra="{hl.get("ngay_kiem_tra", "")}">',
            f'<span class="hieu-luc__nhan">{nhan}</span>']
    muc = [("Ban hành", ngay_vn(hl.get("ngay_ban_hanh", ""))), ("Hiệu lực", ngay_vn(hl.get("ngay_hieu_luc", ""))),
           ("Hết hiệu lực", ngay_vn(hl.get("ngay_het_hieu_luc", ""))), ("Kiểm tra tình trạng", ngay_vn(hl.get("ngay_kiem_tra", ""))),
           ("Bậc nguồn", hl.get("bac_nguon", ""))]
    dong.append(span_tai_ngay_xem(doc_id, "p"))
    dong.append("<ul>" + "".join(f"<li><b>{k}:</b> {v}</li>" for k, v in muc if v) + "</ul>")
    if hl.get("du_kien"):
        dong.append(f'<p class="hieu-luc__du-kien"><b>Dự kiến</b> (mức tin cậy {hl.get("du_kien_tin_cay") or "chưa rõ"}, ghi {ngay_vn(hl.get("du_kien_ngay_ghi", ""))}; không dùng làm căn cứ): '
                    f'{hl["du_kien"]} <i>Nguồn: {hl.get("du_kien_nguon", "")}</i></p>')
    dong.append("</div>")
    return ["\n".join(dong), ""]


def render_doc(doc_data: dict, citation_map, backlink_map, registry_map, sua_doi_map: dict | None = None,
               nut_co_that=None, bai_bo_map: dict | None = None, cac_the: dict | None = None,
               rieng_map: dict | None = None) -> str:
    doc_id = doc_data["doc_id"]
    title = doc_data.get("title", doc_id)
    doc_type = doc_data.get("type", "")
    number = doc_data.get("official_number", "")

    lines = [
        f'<meta name="doc-id" content="{doc_id}">',
        f'<meta name="doc-title" content="{title}">',
        # v2.1 §12: VB = heading "#", anchor via attr_list; id = ids.to_anchor(doc_id)
        f"# {title} {{: #{ids.to_anchor(doc_id)} }}",
        "",
        f"> **Số:** {number} &nbsp;|&nbsp; **Loại:** {doc_type}",
        "",
        *render_hieu_luc(doc_id, registry_map),
        render_a3.nut_cong_cu(),
        "",
        "---",
        "",
    ]

    for node in doc_data.get("nodes", []):
        node_lines = render_node_recursive(node, doc_id, citation_map, backlink_map, registry_map,
                                           sua_doi_map=sua_doi_map, nut_co_that=nut_co_that,
                                           bai_bo_map=bai_bo_map, cac_the=cac_the, rieng_map=rieng_map)
        lines.extend(node_lines)
        lines.append("")

    return "\n".join(lines)


def clean_plain_text(text: str) -> str:
    if not text:
        return ""
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def collect_node_plain_text(node: dict) -> list:
    texts = []
    for b in node.get("blocks", []):
        kind = b.get("kind")
        if kind == "para":
            t = clean_plain_text(b.get("text", ""))
            if t:
                texts.append(t)
        elif kind == "table":
            for r in b.get("rows", []):
                for cell in r.get("cells", []):
                    for cb in cell.get("blocks", []):
                        t = clean_plain_text(cb.get("text", ""))
                        if t:
                            texts.append(t)
    for child in node.get("children", []):
        texts.extend(collect_node_plain_text(child))
    return texts


TU_LOAI_VAN_BAN = {"LUAT": "Luật", "NGHI_DINH": "Nghị định", "THONG_TU": "Thông tư", "NGHI_QUYET": "Nghị quyết",
                    "QUYET_DINH": "Quyết định"}
TAT_LOAI_VAN_BAN = {"LUAT": "Luật", "NGHI_DINH": "NĐ", "THONG_TU": "TT", "NGHI_QUYET": "NQ", "QUYET_DINH": "QĐ"}


def bang_van_ban(registry: dict, doc_ids: list[str]) -> list[dict]:
    """Đ2 (rà soát 08/11/2026): bảng tên các văn bản có trong chỉ mục, sinh từ registry (thẻ + bi_danh.json),
    để trợ lý chat ghi nhãn nguồn và nhận tên văn bản trong câu hỏi — không ghi tay trong legal_ai.js.

    Mỗi dòng: doc_id, nhan ("<tên> (<số hiệu>)"), ten (tên văn bản), ten_goi (các cách gọi: tên, tên gọi tắt,
    bí danh, số hiệu, "<loại> [số] <số hiệu>", "<loại> [số] <số/năm>", "<tên> [năm] <năm>" với tên ngắn).
    Văn bản có trong chỉ mục mà thiếu ở registry hoặc thiếu tên, số hiệu → báo lỗi (không sinh nhãn rỗng).
    Sau các văn bản của chỉ mục là các văn bản khác của registry (chưa nạp vào chỉ mục), mang "ngoai": true —
    trợ lý chỉ dùng để khỏi nhận nhầm một văn bản ngoài chỉ mục thành văn bản có tên gần giống trong chỉ mục."""
    theo_ma = {d["doc_id"]: d for d in registry.get("documents", [])}
    # K5b: điểm cộng thứ tự ưu tiên của ô tìm Ctrl+K lấy từ data/config/uu_tien_tim.json (không ghi cứng trong JS)
    tep_uu_tien = BASE_DIR / "data" / "config" / "uu_tien_tim.json"
    diem_cong = load_json(tep_uu_tien).get("diem_cong", {}) if tep_uu_tien.exists() else {}
    ra = []
    for doc_id in [*doc_ids, *sorted(m for m in theo_ma if m not in set(doc_ids))]:
        ngoai = doc_id not in doc_ids
        d = theo_ma.get(doc_id)
        if d is None:
            raise ValueError(f"bang_van_ban: {doc_id} có trong chỉ mục nhưng không có trong registry")
        ten = (d.get("title") or "").strip()
        so = (d.get("official_number") or d.get("number") or "").strip()
        if not ten or not so:
            if ngoai:
                continue
            raise ValueError(f"bang_van_ban: {doc_id} thiếu tên hoặc số hiệu trong registry")
        loai = TU_LOAI_VAN_BAN.get(d.get("type", ""), "")
        goi = [ten, *d.get("short_names", []), *d.get("aliases", []), so]
        m = re.match(r"^(\d+)/(\d{4})/", so)
        if loai:
            goi += [f"{loai} {so}", f"{loai} số {so}"]
            if m:
                goi += [f"{loai} {m.group(1)}/{m.group(2)}", f"{loai} số {m.group(1)}/{m.group(2)}"]
        if m and len(ten) <= 60:
            goi += [f"{ten} {m.group(2)}", f"{ten} năm {m.group(2)}"]
        ten_goi = []
        for g in goi:
            g = g.strip()
            if g and g not in ten_goi:
                ten_goi.append(g)
        # N2 (K3b): nhãn ngắn cho ô tìm Ctrl+K — thay nhãn ghi cứng 3 văn bản Project 7 trong legal_search.js
        nhan_ngan = (f"{TAT_LOAI_VAN_BAN.get(d.get('type', ''), loai or '')} {int(m.group(1))}/{m.group(2)}".strip()
                     if m else so)
        ra.append({"doc_id": doc_id, "nhan": f"{ten} ({so})", "nhan_ngan": nhan_ngan, "ten": ten, "ten_goi": ten_goi,
                   **({"ngoai": True} if ngoai else {}),
                   **({"diem_cong": diem_cong[doc_id]} if diem_cong.get(doc_id) else {})})
    return ra


def generate_search_index(data_docs_dir: Path, output_file: Path, registry: dict | None = None):
    """
    Generate docs/js/search_index.js with window.__SEARCH_INDEX__ = { "docs": [...], "van_ban": [...] }
    for genuine offline full-text search on file:// protocol. "van_ban": bảng tên văn bản (bang_van_ban).
    """
    if registry is None:
        registry = load_json(REGISTRY_FILE)
    search_docs = []
    ma_van_ban = []

    # 1. Portal index entry
    search_docs.append({
        "location": "index.html",
        "doc_id": "PORTAL",
        "title": "Cổng Tra cứu Pháp lý Offline",
        "text": "Hệ thống tra cứu nội tuyến các văn bản pháp luật đầu tư. Luật Đầu tư số 143/2025/QH15, Nghị định số 96/2026/NĐ-CP, Thông tư số 55/2026/TT-BTC."
    })

    for doc_file in sorted(data_docs_dir.glob("*.json")):
        doc_data = load_json(doc_file)
        doc_id = doc_data["doc_id"]
        field = doc_data.get("field", "luat-dau-tu")
        title = doc_data.get("title", doc_id)
        doc_type = doc_data.get("type", "")
        number = doc_data.get("official_number", "")
        ma_van_ban.append(doc_id)

        # Document root entry
        search_docs.append({
            "location": f"{field}/{doc_id}.html",
            "doc_id": doc_id,
            "title": f"{title} ({number})" if number else title,
            "text": f"{doc_type} số {number}: {title}"
        })

        def process_node(node):
            t = node.get("type")
            anchor = node.get("anchor", "")
            node_title = node.get("title", "").strip()

            if t == "ARTICLE":
                art_text = " ".join(collect_node_plain_text(node))
                search_docs.append({
                    "location": f"{field}/{doc_id}.html#{anchor}",
                    "doc_id": doc_id,
                    "title": node_title,
                    "text": art_text
                })
            elif t == "CHAPTER":
                ch_prefix = ""
                for b in node.get("blocks", [])[:1]:
                    if b.get("kind") == "para":
                        ch_prefix = b.get("text", "").strip()
                display = f"{ch_prefix} — {node_title}" if ch_prefix and node_title else (node_title or ch_prefix)
                # B5 (K3b): mục Chương chỉ giữ tiêu đề — chữ đã có ở mục từng Điều (trước: 1.500 ký tự đầu, ~97% trùng)
                search_docs.append({
                    "location": f"{field}/{doc_id}.html#{anchor}",
                    "doc_id": doc_id,
                    "title": display,
                    "text": ""
                })
            elif t == "DOAN":
                doan_text = " ".join(collect_node_plain_text(node))
                if doan_text.strip():
                    search_docs.append({
                        "location": f"{field}/{doc_id}.html#{anchor}",
                        "doc_id": doc_id,
                        "title": f"{number or title} — đoạn {node.get('number')}",
                        "text": doan_text
                    })
            elif t == "SECTION":
                # B5 (K3b): chỉ giữ tiêu đề; nút Mục không có trường title thì lấy đoạn đầu như dòng tiêu đề trên trang
                # (trước: 93/125 mục có tiêu đề chỉ là "Mục ")
                ten_muc = node_title
                if not ten_muc:
                    for b in node.get("blocks", [])[:2]:
                        if b.get("kind") == "para" and b.get("text", "").strip():
                            ten_muc = b["text"].strip()
                            break
                sec_title = ten_muc if ten_muc.startswith("Mục") else f"Mục {ten_muc}".strip()
                search_docs.append({
                    "location": f"{field}/{doc_id}.html#{anchor}",
                    "doc_id": doc_id,
                    "title": sec_title,
                    "text": ""
                })
            elif t == "APPENDIX":
                disp = node_title
                if not disp and node.get("blocks"):
                    for b in node["blocks"][:1]:
                        disp = b.get("text", "").strip()
                app_text = " ".join(collect_node_plain_text(node))
                search_docs.append({
                    "location": f"{field}/{doc_id}.html#{anchor}",
                    "doc_id": doc_id,
                    "title": f"Phụ lục: {disp or anchor}",
                    "text": app_text
                })

            for child in node.get("children", []):
                process_node(child)

        for n in doc_data.get("nodes", []):
            process_node(n)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {"docs": search_docs, "van_ban": bang_van_ban(registry, ma_van_ban)}
    js_content = f"window.__SEARCH_INDEX__ = {json.dumps(payload, ensure_ascii=False)};\n"
    output_file.write_text(js_content, encoding="utf-8")
    print(f"Generated search index with {len(search_docs)} entries at {output_file}")

    # Mirror to site/js if site/js exists
    site_js = BASE_DIR / "site" / "js" / "search_index.js"
    if site_js.parent.exists():
        site_js.write_text(js_content, encoding="utf-8")
        print(f"Mirrored search index to {site_js}")


def main():
    print("Loading data...")
    citations_data = load_json(CITATIONS_FILE)
    graph_data = load_json(GRAPH_FILE)
    registry_data = load_json(REGISTRY_FILE)
    registry_map = {doc["doc_id"]: doc for doc in registry_data.get("documents", [])}
    global REGISTRY
    REGISTRY = registry_data
    citation_map, backlink_map = build_maps(citations_data, graph_data)
    cac_the, hang_sua_doi = render_a3.nap_tu_thu_vien()
    # Khung cảnh báo sửa đổi trên trang Điều lấy từ bảng sửa đổi của thư viện (lỗi S1, 12/11/2026)
    sua_doi_map = lap_ban_do_sua_doi(hang_sua_doi)
    nut_co_that = render_a3.cac_nut_co_that(DATA_DOCS_DIR)
    # N1 (K3b): bảng tình trạng dùng chung — data/hieu_luc/bang_tinh_trang.json + docs/js/tinh_trang.js
    # L7: hiệu lực riêng từng điều, khoản (hieu-luc-rieng.yaml) vào bảng chung và dòng ghi tại nút trên trang
    bang = bang_tinh_trang.lap_bang(cac_the, hang_sua_doi, tra_cuu.CayNut(DATA_DOCS_DIR),
                                    rieng=bang_tinh_trang.nap_rieng(cac_the))
    bang_tinh_trang.ghi(bang)
    bai_bo_map = {m: [bang["hang"][i] for i in ds] for m, ds in bang["bai_bo_nut_chua"].items()}
    rieng_map = bang.get("hieu_luc_rieng") or {}
    # N2 (K3b): chỉ mục của ô «Tìm Điều» xuất thẳng từ KhoTim của tim_dieu.py (một lõi tìm) — docs/js/chi_muc_tim.js
    import tim_dieu
    kho_tim = tim_dieu.nap(BASE_DIR)
    if kho_tim.loi_hieu_luc:
        raise RuntimeError(f"không xuất được chỉ mục Tìm Điều (thiếu thư viện?): {kho_tim.loi_hieu_luc}")
    (DOCS_DIR / "js").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "js" / "chi_muc_tim.js").write_bytes(tim_dieu.noi_dung_chi_muc(
        tim_dieu.xuat_chi_muc(kho_tim, bang, tim_dieu.trang_van_ban(BASE_DIR))).encode("utf-8"))

    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    index_lines = [
        "# Cổng Tra cứu Pháp lý Offline",
        "",
        "Hệ thống tra cứu nội tuyến các văn bản pháp luật đầu tư.",
        "Các **liên kết xanh** đã được xác thực. Huy hiệu **\\[~\\]** là ứng viên chờ xác nhận. Dấu **⚠️** là dẫn chiếu cần xác minh. *Chữ nghiêng* là văn bản ngoài hệ thống.",
        "",
        *render_a3.dong_muc_luc_trang_chu(render_a3.gop_van_ban(registry_data, cac_the)),
        "## Danh sách văn bản",
        "",
    ]

    for doc_file in sorted(DATA_DOCS_DIR.glob("*.json")):
        doc_data = load_json(doc_file)
        doc_id = doc_data["doc_id"]
        field = doc_data.get("field", "luat")
        title = doc_data.get("title", doc_id)
        doc_type = doc_data.get("type", "")
        number = doc_data.get("official_number", "")
        stats = doc_data.get("ingest_stats", {})

        field_dir = DOCS_DIR / field
        field_dir.mkdir(parents=True, exist_ok=True)

        out_file = field_dir / f"{doc_id}.md"
        print(f"  Rendering {doc_id} ({stats.get('nodes_count', '?')} logical nodes)...")

        content = render_doc(doc_data, citation_map, backlink_map, registry_map, sua_doi_map, nut_co_that,
                             bai_bo_map, cac_the, rieng_map)
        out_file.write_text(content, encoding="utf-8")

        hl = (registry_map.get(doc_id) or {}).get("hieu_luc") or {}
        tt = (hl.get("tinh_trang") or "").strip()
        nhan = NHAN_TINH_TRANG.get(tt, ("chua-ro", "chưa kiểm tra tình trạng"))[1]
        # Câu mở 22: ngày kiểm tra mang data-ngay-kiem-tra để legal_a3.js nhắc khi quá 30 ngày (tính lúc xem)
        kiem = (f', <span class="ngay-kiem-tra" data-ngay-kiem-tra="{hl["ngay_kiem_tra"]}">kiểm tra {ngay_vn(hl["ngay_kiem_tra"])}</span>'
                if hl.get("ngay_kiem_tra") else ', <span class="ngay-kiem-tra" data-ngay-kiem-tra="">chưa ghi ngày kiểm tra</span>')
        index_lines.append(f"- **[{title}]({field}/{doc_id}.md)** — {doc_type} số {number} — *{nhan}*{kiem} "
                           f"{span_tai_ngay_xem(doc_id)}")

    (DOCS_DIR / "index.md").write_text("\n".join(index_lines), encoding="utf-8")

    print("Rendering A3 pages (Lịch hiệu lực, trang chủ đề)...")
    for p in render_a3.ghi_trang(DOCS_DIR, registry_data, citations_data, DATA_DOCS_DIR, cac_the, hang_sua_doi, bang):
        print(f"  {p.relative_to(BASE_DIR).as_posix()}")

    search_index_js = DOCS_DIR / "js" / "search_index.js"
    print("Generating search index...")
    generate_search_index(DATA_DOCS_DIR, search_index_js, registry_data)

    print("Done. Now run: .venv\\Scripts\\mkdocs.exe build")


if __name__ == "__main__":
    main()
