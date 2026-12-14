"""scripts/kiem_ho_so.py — máy kiểm hồ sơ dự án, bản đồ điều kiện, bản đồ điều hướng (G3A, 09/12/2026).

Đặc tả: `dac-ta/gd3/dac-ta-g3a.md` mục 2, 3 (K2, K7). Thang giá trị: `luoc_do_gd3.py`. Mã: `ids.kiem_ma_gd3`.
In JSON. Mã thoát: 0 hợp lệ; 1 có lỗi; 2 không đọc được tệp hoặc dữ liệu tra cứu.

Hồ sơ (Sổ tay 3.5–3.7): HS1 cấu trúc và mã; HS2 tài liệu và bậc nguồn; HS3 nguồn của dữ kiện theo trạng thái xác nhận;
HS4 mức độ tin cậy hai chiều; HS5 trạng thái kế thừa từ dữ kiện; HS6 thay thế (mã bất biến).
Bản đồ điều kiện (Sổ tay 5.5, 5.6): BD1 cấu trúc và mã; BD2 căn cứ của điều kiện «Bắt buộc pháp lý» (mã nút có
thật, còn hiệu lực trong khoảng áp dụng); BD3 loại không bắt buộc có cơ sở, không mang `can_cu`; BD4 phụ thuộc;
BD5 duyệt (máy không điền người duyệt).
Bản đồ điều hướng (A3 ý 4, 9): DH1 cấu trúc, mọi văn bản có thật, ghi rõ chỉ để điều hướng.
Vùng dữ liệu (K7): VG1 `vung` khớp thư mục, cấm `that`; VG2 tệp lạ trong `du-lieu-gd3/`; VG3 trùng đoạn với hồ sơ nền
Dự án H (QD-HT-12: chỉ để tham khảo, không chép vào dữ liệu).

    python scripts/kiem_ho_so.py <tệp.yaml> [...]
    python scripts/kiem_ho_so.py --tat-ca [--thu-muc du-lieu-gd3] [--du-an-h <tệp>]
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids
import luoc_do_gd3 as ld

ROOT = Path(__file__).resolve().parent.parent
THU_MUC_DU_LIEU = ROOT / "du-lieu-gd3"
DU_AN_H_MAC_DINH = Path("D:/CLAUDE/phap-ly-du-an-bds/1-tri-thuc/tu-duy-nghe-nghiep/ho-so-nen-du-an-h.md")
DUOI_HOP_LE = {".yaml", ".yml", ".md"}
DO_DAI_DOAN_TRUNG = 12  # số từ liền nhau trùng với hồ sơ nền Dự án H thì báo


class LoiDoc(Exception):
    pass


def doc_tep(tep: Path) -> dict[str, Any]:
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise LoiDoc(f"không đọc được {tep}: {exc}") from None
    if not isinstance(d, dict):
        raise LoiDoc(f"{tep}: phải là một bảng khóa – giá trị")
    return d


def _ds(v: Any) -> list:
    return v if isinstance(v, list) else []


def _ngay(v: Any) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "").strip())
    except ValueError:
        return None


def _trong(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, (list, dict)) and not v)


class _Ghi:
    def __init__(self) -> None:
        self.loi: list[dict[str, str]] = []
        self.canh_bao: list[dict[str, str]] = []

    def L(self, ma: str, vt: str, nd: str) -> None:
        self.loi.append({"ma_kiem": ma, "vi_tri": vt, "noi_dung": nd})

    def C(self, ma: str, vt: str, nd: str) -> None:
        self.canh_bao.append({"ma_kiem": ma, "vi_tri": vt, "noi_dung": nd})

    def ket_qua(self, doi_tuong: str | None, loai: str) -> dict[str, Any]:
        return {"doi_tuong": doi_tuong, "loai": loai, "hop_le": not self.loi, "so_loi": len(self.loi),
                "so_canh_bao": len(self.canh_bao), "loi": self.loi, "canh_bao": self.canh_bao}


def _kiem_muc(g: _Ghi, ma_kiem: str, nhom: str, ds: Any, loai_ma: str, ma_cha: str, truong: tuple[str, ...]
              ) -> dict[str, dict]:
    """Kiểm danh sách mục: mỗi mục là bảng, có đủ trường, mã đúng loại, thuộc đúng đối tượng cha, không trùng."""
    theo_ma: dict[str, dict] = {}
    if not isinstance(ds, list):
        g.L(ma_kiem, nhom, "phải là danh sách")
        return theo_ma
    for i, m in enumerate(ds):
        vt = f"{nhom}[{i}]"
        if not isinstance(m, dict):
            g.L(ma_kiem, vt, "mỗi mục phải là một bảng khóa – giá trị")
            continue
        ma = m.get("ma")
        vt = f"{nhom}[{ma or i}]"
        for k in truong:
            if k not in m:
                g.L(ma_kiem, vt, f"thiếu trường {k}")
        try:
            t = ids.kiem_ma_gd3(str(ma or ""), loai_ma)
        except ValueError as exc:
            g.L(ma_kiem, vt, str(exc))
            continue
        if t["ma_cha"] != ma_cha:
            g.L(ma_kiem, vt, f"mã {ma} không thuộc {ma_cha}")
        if ma in theo_ma:
            g.L(ma_kiem, vt, "mã trùng")
        theo_ma[ma] = m
    return theo_ma


def _kiem_thay_the(g: _Ghi, ma_kiem: str, nhom: str, theo_ma: dict[str, dict]) -> set[str]:
    """Mã bất biến: bản ghi mới trỏ `thay_the` về mã cũ cùng loại có thật; trả tập mã đã bị thay."""
    bi_thay: set[str] = set()
    for ma, m in theo_ma.items():
        tt = m.get("thay_the")
        if _trong(tt):
            continue
        if tt == ma or tt not in theo_ma:
            g.L(ma_kiem, f"{nhom}[{ma}]", f"thay_the trỏ mã không có hoặc tự trỏ: {tt!r}")
            continue
        if tt in bi_thay:
            g.L(ma_kiem, f"{nhom}[{ma}]", f"{tt} đã bị một bản ghi khác thay")
        bi_thay.add(tt)
    return bi_thay


# ------------------------------------------------------------------ hồ sơ dự án

TRUONG_HO_SO = ("ma", "vung", "ten", "ngay_cap_nhat", "tai_lieu", "du_kien", "trang_thai")
TRUONG_TAI_LIEU = ("ma", "ten", "loai", "bac_nguon", "tinh_trang_tai_lieu", "so_hieu", "ngay_ban_hanh", "co_quan",
                   "da_kiem_hieu_luc")
TRUONG_DU_KIEN = ("ma", "noi_dung", "gia_tri", "nguon", "ngay_su_kien", "ngay_ghi", "trang_thai_xac_nhan",
                  "muc_tin_cay", "ly_do_tin_cay", "muc_dich")
TRUONG_TRANG_THAI = ("ma", "nhom", "gia_tri", "tu_du_kien", "tai_ngay")


def _chuan(s: Any) -> str:
    return " ".join(unicodedata.normalize("NFC", str(s or "")).lower().split())


def kiem_ho_so(hs: dict[str, Any]) -> dict[str, Any]:
    g = _Ghi()
    for k in TRUONG_HO_SO:
        if k not in hs:
            g.L("HS1", k, "thiếu trường bắt buộc")
    ma_hs = str(hs.get("ma") or "")
    if not ids.la_ma_gd3(ma_hs, "ho_so"):
        g.L("HS1", "ma", f"mã hồ sơ sai dạng: {ma_hs!r}")
    if hs.get("vung") not in ld.VUNG:
        g.L("HS1", "vung", f"vùng ngoài danh sách {ld.VUNG}")
    if "ngay_cap_nhat" in hs and _ngay(hs.get("ngay_cap_nhat")) is None:
        g.L("HS1", "ngay_cap_nhat", "ngày không hợp lệ (YYYY-MM-DD)")

    # HS2 tài liệu
    tl = _kiem_muc(g, "HS1", "tai_lieu", hs.get("tai_lieu"), "tai_lieu", ma_hs, TRUONG_TAI_LIEU)
    for ma, m in tl.items():
        vt = f"tai_lieu[{ma}]"
        loai = m.get("loai")
        if loai not in ld.LOAI_TAI_LIEU:
            g.L("HS2", vt, f"loại tài liệu ngoài danh sách: {loai!r}")
        bac = m.get("bac_nguon")
        if not isinstance(bac, int) or not 1 <= bac <= 7:
            g.L("HS2", vt, f"bậc nguồn phải là số 1–7 (Sổ tay 3.3): {bac!r}")
        elif loai in ld.LOAI_TAI_LIEU:
            tu, den = ld.LOAI_TAI_LIEU[loai]
            if not tu <= bac <= den:
                g.L("HS2", vt, f"loại {loai} chỉ nhận bậc {tu}–{den}, khai {bac}")
        if m.get("tinh_trang_tai_lieu") not in ld.TINH_TRANG_TAI_LIEU:
            g.L("HS2", vt, f"tình trạng tài liệu ngoài danh sách {ld.TINH_TRANG_TAI_LIEU}")
        if not isinstance(m.get("da_kiem_hieu_luc"), bool):
            g.L("HS2", vt, "da_kiem_hieu_luc phải là true/false")

    def bac_cua(ma_tl: str) -> int | None:
        b = tl.get(ma_tl, {}).get("bac_nguon")
        return b if isinstance(b, int) else None

    # HS3 nguồn dữ kiện, HS4 tin cậy
    dk = _kiem_muc(g, "HS1", "du_kien", hs.get("du_kien"), "du_kien", ma_hs, TRUONG_DU_KIEN)
    dk_bi_thay = _kiem_thay_the(g, "HS6", "du_kien", dk)
    for ma, m in dk.items():
        vt = f"du_kien[{ma}]"
        tt = m.get("trang_thai_xac_nhan")
        if tt not in ld.TRANG_THAI_XAC_NHAN:
            g.L("HS1", vt, f"trạng thái xác nhận ngoài thang Sổ tay 3.6: {tt!r}")
        tc = m.get("muc_tin_cay")
        if tc not in ld.MUC_TIN_CAY:
            g.L("HS1", vt, f"mức độ tin cậy ngoài thang Sổ tay 3.6: {tc!r}")
        if _trong(m.get("ly_do_tin_cay")):
            g.L("HS4", vt, "mức độ tin cậy phải ghi kèm lý do (Sổ tay 3.6)")
        for k in ("ngay_su_kien", "ngay_ghi"):
            if not _trong(m.get(k)) and _ngay(m.get(k)) is None:
                g.L("HS1", vt, f"{k} không hợp lệ (YYYY-MM-DD)")
        if _trong(m.get("ngay_ghi")):
            g.L("HS1", vt, "thiếu ngày ghi dữ kiện")
        nguon = m.get("nguon")
        if not isinstance(nguon, list):
            g.L("HS1", vt, "nguon phải là danh sách (được rỗng khi «Thiếu dữ liệu»)")
            nguon = []
        tl_nguon, chinh, vi_tri = [], [], []
        for j, n in enumerate(nguon):
            if not isinstance(n, dict) or _trong(n.get("tai_lieu")):
                g.L("HS3", f"{vt}.nguon[{j}]", "mỗi nguồn phải có tai_lieu (mã tài liệu của hồ sơ)")
                continue
            if n["tai_lieu"] not in tl:
                g.L("HS3", f"{vt}.nguon[{j}]", f"tài liệu không có trong hồ sơ: {n['tai_lieu']}")
                continue
            if _trong(n.get("vi_tri")):
                g.L("HS3", f"{vt}.nguon[{j}]", "thiếu vị trí trong tài liệu (trang, điều, mục)")
            tl_nguon.append(n["tai_lieu"])
            vi_tri.append((n["tai_lieu"], str(n.get("vi_tri") or ""), _chuan(n.get("gia_tri_theo_nguon"))))
            if n.get("la_nguon_chinh") is True:
                chinh.append(n["tai_lieu"])
        if len(chinh) > 1:
            g.L("HS3", vt, "chỉ một nguồn chính (Sổ tay 3.7)")
        loi_noi = m.get("nguon_loi_noi")
        co_loi_noi = isinstance(loi_noi, dict) and not _trong(loi_noi.get("nguoi")) and _ngay(loi_noi.get("ngay"))
        if tt in ("Đã xác nhận", "Cần kiểm tra nguồn"):
            if not tl_nguon:
                g.L("HS3", vt, f"«{tt}» phải có ít nhất một tài liệu nguồn")
            if tt == "Đã xác nhận":
                if not chinh:
                    g.L("HS3", vt, "«Đã xác nhận» phải chỉ rõ nguồn chính (la_nguon_chinh, Sổ tay 3.7)")
                for t in tl_nguon:
                    if tl[t].get("tinh_trang_tai_lieu") != "Có trong hồ sơ":
                        g.L("HS3", vt, f"«Đã xác nhận» dẫn tài liệu không có trong hồ sơ: {t}")
                for t in chinh:
                    if (bac_cua(t) or 0) >= 6:
                        g.L("HS3", vt, f"nguồn chính {t} bậc {bac_cua(t)} không đủ để xác nhận (Sổ tay 3.3, 3.7)")
                if co_loi_noi:
                    g.L("HS3", vt, "lời nói không làm dữ kiện «Đã xác nhận» (Sổ tay 3.6)")
        elif tt == "Có mâu thuẫn":
            khac = {(t, v, gt) for t, v, gt in vi_tri}
            if len(khac) < 2 or len({gt for _t, _v, gt in khac}) < 2:
                g.L("HS3", vt, "«Có mâu thuẫn» phải dẫn ≥ 2 nguồn (hoặc 2 vị trí) có gia_tri_theo_nguon khác nhau")
        elif tt == "Thiếu dữ liệu":
            if _trong(m.get("ly_do_thieu")):
                g.L("HS3", vt, "«Thiếu dữ liệu» phải ghi ly_do_thieu (đã tìm ở đâu, chưa thấy)")
        elif tt == "Chưa xác nhận":
            if not tl_nguon and not co_loi_noi:
                g.L("HS3", vt, "«Chưa xác nhận» phải có tài liệu nguồn hoặc nguon_loi_noi (người, ngày)")
        # HS4 tin cậy hai chiều (Sổ tay 3.6)
        b_chinh = [bac_cua(t) for t in (chinh or tl_nguon) if bac_cua(t)]
        b = min(b_chinh) if b_chinh else None
        phai_thap = (b is None or b >= 6 or tt in ("Có mâu thuẫn", "Thiếu dữ liệu"))
        if tc in ld.MUC_TIN_CAY:
            if phai_thap and tc != "Thấp":
                g.L("HS4", vt, "nguồn bậc 6–7, không rõ nguồn, «Có mâu thuẫn» hoặc «Thiếu dữ liệu» chỉ được «Thấp»")
            elif tc == "Cao":
                t0 = tl.get((chinh or tl_nguon or [""])[0], {})
                thieu = [k for k in ("so_hieu", "ngay_ban_hanh", "co_quan") if _trong(t0.get(k))]
                if b > 3:
                    g.L("HS4", vt, "«Cao» chỉ khi nguồn chính bậc 1–3")
                if thieu:
                    g.L("HS4", vt, f"«Cao» cần tài liệu xác định được số hiệu, ngày, cơ quan (thiếu {thieu})")
                if t0.get("da_kiem_hieu_luc") is not True:
                    g.L("HS4", vt, "«Cao» cần đã kiểm tra hiệu lực tài liệu")
        # dữ kiện đối chọi: cùng nội dung, giá trị khác, đều còn hiệu lực → không được «Đã xác nhận»
    con = {ma: m for ma, m in dk.items() if ma not in dk_bi_thay}
    theo_nd: dict[str, list[str]] = {}
    for ma, m in con.items():
        theo_nd.setdefault(_chuan(m.get("noi_dung")), []).append(ma)
    for nd, cac in theo_nd.items():
        gt = {_chuan(con[c].get("gia_tri")) for c in cac}
        if len(cac) > 1 and len(gt) > 1:
            for c in cac:
                if con[c].get("trang_thai_xac_nhan") == "Đã xác nhận":
                    g.L("HS3", f"du_kien[{c}]", f"dữ kiện đối chọi chưa xử lý ({', '.join(cac)}): không được «Đã xác "
                        "nhận» — ghi «Có mâu thuẫn» hoặc dùng thay_the")

    # HS5 trạng thái
    tthai = _kiem_muc(g, "HS1", "trang_thai", hs.get("trang_thai"), "trang_thai", ma_hs, TRUONG_TRANG_THAI)
    _kiem_thay_the(g, "HS6", "trang_thai", tthai)
    for ma, m in tthai.items():
        vt = f"trang_thai[{ma}]"
        if m.get("nhom") not in ld.NHOM_TRANG_THAI:
            g.L("HS1", vt, f"nhóm ngoài 13 nhóm Sổ tay 5.4: {m.get('nhom')!r}")
        gtri = m.get("gia_tri")
        if gtri not in ld.GIA_TRI_TRANG_THAI:
            g.L("HS1", vt, f"giá trị trạng thái ngoài danh sách: {gtri!r}")
        if _ngay(m.get("tai_ngay")) is None:
            g.L("HS1", vt, "tai_ngay không hợp lệ")
        nguon_dk = _ds(m.get("tu_du_kien"))
        if not nguon_dk:
            g.L("HS5", vt, "trạng thái phải dẫn dữ kiện hình thành nó (Sổ tay 3.5, 3.8)")
        tt_dk = []
        for d in nguon_dk:
            if d not in dk:
                g.L("HS5", vt, f"dữ kiện không có: {d!r}")
            elif d in dk_bi_thay:
                g.L("HS5", vt, f"dẫn dữ kiện đã bị thay: {d}")
            else:
                tt_dk.append(dk[d].get("trang_thai_xac_nhan"))
        if gtri in ld.GIA_TRI_TRANG_THAI_KHANG_DINH and any(t != "Đã xác nhận" for t in tt_dk):
            g.L("HS5", vt, f"«{gtri}» chỉ khi mọi dữ kiện dẫn là «Đã xác nhận»; dữ kiện có: {sorted(set(tt_dk))}")
        if "Có mâu thuẫn" in tt_dk and gtri != "Có mâu thuẫn":
            g.L("HS5", vt, "dữ kiện dẫn «Có mâu thuẫn» thì trạng thái phải là «Có mâu thuẫn»")
    return g.ket_qua(ma_hs or None, "ho_so")


# ------------------------------------------------------------------ bản đồ điều kiện

TRUONG_BAN_DO = ("ma", "vung", "lat_cat", "phien_ban", "ngay_lap", "trang_thai_duyet", "nguoi_duyet", "ngay_duyet",
                 "dieu_kien")
TRUONG_DIEU_KIEN = ("ma", "noi_dung", "loai", "muc_tieu", "thu_tuc", "pham_vi_ap_dung", "bang_chung_can_co",
                    "phu_thuoc", "trang_thai_dieu_kien")
NUT_LOI = ("CHƯA ĐỦ CƠ SỞ", "văn bản chưa hiệu lực", "văn bản hết hiệu lực", "điều khoản chưa hiệu lực",
           "điều khoản hết hiệu lực", "đã bãi bỏ")


def la_ten_may(s: Any) -> bool:
    t = _chuan(s)
    return bool(t) and any(re.search(rf"(^|[^a-zà-ỹđ]){re.escape(x)}([^a-zà-ỹđ]|$)", t) for x in ld.TEN_MAY)


def ngay_kiem_can_cu(dk: dict[str, Any], ngay_lap: date | None) -> list[date]:
    """Ngày kiểm hiệu lực của căn cứ: đầu và cuối khoảng áp dụng; không có khoảng thì ngày lập bản đồ."""
    tu, den = _ngay(dk.get("ap_dung_tu")), _ngay(dk.get("ap_dung_den"))
    ra = [tu or ngay_lap] if (tu or ngay_lap) else []
    if den:
        ra.append(den - timedelta(days=1))
    return [d for d in ra if d]


def kiem_ban_do(bd: dict[str, Any], tra_nut=None) -> dict[str, Any]:
    """tra_nut(ma_nut, ngay) -> dict có `co_nut` và `tinh_trang_nut` (tra_cuu.tai_ngay); None = bỏ BD2 phần kho."""
    g = _Ghi()
    for k in TRUONG_BAN_DO:
        if k not in bd:
            g.L("BD1", k, "thiếu trường bắt buộc")
    ma_bd = str(bd.get("ma") or "")
    if not ids.la_ma_gd3(ma_bd, "ban_do"):
        g.L("BD1", "ma", f"mã bản đồ sai dạng: {ma_bd!r}")
    if bd.get("vung") not in ld.VUNG:
        g.L("BD1", "vung", f"vùng ngoài danh sách {ld.VUNG}")
    ngay_lap = _ngay(bd.get("ngay_lap"))
    if ngay_lap is None:
        g.L("BD1", "ngay_lap", "ngày không hợp lệ")
    if bd.get("trang_thai_duyet") not in ld.TRANG_THAI_DUYET:
        g.L("BD5", "trang_thai_duyet", f"ngoài {ld.TRANG_THAI_DUYET}")
    if bd.get("trang_thai_duyet") == "da_duyet":
        if _trong(bd.get("nguoi_duyet")) or _ngay(bd.get("ngay_duyet")) is None:
            g.L("BD5", "nguoi_duyet", "«da_duyet» phải có người duyệt và ngày duyệt")
    if la_ten_may(bd.get("nguoi_duyet")):
        g.L("BD5", "nguoi_duyet", "người duyệt không được là máy (nguyên tắc 1)")
    if bd.get("trang_thai_duyet") == "nhap" and not _trong(bd.get("nguoi_duyet")):
        g.L("BD5", "nguoi_duyet", "bản đồ nháp không được có người duyệt")

    dks = _kiem_muc(g, "BD1", "dieu_kien", bd.get("dieu_kien"), "dieu_kien", ma_bd, TRUONG_DIEU_KIEN)
    _kiem_thay_the(g, "BD1", "dieu_kien", dks)
    for ma, m in dks.items():
        vt = f"dieu_kien[{ma}]"
        loai = m.get("loai")
        if loai not in ld.LOAI_DIEU_KIEN:
            g.L("BD1", vt, f"loại ngoài 4 loại Sổ tay 5.5: {loai!r}")
        if m.get("trang_thai_dieu_kien") not in ld.TRANG_THAI_DIEU_KIEN:
            g.L("BD1", vt, f"trang_thai_dieu_kien ngoài {ld.TRANG_THAI_DIEU_KIEN}")
        for k in ("ap_dung_tu", "ap_dung_den"):
            if not _trong(m.get(k)) and _ngay(m.get(k)) is None:
                g.L("BD1", vt, f"{k} không hợp lệ")
        tu, den = _ngay(m.get("ap_dung_tu")), _ngay(m.get("ap_dung_den"))
        if tu and den and den <= tu:
            g.L("BD1", vt, "ap_dung_den phải sau ap_dung_tu")
        for j, b in enumerate(_ds(m.get("bang_chung_can_co"))):
            if not isinstance(b, dict) or _trong(b.get("mo_ta")) or b.get("loai_tai_lieu") not in ld.LOAI_TAI_LIEU \
                    or b.get("nhom_trang_thai") not in ld.NHOM_TRANG_THAI:
                g.L("BD1", f"{vt}.bang_chung_can_co[{j}]", "cần mo_ta, loai_tai_lieu, nhom_trang_thai đúng danh sách")
        if not _ds(m.get("bang_chung_can_co")):
            g.L("BD1", vt, "phải nêu bằng chứng cần có (Sổ tay QT-04)")
        can_cu = m.get("can_cu")
        if loai == "Bắt buộc pháp lý":
            if not _ds(can_cu):
                g.L("BD2", vt, "điều kiện «Bắt buộc pháp lý» phải dẫn căn cứ mã nút")
            for nut in _ds(can_cu):
                if not isinstance(nut, str) or "::" not in nut:
                    g.L("BD2", vt, f"căn cứ không phải mã nút: {nut!r}")
                    continue
                if tra_nut is None:
                    continue
                for ngay in ngay_kiem_can_cu(m, ngay_lap):
                    r = tra_nut(nut, ngay)
                    if not r or not r.get("co_nut", True):
                        g.L("BD2", vt, f"mã nút không có thật trong kho ngữ liệu: {nut}")
                        break
                    if r.get("tinh_trang_nut") in NUT_LOI:
                        g.L("BD2", vt, f"{nut} tại {ngay.isoformat()}: {r['tinh_trang_nut']}")
        elif loai in ld.LOAI_DIEU_KIEN:
            if _trong(m.get("co_so")):
                g.L("BD3", vt, f"«{loai}» phải ghi cơ sở (nguồn, lý do) — Sổ tay 5.5")
            if not _trong(can_cu):
                g.L("BD3", vt, f"«{loai}» không mang can_cu (không trình bày như nghĩa vụ pháp lý); dùng tham_chieu")
        for j, p in enumerate(_ds(m.get("phu_thuoc"))):
            if not isinstance(p, dict) or p.get("dieu_kien") not in dks or p.get("dieu_kien") == ma:
                g.L("BD4", f"{vt}.phu_thuoc[{j}]", f"phụ thuộc trỏ điều kiện không có hoặc tự trỏ: {p!r}")
            elif p.get("loai") not in ld.LOAI_PHU_THUOC:
                g.L("BD4", f"{vt}.phu_thuoc[{j}]", f"loại phụ thuộc ngoài 4 quan hệ Sổ tay 5.6: {p.get('loai')!r}")
    # BD4 vòng phụ thuộc (bỏ quan hệ «Song song» — không có thứ tự)
    ke = {ma: [p["dieu_kien"] for p in _ds(m.get("phu_thuoc")) if isinstance(p, dict) and p.get("dieu_kien") in dks
               and p.get("loai") != "Song song"] for ma, m in dks.items()}
    mau: dict[str, int] = {}

    def dfs(u: str, duong: list[str]) -> list[str] | None:
        mau[u] = 1
        for v in ke.get(u, []):
            if mau.get(v) == 1:
                return duong + [u, v]
            if not mau.get(v):
                r = dfs(v, duong + [u])
                if r:
                    return r
        mau[u] = 2
        return None

    for u in ke:
        if not mau.get(u):
            vong = dfs(u, [])
            if vong:
                g.L("BD4", "dieu_kien", "phụ thuộc tạo vòng: " + " → ".join(vong))
                break
    return g.ket_qua(ma_bd or None, "ban_do")


# ------------------------------------------------------------------ bản đồ điều hướng

def kiem_dieu_huong(dh: dict[str, Any], co_van_ban=None) -> dict[str, Any]:
    """co_van_ban(doc_id) -> bool (có thẻ trong thư viện); None = chỉ kiểm dạng mã văn bản."""
    g = _Ghi()
    for k in ("ma", "vung", "lat_cat", "chi_dieu_huong", "buoc"):
        if k not in dh:
            g.L("DH1", k, "thiếu trường bắt buộc")
    ma = str(dh.get("ma") or "")
    if not ids.la_ma_gd3(ma, "dieu_huong"):
        g.L("DH1", "ma", f"mã bản đồ điều hướng sai dạng: {ma!r}")
    if dh.get("chi_dieu_huong") is not True:
        g.L("DH1", "chi_dieu_huong", "phải ghi chi_dieu_huong: true — căn cứ áp dụng chỉ lấy từ bản đồ điều kiện đã duyệt")
    if dh.get("vung") not in ld.VUNG:
        g.L("DH1", "vung", f"vùng ngoài danh sách {ld.VUNG}")
    buoc = _kiem_muc(g, "DH1", "buoc", dh.get("buoc"), "buoc", ma, ("ma", "ten", "chu_de", "van_ban"))
    for mb, b in buoc.items():
        vb = _ds(b.get("van_ban"))
        if not vb:
            g.L("DH1", f"buoc[{mb}]", "bước phải nêu ít nhất một văn bản")
        for d in vb:
            if not ids.la_doc_id_hop_le(str(d)):
                g.L("DH1", f"buoc[{mb}]", f"mã văn bản sai dạng: {d!r}")
            elif co_van_ban is not None and not co_van_ban(d):
                g.L("DH1", f"buoc[{mb}]", f"văn bản không có trong thư viện: {d}")
    return g.ket_qua(ma or None, "dieu_huong")


# ------------------------------------------------------------------ vùng dữ liệu

def _tu(s: str) -> list[str]:
    return re.findall(r"[0-9a-zà-ỹđ]+", unicodedata.normalize("NFC", s).lower())


def doan_trung(chu: str, nguon: str, n: int = DO_DAI_DOAN_TRUNG) -> list[str]:
    """Các đoạn n từ liền nhau của `chu` có trong `nguon`."""
    tn = _tu(nguon)
    bo = {" ".join(tn[i:i + n]) for i in range(len(tn) - n + 1)}
    tc = _tu(chu)
    return sorted({" ".join(tc[i:i + n]) for i in range(len(tc) - n + 1)} & bo)


def kiem_vung(tep: Path, d: dict[str, Any], goc: Path = ROOT) -> list[dict[str, str]]:
    loi = []
    vung = d.get("vung")
    rel = Path(os.path.relpath(Path(tep).resolve(), Path(goc).resolve())).as_posix()
    if vung == "that":
        loi.append({"ma_kiem": "VG1", "vi_tri": rel, "noi_dung": "dữ liệu thật không được nằm trong Project hay kho "
                    "(QD-HT-02, 34)"})
    elif vung not in ld.THU_MUC_VUNG:
        loi.append({"ma_kiem": "VG1", "vi_tri": rel, "noi_dung": f"thiếu hoặc sai trường vung: {vung!r}"})
    elif not rel.startswith(ld.THU_MUC_VUNG[vung] + "/"):
        loi.append({"ma_kiem": "VG1", "vi_tri": rel, "noi_dung": f"vùng {vung} phải nằm trong {ld.THU_MUC_VUNG[vung]}/"})
    return loi


def loai_tep(d: dict[str, Any]) -> str | None:
    ma = str(d.get("ma") or "")
    for loai in ("ho_so", "ban_do", "dieu_huong", "tinh_huong", "phieu"):
        if ids.la_ma_gd3(ma, loai):
            return loai
    if d.get("loai_tep") in ("mau", "ma_tran", "bo_tinh_huong"):
        return d["loai_tep"]
    return None


def kiem_tep(tep: Path, tra_nut=None, co_van_ban=None, goc: Path = ROOT) -> dict[str, Any]:
    d = doc_tep(tep)
    loai = loai_tep(d)
    if loai == "ho_so":
        kq = kiem_ho_so(d)
    elif loai == "ban_do":
        kq = kiem_ban_do(d, tra_nut)
    elif loai == "dieu_huong":
        kq = kiem_dieu_huong(d, co_van_ban)
    else:
        kq = {"doi_tuong": d.get("ma"), "loai": loai, "hop_le": True, "so_loi": 0, "so_canh_bao": 0, "loi": [],
              "canh_bao": []}
        if loai is None:
            kq["loi"].append({"ma_kiem": "VG2", "vi_tri": str(tep), "noi_dung": "không nhận ra loại tệp (mã hoặc "
                              "loai_tep)"})
    vg = kiem_vung(tep, d, goc) if str(Path(tep).resolve()).startswith(str((goc / "du-lieu-gd3").resolve())) else []
    kq["loi"] = kq["loi"] + vg
    kq["tep"] = str(tep)
    kq["so_loi"], kq["hop_le"] = len(kq["loi"]), not kq["loi"]
    return kq


def quet_tat_ca(thu_muc: Path, tra_nut=None, co_van_ban=None, du_an_h: Path | None = None,
                goc: Path = ROOT) -> dict[str, Any]:
    """Quét toàn cây `du-lieu-gd3/`: mọi tệp phải là tệp dữ liệu nhận ra được, đúng vùng; không chép hồ sơ Dự án H."""
    ket_qua, loi_chung, canh_bao = [], [], []
    nguon_h = ""
    if du_an_h is not None:
        if Path(du_an_h).is_file():
            nguon_h = Path(du_an_h).read_text(encoding="utf-8", errors="replace")
        else:
            canh_bao.append({"ma_kiem": "VG3", "vi_tri": str(du_an_h), "noi_dung": "không đọc được hồ sơ nền Dự án H — "
                             "chưa đối chiếu được"})
    for tep in sorted(p for p in Path(thu_muc).rglob("*") if p.is_file()):
        if tep.suffix.lower() not in DUOI_HOP_LE:
            loi_chung.append({"ma_kiem": "VG2", "vi_tri": str(tep), "noi_dung": "tệp lạ trong vùng dữ liệu GĐ3"})
            continue
        if tep.suffix.lower() == ".md":
            if tep.name != "README.md":
                loi_chung.append({"ma_kiem": "VG2", "vi_tri": str(tep), "noi_dung": "chỉ nhận README.md và tệp YAML"})
            continue
        try:
            kq = kiem_tep(tep, tra_nut, co_van_ban, goc)
        except LoiDoc as exc:
            loi_chung.append({"ma_kiem": "VG2", "vi_tri": str(tep), "noi_dung": str(exc)})
            continue
        if nguon_h:
            trung = doan_trung(tep.read_text(encoding="utf-8", errors="replace"), nguon_h)
            if trung:
                kq["loi"].append({"ma_kiem": "VG3", "vi_tri": str(tep), "noi_dung": f"{len(trung)} đoạn ≥ "
                                  f"{DO_DAI_DOAN_TRUNG} từ trùng hồ sơ nền Dự án H, vd «{trung[0]}»"})
                kq["so_loi"], kq["hop_le"] = len(kq["loi"]), False
        ket_qua.append(kq)
    so_loi = len(loi_chung) + sum(k["so_loi"] for k in ket_qua)
    return {"hop_le": so_loi == 0, "so_tep": len(ket_qua), "so_loi": so_loi, "loi_chung": loi_chung,
            "canh_bao": canh_bao, "tep": ket_qua}


# ------------------------------------------------------------------ dòng lệnh

def nap_tra_cuu():
    """(tra_nut, co_van_ban) trên kho ngữ liệu thật (THU_VIEN_VBPL)."""
    import hieu_luc_rieng
    import tra_cuu
    goc = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
    cay, hang, cac_the = tra_cuu.nap_mac_dinh(goc)
    rieng = hieu_luc_rieng.nap_mac_dinh(goc, cac_the)

    def tra_nut(ma: str, ngay: date) -> dict[str, Any]:
        if not cay.co(ma):
            return {"co_nut": False}
        return {"co_nut": True, **tra_cuu.tai_ngay(ma, ngay, cay, hang, cac_the, rieng=rieng)}

    return tra_nut, (lambda d: d in cac_the)


def main(argv: list[str] | None = None) -> int:
    for luong in (sys.stdout, sys.stderr):
        if luong and hasattr(luong, "reconfigure"):
            try:
                luong.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    ap = argparse.ArgumentParser(description="Kiểm hồ sơ dự án, bản đồ điều kiện, bản đồ điều hướng (in JSON)")
    ap.add_argument("tep", nargs="*", type=Path)
    ap.add_argument("--tat-ca", action="store_true", help="quét toàn cây du-lieu-gd3/")
    ap.add_argument("--thu-muc", type=Path, default=THU_MUC_DU_LIEU)
    ap.add_argument("--du-an-h", type=Path, default=DU_AN_H_MAC_DINH)
    ap.add_argument("--khong-tra-kho", action="store_true", help="không nạp kho ngữ liệu (chỉ kiểm dạng)")
    a = ap.parse_args(argv)
    if not a.tep and not a.tat_ca:
        print(json.dumps({"loi": "cần tệp hoặc --tat-ca"}, ensure_ascii=False), file=sys.stderr)
        return 2
    try:
        tra_nut, co_vb = (None, None) if a.khong_tra_kho else nap_tra_cuu()
        if a.tat_ca:
            kq = quet_tat_ca(a.thu_muc, tra_nut, co_vb, a.du_an_h)
        else:
            kq = {"tep": [kiem_tep(t, tra_nut, co_vb) for t in a.tep]}
            kq["so_loi"] = sum(k["so_loi"] for k in kq["tep"])
            kq["hop_le"] = kq["so_loi"] == 0
    except (LoiDoc, OSError, ValueError, ImportError) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:  # lỗi nạp dữ liệu tra cứu (LoiTraCuu…) → mã 2, không im lặng
        print(json.dumps({"loi": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(kq, ensure_ascii=False, indent=1))
    return 0 if kq["hop_le"] else 1


if __name__ == "__main__":
    sys.exit(main())
