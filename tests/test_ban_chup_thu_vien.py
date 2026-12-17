"""tests/test_ban_chup_thu_vien.py — công cụ bản chụp thư viện và phép kiểm «bản chụp khớp kho» (D2, 17/12/2026).

Kho giả trong thư mục tạm: chụp rồi kiểm phải khớp; sửa một byte, thêm, bớt tệp phải lệch (ca cố ý sai). Bản chụp
do công cụ tạo phải qua được máy kiểm của Actions (.github/scripts/kiem_ban_chup.py) — cùng định dạng danh sách.
Ca thật: thư viện của lượt chạy phải khớp tests/nen/thu-vien.lock; quên chụp lại sau đợt nhập thư viện thì ca này hỏng.
Gốc thư viện lấy đúng như đường ống (scripts/thu_vien.goc_thu_vien: biến THU_VIEN_VBPL, rồi ingest_rules.json) — trên
máy dựng là kho D:\\CLAUDE (chay-cong.bat KHÔNG đặt biến, cổng đầy đủ main-d2 18/12/2026 hỏng vì ca đòi biến), trên
Actions là bản chụp (biến có đặt).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import ban_chup_thu_vien as bc  # scripts/ đã vào sys.path ở tests/conftest.py
import thu_vien

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("kiem_ban_chup", ROOT / ".github" / "scripts" / "kiem_ban_chup.py")
kbc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kbc)


def _kho_gia(tmp_path: Path) -> Path:
    kho = tmp_path / "kho"
    for c in bc.THU_MUC_CHU_DE:
        (kho / c / "1-qppl" / "vb").mkdir(parents=True)
        (kho / c / "1-qppl" / "vb" / "the.yaml").write_bytes(f"ma: {c}\r\n".encode())
    (kho / "dat-dai" / "1-qppl" / "vb" / "ban.md").write_text("Điều 1.\n", encoding="utf-8")
    (kho / "NHAT-KY.md").write_text("ngoài 7 thư mục chủ đề: không vào bản chụp\n", encoding="utf-8")
    return kho


def _khoa(kq: dict) -> dict:
    return {"danh_sach_sha256": kq["danh_sach_sha256"], "so_tep": str(kq["so_tep"])}


def test_chup_roi_kiem_thi_khop_va_qua_may_kiem_actions(tmp_path):
    kho = _kho_gia(tmp_path)
    ra = tmp_path / "ban-chup"
    kq = bc.chup(kho, ra)
    assert kq["so_tep"] == 8 and kq["tep_thua"] == []
    assert bc.kiem(kho, _khoa(kq)) == []
    assert kbc.kiem(ra, _khoa(kq)) == []  # cùng định dạng với máy kiểm của Actions
    assert not (ra / "NHAT-KY.md").exists()


def test_dot_bien_sua_mot_byte_thi_lech(tmp_path):
    kho = _kho_gia(tmp_path)
    khoa = _khoa(bc.chup(kho, tmp_path / "ban-chup"))
    (kho / "dau-tu" / "1-qppl" / "vb" / "the.yaml").write_bytes(b"ma: dau-tu\n")  # CRLF → LF
    assert any("SHA-256 danh sách" in x for x in bc.kiem(kho, khoa))


def test_dot_bien_them_hoac_bot_tep_thi_lech(tmp_path):
    kho = _kho_gia(tmp_path)
    khoa = _khoa(bc.chup(kho, tmp_path / "ban-chup"))
    (kho / "nha-o" / "1-qppl" / "vb" / "moi.md").write_text("x", encoding="utf-8")
    assert any("số tệp" in x for x in bc.kiem(kho, khoa))
    (kho / "nha-o" / "1-qppl" / "vb" / "moi.md").unlink()
    (kho / "dat-dai" / "1-qppl" / "vb" / "ban.md").unlink()
    assert bc.kiem(kho, khoa)


def test_chup_lai_bao_tep_thua_trong_ban_sao(tmp_path):
    kho = _kho_gia(tmp_path)
    ra = tmp_path / "ban-chup"
    bc.chup(kho, ra)
    (kho / "dat-dai" / "1-qppl" / "vb" / "ban.md").unlink()
    kq = bc.chup(kho, ra)
    assert kq["tep_thua"] == ["dat-dai/1-qppl/vb/ban.md"]


def test_chup_bao_tep_thua_ngoai_7_chu_de_nhu_may_kiem_actions(tmp_path):
    # Codex vòng 1 PR #21 (VỪA): tệp thừa ngoài 7 chủ đề («nhap-cu/ban.md») phải được liệt kê — máy kiểm Actions quét
    # cả bản chụp (trừ README.md, .gitattributes, danh sách, .git) và sẽ báo thừa chính tệp đó.
    kho = _kho_gia(tmp_path)
    ra = tmp_path / "ban-chup"
    (ra / "nhap-cu").mkdir(parents=True)
    (ra / "nhap-cu" / "ban.md").write_text("cũ", encoding="utf-8")
    for t in ("README.md", ".gitattributes"):
        (ra / t).write_text("x", encoding="utf-8")
    (ra / ".git").mkdir()
    (ra / ".git" / "HEAD").write_text("ref", encoding="utf-8")
    kq = bc.chup(kho, ra)
    assert kq["tep_thua"] == ["nhap-cu/ban.md"]
    khoa = tmp_path / "khoa.lock"
    khoa.write_text(f"danh_sach_sha256={kq['danh_sach_sha256']}\nso_tep={kq['so_tep']}\n", encoding="utf-8")
    assert any("nhap-cu/ban.md" in x for x in kbc.kiem(ra, kbc.doc_khoa(khoa)))  # Actions cũng báo đúng tệp đó


def test_dot_bien_chup_chi_quet_7_chu_de_thi_bo_lot_tep_thua(tmp_path, monkeypatch):
    # Ca cố ý sai: chỉ quét 7 thư mục chủ đề (lỗi trước Codex vòng 1) → tệp thừa ngoài chủ đề không được liệt kê.
    kho = _kho_gia(tmp_path)
    ra = tmp_path / "ban-chup"
    (ra / "nhap-cu").mkdir(parents=True)
    (ra / "nhap-cu" / "ban.md").write_text("cũ", encoding="utf-8")
    monkeypatch.setattr(bc, "BO_QUA", bc.BO_QUA | {"nhap-cu/ban.md"})
    assert bc.chup(kho, ra)["tep_thua"] != ["nhap-cu/ban.md"]


def test_chup_chu_de_rong_la_dau_vao_hong(tmp_path, capsys):
    # Codex vòng 1 PR #21 (NHẸ): chủ đề có thư mục mà không có tệp → chup báo đầu vào hỏng (Git không giữ thư mục rỗng).
    kho = _kho_gia(tmp_path)
    (kho / "xay-dung" / "1-qppl" / "vb" / "the.yaml").unlink()
    ra = tmp_path / "ban-chup"
    try:
        bc.chup(kho, ra)
        assert False, "chup phải báo đầu vào hỏng"
    except bc.DauVaoHong as e:
        assert "xay-dung" in str(e)
    assert bc.main(["chup", "--kho", str(kho), "--ra", str(ra)]) == 2
    assert not (ra / bc.DANH_SACH).exists()


def test_thieu_thu_muc_chu_de_la_dau_vao_hong(tmp_path):
    kho = _kho_gia(tmp_path)
    (kho / "xay-dung" / "1-qppl" / "vb" / "the.yaml").unlink()
    (kho / "xay-dung" / "1-qppl" / "vb").rmdir()
    (kho / "xay-dung" / "1-qppl").rmdir()
    (kho / "xay-dung").rmdir()
    assert bc.main(["kiem", "--kho", str(kho)]) == 2


def test_dong_lenh_ma_thoat(tmp_path, capsys):
    kho = _kho_gia(tmp_path)
    assert bc.main(["chup", "--kho", str(kho), "--ra", str(tmp_path / "bc")]) == 0
    dong = {d.split("=", 1)[0]: d.split("=", 1)[1] for d in capsys.readouterr().out.splitlines() if "=" in d
            and d.split("=", 1)[0] in ("danh_sach_sha256", "so_tep")}
    khoa = tmp_path / "thu-vien.lock"
    khoa.write_text("# thử\n" + "".join(f"{k}={v}\n" for k, v in dong.items()), encoding="utf-8")
    assert bc.main(["kiem", "--kho", str(kho), "--khoa", str(khoa)]) == 0
    (kho / "dat-dai" / "1-qppl" / "vb" / "ban.md").write_text("Điều 2.\n", encoding="utf-8")
    assert bc.main(["kiem", "--kho", str(kho), "--khoa", str(khoa)]) == 1


def test_thu_vien_that_khop_ban_chup_da_ghim():
    """Phép kiểm «bản chụp khớp kho» (D2): thư viện của lượt chạy khớp tests/nen/thu-vien.lock."""
    goc = thu_vien.goc_thu_vien()
    loi = bc.kiem(goc, bc.doc_khoa(bc.KHOA_MAC_DINH))
    assert loi == [], "; ".join(loi)


def test_goc_thu_vien_khong_can_bien_moi_truong(tmp_path):
    """Cố ý sai (main-d2, 18/12/2026): cách cũ chỉ đọc biến THU_VIEN_VBPL nên hỏng khi chay-cong.bat không đặt biến;
    gốc phải lấy như đường ống — không có biến thì theo ingest_rules.json, có biến thì theo biến."""
    rules = {"thu_vien": {"duong_dan": str(tmp_path)}}
    cach_cu = {}.get("THU_VIEN_VBPL")
    assert cach_cu is None
    assert thu_vien.goc_thu_vien(rules, env={}) == tmp_path
    khac = tmp_path / "khac"
    khac.mkdir()
    assert thu_vien.goc_thu_vien(rules, env={"THU_VIEN_VBPL": str(khac)}) == khac
