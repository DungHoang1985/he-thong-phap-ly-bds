"""
tests/test_xet_cong_nhanh_ci.py — kiểm thử đột biến cho .github/scripts/xet_cong_nhanh_ci.py (O2: cổng nhanh 2b trên Actions).

Ca đúng: báo cáo cổng nhanh như trên Actions (mọi tiêu chí máy ĐẠT; A5, C10, B5 CHƯA KIỂM; C6 KHÔNG ĐẠT vì 2 ca nền
nhóm 3 — job khác xét) → mã 0. Đột biến phải bắt (mã 1): một tiêu chí máy KHÔNG ĐẠT hoặc CHƯA KIỂM (B8, B2 khi thiếu kho),
A5 KHÔNG ĐẠT, A5 CHƯA KIỂM mà có vi phạm hoặc đã nạp từ cấm, thiếu tiêu chí, tiêu chí lặp, báo cáo cổng đầy đủ,
báo cáo hỏng hoặc không có.
"""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("xet_cong_nhanh_ci", ROOT / ".github" / "scripts" / "xet_cong_nhanh_ci.py")
xcn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(xcn)

MA_MAY = ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12",
          "A1", "A2", "A3", "A4", "A5", "A6", "B1", "B2", "B3", "B5", "B7", "B8")


def _bao_cao() -> dict:
    tc = []
    for ma in MA_MAY + ("H1", "B4"):
        kq = {"C10": "CHƯA KIỂM", "B5": "CHƯA KIỂM", "A5": "CHƯA KIỂM", "C6": "KHÔNG ĐẠT", "B4": "KHÔNG ĐẠT"}.get(ma, "ĐẠT")
        bc = {"tu_cam_da_nap": False, "so_vi_pham": 0} if ma == "A5" else {}
        tc.append({"ma": ma, "ten": ma, "nguong": "", "ket_qua": kq, "bang_chung": bc, "nhom": "may"})
    return {"che_do": "nhanh", "ket_luan_nhanh": "KHÔNG ĐẠT", "tieu_chi": tc}


def _dat(bc: dict, ma: str, **sua) -> dict:
    bc = copy.deepcopy(bc)
    for x in bc["tieu_chi"]:
        if x["ma"] == ma:
            x.update(sua)
    return bc


def _chay(tmp_path: Path, bc, monkeypatch) -> tuple[int, str]:
    p = tmp_path / "cong.json"
    p.write_text(bc if isinstance(bc, str) else json.dumps(bc, ensure_ascii=False), encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tt))
    ma = xcn.main(["--bao-cao", str(p)])
    return ma, tt.read_text(encoding="utf-8") if tt.exists() else ""


def test_bao_cao_nhu_tren_actions_dat(tmp_path, monkeypatch):
    ma, tt = _chay(tmp_path, _bao_cao(), monkeypatch)
    assert ma == 0
    assert "**Kết luận: ĐẠT**" in tt
    assert "| A5 | CHƯA KIỂM |" in tt and "| C6 | KHÔNG ĐẠT |" in tt


def test_a5_dat_cung_chap_nhan(tmp_path, monkeypatch):
    assert _chay(tmp_path, _dat(_bao_cao(), "A5", ket_qua="ĐẠT"), monkeypatch)[0] == 0


@pytest.mark.parametrize("ten, bc", [
    ("C7 JS hỏng", lambda b: _dat(b, "C7", ket_qua="KHÔNG ĐẠT")),
    ("C11 sàn quy tắc hỏng", lambda b: _dat(b, "C11", ket_qua="KHÔNG ĐẠT")),
    ("B8 chưa kiểm vì thiếu kho", lambda b: _dat(b, "B8", ket_qua="CHƯA KIỂM")),
    ("B2 chưa kiểm vì thiếu kho", lambda b: _dat(b, "B2", ket_qua="CHƯA KIỂM")),
    ("A5 không đạt", lambda b: _dat(b, "A5", ket_qua="KHÔNG ĐẠT")),
    ("A5 chưa kiểm mà có vi phạm", lambda b: _dat(b, "A5", bang_chung={"tu_cam_da_nap": False, "so_vi_pham": 2})),
    ("A5 chưa kiểm mà đã nạp từ cấm", lambda b: _dat(b, "A5", bang_chung={"tu_cam_da_nap": True, "so_vi_pham": 0})),
    ("A5 chưa kiểm không bằng chứng", lambda b: _dat(b, "A5", bang_chung={})),
    ("C10 không đạt", lambda b: _dat(b, "C10", ket_qua="KHÔNG ĐẠT")),
    ("thiếu C12", lambda b: {**b, "tieu_chi": [x for x in b["tieu_chi"] if x["ma"] != "C12"]}),
    ("thiếu A5", lambda b: {**b, "tieu_chi": [x for x in b["tieu_chi"] if x["ma"] != "A5"]}),
    ("tiêu chí lặp", lambda b: {**b, "tieu_chi": b["tieu_chi"] + [dict(b["tieu_chi"][0])]}),
    ("báo cáo cổng đầy đủ", lambda b: {**b, "che_do": "day_du"}),
    ("không có danh sách tiêu chí", lambda b: {k: v for k, v in b.items() if k != "tieu_chi"}),
])
def test_dot_bien_phai_bi_bat(tmp_path, monkeypatch, ten, bc):
    ma, tt = _chay(tmp_path, bc(_bao_cao()), monkeypatch)
    assert ma == 1, f"đột biến không bị bắt: {ten}"
    assert "KHÔNG ĐẠT" in tt or "Lỗi" in tt or not tt


@pytest.mark.parametrize("noi_dung", ["{hỏng", "[]"])
def test_bao_cao_hong_khong_dat(tmp_path, monkeypatch, noi_dung):
    assert _chay(tmp_path, noi_dung, monkeypatch)[0] == 1


def test_khong_co_tep_bao_cao_khong_dat(tmp_path):
    assert xcn.main(["--bao-cao", str(tmp_path / "khong-co.json")]) == 1


def test_ca_co_y_sai_xet_theo_ket_luan_nhanh_thi_truot():
    """Cố ý sai: nếu bộ xét chỉ đọc ket_luan_nhanh thì báo cáo đúng của Actions (A5 chưa kiểm) luôn KHÔNG ĐẠT,
    còn báo cáo có C7 hỏng mà ket_luan_nhanh ghi ĐẠT lại qua. Bộ xét thật phải theo từng tiêu chí."""
    def xet_sai(b):
        return [] if b.get("ket_luan_nhanh") == "ĐẠT" else ["không đạt"]
    dung = _bao_cao()
    hong = {**_dat(dung, "C7", ket_qua="KHÔNG ĐẠT"), "ket_luan_nhanh": "ĐẠT"}
    assert xet_sai(dung) != xcn.xet(dung)[0] or xet_sai(hong) != xcn.xet(hong)[0]
    assert xcn.xet(dung)[0] == [] and xcn.xet(hong)[0] != []


def test_danh_sach_can_khop_khung_cong_gd2b():
    """TIEU_CHI_CAN phải phủ mọi tiêu chí máy của khung GĐ2a + GĐ2b trong kiem_cong.py (thêm tiêu chí mới mà quên
    ở đây thì hỏng)."""
    spec = importlib.util.spec_from_file_location("kiem_cong", ROOT / "scripts" / "kiem_cong.py")
    kc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kc)
    khung = {m for m, *_ in kc.KHUNG_GD2B} | {f"A{i}" for i in range(1, 7)} | {f"C{i}" for i in range(1, 13)}
    may = {m for m in khung if m not in kc.NGUOI_KIEM}
    assert may == set(xcn.TIEU_CHI_CAN)
