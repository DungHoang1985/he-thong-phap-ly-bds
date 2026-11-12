"""tests/test_audit_k1.py
Lỗi S4 của rà soát kiến trúc 12/11/2026: công đoạn AUDIT của đường ống (`citation_engine.py --coverage-audit`) chỉ
chạy lại công đoạn CITE rồi thoát mã 0 — "8/8 công đoạn đạt" thực chất là 7.

Nay AUDIT phải kiểm thật dữ liệu dẫn chiếu đã ghi (độ phủ, không mồ côi, đồ thị và hàng chờ khớp bản ghi) và thoát
mã khác 0 khi có vi phạm. Các ca đột biến làm trên bản sao trong thư mục tạm, không chạm data/ của cây mã.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.citation_engine as ce

DOCS = ROOT / "data" / "documents"
CONFIG = ROOT / "data" / "config"
CIT = ROOT / "data" / "citations"
NUT_KHONG_CO = "L31-2024-QH15::D9999::K5"


def doc(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def ghi(p: Path, d) -> None:
    p.write_bytes(json.dumps(d, ensure_ascii=False, indent=2).encode("utf-8"))


def ban_sao(tmp_path: Path) -> Path:
    """Chép data/citations và data/reports/unresolved_docs.json sang <tmp>/citations, <tmp>/reports."""
    ra = tmp_path / "citations"
    shutil.copytree(CIT, ra)
    (tmp_path / "reports").mkdir()
    shutil.copy2(ROOT / "data" / "reports" / "unresolved_docs.json", tmp_path / "reports" / "unresolved_docs.json")
    return ra


@pytest.fixture(scope="module")
def may():
    return ce.CitationEngine(DOCS, CONFIG, CIT)


def chay_audit(thu_muc_ra: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "citation_engine.py"), "--coverage-audit",
                           "--output-dir", str(thu_muc_ra)], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"},
                          capture_output=True, text=True, encoding="utf-8", timeout=600, check=False)


# ------------------------------------------------------------------ dữ liệu thật

def test_du_lieu_that_dat_va_co_so_lieu(may, tmp_path):
    ra = ban_sao(tmp_path)
    kq = ce.kiem_do_phu(may, ra)
    assert kq["dat"] is True and kq["loi"] == [], kq["loi"]
    sl = kq["so_lieu"]
    so_ban_ghi = len(doc(CIT / "citations.json")["citations"])
    assert sl["doan_nhac_do_duoc"] == sl["ban_ghi"] == so_ban_ghi > 6000
    assert sl["roi"] == sl["thua"] == sl["nut_nguon_mo_coi"] == sl["nut_dich_mo_coi"] == 0
    assert sl["canh"] == len(doc(CIT / "citation_graph.json")["edges"]) > 4000


def test_dong_lenh_dat_tren_du_lieu_that(tmp_path):
    r = chay_audit(ban_sao(tmp_path))
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]
    assert "Audit Verdict: PASSED" in r.stdout and "[VI PHẠM]" not in r.stdout


# ------------------------------------------------------------------ đột biến qua dòng lệnh

def test_dot_bien_quyet_dinh_nguoi_duyet_tro_nut_khong_co_thi_dong_lenh_thoat_1(tmp_path):
    """Người duyệt gõ nhầm mã nút đích trong review_decisions.json: máy ghi VALIDATED tới nút không có thật.
    Trên mã cũ AUDIT vẫn thoát 0."""
    ra = ban_sao(tmp_path)
    qd = doc(ra / "review_decisions.json")
    muc = next(d for d in qd["decisions"] if d["decision"].get("status") == "VALIDATED" and d["decision"].get("targets"))
    muc["decision"]["targets"][0] = NUT_KHONG_CO
    ghi(ra / "review_decisions.json", qd)
    r = chay_audit(ra)
    assert r.returncode == 1, r.stdout[-1500:]
    assert "Audit Verdict: FAILED" in r.stdout
    assert "nút đích mồ côi" in r.stdout and NUT_KHONG_CO in r.stdout


# ------------------------------------------------------------------ đột biến trên dữ liệu đã ghi

def dot_bien(tmp_path: Path, sua) -> dict:
    """Áp `sua(citations.json, citation_graph.json)` lên bản sao rồi kiểm; trả kết quả kiem_do_phu."""
    ra = ban_sao(tmp_path)
    cit, gr = doc(ra / "citations.json"), doc(ra / "citation_graph.json")
    sua(cit, gr)
    ghi(ra / "citations.json", cit)
    ghi(ra / "citation_graph.json", gr)
    return ce.kiem_do_phu(ce.CitationEngine(DOCS, CONFIG, ra), ra)


def co_loi(kq: dict, *cum: str) -> bool:
    return kq["dat"] is False and all(any(c in dong for dong in kq["loi"]) for c in cum)


def test_dot_bien_roi_mot_doan_nhac_bi_bat_du_da_sua_tong(tmp_path):
    def sua(cit, gr):
        vt = next(i for i, c in enumerate(cit["citations"]) if c["status"] == "UNRESOLVED")
        bo = cit["citations"].pop(vt)
        cit["metadata"]["total_citations"] -= 1  # che dấu: tổng ở metadata vẫn khớp số bản ghi
        cit["metadata"]["by_status"][bo["status"]] -= 1

    kq = dot_bien(tmp_path, sua)
    assert co_loi(kq, "rơi 1 đoạn nhắc"), kq["loi"]
    assert kq["so_lieu"]["roi"] == 1


def test_dot_bien_tong_o_metadata_lech_bi_bat(tmp_path):
    def sua(cit, gr):
        cit["metadata"]["total_citations"] += 1

    assert co_loi(dot_bien(tmp_path, sua), "metadata ghi")


def test_dot_bien_ban_ghi_thua_va_cite_id_trung_bi_bat(tmp_path):
    def sua(cit, gr):
        them = copy.deepcopy(next(c for c in cit["citations"] if c["status"] == "NOT_A_CITATION"))
        them["cite_id"] = "0" * 40
        cit["citations"].append(them)
        cit["citations"].append(copy.deepcopy(cit["citations"][0]))

    kq = dot_bien(tmp_path, sua)
    assert co_loi(kq, "bản ghi thừa", "cite_id trùng"), kq["loi"]


def test_dot_bien_nut_nguon_mo_coi_bi_bat(tmp_path):
    def sua(cit, gr):
        c = next(c for c in cit["citations"] if c["status"] == "UNRESOLVED")
        c["source"]["node"] = NUT_KHONG_CO

    kq = dot_bien(tmp_path, sua)
    assert co_loi(kq, "nút nguồn mồ côi", NUT_KHONG_CO), kq["loi"]


def test_dot_bien_nut_dich_mo_coi_bi_bat(tmp_path):
    def sua(cit, gr):
        c = next(c for c in cit["citations"] if c["status"] == "VALIDATED")
        c["targets"][0] = NUT_KHONG_CO

    kq = dot_bien(tmp_path, sua)
    assert co_loi(kq, "nút đích mồ côi", NUT_KHONG_CO), kq["loi"]


def test_dot_bien_validated_khong_dich_va_unresolved_co_dich_bi_bat(tmp_path):
    def sua(cit, gr):
        next(c for c in cit["citations"] if c["status"] == "VALIDATED")["targets"] = []
        next(c for c in cit["citations"] if c["status"] == "UNRESOLVED")["targets"] = ["L31-2024-QH15::D1"]

    kq = dot_bien(tmp_path, sua)
    assert co_loi(kq, "VALIDATED không có đích", "lại có đích"), kq["loi"]


def test_dot_bien_trang_thai_la_bi_bat(tmp_path):
    def sua(cit, gr):
        next(c for c in cit["citations"] if c["status"] == "NOT_A_CITATION")["status"] = "CHUA_XU_LY"

    assert co_loi(dot_bien(tmp_path, sua), "không có trạng thái cuối hợp lệ")


def test_dot_bien_do_thi_mat_mot_canh_bi_bat(tmp_path):
    def sua(cit, gr):
        gr["edges"].pop()

    assert co_loi(dot_bien(tmp_path, sua), "cạnh đồ thị khác bản ghi", "thiếu 1")


def test_dot_bien_do_thi_them_canh_toi_nut_khong_co_bi_bat(tmp_path):
    def sua(cit, gr):
        them = copy.deepcopy(gr["edges"][0])
        them["target"] = NUT_KHONG_CO
        gr["edges"].append(them)

    assert co_loi(dot_bien(tmp_path, sua), "cạnh đồ thị khác bản ghi", "đầu cạnh đồ thị không phải nút có thật")


def test_dot_bien_dan_chieu_nguoc_mat_mot_dong_bi_bat(tmp_path):
    def sua(cit, gr):
        dich = next(iter(gr["backlinks"]))
        gr["backlinks"][dich].pop()

    assert co_loi(dot_bien(tmp_path, sua), "dẫn chiếu ngược")


def test_dot_bien_hang_cho_lech_bi_bat(tmp_path):
    ra = ban_sao(tmp_path)
    hang = doc(ra / "review_queue.json")
    hang["queue"].pop()
    ghi(ra / "review_queue.json", hang)
    kq = ce.kiem_do_phu(ce.CitationEngine(DOCS, CONFIG, ra), ra)
    assert co_loi(kq, "review_queue.json"), kq["loi"]


def test_dot_bien_thieu_tep_bi_bat(tmp_path):
    ra = ban_sao(tmp_path)
    shutil.move(str(ra / "citations.json"), str(tmp_path / "cat-di.json"))
    kq = ce.kiem_do_phu(ce.CitationEngine(DOCS, CONFIG, ra), ra)
    assert co_loi(kq, "không đọc được citations.json"), kq["loi"]


# ------------------------------------------------------------------ đường ống vẫn 8 công đoạn, AUDIT gọi phép kiểm

def test_duong_ong_van_8_cong_doan_va_audit_goi_coverage_audit():
    import scripts.build_all as ba

    ten = [s.name for s in ba.PIPELINE_STAGES]
    assert ten == ["INGEST", "GATE1", "CITE", "AUDIT", "GATE3", "RENDER", "BUILD", "GATE2_4"]
    audit = next(s for s in ba.PIPELINE_STAGES if s.name == "AUDIT")
    assert audit.command_tokens[1:] == ("scripts/citation_engine.py", "--coverage-audit") and audit.is_test


def test_cong_doan_audit_cua_duong_ong_in_pass():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_all.py"), "--stage", "AUDIT"], cwd=ROOT,
                       env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8",
                       timeout=900, check=False)
    assert r.returncode == 0, r.stdout[-1500:]
    assert "[AUDIT: PASS]" in r.stdout and "Audit Verdict: PASSED" in r.stdout
