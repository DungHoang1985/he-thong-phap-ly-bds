"""scripts/hieu_luc_rieng.py
Đọc và kiểm dạng bảng hiệu lực riêng từng điều, khoản `hieu-luc-rieng.yaml` (00-QUY-CHE KHO-02 1.11.0 mục 14,
QD-HT-66; L7 20/11/2026). MỘT chỗ duy nhất đọc tệp này: tra_cuu.py, bang_tinh_trang.py, render_md.py, render_a3.py,
kiem_cong.py (B9), may_chu_mcp.py đều gọi qua đây.

Dạng tệp (thư mục của chính văn bản, cạnh thẻ):
  hieu_luc_rieng:
    - nut: "<doc_id>::<đường dẫn>"     mã nút của CHÍNH văn bản
      ngay_hieu_luc: "YYYY-MM-DD"      trống khi hiệu lực gắn với một sự kiện chưa ghi được ngày
      dieu_kien: "…"                   nguyên văn sự kiện; bắt buộc khi ngay_hieu_luc trống
      ngay_het_hieu_luc: "YYYY-MM-DD"  trống nếu điều khoản thi hành không đặt ngày hết riêng
      can_cu: "<doc_id>::<đường dẫn>"  điều khoản thi hành đặt ngày riêng
      ghi_chu: "…"
  nguoi_duyet: "…"
  so_phieu: "…"
Tệp sai dạng → LoiHieuLucRieng nêu tệp, dòng, lý do (không bỏ qua im lặng). Không có tệp = mọi điều, khoản theo ngày
hiệu lực chung của thẻ. Quy tắc tính tại ngày X ở tra_cuu.py (đặc tả tests/ca_tai_ngay_hlr_dac_ta.md).

Dùng:
  python scripts/hieu_luc_rieng.py --kiem            (kiểm dạng mọi tệp trong thư viện; lỗi → mã thoát 1)
"""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thu_vien

TEN_TEP = "hieu-luc-rieng.yaml"
KHOA_DS = "hieu_luc_rieng"
TRUONG = ("nut", "ngay_hieu_luc", "dieu_kien", "ngay_het_hieu_luc", "can_cu", "ghi_chu")
TRUONG_CUOI = ("nguoi_duyet", "so_phieu")
RE_MA_NUT = re.compile(r"^[A-Z]+\d+[A-Za-z]?-\d{4}-[A-Z0-9-]+(::[A-Za-z0-9-]+)+$")


class LoiHieuLucRieng(Exception):
    pass


def _ngay(v: Any) -> date | None:
    s = str(v if v is not None else "").strip()
    return date.fromisoformat(s) if s else None


def kiem_noi_dung(d: Any, ten: str, doc_id: str | None = None) -> list[str]:
    """Các lỗi dạng của một bảng đã đọc (dict YAML). `doc_id`: văn bản giữ tệp (biết thì kiểm mọi `nut` thuộc nó)."""
    loi: list[str] = []
    if not isinstance(d, dict):
        return [f"{ten}: tệp phải là bảng YAML có khóa {KHOA_DS}"]
    la = sorted(set(d) - {KHOA_DS, *TRUONG_CUOI})
    if la:
        loi.append(f"{ten}: khóa lạ ở gốc tệp {la}")
    for k in TRUONG_CUOI:
        if not str(d.get(k) or "").strip():
            loi.append(f"{ten}: thiếu {k} (tệp vào, đổi qua phiếu)")
    ds = d.get(KHOA_DS)
    if not isinstance(ds, list) or not ds:
        loi.append(f"{ten}: {KHOA_DS} phải là danh sách có ít nhất một dòng")
        return loi
    da_co: dict[str, int] = {}
    van_ban = set()
    for i, r in enumerate(ds, 1):
        o = f"{ten} dòng {i}"
        if not isinstance(r, dict):
            loi.append(f"{o}: dòng phải là bảng các trường {list(TRUONG)}")
            continue
        thieu = [k for k in TRUONG if k not in r]
        la = sorted(set(r) - set(TRUONG))
        if thieu:
            loi.append(f"{o}: thiếu trường {thieu}")
        if la:
            loi.append(f"{o}: trường lạ {la}")
        nut = str(r.get("nut") or "").strip()
        if not RE_MA_NUT.match(nut):
            loi.append(f"{o}: nut {nut!r} không đúng dạng <doc_id>::<đường dẫn>")
        else:
            did = nut.split("::", 1)[0]
            van_ban.add(did)
            if doc_id and did != doc_id:
                loi.append(f"{o}: nut {nut} không thuộc văn bản {doc_id} của tệp")
            if nut in da_co:
                loi.append(f"{o}: nut {nut} trùng dòng {da_co[nut]}")
            da_co.setdefault(nut, i)
        can_cu = str(r.get("can_cu") or "").strip()
        if not RE_MA_NUT.match(can_cu):
            loi.append(f"{o}: can_cu {can_cu!r} không đúng dạng <doc_id>::<đường dẫn>")
        ngay = {}
        for k in ("ngay_hieu_luc", "ngay_het_hieu_luc"):
            try:
                ngay[k] = _ngay(r.get(k))
            except ValueError:
                loi.append(f"{o}: {k} {r.get(k)!r} không phải ngày YYYY-MM-DD")
                ngay[k] = None
        if "ngay_hieu_luc" in r and not str(r.get("ngay_hieu_luc") or "").strip() \
                and not str(r.get("dieu_kien") or "").strip():
            loi.append(f"{o}: ngay_hieu_luc trống thì phải ghi dieu_kien (nguyên văn sự kiện)")
        if ngay["ngay_hieu_luc"] and ngay["ngay_het_hieu_luc"] and ngay["ngay_het_hieu_luc"] <= ngay["ngay_hieu_luc"]:
            loi.append(f"{o}: ngay_het_hieu_luc phải sau ngay_hieu_luc")
    if doc_id is None and len(van_ban) > 1:
        loi.append(f"{ten}: các dòng thuộc nhiều văn bản {sorted(van_ban)} — tệp chỉ ghi nút của chính văn bản")
    return loi


def doc_tep(tep: Path, doc_id: str | None = None, ten: str | None = None) -> list[dict[str, Any]]:
    """Các dòng của một tệp (đã kiểm dạng). Ngày trả dạng date hoặc None."""
    ten = ten or Path(tep).parent.name
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise LoiHieuLucRieng(f"{ten}: không đọc được YAML ({exc})") from None
    loi = kiem_noi_dung(d, ten, doc_id)
    if loi:
        raise LoiHieuLucRieng("; ".join(loi))
    return [{"bang": ten, "nut": str(r["nut"]).strip(), "ngay_hieu_luc": _ngay(r["ngay_hieu_luc"]),
             "dieu_kien": str(r.get("dieu_kien") or "").strip(),
             "ngay_het_hieu_luc": _ngay(r["ngay_het_hieu_luc"]), "can_cu": str(r["can_cu"]).strip(),
             "ghi_chu": str(r.get("ghi_chu") or "")} for r in d[KHOA_DS]]


def cac_tep(kho_vbpl: Path) -> list[Path]:
    """Mọi tệp hiệu lực riêng của thư viện (thư mục văn bản ở mọi nhóm)."""
    return sorted(Path(kho_vbpl).glob(f"*/*/*/{TEN_TEP}"))


def _doc_id_cua_tep(tep: Path, cac_the: dict[str, dict[str, Any]]) -> str | None:
    """Văn bản giữ tệp: thẻ nằm cùng thư mục (thư viện) hoặc thẻ cùng tên gốc (bản chụp: hieu-luc-rieng/<tên>.yaml
    ứng với the/<tên>.md)."""
    tep = Path(tep)
    for did, the in cac_the.items():
        p = Path(str(the.get("_tep") or ""))
        if (tep.name == TEN_TEP and p.parent == tep.parent) or (tep.name != TEN_TEP and p.stem == tep.stem):
            return did
    return None


def doc_bang(cac_tep_: list[Path], cac_the: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """{mã nút: dòng} của mọi tệp. Biết thẻ thì đòi tệp có thẻ cùng chỗ và mọi nút thuộc văn bản đó."""
    ra: dict[str, dict[str, Any]] = {}
    for f in cac_tep_:
        f = Path(f)
        ten = f.parent.name if f.name == TEN_TEP else f.stem
        did = None
        if cac_the is not None:
            did = _doc_id_cua_tep(f, cac_the)
            if did is None:
                raise LoiHieuLucRieng(f"{ten}: không có thẻ văn bản cùng chỗ với tệp {f.name}")
        for r in doc_tep(f, did, ten):
            if r["nut"] in ra:
                raise LoiHieuLucRieng(f"{ten}: nut {r['nut']} đã có ở bảng {ra[r['nut']]['bang']}")
            ra[r["nut"]] = r
    return ra


def nap_mac_dinh(kho_vbpl: Path | None = None, cac_the: dict[str, dict[str, Any]] | None = None
                 ) -> dict[str, dict[str, Any]]:
    goc = Path(kho_vbpl) if kho_vbpl else thu_vien.goc_thu_vien()
    return doc_bang(cac_tep(goc), cac_the if cac_the is not None else thu_vien.doc_tat_ca_the())


def main() -> int:
    ap = argparse.ArgumentParser(description="Kiểm dạng các tệp hieu-luc-rieng.yaml của thư viện")
    ap.add_argument("--kiem", action="store_true", help="kiểm mọi tệp; lỗi → mã thoát 1")
    ap.add_argument("--kho", help="gốc thư viện (mặc định theo thu_vien.goc_thu_vien)")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    goc = Path(a.kho) if a.kho else thu_vien.goc_thu_vien()
    tep = cac_tep(goc)
    try:
        bang = doc_bang(tep, thu_vien.doc_tat_ca_the())
    except LoiHieuLucRieng as exc:
        print(json.dumps({"dat": False, "so_tep": len(tep), "loi": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"dat": True, "so_tep": len(tep), "so_dong": len(bang)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
