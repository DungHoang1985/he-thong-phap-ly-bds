#!/usr/bin/env python3
"""
scripts/chon_lien_ket_kiem_tay.py — Chọn ngẫu nhiên có phân tầng các liên kết dẫn chiếu để người
dùng kiểm tay (cổng H1 trong QUY-TAC.md), sinh trang HTML kiểm tay và tệp JSON danh sách.

Hạt giống cố định nên chạy lại trên cùng dữ liệu cho đúng danh sách cũ.

    python scripts/chon_lien_ket_kiem_tay.py --ra ../ket-qua-gd1 --site site --so 30

Đầu vào (sau khi dựng): data/citations/citation_graph.json, data/citations/citations.json,
data/documents/*.json, data/config/registry.json, site/ (để xác nhận mọi neo có thật).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ids  # ids.py là nguồn duy nhất của neo HTML; nhập sau khi thêm đường dẫn scripts

TEN_NGAN = {"L143-2025-QH15": "Luật Đầu tư 143/2025", "ND96-2026-CP": "Nghị định 96/2026",
            "TT55-2026-BTC": "Thông tư 55/2026"}


def doc_json(p: Path):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


LOAI_NGAN = {"LUAT": "Luật", "NGHI_DINH": "Nghị định", "THONG_TU": "Thông tư", "NGHI_QUYET": "Nghị quyết",
             "QUYET_DINH": "Quyết định", "CONG_VAN": "Công văn"}


def nap_ten_ngan(reg: dict) -> None:
    """GĐ2b: tên ngắn của mọi văn bản trong kho ngữ liệu lấy từ registry ('Luật Đất đai 31/2024')."""
    for d in reg.get("documents", []):
        if d.get("status") != "IN_CORPUS" or d["doc_id"] in TEN_NGAN:
            continue
        so = "/".join((d.get("number") or "").split("/")[:2])
        loai = LOAI_NGAN.get(d.get("type", ""), "")
        ten = d.get("title") or d["doc_id"]
        if len(ten) > 60 or ten.lower().startswith(("luật sửa đổi", "nghị định quy định", "thông tư quy định")):
            ten = loai
        TEN_NGAN[d["doc_id"]] = f"{ten} {so}".strip()


def nhan_nut(node_id: str) -> str:
    """Đổi mã chuẩn sang lời thường: 'ND96-2026-CP::D25::K2::P-a' → 'Nghị định 96/2026 — Điều 25 khoản 2 điểm a'."""
    phan = node_id.split("::")
    van_ban = TEN_NGAN.get(phan[0], phan[0])
    loi = []
    for p in phan[1:]:
        if re.fullmatch(r"D\d+[a-z]?", p):
            loi.append(f"Điều {p[1:]}")
        elif re.fullmatch(r"K\d+[a-z]?", p):
            loi.append(f"khoản {p[1:]}")
        elif p.startswith("P-"):
            loi.append(f"điểm {'đ' if p[2:] == 'dd' else p[2:]}")
        elif p.startswith("CH-"):
            loi.append(f"Chương {p[3:]}")
        elif p.startswith("SEC-"):
            loi.append(f"Mục {p[4:]}")
        elif p.startswith("PL-"):
            loi.append(f"Phụ lục {p[3:]}")
        elif p.startswith("FM-"):
            loi.append(f"Mẫu {p[3:].replace('_', '.')}")
        elif re.fullmatch(r"T\d+", p):
            loi.append(f"bảng {p[1:]}")
        elif p == "PRE":
            loi.append("phần mở đầu")
        elif p == "TRL":
            loi.append("phần cuối")
        else:
            loi.append(p)
    return van_ban + (" — " + " ".join(loi) if loi else "")


def chi_muc_nut(docs: dict[str, dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}

    def duyet(o):
        if isinstance(o, dict):
            cid = o.get("canonical_id") or o.get("id")
            if isinstance(cid, str) and "::" in cid and cid not in out:
                out[cid] = o
            for v in o.values():
                duyet(v)
        elif isinstance(o, list):
            for v in o:
                duyet(v)
    for d in docs.values():
        duyet(d.get("nodes") or d.get("body") or [])
    return out


def van_ban_nut(nut: dict, toi_da: int = 220) -> str:
    chu: list[str] = []

    def gom(o):
        if isinstance(o, dict):
            if o.get("kind") == "para" and o.get("text"):
                chu.append(o["text"])
            for k in ("blocks", "rows", "cells"):
                for v in o.get(k, []) or []:
                    gom(v)
        elif isinstance(o, list):
            for v in o:
                gom(v)
    gom(nut.get("blocks", []))
    s = " ".join(chu).strip()
    return s if len(s) <= toi_da else s[:toi_da].rsplit(" ", 1)[0] + " …"


def neo_trong_site(site: Path) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for p in (site / "luat-dau-tu").glob("*.html"):
        out[p.name] = set(re.findall(r'\sid="([^"]+)"', p.read_text(encoding="utf-8", errors="replace")))
    return out


CAP_LON = 50  # v2.1 Gate 3 #4: cặp từ 50 cạnh trở lên là cặp lớn
# E-N2-07 (đợt N2, 34 cặp lớn: 68 > 60): tổng mẫu `lon-nho` tự nâng để mỗi cặp lớn vẫn đủ 2 liên kết và còn
# SO_CAP_NHO_TOI_THIEU cặp nhỏ: max(MAU_TOI_THIEU, 2 × số cặp lớn + SO_CAP_NHO_TOI_THIEU).
MAU_TOI_THIEU = 60
SO_CAP_NHO_TOI_THIEU = 12


def so_mau_lon_nho(tang: dict) -> int:
    """Tổng liên kết của mẫu `lon-nho` trên phân tầng `tang` (E-N2-07)."""
    lon = sum(1 for k in tang if len(tang[k]) >= CAP_LON)
    return max(MAU_TOI_THIEU, 2 * lon + min(SO_CAP_NHO_TOI_THIEU, len(tang) - lon))


def chia_chi_tieu(so: int, tang: dict, rng: random.Random, kieu: str = "deu") -> dict:
    """Số liên kết lấy ở mỗi cặp văn bản.

    "deu" (GĐ1): chia đều, phần dư cho các cặp đầu theo thứ tự tên.
    "lon-nho" (GĐ2b, khi số cặp nhiều hơn số liên kết): mỗi cặp lớn (≥ CAP_LON cạnh) 2 liên kết; phần còn
    lại rút ngẫu nhiên mỗi cặp nhỏ 1 liên kết, cặp giữa hai văn bản khác nhau trước, cặp trong cùng
    văn bản sau.
    """
    cap = sorted(tang)
    if kieu == "deu":
        chi_tieu = {k: so // len(cap) for k in cap}
        for k in cap[: so - sum(chi_tieu.values())]:
            chi_tieu[k] += 1
        return chi_tieu
    if kieu != "lon-nho":
        raise ValueError(f"kiểu phân tầng không có: {kieu}")
    chi_tieu = {k: 0 for k in cap}
    lon = [k for k in cap if len(tang[k]) >= CAP_LON]
    for k in lon:
        chi_tieu[k] = 2
    con = so - 2 * len(lon)
    if con < 0:
        raise ValueError(f"{len(lon)} cặp lớn cần {2 * len(lon)} liên kết, chỉ có {so}")
    nho_khac = [k for k in cap if k not in lon and k[0] != k[1]]
    nho_cung = [k for k in cap if k not in lon and k[0] == k[1]]
    rng.shuffle(nho_khac)
    rng.shuffle(nho_cung)
    for k in (nho_khac + nho_cung)[:con]:
        chi_tieu[k] = 1
    if sum(chi_tieu.values()) != so:
        raise ValueError(f"chỉ chia được {sum(chi_tieu.values())}/{so} liên kết")
    return chi_tieu


def chon(so: int | None, hat: int, kieu: str = "deu") -> tuple[list[dict], dict]:
    """`so` để trống (chỉ kiểu `lon-nho`): tổng tự tính bằng `so_mau_lon_nho` (E-N2-07)."""
    graph = doc_json(ROOT / "data" / "citations" / "citation_graph.json")
    cits = doc_json(ROOT / "data" / "citations" / "citations.json")
    cits = cits["citations"] if isinstance(cits, dict) else cits
    # Ghép cạnh với dẫn chiếu theo (cite_id, chữ, đích): không dựa riêng vào cite_id
    theo_id: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for c in cits:
        theo_id[(c["cite_id"], c.get("text", ""))].append(c)
    reg = doc_json(ROOT / "data" / "config" / "registry.json")
    nap_ten_ngan(reg)
    duong = {d["doc_id"]: d["path"] for d in reg["documents"] if d.get("status") == "IN_CORPUS"}
    docs = {p.stem: doc_json(p) for p in sorted((ROOT / "data" / "documents").glob("*.json"))}
    nut = chi_muc_nut(docs)

    tang: dict[tuple[str, str], list[dict]] = defaultdict(list)
    bo_qua: list[dict] = []
    for e in graph["edges"]:
        khop = [c for c in theo_id.get((e.get("cite_id"), e.get("text", "")), [])
                if c.get("status") == "VALIDATED" and e["target"] in (c.get("targets") or [])
                and c["source"]["node"] == e["source"]]
        if len(khop) != 1:
            bo_qua.append(e)  # cạnh không ghép được duy nhất một dẫn chiếu: báo ra, không đưa vào mẫu
            continue
        tang[(e["source"].split("::")[0], e["target"].split("::")[0])].append({"canh": e, "cit": khop[0]})
    cap = sorted(tang)
    if so is None:
        if kieu != "lon-nho":
            raise ValueError("chỉ kiểu lon-nho tự tính tổng mẫu")
        so = so_mau_lon_nho(tang)
    rng = random.Random(hat)
    chi_tieu = chia_chi_tieu(so, tang, rng, kieu)

    da_chon: list[dict] = []
    dung_cit: set[tuple] = set()

    def ca_van_ban(x) -> bool:
        """Đích là cả văn bản (phần mở đầu), ví dụ 'Thông tư này': tối đa 1 dòng mỗi cặp."""
        return x["canh"]["target"].split("::")[-1] == "PRE"

    def khoa(x) -> tuple:
        c = x["cit"]
        return (c["cite_id"], c.get("text", ""), json.dumps(c["source"], sort_keys=True))

    for k in cap:
        ung = sorted(tang[k], key=lambda x: (x["canh"]["cite_id"], x["canh"]["target"],
                                             json.dumps(x["cit"]["source"], sort_keys=True)))
        rng.shuffle(ung)
        mot_ca_vb = [x for x in ung if ca_van_ban(x)][:1]
        ung = [x for x in ung if not ca_van_ban(x)] + mot_ca_vb
        uu_tien = [lambda x: bool(x["cit"]["source"].get("cell")),
                   lambda x: len(x["cit"].get("targets", [])) > 1,
                   lambda x: "NĐ-CP" in x["cit"].get("text", "")]
        lay: list[dict] = []
        dich_da_co: set[str] = set()
        chu_da_co: set[str] = set()

        def lay_mot(x) -> None:
            lay.append(x)
            dung_cit.add(khoa(x))
            dich_da_co.add(x["canh"]["target"])
            chu_da_co.add(x["cit"].get("text", ""))

        for dk in uu_tien:
            for x in ung:
                if (dk(x) and khoa(x) not in dung_cit and x["canh"]["target"] not in dich_da_co
                        and len(lay) < chi_tieu[k]):
                    lay_mot(x)
                    break
        # Ưu tiên đa dạng: đích khác nhau và cụm chữ khác nhau; thiếu mới lấy trùng
        for vong in (0, 1, 2):
            for x in ung:
                if len(lay) >= chi_tieu[k]:
                    break
                if khoa(x) in dung_cit:
                    continue
                if vong == 0 and (x["canh"]["target"] in dich_da_co or x["cit"].get("text", "") in chu_da_co):
                    continue
                if vong == 1 and x["canh"]["target"] in dich_da_co:
                    continue
                lay_mot(x)
        da_chon.extend(lay)

    ds = []
    for i, x in enumerate(da_chon, 1):
        e, c = x["canh"], x["cit"]
        src_doc, tgt_doc = e["source"].split("::")[0], e["target"].split("::")[0]
        o = c["source"].get("cell")
        neo_nguon = ids.to_anchor(e["source"])
        vi_tri_bang = None
        if o:
            khoi = (nut.get(e["source"], {}).get("blocks") or [])
            b = c["source"].get("block")
            if isinstance(b, int) and b < len(khoi) and khoi[b].get("id"):
                neo_nguon = ids.to_anchor(khoi[b]["id"])
            vi_tri_bang = {"dong": o[0] + 1, "cot": o[1] + 1}
        ds.append({
            "stt": i,
            "nhom": f"{TEN_NGAN[src_doc]} → {TEN_NGAN[tgt_doc]}",
            "cite_id": c["cite_id"],
            "cum_dan_chieu": c.get("text", ""),
            "cau": c.get("context_sentence", ""),
            "trong_o_bang": vi_tri_bang,
            "so_dich_cua_cum": len(c.get("targets", [])),
            "thu_tu_dich": (c.get("targets") or []).index(e["target"]) + 1,
            "nguon": {"ma": e["source"], "nhan": nhan_nut(e["source"]),
                      "url": f"{duong[src_doc]}#{neo_nguon}"},
            "dich": {"ma": e["target"], "nhan": nhan_nut(e["target"]),
                     "url": f"{duong[tgt_doc]}#{ids.to_anchor(e['target'])}",
                     "trich": van_ban_nut(nut.get(e["target"], {}))},
        })
    thong_ke = {"tong_canh": len(graph["edges"]), "canh_khong_ghep_duoc": len(bo_qua), "so_chon": len(ds), "hat": hat,
                "phan_tang": kieu, "so_cap": len(cap),
                "theo_cap": {f"{a}→{b}": chi_tieu[(a, b)] for a, b in cap if chi_tieu[(a, b)]},
                "trong_o_bang": sum(1 for d in ds if d["trong_o_bang"]),
                "cum_nhieu_dich": sum(1 for d in ds if d["so_dich_cua_cum"] > 1),
                "co_ndcp": sum(1 for d in ds if "NĐ-CP" in d["cum_dan_chieu"])}
    return ds, thong_ke


def to_dam(cau: str, cum: str) -> str:
    i = cau.find(cum)
    if i < 0:
        return html.escape(cau)
    return html.escape(cau[:i]) + "<mark>" + html.escape(cum) + "</mark>" + html.escape(cau[i + len(cum):])


def dien_san_tu_lan_truoc(ds: list[dict], ds_truoc: list[dict], kq_truoc: list[dict]) -> dict[int, str]:
    """Kết quả lần kiểm trước cho các dòng GIỐNG HỆT lần trước (cùng mọi trường, kể cả cite_id, câu, nguồn,
    đích, đoạn trích). Dòng khác dù một chữ thì không điền: người kiểm phải kiểm lại."""
    theo_stt = {x["stt"]: x for x in ds_truoc}
    kq = {x["stt"]: x for x in kq_truoc}
    out: dict[int, str] = {}
    for d in ds:
        cu = theo_stt.get(d["stt"])
        k = kq.get(d["stt"])
        if cu == d and k is not None and k.get("cite_id") == d["cite_id"] and isinstance(k.get("dung"), bool):
            out[d["stt"]] = "dung" if k["dung"] else "sai"
    return out


def trang_html(ds: list[dict], thong_ke: dict, site: str, dien_san: dict[int, str] | None = None,
               lan: int = 1, cong: str = "GĐ1") -> str:
    dien_san = dien_san or {}
    n = len(ds)
    khoa = f"kiem-tay-{cong.lower()}-{n}-" + hashlib.sha1("|".join(d["cite_id"] for d in ds).encode()).hexdigest()[:12]
    can_kiem = [d["stt"] for d in ds if d["stt"] not in dien_san]
    the = []
    for d in ds:
        if d["stt"] in dien_san:
            danh_dau = (f'<span class="cu">Giống hệt lần {lan - 1} — đã điền sẵn kết quả của anh '
                        f'({"Đúng" if dien_san[d["stt"]] == "dung" else "Sai"}); sửa được</span>')
        elif dien_san:
            danh_dau = '<span class="moi">Mới — cần kiểm</span>'
        else:
            danh_dau = ""
        bang = (f'<p class="phu">Cụm này nằm trong bảng: dòng {d["trong_o_bang"]["dong"]}, '
                f'cột {d["trong_o_bang"]["cot"]}.</p>') if d["trong_o_bang"] else ""
        if d["so_dich_cua_cum"] > 1 and d["thu_tu_dich"] > 1:
            nhieu = (f'<p class="phu"><b>Lưu ý:</b> cụm này dẫn tới {d["so_dich_cua_cum"]} chỗ. Dòng này kiểm chỗ thứ '
                     f'{d["thu_tu_dich"]}: ở bước 2 hãy bấm dấu <b>[{d["thu_tu_dich"]}]</b> ngay sau cụm chữ tô vàng '
                     f'(bấm vào chính cụm chữ sẽ tới chỗ thứ 1).</p>')
        elif d["so_dich_cua_cum"] > 1:
            nhieu = (f'<p class="phu">Cụm này dẫn tới {d["so_dich_cua_cum"]} chỗ; dòng này kiểm chỗ thứ 1 '
                     f'(bấm vào cụm chữ). Các chỗ còn lại hiện thành [2], [3] cạnh cụm chữ.</p>')
        else:
            nhieu = ""
        the.append(f"""
<article class="the" data-stt="{d['stt']}">
  <header><span class="so">{d['stt']}</span><span class="nhom">{html.escape(d['nhom'])}</span>{danh_dau}</header>
  <p class="nhan">Chỗ dẫn chiếu: <b>{html.escape(d['nguon']['nhan'])}</b></p>
  <blockquote>{to_dam(d['cau'], d['cum_dan_chieu'])}</blockquote>
  {bang}{nhieu}
  <p class="nhan">Phải tới: <b>{html.escape(d['dich']['nhan'])}</b></p>
  <p class="trich">{html.escape(d['dich']['trich'])}</p>
  <p class="nut">
    <a href="{html.escape(site + '/' + d['nguon']['url'])}" target="_blank" rel="noopener">1. Mở chỗ dẫn chiếu</a>
    <a href="{html.escape(site + '/' + d['dich']['url'])}" target="_blank" rel="noopener">2. Mở đích (để so)</a>
  </p>
  <fieldset>
    <legend>Kết quả</legend>
    <label><input type="radio" name="kq{d['stt']}" value="dung"> Đúng</label>
    <label><input type="radio" name="kq{d['stt']}" value="sai"> Sai</label>
    <input type="text" class="ghichu" placeholder="Sai ở đâu (ngắn)" aria-label="Ghi chú dòng {d['stt']}">
  </fieldset>
</article>""")
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kiểm tay {n} liên kết</title>
<style>
:root {{ --nen:#f7f7f5; --the:#ffffff; --chu:#1d1d1b; --phu:#5d5d58; --vien:#d9d8d2; --nhan:#2f5b8a; --mark:#fff1a8; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --nen:#161615; --the:#22221f; --chu:#ecebe6; --phu:#a9a8a0; --vien:#3a3a35; --nhan:#8db8e8; --mark:#5c5220; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--nen); color:var(--chu); font:16px/1.55 system-ui, "Segoe UI", Roboto, sans-serif; }}
main {{ max-width:880px; margin:0 auto; padding:24px 16px 80px; }}
h1 {{ font-size:1.5rem; margin:0 0 8px; }}
.huongdan {{ background:var(--the); border:1px solid var(--vien); border-radius:10px; padding:14px 18px; }}
.huongdan ol {{ margin:6px 0 0 18px; padding:0; }}
.the {{ background:var(--the); border:1px solid var(--vien); border-radius:10px; padding:14px 18px; margin:14px 0; }}
.the header {{ display:flex; gap:10px; align-items:center; margin-bottom:6px; }}
.so {{ font-weight:700; min-width:2.2em; height:2.2em; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; border:1px solid var(--vien); }}
.nhom {{ color:var(--phu); font-size:.92rem; }}
.nhan {{ margin:6px 0; }} .phu, .trich {{ color:var(--phu); font-size:.92rem; margin:4px 0; }}
blockquote {{ margin:6px 0; padding:8px 12px; border-left:3px solid var(--nhan); background:color-mix(in srgb, var(--nen) 60%, transparent); }}
mark {{ background:var(--mark); color:inherit; padding:0 2px; font-weight:600; }}
.nut a {{ display:inline-block; margin:4px 10px 4px 0; padding:6px 12px; border:1px solid var(--nhan); border-radius:8px; color:var(--nhan); text-decoration:none; }}
.nut a:hover {{ background:color-mix(in srgb, var(--nhan) 12%, transparent); }}
fieldset {{ border:1px dashed var(--vien); border-radius:8px; margin-top:8px; display:flex; flex-wrap:wrap; gap:14px; align-items:center; }}
.ghichu {{ flex:1 1 220px; min-width:0; padding:6px 8px; border:1px solid var(--vien); border-radius:6px; background:var(--nen); color:var(--chu); }}
#tong {{ position:sticky; bottom:0; background:var(--the); border-top:1px solid var(--vien); padding:12px 16px; }}
#tong .hang {{ max-width:880px; margin:0 auto; display:flex; flex-wrap:wrap; gap:10px; align-items:center; }}
#tong button {{ padding:8px 14px; border-radius:8px; border:1px solid var(--nhan); background:var(--nhan); color:var(--the); font-weight:600; cursor:pointer; }}
.moi {{ margin-left:auto; font-weight:700; color:#b3261e; }}
.cu {{ margin-left:auto; color:var(--phu); font-size:.88rem; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) .moi {{ color:#ff8a80; }} }}
#vanban {{ width:100%; max-width:880px; display:none; margin:8px auto 0; min-height:5em; }}
</style></head>
<body><main>
<h1>Kiểm tay {n} liên kết dẫn chiếu — cổng {cong}{f" (lần {lan})" if lan > 1 else ""}</h1>
<div class="huongdan">
{(f'<p><b>Lần {lan}:</b> {len(dien_san)} dòng giống hệt lần trước đã điền sẵn kết quả của anh. '
  f'<b>Cần kiểm {len(can_kiem)} dòng: {", ".join(map(str, can_kiem))}</b> (có chữ đỏ "Mới — cần kiểm").</p>') if dien_san else ""}
<p>Máy chọn ngẫu nhiên {thong_ke['so_chon']} trong {thong_ke['tong_canh']} liên kết, {"chia đều cho các cặp văn bản" if thong_ke.get("phan_tang", "deu") == "deu" else f"chia theo {thong_ke['so_cap']} cặp văn bản: mỗi cặp lớn (từ {CAP_LON} liên kết trở lên) 2 dòng, các cặp nhỏ rút ngẫu nhiên mỗi cặp 1 dòng, cặp giữa hai văn bản khác nhau trước"} (hạt giống {thong_ke['hat']}); trong mỗi cặp ưu tiên trước các ca khó (dẫn chiếu trong ô bảng, cụm nhiều đích, cụm "NĐ-CP"). Với mỗi dòng:</p>
<ol>
<li>Bấm <b>1. Mở chỗ dẫn chiếu</b>. Trang mở đúng đoạn có câu được trích ở dòng đó.</li>
<li>Trong câu đó, bấm vào cụm chữ được tô vàng. Trang phải tới đúng chỗ ghi ở <b>Phải tới</b>, và nội dung ở đó phải là điều khoản câu kia nói tới (theo hiểu biết pháp lý của anh).</li>
<li>Tại chỗ đến, mở ô <b>"Được dẫn chiếu từ"</b>. Trong đó phải có một dòng trỏ ngược về chỗ dẫn chiếu.</li>
<li>Chọn Đúng hoặc Sai. Nếu Sai, ghi ngắn sai ở đâu.</li>
</ol>
<p>Xong cả {n} dòng thì bấm <b>Chép kết quả</b> ở cuối trang và dán vào cuộc trò chuyện với Claude. Lựa chọn của anh được giữ trên trình duyệt này nếu anh đóng trang giữa chừng.</p>
</div>
{''.join(the)}
</main>
<div id="tong"><div class="hang"><span id="dem">Đã kiểm 0/{len(ds)}</span><button id="chep" type="button">Chép kết quả</button></div>
<textarea id="vanban" readonly aria-label="Kết quả để dán"></textarea></div>
<script>
(function() {{
  var KHOA = '{khoa}';
  var tong = {len(ds)};
  var DIEN_SAN = {json.dumps({str(k): {"kq": v} for k, v in dien_san.items()})};
  function luu(d) {{ try {{ localStorage.setItem(KHOA, JSON.stringify(d)); }} catch (e) {{}} }}
  function doc() {{ try {{ var v = localStorage.getItem(KHOA); return v ? JSON.parse(v) : null; }} catch (e) {{ return null; }} }}
  var d = doc() || JSON.parse(JSON.stringify(DIEN_SAN));
  document.querySelectorAll('.the').forEach(function(t) {{
    var s = t.getAttribute('data-stt'), g = d[s] || {{}};
    t.querySelectorAll('input[type=radio]').forEach(function(r) {{
      if (g.kq === r.value) r.checked = true;
      r.addEventListener('change', function() {{ d[s] = d[s] || {{}}; d[s].kq = r.value; luu(d); capNhat(); }});
    }});
    var gc = t.querySelector('.ghichu'); gc.value = g.gc || '';
    gc.addEventListener('input', function() {{ d[s] = d[s] || {{}}; d[s].gc = gc.value; luu(d); }});
  }});
  function capNhat() {{
    var n = 0; for (var k in d) if (d[k] && d[k].kq) n++;
    document.getElementById('dem').textContent = 'Đã kiểm ' + n + '/' + tong;
  }}
  capNhat();
  document.getElementById('chep').addEventListener('click', function() {{
    var dung = 0, sai = [], chua = [];
    for (var i = 1; i <= tong; i++) {{
      var g = d[i] || {{}};
      if (g.kq === 'dung') dung++; else if (g.kq === 'sai') sai.push(i + (g.gc ? ' (' + g.gc + ')' : '')); else chua.push(i);
    }}
    var s = 'Kết quả kiểm tay {n} liên kết {cong}: đúng ' + dung + '/' + tong + '; sai: ' + (sai.length ? sai.join('; ') : 'không') +
            (chua.length ? '; chưa kiểm: ' + chua.join(', ') : '') + '.';
    var ta = document.getElementById('vanban'); ta.value = s; ta.style.display = 'block'; ta.select();
    try {{ navigator.clipboard.writeText(s); }} catch (e) {{}}
    try {{ document.execCommand('copy'); }} catch (e) {{}}
  }});
}})();
</script>
</body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Chọn liên kết kiểm tay (cổng H1 GĐ1, B4 GĐ2b)")
    ap.add_argument("--ra", required=True, help="thư mục ghi trang HTML và JSON")
    ap.add_argument("--site", default="site", help="đường dẫn tương đối từ trang kiểm tay tới thư mục site")
    ap.add_argument("--so", type=int, default=30, help="số liên kết; 0 = tự tính (kiểu lon-nho, E-N2-07)")
    ap.add_argument("--cong", default="GĐ1", help="tên cổng in trên trang (GĐ1, GĐ2b)")
    ap.add_argument("--phan-tang", default="deu", choices=("deu", "lon-nho"),
                    help="deu: chia đều cho mọi cặp (GĐ1); lon-nho: cặp lớn 2, cặp nhỏ rút ngẫu nhiên 1 (GĐ2b)")
    ap.add_argument("--hat", type=int, default=20261015)
    ap.add_argument("--lan", type=int, default=1, help="lần kiểm (từ lần 2 điền sẵn các dòng giống hệt lần trước)")
    ap.add_argument("--ds-truoc", help="tệp JSON danh sách của lần kiểm trước")
    ap.add_argument("--kq-truoc", help="tệp kết quả lần kiểm trước (kiem-tay/gd1-30-lien-ket*.json)")
    a = ap.parse_args()
    ds, tk = chon(a.so or None, a.hat, a.phan_tang)
    neo = neo_trong_site(ROOT / "site")
    thieu = []
    for d in ds:
        for phia in ("nguon", "dich"):
            trang, _, n = d[phia]["url"].partition("#")
            if n not in neo.get(Path(trang).name, set()):
                thieu.append(d[phia]["url"])
    if thieu:
        print(f"LỖI: {len(thieu)} neo không có trong site: {thieu[:5]}", file=sys.stderr)
        return 1
    ra = Path(a.ra)
    ra.mkdir(parents=True, exist_ok=True)
    dien_san: dict[int, str] = {}
    if a.ds_truoc and a.kq_truoc:
        dien_san = dien_san_tu_lan_truoc(ds, doc_json(Path(a.ds_truoc))["danh_sach"],
                                         doc_json(Path(a.kq_truoc))["ket_qua"])
        tk = {**tk, "lan": a.lan, "dien_san_tu_lan_truoc": sorted(dien_san),
              "can_kiem": [d["stt"] for d in ds if d["stt"] not in dien_san]}
    ten = f"kiem-tay-{a.so}-lien-ket"
    (ra / f"{ten}.json").write_text(json.dumps({"thong_ke": tk, "danh_sach": ds},
                                                             ensure_ascii=False, indent=2), encoding="utf-8")
    (ra / f"{ten}.html").write_text(trang_html(ds, tk, a.site, dien_san, a.lan, a.cong), encoding="utf-8")
    print(json.dumps(tk, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
