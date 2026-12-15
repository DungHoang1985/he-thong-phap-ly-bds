"""tests/test_luoc_do_gd3.py — lược đồ GĐ3: đặc tả ↔ mã (T1), khuôn Mẫu 1–7, ma trận 12 nguyên tắc (T6). G3A 14/12/2026.

T1: Phụ lục A của `dac-ta/gd3/dac-ta-g3a.md` là bảng chữ cho người đọc; máy tách bảng và so HAI CHIỀU với hằng số của
`scripts/luoc_do_gd3.py` (thêm, bớt, đổi thứ tự một giá trị ở một bên đều hỏng). T6: cả 12 nguyên tắc phải có vế máy
chạy thật (`trang_thai_ve_may: co`), mọi kiểm thử nêu trong ma trận có thật, mỗi dòng có ca cố ý sai, mã kiểm có trong mã.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import luoc_do_gd3 as ld

ROOT = Path(__file__).resolve().parent.parent
DAC_TA = ROOT / "dac-ta/gd3/dac-ta-g3a.md"
MA_TRAN = ROOT / "du-lieu-gd3/cong-khai/ma-tran-12-nguyen-tac.yaml"
THU_MUC_MAU = ROOT / "du-lieu-gd3/cong-khai/mau"


# ------------------------------------------------------------------ T1 đặc tả ↔ mã

def tach_phu_luc(chu: str) -> tuple[dict[str, list[str]], dict[int, tuple[list[str], list[str]]]]:
    """(hằng số → danh sách giá trị chữ, mẫu → (phần đầu riêng, cột bảng)) từ Phụ lục A."""
    phan = chu.split("## Phụ lục A", 1)
    if len(phan) != 2:
        raise AssertionError("đặc tả thiếu Phụ lục A")
    hang: dict[str, list[str]] = {}
    mau: dict[int, tuple[list[str], list[str]]] = {}
    for dong in phan[1].splitlines():
        m = re.fullmatch(r"\|\s*`([A-Z0-9_]+)`\s*\|\s*(.*?)\s*\|", dong.strip())
        if m:
            if m.group(1) in hang:
                raise AssertionError(f"hằng số lặp trong đặc tả: {m.group(1)}")
            hang[m.group(1)] = [x.strip() for x in m.group(2).split(" · ")]
            continue
        m = re.fullmatch(r"\|\s*(\d)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|", dong.strip())
        if m:
            tach = lambda s: [] if s == "—" else [x.strip() for x in s.split(" · ")]
            mau[int(m.group(1))] = (tach(m.group(2)), tach(m.group(3)))
    return hang, mau


def _ten_hang(v) -> str | None:
    """Tên hằng số của luoc_do_gd3 có đúng đối tượng `v` (để bảng lồng ghi tên thay vì chép lại giá trị)."""
    return next((t for t in dir(ld) if t.isupper() and getattr(ld, t) is v), None)


def _o(v) -> str:
    if isinstance(v, dict):
        return "; ".join(f"{k}:{_o(x)}" for k, x in v.items())
    if isinstance(v, tuple):
        return _ten_hang(v) or "/".join(str(x) for x in v)
    return str(v)


def chu_cua(v) -> list[str]:
    """Cách viết một hằng số thành ô chữ của Phụ lục A (dùng chung khi sinh và khi đối chiếu)."""
    if isinstance(v, dict):
        return [f"{k}={_o(x)}" for k, x in v.items()]
    return [str(x) for x in v]


def doi_chieu(chu: str) -> list[str]:
    """Các chỗ lệch giữa đặc tả và mã (rỗng = khớp hai chiều)."""
    hang, mau = tach_phu_luc(chu)
    lech = []
    for ten, gia_tri in hang.items():
        if not hasattr(ld, ten):
            lech.append(f"đặc tả có {ten}, mã không có")
        elif chu_cua(getattr(ld, ten)) != gia_tri:
            lech.append(f"{ten}: đặc tả {gia_tri} ≠ mã {chu_cua(getattr(ld, ten))}")
    for ten in dir(ld):
        if ten.isupper() and isinstance(getattr(ld, ten), (tuple, dict)) and ten not in hang \
                and ten != "TRUONG_MAU":   # TRUONG_MAU có bảng riêng (bảng Mẫu) ngay dưới
            lech.append(f"mã có {ten}, đặc tả không có")
    if set(mau) != set(ld.TRUONG_MAU):
        lech.append(f"mẫu trong đặc tả {sorted(mau)} ≠ mã {sorted(ld.TRUONG_MAU)}")
    for n, (dau, dong) in mau.items():
        t = ld.TRUONG_MAU.get(n, {"dau": (), "dong": ()})
        if dau != list(t["dau"]) or dong != list(t["dong"]):
            lech.append(f"Mẫu {n} lệch")
    return lech


def test_dac_ta_khop_ma_hai_chieu():
    lech = doi_chieu(DAC_TA.read_text(encoding="utf-8"))
    assert lech == [], lech


@pytest.mark.parametrize("sua", [
    lambda s: s.replace("Cao · Trung bình · Thấp |", "Cao · Trung bình · Thấp · Rất thấp |", 1),   # đặc tả thêm
    lambda s: s.replace("| `HANH_DONG` | CHUYỂN CẤP · TẠM DỪNG ·", "| `HANH_DONG` | TẠM DỪNG · CHUYỂN CẤP ·"),  # đổi thứ tự
    lambda s: re.sub(r"\| `LOAI_PHIEU` \|[^\n]*\n", "", s),                                     # đặc tả thiếu hằng số
    lambda s: s.replace("| 5 | pham_vi | ma · rui_ro", "| 5 | pham_vi | ma · nguy_co"),           # cột Mẫu 5 lệch
])
def test_dot_bien_dac_ta_lech_ma_bi_bat(sua):
    chu = DAC_TA.read_text(encoding="utf-8")
    moi = sua(chu)
    assert moi != chu, "đột biến không đổi được đặc tả — sửa ca kiểm"
    assert doi_chieu(moi), "đặc tả lệch mã mà máy không bắt"


def test_khuon_mau_sinh_tu_hang_so():
    tep = sorted(THU_MUC_MAU.glob("mau-*.yaml"))
    assert [t.name for t in tep] == [f"mau-{n}.yaml" for n in range(1, 8)]
    for t in tep:
        d = yaml.safe_load(t.read_text(encoding="utf-8"))
        n = d["mau"]
        assert d["dau_chung"] == list(ld.DAU_CHUNG) and d["dau"] == list(ld.TRUONG_MAU[n]["dau"])
        assert d["dong"] == list(ld.TRUONG_MAU[n]["dong"]) and d["quyet_dinh"] == list(ld.TRUONG_QUYET_DINH)
        assert d["thang"] == {k: list(v) for k, v in ld.THANG_COT_MAU.get(n, {}).items()}
        assert d["khong_trong"] == list(ld.COT_KHONG_TRONG.get(n, ()))
    m1 = yaml.safe_load((THU_MUC_MAU / "mau-1.yaml").read_text(encoding="utf-8"))
    assert m1["nhom_phieu_cu"] == list(ld.TRUONG_MAU_1_CU)


def test_mau_1_ghi_du_nhom_cua_phieu_cu():
    """Kiểm toán 20 câu 3.3: khuôn Mẫu 1 phải ghi các nhóm kiem_phieu.py đòi (cau_hoi, du_kien, …)."""
    import kiem_phieu
    assert set(ld.TRUONG_MAU_1_CU) <= set(kiem_phieu.TRUONG_PHIEU)
    con = set(kiem_phieu.TRUONG_PHIEU) - set(ld.TRUONG_MAU_1_CU) - set(ld.DAU_CHUNG)
    assert con == set(), f"nhóm phiếu cũ chưa có ở khuôn Mẫu 1 hoặc phần đầu chung: {con}"


def test_loai_tai_lieu_dung_bac_so_tay_3_3():
    assert list(ld.LOAI_TAI_LIEU.values()) == [1, 2, 3, 4, 5, 6, 7]
    assert len(ld.NHOM_TRANG_THAI) == 13, "Sổ tay 5.4: 13 nhóm hiện trạng"


# ------------------------------------------------------------------ T6 ma trận 12 nguyên tắc

def than_kiem_thu(ref: str) -> str | None:
    """Thân hàm kiểm thử `tệp::tên` (None nếu không có)."""
    tep, _, ham = ref.partition("::")
    p = ROOT / tep
    if not p.is_file():
        return None
    chu = p.read_text(encoding="utf-8")
    m = re.search(rf"^def {re.escape(ham)}\(.*?(?=^(?:def |@|class )|\Z)", chu, re.M | re.S)
    return m.group(0) if m else None


def kiem_ma_tran(d: dict) -> list[str]:
    loi = []
    dong = d.get("nguyen_tac") or []
    if [x.get("so") for x in dong] != list(range(1, 13)):
        loi.append("ma trận phải đủ 12 nguyên tắc theo thứ tự 1–12")
    ma_nguon = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "scripts").glob("*.py"))
    for x in dong:
        so = x.get("so")
        if x.get("trang_thai_ve_may") != "co":
            loi.append(f"#{so}: G3A khóa — vế máy phải chạy thật (trang_thai_ve_may: co)")
        if not x.get("ve_may") or not x.get("phan_nguoi"):
            loi.append(f"#{so}: thiếu mô tả vế máy hoặc phần người")
        kt = x.get("kiem_thu") or []
        if not kt:
            loi.append(f"#{so}: không nêu kiểm thử")
        than = {ref: than_kiem_thu(ref) for ref in kt}
        for ref, t in than.items():
            if t is None:
                loi.append(f"#{so}: kiểm thử không có thật: {ref}")
        if not any(r.partition("::")[2].startswith("test_dot_bien") for r in kt):
            loi.append(f"#{so}: phải có ít nhất một ca cố ý sai (test_dot_bien_…)")
        mks = x.get("ma_kiem") or []
        for mk in mks:
            if f'"{mk}"' not in ma_nguon:
                loi.append(f"#{so}: mã kiểm {mk} không có trong mã nguồn")
        if not any(t and any(re.search(rf"(?<![A-Za-z0-9]){re.escape(mk)}(?![0-9])", t, re.I) for mk in mks)
                   for r, t in than.items() if r.partition("::")[2].startswith("test_dot_bien")):
            loi.append(f"#{so}: không ca cố ý sai nào khẳng định đúng mã kiểm của dòng {mks}")
    return loi


def test_ma_tran_12_nguyen_tac_deu_co_ve_may_chay_that():
    d = yaml.safe_load(MA_TRAN.read_text(encoding="utf-8"))
    assert kiem_ma_tran(d) == []


@pytest.mark.parametrize("sua", [
    lambda d: d["nguyen_tac"][6].update(trang_thai_ve_may="chua_lam"),          # đẩy #7 sang «chưa làm»
    lambda d: d["nguyen_tac"][8].update(kiem_thu=["tests/test_kiem_phieu_gd3.py::test_khong_co_that"]),
    lambda d: d["nguyen_tac"][10].update(kiem_thu=["tests/test_kiem_phieu_gd3.py::test_phieu_mau_hop_le_va_dau_vet_khong_lech"]),
    lambda d: d["nguyen_tac"].pop(),
    lambda d: d["nguyen_tac"][7].update(ma_kiem=["Q99"]),
    lambda d: d["nguyen_tac"][9].update(kiem_thu=["tests/test_kiem_ho_so.py::test_quet_toan_cay_that_hop_le"]),
    lambda d: d["nguyen_tac"][2].update(ma_kiem=["Q11"]),   # ca cố ý sai của dòng không khẳng định mã này
])
def test_dot_bien_ma_tran_hinh_thuc_bi_bat(sua):
    d = yaml.safe_load(MA_TRAN.read_text(encoding="utf-8"))
    sua(d)
    assert kiem_ma_tran(d)
