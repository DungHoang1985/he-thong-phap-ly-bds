"""tests/test_do_dieu_dich.py
Thước đo "Điều đích lọt ngữ cảnh" (scripts/do_dieu_dich.py; Đ3 rà soát 08/11/2026; cổng GĐ2b B8).

Phần chạy thật: hai bộ câu hỏi đã khóa (tests/cau_hoi_kiem/) trên kho ngữ liệu, thư viện và chỉ mục tìm kiếm thật —
tim_dieu.py và trợ lý chat (node) phải đạt ngưỡng anh Dũng chọn 10/11/2026. Phần đột biến: sửa tệp câu hỏi sau khi
khóa, bỏ người duyệt, bỏ nhận tên văn bản, bỏ đồ thị dẫn chiếu, bỏ hàng sửa đổi, bỏ phần mở rộng, công cụ tìm trả rỗng,
trợ lý mất một Điều đích, thiếu thư viện, node hỏng → thước đo phải báo không đạt; ranh giới ngưỡng tỷ lệ.
Giới hạn đã biết (đo 10/11/2026): bỏ bảng từ thông dụng thì thước đo KHÔNG tụt (Điều đích của C02 vẫn lọt qua phần mở
rộng); bộ mới đạt 13/13 ngay ở danh sách chính và không tụt với các đột biến trên — bộ mới chưa đủ khó cho tim_dieu.py.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.do_dieu_dich as dd
import scripts.tim_dieu as td


class KhoRong:
    """Công cụ tìm giả: không tìm thấy Điều nào."""
    loi_hieu_luc = ""

    def tim(self, cau, ngay, hom_nay=None):
        return {"ket_qua": []}

    def cac_ma(self, kq):
        return []


def tro_ly_rong(cau):
    return {q["ma"]: [] for q in cau}


def du_dich(cau):
    """Ngữ cảnh giả chứa đủ mọi Điều đích."""
    return {q["ma"]: list(q["dich"]) for q in cau}


class KhoDu(KhoRong):
    """Công cụ tìm giả: trả đúng các Điều đích của câu (tra theo câu hỏi)."""

    def __init__(self, bo):
        self.theo_cau = {q["hoi"]: [d for d in q["dich"]] for b in bo.values() for q in b["cau"]}

    def tim(self, cau, ngay, hom_nay=None):
        return {"ket_qua": self.theo_cau[cau]}

    def cac_ma(self, kq):
        return list(kq["ket_qua"])


def goc_tam(tmp_path: Path) -> Path:
    goc = tmp_path / "goc"
    shutil.copytree(ROOT / dd.THU_MUC_CAU, goc / dd.THU_MUC_CAU)
    return goc


@pytest.fixture(scope="module")
def kho_that():
    return td.nap(ROOT)


@pytest.fixture(scope="module")
def bo_that():
    return dd.doc_bo(ROOT)


@pytest.fixture(scope="module")
def ngu_canh_tro_ly(bo_that):
    return {ten: dd.do_tro_ly_chat(b["cau"], ROOT) for ten, b in bo_that.items()}


# ------------------------------------------------------------------ chạy thật

def test_that_hai_bo_khop_khoa_du_cau_du_dich(bo_that):
    assert {t: len(b["cau"]) for t, b in bo_that.items()} == {"ba": 12, "bon": 12, "cu": 16, "moi": 10, "nam": 12}
    assert {t: sum(len(q["dich"]) for q in b["cau"]) for t, b in bo_that.items()} == {"ba": 16, "bon": 16, "cu": 25, "moi": 13, "nam": 14}
    assert {t: b["ngay"].isoformat() for t, b in bo_that.items()} == {"ba": "2026-11-10", "bon": "2026-11-11", "cu": "2026-11-08", "moi": "2026-11-10",
                                                                         "nam": "2026-11-12"}
    assert all(b["nguoi_duyet"] == "Dũng" for b in bo_that.values())


def test_that_dieu_dich_la_ma_co_that_trong_kho_ngu_lieu(bo_that, kho_that):
    co = {dd.ma_gach(m) for m in kho_that.don_vi}
    assert [d for b in bo_that.values() for q in b["cau"] for d in q["dich"] if d not in co] == []


def test_that_ca_hai_duong_dat_nguong_tren_ca_hai_bo(kho_that):
    bc = dd.kiem(ROOT, kho_tim=kho_that)
    assert bc["dat"] and bc["khoa_khop"] and bc["loi"] == [], dd.in_chu(bc)
    assert bc["bo"]["cu"]["tim_dieu"]["lot"] == 25 and bc["bo"]["cu"]["tim_dieu"]["cau_du"] == 14
    assert bc["bo"]["moi"]["tim_dieu"]["lot"] >= 11 and bc["bo"]["moi"]["tim_dieu"]["tong"] == 13
    assert bc["bo"]["cu"]["tro_ly"]["lot"] >= 17 and bc["bo"]["moi"]["tro_ly"]["lot"] >= 6
    assert bc["bo"]["ba"]["tim_dieu"]["lot"] == 16 and bc["bo"]["ba"]["tro_ly"]["lot"] >= 8 and bc["bo"]["ba"]["tim_dieu"]["tong"] == 16
    assert bc["bo"]["bon"]["tim_dieu"]["lot"] >= 13 and bc["bo"]["bon"]["tro_ly"]["lot"] >= 6 and bc["bo"]["bon"]["tim_dieu"]["tong"] == 16
    assert bc["bo"]["nam"]["tim_dieu"]["lot"] >= 13 and bc["bo"]["nam"]["tro_ly"]["lot"] >= 7 and bc["bo"]["nam"]["tim_dieu"]["tong"] == 14


def test_that_chay_dong_lenh():
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "do_dieu_dich.py"), "--json"],
                       capture_output=True, timeout=600, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    bc = json.loads(r.stdout.decode("utf-8"))
    assert bc["dat"] is True and set(bc["bo"]) == {"ba", "bon", "cu", "moi", "nam"}


def test_nguong_la_muc_anh_dung_chon_va_khop_quy_tac():
    assert dd.NGUONG == {"tim_dieu": {"cu": ("so", 25), "moi": ("ty_le", 0.8), "ba": ("so", 16), "bon": ("so", 13),
                                      "nam": ("so", 13)},
                         "tro_ly": {"cu": ("so", 17), "moi": ("so", 6), "ba": ("so", 8), "bon": ("so", 6), "nam": ("so", 7)}}
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    dong = next(d for d in s.splitlines() if d.startswith("| B8 |"))
    assert all(x in dong for x in ("25/25", "≥ 80%", "bộ ba 16/16", "bộ bốn ≥ 13/16", "≥ 17/25", "≥ 6/13", "≥ 8/16", "bộ bốn ≥ 6/16",
                                 "bộ năm ≥ 13/14", "bộ năm ≥ 7/14"))


# ------------------------------------------------------------------ đếm, ngưỡng

def test_toi_thieu_theo_so_va_ty_le():
    assert dd.toi_thieu(("so", 17), 25) == 17
    assert dd.toi_thieu(("ty_le", 0.8), 13) == 11
    assert dd.toi_thieu(("ty_le", 0.8), 10) == 8
    assert dd.toi_thieu(("ty_le", 1.0), 25) == 25
    with pytest.raises(dd.LoiDo):
        dd.toi_thieu(("la", 1), 5)


def test_cham_dem_dich_lot_cau_du_va_bo_cau_khong_dich():
    cau = [{"ma": "X1", "dich": ["A-D1", "A-D2"]}, {"ma": "X2", "dich": ["B-D1"]}, {"ma": "X3", "dich": []}]
    k = dd.cham(cau, {"X1": ["A-D1", "Z-D9"], "X2": ["B-D1"], "X3": ["A-D1"]}, ("so", 2))
    assert (k["lot"], k["tong"], k["cau_du"], k["cau_co_dich"]) == (2, 3, 1, 2)
    assert k["thieu"] == {"X1": ["A-D2"]} and k["dat"] is True and k["nguong"] == "≥ 2/3"


def test_dot_bien_ranh_gioi_nguong_ty_le_80_phan_tram():
    cau = [{"ma": f"X{i}", "dich": [f"A-D{i}"]} for i in range(13)]
    co = {f"X{i}": [f"A-D{i}"] for i in range(11)}
    assert dd.cham(cau, co, ("ty_le", 0.8))["dat"] is True
    co.pop("X10")
    k = dd.cham(cau, co, ("ty_le", 0.8))
    assert k["dat"] is False and (k["lot"], k["toi_thieu"]) == (10, 11)


def test_dot_bien_bo_khong_co_dieu_dich_nao_la_khong_dat():
    assert dd.cham([{"ma": "X", "dich": []}], {"X": ["A-D1"]}, ("so", 0))["dat"] is False


# ------------------------------------------------------------------ đột biến: khóa băm

def test_goc_tam_nguyen_ven_thi_dat(tmp_path, bo_that):
    bc = dd.kiem(goc_tam(tmp_path), kho_tim=KhoDu(bo_that), tro_ly=du_dich)
    assert bc["dat"] is True and bc["bo"]["moi"]["tim_dieu"]["lot"] == 13


def test_dot_bien_sua_cau_hoi_sau_khi_khoa_la_khong_dat(tmp_path, bo_that):
    goc = goc_tam(tmp_path)
    p = goc / dd.THU_MUC_CAU / "bo-moi.json"
    s = p.read_bytes().decode("utf-8")
    assert '"dich":["L31-2024-QH15-D81"]' in s
    p.write_bytes(s.replace('"dich":["L31-2024-QH15-D81"]', '"dich":[]', 1).encode("utf-8"))
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that), tro_ly=du_dich)
    assert bc["dat"] is False and bc["khoa_khop"] is False and "lệch mã băm bo-moi.json" in bc["loi"][0]


def test_dot_bien_sua_dap_an_sau_khi_khoa_la_khong_dat(tmp_path, bo_that):
    goc = goc_tam(tmp_path)
    p = goc / dd.THU_MUC_CAU / "dap-an-bo-cu.md"
    p.write_bytes(p.read_bytes() + b"\n")
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that), tro_ly=du_dich)
    assert bc["dat"] is False and "lệch mã băm dap-an-bo-cu.md" in bc["loi"][0]


def test_dot_bien_thieu_tep_bo_cau_la_khong_dat(tmp_path, bo_that):
    goc = goc_tam(tmp_path)
    (goc / dd.THU_MUC_CAU / "bo-cu.json").rename(goc / dd.THU_MUC_CAU / "bo-cu.cat")
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that), tro_ly=du_dich)
    assert bc["dat"] is False and "thiếu bo-cu.json" in bc["loi"][0]


def test_dot_bien_khoa_khong_co_nguoi_duyet_la_khong_dat(tmp_path, bo_that):
    goc = goc_tam(tmp_path)
    p = goc / dd.THU_MUC_CAU / dd.TEP_KHOA
    khoa = json.loads(p.read_text(encoding="utf-8"))
    khoa["bo"]["moi"]["nguoi_duyet"] = ""
    p.write_text(json.dumps(khoa, ensure_ascii=False), encoding="utf-8")
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that), tro_ly=du_dich)
    assert bc["dat"] is False and "người duyệt" in bc["loi"][0]


def test_dot_bien_khong_co_tep_khoa_la_khong_dat(tmp_path):
    bc = dd.kiem(tmp_path, kho_tim=KhoRong(), tro_ly=tro_ly_rong)
    assert bc["dat"] is False and bc["khoa_khop"] is False


# ------------------------------------------------------------------ đột biến: công cụ tìm

def test_dot_bien_cong_cu_tim_tra_rong_la_khong_dat(tmp_path):
    bc = dd.kiem(goc_tam(tmp_path), kho_tim=KhoRong(), tro_ly=du_dich)
    assert bc["dat"] is False and bc["bo"]["cu"]["tim_dieu"]["lot"] == 0 and bc["bo"]["cu"]["tro_ly"]["dat"] is True
    assert len(bc["loi"]) == len(dd.NGUONG["tim_dieu"]) == 5


def test_dot_bien_bo_nhan_ten_van_ban_thi_bo_cu_tut(kho_that, monkeypatch):
    monkeypatch.setattr(kho_that, "ten", [])
    monkeypatch.setattr(kho_that, "theo_so", {})
    bc = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    k = bc["bo"]["cu"]["tim_dieu"]
    assert bc["dat"] is False and k["lot"] < 25 and {"C03", "C14"} <= set(k["thieu"])


def test_dot_bien_bo_do_thi_dan_chieu_thi_bo_cu_tut(kho_that, monkeypatch):
    monkeypatch.setattr(kho_that, "di", {})
    monkeypatch.setattr(kho_that, "den", {})
    bc = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    k = bc["bo"]["cu"]["tim_dieu"]
    assert bc["dat"] is False and k["lot"] < 25 and "C05" in k["thieu"]


def test_dot_bien_bo_hang_sua_doi_thi_bo_cu_tut(kho_that, monkeypatch):
    goc = kho_that._mo_rong
    monkeypatch.setattr(kho_that, "_mo_rong", lambda *a, **kw: {**goc(*a, **kw), "sua_doi": []})
    bc = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    k = bc["bo"]["cu"]["tim_dieu"]
    assert bc["dat"] is False and k["lot"] < 25 and {"C06", "C07"} <= set(k["thieu"])


def test_dot_bien_bo_phan_mo_rong_thi_bo_cu_tut(kho_that, monkeypatch):
    monkeypatch.setattr(kho_that, "cac_ma", lambda kq: [r["ma"] for r in kq["ket_qua"]])
    bc = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    assert bc["dat"] is False and bc["bo"]["cu"]["tim_dieu"]["lot"] < 25


def test_dot_bien_thieu_thu_vien_la_khong_dat(tmp_path):
    kho = KhoRong()
    kho.loi_hieu_luc = "LoiThuVien: không thấy thư viện"
    bc = dd.kiem(goc_tam(tmp_path), kho_tim=kho, tro_ly=du_dich)
    assert bc["dat"] is False and "không tra được hiệu lực" in bc["loi"][0] and bc["bo"] == {}


# ------------------------------------------------------------------ đột biến: trợ lý chat

def test_dot_bien_tro_ly_mat_mot_dieu_dich_dang_co_la_khong_dat(kho_that, ngu_canh_tro_ly, bo_that):
    cu = {ma: list(v) for ma, v in ngu_canh_tro_ly["cu"].items()}
    q = next(q for q in bo_that["cu"]["cau"] if q["dich"] and all(d in cu[q["ma"]] for d in q["dich"]))
    truoc = dd.cham(bo_that["cu"]["cau"], cu, dd.NGUONG["tro_ly"]["cu"])
    assert truoc["lot"] == 17 and truoc["dat"] is True
    cu[q["ma"]].remove(q["dich"][0])
    sau = dd.cham(bo_that["cu"]["cau"], cu, dd.NGUONG["tro_ly"]["cu"])
    assert sau["lot"] == 16 and sau["dat"] is False


def test_dot_bien_tro_ly_khong_tim_duoc_gi_la_khong_dat(tmp_path, bo_that):
    bc = dd.kiem(goc_tam(tmp_path), kho_tim=KhoDu(bo_that), tro_ly=tro_ly_rong)
    assert bc["dat"] is False and bc["bo"]["moi"]["tro_ly"]["lot"] == 0 and bc["bo"]["moi"]["tim_dieu"]["dat"] is True


def test_dot_bien_node_hong_la_khong_dat(tmp_path, bo_that, monkeypatch):
    monkeypatch.setattr(dd, "MA_NODE_TRO_LY", "process.stderr.write('hong'); process.exit(3)")
    goc = goc_tam(tmp_path)
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that), tro_ly=lambda cau: dd.do_tro_ly_chat(cau, ROOT))
    assert bc["dat"] is False and "node lỗi" in bc["loi"][0]


def test_dot_bien_thieu_chi_muc_tro_ly_la_khong_dat(tmp_path, bo_that):
    goc = goc_tam(tmp_path)
    bc = dd.kiem(goc, kho_tim=KhoDu(bo_that))
    assert bc["dat"] is False and "thiếu tệp của trợ lý chat" in bc["loi"][0]
