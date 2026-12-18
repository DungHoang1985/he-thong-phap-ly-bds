"""tests/test_loi_tim.py
N2 (K3b, 13/11/2026; rà soát kiến trúc 12/11/2026 mục 3.1, 3.2): MỘT lõi tìm. Ô «Tìm Điều theo câu hỏi» trên web
(docs/js/loi_tim.js, chỉ mục docs/js/chi_muc_tim.js xuất thẳng từ KhoTim của scripts/tim_dieu.py) phải cho KẾT QUẢ
GIỐNG HỆT tim_dieu.py:
  - 62 câu của 5 bộ câu hỏi kiểm đã khóa (tests/cau_hoi_kiem/), mỗi bộ tại ngày hỏi giả định của bộ;
  - đầu vào sinh tự động có hạt giống (tiêu đề Điều, đoạn chữ 3–12 từ, «điểm/khoản/Điều + tên văn bản», số hiệu,
    «hoà/thuỷ», chữ tổ hợp NFD, chữ hoa).
So: toàn bộ danh sách chính đúng thứ tự — từng vị trí cùng mã, lý do chọn, điểm thô (số thực, bằng nhau tuyệt đối)
và điểm làm tròn; tình trạng văn bản, tình trạng Điều tại ngày, nút nêu trong câu hỏi; cùng từ tìm, từ thông dụng
thêm, văn bản nhận ra, danh sách cảnh báo và cac_ma (đúng thứ tự). Thêm: tệp chỉ mục đã dựng khớp bản vừa xuất; ô
«Tìm Điều» vẽ kết quả có liên kết đúng chỗ, không gọi mạng. Ca đột biến (tên có dot_bien) đổi lõi JS từng cách — mỗi
cách phải làm kiểm thử ngang hàng hỏng.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import unicodedata

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import bang_tinh_trang as bt
import tim_dieu
import tra_cuu

NODE = shutil.which("node") or "node"
JS = ROOT / "docs" / "js"
LOI = JS / "loi_tim.js"
HAT = 20261113

HARNESS = r"""
'use strict';
const fs = require('fs'), vm = require('vm');
const [loi, chiMuc, bang, tepHoi] = process.argv.slice(1);
const win = {};
const ctx = { console, Date, Math, String, Set, Map, Promise, Array, Number, Object, JSON, RegExp, parseInt, Uint8Array,
              window: win };
vm.createContext(ctx);
for (const t of [bang, chiMuc, loi]) vm.runInContext(fs.readFileSync(t, 'utf8'), ctx, { filename: t });
const L = win.LoiTim, cm = win.__CHI_MUC_TIM__, tt = win.__TINH_TRANG__;
const ra = JSON.parse(fs.readFileSync(tepHoi, 'utf8')).map(([cau, ngay]) => {
  try {
    const k = L.tim(cm, tt, cau, ngay);
    return { ket_qua: k.ket_qua.map(r => ({ ma: r.ma, ly_do_chon: r.ly_do_chon, diem: r.diem, diem_tho: r.diem_tho,
               tinh_trang_van_ban: r.tinh_trang_van_ban, tinh_trang_dieu: r.tinh_trang_dieu,
               nut_chi_dinh: r.nut_chi_dinh })),
             tu_tim: k.tu_tim, tu_thong_dung_them: k.tu_thong_dung_them, van_ban_nhan_ra: k.van_ban_nhan_ra,
             canh_bao: k.canh_bao, cac_ma: k.cac_ma };
  } catch (e) { return { loi: String(e && e.message) }; }
});
process.stdout.write(JSON.stringify(ra));
"""


@pytest.fixture(scope="module")
def kho():
    k = tim_dieu.nap()
    assert not k.loi_hieu_luc, k.loi_hieu_luc
    return k


def rut_gon_py(kho, cau: str, ngay: str) -> dict:
    try:
        k = kho.tim(cau, date.fromisoformat(ngay), date.fromisoformat(ngay))
    except tim_dieu.LoiTimDieu as exc:
        return {"loi": str(exc)}
    return {"ket_qua": [{"ma": r["ma"], "ly_do_chon": r["ly_do_chon"], "diem": r["diem"], "diem_tho": r["diem_tho"],
                         "tinh_trang_van_ban": r["tinh_trang_van_ban"], "tinh_trang_dieu": r["tinh_trang_dieu"],
                         "nut_chi_dinh": r["nut_chi_dinh"]} for r in k["ket_qua"]],
            "tu_tim": k["tu_tim"], "tu_thong_dung_them": k["tu_thong_dung_them"],
            "van_ban_nhan_ra": k["van_ban_nhan_ra"], "canh_bao": k["canh_bao"], "cac_ma": kho.cac_ma(k)}


def chay_js(hoi: list[list[str]], tmp_path: Path, loi: Path = LOI, chi_muc: Path = JS / "chi_muc_tim.js",
            bang: Path = JS / "tinh_trang.js") -> list[dict]:
    t = tmp_path / f"hoi-{len(hoi)}-{loi.name}.json"
    t.write_text(json.dumps(hoi, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([NODE, "-e", HARNESS, str(loi), str(chi_muc), str(bang), str(t)], capture_output=True,
                       timeout=900, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
    return json.loads(r.stdout.decode("utf-8"))


def so_sanh(hoi, py: list[dict], js: list[dict]) -> list[str]:
    loi = []
    for (cau, ngay), a, b in zip(hoi, py, js):
        if a != b:
            if "loi" in a or "loi" in b:
                loi.append(f"{cau!r} @ {ngay}: lỗi {a.get('loi')!r} ≠ {b.get('loi')!r}")
                continue
            for k in a:
                if a[k] != b.get(k):
                    if k == "ket_qua":
                        for i, (x, y) in enumerate(zip(a[k] + [None] * 20, b[k] + [None] * 20)):
                            if x != y:
                                loi.append(f"{cau!r} @ {ngay}: hạng {i + 1}: py {x} ≠ js {y}")
                                break
                    else:
                        loi.append(f"{cau!r} @ {ngay}: {k}: py {a[k]} ≠ js {b.get(k)}")
    return loi


BO_NGAY_CHUNG = ("ba", "bon", "cu", "moi", "nam")  # 5 bộ hỏi tại một ngày chung của bộ (62 câu)


def hoi_bo_kiem() -> list[list[str]]:
    thu_muc = ROOT / "tests" / "cau_hoi_kiem"
    khoa = json.loads((thu_muc / "khoa.json").read_text(encoding="utf-8"))
    hoi = []
    for ten, k in sorted(khoa["bo"].items()):
        if ten not in BO_NGAY_CHUNG:
            continue
        for q in json.loads((thu_muc / k["tep"]).read_text(encoding="utf-8")):
            hoi.append([q["hoi"], k["ngay_hoi_gia_dinh"]])
    return hoi


def hoi_bo_sau() -> list[list[str]]:
    """Bộ sáu (N1 (d), khóa 9c78fcc): 12 câu, mỗi câu tại ngày hỏi riêng (trường «ngay»)."""
    thu_muc = ROOT / "tests" / "cau_hoi_kiem"
    k = json.loads((thu_muc / "khoa.json").read_text(encoding="utf-8"))["bo"]["sau"]
    return [[q["hoi"], q.get("ngay") or k["ngay_hoi_gia_dinh"]]
            for q in json.loads((thu_muc / k["tep"]).read_text(encoding="utf-8"))]


def hoi_sinh(kho, so_moi_loai: int = 80) -> list[list[str]]:
    """Đầu vào sinh tự động, hạt giống cố định."""
    rd = random.Random(HAT)
    ma = sorted(kho.don_vi)
    ngay = ["2024-07-15", "2025-03-01", "2026-11-13", "2027-06-01"]
    ten_vb = [d.get("title") or "" for d in kho.van_ban.values()] + \
        [s for d in kho.van_ban.values() for s in d.get("short_names") or []]
    so_hieu = [str(d.get("number")) for d in kho.van_ban.values() if d.get("number")]
    hoi = []
    for m in rd.sample(ma, so_moi_loai):
        hoi.append(kho.tieu_de[m])
    for m in rd.sample(ma, so_moi_loai):
        tu = kho.cay.chu(m).split()
        if len(tu) > 3:
            a = rd.randrange(0, max(1, len(tu) - 3))
            hoi.append(" ".join(tu[a:a + rd.randint(3, 12)]))
    for _ in range(so_moi_loai):
        n = rd.randint(1, 260)
        mau = rd.choice(["Điều {n} {t}", "khoản {k} Điều {n} của {t}", "điểm {p} khoản {k} Điều {n} {t}",
                         "Theo Điều {n} thì sao", "Điều {n} và Điều {n2} {t}"])
        hoi.append(mau.format(n=n, n2=rd.randint(1, 120), k=rd.randint(1, 9), p=rd.choice("abcdđe"),
                              t=rd.choice(ten_vb)))
    for _ in range(so_moi_loai // 2):
        s = rd.choice(so_hieu)
        hoi.append(rd.choice([f"{s} quy định gì về hồ sơ", f"Nghị định {s.split('/')[0]}/{s.split('/')[1]} thẩm quyền",
                              f"văn bản số {s} hiệu lực"]))
    for c in ["hoà giải tranh chấp đất đai", "thuỷ lợi và thuỷ sản", "Uỷ ban nhân dân cấp tỉnh quyết định",
              "quy hoạch thuỷ lợi", "hoà nhập cộng đồng", "khoẻ mạnh", "thuý"]:
        hoi.append(c)
    for k, _ in kho.tu_thong_dung:  # mọi dòng từ thông dụng, lồng trong câu hỏi lời thường
        hoi.append(rd.choice(["{k} thì phải làm gì", "Trường hợp {k} có được không?", "hỏi về {k} và hồ sơ"]).format(k=k))
    goc = list(hoi)
    for c in rd.sample(goc, so_moi_loai // 2):
        hoi.append(unicodedata.normalize("NFD", c))
    for c in rd.sample(goc, so_moi_loai // 2):
        hoi.append(c.upper())
    hoi += ["   ", "?", "Điều", "luật", "Luật Đầu tư Luật Đất đai Luật Nhà ở"]
    return [[c, rd.choice(ngay)] for c in hoi]


# ------------------------------------------------------------------ chỉ mục đã dựng

def test_tep_chi_muc_da_dung_khop_ban_vua_xuat(kho):
    cac_the, hang, cay = bt.nap()
    bang = bt.lap_bang(cac_the, hang, cay, rieng=bt.nap_rieng(cac_the))  # như RENDER (PĐX-2026-064)
    moi = tim_dieu.noi_dung_chi_muc(tim_dieu.xuat_chi_muc(kho, bang, tim_dieu.trang_van_ban()))
    assert (JS / "chi_muc_tim.js").read_bytes() == moi.encode("utf-8"), "chạy lại đường ống (RENDER xuất chỉ mục)"
    assert json.loads(moi[len("window.__CHI_MUC_TIM__ = "):-2])["bam_bang_tinh_trang"] == \
        json.loads(bt.TEP_BANG.read_text(encoding="utf-8"))["nguon"], "chỉ mục và bảng tình trạng phải cùng một lượt dựng"


# ------------------------------------------------------------------ ngang hàng

HOI_DOAN = [
    ("Ghi diện tích của thửa đất bằng số Ả Rập, được làm tròn số đến một chữ số thập phân",
     "CV1153-2026-BNNMT-QLDD::PA-892"),
    ("không để lãng phí tài sản của nhà nước, người dân, doanh nghiệp kéo dài", "NQ17-2026-CP::PA-12"),
]


@pytest.mark.parametrize("cau, dich", HOI_DOAN)
def test_ngang_hang_doan_trong_muoi_ket_qua_dau(kho, tmp_path, cau, dich):
    ngay = date(2026, 12, 18)
    assert cau in kho.cay.chu(dich)
    kq = kho.tim(cau, ngay, ngay)
    assert dich in [r["ma"] for r in kq["ket_qua"][:10]]
    r = next(r for r in kq["ket_qua"] if r["ma"] == dich)
    assert r["tieu_de"] == "Đoạn " + dich.split("::PA-")[1]
    chu = tim_dieu.in_chu(kq)
    assert r["tieu_de"] in chu and "; Đoạn: " in chu
    tra = tra_cuu.tai_ngay(dich, ngay, kho.cay, kho.hang, kho.cac_the, ngay, kem_chu=True, rieng=kho.rieng)
    assert tra["ban_ghep"]["nguyen_van"] == kho.cay.chu(dich)
    assert r["tinh_trang_van_ban"] == tra["tinh_trang_van_ban"]
    js, = chay_js([[cau, ngay.isoformat()]], tmp_path)
    assert dich in [r["ma"] for r in js["ket_qua"][:10]]
    assert js == rut_gon_py(kho, cau, ngay.isoformat())


@pytest.fixture(scope="module")
def bo_kiem(kho):
    hoi = hoi_bo_kiem()
    return hoi, [rut_gon_py(kho, c, n) for c, n in hoi]


def test_ngang_hang_62_cau_cua_5_bo(bo_kiem, tmp_path):
    hoi, py = bo_kiem
    assert len(hoi) == 62
    js = chay_js(hoi, tmp_path)
    loi = so_sanh(hoi, py, js)
    assert not loi, f"{len(loi)} lệch:\n" + "\n".join(loi[:10])
    assert sum(len(x["ket_qua"]) for x in py) > 500


def test_ngang_hang_12_cau_bo_sau_ngay_rieng(kho, tmp_path):
    """Bộ sáu: ô Tìm Điều (loi_tim.js) và tim_dieu.py cùng kết quả ở 12 câu, tại ngày hỏi riêng từng câu."""
    hoi = hoi_bo_sau()
    assert len(hoi) == 12 and len({n for _, n in hoi}) >= 4
    py = [rut_gon_py(kho, c, n) for c, n in hoi]
    loi = so_sanh(hoi, py, chay_js(hoi, tmp_path))
    assert not loi, f"{len(loi)} lệch:\n" + "\n".join(loi[:10])
    assert sum(len(x["ket_qua"]) for x in py) > 60


def test_ngang_hang_dau_vao_sinh_tu_dong(kho, tmp_path):
    hoi = hoi_sinh(kho)
    assert len(hoi) >= 300
    py = [rut_gon_py(kho, c, n) for c, n in hoi]
    js = chay_js(hoi, tmp_path)
    loi = so_sanh(hoi, py, js)
    assert not loi, f"{len(loi)} lệch:\n" + "\n".join(loi[:10])
    # đầu vào phủ đủ các nhánh: Điều chỉ định, văn bản nhận ra, từ thông dụng, cảnh báo, câu rỗng
    assert any(r["ly_do_chon"] == tim_dieu.LY_DO_CHI_DINH for x in py if "ket_qua" in x for r in x["ket_qua"])
    assert any(x.get("van_ban_nhan_ra") for x in py) and any(x.get("tu_thong_dung_them") for x in py)
    assert any("loi" in x for x in py) and any(x.get("canh_bao") for x in py)


# ------------------------------------------------------------------ đột biến lõi JS

DOT_BIEN = {
    "bo_gan_so_hieu": ("if (chung.length) { r.ids = chung; }", "if (false) { r.ids = chung; }"),
    "bo_dieu_kien_chung": ("if (chung.length) { r.ids = chung;", "if (true) { r.ids = chung;"),
    "chon_cung_ten_ban_dau": ("if (dung.length === 1) return { ids: dung, canhBao: null };",
                              "return { ids: [cung[0].doc_id], canhBao: null };"),
    # câu 57 (17/12/2026): số hiệu qua bí danh, số hiệu ngoài danh mục, không bản nào / nhiều bản có hiệu lực
    "bo_la_so_hieu_bi_danh": ("return chu.indexOf('/') !== -1 || /^", "return chu.indexOf('/') !== -1 || false && /^"),
    "bo_canh_bao_so_hieu_du": ("if (soDu.has(x[1]) && !soDu.get(x[1])[1]) { soNgoai.add(x[0]); chan.add(x[1]); }",
                               "void x;"),
    "giu_ten_lien_so_ngoai": ("          chan.add(vt);\n          r.ids = [];", "          chan.add(vt);"),
    "bo_chan_dieu": ("if (chanSau.length && (", "if (false && chanSau.length && ("),
    "bo_sai_ky_hieu": ("if (soDu.has(a2) && !soDu.get(a2)[1]) ids2 = [];", "void a2;"),
    "khong_ban_nao_chi_ban_dau": ("return { ids: tatCa, canhBao:", "return { ids: tatCa.slice(0, 1), canhBao:"),
    "bo_cung_ten_khong_sau": ("new Set(trongKho.map(function (x) { return x.vi_tri; })).size === 1",
                              "trongKho.length === 1"),
    "uu_tien_ca_ban_het_hieu_luc": ("(dung.length === 1 ? dung : cung).forEach", "cung.forEach"),
    "uu_tien_chi_lan_neu_dau": ("x.lan_nhac.push(", "if (!x.lan_nhac.length) x.lan_nhac.push("),
    "bo_kiem_khoang_giua": ("['', 'số '].indexOf(s.slice(sau, r2.vi_tri)) !== -1", "true"),
    "k1": ("w * n * (hs.K1 + 1)", "w * n * (hs.K1 + 1.01)"),
    "pha_hoa": ("(a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0))", "(a[0] > b[0] ? -1 : (a[0] < b[0] ? 1 : 0))"),
    "bo_cap_tu": ("return Array.from(new Set(don.concat(cap)));", "return Array.from(new Set(don));"),
    "bo_he_so_van_ban": ("hs.HE_SO_VAN_BAN_NHAN_RA : 1.0", "1.0 : 1.0"),
    "tran_6": ("var tran = tranCung ? opts.toi_da_moi_van_ban : hs.TOI_DA_MOI_VAN_BAN;",
               "var tran = tranCung ? opts.toi_da_moi_van_ban : hs.TOI_DA_MOI_VAN_BAN + 1;"),
    "bo_dau_cu": ("return s.replace(cm.reDauCu, function (m, g) { return cm.dau_cu[g]; });", "return s;"),
    "bot_tu_dung": ("cm.tuDung = new Set(cm.tu_dung);", "cm.tuDung = new Set(cm.tu_dung.filter(function (t) { return t !== 'nào'; }));"),
    "doan_ngat": ("if (doan[i][0] <= x) chon = doan[i]; else break;", "if (doan[i][0] < x) chon = doan[i]; else break;"),
    # B8 sau N1 (anh Dũng chọn 22/11/2026): ưu tiên văn bản còn hiệu lực, thống kê bỏ văn bản có ngày hết hiệu lực
    "bo_ha_het_hieu_luc": ("d3.set(m, het ? d * hs.HE_SO_HET_HIEU_LUC : d);", "d3.set(m, d);"),
    "ha_ca_van_ban_neu_ten": ("var het = !vbUuTien.has(m.split('::')[0]) && ", "var het = "),
    "df_tinh_ca_van_ban_cu": ("if (!cm.ngoaiTk[dang[k][z][0]]) df++;", "df++;"),
    # C4 (05/12/2026): Điều chuyển tiếp của văn bản thay thế văn bản nêu tên đã hết hiệu lực
    # (điều kiện «văn bản thay thế đã có hiệu lực» không đột biến ở đây: dữ liệu thật không có ngày nào văn bản cũ đã
    # hết mà văn bản thay thế chưa hiệu lực — test_tim_dieu.py kiểm bằng kho giả)
    "bo_chuyen_tiep": ("    chon = chon.concat(themChuyenTiep(", "    void (themChuyenTiep("),
    "chuyen_tiep_bo_diem": ("return [m, diem.has(m) ? diem.get(m) : 0, i];", "return [m, 0, i];"),
    "chuyen_tiep_bo_canh_bao": ("'đọc quy định chuyển tiếp (' + ds.join(', ')", "'đọc quy định chuyển tiếp (' + ds.slice(1).join(', ')"),
}

# Câu có văn bản nêu tên đã hết hiệu lực tại ngày tra và có văn bản thay thế trong kho ngữ liệu (C4): NĐ 31/2021 (thay
# bởi NĐ 96/2026 — 11 Điều chuyển tiếp), Luật Đầu tư 61/2020 (chỉ trong danh mục; thay bởi Luật 143/2025), Thông tư
# 03/2021 (thay bởi TT 55/2026 — không có Điều chuyển tiếp riêng); thêm một ngày văn bản thay thế chưa có hiệu lực.
# N3 (06/12/2026): tên chung nhiều bản đi liền số hiệu → chỉ nhận bản có số hiệu đó (tim_dieu.nhan_van_ban).
HOI_SO_HIEU_SAU_TEN = [
    ["Dự án đầu tư đã được cấp giấy chứng nhận trước khi Luật Đầu tư 143/2025 có hiệu lực thì xử lý chuyển tiếp thế nào?",
     "2026-11-08"],
    ["Luật Đầu tư số 143/2025 quy định thủ tục đầu tư đặc biệt", "2026-11-08"],
    ["Luật Đầu tư 61/2020 quy định chuyển tiếp", "2025-06-01"],
    ["Luật Đầu tư và Nghị định 96/2026 về chuyển tiếp", "2026-11-08"],
    ["Luật Đầu tư 96/2026 quy định chuyển tiếp", "2026-11-08"],
    ["Luật Đầu tư số 96/2026 quy định chuyển tiếp", "2026-11-08"],
    ["Luật Đầu tư và 143/2025 về chuyển tiếp", "2026-11-08"],
    ["Luật Đầu tư 2020 quy định chuyển tiếp", "2025-06-01"],
    ["Luật Đất đai 31/2024 quy định thu hồi đất", "2026-11-08"],
]

# N3: một tên nhiều văn bản trong kho («Luật Đầu tư công» 39/2019, 58/2024) + «Điều N» → bản có hiệu lực tại ngày tra.
HOI_CUNG_TEN = [
    ["Điều 18 Luật Đầu tư công", "2026-11-08"],
    ["Điều 18 Luật Đầu tư công", "2020-06-01"],
    ["Luật Đầu tư công quy định Điều 18", "2026-11-08"],
    ["Luật Đầu tư công quy định Điều 18", "2020-06-01"],
    ["Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", "2026-11-08"],
    ["Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", "2025-06-01"],
    ["Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", "2020-06-01"],
    ["Luật Đầu tư hay 61/2020 quy định ký quỹ thế nào", "2026-11-08"],
    ["Luật Đầu tư và Luật Đầu tư số 143/2025/QH15 quy định ký quỹ", "2026-11-08"],
    ["Luật Đầu tư 61/2020 quy định ký quỹ", "2026-11-08"],
    ["Luật Đầu tư công và 39/2019/QH14 quy định Điều 18", "2026-11-08"],
]


# Câu 57 (17/12/2026): số hiệu liền tên qua bí danh, số hiệu ngoài danh mục, không bản nào có hiệu lực.
HOI_57 = [
    ["Điều 1 Luật Đầu tư 143/2025/QH15", "2025-06-01"],
    ["Điều 18 Luật Đầu tư công 39/2019/QH14 quy định gì", "2026-11-08"],
    ["Điều 1 Luật Đầu tư 67/2014", "2026-11-08"],
    ["Luật Đầu tư số 67/2014/QH13 quy định ký quỹ thế nào", "2026-11-08"],
    ["Luật số 67/2014/QH13 quy định gì về ký quỹ", "2026-11-08"],
    ["Hợp đồng ký ngày 15/6/2024 về ký quỹ", "2026-11-08"],
    ["Điều 1 Luật Đầu tư", "2020-06-01"],
    ["khoản 1 Điều 18 Luật Đầu tư công", "2019-06-01"],
    # Codex vòng 1 PR #23
    ["Điều 1 Luật Đầu tư 67/2014 so với Điều 18 Luật Đầu tư công 39/2019/QH14", "2026-11-08"],
    ["Theo 67/2014/QH13, Điều 1 Luật Đầu tư 67/2014 quy định gì", "2026-11-08"],
    ["Điều 1 Luật Đầu tư 143/2025/QH99", "2026-11-08"],
    ["_67/2014/QH13_ quy định", "2026-11-08"],
    ["Điều 30 Nghị định 31/2021/ND-CP", "2025-06-01"],
]
# Nhiều bản cùng có hiệu lực (dữ liệu thật không có): bảng tình trạng sửa để Luật Đầu tư 61/2020 còn hiệu lực mọi ngày.
HOI_57_NHIEU_BAN = [["Điều 1 Luật Đầu tư", "2026-11-08"], ["khoản 2 Điều 30 Luật Đầu tư quy định gì", "2026-11-08"],
                    ["Theo Luật Đầu tư thì ký quỹ bảo đảm thực hiện dự án thế nào", "2026-11-08"]]


def test_ngang_hang_57(kho, tmp_path):
    py = [rut_gon_py(kho, c, n) for c, n in HOI_57]
    assert any("Câu hỏi nêu văn bản số 67/2014" in c for c in py[2]["canh_bao"])
    assert any("không bản nào có hiệu lực" in c for c in py[6]["canh_bao"])
    assert so_sanh(HOI_57, py, chay_js(HOI_57, tmp_path)) == []


def _doc_bang() -> tuple[str, dict]:
    dau, than = (JS / "tinh_trang.js").read_text(encoding="utf-8").split("=", 1)
    return dau, json.loads(than.strip().rstrip(";"))


def _bang_61_con_hieu_luc(tmp_path: Path) -> Path:
    dau, bang = _doc_bang()
    bang["van_ban"]["L61-2020-QH14"]["doan"] = [["", "còn hiệu lực", ""]]
    p = tmp_path / "tinh_trang_57.js"
    p.write_text(dau + "= " + json.dumps(bang, ensure_ascii=False) + ";\n", encoding="utf-8")
    return p


def _py_61_con_hieu_luc(kho, monkeypatch):
    """Như _bang_61_con_hieu_luc ở phía Python: văn bản còn hiệu lực; nút không có đoạn riêng trong bảng lấy tình trạng
    suy từ văn bản (bảng: anh_xa_van_ban_sang_nut["còn hiệu lực"]), nút có đoạn riêng giữ nguyên."""
    goc = kho._tinh_trang
    bang = _doc_bang()[1]
    co_doan, nut_vb = set(bang["nut"]), bang["anh_xa_van_ban_sang_nut"]["còn hiệu lực"]

    def tt(ma, ngay, hom_nay):
        r = dict(goc(ma, ngay, hom_nay))
        if ma.split("::")[0] == "L61-2020-QH14":
            r["tinh_trang_van_ban"] = "còn hiệu lực"
            if ma not in co_doan:
                r["tinh_trang_nut"] = nut_vb
        return r
    monkeypatch.setattr(kho, "_tinh_trang", tt)
    monkeypatch.setattr(kho, "_het", {})


def test_ngang_hang_57_nhieu_ban_cung_hieu_luc(kho, tmp_path, monkeypatch):
    bang = _bang_61_con_hieu_luc(tmp_path)
    _py_61_con_hieu_luc(kho, monkeypatch)
    py = [rut_gon_py(kho, c, n) for c, n in HOI_57_NHIEU_BAN]
    assert any("cùng có hiệu lực tại ngày tra" in c for c in py[0]["canh_bao"])
    assert so_sanh(HOI_57_NHIEU_BAN, py, chay_js(HOI_57_NHIEU_BAN, tmp_path, bang=bang)) == []


# Đột biến nhánh «nhiều bản cùng có hiệu lực»: chỉ lộ với bảng tình trạng sửa (_bang_61_con_hieu_luc).
DOT_BIEN_57_NHIEU_BAN = {
    "nhieu_ban_chon_som_nhat": ("(nb > na || (nb === na && b > a)) ? b : a", "(nb < na || (nb === na && b < a)) ? b : a"),
    "nhieu_ban_bo_canh_bao": ("return { ids: [chon], canhBao:", "return { ids: [chon], canhBao: null && "),
}


@pytest.mark.parametrize("ten", sorted(DOT_BIEN_57_NHIEU_BAN))
def test_dot_bien_57_nhieu_ban_bi_ngang_hang_bat(ten, kho, tmp_path, monkeypatch):
    cu, moi = DOT_BIEN_57_NHIEU_BAN[ten]
    goc = LOI.read_text(encoding="utf-8")
    assert goc.count(cu) == 1
    hong = tmp_path / f"loi_tim_{ten}.js"
    hong.write_text(goc.replace(cu, moi), encoding="utf-8")
    bang = _bang_61_con_hieu_luc(tmp_path)
    _py_61_con_hieu_luc(kho, monkeypatch)
    py = [rut_gon_py(kho, c, n) for c, n in HOI_57_NHIEU_BAN]
    assert so_sanh(HOI_57_NHIEU_BAN, py, chay_js(HOI_57_NHIEU_BAN, tmp_path, hong, bang=bang)), ten


def test_ngang_hang_cung_ten_chon_ban_hieu_luc(kho, tmp_path):
    py = [rut_gon_py(kho, c, n) for c, n in HOI_CUNG_TEN]
    assert so_sanh(HOI_CUNG_TEN, py, chay_js(HOI_CUNG_TEN, tmp_path)) == []


def test_ngang_hang_ten_kem_so_hieu(kho, tmp_path):
    py = [rut_gon_py(kho, c, n) for c, n in HOI_SO_HIEU_SAU_TEN]
    assert so_sanh(HOI_SO_HIEU_SAU_TEN, py, chay_js(HOI_SO_HIEU_SAU_TEN, tmp_path)) == []


HOI_CHUYEN_TIEP = [
    ["Thủ tục chấp thuận chủ trương đầu tư theo Nghị định 31/2021", "2026-12-05"],
    ["Điều chỉnh dự án đầu tư đã thực hiện theo Nghị định 31/2021/NĐ-CP", "2026-12-05"],
    ["Bảo đảm thực hiện dự án đầu tư theo Nghị định 31/2021", "2026-12-05"],
    ["Luật Đầu tư số 61/2020/QH14 quy định ưu đãi đầu tư", "2026-12-05"],
    ["Mẫu văn bản theo Thông tư 03/2021/TT-BKHĐT", "2026-12-05"],
    ["Thủ tục chấp thuận chủ trương đầu tư theo Nghị định 31/2021", "2026-02-01"],
]


def test_ngang_hang_dieu_chuyen_tiep(kho, tmp_path):
    py = [rut_gon_py(kho, c, n) for c, n in HOI_CHUYEN_TIEP]
    assert sum(1 for x in py for r in x.get("ket_qua", []) if r["ly_do_chon"] == tim_dieu.LY_DO_CHUYEN_TIEP) >= 4
    assert so_sanh(HOI_CHUYEN_TIEP, py, chay_js(HOI_CHUYEN_TIEP, tmp_path)) == []


def _dot_bien(ten: str, tmp_path: Path, kho, hoi_them: list | None = None) -> list[str]:
    cu, moi = DOT_BIEN[ten]
    goc = LOI.read_text(encoding="utf-8")
    assert goc.count(cu) == 1, f"đoạn mã để đột biến {ten} không còn hoặc lặp"
    hong = tmp_path / f"loi_tim_{ten}.js"
    hong.write_text(goc.replace(cu, moi), encoding="utf-8")
    hoi = hoi_bo_kiem() + (hoi_them or [])
    py = [rut_gon_py(kho, c, n) for c, n in hoi]
    return so_sanh(hoi, py, chay_js(hoi, tmp_path, hong))


@pytest.mark.parametrize("ten", sorted(DOT_BIEN))
def test_dot_bien_loi_tim_bi_ngang_hang_bat(ten, kho, tmp_path):
    them = []
    if ten in ("bo_dau_cu",):
        them = [["hoà giải tranh chấp đất đai", "2026-11-13"], ["Uỷ ban nhân dân cấp tỉnh quyết định", "2026-11-13"]]
    if ten == "pha_hoa":
        them = hoi_sinh(kho, 40)
    if ten == "ha_ca_van_ban_neu_ten":
        them = [["Thủ tục chấp thuận chủ trương đầu tư theo Nghị định 31/2021", "2026-11-13"]]
    if ten in ("bo_gan_so_hieu", "bo_dieu_kien_chung", "bo_kiem_khoang_giua"):
        them = HOI_SO_HIEU_SAU_TEN
    if ten in ("chon_cung_ten_ban_dau", "bo_cung_ten_khong_sau", "uu_tien_ca_ban_het_hieu_luc",
               "uu_tien_chi_lan_neu_dau"):
        them = HOI_CUNG_TEN
    if ten in ("bo_la_so_hieu_bi_danh", "bo_canh_bao_so_hieu_du", "giu_ten_lien_so_ngoai", "khong_ban_nao_chi_ban_dau",
               "bo_chan_dieu", "bo_sai_ky_hieu"):
        them = HOI_57
    if ten.startswith("bo_chuyen_tiep") or ten.startswith("chuyen_tiep"):
        them = HOI_CHUYEN_TIEP
    if ten == "doan_ngat":
        # ngày đúng bằng ngày hiệu lực của một lần sửa (mốc của bảng)
        them = [["Điều 251 Luật Đất đai", "2024-08-01"], ["khoản 2 Điều 251 Luật Đất đai 2024", "2024-08-01"]]
    assert _dot_bien(ten, tmp_path, kho, them), f"đột biến {ten} không làm kiểm thử ngang hàng hỏng"


# ------------------------------------------------------------------ ô «Tìm Điều» (DOM giả)

HARNESS_UI = r"""
'use strict';
const fs = require('fs'), vm = require('vm');
const [web, loi, chiMuc, bang] = process.argv.slice(1);
class El { constructor(t){ this.tag = t; this.a = {}; this.children = []; this.textContent = ''; this.className = ''; }
  setAttribute(k, v){ this.a[k] = String(v); } getAttribute(k){ return k in this.a ? this.a[k] : null; }
  appendChild(c){ this.children.push(c); return c; } }
const doc = { createElement: t => new El(t) };
const win = {};
const ctx = { console, Date, Math, String, Set, Map, Promise, Array, Number, Object, JSON, RegExp, parseInt, Uint8Array,
              window: win };
vm.createContext(ctx);
for (const t of [bang, chiMuc, loi, web]) vm.runInContext(fs.readFileSync(t, 'utf8'), ctx, { filename: t });
const kq = win.LoiTim.tim(win.__CHI_MUC_TIM__, win.__TINH_TRANG__,
  process.argv[5] || 'Thu hồi đất để thực hiện dự án đầu tư thì cơ quan nào quyết định?', '2026-11-13');
const hop = win.TimDieuWeb.veKetQua(doc, kq, win.__TINH_TRANG__, '..');
const di = (e, f) => { f(e); e.children.forEach(c => di(c, f)); };
const lk = [], tt = [], nhan = [];
di(hop, e => {
  if (e.tag === 'a') { lk.push(e.a.href); nhan.push(e.textContent); }
  if (e.className.indexOf('td-tinh-trang') === 0) tt.push(e.textContent);
});
process.stdout.write(JSON.stringify({ so: kq.ket_qua.length, ma: kq.ket_qua.map(r => r.ma), lk, tt, nhan }));
"""


@pytest.mark.parametrize("cau, dich", HOI_DOAN)
def test_o_tim_dieu_ve_nhan_va_lien_ket_doan(cau, dich):
    r = subprocess.run([NODE, "-e", HARNESS_UI, str(JS / "tim_dieu_web.js"), str(LOI), str(JS / "chi_muc_tim.js"),
                        str(JS / "tinh_trang.js"), cau], capture_output=True, timeout=300, check=True)
    kq = json.loads(r.stdout.decode("utf-8"))
    i = kq["ma"][:10].index(dich)
    assert kq["nhan"][i] == "Đoạn " + dich.split("::PA-")[1]
    assert "; Đoạn: " in kq["tt"][i]
    trang = tim_dieu.trang_van_ban()[tra_cuu.doc_id_cua(dich)]
    assert kq["lk"][i] == f"../{trang}#{dich.replace('::', '-')}"


def test_o_tim_dieu_ve_lien_ket_dung_cho_va_tinh_trang_tai_ngay(kho):
    r = subprocess.run([NODE, "-e", HARNESS_UI, str(JS / "tim_dieu_web.js"), str(LOI), str(JS / "chi_muc_tim.js"),
                        str(JS / "tinh_trang.js")], capture_output=True, timeout=300, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
    kq = json.loads(r.stdout.decode("utf-8"))
    py = kho.tim("Thu hồi đất để thực hiện dự án đầu tư thì cơ quan nào quyết định?", date(2026, 11, 13),
                 date(2026, 11, 13))
    assert kq["ma"] == [x["ma"] for x in py["ket_qua"]] and kq["so"] >= 8
    trang = tim_dieu.trang_van_ban()
    assert kq["lk"] == [f"../{trang[tra_cuu.doc_id_cua(m)]}#{m.replace('::', '-')}" for m in kq["ma"]]
    assert all(t.startswith("Tại 13/11/2026: văn bản ") and "; Điều: " in t for t in kq["tt"]) and len(kq["tt"]) == kq["so"]


def test_o_tim_dieu_khong_goi_mang_khong_goi_ai():
    for t in ("loi_tim.js", "tim_dieu_web.js"):
        s = (JS / t).read_text(encoding="utf-8")
        for cam in ("fetch(", "XMLHttpRequest", "http://", "https://", "WebSocket", "importScripts", "Worker(",
                    "sendBeacon", "localStorage", "legal_ai", "LegalAI"):
            assert cam not in s, f"{t} chứa {cam!r}"
