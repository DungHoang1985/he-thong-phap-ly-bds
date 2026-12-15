"""
.github/scripts/chon_nhan.py — chọn nhãn PR sau lượt Actions kiem-thu-windows (QUY-TAC mục 2 điều 11, 12).

    gh api --paginate repos/<repo>/pulls/<số>/files --jq '.[].filename' | python .github/scripts/chon_nhan.py --ket-qua <success|failure|...>

Đọc danh sách tệp PR đổi (mỗi dòng một đường dẫn) từ stdin. In JSON {"them": [...], "go": [...], "ly_do": "..."}
và ghi lý do vào Job Summary ($GITHUB_STEP_SUMMARY nếu có):
- kiểm thử không xanh → gỡ cho-duet, không gắn gì;
- PR đổi tệp thước đo (tệp nền, workflow, công cụ của Actions, CODEOWNERS, tệp cổng) → gắn can-anh-duyet,
  gỡ cho-duet: không tự đưa Duet, chờ anh Dũng;
- còn lại → gắn cho-duet.
Chỉ đọc; việc gắn, gỡ nhãn do workflow làm bằng token chỉ có quyền pull-requests: write.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

THUOC_DO = ("tests/nen/", ".github/workflows/", ".github/scripts/")
THUOC_DO_TEP = (".github/CODEOWNERS", "scripts/chay-cong.bat", "scripts/chay-cong-goi.bat")


def tep_thuoc_do(tep: list[str]) -> list[str]:
    return sorted(t for t in tep if t.startswith(THUOC_DO) or t in THUOC_DO_TEP)


def chon(ket_qua: str, tep: list[str]) -> dict:
    td = tep_thuoc_do(tep)
    if ket_qua != "success":
        return {"them": [], "go": ["cho-duet"], "thuoc_do": td,
                "ly_do": f"Kiểm thử Windows không xanh ({ket_qua or 'không rõ'}): không gắn cho-duet."}
    if td:
        return {"them": ["can-anh-duyet"], "go": ["cho-duet"], "thuoc_do": td,
                "ly_do": "PR sửa tệp thước đo (tệp nền, workflow, công cụ Actions, CODEOWNERS hoặc tệp cổng): "
                         "gắn can-anh-duyet, KHÔNG tự gắn cho-duet — cần anh Dũng duyệt (QUY-TAC mục 2 điều 11, 12)."}
    return {"them": ["cho-duet"], "go": [], "thuoc_do": [], "ly_do": "Kiểm thử Windows xanh, không sửa tệp thước đo: gắn cho-duet."}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ket-qua", required=True)
    a = ap.parse_args(argv)
    tep = [d.strip() for d in sys.stdin.read().splitlines() if d.strip()]
    kq = chon(a.ket_qua, tep)
    md = ["## Nhãn PR", "", kq["ly_do"], ""] + [f"- `{t}`" for t in kq["thuoc_do"]]
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
    print(json.dumps(kq, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
