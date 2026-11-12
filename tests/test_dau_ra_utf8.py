"""tests/test_dau_ra_utf8.py
Lỗi S7 của rà soát kiến trúc 12/11/2026: tra_cuu.py, tim_dieu.py, do_dieu_dich.py in chữ Việt ra đầu ra chuẩn; khi
đầu ra bị dẫn ống (Claude gọi lệnh) mà máy không đặt PYTHONUTF8=1 thì Python trên Windows dùng bảng mã của máy
(cp1252) và công cụ trả {"loi": "'charmap' codec can't encode…"} — trông như "tra không ra".

Kiểm: chạy từng công cụ bằng tiến trình con, KHÔNG có `-X utf8`, môi trường đã bỏ PYTHONUTF8 và PYTHONIOENCODING
(tình huống thật), và thêm lượt ép PYTHONIOENCODING=cp1252 (để máy nào cũng tái hiện được lỗi cũ). Đầu ra phải là
UTF-8 đọc được, có chữ Việt, mã thoát đúng.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
NGAY = "2026-11-12"


def moi_truong(ep_bang_ma: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    if ep_bang_ma:
        env["PYTHONIOENCODING"] = ep_bang_ma
    return env


def chay(tep: str, *tham_so: str, ep_bang_ma: str | None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / tep), *tham_so], capture_output=True, timeout=timeout,
                          check=False, env=moi_truong(ep_bang_ma), cwd=ROOT)


CAC_MOI_TRUONG = pytest.mark.parametrize("ep_bang_ma", [None, "cp1252"], ids=["bo-bien-utf8", "ep-cp1252"])


@CAC_MOI_TRUONG
def test_tra_cuu_in_chu_viet_khi_dau_ra_bi_dan_ong(ep_bang_ma):
    r = chay("tra_cuu.py", "--tai-ngay", NGAY, "L31-2024-QH15::D252", "--chu", ep_bang_ma=ep_bang_ma)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]
    kq = json.loads(r.stdout.decode("utf-8"))  # không phải UTF-8 thì hỏng ngay ở đây
    assert "loi" not in kq
    assert kq["nut"] == "L31-2024-QH15::D252" and kq["co_nut"] is True
    assert "Điều 252" in kq["ban_ghep"]["nguyen_van"]


@CAC_MOI_TRUONG
def test_tra_cuu_bao_loi_bang_chu_viet_doc_duoc(ep_bang_ma):
    r = chay("tra_cuu.py", "--tai-ngay", NGAY, "ma-khong-co-hai-cham", ep_bang_ma=ep_bang_ma)
    assert r.returncode == 2
    loi = json.loads(r.stderr.decode("utf-8"))["loi"]
    assert "mã nút phải có dạng" in loi and "charmap" not in loi


@CAC_MOI_TRUONG
def test_tim_dieu_in_chu_viet_khi_dau_ra_bi_dan_ong(ep_bang_ma):
    r = chay("tim_dieu.py", "Điều 79 Luật Đất đai", "--tai-ngay", NGAY, ep_bang_ma=ep_bang_ma)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]
    chu = r.stdout.decode("utf-8")
    assert "L31-2024-QH15::D79" in chu and "Điều 79" in chu and "charmap" not in chu

    r = chay("tim_dieu.py", "Điều 79 Luật Đất đai", "--tai-ngay", NGAY, "--json", ep_bang_ma=ep_bang_ma)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]
    kq = json.loads(r.stdout.decode("utf-8"))
    assert kq["ket_qua"][0]["ma"] == "L31-2024-QH15::D79" and "Điều 79" in json.dumps(kq, ensure_ascii=False)


@CAC_MOI_TRUONG
def test_do_dieu_dich_in_chu_viet_khi_dau_ra_bi_dan_ong(ep_bang_ma):
    r = chay("do_dieu_dich.py", ep_bang_ma=ep_bang_ma)
    chu = r.stdout.decode("utf-8")
    assert r.returncode == 0, chu[-600:] + r.stderr.decode("utf-8", "replace")[-600:]
    assert chu.startswith("Điều đích lọt ngữ cảnh — ĐẠT") and "Bộ nam" in chu
