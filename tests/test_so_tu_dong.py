"""Kiểm thử đổi số tự động của Word thành chữ (scripts/so_tu_dong.py)."""
import types
import zipfile
from pathlib import Path

import pytest

from scripts.so_tu_dong import doi

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
NUMBERING = f"""<w:numbering {NS}>
<w:abstractNum w:abstractNumId="1">
  <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="TieuDeDieu"/><w:lvlText w:val="Điều %1."/></w:lvl>
  <w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%2."/></w:lvl>
  <w:lvl w:ilvl="2"><w:start w:val="1"/><w:numFmt w:val="lowerLetter"/><w:lvlText w:val="%3)"/></w:lvl>
</w:abstractNum>
<w:abstractNum w:abstractNumId="2">
  <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="-"/></w:lvl>
</w:abstractNum>
<w:abstractNum w:abstractNumId="3">
  <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="upperRoman"/><w:lvlText w:val="Chương %1"/></w:lvl>
</w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num>
<w:num w:numId="2"><w:abstractNumId w:val="2"/></w:num>
<w:num w:numId="3"><w:abstractNumId w:val="3"/></w:num>
<w:num w:numId="4"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="10"/></w:lvlOverride></w:num>
</w:numbering>"""
STYLES = f"""<w:styles {NS}>
<w:style w:type="paragraph" w:styleId="TieuDeDieu"><w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="ConKieu"><w:basedOn w:val="TieuDeDieu"/></w:style>
</w:styles>"""


def doan(chu, kieu=None, num=None, muc=None):
    ppr = ""
    if kieu:
        ppr += f'<w:pStyle w:val="{kieu}"/>'
    if num is not None:
        ppr += f'<w:numPr><w:ilvl w:val="{muc or 0}"/><w:numId w:val="{num}"/></w:numPr>'
    return f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:t>{chu}</w:t></w:r></w:p>"


def dung(tmp_path, than):
    vao = tmp_path / "vao.docx"
    with zipfile.ZipFile(vao, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{than}</w:body></w:document>")
        z.writestr("word/numbering.xml", NUMBERING)
        z.writestr("word/styles.xml", STYLES)
    ra = tmp_path / "ra.docx"
    return doi(str(vao), str(ra)), ra


def test_nhan_theo_kieu_doan_muc_va_dat_lai(tmp_path):
    ds, _ = dung(tmp_path, doan("A", "TieuDeDieu") + doan("k", num=1, muc=1) + doan("đ", num=1, muc=2)
                 + doan("đ", num=1, muc=2) + doan("B", "ConKieu") + doan("k", num=1, muc=1))
    assert [x[2] for x in ds] == ["Điều 1.", "1.", "a)", "b)", "Điều 2.", "1."]


def test_chu_duoc_chen_vao_doan_va_tat_so(tmp_path):
    _, ra = dung(tmp_path, doan("Phạm vi", "TieuDeDieu"))
    xml = zipfile.ZipFile(ra).read("word/document.xml").decode("utf-8")
    assert "Điều 1. " in xml
    assert 'w:val="0"' in xml
    assert xml.index("Điều 1. ") < xml.index("Phạm vi")


def test_gach_dau_dong_khong_co_nhan_va_khong_tang_dem(tmp_path):
    ds, _ = dung(tmp_path, doan("A", "TieuDeDieu") + doan("x", num=2) + doan("B", "TieuDeDieu"))
    assert [x[2] for x in ds] == ["Điều 1.", "", "Điều 2."]


def test_la_ma_va_num_id_0_bi_bo(tmp_path):
    ds, _ = dung(tmp_path, doan("I", num=3) + doan("II", num=3) + doan("không số", "TieuDeDieu", num=0))
    assert [x[2] for x in ds] == ["Chương I", "Chương II"]


def test_start_override_dat_lai_dem(tmp_path):
    ds, _ = dung(tmp_path, doan("A", num=1) + doan("B", num=4) + doan("C", num=4))
    assert [x[2] for x in ds] == ["Điều 1.", "Điều 10.", "Điều 11."]


def test_tep_khong_co_numbering_giu_nguyen(tmp_path):
    vao = tmp_path / "v.docx"
    with zipfile.ZipFile(vao, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{doan('Điều 1. A')}</w:body></w:document>")
    assert doi(str(vao), str(tmp_path / "r.docx")) == []


NGUON = (Path(__file__).resolve().parent.parent / "scripts" / "so_tu_dong.py").read_text(encoding="utf-8")


def ban_dot_bien(cu, moi):
    assert cu in NGUON
    m = types.ModuleType("so_tu_dong_dot_bien")
    m.__dict__["__file__"] = str(Path(__file__).resolve().parent.parent / "scripts" / "so_tu_dong.py")
    exec(compile(NGUON.replace(cu, moi, 1), "dot_bien", "exec"), m.__dict__)
    return m


@pytest.mark.parametrize("cu, moi", [
    ("dem[il] + 1 if il in dem", "dem[il] + 2 if il in dem"),
    ("if r is None or int(r.get(W + \"val\")) != 0:", "if r is not None:"),
    ("sid = b.get(W + \"val\") if b is not None else None", "sid = None"),
    ("if not nid or nid not in self.num:", "if not nid:"),
    ("dem.pop(i, None)", "pass"),
    ("if nf is not None and nf.get(W + \"val\") == \"bullet\":", "if False:"),
])
def test_dot_bien_bi_bat(tmp_path, cu, moi):
    m = ban_dot_bien(cu, moi)
    than = (doan("A", "TieuDeDieu") + doan("k", num=1, muc=1) + doan("B", "ConKieu") + doan("k", num=1, muc=1)
            + doan("x", num=2) + doan("bỏ", "TieuDeDieu", num=0) + doan("C", num=4))
    du_kien = ["Điều 1.", "1.", "Điều 2.", "1.", "", "Điều 10."]
    vao = tmp_path / "vao.docx"
    with zipfile.ZipFile(vao, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{than}</w:body></w:document>")
        z.writestr("word/numbering.xml", NUMBERING)
        z.writestr("word/styles.xml", STYLES)
    assert [x[2] for x in doi(str(vao), str(tmp_path / "goc.docx"))] == du_kien
    try:
        kq = [x[2] for x in m.doi(str(vao), str(tmp_path / "db.docx"))]
    except (KeyError, ValueError):
        return
    assert kq != du_kien
