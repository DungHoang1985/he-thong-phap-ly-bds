"""tests/test_sinh_registry.py
Kiểm thử scripts/sinh_registry.py (A2 cổng GĐ2a): registry.json, metadata.json sinh từ thẻ thư viện, khớp 100%
với tệp trên đĩa; đột biến (sửa thẻ, sửa tệp trên đĩa, thiếu tệp gốc, doc_id sai) phải bị bắt.
Đóng câu hỏi mở 11 (ND 19/2025 ≠ 19/2026) và 18 (bằng chứng ngày ban hành Luật 143 ở phần cuối; 4 lỗi gõ ND96).

Cần thư viện (THU_VIEN_VBPL hoặc ingest_rules.json) và data/documents/*.json (python scripts/build_all.py --clean).
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import ids
import sinh_registry as sr
import thu_vien

CONFIG = ROOT / "data" / "config"


@pytest.fixture(scope="module")
def cac_the():
    return thu_vien.doc_tat_ca_the()


@pytest.fixture(scope="module")
def sinh_ra(cac_the):
    return sr.nap_nguon(cac_the=cac_the)


def _tree(tmp_path, cac_the):
    """Bản sao cấu hình + bản sao thẻ (theo cấu trúc thư viện) để gây đột biến."""
    cfg = tmp_path / "config"
    shutil.copytree(CONFIG, cfg)
    goc = tmp_path / "thu-vien"
    for did, the in cac_the.items():
        src = Path(the["_tep"]).parent
        dst = goc / the["chu_de_chinh"] / the["nhom"] / src.name
        shutil.copytree(src, dst)
    return cfg, goc


def _the_tu(goc):
    return thu_vien.doc_tat_ca_the(goc=goc, them=[])


# ------------------------------------------------------------------ khớp 100%

def test_tep_tren_dia_khop_ban_sinh_tu_the():
    bc = sr.kiem()
    assert bc["khop"], bc


def test_moi_doc_id_theo_k1_va_khop_the(sinh_ra, cac_the):
    reg, meta = sinh_ra
    for d in reg["documents"]:
        assert ids.la_doc_id_hop_le(d["doc_id"])
        the = cac_the[d["doc_id"]]
        assert d["number"] == the["so_hieu"] and d["title"] == the["ten"] and d["issuing_body"] == the["co_quan"]
        assert d["hieu_luc"]["tinh_trang"] == the["tinh_trang"]
    for did, m in meta.items():
        assert m["sha256"] == cac_the[did]["sha256"]
        assert m["issue_date"] == cac_the[did]["ngay_ban_hanh"]
        assert m["source_file"].endswith("/" + (m["tep_doc"][0]["tep"] if "tep_doc" in m else "original.docx"))


def test_trong_corpus_va_ngoai(sinh_ra):
    reg, meta = sinh_ra
    tt = {d["doc_id"]: d["status"] for d in reg["documents"]}
    trong_corpus = {k for k, v in tt.items() if v == "IN_CORPUS"}
    assert set(meta) == trong_corpus >= {"L143-2025-QH15", "ND96-2026-CP", "TT55-2026-BTC"}
    assert trong_corpus == set(json.loads((sr.CONFIG / "cau_truc_van_ban.json").read_text(encoding="utf-8"))["van_ban"])
    assert all(d["path"] == f"luat-dau-tu/{d['doc_id']}.html" for d in reg["documents"] if d["status"] == "IN_CORPUS")
    # E-N3-04: Luật 61/2020 vào kho ngữ liệu đợt N3; QĐ 36/2025 (bỏ khỏi N3) vẫn chỉ có trong thư viện
    assert tt["L61-2020-QH14"] == "IN_CORPUS" and tt["QD36-2025-TTG"] == "KNOWN_EXTERNAL"


# ------------------------------------------------------------------ câu hỏi mở 11, 18

def test_cau_11_nd19_2025_khac_nd19_2026(sinh_ra):
    reg, _ = sinh_ra
    d = {x["doc_id"]: x for x in reg["documents"]}
    assert "ND19-2025-CP" in d and "ND19-2026-CP" in d
    assert "ND19-2025-CP" in d["ND96-2026-CP"]["supersedes"]
    assert d["ND96-2026-CP"]["amends"] == ["ND19-2026-CP"]
    assert "ND19-2026-CP" not in d["ND96-2026-CP"]["supersedes"]
    assert d["ND19-2025-CP"]["superseded_by"] == "ND96-2026-CP"
    assert d["ND19-2026-CP"]["amended_by"] == ["ND96-2026-CP"]
    assert "19/2025/NĐ-CP" in d["ND19-2025-CP"]["aliases"]


def test_cau_18_bang_chung_ngay_ban_hanh_luat_143_o_phan_cuoi(sinh_ra):
    _, meta = sinh_ra
    bc = meta["L143-2025-QH15"]["dates"]["promulgated"]
    assert bc["evidence_node"] == "L143-2025-QH15::TRL" and bc["value"] == "2025-12-11"
    nut = _nut("L143-2025-QH15")["L143-2025-QH15::TRL"]
    assert any("thông qua ngày 11 tháng 12 năm 2025" in t for t in _van_ban(nut))
    assert "Công báo" in bc["ghi_chu"]  # lý do đổi bằng chứng ghi ngay trong metadata


def test_cau_18_nd96_bon_loi_go_ghi_dung_nut(sinh_ra):
    _, meta = sinh_ra
    gc = meta["ND96-2026-CP"]["ghi_chu_tep_goc"]
    assert len(gc["nut"]) == 4
    nut = _nut("ND96-2026-CP")
    for x in gc["nut"]:
        vb = "\n".join(_van_ban(nut[x["nut"]]))
        assert x["tep"] in vb, x
        assert x["chinh_thuc"] not in vb, x


def _nut(doc_id):
    p = ROOT / "data" / "documents" / f"{doc_id}.json"
    assert p.exists(), "chạy python scripts/build_all.py --clean trước"
    ra = {}

    def walk(n):
        ra[n["id"]] = n
        for c in n.get("children", []):
            walk(c)
    for n in json.loads(p.read_text(encoding="utf-8"))["nodes"]:
        walk(n)
    return ra


def _van_ban(n):
    out = []
    for b in n.get("blocks", []):
        if b.get("kind") == "para":
            out.append(b["text"])
        elif b.get("kind") == "table":
            for r in b.get("rows", []):
                for c in r.get("cells", []):
                    out += [cb["text"] for cb in c.get("blocks", []) if cb.get("kind") == "para"]
    for c in n.get("children", []):
        out += _van_ban(c)
    return out


# ------------------------------------------------------------------ đột biến

def test_dot_bien_sua_the_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    tep = Path(cac_the["ND96-2026-CP"]["_tep"])
    p = goc / "dau-tu" / "1-qppl" / tep.parent.name / tep.name
    p.write_text(p.read_text(encoding="utf-8").replace('tinh_trang: "còn hiệu lực"', 'tinh_trang: "hết hiệu lực"', 1), encoding="utf-8")
    bc = sr.kiem(cfg, cac_the=_the_tu(goc))
    assert not bc["khop"] and any("tinh_trang" in x for x in bc["khac"])


def test_dot_bien_sua_tep_tren_dia_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    reg = json.loads((cfg / "registry.json").read_text(encoding="utf-8"))
    reg["documents"][0]["aliases"].append("Luật Đầu tư sửa lậu")
    (cfg / "registry.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    bc = sr.kiem(cfg, cac_the=_the_tu(goc))
    assert not bc["khop"] and any("aliases" in x for x in bc["khac"])
    meta = json.loads((cfg / "metadata.json").read_text(encoding="utf-8"))
    meta["L143-2025-QH15"]["sha256"] = "00" * 32
    (cfg / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    bc = sr.kiem(cfg, cac_the=_the_tu(goc))
    assert any("sha256" in x for x in bc["khac"])


def test_dot_bien_doc_id_the_sai_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    tep = Path(cac_the["TT55-2026-BTC"]["_tep"])
    p = goc / "dau-tu" / "1-qppl" / tep.parent.name / tep.name
    # [giữ mã cũ]
    p.write_text(p.read_text(encoding="utf-8").replace('doc_id: "TT55-2026-BTC"', 'doc_id: "TT55-2026-BKHDT"', 1), encoding="utf-8")
    # [hết giữ mã cũ]
    with pytest.raises(sr.LoiSinh, match="không có thẻ trong thư viện|thẻ là căn cứ"):
        sr.nap_nguon(goc_cau_hinh=cfg, cac_the=_the_tu(goc))
    # doc_id sai quy tắc nhưng vẫn khớp cau_truc → hàm đổi mã phải bắt (thẻ là căn cứ)
    the_sai = {k: dict(v) for k, v in _the_tu(goc).items()}
    # [giữ mã cũ]
    the_sai["TT55-2026-BTC"] = dict(the_sai.pop("TT55-2026-BKHDT"), doc_id="TT55-2026-BTC", so_hieu="55/2026/TT-BKHĐT")
    # [hết giữ mã cũ]
    with pytest.raises(sr.LoiSinh, match="thẻ là căn cứ"):
        sr.nap_nguon(goc_cau_hinh=cfg, cac_the=the_sai)


def test_dot_bien_thieu_tep_goc_corpus_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    (goc / "dau-tu" / "1-qppl" / "143-2025-QH15" / "original.docx").unlink()
    with pytest.raises(sr.LoiSinh, match="không có tệp gốc"):
        sr.nap_nguon(goc_cau_hinh=cfg, cac_the=_the_tu(goc))


def test_dot_bien_bi_danh_khong_co_the_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    bd = json.loads((cfg / "bi_danh.json").read_text(encoding="utf-8"))
    bd["van_ban"]["L99-2030-QH17"] = {"short_names": [], "aliases": ["Luật ma"]}
    (cfg / "bi_danh.json").write_text(json.dumps(bd, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(sr.LoiSinh, match="bi_danh"):
        sr.nap_nguon(goc_cau_hinh=cfg, cac_the=_the_tu(goc))


def test_dot_bien_the_mat_khoi_thu_vien_bi_bat(tmp_path, cac_the):
    cfg, goc = _tree(tmp_path, cac_the)
    shutil.rmtree(goc / "dau-tu" / "1-qppl" / "31-2021-ND-CP")
    bc = sr.kiem(cfg, cac_the=_the_tu(goc))
    assert not bc["khop"]


def test_suy_loai_tu_so_hieu():
    assert sr.loai_tu_so_hieu("239/2025/NĐ-CP") == "Nghị định"
    assert sr.loai_tu_so_hieu("25/2023/TT-BKHĐT") == "Thông tư"
    assert sr.doc_id_cua_so_hieu("239/2025/NĐ-CP", {}) == "ND239-2025-CP"
    assert sr.doc_id_cua_so_hieu("96/2026/NĐ-CP", {"96/2026/NĐ-CP": "ND96-2026-CP"}) == "ND96-2026-CP"
    with pytest.raises(sr.LoiSinh):
        sr.loai_tu_so_hieu("12/2026/XYZ-ABC")
