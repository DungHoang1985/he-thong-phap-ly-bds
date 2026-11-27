"""tests/test_doi_ma.py
Kiểm thử scripts/doi_ma.py (đợt đổi mã một lần GĐ2a, E-GD2-01) và tests/thu_vien_tam.py.
Đột biến: mã cũ lọt vào cây làm việc phải bị --kiem bắt; ranh giới không đổi nhầm; đoạn đánh dấu giữ không đổi;
sổ sửa đổi ca vàng chỉ ghi ca đổi mã băm.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import doi_ma
import thu_vien
import ids


# [giữ mã cũ]
@pytest.mark.parametrize("vao,ra,so", [
    ("L143-2025-D12-K4", "L143-2025-QH15-D12-K4", 1),
    ("L143-2025::D12::K4::P-dd", "L143-2025-QH15::D12::K4::P-dd", 1),
    ("luat-dau-tu/ND96-2026.html#ND96-2026-D5", "luat-dau-tu/ND96-2026-CP.html#ND96-2026-CP-D5", 2),
    ('"TT55-2026"', '"TT55-2026-BTC"', 1),
    ("LDTC LDN-2020 LKDBDS-2023", "L39-2019-QH14 L59-2020-QH14 L29-2023-QH15", 3),
    ("ND19-2026 và ND19-2025", "ND19-2026-CP và ND19-2025-CP", 2),
    ("L143-2025-QH15-D12", "L143-2025-QH15-D12", 0),          # đã mới: không đổi lần hai
    ("x L143-2025-QH15 y", "x L143-2025-QH15 y", 0),
    ("L143-20250 GOLDL143-2025 L143-2025_1", "L143-20250 GOLDL143-2025 L143-2025_1", 0),  # không thỏa ranh giới
    (doi_ma.DAU_GIU + " L143-2025 " + doi_ma.CUOI_GIU + " L143-2025", doi_ma.DAU_GIU + " L143-2025 " + doi_ma.CUOI_GIU + " L143-2025-QH15", 1),
])
def test_doi_trong_van_ban(vao, ra, so):
    assert doi_ma.doi_trong_van_ban(vao) == (ra, so)
    assert len(doi_ma.ma_cu_con_lai(vao)) == so


def test_bang_anh_xa_la_ids_ma_cu():
    assert doi_ma.RE_RANH_GIOI.pattern.count("|") == len(ids.MA_CU) - 1
    for cu in ids.MA_CU:
        assert doi_ma.doi_trong_van_ban(cu) == (ids.MA_CU[cu], 1)
# [hết giữ mã cũ]


def test_cay_lam_viec_khong_con_ma_cu():
    bc = doi_ma.kiem()
    assert bc["ok"], bc["ma_cu_con_lai"]


def test_dot_bien_ma_cu_lot_vao_cay_bi_bat(tmp_path):
    """Cây Git tạm có một tệp mang mã cũ → --kiem phải báo."""
    # [giữ mã cũ]
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "a.py").write_text("x = 'L143' + '-2025'\n", encoding="utf-8")  # mã cũ ghép lúc chạy: không bị bắt
    (tmp_path / "b.md").write_text("Neo " + "L143-2025" + "-D1 trong tài liệu\n", encoding="utf-8")
    (tmp_path / "QUY-TAC.md").write_text("lịch sử " + "ND96-2026" + "\n", encoding="utf-8")  # tệp lịch sử: miễn
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    bc = doi_ma.kiem(tmp_path)
    assert not bc["ok"] and set(bc["ma_cu_con_lai"]) == {"b.md"}
    bc2 = doi_ma.chay(ap_dung=True, goc=tmp_path)
    assert bc2["so_tep"] == 1 and bc2["so_cho"] == 1
    assert doi_ma.kiem(tmp_path)["ok"]
    assert (tmp_path / "b.md").read_text(encoding="utf-8") == "Neo L143-2025-QH15-D1 trong tài liệu\n"
    # [hết giữ mã cũ]


def test_tep_lich_su_va_nhi_phan_khong_doi():
    for t in doi_ma.TEP_LICH_SU:
        assert t not in doi_ma.tep_can_doi()
    assert not any(Path(t).suffix.lower() in doi_ma.DUOI_NHI_PHAN for t in doi_ma.tep_can_doi())


def test_so_sua_doi_ca_vang_ghi_du_181_dong_e_gd2_01():
    so = json.loads((ROOT / "tests" / "gold_set_sua_doi.json").read_text(encoding="utf-8"))["ca"]
    dong = [x for x in so if x["ngoai_le"] == doi_ma.NGOAI_LE]
    ca = json.loads((ROOT / "tests" / "gold_set_citations.json").read_bytes().decode("utf-8"))
    # E-GD2-09: 22 ca GOLD-NV thêm ở GĐ2b (sau đợt đổi mã) không thuộc E-GD2-01; 181 ca của đợt đổi mã giữ đủ
    nv = json.loads((ROOT / "tests" / "gold_set_khoa_nv.json").read_text(encoding="utf-8"))["ca"]
    # E-P080-01: ca thêm sau GĐ2b (5 ca viết mù NĐ 35/2022 GOLD-GD1-052…056) không thuộc E-GD2-01 — chỉ thêm, nên
    # đòi ≥ 203 và mọi ca của hai nhóm cũ còn đủ; mã băm từng ca cũ vẫn kiểm ở dưới.
    co = {c["id"] for c in ca}
    assert len(dong) == 181 and len(ca) >= 181 + len(nv)
    assert {x["id"] for x in dong} <= co and {e["id"] for e in nv} <= co
    assert not ({x["id"] for x in dong} & {e["id"] for e in nv})
    bam = {c["id"]: hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest() for c in ca}
    cuoi = {x["id"]: x for x in so}  # một ca có thể sửa tiếp sau E-GD2-01: dòng cuối của chuỗi phải khớp ca hiện tại
    for x in dong:
        assert cuoi[x["id"]]["sha256_moi"] == bam[x["id"]], x["id"]
        assert x["sha256_cu"] != x["sha256_moi"]


def test_ghi_so_sua_doi_chi_ghi_ca_doi(tmp_path):
    (tmp_path / "tests").mkdir()
    p = tmp_path / "tests" / "gold_set_sua_doi.json"
    p.write_text(json.dumps({"ghi_chu": "", "ca": []}), encoding="utf-8")
    n = doi_ma.ghi_so_sua_doi({"A": "1", "B": "2"}, {"A": "1", "B": "3"}, tmp_path)
    assert n == 1
    so = json.loads(p.read_text(encoding="utf-8"))["ca"]
    assert so[0]["id"] == "B" and so[0]["sha256_cu"] == "2" and so[0]["sha256_moi"] == "3" and so[0]["ngoai_le"] == "E-GD2-01"


def test_thu_vien_tam_dung_ban_sao(tmp_path):
    import tests.thu_vien_tam as tvt
    goc = tvt.dung_source_tam(tmp_path)
    meta = json.loads((ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8"))
    for did, m in meta.items():
        for tep, bam in thu_vien.tep_doc_theo_meta(did, m):
            p = goc / did / tep.name
            assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == bam
    ban_sao = tvt.chep_thu_vien_tam(tmp_path)
    assert (ban_sao / "dau-tu" / "1-qppl" / "143-2025-QH15" / "original.docx").is_file()


def test_ban_chup_the_gd2a_la_lich_su_khong_doi_ma():
    # PĐX-2026-018: bản chụp thẻ cho A4 giữ nguyên từng byte (có mã đường ống cũ trong ghi chú) → không quét, không đổi.
    assert not [t for t in doi_ma.tep_can_doi() if t.startswith("tests/the_gd2a/")]
    assert [t for t in doi_ma.tep_theo_doi() if t.startswith("tests/the_gd2a/")]
