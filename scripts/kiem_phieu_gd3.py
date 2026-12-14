"""scripts/kiem_phieu_gd3.py — nhánh kiểm phiếu GĐ3 (Mẫu 1–7) của kiem_phieu.py (G3A, 14/12/2026; bản nháp, khóa khi mở
GĐ3). Kế hoạch `ke-hoach-G3A.md` bản 3 mục 3 (K3 P8, K4, K5) và mục 8 (kiểm toán 19c điều kiện 4, 5).

Phiếu GĐ3 = phiếu có khóa `mau` hoặc `dau_vet`, hoặc mã khớp đủ `PT-<yyyymmdd>-<số>`. Phiếu kiểu cũ (vd `PT-TEST-01`)
KHÔNG đi nhánh này — hành vi cũ của kiem_phieu.py giữ nguyên. Thang giá trị: `luoc_do_gd3.py`.

Mã kiểm (cùng kênh lỗi/cảnh báo với kiem_phieu.py):
  P1  cấu trúc GĐ3: mã phiếu, mẫu 1–7, phần đầu chung + phần đầu riêng, cột bảng, thang đóng, mã dòng, phụ thuộc Mẫu 4.
  P2–P4  căn cứ: mã nút (`::`) qua P2–P4 cũ; mã điều kiện bản đồ (`BD-…-DKN…`) phải có thật, đang hiệu lực tại ngày
      hỏi, nút luật bên trong qua P2–P4; mã hồ sơ (`HS-…`) phải có thật; dạng khác → lỗi. Mẫu 4 «Bắt buộc pháp lý»
      phải có mã nút.
  P5  tách bạch trên bảng và Mẫu 1: giá trị khẳng định (Mẫu 2 «Đã đáp ứng», Mẫu 4 «Đã hoàn thành») chỉ dựa dữ kiện
      «Đã xác nhận»; dữ kiện của phiếu khớp trạng thái, tin cậy của hồ sơ.
  P6  bảng: dòng có giá trị chưa chốt phải có trong du_lieu_con_thieu; Mẫu 5 «Chưa đánh giá» + ảnh hưởng Cao/Nghiêm
      trọng không hạ ưu tiên (Sổ tay 7.8); Mẫu 7 thông tin còn thiếu.
  P8  dấu vết: thiếu, lệch ngày hỏi → lỗi; cây Git bẩn → cảnh báo; căn cứ, hồ sơ, bản đồ, Sổ tay đổi → cảnh báo «cần
      xem lại (QT-08)».
  Q1  nguyên tắc 1: người quyết định, người kiểm chứng không là tên máy; đã quyết định thì phải có người quyết định.
  Q7  nguyên tắc 7 (Sổ tay 7.6): ảnh hưởng Cao/Nghiêm trọng, Nhóm 1, Nhóm 2 → cấp 3; cấp 3 có ô kiểm chứng độc lập
      (người khác người lập); chưa kiểm chứng độc lập thì không THỰC HIỆN, không «không xin ý kiến».
  Q8  nguyên tắc 8 (Sổ tay 7.7): máy tự suy cờ Nhóm 1 (b ảnh hưởng Nghiêm trọng, c tranh luận + ảnh hưởng ≥ Cao, Mẫu 7)
      và Nhóm 2 (ảnh hưởng Cao ngoài Nhóm 1); Nhóm 1 chưa có ý kiến cấp trên → CHUYỂN CẤP; Nhóm 2 → CHUYỂN CẤP hoặc
      «không xin ý kiến» đủ năm nội dung.
  Q9  nguyên tắc 9 (Sổ tay 5.9): hành động chính thận trọng nhất; kèm theo có người, hạn; không THỰC HIỆN khi còn khoảng
      trống, chưa đủ cơ sở, tình trạng khả thi khác «Có thể thực hiện».
  Q11 nguyên tắc 11: phiếu sửa lỗi phải có nguyên nhân, biện pháp, ca kiểm thử hoặc quy tắc mới.
  Q12 nguyên tắc 12 (C5): kết luận Mẫu 1 dẫn dữ kiện/suy luận có thật; «Đủ cơ sở» không dựa dữ kiện chưa xác nhận, giả
      định, bản đồ nháp; phạm vi kết luận ⊆ phạm vi dữ kiện dẫn.
"""

from __future__ import annotations

from datetime import date
import re
from pathlib import Path
import sys
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ids
import luoc_do_gd3 as ld

RE_PHIEU_GD3 = re.compile(r"^PT-[0-9]", re.IGNORECASE)   # mọi mã «PT-<chữ số>…» (kể cả gõ sai) đi nhánh GĐ3
RE_DONG = re.compile(r"^R[0-9]{3,}$")
TAI_LIEU_KHONG_KHANG_DINH = ("Bị hủy", "Bị thay thế", "Hết hiệu lực")
PHAM_VI_TOAN_DU_AN = "toan-du-an"
THU_TU_HANH_DONG = {h: i for i, h in enumerate(ld.HANH_DONG)}   # 0 = thận trọng nhất


def la_phieu_gd3(phieu: Any) -> bool:
    """Phiếu GĐ3: có `mau` hoặc `dau_vet`, hoặc mã bắt đầu «PT-<chữ số>» (không phân biệt hoa thường) — mã gõ sai
    vẫn vào nhánh GĐ3 và bị P1 chặn, không né được luật GĐ3. Phiếu cũ (vd `PT-TEST-01`) giữ hành vi cũ."""
    return isinstance(phieu, dict) and ("mau" in phieu or "dau_vet" in phieu
                                        or bool(RE_PHIEU_GD3.match(str(phieu.get("ma") or ""))))


def _ds(v: Any) -> list:
    return v if isinstance(v, list) else []


def _trong(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, (list, dict)) and not v)


def _ngay(v: Any) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "").strip())
    except ValueError:
        return None


def la_ten_may(s: Any) -> bool:
    import kiem_ho_so
    return kiem_ho_so.la_ten_may(s)


def _chuan_nguoi(s: Any) -> str:
    import kiem_ho_so
    return re.sub(r"[^0-9a-z ]", "", kiem_ho_so._bo_dau(" ".join(str(s or "").lower().split()))).strip()


def _chi_so_anh_huong(m: Any) -> int:
    return ld.MUC_ANH_HUONG.index(m) if m in ld.MUC_ANH_HUONG else -1


def _bi_thay(ds: list) -> set[str]:
    return {m["thay_the"] for m in ds if isinstance(m, dict) and isinstance(m.get("thay_the"), str)}


def chi_muc_ho_so(ho_so: dict[str, dict] | None) -> tuple[dict[str, tuple[str, dict, dict]], set[str]]:
    """(mã mục hồ sơ → (loại, mục, hồ sơ), tập mã đã bị bản ghi khác thay)."""
    ra: dict[str, tuple[str, dict, dict]] = {}
    thay: set[str] = set()
    for hs in (ho_so or {}).values():
        if not isinstance(hs, dict):
            continue
        for nhom, loai in (("tai_lieu", "tai_lieu"), ("du_kien", "du_kien"), ("trang_thai", "trang_thai")):
            thay |= _bi_thay(_ds(hs.get(nhom)))
            for m in _ds(hs.get(nhom)):
                if isinstance(m, dict) and isinstance(m.get("ma"), str):
                    ra[m["ma"]] = (loai, m, hs)
    return ra, thay


def chi_muc_ban_do(ban_do: dict[str, dict] | None) -> tuple[dict[str, tuple[dict, dict]], set[str]]:
    """(mã điều kiện → (điều kiện, bản đồ), tập mã điều kiện đã bị thay)."""
    ra: dict[str, tuple[dict, dict]] = {}
    thay: set[str] = set()
    for bd in (ban_do or {}).values():
        if not isinstance(bd, dict):
            continue
        thay |= _bi_thay(_ds(bd.get("dieu_kien")))
        for m in _ds(bd.get("dieu_kien")):
            if isinstance(m, dict) and isinstance(m.get("ma"), str):
                ra[m["ma"]] = (m, bd)
    return ra, thay


def _co_ma(chu: str, ma: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(ma)}(?![A-Za-z0-9])", chu) is not None


def kiem(phieu: dict[str, Any], L: Callable, C: Callable, kiem_can_cu: Callable[[str, str], None],
         ngay_hoi: date | None, ho_so: dict[str, dict] | None = None, ban_do: dict[str, dict] | None = None,
         hien_trang: dict[str, Any] | None = None) -> None:
    """Kiểm phần GĐ3 của một phiếu; ghi lỗi/cảnh báo qua L, C của kiem_phieu.kiem. `ho_so`, `ban_do`: mã gốc → dữ
    liệu đã đọc; `hien_trang`: dấu vết lập lại lúc kiểm (dau_vet.lap) — None thì chỉ kiểm dạng dấu vết."""
    # ---------------------------------------------------------------- P1 cấu trúc
    try:
        ids.kiem_ma_gd3(str(phieu.get("ma") or ""), "phieu")
    except ValueError as exc:
        L("P1", "ma", f"phiếu GĐ3: {exc}")
    mau = phieu.get("mau")
    if isinstance(mau, bool) or mau not in ld.TRUONG_MAU:
        L("P1", "mau", f"mẫu phải là 1–7 (Sổ tay 8.4): {mau!r}")
        return
    for k in ld.DAU_CHUNG + ld.TRUONG_MAU[mau]["dau"]:
        if k not in phieu:
            L("P1", k, "thiếu trường bắt buộc (phiếu GĐ3)")
    if not isinstance(phieu.get("du_lieu_con_thieu", []), list):
        L("P1", "du_lieu_con_thieu", "phải là danh sách")
    loai_phieu = phieu.get("loai", "phan_tich")
    if loai_phieu not in ld.LOAI_PHIEU:
        L("P1", "loai", f"loại phiếu ngoài {ld.LOAI_PHIEU}")
    con_thieu = " | ".join(str(x) for x in _ds(phieu.get("du_lieu_con_thieu")))
    for k in ("quy_dinh_lien_quan", "dieu_kien", "can_cu_han", "thong_tin_con_thieu", "viec_lam_ngay"):
        if k in phieu and k in ld.TRUONG_MAU[mau]["dau"] and not isinstance(phieu[k], list):
            L("P1", k, "phải là danh sách")
    for k in ld.COT_KHONG_TRONG.get(mau, ()):
        if k in ld.TRUONG_MAU[mau]["dau"] and _trong(phieu.get(k)):
            L("P1", k, "trường nội dung cốt lõi không được để trống")

    idx_hs, hs_bi_thay = chi_muc_ho_so(ho_so)
    idx_bd, bd_bi_thay = chi_muc_ban_do(ban_do)
    ma_hs = phieu.get("ho_so")
    if not _trong(ma_hs):
        if not ids.la_ma_gd3(str(ma_hs), "ho_so"):
            L("P1", "ho_so", f"mã hồ sơ sai dạng: {ma_hs!r}")
        elif ma_hs not in (ho_so or {}):
            L("P2", "ho_so", f"không đọc được hồ sơ {ma_hs} để đối chiếu")

    # ---------------------------------------------------------------- căn cứ ba dạng
    def kiem_tham_chieu(x: Any, vt: str, khang_dinh: bool) -> None:
        if isinstance(x, str) and "::" in x:
            kiem_can_cu(x, vt)
            return
        if isinstance(x, str) and ids.la_ma_gd3(x, "dieu_kien"):
            if x not in idx_bd:
                L("P2", vt, f"điều kiện không có trong bản đồ đã nạp: {x}")
                return
            dk, bd = idx_bd[x]
            if x in bd_bi_thay:
                L("P3", vt, f"{x} đã bị điều kiện khác thay — dẫn mã mới")
            if dk.get("trang_thai_dieu_kien") != "hieu_luc":
                L("P3", vt, f"{x} đã ngừng áp dụng")
            tu, den = _ngay(dk.get("ap_dung_tu")), _ngay(dk.get("ap_dung_den"))
            if ngay_hoi and ((tu and ngay_hoi < tu) or (den and ngay_hoi >= den)):
                L("P3", vt, f"{x} không áp dụng tại {ngay_hoi.isoformat()} (khoảng {tu}–{den})")
            if khang_dinh and bd.get("trang_thai_duyet") != "da_duyet":
                L("Q12", vt, f"{x} thuộc bản đồ chưa duyệt — không làm căn cứ kết luận khẳng định")
            for nut in _ds(dk.get("can_cu")) + _ds(dk.get("tham_chieu")):
                if isinstance(nut, str) and "::" in nut:
                    kiem_can_cu(nut, f"{vt}<{x}>")
            return
        if isinstance(x, str) and any(ids.la_ma_gd3(x, l) for l in ("tai_lieu", "du_kien", "trang_thai")):
            if x not in idx_hs:
                L("P2", vt, f"mục hồ sơ không có: {x}")
                return
            loai, m, _hs = idx_hs[x]
            if x in hs_bi_thay:
                L("P5", vt, f"{x} đã bị bản ghi khác thay — dẫn mã mới (mã bất biến)")
            if loai == "tai_lieu" and m.get("bac_nguon") in (6, 7):
                L("P4", vt, f"{x} nguồn bậc {m['bac_nguon']} không làm căn cứ (Sổ tay 3.3)")
            if khang_dinh and loai == "tai_lieu" and (
                    m.get("tinh_trang_tai_lieu") != "Có trong hồ sơ" or m.get("hinh_thuc_ban") == "Bản nháp"
                    or m.get("tinh_trang_hieu_luc_tai_lieu") in TAI_LIEU_KHONG_KHANG_DINH):
                L("P5", vt, f"{x} (chưa tìm thấy, bản nháp hoặc không còn hiệu lực) không làm căn cứ khẳng định")
            if khang_dinh and loai == "du_kien" and m.get("trang_thai_xac_nhan") != "Đã xác nhận":
                L("P5", vt, f"{x} «{m.get('trang_thai_xac_nhan')}» không làm căn cứ khẳng định (Sổ tay 3.6)")
            if khang_dinh and loai == "trang_thai" and m.get("gia_tri") not in ld.GIA_TRI_TRANG_THAI_KHANG_DINH:
                L("P5", vt, f"{x} trạng thái «{m.get('gia_tri')}» không làm căn cứ khẳng định")
            return
        L("P2", vt, f"căn cứ phải là mã nút, mã điều kiện bản đồ hoặc mã hồ sơ: {x!r}")

    # ---------------------------------------------------------------- Mẫu 1
    du_kien_phieu = {m.get("ma"): m for m in _ds(phieu.get("du_kien")) if isinstance(m, dict)}
    suy_luan_phieu = {m.get("ma") for m in _ds(phieu.get("suy_luan")) if isinstance(m, dict)}
    ket_luan = [m for m in _ds(phieu.get("ket_luan")) if isinstance(m, dict)]
    hs_phieu = (ho_so or {}).get(str(ma_hs)) if not _trong(ma_hs) else None
    pham_vi_hs = {str(x) for x in _ds((hs_phieu or {}).get("pham_vi"))}
    if mau == 1:
        for x in _ds(phieu.get("quy_dinh_lien_quan")):
            if isinstance(x, str) and "::" in x:
                kiem_can_cu(x, "quy_dinh_lien_quan")
            else:
                L("P2", "quy_dinh_lien_quan", f"quy định liên quan phải là mã nút văn bản: {x!r}")
        for ma, m in du_kien_phieu.items():
            vt = f"du_kien[{ma}]"
            ng = m.get("nguon")
            if _trong(ma_hs) and m.get("trang_thai_xac_nhan") == "Đã xác nhận" and not (
                    isinstance(ng, str) and "::" in ng):
                L("P5", vt, "phiếu không gắn hồ sơ: dữ kiện «Đã xác nhận» phải dẫn mã nút văn bản (Sổ tay 3.6 — có "
                  "tài liệu nguồn rõ); nguồn khác chỉ «Chưa xác nhận»")
            if not _trong(ma_hs):
                if not (isinstance(ng, str) and ids.la_ma_gd3(ng, "du_kien")):
                    L("P1", vt, "phiếu gắn hồ sơ: nguon phải là mã dữ kiện của hồ sơ (HS-…-DK…)")
                elif ng not in idx_hs:
                    L("P2", vt, f"dữ kiện hồ sơ không có: {ng}")
                elif ng in hs_bi_thay:
                    L("P5", vt, f"{ng} đã bị bản ghi khác thay — dẫn mã mới")
                else:
                    goc = idx_hs[ng][1]
                    for k in ("trang_thai_xac_nhan", "muc_tin_cay"):
                        if m.get(k) != goc.get(k):
                            L("P5", vt, f"{k} «{m.get(k)}» khác hồ sơ «{goc.get(k)}» ({ng})")
        dk_khang_dinh = any(m.get("muc_co_so") == "Đủ cơ sở" for m in ket_luan)
        for x in _ds(phieu.get("dieu_kien")):
            if isinstance(x, str) and ids.la_ma_gd3(x, "dieu_kien"):
                kiem_tham_chieu(x, "dieu_kien", dk_khang_dinh)
            else:
                L("P2", "dieu_kien", f"điều kiện phải là mã điều kiện bản đồ (BD-…-DKN…): {x!r}")
        for m in ket_luan:
            vt = f"ket_luan[{m.get('ma')}]"
            tdk, tsl = _ds(m.get("tu_du_kien")), _ds(m.get("tu_suy_luan"))
            if not tdk and not tsl:
                L("Q12", vt, "kết luận phải dẫn dữ kiện hoặc suy luận hình thành nó (tu_du_kien, tu_suy_luan — C5)")
            for d in tdk:
                if not isinstance(d, str) or d not in du_kien_phieu:
                    L("Q12", vt, f"dẫn dữ kiện không có trong phiếu: {d!r}")
            for s in tsl:
                if not isinstance(s, str) or s not in suy_luan_phieu:
                    L("Q12", vt, f"dẫn suy luận không có trong phiếu: {s!r}")
            if m.get("muc_co_so") == "Đủ cơ sở":
                yeu = [d for d in tdk if d in du_kien_phieu
                       and du_kien_phieu[d].get("trang_thai_xac_nhan") != "Đã xác nhận"]
                if yeu:
                    L("Q12", vt, f"«Đủ cơ sở» không dựa dữ kiện chưa xác nhận: {yeu} (Sổ tay 7.8)")
                if _ds(m.get("tu_gia_dinh")):
                    L("Q12", vt, "«Đủ cơ sở» không dựa giả định (Sổ tay 1.5, 7.8)")
            if not _trong(ma_hs):
                pv = m.get("pham_vi")
                if not isinstance(pv, list) or not pv:
                    L("Q12", vt, "phiếu gắn hồ sơ: kết luận phải ghi pham_vi (danh sách mã phạm vi của hồ sơ)")
                else:
                    # phạm vi kết luận ⊆ GIAO phạm vi các dữ kiện dẫn («toan-du-an» = mọi phạm vi của hồ sơ)
                    phu: set[str] | None = None
                    pv_dk = []
                    for d in tdk:
                        ng = (du_kien_phieu.get(d) or {}).get("nguon") if isinstance(d, str) else None
                        if isinstance(ng, str) and ng in idx_hs:
                            pvd = str(idx_hs[ng][1].get("pham_vi"))
                            pv_dk.append(pvd)
                            moi = set(pham_vi_hs) if pvd == PHAM_VI_TOAN_DU_AN else {pvd}
                            phu = moi if phu is None else phu & moi
                    pham_vi_duoc = phu if phu is not None else pham_vi_hs   # chỉ dẫn suy luận: trong phạm vi hồ sơ
                    ngoai = [x for x in pv if str(x) not in pham_vi_duoc]
                    if ngoai:
                        L("Q12", vt, f"phạm vi kết luận {ngoai} vượt phạm vi chung của dữ kiện dẫn {sorted(set(pv_dk))}")

    # ---------------------------------------------------------------- Mẫu 2–6 (bảng)
    dong = [m for m in _ds(phieu.get("dong")) if isinstance(m, dict)]
    cot = ld.TRUONG_MAU[mau]["dong"]
    ma_dong: dict[str, dict] = {}
    if cot:
        if not isinstance(phieu.get("dong"), list) or not phieu.get("dong"):
            L("P1", "dong", f"Mẫu {mau} phải có bảng dong[] ít nhất một dòng")
        for i, m in enumerate(_ds(phieu.get("dong"))):
            if not isinstance(m, dict):
                L("P1", f"dong[{i}]", "mỗi dòng phải là một bảng khóa – giá trị")
                continue
            vt = f"dong[{m.get('ma') or i}]"
            for k in cot:
                if k not in m:
                    L("P1", vt, f"thiếu cột {k}")
            if not RE_DONG.fullmatch(str(m.get("ma") or "")):
                L("P1", vt, "mã dòng phải dạng R001")
            elif m["ma"] in ma_dong:
                L("P1", vt, "mã dòng trùng")
            ma_dong[str(m.get("ma"))] = m
            for k, thang in ld.THANG_COT_MAU.get(mau, {}).items():
                if k in m and m[k] not in thang:
                    L("P1", vt, f"{k} ngoài thang: {m[k]!r}")
            for k in ("can_cu", "tu_ho_so", "phu_thuoc"):
                if k in cot and k in m and not isinstance(m[k], list):
                    L("P1", vt, f"cột {k} phải là danh sách")
            for k in ld.COT_KHONG_TRONG.get(mau, ()):
                if k in cot and k in m and _trong(m.get(k)):
                    L("P1", vt, f"cột {k} không được để trống")
            for k, chua in ld.GIA_TRI_CHUA_CHOT.get(mau, {}).items():
                if m.get(k) in chua and not _co_ma(con_thieu, str(m.get("ma"))):
                    L("P6", vt, f"{k} «{m[k]}» thì du_lieu_con_thieu phải nêu dòng {m.get('ma')} (Sổ tay 1.7)")
    for m in dong:
        vt = f"dong[{m.get('ma')}]"
        khang_dinh = (mau == 2 and m.get("ket_qua_doi_chieu") == "Đã đáp ứng") or \
            (mau == 4 and m.get("trang_thai_thuc_hien") in ld.TRANG_THAI_THUC_HIEN_KHANG_DINH)
        if "can_cu" in cot:
            if not isinstance(m.get("can_cu"), list):
                L("P1", vt, "can_cu phải là danh sách")
            for x in _ds(m.get("can_cu")):
                kiem_tham_chieu(x, vt, khang_dinh)
        if mau == 2 and isinstance(m.get("dieu_kien"), str) and m["dieu_kien"].upper().startswith("BD-"):
            kiem_tham_chieu(m["dieu_kien"], vt, khang_dinh)
        if "tu_ho_so" in cot:
            if khang_dinh and not any(isinstance(x, str) and (ids.la_ma_gd3(x, "du_kien") or ids.la_ma_gd3(
                    x, "trang_thai")) for x in _ds(m.get("tu_ho_so"))):
                L("P5", vt, "giá trị khẳng định phải dẫn dữ kiện/trạng thái hồ sơ đã xác nhận (tu_ho_so) — tài liệu "
                  "đơn thuần chưa đủ (Sổ tay 6.3)")
            for x in _ds(m.get("tu_ho_so")):
                kiem_tham_chieu(x, vt, khang_dinh)
        if mau == 4:
            if m.get("loai_can_cu") == "Bắt buộc pháp lý":
                hop_le = [x for x in _ds(m.get("can_cu")) if isinstance(x, str) and (
                    "::" in x or (x in idx_bd and idx_bd[x][0].get("loai") == "Bắt buộc pháp lý"))]
                if not hop_le:
                    L("P2", vt, "«Bắt buộc pháp lý» phải dẫn mã nút văn bản hoặc điều kiện bản đồ cùng loại")
                for x in _ds(m.get("can_cu")):
                    if isinstance(x, str) and x in idx_bd and idx_bd[x][0].get("loai") != "Bắt buộc pháp lý":
                        L("P2", vt, f"{x} là «{idx_bd[x][0].get('loai')}», không làm căn cứ «Bắt buộc pháp lý»")
            for p in _ds(m.get("phu_thuoc")):
                if not isinstance(p, str) or p not in ma_dong or p == m.get("ma"):
                    L("P1", vt, f"phụ thuộc trỏ dòng không có hoặc tự trỏ: {p!r}")
                elif m.get("trang_thai_thuc_hien") in ld.TRANG_THAI_THUC_HIEN_KHANG_DINH and \
                        ma_dong[p].get("trang_thai_thuc_hien") not in ld.TRANG_THAI_THUC_HIEN_XONG:
                    L("P1", vt, f"«Hoàn thành» trong khi bước tiên quyết {p} chưa xong (trình tự, Sổ tay 5.8)")
        if mau == 3 and isinstance(m.get("tai_lieu"), str) and m["tai_lieu"].upper().startswith("HS-") \
                and m["tai_lieu"] not in idx_hs:
            L("P2", vt, f"tài liệu hồ sơ không có: {m['tai_lieu']}")
        if mau == 5 and m.get("kha_nang") == "Chưa đánh giá" and m.get("muc_anh_huong") in ld.ANH_HUONG_CAP_3 \
                and m.get("uu_tien") not in ld.UU_TIEN_TOI_THIEU_KHI_CHUA_DANH_GIA:
            L("P6", vt, "«Chưa đánh giá» không được dùng để hạ ưu tiên rủi ro ảnh hưởng Cao/Nghiêm trọng (Sổ tay 7.8)")
    if mau == 4:   # vòng phụ thuộc
        ke = {k: [p for p in _ds(v.get("phu_thuoc")) if isinstance(p, str) and p in ma_dong] for k, v in ma_dong.items()}
        trang: dict[str, int] = {}

        def vong(u: str) -> bool:
            trang[u] = 1
            for v in ke.get(u, []):
                if trang.get(v) == 1 or (not trang.get(v) and vong(v)):
                    return True
            trang[u] = 2
            return False

        if any(not trang.get(u) and vong(u) for u in ke):
            L("P1", "dong", "phụ thuộc giữa các dòng tạo vòng")

    # ---------------------------------------------------------------- Mẫu 7
    if mau == 7:
        if phieu.get("muc_anh_huong") not in ld.MUC_ANH_HUONG:
            L("P1", "muc_anh_huong", "mức ảnh hưởng ngoài thang (Sổ tay 6.7)")
        for x in _ds(phieu.get("can_cu_han")):
            kiem_tham_chieu(x, "can_cu_han", False)
        if not _trong(phieu.get("han_phai_phan_hoi")) and not _ds(phieu.get("can_cu_han")):
            L("P2", "can_cu_han", "đã ghi hạn phải phản hồi thì phải kèm căn cứ của hạn (Sổ tay 8.4)")
        if _ds(phieu.get("thong_tin_con_thieu")) and not _ds(phieu.get("du_lieu_con_thieu")):
            L("P6", "du_lieu_con_thieu", "thông tin còn thiếu của Mẫu 7 phải đưa vào du_lieu_con_thieu")

    # ---------------------------------------------------------------- bảng kiểm quyết định (Q1, Q7, Q8, Q9)
    qd = phieu.get("quyet_dinh")
    if not isinstance(qd, dict):
        L("P1", "quyet_dinh", "phải có khối quyết định (Sổ tay 5.9, Bảng kiểm quyết định cuối)")
        qd = {}
    else:
        for k in ld.TRUONG_QUYET_DINH:
            if k not in qd:
                L("P1", f"quyet_dinh.{k}", "thiếu trường")
    chinh = qd.get("hanh_dong_chinh")
    if chinh not in ld.HANH_DONG:
        L("Q9", "quyet_dinh.hanh_dong_chinh", f"ngoài {ld.HANH_DONG}")
    kha_thi = qd.get("tinh_trang_kha_thi")
    if kha_thi not in ld.TINH_TRANG_KHA_THI:
        L("Q9", "quyet_dinh.tinh_trang_kha_thi", f"ngoài {ld.TINH_TRANG_KHA_THI}")
    if not isinstance(qd.get("hanh_dong_kem_theo", []), list):
        L("Q9", "quyet_dinh.hanh_dong_kem_theo", "phải là danh sách")
    for i, h in enumerate(_ds(qd.get("hanh_dong_kem_theo"))):
        vt = f"quyet_dinh.hanh_dong_kem_theo[{i}]"
        if not isinstance(h, dict) or h.get("hanh_dong") not in ld.HANH_DONG or _trong(h.get("nguoi")) \
                or _trong(h.get("han")):
            L("Q9", vt, "hành động kèm theo phải có hanh_dong (4 giá trị), nguoi, han (Sổ tay 5.9)")
        elif chinh in THU_TU_HANH_DONG and THU_TU_HANH_DONG[h["hanh_dong"]] < THU_TU_HANH_DONG[chinh]:
            L("Q9", vt, f"«{h['hanh_dong']}» thận trọng hơn hành động chính «{chinh}» — phải là hành động chính")

    # mức ảnh hưởng: không được thấp hơn mức cao nhất ghi trong phiếu
    cac_ah = [qd.get("muc_anh_huong"), phieu.get("muc_anh_huong")] + [m.get("muc_anh_huong") for m in dong]
    ah_max = max((_chi_so_anh_huong(x) for x in cac_ah), default=-1)
    if qd.get("muc_anh_huong") not in ld.MUC_ANH_HUONG:
        L("Q8", "quyet_dinh.muc_anh_huong", "mức ảnh hưởng ngoài thang (Sổ tay 6.7)")
    elif _chi_so_anh_huong(qd["muc_anh_huong"]) < ah_max:
        L("Q8", "quyet_dinh.muc_anh_huong", f"thấp hơn mức cao nhất trong phiếu ({ld.MUC_ANH_HUONG[ah_max]})")
    ah = ld.MUC_ANH_HUONG[ah_max] if ah_max >= 0 else None
    tranh_luan = any(m.get("muc_co_so") == "Có tranh luận" for m in ket_luan)

    # Nhóm 1: máy tự suy cờ b, c, tình huống gấp; a, d người gắn
    n1 = qd.get("nhom_1") if isinstance(qd.get("nhom_1"), dict) else {}
    if "nhom_1" in qd and not isinstance(qd.get("nhom_1"), dict):
        L("P1", "quyet_dinh.nhom_1", f"phải là bảng các cờ {ld.CO_NHOM_1}")
    suy = {"b_anh_huong_nghiem_trong": ah == "Nghiêm trọng",
           "c_tranh_luan_anh_huong_cao": tranh_luan and ah in ld.ANH_HUONG_CAP_3,
           "tinh_huong_gap": mau == 7}
    for co, phai in suy.items():
        if phai and n1.get(co) is not True:
            L("Q8", f"quyet_dinh.nhom_1.{co}", "máy suy ra cờ Nhóm 1 này (Sổ tay 7.7) — phải gắn true")
    co_n1 = any(n1.get(c) is True for c in ld.CO_NHOM_1)
    ykct = qd.get("y_kien_cap_tren")
    da_co_y_kien = isinstance(ykct, dict) and all(not _trong(ykct.get(k)) for k in ("nguoi", "ngay", "noi_dung"))
    if ykct is not None:
        nyk = _ngay((ykct or {}).get("ngay")) if isinstance(ykct, dict) else None
        ly_do = []
        if not da_co_y_kien:
            ly_do.append("thiếu người, ngày hoặc nội dung")
        elif la_ten_may(ykct.get("nguoi")):
            ly_do.append("người cho ý kiến là máy")
        elif _chuan_nguoi(ykct.get("nguoi")) == _chuan_nguoi(phieu.get("nguoi_lap")):
            ly_do.append("người cho ý kiến trùng người lập (tự duyệt)")
        if da_co_y_kien and (nyk is None or (ngay_hoi and nyk > ngay_hoi)):
            ly_do.append("ngày không hợp lệ hoặc sau ngày hỏi")
        if ly_do:
            L("Q8", "quyet_dinh.y_kien_cap_tren", "ý kiến cấp trên không dùng được: " + "; ".join(ly_do))
            da_co_y_kien = False
    if co_n1 and not da_co_y_kien and chinh != "CHUYỂN CẤP":
        L("Q8", "quyet_dinh.hanh_dong_chinh", "có cờ Nhóm 1 mà chưa có ý kiến cấp trên → phải CHUYỂN CẤP (Sổ tay 7.7)")
    n2 = qd.get("nhom_2") is True
    if not co_n1 and ah == "Cao" and not n2:
        L("Q8", "quyet_dinh.nhom_2", "ảnh hưởng Cao ngoài Nhóm 1 thuộc Nhóm 2 — phải gắn true (Sổ tay 7.7)")
    kxyk = qd.get("khong_xin_y_kien")
    if kxyk is not None:
        if co_n1:
            L("Q8", "quyet_dinh.khong_xin_y_kien", "Nhóm 1 không được «không xin ý kiến» (Sổ tay 7.7)")
        thieu = [k for k in ld.TRUONG_KHONG_XIN_Y_KIEN if not isinstance(kxyk, dict) or _trong(kxyk.get(k))]
        if thieu:
            L("Q8", "quyet_dinh.khong_xin_y_kien", f"thiếu {thieu} — coi như chưa đủ điều kiện, áp dụng CHUYỂN CẤP")
        if isinstance(kxyk, dict) and not _trong(kxyk.get("ngay")) and _ngay(kxyk.get("ngay")) is None:
            L("Q8", "quyet_dinh.khong_xin_y_kien.ngay", "ngày không hợp lệ (YYYY-MM-DD)")
        if isinstance(kxyk, dict) and la_ten_may(kxyk.get("nguoi_quyet_dinh")):
            L("Q1", "quyet_dinh.khong_xin_y_kien.nguoi_quyet_dinh", "không được là máy (Sổ tay 7.7)")
    if n2 and not co_n1 and not da_co_y_kien and chinh != "CHUYỂN CẤP" and kxyk is None:
        L("Q8", "quyet_dinh", "Nhóm 2: phải CHUYỂN CẤP hoặc ghi «không xin ý kiến» đủ năm nội dung (Sổ tay 7.7)")

    # Q7 cấp kiểm chứng
    cap = qd.get("cap_kiem_chung")
    if isinstance(cap, bool) or cap not in ld.CAP_KIEM_CHUNG:
        L("Q7", "quyet_dinh.cap_kiem_chung", "cấp kiểm chứng phải là 1, 2 hoặc 3 (Sổ tay 7.6)")
    can_cap_3 = ah in ld.ANH_HUONG_CAP_3 or co_n1 or n2
    if can_cap_3 and cap != 3:
        L("Q7", "quyet_dinh.cap_kiem_chung", "ảnh hưởng Cao/Nghiêm trọng, Nhóm 1, Nhóm 2 phải kiểm chứng cấp 3")
    kcdl = qd.get("kiem_chung_doc_lap")
    if not _trong(kcdl):
        if la_ten_may(kcdl):
            L("Q7", "quyet_dinh.kiem_chung_doc_lap", "người kiểm chứng độc lập không được là máy (Sổ tay 7.3)")
        elif _chuan_nguoi(kcdl) == _chuan_nguoi(phieu.get("nguoi_lap")):
            L("Q7", "quyet_dinh.kiem_chung_doc_lap", "người kiểm chứng độc lập phải khác người lập (Sổ tay 7.3)")
    elif cap == 3 and (chinh == "THỰC HIỆN" or kxyk is not None):
        L("Q7", "quyet_dinh.kiem_chung_doc_lap", "cấp 3 chưa kiểm chứng độc lập: không THỰC HIỆN, không «không xin "
          "ý kiến» (Sổ tay 7.6, 7.7)")

    # Q9 không THỰC HIỆN khi còn khoảng trống
    if kha_thi == "Cần chuyển cấp" and chinh != "CHUYỂN CẤP":
        L("Q9", "quyet_dinh.hanh_dong_chinh", "tình trạng «Cần chuyển cấp» thì hành động chính là CHUYỂN CẤP")
    if chinh == "THỰC HIỆN":
        ly_do = []
        if _ds(phieu.get("du_lieu_con_thieu")):
            ly_do.append("còn dữ liệu thiếu")
        if any(m.get("muc_co_so") != "Đủ cơ sở" for m in ket_luan):
            ly_do.append("có kết luận chưa «Đủ cơ sở»")
        if any(m.get("trang_thai_xac_nhan") in ("Thiếu dữ liệu", "Có mâu thuẫn", "Cần kiểm tra nguồn")
               for m in du_kien_phieu.values()):
            ly_do.append("có dữ kiện thiếu, mâu thuẫn hoặc cần kiểm tra nguồn")
        if mau == 1 and not ket_luan:
            ly_do.append("không có kết luận")
        if any(isinstance(d, str) and (du_kien_phieu.get(d) or {}).get("trang_thai_xac_nhan") != "Đã xác nhận"
               for m in ket_luan for d in _ds(m.get("tu_du_kien"))):
            ly_do.append("kết luận dựa dữ kiện chưa xác nhận")
        if mau == 2 and any(m.get("ket_qua_doi_chieu") != "Đã đáp ứng" for m in dong):
            ly_do.append("còn yêu cầu chưa đáp ứng")
        if mau == 4 and any(m.get("trang_thai_thuc_hien") in ld.TRANG_THAI_THUC_HIEN_VUONG for m in dong):
            ly_do.append("còn bước đang vướng")
        if ly_do == [] and cot:
            # THỰC HIỆN: mọi căn cứ của bảng phải đủ để khẳng định (không tài liệu chưa tìm thấy, bản đồ nháp…)
            for m in dong:
                for x in _ds(m.get("can_cu")) + _ds(m.get("tu_ho_so")):
                    kiem_tham_chieu(x, f"dong[{m.get('ma')}]", True)
        if kha_thi != "Có thể thực hiện":
            ly_do.append(f"tình trạng khả thi «{kha_thi}»")
        if ly_do:
            L("Q9", "quyet_dinh.hanh_dong_chinh", "không được THỰC HIỆN khi " + "; ".join(ly_do) + " (Sổ tay 5.9)")

    # Q1 người quyết định
    nqd = phieu.get("nguoi_quyet_dinh")
    if la_ten_may(nqd):
        L("Q1", "nguoi_quyet_dinh", "người quyết định không được là máy — chỉ người điền (nguyên tắc 1)")
    if phieu.get("da_quyet_dinh") is True and _trong(nqd):
        L("Q1", "nguoi_quyet_dinh", "phiếu đã quyết định phải ghi người quyết định")
    if _trong(phieu.get("nguoi_lap")):
        L("P1", "nguoi_lap", "phải ghi người lập")

    # Q11 phiếu sửa lỗi
    if loai_phieu == "sua_loi":
        for k in ld.TRUONG_SUA_LOI:
            if _trong(phieu.get(k)):
                L("Q11", k, "phiếu sửa lỗi phải ghi nguyên nhân, biện pháp, ca kiểm thử hoặc quy tắc mới (Sổ tay 8.6)")

    # ---------------------------------------------------------------- P8 dấu vết
    dv = phieu.get("dau_vet")
    if not isinstance(dv, dict):
        L("P8", "dau_vet", "phiếu GĐ3 phải có dấu vết (scripts/dau_vet.py)")
        return
    thieu_khoa = [k for k in ("ngay_hoi", "so_tay", "can_cu", "ho_so", "ban_do") if k not in dv]
    if thieu_khoa:
        L("P8", "dau_vet", f"dấu vết thiếu phần {thieu_khoa} — lập lại bằng scripts/dau_vet.py")
    if str(dv.get("ngay_hoi") or "") != (ngay_hoi.isoformat() if ngay_hoi else str(phieu.get("ngay_hoi"))):
        L("P8", "dau_vet.ngay_hoi", f"dấu vết lập tại ngày hỏi {dv.get('ngay_hoi')!r}, phiếu hỏi {phieu.get('ngay_hoi')!r}")
    if dv.get("cay_sach") is not True:
        C("P8", "dau_vet.cay_sach", "dấu vết lập trên cây Git chưa lưu — kết quả có thể không tái tạo được")
    if hien_trang is not None:
        import dau_vet
        for x in dau_vet.so_sanh(dv, hien_trang):
            C("P8", f"dau_vet.{x.get('phan')}", f"cần xem lại (QT-08): {x.get('ma')} — {x.get('noi_dung')}")
