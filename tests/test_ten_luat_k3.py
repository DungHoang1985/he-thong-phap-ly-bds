"""tests/test_ten_luat_k3.py
Việc 1 của đợt K3 (13/11/2026): tên luật dài bị tên luật ngắn hơn đứng đầu nó «ăn» mất, tên luật có dấu phẩy bị cắt,
và tên luật đứng ở chỗ máy không nhận.
  - «Luật Đầu tư theo phương thức đối tác công tư» bị nhận thành «Luật Đầu tư» → liên kết sai đích tới Luật Đầu tư
    143/2025/QH15 (Luật Xây dựng Điều 29 khoản 2 ×2, Luật Đầu tư Điều 4 khoản 3 điểm b); 5 đoạn «văn bản ngoài hệ thống»
    cụt tên ở NĐ 19/2026;
  - «Luật Cán bộ, công chức» → «Luật Cán bộ»; «Luật Quản lý, sử dụng tài sản công» → «Luật Quản lý»…;
  - tên luật đứng thứ hai trong danh sách («Luật Đấu thầu, Luật Đầu tư theo phương thức…»), sau «Căn cứ», đầu khoản,
    tên đầy đủ của luật sửa đổi kèm số hiệu — máy cũ không nhận.

Kiểm:
  1. Ca vàng đợt K3 (tests/ca_vang_k3/, viết mù từ nguyên văn, khóa và lưu Git trước khi sửa máy) — chấm KHỚP ĐÚNG ĐOẠN
     bằng hàm chấm của tests/test_ten_luat_k1.py.
  2. N5: không còn bản ghi dẫn chiếu nào mà chữ ngay sau đoạn nối tiếp thành tên một luật dài hơn đã biết — tên trong
     registry.json, khóa `ten_luat_co_tu_noi` của citation_rules.json, và tên luật đứng liền trước số hiệu luật
     («… số NN/YYYY/QHxx») dò được trong toàn kho ngữ liệu. Máy dò của kiểm thử viết riêng, không dùng hàm của máy dẫn
     chiếu.
  3. Hàm học tên luật từ kho (`ten_luat_co_so_hieu`) và máy dò trên câu thử; ca đột biến cho từng phần.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.citation_engine as ce
import tests.test_ten_luat_k1 as k1  # nhập cả mô-đun để pytest không gom lại kiểm thử của nó

THU_MUC = ROOT / "tests" / "ca_vang_k3"
TEP_CA = THU_MUC / "ca_vang_k3.json"
TEP_KHOA = THU_MUC / "khoa.json"


def doc(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ca_vang():
    return doc(TEP_CA)


@pytest.fixture(scope="module")
def ban_ghi():
    return doc(ROOT / "data" / "citations" / "citations.json")["citations"]


@pytest.fixture(scope="module")
def may():
    return ce.CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations")


@pytest.fixture(scope="module")
def nut():
    tat_ca = {}
    for tep in sorted((ROOT / "data" / "documents").glob("*.json")):
        def di(n):
            tat_ca[n["id"]] = n
            for c in n.get("children") or []:
                di(c)
        for n in doc(tep)["nodes"]:
            di(n)
    return tat_ca


# ------------------------------------------------------------------ 1. ca vàng K3

def test_ca_vang_k3_khop_khoa(ca_vang):
    assert len(ca_vang) >= 30
    assert k1.kiem_khoa(ca_vang, doc(TEP_KHOA), hashlib.sha256(TEP_CA.read_bytes()).hexdigest()) == []


@pytest.mark.parametrize("dot_bien", ["sua_dap_an", "bo_ca", "sua_doan", "them_ca"])
def test_dot_bien_sua_ca_vang_k3_sau_khoa_bi_bat(ca_vang, dot_bien):
    ca = copy.deepcopy(ca_vang)
    if dot_bien == "sua_dap_an":
        ca[1]["expected_status"] = "VALIDATED"
    elif dot_bien == "bo_ca":
        ca.pop()
    elif dot_bien == "sua_doan":
        ca[1]["span"] = "Luật Đầu tư"
    else:
        ca.append({**ca[0], "id": "GOLD-K3-999"})
    assert k1.kiem_khoa(ca, doc(TEP_KHOA))


def test_khoa_ca_vang_k3_co_nguoi_duyet():
    khoa = doc(TEP_KHOA)
    assert k1.kiem_duyet(khoa) == []
    assert "Dũng" in khoa["nguoi_duyet"] and khoa["ngay_duyet"] == "2026-11-13"


@pytest.mark.parametrize("doi", [{"nguoi_duyet": "chưa duyệt"}, {"nguoi_duyet": ""}, {"ngay_duyet": "13/11/2026"},
                                 {"ngay_duyet": "2026-11-12"}])
def test_dot_bien_khoa_ca_vang_k3_thieu_hoac_sai_nguoi_duyet_bi_bat(doi):
    assert k1.kiem_duyet({**doc(TEP_KHOA), **doi})


def dem_lan_nhac(ca: list[dict], ban_ghi: list[dict]) -> list[str]:
    """Góp ý của lượt rà ca vàng K3: hàm chấm khớp đúng đoạn chỉ cần MỘT bản ghi đúng chữ, nên khi một khối có hai
    lần nhắc cùng chữ (ca 002, 007) lần thứ hai bị cắt sẽ lọt. Đếm thêm: số bản ghi đúng chữ = số lần đoạn xuất hiện
    trong khối."""
    loi = []
    for c in ca:
        if c["category"] == "NEGATIVE":
            continue
        dung = [r for r in ban_ghi if r["source"]["node"] == c["source_node"] and r["source"]["block"] == c["o_khoi"]
                and "cell" not in r["source"] and r["text"] == c["span"]]
        if len(dung) != c["context_sentence"].count(c["span"]):
            loi.append(f"{c['id']}: {len(dung)} bản ghi đúng chữ, đoạn xuất hiện {c['context_sentence'].count(c['span'])} lần")
    return loi


def test_ca_vang_k3_moi_lan_nhac_deu_co_ban_ghi(ca_vang, ban_ghi):
    loi = dem_lan_nhac(ca_vang, ban_ghi)
    assert not loi, "\n".join(loi)
    assert any(c["context_sentence"].count(c["span"]) == 2 for c in ca_vang)  # có ca hai lần nhắc để phép đếm có việc


def test_dot_bien_dem_lan_nhac_bat_duoc_lan_thu_hai_bi_cat(ca_vang, ban_ghi):
    c = next(x for x in ca_vang if x["context_sentence"].count(x["span"]) == 2)
    gia = copy.deepcopy(ban_ghi)
    r = [x for x in gia if x["source"]["node"] == c["source_node"] and x["text"] == c["span"]][-1]
    r["text"] = "Luật Đầu tư"
    assert any(c["id"] in d for d in dem_lan_nhac(ca_vang, gia))
    assert not any(c["id"] in d for d in k1.cham_dung_doan(ca_vang, gia))  # hàm chấm cũ không thấy — phép đếm mới thấy


def test_ca_vang_k3_chep_nguyen_van_va_dich_co_that(ca_vang, nut):
    for c in ca_vang:
        khoi = nut[c["source_node"]]["blocks"][c["o_khoi"]]
        assert khoi["text"] == c["context_sentence"], c["id"]
        assert c["span"] in c["context_sentence"] and c["span"] == c["mention_text"], c["id"]
        assert c["source_node"].startswith(c["source_doc"] + "::") and c["can_cu"].strip(), c["id"]
        assert all(t in nut for t in c["expected_targets"]), c["id"]


def test_ca_vang_k3_dat_khi_cham_dung_doan(ca_vang, ban_ghi):
    loi = k1.cham_dung_doan(ca_vang, ban_ghi)
    assert not loi, "\n".join(loi)


def test_dot_bien_cham_dung_doan_bat_duoc_ten_bi_cat(ca_vang, ban_ghi):
    """Giả lại lỗi cũ trên dữ liệu: cắt tên luật dài về tên ngắn đứng đầu nó → ca vàng phải hỏng."""
    c = next(x for x in ca_vang if x["span"] == "Luật Đầu tư theo phương thức đối tác công tư"
             and x["expected_status"] == "UNRESOLVED")
    gia = copy.deepcopy(ban_ghi)
    r = next(x for x in gia if x["source"]["node"] == c["source_node"] and x["text"] == c["span"])
    r.update(text="Luật Đầu tư", status="VALIDATED", targets=["L143-2025-QH15::PRE"], reason=None)
    assert any(c["id"] in d for d in k1.cham_dung_doan(ca_vang, gia))


# ------------------------------------------------------------------ 2. N5: tên luật bị tên ngắn hơn «ăn» mất

LOAI_KHAC = ("Nghị quyết", "Nghị định", "Thông tư", "Quyết định", "Pháp lệnh", "Hiến pháp", "Công văn")


def ten_truoc_so_hieu(cac_doan) -> set[str]:
    """Máy dò RIÊNG của kiểm thử: tên «Luật …» đứng liền trước «số NN/YYYY/QHxx» trong nguyên văn (cắt từ chữ «Luật»
    viết hoa cuối cùng trước số hiệu, bỏ «Bộ Luật», bỏ đoạn có dấu câu khác dấu phẩy, chữ số, tên loại văn bản khác)."""
    ten = set()
    for doan in cac_doan:
        chu = " ".join(doan.replace(" ", " ").split())
        for m in re.finditer(r"\ssố\s(\d+)/(\d{4})/QH(\d+)", chu):
            dau = chu.rfind("Luật ", 0, m.start())
            if dau < 0 or chu[max(0, dau - 3):dau] == "Bộ ":
                continue
            ung_vien = chu[dau:m.start()].strip()
            phan_ten = ung_vien[len("Luật "):]
            if (not phan_ten or not phan_ten[0].isupper() or any(k in ung_vien for k in ";:()“”\".")
                    or any(k.isdigit() for k in ung_vien) or any(l in ung_vien for l in LOAI_KHAC)
                    or "luật" in phan_ten.lower().split() or len(ung_vien.split()) > 20):
                continue
            ten.add(ung_vien)
    return ten


def chu_nguyen_van(nut: dict) -> list[str]:
    ra = []
    for n in nut.values():
        if n.get("title"):
            ra.append(n["title"])
        for b in n.get("blocks") or []:
            if b.get("kind") == "para":
                ra.append(b.get("text", ""))
            for hang in b.get("rows") or []:
                for o in hang.get("cells") or []:
                    ra.extend(bb.get("text", "") for bb in o.get("blocks") or [] if bb.get("kind") == "para")
    return ra


@pytest.fixture(scope="module")
def ten_da_biet(nut):
    ten = ten_truoc_so_hieu(chu_nguyen_van(nut))
    ten |= set(doc(ROOT / "data" / "config" / "citation_rules.json").get("ten_luat_co_tu_noi", []))
    ten |= {d["title"] for d in doc(ROOT / "data" / "config" / "registry.json")["documents"]
            if d.get("title", "").startswith("Luật ")}
    return {" ".join(t.split()) for t in ten}


def chu_khoi(nut: dict, nguon: dict) -> str:
    b = nut[nguon["node"]]["blocks"][nguon["block"]]
    if "cell" in nguon:
        h, c, cb = nguon["cell"]
        return b["rows"][h]["cells"][c]["blocks"][cb]["text"]
    return b["text"]


def doan_bi_an_ten(ban_ghi: list[dict], nut: dict, ten_biet: set[str]) -> list[str]:
    """Bản ghi mà tên luật ở cuối đoạn, cộng chữ ngay sau đoạn, khớp một tên luật DÀI HƠN đã biết."""
    ra = []
    ten_thuong = sorted({t.casefold() for t in ten_biet}, key=len, reverse=True)
    for r in ban_ghi:
        dau = r["text"].rfind("Luật ")
        if dau < 0 or re.search(r"\d", r["text"][dau:]):
            continue  # không phải tên luật, hoặc tên đã có số hiệu, năm — số hiệu kết thúc tên
        ten = " ".join(r["text"][dau:].split()).casefold()
        sau = " ".join((ten + chu_khoi(nut, r["source"])[r["source"]["end"]:]).split()).casefold()
        for t in ten_thuong:
            if (len(t) > len(ten) and t.startswith(ten) and t[len(ten)] in " ," and sau.startswith(t)
                    and (len(sau) == len(t) or not sau[len(t)].isalnum())):
                ra.append(f"{r['source']['node']}: «{r['text']}» → tên đầy đủ «{t}» ({r['status']})")
                break
    return ra


def test_n5_khong_con_ten_luat_bi_ten_ngan_hon_an_mat(ban_ghi, nut, ten_da_biet):
    bi_an = doan_bi_an_ten(ban_ghi, nut, ten_da_biet)
    assert not bi_an, "\n".join(bi_an)


def test_n5_tap_ten_da_biet_co_viec_de_lam(ten_da_biet):
    # dò từ kho ngữ liệu ra cả tên có dấu phẩy và tên có từ nối, không chỉ tên trong registry/cấu hình
    for ten in ("Luật Đầu tư theo phương thức đối tác công tư", "Luật Quản lý, sử dụng tài sản công",
                "Luật Phòng, chống tham nhũng", "Luật Quy hoạch đô thị", "Luật Cán bộ, công chức"):
        assert ten in ten_da_biet, ten
    assert len(ten_da_biet) > 50


def test_dot_bien_n5_bat_duoc_ten_bi_cat(ban_ghi, nut, ten_da_biet):
    gia = copy.deepcopy(ban_ghi)
    r = next(x for x in gia if x["text"] == "Luật Đầu tư theo phương thức đối tác công tư")
    r["text"], r["source"]["end"] = "Luật Đầu tư", r["source"]["start"] + len("Luật Đầu tư")
    assert len(doan_bi_an_ten(gia, nut, ten_da_biet)) == 1
    r2 = next(x for x in gia if x["text"] == "Luật Quản lý, sử dụng tài sản công")
    r2["text"], r2["source"]["end"] = "Luật Quản lý", r2["source"]["start"] + len("Luật Quản lý")
    assert len(doan_bi_an_ten(gia, nut, ten_da_biet)) == 2
    # tên không có trong tập đã biết thì máy dò im lặng (đối chứng: phép dò dựa vào tập tên, không đoán)
    assert len(doan_bi_an_ten(gia, nut, ten_da_biet - {"Luật Quản lý, sử dụng tài sản công"})) == 1


def doan_bi_cat_so_hieu(ban_ghi: list[dict], nut: dict) -> list[str]:
    """Bản ghi mà ngay sau đoạn là số hiệu văn bản («Luật Đất đai» + « số 45/2013/QH13»): tên bị cắt mất số hiệu nên
    máy tra theo tên trần — dễ trỏ nhầm sang luật cùng tên đang có hiệu lực."""
    ra = []
    for r in ban_ghi:
        sau = chu_khoi(nut, r["source"])[r["source"]["end"]:]
        if re.match(r"\s+(?:số\s+)?\d+/\d{4}/[A-ZĐ]", sau) and not re.search(r"\d+/\d+", r["text"][-12:]):
            ra.append(f"{r['source']['node']}: «{r['text']}»{sau[:20]!r} ({r['status']} {r['targets'][:1]})")
    return ra


def test_n5_khong_con_dan_chieu_bi_cat_mat_so_hieu(ban_ghi, nut):
    bi_cat = doan_bi_cat_so_hieu(ban_ghi, nut)
    assert not bi_cat, "\n".join(bi_cat)


def test_dot_bien_n5_bat_duoc_dan_chieu_bi_cat_mat_so_hieu(ban_ghi, nut):
    gia = copy.deepcopy(ban_ghi)
    r = next(x for x in gia if x["text"] == "Luật Đất đai số 45/2013/QH13")
    r["text"], r["source"]["end"] = "Luật Đất đai", r["source"]["start"] + len("Luật Đất đai")
    assert len(doan_bi_cat_so_hieu(gia, nut)) == 1


# ------------------------------------------------------------------ 3. học tên luật từ kho và máy dò trên câu thử

def test_hoc_ten_luat_co_so_hieu():
    ten = ce.ten_luat_co_so_hieu([
        "Căn cứ Luật Đầu tư theo phương thức đối tác công tư số 64/2020/QH14;",
        "c) Luật Quản lý, sử dụng tài sản công số 15/2017/QH14 đã được sửa đổi, bổ sung một số điều theo Luật số 64/2020/QH14;",
        "Căn cứ Bộ Luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015;",
        "Luật Đất đai năm 1993, Luật Đất đai số 45/2013/QH13 và các văn bản",
        "Nghị quyết số 254/2025/QH15 của Quốc hội",
        "Luật Kinh doanh bất động sản được áp dụng theo Nghị quyết số 254/2025/QH15",
    ])
    assert ten == {"Luật Đầu tư theo phương thức đối tác công tư", "Luật Quản lý, sử dụng tài sản công",
                   "Luật Đất đai"}


@pytest.mark.parametrize("cau,doi", [
    ("Đối với dự án đầu tư theo quy định của Luật Đầu tư theo phương thức đối tác công tư thì áp dụng.",
     ["Luật Đầu tư theo phương thức đối tác công tư"]),
    ("Việc này thực hiện theo quy định của Luật Cán bộ, công chức và Luật Viên chức;",
     ["Luật Cán bộ, công chức", "Luật Viên chức"]),
    ("a) Bãi bỏ khoản 3 Điều 36 của Luật Quản lý, sử dụng tài sản công số 15/2017/QH14;",
     ["khoản 3 Điều 36 của Luật Quản lý, sử dụng tài sản công số 15/2017/QH14"]),
    ("Căn cứ Luật Đất đai số 31/2024/QH15;", ["Luật Đất đai số 31/2024/QH15"]),
    ("Áp dụng quy định trong Luật Đấu thầu, Luật Đầu tư theo phương thức đối tác công tư và Luật Đầu tư.",
     ["Luật Đấu thầu", "Luật Đầu tư theo phương thức đối tác công tư", "Luật Đầu tư"]),
    ("2. Luật Quy hoạch đô thị số 30/2009/QH12 đã được sửa đổi, bổ sung.", ["Luật Quy hoạch đô thị số 30/2009/QH12"]),
])
def test_may_do_nhan_du_ten_luat(may, cau, doi):
    assert k1.do(may, cau) == doi


@pytest.mark.parametrize("cau,doi", [
    ("Thực hiện theo quy định của Luật Ban hành văn bản quy phạm pháp luật số 80/2015/QH13 đã được sửa đổi.",
     ["Luật Ban hành văn bản quy phạm pháp luật số 80/2015/QH13"]),
    ("4. Khoản 1 Điều 46 của Luật Ban hành văn bản quy phạm pháp luật số 80/2015/QH13 hết hiệu lực thi hành.",
     ["Khoản 1 Điều 46 của Luật Ban hành văn bản quy phạm pháp luật số 80/2015/QH13"]),
    ("Thực hiện theo quy định của Luật Xây dựng số 50/2014/QH13 đã được sửa đổi, bổ sung.",
     ["Luật Xây dựng số 50/2014/QH13"]),
])
def test_ten_co_dinh_khong_bi_cat_mat_so_hieu(may, cau, doi):
    assert k1.do(may, cau) == doi


def test_ten_day_du_cua_luat_sua_doi_kem_so_hieu_la_mot_dan_chieu(may):
    ten = ("Luật sửa đổi, bổ sung một số điều của Luật Đấu thầu, Luật Đầu tư theo phương thức đối tác công tư, "
           "Luật Hải quan, Luật Thuế giá trị gia tăng, Luật Thuế xuất khẩu, thuế nhập khẩu, Luật Đầu tư, Luật Đầu tư "
           "công, Luật Quản lý, sử dụng tài sản công số 90/2025/QH15")
    assert k1.do(may, f"Căn cứ {ten};") == [ten]
    # Câu ban hành mang số hiệu của luật BỊ sửa: không nhận cả tên luật sửa đổi, chỉ nhận luật bị sửa kèm số hiệu.
    assert k1.do(may, "Quốc hội ban hành Luật sửa đổi, bổ sung một số điều của Luật Đầu tư số 143/2025/QH15.") == [
        "Luật Đầu tư số 143/2025/QH15"]


def test_dot_bien_bo_ten_hoc_tu_kho_thi_ten_bi_cat(monkeypatch):
    """Máy dẫn chiếu không học tên từ kho (và không có tên trong cấu hình) → tên dài bị cắt: phép dò N5 trên câu thử
    phải bắt được."""
    monkeypatch.setattr(ce, "ten_luat_co_so_hieu", lambda cac_doan: set())
    may_hong = ce.CitationEngine(ROOT / "data" / "documents", ROOT / "data" / "config", ROOT / "data" / "citations")
    cau = "Căn cứ Luật Đầu tư theo phương thức đối tác công tư số 64/2020/QH14;"
    assert k1.do(may_hong, cau) != ["Luật Đầu tư theo phương thức đối tác công tư số 64/2020/QH14"]
