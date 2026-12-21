# Verify the chosen screen in use

Start from the selected reference screen with its source views open. Confirm the base composition, the position and state of each borrowed part, the current copy and the project shell. If that screen is already confirmed and accessible, reuse it. Resolve a mismatch before spending effort on motion or additional screens.

Build a separate click prototype with the actual entry point, meaningful local data and the return destination. Use controls the user can operate. A preview image or an animation of the happy path cannot exercise state. Follow the project's browser QC workflow where available.

| Journey | Evidence to capture |
| --- | --- |
| Enter, make a choice and commit | The visible decision and resulting state, including an outcome observable after leaving the screen. |
| Leave, return and re-enter | Verify both a completed decision and an unresolved choice across the agreed persistence boundary. Reload when that boundary includes reload. |
| Recover | Trigger a relevant failure, such as a slot becoming unavailable. Read the message, change the choice and retry. Verify which inputs survive and that the action completes once. |

Record viewport, input device, local fixture or backend, actions, observed state and untested boundaries. If comparing motion is part of the brief, hold the screen, data, start/end state and trigger fixed. Change only the transition and test reduced motion when relevant. Reuse prior confirmed results unless their inputs changed.

Let the user operate the prototype. Record the result of their confirmation or the precise revision they requested. Keep a simulated reaction and an actual user's choice distinguishable.
