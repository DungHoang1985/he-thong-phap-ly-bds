"""scripts/thu_vien.py
Đọc thư viện văn bản pháp luật của kho (KHO-02 mục 14): tìm gốc thư viện, đọc thẻ văn bản (YAML đầu tệp
ghi chú), tìm tệp gốc của một văn bản. Đường ống đọc tệp gốc từ thư viện, không giữ bản riêng.

Gốc thư viện, theo thứ tự ưu tiên:
  1. biến môi trường THU_VIEN_VBPL (máy khác máy anh Dũng, ví dụ chỗ làm việc của Claude);
  2. khóa `thu_vien.duong_dan` trong data/config/ingest_rules.json (máy anh Dũng: D:/CLAUDE/van-ban-phap-luat).
Thẻ bổ sung (bản xem trước của phiếu chưa thực hiện) đọc từ `thu_vien.them` (danh sách thư mục, đường dẫn
tương đối tính từ gốc mã nguồn). Một doc_id xuất hiện ở hai nơi là lỗi.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = PROJECT_ROOT / "data" / "config" / "ingest_rules.json"
BIEN_MOI_TRUONG = "THU_VIEN_VBPL"
TEP_GOC = "original.docx"
NHOM = ("1-qppl", "2-van-ban-ap-dung", "3-huong-dan-giai-dap")
# Ngoại lệ số phần bản chuyển đổi (KHO-02 mục 14, PĐX-2026-068): thư mục văn bản → tệp gốc không có bản chuyển
# đổi, không tính vào phép so số phần. Chỉ thêm qua phiếu quy chế.
NGOAI_LE_SO_PHAN = {"03-2021-TT-BKHDT": frozenset({"original.3.pdf"})}
# Trường bắt buộc của thẻ văn bản theo KHO-02 mục 14 (du_kien* không bắt buộc).
TRUONG_BAT_BUOC = (
    "so_hieu", "ten", "loai", "co_quan", "doc_id", "ngay_ban_hanh", "ngay_hieu_luc", "ngay_het_hieu_luc",
    "tinh_trang", "thu_bac", "nhom", "chu_de_chinh", "chu_de_phu", "dia_gioi", "sua_doi", "bi_sua_doi_boi",
    "thay_the", "bi_thay_the_boi", "huong_dan", "duoc_huong_dan_boi", "nguon_tep", "bac_nguon", "sha256",
    "ngay_kiem_tra", "nguoi_duyet", "so_phieu",
)
TINH_TRANG = ("chưa hiệu lực", "còn hiệu lực", "hết hiệu lực một phần", "hết hiệu lực")
_RE_FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


class LoiThuVien(Exception):
    """Thư viện không tìm thấy hoặc thẻ sai."""


def doc_quy_tac(rules_path: Path = RULES_PATH) -> dict[str, Any]:
    with open(rules_path, "r", encoding="utf-8") as f:
        return json.load(f)


def cau_hinh(rules: dict[str, Any] | None = None) -> dict[str, Any]:
    rules = rules if rules is not None else doc_quy_tac()
    tv = rules.get("thu_vien")
    if not isinstance(tv, dict) or not tv.get("duong_dan"):
        raise LoiThuVien("ingest_rules.json thiếu khóa thu_vien.duong_dan (đường ống đọc văn bản từ thư viện)")
    return tv


def goc_thu_vien(rules: dict[str, Any] | None = None, env: dict[str, str] | None = None) -> Path:
    """Gốc thư viện: biến môi trường THU_VIEN_VBPL, rồi ingest_rules.json. Phải là thư mục có thật."""
    env = os.environ if env is None else env
    tv = cau_hinh(rules)
    duong_dan = env.get(BIEN_MOI_TRUONG) or tv["duong_dan"]
    goc = Path(duong_dan)
    if not goc.is_dir():
        raise LoiThuVien(f"Không thấy thư viện văn bản pháp luật tại {goc} (đặt {BIEN_MOI_TRUONG} nếu ở máy khác)")
    return goc


def goc_bo_sung(rules: dict[str, Any] | None = None, project_root: Path = PROJECT_ROOT) -> list[Path]:
    """Thư mục thẻ bổ sung (bản xem trước phiếu): `thu_vien.them`, tương đối tính từ gốc mã nguồn."""
    tv = cau_hinh(rules)
    ra: list[Path] = []
    for x in tv.get("them") or []:
        p = Path(x)
        p = p if p.is_absolute() else (project_root / p)
        if not p.is_dir():
            raise LoiThuVien(f"Thư mục thẻ bổ sung không tồn tại: {p}")
        ra.append(p)
    return ra


def doc_the(tep: Path) -> dict[str, Any]:
    """Đọc thẻ văn bản (YAML phẳng đầu tệp ghi chú). Trả về dict có thêm `_tep` (đường dẫn ghi chú)."""
    van_ban = tep.read_text(encoding="utf-8-sig")
    m = _RE_FRONTMATTER.match(van_ban)
    if not m:
        raise LoiThuVien(f"Thiếu khối YAML đầu tệp: {tep}")
    try:
        the = yaml.safe_load(m.group(1))
    except yaml.YAMLError as exc:
        raise LoiThuVien(f"YAML lỗi trong {tep}: {exc}") from exc
    if not isinstance(the, dict):
        raise LoiThuVien(f"Thẻ không phải bảng khóa–giá trị: {tep}")
    the = {k: ("" if v is None else v) for k, v in the.items()}
    the["_tep"] = tep
    return the


def tim_tep_the(goc: Path) -> list[Path]:
    """Ghi chú mang thẻ: <goc>/<chu-de>/<nhom>/<so-nam-ky-hieu>/<so-nam-ky-hieu>.md"""
    ra: list[Path] = []
    for chu_de in sorted(p for p in goc.iterdir() if p.is_dir() and not p.name.startswith(("_", ".", "chu-de"))):
        for nhom in sorted(p for p in chu_de.iterdir() if p.is_dir() and p.name in NHOM):
            for tm in sorted(p for p in nhom.iterdir() if p.is_dir()):
                tep = tm / f"{tm.name}.md"
                if tep.is_file():
                    ra.append(tep)
    return ra


def kiem_the(the: dict[str, Any]) -> list[str]:
    """Lỗi hình thức của một thẻ (không kiểm nội dung pháp lý)."""
    loi: list[str] = []
    for k in TRUONG_BAT_BUOC:
        if k not in the:
            loi.append(f"thiếu trường {k}")
    for k in ("so_hieu", "ten", "loai", "co_quan", "doc_id", "nhom", "chu_de_chinh", "dia_gioi"):
        if k in the and not str(the[k]).strip():
            loi.append(f"trường {k} rỗng")
    for k in ("sua_doi", "bi_sua_doi_boi", "thay_the", "bi_thay_the_boi", "huong_dan", "duoc_huong_dan_boi", "chu_de_phu"):
        if k in the and not isinstance(the[k], list):
            loi.append(f"trường {k} phải là danh sách")
    if the.get("nhom") and the["nhom"] not in NHOM:
        loi.append(f"nhom không hợp lệ: {the['nhom']!r}")
    if the.get("tinh_trang") and the["tinh_trang"] not in TINH_TRANG:
        loi.append(f"tinh_trang không hợp lệ: {the['tinh_trang']!r}")
    for k in ("ngay_ban_hanh", "ngay_hieu_luc", "ngay_het_hieu_luc", "ngay_kiem_tra"):
        v = str(the.get(k, "")).strip()
        if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            loi.append(f"{k} không theo YYYY-MM-DD: {v!r}")
    tep = the.get("_tep")
    if tep is not None:
        tm = Path(tep).parent
        if Path(tep).stem != tm.name:
            loi.append(f"tên ghi chú {Path(tep).name} khác tên thư mục {tm.name}")
        if the.get("nhom") and tm.parent.name != the["nhom"]:
            loi.append(f"nhom {the['nhom']!r} khác thư mục {tm.parent.name!r}")
        if the.get("chu_de_chinh") and tm.parent.parent.name != the["chu_de_chinh"]:
            loi.append(f"chu_de_chinh {the['chu_de_chinh']!r} khác thư mục {tm.parent.parent.name!r}")
    return loi


def doc_tat_ca_the(rules: dict[str, Any] | None = None, env: dict[str, str] | None = None,
                   goc: Path | None = None, them: list[Path] | None = None) -> dict[str, dict[str, Any]]:
    """Mọi thẻ của thư viện (và thư mục bổ sung) theo doc_id. Trùng doc_id → lỗi."""
    rules = rules if rules is not None else doc_quy_tac()
    goc = goc or goc_thu_vien(rules, env)
    them = goc_bo_sung(rules) if them is None else them
    ra: dict[str, dict[str, Any]] = {}
    for g in [goc, *them]:
        for tep in tim_tep_the(g):
            the = doc_the(tep)
            loi = kiem_the(the)
            if loi:
                raise LoiThuVien(f"Thẻ {tep} sai: " + "; ".join(loi))
            did = str(the["doc_id"])
            if did in ra:
                raise LoiThuVien(f"doc_id {did} có ở hai nơi: {ra[did]['_tep']} và {tep}")
            ra[did] = the
    if not ra:
        raise LoiThuVien(f"Thư viện {goc} không có thẻ văn bản nào")
    return ra


def tep_goc_cua(the: dict[str, Any]) -> Path:
    """Tệp gốc original.docx nằm cùng thư mục ghi chú."""
    return Path(the["_tep"]).parent / TEP_GOC


def co_tep_goc(the: dict[str, Any]) -> bool:
    return tep_goc_cua(the).is_file()


def _cac_phan(thu_muc: Path, ten: str, duoi: str) -> list[Path]:
    """<ten><duoi> nếu có, không thì <ten>.1<duoi>, <ten>.2<duoi>… theo số phần."""
    don = thu_muc / f"{ten}{duoi}"
    if don.is_file():
        return [don]
    phan = [(int(m.group(1)), p) for p in thu_muc.iterdir()
            if (m := re.fullmatch(re.escape(ten) + r"\.(\d+)" + re.escape(duoi), p.name))]
    return [p for _, p in sorted(phan)]


def tep_may_doc(the: dict[str, Any]) -> list[Path]:
    """Các tệp .docx đường ống đọc, đúng thứ tự phần: bản chuyển đổi nếu có (00-QUY-CHE mục 14), không thì tệp gốc .docx.
    Không đủ phần so với tệp gốc → LoiThuVien: văn bản thiếu phần không được nạp."""
    thu_muc = Path(the["_tep"]).parent
    tep = _cac_phan(thu_muc, "ban-chuyen-doi", ".docx") or _cac_phan(thu_muc, "original", ".docx")
    bo_qua = NGOAI_LE_SO_PHAN.get(thu_muc.name, frozenset())
    so_goc = len([p for p in thu_muc.glob("original.*") if p.name not in bo_qua])
    if tep and len(tep) != so_goc:
        raise LoiThuVien(f"{thu_muc.name}: {len(tep)} tệp máy đọc được nhưng {so_goc} tệp gốc")
    return tep


def bam_cac_phan(the: dict[str, Any]) -> dict[str, str]:
    """Bảng tên tệp → mã băm theo trường sha256_cac_phan của thẻ ("tệp:mã băm")."""
    return dict(str(x).rsplit(":", 1) for x in the.get("sha256_cac_phan") or [])


def tep_doc_cua_the(the: dict[str, Any]) -> list[dict[str, str]]:
    """[{tep, sha256}] của các tệp đường ống đọc. Tệp không có mã băm trong thẻ → LoiThuVien."""
    bam = bam_cac_phan(the)
    if the.get("sha256"):
        bam.setdefault(TEP_GOC, str(the["sha256"]))
    ra = []
    for p in tep_may_doc(the):
        if p.name not in bam:
            raise LoiThuVien(f"Thẻ {the.get('doc_id')} thiếu mã băm tệp {p.name} (sha256_cac_phan)")
        ra.append({"tep": p.name, "sha256": bam[p.name].lower()})
    return ra


def tep_mang_sha256(the: dict[str, Any]) -> Path | None:
    """Tệp mà trường sha256 của thẻ khóa: tệp gốc (phần đầu nếu nhiều phần)."""
    goc = sorted(Path(the["_tep"]).parent.glob("original.*"))
    return goc[0] if goc else None


def tep_doc_theo_meta(doc_id: str, meta: dict[str, Any], source_dir: Path | None = None,
                      cac_the: dict[str, dict[str, Any]] | None = None) -> list[tuple[Path, str]]:
    """(đường dẫn, sha256) các tệp đường ống đọc cho một văn bản trong metadata.json.
    source_dir: đọc <source_dir>/<doc_id>/ thay cho thư viện (kiểm thử với bản sao tạm)."""
    if "tep_doc" not in meta:
        tep = source_dir / doc_id / TEP_GOC if source_dir is not None else tep_goc_theo_doc_id(doc_id, cac_the=cac_the)
        return [(tep, str(meta.get("sha256", "")))]
    if source_dir is not None:
        thu_muc = source_dir / doc_id
    else:
        cac_the = cac_the if cac_the is not None else doc_tat_ca_the()
        if doc_id not in cac_the:
            raise LoiThuVien(f"Thư viện không có thẻ văn bản {doc_id}")
        thu_muc = Path(cac_the[doc_id]["_tep"]).parent
    return [(thu_muc / x["tep"], x["sha256"]) for x in meta["tep_doc"]]


def tep_goc_theo_doc_id(doc_id: str, rules: dict[str, Any] | None = None,
                        cac_the: dict[str, dict[str, Any]] | None = None) -> Path:
    """Tệp gốc của một văn bản trong thư viện theo doc_id. Thiếu thẻ hoặc thiếu tệp → LoiThuVien."""
    cac_the = cac_the if cac_the is not None else doc_tat_ca_the(rules)
    if doc_id not in cac_the:
        raise LoiThuVien(f"Thư viện không có thẻ văn bản {doc_id}")
    tep = tep_goc_cua(cac_the[doc_id])
    if not tep.is_file():
        raise LoiThuVien(f"Thư viện không có tệp gốc {tep} cho {doc_id}")
    return tep


def duong_dan_tuong_doi(tep: Path, rules: dict[str, Any] | None = None) -> str:
    """Đường dẫn tệp tính từ gốc thư viện (ghi vào báo cáo, metadata), dạng posix."""
    goc = goc_thu_vien(rules)
    try:
        return tep.resolve().relative_to(goc.resolve()).as_posix()
    except ValueError:
        return tep.as_posix()
