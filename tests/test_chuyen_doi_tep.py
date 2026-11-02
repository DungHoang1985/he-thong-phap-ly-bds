"""Kiểm thử công cụ chuyển tệp thô (scripts/chuyen_doi_tep.py), phần không cần Word, markitdown."""
import json
import zipfile

import pytest

from scripts import chuyen_doi_tep as cd


class TestNhanLoai:
    def test_pdf_doc(self, tmp_path):
        p = tmp_path / "a.docx"
        p.write_bytes(b"%PDF-1.7 ...")
        assert cd.nhan_loai(p) == "pdf"  # đuôi tên sai vẫn nhận theo nội dung
        p.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
        assert cd.nhan_loai(p) == "doc"

    def test_docx_va_zip_khac(self, tmp_path):
        p = tmp_path / "a.zip"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", "<x/>")
        assert cd.nhan_loai(p) == "docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("khac.txt", "x")
        with pytest.raises(ValueError):
            cd.nhan_loai(p)

    def test_html_gia_doc(self, tmp_path):
        p = tmp_path / "a.doc"
        p.write_bytes(b"<html>trang loi</html>")
        with pytest.raises(ValueError):
            cd.nhan_loai(p)


def test_docx_da_luu_xong(tmp_path):
    p = tmp_path / "a.docx"
    assert not cd.docx_da_luu_xong(p)
    p.write_bytes(b"PK dang ghi do")
    assert not cd.docx_da_luu_xong(p)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", "<x/>")
    assert cd.docx_da_luu_xong(p)


@pytest.mark.parametrize("so_chu,anh,mong", [
    (1500, 0.0, "chu"),
    (0, 1.0, "scan"),
    (155, 1.0, "scan"),  # dòng chữ ký số trên trang scan
    (1500, 1.0, "chu_tren_anh"),
    (0, 0.1, "trong"),
])
def test_phan_loai_trang(so_chu, anh, mong):
    assert cd.phan_loai_trang(so_chu, anh) == mong


class TestCauTruc:
    def test_dung(self):
        md = "**Điều 1. A**\n\n1. x:\n\na) m\n\nb) n\n\n2. y\n\n# Điều 2. B\n\nnội dung"
        kq = cd.kiem_cau_truc(md)
        assert (kq["so_dieu"], kq["dieu_cuoi"], kq["canh_bao"]) == (2, 2, [])

    def test_dut_dieu(self):
        assert "Điều 1 → Điều 3" in cd.kiem_cau_truc("Điều 1. A\n\nĐiều 3. B")["canh_bao"][0]

    def test_mat_so_dieu_khong_dem_duoc(self):
        kq = cd.kiem_cau_truc("1. Phạm vi\n\n2. Đối tượng")
        assert kq["so_dieu"] == 0

    def test_diem_thanh_so(self):
        md = "Điều 1. A\n\n1. Gồm:\n\na) m\n\n2. Gồm:\n\n1. m\n\n2. n"
        assert any("điểm a, b, c" in c for c in cd.kiem_cau_truc(md)["canh_bao"])

    def test_day_diem_co_d_gach(self):
        md = "Điều 1. A\n\n1. x:\n\na) 1\n\nb) 2\n\nc) 3\n\nd) 4\n\nđ) 5\n\ne) 6\n\ng) 7"
        assert cd.kiem_cau_truc(md)["canh_bao"] == []

    def test_diem_dut(self):
        md = "Điều 1. A\n\n1. x:\n\na) 1\n\nc) 3"
        assert "dãy điểm đứt a → c" in cd.kiem_cau_truc(md)["canh_bao"][0]

    def test_bo_qua_phan_trich(self):
        md = "Điều 1. Sửa\n\n“Điều 9. Được sửa\n\nĐiều 2. Hiệu lực"
        assert cd.kiem_cau_truc(md)["canh_bao"] == []


    def test_phan_trich_nhieu_dong(self):
        md = "Điều 1. Sửa\n\n1. Sửa như sau:\n\n“1. Khoản được sửa\n\n2. Khoản kế.”.\n\n2. Bãi bỏ\n\nĐiều 2. Hiệu lực"
        assert cd.kiem_cau_truc(md)["canh_bao"] == []

    def test_khoan_dinh_lien_chu(self):
        assert cd.kiem_cau_truc("Điều 1. A\n\n1. x\n\n2.Doanh nghiệp\n\n3. y")["canh_bao"] == []

    def test_dong_thuong_co_ngoac_kep(self):
        md = "Điều 1. A\n\n1. Sửa cụm từ “cấp huyện” thành “cấp xã”\n\n2. Bãi bỏ"
        assert cd.kiem_cau_truc(md)["canh_bao"] == []

    def test_dung_o_phu_luc(self):
        md = "Điều 1. A\n\nPHỤ LỤC I\n\nĐiều 72 Luật Đầu tư"
        assert cd.kiem_cau_truc(md)["so_dieu"] == 1


class TestKhopTu:
    def test_mot_tu_khac(self):
        kq = cd.khop_tu("cơ sở được uỷ quyền", "cơ sở được ủy quyền")
        assert kq["ty_le"] == 0.8 and kq["khac"] == [("uỷ", "ủy")]

    def test_bang_bo_dau_ke(self):
        assert cd.khop_tu("| A | B |\n| --- | --- |", "A B")["ty_le"] == 1.0

    def test_doan_nam_trong_ban_dai(self):
        assert cd.khop_tu("hai ba", "một hai ba bốn")["ty_le"] == 1.0

    def test_rong(self):
        assert cd.khop_tu("", "a")["ty_le"] == 0.0


VAN_BAN_MAU = ("Điều 1. A\n\n1. Gồm:\n\na) m\n\nb) n\n\n2. y\n\n"
               "Điều 2. B\n\n1. x:\n\na) m\n\nb) n\n\nc) p\n\nĐiều 3. C\n\nnội dung")


def test_van_ban_mau_khong_canh_bao():
    assert cd.kiem_cau_truc(VAN_BAN_MAU)["canh_bao"] == []


@pytest.mark.parametrize("cu,moi,bao", [
    ("Điều 2. B", "Điều 5. B", "dãy Điều đứt"),  # nhảy số Điều
    ("Điều 3. C", "Điều 2. C", "dãy Điều đứt"),  # lặp số Điều
    ("2. y", "3. y", "dãy khoản đứt"),  # nhảy khoản
    ("b) n\n\nc) p", "c) n\n\nc) p", "dãy điểm đứt"),  # nhảy điểm
    ("a) m\n\nb) n\n\n2. y", "1. m\n\n2. n\n\n2. y", "dãy khoản đứt"),  # mất dãy điểm a, b
])
def test_dot_bien_cau_truc_hong_phai_co_canh_bao(cu, moi, bao):
    assert cu in VAN_BAN_MAU
    canh_bao = cd.kiem_cau_truc(VAN_BAN_MAU.replace(cu, moi, 1))["canh_bao"]
    assert any(bao in c for c in canh_bao), canh_bao


def test_dot_bien_diem_thanh_so_sau_khoan_khac():
    md = VAN_BAN_MAU.replace("2. y", "2. Gồm:\n\n1. m\n\n2. n", 1)
    assert any("điểm a, b, c" in c for c in cd.kiem_cau_truc(md)["canh_bao"])


def test_dot_bien_mat_dau_tieng_viet_duoi_san(tmp_path):
    """Bản đọc mất dấu như RapidOCR phải bị đưa cho người xem."""
    tc = tmp_path / "tc.md"
    tc.write_text("Điều 1. Phạm vi điều chỉnh của Luật này", encoding="utf-8")
    kq = cd.lap_bao_cao("Dieu 1. Pham vi dieu chinh cua Luat nay", tmp_path / "vb.md", "x", "pdf", tham_chieu=tc)
    assert kq["doi_chieu"]["ty_le"] < cd.SAN_KHOP_TU and kq["can_nguoi_xem"] is True


def test_dot_bien_mot_tu_sai_trong_ban_ngan_van_bi_bat(tmp_path):
    tc = tmp_path / "tc.md"
    tc.write_text("thời hạn 30 ngày", encoding="utf-8")
    kq = cd.lap_bao_cao("thời hạn 80 ngày", tmp_path / "vb.md", "x", "pdf", tham_chieu=tc)
    assert kq["can_nguoi_xem"] is True


def test_dot_bien_trang_chu_tren_anh_phai_co_nguoi_xem(tmp_path):
    kq = cd.lap_bao_cao("Điều 1. A", tmp_path / "vb.md", "x", "pdf", [{"trang": 1, "loai": "chu_tren_anh", "so_ky_tu": 900}])
    assert kq["can_nguoi_xem"] is True


def test_dot_bien_docx_cat_cut_chua_xong(tmp_path):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", "<x/>" * 1000)
    p.write_bytes(p.read_bytes()[:40])
    assert not cd.docx_da_luu_xong(p)


class TestGhep:
    def _chuan_bi(self, tmp_path, md):
        p = tmp_path / "vb.md"
        p.write_text(md, encoding="utf-8")
        cd.lap_bao_cao(md, p, "vb.pdf", "pdf", [{"trang": 1, "loai": "scan", "so_ky_tu": 0}])
        return p

    def test_con_trang_cho_la_can_nguoi_xem(self, tmp_path):
        p = self._chuan_bi(tmp_path, cd.DAU_CHO.format(1))
        assert cd.ghep(p)["can_nguoi_xem"] is True
        assert cd.DAU_CHO.format(1) in p.read_text(encoding="utf-8")

    def test_ghep_du_trang(self, tmp_path):
        p = self._chuan_bi(tmp_path, cd.DAU_CHO.format(1))
        thu = tmp_path / "doc-trang" / "vb"
        thu.mkdir(parents=True)
        (thu / "trang-001.md").write_text("Điều 1. A", encoding="utf-8")
        kq = cd.ghep(p)
        assert kq["trang_cho_doc"] == [] and kq["can_nguoi_xem"] is False
        assert json.loads(p.with_suffix(".bao-cao.json").read_text(encoding="utf-8"))["cau_truc"]["so_dieu"] == 1

    def test_duoi_san_khop_tu_la_can_nguoi_xem(self, tmp_path):
        tc = tmp_path / "tc.md"
        tc.write_text("một hai ba", encoding="utf-8")
        p = tmp_path / "vb.md"
        kq = cd.lap_bao_cao("một hai bốn", p, "x", "docx", tham_chieu=tc)
        assert kq["can_nguoi_xem"] is True
