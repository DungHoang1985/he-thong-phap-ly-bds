"""Trích text thô ĐỘC LẬP với ingest.py (zipfile + lxml, đúng namespace).
Đã sửa: namespace đúng '.../2006/main'; DOCX là zip; w:tab/w:br xử lý.
"""
import difflib, unicodedata, zipfile
from lxml import etree

# Namespace CHÍNH XÁC của WordprocessingML
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = s.replace("\u00a0", " ").replace("\u200b", "").replace("\u00ad", "")
    return " ".join(s.split())


def raw_paragraphs(docx_path: str) -> tuple[list[str], dict]:
    """Trả về (list text từng w:p không rỗng, dict cảnh báo).
    Bao gồm w:p trong ô bảng, đúng thứ tự trong document.xml.
    """
    with zipfile.ZipFile(docx_path) as z:
        xml_bytes = z.read("word/document.xml")
    root = etree.fromstring(xml_bytes)

    def co_chu(tag: str) -> int:
        return sum(1 for x in root.iter(tag) if any((t.text or "").strip() for t in x.iter(_w("t"))))

    warnings = {
        "textbox":       len(root.findall(f".//{_w('txbxContent')}")),
        "textbox_co_chu": co_chu(_w("txbxContent")),
        "deleted_runs":  len(root.findall(f".//{_w('delText')}")),
        "fallback":      len(root.findall(f".//{{{MC_NS}}}Fallback")),
        "fallback_co_chu": co_chu(f"{{{MC_NS}}}Fallback"),
        "tables_total":  len(root.findall(f".//{_w('tbl')}")),  # đệ quy
        "drawings":      len(root.findall(f".//{_w('drawing')}")),
        "footnotes_ref": len(root.findall(f".//{_w('footnoteRef')}")),
    }

    out: list[str] = []
    for p in root.iter(_w("p")):
        if any(a.tag == f"{{{MC_NS}}}Fallback" for a in p.iterancestors()):
            continue
        parts: list[str] = []
        for el in p.iter():
            if el.tag == _w("t") and el.text:
                parts.append(el.text)
            elif el.tag in (_w("tab"), _w("br"), _w("cr")):
                parts.append(" ")
        text = norm_text("".join(parts))
        if text:
            out.append(text)
    return out, warnings


def raw_paragraphs_nhieu(cac_tep: list) -> tuple[list[str], dict]:
    """raw_paragraphs của văn bản nhiều phần: nối chữ đúng thứ tự phần, cộng các cảnh báo."""
    out: list[str] = []
    warnings: dict = {}
    for tep in cac_tep:
        doan, w = raw_paragraphs(str(tep))
        out += doan
        for k, v in w.items():
            warnings[k] = warnings.get(k, 0) + v
    return out, warnings


def diff_sequences(json_texts: list[str], raw_texts: list[str],
                   limit: int = 20) -> list[str]:
    if json_texts == raw_texts:
        return []
    return list(difflib.unified_diff(
        raw_texts, json_texts, fromfile="docx", tofile="json",
        lineterm="", n=1
    ))[:limit]
