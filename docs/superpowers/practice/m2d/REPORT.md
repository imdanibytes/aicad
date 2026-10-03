# M2d proof loop: report

Final round: 3

Criterion 1 (spec `2026-10-01-aicad-m2d-ai-facing-surface-design.md` §6): in the final round, every attempt of the three systematic M2 misses matches its conventional design (6 of 6), and both new parts match in both attempts (4 of 4). Each round: ten fresh practice agents (model `sonnet`), two attempts per part, from the public surface only (README, examples, CLI help, `aicad skill`, `aicad help lints`, `aicad catalog`); one fresh, strict scorer per round (model `opus`) against `PARTS.md` and every Check item of the skills each build lists; "partially" counts as no. Cap: three rounds.

## Rounds

| round | shelf_bracket | sliding_box | enclosure | spice_rack | storage_box | tally | systematic (of 6) | new (of 4) |
|---|---|---|---|---|---|---|---|---|
| 1 | 2/2 | 2/2 | 2/2 | 1/2 | 1/2 | **8/10** | 6 | 2 |
| 2 | 2/2 | 2/2 | 1/2 | 1/2 | 1/2 | **7/10** | 5 | 2 |
| 3 | 2/2 | 2/2 | 1/2 | 2/2 | 2/2 | **9/10** | 5 | 4 |

For comparison, the M2 practice run (before M2d) scored the same three systematic parts at 0 of 3, and a seed check re-ran two of them at 0 of 4 (`../m2/REPORT.md`, `../m2/seeds/REPORT-seeds.md`).

Scores per round: `round-1/SCORES.md`, `round-2/SCORES.md`, `round-3/SCORES.md`. The controller upheld every score in every round.

## Misses and revisions

| round | miss | class | revision (commit) |
|---|---|---|---|
| 1 | spice_rack-1: the cleat's load on a face nothing bears on | skill content | cleat ports and profile named in `mounting-and-bracing` (01a794f) |
| 1 | storage_box-2: hinge leaves on the back's outside and the lid's plywood edge | skill content | the leaves' faces in `making-joints`, a `hinged-lid` Check item (01a794f) |
| 2 | enclosure-2: drop-in lid clearance a param with no `gap()` | skill content (the skill contradicted itself) | `fitting-parts` table and item agree; lip `gap()` in `housing-electronics` (a943c74) |
| 2 | spice_rack-1: the loaded bottom in end rebates; rail 1/6 of the jar | skill content | a loaded bottom is a fixed shelf in a dado; rail height; a `front-rail` item (a943c74) |
| 2 | storage_box-1: mortises closed inside the back face; a support load on a raised panel | skill content, kit, lint | `wood.butt_hinge`; the `load-unsupported` lint (a943c74) |
| 3 | enclosure-2: no load stated at the board's support interface | skill content, lint | not revised (cap reached); next lever below |

Also revised between rounds (no miss of their own): M2.5 hardware and documented `Bolt`/`Insert` constructors, `Quantity.__abs__`, loaded ports exempt from `unused-port`, the `Plug`'s roof height and counterbore, `wood.rebate`'s direction, a labelled measure caret (01a794f); `load=` points into the face, the `load-across-layers` compression exemption confined to the face, custom bolts listing `fitting-parts`, `no_interference` accepting a `Tool`, lid items worded by lid kind (a943c74).

## Verdict

**Criterion 1 is not met.** Round 3, the cap, scored 9 of 10: the new parts 4 of 4, the systematic parts 5 of 6. The one miss (enclosure-2) is the board's load left unstated, following the `housing-electronics` example, which states none; it is skill content plus a missing lint, not outside scope.

What the loop did show: every miss in every round was fixed in the next round wherever it applied, and no revision regressed another part (all ten re-ran each round). The misses moved from structure (round 1: which faces carry loads and hinges) to finer conventions (round 2: joint seating, rail height, clearance evidence) to one omitted declaration (round 3).

**Next lever** (for the user's decision; Task 9 waits on it): state the board's load in the `housing-electronics` example and steps and add an enclosure line to its items; add a `load-unstated` lint (a part jointed by a hardware hole pattern with no loaded face port at that interface); longer term, the intent-level API, where jointing a part by its pattern implies its load path.

## Friction

The rounds named 17 + 26 + 29 friction items; rounds 1 and 2 are numbered into `../../friction-log.md` (45–85); round 3's are in `round-3/SCORES.md` and go to Task 8.

## Note added after the loop (2026-10-03)

The `load-unstated` lint added after the loop (commit d2c5743) fires on round 3's enclosure-2, as intended, and also on **round 1's two enclosures**, which round 1's scorer marked yes: they too state no load where the board sits on its standoffs. Round 1 was scored before round 2's ruling on loads (a part carried on a hole-pattern port states its load on a face port at the same interface). Under that later ruling round 1 would have scored 6 of 10, not 8. The verdict above (criterion 1 not met) does not change; the recorded scores are left as their scorers wrote them.
