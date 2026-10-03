# M2d twelve-part re-run: report

Criterion 5 (spec `2026-10-01-aicad-m2d-ai-facing-surface-design.md` §6): the full M2 practice set (12 parts), re-run once more, scores at least 9 of 12, each miss naming a gap outside scope. Run once (M2d plan, Task 9): a miss is reported, not re-run.

Method: the twelve tasks of `TASKS.md` (the M2 set, three statements fixed: the knob's and the enclosure's sizes, the bookshelf's wording), modelled by three fresh practice agents (`sonnet`, one per tier) from the public surface only (`REPORT-tier1.md`, `REPORT-tier2.md`, `REPORT-assemblies.md`); scored by one fresh, strict scorer (`opus`) against each task's conventional design and every applicable Check item of every skill the build lists, "partially" counting as no (`SCORES.md`); the controller checked each inside-scope miss at its source.

## Result

| # | slug | scorer | miss (class) |
|---|---|---|---|
| 1 | wall_hook | yes | – |
| 2 | cable_clip | yes | – |
| 3 | hex_organizer | no | size labels (outside: text, spec §10 "Later") |
| 4 | gridfinity_bin | no | the stacking lip is not the standard's (inside: skill content) |
| 5 | knob | yes (copied) | – |
| 6 | shelf_bracket | yes | – |
| 7 | pipe_flange | no | the raised face's edge left sharp (inside: author); hub sizes from memory (inside: skill content) |
| 8 | pillow_block | yes | – |
| 9 | picture_frame | yes | – |
| 10 | sliding_box | yes | – |
| 11 | bookshelf | yes (copied) | – |
| 12 | enclosure | yes | – |

**9 of 12.** Every part builds with every check passing, no `error` or `deprecated` diagnostic, three narrow allows.

## Verdict

**Criterion 5 is not met.** The count is met (9 of 12), the scope condition is not: two of the three misses are inside M2d's scope.

- **gridfinity_bin:** the agent placed the lip's upright at the foot's inset, so a stacked bin nests with no clearance and stands 1.1mm high. The cause is ours: `working-to-a-standard`'s `numbers.md` listed the lip's steps in reverse order and did not say where the lip sits (checked against gridfinity-rebuilt's `STACKING_LIP_LINE`).
- **pipe_flange:** the raised face's outer edge is left sharp (`machining-parts/edges`, the author's), and the weld neck's hub came from memory (52mm base, 28mm long, 3.2mm wall, against the standard's 46, 40 and 2.6mm), because `numbers.md` had no hub row though the skill's own table said it did.

Both skill-content causes were fixed after the run (commit 562dbc1), and `machining-parts/edges` now names a turned part's rim, raised face and bore mouths. The verdict stands as scored.

Two of the nine yeses are copied from `examples/` (the knob and the bookshelf), as in the M2 re-run; they are scored on their results. Three of the scorer's judgement calls (the pillow block's options and setups, the picture frame's allow) would each lower the tally if overruled, never raise it.

## Against M2

| run | conventional | misses inside scope | edit→build cycles |
|---|---|---|---|
| M2 re-run (before M2d; `../../m2/REPORT.md`) | 8 of 12 (5 by its first scoring; then the gridfinity bin and the enclosure re-run once after guide fixes, and the bookshelf overruled to yes) | 3 (shelf bracket, pipe flange, sliding box) | 1–4 |
| M2d re-run | **9 of 12** | 2 | 1–13 |

The M2 re-run's three systematic structural misses all pass here: the shelf bracket (an arm under the shelf, a gusset below, a shelf fixing), the sliding box (named corner joints, a grooved bottom) and the enclosure (the socket reached, a screwed lid). The bookshelf's task reading is fixed. What remains is finer: a standard's number given wrong or not given, and one unbroken edge. The scorer was stricter than M2's, scoring every applicable Check item.

## Friction

The scorer's de-duplicated list is in `SCORES.md`; it is numbered into `../../../friction-log.md` from 105, each item fixed or deferred.
