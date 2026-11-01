"""Đổi số tự động của Word trong .docx thành chữ thường, không cần mở Word.

Word lưu "Điều 22." dưới dạng đánh số tự động (numbering.xml), không nằm trong
chữ của đoạn; markitdown chỉ thấy danh sách nên mất nhãn. Công cụ này tính nhãn
từng đoạn theo numbering.xml + styles.xml, chèn nhãn vào đầu đoạn và tắt đánh số.

    python so_tu_dong.py vao.docx ra.docx [--nhan nhan.tsv]
"""
import argparse
import copy
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.docx_text import W_NS

W = "{%s}" % W_NS
ROMAN = ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
         (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))


def la_ma(n):
    kq = ""
    for gia_tri, chu in ROMAN:
        while n >= gia_tri:
            kq += chu
            n -= gia_tri
    return kq


def chu_cai(n):
    # Word: a…z, aa, bb… (lặp chữ, không theo kiểu Excel)
    lap = (n - 1) // 26 + 1
    return chr(ord("a") + (n - 1) % 26) * lap


def dinh_dang(n, kieu):
    if kieu in ("decimal", "decimalZero") or kieu is None:
        return f"{n:02d}" if kieu == "decimalZero" and n < 10 else str(n)
    if kieu == "lowerLetter":
        return chu_cai(n)
    if kieu == "upperLetter":
        return chu_cai(n).upper()
    if kieu == "lowerRoman":
        return la_ma(n)
    if kieu == "upperRoman":
        return la_ma(n).upper()
    if kieu == "none":
        return ""
    raise ValueError(f"kiểu số chưa hỗ trợ: {kieu}")


class SoDo:
    """Bảng đánh số của một tệp: num → abstractNum, mức, kiểu đoạn gắn số."""

    def __init__(self, z):
        ten = set(z.namelist())
        self.abstract, self.num, self.override = {}, {}, {}
        self.lien_ket_kieu = {}  # (abstractId, styleId) → ilvl
        if "word/numbering.xml" in ten:
            goc = ET.fromstring(z.read("word/numbering.xml"))
            for a in goc.findall(W + "abstractNum"):
                aid = a.get(W + "abstractNumId")
                muc = {}
                for lvl in a.findall(W + "lvl"):
                    il = int(lvl.get(W + "ilvl"))
                    muc[il] = lvl
                    ps = lvl.find(W + "pStyle")
                    if ps is not None:
                        self.lien_ket_kieu[(aid, ps.get(W + "val"))] = il
                self.abstract[aid] = muc
            for n in goc.findall(W + "num"):
                nid = n.get(W + "numId")
                self.num[nid] = n.find(W + "abstractNumId").get(W + "val")
                ghi_de = {}
                for o in n.findall(W + "lvlOverride"):
                    il = int(o.get(W + "ilvl"))
                    so = o.find(W + "startOverride")
                    lvl = o.find(W + "lvl")
                    ghi_de[il] = (int(so.get(W + "val")) if so is not None else None, lvl)
                self.override[nid] = ghi_de
        self.kieu = {}
        if "word/styles.xml" in ten:
            for s in ET.fromstring(z.read("word/styles.xml")).findall(W + "style"):
                self.kieu[s.get(W + "styleId")] = s
        self.dem = {}  # abstractId → {ilvl: giá trị}
        self.da_dat_lai = set()  # (numId, ilvl) đã áp startOverride

    def num_cua_kieu(self, sid):
        """numId, ilvl khai trong kiểu đoạn (đi theo chuỗi basedOn)."""
        da_qua = set()
        while sid and sid not in da_qua and sid in self.kieu:
            da_qua.add(sid)
            s = self.kieu[sid]
            np = s.find(f"{W}pPr/{W}numPr")
            if np is not None:
                ni, il = np.find(W + "numId"), np.find(W + "ilvl")
                return (ni.get(W + "val") if ni is not None else None,
                        int(il.get(W + "val")) if il is not None else None, sid)
            b = s.find(W + "basedOn")
            sid = b.get(W + "val") if b is not None else None
        return None, None, None

    def so_cua_doan(self, p):
        ppr = p.find(W + "pPr")
        np = ppr.find(W + "numPr") if ppr is not None else None
        nid = il = None
        if np is not None:
            a, b = np.find(W + "numId"), np.find(W + "ilvl")
            nid = a.get(W + "val") if a is not None else None
            il = int(b.get(W + "val")) if b is not None else None
        ps = ppr.find(W + "pStyle") if ppr is not None else None
        sid = ps.get(W + "val") if ps is not None else None
        if nid is None:
            nid2, il2, goc = self.num_cua_kieu(sid)
            nid = nid2
            if il is None:
                il = il2
            if nid and il is None:
                il = self.lien_ket_kieu.get((self.num.get(nid), goc), 0)
        if not nid or nid not in self.num:
            return None
        return nid, il or 0

    def nhan(self, nid, il):
        aid = self.num[nid]
        muc = self.abstract[aid]
        ghi_de = self.override.get(nid, {})

        def lvl_cua(i):
            o = ghi_de.get(i)
            return o[1] if o and o[1] is not None else muc.get(i)

        def bat_dau(i):
            o = ghi_de.get(i)
            if o and o[0] is not None:
                return o[0]
            lv = lvl_cua(i)
            s = lv.find(W + "start") if lv is not None else None
            return int(s.get(W + "val")) if s is not None else 1

        dem = self.dem.setdefault(aid, {})
        for i in ghi_de:
            if ghi_de[i][0] is not None and (nid, i) not in self.da_dat_lai and i == il:
                self.da_dat_lai.add((nid, i))
                dem.pop(i, None)
        dem[il] = dem[il] + 1 if il in dem else bat_dau(il)
        for i in [k for k in dem if k > il]:
            lv = lvl_cua(i)
            r = lv.find(W + "lvlRestart") if lv is not None else None
            if r is None or int(r.get(W + "val")) != 0:
                del dem[i]
        lv = lvl_cua(il)
        if lv is None:
            return ""
        nf = lv.find(W + "numFmt")
        if nf is not None and nf.get(W + "val") == "bullet":
            return ""
        mau = lv.find(W + "lvlText").get(W + "val") or ""

        def thay(m):
            i = int(m.group(1)) - 1
            lvi = lvl_cua(i)
            kieu = lvi.find(W + "numFmt").get(W + "val") if lvi is not None else "decimal"
            return dinh_dang(dem.get(i, bat_dau(i)), kieu)

        return re.sub(r"%(\d)", thay, mau).strip()


def cac_doan(goc):
    """Đoạn theo thứ tự tài liệu, bỏ phần dự phòng của hộp văn bản (mc:Fallback)."""
    def di(e):
        for c in list(e):
            if c.tag.endswith("}Fallback"):
                continue
            if c.tag == W + "p":
                yield c
            yield from di(c)
    return di(goc)


def chen_nhan(p, nhan):
    ppr = p.find(W + "pPr")
    if ppr is None:
        ppr = ET.Element(W + "pPr")
        p.insert(0, ppr)
    np = ppr.find(W + "numPr")
    if np is None:
        np = ET.SubElement(ppr, W + "numPr")
        ppr.remove(np)
        ppr.insert(1 if ppr.find(W + "pStyle") is not None else 0, np)
    for c in list(np):
        np.remove(c)
    ET.SubElement(np, W + "ilvl").set(W + "val", "0")
    ET.SubElement(np, W + "numId").set(W + "val", "0")
    if nhan:
        r = ET.Element(W + "r")
        # giữ định dạng lần chạy đầu để markitdown không tách nhãn khỏi tiêu đề in đậm
        dau = p.find(W + "r")
        if dau is not None and dau.find(W + "rPr") is not None:
            r.append(copy.deepcopy(dau.find(W + "rPr")))
        t = ET.SubElement(r, W + "t")
        t.text = nhan + " "
        t.set("xml:space", "preserve")
        p.insert(list(p).index(ppr) + 1, r)


def chu_doan(p):
    return "".join((t.text or "") for t in p.iter(W + "t"))


def doi(vao, ra):
    with zipfile.ZipFile(vao) as z:
        sd = SoDo(z)
        raw = z.read("word/document.xml")
        for m in re.finditer(rb'xmlns:(\w+)="([^"]+)"', raw[:20000]):
            ET.register_namespace(m.group(1).decode(), m.group(2).decode())
        goc = ET.fromstring(raw)
        ds = []
        for p in cac_doan(goc):
            so = sd.so_cua_doan(p)
            if so is None:
                continue
            nhan = sd.nhan(*so)
            ds.append((so[0], so[1], nhan, chu_doan(p)[:60]))
            chen_nhan(p, nhan)
        with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as o:
            for i in z.infolist():
                data = z.read(i.filename)
                if i.filename == "word/document.xml":
                    data = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(goc, encoding="utf-8")
                o.writestr(i, data)
    return ds


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("vao")
    ap.add_argument("ra")
    ap.add_argument("--nhan")
    a = ap.parse_args()
    ds = doi(a.vao, a.ra)
    if a.nhan:
        with open(a.nhan, "w", encoding="utf-8") as f:
            for nid, il, nhan, chu in ds:
                f.write(f"{nid}\t{il}\t{nhan}\t{chu}\n")
    print(f"{len(ds)} đoạn đánh số", file=sys.stderr)
