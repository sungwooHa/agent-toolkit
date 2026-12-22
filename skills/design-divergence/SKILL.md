---
name: design-divergence
description: "Run an iterative divergence, gallery comparison, and synthesis loop to discover distinct UI directions without AI slop. Compare rendered HTML/CSS concepts across multiple rounds, remix chosen strengths, and hand off a confirmed prototype. Use for 디자인 발산, 시안 비교, 디자인 방향 탐색, or requests to discover multiple UI approaches. Skip routine implementation of an already specified screen."
---

# Design divergence

> **요청 예시** “고객이 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘.”
>
> **기대 결과** 원재료 시안을 갤러리에서 비교해 장점과 제외할 요소를 고른다. 기준안을 고르면 유지할 요소와 동작을 합의한다. 요청한 부분을 고친 화면을 원본과 대조한 뒤, 클릭 프로토타입과 구현 명세를 받는다.

Help someone discover a design they could not describe up front. Communicate and write user-facing artifacts in Korean unless the user requests another language. Keep galleries, prototypes, the design agreement, round ledgers and handoff notes in a task-owned workspace separate from production code. No product integration or deployment is implied.

## 1. Align on the smallest useful brief and lock project context

Reuse the brief and prior answers. Before drafting, settle who the screen serves, what they must notice or decide first, the outcome and constraints. Treat “for example” or a tentative layout or phrase as a suggestion: restate the decision it should help, propose a treatment with a reason, then ask one question about the fork. Follow explicit requirements and confirmed choices verbatim; ask if their status is ambiguous.

- Default to **UX**. Preserve the intent and explicit constraints. The task sequence and underlying interaction may change.
- **Structure** keeps features and outcomes fixed. Change grouping, navigation, hierarchy and composition.
- **Visual** keeps features, flow, information structure and layout fixed. Vary art direction, type, color, media and treatment.

Respect a requested scope. Offer **보통** or **높음** if intensity is open. Explain that high devotes about half the exploration to experiments. Keep any supplied budget or explicit count preference in view, without using arbitrary fixed quotas or cosmetic clones to pad numbers. If the brief is already sufficient, proceed within it. Resume at the relevant stage on follow-ups.

Read [project context](references/project-context.md) to distinguish a new product, existing feature or redesign. Before locking any baseline, reconcile it with prior decisions. For an existing product, share the original inventory and sources before Round 1. A new product starts its inventory at base selection.

## 2. Run with 2-tier execution and 3-stage AI Slop blocking

Use the [two-tier execution model](references/exploration.md) and three review stages:

1. **Before generation**, lock project constraints and apply the built-in anti-slop and usability guards to every worker. External skills are optional.
2. **During exploration**, assign isolated workers distinct hypotheses, families and [specialist lenses](references/specialists.md), using different models when available. A single agent isolates each attempt and records the limitation.
3. **After generation**, an independent [blind critic](references/critique.md) checks actual renders and applicable journeys, keeping unusual alternatives that meet the floor. Hide worker, model, family and skill identities.

Round 1 covers four families with 2–3 distinct hypotheses each. Broad re-divergence at the owner's request aims for 4–6 survivors on open axes. A targeted edit can have a single candidate.

## 3. Round 1 — Initial raw-material exploration

If the owner has already chosen a base to revise, start at §4. For an open first round, research real examples from the same domain and other fields facing a related constraint. Open original product pages, official documentation or supplied material. Give each external source a stable reference ID, verified link, observed behavior and transferable principle. Separate observation from adaptation. If access fails, state which evidence is missing; never invent sources, observations or inspections.

Read [exploration.md](references/exploration.md). Generate original rendered HTML/CSS task views using the same scenario and real data across all four families (`classic`, `extension`, `crossover`, `experiment`; starting mix `2:3:3:2` for `보통`, or ~50% `experiment` for `높음`) until the structural floor of **8–12+ passing raw materials** is met (unless the user explicitly requested fewer or a hard budget caps exploration).

Run the [blind slop gate](references/critique.md) before sharing anything. Publish the surviving raw materials in a Round 1 [gallery](references/gallery.md) (alongside source references when external examples were researched) with **목적 / 장점 / 한계(트레이드오프)** memos. For an existing product, show each candidate’s omissions and changes against the original inventory. If comparing entry, processing or return, give the owner the operable versions alongside the gallery. **Never expose AI recommendation rankings, scores or preferred order before the user evaluates.**

End Round 1 by inviting the user to react freely — pick whole directions or specific strengths to combine, name what felt awkward, and state explicit exclusions. **Wait for the user's feedback.**

## 4. Refine a selected base across rounds

1. **Confirm the base and the agreement.** A bookmark can mean interest in one part. Clarify which base to copy or continue exploration if requested. Reconcile that base with original IDs and prior decisions in the [design agreement](references/handoff.md#record-the-agreement-at-base-selection). Have the owner confirm it before revision.
2. **Copy the chosen screen.** In a fresh round directory, give each copy a new candidate ID. Restore missing keeps from their cited sources and apply the owner's requested delta, borrowing donor parts by round and ID when requested. Give generators and the independent critic the same agreement revision and base. If a change would touch another locked item, report its ID, reason and proposed change to the owner and wait for a decision on that item.
3. **Vary only what is open.** Make one revision for one concrete change. Explore several treatments or reopen broad divergence when the owner asks. Even in that round, keep locked items on every copy. Record any owner-authorized change in the agreement before generation.
4. **Compare and decide.** Run the [independent gate](references/critique.md). For an existing feature where entry, processing or return is in question, give the owner operable candidates from the first comparison. Use the [gallery](references/gallery.md) as a companion showing keeps and changes. Record the owner's choice and reasons in the round ledger, and update the agreement when a new base is accepted. Keep earlier rounds and original IDs accessible. Repeat for the next requested change or proceed to the click prototype.

## 5. Reconcile, prototype and hand off

When the user confirms a direction or cross-round remix, preserve every earlier round directory and original ID. Carry the confirmed agreement revision through prototype review and handoff.

Use [handoff](references/handoff.md) to reconcile the chosen base, borrowed parts (citing original round and ID) and latest changes against the actual rendered views. After confirming the baseline, follow [interaction](references/interaction.md) for the interactive click prototype, failure recovery and re-entry checks. Deliver matching Korean implementation notes when the user confirms the working result. Stop at handoff.
