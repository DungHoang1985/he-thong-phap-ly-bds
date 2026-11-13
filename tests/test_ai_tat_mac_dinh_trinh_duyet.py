"""tests/test_ai_tat_mac_dinh_trinh_duyet.py
S8 của đợt K3 (13/11/2026) kiểm trong TRÌNH DUYỆT THẬT, trang đã dựng mở bằng file:// (như người dùng mở cổng):
  1. Mặc định: nạp trang (kể cả khi localStorage còn khóa kiểu cũ — bị xoá), mở khung trợ lý, gõ, bấm Gửi → không lệnh
     fetch nào, không tài nguyên http(s) nào được tải; hộp «AI đang tắt» hiện.
  2. Bật chủ động: chưa tick thì bấm bật không có tác dụng; tick + bật + chọn OpenRouter + nhập khóa → gửi đúng 1 lần;
     lệnh gọi không có HTTP-Referer, có referrerPolicy no-referrer và credentials omit, có provider.data_collection
     = deny, không chứa đường dẫn trang hay chữ đã gõ ở ô tìm (?highlight=); khóa chỉ ở sessionStorage. Tắt AI → khóa
     của phiên bị xoá, gửi lại không gọi.
  3. Lịch sử điều hướng gieo độc trong sessionStorage (javascript:, //máy-chủ-lạ, thẻ img/svg trong chữ) → sau khi tải
     lại: không liên kết nào ra ngoài trang, không phần tử img/svg/onerror nào sinh từ dữ liệu.
Lệnh fetch được thay bằng bộ ghi trong trang (mã trợ lý gọi fetch toàn cục lúc gửi) — không có lệnh nào ra mạng thật.
Kiểm thử đơn vị cùng việc: tests/test_ai_tat_mac_dinh.js (DOM giả, có đột biến).
"""

from __future__ import annotations

import json

import pytest

from browser_helper import BrowserProcess, PAGE_READY_JS, site_page_url, wait_until
from cdp_eval import SimpleWebSocket

KHOA = "khoa-gia-cua-phien-k3"


class Trang:
    def __init__(self, ws):
        self.ws = ws
        self.n = 1000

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

    def cho_san_sang(self):
        assert wait_until(self.js, PAGE_READY_JS + " && !!document.getElementById('legal-ai-btn')", timeout=20), \
            "trang không sẵn sàng"

    def _thu(self, bieu_thuc: str):
        """Như js() nhưng trả None khi trang đang chuyển (ngữ cảnh cũ đã huỷ) — để dùng với wait_until."""
        try:
            return self.js(bieu_thuc)
        except AssertionError:
            return None

    def tai_lai(self):
        self.js("window.__TRANG_CU__ = true; setTimeout(() => location.reload(), 0); true")
        assert wait_until(self._thu, "!window.__TRANG_CU__ && document.readyState === 'complete'", timeout=20), \
            "trang không tải lại"
        assert wait_until(self._thu, PAGE_READY_JS + " && !!document.getElementById('legal-ai-btn')", timeout=20), \
            "trang không sẵn sàng sau khi tải lại"


GHI_FETCH = r"""
(() => {
  window.__GHI_FETCH__ = [];
  window.fetch = async (u, o) => {
    const ban = Object.assign({}, o || {});
    delete ban.signal;
    window.__GHI_FETCH__.push({ url: String(u), opt: JSON.parse(JSON.stringify(ban)) });
    const than = JSON.stringify({ candidates: [{ content: { parts: [{ text: 'Trả lời giả.' }] } }],
      choices: [{ message: { content: 'Trả lời giả.' } }] });
    return new Response(than, { status: 200, headers: { 'Content-Type': 'application/json' } });
  };
  return true;
})()
"""

MO_KHUNG_GUI = r"""
(async () => {
  const p = document.getElementById('legal-ai-panel');
  if (!p.classList.contains('open')) document.getElementById('legal-ai-btn').click();
  const o = p.querySelector('textarea.lai-input');
  o.value = 'Điều kiện chuyển nhượng dự án đầu tư là gì?';
  o.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
  o.value = 'Điều kiện chuyển nhượng dự án đầu tư là gì?';
  p.querySelector('button.lai-send').click();
  await new Promise(r => setTimeout(r, 300));
  return { goi: window.__GHI_FETCH__.length,
           batbox: getComputedStyle(p.querySelector('.lai-batbox')).display };
})()
"""


@pytest.fixture(scope="module")
def trang():
    proc = BrowserProcess(site_page_url("L143-2025-QH15", query="highlight=cau-da-go-o-tim", fragment="L143-2025-QH15-D8"))
    ws = None
    try:
        host, port, path = proc.ws_endpoint()
        ws = SimpleWebSocket(host, port, path)
        t = Trang(ws)
        t.cho_san_sang()
        yield t
    finally:
        if ws is not None:
            ws.close()
        proc.close()


def test_mac_dinh_khong_goi_mang_va_xoa_khoa_kieu_cu(trang):
    trang.js("localStorage.setItem('gemini_api_key', 'khoa-kieu-cu'); localStorage.setItem('openrouter_api_key', 'khoa-kieu-cu'); true")
    trang.tai_lai()
    assert trang.js("[localStorage.getItem('gemini_api_key'), localStorage.getItem('openrouter_api_key')]") == [None, None]
    trang.js(GHI_FETCH)
    kq = trang.js(MO_KHUNG_GUI, cho=True)
    assert kq == {"goi": 0, "batbox": "block"}, kq
    tai_ngoai = trang.js("performance.getEntriesByType('resource').map(e => e.name).filter(n => /^https?:/i.test(n))")
    assert tai_ngoai == [], tai_ngoai


def test_bat_chu_dong_gui_mot_lan_khong_lo_thong_tin_may(trang):
    trang.tai_lai()
    trang.js(GHI_FETCH)
    kq = trang.js(r"""
    (async () => {
      const p = document.getElementById('legal-ai-panel');
      if (!p.classList.contains('open')) document.getElementById('legal-ai-btn').click();
      const nutBat = p.querySelector('button.lai-bat-btn');
      nutBat.click();                                   // chưa tick
      const batKhiChuaTick = sessionStorage.getItem('legal_ai_bat');
      p.querySelector('input.lai-bat-tick').click();    // tick đã đọc cảnh báo
      nutBat.click();
      const chon = p.querySelector('.lai-keybox select');
      chon.value = 'openrouter';
      chon.dispatchEvent(new Event('change'));
      p.querySelector('input.lai-key-input').value = '""" + KHOA + r"""';
      [...p.querySelectorAll('.lai-keybox button')].find(b => /Lưu cài đặt/.test(b.textContent)).click();
      const o = p.querySelector('textarea.lai-input');
      o.value = 'Điều kiện chuyển nhượng dự án đầu tư là gì?';
      p.querySelector('button.lai-send').click();
      for (let i = 0; i < 50 && !window.__GHI_FETCH__.length; i++) await new Promise(r => setTimeout(r, 100));
      await new Promise(r => setTimeout(r, 300));
      const goi = window.__GHI_FETCH__.slice();
      const kho = (s) => Object.keys(s).map(k => s.getItem(k) || '');
      const khoaLocal = kho(localStorage).some(v => v.includes('""" + KHOA + r"""'));
      const khoaSession = kho(sessionStorage).some(v => v.includes('""" + KHOA + r"""'));
      p.querySelector('button.lai-tat-ai').click();     // tắt AI
      const khoaSauTat = kho(sessionStorage).some(v => v.includes('""" + KHOA + r"""'));
      o.value = 'Hồ sơ đề nghị chấp thuận chủ trương đầu tư gồm gì?';
      p.querySelector('button.lai-send').click();
      await new Promise(r => setTimeout(r, 300));
      return { batKhiChuaTick, goi, khoaLocal, khoaSession, khoaSauTat, goiSauTat: window.__GHI_FETCH__.length,
               trang: location.href };
    })()
    """, cho=True)
    assert kq["batKhiChuaTick"] is None, "chưa tick mà bấm bật vẫn bật"
    assert len(kq["goi"]) == 1, kq["goi"]
    g = kq["goi"][0]
    assert "openrouter.ai" in g["url"]
    tieu_de = {k.lower() for k in (g["opt"].get("headers") or {})}
    assert not any("referer" in k for k in tieu_de), tieu_de
    assert g["opt"].get("referrerPolicy") == "no-referrer" and g["opt"].get("credentials") == "omit", g["opt"]
    than = json.loads(g["opt"]["body"])
    assert than.get("provider", {}).get("data_collection") == "deny", than.get("provider")
    lenh = json.dumps(g, ensure_ascii=False)
    assert "cau-da-go-o-tim" not in lenh and "ma-nguon" not in lenh and "file:" not in lenh, "lệnh gọi lộ địa chỉ trang"
    assert kq["khoaLocal"] is False and kq["khoaSession"] is True and kq["khoaSauTat"] is False, kq
    assert kq["goiSauTat"] == 1, "đã tắt AI mà vẫn gọi mạng"


def test_lich_su_dieu_huong_gieo_doc_khong_sinh_lien_ket_ra_ngoai(trang):
    doc = [
        {"href": "javascript:alert(document.title)", "docId": "<img src=x onerror=alert(1)>", "fragment": "<b>x</b>"},
        {"href": "//may-chu-la.example/x", "docId": "B", "fragment": "B"},
        {"href": "/\\may-chu-la.example/x", "docId": "C", "fragment": "C"},
        {"href": "/khong-ton-tai.html#X", "docId": "<svg onload=alert(2)>", "fragment": "<img src=y onerror=alert(3)>"},
    ]
    trang.js("sessionStorage.setItem('legal_nav_history', " + json.dumps(json.dumps(doc)) + "); true")
    trang.tai_lai()
    kq = trang.js(r"""
    (() => {
      const bang = document.getElementById('legal-nav-history');
      const lk = bang ? [...bang.querySelectorAll('a')] : [];
      return {
        coBang: !!bang,
        lienKetLa: lk.filter(a => a.protocol !== location.protocol || a.host !== location.host
                                   || /^(\/\/|\/\\|javascript:)/i.test(a.getAttribute('href') || '')).map(a => a.getAttribute('href')),
        theDoc: bang ? bang.querySelectorAll('img, svg, b, [onerror], [onload]').length : 0,
        chuDoc: bang ? /<img|<svg/.test(bang.textContent) : false
      };
    })()
    """)
    assert kq["coBang"], kq
    assert kq["lienKetLa"] == [], kq
    assert kq["theDoc"] == 0, kq
