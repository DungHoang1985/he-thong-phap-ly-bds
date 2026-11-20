"""scripts/bang_tinh_trang.py
Bảng tình trạng hiệu lực dùng chung (N1, K3b 13/11/2026; rà soát kiến trúc 12/11/2026 mục 3.2).

MỘT nguồn hiệu lực: bảng này KHÔNG viết lại quy tắc nào. Tình trạng cấp văn bản lấy bằng `hieu_luc.tai_ngay`
(quy tắc V, A4), tình trạng cấp nút lấy bằng `tra_cuu.tai_ngay` (quy tắc N1–N9, B3); bảng chỉ gọi lại hai hàm đó
tại các MỐC — ngày mà kết quả có thể đổi (ngày hiệu lực, hết hiệu lực của thẻ; ngày hiệu lực của từng hàng sửa
đổi) — và lưu các ĐOẠN THỜI GIAN [từ ngày, tình trạng]. Tra tại ngày X = lấy đoạn cuối cùng có "từ ngày" ≤ X.

Ai đọc bảng:
  - render_md.py: khung cảnh báo sửa đổi (danh sách hàng `hang`, một cách gộp hàng trùng), dòng báo ở nút nằm trong
    nút bị bãi bỏ, tình trạng tại ngày xem trên trang văn bản, trang chủ, trang chủ đề (qua docs/js/tinh_trang.js);
  - render_a3.py: mốc lịch (hàng đã gộp) và văn bản thay thế (hai chiều, theo hieu_luc.tai_ngay);
  - docs/js/legal_a3.js: một hàm tra đoạn (không chứa quy tắc);
  - citation_engine.py: `co_hieu_luc` (True/False/None) thay hàm chỉ xét ngày (anh Dũng chọn 13/11/2026).
  tra_cuu.py, tim_dieu.py, kiem_phieu.py vẫn tính trực tiếp (ngày bất kỳ, bản chụp, chữ nguyên văn); kiểm thử
  ngang hàng đòi bảng = tra_cuu tại mọi mốc (tests/test_bang_tinh_trang.py).

Dùng:
  python scripts/bang_tinh_trang.py --ghi      (ghi data/hieu_luc/bang_tinh_trang.json và docs/js/tinh_trang.js)
  python scripts/bang_tinh_trang.py --kiem     (tệp đã ghi khớp bảng tính lại từ thư viện; lệch → mã thoát 1)
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hieu_luc
import tra_cuu

ROOT = Path(__file__).resolve().parent.parent
TEP_BANG = ROOT / "data" / "hieu_luc" / "bang_tinh_trang.json"
TEP_JS = ROOT / "docs" / "js" / "tinh_trang.js"
PHIEN_BAN = 1
CHUA_DU = hieu_luc.CHUA_DU
DAU = ""  # "từ ngày" của đoạn đầu: từ trước mọi mốc

# Từ vựng chung (một chỗ): tình trạng → (lớp CSS, nhãn hiển thị). Trang, lịch và JS đọc từ đây.
NHAN_VAN_BAN = {
    "còn hiệu lực": ("con-hieu-luc", "Còn hiệu lực"),
    "chưa hiệu lực": ("chua-hieu-luc", "Chưa có hiệu lực"),
    "hết hiệu lực một phần": ("het-mot-phan", "Hết hiệu lực một phần"),
    "hết hiệu lực": ("het-hieu-luc", "Hết hiệu lực"),
    CHUA_DU: ("chua-du", "Chưa đủ cơ sở xác định"),
}
NHAN_NUT = {
    CHUA_DU: "Chưa đủ cơ sở xác định",
    "văn bản chưa hiệu lực": "Văn bản chưa có hiệu lực",
    "văn bản hết hiệu lực": "Văn bản hết hiệu lực",
    "đã bãi bỏ": "Đã bãi bỏ",
    "đã sửa đổi": "Đã sửa đổi",
    "điều khoản chưa hiệu lực": "Điều khoản chưa có hiệu lực",
    "điều khoản hết hiệu lực": "Điều khoản hết hiệu lực",
    "sửa một phần": "Sửa một phần",
    "có sửa đổi liên quan": "Có sửa đổi liên quan",
    "nguyên văn": "Nguyên văn",
}


class LoiBangTinhTrang(Exception):
    pass


# ------------------------------------------------------------------ cấp văn bản

def co_hieu_luc(doc_id: str, ngay: str | date, cac_the: dict[str, dict[str, Any]]) -> bool | None:
    """True / False / None theo hieu_luc.tai_ngay: còn (một phần) → True; chưa hoặc hết → False; chưa đủ cơ sở
    → None. Mã không hợp lệ → None."""
    try:
        tt = hieu_luc.tai_ngay(doc_id, ngay, cac_the)["tinh_trang"]
    except Exception:
        return None
    if tt in ("còn hiệu lực", "hết hiệu lực một phần"):
        return True
    if tt in ("chưa hiệu lực", "hết hiệu lực"):
        return False
    return None


def the_tu_registry(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Khối `hieu_luc` của registry (sinh_registry chép từ thẻ, A2 kiểm khớp) dưới dạng thẻ cho hieu_luc.tai_ngay —
    để máy dẫn chiếu dùng cùng quy tắc mà không phải đọc thư viện. Văn bản không có khối `hieu_luc` = không có thẻ."""
    ra: dict[str, dict[str, Any]] = {}
    for d in registry.get("documents", []):
        hl = d.get("hieu_luc") or {}
        if not hl:
            continue
        ra[d["doc_id"]] = {"doc_id": d["doc_id"], "so_hieu": d.get("number") or d.get("official_number") or d["doc_id"],
                           **{k: hl.get(k, "") for k in ("tinh_trang", "ngay_hieu_luc", "ngay_het_hieu_luc",
                                                         "ngay_kiem_tra", "bac_nguon", "du_kien")}}
    return ra


def _iso(d: date | None) -> str:
    return d.isoformat() if d else DAU


def _moc_van_ban(the: dict[str, Any] | None) -> list[date]:
    """Ngày mà hieu_luc.tai_ngay của văn bản có thể đổi kết quả: ngày hiệu lực, ngày hết hiệu lực của thẻ."""
    if not the:
        return []
    return sorted({d for d in (hieu_luc._ngay(the.get("ngay_hieu_luc")), hieu_luc._ngay(the.get("ngay_het_hieu_luc")))
                   if d})


def _gop_doan(doan: list[list[Any]]) -> list[list[Any]]:
    """Bỏ đoạn liền sau có cùng nội dung (trừ "từ ngày")."""
    ra: list[list[Any]] = []
    for d in doan:
        if not ra or ra[-1][1:] != d[1:]:
            ra.append(d)
    return ra


def doan_van_ban(doc_id: str, cac_the: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Một dòng `van_ban`: phần không đổi theo ngày + các đoạn [từ ngày, tinh_trang, tu_ngay]."""
    the = cac_the.get(doc_id)
    moc = _moc_van_ban(the)
    doan = []
    for i, tu in enumerate([None, *moc]):
        x = tu or (moc[0] - timedelta(days=1) if moc else date(2000, 1, 1))
        kq = hieu_luc.tai_ngay(doc_id, x, cac_the)
        doan.append([_iso(tu), kq["tinh_trang"], kq["tu_ngay"]])
    kq = hieu_luc.tai_ngay(doc_id, date(2000, 1, 1), cac_the)
    return {"co_the": kq["co_the"], "thay_the_boi": kq["thay_the_boi"], "co_the_trich_dan": kq["co_the_trich_dan"],
            "co_du_kien": kq["co_du_kien"], "tinh_trang_the": str((the or {}).get("tinh_trang") or "").strip(),
            "ngay_hieu_luc": str((the or {}).get("ngay_hieu_luc") or "").strip(),
            "ngay_het_hieu_luc": str((the or {}).get("ngay_het_hieu_luc") or "").strip(),
            "ngay_kiem_tra": str((the or {}).get("ngay_kiem_tra") or "").strip(),
            "doan": _gop_doan(doan)}


# ------------------------------------------------------------------ hàng sửa đổi

def khoa_hien_thi(h: dict[str, Any]) -> tuple[str, str, str, str]:
    """Một hàng hiển thị = (nút bị sửa, hành động, nút sửa, ngày). Cách gộp hàng trùng DUY NHẤT cho trang và lịch."""
    ngay = h["ngay_hieu_luc"].isoformat() if hasattr(h["ngay_hieu_luc"], "isoformat") else str(h["ngay_hieu_luc"])
    return (h["nut"], h["hanh_dong"], h["nut_moi"], ngay)


def gop_hang(hang: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Các hàng sua-doi.yaml (tra_cuu.doc_bang) gộp theo khoa_hien_thi, xếp theo ngày, nút sửa, hành động, nút —
    thứ tự cố định để dựng lại cho cùng kết quả. Hàng giữ nguyên trường của tra_cuu (ngay_hieu_luc là date)."""
    ra, da_co = [], set()
    for h in sorted(hang, key=lambda x: (x["ngay_hieu_luc"], x["nut_moi"], x["hanh_dong"], x["nut"])):
        k = khoa_hien_thi(h)
        if k not in da_co:
            da_co.add(k)
            ra.append(h)
    return ra


def van_ban_sua(h: dict[str, Any], cac_the: dict[str, dict[str, Any]]) -> str:
    """Văn bản sửa của một hàng: theo nut_moi; không có thì văn bản giữ bảng (thư mục chứa sua-doi.yaml)."""
    if h.get("nut_moi"):
        return h["nut_moi"].split("::")[0]
    for did, the in sorted(cac_the.items()):
        if Path(str(the.get("_tep", ""))).parent.name == h.get("bang"):
            return did
    return ""


# ------------------------------------------------------------------ lập bảng

def lap_bang(cac_the: dict[str, dict[str, Any]], hang: list[dict[str, Any]], cay: tra_cuu.CayNut,
             them_doc_id: list[str] | None = None, rieng: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Bảng đầy đủ. Đầu vào qua tham số (chạy được trên bản chụp A4, B3, L7). `rieng`: bảng hiệu lực riêng
    (hieu_luc_rieng.doc_bang); rỗng thì bảng giống hệt trước L7 trừ từ vựng nhan_nut."""
    rieng = rieng or {}
    hg = gop_hang(hang)
    so_thu_tu = {khoa_hien_thi(h): i for i, h in enumerate(hg)}

    # Văn bản: mọi thẻ, mọi văn bản của kho ngữ liệu, mọi số hiệu thẻ khác nhắc tới (thay thế, bị thay thế).
    theo_so_hieu = {str(t.get("so_hieu")): did for did, t in cac_the.items()}
    ds = set(cac_the) | {m.split("::", 1)[0] for m in cay.nut} | set(them_doc_id or [])
    for t in cac_the.values():
        for sh in [*(t.get("thay_the") or []), *(t.get("bi_thay_the_boi") or [])]:
            did = hieu_luc._doc_id_tham_chieu(str(sh), theo_so_hieu)
            if did:
                ds.add(did)
    van_ban = {}
    for did in sorted(ds):
        try:
            van_ban[did] = doan_van_ban(did, cac_the)
        except Exception:  # mã không đúng dạng K1 → không vào bảng; tra sẽ trả "không có thẻ"
            continue

    # Nút có hàng trong phạm vi (chính nút, tổ tiên, con cháu của nút có hàng) → đoạn riêng; nút khác suy từ văn bản.
    pham_vi: dict[str, set[int]] = {}
    for h in hg:
        if not cay.co(h["nut"]):
            continue
        i = so_thu_tu[khoa_hien_thi(h)]
        for m in [h["nut"], *cay.to_tien(h["nut"]), *cay.con_chau(h["nut"])]:
            pham_vi.setdefault(m, set()).add(i)
    # Nút chịu hiệu lực riêng (L7): nút có dòng và mọi con cháu (kế thừa dòng) → cũng có đoạn riêng; mốc thêm
    # ngày hiệu lực, ngày hết hiệu lực của dòng áp.
    nut_rieng = {m for m_r in rieng if cay.co(m_r) for m in [m_r, *cay.con_chau(m_r)]}
    nut: dict[str, Any] = {}
    for ma in sorted(set(pham_vi) | nut_rieng):
        did = tra_cuu.doc_id_cua(ma)
        pv = pham_vi.get(ma, set())
        r = tra_cuu.dong_rieng_ap(ma, cay, rieng)
        moc_r = {d for d in (r["ngay_hieu_luc"], r["ngay_het_hieu_luc"]) if d} if r else set()
        moc = sorted(set(_moc_van_ban(cac_the.get(did))) | {hg[i]["ngay_hieu_luc"] for i in pv} | moc_r)
        doan = []
        for tu in [None, *moc]:
            x = tu or (moc[0] - timedelta(days=1) if moc else date(2000, 1, 1))
            kq = tra_cuu.tai_ngay(ma, x, cay, hang, cac_the, hom_nay=x, rieng=rieng)
            ap = sorted(i for i in pv if tra_cuu.khoa_hang(hg[i]) in set(kq["sua_doi_ap_dung"]))
            doan.append([_iso(tu), kq["tinh_trang_nut"], ap])
        nut[ma] = {"pham_vi": sorted(pv), "doan": _gop_doan(doan)}
        if r:
            nut[ma]["rieng"] = r["nut"]

    # Nút nằm trong nút bị bãi bỏ (hàng bãi bỏ ở tổ tiên): dòng báo tại chính nút trên trang.
    bai_bo_nut_chua: dict[str, list[int]] = {}
    for h in hg:
        if h["hanh_dong"] == "bãi bỏ" and cay.co(h["nut"]):
            for m in cay.con_chau(h["nut"]):
                bai_bo_nut_chua.setdefault(m, []).append(so_thu_tu[khoa_hien_thi(h)])

    anh_xa = {CHUA_DU: CHUA_DU, "chưa hiệu lực": "văn bản chưa hiệu lực", "hết hiệu lực": "văn bản hết hiệu lực",
              "còn hiệu lực": "nguyên văn", "hết hiệu lực một phần": "nguyên văn"}
    ra = {
        "phien_ban": PHIEN_BAN,
        "ghi_chu": "Sinh bởi scripts/bang_tinh_trang.py từ thẻ + sua-doi.yaml + data/documents; tra tại ngày X = đoạn "
                   "cuối có từ ngày ≤ X. Quy tắc ở hieu_luc.py (văn bản) và tra_cuu.py (nút); không sửa tay.",
        "nguon": nguon(cac_the, hang, cay),
        "nhan_van_ban": {k: list(v) for k, v in NHAN_VAN_BAN.items()},
        "nhan_nut": NHAN_NUT,
        "anh_xa_van_ban_sang_nut": anh_xa,
        "van_ban": van_ban,
        "nut": nut,
        "hang": [{"ma": f"{h['bang']}#{i}", "khoa": tra_cuu.khoa_hang(h), "bang": h["bang"], "nut": h["nut"],
                  "hanh_dong": h["hanh_dong"], "nut_moi": h["nut_moi"], "ngay_hieu_luc": h["ngay_hieu_luc"].isoformat(),
                  "ghi_chu": h["ghi_chu"], "van_ban_sua": van_ban_sua(h, cac_the), "co_nut": cay.co(h["nut"])}
                 for i, h in enumerate(hg)],
        "bai_bo_nut_chua": {m: sorted(v) for m, v in sorted(bai_bo_nut_chua.items())},
    }
    if rieng:  # chỉ có khóa khi thư viện có tệp hieu-luc-rieng.yaml (không có thì bảng giữ nguyên từng byte)
        ra["nguon"]["hieu_luc_rieng"] = hashlib.sha256(json.dumps(
            {m: tra_cuu.dong_rieng_ra(r, "") for m, r in sorted(rieng.items())}, ensure_ascii=False,
            sort_keys=True).encode()).hexdigest()
        ra["hieu_luc_rieng"] = {m: tra_cuu.dong_rieng_ra(r, "chinh") for m, r in sorted(rieng.items())}
        ra["ghi_chu"] += " Hiệu lực riêng từng điều, khoản: hieu-luc-rieng.yaml (khóa hieu_luc_rieng, nut[…].rieng)."
    return ra


def nguon(cac_the: dict[str, dict[str, Any]], hang: list[dict[str, Any]], cay: tra_cuu.CayNut) -> dict[str, str]:
    """Mã băm đầu vào (không ghi ngày dựng — dựng lại cho cùng kết quả, C10)."""
    def bam(o: Any) -> str:
        return hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
    return {"the": bam({k: {kk: vv for kk, vv in v.items() if kk != "_tep"} for k, v in cac_the.items()}),
            "sua_doi": bam(hang), "nut": bam(sorted(cay.nut))}


# ------------------------------------------------------------------ tra bảng

def _doan_tai(doan: list[list[Any]], x: str) -> list[Any]:
    chon = doan[0]
    for d in doan:
        if d[0] <= x:
            chon = d
        else:
            break
    return chon


def tra_van_ban(bang: dict[str, Any], doc_id: str, ngay: str | date) -> dict[str, Any]:
    """Sáu trường A4 tại ngày X, chỉ đọc bảng. Văn bản không có trong bảng = không có thẻ, không bị thay thế."""
    x = ngay.isoformat() if isinstance(ngay, date) else str(ngay)
    v = bang["van_ban"].get(doc_id)
    if v is None:
        return {"co_the": False, "tinh_trang": CHUA_DU, "tu_ngay": "", "thay_the_boi": [],
                "co_the_trich_dan": False, "co_du_kien": False}
    d = _doan_tai(v["doan"], x)
    return {"co_the": v["co_the"], "tinh_trang": d[1], "tu_ngay": d[2], "thay_the_boi": v["thay_the_boi"],
            "co_the_trich_dan": v["co_the_trich_dan"], "co_du_kien": v["co_du_kien"]}


def tra_nut(bang: dict[str, Any], ma: str, ngay: str | date, cac_nut: set[str] | None = None) -> dict[str, Any]:
    """Năm trường B3 tại ngày X, chỉ đọc bảng. `cac_nut`: mã nút của kho ngữ liệu (để biết co_nut)."""
    x = ngay.isoformat() if isinstance(ngay, date) else str(ngay)
    did = ma.split("::", 1)[0]
    vb = tra_van_ban(bang, did, x)["tinh_trang"]
    co = ma in bang["nut"] or (cac_nut is not None and ma in cac_nut)
    ra = {"co_nut": co, "tinh_trang_van_ban": vb}
    if not co:
        return {**ra, "tinh_trang_nut": CHUA_DU, "sua_doi_ap_dung": [], "sua_doi_chua_hieu_luc": [],
                "hieu_luc_rieng_ap": ""}
    n = bang["nut"].get(ma)
    if n is None:
        return {**ra, "tinh_trang_nut": bang["anh_xa_van_ban_sang_nut"][vb], "sua_doi_ap_dung": [],
                "sua_doi_chua_hieu_luc": [], "hieu_luc_rieng_ap": ""}
    d = _doan_tai(n["doan"], x)
    ap = set(d[2])
    return {**ra, "tinh_trang_nut": d[1], "hieu_luc_rieng_ap": n.get("rieng", ""),
            "sua_doi_ap_dung": sorted({bang["hang"][i]["khoa"] for i in ap}),
            "sua_doi_chua_hieu_luc": sorted({bang["hang"][i]["khoa"] for i in n["pham_vi"] if i not in ap})}


# ------------------------------------------------------------------ ghi, kiểm

def noi_dung_tep(bang: dict[str, Any]) -> tuple[str, str]:
    """(JSON, JS) — cùng một nội dung; JS gán window.__TINH_TRANG__ để chạy được dưới file:// (không fetch)."""
    j = json.dumps(bang, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return j + "\n", f"window.__TINH_TRANG__ = {j};\n"


def ghi(bang: dict[str, Any], tep_bang: Path = TEP_BANG, tep_js: Path = TEP_JS) -> None:
    j, js = noi_dung_tep(bang)
    for p, s in ((tep_bang, j), (tep_js, js)):
        Path(p).parent.mkdir(parents=True, exist_ok=True)
        Path(p).write_bytes(s.encode("utf-8"))


def kiem(bang: dict[str, Any], tep_bang: Path = TEP_BANG, tep_js: Path = TEP_JS) -> list[str]:
    j, js = noi_dung_tep(bang)
    loi = []
    for p, s in ((tep_bang, j), (tep_js, js)):
        if not Path(p).exists():
            loi.append(f"thiếu {Path(p).as_posix()}")
        elif Path(p).read_bytes() != s.encode("utf-8"):
            loi.append(f"{Path(p).as_posix()} lệch bảng tính lại từ thư viện (chạy lại --ghi)")
    return loi


def nap(kho_vbpl: Path | None = None, thu_muc_documents: Path | None = None):
    """(cac_the, hang, cay) của thư viện thật; cùng cách nạp với tra_cuu.py. Bảng hiệu lực riêng: nap_rieng."""
    import thu_vien
    goc = _goc(kho_vbpl)
    cay = tra_cuu.CayNut(thu_muc_documents) if thu_muc_documents else tra_cuu.CayNut()
    return thu_vien.doc_tat_ca_the(), tra_cuu.doc_bang(tra_cuu.cac_tep_bang(goc)), cay


def _goc(kho_vbpl: Path | None = None) -> Path:
    import thu_vien
    return Path(kho_vbpl) if kho_vbpl else (Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL")
                                          else thu_vien.goc_thu_vien())


def nap_rieng(cac_the: dict[str, dict[str, Any]], kho_vbpl: Path | None = None) -> dict[str, dict[str, Any]]:
    """Bảng hiệu lực riêng của thư viện thật (L7)."""
    import hieu_luc_rieng
    return hieu_luc_rieng.nap_mac_dinh(_goc(kho_vbpl), cac_the)


def main() -> int:
    ap = argparse.ArgumentParser(description="Bảng tình trạng hiệu lực dùng chung (N1)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ghi", action="store_true")
    g.add_argument("--kiem", action="store_true")
    a = ap.parse_args()
    tra_cuu.dat_dau_ra_utf8()
    cac_the, hang, cay = nap()
    bang = lap_bang(cac_the, hang, cay, rieng=nap_rieng(cac_the))
    if a.ghi:
        ghi(bang)
        print(f"Đã ghi {TEP_BANG.relative_to(ROOT).as_posix()}, {TEP_JS.relative_to(ROOT).as_posix()}: "
              f"{len(bang['van_ban'])} văn bản, {len(bang['nut'])} nút có đoạn riêng, {len(bang['hang'])} hàng")
        return 0
    loi = kiem(bang)
    print(json.dumps({"dat": not loi, "loi": loi}, ensure_ascii=False))
    return 0 if not loi else 1


if __name__ == "__main__":
    sys.exit(main())
