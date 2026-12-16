"""
.github/scripts/so_nen_kiem_thu.py — so kết quả pytest (junit XML) với danh sách ca hỏng nền.

Dùng trong GitHub Actions `kiem-thu-windows`: kiểm thử chạy đúng lệnh của cổng nhanh
(`python -m pytest tests -q -p no:cacheprovider -m "not trinh_duyet" --junitxml=...`, QUY-TAC mục 3c),
rồi công cụ này đếm đạt / hỏng / hỏng nền / hỏng MỚI, ghi bảng Markdown (Job Summary) và trả mã thoát.

    python .github/scripts/so_nen_kiem_thu.py --junit ket-qua.xml --nen tests/nen/kiem-thu-windows-ci.txt
                                              [--nen-goc <tệp nền bản gốc>]
                                              [--tom-tat <tệp Markdown>]   (mặc định: $GITHUB_STEP_SUMMARY)

`--nen-goc`: tệp nền của bản gốc (PR: bản trên main; workflow lấy bằng `git show HEAD^1:<tệp>`). Tệp nền
chỉ được BỚT dòng: có mã ca không có trong bản gốc → KHÔNG ĐẠT. Bản gốc chưa có tệp → bỏ qua phép này, ghi rõ.

`--bo-qua <tệp>` (Actions luôn truyền `tests/nen/bo-qua-windows-ci.txt`), `--bo-qua-goc <bản gốc>`: ca bỏ qua
(skip, xfail; junit ghi là <skipped>) phải có trong tệp nền bỏ qua; tệp này chỉ được BỚT so với bản gốc. Lượt main
đo 15/12/2026 (`49490730036`) có 0 ca bỏ qua nên tệp không có ca nào: PR thêm skip/xfail → KHÔNG ĐẠT.

Mã thoát: 0 — không có ca hỏng mới, không có ca bỏ qua mới, nền không thêm ca; 1 — ngược lại; 2 — đầu vào
hỏng (không đọc được junit, junit không có ca nào, không đọc được tệp nền).

Tệp nền: mỗi dòng một mã ca kiểu pytest (`tests/test_x.py::Lop::ham[tham_so]`); dòng trống và dòng
bắt đầu bằng `#` bỏ qua. "Hỏng" gồm failure và error. Chỉ đọc, không ghi gì ngoài tệp tóm tắt.
"""
from __future__ import annotations

import argparse
import re
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


class DauVaoHong(Exception):
    pass


def ma_ca(classname: str, name: str) -> str:
    """'tests.test_x.TestA', 'test_b[p]' → 'tests/test_x.py::TestA::test_b[p]' (thư mục tests/ không có tầng con)."""
    phan = classname.split(".")
    if len(phan) >= 2 and phan[0] == "tests":
        return "::".join([f"tests/{phan[1]}.py", *phan[2:], name])
    return f"{classname}::{name}"


def doc_junit(duong_dan: Path) -> dict[str, str]:
    """{mã ca: passed | failed | error | skipped}."""
    try:
        goc = ET.parse(duong_dan).getroot()
    except (OSError, ET.ParseError) as e:
        raise DauVaoHong(f"không đọc được junit {duong_dan}: {e}") from e
    ket_qua: dict[str, str] = {}
    for tc in goc.iter("testcase"):
        ten = ma_ca(tc.get("classname") or "", tc.get("name") or "")
        if tc.find("failure") is not None:
            ket_qua[ten] = "failed"
        elif tc.find("error") is not None:
            ket_qua[ten] = "error" if ket_qua.get(ten) != "failed" else "failed"
        elif tc.find("skipped") is not None:
            ket_qua.setdefault(ten, "skipped")
        else:
            ket_qua.setdefault(ten, "passed")
    if not ket_qua:
        raise DauVaoHong(f"junit {duong_dan} không có ca kiểm thử nào")
    return ket_qua


def doc_nen(duong_dan: Path) -> set[str]:
    try:
        chu = duong_dan.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise DauVaoHong(f"không đọc được tệp nền {duong_dan}: {e}") from e
    return {d.strip() for d in chu.splitlines() if d.strip() and not d.strip().startswith("#")}


def so_sanh(ket_qua: dict[str, str], nen: set[str]) -> dict:
    hong = sorted(t for t, v in ket_qua.items() if v in ("failed", "error"))
    return {
        "tong": len(ket_qua),
        "dat": sum(1 for v in ket_qua.values() if v == "passed"),
        "bo_qua": sum(1 for v in ket_qua.values() if v == "skipped"),
        "hong": len(hong),
        "hong_nen": sorted(t for t in hong if t in nen),
        "hong_moi": sorted(t for t in hong if t not in nen),
        "nen_nay_dat": sorted(t for t in nen if ket_qua.get(t) == "passed"),
        "nen_khong_chay": sorted(t for t in nen if t not in ket_qua),
        "so_nen": len(nen),
    }


def nen_them(nen: set[str], nen_goc: set[str] | None) -> list[str] | None:
    """Mã ca có trong nền mới mà bản gốc không có; None khi không có bản gốc để so."""
    return None if nen_goc is None else sorted(nen - nen_goc)


def nen_go(nen: set[str], nen_goc: set[str] | None) -> list[str]:
    """Mã ca bản gốc có mà nền mới đã gỡ (ca đã sửa được)."""
    return [] if nen_goc is None else sorted(nen_goc - nen)


def tom_tat_markdown(kq: dict, ten_nen: str, them: list[str] | None = None, go: list[str] | None = None) -> str:
    dong = [
        "## Kiểm thử Windows (không tính nhóm mở trình duyệt)",
        "",
        "| Tổng | Đạt | Hỏng | trong đó hỏng nền | Hỏng MỚI | Bỏ qua |",
        "|---:|---:|---:|---:|---:|---:|",
        f"| {kq['tong']} | {kq['dat']} | {kq['hong']} | {len(kq['hong_nen'])} | {len(kq['hong_moi'])} | {kq['bo_qua']} |",
        "",
        f"Tệp nền: `{ten_nen}`. Không được Actions kiểm thật: {kq['so_nen']} ca nằm trong nền"
        f" ({kq['so_nen'] * 100 // max(kq['tong'], 1)}% tổng) — Actions xanh không thay cổng nhanh, cổng đầy đủ trên máy dựng.",
        "",
    ]
    if them is None:
        dong += ["Phép «nền chỉ được bớt»: bản gốc chưa có tệp nền, không so.", ""]
    elif them:
        dong += [f"### KHÔNG ĐẠT — tệp nền THÊM {len(them)} ca so với bản gốc (nền chỉ được bớt; cần anh Dũng duyệt)", ""]
        dong += [f"- `{t}`" for t in them] + [""]
    else:
        dong += ["Phép «nền chỉ được bớt»: đạt (không thêm ca so với bản gốc).", ""]
    if go:
        dong += [f"Tệp nền GỠ {len(go)} ca so với bản gốc (ca đã sửa được):", ""] + [f"- `{t}`" for t in go] + [""]
    if kq["hong_moi"]:
        dong += [f"### KHÔNG ĐẠT — {len(kq['hong_moi'])} ca hỏng MỚI (không có trong tệp nền)", ""]
        dong += [f"- `{t}`" for t in kq["hong_moi"]]
    else:
        dong += ["### ĐẠT — không có ca hỏng mới so với nền"]
    if kq["nen_nay_dat"]:
        dong += ["", f"Ca nền nay đã đạt ({len(kq['nen_nay_dat'])}) — nên bỏ khỏi tệp nền:", ""]
        dong += [f"- `{t}`" for t in kq["nen_nay_dat"]]
    if kq["nen_khong_chay"]:
        dong += ["", f"Ca nền không có trong lượt chạy này: {len(kq['nen_khong_chay'])}."]
    return "\n".join(dong) + "\n"


def doc_bo_qua(duong_dan: Path) -> set[str]:
    """Mã ca có phần tử <skipped> (skip, xfail) ở BẤT KỲ bản ghi nào — ca trùng mã không nuốt được ca bỏ qua."""
    try:
        goc = ET.parse(duong_dan).getroot()
    except (OSError, ET.ParseError) as e:
        raise DauVaoHong(f"không đọc được junit {duong_dan}: {e}") from e
    return {ma_ca(tc.get("classname") or "", tc.get("name") or "")
            for tc in goc.iter("testcase") if tc.find("skipped") is not None}


def kiem_bo_qua(bo_qua: set[str], nen_bq: set[str], nen_bq_goc: set[str] | None) -> dict:
    """Ca bỏ qua phải nằm trong tệp nền bỏ qua; tệp nền bỏ qua chỉ được bớt so với bản gốc."""
    return {"so": len(bo_qua), "moi": sorted(bo_qua - nen_bq),
            "them": None if nen_bq_goc is None else sorted(nen_bq - nen_bq_goc), "so_nen": len(nen_bq)}


def tom_tat_bo_qua(bq: dict, ten_nen: str) -> str:
    dong = ["", "## Ca bỏ qua (skip, xfail)", "",
            f"Lượt này: {bq['so']} ca bỏ qua. Tệp nền bỏ qua `{ten_nen}`: {bq['so_nen']} ca.", ""]
    if bq["them"] is None:
        dong += ["Phép «nền bỏ qua chỉ được bớt»: bản gốc chưa có tệp, không so.", ""]
    elif bq["them"]:
        dong += [f"### KHÔNG ĐẠT — tệp nền bỏ qua THÊM {len(bq['them'])} ca so với bản gốc (cần anh Dũng duyệt)", ""]
        dong += [f"- `{t}`" for t in bq["them"]] + [""]
    if bq["moi"]:
        dong += [f"### KHÔNG ĐẠT — {len(bq['moi'])} ca bỏ qua MỚI (không có trong tệp nền bỏ qua)", ""]
        dong += [f"- `{t}`" for t in bq["moi"]]
    else:
        dong += ["### ĐẠT — không có ca bỏ qua mới"]
    return "\n".join(dong) + "\n"


RE_THOI_GIAN = re.compile(r"\bin \d+(?:\.\d+)?s\b")
RE_SO_LOAI = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)\b")


def doc_tong_ket(duong_dan: Path) -> dict[str, int]:
    """Dòng tổng kết CUỐI CÙNG pytest in ra (`119 failed, 2143 passed, ... in 1829.34s`) → {loại: số}."""
    try:
        b = duong_dan.read_bytes()
    except OSError as e:
        raise DauVaoHong(f"không đọc được log pytest {duong_dan}: {e}") from e
    chu = b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8-sig", errors="replace")
    for dong in reversed(chu.splitlines()):
        if RE_THOI_GIAN.search(dong) and RE_SO_LOAI.search(dong):
            dem: dict[str, int] = {}
            for so, loai in RE_SO_LOAI.findall(dong):
                loai = {"errors": "error", "warnings": "warning"}.get(loai, loai)
                dem[loai] = dem.get(loai, 0) + int(so)
            return dem
    raise DauVaoHong(f"log pytest {duong_dan} không có dòng tổng kết")


def dem_junit(duong_dan: Path) -> dict[str, int]:
    """Đếm như dòng tổng kết pytest: hong (failure + error), bo_qua, dat, tong — theo TỪNG phần tử testcase.

    Lỗi teardown (đo 15/12/2026, pytest 9.1.1, Duet PR #11 phát hiện 1): pytest tính MỘT ca hai lần («1 passed,
    1 error» hoặc «1 failed, 1 error»). Junit ghi phần tử <error message="failed on teardown…">; ca hỏng ở bước
    chạy thì có thêm một phần tử cùng mã mang <failure>. Vì vậy phần tử lỗi teardown mà KHÔNG có phần tử cùng mã
    mang <failure>/<skipped> được tính thêm một ca đạt (bước chạy đã đạt).

    Bỏ qua cộng lỗi teardown (D7, Duet PR #11 vòng 2 phát hiện 1; đo 15/12/2026, pytest 9.1.1): ca skip hoặc
    `pytest.xfail()` mà teardown hỏng → pytest in «1 skipped, 1 error» / «1 xfailed, 1 error», junit ghi MỘT phần
    tử có cả <skipped> lẫn <error> → tính 1 bỏ qua + 1 hỏng. Ca mang dấu `xfail` mà teardown hỏng → pytest in
    «2 xfailed», junit ghi MỘT phần tử có hai <skipped> → bỏ qua đếm theo số phần tử <skipped>, không theo testcase."""
    try:
        goc = ET.parse(duong_dan).getroot()
    except (OSError, ET.ParseError) as e:
        raise DauVaoHong(f"không đọc được junit {duong_dan}: {e}") from e
    dem = {"hong": 0, "bo_qua": 0, "dat": 0}
    hong_chay: set[str] = set()
    loi_teardown: list[str] = []
    for tc in goc.iter("testcase"):
        ma = ma_ca(tc.get("classname") or "", tc.get("name") or "")
        co_failure = tc.find("failure") is not None
        loi = tc.find("error")
        so_bo_qua = len(tc.findall("skipped"))
        dem["bo_qua"] += so_bo_qua
        if co_failure or so_bo_qua:
            hong_chay.add(ma)
        if co_failure or loi is not None:
            dem["hong"] += 1
            if loi is not None and not co_failure and not so_bo_qua \
                    and (loi.get("message") or "").startswith("failed on teardown"):
                loi_teardown.append(ma)
        elif not so_bo_qua:
            dem["dat"] += 1
    dem["dat"] += sum(1 for ma in loi_teardown if ma not in hong_chay)
    dem["tong"] = dem["hong"] + dem["bo_qua"] + dem["dat"]
    return dem


def doi_chieu_tong_ket(tk: dict[str, int], dj: dict[str, int]) -> list[str]:
    """Lệch giữa dòng tổng kết pytest và junit (junit bị ghi đè, bị cắt) → danh sách lệch; rỗng là khớp."""
    mong = {"hong": tk.get("failed", 0) + tk.get("error", 0),
            "bo_qua": tk.get("skipped", 0) + tk.get("xfailed", 0),
            "dat": tk.get("passed", 0) + tk.get("xpassed", 0)}
    mong["tong"] = sum(mong.values())
    return [f"{k}: pytest in {mong[k]}, junit có {dj[k]}" for k in ("tong", "hong", "bo_qua", "dat") if mong[k] != dj[k]]


def tom_tat_doi_chieu(lech: list[str]) -> str:
    if not lech:
        return "\n## Đối chiếu junit với dòng tổng kết pytest\n\n### ĐẠT — số ca junit khớp dòng tổng kết pytest\n"
    return ("\n## Đối chiếu junit với dòng tổng kết pytest\n\n"
            "### KHÔNG ĐẠT — junit lệch dòng tổng kết pytest (junit có thể bị ghi đè hoặc cắt)\n\n"
            + "\n".join(f"- {d}" for d in lech) + "\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--junit", required=True, type=Path)
    ap.add_argument("--nen", required=True, type=Path)
    ap.add_argument("--nen-goc", type=Path, default=None)
    ap.add_argument("--tom-tat", type=Path, default=None)
    ap.add_argument("--bo-qua", type=Path, default=None)
    ap.add_argument("--bo-qua-goc", type=Path, default=None)
    ap.add_argument("--log-pytest", type=Path, default=None)
    a = ap.parse_args(argv)
    try:
        nen = doc_nen(a.nen)
        kq = so_sanh(doc_junit(a.junit), nen)
        goc = doc_nen(a.nen_goc) if a.nen_goc is not None and a.nen_goc.is_file() and a.nen_goc.stat().st_size else None
        bq = None
        if a.bo_qua is not None:
            bq_goc_tep = a.bo_qua_goc
            bq = kiem_bo_qua(doc_bo_qua(a.junit), doc_nen(a.bo_qua),
                             doc_nen(bq_goc_tep) if bq_goc_tep is not None and bq_goc_tep.is_file()
                             and bq_goc_tep.stat().st_size else None)
        lech = None if a.log_pytest is None else doi_chieu_tong_ket(doc_tong_ket(a.log_pytest), dem_junit(a.junit))
    except DauVaoHong as e:
        print(f"[LOI] {e}", file=sys.stderr)
        return 2
    them = nen_them(nen, goc)
    md = tom_tat_markdown(kq, a.nen.as_posix(), them, nen_go(nen, goc))
    if bq is not None:
        md += tom_tat_bo_qua(bq, a.bo_qua.as_posix())
    if lech is not None:
        md += tom_tat_doi_chieu(lech)
    dich = a.tom_tat or (Path(os.environ["GITHUB_STEP_SUMMARY"]) if os.environ.get("GITHUB_STEP_SUMMARY") else None)
    if dich is not None:
        with open(dich, "a", encoding="utf-8") as f:
            f.write(md)
    sys.stdout.reconfigure(encoding="utf-8")
    print(md)
    return 1 if kq["hong_moi"] or them or (bq is not None and (bq["moi"] or bq["them"])) or lech else 0


if __name__ == "__main__":
    sys.exit(main())
