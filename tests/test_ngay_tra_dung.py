"""tests/test_ngay_tra_dung.py
S10 của đợt K3 (13/11/2026; rà soát kiến trúc 12/11/2026): dẫn chiếu «Luật X» không số hiệu, nhắc cả luật, chọn đích
theo bản đang có hiệu lực tại NGÀY TRA (ngày dựng trang — QUY-TAC mục 1.5). Trước K3 ngày tra lấy «hôm nay» ở mỗi lần
chạy máy dẫn chiếu, cổng không ghi lại: dựng lại sau ngày một luật mới có hiệu lực thì đích đổi mà không ai biết.

Kiểm:
  1. Một ngày tra cho cả lượt: tham số → biến LEGAL_NGAY_TRA → hôm nay; sai định dạng thì dừng (trước đây ngày
     «13/11/2026» chạy lặng lẽ, so chuỗi sai). build_all.py và kiem_cong.py đặt một ngày cho cả lượt.
  2. Dữ liệu ghi ngày tra: citations.json (ngay_tra, nguon_ngay_tra, so_dan_chieu_theo_ngay_tra; bản ghi chọn đích theo
     ngày tra có ngay_ap_dung), citation_graph.json (ngay_tra).
  3. Dựng lại tại ngày đã ghi cho đúng dữ liệu đang có (0 bản ghi khác đích, trạng thái, lý do) — phát hiện dữ liệu dựng
     ở ngày khác, hoặc ghi sai ngày tra.
  4. Đột biến «dựng ở ngày khác làm đổi đích»: registry giả cho Luật Đất đai 31/2024 hết hiệu lực 01/7/2027, hoặc có
     một bản thay thế có hiệu lực ngày đó; dựng ở 01/7/2027 thì đích đổi — mọi bản ghi đổi đều đã mang ngay_ap_dung
     (dữ liệu tự nói bản ghi nào phụ thuộc ngày tra), và phép (3) với ngày tra ghi sai bắt được.
"""

from __future__ import annotations

import copy
from datetime import date
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.build_all as build_all
import scripts.citation_engine as ce
import scripts.kiem_cong as kiem_cong

DOCS, CFG, CIT = ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations"


def doc(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def du_lieu():
    return doc(CIT / "citations.json")


def chay_may(ngay: str, sua_registry=None) -> list[dict]:
    may = ce.CitationEngine(DOCS, CFG, CIT, ngay_tra=ngay)
    if sua_registry:
        sua_registry(may)
    return may.process_all()


def khac_nhau(a: list[dict], b: list[dict]) -> list[str]:
    """Bản ghi khác đích, trạng thái hoặc lý do giữa hai lần chạy (khóa: cite_id)."""
    gon = lambda ds: {r["cite_id"]: (r["status"], tuple(r.get("targets") or ()), r.get("reason")) for r in ds}
    A, B = gon(a), gon(b)
    return sorted(k for k in set(A) | set(B) if A.get(k) != B.get(k))


@pytest.fixture(scope="module")
def chay_tai_ngay_da_ghi(du_lieu):
    return chay_may(du_lieu["metadata"]["ngay_tra"])


# ------------------------------------------------------------------ 1. một ngày tra cho cả lượt

def test_chon_ngay_tra_theo_thu_tu_va_tu_choi_sai_dinh_dang(monkeypatch):
    monkeypatch.delenv(ce.BIEN_NGAY_TRA, raising=False)
    assert ce.chon_ngay_tra(None) == (date.today().isoformat(), "hom_nay")
    monkeypatch.setenv(ce.BIEN_NGAY_TRA, "2027-03-02")
    assert ce.chon_ngay_tra(None) == ("2027-03-02", "bien_moi_truong")
    assert ce.chon_ngay_tra("2026-12-31") == ("2026-12-31", "tham_so")
    assert ce.CitationEngine(DOCS, CFG, CIT).ngay_tra == "2027-03-02"
    for sai in ("13/11/2026", "2026-13-01", "2026-1-5", "hom nay"):
        with pytest.raises(ValueError):
            ce.chon_ngay_tra(sai)
    monkeypatch.setenv(ce.BIEN_NGAY_TRA, "13/11/2026")
    with pytest.raises(ValueError):
        ce.CitationEngine(DOCS, CFG, CIT)


def test_build_all_mot_ngay_tra_cho_moi_cong_doan(monkeypatch, tmp_path):
    ghi = "import os, sys; open(sys.argv[1], 'w', encoding='utf-8').write(os.environ.get('LEGAL_NGAY_TRA', ''))"
    cac_buoc = [build_all.PipelineStage(n, "thử ngày tra", ("python", "-c", ghi, str(tmp_path / f"{n}.txt")))
                for n in ("CITE", "AUDIT")]
    monkeypatch.delenv("LEGAL_NGAY_TRA", raising=False)
    assert build_all.execute_pipeline(cac_buoc, tmp_path) == 0
    ngay = {(tmp_path / f"{n}.txt").read_text(encoding="utf-8") for n in ("CITE", "AUDIT")}
    assert ngay == {date.today().isoformat()}
    monkeypatch.setenv("LEGAL_NGAY_TRA", "2027-07-01")
    assert build_all.execute_pipeline(cac_buoc, tmp_path) == 0
    assert {(tmp_path / f"{n}.txt").read_text(encoding="utf-8") for n in ("CITE", "AUDIT")} == {"2027-07-01"}


@pytest.mark.parametrize("ngay,ma_thoat_dat", [("2026-11-13", True), ("13/11/2026", False)])
def test_build_all_kiem_dinh_dang_ngay_tra(ngay, ma_thoat_dat):
    p = subprocess.run([sys.executable, "scripts/build_all.py", "--dry-run", "--stage", "CITE", "--ngay-tra", ngay],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert (p.returncode == 0) is ma_thoat_dat, p.stdout[-800:] + p.stderr[-800:]


def test_kiem_cong_dat_ngay_tra_cua_luot_va_ghi_bao_cao(monkeypatch):
    monkeypatch.delenv("LEGAL_NGAY_TRA", raising=False)
    mt: dict = {}
    kiem_cong.dat_ngay_tra_cua_luot(mt)
    assert mt["ngay_tra"] == date.today().isoformat() and mt["nguon_ngay_tra"] == "hom_nay"
    assert kiem_cong.os.environ["LEGAL_NGAY_TRA"] == mt["ngay_tra"]
    monkeypatch.setenv("LEGAL_NGAY_TRA", "2027-03-02")
    mt = {}
    kiem_cong.dat_ngay_tra_cua_luot(mt)
    assert (mt["ngay_tra"], mt["nguon_ngay_tra"]) == ("2027-03-02", "bien_moi_truong")
    monkeypatch.setenv("LEGAL_NGAY_TRA", "02/3/2027")
    with pytest.raises(ValueError):
        kiem_cong.dat_ngay_tra_cua_luot({})


# ------------------------------------------------------------------ 2. dữ liệu ghi ngày tra

def test_du_lieu_ghi_ngay_tra(du_lieu):
    meta = du_lieu["metadata"]
    assert date.fromisoformat(meta["ngay_tra"]).isoformat() == meta["ngay_tra"]
    assert meta["nguon_ngay_tra"] in ("tham_so", "bien_moi_truong", "hom_nay")
    theo_ngay = [r for r in du_lieu["citations"] if r.get("ngay_ap_dung")]
    assert meta["so_dan_chieu_theo_ngay_tra"] == len(theo_ngay) > 0
    # ngày áp dụng = ngày tra kẹp vào thời gian văn bản nguồn còn hiệu lực: không bao giờ là ngày khác ngày tra nếu nguồn
    # đang có hiệu lực tại ngày tra
    assert all(date.fromisoformat(r["ngay_ap_dung"]) for r in theo_ngay)
    assert doc(CIT / "citation_graph.json")["metadata"]["ngay_tra"] == meta["ngay_tra"]


# ------------------------------------------------------------------ 3. dựng lại tại ngày đã ghi khớp dữ liệu

def test_dung_lai_tai_ngay_da_ghi_khop_du_lieu(du_lieu, chay_tai_ngay_da_ghi):
    khac = khac_nhau(du_lieu["citations"], chay_tai_ngay_da_ghi)
    assert not khac, f"{len(khac)} bản ghi khác khi dựng lại tại ngày tra đã ghi {du_lieu['metadata']['ngay_tra']}"
    da_danh_dau = {r["cite_id"] for r in du_lieu["citations"] if r.get("ngay_ap_dung")}
    assert da_danh_dau == {r["cite_id"] for r in chay_tai_ngay_da_ghi if r.get("ngay_ap_dung")}


def test_dot_bien_ghi_sai_ngay_tra_bi_bat(du_lieu):
    """Dữ liệu ghi ngày tra 28/02/2026 (trước khi Luật Đầu tư 143/2025 có hiệu lực) nhưng nội dung là của ngày khác:
    dựng lại tại ngày ghi trong dữ liệu phải ra khác."""
    gia = copy.deepcopy(du_lieu)
    gia["metadata"]["ngay_tra"] = "2026-02-28"
    assert khac_nhau(gia["citations"], chay_may(gia["metadata"]["ngay_tra"]))


# ------------------------------------------------------------------ 4. dựng ở ngày khác làm đổi đích

def _l31_het_hieu_luc(may):
    hl = may.doc_map["L31-2024-QH15"].setdefault("hieu_luc", {})
    may.doc_map["L31-2024-QH15"]["hieu_luc"] = {**hl, "ngay_het_hieu_luc": "2027-07-01"}


@pytest.mark.parametrize("dot_bien", ["het_hieu_luc", "ban_thay_the"])
def test_dot_bien_dung_o_ngay_khac_lam_doi_dich_va_du_lieu_da_danh_dau(du_lieu, chay_tai_ngay_da_ghi, dot_bien):
    def sua(may):
        _l31_het_hieu_luc(may)
        if dot_bien == "ban_thay_the":
            ma = "L99-2027-QH15"
            may.doc_map[ma] = {"doc_id": ma, "status": "IN_CORPUS", "type": "LUAT", "supersedes": ["L31-2024-QH15"],
                               "hieu_luc": {"ngay_hieu_luc": "2027-07-01", "ngay_ban_hanh": "2027-01-15",
                                            # E-K3-05 (K3b N1): thẻ giả đủ trường như thẻ thật — máy dẫn chiếu xét
                                            # hiệu lực theo cùng quy tắc với hieu_luc.py
                                            "tinh_trang": "còn hiệu lực", "ngay_kiem_tra": "2027-07-01"}}
            may.all_nodes[f"{ma}::PRE"] = {"canonical_id": f"{ma}::PRE", "doc_id": ma, "type": "PREAMBLE"}
    sau = chay_may("2027-07-01", sua)
    khac = khac_nhau(chay_tai_ngay_da_ghi, sau)
    assert khac, "registry đổi ở mốc 01/7/2027 mà dựng ở ngày đó không đổi đích nào — phép thử không có tác dụng"
    theo_ngay = {r["cite_id"] for r in du_lieu["citations"] if r.get("ngay_ap_dung")}
    chua_danh_dau = [k for k in khac if k not in theo_ngay]
    assert not chua_danh_dau, f"{len(chua_danh_dau)} bản ghi đổi đích theo ngày mà dữ liệu không đánh dấu ngay_ap_dung"
    sau_theo_ma = {r["cite_id"]: r for r in sau}
    if dot_bien == "ban_thay_the":
        assert any(sau_theo_ma[k]["targets"] == ["L99-2027-QH15::PRE"] for k in khac)
    else:
        assert all(sau_theo_ma[k]["status"] != "VALIDATED" or "L31-2024-QH15::PRE" not in sau_theo_ma[k]["targets"]
                   for k in khac)
