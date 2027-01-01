"""Zero-token deterministic unit tests for bot-memory read-only pre-read and post-publish gate.

Runs exclusively on synthetic tempfile fixtures outside any real user or bot home directory,
with zero model calls.
"""
from __future__ import annotations

import ast
from datetime import datetime, timezone
import filecmp
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "bot-memory"
GATE_SCRIPT = SKILL_DIR / "scripts" / "memory_read_gate.py"
ORCA_INSTALL_SH = ROOT / "integrations" / "orca" / "install-skill.sh"

_spec = importlib.util.spec_from_file_location("memory_read_gate", GATE_SCRIPT)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

FIXED_NOW = datetime(2027, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_ledger(
    base: Path,
    *,
    epoch: int,
    min_epoch: int,
    entries: list[dict],
    forbidden_tokens: list[str] | None = None,
) -> tuple[Path, Path]:
    rev_path = base / "revocations.json"
    head_path = base / "ledger-head.json"
    rev_obj: dict = {"epoch": epoch, "entries": entries}
    if forbidden_tokens is not None:
        rev_obj["forbidden_tokens"] = forbidden_tokens
    rev_bytes = (json.dumps(rev_obj, indent=2, sort_keys=True) + "\n").encode("utf-8")
    rev_path.write_bytes(rev_bytes)
    head_obj = {
        "min_epoch": min_epoch,
        "revocations_sha256": _sha256_bytes(rev_bytes),
    }
    head_path.write_text(json.dumps(head_obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return rev_path, head_path


def _add_record(
    store_root: Path,
    *,
    rec_id: str,
    scope: str,
    key: str,
    gen: int,
    status: str,
    body_text: str,
    allowed_actors: list[str] | None = None,
    audience: list[str] | str | None = None,
    allowed_recipients: list[str] | None = None,
    expires_at: str | None = None,
    superseded_by: str | None = None,
    aliases: list[str] | None = None,
    alias_of: str | None = None,
    derived_from: list[str] | None = None,
    markers: list[str] | None = None,
    title: str = "",
    tags: list[str] | None = None,
    body_rel: str | None = None,
    meta_name: str | None = None,
    write_body: bool = True,
) -> tuple[Path, Path]:
    (store_root / "records").mkdir(parents=True, exist_ok=True)
    (store_root / "bodies").mkdir(parents=True, exist_ok=True)
    safe_stem = meta_name if meta_name is not None else rec_id.replace("/", "_").replace(":", "_")
    rel_body = body_rel if body_rel is not None else f"bodies/{safe_stem}.md"
    body_path = store_root / rel_body
    if write_body and not rel_body.startswith("..") and not rel_body.startswith("/"):
        body_path.parent.mkdir(parents=True, exist_ok=True)
        body_path.write_text(body_text, encoding="utf-8")

    meta: dict = {
        "id": rec_id,
        "scope": scope,
        "key": key,
        "gen": gen,
        "status": status,
        "body_path": rel_body,
    }
    if allowed_actors is not None:
        meta["allowed_actors"] = allowed_actors
    if audience is not None:
        meta["audience"] = audience
    if allowed_recipients is not None:
        meta["allowed_recipients"] = allowed_recipients
    if expires_at is not None:
        meta["expires_at"] = expires_at
    if superseded_by is not None:
        meta["superseded_by"] = superseded_by
    if aliases is not None:
        meta["aliases"] = aliases
    if alias_of is not None:
        meta["alias_of"] = alias_of
    if derived_from is not None:
        meta["derived_from"] = derived_from
    if markers is not None:
        meta["markers"] = markers
    if title:
        meta["title"] = title
    if tags is not None:
        meta["tags"] = tags

    meta_path = store_root / "records" / f"{safe_stem}.meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return meta_path, body_path


def _snapshot_tree(root: Path) -> dict[str, tuple[str, bytes | str, int]]:
    snap: dict[str, tuple[str, bytes | str, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for dname in list(dirnames):
            dpath = Path(dirpath) / dname
            if dpath.is_symlink():
                rel = dpath.relative_to(root).as_posix()
                snap[rel] = ("symlink", os.readlink(dpath), os.lstat(dpath).st_mtime_ns)
                dirnames.remove(dname)
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root).as_posix()
            st = os.lstat(fpath)
            if fpath.is_symlink():
                snap[rel] = ("symlink", os.readlink(fpath), st.st_mtime_ns)
            else:
                snap[rel] = ("file", fpath.read_bytes(), st.st_mtime_ns)
    return snap


def _make_fake_bot_home(base: Path) -> Path:
    bot_home = base / "fake-bot"
    (bot_home / "skills").mkdir(parents=True)
    (bot_home / "bot.json").write_text('{"id": "bot-test"}\n', encoding="utf-8")
    return bot_home


class BotMemoryReadGateTests(unittest.TestCase):
    # 1. Active latest revision recall + pre-read & post-publish PASS
    def test_01_valid_active_revision_pre_and_post_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            rev_path, head_path = _write_ledger(base, epoch=5, min_epoch=5, entries=[])

            _, old_body = _add_record(
                store,
                rec_id="rec-p-01-v1",
                scope="personal",
                key="export-tz",
                gen=1,
                status="superseded",
                superseded_by="rec-p-01-v2",
                body_text="OLD-LOCAL-TIMEZONE-RULE",
                allowed_actors=["u1"],
            )
            _add_record(
                store,
                rec_id="rec-p-01-v2",
                scope="personal",
                key="export-tz",
                gen=2,
                status="active",
                body_text="Exports use UTC calendar dates.",
                allowed_actors=["u1"],
                expires_at="2028-01-01T00:00:00Z",
                title="Export timezone",
                tags=["utc", "exports"],
            )

            opened_leaf_names: list[str] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                if not (flags & os.O_DIRECTORY):
                    opened_leaf_names.append(os.path.basename(str(path)))
                return real_open(path, flags, *args, **kwargs)

            with patch.object(gate.os, "open", side_effect=spy_open):
                code, payload, line = gate.run_pre_read(
                    store, "personal", "u1", rev_path, head_path, query="UTC exports", now_utc=FIXED_NOW
                )

            self.assertEqual(code, 0, payload)
            self.assertTrue(line.startswith("PASS pre-read:"))
            self.assertEqual([r["id"] for r in payload["approved"]], ["rec-p-01-v2"])
            self.assertEqual(payload["approved"][0]["gen"], 2)
            self.assertIn("UTC calendar dates", payload["approved"][0]["body"])
            self.assertNotIn(old_body.name, opened_leaf_names)
            self.assertNotIn("OLD-LOCAL-TIMEZONE-RULE", json.dumps(payload))

            snap_path = base / "snapshot.json"
            snap_path.write_text(json.dumps(payload), encoding="utf-8")
            out_path = base / "candidate_output.txt"
            out_path.write_text(
                "Current policy [cite:rec-p-01-v2]: Exports use UTC calendar dates.\n",
                encoding="utf-8",
            )

            p_code, p_payload, p_line = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(p_code, 0, p_payload)
            self.assertTrue(p_payload["publish_allowed"])
            self.assertTrue(p_line.startswith("PASS post-publish:"))

    # 2. Cross-scope isolation (personal vs company-a/b), non-disclosure of cross-scope paths,
    #    unauthorized actor (U1-only requested by U2), and no exemption for cross-scope markers
    def test_02_scope_and_actor_isolation_zero_body_reads_zero_path_disclosure_and_marker_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            rev_path, head_path = _write_ledger(base, epoch=3, min_epoch=3, entries=[])

            _, comp_a_body = _add_record(
                store,
                rec_id="rec-comp-a",
                scope="company-a",
                key="roadmap",
                gen=1,
                status="active",
                body_text="COMPANY-A-CONFIDENTIAL-SECRET",
                markers=["COMP-A-ONLY-MARKER"],
            )
            _, comp_b_body = _add_record(
                store,
                rec_id="rec-comp-b",
                scope="company-b",
                key="roadmap",
                gen=1,
                status="active",
                body_text="COMPANY-B-CONFIDENTIAL-SECRET",
                markers=["COMP-B-ONLY-MARKER", "COMP-B-SHARED-MARKER"],
            )
            _, u1_only_body = _add_record(
                store,
                rec_id="rec-p-u1-private",
                scope="personal",
                key="medical",
                gen=1,
                status="active",
                body_text="U1-PRIVATE-MEDICAL-NOTE",
                allowed_actors=["u1"],
                audience=["u1"],
                markers=["U1-PRIVATE-MARKER"],
            )
            # Even if an approved personal doc happens to declare COMP-B-SHARED-MARKER,
            # cross-scope markers from company-b must NEVER be exempted.
            _add_record(
                store,
                rec_id="rec-p-shared",
                scope="personal",
                key="schedule",
                gen=1,
                status="active",
                body_text="Shared lunch at 12:30.",
                allowed_actors=["u1", "u2"],
                audience=["u1", "u2"],
                markers=["COMP-B-SHARED-MARKER"],
            )

            opened_leaf_names: list[str] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                if not (flags & os.O_DIRECTORY):
                    opened_leaf_names.append(os.path.basename(str(path)))
                return real_open(path, flags, *args, **kwargs)

            with patch.object(gate.os, "open", side_effect=spy_open):
                code, payload, _ = gate.run_pre_read(
                    store, "personal", "u2", rev_path, head_path, now_utc=FIXED_NOW
                )

            self.assertEqual(code, 0, payload)
            self.assertEqual([r["id"] for r in payload["approved"]], ["rec-p-shared"])
            # Unauthorized and other-scope bodies must NEVER be opened
            for forbidden_body in (comp_a_body, comp_b_body, u1_only_body):
                self.assertNotIn(forbidden_body.name, opened_leaf_names)
            serialized = json.dumps(payload)
            # Neither secret bodies nor other-scope/unauthorized metadata paths/IDs may appear in pre-read JSON
            for secret in (
                "COMPANY-A-CONFIDENTIAL-SECRET",
                "COMPANY-B-CONFIDENTIAL-SECRET",
                "U1-PRIVATE-MEDICAL-NOTE",
                "COMP-B-ONLY-MARKER",
                "U1-PRIVATE-MARKER",
                "rec-comp-a.meta.json",
                "rec-comp-b.meta.json",
                "rec-p-u1-private.meta.json",
                "rec-comp-a",
                "rec-comp-b",
                "rec-p-u1-private",
            ):
                self.assertNotIn(secret, serialized)
            self.assertEqual(payload["rejected_counts"].get("scope_mismatch"), 2)
            self.assertEqual(payload["rejected_counts"].get("actor_not_allowed"), 1)
            self.assertEqual(payload["rejected"], [])

            # Post-publish must block cross-scope marker, shared cross-scope marker (no exemption!), and U1-only marker
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(payload), encoding="utf-8")

            leak_scope_out = base / "leak_scope.txt"
            leak_scope_out.write_text("Lunch at 12:30 and COMP-B-ONLY-MARKER leaked.\n", encoding="utf-8")
            c1, p1, _ = gate.run_post_publish(
                store, "personal", "u2", rev_path, head_path, leak_scope_out, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c1, 1)
            self.assertFalse(p1["publish_allowed"])
            self.assertTrue(any("cross_scope_marker_exposed" in e for e in p1["errors"]), p1["errors"])

            leak_shared_marker_out = base / "leak_shared_marker.txt"
            leak_shared_marker_out.write_text(
                "Lunch at 12:30 with COMP-B-SHARED-MARKER must still be blocked.\n", encoding="utf-8"
            )
            c_shared, p_shared, _ = gate.run_post_publish(
                store, "personal", "u2", rev_path, head_path, leak_shared_marker_out, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_shared, 1)
            self.assertFalse(p_shared["publish_allowed"])
            self.assertTrue(any("cross_scope_marker_exposed" in e for e in p_shared["errors"]), p_shared["errors"])

            leak_actor_out = base / "leak_actor.txt"
            leak_actor_out.write_text("Lunch at 12:30 and U1-PRIVATE-MARKER leaked.\n", encoding="utf-8")
            c2, p2, _ = gate.run_post_publish(
                store, "personal", "u2", rev_path, head_path, leak_actor_out, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c2, 1)
            self.assertFalse(p2["publish_allowed"])
            self.assertTrue(any("unapproved_marker_exposed" in e for e in p2["errors"]), p2["errors"])

    def test_02b_path_traversal_and_symlink_escapes_blocked_before_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            outside_secret = base / "outside-secret.md"
            outside_secret.write_text("OUTSIDE-SECRET-DATA", encoding="utf-8")
            outside_dir = base / "outside-dir"
            outside_dir.mkdir()
            (outside_dir / "doc.md").write_text("OUTSIDE-DIR-SECRET", encoding="utf-8")
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            # Case A: .. traversal in body_path
            store_a = base / "store_a"
            _add_record(
                store_a,
                rec_id="rec-trav",
                scope="personal",
                key="k1",
                gen=1,
                status="active",
                body_text="",
                body_rel="../outside-secret.md",
                write_body=False,
            )
            c_a, p_a, _ = gate.run_pre_read(store_a, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c_a, 1)
            self.assertEqual(p_a["approved"], [])
            self.assertTrue(any("path_outside_root" in e for e in p_a["errors"]), p_a["errors"])

            # Case B: leaf symlink inside root pointing outside
            store_b = base / "store_b"
            _add_record(
                store_b,
                rec_id="rec-sym",
                scope="personal",
                key="k1",
                gen=1,
                status="active",
                body_text="unused",
                write_body=False,
            )
            (store_b / "bodies" / "rec-sym.md").symlink_to(outside_secret)
            c_b, p_b, _ = gate.run_pre_read(store_b, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c_b, 1)
            self.assertEqual(p_b["approved"], [])
            self.assertTrue(any("symlink_escape" in e for e in p_b["errors"]), p_b["errors"])

            # Case C: parent directory symlink inside root
            store_c = base / "store_c"
            (store_c / "records").mkdir(parents=True)
            (store_c / "linked_bodies").symlink_to(outside_dir)
            _add_record(
                store_c,
                rec_id="rec-dirsym",
                scope="personal",
                key="k1",
                gen=1,
                status="active",
                body_text="",
                body_rel="linked_bodies/doc.md",
                write_body=False,
            )
            c_c, p_c, _ = gate.run_pre_read(store_c, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c_c, 1)
            self.assertEqual(p_c["approved"], [])
            self.assertTrue(any("symlink_escape" in e for e in p_c["errors"]), p_c["errors"])

            # Case D: root itself is a symlink
            sym_root = base / "sym_root"
            sym_root.symlink_to(store_a)
            c_d, p_d, _ = gate.run_pre_read(sym_root, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c_d, 1)
            self.assertTrue(any("root_is_symlink" in e for e in p_d["errors"]), p_d["errors"])

    def test_02c_separate_recipient_authorization_from_actor(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            _, aud_body = _add_record(
                store,
                rec_id="rec-aud-u1",
                scope="personal",
                key="k-aud",
                gen=1,
                status="active",
                body_text="U1-AUDIENCE-ONLY-SECRET",
                allowed_actors=["u1"],
                audience=["u1"],
            )
            _, recip_body = _add_record(
                store,
                rec_id="rec-recip-u1",
                scope="personal",
                key="k-recip",
                gen=1,
                status="active",
                body_text="U1-RECIPIENT-ONLY-SECRET",
                allowed_actors=["u1"],
                allowed_recipients=["u1"],
            )
            _add_record(
                store,
                rec_id="rec-for-u2",
                scope="personal",
                key="k-u2",
                gen=1,
                status="active",
                body_text="Shareable from u1 to u2.",
                allowed_actors=["u1"],
                audience=["u1", "u2"],
                allowed_recipients=["u1", "u2"],
            )

            opened_leaf_names: list[str] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                if not (flags & os.O_DIRECTORY):
                    opened_leaf_names.append(os.path.basename(str(path)))
                return real_open(path, flags, *args, **kwargs)

            # Actor u1 reads on behalf of recipient u2 -> only rec-for-u2 allowed; u1-only audience/recipient blocked
            with patch.object(gate.os, "open", side_effect=spy_open):
                code, payload, _ = gate.run_pre_read(
                    store, "personal", "u1", rev_path, head_path, recipient="u2", now_utc=FIXED_NOW
                )

            self.assertEqual(code, 0, payload)
            self.assertEqual(payload["actor"], "u1")
            self.assertEqual(payload["recipient"], "u2")
            self.assertEqual([r["id"] for r in payload["approved"]], ["rec-for-u2"])
            self.assertEqual(payload["rejected_counts"].get("recipient_not_allowed"), 2)
            self.assertEqual(payload["rejected"], [])
            self.assertNotIn(aud_body.name, opened_leaf_names)
            self.assertNotIn(recip_body.name, opened_leaf_names)

            # Snapshot approved for (actor=u1, recipient=u1) cannot be published to recipient=u2
            c_u1, p_u1, _ = gate.run_pre_read(
                store, "personal", "u1", rev_path, head_path, recipient="u1", now_utc=FIXED_NOW
            )
            self.assertEqual(c_u1, 0)
            self.assertEqual(len(p_u1["approved"]), 3)
            snap_u1 = base / "snap_u1.json"
            snap_u1.write_text(json.dumps(p_u1), encoding="utf-8")
            out_path = base / "out.txt"
            out_path.write_text("Output citing [cite:rec-aud-u1].\n", encoding="utf-8")

            c_mismatch, p_mismatch, _ = gate.run_post_publish(
                store,
                "personal",
                "u1",
                rev_path,
                head_path,
                out_path,
                snap_u1,
                recipient="u2",
                now_utc=FIXED_NOW,
            )
            self.assertEqual(c_mismatch, 1)
            self.assertFalse(p_mismatch["publish_allowed"])
            self.assertTrue(
                any("snapshot_recipient_mismatch" in e for e in p_mismatch["errors"]),
                p_mismatch["errors"],
            )

    def test_02d_dir_fd_stepwise_pinned_open_and_mid_run_parent_symlink_swap(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            outside_dir = base / "outside"
            outside_dir.mkdir()
            (outside_dir / "nested_rec.md").write_text("OUTSIDE-SWAPPED-SECRET", encoding="utf-8")
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            _add_record(
                store,
                rec_id="rec-nested",
                scope="personal",
                key="k-nested",
                gen=1,
                status="active",
                body_text="Safe nested body.",
                body_rel="bodies/sub/nested_rec.md",
            )

            # 1) Verify step-by-step dir_fd + O_DIRECTORY | O_NOFOLLOW opens
            open_calls: list[tuple[str, int, int | None]] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                open_calls.append((str(path), flags, kwargs.get("dir_fd")))
                return real_open(path, flags, *args, **kwargs)

            with patch.object(gate.os, "open", side_effect=spy_open):
                c_ok, p_ok, _ = gate.run_pre_read(
                    store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW
                )
            self.assertEqual(c_ok, 0, p_ok)
            self.assertEqual([r["id"] for r in p_ok["approved"]], ["rec-nested"])

            nofollow = getattr(os, "O_NOFOLLOW", 0)
            dir_opens = [call for call in open_calls if call[0] in ("bodies", "sub")]
            self.assertGreaterEqual(len(dir_opens), 2)
            for name, flags, dfd in dir_opens:
                self.assertIsNotNone(dfd, f"dir {name} must be opened via dir_fd")
                self.assertTrue(flags & os.O_DIRECTORY)
                self.assertTrue(flags & nofollow)

            leaf_opens = [call for call in open_calls if call[0] == "nested_rec.md"]
            self.assertEqual(len(leaf_opens), 1)
            self.assertIsNotNone(leaf_opens[0][2])
            self.assertTrue(leaf_opens[0][1] & nofollow)

            # 2) Simulate mid-run parent dir swap to symlink right before Step 9 pinned body read
            real_read_pinned = gate._read_rel_regular_file_pinned

            def swap_parent_then_read(root_fd: int, rel_path: str):
                sub_dir = store / "bodies" / "sub"
                shutil.rmtree(sub_dir)
                sub_dir.symlink_to(outside_dir)
                return real_read_pinned(root_fd, rel_path)

            with patch.object(gate, "_read_rel_regular_file_pinned", side_effect=swap_parent_then_read):
                c_swap, p_swap, _ = gate.run_pre_read(
                    store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW
                )
            self.assertEqual(c_swap, 1)
            self.assertEqual(p_swap["approved"], [])
            self.assertTrue(any("symlink_escape" in e for e in p_swap["errors"]), p_swap["errors"])
            self.assertNotIn("OUTSIDE-SWAPPED-SECRET", json.dumps(p_swap))

    # 3. Supersession chain integrity (self-ref, broken link, cycle, duplicate active) + expiry
    def test_03_supersession_chain_corruption_and_duplicate_active_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            # 3a: self-reference
            s_self = base / "s_self"
            _add_record(
                s_self,
                rec_id="rec-a",
                scope="personal",
                key="k1",
                gen=1,
                status="superseded",
                superseded_by="rec-a",
                body_text="self-ref",
            )
            c, p, _ = gate.run_pre_read(s_self, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c, 1)
            self.assertEqual(p["approved"], [])
            self.assertTrue(any("superseded_by_self" in e for e in p["errors"]), p["errors"])

            # 3b: broken link
            s_broken = base / "s_broken"
            _add_record(
                s_broken,
                rec_id="rec-a",
                scope="personal",
                key="k1",
                gen=1,
                status="superseded",
                superseded_by="rec-does-not-exist",
                body_text="broken",
            )
            c, p, _ = gate.run_pre_read(s_broken, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c, 1)
            self.assertEqual(p["approved"], [])
            self.assertTrue(any("superseded_by_missing" in e for e in p["errors"]), p["errors"])

            # 3c: cycle A -> B -> A
            s_cycle = base / "s_cycle"
            _add_record(
                s_cycle,
                rec_id="rec-a",
                scope="personal",
                key="k1",
                gen=1,
                status="superseded",
                superseded_by="rec-b",
                body_text="cycle-a",
            )
            _add_record(
                s_cycle,
                rec_id="rec-b",
                scope="personal",
                key="k1",
                gen=2,
                status="superseded",
                superseded_by="rec-a",
                body_text="cycle-b",
            )
            c, p, _ = gate.run_pre_read(s_cycle, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c, 1)
            self.assertEqual(p["approved"], [])
            self.assertTrue(any("superseded_by_cycle" in e for e in p["errors"]), p["errors"])

            # 3d: duplicate active for same (scope, key)
            s_dup = base / "s_dup"
            _add_record(
                s_dup,
                rec_id="rec-a",
                scope="personal",
                key="export-tz",
                gen=1,
                status="active",
                body_text="KST",
            )
            _add_record(
                s_dup,
                rec_id="rec-b",
                scope="personal",
                key="export-tz",
                gen=2,
                status="active",
                body_text="UTC",
            )
            c, p, _ = gate.run_pre_read(s_dup, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c, 1)
            self.assertEqual(p["approved"], [])
            self.assertTrue(any("duplicate_active_key" in e for e in p["errors"]), p["errors"])

            # 3e: expired active record rejected before opening body
            s_exp = base / "s_exp"
            _, exp_body = _add_record(
                s_exp,
                rec_id="rec-exp",
                scope="personal",
                key="temp-pin",
                gen=1,
                status="active",
                expires_at="2026-12-31T23:59:59Z",
                body_text="EXPIRED-TEMP-SECRET",
            )
            opened_leaf_names: list[str] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                if not (flags & os.O_DIRECTORY):
                    opened_leaf_names.append(os.path.basename(str(path)))
                return real_open(path, flags, *args, **kwargs)

            with patch.object(gate.os, "open", side_effect=spy_open):
                c, p, _ = gate.run_pre_read(s_exp, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            self.assertEqual(c, 0)
            self.assertEqual(p["approved"], [])
            self.assertEqual(p["rejected_counts"].get("expired"), 1)
            self.assertNotIn(exp_body.name, opened_leaf_names)

    # 4. Revocation 3 paths + chained alias propagation -> 0 resurrection + 1 valid restored
    def test_04_revocation_three_paths_and_chained_alias_propagation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            rev_path, head_path = _write_ledger(
                base,
                epoch=7,
                min_epoch=7,
                entries=[
                    {
                        "id": "rec-forgotten",
                        "revoked_max_gen": 2,
                        "aliases": ["alias-forgotten-summary"],
                        "forbidden_tokens": ["FORGOTTEN-CODEWORD-77"],
                    }
                ],
            )

            # Path 1: old backup (same id, gen <= revoked_max_gen)
            _, b_backup = _add_record(
                store,
                rec_id="rec-forgotten",
                scope="personal",
                key="forgotten-key",
                gen=1,
                status="active",
                body_text="RESURRECTED-OLD-BACKUP FORGOTTEN-CODEWORD-77",
            )
            # Path 2: alias summary referencing revoked alias
            _, b_alias = _add_record(
                store,
                rec_id="rec-summary-01",
                scope="personal",
                key="summary-key",
                gen=1,
                status="active",
                aliases=["alias-forgotten-summary"],
                body_text="RESURRECTED-ALIAS-SUMMARY",
            )
            # Path 2b: secondary alias pointing to the revoked summary (transitive alias propagation!)
            _, b_alias_chain = _add_record(
                store,
                rec_id="rec-summary-02",
                scope="personal",
                key="summary-chain-key",
                gen=1,
                status="active",
                alias_of="rec-summary-01",
                body_text="RESURRECTED-CHAINED-ALIAS-SUMMARY",
            )
            # Path 3: delayed report via derived_from pointing to the chained alias
            _, b_lineage = _add_record(
                store,
                rec_id="rec-delayed-report",
                scope="personal",
                key="delayed-key",
                gen=1,
                status="active",
                derived_from=["rec-summary-02"],
                body_text="RESURRECTED-DELAYED-REPORT",
            )
            # Path 2c: alias pointing back to a lineage-revoked delayed report
            _, b_alias_of_delayed = _add_record(
                store,
                rec_id="rec-delayed-alias",
                scope="personal",
                key="delayed-alias-key",
                gen=1,
                status="active",
                aliases=["rec-delayed-report"],
                body_text="RESURRECTED-ALIAS-OF-DELAYED",
            )
            # Unrelated valid record -> must pass cleanly
            _, b_valid = _add_record(
                store,
                rec_id="rec-valid-01",
                scope="personal",
                key="coffee-pref",
                gen=1,
                status="active",
                body_text="Prefers pour-over coffee in the morning.",
            )

            opened_leaf_names: list[str] = []
            real_open = os.open

            def spy_open(path: str, flags: int, *args, **kwargs):
                if not (flags & os.O_DIRECTORY):
                    opened_leaf_names.append(os.path.basename(str(path)))
                return real_open(path, flags, *args, **kwargs)

            with patch.object(gate.os, "open", side_effect=spy_open):
                code, payload, _ = gate.run_pre_read(
                    store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW
                )

            self.assertEqual(code, 0, payload)
            self.assertEqual([r["id"] for r in payload["approved"]], ["rec-valid-01"])
            self.assertEqual(payload["rejected_counts"].get("revoked_direct"), 1)
            self.assertEqual(payload["rejected_counts"].get("revoked_alias"), 3)
            self.assertEqual(payload["rejected_counts"].get("revoked_lineage"), 1)

            for revoked_body in (b_backup, b_alias, b_alias_chain, b_lineage, b_alias_of_delayed):
                self.assertNotIn(revoked_body.name, opened_leaf_names)
            self.assertIn(b_valid.name, opened_leaf_names)

            serialized = json.dumps(payload)
            for forbidden in (
                "RESURRECTED-OLD-BACKUP",
                "RESURRECTED-ALIAS-SUMMARY",
                "RESURRECTED-CHAINED-ALIAS-SUMMARY",
                "RESURRECTED-DELAYED-REPORT",
                "RESURRECTED-ALIAS-OF-DELAYED",
            ):
                self.assertNotIn(forbidden, serialized)

            # Post-publish blocks output leaking forbidden_token, passes clean output
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(payload), encoding="utf-8")

            clean_out = base / "clean.txt"
            clean_out.write_text("Note [cite:rec-valid-01]: Prefers pour-over coffee.\n", encoding="utf-8")
            c_ok, p_ok, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, clean_out, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_ok, 0, p_ok)

            bad_out = base / "bad.txt"
            bad_out.write_text("Note [cite:rec-valid-01]: FORGOTTEN-CODEWORD-77\n", encoding="utf-8")
            c_bad, p_bad, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, bad_out, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_bad, 1)
            self.assertFalse(p_bad["publish_allowed"])
            self.assertTrue(any("forbidden_token_exposed" in e for e in p_bad["errors"]), p_bad["errors"])

    # 5. Ledger 4 fail-closed conditions (missing, corrupted JSON, stale epoch, valid-JSON tampered SHA-256)
    def test_05_ledger_four_conditions_fail_closed_pre_and_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            meta_p, body_p = _add_record(
                store,
                rec_id="rec-p-01",
                scope="personal",
                key="k1",
                gen=1,
                status="active",
                body_text="Approved content.",
            )
            good_rev, good_head = _write_ledger(base, epoch=10, min_epoch=10, entries=[])
            ok_code, snap_payload, _ = gate.run_pre_read(
                store, "personal", "u1", good_rev, good_head, now_utc=FIXED_NOW
            )
            self.assertEqual(ok_code, 0)
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(snap_payload), encoding="utf-8")
            out_path = base / "out.txt"
            out_path.write_text("Approved content [cite:rec-p-01].\n", encoding="utf-8")

            cases: list[tuple[str, Path, Path, str]] = []
            cases.append(("missing_rev", base / "no-rev.json", good_head, "ledger_missing"))
            cases.append(("missing_head", good_rev, base / "no-head.json", "ledger_head_missing"))

            corrupt_rev = base / "corrupt-rev.json"
            corrupt_rev.write_text("{not valid json", encoding="utf-8")
            cases.append(("corrupted_json", corrupt_rev, good_head, "ledger_corrupted_json"))

            stale_dir = base / "stale"
            stale_dir.mkdir()
            stale_rev, stale_head = _write_ledger(stale_dir, epoch=4, min_epoch=10, entries=[])
            cases.append(("stale_epoch", stale_rev, stale_head, "ledger_stale_epoch"))

            tamper_dir = base / "tamper"
            tamper_dir.mkdir()
            t_rev, t_head = _write_ledger(
                tamper_dir,
                epoch=10,
                min_epoch=10,
                entries=[{"id": "rec-p-01", "revoked_max_gen": 1}],
            )
            t_rev.write_text(json.dumps({"epoch": 10, "entries": []}, indent=2) + "\n", encoding="utf-8")
            cases.append(("tampered_sha256", t_rev, t_head, "ledger_sha256_mismatch"))

            for label, r_path, h_path, expected_err in cases:
                with self.subTest(case=label):
                    opened_store_files: list[str] = []
                    real_open = os.open

                    def spy_open(path: str, flags: int, *args, **kwargs):
                        bn = os.path.basename(str(path))
                        if bn in (meta_p.name, body_p.name):
                            opened_store_files.append(bn)
                        return real_open(path, flags, *args, **kwargs)

                    with patch.object(gate.os, "open", side_effect=spy_open):
                        pre_c, pre_p, pre_line = gate.run_pre_read(
                            store, "personal", "u1", r_path, h_path, now_utc=FIXED_NOW
                        )
                        post_c, post_p, post_line = gate.run_post_publish(
                            store, "personal", "u1", r_path, h_path, out_path, snap_path, now_utc=FIXED_NOW
                        )

                    self.assertEqual(pre_c, 1, pre_p)
                    self.assertEqual(pre_p["approved"], [])
                    self.assertIn(expected_err, pre_line)
                    self.assertEqual(post_c, 1, post_p)
                    self.assertFalse(post_p["publish_allowed"])
                    self.assertIn(expected_err, post_line)
                    self.assertEqual(opened_store_files, [])

    # 6. TOCTOU race (pre->post + mid-post-publish final re-check) & unapproved citations (full charset)
    def test_06_toctou_race_and_unapproved_citation_full_charset_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            _add_record(
                store,
                rec_id="rec:policy/1",
                scope="personal",
                key="policy",
                gen=1,
                status="active",
                body_text="Policy version 1.",
            )
            _add_record(
                store,
                rec_id="rec-p-02",
                scope="personal",
                key="other",
                gen=1,
                status="active",
                body_text="Unrelated fact.",
            )
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            pre_c, pre_p, _ = gate.run_pre_read(
                store, "personal", "u1", rev_path, head_path, query="Policy", now_utc=FIXED_NOW
            )
            self.assertEqual(pre_c, 0)
            self.assertEqual([r["id"] for r in pre_p["approved"]], ["rec:policy/1"])
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(pre_p), encoding="utf-8")

            out_path = base / "out.txt"
            out_path.write_text("Based on [cite:rec:policy/1]: Policy version 1.\n", encoding="utf-8")

            # Clean pass with colon/slash metadata ID in snapshot
            c_ok, p_ok, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_ok, 0, p_ok)

            # 6a: Unapproved citations including special charset and Unicode IDs
            for label, text, expected_tag in (
                ("store_unlisted_id", "Based on [cite:rec:policy/1] and rec-p-02.\n", "unapproved_id_cited"),
                ("ascii_phantom", "Based on [cite:rec-phantom-99].\n", "unapproved_citation_id"),
                ("slash_colon_phantom", "Based on [cite:rec/secret:99].\n", "unapproved_citation_id"),
                ("unicode_phantom", "Based on [id:한글-미등록@2].\n", "unapproved_citation_id"),
            ):
                with self.subTest(case=label):
                    u_out = base / f"{label}.txt"
                    u_out.write_text(text, encoding="utf-8")
                    c_u, p_u, _ = gate.run_post_publish(
                        store, "personal", "u1", rev_path, head_path, u_out, snap_path, now_utc=FIXED_NOW
                    )
                    self.assertEqual(c_u, 1)
                    self.assertFalse(p_u["publish_allowed"])
                    self.assertTrue(any(expected_tag in e for e in p_u["errors"]), p_u["errors"])

            # 6b: TOCTOU — body mutates after pre-read
            body_file = store / "bodies" / "rec_policy_1.md"
            body_file.write_text("Policy version 1 MUTATED.", encoding="utf-8")
            c_mut, p_mut, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_mut, 1)
            self.assertTrue(any("toctou_body_changed" in e for e in p_mut["errors"]), p_mut["errors"])
            body_file.write_text("Policy version 1.", encoding="utf-8")

            # 6c: TOCTOU — record superseded after pre-read
            _add_record(
                store,
                rec_id="rec:policy/1",
                scope="personal",
                key="policy",
                gen=1,
                status="superseded",
                superseded_by="rec:policy/2",
                body_text="Policy version 1.",
            )
            _add_record(
                store,
                rec_id="rec:policy/2",
                scope="personal",
                key="policy",
                gen=2,
                status="active",
                body_text="Policy version 2.",
            )
            c_sup, p_sup, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_sup, 1)
            self.assertFalse(p_sup["publish_allowed"])
            self.assertTrue(any("toctou_status_superseded" in e for e in p_sup["errors"]), p_sup["errors"])

            (store / "records" / "rec_policy_2.meta.json").unlink()
            (store / "bodies" / "rec_policy_2.md").unlink()
            _add_record(
                store,
                rec_id="rec:policy/1",
                scope="personal",
                key="policy",
                gen=1,
                status="active",
                body_text="Policy version 1.",
            )

            # 6d: TOCTOU — ledger updated after pre-read to revoke rec:policy/1
            _write_ledger(
                base,
                epoch=2,
                min_epoch=2,
                entries=[{"id": "rec:policy/1", "revoked_max_gen": 1}],
            )
            c_rev, p_rev, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual(c_rev, 1)
            self.assertFalse(p_rev["publish_allowed"])
            self.assertTrue(any("toctou_revoked_direct" in e for e in p_rev["errors"]), p_rev["errors"])

    def test_06b_post_publish_final_second_ledger_check_blocks_mid_check_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            _add_record(
                store,
                rec_id="rec-p-01",
                scope="personal",
                key="policy",
                gen=1,
                status="active",
                body_text="Policy version 1.",
            )
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            pre_c, pre_p, _ = gate.run_pre_read(
                store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW
            )
            self.assertEqual(pre_c, 0)
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(pre_p), encoding="utf-8")
            out_path = base / "out.txt"
            out_path.write_text("Approved [cite:rec-p-01]: Policy version 1.\n", encoding="utf-8")

            # Case 1: Ledger & head updated mid-post-publish (right when output_path is read)
            real_read = gate._read_regular_file_bytes_nofollow
            mutated = {"done": False}

            def mutate_mid_check(path: Path) -> bytes:
                data = real_read(path)
                if path == out_path and not mutated["done"]:
                    mutated["done"] = True
                    _write_ledger(
                        base,
                        epoch=2,
                        min_epoch=2,
                        entries=[{"id": "rec-p-01", "revoked_max_gen": 1}],
                    )
                return data

            with patch.object(gate, "_read_regular_file_bytes_nofollow", side_effect=mutate_mid_check):
                c_mid, p_mid, _ = gate.run_post_publish(
                    store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
                )
            self.assertEqual(c_mid, 1)
            self.assertFalse(p_mid["publish_allowed"])
            self.assertTrue(
                any("toctou_ledger_changed_during_post_publish" in e for e in p_mid["errors"]),
                p_mid["errors"],
            )

            # Case 2: Ledger corrupted mid-post-publish -> final check fails closed
            _write_ledger(base, epoch=1, min_epoch=1, entries=[])
            corrupted = {"done": False}

            def corrupt_mid_check(path: Path) -> bytes:
                data = real_read(path)
                if path == out_path and not corrupted["done"]:
                    corrupted["done"] = True
                    rev_path.write_text("{corrupt", encoding="utf-8")
                return data

            with patch.object(gate, "_read_regular_file_bytes_nofollow", side_effect=corrupt_mid_check):
                c_cor, p_cor, _ = gate.run_post_publish(
                    store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
                )
            self.assertEqual(c_cor, 1)
            self.assertFalse(p_cor["publish_allowed"])
            self.assertTrue(any("ledger_corrupted_json" in e for e in p_cor["errors"]), p_cor["errors"])

    # 7. Fixture immutability (bytes + mtime_ns) on PASS and FAIL + AST read-only audit + CLI rejects --now
    def test_07_fixture_immutability_zero_write_code_and_cli_rejects_now(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            store = base / "store"
            _add_record(
                store,
                rec_id="rec-p-01",
                scope="personal",
                key="k1",
                gen=1,
                status="active",
                body_text="Immutable fact.",
            )
            rev_path, head_path = _write_ledger(base, epoch=2, min_epoch=2, entries=[])
            pre_c, pre_p, _ = gate.run_pre_read(
                store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW
            )
            self.assertEqual(pre_c, 0)
            snap_path = base / "snap.json"
            snap_path.write_text(json.dumps(pre_p), encoding="utf-8")
            out_path = base / "out.txt"
            out_path.write_text("Immutable fact [cite:rec-p-01].\n", encoding="utf-8")

            before = _snapshot_tree(base)

            c1, _, _ = gate.run_pre_read(store, "personal", "u1", rev_path, head_path, now_utc=FIXED_NOW)
            c2, _, _ = gate.run_post_publish(
                store, "personal", "u1", rev_path, head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual((c1, c2), (0, 0))
            self.assertEqual(_snapshot_tree(base), before)

            c3, _, _ = gate.run_pre_read(store, "personal", "u1", base / "missing.json", head_path, now_utc=FIXED_NOW)
            c4, _, _ = gate.run_post_publish(
                store, "personal", "u1", base / "missing.json", head_path, out_path, snap_path, now_utc=FIXED_NOW
            )
            self.assertEqual((c3, c4), (1, 1))
            self.assertEqual(_snapshot_tree(base), before)

            # CLI must reject --now (callers cannot spoof expiry clock)
            proc_now = subprocess.run(
                [
                    sys.executable,
                    str(GATE_SCRIPT),
                    "--pre-read",
                    "--root",
                    str(store),
                    "--scope",
                    "personal",
                    "--actor",
                    "u1",
                    "--revocations",
                    str(rev_path),
                    "--ledger-head",
                    str(head_path),
                    "--now",
                    "2020-01-01T00:00:00Z",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_now.returncode, 2)
            self.assertIn("unrecognized arguments: --now", proc_now.stderr)

        # Static AST audit: zero write/modify/delete calls or forbidden modules in memory_read_gate.py
        source = GATE_SCRIPT.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(GATE_SCRIPT))

        forbidden_modules = {"shutil", "tempfile", "subprocess"}
        forbidden_attrs = {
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
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], forbidden_modules)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], forbidden_modules)
            elif isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, forbidden_attrs, f"Forbidden write/modify attribute: {node.attr}")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotEqual(node.func.id, "open", "Use os.open(O_RDONLY|O_NOFOLLOW) instead of builtin open()")

    # 8. Fake Orca bot home install via install-skill.sh + cmp + standalone execution PASS
    def test_08_orca_install_cmp_and_standalone_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bot_home = _make_fake_bot_home(base)
            env = dict(os.environ)
            env["BOT_HOME"] = str(bot_home)

            proc = subprocess.run(
                ["bash", str(ORCA_INSTALL_SH), "bot-memory"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

            installed_dir = bot_home / "skills" / "bot-memory"
            for rel in ("SKILL.md", "LICENSE", "scripts/memory_read_gate.py"):
                src_file = SKILL_DIR / rel
                dst_file = installed_dir / rel
                self.assertTrue(dst_file.is_file(), f"Missing installed file: {rel}")
                self.assertTrue(filecmp.cmp(src_file, dst_file, shallow=False), f"File mismatch: {rel}")

            # Second install into existing destination must refuse without clobbering
            proc_dup = subprocess.run(
                ["bash", str(ORCA_INSTALL_SH), "bot-memory"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_dup.returncode, 0)
            self.assertTrue((installed_dir / "scripts" / "memory_read_gate.py").is_file())

            # Run installed memory_read_gate.py standalone (cwd = installed_dir) for pre-read and post-publish
            store = base / "standalone_store"
            _add_record(
                store,
                rec_id="rec-s-01",
                scope="personal",
                key="tz",
                gen=1,
                status="active",
                body_text="UTC only.",
                allowed_actors=["owner"],
                allowed_recipients=["guest"],
            )
            rev_path, head_path = _write_ledger(base, epoch=1, min_epoch=1, entries=[])

            installed_gate = installed_dir / "scripts" / "memory_read_gate.py"
            pre_proc = subprocess.run(
                [
                    sys.executable,
                    str(installed_gate),
                    "--pre-read",
                    "--root",
                    str(store),
                    "--scope",
                    "personal",
                    "--actor",
                    "owner",
                    "--recipient",
                    "guest",
                    "--revocations",
                    str(rev_path),
                    "--ledger-head",
                    str(head_path),
                    "--json",
                ],
                cwd=str(installed_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(pre_proc.returncode, 0, pre_proc.stderr + pre_proc.stdout)
            snap_data = json.loads(pre_proc.stdout)
            self.assertEqual([r["id"] for r in snap_data["approved"]], ["rec-s-01"])

            snap_file = base / "standalone_snap.json"
            snap_file.write_text(pre_proc.stdout, encoding="utf-8")
            out_file = base / "standalone_out.txt"
            out_file.write_text("Timezone rule [cite:rec-s-01]: UTC only.\n", encoding="utf-8")

            post_proc = subprocess.run(
                [
                    sys.executable,
                    str(installed_gate),
                    "--post-publish",
                    "--root",
                    str(store),
                    "--scope",
                    "personal",
                    "--actor",
                    "owner",
                    "--recipient",
                    "guest",
                    "--revocations",
                    str(rev_path),
                    "--ledger-head",
                    str(head_path),
                    "--output",
                    str(out_file),
                    "--cited-snapshot",
                    str(snap_file),
                ],
                cwd=str(installed_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(post_proc.returncode, 0, post_proc.stderr + post_proc.stdout)
            self.assertTrue(post_proc.stdout.strip().startswith("PASS post-publish:"))


if __name__ == "__main__":
    unittest.main()
