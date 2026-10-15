"""scripts/ids.py
Nguon DUY NHAT cho ID/anchor/URL cua he thong Tra cuu Phap ly Offline.
Tuan thu nghiem ngat Implementation Plan v2.1 (Section 8) & PROJECT.md (Section 147).
"""

from __future__ import annotations

from collections import Counter
import posixpath
import re
from typing import Any

# ==============================================================================
# 1. BANG CHU CAI TIENG VIET PHAP LY CHO PHAN CAP DIEM (POINT)
# ==============================================================================
# Dung 23 chu cai tieng Viet phap ly theo Luat Ban hanh VBQPPL:
# a b c d đ e g h i k l m n o p q r s t u v x y
# Loai tru hoan toan: f, j, w, z.
# Vi tri chu 'đ' bat buoc dung sau 'd' (index 3) va truoc 'e' (index 5).
POINT_LETTERS: str = "abcdđeghiklmnopqrstuvxy"
assert len(POINT_LETTERS) == 23 and len(set(POINT_LETTERS)) == 23, "POINT_LETTERS must contain exactly 23 unique characters"


def point_slug(letter: str) -> str:
    """Chuyen doi chu cai Diem sang slug ASCII an toan.
    'đ' -> 'dd' (dung trong Canonical ID va HTML Anchor de dam bao tinh an toan URL).
    """
    if not letter:
        return ""
    clean = str(letter).strip().lower()
    return "dd" if clean == "đ" else clean


def expected_next_point(prev: str | None) -> str | None:
    """Tra ve chu cai Diem ke tiep hop le theo thu tu 23 chu cai.
    Neu prev la None -> tra ve chu dau tien ('a').
    Neu prev la chu cuoi cung ('y') -> tra ve None.
    Neu prev khong thuoc 23 chu cai -> nem loi ValueError.
    """
    if prev is None:
        return POINT_LETTERS[0]
    if not isinstance(prev, str):
        raise ValueError(f"Invalid point letter: {prev!r}")
    clean = prev.strip().lower()
    if len(clean) != 1 or clean not in POINT_LETTERS:
        raise ValueError(f"Invalid point letter: {prev!r}")
    idx = POINT_LETTERS.index(clean) + 1
    return POINT_LETTERS[idx] if idx < len(POINT_LETTERS) else None


# ==============================================================================
# 2. SINH DINH DANH PHAP LY (CANONICAL ID & ANCHOR)
# ==============================================================================

def make_id(doc_id: str, *segments: str) -> str:
    """Ham sinh Canonical ID co ban theo Plan v2.1 Section 8.
    Noi doc_id va cac phan doan con bang ky tu phan tach chuan '::'.
    """
    cleaned_segments = [str(s).strip().strip(":") for s in segments if s is not None and str(s).strip().strip(":")]
    if not cleaned_segments:
        return doc_id
    return "::".join([doc_id, *cleaned_segments])


def make_canonical_id(
    doc_id: str,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
    *extra_segments: str,
) -> str:
    """Sinh Canonical ID quy chuan theo hop dong PROJECT.md §147 va Plan v2.1.
    
    Ho tro ca 2 cach goi:
    1. Keyword arguments:
       make_canonical_id("L143-2025", article="12", clause="4", point="a")
       -> "L143-2025::D12::K4::P-a"
       make_canonical_id("L143-2025", article="12", clause="4", point="đ")
       -> "L143-2025::D12::K4::P-dd"
    2. Positional segments (hoac mix):
       make_canonical_id("L143-2025", "CH-I") -> "L143-2025::CH-I"
    """
    segments: list[str] = []

    if article is not None and str(article).strip():
        art = str(article).strip()
        if art.lower().startswith("dieu-"):
            art = "D" + art[5:]
        elif art.lower().startswith("d") and len(art) > 1 and (art[1].isdigit() or art[1:] in ("PRE", "TRL")):
            art = "D" + art[1:]
        elif not art.startswith("D") and not art.startswith("CH-") and not art.startswith("SEC-") and not art.startswith("PL-") and art not in ("PRE", "TRL"):
            art = f"D{art}"
        segments.append(art)

    if clause is not None and str(clause).strip():
        cls_val = str(clause).strip()
        if cls_val.lower().startswith("khoan-"):
            cls_val = "K" + cls_val[6:]
        elif cls_val.lower().startswith("k") and len(cls_val) > 1 and cls_val[1].isdigit():
            cls_val = "K" + cls_val[1:]
        elif not cls_val.startswith("K"):
            cls_val = f"K{cls_val}"
        segments.append(cls_val)

    if point is not None and str(point).strip():
        pt_val = str(point).strip()
        if pt_val.lower().startswith("diem-"):
            pt_val = pt_val[5:]
        elif pt_val.lower().startswith("p-"):
            pt_val = pt_val[2:]
        pt_slug = point_slug(pt_val)
        segments.append(f"P-{pt_slug}")

    if extra_segments:
        segments.extend(extra_segments)

    return make_id(doc_id, *segments)


def to_anchor(canonical_id: str) -> str:
    r"""Ham DUY NHAT chuyen Canonical ID -> HTML Anchor ID (Plan v2.1 §8).
    - Thay the dau phan tach '::' bang '-'
    - Moi ky tu khong thuoc [A-Za-z0-9\-] duoc thay the thanh '_' (sanitization)
    """
    return re.sub(r"[^A-Za-z0-9\-]", "_", canonical_id.replace("::", "-"))


def make_anchor(
    doc_id: str,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
    *extra_segments: str,
) -> str:
    """Sinh HTML Anchor tuong ung voi Canonical ID (PROJECT.md §150).
    Neu doc_id chua san dau '::' va khong co tham so nao khac, goi truc tiep to_anchor(doc_id).
    """
    if "::" in doc_id and article is None and clause is None and point is None and not extra_segments:
        return to_anchor(doc_id)
    canonical_id = make_canonical_id(doc_id, article, clause, point, *extra_segments)
    return to_anchor(canonical_id)


# ==============================================================================
# 3. PHAN TICH NGUOC DINH DANH (PARSERS)
# ==============================================================================

_RE_TABLE = re.compile(r"^T(\d+)$", re.IGNORECASE)
_RE_ARTICLE = re.compile(r"^(?:dieu-|D)(.+)$", re.IGNORECASE)
_RE_CLAUSE = re.compile(r"^(?:khoan-|K)(.+)$", re.IGNORECASE)
_RE_POINT = re.compile(r"^(?:diem-|P-)(.+)$", re.IGNORECASE)

_ANCHOR_TAG_PATTERN = re.compile(
    r"-(CH-[IVXLCDM]+|SEC-\d+|D\d+[a-z]?|dieu-\d+[a-z]?|K\d+|khoan-\d+|P-[a-z0-9đ]+|diem-[a-z0-9đ]+|PL-[IVXLCDM\d]+|FM-[A-Za-z0-9_]+|T\d+|PRE|TRL)(?=-|$)",
    re.IGNORECASE
)


def parse_canonical_id(canonical_id: str) -> dict[str, Any]:
    """Phan tich Canonical ID thanh dictionary cau truc chi tiet (PROJECT.md §151).
    Vi du: 'L143-2025::D12::K4::P-a' ->
    {
        'doc_id': 'L143-2025', 'article': '12', 'clause': '4', 'point': 'a',
        'point_slug': 'a', 'type': 'POINT', 'segments': ['D12', 'K4', 'P-a']
    }
    """
    parts = canonical_id.split("::")
    doc_id = parts[0]
    res: dict[str, Any] = {
        "doc_id": doc_id,
        "chapter": None,
        "section": None,
        "article": None,
        "clause": None,
        "point": None,
        "point_slug": None,
        "appendix": None,
        "form": None,
        "table": None,
        "type": "DOCUMENT",
        "segments": parts[1:],
    }

    for seg in parts[1:]:
        seg_upper = seg.upper()
        if seg_upper == "PRE":
            res["type"] = "PREAMBLE"
        elif seg_upper == "TRL":
            res["type"] = "TRAILER"
        elif seg_upper.startswith("CH-"):
            res["chapter"] = seg[3:]
            res["type"] = "CHAPTER"
        elif seg_upper.startswith("SEC-"):
            res["section"] = seg[4:]
            res["type"] = "SECTION"
        elif seg_upper.startswith("PL-"):
            res["appendix"] = seg[3:]
            res["type"] = "APPENDIX"
        elif seg_upper.startswith("FM-"):
            res["form"] = seg[3:]
            res["type"] = "FORM"
        elif m := _RE_TABLE.match(seg):
            res["table"] = m.group(1)
            res["type"] = "TABLE"
        elif m := _RE_ARTICLE.match(seg):
            res["article"] = m.group(1)
            res["type"] = "ARTICLE"
        elif m := _RE_CLAUSE.match(seg):
            res["clause"] = m.group(1)
            res["type"] = "CLAUSE"
        elif m := _RE_POINT.match(seg):
            p_val = m.group(1)
            p_clean = "đ" if p_val.lower() == "dd" else p_val
            res["point"] = p_clean
            res["point_slug"] = point_slug(p_clean)
            res["type"] = "POINT"

    return res


def parse_anchor(anchor: str) -> dict[str, Any]:
    """Phan tich HTML Anchor ID nguoc ve dictionary cau truc (PROJECT.md §152).
    Xu ly an toan cho ca cac doc_id co dau '-' (nhu L143-2025, ND96-2026, TT55-2026).
    """
    res: dict[str, Any] = {
        "doc_id": None,
        "chapter": None,
        "section": None,
        "article": None,
        "clause": None,
        "point": None,
        "point_slug": None,
        "appendix": None,
        "form": None,
        "table": None,
        "type": "DOCUMENT",
        "raw_anchor": anchor,
    }

    matches = list(_ANCHOR_TAG_PATTERN.finditer(anchor))
    if not matches:
        res["doc_id"] = anchor
        return res

    first_start = matches[0].start()
    res["doc_id"] = anchor[:first_start]

    for m in matches:
        tag = m.group(1)
        tag_upper = tag.upper()
        if tag_upper == "PRE":
            res["type"] = "PREAMBLE"
        elif tag_upper == "TRL":
            res["type"] = "TRAILER"
        elif tag_upper.startswith("CH-"):
            res["chapter"] = tag[3:]
            res["type"] = "CHAPTER"
        elif tag_upper.startswith("SEC-"):
            res["section"] = tag[4:]
            res["type"] = "SECTION"
        elif tag_upper.startswith("PL-"):
            res["appendix"] = tag[3:]
            res["type"] = "APPENDIX"
        elif tag_upper.startswith("FM-"):
            res["form"] = tag[3:]
            res["type"] = "FORM"
        elif m_t := _RE_TABLE.match(tag):
            res["table"] = m_t.group(1)
            res["type"] = "TABLE"
        elif m_a := _RE_ARTICLE.match(tag):
            res["article"] = m_a.group(1)
            res["type"] = "ARTICLE"
        elif m_c := _RE_CLAUSE.match(tag):
            res["clause"] = m_c.group(1)
            res["type"] = "CLAUSE"
        elif m_p := _RE_POINT.match(tag):
            p_val = m_p.group(1)
            p_clean = "đ" if p_val.lower() == "dd" else p_val
            res["point"] = p_clean
            res["point_slug"] = point_slug(p_clean)
            res["type"] = "POINT"

    return res


# ==============================================================================
# 4. KIEM THA TINH DUY NHAT (UNIQUENESS ASSERTION)
# ==============================================================================

def assert_unique(canonical_ids: list[str]) -> None:
    """Kiem tra tinh duy nhat cua danh sach Canonical ID va Anchor (Plan v2.1 §8).
    Do phuc tap O(n).
    Neu phat hien Canonical ID trung nhau hoac Anchor Collision -> nem loi ValueError FATAL.
    Chuyen sang list truoc de tranh loi Generator Exhaustion (khi truyen generator/iterator).
    """
    id_list = list(canonical_ids)
    dupes = [i for i, n in Counter(id_list).items() if n > 1]
    if dupes:
        raise ValueError(f"Duplicate canonical ID detected: {dupes[:10]}")

    seen: dict[str, str] = {}
    for cid in id_list:
        a = to_anchor(cid)
        if a in seen and seen[a] != cid:
            raise ValueError(f"Anchor collision detected: {cid!r} vs {seen[a]!r} -> '{a}'")
        seen[a] = cid


# ==============================================================================
# 5. SINH DUONG DAN TUONG DOI (URL BUILDER)
# ==============================================================================

def url_for(
    target_id: str,
    from_doc_id: str | None = None,
    registry: dict | None = None,
    current_doc_id: str | None = None,
) -> str:
    """Tao relative URL an toan giua cac van ban (Plan v2.1 §8 & PROJECT.md §153).
    - Luon tra ve URL tro toi file .html (output), tuyet doi KHONG tra ve .md (source).
    - Cung van ban: tra ve '#anchor'.
    - Khac van ban: tinh posixpath.relpath dua tren duong dan 'path' trong registry.
    """
    if from_doc_id is None and current_doc_id is not None:
        from_doc_id = current_doc_id

    target_doc = target_id.split("::")[0]
    anchor = to_anchor(target_id)

    # 1. Dan chieu trong cung mot van ban:
    if from_doc_id is None or target_doc == from_doc_id:
        return f"#{anchor}"

    # 2. Dan chieu lien van ban co registry:
    if registry is not None:
        reg_map = registry
        # Tu dong ho tro ca raw JSON format {"documents": [...]}
        if "documents" in registry and isinstance(registry["documents"], list):
            reg_map = {d["doc_id"]: d for d in registry["documents"] if "doc_id" in d}

        if from_doc_id in reg_map and target_doc in reg_map:
            src_path = str(reg_map[from_doc_id].get("path", f"{from_doc_id}.html")).replace("\\", "/")
            target_path = str(reg_map[target_doc].get("path", f"{target_doc}.html")).replace("\\", "/")
            src_dir = posixpath.dirname(src_path) or "."
            rel = posixpath.relpath(target_path, start=src_dir)
            if rel.endswith(".md"):
                rel = rel[:-3] + ".html"
            return f"{rel}#{anchor}"

    # 3. Fallback mac dinh khi cung thu muc output:
    return f"{target_doc}.html#{anchor}"
