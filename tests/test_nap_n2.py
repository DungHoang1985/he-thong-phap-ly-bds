"""tests/test_nap_n2.py
Ba khai báo mới của cau_truc_van_ban.json khi nạp đợt N2 (cụm Đất đai, 06/12/2026; hai AI kiểm toán chọn 1A, 2A —
kiem-toan-ai/ket-qua/2026-12-06_0630_03-n2-ba-cach-nap):
- khoan_khong_tach_diem: khoản có tiểu mục «1.1.», «1.2.» đánh điểm lại từ a (NĐ 103/2024 Điều 14, 36 khoản 1);
- diem_bo_chu: văn bản gốc in thiếu một chữ điểm (NĐ 103/2024 Điều 39 khoản 3: d) rồi e));
- khung_chu_da_kiem: khung chữ có chữ chỉ qua Gate 1 khi khai đúng chữ từng khung (NĐ 151/2025 phần 3);
và sửa raw_paragraphs không đọc chữ khung hai lần. Ca tên có 'dot_bien': khai sai hoặc làm hỏng dữ liệu, máy phải bắt."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

from lxml import etree
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import docx_text, thu_vien
from scripts.ingest import DocumentStateMachine, con_than_van_ban
from scripts.validate_structure import StructureValidator

W_NS = docx_text.W_NS


def _p(chu: str, dam: bool = False) -> str:
    rpr = "<w:rPr><w:b/></w:rPr>" if dam else ""
    return f"<w:p><w:r>{rpr}<w:t>{chu}</w:t></w:r></w:p>"


def _sm(khai: list[str] | None, *than: str) -> DocumentStateMachine:
    body = etree.fromstring(f'<w:body xmlns:w="{W_NS}">{"".join(than)}</w:body>')
    sm = DocumentStateMachine("ND1-2026-CP", "NGHI_DINH", {}, khoan_khong_tach_diem=khai)
    for c in con_than_van_ban(body):
        sm.feed_paragraph(c)
    return sm


_THAN_TIEU_MUC = (_p("Điều 1. A", True), _p("1. Trường hợp sau:"), _p("1.1. Tiểu mục một:"), _p("a) Điểm một."),
                  _p("a1) Ý nhỏ."), _p("b) Điểm hai."), _p("1.2. Tiểu mục hai:"), _p("a) Điểm ba."),
                  _p("2. Khoản hai:"), _p("a) Điểm của khoản hai."))


def test_khoan_khong_tach_diem_giu_chu_trong_khoan():
    sm = _sm(["D1::K1"], *_THAN_TIEU_MUC)
    k1, k2 = sm.current_article["children"]
    assert k1["children"] == [] and [b["text"] for b in k1["blocks"]] == [
        "1. Trường hợp sau:", "1.1. Tiểu mục một:", "a) Điểm một.", "a1) Ý nhỏ.", "b) Điểm hai.",
        "1.2. Tiểu mục hai:", "a) Điểm ba."]
    assert [p["id"] for p in k2["children"]] == ["ND1-2026-CP::D1::K2::P-a"]
    assert sm.khoan_khong_tach_diem_da_gap == {"D1::K1"}


def test_dot_bien_khong_khai_thi_trung_ma_diem():
    sm = _sm(None, *_THAN_TIEU_MUC)
    ma = [p["id"] for p in sm.current_article["children"][0]["children"]]
    assert ma.count("ND1-2026-CP::D1::K1::P-a") == 2  # không khai → hai điểm a trùng mã (ingest dừng ở bước kiểm mã)


def test_khai_dung_khong_bao_loi():
    assert _sm(["D1::K1"], *_THAN_TIEU_MUC).loi_khoan_khong_tach_diem() == ""


def test_dot_bien_khai_khoan_khong_co_diem_khong_duoc_dung():
    sm = _sm(["D1::K1", "D1::K3"], *_THAN_TIEU_MUC)
    assert sm.loi_khoan_khong_tach_diem() == "khoản không có đoạn điểm nào: ['D1::K3']"


def test_dot_bien_khai_khoan_diem_khong_lap_chu():
    """Khoản 2 có điểm a) bình thường (không đánh lại từ a): khai vào là sai, nạp phải dừng."""
    sm = _sm(["D1::K1", "D1::K2"], *_THAN_TIEU_MUC)
    assert sm.loi_khoan_khong_tach_diem() == "khoản không có chữ điểm lặp lại: ['D1::K2']"


def _cay(*chu_diem: str) -> dict:
    diem = [{"id": f"X::D1::K1::P-{c}", "type": "POINT", "number": c, "children": []} for c in chu_diem]
    return {"nodes": [{"id": "X::D1", "type": "ARTICLE", "number": "1", "children": [
        {"id": "X::D1::K1", "type": "CLAUSE", "number": "1", "children": diem}]}]}


@pytest.mark.parametrize("khai,chu_diem,trang_thai", [
    ({"D1::K1": ["đ"]}, ("a", "b", "c", "d", "e"), "PASS"),          # NĐ 103/2024 Điều 39 khoản 3
    (None, ("a", "b", "c", "d", "e"), "FAIL"),                        # dot_bien: không khai → vẫn chặn
    ({"D1::K1": ["đ"]}, ("a", "b", "c", "d", "đ", "e"), "FAIL"),     # dot_bien: khai chỗ không bỏ chữ
    ({"D1::K2": ["đ"]}, ("a", "b", "c", "d", "e"), "FAIL"),          # dot_bien: khai sai khoản
    ({"D1::K1": ["đ"]}, ("a", "b", "d", "e"), "FAIL"),               # dot_bien: thiếu chữ khác (c) vẫn chặn
])
def test_diem_bo_chu_chi_qua_khi_khai_dung_cho(khai, chu_diem, trang_thai):
    v = StructureValidator("X", {"diem_bo_chu": khai} if khai else {}, Path("khong-co"), Path("khong-co"))
    assert v._check_structural_continuity(_cay(*chu_diem))["status"] == trang_thai


# ---------------------------------------------------------------- khung chữ

def _docx(tep: Path, *than: str) -> None:
    xml = f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(than)}</w:body></w:document>'
    with zipfile.ZipFile(tep, "w") as z:
        z.writestr("word/document.xml", xml)


def _khung(*doan: str) -> str:
    trong = "".join(_p(d) for d in doan)
    return f"<w:r><w:pict><w:txbxContent>{trong}</w:txbxContent></w:pict></w:r>"


def _tep_khung(tmp_path: Path) -> Path:
    tep = tmp_path / "a.docx"
    _docx(tep, _p("Điều 1. A", True),
          f"<w:p>{_khung('Tỉnh (TP):....', 'Xã:....')}<w:r><w:t>Mẫu số 1. BẢNG</w:t></w:r></w:p>",
          f"<w:p>{_khung('Khu CNC:....')}</w:p>")
    return tep


def test_raw_paragraphs_chu_khung_la_doan_rieng_sau_doan_chua_khung(tmp_path):
    """Điều kiện kiểm toán Gemini 06/12/2026: chữ khung không dính vào đoạn chứa khung (tiêu đề «Mẫu số»), không đọc
    hai lần; đoạn của khung đứng ngay sau đoạn chứa khung."""
    doan, canh_bao = docx_text.raw_paragraphs(str(_tep_khung(tmp_path)))
    assert doan == ["Điều 1. A", "Mẫu số 1. BẢNG", "Tỉnh (TP):....", "Xã:....", "Khu CNC:...."]
    assert canh_bao["khung_chu"] == [["Tỉnh (TP):....", "Xã:...."], ["Khu CNC:...."]]


def test_bo_nap_doc_khung_cung_thu_tu_voi_bo_doc_chu(tmp_path):
    """ingest (đoạn thân + đoạn khung, cả trong ô bảng) cho cùng dãy chữ với raw_paragraphs — Gate 1 text_invariant."""
    from scripts.ingest import XmlHelper
    tep = tmp_path / "c.docx"
    o_bang = f"<w:tbl><w:tr><w:tc><w:p>{_khung('Trong ô')}<w:r><w:t>Ô một</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
    _docx(tep, _p("Điều 1. A", True), f"<w:p>{_khung('Tỉnh:..', 'Xã:..')}<w:r><w:t>Mẫu số 2</w:t></w:r></w:p>", o_bang)
    doan, _ = docx_text.raw_paragraphs(str(tep))
    with zipfile.ZipFile(tep) as z:
        goc = etree.fromstring(z.read("word/document.xml"))
    nap = [XmlHelper.extract_p_text(q) for p in goc.iter(f"{{{W_NS}}}p")
           if not any(a.tag == f"{{{W_NS}}}txbxContent" for a in p.iterancestors())
           for q in [p, *XmlHelper.doan_khung(p)]]
    assert [x for x in nap if x] == doan == ["Điều 1. A", "Mẫu số 2", "Tỉnh:..", "Xã:..", "Ô một", "Trong ô"]


def test_dot_bien_doc_ca_chu_khung_trong_doan_chua_khung_thi_lech(tmp_path):
    """Cách đọc cũ (p.iter() đi qua cả khung) cho đoạn dính chữ khung — khác dãy của bộ đọc chữ, Gate 1 bắt được."""
    doan, _ = docx_text.raw_paragraphs(str(_tep_khung(tmp_path)))
    with zipfile.ZipFile(_tep_khung(tmp_path)) as z:
        goc = etree.fromstring(z.read("word/document.xml"))
    cu = [docx_text.norm_text("".join(t.text or "" for t in p.iter(f"{{{W_NS}}}t"))) for p in goc.iter(f"{{{W_NS}}}p")]
    assert "Tỉnh (TP):....Xã:....Mẫu số 1. BẢNG" in cu and docx_text.diff_sequences([x for x in cu if x], doan)


@pytest.mark.parametrize("khai,trang_thai", [
    ([["Tỉnh (TP):....", "Xã:...."], ["Khu CNC:...."]], "PASS"),
    (None, "FAIL"),                                                   # dot_bien: không khai
    ([["Tỉnh (TP):....", "Xã:...."]], "FAIL"),                        # dot_bien: khai thiếu một khung
    ([["Tỉnh (TP):....", "Xã:...."], ["Khu CNC:..."]], "FAIL"),       # dot_bien: sai một chữ
    ([["Khu CNC:...."], ["Tỉnh (TP):....", "Xã:...."]], "FAIL"),      # dot_bien: sai thứ tự
    ([["Tỉnh (TP):....", "Xã:...."], ["Khu CNC:...."], ["Thừa"]], "FAIL"),  # dot_bien: khai thừa
])
def test_khung_chu_da_kiem_chi_qua_khi_khai_dung_tung_khung(tmp_path, khai, trang_thai):
    _, canh_bao = docx_text.raw_paragraphs_nhieu([_tep_khung(tmp_path)])
    meta = {"khung_chu_da_kiem": {"chu": khai, "ghi_chu": "thử"}} if khai else {}
    v = StructureValidator("X", meta, Path("khong-co"), Path("khong-co"))
    assert v._check_xml_warnings(canh_bao)["status"] == trang_thai


def test_dot_bien_khai_khung_khi_tep_khong_co_khung(tmp_path):
    tep = tmp_path / "b.docx"
    _docx(tep, _p("Điều 1. A", True))
    _, canh_bao = docx_text.raw_paragraphs_nhieu([tep])
    v = StructureValidator("X", {"khung_chu_da_kiem": {"chu": [["Khu CNC:...."]]}}, Path("khong-co"), Path("khong-co"))
    assert v._check_xml_warnings(canh_bao)["status"] == "FAIL"


# ---------------------------------------------------------------- tệp thật của thư viện

def _cau_hinh() -> dict:
    return json.loads((ROOT / "data" / "config" / "cau_truc_van_ban.json").read_text(encoding="utf-8"))["van_ban"]


def test_khung_chu_that_nd151_khop_khai_va_la_doan_rieng():
    the = thu_vien.doc_tat_ca_the()["ND151-2025-CP"]
    meta = {"sha256": the["sha256"], "type": "NGHI_DINH", "nhom": the["nhom"], "tep_doc": thu_vien.tep_doc_cua_the(the)}
    cac_tep = [t for t, _ in thu_vien.tep_doc_theo_meta("ND151-2025-CP", meta)]
    doan, canh_bao = docx_text.raw_paragraphs_nhieu(cac_tep)
    khai = _cau_hinh()["ND151-2025-CP"]["khung_chu_da_kiem"]["chu"]
    assert canh_bao["khung_chu"] == khai and canh_bao["textbox_co_chu"] == len(khai) == 5
    for khung in khai:  # mỗi đoạn khung là một đoạn riêng; không đoạn nào dính chữ khung với chữ khác
        assert all(d in doan for d in khung)
    mau = [d for d in doan if d.startswith("Mẫu số") or "Mẫu số 3" in d]
    assert mau and not [d for d in mau if any(x in d for x in ("Tỉnh (TP)", "Khu CNC", "Xã/Phường"))]


def test_khai_n2_trong_cau_hinh():
    ch = _cau_hinh()
    assert ch["ND103-2024-CP"]["khoan_khong_tach_diem"] == ["D14::K1", "D36::K1"]
    assert ch["ND103-2024-CP"]["diem_bo_chu"] == {"D39::K3": ["đ"]}
    assert sum(1 for v in ch.values() if v.get("khung_chu_da_kiem")) == 1
