---
name: intent-alignment
description: "Align intent before work: 0 questions for simple, agreed, or unattended runs; else restate goal in your own words + 1 hypothesis and ask 1 unknown. Carry canonical handoff scope and block unapproved edits to approved files."
---

# Intent Alignment

> **예시** “고객이 예약 달력에서 나가 버려. 달력을 고치기 전에 어떤 결정을 못 하고 나가는지 나와 짚어 줘.”
> **기대 결과** 달력 개편이 풀려는 문제를 자기 말로 짚고, 이탈 직전 장면을 1개 물어 목표·범위·보호 경로를 합의한 뒤 넘긴다.

## 1. Three-Gear Routing and Unattended Branch

- **Gear 0 (Immediate execution — 0 questions):** Straightforward factual lookups, mechanical tasks, follow-ups inside an agreed scope, and **all non-interactive / unattended runs** (batch, cron, CI, or delegated workers given an agreed brief). Never pause for user input in unattended runs: if required input or permission is missing, report blocked/held status and stop.
- **Gear 1 (Interactive default):** Run a minimal pre-check of current state (relevant code and the canonical project agreement doc — never broad exploration). Reply with **1 sentence stating the understood purpose in your own words + up to 1 hypothesis** separating observation from interpretation. Ask **0 questions** on already decided items and **at most 1 question** on a material unresolved decision grounded in a concrete moment (leaving room to correct the premise). Default advisory subagent calls: **0** — apply both lenses (`intent_partner`, `intent_interviewer`) inline in the main conversation.
- **Gear 2 (High-cost, direction conflict, or ambiguous design):** Expand into a 1-question / 1-hypothesis interview until direction settles. Spawn advisory roles (`agents/intent_partner.toml`, `agents/intent_interviewer.toml`) only when explicitly requested or direction is materially contested; if the host lacks native custom agents, read the TOML `developer_instructions` as fallback without claiming native invocation. Never auto-invoke `grill-me` or `debate` — open them only on explicit user request or acceptance.

While direction is unresolved, do not edit files/data, draft deliverables, create backups/fixtures, install tools, or run heavy tests. A recommendation, silence, timeout, or preselected choice is not agreement. A precise request, prior agreement, concrete correction, or "좋아/그렇게 해" settles direction without a ceremonial approval question; a materially new proposal still needs agreement.

## 2. Canonical Agreement Handoff (B1 — 0 Re-attach, 0 Re-ask)

- Use **one existing project intent doc or decision log** as the single canonical source; do not create a new document per follow-up.
- When aligned, record **task ID + canonical doc path + project scope** (plus preservation constraints and observable finish) in the existing Item/handoff.
- Follow-up sessions and authorized sibling bots read the valid agreement and preservation rules from that canonical location first so the user never re-attaches or re-answers settled items.
- **Scope isolation:** Never select a record from another project even if the task key matches.
- **Missing or conflicting canonical doc:** Confirm **only that single discrepancy** (missing doc or version/hash mismatch) instead of restarting full intake.

## 3. Protected Paths and Approved Baselines (B2)

- Record **protected paths and their approved baseline** (path + SHA-256/version) in the agreement/handoff. Exclude protected paths from normal write targets.
- If a request targets a protected path, compare the **existing result, change reason, and scope**. Without concrete approval (including prior specific approval for that path), hold before writing.
- Before applying changes, diff the working copy against the original baseline **including the user's pre-existing uncommitted files**. If any unapproved protected path was modified, deleted, or renamed, or if the original changed concurrently, **halt application immediately**. Never run a bulk worktree revert that could discard user edits.
- Reopen only the part changed by a new goal or constraint. Direction alignment and execution authorization remain distinct: agreed direction never implies permission for external or destructive actions, and subagent advice is never user agreement.

## 4. Verification and Token Caps

- Prefer **0-token deterministic checks** first (`python3 scripts/check_alignment_guard.py --check-contracts|--check-handoff|--check-protected`).
- Cap independent review at **1 per structural change milestone** (skip for Gear 0); do not re-run test suites or parallel advisory loops.
- Keep verification output to a **1-line pass summary** or **only failing paths and reasons**. Report actual outcomes and remaining uncertainty honestly; configuration never guarantees perfect runtime behavior.
