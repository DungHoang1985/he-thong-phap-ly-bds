"""Đ2 (rà soát 08/11/2026): bảng tên văn bản `van_ban` của chỉ mục tìm kiếm, sinh lúc dựng từ registry
(scripts/render_md.py: bang_van_ban) để trợ lý chat ghi nhãn nguồn và nhận tên văn bản — không ghi tay.

Kiểm hàm sinh trên registry giả (kèm ca đột biến) và kiểm chỉ mục đã dựng (docs/js/search_index.js) đối chiếu với
registry.json đọc độc lập. Phần dùng bảng này trong trình duyệt: tests/test_nhan_van_ban.js.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_md

CHI_MUC = ROOT / "docs" / "js" / "search_index.js"
REGISTRY = ROOT / "data" / "config" / "registry.json"

REG_GIA = {"documents": [
    {"doc_id": "L58-2024-QH15", "type": "LUAT", "title": "Luật Đầu tư công", "official_number": "58/2024/QH15",
     "short_names": [], "aliases": ["Luật số 58/2024/QH15", "58/2024/QH15"]},
    {"doc_id": "ND96-2026-CP", "type": "NGHI_DINH", "official_number": "96/2026/NĐ-CP",
     "title": "Nghị định quy định chi tiết và hướng dẫn thi hành một số điều của Luật Đầu tư",
     "short_names": ["Nghị định hướng dẫn Luật Đầu tư"], "aliases": ["Nghị định 96/2026"]},
    {"doc_id": "L39-2019-QH14", "type": "LUAT", "title": "Luật Đầu tư công", "official_number": "39/2019/QH14",
     "short_names": ["Luật Đầu tư công"], "aliases": []},
    {"doc_id": "CV1-2026-X", "type": "CONG_VAN", "title": "", "official_number": "1/X", "short_names": [], "aliases": []},
]}


def sinh(reg=None, ma=("L58-2024-QH15", "ND96-2026-CP")):
    return render_md.bang_van_ban(REG_GIA if reg is None else reg, list(ma))


class TestBangVanBan:
    def test_nhan_la_ten_kem_so_hieu(self):
        b = {x["doc_id"]: x for x in sinh()}
        assert b["L58-2024-QH15"]["nhan"] == "Luật Đầu tư công (58/2024/QH15)"
        assert b["L58-2024-QH15"]["ten"] == "Luật Đầu tư công"
        assert b["ND96-2026-CP"]["nhan"].endswith("của Luật Đầu tư (96/2026/NĐ-CP)")

    def test_cach_goi_du_cac_dang(self):
        b = {x["doc_id"]: x for x in sinh()}
        luat, nd = b["L58-2024-QH15"]["ten_goi"], b["ND96-2026-CP"]["ten_goi"]
        for g in ("Luật Đầu tư công", "58/2024/QH15", "Luật số 58/2024/QH15", "Luật 58/2024/QH15", "Luật 58/2024",
                  "Luật số 58/2024", "Luật Đầu tư công 2024", "Luật Đầu tư công năm 2024"):
            assert g in luat, g
        for g in ("Nghị định hướng dẫn Luật Đầu tư", "Nghị định 96/2026", "Nghị định số 96/2026",
                  "Nghị định 96/2026/NĐ-CP", "96/2026/NĐ-CP"):
            assert g in nd, g
        # tên dài (trên 60 ký tự) không ghép năm; không cách gọi nào lặp
        assert not any(g.endswith("Luật Đầu tư 2026") for g in nd)
        assert len(luat) == len(set(luat)) and len(nd) == len(set(nd))

    def test_thu_tu_van_ban_chi_muc_truoc_ngoai_sau(self):
        b = sinh()
        assert [x["doc_id"] for x in b] == ["L58-2024-QH15", "ND96-2026-CP", "L39-2019-QH14"]
        assert [bool(x.get("ngoai")) for x in b] == [False, False, True]
        assert all("ngoai" not in x for x in b[:2])
        assert b[2]["nhan"] == "Luật Đầu tư công (39/2019/QH14)"

    def test_van_ban_ngoai_thieu_ten_thi_bo_qua(self):
        assert "CV1-2026-X" not in [x["doc_id"] for x in sinh()]

    def test_van_ban_chi_muc_thieu_registry_thi_bao_loi(self):
        with pytest.raises(ValueError, match="KHONG-CO"):
            sinh(ma=("L58-2024-QH15", "KHONG-CO"))

    @pytest.mark.parametrize("truong", ["title", "official_number"])
    def test_van_ban_chi_muc_thieu_ten_hoac_so_hieu_thi_bao_loi(self, truong):
        reg = copy.deepcopy(REG_GIA)
        reg["documents"][0][truong] = ""
        reg["documents"][0].pop("number", None)
        with pytest.raises(ValueError, match="L58-2024-QH15"):
            sinh(reg)

    def test_dot_bien_doi_ten_trong_registry_thi_nhan_doi_theo(self):
        """Nhãn lấy từ registry chứ không ghi cứng: đổi tên, số hiệu ở registry thì nhãn và cách gọi đổi theo."""
        reg = copy.deepcopy(REG_GIA)
        reg["documents"][0].update(title="Luật Thử nghiệm", official_number="77/2031/QH17", aliases=[])
        x = sinh(reg)[0]
        assert x["nhan"] == "Luật Thử nghiệm (77/2031/QH17)"
        assert "Luật 77/2031" in x["ten_goi"] and "Luật Thử nghiệm năm 2031" in x["ten_goi"]
        assert not any("58/2024" in g or "Đầu tư công" in g for g in x["ten_goi"])


@pytest.fixture(scope="module")
def chi_muc():
    chu = CHI_MUC.read_text(encoding="utf-8")
    dau = "window.__SEARCH_INDEX__ = "
    assert chu.startswith(dau)
    return json.loads(chu[len(dau):].rstrip().rstrip(";"))


class TestChiMucDaDung:
    def test_moi_van_ban_cua_chi_muc_co_nhan_khop_registry(self, chi_muc):
        reg = {d["doc_id"]: d for d in json.loads(REGISTRY.read_text(encoding="utf-8"))["documents"]}
        trong_chi_muc = {d["doc_id"] for d in chi_muc["docs"]} - {"PORTAL"}
        bang = {v["doc_id"]: v for v in chi_muc["van_ban"] if not v.get("ngoai")}
        assert set(bang) == trong_chi_muc and len(trong_chi_muc) >= 18
        for ma, v in bang.items():
            assert v["nhan"] == f"{reg[ma]['title']} ({reg[ma]['official_number']})"
            assert reg[ma]["official_number"] in v["ten_goi"] and reg[ma]["title"] in v["ten_goi"]
            for g in [*reg[ma].get("short_names", []), *reg[ma].get("aliases", [])]:
                assert g in v["ten_goi"], (ma, g)

    def test_van_ban_ngoai_chi_muc_duoc_danh_dau(self, chi_muc):
        trong_chi_muc = {d["doc_id"] for d in chi_muc["docs"]}
        ngoai = [v for v in chi_muc["van_ban"] if v.get("ngoai")]
        assert ngoai and all(v["doc_id"] not in trong_chi_muc for v in ngoai)
        assert len({v["doc_id"] for v in chi_muc["van_ban"]}) == len(chi_muc["van_ban"])

    def test_bang_khop_ham_sinh(self, chi_muc):
        reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
        ma = [v["doc_id"] for v in chi_muc["van_ban"] if not v.get("ngoai")]
        assert chi_muc["van_ban"] == render_md.bang_van_ban(reg, ma)
