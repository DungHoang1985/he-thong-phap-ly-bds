"""
tests/test_xet_cong_nhanh_ci.py — kiểm thử đột biến cho .github/scripts/xet_cong_nhanh_ci.py (O2: cổng nhanh 2b trên Actions).

Ca đúng: báo cáo cổng nhanh như trên Actions (mọi tiêu chí máy ĐẠT; A5, C10, B5 CHƯA KIỂM; C6 KHÔNG ĐẠT vì 2 ca nền
nhóm 3 — job khác xét) → mã 0. Đột biến phải bắt (mã 1): một tiêu chí máy KHÔNG ĐẠT hoặc CHƯA KIỂM (B8, B2 khi thiếu kho),
A5 KHÔNG ĐẠT, A5 CHƯA KIỂM mà có vi phạm hoặc đã nạp từ cấm, thiếu tiêu chí, tiêu chí lặp, báo cáo cổng đầy đủ,
báo cáo hỏng hoặc không có, A6 hỏng vì ca ngoài tệp nền hoặc vì lỗi khác (ca đột biến, công cụ chưa đăng ký).
A6 hỏng chỉ vì 2 ca nền nhóm 3 (như lượt Actions 50122001382) → chấp nhận.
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


NEN = """# nền thử
tests/test_kiem_ho_so.py::test_quet_toan_cay_that_hop_le
tests/test_kiem_tinh_huong.py::test_bo_mau_khong_trung_du_an_h_that
"""
CA_NEN = ["tests.test_kiem_ho_so::test_quet_toan_cay_that_hop_le", "tests.test_kiem_tinh_huong::test_bo_mau_khong_trung_du_an_h_that"]


def _a6_hong(ca: list[str], them_loi: tuple[str, ...] = ()) -> dict:
    """bang_chung A6 đúng dạng kiem_cong.a6_kiem_thu_dot_bien khi các ca `ca` không đạt."""
    cong_cu, loi = {}, []
    for t in ca:
        tep = "tests/" + t.split("::")[0].split(".")[1] + ".py"
        cong_cu["scripts/" + tep[6:]] = {"kiem_thu": tep, "khong_dat": [t]}
        loi.append(f"{tep} có kiểm thử không đạt: {[t]}")
    cong_cu["scripts/khac.py"] = {"kiem_thu": "tests/test_khac.py", "khong_dat": []}
    return {"cong_cu": cong_cu, "loi": loi + list(them_loi)}


def _bao_cao() -> dict:
    tc = []
    for ma in MA_MAY + ("H1", "B4"):
        kq = {"C10": "CHƯA KIỂM", "B5": "CHƯA KIỂM", "A5": "CHƯA KIỂM", "C6": "KHÔNG ĐẠT", "B4": "KHÔNG ĐẠT"}.get(ma, "ĐẠT")
        bc = {"tu_cam_da_nap": False, "so_vi_pham": 0, "so_tep_da_quet": 457} if ma == "A5" else {}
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
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    tt = tmp_path / "tom-tat.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tt))
    ma = xcn.main(["--bao-cao", str(p), "--nen", str(n)])
    return ma, tt.read_text(encoding="utf-8") if tt.exists() else ""


def test_bao_cao_nhu_tren_actions_dat(tmp_path, monkeypatch):
    ma, tt = _chay(tmp_path, _bao_cao(), monkeypatch)
    assert ma == 0
    assert "**Kết luận: ĐẠT**" in tt
    assert "| A5 | CHƯA KIỂM |" in tt and "| C6 | KHÔNG ĐẠT |" in tt


def test_a6_chi_hong_ca_nen_nhu_actions_chap_nhan(tmp_path, monkeypatch):
    bc = _dat(_bao_cao(), "A6", ket_qua="KHÔNG ĐẠT", bang_chung=_a6_hong(CA_NEN))
    ma, tt = _chay(tmp_path, bc, monkeypatch)
    assert ma == 0
    assert "| A6 | KHÔNG ĐẠT | chỉ hỏng ca trong tệp nền" in tt


def test_ma_ca_nen_khop_dinh_dang_tep_nen():
    assert xcn.ma_ca_nen("tests.test_a.TestLop::test_b[p]") == "tests/test_a.py::TestLop::test_b[p]"
    assert xcn.ma_ca_nen(CA_NEN[0]) == "tests/test_kiem_ho_so.py::test_quet_toan_cay_that_hop_le"


def test_a5_dat_cung_chap_nhan(tmp_path, monkeypatch):
    assert _chay(tmp_path, _dat(_bao_cao(), "A5", ket_qua="ĐẠT"), monkeypatch)[0] == 0


@pytest.mark.parametrize("ten, bc", [
    ("C7 JS hỏng", lambda b: _dat(b, "C7", ket_qua="KHÔNG ĐẠT")),
    ("C11 sàn quy tắc hỏng", lambda b: _dat(b, "C11", ket_qua="KHÔNG ĐẠT")),
    ("B8 chưa kiểm vì thiếu kho", lambda b: _dat(b, "B8", ket_qua="CHƯA KIỂM")),
    ("B2 chưa kiểm vì thiếu kho", lambda b: _dat(b, "B2", ket_qua="CHƯA KIỂM")),
    ("A5 không đạt", lambda b: _dat(b, "A5", ket_qua="KHÔNG ĐẠT")),
    ("A5 chưa kiểm mà có vi phạm", lambda b: _dat(b, "A5", bang_chung={"tu_cam_da_nap": False, "so_vi_pham": 2,
                                                                       "so_tep_da_quet": 457})),
    ("A5 chưa kiểm mà đã nạp từ cấm", lambda b: _dat(b, "A5", bang_chung={"tu_cam_da_nap": True, "so_vi_pham": 0,
                                                                          "so_tep_da_quet": 457})),
    ("A5 chưa kiểm mà quét 0 tệp", lambda b: _dat(b, "A5", bang_chung={"tu_cam_da_nap": False, "so_vi_pham": 0,
                                                                       "so_tep_da_quet": 0})),
    ("A5 chưa kiểm không bằng chứng", lambda b: _dat(b, "A5", bang_chung={})),
    ("C10 không đạt", lambda b: _dat(b, "C10", ket_qua="KHÔNG ĐẠT")),
    ("thiếu C12", lambda b: {**b, "tieu_chi": [x for x in b["tieu_chi"] if x["ma"] != "C12"]}),
    ("thiếu A5", lambda b: {**b, "tieu_chi": [x for x in b["tieu_chi"] if x["ma"] != "A5"]}),
    ("tiêu chí lặp", lambda b: {**b, "tieu_chi": b["tieu_chi"] + [dict(b["tieu_chi"][0])]}),
    ("báo cáo cổng đầy đủ", lambda b: {**b, "che_do": "day_du"}),
    ("A6 hỏng ca ngoài nền", lambda b: _dat(b, "A6", ket_qua="KHÔNG ĐẠT",
                                            bang_chung=_a6_hong(CA_NEN + ["tests.test_moi::test_hong"]))),
    ("A6 hỏng ca nền kèm thiếu ca đột biến", lambda b: _dat(b, "A6", ket_qua="KHÔNG ĐẠT", bang_chung=_a6_hong(
        CA_NEN, ("tests/test_khac.py không có ca đột biến",)))),
    ("A6 hỏng ca nền kèm công cụ chưa đăng ký", lambda b: _dat(b, "A6", ket_qua="KHÔNG ĐẠT", bang_chung=_a6_hong(
        CA_NEN, ("công cụ mới chưa đăng ký kiểm thử đột biến (CONG_CU_MOI): scripts/x.py",)))),
    ("A6 không đạt không có lỗi nào", lambda b: _dat(b, "A6", ket_qua="KHÔNG ĐẠT", bang_chung={"cong_cu": {}, "loi": []})),
    ("A6 lỗi ca hỏng mà không có danh sách ca", lambda b: _dat(b, "A6", ket_qua="KHÔNG ĐẠT", bang_chung={
        "cong_cu": {}, "loi": ["tests/test_kiem_ho_so.py có kiểm thử không đạt: []"]})),
    ("A6 chưa kiểm", lambda b: _dat(b, "A6", ket_qua="CHƯA KIỂM")),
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
    n = tmp_path / "nen.txt"
    n.write_text(NEN, encoding="utf-8")
    assert xcn.main(["--bao-cao", str(tmp_path / "khong-co.json"), "--nen", str(n)]) == 1


def test_khong_co_tep_nen_khong_dat(tmp_path):
    p = tmp_path / "cong.json"
    p.write_text(json.dumps(_bao_cao(), ensure_ascii=False), encoding="utf-8")
    assert xcn.main(["--bao-cao", str(p), "--nen", str(tmp_path / "khong-co.txt")]) == 1


def test_ca_co_y_sai_a6_bo_qua_moi_ca_hong_thi_truot():
    """Cố ý sai: bộ xét chấp nhận mọi A6 KHÔNG ĐẠT có lỗi «ca không đạt» mà không so tệp nền thì ca mới hỏng lọt.
    Bộ xét thật phải bắt."""
    def a6_sai(x, nen):
        return all(xcn.RE_A6_CA_HONG.match(l) for l in x["bang_chung"]["loi"]), []
    x = {"ma": "A6", "ket_qua": "KHÔNG ĐẠT", "bang_chung": _a6_hong(CA_NEN + ["tests.test_moi::test_hong"])}
    nen = {xcn.ma_ca_nen(t) for t in CA_NEN}
    assert a6_sai(x, nen)[0] is True
    assert xcn.a6_chi_ca_nen(x, nen) == (False, ["tests.test_moi::test_hong"])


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
