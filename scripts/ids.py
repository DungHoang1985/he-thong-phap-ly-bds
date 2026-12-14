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
       make_canonical_id("L143-2025-QH15", article="12", clause="4", point="a")
       -> "L143-2025-QH15::D12::K4::P-a"
       make_canonical_id("L143-2025-QH15", article="12", clause="4", point="đ")
       -> "L143-2025-QH15::D12::K4::P-dd"
    2. Positional segments (hoac mix):
       make_canonical_id("L143-2025-QH15", "CH-I") -> "L143-2025-QH15::CH-I"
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
    r"-(CH-[IVXLCDM]+|SEC-\d+|D\d+[a-z]?|dieu-\d+[a-z]?|K\d+|khoan-\d+|P-[a-z0-9đ]+|diem-[a-z0-9đ]+|PL-[IVXLCDM\d]+|FM-[A-Za-z0-9_]+|T\d+|PA-\d+|PRE|TRL)(?=-|$)",
    re.IGNORECASE
)


def parse_canonical_id(canonical_id: str) -> dict[str, Any]:
    """Phan tich Canonical ID thanh dictionary cau truc chi tiet (PROJECT.md §151).
    Vi du: 'L143-2025-QH15::D12::K4::P-a' ->
    {
        'doc_id': 'L143-2025-QH15', 'article': '12', 'clause': '4', 'point': 'a',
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
        "paragraph": None,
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
        elif seg_upper.startswith("PA-"):
            res["paragraph"] = seg[3:]
            res["type"] = "DOAN"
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
    Xu ly an toan cho ca cac doc_id co dau '-' (nhu L143-2025-QH15, ND96-2026-CP, TT55-2026-BTC).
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
        "paragraph": None,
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
        elif tag_upper.startswith("PA-"):
            res["paragraph"] = tag[3:]
            res["type"] = "DOAN"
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


# ==============================================================================
# 6. MÃ VĂN BẢN THEO QUY TẮC K1 (KHO-02 mục 14): số hiệu ↔ doc_id ↔ thư mục
# ==============================================================================
# Hàm DUY NHẤT của hệ thống đổi giữa số hiệu văn bản, mã văn bản (doc_id) và tên thư mục
# trong thư viện D:\CLAUDE\van-ban-phap-luat. Khi hàm và thẻ văn bản khác nhau, thẻ là căn cứ
# (kiểm thử tests/test_ids.py đối chiếu với mọi thẻ).
#
#   doc_id  = <mã loại><số>-<năm>-<ký hiệu cơ quan>[-<mã tỉnh>]     L143-2025-QH15, ND96-2026-CP
#   thư mục = số hiệu đổi "/" thành "-", bỏ dấu                     143-2025-QH15, 96-2026-ND-CP
#
# Ký hiệu cơ quan lấy đúng từ số hiệu: bỏ phần trùng mã loại, bỏ dấu, viết hoa. Không lập bảng mã bộ.

import unicodedata

MA_LOAI: dict[str, str] = {
    "Luật": "L", "Bộ luật": "BL", "Nghị quyết": "NQ", "Pháp lệnh": "PL", "Nghị định": "ND",
    "Quyết định": "QD", "Thông tư": "TT", "Thông tư liên tịch": "TTLT", "Chỉ thị": "CT",
    "Công văn": "CV", "Thông báo": "TB", "Hướng dẫn": "HD", "Văn bản hợp nhất": "VBHN",
}
MA_TINH: dict[str, str] = {
    "Hà Nội": "HN", "Hải Phòng": "HP", "Quảng Trị": "QT", "Đồng Nai": "DNAI",
    "Cần Thơ": "CT", "Cà Mau": "CM", "Thành phố Hồ Chí Minh": "HCM",
}
# Đợt đổi một lần ở GĐ2a (KHO-02 mục 14, ngoại lệ duy nhất): mã kiểu cũ của Project 7 → mã K1.
# Chỉ scripts/doi_ma.py đọc bảng này; không dùng ở chỗ khác. [giữ mã cũ]
MA_CU: dict[str, str] = {
    "L143-2025": "L143-2025-QH15",
    "ND96-2026": "ND96-2026-CP",
    "TT55-2026": "TT55-2026-BTC",
    "L61-2020": "L61-2020-QH14",
    "LDTC": "L39-2019-QH14",
    "LDN-2020": "L59-2020-QH14",
    "LKDBDS-2023": "L29-2023-QH15",
    "ND31-2021": "ND31-2021-CP",
    "ND19-2025": "ND19-2025-CP",
    "ND19-2026": "ND19-2026-CP",
    "ND239-2025": "ND239-2025-CP",
    "TT03-2021": "TT03-2021-BKHDT",
    "TT25-2023": "TT25-2023-BKHDT",
    "TT06-2025": "TT06-2025-BKHDT",
}  # [hết giữ mã cũ]
_RE_DOC_ID = re.compile(r"^(L|BL|NQ|PL|ND|QD|TT|TTLT|CT|CV|TB|HD|VBHN)(\d+)-(\d{4})-([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*?)(?:-(" + "|".join(sorted(set(MA_TINH.values()), key=len, reverse=True)) + r"))?(?:-(\d+))?$")
_RE_SO_HIEU = re.compile(r"^\s*(\d+[A-Za-z]?)\s*/\s*(?:(\d{4})\s*/\s*)?([^/\s]+)\s*$")
_KY_HIEU_KHONG_CHEN_LOAI = ("QH",)  # Luật, Nghị quyết của Quốc hội: số hiệu không mang mã loại


def bo_dau(s: str) -> str:
    """Bỏ dấu tiếng Việt, 'Đ/đ' → 'D/d'. Dùng cho ký hiệu cơ quan và tên thư mục."""
    s = str(s).replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def phan_tich_so_hieu(so_hieu: str) -> dict[str, str | None]:
    """'96/2026/NĐ-CP' → {'so': '96', 'nam': '2026', 'ky_hieu': 'NĐ-CP'}; công văn '1234/BXD-QLN' → nam None."""
    m = _RE_SO_HIEU.match(str(so_hieu))
    if not m:
        raise ValueError(f"Số hiệu không đúng dạng <số>/<năm>/<ký hiệu>: {so_hieu!r}")
    return {"so": m.group(1), "nam": m.group(2), "ky_hieu": m.group(3)}


def ky_hieu_co_quan(ky_hieu: str, ma_loai: str) -> str:
    """'NĐ-CP' + 'ND' → 'CP'; 'TT-BKHĐT' → 'BKHDT'; 'QĐ-TTg' → 'TTG'; 'QH15' → 'QH15'; 'BXD-QLN' (CV) → 'BXD-QLN'."""
    phan = [bo_dau(p).upper() for p in ky_hieu.split("-") if p]
    con = [p for p in phan if p != ma_loai]
    if not con:
        raise ValueError(f"Ký hiệu {ky_hieu!r} không có cơ quan ban hành")
    return "-".join(con)


def ma_loai_tu_loai(loai: str) -> str:
    try:
        return MA_LOAI[str(loai).strip()]
    except KeyError:
        raise ValueError(f"Loại văn bản chưa có mã (thêm qua phiếu): {loai!r}") from None


def ma_tinh_tu_dia_gioi(dia_gioi: str | None) -> str | None:
    dg = (dia_gioi or "toàn quốc").strip()
    if dg.lower() == "toàn quốc":
        return None
    try:
        return MA_TINH[dg]
    except KeyError:
        raise ValueError(f"Tỉnh chưa có mã (thêm qua phiếu): {dia_gioi!r}") from None


def doc_id_tu_so_hieu(so_hieu: str, loai: str, dia_gioi: str | None = "toàn quốc",
                      nam_ban_hanh: str | None = None, hau_to: str | None = None) -> str:
    """Số hiệu + loại (+ địa giới) → doc_id theo K1.
    ('143/2025/QH15', 'Luật') → 'L143-2025-QH15'; ('12/2026/QĐ-UBND', 'Quyết định', 'Hà Nội') → 'QD12-2026-UBND-HN'.
    Công văn không có năm trong số hiệu: dùng nam_ban_hanh ('YYYY' hoặc 'YYYY-MM-DD').
    hau_to: '-2', '-3' khi trùng mã (hiếm)."""
    ml = ma_loai_tu_loai(loai)
    p = phan_tich_so_hieu(so_hieu)
    nam = p["nam"] or (str(nam_ban_hanh)[:4] if nam_ban_hanh else None)
    if not nam or not re.fullmatch(r"\d{4}", nam):
        raise ValueError(f"Thiếu năm cho số hiệu {so_hieu!r} (cần nam_ban_hanh)")
    doc_id = f"{ml}{p['so']}-{nam}-{ky_hieu_co_quan(p['ky_hieu'], ml)}"
    mt = ma_tinh_tu_dia_gioi(dia_gioi)
    if mt:
        doc_id += f"-{mt}"
    if hau_to:
        doc_id += f"-{int(hau_to)}"
    kiem_doc_id(doc_id)
    return doc_id


def thu_muc_tu_so_hieu(so_hieu: str, nam_ban_hanh: str | None = None) -> str:
    """'96/2026/NĐ-CP' → '96-2026-ND-CP'; '1234/BXD-QLN' + 2026 → '1234-2026-BXD-QLN'."""
    p = phan_tich_so_hieu(so_hieu)
    nam = p["nam"] or (str(nam_ban_hanh)[:4] if nam_ban_hanh else None)
    if not nam:
        raise ValueError(f"Thiếu năm cho số hiệu {so_hieu!r} (cần nam_ban_hanh)")
    return bo_dau(f"{p['so']}-{nam}-{p['ky_hieu']}").upper()


def kiem_doc_id(doc_id: str) -> re.Match:
    """Ném ValueError khi doc_id không theo quy tắc K1."""
    m = _RE_DOC_ID.match(str(doc_id))
    if not m:
        raise ValueError(f"doc_id không theo quy tắc K1 <loại><số>-<năm>-<cơ quan>[-<tỉnh>]: {doc_id!r}")
    return m


def la_doc_id_hop_le(doc_id: str) -> bool:
    return _RE_DOC_ID.match(str(doc_id)) is not None


def phan_tich_doc_id(doc_id: str) -> dict[str, str | None]:
    """'QD12-2026-UBND-HN' → {'ma_loai': 'QD', 'so': '12', 'nam': '2026', 'co_quan': 'UBND', 'ma_tinh': 'HN', 'hau_to': None}."""
    m = kiem_doc_id(doc_id)
    return {"ma_loai": m.group(1), "so": m.group(2), "nam": m.group(3), "co_quan": m.group(4),
            "ma_tinh": m.group(5), "hau_to": m.group(6)}


def thu_muc_tu_doc_id(doc_id: str) -> str:
    """'ND96-2026-CP' → '96-2026-ND-CP'; 'L143-2025-QH15' → '143-2025-QH15'; 'QD12-2026-UBND-HN' → '12-2026-QD-UBND'.
    Ký hiệu bắt đầu bằng QH (văn bản của Quốc hội) không chèn mã loại; công văn (CV) cũng không."""
    p = phan_tich_doc_id(doc_id)
    cq = p["co_quan"]
    if cq.startswith(_KY_HIEU_KHONG_CHEN_LOAI) or p["ma_loai"] == "CV":
        ky_hieu = cq
    else:
        ky_hieu = f"{p['ma_loai']}-{cq}"
    return f"{p['so']}-{p['nam']}-{ky_hieu}"


def doc_id_tu_the(the: dict[str, Any]) -> str:
    """doc_id tính từ các trường của thẻ văn bản (so_hieu, loai, dia_gioi, ngay_ban_hanh)."""
    return doc_id_tu_so_hieu(the["so_hieu"], the["loai"], the.get("dia_gioi") or "toàn quốc",
                             the.get("ngay_ban_hanh") or None)


def nhan_nut(canonical_id: str) -> str:
    """Phần vị trí của mã chuẩn bằng lời thường (câu mở 14, GĐ2b):
    'ND96-2026-CP::D25::K2::P-a' → 'Điều 25 khoản 2 điểm a'; 'TT55-2026-BTC::PL-I::FM-I_1_8' →
    'Phụ lục I, Mẫu I.1.8'; '…::TRL' → 'Phần cuối'. Chỉ mã văn bản thì trả 'Cả văn bản'."""
    phan = canonical_id.split("::")[1:]
    loi: list[str] = []
    for p in phan:
        if re.fullmatch(r"D\d+[a-z]?", p):
            loi.append(f"Điều {p[1:]}")
        elif re.fullmatch(r"K\d+[a-z]?", p):
            loi.append(f"khoản {p[1:]}")
        elif p.startswith("P-"):
            loi.append(f"điểm {'đ' if p[2:] == 'dd' else p[2:]}")
        elif p.startswith("CH-"):
            loi.append(f"Chương {p[3:]}")
        elif p.startswith("SEC-"):
            loi.append(f"Mục {p[4:]}")
        elif p.startswith("PL-"):
            loi.append(f"Phụ lục {p[3:]},")
        elif p.startswith("FM-"):
            loi.append(f"Mẫu {p[3:].replace('_', '.')}")
        elif p.startswith("PA-"):
            loi.append(f"đoạn {p[3:]}")
        elif re.fullmatch(r"T\d+", p):
            loi.append(f"bảng {p[1:]}")
        elif p == "PRE":
            loi.append("Phần mở đầu")
        elif p == "TRL":
            loi.append("Phần cuối")
        else:
            loi.append(p)
    s = " ".join(loi).rstrip(",")
    return (s[:1].upper() + s[1:]) if s else "Cả văn bản"


# ==============================================================================
# 5. MÃ ĐỐI TƯỢNG GĐ3 (G3A, 09/12/2026 — bản nháp, khóa khi mở GĐ3; đặc tả dac-ta/gd3/dac-ta-g3a.md mục 1)
# ==============================================================================
# Hồ sơ dự án, tài liệu, dữ kiện, trạng thái, bản đồ điều kiện, điều kiện, bản đồ điều hướng, tình huống, phiếu phân
# tích. KHÔNG dùng "::" (chỉ dành cho mã nút văn bản pháp luật) để parse_canonical_id, to_anchor, kiem_phieu P2 không
# bao giờ nhận nhầm. Tiền tố gốc HS, BD, DH, TH, PT cấm dùng làm mã loại văn bản (_RE_DOC_ID).
TIEN_TO_GD3 = ("HS", "BD", "DH", "TH", "PT")
# Mã gốc không được trùng một phân đoạn của mã nút/neo văn bản pháp luật (_ANCHOR_TAG_PATTERN: D1, K1, T1, P, PRE,
# TRL, PL…) — tránh parse_anchor cắt "-D1", "-K1" thành Điều, Khoản (kiểm toán 19b câu 2.3).
_MA_GOC_GD3 = (r"(?!(?:D[0-9]+[A-Z]?|DIEU[0-9]*[A-Z]?|DIEM[A-Z0-9]*|K[0-9]+|KHOAN[0-9]*|T[0-9]+|P|PA[0-9]*|PL[0-9]*"
               r"|PRE|TRL|SEC[0-9]*|CH|FM)(?![A-Z0-9]))[A-Z][A-Z0-9]{1,15}")   # chỉ chữ số ASCII ([0-9], không \d)
_SO_GD3 = r"[0-9]{3,}"
# loại -> (mẫu đầy đủ, tiền tố gốc, mã con)
MAU_MA_GD3: dict[str, tuple[re.Pattern[str], str, str | None]] = {
    "ho_so": (re.compile(rf"^HS-({_MA_GOC_GD3})$"), "HS", None),
    "tai_lieu": (re.compile(rf"^HS-({_MA_GOC_GD3})-TL({_SO_GD3})$"), "HS", "TL"),
    "du_kien": (re.compile(rf"^HS-({_MA_GOC_GD3})-DK({_SO_GD3})$"), "HS", "DK"),
    "trang_thai": (re.compile(rf"^HS-({_MA_GOC_GD3})-TT({_SO_GD3})$"), "HS", "TT"),
    "ban_do": (re.compile(rf"^BD-({_MA_GOC_GD3})$"), "BD", None),
    "dieu_kien": (re.compile(rf"^BD-({_MA_GOC_GD3})-DKN({_SO_GD3})$"), "BD", "DKN"),   # DKN ≠ DK dữ kiện (19b 2.1)
    "dieu_huong": (re.compile(rf"^DH-({_MA_GOC_GD3})$"), "DH", None),
    "buoc": (re.compile(rf"^DH-({_MA_GOC_GD3})-B({_SO_GD3})$"), "DH", "B"),
    "tinh_huong": (re.compile(rf"^TH-({_MA_GOC_GD3})-({_SO_GD3})$"), "TH", ""),
    "phieu": (re.compile(r"^PT-([0-9]{8})-(" + _SO_GD3 + r")$"), "PT", ""),
}
# Tiền tố gốc GĐ3 không được trùng mã loại văn bản (19b câu 2.5): kiểm ngay khi nạp mô-đun.
def kiem_tien_to_gd3(ma_loai: dict[str, str]) -> None:
    trung = sorted(set(TIEN_TO_GD3) & set(ma_loai.values()))
    if trung:
        raise ImportError(f"tiền tố mã GĐ3 trùng mã loại văn bản: {trung}")


kiem_tien_to_gd3(MA_LOAI)

# Mã mục cục bộ trong một phiếu (dữ kiện, giả định, suy luận, kết luận, dòng bảng Mẫu 2–6).
MAU_MA_MUC_PHIEU = re.compile(r"^(DK|GD|SL|KL|R)([0-9]{3,})$")


def kiem_ma_gd3(ma: str, loai: str | None = None) -> dict[str, str]:
    """Nơi DUY NHẤT kiểm và tách mã đối tượng GĐ3. Trả {loai, goc, ma_cha, so}; sai dạng → ValueError.
    `loai` cho trước thì mã phải đúng loại đó."""
    if not isinstance(ma, str) or ma != ma.strip() or "::" in ma:
        raise ValueError(f"mã GĐ3 sai dạng: {ma!r}")
    for ten, (mau, _goc, _con) in MAU_MA_GD3.items():
        m = mau.fullmatch(ma)
        if not m:
            continue
        if loai is not None and ten != loai:
            raise ValueError(f"mã {ma!r} là {ten}, cần {loai}")
        if ten == "phieu":
            from datetime import date
            try:
                date(int(m.group(1)[:4]), int(m.group(1)[4:6]), int(m.group(1)[6:]))
            except ValueError:
                raise ValueError(f"mã phiếu có ngày không hợp lệ: {ma!r}") from None
            return {"loai": ten, "goc": f"PT-{m.group(1)}", "ma_cha": "", "so": m.group(2)}
        tien_to = ma.split("-", 1)[0]
        goc = f"{tien_to}-{m.group(1)}"
        so = m.group(2) if m.lastindex and m.lastindex >= 2 else ""
        return {"loai": ten, "goc": goc, "ma_cha": goc if so else "", "so": so}
    raise ValueError(f"mã GĐ3 sai dạng: {ma!r}" + (f" (cần {loai})" if loai else ""))


def la_ma_gd3(ma: str, loai: str | None = None) -> bool:
    try:
        kiem_ma_gd3(ma, loai)
        return True
    except ValueError:
        return False


def tao_ma_gd3(loai: str, goc: str, so: int | None = None) -> str:
    """Tạo mã từ loại, mã gốc (không tiền tố, vd 'GDH01'; phiếu: 'yyyymmdd') và số thứ tự (≥ 1, đệm 3 chữ số)."""
    if loai not in MAU_MA_GD3:
        raise ValueError(f"loại mã GĐ3 không có: {loai!r}")
    _mau, tien_to, con = MAU_MA_GD3[loai]
    if con is None:
        ma = f"{tien_to}-{goc}"
    else:
        if not isinstance(so, int) or so < 1:
            raise ValueError("số thứ tự phải là số nguyên ≥ 1")
        ma = f"{tien_to}-{goc}-{con}{so:03d}"
    kiem_ma_gd3(ma, loai)
    return ma
