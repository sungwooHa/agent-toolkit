# From a choice to implementation

## Before confirmation

Use the selected parts and decisions to build a standalone, runnable prototype in the task workspace. Keep an explicit map from original IDs to the final behavior. Implement the core interaction with plausible local data. A gallery thumbnail is insufficient. Include the relevant happy path and a way to recover from an invalid action or undo a change. Match the intended persistence boundary. Label simulated integrations.

Use the project's browser QC workflow when available. Run the task from its normal entry point, observe the changed state, leave and return, and test recovery. Record actual viewport, input, backend or fixture and failures. Report what the user can try and where. Ask about the working result if it has not been confirmed. A request to change it reopens that part only.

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
