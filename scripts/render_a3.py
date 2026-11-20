"""scripts/render_a3.py
Các trang tổng hợp học từ bộ A3 (phương án 1.3, mục "Tham khảo giao diện bộ A3"; L6d phần 2, cổng GĐ2b B7):

  ý 1  Lịch hiệu lực (docs/lich-hieu-luc.md): ma trận lĩnh vực × năm và dải mốc, tự sinh từ thẻ văn bản
       (ngày hiệu lực, ngày hết hiệu lực, quan hệ thay thế) và bảng sửa đổi cấp điều khoản (sua-doi.yaml);
       mục "Phần còn thiếu" ghi rõ dữ liệu chưa có (anh Dũng chọn 03/11/2026: hiệu lực riêng từng điều
       chưa có trường trong thẻ → đề xuất ở phiếu đóng L6d).
  ý 3  Trang chủ đề (docs/chu-de/<chủ đề>.md): sơ đồ liên kết vẽ sẵn bằng SVG, hàng xếp theo thu_bac của thẻ
       (Điều 4 Luật Ban hành VBQPPL), cạnh lấy từ quan hệ trong thẻ (sửa đổi, thay thế, hướng dẫn) và dẫn chiếu
       VALIDATED đường ống đã nhận diện.
  ý 7  Liên kết sâu: mọi mốc, nút sơ đồ, hàng quan hệ trỏ tới văn bản, Điều, khoản bằng địa chỉ riêng
       (ids.to_anchor); nút "In khổ A3" và "Chép liên kết" (docs/js/legal_a3.js, CSS @page kho-a3).

Mọi dữ liệu sinh từ thẻ, bảng sửa đổi và dẫn chiếu; không ghi tay nội dung pháp lý trong mã. Trang chỉ để điều
hướng, không xác định áp dụng pháp luật (tra tại ngày bằng scripts/tra_cuu.py).
"""

from __future__ import annotations

from collections import defaultdict
import html
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bang_tinh_trang  # N1 (K3b): một nguồn hiệu lực
import ids

TEN_CHU_DE = {
    "dat-dai": "Đất đai", "dau-tu": "Đầu tư", "kinh-doanh-bds": "Kinh doanh bất động sản",
    "lien-linh-vuc": "Liên lĩnh vực", "nha-o": "Nhà ở", "quy-hoach": "Quy hoạch", "xay-dung": "Xây dựng",
}
# Lớp CSS riêng của sơ đồ; nhãn lấy từ từ vựng chung (bang_tinh_trang.NHAN_VAN_BAN, N1).
NHAN_TINH_TRANG = {k: (lop, bang_tinh_trang.NHAN_VAN_BAN[k][1]) for k, lop in (
    ("còn hiệu lực", "con"), ("chưa hiệu lực", "chua"), ("hết hiệu lực một phần", "het-mot-phan"),
    ("hết hiệu lực", "het"))}
LOAI_MOC = {  # mã → (thứ tự trong cùng ngày, ký hiệu, lời)
    "het_hieu_luc": (0, "■", "Hết hiệu lực"),
    "het_hieu_luc_rieng": (1, "□", "Điều khoản hết hiệu lực riêng"),
    "hieu_luc": (2, "▶", "Có hiệu lực"),
    "hieu_luc_rieng": (3, "▷", "Điều khoản có hiệu lực riêng"),
    "sua_doi": (4, "✎", "Sửa đổi có hiệu lực"),
}
LOAI_CANH = {  # mã → lời (chiều: văn bản đầu → văn bản cuối)
    "sua_doi": "sửa đổi, bổ sung",
    "thay_the": "thay thế",
    "huong_dan": "hướng dẫn",
    "dan_chieu": "dẫn chiếu",
}
SO_NUT_MOT_HANG = 4
CHUA_XEP = "chưa ghi"


def e(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def md(s: str) -> str:
    """Thoát ký tự đặc biệt Markdown trong chữ lấy từ thẻ (v2.1 §12)."""
    s = re.sub(r"([\\*_\[\]|`])", r"\\\1", str(s))
    return s.replace("<", "&lt;").replace(">", "&gt;")


def ngay_vn(iso: str) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", (iso or "").strip())
    return f"{m.group(3)}/{int(m.group(2))}/{m.group(1)}" if m else (iso or "")


def ten_chu_de(slug: str) -> str:
    return TEN_CHU_DE.get(slug, slug)


# ------------------------------------------------------------------ dữ liệu

def gop_van_ban(registry: dict[str, Any], cac_the: dict[str, dict[str, Any]],
                bang: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """Một bản ghi mỗi văn bản của registry (quan hệ đã đổi sang doc_id) + thu_bac, chu_de_phu, loai từ thẻ.
    N1 (K3b): văn bản thay thế lấy từ bảng tình trạng chung (hieu_luc.tai_ngay, xét hai chiều) khi có bảng."""
    ra: dict[str, dict[str, Any]] = {}
    for d in registry.get("documents", []):
        did = d["doc_id"]
        the = cac_the.get(did) or {}
        hl = d.get("hieu_luc") or {}
        tvb = d.get("the_van_ban") or {}
        ra[did] = {
            "doc_id": did,
            "so_hieu": d.get("number") or did,
            "ten": d.get("title") or did,
            "loai": str(the.get("loai") or d.get("type") or ""),
            "short_names": d.get("short_names") or [],
            "trong_kho": d.get("status") == "IN_CORPUS",
            "path": d.get("path") or "",
            "tinh_trang": (hl.get("tinh_trang") or "").strip(),
            "ngay_hieu_luc": (hl.get("ngay_hieu_luc") or "").strip(),
            "ngay_het_hieu_luc": (hl.get("ngay_het_hieu_luc") or "").strip(),
            "ngay_kiem_tra": (hl.get("ngay_kiem_tra") or "").strip(),
            "du_kien": hl.get("du_kien") or "",
            "du_kien_tin_cay": hl.get("du_kien_tin_cay") or "",
            "du_kien_ngay_ghi": hl.get("du_kien_ngay_ghi") or "",
            "thu_bac": str(the.get("thu_bac") or "").strip(),
            "chu_de_chinh": tvb.get("chu_de_chinh") or str(the.get("chu_de_chinh") or ""),
            "chu_de_phu": [str(x) for x in (the.get("chu_de_phu") or [])],
            "co_the": did in cac_the,
            "amends": list(d.get("amends") or []),
            "amended_by": list(d.get("amended_by") or []),
            "supersedes": list(d.get("supersedes") or []),
            "superseded_by": (list((bang["van_ban"].get(did) or {}).get("thay_the_boi") or [])
                              if bang is not None else ([d["superseded_by"]] if d.get("superseded_by") else [])),
            "guides": list(d.get("guides") or []),
            "guided_by": list(d.get("guided_by") or []),
        }
    return ra


def nhan_ngan(vb: dict[str, Any]) -> str:
    """Tên ngắn để hiện: tên gọi tắt hoặc tên văn bản nếu ≤ 40 ký tự, không thì "<loại> <số hiệu>"."""
    for t in (vb["short_names"][:1] or []) + [vb["ten"]]:
        if t and len(t) <= 40:
            return t
    return f"{vb['loai']} {vb['so_hieu']}".strip()


def nhan_day_du(vb: dict[str, Any]) -> str:
    return f"{nhan_ngan(vb)} ({vb['so_hieu']})" if vb["so_hieu"] not in nhan_ngan(vb) else nhan_ngan(vb)


def cac_nut_co_that(thu_muc_documents: Path) -> set[str]:
    """Mã mọi nút của kho ngữ liệu (data/documents/*.json) — chỉ nút có thật mới được làm liên kết sâu."""
    import json
    ra: set[str] = set()

    def di(n):
        if isinstance(n, dict):
            if isinstance(n.get("id"), str):
                ra.add(n["id"])
            for c in n.get("children") or []:
                di(c)

    for f in sorted(Path(thu_muc_documents).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        ra.add(d.get("doc_id", f.stem))
        for n in d.get("nodes") or []:
            di(n)
    return ra


def dem_dan_chieu(citations: dict[str, Any]) -> dict[tuple[str, str], int]:
    """Số dẫn chiếu VALIDATED giữa hai văn bản khác nhau: (văn bản nguồn, văn bản đích) → số lần."""
    dem: dict[tuple[str, str], int] = defaultdict(int)
    for c in citations.get("citations", []):
        if c.get("status") != "VALIDATED" or not c.get("targets"):
            continue
        nguon = c["source"]["node"].split("::")[0]
        for dich in {t.split("::")[0] for t in c["targets"]}:
            if dich != nguon:
                dem[(nguon, dich)] += 1
    return dict(dem)


def doc_id_cua_bang(hang: dict[str, Any], cac_the: dict[str, dict[str, Any]]) -> str:
    """Văn bản sửa của một hàng: theo nut_moi, không có thì theo thư mục chứa sua-doi.yaml (bang_tinh_trang.van_ban_sua,
    cùng cách với khung cảnh báo — N1)."""
    return bang_tinh_trang.van_ban_sua(hang, cac_the) or str(hang.get("bang") or "")


def cac_moc(vb_map: dict[str, dict[str, Any]], hang: list[dict[str, Any]],
            cac_the: dict[str, dict[str, Any]], rieng: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Mốc của lịch: văn bản có hiệu lực, hết hiệu lực (kèm văn bản thay thế), hàng sửa đổi có hiệu lực
    (gộp theo ngày × văn bản bị sửa × văn bản sửa), điều khoản có hoặc hết hiệu lực riêng (L7; `rieng` là khóa
    `hieu_luc_rieng` của bảng tình trạng chung, gộp theo ngày × văn bản; dòng gắn sự kiện chưa ghi ngày không có mốc,
    ghi ở "Phần còn thiếu"). Sắp theo ngày, loại mốc, văn bản."""
    moc: list[dict[str, Any]] = []
    for did, vb in vb_map.items():
        if vb["ngay_hieu_luc"]:
            moc.append({"ngay": vb["ngay_hieu_luc"], "loai": "hieu_luc", "doc_id": did, "boi": "", "chi_tiet": []})
        if vb["ngay_het_hieu_luc"]:
            moc.append({"ngay": vb["ngay_het_hieu_luc"], "loai": "het_hieu_luc", "doc_id": did,
                        "boi": ", ".join(vb["superseded_by"]), "chi_tiet": []})
    nhom: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for h in bang_tinh_trang.gop_hang(hang):  # N1: cùng một cách gộp hàng trùng với khung cảnh báo
        ngay = h["ngay_hieu_luc"].isoformat() if hasattr(h["ngay_hieu_luc"], "isoformat") else str(h["ngay_hieu_luc"])
        nhom[(ngay, h["nut"].split("::")[0], doc_id_cua_bang(h, cac_the))].append(h)
    for (ngay, bi_sua, sua), cac in nhom.items():
        moc.append({"ngay": ngay, "loai": "sua_doi", "doc_id": bi_sua, "boi": sua,
                    "chi_tiet": sorted(cac, key=lambda h: (h["nut"], h["hanh_dong"], h.get("nut_moi", "")))})
    nhom_r: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in (rieng or {}).values():
        for loai, k in (("hieu_luc_rieng", "ngay_hieu_luc"), ("het_hieu_luc_rieng", "ngay_het_hieu_luc")):
            if r.get(k):
                nhom_r[(r[k], r["nut"].split("::")[0], loai)].append(r)
    for (ngay, did, loai), cac in nhom_r.items():
        moc.append({"ngay": ngay, "loai": loai, "doc_id": did, "boi": "",
                    "chi_tiet": sorted(cac, key=lambda r: r["nut"])})
    moc.sort(key=lambda m: (m["ngay"], LOAI_MOC[m["loai"]][0], m["doc_id"], m["boi"]))
    for i, m in enumerate(moc, 1):
        m["ma"] = f"moc-{m['ngay']}-{i}"
        vb = vb_map.get(m["doc_id"])
        m["chu_de"] = (vb or {}).get("chu_de_chinh") or "khac"
    return moc


# ------------------------------------------------------------------ liên kết

def href_van_ban(did: str, vb_map: dict[str, dict[str, Any]], tien_to: str) -> str | None:
    vb = vb_map.get(did)
    return f"{tien_to}{vb['path']}#{ids.to_anchor(did)}" if vb and vb["trong_kho"] and vb["path"] else None


def href_nut(nut: str, vb_map: dict[str, dict[str, Any]], nut_co_that: set[str], tien_to: str) -> str | None:
    """Liên kết sâu tới một nút (Điều, khoản, điểm, Phụ lục): chỉ khi văn bản trong kho ngữ liệu và nút có thật."""
    vb = vb_map.get(nut.split("::")[0])
    if not (vb and vb["trong_kho"] and vb["path"] and nut in nut_co_that):
        return None
    return f"{tien_to}{vb['path']}#{ids.to_anchor(nut)}"


def a_van_ban(did: str, vb_map: dict[str, dict[str, Any]], tien_to: str) -> str:
    vb = vb_map.get(did)
    if not vb:
        return f"<em>{e(did)}</em>"
    h = href_van_ban(did, vb_map, tien_to)
    nhan = e(nhan_day_du(vb))
    return (f'<a href="{e(h)}" title="{e(vb["ten"])}">{nhan}</a>' if h
            else f'<em class="ngoai-kho" title="{e(vb["ten"])} — chưa nạp vào kho ngữ liệu">{nhan}</em>')


def a_nut(nut: str, vb_map, nut_co_that, tien_to: str) -> str:
    nhan = e(ids.nhan_nut(nut))
    h = href_nut(nut, vb_map, nut_co_that, tien_to)
    return (f'<a class="lien-ket-sau-moc" href="{e(h)}" title="{e(nut)}">{nhan}</a>' if h
            else f'<span title="{e(nut)} — chưa có nút trong kho ngữ liệu">{nhan}</span>')


def nut_cong_cu(chep: bool = True) -> str:
    nut = ['<button type="button" class="nut-in-a3" title="In trang này trên khổ A3 ngang">In khổ A3</button>']
    if chep:
        nut.append('<button type="button" class="nut-chep-lien-ket" title="Chép địa chỉ của chỗ đang xem">Chép liên kết</button>')
    return '<div class="a3-cong-cu">' + "".join(nut) + "</div>"


def span_kiem_tra(vb: dict[str, Any]) -> str:
    """Ngày kiểm tra thẻ; docs/js/legal_a3.js gắn lời nhắc khi quá 30 ngày (câu mở 22)."""
    kt = vb["ngay_kiem_tra"]
    chu = f"kiểm tra {ngay_vn(kt)}" if kt else "chưa ghi ngày kiểm tra"
    return f'<span class="ngay-kiem-tra" data-ngay-kiem-tra="{e(kt)}">{chu}</span>'


# ------------------------------------------------------------------ ý 1: Lịch hiệu lực

def _o_moc(m: dict[str, Any], vb_map, nut_co_that, tien_to: str) -> str:
    """Nội dung ô "Mốc" của dải mốc."""
    if m["loai"] == "hieu_luc":
        return f"{a_van_ban(m['doc_id'], vb_map, tien_to)} có hiệu lực"
    if m["loai"] == "het_hieu_luc":
        thay = [a_van_ban(x, vb_map, tien_to) for x in m["boi"].split(", ") if x]
        return (f"{a_van_ban(m['doc_id'], vb_map, tien_to)} hết hiệu lực"
                + (f"; thay thế bởi {', '.join(thay)}" if thay else ""))
    if m["loai"] in ("hieu_luc_rieng", "het_hieu_luc_rieng"):
        dong = [f"<li>{a_nut(r['nut'], vb_map, nut_co_that, tien_to)} — theo "
                f"{a_nut(r['can_cu'], vb_map, nut_co_that, tien_to)}"
                + (f' <span class="ghi-chu">({e(r["ghi_chu"])})</span>' if r.get("ghi_chu") else "") + "</li>"
                for r in m["chi_tiet"]]
        loi = "có hiệu lực riêng" if m["loai"] == "hieu_luc_rieng" else "hết hiệu lực riêng"
        return (f"{a_van_ban(m['doc_id'], vb_map, tien_to)}: {len(m['chi_tiet'])} điều, khoản {loi} "
                f"(khác ngày chung của văn bản):<ul>{''.join(dong)}</ul>")
    dong = []
    for h in m["chi_tiet"]:
        moi = f" — theo {a_nut(h['nut_moi'], vb_map, nut_co_that, tien_to)}" if h.get("nut_moi") else ""
        ghi = f' <span class="ghi-chu">({e(h["ghi_chu"])})</span>' if h.get("ghi_chu") else ""
        dong.append(f"<li>{a_nut(h['nut'], vb_map, nut_co_that, tien_to)}: {e(h['hanh_dong'])}{moi}{ghi}</li>")
    return (f"{a_van_ban(m['boi'], vb_map, tien_to)} sửa {a_van_ban(m['doc_id'], vb_map, tien_to)} "
            f"({len(m['chi_tiet'])} hàng bảng sửa đổi):<ul>{''.join(dong)}</ul>")


def bang_dai_moc(moc: list[dict[str, Any]], vb_map, nut_co_that, tien_to: str, the_id: str = "") -> str:
    id_attr = f' id="{e(the_id)}"' if the_id else ""
    dong = [f'<div class="table-wrap" style="overflow-x:auto;"><table class="dai-moc"{id_attr}>',
            "<thead><tr><th>Ngày</th><th>Loại mốc</th><th>Mốc</th><th>Lĩnh vực</th></tr></thead><tbody>"]
    for m in moc:
        _, ky, loi = LOAI_MOC[m["loai"]]
        dong.append(f'<tr class="moc moc--{m["loai"].replace("_", "-")}" id="{e(m["ma"])}" data-ngay="{e(m["ngay"])}" '
                    f'data-loai="{e(m["loai"])}" data-doc-id="{e(m["doc_id"])}" data-boi="{e(m["boi"])}">'
                    f"<td>{e(ngay_vn(m['ngay']))}</td><td>{ky} {e(loi)}</td>"
                    f"<td>{_o_moc(m, vb_map, nut_co_that, tien_to)}</td><td>{e(ten_chu_de(m['chu_de']))}</td></tr>")
    dong.append("</tbody></table></div>")
    return "".join(dong)


def bang_ma_tran(moc: list[dict[str, Any]], vb_map) -> str:
    """Ma trận lĩnh vực × năm; mỗi ô liệt kê mốc của năm, mỗi mốc trỏ về hàng của nó ở dải mốc."""
    nam = sorted({m["ngay"][:4] for m in moc})
    chu_de = sorted({m["chu_de"] for m in moc})
    o: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for m in moc:
        o[(m["chu_de"], m["ngay"][:4])].append(m)
    dong = ['<div class="table-wrap" style="overflow-x:auto;"><table class="ma-tran-lich">',
            "<thead><tr><th>Lĩnh vực</th>" + "".join(f"<th>{n}</th>" for n in nam) + "</tr></thead><tbody>"]
    for cd in chu_de:
        cells = []
        for n in nam:
            muc = []
            for m in o.get((cd, n), []):
                vb = vb_map.get(m["doc_id"])
                ten = nhan_ngan(vb) if vb else m["doc_id"]
                ky = LOAI_MOC[m["loai"]][1]
                muc.append(f'<a class="o-moc o-moc--{m["loai"].replace("_", "-")}" href="#{e(m["ma"])}" data-ngay="{e(m["ngay"])}" '
                           f'title="{e(LOAI_MOC[m["loai"]][2])} {e(ngay_vn(m["ngay"]))}">{ky} {e(ngay_vn(m["ngay"])[:-5])} {e(ten)}</a>')
            cells.append("<td>" + "<br>".join(muc) + "</td>")
        ten = (f'<a href="chu-de/{e(cd)}.html">{e(ten_chu_de(cd))}</a>' if cd in danh_sach_chu_de(vb_map)
               else e(ten_chu_de(cd)))
        dong.append(f'<tr data-chu-de="{e(cd)}"><th>{ten}</th>' + "".join(cells) + "</tr>")
    dong.append("</tbody></table></div>")
    return "".join(dong)


def phan_thieu_rieng(vb_map: dict[str, dict[str, Any]], rieng: dict[str, dict[str, Any]]) -> list[str]:
    """Dòng "Hiệu lực riêng từng điều, khoản" của "Phần còn thiếu" (L7): tính từ các tệp hieu-luc-rieng.yaml."""
    if not rieng:
        return ["- **Hiệu lực riêng từng điều, khoản:** chưa văn bản nào có tệp `hieu-luc-rieng.yaml` (00-QUY-CHE "
                "mục 14, QD-HT-66; tệp quy định ở phiếu đóng L6d, PĐX-2026-062). Điều, khoản có ngày hiệu lực khác ngày chung (nếu có) hiện theo ngày chung của văn "
                "bản trên lịch và khi tra tại ngày; ngày riêng chỉ ghi ở phần ghi chú của thẻ."]

    def ten_vb(did: str) -> str:
        return md(nhan_day_du(vb_map[did])) if did in vb_map else did

    vb = sorted({m.split("::")[0] for m in rieng})
    su_kien = sorted(m for m, r in rieng.items() if not r.get("ngay_hieu_luc"))
    return [
        f"- **Hiệu lực riêng từng điều, khoản:** {len(vb)} văn bản có tệp `hieu-luc-rieng.yaml` "
        f"({', '.join(ten_vb(d) for d in vb)}), {len(rieng)} dòng (tệp quy định ở phiếu đóng L6d, PĐX-2026-062). "
        "Văn bản khác: mọi điều, khoản theo ngày hiệu lực chung.",
        f"- **Hiệu lực gắn sự kiện chưa ghi được ngày** ({len(su_kien)}): "
        + ("; ".join(f"{md(ids.nhan_nut(m))} của {ten_vb(m.split('::')[0])} — {md(rieng[m]['dieu_kien'])}"
                     for m in su_kien) or "không có")
        + (" — không có mốc trên lịch; tra tại ngày trả «chưa đủ cơ sở» cho tới khi tệp ghi ngày." if su_kien
           else "."),
    ]


def phan_thieu(vb_map: dict[str, dict[str, Any]], hang: list[dict[str, Any]], cac_the,
               rieng: dict[str, dict[str, Any]] | None = None) -> list[str]:
    """Các dòng Markdown của mục "Phần còn thiếu" — tính từ dữ liệu, không ghi tay."""
    dong: list[str] = []

    def ds(dids):
        return ", ".join(md(nhan_day_du(vb_map[d])) for d in sorted(dids)) or "không có"

    thieu_hl = [d for d, v in vb_map.items() if not v["ngay_hieu_luc"]]
    thieu_tt = [d for d, v in vb_map.items() if not v["tinh_trang"]]
    thieu_kt = [d for d, v in vb_map.items() if not v["ngay_kiem_tra"]]
    co_bang = {(h["nut"].split("::")[0], doc_id_cua_bang(h, cac_the)) for h in hang}
    chua_bang = sorted({(b, a) for a, v in vb_map.items() for b in v["amends"] if b in vb_map and (b, a) not in co_bang})
    nut_ngoai = sorted({h["nut"] for h in hang if not vb_map.get(h["nut"].split("::")[0], {}).get("trong_kho")})
    dong += [
        '<div class="phan-thieu" markdown="1">',
        "",
        *phan_thieu_rieng(vb_map, rieng or {}),
        f"- **Văn bản chưa ghi ngày hiệu lực** ({len(thieu_hl)}): {ds(thieu_hl)}.",
        f"- **Văn bản chưa ghi tình trạng** ({len(thieu_tt)}): {ds(thieu_tt)}.",
        f"- **Thẻ chưa ghi ngày kiểm tra tình trạng** ({len(thieu_kt)}): {ds(thieu_kt)}.",
        f"- **Quan hệ sửa đổi có trong thẻ nhưng chưa có hàng bảng sửa đổi cấp điều khoản** ({len(chua_bang)}): "
        + ("; ".join(f"{md(nhan_day_du(vb_map[a]))} sửa {md(nhan_day_du(vb_map[b]))}" for b, a in chua_bang)
           or "không có") + ".",
        f"- **Hàng sửa đổi trỏ tới văn bản chưa nạp vào kho ngữ liệu** ({len(nut_ngoai)} hàng): hiện trên lịch "
        "nhưng không có liên kết sâu tới điều, khoản.",
        "",
        "</div>",
    ]
    return dong


def trang_lich(vb_map, moc, cac_the, hang, nut_co_that, rieng: dict[str, dict[str, Any]] | None = None) -> str:
    kiem_tra = max((v["ngay_kiem_tra"] for v in vb_map.values() if v["ngay_kiem_tra"]), default="")
    du_kien = sorted((d for d, v in vb_map.items() if v["du_kien"]), key=lambda d: vb_map[d]["so_hieu"])
    dong = [
        '<meta name="trang-a3" content="lich-hieu-luc">',
        "# Lịch hiệu lực {: #lich-hieu-luc }",
        "",
        nut_cong_cu(),
        "",
        f"Trang tự sinh khi dựng cổng, từ thẻ văn bản của thư viện ({len(vb_map)} thẻ: ngày hiệu lực, ngày hết hiệu lực, "
        f"quan hệ thay thế) và bảng sửa đổi cấp điều khoản ({len(hang)} hàng). Ngày kiểm tra thẻ gần nhất: "
        f"{ngay_vn(kiem_tra) or 'chưa ghi'}. Lịch chỉ để định hướng, không làm căn cứ: muốn biết một điều khoản áp dụng "
        "thế nào tại một ngày, tra tình trạng tại ngày (`scripts/tra_cuu.py --tai-ngay`) hoặc hỏi Claude.",
        "",
        '<p class="lich-hom-nay" id="lich-hom-nay">Mốc đã qua hiện chữ nhạt, mốc sắp tới tô đậm, tính theo ngày mở trang.</p>',
        "",
        "## Ma trận lĩnh vực × năm {: #ma-tran }",
        "",
        "■ hết hiệu lực · ▶ có hiệu lực · ✎ sửa đổi có hiệu lực"
        + (" · ▷ điều khoản có hiệu lực riêng · □ điều khoản hết hiệu lực riêng" if rieng else "")
        + ". Bấm một mốc để tới dòng của nó ở dải mốc; bấm tên lĩnh vực để mở trang chủ đề.",
        "",
        bang_ma_tran(moc, vb_map),
        "",
        "## Dải mốc {: #dai-moc }",
        "",
        bang_dai_moc(moc, vb_map, nut_co_that, "", "dai-moc-bang"),
        "",
        "## Dự kiến — không làm căn cứ {: #du-kien }",
        "",
    ]
    if du_kien:
        for d in du_kien:
            v = vb_map[d]
            dong.append(f"- {a_van_ban(d, vb_map, '')} (mức tin cậy {e(v['du_kien_tin_cay'] or 'chưa rõ')}, "
                        f"ghi {e(ngay_vn(v['du_kien_ngay_ghi']))}): {e(v['du_kien'])}")
    else:
        dong.append("Không thẻ nào có nội dung dự kiến.")
    dong += ["", "## Phần còn thiếu {: #phan-thieu }", "", *phan_thieu(vb_map, hang, cac_the, rieng), ""]
    return "\n".join(dong)


# ------------------------------------------------------------------ ý 3: trang chủ đề có sơ đồ

def van_ban_cua_chu_de(vb_map, slug: str) -> list[str]:
    return sorted(d for d, v in vb_map.items() if v["chu_de_chinh"] == slug or slug in v["chu_de_phu"])


def _khoa_bac(b: str) -> tuple[int, int]:
    return (1, 0) if not b.isdigit() else (0, int(b))


def cac_hang_so_do(dids: list[str], vb_map) -> list[dict[str, Any]]:
    """Hàng của sơ đồ: theo thu_bac tăng dần (bậc trống xếp cuối); mỗi hàng tối đa SO_NUT_MOT_HANG nút,
    nút xếp theo ngày hiệu lực rồi số hiệu."""
    theo_bac: dict[str, list[str]] = defaultdict(list)
    for d in dids:
        theo_bac[vb_map[d]["thu_bac"]].append(d)
    hang = []
    for b in sorted(theo_bac, key=_khoa_bac):
        ds = sorted(theo_bac[b], key=lambda d: (vb_map[d]["ngay_hieu_luc"] or "9999", vb_map[d]["so_hieu"]))
        loai = ", ".join(sorted({vb_map[d]["loai"] for d in ds if vb_map[d]["loai"]}))
        nhan = f"Bậc {b}: {loai}" if b else f"Thứ bậc {CHUA_XEP}: {loai}"
        for i in range(0, len(ds), SO_NUT_MOT_HANG):
            hang.append({"bac": b, "nhan": nhan if i == 0 else "", "dids": ds[i:i + SO_NUT_MOT_HANG]})
    return hang


def cac_canh(dids: list[str], vb_map, dan_chieu: dict[tuple[str, str], int]) -> list[dict[str, Any]]:
    """Cạnh giữa hai văn bản của chủ đề: quan hệ trong thẻ (gộp hai chiều, không trùng) và dẫn chiếu VALIDATED."""
    trong = set(dids)
    canh: dict[tuple[str, str, str], dict[str, Any]] = {}
    for a in dids:
        v = vb_map[a]
        for loai, tu, den in ([("sua_doi", a, b) for b in v["amends"]] + [("sua_doi", b, a) for b in v["amended_by"]]
                              + [("thay_the", a, b) for b in v["supersedes"]] + [("thay_the", b, a) for b in v["superseded_by"]]
                              + [("huong_dan", a, b) for b in v["guides"]] + [("huong_dan", b, a) for b in v["guided_by"]]):
            if tu in trong and den in trong and tu != den:
                canh[(tu, den, loai)] = {"tu": tu, "den": den, "loai": loai, "so": 0}
    for (tu, den), so in dan_chieu.items():
        if tu in trong and den in trong:
            canh[(tu, den, "dan_chieu")] = {"tu": tu, "den": den, "loai": "dan_chieu", "so": so}
    return sorted(canh.values(), key=lambda c: (c["loai"], c["tu"], c["den"]))


def svg_so_do(dids: list[str], vb_map, canh: list[dict[str, Any]], tien_to: str) -> str:
    """Sơ đồ SVG vẽ sẵn (không cần JS): hàng theo thứ bậc, nút là văn bản, cạnh có mũi tên theo loại quan hệ."""
    W, H, GX, GY, TRAI, TREN = 168, 50, 26, 56, 190, 64
    hang = cac_hang_so_do(dids, vb_map)
    so_cot = max((len(h["dids"]) for h in hang), default=1)
    rong = TRAI + so_cot * (W + GX) + 20
    cao = TREN + len(hang) * (H + GY) + 10
    vi_tri: dict[str, tuple[float, float]] = {}
    phan = [f'<svg class="so-do" viewBox="0 0 {rong} {cao}" width="{rong}" '
            f'role="img" aria-label="Sơ đồ liên kết văn bản, hàng theo thứ bậc">',
            "<defs>" + "".join(
                f'<marker id="mui-{l}" class="mui mui--{l}" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" '
                f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"/></marker>'
                for l in LOAI_CANH) + "</defs>"]
    for r, h in enumerate(hang):
        y = TREN + r * (H + GY)
        phan.append(f'<g class="hang-bac" data-bac="{e(h["bac"])}" data-hang="{r}">')
        if h["nhan"]:
            phan.append(f'<text class="nhan-bac" x="8" y="{y + H / 2 + 4}">{e(h["nhan"][:30])}<title>{e(h["nhan"])}</title></text>')
        for c, d in enumerate(h["dids"]):
            v = vb_map[d]
            x = TRAI + c * (W + GX)
            vi_tri[d] = (x, y)
            lop = NHAN_TINH_TRANG.get(v["tinh_trang"], ("chua-ro", "Chưa kiểm tra tình trạng"))
            ten = nhan_ngan(v)
            ten = v["loai"] if v["so_hieu"] in ten else ten  # dòng 1 đã có số hiệu
            ten = ten if len(ten) <= 26 else ten[:25] + "…"
            the = (f'<g class="nut-vb nut-vb--{lop[0]}{"" if v["trong_kho"] else " nut-vb--ngoai-kho"}" data-doc-id="{e(d)}" '
                   f'data-bac="{e(v["thu_bac"])}" data-x="{x}" data-y="{y}">'
                   f'<title>{e(v["ten"])} ({e(v["so_hieu"])}) — {e(lop[1])}'
                   f'{"" if v["trong_kho"] else "; chưa nạp vào kho ngữ liệu"}</title>'
                   f'<rect x="{x}" y="{y}" width="{W}" height="{H}" rx="6"/>'
                   f'<text x="{x + 8}" y="{y + 20}" class="nut-vb__so">{e(v["so_hieu"])}</text>'
                   f'<text x="{x + 8}" y="{y + 38}" class="nut-vb__ten">{e(ten)}</text></g>')
            h_vb = href_van_ban(d, vb_map, tien_to)
            phan.append(f'<a href="{e(h_vb)}">{the}</a>' if h_vb else the)
        phan.append("</g>")
    duong = []
    for k in canh:
        (x1, y1), (x2, y2) = vi_tri[k["tu"]], vi_tri[k["den"]]
        lech = {"sua_doi": -10, "thay_the": 0, "huong_dan": 10, "dan_chieu": 20}[k["loai"]]
        if y1 == y2:  # cùng hàng: cung phía trên
            ax, bx = x1 + W / 2 + lech, x2 + W / 2 + lech
            d_ = f"M{ax},{y1} Q{(ax + bx) / 2},{y1 - 34 - abs(bx - ax) / 12} {bx},{y2}"
        else:
            di_xuong = y2 > y1
            ay, by = (y1 + H, y2) if di_xuong else (y1, y2 + H)
            ax, bx = x1 + W / 2 + lech, x2 + W / 2 + lech
            d_ = f"M{ax},{ay} C{ax},{(ay + by) / 2} {bx},{(ay + by) / 2} {bx},{by}"
        tieu_de = (f"{nhan_day_du(vb_map[k['tu']])} {LOAI_CANH[k['loai']]} {nhan_day_du(vb_map[k['den']])}"
                   + (f" — {k['so']} dẫn chiếu" if k["loai"] == "dan_chieu" else ""))
        duong.append(f'<path class="canh canh--{k["loai"]}" d="{d_}" marker-end="url(#mui-{k["loai"]})" '
                     f'data-tu="{e(k["tu"])}" data-den="{e(k["den"])}" data-loai="{e(k["loai"])}" data-so="{k["so"]}">'
                     f"<title>{e(tieu_de)}</title></path>")
    # cạnh vẽ trước nút để nút nằm trên
    return phan[0] + phan[1] + '<g class="cac-canh">' + "".join(duong) + "</g>" + "".join(phan[2:]) + "</svg>"


def chu_giai() -> str:
    muc = "".join(f'<li><svg width="34" height="10" aria-hidden="true"><line class="canh canh--{l}" x1="1" y1="5" x2="33" y2="5"/></svg> {e(t)}</li>'
                  for l, t in LOAI_CANH.items())
    tt = "".join(f'<li><span class="o-tt nut-vb--{m}"></span> {e(t)}</li>' for m, t in NHAN_TINH_TRANG.values())
    return (f'<ul class="chu-giai">{muc}</ul><ul class="chu-giai">{tt}'
            '<li><span class="o-tt nut-vb--ngoai-kho"></span> viền đứt: chưa nạp vào kho ngữ liệu (không mở được trang)</li></ul>')


def trang_chu_de(slug: str, vb_map, dan_chieu, moc, nut_co_that, tat_ca_chu_de: list[str]) -> str:
    dids = van_ban_cua_chu_de(vb_map, slug)
    canh = cac_canh(dids, vb_map, dan_chieu)
    tt = "../"
    dong = [
        f'<meta name="trang-a3" content="chu-de" data-chu-de="{e(slug)}">',
        f"# Chủ đề: {ten_chu_de(slug)} {{: #chu-de-{slug} }}",
        "",
        nut_cong_cu(),
        "",
        f"Trang tự sinh từ thẻ văn bản ({len(dids)} văn bản có chủ đề chính hoặc chủ đề phụ là `{slug}`) và dẫn chiếu "
        "đường ống đã nhận diện. Hàng của sơ đồ xếp theo thứ bậc ghi ở thẻ (`thu_bac`, theo Điều 4 Luật Ban hành văn bản "
        "quy phạm pháp luật). Sơ đồ chỉ để điều hướng, không xác định văn bản nào được áp dụng.",
        "",
        "Chủ đề khác: " + " · ".join(f'<a href="{e(s)}.html">{e(ten_chu_de(s))}</a>' for s in tat_ca_chu_de if s != slug)
        + ' · <a href="../lich-hieu-luc.html">Lịch hiệu lực</a>',
        "",
        "## Sơ đồ liên kết {: #so-do }",
        "",
        f'<div class="so-do-chu-de" data-chu-de="{e(slug)}">{svg_so_do(dids, vb_map, canh, tt)}</div>',
        "",
        chu_giai(),
        "",
        "## Văn bản theo thứ bậc {: #van-ban }",
        "",
        '<div class="table-wrap" style="overflow-x:auto;"><table class="vb-chu-de"><thead><tr><th>Thứ bậc</th><th>Văn bản</th>'
        "<th>Tình trạng</th><th>Hiệu lực</th><th>Kho ngữ liệu</th></tr></thead><tbody>"
        + "".join(
            f'<tr data-doc-id="{e(d)}"><td>{e(vb_map[d]["thu_bac"] or CHUA_XEP)}</td><td>{a_van_ban(d, vb_map, tt)}<br>'
            f'<small>{e(vb_map[d]["ten"])}</small></td>'
            f'<td>{e(NHAN_TINH_TRANG.get(vb_map[d]["tinh_trang"], ("", "Chưa kiểm tra tình trạng"))[1])}, {span_kiem_tra(vb_map[d])} '
            f'<span class="tinh-trang-tai-ngay" data-doc-id="{e(d)}"></span></td>'
            f'<td>{e(ngay_vn(vb_map[d]["ngay_hieu_luc"]) or "chưa ghi")}'
            f'{(" – " + e(ngay_vn(vb_map[d]["ngay_het_hieu_luc"]))) if vb_map[d]["ngay_het_hieu_luc"] else ""}</td>'
            f'<td>{"có" if vb_map[d]["trong_kho"] else "chưa nạp"}</td></tr>'
            for h in cac_hang_so_do(dids, vb_map) for d in h["dids"])
        + "</tbody></table></div>",
        "",
        "## Quan hệ giữa các văn bản {: #quan-he }",
        "",
    ]
    if canh:
        dong.append('<div class="table-wrap" style="overflow-x:auto;"><table class="quan-he"><thead><tr><th>Văn bản</th>'
                    "<th>Quan hệ</th><th>Văn bản</th><th>Nguồn</th></tr></thead><tbody>"
                    + "".join(f'<tr data-tu="{e(k["tu"])}" data-den="{e(k["den"])}" data-loai="{e(k["loai"])}">'
                              f"<td>{a_van_ban(k['tu'], vb_map, tt)}</td><td>{e(LOAI_CANH[k['loai']])}</td>"
                              f"<td>{a_van_ban(k['den'], vb_map, tt)}</td>"
                              f"<td>{'đường ống: ' + str(k['so']) + ' dẫn chiếu' if k['loai'] == 'dan_chieu' else 'thẻ văn bản'}</td></tr>"
                              for k in canh)
                    + "</tbody></table></div>")
    else:
        dong.append("Chưa có quan hệ nào giữa các văn bản của chủ đề.")
    moc_cd = [m for m in moc if m["doc_id"] in dids or m["boi"] in dids]
    dong += ["", "## Mốc hiệu lực của chủ đề {: #moc }", "",
             bang_dai_moc(moc_cd, vb_map, nut_co_that, tt) if moc_cd else "Chưa có mốc.", ""]
    return "\n".join(dong)


def danh_sach_chu_de(vb_map) -> list[str]:
    s = {v["chu_de_chinh"] for v in vb_map.values() if v["chu_de_chinh"]}
    s |= {x for v in vb_map.values() for x in v["chu_de_phu"]}
    return sorted(s)


# ------------------------------------------------------------------ ghi tệp

def nap_tu_thu_vien() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Thẻ và bảng sửa đổi của thư viện (THU_VIEN_VBPL hoặc ingest_rules.json)."""
    import thu_vien
    import tra_cuu
    return thu_vien.doc_tat_ca_the(), tra_cuu.doc_bang(tra_cuu.cac_tep_bang(thu_vien.goc_thu_vien()))


def ghi_trang(docs_dir: Path, registry: dict[str, Any], citations: dict[str, Any], thu_muc_documents: Path,
              cac_the: dict[str, dict[str, Any]] | None = None, hang: list[dict[str, Any]] | None = None,
              bang: dict[str, Any] | None = None) -> list[Path]:
    """Ghi docs/lich-hieu-luc.md và docs/chu-de/<chủ đề>.md. Trả danh sách tệp đã ghi. `bang`: bảng tình trạng
    chung (bang_tinh_trang.lap_bang); không truyền thì lập từ thẻ, bảng sửa đổi và kho ngữ liệu."""
    if cac_the is None or hang is None:
        cac_the, hang = nap_tu_thu_vien()
    if bang is None:
        import tra_cuu
        bang = bang_tinh_trang.lap_bang(cac_the, hang, tra_cuu.CayNut(Path(thu_muc_documents)),
                                        rieng=bang_tinh_trang.nap_rieng(cac_the))
    vb_map = gop_van_ban(registry, cac_the, bang)
    nut_co_that = cac_nut_co_that(thu_muc_documents)
    rieng = bang.get("hieu_luc_rieng") or {}
    moc = cac_moc(vb_map, hang, cac_the, rieng)
    dc = dem_dan_chieu(citations)
    ra = [Path(docs_dir) / "lich-hieu-luc.md"]
    ra[0].write_text(trang_lich(vb_map, moc, cac_the, hang, nut_co_that, rieng), encoding="utf-8")
    thu_muc = Path(docs_dir) / "chu-de"
    thu_muc.mkdir(parents=True, exist_ok=True)
    cd = danh_sach_chu_de(vb_map)
    for slug in cd:
        p = thu_muc / f"{slug}.md"
        p.write_text(trang_chu_de(slug, vb_map, dc, moc, nut_co_that, cd), encoding="utf-8")
        ra.append(p)
    return ra


def dong_muc_luc_trang_chu(vb_map: dict[str, dict[str, Any]]) -> list[str]:
    """Mục "Trang tổng hợp" của trang chủ."""
    cd = danh_sach_chu_de(vb_map)
    return ["## Trang tổng hợp", "",
            "- **[Lịch hiệu lực](lich-hieu-luc.md)** — ma trận lĩnh vực × năm, dải mốc hiệu lực và sửa đổi, phần dữ liệu còn thiếu",
            "- **Trang chủ đề (sơ đồ liên kết theo thứ bậc):** "
            + " · ".join(f"[{ten_chu_de(s)}](chu-de/{s}.md)" for s in cd), ""]
