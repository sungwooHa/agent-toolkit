# From a choice to implementation

## Reconcile the choice across rounds before building

Keep the gallery summaries from every referenced round and the user's subsequent words together. A bookmark records interest. Identify the chosen base, every borrowed part (with its **original round and ID**), explicit exclusions from earlier rounds and later edits resolved in chronological order. If the latest instruction conflicts with a locked constraint, ask about that conflict. Preserve every earlier round directory (`round-1/`, `round-2/`, ...) under its original IDs so no lineage is lost.

Give the implementer the actual base and donor HTML or images from every referenced round, with links or relative paths that work from the handoff. Open the package from the recipient's context and verify the files resolve or have the recipient confirm access. If an original is missing, mark the affected comparison unverified and obtain the original before claiming it matches.

Use one row per selection or constraint. For example:

| Source (round, ID, original location) | Latest decision and reason | Destination to check |
| --- | --- | --- |
| R2-A1 whole screen, booking list | Keep start-time order so visitors can scan quickly | Compare order and navigation to R2-A1 |
| R1-B2, end time under each start time | Move to the right of the same row, visible before selection | Compare both time labels in every row at the target widths |
| Existing booking shell, back control | Return to the list with the pending choice | Leave, re-enter and read the choice |

Inspect each row against the rendered result. Record match, discrepancy or unverified, including what caused an omission, the correction and its retest. Attach the revised screen for confirmation. Then [exercise the interactive prototype](interaction.md) and seek confirmation of the working result.

## After confirmation

Ship the tested prototype alongside a concise Korean implementation note, such as `handoff.md`. Extract values from the accepted build and reconcile differences before delivery.

| Include | What the implementer should be able to verify |
| --- | --- |
| Goal and decisions | User, outcome, invariants, cross-round chosen IDs and parts, explicit exclusions, reasons, rejected compromises |
| Run and reproduce | Entry file or command, environment, sample data, starting state, exact actions and expected state changes |
| Tokens | Names, literal values, units, semantic roles and where they appear in the prototype |
| Components | Boundaries, inputs, events, state transitions, keyboard/focus behavior, responsive rules and relevant empty, loading, error and disabled states |
| Integration boundary | Simulated behavior, data and persistence assumptions, open product decisions, untested cases and acceptance checks |

Trace a core action from the visible control through its state change to the corresponding component and token definitions. Keep only relevant states and explicitly mark gaps. Deliver paths and limitations. Do not modify the target product.
