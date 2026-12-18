"""tests/test_may_chu_mcp.py
K4 (14/11/2026; rà soát kiến trúc 12/11/2026 mục 3.3): máy chủ MCP cục bộ scripts/may_chu_mcp.py đóng hai công cụ
tim_dieu và tra_cuu cho Claude. Kiểm:
  - NGANG HÀNG với công cụ dòng lệnh: kết quả qua máy chủ (chạy thật qua ống, như máy khách MCP) giống hệt gọi hàm
    trực tiếp — 62 câu của 5 bộ câu hỏi kiểm, đầu vào sinh tự động (cùng bộ sinh với tests/test_loi_tim.py), số Điều
    đích lọt của 5 bộ, tra nhiều nút một lượt;
  - "tại ngày" bắt buộc, dùng đúng ngày được đưa (không lấy ngày hôm nay);
  - giao thức: thăm dò server/discover bị từ chối đúng mã, initialize, ping, tools/list, thông báo không trả lời, JSON
    hỏng, mỗi thông điệp một dòng UTF-8 không có \\r kể cả khi máy không đặt PYTHONUTF8 hoặc ép cp1252 (lỗi S7);
  - dữ liệu sống: dấu vết tệp đổi thì nạp lại; tệp đang ghi, nạp hỏng, kho thiếu văn bản thì giữ bản cũ kèm cảnh báo;
    chưa có bản nào thì báo LỖI chứ không trả "không tìm thấy";
  - trần đầu ra: chữ của nút không bị cắt ngầm trên MỌI Điều, Phụ lục, Chương, Mục của kho ngữ liệu thật;
  - scripts/tra_cuu.py nhận nhiều mã nút một lượt, một mã thì đầu ra như cũ.
Ca đột biến (tên có dot_bien) đổi dữ liệu hoặc làm hỏng một thành phần và đòi kết quả đổi theo.
"""

from __future__ import annotations

from datetime import date, datetime
import json
import re
import os
from pathlib import Path
import queue
import random
import subprocess
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import do_dieu_dich as dd
import kiem_cong
import may_chu_mcp as mc
import tim_dieu
import tra_cuu

from tests.test_loi_tim import HOI_DOAN, hoi_bo_kiem, hoi_bo_sau, hoi_sinh, rut_gon_py, so_sanh

SCRIPTS = ROOT / "scripts"
A, B, C = "L1-2024-QH15", "L2-2025-QH15", "ND3-2025-CP"
HOM_NAY = date(2026, 11, 8)
NGAY = "2026-11-08"
DOAN_DAI = [f"{i}. Đoạn thứ {i} của Điều 3 về phí thủy lợi rừng thiêng “được miễn” theo quy định." for i in range(1, 41)]


# ------------------------------------------------------------------ kho giả (tệp thật trong thư mục tạm)

def nut(ma, loai, chu=(), con=(), tieu_de=None):
    chu = [chu] if isinstance(chu, str) else list(chu)
    n = {"id": ma, "type": loai, "blocks": [{"kind": "para", "text": t} for t in chu], "children": list(con)}
    if tieu_de:
        n["title"] = tieu_de
    return n


def the(doc_id, so_hieu, **kw):
    t = {"so_hieu": so_hieu, "loai": "Luật", "co_quan": "Quốc hội", "doc_id": doc_id, "ngay_hieu_luc": "2024-08-01",
         "ngay_het_hieu_luc": "", "tinh_trang": "còn hiệu lực", "ngay_kiem_tra": "2026-11-01", "bac_nguon": "1",
         "thay_the": [], "bi_thay_the_boi": [], "du_kien": ""}
    t.update(kw)
    return t


VAN_BAN = {
    A: [nut(f"{A}::D1", "ARTICLE", tieu_de="Điều 1. Giấy chứng nhận khai thác rừng thiêng", con=[
            nut(f"{A}::D1::K1", "CLAUSE", "1. Người khai thác rừng thiêng phải có giấy chứng nhận khai thác."),
            nut(f"{A}::D1::K2", "CLAUSE", "2. Giấy chứng nhận khai thác cấp theo Điều 2 Luật này.")]),
        nut(f"{A}::D2", "ARTICLE", tieu_de="Điều 2. Cơ quan cấp giấy", con=[
            nut(f"{A}::D2::K1", "CLAUSE", "1. Ủy ban hòa giải cấp giấy chứng nhận khai thác.", con=[
                nut(f"{A}::D2::K1::P-a", "POINT", "a) Trường hợp rừng nhỏ;")])]),
        nut(f"{A}::D3", "ARTICLE", DOAN_DAI, tieu_de="Điều 3. Phí thủy lợi")],
    B: [nut(f"{B}::D1", "ARTICLE", tieu_de="Điều 1. Sửa đổi Luật Rừng thiêng", con=[
            nut(f"{B}::D1::K1", "CLAUSE", "1. Sửa đổi khoản 1 Điều 2 như sau: “1. Bộ cấp giấy.”")]),
        nut(f"{B}::D2", "ARTICLE", tieu_de="Điều 2. Hiệu lực thi hành", con=[
            nut(f"{B}::D2::K1", "CLAUSE", "1. Luật này có hiệu lực từ ngày 01 tháng 01 năm 2027.")])],
    C: [nut(f"{C}::D5", "ARTICLE", "Hồ sơ đề nghị cấp giấy gồm đơn và bản đồ.", tieu_de="Điều 5. Hồ sơ cấp giấy")],
}
DANH_MUC = {"documents": [
    {"doc_id": A, "status": "IN_CORPUS", "title": "Luật Rừng thiêng", "number": "1/2024/QH15",
     "short_names": ["Luật Rừng thiêng"], "guided_by": [C]},
    {"doc_id": B, "status": "IN_CORPUS", "title": "Luật sửa đổi Luật Rừng thiêng", "number": "2/2025/QH15"},
    {"doc_id": C, "status": "IN_CORPUS", "title": "Nghị định hướng dẫn Luật Rừng thiêng", "number": "3/2025/NĐ-CP"},
    {"doc_id": "L9-2020-QH14", "status": "KNOWN_EXTERNAL", "title": "Luật Suối nguồn", "number": "9/2020/QH14"}]}
DAN_CHIEU = [{"status": "VALIDATED", "source": {"node": f"{A}::D1::K2"}, "targets": [f"{A}::D2"], "text": "Điều 2 Luật này"},
             {"status": "VALIDATED", "source": {"node": f"{C}::D5"}, "targets": [f"{A}::D1::K1"], "text": "khoản 1 Điều 1"}]


def ghi_goc_gia(goc: Path, van_ban=None, danh_muc=None) -> Path:
    """Ghi một gốc dữ liệu giả (data/documents, data/citations, data/config) để nạp và lấy dấu vết như gốc thật."""
    doc = goc / "data" / "documents"
    doc.mkdir(parents=True, exist_ok=True)
    for did, nodes in (VAN_BAN if van_ban is None else van_ban).items():
        (doc / f"{did}.json").write_text(json.dumps({"nodes": nodes}, ensure_ascii=False), encoding="utf-8")
    (goc / "data" / "citations").mkdir(parents=True, exist_ok=True)
    (goc / "data" / "citations" / "citations.json").write_text(json.dumps(
        {"metadata": {"ngay_tra": "2026-11-07"}, "citations": DAN_CHIEU}, ensure_ascii=False), encoding="utf-8")
    cfg = goc / "data" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "registry.json").write_text(json.dumps(danh_muc or DANH_MUC, ensure_ascii=False), encoding="utf-8")
    (cfg / "metadata.json").write_text(json.dumps(
        {B: {"dates": {"effective": {"value": "2027-01-01", "evidence_node": f"{B}::D2::K1"}}}}), encoding="utf-8")
    (cfg / "tu_thong_dung.json").write_text(json.dumps(
        {"tu": [{"thong_dung": "sổ đỏ", "thuat_ngu": ["giấy chứng nhận khai thác"]}]}, ensure_ascii=False), encoding="utf-8")
    return goc


def nap_gia(goc: Path, ngay_sua="2027-01-01", thu_vien_hong=""):
    """Như may_chu_mcp.nap_that nhưng thẻ và bảng sửa đổi là đồ giả (không đọc thư viện của kho)."""
    def doc(p):
        return json.loads(Path(p).read_text(encoding="utf-8"))
    cfg = goc / "data" / "config"
    dc = doc(goc / "data" / "citations" / "citations.json")
    hang = [{"bang": "2-2025-QH15", "nut": f"{A}::D2::K1", "hanh_dong": "sửa đổi", "nut_moi": f"{B}::D1::K1",
             "ngay_hieu_luc": date.fromisoformat(ngay_sua), "ghi_chu": ""}]
    cac_the = {d: the(d, s) for d, s in ((A, "1/2024/QH15"), (B, "2/2025/QH15"), (C, "3/2025/NĐ-CP"))}
    if thu_vien_hong:
        hang = cac_the = None
    kho = tim_dieu.KhoTim(tra_cuu.CayNut(goc / "data" / "documents"), doc(cfg / "registry.json"), dc["citations"],
                          doc(cfg / "metadata.json"), doc(cfg / "tu_thong_dung.json")["tu"], hang, cac_the, thu_vien_hong)
    return kho, {"ngay_tra_dung": dc["metadata"]["ngay_tra"]}


@pytest.fixture()
def goc(tmp_path):
    return ghi_goc_gia(tmp_path / "goc")


@pytest.fixture()
def kho(goc):
    return nap_gia(goc)[0]


def kho_song_gia(goc: Path, **kw) -> mc.KhoSong:
    return mc.KhoSong(lambda: nap_gia(goc), lambda: mc.dau_vet_tep(goc), cho=0, ngu=lambda s: None, **kw)


@pytest.fixture()
def may(goc):
    return mc.MayChu(kho_song_gia(goc), hom_nay=lambda: HOM_NAY)


def hoi(may, phuong_thuc, tham_so=None, ma=1):
    td = {"jsonrpc": "2.0", "id": ma, "method": phuong_thuc}
    if tham_so is not None:
        td["params"] = tham_so
    return json.loads(may.xu_ly_dong(json.dumps(td, ensure_ascii=False).encode("utf-8")))


def goi(may, ten, **doi_so):
    return hoi(may, "tools/call", {"name": ten, "arguments": doi_so})["result"]


def chinh(kq) -> str:
    assert kq["isError"] is False, kq["content"][0]["text"]
    assert kq["content"][0]["text"].startswith("Ghi chú của máy chủ:")
    return kq["content"][-1]["text"]


def loi(kq) -> str:
    assert kq["isError"] is True, kq
    assert kq["content"][0]["text"].startswith("LỖI: ")
    return kq["content"][0]["text"]


# ------------------------------------------------------------------ giao thức (trong tiến trình)

@pytest.mark.parametrize("ban", list(mc.GIAO_THUC))
def test_initialize_tra_dung_ban_giao_thuc_duoc_hoi(may, ban):
    kq = hoi(may, "initialize", {"protocolVersion": ban, "capabilities": {}, "clientInfo": {"name": "thu", "version": "0"}})
    r = kq["result"]
    assert r["protocolVersion"] == ban and r["capabilities"] == {"tools": {}}
    assert r["serverInfo"]["name"] == mc.TEN_MAY_CHU and r["serverInfo"]["version"] == mc.PHIEN_BAN
    assert "tai_ngay" in r["instructions"] and len(r["instructions"]) <= mc.TRAN_MO_TA


def test_initialize_ban_la_thi_tra_ban_moi_nhat_minh_lam_duoc(may):
    assert hoi(may, "initialize", {"protocolVersion": "2099-01-01"})["result"]["protocolVersion"] == mc.GIAO_THUC[0]
    assert hoi(may, "initialize", {})["result"]["protocolVersion"] == mc.GIAO_THUC[0]


@pytest.mark.parametrize("phuong_thuc", ["server/discover", "resources/list", "prompts/list", "logging/setLevel", "khong/co"])
def test_yeu_cau_khong_co_bi_tu_choi_dung_ma_de_may_khach_lui_ve_initialize(may, phuong_thuc):
    kq = hoi(may, phuong_thuc, {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}, ma="discover-1")
    assert kq == {"jsonrpc": "2.0", "id": "discover-1", "error": {"code": -32601, "message": f"Method not found: {phuong_thuc}"}}


def test_ping_tra_ngay_khong_can_du_lieu(tmp_path):
    def khong_nap():
        raise AssertionError("ping không được nạp dữ liệu")
    may = mc.MayChu(mc.KhoSong(khong_nap, lambda: 1, cho=0, ngu=lambda s: None))
    assert hoi(may, "ping", ma=7) == {"jsonrpc": "2.0", "id": 7, "result": {}}
    assert hoi(may, "tools/list")["result"]["tools"]


@pytest.mark.parametrize("td", [
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1, "reason": "x"}},
    {"jsonrpc": "2.0", "method": "notifications/khong-co"},
    {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "tim_dieu"}},  # không có id: là thông báo
    {"jsonrpc": "2.0", "id": 5, "result": {}},  # câu trả lời của máy khách
])
def test_thong_bao_va_cau_tra_loi_cua_may_khach_khong_duoc_tra_loi(may, td):
    assert may.xu_ly_dong(json.dumps(td).encode("utf-8")) is None


@pytest.mark.parametrize("dong,ma_loi", [
    (b"{khong phai json\n", -32700),
    ("{\"jsonrpc\": \"2.0\", \"id\": 1, \"method\": \"ping\"}".encode("utf-16"), -32700),
    (b"\xff\xfe\x00{}\n", -32700),
    (b"[{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"ping\"}]\n", -32600),
    (b"42\n", -32600),
    (b"{\"jsonrpc\":\"2.0\",\"id\":null,\"method\":\"ping\"}\n", -32600),
    (b"{\"jsonrpc\":\"2.0\",\"id\":true,\"method\":\"ping\"}\n", -32600),
    (b"{\"jsonrpc\":\"2.0\",\"id\":3}\n", -32600),
])
def test_thong_diep_hong_nhan_loi_giao_thuc_va_may_chu_van_song(may, dong, ma_loi):
    kq = json.loads(may.xu_ly_dong(dong))
    assert kq["id"] is None and kq["error"]["code"] == ma_loi
    assert hoi(may, "ping")["result"] == {}


def test_tham_so_sai_khuon_va_cong_cu_la_la_loi_giao_thuc(may):
    assert json.loads(may.xu_ly_dong(b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":[1]}'))["error"]["code"] == -32602
    assert hoi(may, "tools/call", {"name": "xoa_tep", "arguments": {}})["error"]["code"] == -32602
    assert hoi(may, "tools/call", {"name": "tim_dieu", "arguments": "abc"})["error"]["code"] == -32602
    assert hoi(may, "tools/call", {})["error"]["code"] == -32602


@pytest.mark.parametrize("ma", ["abc", 0, 17, 2.5, "discover-1"])
def test_id_giu_nguyen_kieu(may, ma):
    kq = hoi(may, "ping", ma=ma)
    assert kq["id"] == ma and type(kq["id"]) is type(ma)


def test_dong_trong_bom_va_crlf_duoc_chiu(may):
    assert may.xu_ly_dong(b"\r\n") is None and may.xu_ly_dong(b"   \n") is None
    d = b'{"jsonrpc":"2.0","id":1,"method":"ping"}'
    assert json.loads(may.xu_ly_dong(b"\xef\xbb\xbf" + d + b"\r\n"))["result"] == {}


def test_danh_sach_cong_cu_ngay_bat_buoc_chi_doc_mo_ta_vua_tran(may):
    cc = hoi(may, "tools/list", {"cursor": None})["result"]
    assert set(cc) == {"tools"} and [c["name"] for c in cc["tools"]] == ["tim_dieu", "tra_cuu"]
    for c in cc["tools"]:
        s = c["inputSchema"]
        assert s["type"] == "object" and "tai_ngay" in s["required"] and s["additionalProperties"] is False
        assert set(s["required"]) <= set(s["properties"])
        assert c["annotations"]["readOnlyHint"] is True and c["annotations"]["openWorldHint"] is False
        assert 200 < len(c["description"]) <= mc.TRAN_MO_TA and "tai_ngay" in c["description"]
        assert len(f"mcp__{mc.TEN_MAY_CHU}__{c['name']}") <= 128


def test_moi_cau_tra_loi_la_mot_dong_utf8_khong_xuong_dong(may):
    ra = may.xu_ly_dong(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "tra_cuu", "arguments": {"ma_nut": [f"{A}::D3", f"{B}::D1"], "tai_ngay": NGAY}}}).encode("utf-8"))
    assert b"\n" not in ra and b"\r" not in ra
    chu = chinh(json.loads(ra.decode("utf-8"))["result"])
    assert "\n" not in chu, "kết quả chính là JSON một dòng"
    nv = json.loads(chu)["ket_qua"][0]["ban_ghep"]["nguyen_van"]
    assert nv.count("\n") == 40 and "“được miễn”" in nv and nv.startswith("Điều 3. Phí thủy lợi\n")


def test_ky_tu_khong_ghi_duoc_utf8_van_tra_loi_hop_le(may):
    ra = may.xu_ly_dong(b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"\\ud800","arguments":{}}}')
    assert json.loads(ra)["error"]["code"] == -32602


def test_vong_chay_het_dau_vao_thi_thoat_0_va_ong_dong_thi_thoat_em(may):
    import io
    vao = io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
                     b'{"jsonrpc":"2.0","id":2,"method":"ping"}\n')
    ra = io.BytesIO()
    assert mc.chay(vao, ra, may) == 0
    assert [json.loads(d)["id"] for d in ra.getvalue().splitlines()] == [1, 2]

    class OngDong:
        def write(self, b):
            raise BrokenPipeError("máy khách đã đóng")
    assert mc.chay(io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n'), OngDong(), may) == 0


# ------------------------------------------------------------------ tim_dieu (trong tiến trình, kho giả)

@pytest.mark.parametrize("cau", [["Ai cấp giấy chứng nhận khai thác rừng thiêng?"], ["khoản 1 Điều 2 Luật Rừng thiêng"],
                                 ["sổ đỏ rừng thiêng", "giấy chứng nhận khai thác", "hồ sơ cấp giấy"]])
def test_tim_dieu_cung_ket_qua_voi_goi_ham(may, kho, cau):
    truc_tiep = kho.tim_nhieu(cau, date.fromisoformat(NGAY), HOM_NAY)
    assert truc_tiep["ket_qua"]
    assert chinh(goi(may, "tim_dieu", cau_hoi=cau, tai_ngay=NGAY)) == tim_dieu.in_chu(truc_tiep)
    assert json.loads(chinh(goi(may, "tim_dieu", cau_hoi=cau, tai_ngay=NGAY, dang="json"))) == \
        json.loads(json.dumps(truc_tiep, ensure_ascii=False))


def test_tim_dieu_nhan_mot_chuoi_va_cac_tham_so_tuy_chon(may, kho):
    truc_tiep = kho.tim_nhieu(["giấy chứng nhận khai thác"], date.fromisoformat(NGAY), HOM_NAY, 2, 1)
    kq = json.loads(chinh(goi(may, "tim_dieu", cau_hoi="giấy chứng nhận khai thác", tai_ngay=NGAY, so=2,
                              toi_da_moi_van_ban=1, dang="json")))
    assert [r["ma"] for r in kq["ket_qua"]] == [r["ma"] for r in truc_tiep["ket_qua"]]


@pytest.mark.parametrize("doi_so", [
    {}, {"tai_ngay": ""}, {"tai_ngay": "08/11/2026"}, {"tai_ngay": "2026-11-8"}, {"tai_ngay": "20261108"},
    {"tai_ngay": 20261108}, {"tai_ngay": None}, {"tai_ngay": "hôm nay"}, {"tai_ngay": " 2026-11-08"},
    {"tai_ngay": "2026-11-08T00:00:00"}, {"ngay": "2026-11-08"}, {"tai_ngay": ["2026-11-08"]}])
@pytest.mark.parametrize("ten,co_ban", [("tim_dieu", {"cau_hoi": ["giấy chứng nhận"]}), ("tra_cuu", {"ma_nut": [f"{A}::D2"]})])
def test_dot_bien_bo_hoac_viet_sai_tai_ngay_thi_bi_tu_choi(may, ten, co_ban, doi_so):
    """Ngày tra là tham số bắt buộc: thiếu, sai dạng, sai tên tham số → lỗi công cụ nói rõ, không tự lấy ngày hôm nay."""
    chu = loi(goi(may, ten, **co_ban, **doi_so))
    assert "tai_ngay" in chu or "Tham số không có" in chu
    assert "Tình trạng tại" not in chu and "tinh_trang_nut" not in chu


def test_ngay_khong_co_that_bi_tu_choi(may):
    assert "không phải một ngày có thật" in loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay="2026-02-30"))


def test_dot_bien_doi_ngay_tra_thi_tinh_trang_doi_theo_ngay_duoc_dua(may):
    """Hàng sửa khoản 1 Điều 2 có hiệu lực 01/01/2027: máy chủ phải dùng đúng ngày được đưa, không dùng ngày hôm nay."""
    def tt(ngay):
        r = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2::K1"], tai_ngay=ngay)))
        assert r["ngay"] == ngay
        return r["ket_qua"][0]["tinh_trang_nut"], len(r["ket_qua"][0]["ban_ghep"]["sua_doi_da_ap_dung"])
    assert tt("2026-12-31") == ("nguyên văn", 0)
    assert tt("2027-01-01") == ("đã sửa đổi", 1)
    truoc = chinh(goi(may, "tim_dieu", cau_hoi=["khoản 1 Điều 2 Luật Rừng thiêng"], tai_ngay="2026-12-31"))
    sau = chinh(goi(may, "tim_dieu", cau_hoi=["khoản 1 Điều 2 Luật Rừng thiêng"], tai_ngay="2027-01-01"))
    assert "CHƯA có hiệu lực" in truoc and "CHƯA có hiệu lực" not in sau and "đã có hiệu lực" in sau


@pytest.mark.parametrize("doi_so,trong_loi", [
    ({"cau_hoi": []}, "cau_hoi"), ({"cau_hoi": [1]}, "cau_hoi"), ({"cau_hoi": None}, "cau_hoi"),
    ({"cau_hoi": ["a b c"] * 7}, "quá 6 mục"), ({"cau_hoi": ["   "]}, "câu hỏi rỗng"),
    ({"cau_hoi": ["x"], "so": 0}, "`so`"), ({"cau_hoi": ["x"], "so": True}, "`so`"), ({"cau_hoi": ["x"], "so": "8"}, "`so`"),
    ({"cau_hoi": ["x"], "dang": "xml"}, "`dang`"), ({"cau_hoi": ["x"], "kem_chu": True}, "Tham số không có: kem_chu")])
def test_tim_dieu_dau_vao_sai_la_loi_cong_cu_noi_ro(may, doi_so, trong_loi):
    assert trong_loi in loi(goi(may, "tim_dieu", tai_ngay=NGAY, **doi_so))


def test_tim_dieu_qua_tran_thi_bao_loi_khong_cat_bot(may, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_TONG", 300)
    chu = loi(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác rừng thiêng"], tai_ngay=NGAY))
    assert "quá trần 300" in chu and "không cắt bớt" in chu


# ------------------------------------------------------------------ tra_cuu (trong tiến trình, kho giả)

def test_tra_cuu_nhieu_ma_cung_ket_qua_voi_goi_ham_dung_thu_tu(may, kho):
    ma = [f"{A}::D2::K1", f"{A}::D1", f"{B}::D1::K1", f"{A}::D2::K1::P-a", f"{C}::D5", f"{A}::D99", "L9-2020-QH14::D1"]
    truc_tiep = [tra_cuu.tai_ngay(m, "2027-03-01", kho.cay, kho.hang, kho.cac_the, HOM_NAY, True) for m in ma]
    kq = json.loads(chinh(goi(may, "tra_cuu", ma_nut=ma, tai_ngay="2027-03-01")))
    assert kq == {"ngay": "2027-03-01", "ket_qua": json.loads(json.dumps(truc_tiep, ensure_ascii=False))}
    assert [r["tinh_trang_nut"] for r in kq["ket_qua"]] == [
        "đã sửa đổi", "nguyên văn", "nguyên văn", "có sửa đổi liên quan", "nguyên văn", tra_cuu.CHUA_DU, tra_cuu.CHUA_DU]
    assert kq["ket_qua"][0]["ban_ghep"]["sua_doi_da_ap_dung"][0]["chu_nut_moi"].endswith("“1. Bộ cấp giấy.”")
    assert kq["ket_qua"][5]["co_nut"] is False and "ban_ghep" not in kq["ket_qua"][5]


def test_tra_cuu_ma_sai_chi_hong_muc_cua_ma_do(may):
    kq = json.loads(chinh(goi(may, "tra_cuu", ma_nut=["L1-2024-QH15-D2", f"{A}::D2", "sai::D1", f"{A}::D2"], tai_ngay=NGAY)))
    r = kq["ket_qua"]
    assert len(r) == 3, "mã lặp chỉ tra một lần"
    assert "mã nút phải có dạng" in r[0]["loi"] and r[0]["nut"] == "L1-2024-QH15-D2"
    assert r[1]["co_nut"] is True and "Điều 2. Cơ quan cấp giấy" in r[1]["ban_ghep"]["nguyen_van"]
    assert "doc_id không theo quy tắc" in r[2]["loi"]


def test_tra_cuu_khong_kem_chu_va_nhan_mot_chuoi(may):
    r = json.loads(chinh(goi(may, "tra_cuu", ma_nut=f"{A}::D2", tai_ngay="2027-02-01", kem_chu=False)))["ket_qua"]
    assert len(r) == 1 and "ban_ghep" not in r[0] and r[0]["tinh_trang_nut"] == "có sửa đổi liên quan"


@pytest.mark.parametrize("doi_so,trong_loi", [
    ({"ma_nut": []}, "ma_nut"), ({"ma_nut": [f"{A}::D{i}" for i in range(40)]}, "quá 30 mục"),
    ({"ma_nut": [f"{A}::D1"], "kem_chu": "có"}, "`kem_chu`"), ({"ma_nut": [f"{A}::D1"], "chu": True}, "Tham số không có: chu"),
    ({"ma_nut": [f"{A}::D1", f"{A}::D2"], "trang": 1}, "`trang` chỉ dùng khi tra đúng một mã"),
    ({"ma_nut": [f"{A}::D1"], "trang": 1, "kem_chu": False}, "`trang` chỉ dùng"),
    ({"ma_nut": [f"{A}::D1"], "trang": 2}, "có 1 trang"), ({"ma_nut": [f"{A}::D1"], "trang": 0}, "`trang`"),
    ({"ma_nut": [f"{A}::D99"], "trang": 1}, "không có trong kho ngữ liệu"), ({"ma_nut": ["sai"], "trang": 1}, "mã nút phải có dạng")])
def test_tra_cuu_dau_vao_sai_la_loi_cong_cu_noi_ro(may, doi_so, trong_loi):
    assert trong_loi in loi(goi(may, "tra_cuu", tai_ngay=NGAY, **doi_so))


def test_tra_cuu_dang_bang_dung_bang_can_cu_cua_goi_ham(may, kho):
    """C2 (05/12/2026): dang="bang" trả đúng bảng của tra_cuu.bang_can_cu, không có chữ, cột Vai trò trống."""
    ma = [f"{A}::D2::K1", f"{A}::D99", "sai::D1"]
    kq = chinh(goi(may, "tra_cuu", ma_nut=ma, tai_ngay="2027-03-01", dang="bang"))
    bang = tra_cuu.bang_can_cu(tra_cuu.tra_nhieu(ma, "2027-03-01", kho.cay, kho.hang, kho.cac_the, HOM_NAY, False,
                                                 kho.rieng), kho.cay, kho.cac_the)
    assert kq.endswith(bang) and kq.startswith("Bảng căn cứ tại ngày 2027-03-01")
    assert "1. Bộ cấp giấy" not in kq and len(kq.split("\n")) == 1 + 2 + 3


@pytest.mark.parametrize("doi_so,trong_loi", [
    ({"dang": "chu"}, '`dang` chỉ nhận "json"'), ({"dang": "bang", "trang": 1}, "không dùng với dang")])
def test_tra_cuu_dang_sai_la_loi(may, doi_so, trong_loi):
    assert trong_loi in loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D1"], tai_ngay=NGAY, **doi_so))


def test_nut_dai_hon_tran_khong_bi_cat_ngam_va_doc_du_bang_trang(may, kho, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_CHU", 700)
    day_du = kho.cay.chu(f"{A}::D3")
    assert len(day_du) > 3 * 700
    r = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D3"], tai_ngay=NGAY)))["ket_qua"][0]
    bo = r["ban_ghep"]["nguyen_van_bi_luoc"]
    assert "nguyen_van" not in r["ban_ghep"] and bo["so_ky_tu"] == len(day_du) and bo["so_trang"] >= 4
    assert "trang=1" in bo["cach_doc"] and r["tinh_trang_nut"] == "nguyên văn"
    cac_trang = []
    for i in range(1, bo["so_trang"] + 1):
        t = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D3"], tai_ngay=NGAY, trang=i)))["ket_qua"][0]
        assert "ban_ghep" not in t and t["nguyen_van_trang"]["trang"] == i and t["tinh_trang_nut"] == "nguyên văn"
        assert t["nguyen_van_trang"]["so_trang"] == bo["so_trang"] and len(t["nguyen_van_trang"]["chu"]) <= 700
        cac_trang.append(t["nguyen_van_trang"]["chu"])
    assert "".join(cac_trang) == day_du
    assert "có " + str(bo["so_trang"]) + " trang" in loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D3"], tai_ngay=NGAY, trang=bo["so_trang"] + 1))


def test_het_cho_trong_luot_thi_nut_sau_ghi_ro_bi_luoc_va_nut_nho_van_co_chu(may, kho, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_CHU", len(kho.cay.chu(f"{A}::D1")) + len(kho.cay.chu(f"{C}::D5")) + 5)
    r = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D1", f"{A}::D2", f"{C}::D5"], tai_ngay=NGAY)))["ket_qua"]
    assert r[0]["ban_ghep"]["nguyen_van"] == kho.cay.chu(f"{A}::D1")
    bo = r[1]["ban_ghep"]["nguyen_van_bi_luoc"]
    assert "nguyen_van" not in r[1]["ban_ghep"] and bo["ly_do"].startswith("không còn chỗ") and bo["so_trang"] == 1 and bo["so_ky_tu"] == len(kho.cay.chu(f"{A}::D2"))
    assert r[1]["tinh_trang_nut"] == "nguyên văn" and r[1]["sua_doi_chua_hieu_luc"], "tình trạng vẫn đủ dù chữ bị lược"
    assert r[2]["ban_ghep"]["nguyen_van"] == kho.cay.chu(f"{C}::D5"), "nút nhỏ đứng sau vẫn vừa"


def test_chu_nut_sua_khong_vua_thi_ghi_ro_bi_luoc(may, kho, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_CHU", len(kho.cay.chu(f"{A}::D2::K1")) + 3)
    s = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2::K1"], tai_ngay="2027-06-01")))["ket_qua"][0]["ban_ghep"]
    assert s["nguyen_van"] == kho.cay.chu(f"{A}::D2::K1")
    sua = s["sua_doi_da_ap_dung"][0]
    assert "chu_nut_moi" not in sua and sua["chu_nut_moi_bi_luoc"]["so_ky_tu"] == len(kho.cay.chu(f"{B}::D1::K1"))
    assert f"{B}::D1::K1" in sua["chu_nut_moi_bi_luoc"]["cach_doc"]


@pytest.mark.parametrize("chu,co", [("", 5), ("abc", 5), ("a\nb\nc\n", 2), ("dòng một\ndòng hai dài hơn trang\nba", 6),
                                    ("x" * 23, 5), ("\n\n\n", 1), ("a\r\nb\rc", 3)])
def test_chia_trang_noi_lai_ra_dung_chu_ban_dau(chu, co):
    trang = mc.chia_trang(chu, co)
    assert "".join(trang) == chu and trang and all(len(t) <= co for t in trang) and all(trang[1:])


def test_tra_cuu_qua_tran_tong_thi_bao_loi_khong_cat(may, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_TONG", 200)
    assert "chia danh sách mã nút" in loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D1", f"{A}::D2"], tai_ngay=NGAY))


def test_thu_vien_khong_nap_duoc_tim_van_canh_bao_tra_thi_bao_loi(goc):
    may = mc.MayChu(mc.KhoSong(lambda: nap_gia(goc, thu_vien_hong="LoiThuVien: Không thấy thư viện"), lambda: 1, cho=0,
                               ngu=lambda s: None), hom_nay=lambda: HOM_NAY)
    kq = goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY)
    assert "⚠ Thư viện (thẻ văn bản, bảng sửa đổi) không nạp được" in kq["content"][0]["text"]
    assert tra_cuu.CHUA_DU in chinh(kq) and "Không tra được hiệu lực" in chinh(kq)
    chu = loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY))
    assert "thư viện" in chu and "KHÔNG phải «không tìm thấy»" in chu


def test_cong_cu_hong_bat_ngo_la_loi_cong_cu_khong_lam_chet_may_chu(may, monkeypatch):
    def hong(*a, **k):
        raise RuntimeError("chỉ mục vỡ")
    monkeypatch.setattr(tim_dieu.KhoTim, "tim_nhieu", hong)
    chu = loi(goi(may, "tim_dieu", cau_hoi=["x"], tai_ngay=NGAY))
    assert "RuntimeError: chỉ mục vỡ" in chu and "KHÔNG phải «không tìm thấy»" in chu
    assert hoi(may, "ping")["result"] == {}


def test_loi_bao_dai_duoc_rut_gon_co_ghi_ro(may):
    chu = loi(goi(may, "tra_cuu", ma_nut=[f"{A}::D1"], tai_ngay=NGAY, **{"x" * 20000: 1}))
    assert len(chu) < mc.TRAN_LOI + 200 and "đã rút gọn" in chu


# ------------------------------------------------------------------ dữ liệu sống

class BoDem:
    """Bộ nạp và dấu vết giả điều khiển được: đếm số lần nạp, đổi dấu vết, làm nạp hỏng."""

    def __init__(self, goc: Path):
        self.goc, self.dv, self.so_nap, self.hong, self.ngay_sua, self.khi_ngu = goc, 1, 0, "", "2027-01-01", None

    def nap(self):
        self.so_nap += 1
        if self.hong:
            raise json.JSONDecodeError(self.hong, "", 0)
        return nap_gia(self.goc, self.ngay_sua)

    def ngu(self, giay):
        if self.khi_ngu:
            self.khi_ngu()

    def kho_song(self, **kw):
        return mc.KhoSong(self.nap, lambda: self.dv, cho=0.3, ngu=self.ngu, dong_ho=lambda: datetime(2026, 11, 14, 9, 30), **kw)


def tinh_trang(kho_song, ngay="2026-12-01"):
    kho, canh_bao, thong_tin = kho_song.lay()
    return tra_cuu.tai_ngay(f"{A}::D2::K1", ngay, kho.cay, kho.hang, kho.cac_the, HOM_NAY)["tinh_trang_nut"], canh_bao


def test_du_lieu_khong_doi_thi_khong_nap_lai(goc):
    bd = BoDem(goc)
    ks = bd.kho_song()
    for _ in range(5):
        assert tinh_trang(ks) == ("nguyên văn", [])
    assert bd.so_nap == 1 and ks.luc_nap == "09:30:00 ngày 14/11/2026"
    assert ks.lay()[2] == {"ngay_tra_dung": "2026-11-07", "luc_nap": "09:30:00 ngày 14/11/2026"}


def test_dot_bien_du_lieu_doi_thi_nap_lai_va_ket_qua_doi(goc):
    """Bảng sửa đổi đổi ngày hiệu lực (như sau một phiếu nhập thư viện): lượt gọi kế phải thấy dữ liệu mới."""
    bd = BoDem(goc)
    ks = bd.kho_song()
    assert tinh_trang(ks) == ("nguyên văn", [])
    bd.ngay_sua = "2026-11-30"
    assert tinh_trang(ks) == ("nguyên văn", []), "dấu vết chưa đổi thì chưa nạp lại"
    bd.dv = 2
    assert tinh_trang(ks) == ("đã sửa đổi", []) and bd.so_nap == 2


def test_tep_dang_duoc_ghi_thi_giu_ban_cu_kem_canh_bao_roi_nap_lai_khi_dung_yen(goc):
    bd = BoDem(goc)
    ks = bd.kho_song()
    assert tinh_trang(ks) == ("nguyên văn", [])
    bd.ngay_sua, bd.dv = "2026-11-30", 2

    def dang_ghi():
        bd.dv += 1
    bd.khi_ngu = dang_ghi
    tt, cb = tinh_trang(ks)
    assert tt == "nguyên văn" and len(cb) == 1 and "đang được ghi" in cb[0] and "09:30:00" in cb[0]
    assert bd.so_nap == 1, "chưa đứng yên thì không đọc tệp (không cản lượt dựng)"
    bd.khi_ngu = None
    assert tinh_trang(ks) == ("đã sửa đổi", []) and bd.so_nap == 2


def test_nap_hong_thi_giu_ban_cu_va_khong_thu_lai_khi_dau_vet_chua_doi(goc):
    bd = BoDem(goc)
    ks = bd.kho_song()
    tinh_trang(ks)
    bd.hong, bd.dv = "tệp dở dang", 2
    for _ in range(3):
        tt, cb = tinh_trang(ks)
        assert tt == "nguyên văn" and "nạp hỏng — JSONDecodeError" in cb[0]
    assert bd.so_nap == 2, "cùng dấu vết hỏng thì không nạp lại mỗi lượt"
    ks.luc_hong -= mc.THU_LAI_SAU + 1  # quá hạn chờ: thử lại dù dấu vết chưa đổi (lỗi nhất thời)
    assert "nạp hỏng" in tinh_trang(ks)[1][0] and bd.so_nap == 3
    bd.hong = ""
    ks.luc_hong -= mc.THU_LAI_SAU + 1
    assert tinh_trang(ks) == ("nguyên văn", []) and bd.so_nap == 4, "hết lỗi nhất thời thì nạp được, cùng dấu vết"
    bd.so_nap, bd.hong, bd.dv = 1, "tệp dở dang", 5
    tinh_trang(ks)
    bd.hong, bd.ngay_sua, bd.dv = "", "2026-11-30", 3
    assert tinh_trang(ks) == ("đã sửa đổi", []) and bd.so_nap == 3


def test_tep_doi_trong_luc_nap_thi_khong_dung_ban_vua_nap(goc):
    bd = BoDem(goc)
    ks = bd.kho_song()
    tinh_trang(ks)
    nap_goc = bd.nap

    def nap_roi_doi():
        kq = nap_goc()
        bd.dv += 1
        return kq
    bd.ngay_sua, bd.dv, ks._nap = "2026-11-30", 2, nap_roi_doi
    tt, cb = tinh_trang(ks)
    assert tt == "nguyên văn" and "đổi trong lúc nạp" in cb[0]


def test_dot_bien_chua_co_ban_nao_ma_nap_hong_thi_bao_loi_khong_phai_khong_tim_thay(goc):
    """Lỗi S7 dạy: công cụ hỏng mà trông như «tra không ra» thì dễ kết luận nhầm «Chưa đủ cơ sở»."""
    bd = BoDem(goc)
    bd.hong = "đang dựng"
    may = mc.MayChu(bd.kho_song(), hom_nay=lambda: HOM_NAY)
    for ten, doi_so in (("tim_dieu", {"cau_hoi": ["giấy chứng nhận"]}), ("tra_cuu", {"ma_nut": [f"{A}::D2"]})):
        chu = loi(goi(may, ten, tai_ngay=NGAY, **doi_so))
        assert "Chưa nạp được dữ liệu tra cứu" in chu and "KHÔNG phải «không tìm thấy»" in chu
        assert "Không tìm thấy Điều nào" not in chu and "co_nut" not in chu
    bd.hong, bd.dv = "", 2
    assert "Điều 2. Cơ quan cấp giấy" in chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY))


def test_kho_tren_dia_thieu_van_ban_thi_giu_ban_cu_chua_co_ban_nao_thi_canh_bao_moi_luot(goc, tmp_path):
    thieu = ghi_goc_gia(tmp_path / "thieu", van_ban={A: VAN_BAN[A], B: VAN_BAN[B]})  # danh mục còn ghi C là đã có
    bd = BoDem(goc)
    ks = bd.kho_song()
    tinh_trang(ks)
    bd.goc, bd.dv = thieu, 2
    kho, cb, _ = ks.lay()
    assert kho.cay.co(f"{C}::D5") and "thiếu văn bản so với danh mục" in cb[0] and C in cb[0]
    moi = BoDem(thieu).kho_song()
    for _ in range(2):
        kho, cb, _ = moi.lay()
        assert not kho.cay.co(f"{C}::D5") and len(cb) == 1 and "THIẾU văn bản" in cb[0] and C in cb[0]
    may = mc.MayChu(BoDem(thieu).kho_song(), hom_nay=lambda: HOM_NAY)
    assert f"⚠ Kho ngữ liệu đang nạp THIẾU văn bản mà danh mục ghi là đã có: {C}" in \
        goi(may, "tra_cuu", ma_nut=[f"{C}::D5"], tai_ngay=NGAY)["content"][0]["text"]


def test_van_ban_co_nut_ma_danh_muc_chua_ghi_thi_canh_bao(tmp_path):
    dm = {"documents": [d for d in DANH_MUC["documents"] if d["doc_id"] != C]}
    ks = BoDem(ghi_goc_gia(tmp_path / "thua", danh_muc=dm)).kho_song()
    assert any("danh mục chưa ghi nhận" in c and C in c for c in ks.lay()[1])


def test_ma_cong_cu_doi_sau_khi_khoi_dong_thi_canh_bao(goc):
    trang_thai = {"ma": 1}
    ks = BoDem(goc).kho_song(dau_vet_ma=lambda: trang_thai["ma"])
    assert ks.lay()[1] == []
    trang_thai["ma"] = 2
    assert any("Mã của công cụ tra cứu đã đổi" in c for c in ks.lay()[1])


def test_dau_vet_doi_khi_sua_them_bot_tep_va_dung_yen_khi_khong_dung(goc):
    dv = mc.dau_vet_tep(goc)
    assert mc.dau_vet_tep(goc) == dv
    assert dv[0][0] == "thu-vien" and not dv[0][1].startswith("lỗi"), "cần thư viện của kho (THU_VIEN_VBPL)"
    ten = {Path(x[0]).name for x in dv[1:]}
    assert {f"{A}.json", "citations.json", "registry.json", "metadata.json", "tu_thong_dung.json", "ingest_rules.json",
            "sua-doi.yaml"} <= ten
    tep = goc / "data" / "documents" / f"{C}.json"
    tep.write_text(tep.read_text(encoding="utf-8") + " ", encoding="utf-8")
    dv2 = mc.dau_vet_tep(goc)
    assert dv2 != dv
    (goc / "data" / "documents" / "L5-2026-QH16.json").write_text("{}", encoding="utf-8")
    dv3 = mc.dau_vet_tep(goc)
    assert dv3 != dv2 and len(dv3) == len(dv2) + 1
    (goc / "data" / "citations" / "citations.json").rename(goc / "data" / "citations" / "citations.cu")
    dv4 = mc.dau_vet_tep(goc)
    assert dv4 != dv3 and any(x[0].endswith("citations.json") and x[1] is None for x in dv4[1:])


def test_thieu_thu_vien_thi_dau_vet_ghi_loi_de_nap_lai_khi_co(goc, monkeypatch, tmp_path):
    monkeypatch.setenv("THU_VIEN_VBPL", str(tmp_path / "khong-co"))
    dv = mc.dau_vet_tep(goc)
    assert dv[0][1].startswith("lỗi: LoiThuVien")
    monkeypatch.delenv("THU_VIEN_VBPL")
    assert mc.dau_vet_tep(goc) != dv


def test_nap_truoc_chay_nen_mot_lan_va_luot_goi_cho_nap_xong(goc):
    bd = BoDem(goc)
    may = mc.MayChu(bd.kho_song(), hom_nay=lambda: HOM_NAY, nap_truoc=True)
    hoi(may, "initialize", {"protocolVersion": mc.GIAO_THUC[0]})
    may.xu_ly_dong(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
    assert "Điều 2. Cơ quan cấp giấy" in chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY))
    for t in threading.enumerate():
        if t.name == "nap-truoc":
            t.join(30)
    assert bd.so_nap == 1


def test_ghi_chu_may_chu_neu_ban_du_lieu_va_ngay_dung_dan_chieu(may):
    ghi_chu = goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận"], tai_ngay=NGAY)["content"][0]["text"]
    assert ghi_chu.startswith("Ghi chú của máy chủ:\nDữ liệu nạp lúc ") and "ngày dựng 2026-11-07" in ghi_chu and "⚠" not in ghi_chu


# ------------------------------------------------------------------ máy chủ thật chạy qua ống (dữ liệu thật)

def moi_truong(ep_bang_ma: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    if ep_bang_ma:
        env["PYTHONIOENCODING"] = ep_bang_ma
    return env


class Khach:
    """Máy khách thử: chạy scripts/may_chu_mcp.py làm tiến trình con, mỗi thông điệp một dòng qua ống (như Claude Code)."""

    def __init__(self, thu_muc: Path, lenh: list[str] | None = None, ep_bang_ma: str | None = None):
        self.cwd = thu_muc / "cwd"
        self.cwd.mkdir(parents=True)
        self.tep_loi = thu_muc / "dau-ra-loi.log"
        self._loi = open(self.tep_loi, "wb")
        self.p = subprocess.Popen(lenh or [sys.executable, "-B", str(SCRIPTS / "may_chu_mcp.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=self._loi, env=moi_truong(ep_bang_ma), cwd=self.cwd)
        self.dong: list[bytes] = []
        self._hang: queue.Queue = queue.Queue()
        self._so = 0
        threading.Thread(target=self._doc, daemon=True).start()

    def _doc(self) -> None:
        for d in self.p.stdout:
            self._hang.put(d)
        self._hang.put(None)

    def gui(self, td: dict) -> None:
        self.p.stdin.write(json.dumps(td, ensure_ascii=False).encode("utf-8") + b"\n")
        self.p.stdin.flush()

    def nhan(self, cho: float = 180) -> dict:
        d = self._hang.get(timeout=cho)
        assert d is not None, "máy chủ đã thoát: " + self.nhat_ky()[-1500:]
        self.dong.append(d)
        return json.loads(d.decode("utf-8"))

    def hoi(self, phuong_thuc: str, tham_so: dict | None = None, ma=None) -> dict:
        self._so += 1
        ma = self._so if ma is None else ma
        td = {"jsonrpc": "2.0", "id": ma, "method": phuong_thuc}
        if tham_so is not None:
            td["params"] = tham_so
        self.gui(td)
        tl = self.nhan()
        assert tl["id"] == ma, tl
        return tl

    def goi(self, ten: str, **doi_so) -> dict:
        return self.hoi("tools/call", {"name": ten, "arguments": doi_so})["result"]

    def bat_tay(self) -> dict:
        """Đúng trình tự của máy khách hai đời giao thức: thăm dò bản mới, bị từ chối, lùi về initialize."""
        assert self.hoi("server/discover", {}, ma="discover-1")["error"]["code"] == -32601
        kq = self.hoi("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                     "clientInfo": {"name": "khach-thu", "version": "0"}})["result"]
        self.gui({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return kq

    def nhat_ky(self) -> str:
        if not self._loi.closed:
            self._loi.flush()
        return self.tep_loi.read_text(encoding="utf-8", errors="replace")

    def dong_lai(self) -> int:
        if self.p.poll() is None:
            self.p.stdin.close()
        try:
            return self.p.wait(timeout=60)
        finally:
            if self.p.poll() is None:
                self.p.kill()
            self._loi.close()


@pytest.fixture(scope="module")
def kho_that():
    k = tim_dieu.nap()
    assert not k.loi_hieu_luc, k.loi_hieu_luc
    return k


@pytest.fixture(scope="module")
def khach(tmp_path_factory):
    k = Khach(tmp_path_factory.mktemp("may-chu-that"))
    assert k.bat_tay()["protocolVersion"] == "2025-11-25"
    yield k
    k.dong_lai()


# E-N2-09 (kiểm toán 08, Gemini, 06/12/2026): câu có json một lượt quá trần được đọc đủ bằng `trang`=1…n, ghép lại so
# ngang hàng đủ Điều (không hạ `so`). Ghim đúng các câu được quá trần (đo 06/12/2026, 39 văn bản, 62 câu của 5 bộ).
QUA_TRAN_BO_KIEM = ["Bên em có nhà xưởng trên đất thuê của Nhà nước, trả tiền thuê hằng năm. Giờ muốn bán cả xưởng lẫn "
                    "quyền thuê cho đối tác thì cần đủ những điều kiện gì?",
                    "Theo Luật Đất đai 2024, doanh nghiệp đang thuê đất trả tiền hằng năm muốn chuyển sang trả một lần "
                    "thì có được không, giá đất tính tại lúc nào?"]
TRAN_THAT = mc.TRAN_TONG
# E-N3-04 (kiểm toán 16): đầu vào sinh tự động có json một lượt quá trần, đo 06/12/2026 sau N3 (47 văn bản).
QUA_TRAN_GHEP_SINH = [  # ghép đủ trang 1…n được
    ["Điều 140. Cấp Giấy chứng nhận quyền sử dụng đất, quyền sở hữu tài sản gắn liền với đất cho hộ gia đình, cá nhân "
     "đang sử dụng đất được giao không đúng thẩm quyền", "2025-03-01"],
    ["Điều 13. Tính tiền sử dụng đất khi điều chỉnh quyết định giao đất quy định tại điểm c khoản 3 Điều 155 Luật Đất "
     "đai, cấp đổi Giấy chứng nhận theo quy định tại khoản 6 Điều 135 Luật Đất đai", "2027-06-01"],
    ["Điều 6. Tính tiền sử dụng đất đối với hộ gia đình, cá nhân khi chuyển mục đích sử dụng đất từ đất vườn, ao, đất "
     "nông nghiệp sang đất ở quy định tại điểm c khoản 2 Điều 10 Nghị quyết số 254/2025/QH15", "2027-06-01"],
    ["hợp đất thu hồi, chuyển giao cho địa phương để thực", "2024-07-15"],
    ["tiền đất thì phải làm gì", "2026-11-13"],
    ["Trường hợp có sổ có được không?", "2024-07-15"],
    ["hỏi về ra sổ và hồ sơ", "2024-07-15"],
    ["đấu giá đất thì phải làm gì", "2027-06-01"],
    ["Trường hợp cắm sổ có được không?", "2027-06-01"],
    ["tie\u0302\u0300n \u0111a\u0302\u0301t thi\u0300 pha\u0309i la\u0300m gi\u0300", "2024-07-15"],  # chữ tổ hợp (NFD) như đầu vào sinh
    ["ĐIỀU 140. CẤP GIẤY CHỨNG NHẬN QUYỀN SỬ DỤNG ĐẤT, QUYỀN SỞ HỮU TÀI SẢN GẮN LIỀN VỚI ĐẤT CHO HỘ GIA ĐÌNH, CÁ NHÂN "
     "ĐANG SỬ DỤNG ĐẤT ĐƯỢC GIAO KHÔNG ĐÚNG THẨM QUYỀN", "2024-07-15"],
]
QUA_TRAN_MOT_MINH_SINH = [["Điều", "2026-11-13"]]  # có Điều 1 NĐ 102/2024 dài hơn trần — chỉ đọc được dạng chữ


def doc_json_du_trang(goi_ham, cau: list[str], ngay: str, qua_tran: list | None = None) -> dict:
    """Gọi tim_dieu dạng json; quá trần thì kiểm đúng lỗi (không cắt bớt, có gợi ý `trang`) rồi ghép đủ trang 1…n.
    Trả {"loi": chữ lỗi} hoặc {"kq": json đã ghép}."""
    kq = goi_ham(cau_hoi=cau, tai_ngay=ngay, dang="json")
    if not kq["isError"]:
        chu = chinh(kq)
        assert len(chu) <= TRAN_THAT, len(chu)
        return {"kq": json.loads(chu)}
    chu = kq["content"][0]["text"]
    if "quá trần" not in chu:
        return {"loi": chu}
    m = re.match(r"LỖI: Kết quả dài (\d+) ký tự, quá trần (\d+) ", chu)
    assert m and int(m.group(1)) > TRAN_THAT and int(m.group(2)) == TRAN_THAT, chu
    assert "không cắt bớt" in chu and "`trang`=1…n" in chu, chu
    if qua_tran is not None:
        qua_tran.append(cau[0])
    dau = json.loads(chinh(goi_ham(cau_hoi=cau, tai_ngay=ngay, dang="json", trang=1)))
    n, ket = dau["trang"]["so_trang"], list(dau["ket_qua"])
    assert n >= 2 and dau["trang"]["tu"] == 1
    chung = {k: v for k, v in dau.items() if k not in ("ket_qua", "trang")}
    for i in range(2, n + 1):
        chu_i = chinh(goi_ham(cau_hoi=cau, tai_ngay=ngay, dang="json", trang=i))
        assert len(chu_i) <= TRAN_THAT, (i, len(chu_i))
        t = json.loads(chu_i)
        assert t["trang"]["trang"] == i and t["trang"]["tu"] == len(ket) + 1, t["trang"]
        assert {k: v for k, v in t.items() if k not in ("ket_qua", "trang")} == chung
        ket += t["ket_qua"]
    assert len(ket) == dau["trang"]["so_ket_qua"], (len(ket), dau["trang"])
    dau.pop("trang")
    dau["ket_qua"] = ket
    assert len(json.dumps(dau, ensure_ascii=False, separators=(",", ":"))) == int(m.group(1)), "ghép trang thiếu, thừa"
    return {"kq": dau}


def rut_gon_mcp(khach: Khach, cau: str, ngay: str, qua_tran: list | None = None) -> dict:
    d = doc_json_du_trang(lambda **a: khach.goi("tim_dieu", **a), [cau], ngay, qua_tran)
    if "loi" in d:
        chu = d["loi"]
        assert chu.startswith("LỖI: Không tìm được: ") and chu.endswith("."), chu
        return {"loi": chu[len("LỖI: Không tìm được: "):-1]}
    k = d["kq"]
    return {"ket_qua": [{"ma": r["ma"], "ly_do_chon": r["ly_do_chon"], "diem": r["diem"], "diem_tho": r["diem_tho"],
                         "tinh_trang_van_ban": r["tinh_trang_van_ban"], "tinh_trang_dieu": r["tinh_trang_dieu"],
                         "nut_chi_dinh": r["nut_chi_dinh"]} for r in k["ket_qua"]],
            "tu_tim": k["tu_tim"], "tu_thong_dung_them": k["tu_thong_dung_them"],
            "van_ban_nhan_ra": k["van_ban_nhan_ra"], "canh_bao": k["canh_bao"], "cac_ma": tim_dieu.KhoTim.cac_ma(None, k)}


@pytest.mark.parametrize("cau, dich", HOI_DOAN)
def test_tim_va_tra_nguyen_van_doan_qua_may_chu(khach, kho_that, cau, dich):
    kq = rut_gon_mcp(khach, cau, NGAY)
    assert dich in [r["ma"] for r in kq["ket_qua"][:10]]
    assert kq == rut_gon_py(kho_that, cau, NGAY)
    tra = json.loads(chinh(khach.goi("tra_cuu", ma_nut=[dich], tai_ngay=NGAY)))
    assert tra["ket_qua"][0]["ban_ghep"]["nguyen_van"] == kho_that.cay.chu(dich)


def test_ngang_hang_62_cau_cua_5_bo_qua_may_chu(khach, kho_that):
    cau = hoi_bo_kiem()
    assert len(cau) == 62
    py = [rut_gon_py(kho_that, c, n) for c, n in cau]
    qua_tran: list[str] = []
    lech = so_sanh(cau, py, [rut_gon_mcp(khach, c, n, qua_tran) for c, n in cau])
    assert not lech, f"{len(lech)} lệch:\n" + "\n".join(lech[:10])
    assert sum(len(x["ket_qua"]) for x in py) > 500
    assert qua_tran == QUA_TRAN_BO_KIEM, qua_tran  # E-N2-09: câu mới phình quá trần phải dừng để xét


def test_ngang_hang_12_cau_bo_sau_ngay_rieng_qua_may_chu(khach, kho_that):
    """Bộ sáu qua máy chủ, tại ngày hỏi riêng từng câu. Đo 25/11/2026: một câu cho kết quả dạng json dài hơn trần một
    lượt (48.717 > 40.000 ký tự) — máy chủ trả lỗi quá trần (không cắt bớt Điều) như thiết kế K4; câu đó phải chạy
    được ở dạng chữ (mặc định) và Python cũng cho kết quả dài. Từ E-N3-04 cả 12 câu so json đủ trường (ghép trang)."""
    cau = hoi_bo_sau()
    assert len(cau) == 12 and len({n for _, n in cau}) >= 4
    # E-N3-04: sau N3 (Luật 61/2020 vào kho) 3 câu Q01, Q07, Q10 quá trần một lượt (đo 06/12/2026: 53.040, 43.563,
    # 56.254 ký tự); cả 12 câu so json đủ trường, câu quá trần ghép đủ trang 1…n (doc_json_du_trang). Ghim theo mã câu
    # (kiểm toán 16): câu khác phình quá trần hoặc câu ghim hết quá trần → dừng để xét.
    ma_cua = {q["hoi"]: q["ma"] for q in json.loads((ROOT / "tests" / "cau_hoi_kiem" / "bo-sau.json").read_text(
        encoding="utf-8"))}
    qua_tran: list = []
    py = [rut_gon_py(kho_that, c, n) for c, n in cau]
    lech = so_sanh(cau, py, [rut_gon_mcp(khach, c, n, qua_tran) for c, n in cau])
    assert [ma_cua[c] for c in qua_tran] == ["Q01", "Q07", "Q10"], qua_tran
    assert not lech, f"{len(lech)} lệch:" + chr(10) + chr(10).join(lech[:10])
    assert sum(len(x["ket_qua"]) for x in py) > 50


def test_ngang_hang_dau_vao_sinh_tu_dong_qua_may_chu(khach, kho_that):
    cau = hoi_sinh(kho_that)
    assert len(cau) >= 300
    py = [rut_gon_py(kho_that, c, n) for c, n in cau]
    # E-P080-02, E-N3-04 (kiểm toán 16): câu có kết quả json quá trần một lượt → ghép đủ trang 1…n, so json đủ trường
    # (doc_json_du_trang). Chỉ câu có một Điều tự nó đã quá trần (máy chủ báo «một mình đã quá trần», không chia trang
    # được) mới so dạng chữ với tim_dieu.in_chu của gọi trực tiếp. Ghim cả hai danh sách (đo 06/12/2026).
    mcp, ghep, mot_minh = [], [], []
    for (c, n), x in zip(cau, py):
        kq = khach.goi("tim_dieu", cau_hoi=[c], tai_ngay=n, dang="json")
        if kq["isError"] and "quá trần" in kq["content"][0]["text"]:
            t1 = khach.goi("tim_dieu", cau_hoi=[c], tai_ngay=n, dang="json", trang=1)
            if t1["isError"]:
                assert "một mình đã quá trần" in t1["content"][0]["text"], t1["content"][0]["text"][:300]
                truc_tiep = kho_that.tim_nhieu([c], date.fromisoformat(n))
                assert len(json.dumps(truc_tiep, ensure_ascii=False, separators=(",", ":"))) > mc.TRAN_TONG, c
                assert chinh(khach.goi("tim_dieu", cau_hoi=[c], tai_ngay=n)) == tim_dieu.in_chu(truc_tiep), c
                mot_minh.append([c, n])
                mcp.append(x)
                continue
            ghep.append([c, n])
        mcp.append(rut_gon_mcp(khach, c, n))
    assert mot_minh == QUA_TRAN_MOT_MINH_SINH, mot_minh
    assert ghep == QUA_TRAN_GHEP_SINH, ghep
    lech = so_sanh(cau, py, mcp)
    assert not lech, f"{len(lech)} lệch:\n" + "\n".join(lech[:10])
    assert any("loi" in x for x in py) and any(x.get("canh_bao") for x in py)
    assert any(r["ly_do_chon"] == tim_dieu.LY_DO_CHI_DINH for x in py if "ket_qua" in x for r in x["ket_qua"])


def test_ngang_hang_nhieu_cach_hoi_dang_chu_va_json_qua_may_chu(khach, kho_that):
    bo = [(["Nhà đang cầm ngân hàng có bán được không?", "thế chấp nhà ở", "điều kiện nhà ở tham gia giao dịch"], "2026-11-12"),
          (["Điều 251 Luật Đất đai", "hiệu lực thi hành Luật Đất đai", "bắt đầu áp dụng"], "2024-08-01"),
          (["Xin chủ trương đầu tư thì cơ quan nào có thẩm quyền quyết?"], "2027-06-01")]
    # E-N2-06: từ đợt N2 (39 văn bản) kết quả json của câu nhiều cách hỏi có thể quá trần một lượt — máy chủ trả lỗi
    # «quá trần» (đúng thiết kế K4, như E-P080-02): khi đó đòi kết quả gọi thẳng thật sự dài hơn trần; dạng chữ luôn so
    # ngang hàng; ít nhất một câu vẫn so json đủ trường.
    so_json, qua_tran = 0, []
    for cau, ngay in bo:
        truc_tiep = kho_that.tim_nhieu(cau, date.fromisoformat(ngay))
        assert chinh(khach.goi("tim_dieu", cau_hoi=cau, tai_ngay=ngay)) == tim_dieu.in_chu(truc_tiep)
        kq = khach.goi("tim_dieu", cau_hoi=cau, tai_ngay=ngay, dang="json")
        if kq["isError"] and "quá trần" in kq["content"][0]["text"]:
            # Kiểm toán 05: đúng loại lỗi, đúng thông báo (không cắt cụt), đo đúng cách máy chủ tuần tự hóa
            dai = len(json.dumps(truc_tiep, ensure_ascii=False, separators=(",", ":")))
            assert dai > mc.TRAN_TONG, cau
            assert f"Kết quả dài {dai} ký tự, quá trần {mc.TRAN_TONG}" in kq["content"][0]["text"]
            assert "không cắt bớt" in kq["content"][0]["text"]
            # Kiểm toán 05 (Gemini): ghim đúng các câu được quá trần (đo 06/12/2026: chỉ câu «Nhà đang cầm ngân hàng…»); gọi
            # lại với `so` nhỏ (gợi ý của chính thông báo lỗi) để vẫn so json đủ trường cho câu đó
            qua_tran.append(cau[0])
            nho = khach.goi("tim_dieu", cau_hoi=cau, tai_ngay=ngay, dang="json", so=3)
            assert not nho["isError"], nho["content"][0]["text"][:300]
            assert json.loads(chinh(nho)) == json.loads(json.dumps(
                kho_that.tim_nhieu(cau, date.fromisoformat(ngay), so=3), ensure_ascii=False))
            continue  # giới hạn có chủ đích, không tính là so json đạt
        assert json.loads(chinh(kq)) == json.loads(json.dumps(truc_tiep, ensure_ascii=False))
        so_json += 1
    # E-N3-04: sau N3 (đo 06/12/2026) câu quá trần là «Điều 251 Luật Đất đai…» (ngày 01/8/2024), câu «Nhà đang cầm…» hết quá trần
    assert qua_tran == ["Điều 251 Luật Đất đai"], qua_tran
    assert so_json == 2


class KhoQuaMayChu:
    """Đường đo của do_dieu_dich đi qua máy chủ MCP thay cho gọi hàm."""
    loi_hieu_luc = ""

    def __init__(self, khach: Khach):
        self.khach = khach
        self.qua_tran: list[str] = []

    def tim(self, cau, ngay, hom_nay=None):
        d = doc_json_du_trang(lambda **a: self.khach.goi("tim_dieu", **a), [cau], ngay.isoformat(), self.qua_tran)
        assert "kq" in d, d
        return d["kq"]

    def cac_ma(self, kq):
        return tim_dieu.KhoTim.cac_ma(None, kq)


def du_dich(cau):
    return {q["ma"]: list(q["dich"]) for q in cau}


def test_ngang_hang_dieu_dich_lot_cua_5_bo_qua_may_chu_bang_goi_ham(khach, kho_that):
    """Thước đo B8 (Điều đích lọt, kể phần mở rộng) qua máy chủ phải bằng đúng số của tim_dieu.py, từng bộ, từng Điều thiếu."""
    kqm = KhoQuaMayChu(khach)
    qua = dd.kiem(ROOT, kho_tim=kqm, tro_ly=du_dich)
    thang = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    assert qua["khoa_khop"] and thang["dat"] and qua["dat"], qua["loi"]
    assert set(kqm.qua_tran) <= set(QUA_TRAN_BO_KIEM) and kqm.qua_tran, kqm.qua_tran  # E-N2-09
    assert len(qua["bo"]) >= 5
    for ten in thang["bo"]:
        assert qua["bo"][ten]["tim_dieu"] == thang["bo"][ten]["tim_dieu"], ten
    assert sum(b["tim_dieu"]["tong"] for b in qua["bo"].values()) >= 84


def test_dot_bien_may_chu_bo_phan_mo_rong_thi_thuoc_do_dieu_dich_tut(kho_that):
    """Đột biến: máy chủ cắt phần mở rộng (sửa đổi, dẫn chiếu) cho gọn → số Điều đích lọt phải tụt — phép đo ngang hàng
    ở trên bắt được."""
    class KhoCat(KhoQuaMayChu):
        def __init__(self):
            self.may = mc.MayChu(mc.KhoSong(lambda: (kho_that, {}), lambda: 1, cho=0, ngu=lambda s: None))

        def tim(self, cau, ngay, hom_nay=None):
            k = doc_json_du_trang(lambda **a: goi(self.may, "tim_dieu", **a), [cau], ngay.isoformat())["kq"]
            for r in k["ket_qua"]:
                r["sua_doi"], r["dan_chieu_di"], r["duoc_dan_chieu_tu"] = [], [], []
            return k
    cat = dd.kiem(ROOT, kho_tim=KhoCat(), tro_ly=du_dich)
    thang = dd.kiem(ROOT, kho_tim=kho_that, tro_ly=du_dich)
    assert sum(b["tim_dieu"]["lot"] for b in cat["bo"].values()) < sum(b["tim_dieu"]["lot"] for b in thang["bo"].values())


def test_tra_cuu_nhieu_nut_that_qua_may_chu_bang_goi_ham(khach, kho_that):
    ma = ["L31-2024-QH15::D252", "L31-2024-QH15::D252::K1", "L31-2024-QH15::D79::K1", "L143-2025-QH15::D34",
          "ND96-2026-CP::D5", "L31-2024-QH15::D9999", "L999-2020-QH14::D1", "khong-co-hai-cham"]
    for ngay in ("2024-07-31", "2026-11-14"):
        truc_tiep = tra_cuu.tra_nhieu(ma, ngay, kho_that.cay, kho_that.hang, kho_that.cac_the, None, True)
        kq = json.loads(chinh(khach.goi("tra_cuu", ma_nut=ma, tai_ngay=ngay)))
        assert kq == {"ngay": ngay, "ket_qua": json.loads(json.dumps(truc_tiep, ensure_ascii=False))}
    assert kq["ket_qua"][1]["tinh_trang_nut"] == "đã sửa đổi" and "Điều 252" in kq["ket_qua"][0]["ban_ghep"]["nguyen_van"]
    assert kq["ket_qua"][5]["co_nut"] is False and kq["ket_qua"][6]["tinh_trang_nut"] == tra_cuu.CHUA_DU
    assert "mã nút phải có dạng" in kq["ket_qua"][7]["loi"]


def test_phu_luc_dai_nhat_doc_du_tung_trang_qua_may_chu(khach, kho_that):
    ma = "TT55-2026-BTC::PL-I"
    day_du = kho_that.cay.chu(ma, True)
    assert len(day_du) > 5 * mc.TRAN_CHU
    r = json.loads(chinh(khach.goi("tra_cuu", ma_nut=[ma], tai_ngay="2026-11-14")))["ket_qua"][0]
    bo = r["ban_ghep"]["nguyen_van_bi_luoc"]
    assert bo["so_ky_tu"] == len(day_du) and bo["nut_con"] and "nguyen_van" not in r["ban_ghep"]
    trang = []
    for i in range(1, bo["so_trang"] + 1):
        kq = khach.goi("tra_cuu", ma_nut=[ma], tai_ngay="2026-11-14", trang=i)
        assert len(chinh(kq)) <= mc.TRAN_TONG
        trang.append(json.loads(chinh(kq))["ket_qua"][0]["nguyen_van_trang"]["chu"])
    assert "".join(trang) == day_du


def test_khong_nut_nao_cua_kho_that_bi_cat_ngam_hay_vuot_tran(kho_that):
    """MỌI Điều, Phụ lục, Chương, Mục của kho ngữ liệu: hoặc đủ nguyên văn, hoặc mục bi_luoc ghi đúng số ký tự; kết quả
    không quá trần."""
    ma = sorted(m for m, n in kho_that.cay.nut.items() if n.get("type") in ("ARTICLE", "APPENDIX", "CHAPTER", "SECTION"))
    assert len(ma) > 1400
    du = luoc = 0
    nhieu_hang: list[str] = []
    for m in ma:
        chu = mc.cong_cu_tra_cuu(kho_that, {"ma_nut": [m], "tai_ngay": "2026-11-14"}, HOM_NAY)
        assert len(chu) <= mc.TRAN_TONG, m
        bg = json.loads(chu)["ket_qua"][0]["ban_ghep"]
        day_du = kho_that.cay.chu(m, True)
        if "nguyen_van" in bg:
            assert bg["nguyen_van"] == day_du and "nguyen_van_bi_luoc" not in bg, m
            du += 1
        else:
            assert bg["nguyen_van_bi_luoc"]["so_ky_tu"] == len(day_du), m
            so_trang = bg["nguyen_van_bi_luoc"]["so_trang"]
            assert so_trang == len(mc.chia_trang(day_du)), m
            if len(day_du) <= mc.TRAN_CHU:  # chữ vừa một trang nhưng hàng sửa đổi nhiều: đọc chữ bằng trang 1
                nhieu_hang.append(m)
            cac_trang = [mc.cong_cu_tra_cuu(kho_that, {"ma_nut": [m], "tai_ngay": "2026-11-14", "trang": i}, HOM_NAY)
                         for i in range(1, so_trang + 1)]
            assert all(len(t) <= mc.TRAN_TONG for t in cac_trang), m
            assert "".join(json.loads(t)["ket_qua"][0]["nguyen_van_trang"]["chu"] for t in cac_trang) == day_du, m
            luoc += 1
    assert du > 1300 and luoc >= 5 and nhieu_hang, "kho thật có nút nhiều hàng sửa đổi (Luật 58/2024): nhánh này phải chạy"


NUT_NHIEU_HANG_CON = "ND31-2021-CP::CH-IV"  # Chương IV NĐ 31/2021: hàng trăm hàng của NĐ 239/2025 ở nút con (PĐX-2026-071)


def _loi_luoc_hang_nut_con(kho, ma: str) -> list[str]:
    """So kết quả máy chủ (đã lược) với kết quả đủ của tra_cuu: mọi hàng nút con bị bỏ phải được đếm đúng ở
    `hang_nut_con_bi_luoc`, hàng của chính nút và tình trạng giữ nguyên, nút con tra riêng thì đủ hàng."""
    ngay = date(2026, 11, 14)
    du = tra_cuu.tra_nhieu([ma], ngay, kho.cay, kho.hang, kho.cac_the, HOM_NAY, True, kho.rieng)[0]
    chu = mc.cong_cu_tra_cuu(kho, {"ma_nut": [ma], "tai_ngay": "2026-11-14"}, HOM_NAY)
    r = json.loads(chu)["ket_qua"][0]
    loi = []
    if len(chu) > mc.TRAN_TONG:
        loi.append("quá trần")
    hang_con = [h for h in du["chi_tiet_hang"] if h["nut"] != ma]
    hang_chinh = [h for h in du["chi_tiet_hang"] if h["nut"] == ma]
    if r["tinh_trang_nut"] != du["tinh_trang_nut"]:
        loi.append("tình trạng nút đổi")
    if [h for h in r["chi_tiet_hang"] if h["nut"] == ma] != hang_chinh:
        loi.append("hàng của chính nút đổi")
    con_lai = [h for h in r["chi_tiet_hang"] if h["nut"] != ma]
    m = r.get("hang_nut_con_bi_luoc")
    if m is None:
        if len(con_lai) != len(hang_con):
            loi.append("bỏ hàng nút con mà không ghi mục hang_nut_con_bi_luoc")
        return loi
    if m["so_hang"] + len(con_lai) != len(hang_con) or sum(x["so_hang"] for x in m["theo_nut_con"]) != m["so_hang"]:
        loi.append("số hàng ghi ở hang_nut_con_bi_luoc không khớp số hàng bị bỏ")
    for x in m["theo_nut_con"]:
        rc = json.loads(mc.cong_cu_tra_cuu(kho, {"ma_nut": [x["nut"]], "tai_ngay": "2026-11-14"}, HOM_NAY))["ket_qua"][0]
        if "hang_nut_con_bi_luoc" in rc or len(rc["chi_tiet_hang"]) != x["so_hang"]:
            loi.append(f"nút con {x['nut']} tra riêng không đủ {x['so_hang']} hàng")
    return loi


def test_nut_lon_nhieu_hang_nut_con_vua_tran_va_ghi_ro_hang_bi_luoc(kho_that):
    """Nút lớn có hàng trăm hàng sửa đổi ở nút con: lượt tra vừa trần, hàng nút con được thay bằng mục ghi rõ số hàng
    theo từng nút con, và tra từng nút con thì đọc đủ — không cắt ngầm."""
    r = json.loads(mc.cong_cu_tra_cuu(kho_that, {"ma_nut": [NUT_NHIEU_HANG_CON], "tai_ngay": "2026-11-14"}, HOM_NAY))
    assert "hang_nut_con_bi_luoc" in r["ket_qua"][0], "nhánh lược hàng nút con phải chạy trên kho thật"
    assert _loi_luoc_hang_nut_con(kho_that, NUT_NHIEU_HANG_CON) == []


def test_dot_bien_bo_buoc_luoc_hang_nut_con_thi_qua_tran_va_bao_loi(kho_that, monkeypatch):
    monkeypatch.setattr(mc, "_luoc_hang_nut_con", lambda ket_qua, cay: None)
    with pytest.raises(mc.LoiCongCu, match="quá trần"):
        mc.cong_cu_tra_cuu(kho_that, {"ma_nut": [NUT_NHIEU_HANG_CON], "tai_ngay": "2026-11-14"}, HOM_NAY)


def test_dot_bien_luoc_hang_nut_con_ma_khong_ghi_muc_thi_bi_bat(kho_that, monkeypatch):
    goc_ham = mc._luoc_hang_nut_con

    def cat_ngam(ket_qua, cay):
        goc_ham(ket_qua, cay)
        for r in ket_qua:
            r.pop("hang_nut_con_bi_luoc", None)
    monkeypatch.setattr(mc, "_luoc_hang_nut_con", cat_ngam)
    assert "bỏ hàng nút con mà không ghi mục hang_nut_con_bi_luoc" in _loi_luoc_hang_nut_con(kho_that, NUT_NHIEU_HANG_CON)


def test_luot_tra_nhieu_dieu_that_khong_vuot_tran_va_ghi_ro_phan_luoc(kho_that):
    rd = random.Random(20261114)
    dieu = sorted(m for m, n in kho_that.cay.nut.items() if n.get("type") == "ARTICLE")
    co_luoc = 0
    for _ in range(40):
        ma = rd.sample(dieu, 12)
        chu = mc.cong_cu_tra_cuu(kho_that, {"ma_nut": ma, "tai_ngay": "2026-11-14"}, HOM_NAY)
        assert len(chu) <= mc.TRAN_TONG
        kq = json.loads(chu)["ket_qua"]
        assert [r["nut"] for r in kq] == ma
        tong = 0
        for r in kq:
            bg = r["ban_ghep"]
            if "nguyen_van" in bg:
                assert bg["nguyen_van"] == kho_that.cay.chu(r["nut"], True)
                tong += len(bg["nguyen_van"])
            else:
                assert bg["nguyen_van_bi_luoc"]["so_ky_tu"] == len(kho_that.cay.chu(r["nut"], True))
                co_luoc += 1
        assert tong <= mc.TRAN_CHU
    assert co_luoc > 0, "bộ thử phải có lượt chạm trần"


@pytest.mark.parametrize("ep_bang_ma", [None, "cp1252"], ids=["bo-bien-utf8", "ep-cp1252"])
def test_chu_viet_va_ngoac_kep_qua_ong_dung_khi_may_khong_dat_utf8(tmp_path, ep_bang_ma):
    """Lỗi S7: thiếu PYTHONUTF8 hoặc ép cp1252 thì công cụ dòng lệnh từng hỏng 'charmap'. Máy chủ đọc, ghi byte UTF-8."""
    k = Khach(tmp_path, ep_bang_ma=ep_bang_ma)
    try:
        assert "tai_ngay" in k.bat_tay()["instructions"]
        cau = 'Hợp đồng "chuyển nhượng" quyền sử dụng đất — phải công chứng không? “đặt cọc” \\ thì sao'
        kq = k.goi("tim_dieu", cau_hoi=[cau], tai_ngay="2026-11-14")
        assert chinh(kq).startswith(f"Câu hỏi: {cau}\n") and "charmap" not in chinh(kq)
        r = json.loads(chinh(k.goi("tra_cuu", ma_nut=["L31-2024-QH15::D252"], tai_ngay="2026-11-14")))["ket_qua"][0]
        assert "Điều 252" in r["ban_ghep"]["nguyen_van"] and r["tinh_trang_van_ban"] == "còn hiệu lực"
        assert "tai_ngay" in loi(k.goi("tim_dieu", cau_hoi=[cau]))
        assert all(b"\r" not in d and d.endswith(b"\n") and d.count(b"\n") == 1 for d in k.dong)
        assert k.dong_lai() == 0, "hết đầu vào thì thoát 0"
        assert list(k.cwd.iterdir()) == [], "máy chủ không ghi tệp"
        assert "khởi động vbpl" in k.nhat_ky()
    finally:
        k.dong_lai()


def test_dot_bien_lenh_in_lac_khong_lam_ban_dau_ra_giao_thuc(tmp_path):
    """Đột biến: một hàm lõi in thẳng ra màn hình (như `main` của hai công cụ dòng lệnh). Máy chủ phải đẩy chữ lạc sang
    đầu ra lỗi — đầu ra chuẩn chỉ có thông điệp giao thức."""
    boc = tmp_path / "boc.py"
    boc.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
        "import may_chu_mcp, tim_dieu\n"
        "goc = tim_dieu.in_chu\n"
        "def in_lac(kq):\n"
        "    print('CHỮ LẠC RA MÀN HÌNH')\n"
        "    return goc(kq)\n"
        "tim_dieu.in_chu = in_lac\n"
        "sys.argv = ['may_chu_mcp.py']\n"
        "sys.exit(may_chu_mcp.main())\n", encoding="utf-8")
    k = Khach(tmp_path / "chay", lenh=[sys.executable, "-B", str(boc)])
    try:
        k.bat_tay()
        assert chinh(k.goi("tim_dieu", cau_hoi=["chuyển nhượng dự án"], tai_ngay="2026-11-14")).startswith("Câu hỏi: ")
        assert k.hoi("ping")["result"] == {}
        assert k.dong_lai() == 0
        assert all(json.loads(d.decode("utf-8"))["jsonrpc"] == "2.0" for d in k.dong)
        assert "CHỮ LẠC RA MÀN HÌNH" in k.nhat_ky()
    finally:
        k.dong_lai()


def test_may_chu_that_nap_mot_lan_cho_nhieu_luot_goi(khach):
    for _ in range(3):
        khach.goi("tra_cuu", ma_nut=["L31-2024-QH15::D1"], tai_ngay="2026-11-14")
    assert khach.nhat_ky().count("nạp dữ liệu lần ") == 1
    ghi_chu = khach.goi("tra_cuu", ma_nut=["L31-2024-QH15::D1"], tai_ngay="2026-11-14")["content"][0]["text"]
    assert "⚠" not in ghi_chu and "ngày dựng 20" in ghi_chu


# ------------------------------------------------------------------ tra_cuu.py nhiều mã nút; đăng ký cổng

def chay_tra_cuu(*tham_so: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / "tra_cuu.py"), *tham_so], capture_output=True, timeout=300,
                          check=False, env=moi_truong(), cwd=ROOT)


def test_tra_cuu_dong_lenh_nhieu_ma_mot_luot_va_mot_ma_nhu_cu(kho_that):
    ma = ["L31-2024-QH15::D252", "L31-2024-QH15::D79::K1"]
    r = chay_tra_cuu("--tai-ngay", "2026-11-14", "--hom-nay", "2026-11-14", *ma, "--chu")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-600:]
    truc_tiep = tra_cuu.tra_nhieu(ma, "2026-11-14", kho_that.cay, kho_that.hang, kho_that.cac_the, date(2026, 11, 14), True)
    assert json.loads(r.stdout.decode("utf-8")) == json.loads(json.dumps(truc_tiep, ensure_ascii=False))
    mot = chay_tra_cuu("--tai-ngay", "2026-11-14", "--hom-nay", "2026-11-14", ma[0], "--chu")
    assert mot.returncode == 0 and json.loads(mot.stdout.decode("utf-8")) == json.loads(json.dumps(truc_tiep[0], ensure_ascii=False))


def test_tra_cuu_dong_lenh_nhieu_ma_co_ma_sai_thi_van_in_cac_ma_khac_va_thoat_2():
    r = chay_tra_cuu("--tai-ngay", "2026-11-14", "L31-2024-QH15::D252", "ma-sai")
    kq = json.loads(r.stdout.decode("utf-8"))
    assert r.returncode == 2 and kq[0]["co_nut"] is True and "mã nút phải có dạng" in kq[1]["loi"]
    assert chay_tra_cuu("--tai-ngay", "2026-11-14").returncode == 2, "không có mã nút nào thì vẫn báo cách dùng"


def test_tra_nhieu_ngay_sai_thi_hong_ca_luot(kho):
    with pytest.raises(ValueError):
        tra_cuu.tra_nhieu([f"{A}::D1"], "14/11/2026", kho.cay, kho.hang, kho.cac_the)


def test_may_chu_da_dang_ky_kiem_thu_dot_bien_va_chi_dung_thu_vien_chuan():
    assert kiem_cong.CONG_CU_MOI["scripts/may_chu_mcp.py"] == "tests/test_may_chu_mcp.py"
    ma = (SCRIPTS / "may_chu_mcp.py").read_text(encoding="utf-8")
    nhap = sorted({d.split()[1].split(".")[0] for d in ma.splitlines() if d.startswith(("import ", "from "))})
    assert nhap == ["__future__", "argparse", "datetime", "json", "os", "pathlib", "re", "sys", "threading", "thu_vien",
                    "tim_dieu", "time", "tra_cuu", "typing"]


# ------------------------------------------------------------------ rà soát mã K4 (15/11/2026): P1, P2, P8

def ghi_dau_tai_lieu(goc: Path) -> None:
    """Như công đoạn dẫn chiếu của đường ống (citation_engine.save_artifacts): ghi vào citations.json mã băm của bộ
    tài liệu mà dẫn chiếu được dựng từ đó."""
    tep = goc / "data" / "citations" / "citations.json"
    dc = json.loads(tep.read_text(encoding="utf-8"))
    dc["metadata"]["tai_lieu_nguon"] = tra_cuu.bam_tai_lieu(goc / "data" / "documents")
    tep.write_text(json.dumps(dc, ensure_ascii=False), encoding="utf-8")


def dong_canh_bao(kq) -> list[str]:
    return [d for d in kq["content"][0]["text"].splitlines() if d.startswith("⚠")]


def test_dot_bien_thu_vien_hong_khi_nap_lai_thi_giu_ban_tot_kem_canh_bao(goc):
    """P1: đang có bản tốt mà lần nạp lại đọc thư viện hỏng (một thẻ đang sửa dở) → giữ bản tốt, ghi cảnh báo; không
    được đổi sang bản mà mọi tình trạng ghi CHƯA ĐỦ CƠ SỞ."""
    tt = {"dv": 1, "hong": ""}
    ks = mc.KhoSong(lambda: nap_gia(goc, thu_vien_hong=tt["hong"]), lambda: tt["dv"], cho=0, ngu=lambda s: None)
    may = mc.MayChu(ks, hom_nay=lambda: HOM_NAY)
    tot = chinh(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY))
    assert tra_cuu.CHUA_DU not in tot
    tt["dv"], tt["hong"] = 2, "LoiThuVien: Thẻ đang sửa dở"
    tra = goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY)
    assert json.loads(chinh(tra))["ket_qua"][0]["tinh_trang_van_ban"] == "còn hiệu lực", "bản tốt phải được giữ"
    cb = dong_canh_bao(tra)
    assert len(cb) == 1 and "chưa nạp lại được" in cb[0] and "thư viện" in cb[0] and "Thẻ đang sửa dở" in cb[0]
    tim = goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY)
    assert chinh(tim) == tot and len(dong_canh_bao(tim)) == 1
    assert ks.so_lan_nap == 1
    tt["dv"], tt["hong"] = 3, ""  # thư viện đọc lại được: nạp bản mới, hết cảnh báo
    assert dong_canh_bao(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY)) == [] and ks.so_lan_nap == 2


def test_ban_dang_giu_cung_thieu_thu_vien_thi_van_nhan_ban_moi(goc):
    """Bản đang giữ đã thiếu thư viện (không có bản tốt để giữ): dữ liệu đổi thì nạp bản mới, cảnh báo như cũ."""
    tt = {"dv": 1}
    ks = mc.KhoSong(lambda: nap_gia(goc, thu_vien_hong="LoiThuVien: Không thấy thư viện"), lambda: tt["dv"], cho=0,
                    ngu=lambda s: None)
    assert any("Thư viện (thẻ văn bản, bảng sửa đổi) không nạp được" in c for c in ks.lay()[1])
    tt["dv"] = 2
    cb = ks.lay()[1]
    assert ks.so_lan_nap == 2 and len(cb) == 1 and "Thư viện (thẻ văn bản, bảng sửa đổi) không nạp được" in cb[0]


def test_lech_tai_lieu_neu_tep_doi_them_mat_va_bo_qua_ban_dung_chua_ghi_ma_bam(goc):
    td = goc / "data" / "documents"
    nguon = tra_cuu.bam_tai_lieu(td)
    assert set(nguon) == {f"{A}.json", f"{B}.json", f"{C}.json"} and all(len(v) == 64 for v in nguon.values())
    assert mc.lech_tai_lieu(td, {"tai_lieu_nguon": nguon}) == ""
    assert mc.lech_tai_lieu(td, {}) == "" and mc.lech_tai_lieu(td, None) == "", "bản dựng cũ chưa ghi mã băm: không báo"
    them = mc.lech_tai_lieu(td, {"tai_lieu_nguon": {k: v for k, v in nguon.items() if k != f"{C}.json"}})
    assert f"{C}.json" in them and f"{A}.json" not in them and "citations.json" in them
    mat = mc.lech_tai_lieu(td, {"tai_lieu_nguon": {**nguon, "L5-2026-QH16.json": "0" * 64}})
    assert "L5-2026-QH16.json" in mat and f"{A}.json" not in mat
    (td / f"{A}.json").write_text((td / f"{A}.json").read_text(encoding="utf-8") + " ", encoding="utf-8")
    doi = mc.lech_tai_lieu(td, {"tai_lieu_nguon": nguon})
    assert f"{A}.json" in doi and f"{B}.json" not in doi
    nhieu = mc.lech_tai_lieu(td, {"tai_lieu_nguon": {f"L{i}-2020-QH14.json": "0" * 64 for i in range(1, 12)}})
    assert "tệp nữa" in nhieu


def test_chua_co_ban_nao_ma_tai_lieu_lech_dan_chieu_thi_nap_kem_canh_bao_moi_luot(goc):
    """Phiên mở đúng lúc đường ống chạy giữa chừng: chưa có bản nào để giữ → nạp bản trên đĩa, nhắc ở MỌI lượt gọi."""
    ghi_dau_tai_lieu(goc)
    tep = goc / "data" / "documents" / f"{A}.json"
    tep.write_text(tep.read_text(encoding="utf-8") + " ", encoding="utf-8")
    ks = mc.KhoSong(lambda: mc.nap_that(goc), lambda: mc.dau_vet_tep(goc), cho=0, ngu=lambda s: None)
    for _ in range(2):
        kho, cb, thong_tin = ks.lay()
        assert kho.cay.co(f"{A}::D1") and len(cb) == 1 and "còn dở" in cb[0] and f"{A}.json" in cb[0]
        assert f"{A}.json" in thong_tin["do_dang"]
    assert ks.so_lan_nap == 1
    ghi_dau_tai_lieu(goc)  # công đoạn dẫn chiếu chạy xong
    assert ks.lay()[1] == [] and ks.so_lan_nap == 2 and "do_dang" not in ks.lay()[2]


def test_dot_bien_may_chu_that_goc_tam_nap_lai_khi_tep_doi_va_giu_ban_cu_khi_duong_ong_dung_do(tmp_path):
    """P2, P8: máy chủ thật qua ống với bộ nạp thật và dấu vết thật trên một gốc dữ liệu tạm (--goc). Tài liệu đã ghi
    lại mà dẫn chiếu chưa dựng lại (giữa hai công đoạn của đường ống) → giữ bản cũ kèm cảnh báo; dẫn chiếu dựng xong
    → nạp lại, kết quả đổi; tệp ghi dở → giữ bản cũ."""
    goc = ghi_goc_gia(tmp_path / "goc")
    ghi_dau_tai_lieu(goc)
    k = Khach(tmp_path / "chay", lenh=[sys.executable, "-B", str(SCRIPTS / "may_chu_mcp.py"), "--goc", str(goc)])
    try:
        k.bat_tay()

        def doc() -> tuple[str, list[str]]:
            kq = k.goi("tra_cuu", ma_nut=[f"{A}::D2::K1"], tai_ngay=NGAY)
            return json.loads(chinh(kq))["ket_qua"][0]["ban_ghep"]["nguyen_van"].splitlines()[0], dong_canh_bao(kq)

        assert doc() == ("1. Ủy ban hòa giải cấp giấy chứng nhận khai thác.", [])
        tep = goc / "data" / "documents" / f"{A}.json"
        goc_chu = tep.read_text(encoding="utf-8")
        tep.write_text(goc_chu.replace("Ủy ban hòa giải", "Sở lâm nghiệp"), encoding="utf-8")  # công đoạn nạp tài liệu
        chu, cb = doc()
        assert chu == "1. Ủy ban hòa giải cấp giấy chứng nhận khai thác.", "chưa dựng lại dẫn chiếu thì chưa đổi bản"
        assert len(cb) == 1 and "chưa nạp lại được" in cb[0] and f"{A}.json" in cb[0] and "citations.json" in cb[0]
        ghi_dau_tai_lieu(goc)  # công đoạn dẫn chiếu xong
        assert doc() == ("1. Sở lâm nghiệp cấp giấy chứng nhận khai thác.", [])
        tep.write_text(goc_chu[: len(goc_chu) // 2], encoding="utf-8")  # tệp đang ghi dở
        chu, cb = doc()
        assert chu == "1. Sở lâm nghiệp cấp giấy chứng nhận khai thác." and len(cb) == 1 and "nạp hỏng" in cb[0]
        tep.write_text(goc_chu, encoding="utf-8")
        ghi_dau_tai_lieu(goc)
        assert doc() == ("1. Ủy ban hòa giải cấp giấy chứng nhận khai thác.", [])
        assert k.nhat_ky().count("nạp dữ liệu lần ") == 3
        assert k.dong_lai() == 0
    finally:
        k.dong_lai()


def test_dan_chieu_cua_kho_that_ghi_dung_ma_bam_bo_tai_lieu_dang_co():
    """Đường ống thật: citations.json ghi mã băm của đúng bộ tài liệu trên đĩa — thiếu bảng này thì phép kiểm P2 của máy
    chủ lặng lẽ không chạy; lệch thì máy chủ coi dữ liệu là dở."""
    md = json.loads((ROOT / "data" / "citations" / "citations.json").read_text(encoding="utf-8"))["metadata"]
    tren_dia = tra_cuu.bam_tai_lieu(ROOT / "data" / "documents")
    assert md["tai_lieu_nguon"] == tren_dia and len(tren_dia) >= 18
    assert mc.lech_tai_lieu(ROOT / "data" / "documents", md) == ""
    assert "do_dang" not in mc.nap_that(ROOT)[1]


# ------------------------------------------------------------------ K5: các điểm nhỏ của rà soát mã K4 (P3–P7, P9, G2)

def test_k5_p3_dong_long_qua_sau_va_ma_so_khong_huu_han_khong_lam_hong_may_chu(may):
    ra = json.loads(may.xu_ly_dong(b"[" * 200000))
    assert ra["error"]["code"] == -32700
    for dong in (b'{"jsonrpc":"2.0","id":NaN,"method":"ping"}', b'{"jsonrpc":"2.0","id":Infinity,"method":"ping"}'):
        assert json.loads(may.xu_ly_dong(dong))["error"]["code"] == -32700  # trả đúng JSON chuẩn, không chứa NaN
    ra = may.xu_ly_dong(b'{"jsonrpc":"2.0","id":1e999,"method":"ping"}')
    assert json.loads(ra)["error"]["code"] == -32600 and b"Infinity" not in ra
    assert json.loads(may.xu_ly_dong(b'{"jsonrpc":"2.0","id":7,"method":"ping"}'))["id"] == 7, "máy chủ vẫn sống"


def test_k5_p4_tham_so_tuy_chon_ghi_null_coi_nhu_khong_ghi(may):
    mac_dinh = chinh(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY))
    assert chinh(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY, so=None,
                     toi_da_moi_van_ban=None)) == mac_dinh


def test_k5_p5_ma_nut_thua_khoang_trang_van_tra_duoc_va_ma_lech_noi_ro_ly_do(may):
    sach = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2"], tai_ngay=NGAY)))["ket_qua"][0]
    thua = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2 \t"], tai_ngay=NGAY)))["ket_qua"][0]
    assert sach["co_nut"] and thua == sach and thua["nut"] == f"{A}::D2"
    lech = json.loads(chinh(goi(may, "tra_cuu", ma_nut=[f"{A}::D2999"], tai_ngay=NGAY)))["ket_qua"][0]
    assert not lech["co_nut"] and "kiểm lại mã" in lech["ly_do"] and lech["ly_do"].startswith("nút không có trong kho ngữ liệu")


def test_k5_p6_loi_bao_vuot_tran_goi_y_dung_dang_dang_dung(may, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_TONG", 50)
    chu = loi(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY))
    assert "quá trần 50" in chu and 'dang="chu"' not in chu
    js = loi(goi(may, "tim_dieu", cau_hoi=["giấy chứng nhận khai thác"], tai_ngay=NGAY, dang="json"))
    assert 'dang="chu"' in js


def test_k5_p9_danh_sach_tep_ma_chi_gom_tep_may_chu_that_su_nap():
    assert "sinh_registry.py" not in {p.name for p in mc.tep_ma()}


def test_k5_p7_ky_tu_khong_ghi_duoc_utf8_trong_cau_hoi_van_ra_dong_hop_le(may):
    """Đường lùi `_dong` (ghi \\uXXXX) chạm thật: nửa cặp thay thế nằm trong CÂU HỎI, nên lặp lại ở kết quả."""
    yeu_cau = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "tim_dieu", "arguments": {
        "cau_hoi": ["giấy chứng nhận \ud800 khai thác"], "tai_ngay": NGAY}}}
    ra = may.xu_ly_dong(json.dumps(yeu_cau).encode("ascii"))  # json.dumps mặc định ghi \ud800 dạng ASCII
    assert ra.isascii() and b"\n" not in ra
    tl = json.loads(ra)
    assert tl["result"]["isError"] is False and "\ud800" in tl["result"]["content"][1]["text"]


def test_k5_g2_ghi_chu_cuoi_tim_dieu_nhac_ca_cong_cu_lan_lenh(kho):
    kq = kho.tim_nhieu(["giấy chứng nhận khai thác"], date.fromisoformat(NGAY), HOM_NAY)
    assert "công cụ tra_cuu (hoặc lệnh tra_cuu.py --tai-ngay" in kq["ghi_chu"]


def test_k5_tim_dieu_dong_lenh_thieu_tai_ngay_thi_bao_cach_dung_khong_tu_lay_hom_nay(tmp_path):
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "tim_dieu.py"), "Điều 79 Luật Đất đai"],
                       capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, timeout=60)
    assert p.returncode == 2 and "--tai-ngay" in p.stderr and p.stdout == ""


# ------------------------------------------------------------------ E-N2-09: phân trang tim_dieu dạng json (đột biến)

def _may_that(kho_that):
    return mc.MayChu(mc.KhoSong(lambda: (kho_that, {}), lambda: 1, cho=0, ngu=lambda s: None))


def test_tim_dieu_json_phan_trang_ghep_lai_dung_ket_qua_goi_ham(kho_that):
    may = _may_that(kho_that)
    c, n = QUA_TRAN_BO_KIEM[0], "2026-11-12"
    d = doc_json_du_trang(lambda **a: goi(may, "tim_dieu", **a), [c], n)
    assert d["kq"] == json.loads(json.dumps(kho_that.tim_nhieu([c], date.fromisoformat(n)), ensure_ascii=False))
    assert "`trang` chỉ dùng" in loi(goi(may, "tim_dieu", cau_hoi=[c], tai_ngay=n, trang=1))
    assert "vượt số trang" in loi(goi(may, "tim_dieu", cau_hoi=[c], tai_ngay=n, dang="json", trang=99))


def test_dot_bien_phan_trang_bo_sot_phan_tu_thi_bi_bat(kho_that, monkeypatch):
    goc = mc.chia_trang_tim_dieu
    monkeypatch.setattr(mc, "chia_trang_tim_dieu", lambda kq: [lat[:-1] if i == 1 else lat for i, lat in enumerate(goc(kq))])
    may = _may_that(kho_that)
    with pytest.raises(AssertionError):
        doc_json_du_trang(lambda **a: goi(may, "tim_dieu", **a), [QUA_TRAN_BO_KIEM[0]], "2026-11-12")


def test_dot_bien_phan_trang_bo_trang_cuoi_thi_bi_bat(kho_that, monkeypatch):
    goc = mc.chia_trang_tim_dieu
    monkeypatch.setattr(mc, "chia_trang_tim_dieu", lambda kq: goc(kq)[:-1] or goc(kq))
    may = _may_that(kho_that)
    with pytest.raises(AssertionError):
        doc_json_du_trang(lambda **a: goi(may, "tim_dieu", **a), [QUA_TRAN_BO_KIEM[0]], "2026-11-12")


def test_dot_bien_khong_bao_qua_tran_thi_bi_bat(kho_that, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_TONG", 10 ** 6)
    may = _may_that(kho_that)
    with pytest.raises(AssertionError):
        doc_json_du_trang(lambda **a: goi(may, "tim_dieu", **a), [QUA_TRAN_BO_KIEM[0]], "2026-11-12")


def test_phan_tu_mot_minh_qua_tran_thi_bao_loi_khong_cat(kho_that, monkeypatch):
    monkeypatch.setattr(mc, "TRAN_TONG", 3000)
    may = _may_that(kho_that)
    chu = loi(goi(may, "tim_dieu", cau_hoi=[QUA_TRAN_BO_KIEM[0]], tai_ngay="2026-11-12", dang="json", trang=1))
    assert "một mình đã quá trần 3000" in chu and "không cắt bớt" in chu
