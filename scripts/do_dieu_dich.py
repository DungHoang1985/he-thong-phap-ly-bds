"""scripts/do_dieu_dich.py
Thước đo "Điều đích lọt ngữ cảnh" cho bước tìm (đề xuất Đ3, rà soát 08/11/2026; cổng GĐ2b tiêu chí B8).

Với mỗi câu hỏi kiểm đã khóa băm (tests/cau_hoi_kiem/), đếm số Điều đích (Điều chứa đáp án, anh Dũng duyệt) có mặt
trong phần mà mô hình AI được đọc, trên hai đường trả lời:
  - tim_dieu: kết quả scripts/tim_dieu.py tại ngày hỏi giả định của bộ câu — danh sách Điều tìm được và phần mở rộng
    (Điều sửa, Điều hiệu lực của văn bản sửa, dẫn chiếu đi, dẫn chiếu đến riêng);
  - tro_ly: ngữ cảnh trợ lý chat của cổng ghép từ 8 mục đầu (docs/js/legal_ai.js: retrieveLoiTim + buildContext), chạy bằng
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
    # E-N3-03 (06/12/2026): 8 văn bản N3 có 48 đơn vị chứa «chuyển nhượng», 39 tính vào thống kê (9 thuộc văn bản hết
    # hiệu lực — Luật 61/2020: 8, Luật 39/2019: 1 — không tính); số đơn vị chứa từ 165 → 204, tổng đơn vị 1831 → 1923
    # → IDF giảm, Điều 127 Luật Doanh nghiệp (N05) rơi khỏi danh sách: bộ ba 16 → 15 (cả ô Tìm Điều).
    "tim_dieu": {"cu": ("so", 25), "moi": ("ty_le", 0.8), "ba": ("so", 15), "bon": ("so", 10), "nam": ("so", 13)},
    # E-N2-05 (06/12/2026): nạp 11 văn bản Đất đai (đợt N2, 39 văn bản) → các Điều dài của nhóm Đất đai chen vào
    # danh sách: bộ bốn tim_dieu, ô Tìm Điều 13 → 10/16, ngữ cảnh AI 10 → 9/16; anh Dũng chọn «Hạ sàn, mở đợt sau»
    # (cải tiến bộ tìm, đo bằng bộ câu viết mù mới).
    # E-K3-06 (K3b, anh Dũng duyệt 13/11/2026): ngữ cảnh AI tùy chọn lấy từ lõi chung — sàn nâng lên số đo lần đầu
    # sau khi đổi (13/11/2026): 20/25 · 13/13 · 11/16 · 10/16 · 9/14 (trước: 17/6/8/6/7 của bộ tìm cũ).
    # B8 sau đợt nạp N1 (anh Dũng chọn 22/11/2026 «Nâng sàn AI lên số đo mới»): ngữ cảnh AI lấy theo điểm, kèm Điều sửa
    # đổi đang hiệu lực; xếp hạng ưu tiên văn bản còn hiệu lực — sàn nâng lên số đo sau sửa 21/13/14/10/12.
    # E-N2-10 (06/12/2026, kiểm toán 09 Gemini, theo ủy quyền anh Dũng): sau PĐX-2026-086 các Điều Đất đai chen vào
    # 8 mục đầu của ngữ cảnh AI → hạ về số đo: ba 14 → 13, cu 21 → 20, moi 13 → 12; đợt cải tiến xếp hạng của
    # E-N2-05 phải nâng lại (sàn trước N2: ba 14, cu 21, moi 13, bon 10, bộ sáu 18).
    "tro_ly": {"cu": ("so", 20), "moi": ("so", 12), "ba": ("so", 13), "bon": ("so", 9), "nam": ("so", 12)},
}
SO_NGUON_TRO_LY = 8  # TOP_K của docs/js/legal_ai.js

# Chạy đúng các hàm của trợ lý trong node; in JSON [{ma, top, trong_ngu_canh}]. Từ K3b (N2): ngữ cảnh của AI tùy
# chọn lấy từ lõi chung (retrieveLoiTim — loi_tim.js, chỉ mục chi_muc_tim.js, bảng tinh_trang.js) tại ngày hỏi. K5b
# (E-K5-01): bộ tìm cũ (retrieve) đã gỡ; thiếu tệp lõi chung thì báo lỗi.
MA_NODE_TRO_LY = r"""
const fs = require('fs');
const [tepChiMuc, tepTroLy, soNguon, tepLoi, tepChiMucTim, tepBang, ngay] = process.argv.slice(1);
const doc = (t, ten) => JSON.parse(fs.readFileSync(t, 'utf8').replace(new RegExp('^window\\.' + ten + ' = '), '').replace(/;\s*$/, ''));
globalThis.__SEARCH_INDEX__ = doc(tepChiMuc, '__SEARCH_INDEX__');
require(tepLoi);
globalThis.__CHI_MUC_TIM__ = doc(tepChiMucTim, '__CHI_MUC_TIM__');
globalThis.__TINH_TRANG__ = doc(tepBang, '__TINH_TRANG__');
const AI = require(tepTroLy);
const ra = JSON.parse(fs.readFileSync(0, 'utf8')).map(q => {
  const hits = AI.retrieveLoiTim(q.hoi, ngay, Number(soNguon));
  if (hits === null) throw new Error('trợ lý không nạp được lõi chung (loi_tim.js, chi_muc_tim.js, tinh_trang.js)');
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


def do_tro_ly_chat(cau: list[dict[str, Any]], goc: Path = ROOT, ngay: date | None = None) -> dict[str, list[str]]:
    """Mã câu → mã các mục nằm trong ngữ cảnh trợ lý chat gửi cho AI (8 mục đầu, sau giới hạn độ dài), tại ngày hỏi
    `ngay` (mặc định hôm nay) — từ K3b ngữ cảnh lấy từ lõi chung khi đã dựng chỉ mục của ô «Tìm Điều»."""
    js = goc / "docs" / "js"
    chi_muc, tro_ly = js / "search_index.js", js / "legal_ai.js"
    # K5b (E-K5-01): trợ lý không còn bộ tìm cũ — thiếu tệp lõi chung là lỗi, không đo nhầm đường khác
    thieu = [str(p) for p in (chi_muc, tro_ly, js / "loi_tim.js", js / "chi_muc_tim.js", js / "tinh_trang.js")
             if not p.is_file()]
    if thieu:
        raise LoiDo("thiếu tệp của trợ lý chat (chưa dựng?): " + ", ".join(thieu))
    tep_cau = json.dumps(cau, ensure_ascii=False)
    try:
        r = subprocess.run(["node", "-e", MA_NODE_TRO_LY, str(chi_muc), str(tro_ly), str(SO_NGUON_TRO_LY),
                            str(js / "loi_tim.js"), str(js / "chi_muc_tim.js"), str(js / "tinh_trang.js"),
                            (ngay or date.today()).isoformat()],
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
    """Đo cả hai đường trên cả hai bộ. `kho_tim`, `tro_ly`, `nguong` để kiểm thử thay thế; mặc định đo thật.
    Đo thật (không thay công cụ nào) thì đo thêm bộ sáu (kiem_bo_sau, ba đường, ngày hỏi riêng từng câu) vào
    bc["bo_sau"] và bộ bảy (kiem_bo_bay, cùng cách) vào bc["bo_bay"]: một trong hai không đạt → kiem không đạt. Kiểm thử thay công cụ giả chỉ đo năm bộ có bảng NGUONG."""
    do_that = kho_tim is None and tro_ly is None and nguong is None
    nguong = NGUONG if nguong is None else nguong
    bc: dict[str, Any] = {"thu_muc": THU_MUC_CAU, "khoa_khop": False, "loi": [], "bo": {}, "dat": False}
    try:
        bo = doc_bo(goc)
        bc["khoa_khop"] = True
        if kho_tim is None:
            kho_tim = tim_dieu.nap(goc, kho_vbpl)
        if getattr(kho_tim, "loi_hieu_luc", ""):
            raise LoiDo(f"không tra được hiệu lực, sửa đổi (thiếu thư viện?): {kho_tim.loi_hieu_luc}")
        for ten, b in bo.items():
            do_tl = tro_ly or (lambda cau, _n=b["ngay"]: do_tro_ly_chat(cau, goc, _n))
            kq = {"tim_dieu": cham(b["cau"], do_tim_dieu(b["cau"], b["ngay"], kho_tim), nguong["tim_dieu"][ten]),
                  "tro_ly": cham(b["cau"], do_tl(b["cau"]), nguong["tro_ly"][ten])}
            bc["bo"][ten] = {"tep": b["tep"], "so_cau": len(b["cau"]), "ngay_hoi": b["ngay"].isoformat(),
                             "nguoi_duyet": b["nguoi_duyet"], "ngay_duyet": b["ngay_duyet"], **kq}
            bc["loi"] += [f"bộ {ten}, {d}: {kq[d]['lot']}/{kq[d]['tong']} Điều đích lọt, ngưỡng {kq[d]['nguong']}"
                          for d in DUONG if not kq[d]["dat"]]
        if do_that:
            bc["bo_sau"] = kiem_bo_sau(goc, kho_tim=kho_tim)
            bc["loi"] += bc["bo_sau"]["loi"]
            bc["bo_bay"] = kiem_bo_bay(goc, kho_tim=kho_tim)
            bc["loi"] += bc["bo_bay"]["loi"]
    except LoiDo as exc:
        bc["loi"].append(str(exc))
    bc["dat"] = (bc["khoa_khop"] and not bc["loi"] and len(bc["bo"]) == len(nguong["tim_dieu"])
                 and (not do_that or (bool(bc.get("bo_sau", {}).get("dat"))
                                      and bool(bc.get("bo_bay", {}).get("dat")))))
    return bc


# ------------------------------------------------------------------ bộ sáu (N1 (d), 25/11/2026)
# Bộ sáu: 12 câu viết mù phủ 9 văn bản nạp đợt N1, anh Dũng duyệt 25/11/2026, khóa và lưu Git (9c78fcc) trước lần chạy
# đầu. Khác năm bộ trước: mỗi câu có ngày hỏi riêng (trường «ngay»; thiếu thì lấy ngay_hoi_gia_dinh của bộ) — đo cả ba
# đường (tim_dieu, ngữ cảnh AI tùy chọn, ô «Tìm Điều») tại ĐÚNG ngày của từng câu. Sàn chống tụt là số đo lần đầu sau
# khi khóa (25/11/2026, cùng cách với bộ ba, bốn, năm): tim_dieu 22/22, ô Tìm Điều 22/22, ngữ cảnh AI 20/22 (thiếu Q07
# Điều 2 TT 25/2023, Q12 Điều 19 NĐ 168/2025). Bảng sàn để riêng (NGUONG, NGUONG_O_TIM_DIEU giữ nguyên năm bộ). Hạ sàn
# phải lập ngoại lệ QUY-TAC mục 4; nâng sàn làm được ngay.
BO_SAU = "sau"
# E-P080-03 (27/11/2026): nạp NĐ 35/2022 (28 văn bản) → ngữ cảnh AI 18/22 (thêm thiếu Q09 Điều 1 Luật 144/2025, Điều 55
# Luật 47/2024); anh Dũng chọn hạ sàn ngữ cảnh AI về số đo, hai đường chính giữ 22/22.
# E-N2-05 (06/12/2026, đợt N2): tim_dieu, ô Tìm Điều 22 → 19/22 (thiếu Q04 Điều 2 NĐ 29/2025, Q09 Điều 1 Luật
# 144/2025, Điều 55 Luật 47/2024), ngữ cảnh AI 18 → 17/22; anh Dũng chọn «Hạ sàn, mở đợt sau».
# E-N3-03 (06/12/2026): Luật 61/2020 vào kho → 8 mục đầu của ngữ cảnh AI ở Q01 nay là Điều 3 Luật 03/2022 (Điều đích,
# còn lọt), Điều 31, 32, 35, 33, 34 Luật 61/2020 và Điều 3, 24 Luật 143/2025 (Luật 143 chưa có hiệu lực tại ngày hỏi
# 2023 — nợ xếp hạng), đẩy Điều đích còn lại ra:
# ngữ cảnh AI 17 → 16/22; tim_dieu, ô Tìm Điều giữ 19/22.
NGUONG_BO_SAU: dict[str, tuple[str, float]] = {"tim_dieu": ("so", 19), "tro_ly": ("so", 16), "o_tim_dieu": ("so", 19)}
DUONG_BO_SAU = ("tim_dieu", "tro_ly", "o_tim_dieu")
# Bộ bảy (đợt B8-N2, 08/12/2026; kiểm toán 17–18 ở kiem-toan-ai/ket-qua/): 58 câu viết mù qua lô API (lo/cau-b8-lon),
# rà độc lập, khóa và lưu Git (baa8674) trước lần đo đầu; đã dùng để đo chốt ứng viên C2 (không đạt) nên KHÔNG còn mù —
# chỉ là bộ chống tụt. Đo như bộ sáu (ba đường, ngày hỏi riêng từng câu), kết quả ở bc["bo_bay"]. Sàn là số đo thật lần
# đầu qua node trên 7361e60: tim_dieu 59/73, ngữ cảnh AI 48/73, ô Tìm Điều 59/73. Hạ sàn phải lập ngoại lệ QUY-TAC mục 4.
BO_BAY = "bay"
NGUONG_BO_BAY: dict[str, tuple[str, float]] = {"tim_dieu": ("so", 59), "tro_ly": ("so", 48), "o_tim_dieu": ("so", 59)}
DUONG_BO_BAY = DUONG_BO_SAU
NGUONG_BO_RIENG = {BO_SAU: NGUONG_BO_SAU, BO_BAY: NGUONG_BO_BAY}


def doc_bo_sau(goc: Path = ROOT, ten: str = BO_SAU) -> dict[str, Any]:
    """Đọc bộ sáu (hoặc bộ `ten` có ngày hỏi riêng, như bộ bảy) và khóa; tệp lệch mã băm, thiếu người duyệt hoặc sai
    số câu → LoiDo."""
    tep_khoa = goc / THU_MUC_CAU / TEP_KHOA
    if not tep_khoa.is_file():
        raise LoiDo(f"không có {THU_MUC_CAU}/{TEP_KHOA}")
    khoa = json.loads(tep_khoa.read_text(encoding="utf-8"))
    k = (khoa.get("bo") or {}).get(ten)
    bam = khoa.get("sha256") or {}
    if not k or not k.get("nguoi_duyet") or k.get("tep") not in bam:
        raise LoiDo(f"khóa thiếu bộ {ten}, mã băm của bộ hoặc người duyệt")
    p = goc / THU_MUC_CAU / k["tep"]
    if not p.is_file():
        raise LoiDo(f"thiếu {k['tep']}")
    if sha256_tep(p) != bam[k["tep"]]:
        raise LoiDo(f"bộ câu hỏi kiểm lệch khóa: lệch mã băm {k['tep']}")
    cau = json.loads(p.read_text(encoding="utf-8"))
    if len(cau) != k.get("so_cau"):
        raise LoiDo(f"bộ {ten}: {len(cau)} câu, khóa ghi {k.get('so_cau')}")
    return {"cau": cau, "ngay": date.fromisoformat(k["ngay_hoi_gia_dinh"]), "tep": k["tep"],
            "nguoi_duyet": k["nguoi_duyet"], "ngay_duyet": k.get("ngay_duyet")}


def nhom_theo_ngay(cau: list[dict[str, Any]], ngay_bo: date) -> dict[date, list[dict[str, Any]]]:
    """Ngày hỏi → các câu hỏi tại ngày đó (trường «ngay» của câu, thiếu thì ngày của bộ)."""
    ra: dict[date, list[dict[str, Any]]] = {}
    for q in cau:
        ra.setdefault(date.fromisoformat(q["ngay"]) if q.get("ngay") else ngay_bo, []).append(q)
    return ra


def kiem_bo_bay(goc: Path = ROOT, kho_vbpl: Path | None = None, **kw: Any) -> dict[str, Any]:
    """B8, bộ bảy (chống tụt, ngày hỏi riêng từng câu): như kiem_bo_sau với ten=BO_BAY."""
    return kiem_bo_sau(goc, kho_vbpl, ten=BO_BAY, **kw)


def kiem_bo_sau(goc: Path = ROOT, kho_vbpl: Path | None = None, *, kho_tim: Any = None,
                tro_ly: Callable[[list[dict[str, Any]], date], dict[str, list[str]]] | None = None,
                o_tim: Callable[[list[dict[str, Any]], date], dict[str, dict[str, list[str]]]] | None = None,
                nguong: dict[str, tuple[str, float]] | None = None, ten: str = BO_SAU) -> dict[str, Any]:
    """B8, bộ sáu (hoặc bộ `ten`, như bộ bảy): ba đường đo tại ngày hỏi của từng câu. `kho_tim`, `tro_ly`, `o_tim`,
    `nguong` để kiểm thử thay; sàn mặc định theo NGUONG_BO_RIENG[ten]."""
    nguong = NGUONG_BO_RIENG[ten] if nguong is None else nguong
    bc: dict[str, Any] = {"bo": ten, "khoa_khop": False, "loi": [], "dat": False}
    try:
        b = doc_bo_sau(goc, ten)
        bc["khoa_khop"] = True
        if kho_tim is None:
            kho_tim = tim_dieu.nap(goc, kho_vbpl)
        if getattr(kho_tim, "loi_hieu_luc", ""):
            raise LoiDo(f"không tra được hiệu lực, sửa đổi (thiếu thư viện?): {kho_tim.loi_hieu_luc}")
        tro_ly = tro_ly or (lambda cau, ngay: do_tro_ly_chat(cau, goc, ngay))
        o_tim = o_tim or (lambda cau, ngay: do_o_tim_dieu(cau, ngay, goc))
        co: dict[str, dict[str, list[str]]] = {d: {} for d in DUONG_BO_SAU}
        nhom = nhom_theo_ngay(b["cau"], b["ngay"])
        for ngay, cau in sorted(nhom.items()):
            co["tim_dieu"].update(do_tim_dieu(cau, ngay, kho_tim))
            co["tro_ly"].update(tro_ly(cau, ngay))
            co["o_tim_dieu"].update({m: v["cac_ma"] for m, v in o_tim(cau, ngay).items()})
        bc.update({"tep": b["tep"], "so_cau": len(b["cau"]), "nguoi_duyet": b["nguoi_duyet"],
                   "ngay_duyet": b["ngay_duyet"], "ngay_hoi": sorted(n.isoformat() for n in nhom)})
        for d in DUONG_BO_SAU:
            bc[d] = cham(b["cau"], co[d], nguong[d])
            if not bc[d]["dat"]:
                bc["loi"].append(f"bộ {ten}, {d}: {bc[d]['lot']}/{bc[d]['tong']} Điều đích lọt, "
                                 f"ngưỡng {bc[d]['nguong']}")
    except LoiDo as exc:
        bc["loi"].append(str(exc))
    bc["dat"] = bc["khoa_khop"] and not bc["loi"] and all(d in bc for d in DUONG_BO_SAU)
    return bc


# ------------------------------------------------------------------ ô «Tìm Điều» trên web (K3b N2, E-K3-03)
# Anh Dũng duyệt E-K3-03 ngày 13/11/2026: B8 đo thêm ô «Tìm Điều theo câu hỏi» (docs/js/loi_tim.js, lõi chung với
# tim_dieu.py, không gọi AI) — sàn bằng sàn tim_dieu.py, và đòi kiểm thử ngang hàng (tests/test_loi_tim.py) đạt;
# đường «tro_ly» nay đo ngữ cảnh của AI tùy chọn (tắt sẵn), giữ sàn cũ. Ngưỡng để ở bảng riêng (NGUONG giữ nguyên).
NGUONG_O_TIM_DIEU: dict[str, tuple[str, float]] = {"cu": ("so", 25), "moi": ("ty_le", 0.8), "ba": ("so", 15),
                                                    "bon": ("so", 10), "nam": ("so", 13)}  # E-N2-05, E-N3-03

# Chạy lõi web (loi_tim.js) trên chỉ mục và bảng tình trạng đã dựng; in JSON [{ma, cac_ma, chinh}].
MA_NODE_O_TIM_DIEU = r"""
const fs = require('fs'), vm = require('vm');
const [loi, chiMuc, bang] = process.argv.slice(1);
const win = {};
const ctx = { console, Date, Math, String, Set, Map, Promise, Array, Number, Object, JSON, RegExp, parseInt, Uint8Array,
              window: win };
vm.createContext(ctx);
for (const t of [bang, chiMuc, loi]) vm.runInContext(fs.readFileSync(t, 'utf8'), ctx, { filename: t });
const ra = JSON.parse(fs.readFileSync(0, 'utf8')).map(q => {
  const k = win.LoiTim.tim(win.__CHI_MUC_TIM__, win.__TINH_TRANG__, q.hoi, q.ngay);
  return { ma: q.ma, cac_ma: k.cac_ma, chinh: k.ket_qua.map(r => r.ma) };
});
process.stdout.write(JSON.stringify(ra));
"""


def do_o_tim_dieu(cau: list[dict[str, Any]], ngay: date, goc: Path = ROOT) -> dict[str, dict[str, list[str]]]:
    """Mã câu → {"cac_ma": mọi mã đơn vị ô «Tìm Điều» đưa ra (kể cả mở rộng), "chinh": danh sách chính} (gạch nối)."""
    js = goc / "docs" / "js"
    tep = [js / "loi_tim.js", js / "chi_muc_tim.js", js / "tinh_trang.js"]
    thieu = [str(p) for p in tep if not p.is_file()]
    if thieu:
        raise LoiDo("thiếu tệp của ô Tìm Điều (chưa dựng?): " + ", ".join(thieu))
    vao = json.dumps([{"ma": q["ma"], "hoi": q["hoi"], "ngay": ngay.isoformat()} for q in cau], ensure_ascii=False)
    try:
        r = subprocess.run(["node", "-e", MA_NODE_O_TIM_DIEU, *map(str, tep)], input=vao.encode("utf-8"),
                           capture_output=True, timeout=600, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LoiDo(f"không chạy được node: {exc}") from exc
    if r.returncode != 0:
        raise LoiDo("node lỗi: " + r.stderr.decode("utf-8", "replace")[-500:])
    return {x["ma"]: {"cac_ma": [ma_gach(m) for m in x["cac_ma"]], "chinh": [ma_gach(m) for m in x["chinh"]]}
            for x in json.loads(r.stdout.decode("utf-8"))}


def kiem_o_tim_dieu(goc: Path = ROOT, *, do: Callable[[list[dict[str, Any]], date], dict[str, dict[str, list[str]]]]
                    | None = None, nguong: dict[str, tuple[str, float]] | None = None) -> dict[str, Any]:
    """B8, đường ô «Tìm Điều» (E-K3-03): Điều đích lọt kết quả (kể cả mở rộng, như tim_dieu) trên 5 bộ đã khóa, mỗi
    bộ tại ngày hỏi giả định. Báo kèm số lọt danh sách chính (không tính vào ngưỡng)."""
    nguong = NGUONG_O_TIM_DIEU if nguong is None else nguong
    bc: dict[str, Any] = {"thu_muc": THU_MUC_CAU, "khoa_khop": False, "loi": [], "bo": {}, "dat": False}
    try:
        bo = doc_bo(goc)
        bc["khoa_khop"] = True
        do = do or (lambda cau, ngay: do_o_tim_dieu(cau, ngay, goc))
        for ten, b in bo.items():
            ra = do(b["cau"], b["ngay"])
            k = cham(b["cau"], {m: v["cac_ma"] for m, v in ra.items()}, nguong[ten])
            k["lot_danh_sach_chinh"] = cham(b["cau"], {m: v["chinh"] for m, v in ra.items()}, nguong[ten])["lot"]
            bc["bo"][ten] = {"tep": b["tep"], "so_cau": len(b["cau"]), "ngay_hoi": b["ngay"].isoformat(),
                             "o_tim_dieu": k}
            if not k["dat"]:
                bc["loi"].append(f"bộ {ten}, ô Tìm Điều: {k['lot']}/{k['tong']} Điều đích lọt, ngưỡng {k['nguong']}")
    except LoiDo as exc:
        bc["loi"].append(str(exc))
    bc["dat"] = bc["khoa_khop"] and not bc["loi"] and len(bc["bo"]) == len(nguong)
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
    kho_vbpl = Path(os.environ["THU_VIEN_VBPL"]) if os.environ.get("THU_VIEN_VBPL") else None
    bc = kiem(kho_vbpl=kho_vbpl)
    web = kiem_o_tim_dieu()
    sau = bc.get("bo_sau") or {"dat": False, "loi": ["bộ sáu chưa đo"]}
    bay = bc.get("bo_bay") or {"dat": False, "loi": ["bộ bảy chưa đo"]}
    dat = bc["dat"] and web["dat"] and sau["dat"] and bay["dat"]
    if a.json:
        print(json.dumps({**bc, "o_tim_dieu": web, "bo_sau": sau, "bo_bay": bay, "dat": dat}, ensure_ascii=False,
                         indent=2))
    else:
        print(in_chu(bc))
        print(f"Ô Tìm Điều — {'ĐẠT' if web['dat'] else 'KHÔNG ĐẠT'}")
        for ten, b in web["bo"].items():
            k = b["o_tim_dieu"]
            print(f"  bộ {ten}: {k['lot']}/{k['tong']} Điều đích (danh sách chính {k['lot_danh_sach_chinh']}) · "
                  f"ngưỡng {k['nguong']} · {'đạt' if k['dat'] else 'KHÔNG ĐẠT'}")
        print("\n".join(f"Lỗi: {x}" for x in web["loi"]))
        for nhan, r in (("Bộ sáu", sau), ("Bộ bảy", bay)):
            print(f"{nhan} (ngày hỏi riêng từng câu) — {'ĐẠT' if r['dat'] else 'KHÔNG ĐẠT'}")
            for d in DUONG_BO_SAU:
                if d in r:
                    k = r[d]
                    print(f"  {d:10} {k['lot']}/{k['tong']} Điều đích · ngưỡng {k['nguong']} · "
                          f"{'đạt' if k['dat'] else 'KHÔNG ĐẠT'}" + "".join(f"\n            thiếu {m}: {', '.join(x)}"
                                                                        for m, x in sorted(k["thieu"].items())))
            print("\n".join(f"Lỗi: {x}" for x in r["loi"]))
    return 0 if dat else 1


if __name__ == "__main__":
    sys.exit(main())
