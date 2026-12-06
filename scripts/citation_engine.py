"""scripts/citation_engine.py
Production 5-Stage Citation Engine & Graph Generator for Legal Portal.
Implements Feature F15, F16, F17 per Implementation Plan v2.1 §11 & PROJECT.md.

5 Pipeline Stages:
1. DETECT: Grammar-based regex extraction of citation spans without decision making.
2. NORMALIZE: Structural component breakdown, compound provision decomposition.
3. RESOLVE: 13-row disambiguation decision table with FOLLOWERS_CLOSE safety whitelist.
4. VALIDATE: Canonical JSON model cross-check (1,964 nodes) and human decision overrides.
5. GRAPH: Bidirectional Citation Graph construction (edges, nodes, backlinks, incoming, outgoing).
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, Iterable, Iterator, List, Optional, Set, Tuple
import unicodedata

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.ids as ids
import scripts.bang_tinh_trang as bang_tinh_trang  # N1 (K3b): một nguồn hiệu lực

# Configure UTF-8 stdout on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


DAI_TU_VAN_BAN = ("luật này", "nghị định này", "thông tư này", "nghị quyết này", "quyết định này", "công văn này")

# Điều sửa đổi đúng một văn bản có tên ("Điều 1. Sửa đổi, bổ sung một số điều của Luật Thủy sản").
# Phân biệt hoa thường: "các luật có liên quan" (mỗi khoản sửa một luật) không thuộc nhóm này.
RE_DIEU_SUA_DOI = re.compile(r"^Điều\s+\d+[a-z]?\.\s*(?:Sửa đổi|Bổ sung|Bãi bỏ|Thay thế)\b.*?\b(?:Luật|Bộ luật|Nghị định|Thông tư)\s")
LY_DO_DIEU_SUA_DOI = "trong_dieu_sua_doi"
LY_DO_BAN_CU_NGOAI_DANH_MUC = "ban_cu_ngoai_danh_muc"
LY_DO_CAN_CU_NHIEU_BAN = "can_cu_nhieu_ban"  # dòng Căn cứ ghi ngày, nhiều bản cùng tên cùng ngày (PĐX-2026-077)

# Dẫn chiếu tĩnh (kiểm B4 20/11/2026, anh Dũng chọn «Ghi Sai, sửa máy»; QUY-TAC mục 1): tên luật không số hiệu là
# đối tượng bị sửa («Sửa đổi, bổ sung một số điều của Luật Đầu tư» trong Luật 90/2025 sửa Luật 61/2020) hoặc nằm trong
# cụm từ cũ bị thay, bị bỏ («thay thế cụm từ “… quy định tại Luật Xây dựng …” bằng cụm từ “…”») chỉ văn bản có tại lúc
# ban hành văn bản nguồn, không theo bản đang có hiệu lực tại ngày tra. Cụm từ mới («bằng cụm từ “…”») và đoạn chữ mới
# trong ngoặc kép là chữ của văn bản bị sửa, vẫn là dẫn chiếu động.
RE_DOI_TUONG_SUA = re.compile(
    r"(?:sửa\s+đổi|bổ\s+sung|bãi\s+bỏ)(?:\s*,\s*(?:sửa\s+đổi|bổ\s+sung|bãi\s+bỏ))*\s+một\s+số\s+"
    r"(?:điều|khoản|điểm|nội\s+dung)(?:\s*,\s*(?:điều|khoản|điểm))*\s+của\s*$",
    re.IGNORECASE,
)
RE_CUM_TU_CU = re.compile(r"cụm\s+từ\s*$", re.IGNORECASE)
RE_CUM_TU_MOI = re.compile(r"(?:bằng|thành)\s+cụm\s+từ\s*$", re.IGNORECASE)


def la_dan_chieu_tinh(text: str, vi_tri: int) -> bool:
    """Tên văn bản ở `vi_tri` của `text` là dẫn chiếu tĩnh: đối tượng bị sửa đổi, bãi bỏ, hoặc trong cụm từ cũ bị thay."""
    truoc = text[:vi_tri]
    if RE_DOI_TUONG_SUA.search(truoc):
        return True
    mo, dong = truoc.rfind("“"), truoc.rfind("”")
    if mo > dong:  # đang trong ngoặc kép
        dau = text[:mo].rstrip()
        return bool(RE_CUM_TU_CU.search(dau)) and not RE_CUM_TU_MOI.search(dau)
    return False


def norm_str(s: str) -> str:
    """NFC normalize and collapse whitespace."""
    if not s:
        return ""
    s = unicodedata.normalize("NFC", s)
    s = s.replace("\u00a0", " ").replace("\u200b", "").replace("\u00ad", "")
    return " ".join(s.split())


# Từ viết thường không thuộc tên riêng của một luật: gặp một trong các từ này thì tên luật dừng ở đó (lỗi S2, rà soát
# kiến trúc 12/11/2026 — trước đây mẫu «Luật + tên riêng» ăn hết các từ đứng sau: «Luật Quản lý thuế tính trên số tiền
# chậm trả và thời gian chậm trả»). Tên luật thật có chứa các từ này («Luật Địa chất và khoáng sản») khai ở
# citation_rules.json khóa `ten_luat_co_tu_noi`, hoặc là tên văn bản trong registry.json.
TU_KET_THUC_TEN_LUAT = (
    "và", "hoặc", "hay", "thì", "là", "được", "bị", "có", "không", "chưa", "đã", "đang", "sẽ", "phải", "cần",
    "của", "về", "theo", "tại", "trong", "ngoài", "trên", "dưới", "trước", "sau", "khi", "nếu", "để", "do", "bởi",
    "với", "cho", "từ", "đến", "trừ", "mà", "nhưng", "cũng", "còn", "vẫn", "này", "đó", "kia", "khác", "năm", "ngày",
    "như", "tính", "hết", "nêu", "các", "những", "mọi", "mỗi", "kể", "gồm", "bao gồm", "quy định", "hiện hành", "hiện nay",
    "đối với", "thực hiện", "áp dụng", "ban hành",
)
# Chữ hoa và chữ thường THẬT của tiếng Việt. Khoảng `À-Ỹ` chứa cả chữ thường («đ», «ư», «ấ»…) nên không dùng được để
# đòi chữ đầu tên riêng viết hoa.
CHU_HOA = "A-Z" + "".join(c for c in map(chr, range(0xC0, 0x1EFA)) if c.isupper())
CHU_THUONG = "a-z" + "".join(c for c in map(chr, range(0xC0, 0x1EFA)) if c.islower())

# S10 (K3, 13/11/2026): ngày tra của cả lượt dựng. Thứ tự: tham số → biến môi trường LEGAL_NGAY_TRA (build_all.py,
# kiem_cong.py đặt một lần cho cả lượt) → hôm nay. Sai định dạng YYYY-MM-DD thì dừng, không lặng lẽ so chuỗi sai.
BIEN_NGAY_TRA = "LEGAL_NGAY_TRA"


def chon_ngay_tra(tham_so: Optional[str] = None) -> Tuple[str, str]:
    """(ngày tra ISO, nguồn: 'tham_so' | 'bien_moi_truong' | 'hom_nay')."""
    if tham_so:
        ngay, nguon = tham_so, "tham_so"
    elif os.environ.get(BIEN_NGAY_TRA):
        ngay, nguon = os.environ[BIEN_NGAY_TRA], "bien_moi_truong"
    else:
        return datetime.now().date().isoformat(), "hom_nay"
    try:
        hop_le = date.fromisoformat(ngay).isoformat() == ngay
    except ValueError:
        hop_le = False
    if not hop_le:
        raise ValueError(f"ngày tra phải dạng YYYY-MM-DD, nhận {ngay!r} ({nguon})")
    return ngay, nguon


# Tên luật đứng liền trước số hiệu luật trong nguyên văn («Luật Quản lý, sử dụng tài sản công số 15/2017/QH14», «Luật
# Đầu tư theo phương thức đối tác công tư số 64/2020/QH14») là tên đầy đủ của luật đó. K3 (13/11/2026): máy học các tên
# này từ toàn kho ngữ liệu lúc nạp, để tên dài không bị một tên ngắn hơn đứng đầu nó («Luật Đầu tư», «Luật Quản lý»)
# hay dấu phẩy cắt mất. Lấy từ chữ «Luật» viết hoa gần nhất trước «số …/…/QH…» (không kể «Bộ Luật»); bỏ đoạn có dấu
# câu khác dấu phẩy, chữ số, tên loại văn bản khác, chữ «luật» thứ hai, chữ đầu tên viết thường, hoặc dài quá 20 từ.
RE_SO_HIEU_LUAT = re.compile(r"\bsố\s+\d+/\d{4}/QH\d+")
LOAI_VAN_BAN_KHAC = ("Nghị quyết", "Nghị định", "Thông tư", "Quyết định", "Pháp lệnh", "Hiến pháp", "Công văn")
SO_TU_TOI_DA_TEN_LUAT = 20


def ten_luat_co_so_hieu(cac_doan: Iterable[str]) -> set[str]:
    """Tên luật học từ nguyên văn: phần «Luật <Tên>» đứng liền trước số hiệu luật."""
    ten: set[str] = set()
    for doan in cac_doan:
        chu = norm_str(doan)
        for m in RE_SO_HIEU_LUAT.finditer(chu):
            truoc = chu[:m.start()]
            vi_tri = [x.start() for x in re.finditer(r"(?<![\w])(?<!Bộ )Luật\s", truoc)]
            if not vi_tri:
                continue
            ung_vien = truoc[vi_tri[-1]:].strip()
            tu = ung_vien.split()
            if (len(tu) < 2 or len(tu) > SO_TU_TOI_DA_TEN_LUAT or not re.match(rf"[{CHU_HOA}]", tu[1])
                    or re.search(r"[;:()“”\"\.\d]", ung_vien)
                    or any(loai in ung_vien for loai in LOAI_VAN_BAN_KHAC)
                    or re.search(r"(?i)\bluật\b", " ".join(tu[1:]))):
                continue
            ten.add(ung_vien)
    return ten


def chu_cua_van_ban(doc_data: dict[str, Any]) -> Iterator[str]:
    """Mọi chữ nguyên văn của một văn bản trong kho ngữ liệu: tiêu đề nút, đoạn văn, chữ trong ô bảng."""
    def di(node: dict[str, Any]) -> Iterator[str]:
        if node.get("title"):
            yield node["title"]
        for block in node.get("blocks", []):
            if block.get("kind") == "para":
                yield block.get("text", "")
            elif block.get("kind") == "table":
                for row in block.get("rows", []):
                    for cell in row.get("cells", []):
                        for cb in cell.get("blocks", []):
                            if cb.get("kind") == "para":
                                yield cb.get("text", "")
        for child in node.get("children", []):
            yield from di(child)

    for top in doc_data.get("nodes", []):
        yield from di(top)


class CitationEngine:
    """Production 5-stage citation extraction, disambiguation, and graph generation engine."""

    def __init__(
        self,
        docs_dir: Path,
        config_dir: Path,
        output_dir: Path,
        review_decisions_path: Optional[Path] = None,
        ngay_tra: Optional[str] = None,
    ):
        self.docs_dir = Path(docs_dir)
        # Ngày tra (YYYY-MM-DD): mặc định ngày dựng trang (anh Dũng, 03/11/2026). S10: tham số → LEGAL_NGAY_TRA → hôm nay.
        self.ngay_tra, self.nguon_ngay_tra = chon_ngay_tra(ngay_tra)
        self._ngay_ap_dung_cuoi: Optional[str] = None  # ngày tra (đã kẹp) mà lần giải dẫn chiếu vừa rồi đã dùng
        self.config_dir = Path(config_dir)
        self.output_dir = Path(output_dir)
        self.review_decisions_path = (
            Path(review_decisions_path)
            if review_decisions_path
            else (self.output_dir / "review_decisions.json")
        )

        self.registry: dict[str, Any] = {}
        self.doc_map: dict[str, Any] = {}  # doc_id -> doc metadata
        self._the_hieu_luc: Optional[dict[str, dict[str, Any]]] = None  # N1: thẻ hiệu lực rút từ registry
        self.alias_map: dict[str, str] = {}  # normalized alias -> doc_id or "COLLISION"
        self.citation_rules: dict[str, Any] = {}
        self.review_decisions: list[dict[str, Any]] = []
        self.decision_map: dict[str, dict[str, Any]] = {}

        # Canonical nodes index
        self.canonical_docs: dict[str, Any] = {}  # doc_id -> raw json
        self.all_nodes: dict[str, dict[str, Any]] = {}  # canonical_id -> node info
        self.dieu_sua_doi: set[str] = set()  # mã Điều sửa đổi đúng một văn bản có tên
        self.can_cu: dict[str, str] = {}  # doc_id -> các dòng "Căn cứ ..." ở đầu văn bản
        # tên tệp data/documents -> SHA-256 của đúng những byte đã đọc; ghi vào citations.json để nơi dùng (máy chủ MCP)
        # nhận ra bộ tài liệu trên đĩa không còn là bộ mà dẫn chiếu được dựng từ đó (đường ống đang chạy giữa chừng)
        self.tai_lieu_nguon: dict[str, str] = {}

        # Whitelists and safety lists from config
        self.followers_close: set[str] = set()
        self.followers_forbidden: set[str] = set()
        self.exclusion_terms: list[str] = []
        self.negative_starters: list[str] = []

        self.all_short_names: set[str] = set()
        self.ten_luat_co_tu_noi: list[str] = []  # tên luật thật có chứa từ nối (citation_rules.json)
        self.ten_luat_tu_kho: set[str] = set()  # tên luật học từ nguyên văn kho ngữ liệu (K3)

        self.load_configs_and_corpus()
        self.build_regexes()

    def load_configs_and_corpus(self) -> None:
        """Loads registry, citation rules, human review decisions, and canonical documents."""
        # 1. Load Registry
        reg_file = self.config_dir / "registry.json"
        if reg_file.exists():
            with open(reg_file, "r", encoding="utf-8") as f:
                self.registry = json.load(f)

            # 1. Collect all short names to enforce isolation from alias_map (Finding O2)
            self.all_short_names = set()
            for doc in self.registry.get("documents", []):
                for sn in doc.get("short_names", []):
                    if sn:
                        self.all_short_names.add(norm_str(sn).lower())

            for doc in self.registry.get("documents", []):
                d_id = doc["doc_id"]
                self.doc_map[d_id] = doc

                # Gather full aliases only (exclude short names)
                raw_aliases = [
                    doc.get("number"),
                    doc.get("official_number"),
                    doc.get("title"),
                ]
                raw_aliases.extend(doc.get("aliases", []))

                for alias in raw_aliases:
                    if not alias:
                        continue
                    clean = norm_str(alias).lower()
                    # LOCKED SAFETY RULE: Short names must never enter alias_map directly
                    if clean in self.all_short_names:
                        continue
                    if clean in self.alias_map:
                        if self.alias_map[clean] != d_id:
                            self.alias_map[clean] = "COLLISION"
                    else:
                        self.alias_map[clean] = d_id

        # 2. Load Citation Rules
        rule_file = self.config_dir / "citation_rules.json"
        if rule_file.exists():
            with open(rule_file, "r", encoding="utf-8") as f:
                self.citation_rules = json.load(f)

            self.followers_close = set(self.citation_rules.get("followers_close", []))
            self.followers_forbidden = set(self.citation_rules.get("followers_forbidden", []))
            self.exclusion_terms = self.citation_rules.get("exclusion_terms", [])
            self.negative_starters = self.citation_rules.get("negative_word_starters", [])
            self.ten_luat_co_tu_noi = list(self.citation_rules.get("ten_luat_co_tu_noi", []))

        # 3. Load Human Review Decisions
        if self.review_decisions_path.exists():
            with open(self.review_decisions_path, "r", encoding="utf-8") as f:
                dec_data = json.load(f)
                self.review_decisions = dec_data.get("decisions", [])
                for dec in self.review_decisions:
                    k = dec.get("key")
                    if k:
                        self.decision_map[k] = dec

        # 4. Load Canonical Documents and index all valid node IDs
        if self.docs_dir.exists():
            for doc_path in sorted(self.docs_dir.glob("*.json")):
                du_lieu = doc_path.read_bytes()
                self.tai_lieu_nguon[doc_path.name] = hashlib.sha256(du_lieu).hexdigest()
                doc_data = json.loads(du_lieu.decode("utf-8"))
                d_id = doc_data.get("doc_id") or doc_data.get("document_id")
                if not d_id:
                    continue
                self.canonical_docs[d_id] = doc_data
                self._index_nodes(doc_data.get("nodes", []), d_id)
                self.can_cu[d_id] = "\n".join(
                    norm_str(b.get("text", ""))
                    for n in doc_data.get("nodes", [])
                    if (n.get("canonical_id") or n.get("id") or "").endswith("::PRE")
                    for b in n.get("blocks", [])
                    if re.match(r"\s*Căn cứ", b.get("text", ""))
                )
                if not self.can_cu[d_id]:
                    self.can_cu[d_id] = self._can_cu_van_ban_doan(doc_data.get("nodes", []))
        self.ten_luat_tu_kho = ten_luat_co_so_hieu(
            d for doc_data in self.canonical_docs.values() for d in chu_cua_van_ban(doc_data))

    def _index_nodes(self, nodes: list[dict[str, Any]], doc_id: str) -> None:
        """Recursively indexes canonical node IDs into all_nodes dictionary."""
        for n in nodes:
            cid = n.get("canonical_id") or n.get("id")
            if cid:
                self.all_nodes[cid] = {
                    "canonical_id": cid,
                    "anchor": n.get("anchor", ids.to_anchor(cid)),
                    "doc_id": doc_id,
                    "type": n.get("type"),
                    "number": n.get("number"),
                    "title": n.get("title", ""),
                }
                if re.search(r"::D\d+[a-z]?$", cid) and RE_DIEU_SUA_DOI.match(n.get("title") or ""):
                    self.dieu_sua_doi.add(cid)
            if "children" in n and isinstance(n["children"], list):
                self._index_nodes(n["children"], doc_id)

    def compute_cite_id(
        self,
        source_node: str,
        block_idx: int,
        start: int,
        end: int,
        cell: tuple[int, int, int] | list[int] | None = None,
    ) -> str:
        """Calculates deterministic SHA1 cite_id per Plan v2.1 §5.4.

        Mention outside tables: sha1("node:block:start:end") exactly as v2.1 §5.4.
        Mention inside a table cell: the cell position (row, col, cell block) is added, because
        start/end restart in every cell and the v2.1 formula gave the same id to different mentions
        of the same table (GĐ1, 15/10/2026: 14 ids shared by 218 records).
        """
        if cell is None:
            raw = f"{source_node}:{block_idx}:{start}:{end}"
        else:
            r_idx, c_idx, cb_idx = cell
            raw = f"{source_node}:{block_idx}:{r_idx}:{c_idx}:{cb_idx}:{start}:{end}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def compute_decision_key(self, text: str, context_sentence: str) -> str:
        """Calculates SHA256 decision key per Plan v2.1 §5.6."""
        norm_t = norm_str(text)
        raw = f"{norm_t}|{context_sentence}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def build_regexes(self) -> None:
        """Builds high-precision regexes adhering to Plan v2.1 §11.1 DETECT grammar."""
        neg_dieu_words = [w[5:].strip() for w in self.negative_starters if w.startswith("điều ")]
        neg_khoan_words = [w[6:].strip() for w in self.negative_starters if w.startswith("khoản ")]
        neg_diem_words = [w[5:].strip() for w in self.negative_starters if w.startswith("điểm ")]

        neg_dieu_re = "(?!\\s*(?:" + "|".join(re.escape(w) for w in neg_dieu_words) + ")\\b)"
        neg_khoan_re = "(?!\\s*(?:" + "|".join(re.escape(w) for w in neg_khoan_words) + ")\\b)"
        neg_diem_re = "(?!\\s*(?:" + "|".join(re.escape(w) for w in neg_diem_words) + ")\\b)"

        # Word boundary before items to prevent matching 'quan điểm', 'thời điểm', etc.
        self.pt_pat = rf"\b(?:(?:các\s+)?(?:điểm|Điểm){neg_diem_re}\s+[a-zđ](?:\s*(?:,|và|hoặc|đến)\s*[a-zđ])*)\b"
        self.cl_pat = rf"\b(?:(?:các\s+)?(?:khoản|Khoản){neg_khoan_re}\s+\d+(?:\s*(?:,|và|hoặc|đến)\s*\d+)*)\b"
        self.art_pat = rf"\b(?:(?:các\s+)?(?:Điều|điều){neg_dieu_re}\s+\d+[a-z]?(?:\s*(?:,|và|hoặc|đến)\s*\d+[a-z]?)*)\b"
        self.app_pat = r"\b(?:(?:Phụ\s+lục|phụ\s+lục)\s+[IVXLC\d]+)\b"
        # Mẫu có tên chen giữa chữ "Mẫu" và mã ("Mẫu văn bản đề nghị điều chỉnh dự án đầu tư I.1.8"):
        # chỉ nhận khi mã có dạng La Mã.số (I.1.8, II.4.3) và tên không quá 12 từ (ca GOLD-GD1-051).
        self.form_pat = (
            r"\b(?:(?:Mẫu|mẫu)(?:\s+[^\s,;:()\[\]]+){1,12}?\s+[IVX]+\.\d+(?:\.\d+)*[a-z]?\b"
            r"|(?:Mẫu|mẫu)(?:\s+số)?\s+(?:[A-Za-z0-9_\-\.]+|\d+))\b"
        )

        # Structural pronouns: "Điều này", "khoản này", "điểm này"
        self.pronoun_item = r"\b(?:(?:các\s+)?(?:Điều|điều|khoản|Khoản|điểm|Điểm)\s+này)\b"

        # Relative composite provisions: (points)? (clauses)? Điều này
        self.rel_art_composite = rf"(?:(?:{self.pt_pat}\s*)?(?:{self.cl_pat}\s*)?(?:(?:các\s+)?(?:Điều|điều)\s+này))\b"

        # "điểm a khoản này": một dẫn chiếu tới điểm a của khoản đang đọc (QUY-TAC mục 1.5)
        self.rel_cl_composite = rf"{self.pt_pat}\s*(?:của\s+)?(?:khoản|Khoản)\s+này\b"

        # Chỗ nằm TRONG một phụ lục: «khoản 10 Mục II nội dung A Phần V Phụ lục I …», «điểm a khoản 2 Phụ lục II»,
        # «Mục 2 Phần B Phụ lục I» — một dẫn chiếu tới phụ lục (nút sâu nhất có mã), không tách «khoản 10» thành
        # dẫn chiếu riêng tới văn bản đang đọc (GOLD-N2-100; N3, kiểm toán Gemini 10 chọn A). Các cấp chỉ cách nhau
        # bằng khoảng trắng: dấu phẩy, «và», «hoặc», «Điều …» chen giữa thì không gộp.
        cap_pl = (r"(?:Tiểu\s+mục|tiểu\s+mục|Mục|mục|Phần|phần|Nội\s+dung|nội\s+dung|Chương|chương|Tiết|tiết)"
                  r"\s+(?:[IVXLC]+|\d+(?:\.\d+)*[a-z]?|[A-ZĐ])\b")
        self.app_path_pat = (
            rf"(?:(?:{self.pt_pat}\s*)?{self.cl_pat}\s+(?:{cap_pl}\s+)*|(?:{self.pt_pat}\s*)?(?:{cap_pl}\s+)+)"
            rf"{self.app_pat}"
        )

        # Item expression: points, clauses, articles or relative composite provisions
        self.single_item = (
            rf"(?:"
            rf"{self.app_path_pat}|"
            rf"(?:{self.pt_pat}\s*)?(?:{self.cl_pat}\s*)?(?:{self.art_pat})|"
            rf"{self.rel_art_composite}|"
            rf"{self.rel_cl_composite}|"
            rf"{self.pronoun_item}|"
            rf"{self.pt_pat}(?:\s*{self.cl_pat})?|"
            rf"{self.cl_pat}|"
            rf"{self.app_pat}|"
            rf"{self.form_pat})"
        )

        # Compound items: ITEM { (,|và|hoặc) ITEM }
        self.compound_items = rf"{self.single_item}(?:\s*(?:,|và|hoặc)\s*{self.single_item})*"

        # Document reference patterns
        self.doc_pronouns = (
            r"\b(?:Luật|luật|Nghị\s+định|nghị\s+định|Thông\s+tư|thông\s+tư"
            r"|Nghị\s+quyết|nghị\s+quyết|Quyết\s+định|quyết\s+định|Công\s+văn|công\s+văn)\s+này\b"
        )
        # Số hiệu Nghị quyết, Quyết định, Công văn: có thể không có năm ("222/QĐ-TTg", "1153/BNNMT-QLĐĐ");
        # ký hiệu bắt đầu bằng chữ hoa (bật lại phân biệt hoa thường) để không nhận "3/tháng".
        so_hieu_vb = r"\d+/(?:\d{4}/)?(?-i:[A-ZĐ][A-Za-zĐ0-9\-]*)"

        # Tên luật đã biết có chứa từ nối: tên khai ở citation_rules.json và tên văn bản trong registry.json (không
        # kể «Luật sửa đổi, bổ sung…» có dấu phẩy). Xếp dài trước, đứng trước mọi mẫu khác để «Luật Quy hoạch đô thị
        # và nông thôn» không bị cắt thành «Luật Quy hoạch». Chữ «Luật» phải viết hoa.
        hau_to = r"(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
        tu_dung = set(TU_KET_THUC_TEN_LUAT)
        # K3 (13/11/2026): tên đã biết gồm tên khai ở cấu hình, tên học từ nguyên văn kho ngữ liệu (ten_luat_co_so_hieu)
        # và tên riêng trong registry có từ nối hoặc dấu phẩy. Xếp dài trước: tên dài không bị tên ngắn đứng đầu nó «ăn».
        da_biet = {norm_str(t) for t in self.ten_luat_co_tu_noi} | self.ten_luat_tu_kho
        ten_sua_doi: dict[str, str] = {}
        for doc in self.registry.get("documents", []):
            ten = norm_str(doc.get("title") or "")
            if (re.fullmatch(rf"Luật [{CHU_HOA}][^;]*", ten) and not re.search(r"\d", ten)
                    and ("," in ten or tu_dung & set(ten.replace(",", " ").split()[2:]))):
                da_biet.add(ten)
            elif ten.startswith("Luật sửa đổi, bổ sung ") and doc.get("number"):
                ten_sua_doi[ten] = norm_str(doc["number"])
        ten_da_biet = "".join(
            r"(?-i:Luật)" + re.escape(t[len("Luật"):]).replace("\\ ", r"\s+") + hau_to + "|"
            for t in sorted(da_biet, key=lambda x: (-len(x), x)) if t.startswith("Luật ")
        )
        # Tên đầy đủ của luật sửa đổi trong registry («Luật sửa đổi, bổ sung một số điều của Luật Đấu thầu, Luật Đầu tư
        # theo phương thức đối tác công tư, … số 90/2025/QH15»): một dẫn chiếu tới luật sửa đổi, không phải dẫn chiếu tới
        # từng luật bị sửa nêu trong tên. Chỉ nhận khi đi liền ĐÚNG số hiệu của chính luật sửa đổi đó: câu ban hành
        # «… của Luật Đầu tư số 143/2025/QH15» mang số hiệu của luật bị sửa, và tên ngắn của luật sửa đổi này có thể là
        # phần đầu tên dài của luật sửa đổi khác.
        ten_luat_sua_doi = "".join(
            r"(?-i:Luật)" + re.escape(t[len("Luật"):]).replace("\\ ", r"\s+") + r"\s+số\s+" + re.escape(so) + r"\b|"
            for t, so in sorted(ten_sua_doi.items(), key=lambda x: (-len(x[0]), x[0]))
        )
        # Tên riêng của luật chưa biết: «Luật» và chữ đầu của tên phải viết hoa thật; tên dừng ở từ nối
        # (TU_KET_THUC_TEN_LUAT), ở «số <chữ số>», hoặc khi hết chữ.
        tu_dung_re = "|".join(
            re.escape(t).replace("\\ ", r"\s+") for t in sorted(TU_KET_THUC_TEN_LUAT, key=lambda x: (-len(x), x))
        )
        chu = f"{CHU_HOA}{CHU_THUONG}"
        ten_rieng_chung = (
            rf"(?-i:Luật\s+[{CHU_HOA}][{CHU_THUONG}]+"
            rf"(?:(?!\s+(?:{tu_dung_re})(?![{chu}0-9]))(?!\s+số\s+\d)\s+[{chu}0-9\-]+)*)"
            + hau_to
        )

        # Official titles and external normative documents
        luat_co_dinh = (
            r"Luật\s+Đầu\s+tư\s+công(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Đầu\s+tư(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Doanh\s+nghiệp(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Kinh\s+doanh\s+bất\s+động\s+sản(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Đất\s+đai(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Xây\s+dựng(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Nhà\s+ở(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Bảo\s+vệ\s+môi\s+trường(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Đấu\s+thầu(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Thuế\s+thu\s+nhập\s+doanh\s+nghiệp(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Thuế\s+tiêu\s+thụ\s+đặc\s+biệt(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Quy\s+hoạch(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Chứng\s+khoán(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Các\s+tổ\s+chức\s+tín\s+dụng(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Luật\s+Thủ\s+đô(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Bộ\s+luật\s+Dân\s+sự(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            r"|Bộ\s+luật\s+Lao\s+động(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
            # K3: thêm số hiệu, năm như mọi tên cố định khác — thiếu phần này «… số 80/2015/QH13» (luật cũ) bị cắt
            # thành tên trần và trỏ nhầm sang Luật 64/2025/QH15.
            r"|Luật\s+Ban\s+hành\s+văn\s+bản\s+quy\s+phạm\s+pháp\s+luật(?:\s+(?:năm\s+)?\d{4}|\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+)?"
        )
        # Tên luật viết hoa đúng tên riêng, nhận ở mọi chỗ (K3): tên luật sửa đổi kèm số hiệu, tên đã biết, tên cố định,
        # tên riêng chung. Chữ «Luật» phải viết hoa thật — tên cố định khớp không phân biệt hoa thường nên cần điều kiện
        # nhìn trước, kẻo «pháp luật đầu tư» thành một lần nhắc.
        self.ten_luat = ("(?:" + ten_luat_sua_doi + ten_da_biet + r"(?=(?-i:Luật)\s)(?:" + luat_co_dinh + ")|"
                         + ten_rieng_chung + ")")
        self.doc_names = (
            r"(?:"
            + ten_luat_sua_doi + ten_da_biet + luat_co_dinh +
            "|" + ten_rieng_chung +
            r"|Nghị\s+định(?:\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+|\s+\d+/\d+)?"
            r"|Thông\s+tư(?:\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+|\s+\d+/\d+)?"
            r"|Quyết\s+định\s+(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+"
            rf"|(?:Nghị\s+quyết|Quyết\s+định|Công\s+văn)\s+(?:số\s+)?{so_hieu_vb}"
            r"|Luật\s+số\s+\d+/\d+/[A-Z0-9Đ\-]+"
            r"|(?:số\s+)?\d+/\d+/[A-Z0-9Đ\-]+"
            r")"
        )

        self.full_docref = rf"(?:{self.doc_pronouns}|{self.doc_names})"

        # Full citation expression
        self.re_full_citation = re.compile(
            rf"(?P<items>{self.compound_items})"
            rf"(?:\s*(?:(?P<conn>của|tại|theo|quy định tại|ban hành kèm theo)\s+)?(?P<docref>{self.full_docref}))?"
            rf"|(?P<standalone_conn>theo\s+quy\s+định\s+của|quy\s+định\s+tại|căn\s+cứ(?:\s+vào)?|áp\s+dụng\s+(?:theo\s+)?quy\s+định\s+của|hướng\s+dẫn\s+thi\s+hành|thay\s+thế|bãi\s+bỏ(?:\s+toàn\s+bộ)?)\s+(?P<standalone_doc>{self.full_docref})"
            rf"|(?P<ten_luat>{self.ten_luat})"
            rf"|(?P<formal_doc>Luật\s+số\s+\d+/\d+/[A-Z0-9Đ\-]+|Nghị\s+định\s+số\s+\d+/\d+/[A-Z0-9Đ\-]+|Thông\s+tư\s+số\s+\d+/\d+/[A-Z0-9Đ\-]+|Quyết\s+định\s+số\s+\d+/\d+/[A-Z0-9Đ\-]+|(?:Nghị\s+quyết|Quyết\s+định|Công\s+văn)\s+số\s+{so_hieu_vb}|Bộ\s+luật\s+Dân\s+sự|Bộ\s+luật\s+Lao\s+động|Luật\s+Đất\s+đai|Luật\s+Xây\s+dựng|Luật\s+Đấu\s+thầu)",
            re.IGNORECASE | re.UNICODE,
        )

        self.re_struct_pronoun = re.compile(rf"{self.pronoun_item}", re.IGNORECASE)

    def extract_context_sentence(self, text: str, start: int, end: int) -> str:
        """Finds sentence boundary containing span [start, end]."""
        s_start = 0
        for i in range(start - 1, -1, -1):
            if text[i] in (".", ";", "\n", "…"):
                s_start = i + 1
                break
        s_end = len(text)
        for i in range(end, len(text)):
            if text[i] in (".", ";", "\n", "…"):
                s_end = i + 1
                break
        sent = text[s_start:s_end].strip()
        return sent or text[start:end]

    def check_exclusion(self, text: str, start: int, end: int, docref_part: Optional[str]) -> bool:
        """Checks if citation targets an excluded private document (Row 13)."""
        if docref_part:
            d_lower = docref_part.lower()
            if any(term in d_lower for term in ["luật", "nghị định", "thông tư", "bộ luật", "nghị quyết", "quyết định", "công văn"]):
                return False

        window = text[start:min(len(text), end + 30)].lower()
        clean_window = window.replace("vốn điều lệ", "")
        private_terms = ["hợp đồng", "điều lệ", "thỏa thuận", "quy chế nội bộ", "hợp đồng bcc"]
        for term in private_terms:
            if term in clean_window:
                return True
        return False

    def detect_and_normalize(
        self, text: str, source_node: str, block_idx: int
    ) -> list[dict[str, Any]]:
        """Stage 1: DETECT & Stage 2: NORMALIZE."""
        is_article_node = "::D" in source_node and "::K" not in source_node
        is_clause_node = "::K" in source_node and "::P-" not in source_node

        mentions = []
        for m in self.re_full_citation.finditer(text):
            # If standalone document matched via connector, span starts at document name
            if m.group("standalone_doc"):
                start = m.start("standalone_doc")
                end = m.end("standalone_doc")
                raw_text = text[start:end].strip()
            elif m.group("formal_doc"):
                start = m.start("formal_doc")
                end = m.end("formal_doc")
                raw_text = text[start:end].strip()
            elif m.group("ten_luat"):
                # Tên luật viết hoa đứng ở chỗ không có từ dẫn («Luật Đấu thầu, Luật Đầu tư theo phương thức đối tác
                # công tư», «2. Luật Quy hoạch đô thị số 30/2009/QH12 …») — K3, 13/11/2026.
                start = m.start("ten_luat")
                end = m.end("ten_luat")
                raw_text = text[start:end].strip()
            else:
                start = m.start()
                end = m.end()
                raw_text = text[start:end].strip()

            docref_part = (m.group("docref") or m.group("standalone_doc") or m.group("formal_doc")
                           or m.group("ten_luat"))
            nhom_docref = next((g for g in ("docref", "standalone_doc", "formal_doc", "ten_luat") if m.group(g)), None)
            tinh = bool(nhom_docref) and la_dan_chieu_tinh(text, m.start(nhom_docref))

            # Fix Finding O4: Only ignore self-heading when article number matches current node
            # and NO document reference is present (e.g. 'Điều 5 Luật Đầu tư...' in D1 is kept).
            if start == 0 and is_article_node and not docref_part:
                m_art = re.match(r"^Điều\s+(\d+[a-z]?)\b", raw_text, re.IGNORECASE)
                if m_art:
                    src_info = ids.parse_canonical_id(source_node)
                    curr_art = src_info.get("article")
                    if curr_art and m_art.group(1).lower() == curr_art.lower():
                        continue

            # Ignore self-heading of Clause (e.g. '1. ...' at index 0 of clause node)
            if start == 0 and is_clause_node and not docref_part:
                m_cl = re.match(r"^(\d+)\.\s*", raw_text)
                if m_cl:
                    src_info = ids.parse_canonical_id(source_node)
                    curr_cl = src_info.get("clause")
                    if curr_cl and m_cl.group(1) == curr_cl:
                        continue

            after_text = text[end:].strip()
            next_token = ""
            if after_text:
                m_tok = re.match(r"^([^\s\.,;:()\]]+|[\.,;:()\]])", after_text)
                if m_tok:
                    next_token = m_tok.group(1).lower()

            context_sent = self.extract_context_sentence(text, start, end)
            items_part = m.group("items")

            is_excl = self.check_exclusion(text, start, end, docref_part)
            # Article heading of a model contract/agreement inside a FORM ("Điều 4. Quyền và nghĩa vụ
            # của các bên"): it numbers the template's own articles, it is not a reference to a legal
            # document -> NOT_A_CITATION (explicit_exclusion, v2.1 §5.4/§6: private-document text).
            if (not is_excl and "::FM-" in source_node and not docref_part
                    and not text[:start].strip()
                    and re.fullmatch(r"Điều\s+\d+[a-z]?", raw_text, re.IGNORECASE)
                    and text[end:].lstrip()[:1] in (".", ":")):
                is_excl = True
            # "Quyết định này" trong mẫu văn bản chỉ chính mẫu đó, không phải văn bản chứa mẫu.
            if ("::FM-" in source_node and docref_part
                    and norm_str(docref_part).lower() in ("quyết định này", "nghị quyết này", "công văn này")):
                is_excl = True

            mentions.append({
                "raw_text": raw_text,
                "start": start,
                "end": end,
                "context_sentence": context_sent,
                "is_exclusion": is_excl,
                "items_part": items_part,
                "docref_part": docref_part,
                "next_token": next_token,
                "dan_chieu_tinh": tinh,
                "source_node": source_node,
                "block_idx": block_idx,
            })

        return mentions

    def resolve_docref(
        self,
        docref_text: Optional[str],
        source_doc: str,
        next_token: str,
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """Stage 3: RESOLVE docref per 13-row decision table and FOLLOWERS_CLOSE rule.
        Returns: (resolved_doc_id, resolution_type, reason)
        """
        if not docref_text:
            return source_doc, "SAME_DOC", None

        clean = norm_str(docref_text).strip()
        clean_lower = clean.lower()

        # 1. Document Pronouns: "Luật này", "Nghị định này", "Thông tư này"
        if clean_lower in DAI_TU_VAN_BAN:
            curr_doc_info = self.doc_map.get(source_doc, {})
            curr_type = curr_doc_info.get("type")
            expected_type = {
                "luật này": "LUAT",
                "nghị định này": "NGHI_DINH",
                "thông tư này": "THONG_TU",
                "nghị quyết này": "NGHI_QUYET",
                "quyết định này": "QUYET_DINH",
                "công văn này": "CONG_VAN",
            }.get(clean_lower)

            if curr_type == expected_type:
                return source_doc, "CORPUS", None
            else:
                return None, "AMBIGUOUS", "wrong_type_this"

        # «Tên + năm YYYY» không số hiệu (N3, 06/12/2026 — kiểm toán Gemini 10 chọn C): chỉ tra theo dòng «Căn cứ»
        # của văn bản nguồn; mục Căn cứ cùng tên, số hiệu hoặc ngày thông qua mang đúng năm đó → văn bản đó. Không có
        # thì AMBIGUOUS unknown_follower (v2.1 §11.3), kể cả khi danh mục có bí danh «Tên năm YYYY».
        m_nam = re.fullmatch(r"(?P<ten>.+?)\s+năm\s+(?P<nam>\d{4})", clean)
        if m_nam and not re.search(r"\d+/\d+/", clean):
            return self._ten_nam_theo_can_cu(m_nam.group("ten"), m_nam.group("nam"), source_doc)

        # Check if docref itself has a short name qualified by forbidden follower without official number
        # (e.g. "Luật Đầu tư năm 2020" -> AMBIGUOUS, unknown_follower per Plan v2.1 §11.3)
        m_num = re.search(r"\b\d+/\d+/[A-Z0-9Đ\-]+\b", clean)
        if not m_num:
            for sn in self.all_short_names:
                if clean_lower.startswith(sn + " "):
                    remainder = clean_lower[len(sn):].strip()
                    rem_first_word = remainder.split()[0] if remainder else ""
                    if rem_first_word in self.followers_forbidden:
                        if clean_lower in self.alias_map:
                            mapped_id = self.alias_map[clean_lower]
                            if mapped_id != "COLLISION" and self.doc_map.get(mapped_id, {}).get("status") == "IN_CORPUS":
                                return mapped_id, "CORPUS", None
                        return None, "AMBIGUOUS", "unknown_follower"

        # 2. Check full alias map directly
        if clean_lower in self.alias_map:
            mapped_id = self.alias_map[clean_lower]
            if mapped_id == "COLLISION":
                return None, "AMBIGUOUS", "alias_collision"
            target_info = self.doc_map.get(mapped_id, {})
            if target_info.get("status") == "IN_CORPUS":
                return mapped_id, "CORPUS", None
            else:
                return mapped_id, "EXTERNAL", None

        # 3. Short name handling with FOLLOWERS_CLOSE & FOLLOWERS_FORBIDDEN
        # Fix Finding O2 & O3: Exact match only, never .startswith()
        matched_short_doc = None
        for doc in self.registry.get("documents", []):
            for sn in doc.get("short_names", []):
                if not sn:
                    continue
                sn_lower = norm_str(sn).lower()
                if clean_lower == sn_lower:
                    matched_short_doc = doc
                    break
            if matched_short_doc:
                break

        if matched_short_doc:
            # ENFORCE LOCKED SAFETY RULE: Strictly forbid "số", "năm", "ngày" following short names
            if next_token in self.followers_forbidden:
                return None, "AMBIGUOUS", "unknown_follower"

            if next_token in self.followers_close or not next_token:
                if matched_short_doc.get("status") == "IN_CORPUS":
                    return matched_short_doc["doc_id"], "CORPUS", None
                else:
                    return matched_short_doc["doc_id"], "EXTERNAL", None
            else:
                return None, "AMBIGUOUS", "unknown_follower"

        # 4. Check if it contains an official number
        m_num = re.search(r"\b\d+/(?:\d+/)?[A-Z0-9Đ][A-Za-z0-9Đ\-]*\b", clean)
        if m_num:
            num_str = m_num.group(0).lower()
            if num_str in self.alias_map:
                mapped_id = self.alias_map[num_str]
                if mapped_id == "COLLISION":
                    return None, "AMBIGUOUS", "alias_collision"
                target_info = self.doc_map.get(mapped_id, {})
                if target_info.get("status") == "IN_CORPUS":
                    return mapped_id, "CORPUS", None
                else:
                    return mapped_id, "EXTERNAL", None
            return None, "UNRESOLVED", "not_in_registry"

        # 5. External law not in registry
        return None, "UNRESOLVED", "not_in_registry"

    @staticmethod
    def _can_cu_van_ban_doan(nodes: list[dict[str, Any]]) -> str:
        """Văn bản tách thành đoạn (PA-n, như QĐ 222/QĐ-TTg) không có nút PRE: dòng «Căn cứ» là các đoạn đầu văn bản,
        trước dòng mở phần quyết định («QUYẾT ĐỊNH:», «QUYẾT NGHỊ:»…) hoặc trước Điều đầu tiên (N3, 06/12/2026)."""
        dong: list[str] = []
        for n in nodes:
            ma = n.get("canonical_id") or n.get("id") or ""
            if ma.endswith("::PRE"):
                continue
            if "::PA-" not in ma:
                break
            for b in n.get("blocks", []):
                chu = norm_str(b.get("text", ""))
                if re.match(r"\s*(?:QUYẾT\s+ĐỊNH|QUYẾT\s+NGHỊ|NGHỊ\s+QUYẾT|CHỈ\s+THỊ)\s*:", chu) \
                        or re.match(r"\s*Điều\s+1\b", chu):
                    return "\n".join(dong)
                if re.match(r"\s*Căn cứ", chu):
                    dong.append(chu)
        return "\n".join(dong)

    def _ten_nam_theo_can_cu(self, ten: str, nam: str, source_doc: str) -> Tuple[Optional[str], str, Optional[str]]:
        """«Luật Đất đai năm 2024»: tìm mục Căn cứ bắt đầu bằng đúng tên đó (sau «Căn cứ », «; » hoặc đầu dòng — không
        nhận tên nằm giữa «Luật … sửa đổi … của Luật X số …») kèm số hiệu năm `nam` hoặc ngày thông qua năm `nam`.
        Một văn bản khớp → văn bản đó; không khớp → AMBIGUOUS unknown_follower; nhiều bản → AMBIGUOUS."""
        can_cu = self.can_cu.get(source_doc, "")
        dau = r"(?:^|(?<=Căn cứ )|(?<=; ))"
        ten_re = re.escape(ten).replace("\\ ", r"\s+")
        tim_thay: set[str] = set()
        ngoai_danh_muc = False
        for m in re.finditer(rf"{dau}{ten_re}\s+số\s+(\d+/(\d{{4}})/[A-Z0-9Đ\-]+)", can_cu, re.IGNORECASE | re.MULTILINE):
            if m.group(2) != nam:
                continue
            ma = self.alias_map.get(m.group(1).lower())
            if ma and ma != "COLLISION":
                tim_thay.add(ma)
            else:
                ngoai_danh_muc = True
        for m in re.finditer(rf"{dau}{ten_re}\s+ngày\s+(\d{{1,2}})\s+tháng\s+(\d{{1,2}})\s+năm\s+(\d{{4}})",
                             can_cu, re.IGNORECASE | re.MULTILINE):
            if m.group(3) != nam:
                continue
            ngay_cc = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
            khop = [ma for ma in self.doc_map if self._ngay_ban_hanh(ma) == ngay_cc and self._dung_ten(ma, ten)]
            if khop:
                tim_thay.update(khop)
            else:
                ngoai_danh_muc = True
        if len(tim_thay) == 1:
            return self._ket_qua_doc(tim_thay.pop())
        if tim_thay:
            return None, "AMBIGUOUS", LY_DO_CAN_CU_NHIEU_BAN
        if ngoai_danh_muc:
            return None, "UNRESOLVED", "not_in_registry"
        return None, "AMBIGUOUS", "unknown_follower"

    def _ket_qua_doc(self, doc_id: str) -> Tuple[Optional[str], str, Optional[str]]:
        if self.doc_map.get(doc_id, {}).get("status") == "IN_CORPUS":
            return doc_id, "CORPUS", None
        return doc_id, "EXTERNAL", None

    def _ngay_ban_hanh(self, doc_id: str) -> str:
        return (self.doc_map.get(doc_id, {}).get("hieu_luc") or {}).get("ngay_ban_hanh") or ""

    def chon_ban_theo_nguon(
        self, docref_text: str, source_doc: str, target_doc: str, res_type: str, ca_luat: bool = True,
        tinh: bool = False,
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """Tên văn bản không số hiệu (QUY-TAC mục 1): trước hết theo dòng "Căn cứ" đầu văn bản nguồn
        (anh Dũng, 02/11/2026); không có thì: nhắc cả văn bản (ca_luat) lấy bản đang có hiệu lực tại ngày
        tra, ngày tra kẹp vào thời gian văn bản nguồn còn hiệu lực (anh Dũng, 03/11/2026); nhắc kèm điều,
        khoản lấy bản đã ban hành tại thời điểm ban hành văn bản nguồn (số điều bản mới không tương ứng); dẫn chiếu
        tĩnh (`tinh`: văn bản bị sửa đổi, bãi bỏ, cụm từ cũ bị thay — B4 20/11/2026) cũng vậy."""
        giu = (target_doc, res_type, None)
        ten = norm_str(docref_text)
        if target_doc == source_doc or re.search(r"\d", ten):
            return giu

        m_cc = re.search(rf"\b{re.escape(ten)}\s+số\s+(\d+/\d+/[A-Z0-9Đ\-]+)", self.can_cu.get(source_doc, ""), re.IGNORECASE)
        if m_cc:
            ma = self.alias_map.get(m_cc.group(1).lower())
            if ma == target_doc:
                return giu
            if ma and ma != "COLLISION":
                return self._ket_qua_doc(ma)
            return None, "UNRESOLVED", "not_in_registry"
        # Dòng "Căn cứ" kiểu cũ ghi ngày thông qua thay số hiệu ("Căn cứ Luật Đất đai ngày 29 tháng 11 năm 2013";
        # PĐX-2026-077, NĐ 35/2022): chọn bản trong chuỗi thay thế có ngày ban hành đúng ngày đó; không có trong
        # danh mục thì không tra được. Chỉ nhận tên đứng đầu một mục Căn cứ (sau "Căn cứ " hoặc "; "): trong
        # "Luật sửa đổi … của Luật A, Luật B và Luật C ngày …" ngày đó là của luật sửa đổi.
        m_ngay = re.search(
            rf"(?:^|(?<=Căn cứ )|(?<=; )){re.escape(ten)}\s+ngày\s+(\d{{1,2}})\s+tháng\s+(\d{{1,2}})\s+năm\s+(\d{{4}})",
            self.can_cu.get(source_doc, ""), re.IGNORECASE | re.MULTILINE)
        if m_ngay and target_doc in self.doc_map:
            ngay_cc = f"{m_ngay.group(3)}-{int(m_ngay.group(2)):02d}-{int(m_ngay.group(1)):02d}"
            khop = sorted(ma for ma in self._chuoi_thay_the(target_doc)
                          if self._ngay_ban_hanh(ma) == ngay_cc and self._dung_ten(ma, ten))
            if target_doc in khop:
                return giu
            if len(khop) == 1:
                return self._ket_qua_doc(khop[0])
            if khop:  # nhiều bản cùng tên, cùng ngày: không đoán
                return None, "AMBIGUOUS", LY_DO_CAN_CU_NHIEU_BAN
            return None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC

        # Tên riêng viết hoa ("Luật Xây dựng"); cụm chung ("pháp luật xây dựng") giữ cách cũ.
        if tinh:
            return self._ban_moi_nhat_tai_ngay_ban_hanh(source_doc, target_doc, res_type)
        if not ca_luat or not docref_text.lstrip()[:1].isupper():
            return self._ban_tai_ngay_ban_hanh(source_doc, target_doc, giu)
        ngay = self.ngay_ap_dung(source_doc)
        if ngay:
            self._ngay_ap_dung_cuoi = ngay  # S10: đích của bản ghi này phụ thuộc ngày tra
        if not ngay or self._co_hieu_luc_tai(target_doc, ngay) is not False:
            return giu
        # Lần theo chuỗi thay thế cả hai chiều: bản cũ (supersedes) và bản mới (văn bản thay thế nó).
        thay_boi: dict[str, list[str]] = {}
        for ma_moi, info in self.doc_map.items():
            for ma_cu in info.get("supersedes") or []:
                thay_boi.setdefault(ma_cu, []).append(ma_moi)
        cho_xet = list(thay_boi.get(target_doc, [])) + list(self.doc_map[target_doc].get("supersedes") or [])
        da_xet = {target_doc}
        while cho_xet:
            ma = cho_xet.pop(0)
            if ma in da_xet:
                continue
            da_xet.add(ma)
            if self._co_hieu_luc_tai(ma, ngay):
                return self._ket_qua_doc(ma)
            cho_xet.extend(thay_boi.get(ma, []))
            cho_xet.extend(self.doc_map.get(ma, {}).get("supersedes") or [])
        return None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC

    def _dung_ten(self, doc_id: str, ten: str) -> bool:
        """Tên ở dòng Căn cứ là tên (hoặc tên gọi tắt) của văn bản: chuỗi thay thế lần hai chiều có thể kéo văn bản
        «anh em» khác tên mà cùng ngày (Luật Doanh nghiệp 59/2020 và Luật Đầu tư 61/2020 cùng 17/6/2020)."""
        info = self.doc_map.get(doc_id, {})
        cac_ten = [info.get("title") or ""] + list(info.get("short_names") or [])
        return any(norm_str(t).casefold() == ten.casefold() for t in cac_ten)

    def _chuoi_thay_the(self, target_doc: str) -> set[str]:
        """Mọi văn bản cùng chuỗi thay thế với target_doc (lần cả hai chiều supersedes)."""
        thay_boi: dict[str, list[str]] = {}
        for ma_moi, info in self.doc_map.items():
            for ma_cu in info.get("supersedes") or []:
                thay_boi.setdefault(ma_cu, []).append(ma_moi)
        chuoi, cho_xet = set(), [target_doc]
        while cho_xet:
            ma = cho_xet.pop()
            if ma in chuoi or ma not in self.doc_map:
                continue
            chuoi.add(ma)
            cho_xet.extend(thay_boi.get(ma, []))
            cho_xet.extend(self.doc_map[ma].get("supersedes") or [])
        return chuoi

    def _ban_moi_nhat_tai_ngay_ban_hanh(
        self, source_doc: str, target_doc: str, res_type: str
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """Dẫn chiếu tĩnh: bản mới nhất trong chuỗi thay thế (lần cả hai chiều, vì bí danh có thể trỏ bản cũ như
        «Luật Đầu tư công» → 39/2019) đã ban hành tới ngày ban hành văn bản nguồn. Không rõ ngày: giữ đích máy tra."""
        ngay_nguon = self._ngay_ban_hanh(source_doc)
        if not ngay_nguon or not self._ngay_ban_hanh(target_doc):
            return target_doc, res_type, None
        chuoi = self._chuoi_thay_the(target_doc)
        hop_le = [(self._ngay_ban_hanh(ma), ma) for ma in chuoi if "" < self._ngay_ban_hanh(ma) <= ngay_nguon]
        if not hop_le:
            return None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC
        return self._ket_qua_doc(max(hop_le)[1])

    def _ban_tai_ngay_ban_hanh(
        self, source_doc: str, target_doc: str, giu: Tuple[Optional[str], str, Optional[str]]
    ) -> Tuple[Optional[str], str, Optional[str]]:
        ngay_nguon = self._ngay_ban_hanh(source_doc)
        ngay_dich = self._ngay_ban_hanh(target_doc)
        if not ngay_nguon or not ngay_dich or ngay_dich <= ngay_nguon:
            return giu
        cho_xet = list(self.doc_map[target_doc].get("supersedes") or [])
        while cho_xet:
            ma = cho_xet.pop(0)
            ngay = self._ngay_ban_hanh(ma)
            if ngay and ngay <= ngay_nguon:
                return self._ket_qua_doc(ma)
            cho_xet.extend(self.doc_map.get(ma, {}).get("supersedes") or [])
        return None, "UNRESOLVED", LY_DO_BAN_CU_NGOAI_DANH_MUC

    def ngay_ap_dung(self, source_doc: str) -> str:
        """Ngày tra kẹp vào thời gian văn bản nguồn còn hiệu lực: nguồn chưa có hiệu lực thì lấy ngày
        bắt đầu hiệu lực; nguồn đã hết hiệu lực thì lấy ngày cuối còn hiệu lực. Không rõ ngày: ''."""
        hl = self.doc_map.get(source_doc, {}).get("hieu_luc") or {}
        bat_dau = hl.get("ngay_hieu_luc") or self.doc_map.get(source_doc, {}).get("effective_date") or ""
        het = hl.get("ngay_het_hieu_luc") or ""
        if not bat_dau:
            return ""
        ngay = max(self.ngay_tra, bat_dau)
        if het and ngay >= het:
            ngay = (datetime.fromisoformat(het) - timedelta(days=1)).date().isoformat()
        return ngay

    def _co_hieu_luc_tai(self, doc_id: str, ngay: str) -> Optional[bool]:
        """True / False / None theo MỘT nguồn hiệu lực (N1, K3b; anh Dũng chọn 13/11/2026 «Dùng chung quy tắc»):
        bang_tinh_trang.co_hieu_luc → hieu_luc.tai_ngay (quy tắc V) trên khối `hieu_luc` của registry (chép từ thẻ,
        A2 kiểm khớp). Trước K3b hàm này chỉ xét ngày, nên thẻ thiếu tình trạng, ngày kiểm tra (NĐ 30/2020) bị coi là
        đang có hiệu lực trong khi hieu_luc.py trả CHƯA ĐỦ CƠ SỞ. Đo 13/11/2026: 0/6.813 dẫn chiếu đổi."""
        if self._the_hieu_luc is None:  # theo doc_map (registry đã nạp, kể cả mục thêm lúc chạy)
            self._the_hieu_luc = bang_tinh_trang.the_tu_registry({"documents": list(self.doc_map.values())})
        return bang_tinh_trang.co_hieu_luc(doc_id, ngay, self._the_hieu_luc)

    def parse_items(self, items_text: Optional[str]) -> list[dict[str, Any]]:
        """Parses compound items string into list of individual item components.
        Fix Finding O5: Prevents cross-product propagation of clauses across unrelated articles.
        Decomposes compounds: 'các điểm a, b và c khoản 1 Điều 20' -> 3 items.
        'các khoản 1 và 2 Điều 31' -> 2 items.
        'Điều 6, Điều 7, Điều 8, khoản 2 Điều 10' -> 4 items (clause 2 ONLY on Điều 10).
        """
        if not items_text:
            return []

        text = norm_str(items_text)

        # 1. Appendix reference
        m_app = re.search(r"Phụ\s+lục\s+([IVXLC\d]+)", text, re.IGNORECASE)  # cả "PHỤ LỤC" viết hoa
        if m_app:
            return [{"appendix": m_app.group(1).upper()}]

        # 2. Form reference
        m_fm = re.search(r"Mẫu(?:\s+số)?\s+([A-Za-z0-9_\-\.]+)", text, re.IGNORECASE)  # cả "MẪU" viết hoa
        m_fm_ten = re.search(r"Mẫu(?:\s+\S+){1,12}?\s+([IVX]+\.\d+(?:\.\d+)*[a-z]?)\b", text, re.IGNORECASE)
        if m_fm and not re.fullmatch(r"[IVX]+\.\d+(?:\.\d+)*[a-z]?|\d+", m_fm.group(1).rstrip(".")) and m_fm_ten:
            return [{"form": m_fm_ten.group(1).replace(".", "_")}]
        if m_fm:
            return [{"form": m_fm.group(1).rstrip(".").replace(".", "_")}]

        # 3. Decompose compound expression into sequential single_item chunks
        re_single = re.compile(self.single_item, re.IGNORECASE | re.UNICODE)
        khop = list(re_single.finditer(text))
        chunks = [m.group(0).strip() for m in khop]
        # Chữ nối giữa hai mảnh liền nhau: «,» đứng một mình là dấu hiệu viết các cấp cách nhau bằng dấu phẩy
        # («Điểm g, khoản 2, Điều 92») — xem phần gộp mảnh thiếu cấp trên ở dưới.
        noi = [text[a.end():b.start()].strip() for a, b in zip(khop, khop[1:])]
        if not chunks:
            chunks = [text]

        chunk_results = []
        for ch in chunks:
            is_rel_art = bool(re.search(r"\b(?:điều|Điều)\s+này\b", ch))
            is_rel_cl = bool(re.search(r"\b(?:khoản|Khoản)\s+này\b", ch))
            is_rel_pt = bool(re.search(r"\b(?:điểm|Điểm)\s+này\b", ch))

            articles: list[str] = []
            for part in re.finditer(r"(?:Điều|điều)\s+([\d0-9a-z,\s(và|hoặc|đến)]+)", ch):
                part_str = part.group(1)
                sub = re.split(r"(?:khoản|Khoản|điểm|Điểm)", part_str)[0]
                articles.extend(re.findall(r"\b\d+[a-z]?\b", sub))

            clauses: list[str] = []
            for part in re.finditer(r"(?:khoản|Khoản)\s+([\d,\s(và|hoặc|đến)]+)", ch):
                part_str = part.group(1)
                sub = re.split(r"(?:Điều|điều|điểm|Điểm)", part_str)[0]
                clauses.extend(re.findall(r"\b\d+\b", sub))

            points: list[str] = []
            pre = re.split(r"(?:khoản|Khoản|Điều|điều)", ch)[0]
            if "điểm" in pre.lower():
                points.extend(re.findall(r"\b[a-zđ]\b", pre))

            chunk_results.append({
                "chunk": ch,
                "articles": articles,
                "clauses": clauses,
                "points": points,
                "is_rel_art": is_rel_art,
                "is_rel_cl": is_rel_cl,
                "is_rel_pt": is_rel_pt,
            })

        # Backward context propagation: right-to-left inheritance for unanchored provisions
        # Relative provisions do NOT inherit article from right chunk
        # Mảnh chỉ là cấp trên của mảnh liền trước, cách đúng một dấu phẩy («điểm a, khoản 3, Điều 101»): sau khi
        # truyền khoản, Điều sang mảnh trước thì bỏ mảnh này — nó không phải chỗ được dẫn riêng (B4 lượt 4, 05/12/2026:
        # trước đây sinh thêm đích ở khoản 3 và Điều 101). Mục cùng cấp («khoản 4, khoản 5 Điều 8», «điểm a khoản 2,
        # khoản 3 Điều 9») và mảnh nối bằng «và», «hoặc» giữ nguyên.
        bo_manh: set[int] = set()

        def cap_tren_sau_dau_phay(i: int, nxt: dict[str, Any], co_khoan: bool) -> None:
            if i < len(noi) and noi[i] == "," and not nxt["points"] and not nxt["is_rel_cl"] and not nxt["is_rel_pt"] \
                    and (co_khoan or not nxt["clauses"]):
                bo_manh.add(i + 1)

        def chi_cap_tuong_doi(nxt: dict[str, Any]) -> bool:
            """Mảnh chỉ có «khoản này» hoặc «Điều này», không số, không điểm."""
            return not nxt["points"] and not nxt["clauses"] and not nxt["articles"] and not nxt["is_rel_pt"]

        for i in range(len(chunk_results) - 2, -1, -1):
            curr = chunk_results[i]
            nxt = chunk_results[i + 1]
            # Mảnh đã neo vào «khoản này»/«điểm này» là chỗ dẫn trọn vẹn: không nhận cấp trên của mảnh sau, không bỏ mảnh
            # sau («điểm a khoản này, khoản 2 Điều 12» là hai chỗ — Gemini kiểm toán 05/12/2026 bắt lỗi 77e0d78).
            if curr["is_rel_cl"] or curr["is_rel_pt"]:
                continue
            dau_phay = i < len(noi) and noi[i] == ","
            # Kiểu dấu phẩy với cấp trên tương đối: «điểm a, khoản này», «khoản 1, Điều này» — một chỗ được dẫn
            if dau_phay and curr["points"] and not curr["clauses"] and not curr["articles"] and not curr["is_rel_art"] \
                    and nxt["is_rel_cl"] and not nxt["is_rel_art"] and chi_cap_tuong_doi(nxt):
                curr["is_rel_cl"] = True
                bo_manh.add(i + 1)
                continue
            if dau_phay and curr["clauses"] and not curr["articles"] and not curr["is_rel_art"] \
                    and nxt["is_rel_art"] and not nxt["is_rel_cl"] and chi_cap_tuong_doi(nxt):
                curr["is_rel_art"] = True
                bo_manh.add(i + 1)
                continue
            if not curr["articles"] and not curr["is_rel_art"] and nxt["articles"]:
                if curr["points"] and not curr["clauses"] and nxt["clauses"]:
                    curr["clauses"] = list(nxt["clauses"])
                    curr["articles"] = list(nxt["articles"])
                    cap_tren_sau_dau_phay(i, nxt, co_khoan=len(nxt["clauses"]) == 1)
                elif curr["clauses"]:
                    curr["articles"] = list(nxt["articles"])
                    if len(nxt["articles"]) == 1:
                        cap_tren_sau_dau_phay(i, nxt, co_khoan=False)
            # Khoản cùng cấp đứng trước khoản neo «Điều này»: «khoản 1, khoản 2 Điều này», «khoản 2 hoặc khoản 3 Điều
            # này», «khoản 1, khoản 2 và khoản 3 Điều này» (truyền dây chuyền từ phải sang trái) — N3, kiểm toán 10.
            elif curr["clauses"] and not curr["articles"] and not curr["is_rel_art"] \
                    and nxt["is_rel_art"] and not nxt["articles"] and nxt["clauses"]:
                curr["is_rel_art"] = True
            # Điểm đứng trước điểm cùng khoản: "điểm a và điểm b khoản 1 Điều này", "điểm a, điểm b khoản này"
            elif curr["points"] and not curr["clauses"] and not curr["articles"] and not curr["is_rel_art"]:
                if nxt["is_rel_cl"] and nxt["points"]:
                    curr["is_rel_cl"] = True
                elif nxt["clauses"]:
                    curr["clauses"] = list(nxt["clauses"])
                    curr["is_rel_art"] = nxt["is_rel_art"]
                    cap_tren_sau_dau_phay(i, nxt, co_khoan=len(nxt["clauses"]) == 1)

        chunk_results = [cr for j, cr in enumerate(chunk_results) if j not in bo_manh]

        res: list[dict[str, Any]] = []
        for cr in chunk_results:
            arts = cr["articles"]
            cls = cr["clauses"]
            pts = cr["points"]
            is_rel_art = cr["is_rel_art"]
            is_rel_cl = cr["is_rel_cl"]
            is_rel_pt = cr["is_rel_pt"]

            if is_rel_art:
                if cls:
                    for cl in cls:
                        if pts:
                            for pt in pts:
                                res.append({"article": "this_article", "clause": cl, "point": pt, "relative": True})
                        else:
                            res.append({"article": "this_article", "clause": cl, "relative": True})
                elif pts:
                    for pt in pts:
                        res.append({"article": "this_article", "point": pt, "relative": True})
                else:
                    res.append({"structural_ref": "this_article", "relative": True})
            elif is_rel_cl and pts:
                for pt in pts:
                    res.append({"clause": "this_clause", "point": pt})
            elif is_rel_cl:
                res.append({"structural_ref": "this_clause", "relative": True})
            elif is_rel_pt:
                res.append({"structural_ref": "this_point", "relative": True})
            elif arts:
                for art in arts:
                    if cls:
                        for cl in cls:
                            if pts:
                                for pt in pts:
                                    res.append({"article": art, "clause": cl, "point": pt})
                            else:
                                res.append({"article": art, "clause": cl})
                    else:
                        if pts:
                            for pt in pts:
                                res.append({"article": art, "point": pt})
                        else:
                            res.append({"article": art})
            elif cls:
                for cl in cls:
                    if pts:
                        for pt in pts:
                            res.append({"clause": cl, "point": pt})
                    else:
                        res.append({"clause": cl})
            elif pts:
                for pt in pts:
                    res.append({"point": pt})

        return res

    def resolve_and_validate(
        self,
        mention: dict[str, Any],
        source_doc: str,
    ) -> dict[str, Any]:
        """Stage 3 & 4: RESOLVE and VALIDATE against canonical nodes index."""
        self._ngay_ap_dung_cuoi = None
        raw_text = mention["raw_text"]
        context_sent = mention["context_sentence"]
        src_node = mention["source_node"]
        blk_idx = mention["block_idx"]
        start = mention["start"]
        end = mention["end"]
        cite_id = self.compute_cite_id(src_node, blk_idx, start, end)

        # 1. Row 13: Private document exclusion
        if mention.get("is_exclusion"):
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "NOT_A_CITATION",
                "method": "EXCLUSION_RULE",
                "reason": "explicit_exclusion",
                "doc_ref": None,
                "targets": [],
            }

        # 2. Human Review Decision Override
        dec_key = self.compute_decision_key(raw_text, context_sent)
        if dec_key in self.decision_map:
            dec = self.decision_map[dec_key]["decision"]
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": dec.get("status", "VALIDATED"),
                "method": "HUMAN",
                "reason": None,
                "doc_ref": dec.get("targets", [""])[0].split("::")[0] if dec.get("targets") else None,
                "targets": dec.get("targets", []),
            }

        # 3. Parse provision items
        items = self.parse_items(mention.get("items_part"))
        src_dieu = ids.parse_canonical_id(src_node).get("article")
        trong_dieu_sua = bool(src_dieu) and ids.make_canonical_id(source_doc, article=src_dieu) in self.dieu_sua_doi

        # 4. Standalone structural pronouns ("Điều này", "khoản này", "điểm này")
        # Under Principle 4 & Gate 4: Standalone pronouns remain SAME_DOC_DEFAULT (never graph edges)
        if len(items) == 1 and "structural_ref" in items[0]:
            ref_type = items[0]["structural_ref"]
            src_info = ids.parse_canonical_id(src_node)
            target_id = None
            if ref_type == "this_article" and src_info.get("article"):
                target_id = ids.make_canonical_id(source_doc, article=src_info["article"])
            elif ref_type == "this_clause" and src_info.get("article") and src_info.get("clause"):
                target_id = ids.make_canonical_id(
                    source_doc, article=src_info["article"], clause=src_info["clause"]
                )
            elif ref_type == "this_point" and src_info.get("article") and src_info.get("clause") and src_info.get("point"):
                target_id = ids.make_canonical_id(
                    source_doc, article=src_info["article"], clause=src_info["clause"], point=src_info["point"]
                )

            if trong_dieu_sua:
                return {
                    "cite_id": cite_id,
                    "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                    "text": raw_text,
                    "context_sentence": context_sent,
                    "status": "NOT_A_CITATION",
                    "method": "CONTEXT_RULE",
                    "reason": "self_reference",
                    "doc_ref": None,
                    "targets": [],
                }
            if target_id and target_id in self.all_nodes:
                # Đại từ đứng một mình trỏ về chính Điều/khoản/điểm người đọc đang ở: không liên kết,
                # không gắn [~] "chưa xác nhận". Quyết định của anh Dũng ngày 25/10/2026 (lệch v2.1 §6,
                # ghi ở QUY-TAC.md mục 1). reason "self_reference" bổ sung cho bảng reason v2.1 §5.4.
                return {
                    "cite_id": cite_id,
                    "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                    "text": raw_text,
                    "context_sentence": context_sent,
                    "status": "NOT_A_CITATION",
                    "method": "CONTEXT_RULE",
                    "reason": "self_reference",
                    "doc_ref": source_doc,
                    "targets": [],
                    "self_target": target_id,
                }
            else:
                return {
                    "cite_id": cite_id,
                    "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                    "text": raw_text,
                    "context_sentence": context_sent,
                    "status": "AMBIGUOUS",
                    "method": "CONTEXT_RULE",
                    "reason": "target_not_found",
                    "doc_ref": source_doc,
                    "targets": [],
                }

        # 5. Resolve Document Reference
        docref_text = mention.get("docref_part")
        # Trong điều sửa đổi văn bản khác, "Điều 15", "khoản 1 Điều này", "Luật này" nói về văn bản bị sửa,
        # không phải văn bản đang đọc: không tạo liên kết (QUY-TAC mục 1.5).
        if trong_dieu_sua and (not docref_text or norm_str(docref_text).lower() in DAI_TU_VAN_BAN):
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "UNRESOLVED",
                "method": "CONTEXT_RULE",
                "reason": LY_DO_DIEU_SUA_DOI,
                "doc_ref": None,
                "targets": [],
            }

        target_doc, res_type, reason = self.resolve_docref(
            docref_text, source_doc, mention.get("next_token", "")
        )
        # next_token "số": máy chỉ cắt tới tên, câu vẫn ghi số hiệu rõ ràng
        if res_type in ("CORPUS", "EXTERNAL") and docref_text and mention.get("next_token") != "số":
            target_doc, res_type, reason = self.chon_ban_theo_nguon(
                docref_text, source_doc, target_doc, res_type, ca_luat=not items,
                tinh=bool(mention.get("dan_chieu_tinh")),
            )

        if res_type == "AMBIGUOUS":
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "AMBIGUOUS",
                "method": "EXACT_RULE",
                "reason": reason or "no_docref",
                "doc_ref": None,
                "targets": [],
            }

        if res_type in ("EXTERNAL", "UNRESOLVED"):
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "UNRESOLVED",
                "method": "EXACT_RULE",
                "reason": reason if res_type == "UNRESOLVED" else None,
                "doc_ref": target_doc,
                "targets": [],
            }

        # 6. Build Target Canonical IDs
        src_info = ids.parse_canonical_id(src_node)
        targets = []
        target_meta = []  # List of (target_id, is_relative)
        is_implicit = False
        all_are_relative = True

        # Dẫn chiếu nội bộ trong biểu mẫu ("điểm a khoản này", "khoản 1 Điều này" nằm trong một Mẫu ở
        # phụ lục) trỏ vào chính mẫu, không phải điều khoản pháp luật: NOT_A_CITATION, reason
        # "bieu_mau_noi_bo" (anh Dũng, 03/11/2026; QUY-TAC.md mục 1). "Thông tư này" vẫn xử lý như cũ.
        if "::FM-" in src_node and items and all(
                it.get("article") == "this_article" or it.get("clause") == "this_clause"
                or it.get("relative") or (not it.get("article") and (it.get("clause") or it.get("point"))
                                          and target_doc == source_doc)
                for it in items):
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "NOT_A_CITATION",
                "method": "CONTEXT_RULE",
                "reason": "bieu_mau_noi_bo",
                "doc_ref": None,
                "targets": [],
            }

        for item in items:
            art = item.get("article")
            cl = item.get("clause")
            pt = item.get("point")
            app = item.get("appendix")
            fm = item.get("form")
            rel = item.get("relative", False)

            if app:
                all_are_relative = False
                t_id = ids.make_id(target_doc, f"PL-{app}")
                target_meta.append((t_id, False))
            elif fm:
                all_are_relative = False
                matched_fid = None
                for node_id in self.all_nodes:
                    if node_id.startswith(f"{target_doc}::") and f"::FM-{fm}" in node_id:
                        matched_fid = node_id
                        break
                t_id = matched_fid or ids.make_id(target_doc, f"FM-{fm}")
                target_meta.append((t_id, False))
            elif cl == "this_clause":
                curr_art = src_info.get("article")
                curr_cl = src_info.get("clause")
                if curr_art and curr_cl:
                    t_id = ids.make_canonical_id(source_doc, article=curr_art, clause=curr_cl, point=pt)
                    # v2.1 §6: "khoản này" is an explicit structural reference -> VALIDATED, has an edge
                    all_are_relative = False
                    target_meta.append((t_id, False))
                else:
                    return {
                        "cite_id": cite_id,
                        "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                        "text": raw_text,
                        "context_sentence": context_sent,
                        "status": "AMBIGUOUS",
                        "method": "SAME_DOC_DEFAULT",
                        "reason": "implicit_article",
                        "doc_ref": source_doc,
                        "targets": [],
                    }
            elif art == "this_article" or rel:
                # Relative mention to current article
                curr_art = src_info.get("article")
                if curr_art:
                    t_id = ids.make_canonical_id(source_doc, article=curr_art, clause=cl, point=pt)
                    if art == "this_article":
                        # v2.1 §6 CAUTION: "khoản 1 Điều này" is VALIDATED (not SAME_DOC_DEFAULT), has an edge
                        all_are_relative = False
                        target_meta.append((t_id, False))
                    else:
                        is_implicit = True
                        target_meta.append((t_id, True))
                else:
                    return {
                        "cite_id": cite_id,
                        "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                        "text": raw_text,
                        "context_sentence": context_sent,
                        "status": "AMBIGUOUS",
                        "method": "SAME_DOC_DEFAULT",
                        "reason": "implicit_article",
                        "doc_ref": source_doc,
                        "targets": [],
                    }
            elif art:
                all_are_relative = False
                t_id = ids.make_canonical_id(target_doc, article=art, clause=cl, point=pt)
                target_meta.append((t_id, False))
            elif cl or pt:
                # Relative citation inherits current article
                if target_doc == source_doc and src_info.get("article"):
                    t_id = ids.make_canonical_id(
                        target_doc, article=src_info["article"], clause=cl, point=pt
                    )
                    is_implicit = True
                    target_meta.append((t_id, True))
                else:
                    return {
                        "cite_id": cite_id,
                        "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                        "text": raw_text,
                        "context_sentence": context_sent,
                        "status": "AMBIGUOUS",
                        "method": "SAME_DOC_DEFAULT",
                        "reason": "implicit_article",
                        "doc_ref": target_doc,
                        "targets": [],
                    }
            else:
                all_are_relative = False
                t_id = f"{target_doc}::PRE"
                target_meta.append((t_id, False))

            targets.append(t_id)

        if not targets:
            targets = [f"{target_doc}::PRE"]
            target_meta.append((targets[0], False))

        # 7. Validate target existence in canonical nodes
        all_exist = all(t in self.all_nodes for t in targets)
        if not all_exist:
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "AMBIGUOUS",
                "method": "SAME_DOC_DEFAULT" if res_type == "SAME_DOC" else "EXACT_RULE",
                "reason": "target_not_found",
                "doc_ref": target_doc,
                "targets": [],
            }

        # 8. Check status: If it's a relative mention or SAME_DOC without explicit docref.
        # Exception (v2.1 §6 CAUTION): items anchored by "Điều này" / "khoản này"
        # ("khoản 1 Điều này", "điểm a khoản này") are explicit structural references -> VALIDATED.
        explicit_structural = bool(items) and all(
            it.get("article") == "this_article" or it.get("clause") == "this_clause" for it in items
        )
        if not explicit_structural and (res_type == "SAME_DOC" or (all_are_relative and not docref_text)):
            return {
                "cite_id": cite_id,
                "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
                "text": raw_text,
                "context_sentence": context_sent,
                "status": "SAME_DOC_DEFAULT",
                "method": "SAME_DOC_DEFAULT",
                "reason": "implicit_article" if is_implicit else None,
                "doc_ref": source_doc,
                "targets": targets,
                "_target_meta": target_meta,
            }

        return {
            "cite_id": cite_id,
            "source": {"node": src_node, "block": blk_idx, "start": start, "end": end},
            "text": raw_text,
            "context_sentence": context_sent,
            "status": "VALIDATED",
            "method": "EXACT_RULE",
            "reason": None,
            "doc_ref": target_doc,
            "targets": targets,
            "_target_meta": target_meta,
        }

    def cac_doan_nhac(self, doc_id: str):
        """Stage 1 trên cả văn bản: từng đoạn nhắc dò được, kèm vị trí ô bảng (None nếu ngoài bảng) và cite_id.
        Dùng chung cho process_document và phép kiểm độ phủ của công đoạn AUDIT (kiem_do_phu)."""
        doc_data = self.canonical_docs.get(doc_id)
        if not doc_data:
            return

        def walk_node(node: dict[str, Any]):
            cid = node.get("canonical_id") or node.get("id")
            for b_idx, block in enumerate(node.get("blocks", [])):
                if block.get("noi_cong_bao"):  # đầu số báo, dòng chuyển số: không phải nội dung văn bản
                    continue
                if block.get("kind") == "para":
                    text = block.get("text", "")
                    if text:
                        for m in self.detect_and_normalize(text, cid, b_idx):
                            yield m, None, self.compute_cite_id(cid, b_idx, m["start"], m["end"])
                elif block.get("kind") == "table":
                    for r_idx, row in enumerate(block.get("rows", [])):
                        for c_idx, cell in enumerate(row.get("cells", [])):
                            for cb_idx, cb in enumerate(cell.get("blocks", [])):
                                if cb.get("kind") == "para" and cb.get("text"):
                                    for m in self.detect_and_normalize(cb["text"], cid, b_idx):
                                        # cite_id must identify the mention uniquely: include the cell
                                        vi_tri = (r_idx, c_idx, cb_idx)
                                        yield m, vi_tri, self.compute_cite_id(cid, b_idx, m["start"], m["end"],
                                                                              cell=vi_tri)

            for child in node.get("children", []):
                yield from walk_node(child)

        for top_node in doc_data.get("nodes", []):
            yield from walk_node(top_node)

    def process_document(self, doc_id: str) -> list[dict[str, Any]]:
        """Processes all paragraphs and tables of a single document."""
        all_citations: list[dict[str, Any]] = []
        for m, vi_tri, cite_id in self.cac_doan_nhac(doc_id):
            cite_record = self.resolve_and_validate(m, doc_id)
            if self._ngay_ap_dung_cuoi:
                # S10: đích chọn theo bản đang có hiệu lực tại ngày tra (đã kẹp vào thời gian văn bản nguồn còn hiệu lực)
                cite_record["ngay_ap_dung"] = self._ngay_ap_dung_cuoi
            if vi_tri is not None:
                # FIX: record the cell so the renderer can place the link
                cite_record["source"]["cell"] = list(vi_tri)
                cite_record["cite_id"] = cite_id
            all_citations.append(cite_record)
        return all_citations

    def process_all(self) -> list[dict[str, Any]]:
        """Processes all corpus documents."""
        all_citations: list[dict[str, Any]] = []
        for doc_id in sorted(self.canonical_docs.keys()):
            cites = self.process_document(doc_id)
            all_citations.extend(cites)
        return all_citations

    def generate_graph(self, citations: list[dict[str, Any]]) -> dict[str, Any]:
        """Stage 5: GRAPH generation enforcing bidirectional consistency (Plan v2.1 §5.5)."""
        nodes: dict[str, Any] = {}
        edges: list[dict[str, Any]] = []
        backlinks: dict[str, list[dict[str, Any]]] = {}
        outgoing: dict[str, list[dict[str, Any]]] = {}

        # ONLY VALIDATED citations produce edges in the graph
        for c in citations:
            if c.get("status") != "VALIDATED":
                continue

            # Defense-in-depth: Pronouns MUST NEVER produce edges in graph
            if c.get("text") in ("Điều này", "khoản này", "điểm này"):
                continue

            src_node = c["source"]["node"]
            src_doc = src_node.split("::")[0]
            targets = c.get("targets", [])
            target_meta = c.get("_target_meta", [(t, False) for t in targets])

            for tgt, is_rel in target_meta:
                tgt_doc = tgt.split("::")[0]

                # Relative targets within same doc MUST NOT produce edges
                # Implicit (relative) targets produce no edge. Explicit structural references
                # ("khoản 1 Điều này") are VALIDATED per v2.1 §6 and do produce edges.
                if is_rel:
                    continue

                edge = {
                    "source": src_node,
                    "target": tgt,
                    "cite_id": c["cite_id"],
                    "status": "VALIDATED",
                    "method": c.get("method", "EXACT_RULE"),
                    "text": c["text"],
                }
                edges.append(edge)

                # Initialize nodes
                if src_node not in nodes:
                    src_meta = self.all_nodes.get(src_node, {})
                    nodes[src_node] = {
                        "title": src_meta.get("title", src_node),
                        "doc_id": src_doc,
                        "anchor": src_meta.get("anchor", ids.to_anchor(src_node)),
                        "incoming": [],
                        "outgoing": [],
                    }
                if tgt not in nodes:
                    tgt_meta = self.all_nodes.get(tgt, {})
                    nodes[tgt] = {
                        "title": tgt_meta.get("title", tgt),
                        "doc_id": tgt_doc,
                        "anchor": tgt_meta.get("anchor", ids.to_anchor(tgt)),
                        "incoming": [],
                        "outgoing": [],
                    }

                # Update adjacency lists
                if tgt not in nodes[src_node]["outgoing"]:
                    nodes[src_node]["outgoing"].append(tgt)
                if src_node not in nodes[tgt]["incoming"]:
                    nodes[tgt]["incoming"].append(src_node)

                # Backlink entry (incoming)
                if tgt not in backlinks:
                    backlinks[tgt] = []
                backlink_entry = {
                    "source": src_node,
                    "anchor": self.all_nodes.get(src_node, {}).get("anchor", ids.to_anchor(src_node)),
                    "doc_id": src_doc,
                    "citation_text": c["text"],
                    "cite_id": c["cite_id"],
                }
                backlinks[tgt].append(backlink_entry)

                # Outgoing entry
                if src_node not in outgoing:
                    outgoing[src_node] = []
                outgoing_entry = {
                    "target": tgt,
                    "anchor": self.all_nodes.get(tgt, {}).get("anchor", ids.to_anchor(tgt)),
                    "doc_id": tgt_doc,
                    "citation_text": c["text"],
                    "cite_id": c["cite_id"],
                }
                outgoing[src_node].append(outgoing_entry)

        return {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "generator": "scripts/citation_engine.py",
                "ngay_tra": self.ngay_tra,
                "counts": {
                    "nodes": len(nodes),
                    "edges": len(edges),
                    "backlinks_targets": len(backlinks),
                    "outgoing_sources": len(outgoing),
                },
            },
            "nodes": nodes,
            "edges": edges,
            "backlinks": backlinks,
            "incoming": backlinks,
            "outgoing": outgoing,
        }

    def save_artifacts(self, citations: list[dict[str, Any]]) -> None:
        """Writes citations.json, citation_graph.json, review_queue.json, candidate_queue.json, unresolved_docs.json."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        reports_dir = self.output_dir.parent / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        # 1. citations.json
        cit_path = self.output_dir / "citations.json"
        cit_data = {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "ngay_tra": self.ngay_tra,
                "nguon_ngay_tra": self.nguon_ngay_tra,
                "so_dan_chieu_theo_ngay_tra": sum(1 for c in citations if c.get("ngay_ap_dung")),
                "tai_lieu_nguon": dict(sorted(self.tai_lieu_nguon.items())),
                "total_citations": len(citations),
                "by_status": {
                    "VALIDATED": sum(1 for c in citations if c.get("status") == "VALIDATED"),
                    "SAME_DOC_DEFAULT": sum(1 for c in citations if c.get("status") == "SAME_DOC_DEFAULT"),
                    "AMBIGUOUS": sum(1 for c in citations if c.get("status") == "AMBIGUOUS"),
                    "UNRESOLVED": sum(1 for c in citations if c.get("status") == "UNRESOLVED"),
                    "NOT_A_CITATION": sum(1 for c in citations if c.get("status") == "NOT_A_CITATION"),
                },
            },
            "citations": citations,
        }
        with open(cit_path, "w", encoding="utf-8") as f:
            json.dump(cit_data, f, ensure_ascii=False, indent=2)

        # 2. citation_graph.json
        graph = self.generate_graph(citations)
        graph_path = self.output_dir / "citation_graph.json"
        with open(graph_path, "w", encoding="utf-8") as f:
            json.dump(graph, f, ensure_ascii=False, indent=2)

        # 3. review_queue.json (AMBIGUOUS citations for human review)
        review_queue = [c for c in citations if c.get("status") == "AMBIGUOUS"]
        rq_path = self.output_dir / "review_queue.json"
        with open(rq_path, "w", encoding="utf-8") as f:
            json.dump({"total": len(review_queue), "queue": review_queue}, f, ensure_ascii=False, indent=2)

        # 4. candidate_queue.json (SAME_DOC_DEFAULT candidate citations)
        candidate_queue = [c for c in citations if c.get("status") == "SAME_DOC_DEFAULT"]
        cq_path = self.output_dir / "candidate_queue.json"
        with open(cq_path, "w", encoding="utf-8") as f:
            json.dump({"total": len(candidate_queue), "candidates": candidate_queue}, f, ensure_ascii=False, indent=2)

        # 5. unresolved_docs.json
        unresolved = [c for c in citations if c.get("status") == "UNRESOLVED"]
        unr_path = reports_dir / "unresolved_docs.json"
        with open(unr_path, "w", encoding="utf-8") as f:
            json.dump({"total": len(unresolved), "unresolved": unresolved}, f, ensure_ascii=False, indent=2)


TRANG_THAI_HOP_LE = ("VALIDATED", "SAME_DOC_DEFAULT", "AMBIGUOUS", "UNRESOLVED", "NOT_A_CITATION")
TRANG_THAI_KHONG_DICH = ("AMBIGUOUS", "UNRESOLVED", "NOT_A_CITATION")


def kiem_do_phu(engine: "CitationEngine", output_dir: Path, toi_da_mau: int = 5) -> dict[str, Any]:
    """Công đoạn AUDIT (v2.1 §20): kiểm dữ liệu dẫn chiếu ĐÃ GHI ở output_dir (đọc lại từ tệp).

    Lỗi S4 của rà soát kiến trúc 12/11/2026: `--coverage-audit` chỉ chạy lại công đoạn CITE, không có điều kiện
    hỏng. Nay kiểm (mỗi dòng lỗi một vi phạm; có lỗi → không đạt, main() thoát mã 1):
      1. Độ phủ: dò lại mọi đoạn nhắc trong kho ngữ liệu (Stage 1) — mỗi đoạn dò được phải có đúng một bản ghi
         trong citations.json (không rơi đoạn nhắc), mỗi bản ghi phải ứng với một đoạn dò được (không bản ghi thừa);
         tổng và số theo trạng thái ở metadata khớp số bản ghi; cite_id không trùng; trạng thái cuối hợp lệ.
      2. Không mồ côi: nút nguồn của mọi bản ghi và nút đích của mọi dẫn chiếu VALIDATED có trong kho ngữ liệu
         (kể cả đích do người duyệt ghi ở review_decisions.json); VALIDATED phải có đích; AMBIGUOUS, UNRESOLVED,
         NOT_A_CITATION không được có đích.
      3. Đồ thị khớp bản ghi: các cạnh, dẫn chiếu ngược của citation_graph.json đúng bằng đồ thị dựng lại từ
         citations.json; mọi đầu cạnh là nút có thật.
      4. Hàng chờ khớp: review_queue (AMBIGUOUS), candidate_queue (SAME_DOC_DEFAULT), unresolved_docs (UNRESOLVED).
    """
    loi: list[str] = []
    so_lieu: dict[str, Any] = {}

    def doc(tep: Path) -> Any:
        try:
            return json.loads(tep.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            loi.append(f"không đọc được {tep.name}: {exc}")
            return None

    def mau(ds: list[Any]) -> str:
        return ", ".join(str(x) for x in ds[:toi_da_mau]) + (" …" if len(ds) > toi_da_mau else "")

    output_dir = Path(output_dir)
    du_lieu = doc(output_dir / "citations.json")
    do_thi = doc(output_dir / "citation_graph.json")
    if not isinstance(du_lieu, dict) or not isinstance(du_lieu.get("citations"), list):
        loi.append("citations.json thiếu danh sách 'citations'")
        return {"dat": False, "loi": loi, "so_lieu": so_lieu}
    ban_ghi = du_lieu["citations"]
    meta = du_lieu.get("metadata") or {}

    # 1. Độ phủ
    do_duoc: dict[str, str] = {}
    for doc_id in sorted(engine.canonical_docs.keys()):
        for m, _vi_tri, cite_id in engine.cac_doan_nhac(doc_id):
            do_duoc[cite_id] = f"{m['source_node']} «{m['raw_text'][:60]}»"
    dem_id: dict[str, int] = {}
    for c in ban_ghi:
        dem_id[str(c.get("cite_id"))] = dem_id.get(str(c.get("cite_id")), 0) + 1
    trung = sorted(k for k, v in dem_id.items() if v > 1)
    roi = sorted(set(do_duoc) - set(dem_id))
    thua = sorted(set(dem_id) - set(do_duoc))
    if trung:
        loi.append(f"{len(trung)} cite_id trùng trong citations.json: {mau(trung)}")
    if roi:
        loi.append(f"rơi {len(roi)} đoạn nhắc (dò được nhưng không có bản ghi): {mau([do_duoc[k] for k in roi])}")
    if thua:
        loi.append(f"{len(thua)} bản ghi thừa (không ứng với đoạn nhắc nào dò được): {mau(thua)}")
    if meta.get("total_citations") != len(ban_ghi):
        loi.append(f"metadata ghi {meta.get('total_citations')} dẫn chiếu, tệp có {len(ban_ghi)} bản ghi")
    theo_trang_thai = {t: sum(1 for c in ban_ghi if c.get("status") == t) for t in TRANG_THAI_HOP_LE}
    if (meta.get("by_status") or {}) != theo_trang_thai:
        loi.append(f"metadata by_status {meta.get('by_status')} khác số đếm lại {theo_trang_thai}")
    la = [str(c.get("cite_id")) for c in ban_ghi if c.get("status") not in TRANG_THAI_HOP_LE]
    if la:
        loi.append(f"{len(la)} bản ghi không có trạng thái cuối hợp lệ: {mau(la)}")

    # 2. Không mồ côi
    nut = engine.all_nodes
    nguon_mo_coi = sorted({str((c.get("source") or {}).get("node")) for c in ban_ghi
                           if (c.get("source") or {}).get("node") not in nut})
    if nguon_mo_coi:
        loi.append(f"{len(nguon_mo_coi)} nút nguồn mồ côi (không có trong kho ngữ liệu): {mau(nguon_mo_coi)}")
    dich_mo_coi = sorted({f"{c.get('cite_id')}→{t}" for c in ban_ghi if c.get("status") == "VALIDATED"
                          for t in c.get("targets") or [] if t not in nut})
    if dich_mo_coi:
        loi.append(f"{len(dich_mo_coi)} nút đích mồ côi của dẫn chiếu VALIDATED: {mau(dich_mo_coi)}")
    khong_dich = [str(c.get("cite_id")) for c in ban_ghi if c.get("status") == "VALIDATED" and not c.get("targets")]
    if khong_dich:
        loi.append(f"{len(khong_dich)} dẫn chiếu VALIDATED không có đích: {mau(khong_dich)}")
    co_dich = [str(c.get("cite_id")) for c in ban_ghi if c.get("status") in TRANG_THAI_KHONG_DICH and c.get("targets")]
    if co_dich:
        loi.append(f"{len(co_dich)} dẫn chiếu không liên kết (AMBIGUOUS/UNRESOLVED/NOT_A_CITATION) lại có đích: "
                   f"{mau(co_dich)}")

    # 3. Đồ thị khớp bản ghi
    so_canh = 0
    if isinstance(do_thi, dict) and isinstance(do_thi.get("edges"), list):
        def khoa_canh(ds: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
            return sorted((str(e.get("source")), str(e.get("target")), str(e.get("cite_id"))) for e in ds)

        canh = do_thi["edges"]
        so_canh = len(canh)
        hop_le = [c for c in ban_ghi if isinstance(c.get("source"), dict) and c.get("cite_id")]
        dung_lai = khoa_canh(engine.generate_graph(hop_le)["edges"])
        if khoa_canh(canh) != dung_lai:
            thieu = sorted(set(dung_lai) - set(khoa_canh(canh)))
            du = sorted(set(khoa_canh(canh)) - set(dung_lai))
            loi.append(f"cạnh đồ thị khác bản ghi: thiếu {len(thieu)} ({mau(thieu)}), thừa {len(du)} ({mau(du)}); "
                       f"đồ thị {len(canh)} cạnh, dựng lại từ bản ghi {len(dung_lai)}")
        dau_mo_coi = sorted({str(x) for e in canh for x in (e.get("source"), e.get("target")) if x not in nut})
        if dau_mo_coi:
            loi.append(f"{len(dau_mo_coi)} đầu cạnh đồ thị không phải nút có thật: {mau(dau_mo_coi)}")
        nguoc = do_thi.get("backlinks") or {}
        cap_nguoc = sorted((str(b.get("source")), str(t), str(b.get("cite_id"))) for t, ds in nguoc.items() for b in ds)
        if cap_nguoc != khoa_canh(canh):
            loi.append(f"dẫn chiếu ngược ({len(cap_nguoc)}) không khớp từng cạnh ({len(canh)})")
    else:
        loi.append("citation_graph.json thiếu danh sách 'edges'")

    # 4. Hàng chờ
    reports_dir = output_dir.parent / "reports"
    for tep, khoa, trang_thai in ((output_dir / "review_queue.json", "queue", "AMBIGUOUS"),
                                  (output_dir / "candidate_queue.json", "candidates", "SAME_DOC_DEFAULT"),
                                  (reports_dir / "unresolved_docs.json", "unresolved", "UNRESOLVED")):
        hang = doc(tep)
        if not isinstance(hang, dict):
            continue
        co = sorted(str(c.get("cite_id")) for c in (hang.get(khoa) or []))
        can = sorted(str(c.get("cite_id")) for c in ban_ghi if c.get("status") == trang_thai)
        if co != can or hang.get("total") != len(can):
            loi.append(f"{tep.name}: {len(co)} mục (total {hang.get('total')}), citations.json có {len(can)} "
                       f"{trang_thai}")

    so_lieu.update({"doan_nhac_do_duoc": len(do_duoc), "ban_ghi": len(ban_ghi), "roi": len(roi), "thua": len(thua),
                    "nut_nguon_mo_coi": len(nguon_mo_coi), "nut_dich_mo_coi": len(dich_mo_coi), "canh": so_canh,
                    "theo_trang_thai": theo_trang_thai})
    return {"dat": not loi, "loi": loi, "so_lieu": so_lieu}


def parse_args():
    parser = argparse.ArgumentParser(description="5-Stage Citation Engine & Graph Generator")
    parser.add_argument("--all", action="store_true", help="Process all documents in corpus")
    parser.add_argument("--doc-id", type=str, help="Process a single document by doc_id")
    parser.add_argument("--docs-dir", type=Path, default=PROJECT_ROOT / "data" / "documents", help="Documents directory")
    parser.add_argument("--config-dir", type=Path, default=PROJECT_ROOT / "data" / "config", help="Config directory")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "data" / "citations", help="Output directory")
    parser.add_argument("--coverage-audit", action="store_true",
                        help="Process all documents, then audit what was written (coverage, zero orphans, graph, "
                             "queues); exit 1 on any violation")
    parser.add_argument("--ngay-tra", type=str, default=None, help="Ngày tra YYYY-MM-DD (mặc định: hôm nay)")
    return parser.parse_args()


def main():
    args = parse_args()
    engine = CitationEngine(args.docs_dir, args.config_dir, args.output_dir, ngay_tra=args.ngay_tra)

    print("=" * 65)
    print("5-STAGE CITATION ENGINE (Plan v2.1 §11)")
    print("=" * 65)
    print(f"Indexed {len(engine.all_nodes)} canonical nodes across documents.")
    print(f"Loaded {len(engine.doc_map)} documents in registry, {len(engine.alias_map)} aliases.")

    if args.doc_id:
        citations = engine.process_document(args.doc_id)
        print(f"\nProcessed {args.doc_id}: {len(citations)} mentions extracted.")
        engine.save_artifacts(citations)
    elif args.all or args.coverage_audit or len(sys.argv) == 1:
        citations = engine.process_all()
        print(f"\nProcessed all corpus documents: {len(citations)} total mentions extracted.")
        engine.save_artifacts(citations)

        by_status = {}
        for c in citations:
            st = c.get("status")
            by_status[st] = by_status.get(st, 0) + 1

        print("\nCitation Status Breakdown:")
        for st, count in sorted(by_status.items()):
            print(f"  {st:20}: {count}")

        graph_path = args.output_dir / "citation_graph.json"
        with open(graph_path, "r", encoding="utf-8") as f:
            graph = json.load(f)
        print(f"\nCitation Graph Summary:")
        print(f"  Nodes: {len(graph['nodes'])}")
        print(f"  Edges: {len(graph['edges'])}")
        print(f"  Backlink targets: {len(graph['backlinks'])}")

        if args.coverage_audit:
            # Công đoạn AUDIT: đọc lại các tệp vừa ghi và kiểm; có vi phạm thì thoát mã 1.
            kq = kiem_do_phu(engine, args.output_dir)
            sl = kq["so_lieu"]
            print("\nCoverage & Zero-Orphan Audit:")
            print(f"  Mentions detected : {sl.get('doan_nhac_do_duoc')}")
            print(f"  Records on disk   : {sl.get('ban_ghi')} (dropped {sl.get('roi')}, spurious {sl.get('thua')})")
            print(f"  Orphan sources    : {sl.get('nut_nguon_mo_coi')}")
            print(f"  Orphan targets    : {sl.get('nut_dich_mo_coi')}")
            print(f"  Graph edges       : {sl.get('canh')}")
            for dong in kq["loi"]:
                print(f"  [VI PHẠM] {dong}")
            print(f"Audit Verdict: {'PASSED (Exit 0)' if kq['dat'] else 'FAILED (Exit 1)'}")
            if not kq["dat"]:
                sys.exit(1)
    else:
        print("Please specify --all or --doc-id <doc_id>")
        sys.exit(1)


if __name__ == "__main__":
    main()
