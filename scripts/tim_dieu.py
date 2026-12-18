"""scripts/tim_dieu.py
Tìm Điều theo câu hỏi cho Claude (đề xuất Đ4, rà soát 08/11/2026 — đường trả lời chính của phương án 1.3).

Câu hỏi → các Điều, Phụ lục và đoạn của văn bản không chia Điều trong kho ngữ liệu, mỗi kết quả kèm:
  - tình trạng tại ngày tra (gọi tra_cuu.tai_ngay: tình trạng văn bản, tình trạng Điều, hàng sửa đổi đã/chưa hiệu lực);
  - Điều của văn bản sửa đổi và Điều quy định ngày hiệu lực của văn bản sửa đó;
  - Điều mà Điều này dẫn chiếu tới (VALIDATED) và Điều của văn bản khác dẫn chiếu riêng tới Điều này (thường là văn
    bản hướng dẫn; bỏ câu liệt kê nhiều Điều như "Nghị định này quy định chi tiết Điều 6, Điều 7, …");
  - nhắc kiểm tra lại thẻ quá 30 ngày (câu mở 22);
  - văn bản mà Điều này sửa đổi, bổ sung, bãi bỏ (đọc câu dẫn "Sửa đổi … của Luật X số …"); văn bản bị sửa chưa nạp vào
    kho ngữ liệu hoặc không nhận ra trong danh mục → cảnh báo CHƯA ĐỦ CƠ SỞ (bài học 5 rà soát 08/11/2026: câu hỏi về
    thuế GTGT trả Điều 4 Luật 90/2025 — điều sửa Luật Thuế GTGT chưa nạp — mà không cảnh báo).
Chỉ đọc dữ liệu trên máy (data/documents, data/citations, data/config, thẻ và sua-doi.yaml của thư viện); không gọi
mạng, không ghi tệp. Công cụ chỉ tìm và xếp hạng, không kết luận pháp lý: đọc nguyên văn bằng tra_cuu.py --chu.

Cách tìm:
  1. Nhận tên văn bản trong câu hỏi (registry.json: tên, tên ngắn, bí danh, số hiệu; dạng "số/năm"). Văn bản trong kho
     ngữ liệu → ưu tiên Điều của văn bản đó; văn bản chỉ có trong danh mục → cảnh báo "chưa nạp vào kho ngữ liệu".
  2. "Điều N", "khoản K Điều N", "điểm x khoản K Điều N" đi kèm tên văn bản → đưa thẳng Điều đó lên đầu.
  3. Phần còn lại của câu: thêm thuật ngữ cho từ thông dụng (data/config/tu_thong_dung.json), chấm BM25 trên từ đơn
     và cặp từ liền nhau, cộng điểm khi trùng tiêu đề Điều; mỗi văn bản tối đa 5 Điều (--toi-da-moi-van-ban để đặt
     trần cứng khác).
     Ưu tiên văn bản còn hiệu lực (B8 sau đợt nạp N1, anh Dũng chọn 22/11/2026): Điều của văn bản hết hiệu lực tại ngày
     tra được nửa điểm (trừ văn bản nêu tên trong câu hỏi); IDF và độ dài trung bình của BM25 tính trên các văn bản
     không có ngày hết hiệu lực trong thẻ — nạp thêm văn bản cũ không làm đổi trọng số của văn bản đang áp dụng.
  4. Thêm ngoài danh sách chính (sửa 11/11/2026 theo chẩn đoán bộ câu viết mù thứ ba — N01, N05, N09):
     - Điều có điểm thuộc --so hạng đầu chung nhưng bị trần mỗi văn bản chặn (một văn bản áp đảo); không thêm khi
       người gọi tự đặt trần;
     - Điều đứng đầu của mỗi văn bản trong 4 văn bản điểm cao nhất (điểm từ một nửa điểm cao nhất trở lên) — câu hỏi
       thuộc hai luật thì luật thứ hai vẫn có chỗ;
     - Điều quy định hiệu lực thi hành của mỗi văn bản được nêu tên trong câu hỏi (kèm hàng sửa đổi của Điều đó).
  5. Nhiều cách hỏi một lượt (hướng A, anh Dũng chọn 11/11/2026 — thay cho việc mở rộng thêm bảng từ thông dụng): người
     gọi đưa câu hỏi gốc và các cách hỏi khác (đổi lời thường sang thuật ngữ, tách từng ý); mỗi cách hỏi tìm riêng theo
     các bước 1–4 rồi gộp. Gộp chỉ thêm, không bỏ: kết quả chứa mọi Điều của từng cách hỏi, mỗi Điều một lần, ghi cách
     hỏi nào tìm ra và ở hạng nào. Thứ tự: Điều chỉ định đích danh trước; rồi theo tổng 1/hạng qua các cách hỏi (Điều
     được nhiều cách hỏi tìm ra, hạng cao, đứng trên). Điểm BM25 của các cách hỏi khác nhau không so được với nhau nên
     không dùng để xếp. Cảnh báo riêng của một cách hỏi ghi kèm số cách hỏi; một cách hỏi thì kết quả như cũ.

Dùng:
  python scripts/tim_dieu.py "Xin chủ trương đầu tư thì cơ quan nào có thẩm quyền quyết?"
  python scripts/tim_dieu.py "Khoản 3 Điều 34 Luật Đầu tư" --tai-ngay 2026-11-08 --json
  python scripts/tim_dieu.py "Nhà đang cầm ngân hàng có bán được không?" "thế chấp nhà ở" "điều kiện nhà ở tham gia giao dịch"
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hieu_luc_rieng
import ids
import tra_cuu

ROOT = Path(__file__).resolve().parent.parent
LOAI_DON_VI = ("ARTICLE", "APPENDIX")
# Chỉ từ để hỏi: các từ khác (kể cả "có", "của") để BM25 tự hạ bằng IDF.
TU_DUNG = frozenset("gì nào không những bao nhiêu sao hay hỏi vậy là thì thế ai đâu ạ nhỉ à".split())
K1, B = 1.2, 0.75
HE_SO_TIEU_DE = 1.0
HE_SO_VAN_BAN_NHAN_RA = 1.5
TRAN_DAN_CHIEU_RIENG = 3  # câu dẫn chiếu tới quá 3 Điều là câu liệt kê, không tính là hướng dẫn riêng
SO_KET_QUA = 10  # 8 → 10: B8 sau đợt nạp N1 (anh Dũng chọn 22/11/2026)
HE_SO_HET_HIEU_LUC = 0.5  # Điều của văn bản hết hiệu lực tại ngày tra (không nêu tên trong câu hỏi): nửa điểm
TINH_TRANG_HET = "hết hiệu lực"
TOI_DA_MOI_VAN_BAN = 5
SO_VAN_BAN_BAO_DAM = 4  # Điều đứng đầu của mỗi văn bản trong 4 văn bản điểm cao nhất luôn có chỗ
TY_LE_BAO_DAM = 0.5     # … khi điểm của Điều đó từ một nửa điểm cao nhất trở lên
TOI_DA_CACH_HOI = 6     # số cách hỏi tối đa một lượt (mỗi cách hỏi ra 10–14 Điều)
LY_DO_CHI_DINH = "chỉ định trong câu hỏi"
LY_DO_TRUNG_CHU = "trùng chữ"
LY_DO_VUOT_TRAN = "trùng chữ — điểm thuộc nhóm đầu, thêm ngoài trần mỗi văn bản"
LY_DO_DAU_VAN_BAN = "trùng chữ — Điều đứng đầu của văn bản này"
LY_DO_HIEU_LUC = "Điều hiệu lực thi hành của văn bản nêu trong câu hỏi"
# C4 (học từ kỹ năng tư vấn bên ngoài, AI kiểm toán chọn 05/12/2026): văn bản nêu tên đã hết hiệu lực tại ngày tra và
# có văn bản thay thế (registry superseded_by) trong kho ngữ liệu, đã có hiệu lực tại ngày tra → thêm ngoài danh sách
# chính tối đa SO_DIEU_CHUYEN_TIEP Điều chuyển tiếp của văn bản thay thế, kèm một dòng cảnh báo nêu đủ mã các Điều đó.
LY_DO_CHUYEN_TIEP = "Điều chuyển tiếp của văn bản thay thế văn bản nêu trong câu hỏi (văn bản đó hết hiệu lực tại ngày tra)"
SO_DIEU_CHUYEN_TIEP = 2
TINH_TRANG_DA_CO_HIEU_LUC = ("còn hiệu lực", "hết hiệu lực một phần")
# Nhận diện Điều chuyển tiếp: tiêu đề Điều, hoặc tiêu đề Chương/Mục chứa nó có «chuyển tiếp» (tiêu đề Điều cũng xét
# «… trước ngày … có hiệu lực/thi hành», «khi … này có hiệu lực»). Đo 05/12/2026: NĐ 96/2026 11 Điều (Chương «Quy định
# chuyển tiếp»), Luật 58/2024 Điều 103, Luật 143/2025 Điều 52.
_RE_TIEU_DE_CHUYEN_TIEP = re.compile(r"chuyển tiếp|trước ngày .*(?:có hiệu lực|thi hành)|khi .* này có hiệu lực")
CHUA_DU = tra_cuu.CHUA_DU

# Bỏ dấu kiểu cũ ("hoà", "thuỷ") về kiểu mới ở cuối âm tiết; áp cho cả văn bản và câu hỏi nên luôn nhất quán.
_DAU_CU = {"oà": "òa", "oá": "óa", "oả": "ỏa", "oã": "õa", "oạ": "ọa", "oè": "òe", "oé": "óe", "oẻ": "ỏe",
           "oẽ": "õe", "oẹ": "ọe", "uỳ": "ùy", "uý": "úy", "uỷ": "ủy", "uỹ": "ũy", "uỵ": "ụy"}
_RE_DAU_CU = re.compile("(" + "|".join(_DAU_CU) + r")(?!\w)")
_RE_TU = re.compile(r"\w+")
# Câu mở đầu một lệnh sửa văn bản khác (bài học 5 rà soát 08/11/2026): tiêu đề Điều hoặc khoản, điểm bắt đầu bằng
# động từ sửa đổi và nêu một văn bản có tên riêng ("… của Luật Thuế giá trị gia tăng", "… Nghị định số 19/2026/NĐ-CP").
_RE_CAU_SUA = re.compile(r"^\s*(?:điều\s+\d+[a-zđ]?\.\s*|\d+[a-zđ]?\.\s*|[a-zđ]\)\s*)?"
                         r"(?:sửa đổi|bổ sung|bãi bỏ|thay thế|thay cụm từ|thay từ|bỏ cụm từ|bỏ từ)(?!\w)", re.I)
_RE_NEU_VB = re.compile(r"(?<!\w)(?:bộ luật|luật|pháp lệnh|nghị định|nghị quyết|thông tư)\s+(số\s+\d|[^\W\d_])", re.I)
# Sau tên văn bản: hết câu, dấu câu hoặc từ nối — "Luật Đầu tư" không được khớp vào "Luật Đầu tư công".
# Số hiệu đầy đủ trong câu hỏi («67/2014/QH13», «143/2025/NĐ-CP»): số/năm/ký hiệu bắt đầu bằng chữ (câu 57).
_RE_SO_HIEU_DU = re.compile(r"(?<![\w/])(\d{1,4})/(\d{4})/([^\W\d_][^\s,;:()“”\"]*)")
_SAU_TEN = r"(?=\s*(?:$|[,.;:)(“”\"]|(?:số|năm|ngày|đã|như|và|tại|được|về)(?!\w)))"


class LoiTimDieu(Exception):
    pass


# ------------------------------------------------------------------ chữ

def chuan(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    return _RE_DAU_CU.sub(lambda m: _DAU_CU[m.group(1)], s)


def tach_tu(s: str) -> list[str]:
    return _RE_TU.findall(chuan(s))


def cap_tu(tu: list[str]) -> list[str]:
    return [f"{a} {b}" for a, b in zip(tu, tu[1:])]


def so_hieu_chuan(s: str) -> str:
    """"03/2022/QH15" → "3/2022/qh15" (bỏ số 0 đầu, chữ thường) để so số hiệu."""
    return re.sub(r"^0+(?=\d)", "", chuan(s).replace("ð", "đ").strip())


def la_so_hieu(chu: str) -> bool:
    """Mục nhận tên là số hiệu («143/2025», bí danh «143 2025 qh15»), không phải tên văn bản (câu 57, kiểm toán 16b)."""
    return "/" in chu or re.match(r"\d{1,4} \d{4}(?: |$)", chu) is not None


def cau_sua_doi(chu: str) -> list[tuple[str, str]]:
    """Các dòng mở đầu lệnh sửa văn bản khác trong chữ của một Điều (tiêu đề, câu dẫn khoản, điểm) → [(dòng, phần nêu
    văn bản bị sửa)]. Phần nêu bỏ chữ trong ngoặc kép (nội dung mới, căn cứ cũ/mới) và cắt trước "như sau",
    "đã được sửa đổi … theo Luật số …" (các văn bản đã sửa văn bản bị sửa, không phải văn bản bị sửa)."""
    ra: dict[str, str] = {}
    for dong in chu.split("\n"):
        d = re.sub(r"\s+", " ", unicodedata.normalize("NFC", dong)).strip()
        if not d or not _RE_CAU_SUA.match(d):
            continue
        p = re.sub(r"“[^”]*”|\"[^\"]*\"", " ", d)
        p = re.split(r"(?i)\snhư sau\b|\s(?:đã\s+)?được\s+(?:sửa đổi|bổ sung)", p)[0]
        if any(m.group(1)[0].isupper() or m.group(1).lower().startswith("số") for m in _RE_NEU_VB.finditer(p)):
            ra.setdefault(d, p)
    return list(ra.items())


def tu_cau_hoi(tu: list[str]) -> list[str]:
    """Từ đơn (bỏ từ để hỏi) và cặp từ liền nhau không chứa từ để hỏi."""
    don = [t for t in tu if t not in TU_DUNG]
    cap = [f"{a} {b}" for a, b in zip(tu, tu[1:]) if a not in TU_DUNG and b not in TU_DUNG]
    return list(dict.fromkeys(don + cap))


# ------------------------------------------------------------------ chỉ mục BM25

class ChiMuc:
    """BM25 trên từ đơn và cặp từ của mỗi đơn vị (Điều, Phụ lục); tiêu đề chấm riêng. Đơn vị của văn bản trong
    `bo_thong_ke` vẫn được chấm điểm nhưng không tính vào số đơn vị, số đơn vị chứa từ (IDF) và độ dài trung bình."""

    def __init__(self, chu: dict[str, str], tieu_de: dict[str, str], bo_thong_ke: frozenset[str] = frozenset()):
        self.ma = sorted(chu)
        self.dai: list[int] = []
        self.dang: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.dang_tieu_de: dict[str, list[int]] = defaultdict(list)
        for i, m in enumerate(self.ma):
            tu = tach_tu(chu[m])
            self.dai.append(len(tu))
            for t, n in (Counter(tu) + Counter(cap_tu(tu))).items():
                self.dang[t].append((i, n))
            td = tach_tu(tieu_de.get(m, ""))
            for t in set(td) | set(cap_tu(td)):
                self.dang_tieu_de[t].append(i)
        self.ngoai_tk = [tra_cuu.doc_id_cua(m) in bo_thong_ke for m in self.ma]
        self.n = sum(1 for x in self.ngoai_tk if not x)
        self.dai_tb = (sum(d for d, x in zip(self.dai, self.ngoai_tk) if not x) / self.n) if self.n else 1.0

    def so_chua(self, t: str) -> int:
        """Số đơn vị (trong phần thống kê) chứa từ `t`."""
        return sum(1 for i, _ in self.dang.get(t, ()) if not self.ngoai_tk[i])

    def idf(self, t: str) -> float:
        df = self.so_chua(t)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def co_tu(self, t: str) -> bool:
        return t in self.dang

    def cham(self, tu: list[str]) -> dict[str, float]:
        diem: dict[int, float] = defaultdict(float)
        for t in tu:
            w = self.idf(t)
            for i, n in self.dang.get(t, ()):
                diem[i] += w * n * (K1 + 1) / (n + K1 * (1 - B + B * self.dai[i] / self.dai_tb))
            for i in self.dang_tieu_de.get(t, ()):
                diem[i] += HE_SO_TIEU_DE * w
        return {self.ma[i]: d for i, d in diem.items() if d > 0}


# ------------------------------------------------------------------ kho tìm

class KhoTim:
    """Dữ liệu cho một lượt tìm: cây nút, danh mục văn bản, dẫn chiếu, bảng sửa đổi, thẻ, từ thông dụng."""

    def __init__(self, cay: tra_cuu.CayNut, registry: dict[str, Any], dan_chieu: list[dict[str, Any]],
                 metadata: dict[str, Any], tu_thong_dung: list[dict[str, Any]],
                 hang: list[dict[str, Any]] | None, cac_the: dict[str, dict[str, Any]] | None,
                 loi_hieu_luc: str = "", rieng: dict[str, dict[str, Any]] | None = None):
        self.cay, self.metadata = cay, metadata
        self.hang, self.cac_the, self.loi_hieu_luc = hang, cac_the, loi_hieu_luc
        self.rieng = rieng or {}  # bảng hiệu lực riêng từng điều, khoản (L7, hieu_luc_rieng.doc_bang)
        self.van_ban = {d["doc_id"]: d for d in registry.get("documents") or []}
        # Giữ tập Điều và Phụ lục cho các nơi lấy mẫu theo mã (hoi_sinh). Chỉ Tìm Điều chấm thêm đoạn.
        self.don_vi = {m: n for m, n in cay.nut.items() if n.get("type") in LOAI_DON_VI}
        co_dieu = {tra_cuu.doc_id_cua(m) for m, n in self.don_vi.items() if n["type"] == "ARTICLE"}
        doan = {m: n for m, n in cay.nut.items() if n.get("type") == "DOAN" and tra_cuu.doc_id_cua(m) not in co_dieu}
        self.don_vi_cham = self.don_vi | doan
        # «Đoạn N» là nhãn vị trí tự sinh, không phải tiêu đề để cộng điểm.
        self.tieu_de_cham = {m: str(n.get("title") or re.sub(r"^PL-", "Phụ lục ", m.split("::")[-1]))
                             for m, n in self.don_vi.items()}
        self.tieu_de = self.tieu_de_cham | {m: ids.nhan_nut(m) for m in doan}
        # văn bản có ngày hết hiệu lực trong thẻ: không tính vào trọng số BM25 (không phụ thuộc ngày tra)
        self.bo_thong_ke = frozenset(d for d, t in (cac_the or {}).items() if (t or {}).get("ngay_het_hieu_luc"))
        self._het: dict[tuple[str, date, date | None], bool] = {}
        # Đoạn thường ngắn hơn Điều. Tính IDF và độ dài trung bình riêng để giữ nguyên điểm Điều, Phụ lục.
        self.chi_muc = ChiMuc({m: cay.chu(m) for m in self.don_vi}, self.tieu_de_cham, self.bo_thong_ke)
        self.chi_muc_doan = ChiMuc({m: cay.chu(m) for m in doan}, {}, self.bo_thong_ke)
        self.chuyen_tiep = self._dieu_chuyen_tiep()
        self.tu_thong_dung = [(chuan(r["thong_dung"]), [chuan(t) for t in r["thuat_ngu"]]) for r in tu_thong_dung]
        self._bang_ten()
        self._do_thi(dan_chieu)

    # -- danh mục tên văn bản
    def _bang_ten(self) -> None:
        ten: dict[str, set[str]] = defaultdict(set)
        ten_tho: dict[str, set[str]] = defaultdict(set)  # tên giữ dấu câu, để khớp trong câu sửa đổi
        self.theo_so: dict[str, set[str]] = defaultdict(set)
        for did, d in self.van_ban.items():
            for t in [d.get("title") or "", *(d.get("short_names") or []), *(d.get("aliases") or [])]:
                k = " ".join(tach_tu(t))
                if len(k) >= 6:
                    ten[k].add(did)
                    ten_tho[re.sub(r"\s+", " ", chuan(t)).strip()].add(did)
            if d.get("number"):
                self.theo_so[so_hieu_chuan(str(d["number"]))].add(did)
        self.ten = sorted(ten.items(), key=lambda kv: -len(kv[0]))
        self.ten_tho = sorted(ten_tho.items(), key=lambda kv: -len(kv[0]))

    # -- văn bản bị sửa bởi một Điều (bài học 5 rà soát 08/11/2026)
    def _khop_van_ban(self, phan: str, amends: list[str]) -> list[tuple[str | None, str]]:
        """Văn bản nêu trong phần nêu văn bản bị sửa → [(doc_id hoặc None nếu ngoài danh mục, số hiệu hoặc "")].
        Có số hiệu thì theo số hiệu; không thì theo tên (dài trước, không khớp vào tên dài hơn — "Luật Đầu tư" không
        khớp "Luật Đầu tư công"); tên ứng với nhiều văn bản thì lấy văn bản thuộc danh sách `amends` nếu có."""
        ra: list[tuple[str | None, str]] = []
        for m in re.finditer(r"(?<![\w/])(\d{1,4}/\d{4}/[^\s,;.:()“”\"]+)", unicodedata.normalize("NFC", phan)):
            so = m.group(1)
            ids = sorted(self.theo_so.get(so_hieu_chuan(so), ()))
            ra += [(x, so) for x in ids] or [(None, so)]
        if ra:
            return list(dict.fromkeys(ra))
        s = re.sub(r"\s+", " ", chuan(phan))
        dung = [False] * len(s)
        for t, ids in self.ten_tho:
            for m in re.finditer(r"(?<!\w)" + re.escape(t) + _SAU_TEN, s):
                if not any(dung[m.start():m.end()]):
                    dung[m.start():m.end()] = [True] * (m.end() - m.start())
                    chon = [x for x in sorted(ids) if x in amends] or sorted(ids)
                    ra += [(x, "") for x in chon]
        return list(dict.fromkeys(ra))

    def van_ban_bi_sua(self, ma: str) -> list[dict[str, Any]]:
        """Văn bản mà đơn vị `ma` sửa đổi, bổ sung, bãi bỏ (đọc từ câu dẫn của lệnh sửa, không dựa vào `amends` —
        luật chính như Luật Đất đai cũng sửa luật khác ở điều khoản cuối). Câu sửa không nhận ra văn bản nào trong
        danh mục → mục doc_id None, số hiệu "" (không nhận ra văn bản bị sửa)."""
        did = tra_cuu.doc_id_cua(ma)
        amends = list((self.van_ban.get(did) or {}).get("amends") or [])
        ra: dict[str, dict[str, Any]] = {}
        for cau, phan in cau_sua_doi(self.cay.chu(ma)):
            khop = self._khop_van_ban(phan, amends)
            vb = [(x, so) for x, so in khop if x != did]
            if khop and not vb:  # chỉ nêu chính văn bản này
                continue
            for x, so in vb or [(None, "")]:
                k = x or so_hieu_chuan(so) or cau
                if k not in ra:
                    nhan = self.nhan_vb(x) if x else (f"văn bản số {so} (không có trong danh mục)" if so else None)
                    ra[k] = {"doc_id": x, "so_hieu": so, "nhan": nhan, "trong_kho": bool(x) and self.trong_kho(x),
                             "cau": cau}
        return list(ra.values())

    def trong_kho(self, did: str) -> bool:
        return (self.van_ban.get(did) or {}).get("status") == "IN_CORPUS"

    def nhan_van_ban(self, cau: str) -> tuple[list[dict[str, Any]], str]:
        """Tên văn bản trong câu hỏi (dài trước, không chồng nhau) → [{doc_id…, vi_tri}], câu đã bỏ phần tên."""
        nhan, con_lai, _, _ = self._nhan_van_ban(cau)
        return nhan, con_lai

    def _co_so_hieu_du(self, so_du: str) -> bool:
        """Số hiệu đầy đủ «143/2025/qh15» có trong danh mục không (so cả ký hiệu; bỏ số 0 đầu, chữ thường, «đ» = «d»)."""
        k = so_hieu_chuan(so_du).replace("đ", "d")
        return any(so_hieu_chuan(str(d.get("number") or "")).replace("đ", "d") == k for d in self.van_ban.values())

    def _nhan_van_ban(self, cau: str) -> tuple[list[dict[str, Any]], str, list[str], list[int]]:
        """Như nhan_van_ban, thêm (câu 57): số hiệu nêu trong câu mà không có trong danh mục («67/2014»), và vị trí các
        lần nêu đó (chặn «Điều N» ghép sang văn bản nêu sau). Ngoài danh mục là: số hiệu đầy đủ (số/năm/ký hiệu) không
        khớp văn bản nào kể cả ký hiệu («143/2025/QH99»), hoặc «N/YYYY» không có trong danh mục đi liền một tên văn bản
        (có hoặc không có «số»). Tên văn bản đi liền số hiệu ngoài danh mục thì bỏ lần nêu tên đó."""
        tu = tach_tu(cau)
        s = " " + " ".join(tu) + " "
        dung = [False] * len(s)
        # Số hiệu đầy đủ trong câu: vị trí trong s → (số «N/YYYY», có trong danh mục cả ký hiệu không)
        dau_tu, p = {}, 1
        for i, m in enumerate(_RE_TU.finditer(chuan(cau))):
            dau_tu[m.start()] = p
            p += len(tu[i]) + 1
        so_du: dict[int, tuple[str, bool]] = {}
        for m in _RE_SO_HIEU_DU.finditer(chuan(cau)):
            if m.start(1) in dau_tu:
                ky_hieu = m.group(3).rstrip(".")
                so_du[dau_tu[m.start(1)]] = (f"{int(m.group(1))}/{m.group(2)}",
                                             self._co_so_hieu_du(f"{m.group(1)}/{m.group(2)}/{ky_hieu}"))
        ra: list[dict[str, Any]] = []
        for k, ids in self.ten:
            for m in re.finditer(re.escape(" " + k + " "), s):
                a, b = m.start() + 1, m.end() - 1
                if any(dung[a:b]):
                    continue
                dung[a:b] = [True] * (b - a)
                ra.append({"ids": sorted(ids), "vi_tri": a, "chu": k})
        ngoai: list[tuple[str, int]] = []  # mọi lần nêu số hiệu ngoài danh mục: («N/YYYY», vị trí trong s)
        for m in re.finditer(r"(?<= )(\d{1,4}) (\d{4})(?= )", s):
            a, b = m.start(), m.end()
            so = f"{int(m.group(1))}/{m.group(2)}/"
            ids = sorted(did for did, d in self.van_ban.items()
                         if re.sub(r"^0+(?=\d)", "", str(d.get("number") or "")).startswith(so))
            if a in so_du and not so_du[a][1]:
                ids = []  # số hiệu đầy đủ sai ký hiệu («143/2025/QH99»): không nhận theo số/năm
            if ids and not any(dung[a:b]):
                dung[a:b] = [True] * (b - a)
                ra.append({"ids": ids, "vi_tri": a, "chu": m.group(0).replace(" ", "/")})
            elif not ids and not any(dung[a:b]):
                ngoai.append((so[:-1], a))
        # Tên chung nhiều bản (vd «Luật Đầu tư» → 61/2020, 143/2025) đi liền số hiệu («… 143/2025», «… số 143/2025»)
        # → tên chỉ còn bản có số hiệu đó (N3, kiểm toán 13); số hiệu của văn bản khác thì giữ nguyên cả hai.
        # Số hiệu nhận qua bí danh không có «/» («143 2025 qh15») cũng là số hiệu (câu 57, kiểm toán 16b).
        so_ngoai, chan = set(), set()
        for so, vt in ngoai:
            if vt in so_du and not so_du[vt][1]:
                so_ngoai.add(so)
                chan.add(vt)
        for r in ra:
            if la_so_hieu(r["chu"]):
                continue
            sau = r["vi_tri"] + len(r["chu"]) + 1
            if s[sau - 1:sau] != " ":
                continue
            for so, vt in ngoai:
                if vt in (sau, sau + len("số ")) and s[sau:vt] in ("", "số "):
                    so_ngoai.add(so)
                    chan.add(vt)
                    r["ids"] = []
            if len(r["ids"]) < 2:
                continue
            for r2 in ra:
                if la_so_hieu(r2["chu"]) and r2["vi_tri"] in (sau, sau + len("số ")) and s[sau:r2["vi_tri"]] in ("", "số "):
                    chung = [i for i in r["ids"] if i in r2["ids"]]
                    if chung:
                        r["ids"] = chung
        nhan: list[dict[str, Any]] = []
        for r in ra:
            if not r["ids"]:
                continue
            ids = [i for i in r["ids"] if self.trong_kho(i)] or r["ids"]
            for did in ids:
                if did not in {x["doc_id"] for x in nhan}:
                    nhan.append({"doc_id": did, "trong_kho": self.trong_kho(did), "vi_tri": r["vi_tri"],
                                 "chu": r["chu"], "nhan": self.nhan_vb(did), "lan_nhac": []})
                else:
                    x = next(x for x in nhan if x["doc_id"] == did)
                    if x["vi_tri"] is None:
                        x["vi_tri"] = r["vi_tri"]
                # Mọi lần nêu (kể cả lần sau của cùng văn bản) giữ nhóm bản ở đúng chỗ đó — _van_ban_uu_tien (kiểm toán 16).
                next(x for x in nhan if x["doc_id"] == did)["lan_nhac"].append(ids)
        con_lai = "".join(" " if d else c for c, d in zip(s, dung))
        return (nhan, con_lai, sorted(so_ngoai, key=lambda x: (int(x.split("/")[1]), int(x.split("/")[0]))),
                sorted(chan))

    def nhan_vb(self, did: str) -> str:
        d = self.van_ban.get(did) or {}
        so = d.get("official_number") or d.get("number") or ""
        return f"{d.get('title') or did}" + (f" ({so})" if so else "")

    # -- đồ thị dẫn chiếu theo đơn vị
    def don_vi_cua(self, ma: str) -> str | None:
        for m in [ma, *self.cay.to_tien(ma)]:
            if m in self.don_vi_cham:
                return m
        return None

    def _do_thi(self, dan_chieu: list[dict[str, Any]]) -> None:
        self.di: dict[str, dict[str, str]] = defaultdict(dict)
        self.den: dict[str, dict[str, str]] = defaultdict(dict)
        for c in dan_chieu:
            if c.get("status") != "VALIDATED":
                continue
            nguon = self.don_vi_cua(str((c.get("source") or {}).get("node") or ""))
            if not nguon:
                continue
            dich = [t if isinstance(t, str) else (t or {}).get("node") or "" for t in c.get("targets") or []]
            dv_dich = list(dict.fromkeys(d for d in (self.don_vi_cua(t) for t in dich if t) if d and d != nguon))
            for d in dv_dich:
                self.di[nguon].setdefault(d, c.get("text") or "")
                if len(dich) <= TRAN_DAN_CHIEU_RIENG and tra_cuu.doc_id_cua(d) != tra_cuu.doc_id_cua(nguon):
                    self.den[d].setdefault(nguon, c.get("text") or "")

    # -- tìm
    def tim(self, cau: str, ngay: date, hom_nay: date | None = None, so: int | None = None,
            toi_da_moi_van_ban: int | None = None) -> dict[str, Any]:
        """`so` để trống: SO_KET_QUA (đọc lúc gọi). `toi_da_moi_van_ban` để trống: trần 5 Điều mỗi văn bản, có nới cho
        Điều điểm thuộc `so` hạng đầu chung; người gọi đặt số thì đó là trần cứng."""
        so = SO_KET_QUA if so is None else so
        tran_cung = toi_da_moi_van_ban is not None
        tran = toi_da_moi_van_ban if toi_da_moi_van_ban is not None else TOI_DA_MOI_VAN_BAN
        if not cau.strip():
            raise LoiTimDieu("câu hỏi rỗng")
        nhan, con_lai, so_ngoai, chan = self._nhan_van_ban(cau)
        canh_bao: list[str] = [f"Câu hỏi nêu văn bản số {so} — không có trong danh mục văn bản của thư viện; phần hỏi về "
                               f"văn bản này: {CHUA_DU}." for so in so_ngoai]
        for x in nhan:
            if not x["trong_kho"]:
                canh_bao.append(f"{x['nhan']} có trong danh mục nhưng chưa nạp vào kho ngữ liệu — không tìm được "
                                f"Điều của văn bản này; phần hỏi về văn bản này: {CHUA_DU}.")
        chi_dinh, con_lai = self._dieu_chi_dinh(con_lai, nhan, canh_bao, ngay, hom_nay, chan)

        tu = tach_tu(con_lai)
        them: list[str] = []
        s = " " + " ".join(tach_tu(cau)) + " "
        for k, tns in self.tu_thong_dung:
            if " " + " ".join(tach_tu(k)) + " " in s:
                for t in tns:
                    them.append(t)
        cau_tim = tu_cau_hoi(tu)
        for t in them:
            cau_tim += [x for x in tu_cau_hoi(tach_tu(t)) if x not in cau_tim]
        diem = self.chi_muc.cham(cau_tim) if cau_tim else {}
        if cau_tim:
            diem.update(self.chi_muc_doan.cham(cau_tim))
        vb_nhan = {x["doc_id"] for x in nhan if x["trong_kho"]}
        vb_uu_tien = self._van_ban_uu_tien(nhan, ngay, hom_nay)
        if vb_uu_tien:
            diem = {m: d * (HE_SO_VAN_BAN_NHAN_RA if tra_cuu.doc_id_cua(m) in vb_uu_tien else 1.0)
                    for m, d in diem.items()}
        diem = {m: d * HE_SO_HET_HIEU_LUC if tra_cuu.doc_id_cua(m) not in vb_uu_tien and self._het_hieu_luc(m, ngay, hom_nay)
                else d for m, d in diem.items()}

        chon: list[tuple[str, float | None, str]] = [(m, None, LY_DO_CHI_DINH) for m in
                                                     dict.fromkeys(self.don_vi_cua(n) for n in chi_dinh)]
        dem = Counter(tra_cuu.doc_id_cua(m) for m, _, _ in chon)
        xep = sorted(diem.items(), key=lambda kv: (-kv[1], kv[0]))
        for m, d in xep:
            if len(chon) >= max(so, len(chi_dinh)):
                break
            did = tra_cuu.doc_id_cua(m)
            if any(m == c[0] for c in chon) or dem[did] >= tran:
                continue
            chon.append((m, d, LY_DO_TRUNG_CHU))
            dem[did] += 1
        chon += self._them_ngoai_danh_sach(xep, {c[0] for c in chon}, so, tran_cung, vb_nhan)
        chon += self._them_chuyen_tiep(nhan, diem, ngay, hom_nay, {c[0] for c in chon}, canh_bao)

        tu_thieu = sorted({t for t in tu if t not in TU_DUNG and not t.isdigit()
                           and not self.chi_muc.co_tu(t) and not self.chi_muc_doan.co_tu(t)})
        if tu_thieu:
            canh_bao.append("Từ trong câu hỏi không có ở văn bản nào của kho ngữ liệu: " + ", ".join(tu_thieu) + ".")
        if not chon:
            canh_bao.append(f"Không tìm thấy Điều nào — {CHUA_DU}.")
        if self.loi_hieu_luc:
            canh_bao.append(f"Không tra được hiệu lực ({self.loi_hieu_luc}) — tình trạng ghi {CHUA_DU}.")
        ket_qua = [self._mo_rong(m, d, ly_do, ngay, hom_nay, [n for n in chi_dinh if self.don_vi_cua(n) == m])
                   for m, d, ly_do in chon]
        for r in ket_qua:
            canh_bao += self._canh_bao_bi_sua(r)
        return {"cau_hoi": cau, "ngay_tra": ngay.isoformat(),
                "van_ban_nhan_ra": [{k: x[k] for k in ("doc_id", "nhan", "trong_kho")} for x in nhan],
                "tu_tim": cau_tim, "tu_thong_dung_them": them, "canh_bao": canh_bao, "ket_qua": ket_qua,
                "ghi_chu": "Công cụ chỉ tìm và xếp hạng theo chữ; đọc nguyên văn và tình trạng tại ngày bằng công cụ "
                           "tra_cuu (hoặc lệnh tra_cuu.py --tai-ngay <ngày> <mã> --chu) trước khi kết luận."}

    def tim_nhieu(self, cac_cau: list[str], ngay: date, hom_nay: date | None = None, so: int | None = None,
                  toi_da_moi_van_ban: int | None = None) -> dict[str, Any]:
        """Tìm theo nhiều cách hỏi của cùng một câu hỏi rồi gộp (xem `gop`). Cách hỏi trùng nhau (chỉ khác chữ hoa,
        dấu câu) tính một; còn một cách hỏi thì trả đúng kết quả của `tim`."""
        if not cac_cau:  # cách hỏi rỗng trong danh sách do tim() từ chối
            raise LoiTimDieu("câu hỏi rỗng")
        rieng: dict[str, str] = {}
        for c in cac_cau:
            rieng.setdefault(" ".join(tach_tu(c)), c)
        if len(rieng) > TOI_DA_CACH_HOI:
            raise LoiTimDieu(f"quá {TOI_DA_CACH_HOI} cách hỏi một lượt ({len(rieng)})")
        lan = [self.tim(c, ngay, hom_nay, so, toi_da_moi_van_ban) for c in rieng.values()]
        return lan[0] if len(lan) == 1 else gop(lan)

    def _them_ngoai_danh_sach(self, xep: list[tuple[str, float]], da_chon: set[str], so: int, tran_cung: bool,
                              vb_nhan: set[str]) -> list[tuple[str, float | None, str]]:
        """Điều thêm ngoài danh sách chính (chẩn đoán bộ câu viết mù thứ ba, 11/11/2026). Chỉ thêm, không bỏ Điều nào
        của danh sách chính: (1) Điều thuộc `so` hạng đầu chung bị trần mỗi văn bản chặn — N05: Điều 127 Luật Doanh
        nghiệp hạng 7 chung nhưng thứ 7 trong luật; (2) Điều đứng đầu của mỗi văn bản trong SO_VAN_BAN_BAO_DAM văn bản
        điểm cao nhất, điểm ≥ TY_LE_BAO_DAM × điểm cao nhất — N01: Điều 27 Luật Đất đai đứng đầu luật thứ 4 mà không
        có chỗ; (3) Điều hiệu lực thi hành của văn bản nêu tên trong câu hỏi — N09."""
        them: list[tuple[str, float | None, str]] = []
        co = set(da_chon)

        def ghi(m: str, d: float | None, ly_do: str) -> None:
            if m not in co:
                co.add(m)
                them.append((m, d, ly_do))

        if not tran_cung:
            for m, d in xep[:so]:
                ghi(m, d, LY_DO_VUOT_TRAN)
        if xep:
            dau: dict[str, tuple[str, float]] = {}
            for m, d in xep:
                dau.setdefault(tra_cuu.doc_id_cua(m), (m, d))
                if len(dau) >= SO_VAN_BAN_BAO_DAM:
                    break
            for m, d in dau.values():
                if d >= TY_LE_BAO_DAM * xep[0][1]:
                    ghi(m, d, LY_DO_DAU_VAN_BAN)
        for did in sorted(vb_nhan):
            m = self._dieu_hieu_luc(did)
            if m:
                ghi(m, None, LY_DO_HIEU_LUC)
        return them

    def _dieu_chuyen_tiep(self) -> dict[str, list[str]]:
        """doc_id → Điều chuyển tiếp theo thứ tự trong văn bản (_RE_TIEU_DE_CHUYEN_TIEP). Điều hiệu lực thi hành nằm trong
        Chương «… chuyển tiếp» mà tiêu đề Điều không có chữ đó thì không tính."""
        ra: dict[str, list[str]] = {}
        for m, n in self.cay.nut.items():
            if n.get("type") != "ARTICLE":
                continue
            did = tra_cuu.doc_id_cua(m)
            t = chuan(str(n.get("title") or ""))
            if _RE_TIEU_DE_CHUYEN_TIEP.search(t):
                ra.setdefault(did, []).append(m)
            elif m != self._dieu_hieu_luc(did) and any(
                    "chuyển tiếp" in chuan(str(self.cay.nut[a].get("title") or "")) for a in self.cay.to_tien(m)):
                ra.setdefault(did, []).append(m)
        return ra

    def _thay_the(self, did: str) -> list[str]:
        """Văn bản thay thế `did` (registry superseded_by) có trong kho ngữ liệu."""
        s = (self.van_ban.get(did) or {}).get("superseded_by") or []
        return [x for x in ([s] if isinstance(s, str) else s) if self.trong_kho(x)]

    def _them_chuyen_tiep(self, nhan: list[dict[str, Any]], diem: dict[str, float], ngay: date, hom_nay: date | None,
                          da_chon: set[str], canh_bao: list[str]) -> list[tuple[str, float | None, str]]:
        """C4: văn bản nêu tên (kể cả chỉ có trong danh mục) hết hiệu lực tại ngày tra, văn bản thay thế trong kho ngữ
        liệu đã có hiệu lực → Điều chuyển tiếp của văn bản thay thế: chọn tối đa SO_DIEU_CHUYEN_TIEP Điều theo điểm của
        câu hỏi rồi theo thứ tự trong văn bản; chỉ thêm, không bỏ Điều nào; cảnh báo nêu đủ mã."""
        them: list[tuple[str, float | None, str]] = []
        co = set(da_chon)
        if self.hang is None or self.cac_the is None:
            return them
        for x in nhan:
            did = x["doc_id"]
            if self._tinh_trang(f"{did}::", ngay, hom_nay)["tinh_trang_van_ban"] != TINH_TRANG_HET:
                continue
            for moi in self._thay_the(did):
                if self._tinh_trang(f"{moi}::", ngay, hom_nay)["tinh_trang_van_ban"] not in TINH_TRANG_DA_CO_HIEU_LUC:
                    continue
                ds = self.chuyen_tiep.get(moi) or []
                if ds:
                    canh_bao.append(f"{x['nhan']} hết hiệu lực tại ngày tra, được thay thế bởi {self.nhan_vb(moi)} — "
                                    f"đọc quy định chuyển tiếp ({', '.join(ds)}) trước khi áp dụng văn bản cũ.")
                else:
                    canh_bao.append(f"{x['nhan']} hết hiệu lực tại ngày tra, được thay thế bởi {self.nhan_vb(moi)} — "
                                    "không nhận ra Điều chuyển tiếp riêng; đọc Điều hiệu lực thi hành của văn bản "
                                    "thay thế trước khi áp dụng văn bản cũ.")
                thu_tu = {m: i for i, m in enumerate(ds)}
                for m in sorted(ds, key=lambda m: (-diem.get(m, 0.0), thu_tu[m]))[:SO_DIEU_CHUYEN_TIEP]:
                    if m not in co:
                        co.add(m)
                        them.append((m, None, LY_DO_CHUYEN_TIEP))
        return them

    def ngay_hieu_luc_vb(self, did: str) -> str:
        """Ngày có hiệu lực của văn bản theo thẻ (YYYY-MM-DD; thiếu hoặc sai dạng → "")."""
        v = str(((self.cac_the or {}).get(did) or {}).get("ngay_hieu_luc") or "").strip()
        return v if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""

    def _chon_cung_ten(self, cung: list[dict[str, Any]], ngay: date, hom_nay: date | None,
                       dieu: str = "") -> tuple[list[str], str | None]:
        """Một tên ứng với nhiều văn bản trong kho (vd «Luật Đầu tư công» → 39/2019, 58/2024) → (văn bản chọn, cảnh báo).
        Đúng một bản đã có hiệu lực tại ngày tra → bản đó (N3). Nhiều bản cùng có hiệu lực → bản có ngày hiệu lực muộn
        nhất (bằng nhau: mã lớn hơn), kèm cảnh báo nêu các bản khác; không bản nào → mọi bản, kèm cảnh báo (câu 57,
        Thủy Còi chốt 17/12/2026: người tra không bị chọn thay lặng lẽ)."""
        if len(cung) == 1:
            return [cung[0]["doc_id"]], None
        dung = [x["doc_id"] for x in cung if self._tinh_trang(f"{x['doc_id']}::", ngay, hom_nay)["tinh_trang_van_ban"]
                in TINH_TRANG_DA_CO_HIEU_LUC]
        if len(dung) == 1:
            return dung, None
        if dung:
            chon = max(dung, key=lambda d: (self.ngay_hieu_luc_vb(d), d))
            khac = "; ".join(self.nhan_vb(d) for d in sorted(dung) if d != chon)
            return [chon], (f"«{dieu}»: nhiều văn bản cùng tên cùng có hiệu lực tại ngày tra — lấy bản có hiệu lực muộn "
                            f"nhất {self.nhan_vb(chon)}; bản khác cũng còn hiệu lực: {khac}. Xác định văn bản áp dụng "
                            "trước khi kết luận.")
        tat_ca = sorted(x["doc_id"] for x in cung)
        return tat_ca, (f"«{dieu}»: không bản nào có hiệu lực tại ngày tra trong các văn bản cùng tên ("
                        + "; ".join(self.nhan_vb(d) for d in tat_ca) + f") — trả Điều của mọi bản; {CHUA_DU} cho tới "
                        "khi xác định được văn bản áp dụng.")

    def _van_ban_uu_tien(self, nhan: list[dict[str, Any]], ngay: date, hom_nay: date | None) -> set[str]:
        """Văn bản được nêu tên (trong kho) hưởng HE_SO_VAN_BAN_NHAN_RA và không bị hạ vì hết hiệu lực. Xét từng lần nêu
        (lan_nhac): lần nêu đích danh một bản (số hiệu, tên kèm số hiệu) → bản đó luôn được ưu tiên; lần nêu một tên ứng
        với nhiều bản (vd «Luật Đầu tư» → 61/2020, 143/2025) mà đúng một bản có hiệu lực tại ngày tra → chỉ bản đó (N3,
        kiểm toán 16); không bản nào hoặc nhiều bản có hiệu lực → cả nhóm."""
        trong = {x["doc_id"] for x in nhan if x["trong_kho"]}
        ra: set[str] = set()
        for x in nhan:
            for ids in x["lan_nhac"]:
                cung = [i for i in ids if i in trong]
                dung = [i for i in cung if len(cung) > 1 and self._tinh_trang(
                    f"{i}::", ngay, hom_nay)["tinh_trang_van_ban"] in TINH_TRANG_DA_CO_HIEU_LUC]
                ra |= set(dung) if len(dung) == 1 else set(cung)
        return ra

    def _dieu_chi_dinh(self, con_lai: str, nhan: list[dict[str, Any]], canh_bao: list[str], ngay: date,
                       hom_nay: date | None = None, chan: list[int] | tuple[int, ...] = ()) -> tuple[list[str], str]:
        """"[điểm x] [khoản K] Điều N" → mã nút trong văn bản được nêu ngay sau (hoặc văn bản duy nhất nêu trong câu);
        tên đó ứng với nhiều văn bản → _chon_cung_ten."""
        trong_kho = [x for x in nhan if x["trong_kho"]]
        ra: list[str] = []
        re_ref = re.compile(r"(?:điểm (\w) )?(?:khoản (\d+) )?điều (\d+[a-zđ]?)(?!\w)")
        for m in re_ref.finditer(con_lai):
            sau = sorted((x for x in trong_kho if x["vi_tri"] is not None and x["vi_tri"] >= m.end()),
                         key=lambda x: x["vi_tri"])
            chan_sau = [p for p in chan if p >= m.end()]
            if chan_sau and (not sau or min(chan_sau) < sau[0]["vi_tri"]):
                # văn bản nêu ngay sau «Điều N» là số hiệu ngoài danh mục (câu 57): không ghép sang văn bản nêu sau nữa
                canh_bao.append(f"\"{m.group(0)}\" thuộc văn bản ngoài danh mục — chưa chỉ định được.")
                continue
            if sau:
                cung = [x for x in sau if x["vi_tri"] == sau[0]["vi_tri"]]
            elif not chan and trong_kho and len({x["vi_tri"] for x in trong_kho}) == 1:
                cung = trong_kho
            else:
                cung = []
            if not cung:
                if not any(not x["trong_kho"] for x in nhan):
                    canh_bao.append(f"\"{m.group(0)}\" không nêu văn bản nào trong kho ngữ liệu — chưa chỉ định được.")
                continue
            dids, cb = self._chon_cung_ten(cung, ngay, hom_nay, m.group(0))
            if cb and cb not in canh_bao:
                canh_bao.append(cb)
            for did in dids:
                ma = f"{did}::D{m.group(3)}"
                if not self.cay.co(ma):
                    canh_bao.append(f"{self.nhan_vb(did)} không có Điều {m.group(3)} trong kho ngữ liệu.")
                    continue
                if m.group(2) and self.cay.co(f"{ma}::K{m.group(2)}"):
                    ma = f"{ma}::K{m.group(2)}"
                    if m.group(1) and self.cay.co(f"{ma}::P-{m.group(1)}"):
                        ma = f"{ma}::P-{m.group(1)}"
                ra.append(ma)
        return list(dict.fromkeys(ra)), re_ref.sub(" ", con_lai)

    @staticmethod
    def _canh_bao_bi_sua(r: dict[str, Any]) -> list[str]:
        """Điều thuộc văn bản sửa đổi mà văn bản bị sửa chưa nạp (hoặc không nhận ra) → CHƯA ĐỦ CƠ SỞ cho phần đó."""
        ngoai = [x for x in r["van_ban_bi_sua"] if x["nhan"] and not x["trong_kho"]]
        la = [x for x in r["van_ban_bi_sua"] if not x["nhan"]]
        ra = []
        if ngoai:
            ra.append(f"{r['ma']} ({r['van_ban']}) sửa đổi văn bản chưa nạp vào kho ngữ liệu: "
                      + "; ".join(x["nhan"] for x in ngoai)
                      + " — không đối chiếu được nguyên văn phần bị sửa và các Điều khác của văn bản đó; "
                      f"phần hỏi về văn bản đó: {CHUA_DU}.")
        if la:
            ra.append(f"{r['ma']} ({r['van_ban']}) sửa đổi văn bản không nhận ra trong danh mục ("
                      + "; ".join("«" + (x["cau"] if len(x["cau"]) <= 160 else x["cau"][:157] + "…") + "»"
                                  for x in la)
                      + f") — coi như chưa nạp vào kho ngữ liệu; phần hỏi về văn bản đó: {CHUA_DU}.")
        return ra

    def _tinh_trang(self, ma: str, ngay: date, hom_nay: date | None) -> dict[str, Any]:
        if self.hang is None or self.cac_the is None:
            return {"tinh_trang_van_ban": CHUA_DU, "tinh_trang_nut": CHUA_DU, "ly_do": self.loi_hieu_luc,
                    "chi_tiet_hang": [], "nhac_kiem_tra": []}
        return tra_cuu.tai_ngay(ma, ngay, self.cay, self.hang, self.cac_the, hom_nay, rieng=self.rieng)

    def _het_hieu_luc(self, m: str, ngay: date, hom_nay: date | None) -> bool:
        """Văn bản của đơn vị `m` hết hiệu lực tại ngày tra (tình trạng văn bản như ở kết quả; nhớ theo văn bản)."""
        k = (tra_cuu.doc_id_cua(m), ngay, hom_nay)
        if k not in self._het:
            self._het[k] = self._tinh_trang(m, ngay, hom_nay)["tinh_trang_van_ban"] == TINH_TRANG_HET
        return self._het[k]

    def _dieu_hieu_luc(self, did: str) -> str | None:
        moc = ((self.metadata.get(did) or {}).get("dates") or {}).get("effective") or {}
        n = moc.get("evidence_node")
        # Công văn có thể ghi nút căn cứ nhưng để trống ngày hiệu lực (CV 1153).
        if n and "::PA-" in n and not moc.get("value"):
            return None
        return self.don_vi_cua(n) if n else None

    def _mo_rong(self, m: str, diem: float | None, ly_do: str, ngay: date, hom_nay: date | None,
                 nut_chi_dinh: list[str]) -> dict[str, Any]:
        did = tra_cuu.doc_id_cua(m)
        tt = self._tinh_trang(m, ngay, hom_nay)
        if self.don_vi_cham[m]["type"] == "DOAN":
            ly_do = ly_do.replace("Điều", "Đoạn")
        sua = []
        for h in tt.get("chi_tiet_hang") or []:
            r = {k: h[k] for k in ("nut", "hanh_dong", "nut_moi", "ngay_hieu_luc", "co_hieu_luc", "quan_he")}
            if h.get("nut_moi"):
                r["dieu_sua"] = self.don_vi_cua(h["nut_moi"])
                r["dieu_hieu_luc_van_ban_sua"] = self._dieu_hieu_luc(tra_cuu.doc_id_cua(h["nut_moi"]))
            sua.append(r)
        chi_dinh = []
        for n in nut_chi_dinh:
            if n != m:
                t2 = self._tinh_trang(n, ngay, hom_nay)
                chi_dinh.append({"nut": n, "tinh_trang_nut": t2["tinh_trang_nut"]})
        return {
            "ma": m, "van_ban": self.nhan_vb(did), "tieu_de": self.tieu_de[m],
            "diem": None if diem is None else round(diem, 2), "diem_tho": diem, "ly_do_chon": ly_do,
            "nut_chi_dinh": chi_dinh,
            "tinh_trang_van_ban": tt["tinh_trang_van_ban"], "tinh_trang_dieu": tt["tinh_trang_nut"],
            "sua_doi": sua,
            "van_ban_bi_sua": self.van_ban_bi_sua(m),
            "dan_chieu_di": [{"ma": d, "van_ban": self.nhan_vb(tra_cuu.doc_id_cua(d)), "tieu_de": self.tieu_de[d],
                              "chu": t} for d, t in sorted(self.di.get(m, {}).items())],
            "duoc_dan_chieu_tu": [{"ma": d, "van_ban": self.nhan_vb(tra_cuu.doc_id_cua(d)),
                                   "tieu_de": self.tieu_de[d], "chu": t} for d, t in sorted(self.den.get(m, {}).items())],
            "van_ban_huong_dan": [{"doc_id": g, "nhan": self.nhan_vb(g), "trong_kho": self.trong_kho(g)}
                                  for g in (self.van_ban.get(did) or {}).get("guided_by") or []],
            "nhac_kiem_tra": tt.get("nhac_kiem_tra") or [],
        }

    def cac_ma(self, kq: dict[str, Any]) -> list[str]:
        """Mọi mã đơn vị xuất hiện trong kết quả (để đo "Điều đích lọt")."""
        ra = []
        for r in kq["ket_qua"]:
            ra.append(r["ma"])
            for s in r["sua_doi"]:
                ra += [x for x in (s.get("dieu_sua"), s.get("dieu_hieu_luc_van_ban_sua")) if x]
            ra += [x["ma"] for x in r["dan_chieu_di"] + r["duoc_dan_chieu_tu"]]
        return list(dict.fromkeys(ra))


# ------------------------------------------------------------------ gộp nhiều cách hỏi

def gop(lan: list[dict[str, Any]]) -> dict[str, Any]:
    """Gộp kết quả `tim` của nhiều cách hỏi (cùng ngày tra). Chỉ thêm, không bỏ: mọi Điều của từng cách hỏi đều có,
    mỗi Điều một lần (lấy bản ghi ở cách hỏi xếp nó cao nhất), kèm `tim_boi` = cách hỏi nào tìm ra, hạng, điểm, lý do.
    Thứ tự: Điều chỉ định đích danh (theo thứ tự gặp), rồi tổng 1/hạng giảm dần, số cách hỏi tìm ra, hạng tốt nhất, mã.
    Cảnh báo: gộp theo nguyên văn; cảnh báo không phải của mọi cách hỏi thì ghi "Cách hỏi i, j: …" — nên "Không tìm
    thấy Điều nào" chỉ đứng không kèm số khi mọi cách hỏi đều không ra."""
    muc: dict[str, dict[str, Any]] = {}
    for i, kq in enumerate(lan, 1):
        for hang, r in enumerate(kq["ket_qua"], 1):
            x = muc.setdefault(r["ma"], {"r": r, "hang": hang, "tong": 0.0, "boi": [], "nut": [], "chi_dinh": False,
                                         "thu_tu": len(muc)})
            if hang < x["hang"]:
                x["r"], x["hang"] = r, hang
            x["tong"] += 1.0 / hang
            x["boi"].append({"cach_hoi": i, "hang": hang, "diem": r["diem"], "ly_do_chon": r["ly_do_chon"]})
            x["nut"] += [n for n in r["nut_chi_dinh"] if n not in x["nut"]]
            x["chi_dinh"] = x["chi_dinh"] or r["ly_do_chon"] == LY_DO_CHI_DINH
    xep = sorted(muc.items(), key=lambda kv: ((0, kv[1]["thu_tu"], 0, 0) if kv[1]["chi_dinh"] else
                                              (1, -kv[1]["tong"], -len(kv[1]["boi"]), kv[1]["hang"]), kv[0]))
    ket_qua = []
    for _, x in xep:
        r = dict(x["r"])
        if x["chi_dinh"]:
            r["diem"], r["ly_do_chon"] = None, LY_DO_CHI_DINH
        r["nut_chi_dinh"] = x["nut"]
        r["tim_boi"] = x["boi"]
        ket_qua.append(r)

    cua: dict[str, list[int]] = {}
    for i, kq in enumerate(lan, 1):
        for c in dict.fromkeys(kq["canh_bao"]):
            cua.setdefault(c, []).append(i)
    canh_bao = [c if len(ds) == len(lan) else f"Cách hỏi {', '.join(map(str, ds))}: {c}" for c, ds in cua.items()]
    van_ban: dict[str, dict[str, Any]] = {}
    for kq in lan:
        for v in kq["van_ban_nhan_ra"]:
            van_ban.setdefault(v["doc_id"], v)

    def hop(khoa: str) -> list[str]:
        return list(dict.fromkeys(t for kq in lan for t in kq[khoa]))

    return {"cau_hoi": lan[0]["cau_hoi"], "cac_cach_hoi": [kq["cau_hoi"] for kq in lan],
            "ngay_tra": lan[0]["ngay_tra"], "van_ban_nhan_ra": list(van_ban.values()),
            "tu_tim": hop("tu_tim"), "tu_thong_dung_them": hop("tu_thong_dung_them"), "canh_bao": canh_bao,
            "ket_qua": ket_qua,
            "theo_cach_hoi": [{"cach_hoi": i, "cau": kq["cau_hoi"], "ma": [r["ma"] for r in kq["ket_qua"]]}
                              for i, kq in enumerate(lan, 1)],
            "ghi_chu": lan[0]["ghi_chu"]}


# ------------------------------------------------------------------ xuất chỉ mục cho web (N2, K3b 13/11/2026)

PHIEN_BAN_CHI_MUC = 1
_RE_NUT_DIEU = re.compile(r"^[^:]+::(?:D\d+[a-zđ]?(?:::K\d+(?:::P-[^:]+)?)?|PA-\d+)$")


def _b36(so: int) -> str:
    ky = "0123456789abcdefghijklmnopqrstuvwxyz"
    if so == 0:
        return "0"
    ra = ""
    while so:
        so, du = divmod(so, 36)
        ra = ky[du] + ra
    return ra


def xuat_chi_muc(kho: KhoTim, bang: dict[str, Any], trang: dict[str, str]) -> dict[str, Any]:
    """Chỉ mục cho ô «Tìm Điều» trên web (docs/js/loi_tim.js), lấy THẲNG từ trạng thái KhoTim đã dựng — không có bộ
    dựng thứ hai. JS chỉ chấm điểm theo đúng thứ tự phép tính của KhoTim.tim; mọi thứ cần quy tắc hay hàm log (IDF theo
    số đơn vị chứa từ, Điều hiệu lực thi hành, văn bản bị sửa, phần mở rộng) tính sẵn ở đây.
    `bang`: bảng tình trạng chung (bang_tinh_trang.lap_bang) — hàng sửa đổi tra theo chỉ số của bảng. `trang`: doc_id →
    đường dẫn trang ("<lĩnh vực>/<doc_id>.html")."""
    import bang_tinh_trang
    if kho.hang is None or kho.cac_the is None:
        raise LoiTimDieu(f"xuất chỉ mục cần thư viện (thẻ, bảng sửa đổi): {kho.loi_hieu_luc}")
    cm, doan = kho.chi_muc, kho.chi_muc_doan
    ma = cm.ma + doan.ma
    dai = cm.dai + doan.dai
    tu_don_vi = [tach_tu(kho.cay.chu(m)) for m in ma]
    tu_tieu_de = [tach_tu(kho.tieu_de_cham.get(m, "")) for m in ma]
    for i, tu in enumerate(tu_don_vi):
        if len(tu) != dai[i]:
            raise LoiTimDieu(f"độ dài {ma[i]} lệch chỉ mục")
    tu_dien = sorted({t for tu in tu_don_vi + tu_tieu_de for t in tu})
    so_tu = {t: i for i, t in enumerate(tu_dien)}

    def ma_hoa(tu: list[str]) -> str:
        return " ".join(_b36(so_tu[t]) for t in tu)

    def bang_idf(n: int) -> list[float]:
        return [math.log(1 + (n - df + 0.5) / (df + 0.5)) for df in range(n + 1)]

    nut_dieu = sorted(m for m in kho.cay.nut if _RE_NUT_DIEU.match(m) and ("::PA-" not in m or m in kho.don_vi_cham))
    for m in nut_dieu:
        if kho.don_vi_cua(m) != "::".join(m.split("::")[:2]):
            raise LoiTimDieu(f"đơn vị của {m} không phải {'::'.join(m.split('::')[:2])} — lõi JS sẽ chọn sai")
    chi_so_hang = {bang_tinh_trang.khoa_hien_thi(h): i for i, h in enumerate(bang["hang"])}
    mo_rong: dict[str, Any] = {}
    x = date(2100, 1, 1)  # phạm vi hàng không phụ thuộc ngày; co_hieu_luc tra theo bảng ở JS
    for m in ma:
        r: dict[str, Any] = {}
        if kho.di.get(m):
            r["di"] = sorted(kho.di[m])
        if kho.den.get(m):
            r["den"] = sorted(kho.den[m])
        sua = []
        for h in tra_cuu.tai_ngay(m, x, kho.cay, kho.hang, kho.cac_the, hom_nay=x)["chi_tiet_hang"]:
            k = (h["nut"], h["hanh_dong"], h["nut_moi"], h["ngay_hieu_luc"])
            sua.append([h["nut"], h["hanh_dong"], h["nut_moi"], h["ngay_hieu_luc"], h["quan_he"],
                        kho.don_vi_cua(h["nut_moi"]) if h["nut_moi"] else None,
                        kho._dieu_hieu_luc(tra_cuu.doc_id_cua(h["nut_moi"])) if h["nut_moi"] else None,
                        chi_so_hang[k]])
        if sua:
            r["sua"] = sua
        bi = kho.van_ban_bi_sua(m)
        if bi:
            r["bi_sua"] = bi
        if r:
            mo_rong[m] = r
    van_ban = []
    for did, d in kho.van_ban.items():
        van_ban.append({"doc_id": did, "nhan": kho.nhan_vb(did), "trong_kho": kho.trong_kho(did),
                        "so_bo_0": re.sub(r"^0+(?=\d)", "", str(d.get("number") or "")),
                        "dieu_hieu_luc": kho._dieu_hieu_luc(did), "ngay_hieu_luc": kho.ngay_hieu_luc_vb(did),
                        "huong_dan": list(d.get("guided_by") or []),
                        "thay_the": kho._thay_the(did), "chuyen_tiep": kho.chuyen_tiep.get(did, []),
                        "trang": trang.get(did, "")})
    goc = {
        "phien_ban": PHIEN_BAN_CHI_MUC,
        "hang_so": {"K1": K1, "B": B, "HE_SO_TIEU_DE": HE_SO_TIEU_DE, "HE_SO_VAN_BAN_NHAN_RA": HE_SO_VAN_BAN_NHAN_RA,
                    "SO_KET_QUA": SO_KET_QUA, "TOI_DA_MOI_VAN_BAN": TOI_DA_MOI_VAN_BAN,
                    "SO_VAN_BAN_BAO_DAM": SO_VAN_BAN_BAO_DAM, "TY_LE_BAO_DAM": TY_LE_BAO_DAM,
                    "HE_SO_HET_HIEU_LUC": HE_SO_HET_HIEU_LUC, "SO_DIEU_CHUYEN_TIEP": SO_DIEU_CHUYEN_TIEP},
        "tinh_trang_het": TINH_TRANG_HET,
        "tinh_trang_da_co_hieu_luc": list(TINH_TRANG_DA_CO_HIEU_LUC),
        "bo_thong_ke": sorted(kho.bo_thong_ke),
        "ly_do": {"CHI_DINH": LY_DO_CHI_DINH, "TRUNG_CHU": LY_DO_TRUNG_CHU, "VUOT_TRAN": LY_DO_VUOT_TRAN,
                  "DAU_VAN_BAN": LY_DO_DAU_VAN_BAN, "HIEU_LUC": LY_DO_HIEU_LUC, "CHUYEN_TIEP": LY_DO_CHUYEN_TIEP},
        "chua_du": CHUA_DU,
        "tu_dung": sorted(TU_DUNG),
        "dau_cu": _DAU_CU,
        "tu_dien": tu_dien,
        "don_vi": [[m, kho.tieu_de[m], ma_hoa(tu_don_vi[i]), ma_hoa(tu_tieu_de[i])] for i, m in enumerate(ma)],
        "idf": bang_idf(cm.n),
        "dai_tb": cm.dai_tb,
        "doan": {"bat_dau": len(cm.ma), "idf": bang_idf(doan.n), "dai_tb": doan.dai_tb},
        "van_ban": van_ban,
        "ten": [[k, sorted(ids)] for k, ids in kho.ten],
        "tu_thong_dung": [[k, list(tns)] for k, tns in kho.tu_thong_dung],
        "nut_dieu": nut_dieu,
        "mo_rong": mo_rong,
        "bam_bang_tinh_trang": bang["nguon"],
    }
    return goc


def noi_dung_chi_muc(chi_muc: dict[str, Any]) -> str:
    """docs/js/chi_muc_tim.js: window.__CHI_MUC_TIM__ = {...}; (không dấu thời gian — dựng lại cho cùng kết quả)."""
    return "window.__CHI_MUC_TIM__ = " + json.dumps(chi_muc, ensure_ascii=False, sort_keys=True,
                                                   separators=(",", ":")) + ";\n"


def trang_van_ban(goc: Path = ROOT) -> dict[str, str]:
    """doc_id → đường dẫn trang đã dựng ("<lĩnh vực>/<doc_id>.html"), như render_md (trường `field` của tài liệu)."""
    ra = {}
    for f in sorted((goc / "data" / "documents").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        ra[d["doc_id"]] = f"{d.get('field', 'luat-dau-tu')}/{d['doc_id']}.html"
    return ra


# ------------------------------------------------------------------ nạp, in

def nap(goc: Path = ROOT, kho_vbpl: Path | None = None) -> KhoTim:
    cfg = goc / "data" / "config"

    def doc(p: Path) -> Any:
        return json.loads(Path(p).read_text(encoding="utf-8"))

    cay = tra_cuu.CayNut(goc / "data" / "documents")
    dc = doc(goc / "data" / "citations" / "citations.json")
    dan_chieu = dc.get("citations") if isinstance(dc, dict) else dc
    hang = cac_the = rieng = None
    loi = ""
    try:
        _, hang, cac_the = tra_cuu.nap_mac_dinh(kho_vbpl)
        rieng = hieu_luc_rieng.nap_mac_dinh(kho_vbpl, cac_the)
    except Exception as exc:  # thiếu thư viện: vẫn tìm, tình trạng ghi CHƯA ĐỦ CƠ SỞ (cảnh báo trong kết quả)
        loi = f"{type(exc).__name__}: {exc}"
    return KhoTim(cay, doc(cfg / "registry.json"), dan_chieu or [], doc(cfg / "metadata.json"),
                  doc(cfg / "tu_thong_dung.json").get("tu") or [], hang, cac_the, loi, rieng)


def in_chu(kq: dict[str, Any]) -> str:
    d = [f"Câu hỏi: {kq['cau_hoi']}"]
    for x in kq.get("theo_cach_hoi") or []:
        don_vi = "kết quả" if any("::PA-" in m for m in x["ma"]) else "Điều"
        d.append(f"Cách hỏi {x['cach_hoi']}: {x['cau']} — {len(x['ma'])} {don_vi}")
    d.append(f"Ngày tra: {kq['ngay_tra']}")
    if kq["van_ban_nhan_ra"]:
        d.append("Văn bản nêu trong câu hỏi: " + "; ".join(
            f"{x['nhan']} [{x['doc_id']}]" + ("" if x["trong_kho"] else " — CHƯA NẠP") for x in kq["van_ban_nhan_ra"]))
    if kq["tu_thong_dung_them"]:
        d.append("Thêm thuật ngữ: " + "; ".join(kq["tu_thong_dung_them"]))
    for c in kq["canh_bao"]:
        d.append(f"⚠ {c}")
    for i, r in enumerate(kq["ket_qua"], 1):
        d.append("")
        d.append(f"{i}. {r['ma']} — {r['van_ban']} · {r['tieu_de']}"
                 + (f"  [điểm {r['diem']}]" if r["diem"] is not None else "")
                 + (f"  [{r['ly_do_chon']}]" if r["ly_do_chon"] != LY_DO_TRUNG_CHU else "")
                 + ("  [cách hỏi " + ", ".join(f"{b['cach_hoi']} (hạng {b['hang']})" for b in r["tim_boi"]) + "]"
                    if r.get("tim_boi") else ""))
        loai = "Đoạn" if "::PA-" in r["ma"] else "Điều"
        d.append(f"   Tình trạng tại {kq['ngay_tra']}: văn bản {r['tinh_trang_van_ban']}; {loai}: {r['tinh_trang_dieu']}")
        for n in r["nut_chi_dinh"]:
            d.append(f"   Nút nêu trong câu hỏi {n['nut']}: {n['tinh_trang_nut']}")
        for s in r["sua_doi"]:
            hl = "đã có hiệu lực" if s["co_hieu_luc"] else "CHƯA có hiệu lực"
            them = f" (Điều sửa {s['dieu_sua']}" + (f"; hiệu lực tại {s['dieu_hieu_luc_van_ban_sua']}" if s.get(
                "dieu_hieu_luc_van_ban_sua") else "") + ")" if s.get("dieu_sua") else ""
            d.append(f"   Sửa đổi: {s['nut']} {s['hanh_dong']} bởi {s['nut_moi'] or '—'} từ {s['ngay_hieu_luc']} — {hl}{them}")
        if r["van_ban_bi_sua"]:
            d.append(f"   {loai} này sửa văn bản: " + "; ".join(
                (x["nhan"] + ("" if x["trong_kho"] else " — CHƯA NẠP")) if x["nhan"]
                else f"không nhận ra («{x['cau'][:80]}») — CHƯA NẠP" for x in r["van_ban_bi_sua"]))
        if r["dan_chieu_di"]:
            d.append("   Dẫn chiếu tới: " + "; ".join(f"{x['ma']} ({x['tieu_de']})" for x in r["dan_chieu_di"]))
        if r["duoc_dan_chieu_tu"]:
            d.append("   Được văn bản khác dẫn chiếu riêng: " + "; ".join(
                f"{x['ma']} ({x['tieu_de']})" for x in r["duoc_dan_chieu_tu"]))
        if r["van_ban_huong_dan"]:
            d.append("   Văn bản hướng dẫn (danh mục): " + "; ".join(
                x["nhan"] + ("" if x["trong_kho"] else " — chưa nạp") for x in r["van_ban_huong_dan"]))
        for n in r["nhac_kiem_tra"]:
            d.append(f"   Nhắc: {n}")
    d += ["", kq["ghi_chu"]]
    return "\n".join(d)


def main() -> int:
    ap = argparse.ArgumentParser(description="Tìm Điều theo câu hỏi, kèm tình trạng tại ngày, sửa đổi, dẫn chiếu")
    ap.add_argument("cau_hoi", nargs="+", help=f"câu hỏi; viết thêm các cách hỏi khác của cùng câu hỏi (tối đa "
                    f"{TOI_DA_CACH_HOI}, mỗi cách một cặp ngoặc kép) để tìm một lượt và gộp kết quả")
    ap.add_argument("--tai-ngay", required=True, help="ngày tra, dạng YYYY-MM-DD (BẮT BUỘC: không tự lấy hôm nay)")
    ap.add_argument("--hom-nay", help="ngày dùng để nhắc ngay_kiem_tra (mặc định hôm nay)")
    ap.add_argument("--so", type=int, default=SO_KET_QUA, help=f"số Điều tối đa (mặc định {SO_KET_QUA})")
    ap.add_argument("--toi-da-moi-van-ban", type=int, default=None,
                    help=f"trần cứng số Điều mỗi văn bản (mặc định {TOI_DA_MOI_VAN_BAN}, có nới cho Điều điểm cao)")
    ap.add_argument("--json", action="store_true", help="in JSON thay cho chữ")
    a = ap.parse_args()
    tra_cuu.dat_dau_ra_utf8()
    try:
        ngay = date.fromisoformat(a.tai_ngay)
        hom_nay = date.fromisoformat(a.hom_nay) if a.hom_nay else None
        kho = nap(kho_vbpl=Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None)
        kq = kho.tim_nhieu(a.cau_hoi, ngay, hom_nay, a.so, a.toi_da_moi_van_ban)
    except (LoiTimDieu, ValueError) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(kq, ensure_ascii=False, indent=2) if a.json else in_chu(kq))
    return 0


if __name__ == "__main__":
    sys.exit(main())
