#!/usr/bin/env python3
"""
scripts/kiem_cong.py — Máy kiểm cổng theo giai đoạn: GĐ1 (QUY-TAC.md mục 3), GĐ2a (mục 3a), GĐ2b (mục 3b).

Chạy từ thư mục gốc mã nguồn:
    python scripts/kiem_cong.py                 # cổng GĐ1 đầy đủ (dựng 2 lần, pytest 3 lần)
    python scripts/kiem_cong.py --gd 2a         # cổng GĐ2a: chạy lại C1–C11, H1 rồi A1–A8
    python scripts/kiem_cong.py --gd 2b         # cổng GĐ2b: thêm B0–B8
    python scripts/kiem_cong.py --nhanh         # dựng 1 lần, pytest 1 lần, bỏ C10
    python scripts/kiem_cong.py --ra duong/dan/ket-qua.json
Báo cáo mặc định: data/reports/cong_gd<giai đoạn>.json (cong_gd1.json, cong_gd2a.json, cong_gd2b.json).

Mã thoát: 0 = mọi tiêu chí máy đạt; 1 = có tiêu chí không đạt; 2 = không chạy được.

Nguyên tắc: máy này không tin số liệu tự báo. Mẫu số (tổng nút, tổng cạnh) được đếm lại
từ dữ liệu gốc rồi so với báo cáo cổng; kiểm thử chạy lại nhiều lần để bắt kiểm thử chập chờn;
bộ kiểm thử so với mốc Git để bắt việc làm yếu kiểm thử.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception as exc:  # môi trường không cho đổi mã hóa: in cảnh báo, chạy tiếp
        print(f"[CẢNH BÁO] không đặt được UTF-8 cho stdout: {exc}", file=sys.stderr)

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
DAT, KHONG_DAT, CHUA_KIEM = "ĐẠT", "KHÔNG ĐẠT", "CHƯA KIỂM"
TIMESTAMP_KEYS = {"timestamp", "generated_at", "created_at", "build_time", "generated"}
STAGES = ["INGEST", "GATE1", "CITE", "AUDIT", "GATE3", "RENDER", "BUILD", "GATE2_4"]


class KhongChayDuoc(Exception):
    """Lỗi hạ tầng: không thể kiểm (mã thoát 2)."""


# ------------------------------------------------------------------ tiện ích

def chay(cmd: list[str], timeout: int = 1800, env: dict | None = None, cwd: Path | None = None):
    e = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(cwd or ROOT), env=e, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or ""), round(time.time() - t0, 2)


def doc_json(p: Path):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bo_dau_thoi_gian(o):
    if isinstance(o, dict):
        return {k: bo_dau_thoi_gian(v) for k, v in o.items()
                if k not in TIMESTAMP_KEYS and not k.startswith("elapsed") and not k.startswith("duration")}
    if isinstance(o, list):
        return [bo_dau_thoi_gian(x) for x in o]
    return o


def bam(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(*args: str) -> str:
    rc, out, _ = chay(["git", *args], timeout=120)
    if rc != 0:
        raise KhongChayDuoc(f"git {' '.join(args)} lỗi: {out.strip()[:300]}")
    return out


def tieu_chi(ma, ten, nguong, ket_qua, bang_chung):
    return {"ma": ma, "ten": ten, "nguong": nguong, "ket_qua": ket_qua, "bang_chung": bang_chung}


# ------------------------------------------------------------------ C1–C5

def dung(lan: int) -> tuple[dict, str]:
    rc, out, giay = chay([PY, "scripts/build_all.py", "--clean"], timeout=1800)
    dat = [s for s in STAGES if f"[{s}: PASS]" in out]
    bc = {"lan": lan, "ma_thoat": rc, "cong_doan_dat": len(dat), "cong_doan_tong": len(STAGES),
          "cong_doan_khong_dat": [s for s in STAGES if s not in dat], "giay": giay}
    return bc, out


def dem_nut_chuan() -> int:
    """Đếm lại mẫu số Gate 2 từ dữ liệu: số mã chuẩn (dạng 'VB::...') trong canonical JSON."""
    tong = 0
    for p in sorted((ROOT / "data" / "documents").glob("*.json")):
        d = doc_json(p)
        ids: set[str] = set()

        def duyet(o):
            if isinstance(o, dict):
                for k in ("id", "canonical_id"):
                    v = o.get(k)
                    if isinstance(v, str) and "::" in v:
                        ids.add(v)
                for x in o.values():
                    duyet(x)
            elif isinstance(o, list):
                for x in o:
                    duyet(x)
        duyet(d.get("nodes") or d.get("body") or [])
        tong += len(ids)
    return tong


def kiem_bao_cao_cong() -> list[dict]:
    rp = ROOT / "data" / "reports"
    kq = []
    try:
        g1, g2, g3, g4 = (doc_json(rp / f"gate{i}_report.json") for i in (1, 2, 3, 4))
    except FileNotFoundError as exc:
        raise KhongChayDuoc(f"thiếu báo cáo cổng: {exc}") from exc

    kq.append(tieu_chi("C2", "Gate 1 cấu trúc", "đạt",
                       DAT if g1.get("passed") is True else KHONG_DAT,
                       {"passed": g1.get("passed")}))

    s2 = g2.get("summary", {})
    tong_nut_bc = s2.get("total_canonical_nodes")
    tong_nut_dem_lai = dem_nut_chuan()
    ok2 = (g2.get("passed") is True and s2.get("canonical_anchors_missing") == 0
           and tong_nut_bc == tong_nut_dem_lai
           and s2.get("unwrapped_tables_count") == 0 and s2.get("external_resource_violations") == 0
           and s2.get("absolute_asset_violations") == 0)
    kq.append(tieu_chi("C3", "Gate 2 neo mã chuẩn, khung bảng, offline",
                       "100% neo; 0 bảng thiếu khung; 0 tài nguyên ngoài",
                       DAT if ok2 else KHONG_DAT,
                       {"tong_ma_chuan_bao_cao": tong_nut_bc,
                        "tong_ma_chuan_dem_lai": tong_nut_dem_lai,
                        "neo_thieu": s2.get("canonical_anchors_missing"),
                        "bang_thieu_khung": s2.get("unwrapped_tables_count"),
                        "tai_nguyen_ngoai": s2.get("external_resource_violations"),
                        "duong_dan_tuyet_doi": s2.get("absolute_asset_violations")}))

    s3 = g3.get("summary", {})
    ok3 = (g3.get("passed") is True and s3.get("gold_set_failed") == 0
           and s3.get("gold_set_passed") == s3.get("gold_set_total")
           and s3.get("orphan_mentions_count") == 0 and s3.get("orphan_targets_count") == 0
           and s3.get("backlink_inconsistencies_count") == 0
           and s3.get("mutation_tests_caught") == s3.get("mutation_tests_total"))
    kq.append(tieu_chi("C4", "Gate 3 ca vàng", "100% ca đạt; 0 ca mồ côi",
                       DAT if ok3 else KHONG_DAT,
                       {k: s3.get(k) for k in ("gold_set_total", "gold_set_passed", "gold_set_failed",
                                               "orphan_mentions_count", "orphan_targets_count",
                                               "mutation_tests_total", "mutation_tests_caught",
                                               "total_citations_detected", "validated_edges_count")}))

    s4 = g4.get("summary", {})
    graph = doc_json(ROOT / "data" / "citations" / "citation_graph.json")
    so_canh_that = len(graph.get("edges", []))
    ok4 = (g4.get("passed") is True and s4.get("graph_roundtrip_failed") == 0
           and s4.get("graph_roundtrip_passed") == s4.get("graph_edges_total")
           and s4.get("graph_edges_total") == so_canh_that
           and s4.get("broken_links_count") == 0 and s4.get("forbidden_a_violations_count") == 0)
    kq.append(tieu_chi("C5", "Gate 4 liên kết hai chiều", "100% trên toàn bộ cạnh; 0 liên kết hỏng",
                       DAT if ok4 else KHONG_DAT,
                       {"canh_trong_do_thi_dem_lai": so_canh_that,
                        "canh_bao_cao": s4.get("graph_edges_total"),
                        "canh_dat": s4.get("graph_roundtrip_passed"),
                        "canh_khong_dat": s4.get("graph_roundtrip_failed"),
                        "lien_ket_da_kiem": s4.get("total_links_checked"),
                        "lien_ket_hong": s4.get("broken_links_count"),
                        "the_a_cam": s4.get("forbidden_a_violations_count")}))
    return kq


# ------------------------------------------------------------------ C10

def anh_san_pham() -> dict[str, str]:
    """Mã băm sản phẩm dựng (JSON bỏ dấu thời gian; Markdown, JS, HTML giữ nguyên byte)."""
    out: dict[str, str] = {}
    for p in sorted((ROOT / "data" / "documents").glob("*.json")) + \
            sorted((ROOT / "data" / "citations").glob("*.json")) + \
            [ROOT / "data" / "reports" / "unresolved_docs.json"]:
        if p.exists():
            out[p.relative_to(ROOT).as_posix()] = bam(json.dumps(bo_dau_thoi_gian(doc_json(p)),
                                                                 sort_keys=True, ensure_ascii=False).encode())
    for p in sorted((ROOT / "docs" / "luat-dau-tu").glob("*.md")) + [ROOT / "docs" / "js" / "search_index.js"] + \
            sorted((ROOT / "site" / "luat-dau-tu").glob("*.html")):
        if p.exists():
            out[p.relative_to(ROOT).as_posix()] = bam(p.read_bytes())
    return out


# ------------------------------------------------------------------ C6, C7

def chay_pytest(lan: int, thu_muc_tam: Path, giu_lai: Path | None = None) -> dict:
    """Một lần pytest. `giu_lai`: thư mục chép junit-c6-<lần>.xml để còn bằng chứng khi hỏng (L5 lần 8).
    --basetemp riêng mỗi lần: pytest không dọn thư mục chung pytest-current (WinError 5 trên máy anh)."""
    xml = thu_muc_tam / f"junit-{lan}.xml"
    rc, out, giay = chay([PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider",
                          f"--basetemp={thu_muc_tam / f'pt-{lan}'}", f"--junitxml={xml}"], timeout=3600)
    if not xml.exists():
        raise KhongChayDuoc(f"pytest không sinh {xml.name}: {out[-800:]}")
    if giu_lai is not None:
        giu_lai.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(xml, giu_lai / f"junit-c6-{lan}.xml")
    goc = ET.parse(xml).getroot()
    suites = [goc] if goc.tag == "testsuite" else list(goc.iter("testsuite"))
    ket_qua: dict[str, str] = {}
    bo_qua: dict[str, str] = {}
    chi_tiet_loi: dict[str, str] = {}
    for tc in goc.iter("testcase"):
        ten = f"{tc.get('classname')}::{tc.get('name')}"
        loi = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
        if loi is not None:
            chi_tiet_loi[ten] = ((loi.get("message") or "") + "\n" + (loi.text or ""))[-1500:]
        if tc.find("failure") is not None:
            ket_qua[ten] = "failed"
        elif tc.find("error") is not None:
            ket_qua[ten] = "error"
        elif tc.find("skipped") is not None:
            ket_qua[ten] = "skipped"
            bo_qua[ten] = (tc.find("skipped").get("message") or "")[:200]
        else:
            ket_qua[ten] = "passed"
    dem = {k: sum(int(s.get(k, 0)) for s in suites) for k in ("tests", "failures", "errors", "skipped")}
    return {"lan": lan, "ma_thoat": rc, "giay": giay, **dem,
            "khong_dat": sorted(t for t, v in ket_qua.items() if v in ("failed", "error")),
            "bo_qua": bo_qua, "chi_tiet_loi": chi_tiet_loi, "_ket_qua": ket_qua}


def chay_node() -> dict:
    tep = sorted((ROOT / "tests").glob("*.js"))
    kq = {}
    for t in tep:
        rc, out, giay = chay(["node", str(t)], timeout=900)
        kq[t.name] = {"ma_thoat": rc, "giay": giay, "cuoi": out.strip().splitlines()[-1:] if out.strip() else []}
    return kq


# ------------------------------------------------------------------ C8, C9

def tai_ca_vang() -> list[dict]:
    return doc_json(ROOT / "tests" / "gold_set_citations.json")


def la_ca_trong_bang(ca: dict) -> bool:
    """Ca trong ô bảng mang trường "o_bang" (block, row, col, cell_block); source_node là nút chứa bảng."""
    o = ca.get("o_bang")
    return isinstance(o, dict) and all(isinstance(o.get(k), int) for k in ("block", "row", "col", "cell_block"))


def kiem_ca_vang(moc: str) -> dict:
    ca = tai_ca_vang()
    goc = json.loads(git("show", f"{moc}:tests/gold_set_citations.json"))
    theo_id = {c.get("id"): c for c in ca}
    # Ca gốc được khác bản mốc chỉ khi có trong tests/gold_set_sua_doi.json, khớp đúng mã băm mới,
    # và viện một ngoại lệ ĐÃ DUYỆT (cột Người duyệt không còn "chờ") ở QUY-TAC.md mục 4.
    duyet = {h["ma"] for h in ngoai_le_da_duyet() if h["da_duyet"]}
    p_sua = ROOT / "tests" / "gold_set_sua_doi.json"
    so_sua = doc_json(p_sua)["ca"] if p_sua.exists() else []

    def bam_ca(c):
        return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def chuoi_da_duyet(ma: str, tu: str, den: str) -> bool:
        # Một ca có thể sửa nhiều lần: mỗi dòng sửa phải nối đúng mã băm dòng trước và viện ngoại lệ đã duyệt.
        h, buoc = tu, 0
        for x in so_sua:
            if x.get("id") != ma or x.get("sha256_cu") != h:
                continue
            if x.get("ngoai_le") not in duyet:
                return False
            h, buoc = x.get("sha256_moi"), buoc + 1
        return buoc > 0 and h == den
    mat_hoac_doi, sua_da_duyet = [], []
    for c in goc:
        moi = theo_id.get(c.get("id"))
        if moi == c:
            continue
        if moi is not None and chuoi_da_duyet(c.get("id"), bam_ca(c), bam_ca(moi)):
            sua_da_duyet.append(c.get("id"))
        else:
            mat_hoac_doi.append(c.get("id"))
    ndcp = [c for c in ca if "NĐ-CP" in (c.get("span") or c.get("mention_text") or "")]
    ndcp_nd96 = [c for c in ndcp if c.get("expected_status") == "VALIDATED"
                 and any(str(t).startswith("ND96-2026-CP") for t in c.get("expected_targets") or [])]
    ndcp_ngoai = [c for c in ndcp if c.get("expected_status") == "UNRESOLVED"]
    tt55 = [c for c in ca if c.get("source_doc") == "TT55-2026-BTC"]
    bang = [c for c in ca if la_ca_trong_bang(c)]
    ok = (len(ndcp) >= 10 and len(ndcp_nd96) >= 6 and len(ndcp_ngoai) >= 2 and len(tt55) >= 40
          and len(bang) >= 5 and not mat_hoac_doi and len(goc) == 133)
    return {"ok": ok, "tong_ca": len(ca), "ca_goc": len(goc), "ca_goc_mat_hoac_doi": mat_hoac_doi,
            "ca_goc_sua_theo_ngoai_le": len(sua_da_duyet),
            "ca_ndcp": len(ndcp), "ca_ndcp_tro_nd96": len(ndcp_nd96), "ca_ndcp_ngoai_kho": len(ndcp_ngoai),
            "ca_nguon_tt55": len(tt55), "ca_trong_o_bang": len(bang),
            "_ids_ndcp_nd96": [c.get("id") for c in ndcp_nd96]}


def kiem_do_nhay_ndcp(ids_ndcp_nd96: list[str]) -> dict:
    """C9: bỏ chữ Đ trong biểu thức số hiệu ở bản sao tạm, chạy lại máy dẫn chiếu, các ca NĐ-CP phải hỏng."""
    if not ids_ndcp_nd96:
        return {"ok": False, "ly_do": "không có ca NĐ-CP trỏ NĐ 96 để thử"}
    tam = Path(tempfile.mkdtemp(prefix="kiem-cong-c9-"))
    try:
        for ten in ("scripts", "tests", "data"):
            shutil.copytree(ROOT / ten, tam / ten, ignore=shutil.ignore_patterns("__pycache__"))
        for ten in ("PROJECT.md", "mkdocs.yml"):
            if (ROOT / ten).exists():
                shutil.copy2(ROOT / ten, tam / ten)
        so_cho = 0
        for rel in ("scripts/citation_engine.py", "data/config/citation_rules.json"):
            p = tam / rel
            s = p.read_text(encoding="utf-8")
            s2, n = re.subn(r"A-Z0-9Đ", "A-Z0-9", s)
            so_cho += n
            p.write_text(s2, encoding="utf-8")
        if so_cho == 0:
            return {"ok": False, "ly_do": "không tìm thấy chỗ 'A-Z0-9Đ' để gây đột biến"}
        rc, out, _ = chay([PY, "scripts/citation_engine.py", "--all"], cwd=tam, timeout=900)
        if rc != 0:
            return {"ok": False, "ly_do": f"máy dẫn chiếu đột biến không chạy được: {out[-400:]}"}
        ma = (
            "import json,sys\n"
            "sys.path.insert(0,'tests')\n"
            "import test_citation_cases as t\n"
            "ids=set(json.loads(sys.argv[1]))\n"
            "gold=[c for c in json.load(open('tests/gold_set_citations.json',encoding='utf-8')) if c.get('id') in ids]\n"
            "cit=json.load(open('data/citations/citations.json',encoding='utf-8'))\n"
            "cit=cit['citations'] if isinstance(cit,dict) else cit\n"
            "ok,loi=t.TestGoldSetVerification()._evaluate_cases(gold,cit)\n"
            "print(json.dumps({'dat':ok,'hong':[l.split(':')[0] for l in loi]}))\n"
        )
        rc, out, _ = chay([PY, "-c", ma, json.dumps(ids_ndcp_nd96)], cwd=tam, timeout=900)
        if rc != 0:
            return {"ok": False, "ly_do": f"không chấm được ca: {out[-400:]}"}
        kq = json.loads(out.strip().splitlines()[-1])
        hong = sorted(set(kq["hong"]))
        return {"ok": len(hong) == len(ids_ndcp_nd96), "so_cho_dot_bien": so_cho, "ca_thu": len(ids_ndcp_nd96),
                "ca_hong_khi_dot_bien": len(hong), "ti_le_hong": round(len(hong) / len(ids_ndcp_nd96), 3),
                "ca_khong_bat_duoc": sorted(set(ids_ndcp_nd96) - set(hong))}
    finally:
        shutil.rmtree(tam, ignore_errors=True)


# ------------------------------------------------------------------ C11

RE_SKIP = re.compile(r"pytest\.skip\(|@pytest\.mark\.(skip|skipif|xfail)|pytest\.xfail\(|\b(it|describe|test)\.skip\(|\bxit\(|\bxdescribe\(")
RE_TAT = re.compile(r"#\s*noqa|#\s*type:\s*ignore|pragma:\s*no cover|eslint-disable|@ts-ignore|istanbul ignore")
RE_DO_DANG = re.compile(r"\bTODO\b|\bFIXME\b|NotImplementedError|except[^:\n]*:\s*pass\b")
RE_ASSERT_PY = re.compile(r"^\s*assert\b|pytest\.raises\(|\.assert\w*\(|self\.fail\(", re.M)
RE_ASSERT_JS = re.compile(r"\bassert(\.\w+)?\s*\(")
RE_TEST_PY = re.compile(r"^\s*def (test_\w+)", re.M)
NOI_DUOC_BO_QUA = {"tests/browser_helper.py"}  # chỗ duy nhất được gọi pytest.skip (không có trình duyệt)


def ngoai_le_da_duyet() -> list[dict]:
    s = (ROOT / "QUY-TAC.md").read_text(encoding="utf-8")
    m = re.search(r"## 4\..*?\n(.*?)(\n## |\Z)", s, re.S)
    hang = []
    for dong in (m.group(1) if m else "").splitlines():
        o = [x.strip() for x in dong.strip().strip("|").split("|")]
        if len(o) >= 7 and o[0] and not o[0].startswith("Mã") and not set(o[0]) <= set("-: "):
            hang.append({"ma": o[0], "tep": o[1], "nguoi_duyet": o[5],
                         "da_duyet": bool(o[5]) and "chờ" not in o[5].lower()})
    return hang


def kiem_san(moc: str) -> dict:
    ngoai_le = ngoai_le_da_duyet()

    def duoc_mien(tep: str) -> str | None:
        for h in ngoai_le:
            if h["da_duyet"] and tep in h["tep"]:
                return h["ma"]
        return None

    vi_pham, canh_bao, mien = [], [], []

    def ghi(loai, tep, chi_tiet):
        m = duoc_mien(tep)
        (mien if m else vi_pham).append({"loai": loai, "tep": tep, "chi_tiet": chi_tiet[:160],
                                         **({"ngoai_le": m} if m else {})})

    # 1) tệp kiểm thử bị xóa; số kiểm thử và số câu kiểm tra không được giảm
    tep_moc = [t for t in git("ls-tree", "-r", "--name-only", moc, "tests/").splitlines() if t]
    for t in tep_moc:
        p = ROOT / t
        if not p.exists():
            ghi("xoa-tep-kiem-thu", t, "tệp kiểm thử bị xóa")
            continue
        cu = git("show", f"{moc}:{t}")
        moi = p.read_text(encoding="utf-8", errors="replace")
        if t.endswith(".py"):
            cu_ham, moi_ham = set(RE_TEST_PY.findall(cu)), set(RE_TEST_PY.findall(moi))
            if cu_ham - moi_ham:
                ghi("mat-ham-kiem-thu", t, f"mất: {sorted(cu_ham - moi_ham)}")
            a_cu, a_moi = len(RE_ASSERT_PY.findall(cu)), len(RE_ASSERT_PY.findall(moi))
        elif t.endswith(".js"):
            a_cu, a_moi = len(RE_ASSERT_JS.findall(cu)), len(RE_ASSERT_JS.findall(moi))
        else:
            continue
        if a_moi < a_cu:
            ghi("giam-cau-kiem-tra", t, f"{a_cu} → {a_moi}")
        # Câu kiểm tra bị sửa hoặc bỏ (K1, M5): dòng kiểm tra của bản mốc phải còn nguyên văn
        re_cau = RE_ASSERT_PY if t.endswith(".py") else RE_ASSERT_JS
        dong_moi = {d.strip() for d in moi.splitlines()}
        for d in cu.splitlines():
            if re_cau.search(d) and d.strip() and d.strip() not in dong_moi:
                ghi("doi-cau-kiem-tra", t, d.strip())

    # 2) dòng thêm mới: bỏ qua, tắt kiểm tra, mã dở
    diff = git("diff", "--unified=0", "--no-color", moc, "--", "scripts", "tests", "docs/js", "mkdocs.yml")
    tep_hien = ""
    them: list[tuple[str, str]] = []
    for dong in diff.splitlines():
        if dong.startswith("+++ "):
            tep_hien = dong[6:] if dong.startswith("+++ b/") else ""
        elif dong.startswith("+") and not dong.startswith("+++") and tep_hien:
            them.append((tep_hien, dong[1:]))
    chua_theo_doi = [t for t in git("ls-files", "--others", "--exclude-standard",
                                    "scripts", "tests", "docs/js").splitlines() if t]
    for t in chua_theo_doi:
        canh_bao.append({"loai": "tep-chua-luu-git", "tep": t})
        for d in (ROOT / t).read_text(encoding="utf-8", errors="replace").splitlines():
            them.append((t, d))
    for tep, d in them:
        if tep == "scripts/kiem_cong.py":  # chính máy kiểm chứa các mẫu tìm kiếm
            continue
        if tep.startswith("tests/") and RE_SKIP.search(d) and tep not in NOI_DUOC_BO_QUA:
            ghi("them-bo-qua", tep, d.strip())
        if RE_TAT.search(d):
            ghi("tat-kiem-tra", tep, d.strip())
        if RE_DO_DANG.search(d):
            ghi("ma-do-dang", tep, d.strip())

    # 3) bảng ngưỡng của QUY-TAC.md không được mất dòng nào so với mốc quy tắc
    try:
        qt_cu = git("show", "quy-tac-gd1:QUY-TAC.md")
        def hang_c(s):
            return {m.group(1): m.group(0) for m in re.finditer(r"^\| (C\d+|H\d+) \|.*$", s, re.M)}
        cu, moi = hang_c(qt_cu), hang_c((ROOT / "QUY-TAC.md").read_text(encoding="utf-8"))
        for ma in cu:
            if ma not in moi:
                vi_pham.append({"loai": "xoa-tieu-chi", "tep": "QUY-TAC.md", "chi_tiet": ma})
            elif cu[ma] != moi[ma]:
                canh_bao.append({"loai": "doi-tieu-chi-can-xem", "tep": "QUY-TAC.md", "chi_tiet": moi[ma][:160]})
    except KhongChayDuoc:
        canh_bao.append({"loai": "chua-co-moc-quy-tac", "tep": "QUY-TAC.md"})

    return {"ok": not vi_pham, "vi_pham": vi_pham, "duoc_mien_theo_ngoai_le": mien,
            "canh_bao": canh_bao, "ngoai_le": ngoai_le}


# ------------------------------------------------------------------ H1

def kiem_tay() -> dict:
    p = ROOT / "kiem-tay" / "gd1-30-lien-ket.json"
    if not p.exists():
        return {"ket_qua": CHUA_KIEM, "ly_do": f"chưa có {p.relative_to(ROOT).as_posix()}"}
    d = doc_json(p)
    ds = d.get("ket_qua", [])
    sai = [x for x in ds if not x.get("dung")]
    ok = len(ds) == 30 and not sai
    return {"ket_qua": DAT if ok else KHONG_DAT, "so_lien_ket": len(ds), "so_sai": len(sai),
            "nguoi_kiem": d.get("nguoi_kiem"), "ngay": d.get("ngay")}


# ------------------------------------------------------------------ GĐ2a (QUY-TAC.md mục 3a)

GIAI_DOAN = ("1", "2a", "2b")
MOC_GD2A = "cong-gd1-dat"
# Công cụ mới của GĐ2a → tệp kiểm thử đột biến. Công cụ mới trong scripts/ không có ở đây thì A6 không đạt.
CONG_CU_MOI = {
    "scripts/kiem_bundle.py": "tests/test_kiem_bundle.py",
    "scripts/kiem_bao_mat.py": "tests/test_kiem_bao_mat.py",
    "scripts/sinh_tinh_trang.py": "tests/test_sinh_tinh_trang.py",
    "docs/js/legal_ai.js": "tests/test_canh_bao_ai.js",
    "scripts/kiem_cong.py": "tests/test_kiem_cong_gd.py",
    # L4a
    "scripts/thu_vien.py": "tests/test_ma_k1.py",
    "scripts/doi_ma.py": "tests/test_doi_ma.py",
    "scripts/sinh_registry.py": "tests/test_sinh_registry.py",
    "tests/thu_vien_tam.py": "tests/test_doi_ma.py",
    # L4b
    "scripts/hieu_luc.py": "tests/test_hieu_luc_tai_ngay.py",
    # L6a
    "scripts/so_tu_dong.py": "tests/test_so_tu_dong.py",
    "scripts/ingest.py": "tests/test_nap_nhom_2_3.py",
    # Chuyển tệp thô
    "scripts/chuyen_doi_tep.py": "tests/test_chuyen_doi_tep.py",
    # L6c
    "scripts/tra_cuu.py": "tests/test_tra_cuu.py",
    "scripts/kiem_phieu.py": "tests/test_kiem_phieu.py",
    # Đ4 (rà soát 08/11/2026)
    "scripts/tim_dieu.py": "tests/test_tim_dieu.py",
    # L6d phần 2 (A3 ý 1, 3, 7)
    "scripts/render_a3.py": "tests/test_trang_a3.py",
    # Đ3 (rà soát 08/11/2026): thước đo Điều đích lọt ngữ cảnh, cổng GĐ2b B8
    "scripts/do_dieu_dich.py": "tests/test_do_dieu_dich.py",
}
TEP_CA_A4 = "tests/ca_tai_ngay_a4.json"
TEP_KHOA_A4 = "tests/ca_tai_ngay_a4_khoa.json"
# Ca A4 viết mù theo thẻ thư viện tại mốc cong-gd2a-dat; từ PĐX-2026-018 (đợt T1) thẻ thư viện đổi nên A4 đọc bản chụp này
# (anh Dũng chọn 27/10/2026). Mã băm từng thẻ khóa ở MANIFEST-SHA256.txt.
THU_MUC_THE_A4 = "tests/the_gd2a"
# Ca B3 (GĐ2b) viết mù trên bản chụp thẻ và bảng sửa đổi ngày 03/11/2026; mã băm từng tệp khóa ở MANIFEST-SHA256.txt.
TEP_CA_B3 = "tests/ca_tai_ngay_b3.json"
TEP_KHOA_B3 = "tests/ca_tai_ngay_b3_khoa.json"
THU_MUC_BAN_CHUP_B3 = "tests/the_gd2b_b3"
RE_TEN_DOT_BIEN = re.compile(r"dot_bien|đột biến", re.I)


def nap_cong_cu(ten: str):
    """Nạp công cụ cùng thư mục với máy kiểm này (không nạp từ cây đang kiểm, không ghi gì vào cây đó)."""
    tm = str(Path(__file__).resolve().parent)
    if tm not in sys.path:
        sys.path.insert(0, tm)
    return __import__(ten)


def duong_ra_mac_dinh(gd: str) -> Path:
    return ROOT / "data" / "reports" / f"cong_gd{gd}.json"


def ket_luan(tc: list[dict]) -> bool:
    """Phần máy đạt khi mọi tiêu chí máy (C…, A…, B…) ĐẠT; CHƯA KIỂM là chưa đạt. H… là kiểm tay."""
    may = [x for x in tc if x["ma"][0] in "CAB"]
    return bool(may) and all(x["ket_qua"] == DAT for x in may)


def thu_tu(x: dict):
    return ({"C": 0, "H": 1, "A": 2, "B": 3}.get(x["ma"][0], 4), int(x["ma"][1:]))


def a1_gd1_doc_thu_vien(tc: list[dict], goc: Path = ROOT) -> dict:
    """A1: C1–C11 đạt VÀ đường ống đọc tệp gốc từ thư viện: ingest_rules.json có khóa thu_vien.duong_dan; mỗi văn bản
    trong metadata.json có data/documents/<doc_id>.json ghi nguon_tep.nguon == "thu_vien" và sha256 khớp metadata."""
    c = {x["ma"]: x["ket_qua"] for x in tc if x["ma"].startswith("C")}
    can = [f"C{i}" for i in range(1, 12)]
    chua_dat = [m for m in can if c.get(m) != DAT]
    try:
        quy = doc_json(goc / "data" / "config" / "ingest_rules.json")
    except (OSError, ValueError):
        quy = {}
    tv = quy.get("thu_vien") if isinstance(quy, dict) else None
    thu_vien = isinstance(tv, dict) and bool(tv.get("duong_dan"))
    try:
        meta = doc_json(goc / "data" / "config" / "metadata.json")
    except (OSError, ValueError):
        meta = {}
    van_ban_khong_tu_thu_vien, thieu_tep = [], []
    for did, m in (meta.items() if isinstance(meta, dict) else []):
        try:
            d = doc_json(goc / "data" / "documents" / f"{did}.json")
        except (OSError, ValueError):
            thieu_tep.append(did)
            continue
        nt = d.get("nguon_tep") or {}
        if nt.get("nguon") != "thu_vien" or nt.get("sha256") != m.get("sha256") or nt.get("cac_phan") != m.get("tep_doc"):
            van_ban_khong_tu_thu_vien.append(did)
    bc = {"c1_c11_chua_dat": chua_dat, "khoa_thu_vien": thu_vien, "so_van_ban": len(meta),
          "van_ban_khong_tu_thu_vien": van_ban_khong_tu_thu_vien, "thieu_canonical_json": thieu_tep}
    if chua_dat:
        kq = KHONG_DAT
    elif not thu_vien:
        kq, bc["ly_do"] = CHUA_KIEM, "ingest_rules.json chưa có khóa thu_vien.duong_dan (đường ống chưa đọc thư viện)"
    elif not meta or thieu_tep:
        kq, bc["ly_do"] = CHUA_KIEM, "thiếu metadata.json hoặc data/documents/*.json — chạy build_all.py --clean"
    elif van_ban_khong_tu_thu_vien:
        kq, bc["ly_do"] = KHONG_DAT, "canonical JSON không ghi nguồn thư viện hoặc sha256 lệch metadata"
    else:
        kq = DAT
    return tieu_chi("A1", "C1–C11 của GĐ1 vẫn đạt khi đọc văn bản từ thư viện",
                    "C1–C11 đạt; khóa thu_vien; mọi canonical JSON ghi nguồn thư viện, sha256 khớp", kq, bc)


def kiem_thu_dot_bien_dat(ket_qua_py: list[dict], tep_test: str) -> dict:
    """Các kiểm thử tên có 'dot_bien' của một tệp kiểm thử: số ca và ca không đạt qua mọi lần chạy pytest."""
    mod = tep_test[len("tests/"):-3]
    cua_tep = [{t: v for t, v in kq.items() if mod in t.split("::")[0].split(".") and RE_TEN_DOT_BIEN.search(t)}
               for kq in ket_qua_py]
    so = [len(x) for x in cua_tep]
    hong = sorted({t for x in cua_tep for t, v in x.items() if v != "passed"})
    return {"tep": tep_test, "so_ca_dot_bien_moi_lan": so, "khong_dat": hong,
            "ok": bool(so) and min(so) > 0 and not hong}


def a2_registry_khop_the(ket_qua_py: list[dict], goc: Path = ROOT) -> dict:
    """A2: registry.json, metadata.json bằng đúng bản sinh từ thẻ thư viện (sinh_registry.py --kiem) và các ca đột biến
    của tests/test_sinh_registry.py đạt ở mọi lần chạy."""
    ten, nguong = "registry.json, metadata.json khớp thẻ văn bản", "100% khớp; kiểm thử đột biến bị bắt"
    sr = nap_cong_cu("sinh_registry")
    try:
        bc = sr.kiem(goc / "data" / "config")
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi("A2", ten, nguong, KHONG_DAT, {"ly_do": f"sinh_registry.kiem lỗi: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_sinh_registry.py")
    kq = DAT if bc.get("khop") and db["ok"] else KHONG_DAT
    return tieu_chi("A2", ten, nguong, kq, {"sinh_registry": bc, "dot_bien": db})


def a3_the_van_ban(goc: Path = ROOT) -> dict:
    """A3: mỗi văn bản trong kho ngữ liệu có thẻ đủ trường, sha256 trong thẻ khớp tệp gốc, bac_nguon ghi theo nguồn
    đã đối chiếu (nguon_tep nêu việc đối chiếu)."""
    ten, nguong = "Thẻ văn bản đủ trường, sha256 khớp tệp, bac_nguon theo nguồn đã đối chiếu", "mọi văn bản trong kho ngữ liệu"
    tv = nap_cong_cu("thu_vien")
    try:
        meta = doc_json(goc / "data" / "config" / "metadata.json")
        cac_the = tv.doc_tat_ca_the(tv.doc_quy_tac(goc / "data" / "config" / "ingest_rules.json"))
    except Exception as exc:
        return tieu_chi("A3", ten, nguong, KHONG_DAT, {"ly_do": str(exc)})
    chi_tiet, loi = {}, []
    for did in meta:
        the = cac_the.get(did)
        if not the:
            loi.append(f"{did}: không có thẻ")
            continue
        d: dict = {"thieu_truong": tv.kiem_the(the)}
        tep = tv.tep_mang_sha256(the)
        d["co_tep_goc"] = tep is not None
        d["sha256_khop"] = tep is not None and sha256_tep(tep) == str(the.get("sha256", "")).lower()
        thu_muc = Path(the["_tep"]).parent
        d["cac_phan_lech"] = [ten for ten, bam in tv.bam_cac_phan(the).items()
                              if not (thu_muc / ten).is_file() or sha256_tep(thu_muc / ten) != bam.lower()]
        d["bac_nguon"] = str(the.get("bac_nguon", ""))
        d["da_doi_chieu"] = "đối chiếu" in str(the.get("nguon_tep", "")).lower()
        d["ngay_kiem_tra"] = str(the.get("ngay_kiem_tra", ""))
        if d["thieu_truong"]:
            loi.append(f"{did}: thẻ sai {d['thieu_truong']}")
        if not d["sha256_khop"]:
            loi.append(f"{did}: sha256 không khớp tệp gốc")
        if d["cac_phan_lech"]:
            loi.append(f"{did}: sha256_cac_phan không khớp {d['cac_phan_lech']}")
        if d["bac_nguon"] not in {str(i) for i in range(1, 8)}:
            loi.append(f"{did}: bac_nguon {d['bac_nguon']!r} không hợp lệ")
        if not d["da_doi_chieu"]:
            loi.append(f"{did}: nguon_tep không ghi việc đối chiếu")
        if not d["ngay_kiem_tra"]:
            loi.append(f"{did}: thiếu ngay_kiem_tra")
        chi_tiet[did] = d
    kq = DAT if meta and not loi else KHONG_DAT
    return tieu_chi("A3", ten, nguong, kq, {"so_van_ban": len(meta), "van_ban": chi_tiet, "loi": loi})


def sha256_tep(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def a_chua_lam(ma: str, ten: str, nguong: str, buoc: str) -> dict:
    return tieu_chi(ma, ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có máy kiểm — làm ở {buoc}"})


def kiem_ban_chup_the_a4(thu_muc: Path) -> list[str]:
    """So mọi thẻ trong bản chụp A4 với MANIFEST-SHA256.txt: thiếu, thừa hoặc lệch mã băm → lỗi."""
    manifest = thu_muc / "MANIFEST-SHA256.txt"
    if not manifest.is_file():
        return [f"không có {manifest}"]
    ky_vong = {}
    for dong in manifest.read_text(encoding="utf-8").splitlines():
        if dong.strip():
            bam, ten = dong.split(maxsplit=1)
            ky_vong[ten.strip()] = bam.lower()
    thuc = {p.relative_to(thu_muc).as_posix(): sha256_tep(p) for p in thu_muc.rglob("*.md") if p.name != "GHI-CHU.md"}
    loi = [f"thiếu {t}" for t in sorted(set(ky_vong) - set(thuc))]
    loi += [f"thừa {t}" for t in sorted(set(thuc) - set(ky_vong))]
    loi += [f"lệch mã băm {t}" for t in sorted(set(ky_vong) & set(thuc)) if ky_vong[t] != thuc[t]]
    return loi


def a4_tai_ngay(ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """A4: 20 ca "tại ngày X" cấp văn bản — tệp ca khớp mã băm đã khóa (có người duyệt), máy (scripts/hieu_luc.py) trả
    đúng mọi trường so sánh ở 20/20 ca; các ca đột biến của tests/test_hieu_luc_tai_ngay.py đạt mọi lần chạy."""
    ten = "20 ca \"tại ngày X\" cấp văn bản, viết mù, khóa băm trước lần chạy đầu"
    nguong = "20/20 đạt; khóa băm khớp, có người duyệt; kiểm thử đột biến bị bắt"
    ca, khoa = goc / TEP_CA_A4, goc / TEP_KHOA_A4
    if not ca.exists() or not khoa.exists():
        return tieu_chi("A4", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_CA_A4} hoặc {TEP_KHOA_A4}"})
    hl = nap_cong_cu("hieu_luc")
    tv = nap_cong_cu("thu_vien")
    try:
        ban_chup = goc / THU_MUC_THE_A4 if (goc / THU_MUC_THE_A4).is_dir() else ROOT / THU_MUC_THE_A4
        loi_chup = kiem_ban_chup_the_a4(ban_chup)
        if loi_chup:
            raise ValueError("bản chụp thẻ A4 lệch MANIFEST-SHA256.txt: " + "; ".join(loi_chup))
        cac_the = tv.doc_tat_ca_the(tv.doc_quy_tac(goc / "data" / "config" / "ingest_rules.json"), goc=ban_chup, them=[])
        bc = hl.kiem_ca(ca, khoa, cac_the)
    except Exception as exc:
        return tieu_chi("A4", ten, nguong, KHONG_DAT, {"ly_do": f"hieu_luc.kiem_ca lỗi: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_hieu_luc_tai_ngay.py") if ket_qua_py is not None else None
    ok = bc["dat"] and (db is None or db["ok"])
    gon = {k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi")}
    gon["ca_sai"] = [c for c in bc["ca"] if not c["dung"]]
    gon["dot_bien"] = db
    if not ok:
        gon["ly_do"] = "; ".join(bc["loi"]) or f"{bc['so_dat']}/{bc['so_ca']} ca đúng"
    return tieu_chi("A4", ten, nguong, DAT if ok else KHONG_DAT, gon)


def a5_bao_mat(goc: Path = ROOT, tu_cam: Path | None = None) -> dict:
    kbm = nap_cong_cu("kiem_bao_mat")
    try:
        bc = kbm.quet(goc, None, tu_cam, [goc.parent])
    except kbm.KhongChayDuoc as exc:
        return tieu_chi("A5", "kiem_bao_mat.py 0 vi phạm", "0 vi phạm, đã nạp danh sách từ cấm", KHONG_DAT,
                        {"ly_do": str(exc)})
    gon = {k: bc[k] for k in ("so_tep_da_quet", "tu_cam_da_nap", "so_tu_cam", "so_vi_pham", "theo_quy_tac", "canh_bao")}
    gon["vi_pham"] = bc["vi_pham"][:30]
    if bc["so_vi_pham"]:
        kq = KHONG_DAT
    elif not bc["tu_cam_da_nap"]:
        kq, gon["ly_do"] = CHUA_KIEM, "chưa nạp danh sách từ cấm (--tu-cam hoặc LEGAL_TU_CAM)"
    else:
        kq = DAT
    return tieu_chi("A5", "kiem_bao_mat.py 0 vi phạm", "0 vi phạm, đã nạp danh sách từ cấm", kq, gon)


def a6_kiem_thu_dot_bien(ket_qua_py: list[dict], js: dict, tep_moi: list[str], goc: Path = ROOT,
                         cong_cu: dict | None = None) -> dict:
    """Mỗi công cụ mới có tệp kiểm thử chứa ca đột biến, và mọi kiểm thử của tệp đó đạt ở mọi lần chạy."""
    cong_cu = CONG_CU_MOI if cong_cu is None else cong_cu
    chi_tiet, loi = {}, []
    for tool, test in sorted(cong_cu.items()):
        d: dict = {"kiem_thu": test}
        if not (goc / tool).exists():
            loi.append(f"thiếu công cụ {tool}")
        p = goc / test
        if not p.exists():
            loi.append(f"thiếu kiểm thử {test}")
            chi_tiet[tool] = d
            continue
        s = p.read_text(encoding="utf-8", errors="replace")
        if not RE_TEN_DOT_BIEN.search(s):
            loi.append(f"{test} không có ca đột biến")
        if test.endswith(".py"):
            mod = test[len("tests/"):-3]
            cua_tep = [{t: v for t, v in kq.items() if mod in t.split("::")[0].split(".")} for kq in ket_qua_py]
            so = [len(x) for x in cua_tep]
            hong = sorted({t for x in cua_tep for t, v in x.items() if v != "passed"})
            co_dot_bien = sum(1 for t in (cua_tep[0] if cua_tep else {}) if RE_TEN_DOT_BIEN.search(t))
            d.update({"so_kiem_thu_moi_lan": so, "khong_dat": hong, "so_ca_dot_bien": co_dot_bien})
            if not so or min(so) == 0:
                loi.append(f"{test} không chạy trong pytest")
            if hong:
                loi.append(f"{test} có kiểm thử không đạt: {hong[:5]}")
            if co_dot_bien == 0:
                loi.append(f"{test} không có kiểm thử đột biến nào chạy")
        else:
            r = js.get(Path(test).name)
            d["node"] = r
            if not r or r.get("ma_thoat") != 0:
                loi.append(f"{test} không đạt khi chạy node")
        chi_tiet[tool] = d
    chua_dang_ky = sorted(t for t in tep_moi if t.startswith("scripts/") and t.endswith(".py") and t not in cong_cu)
    if chua_dang_ky:
        loi.append("công cụ mới chưa đăng ký kiểm thử đột biến (CONG_CU_MOI): " + ", ".join(chua_dang_ky))
    return tieu_chi("A6", "Mỗi công cụ mới có kiểm thử đột biến", "mọi công cụ mới có kiểm thử đột biến, đạt mọi lần chạy",
                    KHONG_DAT if loi else DAT, {"cong_cu": chi_tiet, "tep_moi_tu_moc": tep_moi, "loi": loi})


def tep_moi_tu_moc(moc: str = MOC_GD2A) -> list[str]:
    try:
        them = git("diff", "--name-only", "--diff-filter=A", moc, "--", "scripts", "docs/js").splitlines()
    except KhongChayDuoc:
        return []
    chua = git("ls-files", "--others", "--exclude-standard", "scripts", "docs/js").splitlines()
    return sorted({t for t in them + chua if t})


def a7_bundle(bundle: Path | None, goc: Path = ROOT) -> dict:
    ten, nguong = "Bundle Git khớp cây làm việc", "kiem_bundle.py: KHỚP"
    if not bundle or not Path(bundle).exists():
        return tieu_chi("A7", ten, nguong, CHUA_KIEM, {"ly_do": f"không thấy bundle ({bundle or 'không chỉ định'})"})
    kb = nap_cong_cu("kiem_bundle")
    try:
        bc = kb.kiem(Path(bundle), goc)
    except kb.KhongChayDuoc as exc:
        return tieu_chi("A7", ten, nguong, KHONG_DAT, {"ly_do": str(exc)})
    return tieu_chi("A7", ten, nguong, DAT if bc["khop"] else KHONG_DAT,
                    {k: bc.get(k) for k in ("bundle", "commit_main", "loi", "tep_sua", "tep_thieu", "tep_thua", "moc_thieu")})


def a8_tinh_trang(kho: Path | None, so_theo_doi: Path | None, tinh_trang: Path, bundle: Path | None,
                  cong_them: list[Path], goc: Path = ROOT) -> dict:
    ten, nguong = "TINH-TRANG.md tự sinh, khớp nguồn", "sinh_tinh_trang.py --kiem: KHỚP"
    if not kho or not Path(kho).is_dir() or not so_theo_doi or not Path(so_theo_doi).is_file():
        return tieu_chi("A8", ten, nguong, CHUA_KIEM, {"ly_do": "không thấy kho hoặc sổ theo dõi",
                                                       "kho": str(kho), "so_theo_doi": str(so_theo_doi)})
    stt = nap_cong_cu("sinh_tinh_trang")
    try:
        moi = stt.sinh(Path(kho), Path(so_theo_doi), goc, cong_them, bundle)
    except stt.KhongChayDuoc as exc:
        return tieu_chi("A8", ten, nguong, KHONG_DAT, {"ly_do": str(exc)})
    if not Path(tinh_trang).exists():
        return tieu_chi("A8", ten, nguong, KHONG_DAT, {"ly_do": f"chưa có {tinh_trang}"})
    khop = stt.bo_dong_ngay(Path(tinh_trang).read_text(encoding="utf-8")) == stt.bo_dong_ngay(moi)
    return tieu_chi("A8", ten, nguong, DAT if khop else KHONG_DAT,
                    {"tep": str(tinh_trang), "khop": khop,
                     **({} if khop else {"ly_do": "trang cũ hoặc sửa tay — sinh lại bằng sinh_tinh_trang.py"})})


def tieu_chi_gd2a(tc: list[dict], ket_qua_py: list[dict], js: dict, a) -> list[dict]:
    return [
        a1_gd1_doc_thu_vien(tc),
        a2_registry_khop_the(ket_qua_py),
        a3_the_van_ban(),
        a4_tai_ngay(ket_qua_py),
        a5_bao_mat(ROOT, Path(a.tu_cam) if a.tu_cam else None),
        a6_kiem_thu_dot_bien(ket_qua_py, js, tep_moi_tu_moc()),
        a7_bundle(Path(a.bundle) if a.bundle else None),
        a8_tinh_trang(Path(a.kho) if a.kho else None, Path(a.so_theo_doi) if a.so_theo_doi else None,
                      Path(a.tinh_trang), Path(a.bundle) if a.bundle and Path(a.bundle).exists() else None,
                      [Path(x) for x in a.cong_them]),
    ]


# Khung cổng GĐ2b (QUY-TAC.md mục 3b, ke-hoach-L6.md mục 5): (mã, tiêu chí, ngưỡng, bước làm máy kiểm).
KHUNG_GD2B = (
    ("B0", "C1–C11, H1, A1–A8 vẫn đạt trên kho ngữ liệu mới", "đạt hết", "L6d"),
    ("B1", "Văn bản mới qua Gate 1–4; đếm máy hai cách khớp; mẫu người kiểm", "100%", "L6b"),
    ("B2", "Mã nút trong mọi sua-doi.yaml có thật; anh duyệt bảng", "100%", "L6c"),
    ("B3", "Ca tại ngày X cấp điều khoản, viết mù, khóa băm", "≥ 20 ca, đạt hết", "L6c"),
    ("B4", "Kiểm tay theo cặp, mẫu phân tầng", "tổng 60 liên kết; 0 sai", "L6d"),
    ("B5", "Kích thước chỉ mục, thời gian mở trang", "theo ngưỡng chốt ở L6b", "L6b"),
    ("B6", "tra_cuu.py, kiem_phieu.py có kiểm thử đột biến", "đạt mọi lần chạy", "L6c"),
    ("B7", "Câu mở 8, 9, 13, 14, 22, 23; A3 ý 1, 3, 7", "mỗi việc có kiểm thử", "L6d"),
    ("B8", "Điều đích lọt ngữ cảnh trên các bộ câu hỏi kiểm đã khóa",
     "tim_dieu.py: bộ cũ 25/25, bộ mới ≥ 80%, bộ ba 16/16, bộ bốn ≥ 13/16, bộ năm ≥ 13/14; trợ lý chat không tụt: "
     "bộ cũ ≥ 17/25, bộ mới ≥ 6/13, bộ ba ≥ 8/16, bộ bốn ≥ 6/16, bộ năm ≥ 7/14", "Đ3"),
)


NGUONG_CHI_MUC_BYTE = 10 * 1024 * 1024  # B5: anh Dũng chốt 01/11/2026
NGUONG_MO_TRANG_MS = 3000               # B5: trang nặng nhất mở ≤ 3 giây
SO_LAN_DO_TRANG = 5
MA_DO_TRANG = """import sys, json, statistics
from playwright.sync_api import sync_playwright
uri, n = sys.argv[1], int(sys.argv[2])
ms = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for _ in range(n):
        c = b.new_context()
        g = c.new_page()
        g.goto(uri, wait_until="load")
        ms.append(g.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd"))
        c.close()
    b.close()
print(json.dumps({"max_ms": max(ms), "trung_vi_ms": statistics.median(ms)}))
"""


def python_trinh_duyet() -> Path | None:
    """Python có Playwright: biến LEGAL_PORTAL_PYTHON, hoặc môi trường trình duyệt kiểm thử của dự án."""
    ung_vien = [os.environ.get("LEGAL_PORTAL_PYTHON") or "",
                str(Path(os.environ.get("LOCALAPPDATA", "")) / "he-thong-phap-ly-bds" / "trinh-duyet-venv"
                    / "Scripts" / "python.exe")]
    return next((Path(x) for x in ung_vien if x and Path(x).is_file()), None)


def do_mo_trang(trang: Path, so_lan: int = SO_LAN_DO_TRANG) -> dict:
    py = python_trinh_duyet()
    if py is None:
        raise KhongChayDuoc("không có Python kèm Playwright (đặt LEGAL_PORTAL_PYTHON)")
    kq = subprocess.run([str(py), "-I", "-c", MA_DO_TRANG, trang.as_uri(), str(so_lan)],
                        capture_output=True, text=True, timeout=300)
    if kq.returncode != 0:
        raise KhongChayDuoc(f"đo mở trang lỗi: {kq.stderr.strip()[-300:]}")
    return json.loads(kq.stdout.strip().splitlines()[-1])


def b5_chi_muc_mo_trang(goc: Path = ROOT, do=do_mo_trang) -> dict:
    ten, nguong = "Kích thước chỉ mục, thời gian mở trang", "chỉ mục ≤ 10 MB; trang nặng nhất mở ≤ 3 giây"
    site = goc / "site"
    chi_muc = [site / "search" / "search_index.json", site / "js" / "search_index.js"]
    thieu = [str(x.relative_to(goc)) for x in chi_muc if not x.is_file()]
    trang = sorted(site.glob("*/*.html"), key=lambda x: -x.stat().st_size)
    if thieu or not trang:
        return tieu_chi("B5", ten, nguong, KHONG_DAT, {"ly_do": f"thiếu chỉ mục hoặc trang: {thieu or 'không có trang'}"})
    kich_thuoc = {str(x.relative_to(goc)): x.stat().st_size for x in chi_muc}
    bc: dict = {"chi_muc_byte": kich_thuoc, "trang_nang_nhat": trang[0].name, "byte_trang_nang_nhat": trang[0].stat().st_size}
    ok_muc = max(kich_thuoc.values()) <= NGUONG_CHI_MUC_BYTE
    try:
        bc["mo_trang"] = do(trang[0])
    except KhongChayDuoc as exc:
        return tieu_chi("B5", ten, nguong, CHUA_KIEM, {**bc, "ly_do": str(exc)})
    ok_trang = bc["mo_trang"]["max_ms"] <= NGUONG_MO_TRANG_MS
    bc.update({"chi_muc_dat": ok_muc, "mo_trang_dat": ok_trang})
    return tieu_chi("B5", ten, nguong, DAT if ok_muc and ok_trang else KHONG_DAT, bc)


def b1_van_ban_moi(goc: Path = ROOT) -> dict:
    """Mọi văn bản trong kho ngữ liệu qua Gate 1–4; đếm hai cách (số khai ↔ số máy dựng) khớp; ghi nhận mẫu người kiểm."""
    ten, nguong = "Văn bản mới qua Gate 1–4; đếm máy hai cách khớp; mẫu người kiểm", "100%"
    rp = goc / "data" / "reports"
    try:
        g = [doc_json(rp / f"gate{i}_report.json") for i in (1, 2, 3, 4)]
        khai = doc_json(goc / "data" / "config" / "cau_truc_van_ban.json")["van_ban"]
    except FileNotFoundError as exc:
        return tieu_chi("B1", ten, nguong, KHONG_DAT, {"ly_do": f"thiếu {exc.filename}"})
    docs = g[0].get("documents", {})
    loi = [f"Gate {i + 1} không đạt" for i in range(4) if g[i].get("passed") is not True]
    khong_khop, chua_xac_nhan, chua_ghi_chu = [], [], []
    for ma in sorted(khai):
        d = docs.get(ma)
        if d is None:
            loi.append(f"{ma} không có trong báo cáo Gate 1")
            continue
        c = d.get("checks", {})
        if not d.get("passed") or c.get("structural_counts", {}).get("status") != "PASS":
            khong_khop.append(ma)
        if khai[ma].get("counts_verified_by_human") is not True or c.get("human_verification", {}).get("status") != "PASS":
            chua_xac_nhan.append(ma)
        if "ghi_chu_kiem_dem" not in khai[ma]:
            chua_ghi_chu.append(ma)
    if khong_khop:
        loi.append(f"đếm hai cách không khớp: {khong_khop}")
    if chua_xac_nhan:
        loi.append(f"chưa xác nhận kiểm đếm: {chua_xac_nhan}")
    # Văn bản cũ (GĐ1) được kiểm tay từ trước; chỉ văn bản L6b trở đi bắt buộc có ghi chú kiểm đếm.
    co_ghi_chu = sorted(set(khai) - set(chua_ghi_chu))
    nguoi_kiem_tay = [m for m in co_ghi_chu if "Chưa có mẫu người kiểm tay" not in khai[m]["ghi_chu_kiem_dem"]]
    return tieu_chi("B1", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_van_ban": len(khai), "so_van_ban_ghi_chu_kiem_dem": len(co_ghi_chu),
                     "dem_hai_cach_khop": len(khai) - len(khong_khop),
                     "mau_nguoi_kiem_tay": nguoi_kiem_tay or "chưa có — anh Dũng giao Claude tự kiểm (01/11/2026)",
                     "loi": loi})


RE_NUT_SUA_DOI = re.compile(r'^\s*(?:-\s*)?nut(?:_moi)?:\s*"([^"]+)"', re.M)


def ma_nut_cua_van_ban(goc: Path) -> dict[str, set[str]]:
    """Mã nút có thật của từng văn bản trong kho ngữ liệu (data/documents/*.json)."""
    def di(o, tap):
        if isinstance(o, dict):
            if isinstance(o.get("id"), str):
                tap.add(o["id"])
            for v in o.values():
                di(v, tap)
        elif isinstance(o, list):
            for v in o:
                di(v, tap)
    ra: dict[str, set[str]] = {}
    for f in sorted((goc / "data" / "documents").glob("*.json")):
        tap: set[str] = set()
        di(doc_json(f), tap)
        ra[f.stem] = tap
    return ra


def b2_ma_nut_sua_doi(kho: Path | None, goc: Path = ROOT) -> dict:
    """Mọi mã nút trong sua-doi.yaml (cột nut, nut_moi) có thật trong kho ngữ liệu; bảng có người duyệt và số phiếu."""
    ten, nguong = "Mã nút trong mọi sua-doi.yaml có thật; anh duyệt bảng", "100%"
    if kho is None or not (kho / "van-ban-phap-luat").is_dir():
        return tieu_chi("B2", ten, nguong, CHUA_KIEM, {"ly_do": "không có kho (--kho)"})
    co = ma_nut_cua_van_ban(goc)
    bang = sorted((kho / "van-ban-phap-luat").glob("*/1-qppl/*/sua-doi.yaml"))
    so_nut, nut_sai, ngoai_kho, chua_duyet = 0, [], {}, []
    for f in bang:
        txt = f.read_text(encoding="utf-8")
        ten_bang = f.parent.name
        if not re.search(r'^nguoi_duyet:\s*"\S', txt, re.M) or not re.search(r'^so_phieu:\s*"\S', txt, re.M):
            chua_duyet.append(ten_bang)
        for ma in RE_NUT_SUA_DOI.findall(txt):
            so_nut += 1
            van_ban = ma.split("::")[0]
            if van_ban not in co:
                ngoai_kho.setdefault(van_ban, []).append(ma)
            elif ma not in co[van_ban]:
                nut_sai.append(f"{ten_bang}: {ma}")
    loi = []
    if not bang:
        loi.append("không có sua-doi.yaml nào")
    if nut_sai:
        loi.append(f"mã nút không có thật: {nut_sai}")
    if ngoai_kho:
        loi.append(f"văn bản chưa vào kho ngữ liệu: {sorted(ngoai_kho)}")
    if chua_duyet:
        loi.append(f"bảng thiếu người duyệt hoặc số phiếu: {chua_duyet}")
    return tieu_chi("B2", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_bang": len(bang), "so_ma_nut": so_nut, "nut_khong_co_that": nut_sai,
                     "van_ban_ngoai_kho_ngu_lieu": ngoai_kho, "bang_chua_duyet": chua_duyet, "loi": loi})


def kiem_ban_chup_b3(thu_muc: Path) -> list[str]:
    """So mọi tệp the/*.md, sua-doi/*.yaml của bản chụp B3 với MANIFEST-SHA256.txt: thiếu, thừa, lệch → lỗi."""
    manifest = thu_muc / "MANIFEST-SHA256.txt"
    if not manifest.is_file():
        return [f"không có {manifest}"]
    ky_vong = {}
    for dong in manifest.read_text(encoding="utf-8").splitlines():
        if dong.strip():
            bam, ten = dong.split(maxsplit=1)
            ky_vong[ten.strip().lstrip("*")] = bam.lower()
    thuc = {p.relative_to(thu_muc).as_posix(): sha256_tep(p)
            for p in [*sorted((thu_muc / "the").glob("*.md")), *sorted((thu_muc / "sua-doi").glob("*.yaml"))]}
    loi = [f"thiếu {t}" for t in sorted(set(ky_vong) - set(thuc))]
    loi += [f"thừa {t}" for t in sorted(set(thuc) - set(ky_vong))]
    loi += [f"lệch mã băm {t}" for t in sorted(set(ky_vong) & set(thuc)) if ky_vong[t] != thuc[t]]
    return loi


def b3_tai_ngay_dieu_khoan(ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """B3: ≥ 20 ca "tại ngày X" cấp điều khoản, nhiều ngày X — tệp ca và bản chụp khớp mã băm đã khóa (có người
    duyệt), máy (scripts/tra_cuu.py) trả đúng mọi trường so sánh ở mọi ca; ca đột biến của tests/test_tra_cuu.py
    đạt mọi lần chạy."""
    ten, nguong = "Ca tại ngày X cấp điều khoản, viết mù, khóa băm", "≥ 20 ca, đạt hết"
    ca, khoa, chup = goc / TEP_CA_B3, goc / TEP_KHOA_B3, goc / THU_MUC_BAN_CHUP_B3
    if not ca.exists() or not khoa.exists() or not chup.is_dir():
        return tieu_chi("B3", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_CA_B3}, {TEP_KHOA_B3} hoặc bản chụp"})
    tc_mod = nap_cong_cu("tra_cuu")
    try:
        loi_chup = kiem_ban_chup_b3(chup)
        k = json.loads(khoa.read_text(encoding="utf-8"))
        if sha256_tep(chup / "MANIFEST-SHA256.txt") != k.get("ban_chup_manifest_sha256"):
            loi_chup.append("MANIFEST-SHA256.txt khác mã băm đã khóa")
        if loi_chup:
            raise ValueError("bản chụp B3 lệch: " + "; ".join(loi_chup))
        _, hang, cac_the = tc_mod.doc_ban_chup(chup)
        cay = tc_mod.CayNut(goc / "data" / "documents")
        bc = tc_mod.kiem_ca(ca, khoa, cay, hang, cac_the)
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi("B3", ten, nguong, KHONG_DAT, {"ly_do": f"tra_cuu.kiem_ca lỗi: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_tra_cuu.py") if ket_qua_py is not None else None
    ok = bc["dat"] and (db is None or db["ok"])
    gon = {k: bc[k] for k in ("tep_ca", "sha256", "khoa_khop", "so_ca", "so_dat", "loi")}
    gon["so_ngay_x"] = len({c["ngay"] for c in bc["ca"] if "ngay" in c})
    gon["ca_sai"] = [c for c in bc["ca"] if not c["dung"]]
    gon["dot_bien"] = db
    if not ok:
        gon["ly_do"] = "; ".join(bc["loi"]) or f"{bc['so_dat']}/{bc['so_ca']} ca đúng"
    return tieu_chi("B3", ten, nguong, DAT if ok else KHONG_DAT, gon)


def b6_tra_cuu_kiem_phieu(ket_qua_py: list[dict] | None, goc: Path = ROOT) -> dict:
    """B6: tra_cuu.py, kiem_phieu.py có tệp kiểm thử có ca đột biến, đạt ở mọi lần chạy pytest của cổng."""
    ten, nguong = "tra_cuu.py, kiem_phieu.py có kiểm thử đột biến", "đạt mọi lần chạy"
    cap = (("scripts/tra_cuu.py", "tests/test_tra_cuu.py"), ("scripts/kiem_phieu.py", "tests/test_kiem_phieu.py"))
    loi = [f"thiếu {t}" for cc, kt in cap for t in (cc, kt) if not (goc / t).exists()]
    if ket_qua_py is None:
        return tieu_chi("B6", ten, nguong, CHUA_KIEM, {"ly_do": "không có kết quả pytest", "loi": loi})
    db = {kt: kiem_thu_dot_bien_dat(ket_qua_py, kt) for _, kt in cap}
    loi += [f"{kt}: ca đột biến không đạt hoặc không có" for kt, d in db.items() if not d["ok"]]
    return tieu_chi("B6", ten, nguong, KHONG_DAT if loi else DAT, {"dot_bien": db, "loi": loi})


def b0_nen_van_dat(tc_truoc: list[dict]) -> dict:
    """B0: C1–C11, H1, A1–A8 của cùng lượt chạy cổng đều ĐẠT trên kho ngữ liệu mới."""
    ten, nguong = "C1–C11, H1, A1–A8 vẫn đạt trên kho ngữ liệu mới", "đạt hết"
    can = [f"C{i}" for i in range(1, 12)] + ["H1"] + [f"A{i}" for i in range(1, 9)]
    theo_ma = {t["ma"]: t["ket_qua"] for t in tc_truoc}
    thieu = [m for m in can if m not in theo_ma]
    chua = {m: theo_ma[m] for m in can if m in theo_ma and theo_ma[m] != DAT}
    kq = DAT if not thieu and not chua else (CHUA_KIEM if thieu and not chua else KHONG_DAT)
    bc = {"thieu": thieu, "chua_dat": chua, "so_tieu_chi": len(can)}
    if kq == CHUA_KIEM:
        bc["ly_do"] = f"chưa có kết quả {', '.join(thieu)} trong lượt chạy này"
    return tieu_chi("B0", ten, nguong, kq, bc)


TEP_KIEM_TAY_B4 = "kiem-tay/gd2b-60-lien-ket.json"
SO_LIEN_KET_B4 = 60


def b4_kiem_tay(goc: Path = ROOT) -> dict:
    """B4: anh Dũng kiểm tay 60 liên kết chọn theo cặp văn bản (chon_lien_ket_kiem_tay.py --phan-tang lon-nho).
    Đạt khi đủ 60 dòng, 0 sai, và danh sách đã kiểm đúng bằng danh sách máy chọn lại trên dữ liệu hiện tại
    (cùng hạt giống): dữ liệu đổi sau khi kiểm thì phải kiểm lại các dòng đổi."""
    ten, nguong = "Kiểm tay theo cặp, mẫu phân tầng", f"tổng {SO_LIEN_KET_B4} liên kết; 0 sai"
    p = goc / TEP_KIEM_TAY_B4
    if not p.exists():
        return tieu_chi("B4", ten, nguong, CHUA_KIEM, {"ly_do": f"chưa có {TEP_KIEM_TAY_B4} (anh chưa kiểm tay)"})
    d = doc_json(p)
    ds = d.get("ket_qua", [])
    sai = [x.get("stt") for x in ds if x.get("dung") is not True]
    loi = []
    if len(ds) != SO_LIEN_KET_B4:
        loi.append(f"{len(ds)} dòng, cần {SO_LIEN_KET_B4}")
    if sai:
        loi.append(f"dòng sai hoặc chưa kiểm: {sai}")
    try:
        ck = nap_cong_cu("chon_lien_ket_kiem_tay")
        moi, tk = ck.chon(SO_LIEN_KET_B4, int(d["hat"]), "lon-nho")
        lech = sorted({(x["stt"], x["cite_id"]) for x in moi} ^ {(x.get("stt"), x.get("cite_id")) for x in ds})
        if lech:
            loi.append(f"danh sách đã kiểm khác danh sách máy chọn trên dữ liệu hiện tại: {lech[:6]}")
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        loi.append(f"không chọn lại được danh sách: {exc}")
        tk = {}
    return tieu_chi("B4", ten, nguong, KHONG_DAT if loi else DAT,
                    {"so_lien_ket": len(ds), "so_sai": len(sai), "nguoi_kiem": d.get("nguoi_kiem"),
                     "ngay": d.get("ngay"), "so_cap": tk.get("so_cap"), "loi": loi})


# B7: mỗi việc (câu mở, ý A3) → các kiểm thử phải có và đạt ở mọi lần chạy pytest của cổng.
# Mỗi mục: (tệp kiểm thử, đoạn tên kiểm thử). Việc chưa làm thì chưa có kiểm thử → B7 không đạt.
BAN_DO_B7 = {
    "câu 8 (22 ca vàng mới thay ca ngữ cảnh tự đặt)": [("tests/test_gold_set_gd1.py", "ca_vang_nguyen_van_thay_ca_tu_dat")],
    "câu 9 (dạng hiển thị v2.1 §12, biểu mẫu nội bộ)": [("tests/test_giao_dien_gd2b.py", "TestDangHienThi::"),
                                                          ("tests/test_giao_dien_gd2b.py", "TestBieuMauNoiBo::")],
    "câu 13 (mục lục)": [("tests/test_giao_dien_gd2b.py", "TestMucLuc::")],
    "câu 14 (ô Được dẫn chiếu từ)": [("tests/test_giao_dien_gd2b.py", "TestDuocDanChieuTu::")],
    "câu 22 (nhắc ngày kiểm tra quá 30 ngày)": [("tests/test_tra_cuu.py", "nhac_kiem_tra_qua_30_ngay"),
                                                ("tests/test_kiem_phieu.py", "nhac_kiem_tra_qua_30_ngay"),
                                                ("tests/test_trang_a3.py", "nhac_kiem_tra_qua_30_ngay")],
    "câu 23 (B3 nhiều ngày X)": [("tests/test_kiem_cong_gd.py", "test_b3_dat_tren_bo_ca_da_khoa")],
    "A3 ý 1 (Lịch hiệu lực)": [("tests/test_trang_a3.py", "TestLichHieuLuc::")],
    "A3 ý 3 (trang chủ đề có sơ đồ)": [("tests/test_trang_a3.py", "TestTrangChuDe::")],
    "A3 ý 7 (liên kết sâu, in khổ lớn)": [("tests/test_trang_a3.py", "TestLienKetSauIn::")],
}


def b7_cau_mo_co_kiem_thu(ket_qua_py: list[dict] | None, goc: Path = ROOT, ban_do: dict = BAN_DO_B7) -> dict:
    """B7: mỗi việc trong BAN_DO_B7 có kiểm thử (tệp có thật, ≥ 1 ca khớp tên ở mỗi lần chạy) và mọi ca đạt."""
    ten, nguong = "Câu mở 8, 9, 13, 14, 22, 23; A3 ý 1, 3, 7", "mỗi việc có kiểm thử"
    if not ket_qua_py:
        return tieu_chi("B7", ten, nguong, CHUA_KIEM, {"ly_do": "không có kết quả pytest"})
    viec: dict[str, dict] = {}
    for muc, ds in ban_do.items():
        loi: list[str] = []
        so: list[int] = []
        for tep, doan in ds:
            if not (goc / tep).exists():
                loi.append(f"thiếu {tep}")
                continue
            mod = tep[len("tests/"):-3]
            for lan, kq in enumerate(ket_qua_py, 1):
                khop = {t: v for t, v in kq.items() if mod in t.split("::")[0].split(".") and doan in t}
                so.append(len(khop))
                if not khop:
                    loi.append(f"{tep}: không có kiểm thử '{doan}' (lần {lan})")
                loi += [f"{t}: {v} (lần {lan})" for t, v in sorted(khop.items()) if v != "passed"]
        viec[muc] = {"so_ca_moi_lan": so, "loi": sorted(set(loi))}
    chua = [m for m, v in viec.items() if v["loi"]]
    return tieu_chi("B7", ten, nguong, KHONG_DAT if chua else DAT, {"viec": viec, "chua_dat": chua})


def b8_dieu_dich_lot(kho: Path | None, ket_qua_py: list[dict] | None = None, goc: Path = ROOT) -> dict:
    """B8 (Đ3 rà soát 08/11/2026): hai bộ câu hỏi kiểm khớp mã băm đã khóa; số Điều đích lọt ngữ cảnh của
    scripts/tim_dieu.py và của trợ lý chat đạt ngưỡng anh Dũng chọn 10/11/2026 (scripts/do_dieu_dich.py: NGUONG);
    ca đột biến của tests/test_do_dieu_dich.py đạt mọi lần chạy pytest. Cần thư viện (bảng sửa đổi, thẻ) của kho."""
    ma, ten, nguong, _ = next(x for x in KHUNG_GD2B if x[0] == "B8")
    if kho is None or not (kho / "van-ban-phap-luat").is_dir():
        return tieu_chi(ma, ten, nguong, CHUA_KIEM, {"ly_do": "không có kho (--kho)"})
    try:
        bc = nap_cong_cu("do_dieu_dich").kiem(goc, kho / "van-ban-phap-luat")
    except Exception as exc:  # công cụ hỏng thì tiêu chí không đạt, không làm sập máy kiểm
        return tieu_chi(ma, ten, nguong, KHONG_DAT, {"ly_do": f"do_dieu_dich.kiem lỗi: {type(exc).__name__}: {exc}"})
    db = kiem_thu_dot_bien_dat(ket_qua_py, "tests/test_do_dieu_dich.py") if ket_qua_py is not None else None
    ok = bc["dat"] and (db is None or db["ok"])
    bc["dot_bien"] = db
    if not ok:
        bc["ly_do"] = "; ".join(bc["loi"]) or "ca đột biến của tests/test_do_dieu_dich.py không đạt"
    return tieu_chi(ma, ten, nguong, DAT if ok else KHONG_DAT, bc)


def tieu_chi_gd2b(goc: Path = ROOT, kho: Path | None = None, ket_qua_py: list[dict] | None = None,
                  tc_truoc: list[dict] | None = None) -> list[dict]:
    """B0–B8 đều có máy kiểm (B0, B4, B7 từ L6d; B8 từ Đ3). `tc_truoc`: C1–C11, H1, A1–A8 của cùng lượt chạy (cho B0)."""
    co = {"B8": lambda g: b8_dieu_dich_lot(kho, ket_qua_py, g),
          "B0": lambda g: b0_nen_van_dat(tc_truoc or []), "B4": b4_kiem_tay,
          "B7": lambda g: b7_cau_mo_co_kiem_thu(ket_qua_py, g), "B1": b1_van_ban_moi, "B2": lambda g: b2_ma_nut_sua_doi(kho, g), "B5": b5_chi_muc_mo_trang,
          "B3": lambda g: b3_tai_ngay_dieu_khoan(ket_qua_py, g), "B6": lambda g: b6_tra_cuu_kiem_phieu(ket_qua_py, g)}
    return [co[ma](goc) if ma in co else a_chua_lam(ma, ten, nguong, buoc) for ma, ten, nguong, buoc in KHUNG_GD2B]


def tieu_chi_theo_gd(gd: str, tc: list[dict], ket_qua_py: list[dict], js: dict, a) -> list[dict]:
    """Tiêu chí thêm sau C1–C11, H1: GĐ2a thêm A1–A8; GĐ2b thêm A1–A8 rồi B0–B8."""
    if gd == "1":
        return []
    ra = tieu_chi_gd2a(tc, ket_qua_py, js, a)
    return ra + tieu_chi_gd2b(kho=Path(a.kho) if getattr(a, "kho", None) else None,
                              ket_qua_py=ket_qua_py, tc_truoc=tc + ra) if gd == "2b" else ra


def tao_tham_so() -> argparse.ArgumentParser:
    du_an = ROOT.parent
    bundle_md = du_an / "00-ban-giao" / "ma-nguon-git.bundle"
    kho_md = Path("D:/CLAUDE")
    ap = argparse.ArgumentParser(description="Máy kiểm cổng theo giai đoạn (QUY-TAC.md mục 3, 3a, 3b)")
    ap.add_argument("--gd", choices=GIAI_DOAN, default="1", help="giai đoạn: 1 (mặc định), 2a hoặc 2b")
    ap.add_argument("--nhanh", action="store_true", help="dựng 1 lần, pytest 1 lần, bỏ C10")
    ap.add_argument("--so-lan-pytest", type=int, default=3)
    ap.add_argument("--moc", default="goc-project7", help="mốc Git để so kiểm thử (mặc định goc-project7)")
    ap.add_argument("--ra", default=None, help="tệp báo cáo (mặc định data/reports/cong_gd<gd>.json)")
    ap.add_argument("--bundle", default=str(bundle_md) if bundle_md.exists() else None, help="GĐ2a A7, A8")
    ap.add_argument("--kho", default=str(kho_md) if kho_md.is_dir() else None, help="GĐ2a A8: gốc kho")
    ap.add_argument("--so-theo-doi", default=str(du_an / "SO-THEO-DOI.md"), help="GĐ2a A8")
    ap.add_argument("--tinh-trang", default=str(du_an / "TINH-TRANG.md"), help="GĐ2a A8")
    ap.add_argument("--cong-them", action="append", default=[], help="GĐ2a A8: thư mục báo cáo cổng thêm")
    ap.add_argument("--tu-cam", default=os.environ.get("LEGAL_TU_CAM") or None, help="GĐ2a A5: danh sách từ cấm")
    return ap


# ------------------------------------------------------------------ chính

def main() -> int:
    a = tao_tham_so().parse_args()
    a.ra = a.ra or str(duong_ra_mac_dinh(a.gd))
    so_lan = 1 if a.nhanh else max(1, a.so_lan_pytest)
    bat_dau = time.time()
    tc: list[dict] = []
    moi_truong = {"python": sys.version.split()[0], "nen_tang": sys.platform,
                  "commit": git("rev-parse", "HEAD").strip(),
                  "co_thay_doi_chua_luu": bool(git("status", "--porcelain", "--untracked-files=no").strip()),
                  "trinh_duyet": os.environ.get("LEGAL_PORTAL_BROWSER", "(tự dò)")}

    # C1 + C10
    b1, log1 = dung(1)
    print(f"C1 dựng lần 1: {b1['cong_doan_dat']}/8, mã thoát {b1['ma_thoat']}", flush=True)
    if b1["ma_thoat"] != 0 or b1["cong_doan_dat"] != 8:
        print(log1[-3000:], flush=True)
    tc.append(tieu_chi("C1", "Đường ống 8 công đoạn từ 3 tệp Word", "8/8 đạt, mã thoát 0",
                       DAT if b1["ma_thoat"] == 0 and b1["cong_doan_dat"] == 8 else KHONG_DAT, b1))
    if b1["ma_thoat"] == 0:
        tc.extend(kiem_bao_cao_cong())
    else:
        for ma, ten in (("C2", "Gate 1"), ("C3", "Gate 2"), ("C4", "Gate 3"), ("C5", "Gate 4")):
            tc.append(tieu_chi(ma, ten, "xem QUY-TAC", KHONG_DAT, {"ly_do": "đường ống không chạy hết"}))
    if not a.nhanh:
        anh1 = anh_san_pham()
        b2, _ = dung(2)
        anh2 = anh_san_pham()
        khac = sorted(k for k in set(anh1) | set(anh2) if anh1.get(k) != anh2.get(k))
        tc.append(tieu_chi("C10", "Dựng lại cho cùng kết quả", "2 lần dựng sạch giống hệt (bỏ dấu thời gian)",
                           DAT if (b2["ma_thoat"] == 0 and not khac and anh1) else KHONG_DAT,
                           {"so_tep_so_sanh": len(anh1), "tep_khac": khac, "lan_2": b2}))
        print(f"C10 dựng lần 2: {len(anh1)} tệp so sánh, {len(khac)} tệp khác", flush=True)
    else:
        tc.append(tieu_chi("C10", "Dựng lại cho cùng kết quả", "2 lần dựng sạch giống hệt", CHUA_KIEM,
                           {"ly_do": "--nhanh"}))

    # C6
    with tempfile.TemporaryDirectory(prefix="kiem-cong-") as tmp:
        lan_chay = []
        for i in range(1, so_lan + 1):
            r = chay_pytest(i, Path(tmp), giu_lai=Path(a.ra).resolve().parent)
            print(f"C6 pytest lần {i}: {r['tests']} kiểm thử, {r['failures']} hỏng, {r['errors']} lỗi, "
                  f"{r['skipped']} bỏ qua ({r['giay']} giây)", flush=True)
            lan_chay.append(r)
    ket_qua_cac_lan = [r.pop("_ket_qua") for r in lan_chay]
    chap_chon = sorted(t for t in set().union(*ket_qua_cac_lan)
                       if len({kq.get(t) for kq in ket_qua_cac_lan}) > 1)
    ok6 = all(r["failures"] == 0 and r["errors"] == 0 and r["skipped"] == 0 and r["tests"] > 0
              for r in lan_chay) and not chap_chon
    tc.append(tieu_chi("C6", "Kiểm thử Python, kể cả trình duyệt thật",
                       f"0 lỗi, 0 bỏ qua; {so_lan} lần chạy cùng kết quả",
                       DAT if ok6 else KHONG_DAT, {"cac_lan": lan_chay, "chap_chon": chap_chon}))

    # C7
    js = chay_node()
    hong_js = [t for t, v in js.items() if v["ma_thoat"] != 0]
    tc.append(tieu_chi("C7", "Kiểm thử JavaScript", "mọi tệp tests/*.js thoát 0",
                       DAT if js and not hong_js else KHONG_DAT, {"so_tep": len(js), "hong": hong_js, "chi_tiet": js}))
    print(f"C7 JS: {len(js) - len(hong_js)}/{len(js)} tệp đạt", flush=True)

    # C8, C9
    cv = kiem_ca_vang(a.moc)
    ids = cv.pop("_ids_ndcp_nd96")
    tc.append(tieu_chi("C8", "Ca vàng mới",
                       "≥10 ca NĐ-CP (≥6 trỏ NĐ 96, ≥2 ngoài kho); ≥40 ca nguồn TT 55; ≥5 ca trong ô bảng; 133 ca cũ nguyên vẹn",
                       DAT if cv.pop("ok") else KHONG_DAT, cv))
    c9 = kiem_do_nhay_ndcp(ids)
    tc.append(tieu_chi("C9", "Kiểm thử biết bắt sai cho NĐ-CP",
                       "bỏ chữ Đ → mọi ca NĐ-CP trỏ NĐ 96 phải hỏng; báo tỉ lệ",
                       DAT if c9.pop("ok") else KHONG_DAT, c9))
    print(f"C8 ca vàng: {cv}", flush=True)
    print(f"C9 độ nhạy NĐ-CP: {c9}", flush=True)

    # C11
    san = kiem_san(a.moc)
    tc.append(tieu_chi("C11", "Sàn quy tắc so với mốc", "0 vi phạm ngoài bảng Ngoại lệ",
                       DAT if san.pop("ok") else KHONG_DAT, san))
    print(f"C11 sàn: {len(san['vi_pham'])} vi phạm, {len(san['duoc_mien_theo_ngoai_le'])} được miễn, "
          f"{len(san['canh_bao'])} cảnh báo", flush=True)

    h1 = kiem_tay()
    tc.append(tieu_chi("H1", "Anh Dũng kiểm tay 30 liên kết", "0 sai", h1.pop("ket_qua"), h1))

    tc.extend(tieu_chi_theo_gd(a.gd, tc, ket_qua_cac_lan, js, a))
    tc.sort(key=thu_tu)
    dat_may = ket_luan(tc)
    bao_cao = {"cong": "GĐ" + a.gd, "thoi_diem": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "moi_truong": moi_truong, "ket_luan_may": DAT if dat_may else KHONG_DAT,
               "tong_giay": round(time.time() - bat_dau, 1), "tieu_chi": tc}
    ra = Path(a.ra)
    ra.parent.mkdir(parents=True, exist_ok=True)
    ra.write_text(json.dumps(bao_cao, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 72)
    print(f"CỔNG GĐ{a.gd} — commit {moi_truong['commit'][:7]}"
          + (" (có thay đổi chưa lưu)" if moi_truong["co_thay_doi_chua_luu"] else ""))
    print("=" * 72)
    for x in tc:
        ly_do = x["bang_chung"].get("ly_do") if isinstance(x.get("bang_chung"), dict) else None
        print(f"  {x['ma']:<4} {x['ket_qua']:<10} {x['ten']}" + (f" — {ly_do}" if ly_do and x["ket_qua"] != DAT else ""))
    print("-" * 72)
    print(f"Kết luận phần máy: {bao_cao['ket_luan_may']} · báo cáo: {ra}")
    return 0 if dat_may else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KhongChayDuoc as exc:
        print(f"KHÔNG CHẠY ĐƯỢC: {exc}", file=sys.stderr)
        sys.exit(2)
