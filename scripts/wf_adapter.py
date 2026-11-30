#!/usr/bin/env python3
"""Common launcher adapter: observe an existing child, write a signed manifest.

Invoked by scheduled .bat launchers. It does not change the child command,
its environment, its working directory or its exit code.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.workflow_runner import run_stage  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--task", required=True)
    ap.add_argument("--launcher", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--arg", action="append", default=[])
    ap.add_argument("--date", default=None)
    ap.add_argument("--mode", default="paper_dry_run")
    ap.add_argument("--timeout", type=float, default=1800.0)
    ap.add_argument("--expect-artifact", default=None)
    ap.add_argument("--require-artifact", action=argparse.BooleanOptionalAction,
                    default=True)
    ap.add_argument("--expected-python", default=None)
    ap.add_argument("--contract", default="generic")
    ap.add_argument("--parent-task", default="")
    ap.add_argument("--parent-rc", type=int, default=None)
    ap.add_argument("--parent-status", default="")
    ap.add_argument("--strict-run-id", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT,
                    help="isolation override for tests; launchers use the repo root")
    args = ap.parse_args(argv)
    result = run_stage(
        Path(args.root), task=args.task,
        date=args.date or __import__("datetime").datetime.now(
            __import__("zoneinfo").ZoneInfo("America/New_York")).date().isoformat(),
        mode=args.mode, command=[args.python, args.script, *args.arg],
        timeout=args.timeout, expect_artifact=args.expect_artifact,
        require_artifact=args.require_artifact,
        expected_python=args.expected_python or args.python,
        contract=args.contract, launcher=args.launcher,
        parent_result={"task": args.parent_task, "rc": args.parent_rc,
                       "status": args.parent_status} if args.parent_task else {},
        strict_run_id=args.strict_run_id)
    print(json.dumps({"adapter_task": args.task, **result}))
    return 0 if result["status"] == "VERIFIED" else int(result["exit_code"] or 1)


if __name__ == "__main__":
    raise SystemExit(main())
