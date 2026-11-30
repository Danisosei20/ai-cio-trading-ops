#!/usr/bin/env python3
"""Atomic, HMAC-signed terminal manifests for scheduled workflows.

A scheduler result code alone is never proof of execution. Each manifest
records the observed child, its evidence and an explicit lifecycle status.
The signing key stays on the host; only a fingerprint is stored.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "workflow-manifest-v1"
VERIFIED = "VERIFIED"
FAILED = "FAILED"
SKIPPED = "SKIPPED"
NO_ACTION_REQUIRED = "NO_ACTION_REQUIRED"
RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
NOT_TESTED = "NOT_TESTED"
INCOMPLETE = "INCOMPLETE"
TERMINAL = {VERIFIED, FAILED, SKIPPED, NO_ACTION_REQUIRED,
            RECONCILIATION_REQUIRED, NOT_TESTED}
TASK_RE = re.compile(r"^[A-Za-z0-9_-]{1,60}$")


class ManifestError(ValueError):
    pass


def _canonical(doc: dict) -> str:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)


def _manifest_key() -> bytes:
    from robinhood_tools.market_snapshot import snapshot_key  # noqa: PLC0415
    return snapshot_key()


def _key_source() -> str:
    from robinhood_tools.market_snapshot import key_source  # noqa: PLC0415
    return key_source()


def _key_id() -> str:
    return f"{_key_source()}:{hashlib.sha256(_manifest_key()).hexdigest()[:16]}"


def _digest(doc: dict) -> str:
    return hmac.new(_manifest_key(), _canonical(doc).encode("utf-8"),
                    hashlib.sha256).hexdigest()


def _source_revision(root: Path) -> str:
    try:
        p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root,
                           capture_output=True, text=True, timeout=30)
        return p.stdout.strip() or "NOT_VERIFIED"
    except Exception:  # noqa: BLE001 - never fabricate a revision
        return "NOT_VERIFIED"


def manifest_path(root: Path, task: str, date: str) -> Path:
    if not TASK_RE.match(str(task)):
        raise ManifestError(f"invalid task id: {task!r}")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(date)):
        raise ManifestError(f"invalid date: {date!r}")
    return Path(root) / "outputs" / "runs" / date / f"{task}.json"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in (path.parent, *path.parents):
        if parent.parent != parent and parent.is_symlink():
            raise ManifestError(f"symlink in manifest path: {path}")
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temp.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def write_manifest(root: Path, *, task: str, date: str, status: str,
                   run_id: str, started_at: str, finished_at: str,
                   exit_code: int | None, mode: str,
                   evidence: dict[str, Any] | None = None,
                   error: str = "", launcher: str = "",
                   parent_result: dict[str, Any] | None = None,
                   broker_involvement: str = "none",
                   authorization_mode: str = "off",
                   contract: str = "generic",
                   strict_run_id: bool = False) -> dict:
    """Write one manifest per task per session (latest terminal outcome)."""
    if status not in TERMINAL | {INCOMPLETE}:
        raise ManifestError(f"invalid status: {status!r}")
    if exit_code is not None and (not isinstance(exit_code, int) or
                                  isinstance(exit_code, bool)):
        raise ManifestError(f"invalid exit code: {type(exit_code).__name__}")
    path = manifest_path(root, task, date)
    if strict_run_id and path.exists():
        prior = read_manifest(root, task, date)
        if prior and prior.get("run_id") == run_id:
            raise ManifestError(f"duplicate run id: {run_id}")
    key_source = _key_source()
    if key_source == "process-local" and status == VERIFIED:
        # An ephemeral key cannot be verified by a later process.
        status, error = NOT_TESTED, (error + "; " if error else "") + \
            "ephemeral signing key cannot prove authenticity"
    evidence = evidence or {}
    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "task": task,
        "run_id": run_id, "trading_date": date,
        "status": status, "terminal": status in TERMINAL,
        "started_at": started_at, "finished_at": finished_at,
        "exit_code": exit_code, "execution_mode": mode,
        "launcher": str(launcher)[:120],
        "source_revision": _source_revision(Path(root)),
        "parent_result": parent_result or {},
        "broker_involvement": broker_involvement,
        "authorization_mode": authorization_mode,
        "contract": contract,
        "evidence_complete": all(k in evidence for k in
                                 ("command", "log", "artifact_ok",
                                  "interpreter_ok")),
        "evidence": evidence, "error": error[:500],
        "written_at": datetime.now(timezone.utc).isoformat(),
        "signing_key_id": _key_id(), "hash_mode": "hmac-sha256",
    }
    record["sha256"] = _digest({k: v for k, v in record.items()
                                if k != "sha256"})
    _atomic_write(path, json.dumps(record, indent=2, ensure_ascii=False,
                                   default=str) + "\n")
    return {"path": str(path), "sha256": record["sha256"]}


def read_manifest(root: Path, task: str, date: str) -> dict | None:
    path = manifest_path(root, task, date)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    expected = doc.get("sha256")
    actual = _digest({k: v for k, v in doc.items() if k != "sha256"})
    if not isinstance(expected, str) or not hmac.compare_digest(expected, actual):
        return None
    if doc.get("task") != task or doc.get("trading_date") != date:
        return None  # signature reuse on another task/date is rejected
    return doc


def inspect_manifest(root: Path, task: str, date: str) -> dict:
    """Diagnostics for the dashboard; never used as execution evidence."""
    path = manifest_path(root, task, date)
    result = {"task": task, "date": date, "exists": path.exists(),
              "signature_status": "MISSING", "identity_status": "MISSING",
              "doc": None, "warnings": []}
    if not path.exists():
        result["warnings"].append("MISSING_MANIFEST")
        return result
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        result["signature_status"] = "INVALID"
        result["warnings"].append("CORRUPT_MANIFEST")
        return result
    expected = doc.get("sha256")
    actual = _digest({k: v for k, v in doc.items() if k != "sha256"})
    if not isinstance(expected, str) or not hmac.compare_digest(expected, actual):
        result["signature_status"] = "INVALID"
        result["warnings"].append("SIGNATURE_INVALID")
        return result
    result["signature_status"] = "OK"
    if doc.get("task") != task or doc.get("trading_date") != date:
        result["identity_status"] = "MISMATCH"
        result["warnings"].append("WRONG_TASK_OR_DATE")
        return result
    result["identity_status"] = "OK"
    if doc.get("schema_version") != SCHEMA_VERSION:
        result["warnings"].append("SCHEMA_UNKNOWN")
    if not doc.get("terminal"):
        result["warnings"].append("NON_TERMINAL")
    try:
        written = datetime.fromisoformat(str(doc.get("written_at", "")))
        if written.tzinfo is None:
            written = written.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - written).total_seconds() > 86400:
            result["warnings"].append("STALE_MANIFEST")
    except ValueError:
        result["warnings"].append("STALE_MANIFEST")
    result["doc"] = doc
    return result
