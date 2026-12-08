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
    # E-N3-03: bộ ba tim_dieu 16 → 15 (N05 mất Điều 127 Luật Doanh nghiệp do IDF «chuyển nhượng» giảm sau N3).
    assert bc["bo"]["ba"]["tim_dieu"]["lot"] >= 15 and bc["bo"]["ba"]["tro_ly"]["lot"] >= 8 and bc["bo"]["ba"]["tim_dieu"]["tong"] == 16
    assert bc["bo"]["bon"]["tim_dieu"]["lot"] >= 10 and bc["bo"]["bon"]["tro_ly"]["lot"] >= 6 and bc["bo"]["bon"]["tim_dieu"]["tong"] == 16
    assert bc["bo"]["nam"]["tim_dieu"]["lot"] >= 13 and bc["bo"]["nam"]["tro_ly"]["lot"] >= 7 and bc["bo"]["nam"]["tim_dieu"]["tong"] == 14


def test_that_chay_dong_lenh():
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "do_dieu_dich.py"), "--json"],
                       capture_output=True, timeout=600, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    bc = json.loads(r.stdout.decode("utf-8"))
    assert bc["dat"] is True and set(bc["bo"]) == {"ba", "bon", "cu", "moi", "nam"}


def test_nguong_la_muc_anh_dung_chon_va_khop_quy_tac():
    assert dd.NGUONG == {"tim_dieu": {"cu": ("so", 25), "moi": ("ty_le", 0.8), "ba": ("so", 15), "bon": ("so", 10),
                                      "nam": ("so", 13)},
                         "tro_ly": {"cu": ("so", 20), "moi": ("so", 12), "ba": ("so", 13), "bon": ("so", 9), "nam": ("so", 12)}}
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    dong = next(d for d in s.splitlines() if d.startswith("| B8 |"))
    assert all(x in dong for x in ("25/25", "≥ 80%", "bộ ba ≥ 15/16", "bộ bốn ≥ 10/16", "≥ 20/25", "≥ 12/13", "≥ 13/16", "bộ bốn ≥ 9/16",
                                 "bộ năm ≥ 13/14", "bộ năm ≥ 12/14"))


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
    assert bc["dat"] is False and k["lot"] < 25 and "C03" in k["thieu"]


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
    assert truoc["lot"] == 20 and truoc["dat"] is True  # E-N2-10
    cu[q["ma"]].remove(q["dich"][0])
    sau = dd.cham(bo_that["cu"]["cau"], cu, dd.NGUONG["tro_ly"]["cu"])
    assert sau["lot"] == 19 and sau["dat"] is False


def test_san_tro_ly_dung_bang_so_do_va_mat_them_mot_dieu_o_moi_bo_thi_truot(bo_that):
    """E-N2-10 (kiểm toán 09): sàn ngữ cảnh AI đúng bằng số đo tại ngày hỏi của bộ, không đệm; ở BẤT KỲ bộ nào mất
    thêm 1 Điều đích đang lọt thì phép chấm phải trượt."""
    for ten, b in bo_that.items():
        co = {ma: list(v) for ma, v in dd.do_tro_ly_chat(b["cau"], ROOT, b["ngay"]).items()}
        k = dd.cham(b["cau"], co, dd.NGUONG["tro_ly"][ten])
        assert k["dat"] and k["lot"] == k["toi_thieu"], (ten, k["lot"], k["toi_thieu"])
        q = next(q for q in b["cau"] if any(d in co[q["ma"]] for d in q["dich"]))
        co[q["ma"]].remove(next(d for d in q["dich"] if d in co[q["ma"]]))
        sau = dd.cham(b["cau"], co, dd.NGUONG["tro_ly"][ten])
        assert sau["lot"] == k["lot"] - 1 and sau["dat"] is False, (ten, sau["lot"])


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


# ------------------------------------------------------------------ ô «Tìm Điều» (K3b N2, E-K3-03)

def test_that_o_tim_dieu_dat_cung_san_tim_dieu_va_bao_danh_sach_chinh():
    """E-K3-03: ô «Tìm Điều» (lõi web loi_tim.js) đo trên 5 bộ, sàn bằng sàn tim_dieu.py; báo kèm số lọt danh sách
    chính. Số đo 13/11/2026: 25/13/16/13/13 = 80/84 (danh sách chính 20/13/13/11/10 = 67/84)."""
    web = dd.kiem_o_tim_dieu(ROOT)
    assert web["dat"] and web["khoa_khop"] and web["loi"] == [], web["loi"]
    assert dd.NGUONG_O_TIM_DIEU == dd.NGUONG["tim_dieu"]
    lot = {ten: b["o_tim_dieu"]["lot"] for ten, b in web["bo"].items()}
    assert lot["cu"] == 25 and lot["ba"] >= 15 and lot["moi"] >= 11 and lot["bon"] >= 10 and lot["nam"] >= 13, lot
    assert all(b["o_tim_dieu"]["lot_danh_sach_chinh"] <= b["o_tim_dieu"]["lot"] for b in web["bo"].values())


def test_dot_bien_o_tim_dieu_mat_mot_dieu_dich_la_khong_dat(bo_that):
    def do_thieu(cau, ngay):
        ra = {q["ma"]: {"cac_ma": list(q["dich"]), "chinh": list(q["dich"])} for q in cau}
        for q in cau:
            if q["dich"]:
                ra[q["ma"]]["cac_ma"] = ra[q["ma"]]["cac_ma"][1:]
                break
        return ra
    du = dd.kiem_o_tim_dieu(ROOT, do=lambda cau, ngay: {q["ma"]: {"cac_ma": list(q["dich"]), "chinh": []} for q in cau})
    assert du["dat"] is True
    thieu = dd.kiem_o_tim_dieu(ROOT, do=do_thieu)
    assert thieu["dat"] is False and any("ô Tìm Điều" in x for x in thieu["loi"])


def test_dot_bien_o_tim_dieu_thieu_tep_lo_i_web_la_khong_dat(tmp_path):
    (tmp_path / "tests").mkdir()
    shutil.copytree(ROOT / "tests" / "cau_hoi_kiem", tmp_path / "tests" / "cau_hoi_kiem")
    web = dd.kiem_o_tim_dieu(tmp_path)
    assert web["dat"] is False and any("ô Tìm Điều" in x for x in web["loi"])


def test_ngu_canh_ai_tuy_chon_lay_tu_loi_chung_khong_tut():
    """Đường «tro_ly» nay đo ngữ cảnh của AI tùy chọn (tắt sẵn) — 8 Điều đầu của lõi chung tại ngày hỏi. Số đo
    13/11/2026: 20/13/11/10/9 = 63/84 (trợ lý cũ 44/84); sàn cũ giữ nguyên."""
    bo = dd.doc_bo(ROOT)
    tong = 0
    for ten, b in bo.items():
        k = dd.cham(b["cau"], dd.do_tro_ly_chat(b["cau"], ROOT, b["ngay"]), dd.NGUONG["tro_ly"][ten])
        assert k["dat"], (ten, k["lot"], k["nguong"])
        tong += k["lot"]
    assert tong >= 60


def test_quy_tac_ghi_b8_do_o_tim_dieu_e_k3_03():
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    dong = next(d for d in s.splitlines() if d.startswith("| B8 |"))
    assert "ô Tìm Điều" in dong and "ngang hàng" in dong and "E-K3-03" in s


# ------------------------------------------------------------------ bộ sáu (N1 (d), 25/11/2026)
# 12 câu viết mù phủ 9 văn bản N1, khóa ở 9c78fcc; mỗi câu có ngày hỏi riêng; sàn = số đo lần đầu sau khi khóa.

def test_that_bo_sau_khop_khoa_ngay_rieng_du_dich():
    b = dd.doc_bo_sau(ROOT)
    assert len(b["cau"]) == 12 and sum(len(q["dich"]) for q in b["cau"]) == 22 and b["nguoi_duyet"] == "Dũng"
    assert b["ngay_duyet"] == "2026-11-25" and b["ngay"].isoformat() == "2026-11-24"
    van_ban = {d.split("-D")[0] for q in b["cau"] for d in q["dich"]}
    assert len(van_ban) >= 7, van_ban
    assert len(dd.nhom_theo_ngay(b["cau"], b["ngay"])) >= 4


def test_that_bo_sau_ba_duong_dat_san_va_kiem_do_that_co_bo_sau(kho_that):
    sau = dd.kiem_bo_sau(ROOT, kho_tim=kho_that)
    assert sau["dat"] is True and sau["loi"] == [], sau["loi"]
    assert sau["tim_dieu"]["lot"] >= 19 and sau["o_tim_dieu"]["lot"] >= 19 and sau["tim_dieu"]["tong"] == 22  # E-N2-05
    assert sau["tro_ly"]["lot"] >= 16  # E-P080-03, E-N2-05, E-N3-03
    bc = dd.kiem(ROOT)
    assert bc["dat"] is True and bc["bo_sau"]["dat"] is True and set(bc["bo"]) == set(dd.NGUONG["tim_dieu"])


def test_san_bo_sau_la_so_do_lan_dau_va_khop_quy_tac():
    assert dd.NGUONG_BO_SAU == {"tim_dieu": ("so", 19), "tro_ly": ("so", 16), "o_tim_dieu": ("so", 19)}
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    dong = next(d for d in s.splitlines() if d.startswith("| B8 |"))
    assert "bộ sáu ≥ 19/22" in dong and "bộ sáu ≥ 16/22" in dong


class KhoGhiNgay(KhoRong):
    """Công cụ tìm giả: trả đủ Điều đích chỉ khi được gọi đúng ngày hỏi của câu; ghi lại ngày đã gọi."""

    def __init__(self, cau):
        self.theo_cau = {q["hoi"]: q for q in cau}
        self.goi: list[tuple[str, str]] = []

    def tim(self, cau, ngay, hom_nay=None):
        q = self.theo_cau[cau]
        self.goi.append((q["ma"], ngay.isoformat()))
        return {"ket_qua": list(q["dich"]) if ngay.isoformat() == q.get("ngay", "2026-11-24") else []}

    def cac_ma(self, kq):
        return [d.replace("-D", "::D", 1) for d in kq["ket_qua"]]


def _du_theo_ngay(cau, ngay):
    return {q["ma"]: list(q["dich"]) if ngay.isoformat() == q.get("ngay", "2026-11-24") else [] for q in cau}


def test_dot_bien_bo_sau_do_sai_ngay_hoi_la_khong_dat(monkeypatch):
    """Ba đường phải được gọi tại ngày hỏi của TỪNG câu; đo cả bộ tại ngày của bộ (cách năm bộ cũ) → không đạt."""
    b = dd.doc_bo_sau(ROOT)
    kho = KhoGhiNgay(b["cau"])
    o_tim = lambda cau, ngay: {m: {"cac_ma": v, "chinh": v} for m, v in _du_theo_ngay(cau, ngay).items()}
    du = dd.kiem_bo_sau(ROOT, kho_tim=kho, tro_ly=_du_theo_ngay, o_tim=o_tim)
    assert du["dat"] is True, du["loi"]
    assert sorted(kho.goi) == sorted((q["ma"], q.get("ngay", "2026-11-24")) for q in b["cau"])
    monkeypatch.setattr(dd, "nhom_theo_ngay", lambda cau, ngay_bo: {ngay_bo: list(cau)})
    sai = dd.kiem_bo_sau(ROOT, kho_tim=KhoGhiNgay(b["cau"]), tro_ly=_du_theo_ngay, o_tim=o_tim)
    assert sai["dat"] is False and all(any(f"bộ sau, {d}" in x for x in sai["loi"]) for d in dd.DUONG_BO_SAU)


def test_dot_bien_bo_sau_mat_mot_dieu_dich_tung_duong_la_khong_dat():
    b = dd.doc_bo_sau(ROOT)
    o_du = lambda cau, ngay: {m: {"cac_ma": v, "chinh": v} for m, v in _du_theo_ngay(cau, ngay).items()}

    def mat(f, n):
        """Bỏ n Điều đích đầu tiên (theo thứ tự câu) khỏi kết quả của đường f — tụt ngay dưới sàn của đường."""
        con = {"n": n}

        def g(cau, ngay):
            ra = f(cau, ngay)
            for q in sorted(cau, key=lambda q: q["ma"]):
                v = ra.get(q["ma"])
                ds = v["cac_ma"] if isinstance(v, dict) else v
                while ds and con["n"] > 0:
                    ds.pop(0)
                    con["n"] -= 1
            return ra
        return g
    # bỏ vừa đủ để tụt ngay dưới sàn của đường (sàn đọc từ NGUONG_BO_SAU: E-P080-03, E-N2-05)
    n_ai, n_o = (22 - int(dd.NGUONG_BO_SAU[d][1]) + 1 for d in ("tro_ly", "o_tim_dieu"))
    for duong, n, kw in (("tro_ly", n_ai, {"tro_ly": mat(_du_theo_ngay, n_ai), "o_tim": o_du}),
                         ("o_tim_dieu", n_o, {"tro_ly": _du_theo_ngay, "o_tim": mat(o_du, n_o)})):
        r = dd.kiem_bo_sau(ROOT, kho_tim=KhoGhiNgay(b["cau"]), **kw)
        assert r["dat"] is False and r[duong]["lot"] == 22 - n and any(f"bộ sau, {duong}" in x for x in r["loi"]), duong
    r = dd.kiem_bo_sau(ROOT, kho_tim=KhoRong(), tro_ly=_du_theo_ngay, o_tim=o_du)
    assert r["dat"] is False and r["tim_dieu"]["lot"] == 0


def test_dot_bien_bo_sau_sua_tep_sau_khi_khoa_hoac_bo_khoi_khoa_la_khong_dat(tmp_path):
    goc = goc_tam(tmp_path)
    p = goc / dd.THU_MUC_CAU / "bo-sau.json"
    p.write_bytes(p.read_bytes().replace("Thủ tướng".encode("utf-8"), "Quốc hội".encode("utf-8"), 1))
    r = dd.kiem_bo_sau(goc, kho_tim=KhoRong(), tro_ly=du_dich_ngay, o_tim=o_tim_du)
    assert r["dat"] is False and r["khoa_khop"] is False and "lệch mã băm bo-sau.json" in r["loi"][0]
    tk = goc / dd.THU_MUC_CAU / dd.TEP_KHOA
    k = json.loads(tk.read_text(encoding="utf-8"))
    del k["bo"]["sau"]
    tk.write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    r = dd.kiem_bo_sau(goc, kho_tim=KhoRong(), tro_ly=du_dich_ngay, o_tim=o_tim_du)
    assert r["dat"] is False and "khóa thiếu bộ sau" in r["loi"][0]


def du_dich_ngay(cau, ngay):
    return {q["ma"]: list(q["dich"]) for q in cau}


def o_tim_du(cau, ngay):
    return {q["ma"]: {"cac_ma": list(q["dich"]), "chinh": []} for q in cau}


# ------------------------------------------------------------------ bộ bảy (đợt B8-N2, 08/12/2026)
# 58 câu viết mù qua lô API, khóa ở baa8674 trước lần đo đầu; đã dùng đo chốt C2 nên chỉ là bộ chống tụt (kiểm toán 18).
# Sàn = số đo thật lần đầu qua node trên 7361e60: tim_dieu 59/73, ngữ cảnh AI 48/73, ô Tìm Điều 59/73.

def test_that_bo_bay_khop_khoa_ngay_rieng_du_dich(kho_that):
    b = dd.doc_bo_sau(ROOT, dd.BO_BAY)
    assert len(b["cau"]) == 58 and sum(len(q["dich"]) for q in b["cau"]) == 73
    assert b["nguoi_duyet"] == "Claude (theo ủy quyền anh Dũng 06/12/2026)" and b["ngay_duyet"] == "2026-12-08"
    assert b["ngay"].isoformat() == "2026-12-07" and len(dd.nhom_theo_ngay(b["cau"], b["ngay"])) >= 3
    co = {dd.ma_gach(m) for m in kho_that.don_vi}
    assert [d for q in b["cau"] for d in q["dich"] if d not in co] == []
    assert len({d.split("-D")[0] for q in b["cau"] for d in q["dich"]}) >= 20


def test_that_bo_bay_ba_duong_dat_san_va_kiem_do_that_co_bo_bay(kho_that):
    bay = dd.kiem_bo_bay(ROOT, kho_tim=kho_that)
    assert bay["dat"] is True and bay["loi"] == [], bay["loi"]
    assert bay["tim_dieu"]["tong"] == 73 and bay["tim_dieu"]["lot"] >= 59 and bay["o_tim_dieu"]["lot"] >= 59
    assert bay["tro_ly"]["lot"] >= 48
    bc = dd.kiem(ROOT)
    assert bc["dat"] is True and bc["bo_bay"]["dat"] is True and "bay" not in bc["bo"]


def test_san_bo_bay_la_so_do_lan_dau_va_khop_quy_tac():
    assert dd.NGUONG_BO_BAY == {"tim_dieu": ("so", 59), "tro_ly": ("so", 48), "o_tim_dieu": ("so", 59)}
    assert "bay" not in dd.NGUONG["tim_dieu"] and "bay" not in dd.NGUONG_O_TIM_DIEU
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    dong = next(d for d in s.splitlines() if d.startswith("| B8 |"))
    assert "bộ bảy ≥ 59/73" in dong and "bộ bảy ≥ 48/73" in dong


def _du_bay(cau, ngay):
    return {q["ma"]: list(q["dich"]) if ngay.isoformat() == q["ngay"] else [] for q in cau}


def _o_bay(cau, ngay):
    return {m: {"cac_ma": v, "chinh": v} for m, v in _du_bay(cau, ngay).items()}


class KhoGhiNgayBay(KhoGhiNgay):
    def tim(self, cau, ngay, hom_nay=None):
        q = self.theo_cau[cau]
        self.goi.append((q["ma"], ngay.isoformat()))
        return {"ket_qua": list(q["dich"]) if ngay.isoformat() == q["ngay"] else []}


def test_dot_bien_bo_bay_mat_mot_dieu_dich_tung_duong_la_khong_dat():
    b = dd.doc_bo_sau(ROOT, dd.BO_BAY)
    du = dd.kiem_bo_bay(ROOT, kho_tim=KhoGhiNgayBay(b["cau"]), tro_ly=_du_bay, o_tim=_o_bay)
    assert du["dat"] is True, du["loi"]

    def mat(f, n):
        con = {"n": n}

        def g(cau, ngay):
            ra = f(cau, ngay)
            for q in sorted(cau, key=lambda q: q["ma"]):
                v = ra.get(q["ma"])
                ds = v["cac_ma"] if isinstance(v, dict) else v
                while ds and con["n"] > 0:
                    ds.pop(0)
                    con["n"] -= 1
            return ra
        return g

    class KhoMat(KhoGhiNgayBay):
        """tim_dieu giả bỏ n Điều đích đầu (theo mã câu) — tụt ngay dưới sàn."""

        def __init__(self, cau, n):
            super().__init__(cau)
            self.bo = {q["ma"] for q in sorted(cau, key=lambda q: q["ma"])[:n]}

        def tim(self, cau, ngay, hom_nay=None):
            kq = super().tim(cau, ngay, hom_nay)
            return {"ket_qua": [] if self.theo_cau[cau]["ma"] in self.bo else kq["ket_qua"]}

    n_tim, n_ai, n_o = (73 - int(dd.NGUONG_BO_BAY[d][1]) + 1 for d in dd.DUONG_BO_BAY)
    for duong, kw in (("tro_ly", {"kho_tim": KhoGhiNgayBay(b["cau"]), "tro_ly": mat(_du_bay, n_ai), "o_tim": _o_bay}),
                      ("o_tim_dieu", {"kho_tim": KhoGhiNgayBay(b["cau"]), "tro_ly": _du_bay,
                                      "o_tim": mat(_o_bay, n_o)}),
                      ("tim_dieu", {"kho_tim": KhoMat(b["cau"], n_tim), "tro_ly": _du_bay, "o_tim": _o_bay})):
        r = dd.kiem_bo_bay(ROOT, **kw)
        assert r["dat"] is False and r[duong]["lot"] < int(dd.NGUONG_BO_BAY[duong][1]), duong
        assert any(f"bộ bay, {duong}" in x for x in r["loi"]), duong
        assert all(r[d]["dat"] for d in dd.DUONG_BO_BAY if d != duong), duong


def test_dot_bien_bo_bay_do_sai_ngay_hoi_la_khong_dat(monkeypatch):
    b = dd.doc_bo_sau(ROOT, dd.BO_BAY)
    kho = KhoGhiNgayBay(b["cau"])
    assert dd.kiem_bo_bay(ROOT, kho_tim=kho, tro_ly=_du_bay, o_tim=_o_bay,
                          nguong={d: ("so", 73) for d in dd.DUONG_BO_BAY})["dat"] is True
    assert sorted(kho.goi) == sorted((q["ma"], q["ngay"]) for q in b["cau"])
    monkeypatch.setattr(dd, "nhom_theo_ngay", lambda cau, ngay_bo: {ngay_bo: list(cau)})
    # công cụ giả chỉ trả Điều đích khi gọi đúng ngày của câu: sàn đủ 73/73 đạt khi đo theo ngày từng câu, trượt cả ba
    # đường khi gom cả bộ về ngày chung (3 câu hỏi ở ngày khác mất Điều đích)
    du = {d: ("so", 73) for d in dd.DUONG_BO_BAY}
    sai = dd.kiem_bo_bay(ROOT, kho_tim=KhoGhiNgayBay(b["cau"]), tro_ly=_du_bay, o_tim=_o_bay, nguong=du)
    assert sai["dat"] is False and all(any(f"bộ bay, {d}" in x for x in sai["loi"]) for d in dd.DUONG_BO_BAY)


def test_dot_bien_bo_bay_sua_tep_sau_khi_khoa_hoac_bo_khoi_khoa_la_khong_dat(tmp_path):
    goc = goc_tam(tmp_path)
    for tep in ("bo-bay.json", "dap-an-bo-bay.md"):
        p = goc / dd.THU_MUC_CAU / tep
        goc_byte = p.read_bytes()
        p.write_bytes(goc_byte + b" ")
        r = dd.kiem_bo_bay(goc, kho_tim=KhoRong(), tro_ly=du_dich_ngay, o_tim=o_tim_du)
        bc = dd.kiem(goc, kho_tim=KhoRong(), tro_ly=du_dich)
        assert bc["dat"] is False and any(f"lệch mã băm {tep}" in x for x in bc["loi"]), tep
        if tep == "bo-bay.json":
            assert r["dat"] is False and r["khoa_khop"] is False and "lệch mã băm bo-bay.json" in r["loi"][0]
        p.write_bytes(goc_byte)
    tk = goc / dd.THU_MUC_CAU / dd.TEP_KHOA
    k = json.loads(tk.read_text(encoding="utf-8"))
    del k["bo"]["bay"]
    tk.write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    r = dd.kiem_bo_bay(goc, kho_tim=KhoRong(), tro_ly=du_dich_ngay, o_tim=o_tim_du)
    assert r["dat"] is False and "khóa thiếu bộ bay" in r["loi"][0]
