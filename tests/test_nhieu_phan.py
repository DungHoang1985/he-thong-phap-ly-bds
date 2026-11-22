"""tests/test_nhieu_phan.py
Đường ống đọc bản chuyển đổi và văn bản nhiều phần (L6b): chọn tệp, mã băm từng phần, chỗ nối hai số Công báo,
tiêu đề theo dãy số, khối w:sdt, ô bỏ trống của bảng, khung chữ rỗng. Ca tên có 'dot_bien': làm hỏng dữ liệu, máy phải bắt."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import zipfile

from lxml import etree
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import docx_text, ids, kiem_cong, thu_vien
from scripts.ingest import DocumentStateMachine, IngestEngine, con_than_van_ban, so_la_ma
from scripts.validate_structure import StructureValidator, extract_canonical_texts

W_NS = docx_text.W_NS


def _p(chu: str, dam: bool = False) -> str:
    rpr = "<w:rPr><w:b/></w:rPr>" if dam else ""
    return f"<w:p><w:r>{rpr}<w:t>{chu}</w:t></w:r></w:p>"


def _docx(tep: Path, *than: str) -> str:
    xml = f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(than)}</w:body></w:document>'
    tep.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tep, "w") as z:
        z.writestr("word/document.xml", xml)
    return hashlib.sha256(tep.read_bytes()).hexdigest()


def _sm_tu(*than: str) -> DocumentStateMachine:
    body = etree.fromstring(f'<w:body xmlns:w="{W_NS}">{"".join(than)}</w:body>')
    sm = DocumentStateMachine("ND1-2026-CP", "NGHI_DINH", {})
    for c in con_than_van_ban(body):
        (sm.feed_table if c.tag.endswith("tbl") else sm.feed_paragraph)(c)
    return sm


def _dieu(sm: DocumentStateMachine) -> list[str]:
    ra = []

    def di(n):
        if n["type"] == "ARTICLE":
            ra.append(n["number"])
        for c in n.get("children", []):
            di(c)
    for n in sm.nodes:
        di(n)
    return ra


# ---------------------------------------------------------------- chọn tệp đường ống đọc

def _the(tm: Path, **them) -> dict:
    tm.mkdir(parents=True, exist_ok=True)
    return {"_tep": tm / f"{tm.name}.md", "doc_id": "GIA", "sha256": "ab" * 32, **them}


def _cham(tm: Path, *ten: str) -> None:
    tm.mkdir(parents=True, exist_ok=True)
    for t in ten:
        (tm / t).write_bytes(b"x")


def test_chon_ban_chuyen_doi_truoc_tep_goc(tmp_path):
    _cham(tmp_path / "a", "original.docx", "ban-chuyen-doi.docx")
    assert [p.name for p in thu_vien.tep_may_doc(_the(tmp_path / "a"))] == ["ban-chuyen-doi.docx"]


def test_thu_tu_phan_theo_so_khong_theo_chu(tmp_path):
    ten = [f"ban-chuyen-doi.{i}.docx" for i in (1, 2, 10)] + [f"original.{i}.doc" for i in (1, 2, 10)]
    _cham(tmp_path / "a", *ten)
    assert [p.name for p in thu_vien.tep_may_doc(_the(tmp_path / "a"))] == ten[:3]


def test_chi_co_doc_thi_chua_doc_duoc(tmp_path):
    _cham(tmp_path / "a", "original.doc")
    assert thu_vien.tep_may_doc(_the(tmp_path / "a")) == []


def test_dot_bien_thieu_mot_phan_bi_bat(tmp_path):
    _cham(tmp_path / "a", "ban-chuyen-doi.1.docx", "original.1.doc", "original.2.doc")
    with pytest.raises(thu_vien.LoiThuVien, match="tệp gốc"):
        thu_vien.tep_may_doc(_the(tmp_path / "a"))


def test_ngoai_le_so_phan_tt03_2021(tmp_path):
    """KHO-02 mục 14, PĐX-2026-068: TT 03/2021 có 2 bản chuyển đổi cho 3 tệp gốc (phần 3 là PDF)."""
    ten = ["ban-chuyen-doi.1.docx", "ban-chuyen-doi.2.docx", "original.1.doc", "original.2.doc", "original.3.pdf"]
    _cham(tmp_path / "03-2021-TT-BKHDT", *ten)
    assert [p.name for p in thu_vien.tep_may_doc(_the(tmp_path / "03-2021-TT-BKHDT"))] == ten[:2]


def test_dot_bien_ngoai_le_so_phan_chi_cho_thu_muc_da_ghi(tmp_path):
    ten = ["ban-chuyen-doi.1.docx", "ban-chuyen-doi.2.docx", "original.1.doc", "original.2.doc", "original.3.pdf"]
    _cham(tmp_path / "25-2023-TT-BKHDT", *ten)
    with pytest.raises(thu_vien.LoiThuVien, match="tệp gốc"):
        thu_vien.tep_may_doc(_the(tmp_path / "25-2023-TT-BKHDT"))


def test_dot_bien_ngoai_le_van_bat_thieu_phan_doc(tmp_path):
    _cham(tmp_path / "03-2021-TT-BKHDT", "ban-chuyen-doi.1.docx", "original.1.doc", "original.2.doc", "original.3.pdf")
    with pytest.raises(thu_vien.LoiThuVien, match="tệp gốc"):
        thu_vien.tep_may_doc(_the(tmp_path / "03-2021-TT-BKHDT"))


def test_dot_bien_the_thieu_ma_bam_phan_bi_bat(tmp_path):
    _cham(tmp_path / "a", "ban-chuyen-doi.docx", "original.doc")
    with pytest.raises(thu_vien.LoiThuVien, match="thiếu mã băm"):
        thu_vien.tep_doc_cua_the(_the(tmp_path / "a", sha256_cac_phan=["original.doc:" + "cd" * 32]))


def test_ma_bam_lay_tu_sha256_cac_phan(tmp_path):
    _cham(tmp_path / "a", "ban-chuyen-doi.docx", "original.doc")
    the = _the(tmp_path / "a", sha256_cac_phan=["ban-chuyen-doi.docx:" + "EF" * 32, "original.doc:" + "cd" * 32])
    assert thu_vien.tep_doc_cua_the(the) == [{"tep": "ban-chuyen-doi.docx", "sha256": "ef" * 32}]


# ---------------------------------------------------------------- nối hai số Công báo

def _hai_phan(tmp_path: Path, phan_2_dau: tuple = ("Số 3 + 4", "(Tiếp theo Công báo số 1 + 2)"), xem_tiep: bool = True):
    goc = tmp_path / "goc" / "ND1-2026-CP"
    a = _docx(goc / "ban-chuyen-doi.1.docx",
              _p("Chương I", True), _p("TÊN CHƯƠNG", True), _p("Điều 1. A", True), _p("1. Khoản một."),
              *([_p("(Xem tiếp Công báo số 3 + 4)")] if xem_tiep else []))
    b = _docx(goc / "ban-chuyen-doi.2.docx",
              *[_p(x) for x in phan_2_dau], _p("Chương I"), _p("TÊN CHƯƠNG"),
              _p("2. Khoản hai."), _p("Điều 2. B", True))
    meta = {"sha256": "cd" * 32, "type": "NGHI_DINH", "nhom": "1-qppl",
            "tep_doc": [{"tep": "ban-chuyen-doi.1.docx", "sha256": a}, {"tep": "ban-chuyen-doi.2.docx", "sha256": b}]}
    return IngestEngine(tmp_path / "goc", tmp_path / "ra"), meta


def test_noi_hai_phan_khong_tao_chuong_lap_va_giu_du_chu(tmp_path):
    may, meta = _hai_phan(tmp_path)
    d = may.ingest_document("ND1-2026-CP", meta, {})
    assert [n["number"] for n in d["nodes"] if n["type"] == "CHAPTER"] == ["I"]
    dieu = d["nodes"][1]["children"]
    assert [x["number"] for x in dieu] == ["1", "2"]
    assert [k["number"] for k in dieu[0]["children"]] == ["1", "2"]
    noi = [b["text"] for b in dieu[0]["children"][0]["blocks"] if b.get("noi_cong_bao")]
    assert noi == ["(Xem tiếp Công báo số 3 + 4)", "Số 3 + 4", "(Tiếp theo Công báo số 1 + 2)", "Chương I", "TÊN CHƯƠNG"]
    assert d["nguon_tep"]["cac_phan"] == meta["tep_doc"] and d["nguon_tep"]["sha256"] == meta["sha256"]


def test_dot_bien_phan_sau_thieu_dong_tiep_theo_bi_bat(tmp_path):
    may, meta = _hai_phan(tmp_path, phan_2_dau=("Số 3 + 4",))
    with pytest.raises(ValueError, match="Tiếp theo"):
        may.ingest_document("ND1-2026-CP", meta, {})


def test_dot_bien_phan_truoc_thieu_dong_xem_tiep_bi_bat(tmp_path):
    may, meta = _hai_phan(tmp_path, xem_tiep=False)
    with pytest.raises(ValueError, match="Xem tiếp"):
        may.ingest_document("ND1-2026-CP", meta, {})


def test_dot_bien_sua_phan_hai_bi_bat(tmp_path):
    may, meta = _hai_phan(tmp_path)
    tep = tmp_path / "goc" / "ND1-2026-CP" / "ban-chuyen-doi.2.docx"
    tep.write_bytes(tep.read_bytes() + b"0")
    with pytest.raises(ValueError, match="SHA-256"):
        may.ingest_document("ND1-2026-CP", meta, {})


def test_gate1_kiem_ma_bam_tung_phan(tmp_path):
    goc = tmp_path / "a.docx"
    bam = _docx(goc, _p("x"))
    v = StructureValidator("X", {}, goc, tmp_path / "khong-co", cac_tep=[(goc, bam)])
    assert v._check_sha256_integrity()["status"] == "PASS"
    v.cac_tep = [(goc, bam), (goc, "00" * 32)]
    assert v._check_sha256_integrity()["status"] == "FAIL"


def test_dot_bien_a1_lech_danh_sach_phan_bi_bat(tmp_path):
    (tmp_path / "data" / "config").mkdir(parents=True)
    (tmp_path / "data" / "documents").mkdir()
    (tmp_path / "data" / "config" / "ingest_rules.json").write_text(json.dumps({"thu_vien": {"duong_dan": "x"}}), encoding="utf-8")
    phan = [{"tep": "ban-chuyen-doi.docx", "sha256": "ef" * 32}]
    (tmp_path / "data" / "config" / "metadata.json").write_text(
        json.dumps({"L1-2026-QH16": {"sha256": "ab" * 32, "tep_doc": phan}}), encoding="utf-8")

    def chay(cac_phan):
        (tmp_path / "data" / "documents" / "L1-2026-QH16.json").write_text(
            json.dumps({"nguon_tep": {"nguon": "thu_vien", "sha256": "ab" * 32, "cac_phan": cac_phan}}), encoding="utf-8")
        return kiem_cong.a1_gd1_doc_thu_vien(tmp_path)["ket_qua"]  # K2 (E-K2-04): A1 không còn nhận kết quả C1–C11

    assert chay(phan) == kiem_cong.DAT
    assert chay([{"tep": "ban-chuyen-doi.docx", "sha256": "00" * 32}]) == kiem_cong.KHONG_DAT


# ---------------------------------------------------------------- tiêu đề

def test_ten_chuong_cung_doan_khong_nuot_dieu_dau_chuong():
    sm = _sm_tu(_p("Chương I TÊN CHƯƠNG", True), _p("Điều 1. A", True))
    assert _dieu(sm) == ["1"] and sm.nodes[1]["title"] == "TÊN CHƯƠNG"


def test_tieu_de_khong_dam_nhan_khi_dung_so_ke_tiep():
    sm = _sm_tu(_p("Điều 1. A", True), _p("Điều 2. B"), _p("Chương I"), _p("TÊN"), _p("Điều 3. C"))
    assert _dieu(sm) == ["1", "2", "3"]


def test_dot_bien_dieu_khong_dam_sai_so_khong_thanh_tieu_de():
    sm = _sm_tu(_p("Điều 1. A", True), _p("Điều 7. Nhắc tới trong câu"))
    assert _dieu(sm) == ["1"]


def test_doan_trich_sua_doi_van_khong_thanh_dieu():
    sm = _sm_tu(_p("Điều 1. A", True), _p("“Điều 2. Trích"), _p("Nội dung.”"), _p("Điều 2. B"))
    assert _dieu(sm) == ["1", "2"]


def test_khoan_in_sai_so_giu_chu_doi_ma():
    body = etree.fromstring(f'<w:body xmlns:w="{W_NS}">' + _p("Điều 1. A", True) + _p("1. Một.") + _p("2. Hai.") + _p("1. In sai số.") + "</w:body>")
    sm = DocumentStateMachine("ND1-2026-CP", "NGHI_DINH", {}, khoan_lech_so={"1": {"2": "3"}})
    for c in con_than_van_ban(body):
        sm.feed_paragraph(c)
    k = sm.current_article["children"]
    assert [x["number"] for x in k] == ["1", "2", "3"] and k[2]["so_in"] == "1"
    assert k[2]["id"].endswith("::K3") and k[2]["blocks"][0]["text"] == "1. In sai số."


def test_dot_bien_khong_khai_khoan_lech_so_bi_bat_trung_ma():
    sm = _sm_tu(_p("Điều 1. A", True), _p("1. Một."), _p("2. Hai."), _p("1. In sai số."))
    ma = [x["id"] for x in sm.current_article["children"]]
    with pytest.raises(ValueError, match="Duplicate"):
        ids.assert_unique(ma)


def test_khoan_go_thieu_dau_cach_van_thanh_khoan():
    """Luật 144/2025 Điều 1: tệp gốc in "32.Sửa đổi, bổ sung khoản 1 Điều 49 như sau:" (thiếu dấu cách)."""
    sm = _sm_tu(_p("Điều 1. A", True), _p("31. Ba mốt."), _p("32.Sửa đổi khoản 1."), _p("33. Ba ba."))
    k = sm.current_article["children"]
    assert [x["number"] for x in k] == ["31", "32", "33"]
    assert k[1]["blocks"][0]["text"] == "32.Sửa đổi khoản 1."


@pytest.mark.parametrize("chu", ["2.5 triệu đồng.", "1.1.2026 là ngày.", "3.trường hợp chữ thường."])
def test_dot_bien_so_thap_phan_ngay_chu_thuong_khong_thanh_khoan(chu):
    sm = _sm_tu(_p("Điều 1. A", True), _p("1. Một."), _p(chu))
    assert [x["number"] for x in sm.current_article["children"]] == ["1"]


def _sm_ngoac(khai, *than):
    body = etree.fromstring(f'<w:body xmlns:w="{W_NS}">' + "".join(than) + "</w:body>")
    sm = DocumentStateMachine("ND1-2026-CP", "NGHI_DINH", {}, ngoac_thieu_dong=khai)
    for c in con_than_van_ban(body):
        sm.feed_paragraph(c)
    return sm


_THAN_NGOAC = (_p("Điều 1. A", True), _p("1. Sửa khoản 3 như sau:"), _p("a) Sửa đoạn đầu như sau:"),
               _p("“Đoạn trích quên đóng ngoặc."), _p("b) Sửa khoản 4 như sau:"), _p("“4. Nội dung mới.”."),
               _p("2. Sửa Điều 5."))


def test_ngoac_thieu_dong_khai_dich_danh():
    """NĐ 239/2025: đoạn trích mở “ mà bản Công báo không có ”; khai đoạn cuối để máy đóng đoạn trích ở đó."""
    sm = _sm_ngoac([{"doan": "“Đoạn trích quên đóng ngoặc."}], *_THAN_NGOAC)
    k = sm.current_article["children"]
    assert [x["number"] for x in k] == ["1", "2"]
    assert [x["number"] for x in k[0]["children"]] == ["a", "b"]


def test_dot_bien_khong_khai_ngoac_thieu_thi_nuot_diem_sau():
    sm = _sm_ngoac(None, *_THAN_NGOAC)
    assert [x["number"] for x in sm.current_article["children"][0]["children"]] == ["a"]


def test_dot_bien_khai_doan_co_ngoac_dong_bi_bat():
    with pytest.raises(ValueError, match="ngoac_thieu_dong"):
        _sm_ngoac([{"doan": "“4. Nội dung mới.”."}], *_THAN_NGOAC)


def test_so_la_ma():
    assert [so_la_ma(x) for x in ("I", "IV", "IX", "XIV", "XVI")] == [1, 4, 9, 14, 16]


# ---------------------------------------------------------------- khối Word, bảng, cảnh báo

def test_doan_boc_trong_sdt_duoc_doc():
    sm = _sm_tu(_p("Điều 1. A", True), f"<w:sdt><w:sdtContent>{_p('Câu trong khối.')}</w:sdtContent></w:sdt>")
    assert extract_canonical_texts({"nodes": sm.nodes}) == ["Điều 1. A", "Câu trong khối."]


@pytest.mark.parametrize("dong_le", [
    "<w:trPr><w:gridBefore w:val='1'/></w:trPr><w:tc><w:p><w:r><w:t>b</w:t></w:r></w:p></w:tc>",
    "<w:trPr><w:gridAfter w:val='1'/></w:trPr><w:tc><w:p><w:r><w:t>b</w:t></w:r></w:p></w:tc>",
])
def test_dong_bang_co_o_bo_trong_du_cot(dong_le):
    bang = ("<w:tbl><w:tblGrid><w:gridCol/><w:gridCol/></w:tblGrid>"
            "<w:tr><w:tc><w:p><w:r><w:t>a</w:t></w:r></w:p></w:tc><w:tc><w:p/></w:tc></w:tr>"
            f"<w:tr>{dong_le}</w:tr></w:tbl>")
    sm = _sm_tu(_p("Điều 1. A", True), bang)
    dong = sm.current_article["blocks"][1]["rows"][1]["cells"]
    assert sum(c["colspan"] for c in dong) == 2 and len(dong) == 2


@pytest.mark.parametrize("chu,trang_thai", [("", "PASS"), ("Chữ giấu", "FAIL")])
def test_khung_chu_chi_chan_khi_co_chu(tmp_path, chu, trang_thai):
    t = f"<w:t>{chu}</w:t>" if chu else ""
    tep = tmp_path / "a.docx"
    _docx(tep, f"<w:p><w:r><w:pict><w:txbxContent><w:p><w:r>{t}</w:r></w:p></w:txbxContent></w:pict></w:r></w:p>")
    _, canh_bao = docx_text.raw_paragraphs_nhieu([tep])
    v = StructureValidator("X", {}, tep, tmp_path / "khong-co")
    assert canh_bao["textbox"] == 1 and v._check_xml_warnings(canh_bao)["status"] == trang_thai


def test_mau_that_nghi_dinh_168_hai_phan_du_dieu():
    cac_the = thu_vien.doc_tat_ca_the()
    the = cac_the["ND168-2025-CP"]
    meta = {"sha256": the["sha256"], "type": "NGHI_DINH", "nhom": the["nhom"], "tep_doc": thu_vien.tep_doc_cua_the(the)}
    cac_tep = thu_vien.tep_doc_theo_meta("ND168-2025-CP", meta, cac_the=cac_the)
    assert [t.name for t, _ in cac_tep] == ["ban-chuyen-doi.1.docx", "ban-chuyen-doi.2.docx"]
    assert thu_vien.tep_mang_sha256(the).name == "original.1.doc"
