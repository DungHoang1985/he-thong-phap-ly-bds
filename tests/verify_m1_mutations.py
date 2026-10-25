"""Empirical mutation testing verification harness for Milestone 1.

Tests sensitivity of tests/test_m1_staging.py against:
- Mutation A: 'số' in followers_close
- Mutation B: counts_verified_by_human == False
- Mutation C1: Duplicated alias across documents (cross-doc collision)
- Mutation C2: Duplicated alias within same document (intra-doc duplicate)
- Mutation D: 1 corrupted byte in staged DOCX (SHA-256 changed)
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import tests.thu_vien_tam as thu_vien_tam


def run_mutation_test(name: str, mutator_fn) -> dict:
    print(f"\n=======================================================")
    print(f"RUNNING: {name}")
    print(f"=======================================================")
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for folder in ["data", "scripts", "tests"]:
            shutil.copytree(ROOT / folder, tmp / folder)
        thu_vien_tam_goc = thu_vien_tam.chep_thu_vien_tam(tmp)  # bản sao thư viện (L4a)

        # Apply mutation in isolated temp environment
        mutator_fn(tmp)

        # Run pytest inside the temp directory
        res = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_m1_staging.py", "-v"],
            cwd=tmp,
            env={**os.environ, "THU_VIEN_VBPL": str(thu_vien_tam_goc)},
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        passed = res.returncode == 0
        failed_lines = [line.strip() for line in res.stdout.splitlines() if "FAILED" in line]

        print(f"Return Code: {res.returncode} ({'FAILED as expected' if not passed else 'PASSED (UNCAUGHT!)'})")
        print(f"Failed test count: {len(failed_lines)}")
        for fl in failed_lines:
            print(f"  -> {fl}")

        # Extract assertion failure snippets
        snippets = []
        if "FAILURES" in res.stdout:
            failure_blocks = res.stdout.split("FAILURES")[1].split("short test summary info")[0]
            lines = failure_blocks.strip().splitlines()
            for line in lines:
                if line.startswith("E   ") or line.startswith("def test_"):
                    snippets.append(line.strip())
            print("Failure assertions:")
            for s in snippets[:10]:
                print(f"    {s}")

        return {
            "name": name,
            "exit_code": res.returncode,
            "detected": not passed,
            "failed_tests": failed_lines,
            "assertion_snippets": snippets[:10],
            "stdout_tail": res.stdout[-400:],
        }


def mutate_a(tmp: Path):
    """Mutation A: If followers_close in citation_rules.json includes 'số'."""
    p = tmp / "data" / "config" / "citation_rules.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["followers_close"].append("số")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_b(tmp: Path):
    """Mutation B: If counts_verified_by_human in metadata.json is false."""
    p = tmp / "data" / "config" / "metadata.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["L143-2025-QH15"]["counts_verified_by_human"] = False
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_c1(tmp: Path):
    """Mutation C1: If an alias in registry.json is duplicated across documents."""
    p = tmp / "data" / "config" / "registry.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Add alias of L143-2025-QH15 to ND96-2026-CP
    data["documents"][1]["aliases"].append("Luật Đầu tư 2025")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_c2(tmp: Path):
    """Mutation C2: If an alias in registry.json is duplicated within the same document."""
    p = tmp / "data" / "config" / "registry.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    first_alias = data["documents"][0]["aliases"][0]
    data["documents"][0]["aliases"].append(first_alias)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_d(tmp: Path):
    """Mutation D: If a staged DOCX file has 1 corrupted byte (SHA-256 changed)."""
    p = tmp / "thu-vien" / "dau-tu" / "1-qppl" / "143-2025-QH15" / "original.docx"  # bản sao thư viện
    with open(p, "r+b") as f:
        f.seek(100)
        byte = f.read(1)
        f.seek(100)
        f.write(bytes([(byte[0] ^ 0xFF)]))


def mutate_a2(tmp: Path):
    """Mutation A2: If followers_close in citation_rules.json includes 'năm'."""
    p = tmp / "data" / "config" / "citation_rules.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["followers_close"].append("năm")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_c3(tmp: Path):
    """Mutation C3: Cross-doc collision between short_names and aliases."""
    p = tmp / "data" / "config" / "registry.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Put L143's alias into ND96's short_names
    data["documents"][1]["short_names"].append("Luật Đầu tư 2025")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_e1(tmp: Path):
    """Mutation E1: Syntax-broken regex in ingest_rules.json."""
    p = tmp / "data" / "config" / "ingest_rules.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Inject bad regex
    data["by_type"]["LUAT"]["article_pattern"] = "^Điều\\s+([0-9]+"
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_e2(tmp: Path):
    """Mutation E2: Path in registry.json points to .md instead of .html."""
    p = tmp / "data" / "config" / "registry.json"
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["documents"][0]["path"] = "luat-dau-tu/L143-2025-QH15.md"
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def mutate_e3(tmp: Path):
    """Mutation E3: scripts/ids.py point_slug('đ') returns 'd' instead of 'dd'."""
    p = tmp / "scripts" / "ids.py"
    text = p.read_text(encoding="utf-8")
    text = text.replace('return "dd" if clean == "đ" else clean', 'return "d" if clean == "đ" else clean')
    p.write_text(text, encoding="utf-8")


def main():
    results = []
    # Primary required mutations A, B, C, D
    results.append(run_mutation_test("Mutation A: 'số' in followers_close", mutate_a))
    results.append(run_mutation_test("Mutation A2: 'năm' in followers_close", mutate_a2))
    results.append(run_mutation_test("Mutation B: counts_verified_by_human == False", mutate_b))
    results.append(run_mutation_test("Mutation C1: Cross-document alias collision", mutate_c1))
    results.append(run_mutation_test("Mutation C2: Intra-document alias duplicate", mutate_c2))
    results.append(run_mutation_test("Mutation C3: short_names vs aliases collision", mutate_c3))
    results.append(run_mutation_test("Mutation D: Staged DOCX 1 corrupted byte", mutate_d))
    results.append(run_mutation_test("Mutation E1: Ingest rules invalid regex pattern", mutate_e1))
    results.append(run_mutation_test("Mutation E2: Registry path ending in .md", mutate_e2))
    results.append(run_mutation_test("Mutation E3: ids.py 'đ' slug altered to 'd'", mutate_e3))

    print("\n" + "=" * 60)
    print("MUTATION SENSITIVITY SUMMARY REPORT")
    print("=" * 60)
    all_detected = True
    for r in results:
        status = "DETECTED (FAIL)" if r["detected"] else "NOT DETECTED (SILENT PASS!)"
        print(f"[{status}] {r['name']}")
        if not r["detected"]:
            all_detected = False

    print("=" * 60)
    if all_detected:
        print("OVERALL VERDICT: ALL MUTATIONS DETECTED")
    else:
        print("OVERALL VERDICT: SENSITIVITY GAPS DETECTED")
    print("=" * 60)


if __name__ == "__main__":
    main()
