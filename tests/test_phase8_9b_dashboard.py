"""Phase 8.9b: dashboard independence, provenance, binding and manifest rehearsal."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from robinhood_tools.workflow_manifest import write_manifest
from scripts import data_sources, manifest_rehearsal, operational_reliability

WT = Path(__file__).resolve().parents[1]
DATE = "2026-11-24"
KEY = "ab" * 32


class MissingManifestTests(unittest.TestCase):
    def test_all_sections_present_without_manifests(self):
        with tempfile.TemporaryDirectory() as td:
            payload = operational_reliability.operational_reliability_payload(
                Path(td), date=DATE)
        self.assertEqual(payload["status"], "unavailable")
        for key in ("workflows", "scheduler", "research", "research_observability",
                    "deployment_readiness", "latency", "strategy_validation",
                    "session_readiness", "evidence_labels", "risk_and_broker"):
            self.assertIn(key, payload)
        self.assertTrue(all(r["status"] == "NOT TESTED"
                            for r in payload["workflows"]))

    def test_expiration_classification_visible_without_manifests(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs/certification").mkdir(parents=True)
            (root / "docs/certification/phase-8-9-signal-expiration.json").write_text(
                json.dumps({"counts": {"ACTIONABLE_AT_DECISION": 0,
                                       "SESSION_CUTOFF_EXCEEDED": 1,
                                       "INSUFFICIENT_EVIDENCE": 31},
                            "generated_at": "2026-11-25T00:00:00+00:00"}),
                encoding="utf-8")
            payload = operational_reliability.operational_reliability_payload(root, date=DATE)
        exp = payload["session_readiness"]["signal_expiration"]
        self.assertEqual(exp["counts"]["ACTIONABLE_AT_DECISION"], 0)
        self.assertEqual(exp["counts"]["SESSION_CUTOFF_EXCEEDED"], 1)
        self.assertEqual(exp["counts"]["INSUFFICIENT_EVIDENCE"], 31)
        self.assertTrue(exp["source"].endswith("phase-8-9-signal-expiration.json"))
        self.assertTrue(exp["as_of"])

    def test_partial_payload_with_one_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_manifest(root, task="flatten-verify", date=DATE, status="VERIFIED",
                           run_id="r", started_at="s", finished_at="f", exit_code=0,
                           mode="test")
            payload = operational_reliability.operational_reliability_payload(root, date=DATE)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(sum(1 for r in payload["workflows"]
                             if r["status"] != "NOT TESTED"), 1)
        self.assertIn("deployment_readiness", payload)

    def test_ui_panels_do_not_gate_on_status(self):
        html = (WT / "web/agent-office/trading.html").read_text(encoding="utf-8")
        self.assertIn("if (!d || !d.workflows)", html)
        self.assertIn("if (!d || !d.deployment_readiness)", html)
        self.assertIn("if (!d || !d.session_readiness", html)
        self.assertNotIn('d.status !== "ok" && d.status !== "degraded"', html)


class ProvenanceTests(unittest.TestCase):
    def test_matrix_labels_and_no_absolute_paths(self):
        report = data_sources.matrix(WT)
        rows = {r["panel"]: r for r in report["rows"]}
        self.assertEqual(rows["positions_orders"]["kind"], "live_broker_query")
        self.assertEqual(rows["signal_expiration"]["kind"], "artifact_snapshot")
        self.assertEqual(rows["signal_expiration"]["status"], "ok")
        for row in report["rows"]:
            self.assertFalse(row["source"].startswith(("C:\\", "/")))
            self.assertNotIn("api_key", json.dumps(row).lower())
        self.assertFalse(report["secret_policy"].lower().count("key material") > 0 or
                         "credentials" not in report["secret_policy"])

    def test_unsigned_manifest_is_not_ok_in_matrix(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "outputs/runs" / DATE / "fake.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"status": "VERIFIED", "terminal": True,
                                        "written_at": "2026-11-24T00:00:00Z"}),
                            encoding="utf-8")
            row = next(r for r in data_sources.matrix(root)["rows"]
                       if r["panel"] == "workflow_manifests")
            self.assertEqual(row["status"], "unavailable")

    def test_stale_snapshot_has_as_of(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            measurement = root / "outputs/shadow/research/unit-run/measurement.json"
            measurement.parent.mkdir(parents=True)
            measurement.write_text(json.dumps({
                "generated_at": "2026-11-24T00:00:00Z", "status": "ok"}),
                encoding="utf-8")
            row = next(r for r in data_sources.matrix(root)["rows"]
                       if r["panel"] == "champion_research")
            self.assertTrue(row["as_of"], "champion artifact must expose as-of")
            self.assertTrue(row["stale"], "old as-of must be flagged stale")
            self.assertTrue(row["source"].endswith("measurement.json"))

    def test_payload_carries_source_and_as_of(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cert = root / "docs/certification"
            cert.mkdir(parents=True)
            for name, as_of in (("phase-8-8-parity-data.json", "2026-11-25T00:00:00Z"),
                                ("phase-8-8-deployment-plan.json", "2026-11-25T00:00:00Z"),
                                ("phase-8-9-signal-expiration.json", "2026-11-25T00:00:00Z")):
                (cert / name).write_text(json.dumps({"generated_at": as_of,
                                                     "planned_at": as_of,
                                                     "counts": {}, "status": "ok"}),
                                         encoding="utf-8")
            write_manifest(root, task="flatten-verify", date=DATE, status="VERIFIED",
                           run_id="r", started_at="s", finished_at="f", exit_code=0,
                           mode="test")
            payload = operational_reliability.operational_reliability_payload(root, date=DATE)
        dep = payload["deployment_readiness"]
        self.assertIn("as_of", dep["parity"])
        self.assertIn("source", dep["plan"])
        self.assertIn("source", payload["session_readiness"]["signal_expiration"])

    def test_data_sources_endpoint_is_read_only(self):
        source = (WT / "scripts/agent_office.py").read_text(encoding="utf-8")
        self.assertIn('route == "/api/data-sources"', source)
        self.assertNotIn("do_POST", source)
        self.assertNotIn("do_PUT", source)


class BindingTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run([sys.executable, "scripts/agent_office.py", *args],
                              cwd=WT, capture_output=True, text=True, timeout=15)

    def test_remote_bind_requires_explicit_flag(self):
        result = self._run("--host", "100.126.29.118", "--port", "8791")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--allow-remote", result.stdout + result.stderr)

    def test_wildcard_bind_refused_even_with_flag(self):
        for host in ("0.0.0.0", "::", "::0", "0:0:0:0:0:0:0:0"):
            result = self._run("--host", host, "--port", "8792", "--allow-remote")
            self.assertEqual(result.returncode, 2, host)
            self.assertIn("wildcard", result.stdout + result.stderr)

    def test_default_bind_is_loopback(self):
        source = (WT / "scripts/agent_office.py").read_text(encoding="utf-8")
        self.assertIn('--host", default="127.0.0.1"', source)

    def test_no_trading_routes(self):
        source = (WT / "scripts/agent_office.py").read_text(encoding="utf-8")
        for token in ("place_signal_order(", "authorize_entry_order(", "submit_order("):
            self.assertNotIn(token, source)


class RehearsalTests(unittest.TestCase):
    def test_real_workflow_code_generates_verified_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            report = manifest_rehearsal.rehearse(Path(td), date=DATE, test_key=KEY)
        self.assertTrue(report["passed"])
        results = report["results"]
        self.assertEqual(results["ok_status"], "VERIFIED")
        self.assertEqual(results["failed_status"], "FAILED")
        self.assertEqual(results["failed_exit_code"], 7)
        self.assertTrue(results["independent_hmac_match"])
        self.assertTrue(results["tamper_rejected"])
        self.assertTrue(results["missing_key_rejected"])
        self.assertEqual(report["orders_submitted"], 0)

    def test_no_fake_historical_manifest_in_repo(self):
        base = WT / "outputs/runs"
        if not base.exists():
            return
        for path in base.rglob("*.json"):
            text = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("MagicMock", text)
            self.assertNotIn("<MagicMock", text)


if __name__ == "__main__":
    unittest.main()
