"""tests/test_cho_may_ranh.py — công cụ đợi máy rảnh trước khi chạy cổng (lỗi lặp n3e, b8n2d; 09/12/2026).

Vòng đợi kiểm bằng bộ lấy mẫu giả và đồng hồ giả (không ngủ thật). Ca `dot_bien`: máy bận theo từng lý do phải bị
nhận là bận; mẫu đúng ngưỡng chưa phải rảnh; quá trần thì dừng mã 4. Ngưỡng phải giữ nguyên giá trị đã dùng tay.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import pytest

import cho_may_ranh as cmr  # scripts/ đã vào sys.path ở tests/conftest.py

RANH = cmr.Mau(cpu=5.0, bo_nho_ao_trong_gb=12.0)
BAN_CPU = cmr.Mau(cpu=80.0, bo_nho_ao_trong_gb=12.0)
BAN_BO_NHO = cmr.Mau(cpu=5.0, bo_nho_ao_trong_gb=2.0)
BAN_KIEM_THU = cmr.Mau(cpu=5.0, bo_nho_ao_trong_gb=12.0, kiem_thu_khac=["python.exe 1: python -m pytest tests"])


class DongHoGia:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def ngu(self, giay: float) -> None:
        self.t += giay


def chay_cho(chuoi_mau: list[cmr.Mau], tran_giay: float = 600, nhip: float = 10):
    """Lấy lần lượt các mẫu (mẫu cuối lặp lại mãi); mỗi lần lấy mẫu tốn thêm 5 giây giả."""
    dh = DongHoGia()
    i = {"n": 0}

    def lay() -> cmr.Mau:
        dh.t += 5
        m = chuoi_mau[min(i["n"], len(chuoi_mau) - 1)]
        i["n"] += 1
        return m

    in_ra: list[str] = []
    ranh, lich_su = cmr.cho(lay, dh.ngu, dh, tran_giay, nhip, in_ra.append)
    return ranh, lich_su, in_ra, dh.t


# ------------------------------------------------------------------ ngưỡng

def test_nguong_giu_nguyen_gia_tri_da_dung_tay():
    assert cmr.NGUONG_CPU == 25.0 and cmr.NGUONG_BO_NHO_AO_GB == 6.0 and cmr.SO_MAU_LIEN == 3


def test_mau_ranh_khong_co_ly_do():
    assert cmr.ly_do_ban(RANH) == []


def test_dot_bien_cpu_cao_la_ban():
    assert any("CPU" in x for x in cmr.ly_do_ban(BAN_CPU))


def test_dot_bien_cpu_dung_nguong_la_ban():
    assert cmr.ly_do_ban(cmr.Mau(cpu=25.0, bo_nho_ao_trong_gb=12.0)), "CPU phải NHỎ HƠN 25%, đúng 25% chưa rảnh"


def test_dot_bien_thieu_bo_nho_ao_la_ban():
    assert any("bộ nhớ ảo" in x for x in cmr.ly_do_ban(BAN_BO_NHO))


def test_dot_bien_bo_nho_ao_dung_nguong_la_ban():
    assert cmr.ly_do_ban(cmr.Mau(cpu=5.0, bo_nho_ao_trong_gb=6.0)), "bộ nhớ ảo trống phải LỚN HƠN 6 GB"


def test_dot_bien_co_kiem_thu_khac_la_ban():
    assert any("kiểm thử khác" in x for x in cmr.ly_do_ban(BAN_KIEM_THU))


def test_loi_liet_ke_tien_trinh_khong_chan_nhung_duoc_ghi():
    m = cmr.Mau(cpu=5.0, bo_nho_ao_trong_gb=12.0, loi_tien_trinh="powershell hỏng")
    assert cmr.ly_do_ban(m) == []
    ranh, _, in_ra, _ = chay_cho([m])
    assert ranh and any("[CHU Y]" in s for s in in_ra)


# ------------------------------------------------------------------ nhận tiến trình kiểm thử

@pytest.mark.parametrize("ten, dong_lenh", [
    ("python.exe", r"D:\x\.venv\Scripts\python.exe -m pytest tests -q"),
    ("python.exe", r'"C:\Py\python.exe" "C:\Py\Scripts\pytest.exe" -x'),
    ("pytest.exe", r"pytest"),
    ("python.exe", r".venv\Scripts\python scripts\kiem_cong.py --gd 2b"),
    ("python.exe", r"python scripts/build_all.py --skip-tests"),
    ("node.exe", r"node tests/test_search_stress.js"),
    ("node.exe", r'"C:\Program Files\nodejs\node.exe" D:\p\src\a.test.js'),
    ("node.exe", r"node --test D:\p\tests"),
    ("node.exe", r"node D:\p\node_modules\jest\bin\jest.js"),
])
def test_dot_bien_nhan_ra_kiem_thu(ten, dong_lenh):
    assert cmr.la_kiem_thu(ten, dong_lenh), dong_lenh


@pytest.mark.parametrize("ten, dong_lenh", [
    ("python.exe", r"D:/he-thong-phap-ly-bds/ma-nguon/.venv/Scripts/python.exe -B D:/x/scripts/may_chu_mcp.py"),
    ("python.exe", r"D:\zalo-luu-tru\.venv\Scripts\python.exe D:\zalo-luu-tru\src\mcp_kho_tin.py"),
    ("python.exe", r'"C:\Users\A\.local\bin\markitdown-mcp.exe"'),
    ("node.exe", r'"C:/node.exe" C:/npx/node_modules/chrome-devtools-mcp/build/src/bin/chrome-devtools-mcp.js'),
    ("node.exe", r'"C:\node.exe" C:\npm\node_modules\rea-agents\scripts\rea.mjs mcp'),
    ("chrome.exe", r"chrome.exe --headless pytest"),
    ("python.exe", ""),
])
def test_khong_nhan_nham_tien_trinh_thuong_tru(ten, dong_lenh):
    assert not cmr.la_kiem_thu(ten, dong_lenh), dong_lenh


def test_bo_qua_chinh_minh_va_tien_trinh_cha():
    ds = [{"ProcessId": 10, "ParentProcessId": 1, "Name": "python.exe", "CommandLine": "python -m pytest"},
          {"ProcessId": 20, "ParentProcessId": 10, "Name": "python.exe", "CommandLine": "python scripts/kiem_cong.py"},
          {"ProcessId": 30, "ParentProcessId": 1, "Name": "node.exe", "CommandLine": "node tests/test_a.js"}]
    bo_qua = cmr.to_tien(ds, 20)
    assert bo_qua == {20, 10, 1}
    ra = cmr.loc_kiem_thu(ds, bo_qua)
    assert len(ra) == 1 and ra[0].startswith("node.exe 30")


# ------------------------------------------------------------------ vòng đợi

def test_may_ranh_chay_ngay_sau_ba_mau():
    ranh, lich_su, _, t = chay_cho([RANH])
    assert ranh and len(lich_su) == 3
    assert t < 60, "máy rảnh thì không đợi lâu hơn ba mẫu"


def test_dot_bien_may_ban_mai_thi_qua_tran_va_khong_ranh():
    ranh, lich_su, in_ra, t = chay_cho([BAN_CPU], tran_giay=120)
    assert not ranh
    assert 120 <= t < 200, "phải dừng ở trần, không đợi mãi"
    assert all(m["ly_do_ban"] for m in lich_su)
    assert any(s.startswith("[DOI]") and "CPU" in s for s in in_ra), "phải in lý do đợi"


def test_dot_bien_ban_xen_giua_thi_dem_lai_tu_dau():
    ranh, lich_su, _, _ = chay_cho([RANH, RANH, BAN_BO_NHO, RANH, RANH, RANH])
    assert ranh and len(lich_su) == 6, "mẫu bận xen giữa phải đặt lại bộ đếm mẫu liền"


def test_ban_roi_ranh_thi_doi_roi_chay():
    ranh, lich_su, in_ra, _ = chay_cho([BAN_KIEM_THU, BAN_KIEM_THU, RANH])
    assert ranh and len(lich_su) == 5
    assert sum(1 for s in in_ra if s.startswith("[DOI]")) == 1, "lý do giống nhau chỉ in một lần"


def test_dot_bien_main_qua_tran_tra_ma_4(monkeypatch, tmp_path: Path):
    dh = DongHoGia()
    monkeypatch.setattr(cmr.time, "sleep", dh.ngu)
    monkeypatch.setattr(cmr.time, "monotonic", lambda: dh.t)
    monkeypatch.setattr(cmr, "lay_mau_that", lambda: (dh.ngu(30), BAN_BO_NHO)[1])
    ra = tmp_path / "cho.json"
    assert cmr.main(["--tran-phut", "1", "--ra", str(ra)]) == cmr.MA_BAN
    bc = json.loads(ra.read_text(encoding="utf-8"))
    assert bc["ranh"] is False and bc["nguong"]["cpu_nho_hon"] == 25.0 and bc["so_mau"] >= 2


def test_main_may_ranh_tra_ma_0(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(cmr, "lay_mau_that", lambda: RANH)
    monkeypatch.setattr(cmr.time, "sleep", lambda s: None)
    assert cmr.main(["--tran-phut", "5", "--ra", str(tmp_path / "c.json")]) == cmr.MA_RANH


def test_dot_bien_tham_so_sai_tra_ma_2():
    assert cmr.main(["--tran-phut", "0"]) == cmr.MA_THAM_SO


def test_khong_co_tham_so_ha_nguong():
    chu = (Path(cmr.__file__)).read_text(encoding="utf-8")
    assert "--nguong" not in chu and "--cpu" not in chu, "ngưỡng không được chỉnh qua dòng lệnh"


# ------------------------------------------------------------------ đo thật trên máy

def test_do_that_tra_so_hop_le(monkeypatch):
    assert os.name == "nt", "dự án chỉ chạy trên Windows (chay-cong.bat) — đo bằng API Windows, không bỏ qua (Sàn 2.1)"
    monkeypatch.setattr(cmr, "CUA_SO_CPU_GIAY", 0.5)
    m = cmr.lay_mau_that()
    assert 0.0 <= m.cpu <= 100.0
    assert m.bo_nho_ao_trong_gb > 0
    assert m.loi_tien_trinh == "", m.loi_tien_trinh
    assert not any("test_cho_may_ranh" in x for x in m.kiem_thu_khac), "không được tự nhận chính lượt pytest này"


def test_dot_bien_dau_ra_khong_phai_utf8_khong_lam_hong(tmp_path: Path):
    """Lỗi gặp 09/12/2026 khi chạy thử: luồng ra cp1252 (tệp cổng chuyển vào tệp) làm print tiếng Việt hỏng, mã 1
    → tệp cổng dừng oan. Chạy công cụ thật với PYTHONIOENCODING=cp1252: phải không có Traceback, mã 0 hoặc 4."""
    assert os.name == "nt", "dự án chỉ chạy trên Windows (chay-cong.bat)"
    import subprocess
    r = subprocess.run([sys.executable, str(Path(cmr.__file__)), "--tran-phut", "0.05", "--nhip-giay", "0"],
                       capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"}, timeout=120, check=False)
    assert b"Traceback" not in r.stderr, r.stderr.decode("utf-8", "replace")[-600:]
    assert r.returncode in (cmr.MA_RANH, cmr.MA_BAN), r.returncode


# ------------------------------------------------------------------ D13: chỉ kiểm thử của dự án này làm cổng chờ
# (17/12/2026, Thủy Còi chọn A): cổng `main-d10c` quá trần 60 phút vì kiểm thử dự án Kỳ Môn chạy liên tục.

TT_DU_AN_KHAC = {"ProcessId": 41, "ParentProcessId": 1, "Name": "python.exe",
                 "CommandLine": r"D:\ky-mon-don-giap\.venv312\Scripts\python.exe -m pytest -q -p no:cacheprovider"}
TT_DU_AN_NAY = {"ProcessId": 42, "ParentProcessId": 1, "Name": "python.exe",
                "CommandLine": r"D:\he-thong-phap-ly-bds\ma-nguon\.venv\Scripts\python.exe -m pytest tests -q"}
TT_WORKTREE = {"ProcessId": 43, "ParentProcessId": 1, "Name": "node.exe",
               "CommandLine": r"node C:\Users\Admin\orca\workspaces\ma-nguon\d12-d13\tests\test_search_stress.js"}


THU_MUC_KHAC = r"D:\ky-mon-don-giap"


def _lay_mau_voi(monkeypatch, ds: list[dict], thu_muc: dict | None = None) -> cmr.Mau:
    """`thu_muc`: pid → thư mục làm việc giả (mặc định mọi pid ở THU_MUC_KHAC; None = không đọc được)."""
    tm = thu_muc or {}
    monkeypatch.setattr(cmr, "thu_muc_lam_viec", lambda pid: tm.get(pid, THU_MUC_KHAC))
    monkeypatch.setattr(cmr, "cpu_trung_binh", lambda giay: 5.0)
    monkeypatch.setattr(cmr, "bo_nho_ao_trong_gb", lambda: 12.0)
    monkeypatch.setattr(cmr, "liet_ke_tien_trinh", lambda: ds)
    return cmr.lay_mau_that()


@pytest.mark.parametrize("dong_lenh, cua_du_an", [
    (TT_DU_AN_NAY["CommandLine"], True),
    (TT_WORKTREE["CommandLine"], True),
    ("D:/He-Thong-Phap-Ly-BDS/ma-nguon/.venv/Scripts/python.exe scripts/kiem_cong.py", True),
    (TT_DU_AN_KHAC["CommandLine"], False),
    (r"C:\Users\Admin\orca\workspaces\ky-mon\x\.venv\Scripts\python.exe -m pytest", False),
    ("python -m pytest tests", False),
    ("D:/he-thong-phap-ly-bds-demo/.venv/Scripts/python.exe -m pytest", False),  # Codex PR #20: ranh giới thư mục
    ('"D:/he-thong-phap-ly-bds demo/.venv/Scripts/python.exe" -m pytest', False),  # xác nhận hẹp: khoảng trắng
    ("D:/x he-thong-phap-ly-bds/.venv/Scripts/python.exe -m pytest", False),
    ("D:/he-thong-phap-ly-bds demo/", False),
    ("D:/he-thong-phap-ly-bds", True),
    (r"C:\Users\Admin\orca\workspaces\ma-nguon-khac\x\python.exe -m pytest", False),
    (r'"D:\he-thong-phap-ly-bds\ma-nguon\.venv\Scripts\python.exe" -m pytest', True),
])
def test_nhan_tien_trinh_cua_du_an(dong_lenh, cua_du_an):
    assert cmr.la_cua_du_an(dong_lenh) is cua_du_an


def test_kiem_thu_du_an_khac_khong_lam_cong_cho_nhung_duoc_ghi(monkeypatch):
    m = _lay_mau_voi(monkeypatch, [TT_DU_AN_KHAC])
    assert m.kiem_thu_khac == [] and cmr.ly_do_ban(m) == []
    assert len(m.kiem_thu_du_an_khac) == 1 and "ky-mon-don-giap" in m.kiem_thu_du_an_khac[0]
    ranh, lich_su, in_ra, _ = chay_cho([m])
    assert ranh and any(s.startswith("[GHI]") and "ky-mon-don-giap" in s for s in in_ra)
    assert lich_su[0]["kiem_thu_du_an_khac"] == m.kiem_thu_du_an_khac


@pytest.mark.parametrize("tt", [TT_DU_AN_NAY, TT_WORKTREE], ids=["thu_muc_du_an", "worktree_orca"])
def test_dot_bien_kiem_thu_cua_du_an_van_lam_cong_cho(monkeypatch, tt):
    """Ca cố ý sai về phía lỏng: kiểm thử của chính dự án (kể cả trong worktree Orca) vẫn phải làm cổng chờ."""
    m = _lay_mau_voi(monkeypatch, [TT_DU_AN_KHAC, tt])
    assert len(m.kiem_thu_khac) == 1 and str(tt["ProcessId"]) in m.kiem_thu_khac[0]
    assert any("kiểm thử khác" in x for x in cmr.ly_do_ban(m))
    ranh, _, _, _ = chay_cho([m], tran_giay=60)
    assert not ranh


def test_dot_bien_dem_moi_du_an_thi_du_an_khac_lam_cong_cho(monkeypatch):
    """Ca cố ý sai: coi mọi kiểm thử là của dự án (bản trước D13) thì kiểm thử Kỳ Môn làm cổng chờ — ca trên trượt."""
    monkeypatch.setattr(cmr, "la_cua_du_an", lambda dong_lenh: True)
    m = _lay_mau_voi(monkeypatch, [TT_DU_AN_KHAC])
    assert m.kiem_thu_khac and cmr.ly_do_ban(m)


def test_dot_bien_khong_nhan_du_an_nao_thi_kiem_thu_cua_du_an_lot(monkeypatch):
    """Ca cố ý sai: không nhận được tiến trình nào của dự án thì kiểm thử của chính dự án lọt — ca trên trượt."""
    monkeypatch.setattr(cmr, "la_cua_du_an", lambda dong_lenh: False)
    m = _lay_mau_voi(monkeypatch, [TT_DU_AN_NAY])
    assert m.kiem_thu_khac == [] and cmr.ly_do_ban(m) == []


def test_bao_cao_ghi_kiem_thu_du_an_khac_luc_bat_dau(monkeypatch, tmp_path):
    monkeypatch.setattr(cmr, "lay_mau_that", lambda: cmr.Mau(5.0, 12.0, [], "", "", ["python.exe 41: ky-mon pytest"]))
    monkeypatch.setattr(cmr.time, "sleep", lambda s: None)
    monkeypatch.setattr(cmr.os, "name", "nt")
    ra = tmp_path / "cho.json"
    assert cmr.main(["--ra", str(ra), "--nhip-giay", "0"]) == cmr.MA_RANH
    bc = json.loads(ra.read_text(encoding="utf-8"))
    assert bc["kiem_thu_du_an_khac_luc_bat_dau"] == ["python.exe 41: ky-mon pytest"]


# Codex PR #20 vòng 1: lệnh tương đối (vd `node tests/test_search_stress.js` chạy trong worktree) nhận theo thư mục
# làm việc; dấu dự án so theo ranh giới thư mục.
TT_TUONG_DOI = {"ProcessId": 44, "ParentProcessId": 1, "Name": "node.exe", "CommandLine": "node tests/test_search_stress.js"}
WT = r"C:\Users\Admin\orca\workspaces\ma-nguon\d12-d13" + "\\"


def test_lenh_tuong_doi_trong_worktree_lam_cong_cho(monkeypatch):
    m = _lay_mau_voi(monkeypatch, [TT_TUONG_DOI], {44: WT})
    assert len(m.kiem_thu_khac) == 1 and cmr.ly_do_ban(m)


def test_cung_lenh_tuong_doi_o_thu_muc_khac_khong_lam_cong_cho(monkeypatch):
    m = _lay_mau_voi(monkeypatch, [TT_TUONG_DOI], {44: r"D:\ky-mon-don-giap\web" + "\\"})
    assert m.kiem_thu_khac == [] and len(m.kiem_thu_du_an_khac) == 1 and cmr.ly_do_ban(m) == []


def test_khong_doc_duoc_thu_muc_lam_viec_thi_van_cho(monkeypatch):
    """Không xác định được (dòng lệnh không có dấu, không đọc được thư mục) → an toàn: vẫn làm cổng chờ."""
    m = _lay_mau_voi(monkeypatch, [TT_TUONG_DOI], {44: None})
    assert len(m.kiem_thu_khac) == 1 and "không đọc được thư mục làm việc" in m.kiem_thu_khac[0]


def test_thu_muc_hau_to_demo_khong_lam_cong_cho(monkeypatch):
    tt = {**TT_DU_AN_KHAC, "CommandLine": "D:/he-thong-phap-ly-bds-demo/.venv/Scripts/python.exe -m pytest"}
    m = _lay_mau_voi(monkeypatch, [tt], {41: "D:/he-thong-phap-ly-bds-demo/"})
    assert m.kiem_thu_khac == [] and cmr.ly_do_ban(m) == []


def test_dot_bien_so_chuoi_con_thi_hau_to_demo_lam_cong_cho(monkeypatch):
    """Ca cố ý sai: so chuỗi con (bản f0dbd26) thì thư mục «…-demo» bị coi là dự án — ca trên trượt."""
    monkeypatch.setattr(cmr, "la_cua_du_an", lambda chu: any(d in (chu or "").replace("\\", "/").lower()
                                                              for d in cmr.DAU_DU_AN))
    tt = {**TT_DU_AN_KHAC, "CommandLine": "D:/he-thong-phap-ly-bds-demo/.venv/Scripts/python.exe -m pytest"}
    m = _lay_mau_voi(monkeypatch, [tt], {41: "D:/he-thong-phap-ly-bds-demo/"})
    assert m.kiem_thu_khac


def test_dot_bien_bo_qua_thu_muc_lam_viec_thi_lenh_tuong_doi_lot(monkeypatch):
    """Ca cố ý sai: chỉ xét dòng lệnh (bản f0dbd26) thì kiểm thử chạy tương đối trong worktree lọt — ca trên trượt."""
    m = _lay_mau_voi(monkeypatch, [TT_TUONG_DOI], {44: THU_MUC_KHAC})  # như thể không xét thư mục làm việc
    assert m.kiem_thu_khac == []


if os.name == "nt":  # chỉ Windows: đọc thư mục làm việc thật qua PEB
    def test_doc_thu_muc_lam_viec_that(tmp_path):
        import subprocess
        tm = tmp_path / "he-thong-phap-ly-bds" / "con"
        tm.mkdir(parents=True)
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"], cwd=str(tm))
        try:
            doc = None
            for _ in range(50):  # tiến trình vừa mở: chờ khởi tạo xong
                doc = cmr.thu_muc_lam_viec(p.pid)
                if doc:
                    break
                import time
                time.sleep(0.1)
            assert doc and Path(doc).resolve() == tm.resolve()
            assert cmr.la_cua_du_an(doc)
        finally:
            p.kill()
            p.wait()


def test_thu_muc_co_khoang_trang_sau_dau_khong_lam_cong_cho(monkeypatch):
    """Codex PR #20 xác nhận hẹp: «he-thong-phap-ly-bds demo» (khoảng trắng) là dự án khác."""
    tt = {**TT_DU_AN_KHAC, "CommandLine": '"D:\\he-thong-phap-ly-bds demo\\.venv\\Scripts\\python.exe" -m pytest'}
    m = _lay_mau_voi(monkeypatch, [tt], {41: "D:\\he-thong-phap-ly-bds demo\\"})
    assert m.kiem_thu_khac == [] and cmr.ly_do_ban(m) == []


def test_dot_bien_khoang_trang_la_ranh_gioi_thi_nhan_nham(monkeypatch):
    """Ca cố ý sai: coi khoảng trắng là ranh giới (bản f1c5a49) thì «… demo» bị coi là dự án — ca trên trượt."""
    import re
    monkeypatch.setattr(cmr, "_RE_DAU_DU_AN", re.compile(
        r"(?:^|[\s\"'=;:/])(?:he-thong-phap-ly-bds|[^\s\"'=;]*/orca/workspaces/ma-nguon)(?=/|[\s\"';]|$)"))
    assert cmr.la_cua_du_an("D:/he-thong-phap-ly-bds demo/")
