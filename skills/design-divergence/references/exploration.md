# Choosing useful alternatives

## Sample by intent

Write down a concrete test task and the real facts held constant across every candidate. For each candidate record one sentence predicting a difference the user can actually observe. For initial raw materials, use the following family mix as starting proportions, adjusting for meaningful coverage while keeping the requested intensity visible:

| Family | Normal | High | Prompt |
| --- | ---: | ---: | --- |
| classic | 20% | 10% | What would a practiced user immediately understand? |
| extension | 30% | 15% | Which bottleneck could an established pattern remove? |
| crossover | 30% | 25% | What other field solves the same constraint? Transfer its mechanism. |
| experiment | 20% | 50% | Invert a default assumption. Can the user still reach the outcome and recover? |

For a host preparing dinner service, compare a chronological booking list, a capacity timeline, a theater seating plan for assigning parties, and an exception queue that hides settled bookings until requested. For the last one, simulate a late party and test how the host finds a hidden reservation. The example illustrates distinct mechanisms, not layouts to reuse for every problem.

## Two-tier execution model

### Tier 1 (Primary): Multi-worker / multi-model parallel fan-out

When the environment supports subagents, parallel workers or multiple models, use parallel isolated workers as the default:

- Give each worker an **isolated context** containing only the brief, the locked project constraints, the owner’s prior keeps and exclusions, the common minimum guard below and its assignment. For existing products include the critic’s original inventory, decision evidence and baseline discrepancies, starting in Round 1. For exploration, assign a family, hypothesis and [specialist lens](specialists.md). For a selected base, also supply its exact source and working journey, the same confirmed agreement revision the critic will receive (including prior keeps and exclusions), and the owner-authorized delta by ID. Start from a copy of that source. Share no sibling drafts; consult only authorized donor parts.
- Distribute workers across **different models** (when available) and **different hypotheses/lenses** so candidates diverge meaningfully along the unlocked axes instead of converging on one model's habits.
- After generation, run the [Stage 3 independent blind slop gate](critique.md) with a separate critic (ideally a different model) who never sees author, model, skill or family labels.

### Tier 2 (Fallback): Single-agent strict isolation

When multi-worker dispatch is unavailable, never generate several similar screens in one breath:

- For exploration, lock one hypothesis, family, mechanism and reference lens per attempt. For an edit, copy the selected base and apply the authorized delta from the shared agreement.
- When exploring alternatives, before starting the next candidate, explicitly name what changes along the unlocked axes compared to all previous drafts: a structural, behavioral or information assumption in **UX** or **Structure** scope, or a distinct shift in art direction, emphasis, hierarchy or legibility in **Visual** scope.
- Record in the round ledger that multi-worker/multi-model isolation was unavailable, and perform a dedicated self-review. A selected-base revision still needs an independent regression verdict before publication.

## Stage 1 — Pre-generation common minimum guard

Every worker (and every single-agent pass) MUST obey this guard before generating a single view, even when no external specialist skills are installed:

1. **Lock the existing design system first.** For an existing product or feature, inherit the real tokens, components, typography, spacing, shell and return path recorded in [project context](project-context.md). Ban arbitrary invented color palettes, gratuitous gradients and card wrappers draped over native layouts. For a new product, establish a restrained, subject-appropriate visual system instead of generic template chrome.
2. **Built-in anti-slop banlist (generation constraints):**
   - No meaningless KPI / metric stat-box spam that does not drive the user's decision.
   - No ornamental badges, status pills or tag clutter competing with real information.
   - No labels that merely repeat the control or action next to them.
   - No hollow marketing or filler copy (generic taglines, hype phrases, empty subtitles).
   - No nested cards inside cards.
   - No excessive gradients, neon glows or heavy decorative drop shadows.
   - No fake AI sparkles, stars or gratuitous decorative icons.
   - No reflexive 3-column generic card grids when the task calls for another layout.
3. **Baseline usability guard:**
   - Use realistic task data and wording (no lorem ipsum or toy two-word stubs).
   - Survive long labels and constrained widths without overflow, overlap or clipped controls.
   - Represent relevant empty, loading, error or unavailable states clearly.
   - Keep a visible return or recovery path.
   - Make the primary action and decision hierarchy unmistakable at a glance.

## Structural floors, not fixed quotas

Do **not** assign arbitrary fixed quotas (such as "always produce 30 screens") and never pad a round with cosmetic clones (surface-only swaps in UX/Structure scope, or near-identical tweaks without a distinct visual tradeoff in Visual scope). Instead, hold **structural floors** so exploration does not shrink into 3–4 timid variations:

- **Initial raw-material round (Round 1):** After removing duplicates, AI Slop and broken views, keep **at least 8–12 distinct passing raw materials** — covering all 4 families (`classic`, `extension`, `crossover`, `experiment`) with **at least 2–3 distinct hypotheses/workers per family**.
- **After base selection:** A targeted edit needs only the requested revision. When the owner requests broad re-divergence, aim for **4–6 distinct passing alternatives** within the explicitly open items. Combine prior strengths or challenge an assumption only where the agreement allows it.
- **Scaling and honest shortfalls:** Expand freely above the floor when intensity is `높음`, novelty is high or extra turns uncover genuinely new tradeoffs. If the user explicitly requests a smaller set or a hard budget stops exploration early, report the actual survivor count and shortfall honestly instead of inventing clones.

## Diversity check and multi-turn memory

- Compare **framing, interaction, information architecture, spatial composition, visual language and source of inspiration**. Ignore locked axes. A new label, palette or inspiration alone cannot distinguish two UX solutions. In visual mode, compare legibility, character and emphasis within the fixed layout. In structure mode, compare where users look first and how they find the next action.
- When exploring alternatives, trace the adapted reference IDs (or prior round IDs/parts) to the concrete mechanism, and name its closest alternative plus the tradeoff a person chooses between them along the unlocked axes. In **UX** or **Structure** scope, if two candidates make the user do the same task the same way with no real behavioral or structural gain, merge or replace the weaker one; in **Visual** scope, merge or replace near-identical tweaks that add no meaningful tradeoff in character, emphasis or legibility.
- Keep a persistent **cross-round ledger** across `round-1/`, `round-2/`, ... recording surviving IDs, user picks (whole or part), explicit exclusions, unselected raw materials still available for reuse, discarded overlaps, stopping reason and review checks. Never silently drop prior-round history when starting a new turn.
- Before closing an exploration round, check the least explored open axis. Once a base is selected, finish the requested edit and wait for owner feedback before opening another axis.

## Curate the comparison

Run the [Stage 3 independent blind slop gate](critique.md) before presenting any round. Use the same data, starting point and concrete test task across surviving views (for example, “Which session ends before noon?”). Present surviving candidates in the [gallery](gallery.md) with lightweight **목적 / 장점 / 한계** memos and **no pre-evaluation AI rankings**. After user feedback, record what the user actually noticed and why they chose or rejected specific parts.
