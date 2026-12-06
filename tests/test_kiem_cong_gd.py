"""
tests/test_kiem_cong_gd.py — kiểm thử đột biến cho phần theo giai đoạn của scripts/kiem_cong.py (bước L2).

Không chạy cả cổng (chậm); kiểm từng hàm quyết định trên dữ liệu giả: kết luận, A1, A5, A6, tham số --gd.
Mỗi đột biến (một tiêu chí CHƯA KIỂM, kiểm thử công cụ hỏng một lần, thiếu ca đột biến, công cụ mới chưa đăng ký,
khóa bí mật cấy vào mã) phải làm cổng không đạt. A7, A8, B0, B6 bỏ ở K2 (E-K2-04); C6 mới, cổng nhanh, phần người
kiểm, C11 theo từng dòng kiểm ở tests/test_kiem_cong_k2.py.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kc = __import__("kiem_cong")

DAT, KHONG_DAT, CHUA_KIEM = kc.DAT, kc.KHONG_DAT, kc.CHUA_KIEM


def _tc(ma, kq=DAT):
    return {"ma": ma, "ten": ma, "nguong": "", "ket_qua": kq, "bang_chung": {}}


def _gd1(kq=DAT):
    return [_tc(f"C{i}", kq) for i in range(1, 12)] + [_tc("H1")]


# ------------------------------------------------------------ tham số, kết luận

def test_tham_so_gd_mac_dinh_la_1_va_ten_bao_cao():
    a = kc.tao_tham_so().parse_args([])
    assert a.gd == "1"
    assert kc.duong_ra_mac_dinh("1").name == "cong_gd1.json"
    assert kc.duong_ra_mac_dinh("2a").name == "cong_gd2a.json"
    assert kc.tao_tham_so().parse_args(["--gd", "2a"]).gd == "2a"


def test_dot_bien_gd_khong_co_bi_tu_choi():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "kiem_cong.py"), "--gd", "3"],
                       capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT))
    assert r.returncode == 2 and "invalid choice" in r.stderr


def test_ket_luan_gd1_khong_doi():
    assert kc.ket_luan(_gd1()) is True
    tc = _gd1()
    tc[-1]["ket_qua"] = CHUA_KIEM  # H1 là kiểm tay, không vào kết luận phần máy (như trước L2)
    assert kc.ket_luan(tc) is True


@pytest.mark.parametrize("ma,kq", [("C3", KHONG_DAT), ("C10", CHUA_KIEM), ("A4", CHUA_KIEM), ("A6", KHONG_DAT)])
def test_dot_bien_ket_luan_mot_tieu_chi_chua_dat(ma, kq):
    tc = _gd1() + [_tc(f"A{i}") for i in range(1, 9)]
    assert kc.ket_luan(tc) is True
    next(x for x in tc if x["ma"] == ma)["ket_qua"] = kq
    assert kc.ket_luan(tc) is False


# ------------------------------------------------------------ khung GĐ2b (L6a)

MA_KHUNG = ["B1", "B2", "B3", "B4", "B5", "B7", "B8"]
MA_B = [m for m in MA_KHUNG if m != "B4"]  # B4 là người kiểm (E-K2-03)


def test_tham_so_gd_2b_va_ten_bao_cao():
    assert kc.tao_tham_so().parse_args(["--gd", "2b"]).gd == "2b"
    assert kc.duong_ra_mac_dinh("2b").name == "cong_gd2b.json"


def test_khung_gd2b_du_ma_va_tieu_chi_chua_co_may_kiem_con_chua_kiem(monkeypatch, tmp_path):
    monkeypatch.setattr(kc, "b1_van_ban_moi", lambda g=None: _tc("B1"))
    monkeypatch.setattr(kc, "b5_chi_muc_mo_trang", lambda g=None: _tc("B5"))
    monkeypatch.setattr(kc, "b2_ma_nut_sua_doi", lambda k, g=None: _tc("B2"))
    monkeypatch.setattr(kc, "b3_tai_ngay_dieu_khoan", lambda k, g=None: _tc("B3"))
    # E-B4-01: thư mục trống, không đọc cây thật — từ 20/11/2026 cây có kiem-tay/gd2b-60-lien-ket.json (B4 ĐẠT).
    tc = kc.tieu_chi_gd2b(goc=tmp_path)
    assert [x["ma"] for x in tc] == MA_KHUNG
    co_may = ("B1", "B2", "B3", "B5")
    assert all(x["ket_qua"] == CHUA_KIEM and x["bang_chung"]["ly_do"] for x in tc if x["ma"] not in co_may)


def test_khung_gd2b_khop_muc_3b_quy_tac():
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    muc = s[s.index("## 3b."):s.index("## 4.")]
    assert re.findall(r"^\| (B\d) \|", muc, re.M) == MA_KHUNG
    for ma, ten, _, _ in kc.KHUNG_GD2B:
        assert re.search(rf"^\| {ma} \| {re.escape(ten)} \|", muc, re.M), ma


def test_dot_bien_khung_gd2b_mac_dinh_khong_dat():
    assert kc.ket_luan(_gd1() + [_tc(f"A{i}") for i in range(1, 9)] + kc.tieu_chi_gd2b()) is False


@pytest.mark.parametrize("ma", MA_B)
def test_dot_bien_ket_luan_moi_tieu_chi_b_con_chua_kiem(ma):
    tc = _gd1() + [_tc(f"A{i}") for i in range(1, 9)] + [_tc(m) for m in MA_B]
    assert kc.ket_luan(tc) is True
    next(x for x in tc if x["ma"] == ma)["ket_qua"] = CHUA_KIEM
    assert kc.ket_luan(tc) is False


@pytest.mark.parametrize("gd,co_a,co_b", [("1", False, False), ("2a", True, False), ("2b", True, True)])
def test_tieu_chi_theo_gd(monkeypatch, gd, co_a, co_b):
    monkeypatch.setattr(kc, "tieu_chi_gd2a", lambda *a: [_tc("A1")])
    ma = [x["ma"] for x in kc.tieu_chi_theo_gd(gd, [], {}, None)]
    assert ("A1" in ma) is co_a and (ma[-len(MA_KHUNG):] == MA_KHUNG) is co_b


def test_thu_tu_c_h_a_b():
    tc = [_tc("B0"), _tc("A2"), _tc("B7"), _tc("H1"), _tc("C10")]
    assert [x["ma"] for x in sorted(tc, key=kc.thu_tu)] == ["C10", "H1", "A2", "B0", "B7"]


def test_thu_tu_c_h_a():
    tc = [_tc("A2"), _tc("H1"), _tc("C10"), _tc("A1"), _tc("C2")]
    assert [x["ma"] for x in sorted(tc, key=kc.thu_tu)] == ["C2", "C10", "H1", "A1", "A2"]


# ------------------------------------------------------------ A1

def _cay_a1(tmp_path, co_khoa=True, nguon="thu_vien", sha_lech=False, thieu_json=False):
    (tmp_path / "data" / "config").mkdir(parents=True)
    (tmp_path / "data" / "documents").mkdir()
    quy = {"thu_vien": {"duong_dan": "D:/CLAUDE/van-ban-phap-luat"}} if co_khoa else {"common": {}}
    (tmp_path / "data" / "config" / "ingest_rules.json").write_text(json.dumps(quy), encoding="utf-8")
    (tmp_path / "data" / "config" / "metadata.json").write_text(
        json.dumps({"L1-2026-QH16": {"sha256": "ab" * 32}}), encoding="utf-8")
    if not thieu_json:
        (tmp_path / "data" / "documents" / "L1-2026-QH16.json").write_text(
            json.dumps({"nguon_tep": {"nguon": nguon, "sha256": ("cd" if sha_lech else "ab") * 32}}), encoding="utf-8")
    return tmp_path


def test_a1_chua_doc_thu_vien_la_chua_kiem(tmp_path):
    r = kc.a1_gd1_doc_thu_vien(_cay_a1(tmp_path, co_khoa=False))
    assert r["ket_qua"] == CHUA_KIEM and "thu_vien" in r["bang_chung"]["ly_do"]


def test_a1_thieu_canonical_json_la_chua_kiem(tmp_path):
    assert kc.a1_gd1_doc_thu_vien(_cay_a1(tmp_path, thieu_json=True))["ket_qua"] == CHUA_KIEM


def test_dot_bien_a1_doc_tu_source_dir_la_khong_dat(tmp_path):
    r = kc.a1_gd1_doc_thu_vien(_cay_a1(tmp_path, nguon="source_dir"))
    assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["van_ban_khong_tu_thu_vien"] == ["L1-2026-QH16"]


def test_dot_bien_a1_sha_lech_la_khong_dat(tmp_path):
    assert kc.a1_gd1_doc_thu_vien(_cay_a1(tmp_path, sha_lech=True))["ket_qua"] == KHONG_DAT


def test_a1_dat_khi_doc_thu_vien(tmp_path):
    assert kc.a1_gd1_doc_thu_vien(_cay_a1(tmp_path))["ket_qua"] == DAT


# ------------------------------------------------------------ A5

@pytest.fixture()
def cay(tmp_path):
    goc = tmp_path / "du-an" / "ma-nguon"
    for ten in ("scripts", "docs/js", "data/config"):
        shutil.copytree(ROOT / ten, goc / ten, ignore=shutil.ignore_patterns("__pycache__", "search_index.js"))
    ds = tmp_path / "vung-that" / "tu-cam.txt"
    ds.parent.mkdir()
    ds.write_text("Từ Cấm Giả " + "Định Một\n", encoding="utf-8")
    return goc, ds


def test_a5_dat_khi_sach_va_da_nap_tu_cam(cay):
    goc, ds = cay
    assert kc.a5_bao_mat(goc, ds)["ket_qua"] == DAT


def test_a5_chua_nap_tu_cam_la_chua_kiem(cay):
    goc, _ = cay
    assert kc.a5_bao_mat(goc, None)["ket_qua"] == CHUA_KIEM


def test_dot_bien_a5_khoa_bi_mat_la_khong_dat(cay):
    goc, ds = cay
    p = goc / "scripts" / "build_all.py"
    p.write_text(p.read_text(encoding="utf-8") + "\nK = '" + "AI" + "za" + "B" * 35 + "'\n", encoding="utf-8")
    assert kc.a5_bao_mat(goc, ds)["ket_qua"] == KHONG_DAT


# ------------------------------------------------------------ A6

CONG_CU = {"scripts/kiem_bundle.py": "tests/test_kiem_bundle.py", "docs/js/legal_ai.js": "tests/test_canh_bao_ai.js"}


def _ket_qua(lan=3, hong=None):
    kq = []
    for i in range(lan):
        d = {"tests.test_kiem_bundle::test_cay_nguyen_ven_khop": "passed",
             "tests.test_kiem_bundle::test_dot_bien_xoa_tep": "passed"}
        if hong and i == hong[0]:
            d[hong[1]] = "failed"
        kq.append(d)
    return kq


JS_DAT = {"test_canh_bao_ai.js": {"ma_thoat": 0}}


def test_a6_dat():
    r = kc.a6_kiem_thu_dot_bien(_ket_qua(), JS_DAT, [], ROOT, CONG_CU)
    assert r["ket_qua"] == DAT, r["bang_chung"]["loi"]


def test_a6_bang_cong_cu_that_khop_tep_trong_ma():
    for tool, test in kc.CONG_CU_MOI.items():
        assert (ROOT / tool).exists() and (ROOT / test).exists(), (tool, test)


def test_dot_bien_a6_kiem_thu_hong_mot_lan():
    r = kc.a6_kiem_thu_dot_bien(_ket_qua(hong=(1, "tests.test_kiem_bundle::test_dot_bien_xoa_tep")), JS_DAT, [],
                                ROOT, CONG_CU)
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_a6_js_hong():
    r = kc.a6_kiem_thu_dot_bien(_ket_qua(), {"test_canh_bao_ai.js": {"ma_thoat": 1}}, [], ROOT, CONG_CU)
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_a6_khong_co_ca_dot_bien_chay():
    kq = [{"tests.test_kiem_bundle::test_cay_nguyen_ven_khop": "passed"} for _ in range(3)]
    r = kc.a6_kiem_thu_dot_bien(kq, JS_DAT, [], ROOT, CONG_CU)
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_a6_thieu_tep_kiem_thu():
    r = kc.a6_kiem_thu_dot_bien(_ket_qua(), JS_DAT, [], ROOT,
                                {**CONG_CU, "scripts/kiem_bao_mat.py": "tests/test_khong_ton_tai.py"})
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_a6_cong_cu_moi_chua_dang_ky():
    r = kc.a6_kiem_thu_dot_bien(_ket_qua(), JS_DAT, ["scripts/cong_cu_moi.py"], ROOT, CONG_CU)
    assert r["ket_qua"] == KHONG_DAT
    assert any("cong_cu_moi.py" in x for x in r["bang_chung"]["loi"])


def test_dot_bien_a6_tep_kiem_thu_khong_co_ca_dot_bien(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "scripts" / "x.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")
    kq = [{"tests.test_x::test_x": "passed"}]
    r = kc.a6_kiem_thu_dot_bien(kq, {}, [], tmp_path, {"scripts/x.py": "tests/test_x.py"})
    assert r["ket_qua"] == KHONG_DAT


def test_bao_cao_gd2a_cu_khong_lam_hong_doc_json(tmp_path):
    """Báo cáo cong_gd2a.json là JSON hợp lệ khi ghi bằng cùng cấu trúc tieu_chi()."""
    tc = _gd1() + [kc.a_chua_lam("A2", "x", "y", "L4")]
    s = json.dumps({"cong": "GĐ2a", "tieu_chi": tc}, ensure_ascii=False)
    assert json.loads(s)["tieu_chi"][-1]["ket_qua"] == CHUA_KIEM


# ------------------------------------------------------------ A2, A3 (L4a)

def _kq_py(hong=None, so_lan=3):
    """Kết quả pytest giả: 3 lần chạy, tệp test_sinh_registry có 4 ca đột biến (+1 ca thường)."""
    ten = [f"tests.test_sinh_registry::test_dot_bien_{i}" for i in range(4)] + ["tests.test_sinh_registry::test_khac"]
    return [{t: ("failed" if t in (hong or []) else "passed") for t in ten} for _ in range(so_lan)]


def test_a2_dat_khi_registry_khop_the_va_dot_bien_dat():
    r = kc.a2_registry_khop_the(_kq_py())
    assert r["ket_qua"] == DAT, r
    assert r["bang_chung"]["sinh_registry"]["khop"] and r["bang_chung"]["dot_bien"]["so_ca_dot_bien_moi_lan"] == [4, 4, 4]


def test_dot_bien_a2_ca_dot_bien_hong_la_khong_dat():
    r = kc.a2_registry_khop_the(_kq_py(hong=["tests.test_sinh_registry::test_dot_bien_2"]))
    assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["dot_bien"]["khong_dat"]


def test_dot_bien_a2_khong_co_ca_dot_bien_la_khong_dat():
    r = kc.a2_registry_khop_the([{"tests.test_sinh_registry::test_khac": "passed"}])
    assert r["ket_qua"] == KHONG_DAT


def test_dot_bien_a2_registry_tren_dia_sua_la_khong_dat(tmp_path):
    goc = tmp_path / "ma-nguon"
    shutil.copytree(ROOT / "data" / "config", goc / "data" / "config")
    p = goc / "data" / "config" / "registry.json"
    reg = json.loads(p.read_text(encoding="utf-8"))
    reg["documents"][0]["title"] = "Luật Đầu tư (sửa lậu)"
    p.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    r = kc.a2_registry_khop_the(_kq_py(), goc)
    assert r["ket_qua"] == KHONG_DAT and any("title" in x for x in r["bang_chung"]["sinh_registry"]["khac"])


def test_a3_dat_voi_the_that():
    r = kc.a3_the_van_ban()
    assert r["ket_qua"] == DAT, r["bang_chung"]["loi"]
    assert r["bang_chung"]["so_van_ban"] == len(kc.doc_json(kc.ROOT / "data" / "config" / "metadata.json"))
    assert all(v["sha256_khop"] and v["bac_nguon"] == "1" for v in r["bang_chung"]["van_ban"].values())


def test_dot_bien_a3_sha_the_sai_la_khong_dat(tmp_path, monkeypatch):
    import tests.thu_vien_tam as tvt
    ban_sao = tvt.chep_thu_vien_tam(tmp_path)
    tep = ban_sao / "dau-tu" / "1-qppl" / "96-2026-ND-CP" / "96-2026-ND-CP.md"
    s = tep.read_text(encoding="utf-8")
    s = s.replace('sha256: "1372042a', 'sha256: "0000000a', 1)
    assert "0000000a" in s
    tep.write_text(s, encoding="utf-8")
    monkeypatch.setenv("THU_VIEN_VBPL", str(ban_sao))
    goc = tmp_path / "ma-nguon"
    shutil.copytree(ROOT / "data" / "config", goc / "data" / "config")
    json.dump(json.loads((goc / "data" / "config" / "ingest_rules.json").read_text(encoding="utf-8")) | {"thu_vien": {"duong_dan": str(ban_sao)}},
              open(goc / "data" / "config" / "ingest_rules.json", "w", encoding="utf-8"), ensure_ascii=False)
    r = kc.a3_the_van_ban(goc)
    assert r["ket_qua"] == KHONG_DAT and any("ND96-2026-CP: sha256" in x for x in r["bang_chung"]["loi"])


def test_dot_bien_a3_thieu_doi_chieu_la_khong_dat(tmp_path, monkeypatch):
    import tests.thu_vien_tam as tvt
    ban_sao = tvt.chep_thu_vien_tam(tmp_path)
    tep = ban_sao / "dau-tu" / "1-qppl" / "55-2026-TT-BTC" / "55-2026-TT-BTC.md"
    s = tep.read_text(encoding="utf-8").replace("Đối chiếu toàn văn 25/10/2026", "Xem lại 25/10/2026", 1).replace('bac_nguon: "1"', 'bac_nguon: ""', 1)
    tep.write_text(s, encoding="utf-8")
    monkeypatch.setenv("THU_VIEN_VBPL", str(ban_sao))
    goc = tmp_path / "ma-nguon"
    shutil.copytree(ROOT / "data" / "config", goc / "data" / "config")
    json.dump(json.loads((goc / "data" / "config" / "ingest_rules.json").read_text(encoding="utf-8")) | {"thu_vien": {"duong_dan": str(ban_sao)}},
              open(goc / "data" / "config" / "ingest_rules.json", "w", encoding="utf-8"), ensure_ascii=False)
    r = kc.a3_the_van_ban(goc)
    loi = r["bang_chung"]["loi"]
    assert r["ket_qua"] == KHONG_DAT and any("bac_nguon" in x for x in loi) and any("đối chiếu" in x for x in loi)


# ------------------------------------------------------------ A4 (L4b)

def _cay_a4(tmp_path, sua_ca=False, bo_khoa=False):
    import shutil
    (tmp_path / "data" / "config").mkdir(parents=True)
    shutil.copy2(ROOT / "data" / "config" / "ingest_rules.json", tmp_path / "data" / "config" / "ingest_rules.json")
    (tmp_path / "tests").mkdir()
    shutil.copy2(ROOT / kc.TEP_CA_A4, tmp_path / kc.TEP_CA_A4)
    if not bo_khoa:
        shutil.copy2(ROOT / kc.TEP_KHOA_A4, tmp_path / kc.TEP_KHOA_A4)
    if sua_ca:
        p = tmp_path / kc.TEP_CA_A4
        p.write_bytes(p.read_bytes().replace("còn hiệu lực".encode(), "hết hiệu lực".encode(), 1))
    return tmp_path


def test_a4_ca_that_dat():
    r = kc.a4_tai_ngay(None)
    assert r["ket_qua"] == DAT, r["bang_chung"]
    assert r["bang_chung"]["so_ca"] == 20 and r["bang_chung"]["so_dat"] == 20 and r["bang_chung"]["khoa_khop"]


def test_dot_bien_a4_thieu_khoa_la_chua_kiem(tmp_path):
    assert kc.a4_tai_ngay(None, _cay_a4(tmp_path, bo_khoa=True))["ket_qua"] == CHUA_KIEM


def test_dot_bien_a4_sua_ca_sau_khi_khoa(tmp_path):
    r = kc.a4_tai_ngay(None, _cay_a4(tmp_path, sua_ca=True))
    assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["khoa_khop"] is False


def test_a4_ban_chup_the_khop_manifest():
    assert kc.kiem_ban_chup_the_a4(ROOT / kc.THU_MUC_THE_A4) == []


def test_a4_doc_ban_chup_khong_doc_thu_vien_song(monkeypatch, tmp_path):
    # PĐX-2026-018: thư viện sống đổi sau T1; A4 phải chỉ đọc bản chụp tests/the_gd2a (thư viện trỏ tới chỗ không có vẫn đạt).
    monkeypatch.setenv("THU_VIEN_VBPL", str(tmp_path / "khong-co-thu-vien"))
    r = kc.a4_tai_ngay(None)
    assert r["ket_qua"] == DAT, r["bang_chung"]


def test_dot_bien_a4_sua_ban_chup_the(tmp_path):
    import shutil
    goc = _cay_a4(tmp_path)
    shutil.copytree(ROOT / kc.THU_MUC_THE_A4, goc / kc.THU_MUC_THE_A4)
    p = goc / kc.THU_MUC_THE_A4 / "dau-tu" / "1-qppl" / "39-2019-QH14" / "39-2019-QH14.md"
    p.write_text(p.read_text(encoding="utf-8").replace('tinh_trang: ""', 'tinh_trang: "hết hiệu lực"', 1), encoding="utf-8")
    r = kc.a4_tai_ngay(None, goc)
    assert r["ket_qua"] == KHONG_DAT and "lệch mã băm" in r["bang_chung"]["ly_do"]


# ------------------------------------------------------------ B1, B5 (L6b)

def _goc_gia(tmp_path, *, passed=True, count="PASS", human=True, ghi_chu=True, gate3=True):
    rp = tmp_path / "data" / "reports"
    rp.mkdir(parents=True)
    doc = {"passed": passed, "checks": {"structural_counts": {"status": count}, "human_verification": {"status": "PASS"}}}
    (rp / "gate1_report.json").write_text(json.dumps({"passed": True, "documents": {"X": doc}}), encoding="utf-8")
    for i, ok in ((2, True), (3, gate3), (4, True)):
        (rp / f"gate{i}_report.json").write_text(json.dumps({"passed": ok}), encoding="utf-8")
    vb = {"counts_verified_by_human": human}
    if ghi_chu:
        vb["ghi_chu_kiem_dem"] = "Đếm hai cách. Chưa có mẫu người kiểm tay."
    (tmp_path / "data" / "config").mkdir()
    (tmp_path / "data" / "config" / "cau_truc_van_ban.json").write_text(json.dumps({"van_ban": {"X": vb}}), encoding="utf-8")
    return tmp_path


def test_b1_dat_khi_du_dieu_kien(tmp_path):
    r = kc.b1_van_ban_moi(_goc_gia(tmp_path))
    assert r["ket_qua"] == DAT and r["bang_chung"]["dem_hai_cach_khop"] == 1


@pytest.mark.parametrize("loi", [{"passed": False}, {"count": "FAIL"}, {"human": False}, {"gate3": False}])
def test_dot_bien_b1_moi_loi_deu_khong_dat(tmp_path, loi):
    assert kc.b1_van_ban_moi(_goc_gia(tmp_path, **loi))["ket_qua"] == KHONG_DAT


def test_dot_bien_b1_thieu_bao_cao_khong_dat(tmp_path):
    assert kc.b1_van_ban_moi(tmp_path)["ket_qua"] == KHONG_DAT


def _site_gia(tmp_path, byte_chi_muc=100):
    # B5 K3b (E-K3-04): chỉ mục ở site/js (ô tìm, ô Tìm Điều), không còn site/search/search_index.json
    (tmp_path / "site" / "js").mkdir(parents=True)
    (tmp_path / "site" / "luat").mkdir()
    (tmp_path / "site" / "js" / "search_index.js").write_bytes(b"x" * byte_chi_muc)
    (tmp_path / "site" / "js" / "chi_muc_tim.js").write_bytes(b"x" * 10)
    (tmp_path / "site" / "luat" / "a.html").write_text("a", encoding="utf-8")
    (tmp_path / "site" / "luat" / "b.html").write_text("bb", encoding="utf-8")
    return tmp_path


def test_b5_dat_va_do_trang_nang_nhat(tmp_path):
    goi = []
    r = kc.b5_chi_muc_mo_trang(_site_gia(tmp_path), do=lambda t: goi.append(t.name) or {"max_ms": 900, "trung_vi_ms": 800})
    assert r["ket_qua"] == DAT and goi == ["b.html"]


def test_dot_bien_b5_chi_muc_qua_to_khong_dat(tmp_path):
    g = _site_gia(tmp_path, kc.NGUONG_CHI_MUC_BYTE + 1)
    assert kc.b5_chi_muc_mo_trang(g, do=lambda t: {"max_ms": 1, "trung_vi_ms": 1})["ket_qua"] == KHONG_DAT


def test_dot_bien_b5_trang_cham_khong_dat(tmp_path):
    g = _site_gia(tmp_path)
    assert kc.b5_chi_muc_mo_trang(g, do=lambda t: {"max_ms": kc.NGUONG_MO_TRANG_MS + 1, "trung_vi_ms": 1})["ket_qua"] == KHONG_DAT


def test_dot_bien_b5_khong_do_duoc_la_chua_kiem(tmp_path):
    def hong(t):
        raise kc.KhongChayDuoc("không có trình duyệt")
    assert kc.b5_chi_muc_mo_trang(_site_gia(tmp_path), do=hong)["ket_qua"] == CHUA_KIEM


def test_dot_bien_b5_con_chi_muc_mkdocs_hoac_trang_nap_san_khong_dat(tmp_path):
    """B5 K3b (E-K3-04): plugin search MkDocs tắt, chỉ mục nạp khi mở ô — còn tệp JSON hoặc trang nạp sẵn là không đạt."""
    do = lambda t: {"max_ms": 1, "trung_vi_ms": 1, "o_tim_max_ms": 1, "tim_dieu_max_ms": 1}
    g = _site_gia(tmp_path / "a")
    assert kc.b5_chi_muc_mo_trang(g, do=do)["ket_qua"] == DAT
    (g / "site" / "search").mkdir()
    (g / "site" / "search" / "search_index.json").write_bytes(b"x")
    r = kc.b5_chi_muc_mo_trang(g, do=do)
    assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["con_chi_muc_mkdocs"] is True
    g2 = _site_gia(tmp_path / "b")
    (g2 / "site" / "luat" / "a.html").write_text('<script src="../js/search_index.js"></script>', encoding="utf-8")
    r2 = kc.b5_chi_muc_mo_trang(g2, do=do)
    assert r2["ket_qua"] == KHONG_DAT and r2["bang_chung"]["trang_nap_san_chi_muc"] == ["luat/a.html"]
    g3 = _site_gia(tmp_path / "c")
    (g3 / "site" / "js" / "chi_muc_tim.js").unlink()
    assert kc.b5_chi_muc_mo_trang(g3, do=do)["ket_qua"] == KHONG_DAT


def test_dot_bien_b5_mo_o_tim_cham_khong_dat(tmp_path):
    g = _site_gia(tmp_path)
    for k in ("o_tim_max_ms", "tim_dieu_max_ms"):
        do = lambda t, k=k: {"max_ms": 1, "trung_vi_ms": 1, "o_tim_max_ms": 1, "tim_dieu_max_ms": 1,
                             k: kc.NGUONG_MO_O_TIM_MS + 1}
        r = kc.b5_chi_muc_mo_trang(g, do=do)
        assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["mo_o_tim_dat"] is False


def test_dot_bien_b5_thieu_chi_muc_khong_dat(tmp_path):
    assert kc.b5_chi_muc_mo_trang(tmp_path)["ket_qua"] == KHONG_DAT


# ------------------------------------------------------------ B2 (L6c)

def _goc_sua_doi(tmp_path, nut="X::D1", nut_moi="Y::D2", duyet=True, trong_kho=("X", "Y")):
    goc, kho = tmp_path / "goc", tmp_path / "kho"
    (goc / "data" / "documents").mkdir(parents=True)
    for ma in trong_kho:
        (goc / "data" / "documents" / f"{ma}.json").write_text(
            json.dumps({"id": f"{ma}", "con": [{"id": f"{ma}::D1"}, {"id": f"{ma}::D2"}]}), encoding="utf-8")
    d = kho / "van-ban-phap-luat" / "lv" / "1-qppl" / "Y"
    d.mkdir(parents=True)
    tail = 'nguoi_duyet: "Dũng"\nso_phieu: "PĐX-1"\n' if duyet else ""
    (d / "sua-doi.yaml").write_text(
        f'tac_dong:\n  - nut: "{nut}"\n    nut_moi: "{nut_moi}"\n{tail}', encoding="utf-8")
    return goc, kho


def test_b2_dat_khi_moi_ma_nut_co_that(tmp_path):
    goc, kho = _goc_sua_doi(tmp_path)
    r = kc.b2_ma_nut_sua_doi(kho, goc)
    assert r["ket_qua"] == DAT and r["bang_chung"]["so_ma_nut"] == 2


def test_dot_bien_b2_ma_nut_khong_co_that_khong_dat(tmp_path):
    goc, kho = _goc_sua_doi(tmp_path, nut_moi="Y::PL")
    r = kc.b2_ma_nut_sua_doi(kho, goc)
    assert r["ket_qua"] == KHONG_DAT and r["bang_chung"]["nut_khong_co_that"] == ["Y: Y::PL"]


def test_dot_bien_b2_van_ban_ngoai_kho_ngu_lieu_khong_dat(tmp_path):
    goc, kho = _goc_sua_doi(tmp_path, trong_kho=("Y",))
    assert kc.b2_ma_nut_sua_doi(kho, goc)["ket_qua"] == KHONG_DAT


def test_dot_bien_b2_bang_chua_duyet_khong_dat(tmp_path):
    goc, kho = _goc_sua_doi(tmp_path, duyet=False)
    assert kc.b2_ma_nut_sua_doi(kho, goc)["ket_qua"] == KHONG_DAT


def test_dot_bien_b2_khong_co_kho_la_chua_kiem(tmp_path):
    assert kc.b2_ma_nut_sua_doi(None, tmp_path)["ket_qua"] == CHUA_KIEM


# ------------------------------------------------------------ B3 (L6c)

def _goc_b3(tmp_path):
    goc = tmp_path / "goc"
    (goc / "tests").mkdir(parents=True)
    shutil.copytree(ROOT / "data" / "documents", goc / "data" / "documents")
    shutil.copytree(ROOT / kc.THU_MUC_BAN_CHUP_B3, goc / kc.THU_MUC_BAN_CHUP_B3)
    for t in (kc.TEP_CA_B3, kc.TEP_KHOA_B3):
        shutil.copyfile(ROOT / t, goc / t)
    return goc


def _khoa_lai(goc):
    k = json.loads((goc / kc.TEP_KHOA_B3).read_text(encoding="utf-8"))
    k["sha256"] = kc.sha256_tep(goc / kc.TEP_CA_B3)
    (goc / kc.TEP_KHOA_B3).write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")


def test_b3_dat_tren_bo_ca_da_khoa():
    r = kc.b3_tai_ngay_dieu_khoan(None)
    assert r["ket_qua"] == DAT, r["bang_chung"]
    assert r["bang_chung"]["so_ca"] >= 20 and r["bang_chung"]["so_ngay_x"] >= 2


def test_dot_bien_b3_sua_ban_chup_sau_khi_khoa(tmp_path):
    goc = _goc_b3(tmp_path)
    f = sorted((goc / kc.THU_MUC_BAN_CHUP_B3 / "sua-doi").glob("*.yaml"))[0]
    f.write_bytes(f.read_bytes() + b"\n")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and "lệch mã băm" in r["bang_chung"]["ly_do"]


def test_dot_bien_b3_dap_an_sai_du_khoa_lai(tmp_path):
    goc = _goc_b3(tmp_path)
    d = json.loads((goc / kc.TEP_CA_B3).read_text(encoding="utf-8"))
    c = d["ca"][0]
    c["dap_an"]["tinh_trang_nut"] = "nguyên văn" if c["dap_an"]["tinh_trang_nut"] != "nguyên văn" else "đã sửa đổi"
    (goc / kc.TEP_CA_B3).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    _khoa_lai(goc)
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and [x["ma"] for x in r["bang_chung"]["ca_sai"]] == [c["ma"]]


def test_dot_bien_b3_sua_tep_ca_khong_khoa_lai(tmp_path):
    goc = _goc_b3(tmp_path)
    p = goc / kc.TEP_CA_B3
    p.write_bytes(p.read_bytes() + b" ")
    assert kc.b3_tai_ngay_dieu_khoan(None, goc)["ket_qua"] == KHONG_DAT


def test_dot_bien_b3_thieu_tep_la_chua_kiem(tmp_path):
    assert kc.b3_tai_ngay_dieu_khoan(None, tmp_path)["ket_qua"] == CHUA_KIEM


# ------------------------------------------------------------ B3 bộ sáu (N1 (d), 25/11/2026)

def test_b3_bo_sau_tren_cay_that_dat_19_ca():
    """Cây thật phải có bộ sáu (khóa 9c78fcc) và B3 chạy đủ 19 ca — bỏ bộ ca thì kiểm thử này hỏng."""
    k = json.loads((ROOT / kc.TEP_KHOA_B6).read_text(encoding="utf-8"))
    assert k["nguoi_duyet"] == "Dũng" and k["ngay_duyet"] == "2026-11-25" and k["ban_chup"] == kc.THU_MUC_BAN_CHUP_B6
    r = kc.b3_tai_ngay_dieu_khoan(None)
    b6 = r["bang_chung"]["bo_sau"]
    assert r["ket_qua"] == DAT and b6 is not None and b6["dat"] is True, r["bang_chung"]
    assert b6["so_ca"] == kc.SO_CA_B6 == 19 and b6["so_dat"] == 19 and b6["khoa_khop"] is True


def _goc_b6(tmp_path):
    goc = _goc_b3(tmp_path)
    shutil.copytree(ROOT / kc.THU_MUC_BAN_CHUP_HLR, goc / kc.THU_MUC_BAN_CHUP_HLR)
    for t in (kc.TEP_CA_HLR, kc.TEP_KHOA_HLR, kc.TEP_CA_B6, kc.TEP_KHOA_B6):
        shutil.copyfile(ROOT / t, goc / t)
    shutil.copytree(ROOT / kc.THU_MUC_BAN_CHUP_B6, goc / kc.THU_MUC_BAN_CHUP_B6)
    assert kc.b3_tai_ngay_dieu_khoan(None, goc)["ket_qua"] == DAT
    return goc


def test_dot_bien_b3_bo_sau_sua_bang_sua_doi_sau_khi_khoa(tmp_path):
    goc = _goc_b6(tmp_path)
    f = goc / kc.THU_MUC_BAN_CHUP_B6 / "sua-doi" / "239-2025-ND-CP.yaml"
    f.write_bytes(f.read_bytes() + b"\n")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and "lệch mã băm" in r["bang_chung"]["ly_do"]


def test_dot_bien_b3_bo_sau_dap_an_sai_du_khoa_lai(tmp_path):
    goc = _goc_b6(tmp_path)
    p = goc / kc.TEP_CA_B6
    d = json.loads(p.read_text(encoding="utf-8"))
    c = d["ca"][5]
    c["dap_an"]["tinh_trang_nut"] = "nguyên văn" if c["dap_an"]["tinh_trang_nut"] != "nguyên văn" else "đã sửa đổi"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    k = json.loads((goc / kc.TEP_KHOA_B6).read_text(encoding="utf-8"))
    k["sha256"] = kc.sha256_tep(p)
    (goc / kc.TEP_KHOA_B6).write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and [x["ma"] for x in r["bang_chung"]["bo_sau"]["ca_sai"]] == [c["ma"]]


def test_dot_bien_b3_bo_sau_sua_tep_ca_khong_khoa_lai_hoac_thieu_mot_tep(tmp_path):
    goc = _goc_b6(tmp_path)
    p = goc / kc.TEP_CA_B6
    goc_bytes = p.read_bytes()
    p.write_bytes(goc_bytes + b" ")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and "mã băm tệp ca" in r["bang_chung"]["ly_do"]
    p.write_bytes(goc_bytes)
    (goc / kc.TEP_KHOA_B6).rename(goc / "tests" / "khoa-b6-cat.json")
    r = kc.b3_tai_ngay_dieu_khoan(None, goc)
    assert r["ket_qua"] == KHONG_DAT and "bộ ca bộ sáu thiếu tệp" in r["bang_chung"]["ly_do"]


# ------------------------------------------------------------ B4, B7 (L6d)

def _ban_do_gia(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_gia.py").write_text("", encoding="utf-8")
    return {"việc 1": [("tests/test_gia.py", "TestMot::")]}


def test_b7_dat_khi_moi_viec_co_kiem_thu_dat(tmp_path):
    kq = [{"tests.test_gia.TestMot::test_a": "passed"}] * 3
    assert kc.b7_cau_mo_co_kiem_thu(kq, tmp_path, _ban_do_gia(tmp_path))["ket_qua"] == DAT


def test_dot_bien_b7_kiem_thu_hong_mot_lan(tmp_path):
    kq = [{"tests.test_gia.TestMot::test_a": "passed"}, {"tests.test_gia.TestMot::test_a": "failed"}]
    assert kc.b7_cau_mo_co_kiem_thu(kq, tmp_path, _ban_do_gia(tmp_path))["ket_qua"] == KHONG_DAT


def test_dot_bien_b7_viec_chua_co_kiem_thu(tmp_path):
    kq = [{"tests.test_gia.TestHai::test_a": "passed"}]
    b7 = kc.b7_cau_mo_co_kiem_thu(kq, tmp_path, _ban_do_gia(tmp_path))
    assert b7["ket_qua"] == KHONG_DAT and b7["bang_chung"]["chua_dat"] == ["việc 1"]


def test_dot_bien_b7_thieu_tep_kiem_thu(tmp_path):
    bd = {"việc 1": [("tests/test_khong_co.py", "x")]}
    assert kc.b7_cau_mo_co_kiem_thu([{"a::b": "passed"}], tmp_path, bd)["ket_qua"] == KHONG_DAT


def test_dot_bien_b7_khong_co_ket_qua_pytest(tmp_path):
    assert kc.b7_cau_mo_co_kiem_thu([], tmp_path, _ban_do_gia(tmp_path))["ket_qua"] == CHUA_KIEM


def test_b7_ban_do_du_viec_cua_tieu_chi():
    ten = " ".join(kc.BAN_DO_B7)
    for viec in ("câu 8", "câu 9", "câu 13", "câu 14", "câu 22", "câu 23", "A3 ý 1", "A3 ý 3", "A3 ý 7"):
        assert viec in ten, viec


def _kiem_tay(tmp_path, ds, hat=20261103, sua=None):
    kq = [{"stt": d["stt"], "cite_id": d["cite_id"], "dung": True} for d in ds]
    if sua:
        sua(kq)
    (tmp_path / "kiem-tay").mkdir(exist_ok=True)
    (tmp_path / kc.TEP_KIEM_TAY_B4).write_text(json.dumps({"hat": hat, "nguoi_kiem": "thử", "ket_qua": kq}),
                                               encoding="utf-8")
    return kc.b4_kiem_tay(tmp_path)


@pytest.fixture(scope="module")
def ds_b4():
    ck = kc.nap_cong_cu("chon_lien_ket_kiem_tay")
    return ck.chon(None, 20261103, "lon-nho")[0]  # E-N2-07: tổng tự tính


def test_b4_chua_kiem_khi_chua_co_ket_qua(tmp_path):
    assert kc.b4_kiem_tay(tmp_path)["ket_qua"] == CHUA_KIEM


def test_b4_dat_khi_du_60_dung_khop_danh_sach(tmp_path, ds_b4):
    assert _kiem_tay(tmp_path, ds_b4)["ket_qua"] == DAT


def test_dot_bien_b4_mot_dong_sai(tmp_path, ds_b4):
    def sua(kq):
        kq[7]["dung"] = False
    assert _kiem_tay(tmp_path, ds_b4, sua=sua)["ket_qua"] == KHONG_DAT


def test_dot_bien_b4_thieu_dong(tmp_path, ds_b4):
    assert _kiem_tay(tmp_path, ds_b4, sua=lambda kq: kq.pop())["ket_qua"] == KHONG_DAT


def test_dot_bien_b4_danh_sach_khac_du_lieu_hien_tai(tmp_path, ds_b4):
    def sua(kq):
        kq[3]["cite_id"] = "0" * 40
    assert _kiem_tay(tmp_path, ds_b4, sua=sua)["ket_qua"] == KHONG_DAT


def test_dot_bien_b4_hat_giong_khac(tmp_path, ds_b4):
    assert _kiem_tay(tmp_path, ds_b4, hat=1)["ket_qua"] == KHONG_DAT


def test_chia_chi_tieu_lon_nho():
    ck = kc.nap_cong_cu("chon_lien_ket_kiem_tay")
    import random
    tang = {("A", "A"): [0] * 60, ("B", "B"): [0] * 50, ("A", "B"): [0] * 3, ("B", "C"): [0] * 2,
            ("C", "C"): [0] * 4, ("C", "D"): [0]}
    ct = ck.chia_chi_tieu(8, tang, random.Random(1), "lon-nho")
    assert ct[("A", "A")] == ct[("B", "B")] == 2 and sum(ct.values()) == 8
    assert ct[("A", "B")] == ct[("B", "C")] == ct[("C", "D")] == 1 and ct[("C", "C")] == 1
    ct = ck.chia_chi_tieu(6, tang, random.Random(1), "lon-nho")
    assert ct[("C", "C")] == 0 and sum(ct[k] for k in (("A", "B"), ("B", "C"), ("C", "D"))) == 2


def test_dot_bien_chia_chi_tieu_cap_lon_vuot_tong():
    ck = kc.nap_cong_cu("chon_lien_ket_kiem_tay")
    import random
    with pytest.raises(ValueError):
        ck.chia_chi_tieu(3, {("A", "A"): [0] * 60, ("B", "B"): [0] * 60}, random.Random(1), "lon-nho")


def test_so_mau_lon_nho_moi_cap_lon_hai_va_toi_thieu_60():
    """E-N2-07: tổng mẫu lon-nho = max(60, 2 × số cặp lớn + 12); ít cặp lớn thì giữ 60 như trước."""
    ck = kc.nap_cong_cu("chon_lien_ket_kiem_tay")
    lon = {(str(i), str(i)): [0] * 50 for i in range(34)}
    nho12 = {("m", str(i)): [0] * 49 for i in range(12)}
    assert ck.so_mau_lon_nho({**lon, **nho12}) == 80 and ck.so_mau_lon_nho(lon) == 68
    assert ck.so_mau_lon_nho({**{k: v for k, v in list(lon.items())[:24]}, **nho12}) == 60
    assert ck.so_mau_lon_nho({}) == 60
    import random
    nho = {("n", str(i)): [0] for i in range(20)}
    ct = ck.chia_chi_tieu(ck.so_mau_lon_nho({**lon, **nho}), {**lon, **nho}, random.Random(1), "lon-nho")
    assert all(ct[k] == 2 for k in lon) and sum(ct[k] for k in nho) == 12
    assert ck.so_mau_lon_nho({**lon, ("a", "b"): [0], ("b", "c"): [0]}) == 70  # ít cặp nhỏ: lấy hết cặp nhỏ có


def test_chia_chi_tieu_deu_giu_cach_gd1():
    ck = kc.nap_cong_cu("chon_lien_ket_kiem_tay")
    import random
    tang = {("A", "A"): [0], ("A", "B"): [0], ("B", "B"): [0]}
    assert ck.chia_chi_tieu(7, tang, random.Random(1), "deu") == {("A", "A"): 3, ("A", "B"): 2, ("B", "B"): 2}


# ------------------------------------------------------------ B8 (Đ3 rà soát 08/11/2026)

def _kho_b8(tmp_path):
    (tmp_path / "kho" / "van-ban-phap-luat").mkdir(parents=True)
    return tmp_path / "kho"


def _kq_py_b8(hong=()):
    ten = ["tests.test_do_dieu_dich::test_dot_bien_a", "tests.test_do_dieu_dich::test_that_b",
           "tests.test_loi_tim::test_ngang_hang_a"]  # E-K3-03: B8 đòi kiểm thử ngang hàng ô Tìm Điều
    return [{t: ("failed" if t in hong else "passed") for t in ten}] * 3


def _gia_thuoc_do(monkeypatch, bc=None, loi=None):
    def kiem(goc, kho_vbpl):
        if loi:
            raise loi
        return dict(bc)
    monkeypatch.setattr(kc.nap_cong_cu("do_dieu_dich"), "kiem", kiem)
    # E-K3-03: đường ô «Tìm Điều» đạt (đo thật ở test_b8_o_tim_dieu_*)
    monkeypatch.setattr(kc.nap_cong_cu("do_dieu_dich"), "kiem_o_tim_dieu", lambda goc: {"dat": True, "loi": [], "bo": {}})


def test_b8_dat_khi_thuoc_do_dat_va_ca_dot_bien_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, {"dat": True, "loi": [], "bo": {}})
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8())
    assert r["ma"] == "B8" and r["ket_qua"] == DAT and r["bang_chung"]["dot_bien"]["ok"] is True


def test_dot_bien_b8_thuoc_do_khong_dat_la_khong_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, {"dat": False, "loi": ["bộ moi, tim_dieu: 9/13"], "bo": {}})
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8())
    assert r["ket_qua"] == KHONG_DAT and "9/13" in r["bang_chung"]["ly_do"]


def test_dot_bien_b8_ca_dot_bien_hong_la_khong_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, {"dat": True, "loi": [], "bo": {}})
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8(hong=("tests.test_do_dieu_dich::test_dot_bien_a",)))
    assert r["ket_qua"] == KHONG_DAT and "đột biến" in r["bang_chung"]["ly_do"]


def test_dot_bien_b8_thuoc_do_nem_loi_la_khong_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, loi=RuntimeError("hỏng"))
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8())
    assert r["ket_qua"] == KHONG_DAT and "RuntimeError" in r["bang_chung"]["ly_do"]


def test_dot_bien_b8_khong_co_kho_la_chua_kiem(tmp_path):
    assert kc.b8_dieu_dich_lot(None)["ket_qua"] == CHUA_KIEM
    assert kc.b8_dieu_dich_lot(tmp_path)["ket_qua"] == CHUA_KIEM


def test_dot_bien_b8_o_tim_dieu_khong_dat_la_khong_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, {"dat": True, "loi": [], "bo": {}})
    monkeypatch.setattr(kc.nap_cong_cu("do_dieu_dich"), "kiem_o_tim_dieu",
                        lambda goc: {"dat": False, "loi": ["bộ nam, ô Tìm Điều: 9/14"], "bo": {}})
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8())
    assert r["ket_qua"] == KHONG_DAT and "9/14" in r["bang_chung"]["ly_do"]


def test_dot_bien_b8_ngang_hang_hong_hoac_thieu_la_khong_dat(tmp_path, monkeypatch):
    _gia_thuoc_do(monkeypatch, {"dat": True, "loi": [], "bo": {}})
    r = kc.b8_dieu_dich_lot(_kho_b8(tmp_path), _kq_py_b8(hong=("tests.test_loi_tim::test_ngang_hang_a",)))
    assert r["ket_qua"] == KHONG_DAT and "ngang hàng" in r["bang_chung"]["ly_do"]
    thieu = [{t: v for t, v in kq.items() if "test_loi_tim" not in t} for kq in _kq_py_b8()]
    r2 = kc.b8_dieu_dich_lot(_kho_b8(tmp_path / "lan2"), thieu)
    assert r2["ket_qua"] == KHONG_DAT and "ngang hàng" in r2["bang_chung"]["ly_do"]


def test_b8_co_trong_khung_gd2b_va_cong_cu_da_dang_ky():
    assert [x[0] for x in kc.KHUNG_GD2B][-1] == "B8"
    assert kc.CONG_CU_MOI["scripts/do_dieu_dich.py"] == "tests/test_do_dieu_dich.py"
