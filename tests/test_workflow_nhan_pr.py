"""
tests/test_workflow_nhan_pr.py — kiểm tĩnh hai workflow Actions sau D1 (Duet PR #6 phát hiện 1, 2).

- nhan-pr.yml: gắn nhãn bằng mã của main — chỉ sự kiện pull_request_target/workflow_run, không checkout mã PR,
  không ghép chuỗi do PR kiểm soát vào lệnh bằng ${{ }}, quyền tối thiểu, dùng chon_nhan.py và so_ca_voi_main.py.
- kiem-thu-windows.yml: không còn quyền ghi nhãn, luôn chạy phép «ca bỏ qua» với tệp nền bỏ qua; job cong-nhanh-2b (O2)
  chạy cổng nhanh 2b có --kho, xét bằng xet_cong_nhanh_ci.py, không truyền danh sách từ cấm.
Mỗi phép có ca cố ý sai (đột biến nội dung YAML) phải trượt.
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NHAN = ROOT / ".github" / "workflows" / "nhan-pr.yml"
KIEM = ROOT / ".github" / "workflows" / "kiem-thu-windows.yml"

# Trường do người mở PR kiểm soát: không được nằm trong ${{ }} của nhan-pr.yml.
CHUOI_PR = re.compile(r"\$\{\{[^}]*(head_branch|head_ref|\.title|\.body|display_title|head_commit|\.label|"
                      r"pull_request\.head\.(ref|sha)|workflow_run\.head_repository\.(name|description))[^}]*\}\}")


def _su_kien(wf: dict) -> dict:
    return wf.get("on", wf.get(True))  # PyYAML đọc khóa `on` thành True


def loi_nhan_pr(chu: str) -> list[str]:
    loi = []
    wf = yaml.safe_load(chu)
    sk = _su_kien(wf) or {}
    if set(sk) - {"pull_request_target", "workflow_run"}:
        loi.append(f"sự kiện ngoài pull_request_target/workflow_run: {sorted(set(sk))}")
    if wf.get("permissions") != {}:
        loi.append("permissions cấp workflow phải là {}")
    for ten, job in (wf.get("jobs") or {}).items():
        quyen = job.get("permissions") or {}
        if any(v == "write" and k != "pull-requests" for k, v in quyen.items()):
            loi.append(f"{ten}: quyền ghi ngoài pull-requests: {quyen}")
        for b in job.get("steps") or []:
            if "actions/checkout" in str(b.get("uses", "")):
                w = b.get("with") or {}
                if w.get("ref") != "${{ github.event.repository.default_branch }}" or w.get("repository"):
                    loi.append(f"{ten}: checkout không phải nhánh mặc định của chính repo: {w}")
                if w.get("persist-credentials") is not False:
                    loi.append(f"{ten}: checkout phải persist-credentials: false")
    for m in CHUOI_PR.finditer(chu):
        loi.append(f"ghép chuỗi do PR kiểm soát: {m.group(0)}")
    gan = (wf.get("jobs") or {}).get("gan-nhan") or {}
    lenh = " ".join(str(b.get("run", "")) for b in gan.get("steps") or [])
    for can in ("chon_nhan.py", "so_ca_voi_main.py", "previous_filename", "--so-tep-pr", ".head.sha == $s", "d: .patch",
                "--nhanh-tep", "labels/kiem-thu-xanh"):
        if can not in lenh:
            loi.append(f"gan-nhan thiếu {can}")
    if "checkout" in str((wf.get("jobs") or {}).get("go-nhan")):
        loi.append("go-nhan không được checkout")
    go = " ".join(str(b.get("run", "")) for b in ((wf.get("jobs") or {}).get("go-nhan") or {}).get("steps") or [])
    for nhan in ("labels/cho-duet", "labels/kiem-thu-xanh"):  # D12: commit mới gỡ cả hai nhãn báo kiểm thử xanh
        if nhan not in go:
            loi.append(f"go-nhan không gỡ {nhan}")
    return loi


def loi_kiem_thu(chu: str) -> list[str]:
    loi = []
    wf = yaml.safe_load(chu)
    if "pull-requests" in chu:
        loi.append("kiem-thu-windows còn quyền pull-requests (nhãn phải do nhan-pr gắn)")
    if wf.get("permissions") != {"contents": "read"}:
        loi.append("permissions phải chỉ contents: read")
    lenh = " ".join(str(b.get("run", "")) for j in wf["jobs"].values() for b in j.get("steps") or [])
    for can in ("--bo-qua tests/nen/bo-qua-windows-ci.txt", "--bo-qua-goc", "HEAD^1:tests/nen/bo-qua-windows-ci.txt", "--log-pytest", "Tee-Object -FilePath"):
        if can not in lenh:
            loi.append(f"thiếu {can}")
    # O1: dựng dữ liệu (như C1 của cổng) TRƯỚC pytest, dựng hỏng thì dừng
    if "scripts/build_all.py --clean" not in lenh:
        loi.append("thiếu bước dựng scripts/build_all.py --clean")
    elif lenh.index("scripts/build_all.py --clean") > lenh.index("-m pytest tests"):
        loi.append("bước dựng phải chạy trước pytest")
    elif "$LASTEXITCODE -ne 0" not in lenh[:lenh.index("-m pytest tests")]:
        loi.append("bước dựng phải dừng khi build_all.py trả mã khác 0")
    loi += loi_cong_nhanh(wf)
    return loi


def loi_cong_nhanh(wf: dict) -> list[str]:
    """O2: job cong-nhanh-2b chạy scripts/kiem_cong.py --gd 2b --nhanh có --kho, rồi xet_cong_nhanh_ci.py (bước xét
    không được continue-on-error); không đâu trong workflow truyền danh sách từ cấm (D:\\BAO-MAT không lên GitHub)."""
    loi = []
    job = (wf.get("jobs") or {}).get("cong-nhanh-2b")
    if not job:
        return ["thiếu job cong-nhanh-2b (O2)"]
    buoc = job.get("steps") or []
    chay_cong = [b for b in buoc if "scripts/kiem_cong.py --gd 2b --nhanh" in str(b.get("run", ""))]
    xet = [b for b in buoc if "xet_cong_nhanh_ci.py --bao-cao" in str(b.get("run", ""))]
    if not chay_cong:
        loi.append("cong-nhanh-2b không chạy scripts/kiem_cong.py --gd 2b --nhanh")
    elif "--kho" not in str(chay_cong[0].get("run")):
        loi.append("cong-nhanh-2b thiếu --kho (B2, B8 sẽ CHƯA KIỂM)")
    if not xet:
        loi.append("cong-nhanh-2b không xét báo cáo bằng xet_cong_nhanh_ci.py")
    elif "--nen tests/nen/kiem-thu-windows-ci.txt" not in str(xet[0].get("run")):
        loi.append("bước xét cổng nhanh phải so A6 với tệp nền tests/nen/kiem-thu-windows-ci.txt")
    elif xet[0].get("continue-on-error") or job.get("continue-on-error"):
        loi.append("bước xét cổng nhanh (và job) không được continue-on-error")
    elif "if" in xet[0]:
        loi.append("bước xét cổng nhanh không được có điều kiện if (phải luôn chạy khi bước trước đạt)")
    elif chay_cong and buoc.index(xet[0]) < buoc.index(chay_cong[0]):
        loi.append("bước xét phải chạy sau bước cổng nhanh")
    # Quét mọi chỗ của workflow (env cấp workflow, job, bước — cả tên khóa lẫn giá trị; with:; run:), trừ chú thích.
    if any(m in yaml.safe_dump(wf, allow_unicode=True) for m in ("--tu-cam", "LEGAL_TU_CAM", "tu-cam.txt", "TU_CAM")):
        loi.append("workflow không được truyền danh sách từ cấm (A5 chỉ kiểm trên máy dựng)")
    return loi


def test_nhan_pr_that_dat():
    assert loi_nhan_pr(NHAN.read_text(encoding="utf-8")) == []


def test_kiem_thu_windows_that_dat():
    assert loi_kiem_thu(KIEM.read_text(encoding="utf-8")) == []


def test_ten_workflow_kiem_thu_khop_su_kien_workflow_run():
    wf_nhan = yaml.safe_load(NHAN.read_text(encoding="utf-8"))
    wf_kiem = yaml.safe_load(KIEM.read_text(encoding="utf-8"))
    assert _su_kien(wf_nhan)["workflow_run"]["workflows"] == [wf_kiem["name"]]
    tai = [b for j in wf_kiem["jobs"].values() for b in j["steps"] if "upload-artifact" in str(b.get("uses", ""))]
    assert tai and tai[0]["with"]["name"] in str(wf_nhan["jobs"]["gan-nhan"])


def test_dot_bien_nhan_pr():
    goc = NHAN.read_text(encoding="utf-8")
    dot_bien = {
        "chạy trên pull_request (mã PR)": goc.replace("  pull_request_target:\n", "  pull_request:\n", 1),
        "checkout mã PR": goc.replace("${{ github.event.repository.default_branch }}",
                                      "${{ github.event.workflow_run.head_sha }}"),
        "ghép tên nhánh PR": goc.replace("RUN_SHA: ${{ github.event.workflow_run.head_sha }}",
                                         "RUN_SHA: ${{ github.event.workflow_run.head_branch }}"),
        "quyền ghi mã": goc.replace("      contents: read\n      actions: read\n",
                                    "      contents: write\n      actions: read\n"),
        "bỏ tên cũ khi đổi tên": goc.replace(", p: .previous_filename", ""),
        "bỏ kiểm đầu PR": goc.replace(".head.sha == $s", "true"),
        "giữ credential": goc.replace("persist-credentials: false", "persist-credentials: true"),
        "bỏ diff khỏi đầu vào chọn nhãn": goc.replace(", s: .status, d: .patch", ""),
        "bỏ tên nhánh khỏi chọn nhãn (D12)": goc.replace(' --nhanh-tep "$T/nhanh-$PR.txt"', ""),
        "go-nhan không gỡ kiem-thu-xanh (D12)": goc.replace(
            '          gh api -X DELETE "repos/$GH_REPO/issues/$PR/labels/kiem-thu-xanh" > /dev/null 2>&1 || echo "PR chưa có nhãn kiem-thu-xanh."\n', ""),
        "ghép tên nhánh vào lệnh (D12)": goc.replace("RUN_ID: ${{ github.event.workflow_run.id }}",
                                                     "RUN_ID: ${{ github.event.workflow_run.head_branch }}"),
    }
    for ten, chu in dot_bien.items():
        assert chu != goc, f"đột biến không áp được: {ten}"
        assert loi_nhan_pr(chu), f"đột biến không bị bắt: {ten}"


def test_dot_bien_kiem_thu_windows():
    goc = KIEM.read_text(encoding="utf-8")
    dot_bien = {
        "bỏ phép ca bỏ qua": goc.replace(" --bo-qua tests/nen/bo-qua-windows-ci.txt", ""),
        "bỏ đối chiếu dòng tổng kết": goc.replace(' --log-pytest "${{ runner.temp }}\\pytest.log"', ""),
        "thêm quyền ghi nhãn": goc.replace("permissions:\n  contents: read\n",
                                           "permissions:\n  contents: read\n  pull-requests: write\n"),
        "bỏ bước dựng (O1)": goc.replace("scripts/build_all.py --clean", "scripts/build_all.py"),
        "dựng hỏng vẫn chạy tiếp (O1)": goc.replace(
            '          if ($LASTEXITCODE -ne 0) { Write-Output "::error::build_all.py --clean trả mã $($LASTEXITCODE): dựng hỏng (C1)."; exit 1 }\n', ""),
        "bỏ job cổng nhanh (O2)": goc.replace("  cong-nhanh-2b:", "  cong-nhanh-khac:"),
        "cổng nhanh không --kho (O2)": goc.replace(' --nhanh --kho "${{ runner.temp }}\\kho"', " --nhanh"),
        "bỏ bước xét (O2)": goc.replace("xet_cong_nhanh_ci.py --bao-cao", "xet_cong_nhanh_ci.py --help --bao-cao-cu"),
        "bước xét bỏ qua lỗi (O2)": goc.replace(
            "      - name: Xét cổng nhanh", "      - continue-on-error: true\n        name: Xét cổng nhanh"),
        "bước xét không so tệp nền (O2)": goc.replace(" --nen tests/nen/kiem-thu-windows-ci.txt", " --nen tests/nen/khac.txt"),
        "truyền danh sách từ cấm (O2)": goc.replace(" --nhanh --kho", " --nhanh --tu-cam tu.txt --kho"),
        "từ cấm qua env cấp job (O2)": goc.replace("    timeout-minutes: 120\n",
                                                   "    timeout-minutes: 120\n    env:\n      LEGAL_TU_CAM: x.txt\n"),
        "từ cấm qua giá trị env của bước (O2)": goc.replace("          PYTHONIOENCODING: utf-8\n",
                                                            "          PYTHONIOENCODING: utf-8\n          X: ${{ secrets.TU_CAM }}\n"),
        "bước xét có if (O2)": goc.replace("      - name: Xét cổng nhanh", "      - if: false\n        name: Xét cổng nhanh"),
        "job cổng nhanh bỏ qua lỗi (O2)": goc.replace("    timeout-minutes: 120\n",
                                                      "    timeout-minutes: 120\n    continue-on-error: true\n"),
    }
    for ten, chu in dot_bien.items():
        assert chu != goc, f"đột biến không áp được: {ten}"
        assert loi_kiem_thu(chu), f"đột biến không bị bắt: {ten}"
