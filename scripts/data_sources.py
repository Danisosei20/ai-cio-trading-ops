#!/usr/bin/env python3
"""Read-only provenance matrix for the trading dashboard.

No broker calls, no secrets, no absolute paths. Each row states whether a panel
is backed by a copied artifact snapshot, a live broker query, a workflow
manifest, or no source at all.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from robinhood_tools.workflow_manifest import read_manifest

# (panel, kind, repo-relative glob, as-of field, note)
PANELS = (
    ("positions_orders", "live_broker_query", "", "generated_at",
     "Current Alpaca paper read; not a copied snapshot"),
    ("reconciliation", "artifact_snapshot",
     "outputs/paper/fill_reconciliation.json", "generated_at",
     "Copied operational artifact"),
    ("research_diagnostics", "artifact_snapshot",
     "outputs/reports/diagnostics/2026-11-24-*.json", "generated_at",
     "Copied operational artifact"),
    ("signal_intelligence", "artifact_snapshot",
     "outputs/reports/signals/2026-11-24-signal-factory.json", "generated_at",
     "Copied operational artifact; shadow only"),
    ("champion_research", "artifact_snapshot",
     "outputs/shadow/research/*/measurement.json", "generated_at",
     "Isolated shadow measurement; not a broker result"),
    ("signal_expiration", "artifact_snapshot",
     "docs/certification/phase-8-9-signal-expiration.json", "generated_at",
     "Copied certification artifact; 0 actionable of 32"),
    ("deployment_status", "artifact_snapshot",
     "docs/certification/phase-8-8-deployment-plan.json", "planned_at",
     "Dry-run plan; applied=false"),
    ("checkout_parity", "artifact_snapshot",
     "docs/certification/phase-8-8-parity-data.json", "generated_at",
     "Copied parity artifact"),
    ("workflow_manifests", "manifest", "outputs/runs/*/*.json", "written_at",
     "Terminal HMAC manifests; absent means NOT VERIFIED"),
)


def matrix(root: Path) -> dict:
    root = Path(root)
    rows = []
    for panel, kind, pattern, as_of_field, note in PANELS:
        source = ""
        as_of = ""
        status = "unavailable"
        if not pattern:
            status = "not_queried_by_matrix"
        else:
            matches = sorted(root.glob(pattern), key=lambda p: p.stat().st_mtime)
            if matches:
                path = matches[-1]
                source = str(path.relative_to(root))
                try:
                    doc = json.loads(path.read_text(encoding="utf-8"))
                    as_of = str(doc.get(as_of_field) or "")
                    if kind == "manifest":
                        verified = read_manifest(root, path.stem, path.parent.name)
                        status = ("ok" if verified and verified.get("terminal")
                                  else "unavailable")
                    else:
                        status = "ok"
                except (OSError, ValueError, UnicodeError):
                    status = "unavailable"
        stale = False
        if as_of:
            try:
                stamp = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                stale = (datetime.now(timezone.utc) - stamp).total_seconds() > 86400
            except ValueError:
                stale = True
        rows.append({"panel": panel, "kind": kind, "source": source,
                     "as_of": as_of, "status": status, "stale": stale,
                     "note": note + (" STALE - not current broker evidence"
                                     if stale else "")})
    return {
        "track": "dashboard_data_sources", "read_only": True,
        "secret_policy": "no credentials, keys, databases or absolute paths emitted",
        "broker_policy": "this endpoint does not query the broker",
        "rows": rows,
    }
