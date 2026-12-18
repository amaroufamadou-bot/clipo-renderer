#!/usr/bin/env python3
"""Sequential, local batch runner. No cloud queue or paid generation API."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def discover_inputs(folder: Path) -> list[Path]:
    return sorted(path for path in folder.glob("*.json") if path.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a folder of Wealth Factory video briefs locally.")
    parser.add_argument("--input-dir", required=True, type=Path, help="Folder containing one JSON brief per video.")
    parser.add_argument("--report", type=Path, default=ROOT / "work" / "batch-report.json")
    parser.add_argument("--approve-human-review", action="store_true",
                        help="Pass the explicit human-review approval flag to each individual run.")
    args = parser.parse_args()

    if not args.input_dir.is_dir():
        raise SystemExit(f"Input directory does not exist: {args.input_dir}")
    inputs = discover_inputs(args.input_dir)
    if not inputs:
        raise SystemExit(f"No .json video briefs found in: {args.input_dir}")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    results = []
    for index, input_path in enumerate(inputs, start=1):
        command = [sys.executable, str(ROOT / "scripts" / "run_local.py"), "--input", str(input_path)]
        if args.approve_human_review:
            command.append("--approve-human-review")
        print(f"[{index}/{len(inputs)}] {input_path.name}", flush=True)
        completed = subprocess.run(command, cwd=ROOT, check=False)
        results.append({
            "input": str(input_path),
            "exit_code": completed.returncode,
            "status": "PROCESS_COMPLETED" if completed.returncode == 0 else "BLOCKED_OR_FAILED",
        })

    report = {
        "mode": "local_sequential_batch",
        "total": len(results),
        "successful_processes": sum(item["exit_code"] == 0 for item in results),
        "failed_processes": sum(item["exit_code"] != 0 for item in results),
        "results": results,
        "publication": "NOT PUBLISHED — each video requires a separate platform upload action",
    }
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Batch report: {args.report}")
    return 1 if report["failed_processes"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
