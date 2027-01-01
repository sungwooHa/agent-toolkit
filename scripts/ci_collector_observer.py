#!/usr/bin/env python3
"""Strictly read-only independent observer for the local CI failure collector.

Inspects the collector's heartbeat.json, state.json, and the local mock CI feed
without modifying any file or directory. Fails closed (exit 1) when heartbeat
is missing/corrupt/stale, state or feed is missing/corrupt, or collector cursor
lags behind the feed head sequence. Zero network calls, zero LLM calls.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
from typing import Any


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_utc(now_utc: datetime | None) -> datetime:
    if now_utc is None:
        return datetime.now(timezone.utc)
    if not isinstance(now_utc, datetime) or now_utc.tzinfo is None:
        raise ValueError("now_utc must be a timezone-aware datetime")
    return now_utc.astimezone(timezone.utc)


def _format_utc(dt: datetime) -> str:
    iso = dt.astimezone(timezone.utc).isoformat()
    if iso.endswith("+00:00"):
        return iso[:-6] + "Z"
    return iso


def _parse_utc_iso(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be a non-empty string")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return dt.astimezone(timezone.utc)


def _read_text_readonly(path: Path) -> str:
    fd = os.open(path, os.O_RDONLY)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"not a regular file: {path}")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks).decode("utf-8")


def _read_json_object(path: Path, missing_reason: str, invalid_reason: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        text = _read_text_readonly(path)
    except FileNotFoundError:
        return None, missing_reason
    except (OSError, UnicodeDecodeError):
        return None, invalid_reason

    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, invalid_reason

    if not isinstance(obj, dict):
        return None, invalid_reason
    return obj, None


def _parse_feed_head_seq(feed_path: Path) -> tuple[int | None, str | None]:
    obj, err = _read_json_object(feed_path, "feed_missing", "feed_invalid_json")
    if err is not None or obj is None:
        return None, err

    events = obj.get("events")
    if not isinstance(events, list):
        return None, "feed_invalid_schema"

    head_seq = 0
    seen_seqs: set[int] = set()
    for item in events:
        if not isinstance(item, dict):
            return None, "feed_invalid_schema"
        seq = item.get("seq")
        if not _is_strict_int(seq) or seq < 1 or seq in seen_seqs:
            return None, "feed_invalid_schema"
        seen_seqs.add(seq)
        if seq > head_seq:
            head_seq = seq
    return head_seq, None


def observe_once(
    state_dir: Path,
    feed_path: Path,
    max_stale_seconds: int = 120,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Perform one strictly read-only health check of the collector.

    ``now_utc`` is an internal parameter intended only for automated tests and
    is never exposed as a CLI flag.
    """
    now = _normalize_utc(now_utc)
    if not _is_strict_int(max_stale_seconds) or max_stale_seconds < 0:
        raise ValueError("max_stale_seconds must be a non-negative integer")

    state_dir = Path(state_dir)
    feed_path = Path(feed_path)

    reasons: list[str] = []
    heartbeat_age_seconds: float | None = None
    hb_cursor: int | None = None
    state_cursor: int | None = None

    feed_head_seq, feed_err = _parse_feed_head_seq(feed_path)
    if feed_err is not None:
        reasons.append(feed_err)

    hb_obj, hb_err = _read_json_object(
        state_dir / "heartbeat.json",
        "heartbeat_missing",
        "heartbeat_invalid_json",
    )
    if hb_err is not None or hb_obj is None:
        reasons.append(hb_err or "heartbeat_invalid_json")
    else:
        try:
            hb_time = _parse_utc_iso(hb_obj.get("last_heartbeat_at"))
            raw_hb_cursor = hb_obj.get("cursor")
            if not _is_strict_int(raw_hb_cursor) or raw_hb_cursor < 0:
                raise ValueError("invalid heartbeat cursor")
            hb_cursor = raw_hb_cursor
            heartbeat_age_seconds = round((now - hb_time).total_seconds(), 3)
            if heartbeat_age_seconds > max_stale_seconds:
                reasons.append("heartbeat_stale")
            elif heartbeat_age_seconds < 0:
                reasons.append("heartbeat_in_future")
        except ValueError:
            reasons.append("heartbeat_invalid_schema")

    state_obj, state_err = _read_json_object(
        state_dir / "state.json",
        "state_missing",
        "state_invalid_json",
    )
    if state_err is not None or state_obj is None:
        reasons.append(state_err or "state_invalid_json")
    else:
        raw_state_cursor = state_obj.get("cursor")
        if not _is_strict_int(raw_state_cursor) or raw_state_cursor < 0:
            reasons.append("state_invalid_schema")
        else:
            state_cursor = raw_state_cursor

    collector_cursor: int | None = None
    if hb_cursor is not None and state_cursor is not None:
        collector_cursor = min(hb_cursor, state_cursor)
    elif hb_cursor is not None:
        collector_cursor = hb_cursor
    elif state_cursor is not None:
        collector_cursor = state_cursor

    uncollected_lag: int | None = None
    if feed_head_seq is not None and collector_cursor is not None:
        uncollected_lag = max(0, feed_head_seq - collector_cursor)
        if uncollected_lag > 0:
            reasons.append("collector_lag")

    healthy = len(reasons) == 0
    return {
        "healthy": healthy,
        "reasons": reasons,
        "checked_at": _format_utc(now),
        "collector_cursor": collector_cursor,
        "feed_head_seq": feed_head_seq,
        "uncollected_lag": uncollected_lag,
        "heartbeat_age_seconds": heartbeat_age_seconds,
        "max_stale_seconds": max_stale_seconds,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only independent observer for local CI failure collector."
    )
    parser.add_argument(
        "--state-dir",
        required=True,
        type=Path,
        help="Collector state directory to inspect (read-only).",
    )
    parser.add_argument(
        "--feed",
        required=True,
        type=Path,
        help="Local mock CI feed JSON file to compare against collector cursor.",
    )
    parser.add_argument(
        "--max-stale-seconds",
        type=int,
        default=120,
        help="Maximum allowed heartbeat age in seconds (default: 120).",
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
    if args.max_stale_seconds < 0:
        print("ALERT reasons=invalid_max_stale_seconds")
        return 1

    result = observe_once(
        state_dir=args.state_dir,
        feed_path=args.feed,
        max_stale_seconds=args.max_stale_seconds,
    )
    if args.as_json:
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    elif result["healthy"]:
        print(
            f"OK healthy cursor={result['collector_cursor']} "
            f"feed_head_seq={result['feed_head_seq']} lag=0 "
            f"heartbeat_age={result['heartbeat_age_seconds']}s"
        )
    else:
        reason_str = ",".join(result["reasons"])
        print(
            f"ALERT reasons={reason_str} cursor={result['collector_cursor']} "
            f"feed_head_seq={result['feed_head_seq']} lag={result['uncollected_lag']} "
            f"heartbeat_age={result['heartbeat_age_seconds']}s"
        )
    return 0 if result["healthy"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
