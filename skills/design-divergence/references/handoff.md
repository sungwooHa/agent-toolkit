# From a choice to implementation

## Record the agreement at base selection

Keep one `agreement.md` at the task workspace root across all rounds. The round ledger records attempts and picks. The agreement records what every subsequent candidate must preserve, exclude or may change. For existing products, continue the [original inventory](project-context.md) under its existing IDs. For a new product, start the file at base selection.

Exercise the chosen view. Reconcile original IDs and prior decisions, adding new elements and actions under new IDs. For each omission ask whether to restore or exclude it. Pending or unanswered means **keep** and restore from the cited evidence. For a new product inventory the selected view by region and journey, including unmentioned elements. Record inaccessible states as unverified.

Record the base ID/round, revision, sources, checks and owner decisions verbatim. Selected observations default to **keep**. Distinguish **keep on entry** (initial content, order or state) from **keep transition** (trigger → required change → return state). Give each expectation its own ID: preserving the first view must still allow a completed item to leave the list when required. Confirm the first agreement with the owner before dispatch.

| ID | Status | Expectation | Source | How to check |
| --- | --- | --- | --- | --- |
| A01 | keep on entry | End time stays visible at the right of each row before selection | R1-B2, initial list | Open both lists with the same bookings and compare both time labels in each row |
| A02 | exclude | No calendar grid on entry | Owner, round 2: “달력 격자는 빼 줘” | Open the entry view and check that the excluded grid is absent |
| A04 | keep transition | A confirmed item leaves the pending list | Prior round, confirmed return behavior | Complete one item, return, check that item is absent and its neighbor remains |
| A03 | open | Explore the wording of the booking action | Owner, round 2: “예약 버튼 문구는 바꿔 봐” | Select a slot and check the button wording against the requested change |

Only the owner can release a keep or exclusion or expand an open item. Append the round, ID, owner’s words and old/new status or expectation to the history. Never delete or reuse IDs. For each authorized change increment the revision. When the owner accepts a base, preserve source lineage, inventory additions and lock the accepted result unless explicitly left open. Hand off this file, the sources and per-ID evidence.

## Reconcile the choice across rounds before building

Trace the chosen base, borrowed parts (original round and ID), exclusions and later edits to the owner’s words and gallery selections. Clarify conflicting instructions with the owner. Preserve earlier round directories and IDs.

Give the implementer the actual base and donor HTML or images from every referenced round, with links or relative paths that work from the handoff. Open the package from the recipient's context and verify the files resolve or have the recipient confirm access. If an original is missing, mark the affected comparison unverified and obtain the original before claiming it matches.

Run the [per-ID comparison](critique.md) on the revised screen and again on the working prototype. Record corrections and retests against the same IDs. Attach the revised screen for confirmation. Then [exercise the interactive prototype](interaction.md) and seek confirmation of the working result.

## After confirmation

Ship the tested prototype alongside a concise Korean implementation note, such as `handoff.md`. Extract values from the accepted build and reconcile differences before delivery.

| Include | What the implementer should be able to verify |
| --- | --- |
| Goal and decisions | User, outcome, invariants, cross-round chosen IDs and parts, explicit exclusions, reasons, rejected compromises |
| Run and reproduce | Entry file or command, environment, sample data, starting state, exact actions and expected state changes |
| Tokens | Names, literal values, units, semantic roles and where they appear in the prototype |
| Components | Boundaries, inputs, events, state transitions, keyboard/focus behavior, responsive rules and relevant empty, loading, error and disabled states |
| Capacity checks | Tested widths, row counts, row heights and stage counts; expected and observed results at narrow widths, across page boundaries (including an oversized row), and with many stages. Mark untested limits. |
| Integration boundary | Simulated behavior, data and persistence assumptions, open product decisions, untested cases and acceptance checks |

Trace a core action from the visible control through its state change to the corresponding component and token definitions. Keep only relevant states and explicitly mark gaps. Deliver paths and limitations. Do not modify the target product.
