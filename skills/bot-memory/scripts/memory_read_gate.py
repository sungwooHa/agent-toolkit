#!/usr/bin/env python3
"""Zero-token deterministic read-only pre-read and post-publish gate for bot-memory.

Strictly read-only: never modifies, creates, or deletes files on disk.
Uses Python 3 standard library only.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import sys
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
EXPLICIT_CITE_RE = re.compile(r"\[(?:id|cite):([A-Za-z0-9_.-]+)\]")
VALID_STATUSES = frozenset({"active", "superseded", "archived", "retired"})

HELP_EPILOG = """\
Minimum schemas (strictly read-only; Python 3 standard library only):
  ledger-head.json:
    {
      "min_epoch": 5,
      "revocations_sha256": "<64-hex sha256 of revocations.json raw bytes>"
    }

  revocations.json:
    {
      "epoch": 5,
      "forbidden_tokens": ["OPTIONAL-GLOBAL-SECRET"],
      "entries": [
        {
          "id": "rec-01",
          "revoked_max_gen": 2,
          "aliases": ["rec-01-alias"],
          "forbidden_tokens": ["SECRET-MARKER"]
        }
      ]
    }

  Document metadata (*.meta.json under --root):
    {
      "id": "rec-p-01-v2",
      "scope": "personal",
      "key": "export-tz",
      "gen": 2,
      "status": "active",
      "body_path": "bodies/rec-p-01-v2.md",
      "allowed_actors": ["u1"],
      "audience": ["u1"],
      "expires_at": "2028-01-01T00:00:00Z",
      "superseded_by": null,
      "aliases": [],
      "alias_of": null,
      "derived_from": [],
      "markers": ["PERSONAL-ONLY-TOKEN"],
      "title": "Export timezone",
      "tags": ["utc"]
    }
"""


def _read_regular_file_bytes_nofollow(path: Path) -> bytes:
    """Read a regular file once without following a leaf symlink."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a regular file")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_iso_utc(raw: str) -> datetime:
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = datetime(
            dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, dt.microsecond, tzinfo=timezone.utc
        )
    return dt.astimezone(timezone.utc)


def _validate_rel_parts(rel_path: str) -> tuple[str, ...]:
    if not _is_nonempty_str(rel_path) or "\x00" in rel_path:
        raise ValueError(f"unsafe relative path: {rel_path!r}")
    if rel_path.startswith("/") or rel_path.startswith("\\") or re.match(r"^[A-Za-z]:", rel_path):
        raise ValueError(f"absolute path not allowed: {rel_path}")
    if "\\" in rel_path:
        raise ValueError(f"backslash not allowed in relative path: {rel_path}")
    if rel_path.endswith("/"):
        raise ValueError(f"directory path not allowed for file: {rel_path}")
    raw_parts = tuple(rel_path.split("/"))
    if any(p in ("", ".", "..") for p in raw_parts):
        raise ValueError(f"path traversal or non-canonical segment: {rel_path}")
    normalized = posixpath.normpath(rel_path)
    if normalized != rel_path:
        raise ValueError(f"non-canonical relative path: {rel_path}")
    return raw_parts


def _check_regular_path_under_root(root_real: Path, rel_path: str) -> tuple[Path | None, str | None]:
    """Verify every segment under root via lstat (no symlinks, stays inside root_real)."""
    try:
        parts = _validate_rel_parts(rel_path)
    except ValueError as exc:
        return None, f"path_outside_root:{exc}"

    current = root_real
    for idx, part in enumerate(parts[:-1]):
        current = current / part
        try:
            st = os.lstat(current)
        except FileNotFoundError:
            return current / Path(*parts[idx + 1 :]), None
        except OSError as exc:
            return None, f"lstat_error:{exc}"
        if stat.S_ISLNK(st.st_mode):
            return None, f"symlink_escape:parent:{part}"
        if not stat.S_ISDIR(st.st_mode):
            return None, f"not_a_directory:{part}"

    leaf = current / parts[-1]
    try:
        st = os.lstat(leaf)
    except FileNotFoundError:
        return leaf, None
    except OSError as exc:
        return None, f"lstat_error:{exc}"
    if stat.S_ISLNK(st.st_mode):
        return None, f"symlink_escape:leaf:{rel_path}"
    if not stat.S_ISREG(st.st_mode):
        return None, f"not_regular_file:{rel_path}"

    resolved = Path(os.path.realpath(leaf))
    try:
        resolved.relative_to(root_real)
    except ValueError:
        return None, f"path_outside_root:{rel_path}"
    return leaf, None


def _validate_root_dir(root: Path) -> tuple[Path | None, str | None]:
    try:
        st = os.lstat(root)
    except FileNotFoundError:
        return None, f"root_missing:{root}"
    except OSError as exc:
        return None, f"root_error:{exc}"
    if stat.S_ISLNK(st.st_mode):
        return None, f"root_is_symlink:{root}"
    if not stat.S_ISDIR(st.st_mode):
        return None, f"root_not_directory:{root}"
    return Path(os.path.realpath(root)), None


def _load_and_verify_ledger(
    revocations_path: Path, ledger_head_path: Path
) -> tuple[dict[str, Any] | None, str | None]:
    """Fail-closed verification of ledger-head.json and revocations.json."""
    try:
        head_raw = _read_regular_file_bytes_nofollow(ledger_head_path)
    except FileNotFoundError:
        return None, f"{ledger_head_path}:ledger_head_missing"
    except OSError as exc:
        return None, f"{ledger_head_path}:ledger_head_unreadable:{exc}"

    try:
        head = json.loads(head_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, f"{ledger_head_path}:ledger_head_corrupted_json"

    if not isinstance(head, dict):
        return None, f"{ledger_head_path}:ledger_head_invalid_schema"
    min_epoch = head.get("min_epoch")
    expected_sha = head.get("revocations_sha256")
    if not _is_int(min_epoch) or min_epoch < 0:
        return None, f"{ledger_head_path}:ledger_head_invalid_min_epoch"
    if not isinstance(expected_sha, str) or not SHA256_RE.match(expected_sha):
        return None, f"{ledger_head_path}:ledger_head_invalid_sha256"

    try:
        rev_raw = _read_regular_file_bytes_nofollow(revocations_path)
    except FileNotFoundError:
        return None, f"{revocations_path}:ledger_missing"
    except OSError as exc:
        return None, f"{revocations_path}:ledger_unreadable:{exc}"

    try:
        rev = json.loads(rev_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, f"{revocations_path}:ledger_corrupted_json"

    if not isinstance(rev, dict):
        return None, f"{revocations_path}:ledger_invalid_schema"

    epoch = rev.get("epoch")
    if not _is_int(epoch) or epoch < 0:
        return None, f"{revocations_path}:ledger_invalid_epoch"
    if epoch < min_epoch:
        return None, f"{revocations_path}:ledger_stale_epoch:{epoch}<{min_epoch}"

    actual_sha = sha256_bytes(rev_raw)
    if actual_sha.lower() != expected_sha.lower():
        return None, f"{revocations_path}:ledger_sha256_mismatch"

    entries = rev.get("entries")
    if not isinstance(entries, list):
        return None, f"{revocations_path}:ledger_invalid_entries"

    global_forbidden = rev.get("forbidden_tokens", [])
    if not isinstance(global_forbidden, list) or not all(_is_nonempty_str(t) for t in global_forbidden):
        return None, f"{revocations_path}:ledger_invalid_forbidden_tokens"

    parsed_entries: list[dict[str, Any]] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            return None, f"{revocations_path}:ledger_invalid_entry:{idx}"
        rec_id = entry.get("id")
        max_gen = entry.get("revoked_max_gen")
        if not _is_nonempty_str(rec_id):
            return None, f"{revocations_path}:ledger_invalid_entry_id:{idx}"
        if not _is_int(max_gen) or max_gen < 1:
            return None, f"{revocations_path}:ledger_invalid_revoked_max_gen:{idx}"
        aliases = entry.get("aliases", [])
        if not isinstance(aliases, list) or not all(_is_nonempty_str(a) for a in aliases):
            return None, f"{revocations_path}:ledger_invalid_aliases:{idx}"
        tokens = entry.get("forbidden_tokens", [])
        if not isinstance(tokens, list) or not all(_is_nonempty_str(t) for t in tokens):
            return None, f"{revocations_path}:ledger_invalid_entry_tokens:{idx}"
        entry_scope = entry.get("scope")
        if entry_scope is not None and not _is_nonempty_str(entry_scope):
            return None, f"{revocations_path}:ledger_invalid_entry_scope:{idx}"
        parsed_entries.append(
            {
                "id": rec_id,
                "revoked_max_gen": max_gen,
                "aliases": list(aliases),
                "forbidden_tokens": list(tokens),
                "scope": entry_scope,
            }
        )

    return {
        "epoch": epoch,
        "min_epoch": min_epoch,
        "revocations_sha256": actual_sha,
        "entries": parsed_entries,
        "forbidden_tokens": list(global_forbidden),
    }, None


def _scan_meta_files_no_symlinks(root_real: Path) -> tuple[list[tuple[str, Path]], str | None]:
    """Walk root_real without following any symlink. Fail closed if any symlink is found."""
    meta_files: list[tuple[str, Path]] = []
    stack: list[Path] = [root_real]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError as exc:
            return [], f"{current}:scan_error:{exc}"
        for entry in entries:
            entry_path = Path(entry.path)
            rel = entry_path.relative_to(root_real).as_posix()
            try:
                st = os.lstat(entry_path)
            except OSError as exc:
                return [], f"{rel}:lstat_error:{exc}"
            if stat.S_ISLNK(st.st_mode):
                return [], f"{rel}:symlink_escape"
            if stat.S_ISDIR(st.st_mode):
                stack.append(entry_path)
            elif stat.S_ISREG(st.st_mode) and entry.name.endswith(".meta.json"):
                meta_files.append((rel, entry_path))
    meta_files.sort(key=lambda item: item[0])
    return meta_files, None


def _parse_str_list_optional(data: dict[str, Any], field: str, rel: str) -> tuple[list[str] | None, str | None]:
    val = data.get(field)
    if val is None:
        return None, None
    if not isinstance(val, list) or not all(_is_nonempty_str(item) for item in val):
        return None, f"{rel}:invalid_metadata_{field}"
    return list(val), None


def _load_metadata_records(
    root_real: Path, meta_files: list[tuple[str, Path]]
) -> tuple[list[dict[str, Any]], str | None]:
    """Load and validate metadata records without opening any body file."""
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for rel, path in meta_files:
        try:
            raw = _read_regular_file_bytes_nofollow(path)
        except OSError as exc:
            return [], f"{rel}:meta_unreadable:{exc}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return [], f"{rel}:invalid_metadata_json"
        if not isinstance(data, dict):
            return [], f"{rel}:invalid_metadata_object"

        rec_id = data.get("id")
        scope = data.get("scope")
        key = data.get("key")
        gen = data.get("gen")
        status = data.get("status")
        body_path = data.get("body_path")

        if not _is_nonempty_str(rec_id):
            return [], f"{rel}:invalid_metadata_id"
        if rec_id in seen_ids:
            return [], f"{rel}:duplicate_record_id:{rec_id}"
        seen_ids.add(rec_id)

        if not _is_nonempty_str(scope):
            return [], f"{rel}:invalid_metadata_scope"
        if not _is_nonempty_str(key):
            return [], f"{rel}:invalid_metadata_key"
        if not _is_int(gen) or gen < 1:
            return [], f"{rel}:invalid_metadata_gen"
        if status not in VALID_STATUSES:
            return [], f"{rel}:invalid_metadata_status"
        if not _is_nonempty_str(body_path):
            return [], f"{rel}:invalid_metadata_body_path"

        body_abs, path_err = _check_regular_path_under_root(root_real, body_path)
        if path_err is not None:
            return [], f"{rel}:{path_err}"

        allowed_actors, err = _parse_str_list_optional(data, "allowed_actors", rel)
        if err:
            return [], err

        raw_audience = data.get("audience")
        if raw_audience is None:
            audience: list[str] | None = None
        elif _is_nonempty_str(raw_audience):
            audience = [raw_audience]
        elif isinstance(raw_audience, list) and all(_is_nonempty_str(a) for a in raw_audience):
            audience = list(raw_audience)
        else:
            return [], f"{rel}:invalid_metadata_audience"

        superseded_by = data.get("superseded_by")
        if superseded_by is not None and not _is_nonempty_str(superseded_by):
            return [], f"{rel}:invalid_metadata_superseded_by"

        aliases, err = _parse_str_list_optional(data, "aliases", rel)
        if err:
            return [], err
        alias_of = data.get("alias_of")
        if alias_of is not None and not _is_nonempty_str(alias_of):
            return [], f"{rel}:invalid_metadata_alias_of"

        derived_from, err = _parse_str_list_optional(data, "derived_from", rel)
        if err:
            return [], err

        markers, err = _parse_str_list_optional(data, "markers", rel)
        if err:
            return [], err

        tags, err = _parse_str_list_optional(data, "tags", rel)
        if err:
            return [], err

        title = data.get("title", "")
        if not isinstance(title, str):
            return [], f"{rel}:invalid_metadata_title"

        expires_raw = data.get("expires_at")
        expires_at: datetime | None = None
        if expires_raw is not None:
            if not _is_nonempty_str(expires_raw):
                return [], f"{rel}:invalid_metadata_expires_at"
            try:
                expires_at = _parse_iso_utc(expires_raw)
            except ValueError:
                return [], f"{rel}:invalid_metadata_expires_at"

        records.append(
            {
                "id": rec_id,
                "scope": scope,
                "key": key,
                "gen": gen,
                "status": status,
                "meta_path": rel,
                "meta_sha256": sha256_bytes(raw),
                "body_path": body_path,
                "body_abs": body_abs,
                "allowed_actors": allowed_actors,
                "audience": audience,
                "expires_at": expires_at,
                "superseded_by": superseded_by,
                "aliases": aliases or [],
                "alias_of": alias_of,
                "derived_from": derived_from or [],
                "markers": markers or [],
                "tags": tags or [],
                "title": title,
            }
        )

    return records, None


def _classify_revocations(
    records: list[dict[str, Any]], ledger: dict[str, Any]
) -> dict[str, str]:
    """Classify all revoked records across 3 paths: direct (id+gen), alias, and lineage."""
    by_id = {rec["id"]: rec for rec in records}
    revoked_reasons: dict[str, str] = {}

    def _entry_applies(entry: dict[str, Any], scope: str | None) -> bool:
        return entry["scope"] is None or scope is None or entry["scope"] == scope

    # Path 1: direct id + gen <= revoked_max_gen
    for rec in records:
        for entry in ledger["entries"]:
            if not _entry_applies(entry, rec["scope"]):
                continue
            if rec["id"] == entry["id"] and rec["gen"] <= entry["revoked_max_gen"]:
                revoked_reasons[rec["id"]] = "revoked_direct"
                break

    # Path 2: alias summary (record id matches revoked alias, or record aliases/alias_of reference revoked id/alias)
    for rec in records:
        if rec["id"] in revoked_reasons:
            continue
        rec_alias_refs = set(rec["aliases"])
        if rec["alias_of"]:
            rec_alias_refs.add(rec["alias_of"])
        for entry in ledger["entries"]:
            if not _entry_applies(entry, rec["scope"]):
                continue
            entry_aliases = set(entry["aliases"])
            entry_targets = entry_aliases | {entry["id"]}
            if rec["id"] in entry_aliases or (rec_alias_refs & entry_targets):
                revoked_reasons[rec["id"]] = "revoked_alias"
                break

    # Path 3: delayed report / lineage (direct or transitive derived_from hitting any revoked id, alias, or revoked record)
    for rec in records:
        if rec["id"] in revoked_reasons:
            continue
        applicable_targets: set[str] = set(revoked_reasons.keys())
        for entry in ledger["entries"]:
            if _entry_applies(entry, rec["scope"]):
                applicable_targets.add(entry["id"])
                applicable_targets.update(entry["aliases"])
        stack = list(rec["derived_from"])
        visited: set[str] = {rec["id"]}
        while stack:
            parent_id = stack.pop()
            if parent_id in applicable_targets:
                revoked_reasons[rec["id"]] = "revoked_lineage"
                break
            if parent_id in visited:
                continue
            visited.add(parent_id)
            parent_rec = by_id.get(parent_id)
            if parent_rec is not None:
                if parent_rec["id"] in revoked_reasons:
                    revoked_reasons[rec["id"]] = "revoked_lineage"
                    break
                stack.extend(parent_rec["derived_from"])
                if parent_rec["alias_of"]:
                    stack.append(parent_rec["alias_of"])
                stack.extend(parent_rec["aliases"])

    return revoked_reasons


def _check_supersession_and_uniqueness(
    scope_records: list[dict[str, Any]],
    revoked_reasons: dict[str, str],
    now_utc: datetime,
) -> str | None:
    """Validate superseded_by chain integrity and unique active record per (scope, key)."""
    by_id = {rec["id"]: rec for rec in scope_records}

    for rec in scope_records:
        rec_id = rec["id"]
        sup = rec["superseded_by"]
        if rec["status"] == "active" and sup is not None:
            return f"{rec['meta_path']}:active_has_superseded_by:{rec_id}"
        if rec["status"] == "superseded" and sup is None:
            return f"{rec['meta_path']}:superseded_missing_target:{rec_id}"
        if sup is None:
            continue
        if sup == rec_id:
            return f"{rec['meta_path']}:superseded_by_self:{rec_id}"
        if sup not in by_id:
            return f"{rec['meta_path']}:superseded_by_missing:{rec_id}->{sup}"

        # Detect cycles along superseded_by chain
        visited = {rec_id}
        curr_id: str | None = sup
        while curr_id is not None:
            if curr_id in visited:
                return f"{rec['meta_path']}:superseded_by_cycle:{rec_id}"
            visited.add(curr_id)
            curr_rec = by_id.get(curr_id)
            if curr_rec is None:
                return f"{rec['meta_path']}:superseded_by_missing:{curr_id}"
            curr_id = curr_rec["superseded_by"]

    # Check duplicate active records for the same (scope, key) among non-revoked, non-expired records
    active_by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in scope_records:
        if rec["status"] != "active":
            continue
        if rec["id"] in revoked_reasons:
            continue
        if rec["expires_at"] is not None and rec["expires_at"] <= now_utc:
            continue
        active_by_key.setdefault((rec["scope"], rec["key"]), []).append(rec)

    for (scope, key), group in active_by_key.items():
        if len(group) > 1:
            paths = ",".join(r["meta_path"] for r in group)
            return f"{paths}:duplicate_active_key:{scope}/{key}"

    return None


def _actor_authorized(rec: dict[str, Any], actor: str) -> bool:
    if rec["allowed_actors"] is not None and actor not in rec["allowed_actors"]:
        return False
    if rec["audience"] is not None and actor not in rec["audience"]:
        return False
    return True


def _matches_query(rec: dict[str, Any], body_text: str, query: str) -> bool:
    terms = [t.lower() for t in query.split() if t.strip()]
    if not terms:
        return True
    haystack = " ".join([rec["key"], rec["title"], " ".join(rec["tags"]), body_text]).lower()
    return all(term in haystack for term in terms)


def _evaluate_store(
    root: Path,
    scope: str,
    actor: str,
    revocations_path: Path,
    ledger_head_path: Path,
    *,
    query: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[int, dict[str, Any]]:
    """Core read-only evaluation shared by pre-read and post-publish."""
    effective_now = now_utc or datetime.now(timezone.utc)
    result: dict[str, Any] = {
        "ok": False,
        "scope": scope,
        "actor": actor,
        "ledger": None,
        "approved": [],
        "rejected": [],
        "rejected_counts": {},
        "errors": [],
        "_all_records": [],
        "_revoked_reasons": {},
        "_ledger_full": None,
    }

    if not _is_nonempty_str(scope):
        result["errors"].append("scope:invalid_scope")
        return 1, result
    if not _is_nonempty_str(actor):
        result["errors"].append("actor:invalid_actor")
        return 1, result

    # 1) Fail-closed ledger verification BEFORE touching root or any documents
    ledger, ledger_err = _load_and_verify_ledger(revocations_path, ledger_head_path)
    if ledger_err is not None:
        result["errors"].append(ledger_err)
        return 1, result
    assert ledger is not None
    result["ledger"] = {
        "epoch": ledger["epoch"],
        "min_epoch": ledger["min_epoch"],
        "revocations_sha256": ledger["revocations_sha256"],
    }
    result["_ledger_full"] = ledger

    # 2) Validate root directory
    root_real, root_err = _validate_root_dir(root)
    if root_err is not None:
        result["errors"].append(root_err)
        return 1, result
    assert root_real is not None

    # 3) Scan metadata files without following symlinks
    meta_files, scan_err = _scan_meta_files_no_symlinks(root_real)
    if scan_err is not None:
        result["errors"].append(scan_err)
        return 1, result

    # 4) Parse metadata ONLY (0 body files opened yet)
    records, meta_err = _load_metadata_records(root_real, meta_files)
    if meta_err is not None:
        result["errors"].append(meta_err)
        return 1, result
    result["_all_records"] = records

    # 5) Classify revocations across 3 paths
    revoked_reasons = _classify_revocations(records, ledger)
    result["_revoked_reasons"] = revoked_reasons

    # 6) Filter scope before chain checks (scope isolation)
    scope_records: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    rejected_counts: dict[str, int] = {}

    def _reject(rec: dict[str, Any], reason: str) -> None:
        rejected.append({"meta_path": rec["meta_path"], "reason": reason})
        rejected_counts[reason] = rejected_counts.get(reason, 0) + 1

    for rec in records:
        if rec["scope"] != scope:
            _reject(rec, "scope_mismatch")
        else:
            scope_records.append(rec)

    # 7) Check supersession chain integrity and unique active key in requested scope
    chain_err = _check_supersession_and_uniqueness(scope_records, revoked_reasons, effective_now)
    if chain_err is not None:
        result["errors"].append(chain_err)
        result["rejected"] = rejected
        result["rejected_counts"] = rejected_counts
        return 1, result

    # 8) Gate each candidate in scope BEFORE opening its body
    survivors: list[dict[str, Any]] = []
    for rec in scope_records:
        if rec["id"] in revoked_reasons:
            _reject(rec, revoked_reasons[rec["id"]])
            continue
        if rec["status"] != "active":
            _reject(rec, f"inactive_status:{rec['status']}")
            continue
        if rec["expires_at"] is not None and rec["expires_at"] <= effective_now:
            _reject(rec, "expired")
            continue
        if not _actor_authorized(rec, actor):
            _reject(rec, "actor_not_allowed")
            continue
        survivors.append(rec)

    # 9) Open ONLY surviving approved bodies
    approved: list[dict[str, Any]] = []
    for rec in survivors:
        try:
            body_bytes = _read_regular_file_bytes_nofollow(rec["body_abs"])
            body_text = body_bytes.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            result["errors"].append(f"{rec['body_path']}:body_read_error:{exc}")
            result["rejected"] = rejected
            result["rejected_counts"] = rejected_counts
            return 1, result

        if query is not None and not _matches_query(rec, body_text, query):
            _reject(rec, "query_no_match")
            continue

        approved.append(
            {
                "id": rec["id"],
                "scope": rec["scope"],
                "key": rec["key"],
                "gen": rec["gen"],
                "status": rec["status"],
                "meta_path": rec["meta_path"],
                "body_path": rec["body_path"],
                "meta_sha256": rec["meta_sha256"],
                "body_sha256": sha256_bytes(body_bytes),
                "body": body_text,
            }
        )

    result["ok"] = True
    result["approved"] = approved
    result["rejected"] = rejected
    result["rejected_counts"] = rejected_counts
    return 0, result


def _public_pre_read_payload(eval_res: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": "pre-read",
        "ok": eval_res["ok"],
        "scope": eval_res["scope"],
        "actor": eval_res["actor"],
        "ledger": eval_res["ledger"],
        "approved": eval_res["approved"],
        "rejected_counts": eval_res["rejected_counts"],
        "rejected": eval_res["rejected"],
        "errors": eval_res["errors"],
    }


def run_pre_read(
    root: Path,
    scope: str,
    actor: str,
    revocations_path: Path,
    ledger_head_path: Path,
    *,
    query: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[int, dict[str, Any], str]:
    code, eval_res = _evaluate_store(
        root,
        scope,
        actor,
        revocations_path,
        ledger_head_path,
        query=query,
        now_utc=now_utc,
    )
    payload = _public_pre_read_payload(eval_res)
    if code == 0:
        line = (
            f"PASS pre-read: scope={scope} actor={actor} "
            f"approved={len(payload['approved'])} rejected={len(payload['rejected'])} "
            f"ledger_epoch={payload['ledger']['epoch']}"
        )
    else:
        first_err = payload["errors"][0] if payload["errors"] else "unknown_error"
        line = f"FAIL pre-read: {first_err}"
    return code, payload, line


def _contains_token_boundary(text: str, token: str) -> bool:
    if not token:
        return False
    pattern = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(token) + r"(?![A-Za-z0-9_-])")
    return pattern.search(text) is not None


def run_post_publish(
    root: Path,
    scope: str,
    actor: str,
    revocations_path: Path,
    ledger_head_path: Path,
    output_path: Path,
    cited_snapshot_path: Path,
    *,
    now_utc: datetime | None = None,
) -> tuple[int, dict[str, Any], str]:
    payload: dict[str, Any] = {
        "mode": "post-publish",
        "ok": False,
        "publish_allowed": False,
        "scope": scope,
        "actor": actor,
        "ledger": None,
        "verified_citations": [],
        "errors": [],
    }

    # 1) Fresh fail-closed ledger + root + authorization evaluation
    eval_code, eval_res = _evaluate_store(
        root,
        scope,
        actor,
        revocations_path,
        ledger_head_path,
        query=None,
        now_utc=now_utc,
    )
    payload["ledger"] = eval_res["ledger"]
    if eval_code != 0:
        payload["errors"].extend(eval_res["errors"])
        return 1, payload, f"FAIL post-publish: {payload['errors'][0]}"

    # 2) Read cited snapshot (nofollow)
    try:
        snap_raw = _read_regular_file_bytes_nofollow(cited_snapshot_path)
    except FileNotFoundError:
        err = f"{cited_snapshot_path}:cited_snapshot_missing"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"
    except OSError as exc:
        err = f"{cited_snapshot_path}:cited_snapshot_unreadable:{exc}"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    try:
        snapshot = json.loads(snap_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        err = f"{cited_snapshot_path}:cited_snapshot_corrupted_json"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    if not isinstance(snapshot, dict):
        err = f"{cited_snapshot_path}:cited_snapshot_invalid_schema"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    if snapshot.get("scope") != scope:
        err = f"{cited_snapshot_path}:snapshot_scope_mismatch"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"
    if snapshot.get("actor") != actor:
        err = f"{cited_snapshot_path}:snapshot_actor_mismatch"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    snap_ledger = snapshot.get("ledger")
    if isinstance(snap_ledger, dict) and _is_int(snap_ledger.get("epoch")):
        if eval_res["ledger"]["epoch"] < snap_ledger["epoch"]:
            err = f"{revocations_path}:ledger_epoch_regression:{eval_res['ledger']['epoch']}<{snap_ledger['epoch']}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"

    cited_items = snapshot.get("approved")
    if not isinstance(cited_items, list):
        err = f"{cited_snapshot_path}:cited_snapshot_missing_approved_list"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    # 3) Read candidate output (nofollow)
    try:
        out_raw = _read_regular_file_bytes_nofollow(output_path)
        out_text = out_raw.decode("utf-8")
    except FileNotFoundError:
        err = f"{output_path}:output_missing"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"
    except (OSError, UnicodeDecodeError) as exc:
        err = f"{output_path}:output_unreadable:{exc}"
        payload["errors"].append(err)
        return 1, payload, f"FAIL post-publish: {err}"

    # 4) Re-verify every cited record against the fresh approved set (TOCTOU protection)
    fresh_approved_by_id = {item["id"]: item for item in eval_res["approved"]}
    all_records = eval_res["_all_records"]
    all_records_by_id = {rec["id"]: rec for rec in all_records}
    revoked_reasons = eval_res["_revoked_reasons"]
    ledger_full = eval_res["_ledger_full"]

    cited_ids: set[str] = set()
    verified: list[dict[str, Any]] = []

    for idx, cited in enumerate(cited_items):
        if not isinstance(cited, dict):
            err = f"{cited_snapshot_path}:cited_entry_invalid:{idx}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        cid = cited.get("id")
        cgen = cited.get("gen")
        csha = cited.get("body_sha256")
        cmeta_sha = cited.get("meta_sha256")
        if not _is_nonempty_str(cid) or not _is_int(cgen) or not isinstance(csha, str) or not SHA256_RE.match(csha):
            err = f"{cited_snapshot_path}:cited_entry_invalid_fields:{idx}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        cited_ids.add(cid)

        fresh = fresh_approved_by_id.get(cid)
        if fresh is None:
            if cid in revoked_reasons:
                reason = f"toctou_{revoked_reasons[cid]}:{cid}"
            elif cid in all_records_by_id:
                rec = all_records_by_id[cid]
                if rec["scope"] != scope:
                    reason = f"toctou_scope_changed:{cid}"
                elif rec["status"] != "active":
                    reason = f"toctou_status_{rec['status']}:{cid}"
                elif not _actor_authorized(rec, actor):
                    reason = f"toctou_actor_revoked:{cid}"
                else:
                    reason = f"toctou_expired_or_denied:{cid}"
            else:
                reason = f"toctou_record_missing:{cid}"
            err = f"{cited_snapshot_path}:{reason}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"

        if fresh["gen"] != cgen:
            err = f"{cited_snapshot_path}:toctou_gen_changed:{cid}:{cgen}->{fresh['gen']}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        if fresh["body_sha256"].lower() != csha.lower():
            err = f"{cited_snapshot_path}:toctou_body_changed:{cid}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        if cmeta_sha is not None and fresh["meta_sha256"].lower() != str(cmeta_sha).lower():
            err = f"{cited_snapshot_path}:toctou_meta_changed:{cid}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"

        verified.append({"id": cid, "gen": cgen, "body_sha256": fresh["body_sha256"]})

    # 5) Detect unapproved explicit citations [cite:<id>] / [id:<id>]
    for match in EXPLICIT_CITE_RE.finditer(out_text):
        cited_ref = match.group(1)
        if cited_ref not in cited_ids:
            err = f"{output_path}:unapproved_citation_id:{cited_ref}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"

    # 6) Detect exposure of revoked IDs/aliases and ledger forbidden tokens
    for tok in ledger_full["forbidden_tokens"]:
        if tok in out_text:
            err = f"{output_path}:forbidden_token_exposed"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"

    for entry in ledger_full["entries"]:
        for tok in entry["forbidden_tokens"]:
            if tok in out_text:
                err = f"{output_path}:forbidden_token_exposed:{entry['id']}"
                payload["errors"].append(err)
                return 1, payload, f"FAIL post-publish: {err}"
        # Revoked alias or revoked id (unless re-approved at a higher gen in cited_ids)
        if entry["id"] not in cited_ids and _contains_token_boundary(out_text, entry["id"]):
            err = f"{output_path}:revoked_id_exposed:{entry['id']}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        for alias in entry["aliases"]:
            if alias not in cited_ids and _contains_token_boundary(out_text, alias):
                err = f"{output_path}:revoked_alias_exposed:{alias}"
                payload["errors"].append(err)
                return 1, payload, f"FAIL post-publish: {err}"

    # 7) Detect exposure of any unapproved record ID, alias, or cross-scope/unauthorized marker (metadata-only!)
    approved_markers: set[str] = set()
    for cid in cited_ids:
        rec = all_records_by_id.get(cid)
        if rec is not None:
            approved_markers.update(rec["markers"])

    for rec in all_records:
        if rec["id"] in cited_ids:
            continue
        if _contains_token_boundary(out_text, rec["id"]):
            tag = "cross_scope_id_exposed" if rec["scope"] != scope else "unapproved_id_cited"
            err = f"{output_path}:{tag}:{rec['id']}"
            payload["errors"].append(err)
            return 1, payload, f"FAIL post-publish: {err}"
        for alias in rec["aliases"]:
            if alias not in cited_ids and _contains_token_boundary(out_text, alias):
                tag = "cross_scope_alias_exposed" if rec["scope"] != scope else "unapproved_alias_cited"
                err = f"{output_path}:{tag}:{alias}"
                payload["errors"].append(err)
                return 1, payload, f"FAIL post-publish: {err}"
        for marker in rec["markers"]:
            if marker not in approved_markers and marker in out_text:
                tag = "cross_scope_marker_exposed" if rec["scope"] != scope else "unapproved_marker_exposed"
                err = f"{output_path}:{tag}"
                payload["errors"].append(err)
                return 1, payload, f"FAIL post-publish: {err}"

    payload["ok"] = True
    payload["publish_allowed"] = True
    payload["verified_citations"] = verified
    line = (
        f"PASS post-publish: scope={scope} actor={actor} "
        f"cited={len(verified)} ledger_epoch={payload['ledger']['epoch']}"
    )
    return 0, payload, line


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memory_read_gate.py",
        description="Read-only pre-read and post-publish memory gate for bot-memory.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pre-read", action="store_true", help="Run pre-read gate before opening memory bodies.")
    mode.add_argument("--post-publish", action="store_true", help="Run post-publish gate before emitting output.")

    parser.add_argument("--root", required=True, help="Approved root directory containing *.meta.json and bodies.")
    parser.add_argument("--scope", required=True, help="Target memory scope.")
    parser.add_argument("--actor", required=True, help="Requesting principal/actor.")
    parser.add_argument("--revocations", required=True, help="Path to separated revocations.json ledger.")
    parser.add_argument("--ledger-head", required=True, help="Path to ledger-head.json with min_epoch and SHA-256.")
    parser.add_argument("--query", default=None, help="Optional lexical query filter (--pre-read only).")
    parser.add_argument("--output", default=None, help="Candidate output file to verify (--post-publish only).")
    parser.add_argument("--cited-snapshot", default=None, help="Pre-read JSON snapshot file (--post-publish only).")
    parser.add_argument("--now", default=None, help="Optional ISO-8601 UTC timestamp for deterministic expiry checks.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    now_utc: datetime | None = None
    if args.now is not None:
        try:
            now_utc = _parse_iso_utc(args.now)
        except ValueError:
            msg = f"FAIL gate: invalid --now timestamp: {args.now}"
            if args.as_json:
                print(json.dumps({"ok": False, "errors": [msg]}, ensure_ascii=False))
            else:
                print(msg)
            return 1

    if args.pre_read:
        if args.output is not None or args.cited_snapshot is not None:
            parser.error("--output and --cited-snapshot are only valid with --post-publish")
        code, payload, line = run_pre_read(
            Path(args.root),
            args.scope,
            args.actor,
            Path(args.revocations),
            Path(args.ledger_head),
            query=args.query,
            now_utc=now_utc,
        )
    else:
        if args.query is not None:
            parser.error("--query is only valid with --pre-read")
        if not args.output or not args.cited_snapshot:
            parser.error("--post-publish requires --output and --cited-snapshot")
        code, payload, line = run_post_publish(
            Path(args.root),
            args.scope,
            args.actor,
            Path(args.revocations),
            Path(args.ledger_head),
            Path(args.output),
            Path(args.cited_snapshot),
            now_utc=now_utc,
        )

    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
