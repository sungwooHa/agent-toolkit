# Build a comparison gallery

Build an offline comparison gallery for **every** round — Round 1 raw materials and every subsequent synthesis/re-divergence round. Create a fresh directory per round (for example `round-1/`, `round-2/`, ...) so earlier rounds remain intact and auditable. Use stable IDs such as `R1-A1`, `R2-A1` or `A1`, `B2`. Supply one static, self-contained UTF-8 HTML/CSS file per ID (e.g. `A1.html`). Use inline styles, embedded images or SVG, and system fonts. Avoid scripts, network resources, relative dependencies and links. The previews are sandboxed and non-interactive. Fit the key scene inside the chosen common viewport. Build the functional click prototype separately after selection.

## Lightweight raw-material memos and blind presentation

- Show a concise **목적 / 장점 / 한계(트레이드오프)** memo on every card so the user can quickly spot strengths to remix without opening each collapsed section.
- **Never expose AI recommendation rankings, scores, star ratings or "recommended" badges before user evaluation.** Present candidates in a neutral order (for example grouped by family or neutral IDs), never sorted by AI preference. Hide worker, model and specialist-skill identity during comparison.

## `round.json` format

Place `round.json` next to the views. Repeat the item for every passing direction. Use Korean for visible values.

```json
{
  "round": 2,
  "title": "저녁 예약 화면",
  "scope": "ux",
  "level": "high",
  "width": 1200,
  "height": 750,
  "reason": "1라운드에서 선택한 빠른 시작 순서를 유지하면서 미선택 안의 종료 시각 개념과 역발상 변주를 결합했습니다.",
  "carriedNotes": "유지: 시작 시각 기준 정렬, 기존 헤더·복귀 경로 / 제외: 달력 격자",
  "items": [
    {
      "id": "R2-A1",
      "kind": "crossover",
      "name": "좌석 배치도",
      "intent": "피크 시간에도 일행이 나뉘지 않게 인접 테이블을 바로 배정한다.",
      "purpose": "피크 시간에도 일행이 나뉘지 않게 인접 테이블을 바로 배정한다.",
      "approach": "평면도에서 붙어 있는 빈 테이블을 직접 눌러 일행을 배정한다.",
      "inspiration": "극장 좌석 선택",
      "benefit": "빈자리 위치와 인접 여부를 한눈에 파악한다.",
      "tradeoff": "이후 도착 예정 팀과의 시간 겹침은 덜 드러난다.",
      "basedOn": ["R1-A1 전체", "R1-C2 인접 표시"],
      "parts": ["테이블 배치도", "도착 예정 레일"]
    }
  ]
}
```

- Required round fields: `title`, `reason`, `scope` (`ux`, `structure` or `visual`), `level` (`normal` or `high`), `width`, `height`, `items`.
- Optional round fields (backward-compatible): `round` (positive integer or label such as `"라운드 2 · 융합"`), `carriedNotes` (short summary of preserved keeps/exclusions from earlier rounds).
- Required item fields: `id`, `kind` (`classic`, `extension`, `crossover` or `experiment`), `name`, `intent`, `approach`, `inspiration`, `benefit`, `tradeoff`, `parts`.
- Optional item fields (backward-compatible): `purpose` (overrides the visible `목적` memo line; falls back to `intent` when omitted), `basedOn` (array of earlier round IDs/parts combined into this candidate).
- Forbidden pre-evaluation fields: `rank`, `ranking`, `score`, `recommended`, `recommendation`. The builder rejects them to prevent AI recommendation bias before user review.
- IDs use letters A–Z, digits, hyphens or underscores, beginning with a letter or digit. Reserve `GALLERY` for the output. Keep part labels specific, short and unique within each direction.

## Build and verify

Set `SKILL_DIR` to the absolute directory containing this skill's `SKILL.md`. With Node.js 18+ run from the round directory:

```sh
node "$SKILL_DIR/scripts/build-gallery.mjs" round.json
```

Open the generated `gallery.html` directly or on a task-local preview server. The builder performs structural checks, catches identical source files and blocks AI ranking fields. Semantic diversity and visual QC remain governed by [Stage 3 blind critique](critique.md). If Node.js is unavailable, create an equivalent local comparison view using the same metadata, visible 목적/장점/한계 memos and neutral presentation.

Check all thumbnails and full sizes. Test selecting a whole concept and a part from another, filtering to the selection, clearing it and copying a fresh summary. Picks persist locally per gallery when browser storage is available. Show the user how to paste the summary into chat and specify what to preserve, remix or explore in the next round. No feedback is sent automatically.

The copied summary identifies whole concepts and part labels alongside the round label (when set). Record later instructions about position, visibility or state beside that summary, with their original round and ID. Preserve all original view files across every round for [handoff comparison](handoff.md).
