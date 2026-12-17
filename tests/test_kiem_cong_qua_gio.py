"""tests/test_kiem_cong_qua_gio.py — C6 khi một lượt pytest vượt trần thời gian (D10, ngoại lệ E-D10-01, 16/12/2026).

Lỗi gốc: cổng `main-d7` ngày 16/12 bị cắt ở trần 3600 giây, `subprocess.TimeoutExpired` không được bắt nên
`kiem_cong.py` ngã, không có báo cáo. Nay: trần 5400 giây; quá trần thì C6 KHÔNG ĐẠT «quá giờ» và báo cáo vẫn được ghi.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
kc = __import__("kiem_cong")


def _qua_gio(cmd, timeout=1800, env=None, cwd=None):
    raise subprocess.TimeoutExpired(cmd, timeout)


def _luot_dat(loc: str, lan: int = 1) -> dict:
    return {"lan": lan, "loc": loc, "ma_thoat": 0, "giay": 1.0, "tests": 1, "failures": 0, "errors": 0, "skipped": 0,
            "_ket_qua": {"tests.test_td::test_a": "passed"}}


def test_tran_truyen_cho_pytest_la_5400_giay(monkeypatch, tmp_path):
    thay = []

    def gia(cmd, timeout=1800, env=None, cwd=None):
        thay.append(timeout)
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(kc, "chay", gia)
    kc.chay_pytest(1, tmp_path)
    assert thay == [5400]


@pytest.mark.parametrize("loc", sorted(kc.LOC_PYTEST))
def test_chay_pytest_qua_gio_tra_ket_qua_thay_vi_nga(monkeypatch, tmp_path, loc):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    r = kc.chay_pytest(2, tmp_path, loc=loc)
    assert "vượt trần 5400 giây" in r["qua_gio"] and loc in r["qua_gio"]
    assert r["_ket_qua"] == {}


def test_loi_khac_khong_bi_coi_la_qua_gio(monkeypatch, tmp_path):
    monkeypatch.setattr(kc, "chay", lambda *a, **k: (3, "hỏng", 1.0))
    with pytest.raises(kc.KhongChayDuoc, match="pytest không sinh"):
        kc.chay_pytest(1, tmp_path)


@pytest.mark.parametrize("nhanh", [False, True])
def test_dot_bien_c6_luot_ca_bo_qua_gio_la_khong_dat(monkeypatch, tmp_path, nhanh):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    tc = kc.danh_gia_c6(kc.chay_pytest(1, tmp_path), [], ["test_td.py"], nhanh=nhanh)
    assert tc["ket_qua"] == kc.KHONG_DAT
    assert tc["bang_chung"]["ly_do"].startswith("không đạt – quá giờ")


@pytest.mark.parametrize("cho_qua_gio", [0, 1])
def test_dot_bien_c6_luot_trinh_duyet_qua_gio_la_khong_dat(monkeypatch, tmp_path, cho_qua_gio):
    monkeypatch.setattr(kc, "chay", _qua_gio)
    cac = [_luot_dat("trinh_duyet", 2), _luot_dat("trinh_duyet", 3)]
    cac[cho_qua_gio] = kc.chay_pytest(2 + cho_qua_gio, tmp_path, loc="trinh_duyet")
    tc = kc.danh_gia_c6(_luot_dat("ca_bo"), cac, ["test_td.py"])
    assert tc["ket_qua"] == kc.KHONG_DAT and "quá giờ" in tc["bang_chung"]["ly_do"]


@pytest.mark.parametrize("qua_gio_o_lan", [1, 2])
def test_main_qua_gio_van_ghi_bao_cao_va_thoat_ma_1(monkeypatch, tmp_path, capsys, qua_gio_o_lan):
    """Chạy `main()` thật, chỉ giả các bước nặng: quá giờ ở lượt nào cũng ra báo cáo và không chạy lượt pytest sau đó."""
    ra = tmp_path / "cong.json"
    monkeypatch.setattr(sys, "argv", ["kiem_cong.py", "--gd", "1", "--ra", str(ra)])
    monkeypatch.setenv("LEGAL_NGAY_TRA", "2026-12-16")
    monkeypatch.setattr(kc, "cay_co_thay_doi_chua_luu", lambda: [])
    monkeypatch.setattr(kc, "git", lambda *a: "0" * 40)
    monkeypatch.setattr(kc, "dat_ngay_tra_cua_luot", lambda m: None)
    monkeypatch.setattr(kc, "dung", lambda lan: ({"ma_thoat": 0, "cong_doan_dat": 8}, ""))
    monkeypatch.setattr(kc, "kiem_bao_cao_cong", lambda: [])
    monkeypatch.setattr(kc, "anh_san_pham", lambda: {"a": "1"})
    monkeypatch.setattr(kc, "chay_node", lambda: {"t.js": {"ma_thoat": 0}})
    monkeypatch.setattr(kc, "kiem_ca_vang", lambda moc: {"ok": True, "_ids_ndcp_nd96": []})
    monkeypatch.setattr(kc, "kiem_do_nhay_ndcp", lambda ids: {"ok": True})
    monkeypatch.setattr(kc, "kiem_san", lambda *a: {"ok": True, "vi_pham": [], "duoc_mien_theo_ngoai_le": [],
                                                     "canh_bao": []})
    monkeypatch.setattr(kc, "kiem_tay", lambda: {"ket_qua": kc.DAT})
    da_chay = []
    that = kc.chay_pytest

    def luot(lan, thu_muc, giu_lai=None, loc="ca_bo"):
        da_chay.append(lan)
        if lan != qua_gio_o_lan:
            return _luot_dat(loc, lan)
        with monkeypatch.context() as m:
            m.setattr(kc, "chay", _qua_gio)
            return that(lan, thu_muc, giu_lai, loc)

    monkeypatch.setattr(kc, "chay_pytest", luot)
    assert kc.main() == 1
    assert da_chay == list(range(1, qua_gio_o_lan + 1))
    bc = json.loads(ra.read_text(encoding="utf-8"))
    c6 = next(x for x in bc["tieu_chi"] if x["ma"] == "C6")
    assert c6["ket_qua"] == kc.KHONG_DAT and "quá giờ" in c6["bang_chung"]["ly_do"]
    assert bc["ket_luan_may"] == kc.KHONG_DAT
    assert "không đạt – quá giờ" in capsys.readouterr().out


# ------------------------------------------------------------------ D10b: quá giờ đi qua đường diệt thật
# Duet PR #15 vòng 1: các ca trên chỉ giả `kc.chay` ném TimeoutExpired. Các ca dưới chạy `kc.chay` thật trên một
# tiến trình con có tiến trình cháu ngủ lâu, cháu giữ ống/tệp ra của con, với trần nhỏ.

import os
import threading
import time

CHAU_NGU_GIAY = 60
TRAN_NHO_GIAY = 3
CHO_TOI_DA_GIAY = 25  # cháu ngủ 60 giây: hàm quá giờ nào phải chờ cháu thì không xong trong 25 giây

CON = f"""
import subprocess, sys, time
g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep({CHAU_NGU_GIAY})"],
                     stdout=sys.stdout, stderr=sys.stderr)  # cháu giữ ống/tệp ra của con
open(sys.argv[1], "w").write(str(g.pid))
print("con-da-mo-chau", flush=True)
time.sleep({CHAU_NGU_GIAY})
"""


def _con_song(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, errors="replace").stdout
        return f'"{pid}"' in out
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:  # Linux: tiến trình đã chết chờ thu dọn (zombie) vẫn trả lời os.kill — coi là đã chết (Duet PR #17 vòng 1)
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def _diet(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def _thu_qua_gio(ham, tmp_path) -> dict:
    """Gọi `ham(cmd, timeout=TRAN_NHO_GIAY)` trong luồng riêng, chờ tối đa CHO_TOI_DA_GIAY. Luôn diệt cháu khi xong."""
    pid_file = tmp_path / "chau.pid"
    con = tmp_path / "con.py"
    con.write_text(CON, encoding="utf-8")
    kq: dict = {}

    def chay_ham():
        t0 = time.time()
        try:
            kq["tra_ve"] = ham([sys.executable, str(con), str(pid_file)], timeout=TRAN_NHO_GIAY)
        except subprocess.TimeoutExpired as exc:
            kq["qua_gio"] = exc
        kq["giay"] = time.time() - t0

    t = threading.Thread(target=chay_ham, daemon=True)
    t.start()
    t.join(CHO_TOI_DA_GIAY)
    kq["treo"] = t.is_alive()
    chau = int(pid_file.read_text()) if pid_file.exists() else None
    kq["chau_con_song"] = chau is not None and _con_song(chau)
    if chau is not None:
        _diet(chau)
    t.join(CHAU_NGU_GIAY + 30)  # luồng hàm treo được giải khi cháu chết
    return kq


def test_chay_that_qua_gio_diet_ca_cay_va_khong_treo(tmp_path):
    kq = _thu_qua_gio(kc.chay, tmp_path)
    assert not kq["treo"], "kc.chay treo khi tiến trình cháu giữ ống ra"
    assert "qua_gio" in kq and "tra_ve" not in kq
    assert kq["giay"] < CHO_TOI_DA_GIAY
    assert "con-da-mo-chau" in (kq["qua_gio"].output or "")
    assert not kq["chau_con_song"], "quá giờ mà tiến trình cháu còn sống"


def test_chay_that_khong_qua_gio_tra_ma_thoat_va_phan_ra():
    # ghi byte thẳng: cùng kết quả trên Windows và Linux (Duet PR #17 vòng 1)
    rc, out, giay = kc.chay([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ra-a\\r\\nra-b\\rra-c\\n'); "
                                                   "sys.stdout.flush(); sys.stderr.buffer.write(b'loi-d\\r\\n'); "
                                                   "sys.exit(3)"], timeout=60)
    assert rc == 3 and out == "ra-a\nra-b\nra-c\nloi-d\n" and giay >= 0


def _chay_cu(cmd, timeout=1800, env=None, cwd=None):
    """Bản `chay` trước D10b (main 3252af8), giữ nguyên để làm ca cố ý sai."""
    e = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(cwd or ROOT), env=e, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or ""), round(time.time() - t0, 2)


def test_dot_bien_chay_cu_bang_run_capture_output_bi_bat(tmp_path):
    """Ca cố ý sai: bản cũ (run + capture_output) phải trượt phép kiểm trên — treo, hoặc (nơi run không chờ ống)
    để cháu sống."""
    kq = _thu_qua_gio(_chay_cu, tmp_path)
    assert kq["treo"] or kq["chau_con_song"]


def test_dot_bien_khong_diet_cay_bi_bat(monkeypatch, tmp_path):
    """Ca cố ý sai: bỏ diệt cây (chỉ diệt tiến trình con) thì cháu còn sống — phép kiểm phải bắt."""
    monkeypatch.setattr(kc, "giet_cay", lambda p: p.kill())
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    kq = _thu_qua_gio(kc.chay, tmp_path)
    assert kq["chau_con_song"]


# ------------------------------------------------------------------ Codex PR #17 vòng 1
# (1) lệnh diệt cây lỗi (không chạy được, quá hạn, trả mã khác 0): vẫn ra TimeoutExpired, ghi «dọn cây chưa hết»,
#     tiến trình gốc vẫn bị diệt, máy kiểm không treo; (2) cháu in sau khi con thoát trong hạn: vẫn lấy đủ phần ra,
#     nhưng cháu giữ ống quá lâu thì chỉ chờ tới hết trần.

def _taskkill_tu_choi(pid):
    raise PermissionError(5, "Access is denied")


def _taskkill_qua_han(pid):
    raise subprocess.TimeoutExpired(["taskkill"], 120)


@pytest.mark.parametrize("taskkill", [_taskkill_tu_choi, _taskkill_qua_han, lambda pid: 1],
                         ids=["tu_choi", "qua_han", "ma_1"])
def test_taskkill_loi_van_bao_qua_gio_va_dua_phong_diet_ca_cay(monkeypatch, tmp_path, taskkill):
    """Codex PR #17 vòng 2: taskkill lỗi thì bước dự phòng (Toolhelp32 + TerminateProcess) vẫn diệt cháu."""
    monkeypatch.setattr(kc, "_chay_taskkill", taskkill)
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    if os.name != "nt":  # nơi khác không có taskkill: giả lỗi ở killpg, không có dự phòng nên phải có ghi chú
        monkeypatch.setattr(kc.os, "killpg", lambda *a: _taskkill_tu_choi(0), raising=False)
    kq = _thu_qua_gio(kc.chay, tmp_path)
    assert not kq["treo"]
    assert "qua_gio" in kq, kq
    assert "con-da-mo-chau" in kq["qua_gio"].output
    if os.name == "nt":
        assert not kq["chau_con_song"], "taskkill lỗi mà bước dự phòng không diệt được cháu"
        assert "dọn cây tiến trình chưa hết" not in kq["qua_gio"].output
    else:
        assert "dọn cây tiến trình chưa hết" in kq["qua_gio"].output


def test_dot_bien_bo_du_phong_diet_cay_thi_chau_song_va_co_ghi_chu(monkeypatch, tmp_path):
    """Ca cố ý sai: taskkill lỗi và bỏ bước dự phòng (diệt Job Object, diệt từng tay nắm — D10c) thì cháu còn sống —
    ca trên trượt; khi đó ghi chú «dọn cây chưa hết» phải có, nêu PID còn sống."""
    monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_tu_choi)
    monkeypatch.setattr(kc, "_diet", lambda h: None)
    monkeypatch.setattr(kc, "_diet_job", lambda job: None)
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    if os.name != "nt":
        monkeypatch.setattr(kc.os, "killpg", lambda *a: _taskkill_tu_choi(0), raising=False)
    kq = _thu_qua_gio(kc.chay, tmp_path)
    assert not kq["treo"] and "qua_gio" in kq, kq
    assert kq["chau_con_song"]
    assert "dọn cây tiến trình chưa hết" in kq["qua_gio"].output
    if os.name == "nt":
        assert "còn sống PID" in kq["qua_gio"].output


if os.name == "nt":  # chỉ Windows có bước chụp danh sách; nơi khác killpg diệt cả nhóm (không «return» sớm — đạt giả)
    def test_khong_liet_ke_duoc_cay_thi_ghi_chu_du_taskkill_dat(monkeypatch, tmp_path):
        """Không chụp được danh sách con cháu thì không kiểm được cả cây: phải có ghi chú dù taskkill báo đạt."""
        def loi(goc, them=()):
            raise OSError(5, "giả lỗi chụp danh sách")
        monkeypatch.setattr(kc, "_hau_due_windows", loi)
        monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
        kq = _thu_qua_gio(kc.chay, tmp_path)
        assert "qua_gio" in kq and "không liệt kê được cây" in kq["qua_gio"].output
        assert not kq["chau_con_song"]  # taskkill vẫn diệt cả cây


def test_chay_pytest_dua_ghi_chu_don_cay_vao_bao_cao_c6(monkeypatch, tmp_path):
    """Codex PR #17 vòng 2: ghi chú «dọn cây chưa hết» trong phần ra của TimeoutExpired phải vào lý do C6."""
    ghi_chu = "[kiem_cong] dọn cây tiến trình chưa hết (còn sống PID [123]; taskkill trả mã 1)"

    def gia(cmd, timeout=1800, env=None, cwd=None):
        raise subprocess.TimeoutExpired(cmd, timeout, output="dòng pytest\n" + ghi_chu + "\n")

    monkeypatch.setattr(kc, "chay", gia)
    r = kc.chay_pytest(1, tmp_path)
    assert ghi_chu in r["qua_gio"]
    tc = kc.danh_gia_c6(r, [], ["test_td.py"], nhanh=True)
    assert tc["ket_qua"] == kc.KHONG_DAT and ghi_chu in tc["bang_chung"]["ly_do"]


def test_chay_pytest_qua_gio_khong_ghi_chu_khi_don_het(monkeypatch, tmp_path):
    monkeypatch.setattr(kc, "chay", lambda cmd, timeout=1800, env=None, cwd=None:
                        (_ for _ in ()).throw(subprocess.TimeoutExpired(cmd, timeout, output="dòng pytest\n")))
    r = kc.chay_pytest(1, tmp_path)
    assert r["qua_gio"] == f"pytest lần 1 (ca_bo) vượt trần {kc.TRAN_PYTEST_GIAY} giây, bị cắt"


def _giet_cay_cu(p):
    """Bản `giet_cay` đầu tiên của PR #17 (8d512dc): lỗi taskkill thoát ra ngoài, giữ để làm ca cố ý sai."""
    kc._chay_taskkill(p.pid)
    p.kill()


def test_dot_bien_giet_cay_de_loi_thoat_ra_bi_bat(monkeypatch, tmp_path):
    """Ca cố ý sai: lỗi taskkill thoát khỏi giet_cay thì TimeoutExpired bị thay bằng lỗi khác — phép kiểm trên trượt."""
    monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_tu_choi)
    monkeypatch.setattr(kc, "giet_cay", _giet_cay_cu)
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    with pytest.raises(PermissionError):
        kc.chay([sys.executable, "-c", "import time; time.sleep(30)"], timeout=2)


CON_THOAT_CHAU_IN_SAU = """
import subprocess, sys
g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep({ngu}); print('chau-in-sau', flush=True)"],
                     stdout=sys.stdout, stderr=sys.stderr)
open(sys.argv[1], "w").write(str(g.pid))
print("con-xong", flush=True)
"""


def _chay_con_thoat_som(tmp_path, ngu, tran):
    con = tmp_path / "con2.py"
    con.write_text(CON_THOAT_CHAU_IN_SAU.format(ngu=ngu), encoding="utf-8")
    pid_file = tmp_path / "chau2.pid"
    t0 = time.monotonic()
    try:
        rc, out, _ = kc.chay([sys.executable, str(con), str(pid_file)], timeout=tran)
    finally:
        if pid_file.exists():
            _diet(int(pid_file.read_text()))
    return rc, out, time.monotonic() - t0


def test_chau_in_sau_khi_con_thoat_van_lay_du_phan_ra(tmp_path):
    rc, out, giay = _chay_con_thoat_som(tmp_path, ngu=1, tran=30)
    assert rc == 0 and "con-xong" in out and "chau-in-sau" in out, out
    assert giay < 20 and "ống ra vẫn mở" not in out


def test_chau_giu_ong_qua_lau_thi_chi_cho_toi_het_tran(tmp_path):
    rc, out, giay = _chay_con_thoat_som(tmp_path, ngu=CHAU_NGU_GIAY, tran=4)
    assert rc == 0 and "con-xong" in out and "chau-in-sau" not in out
    assert "ống ra vẫn mở tới hết trần" in out
    assert giay < 15


def test_dot_bien_khong_cho_ong_sau_khi_con_thoat_bi_bat(monkeypatch, tmp_path):
    """Ca cố ý sai: không chờ ống sau khi con thoát (như bản tệp tạm 8d512dc) thì mất dòng cháu in sau."""
    monkeypatch.setattr(kc, "_cho_luong", lambda luong, han: any(t.is_alive() for t in luong))
    rc, out, _ = _chay_con_thoat_som(tmp_path, ngu=1, tran=30)
    assert "chau-in-sau" not in out


# ------------------------------------------------------------------ D10c: nợ Codex PR #17 vòng 3, Duet vòng 2
# (1) ghi chú của chay vào lý do C6 cả khi pytest bị cắt giữa dòng, và cả ghi chú gốc chưa thoát, ống còn mở;
# (2) Job Object quản lý cả cây từ lúc khởi chạy + quét lại có giới hạn bắt tiến trình sinh trong lúc diệt;
# (3) giữ tay nắm trước khi diệt, PID không còn trong cây thì không diệt; (4) chờ ống có hạn ngắn sau khi lệnh thoát.

# Ca chỉ Windows (Job Object, Toolhelp32, tay nắm): khai báo trong khối `if os.name == "nt"` — nơi khác giet_cay dùng
# killpg (ca ở trên); không dùng skipif (C11) và không «return» sớm (đạt giả ngoài Windows, Codex PR #19).

GHI_CHU_GIA = "[kiem_cong] dọn cây tiến trình chưa hết (giả)"


def _loc_cu(exc) -> list[str]:
    """Bộ lọc ghi chú của chay_pytest trước D10c (a8504d8), giữ để làm ca cố ý sai."""
    return [d.strip() for d in str(exc.output or "").splitlines() if d.startswith("[kiem_cong] dọn cây")]


def test_ghi_chu_giua_dong_van_vao_bao_cao_c6(monkeypatch, tmp_path):
    """Chạy `chay` thật: lệnh in «...» không xuống dòng rồi treo; quá giờ có ghi chú dọn cây → ghi chú đứng đầu dòng
    riêng trong phần ra, gắn riêng ở exc.ghi_chu_kiem_cong, và vào lý do C6."""
    that_chay, that_giet = kc.chay, kc.giet_cay
    monkeypatch.setattr(kc, "giet_cay", lambda p: (that_giet(p) or "") + GHI_CHU_GIA + "\n")
    bat: dict = {}

    def chay_cham(cmd, timeout=1800, env=None, cwd=None):
        try:
            return that_chay([sys.executable, "-c", "import sys, time; sys.stdout.write('...'); sys.stdout.flush(); "
                                                    "time.sleep(30)"], timeout=2)
        except subprocess.TimeoutExpired as exc:
            bat["exc"] = exc
            raise

    monkeypatch.setattr(kc, "chay", chay_cham)
    r = kc.chay_pytest(1, tmp_path)
    assert "...\n" + GHI_CHU_GIA in bat["exc"].output
    assert GHI_CHU_GIA in bat["exc"].ghi_chu_kiem_cong
    assert GHI_CHU_GIA in r["qua_gio"]
    tc = kc.danh_gia_c6(r, [], ["test_td.py"], nhanh=True)
    assert tc["ket_qua"] == kc.KHONG_DAT and GHI_CHU_GIA in tc["bang_chung"]["ly_do"]


def test_ghi_chu_dinh_sau_dau_cham_khong_co_truong_rieng_van_tim_duoc():
    exc = subprocess.TimeoutExpired(["pytest"], 1, output="..." + GHI_CHU_GIA + "\n")
    assert kc.ghi_chu_qua_gio(exc) == [GHI_CHU_GIA]


def test_dot_bien_loc_cu_bo_mat_ghi_chu_giua_dong():
    """Ca cố ý sai: bộ lọc cũ (đầu dòng, chỉ «dọn cây») mất ghi chú dính sau «...» — ca trên phải bắt được."""
    exc = subprocess.TimeoutExpired(["pytest"], 1, output="..." + GHI_CHU_GIA + "\n")
    assert _loc_cu(exc) == []


def test_ghi_chu_goc_chua_thoat_va_ong_con_mo_vao_bao_cao_c6(monkeypatch, tmp_path):
    goc = "[kiem_cong] tiến trình gốc chưa thoát sau khi diệt"
    ong = "[kiem_cong] ống ra vẫn mở 30 giây sau khi diệt cây; bỏ phần ra sau đó"

    def gia(cmd, timeout=1800, env=None, cwd=None):
        exc = subprocess.TimeoutExpired(cmd, timeout, output="..\n" + goc + "\n" + ong + "\n")
        exc.ghi_chu_kiem_cong = goc + "\n" + ong + "\n"
        raise exc

    monkeypatch.setattr(kc, "chay", gia)
    r = kc.chay_pytest(1, tmp_path)
    ly_do = kc.danh_gia_c6(r, [], ["test_td.py"], nhanh=True)["bang_chung"]["ly_do"]
    assert goc in ly_do and ong in ly_do
    assert _loc_cu(subprocess.TimeoutExpired(["x"], 1, output=goc + "\n" + ong + "\n")) == []  # bản cũ bỏ cả hai


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_khong_co_job_va_taskkill_loi_thi_tay_nam_van_diet_ca_cay(monkeypatch, tmp_path):
        monkeypatch.setattr(kc, "_tao_job", lambda p: (None, "giả không có Job Object"))
        monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_tu_choi)
        monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
        kq = _thu_qua_gio(kc.chay, tmp_path)
        assert "qua_gio" in kq and not kq["chau_con_song"]
        assert "còn sống PID" not in kq["qua_gio"].output
        assert "không có Job Object" in kq["qua_gio"].output  # không job: luôn báo chưa xác minh hết cây


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_chi_con_job_cung_diet_ca_cay(monkeypatch, tmp_path):
        """taskkill lỗi, bỏ diệt theo tay nắm: Job Object gán lúc khởi chạy vẫn diệt cháu."""
        monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_tu_choi)
        monkeypatch.setattr(kc, "_diet", lambda h: None)
        monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
        kq = _thu_qua_gio(kc.chay, tmp_path)
        assert "qua_gio" in kq and not kq["chau_con_song"]
        assert "dọn cây tiến trình chưa hết" not in kq["qua_gio"].output


class _JobThu:
    """Job Object riêng của kiểm thử: gán gốc vào trước (job lồng nhau, Windows 8+) để đếm và dọn mọi tiến trình thử
    bằng job — không kiểm, không diệt theo số PID (Codex PR #19 vòng 1: PID có thể đã bị cấp lại)."""

    def __init__(self):
        self.k = kc._k32()
        self.h = self.k.CreateJobObjectW(None, None)
        assert self.h

    def gan(self, p) -> None:
        assert self.k.AssignProcessToJobObject(self.h, int(p._handle))

    def con_chay(self) -> int:
        return kc._job_con_chay(self.h, 3.0)

    def don(self) -> None:
        try:
            kc._diet_job(self.h)
        finally:
            kc._dong_tay_nam(self.h)


def _gia_lap_job(monkeypatch, jt: _JobThu, co_job: bool) -> None:
    that = kc._tao_job

    def tao(p):
        jt.gan(p)
        return that(p) if co_job else (None, "giả không có Job Object")

    monkeypatch.setattr(kc, "_tao_job", tao)


def _taskkill_cham(co: Path):
    """taskkill giả: đặt cờ, chờ 2 giây (gốc còn sống, sinh thêm tiến trình), rồi trả mã 1."""
    def tk(pid):
        co.write_text("1")
        time.sleep(2)
        return 1
    return tk


GOC_SINH_MAI = """
import os, subprocess, sys, time
while True:
    g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(sys.argv[1], "a") as f:
        f.write("trong\\n" if os.path.exists(sys.argv[2]) else "truoc\\n")
    time.sleep(0.3)
"""


def _thu_goc_sinh_mai(monkeypatch, tmp_path, co_job: bool) -> tuple[subprocess.TimeoutExpired, list[str], int]:
    """Gốc sinh tiến trình mới mỗi 0,3 giây, kể cả trong lúc taskkill giả đang chờ. Trả (lỗi quá giờ, các dòng gốc
    ghi, số tiến trình thử còn chạy)."""
    co = tmp_path / "taskkill.co"
    monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_cham(co))
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    jt = _JobThu()
    _gia_lap_job(monkeypatch, jt, co_job)
    goc = tmp_path / "goc.py"
    goc.write_text(GOC_SINH_MAI, encoding="utf-8")
    ds = tmp_path / "con.txt"
    try:
        with pytest.raises(subprocess.TimeoutExpired) as ei:
            kc.chay([sys.executable, str(goc), str(ds), str(co)], timeout=2)
        return ei.value, ds.read_text().split() if ds.exists() else [], jt.con_chay()
    finally:
        jt.don()


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    @pytest.mark.parametrize("co_job", [True, False], ids=["co_job", "khong_job"])
    def test_tien_trinh_sinh_trong_luc_taskkill_cham_van_bi_diet(monkeypatch, tmp_path, co_job):
        """Codex PR #17 vòng 3: gốc mở thêm cháu trong lúc taskkill đang chờ rồi lỗi — không cháu nào được sống sót."""
        exc, dong, con = _thu_goc_sinh_mai(monkeypatch, tmp_path, co_job)
        assert "truoc" in dong, dong  # có tiến trình thật
        if not co_job:  # có job thì cả cây chết trước taskkill; không job thì gốc còn sinh trong lúc taskkill chờ
            assert "trong" in dong, dong
        assert con == 0, f"còn {con} tiến trình thử chạy"
        assert "còn sống PID" not in exc.output
        assert ("dọn cây tiến trình chưa hết" in exc.output) == (not co_job)  # không job: luôn báo chưa xác minh


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_dot_bien_khong_job_khong_quet_lai_thi_chau_sinh_muon_song(monkeypatch, tmp_path):
        """Ca cố ý sai: không Job Object, không quét lại (bản a8504d8) thì cháu sinh trong lúc taskkill chờ còn sống."""
        monkeypatch.setattr(kc, "SO_LUOT_QUET_LAI", 0)
        _, dong, con = _thu_goc_sinh_mai(monkeypatch, tmp_path, co_job=False)
        assert "trong" in dong and con > 0


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_quet_lai_het_luot_van_co_tien_trinh_moi_thi_bao_chua_xac_minh(monkeypatch, tmp_path):
        monkeypatch.setattr(kc, "SO_LUOT_QUET_LAI", 1)
        exc, dong, _ = _thu_goc_sinh_mai(monkeypatch, tmp_path, co_job=False)
        assert "trong" in dong
        assert "vẫn có tiến trình mới sinh" in exc.output
        assert any("vẫn có tiến trình mới sinh" in d for d in kc.ghi_chu_qua_gio(exc))


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_dot_bien_bo_canh_bao_het_luot_bi_bat(monkeypatch, tmp_path):
        """Ca cố ý sai: bỏ cảnh báo hết lượt quét thì ca trên trượt."""
        monkeypatch.setattr(kc, "SO_LUOT_QUET_LAI", 1)
        monkeypatch.setattr(kc, "_canh_bao_het_luot", lambda: "")
        exc, dong, _ = _thu_goc_sinh_mai(monkeypatch, tmp_path, co_job=False)
        assert "trong" in dong and "vẫn có tiến trình mới sinh" not in exc.output


GOC_CON_CHAU = """
import os, subprocess, sys, time
while sys.argv[3] == "cho" and not os.path.exists(sys.argv[2]):
    time.sleep(0.05)
# ngay, hoặc (cho) trong lúc taskkill chờ: mở A, A mở B (đầu ra bỏ đi) rồi A thoát ngay — B mồ côi, PID cha là A đã chết
a = subprocess.Popen([sys.executable, "-c",
    "import subprocess, sys; b = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(40)'], "
    "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); open(sys.argv[1], 'w').write(str(b.pid))", sys.argv[1]],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
a.wait()
time.sleep(40)
"""


def _thu_con_chau_mo_coi(monkeypatch, tmp_path, co_job: bool, cho: bool = False
                         ) -> tuple[subprocess.TimeoutExpired, bool, int]:
    co = tmp_path / "taskkill.co"
    monkeypatch.setattr(kc, "_chay_taskkill", _taskkill_cham(co))
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
    jt = _JobThu()
    _gia_lap_job(monkeypatch, jt, co_job)
    goc = tmp_path / "goc2.py"
    goc.write_text(GOC_CON_CHAU, encoding="utf-8")
    b = tmp_path / "b.pid"
    try:
        with pytest.raises(subprocess.TimeoutExpired) as ei:
            kc.chay([sys.executable, str(goc), str(b), str(co), "cho" if cho else "ngay"], timeout=2)
        return ei.value, b.exists(), jt.con_chay()
    finally:
        jt.don()


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_chau_mo_coi_sinh_trong_luc_taskkill_bi_job_diet(monkeypatch, tmp_path):
        """Codex PR #19 vòng 1: gốc → A → B, A thoát (B mồ côi, ảnh chụp không lần ra); Job Object vẫn diệt B."""
        exc, co_b, con = _thu_con_chau_mo_coi(monkeypatch, tmp_path, co_job=True)
        assert co_b and con == 0
        assert "dọn cây tiến trình chưa hết" not in exc.output


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    @pytest.mark.parametrize("cho", [False, True], ids=["ngay", "trong_luc_taskkill"])
    def test_chau_mo_coi_khong_job_thi_bao_chua_xac_minh(monkeypatch, tmp_path, cho):
        """Không Job Object: B mồ côi không lần ra được — phải có ghi chú «dọn cây chưa hết», không trả chuỗi rỗng."""
        exc, co_b, con = _thu_con_chau_mo_coi(monkeypatch, tmp_path, co_job=False, cho=cho)
        assert co_b and con > 0  # đúng tình huống: B sống sót đường ảnh chụp
        assert "dọn cây tiến trình chưa hết" in exc.output and "không có Job Object" in exc.output


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_dot_bien_bo_canh_bao_khong_job_thi_mat_ghi_chu(monkeypatch, tmp_path):
        """Ca cố ý sai: bỏ cảnh báo thiếu Job Object thì B còn sống mà không có ghi chú — ca trên trượt."""
        monkeypatch.setattr(kc, "_canh_bao_khong_job", lambda p: "")
        exc, co_b, con = _thu_con_chau_mo_coi(monkeypatch, tmp_path, co_job=False, cho=True)
        assert co_b and con > 0 and "dọn cây tiến trình chưa hết" not in exc.output


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_chup_xac_minh_loi_thi_dong_het_tay_nam(monkeypatch, tmp_path):
        """Codex PR #19 vòng 1 (NHẸ): lần chụp xác minh ném lỗi thì các tay nắm vừa mở vẫn được đóng."""
        la = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"])
        mo, dong = [], []
        that_mo, that_dong = kc._mo_tien_trinh, kc._dong_tay_nam
        lan = {"n": 0}

        def chup(goc, them=()):
            lan["n"] += 1
            if lan["n"] == 1:
                return [la.pid]
            raise OSError(5, "giả lỗi chụp xác minh")

        def mo_dem(pid):
            h, tc = that_mo(pid)
            if h:
                mo.append(h)
            return h, tc

        monkeypatch.setattr(kc, "_hau_due_windows", chup)
        monkeypatch.setattr(kc, "_mo_tien_trinh", mo_dem)
        monkeypatch.setattr(kc, "_dong_tay_nam", lambda h: (dong.append(h), that_dong(h)))
        monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
        try:
            with pytest.raises(subprocess.TimeoutExpired) as ei:
                kc.chay([sys.executable, "-c", "import time; time.sleep(30)"], timeout=2)
            assert mo and all(h in dong for h in mo), (mo, dong)
            assert "không liệt kê được cây" in ei.value.output
            assert la.poll() is None  # chưa xác minh được thì không diệt
        finally:
            la.kill()
            la.wait()


def _thu_pid_ngoai_cay(monkeypatch, tmp_path, luon_trong_cay: bool) -> bool:
    """Ảnh chụp đầu (giả) nêu một tiến trình NGOÀI cây — như PID vừa thoát và bị cấp lại. Trả tiến trình đó còn sống."""
    la = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"])
    try:
        lan = {"n": 0}

        def chup(goc, them=()):
            lan["n"] += 1
            return [la.pid] if (lan["n"] == 1 or luon_trong_cay) else []

        monkeypatch.setattr(kc, "_hau_due_windows", chup)
        monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_DIET_GIAY", 2)
        with pytest.raises(subprocess.TimeoutExpired):
            kc.chay([sys.executable, "-c", "import time; time.sleep(30)"], timeout=2)
        return la.poll() is None
    finally:
        la.kill()
        la.wait()


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_pid_khong_con_trong_cay_khi_da_giu_tay_nam_thi_khong_diet(monkeypatch, tmp_path):
        """Duet vòng 2, Codex vòng 3 (NHẸ): giữ tay nắm rồi chụp lại cây; PID không còn trong cây thì không diệt nhầm."""
        assert _thu_pid_ngoai_cay(monkeypatch, tmp_path, luon_trong_cay=False)


if os.name == "nt":  # chỉ Windows, xem chú thích đầu mục D10c
    def test_dot_bien_bo_chup_lai_thi_diet_nham(monkeypatch, tmp_path):
        """Ca cố ý sai: bỏ bước chụp lại (PID luôn coi là trong cây) thì tiến trình ngoài cây bị diệt."""
        assert not _thu_pid_ngoai_cay(monkeypatch, tmp_path, luon_trong_cay=True)


def test_chau_giu_ong_sau_khi_con_thoat_chi_cho_han_ngan(monkeypatch, tmp_path):
    """Duet PR #17 vòng 2 (NHẸ): lệnh đã thoát mà cháu giữ ống thì chỉ chờ CHO_ONG_SAU_KHI_THOAT_GIAY, không chờ tới trần."""
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_THOAT_GIAY", 2)
    rc, out, giay = _chay_con_thoat_som(tmp_path, ngu=CHAU_NGU_GIAY, tran=12)
    assert rc == 0 and "con-xong" in out and "vẫn mở 2 giây sau đó" in out
    assert giay < 9


def test_dot_bien_cho_ong_toi_het_tran_bi_bat(monkeypatch, tmp_path):
    """Ca cố ý sai: bỏ hạn ngắn (chờ tới hết trần như a8504d8) thì mất ít nhất trọn trần — ca trên trượt."""
    monkeypatch.setattr(kc, "CHO_ONG_SAU_KHI_THOAT_GIAY", 10 ** 6)
    _, out, giay = _chay_con_thoat_som(tmp_path, ngu=CHAU_NGU_GIAY, tran=12)
    assert giay >= 9 and "tới hết trần" in out
