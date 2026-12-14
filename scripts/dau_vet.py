"""scripts/dau_vet.py
Dấu vết của một phiếu phân tích GĐ3 (K3 của kế hoạch G3A mục 3, mục 8 điều kiện 3), in JSON. Khi lập phiếu, máy ghi
lại «dấu vết» của mọi thứ phiếu dựa vào, để sau này so lại và biết căn cứ đã đổi chưa (QT-08 «cần xem lại»):

  commit, cay_sach  trạng thái Git của mã nguồn lúc lập (cây bẩn thì kết quả có thể không tái tạo được).
  ngay_hoi          ngày hỏi của phiếu (chuỗi ISO).
  so_tay            phiên bản Sổ tay AI áp dụng.
  can_cu            mỗi chuỗi chứa "::" trong phiếu (mã nút): sha256 của tra_cuu.tai_ngay(..., kem_chu=True) tại
                    ngày hỏi, đã BỎ các khóa phụ thuộc ngày chạy (KHOA_PHU_THUOC_NGAY_CHAY); nút không có thật →
                    sha256 của "KHONG_CO_NUT".
  ho_so             mỗi mã hồ sơ gốc HS-X: sha256 nội dung tệp; không có tệp → sha256 của "KHONG_CO_TEP".
  ban_do            mỗi mã bản đồ gốc BD-X: phien_ban (khóa `phien_ban` của YAML) và sha256 nội dung tệp.

so_sanh(cu, moi) liệt kê từng phần lệch (can_cu, ho_so, ban_do, so_tay, thieu, them); không so commit, cay_sach
(phiếu kiểm tự cảnh báo cây bẩn).

Dùng:
  python scripts/dau_vet.py phieu.yaml [--tep HS-X=duong/dan.yaml ...] [--so-tay 1.3]
Không ghi --tep cho mã nào thì máy tự tìm tệp YAML trong du-lieu-gd3/ có khóa `ma` bằng mã đó.
Mã thoát: 0 đã in dấu vết, 2 không đọc được phiếu hoặc dữ liệu.
"""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hieu_luc_rieng
import luoc_do_gd3
import tra_cuu

ROOT = Path(__file__).resolve().parent.parent
THU_MUC_GD3 = ROOT / "du-lieu-gd3"
SO_TAY_HIEN_HANH = luoc_do_gd3.PHIEN_BAN_SO_TAY   # một nguồn: luoc_do_gd3
KHOA_DAU_VET = "dau_vet"
KHONG_CO_NUT = "KHONG_CO_NUT"
KHONG_CO_TEP = "KHONG_CO_TEP"
# Khóa của kết quả tra_cuu.tai_ngay phụ thuộc ngày chạy, không phụ thuộc căn cứ: nhac_kiem_tra tính theo hom_nay và
# ngay_kiem_tra của thẻ (thẻ kiểm lại hay chạy muộn hơn 30 ngày là đổi chữ nhắc dù nội dung căn cứ không đổi).
KHOA_PHU_THUOC_NGAY_CHAY = ("nhac_kiem_tra",)
RE_MA_GD3 = re.compile(r"^(HS|BD)-[A-Z][A-Z0-9]{1,15}(-[A-Z]+\d{3,})?$")
PHAN = ("can_cu", "ho_so", "ban_do", "so_tay", "thieu", "them")


class LoiDauVet(Exception):
    pass


def sha256_chu(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _cac_chuoi(x: Any):
    """Mọi chuỗi giá trị trong phiếu (đệ quy bảng, danh sách), bỏ nhánh khóa dau_vet ở mọi cấp."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k != KHOA_DAU_VET:
                yield from _cac_chuoi(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _cac_chuoi(v)
    elif isinstance(x, str):
        yield x


def thu_can_cu(phieu: dict[str, Any]) -> list[str]:
    """Mọi chuỗi chứa "::" ở bất kỳ đâu trong phiếu (trừ nhánh dau_vet), sắp xếp, không trùng."""
    return sorted({s.strip() for s in _cac_chuoi(phieu) if "::" in s and s.strip()})


def _goc_gd3(s: str) -> str | None:
    """Phần gốc HS-X / BD-X của một mã GĐ3 (HS-GDM01-TL001 → HS-GDM01); không khớp dạng → None."""
    m = RE_MA_GD3.match(s.strip())
    if not m:
        return None
    return "-".join(s.strip().split("-")[:2])


def thu_ma_gd3(phieu: dict[str, Any]) -> dict[str, list[str]]:
    """{"ho_so": [HS-X], "ban_do": [BD-X]} từ trường ho_so của phiếu (chuỗi hoặc danh sách) và mọi chuỗi khớp dạng mã
    GĐ3 trong phiếu (trừ nhánh dau_vet)."""
    gom: dict[str, set[str]] = {"HS": set(), "BD": set()}
    truong = phieu.get("ho_so")
    for s in ([truong] if isinstance(truong, str) else truong if isinstance(truong, list) else []):
        if isinstance(s, str) and s.strip():
            g = _goc_gd3(s) or s.strip()
            gom["BD" if g.startswith("BD-") else "HS"].add(g)
    for s in _cac_chuoi(phieu):
        g = _goc_gd3(s)
        if g:
            gom[g[:2]].add(g)
    return {"ho_so": sorted(gom["HS"]), "ban_do": sorted(gom["BD"])}


def _ngay_iso(v: Any) -> str:
    if isinstance(v, date):
        return v.isoformat()
    try:
        return date.fromisoformat(str(v or "").strip()).isoformat()
    except ValueError:
        raise LoiDauVet(f"phiếu thiếu hoặc sai ngay_hoi (YYYY-MM-DD): {v!r}") from None


def bam_can_cu(ma: str, ngay_hoi: str, cay: tra_cuu.CayNut, hang: list[dict[str, Any]],
               cac_the: dict[str, dict[str, Any]], rieng: dict[str, dict[str, Any]] | None = None) -> str:
    """sha256 của tình trạng và chữ của một nút tại ngày hỏi. hom_nay cố định bằng ngày hỏi (không lấy ngày chạy) và
    bỏ các khóa KHOA_PHU_THUOC_NGAY_CHAY trước khi băm."""
    if not cay.co(ma):
        return sha256_chu(KHONG_CO_NUT)
    x = date.fromisoformat(ngay_hoi)
    r = tra_cuu.tai_ngay(ma, x, cay, hang, cac_the, hom_nay=x, kem_chu=True, rieng=rieng)
    r = {k: v for k, v in r.items() if k not in KHOA_PHU_THUOC_NGAY_CHAY}
    return sha256_chu(json.dumps(r, sort_keys=True, ensure_ascii=False, default=str))


def _bam_tep(tep: Path | None) -> str:
    if tep is None or not Path(tep).is_file():
        return sha256_chu(KHONG_CO_TEP)
    # Chuẩn hóa xuống dòng CRLF → LF: Git đổi kiểu xuống dòng khi lấy ra không được làm lệch dấu vết giả.
    return hashlib.sha256(Path(tep).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _phien_ban(tep: Path | None) -> str:
    if tep is None or not Path(tep).is_file():
        return ""
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise LoiDauVet(f"không đọc được bản đồ {tep}: {exc}") from None
    return str(d.get("phien_ban") or "") if isinstance(d, dict) else ""


def nut_trong_dieu_kien(phieu: dict[str, Any], tep_theo_ma: dict[str, Path]) -> list[str]:
    """Mã nút luật nằm trong các điều kiện bản đồ (BD-…-DKN…) mà phiếu dẫn (can_cu, tham_chieu của điều kiện) — để
    luật sửa trong kho mà tệp bản đồ không đổi vẫn bị P8 báo «cần xem lại» (phản biện 14/12)."""
    dan = {x for x in _cac_chuoi(phieu) if RE_DKN.fullmatch(x)}
    ra: set[str] = set()
    for goc in {x.rsplit("-", 1)[0] for x in dan}:
        tep = tep_theo_ma.get(goc)
        if tep is None or not Path(tep).is_file():
            continue
        try:
            bd = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise LoiDauVet(f"không đọc được bản đồ {tep}: {exc}") from None
        for dk in (bd or {}).get("dieu_kien") or []:
            if isinstance(dk, dict) and dk.get("ma") in dan:
                for n in list(dk.get("can_cu") or []) + list(dk.get("tham_chieu") or []):
                    if isinstance(n, str) and "::" in n:
                        ra.add(n)
    return sorted(ra)


def _cac_chuoi(d: Any) -> list[str]:
    if isinstance(d, dict):
        return [x for k, v in d.items() if k != KHOA_DAU_VET for x in _cac_chuoi(v)]
    if isinstance(d, list):
        return [x for v in d for x in _cac_chuoi(v)]
    return [d] if isinstance(d, str) else []


RE_DKN = re.compile(r"^BD-[A-Z][A-Z0-9]{1,15}-DKN[0-9]{3,}$")


def lap(phieu: dict[str, Any], cay: tra_cuu.CayNut, hang: list[dict[str, Any]], cac_the: dict[str, dict[str, Any]],
        rieng: dict[str, dict[str, Any]] | None, tep_theo_ma: dict[str, Path], hien_trang_git: dict[str, Any],
        phien_ban_so_tay: str) -> dict[str, Any]:
    """Lập dấu vết của phiếu (xem đầu tệp). `ho_so` của phiếu rỗng → danh sách ho_so rỗng."""
    if not isinstance(phieu, dict):
        raise LoiDauVet("phiếu phải là một bảng khóa – giá trị")
    ngay_hoi = _ngay_iso(phieu.get("ngay_hoi"))
    ma_gd3 = thu_ma_gd3(phieu)
    return {
        "ngay_hoi": ngay_hoi,
        "commit": str(hien_trang_git.get("commit") or ""),
        "cay_sach": bool(hien_trang_git.get("cay_sach")),
        "so_tay": str(phien_ban_so_tay),
        "can_cu": [{"nut": m, "sha256": bam_can_cu(m, ngay_hoi, cay, hang, cac_the, rieng)}
                   for m in sorted(set(thu_can_cu(phieu)) | set(nut_trong_dieu_kien(phieu, tep_theo_ma)))],
        "ho_so": [{"ma": m, "sha256": _bam_tep(tep_theo_ma.get(m))} for m in ma_gd3["ho_so"]],
        "ban_do": [{"ma": m, "phien_ban": _phien_ban(tep_theo_ma.get(m)), "sha256": _bam_tep(tep_theo_ma.get(m))}
                   for m in ma_gd3["ban_do"]],
    }


def _theo_khoa(ds: Any, khoa: str) -> dict[str, dict[str, Any]]:
    return {str(x[khoa]): x for x in (ds if isinstance(ds, list) else []) if isinstance(x, dict) and khoa in x}


def so_sanh(cu: dict[str, Any], moi: dict[str, Any]) -> list[dict[str, str]]:
    """Mỗi phần lệch giữa dấu vết cũ và mới một mục {phan, ma, noi_dung}; không lệch → []. Không so commit, cay_sach.
    Mục có ở cũ mà mới không có → "thieu"; có ở mới mà cũ không có → "them" (căn cứ, hồ sơ, bản đồ)."""
    cu = cu if isinstance(cu, dict) else {}
    moi = moi if isinstance(moi, dict) else {}
    ra: list[dict[str, str]] = []
    if str(cu.get("so_tay", "")) != str(moi.get("so_tay", "")):
        ra.append({"phan": "so_tay", "ma": "so_tay",
                   "noi_dung": f"phiên bản Sổ tay đổi: {cu.get('so_tay')!r} → {moi.get('so_tay')!r}"})
    for phan, khoa, ten in (("can_cu", "nut", "căn cứ"), ("ho_so", "ma", "hồ sơ"), ("ban_do", "ma", "bản đồ")):
        a, b = _theo_khoa(cu.get(phan), khoa), _theo_khoa(moi.get(phan), khoa)
        for m in sorted(set(a) | set(b)):
            if m not in b:
                ra.append({"phan": "thieu", "ma": m, "noi_dung": f"{ten} {m} có ở dấu vết cũ, dấu vết mới không có"})
            elif m not in a:
                ra.append({"phan": "them", "ma": m, "noi_dung": f"{ten} {m} có ở dấu vết mới, dấu vết cũ không có"})
            else:
                doi = []
                if phan == "ban_do" and str(a[m].get("phien_ban", "")) != str(b[m].get("phien_ban", "")):
                    doi.append(f"phiên bản {a[m].get('phien_ban')!r} → {b[m].get('phien_ban')!r}")
                if a[m].get("sha256") != b[m].get("sha256"):
                    doi.append("nội dung đổi (sha256 lệch)")
                if doi:
                    ra.append({"phan": phan, "ma": m,
                               "noi_dung": f"{ten} {m}: " + "; ".join(doi) + " — cần xem lại (QT-08)"})
    return ra


def hien_trang_git(goc: Path) -> dict[str, Any]:
    """{"commit": HEAD, "cay_sach": git status --porcelain rỗng}; không có Git hoặc không phải kho Git → ("", False)."""
    try:
        head = subprocess.run(["git", "-C", str(goc), "rev-parse", "HEAD"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
        st = subprocess.run(["git", "-C", str(goc), "status", "--porcelain"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return {"commit": "", "cay_sach": False}
    if head.returncode != 0 or st.returncode != 0:
        return {"commit": "", "cay_sach": False}
    return {"commit": head.stdout.strip(), "cay_sach": st.stdout.strip() == ""}


def tim_tep(cac_ma: list[str], thu_muc: Path = THU_MUC_GD3) -> dict[str, Path]:
    """Tệp YAML trong thu_muc có khóa `ma` bằng một mã cần tìm. Tệp không đọc được bị bỏ qua (báo ở đầu ra lỗi);
    hai tệp cùng mã → LoiDauVet."""
    can = set(cac_ma)
    ra: dict[str, Path] = {}
    if not can or not Path(thu_muc).is_dir():
        return ra
    for tep in sorted(Path(thu_muc).rglob("*.y*ml")):
        try:
            d = yaml.safe_load(tep.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
            print(f"bỏ qua tệp không đọc được {tep}: {exc}", file=sys.stderr)
            continue
        ma = str(d.get("ma") or "") if isinstance(d, dict) else ""
        if ma in can:
            if ma in ra:
                raise LoiDauVet(f"mã {ma} có ở hai tệp: {ra[ma]} và {tep}")
            ra[ma] = tep
    return ra


def doc_phieu(tep: Path) -> dict[str, Any]:
    try:
        d = yaml.safe_load(Path(tep).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise LoiDauVet(f"không đọc được phiếu {tep}: {exc}") from None
    if not isinstance(d, dict):
        raise LoiDauVet("phiếu phải là một bảng khóa – giá trị")
    return d


def _doc_tep_tham_so(cac: list[str]) -> dict[str, Path]:
    ra: dict[str, Path] = {}
    for s in cac:
        ma, dau, duong = s.partition("=")
        if not dau or not ma.strip() or not duong.strip():
            raise LoiDauVet(f"--tep phải có dạng MA=duong_dan: {s!r}")
        ra[ma.strip()] = Path(duong.strip())
    return ra


def main() -> int:
    for luong in (sys.stdout, sys.stderr):
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Lập dấu vết căn cứ, hồ sơ, bản đồ của một phiếu phân tích (in JSON)")
    ap.add_argument("phieu")
    ap.add_argument("--tep", action="append", default=[], help="MA=duong_dan: tệp của mã hồ sơ, bản đồ (lặp được)")
    ap.add_argument("--so-tay", default=SO_TAY_HIEN_HANH, help=f"phiên bản Sổ tay (mặc định {SO_TAY_HIEN_HANH})")
    a = ap.parse_args()
    try:
        phieu = doc_phieu(Path(a.phieu))
        tep = _doc_tep_tham_so(a.tep)
        ma_gd3 = thu_ma_gd3(phieu)
        thieu = [m for m in ma_gd3["ho_so"] + ma_gd3["ban_do"] if m not in tep]
        tep.update(tim_tep(thieu))
        goc = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
        cay, hang, cac_the = tra_cuu.nap_mac_dinh(goc)
        kq = lap(phieu, cay, hang, cac_the, hieu_luc_rieng.nap_mac_dinh(goc, cac_the), tep, hien_trang_git(ROOT),
                 a.so_tay)
    except (LoiDauVet, tra_cuu.LoiTraCuu, hieu_luc_rieng.LoiHieuLucRieng, ValueError, OSError) as exc:
        print(json.dumps({"loi": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(kq, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
