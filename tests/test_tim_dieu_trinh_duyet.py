"""tests/test_tim_dieu_trinh_duyet.py
N2 (K3b, 13/11/2026) trong TRÌNH DUYỆT THẬT, trang đã dựng mở bằng file:// (như người dùng mở cổng): ô «Tìm Điều theo
câu hỏi» (docs/js/tim_dieu_web.js) không gọi AI, không tải gì ngoài máy; chỉ mục chỉ nạp khi mở ô; kết quả giống hệt
scripts/tim_dieu.py (cùng danh sách Điều, cùng thứ tự); mỗi Điều có tình trạng tại ngày tra và liên kết tới đúng neo có
thật trên trang. Kiểm thử đơn vị cùng việc (ngang hàng 62 câu + sinh tự động, đột biến): tests/test_loi_tim.py.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys

import pytest

from browser_helper import BrowserProcess, PAGE_READY_JS, site_page_url, wait_until
from cdp_eval import SimpleWebSocket

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import tim_dieu

CAU = "Thu hồi đất để thực hiện dự án đầu tư thì cơ quan nào quyết định?"
NGAY = "2026-11-13"


class Trang:
    def __init__(self, ws):
        self.ws, self.n = ws, 2000

    def js(self, bieu_thuc: str, cho: bool = False):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": "Runtime.evaluate",
                                 "params": {"expression": bieu_thuc, "returnByValue": True, "awaitPromise": cho}}))
        while True:
            tra = self.ws.recv()
            if tra is None:
                return None
            du = json.loads(tra)
            if du.get("id") == self.n:
                kq = du.get("result", {})
                if kq.get("exceptionDetails"):
                    raise AssertionError("lỗi JS: " + json.dumps(kq["exceptionDetails"], ensure_ascii=False)[:500])
                return kq.get("result", {}).get("value")


@pytest.fixture(scope="module")
def trang():
    proc = BrowserProcess(site_page_url("L31-2024-QH15"))
    ws = None
    try:
        host, port, path = proc.ws_endpoint()
        ws = SimpleWebSocket(host, port, path)
        t = Trang(ws)
        assert wait_until(t.js, PAGE_READY_JS + " && !!document.getElementById('tim-dieu-btn')", timeout=20), \
            "trang không sẵn sàng"
        yield t
    finally:
        if ws is not None:
            ws.close()
        proc.close()


TIM = r"""
(async () => {
  const truoc = !!window.__CHI_MUC_TIM__;
  window.__GOI_MANG__ = 0;
  const f0 = window.fetch; window.fetch = function () { window.__GOI_MANG__++; return f0.apply(this, arguments); };
  document.getElementById('tim-dieu-btn').click();
  const p = document.getElementById('tim-dieu-panel');
  p.querySelector('.td-cau').value = %s;
  p.querySelector('.td-ngay').value = %s;
  p.querySelector('.td-nut-tim').click();
  for (let i = 0; i < 200 && !p.querySelector('.td-dieu'); i++) await new Promise(r => setTimeout(r, 50));
  const dieu = [...p.querySelectorAll('.td-dieu')];
  return {
    truoc, sau: !!window.__CHI_MUC_TIM__, mo: p.classList.contains('open'), goi: window.__GOI_MANG__,
    ma: dieu.map(li => li.getAttribute('data-ma')),
    tinh_trang: dieu.map(li => li.querySelector('.td-tinh-trang').textContent),
    lien_ket: dieu.map(li => li.querySelector('a.td-lien-ket').href),
    ngoai: performance.getEntriesByType('resource').map(e => e.name).filter(n => /^https?:/i.test(n))
  };
})()
"""


def test_tim_dieu_khong_goi_mang_nap_chi_muc_khi_mo_va_giong_tim_dieu_py(trang):
    kq = trang.js(TIM % (json.dumps(CAU, ensure_ascii=False), json.dumps(NGAY)), cho=True)
    assert kq["truoc"] is False, "chỉ mục Tìm Điều phải nạp khi mở ô, không nạp sẵn trên trang"
    assert kq["sau"] is True and kq["mo"] is True
    assert kq["goi"] == 0 and kq["ngoai"] == [], kq["ngoai"]
    kho = tim_dieu.nap()
    py = kho.tim(CAU, date.fromisoformat(NGAY), date.fromisoformat(NGAY))
    assert kq["ma"] == [r["ma"] for r in py["ket_qua"]] and len(kq["ma"]) >= 8
    assert all(t.startswith("Tại 13/11/2026: văn bản ") for t in kq["tinh_trang"])
    trang_vb = tim_dieu.trang_van_ban()
    for ma, href in zip(kq["ma"], kq["lien_ket"]):
        tep, _, neo = href.partition("#")
        assert tep.endswith("/" + trang_vb[ma.split("::")[0]]) and neo == ma.replace("::", "-"), (ma, href)


def test_lien_ket_ket_qua_tro_toi_neo_co_that(trang):
    kq = trang.js(r"""
    (() => [...document.querySelectorAll('#tim-dieu-panel a.td-lien-ket')]
       .filter(a => a.href.split('#')[0] === location.href.split('#')[0])
       .map(a => [a.href.split('#')[1], !!document.getElementById(a.href.split('#')[1])]))()
    """)
    assert kq and all(co for _, co in kq), kq
