"""scripts/kiem_phieu.py
Máy kiểm một phiếu phân tích (YAML hoặc JSON), in JSON (cổng GĐ2b, B6; GĐ4 dùng). Phần kiểm được bằng máy của
các nguyên tắc Sổ tay AI v1.1.2 (bảng nguyên tắc của phương án 1.3); phần cần phán đoán vẫn do người kiểm.

  P1 Cấu trúc: đủ trường, đúng thang giá trị của Sổ tay (bảng thuật ngữ), mã mục không trùng, có "tại ngày".
  P2 Truy nguyên (nguyên tắc 4): mã nút căn cứ có thật trong kho ngữ liệu; mã không có → từ chối.
  P3 Thời điểm áp dụng (nguyên tắc 3): căn cứ tại ngày hỏi (tra_cuu.tai_ngay) đã bãi bỏ, văn bản chưa hoặc hết
     hiệu lực, chưa đủ cơ sở → lỗi; căn cứ đã sửa đổi hoặc có sửa đổi liên quan → cảnh báo (dẫn kèm nút sửa).
  P4 Thứ bậc nguồn (nguyên tắc 2, Sổ tay 3.3): văn bản căn cứ không trích dẫn được (thẻ rút gọn) hoặc bậc 6–7 → lỗi.
  P5 Tách bạch (nguyên tắc 5, Sổ tay 3.6): dữ kiện có trạng thái xác nhận và mức độ tin cậy là hai trường riêng;
     suy luận không ghi "Đã xác nhận"; mức "Cao" chỉ khi mọi căn cứ thuộc bậc 1–3.
  P6 Không lấp khoảng trống (nguyên tắc 6, Sổ tay 1.7, 7.8): kết luận "Đủ cơ sở" phải có căn cứ; kết luận không căn cứ
     chỉ được "Chưa đủ cơ sở"; có "Chưa đủ cơ sở" hoặc "Thiếu dữ liệu" thì phải liệt kê dữ liệu còn thiếu.
  P7 Người quyết định (nguyên tắc 1): phiếu có trường nguoi_quyet_dinh (chỉ người điền; máy không điền).
Nhắc ngay_kiem_tra quá 30 ngày của thẻ văn bản căn cứ (câu mở 22) → cảnh báo.
Phiếu GĐ3 (có `mau` hoặc `dau_vet`, hoặc mã `PT-<yyyymmdd>-<số>`; G3A 14/12/2026): thêm các luật của
`kiem_phieu_gd3.py` (Mẫu 1–7, P8 dấu vết, Q1–Q12); phiếu kiểu cũ giữ nguyên hành vi.

Dùng:
  python scripts/kiem_phieu.py phieu.yaml [--hom-nay 2026-11-03]
Mã thoát: 0 hợp lệ, 1 có lỗi, 2 không đọc được phiếu.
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
import kiem_phieu_gd3
import tra_cuu

TRANG_THAI_XAC_NHAN = ("Đã xác nhận", "Chưa xác nhận", "Thiếu dữ liệu", "Có mâu thuẫn", "Cần kiểm tra nguồn")
MUC_TIN_CAY = ("Cao", "Trung bình", "Thấp")
MUC_CO_SO = ("Đủ cơ sở", "Chưa đủ cơ sở", "Có tranh luận")
NUT_LOI = (tra_cuu.CHUA_DU, "văn bản chưa hiệu lực", "văn bản hết hiệu lực", "điều khoản chưa hiệu lực",
           "điều khoản hết hiệu lực", "đã bãi bỏ")
NUT_CANH_BAO = ("đã sửa đổi", "sửa một phần", "có sửa đổi liên quan")
TRUONG_PHIEU = ("ma", "ngay_hoi", "cau_hoi", "du_kien", "gia_dinh", "suy_luan", "ket_luan", "du_lieu_con_thieu",
                "nguoi_quyet_dinh")
TRUONG_MUC = {
    "du_kien": ("ma", "noi_dung", "nguon", "trang_thai_xac_nhan", "muc_tin_cay"),
    "gia_dinh": ("ma", "noi_dung"),
    "suy_luan": ("ma", "noi_dung", "can_cu"),
    "ket_luan": ("ma", "noi_dung", "can_cu", "muc_co_so", "muc_tin_cay"),
}


class LoiPhieu(Exception):
    pass


def doc_phieu(tep: Path) -> dict[str, Any]:
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise LoiPhieu(f"không đọc được phiếu {tep}: {exc}") from None
    if not isinstance(d, dict):
        raise LoiPhieu("phiếu phải là một bảng khóa – giá trị")
    return d


def _ngay(v: Any) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "").strip())
    except ValueError:
        return None


def _ds(v: Any) -> list:
    return v if isinstance(v, list) else []


def kiem(phieu: dict[str, Any], cay: tra_cuu.CayNut, hang: list[dict[str, Any]],
         cac_the: dict[str, dict[str, Any]], hom_nay: date | None = None,
         rieng: dict[str, dict[str, Any]] | None = None, *, ho_so: dict[str, dict] | None = None,
         ban_do: dict[str, dict] | None = None, hien_trang: dict[str, Any] | None = None) -> dict[str, Any]:
    loi: list[dict[str, str]] = []
    canh_bao: list[dict[str, str]] = []

    def L(ma, vi_tri, nd):
        loi.append({"ma_kiem": ma, "vi_tri": vi_tri, "noi_dung": nd})

    def C(ma, vi_tri, nd):
        canh_bao.append({"ma_kiem": ma, "vi_tri": vi_tri, "noi_dung": nd})

    gd3 = kiem_phieu_gd3.la_phieu_gd3(phieu)
    # P1 cấu trúc (phiếu GĐ3 Mẫu 2–7 có cấu trúc bảng riêng — kiểm ở kiem_phieu_gd3)
    for k in (TRUONG_PHIEU if not gd3 or phieu.get("mau") == 1 else ()):
        if k not in phieu:
            L("P1", k, "thiếu trường bắt buộc")
    ngay_hoi = _ngay(phieu.get("ngay_hoi"))
    if "ngay_hoi" in phieu and ngay_hoi is None:
        L("P1", "ngay_hoi", "ngày hỏi không hợp lệ (YYYY-MM-DD)")
    if "du_lieu_con_thieu" in phieu and not isinstance(phieu["du_lieu_con_thieu"], list):
        L("P1", "du_lieu_con_thieu", "phải là danh sách")
    da_thay: set[str] = set()
    for nhom, truong in TRUONG_MUC.items():
        if nhom in phieu and not isinstance(phieu[nhom], list):
            L("P1", nhom, "phải là danh sách")
        for i, m in enumerate(_ds(phieu.get(nhom))):
            vt = f"{nhom}[{i}]"
            if not isinstance(m, dict):
                L("P1", vt, "mỗi mục phải là một bảng khóa – giá trị")
                continue
            vt = f"{nhom}[{m.get('ma') or i}]"
            for k in truong:
                if k not in m or m[k] in (None, ""):
                    L("P1", vt, f"thiếu {k}")
            if m.get("ma"):
                if m["ma"] in da_thay:
                    L("P1", vt, "mã mục trùng")
                da_thay.add(m["ma"])
            if "can_cu" in truong and "can_cu" in m and not isinstance(m["can_cu"], list):
                L("P1", vt, "can_cu phải là danh sách mã nút")
            if m.get("trang_thai_xac_nhan") and m["trang_thai_xac_nhan"] not in TRANG_THAI_XAC_NHAN:
                L("P1", vt, f"trạng thái xác nhận ngoài thang Sổ tay: {m['trang_thai_xac_nhan']!r}")
            if m.get("muc_tin_cay") and m["muc_tin_cay"] not in MUC_TIN_CAY:
                L("P1", vt, f"mức độ tin cậy ngoài thang Sổ tay: {m['muc_tin_cay']!r}")
            if m.get("muc_co_so") and m["muc_co_so"] not in MUC_CO_SO:
                L("P1", vt, f"mức độ cơ sở ngoài thang Sổ tay: {m['muc_co_so']!r}")

    # P2–P4 căn cứ: mọi mã nút ở can_cu (suy luận, kết luận) và nguon có dạng mã nút (dữ kiện)
    tra: dict[str, dict[str, Any]] = {}
    bac_cua: dict[str, int | None] = {}

    def kiem_can_cu(ma_nut: str, vt: str) -> None:
        if not isinstance(ma_nut, str) or "::" not in ma_nut:
            L("P2", vt, f"căn cứ không phải mã nút: {ma_nut!r}")
            return
        if ma_nut not in tra:
            tra[ma_nut] = (tra_cuu.tai_ngay(ma_nut, ngay_hoi, cay, hang, cac_the, hom_nay, rieng=rieng)
                           if ngay_hoi else {})
        r = tra[ma_nut]
        if not cay.co(ma_nut):
            L("P2", vt, f"mã nút không có thật: {ma_nut}")
            return
        if r:
            if r["tinh_trang_nut"] in NUT_LOI:
                L("P3", vt, f"{ma_nut} tại {ngay_hoi.isoformat()}: {r['tinh_trang_nut']}")
            elif r["tinh_trang_nut"] in NUT_CANH_BAO:
                C("P3", vt, f"{ma_nut} tại {ngay_hoi.isoformat()}: {r['tinh_trang_nut']} — dẫn kèm nút sửa "
                  f"{[h['nut_moi'] for h in r['chi_tiet_hang'] if h['co_hieu_luc'] and h['nut_moi']]}")
        did = tra_cuu.doc_id_cua(ma_nut)
        if did not in bac_cua:
            the = cac_the.get(did)
            bac = str((the or {}).get("bac_nguon") or "").strip()
            bac_cua[did] = int(bac) if bac.isdigit() else None
            vb = hieu_luc.tai_ngay(did, ngay_hoi or date.today(), cac_the)
            if the is None or not vb["co_the_trich_dan"]:
                L("P4", vt, f"{did}: văn bản không dùng được làm căn cứ trích dẫn (không có thẻ, thẻ rút gọn "
                  "hoặc thiếu bậc nguồn)")
            elif bac_cua[did] in (6, 7):
                L("P4", vt, f"{did}: nguồn bậc {bac_cua[did]} không được làm căn cứ (Sổ tay 3.3)")

    for nhom in ("suy_luan", "ket_luan"):
        for i, m in enumerate(_ds(phieu.get(nhom))):
            if isinstance(m, dict):
                for nut in _ds(m.get("can_cu")):
                    kiem_can_cu(nut, f"{nhom}[{m.get('ma') or i}]")
    for i, m in enumerate(_ds(phieu.get("du_kien"))):
        if isinstance(m, dict) and isinstance(m.get("nguon"), str) and "::" in m["nguon"]:
            kiem_can_cu(m["nguon"], f"du_kien[{m.get('ma') or i}]")

    # P5 tách bạch
    for i, m in enumerate(_ds(phieu.get("suy_luan"))):
        if isinstance(m, dict) and m.get("trang_thai_xac_nhan") == "Đã xác nhận":
            L("P5", f"suy_luan[{m.get('ma') or i}]", "suy luận không được ghi như dữ kiện đã xác nhận (Sổ tay 3.6)")
    for nhom in ("suy_luan", "ket_luan"):
        for i, m in enumerate(_ds(phieu.get(nhom))):
            if isinstance(m, dict) and m.get("muc_tin_cay") == "Cao":
                cao = [tra_cuu.doc_id_cua(n) for n in _ds(m.get("can_cu")) if isinstance(n, str) and "::" in n]
                if not cao or any((bac_cua.get(d) or 99) > 3 for d in cao):
                    L("P5", f"{nhom}[{m.get('ma') or i}]", "mức \"Cao\" chỉ khi mọi căn cứ thuộc bậc 1–3 (Sổ tay 3.6)")

    # P6 không lấp khoảng trống
    can_thieu = False
    for i, m in enumerate(_ds(phieu.get("ket_luan"))):
        if not isinstance(m, dict):
            continue
        vt = f"ket_luan[{m.get('ma') or i}]"
        co_cc = bool(_ds(m.get("can_cu")))
        if m.get("muc_co_so") == "Đủ cơ sở" and not co_cc:
            L("P6", vt, "kết luận \"Đủ cơ sở\" phải dẫn căn cứ")
        if not co_cc and m.get("muc_co_so") not in (None, "", "Chưa đủ cơ sở"):
            L("P6", vt, "kết luận không có căn cứ chỉ được ghi \"Chưa đủ cơ sở\"")
        if m.get("muc_co_so") == "Chưa đủ cơ sở" or not co_cc:
            can_thieu = True
    if any(isinstance(m, dict) and m.get("trang_thai_xac_nhan") == "Thiếu dữ liệu" for m in _ds(phieu.get("du_kien"))):
        can_thieu = True
    if can_thieu and not _ds(phieu.get("du_lieu_con_thieu")):
        L("P6", "du_lieu_con_thieu", "có \"Chưa đủ cơ sở\" hoặc \"Thiếu dữ liệu\" thì phải liệt kê dữ liệu còn thiếu")

    # P7 người quyết định: chỉ kiểm có trường (thiếu đã báo ở P1); giá trị do người điền
    if str(phieu.get("nguoi_quyet_dinh") or "").strip():
        C("P7", "nguoi_quyet_dinh", "đã điền — xác nhận đúng là người có thẩm quyền tự điền")

    if gd3:
        kiem_phieu_gd3.kiem(phieu, L, C, kiem_can_cu, ngay_hoi, ho_so=ho_so, ban_do=ban_do, hien_trang=hien_trang)

    nhac = sorted({n for r in tra.values() for n in r.get("nhac_kiem_tra", [])})
    for n in nhac:
        C("K22", "can_cu", n)
    return {"phieu": phieu.get("ma"), "ngay_hoi": ngay_hoi.isoformat() if ngay_hoi else None, "hop_le": not loi,
            "so_loi": len(loi), "so_canh_bao": len(canh_bao), "loi": loi, "canh_bao": canh_bao,
            "can_cu": [{k: r[k] for k in ("nut", "tinh_trang_van_ban", "tinh_trang_nut", "sua_doi_ap_dung")}
                       for r in tra.values() if r]}


class LoiDauVetGd3(Exception):
    pass


def nap_gd3(phieu: dict[str, Any], cay, hang, cac_the, rieng, tep_them: list[str] | None = None) -> dict[str, Any]:
    """Phiếu GĐ3: đọc hồ sơ, bản đồ phiếu dẫn (tìm trong du-lieu-gd3/, hoặc --tep MA=đường dẫn) và lập lại dấu vết
    hiện trạng để so (P8). Lỗi đọc/lập dấu vết → LoiDauVetGd3 (mã thoát 2, không vết lỗi Python)."""
    import dau_vet
    try:
        ma = dau_vet.thu_ma_gd3(phieu)
        tep = dau_vet.tim_tep(ma["ho_so"] + ma["ban_do"])
        for x in tep_them or []:
            k, dau_bang, v = x.partition("=")
            if not dau_bang or not k.strip() or not v.strip():
                raise LoiDauVetGd3(f"--tep phải dạng MA=đường_dẫn: {x!r}")
            tep[k.strip()] = Path(v.strip())
        doc = {m: doc_phieu(t) for m, t in tep.items()}
        return _nap_gd3_tiep(phieu, cay, hang, cac_the, rieng, tep, doc)
    except dau_vet.LoiDauVet as exc:
        raise LoiDauVetGd3(str(exc)) from None


def _nap_gd3_tiep(phieu, cay, hang, cac_the, rieng, tep, doc) -> dict[str, Any]:
    import dau_vet
    ho_so = {m: d for m, d in doc.items() if m.startswith("HS-")}
    ban_do = {m: d for m, d in doc.items() if m.startswith("BD-")}
    hien_trang = dau_vet.lap(phieu, cay, hang, cac_the, rieng, tep, dau_vet.hien_trang_git(Path(__file__).resolve()
                             .parent.parent), dau_vet.SO_TAY_HIEN_HANH)   # phiên bản Sổ tay HIỆN HÀNH, để bắt Sổ tay đổi
    return {"ho_so": ho_so, "ban_do": ban_do, "hien_trang": hien_trang}


def main() -> int:
    ap = argparse.ArgumentParser(description="Kiểm phiếu phân tích theo nguyên tắc Sổ tay (in JSON)")
    ap.add_argument("phieu")
    ap.add_argument("--hom-nay", help="ngày dùng để nhắc ngay_kiem_tra (mặc định hôm nay)")
    ap.add_argument("--tep", action="append", default=[], metavar="MA=DUONG_DAN",
                    help="phiếu GĐ3: tệp hồ sơ/bản đồ ngoài du-lieu-gd3/ (lặp được), vd HS-GDM01=D:/x/hs.yaml")
    a = ap.parse_args()
    for luong in (sys.stdout, sys.stderr):   # luồng ra có thể là cp1252: in tiếng Việt không được làm hỏng mã thoát
        if luong is not None and hasattr(luong, "reconfigure"):
            try:
                luong.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    try:
        phieu = doc_phieu(Path(a.phieu))
        goc = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
        cay, hang, cac_the = tra_cuu.nap_mac_dinh(goc)
        rieng = hieu_luc_rieng.nap_mac_dinh(goc, cac_the)
        them: dict[str, Any] = {}
        if kiem_phieu_gd3.la_phieu_gd3(phieu):
            them = nap_gd3(phieu, cay, hang, cac_the, rieng, a.tep)
        kq = kiem(phieu, cay, hang, cac_the, date.fromisoformat(a.hom_nay) if a.hom_nay else None, rieng, **them)
    except (LoiPhieu, tra_cuu.LoiTraCuu, hieu_luc_rieng.LoiHieuLucRieng, ValueError, LoiDauVetGd3) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(kq, ensure_ascii=False, indent=2))
    return 0 if kq["hop_le"] else 1


if __name__ == "__main__":
    sys.exit(main())
