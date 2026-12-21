---
name: design-divergence
description: "Pair real references with task sketches, then interpret feedback to create distinct UI directions. Compare HTML/CSS concepts and hand off a confirmed prototype. Use for 디자인 발산, 시안 비교, 디자인 방향 탐색, or requests to discover multiple UI approaches. Skip routine implementation of an already specified screen."
---

# Design divergence

> **요청 예시** “고객이 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘.”
>
> **기대 결과** 출처와 스케치를 함께 보고 어떤 점이 유용한지 말한다. 다음 턴에 서로 다른 신규 시안을 비교하고, 고른 흐름을 프로토타입으로 확인한 뒤 구현 명세를 받는다.

Help someone discover a design they could not describe up front. Communicate and write user-facing artifacts in Korean unless the user requests another language. Keep gallery, prototype and handoff in a task-owned workspace separate from production code. No product integration or deployment is implied.

## 1. Align on the smallest useful brief

Reuse the project's brief or any prior interview answers. If a material decision is missing, use the project's intent workflow or the questioning approach of `intent-alignment` or `interview-me` in the same conversation. State your interpretation and ask only the most consequential missing question at a time. Establish who needs to do what, the observable outcome and what must survive. Do not require style vocabulary or references.

- Default to **UX**. Preserve the intent and explicit constraints. The task sequence and underlying interaction may change.
- **Structure** keeps features and outcomes fixed. Change grouping, navigation, hierarchy and composition.
- **Visual** keeps features, flow, information structure and layout fixed. Vary art direction, type, color, media and treatment.

Respect a requested scope. Offer **보통** or **높음** if intensity is open. Explain that high devotes about half the exploration to experiments. Keep any supplied count or time budget in view. Otherwise choose the count by novelty. If the brief is already sufficient, proceed within it. Resume at the relevant stage on follow-ups.

Read [project context](references/project-context.md) to distinguish a new product, existing feature or redesign. For an existing surface, inspect the actual components, tokens and entry/return journey. Carry the evidence, constraints and gaps into both turns.

## 2. First design turn — references and sketches

Research real examples from the same domain and another field facing a related constraint. Open the original product page, official documentation or supplied material. Link to external originals and draw your own adaptation. Give each example a stable reference ID, source link, observed behavior and transferable principle. Pair it with a small original, rendered sketch of **this task** using the same scenario and data. Show what the user would see and do. Separate observation from adaptation.

Use [exploration](references/exploration.md) from the first sketches. The normal starting mix is classic, extension, crossover and experiment at 2:3:3:2. Pick [specialists](references/specialists.md) only for a concrete need. Apply [rendered critique and curation](references/critique.md) before sharing the pairs. Retain the critique evidence even on the first turn.

If access fails, say which evidence is missing. Use what you could inspect. If none is available, ask for an accessible reference or offer a clearly labeled hypothetical sketch. Never invent sources, observations or inspections.

End this turn with the pairs and an invitation to say what helped, felt awkward or should be avoided. Free-form reactions are enough. **Wait for the user's feedback.** Leave synthesis, the gallery of new directions and the prototype for later.

## 3. Second design turn — turn feedback into new directions

1. Briefly interpret why a detail mattered. Distinguish preferences you inferred from explicit exclusions, required elements and locked scope. For example, “빈 시간이 한눈에 보여서 좋아” may value seeing availability without scanning a full day. It does not lock in a calendar. Ask one focused question only if competing readings would materially change the outcome.
2. Use the **whole reference pool**, including unselected examples, for every new direction. Combine or transform principles wherever they help. Respect explicit choices about what to retain or exclude in every candidate. A bookmark records interest, and an unmarked example is still available. Do not confine this freedom to one bonus concept.
3. Read [exploration.md](references/exploration.md). Produce multiple distinct new solutions to the same test task. For each, identify the assumption it changes, the feedback and reference principles behind it, the concrete benefit and what becomes harder. Remove near-duplicates and build the survivors as HTML/CSS views. Keep scope, coverage, actual mix, discarded overlaps, stopping reason and checks in a short record.
4. Apply the [same critique](references/critique.md) to the new renders. Check every required element and exclusion in each candidate. Build the [gallery](references/gallery.md) from passing entries. Test comparison, zoom and selection. Share the gallery location and a task that reveals the tradeoffs. Invite a pick by ID, a combination of parts or further exploration. Ask which difference changed their choice or surprised them, and record the actual reason when given.

## 4. Refine, prototype and hand off

Respect an explicit choice or combination. Track IDs and required parts across rounds, use a fresh directory and IDs for each round, and preserve earlier options. A request to refine a chosen direction reopens only the affected axes.

Use [handoff](references/handoff.md) to reconcile the base, borrowed elements and latest changes against the actual views. After confirming the baseline, follow [interaction](references/interaction.md) for the click prototype, recovery and re-entry. Deliver matching implementation notes when the user confirms the working result. Stop at handoff.
