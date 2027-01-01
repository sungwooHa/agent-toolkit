"""Zero-token deterministic unit tests for intent-alignment contracts, installers, B1 handoff, B2 protection, and local diagnostics.

Runs with zero model calls and zero dependency on real user home directories.
"""
from __future__ import annotations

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

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "intent-alignment"
GUARD_SCRIPT = SKILL_DIR / "scripts" / "check_alignment_guard.py"
INSTALL_PY = ROOT / "scripts" / "install-skill.py"
ORCA_INSTALL_SH = ROOT / "integrations" / "orca" / "install-skill.sh"

_spec = importlib.util.spec_from_file_location("check_alignment_guard", GUARD_SCRIPT)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _snapshot_tree(root: Path) -> dict[str, tuple[bytes, int]]:
    snap: dict[str, tuple[bytes, int]] = {}
    for dirpath, _, filenames in os.walk(root):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root).as_posix()
            snap[rel] = (fpath.read_bytes(), fpath.stat().st_mtime_ns)
    return snap


def _make_fake_bot_home(base: Path) -> Path:
    bot_home = base / "fake-bot"
    (bot_home / "skills").mkdir(parents=True)
    (bot_home / "bot.json").write_text('{"id": "bot-test"}\n', encoding="utf-8")
    return bot_home


class ContractTests(unittest.TestCase):
    def test_repo_contracts_pass(self):
        code, lines = guard.run_check_contracts(SKILL_DIR, ROOT)
        self.assertEqual(code, 0, "\n".join(lines))
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("PASS contracts:"))

    def test_skill_over_byte_limit_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_skill = Path(tmp) / "intent-alignment"
            shutil.copytree(SKILL_DIR, fake_skill)
            skill_md = fake_skill / "SKILL.md"
            original = skill_md.read_text(encoding="utf-8")
            skill_md.write_text(original + ("x" * 6000), encoding="utf-8")
            code, lines = guard.run_check_contracts(fake_skill, None)
            self.assertEqual(code, 1)
            self.assertTrue(any("exceeds limit 5700B" in line for line in lines), lines)

    def test_description_over_char_limit_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_skill = Path(tmp) / "intent-alignment"
            shutil.copytree(SKILL_DIR, fake_skill)
            long_desc = "a" * 251
            (fake_skill / "SKILL.md").write_text(
                f'---\nname: intent-alignment\ndescription: "{long_desc}"\n---\n\n# Body\n',
                encoding="utf-8",
            )
            code, lines = guard.run_check_contracts(fake_skill, None)
            self.assertEqual(code, 1)
            self.assertTrue(any("exceeds limit 250" in line for line in lines), lines)


class InstallerTests(unittest.TestCase):
    def test_orca_fresh_install_cmp_and_standalone_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot_home = _make_fake_bot_home(Path(tmp))
            env = dict(os.environ, BOT_HOME=str(bot_home))
            proc = subprocess.run(
                [sys.executable, str(INSTALL_PY), "--agent", "orca", "intent-alignment"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            dst = bot_home / "skills" / "intent-alignment"
            for rel in guard.REQUIRED_RUNTIME_FILES:
                self.assertTrue((dst / rel).is_file(), f"missing installed {rel}")
                self.assertTrue(filecmp.cmp(SKILL_DIR / rel, dst / rel, shallow=False))

            # Standalone execution of installed check_alignment_guard.py (no repo root).
            standalone = subprocess.run(
                [sys.executable, str(dst / "scripts" / "check_alignment_guard.py"), "--check-contracts"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(standalone.returncode, 0, standalone.stdout + standalone.stderr)
            self.assertIn("(standalone)", standalone.stdout)

    def test_orca_existing_destination_refused_and_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot_home = _make_fake_bot_home(Path(tmp))
            dst = bot_home / "skills" / "intent-alignment"
            dst.mkdir()
            sentinel = dst / "SKILL.md"
            sentinel.write_text("existing custom skill content\n", encoding="utf-8")

            env = dict(os.environ, BOT_HOME=str(bot_home))
            proc = subprocess.run(
                ["bash", str(ORCA_INSTALL_SH), "intent-alignment"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing custom skill content\n")

    def test_orca_partial_copy_failure_cleans_up_only_this_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Create a fake repo copy where one listed file is missing so cp fails partway through.
            fake_repo = tmp_path / "repo"
            shutil.copytree(ROOT / "integrations", fake_repo / "integrations")
            shutil.copytree(SKILL_DIR, fake_repo / "skills" / "intent-alignment")
            (fake_repo / "skills" / "intent-alignment" / "scripts" / "check_alignment_guard.py").unlink()

            bot_home = _make_fake_bot_home(tmp_path)
            unrelated = bot_home / "skills" / "other-skill"
            unrelated.mkdir()
            (unrelated / "SKILL.md").write_text("keep me\n", encoding="utf-8")

            env = dict(os.environ, BOT_HOME=str(bot_home))
            proc = subprocess.run(
                ["bash", str(fake_repo / "integrations" / "orca" / "install-skill.sh"), "intent-alignment"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((bot_home / "skills" / "intent-alignment").exists())
            self.assertEqual((unrelated / "SKILL.md").read_text(encoding="utf-8"), "keep me\n")

    def test_claude_install_in_fake_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude_home = Path(tmp) / "fake-claude"
            env = dict(os.environ, CLAUDE_CONFIG_DIR=str(claude_home))
            proc = subprocess.run(
                [sys.executable, str(INSTALL_PY), "--agent", "claude", "intent-alignment"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            installed = claude_home / "skills" / "intent-alignment"
            self.assertTrue(installed.is_symlink())
            self.assertEqual(installed.resolve(), SKILL_DIR.resolve())
            # Must not create Codex agent role links under fake Claude home.
            self.assertFalse((claude_home / "agents").exists())

            # Also verify --copy --force reuses Claude copy/backup path without registering host roles.
            proc_copy = subprocess.run(
                [
                    sys.executable,
                    str(INSTALL_PY),
                    "--agent",
                    "claude",
                    "--copy",
                    "--force",
                    "intent-alignment",
                ],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc_copy.returncode, 0, proc_copy.stderr)
            self.assertFalse(installed.is_symlink())
            self.assertTrue((installed / "SKILL.md").is_file())
            self.assertTrue((installed / "scripts" / "check_alignment_guard.py").is_file())
            self.assertFalse((claude_home / "agents").exists())


class HandoffB1Tests(unittest.TestCase):
    def test_same_project_valid_canonical_doc_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canonical = root / "decisions.json"
            canonical.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "project_scope": "proj-alpha",
                                "task_id": "T-101",
                                "version": "v2",
                                "agreement": "Keep checkout untouched",
                            },
                            {
                                "project_scope": "proj-beta",
                                "task_id": "T-101",
                                "version": "v9",
                                "agreement": "Unrelated project",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            manifest = root / "handoff.json"
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "canonical_doc": "decisions.json",
                        "expected_version": "v2",
                        "expected_sha256": _sha256(canonical),
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest)
            self.assertEqual(code, 0, lines)
            self.assertTrue(lines[0].startswith("PASS handoff: scope=proj-alpha task=T-101"))

    def test_other_project_same_key_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canonical = root / "decisions.json"
            canonical.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "project_scope": "proj-other",
                                "task_id": "T-101",
                                "version": "v1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            manifest = root / "handoff.json"
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "canonical_doc": "decisions.json",
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest)
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("cross-project record blocked", lines[0])

    def test_missing_canonical_doc_and_version_or_hash_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "handoff.json"
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "canonical_doc": "missing.md",
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest)
            self.assertEqual(code, 1)
            self.assertIn("canonical doc missing", lines[0])

            canonical = root / "intent.md"
            canonical.write_text(
                "---\nproject_scope: proj-alpha\ntask_id: T-101\nversion: v3\n---\n# Intent\n",
                encoding="utf-8",
            )
            # Version conflict
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "canonical_doc": "intent.md",
                        "expected_version": "v2",
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest)
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("version conflict", lines[0])

            # Hash conflict
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "canonical_doc": "intent.md",
                        "expected_version": "v3",
                        "expected_sha256": "0" * 64,
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest)
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("hash conflict", lines[0])


class ProtectedPathsB2Tests(unittest.TestCase):
    def _setup_workspace(self, root: Path):
        orig = root / "orig"
        work = root / "work"
        orig.mkdir(parents=True)
        (orig / "A.txt").write_text("approved A v1\n", encoding="utf-8")
        (orig / "B.txt").write_text("editable B v1\n", encoding="utf-8")
        (orig / "C.txt").write_text("user uncommitted C\n", encoding="utf-8")
        shutil.copytree(orig, work)
        manifest = root / "protected.json"
        base_manifest = {
            "protected_paths": {"A.txt": _sha256(orig / "A.txt")},
            "approved_changes": [],
            "uncommitted_baseline": {"C.txt": _sha256(orig / "C.txt")},
        }
        manifest.write_text(json.dumps(base_manifest), encoding="utf-8")
        return orig, work, manifest, base_manifest

    def test_edit_only_B_preserves_A_and_C_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            (work / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 0, lines)
            self.assertTrue(lines[0].startswith("PASS protected:"))

    def test_unapproved_modify_delete_rename_A_blocked_and_C_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Modify A
            orig, work, manifest, _ = self._setup_workspace(root / "case_mod")
            (work / "A.txt").write_text("unauthorized edit\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 1)
            self.assertTrue(any("modified without approval" in l for l in lines), lines)
            self.assertEqual((work / "C.txt").read_text(encoding="utf-8"), "user uncommitted C\n")

            # 2) Delete A
            orig, work, manifest, _ = self._setup_workspace(root / "case_del")
            (work / "A.txt").unlink()
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 1)
            self.assertTrue(any("deleted without approval" in l for l in lines), lines)
            self.assertEqual((work / "C.txt").read_text(encoding="utf-8"), "user uncommitted C\n")

            # 3) Rename A
            orig, work, manifest, _ = self._setup_workspace(root / "case_ren")
            (work / "A.txt").rename(work / "A_renamed.txt")
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 1)
            self.assertTrue(any("renamed without approval" in l for l in lines), lines)
            self.assertEqual((work / "C.txt").read_text(encoding="utf-8"), "user uncommitted C\n")

    def test_concurrent_original_change_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            (work / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            # User concurrently modifies original C.txt (or A.txt)
            (orig / "C.txt").write_text("user edited C concurrently\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 1)
            self.assertTrue(any("concurrent original change detected" in l for l in lines), lines)

    def test_explicit_approval_allows_A_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, data = self._setup_workspace(Path(tmp))
            data["approved_changes"] = [{"path": "A.txt", "reason": "user approved update", "approved": True}]
            manifest.write_text(json.dumps(data), encoding="utf-8")
            (work / "A.txt").write_text("approved A v2\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 0, lines)
            self.assertIn("1 approved", lines[0])

    def test_read_only_immutability_on_fail_and_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            (work / "A.txt").write_text("tampered A\n", encoding="utf-8")
            orig_before = _snapshot_tree(orig)
            work_before = _snapshot_tree(work)

            code, _ = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code, 1)
            self.assertEqual(_snapshot_tree(orig), orig_before)
            self.assertEqual(_snapshot_tree(work), work_before)


class LocalDiagTests(unittest.TestCase):
    def test_local_diag_detects_drift_and_literal_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents_dir = root / "agents_skills"
            codex_agents = root / "codex_agents"
            codex_agents.mkdir()

            # Regular directory copy with drifted SKILL.md
            shutil.copytree(SKILL_DIR, agents_dir / "intent-alignment")
            (agents_dir / "intent-alignment" / "SKILL.md").write_text("drifted\n", encoding="utf-8")

            # Drifted Codex role file
            (codex_agents / "intent_partner.toml").write_text("old partner\n", encoding="utf-8")
            (codex_agents / "intent_interviewer.toml").symlink_to(
                SKILL_DIR / "agents" / "intent_interviewer.toml"
            )

            # Literal "grill me" collision across interview-me and grill-me
            (agents_dir / "interview-me").mkdir()
            (agents_dir / "interview-me" / "SKILL.md").write_text(
                '---\nname: interview-me\ndescription: "Triggers on grill me"\n---\nUse grill me here.\n',
                encoding="utf-8",
            )
            (agents_dir / "grill-me").mkdir()
            (agents_dir / "grill-me" / "SKILL.md").write_text(
                '---\nname: grill-me\ndescription: "Explicit grill me only"\n---\n# Grill\n',
                encoding="utf-8",
            )

            before_agents = _snapshot_tree(agents_dir)
            code, lines = guard.run_check_local_diag(SKILL_DIR, agents_dir, codex_agents)
            self.assertEqual(code, 1)
            joined = "\n".join(lines)
            self.assertIn("DRIFT", joined)
            self.assertIn('COLLISION "grill me"', joined)
            # Strictly read-only
            self.assertEqual(_snapshot_tree(agents_dir), before_agents)

            # --report-only returns exit 0 with same diagnostics
            code_ro, _ = guard.run_check_local_diag(
                SKILL_DIR, agents_dir, codex_agents, report_only=True
            )
            self.assertEqual(code_ro, 0)

    def test_local_diag_clean_symlinks_and_no_collision_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents_dir = root / "agents_skills"
            codex_agents = root / "codex_agents"
            agents_dir.mkdir()
            codex_agents.mkdir()

            (agents_dir / "intent-alignment").symlink_to(SKILL_DIR)
            (codex_agents / "intent_partner.toml").symlink_to(SKILL_DIR / "agents" / "intent_partner.toml")
            (codex_agents / "intent_interviewer.toml").symlink_to(
                SKILL_DIR / "agents" / "intent_interviewer.toml"
            )
            (agents_dir / "grill-me").mkdir()
            (agents_dir / "grill-me" / "SKILL.md").write_text(
                '---\nname: grill-me\ndescription: "Explicit grill me"\n---\n# Grill\n',
                encoding="utf-8",
            )

            code, lines = guard.run_check_local_diag(SKILL_DIR, agents_dir, codex_agents)
            self.assertEqual(code, 0, lines)
            self.assertTrue(lines[-1].startswith("PASS local-diag:"))


if __name__ == "__main__":
    unittest.main()
