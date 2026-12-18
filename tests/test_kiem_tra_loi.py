"""tests/test_kiem_tra_loi.py
Kiểm thử máy kiểm câu trả lời pháp lý theo khuôn cố định (scripts/kiem_tra_loi.py) và công cụ MCP `kiem_tra_loi`
(scripts/may_chu_mcp.py) — PA1, việc 4 ngày 18/12/2026.

Gồm:
  - dùng lại đúng hằng của kiem_phieu.py và tra_cuu.py (không chép);
  - ca đạt (nguyên văn, đã sửa đổi kèm trích từ nút sửa đang hiệu lực, chưa đủ cơ sở không căn cứ, NFD/khoảng trắng,
    dấu | thoát trong ô bảng);
  - ca đột biến cố ý sai cho đủ K1–K6 và nhắc thẻ 30 ngày (K22);
  - dòng lệnh đọc tệp, đọc stdin, --tai-ngay, --chi-tom-tat, mã thoát 0 / 1 / 2;
  - công cụ MCP kiem_tra_loi ngang hàng với dòng lệnh (cả trên kho giả và kho văn bản công khai thật qua ống stdio).
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import unicodedata

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import kiem_cong
import kiem_phieu as kp
import kiem_tra_loi as ktl
import may_chu_mcp as mc
import tim_dieu
import tra_cuu as tc
from tests.test_may_chu_mcp import A, B, C, HOM_NAY, Khach, chinh, ghi_goc_gia, goi, kho_song_gia, loi, nap_gia

SCRIPTS = ROOT / "scripts"


def dung_cau_tra_loi(
    *,
    tai_ngay: str = "08/11/2026",
    cau_hoi: str = "Ai có thẩm quyền cấp giấy chứng nhận khai thác rừng thiêng?",
    ket_luan: str = "Ủy ban hòa giải cấp giấy chứng nhận khai thác theo khoản 1 Điều 2 Luật Rừng thiêng.",
    muc_co_so: str = "Đủ cơ sở",
    do_tin_cay: str = "Cao",
    hang: list[tuple[str, str, str, str, str]] | None = None,
    con_thieu: list[str] | None = None,
    nguoi_quyet_dinh: str = "(để trống — người điền)",
) -> str:
    if hang is None:
        hang = [
            ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "nguyên văn",
             "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»"),
        ]
    if con_thieu is None:
        con_thieu = ["- Không"]
    dong_bang = [
        "| # | Mã nút | Văn bản, Điều, khoản | Hiệu lực tại ngày | Trích nguyên văn |",
        "|---|---|---|---|---|",
    ] + [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in hang]
    phan_nqd = [nguoi_quyet_dinh] if nguoi_quyet_dinh != "" else []
    cac_dong = [
        "### Trả lời pháp lý",
        f"**Tại ngày:** {tai_ngay}",
        f"**Câu hỏi:** {cau_hoi}",
        f"**Kết luận:** {ket_luan}",
        f"**Mức cơ sở:** {muc_co_so}",
        f"**Độ tin cậy:** {do_tin_cay}",
        "",
        "#### Căn cứ",
        *dong_bang,
        "",
        "#### Còn thiếu",
        *con_thieu,
        "",
        "#### Người quyết định",
        *phan_nqd,
    ]
    return "\n".join(cac_dong) + "\n"


@pytest.fixture()
def goc_gia(tmp_path):
    return ghi_goc_gia(tmp_path / "goc")


@pytest.fixture()
def kho_gia(goc_gia):
    return nap_gia(goc_gia)[0]


@pytest.fixture()
def may_gia(goc_gia):
    return mc.MayChu(kho_song_gia(goc_gia), hom_nay=lambda: HOM_NAY)


def kiem_gia(kho_gia, chu: str, hom_nay: date = HOM_NAY, tai_ngay: str | date | None = None) -> dict:
    return ktl.kiem(chu, kho_gia.cay, kho_gia.hang, kho_gia.cac_the, hom_nay, kho_gia.rieng, tai_ngay=tai_ngay)


def ma_loi(r: dict) -> list[str]:
    return sorted({x["ma_kiem"] for x in r["loi"]})


def ma_canh_bao(r: dict) -> list[str]:
    return sorted({x["ma_kiem"] for x in r["canh_bao"]})


# ------------------------------------------------------------------ dùng lại hằng, đăng ký A6

def test_dung_lai_hang_cua_kiem_phieu_va_tra_cuu_va_dang_ky_a6():
    assert ktl.MUC_CO_SO is kp.MUC_CO_SO
    assert ktl.MUC_TIN_CAY is kp.MUC_TIN_CAY
    assert ktl.NUT_LOI is kp.NUT_LOI
    assert ktl.NUT_CANH_BAO is kp.NUT_CANH_BAO
    assert ktl.TINH_TRANG_NUT is tc.TINH_TRANG_NUT
    assert kiem_cong.CONG_CU_MOI["scripts/kiem_tra_loi.py"] == "tests/test_kiem_tra_loi.py"


# ------------------------------------------------------------------ ca đạt

def test_ca_dat_chuan_khuon_nguyen_van(kho_gia):
    r = kiem_gia(kho_gia, dung_cau_tra_loi())
    assert r["hop_le"] is True and r["so_loi"] == 0 and r["so_canh_bao"] == 0
    assert r["tai_ngay"] == "2026-11-08" and r["tai_ngay_trong_khuon"] == "2026-11-08"
    assert r["tom_tat"].startswith("ĐẠT — 0 lỗi")
    assert len(r["can_cu"]) == 1 and r["can_cu"][0]["nut"] == f"{A}::D2::K1"


def test_ca_dat_chua_du_co_so_khong_can_cu_va_nguoi_quyet_dinh_rong(kho_gia):
    chu = dung_cau_tra_loi(
        ket_luan="Chưa đủ cơ sở kết luận do chưa nạp văn bản hướng dẫn chi tiết.",
        muc_co_so="Chưa đủ cơ sở",
        do_tin_cay="Thấp",
        hang=[],
        con_thieu=["- Văn bản hướng dẫn về hồ sơ kỹ thuật chưa nạp vào kho"],
        nguoi_quyet_dinh="",
    )
    r = kiem_gia(kho_gia, chu)
    assert r["hop_le"] is True and r["so_loi"] == 0


def test_ca_dat_nut_da_sua_doi_trich_tu_nut_sua_co_canh_bao_k3(kho_gia):
    chu = dung_cau_tra_loi(
        tai_ngay="01/03/2027",
        ket_luan="Từ 01/01/2027, Bộ cấp giấy chứng nhận khai thác theo nội dung sửa đổi.",
        hang=[
            ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "đã sửa đổi", "«1. Bộ cấp giấy.»"),
        ],
    )
    r = kiem_gia(kho_gia, chu, hom_nay=date(2026, 11, 8))
    assert r["hop_le"] is True and r["so_loi"] == 0
    assert "K3" in ma_canh_bao(r)
    assert any(f"{B}::D1::K1" in c["noi_dung"] for c in r["canh_bao"] if c["ma_kiem"] == "K3")


def test_ca_dat_chuan_hoa_nfd_khoang_trang_va_dau_gach_dung_thoat(tmp_path):
    # Tạo kho giả có dấu | trong nguyên văn để kiểm tách ô bảng với \|
    goc = ghi_goc_gia(tmp_path / "goc-pipe", van_ban={
        A: [{"id": f"{A}::D1", "type": "ARTICLE", "title": "Điều 1. Quy định thử",
             "blocks": [{"kind": "para", "text": "Mức A | Mức B áp dụng cho hồ sơ hợp lệ."}], "children": []}],
        B: [], C: [],
    })
    kho = nap_gia(goc)[0]
    trich_nfd = unicodedata.normalize("NFD", "«Mức A \\|   Mức B\táp dụng»")
    chu = dung_cau_tra_loi(hang=[("1", f"`{A}::D1`", "Điều 1", "nguyên văn", trich_nfd)])
    r = kiem_gia(kho, chu)
    assert r["hop_le"] is True, r["loi"]


# ------------------------------------------------------------------ K1 Cấu trúc (đột biến)

@pytest.mark.parametrize("moc_xoa", [
    "### Trả lời pháp lý",
    "**Tại ngày:**",
    "**Câu hỏi:**",
    "**Kết luận:**",
    "**Mức cơ sở:**",
    "**Độ tin cậy:**",
    "#### Căn cứ",
    "#### Còn thiếu",
    "#### Người quyết định",
])
def test_dot_bien_k1_thieu_muc_bi_bat(kho_gia, moc_xoa):
    cac_dong = dung_cau_tra_loi().splitlines()
    # Xóa dòng mốc (nếu là mục lớn thì xóa luôn nội dung của mục đó để không lọt dòng thừa khác)
    loc = [d for d in cac_dong if not d.strip().startswith(moc_xoa)]
    r = kiem_gia(kho_gia, "\n".join(loc))
    assert not r["hop_le"] and "K1" in ma_loi(r)


def test_dot_bien_k1_sai_thu_tu_va_lap_muc(kho_gia):
    chu_sai_thu_tu = "\n".join([
        "### Trả lời pháp lý",
        "**Tại ngày:** 08/11/2026",
        "**Câu hỏi:** Câu hỏi giả định",
        "**Kết luận:** Kết luận giả định",
        "**Mức cơ sở:** Đủ cơ sở",
        "**Độ tin cậy:** Cao",
        "#### Còn thiếu",
        "- Không",
        "#### Căn cứ",
        "| # | Mã nút | Văn bản, Điều, khoản | Hiệu lực tại ngày | Trích nguyên văn |",
        "|---|---|---|---|---|",
        f"| 1 | `{A}::D2::K1` | Điều 2 khoản 1 | nguyên văn | «Ủy ban hòa giải cấp giấy chứng nhận khai thác.» |",
        "#### Người quyết định",
        "(để trống — người điền)",
    ])
    r = kiem_gia(kho_gia, chu_sai_thu_tu)
    assert not r["hop_le"] and any(x["ma_kiem"] == "K1" and "thứ tự" in x["noi_dung"] for x in r["loi"])

    chu_lap = dung_cau_tra_loi() + "\n#### Còn thiếu\n- Không\n"
    r2 = kiem_gia(kho_gia, chu_lap)
    assert not r2["hop_le"] and any(x["ma_kiem"] == "K1" and "bị lặp" in x["noi_dung"] for x in r2["loi"])


@pytest.mark.parametrize("ngay_sai", ["2026-11-08", "31/02/2026", "8/11/2026", "hôm nay", ""])
def test_dot_bien_k1_tai_ngay_khong_hop_le(kho_gia, ngay_sai):
    r = kiem_gia(kho_gia, dung_cau_tra_loi(tai_ngay=ngay_sai))
    assert not r["hop_le"] and any(x["ma_kiem"] == "K1" and x["vi_tri"] == "tai_ngay" for x in r["loi"])


@pytest.mark.parametrize("tham_so", [
    {"muc_co_so": "Chắc chắn"},
    {"do_tin_cay": "Rất cao"},
    {"con_thieu": []},
    {"hang": [("1", f"`{A}::D2::K1`", "Điều 2 khoản 1", "còn hiệu lực",
               "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»")]},
])
def test_dot_bien_k1_thang_gia_tri_va_muc_rong(kho_gia, tham_so):
    r = kiem_gia(kho_gia, dung_cau_tra_loi(**tham_so))
    assert not r["hop_le"] and "K1" in ma_loi(r)


def test_dot_bien_k1_khong_phai_khuon_nem_loi_khuon(kho_gia):
    for chu in ("", "   \n  ", "Đây là câu trả lời tự do không theo khuôn cố định."):
        with pytest.raises(ktl.LoiKhuon):
            kiem_gia(kho_gia, chu)


def test_dot_bien_k1_bang_can_cu_sai_khung(kho_gia):
    goc = dung_cau_tra_loi()
    # Đổi tên cột bảng
    sai_cot = goc.replace("| Hiệu lực tại ngày |", "| Tình trạng |")
    assert "K1" in ma_loi(kiem_gia(kho_gia, sai_cot))
    # Xóa dòng phân cách bảng
    thieu_pc = goc.replace("|---|---|---|---|---|\n", "")
    assert "K1" in ma_loi(kiem_gia(kho_gia, thieu_pc))
    # Dòng thiếu cột
    thieu_cot = goc.replace(
        f"| 1 | `{A}::D2::K1` | Luật Rừng thiêng, Điều 2 khoản 1 | nguyên văn | «Ủy ban hòa giải cấp giấy chứng nhận khai thác.» |",
        f"| 1 | `{A}::D2::K1` | nguyên văn |",
    )
    assert "K1" in ma_loi(kiem_gia(kho_gia, thieu_cot))


# ------------------------------------------------------------------ K2 Truy nguyên (đột biến)

@pytest.mark.parametrize("ma_sai", [f"{A}::D99", "L9-2020-QH14::D1", "Điều 2 Luật Rừng thiêng", "sai::D1", ""])
def test_dot_bien_k2_ma_nut_bia_hoac_sai_dang(kho_gia, ma_sai):
    chu = dung_cau_tra_loi(hang=[
        ("1", f"`{ma_sai}`" if ma_sai else "", "Điều 99", "nguyên văn", "«nội dung bịa»"),
    ])
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"] and "K2" in ma_loi(r)


# ------------------------------------------------------------------ K3 Hiệu lực (đột biến)

def test_dot_bien_k3_ghi_nguyen_van_cho_nut_da_sua_doi(kho_gia):
    # Tại 01/03/2027, A::D2::K1 đã bị B::D1::K1 sửa đổi (hiệu lực 01/01/2027)
    chu = dung_cau_tra_loi(
        tai_ngay="01/03/2027",
        hang=[
            ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "nguyên văn",
             "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»"),
        ],
    )
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"]
    loi_k3 = [x for x in r["loi"] if x["ma_kiem"] == "K3"]
    assert loi_k3 and "đã sửa đổi" in loi_k3[0]["noi_dung"]


def test_dot_bien_k3_nut_loi_ma_du_co_so_chi_dua_tren_can_cu_do(kho_gia):
    # Tại 01/01/2024, Luật Rừng thiêng chưa hiệu lực (hiệu lực từ 01/08/2024) → thuộc NUT_LOI
    chu_du = dung_cau_tra_loi(
        tai_ngay="01/01/2024",
        muc_co_so="Đủ cơ sở",
        hang=[
            ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "văn bản chưa hiệu lực",
             "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»"),
        ],
    )
    r_du = kiem_gia(kho_gia, chu_du)
    assert not r_du["hop_le"] and "K3" in ma_loi(r_du)

    # Cùng nút NUT_LOI và nhãn đúng, nhưng kết luận «Chưa đủ cơ sở» kèm Còn thiếu → chỉ cảnh báo, hợp lệ
    chu_chua = dung_cau_tra_loi(
        tai_ngay="01/01/2024",
        muc_co_so="Chưa đủ cơ sở",
        do_tin_cay="Thấp",
        hang=[
            ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "văn bản chưa hiệu lực",
             "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»"),
        ],
        con_thieu=["- Quy định đang hiệu lực trước 01/08/2024 chưa nạp vào kho"],
    )
    r_chua = kiem_gia(kho_gia, chu_chua)
    assert r_chua["hop_le"] is True and "K3" in ma_canh_bao(r_chua)


def test_dot_bien_k3_nut_bai_bo_chi_doi_chieu_cung_nut_hieu_luc(kho_gia):
    hang_co_bai_bo = list(kho_gia.hang) + [{
        "bang": "2-2025-QH15", "nut": f"{A}::D1::K2", "hanh_dong": "bãi bỏ",
        "nut_moi": "", "ngay_hieu_luc": date(2026, 1, 1), "ghi_chu": "",
    }]
    # Chỉ dựa trên nút đã bãi bỏ mà ghi Đủ cơ sở → K3 lỗi
    chu_chi_bai_bo = dung_cau_tra_loi(hang=[
        ("1", f"`{A}::D1::K2`", "Điều 1 khoản 2", "đã bãi bỏ", "«Giấy chứng nhận khai thác cấp theo Điều 2»"),
    ])
    r1 = ktl.kiem(chu_chi_bai_bo, kho_gia.cay, hang_co_bai_bo, kho_gia.cac_the, HOM_NAY)
    assert not r1["hop_le"] and "K3" in ma_loi(r1)

    # Có kèm nút đang hiệu lực (nguyên văn) → nút bãi bỏ chỉ cảnh báo
    chu_kem_hieu_luc = dung_cau_tra_loi(hang=[
        ("1", f"`{A}::D2::K1`", "Điều 2 khoản 1", "nguyên văn", "«Ủy ban hòa giải cấp giấy chứng nhận khai thác.»"),
        ("2", f"`{A}::D1::K2`", "Điều 1 khoản 2", "đã bãi bỏ", "«Giấy chứng nhận khai thác cấp theo Điều 2»"),
    ])
    r2 = ktl.kiem(chu_kem_hieu_luc, kho_gia.cay, hang_co_bai_bo, kho_gia.cac_the, HOM_NAY)
    assert r2["hop_le"] is True and "K3" in ma_canh_bao(r2)


def test_dot_bien_k3_ghi_de_tai_ngay_lam_doi_tinh_trang(kho_gia):
    chu = dung_cau_tra_loi(tai_ngay="31/12/2026")
    assert kiem_gia(kho_gia, chu)["hop_le"] is True
    # Ghi đè --tai-ngay sang 2027-01-01 → nút đã sửa đổi nhưng bảng vẫn ghi nguyên văn → K3 lỗi
    r = kiem_gia(kho_gia, chu, tai_ngay="2027-01-01")
    assert not r["hop_le"] and "K3" in ma_loi(r) and r["tai_ngay"] == "2027-01-01"


# ------------------------------------------------------------------ K4 Trích dẫn (đột biến)

def test_dot_bien_k4_trich_sai_mot_chu_bi_bat(kho_gia):
    chu = dung_cau_tra_loi(hang=[
        ("1", f"`{A}::D2::K1`", "Luật Rừng thiêng, Điều 2 khoản 1", "nguyên văn",
         "«Ủy ban hòa giải cấp giấy chứng nhận khai thac.»"),  # sai một dấu: «thac» thay «thác»
    ])
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"] and "K4" in ma_loi(r)


def test_dot_bien_k4_trich_rong_hoac_trich_noi_dung_chua_hieu_luc(kho_gia):
    chu_rong = dung_cau_tra_loi(hang=[
        ("1", f"`{A}::D2::K1`", "Điều 2 khoản 1", "nguyên văn", "«   »"),
    ])
    assert "K4" in ma_loi(kiem_gia(kho_gia, chu_rong))

    # Trích chữ của B::D1::K1 (chỉ có hiệu lực từ 01/01/2027) tại ngày 31/12/2026 → K4 lỗi
    chu_tuong_lai = dung_cau_tra_loi(
        tai_ngay="31/12/2026",
        hang=[("1", f"`{A}::D2::K1`", "Điều 2 khoản 1", "nguyên văn", "«1. Bộ cấp giấy.»")],
    )
    assert "K4" in ma_loi(kiem_gia(kho_gia, chu_tuong_lai))


# ------------------------------------------------------------------ K5 Không lấp khoảng trống (đột biến)

def test_dot_bien_k5_du_co_so_khong_can_cu(kho_gia):
    chu = dung_cau_tra_loi(muc_co_so="Đủ cơ sở", hang=[])
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"] and "K5" in ma_loi(r)


@pytest.mark.parametrize("con_thieu", [["- Không"], ["Không"], ["- «Không»"], ["- Không."]])
def test_dot_bien_k5_chua_du_co_so_ma_con_thieu_la_khong(kho_gia, con_thieu):
    chu = dung_cau_tra_loi(muc_co_so="Chưa đủ cơ sở", do_tin_cay="Thấp", con_thieu=con_thieu)
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"] and "K5" in ma_loi(r)


def test_dot_bien_k5_co_tranh_luan_khong_can_cu(kho_gia):
    chu = dung_cau_tra_loi(muc_co_so="Có tranh luận", do_tin_cay="Trung bình", hang=[],
                           con_thieu=["- Hai cách hiểu khác nhau"])
    r = kiem_gia(kho_gia, chu)
    assert not r["hop_le"] and "K5" in ma_loi(r)


# ------------------------------------------------------------------ K6 Người quyết định & K22 thẻ quá 30 ngày

@pytest.mark.parametrize("nqd", [
    "Trưởng phòng pháp chế",
    "(để trống — người điền)\nĐã duyệt",
    "Claude AI",
])
def test_dot_bien_k6_dien_nguoi_quyet_dinh_bi_bat(kho_gia, nqd):
    r = kiem_gia(kho_gia, dung_cau_tra_loi(nguoi_quyet_dinh=nqd))
    assert not r["hop_le"] and "K6" in ma_loi(r)


def test_dot_bien_k22_nhac_the_qua_30_ngay(kho_gia):
    r_moi = kiem_gia(kho_gia, dung_cau_tra_loi(), hom_nay=date(2026, 11, 20))
    assert "K22" not in ma_canh_bao(r_moi)
    r_cu = kiem_gia(kho_gia, dung_cau_tra_loi(), hom_nay=date(2026, 12, 15))
    assert r_cu["hop_le"] is True and "K22" in ma_canh_bao(r_cu)


# ------------------------------------------------------------------ MCP trong tiến trình (kho giả)

def test_mcp_kiem_tra_loi_cung_ket_qua_voi_goi_ham(may_gia, kho_gia):
    hop_le = dung_cau_tra_loi()
    truc_tiep = kiem_gia(kho_gia, hop_le)
    assert json.loads(chinh(goi(may_gia, "kiem_tra_loi", cau_tra_loi=hop_le))) == truc_tiep

    sai = dung_cau_tra_loi(nguoi_quyet_dinh="Máy tự điền")
    truc_tiep_sai = kiem_gia(kho_gia, sai)
    kq_mcp = json.loads(chinh(goi(may_gia, "kiem_tra_loi", cau_tra_loi=sai)))
    assert kq_mcp == truc_tiep_sai and kq_mcp["hop_le"] is False and "K6" in ma_loi(kq_mcp)

    # Tham số tai_ngay tùy chọn ghi đè ngày kiểm
    kq_de = json.loads(chinh(goi(may_gia, "kiem_tra_loi", cau_tra_loi=hop_le, tai_ngay="2027-01-01")))
    assert kq_de == kiem_gia(kho_gia, hop_le, tai_ngay="2027-01-01") and "K3" in ma_loi(kq_de)


@pytest.mark.parametrize("doi_so,trong_loi", [
    ({}, "cau_tra_loi"),
    ({"cau_tra_loi": ""}, "cau_tra_loi"),
    ({"cau_tra_loi": 123}, "cau_tra_loi"),
    ({"cau_tra_loi": "văn bản không theo khuôn"}, "không đọc được khuôn"),
    ({"cau_tra_loi": dung_cau_tra_loi(), "tai_ngay": "08/11/2026"}, "tai_ngay"),
    ({"cau_tra_loi": dung_cau_tra_loi(), "khong_co": 1}, "Tham số không có"),
])
def test_mcp_kiem_tra_loi_dau_vao_sai_la_loi_cong_cu(may_gia, doi_so, trong_loi):
    assert trong_loi in loi(goi(may_gia, "kiem_tra_loi", **doi_so))


def test_mcp_kiem_tra_loi_thieu_thu_vien_bao_loi(goc_gia):
    may = mc.MayChu(
        mc.KhoSong(lambda: nap_gia(goc_gia, thu_vien_hong="LoiThuVien: Thiếu thư viện"), lambda: 1, cho=0,
                   ngu=lambda s: None),
        hom_nay=lambda: HOM_NAY,
    )
    chu = loi(goi(may, "kiem_tra_loi", cau_tra_loi=dung_cau_tra_loi()))
    assert "thư viện" in chu and "KHÔNG phải «không tìm thấy»" in chu


# ------------------------------------------------------------------ dòng lệnh & MCP thật (dữ liệu công khai)

def _chay_cli(*tham_so: str, vao: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / "kiem_tra_loi.py"), *tham_so],
        input=vao.encode("utf-8") if vao is not None else None,
        capture_output=True, timeout=180, check=False, cwd=ROOT,
    )


@pytest.fixture(scope="module")
def kho_that():
    k = tim_dieu.nap()
    assert not k.loi_hieu_luc, k.loi_hieu_luc
    return k


def _tao_mau_that(kho_that, ma_nut: str = "L31-2024-QH15::D1", ngay_iso: str = "2026-12-18") -> tuple[str, str]:
    r = tc.tai_ngay(ma_nut, ngay_iso, kho_that.cay, kho_that.hang, kho_that.cac_the,
                    date.fromisoformat(ngay_iso), kem_chu=True, rieng=kho_that.rieng)
    assert r["co_nut"], ma_nut
    nv = ktl.chuan_nguon(r["ban_ghep"]["nguyen_van"])
    doan_trich = nv[:80].rsplit(" ", 1)[0]
    y, m, d = ngay_iso.split("-")
    chu = dung_cau_tra_loi(
        tai_ngay=f"{d}/{m}/{y}",
        cau_hoi="Phạm vi điều chỉnh của Luật Đất đai 2024 là gì?",
        ket_luan="Luật Đất đai 2024 quy định phạm vi điều chỉnh theo Điều 1.",
        hang=[("1", f"`{ma_nut}`", "Luật Đất đai 2024, Điều 1", r["tinh_trang_nut"], f"«{doan_trich}»")],
    )
    return chu, doan_trich


def test_dong_lenh_va_mcp_that_ngang_hang_tren_van_ban_cong_khai(kho_that, tmp_path):
    ngay_iso = "2026-12-18"
    hom_nay_iso = date.today().isoformat()
    chu_dat, doan_trich = _tao_mau_that(kho_that, "L31-2024-QH15::D1", ngay_iso)

    # 1) Ca đạt qua tệp, qua stdin, và qua --chi-tom-tat
    tep = tmp_path / "dat.md"
    tep.write_text(chu_dat, encoding="utf-8")
    r_tep = _chay_cli(str(tep), "--hom-nay", hom_nay_iso)
    assert r_tep.returncode == 0, r_tep.stderr.decode("utf-8", "replace")
    kq_cli = json.loads(r_tep.stdout.decode("utf-8"))
    assert kq_cli["hop_le"] is True and kq_cli["tom_tat"].startswith("ĐẠT")

    r_stdin = _chay_cli("--hom-nay", hom_nay_iso, vao=chu_dat)
    assert r_stdin.returncode == 0 and json.loads(r_stdin.stdout.decode("utf-8")) == kq_cli

    r_tt = _chay_cli(str(tep), "--hom-nay", hom_nay_iso, "--chi-tom-tat")
    assert r_tt.returncode == 0 and r_tt.stdout.decode("utf-8").replace("\r\n", "\n").strip() == kq_cli["tom_tat"]

    # 2) Ca cố ý sai một chữ trong trích dẫn → mã thoát 1
    chu_sai = chu_dat.replace(doan_trich, doan_trich + " SAI_CHU", 1)
    r_sai = _chay_cli("--hom-nay", hom_nay_iso, vao=chu_sai)
    assert r_sai.returncode == 1
    kq_cli_sai = json.loads(r_sai.stdout.decode("utf-8"))
    assert kq_cli_sai["hop_le"] is False and "K4" in ma_loi(kq_cli_sai)

    # 3) Không đọc được khuôn hoặc --tai-ngay sai dạng → mã thoát 2
    r_hong = _chay_cli(vao="Không có tiêu đề hay mục nào của khuôn")
    assert r_hong.returncode == 2 and "loi" in json.loads(r_hong.stderr.decode("utf-8"))
    r_ngay_sai = _chay_cli("--tai-ngay", "18/12/2026", vao=chu_dat)
    assert r_ngay_sai.returncode == 2 and "loi" in json.loads(r_ngay_sai.stderr.decode("utf-8"))

    # 3b) Ghi đè --tai-ngay về trước ngày hiệu lực Luật Đất đai 2024 (01/08/2024) → K3 lỗi, mã thoát 1
    r_truoc = _chay_cli("--tai-ngay", "2024-07-31", "--hom-nay", hom_nay_iso, vao=chu_dat)
    assert r_truoc.returncode == 1
    kq_truoc = json.loads(r_truoc.stdout.decode("utf-8"))
    assert kq_truoc["tai_ngay"] == "2024-07-31" and "K3" in ma_loi(kq_truoc)

    # 4) Công cụ MCP qua ống stdio trả cùng kết quả với dòng lệnh
    k = Khach(tmp_path / "mcp")
    try:
        k.bat_tay()
        kq_mcp_dat = json.loads(chinh(k.goi("kiem_tra_loi", cau_tra_loi=chu_dat)))
        assert kq_mcp_dat == kq_cli
        kq_mcp_sai = json.loads(chinh(k.goi("kiem_tra_loi", cau_tra_loi=chu_sai)))
        assert kq_mcp_sai == kq_cli_sai
        assert "không đọc được khuôn" in loi(k.goi("kiem_tra_loi", cau_tra_loi="Không theo khuôn"))
    finally:
        k.dong_lai()
