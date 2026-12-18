---
name: design-divergence
description: "Explore distinct UI directions from a rough user goal, compare rendered HTML/CSS concepts, remix selected parts, and hand off a confirmed interactive prototype. Use for 디자인 발산, 시안 비교, 디자인 방향 탐색, or requests to discover multiple UI approaches. Skip routine implementation of an already specified screen."
---

# Design divergence

> **요청 예시** “야간 장애 인수 화면을 네 가지까지 보여줘. 서비스와 담당자는 항상 보여줘.”
>
> **기대 결과** 시안 갤러리에서 인수 방식을 비교하고 요소를 조합한다. 선택한 흐름을 확인하면 프로토타입과 구현 명세를 받는다.

Help someone discover a design they could not describe up front. Communicate and write user-facing artifacts in Korean unless the user requests another language. Keep gallery, prototype and handoff in a task-owned workspace separate from production code. No product integration or deployment is implied.

## 1. Align on the smallest useful brief

Use the project's intent workflow or `intent-alignment` with `interview-me` when available. Run one conversation. If unavailable, reuse prior answers, state your interpretation and ask only the most consequential missing question at a time, with a concrete guess. Establish who needs to do what, the observable outcome and what must survive. Do not require style vocabulary or references.

- Default to **UX**. Preserve the intent and explicit constraints. The task sequence and underlying interaction may change.
- **Structure** keeps features and outcomes fixed. Change grouping, navigation, hierarchy and composition.
- **Visual** keeps features, flow, information structure and layout fixed. Vary art direction, type, color, media and treatment.

Respect a requested scope. Offer **보통** or **높음** if intensity is open. Explain that high devotes about half the exploration to experiments. Keep any supplied count or time budget in view. Otherwise choose the count by novelty. If the brief is already sufficient, proceed within it. Resume at the relevant stage on follow-ups.

## 2. Explore, screen and show

1. Read [exploration.md](references/exploration.md). Use the same realistic scenario and data across directions. Generate inexpensive hypotheses first, challenge the obvious solution, remove near-duplicates, then build the survivors as distinct HTML/CSS views. Keep a short record of scope, coverage, discarded overlaps, actual mix, stopping reason and checks performed.
2. Review each rendered design for usability and craft, then review the collection for diversity. Correct failures before showing it. Distinguish checks run from checks unavailable. Preserve unusual interaction ideas that work.
3. Follow [gallery.md](references/gallery.md) to assemble the views with the bundled offline builder and test comparison, zoom and selection. Give the user the gallery location, the reason for the count and one useful contrast to inspect. Invite a pick by ID, a combination of named parts, or a further exploration. Pause for actual feedback when no choice has been made.

## 3. Remix, prototype and hand off

The selection text is a brief for the next turn. A bookmark alone never implies approval. If the user combines elements, carry their exact source IDs, requested parts and constraints forward. Resolve conflicts in favor of the core task. If a conflict changes the outcome, ask one focused question. Give each new round its own directory and IDs. Keep earlier options available and show what changed. Reopen only the axes the user wants to explore.

Once a direction is chosen, follow [handoff.md](references/handoff.md). Build a separate interactive prototype, exercise the core journey and seek confirmation on the working result. When the user confirms, deliver the matching prototype and implementation notes. Stop at handoff.
