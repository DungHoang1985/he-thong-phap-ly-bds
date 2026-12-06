"""scripts/tra_cuu.py
Tra một nút (Điều, khoản, điểm, Chương, Mục, Phụ lục) TẠI NGÀY X theo các bảng sửa đổi cấp điều khoản (cổng GĐ2b, B3, B6).

Ghép bản hợp nhất tại ngày X ngay khi tra (nguyên văn nút + các hàng sửa đổi đã có hiệu lực kèm chữ của nút sửa),
không lưu bản hợp nhất. Quy tắc theo đặc tả tests/ca_tai_ngay_b3_dac_ta.md:
  Phạm vi của nút N: hàng có `nut` là N, tổ tiên hoặc con cháu của N (theo cây cấu trúc của data/documents/*.json,
  Chương ⊃ Mục ⊃ Điều ⊃ khoản ⊃ điểm). Hàng có hiệu lực tại X khi ngay_hieu_luc ≤ X.
  Tình trạng nút (dừng ở quy tắc đầu tiên khớp):
    1. nút không có trong kho ngữ liệu → CHƯA ĐỦ CƠ SỞ
    2–4. tình trạng cả văn bản (hieu_luc.tai_ngay): CHƯA ĐỦ CƠ SỞ → CHƯA ĐỦ CƠ SỞ; chưa hiệu lực → văn bản chưa
         hiệu lực; hết hiệu lực → văn bản hết hiệu lực
    5. bãi bỏ (nút hoặc tổ tiên) → đã bãi bỏ, trừ khi chính nút bị bãi bỏ có hàng sửa đổi muộn hơn (ban hành lại cùng số)
    6. sửa đổi (chính nút) → đã sửa đổi
    7. thay cụm từ, bổ sung (chính nút) → sửa một phần
    8. hàng khác trong phạm vi (tổ tiên, con cháu) → có sửa đổi liên quan
    9. còn lại → nguyên văn
  Hiệu lực riêng từng điều, khoản (L7, `rieng` = hieu_luc_rieng.doc_bang; đặc tả tests/ca_tai_ngay_hlr_dac_ta.md, quy
  tắc NR): dòng áp = dòng của chính nút hoặc tổ tiên gần nhất. Sau quy tắc 1, 2, 4: ngày trống → CHƯA ĐỦ CƠ SỞ (nêu
  điều kiện); ngày riêng > X → điều khoản chưa hiệu lực; ngày hết riêng ≤ X → điều khoản hết hiệu lực; còn lại bỏ quy
  tắc 3 (văn bản chưa hiệu lực theo ngày chung) và xét tiếp 5–9. Dòng ở con cháu chỉ báo (hieu_luc_rieng_lien_quan).
  Không có bảng → như trước.
Nhắc khi ngay_kiem_tra của thẻ (văn bản của nút và văn bản sửa) quá 30 ngày so với hôm nay (câu mở 22).

Dùng:
  python scripts/tra_cuu.py --tai-ngay 2026-11-03 L31-2024-QH15::D251::K2
  python scripts/tra_cuu.py --tai-ngay 2026-11-03 L31-2024-QH15::D251::K2 --chu      (kèm chữ đã ghép)
  python scripts/tra_cuu.py --tai-ngay 2026-11-03 L31-2024-QH15::D251 L31-2024-QH15::D252 --chu   (nhiều mã một lượt)
  python scripts/tra_cuu.py --kiem-ca tests/ca_tai_ngay_b3.json --khoa tests/ca_tai_ngay_b3_khoa.json
  python scripts/tra_cuu.py --ban-chup tests/the_gd2b_b3 --hieu-luc-rieng tests/the_l7_hlr \
      --kiem-ca tests/ca_tai_ngay_hlr.json --khoa tests/ca_tai_ngay_hlr_khoa.json      (bộ ca hiệu lực riêng L7)
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hieu_luc
import hieu_luc_rieng
import thu_vien

ROOT = Path(__file__).resolve().parent.parent
CHUA_DU = hieu_luc.CHUA_DU
HANH_DONG = ("sửa đổi", "bổ sung", "bãi bỏ", "thay cụm từ")
TINH_TRANG_NUT = (CHUA_DU, "văn bản chưa hiệu lực", "văn bản hết hiệu lực", "điều khoản chưa hiệu lực",
                  "điều khoản hết hiệu lực", "đã bãi bỏ", "đã sửa đổi", "sửa một phần", "có sửa đổi liên quan",
                  "nguyên văn")
TRUONG_SO = ("co_nut", "tinh_trang_van_ban", "tinh_trang_nut", "sua_doi_ap_dung", "sua_doi_chua_hieu_luc")
# Bộ ca hiệu lực riêng (L7, tests/ca_tai_ngay_hlr_dac_ta.md) so thêm hai trường.
TRUONG_SO_HLR = (*TRUONG_SO, "hieu_luc_rieng_ap", "hieu_luc_rieng_lien_quan")
TRUONG_TAP = ("sua_doi_ap_dung", "sua_doi_chua_hieu_luc", "hieu_luc_rieng_lien_quan")
SO_NGAY_NHAC_KIEM_TRA = 30
SO_CA_HLR = 19  # bộ ca hiệu lực riêng L7 (tests/ca_tai_ngay_hlr_dac_ta.md)


class LoiTraCuu(Exception):
    pass


# ------------------------------------------------------------------ dữ liệu

class CayNut:
    """Cây cấu trúc của các văn bản trong kho ngữ liệu: mã nút → nút cha, các con, chữ của nút."""

    def __init__(self, thu_muc: Path = ROOT / "data" / "documents"):
        self.cha: dict[str, str | None] = {}
        self.con: dict[str, list[str]] = {}
        self.nut: dict[str, dict[str, Any]] = {}
        for f in sorted(Path(thu_muc).glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            for n in d.get("nodes") or []:
                self._them(n, None)

    def _them(self, n: dict[str, Any], cha: str | None) -> None:
        ma = n.get("id")
        if not isinstance(ma, str) or "type" not in n:
            return
        self.cha[ma], self.nut[ma] = cha, n
        self.con[ma] = []
        if cha:
            self.con[cha].append(ma)
        for c in n.get("children") or []:
            if isinstance(c, dict):
                self._them(c, ma)

    def co(self, ma: str) -> bool:
        return ma in self.nut

    def to_tien(self, ma: str) -> list[str]:
        ra, p = [], self.cha.get(ma)
        while p:
            ra.append(p)
            p = self.cha.get(p)
        return ra

    def con_chau(self, ma: str) -> list[str]:
        ra, hang = [], list(self.con.get(ma, []))
        while hang:
            m = hang.pop()
            ra.append(m)
            hang.extend(self.con.get(m, []))
        return ra

    def chu(self, ma: str, bo_lap_tieu_de: bool = False) -> str:
        """Chữ của nút và mọi nút con, theo thứ tự văn bản (đoạn và ô bảng). `bo_lap_tieu_de`: khi đoạn đầu của một nút
        đúng là dòng tiêu đề thì bỏ một dòng (K5, G1) — chỉ bật ở chỗ TRẢ nguyên văn; bộ tìm giữ cách ghép cũ để điểm
        xếp hạng không đổi."""
        dong: list[str] = []

        def khoi(bs):
            for b in bs or []:
                if b.get("kind") == "para" and b.get("text"):
                    dong.append(b["text"])
                for r in b.get("rows") or []:
                    for o in r.get("cells") or []:
                        khoi(o.get("blocks"))

        def di(n):
            dau = len(dong)
            if n.get("title"):
                dong.append(str(n["title"]))
            khoi(n.get("blocks"))
            if bo_lap_tieu_de and n.get("title") and len(dong) > dau + 1 and dong[dau + 1] == dong[dau]:
                del dong[dau]
            for c in n.get("children") or []:
                if isinstance(c, dict) and "type" in c:
                    di(c)

        if ma in self.nut:
            di(self.nut[ma])
        return "\n".join(dong)


def bam_tai_lieu(thu_muc: Path = ROOT / "data" / "documents") -> dict[str, str]:
    """Tên tệp → SHA-256 của từng tệp tài liệu (data/documents/*.json). citation_engine.py ghi bảng này vào
    citations.json (metadata.tai_lieu_nguon) theo đúng những byte nó đọc; so bảng đó với bảng tính lại trên đĩa thì
    biết dẫn chiếu có được dựng từ đúng bộ tài liệu đang có hay không (máy chủ MCP, rà soát mã K4 ngày 15/11/2026, P2)."""
    return {f.name: hieu_luc.sha256_tep(f) for f in sorted(Path(thu_muc).glob("*.json"))}


def cac_tep_bang(kho_vbpl: Path) -> list[Path]:
    return sorted(Path(kho_vbpl).glob("*/1-qppl/*/sua-doi.yaml"))


def cac_tep_hieu_luc_rieng(kho_vbpl: Path) -> list[Path]:
    """Các tệp hieu-luc-rieng.yaml của thư viện (L7) — cho người chỉ nạp tra_cuu (máy chủ MCP theo dõi tệp)."""
    return hieu_luc_rieng.cac_tep(kho_vbpl)


def doc_bang(cac_tep: list[Path]) -> list[dict[str, Any]]:
    """Mọi hàng tac_dong của các bảng sửa đổi; hàng thiếu trường hoặc sai giá trị → LoiTraCuu (không bỏ qua im lặng)."""
    hang = []
    for f in cac_tep:
        d = yaml.safe_load(Path(f).read_text(encoding="utf-8")) or {}
        ten = Path(f).parent.name if Path(f).name == "sua-doi.yaml" else Path(f).stem
        for i, r in enumerate(d.get("tac_dong") or []):
            nut, hd = str(r.get("nut") or "").strip(), str(r.get("hanh_dong") or "").strip()
            try:
                ngay = date.fromisoformat(str(r.get("ngay_hieu_luc") or "").strip())
            except ValueError:
                raise LoiTraCuu(f"{ten} hàng {i + 1}: ngay_hieu_luc không hợp lệ") from None
            if not nut or hd not in HANH_DONG:
                raise LoiTraCuu(f"{ten} hàng {i + 1}: thiếu nut hoặc hanh_dong lạ {hd!r}")
            hang.append({"bang": ten, "nut": nut, "hanh_dong": hd, "nut_moi": str(r.get("nut_moi") or "").strip(),
                         "ngay_hieu_luc": ngay, "ghi_chu": str(r.get("ghi_chu") or "")})
    return hang


# ------------------------------------------------------------------ tra tại ngày X

def doc_id_cua(ma: str) -> str:
    return ma.split("::", 1)[0]


def khoa_hang(h: dict[str, Any]) -> str:
    return f"{h['nut']}|{h['hanh_dong']}|{h['ngay_hieu_luc'].isoformat()}"


def nhac_kiem_tra(doc_ids: list[str], cac_the: dict[str, dict[str, Any]], hom_nay: date,
                  so_ngay: int = SO_NGAY_NHAC_KIEM_TRA) -> list[str]:
    """Câu mở 22: thẻ có ngay_kiem_tra quá so_ngay ngày so với hôm nay (hoặc chưa kiểm tra) → một dòng nhắc."""
    ra = []
    for did in sorted(set(doc_ids)):
        the = cac_the.get(did)
        if the is None:
            continue
        kt = hieu_luc._ngay(the.get("ngay_kiem_tra"))
        if kt is None:
            ra.append(f"{did}: thẻ chưa ghi ngay_kiem_tra — kiểm tra lại tình trạng hiệu lực")
        elif (hom_nay - kt).days > so_ngay:
            ra.append(f"{did}: thẻ kiểm tra ngày {kt.isoformat()}, đã {(hom_nay - kt).days} ngày (quá {so_ngay}) "
                      "— kiểm tra lại tình trạng hiệu lực")
    return ra


def dong_rieng_ap(ma: str, cay: CayNut, rieng: dict[str, dict[str, Any]] | None) -> dict[str, Any] | None:
    """Dòng hiệu lực riêng áp cho nút: dòng của chính nút, không có thì của tổ tiên gần nhất (đặc tả HLR)."""
    if not rieng:
        return None
    for m in [ma, *cay.to_tien(ma)]:
        if m in rieng:
            return rieng[m]
    return None


def dong_rieng_ra(r: dict[str, Any], quan_he: str) -> dict[str, Any]:
    """Một dòng hiệu lực riêng dạng in được (ngày ISO, trống là \"\")."""
    return {"nut": r["nut"], "quan_he": quan_he, "bang": r["bang"],
            "ngay_hieu_luc": r["ngay_hieu_luc"].isoformat() if r["ngay_hieu_luc"] else "",
            "dieu_kien": r["dieu_kien"],
            "ngay_het_hieu_luc": r["ngay_het_hieu_luc"].isoformat() if r["ngay_het_hieu_luc"] else "",
            "can_cu": r["can_cu"], "ghi_chu": r["ghi_chu"]}


def bai_bo_con_ap(ap_dung: list[tuple[dict[str, Any], str]]) -> list[dict[str, Any]]:
    """Hàng bãi bỏ (chính nút, tổ tiên) còn áp trong các hàng đã có hiệu lực (quy tắc N5). Hàng bãi bỏ B không áp khi
    có hàng sửa đổi R trên ĐÚNG nút của B, R muộn hơn B: nút bị bãi bỏ rồi được ban hành lại cùng số (N2, 06/12/2026:
    NĐ 151/2025 làm hết hiệu lực Điều 23 NĐ 102/2024 từ 01/7/2025, NĐ 226/2025 bổ sung Điều 23 mới từ 15/8/2025).
    Chỉ gỡ cho CHÍNH nút được ban hành lại: nút con của nút cũ (bãi bỏ ở tổ tiên) vẫn đã bãi bỏ — nội dung mới không
    phục hồi khoản, điểm cũ (điều kiện kiểm toán GPT 06/12/2026). Hàng bổ sung trên nút cha không gỡ bãi bỏ nào."""
    sua = [h for h, _ in ap_dung if h["hanh_dong"] == "sửa đổi"]
    return [h for h, qh in ap_dung if h["hanh_dong"] == "bãi bỏ" and qh in ("chinh", "to_tien")
            and not (qh == "chinh" and ban_hanh_lai_sau(h, sua))]


def ban_hanh_lai_sau(b: dict[str, Any], sua: list[dict[str, Any]]) -> bool:
    """Có hàng sửa đổi trên đúng nút của hàng bãi bỏ b, hiệu lực muộn hơn b."""
    return any(r["nut"] == b["nut"] and r["ngay_hieu_luc"] > b["ngay_hieu_luc"] for r in sua)


def tai_ngay(ma: str, ngay: str | date, cay: CayNut, hang: list[dict[str, Any]],
             cac_the: dict[str, dict[str, Any]], hom_nay: date | None = None, kem_chu: bool = False,
             rieng: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """`rieng`: bảng hiệu lực riêng {mã nút: dòng} (hieu_luc_rieng.doc_bang); None hoặc rỗng = mọi nút theo ngày
    chung của thẻ (kết quả như trước L7)."""
    if "::" not in ma:
        raise LoiTraCuu(f"mã nút phải có dạng <doc_id>::<đường dẫn>: {ma!r}")
    x = ngay if isinstance(ngay, date) else date.fromisoformat(str(ngay))
    did = doc_id_cua(ma)
    vb = hieu_luc.tai_ngay(did, x, cac_the)
    co_nut = cay.co(ma)
    ra: dict[str, Any] = {"nut": ma, "ngay": x.isoformat(), "co_nut": co_nut, "tinh_trang_van_ban": vb["tinh_trang"]}

    pham_vi: list[tuple[dict[str, Any], str]] = []  # (hàng, quan hệ: chinh / to_tien / con_chau)
    if co_nut:
        tt, cc = set(cay.to_tien(ma)), set(cay.con_chau(ma))
        for h in hang:
            qh = "chinh" if h["nut"] == ma else "to_tien" if h["nut"] in tt else "con_chau" if h["nut"] in cc else None
            if qh:
                pham_vi.append((h, qh))
    ap_dung = [(h, qh) for h, qh in pham_vi if h["ngay_hieu_luc"] <= x]
    chua = [(h, qh) for h, qh in pham_vi if h["ngay_hieu_luc"] > x]
    # Hiệu lực riêng (L7, đặc tả HLR): dòng áp (chính nút hoặc tổ tiên gần nhất) và dòng liên quan (con cháu).
    r_ap = dong_rieng_ap(ma, cay, rieng) if co_nut else None
    r_lq = sorted(m for m in cay.con_chau(ma) if m in rieng) if co_nut and rieng else []
    r_qua = False  # dòng áp đã có hiệu lực tại X: bỏ quy tắc «văn bản chưa hiệu lực» (NR 4d)

    if not co_nut:
        kq, ly_do = CHUA_DU, "nút không có trong kho ngữ liệu"
        if any(k.startswith(did + "::") for k in cay.nut):  # K5, P5: phân biệt mã gõ lệch với văn bản chưa nạp
            ly_do += " (văn bản này có trong kho ngữ liệu nhưng không có nút mã này — kiểm lại mã)"
    elif vb["tinh_trang"] == CHUA_DU:
        kq, ly_do = CHUA_DU, f"tình trạng văn bản chưa đủ cơ sở ({vb.get('ly_do', '')})"
    elif vb["tinh_trang"] == "hết hiệu lực":
        kq, ly_do = "văn bản hết hiệu lực", vb.get("ly_do", "")
    elif r_ap is not None and r_ap["ngay_hieu_luc"] is None:
        kq, ly_do = CHUA_DU, (f"hiệu lực riêng ({r_ap['nut']}, {r_ap['can_cu']}) gắn với sự kiện chưa ghi ngày: "
                              f"{r_ap['dieu_kien']}")
    elif r_ap is not None and r_ap["ngay_hieu_luc"] > x:
        kq, ly_do = "điều khoản chưa hiệu lực", (f"hiệu lực riêng từ {r_ap['ngay_hieu_luc'].isoformat()} "
                                                 f"({r_ap['nut']}, {r_ap['can_cu']})")
    elif r_ap is not None and r_ap["ngay_het_hieu_luc"] is not None and r_ap["ngay_het_hieu_luc"] <= x:
        kq, ly_do = "điều khoản hết hiệu lực", (f"hết hiệu lực riêng từ {r_ap['ngay_het_hieu_luc'].isoformat()} "
                                                f"({r_ap['nut']}, {r_ap['can_cu']})")
    else:
        r_qua = r_ap is not None
        kq = None
    if kq is not None:
        pass
    elif vb["tinh_trang"] == "chưa hiệu lực" and not r_qua:
        kq, ly_do = "văn bản chưa hiệu lực", vb.get("ly_do", "")
    elif bai_bo_con_ap(ap_dung):
        kq, ly_do = "đã bãi bỏ", "hàng bãi bỏ trên nút hoặc nút chứa nó"
    elif any(h["hanh_dong"] == "sửa đổi" and qh == "chinh" for h, qh in ap_dung):
        kq, ly_do = "đã sửa đổi", "hàng sửa đổi trên chính nút"
    elif any(h["hanh_dong"] in ("thay cụm từ", "bổ sung") and qh == "chinh" for h, qh in ap_dung):
        kq, ly_do = "sửa một phần", "hàng thay cụm từ hoặc bổ sung trên chính nút"
    elif ap_dung:
        kq, ly_do = "có sửa đổi liên quan", "có hàng trên nút chứa nó hoặc nút con"
    else:
        kq, ly_do = "nguyên văn", "không có hàng sửa đổi nào có hiệu lực trong phạm vi nút"

    sua_ap = [h for h, _ in ap_dung if h["hanh_dong"] == "sửa đổi"]
    ban_hanh_lai = [(h, qh) for h, qh in ap_dung if h["hanh_dong"] == "bãi bỏ" and qh in ("chinh", "to_tien")
                    and ban_hanh_lai_sau(h, sua_ap) and (qh == "to_tien" or kq == "đã sửa đổi")]
    if kq in ("đã bãi bỏ", "đã sửa đổi") and ban_hanh_lai:
        ly_do += "; " + "; ".join(
            f"{h['nut']} bãi bỏ từ {h['ngay_hieu_luc'].isoformat()} rồi được ban hành lại cùng số (hàng sửa đổi muộn hơn "
            f"trên đúng nút đó)" + ("" if qh == "chinh" else " — nội dung mới không phục hồi nút con cũ này; xem chữ "
                                  f"mới ở {h['nut']}") for h, qh in ban_hanh_lai)
    if r_qua and vb["tinh_trang"] == "chưa hiệu lực":
        ly_do += (f" (văn bản chưa hiệu lực theo ngày chung, nhưng nút có hiệu lực riêng từ "
                  f"{r_ap['ngay_hieu_luc'].isoformat()} — {r_ap['nut']}, {r_ap['can_cu']})")
    ra.update(tinh_trang_nut=kq, ly_do=ly_do,
              sua_doi_ap_dung=sorted({khoa_hang(h) for h, _ in ap_dung}),
              sua_doi_chua_hieu_luc=sorted({khoa_hang(h) for h, _ in chua}),
              hieu_luc_rieng_ap=r_ap["nut"] if r_ap else "",
              hieu_luc_rieng_lien_quan=r_lq,
              hieu_luc_rieng=([dong_rieng_ra(r_ap, "chinh" if r_ap["nut"] == ma else "to_tien")] if r_ap else [])
              + [dong_rieng_ra(rieng[m], "con_chau") for m in r_lq])
    ra["chi_tiet_hang"] = [{"bang": h["bang"], "nut": h["nut"], "quan_he": qh, "hanh_dong": h["hanh_dong"],
                            "nut_moi": h["nut_moi"], "ngay_hieu_luc": h["ngay_hieu_luc"].isoformat(),
                            "co_hieu_luc": h["ngay_hieu_luc"] <= x, "ghi_chu": h["ghi_chu"]}
                           for h, qh in sorted(pham_vi, key=lambda p: (p[0]["ngay_hieu_luc"], p[0]["nut"]))]
    van_ban_lien_quan = [did] + [doc_id_cua(h["nut_moi"]) for h, _ in pham_vi if h["nut_moi"]]
    ra["nhac_kiem_tra"] = nhac_kiem_tra(van_ban_lien_quan, cac_the, hom_nay or date.today())
    if kem_chu and co_nut:
        ra["ban_ghep"] = {
            "ghi_chu": "ghép khi tra, không lưu; nội dung sửa nằm ở chữ của nút sửa (câu dẫn và đoạn trong ngoặc kép)",
            "nguyen_van": cay.chu(ma, True),
            "sua_doi_da_ap_dung": [{"nut": h["nut"], "hanh_dong": h["hanh_dong"], "nut_moi": h["nut_moi"],
                                    "ngay_hieu_luc": h["ngay_hieu_luc"].isoformat(), "ghi_chu": h["ghi_chu"],
                                    "chu_nut_moi": cay.chu(h["nut_moi"], True) if h["nut_moi"] else ""}
                                   for h, _ in sorted(ap_dung, key=lambda p: (p[0]["ngay_hieu_luc"], p[0]["nut"]))]}
        if ra["hieu_luc_rieng"]:  # chữ điều khoản thi hành đặt ngày riêng (L7)
            ra["ban_ghep"]["hieu_luc_rieng_can_cu"] = [{"nut": d["nut"], "can_cu": d["can_cu"],
                                                        "chu_can_cu": cay.chu(d["can_cu"], True)}
                                                       for d in ra["hieu_luc_rieng"]]
    return ra


def tra_nhieu(cac_ma: list[str], ngay: str | date, cay: CayNut, hang: list[dict[str, Any]],
              cac_the: dict[str, dict[str, Any]], hom_nay: date | None = None,
              kem_chu: bool = False, rieng: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Tra nhiều nút một lượt tại cùng ngày X (K4, rà soát kiến trúc 12/11/2026 mục 3.3): mỗi mã một kết quả của
    `tai_ngay`, đúng thứ tự đưa vào. Mã sai dạng hoặc doc_id sai quy tắc → mục {"nut", "loi"} của riêng mã đó, các mã
    khác vẫn tra (một mã gõ nhầm không làm mất cả lượt). Ngày sai thì ném ValueError cho cả lượt."""
    x = ngay if isinstance(ngay, date) else date.fromisoformat(str(ngay))
    ra: list[dict[str, Any]] = []
    for ma in cac_ma:
        try:
            ra.append(tai_ngay(ma, x, cay, hang, cac_the, hom_nay, kem_chu, rieng))
        except (LoiTraCuu, ValueError) as exc:
            ra.append({"nut": ma, "loi": str(exc)})
    return ra


# ------------------------------------------------------------------ bảng căn cứ (C2, 05/12/2026)

COT_BANG_CAN_CU = ("Mã nút", "Văn bản", "Tiêu đề", "Tình trạng văn bản", "Tình trạng nút",
                   "Hàng sửa đổi đã đến ngày hiệu lực", "Hàng sửa đổi chưa đến ngày hiệu lực", "Hiệu lực riêng",
                   "Nhắc kiểm tra", "Vai trò")
# Hàng sửa đổi nằm trên chính nút, nút cha hay nút con của mã được tra (GPT kiểm toán 05/12/2026: ghi rõ quan hệ).
QUAN_HE_HANG = {"chinh": "chính nút", "to_tien": "nút cha", "con_chau": "nút con"}


def _o(s: Any) -> str:
    """Một ô bảng Markdown: một dòng, không có dấu | trần."""
    return " ".join(str(s or "").split()).replace("|", "\\|")


def bang_can_cu(ket_qua: list[dict[str, Any]], cay: CayNut, cac_the: dict[str, dict[str, Any]]) -> str:
    """Bảng căn cứ (học từ bảng SOT của một kỹ năng tư vấn bên ngoài; AI kiểm toán chọn 05/12/2026): mỗi mã nút một
    dòng do máy điền từ kết quả `tra_nhieu` — tình trạng tại ngày, sửa đổi đã/chưa hiệu lực, hiệu lực riêng, nhắc kiểm
    tra; KHÔNG trích chữ (đọc nguyên văn bằng tra_cuu kèm chữ); cột «Vai trò» để trống cho người hoặc AI điền."""
    dong = ["| " + " | ".join(COT_BANG_CAN_CU) + " |", "|" + "---|" * len(COT_BANG_CAN_CU)]
    for r in ket_qua:
        ma = r.get("nut", "")
        if "loi" in r:
            o = [ma, "", "", "", f"LỖI: {r['loi']}", "", "", "", "", ""]
        else:
            did = doc_id_cua(ma)
            so_hieu = (cac_the.get(did) or {}).get("so_hieu")
            tieu_de = next((str(cay.nut[m].get("title")) for m in [ma, *cay.to_tien(ma)]
                            if m in cay.nut and cay.nut[m].get("title")), "") if r.get("co_nut") else ""
            nut = r.get("tinh_trang_nut", CHUA_DU) if r.get("co_nut") else f"{CHUA_DU} — {r.get('ly_do', '')}"

            def hang(co: bool) -> str:
                return "; ".join(f"[{QUAN_HE_HANG.get(h['quan_he'], h['quan_he'])}] {h['hanh_dong']} {h['nut']}"
                                 + (f" bởi {h['nut_moi']}" if h["nut_moi"] else "")
                                 + f" từ {h['ngay_hieu_luc']}" for h in r.get("chi_tiet_hang") or []
                                 if h["co_hieu_luc"] is co)
            rieng = "; ".join(f"{d['nut']} ({d['quan_he']}): " + (f"từ {d['ngay_hieu_luc']}" if d["ngay_hieu_luc"]
                                                                   else f"chờ sự kiện: {d['dieu_kien']}")
                              + (f", hết {d['ngay_het_hieu_luc']}" if d["ngay_het_hieu_luc"] else "")
                              + f" — căn cứ {d['can_cu']}" for d in r.get("hieu_luc_rieng") or [])
            o = [ma, f"{did} ({so_hieu})" if so_hieu else did, tieu_de, r.get("tinh_trang_van_ban", ""), nut,
                 hang(True), hang(False), rieng, "; ".join(r.get("nhac_kiem_tra") or []), ""]
        dong.append("| " + " | ".join(_o(x) for x in o) + " |")
    return "\n".join(dong)


# ------------------------------------------------------------------ ca "tại ngày X" khóa băm (B3)

def so_dap_an(dap_an: dict[str, Any], may: dict[str, Any],
              truong: tuple[str, ...] = TRUONG_SO) -> tuple[dict[str, Any], list[str]]:
    """Trường lệch và trường thiếu; các danh sách (TRUONG_TAP) so như tập hợp."""
    lech, thieu = {}, [k for k in truong if k not in dap_an]
    for k in truong:
        if k not in dap_an:
            continue
        a, m = dap_an[k], may.get(k)
        bang = set(a) == set(m) if k in TRUONG_TAP and isinstance(a, list) and isinstance(m, list) else a == m
        if not bang:
            lech[k] = {"dap_an": a, "may": m}
    return lech, thieu


def kiem_ca(tep_ca: Path, tep_khoa: Path, cay: CayNut, hang: list[dict[str, Any]],
            cac_the: dict[str, dict[str, Any]], so_ca_toi_thieu: int = 20,
            rieng: dict[str, dict[str, Any]] | None = None, truong: tuple[str, ...] = TRUONG_SO) -> dict[str, Any]:
    """So kết quả máy với đáp án đã khóa. Khóa sai, thiếu duyệt hoặc thiếu ca → lỗi trong báo cáo (không đạt).
    Bộ ca hiệu lực riêng (L7): `rieng` là bảng của bản chụp, `truong` = TRUONG_SO_HLR."""
    loi: list[str] = []
    khoa = json.loads(Path(tep_khoa).read_text(encoding="utf-8"))
    bam = hieu_luc.sha256_tep(tep_ca)
    if bam != khoa.get("sha256"):
        loi.append(f"mã băm tệp ca {bam[:12]}… khác khóa {str(khoa.get('sha256'))[:12]}… (ca bị sửa sau khi khóa)")
    for k in ("nguoi_duyet", "ngay_duyet", "khoa_luc", "nguoi_viet"):
        if not str(khoa.get(k) or "").strip():
            loi.append(f"khóa thiếu {k}")
    ca = json.loads(Path(tep_ca).read_text(encoding="utf-8")).get("ca") or []
    if len(ca) < so_ca_toi_thieu:
        loi.append(f"chỉ có {len(ca)} ca, cần ≥ {so_ca_toi_thieu}")
    ma = [c.get("ma") for c in ca]
    if len(set(ma)) != len(ma):
        loi.append("mã ca trùng")
    if len({c.get("ngay") for c in ca}) < 2:
        loi.append("bộ ca cần nhiều ngày X")
    chi_tiet, dat = [], 0
    for c in ca:
        try:
            may = tai_ngay(c["nut"], c["ngay"], cay, hang, cac_the, rieng=rieng)
        except Exception as exc:  # một ca hỏng không làm sập cả bộ
            chi_tiet.append({"ma": c.get("ma"), "dung": False, "loi": str(exc)})
            continue
        lech, thieu = so_dap_an(c.get("dap_an") or {}, may, truong)
        ok = not lech and not thieu
        dat += ok
        chi_tiet.append({"ma": c.get("ma"), "nut": c["nut"], "ngay": c["ngay"], "dung": ok, "lech": lech,
                         "thieu_truong": thieu, "may": {k: may[k] for k in truong}})
    return {"tep_ca": str(tep_ca), "sha256": bam, "khoa_khop": bam == khoa.get("sha256"), "so_ca": len(ca),
            "so_dat": dat, "loi": loi, "ca": chi_tiet,
            "dat": not loi and len(ca) >= so_ca_toi_thieu and dat == len(ca)}


# ------------------------------------------------------------------ chính

def dat_dau_ra_utf8() -> None:
    """Đầu ra chuẩn và đầu ra lỗi luôn là UTF-8, dù máy có đặt PYTHONUTF8 hay không (lỗi S7, rà soát 12/11/2026):
    khi đầu ra bị dẫn ống, Python trên Windows dùng bảng mã của máy (cp1252) và chữ Việt làm công cụ hỏng với
    "'charmap' codec can't encode" — người gọi dễ hiểu nhầm là tra không ra."""
    for luong in (sys.stdout, sys.stderr):
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8", errors="backslashreplace")


def doc_ban_chup(thu_muc: Path) -> tuple[CayNut, list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Bản chụp của bộ ca B3: the/*.md (thẻ để phẳng) và sua-doi/*.yaml, đúng như người viết mù đã đọc."""
    cac_the: dict[str, dict[str, Any]] = {}
    for tep in sorted((Path(thu_muc) / "the").glob("*.md")):
        the = thu_vien.doc_the(tep)  # không kiem_the: thẻ đã qua kiểm ở thư viện, bản chụp không giữ cây thư mục
        if str(the["doc_id"]) in cac_the:
            raise LoiTraCuu(f"doc_id {the['doc_id']} trùng trong bản chụp")
        cac_the[str(the["doc_id"])] = the
    if not cac_the:
        raise LoiTraCuu(f"bản chụp {thu_muc} không có thẻ")
    return CayNut(), doc_bang(sorted((Path(thu_muc) / "sua-doi").glob("*.yaml"))), cac_the


def nap_mac_dinh(kho_vbpl: Path | None = None) -> tuple[CayNut, list[dict[str, Any]], dict[str, dict[str, Any]]]:
    goc = Path(kho_vbpl) if kho_vbpl else thu_vien.goc_thu_vien()
    return CayNut(), doc_bang(cac_tep_bang(goc)), thu_vien.doc_tat_ca_the()


def doc_rieng_ban_chup(thu_muc: Path, cac_the: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Bảng hiệu lực riêng của bản chụp bộ ca L7: <thu_muc>/hieu-luc-rieng/<thư mục văn bản>.yaml."""
    return hieu_luc_rieng.doc_bang(sorted((Path(thu_muc) / "hieu-luc-rieng").glob("*.yaml")), cac_the)


def main() -> int:
    ap = argparse.ArgumentParser(description="Tra nút tại ngày X theo bảng sửa đổi cấp điều khoản (in JSON)")
    ap.add_argument("ma_nut", nargs="*", help="một hoặc nhiều mã nút; nhiều mã thì in một danh sách JSON")
    ap.add_argument("--tai-ngay", help="ngày X, dạng YYYY-MM-DD")
    ap.add_argument("--chu", action="store_true", help="kèm chữ nguyên văn và chữ các nút sửa (bản ghép, không lưu)")
    ap.add_argument("--bang", action="store_true",
                    help="in bảng căn cứ (Markdown, mỗi mã một dòng, không có chữ; cột Vai trò để trống)")
    ap.add_argument("--hom-nay", help="ngày dùng để nhắc ngay_kiem_tra (mặc định hôm nay)")
    ap.add_argument("--kiem-ca")
    ap.add_argument("--khoa")
    ap.add_argument("--ban-chup", help="thư mục bản chụp có the/ và sua-doi/ (bộ ca B3)")
    ap.add_argument("--hieu-luc-rieng", help="thư mục bản chụp có hieu-luc-rieng/ (bộ ca L7; dùng cùng --ban-chup)")
    a = ap.parse_args()
    dat_dau_ra_utf8()
    try:
        if a.ban_chup:
            cay, hang, cac_the = doc_ban_chup(Path(a.ban_chup))
            rieng = doc_rieng_ban_chup(Path(a.hieu_luc_rieng), cac_the) if a.hieu_luc_rieng else {}
        else:
            goc = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
            cay, hang, cac_the = nap_mac_dinh(goc)
            rieng = hieu_luc_rieng.nap_mac_dinh(goc, cac_the)
        if a.kiem_ca:
            bc = (kiem_ca(Path(a.kiem_ca), Path(a.khoa), cay, hang, cac_the, SO_CA_HLR, rieng, TRUONG_SO_HLR)
                  if a.hieu_luc_rieng else kiem_ca(Path(a.kiem_ca), Path(a.khoa), cay, hang, cac_the))
            print(json.dumps({k: v for k, v in bc.items() if k != "ca"}, ensure_ascii=False, indent=2))
            for c in bc["ca"]:
                if not c["dung"]:
                    print("SAI", json.dumps(c, ensure_ascii=False))
            return 0 if bc["dat"] else 1
        if not (a.ma_nut and a.tai_ngay):
            ap.error("cần mã nút và --tai-ngay, hoặc --kiem-ca và --khoa")
        hom_nay = date.fromisoformat(a.hom_nay) if a.hom_nay else None
        if a.bang:
            kq = tra_nhieu(a.ma_nut, a.tai_ngay, cay, hang, cac_the, hom_nay, False, rieng)
            print(bang_can_cu(kq, cay, cac_the))
            return 2 if any("loi" in r for r in kq) else 0
        if len(a.ma_nut) == 1:  # một mã: đầu ra như trước nay (một đối tượng; lỗi ra đầu ra lỗi, mã thoát 2)
            print(json.dumps(tai_ngay(a.ma_nut[0], a.tai_ngay, cay, hang, cac_the, hom_nay, a.chu, rieng),
                             ensure_ascii=False, indent=2))
            return 0
        kq = tra_nhieu(a.ma_nut, a.tai_ngay, cay, hang, cac_the, hom_nay, a.chu, rieng)
        print(json.dumps(kq, ensure_ascii=False, indent=2))
        return 2 if any("loi" in r for r in kq) else 0
    except (LoiTraCuu, hieu_luc_rieng.LoiHieuLucRieng, ValueError) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
