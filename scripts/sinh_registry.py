"""scripts/sinh_registry.py
Sinh data/config/registry.json và data/config/metadata.json từ THẺ VĂN BẢN trong thư viện của kho (A2 cổng GĐ2a).

Nguồn:
  - Thẻ văn bản (KHO-02 mục 14) qua scripts/thu_vien.py: số hiệu, tên, loại, cơ quan, doc_id, ngày, tình trạng,
    quan hệ sửa đổi/thay thế/hướng dẫn, sha256 tệp gốc, bậc nguồn, dự kiến.
  - data/config/cau_truc_van_ban.json: phần thẻ không có — văn bản nào trong kho ngữ liệu (IN_CORPUS), số lượng cấu
    trúc đã kiểm tay (Gate 1 #0), nút bằng chứng ngày ban hành/hiệu lực, ghi chú tệp gốc.
  - data/config/bi_danh.json: bí danh, tên gọi tắt cho máy dẫn chiếu (kế thừa Project 7).
Thẻ là căn cứ: trường có trong thẻ không chép tay vào hai tệp sinh ra. Mọi doc_id phải theo quy tắc K1 (ids.py).

Dùng:
  python scripts/sinh_registry.py --ghi     # sinh và ghi hai tệp
  python scripts/sinh_registry.py --kiem    # sinh ra bộ nhớ, so với hai tệp trên đĩa: khớp → thoát 0 (A2)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids
import thu_vien

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "data" / "config"
TEP_REGISTRY = CONFIG / "registry.json"
TEP_METADATA = CONFIG / "metadata.json"
TEP_CAU_TRUC = CONFIG / "cau_truc_van_ban.json"
TEP_BI_DANH = CONFIG / "bi_danh.json"

LOAI_SANG_TYPE = {
    "Luật": "LUAT", "Bộ luật": "BO_LUAT", "Nghị quyết": "NGHI_QUYET", "Pháp lệnh": "PHAP_LENH",
    "Nghị định": "NGHI_DINH", "Quyết định": "QUYET_DINH", "Thông tư": "THONG_TU", "Thông tư liên tịch": "THONG_TU_LIEN_TICH",
    "Chỉ thị": "CHI_THI", "Công văn": "CONG_VAN", "Thông báo": "THONG_BAO", "Hướng dẫn": "HUONG_DAN",
    "Văn bản hợp nhất": "VAN_BAN_HOP_NHAT",
}
# Suy loại từ ký hiệu khi số hiệu được dẫn chiếu không có thẻ (chỉ để đặt doc_id trong supersedes/superseded_by).
KY_HIEU_SANG_LOAI = [("TTLT", "Thông tư liên tịch"), ("NĐ", "Nghị định"), ("ND", "Nghị định"), ("TT", "Thông tư"),
                     ("QĐ", "Quyết định"), ("QD", "Quyết định"), ("NQ", "Nghị quyết"), ("CT", "Chỉ thị"), ("QH", "Luật")]
TRUONG_HIEU_LUC = ("tinh_trang", "ngay_ban_hanh", "ngay_hieu_luc", "ngay_het_hieu_luc", "ngay_kiem_tra",
                   "bac_nguon", "du_kien", "du_kien_nguon", "du_kien_tin_cay", "du_kien_ngay_ghi")


class LoiSinh(Exception):
    pass


def doc_json(p: Path) -> dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def loai_tu_so_hieu(so_hieu: str) -> str:
    kh = ids.phan_tich_so_hieu(so_hieu)["ky_hieu"]
    dau = kh.split("-")[0].upper()
    for tien, loai in KY_HIEU_SANG_LOAI:
        if dau.startswith(tien):
            return loai
    raise LoiSinh(f"Không suy được loại văn bản từ số hiệu {so_hieu!r} (cần thẻ trong thư viện)")


def doc_id_cua_so_hieu(so_hieu: str, theo_so_hieu: dict[str, str]) -> str:
    """doc_id của một số hiệu được dẫn chiếu: ưu tiên thẻ có thật; không có thẻ thì suy từ ký hiệu."""
    if so_hieu in theo_so_hieu:
        return theo_so_hieu[so_hieu]
    return ids.doc_id_tu_so_hieu(so_hieu, loai_tu_so_hieu(so_hieu))


def bi_danh_mac_dinh(the: dict[str, Any]) -> dict[str, list[str]]:
    so = the["so_hieu"]
    return {"short_names": [], "aliases": [f"{the['loai']} số {so}", so]}


def sinh(cac_the: dict[str, dict[str, Any]], cau_truc: dict[str, Any], bi_danh: dict[str, Any]) -> tuple[dict, dict]:
    corpus = cau_truc.get("van_ban") or {}
    bd = bi_danh.get("van_ban") or {}
    thieu = sorted(set(corpus) - set(cac_the))
    if thieu:
        raise LoiSinh(f"cau_truc_van_ban.json có văn bản không có thẻ trong thư viện: {thieu}")
    thieu = sorted(set(bd) - set(cac_the))
    if thieu:
        raise LoiSinh(f"bi_danh.json có doc_id không có thẻ trong thư viện: {thieu}")
    for did in corpus:
        if not thu_vien.tep_may_doc(cac_the[did]):
            raise LoiSinh(f"Văn bản trong kho ngữ liệu {did} không có tệp gốc {thu_vien.TEP_GOC} trong thư viện")
    theo_so_hieu = {the["so_hieu"]: did for did, the in cac_the.items()}

    docs: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    # Thứ tự: văn bản trong kho ngữ liệu trước (theo thứ tự cau_truc), rồi văn bản ngoài theo doc_id.
    thu_tu = list(corpus) + sorted(d for d in cac_the if d not in corpus)
    for did in thu_tu:
        the = cac_the[did]
        ids.kiem_doc_id(did)
        if did != ids.doc_id_tu_the(the):
            raise LoiSinh(f"doc_id {did} khác mã tính từ thẻ ({ids.doc_id_tu_the(the)}); thẻ là căn cứ — sửa hàm hoặc lập phiếu")
        loai_type = LOAI_SANG_TYPE.get(the["loai"])
        if not loai_type:
            raise LoiSinh(f"Loại văn bản chưa có mã type: {the['loai']!r} ({did})")
        trong_corpus = did in corpus
        bdx = bd.get(did) or bi_danh_mac_dinh(the)
        d: dict[str, Any] = {
            "doc_id": did,
            "status": "IN_CORPUS" if trong_corpus else "KNOWN_EXTERNAL",
            "type": loai_type,
        }
        if trong_corpus:
            d["path"] = f"{corpus[did]['field']}/{did}.html"
        d.update({
            "number": the["so_hieu"], "official_number": the["so_hieu"], "title": the["ten"],
            "issuing_body": the["co_quan"],
        })
        if the.get("ngay_hieu_luc"):
            d["effective_date"] = the["ngay_hieu_luc"]
        d["short_names"] = list(bdx.get("short_names", []))
        d["aliases"] = list(bdx.get("aliases", []))
        thay_the = [doc_id_cua_so_hieu(x, theo_so_hieu) for x in the.get("thay_the") or []]
        if thay_the:
            d["supersedes"] = thay_the
        bi_thay = [doc_id_cua_so_hieu(x, theo_so_hieu) for x in the.get("bi_thay_the_boi") or []]
        if bi_thay:
            d["superseded_by"] = bi_thay[0]
            if len(bi_thay) > 1:
                d["superseded_by_all"] = bi_thay
        for k, k2 in (("sua_doi", "amends"), ("bi_sua_doi_boi", "amended_by"), ("huong_dan", "guides"),
                      ("duoc_huong_dan_boi", "guided_by")):
            v = [doc_id_cua_so_hieu(x, theo_so_hieu) for x in the.get(k) or []]
            if v:
                d[k2] = v
        if bdx.get("note"):
            d["note"] = bdx["note"]
        d["hieu_luc"] = {k: the.get(k, "") for k in TRUONG_HIEU_LUC}
        d["the_van_ban"] = {"thu_muc": ids.thu_muc_tu_doc_id(did), "chu_de_chinh": the["chu_de_chinh"],
                            "nhom": the["nhom"], "loai_the": the.get("loai_the") or "đầy đủ",
                            "so_phieu": the.get("so_phieu", ""), "nguoi_duyet": the.get("nguoi_duyet", "")}
        docs.append(d)

        if trong_corpus:
            ct = corpus[did]
            bc = ct["bang_chung_ngay"]
            tep_doc = thu_vien.tep_doc_cua_the(the)
            m: dict[str, Any] = {
                "document_id": did, "field": ct["field"], "document_type": loai_type, "type": loai_type,
                "title": the["ten"], "official_number": the["so_hieu"], "number": the["so_hieu"],
                "issuing_body": the["co_quan"], "nhom": the["nhom"],
                "source_file": f"{the['chu_de_chinh']}/{the['nhom']}/{ids.thu_muc_tu_doc_id(did)}/{tep_doc[0]['tep']}",
                "sha256": the["sha256"],
                "issue_date": the["ngay_ban_hanh"], "effective_date": the["ngay_hieu_luc"],
                "dates": {
                    "promulgated": {"value": the["ngay_ban_hanh"], "evidence_node": bc["ban_hanh"]["nut"],
                                    **({"ghi_chu": bc["ban_hanh"]["ghi_chu"]} if bc["ban_hanh"].get("ghi_chu") else {})},
                    "effective": {"value": the["ngay_hieu_luc"], "evidence_node": bc["hieu_luc"]["nut"]},
                },
                "expected_counts": ct["expected_counts"],
                "counts_verified_by_human": ct["counts_verified_by_human"],
                "hieu_luc": d["hieu_luc"],
            }
            if [x["tep"] for x in tep_doc] != [thu_vien.TEP_GOC]:
                m["tep_doc"] = tep_doc
            if ct.get("dem_theo_so_lan_nhac"):
                m["dem_theo_so_lan_nhac"] = ct["dem_theo_so_lan_nhac"]
            if ct.get("khoan_lech_so"):
                m["khoan_lech_so"] = ct["khoan_lech_so"]
            if ct.get("ngoac_thieu_dong"):
                m["ngoac_thieu_dong"] = ct["ngoac_thieu_dong"]
            if ct.get("khoan_khong_tach_diem"):
                m["khoan_khong_tach_diem"] = ct["khoan_khong_tach_diem"]
            if ct.get("khung_chu_da_kiem"):
                m["khung_chu_da_kiem"] = ct["khung_chu_da_kiem"]
            if ct.get("diem_bo_chu"):
                m["diem_bo_chu"] = ct["diem_bo_chu"]
            if ct.get("phu_luc_chu_thuong"):
                m["phu_luc_chu_thuong"] = ct["phu_luc_chu_thuong"]
            if ct.get("ghi_chu_tep_goc"):
                m["ghi_chu_tep_goc"] = ct["ghi_chu_tep_goc"]
            meta[did] = m
    return {"documents": docs}, meta


def nap_nguon(rules: dict[str, Any] | None = None, goc_cau_hinh: Path = CONFIG,
              cac_the: dict[str, dict[str, Any]] | None = None) -> tuple[dict, dict]:
    cac_the = cac_the if cac_the is not None else thu_vien.doc_tat_ca_the(rules)
    return sinh(cac_the, doc_json(goc_cau_hinh / "cau_truc_van_ban.json"), doc_json(goc_cau_hinh / "bi_danh.json"))


def van_ban(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def so_khac(cu: Any, moi: Any, duong: str = "") -> list[str]:
    if isinstance(cu, dict) and isinstance(moi, dict):
        ra = []
        for k in sorted(set(cu) | set(moi)):
            if k not in cu:
                ra.append(f"{duong}.{k}: thiếu trên đĩa")
            elif k not in moi:
                ra.append(f"{duong}.{k}: thừa trên đĩa")
            else:
                ra += so_khac(cu[k], moi[k], f"{duong}.{k}")
        return ra
    if isinstance(cu, list) and isinstance(moi, list):
        if len(cu) != len(moi):
            return [f"{duong}: số phần tử {len(cu)} ≠ {len(moi)}"]
        ra = []
        for i, (a, b) in enumerate(zip(cu, moi)):
            ra += so_khac(a, b, f"{duong}[{i}]")
        return ra
    return [] if cu == moi else [f"{duong}: {cu!r} ≠ {moi!r}"]


def kiem(goc_cau_hinh: Path = CONFIG, rules: dict[str, Any] | None = None,
         cac_the: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """A2: hai tệp trên đĩa phải bằng đúng bản sinh từ thẻ."""
    try:
        reg, meta = nap_nguon(rules, goc_cau_hinh, cac_the)
    except (thu_vien.LoiThuVien, LoiSinh, ValueError, OSError, KeyError) as exc:
        return {"khop": False, "loi": [f"không sinh được: {exc}"], "khac": []}
    khac = []
    for ten, moi in (("registry.json", reg), ("metadata.json", meta)):
        p = goc_cau_hinh / ten
        if not p.exists():
            khac.append(f"{ten}: chưa có trên đĩa")
            continue
        khac += [f"{ten}{x}" for x in so_khac(doc_json(p), moi)]
    return {"khop": not khac, "loi": [], "khac": khac, "so_van_ban": len(reg["documents"]),
            "so_trong_corpus": len(meta)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ghi", action="store_true")
    g.add_argument("--kiem", action="store_true")
    a = ap.parse_args(argv)
    if a.kiem:
        bc = kiem()
        print(json.dumps(bc, ensure_ascii=False, indent=2))
        return 0 if bc["khop"] else 1
    try:
        reg, meta = nap_nguon()
    except (thu_vien.LoiThuVien, LoiSinh) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    TEP_REGISTRY.write_text(van_ban(reg), encoding="utf-8")
    TEP_METADATA.write_text(van_ban(meta), encoding="utf-8")
    print(f"Đã ghi {TEP_REGISTRY.name} ({len(reg['documents'])} văn bản) và {TEP_METADATA.name} ({len(meta)} trong kho ngữ liệu)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
