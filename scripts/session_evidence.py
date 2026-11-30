#!/usr/bin/env python3
"""Read-only current-session evidence audit for post-deployment verification.

Never invents a signal, manifest or broker result. Missing evidence stays
missing and is reported explicitly.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from robinhood_tools.workflow_manifest import (SCHEMA_VERSION, inspect_manifest,
                                               read_manifest)

AREAS = ("daytrade", "reports/signals", "orchestrator", "paper/tradingagents",
         "market_snapshots", "runs")


def find_artifacts(root: Path, date: str) -> list[dict]:
    """Find files genuinely belonging to ``date`` by name or mtime."""
    root = Path(root)
    out = []
    for area in AREAS:
        base = root / "outputs" / area
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            modified = datetime.fromtimestamp(path.stat().st_mtime,
                                              timezone.utc).date().isoformat()
            if date in path.name or date.replace("-", "") in path.name or \
                    modified == date:
                out.append({"path": str(path.relative_to(root)),
                            "mtime_utc": datetime.fromtimestamp(
                                path.stat().st_mtime, timezone.utc).isoformat()})
    return sorted(out, key=lambda item: item["path"])


def manifest_state(root: Path, date: str, task: str) -> dict:
    info = inspect_manifest(root, task, date)
    doc = read_manifest(root, task, date)
    return {
        "task": task, "date": date,
        "exists": info["exists"],
        "signature_status": info["signature_status"],
        "warnings": info["warnings"],
        "status": doc.get("status") if doc else "NOT VERIFIED",
        "schema_version": doc.get("schema_version", SCHEMA_VERSION)
        if doc else "NOT VERIFIED",
        "source_revision": doc.get("source_revision", "NOT VERIFIED")
        if doc else "NOT VERIFIED",
        "simulated": bool((doc or {}).get("evidence", {}).get("simulated")),
    }


def eligibility(artifacts: list[dict], decision: dict | None) -> dict:
    """Return a conservative eligibility verdict; no evidence means no trade."""
    reasons = []
    if not artifacts:
        reasons.append("no current-day research or signal artifact")
    if not decision:
        reasons.append("no current-day deterministic decision")
    elif str(decision.get("verdict", "")).lower() != "proceed":
        reasons.append("deterministic verdict is not proceed")
    if reasons:
        return {"verdict": "NOT VERIFIED", "eligible": False,
                "reasons": reasons, "orders_submitted": 0,
                "entry_permission": "none"}
    return {"verdict": "REQUIRES_FULL_RISK_AND_AUTH_REVIEW", "eligible": False,
            "reasons": ["artifacts present; risk, freshness and authorization "
                        "checks still required"],
            "orders_submitted": 0, "entry_permission": "none"}
