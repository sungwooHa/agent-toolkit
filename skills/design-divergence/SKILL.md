---
name: design-divergence
description: "Run an iterative divergence, gallery comparison, and synthesis loop to discover distinct UI directions without AI slop. Compare rendered HTML/CSS concepts across multiple rounds, remix chosen strengths, and hand off a confirmed prototype. Use for 디자인 발산, 시안 비교, 디자인 방향 탐색, or requests to discover multiple UI approaches. Skip routine implementation of an already specified screen."
---

# Design divergence

> **요청 예시** “고객이 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘.”
>
> **기대 결과** 원재료 시안을 갤러리에서 비교해 장점과 제외할 요소를 고른다. 좋은 결과가 나올 때까지 장점 융합과 재발산을 여러 턴 반복한 뒤, 고른 흐름을 클릭 프로토타입으로 확인하고 구현 명세를 받는다.

Help someone discover a design they could not describe up front. Communicate and write user-facing artifacts in Korean unless the user requests another language. Keep galleries, prototypes, round ledgers and handoff notes in a task-owned workspace separate from production code. No product integration or deployment is implied.

## 1. Align on the smallest useful brief and lock project context

Reuse the project's brief or any prior interview answers. If a material decision is missing, use the project's intent workflow or the questioning approach of `intent-alignment` or `interview-me` in the same conversation. State your interpretation and ask only the most consequential missing question at a time. Establish who needs to do what, the observable outcome and what must survive. Do not require style vocabulary or references.

- Default to **UX**. Preserve the intent and explicit constraints. The task sequence and underlying interaction may change.
- **Structure** keeps features and outcomes fixed. Change grouping, navigation, hierarchy and composition.
- **Visual** keeps features, flow, information structure and layout fixed. Vary art direction, type, color, media and treatment.

Respect a requested scope. Offer **보통** or **높음** if intensity is open. Explain that high devotes about half the exploration to experiments. Keep any supplied budget or explicit count preference in view, without using arbitrary fixed quotas or cosmetic clones to pad numbers. If the brief is already sufficient, proceed within it. Resume at the relevant stage on follow-ups.

Read [project context](references/project-context.md) to distinguish a new product, existing feature or redesign. For an existing surface, lock the real design system first: inspect the actual components, tokens, typography, spacing, shell and entry/return journey. Carry the evidence, locked constraints and gaps into every round.

## 2. Run with 2-tier execution and 3-stage AI Slop blocking

Apply these operating rules to every exploration and synthesis round:

- **2-tier execution model** (details in [exploration.md](references/exploration.md)):
  - **Primary (multi-worker / multi-model):** When subagents, parallel workers or multiple models are available, fan out in parallel with **isolated contexts** so workers do not anchor on each other's layouts. Distribute distinct models (when available), hypotheses, families and [specialist lenses](references/specialists.md) across workers.
  - **Fallback (single-agent):** When parallel workers are unavailable, never draft several lookalike options in one breath. Strictly isolate one hypothesis, family, mechanism and reference lens per attempt, and record the single-agent limitation honestly.
- **3-stage AI Slop blocking:**
  1. **Pre-generation common minimum guard (mandatory for every worker, even with zero external skills installed):** Lock the existing design system first, enforce the built-in anti-slop banlist, and apply the baseline usability guard ([exploration.md](references/exploration.md)).
  2. **Generation-time independent contexts + distributed specialist lenses:** Every worker obeys Stage 1 while applying a distinct hypothesis and [specialist or cross-industry lens](references/specialists.md).
  3. **Post-generation independent blind slop gate:** A critic separated from the generator (ideally a different model) inspects only the brief, baseline and actual rendered views with author/model/skill/family labels hidden ([critique.md](references/critique.md)). Reject AI Slop, hierarchy/usability failures, design-system drift and cosmetic clones, while **preserving unusual minority ideas** that clear the minimum floor.
- **Structural floors, not fixed quotas:** Never chase arbitrary fixed counts (such as 30) and never pad with cosmetic swaps. Keep structural floors so rounds do not collapse to 3–4 timid lookalikes:
  - **Initial raw-material round:** at least **8–12 distinct survivors** after filtering (4 families — `classic`, `extension`, `crossover`, `experiment` — × at least 2–3 distinct hypotheses/workers each).
  - **Each synthesis & re-divergence round:** at least **4–6 distinct survivors** covering chosen strength combinations, strong ideas pulled from unselected raw materials, and unexpected variations.

## 3. Round 1 — Initial raw-material exploration

Research real examples from the same domain and other fields facing a related constraint. Open original product pages, official documentation or supplied material. Give each external source a stable reference ID, verified link, observed behavior and transferable principle. Separate observation from adaptation. If access fails, state which evidence is missing; never invent sources, observations or inspections.

Read [exploration.md](references/exploration.md). Generate original rendered HTML/CSS task views using the same scenario and real data across all four families (`classic`, `extension`, `crossover`, `experiment`; starting mix `2:3:3:2` for `보통`, or ~50% `experiment` for `높음`) until the structural floor of **8–12+ passing raw materials** is met (unless the user explicitly requested fewer or a hard budget caps exploration).

Run the [blind slop gate](references/critique.md) before sharing anything. Publish the surviving raw materials in a Round 1 [gallery](references/gallery.md) (alongside source references when external examples were researched) with lightweight **목적 / 장점 / 한계(트레이드오프)** memos on every candidate. **Never expose AI recommendation rankings, scores or preferred order before the user evaluates.**

End Round 1 by inviting the user to react freely — pick whole directions or specific strengths to combine, name what felt awkward, and state explicit exclusions. **Wait for the user's feedback.**

## 4. Multi-turn synthesis and re-divergence loop

Do not force convergence in a single follow-up turn. Repeat **feedback → synthesis & re-divergence → blind slop gate → gallery comparison** across as many rounds as needed until a genuinely strong direction emerges:

1. **Interpret feedback and preserve cross-round history.** Briefly interpret why a detail mattered, separating inferred preferences from explicit keeps, exclusions and locked scope. Ask one focused question only if competing readings would materially change the outcome. Maintain a cross-round ledger (`round-1/`, `round-2/`, ...) so earlier selections, exclusions, discarded overlaps and unselected raw materials are never lost.
2. **Use the entire raw-material pool.** Every synthesis round draws from all prior rounds, including **unselected** raw materials whose strong ideas can improve a chosen base. Respect every explicit keep and exclusion in every candidate.
3. **Generate a fresh round with a structural floor.** Create a new round directory with fresh stable IDs and produce at least **4–6 distinct passing candidates** mixing: (a) combinations of user-chosen strengths, (b) strong ideas integrated from unselected candidates, and (c) surprising or contrarian variations that challenge remaining assumptions. Run the same 2-tier execution and 3-stage AI Slop blocking.
4. **Compare in a fresh gallery and decide the next step.** Build the new round's [gallery](references/gallery.md) without modifying earlier round directories, showing lightweight **목적 / 장점 / 한계** memos and zero pre-evaluation AI rankings. Test comparison, zoom and selection. Share the gallery location and a concrete task that exposes tradeoffs. Ask what to keep, remix, exclude or explore in another round — or confirm readiness to move to the click prototype. Record the user's actual reasons when given.

## 5. Reconcile, prototype and hand off

When the user confirms a direction or cross-round remix, preserve every earlier round directory and original ID. A request to refine a chosen direction reopens only the affected axes.

Use [handoff](references/handoff.md) to reconcile the chosen base, borrowed parts (citing original round and ID) and latest changes against the actual rendered views. After confirming the baseline, follow [interaction](references/interaction.md) for the interactive click prototype, failure recovery and re-entry checks. Deliver matching Korean implementation notes when the user confirms the working result. Stop at handoff.
