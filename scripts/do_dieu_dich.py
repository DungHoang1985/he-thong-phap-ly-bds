"""scripts/do_dieu_dich.py
Thước đo "Điều đích lọt ngữ cảnh" cho bước tìm (đề xuất Đ3, rà soát 08/11/2026; cổng GĐ2b tiêu chí B8).

Với mỗi câu hỏi kiểm đã khóa băm (tests/cau_hoi_kiem/), đếm số Điều đích (Điều chứa đáp án, anh Dũng duyệt) có mặt
trong phần mà mô hình AI được đọc, trên hai đường trả lời:
  - tim_dieu: kết quả scripts/tim_dieu.py tại ngày hỏi giả định của bộ câu — danh sách Điều tìm được và phần mở rộng
    (Điều sửa, Điều hiệu lực của văn bản sửa, dẫn chiếu đi, dẫn chiếu đến riêng);
  - tro_ly: ngữ cảnh trợ lý chat của cổng ghép từ 8 mục đầu (docs/js/legal_ai.js: retrieve + buildContext), chạy bằng
    node trên docs/js/search_index.js.
Không gọi mô hình AI, không gọi mạng, không ghi vào cây mã nguồn. Bốn bộ câu:
  - cu: 16 câu duyệt 08/11/2026, đã được nhìn khi làm tim_dieu.py → số đo lạc quan, chỉ dùng chống tụt;
  - moi: 10 câu duyệt 10/11/2026, khóa băm và lưu Git trước lần chạy đầu → thước đo độc lập hơn;
  - ba: 12 câu viết mù (người viết không xem công cụ tìm), lời thường của người làm nghề, duyệt 10/11/2026; đã được
    nhìn khi sửa tim_dieu.py ngày 11/11/2026 → từ đó chỉ dùng chống tụt;
  - bon: 12 câu viết mù, duyệt 11/11/2026, khóa băm và lưu Git sau khi phần sửa tim_dieu.py đã lưu Git và trước lần
    chạy đầu → thước đo độc lập của lần sửa đó;
  - nam: 12 câu viết mù (có loại "Hỏi theo tên văn bản", "Điều dài"), duyệt 12/11/2026, khóa băm và lưu Git trước khi
    sửa trợ lý chat (Đ2, Đ5, Đ6) → thước đo độc lập của các lần sửa trợ lý.
Ngưỡng (anh Dũng chọn 10/11/2026, phương án "Chống tụt + 80% bộ mới") ở hằng NGUONG; đổi ngưỡng phải lập ngoại lệ
QUY-TAC mục 4. Tệp câu hỏi lệch mã băm đã khóa, thiếu thư viện (không tra được hiệu lực) hay không chạy được node →
không đạt.

Dùng:
  python scripts/do_dieu_dich.py                 # in bảng, mã thoát 0 khi đạt mọi ngưỡng
  python scripts/do_dieu_dich.py --json
"""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tim_dieu

ROOT = Path(__file__).resolve().parent.parent
THU_MUC_CAU = "tests/cau_hoi_kiem"
TEP_KHOA = "khoa.json"
DUONG = ("tim_dieu", "tro_ly")
# Ngưỡng: ("so", n) = số Điều đích lọt tối thiểu; ("ty_le", r) = tỷ lệ tối thiểu trên tổng Điều đích của bộ.
# Anh Dũng chọn 10/11/2026. tim_dieu bộ cũ: giữ 25/25 (số đo 08/11). Trợ lý chat chưa sửa (Đ2, Đ5 để sau) nên chỉ
# chống tụt: bộ cũ ≥ 17/25 (số đo rà soát 08/11); bộ mới ≥ 6/13, số đo lần đầu sau khi khóa (10/11/2026).
# Bộ ba (12 câu viết mù, khóa 10/11/2026): anh Dũng chọn "chống tụt cả hai đường" — sàn là số đo lần đầu sau khi khóa:
# tim_dieu 12/16, trợ lý chat 8/16. Nâng sàn khi công cụ tốt lên; hạ sàn phải lập ngoại lệ.
# 11/11/2026: tim_dieu.py sửa theo chẩn đoán bộ ba → sàn bộ ba của tim_dieu nâng lên 16/16 (số đo sau sửa). Bộ bốn
# (12 câu viết mù, khóa 11/11/2026): sàn chống tụt là số đo lần đầu sau khi khóa — tim_dieu 13/16 (bản trước khi sửa
# đo trên cùng bộ: 12/16), trợ lý chat 6/16.
# 12/11/2026, Đ2 (nhãn và tên văn bản của trợ lý lấy từ chỉ mục). Bộ năm (12 câu viết mù, khóa 12/11/2026 trước khi sửa
# trợ lý): sàn chống tụt là số đo lần đầu sau khi khóa — tim_dieu 13/14, trợ lý chat 7/14 (trước và sau Đ2 như nhau;
# Đ2 không đổi số Điều đích lọt ở bộ nào). Nâng sàn trợ lý sau Đ5, Đ6 theo số đo.
NGUONG: dict[str, dict[str, tuple[str, float]]] = {
    "tim_dieu": {"cu": ("so", 25), "moi": ("ty_le", 0.8), "ba": ("so", 16), "bon": ("so", 13), "nam": ("so", 13)},
    "tro_ly": {"cu": ("so", 17), "moi": ("so", 6), "ba": ("so", 8), "bon": ("so", 6), "nam": ("so", 7)},
}
SO_NGUON_TRO_LY = 8  # TOP_K của docs/js/legal_ai.js

# Chạy đúng hai hàm của trợ lý (retrieve, buildContext) trong node; in JSON [{ma, top, trong_ngu_canh}].
MA_NODE_TRO_LY = r"""
const fs = require('fs');
const [tepChiMuc, tepTroLy, soNguon] = process.argv.slice(1);
const chu = fs.readFileSync(tepChiMuc, 'utf8');
globalThis.__SEARCH_INDEX__ = JSON.parse(chu.replace(/^window\.__SEARCH_INDEX__ = /, '').replace(/;\s*$/, ''));
const AI = require(tepTroLy);
const ra = JSON.parse(fs.readFileSync(0, 'utf8')).map(q => {
  const hits = AI.retrieve(q.hoi, Number(soNguon));
  const top = hits.map(h => h.location.split('#')[1]);
  const nguCanh = AI.buildContext(hits, '.') + '\n';
  return { ma: q.ma, top: top, trong_ngu_canh: top.filter(id => nguCanh.indexOf('#' + id + '\n') !== -1),
           ky_tu_ngu_canh: nguCanh.length };
});
process.stdout.write(JSON.stringify(ra));
"""


class LoiDo(Exception):
    pass


def sha256_tep(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def doc_bo(goc: Path = ROOT) -> dict[str, dict[str, Any]]:
    """Đọc hai bộ câu hỏi và khóa; mọi tệp ghi trong khóa phải có và khớp mã băm, không thì LoiDo."""
    thu_muc = goc / THU_MUC_CAU
    tep_khoa = thu_muc / TEP_KHOA
    if not tep_khoa.is_file():
        raise LoiDo(f"không có {THU_MUC_CAU}/{TEP_KHOA}")
    khoa = json.loads(tep_khoa.read_text(encoding="utf-8"))
    loi = []
    for ten, bam in sorted((khoa.get("sha256") or {}).items()):
        p = thu_muc / ten
        if not p.is_file():
            loi.append(f"thiếu {ten}")
        elif sha256_tep(p) != bam:
            loi.append(f"lệch mã băm {ten}")
    bo: dict[str, dict[str, Any]] = {}
    for ten_bo in sorted(NGUONG["tim_dieu"]):
        k = (khoa.get("bo") or {}).get(ten_bo)
        if not k or k.get("tep") not in (khoa.get("sha256") or {}) or not k.get("nguoi_duyet"):
            loi.append(f"khóa thiếu bộ {ten_bo}, mã băm của bộ hoặc người duyệt")
            continue
        if not (thu_muc / k["tep"]).is_file():
            continue
        cau = json.loads((thu_muc / k["tep"]).read_text(encoding="utf-8"))
        if len(cau) != k.get("so_cau"):
            loi.append(f"bộ {ten_bo}: {len(cau)} câu, khóa ghi {k.get('so_cau')}")
        bo[ten_bo] = {"cau": cau, "ngay": date.fromisoformat(k["ngay_hoi_gia_dinh"]), "tep": k["tep"],
                      "nguoi_duyet": k["nguoi_duyet"], "ngay_duyet": k.get("ngay_duyet")}
    if loi:
        raise LoiDo("bộ câu hỏi kiểm lệch khóa: " + "; ".join(loi))
    return bo


def ma_gach(ma: str) -> str:
    return ma.replace("::", "-")


def do_tim_dieu(cau: list[dict[str, Any]], ngay: date, kho: Any) -> dict[str, list[str]]:
    """Mã câu → mọi mã đơn vị (dạng gạch nối) mà tim_dieu.py đưa ra cho câu đó, kể cả phần mở rộng."""
    return {q["ma"]: [ma_gach(m) for m in kho.cac_ma(kho.tim(q["hoi"], ngay, ngay))] for q in cau}


def do_tro_ly_chat(cau: list[dict[str, Any]], goc: Path = ROOT) -> dict[str, list[str]]:
    """Mã câu → mã các mục nằm trong ngữ cảnh trợ lý chat gửi cho AI (8 mục đầu, sau giới hạn độ dài)."""
    chi_muc, tro_ly = goc / "docs" / "js" / "search_index.js", goc / "docs" / "js" / "legal_ai.js"
    thieu = [str(p) for p in (chi_muc, tro_ly) if not p.is_file()]
    if thieu:
        raise LoiDo("thiếu tệp của trợ lý chat (chưa dựng?): " + ", ".join(thieu))
    tep_cau = json.dumps(cau, ensure_ascii=False)
    try:
        r = subprocess.run(["node", "-e", MA_NODE_TRO_LY, str(chi_muc), str(tro_ly), str(SO_NGUON_TRO_LY)],
                           input=tep_cau.encode("utf-8"), capture_output=True, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LoiDo(f"không chạy được node: {exc}") from exc
    if r.returncode != 0:
        raise LoiDo("node lỗi: " + r.stderr.decode("utf-8", "replace")[-500:])
    return {x["ma"]: list(x["trong_ngu_canh"]) for x in json.loads(r.stdout.decode("utf-8"))}


def toi_thieu(nguong: tuple[str, float], tong: int) -> int:
    """Số Điều đích lọt tối thiểu ứng với một ngưỡng trên bộ có `tong` Điều đích."""
    kieu, gia_tri = nguong
    if kieu == "so":
        return int(gia_tri)
    if kieu == "ty_le":
        return math.ceil(gia_tri * tong - 1e-9)
    raise LoiDo(f"kiểu ngưỡng lạ: {kieu}")


def cham(cau: list[dict[str, Any]], co: dict[str, list[str]], nguong: tuple[str, float]) -> dict[str, Any]:
    """So Điều đích từng câu với các mã có trong ngữ cảnh → số lọt, số câu đủ đích, Điều đích thiếu, đạt/không."""
    lot = tong = cau_du = cau_co_dich = 0
    thieu: dict[str, list[str]] = {}
    for q in cau:
        dich = list(q.get("dich") or [])
        if not dich:
            continue
        trong = set(co.get(q["ma"]) or [])
        mat = [d for d in dich if d not in trong]
        cau_co_dich += 1
        tong += len(dich)
        lot += len(dich) - len(mat)
        cau_du += not mat
        if mat:
            thieu[q["ma"]] = mat
    can = toi_thieu(nguong, tong)
    return {"lot": lot, "tong": tong, "cau_du": cau_du, "cau_co_dich": cau_co_dich, "toi_thieu": can,
            "nguong": f"≥ {can}/{tong}" + (f" ({nguong[1]:.0%})" if nguong[0] == "ty_le" else ""),
            "dat": tong > 0 and lot >= can, "thieu": thieu}


def kiem(goc: Path = ROOT, kho_vbpl: Path | None = None, *, kho_tim: Any = None,
         tro_ly: Callable[[list[dict[str, Any]]], dict[str, list[str]]] | None = None,
         nguong: dict[str, dict[str, tuple[str, float]]] | None = None) -> dict[str, Any]:
    """Đo cả hai đường trên cả hai bộ. `kho_tim`, `tro_ly`, `nguong` để kiểm thử thay thế; mặc định đo thật."""
    nguong = NGUONG if nguong is None else nguong
    bc: dict[str, Any] = {"thu_muc": THU_MUC_CAU, "khoa_khop": False, "loi": [], "bo": {}, "dat": False}
    try:
        bo = doc_bo(goc)
        bc["khoa_khop"] = True
        if kho_tim is None:
            kho_tim = tim_dieu.nap(goc, kho_vbpl)
        if getattr(kho_tim, "loi_hieu_luc", ""):
            raise LoiDo(f"không tra được hiệu lực, sửa đổi (thiếu thư viện?): {kho_tim.loi_hieu_luc}")
        tro_ly = tro_ly or (lambda cau: do_tro_ly_chat(cau, goc))
        for ten, b in bo.items():
            kq = {"tim_dieu": cham(b["cau"], do_tim_dieu(b["cau"], b["ngay"], kho_tim), nguong["tim_dieu"][ten]),
                  "tro_ly": cham(b["cau"], tro_ly(b["cau"]), nguong["tro_ly"][ten])}
            bc["bo"][ten] = {"tep": b["tep"], "so_cau": len(b["cau"]), "ngay_hoi": b["ngay"].isoformat(),
                             "nguoi_duyet": b["nguoi_duyet"], "ngay_duyet": b["ngay_duyet"], **kq}
            bc["loi"] += [f"bộ {ten}, {d}: {kq[d]['lot']}/{kq[d]['tong']} Điều đích lọt, ngưỡng {kq[d]['nguong']}"
                          for d in DUONG if not kq[d]["dat"]]
    except LoiDo as exc:
        bc["loi"].append(str(exc))
    bc["dat"] = bc["khoa_khop"] and not bc["loi"] and len(bc["bo"]) == len(nguong["tim_dieu"])
    return bc


def in_chu(bc: dict[str, Any]) -> str:
    d = [f"Điều đích lọt ngữ cảnh — {'ĐẠT' if bc['dat'] else 'KHÔNG ĐẠT'} (khóa {'khớp' if bc['khoa_khop'] else 'LỆCH'})"]
    for ten, b in bc["bo"].items():
        d.append(f"Bộ {ten} ({b['so_cau']} câu, ngày hỏi {b['ngay_hoi']}, duyệt {b['ngay_duyet']}):")
        for duong in DUONG:
            k = b[duong]
            d.append(f"  {duong:9} {k['lot']}/{k['tong']} Điều đích · {k['cau_du']}/{k['cau_co_dich']} câu đủ đích · "
                     f"ngưỡng {k['nguong']} · {'đạt' if k['dat'] else 'KHÔNG ĐẠT'}")
            for ma, mat in sorted(k["thieu"].items()):
                d.append(f"            thiếu {ma}: {', '.join(mat)}")
    d += [f"Lỗi: {x}" for x in bc["loi"]]
    return "\n".join(d)


def main() -> int:
    ap = argparse.ArgumentParser(description="Đo Điều đích lọt ngữ cảnh trên bộ câu hỏi kiểm đã khóa (B8)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    tim_dieu.tra_cuu.dat_dau_ra_utf8()
    bc = kiem(kho_vbpl=Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None)
    print(json.dumps(bc, ensure_ascii=False, indent=2) if a.json else in_chu(bc))
    return 0 if bc["dat"] else 1


if __name__ == "__main__":
    sys.exit(main())
