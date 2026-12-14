"""tests/test_dau_vet.py
Dấu vết phiếu phân tích (scripts/dau_vet.py, K3 kế hoạch G3A, tiêu chí T4). Văn bản giả của tests/test_tra_cuu.py;
hồ sơ, bản đồ là tệp tạm trong tmp_path. Lập hai lần (hai ngày chạy, thẻ kiểm lại) → không lệch; mỗi ca đột biến đổi
đúng một phần (căn cứ, hồ sơ, bản đồ, Sổ tay, thiếu, thêm) và phải bị so_sanh bắt đúng phần; dòng lệnh mã 0 / 2.
"""

from __future__ import annotations

import copy
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.dau_vet as dv
import scripts.tra_cuu as tc
from tests.test_tra_cuu import A, B, HANG, cac_the, hang, van_ban_gia

PHIEU = {
    "ma": "PT-20261203-001",
    "mau": 1,
    "ngay_hoi": "2026-11-03",
    "ho_so": "HS-GDM01",
    "du_kien": [{"ma": "DK-01", "nguon": "HS-GDM01-TL001", "noi_dung": "Dữ kiện giả định"}],
    "suy_luan": [{"ma": "SL-01", "can_cu": [f"{A}::D2::K1"]}],
    "ket_luan": [{"ma": "KL-01", "can_cu": [f"{A}::D1::K1::P-b", "BD-MAU-DK001"]}],
    "du_lieu_con_thieu": [],
    "nguoi_quyet_dinh": "",
    "dau_vet": {"can_cu": [{"nut": f"{B}::D1::K2", "sha256": "x"}], "ho_so": [{"ma": "HS-KHAC", "sha256": "x"}],
                "ghi_chu": "BD-CU-DK001"},
}
GIT = {"commit": "a" * 40, "cay_sach": True}
BD_YAML = "ma: BD-MAU\nphien_ban: \"0.1\"\ndieu_kien: []\n"
HS_YAML = "ma: HS-GDM01\ntai_lieu: []\n"


@pytest.fixture()
def cay(tmp_path):
    return tc.CayNut(van_ban_gia(tmp_path / "documents"))


@pytest.fixture()
def tep(tmp_path):
    hs, bd = tmp_path / "HS-GDM01.yaml", tmp_path / "BD-MAU.yaml"
    hs.write_bytes(HS_YAML.encode("utf-8"))  # ghi bytes: write_text trên Windows đổi xuống dòng thành CRLF
    bd.write_bytes(BD_YAML.encode("utf-8"))
    return {"HS-GDM01": hs, "BD-MAU": bd}


def lap(cay, tep, phieu=PHIEU, h=HANG, the=None, git=GIT, so_tay="1.3"):
    return dv.lap(phieu, cay, h, the or cac_the(), None, tep, git, so_tay)


def phan(lech):
    return [m["phan"] for m in lech]


# ------------------------------------------------------------------ thu căn cứ, mã GĐ3

def test_thu_can_cu_bo_khoa_dau_vet():
    assert dv.thu_can_cu(PHIEU) == sorted([f"{A}::D1::K1::P-b", f"{A}::D2::K1"])


def test_dot_bien_can_cu_trong_dau_vet_khong_duoc_thu():
    p = copy.deepcopy(PHIEU)
    p["dau_vet"]["can_cu"].append({"nut": f"{A}::D1::K2"})
    p["ket_luan"][0]["ghi_chu"] = {"dau_vet": f"{A}::D1::K2"}  # khóa dau_vet ở cấp sâu cũng bỏ
    assert f"{A}::D1::K2" not in dv.thu_can_cu(p)
    p["ket_luan"][0]["can_cu"].append(f"{A}::D1::K2")  # cùng mã nằm ngoài dau_vet → phải thu
    assert f"{A}::D1::K2" in dv.thu_can_cu(p)


def test_thu_can_cu_khong_trung_va_sap_xep():
    p = copy.deepcopy(PHIEU)
    p["suy_luan"].append({"can_cu": [f"{A}::D1::K1::P-b", f"{A}::D1::K1::P-b"]})
    ra = dv.thu_can_cu(p)
    assert ra == sorted(set(ra)) and ra.count(f"{A}::D1::K1::P-b") == 1


def test_thu_ma_gd3_lay_dung_goc():
    assert dv.thu_ma_gd3(PHIEU) == {"ho_so": ["HS-GDM01"], "ban_do": ["BD-MAU"]}
    p = copy.deepcopy(PHIEU)
    p["ho_so"] = ["HS-GDM01", "HS-KHAC02"]
    p["du_kien"].append({"nguon": "HS-THU3-DK001"})
    p["gia_dinh"] = ["hs-gdm01-tl001", "HS-GDM01-TL1", "XHS-GDM01", "HS-G", "BD-MAU2-DKN001"]
    assert dv.thu_ma_gd3(p) == {"ho_so": ["HS-GDM01", "HS-KHAC02", "HS-THU3"], "ban_do": ["BD-MAU", "BD-MAU2"]}


def test_dot_bien_ma_gd3_trong_dau_vet_khong_duoc_thu():
    assert "HS-KHAC" not in dv.thu_ma_gd3(PHIEU)["ho_so"]
    assert "BD-CU" not in dv.thu_ma_gd3(PHIEU)["ban_do"]


# ------------------------------------------------------------------ lập

def test_lap_du_truong(cay, tep):
    d = lap(cay, tep)
    assert set(d) == {"ngay_hoi", "commit", "cay_sach", "so_tay", "can_cu", "ho_so", "ban_do"}
    assert d["ngay_hoi"] == "2026-11-03" and d["commit"] == "a" * 40 and d["cay_sach"] is True and d["so_tay"] == "1.3"
    assert [c["nut"] for c in d["can_cu"]] == dv.thu_can_cu(PHIEU)
    assert all(re.fullmatch(r"[0-9a-f]{64}", c["sha256"]) for c in d["can_cu"] + d["ho_so"] + d["ban_do"])
    assert d["ho_so"] == [{"ma": "HS-GDM01", "sha256": hashlib.sha256(HS_YAML.encode("utf-8")).hexdigest()}]
    assert d["ban_do"] == [{"ma": "BD-MAU", "phien_ban": "0.1",
                            "sha256": hashlib.sha256(BD_YAML.encode("utf-8")).hexdigest()}]
    json.dumps(d, ensure_ascii=False)  # in được JSON


def test_ngay_hoi_kieu_date_cua_yaml(cay, tep):
    p = copy.deepcopy(PHIEU)
    p["ngay_hoi"] = date(2026, 11, 3)
    assert lap(cay, tep, p) == lap(cay, tep)


@pytest.mark.parametrize("gia_tri", [None, "", "03/11/2026", "2026-13-01"])
def test_dot_bien_ngay_hoi_sai_bi_tu_choi(cay, tep, gia_tri):
    p = copy.deepcopy(PHIEU)
    p["ngay_hoi"] = gia_tri
    with pytest.raises(dv.LoiDauVet):
        lap(cay, tep, p)


def test_hai_ngay_chay_khong_lech(cay, tep, monkeypatch):
    class Ngay(date):
        hom_nay = date(2026, 11, 3)

        @classmethod
        def today(cls):
            return cls.hom_nay

    monkeypatch.setattr(dv.tra_cuu, "date", Ngay)
    cu = lap(cay, tep)
    Ngay.hom_nay = date(2027, 6, 30)  # chạy lại muộn hơn 30 ngày sau ngày kiểm thẻ
    moi = lap(cay, tep, git={"commit": "b" * 40, "cay_sach": False})
    assert dv.so_sanh(cu, moi) == []


def test_the_kiem_lai_khong_lech(cay, tep):
    """Thẻ kiểm lại (đổi ngay_kiem_tra) làm đổi nhac_kiem_tra của tai_ngay, nhưng dấu vết không đổi."""
    ma = f"{A}::D1::K1::P-b"
    gan, xa = cac_the(), cac_the(ngay_kiem_tra="2026-08-01")
    tho_gan = tc.tai_ngay(ma, "2026-11-03", cay, HANG, gan, date(2026, 11, 3), True)
    tho_xa = tc.tai_ngay(ma, "2026-11-03", cay, HANG, xa, date(2026, 11, 3), True)
    assert tho_gan["nhac_kiem_tra"] != tho_xa["nhac_kiem_tra"]  # tiền đề: khóa này thật sự phụ thuộc ngày
    assert dv.so_sanh(lap(cay, tep, the=gan), lap(cay, tep, the=xa)) == []


def test_dot_bien_khong_bo_nhac_kiem_tra_thi_bao_lech_gia(cay, tep, monkeypatch):
    """Ca cố ý sai: không bỏ khóa nhac_kiem_tra khi băm → thẻ kiểm lại làm dấu vết lệch (báo nhầm «cần xem lại»)."""
    monkeypatch.setattr(dv, "KHOA_PHU_THUOC_NGAY_CHAY", ())
    lech = dv.so_sanh(lap(cay, tep), lap(cay, tep, the=cac_the(ngay_kiem_tra="2026-08-01")))
    assert lech and set(phan(lech)) == {"can_cu"}


def test_ma_nut_khong_co_that(cay, tep):
    p = copy.deepcopy(PHIEU)
    p["ket_luan"][0]["can_cu"].append(f"{A}::D9::K9")
    d = lap(cay, tep, p)
    bam = {c["nut"]: c["sha256"] for c in d["can_cu"]}
    assert bam[f"{A}::D9::K9"] == hashlib.sha256(b"KHONG_CO_NUT").hexdigest()
    assert bam[f"{A}::D1::K1::P-b"] != bam[f"{A}::D9::K9"]


def test_ho_so_rong_van_chay(cay, tep):
    p = copy.deepcopy(PHIEU)
    p["ho_so"] = []
    p["du_kien"][0]["nguon"] = "Tài liệu ngoài hồ sơ"
    d = lap(cay, tep, p)
    assert d["ho_so"] == [] and d["ban_do"] and d["can_cu"]


def test_ma_khong_co_tep(cay, tep):
    d = lap(cay, {})
    rong = hashlib.sha256(b"KHONG_CO_TEP").hexdigest()
    assert d["ho_so"] == [{"ma": "HS-GDM01", "sha256": rong}]
    assert d["ban_do"] == [{"ma": "BD-MAU", "phien_ban": "", "sha256": rong}]
    assert phan(dv.so_sanh(lap(cay, tep), d)) == ["ho_so", "ban_do"]


def test_dot_bien_ban_do_hong_bi_tu_choi(cay, tep):
    tep["BD-MAU"].write_text("ma: [\n", encoding="utf-8")
    with pytest.raises(dv.LoiDauVet):
        lap(cay, tep)


# ------------------------------------------------------------------ so sánh: đổi từng phần

def test_khong_doi_thi_khong_lech(cay, tep):
    assert dv.so_sanh(lap(cay, tep), lap(cay, tep)) == []


def test_dot_bien_can_cu_sua_sha(cay, tep):
    cu = lap(cay, tep)
    cu["can_cu"][0]["sha256"] = "0" * 64
    lech = dv.so_sanh(cu, lap(cay, tep))
    assert phan(lech) == ["can_cu"] and lech[0]["ma"] == cu["can_cu"][0]["nut"] and "QT-08" in lech[0]["noi_dung"]


def test_dot_bien_can_cu_doi_that_do_hang_sua_doi_moi(cay, tep):
    cu = lap(cay, tep)
    moi = lap(cay, tep, h=HANG + [hang(f"{A}::D1::K1::P-b", "sửa đổi", "2026-06-01")])
    lech = dv.so_sanh(cu, moi)
    assert phan(lech) == ["can_cu"] and lech[0]["ma"] == f"{A}::D1::K1::P-b"


def test_dot_bien_can_cu_doi_chu_nut(cay, tep, tmp_path):
    cu = lap(cay, tep)
    tl = tmp_path / "documents" / f"{A}.json"
    tl.write_text(tl.read_text(encoding="utf-8").replace("b) Điểm b.", "b) Điểm b đã đổi chữ."), encoding="utf-8")
    lech = dv.so_sanh(cu, lap(tc.CayNut(tmp_path / "documents"), tep))
    assert phan(lech) == ["can_cu"] and lech[0]["ma"] == f"{A}::D1::K1::P-b"


def test_dot_bien_ho_so_doi_noi_dung(cay, tep):
    cu = lap(cay, tep)
    tep["HS-GDM01"].write_text(HS_YAML + "ghi_chu: đổi\n", encoding="utf-8")
    lech = dv.so_sanh(cu, lap(cay, tep))
    assert phan(lech) == ["ho_so"] and lech[0]["ma"] == "HS-GDM01"


def test_dot_bien_ban_do_doi_noi_dung_giu_phien_ban(cay, tep):
    cu = lap(cay, tep)
    tep["BD-MAU"].write_text(BD_YAML.replace("dieu_kien: []", "dieu_kien: [{ma: BD-MAU-DK001}]"), encoding="utf-8")
    moi = lap(cay, tep)
    assert moi["ban_do"][0]["phien_ban"] == cu["ban_do"][0]["phien_ban"] == "0.1"
    lech = dv.so_sanh(cu, moi)
    assert phan(lech) == ["ban_do"] and lech[0]["ma"] == "BD-MAU" and "sha256" in lech[0]["noi_dung"]


def test_dot_bien_ban_do_doi_phien_ban(cay, tep):
    cu = lap(cay, tep)
    tep["BD-MAU"].write_text(BD_YAML.replace('"0.1"', '"0.2"'), encoding="utf-8")
    lech = dv.so_sanh(cu, lap(cay, tep))
    assert phan(lech) == ["ban_do"] and "0.2" in lech[0]["noi_dung"]


def test_dot_bien_doi_so_tay(cay, tep):
    lech = dv.so_sanh(lap(cay, tep), lap(cay, tep, so_tay="1.4"))
    assert phan(lech) == ["so_tay"] and "1.4" in lech[0]["noi_dung"]


def test_dot_bien_thieu_va_them_can_cu(cay, tep):
    bot = copy.deepcopy(PHIEU)
    bot["suy_luan"][0]["can_cu"] = []
    du, it = lap(cay, tep), lap(cay, tep, bot)
    assert dv.so_sanh(du, it) == [{"phan": "thieu", "ma": f"{A}::D2::K1",
                                   "noi_dung": f"căn cứ {A}::D2::K1 có ở dấu vết cũ, dấu vết mới không có"}]
    lech = dv.so_sanh(it, du)
    assert phan(lech) == ["them"] and lech[0]["ma"] == f"{A}::D2::K1"


def test_dot_bien_thieu_ho_so(cay, tep):
    p = copy.deepcopy(PHIEU)
    p["ho_so"] = []
    p["du_kien"][0]["nguon"] = "Tài liệu ngoài hồ sơ"
    lech = dv.so_sanh(lap(cay, tep), lap(cay, tep, p))
    assert phan(lech) == ["thieu"] and lech[0]["ma"] == "HS-GDM01"


def test_khong_so_commit_va_cay_sach(cay, tep):
    assert dv.so_sanh(lap(cay, tep), lap(cay, tep, git={"commit": "", "cay_sach": False})) == []


def test_so_sanh_chiu_dau_vet_hong():
    assert phan(dv.so_sanh({}, {"so_tay": "1.3", "can_cu": [{"nut": f"{A}::D1", "sha256": "x"}]})) == ["so_tay",
                                                                                                    "them"]
    assert dv.so_sanh({"can_cu": "khong phai danh sach"}, {"can_cu": None}) == []


# ------------------------------------------------------------------ Git, tìm tệp

def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=kiem-thu", "-c", "user.email=kiem-thu@may", *args], cwd=cwd,
                   check=True, capture_output=True)


def test_hien_trang_git_kho_tam(tmp_path):
    kho = tmp_path / "kho"
    kho.mkdir()
    _git(kho, "init", "-q")
    (kho / "a.txt").write_text("a\n", encoding="utf-8")
    _git(kho, "add", "a.txt")
    _git(kho, "commit", "-q", "-m", "mot")
    ht = dv.hien_trang_git(kho)
    assert re.fullmatch(r"[0-9a-f]{40}", ht["commit"]) and ht["cay_sach"] is True
    (kho / "a.txt").write_text("b\n", encoding="utf-8")  # đột biến: cây bẩn
    assert dv.hien_trang_git(kho) == {"commit": ht["commit"], "cay_sach": False}


def test_dot_bien_khong_phai_kho_git(tmp_path):
    assert dv.hien_trang_git(tmp_path / "khong-co") == {"commit": "", "cay_sach": False}


def test_tim_tep_trong_du_lieu_gd3():
    ra = dv.tim_tep(["BD-MAU", "HS-GDM01", "BD-KHONG-CO"])
    assert ra["BD-MAU"].name == "BD-MAU.yaml" and ra["HS-GDM01"].name == "HS-GDM01.yaml" and "BD-KHONG-CO" not in ra


def test_dot_bien_tim_tep_trung_ma(tmp_path):
    (tmp_path / "a.yaml").write_text("ma: HS-X1\n", encoding="utf-8")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "c.yml").write_text("ma: HS-X1\n", encoding="utf-8")
    (tmp_path / "hong.yaml").write_text("ma: [\n", encoding="utf-8")
    with pytest.raises(dv.LoiDauVet):
        dv.tim_tep(["HS-X1"], tmp_path)
    assert dv.tim_tep(["HS-X2"], tmp_path) == {}


# ------------------------------------------------------------------ dòng lệnh (kho ngữ liệu đã dựng trong data/)

def _chay(*args):
    return subprocess.run([sys.executable, "scripts/dau_vet.py", *map(str, args)], cwd=ROOT, capture_output=True,
                          text=True, encoding="utf-8")


def test_dong_lenh_ma_0_tren_phieu_mau(tmp_path):
    phieu = tmp_path / "phieu.yaml"
    phieu.write_text("ma: PT-20261203-001\nngay_hoi: 2026-12-09\nho_so: HS-GDM01\nket_luan:\n"
                     "  - can_cu: [L143-2025-QH15::D33, L143-2025-QH15::D999, BD-MAU-DK001]\n", encoding="utf-8")
    hs = tmp_path / "hs.yaml"
    hs.write_bytes(HS_YAML.encode("utf-8"))
    r = _chay(phieu, "--tep", f"HS-GDM01={hs}", "--so-tay", "1.3")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["ngay_hoi"] == "2026-12-09" and d["so_tay"] == "1.3" and re.fullmatch(r"[0-9a-f]{40}", d["commit"])
    bam = {c["nut"]: c["sha256"] for c in d["can_cu"]}
    assert set(bam) == {"L143-2025-QH15::D33", "L143-2025-QH15::D999"}
    assert bam["L143-2025-QH15::D999"] == hashlib.sha256(b"KHONG_CO_NUT").hexdigest() != bam["L143-2025-QH15::D33"]
    assert d["ho_so"] == [{"ma": "HS-GDM01", "sha256": hashlib.sha256(HS_YAML.encode("utf-8")).hexdigest()}]
    tep_bd = ROOT / "du-lieu-gd3" / "cong-khai" / "ban-do" / "BD-MAU.yaml"  # tự tìm trong du-lieu-gd3/
    assert d["ban_do"] == [{"ma": "BD-MAU", "phien_ban": "0.1",
                            "sha256": hashlib.sha256(tep_bd.read_bytes()).hexdigest()}]
    assert dv.so_sanh(d, json.loads(_chay(phieu, "--tep", f"HS-GDM01={hs}").stdout)) == []


@pytest.mark.parametrize("noi_dung", ["ma: [\n", "- mot\n- hai\n", "ma: PT-1\nngay_hoi: 09/12/2026\n"])
def test_dot_bien_dong_lenh_ma_2_tep_hong(tmp_path, noi_dung):
    hong = tmp_path / "hong.yaml"
    hong.write_text(noi_dung, encoding="utf-8")
    r = _chay(hong)
    assert r.returncode == 2 and "loi" in json.loads(r.stderr) and r.stdout == ""


def test_dot_bien_dong_lenh_tham_so_tep_sai(tmp_path):
    phieu = tmp_path / "phieu.yaml"
    phieu.write_text("ma: PT-1\nngay_hoi: 2026-12-09\n", encoding="utf-8")
    r = _chay(phieu, "--tep", "HS-GDM01")
    assert r.returncode == 2 and "MA=duong_dan" in json.loads(r.stderr)["loi"]


def test_bam_tep_khong_doi_theo_kieu_xuong_dong(tmp_path):
    """Git đổi LF ↔ CRLF khi lấy tệp ra không được làm dấu vết báo lệch giả; đổi nội dung thật vẫn lệch."""
    a, b, c = tmp_path / "a.yaml", tmp_path / "b.yaml", tmp_path / "c.yaml"
    a.write_bytes(b"ma: HS-X\nphien_ban: 1\n")
    b.write_bytes(b"ma: HS-X\r\nphien_ban: 1\r\n")
    c.write_bytes(b"ma: HS-X\nphien_ban: 2\n")
    assert dv._bam_tep(a) == dv._bam_tep(b)
    assert dv._bam_tep(a) != dv._bam_tep(c)


def test_dau_vet_gom_nut_luat_trong_dieu_kien_ban_do_duoc_dan(tmp_path):
    """Phản biện 14/12: phiếu dẫn BD-…-DKN… thì nút luật bên trong điều kiện cũng vào dấu vết."""
    bd = tmp_path / "BD-XY.yaml"
    bd.write_bytes("ma: BD-XY\ndieu_kien:\n  - ma: BD-XY-DKN001\n    can_cu: [L143-2025-QH15::D33]\n"
                   "    tham_chieu: [ND96-2026-CP::D64]\n  - ma: BD-XY-DKN002\n    can_cu: [L31-2024-QH15::D1]\n"
                   .encode("utf-8"))
    nut = dv.nut_trong_dieu_kien({"dong": [{"can_cu": ["BD-XY-DKN001"]}]}, {"BD-XY": bd})
    assert nut == ["L143-2025-QH15::D33", "ND96-2026-CP::D64"]
