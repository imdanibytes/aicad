# Seed check: are the three author misses noise or systematic?

A diagnostic after the M2 practice re-run (not part of its verdict, which stands at 8 of 12 in `../REPORT.md`). Each of the three parts scored as author misses was re-modelled twice by new fresh agents from the same docs (`<slug>-1/`, `<slug>-2/`, reports `REPORT-<slug>-<n>.md`), and scored by a fresh scorer that modelled none of them, by `../REPORT.md`'s method.

| slug-n | builds / checks | verdict | key finding |
|---|---|---|---|
| shelf_bracket-1 | yes / 4 of 4 | **no** | no shelf fixing, no ports; docstring "modelled as mounted", gusset rising from the shelf leg |
| shelf_bracket-2 | yes / 5 of 5 | **no** | the `shelf` port is `base.end`, the face the gusset and upright stand on; shelf holes only work turned over |
| pipe_flange-1 | yes / 4 of 4 | **yes** | slip-on: bore 34mm over the 33.7mm pipe, straight hub; D 115, K 85, 4 × 14mm, raised face 68 × 2mm |
| pipe_flange-2 | yes / 2 of 2 | **yes** | slip-on, bore 34.5mm; same bolting; holes on the centre lines (immaterial alone) |
| sliding_box-1 | yes / 20 of 20 | **no** | bottom now in a groove; corners still butt joints ("not modelled as a separate joint feature") |
| sliding_box-2 | yes / 24 of 24 | **no** | bottom in grooves; corners butt joints, not mentioned |

(Both flanges are labelled EN 1092-1 type 01, a plate flange; with a hub they are type 12. A naming slip.)

## Per part

- **shelf_bracket — systematic (3 of 3).** All three model the shelf interface upside down. All copied `examples/wall_bracket.py`'s code nearly line for line but not its prose ("printed base down, mounted the other way up"), whose reason is FDM printing; for SLS ("needs no supports and no bed face") the reason vanishes and the modelled pose is taken as the mounted pose. No report mentions orientation as a choice: the convention was never noticed, not skipped. Causes: no process-neutral rule that the gusset goes under the shelf; no SLS/CNC guide, so no `guides:` line; nothing flags a port on a face that other features stand on.
- **pipe_flange — noise.** The original's weld-neck label with a straight neck did not recur; both seeds chose a slip-on, for which a straight hub is right. The numbers were recalled correctly in all three attempts.
- **sliding_box — systematic for the corners (3 of 3), noise for the bottom (1 of 3).** All three read woodwork-casework (the seeds cite it; the builds print its `guides:` line). Its sentence "four walls joined at the corners (mitres, finger joints or dovetails), a bottom in a groove" was followed where cheap (a bottom groove is the same `Extrude(cut=True)` as the lid groove) and skipped where it has no idiom (no worked box-corner joint anywhere; finger joints mean patterned end cuts on four boards). Nothing in the tool reports butt corners.

## Judgement

Systematic for two of three. The levers differ:
- **shelf_bracket:** guidance content and delivery (a process-neutral rule reached for any process, or an SLS/CNC guide the build points to), then tool feedback (a lint for a port on a face that features stand on).
- **sliding_box:** the cost of expressing the convention (a worked box-corner joint idiom, or a joinery kit), as the rounded-section idiom moved gridfinity_bin.
- Both: `TASKS.md`'s lines omit items the scorer holds agents to (the shelf fixing, the corner joints), so the agents self-score against a shorter list; pushing a guide's checklist into the build output would put author and scorer on one standard.

Re-running the bracket and the box unchanged would most likely miss the same way again.
