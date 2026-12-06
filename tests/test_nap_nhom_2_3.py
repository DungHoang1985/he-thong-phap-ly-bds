"""
tests/test_nap_nhom_2_3.py — Bộ nạp nhận Nghị quyết, Quyết định, Công văn (L6a, ke-hoach-L6.md mục 4).

Nhóm 1: Nghị quyết, Quyết định dựng Chương/Điều/Khoản và phần cuối như Luật. Nhóm 2, 3 và mọi Công văn chỉ tách
đoạn (nút DOAN, mã DOC::PA-n), không dựng Điều/Khoản. Bộ dẫn chiếu nhận "Nghị quyết này", "Quyết định số 222/QĐ-TTg",
"Công văn số 1153/BNNMT-QLĐĐ". Kiểm trên văn bản giả và trên mẫu thật trong thư viện; ca đột biến (dot_bien) gây lỗi
ở bản sao trong kiểm thử rồi đòi máy bắt được.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import pytest
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.docx_text as docx_text
import scripts.ids as ids
import scripts.thu_vien as thu_vien
from scripts.citation_engine import CitationEngine
from scripts.ingest import W_NS, DocumentStateMachine, IngestEngine, chi_tach_doan
from scripts.validate_structure import StructureValidator, extract_canonical_texts


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _p(text: str, bold: bool = False) -> etree._Element:
    p = etree.Element(_w("p"))
    r = etree.SubElement(p, _w("r"))
    if bold:
        etree.SubElement(etree.SubElement(r, _w("rPr")), _w("b"))
    etree.SubElement(r, _w("t")).text = text
    return p


def _tbl(*o: str) -> etree._Element:
    tbl = etree.Element(_w("tbl"))
    grid = etree.SubElement(tbl, _w("tblGrid"))
    tr = etree.SubElement(tbl, _w("tr"))
    for chu in o:
        etree.SubElement(grid, _w("gridCol"))
        etree.SubElement(tr, _w("tc")).append(_p(chu))
    return tbl


def _nap(sm: DocumentStateMachine, *phan) -> DocumentStateMachine:
    for x in phan:
        (sm.feed_table if x.tag == _w("tbl") else sm.feed_paragraph)(x)
    return sm


def _loai(sm: DocumentStateMachine) -> list[str]:
    return [n["type"] for n in sm.nodes]


def _than_van_ban(doc_type: str) -> list:
    return [_p("THỦ TƯỚNG CHÍNH PHỦ", bold=True), _p("Căn cứ Luật Tổ chức Chính phủ;"),
            _p("Điều 1. Ban hành Kế hoạch", bold=True), _p("1. Nội dung một."), _p("a) Điểm a;"),
            _p("Điều 2. Hiệu lực", bold=True), _p("Văn bản có hiệu lực từ ngày ký."),
            _tbl("Nơi nhận: - Như trên;", "KT. THỦ TƯỚNG PHÓ THỦ TƯỚNG")]


# ---------------------------------------------------------------- phân loại

@pytest.mark.parametrize("loai,nhom,mong", [
    ("NGHI_QUYET", "1-qppl", False), ("QUYET_DINH", "1-qppl", False), ("LUAT", "1-qppl", False),
    ("LUAT", None, False), ("NGHI_QUYET", "2-van-ban-ap-dung", True), ("QUYET_DINH", "2-van-ban-ap-dung", True),
    ("CONG_VAN", "3-huong-dan-giai-dap", True), ("CONG_VAN", "1-qppl", True), ("HUONG_DAN", "3-huong-dan-giai-dap", True),
])
def test_chi_tach_doan_theo_nhom_va_loai(loai, nhom, mong):
    assert chi_tach_doan(loai, nhom) is mong


def test_metadata_mang_nhom_cua_the():
    import scripts.sinh_registry as sr
    _, meta = sr.nap_nguon()
    # E-N2-06: từ đợt N2 kho ngữ liệu có văn bản nhóm 2 (QĐ 222/2024) và nhóm 3 (CV 1153/2026) — nhóm của metadata
    # phải đúng thư mục nhóm của thẻ trong thư viện, và đủ cả ba nhóm.
    assert meta and all(m["nhom"] == m["source_file"].split("/")[1] for m in meta.values())
    assert {m["nhom"] for m in meta.values()} == {"1-qppl", "2-van-ban-ap-dung", "3-huong-dan-giai-dap"}
    # Đối chiếu nguồn độc lập với trường `nhom` (kiểm toán 05): thư mục nhóm nơi tệp thẻ thật sự nằm trong thư viện.
    the = thu_vien.doc_tat_ca_the()
    assert all(Path(the[did]["_tep"]).parent.parent.name == m["nhom"] for did, m in meta.items())
    # Kiểm toán 05 (Gemini): ghim đích danh hai văn bản nhóm 2, 3 của đợt N2, cả trong metadata.json trên đĩa
    import json
    tren_dia = json.loads((ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8"))
    for did, nhom in (("QD222-2024-TTG", "2-van-ban-ap-dung"), ("CV1153-2026-BNNMT-QLDD", "3-huong-dan-giai-dap")):
        assert meta[did]["nhom"] == tren_dia[did]["nhom"] == nhom, did


# ---------------------------------------------------------------- nhóm 1

@pytest.mark.parametrize("doc_type", ["NGHI_QUYET", "QUYET_DINH"])
def test_nhom_1_dung_dieu_khoan_va_phan_cuoi(doc_type):
    sm = _nap(DocumentStateMachine("GIA-2026", doc_type, {}), *_than_van_ban(doc_type))
    assert _loai(sm) == ["PREAMBLE", "ARTICLE", "ARTICLE", "TRAILER"]
    assert sm.nodes[1]["children"][0]["id"] == "GIA-2026::D1::K1"
    assert sm.nodes[1]["children"][0]["children"][0]["id"] == "GIA-2026::D1::K1::P-a"
    assert sm.nodes[3]["blocks"][0]["kind"] == "table", "bảng Nơi nhận thuộc phần cuối"


def test_dot_bien_ten_co_quan_dau_van_ban_khong_mo_phan_cuoi():
    """Bỏ chặn "đã có Điều" thì dòng THỦ TƯỚNG CHÍNH PHỦ ở đầu Quyết định nuốt cả văn bản vào phần cuối."""
    sm = DocumentStateMachine("GIA-2026", "QUYET_DINH", {})
    assert sm.is_trailer_start("THỦ TƯỚNG CHÍNH PHỦ") is False
    sm.current_article = {"number": "1"}
    assert sm.is_trailer_start("THỦ TƯỚNG CHÍNH PHỦ") is True


@pytest.mark.parametrize("doc_type,dong", [
    ("NGHI_QUYET", "Nghị quyết này được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam thông qua"),
    ("NGHI_QUYET", "TM. CHÍNH PHỦ"),
    ("QUYET_DINH", "KT. THỦ TƯỚNG"),
    ("QUYET_DINH", "TM. ỦY BAN NHÂN DÂN"),
])
def test_dot_bien_dieu_cuoi_khong_nuot_phan_cuoi(doc_type, dong):
    sm = _nap(DocumentStateMachine("GIA-2026", doc_type, {}), _p("Điều 1. Hiệu lực", bold=True), _p("1. Có hiệu lực."),
              _p(dong))
    assert _loai(sm)[-1] == "TRAILER", dong
    assert all(b["text"] != dong for b in sm.nodes[1]["children"][0]["blocks"])


@pytest.mark.parametrize("dong", ["Nghị quyết này có hiệu lực từ ngày ký.", "Quyết định này áp dụng đối với tổ chức."])
def test_dot_bien_noi_dung_dieu_khong_bi_coi_la_phan_cuoi(dong):
    sm = DocumentStateMachine("GIA-2026", "NGHI_QUYET", {})
    sm.current_article = {"number": "1"}
    assert sm.is_trailer_start(dong) is False


# ---------------------------------------------------------------- nhóm 2, 3: chỉ tách đoạn

def _doan(doc_type="CONG_VAN") -> DocumentStateMachine:
    return _nap(DocumentStateMachine("GIA-2026", doc_type, {}, tach_doan=True),
                _p("Kính gửi: Ủy ban nhân dân các tỉnh"), _tbl("Số: 1/GIA", "Hà Nội"),
                _p("Điều 1. Không phải Điều của cấu trúc", bold=True), _p("1. Không phải khoản"),
                _p("a) Không phải điểm"), _p("PHỤ LỤC I"), _p("Nơi nhận: - Như trên"), _p("Chương I", bold=True))


def test_chi_tach_doan_moi_doan_mot_nut():
    sm = _doan()
    assert _loai(sm) == ["PREAMBLE"] + ["DOAN"] * 8
    assert [n["id"] for n in sm.nodes[1:3]] == ["GIA-2026::PA-1", "GIA-2026::PA-2"]
    assert sm.nodes[2]["blocks"][0]["id"] == "GIA-2026::PA-2::T1"
    assert sm.nodes[1]["anchor"] == "GIA-2026-PA-1"
    assert all(n["children"] == [] for n in sm.nodes), "không dựng cấu trúc con"


def test_dot_bien_tat_che_do_thi_lai_dung_dieu():
    """Đối chứng: cùng nội dung, tắt chế độ tách đoạn thì ra nút Điều — kiểm thử trên biết phân biệt hai chế độ."""
    sm = DocumentStateMachine("GIA-2026", "CONG_VAN", {}, tach_doan=False)
    sm.feed_paragraph(_p("Điều 1. Không phải Điều của cấu trúc", bold=True))
    assert "ARTICLE" in _loai(sm)


def test_chu_khong_mat_khi_tach_doan():
    sm = _doan()
    d = {"nodes": sm.nodes}
    assert extract_canonical_texts(d) == [
        "Kính gửi: Ủy ban nhân dân các tỉnh", "Số: 1/GIA", "Hà Nội", "Điều 1. Không phải Điều của cấu trúc",
        "1. Không phải khoản", "a) Không phải điểm", "PHỤ LỤC I", "Nơi nhận: - Như trên", "Chương I"]


@pytest.mark.parametrize("cid", ["GIA-2026::PA-7", "CV1153-2026-BNNMT-QLDD::PA-968::T1"])
def test_ma_doan_phan_tich_hai_chieu(cid):
    p = ids.parse_canonical_id(cid)
    assert p["paragraph"] == cid.split("::")[1][3:]
    assert p["article"] is None
    a = ids.parse_anchor(ids.to_anchor(cid))
    assert a["doc_id"] == cid.split("::")[0] and a["paragraph"] == p["paragraph"]


def _kiem_lien_tuc(nodes) -> dict:
    v = StructureValidator("GIA-2026", {}, Path("khong-co"), Path("khong-co"))
    return v._check_structural_continuity({"nodes": nodes})


def test_gate1_nhan_doan_lien_tuc():
    assert _kiem_lien_tuc(_doan().nodes)["status"] == "PASS"


def test_dot_bien_gate1_doan_nhay_so():
    nodes = _doan().nodes
    nodes[3]["number"] = "9"
    r = _kiem_lien_tuc(nodes)
    assert r["status"] == "FAIL" and "Paragraph out of sequence" in r["violations"][0]


def test_dot_bien_gate1_doan_lan_dieu():
    nodes = _doan().nodes + [{"id": "GIA-2026::D1", "type": "ARTICLE", "number": "1", "children": []}]
    r = _kiem_lien_tuc(nodes)
    assert r["status"] == "FAIL" and any("mixed" in x for x in r["violations"])


# ---------------------------------------------------------------- mẫu thật trong thư viện

@pytest.fixture(scope="module")
def cac_the():
    return thu_vien.doc_tat_ca_the()


def _nap_that(the: dict, doc_id: str, tep: Path, tach_doan: bool) -> tuple[DocumentStateMachine, list[str]]:
    with zipfile.ZipFile(tep) as z:
        body = etree.fromstring(z.read("word/document.xml")).find(_w("body"))
    sm = DocumentStateMachine(doc_id, _type(the), {}, tach_doan=tach_doan)
    for con in body:
        if con.tag == _w("tbl"):
            sm.feed_table(con)
        elif con.tag == _w("p"):
            sm.feed_paragraph(con)
    return sm, docx_text.raw_paragraphs(str(tep))[0]


def _type(the: dict) -> str:
    import scripts.sinh_registry as sr
    return sr.LOAI_SANG_TYPE[the["loai"]]


def _the_theo_so(cac_the: dict, so_hieu: str) -> tuple[str, dict]:
    return next((d, t) for d, t in cac_the.items() if t["so_hieu"] == so_hieu)


def test_mau_that_nghi_quyet_254_dung_13_dieu(cac_the):
    did, the = _the_theo_so(cac_the, "254/2025/QH15")
    assert the["nhom"] == "1-qppl" and not chi_tach_doan(_type(the), the["nhom"])
    sm, tho = _nap_that(the, did, thu_vien.tep_goc_cua(the), False)
    d = {"nodes": sm.nodes}
    dieu = [x for n in sm.nodes for x in n.get("children", []) if x["type"] == "ARTICLE"]
    assert len(dieu) == 13 and _loai(sm).count("CHAPTER") == 3 and _loai(sm)[-1] == "TRAILER"
    assert extract_canonical_texts(d) == tho
    assert _kiem_lien_tuc(sm.nodes)["status"] == "PASS"


@pytest.mark.parametrize("so_hieu", ["1153/BNNMT-QLĐĐ", "17/NQ-CP"])
def test_mau_that_nhom_2_3_chi_tach_doan_chu_khop(cac_the, so_hieu):
    did, the = _the_theo_so(cac_the, so_hieu)
    assert chi_tach_doan(_type(the), the["nhom"])
    sm, tho = _nap_that(the, did, thu_vien.tep_goc_cua(the), True)
    assert set(_loai(sm)) == {"PREAMBLE", "DOAN"} and len(sm.nodes) > 40
    assert extract_canonical_texts({"nodes": sm.nodes}) == tho
    assert _kiem_lien_tuc(sm.nodes)["status"] == "PASS"
    ids.assert_unique([n["id"] for n in sm.nodes])


def test_mau_that_quyet_dinh_222_ban_chuyen_doi(cac_the):
    did, the = _the_theo_so(cac_the, "222/QĐ-TTg")
    assert the["nhom"] == "2-van-ban-ap-dung"
    sm, tho = _nap_that(the, did, Path(the["_tep"]).parent / "ban-chuyen-doi.docx", True)
    assert set(_loai(sm)) == {"PREAMBLE", "DOAN"}
    assert extract_canonical_texts({"nodes": sm.nodes}) == tho


def test_ingest_document_doc_nhom_tu_metadata(tmp_path):
    """Đi trọn đường qua IngestEngine: `nhom` trong metadata bật chế độ tách đoạn."""
    from scripts.docx_text import raw_paragraphs
    tho = tmp_path / "goc" / "GIA-2026"
    tho.mkdir(parents=True)
    xml = etree.tostring(etree.fromstring(
        f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>Kính gửi: A</w:t></w:r></w:p>'
        f'<w:p><w:r><w:t>Điều 1. Giả</w:t></w:r></w:p></w:body></w:document>'.encode("utf-8")))
    tep = tho / "original.docx"
    with zipfile.ZipFile(tep, "w") as z:
        z.writestr("word/document.xml", xml)
    import hashlib
    sha = hashlib.sha256(tep.read_bytes()).hexdigest()
    assert raw_paragraphs(str(tep))[0] == ["Kính gửi: A", "Điều 1. Giả"]
    may = IngestEngine(tmp_path / "goc", tmp_path / "ra")
    d = may.ingest_document("GIA-2026", {"sha256": sha, "type": "CONG_VAN", "nhom": "3-huong-dan-giai-dap"}, {})
    assert [n["type"] for n in d["nodes"]] == ["PREAMBLE", "DOAN", "DOAN"]


# ---------------------------------------------------------------- dẫn chiếu

@pytest.fixture(scope="module")
def may():
    return CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations")


def _nhac(may, cau: str, nut: str = "GIA-2026::PA-1") -> list[dict]:
    return may.detect_and_normalize(cau, nut, 0)


@pytest.mark.parametrize("cau,doan", [
    ("Thực hiện theo Nghị quyết số 254/2025/QH15 của Quốc hội.", "Nghị quyết số 254/2025/QH15"),
    ("Theo Quyết định số 222/QĐ-TTg của Thủ tướng.", "Quyết định số 222/QĐ-TTg"),
    ("Xem Công văn số 1153/BNNMT-QLĐĐ của Bộ.", "Công văn số 1153/BNNMT-QLĐĐ"),
])
def test_nhan_dien_so_hieu_nghi_quyet_quyet_dinh_cong_van(may, cau, doan):
    assert [m["raw_text"] for m in _nhac(may, cau)] == [doan]


@pytest.mark.parametrize("cau,tham_chieu,so_hieu", [
    ("Điều 5 của Nghị quyết số 254/2025/QH15 quy định", "Nghị quyết số 254/2025/QH15", "254/2025/QH15"),
    ("khoản 2 Điều 1 Quyết định số 222/QĐ-TTg", "Quyết định số 222/QĐ-TTg", "222/QĐ-TTg"),
])
def test_dieu_khoan_gan_dung_van_ban(may, cau, tham_chieu, so_hieu):
    m = _nhac(may, cau)[0]
    assert m["docref_part"] == tham_chieu
    assert may.doc_map[may.resolve_docref(m["docref_part"], "GIA-2026", "")[0]]["number"] == so_hieu


def test_cong_van_tra_duoc_thu_vien(may):
    did, kieu, _ = may.resolve_docref("Công văn số 1153/BNNMT-QLĐĐ", "GIA-2026", "")
    # E-N2-06: CV 1153/2026 vào kho ngữ liệu từ đợt N2 → CORPUS; văn bản chỉ có trong thư viện vẫn ra EXTERNAL.
    assert may.doc_map[did]["number"] == "1153/BNNMT-QLĐĐ" and kieu == "CORPUS"
    # Kiểm toán 05: Công văn có nội dung thật trong kho ngữ liệu (bản dựng có đoạn DOAN), không chỉ có thẻ
    import json
    doan = [n for n in json.loads((ROOT / "data" / "documents" / f"{did}.json").read_text(encoding="utf-8"))["nodes"]
            if n["type"] == "DOAN"]
    assert len(doan) >= 3
    cu = may.doc_map[did]["status"]
    try:
        may.doc_map[did]["status"] = "KNOWN_EXTERNAL"
        assert may.resolve_docref("Công văn số 1153/BNNMT-QLĐĐ", "GIA-2026", "")[:2] == (did, "EXTERNAL")
    finally:
        may.doc_map[did]["status"] = cu
    # Kiểm toán 05 (Gemini): văn bản KNOWN_EXTERNAL thật (Quyết định chỉ có trong thư viện) ra EXTERNAL, không giả lập.
    # E-N3-04: QĐ 35/2026 vào kho ngữ liệu đợt N3 → dùng QĐ 36/2025 (bỏ khỏi đợt N3, chỉ có trong thư viện).
    did2, kieu2, _ = may.resolve_docref("Quyết định số 36/2025/QĐ-TTg", "GIA-2026", "")
    assert did2 == "QD36-2025-TTG" and may.doc_map[did2]["status"] == "KNOWN_EXTERNAL" and kieu2 == "EXTERNAL"
    did3, kieu3, _ = may.resolve_docref("Quyết định số 35/2026/QĐ-TTg", "GIA-2026", "")
    assert may.doc_map[did3]["status"] == "IN_CORPUS" and kieu3 == "CORPUS"


def test_so_hieu_khong_co_trong_thu_vien_la_unresolved(may):
    assert may.resolve_docref("Công văn số 9999/ABC-XYZ", "GIA-2026", "")[1] == "UNRESOLVED"


@pytest.mark.parametrize("dai_tu,loai", [("Nghị quyết này", "NGHI_QUYET"), ("Quyết định này", "QUYET_DINH"),
                                         ("Công văn này", "CONG_VAN")])
def test_dai_tu_van_ban_dung_loai_va_dot_bien_sai_loai(may, dai_tu, loai):
    may.doc_map["GIA-2026"] = {"type": loai}
    may.doc_map["GIA-KHAC"] = {"type": "THONG_TU"}
    try:
        assert may.resolve_docref(dai_tu, "GIA-2026", "") == ("GIA-2026", "CORPUS", None)
        assert may.resolve_docref(dai_tu, "GIA-KHAC", "") == (None, "AMBIGUOUS", "wrong_type_this")
    finally:
        del may.doc_map["GIA-2026"], may.doc_map["GIA-KHAC"]


def test_dieu_cua_nghi_quyet_nay_gan_dai_tu(may):
    assert _nhac(may, "Điểm b khoản 3 Điều 12 của Nghị quyết này có hiệu lực")[0]["docref_part"] == "Nghị quyết này"


@pytest.mark.parametrize("cau", ["Quyết định số 3/tháng được ghi", "Công văn số 12/ngày"])
def test_dot_bien_ky_hieu_chu_thuong_khong_phai_so_hieu(may, cau):
    assert _nhac(may, cau) == []


def test_dot_bien_quyet_dinh_nay_trong_bieu_mau_la_cua_mau(may):
    """Mẫu quyết định trong Thông tư: "Điều 1 Quyết định này" chỉ chính mẫu, không phải Điều 1 của Thông tư."""
    nut = "TT55-2026-BTC::PL-I::FM-I_2_18"
    assert _nhac(may, "dự án nêu tại Điều 1 Quyết định này và thực hiện", nut)[0]["is_exclusion"] is True
    assert _nhac(may, "dự án nêu tại Điều 1 Quyết định này và thực hiện", "TT55-2026-BTC::D1")[0]["is_exclusion"] is False


def test_trich_dan_trong_bieu_mau_toan_kho_khong_tro_nham_thong_tu(may):
    c = [x for x in (may.process_document("TT55-2026-BTC") or [])
         if "Quyết định này" in x.get("context_sentence", "") and "::FM-" in x["source"]["node"]]
    assert c and all(x["status"] not in ("VALIDATED", "SAME_DOC_DEFAULT") or "Điều" not in x["text"] for x in c)
