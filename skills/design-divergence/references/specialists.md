# Stage 2 — Distribute specialist lenses across workers

Every worker obeys the [Stage 1 common minimum guard](exploration.md) and every surviving view passes the [Stage 3 independent blind slop gate](critique.md), even when **no** external specialist skill is installed.

When exploring multiple hypotheses, distribute different specialist lenses across independent workers (or across strictly isolated single-agent passes) so candidates do not converge on one aesthetic or habit. A locked product shell, existing design system or established interaction always takes precedence over any specialist's stylistic defaults.

| Lens focus / open question | Official specialist source | How to inspect the rendered result |
| --- | --- | --- |
| Distinct visual identity for a new surface without generic AI defaults | [Anthropic frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) | Can a user read the intended priority through actual content, typography and composition instead of template chrome? |
| Stripping decorative AI slop and repeated design tropes | [Hallmark](https://github.com/Nutlope/hallmark/blob/main/skills/hallmark/SKILL.md) or [unslop](https://github.com/heydamir/unslop) | Remove one suspect badge, metric box or gradient and compare the same task before and after. |
| Pushing meaningful art-direction range within allowed visual axes | [Taste](https://github.com/Leonxlnx/taste-skill/blob/main/skills/taste-skill/SKILL.md) | Judge visual character and legibility at the target viewport without breaking locked structure or tokens. |
| Controls, states, accessibility and responsive hierarchy | [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Test real long labels, constrained widths, contrast, keyboard focus and failure states. |
| Clarifying state changes with purposeful feedback or motion | [Emil Kowalski's design engineering skills](https://aiforui.dev/skills) | Compare the same transition with fixed layout/data; verify interruption and reduced motion where relevant. |
| Platform-native interaction on Apple devices | [Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/) | Check the specific platform navigation, control and accessibility convention in context. |
| Cross-industry mechanisms solving an analogous constraint | Verified external product pages & official docs | Separate observed mechanism from adaptation; verify the transferred tradeoff on real task data. |

## Official sources and installation policy

- **Never bundle external skills into this repository** or add them to this repository's install commands. Link to each author's official repository or documentation and follow the author's official installation instructions when installing locally.
- External installation is **optional**. When a skill is installed and authorized in the local environment, invoke it for the assigned worker lens; when unavailable, paid, or reference-only (such as Apple HIG), apply the corresponding inspection question locally and state the gap honestly.
- Never reveal which worker used which specialist skill to the [Stage 3 blind critic](critique.md) or use a specialist endorsement as a pre-evaluation ranking in the gallery.

## Evidence to record in the round ledger

Record **source consulted** (official link and principle), **tool or skill executed** (name, assigned worker/hypothesis, observed result or skipped/unavailable reason) and **independent critique** (blind reviewer mode/model, rendered artifact, pass/fail finding). Reading a page counts as consultation only, not execution.
