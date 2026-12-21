# From a choice to implementation

## Reconcile the choice before building

Keep the gallery summary and the user's subsequent words together. A bookmark records interest. Identify the chosen base and resolve later edits in order. If the latest instruction conflicts with a locked constraint, ask about that conflict. Preserve earlier rounds under their original IDs.

Give the implementer the actual base and donor HTML or images, with links or relative paths that work from the handoff. Open the package from the recipient's context and verify the files resolve or have the recipient confirm access. If an original is missing, mark the affected comparison unverified and obtain the original before claiming it matches.

Use one row per selection or constraint. For example:

| Source and original location | Latest decision and reason | Destination to check |
| --- | --- | --- |
| A1 whole screen, booking list | Keep start-time order so visitors can scan | Compare order and navigation to A1 |
| B2, end time under each start time | Move to the right of the same row, visible before selection | Compare both time labels in every row at the target widths |
| Existing booking shell, back control | Return to the list with the pending choice | Leave, re-enter and read the choice |

Inspect each row against the rendered result. Record match, discrepancy or unverified, including what caused an omission, the correction and its retest. Attach the revised screen for confirmation. Then [exercise the interactive prototype](interaction.md) and seek confirmation of the working result.

## After confirmation

Ship the tested prototype alongside a concise Korean implementation note, such as `handoff.md`. Extract values from the accepted build and reconcile differences before delivery.

| Include | What the implementer should be able to verify |
| --- | --- |
| Goal and decisions | User, outcome, invariants, chosen IDs and parts, reasons, rejected compromises |
| Run and reproduce | Entry file or command, environment, sample data, starting state, exact actions and expected state changes |
| Tokens | Names, literal values, units, semantic roles and where they appear in the prototype |
| Components | Boundaries, inputs, events, state transitions, keyboard/focus behavior, responsive rules and relevant empty, loading, error and disabled states |
| Integration boundary | Simulated behavior, data and persistence assumptions, open product decisions, untested cases and acceptance checks |

Trace a core action from the visible control through its state change to the corresponding component and token definitions. Keep only relevant states and explicitly mark gaps. Deliver paths and limitations. Do not modify the target product.
