"""scripts/may_chu_mcp.py
Máy chủ MCP cục bộ (stdio) cho Claude: hai công cụ tra cứu `tim_dieu` và `tra_cuu` (K4, rà soát kiến trúc 12/11/2026
mục 3.3). Máy chủ KHÔNG có quy tắc tìm hay quy tắc hiệu lực riêng: gọi lại đúng `tim_dieu.KhoTim.tim_nhieu`,
`tim_dieu.in_chu`, `tra_cuu.tra_nhieu` — cùng kết quả với hai công cụ dòng lệnh (kiểm thử ngang hàng ở
tests/test_may_chu_mcp.py).

Vì sao có máy chủ này (so với gõ lệnh):
  - "tại ngày" là tham số BẮT BUỘC của cả hai công cụ; máy chủ không bao giờ tự lấy ngày hôm nay làm ngày tra;
  - hết lỗi bảng mã (S7) và lỗi ngoặc kép: thông điệp là JSON UTF-8 đọc, ghi thẳng dạng byte;
  - chỉ mục giữ trong bộ nhớ, không nạp lại mỗi lệnh; `tra_cuu` nhận nhiều mã nút một lượt;
  - một quyền (cả máy chủ) thay cho nhiều mẫu lệnh.

Chỉ dùng thư viện chuẩn và các mô-đun cùng thư mục; chỉ đọc dữ liệu trên máy, không gọi mạng, không ghi tệp.

Giao thức: JSON-RPC 2.0, mỗi thông điệp một dòng UTF-8 trên đầu vào chuẩn và đầu ra chuẩn; nhật ký ra đầu ra lỗi. Làm
phần "tools" của các bản giao thức 2024-11-05 … 2025-11-25 (có bước initialize). Yêu cầu không có ở đây — kể cả câu
thăm dò `server/discover` của bản giao thức mới hơn — nhận lỗi -32601 để máy khách lùi về initialize.

Dữ liệu sống: trước mỗi lượt gọi công cụ, máy chủ so "dấu vết" (giờ sửa và cỡ) của mọi tệp nguồn; đổi thì nạp lại.
Tệp đang được ghi (đang dựng lại, đang chạy cổng), nạp hỏng, hoặc kho ngữ liệu trên đĩa thiếu văn bản so với danh mục
→ giữ bản đã nạp và ghi cảnh báo vào kết quả; chưa có bản nào thì công cụ báo LỖI (không trả "không tìm thấy").
Cũng giữ bản đã nạp (rà soát mã K4 ngày 15/11/2026, P1 và P2) khi bản trên đĩa kém bản đang giữ: thư viện (thẻ, bảng
sửa đổi) đọc hỏng mà bản đang giữ thì đọc được; hoặc bộ tài liệu trên đĩa không còn là bộ mà citations.json được dựng
từ đó (so SHA-256 từng tệp với metadata.tai_lieu_nguon do citation_engine.py ghi) — đường ống đã nạp lại tài liệu
nhưng chưa dựng lại dẫn chiếu. Chưa có bản nào thì vẫn nạp bản đó và nhắc bằng cảnh báo ở mọi lượt gọi.

Trần đầu ra: chữ của nút không bao giờ bị cắt ngầm. Phần chữ không vừa một lượt được thay bằng mục `…_bi_luoc` nói rõ
số ký tự và cách đọc tiếp (tham số `trang`, hoặc tra từng nút con). Đã lược hết chữ mà vẫn quá trần (nút lớn gom
hàng trăm hàng sửa đổi của nút con — PĐX-2026-071): hàng của nút con được thay bằng mục `hang_nut_con_bi_luoc` (số hàng
theo từng nút con trực tiếp, cách đọc); hàng của chính nút và tình trạng nút giữ nguyên.

Dùng (Claude Code khởi động theo tệp .mcp.json của dự án):
  python scripts/may_chu_mcp.py
  python scripts/may_chu_mcp.py --goc <thư mục gốc có data/>     (kiểm thử)
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kiem_tra_loi
import thu_vien
import tim_dieu
import tra_cuu

ROOT = Path(__file__).resolve().parent.parent
TEN_MAY_CHU = "vbpl"
PHIEN_BAN = "1.0.0"
# Các bản giao thức có bước initialize mà máy chủ này làm đúng phần "tools"; bản đầu là bản trả khi máy khách hỏi bản lạ.
GIAO_THUC = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TRAN_CHU = 30000        # tổng số ký tự chữ của nút (nguyên văn, chữ nút sửa) trong một lượt tra_cuu; cũng là cỡ một trang
TRAN_TONG = 40000       # số ký tự tối đa của phần kết quả chính một lượt gọi (máy khách lưu ra tệp khi quá 50.000)
TRAN_LOI = 9000         # kết quả lỗi dài sẽ bị máy khách cắt giữa chừng
TRAN_MA_NUT = 30        # số mã nút tối đa một lượt tra_cuu
TRAN_SO_KET_QUA = 30    # trần của tham số `so`
TRAN_MO_TA = 2048       # mô tả công cụ, lời hướng dẫn của máy chủ: máy khách cắt ở 2.048 ký tự (bản cũ)
CHO_ON_DINH = 0.3       # giây chờ giữa hai lần lấy dấu vết trước khi nạp lại (tệp còn đang đổi thì chưa nạp)
THU_LAI_SAU = 30.0      # giây: nạp hỏng với cùng dấu vết thì sau chừng này mới thử lại
_RE_NGAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_BOM = b"\xef\xbb\xbf"

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603

KHONG_PHAI_KHONG_TIM_THAY = ("Đây là lỗi của máy chủ tra cứu hoặc của dữ liệu, KHÔNG phải «không tìm thấy»: không được "
                             "kết luận «Chưa đủ cơ sở» từ lỗi này.")


def _tu_choi_hang(ten: str) -> Any:
    """NaN, Infinity, -Infinity không phải JSON chuẩn: coi là lỗi phân tích (K5, P3)."""
    raise ValueError(f"hằng số không phải JSON: {ten}")


class LoiCongCu(Exception):
    """Lỗi của một lượt gọi công cụ (đầu vào sai, chưa nạp được dữ liệu) — trả cho mô hình dạng isError, không làm
    hỏng kết nối."""


class LoiGiaoThuc(Exception):
    def __init__(self, ma: int, thong_diep: str):
        super().__init__(thong_diep)
        self.ma = ma


def nhat_ky(*phan: Any) -> None:
    print("[may_chu_mcp]", *phan, file=sys.stderr, flush=True)


# ------------------------------------------------------------------ dữ liệu sống

def tep_ma() -> list[Path]:
    """Các tệp mã mà kết quả phụ thuộc — đổi sau khi máy chủ khởi động thì máy chủ vẫn chạy mã cũ (phải khởi động lại)."""
    thu_muc = Path(__file__).resolve().parent
    return [thu_muc / t for t in ("may_chu_mcp.py", "tim_dieu.py", "tra_cuu.py", "hieu_luc.py", "thu_vien.py", "ids.py",
                                  "kiem_phieu.py", "kiem_tra_loi.py")]


def _dau_vet(cac_tep: list[Path]) -> list[tuple[str, int | None, int | None]]:
    ra: list[tuple[str, int | None, int | None]] = []
    for p in cac_tep:
        try:
            st = p.stat()
            ra.append((str(p), st.st_mtime_ns, st.st_size))
        except OSError:
            ra.append((str(p), None, None))
    return ra


def dau_vet_ma() -> tuple[Any, ...]:
    return tuple(_dau_vet(tep_ma()))


def dau_vet_tep(goc: Path = ROOT) -> tuple[Any, ...]:
    """Dấu vết (đường dẫn, giờ sửa, cỡ) của mọi tệp mà một lượt nạp đọc: data/documents/*.json, citations.json,
    registry.json, metadata.json, tu_thong_dung.json, ingest_rules.json, thẻ, sua-doi.yaml và hieu-luc-rieng.yaml (L7)
    của thư viện. Thêm, bớt,
    sửa tệp nào thì dấu vết đổi. Không mở tệp (chỉ hỏi hệ điều hành) nên không cản lượt dựng đang xóa, ghi tệp."""
    goc = Path(goc)
    cfg = goc / "data" / "config"
    tep = sorted((goc / "data" / "documents").glob("*.json"))
    tep += [goc / "data" / "citations" / "citations.json", cfg / "registry.json", cfg / "metadata.json",
            cfg / "tu_thong_dung.json", thu_vien.RULES_PATH]
    try:
        goc_tv = thu_vien.goc_thu_vien()
        for g in [goc_tv, *thu_vien.goc_bo_sung()]:
            tep += thu_vien.tim_tep_the(g)
        tep += tra_cuu.cac_tep_bang(goc_tv)
        tep += tra_cuu.cac_tep_hieu_luc_rieng(goc_tv)
        tv = str(goc_tv)
    except Exception as exc:  # thiếu thư viện: ghi vào dấu vết để khi thư viện có lại thì nạp lại
        tv = f"lỗi: {type(exc).__name__}: {exc}"
    return (("thu-vien", tv), *_dau_vet(tep))


def nap_that(goc: Path = ROOT) -> tuple[tim_dieu.KhoTim, dict[str, Any]]:
    """Nạp như công cụ dòng lệnh tim_dieu.py (cùng hàm `tim_dieu.nap`), kèm ngày tra của lượt dựng dẫn chiếu (S10)."""
    kho_vbpl = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
    kho = tim_dieu.nap(Path(goc), kho_vbpl)
    dc = json.loads((Path(goc) / "data" / "citations" / "citations.json").read_text(encoding="utf-8"))
    md = dc.get("metadata") if isinstance(dc, dict) else None
    thong_tin = {"ngay_tra_dung": str((md or {}).get("ngay_tra") or "")}
    do_dang = lech_tai_lieu(Path(goc) / "data" / "documents", md)
    if do_dang:
        thong_tin["do_dang"] = do_dang
    return kho, thong_tin


def lech_tai_lieu(thu_muc: Path, metadata: Any, toi_da: int = 6) -> str:
    """"" khi bộ tài liệu trên đĩa đúng là bộ mà citations.json được dựng từ đó (SHA-256 từng tệp khớp bảng
    metadata.tai_lieu_nguon do citation_engine.py ghi), hoặc khi citations.json chưa có bảng đó (bản dựng trước ngày
    15/11/2026). Ngược lại: một câu nêu các tệp lệch (đổi, thêm, mất) — dấu hiệu đường ống đang chạy giữa chừng."""
    nguon = metadata.get("tai_lieu_nguon") if isinstance(metadata, dict) else None
    if not isinstance(nguon, dict):
        return ""
    tren_dia = tra_cuu.bam_tai_lieu(thu_muc)
    lech = sorted(t for t in set(nguon) | set(tren_dia) if nguon.get(t) != tren_dia.get(t))
    if not lech:
        return ""
    return ("tài liệu trên đĩa khác bộ tài liệu mà dẫn chiếu (citations.json) được dựng từ đó: " + ", ".join(lech[:toi_da])
            + (f" và {len(lech) - toi_da} tệp nữa" if len(lech) > toi_da else "")
            + " — đường ống đang dựng dở hoặc đã dừng giữa chừng")


def lech_danh_muc(kho: tim_dieu.KhoTim) -> tuple[list[str], list[str]]:
    """(văn bản danh mục ghi «trong kho ngữ liệu» mà không có nút nào, văn bản có nút mà danh mục không ghi)."""
    co = {tra_cuu.doc_id_cua(m) for m in kho.cay.nut}
    dm = {d for d in kho.van_ban if kho.trong_kho(d)}
    return sorted(dm - co), sorted(co - dm)


class KhoSong:
    """Giữ một `KhoTim` trong bộ nhớ và nạp lại khi dấu vết tệp nguồn đổi (xem phần "Dữ liệu sống" ở đầu tệp).
    `nap` trả (kho, thông tin); `dau_vet` trả một giá trị so sánh được. Mọi lượt đi qua một khóa: luồng nạp trước và
    lượt gọi công cụ không nạp chồng nhau."""

    def __init__(self, nap: Callable[[], tuple[Any, dict[str, Any]]], dau_vet: Callable[[], Any],
                 cho: float = CHO_ON_DINH, ngu: Callable[[float], None] = time.sleep,
                 dau_vet_ma: Callable[[], Any] | None = None, dong_ho: Callable[[], datetime] = datetime.now):
        self._nap, self._dau_vet, self._cho, self._ngu, self._dong_ho = nap, dau_vet, cho, ngu, dong_ho
        self._dau_vet_ma = dau_vet_ma
        self._ma_luc_dau = dau_vet_ma() if dau_vet_ma else None
        self._khoa = threading.Lock()
        self.kho: Any = None
        self.thong_tin: dict[str, Any] = {}
        self.dv: Any = None             # dấu vết của bản đang giữ
        self.dv_hong: Any = None        # dấu vết đã thử nạp mà không được (không thử lại khi chưa đổi)
        self.luc_hong = 0.0
        self.ly_do_hong = ""
        self.luc_nap = ""
        self.so_lan_nap = 0

    def lay(self) -> tuple[Any, list[str], dict[str, Any]]:
        """(kho, cảnh báo của máy chủ, thông tin bản nạp). Chưa có bản nào và không nạp được → LoiCongCu."""
        with self._khoa:
            canh_bao: list[str] = []
            dv = self._dau_vet()
            if self.kho is None or dv != self.dv:
                # cùng dấu vết vừa nạp hỏng thì chưa thử lại ngay (khỏi nạp mỗi lượt), nhưng thử lại sau THU_LAI_SAU giây
                # — lỗi nhất thời (tệp bị khóa, thiếu bộ nhớ) không được giữ máy chủ ở bản cũ mãi
                con_han = dv == self.dv_hong and time.monotonic() - self.luc_hong < THU_LAI_SAU
                ly_do = self.ly_do_hong if con_han else self._nap_lai(dv)
                if ly_do:
                    if not con_han:
                        self.luc_hong = time.monotonic()
                    self.dv_hong, self.ly_do_hong = dv, ly_do
                    if self.kho is None:
                        raise LoiCongCu(f"Chưa nạp được dữ liệu tra cứu: {ly_do}. {KHONG_PHAI_KHONG_TIM_THAY} Nếu đang "
                                        "dựng lại dữ liệu hoặc đang chạy cổng thì gọi lại sau khi xong.")
                    canh_bao.append(f"Dữ liệu trên đĩa đã đổi nhưng chưa nạp lại được ({ly_do}). Kết quả dưới đây theo "
                                    f"bản nạp lúc {self.luc_nap}; gọi lại sau khi lượt dựng hoặc lượt cổng xong.")
            thieu, thua = lech_danh_muc(self.kho)
            if thieu:
                canh_bao.append("Kho ngữ liệu đang nạp THIẾU văn bản mà danh mục ghi là đã có: " + ", ".join(thieu)
                                + f" — phần hỏi về các văn bản này: {tra_cuu.CHUA_DU}; dựng lại dữ liệu rồi gọi lại.")
            if thua:
                canh_bao.append("Kho ngữ liệu có văn bản mà danh mục chưa ghi nhận: " + ", ".join(thua)
                                + " — tên các văn bản này không được nhận ra trong câu hỏi; sinh lại danh mục.")
            if self.thong_tin.get("do_dang"):
                canh_bao.append(f"Bản dữ liệu đang dùng được nạp lúc dữ liệu còn dở ({self.thong_tin['do_dang']}): "
                                "«Dẫn chiếu tới», «Được dẫn chiếu» có thể thiếu hoặc theo bản cũ; chờ lượt dựng xong "
                                "(hoặc chạy lại đường ống) rồi gọi lại.")
            if getattr(self.kho, "loi_hieu_luc", ""):
                canh_bao.append(f"Thư viện (thẻ văn bản, bảng sửa đổi) không nạp được: {self.kho.loi_hieu_luc} — mọi "
                                f"tình trạng hiệu lực ghi {tra_cuu.CHUA_DU}; kiểm biến THU_VIEN_VBPL.")
            if self._dau_vet_ma and self._dau_vet_ma() != self._ma_luc_dau:
                canh_bao.append("Mã của công cụ tra cứu đã đổi từ khi máy chủ khởi động; kết quả dưới đây vẫn theo mã "
                                "cũ. Mở lại phiên (hoặc kết nối lại máy chủ MCP) để dùng mã mới.")
            return self.kho, canh_bao, dict(self.thong_tin, luc_nap=self.luc_nap)

    def _nap_lai(self, dv: Any) -> str:
        """Nạp theo dấu vết `dv`; trả "" khi đã thay bản đang giữ, hoặc lý do không thay."""
        self._ngu(self._cho)
        if self._dau_vet() != dv:
            return "tệp dữ liệu đang được ghi (đang dựng lại?)"
        try:
            kho, thong_tin = self._nap()
        except Exception as exc:  # tệp dở dang, thiếu tệp: giữ bản cũ, báo lý do
            return f"nạp hỏng — {type(exc).__name__}: {exc}"
        if self._dau_vet() != dv:
            return "tệp dữ liệu đổi trong lúc nạp (đang dựng lại?)"
        thieu, _ = lech_danh_muc(kho)
        if thieu and self.kho is not None:
            return "kho ngữ liệu trên đĩa thiếu văn bản so với danh mục (" + ", ".join(thieu) + ")"
        if self.kho is not None:  # bản trên đĩa kém bản đang giữ thì không thay (P1, P2); cùng kém thì lấy bản mới
            if thong_tin.get("do_dang") and not self.thong_tin.get("do_dang"):
                return str(thong_tin["do_dang"])
            loi_tv = getattr(kho, "loi_hieu_luc", "")
            if loi_tv and not getattr(self.kho, "loi_hieu_luc", ""):
                return f"thư viện (thẻ văn bản, bảng sửa đổi) không nạp được — {loi_tv}"
        self.kho, self.thong_tin, self.dv = kho, dict(thong_tin), dv
        self.dv_hong, self.ly_do_hong = None, ""
        self.luc_nap = self._dong_ho().strftime("%H:%M:%S ngày %d/%m/%Y")
        self.so_lan_nap += 1
        nhat_ky(f"nạp dữ liệu lần {self.so_lan_nap} lúc {self.luc_nap}: {len(getattr(kho, 'don_vi', ()))} Điều, Phụ lục")
        return ""


# ------------------------------------------------------------------ hai công cụ

def _chi_khoa(doi_so: dict[str, Any], cho_phep: tuple[str, ...]) -> None:
    la = sorted(k for k in doi_so if k not in cho_phep)
    if la:
        raise LoiCongCu(f"Tham số không có: {', '.join(la)}. Công cụ này chỉ nhận: {', '.join(cho_phep)}.")


def _ngay(doi_so: dict[str, Any]) -> date:
    v = doi_so.get("tai_ngay")
    if not isinstance(v, str) or not _RE_NGAY.fullmatch(v):
        raise LoiCongCu("Thiếu hoặc sai `tai_ngay`. Tham số này BẮT BUỘC, dạng YYYY-MM-DD: ngày cần biết quy định và "
                        "tình trạng hiệu lực (hỏi về hiện nay thì ghi ngày hôm nay). Máy chủ không tự lấy ngày hôm nay.")
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise LoiCongCu(f"`tai_ngay` không phải một ngày có thật: {v!r} (dạng YYYY-MM-DD).") from None


def _danh_sach(doi_so: dict[str, Any], khoa: str, toi_da: int, vi_du: str) -> list[str]:
    v = doi_so.get(khoa)
    v = [v] if isinstance(v, str) else v
    if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
        raise LoiCongCu(f"Thiếu hoặc sai `{khoa}`: cần một danh sách chuỗi (1 đến {toi_da}), ví dụ {vi_du}.")
    if len(v) > toi_da:
        raise LoiCongCu(f"`{khoa}` có {len(v)} mục, quá {toi_da} mục một lượt — chia thành nhiều lượt gọi.")
    return v


def _so_nguyen(doi_so: dict[str, Any], khoa: str, mac_dinh: int | None, toi_da: int) -> int | None:
    v = doi_so.get(khoa)
    v = mac_dinh if v is None else v  # ghi rõ là rỗng (null) thì coi như không ghi (K5, P4)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= toi_da:
        raise LoiCongCu(f"`{khoa}` phải là số nguyên từ 1 đến {toi_da}.")
    return v


def chia_trang(chu: str, co: int | None = None) -> list[str]:
    """Chia chữ thành các trang không quá `co` ký tự (mặc định TRAN_CHU), cắt ở cuối dòng; dòng dài hơn một trang thì
    cắt theo ký tự. Nối các trang lại (không thêm gì) ra đúng chữ ban đầu."""
    co = TRAN_CHU if co is None else co
    trang: list[str] = []
    dang = ""
    for dong in chu.splitlines(keepends=True):
        while len(dong) > co:
            if dang:
                trang.append(dang)
                dang = ""
            trang.append(dong[:co])
            dong = dong[co:]
        if len(dang) + len(dong) > co:
            trang.append(dang)
            dang = ""
        dang += dong
    if dang or not trang:
        trang.append(dang)
    return trang


def cong_cu_tim_dieu(kho: Any, doi_so: dict[str, Any], hom_nay: date | None = None) -> str:
    """Kết quả chính của công cụ tim_dieu: đúng chữ `tim_dieu.in_chu(kho.tim_nhieu(...))`, hoặc JSON của kết quả đó."""
    _chi_khoa(doi_so, ("cau_hoi", "tai_ngay", "so", "toi_da_moi_van_ban", "dang", "trang"))
    cau = _danh_sach(doi_so, "cau_hoi", tim_dieu.TOI_DA_CACH_HOI, '["câu hỏi gốc", "cách hỏi bằng thuật ngữ"]')
    ngay = _ngay(doi_so)
    so = _so_nguyen(doi_so, "so", tim_dieu.SO_KET_QUA, TRAN_SO_KET_QUA)
    toi_da = _so_nguyen(doi_so, "toi_da_moi_van_ban", None, TRAN_SO_KET_QUA)
    trang = _so_nguyen(doi_so, "trang", None, 10 ** 6)
    dang = doi_so.get("dang", "chu")
    if dang not in ("chu", "json"):
        raise LoiCongCu('`dang` chỉ nhận "chu" (mặc định) hoặc "json".')
    if trang is not None and dang != "json":
        raise LoiCongCu('`trang` chỉ dùng với dang="json".')
    try:
        kq = kho.tim_nhieu(cau, ngay, hom_nay, so, toi_da)
    except tim_dieu.LoiTimDieu as exc:
        raise LoiCongCu(f"Không tìm được: {exc}.") from None
    if trang is not None:
        return _trang_tim_dieu(kq, trang)
    chu = tim_dieu.in_chu(kq) if dang == "chu" else _json_gon(kq)
    if len(chu) > TRAN_TONG:
        goi_y = "ít cách hỏi hơn, `so` nhỏ hơn" + (', hoặc dang="chu" (gọn hơn json), hoặc đọc đủ từng trang '
                                                   '`trang`=1…n (dang="json", không mất Điều)' if dang == "json" else "")
        raise LoiCongCu(f"Kết quả dài {len(chu)} ký tự, quá trần {TRAN_TONG} của một lượt (không cắt bớt để khỏi mất "
                        f"Điều). Gọi lại với {goi_y}.")
    return chu


def _json_gon(kq: Any) -> str:
    return json.dumps(kq, ensure_ascii=False, separators=(",", ":"))


def chia_trang_tim_dieu(kq: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """Chia `ket_qua` của tim_dieu thành các lát liền nhau, theo thứ tự, mỗi trang (phần chung + lát + mục `trang`)
    vừa TRAN_TONG; không cắt bớt phần tử nào (kiểm toán 08, Gemini, 06/12/2026). Một phần tử tự nó quá trần thì báo lỗi."""
    vo = len(_json_gon({**kq, "ket_qua": [], "trang": {"trang": 10 ** 6, "so_trang": 10 ** 6, "so_ket_qua": 10 ** 6,
                                                    "tu": 10 ** 6, "den": 10 ** 6}}))
    cac, lat, dai = [], [], vo
    for i, r in enumerate(kq["ket_qua"]):
        n = len(_json_gon(r)) + 1
        if vo + n > TRAN_TONG:
            raise LoiCongCu(f"Kết quả thứ {i + 1} ({r.get('ma')}) dài {n} ký tự, một mình đã quá trần {TRAN_TONG} của "
                            f"một lượt (không cắt bớt) — dùng dang=\"chu\" hoặc tra_cuu nút đó.")
        if lat and dai + n > TRAN_TONG:
            cac.append(lat)
            lat, dai = [], vo
        lat.append(r)
        dai += n
    cac.append(lat)
    return cac


def _trang_tim_dieu(kq: dict[str, Any], trang: int) -> str:
    cac = chia_trang_tim_dieu(kq)
    if trang > len(cac):
        raise LoiCongCu(f"`trang` = {trang} vượt số trang ({len(cac)}).")
    tu = sum(len(x) for x in cac[:trang - 1])
    chu = _json_gon({**kq, "ket_qua": cac[trang - 1],
                 "trang": {"trang": trang, "so_trang": len(cac), "so_ket_qua": len(kq["ket_qua"]),
                           "tu": tu + 1, "den": tu + len(cac[trang - 1])}})
    assert len(chu) <= TRAN_TONG, len(chu)
    return chu


def _ap_tran(ket_qua: list[dict[str, Any]], cay: tra_cuu.CayNut, tran: int) -> None:
    """Giữ tổng chữ của một lượt trong `tran` ký tự mà không cắt ngầm: phần chữ không vừa bị bỏ khỏi kết quả và thay
    bằng mục `…_bi_luoc` nêu số ký tự và cách đọc (đọc theo trang thì luôn vừa: trang chỉ có chữ)."""
    con = tran
    for r in ket_qua:
        bg = r.get("ban_ghep")
        if not bg:
            continue
        ma, nv = r["nut"], bg["nguyen_van"]
        if len(nv) > con:
            so_trang = len(chia_trang(nv))
            del bg["nguyen_van"]
            bg["nguyen_van_bi_luoc"] = {
                "ly_do": "nguyên văn dài hơn trần một lượt" if len(nv) > TRAN_CHU else "không còn chỗ trong lượt này",
                "so_ky_tu": len(nv), "so_trang": so_trang,
                "cach_doc": f"gọi lại tra_cuu với ma_nut=[\"{ma}\"] và trang=1…{so_trang} (mỗi trang chỉ có chữ)"
                            + ("" if len(nv) > TRAN_CHU else ", hoặc gọi lại với ít mã nút hơn") + "; hoặc tra từng nút con",
                "nut_con": [{"nut": c, "so_ky_tu": len(cay.chu(c, True))} for c in cay.con.get(ma, [])] if len(nv) > TRAN_CHU else []}
        else:
            con -= len(nv)
        for s in bg["sua_doi_da_ap_dung"]:
            c = s.get("chu_nut_moi") or ""
            if len(c) > con:
                del s["chu_nut_moi"]
                s["chu_nut_moi_bi_luoc"] = {"so_ky_tu": len(c), "cach_doc": f"gọi lại tra_cuu với ma_nut=[\"{s['nut_moi']}\"]"}
            else:
                con -= len(c)


def _luoc_hang_nut_con(ket_qua: list[dict[str, Any]], cay: tra_cuu.CayNut) -> None:
    """Bậc lược thứ hai, chỉ dùng khi đã lược hết chữ mà lượt vẫn quá trần (nút lớn — Chương, Mục — gom hàng trăm hàng
    sửa đổi của nút con, như Chương IV Nghị định 31/2021 sau PĐX-2026-071): bỏ các hàng của NÚT CON khỏi `chi_tiet_hang`,
    `sua_doi_ap_dung`, `sua_doi_chua_hieu_luc`, `ban_ghep.sua_doi_da_ap_dung` và thay bằng mục `hang_nut_con_bi_luoc`
    nêu số hàng đã bỏ theo từng nút con trực tiếp và cách đọc đủ (tra từng nút con). Hàng của chính nút giữ nguyên;
    tình trạng nút đã tính trên đủ hàng nên không đổi."""
    for r in ket_qua:
        ma = r.get("nut")
        if not ma or not r.get("co_nut"):
            continue
        con = cay.con.get(ma, [])
        # mã Điều không mang tiền tố Chương, Mục (ND31-2021-CP::D27 nằm trong CH-IV::SEC-2): dò theo cây, không theo chữ
        thuoc: dict[str, str] = {}
        for c in con:
            ngan = [c]
            while ngan:
                n = ngan.pop()
                thuoc[n] = c
                ngan.extend(cay.con.get(n, []))

        def cua_con(nut: str) -> str | None:
            return thuoc.get(nut)

        dem: dict[str, int] = {}
        giu = []
        for h in r.get("chi_tiet_hang", []):
            c = cua_con(h["nut"]) if h["nut"] != ma else None
            if c is None:
                giu.append(h)
            else:
                dem[c] = dem.get(c, 0) + 1
        if not dem:
            continue
        r["chi_tiet_hang"] = giu
        for k in ("sua_doi_ap_dung", "sua_doi_chua_hieu_luc"):
            if isinstance(r.get(k), list):
                r[k] = [s for s in r[k] if cua_con(s.split("|", 1)[0]) is None or s.split("|", 1)[0] == ma]
        bg = r.get("ban_ghep")
        if bg and isinstance(bg.get("sua_doi_da_ap_dung"), list):
            bg["sua_doi_da_ap_dung"] = [s for s in bg["sua_doi_da_ap_dung"] if s.get("nut") == ma or cua_con(s.get("nut", "")) is None]
        r["hang_nut_con_bi_luoc"] = {
            "ly_do": "nút có quá nhiều hàng sửa đổi ở nút con, không vừa một lượt dù đã lược hết chữ",
            "so_hang": sum(dem.values()),
            "theo_nut_con": [{"nut": c, "so_hang": dem[c]} for c in con if c in dem],
            "cach_doc": "gọi lại tra_cuu với từng nút con trong theo_nut_con (mỗi nút con kèm đủ hàng sửa đổi của nó); "
                        "hàng của chính nút và tinh_trang_nut ở trên đã tính trên đủ mọi hàng"}


def _trang_chu(r: dict[str, Any], trang: int) -> dict[str, Any]:
    """Một trang nguyên văn của một nút dài: chỉ chữ và tình trạng; hàng sửa đổi, chữ nút sửa ở lượt gọi không có `trang`."""
    nv = r["ban_ghep"]["nguyen_van"]
    cac_trang = chia_trang(nv)
    if not 1 <= trang <= len(cac_trang):
        raise LoiCongCu(f"`trang` = {trang} không có: nguyên văn {r['nut']} có {len(cac_trang)} trang.")
    return {**{k: r[k] for k in ("nut", "ngay", "co_nut", "tinh_trang_van_ban", "tinh_trang_nut", "ly_do")},
            "nguyen_van_trang": {"trang": trang, "so_trang": len(cac_trang), "so_ky_tu_ca_nut": len(nv),
                                 "chu": cac_trang[trang - 1]},
            "ghi_chu": "trang chỉ có chữ nguyên văn; hàng sửa đổi và chữ của nút sửa: gọi tra_cuu không có `trang`"}


def _json(ngay: date, ket_qua: list[dict[str, Any]]) -> str:
    return json.dumps({"ngay": ngay.isoformat(), "ket_qua": ket_qua}, ensure_ascii=False, separators=(",", ":"))


def cong_cu_tra_cuu(kho: Any, doi_so: dict[str, Any], hom_nay: date | None = None) -> str:
    """Kết quả chính của công cụ tra_cuu: JSON {"ngay", "ket_qua": [kết quả `tra_cuu.tai_ngay` của từng mã]}."""
    _chi_khoa(doi_so, ("ma_nut", "tai_ngay", "kem_chu", "trang", "dang"))
    # cắt khoảng trắng hai đầu mã (K5, P5): «…::D252 » không được trông như một Điều không có trong kho
    ma = list(dict.fromkeys(m.strip() for m in _danh_sach(
        doi_so, "ma_nut", TRAN_MA_NUT, '["L31-2024-QH15::D252", "L31-2024-QH15::D79::K1"]')))
    ngay = _ngay(doi_so)
    kem_chu = doi_so.get("kem_chu", True)
    if not isinstance(kem_chu, bool):
        raise LoiCongCu("`kem_chu` phải là true hoặc false.")
    trang = _so_nguyen(doi_so, "trang", None, 10 ** 6)
    if trang is not None and (len(ma) != 1 or not kem_chu):
        raise LoiCongCu("`trang` chỉ dùng khi tra đúng một mã nút và có kèm chữ.")
    dang = doi_so.get("dang", "json")
    if dang not in ("json", "bang"):
        raise LoiCongCu('`dang` chỉ nhận "json" (mặc định) hoặc "bang".')
    if dang == "bang" and trang is not None:
        raise LoiCongCu('`trang` không dùng với dang="bang" (bảng không có chữ).')
    if kho.hang is None or kho.cac_the is None:
        raise LoiCongCu(f"Không tra được tình trạng hiệu lực vì thư viện (thẻ văn bản, bảng sửa đổi) không nạp được: "
                        f"{kho.loi_hieu_luc}. {KHONG_PHAI_KHONG_TIM_THAY}")
    if dang == "bang":  # C2: bảng căn cứ, không có chữ nên không cần trần chữ
        bang = (f"Bảng căn cứ tại ngày {ngay.isoformat()} (máy điền; không có chữ — đọc nguyên văn bằng tra_cuu "
                f"kèm chữ trước khi kết luận; cột «Vai trò» để trống):\n"
                + tra_cuu.bang_can_cu(tra_cuu.tra_nhieu(ma, ngay, kho.cay, kho.hang, kho.cac_the, hom_nay, False,
                                                        kho.rieng), kho.cay, kho.cac_the))
        if len(bang) > TRAN_TONG:
            raise LoiCongCu(f"Bảng dài {len(bang)} ký tự, quá trần {TRAN_TONG} của một lượt — chia danh sách mã nút.")
        return bang
    ket_qua = tra_cuu.tra_nhieu(ma, ngay, kho.cay, kho.hang, kho.cac_the, hom_nay, kem_chu, kho.rieng)
    if trang is not None:
        if "loi" in ket_qua[0]:
            raise LoiCongCu(f"{ma[0]}: {ket_qua[0]['loi']}")
        if not ket_qua[0].get("co_nut"):
            raise LoiCongCu(f"{ma[0]}: nút không có trong kho ngữ liệu nên không có trang chữ nào.")
        return _json(ngay, [_trang_chu(ket_qua[0], trang)])
    # Trần của lượt tính trên CẢ kết quả (chữ + hàng sửa đổi): nút có nhiều hàng sửa đổi thì phần dành cho chữ ít đi.
    du = json.dumps(ket_qua, ensure_ascii=False)
    khung = json.loads(du)
    _ap_tran(khung, kho.cay, 0)
    tran = min(TRAN_CHU, TRAN_TONG - len(_json(ngay, khung)))
    while True:
        thu = json.loads(du)
        _ap_tran(thu, kho.cay, max(tran, 0))
        chu = _json(ngay, thu)
        if len(chu) <= TRAN_TONG:
            return chu
        if tran <= 0:
            _luoc_hang_nut_con(thu, kho.cay)
            chu = _json(ngay, thu)
            if len(chu) <= TRAN_TONG:
                return chu
            raise LoiCongCu(f"Kết quả dài {len(chu)} ký tự, quá trần {TRAN_TONG} của một lượt dù đã lược hết chữ — chia "
                            "danh sách mã nút thành nhiều lượt gọi, hoặc tra từng nút con.")
        tran -= len(chu) - TRAN_TONG + 200


def cong_cu_kiem_tra_loi(kho: Any, doi_so: dict[str, Any], hom_nay: date | None = None) -> str:
    """Kết quả chính của công cụ kiem_tra_loi: JSON của `kiem_tra_loi.kiem` (cùng kết quả với dòng lệnh)."""
    _chi_khoa(doi_so, ("cau_tra_loi", "tai_ngay"))
    cau_tra_loi = doi_so.get("cau_tra_loi")
    if not isinstance(cau_tra_loi, str) or not cau_tra_loi.strip():
        raise LoiCongCu("Thiếu hoặc sai `cau_tra_loi`: cần chuỗi câu trả lời pháp lý viết theo khuôn cố định.")
    ngay = _ngay(doi_so) if doi_so.get("tai_ngay") is not None else None
    if kho.hang is None or kho.cac_the is None:
        raise LoiCongCu(f"Không kiểm được hiệu lực vì thư viện (thẻ văn bản, bảng sửa đổi) không nạp được: "
                        f"{kho.loi_hieu_luc}. {KHONG_PHAI_KHONG_TIM_THAY}")
    try:
        kq = kiem_tra_loi.kiem(cau_tra_loi, kho.cay, kho.hang, kho.cac_the, hom_nay, kho.rieng, tai_ngay=ngay)
    except kiem_tra_loi.LoiKhuon as exc:
        raise LoiCongCu(str(exc)) from None
    chu = _json_gon(kq)
    if len(chu) > TRAN_TONG:
        raise LoiCongCu(f"Kết quả kiểm dài {len(chu)} ký tự, quá trần {TRAN_TONG} của một lượt — rút gọn số lỗi hoặc "
                        "kiểm lại từng phần.")
    return chu


MO_TA_TIM_DIEU = (
    "Tìm Điều luật theo câu hỏi trong thư viện văn bản pháp luật trên máy (đất đai, đầu tư, nhà ở, kinh doanh bất động "
    "sản, xây dựng, quy hoạch, doanh nghiệp…): trả các Điều liên quan kèm tình trạng hiệu lực TẠI NGÀY `tai_ngay`, hàng "
    "sửa đổi (kể cả chưa có hiệu lực), Điều dẫn chiếu tới và được dẫn chiếu, văn bản hướng dẫn, cảnh báo văn bản chưa "
    "nạp. Dùng TRƯỚC khi trả lời mọi câu hỏi pháp lý, thay cho lệnh scripts/tim_dieu.py (cùng kết quả).\n"
    "- `tai_ngay` bắt buộc (YYYY-MM-DD): ngày cần biết quy định; hỏi về hiện nay thì ghi ngày hôm nay.\n"
    "- `cau_hoi`: danh sách 1–6 cách hỏi của CÙNG một câu hỏi, tìm một lượt và gộp. Lượt đầu không ra Điều trả lời "
    "trực tiếp thì gọi lại với câu gốc cộng ít nhất hai cách hỏi nữa: đổi lời thường sang thuật ngữ của văn bản, tách "
    "từng ý kèm tên luật của ý đó.\n"
    "Công cụ chỉ tìm theo chữ và xếp hạng, KHÔNG kết luận: đọc hết cảnh báo (dòng ⚠) và phần mở rộng, rồi đọc nguyên "
    "văn từng Điều dùng làm căn cứ bằng công cụ tra_cuu trước khi kết luận. Văn bản «chưa nạp vào kho ngữ liệu» → phần "
    "đó «Chưa đủ cơ sở». Kết quả LỖI (isError) không phải là «không tìm thấy»."
)
MO_TA_TRA_CUU = (
    "Đọc nguyên văn và tình trạng hiệu lực của một hoặc nhiều nút (Điều, khoản, điểm, Chương, Mục, Phụ lục) của văn "
    "bản pháp luật TẠI NGÀY `tai_ngay`, thay cho lệnh scripts/tra_cuu.py --chu (cùng kết quả), nhiều mã một lượt.\n"
    "- `ma_nut`: danh sách mã dạng <mã văn bản>::D<Điều>[::K<khoản>[::P-<điểm>]], ví dụ L31-2024-QH15::D252, "
    "L31-2024-QH15::D79::K1, ND96-2026-CP::D5::K2::P-a (lấy mã từ kết quả tim_dieu); tối đa 30 mã.\n"
    "- `tai_ngay` bắt buộc (YYYY-MM-DD).\n"
    "- `kem_chu` (mặc định true): kèm nguyên văn và chữ của các nút sửa đổi đã có hiệu lực (bản ghép khi tra).\n"
    "- `dang`: \"json\" (mặc định) hoặc \"bang\" — bảng căn cứ mỗi mã một dòng, không có chữ, cột «Vai trò» trống.\n"
    "Mỗi mã trả: co_nut, tinh_trang_van_ban, tinh_trang_nut (nguyên văn · đã sửa đổi · sửa một phần · đã bãi bỏ · có "
    "sửa đổi liên quan · văn bản chưa/hết hiệu lực · điều khoản chưa/hết hiệu lực theo ngày riêng · CHƯA ĐỦ CƠ SỞ), "
    "các hàng sửa đổi đã và chưa có hiệu lực, hiệu lực riêng của điều, khoản (`hieu_luc_rieng`), nhắc kiểm "
    "tra thẻ, ban_ghep. Chữ không bao giờ bị cắt ngầm: phần không vừa một lượt hiện thành mục `nguyen_van_bi_luoc` "
    "hoặc `chu_nut_moi_bi_luoc` (số ký tự, cách đọc) — phải đọc đủ bằng tham số `trang` (một mã, trang 1…n; mỗi "
    "trang chỉ có chữ) hoặc tra từng nút con trước khi kết luận. Nút lớn có quá nhiều hàng sửa đổi ở nút con thì "
    "các hàng đó hiện thành mục `hang_nut_con_bi_luoc` (số hàng theo từng nút con) — tra từng nút con để đọc đủ. Mã sai chỉ làm hỏng mục của mã đó (trường `loi`). co_nut=false hoặc CHƯA ĐỦ CƠ SỞ "
    "→ «Chưa đủ cơ sở» cho phần đó."
)
MO_TA_KIEM_TRA_LOI = (
    "Kiểm câu trả lời pháp lý viết theo khuôn Markdown cố định (### Trả lời pháp lý … #### Căn cứ … #### Còn thiếu … "
    "#### Người quyết định) đối chiếu trực tiếp với kho ngữ liệu và tình trạng hiệu lực trên máy, thay cho lệnh "
    "scripts/kiem_tra_loi.py (cùng kết quả). GỌI TRƯỚC KHI GỬI MỌI CÂU TRẢ LỜI PHÁP LÝ cho người dùng; nếu `hop_le` "
    "là false (`so_loi > 0`), PHẢI sửa hết mọi lỗi rồi gọi kiểm lại cho tới khi `hop_le: true` mới được gửi.\n"
    "- `cau_tra_loi` (bắt buộc): toàn bộ câu trả lời pháp lý theo khuôn cố định.\n"
    "- `tai_ngay` (tùy chọn, YYYY-MM-DD): ghi đè ngày kiểm hiệu lực; mặc định lấy theo dòng `**Tại ngày:** dd/mm/yyyy` "
    "trong câu trả lời.\n"
    "Kiểm 6 phép: K1 cấu trúc/thứ tự/ngày/thang giá trị; K2 mã nút có thật; K3 nhãn hiệu lực tại ngày khớp tra_cuu và "
    "chặn «Đủ cơ sở» chỉ dựa trên căn cứ hết/chưa hiệu lực hay bãi bỏ; K4 câu trích nguyên văn khớp nguyên văn hoặc "
    "nội dung sửa đổi đang hiệu lực; K5 không lấp khoảng trống; K6 mục Người quyết định để trống; kèm cảnh báo K22 "
    "khi thẻ văn bản quá 30 ngày chưa kiểm hiệu lực."
)
HUONG_DAN = (
    "Tra cứu văn bản pháp luật trong thư viện trên máy (không gọi mạng, chỉ đọc). Ba công cụ: tim_dieu (tìm Điều theo "
    "câu hỏi), tra_cuu (đọc nguyên văn và tình trạng hiệu lực từng nút), và kiem_tra_loi (kiểm câu trả lời theo khuôn "
    "cố định trước khi gửi — sửa hết lỗi rồi mới gửi). tim_dieu và tra_cuu BẮT BUỘC có `tai_ngay` (YYYY-MM-DD) — ngày "
    "cần biết quy định; máy chủ không tự lấy ngày hôm nay. Công cụ chỉ tìm theo chữ, không kết luận pháp lý: mọi kết "
    "luận phải dựa trên nguyên văn đọc bằng tra_cuu, kèm tình trạng hiệu lực tại ngày hỏi. Đọc hết các dòng ⚠ và "
    "«Ghi chú của máy chủ». Kết quả lỗi không phải là «không tìm thấy»."
)
CONG_CU: dict[str, dict[str, Any]] = {
    "tim_dieu": {
        "ham": cong_cu_tim_dieu,
        "khai": {
            "name": "tim_dieu", "title": "Tìm Điều theo câu hỏi (tại ngày)", "description": MO_TA_TIM_DIEU,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cau_hoi": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                "maxItems": tim_dieu.TOI_DA_CACH_HOI,
                                "description": "Câu hỏi gốc và các cách hỏi khác của cùng câu hỏi (tối đa 6)."},
                    "tai_ngay": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$",
                                 "description": "Ngày tra, dạng YYYY-MM-DD. Bắt buộc."},
                    "so": {"type": "integer", "minimum": 1, "maximum": TRAN_SO_KET_QUA,
                           "description": f"Số Điều tối đa của danh sách chính mỗi cách hỏi (mặc định {tim_dieu.SO_KET_QUA})."},
                    "toi_da_moi_van_ban": {"type": "integer", "minimum": 1, "maximum": TRAN_SO_KET_QUA,
                                           "description": "Trần cứng số Điều mỗi văn bản (mặc định 5, có nới cho Điều điểm cao)."},
                    "dang": {"type": "string", "enum": ["chu", "json"],
                             "description": 'Dạng kết quả: "chu" (mặc định, gọn) hoặc "json" (đủ mọi trường).'},
                    "trang": {"type": "integer", "minimum": 1,
                              "description": 'Chỉ với dang="json" khi một lượt quá trần: trang 1…n của ket_qua (ghép đủ).'},
                },
                "required": ["cau_hoi", "tai_ngay"], "additionalProperties": False},
        },
    },
    "tra_cuu": {
        "ham": cong_cu_tra_cuu,
        "khai": {
            "name": "tra_cuu", "title": "Đọc nguyên văn và tình trạng nút (tại ngày)", "description": MO_TA_TRA_CUU,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "ma_nut": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": TRAN_MA_NUT,
                               "description": "Mã nút, ví dụ L31-2024-QH15::D252 (tối đa 30)."},
                    "tai_ngay": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$",
                                 "description": "Ngày tra, dạng YYYY-MM-DD. Bắt buộc."},
                    "kem_chu": {"type": "boolean", "description": "Kèm nguyên văn và chữ nút sửa (mặc định true)."},
                    "trang": {"type": "integer", "minimum": 1,
                              "description": "Trang nguyên văn của MỘT nút dài (khi kết quả có nguyen_van_bi_luoc)."},
                    "dang": {"type": "string", "enum": ["json", "bang"],
                             "description": 'Dạng kết quả: "json" (mặc định) hoặc "bang" (bảng căn cứ, không có chữ).'},
                },
                "required": ["ma_nut", "tai_ngay"], "additionalProperties": False},
        },
    },
    "kiem_tra_loi": {
        "ham": cong_cu_kiem_tra_loi,
        "khai": {
            "name": "kiem_tra_loi", "title": "Kiểm câu trả lời pháp lý theo khuôn cố định",
            "description": MO_TA_KIEM_TRA_LOI,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cau_tra_loi": {"type": "string", "minLength": 1,
                                    "description": "Toàn bộ câu trả lời pháp lý theo khuôn Markdown cố định."},
                    "tai_ngay": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$",
                                 "description": "Tùy chọn ghi đè ngày tra (YYYY-MM-DD); mặc định lấy «Tại ngày» trong khuôn."},
                },
                "required": ["cau_tra_loi"], "additionalProperties": False},
        },
    },
}
for _c in CONG_CU.values():
    _c["khai"]["annotations"] = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                                 "openWorldHint": False}
    _c["khai"]["_meta"] = {"anthropic/alwaysLoad": True}


# ------------------------------------------------------------------ giao thức

class MayChu:
    """Khung JSON-RPC của máy chủ: nhận một dòng, trả một dòng (hoặc không trả gì với thông báo). Tách khỏi phần công
    cụ để khi thêm bản giao thức mới chỉ sửa ở đây."""

    def __init__(self, kho_song: KhoSong, hom_nay: Callable[[], date | None] | None = None, nap_truoc: bool = False):
        self.kho_song, self._hom_nay, self._nap_truoc = kho_song, hom_nay, nap_truoc
        self._da_nap_truoc = False

    # -- một dòng vào → một dòng ra
    def xu_ly_dong(self, dong: bytes) -> bytes | None:
        dong = dong.strip()
        if dong.startswith(_BOM):
            dong = dong[len(_BOM):].strip()
        if not dong:
            return None
        try:
            td = json.loads(dong.decode("utf-8"), parse_constant=_tu_choi_hang)
        except (UnicodeDecodeError, ValueError, RecursionError):  # K5, P3: lồng quá sâu, NaN/Infinity
            return self._dong(self._loi(None, PARSE_ERROR, "Parse error: mỗi dòng phải là một thông điệp JSON UTF-8"))
        tl = self.xu_ly(td)
        return None if tl is None else self._dong(tl)

    @staticmethod
    def _dong(tl: dict[str, Any]) -> bytes:
        try:
            return json.dumps(tl, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except UnicodeEncodeError:  # ký tự không ghi được UTF-8 (nửa cặp thay thế): gửi dạng \uXXXX
            return json.dumps(tl, ensure_ascii=True, separators=(",", ":")).encode("ascii")

    @staticmethod
    def _loi(ma_yc: Any, ma: int, thong_diep: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": ma_yc, "error": {"code": ma, "message": thong_diep}}

    def xu_ly(self, td: Any) -> dict[str, Any] | None:
        if not isinstance(td, dict):
            return self._loi(None, INVALID_REQUEST, "Invalid Request: cần một đối tượng JSON-RPC (không nhận lô)")
        phuong_thuc = td.get("method")
        if not isinstance(phuong_thuc, str):
            if "id" in td and ("result" in td or "error" in td):
                return None  # câu trả lời của máy khách cho một yêu cầu — máy chủ này không gửi yêu cầu nào
            return self._loi(None, INVALID_REQUEST, "Invalid Request: thiếu method")
        if "id" not in td:  # thông báo: không bao giờ trả lời, kể cả khi lỗi
            if phuong_thuc == "notifications/initialized":
                self._bat_nap_truoc()
            return None
        ma_yc = td["id"]
        if isinstance(ma_yc, bool) or not isinstance(ma_yc, (str, int, float)) or (
                isinstance(ma_yc, float) and (ma_yc != ma_yc or abs(ma_yc) == float("inf"))):
            return self._loi(None, INVALID_REQUEST, "Invalid Request: id phải là chuỗi hoặc số")
        tham_so = td.get("params")
        tham_so = {} if tham_so is None else tham_so
        try:
            if not isinstance(tham_so, dict):
                raise LoiGiaoThuc(INVALID_PARAMS, "Invalid params: params phải là một đối tượng")
            ket_qua = self._goi(phuong_thuc, tham_so)
        except LoiGiaoThuc as exc:
            return self._loi(ma_yc, exc.ma, str(exc))
        except Exception as exc:  # lỗi ngoài công cụ: báo cho máy khách, máy chủ vẫn sống
            nhat_ky(f"lỗi nội bộ ở {phuong_thuc}: {type(exc).__name__}: {exc}")
            return self._loi(ma_yc, INTERNAL_ERROR, f"Internal error: {type(exc).__name__}: {exc}")
        return {"jsonrpc": "2.0", "id": ma_yc, "result": ket_qua}

    def _goi(self, phuong_thuc: str, tham_so: dict[str, Any]) -> dict[str, Any]:
        if phuong_thuc == "initialize":
            hoi = tham_so.get("protocolVersion")
            self._bat_nap_truoc()
            return {"protocolVersion": hoi if hoi in GIAO_THUC else GIAO_THUC[0], "capabilities": {"tools": {}},
                    "serverInfo": {"name": TEN_MAY_CHU, "title": "Tra cứu văn bản pháp luật (thư viện trên máy)",
                                   "version": PHIEN_BAN},
                    "instructions": HUONG_DAN}
        if phuong_thuc == "ping":
            return {}
        if phuong_thuc == "tools/list":
            return {"tools": [c["khai"] for c in CONG_CU.values()]}
        if phuong_thuc == "tools/call":
            return self._goi_cong_cu(tham_so)
        raise LoiGiaoThuc(METHOD_NOT_FOUND, f"Method not found: {phuong_thuc}")

    def _goi_cong_cu(self, tham_so: dict[str, Any]) -> dict[str, Any]:
        ten = tham_so.get("name")
        if not isinstance(ten, str) or ten not in CONG_CU:
            raise LoiGiaoThuc(INVALID_PARAMS, f"Unknown tool: {ten!r} (có: {', '.join(CONG_CU)})")
        doi_so = tham_so.get("arguments", {})
        if not isinstance(doi_so, dict):
            raise LoiGiaoThuc(INVALID_PARAMS, "Invalid params: arguments phải là một đối tượng")
        try:
            kho, canh_bao, thong_tin = self.kho_song.lay()
            chinh = CONG_CU[ten]["ham"](kho, doi_so, self._hom_nay() if self._hom_nay else None)
        except LoiCongCu as exc:
            return self._ket_qua_loi(str(exc))
        except Exception as exc:  # lỗi không lường trước trong công cụ: mô hình phải thấy và không hiểu nhầm
            nhat_ky(f"lỗi trong công cụ {ten}: {type(exc).__name__}: {exc}")
            return self._ket_qua_loi(f"Công cụ {ten} hỏng — {type(exc).__name__}: {exc}. {KHONG_PHAI_KHONG_TIM_THAY}")
        return {"content": [{"type": "text", "text": ghi_chu_may_chu(canh_bao, thong_tin)},
                            {"type": "text", "text": chinh}], "isError": False}

    @staticmethod
    def _ket_qua_loi(chu: str) -> dict[str, Any]:
        chu = "LỖI: " + chu
        if len(chu) > TRAN_LOI:
            chu = chu[:TRAN_LOI] + f"… (lời báo lỗi dài {len(chu)} ký tự, đã rút gọn)"
        return {"content": [{"type": "text", "text": chu}], "isError": True}

    def _bat_nap_truoc(self) -> None:
        """Nạp chỉ mục ở luồng nền ngay khi máy khách bắt tay, để lượt gọi công cụ đầu không phải chờ; initialize và
        ping vẫn trả ngay."""
        if not self._nap_truoc or self._da_nap_truoc:
            return
        self._da_nap_truoc = True

        def nap() -> None:
            try:
                self.kho_song.lay()
            except Exception as exc:  # lượt gọi công cụ sau sẽ thử lại và báo lỗi cho mô hình
                nhat_ky(f"nạp trước chưa được: {type(exc).__name__}: {exc}")

        threading.Thread(target=nap, name="nap-truoc", daemon=True).start()


def ghi_chu_may_chu(canh_bao: list[str], thong_tin: dict[str, Any]) -> str:
    """Khối chữ đứng TRƯỚC kết quả chính: cảnh báo của máy chủ (dòng ⚠) và dấu của bản dữ liệu đang dùng."""
    dong = ["Ghi chú của máy chủ:"] + [f"⚠ {c}" for c in canh_bao]
    dau = f"Dữ liệu nạp lúc {thong_tin.get('luc_nap') or '?'}"
    if thong_tin.get("ngay_tra_dung"):
        dau += (f"; dẫn chiếu tới «Luật X» không số hiệu đã giải theo ngày dựng {thong_tin['ngay_tra_dung']} "
                "(«Dẫn chiếu tới», «Được dẫn chiếu» không tính lại theo tai_ngay)")
    return "\n".join(dong + [dau + "."])


def chay(vao: Any, ra: Any, may_chu: MayChu) -> int:
    """Vòng đọc–trả lời trên hai luồng byte. Hết đầu vào thì thoát 0; máy khách đóng ống giữa chừng cũng thoát êm."""
    while True:
        dong = vao.readline()
        if not dong:
            return 0
        tl = may_chu.xu_ly_dong(dong)
        if tl is None:
            continue
        try:
            ra.write(tl + b"\n")
            ra.flush()
        except OSError:
            return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Máy chủ MCP cục bộ (stdio): công cụ tim_dieu và tra_cuu")
    ap.add_argument("--goc", default=str(ROOT), help="thư mục gốc có data/ (mặc định: gốc mã nguồn)")
    a = ap.parse_args()
    ra = sys.stdout.buffer
    sys.stdout = sys.stderr  # đầu ra chuẩn chỉ dành cho thông điệp giao thức: mọi lệnh in lạc đi sang đầu ra lỗi
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    goc = Path(a.goc)
    kho_song = KhoSong(lambda: nap_that(goc), lambda: dau_vet_tep(goc), dau_vet_ma=dau_vet_ma)
    nhat_ky(f"khởi động {TEN_MAY_CHU} {PHIEN_BAN}, gốc {goc}")
    return chay(sys.stdin.buffer, ra, MayChu(kho_song, nap_truoc=True))


if __name__ == "__main__":
    sys.exit(main())
