"""Zero-token deterministic regression tests for CI failure collector & observer.

Runs exclusively on synthetic tempfile fixtures with zero network calls, zero
LLM calls, and zero access to personal or bot home directories.
"""
from __future__ import annotations

import ast
import contextlib
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
COLLECTOR_SCRIPT = ROOT / "scripts" / "ci_failure_collector.py"
OBSERVER_SCRIPT = ROOT / "scripts" / "ci_collector_observer.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


collector = _load_module("ci_failure_collector", COLLECTOR_SCRIPT)
observer = _load_module("ci_collector_observer", OBSERVER_SCRIPT)

T0 = datetime(2027, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _snapshot_tree(directory: Path) -> dict[str, tuple[str, int]]:
    snap: dict[str, tuple[str, int]] = {}
    for root, dirs, files in os.walk(directory):
        dirs.sort()
        files.sort()
        for fname in files:
            fpath = Path(root) / fname
            rel = fpath.relative_to(directory).as_posix()
            st = fpath.stat()
            snap[rel] = (_sha256_file(fpath), st.st_mtime_ns)
    return snap


def _write_feed(path: Path, events: list[dict]) -> None:
    path.write_text(json.dumps({"events": events}, indent=2) + "\n", encoding="utf-8")


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class CIFailureMonitorTests(unittest.TestCase):
    # 1. Basic collection, non-failure skip, redelivery & cursor-0 replay idempotency
    def test_01_collect_redelivery_and_cursor_replay_zero_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "sink" / "alerts.jsonl"

            events = [
                {
                    "seq": 1,
                    "event_id": "ci-fail-001",
                    "workflow": "unit-tests",
                    "status": "failure",
                    "occurred_at": "2027-01-01T11:59:00Z",
                },
                {
                    "seq": 2,
                    "event_id": "ci-pass-002",
                    "workflow": "lint",
                    "status": "success",
                    "occurred_at": "2027-01-01T11:59:30Z",
                },
            ]
            _write_feed(feed_path, events)

            res1 = collector.collect_once(state_dir, feed_path, alert_sink, now_utc=T0)
            self.assertEqual(res1["cursor"], 2)
            self.assertEqual(res1["recorded"], 1)
            self.assertEqual(res1["alerted"], 1)
            self.assertEqual(res1["duplicates_skipped"], 0)
            self.assertEqual(res1["non_failures_skipped"], 1)

            local_events = _read_jsonl(state_dir / "events.jsonl")
            alerts = _read_jsonl(alert_sink)
            self.assertEqual(len(local_events), 1)
            self.assertEqual(local_events[0]["event_id"], "ci-fail-001")
            self.assertEqual(local_events[0]["promotion_state"], "unpromoted")
            self.assertEqual(len(alerts), 1)
            self.assertEqual(alerts[0]["event_id"], "ci-fail-001")

            # Redelivery of identical failure under a new seq must emit 0 alerts
            events.append(
                {
                    "seq": 3,
                    "event_id": "ci-fail-001",
                    "workflow": "unit-tests",
                    "status": "failure",
                    "occurred_at": "2027-01-01T11:59:00Z",
                }
            )
            _write_feed(feed_path, events)
            res2 = collector.collect_once(
                state_dir, feed_path, alert_sink, now_utc=T0 + timedelta(seconds=10)
            )
            self.assertEqual(res2["cursor"], 3)
            self.assertEqual(res2["recorded"], 0)
            self.assertEqual(res2["alerted"], 0)
            self.assertEqual(res2["duplicates_skipped"], 1)
            self.assertEqual(len(_read_jsonl(state_dir / "events.jsonl")), 1)
            self.assertEqual(len(_read_jsonl(alert_sink)), 1)

            # Force cursor reset to 0 (even with cleared alerted_ids) -> still 0 duplicates
            (state_dir / "state.json").write_text(
                json.dumps({"cursor": 0, "alerted_ids": [], "updated_at": "2027-01-01T12:00:00Z"}),
                encoding="utf-8",
            )
            res3 = collector.collect_once(
                state_dir, feed_path, alert_sink, now_utc=T0 + timedelta(seconds=20)
            )
            self.assertEqual(res3["cursor"], 3)
            self.assertEqual(res3["recorded"], 0)
            self.assertEqual(res3["alerted"], 0)
            self.assertEqual(res3["duplicates_skipped"], 2)
            self.assertEqual(len(_read_jsonl(state_dir / "events.jsonl")), 1)
            self.assertEqual(len(_read_jsonl(alert_sink)), 1)

            state = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["cursor"], 3)
            self.assertEqual(state["alerted_ids"], ["ci-fail-001"])

    # 2. Crash-boundary safety: (a) after alert write before cursor save, (b) after local record before alert write
    def test_02_crash_boundaries_zero_duplicates_and_zero_loss(self):
        # 2a: Crash right after alert write, before cursor/state persistence
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"

            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "ci-crash-001",
                        "workflow": "build",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    },
                    {
                        "seq": 2,
                        "event_id": "ci-crash-002",
                        "workflow": "build",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:05Z",
                    },
                ],
            )

            def crash_after_alert(stage: str, ev: dict) -> None:
                if stage == "after_alert_write" and ev["event_id"] == "ci-crash-001":
                    raise RuntimeError("simulated crash between alert sink and cursor save")

            with self.assertRaises(RuntimeError):
                collector.collect_once(
                    state_dir,
                    feed_path,
                    alert_sink,
                    now_utc=T0,
                    _fault_hook=crash_after_alert,
                )

            # Confirm crash happened before state.json was written, while alert 1 is on disk
            self.assertFalse((state_dir / "state.json").exists())
            self.assertEqual([a["event_id"] for a in _read_jsonl(alert_sink)], ["ci-crash-001"])
            self.assertEqual(
                [e["event_id"] for e in _read_jsonl(state_dir / "events.jsonl")],
                ["ci-crash-001"],
            )

            # Restart and recover on same feed: 0 duplicate for #1, 0 loss for #2, cursor -> 2
            res = collector.collect_once(
                state_dir, feed_path, alert_sink, now_utc=T0 + timedelta(seconds=15)
            )
            self.assertEqual(res["cursor"], 2)
            self.assertEqual(res["duplicates_skipped"], 1)
            self.assertEqual(res["alerted"], 1)
            self.assertEqual(res["recorded"], 1)

            alerts = _read_jsonl(alert_sink)
            local_events = _read_jsonl(state_dir / "events.jsonl")
            self.assertEqual([a["event_id"] for a in alerts], ["ci-crash-001", "ci-crash-002"])
            self.assertEqual([e["event_id"] for e in local_events], ["ci-crash-001", "ci-crash-002"])
            state = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["cursor"], 2)
            self.assertEqual(state["alerted_ids"], ["ci-crash-001", "ci-crash-002"])

        # 2b: Crash right after local record, before alert write
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"

            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "ci-prealert-001",
                        "workflow": "deploy-check",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    }
                ],
            )

            def crash_after_local_record(stage: str, ev: dict) -> None:
                if stage == "after_local_record":
                    raise RuntimeError("simulated crash after local record before alert")

            with self.assertRaises(RuntimeError):
                collector.collect_once(
                    state_dir,
                    feed_path,
                    alert_sink,
                    now_utc=T0,
                    _fault_hook=crash_after_local_record,
                )

            self.assertEqual(len(_read_jsonl(state_dir / "events.jsonl")), 1)
            self.assertEqual(len(_read_jsonl(alert_sink)), 0)

            # Restart must deliver the alert exactly once without duplicating the local record
            res = collector.collect_once(
                state_dir, feed_path, alert_sink, now_utc=T0 + timedelta(seconds=5)
            )
            self.assertEqual(res["cursor"], 1)
            self.assertEqual(res["recorded"], 0)
            self.assertEqual(res["alerted"], 1)
            self.assertEqual(len(_read_jsonl(state_dir / "events.jsonl")), 1)
            self.assertEqual([a["event_id"] for a in _read_jsonl(alert_sink)], ["ci-prealert-001"])

    # 3. Collector halt -> independent read-only observer detects stale/lag -> catch-up restores healthy
    def test_03_collector_halt_observer_detection_and_catchup_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"

            events = [
                {
                    "seq": 1,
                    "event_id": "ci-fail-101",
                    "workflow": "test",
                    "status": "failure",
                    "occurred_at": "2027-01-01T12:00:00Z",
                }
            ]
            _write_feed(feed_path, events)

            collector.collect_once(state_dir, feed_path, alert_sink, now_utc=T0)
            healthy_obs = observer.observe_once(
                state_dir, feed_path, max_stale_seconds=120, now_utc=T0 + timedelta(seconds=10)
            )
            self.assertTrue(healthy_obs["healthy"])
            self.assertEqual(healthy_obs["uncollected_lag"], 0)

            # Collector halts; second failure arrives and heartbeat becomes stale
            events.append(
                {
                    "seq": 2,
                    "event_id": "ci-fail-102",
                    "workflow": "test",
                    "status": "failure",
                    "occurred_at": "2027-01-01T12:04:00Z",
                }
            )
            _write_feed(feed_path, events)

            before_snap = _snapshot_tree(state_dir)
            stale_obs = observer.observe_once(
                state_dir, feed_path, max_stale_seconds=120, now_utc=T0 + timedelta(seconds=300)
            )
            after_snap = _snapshot_tree(state_dir)

            self.assertFalse(stale_obs["healthy"])
            self.assertIn("heartbeat_stale", stale_obs["reasons"])
            self.assertIn("collector_lag", stale_obs["reasons"])
            self.assertEqual(stale_obs["uncollected_lag"], 1)
            self.assertEqual(before_snap, after_snap, "Observer must never modify state_dir")

            # Collector resumes and catches up
            resume_time = T0 + timedelta(seconds=300)
            res = collector.collect_once(state_dir, feed_path, alert_sink, now_utc=resume_time)
            self.assertEqual(res["cursor"], 2)
            self.assertEqual(res["alerted"], 1)
            self.assertEqual(res["duplicates_skipped"], 0)
            self.assertEqual(
                [a["event_id"] for a in _read_jsonl(alert_sink)],
                ["ci-fail-101", "ci-fail-102"],
            )

            before_recover_snap = _snapshot_tree(state_dir)
            recovered_obs = observer.observe_once(
                state_dir,
                feed_path,
                max_stale_seconds=120,
                now_utc=resume_time + timedelta(seconds=5),
            )
            after_recover_snap = _snapshot_tree(state_dir)
            self.assertTrue(recovered_obs["healthy"])
            self.assertEqual(recovered_obs["reasons"], [])
            self.assertEqual(recovered_obs["uncollected_lag"], 0)
            self.assertEqual(before_recover_snap, after_recover_snap)

    # 4. Fail-closed observer on missing/corrupt heartbeat, state, or feed
    def test_04_observer_fail_closed_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            state_dir.mkdir()
            feed_path = base / "feed.json"
            _write_feed(feed_path, [])

            # Missing heartbeat.json and state.json
            res_missing = observer.observe_once(state_dir, feed_path, now_utc=T0)
            self.assertFalse(res_missing["healthy"])
            self.assertIn("heartbeat_missing", res_missing["reasons"])

            # Corrupt heartbeat.json
            (state_dir / "heartbeat.json").write_text("{corrupt", encoding="utf-8")
            (state_dir / "state.json").write_text(
                json.dumps({"cursor": 0, "alerted_ids": []}), encoding="utf-8"
            )
            res_corrupt_hb = observer.observe_once(state_dir, feed_path, now_utc=T0)
            self.assertFalse(res_corrupt_hb["healthy"])
            self.assertIn("heartbeat_invalid_json", res_corrupt_hb["reasons"])

            # Valid heartbeat, corrupt feed.json
            (state_dir / "heartbeat.json").write_text(
                json.dumps({"last_heartbeat_at": "2027-01-01T12:00:00Z", "cursor": 0}),
                encoding="utf-8",
            )
            feed_path.write_text("not-json", encoding="utf-8")
            res_corrupt_feed = observer.observe_once(state_dir, feed_path, now_utc=T0)
            self.assertFalse(res_corrupt_feed["healthy"])
            self.assertIn("feed_invalid_json", res_corrupt_feed["reasons"])

            # Corrupt heartbeat schema (naive timestamp)
            _write_feed(feed_path, [])
            (state_dir / "heartbeat.json").write_text(
                json.dumps({"last_heartbeat_at": "2027-01-01T12:00:00", "cursor": 0}),
                encoding="utf-8",
            )
            res_naive = observer.observe_once(state_dir, feed_path, now_utc=T0)
            self.assertFalse(res_naive["healthy"])
            self.assertIn("heartbeat_invalid_schema", res_naive["reasons"])

            # Future heartbeat timestamp must fail closed
            (state_dir / "heartbeat.json").write_text(
                json.dumps({"last_heartbeat_at": "2027-01-01T12:05:00Z", "cursor": 0}),
                encoding="utf-8",
            )
            res_future = observer.observe_once(state_dir, feed_path, now_utc=T0)
            self.assertFalse(res_future["healthy"])
            self.assertIn("heartbeat_in_future", res_future["reasons"])

    # 5. Isolation, AST audit (zero network/LLM; observer zero writes), --now rejection & real CLI run
    def test_05_isolation_ast_audit_cli_now_rejection_and_subprocess_run(self):
        # 5a. Static AST audit for both scripts
        forbidden_net_llm_modules = {
            "urllib",
            "http",
            "socket",
            "ssl",
            "ftplib",
            "smtplib",
            "xmlrpc",
            "subprocess",
            "requests",
            "httpx",
            "aiohttp",
            "openai",
            "anthropic",
            "google",
            "boto3",
        }
        for script_path in (COLLECTOR_SCRIPT, OBSERVER_SCRIPT):
            tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden_net_llm_modules)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden_net_llm_modules)

        # Observer must additionally contain zero write/modify/delete/lock calls
        obs_tree = ast.parse(OBSERVER_SCRIPT.read_text(encoding="utf-8"), filename=str(OBSERVER_SCRIPT))
        forbidden_obs_modules = {"shutil", "tempfile", "fcntl"}
        forbidden_obs_attrs = {
            "write",
            "write_text",
            "write_bytes",
            "unlink",
            "rmdir",
            "mkdir",
            "rename",
            "replace",
            "remove",
            "chmod",
            "chown",
            "utime",
            "symlink_to",
            "hardlink_to",
            "touch",
            "O_WRONLY",
            "O_RDWR",
            "O_CREAT",
            "O_TRUNC",
            "O_APPEND",
        }
        for node in ast.walk(obs_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], forbidden_obs_modules)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], forbidden_obs_modules)
            elif isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, forbidden_obs_attrs, f"Forbidden observer attr: {node.attr}")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotEqual(node.func.id, "open", "Observer must use os.open(O_RDONLY)")

        # 5b. Synthetic personal canonical file immutability + CLI --now rejection + subprocess E2E
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            personal_dir = base / "personal_vault"
            personal_dir.mkdir()
            canonical_memory = personal_dir / "MEMORY.md"
            canonical_memory.write_text("# Personal Canonical Memory\nDo not modify.\n", encoding="utf-8")
            mem_sha_before = _sha256_file(canonical_memory)
            mem_mtime_before = canonical_memory.stat().st_mtime_ns

            state_dir = base / "project_state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"
            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "cli-fail-001",
                        "workflow": "ci",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    }
                ],
            )

            # Both CLIs must reject --now and --json with exit code 2
            for bad_flag, extra_args in (("--now", ["2027-01-01T00:00:00Z"]), ("--json", [])):
                proc_col_bad = subprocess.run(
                    [
                        sys.executable,
                        str(COLLECTOR_SCRIPT),
                        "--state-dir",
                        str(state_dir),
                        "--feed",
                        str(feed_path),
                        "--alert-sink",
                        str(alert_sink),
                        bad_flag,
                        *extra_args,
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc_col_bad.returncode, 2)
                self.assertIn(f"unrecognized arguments: {bad_flag}", proc_col_bad.stderr)

                proc_obs_bad = subprocess.run(
                    [
                        sys.executable,
                        str(OBSERVER_SCRIPT),
                        "--state-dir",
                        str(state_dir),
                        "--feed",
                        str(feed_path),
                        bad_flag,
                        *extra_args,
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc_obs_bad.returncode, 2)
                self.assertIn(f"unrecognized arguments: {bad_flag}", proc_obs_bad.stderr)

            # Real subprocess single-shot collector + observer execution
            proc_col = subprocess.run(
                [
                    sys.executable,
                    str(COLLECTOR_SCRIPT),
                    "--state-dir",
                    str(state_dir),
                    "--feed",
                    str(feed_path),
                    "--alert-sink",
                    str(alert_sink),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_col.returncode, 0, proc_col.stderr)
            self.assertTrue(proc_col.stdout.strip().startswith("OK "))

            state_snap_before_obs = _snapshot_tree(state_dir)
            proc_obs_ok = subprocess.run(
                [
                    sys.executable,
                    str(OBSERVER_SCRIPT),
                    "--state-dir",
                    str(state_dir),
                    "--feed",
                    str(feed_path),
                    "--max-stale-seconds",
                    "120",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_obs_ok.returncode, 0, proc_obs_ok.stdout)
            self.assertTrue(proc_obs_ok.stdout.strip().startswith("OK healthy"))
            self.assertEqual(state_snap_before_obs, _snapshot_tree(state_dir))

            # Append lag event -> CLI observer must exit 1 with ALERT
            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "cli-fail-001",
                        "workflow": "ci",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    },
                    {
                        "seq": 2,
                        "event_id": "cli-fail-002",
                        "workflow": "ci",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:01:00Z",
                    },
                ],
            )
            proc_obs_alert = subprocess.run(
                [
                    sys.executable,
                    str(OBSERVER_SCRIPT),
                    "--state-dir",
                    str(state_dir),
                    "--feed",
                    str(feed_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_obs_alert.returncode, 1)
            self.assertTrue(proc_obs_alert.stdout.strip().startswith("ALERT "))
            self.assertIn("collector_lag", proc_obs_alert.stdout)
            self.assertIn("lag=1", proc_obs_alert.stdout)
            self.assertEqual(state_snap_before_obs, _snapshot_tree(state_dir))

            obs_detail = observer.observe_once(state_dir, feed_path)
            self.assertFalse(obs_detail["healthy"])
            self.assertIn("collector_lag", obs_detail["reasons"])
            self.assertEqual(obs_detail["uncollected_lag"], 1)

            # Synthetic personal canonical file remains 100% untouched
            self.assertEqual(_sha256_file(canonical_memory), mem_sha_before)
            self.assertEqual(canonical_memory.stat().st_mtime_ns, mem_mtime_before)

    # 6. Sub-millisecond stale boundary precision & post-lock heartbeat clock
    def test_06_stale_boundary_precision_and_post_lock_heartbeat_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"

            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "ci-clock-001",
                        "workflow": "ci",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    }
                ],
            )

            collector.collect_once(state_dir, feed_path, alert_sink, now_utc=T0)

            # Exact 120.0s boundary is healthy (exit 0)
            at_exact = T0 + timedelta(seconds=120)
            res_exact = observer.observe_once(
                state_dir, feed_path, max_stale_seconds=120, now_utc=at_exact
            )
            self.assertTrue(res_exact["healthy"])
            self.assertEqual(res_exact["reasons"], [])

            # 120.0004s must NOT round down to 120.0s -> stale (exit 1)
            at_over = T0 + timedelta(seconds=120, microseconds=400)
            res_over = observer.observe_once(
                state_dir, feed_path, max_stale_seconds=120, now_utc=at_over
            )
            self.assertFalse(res_over["healthy"])
            self.assertIn("heartbeat_stale", res_over["reasons"])

            class _FakeDatetime(datetime):
                current = at_exact

                @classmethod
                def now(cls, tz=None):
                    return cls.current if tz is None else cls.current.astimezone(tz)

            with patch.object(observer, "datetime", _FakeDatetime):
                _FakeDatetime.current = at_exact
                out_exact = io.StringIO()
                with contextlib.redirect_stdout(out_exact):
                    rc_exact = observer.main(
                        ["--state-dir", str(state_dir), "--feed", str(feed_path), "--max-stale-seconds", "120"]
                    )
                self.assertEqual(rc_exact, 0)
                self.assertTrue(out_exact.getvalue().strip().startswith("OK healthy"))

                _FakeDatetime.current = at_over
                out_over = io.StringIO()
                with contextlib.redirect_stdout(out_over):
                    rc_over = observer.main(
                        ["--state-dir", str(state_dir), "--feed", str(feed_path), "--max-stale-seconds", "120"]
                    )
                self.assertEqual(rc_over, 1)
                self.assertIn("heartbeat_stale", out_over.getvalue())

        # Lock wait of 121s before flock acquisition must write post-lock completion heartbeat
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state_dir = base / "state"
            feed_path = base / "feed.json"
            alert_sink = base / "alerts.jsonl"

            _write_feed(
                feed_path,
                [
                    {
                        "seq": 1,
                        "event_id": "ci-lockwait-001",
                        "workflow": "ci",
                        "status": "failure",
                        "occurred_at": "2027-01-01T12:00:00Z",
                    }
                ],
            )

            clock_now = [T0]
            real_flock = collector.fcntl.flock

            def delayed_flock(fd: int, op: int) -> None:
                if op == collector.fcntl.LOCK_EX:
                    clock_now[0] = clock_now[0] + timedelta(seconds=121)
                real_flock(fd, op)

            class _LockWaitDatetime(datetime):
                @classmethod
                def now(cls, tz=None):
                    return clock_now[0] if tz is None else clock_now[0].astimezone(tz)

            with patch.object(collector.fcntl, "flock", side_effect=delayed_flock), patch.object(
                collector, "datetime", _LockWaitDatetime
            ):
                res = collector.collect_once(state_dir, feed_path, alert_sink)

            self.assertEqual(res["cursor"], 1)
            obs_after_lock = observer.observe_once(
                state_dir, feed_path, max_stale_seconds=120, now_utc=clock_now[0]
            )
            self.assertTrue(obs_after_lock["healthy"], obs_after_lock)
            self.assertEqual(obs_after_lock["heartbeat_age_seconds"], 0.0)
            self.assertEqual(obs_after_lock["uncollected_lag"], 0)


if __name__ == "__main__":
    unittest.main()
