"""scripts/kiem_tra_loi.py
Máy kiểm câu trả lời pháp lý trong khung chat theo khuôn Markdown cố định (PA1, việc 4 ngày 18/12/2026).

Dùng lại hằng và hàm kiểm của `kiem_phieu.py` và `tra_cuu.py` (không viết lại logic hiệu lực):
  - K1 Cấu trúc: đủ 9 mục theo đúng thứ tự, «Tại ngày» hợp lệ (dd/mm/yyyy), thang «Mức cơ sở», «Độ tin cậy»
    (kiem_phieu.MUC_CO_SO, MUC_TIN_CAY) và nhãn «Hiệu lực tại ngày» (tra_cuu.TINH_TRANG_NUT) đúng chuẩn.
  - K2 Truy nguyên: mọi mã nút trong bảng Căn cứ có thật trong kho ngữ liệu (tra_cuu + kiem_phieu P2).
  - K3 Hiệu lực: nhãn ghi trong bảng khớp nhãn tra_cuu tính tại «Tại ngày»; nhãn thuộc kiem_phieu.NUT_LOI mà kết
    luận vẫn «Đủ cơ sở» chỉ dựa trên căn cứ đó → lỗi; thuộc NUT_CANH_BAO → cảnh báo kèm nút sửa.
  - K4 Trích dẫn: câu trích (bỏ «», chuẩn hóa khoảng trắng, Unicode NFC) là chuỗi con của nguyên văn nút hoặc nội
    dung sửa đổi đang có hiệu lực tại ngày (như tra_cuu trả trong ban_ghep).
  - K5 Không lấp khoảng trống: «Đủ cơ sở» phải có ≥ 1 căn cứ; «Chưa đủ cơ sở» thì mục «Còn thiếu» không được là
    «Không» (dùng lại kiem_phieu P6).
  - K6 Người quyết định: mục có mặt và để trống (rỗng hoặc đúng chữ «(để trống — người điền)»). Máy điền → lỗi.
  - K22 Độ tươi thẻ: nhắc thẻ văn bản quá 30 ngày chưa kiểm hiệu lực → cảnh báo (dùng lại kiem_phieu / tra_cuu).

Dùng:
  python scripts/kiem_tra_loi.py cau_tra_loi.md [--tai-ngay 2026-12-18] [--hom-nay 2026-12-18]
  type cau_tra_loi.md | python scripts/kiem_tra_loi.py [--tai-ngay 2026-12-18]
Mã thoát: 0 đạt, 1 có lỗi, 2 không đọc được khuôn hoặc lỗi dữ liệu/tham số.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hieu_luc_rieng
import kiem_phieu
import tra_cuu

MUC_CO_SO = kiem_phieu.MUC_CO_SO
MUC_TIN_CAY = kiem_phieu.MUC_TIN_CAY
NUT_LOI = kiem_phieu.NUT_LOI
NUT_CANH_BAO = kiem_phieu.NUT_CANH_BAO
TINH_TRANG_NUT = tra_cuu.TINH_TRANG_NUT

TIEU_DE = "### Trả lời pháp lý"
MUC_CHINH = (
    "tieu_de",
    "tai_ngay",
    "cau_hoi",
    "ket_luan",
    "muc_co_so",
    "do_tin_cay",
    "can_cu",
    "con_thieu",
    "nguoi_quyet_dinh",
)
NHAN_MUC = {
    "tieu_de": "### Trả lời pháp lý",
    "tai_ngay": "**Tại ngày:**",
    "cau_hoi": "**Câu hỏi:**",
    "ket_luan": "**Kết luận:**",
    "muc_co_so": "**Mức cơ sở:**",
    "do_tin_cay": "**Độ tin cậy:**",
    "can_cu": "#### Căn cứ",
    "con_thieu": "#### Còn thiếu",
    "nguoi_quyet_dinh": "#### Người quyết định",
}
MUC_MOT_DONG = ("tai_ngay", "cau_hoi", "muc_co_so", "do_tin_cay")
COT_CAN_CU = ("#", "Mã nút", "Văn bản, Điều, khoản", "Hiệu lực tại ngày", "Trích nguyên văn")
NGUOI_QUYET_DINH_TRONG = "(để trống — người điền)"

_RE_NGAY_VN = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_RE_NGAY_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_PHAN_CACH_O = re.compile(r"^:?-{3,}:?$")
_RE_GACH_DAU = re.compile(r"^\s*[-*]\s+")


class LoiKhuon(Exception):
    """Đầu vào rỗng hoặc không nhận ra là khuôn trả lời pháp lý (mã thoát 2)."""


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def chuan_nguon(chu: str) -> str:
    """Chuẩn hóa nguyên văn để đối chiếu K4: Unicode NFC và gộp mọi khoảng trắng thành một dấu cách."""
    return " ".join(_nfc(chu).split())


def chuan_trich(chu: str) -> str:
    """Chuẩn hóa câu trích từ ô bảng Căn cứ: Unicode NFC, bỏ một cặp «» bao ngoài, gộp khoảng trắng."""
    s = _nfc(chu).strip()
    if len(s) >= 2 and s.startswith("«") and s.endswith("»"):
        s = s[1:-1]
    return " ".join(s.split())


def _la_khong(muc: str) -> bool:
    s = _nfc(muc).strip()
    if len(s) >= 2 and s.startswith("«") and s.endswith("»"):
        s = s[1:-1].strip()
    s = s.rstrip(".").strip().lower()
    return s == "không"


def _doc_ngay_vn(s: str) -> date | None:
    m = _RE_NGAY_VN.fullmatch(_nfc(s).strip())
    if not m:
        return None
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _doc_ngay_iso(v: date | str | None) -> date | None:
    if v is None:
        return None
    if isinstance(v, date):
        return v
    s = _nfc(str(v)).strip()
    if not _RE_NGAY_ISO.fullmatch(s):
        raise ValueError(f"ngày không đúng dạng YYYY-MM-DD: {v!r}")
    return date.fromisoformat(s)


def _tach_o_bang(dong: str) -> list[str] | None:
    """Tách một dòng bảng Markdown thành danh sách ô, giữ nguyên dấu | được thoát (\\|)."""
    s = dong.strip()
    if not s.startswith("|"):
        return None
    o: list[str] = []
    buf: list[str] = []
    i = 1
    co_ket = False
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            buf.append("|")
            i += 2
        elif s[i] == "|":
            o.append("".join(buf).strip())
            buf = []
            if i == len(s) - 1:
                co_ket = True
            i += 1
        else:
            buf.append(s[i])
            i += 1
    if not co_ket or "".join(buf).strip():
        return None
    return o


def _nhan_dien_moc(dong: str) -> tuple[str, str] | None:
    s = dong.strip()
    if s == TIEU_DE:
        return "tieu_de", ""
    if s == NHAN_MUC["can_cu"]:
        return "can_cu", ""
    if s == NHAN_MUC["con_thieu"]:
        return "con_thieu", ""
    if s == NHAN_MUC["nguoi_quyet_dinh"]:
        return "nguoi_quyet_dinh", ""
    for ma in ("tai_ngay", "cau_hoi", "ket_luan", "muc_co_so", "do_tin_cay"):
        tien_to = NHAN_MUC[ma]
        if s.startswith(tien_to):
            return ma, s[len(tien_to):].strip()
    return None


def _bo_nhay_ma(s: str) -> str:
    t = s.strip()
    if len(t) >= 2 and t.startswith("`") and t.endswith("`"):
        t = t[1:-1].strip()
    return t


def _doc_bang_can_cu(cac_dong: list[tuple[int, str]]) -> dict[str, Any]:
    khong_rong = [(so, d) for so, d in cac_dong if d.strip()]
    loi: list[tuple[str, str]] = []
    hang: list[dict[str, Any]] = []
    if not khong_rong:
        loi.append(("can_cu", "thiếu bảng căn cứ 5 cột theo khuôn"))
        return {"hop_le_khung": False, "hang": hang, "loi": loi}

    so_td, dong_td = khong_rong[0]
    cot_td = _tach_o_bang(dong_td)
    if cot_td != list(COT_CAN_CU):
        loi.append((f"can_cu:dòng {so_td}", f"dòng tiêu đề bảng phải đúng 5 cột {list(COT_CAN_CU)}, nhận được {cot_td!r}"))
        return {"hop_le_khung": False, "hang": hang, "loi": loi}

    if len(khong_rong) < 2:
        loi.append(("can_cu", "thiếu dòng phân cách |---|---|---|---|---| của bảng căn cứ"))
        return {"hop_le_khung": False, "hang": hang, "loi": loi}

    so_pc, dong_pc = khong_rong[1]
    cot_pc = _tach_o_bang(dong_pc)
    if cot_pc is None or len(cot_pc) != len(COT_CAN_CU) or not all(_RE_PHAN_CACH_O.fullmatch(x) for x in cot_pc):
        loi.append((f"can_cu:dòng {so_pc}", "dòng phân cách bảng căn cứ không hợp lệ (cần |---|---|---|---|---|)"))
        return {"hop_le_khung": False, "hang": hang, "loi": loi}

    for chi_so, (so, dong) in enumerate(khong_rong[2:], start=1):
        o = _tach_o_bang(dong)
        if o is None or len(o) != len(COT_CAN_CU):
            loi.append((f"can_cu:dòng {so}", f"dòng bảng căn cứ không đủ {len(COT_CAN_CU)} cột: {dong.strip()!r}"))
            continue
        hang.append({
            "thu_tu": chi_so,
            "dong": so,
            "stt": o[0],
            "ma_nut": _bo_nhay_ma(o[1]),
            "ten_ngan": o[2],
            "hieu_luc": o[3],
            "trich": o[4],
        })
    return {"hop_le_khung": not loi, "hang": hang, "loi": loi}


def doc_khuon(van_ban: str) -> dict[str, Any]:
    """Đọc chuỗi Markdown câu trả lời theo khuôn cố định. Không nhận ra khuôn nào → LoiKhuon (mã 2)."""
    if not isinstance(van_ban, str) or not van_ban.strip():
        raise LoiKhuon("câu trả lời rỗng, không đọc được khuôn")
    sach = _nfc(van_ban).replace("\r\n", "\n").replace("\r", "\n")
    dong_goc = sach.split("\n")

    vi_tri: list[tuple[str, int, str]] = []
    for idx, dong in enumerate(dong_goc, start=1):
        m = _nhan_dien_moc(dong)
        if m is not None:
            vi_tri.append((m[0], idx, m[1]))

    if not vi_tri:
        raise LoiKhuon("không đọc được khuôn trả lời pháp lý (không thấy «### Trả lời pháp lý» hay mục nào của khuôn)")

    dau_tien: dict[str, tuple[int, str]] = {}
    lap: list[tuple[str, int]] = []
    khoi_dong: dict[str, list[tuple[int, str]]] = {}

    for i, (ma, so, gia_tri) in enumerate(vi_tri):
        ket = vi_tri[i + 1][1] - 1 if i + 1 < len(vi_tri) else len(dong_goc)
        than = [(n, dong_goc[n - 1]) for n in range(so + 1, ket + 1)]
        if ma in dau_tien:
            lap.append((ma, so))
        else:
            dau_tien[ma] = (so, gia_tri)
            khoi_dong[ma] = than

    truoc_moc = [(n, dong_goc[n - 1].strip()) for n in range(1, vi_tri[0][1]) if dong_goc[n - 1].strip()]

    # Ghép nội dung từng trường/mục
    ket_luan = dau_tien["ket_luan"][1] if "ket_luan" in dau_tien else ""
    if "ket_luan" in khoi_dong:
        them = [d.strip() for _, d in khoi_dong["ket_luan"] if d.strip()]
        if them:
            ket_luan = (ket_luan + "\n" + "\n".join(them)).strip() if ket_luan else "\n".join(them)

    dong_thua: dict[str, list[int]] = {}
    for ma in MUC_MOT_DONG:
        if ma in khoi_dong:
            thua = [n for n, d in khoi_dong[ma] if d.strip()]
            if thua:
                dong_thua[ma] = thua

    bang = _doc_bang_can_cu(khoi_dong.get("can_cu", [])) if "can_cu" in dau_tien else {
        "hop_le_khung": False, "hang": [], "loi": []}

    con_thieu_tho = [d.strip() for _, d in khoi_dong.get("con_thieu", []) if d.strip()]
    con_thieu_muc: list[str] = []
    for d in con_thieu_tho:
        nd = _RE_GACH_DAU.sub("", d).strip()
        if nd and not _la_khong(nd):
            con_thieu_muc.append(nd)

    nqd_dong = [d.strip() for _, d in khoi_dong.get("nguoi_quyet_dinh", []) if d.strip()]

    return {
        "vi_tri": vi_tri,
        "dau_tien": dau_tien,
        "lap": lap,
        "truoc_moc": truoc_moc,
        "dong_thua": dong_thua,
        "tai_ngay_chu": dau_tien["tai_ngay"][1] if "tai_ngay" in dau_tien else "",
        "cau_hoi": dau_tien["cau_hoi"][1] if "cau_hoi" in dau_tien else "",
        "ket_luan": ket_luan,
        "muc_co_so": dau_tien["muc_co_so"][1] if "muc_co_so" in dau_tien else "",
        "do_tin_cay": dau_tien["do_tin_cay"][1] if "do_tin_cay" in dau_tien else "",
        "bang": bang,
        "con_thieu_tho": con_thieu_tho,
        "con_thieu_muc": con_thieu_muc,
        "nguoi_quyet_dinh_dong": nqd_dong,
    }


def tao_tom_tat(kq: dict[str, Any]) -> str:
    """Tóm tắt tiếng Việt một khối dễ đọc cho cả người dùng và mô hình AI."""
    ngay = kq.get("tai_ngay") or "chưa rõ"
    so_cc = len(kq.get("can_cu") or [])
    if kq["hop_le"]:
        dau = f"ĐẠT — 0 lỗi, {kq['so_canh_bao']} cảnh báo (tại ngày {ngay}, {so_cc} căn cứ)."
    else:
        dau = f"KHÔNG ĐẠT — {kq['so_loi']} lỗi, {kq['so_canh_bao']} cảnh báo (tại ngày {ngay}, {so_cc} căn cứ)."
    dong = [dau]
    for x in kq.get("loi") or []:
        dong.append(f"  - LỖI [{x['ma_kiem']}] {x['vi_tri']}: {x['noi_dung']}")
    for x in kq.get("canh_bao") or []:
        dong.append(f"  - CẢNH BÁO [{x['ma_kiem']}] {x['vi_tri']}: {x['noi_dung']}")
    return "\n".join(dong)


def kiem(
    cau_tra_loi: str,
    cay: tra_cuu.CayNut,
    hang: list[dict[str, Any]],
    cac_the: dict[str, dict[str, Any]],
    hom_nay: date | None = None,
    rieng: dict[str, dict[str, Any]] | None = None,
    tai_ngay: date | str | None = None,
) -> dict[str, Any]:
    """Kiểm một câu trả lời pháp lý theo khuôn cố định (K1–K6 + nhắc thẻ quá 30 ngày)."""
    ngay_ghi_de = _doc_ngay_iso(tai_ngay)
    k = doc_khuon(cau_tra_loi)

    loi: list[dict[str, str]] = []
    canh_bao: list[dict[str, str]] = []

    def L(ma: str, vi_tri: str, nd: str) -> None:
        loi.append({"ma_kiem": ma, "vi_tri": vi_tri, "noi_dung": nd})

    def C(ma: str, vi_tri: str, nd: str) -> None:
        canh_bao.append({"ma_kiem": ma, "vi_tri": vi_tri, "noi_dung": nd})

    # ------------------------------------------------------------------ K1 Cấu trúc
    dau_tien = k["dau_tien"]
    for ma in MUC_CHINH:
        if ma not in dau_tien:
            L("K1", ma, f"thiếu mục bắt buộc «{NHAN_MUC[ma]}»")
    for ma, so in k["lap"]:
        L("K1", f"{ma}:dòng {so}", f"mục «{NHAN_MUC[ma]}» bị lặp")

    # Thứ tự các mục có mặt phải đúng thứ tự cố định trong MUC_CHINH
    thu_tu_goc = {ma: idx for idx, ma in enumerate(MUC_CHINH)}
    co_mat = sorted(((dau_tien[ma][0], thu_tu_goc[ma], ma) for ma in dau_tien), key=lambda x: x[0])
    max_hang = -1
    for so, rank, ma in co_mat:
        if rank < max_hang:
            L("K1", f"{ma}:dòng {so}", f"mục «{NHAN_MUC[ma]}» sai thứ tự khuôn cố định")
        else:
            max_hang = rank

    for ma, dong_so in k["dong_thua"].items():
        L("K1", f"{ma}:dòng {dong_so[0]}", f"mục «{NHAN_MUC[ma]}» chỉ được viết một dòng")

    ngay_khuon = _doc_ngay_vn(k["tai_ngay_chu"]) if "tai_ngay" in dau_tien else None
    if "tai_ngay" in dau_tien and ngay_khuon is None:
        L("K1", "tai_ngay", f"«Tại ngày» không hợp lệ (cần dd/mm/yyyy có thật): {k['tai_ngay_chu']!r}")
    if "cau_hoi" in dau_tien and not k["cau_hoi"]:
        L("K1", "cau_hoi", "thiếu nội dung «Câu hỏi»")
    if "ket_luan" in dau_tien and not k["ket_luan"]:
        L("K1", "ket_luan", "thiếu nội dung «Kết luận»")
    if "muc_co_so" in dau_tien and k["muc_co_so"] not in MUC_CO_SO:
        L("K1", "muc_co_so", f"«Mức cơ sở» ngoài thang {MUC_CO_SO}: {k['muc_co_so']!r}")
    if "do_tin_cay" in dau_tien and k["do_tin_cay"] not in MUC_TIN_CAY:
        L("K1", "do_tin_cay", f"«Độ tin cậy» ngoài thang {MUC_TIN_CAY}: {k['do_tin_cay']!r}")

    for vt, nd in k["bang"]["loi"]:
        L("K1", vt, nd)
    for h in k["bang"]["hang"]:
        vt = f"can_cu[{h['thu_tu']}]"
        if not h["stt"]:
            L("K1", vt, "thiếu số thứ tự ở cột «#»")
        if not h["ten_ngan"]:
            L("K1", vt, "thiếu tên văn bản, Điều, khoản ở cột «Văn bản, Điều, khoản»")
        if h["hieu_luc"] not in TINH_TRANG_NUT:
            L("K1", vt, f"nhãn «Hiệu lực tại ngày» ngoài thang tra_cuu.TINH_TRANG_NUT: {h['hieu_luc']!r}")

    if "con_thieu" in dau_tien and not k["con_thieu_tho"]:
        L("K1", "con_thieu", "mục «Còn thiếu» đang để trống (ghi các điểm thiếu hoặc «- Không»)")

    # ------------------------------------------------------------------ K2, K3, K4, K5, K22
    ngay_ap = ngay_ghi_de or ngay_khuon
    cac_hang = k["bang"]["hang"]

    tra_theo_ma: dict[str, dict[str, Any]] = {}
    ma_loi_cu_phap: set[str] = set()
    ma_cho_kiem_phieu: list[str] = []

    if cac_hang:
        if ngay_ap is not None:
            ds_ma = list(dict.fromkeys(h["ma_nut"] for h in cac_hang if h["ma_nut"]))
            for r in tra_cuu.tra_nhieu(ds_ma, ngay_ap, cay, hang, cac_the, hom_nay, True, rieng):
                tra_theo_ma[r["nut"]] = r
                if "loi" in r:
                    ma_loi_cu_phap.add(r["nut"])
                else:
                    ma_cho_kiem_phieu.append(r["nut"])
        else:
            for h in cac_hang:
                ma = h["ma_nut"]
                if not ma:
                    continue
                if "::" not in ma:
                    ma_loi_cu_phap.add(ma)
                elif not cay.co(ma):
                    tra_theo_ma[ma] = {"nut": ma, "co_nut": False, "tinh_trang_nut": tra_cuu.CHUA_DU}
                else:
                    tra_theo_ma[ma] = {"nut": ma, "co_nut": True}

    # Gọi lại kiem_phieu.kiem cho K2 (P2), K3 (P3 cảnh báo / NUT_LOI), K5 (P6), K22 (nhắc 30 ngày)
    phieu_ao = {
        "ma": "CHAT-01",
        "ngay_hoi": ngay_ap.isoformat() if ngay_ap else "",
        "cau_hoi": k["cau_hoi"] or "(trống)",
        "du_kien": [],
        "gia_dinh": [],
        "suy_luan": [],
        "ket_luan": [{
            "ma": "KL-01",
            "noi_dung": k["ket_luan"] or "(trống)",
            "can_cu": ma_cho_kiem_phieu if cac_hang else [],
            "muc_co_so": k["muc_co_so"] if k["muc_co_so"] in MUC_CO_SO else "",
            "muc_tin_cay": k["do_tin_cay"] if k["do_tin_cay"] in MUC_TIN_CAY else "",
        }],
        "du_lieu_con_thieu": list(k["con_thieu_muc"]),
        "nguoi_quyet_dinh": "",
    }
    kq_phieu = kiem_phieu.kiem(phieu_ao, cay, hang, cac_the, hom_nay, rieng=rieng)

    # K2: truy nguyên từng dòng bảng Căn cứ
    p2_khong_co_that = {
        x["noi_dung"].split("mã nút không có thật: ", 1)[1]
        for x in kq_phieu["loi"]
        if x["ma_kiem"] == "P2" and "mã nút không có thật: " in x["noi_dung"]
    }
    for h in cac_hang:
        vt = f"can_cu[{h['thu_tu']}]"
        ma = h["ma_nut"]
        if not ma:
            L("K2", vt, "thiếu mã nút ở cột «Mã nút»")
            continue
        r = tra_theo_ma.get(ma)
        if ma in ma_loi_cu_phap:
            ly_do = r["loi"] if r and "loi" in r else f"căn cứ không phải mã nút: {ma!r}"
            L("K2", vt, f"{ma}: {ly_do}")
        elif ma in p2_khong_co_that or (r is not None and not r.get("co_nut", False)):
            ly_do = r.get("ly_do", "") if r else ""
            duoi = f" ({ly_do})" if ly_do else ""
            L("K2", vt, f"mã nút không có thật trong kho ngữ liệu: {ma}{duoi}")

    # K3 & K4: hiệu lực và trích dẫn nguyên văn từng dòng bảng Căn cứ có thật
    canh_bao_p3_theo_ma: dict[str, str] = {}
    for cb in kq_phieu["canh_bao"]:
        if cb["ma_kiem"] == "P3":
            ma_cb = cb["noi_dung"].split(" tại ", 1)[0].strip()
            canh_bao_p3_theo_ma[ma_cb] = cb["noi_dung"]

    loi_p3_theo_ma: dict[str, str] = {}
    for lx in kq_phieu["loi"]:
        if lx["ma_kiem"] == "P3":
            ma_lx = lx["noi_dung"].split(" tại ", 1)[0].strip()
            loi_p3_theo_ma[ma_lx] = lx["noi_dung"]

    hang_co_nut = [h for h in cac_hang if h["ma_nut"] in tra_theo_ma and tra_theo_ma[h["ma_nut"]].get("co_nut")]
    co_can_cu_hieu_luc = any(
        tra_theo_ma[h["ma_nut"]].get("tinh_trang_nut") not in NUT_LOI
        for h in hang_co_nut
        if "tinh_trang_nut" in tra_theo_ma[h["ma_nut"]]
    )

    if ngay_ap is not None:
        for h in hang_co_nut:
            ma = h["ma_nut"]
            vt = f"can_cu[{h['thu_tu']}] ({ma})"
            r = tra_theo_ma[ma]
            nhan_thuc = r["tinh_trang_nut"]

            # K3a: nhãn ghi trong bảng phải trùng nhãn tra_cuu tính tại ngày
            if h["hieu_luc"] != nhan_thuc:
                nut_sua = [x["nut_moi"] for x in r.get("chi_tiet_hang") or [] if x["co_hieu_luc"] and x["nut_moi"]]
                them_sua = f" (nút sửa: {nut_sua})" if nut_sua else ""
                L("K3", vt, f"nhãn ghi «{h['hieu_luc']}» khác tình trạng thực tế tại {ngay_ap.isoformat()}: "
                  f"«{nhan_thuc}»{them_sua}")

            # K3b: NUT_LOI (lấy từ kết quả P3 của kiem_phieu) và NUT_CANH_BAO
            if ma in loi_p3_theo_ma or nhan_thuc in NUT_LOI:
                mo_ta = loi_p3_theo_ma.get(ma, f"{ma} tại {ngay_ap.isoformat()}: {nhan_thuc}")
                if k["muc_co_so"] == "Đủ cơ sở" and not co_can_cu_hieu_luc:
                    L("K3", vt, f"{mo_ta} — kết luận vẫn ghi «Đủ cơ sở» chỉ dựa trên căn cứ không còn hiệu lực/chưa đủ cơ sở")
                else:
                    C("K3", vt, f"{mo_ta} — căn cứ thuộc nhóm NUT_LOI, không dùng làm cơ sở áp dụng trực tiếp")
            elif ma in canh_bao_p3_theo_ma or nhan_thuc in NUT_CANH_BAO:
                mo_ta = canh_bao_p3_theo_ma.get(ma, f"{ma} tại {ngay_ap.isoformat()}: {nhan_thuc}")
                C("K3", vt, mo_ta)

            # K4: câu trích nguyên văn phải là chuỗi con của nguyên văn nút hoặc nút sửa đang hiệu lực
            trich_chuan = chuan_trich(h["trich"])
            if not trich_chuan:
                L("K4", vt, "thiếu câu trích nguyên văn ở cột «Trích nguyên văn»")
            else:
                bg = r.get("ban_ghep") or {}
                nguon_chu = [bg.get("nguyen_van") or ""]
                for s in bg.get("sua_doi_da_ap_dung") or []:
                    if s.get("chu_nut_moi"):
                        nguon_chu.append(s["chu_nut_moi"])
                if not any(trich_chuan in chuan_nguon(t) for t in nguon_chu if t):
                    L("K4", vt, f"câu trích không khớp nguyên văn nút hay nội dung sửa đổi đang hiệu lực tại "
                      f"{ngay_ap.isoformat()}: «{trich_chuan[:120]}»")

    # K5: không lấp khoảng trống (dùng lại P6 của kiem_phieu.kiem)
    co_hang_can_cu = bool(cac_hang)
    for lx in kq_phieu["loi"]:
        if lx["ma_kiem"] != "P6":
            continue
        nd = lx["noi_dung"]
        # Khi bảng có dòng nhưng mọi mã đều lỗi cú pháp, không báo oan "thiếu căn cứ" (đã báo K2).
        if co_hang_can_cu and "phải dẫn căn cứ" in nd:
            continue
        if co_hang_can_cu and "không có căn cứ" in nd:
            continue
        if co_hang_can_cu and k["muc_co_so"] != "Chưa đủ cơ sở" and "dữ liệu còn thiếu" in nd:
            continue
        vt_k5 = "con_thieu" if lx["vi_tri"] == "du_lieu_con_thieu" else "muc_co_so"
        L("K5", vt_k5, nd)

    # K6: Người quyết định phải có mặt (thiếu đã báo ở K1) và để trống
    if "nguoi_quyet_dinh" in dau_tien:
        dong_nqd = k["nguoi_quyet_dinh_dong"]
        hop_le_nqd = (not dong_nqd) or (
            len(dong_nqd) == 1 and " ".join(dong_nqd[0].split()) == NGUOI_QUYET_DINH_TRONG
        )
        if not hop_le_nqd:
            L("K6", "nguoi_quyet_dinh", "mục «Người quyết định» phải để trống (rỗng hoặc «(để trống — người điền)»), "
              f"máy không được điền: {' / '.join(dong_nqd)[:120]!r}")

    # K22: nhắc thẻ quá 30 ngày chưa kiểm hiệu lực (dùng lại trực tiếp từ kiem_phieu.kiem)
    for cb in kq_phieu["canh_bao"]:
        if cb["ma_kiem"] == "K22":
            C("K22", cb["vi_tri"], cb["noi_dung"])

    can_cu_ra = [
        {k_ten: tra_theo_ma[ma][k_ten] for k_ten in ("nut", "co_nut", "tinh_trang_van_ban", "tinh_trang_nut", "sua_doi_ap_dung")
         if k_ten in tra_theo_ma[ma]}
        for ma in dict.fromkeys(h["ma_nut"] for h in cac_hang if h["ma_nut"] in tra_theo_ma)
    ]
    kq: dict[str, Any] = {
        "hop_le": not loi,
        "tai_ngay": ngay_ap.isoformat() if ngay_ap else None,
        "tai_ngay_trong_khuon": ngay_khuon.isoformat() if ngay_khuon else None,
        "muc_co_so": k["muc_co_so"] or None,
        "do_tin_cay": k["do_tin_cay"] or None,
        "so_loi": len(loi),
        "so_canh_bao": len(canh_bao),
        "loi": loi,
        "canh_bao": canh_bao,
        "can_cu": can_cu_ra,
    }
    kq["tom_tat"] = tao_tom_tat(kq)
    return kq


def main(argv: list[str] | None = None) -> int:
    tra_cuu.dat_dau_ra_utf8()
    ap = argparse.ArgumentParser(
        description="Kiểm câu trả lời pháp lý theo khuôn Markdown cố định (in JSON kèm tóm tắt tiếng Việt)")
    ap.add_argument("tep", nargs="?", help="tệp Markdown câu trả lời (bỏ trống hoặc '-' để đọc stdin)")
    ap.add_argument("--tai-ngay", help="ghi đè ngày tra hiệu lực, dạng YYYY-MM-DD (mặc định dùng «Tại ngày» trong khuôn)")
    ap.add_argument("--hom-nay", help="ngày dùng để nhắc thẻ quá 30 ngày, dạng YYYY-MM-DD (mặc định hôm nay)")
    ap.add_argument("--chi-tom-tat", action="store_true", help="chỉ in phần tóm tắt tiếng Việt thay vì JSON")
    a = ap.parse_args(argv)

    try:
        if a.tep is None or a.tep == "-":
            van_ban = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            van_ban = Path(a.tep).read_text(encoding="utf-8-sig")
        ngay_ghi_de = _doc_ngay_iso(a.tai_ngay) if a.tai_ngay else None
        hom_nay = _doc_ngay_iso(a.hom_nay) if a.hom_nay else None
        goc = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
        cay, hang, cac_the = tra_cuu.nap_mac_dinh(goc)
        rieng = hieu_luc_rieng.nap_mac_dinh(goc, cac_the)
        kq = kiem(van_ban, cay, hang, cac_the, hom_nay, rieng, tai_ngay=ngay_ghi_de)
    except (OSError, UnicodeDecodeError, LoiKhuon, tra_cuu.LoiTraCuu, hieu_luc_rieng.LoiHieuLucRieng, ValueError) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    if a.chi_tom_tat:
        print(kq["tom_tat"])
    else:
        print(json.dumps(kq, ensure_ascii=False, indent=2))
    return 0 if kq["hop_le"] else 1


if __name__ == "__main__":
    sys.exit(main())
