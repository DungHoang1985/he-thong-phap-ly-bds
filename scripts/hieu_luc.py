"""scripts/hieu_luc.py
Tình trạng hiệu lực CẤP VĂN BẢN tại một ngày X, suy từ thẻ văn bản của thư viện (cổng GĐ2a, A4).

Quy tắc (đặc tả A4, L4b 25/10/2026; nguyên tắc dự án "không dẫn được thì Chưa đủ cơ sở"):
  1. Không có thẻ → CHƯA ĐỦ CƠ SỞ.
  2. ngay_het_hieu_luc có và ≤ X → hết hiệu lực (từ ngày đó).
  3. ngay_hieu_luc có và > X → chưa hiệu lực.
  4. tinh_trang "còn hiệu lực" / "hết hiệu lực một phần", có ngay_kiem_tra, ngay_hieu_luc ≤ X → đúng tình trạng thẻ.
  4b. tinh_trang "hết hiệu lực", có ngay_het_hieu_luc (> X, vì quy tắc 2 chưa khớp), ngay_kiem_tra và
      ngay_hieu_luc ≤ X → còn hiệu lực (câu mở 48, 24/11/2026: tra tại ngày văn bản còn hiệu lực).
  5. Còn lại → CHƯA ĐỦ CƠ SỞ.
Trường trả về: co_the, tinh_trang, tu_ngay, thay_the_boi (doc_id có thẻ thay thế văn bản này — thẻ của nó ghi
bi_thay_the_boi hoặc thẻ khác ghi nó ở thay_the), co_the_trich_dan (thẻ đầy đủ, bac_nguon 1–7), co_du_kien.
Cấp điều khoản (bản hợp nhất tại ngày X theo sua-doi.yaml) làm ở GĐ2b (tra_cuu.py --tai-ngay).

Dùng:
  python scripts/hieu_luc.py --doc-id L143-2025-QH15 --ngay 2026-10-25
  python scripts/hieu_luc.py --kiem-ca tests/ca_tai_ngay_a4.json --khoa tests/ca_tai_ngay_a4_khoa.json
"""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids
import thu_vien

ROOT = Path(__file__).resolve().parent.parent
CHUA_DU = "CHƯA ĐỦ CƠ SỞ"
TINH_TRANG_RA = ("chưa hiệu lực", "còn hiệu lực", "hết hiệu lực một phần", "hết hiệu lực", CHUA_DU)
TRUONG_SO = ("co_the", "tinh_trang", "tu_ngay", "thay_the_boi", "co_the_trich_dan", "co_du_kien")


class LoiHieuLuc(Exception):
    pass


def _ngay(v: Any) -> date | None:
    s = str(v or "").strip()
    return date.fromisoformat(s) if s else None


def _doc_id_tham_chieu(so_hieu: str, theo_so_hieu: dict[str, str]) -> str | None:
    """doc_id của số hiệu được dẫn chiếu; số hiệu có thẻ lấy theo thẻ, không thì suy từ ký hiệu (không suy được → None)."""
    if so_hieu in theo_so_hieu:
        return theo_so_hieu[so_hieu]
    import sinh_registry  # dùng đúng cách suy mã của registry
    try:
        return sinh_registry.doc_id_cua_so_hieu(so_hieu, theo_so_hieu)
    except Exception:
        return None


def tai_ngay(doc_id: str, ngay: str | date, cac_the: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ids.kiem_doc_id(doc_id)
    x = ngay if isinstance(ngay, date) else date.fromisoformat(str(ngay))
    theo_so_hieu = {str(t["so_hieu"]): did for did, t in cac_the.items()}
    the = cac_the.get(doc_id)

    thay = set()
    if the:
        for sh in the.get("bi_thay_the_boi") or []:
            if str(sh) in theo_so_hieu:
                thay.add(theo_so_hieu[str(sh)])
    for did, t in cac_the.items():
        if did == doc_id:
            continue
        for sh in t.get("thay_the") or []:
            if _doc_id_tham_chieu(str(sh), theo_so_hieu) == doc_id:
                thay.add(did)

    ra: dict[str, Any] = {"doc_id": doc_id, "ngay": x.isoformat(), "co_the": the is not None,
                          "thay_the_boi": sorted(thay)}
    if the is None:
        ra.update(tinh_trang=CHUA_DU, tu_ngay="", co_the_trich_dan=False, co_du_kien=False,
                  ly_do="thư viện không có thẻ văn bản này")
        return ra

    hl, het, kt = _ngay(the.get("ngay_hieu_luc")), _ngay(the.get("ngay_het_hieu_luc")), _ngay(the.get("ngay_kiem_tra"))
    tt = str(the.get("tinh_trang") or "").strip()
    if het and het <= x:
        kq, tu, ly_do = "hết hiệu lực", het.isoformat(), "ngay_het_hieu_luc ≤ X"
    elif hl and hl > x:
        kq, tu, ly_do = "chưa hiệu lực", "", "ngay_hieu_luc > X"
    elif tt in ("còn hiệu lực", "hết hiệu lực một phần") and kt and hl and hl <= x:
        kq, tu, ly_do = tt, hl.isoformat(), f"thẻ ghi {tt!r}, kiểm tra {kt.isoformat()}"
    elif tt == "hết hiệu lực" and het and kt and hl and hl <= x:
        kq, tu, ly_do = "còn hiệu lực", hl.isoformat(), (f"thẻ ghi 'hết hiệu lực' từ {het.isoformat()} > X; "
                                                          f"ngay_hieu_luc ≤ X, kiểm tra {kt.isoformat()}")
    else:
        thieu = [k for k, v in (("ngay_hieu_luc", hl), ("tinh_trang", tt), ("ngay_kiem_tra", kt)) if not v]
        kq, tu, ly_do = CHUA_DU, "", "thẻ chưa đủ để kết luận" + (f" (thiếu {', '.join(thieu)})" if thieu else "")
    rut_gon = str(the.get("loai_the") or "").strip() == "rút gọn"
    bac = str(the.get("bac_nguon") or "").strip()
    ra.update(tinh_trang=kq, tu_ngay=tu,
              co_the_trich_dan=(not rut_gon) and bac in {str(i) for i in range(1, 8)},
              co_du_kien=bool(str(the.get("du_kien") or "").strip()), ly_do=ly_do,
              ngay_kiem_tra=kt.isoformat() if kt else "")
    return ra


# ------------------------------------------------------------------ ca "tại ngày X" khóa băm (A4)

def sha256_tep(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def kiem_ca(tep_ca: Path, tep_khoa: Path, cac_the: dict[str, dict[str, Any]], so_ca_toi_thieu: int = 20) -> dict[str, Any]:
    """So kết quả máy với đáp án đã khóa. Khóa sai, thiếu duyệt hoặc thiếu ca → lỗi trong báo cáo (không đạt)."""
    loi: list[str] = []
    khoa = json.loads(Path(tep_khoa).read_text(encoding="utf-8"))
    bam = sha256_tep(tep_ca)
    if bam != khoa.get("sha256"):
        loi.append(f"mã băm tệp ca {bam[:12]}… khác khóa {str(khoa.get('sha256'))[:12]}… (ca bị sửa sau khi khóa)")
    for k in ("nguoi_duyet", "ngay_duyet", "khoa_luc", "nguoi_viet"):
        if not str(khoa.get(k) or "").strip():
            loi.append(f"khóa thiếu {k}")
    d = json.loads(Path(tep_ca).read_text(encoding="utf-8"))
    ca = d.get("ca") or []
    if len(ca) < so_ca_toi_thieu:
        loi.append(f"chỉ có {len(ca)} ca, cần ≥ {so_ca_toi_thieu}")
    ma = [c.get("ma") for c in ca]
    if len(set(ma)) != len(ma):
        loi.append("mã ca trùng")
    chi_tiet, dat = [], 0
    for c in ca:
        try:
            may = tai_ngay(c["doc_id"], c["ngay"], cac_the)
        except Exception as exc:  # một ca hỏng không làm sập cả bộ
            chi_tiet.append({"ma": c.get("ma"), "dung": False, "loi": str(exc)})
            continue
        da = c.get("dap_an") or {}
        lech = {k: {"dap_an": da.get(k), "may": may.get(k)} for k in TRUONG_SO if da.get(k) != may.get(k)}
        thieu = [k for k in TRUONG_SO if k not in da]
        ok = not lech and not thieu
        dat += ok
        chi_tiet.append({"ma": c.get("ma"), "doc_id": c["doc_id"], "dung": ok, "lech": lech, "thieu_truong": thieu,
                         "may": {k: may[k] for k in TRUONG_SO}})
    return {"tep_ca": str(tep_ca), "sha256": bam, "khoa_khop": bam == khoa.get("sha256"), "so_ca": len(ca),
            "so_dat": dat, "loi": loi, "ca": chi_tiet,
            "dat": not loi and len(ca) >= so_ca_toi_thieu and dat == len(ca)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Hiệu lực cấp văn bản tại ngày X, suy từ thẻ thư viện")
    ap.add_argument("--doc-id")
    ap.add_argument("--ngay")
    ap.add_argument("--kiem-ca")
    ap.add_argument("--khoa")
    a = ap.parse_args()
    cac_the = thu_vien.doc_tat_ca_the()
    if a.kiem_ca:
        bc = kiem_ca(Path(a.kiem_ca), Path(a.khoa), cac_the)
        print(json.dumps({k: v for k, v in bc.items() if k != "ca"}, ensure_ascii=False, indent=2))
        for c in bc["ca"]:
            if not c["dung"]:
                print("SAI", json.dumps(c, ensure_ascii=False))
        return 0 if bc["dat"] else 1
    if not (a.doc_id and a.ngay):
        ap.error("cần --doc-id và --ngay, hoặc --kiem-ca và --khoa")
    print(json.dumps(tai_ngay(a.doc_id, a.ngay, cac_the), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
