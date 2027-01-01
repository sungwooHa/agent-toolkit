#!/usr/bin/env python3
"""Deterministic local CI failure collector (Python 3 stdlib only).

Reads a local mock CI feed JSON file, records unpromoted failure events into a
project-scoped state directory, writes idempotent alerts to a local mock JSONL
sink, and maintains atomic cursor/ledger/heartbeat state with crash-boundary
recovery. Zero network calls, zero LLM calls, zero external dependencies.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
from typing import Any, Callable

FaultHook = Callable[[str, dict[str, Any]], None]


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_utc(now_utc: datetime | None) -> datetime:
    if now_utc is None:
        return datetime.now(timezone.utc)
    if not isinstance(now_utc, datetime) or now_utc.tzinfo is None:
        raise ValueError("now_utc must be a timezone-aware datetime")
    return now_utc.astimezone(timezone.utc)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.tmp"
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(encoded)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _append_jsonl_durable(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def _load_jsonl_event_ids(path: Path, label: str) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    with open(path, "r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{label} line {line_no} is invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{label} line {line_no} must be a JSON object")
            event_id = obj.get("event_id")
            if not isinstance(event_id, str) or not event_id.strip():
                raise ValueError(f"{label} line {line_no} missing non-empty event_id")
            ids.add(event_id)
    return ids


def _load_state(path: Path) -> tuple[int, set[str]]:
    if not path.exists():
        return 0, set()
    try:
        raw = path.read_text(encoding="utf-8")
        obj = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"state.json is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("state.json must be a JSON object")
    cursor = obj.get("cursor")
    if not _is_strict_int(cursor) or cursor < 0:
        raise ValueError("state.json cursor must be a non-negative integer")
    alerted_raw = obj.get("alerted_ids", [])
    if not isinstance(alerted_raw, list) or not all(
        isinstance(item, str) and item.strip() for item in alerted_raw
    ):
        raise ValueError("state.json alerted_ids must be a list of non-empty strings")
    return cursor, set(alerted_raw)


def _load_feed(feed_path: Path) -> tuple[list[dict[str, Any]], int]:
    try:
        raw = feed_path.read_text(encoding="utf-8")
        obj = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"feed is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("feed must be a JSON object")
    events_raw = obj.get("events")
    if not isinstance(events_raw, list):
        raise ValueError("feed.events must be a list")

    parsed: list[dict[str, Any]] = []
    seen_seqs: set[int] = set()
    for idx, item in enumerate(events_raw):
        if not isinstance(item, dict):
            raise ValueError(f"feed.events[{idx}] must be an object")
        seq = item.get("seq")
        if not _is_strict_int(seq) or seq < 1:
            raise ValueError(f"feed.events[{idx}].seq must be a positive integer")
        if seq in seen_seqs:
            raise ValueError(f"feed contains duplicate seq {seq}")
        seen_seqs.add(seq)

        event_id = item.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError(f"feed.events[{idx}].event_id must be a non-empty string")

        status = item.get("status")
        if not isinstance(status, str) or not status.strip():
            raise ValueError(f"feed.events[{idx}].status must be a non-empty string")

        workflow = item.get("workflow", "unknown")
        if not isinstance(workflow, str) or not workflow.strip():
            raise ValueError(f"feed.events[{idx}].workflow must be a non-empty string")

        occurred_at = item.get("occurred_at", "")
        if not isinstance(occurred_at, str):
            raise ValueError(f"feed.events[{idx}].occurred_at must be a string")

        parsed.append(
            {
                "seq": seq,
                "event_id": event_id,
                "status": status,
                "workflow": workflow,
                "occurred_at": occurred_at,
            }
        )

    parsed.sort(key=lambda ev: ev["seq"])
    head_seq = parsed[-1]["seq"] if parsed else 0
    return parsed, head_seq


def collect_once(
    state_dir: Path,
    feed_path: Path,
    alert_sink: Path,
    *,
    now_utc: datetime | None = None,
    _fault_hook: FaultHook | None = None,
) -> dict[str, Any]:
    """Run one deterministic collection pass under an exclusive state-dir lock.

    ``now_utc`` and ``_fault_hook`` are internal parameters intended only for
    automated tests and are never exposed as CLI flags.
    """
    now = _normalize_utc(now_utc)
    now_iso = _format_utc(now)

    state_dir = Path(state_dir)
    feed_path = Path(feed_path)
    alert_sink = Path(alert_sink)
    state_dir.mkdir(parents=True, exist_ok=True)

    lock_path = state_dir / "collector.lock"
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)

        events, feed_head_seq = _load_feed(feed_path)
        events_path = state_dir / "events.jsonl"
        state_path = state_dir / "state.json"
        heartbeat_path = state_dir / "heartbeat.json"

        cursor, state_alerted_ids = _load_state(state_path)
        recorded_ids = _load_jsonl_event_ids(events_path, "events.jsonl")
        sink_alerted_ids = _load_jsonl_event_ids(alert_sink, "alerts.jsonl")
        effective_alerted_ids = state_alerted_ids | sink_alerted_ids

        recorded_count = 0
        alerted_count = 0
        duplicates_skipped = 0
        non_failures_skipped = 0
        state_dirty = (not state_path.exists()) or (effective_alerted_ids != state_alerted_ids)

        for ev in events:
            seq = ev["seq"]
            if seq <= cursor:
                continue

            if ev["status"] == "failure":
                event_id = ev["event_id"]

                if event_id not in recorded_ids:
                    local_record = {
                        "event_id": event_id,
                        "seq": seq,
                        "workflow": ev["workflow"],
                        "status": ev["status"],
                        "occurred_at": ev["occurred_at"],
                        "collected_at": now_iso,
                        "promotion_state": "unpromoted",
                    }
                    _append_jsonl_durable(events_path, local_record)
                    recorded_ids.add(event_id)
                    recorded_count += 1
                    if _fault_hook is not None:
                        _fault_hook("after_local_record", ev)

                if event_id in effective_alerted_ids:
                    duplicates_skipped += 1
                else:
                    alert_record = {
                        "event_id": event_id,
                        "seq": seq,
                        "workflow": ev["workflow"],
                        "status": ev["status"],
                        "occurred_at": ev["occurred_at"],
                        "alerted_at": now_iso,
                    }
                    _append_jsonl_durable(alert_sink, alert_record)
                    effective_alerted_ids.add(event_id)
                    alerted_count += 1
                    if _fault_hook is not None:
                        _fault_hook("after_alert_write", ev)
            else:
                non_failures_skipped += 1

            cursor = seq
            state_payload = {
                "cursor": cursor,
                "alerted_ids": sorted(effective_alerted_ids),
                "updated_at": now_iso,
            }
            _atomic_write_json(state_path, state_payload)
            state_dirty = False
            if _fault_hook is not None:
                _fault_hook("after_state_write", ev)

        if state_dirty:
            final_state = {
                "cursor": cursor,
                "alerted_ids": sorted(effective_alerted_ids),
                "updated_at": now_iso,
            }
            _atomic_write_json(state_path, final_state)

        heartbeat_payload = {
            "last_heartbeat_at": now_iso,
            "cursor": cursor,
            "feed_head_seq": feed_head_seq,
            "status": "ok",
        }
        _atomic_write_json(heartbeat_path, heartbeat_payload)

        return {
            "status": "ok",
            "collected_at": now_iso,
            "cursor": cursor,
            "feed_head_seq": feed_head_seq,
            "recorded": recorded_count,
            "alerted": alerted_count,
            "duplicates_skipped": duplicates_skipped,
            "non_failures_skipped": non_failures_skipped,
            "total_alerted_ids": len(effective_alerted_ids),
        }
    finally:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic local CI failure collector (stdlib only)."
    )
    parser.add_argument(
        "--state-dir",
        required=True,
        type=Path,
        help="Project-scoped state directory for cursor, ledger, events, and heartbeat.",
    )
    parser.add_argument(
        "--feed",
        required=True,
        type=Path,
        help="Path to local mock CI feed JSON file.",
    )
    parser.add_argument(
        "--alert-sink",
        required=True,
        type=Path,
        help="Path to local mock alert sink JSONL file.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable single-line JSON output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = collect_once(
            state_dir=args.state_dir,
            feed_path=args.feed,
            alert_sink=args.alert_sink,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    else:
        print(
            f"OK cursor={result['cursor']} feed_head_seq={result['feed_head_seq']} "
            f"recorded={result['recorded']} alerted={result['alerted']} "
            f"duplicates_skipped={result['duplicates_skipped']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
