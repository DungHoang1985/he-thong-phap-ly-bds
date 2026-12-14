"""scripts/kiem_tinh_huong.py — máy kiểm bộ tình huống (G3A, K6; kế hoạch G3A mục 3, tiêu chí T7).

Một bộ tình huống là tệp YAML dạng
    {ma_bo, vung: gia-dinh, loai_tep: bo_tinh_huong, che_do: dang|khoa, nguoi_duyet_dap_an, ngay_duyet, khoa_bam,
     tinh_huong: [{ma, vung, ngay_hoi, mo_ta, tai_lieu_gia_dinh, cau_hoi, loai_ca, mau_dang,
                   dap_an: {ket_qua: [{dieu_kien, ket_qua}], can_cu: [mã nút], muc_co_so, hanh_dong_chinh}}]}
Thang giá trị lấy từ `luoc_do_gd3.py` (LOAI_CA_TINH_HUONG, MUC_CO_SO, HANH_DONG, VUNG); mã tình huống kiểm bằng
`ids.kiem_ma_gd3(ma, "tinh_huong")`; tên máy bằng `kiem_ho_so.la_ten_may`; đoạn trùng Dự án H bằng
`kiem_ho_so.doan_trung`.

Hai chế độ:
- `--dang` (mặc định, G3A): kiểm khuôn dạng; bộ chưa khóa, chưa có người duyệt; mọi tình huống `mau_dang: true`.
- `--khoa` (G3B): thêm khóa băm khớp phần `tinh_huong`, người duyệt và ngày duyệt do NGƯỜI điền, không tình huống
  nào còn `mau_dang: true`, không đoạn ≥ 12 từ trùng hồ sơ nền Dự án H (không đọc được tệp đó → LỖI).

Bảng mã kiểm:
| Mã   | Luật                                                                                                    |
|------|---------------------------------------------------------------------------------------------------------|
| TH1  | Cấu trúc bộ: đủ trường, `loai_tep: bo_tinh_huong`, `ma_bo` không rỗng, `che_do` hợp lệ và khớp chế độ     |
|      | chạy, `tinh_huong` là danh sách không rỗng; khóa lạ → cảnh báo                                          |
| TH2  | Vùng: bộ và mọi tình huống `vung: gia-dinh`; `vung: that` luôn là lỗi (QD-HT-02, 34)                     |
| TH3  | Trường tình huống: đủ trường, đúng kiểu (`mo_ta`, `cau_hoi` chuỗi không rỗng; `tai_lieu_gia_dinh` danh   |
|      | sách chuỗi không rỗng; `mau_dang` kiểu đúng/sai); khóa lạ → cảnh báo                                    |
| TH4  | Mã tình huống đúng dạng `TH-<MÃ>-<số ≥ 3 chữ số>` và không trùng trong bộ                                |
| TH5  | `ngay_hoi` là ngày lịch hợp lệ dạng YYYY-MM-DD                                                          |
| TH6  | `loai_ca` thuộc LOAI_CA_TINH_HUONG                                                                     |
| TH7  | Đáp án: `ket_qua` danh sách {dieu_kien, ket_qua} chuỗi không rỗng; `can_cu` danh sách mã nút có `::`;     |
|      | `muc_co_so` thuộc MUC_CO_SO; `hanh_dong_chinh` thuộc HANH_DONG                                          |
| TH8  | Mọi mã nút `can_cu` có thật trong kho ngữ liệu (hàm tra tiêm vào); không có hàm tra mà có căn cứ → lỗi;  |
|      | nút chưa/hết hiệu lực tại `ngay_hoi` → cảnh báo (ca bẫy có thể cố ý dẫn)                                |
| TH9  | Bộ có ≥ 1 ca `am_chua_du_co_so` và ≥ 1 ca `bay`                                                          |
| TH10 | Ca `am_chua_du_co_so` phải `muc_co_so: Chưa đủ cơ sở`; ca `Đủ cơ sở` phải có `can_cu`                     |
| TH11 | Người duyệt: tên máy ở `nguoi_duyet_dap_an` luôn là lỗi; `--dang`: người duyệt và ngày duyệt trống;       |
|      | `--khoa`: cả hai phải có, ngày duyệt hợp lệ                                                             |
| TH12 | `mau_dang`: `--dang` mọi tình huống `true`; `--khoa` không tình huống nào `true`                          |
| TH13 | Khóa băm: `--khoa` phải khớp `tinh_khoa_bam`; `--dang` có khóa → cảnh báo (bộ dạng chưa khóa)            |
| TH14 | `--khoa`: không chuỗi nào trong `tinh_huong` có đoạn ≥ 12 từ trùng hồ sơ nền Dự án H; không đọc được     |
|      | tệp Dự án H → lỗi (không im lặng)                                                                       |

In JSON `{hop_le, so_loi, loi: [{ma_kiem, vi_tri, noi_dung}], canh_bao: [...], ...}`.
Mã thoát: 0 hợp lệ; 1 có lỗi; 2 không đọc được tệp bộ hoặc dữ liệu tra cứu.

    python scripts/kiem_tinh_huong.py <bộ.yaml> [--dang | --khoa] [--du-an-h <tệp>]
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Callable

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids
import kiem_ho_so
import luoc_do_gd3 as ld

CHE_DO = ("dang", "khoa")
VUNG_BO = "gia-dinh"
LOAI_TEP = "bo_tinh_huong"
TRUONG_BO = ("ma_bo", "vung", "loai_tep", "che_do", "nguoi_duyet_dap_an", "ngay_duyet", "khoa_bam", "tinh_huong")
TRUONG_TINH_HUONG = ("ma", "vung", "ngay_hoi", "mo_ta", "tai_lieu_gia_dinh", "cau_hoi", "loai_ca", "mau_dang",
                     "dap_an")
TRUONG_DAP_AN = ("ket_qua", "can_cu", "muc_co_so", "hanh_dong_chinh")
DO_DAI_DOAN_TRUNG = 12  # số từ liền nhau trùng hồ sơ nền Dự án H thì báo (kế hoạch G3A mục 3 K6)
CA_BAT_BUOC = ("am_chua_du_co_so", "bay")


class LoiDoc(Exception):
    """Không đọc được tệp bộ tình huống (mã thoát 2)."""


# ------------------------------------------------------------------ tiện ích

def _trong(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, (list, dict)) and not v)


def _ngay(v: Any) -> date | None:
    """Ngày lịch hợp lệ (đối tượng date hoặc chuỗi YYYY-MM-DD); giờ phút, chuỗi khác dạng → None."""
    if isinstance(v, datetime):
        return None
    if isinstance(v, date):
        return v
    if not isinstance(v, str):
        return None
    s = v.strip()
    if len(s) != 10:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _chuoi_khong_rong(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _cac_chuoi(v: Any, vi_tri: str):
    """Duyệt mọi chuỗi lá trong cấu trúc lồng, kèm vị trí."""
    if isinstance(v, str):
        yield vi_tri, v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from _cac_chuoi(x, f"{vi_tri}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _cac_chuoi(x, f"{vi_tri}[{i}]")


def tinh_khoa_bam(bo: dict[str, Any]) -> str:
    """sha256 của phần `tinh_huong` (json.dumps sort_keys, ensure_ascii=False, default=str), dạng hex."""
    chu = json.dumps(bo.get("tinh_huong"), sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(chu.encode("utf-8")).hexdigest()


def doc_bo(tep: Path) -> dict[str, Any]:
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise LoiDoc(f"không đọc được {tep}: {exc}") from None
    if not isinstance(d, dict):
        raise LoiDoc(f"{tep}: bộ tình huống phải là một bảng khóa – giá trị")
    return d


class _Ghi:
    def __init__(self) -> None:
        self.loi: list[dict[str, str]] = []
        self.canh_bao: list[dict[str, str]] = []

    def L(self, ma: str, vt: str, nd: str) -> None:
        self.loi.append({"ma_kiem": ma, "vi_tri": vt, "noi_dung": nd})

    def C(self, ma: str, vt: str, nd: str) -> None:
        self.canh_bao.append({"ma_kiem": ma, "vi_tri": vt, "noi_dung": nd})


# ------------------------------------------------------------------ hàm lõi

def _kiem_dap_an(g: _Ghi, vt: str, da: Any, ngay_hoi: date | None,
                 tra_nut: Callable[[str, date], dict] | None) -> dict[str, Any]:
    if not isinstance(da, dict):
        g.L("TH7", vt, "dap_an phải là bảng {ket_qua, can_cu, muc_co_so, hanh_dong_chinh}")
        return {}
    for k in TRUONG_DAP_AN:
        if k not in da:
            g.L("TH7", f"{vt}.{k}", "thiếu trường bắt buộc của đáp án")
    kq = da.get("ket_qua")
    if not isinstance(kq, list) or not kq:
        g.L("TH7", f"{vt}.ket_qua", "ket_qua phải là danh sách không rỗng các {dieu_kien, ket_qua}")
    else:
        for i, x in enumerate(kq):
            if not isinstance(x, dict) or not _chuoi_khong_rong(x.get("dieu_kien")) \
                    or not _chuoi_khong_rong(x.get("ket_qua")):
                g.L("TH7", f"{vt}.ket_qua[{i}]", "mỗi dòng kết quả cần dieu_kien và ket_qua là chuỗi không rỗng")
    can_cu = da.get("can_cu")
    hop_le_cc: list[str] = []
    if can_cu is None:
        can_cu = []
    if not isinstance(can_cu, list):
        g.L("TH7", f"{vt}.can_cu", "can_cu phải là danh sách mã nút")
        can_cu = []
    for i, m in enumerate(can_cu):
        if not isinstance(m, str) or "::" not in m or m != m.strip():
            g.L("TH7", f"{vt}.can_cu[{i}]", f"căn cứ phải là mã nút văn bản dạng <mã văn bản>::D<Điều>…: {m!r}")
        else:
            hop_le_cc.append(m)
    if da.get("muc_co_so") not in ld.MUC_CO_SO:
        g.L("TH7", f"{vt}.muc_co_so", f"mức cơ sở ngoài thang {ld.MUC_CO_SO}: {da.get('muc_co_so')!r}")
    if da.get("hanh_dong_chinh") not in ld.HANH_DONG:
        g.L("TH7", f"{vt}.hanh_dong_chinh", f"hành động chính ngoài thang {ld.HANH_DONG}: "
            f"{da.get('hanh_dong_chinh')!r}")
    # TH8 — căn cứ có thật trong kho ngữ liệu
    if hop_le_cc:
        if tra_nut is None:
            g.L("TH8", f"{vt}.can_cu", "không có hàm tra kho ngữ liệu — chưa kiểm được mã nút có thật")
        else:
            ngay = ngay_hoi or date.today()
            for m in hop_le_cc:
                r = tra_nut(m, ngay) or {}
                if not r.get("co_nut"):
                    g.L("TH8", f"{vt}.can_cu", f"mã nút không có trong kho ngữ liệu: {m}")
                elif ngay_hoi is not None and r.get("tinh_trang_nut") in kiem_ho_so.NUT_LOI:
                    g.C("TH8", f"{vt}.can_cu", f"{m} tại {ngay_hoi.isoformat()}: {r.get('tinh_trang_nut')} — "
                        "người duyệt xem có chủ ý (ca bẫy) không")
    return {"can_cu": can_cu, "muc_co_so": da.get("muc_co_so")}


def kiem_bo(bo: dict, che_do: str, tra_nut=None, nguon_du_an_h: str | None = None) -> dict:
    """Kiểm một bộ tình huống ở chế độ `dang` hoặc `khoa`.

    tra_nut(ma_nut, ngay) -> dict có `co_nut` (và `tinh_trang_nut` nếu có); None → căn cứ báo TH8.
    nguon_du_an_h: đường dẫn tệp hồ sơ nền Dự án H (chỉ dùng ở `khoa`); None → `kiem_ho_so.DU_AN_H_MAC_DINH`.
    """
    if che_do not in CHE_DO:
        raise ValueError(f"chế độ phải là một trong {CHE_DO}: {che_do!r}")
    g = _Ghi()
    if not isinstance(bo, dict):
        g.L("TH1", "", "bộ tình huống phải là bảng khóa – giá trị")
        return _ket_qua(g, {}, che_do)

    # TH1 — cấu trúc bộ
    for k in TRUONG_BO:
        if k not in bo:
            g.L("TH1", k, "thiếu trường bắt buộc của bộ")
    for k in bo:
        if k not in TRUONG_BO:
            g.C("TH1", str(k), "khóa lạ ở bộ tình huống (gõ nhầm tên trường?)")
    if bo.get("loai_tep") != LOAI_TEP:
        g.L("TH1", "loai_tep", f"phải là {LOAI_TEP}: {bo.get('loai_tep')!r}")
    if not _chuoi_khong_rong(bo.get("ma_bo")) or "::" in str(bo.get("ma_bo")):
        g.L("TH1", "ma_bo", f"mã bộ phải là chuỗi không rỗng, không chứa '::': {bo.get('ma_bo')!r}")
    if bo.get("che_do") not in CHE_DO:
        g.L("TH1", "che_do", f"che_do ngoài {CHE_DO}: {bo.get('che_do')!r}")
    elif bo.get("che_do") != che_do:
        g.L("TH1", "che_do", f"bộ ghi che_do {bo.get('che_do')!r} nhưng đang kiểm ở chế độ {che_do!r}")
    ds = bo.get("tinh_huong")
    if not isinstance(ds, list) or not ds:
        g.L("TH1", "tinh_huong", "tinh_huong phải là danh sách không rỗng")
        ds = []

    # TH2 — vùng của bộ
    if bo.get("vung") == "that":
        g.L("TH2", "vung", "dữ liệu thật không được nằm trong bộ tình huống (QD-HT-02, 34)")
    elif bo.get("vung") != VUNG_BO:
        g.L("TH2", "vung", f"bộ tình huống phải ở vùng {VUNG_BO}: {bo.get('vung')!r}")

    # Từng tình huống
    da_gap: dict[str, int] = {}
    loai_co: set[str] = set()
    for i, th in enumerate(ds):
        vt = f"tinh_huong[{i}]"
        if not isinstance(th, dict):
            g.L("TH3", vt, "tình huống phải là bảng khóa – giá trị")
            continue
        ma = th.get("ma")
        if isinstance(ma, str) and ma:
            vt = f"{vt}:{ma}"
        for k in TRUONG_TINH_HUONG:
            if k not in th:
                g.L("TH3", f"{vt}.{k}", "thiếu trường bắt buộc của tình huống")
        for k in th:
            if k not in TRUONG_TINH_HUONG:
                g.C("TH3", f"{vt}.{k}", "khóa lạ ở tình huống (gõ nhầm tên trường?)")
        for k in ("mo_ta", "cau_hoi"):
            if k in th and not _chuoi_khong_rong(th.get(k)):
                g.L("TH3", f"{vt}.{k}", "phải là chuỗi không rỗng")
        tl = th.get("tai_lieu_gia_dinh")
        if "tai_lieu_gia_dinh" in th and (not isinstance(tl, list) or not all(_chuoi_khong_rong(x) for x in tl)):
            g.L("TH3", f"{vt}.tai_lieu_gia_dinh", "phải là danh sách chuỗi không rỗng")
        if "mau_dang" in th and not isinstance(th.get("mau_dang"), bool):
            g.L("TH3", f"{vt}.mau_dang", f"phải là true hoặc false: {th.get('mau_dang')!r}")

        # TH4 — mã
        if not isinstance(ma, str) or not ids.la_ma_gd3(ma, "tinh_huong"):
            g.L("TH4", vt, f"mã tình huống sai dạng TH-<MÃ>-<số ≥ 3 chữ số>: {ma!r}")
        elif ma in da_gap:
            g.L("TH4", vt, f"mã tình huống trùng với tinh_huong[{da_gap[ma]}]")
        else:
            da_gap[ma] = i

        # TH2 — vùng của tình huống
        if th.get("vung") == "that":
            g.L("TH2", f"{vt}.vung", "dữ liệu thật không được nằm trong bộ tình huống (QD-HT-02, 34)")
        elif th.get("vung") != VUNG_BO:
            g.L("TH2", f"{vt}.vung", f"tình huống phải ở vùng {VUNG_BO}: {th.get('vung')!r}")

        # TH5 — ngày hỏi
        ngay_hoi = _ngay(th.get("ngay_hoi"))
        if ngay_hoi is None:
            g.L("TH5", f"{vt}.ngay_hoi", f"ngày hỏi phải là ngày lịch YYYY-MM-DD: {th.get('ngay_hoi')!r}")

        # TH6 — loại ca
        loai = th.get("loai_ca")
        if loai not in ld.LOAI_CA_TINH_HUONG:
            g.L("TH6", f"{vt}.loai_ca", f"loại ca ngoài thang {ld.LOAI_CA_TINH_HUONG}: {loai!r}")
        else:
            loai_co.add(loai)

        # TH7, TH8 — đáp án
        da = _kiem_dap_an(g, f"{vt}.dap_an", th.get("dap_an"), ngay_hoi, tra_nut)

        # TH10 — nhất quán mức cơ sở
        if da:
            if loai == "am_chua_du_co_so" and da.get("muc_co_so") != "Chưa đủ cơ sở":
                g.L("TH10", f"{vt}.dap_an.muc_co_so", f"ca âm phải ghi «Chưa đủ cơ sở»: {da.get('muc_co_so')!r}")
            if da.get("muc_co_so") == "Đủ cơ sở" and not da.get("can_cu"):
                g.L("TH10", f"{vt}.dap_an.can_cu", "«Đủ cơ sở» phải có căn cứ mã nút")

        # TH12 — mẫu dạng theo chế độ
        md = th.get("mau_dang")
        if isinstance(md, bool):
            if che_do == "dang" and md is not True:
                g.L("TH12", f"{vt}.mau_dang", "ở chế độ dạng mọi tình huống phải mau_dang: true (chưa là đáp án "
                    "thật)")
            if che_do == "khoa" and md is True:
                g.L("TH12", f"{vt}.mau_dang", "bộ khóa không được còn tình huống mẫu dạng (mau_dang: true)")

    # TH9 — thành phần bộ
    for loai in CA_BAT_BUOC:
        if ds and loai not in loai_co:
            g.L("TH9", "tinh_huong", f"bộ phải có ít nhất 1 ca {loai}")

    # TH11 — người duyệt đáp án (máy không điền)
    nguoi, ngay_duyet = bo.get("nguoi_duyet_dap_an"), bo.get("ngay_duyet")
    if not _trong(nguoi) and kiem_ho_so.la_ten_may(nguoi):
        g.L("TH11", "nguoi_duyet_dap_an", f"người duyệt đáp án không được là máy: {nguoi!r}")
    if che_do == "dang":
        if not _trong(nguoi):
            g.L("TH11", "nguoi_duyet_dap_an", "bộ dạng chưa có người duyệt — trường này phải trống (chỉ người điền "
                "khi duyệt đáp án ở G3B)")
        if not _trong(ngay_duyet):
            g.L("TH11", "ngay_duyet", "bộ dạng chưa duyệt — ngày duyệt phải trống")
    else:
        if _trong(nguoi) or not isinstance(nguoi, str):
            g.L("TH11", "nguoi_duyet_dap_an", "bộ khóa phải có người duyệt đáp án (người điền)")
        if _ngay(ngay_duyet) is None:
            g.L("TH11", "ngay_duyet", f"bộ khóa phải có ngày duyệt YYYY-MM-DD: {ngay_duyet!r}")

    # TH13 — khóa băm
    khoa = bo.get("khoa_bam")
    tinh = tinh_khoa_bam(bo)
    if che_do == "khoa":
        if _trong(khoa):
            g.L("TH13", "khoa_bam", "bộ khóa phải có khoa_bam")
        elif str(khoa).strip().lower() != tinh:
            g.L("TH13", "khoa_bam", f"khóa băm lệch phần tinh_huong: ghi {str(khoa)[:16]}…, tính {tinh[:16]}… — "
                "tình huống hoặc đáp án đã đổi sau khi khóa")
    elif not _trong(khoa):
        g.C("TH13", "khoa_bam", "bộ dạng chưa khóa — khoa_bam sẽ tính lại khi chuyển sang khoa")

    # TH14 — trùng hồ sơ nền Dự án H (chỉ ở khoa)
    if che_do == "khoa":
        duong = Path(nguon_du_an_h) if nguon_du_an_h is not None else kiem_ho_so.DU_AN_H_MAC_DINH
        try:
            nguon_h = duong.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            g.L("TH14", str(duong), f"không đọc được hồ sơ nền Dự án H — chưa đối chiếu được, không khóa bộ: {exc}")
        else:
            for vt, chu in _cac_chuoi(ds, "tinh_huong"):
                trung = kiem_ho_so.doan_trung(chu, nguon_h, DO_DAI_DOAN_TRUNG)
                if trung:
                    g.L("TH14", vt, f"{len(trung)} đoạn ≥ {DO_DAI_DOAN_TRUNG} từ trùng hồ sơ nền Dự án H, "
                        f"vd «{trung[0]}» (QD-HT-12)")
    return _ket_qua(g, bo, che_do)


def _ket_qua(g: _Ghi, bo: dict, che_do: str) -> dict[str, Any]:
    ds = bo.get("tinh_huong") if isinstance(bo, dict) else None
    return {"ma_bo": bo.get("ma_bo") if isinstance(bo, dict) else None, "che_do": che_do,
            "so_tinh_huong": len(ds) if isinstance(ds, list) else 0,
            "khoa_bam_tinh": tinh_khoa_bam(bo) if isinstance(bo, dict) else None,
            "hop_le": not g.loi, "so_loi": len(g.loi), "so_canh_bao": len(g.canh_bao),
            "loi": g.loi, "canh_bao": g.canh_bao}


# ------------------------------------------------------------------ dòng lệnh

def main(argv: list[str] | None = None) -> int:
    for luong in (sys.stdout, sys.stderr):
        if luong and hasattr(luong, "reconfigure"):
            try:
                luong.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    ap = argparse.ArgumentParser(description="Kiểm bộ tình huống GĐ3 (in JSON)")
    ap.add_argument("tep", type=Path, help="tệp YAML bộ tình huống")
    nhom = ap.add_mutually_exclusive_group()
    nhom.add_argument("--dang", dest="che_do", action="store_const", const="dang",
                      help="kiểm dạng (G3A, mặc định)")
    nhom.add_argument("--khoa", dest="che_do", action="store_const", const="khoa",
                      help="kiểm bộ đã khóa đáp án (G3B)")
    ap.add_argument("--du-an-h", type=Path, default=kiem_ho_so.DU_AN_H_MAC_DINH,
                    help="tệp hồ sơ nền Dự án H để đối chiếu đoạn trùng (chỉ ở --khoa)")
    ap.set_defaults(che_do="dang")
    a = ap.parse_args(argv)
    try:
        bo = doc_bo(a.tep)
    except LoiDoc as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    try:
        tra_nut, _co_vb = kiem_ho_so.nap_tra_cuu()
        kq = kiem_bo(bo, a.che_do, tra_nut, str(a.du_an_h))
    except (OSError, ValueError, ImportError, KeyError) as exc:
        print(json.dumps({"loi": f"không nạp được dữ liệu tra cứu: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:  # lỗi nạp kho ngữ liệu (LoiTraCuu…) → mã 2, không im lặng
        print(json.dumps({"loi": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2
    kq["tep"] = str(a.tep)
    print(json.dumps(kq, ensure_ascii=False, indent=1))
    return 0 if kq["hop_le"] else 1


if __name__ == "__main__":
    sys.exit(main())
