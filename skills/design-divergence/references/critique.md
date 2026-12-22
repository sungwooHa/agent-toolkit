# Stage 3 — Independent blind slop gate

Apply this rendered review gate to every round — Round 1 raw materials, every synthesis/re-divergence round, and any revised selection before handoff. It works out of the box with zero external skills installed. Render every candidate at a legible target size with the same scenario data and state. When rendering is unavailable, mark visual review unverified.

## 1. Set up an independent blind review

- **Separate critic from generator:** Use an independent reviewer — and whenever available, a **different model** from the worker that generated the view.
- **Hide identifying metadata (blind inputs):** Provide the brief, rendered candidates, constraints, original sources and the makers’ agreement revision, including prior decision evidence and known baseline discrepancies. For selected-base edits include the exact base, authorized delta and working journeys. Hide identity, family, generator claims and gallery memos.
- **Single-agent fallback:** When no independent reviewer is available or authorized, perform a dedicated blinded self-review pass against the rendered outputs and record that limitation in the ledger. Self-review can find defects, but leaves a selected-base revision unverified until someone other than its maker reviews it.

## 2. Strict rejection criteria (minimum quality floor)

Apply these floor checks to every candidate:

1. **AI Slop violation:** Fails the Stage 1 anti-slop constraints — meaningless KPI/metric stat boxes, ornamental badges/tags, labels that repeat controls, hollow marketing copy, card-in-card nesting, excessive gradients/glows/shadows, fake AI sparkles, or a reflexive 3-column generic card grid mismatched to the task.
2. **Hierarchy collapse or usability defect:** Start at the user's entry point. Reject if the primary action is unclear, competing headlines fight for attention, long labels clip or overflow, constrained widths break layout, contrast or keyboard focus fails, relevant empty/loading/error states are broken, or the user cannot predict consequences or recover/return.
3. **Design-system or constraint drift:** Compare shell, real components, tokens, language and return path against the [project baseline](project-context.md) and the applicable keeps/exclusions. In Round 1, fail a violated explicit keep, exclusion or fixed constraint. For ordinary **observed** items, record each omission or change by ID for that candidate’s gallery memo; the difference alone does not fail exploration. Mark unchecked items unverified. After selection apply the per-ID gate below.
4. **Cosmetic clone (exploration only):** When the owner wants distinct alternatives, compare each candidate to its closest survivor along the unlocked axes. A faithful copy is expected for a targeted edit. In **UX** or **Structure** scope, reject if a person performs the same task the same way and gains no real behavioral or structural tradeoff — only surface changes in color, font or wording. In **Visual** scope (where flow, information structure and layout are locked), keep distinct art directions that create a meaningful tradeoff in visual character, emphasis, hierarchy or legibility, and reject near-identical visual tweaks with no perceptible distinction.

### Regression check after base selection

First audit the baseline itself against cited decisions: record each agreed item missing from it and verify any release against the owner’s words. A shared omission in the base and candidate still fails the keep. Compare both views side by side with the same data, viewport and state; reconcile previously unlisted elements before accepting a difference.

Record **revision / candidate / ID / base observation / candidate observation / evidence / pass, fail or unverified**. Check the entry state and each required transition independently. Verify exclusions are absent and open changes stay in scope.

Operate both journeys from entry through commit and return. For distinct meanings, place actual states side by side and cover their labels: fail if the remaining cues cannot distinguish them. For each number verify its value, the entity or group it describes, and whether it applies in that state. Exercise long content and lists. After a fix, repeat the check on neighboring elements of the same kind. Record the compared states, data and outcomes; a static image supports visual rows only.

One violated keep, exclusion or out-of-scope change fails the candidate. If there is no observed failure but any applicable row lacks evidence, the verdict is **unverified**. Only an independent pass on every applicable ID, the requested change and the quality floor admits a selected-base candidate to the gallery. Retest fixes against the full agreement on the revised candidate.

## 3. Preserve unusual minority ideas

- Do **not** reject an unfamiliar, weird or minority concept simply because it looks unconventional or differs from mainstream patterns.
- If an unusual candidate clears all applicable checks above, **keep it in the gallery** so the user — not the critic — decides whether its strangeness pays off.

## 4. Record findings without pre-evaluation AI rankings

- Output **pass / fail / unverified** with concrete evidence for every defect: screen location, observed problem, user consequence and retest result. A specialist tool's endorsement alone cannot pass a view.
- **Never attach AI recommendation rankings, scores or "recommended" labels** to surviving views shown to the user before they evaluate the gallery. Keep rejected attempts and rejection reasons in the working ledger.

## 5. Recovery when a batch fails

- If a round falls below its structural floor after filtering (8–12+ initial raw materials or 4–6 alternatives for requested broad re-divergence), inspect the common failure reasons, tighten the hypothesis or constraints, and generate replacement candidates through the same blind gate.
- For a targeted edit, repair the specific regression on the same base and retest. If evidence or independent review is missing, obtain it before publication.
- If **every** exploratory candidate in a batch fails, diagnose the shared root cause, change the underlying hypothesis and run **one** recovery batch. If that recovery batch also fails completely, stop before publishing a gallery — explain what failed, which assumption needs to change and what project evidence is required to retry. Record any gaps in rendering, independent review or input-device coverage.
