"""scripts/doi_ma.py  [giữ mã cũ]
Đợt đổi mã văn bản MỘT LẦN ở GĐ2a (KHO-02 1.4.0 mục 14, ngoại lệ duy nhất; quyết định L0 25/10/2026;
QUY-TAC.md ngoại lệ E-GD2-01): mã kiểu cũ của Project 7 (L143-2025, LDTC…) → mã K1 có cơ quan ban hành
(L143-2025-QH15, L39-2019-QH14…). Bảng ánh xạ: ids.MA_CU.

Cách đổi: thay nguyên văn mã cũ ở mọi tệp văn bản do Git theo dõi, ranh giới: trước và sau mã không phải
chữ, số, '_' (nên 'L143-2025-D12', 'L143-2025::D12', 'L143-2025.html', '"L143-2025"' đều đổi; 'L143-2025-QH15'
đã mới thì không đổi lần nữa vì 'L143-2025' trong đó không thỏa ranh giới sau — xem RE_RANH_GIOI).
Không đổi: tệp lịch sử (sổ sửa đổi ca vàng, tệp mã băm, hồ sơ kiểm tay H1, QUY-TAC.md), tệp nhị phân, và đoạn
nằm giữa hai dòng đánh dấu "[giữ mã cũ]" … "[hết giữ mã cũ]" (bảng ánh xạ trong ids.py, ví dụ mã sai trong kiểm thử).

Ca vàng (tests/gold_set_citations.json): sau khi đổi, ghi thêm vào tests/gold_set_sua_doi.json một dòng cho
mỗi ca có mã băm thay đổi (sha256_cu → sha256_moi, ngoai_le E-GD2-01). Hai kiểm thử khóa ca vàng nhận ca
sửa khi chuỗi mã băm nối đúng (tests/test_gold_set_gd1.py).

Dùng:
  python scripts/doi_ma.py --xem          # liệt kê tệp, số chỗ đổi, không ghi
  python scripts/doi_ma.py --ap-dung      # đổi, ghi sổ sửa đổi ca vàng, in bảng kết quả
  python scripts/doi_ma.py --kiem         # 0 mã cũ còn lại ngoài tệp lịch sử → thoát 0
[hết giữ mã cũ]
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids  # bảng MA_CU

ROOT = Path(__file__).resolve().parent.parent
NGOAI_LE = "E-GD2-01"
GOLD = "tests/gold_set_citations.json"
SO_SUA_DOI = "tests/gold_set_sua_doi.json"
# Tệp lịch sử: giữ nguyên văn (bằng chứng, sổ sửa đổi, hồ sơ kiểm tay, bảng ngoại lệ).
TEP_LICH_SU = {
    "tests/gold_set_sua_doi.json", "tests/gold_set_baseline_sha256.json", "tests/gold_set_khoa_gd1.json",
    "kiem-tay/gd1-30-lien-ket.json", "kiem-tay/gd1-30-lien-ket_lan1.json", "QUY-TAC.md",
}
# Bản chụp thẻ thư viện ở mốc cong-gd2a-dat cho ca A4 (PĐX-2026-018): giữ nguyên từng byte, khóa MANIFEST-SHA256.txt.
# Bản chụp thẻ và bảng sửa đổi cho ca B3 (L6c, 03/11/2026): cùng cách, khóa MANIFEST-SHA256.txt.
THU_MUC_LICH_SU = ("tests/the_gd2a/", "tests/the_gd2b_b3/")
DUOI_NHI_PHAN = {".docx", ".doc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".zip", ".pyc"}
# Mã cũ dài trước: sắp theo độ dài giảm. [giữ mã cũ]
_MA = sorted(ids.MA_CU, key=len, reverse=True)
RE_RANH_GIOI = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(map(re.escape, _MA)) + r")(?![A-Za-z0-9_])")
# 'L143-2025' trong 'L143-2025-QH15': ký tự sau là '-' nên thỏa ranh giới → phải loại riêng bằng lookahead mã mới.
_HAU_MOI = {cu: moi[len(cu):] for cu, moi in ids.MA_CU.items()}  # 'L143-2025' → '-QH15'  [hết giữ mã cũ]


DAU_GIU, CUOI_GIU = "[giữ mã cũ]", "[hết giữ mã cũ]"


def tach_doan_giu(s: str) -> list[tuple[str, bool]]:
    """Cắt chuỗi thành các đoạn (văn bản, có_đổi): đoạn giữa hai dấu giữ không đổi."""
    ra: list[tuple[str, bool]] = []
    pos = 0
    while True:
        a = s.find(DAU_GIU, pos)
        if a < 0:
            ra.append((s[pos:], True))
            return ra
        b = s.find(CUOI_GIU, a)
        b = len(s) if b < 0 else b + len(CUOI_GIU)
        ra.append((s[pos:a], True))
        ra.append((s[a:b], False))
        pos = b


def doi_trong_van_ban(s: str) -> tuple[str, int]:
    """Đổi mọi mã cũ trong một chuỗi; không đổi mã đã ở dạng mới và đoạn được đánh dấu giữ."""
    tong = 0
    ra: list[str] = []
    for doan, doi in tach_doan_giu(s):
        if not doi:
            ra.append(doan)
            continue
        moi, so = _doi_mot_doan(doan)
        ra.append(moi)
        tong += so
    return "".join(ra), tong


def _doi_mot_doan(s: str) -> tuple[str, int]:
    so = 0

    def thay(m: re.Match) -> str:
        nonlocal so
        cu = m.group(1)
        hau = _HAU_MOI[cu]
        if s.startswith(hau, m.end()) and not re.match(r"[A-Za-z0-9_]", s[m.end() + len(hau):m.end() + len(hau) + 1] or ""):
            return cu  # đã là mã mới
        so += 1
        return ids.MA_CU[cu]

    return RE_RANH_GIOI.sub(thay, s), so


def ma_cu_con_lai(s: str) -> list[str]:
    ra: list[str] = []
    for doan, doi in tach_doan_giu(s):
        if doi:
            ra.extend(_ma_cu_mot_doan(doan))
    return ra


def _ma_cu_mot_doan(s: str) -> list[str]:
    ra: list[str] = []
    for m in RE_RANH_GIOI.finditer(s):
        cu = m.group(1)
        hau = _HAU_MOI[cu]
        sau = s[m.end():m.end() + len(hau) + 1]
        if sau.startswith(hau) and not re.match(r"[A-Za-z0-9_]", sau[len(hau):len(hau) + 1] or ""):
            continue
        ra.append(cu)
    return ra


def tep_theo_doi(goc: Path = ROOT) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=goc, capture_output=True, text=True, check=True).stdout
    return [t for t in out.splitlines() if t]


def tep_can_doi(goc: Path = ROOT) -> list[str]:
    return [t for t in tep_theo_doi(goc) if t not in TEP_LICH_SU and Path(t).suffix.lower() not in DUOI_NHI_PHAN
            and not t.startswith("source/") and not t.startswith(THU_MUC_LICH_SU)]


def case_sha256(case: dict) -> str:
    return hashlib.sha256(json.dumps(case, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def bam_ca_vang(goc: Path = ROOT) -> dict[str, str]:
    p = goc / GOLD
    if not p.exists():
        return {}
    return {c["id"]: case_sha256(c) for c in json.loads(p.read_bytes().decode("utf-8"))}


def ghi_so_sua_doi(bam_cu: dict[str, str], bam_moi: dict[str, str], goc: Path = ROOT) -> int:
    p = goc / SO_SUA_DOI
    so = json.loads(p.read_text(encoding="utf-8"))
    them = 0
    for ma_ca, cu in bam_cu.items():
        moi = bam_moi.get(ma_ca)
        if moi and moi != cu:
            so["ca"].append({
                "id": ma_ca, "ngoai_le": NGOAI_LE, "sha256_cu": cu, "sha256_moi": moi,
                "thay_doi": "đổi mã văn bản kiểu cũ → mã K1 có cơ quan ban hành trong source_doc, source_node, expected_targets (chỉ đổi mã; ngữ cảnh, đích, trạng thái giữ nguyên)",
                "ly_do": "Đợt đổi mã một lần GĐ2a (KHO-02 1.4.0 mục 14; quyết định L0 25/10/2026); bảng ánh xạ ids.MA_CU",
            })
            them += 1
    p.write_text(json.dumps(so, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return them


def chay(ap_dung: bool, goc: Path = ROOT) -> dict:
    ket: list[dict] = []
    bam_cu = bam_ca_vang(goc) if ap_dung else {}
    for t in tep_can_doi(goc):
        p = goc / t
        raw = p.read_bytes()
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        moi, so = doi_trong_van_ban(s)
        if so:
            ket.append({"tep": t, "so_cho": so})
            if ap_dung:
                p.write_bytes(moi.encode("utf-8"))  # giữ nguyên CRLF/LF, không thêm dòng cuối
    bc = {"so_tep": len(ket), "so_cho": sum(x["so_cho"] for x in ket), "tep": ket, "bang_anh_xa": dict(ids.MA_CU),
          "tep_lich_su_giu_nguyen": sorted(TEP_LICH_SU)}
    if ap_dung:
        bc["ca_vang_ghi_so_sua_doi"] = ghi_so_sua_doi(bam_cu, bam_ca_vang(goc), goc) if bam_cu else 0
    return bc


def kiem(goc: Path = ROOT) -> dict:
    con: dict[str, list[str]] = {}
    for t in tep_can_doi(goc):
        try:
            s = (goc / t).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        r = ma_cu_con_lai(s)
        if r:
            con[t] = sorted(set(r))
    return {"ok": not con, "ma_cu_con_lai": con}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--xem", action="store_true")
    g.add_argument("--ap-dung", action="store_true")
    g.add_argument("--kiem", action="store_true")
    a = ap.parse_args(argv)
    if a.kiem:
        bc = kiem()
        print(json.dumps(bc, ensure_ascii=False, indent=2))
        return 0 if bc["ok"] else 1
    bc = chay(ap_dung=a.ap_dung)
    for x in bc["tep"]:
        print(f"{x['so_cho']:5d}  {x['tep']}")
    print(f"Tổng: {bc['so_cho']} chỗ trong {bc['so_tep']} tệp" + (" — ĐÃ GHI" if a.ap_dung else " — chưa ghi (--xem)"))
    if a.ap_dung:
        print(f"Ca vàng ghi sổ sửa đổi ({NGOAI_LE}): {bc['ca_vang_ghi_so_sua_doi']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
