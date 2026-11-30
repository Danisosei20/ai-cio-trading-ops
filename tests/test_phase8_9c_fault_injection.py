"""Phase 8.9c: isolated fault injection for real runner/manifest code."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from robinhood_tools import market_snapshot, workflow_manifest
from scripts import workflow_runner

KEY = "ef" * 32


class FaultInjectionTests(unittest.TestCase):
    def _child(self, root, body):
        path = Path(root) / "child.py"
        path.write_text(body, encoding="utf-8")
        return path

    def _run(self, root, child, **kwargs):
        return workflow_runner.run_stage(
            Path(root), task="fault", date="2026-11-25", mode="paper_dry_run",
            command=[sys.executable, str(child)], timeout=kwargs.pop("timeout", 10),
            expect_artifact=None, require_artifact=False, **kwargs)

    def test_success_zero_rc(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            doc = self._run(td, self._child(td, "print('ok')\n"))
            self.assertEqual(doc["status"], "VERIFIED")
            self.assertEqual(doc["exit_code"], 0)

    def test_child_exit_1_and_255(self):
        for code in (1, 255):
            with tempfile.TemporaryDirectory() as td, \
                    mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                    mock.patch.object(market_snapshot, "_KEY_CACHE", None):
                result = self._run(td, self._child(td, f"raise SystemExit({code})\n"))
                self.assertEqual(result["exit_code"], code)
                self.assertEqual(result["status"], "FAILED")

    def test_child_timeout_cleanup(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            result = self._run(td, self._child(td, "import time; time.sleep(5)\n"),
                               timeout=0.3)
            self.assertEqual(result["exit_code"], 124)
            self.assertEqual(result["status"], "FAILED")

    def test_missing_interpreter(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            result = workflow_runner.run_stage(
                Path(td), task="fault", date="2026-11-25", mode="paper_dry_run",
                command=[str(Path(td) / "missing.exe"), "-c", "pass"], timeout=5,
                expect_artifact=None, require_artifact=False)
            self.assertEqual(result["exit_code"], 127)

    def test_wrong_interpreter(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            result = workflow_runner.run_stage(
                Path(td), task="fault", date="2026-11-25", mode="paper_dry_run",
                command=[sys.executable, "-c", "pass"], timeout=5,
                expect_artifact=None, require_artifact=False,
                expected_python=str(Path(td) / "wrong.exe"))
            self.assertEqual(result["exit_code"], 127)

    def test_stale_and_future_artifact(self):
        for offset in (-3600, 3600):
            with tempfile.TemporaryDirectory() as td, \
                    mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                    mock.patch.object(market_snapshot, "_KEY_CACHE", None):
                artifact = Path(td) / "outputs/out.json"
                artifact.parent.mkdir(parents=True)
                artifact.write_text("{}", encoding="utf-8")
                stamp = time.time() + offset
                os.utime(artifact, (stamp, stamp))
                result = workflow_runner.run_stage(
                    Path(td), task="fault", date="2026-11-25", mode="paper_dry_run",
                    command=[sys.executable, "-c", "pass"], timeout=5,
                    expect_artifact="outputs/out.json")
                self.assertEqual(result["status"], "FAILED")

    def test_manifest_tamper_and_corrupt(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            self._run(td, self._child(td, "print('ok')\n"))
            path = workflow_manifest.manifest_path(Path(td), "fault", "2026-11-25")
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["status"] = "FAILED"
            path.write_text(json.dumps(doc), encoding="utf-8")
            self.assertIsNone(workflow_manifest.read_manifest(Path(td), "fault",
                                                               "2026-11-25"))
            path.write_text("{broken", encoding="utf-8")
            info = workflow_manifest.inspect_manifest(Path(td), "fault",
                                                      "2026-11-25")
            self.assertIn("CORRUPT_MANIFEST", info["warnings"])

    def test_duplicate_run_id_strict(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            self._run(td, self._child(td, "print('ok')\n"))
            doc = workflow_manifest.read_manifest(Path(td), "fault", "2026-11-25")
            with self.assertRaises(workflow_manifest.ManifestError):
                workflow_manifest.write_manifest(
                    Path(td), task="fault", date="2026-11-25", status="VERIFIED",
                    run_id=doc["run_id"], started_at="s", finished_at="f",
                    exit_code=0, mode="test",
                    evidence={"command": [], "log": "l", "artifact_ok": True,
                              "interpreter_ok": True}, strict_run_id=True)

    def test_missing_key_never_verified(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as home:
            # Make key-file creation fail, forcing the process-local fallback.
            (Path(home) / ".cio").write_text("not a directory", encoding="utf-8")
            with mock.patch.dict(os.environ, {}, clear=True), \
                    mock.patch.object(market_snapshot, "_KEY_CACHE", None), \
                    mock.patch.object(market_snapshot.Path, "home",
                                      return_value=Path(home)):
                result = workflow_manifest.write_manifest(
                    Path(td), task="fault", date="2026-11-25", status="VERIFIED",
                    run_id="r", started_at="s", finished_at="f", exit_code=0, mode="test")
                doc = workflow_manifest.read_manifest(Path(td), "fault", "2026-11-25")
                self.assertNotEqual(doc["status"], "VERIFIED")
                self.assertIn("process-local:", doc["signing_key_id"])
                self.assertTrue(result["path"])

    def test_parent_interrupt_has_no_terminal_manifest(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"CIO_SNAPSHOT_HMAC_KEY": KEY}), \
                mock.patch.object(market_snapshot, "_KEY_CACHE", None):
            # No run_stage call: simulates termination before manifest write.
            info = workflow_manifest.inspect_manifest(Path(td), "fault",
                                                      "2026-11-25")
            self.assertEqual(info["signature_status"], "MISSING")
            self.assertIn("MISSING_MANIFEST", info["warnings"])

    def test_broker_side_effect_isolation(self):
        from robinhood_tools import workflow_contracts
        self.assertEqual(workflow_contracts.get("flatten-close")["broker"],
                         "places_orders")
        self.assertEqual(workflow_contracts.get("overnight")["broker"], "none")
        self.assertEqual(workflow_contracts.get("options-watch")["broker"],
                         "places_orders")

    def test_no_order_paths(self):
        root = Path(__file__).resolve().parents[1]
        for rel in ("scripts/wf_adapter.py", "scripts/workflow_runner.py",
                    "robinhood_tools/workflow_contracts.py"):
            source = (root / rel).read_text(encoding="utf-8")
            self.assertNotIn("place_signal_order(", source)


if __name__ == "__main__":
    unittest.main()
