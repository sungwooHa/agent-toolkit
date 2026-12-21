# Build a comparison gallery

Build this gallery of new directions after the user reacts to the reference sketches. Create a new directory per round. Use stable IDs such as `A1` and `B2`. Supply one static, self-contained UTF-8 HTML/CSS file per ID, e.g. `A1.html`. Use inline styles, embedded images or SVG, and system fonts. Avoid scripts, network resources, relative dependencies and links. The previews are sandboxed and non-interactive. Fit the key scene inside the chosen common viewport. Build the functional prototype separately after selection.

Place `round.json` next to the views. Repeat the item for every surviving direction. The following is a format example. Use Korean for visible values.

```json
{
  "title": "Dinner reservations",
  "scope": "ux",
  "level": "high",
  "width": 1200,
  "height": 750,
  "reason": "The next alternative repeated the same seating decision.",
  "items": [
    {
      "id": "A1",
      "kind": "crossover",
      "name": "Seat map",
      "intent": "Keep a group together during the rush.",
      "approach": "Assign a party by choosing adjacent tables on a floor plan.",
      "inspiration": "Theater seat selection",
      "benefit": "Open tables are easy to locate.",
      "tradeoff": "Future arrivals are less prominent.",
      "parts": ["Table arrangement", "Arrival rail"]
    }
  ]
}
```

- `scope` is `ux`, `structure` or `visual`. `level` is `normal` or `high`. `kind` is `classic`, `extension`, `crossover` or `experiment`.
- Use `intent` for the need behind the user's feedback, `approach` for the changed assumption and resulting action, and `inspiration` for the reference IDs and principles you adapted. Describe a scenario-specific gain and cost in `benefit` and `tradeoff`.
- IDs use letters A–Z, digits, hyphens or underscores, beginning with a letter or digit. Reserve `GALLERY` for the output. Keep part labels specific, short and unique within each direction.
- Set `SKILL_DIR` to the absolute directory containing this skill's SKILL.md. With Node.js 18+ run the following from the round directory.

```sh
node "$SKILL_DIR/scripts/build-gallery.mjs" round.json
```

Open the generated `gallery.html` directly or on a task-local preview server. The builder performs structural checks and catches identical source files. Semantic diversity and visual QC remain your responsibility. If Node.js is unavailable, create an equivalent local comparison view using the same metadata and behaviors.

Check all thumbnails and full sizes. Test selecting a whole concept and a part from another, filtering to the selection, clearing it and copying a fresh summary. Picks persist locally per gallery when browser storage is available. Show the user how to paste the summary into chat and specify what to preserve or explore. No feedback is sent automatically.

The copied summary identifies whole concepts and part labels. Record later instructions about position, visibility or state beside that summary, with their original IDs. Preserve the original view files for the [handoff comparison](handoff.md). New rounds go in separate directories so someone following an old selection can still open exactly what they saw.
