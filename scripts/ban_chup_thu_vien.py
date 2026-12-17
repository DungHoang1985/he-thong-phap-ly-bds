"""scripts/ban_chup_thu_vien.py — bản chụp thư viện văn bản cho Actions và phép kiểm «bản chụp khớp kho» (D2).

Bản chụp (repo riêng tư `DungHoang1985/he-thong-phap-ly-bds-thu-vien`, ghim ở `tests/nen/thu-vien.lock`) gồm 7 thư
mục chủ đề của thư viện `THU_VIEN_VBPL`, nguyên byte, kèm `DANH-SACH-SHA256.txt` (mỗi dòng «<sha256>  <đường dẫn
posix>», sắp theo đường dẫn, xuống dòng LF). Sau mỗi đợt nhập thư viện phải chụp lại; nếu quên, Actions kiểm trên
thư viện cũ mà vẫn xanh. Công cụ này:

    python scripts/ban_chup_thu_vien.py kiem [--kho <thư viện>] [--khoa tests/nen/thu-vien.lock]
        So danh sách tính từ thư viện với khóa (SHA-256 của tệp danh sách, số tệp). Mã 0 khớp, 1 lệch, 2 đầu vào hỏng.
    python scripts/ban_chup_thu_vien.py chup --ra <bản sao repo bản chụp> [--kho <thư viện>]
        Chép 7 thư mục chủ đề vào thư mục bản sao (không xóa tệp cũ: tệp thừa được liệt kê để người chạy xử lý),
        ghi DANH-SACH-SHA256.txt, in các dòng khóa mới. KHÔNG đẩy lên GitHub: đẩy repo bản chụp là đưa dữ liệu ra
        ngoài máy, cần Thủy Còi/anh Dũng duyệt; sửa `thu-vien.lock` là sửa tệp thước đo (QUY-TAC mục 2 điều 12).

Thư viện mặc định: biến `THU_VIEN_VBPL`. Chỉ đọc thư viện. Kiểm thử: tests/test_ban_chup_thu_vien.py.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

THU_MUC_CHU_DE = ("dat-dai", "dau-tu", "kinh-doanh-bds", "lien-linh-vuc", "nha-o", "quy-hoach", "xay-dung")
DANH_SACH = "DANH-SACH-SHA256.txt"
# Như .github/scripts/kiem_ban_chup.py: tệp của repo bản chụp không thuộc thư viện (cùng thư mục .git)
BO_QUA = {DANH_SACH, "README.md", ".gitattributes"}
ROOT = Path(__file__).resolve().parent.parent
KHOA_MAC_DINH = ROOT / "tests" / "nen" / "thu-vien.lock"


class DauVaoHong(Exception):
    """Thiếu thư viện, thiếu khóa, khóa hỏng (mã thoát 2)."""


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def danh_sach(kho: Path) -> list[tuple[str, str]]:
    """[(sha256, đường dẫn posix tương đối)] mọi tệp trong 7 thư mục chủ đề, sắp theo đường dẫn."""
    if not kho.is_dir():
        raise DauVaoHong(f"không có thư viện {kho}")
    thieu = [c for c in THU_MUC_CHU_DE if not (kho / c).is_dir()]
    if thieu:
        raise DauVaoHong(f"thư viện {kho} thiếu thư mục chủ đề: {', '.join(thieu)}")
    ra = []
    for c in THU_MUC_CHU_DE:
        for p in (kho / c).rglob("*"):
            if p.is_file():
                ra.append((sha256(p.read_bytes()), p.relative_to(kho).as_posix()))
    return sorted(ra, key=lambda r: r[1])


def chu_danh_sach(ds: list[tuple[str, str]]) -> bytes:
    return "".join(f"{h}  {r}\n" for h, r in ds).encode("utf-8")


def doc_khoa(p: Path) -> dict[str, str]:
    """Như .github/scripts/kiem_ban_chup.py: dòng «khóa=giá trị», bỏ dòng # và dòng trống."""
    try:
        chu = p.read_text(encoding="utf-8")
    except OSError as e:
        raise DauVaoHong(f"không đọc được khóa {p}: {e}") from e
    kq = {}
    for d in chu.splitlines():
        d = d.strip()
        if d and not d.startswith("#") and "=" in d:
            k, v = d.split("=", 1)
            kq[k.strip()] = v.strip()
    for k in ("danh_sach_sha256", "so_tep"):
        if k not in kq:
            raise DauVaoHong(f"khóa {p} thiếu «{k}»")
    return kq


def kiem(kho: Path, khoa: dict[str, str]) -> list[str]:
    """Danh sách lệch giữa thư viện và khóa bản chụp; rỗng là khớp."""
    ds = danh_sach(kho)
    loi = []
    if len(ds) != int(khoa["so_tep"]):
        loi.append(f"số tệp: thư viện {len(ds)}, bản chụp {khoa['so_tep']}")
    h = sha256(chu_danh_sach(ds))
    if h != khoa["danh_sach_sha256"]:
        loi.append(f"SHA-256 danh sách: thư viện {h}, bản chụp {khoa['danh_sach_sha256']} — thư viện đã đổi sau lần "
                   "chụp; chụp lại (`ban_chup_thu_vien.py chup`), đẩy repo bản chụp, cập nhật tests/nen/thu-vien.lock")
    return loi


def chup(kho: Path, ra: Path) -> dict:
    """Chép 7 thư mục chủ đề vào `ra`, ghi DANH-SACH-SHA256.txt. Trả {so_tep, danh_sach_sha256, tep_thua}.
    Tệp thừa: mọi tệp trong `ra` (cả ngoài 7 chủ đề) không có ở thư viện, trừ BO_QUA và .git — đúng phạm vi máy kiểm
    của Actions. Thư mục chủ đề không có tệp nào → đầu vào hỏng (Git không giữ thư mục rỗng: bản chụp sẽ thiếu thư
    mục, `kiem` trên bản chụp trả 2)."""
    ds = danh_sach(kho)
    rong = [c for c in THU_MUC_CHU_DE if not any(r.startswith(c + "/") for _, r in ds)]
    if rong:
        raise DauVaoHong(f"thư mục chủ đề không có tệp nào: {', '.join(rong)} — bản chụp Git sẽ thiếu thư mục")
    ra.mkdir(parents=True, exist_ok=True)
    co = {r for _, r in ds}
    for _, r in ds:
        dich = ra / r
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kho / r, dich)
    b = chu_danh_sach(ds)
    (ra / DANH_SACH).write_bytes(b)
    thua = sorted(r for r in (p.relative_to(ra).as_posix() for p in ra.rglob("*")
                              if p.is_file() and ".git" not in p.relative_to(ra).parts)
                  if r not in co and r not in BO_QUA)
    return {"so_tep": len(ds), "danh_sach_sha256": sha256(b), "tep_thua": thua}


def main(argv: list[str] | None = None) -> int:
    for luong in (sys.stdout, sys.stderr):
        if luong and hasattr(luong, "reconfigure"):
            try:
                luong.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    ap = argparse.ArgumentParser(description="Bản chụp thư viện cho Actions: kiểm khớp kho, chụp lại (D2).")
    ap.add_argument("viec", choices=("kiem", "chup"))
    ap.add_argument("--kho", type=Path, default=None, help="thư viện (mặc định biến THU_VIEN_VBPL)")
    ap.add_argument("--khoa", type=Path, default=KHOA_MAC_DINH)
    ap.add_argument("--ra", type=Path, help="chup: thư mục bản sao repo bản chụp")
    a = ap.parse_args(argv)
    kho = a.kho or (Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None)
    try:
        if kho is None:
            raise DauVaoHong("chưa có thư viện: --kho hoặc biến THU_VIEN_VBPL")
        if a.viec == "kiem":
            loi = kiem(kho, doc_khoa(a.khoa))
            print("KẾT LUẬN: " + ("KHỚP — bản chụp khớp thư viện" if not loi else "LỆCH"))
            for d in loi:
                print(f"  {d}")
            return 0 if not loi else 1
        if a.ra is None:
            raise DauVaoHong("chup cần --ra")
        kq = chup(kho, a.ra)
    except DauVaoHong as e:
        print(f"KHÔNG CHẠY ĐƯỢC: {e}", file=sys.stderr)
        return 2
    print(f"Đã chụp {kq['so_tep']} tệp vào {a.ra}. Dòng khóa mới cho tests/nen/thu-vien.lock (commit= ghi sau khi đẩy):")
    print(f"danh_sach_sha256={kq['danh_sach_sha256']}")
    print(f"so_tep={kq['so_tep']}")
    for t in kq["tep_thua"]:
        print(f"  TỆP THỪA trong bản sao (không có ở thư viện, cần bỏ trước khi đẩy): {t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
