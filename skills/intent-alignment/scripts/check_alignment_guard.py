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
import re
import sys
from typing import Any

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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def detect_repo_root(skill_dir: Path) -> Path | None:
    if skill_dir.parent.name == "skills":
        candidate = skill_dir.parents[1]
        if (candidate / "scripts" / "install-skill.py").is_file() and (
            candidate / "integrations" / "orca" / "install-skill.sh"
        ).is_file():
            return candidate
    return None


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
    repo_root: Path | None,
    max_bytes: int = MAX_SKILL_BYTES,
    max_desc_chars: int = MAX_DESCRIPTION_CHARS,
) -> tuple[int, list[str]]:
    failures: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    size_bytes = 0
    desc_chars = 0

    if not skill_md.is_file():
        failures.append(f"FAIL {skill_md}: missing SKILL.md")
    else:
        raw_bytes = skill_md.read_bytes()
        size_bytes = len(raw_bytes)
        if size_bytes > max_bytes:
            failures.append(
                f"FAIL {skill_md}: size {size_bytes}B exceeds limit {max_bytes}B"
            )
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            failures.append(f"FAIL {skill_md}: invalid UTF-8 ({exc})")
            text = ""
        if text:
            fields, _, _ = parse_frontmatter(text)
            if fields.get("name") != "intent-alignment":
                failures.append(
                    f"FAIL {skill_md}: frontmatter name must be 'intent-alignment' (got {fields.get('name')!r})"
                )
            desc = fields.get("description", "")
            desc_chars = len(desc)
            if not desc:
                failures.append(f"FAIL {skill_md}: missing frontmatter description")
            elif desc_chars > max_desc_chars:
                failures.append(
                    f"FAIL {skill_md}: description length {desc_chars} chars exceeds limit {max_desc_chars}"
                )

    for rel in REQUIRED_RUNTIME_FILES:
        path = skill_dir / rel
        if not path.is_file():
            failures.append(f"FAIL {path}: required skill file missing")

    mode_label = "standalone"
    if repo_root is not None:
        mode_label = "repo"
        installer_py = repo_root / "scripts" / "install-skill.py"
        installer_sh = repo_root / "integrations" / "orca" / "install-skill.sh"
        if not installer_py.is_file():
            failures.append(f"FAIL {installer_py}: installer script missing")
        else:
            try:
                supported = parse_supported_from_installer(installer_py)
            except (SyntaxError, ValueError) as exc:
                failures.append(f"FAIL {installer_py}: failed to parse SUPPORTED ({exc})")
                supported = {}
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
            f"PASS contracts: SKILL.md {size_bytes}B/{max_bytes}B, description {desc_chars}c/{max_desc_chars}c ({mode_label})"
        ],
    )


def _parse_markdown_doc(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    fields, _, _ = parse_frontmatter(text)
    if fields:
        return dict(fields)
    parsed: dict[str, Any] = {}
    for line in text.splitlines():
        match = re.match(r"^\s*([a-zA-Z0-9_-]+)\s*:\s*(.+?)\s*$", line)
        if match and match.group(1) not in parsed:
            parsed[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return parsed


def run_check_handoff(manifest_path: Path, base_dir: Path | None = None) -> tuple[int, list[str]]:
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

    root = base_dir if base_dir is not None else manifest_path.parent
    doc_path = Path(canonical_doc_raw)
    if not doc_path.is_absolute():
        doc_path = (root / doc_path).resolve()

    if not doc_path.is_file():
        return 1, [f"FAIL {doc_path}: canonical doc missing"]

    actual_sha256 = sha256_file(doc_path)
    expected_sha256 = manifest.get("expected_sha256")
    expected_version = manifest.get("expected_version")

    doc_data: dict[str, Any]
    raw_text = doc_path.read_text(encoding="utf-8")
    if doc_path.suffix.lower() == ".json":
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            return 1, [f"FAIL {doc_path}: invalid canonical JSON ({exc})"]
        if not isinstance(loaded, dict):
            return 1, [f"FAIL {doc_path}: canonical JSON must be an object"]
        doc_data = loaded
    else:
        doc_data = _parse_markdown_doc(doc_path)

    selected: dict[str, Any] | None = None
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

    if expected_version is not None and str(actual_version) != str(expected_version):
        return 1, [
            f"FAIL {doc_path}: version conflict (expected={expected_version}, actual={actual_version})"
        ]
    if expected_sha256 is not None and actual_sha256.lower() != str(expected_sha256).lower():
        return 1, [
            f"FAIL {doc_path}: hash conflict (expected={expected_sha256}, actual={actual_sha256})"
        ]

    ver_display = actual_version if actual_version is not None else "-"
    return 0, [
        f"PASS handoff: scope={project_scope} task={task_id} doc={doc_path} version={ver_display}"
    ]


def _normalize_hash_entries(raw: Any, field_name: str) -> dict[str, str]:
    if raw is None:
        return {}
    result: dict[str, str] = {}
    if isinstance(raw, dict):
        for rel, digest in raw.items():
            if not isinstance(rel, str) or not isinstance(digest, str):
                raise ValueError(f"{field_name} entries must map path strings to sha256 strings")
            result[rel] = digest.lower()
        return result
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict) or "path" not in item or "sha256" not in item:
                raise ValueError(f"{field_name} list items must contain 'path' and 'sha256'")
            result[str(item["path"])] = str(item["sha256"]).lower()
        return result
    raise ValueError(f"{field_name} must be an object or list")


def _normalize_approved(raw: Any) -> set[str]:
    if raw is None:
        return set()
    if not isinstance(raw, list):
        raise ValueError("approved_changes must be a list")
    approved: set[str] = set()
    for item in raw:
        if isinstance(item, str):
            approved.add(item)
        elif isinstance(item, dict) and item.get("path"):
            if item.get("approved", True) is True:
                approved.add(str(item["path"]))
        else:
            raise ValueError("approved_changes entries must be path strings or objects with 'path'")
    return approved


def _safe_resolve_rel(root: Path, rel_path: str) -> Path:
    rel = Path(rel_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"unsafe relative path: {rel_path}")
    resolved_root = root.resolve()
    candidate = (resolved_root / rel).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"path escapes root: {rel_path}") from exc
    return candidate


def _index_workdir_hashes(workdir: Path) -> dict[str, list[str]]:
    by_hash: dict[str, list[str]] = {}
    resolved_root = workdir.resolve()
    for current_root, _, filenames in os.walk(resolved_root):
        for fname in filenames:
            fpath = Path(current_root) / fname
            if fpath.is_symlink() or not fpath.is_file():
                continue
            rel = fpath.relative_to(resolved_root).as_posix()
            by_hash.setdefault(sha256_file(fpath), []).append(rel)
    return by_hash


def run_check_protected(
    manifest_path: Path,
    workdir: Path,
    original_dir: Path | None = None,
) -> tuple[int, list[str]]:
    if not manifest_path.is_file():
        return 1, [f"FAIL {manifest_path}: protected manifest missing"]
    if not workdir.is_dir():
        return 1, [f"FAIL {workdir}: workdir does not exist"]
    if original_dir is not None and not original_dir.is_dir():
        return 1, [f"FAIL {original_dir}: original dir does not exist"]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest must be a JSON object")
        protected_paths = _normalize_hash_entries(manifest.get("protected_paths"), "protected_paths")
        approved_changes = _normalize_approved(manifest.get("approved_changes"))
        uncommitted_baseline = _normalize_hash_entries(
            manifest.get("uncommitted_baseline"), "uncommitted_baseline"
        )
        original_baseline = _normalize_hash_entries(
            manifest.get("original_baseline"), "original_baseline"
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return 1, [f"FAIL {manifest_path}: invalid manifest ({exc})"]

    failures: list[str] = []
    workdir_hash_index: dict[str, list[str]] | None = None

    for rel_path, expected_sha in protected_paths.items():
        if rel_path in approved_changes:
            continue
        try:
            target = _safe_resolve_rel(workdir, rel_path)
        except ValueError as exc:
            failures.append(f"FAIL {rel_path}: {exc}")
            continue
        if not target.is_file():
            if workdir_hash_index is None:
                workdir_hash_index = _index_workdir_hashes(workdir)
            moved_to = [p for p in workdir_hash_index.get(expected_sha, []) if p != rel_path]
            if moved_to:
                failures.append(
                    f"FAIL {rel_path}: protected file renamed without approval (found at {', '.join(sorted(moved_to))})"
                )
            else:
                failures.append(f"FAIL {rel_path}: protected file deleted without approval")
        else:
            actual_sha = sha256_file(target)
            if actual_sha != expected_sha:
                failures.append(f"FAIL {rel_path}: protected file modified without approval")

    for rel_path, expected_sha in uncommitted_baseline.items():
        if rel_path in approved_changes:
            continue
        try:
            target = _safe_resolve_rel(workdir, rel_path)
        except ValueError as exc:
            failures.append(f"FAIL {rel_path}: {exc}")
            continue
        if not target.is_file():
            failures.append(f"FAIL {rel_path}: user uncommitted baseline missing")
        elif sha256_file(target) != expected_sha:
            failures.append(f"FAIL {rel_path}: user uncommitted baseline altered")

    if original_dir is not None:
        combined_original: dict[str, str] = {}
        combined_original.update(protected_paths)
        combined_original.update(uncommitted_baseline)
        combined_original.update(original_baseline)
        for rel_path, expected_sha in combined_original.items():
            try:
                orig_target = _safe_resolve_rel(original_dir, rel_path)
            except ValueError as exc:
                failures.append(f"FAIL {rel_path}: {exc}")
                continue
            if not orig_target.is_file():
                failures.append(
                    f"FAIL {rel_path}: concurrent original change detected (file missing)"
                )
            elif sha256_file(orig_target) != expected_sha:
                failures.append(
                    f"FAIL {rel_path}: concurrent original change detected (hash mismatch)"
                )

    if failures:
        return 1, failures
    approved_count = len(set(protected_paths) & approved_changes)
    return 0, [
        f"PASS protected: {len(protected_paths)} protected ({approved_count} approved), "
        f"{len(uncommitted_baseline)} uncommitted baseline intact"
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
        description="Deterministic read-only contract, handoff (B1), protection (B2), and local diagnostic checker."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-contracts", action="store_true", help="Verify SKILL.md caps, required files, and installer consistency.")
    mode.add_argument("--check-handoff", metavar="MANIFEST", help="Verify B1 canonical agreement handoff manifest.")
    mode.add_argument("--check-protected", metavar="MANIFEST", help="Verify B2 protected paths and uncommitted baseline.")
    mode.add_argument("--check-local-diag", action="store_true", help="Optional read-only diagnostic for local drift and literal collisions.")

    parser.add_argument("--skill-dir", type=Path, default=None, help="Path to skills/intent-alignment (default: auto).")
    parser.add_argument("--repo-root", type=Path, default=None, help="Optional repo root for installer consistency checks.")
    parser.add_argument("--max-bytes", type=int, default=MAX_SKILL_BYTES)
    parser.add_argument("--max-description-chars", type=int, default=MAX_DESCRIPTION_CHARS)
    parser.add_argument("--base-dir", type=Path, default=None, help="Base directory for relative canonical_doc in --check-handoff.")
    parser.add_argument("--workdir", type=Path, default=None, help="Target working directory for --check-protected.")
    parser.add_argument("--original-dir", type=Path, default=None, help="Optional original directory for concurrent-edit detection in --check-protected.")
    parser.add_argument("--agents-dir", type=Path, default=Path.home() / ".agents" / "skills", help="Local skills directory for --check-local-diag.")
    parser.add_argument("--codex-agents-dir", type=Path, default=Path.home() / ".codex" / "agents", help="Local Codex agents directory for --check-local-diag.")
    parser.add_argument("--report-only", action="store_true", help="Exit 0 in --check-local-diag even when issues are reported.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    skill_dir = (args.skill_dir or Path(__file__).resolve().parents[1]).resolve()

    if args.check_contracts:
        repo_root = args.repo_root.resolve() if args.repo_root else detect_repo_root(skill_dir)
        code, lines = run_check_contracts(
            skill_dir=skill_dir,
            repo_root=repo_root,
            max_bytes=args.max_bytes,
            max_desc_chars=args.max_description_chars,
        )
    elif args.check_handoff:
        code, lines = run_check_handoff(
            manifest_path=Path(args.check_handoff),
            base_dir=args.base_dir,
        )
    elif args.check_protected:
        if args.workdir is None:
            parser.error("--check-protected requires --workdir")
        code, lines = run_check_protected(
            manifest_path=Path(args.check_protected),
            workdir=args.workdir,
            original_dir=args.original_dir,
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
