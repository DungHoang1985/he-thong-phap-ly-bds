"""
.github/scripts/chon_nhan.py — chọn nhãn PR sau lượt Actions kiem-thu-windows (QUY-TAC mục 2 điều 11, 12).

Chạy bằng MÃ CỦA main trong workflow `nhan-pr` (sự kiện workflow_run, không checkout mã PR), không chạy bằng mã của PR:
PR sửa tệp này không đổi được nhãn của chính nó.

    gh api --paginate repos/<repo>/pulls/<số>/files | jq -c '.[] | {f: .filename, p: .previous_filename}' \
      | python .github/scripts/chon_nhan.py --ket-qua <success|failure|...> [--so-tep-pr <changed_files>] [--so-ca so-ca.json] \
        [--nhanh-tep <tệp chứa tên nhánh đầu PR>]

Đầu vào stdin: mỗi dòng một tệp PR đổi — dạng JSON `{"f": tên mới, "p": tên cũ hoặc null}` (đổi tên: xét cả hai
tên) hoặc một đường dẫn trần. `--so-tep-pr`: số tệp đổi GitHub báo (`changed_files`); lệch số dòng đọc được hoặc
≥ 3000 (API cắt) → coi như có tệp thước đo. `--so-ca`: kết quả `so_ca_voi_main.py` (ca mất, ca bỏ qua mới so với main).

In JSON {"them": [...], "go": [...], "thuoc_do": [...], "ly_do": "..."} và ghi lý do vào Job Summary:
- kiểm thử không xanh → gỡ cho-duet, không gắn gì;
- chưa so được tập ca với main (thiếu junit) → gỡ cho-duet, không gắn gì (chạy lại sau);
- PR đổi tệp thước đo, hoặc làm mất ca / thêm ca bỏ qua so với main → gắn can-anh-duyet, gỡ cho-duet;
- còn lại → gắn cho-duet; riêng PR do Claude viết (nhánh `dieu-phoi/…`, `claude/…`, đọc từ `--nhanh-tep`) → gắn
  kiem-thu-xanh thay cho-duet (D12, Duet PR #18 điểm 5: Claude viết thì Codex soát, không giao Duet). Có
  `--nhanh-tep` thì mọi lựa chọn khác cũng gỡ kiem-thu-xanh. Tên nhánh do người mở PR đặt: chỉ quyết nhãn báo hiệu,
  không bỏ được can-anh-duyet.
So đường dẫn KHÔNG phân biệt hoa thường (Actions chạy Windows, NTFS). Chỉ đọc; gắn, gỡ nhãn do workflow làm.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

# Thư mục thước đo (tiền tố, chữ thường).
THUOC_DO = ("tests/nen/", ".github/workflows/", ".github/scripts/", "_pytest/")
# Tệp thước đo theo đường dẫn đầy đủ (chữ thường).
THUOC_DO_TEP = (".github/codeowners", "scripts/chay-cong.bat", "scripts/chay-cong-goi.bat", "requirements.lock",
                "scripts/nhom_trinh_duyet.py", "tests/browser_helper.py", "pytest.py", "py.py")
# Tên tệp đổi được cách pytest, Python chạy ở MỌI cấp thư mục (chữ thường).
THUOC_DO_TEN = ("conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "pyproject.toml",
                "setup.cfg", "tox.ini", "sitecustomize.py", "usercustomize.py")
TRAN_API = 3000
# D12: nhánh của Claude (người viết Claude → người soát Codex, không giao Duet) — tiền tố, chữ thường.
TIEN_TO_NHANH_CLAUDE = ("dieu-phoi/", "claude/")
NHAN_XANH_CLAUDE = "kiem-thu-xanh"


def la_nhanh_claude(nhanh: str) -> bool:
    return (nhanh or "").strip().lower().startswith(TIEN_TO_NHANH_CLAUDE)


def la_thuoc_do(tep: str) -> bool:
    t = tep.strip().replace("\\", "/").lower()
    return t.startswith(THUOC_DO) or t in THUOC_DO_TEP or t.rsplit("/", 1)[-1] in THUOC_DO_TEN


def tep_thuoc_do(tep: list[str]) -> list[str]:
    return sorted({t for t in tep if la_thuoc_do(t)})


def doc_tep(dong: list[str]) -> tuple[list[str], int]:
    """Dòng stdin → (mọi tên tệp, kể cả tên cũ khi đổi tên; số tệp PR đổi)."""
    ten: list[str] = []
    so = 0
    for d in dong:
        if not d.strip():
            continue
        so += 1
        try:
            o = json.loads(d)
        except ValueError:
            o = d.strip()
        if isinstance(o, dict):
            ten += [str(o[k]) for k in ("f", "p") if o.get(k)]
        else:
            ten.append(str(o))
    return ten, so


# Mã có thể ghi đè, cắt kết quả kiểm thử SAU khi pytest chạy xong (Duet PR #8 phát hiện 1): dò trên dòng PR THÊM.
RE_GHI_DE = re.compile(r"\batexit\b|\bos\._exit\b|junit|kiem-thu\.xml|pytest\.log|\bdef\s+pytest_\w+|pytest_plugins"
                       r"|sys\.exitfunc|\bTee-Object\b", re.I)
DUOI_MA = (".py", ".pyw", ".pth", ".js", ".mjs", ".cjs", ".ps1", ".bat", ".cmd", ".sh")


def dau_hieu_ghi_de(dong: list[str]) -> list[str]:
    """Dòng stdin JSON {"f", "p", "s": trạng thái, "d": patch} → danh sách «tệp: dấu hiệu». Tệp mã (đuôi DUOI_MA)
    không bị xóa mà GitHub không trả patch (diff quá lớn) cũng tính là dấu hiệu (không đọc được diff)."""
    ra: list[str] = []
    for d in dong:
        try:
            o = json.loads(d)
        except ValueError:
            continue
        if not isinstance(o, dict) or not o.get("f"):
            continue
        ten = str(o["f"])
        if o.get("s") == "removed" or not ten.lower().endswith(DUOI_MA):
            continue
        if "d" in o and o["d"] is None:
            ra.append(f"{ten}: GitHub không trả diff (quá lớn), không dò được")
            continue
        for dong_vao in str(o.get("d") or "").splitlines():
            if dong_vao.startswith("+") and not dong_vao.startswith("+++"):
                m = RE_GHI_DE.search(dong_vao)
                if m:
                    ra.append(f"{ten}: thêm dòng chứa «{m.group(0)}»")
                    break
    return ra


def chon(ket_qua: str, tep: list[str], so_tep: int | None = None, so_tep_pr: int | None = None,
         so_ca: dict | None = None, dau_hieu: list[str] | None = None, nhanh: str | None = None) -> dict:
    """`nhanh`: tên nhánh đầu PR; None = cách cũ (chỉ cho-duet). Có tên nhánh: tách nhãn theo người viết (D12)."""
    kq = _chon(ket_qua, tep, so_tep, so_tep_pr, so_ca, dau_hieu)
    if nhanh is None:
        return kq
    if kq["them"] == ["cho-duet"] and la_nhanh_claude(nhanh):
        return {"them": [NHAN_XANH_CLAUDE], "go": ["cho-duet"], "thuoc_do": [],
                "ly_do": "Kiểm thử Windows xanh, không sửa tệp thước đo, tập ca không kém main; PR do Claude viết "
                         f"(nhánh {nhanh.strip()[:80]!r}): gắn {NHAN_XANH_CLAUDE}, không giao Duet — Codex soát."}
    return {**kq, "go": kq["go"] + [NHAN_XANH_CLAUDE]}


def _chon(ket_qua: str, tep: list[str], so_tep: int | None = None, so_tep_pr: int | None = None,
          so_ca: dict | None = None, dau_hieu: list[str] | None = None) -> dict:
    td = tep_thuoc_do(tep)
    if ket_qua != "success":
        return {"them": [], "go": ["cho-duet"], "thuoc_do": td,
                "ly_do": f"Kiểm thử Windows không xanh ({ket_qua or 'không rõ'}): không gắn cho-duet."}
    if so_ca is not None and so_ca.get("loi"):
        return {"them": [], "go": ["cho-duet"], "thuoc_do": td,
                "ly_do": f"Chưa so được tập ca với main ({so_ca['loi']}): không gắn nhãn; chạy lại lượt Actions sau."}
    ly_do = []
    if td:
        ly_do.append("PR sửa tệp thước đo (tệp nền, workflow, công cụ Actions, CODEOWNERS, tệp cổng, cấu hình "
                     "pytest, conftest, requirements.lock)")
    if so_tep_pr is not None and (so_tep_pr >= TRAN_API or so_tep is None or so_tep != so_tep_pr):
        ly_do.append(f"danh sách tệp không đủ (GitHub báo {so_tep_pr} tệp, đọc được {so_tep})")
    if so_ca is not None and (so_ca.get("mat") or so_ca.get("bo_qua_moi")):
        ly_do.append(f"so với lượt main: mất {len(so_ca.get('mat') or [])} ca, thêm "
                     f"{len(so_ca.get('bo_qua_moi') or [])} ca bỏ qua (skip/xfail)")
    if dau_hieu:
        ly_do.append(f"PR thêm mã có thể ghi đè kết quả kiểm thử sau khi pytest chạy ({len(dau_hieu)} tệp)")
    if ly_do:
        return {"them": ["can-anh-duyet"], "go": ["cho-duet"], "thuoc_do": td,
                "ly_do": "; ".join(ly_do) + ": gắn can-anh-duyet, KHÔNG tự gắn cho-duet — cần anh Dũng duyệt "
                         "(QUY-TAC mục 2 điều 11, 12)."}
    return {"them": ["cho-duet"], "go": [], "thuoc_do": [],
            "ly_do": "Kiểm thử Windows xanh, không sửa tệp thước đo, tập ca không kém main: gắn cho-duet."}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ket-qua", required=True)
    ap.add_argument("--so-tep-pr", type=int, default=None)
    ap.add_argument("--so-ca", default=None, help="tệp JSON của so_ca_voi_main.py")
    ap.add_argument("--nhanh-tep", default=None, help="tệp chứa tên nhánh đầu PR (D12, tách nhãn theo người viết)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    dong = sys.stdin.read().splitlines()
    tep, so_tep = doc_tep(dong)
    dh = dau_hieu_ghi_de(dong)
    so_ca = None
    if a.so_ca is not None:
        try:
            with open(a.so_ca, encoding="utf-8") as f:
                so_ca = json.load(f)
        except (OSError, ValueError) as e:
            so_ca = {"loi": f"không đọc được {a.so_ca}: {e}"}
    nhanh = None
    if a.nhanh_tep is not None:
        try:
            with open(a.nhanh_tep, encoding="utf-8") as f:
                nhanh = f.read().strip()
        except OSError:
            nhanh = ""  # không đọc được: không coi là nhánh Claude → cho-duet như cũ, vẫn gỡ kiem-thu-xanh
    kq = chon(a.ket_qua, tep, so_tep, a.so_tep_pr, so_ca, dh, nhanh)
    md = ["## Nhãn PR", "", kq["ly_do"], ""] + [f"- `{t}`" for t in kq["thuoc_do"]]
    if dh:
        md += ["", "Dấu hiệu ghi đè kết quả kiểm thử (Codex, Duet soi diff):", ""] + [f"- `{t}`" for t in dh]
    if so_ca:
        for k, ten in (("mat", "Ca có ở lượt main mà lượt PR không có"), ("bo_qua_moi", "Ca bỏ qua mới")):
            if so_ca.get(k):
                md += ["", f"{ten} ({len(so_ca[k])}):", ""] + [f"- `{t}`" for t in so_ca[k][:200]]
        if so_ca.get("mat"):
            md += ["", "Nếu PR tách từ bản main cũ (main đã thêm ca sau đó): cập nhật nhánh theo main rồi chạy lại "
                       "lượt Actions; còn mất ca thì là PR làm mất."]
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(kq, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
