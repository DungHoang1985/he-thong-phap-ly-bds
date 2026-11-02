"""Chuyển tệp thô (.doc, .docx, PDF có lớp chữ, PDF scan) sang Markdown để đọc, kiểm.

    python chuyen_doi_tep.py doi vao.docx --ra thu-muc [--tham-chieu ban-doi-chieu.docx]
    python chuyen_doi_tep.py ghep thu-muc/ten.md [--tham-chieu ban-doi-chieu.docx]

Trang scan không có chữ máy đọc được: `doi` xuất ảnh trang vào `anh-trang\\` và để dấu
`<!-- CHO-DOC trang N -->`; người hoặc Claude đọc ảnh, ghi `doc-trang\\trang-NNN.md`, rồi `ghep`.
Kết quả chỉ để đọc, đối chiếu; không phải bản vào kho, không làm căn cứ trích dẫn.
Lối ra: 0 đạt, 2 cần người xem (xem `<ten>.bao-cao.json`), 1 lỗi.
Cần `requirements-chuyen-doi.txt`; đường ống và cổng không dùng công cụ này.
"""
import argparse
import csv
import difflib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.so_tu_dong import doi as doi_so_tu_dong

GIAY_CHO_WORD = 120
DPI_ANH = 200
CHU_TOI_DA_TRANG_SCAN = 300  # trang scan có thể mang dòng chữ của chữ ký số
ANH_PHU_TRANG_SCAN = 0.8
SAN_KHOP_TU = 0.99
DAY_DIEM = "abcdđeghiklmnopqrstuvxy"
DAU_CHO = "<!-- CHO-DOC trang {} -->"
RE_CHO = re.compile(r"<!-- CHO-DOC trang (\d+) -->")
RE_DIEU = re.compile(r"^Điều (\d+)[.:]?(?:\s|$)")
RE_KHOAN = re.compile(r"^(\d+)\.(?!\d)")
RE_DIEM = re.compile(r"^([a-zđ])\)")
RE_HET_PHAN_DIEU = re.compile(r"^(PHỤ LỤC|Phụ lục [IVX\d]|Mẫu [A-Z\d])")


def nhan_loai(p):
    """Loại tệp theo nội dung, không tin đuôi tên."""
    p = Path(p)
    with open(p, "rb") as f:
        dau = f.read(8)
    if dau.startswith(b"%PDF"):
        return "pdf"
    if dau.startswith(b"\xd0\xcf\x11\xe0"):
        return "doc"
    if dau.startswith(b"PK"):
        with zipfile.ZipFile(p) as z:
            if "word/document.xml" in z.namelist():
                return "docx"
    raise ValueError(f"không nhận được loại tệp: {p.name}")


def cac_tien_trinh_word():
    ra = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WINWORD.EXE", "/FO", "CSV", "/NH"],
                        capture_output=True, text=True, check=False).stdout
    return {int(h[1]) for h in csv.reader(io.StringIO(ra)) if len(h) > 1 and h[1].isdigit()}


def docx_da_luu_xong(p):
    try:
        with zipfile.ZipFile(p) as z:
            return "word/document.xml" in z.namelist() and z.testzip() is None
    except (OSError, zipfile.BadZipFile):
        return False


def doi_doc(vao, ra, cho=GIAY_CHO_WORD):
    """.doc → .docx bằng một Word riêng, trên bản chép.

    Word có khi lưu xong rồi treo lúc đóng: có tệp đủ là xong. Chỉ dừng đúng Word này, Word của anh giữ nguyên.
    """
    ra = Path(ra).resolve()
    ban_chep = ra.with_name(f"{ra.stem}-goc.doc")
    shutil.copyfile(vao, ban_chep)
    truoc = cac_tien_trinh_word()
    ps1 = Path(__file__).with_name("doi_doc.ps1")
    tt = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
                           str(ban_chep), str(ra)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    het_gio = time.monotonic() + cho
    moi = set()
    while tt.poll() is None and time.monotonic() < het_gio and not docx_da_luu_xong(ra):
        moi |= cac_tien_trinh_word() - truoc
        time.sleep(0.5)
    xong = docx_da_luu_xong(ra)
    if tt.poll() is None:
        tt.kill()
    for pid in moi | (cac_tien_trinh_word() - truoc):
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, check=False)
    if not xong:
        raise TimeoutError(f"Word không đổi xong trong {cho} giây: {Path(vao).name}")


def docx_sang_md(vao):
    from markitdown import MarkItDown
    with tempfile.TemporaryDirectory() as tam:
        so = Path(tam) / "so-thanh-chu.docx"
        ds = doi_so_tu_dong(vao, so)
        return MarkItDown().convert(str(so)).text_content, len(ds)


def phan_loai_trang(so_chu, anh_phu):
    if anh_phu >= ANH_PHU_TRANG_SCAN:
        return "scan" if so_chu < CHU_TOI_DA_TRANG_SCAN else "chu_tren_anh"
    return "chu" if so_chu else "trong"


def pdf_sang_md(vao, ra):
    """Lớp chữ lấy trực tiếp; trang scan xuất ảnh, để dấu chờ đọc."""
    import pymupdf
    ten = Path(ra).stem
    thu_muc = Path(ra).parent
    cac_phan, cac_trang = [], []
    with pymupdf.open(vao) as d:
        for i, tr in enumerate(d, 1):
            chu = tr.get_text().strip()
            anh = sum(abs(pymupdf.Rect(a["bbox"]).get_area()) for a in tr.get_image_info())
            loai = phan_loai_trang(len(chu), anh / abs(tr.rect.get_area()))
            cac_trang.append({"trang": i, "loai": loai, "so_ky_tu": len(chu)})
            if loai == "scan":
                thu = thu_muc / "anh-trang" / ten
                thu.mkdir(parents=True, exist_ok=True)
                tr.get_pixmap(dpi=DPI_ANH).save(thu / f"trang-{i:03d}.png")
                cac_phan.append(DAU_CHO.format(i))
            elif chu:
                cac_phan.append(chu)
    return "\n\n".join(cac_phan), cac_trang


def lam_sach_dong(d):
    d = re.sub(r"^#+\s*", "", d.strip())
    d = d.replace("**", "").replace("__", "")
    return unicodedata.normalize("NFC", re.sub(r"^\*(.*)\*$", r"\1", d)).strip()


def ke_tiep_diem(c):
    i = DAY_DIEM.find(c)
    return DAY_DIEM[i + 1] if 0 <= i < len(DAY_DIEM) - 1 else None


def kiem_cau_truc(md):
    """Dãy Điều, khoản, điểm phải liền; câu dẫn ":" rồi "1." sau khoản khác là nghi điểm thành số."""
    canh_bao = []
    dieu, khoan, diem, truoc = None, None, None, ""
    cac_dieu = []
    trong_trich = False
    for tho in md.splitlines():
        d = lam_sach_dong(tho)
        if not d:
            continue
        if RE_HET_PHAN_DIEU.match(d):
            break
        # phần trích điều bị sửa không thuộc dãy của văn bản này
        mo = d.count("“") + (d.count('"') + 1) // 2
        dong = d.count("”") + d.count('"') // 2
        if trong_trich or d[0] in "\"“":
            trong_trich = dong <= mo if trong_trich else mo > dong
            truoc = d
            continue
        if m := RE_DIEU.match(d):
            so = int(m.group(1))
            if dieu is not None and so != dieu + 1:
                canh_bao.append(f"dãy Điều đứt: Điều {dieu} → Điều {so}")
            elif dieu is None and so != 1:
                canh_bao.append(f"Điều đầu tiên là Điều {so}")
            dieu, khoan, diem = so, None, None
            cac_dieu.append(so)
        elif dieu is not None and (m := RE_KHOAN.match(d)):
            so = int(m.group(1))
            if khoan is not None and so == 1 and truoc.endswith(":"):
                canh_bao.append(f"Điều {dieu}: nghi điểm a, b, c bị đổi thành số, sau khoản {khoan}")
            elif so != (khoan or 0) + 1:
                canh_bao.append(f"Điều {dieu}: dãy khoản đứt {khoan} → {so}")
            khoan, diem = so, None
        elif dieu is not None and (m := RE_DIEM.match(d)):
            c = m.group(1)
            mong = "a" if diem is None else ke_tiep_diem(diem)
            if c != mong:
                canh_bao.append(f"Điều {dieu} khoản {khoan}: dãy điểm đứt {diem} → {c}")
            diem = c
        truoc = d
    return {"so_dieu": len(cac_dieu), "dieu_cuoi": cac_dieu[-1] if cac_dieu else None, "canh_bao": canh_bao}


def cac_tu(s):
    s = unicodedata.normalize("NFC", s).replace("“", '"').replace("”", '"')
    return [t for t in re.sub(r"[*|#_`]", " ", s).split() if t.strip("-")]


def khop_tu(ban_doc, tham_chieu):
    """Tỉ lệ từ khớp theo thứ tự; bản đọc là phần trang nên lấy đoạn tham chiếu giống nhất."""
    a, b = cac_tu(ban_doc), cac_tu(tham_chieu)
    if not a or not b:
        return {"ty_le": 0.0, "so_tu": len(a), "khac": []}
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    khac = [(" ".join(a[i:j]), " ".join(b[k:l])) for op, i, j, k, l in sm.get_opcodes()
            if op in ("replace", "delete")]
    trung = sum(m.size for m in sm.get_matching_blocks())
    return {"ty_le": round(trung / len(a), 4), "so_tu": len(a), "khac": khac[:50]}


def chu_cua_tep(p):
    p = Path(p)
    if p.suffix.lower() == ".md":
        return p.read_text(encoding="utf-8")
    return docx_sang_md(p)[0]


def lap_bao_cao(md, tep_ra, nguon, loai, trang=None, tham_chieu=None):
    con_cho = [int(x) for x in RE_CHO.findall(md)]
    bc = {"nguon": str(nguon), "loai": loai, "ra": str(tep_ra), "cau_truc": kiem_cau_truc(md),
          "trang_cho_doc": con_cho, "trang": trang or []}
    if tham_chieu:
        bc["doi_chieu"] = khop_tu(md, chu_cua_tep(tham_chieu))
    trang_tho = Counter(t["loai"] for t in bc["trang"])
    bc["can_nguoi_xem"] = bool(con_cho or bc["cau_truc"]["canh_bao"] or trang_tho["chu_tren_anh"]
                               or ("doi_chieu" in bc and bc["doi_chieu"]["ty_le"] < SAN_KHOP_TU))
    Path(tep_ra).with_suffix(".bao-cao.json").write_text(
        json.dumps(bc, ensure_ascii=False, indent=2), encoding="utf-8")
    return bc


def doi(vao, thu_muc, tham_chieu=None):
    vao, thu_muc = Path(vao), Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    ra = thu_muc / f"{vao.stem}.md"
    loai = nhan_loai(vao)
    trang = None
    if loai == "pdf":
        md, trang = pdf_sang_md(vao, ra)
    elif loai == "docx":
        md = docx_sang_md(vao)[0]
    else:
        with tempfile.TemporaryDirectory() as tam:
            docx = Path(tam) / f"{vao.stem}.docx"
            doi_doc(vao, docx)
            md = docx_sang_md(docx)[0]
    ra.write_text(md, encoding="utf-8")
    return lap_bao_cao(md, ra, vao, loai, trang, tham_chieu)


def ghep(tep_md, tham_chieu=None):
    """Thay dấu chờ bằng bản đọc từng trang trong doc-trang\\<ten>\\."""
    tep_md = Path(tep_md)
    thu = tep_md.parent / "doc-trang" / tep_md.stem
    cu = json.loads(tep_md.with_suffix(".bao-cao.json").read_text(encoding="utf-8"))

    def thay(m):
        p = thu / f"trang-{int(m.group(1)):03d}.md"
        return p.read_text(encoding="utf-8").strip() if p.exists() else m.group(0)

    md = RE_CHO.sub(thay, tep_md.read_text(encoding="utf-8"))
    tep_md.write_text(md, encoding="utf-8")
    return lap_bao_cao(md, tep_md, cu["nguon"], cu["loai"], cu["trang"], tham_chieu)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    lenh = ap.add_subparsers(dest="lenh", required=True)
    a_doi = lenh.add_parser("doi")
    a_doi.add_argument("vao")
    a_doi.add_argument("--ra", required=True)
    a_doi.add_argument("--tham-chieu")
    a_ghep = lenh.add_parser("ghep")
    a_ghep.add_argument("tep_md")
    a_ghep.add_argument("--tham-chieu")
    a = ap.parse_args()
    try:
        kq = doi(a.vao, a.ra, a.tham_chieu) if a.lenh == "doi" else ghep(a.tep_md, a.tham_chieu)
    except (OSError, ValueError, RuntimeError, TimeoutError, zipfile.BadZipFile) as e:
        print(f"LỖI: {e}", file=sys.stderr)
        sys.exit(1)
    ct = kq["cau_truc"]
    print(f"{kq['loai']}: {ct['so_dieu']} Điều, {len(ct['canh_bao'])} cảnh báo, "
          f"{len(kq['trang_cho_doc'])} trang chờ đọc" +
          (f", khớp từ {kq['doi_chieu']['ty_le']:.2%}" if "doi_chieu" in kq else ""))
    sys.exit(2 if kq["can_nguoi_xem"] else 0)
