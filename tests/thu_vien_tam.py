"""tests/thu_vien_tam.py
Hỗ trợ kiểm thử sau khi đường ống đọc tệp gốc từ thư viện của kho (L4a, KHO-02 mục 14): dựng bản sao tạm
`<tmp>/source/luat-dau-tu/<doc_id>/<tệp đường ống đọc>` từ thư viện để các kiểm thử đột biến (sửa 1 byte tệp gốc…)
chạy trên bản sao, không chạm thư viện. Không phải tệp kiểm thử (không có hàm test_)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.thu_vien as thu_vien


def tep_goc(doc_id: str) -> Path:
    """Tệp gốc thật của văn bản trong thư viện."""
    return thu_vien.tep_goc_theo_doc_id(doc_id)


def dung_source_tam(tmp: Path) -> Path:
    """Chép các tệp đường ống đọc của mọi văn bản trong metadata.json vào <tmp>/source/luat-dau-tu/<doc_id>/."""
    goc = tmp / "source" / "luat-dau-tu"
    meta = json.loads((PROJECT_ROOT / "data" / "config" / "metadata.json").read_text(encoding="utf-8"))
    for did in meta:
        (goc / did).mkdir(parents=True, exist_ok=True)
        for tep, _ in thu_vien.tep_doc_theo_meta(did, meta[did]):
            shutil.copy2(tep, goc / did / tep.name)
    return goc


def chep_thu_vien_tam(tmp: Path) -> Path:
    """Chép toàn bộ thư viện thật sang <tmp>/thu-vien để kiểm thử đột biến sửa tệp gốc; trả về gốc bản sao.
    Dùng kèm biến môi trường THU_VIEN_VBPL=<gốc bản sao> cho tiến trình con."""
    goc = thu_vien.goc_thu_vien()
    dst = tmp / "thu-vien"
    shutil.copytree(goc, dst)
    return dst
