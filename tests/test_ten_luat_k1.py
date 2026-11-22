"""tests/test_ten_luat_k1.py
Lỗi S2 của rà soát kiến trúc 12/11/2026: mẫu nhận «Luật + tên riêng» của scripts/citation_engine.py chạy ở chế độ
không phân biệt hoa thường và ăn hết các từ đứng sau, nên
  - chữ «luật» viết thường chỉ chung («theo quy định của luật có liên quan», «luật đó») bị coi là tên văn bản;
  - tên luật ngoài danh mục nuốt cả mệnh đề đứng sau («Luật Quản lý thuế tính trên số tiền chậm trả và thời gian
    chậm trả»), bị in nghiêng «văn bản ngoài hệ thống» và che mất dẫn chiếu thật nằm bên trong («Luật này»).

Kiểm:
  1. 11 ca vàng đợt K1 (tests/ca_vang_k1/, viết từ nguyên văn và khóa trước khi sửa máy) — chấm KHỚP ĐÚNG ĐOẠN trên
     data/citations/citations.json, và chấm bằng hàm chấm ca vàng sẵn có.
  2. N5: không còn đoạn «văn bản ngoài hệ thống» bắt đầu bằng «Luật» dài quá 8 từ ngoài danh sách đã rà; không còn
     đoạn nhắc nào bắt đầu bằng «luật» viết thường (trừ «luật này»).
  3. Máy dò trên câu thử: chữ đầu tên riêng phải viết hoa thật, tên dừng ở từ nối hoặc hết tên.
"""

from __future__ import annotations

import copy
from datetime import date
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
import tests.test_citation_cases as tcc  # nhập cả mô-đun để pytest không gom lại lớp kiểm thử của nó

THU_MUC = ROOT / "tests" / "ca_vang_k1"
TEP_CA = THU_MUC / "ca_vang_k1.json"
TEP_KHOA = THU_MUC / "khoa.json"
SO_TU_TOI_DA = 8
# Tên luật thật dài quá 8 từ (không kể số hiệu) được phép là «văn bản ngoài hệ thống». Thêm tên vào đây phải đọc
# nguyên văn và chắc đó là tên một luật, không phải tên luật kèm mệnh đề.
TEN_DAI_DA_RA: set[str] = {
    "Luật Hoạt động giám sát của Quốc hội và Hội đồng nhân dân",
    # K3 (13/11/2026, ngoại lệ E-K3-01, anh Dũng duyệt): máy nay nhận đủ tên luật dài; mỗi tên dưới đây đã đọc nguyên
    # văn — có chỗ ghi kèm số hiệu trong kho, là tên văn bản trong registry, thẻ thư viện ghi tên, hoặc nằm trong danh
    # sách mà mỗi mục đều mở bằng «Luật» (ca vàng tests/ca_vang_k3/).
    "Luật Đầu tư theo phương thức đối tác công tư",
    "Luật Ban hành văn bản quy phạm pháp luật",
    "Luật Tài nguyên, môi trường biển và hải đảo",
    "Luật Khoa học, công nghệ và đổi mới sáng tạo",
    "Luật Quản lý và đầu tư vốn nhà nước tại doanh nghiệp",
    "Luật Quản lý, bảo vệ công trình quốc phòng và khu quân sự",
    "Luật Quản lý, sử dụng vốn nhà nước đầu tư vào sản xuất, kinh doanh tại doanh nghiệp",
    "Luật sửa đổi, bổ sung một số điều của Luật Quy hoạch, Luật Đầu tư, Luật Đầu tư theo phương thức đối tác công tư và "
    "Luật Đấu thầu",
    "Luật sửa đổi, bổ sung một số điều của Luật Đầu tư công, Luật Đầu tư theo phương thức đối tác công tư, Luật Đầu tư, "
    "Luật Nhà ở, Luật Đấu thầu, Luật Điện lực, Luật Doanh nghiệp, Luật Thuế tiêu thụ đặc biệt và Luật Thi hành án dân sự",
    # N1 (22/11/2026, ngoại lệ E-N1-02, anh Dũng duyệt): tên luật thật ở NĐ 31/2021 điểm a khoản 8 Điều 99 (đọc nguyên
    # văn); khai ở citation_rules.json ten_luat_co_tu_noi vì «ngoài» là từ máy dừng tên luật.
    "Luật Cơ quan đại diện nước Cộng hòa xã hội chủ nghĩa Việt Nam ở nước ngoài",
}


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


# ------------------------------------------------------------------ 1. ca vàng K1

def bam_ca(c: dict) -> str:
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def kiem_khoa(ca: list[dict], khoa: dict, bam_tep: str | None = None) -> list[str]:
    loi = []
    if bam_tep is not None and bam_tep != khoa.get("sha256_tep"):
        loi.append("mã băm tệp ca khác khóa")
    if len(ca) != khoa.get("so_ca") or len(khoa.get("ca") or []) != khoa.get("so_ca"):
        loi.append(f"{len(ca)} ca, khóa ghi {khoa.get('so_ca')}")
    theo_ma = {c.get("id"): c for c in ca}
    if len(theo_ma) != len(ca):
        loi.append("mã ca trùng")
    for e in khoa.get("ca") or []:
        c = theo_ma.get(e["id"])
        if c is None:
            loi.append(f"mất {e['id']}")
        elif bam_ca(c) != e["sha256"]:
            loi.append(f"{e['id']} bị sửa sau khi khóa")
    for k in ("nguoi_viet", "ngay_viet"):
        if not str(khoa.get(k) or "").strip():
            loi.append(f"khóa thiếu {k}")
    return loi


def test_ca_vang_k1_khop_khoa(ca_vang):
    assert len(ca_vang) >= 11
    assert kiem_khoa(ca_vang, doc(TEP_KHOA), hashlib.sha256(TEP_CA.read_bytes()).hexdigest()) == []


@pytest.mark.parametrize("dot_bien", ["sua_dap_an", "bo_ca", "sua_doan", "them_ca"])
def test_dot_bien_sua_ca_vang_k1_sau_khoa_bi_bat(ca_vang, dot_bien):
    ca = copy.deepcopy(ca_vang)
    if dot_bien == "sua_dap_an":
        ca[4]["expected_status"] = "VALIDATED"
    elif dot_bien == "bo_ca":
        ca.pop()
    elif dot_bien == "sua_doan":
        ca[0]["span"] = "luật"
    else:
        ca.append({**ca[0], "id": "GOLD-K1-999"})
    assert kiem_khoa(ca, doc(TEP_KHOA))


def kiem_duyet(khoa: dict) -> list[str]:
    """Khóa ca vàng phải có người duyệt thật (K2, 13/11/2026: anh Dũng duyệt cả 11 ca ngày 12/11/2026): trường
    `nguoi_duyet` có tên, không phải lời chờ ("chưa duyệt", "chờ duyệt"); `ngay_duyet` là ngày ISO, không trước ngày viết."""
    loi = []
    nguoi = str(khoa.get("nguoi_duyet") or "").strip()
    if not nguoi or any(t in nguoi.lower() for t in ("chưa", "chờ")):
        loi.append(f"khóa chưa có người duyệt: {nguoi!r}")
    try:
        ngay = date.fromisoformat(str(khoa.get("ngay_duyet") or ""))
    except ValueError:
        loi.append(f"ngay_duyet không phải ngày ISO: {khoa.get('ngay_duyet')!r}")
    else:
        if ngay < date.fromisoformat(str(khoa.get("ngay_viet"))):
            loi.append(f"ngay_duyet {ngay} trước ngay_viet {khoa.get('ngay_viet')}")
    return loi


def test_khoa_ca_vang_k1_co_nguoi_duyet():
    khoa = doc(TEP_KHOA)
    assert kiem_duyet(khoa) == []
    assert "Dũng" in khoa["nguoi_duyet"] and khoa["ngay_duyet"] == "2026-11-12"


@pytest.mark.parametrize("doi", [{"nguoi_duyet": "chưa duyệt — anh Dũng xem khi nghiệm thu K1"},
                                 {"nguoi_duyet": "chờ duyệt"}, {"nguoi_duyet": ""}, {"ngay_duyet": None},
                                 {"ngay_duyet": "12/11/2026"}, {"ngay_duyet": "2026-11-11"}])
def test_dot_bien_khoa_ca_vang_k1_thieu_hoac_sai_nguoi_duyet_bi_bat(doi):
    assert kiem_duyet({**doc(TEP_KHOA), **doi})


def test_ca_vang_k1_chep_nguyen_van_va_dich_co_that(ca_vang):
    nut = {}
    for tep in sorted((ROOT / "data" / "documents").glob("*.json")):
        def di(n):
            nut[n["id"]] = n
            for c in n.get("children") or []:
                di(c)
        for n in doc(tep)["nodes"]:
            di(n)
    for c in ca_vang:
        khoi = nut[c["source_node"]]["blocks"][c["o_khoi"]]
        assert khoi["text"] == c["context_sentence"], c["id"]
        assert c["span"] in c["context_sentence"] and c["span"] == c["mention_text"], c["id"]
        assert c["source_node"].startswith(c["source_doc"] + "::") and c["can_cu"].strip(), c["id"]
        assert all(t in nut for t in c["expected_targets"]), c["id"]


def cham_dung_doan(ca: list[dict], ban_ghi: list[dict]) -> list[str]:
    """Chấm chặt: ca có dẫn chiếu phải có bản ghi đúng nút, đúng khối, chữ ĐÚNG BẰNG đoạn của ca, đúng trạng thái,
    đúng đích; ca không phải dẫn chiếu thì trong khối đó không được có bản ghi nào chứa đoạn (trừ NOT_A_CITATION)."""
    loi = []
    for c in ca:
        cung_khoi = [r for r in ban_ghi if r["source"]["node"] == c["source_node"]
                     and r["source"]["block"] == c["o_khoi"] and "cell" not in r["source"]]
        if c["category"] == "NEGATIVE":
            sai = [r for r in cung_khoi if c["span"] in r["text"] and r["status"] != "NOT_A_CITATION"]
            if sai:
                loi.append(f"{c['id']}: «{c['span']}» bị nhận là {sai[0]['status']} trong «{sai[0]['text'][:80]}»")
            continue
        dung = [r for r in cung_khoi if r["text"] == c["span"]]
        if not dung:
            gan = [r["text"][:80] for r in cung_khoi if c["span"] in r["text"] or r["text"] in c["span"]]
            loi.append(f"{c['id']}: không có bản ghi đúng đoạn «{c['span']}»; gần nhất: {gan}")
            continue
        for r in dung:
            if r["status"] != c["expected_status"]:
                loi.append(f"{c['id']}: đợi {c['expected_status']}, máy ra {r['status']}")
            elif set(r["targets"]) != set(c["expected_targets"]):
                loi.append(f"{c['id']}: đợi đích {c['expected_targets']}, máy ra {r['targets']}")
            elif c["reason"] and r.get("reason") != c["reason"]:
                loi.append(f"{c['id']}: đợi lý do {c['reason']}, máy ra {r.get('reason')}")
    return loi


def test_ca_vang_k1_dat_khi_cham_dung_doan(ca_vang, ban_ghi):
    loi = cham_dung_doan(ca_vang, ban_ghi)
    assert not loi, "\n".join(loi)


def test_ca_vang_k1_dat_voi_ham_cham_ca_vang_san_co(ca_vang, ban_ghi):
    dat, loi = tcc.TestGoldSetVerification()._evaluate_cases(ca_vang, ban_ghi)
    assert not loi and dat == len(ca_vang), "\n".join(loi)


def test_dot_bien_ham_cham_dung_doan_bat_duoc_doan_bi_nuot(ca_vang, ban_ghi):
    """Giả lại lỗi cũ trên dữ liệu: nối mệnh đề đứng sau vào chữ của bản ghi → phải bị bắt."""
    gia = copy.deepcopy(ban_ghi)
    c = next(x for x in ca_vang if x["id"] == "GOLD-K1-005")
    r = next(x for x in gia if x["source"]["node"] == c["source_node"] and x["text"] == c["span"])
    r["text"] += " tính trên số tiền chậm trả và thời gian chậm trả"
    assert any("GOLD-K1-005" in d for d in cham_dung_doan(ca_vang, gia))
    gia = copy.deepcopy(ban_ghi)
    c = next(x for x in ca_vang if x["id"] == "GOLD-K1-004")
    gia.append({"source": {"node": c["source_node"], "block": c["o_khoi"], "start": 0, "end": 7}, "text": "luật đó",
                "status": "UNRESOLVED", "targets": [], "cite_id": "x", "reason": "not_in_registry"})
    assert any("GOLD-K1-004" in d for d in cham_dung_doan(ca_vang, gia))


# ------------------------------------------------------------------ 2. N5: đoạn «văn bản ngoài hệ thống»

def ten_khong_so_hieu(chu: str) -> str:
    return re.sub(r"\s+(?:số\s+)?\d+/\d+/\S+$|\s+(?:năm\s+)?\d{4}$", "", chu.strip())


def doan_luat_qua_dai(ban_ghi: list[dict], da_ra: set[str] = TEN_DAI_DA_RA) -> list[str]:
    ra = []
    for r in ban_ghi:
        ten = ten_khong_so_hieu(r["text"])
        if (r["status"] == "UNRESOLVED" and re.match(r"(?i)(?:bộ\s+)?luật\s", ten)
                and len(ten.split()) > SO_TU_TOI_DA and ten not in da_ra):
            ra.append(f"{r['source']['node']}: «{r['text'][:120]}» ({len(ten.split())} từ)")
    return ra


def test_n5_khong_con_doan_ngoai_he_thong_bat_dau_bang_luat_dai_qua_8_tu(ban_ghi):
    qua_dai = doan_luat_qua_dai(ban_ghi)
    assert not qua_dai, "\n".join(qua_dai)
    # phép kiểm có việc để làm: dữ liệu có nhiều tên luật ngoài hệ thống
    assert sum(1 for r in ban_ghi if r["status"] == "UNRESOLVED" and r["text"].startswith("Luật ")) > 100


def doan_luat_viet_thuong_ngoai_he_thong(ban_ghi: list[dict]) -> list[str]:
    """Đoạn bắt đầu bằng «luật» viết thường bị coi là tên một văn bản ngoài danh mục. Không tính «luật số <số hiệu>»
    và cụm chung tra được theo QUY-TAC mục 1.5 («pháp luật đất đai» → VALIDATED, hoặc bản cũ ngoài danh mục)."""
    return sorted({f"{r['source']['node']}: «{r['text'][:80]}»" for r in ban_ghi
                   if r["text"].startswith("luật ") and r["status"] == "UNRESOLVED"
                   and r.get("reason") == "not_in_registry" and not re.match(r"luật\s+số\s+\d", r["text"])})


def test_n5_khong_con_doan_luat_viet_thuong_bi_coi_la_van_ban_ngoai_he_thong(ban_ghi):
    thuong = doan_luat_viet_thuong_ngoai_he_thong(ban_ghi)
    assert not thuong, "; ".join(thuong)


def test_dot_bien_n5_bat_duoc_doan_luat_viet_thuong(ban_ghi):
    gia = copy.deepcopy(ban_ghi)
    r = next(x for x in gia if x["status"] == "UNRESOLVED" and x["text"] == "Luật Quản lý thuế")
    r["text"] = "luật có liên quan"
    assert len(doan_luat_viet_thuong_ngoai_he_thong(gia)) == 1


def test_dot_bien_n5_bat_duoc_doan_dai(ban_ghi):
    gia = copy.deepcopy(ban_ghi)
    r = next(x for x in gia if x["status"] == "UNRESOLVED" and x["text"] == "Luật Quản lý thuế")
    r["text"] = "Luật Quản lý thuế tính trên số tiền chậm trả và thời gian chậm trả"
    assert len(doan_luat_qua_dai(gia)) == 1
    assert doan_luat_qua_dai(gia, TEN_DAI_DA_RA | {r["text"]}) == []


# ------------------------------------------------------------------ 3. máy dò trên câu thử

def do(may, cau: str) -> list[str]:
    return [m["raw_text"] for m in may.detect_and_normalize(cau, "L31-2024-QH15::D94::K3::P-b", 0)]


@pytest.mark.parametrize("cau", [
    "Luật sư thực hiện theo quy định của luật sư và công chứng viên đã ký.",
    "Các trường hợp khác theo quy định của luật có liên quan.",
    "Trường hợp này thì áp dụng quy định của luật đó.",
    "Nội dung thực hiện theo quy định của luật khác đó.",
    "Việc xử lý căn cứ luật định và thông lệ.",
    "Thực hiện theo quy định của luật chuyên ngành về đường sắt.",
])
def test_chu_luat_viet_thuong_chi_chung_khong_phai_ten_van_ban(may, cau):
    assert do(may, cau) == []


@pytest.mark.parametrize("cau,doi", [
    ("Thực hiện theo quy định của Luật Thủy sản và pháp luật có liên quan.", ["Luật Thủy sản"]),
    ("Mức tiền chậm nộp theo quy định của Luật Quản lý thuế tính trên số tiền chậm trả.", ["Luật Quản lý thuế"]),
    ("Thực hiện theo quy định của Luật Dầu khí thì văn bản chấp thuận đồng thời là chủ trương.", ["Luật Dầu khí"]),
    ("Đóng góp theo quy định của Luật Bảo hiểm xã hội hoặc quỹ có tính chất an sinh xã hội.",
     ["Luật Bảo hiểm xã hội"]),
    ("Thẩm quyền quy định tại Luật Tổ chức Tòa án nhân dân và văn bản khác của Quốc hội.",
     ["Luật Tổ chức Tòa án nhân dân"]),
    ("Giám sát theo quy định của Luật Mặt trận Tổ quốc Việt Nam và các luật khác có liên quan.",
     ["Luật Mặt trận Tổ quốc Việt Nam"]),
    ("Thực hiện theo quy định của Luật Cạnh tranh về hợp nhất công ty.", ["Luật Cạnh tranh"]),
    ("Thực hiện theo quy định của Luật Hải quan như sau:", ["Luật Hải quan"]),
    ("Người sử dụng đất theo quy định của Luật Di sản văn hóa được thực hiện các quyền theo quy định của Luật này "
     "nhưng không được làm ảnh hưởng đến di tích.", ["Luật Di sản văn hóa", "Luật này"]),
    ("Thực hiện theo quy định của Luật Giao dịch điện tử số 20/2023/QH15 và quy định khác.",
     ["Luật Giao dịch điện tử số 20/2023/QH15"]),
    ("Áp dụng khoản 2 Điều 5 của Luật Thủy sản được sửa đổi năm 2025.", ["khoản 2 Điều 5 của Luật Thủy sản"]),
])
def test_ten_luat_dung_o_tu_noi(may, cau, doi):
    assert do(may, cau) == doi


@pytest.mark.parametrize("ten", [
    "Luật Địa chất và khoáng sản", "Luật Hôn nhân và gia đình", "Luật Khoa học và công nghệ",
    "Luật Đo đạc và bản đồ", "Luật Bảo vệ và kiểm dịch thực vật", "Luật Hỗ trợ doanh nghiệp nhỏ và vừa",
    "Luật Phí và lệ phí", "Luật Quy hoạch đô thị và nông thôn",
    "Luật Hoạt động giám sát của Quốc hội và Hội đồng nhân dân",
    "Luật Ngân sách nhà nước", "Luật Tổ chức chính quyền địa phương", "Luật Thực hiện dân chủ ở cơ sở",
    "Luật Thuế sử dụng đất phi nông nghiệp", "Luật Thi hành án dân sự", "Luật Đa dạng sinh học",
])
def test_ten_luat_that_co_tu_noi_hoac_dai_van_nhan_du_ten(may, ten):
    assert do(may, f"Thực hiện theo quy định của {ten} và quy định khác của pháp luật có liên quan.") == [ten]
    assert do(may, f"Việc này thực hiện theo quy định của {ten}.") == [ten]
    assert do(may, f"Thực hiện theo quy định tại khoản 1 Điều 9 của {ten} thì được miễn.") == [
        f"khoản 1 Điều 9 của {ten}"]


def test_chuoi_so_hieu_cua_tieu_chi_c9_con_nguyen():
    # C9 của máy kiểm cổng gây đột biến đúng chuỗi này; đổi cách viết là C9 không còn chỗ để thử.
    ma = (ROOT / "scripts" / "citation_engine.py").read_text(encoding="utf-8")
    assert ma.count("A-Z0-9Đ") >= 20
