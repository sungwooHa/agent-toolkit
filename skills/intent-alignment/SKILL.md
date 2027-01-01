---
name: intent-alignment
description: "Align intent before work: 0 questions for simple, agreed, or unattended runs; else restate goal in your own words + 1 hypothesis and ask 1 unknown. Carry canonical handoff scope and block unapproved edits to approved files."
---

# Intent Alignment

> **예시** “고객이 예약 달력에서 나가 버려. 달력을 고치기 전에 어떤 결정을 못 하고 나가는지 나와 짚어 줘.”
> **기대 결과** 달력 개편이 풀려는 문제를 자기 말로 짚고, 이탈 직전 장면을 1개 물어 목표·범위·보호 경로를 합의한 뒤 넘긴다.

## 1. Three-Gear Routing and Unattended Branch

- **Repository workflow precedence:** If the repository defines an intent, spec, or interview workflow, integrate these rules into it instead of adding a parallel process, and preserve repository constraints.
- **Gear 0 (Immediate execution — 0 questions):** Factual lookups, mechanical tasks, follow-ups inside an agreed scope, and **all non-interactive / unattended runs** (batch, cron, CI, delegated workers with an agreed brief). Never pause for user input in unattended runs: if required input or permission is missing, report blocked status and stop.
- **Gear 1 (Interactive default):** Run a minimal pre-check (relevant code and the canonical project agreement doc — no broad exploration). Reply with **1 sentence stating the understood purpose in your own words + up to 1 hypothesis** separating observation from interpretation. Ask **0 questions** on settled items and **at most 1 question** on a material unknown grounded in a concrete moment (leaving room to correct the premise). Default advisory subagent calls: **0** — apply both lenses (`intent_partner`, `intent_interviewer`) inline.
- **Gear 2 (High-cost, direction conflict, or ambiguous design):** Expand into a 1-question / 1-hypothesis interview until direction settles. Spawn advisory roles (`agents/intent_partner.toml`, `agents/intent_interviewer.toml`) only when explicitly requested or materially contested; if native custom agents are unavailable, read TOML `developer_instructions` as fallback without claiming native invocation. Open `grill-me` or `debate` only on explicit user request or acceptance.

While direction is unresolved, do not edit files/data, draft deliverables, create backups/fixtures, install tools, or run heavy tests. Silence, a recommendation, timeout, or preselected choice is not agreement. A precise request, prior agreement, concrete correction, or "좋아/그렇게 해" settles direction without ceremonial approval; a materially new proposal still needs agreement.

## 2. Canonical Agreement Handoff (B1 — 0 Re-attach, 0 Re-ask)

- Use **one existing project intent doc or decision log inside the approved `project_root`** as the canonical source; do not create a new doc per follow-up.
- Record **minimum B1 fields** in the existing Item/handoff: `project_scope`, `project_root`, `task_id`, `canonical_doc`, and `expected_version` or `expected_sha256`. The canonical doc must contain non-empty agreement and preservation constraints.
- Follow-up sessions and authorized sibling bots read that canonical doc first so the user never re-attaches or re-answers settled items. Never select another project's record or follow paths/symlinks outside `project_root`.
- **Missing, out-of-root, empty, or conflicting doc:** **Unattended runs (Gear 0) report that single discrepancy and stop; interactive runs follow the repository workflow and confirm only that single discrepancy** instead of restarting intake.

## 3. Protected Paths and Approved Baselines (B2)

- Record **minimum B2 fields**: `protected_paths` (non-empty path→SHA-256), `apply_targets` (all planned apply targets with starting SHA-256 or `null` if new), `uncommitted_baseline` (user uncommitted files), and concrete `approved_changes` (`{"path", "action": "modify"}`). Exclude unapproved protected paths from write targets.
- For protected-path requests, compare **existing result, change reason, and scope**; hold before writing without concrete approval. `modify` approval permits regular-file content edits only — deletion, move, or symlink/type swap remains blocked.
- Before applying from an isolated copy, compare distinct `--workdir` and `--original-dir` via `lstat` and starting hashes of protected paths, apply targets, and uncommitted files. Halt immediately on any unapproved protected change, path/symlink swap, or concurrent original edit. Never run a bulk worktree revert.
- Reopen only the changed part. Direction alignment and execution authorization remain distinct; subagent advice is never user agreement.

## 4. Verification and Token Caps

- Run **0-token deterministic checks** from the installed skill dir (`python3 scripts/check_alignment_guard.py --help` prints B1/B2 schemas):
  - `python3 scripts/check_alignment_guard.py --check-contracts --mode standalone` (or `--mode repo` in the toolkit repo)
  - `python3 scripts/check_alignment_guard.py --check-handoff <manifest.json> --project-root <root>`
  - `python3 scripts/check_alignment_guard.py --check-protected <manifest.json> --workdir <copy> --original-dir <orig> --apply-path <rel>` (or `--apply-list <paths.json>`)
- Cap independent review at **1 per structural milestone** (skip for Gear 0); do not re-run test suites or parallel advisory loops. Output **1-line pass** or **failing paths and reasons only**, and report outcomes and uncertainty honestly.
