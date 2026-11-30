"""Phase 8.9c: real launcher integration, manifest schema and contracts."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robinhood_tools import market_snapshot, workflow_contracts, workflow_manifest
from scripts import checkout_parity, deploy_hardened_launchers as deploy
from scripts import operational_reliability, workflow_runner

WT = Path(__file__).resolve().parents[1]
SCRIPTS = WT / "scripts"
DATE = "2026-11-25"
KEY = "cd" * 32


class LauncherIntegrationTests(unittest.TestCase):
    def test_all_registered_launchers_use_adapter(self):
        registered = ("auto_trade_weekday.bat", "overnight_exit.bat",
                      "watchdog_windows.bat", "intraday_loop.bat",
                      "options_watch.bat", "overnight_enter.bat",
                      "flatten_1545.bat", "news_daily.bat",
                      "score_shadow.bat", "weekly_review.bat")
        for name in registered:
            text = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIn("wf_adapter.py", text, name)
            self.assertIn("ERRORLEVEL", text, name)
            self.assertIn("exit /b", text, name)

    def test_dry_run_still_hardcoded(self):
        text = (SCRIPTS / "overnight_enter.bat").read_text(encoding="utf-8")
        self.assertIn("--dry-run", text)
        self.assertIn("paper_dry_run", text)

    def test_protective_flatten_still_first(self):
        text = (SCRIPTS / "flatten_1545.bat").read_text(encoding="utf-8")
        self.assertLess(text.index("flatten_daytrades.py"),
                        text.index("flatten_verified.py"))

    def test_adapter_returns_zero_on_success(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            script = Path(td) / "child.py"
            script.write_text("print('ok')\n", encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(SCRIPTS / "wf_adapter.py"),
                 "--task", "unit-ok", "--launcher", "unit.bat",
                 "--python", sys.executable, "--script", str(script),
                 "--root", td, "--date", DATE, "--contract", "generic",
                 "--no-require-artifact"], cwd=WT, capture_output=True,
                text=True, timeout=60)
            self.assertEqual(p.returncode, 0)

    def test_child_does_not_inherit_hmac_key(self):
        with tempfile.TemporaryDirectory() as td:
            script = Path(td) / "child.py"
            script.write_text(
                "import os; print('LEAK=' + os.environ.get('CIO_SNAPSHOT_HMAC_KEY',''))\n",
                encoding="utf-8")
            with mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}):
                workflow_runner.run_stage(
                    Path(td), task="keycheck", date=DATE, mode="test",
                    command=[sys.executable, str(script)], timeout=10,
                    expect_artifact=None, require_artifact=False)
            log = (Path(td) / "outputs/runs" / DATE / "keycheck.log").read_text(
                encoding="utf-8")
            self.assertNotIn("LEAK=" + KEY, log)

    def test_intraday_loop_has_long_deadline(self):
        text = (SCRIPTS / "intraday_loop.bat").read_text(encoding="utf-8")
        self.assertIn("--timeout 21600", text)

    def test_adapter_exits_with_child_rc(self):
        from robinhood_tools import market_snapshot
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            script = Path(td) / "child.py"
            script.write_text("raise SystemExit(255)\n", encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(SCRIPTS / "wf_adapter.py"),
                 "--task", "unit", "--launcher", "unit.bat",
                 "--python", sys.executable, "--script", str(script),
                 "--root", td, "--date", DATE, "--contract", "generic",
                 "--no-require-artifact"], cwd=WT, capture_output=True,
                text=True, timeout=60)
            self.assertEqual(p.returncode, 255)
            doc = workflow_manifest.read_manifest(Path(td), "unit", DATE)
            self.assertIsNotNone(doc)
            self.assertEqual(doc["exit_code"], 255)
            self.assertEqual(doc["status"], "FAILED")


class ManifestSchemaTests(unittest.TestCase):
    @staticmethod
    def _run(root, *, status="ok", contract="generic", mode="paper_dry_run"):
        return workflow_runner.run_stage(
            Path(root), task="unit", date=DATE, mode=mode,
            command=[sys.executable, "-c", status], timeout=10,
            expect_artifact=None, require_artifact=False,
            contract=contract, launcher="unit.bat",
            parent_result={"task": "parent", "rc": 0, "status": "VERIFIED"},
            strict_run_id=True)

    def test_schema_fields_and_parent_result(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}):
            self._run(td)
            doc = workflow_manifest.read_manifest(Path(td), "unit", DATE)
            self.assertEqual(doc["schema_version"], workflow_manifest.SCHEMA_VERSION)
            self.assertEqual(doc["launcher"], "unit.bat")
            self.assertEqual(doc["parent_result"]["task"], "parent")
            self.assertEqual(doc["broker_involvement"], "none")
            self.assertTrue(any(doc["signing_key_id"].startswith(p)
                            for p in ("env:", "file:")))
            self.assertNotIn(KEY, json.dumps(doc))

    def test_tamper_and_corrupt_detection(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}):
            self._run(td)
            path = workflow_manifest.manifest_path(Path(td), "unit", DATE)
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["status"] = "VERIFIED"
            path.write_text(json.dumps(doc), encoding="utf-8")
            self.assertIsNone(workflow_manifest.read_manifest(Path(td), "unit", DATE))
            inspection = workflow_manifest.inspect_manifest(Path(td), "unit", DATE)
            self.assertEqual(inspection["signature_status"], "INVALID")
            self.assertIn("SIGNATURE_INVALID", inspection["warnings"])

    def test_duplicate_run_id_rejected(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}):
            self._run(td)
            with self.assertRaises(workflow_manifest.ManifestError):
                workflow_manifest.write_manifest(
                    Path(td), task="unit", date=DATE, status="VERIFIED",
                    run_id=workflow_manifest.read_manifest(
                        Path(td), "unit", DATE)["run_id"],
                    started_at="s", finished_at="f", exit_code=0, mode="test",
                    evidence={"command": [], "log": "l", "artifact_ok": True,
                              "interpreter_ok": True}, strict_run_id=True)

    def test_invalid_exit_code_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(workflow_manifest.ManifestError):
                workflow_manifest.write_manifest(
                    Path(td), task="unit", date=DATE, status="VERIFIED",
                    run_id="r", started_at="s", finished_at="f",
                    exit_code="0", mode="test")

    def test_missing_manifest_inspection(self):
        with tempfile.TemporaryDirectory() as td:
            info = workflow_manifest.inspect_manifest(Path(td), "unit", DATE)
            self.assertEqual(info["signature_status"], "MISSING")
            self.assertIn("MISSING_MANIFEST", info["warnings"])


class ContractTests(unittest.TestCase):
    def test_contract_registry(self):
        self.assertEqual(workflow_contracts.get("overnight")["broker"], "none")
        self.assertTrue(workflow_contracts.get("overnight")["require_dry_run"])
        self.assertEqual(workflow_contracts.get("options-watch")["broker"],
                         "places_orders")

    def test_dry_run_contract_rejects_live_mode(self):
        status, error, fields = workflow_contracts.evaluate(
            "overnight", status="VERIFIED", rc=0, artifact_ok=True,
            mode="paper_live_entry", error="")
        self.assertEqual(status, "FAILED")
        self.assertIn("paper_dry_run", error)

    def test_validation_handoff_is_no_action(self):
        status, _, fields = workflow_contracts.evaluate(
            "authorization-handoff", status="VERIFIED", rc=0,
            artifact_ok=True, mode="validate_only", error="")
        self.assertEqual(status, "NO_ACTION_REQUIRED")
        self.assertEqual(fields["orders_submitted"], 0)

    def test_zero_rc_not_sufficient_without_artifact(self):
        status, _, _ = workflow_contracts.evaluate(
            "generic", status="VERIFIED", rc=0, artifact_ok=False,
            mode="paper_research", error="")
        self.assertEqual(status, "FAILED")


class DeploymentAndDashboardTests(unittest.TestCase):
    def test_allowlist_and_pin_recertified(self):
        self.assertEqual(len(checkout_parity.ALLOWLIST), 31)
        self.assertEqual(deploy.CERTIFIED_SOURCE_COMMIT, "75cddda")
        self.assertIn("scripts/data_sources.py", checkout_parity.ALLOWLIST)
        self.assertIn("docs/certification/phase-8-9-signal-expiration.json",
                      checkout_parity.ALLOWLIST)

    def test_dashboard_exposes_manifest_fields(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}):
            root = Path(td)
            (root / "docs/certification").mkdir(parents=True)
            workflow_runner.run_stage(
                root, task="flatten-verify", date=DATE, mode="paper_read_only",
                command=[sys.executable, "-c", "pass"], timeout=10,
                expect_artifact=None, require_artifact=False,
                contract="generic", launcher="flatten_1545.bat")
            payload = operational_reliability.operational_reliability_payload(root, date=DATE)
            row = next(r for r in payload["workflows"]
                       if r["task"] == "flatten-verify")
            self.assertEqual(row["signature_status"], "OK")
            self.assertEqual(row["schema_version"], workflow_manifest.SCHEMA_VERSION)
            self.assertIn("child_rc", row)
            self.assertIn("parent_rc", row)
            self.assertTrue(row["evidence_complete"])

    def test_no_broker_submission_paths(self):
        for rel in ("scripts/wf_adapter.py", "scripts/workflow_runner.py",
                    "robinhood_tools/workflow_contracts.py"):
            source = (WT / rel).read_text(encoding="utf-8")
            self.assertNotIn("place_signal_order(", source, rel)
            self.assertNotIn("authorize_entry_order(", source, rel)


if __name__ == "__main__":
    unittest.main()
