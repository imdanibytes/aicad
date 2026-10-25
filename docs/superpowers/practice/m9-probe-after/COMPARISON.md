# M9 shop-drawing probe: baseline against after

The same brief (`BRIEF.md`) ran twice in a fresh worktree on a copy of `examples/router`:

- **Baseline:** master e95e40c, before M9. Its folder is `../m9-probe-baseline/`.
- **After:** the drawings branch at 36f1e71, which is fix batch 7, before the final review's two fixes and fix batch 8.

The figures come from `uv run python -m evals.probe_runs` over the two transcripts. They are in `metrics.md` and `metrics.json`, priced at $3/M input, $15/M output, $3.75/M cache writes and $0.30/M cache reads, as API-equivalent costs.

| | baseline | after |
|---|---|---|
| Tool calls | 41 | 72 |
| aicad calls | 10 | 19, of which 12 are `aicad drawing` (5m 47s) |
| Lookups, missed | 11, 0 | 7, 0 |
| Tool errors / failed builds | 2 / 0 | 1 / 1 (one of its own `drawing()` edits, see below) |
| Wall time | 6h 44m (skewed by a stuck wait loop) | 22m |
| Cost, API-equivalent | $2.65 | $3.43 |

The after run made more calls. The extra calls went to drawing every part, editing the design to add dimensions, and checking the sheets; none went to building sheets by hand.

## What changed for the user

- **Part sheets.**
  - Before: the agent drew all 24 sheets itself with matplotlib, from the STEP and the hole CSV. Its hand-placed balloons were checked "by eye only", and positions were tabulated, not dimensioned.
  - After: aicad drew every sheet as PDF, SVG, PNG and DXF with one command. Each has HLR views, overall sizes, every hole located by ordinates or a hole table, thread, tap-drill, counterbore and H7 callouts with limits, and an ISO 2768-m title block.
- **Assembly drawing.**
  - Before: four renders, an exploded iso whose balloons were build steps, and a parts list typed by hand.
  - After: `aicad drawing --assembly` gave an iso with BOM-id balloons and the 79-row BOM table on 2 A3 sheets. The 9 rows not in view were listed.
- **The tapped-hole answer.** Both runs got it right: 8 tapped holes on P18, which are 2 M4 THRU, 4 M5 THRU and 2 M3 blind. After M9, the agent read the answer off P18's drawing and the hole table, and added which face is +Z.
- **Errors were refusals, not crashes.** The three diagnostics the after run hit were all correct and pointed at the fix:
  - `not-measurable` for an absorbed face;
  - `unknown-role` for a `drawing()` pasted into `build()`;
  - `bad-drawing-args` for two coplanar faces.

## Stuck points after M9, and what happened to them

| Stuck point | Disposition |
|---|---|
| Body geometry (walls, ribs, bosses, steps, the base notch) not dimensioned, and `undimensioned-feature` silent about it | Fix batch 8: a new `undimensioned-body` info. It fires on a body joined from several solids unless a declared `Dim` names each one, and it shows on the sheet and in `drawings.md`. On the router it fires for 13 parts. Automatic step and wall dimensions are a carry-over. |
| Automatic A3 1:5 accepted overlapping hole labels on P01 and P02 | Fix batch 8. The texts did not overlap; the ids ran together, 0.4–0.8mm apart. Crowding (an id under 1.5mm from another text, an id as near a neighbour's hole as its own, two hole marks touching) now counts as a failed placement, so the scale search climbs. P01 and P02 now come out at A2 1:2, and anything still crowded is listed in the drawing's notes. |
| A declared `Dim.distance` repeated an automatic one ("53" twice on x.bed) | Fix batch 8: a declared dimension replaces the matching automatic one. |
| P14's hole id "A1" floats below the view | Fix batch 8. |
| `aicad inspect` doesn't show a hole's thread or list clip-mount holes | Carry-over: the drawing and the hole table answer it. |
| Clip-mount M3 taps drilled only as deep as the thread ("thread 6, drill 6") | Carry-over, a model issue that predates M9. The baseline saw it too. |
| Callouts say "from -Z (far side)" but not which physical face that is | Carry-over: name the face from the shop frame. |
| Assembly cable rows read "length unread: the build ran no checks" | Fixed in the final review: `aicad drawing --assembly` now runs the checks, so its row ids are the pack's. |
| Revision not `+dirty` after editing lib/ | Not M9: the probe's copy is untracked in git. |
| No single combined PDF | Carry-over. |
