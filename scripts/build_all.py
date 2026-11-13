#!/usr/bin/env python3
"""
scripts/build_all.py — 1-Command Master Pipeline Orchestrator (F25)
Authoritative implementation conforming to Implementation Plan v2.1 §20 & PROJECT.md.

8-Stage Linear Pipeline:
  Stage 1: INGEST    -> [PY, "scripts/ingest.py", "--all"]
  Stage 2: GATE1     -> [PY, "scripts/validate_structure.py", "--all"]
  Stage 3: CITE      -> [PY, "scripts/citation_engine.py", "--all"]
  Stage 4: AUDIT     -> [PY, "scripts/citation_engine.py", "--coverage-audit"]
  Stage 5: GATE3     -> [PY, "tests/test_citation_cases.py"]
  Stage 6: RENDER    -> [PY, "scripts/render_md.py", "--all"]
  Stage 7: BUILD     -> [PY, "-m", "mkdocs", "build", "--strict"]
  Stage 8: GATE2_4   -> [PY, "scripts/verify_html.py", "--all"]

Subprocess & Environment Invariants:
  - Strictly sys.executable (PATH-safe, virtualenv compatible across Windows & POSIX).
  - Strictly shell=False.
  - UTF-8 environment enforcement: {**os.environ, "PYTHONUTF8": "1"}.
  - Working directory anchored to project root directory.
  - Real-time streaming subprocess stdout/stderr with immediate flush.
  - Immediate exit on failure: if any stage returns non-zero code, print failure banner and exit code 1 immediately.

Command-Line Options:
  --clean        : Wipes generated artifacts before building (preserves human stores).
  --clean-only   : Wipes generated artifacts and exits immediately without building.
  --dry-run      : Inspects and prints all stages, commands, and target paths without executing.
  --stage <NAME> : Runs only the specified stage (case-insensitive).
  --skip-tests   : Skips test and validation stages (GATE1, AUDIT, GATE3, GATE2_4) for fast developer rebuilds.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import List, Optional, Tuple

# Safe UTF-8 console output for Windows terminal environments
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def find_project_root() -> Path:
    """Finds the project root directory by searching upward for marker files."""
    curr = Path(__file__).resolve()
    for parent in [curr.parent, *curr.parents]:
        if (parent / "PROJECT.md").exists() and (parent / "mkdocs.yml").exists():
            return parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = find_project_root()
PY = sys.executable


@dataclass(frozen=True)
class PipelineStage:
    """Specification of an orchestrated pipeline stage."""
    name: str
    description: str
    command_tokens: Tuple[str, ...]
    is_test: bool = False

    def resolve_command(self, root: Path) -> List[str]:
        """Resolves executable command tokens, handling fallback paths if needed."""
        cmd = list(self.command_tokens)
        cmd[0] = PY  # Ensure exact sys.executable

        # Dynamic fallback for GATE2_4 if scripts/verify_html.py is not yet deployed
        if self.name == "GATE2_4":
            standard_script = root / "scripts" / "verify_html.py"
            if not standard_script.exists():
                proto_script = root / ".agents" / "teamwork" / "explorer_m5_1" / "prototype_verify_html.py"
                if proto_script.exists():
                    rel_proto = proto_script.relative_to(root).as_posix()
                    cmd[1] = rel_proto

        return cmd


# Authoritative 8-Stage Pipeline Definition (Plan v2.1 §20)
PIPELINE_STAGES: Tuple[PipelineStage, ...] = (
    PipelineStage(
        name="INGEST",
        description="Ingest DOCX -> Canonical JSON (Plan v2.1 §10)",
        command_tokens=(PY, "scripts/ingest.py", "--all"),
        is_test=False,
    ),
    PipelineStage(
        name="GATE1",
        description="Gate 1 Canonical Structure & 1:1 Invariant Validator",
        command_tokens=(PY, "scripts/validate_structure.py", "--all"),
        is_test=True,
    ),
    PipelineStage(
        name="CITE",
        description="Citation Engine & Graph Generator (Plan v2.1 §11)",
        command_tokens=(PY, "scripts/citation_engine.py", "--all"),
        is_test=False,
    ),
    PipelineStage(
        name="AUDIT",
        description="Citation Engine Coverage & Zero-Orphan Audit",
        command_tokens=(PY, "scripts/citation_engine.py", "--coverage-audit"),
        is_test=True,
    ),
    PipelineStage(
        name="GATE3",
        description="Gate 3 Citation Test Suite (Gold Set & Mutations)",
        command_tokens=(PY, "tests/test_citation_cases.py"),
        is_test=True,
    ),
    PipelineStage(
        name="RENDER",
        description="Markdown Projection Engine (Plan v2.1 §12)",
        command_tokens=(PY, "scripts/render_md.py", "--all"),
        is_test=False,
    ),
    PipelineStage(
        name="BUILD",
        description="MkDocs Strict Static Site Generation (Plan v2.1 §13)",
        command_tokens=(PY, "-m", "mkdocs", "build", "--strict"),
        is_test=False,
    ),
    PipelineStage(
        name="GATE2_4",
        description="Gate 2 & 4 HTML Integrity & Citation Graph Verifier",
        command_tokens=(PY, "scripts/verify_html.py", "--all"),
        is_test=True,
    ),
)


# ==============================================================================
# CLEAN ROUTINE
# ==============================================================================

def clean_generated_artifacts(root: Path, dry_run: bool = False) -> dict[str, int]:
    """Wipes generated pipeline artifacts while strictly preserving human-authored stores.

    Wiped targets:
      - site/                     : Compiled static HTML portal
      - docs/luat-dau-tu/*.md     : Projected Markdown documents
      - data/documents/*.json     : Canonical JSON documents
      - data/citations/*.json     : Citations, graph, review_queue, candidate_queue
                                    (STRICTLY PRESERVES data/citations/review_decisions.json)
      - data/reports/*.json       : Gate validation and audit reports
    """
    stats = {
        "site_items": 0,
        "markdown_files": 0,
        "canonical_docs": 0,
        "citations_files": 0,
        "reports_files": 0,
    }

    # 1. site/ directory contents
    site_dir = root / "site"
    if site_dir.exists():
        for item in sorted(site_dir.iterdir()):
            stats["site_items"] += 1
            if not dry_run:
                try:
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
                except Exception as err:
                    print(f"[WARN] Unable to delete {item}: {err}", file=sys.stderr)

    # 2. docs/luat-dau-tu/*.md
    docs_luat = root / "docs" / "luat-dau-tu"
    if docs_luat.exists():
        for md_file in sorted(docs_luat.glob("*.md")):
            stats["markdown_files"] += 1
            if not dry_run:
                md_file.unlink()

    # 3. data/documents/*.json
    data_docs = root / "data" / "documents"
    if data_docs.exists():
        for doc_file in sorted(data_docs.glob("*.json")):
            stats["canonical_docs"] += 1
            if not dry_run:
                doc_file.unlink()

    # 4. data/citations/*.json (strictly preserving review_decisions.json)
    data_cites = root / "data" / "citations"
    if data_cites.exists():
        for c_file in sorted(data_cites.glob("*.json")):
            if c_file.name == "review_decisions.json":
                continue
            stats["citations_files"] += 1
            if not dry_run:
                c_file.unlink()

    # 5. data/reports/*.json
    data_reports = root / "data" / "reports"
    if data_reports.exists():
        for r_file in sorted(data_reports.glob("*.json")):
            stats["reports_files"] += 1
            if not dry_run:
                r_file.unlink()

    return stats


# ==============================================================================
# PIPELINE EXECUTION ENGINE
# ==============================================================================

def execute_pipeline(
    stages: List[PipelineStage],
    root: Path,
    dry_run: bool = False,
) -> int:
    """Executes a list of pipeline stages sequentially with streaming output."""
    env = {**os.environ, "PYTHONUTF8": "1"}
    # S10 (K3, 13/11/2026): một ngày tra cho cả đường ống — CITE và AUDIT (và mọi công đoạn sau) cùng một ngày, kể cả
    # khi lượt dựng vắt qua nửa đêm. Đã có LEGAL_NGAY_TRA (kiem_cong.py hoặc --ngay-tra) thì giữ.
    env.setdefault("LEGAL_NGAY_TRA", datetime.now().date().isoformat())
    total_stages = len(stages)
    stage_durations: List[Tuple[str, str, float]] = []

    print("=" * 72, flush=True)
    print("LEGAL PORTAL: 1-COMMAND MASTER PIPELINE ORCHESTRATOR", flush=True)
    print(f"Project Root: {root}", flush=True)
    print(f"Python Exec : {PY}", flush=True)
    print(f"Total Stages: {total_stages}", flush=True)
    print("=" * 72, flush=True)

    pipeline_start = time.time()

    for idx, stage in enumerate(stages, start=1):
        cmd = stage.resolve_command(root)
        cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd)

        print(f"\n[{idx}/{total_stages}] STAGE: {stage.name} — {stage.description}", flush=True)
        print(f"  Command: {cmd_str}", flush=True)
        print(f"  Working Directory: {root}", flush=True)
        print("-" * 72, flush=True)

        if dry_run:
            print(f"  [DRY-RUN] Stage {stage.name} inspection complete (execution skipped).", flush=True)
            stage_durations.append((stage.name, stage.description, 0.0))
            continue

        stage_start = time.time()
        try:
            # shell=False strictly enforced; direct streaming to console
            result = subprocess.run(cmd, cwd=root, env=env)
        except KeyboardInterrupt:
            print(f"\n[ABORTED] Pipeline execution interrupted by user during stage: {stage.name}", flush=True)
            return 130
        except Exception as exc:
            print(f"\n[FATAL] Failed to spawn subprocess for stage {stage.name}: {exc}", file=sys.stderr, flush=True)
            return 1

        stage_elapsed = time.time() - stage_start
        stage_durations.append((stage.name, stage.description, stage_elapsed))

        if result.returncode != 0:
            total_elapsed = time.time() - pipeline_start
            print("\n" + "=" * 72, flush=True)
            print(f"PIPELINE FAILED AT STAGE: {stage.name} (Exit code: {result.returncode})", flush=True)
            print(f"Stage Duration: {stage_elapsed:.2f}s | Total Elapsed: {total_elapsed:.2f}s", flush=True)
            print(f"Failed Command: {cmd_str}", flush=True)
            print("=" * 72, flush=True)
            return 1

        print(f"[{stage.name}: PASS] Elapsed: {stage_elapsed:.2f}s", flush=True)

    total_elapsed = time.time() - pipeline_start

    # Final Summary Banner
    print("\n" + "=" * 72, flush=True)
    print("PIPELINE EXECUTION SUMMARY", flush=True)
    print("=" * 72, flush=True)
    for s_name, s_desc, dur in stage_durations:
        status_label = "[DRY-RUN]" if dry_run else "[PASS]   "
        dur_str = f"({dur:5.2f}s)" if not dry_run else "( dry )"
        print(f"  {status_label} {s_name:<9} {dur_str} : {s_desc}", flush=True)

    print("-" * 72, flush=True)
    if dry_run:
        print(f"DRY RUN COMPLETE — {total_stages} stages inspected, 0 mutations performed.", flush=True)
    else:
        print(f"ALL {total_stages} STAGES PASSED SUCCESSFULLY in {total_elapsed:.2f}s (Exit 0)", flush=True)
    print("=" * 72 + "\n", flush=True)

    return 0


# ==============================================================================
# CLI PARSER & DISPATCHER
# ==============================================================================

def build_parser() -> argparse.ArgumentParser:
    """Builds and returns the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="1-Command Master Pipeline Orchestrator for Legal Portal (Plan v2.1 §20 & PROJECT.md F25)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "--clean",
        action="store_true",
        default=False,
        help="Wipe generated artifacts before building (site, docs/luat-dau-tu, data/documents, data/citations, data/reports)",
    )
    parser.add_argument(
        "--clean-only",
        action="store_true",
        default=False,
        help="Wipe generated artifacts and exit immediately without running pipeline stages",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Inspect all stages, commands, and target paths without executing mutations or subprocesses",
    )
    parser.add_argument(
        "--stage",
        type=str,
        default=None,
        metavar="STAGE_NAME",
        help="Execute only the specified stage (options: INGEST, GATE1, CITE, AUDIT, GATE3, RENDER, BUILD, GATE2_4)",
    )
    parser.add_argument(
        "--ngay-tra",
        type=str,
        default=None,
        metavar="YYYY-MM-DD",
        help="Ngày tra cho dẫn chiếu «Luật X» không số hiệu (mặc định: biến LEGAL_NGAY_TRA, rồi hôm nay)",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        default=False,
        help="Skip test and validation stages (GATE1, AUDIT, GATE3, GATE2_4) for fast developer rebuilds",
    )

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    root = PROJECT_ROOT
    if args.ngay_tra:
        # S10: kiểm định dạng ngay khi nhận; các công đoạn đọc ngày tra qua biến môi trường
        datetime.strptime(args.ngay_tra, "%Y-%m-%d")
        os.environ["LEGAL_NGAY_TRA"] = args.ngay_tra

    # 1. Handle --clean or --clean-only
    if args.clean or args.clean_only:
        print("Cleaning generated artifacts...", flush=True)
        stats = clean_generated_artifacts(root, dry_run=args.dry_run)
        prefix = "[DRY-RUN] Would remove" if args.dry_run else "Removed"
        print(f"  * {prefix} {stats['site_items']} items in site/", flush=True)
        print(f"  * {prefix} {stats['markdown_files']} markdown files in docs/luat-dau-tu/", flush=True)
        print(f"  * {prefix} {stats['canonical_docs']} canonical documents in data/documents/", flush=True)
        print(f"  * {prefix} {stats['citations_files']} generated files in data/citations/ (preserved review_decisions.json)", flush=True)
        print(f"  * {prefix} {stats['reports_files']} report files in data/reports/", flush=True)

        if args.clean_only:
            print("Clean operation completed.", flush=True)
            sys.exit(0)

    # 2. Filter stages
    stage_map = {s.name.upper(): s for s in PIPELINE_STAGES}

    if args.stage:
        stage_key = args.stage.strip().upper()
        if stage_key not in stage_map:
            valid_keys = ", ".join(stage_map.keys())
            print(f"ERROR: Unknown stage '{args.stage}'. Valid stages are: {valid_keys}", file=sys.stderr)
            sys.exit(2)
        active_stages = [stage_map[stage_key]]
    else:
        active_stages = list(PIPELINE_STAGES)
        if args.skip_tests:
            active_stages = [s for s in active_stages if not s.is_test]

    # 3. Execute Pipeline
    exit_code = execute_pipeline(
        stages=active_stages,
        root=root,
        dry_run=args.dry_run,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
