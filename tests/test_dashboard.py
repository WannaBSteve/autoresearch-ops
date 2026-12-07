import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dashboard import ops


class DashboardStateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.state = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_record_roundtrip_and_reject_symlink(self):
        ops.write_record(self.state, "runs", {"id": "r1", "status": "running"})
        records, errors = ops.read_records(self.state, "runs")
        self.assertEqual(records, [{"id": "r1", "status": "running"}])
        self.assertFalse(errors)
        (self.state / "runs" / "bad.json").symlink_to(self.state / "runs" / "r1.json")
        records, errors = ops.read_records(self.state, "runs")
        self.assertEqual(len(records), 1)
        self.assertEqual(len(errors), 1)
        with self.assertRaises(ValueError):
            ops.write_record(self.state, "runs", {"id": "../../escape"})

    def test_plan_matrix_does_not_overwrite_existing_results(self):
        spec = self.state / "matrix.json"
        spec.write_text(json.dumps({"project": "trial", "rq": "RQ-001",
                                    "models": ["m1", "m2"],
                                    "presets": ["p1", "p2", "p3"],
                                    "benchmarks": ["b1", "b2", "b3", "b4", "b5"]}))
        command = [sys.executable, str(Path(ops.__file__)), "--state-dir", str(self.state),
                   "plan-matrix", "--spec", str(spec)]
        subprocess.run(command, check=True, capture_output=True, text=True)
        records, _ = ops.read_records(self.state, "runs")
        self.assertEqual(len(records), 30)
        self.assertTrue(all(record["status"] == "planned" for record in records))
        first = records[0]
        first["status"] = "succeeded"
        ops.write_record(self.state, "runs", first)
        subprocess.run(command, check=True, capture_output=True, text=True)
        records, _ = ops.read_records(self.state, "runs")
        self.assertEqual(len(records), 30)
        self.assertEqual(next(item for item in records if item["id"] == first["id"])["status"], "succeeded")

    def test_remote_nirvana_probe_records_actual_evidence(self):
        probe = {"status": "running", "stage": "acquiring", "pid": 123,
                 "pid_alive": True, "stage_updated_at": 1796630000,
                 "config_path": "/repo/bin/run.sh", "log_path": "/repo/run/frontiers.log",
                 "result_path": "/repo/run/selection.json", "log_tail": "working",
                 "model": "student", "preset": "queue-v1",
                 "progress": {"groups_count": 211},
                 "gpus": [{"index": 0, "used_mib": 81920, "total_mib": 98304, "util_percent": 75}]}
        result = subprocess.CompletedProcess(args=["ssh"], returncode=0,
                                             stdout=json.dumps(probe), stderr="")
        evidence = {"study": {"id": "nirvana", "prefix": "cycle-1",
                              "dataset": {"rows": 1696}, "trace_index": [{"id": "cycle-1-example-1"}]},
                    "traces": [{"id": "cycle-1-example-1", "nodes": [{"id": 1, "output": "look"}]}]}
        with patch.object(ops.subprocess, "run", return_value=result) as mocked, \
             patch.object(ops, "fetch_research", return_value=evidence):
            record = ops.observe_nirvana(self.state, "example-host", "/repo", "runs", "cycle-1")
        self.assertEqual(record["status"], "running")
        self.assertEqual(record["model"], "student")
        self.assertEqual(record["preset"], "queue-v1")
        self.assertEqual(record["progress"]["groups_count"], 211)
        self.assertEqual(ops.snapshot(self.state)["resources"][0]["gpus"][0]["util_percent"], 75)
        self.assertEqual(ops.snapshot(self.state)["studies"][0]["dataset"]["rows"], 1696)
        self.assertEqual(ops.read_records(self.state, "traces")[0][0]["nodes"][0]["output"], "look")
        self.assertIn("BatchMode=yes", mocked.call_args.args[0])

    def test_unreachable_probe_preserves_previous_run(self):
        ops.write_record(self.state, "runs", {"id": "cycle-1", "status": "running"})
        result = subprocess.CompletedProcess(args=["ssh"], returncode=255,
                                             stdout="", stderr="connection closed")
        with patch.object(ops.subprocess, "run", return_value=result):
            with self.assertRaises(RuntimeError):
                ops.observe_nirvana(self.state, "example-host", "/repo", "runs", "cycle-1")
        self.assertEqual(ops.snapshot(self.state)["runs"][0]["status"], "running")
        self.assertEqual(ops.snapshot(self.state)["sources"][0]["status"], "unreachable")

    def test_probe_timeout_marks_source_unreachable(self):
        with patch.object(ops.subprocess, "run", side_effect=subprocess.TimeoutExpired("ssh", 25)):
            with self.assertRaises(RuntimeError):
                ops.observe_nirvana(self.state, "example-host", "/repo", "runs", "cycle-1")
        self.assertEqual(ops.snapshot(self.state)["sources"][0]["status"], "unreachable")

    def test_removed_stage_preserves_prior_record(self):
        ops.write_record(self.state, "runs", {"id": "cycle-1", "status": "failed",
                                              "reason": "coverage gate"})
        result = subprocess.CompletedProcess(args=["ssh"], returncode=0,
                                             stdout=json.dumps({"prefix": "cycle-1", "missing": True}),
                                             stderr="")
        with patch.object(ops.subprocess, "run", return_value=result):
            observed = ops.observe_nirvana(self.state, "example-host", "/repo", "runs", "cycle-1")
        self.assertEqual(observed["stage"], "run_missing")
        self.assertEqual(ops.snapshot(self.state)["runs"][0]["reason"], "coverage gate")
        self.assertEqual(ops.snapshot(self.state)["sources"][0]["status"], "run_missing")

    def test_public_bind_is_rejected_outside_container(self):
        environment = dict(os.environ)
        environment.pop("OPS_IN_CONTAINER", None)
        result = subprocess.run([sys.executable, str(Path(ops.__file__)),
                                 "--state-dir", str(self.state), "serve", "--bind", "0.0.0.0"],
                                capture_output=True, text=True, env=environment, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("allowed only inside", result.stderr)

    def test_host_local_nirvana_config_and_env_override(self):
        (self.state / "nirvana-observer.json").write_text(json.dumps({
            "ssh_alias": "example-host", "repo": "/repo", "run_dir": "runs",
            "prefix": "latest", "task_id": "task-1"}), encoding="utf-8")
        with patch.dict(os.environ, {"OPS_NIRVANA_PREFIX": "cycle-2"}):
            config = ops.nirvana_watch_config(self.state)
        self.assertEqual(config["prefix"], "cycle-2")
        self.assertEqual(config["ssh_alias"], "example-host")
        self.assertEqual(config["task_id"], "task-1")
        self.assertEqual(config["remote_python"], "/workspaces/venvs/one-step-forward/bin/python")


if __name__ == "__main__":
    unittest.main()
