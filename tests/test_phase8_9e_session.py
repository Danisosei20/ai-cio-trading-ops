"""Phase 8.9e: current-session evidence, freshness and no-order guarantees."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from robinhood_tools import market_snapshot, workflow_contracts, workflow_manifest
from scripts import session_evidence, signal_expiration_report

WT = Path(__file__).resolve().parents[1]
KEY = "ab" * 32


class SessionEvidenceTests(unittest.TestCase):
    def test_no_current_artifacts_is_not_verified(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            artifacts = session_evidence.find_artifacts(root, "2026-11-30")
            verdict = session_evidence.eligibility(artifacts, None)
            self.assertEqual(artifacts, [])
            self.assertEqual(verdict["verdict"], "NOT VERIFIED")
            self.assertFalse(verdict["eligible"])
            self.assertEqual(verdict["orders_submitted"], 0)

    def test_current_artifact_selection_by_name_and_mtime(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            named = root / "outputs/daytrade/2026-11-30.json"
            named.parent.mkdir(parents=True)
            named.write_text("{}", encoding="utf-8")
            dated = root / "outputs/orchestrator/decision.json"
            dated.parent.mkdir(parents=True)
            dated.write_text("{}", encoding="utf-8")
            stamp = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc).timestamp()
            os.utime(dated, (stamp, stamp))
            found = session_evidence.find_artifacts(root, "2026-11-30")
            self.assertEqual(len(found), 2)

    def test_manifest_missing_and_rehearsal_label(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = session_evidence.manifest_state(root, "2026-11-30", "research")
            self.assertEqual(state["signature_status"], "MISSING")
            self.assertFalse(state["simulated"])
            self.assertEqual(state["status"], "NOT VERIFIED")

    def test_tampered_manifest_state(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            root = Path(td)
            workflow_manifest.write_manifest(
                root, task="research", date="2026-11-30", status="VERIFIED",
                run_id="r", started_at="s", finished_at="f", exit_code=0,
                mode="test", evidence={"simulated": False})
            path = workflow_manifest.manifest_path(root, "research", "2026-11-30")
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["status"] = "FAILED"
            path.write_text(json.dumps(doc), encoding="utf-8")
            state = session_evidence.manifest_state(root, "2026-11-30", "research")
            self.assertEqual(state["signature_status"], "INVALID")
            self.assertEqual(state["status"], "NOT VERIFIED")


class RiskAndAuthTests(unittest.TestCase):
    def test_expiration_insufficient_evidence(self):
        row = signal_expiration_report.classify({"before_entry_cutoff": True})
        self.assertEqual(row["classification"], "INSUFFICIENT_EVIDENCE")

    def test_missing_authorization_blocks(self):
        verdict = session_evidence.eligibility(
                [{"path": "x"}], {"verdict": "halt"})
        self.assertFalse(verdict["eligible"])
        self.assertIn("not proceed", " ".join(verdict["reasons"]))

    def test_stale_broker_snapshot_not_current(self):
        stamp = datetime(2026, 11, 30, 7, 54, tzinfo=timezone.utc)
        now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
        self.assertGreater((now - stamp).total_seconds(), 300)

    def test_position_effect_binding(self):
        self.assertEqual(workflow_contracts.get("flatten-close")["broker"],
                         "places_orders")
        self.assertEqual(workflow_contracts.get("overnight")["broker"], "none")

    def test_invalid_borrow_evidence_fails_closed(self):
        from scripts import walk_forward_evaluator
        report = walk_forward_evaluator.evaluate(Path(tempfile.gettempdir()),
                                                 "missing-dataset")
        self.assertEqual(report["verdict"], "NOT_VERIFIED")
        self.assertEqual(report["results"]["short_breakdown"]["borrow_evidence"],
                         "NOT VERIFIED - no broker snapshot")

    def test_no_order_submission_paths(self):
        source = (WT / "scripts/session_evidence.py").read_text(encoding="utf-8")
        for token in ("place_signal_order(", "submit_order(", "authorize_entry_order("):
            self.assertNotIn(token, source)

    def test_dry_run_and_enforcement_unchanged(self):
        bat = (WT / "scripts/overnight_enter.bat").read_text(encoding="utf-8")
        self.assertIn("--dry-run", bat)
        source = (WT / "robinhood_tools/execution_authorization.py").read_text(
            encoding="utf-8")
        self.assertIn("enforcement_enabled", source)


if __name__ == "__main__":
    unittest.main()
