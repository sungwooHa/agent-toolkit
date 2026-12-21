# Stage 3 — Independent blind slop gate

Apply this rendered review gate to every round — Round 1 raw materials, every synthesis/re-divergence round, and any revised selection before handoff. It works out of the box with zero external skills installed. Render every candidate at a legible target size with the same scenario data and state. When rendering is unavailable, mark visual review unverified.

## 1. Set up an independent blind review

- **Separate critic from generator:** Use an independent reviewer — and whenever available, a **different model** from the worker that generated the view.
- **Hide identifying metadata (blind inputs):** Give the critic **only** the brief, locked project baseline/constraints, explicit keeps/exclusions from prior rounds, and the actual rendered screens (screenshots or rendered HTML views). Strip candidate names, worker/author identity, model name, specialist skill names and family labels (`classic`/`experiment`, etc.).
- **Single-agent fallback:** When no independent reviewer is available or authorized, perform a dedicated blinded self-review pass against the rendered outputs and explicitly record the absence of an independent reviewer/model in the round ledger.

## 2. Strict rejection criteria (minimum quality floor)

Reject a candidate **only** when it fails one or more of these concrete floor checks:

1. **AI Slop violation:** Fails the Stage 1 anti-slop constraints — meaningless KPI/metric stat boxes, ornamental badges/tags, labels that repeat controls, hollow marketing copy, card-in-card nesting, excessive gradients/glows/shadows, fake AI sparkles, or a reflexive 3-column generic card grid mismatched to the task.
2. **Hierarchy collapse or usability defect:** Start at the user's entry point. Reject if the primary action is unclear, competing headlines fight for attention, long labels clip or overflow, constrained widths break layout, contrast or keyboard focus fails, relevant empty/loading/error states are broken, or the user cannot predict consequences or recover/return.
3. **Design-system or constraint drift:** Compare shell, real components, tokens, language and return path against the [project baseline](project-context.md) and the latest cross-round ledger. Reject if an existing product's locked shell/tokens were abandoned or an explicit user keep/exclusion was violated.
4. **Cosmetic clone (scope-aware):** Compare each candidate to its closest survivor along the unlocked axes. In **UX** or **Structure** scope, reject if a person performs the same task the same way and gains no real behavioral or structural tradeoff — only surface changes in color, font or wording. In **Visual** scope (where flow, information structure and layout are locked), keep distinct art directions that create a meaningful tradeoff in visual character, emphasis, hierarchy or legibility, and reject near-identical visual tweaks with no perceptible distinction.

## 3. Preserve unusual minority ideas

- Do **not** reject an unfamiliar, weird or minority concept simply because it looks unconventional or differs from mainstream patterns.
- If an unusual candidate passes the four floor checks above (no AI Slop, clear hierarchy and usability, respects locked design system/constraints, offers a real tradeoff), **keep it in the gallery** so the user — not the critic — decides whether its strangeness pays off.

## 4. Record findings without pre-evaluation AI rankings

- Output **pass / fail** with concrete evidence for every defect: screen location, observed problem, user consequence and retest result. A specialist tool's endorsement alone cannot pass a view.
- **Never attach AI recommendation rankings, scores or "recommended" labels** to surviving views shown to the user before they evaluate the gallery. Keep rejected attempts and rejection reasons in the working ledger.

## 5. Recovery when a batch fails

- If a round falls below its structural floor after filtering (8–12+ for Round 1 raw materials, 4–6+ for synthesis rounds), inspect the common failure reasons, tighten the hypothesis or constraints, and generate replacement candidates through the same blind gate.
- If **every** candidate in a batch fails, diagnose the shared root cause, change the underlying hypothesis and run **one** recovery batch. If that recovery batch also fails completely, stop before publishing a gallery — explain what failed, which assumption needs to change and what project evidence is required to retry. Record any gaps in rendering, independent review or input-device coverage.
