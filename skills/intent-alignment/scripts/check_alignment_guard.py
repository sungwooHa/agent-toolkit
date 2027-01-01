#!/usr/bin/env python3
"""Zero-token deterministic contract, handoff (B1), protection (B2), and local diagnostic checks.

Strictly read-only: never modifies, creates, or reverts files on disk.
Uses Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import sys
from typing import Any, Callable

MAX_SKILL_BYTES = 5700
MAX_DESCRIPTION_CHARS = 250
REQUIRED_RUNTIME_FILES = (
    "SKILL.md",
    "LICENSE",
    "agents/openai.yaml",
    "agents/intent_partner.toml",
    "agents/intent_interviewer.toml",
    "scripts/check_alignment_guard.py",
)
ROLE_FILES = (
    "intent_partner.toml",
    "intent_interviewer.toml",
)
VALID_APPROVED_ACTIONS = frozenset({"modify"})
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")

HELP_EPILOG = """\
Minimum manifest schemas (run from the installed skill directory):
  B1 handoff (--check-handoff <manifest.json> --project-root <root>):
    {
      "project_scope": "proj-alpha",
      "project_root": "/abs/path/to/project",
      "task_id": "T-101",
      "canonical_doc": "docs/decisions.json",
      "expected_version": "v2",
      "expected_sha256": "<optional 64-hex; at least one of version/sha256 required>"
    }
    Canonical doc must lie inside project_root (no symlink escapes) and contain
    non-empty agreement and preservation constraints.

  B2 protected (--check-protected <manifest.json> --workdir <copy> --original-dir <orig> --apply-path B.txt):
    {
      "protected_paths": {"A.txt": "<64-hex sha256>"},
      "apply_targets": {"B.txt": "<64-hex sha256 or null if new>"},
      "uncommitted_baseline": {"C.txt": "<64-hex sha256>"},
      "approved_changes": [{"path": "A.txt", "action": "modify"}]
    }
    Pass actual planned apply paths via repeatable --apply-path <rel> or --apply-list <json>.
    The actual and declared target sets must match exactly, including unchanged files.
    ./A.txt and A.txt share a key, as do case aliases of the same file. Reject '..'
    components and symlinks. On POSIX a backslash is a literal filename character.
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


def sha256_regular_file(path: Path) -> str:
    """Stream-hash a regular file in 65536-byte chunks without following a leaf symlink."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a regular file")
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
        return digest.hexdigest()
    finally:
        os.close(fd)


def _validate_rel_parts(rel_path: str, *, canonical_doc: bool = False) -> tuple[str, ...]:
    """Keep B1 document resolution separate from B2's raw component checks."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError("empty relative path")
    if "\x00" in rel_path:
        raise ValueError(f"unsafe relative path: {rel_path}")
    slashed = rel_path.replace("\\" if canonical_doc else os.sep, "/")
    if slashed.startswith("/") or re.match(r"^[A-Za-z]:", slashed):
        raise ValueError(f"unsafe relative path: {rel_path}")
    if slashed.endswith("/"):
        raise ValueError(f"unsafe relative path: {rel_path}")
    if canonical_doc:
        slashed = posixpath.normpath(slashed)
    parts = tuple(slashed.split("/"))
    if ".." in parts or parts[-1] == ".":
        raise ValueError(f"unsafe relative path: {rel_path}")
    return parts


def _check_parent_dirs_no_symlinks(root: Path, parent_parts: tuple[str, ...]) -> tuple[Path | None, str | None]:
    current = root
    for part in parent_parts:
        current = current / part
        try:
            st = os.lstat(current)
        except FileNotFoundError:
            return None, "missing_parent"
        except OSError as exc:
            return None, f"lstat error ({exc})"
        if stat.S_ISLNK(st.st_mode):
            return None, f"parent path component '{part}' replaced with symlink"
        if not stat.S_ISDIR(st.st_mode):
            return None, f"parent path component '{part}' is not a directory"
    return current, None


def _inspect_regular_relpath(
    root: Path, rel_path: str, *, canonical_doc: bool = False
) -> tuple[Path | None, str | None]:
    """Verify every component under root via lstat: directories for parents, regular file for leaf."""
    try:
        parts = _validate_rel_parts(rel_path, canonical_doc=canonical_doc)
    except ValueError as exc:
        return None, str(exc)

    parent_dir, parent_err = _check_parent_dirs_no_symlinks(root, parts[:-1])
    if parent_err is not None:
        if parent_err == "missing_parent":
            return None, "missing"
        return None, parent_err

    assert parent_dir is not None
    leaf = parent_dir / parts[-1]
    try:
        st = os.lstat(leaf)
    except FileNotFoundError:
        return None, "missing"
    except OSError as exc:
        return None, f"lstat error ({exc})"
    if stat.S_ISLNK(st.st_mode):
        return None, "symlink replacement detected"
    if not stat.S_ISREG(st.st_mode):
        return None, "not a regular file"
    return leaf, None


def _inspect_absent_relpath(root: Path, rel_path: str) -> str | None:
    """Verify a path meant to be absent (new apply target in original_dir) does not exist and has no symlink parents."""
    try:
        parts = _validate_rel_parts(rel_path)
    except ValueError as exc:
        return str(exc)

    current = root
    for idx, part in enumerate(parts):
        current = current / part
        try:
            st = os.lstat(current)
        except FileNotFoundError:
            return None
        except OSError as exc:
            return f"lstat error ({exc})"
        is_last = idx == len(parts) - 1
        if stat.S_ISLNK(st.st_mode):
            if is_last:
                return "concurrent original change detected (symlink created at target)"
            return f"parent path component '{part}' replaced with symlink"
        if is_last:
            return "concurrent original change detected (file already exists)"
        if not stat.S_ISDIR(st.st_mode):
            return f"parent path component '{part}' is not a directory"
    return None


def parse_frontmatter(text: str) -> tuple[dict[str, str], str, int]:
    """Parse simple YAML frontmatter. Returns (fields, body, body_start_line)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text, 1
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text, 1

    fields: dict[str, str] = {}
    for line in lines[1:end_idx]:
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, raw_val = line.split(":", 1)
        val = raw_val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            quote = val[0]
            inner = val[1:-1]
            if quote == '"':
                inner = inner.replace('\\"', '"').replace("\\\\", "\\")
            else:
                inner = inner.replace("''", "'")
            val = inner
        fields[key.strip()] = val
    body = "\n".join(lines[end_idx + 1 :])
    return fields, body, end_idx + 2


def detect_contract_mode(skill_dir: Path, explicit_mode: str | None, repo_root: Path | None) -> tuple[str, Path | None]:
    if explicit_mode == "standalone":
        return "standalone", None
    if explicit_mode == "repo":
        resolved_repo = repo_root.resolve() if repo_root else (
            skill_dir.parents[1] if len(skill_dir.parents) >= 2 else skill_dir
        )
        return "repo", resolved_repo
    if repo_root is not None:
        return "repo", repo_root.resolve()
    if skill_dir.parent.name == "skills" and len(skill_dir.parents) >= 2:
        candidate = skill_dir.parents[1]
        # Never downgrade to standalone inside a repo checkout just because one installer is missing.
        if (
            (candidate / ".git").exists()
            or (candidate / "scripts").is_dir()
            or (candidate / "integrations").is_dir()
        ):
            return "repo", candidate
    return "standalone", None


def _eval_set_expr(node: ast.AST, env: dict[str, set[str]]) -> set[str]:
    if isinstance(node, ast.Set):
        values: set[str] = set()
        for elt in node.elts:
            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                values.add(elt.value)
            else:
                raise ValueError("Unsupported element in set literal")
        return values
    if isinstance(node, ast.Name) and node.id in env:
        return set(env[node.id])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _eval_set_expr(node.left, env) | _eval_set_expr(node.right, env)
    raise ValueError("Unsupported set expression in install-skill.py")


def parse_supported_from_installer(installer_py: Path) -> dict[str, set[str]]:
    tree = ast.parse(installer_py.read_text(encoding="utf-8"), filename=str(installer_py))
    env: dict[str, set[str]] = {}
    supported: dict[str, set[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if target.id == "COMMON":
            env["COMMON"] = _eval_set_expr(node.value, env)
        elif target.id == "SUPPORTED" and isinstance(node.value, ast.Dict):
            for key_node, val_node in zip(node.value.keys, node.value.values):
                if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                    supported[key_node.value] = _eval_set_expr(val_node, env)
    return supported


def parse_orca_installer(installer_sh: Path) -> tuple[set[str], dict[str, list[str]], str]:
    text = installer_sh.read_text(encoding="utf-8")
    base_match = re.search(r"^files=\(([^)]*)\)", text, re.MULTILINE)
    base_files = base_match.group(1).split() if base_match else []

    allowed_skills: set[str] = set()
    skill_files: dict[str, list[str]] = {}
    in_case = False
    usage_line = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("case "):
            in_case = True
            continue
        if in_case and line == "esac":
            break
        if not in_case or not line or line.startswith("#"):
            continue
        if line.startswith("*)"):
            usage_line = line
            continue
        case_match = re.match(r"^([a-zA-Z0-9_|.-]+)\)\s*(.*?)\s*;;$", line)
        if not case_match:
            continue
        names = [n for n in case_match.group(1).split("|") if n]
        body = case_match.group(2)
        extra_match = re.search(r"files\+=\(([^)]*)\)", body)
        extra = extra_match.group(1).split() if extra_match else []
        for name in names:
            allowed_skills.add(name)
            skill_files[name] = list(base_files) + extra
    return allowed_skills, skill_files, usage_line


def run_check_contracts(
    skill_dir: Path,
    repo_root: Path | None = None,
    mode: str | None = None,
    max_bytes: int = MAX_SKILL_BYTES,
    max_desc_chars: int = MAX_DESCRIPTION_CHARS,
) -> tuple[int, list[str]]:
    resolved_mode, effective_repo_root = detect_contract_mode(skill_dir, mode, repo_root)
    failures: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    size_bytes = 0
    desc_chars = 0

    if not skill_md.is_file():
        failures.append(f"FAIL {skill_md}: missing SKILL.md")
    else:
        raw_bytes = skill_md.read_bytes()
        size_bytes = len(raw_bytes)
        if size_bytes == 0:
            failures.append(f"FAIL {skill_md}: empty SKILL.md")
        if size_bytes > max_bytes:
            failures.append(
                f"FAIL {skill_md}: size {size_bytes}B exceeds limit {max_bytes}B"
            )
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            failures.append(f"FAIL {skill_md}: invalid UTF-8 ({exc})")
            text = None
        if text is not None:
            if not text.strip() and size_bytes > 0:
                failures.append(f"FAIL {skill_md}: blank SKILL.md")
            fields, body, _ = parse_frontmatter(text)
            if fields.get("name") != "intent-alignment":
                failures.append(
                    f"FAIL {skill_md}: frontmatter name must be 'intent-alignment' (got {fields.get('name')!r})"
                )
            desc = fields.get("description", "").strip()
            desc_chars = len(desc)
            if not desc:
                failures.append(f"FAIL {skill_md}: missing frontmatter description")
            elif desc_chars > max_desc_chars:
                failures.append(
                    f"FAIL {skill_md}: description length {desc_chars} chars exceeds limit {max_desc_chars}"
                )
            if not body.strip():
                failures.append(f"FAIL {skill_md}: missing markdown body")

    for rel in REQUIRED_RUNTIME_FILES:
        path = skill_dir / rel
        if not path.is_file():
            failures.append(f"FAIL {path}: required skill file missing")

    if resolved_mode == "repo":
        assert effective_repo_root is not None
        installer_py = effective_repo_root / "scripts" / "install-skill.py"
        installer_sh = effective_repo_root / "integrations" / "orca" / "install-skill.sh"
        supported: dict[str, set[str]] = {}
        if not installer_py.is_file():
            failures.append(f"FAIL {installer_py}: installer script missing")
        else:
            try:
                supported = parse_supported_from_installer(installer_py)
            except (SyntaxError, ValueError) as exc:
                failures.append(f"FAIL {installer_py}: failed to parse SUPPORTED ({exc})")
            for host in ("claude", "codex", "orca"):
                if "intent-alignment" not in supported.get(host, set()):
                    failures.append(
                        f"FAIL {installer_py}: 'intent-alignment' not registered in SUPPORTED[{host!r}]"
                    )

        if not installer_sh.is_file():
            failures.append(f"FAIL {installer_sh}: Orca installer script missing")
        else:
            allowed_orca, orca_files, usage_line = parse_orca_installer(installer_sh)
            if "intent-alignment" not in allowed_orca:
                failures.append(
                    f"FAIL {installer_sh}: 'intent-alignment' missing from case allowlist"
                )
            if "intent-alignment" not in usage_line:
                failures.append(
                    f"FAIL {installer_sh}: 'intent-alignment' missing from usage line"
                )
            if supported.get("orca") and allowed_orca != supported["orca"]:
                failures.append(
                    f"FAIL {installer_sh}: allowlist {sorted(allowed_orca)} differs from SUPPORTED['orca'] {sorted(supported['orca'])}"
                )
            listed = orca_files.get("intent-alignment", [])
            for rel in listed:
                if not (skill_dir / rel).is_file():
                    failures.append(
                        f"FAIL {installer_sh}: listed file does not exist: {rel}"
                    )
            expected_set = set(REQUIRED_RUNTIME_FILES)
            actual_set = set(listed)
            if actual_set != expected_set:
                missing = sorted(expected_set - actual_set)
                extra = sorted(actual_set - expected_set)
                failures.append(
                    f"FAIL {installer_sh}: intent-alignment file list mismatch (missing={missing}, extra={extra})"
                )

    if failures:
        return 1, failures
    return (
        0,
        [
            f"PASS contracts: SKILL.md {size_bytes}B/{max_bytes}B, description {desc_chars}c/{max_desc_chars}c ({resolved_mode})"
        ],
    )


def _has_non_empty_content(val: Any) -> bool:
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, list):
        return any(_has_non_empty_content(item) for item in val)
    if isinstance(val, dict):
        return bool(val) and any(_has_non_empty_content(v) for v in val.values())
    return False


def _extract_markdown_sections(body: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current_key: str | None = None
    for line in body.splitlines():
        heading = re.match(r"^\s*#{1,6}\s+(.+?)\s*$", line)
        if heading:
            current_key = heading.group(1).strip().lower()
            sections.setdefault(current_key, [])
            continue
        labeled = re.match(r"^\s*(?:[-*]\s*)?([a-zA-Z0-9_가-힣 -]+?)\s*:\s*(.+?)\s*$", line)
        if labeled:
            lbl = labeled.group(1).strip().lower()
            val = labeled.group(2).strip()
            if val:
                sections.setdefault(lbl, []).append(val)
        if current_key is not None and line.strip():
            sections[current_key].append(line.strip())
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _parse_markdown_doc_from_text(text: str) -> dict[str, Any]:
    fields, body, _ = parse_frontmatter(text)
    parsed: dict[str, Any] = dict(fields)
    if not fields:
        for line in text.splitlines():
            match = re.match(r"^\s*([a-zA-Z0-9_-]+)\s*:\s*(.+?)\s*$", line)
            if match and match.group(1) not in parsed:
                parsed[match.group(1)] = match.group(2).strip().strip('"').strip("'")

    sections = _extract_markdown_sections(body)
    if not _has_non_empty_content(parsed.get("agreement")):
        for key in ("agreement", "합의", "합의 내용", "agreed goal"):
            if _has_non_empty_content(sections.get(key)):
                parsed["agreement"] = sections[key]
                break
    if not _has_non_empty_content(parsed.get("preservation")) and not _has_non_empty_content(
        parsed.get("preservation_constraints")
    ):
        for key in ("preservation", "preservation_constraints", "preservation constraints", "보존", "보존 조건"):
            if _has_non_empty_content(sections.get(key)):
                parsed["preservation"] = sections[key]
                break
    return parsed


def _resolve_doc_within_project_root(
    canonical_doc_raw: str,
    project_root: Path,
    base_dir: Path | None,
) -> tuple[Path | None, str | None]:
    """Validate canonical_doc lies strictly inside approved project_root with no symlink traversal."""
    if not project_root.is_dir():
        return None, f"approved project_root missing: {project_root}"
    resolved_root = project_root.resolve()
    raw_path = Path(canonical_doc_raw)

    rel_to_root: Path | None = None
    if raw_path.is_absolute():
        norm_abs = Path(os.path.normpath(str(raw_path)))
        for anchor in (resolved_root, Path(os.path.normpath(str(project_root)))):
            try:
                rel_to_root = norm_abs.relative_to(anchor)
                break
            except ValueError:
                continue
        if rel_to_root is None:
            return None, f"canonical doc outside approved project_root ({resolved_root})"
    else:
        anchor_base = base_dir.resolve() if base_dir is not None else resolved_root
        norm_candidate = Path(os.path.normpath(str(anchor_base / raw_path)))
        try:
            rel_to_root = norm_candidate.relative_to(resolved_root)
        except ValueError:
            return None, f"canonical doc outside approved project_root ({resolved_root})"

    if not rel_to_root.parts:
        return None, "canonical doc points to project_root directory"

    rel_str = rel_to_root.as_posix()
    checked_path, err = _inspect_regular_relpath(resolved_root, rel_str, canonical_doc=True)
    if err == "missing":
        return None, "canonical doc missing"
    if err is not None:
        return None, f"canonical doc rejected inside project_root ({err})"
    return checked_path, None


def run_check_handoff(
    manifest_path: Path,
    project_root: Path | None = None,
    base_dir: Path | None = None,
) -> tuple[int, list[str]]:
    if not manifest_path.is_file():
        return 1, [f"FAIL {manifest_path}: handoff manifest missing"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return 1, [f"FAIL {manifest_path}: invalid JSON ({exc})"]
    if not isinstance(manifest, dict):
        return 1, [f"FAIL {manifest_path}: manifest must be a JSON object"]

    project_scope = manifest.get("project_scope")
    task_id = manifest.get("task_id")
    canonical_doc_raw = manifest.get("canonical_doc")
    for field_name, val in (
        ("project_scope", project_scope),
        ("task_id", task_id),
        ("canonical_doc", canonical_doc_raw),
    ):
        if not isinstance(val, str) or not val.strip():
            return 1, [f"FAIL {manifest_path}: missing required string field '{field_name}'"]

    manifest_root_raw = manifest.get("project_root")
    if not isinstance(manifest_root_raw, str) or not manifest_root_raw.strip():
        return 1, [f"FAIL {manifest_path}: missing required string field 'project_root'"]

    m_root = Path(manifest_root_raw)
    if not m_root.is_absolute():
        m_root = manifest_path.parent / m_root
    if not m_root.is_dir():
        return 1, [f"FAIL {manifest_path}: manifest project_root does not exist ({m_root})"]
    manifest_root_resolved = m_root.resolve()

    if project_root is not None:
        if not project_root.is_dir():
            return 1, [f"FAIL {manifest_path}: approved project_root does not exist ({project_root})"]
        approved_boundary = project_root.resolve()
        try:
            manifest_root_resolved.relative_to(approved_boundary)
        except ValueError:
            return 1, [
                f"FAIL {manifest_path}: manifest project_root ({manifest_root_resolved}) outside approved project_root ({approved_boundary})"
            ]

    expected_version = manifest.get("expected_version")
    expected_sha256 = manifest.get("expected_sha256")
    has_version = expected_version is not None and str(expected_version).strip() != ""
    has_sha = isinstance(expected_sha256, str) and bool(expected_sha256.strip())
    if not has_version and not has_sha:
        return 1, [
            f"FAIL {manifest_path}: missing version lock (require expected_version or expected_sha256)"
        ]
    if has_sha and not SHA256_RE.match(expected_sha256.strip()):
        return 1, [f"FAIL {manifest_path}: invalid expected_sha256 format"]

    # Boundary check BEFORE any file read, pinned strictly to manifest.project_root.
    doc_path, boundary_err = _resolve_doc_within_project_root(
        canonical_doc_raw=canonical_doc_raw,
        project_root=m_root,
        base_dir=base_dir,
    )
    if boundary_err is not None or doc_path is None:
        return 1, [f"FAIL {canonical_doc_raw}: {boundary_err}"]

    # Single read for BOTH SHA-256 and content verification.
    try:
        raw_bytes = _read_regular_file_bytes_nofollow(doc_path)
    except OSError as exc:
        return 1, [f"FAIL {doc_path}: failed to read canonical doc ({exc})"]
    actual_sha256 = sha256_bytes(raw_bytes)
    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return 1, [f"FAIL {doc_path}: canonical doc is not valid UTF-8 ({exc})"]

    doc_data: dict[str, Any]
    if doc_path.suffix.lower() == ".json":
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            return 1, [f"FAIL {doc_path}: invalid canonical JSON ({exc})"]
        if not isinstance(loaded, dict):
            return 1, [f"FAIL {doc_path}: canonical JSON must be an object"]
        doc_data = loaded
    else:
        doc_data = _parse_markdown_doc_from_text(raw_text)

    selected: dict[str, Any]
    if isinstance(doc_data.get("records"), list):
        same_key = [
            rec
            for rec in doc_data["records"]
            if isinstance(rec, dict) and rec.get("task_id") == task_id
        ]
        matching = [
            rec
            for rec in same_key
            if rec.get("project_scope", doc_data.get("project_scope")) == project_scope
        ]
        if not matching:
            if same_key:
                other_scopes = sorted(
                    {
                        str(rec.get("project_scope", doc_data.get("project_scope")))
                        for rec in same_key
                    }
                )
                return 1, [
                    f"FAIL {doc_path}: cross-project record blocked for task_id={task_id} "
                    f"(expected scope={project_scope}, found={other_scopes})"
                ]
            return 1, [f"FAIL {doc_path}: task_id={task_id} not found in canonical doc"]
        if len(matching) > 1:
            return 1, [
                f"FAIL {doc_path}: conflicting duplicate records for scope={project_scope} task_id={task_id}"
            ]
        selected = matching[0]
        actual_version = selected.get("version", doc_data.get("version"))
    else:
        doc_scope = doc_data.get("project_scope")
        if doc_scope != project_scope:
            return 1, [
                f"FAIL {doc_path}: cross-project record blocked (expected scope={project_scope}, actual={doc_scope})"
            ]
        doc_task = doc_data.get("task_id")
        if doc_task != task_id:
            return 1, [
                f"FAIL {doc_path}: task_id mismatch (expected={task_id}, actual={doc_task})"
            ]
        selected = doc_data
        actual_version = selected.get("version")

    if has_version and str(actual_version) != str(expected_version):
        return 1, [
            f"FAIL {doc_path}: version conflict (expected={expected_version}, actual={actual_version})"
        ]
    if has_sha and actual_sha256.lower() != expected_sha256.strip().lower():
        return 1, [
            f"FAIL {doc_path}: hash conflict (expected={expected_sha256.strip()}, actual={actual_sha256})"
        ]

    agreement_val = selected.get("agreement")
    preservation_val = (
        selected.get("preservation")
        if "preservation" in selected
        else selected.get("preservation_constraints")
    )
    if not _has_non_empty_content(agreement_val):
        return 1, [f"FAIL {doc_path}: empty or missing agreement content"]
    if not _has_non_empty_content(preservation_val):
        return 1, [f"FAIL {doc_path}: empty or missing preservation constraints"]

    ver_display = actual_version if actual_version is not None else "-"
    return 0, [
        f"PASS handoff: scope={project_scope} task={task_id} doc={doc_path} version={ver_display}"
    ]


def _normalize_hash_entries(
    raw: Any,
    field_name: str,
    *,
    path_key: Callable[[str], str],
    required: bool,
    allow_empty: bool,
    allow_null_sha: bool = False,
) -> dict[str, str | None]:
    if raw is None:
        if required:
            raise ValueError(f"missing required field '{field_name}'")
        return {}
    result: dict[str, str | None] = {}
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = []
        for item in raw:
            if not isinstance(item, dict) or "path" not in item or "sha256" not in item:
                raise ValueError(f"{field_name} list items must contain 'path' and 'sha256'")
            items.append((item["path"], item["sha256"]))
    else:
        raise ValueError(f"{field_name} must be an object or list")

    if not items and not allow_empty:
        raise ValueError(f"{field_name} must not be empty")

    for rel, digest in items:
        if not isinstance(rel, str) or not rel.strip():
            raise ValueError(f"{field_name} path must be a non-empty string")
        canon = path_key(rel)
        if canon in result:
            raise ValueError(f"duplicate equivalent path in {field_name}: {rel!r} -> {canon!r}")
        if digest is None:
            if not allow_null_sha:
                raise ValueError(f"{field_name}[{canon!r}] sha256 must be a 64-char hex string")
            result[canon] = None
        elif isinstance(digest, str) and SHA256_RE.match(digest.strip()):
            result[canon] = digest.strip().lower()
        else:
            raise ValueError(f"{field_name}[{canon!r}] has invalid sha256")
    return result


def _normalize_approved_actions(raw: Any, path_key: Callable[[str], str]) -> dict[str, str]:
    """Parse concrete approved_changes objects: [{"path": "...", "action": "modify"}]."""
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise ValueError("approved_changes must be a list")
    approved: dict[str, str] = {}
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError(
                "approved_changes entries must be concrete objects with 'path' and 'action' (bare paths rejected)"
            )
        rel = item.get("path")
        action = item.get("action")
        if not isinstance(rel, str) or not rel.strip():
            raise ValueError("approved_changes entry missing non-empty 'path'")
        canon = path_key(rel)
        if canon in seen:
            raise ValueError(f"duplicate equivalent path in approved_changes: {rel!r} -> {canon!r}")
        seen.add(canon)
        if not isinstance(action, str) or action not in VALID_APPROVED_ACTIONS:
            raise ValueError(
                f"approved_changes[{canon!r}] has unsupported or missing action {action!r} "
                f"(allowed: {sorted(VALID_APPROVED_ACTIONS)})"
            )
        if "approved" in item and item["approved"] is not True:
            continue
        approved[canon] = action
    return approved


def _normalize_apply_list(
    apply_paths: list[str] | tuple[str, ...] | None,
    apply_list_path: Path | None,
    path_key: Callable[[str], str],
) -> list[str]:
    if apply_paths is None and apply_list_path is None:
        raise ValueError("actual apply list is required (--apply-path or --apply-list)")
    raw_items: list[Any] = []
    if apply_list_path is not None:
        if not apply_list_path.is_file():
            raise ValueError(f"apply list file missing: {apply_list_path}")
        loaded = json.loads(apply_list_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict) and isinstance(loaded.get("apply_paths"), list):
            raw_items.extend(loaded["apply_paths"])
        elif isinstance(loaded, list):
            raw_items.extend(loaded)
        else:
            raise ValueError("apply list JSON must be a list of relative paths or {'apply_paths': [...]}")
    if apply_paths is not None:
        raw_items.extend(apply_paths)
    if not raw_items:
        raise ValueError("actual apply list must not be empty")

    canonical_list: list[str] = []
    seen: set[str] = set()
    for rel in raw_items:
        if not isinstance(rel, str) or not rel.strip():
            raise ValueError("apply list entries must be non-empty relative path strings")
        canon = path_key(rel)
        if canon in seen:
            raise ValueError(f"duplicate equivalent path in apply list: {rel!r} -> {canon!r}")
        seen.add(canon)
        canonical_list.append(canon)
    return sorted(canonical_list)


def run_check_protected(
    manifest_path: Path,
    workdir: Path,
    original_dir: Path | None,
    apply_paths: list[str] | tuple[str, ...] | None = None,
    apply_list_path: Path | None = None,
) -> tuple[int, list[str]]:
    if not manifest_path.is_file():
        return 1, [f"FAIL {manifest_path}: protected manifest missing"]
    if not workdir.is_dir():
        return 1, [f"FAIL {workdir}: workdir does not exist"]
    if original_dir is None:
        return 1, [f"FAIL {manifest_path}: --original-dir is required for pre-apply check"]
    if not original_dir.is_dir():
        return 1, [f"FAIL {original_dir}: original dir does not exist"]
    if workdir.samefile(original_dir):
        return 1, [f"FAIL {workdir}: --workdir and --original-dir must be distinct directories"]

    work_root = workdir.resolve()
    orig_root = original_dir.resolve()
    aliases = {}

    def path_key(rel: str) -> str:
        # Inspect each spelling before normalization, including approvals and list-only paths.
        parts = _validate_rel_parts(rel)
        identities = []
        for root in (orig_root, work_root):
            parent, err = _check_parent_dirs_no_symlinks(root, parts[:-1])
            if err == "missing_parent":
                continue
            if err:
                raise ValueError(f"{rel}: {err}")
            assert parent is not None
            try:
                st = os.lstat(parent / parts[-1])
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(st.st_mode):
                raise ValueError(f"{rel}: symlink replacement detected")
            identities.append((root, st.st_dev, st.st_ino))

        # Let the filesystems decide equivalence. Never merge aliases that disagree
        # between the original and the copy, or fold distinct case-sensitive files.
        key = posixpath.normpath("/".join(parts))
        for identity in identities:
            key, previous = aliases.setdefault(identity, (key, identities))
            if previous != identities:
                raise ValueError(f"{rel}: inconsistent path alias across original and workdir")
        return key

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest must be a JSON object")
        protected_paths = _normalize_hash_entries(
            manifest.get("protected_paths"),
            "protected_paths",
            path_key=path_key,
            required=True,
            allow_empty=False,
            allow_null_sha=False,
        )
        apply_targets = _normalize_hash_entries(
            manifest.get("apply_targets"),
            "apply_targets",
            path_key=path_key,
            required=True,
            allow_empty=False,
            allow_null_sha=True,
        )
        uncommitted_baseline = _normalize_hash_entries(
            manifest.get("uncommitted_baseline"),
            "uncommitted_baseline",
            path_key=path_key,
            required=True,
            allow_empty=True,
            allow_null_sha=False,
        )
        approved_actions = _normalize_approved_actions(manifest.get("approved_changes"), path_key)
        actual_apply_paths = _normalize_apply_list(apply_paths, apply_list_path, path_key)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return 1, [f"FAIL {manifest_path}: invalid manifest or apply list ({exc})"]

    actual_apply_set = set(actual_apply_paths)
    failures: list[str] = []

    # Reject either set difference before reading any baseline or worktree content.
    for rel_path in actual_apply_paths:
        if rel_path in protected_paths and approved_actions.get(rel_path) != "modify":
            failures.append(f"FAIL {rel_path}: unapproved protected path cannot be listed in apply list")
        if rel_path not in apply_targets:
            failures.append(f"FAIL {rel_path}: actual apply path missing from apply_targets baseline")
    for rel_path in apply_targets:
        if rel_path in protected_paths and approved_actions.get(rel_path) != "modify":
            failures.append(f"FAIL {rel_path}: unapproved protected path cannot be listed in apply_targets")
        if rel_path not in actual_apply_set:
            failures.append(f"FAIL {rel_path}: declared apply_target missing from apply list")
    if failures:
        return 1, failures

    # 1. Verify protected paths in workdir (including concrete approved modify actions).
    for rel_path, expected_sha in protected_paths.items():
        assert expected_sha is not None
        action = approved_actions.get(rel_path)
        target, err = _inspect_regular_relpath(work_root, rel_path)
        if action == "modify":
            if err == "missing":
                failures.append(f"FAIL {rel_path}: approved modify target deleted or moved")
            elif err is not None:
                failures.append(f"FAIL {rel_path}: approved modify target path/type violation ({err})")
            else:
                assert target is not None
                try:
                    actual_sha = sha256_regular_file(target)
                except OSError as exc:
                    failures.append(f"FAIL {rel_path}: approved modify target read error ({exc})")
                else:
                    if actual_sha != expected_sha and rel_path not in apply_targets:
                        failures.append(f"FAIL {rel_path}: approved modified path missing from apply_targets")
            continue

        # Unapproved protected path: must remain intact regular file with identical hash and no symlink components.
        if err == "missing":
            failures.append(f"FAIL {rel_path}: protected file deleted or moved without approval")
        elif err is not None:
            failures.append(f"FAIL {rel_path}: protected path violation ({err})")
        else:
            assert target is not None
            try:
                actual_sha = sha256_regular_file(target)
            except OSError as exc:
                failures.append(f"FAIL {rel_path}: protected path read error ({exc})")
            else:
                if actual_sha != expected_sha:
                    failures.append(f"FAIL {rel_path}: protected file modified without approval")

    # 2. Check the remaining apply targets for path/type violations.
    for rel_path in apply_targets:
        if rel_path in protected_paths:
            continue
        _, err = _inspect_regular_relpath(work_root, rel_path)
        if err is not None and err != "missing":
            failures.append(f"FAIL {rel_path}: apply target path/type violation in workdir ({err})")

    # 3. Verify user uncommitted baseline in workdir (lstat + hash).
    for rel_path, expected_sha in uncommitted_baseline.items():
        assert expected_sha is not None
        if approved_actions.get(rel_path) == "modify":
            target, err = _inspect_regular_relpath(work_root, rel_path)
            if err == "missing":
                failures.append(f"FAIL {rel_path}: approved modify target deleted or moved")
            elif err is not None:
                failures.append(f"FAIL {rel_path}: approved modify target path/type violation ({err})")
            else:
                assert target is not None
                try:
                    actual_sha = sha256_regular_file(target)
                except OSError as exc:
                    failures.append(f"FAIL {rel_path}: approved modify target read error ({exc})")
                else:
                    if actual_sha != expected_sha and rel_path not in apply_targets:
                        failures.append(f"FAIL {rel_path}: approved modified path missing from apply_targets")
            continue
        target, err = _inspect_regular_relpath(work_root, rel_path)
        if err == "missing":
            failures.append(f"FAIL {rel_path}: user uncommitted baseline missing")
        elif err is not None:
            failures.append(f"FAIL {rel_path}: user uncommitted baseline path/type violation ({err})")
        else:
            assert target is not None
            try:
                actual_sha = sha256_regular_file(target)
            except OSError as exc:
                failures.append(f"FAIL {rel_path}: user uncommitted baseline read error ({exc})")
            else:
                if actual_sha != expected_sha:
                    failures.append(f"FAIL {rel_path}: user uncommitted baseline altered")

    # 4. Verify original_dir starting state for ALL protected_paths, apply_targets, and uncommitted_baseline.
    combined_original: dict[str, str | None] = {}
    for source_name, mapping in (
        ("protected_paths", protected_paths),
        ("apply_targets", apply_targets),
        ("uncommitted_baseline", uncommitted_baseline),
    ):
        for rel_path, expected_sha in mapping.items():
            if rel_path in combined_original and combined_original[rel_path] != expected_sha:
                failures.append(
                    f"FAIL {rel_path}: conflicting baseline sha256 in manifest ({source_name})"
                )
            else:
                combined_original[rel_path] = expected_sha

    for rel_path, expected_sha in combined_original.items():
        if expected_sha is None:
            absent_err = _inspect_absent_relpath(orig_root, rel_path)
            if absent_err is not None:
                failures.append(f"FAIL {rel_path}: {absent_err}")
            continue
        orig_target, err = _inspect_regular_relpath(orig_root, rel_path)
        if err == "missing":
            failures.append(
                f"FAIL {rel_path}: concurrent original change detected (file missing)"
            )
        elif err is not None:
            failures.append(
                f"FAIL {rel_path}: concurrent original path/type change detected ({err})"
            )
        else:
            assert orig_target is not None
            try:
                actual_sha = sha256_regular_file(orig_target)
            except OSError as exc:
                failures.append(f"FAIL {rel_path}: original read error ({exc})")
            else:
                if actual_sha != expected_sha:
                    failures.append(
                        f"FAIL {rel_path}: concurrent original change detected (hash mismatch)"
                    )

    if failures:
        return 1, failures
    approved_count = len(set(protected_paths) & set(approved_actions))
    verified_apply = ",".join(actual_apply_paths)
    return 0, [
        f"PASS protected: {len(protected_paths)} protected ({approved_count} approved), "
        f"apply=[{verified_apply}], {len(uncommitted_baseline)} uncommitted baseline intact"
    ]


def _collect_skill_files(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    if not root.is_dir():
        return files
    for current_root, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for fname in filenames:
            if fname.endswith(".pyc"):
                continue
            fpath = Path(current_root) / fname
            if fpath.is_file():
                files[fpath.relative_to(root).as_posix()] = fpath
    return files


def _find_literal_hits(path: Path, literal: str) -> tuple[bool, list[int]]:
    if not path.is_file():
        return False, []
    text = path.read_text(encoding="utf-8", errors="replace")
    fields, body, body_start = parse_frontmatter(text)
    in_desc = literal.lower() in fields.get("description", "").lower()
    body_lines: list[int] = []
    for offset, line in enumerate(body.splitlines()):
        if literal.lower() in line.lower():
            body_lines.append(body_start + offset)
    return in_desc, body_lines


def run_check_local_diag(
    skill_dir: Path,
    agents_dir: Path,
    codex_agents_dir: Path,
    report_only: bool = False,
) -> tuple[int, list[str]]:
    lines: list[str] = []
    issues = 0
    canonical_dir = skill_dir.resolve()
    local_skill = agents_dir / "intent-alignment"

    if not os.path.lexists(local_skill):
        issues += 1
        lines.append(f"DRIFT {local_skill}: missing")
    else:
        if local_skill.is_symlink():
            target = os.readlink(local_skill)
            resolved = local_skill.resolve() if local_skill.exists() else None
            if resolved == canonical_dir:
                lines.append(f"OK {local_skill}: symlink -> {target} (matches canonical)")
            else:
                issues += 1
                lines.append(f"DRIFT {local_skill}: symlink -> {target} (canonical={canonical_dir})")
        else:
            lines.append(f"INFO {local_skill}: regular directory (copy, not symlink)")
            issues += 1

        canonical_files = _collect_skill_files(canonical_dir)
        local_files = _collect_skill_files(local_skill)
        missing_files = sorted(set(canonical_files) - set(local_files))
        extra_files = sorted(set(local_files) - set(canonical_files))
        diff_files: list[str] = []
        for rel in sorted(set(canonical_files) & set(local_files)):
            c_bytes = canonical_files[rel].read_bytes()
            l_bytes = local_files[rel].read_bytes()
            if c_bytes != l_bytes:
                delta = len(l_bytes) - len(c_bytes)
                diff_files.append(f"{rel}(canon={len(c_bytes)}B,local={len(l_bytes)}B,delta={delta:+d}B)")
        if missing_files or extra_files or diff_files:
            issues += 1
            parts: list[str] = []
            if missing_files:
                parts.append(f"missing={missing_files}")
            if extra_files:
                parts.append(f"extra={extra_files}")
            if diff_files:
                parts.append(f"diffs={diff_files}")
            lines.append(f"DRIFT {local_skill}: " + "; ".join(parts))
        else:
            lines.append(f"OK {local_skill}: byte_diffs=0")

    for role_name in ROLE_FILES:
        canon_role = canonical_dir / "agents" / role_name
        local_role = codex_agents_dir / role_name
        if not os.path.lexists(local_role):
            issues += 1
            lines.append(f"DRIFT {local_role}: missing")
            continue
        kind = f"symlink -> {os.readlink(local_role)}" if local_role.is_symlink() else "copy (regular file)"
        if not local_role.is_file():
            issues += 1
            lines.append(f"DRIFT {local_role}: broken {kind}")
            continue
        c_bytes = canon_role.read_bytes()
        l_bytes = local_role.read_bytes()
        if c_bytes == l_bytes and local_role.is_symlink() and local_role.resolve() == canon_role:
            lines.append(f"OK {local_role}: {kind} (same)")
        elif c_bytes == l_bytes:
            issues += 1
            lines.append(f"DRIFT {local_role}: {kind} (byte_diffs=0, not linked to canonical)")
        else:
            issues += 1
            delta = len(l_bytes) - len(c_bytes)
            lines.append(
                f"DRIFT {local_role}: {kind} (canon={len(c_bytes)}B,local={len(l_bytes)}B,delta={delta:+d}B)"
            )

    interview_md = agents_dir / "interview-me" / "SKILL.md"
    grill_md = agents_dir / "grill-me" / "SKILL.md"
    iv_desc, iv_body = _find_literal_hits(interview_md, "grill me")
    gr_desc, gr_body = _find_literal_hits(grill_md, "grill me")
    iv_hit = iv_desc or bool(iv_body)
    gr_hit = gr_desc or bool(gr_body)
    if iv_hit and gr_hit:
        issues += 1
        lines.append(
            f'COLLISION "grill me": {interview_md} (desc={iv_desc}, body_lines={iv_body}) '
            f'<-> {grill_md} (desc={gr_desc}, body_lines={gr_body})'
        )
    else:
        lines.append(
            f'OK literal "grill me": interview-me={iv_hit}, grill-me={gr_hit}'
        )

    if issues == 0:
        lines.append("PASS local-diag: no drift or literal collisions")
        return 0, lines
    lines.append(f"DIAG local-diag: {issues} issue(s) found")
    return (0 if report_only else 1), lines


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic read-only contract, handoff (B1), protection (B2), and local diagnostic checker.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-contracts", action="store_true", help="Verify SKILL.md caps, required files, and installer consistency.")
    mode.add_argument("--check-handoff", metavar="MANIFEST", help="Verify B1 canonical agreement handoff manifest.")
    mode.add_argument("--check-protected", metavar="MANIFEST", help="Verify B2 protected paths, apply targets, and uncommitted baseline.")
    mode.add_argument("--check-local-diag", action="store_true", help="Optional read-only diagnostic for local drift and literal collisions.")

    parser.add_argument("--skill-dir", type=Path, default=None, help="Path to skills/intent-alignment (default: auto).")
    parser.add_argument("--mode", dest="contract_mode", choices=("repo", "standalone"), default=None, help="Contract check mode: repo (require installers) or standalone (installed skill copy).")
    parser.add_argument("--repo-root", type=Path, default=None, help="Repo root for --check-contracts --mode repo.")
    parser.add_argument("--max-bytes", type=int, default=MAX_SKILL_BYTES)
    parser.add_argument("--max-description-chars", type=int, default=MAX_DESCRIPTION_CHARS)
    parser.add_argument("--project-root", type=Path, default=None, help="Approved project root boundary for --check-handoff.")
    parser.add_argument("--base-dir", type=Path, default=None, help="Optional base directory inside project_root for relative canonical_doc.")
    parser.add_argument("--workdir", type=Path, default=None, help="Isolated working copy directory for --check-protected.")
    parser.add_argument("--original-dir", type=Path, default=None, help="Original directory for --check-protected (required, must differ from --workdir).")
    parser.add_argument("--apply-path", action="append", default=None, help="Actual relative path planned for apply (repeatable; use with --check-protected).")
    parser.add_argument("--apply-list", type=Path, default=None, help="JSON file listing actual relative paths planned for apply (use with --check-protected).")
    parser.add_argument("--agents-dir", type=Path, default=Path.home() / ".agents" / "skills", help="Local skills directory for --check-local-diag.")
    parser.add_argument("--codex-agents-dir", type=Path, default=Path.home() / ".codex" / "agents", help="Local Codex agents directory for --check-local-diag.")
    parser.add_argument("--report-only", action="store_true", help="Exit 0 in --check-local-diag even when issues are reported.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    skill_dir = (args.skill_dir or Path(__file__).resolve().parents[1]).resolve()

    if args.check_contracts:
        code, lines = run_check_contracts(
            skill_dir=skill_dir,
            repo_root=args.repo_root,
            mode=args.contract_mode,
            max_bytes=args.max_bytes,
            max_desc_chars=args.max_description_chars,
        )
    elif args.check_handoff:
        code, lines = run_check_handoff(
            manifest_path=Path(args.check_handoff),
            project_root=args.project_root,
            base_dir=args.base_dir,
        )
    elif args.check_protected:
        if args.workdir is None:
            parser.error("--check-protected requires --workdir")
        if args.original_dir is None:
            parser.error("--check-protected requires --original-dir")
        if args.apply_path is None and args.apply_list is None:
            parser.error("--check-protected requires --apply-path or --apply-list")
        code, lines = run_check_protected(
            manifest_path=Path(args.check_protected),
            workdir=args.workdir,
            original_dir=args.original_dir,
            apply_paths=args.apply_path,
            apply_list_path=args.apply_list,
        )
    else:
        code, lines = run_check_local_diag(
            skill_dir=skill_dir,
            agents_dir=args.agents_dir,
            codex_agents_dir=args.codex_agents_dir,
            report_only=args.report_only,
        )

    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
