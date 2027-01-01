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
from unittest.mock import patch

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


class ContractTests(unittest.TestCase):
    def test_repo_contracts_pass_explicit_mode(self):
        code, lines = guard.run_check_contracts(SKILL_DIR, ROOT, mode="repo")
        self.assertEqual(code, 0, "\n".join(lines))
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("PASS contracts:"))
        self.assertIn("(repo)", lines[0])

    def test_repo_mode_fails_when_installer_missing_no_silent_downgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "repo"
            shutil.copytree(SKILL_DIR, fake_repo / "skills" / "intent-alignment")
            shutil.copytree(ROOT / "scripts", fake_repo / "scripts")
            # Intentionally omit integrations/orca/install-skill.sh
            fake_skill = fake_repo / "skills" / "intent-alignment"

            # Explicit --mode repo fails
            code_explicit, lines_explicit = guard.run_check_contracts(
                fake_skill, fake_repo, mode="repo"
            )
            self.assertEqual(code_explicit, 1)
            self.assertTrue(any("Orca installer script missing" in l for l in lines_explicit), lines_explicit)

            # Default detection inside repo checkout also must not downgrade to standalone
            code_auto, lines_auto = guard.run_check_contracts(fake_skill)
            self.assertEqual(code_auto, 1)
            self.assertTrue(any("Orca installer script missing" in l for l in lines_auto), lines_auto)

    def test_empty_skill_md_and_missing_description_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_skill = Path(tmp) / "intent-alignment"
            shutil.copytree(SKILL_DIR, fake_skill)

            # Empty file
            (fake_skill / "SKILL.md").write_text("", encoding="utf-8")
            code_empty, lines_empty = guard.run_check_contracts(fake_skill, mode="standalone")
            self.assertEqual(code_empty, 1)
            self.assertTrue(any("empty SKILL.md" in l for l in lines_empty), lines_empty)
            self.assertTrue(any("missing frontmatter description" in l for l in lines_empty), lines_empty)

            # Missing description field
            (fake_skill / "SKILL.md").write_text(
                "---\nname: intent-alignment\n---\n\n# Body\n",
                encoding="utf-8",
            )
            code_desc, lines_desc = guard.run_check_contracts(fake_skill, mode="standalone")
            self.assertEqual(code_desc, 1)
            self.assertTrue(any("missing frontmatter description" in l for l in lines_desc), lines_desc)

    def test_skill_over_byte_limit_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_skill = Path(tmp) / "intent-alignment"
            shutil.copytree(SKILL_DIR, fake_skill)
            skill_md = fake_skill / "SKILL.md"
            original = skill_md.read_text(encoding="utf-8")
            skill_md.write_text(original + ("x" * 6000), encoding="utf-8")
            code, lines = guard.run_check_contracts(fake_skill, mode="standalone")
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
            code, lines = guard.run_check_contracts(fake_skill, mode="standalone")
            self.assertEqual(code, 1)
            self.assertTrue(any("exceeds limit 250" in line for line in lines), lines)


class InstallerTests(unittest.TestCase):
    def test_orca_fresh_install_cmp_standalone_guard_and_help_schema(self):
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
            installed_guard = dst / "scripts" / "check_alignment_guard.py"
            for args in (
                ["--check-contracts"],
                ["--check-contracts", "--mode", "standalone"],
            ):
                standalone = subprocess.run(
                    [sys.executable, str(installed_guard), *args],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(standalone.returncode, 0, standalone.stdout + standalone.stderr)
                self.assertIn("(standalone)", standalone.stdout)

            # Installed copy exposes minimum B1/B2 manifest fields via --help.
            help_proc = subprocess.run(
                [sys.executable, str(installed_guard), "--help"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(help_proc.returncode, 0)
            for field in ("project_root", "expected_version", "apply_targets", "uncommitted_baseline", "approved_changes", "--apply-path", "--apply-list"):
                self.assertIn(field, help_proc.stdout)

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
            self.assertFalse((claude_home / "agents").exists())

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
    def test_same_project_valid_canonical_doc_single_read_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj-alpha"
            root.mkdir()
            canonical = root / "decisions.json"
            canonical.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "project_scope": "proj-alpha",
                                "task_id": "T-101",
                                "version": "v2",
                                "agreement": "Show today's open booking slots first",
                                "preservation": ["Keep checkout flow untouched"],
                            },
                            {
                                "project_scope": "proj-beta",
                                "task_id": "T-101",
                                "version": "v9",
                                "agreement": "Unrelated project",
                                "preservation": ["Other"],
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
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "decisions.json",
                        "expected_version": "v2",
                        "expected_sha256": _sha256(canonical),
                    }
                ),
                encoding="utf-8",
            )
            read_calls: list[Path] = []
            real_read = guard._read_regular_file_bytes_nofollow

            def spy_read(path: Path) -> bytes:
                read_calls.append(path)
                return real_read(path)

            with patch.object(guard, "_read_regular_file_bytes_nofollow", side_effect=spy_read):
                code, lines = guard.run_check_handoff(manifest, project_root=root)

            self.assertEqual(code, 0, lines)
            self.assertEqual(len(read_calls), 1, "canonical doc must be read exactly once")
            self.assertTrue(lines[0].startswith("PASS handoff: scope=proj-alpha task=T-101"))

    def test_other_project_same_key_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj-alpha"
            root.mkdir()
            canonical = root / "decisions.json"
            canonical.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "project_scope": "proj-other",
                                "task_id": "T-101",
                                "version": "v1",
                                "agreement": "Other goal",
                                "preservation": ["Keep X"],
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
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "decisions.json",
                        "expected_version": "v1",
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("cross-project record blocked", lines[0])

    def test_outside_project_root_and_symlink_escape_blocked_before_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj = base / "proj-alpha"
            outside = base / "outside"
            proj.mkdir()
            outside.mkdir()
            secret_doc = outside / "secret.json"
            secret_doc.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "task_id": "T-101",
                        "version": "v1",
                        "agreement": "Leaked",
                        "preservation": ["None"],
                    }
                ),
                encoding="utf-8",
            )
            escape_link = proj / "link.json"
            escape_link.symlink_to(secret_doc)

            manifest = proj / "handoff.json"
            # 1) Relative path traversal outside project_root
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(proj),
                        "task_id": "T-101",
                        "canonical_doc": "../outside/secret.json",
                        "expected_version": "v1",
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(guard, "_read_regular_file_bytes_nofollow") as mock_read:
                code_trav, lines_trav = guard.run_check_handoff(manifest, project_root=proj)
                mock_read.assert_not_called()
            self.assertEqual(code_trav, 1)
            self.assertEqual(len(lines_trav), 1)
            self.assertIn("outside approved project_root", lines_trav[0])

            # 2) Symlink inside project_root pointing outside
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(proj),
                        "task_id": "T-101",
                        "canonical_doc": "link.json",
                        "expected_version": "v1",
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(guard, "_read_regular_file_bytes_nofollow") as mock_read:
                code_link, lines_link = guard.run_check_handoff(manifest, project_root=proj)
                mock_read.assert_not_called()
            self.assertEqual(code_link, 1)
            self.assertEqual(len(lines_link), 1)
            self.assertIn("symlink", lines_link[0])

    def test_missing_version_lock_empty_agreement_and_conflicts_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj-alpha"
            root.mkdir()
            manifest = root / "handoff.json"

            # Missing canonical doc
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "missing.md",
                        "expected_version": "v1",
                    }
                ),
                encoding="utf-8",
            )
            code, lines = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("canonical doc missing", lines[0])

            # Markdown doc with ONLY identification metadata (empty agreement/preservation)
            empty_md = root / "empty-intent.md"
            empty_md.write_text(
                "---\nproject_scope: proj-alpha\ntask_id: T-101\nversion: v3\n---\n# Intent\n",
                encoding="utf-8",
            )
            # Missing both expected_version and expected_sha256
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "empty-intent.md",
                    }
                ),
                encoding="utf-8",
            )
            code_nov, lines_nov = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code_nov, 1)
            self.assertEqual(len(lines_nov), 1)
            self.assertIn("missing version lock", lines_nov[0])

            # Empty agreement content rejected
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "empty-intent.md",
                        "expected_version": "v3",
                    }
                ),
                encoding="utf-8",
            )
            code_empty, lines_empty = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code_empty, 1)
            self.assertEqual(len(lines_empty), 1)
            self.assertIn("empty or missing agreement", lines_empty[0])

            # Valid markdown doc with agreement + preservation
            valid_md = root / "intent.md"
            valid_md.write_text(
                "---\nproject_scope: proj-alpha\ntask_id: T-101\nversion: v3\n---\n"
                "## Agreement\nShow today's open slots first.\n\n"
                "## Preservation\nKeep checkout and A.txt untouched.\n",
                encoding="utf-8",
            )
            # Version conflict
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "intent.md",
                        "expected_version": "v2",
                    }
                ),
                encoding="utf-8",
            )
            code_ver, lines_ver = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code_ver, 1)
            self.assertEqual(len(lines_ver), 1)
            self.assertIn("version conflict", lines_ver[0])

            # Hash conflict
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "intent.md",
                        "expected_version": "v3",
                        "expected_sha256": "0" * 64,
                    }
                ),
                encoding="utf-8",
            )
            code_hash, lines_hash = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code_hash, 1)
            self.assertEqual(len(lines_hash), 1)
            self.assertIn("hash conflict", lines_hash[0])

            # Matching version passes
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-alpha",
                        "project_root": str(root),
                        "task_id": "T-101",
                        "canonical_doc": "intent.md",
                        "expected_version": "v3",
                    }
                ),
                encoding="utf-8",
            )
            code_ok, lines_ok = guard.run_check_handoff(manifest, project_root=root)
            self.assertEqual(code_ok, 0, lines_ok)

    def test_manifest_project_root_required_and_pins_nested_canonical_doc(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp) / "workspace"
            child = parent / "subproj"
            child.mkdir(parents=True)

            parent_doc = parent / "decisions.json"
            parent_doc.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "task_id": "T-202",
                        "version": "parent-v1",
                        "agreement": "Wrong parent agreement",
                        "preservation": ["Parent file"],
                    }
                ),
                encoding="utf-8",
            )
            child_doc = child / "decisions.json"
            child_doc.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "task_id": "T-202",
                        "version": "child-v2",
                        "agreement": "Child project agreement",
                        "preservation": ["Keep child A.txt"],
                    }
                ),
                encoding="utf-8",
            )

            manifest = child / "handoff.json"
            # 1) Missing manifest project_root fails even when CLI --project-root is supplied
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "task_id": "T-202",
                        "canonical_doc": "decisions.json",
                        "expected_version": "child-v2",
                    }
                ),
                encoding="utf-8",
            )
            code_no_root, lines_no_root = guard.run_check_handoff(manifest, project_root=parent)
            self.assertEqual(code_no_root, 1)
            self.assertIn("project_root", lines_no_root[0])

            # 2) Relative canonical_doc resolves strictly against manifest.project_root (child), not CLI parent
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "project_root": str(child),
                        "task_id": "T-202",
                        "canonical_doc": "decisions.json",
                        "expected_version": "child-v2",
                    }
                ),
                encoding="utf-8",
            )
            code_child, lines_child = guard.run_check_handoff(manifest, project_root=parent)
            self.assertEqual(code_child, 0, lines_child)
            self.assertIn(str(child_doc.resolve()), lines_child[0])

            # B2 raw component rules must not change B1's project-relative resolution.
            for rel in ("docs/../decisions.json", r"docs\..\decisions.json"):
                doc, err = guard._resolve_doc_within_project_root(rel, child, None)
                self.assertEqual((doc, err), (child_doc.resolve(), None))

            # 3) Expecting parent version fails because child doc is pinned (never falls back to parent)
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "project_root": str(child),
                        "task_id": "T-202",
                        "canonical_doc": "decisions.json",
                        "expected_version": "parent-v1",
                    }
                ),
                encoding="utf-8",
            )
            code_mismatch, lines_mismatch = guard.run_check_handoff(manifest, project_root=parent)
            self.assertEqual(code_mismatch, 1)
            self.assertIn("version conflict", lines_mismatch[0])

            # 4) Traversing up to parent from child manifest.project_root is blocked
            manifest.write_text(
                json.dumps(
                    {
                        "project_scope": "proj-sub",
                        "project_root": str(child),
                        "task_id": "T-202",
                        "canonical_doc": "../decisions.json",
                        "expected_version": "parent-v1",
                    }
                ),
                encoding="utf-8",
            )
            code_up, lines_up = guard.run_check_handoff(manifest, project_root=parent)
            self.assertEqual(code_up, 1)
            self.assertIn("outside approved project_root", lines_up[0])


class ProtectedPathsB2Tests(unittest.TestCase):
    def _setup_workspace(self, root: Path):
        orig = root / "orig"
        work = root / "work"
        orig.mkdir(parents=True)
        (orig / "A.txt").write_text("approved A v1\n", encoding="utf-8")
        (orig / "B.txt").write_text("editable B v1\n", encoding="utf-8")
        (orig / "C.txt").write_text("user uncommitted C\n", encoding="utf-8")
        (orig / "nested").mkdir()
        (orig / "nested" / "P.txt").write_text("nested protected\n", encoding="utf-8")
        shutil.copytree(orig, work)
        manifest = root / "protected.json"
        base_manifest = {
            "protected_paths": {
                "A.txt": _sha256(orig / "A.txt"),
                "nested/P.txt": _sha256(orig / "nested" / "P.txt"),
            },
            "apply_targets": {
                "B.txt": _sha256(orig / "B.txt"),
            },
            "uncommitted_baseline": {
                "C.txt": _sha256(orig / "C.txt"),
            },
            "approved_changes": [],
        }
        manifest.write_text(json.dumps(base_manifest), encoding="utf-8")
        return orig, work, manifest, base_manifest

    def test_edit_only_B_preserves_A_and_C_passes_and_is_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            (work / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            orig_before = _snapshot_tree(orig)
            work_before = _snapshot_tree(work)

            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 0, lines)
            self.assertTrue(lines[0].startswith("PASS protected:"))
            self.assertIn("apply=[B.txt]", lines[0])
            # Read-only immutability on PASS case as well
            self.assertEqual(_snapshot_tree(orig), orig_before)
            self.assertEqual(_snapshot_tree(work), work_before)

    def test_original_dir_required_and_must_differ_from_workdir(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            code_none, lines_none = guard.run_check_protected(manifest, work, None, apply_paths=["B.txt"])
            self.assertEqual(code_none, 1)
            self.assertIn("--original-dir is required", lines_none[0])

            code_same, lines_same = guard.run_check_protected(manifest, orig, orig, apply_paths=["B.txt"])
            self.assertEqual(code_same, 1)
            self.assertIn("distinct directories", lines_same[0])

    def test_missing_required_manifest_sections_and_apply_list_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, base = self._setup_workspace(Path(tmp))
            # Missing actual apply list fails
            code_no_apply, lines_no_apply = guard.run_check_protected(manifest, work, orig)
            self.assertEqual(code_no_apply, 1)
            self.assertIn("actual apply list is required", lines_no_apply[0])

            # Empty actual apply list fails
            code_empty_apply, lines_empty_apply = guard.run_check_protected(
                manifest, work, orig, apply_paths=[]
            )
            self.assertEqual(code_empty_apply, 1)
            self.assertIn("actual apply list must not be empty", lines_empty_apply[0])

            for missing_key in ("protected_paths", "apply_targets", "uncommitted_baseline"):
                bad = dict(base)
                del bad[missing_key]
                manifest.write_text(json.dumps(bad), encoding="utf-8")
                code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
                self.assertEqual(code, 1, f"expected failure when {missing_key} missing")
                self.assertIn(missing_key, lines[0])

            # Empty protected_paths or apply_targets must fail (not pass with 0 items)
            for empty_key in ("protected_paths", "apply_targets"):
                bad = dict(base)
                bad[empty_key] = {}
                manifest.write_text(json.dumps(bad), encoding="utf-8")
                code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
                self.assertEqual(code, 1, f"expected failure when {empty_key} empty")
                self.assertIn("must not be empty", lines[0])

    def test_actual_apply_list_missing_general_file_from_apply_targets_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig, work, manifest, _ = self._setup_workspace(root)
            (work / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            (work / "extra.txt").write_text("new general file\n", encoding="utf-8")

            # Via --apply-path
            code, lines = guard.run_check_protected(
                manifest, work, orig, apply_paths=["B.txt", "extra.txt"]
            )
            self.assertEqual(code, 1)
            self.assertTrue(
                any("extra.txt" in l and "missing from apply_targets baseline" in l for l in lines),
                lines,
            )

            # Via --apply-list JSON file
            apply_json = root / "apply_list.json"
            apply_json.write_text(json.dumps(["B.txt", "extra.txt"]), encoding="utf-8")
            code_list, lines_list = guard.run_check_protected(
                manifest, work, orig, apply_list_path=apply_json
            )
            self.assertEqual(code_list, 1)
            self.assertTrue(
                any("extra.txt" in l and "missing from apply_targets baseline" in l for l in lines_list),
                lines_list,
            )

    def test_apply_set_mismatches_fail_before_hashing_even_for_unchanged_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig, work, manifest, data = self._setup_workspace(root)
            for tree in (orig, work):
                (tree / "extra.txt").write_text("unchanged", encoding="utf-8")
            apply_json = root / "apply.json"
            with patch.object(guard, "sha256_regular_file") as hashed:
                for declared_only in (False, True):
                    paths = ["./B.txt", "extra.txt"]
                    reason = "missing from apply_targets"
                    if declared_only:
                        data["apply_targets"]["extra.txt"] = _sha256(orig / "extra.txt")
                        manifest.write_text(json.dumps(data), encoding="utf-8")
                        paths = ["./B.txt"]
                        reason = "missing from apply list"
                    apply_json.write_text(json.dumps({"apply_paths": paths}), encoding="utf-8")
                    for args in ({"apply_paths": paths}, {"apply_list_path": apply_json}):
                        with self.subTest(declared_only=declared_only, args=args):
                            code, lines = guard.run_check_protected(manifest, work, orig, **args)
                            self.assertEqual(code, 1, lines)
                            self.assertIn("extra.txt", lines[0])
                            self.assertIn(reason, lines[0])
                            hashed.assert_not_called()

    def test_case_aliases_follow_file_identity_on_the_current_volume(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, data = self._setup_workspace(Path(tmp))
            for tree in (orig, work):
                (tree / "SKILL.md").write_text("same bytes", encoding="utf-8")
                if not (tree / "skill.md").exists():
                    (tree / "skill.md").write_text("same bytes", encoding="utf-8")
            alias = (orig / "SKILL.md").samefile(orig / "skill.md")
            data["protected_paths"]["SKILL.md"] = _sha256(orig / "SKILL.md")
            data["apply_targets"] = {"skill.md": _sha256(orig / "skill.md")}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["skill.md"])
            self.assertEqual(code, 1 if alias else 0, lines)
            if alias:
                self.assertIn("unapproved protected path", lines[0])

            data["approved_changes"] = [{"path": "./skill.md", "action": "modify"}]
            manifest.write_text(json.dumps(data), encoding="utf-8")
            (work / "skill.md").write_text("edited", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["SKILL.md"])
            self.assertEqual(code, 0 if alias else 1, lines)
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["skill.md", "SKILL.md"])
            self.assertEqual(code, 1, lines)
            self.assertIn("duplicate equivalent path" if alias else "unapproved protected path", lines[0])

    def test_reject_parent_traversal_and_intermediate_links_before_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, data = self._setup_workspace(Path(tmp))
            (work / "link").symlink_to(work / "nested")
            (orig / "other").symlink_to(orig / "nested")
            with patch.object(guard, "sha256_regular_file") as hashed:
                for path in ("nested/../B.txt", "link/../B.txt", "missing/../B.txt"):
                    code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=[path])
                    self.assertEqual(code, 1, lines)
                    self.assertIn("unsafe relative path", lines[0])
                for path in ("link/./P.txt", "other//P.txt", "nested/../B.txt"):
                    data["approved_changes"] = [{"path": path, "action": "modify"}]
                    manifest.write_text(json.dumps(data), encoding="utf-8")
                    code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
                    self.assertEqual(code, 1, lines)
                    self.assertIn("unsafe relative path" if ".." in path else "symlink", lines[0])
                hashed.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "backslash is a POSIX filename character")
    def test_literal_backslash_does_not_alias_a_slash_or_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, data = self._setup_workspace(Path(tmp))
            paths = [r"nested\P.txt", r"sub\..\A.txt"]
            for name in paths:
                (work / name).write_text("new", encoding="utf-8")
            data["apply_targets"] = dict.fromkeys(paths)
            manifest.write_text(json.dumps(data), encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=paths)
            self.assertEqual(code, 0, lines)
            self.assertIn(r"nested\P.txt", lines[0])
            data["protected_paths"][paths[0]] = _sha256(work / paths[0])
            manifest.write_text(json.dumps(data), encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=paths)
            self.assertEqual(code, 1, lines)
            self.assertIn(r"nested\P.txt: unapproved protected path", lines[0])

    def test_canonical_path_keys_block_equivalent_unapproved_protected_paths_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Equivalent protected paths in apply_targets fail even when bytes are unchanged.
            for alias in ("./A.txt", ".//./A.txt"):
                orig, work, manifest, data = self._setup_workspace(root / f"target_{abs(hash(alias))}")
                data["apply_targets"][alias] = _sha256(orig / "A.txt")
                manifest.write_text(json.dumps(data), encoding="utf-8")
                code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
                self.assertEqual(code, 1, f"expected failure for alias {alias!r}")
                self.assertTrue(
                    any("A.txt" in l and "unapproved protected path cannot be listed in apply_targets" in l for l in lines),
                    lines,
                )

            # 2) The same holds for equivalent paths in the actual apply list.
            for alias in ("./A.txt", ".//./A.txt"):
                orig, work, manifest, _ = self._setup_workspace(root / f"list_{abs(hash(alias))}")
                code, lines = guard.run_check_protected(
                    manifest, work, orig, apply_paths=["B.txt", alias]
                )
                self.assertEqual(code, 1, f"expected failure for apply list alias {alias!r}")
                self.assertTrue(
                    any("A.txt" in l and "unapproved protected path cannot be listed in apply list" in l for l in lines),
                    lines,
                )

            # 3) Duplicate equivalent path spellings in same section or apply list are rejected
            orig_dup, work_dup, manifest_dup, data_dup = self._setup_workspace(root / "dup_manifest")
            data_dup["protected_paths"]["./A.txt"] = _sha256(orig_dup / "A.txt")
            manifest_dup.write_text(json.dumps(data_dup), encoding="utf-8")
            code_dup, lines_dup = guard.run_check_protected(
                manifest_dup, work_dup, orig_dup, apply_paths=["B.txt"]
            )
            self.assertEqual(code_dup, 1)
            self.assertIn("duplicate equivalent path", lines_dup[0])

            orig_dup2, work_dup2, manifest_dup2, _ = self._setup_workspace(root / "dup_apply")
            code_dup2, lines_dup2 = guard.run_check_protected(
                manifest_dup2, work_dup2, orig_dup2, apply_paths=["B.txt", "./B.txt"]
            )
            self.assertEqual(code_dup2, 1)
            self.assertIn("duplicate equivalent path", lines_dup2[0])

    def test_concurrent_original_change_on_apply_target_B_and_C_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Original B modified concurrently after task start
            orig, work, manifest, _ = self._setup_workspace(root / "case_B")
            (work / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            (orig / "B.txt").write_text("concurrent edit on original B\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertTrue(any("B.txt" in l and "concurrent original change" in l for l in lines), lines)

            # Original C modified concurrently
            orig2, work2, manifest2, _ = self._setup_workspace(root / "case_C")
            (work2 / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            (orig2 / "C.txt").write_text("user edited C concurrently\n", encoding="utf-8")
            code2, lines2 = guard.run_check_protected(manifest2, work2, orig2, apply_paths=["B.txt"])
            self.assertEqual(code2, 1)
            self.assertTrue(any("C.txt" in l and "concurrent original change" in l for l in lines2), lines2)

    def test_unapproved_modify_delete_rename_blocked_without_hashing_unrelated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Modify A
            orig, work, manifest, _ = self._setup_workspace(root / "case_mod")
            (work / "A.txt").write_text("unauthorized edit\n", encoding="utf-8")
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertTrue(any("A.txt" in l and "modified without approval" in l for l in lines), lines)
            self.assertEqual((work / "C.txt").read_text(encoding="utf-8"), "user uncommitted C\n")

            # 2) Delete A with pre-existing identical copy present -> fails immediately without hashing unrelated file
            orig, work, manifest, _ = self._setup_workspace(root / "case_del")
            unrelated = work / "preexisting_identical_copy.txt"
            unrelated.write_text("approved A v1\n", encoding="utf-8")
            (work / "A.txt").unlink()
            hashed_paths: list[Path] = []
            real_hash = guard.sha256_regular_file

            def spy_hash(path: Path) -> str:
                hashed_paths.append(path.resolve())
                return real_hash(path)

            with patch.object(guard, "sha256_regular_file", side_effect=spy_hash):
                code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertTrue(any("A.txt: protected file deleted or moved without approval" in l for l in lines), lines)
            self.assertNotIn(unrelated.resolve(), hashed_paths)
            self.assertEqual((work / "C.txt").read_text(encoding="utf-8"), "user uncommitted C\n")

            # 3) Rename A -> fails immediately with deleted or moved without hashing renamed/unrelated files
            orig, work, manifest, _ = self._setup_workspace(root / "case_ren")
            renamed = work / "A_renamed.txt"
            (work / "A.txt").rename(renamed)
            hashed_paths.clear()
            with patch.object(guard, "sha256_regular_file", side_effect=spy_hash):
                code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertTrue(any("A.txt: protected file deleted or moved without approval" in l for l in lines), lines)
            self.assertNotIn(renamed.resolve(), hashed_paths)

    def test_symlink_replacement_same_bytes_and_parent_symlink_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Leaf file replaced by symlink pointing to identical bytes in workdir
            orig, work, manifest, _ = self._setup_workspace(root / "case_leaf_link")
            clone = work / "A_clone.txt"
            clone.write_text("approved A v1\n", encoding="utf-8")
            (work / "A.txt").unlink()
            (work / "A.txt").symlink_to(clone)
            code, lines = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertTrue(any("A.txt" in l and "symlink replacement detected" in l for l in lines), lines)

            # 2) Parent directory replaced by symlink pointing to identical nested content in workdir
            orig2, work2, manifest2, _ = self._setup_workspace(root / "case_parent_link")
            real_nested = work2 / "nested_real"
            (work2 / "nested").rename(real_nested)
            (work2 / "nested").symlink_to(real_nested)
            code2, lines2 = guard.run_check_protected(manifest2, work2, orig2, apply_paths=["B.txt"])
            self.assertEqual(code2, 1)
            self.assertTrue(any("nested/P.txt" in l and "parent path component 'nested' replaced with symlink" in l for l in lines2), lines2)

            # 3) Original dir leaf replaced by symlink pointing to identical bytes
            orig3, work3, manifest3, _ = self._setup_workspace(root / "case_orig_link")
            orig_clone = orig3 / "A_clone.txt"
            orig_clone.write_text("approved A v1\n", encoding="utf-8")
            (orig3 / "A.txt").unlink()
            (orig3 / "A.txt").symlink_to(orig_clone)
            code3, lines3 = guard.run_check_protected(manifest3, work3, orig3, apply_paths=["B.txt"])
            self.assertEqual(code3, 1)
            self.assertTrue(any("A.txt" in l and "symlink replacement detected" in l for l in lines3), lines3)

    def test_approved_modify_allows_content_edit_only_and_rejects_bare_or_delete_or_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Bare path string in approved_changes rejected
            orig, work, manifest, data = self._setup_workspace(root / "case_bare")
            data["approved_changes"] = ["A.txt"]
            manifest.write_text(json.dumps(data), encoding="utf-8")
            code_bare, lines_bare = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code_bare, 1)
            self.assertIn("bare paths rejected", lines_bare[0])

            # 2) Approved modify on A without listing A in apply_targets fails
            orig_miss, work_miss, manifest_miss, data_miss = self._setup_workspace(root / "case_missing_apply")
            data_miss["approved_changes"] = [{"path": "A.txt", "action": "modify", "reason": "user approved"}]
            manifest_miss.write_text(json.dumps(data_miss), encoding="utf-8")
            (work_miss / "A.txt").write_text("approved A v2\n", encoding="utf-8")
            code_miss, lines_miss = guard.run_check_protected(
                manifest_miss, work_miss, orig_miss, apply_paths=["B.txt"]
            )
            self.assertEqual(code_miss, 1)
            self.assertTrue(
                any("A.txt" in l and "missing from apply_targets" in l for l in lines_miss),
                lines_miss,
            )

            # 3) Approved modify on A listed in apply_targets but omitted from actual apply list fails
            orig_om, work_om, manifest_om, data_om = self._setup_workspace(root / "case_omit_apply_list")
            data_om["approved_changes"] = [{"path": "A.txt", "action": "modify"}]
            data_om["apply_targets"]["A.txt"] = _sha256(orig_om / "A.txt")
            manifest_om.write_text(json.dumps(data_om), encoding="utf-8")
            (work_om / "A.txt").write_text("approved A v2\n", encoding="utf-8")
            code_om, lines_om = guard.run_check_protected(
                manifest_om, work_om, orig_om, apply_paths=["B.txt"]
            )
            self.assertEqual(code_om, 1)
            self.assertTrue(
                any("A.txt" in l and "missing from apply list" in l for l in lines_om),
                lines_om,
            )

            # 4) Unapproved protected path A listed in apply_targets fails even when A bytes are unchanged
            orig_unapp, work_unapp, manifest_unapp, data_unapp = self._setup_workspace(root / "case_unapproved_apply")
            data_unapp["apply_targets"]["A.txt"] = _sha256(orig_unapp / "A.txt")
            manifest_unapp.write_text(json.dumps(data_unapp), encoding="utf-8")
            code_unapp, lines_unapp = guard.run_check_protected(
                manifest_unapp, work_unapp, orig_unapp, apply_paths=["B.txt"]
            )
            self.assertEqual(code_unapp, 1)
            self.assertTrue(
                any("A.txt" in l and "unapproved protected path cannot be listed in apply_targets" in l for l in lines_unapp),
                lines_unapp,
            )

            # 5) Approved protected A + general B matching across apply_targets and apply list (canonical keys) pass with immutability
            orig2, work2, manifest2, data2 = self._setup_workspace(root / "case_ok")
            data2["approved_changes"] = [{"path": "./A.txt", "action": "modify", "reason": "user approved"}]
            data2["apply_targets"][".//A.txt"] = _sha256(orig2 / "A.txt")
            manifest2.write_text(json.dumps(data2), encoding="utf-8")
            (work2 / "A.txt").write_text("approved A v2\n", encoding="utf-8")
            (work2 / "B.txt").write_text("editable B v2\n", encoding="utf-8")
            orig2_before = _snapshot_tree(orig2)
            work2_before = _snapshot_tree(work2)
            apply_json = root / "case_ok_apply.json"
            apply_json.write_text(json.dumps(["./A.txt", "B.txt"]), encoding="utf-8")

            code_ok, lines_ok = guard.run_check_protected(
                manifest2, work2, orig2, apply_list_path=apply_json
            )
            self.assertEqual(code_ok, 0, lines_ok)
            self.assertIn("1 approved", lines_ok[0])
            self.assertIn("apply=[A.txt,B.txt]", lines_ok[0])
            self.assertEqual(_snapshot_tree(orig2), orig2_before)
            self.assertEqual(_snapshot_tree(work2), work2_before)

            # 6) Concrete modify approval still blocks deletion
            orig3, work3, manifest3, data3 = self._setup_workspace(root / "case_del")
            data3["approved_changes"] = [{"path": "A.txt", "action": "modify"}]
            data3["apply_targets"]["A.txt"] = _sha256(orig3 / "A.txt")
            manifest3.write_text(json.dumps(data3), encoding="utf-8")
            (work3 / "A.txt").unlink()
            code_del, lines_del = guard.run_check_protected(
                manifest3, work3, orig3, apply_paths=["A.txt", "B.txt"]
            )
            self.assertEqual(code_del, 1)
            self.assertTrue(any("approved modify target deleted or moved" in l for l in lines_del), lines_del)

            # 7) Concrete modify approval still blocks symlink replacement
            orig4, work4, manifest4, data4 = self._setup_workspace(root / "case_link")
            data4["approved_changes"] = [{"path": "A.txt", "action": "modify"}]
            data4["apply_targets"]["A.txt"] = _sha256(orig4 / "A.txt")
            manifest4.write_text(json.dumps(data4), encoding="utf-8")
            alt = work4 / "alt.txt"
            alt.write_text("approved A v2\n", encoding="utf-8")
            (work4 / "A.txt").unlink()
            (work4 / "A.txt").symlink_to(alt)
            code_link, lines_link = guard.run_check_protected(
                manifest4, work4, orig4, apply_paths=["A.txt", "B.txt"]
            )
            self.assertEqual(code_link, 1)
            self.assertTrue(any("symlink replacement detected" in l for l in lines_link), lines_link)

    def test_read_only_immutability_on_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, work, manifest, _ = self._setup_workspace(Path(tmp))
            (work / "A.txt").write_text("tampered A\n", encoding="utf-8")
            orig_before = _snapshot_tree(orig)
            work_before = _snapshot_tree(work)

            code, _ = guard.run_check_protected(manifest, work, orig, apply_paths=["B.txt"])
            self.assertEqual(code, 1)
            self.assertEqual(_snapshot_tree(orig), orig_before)
            self.assertEqual(_snapshot_tree(work), work_before)

    def test_b2_sha256_streams_in_65536_byte_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.bin"
            payload = b"x" * (65536 * 2 + 17)
            big.write_bytes(payload)
            read_sizes: list[int] = []
            real_read = os.read

            def spy_os_read(fd: int, n: int) -> bytes:
                read_sizes.append(n)
                return real_read(fd, n)

            with patch.object(guard.os, "read", side_effect=spy_os_read):
                digest = guard.sha256_regular_file(big)
            self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
            self.assertTrue(all(size == 65536 for size in read_sizes))
            self.assertGreaterEqual(len(read_sizes), 3)


class LocalDiagTests(unittest.TestCase):
    def test_local_diag_detects_drift_and_literal_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents_dir = root / "agents_skills"
            codex_agents = root / "codex_agents"
            codex_agents.mkdir()

            shutil.copytree(SKILL_DIR, agents_dir / "intent-alignment")
            (agents_dir / "intent-alignment" / "SKILL.md").write_text("drifted\n", encoding="utf-8")

            (codex_agents / "intent_partner.toml").write_text("old partner\n", encoding="utf-8")
            (codex_agents / "intent_interviewer.toml").symlink_to(
                SKILL_DIR / "agents" / "intent_interviewer.toml"
            )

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
            self.assertEqual(_snapshot_tree(agents_dir), before_agents)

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
