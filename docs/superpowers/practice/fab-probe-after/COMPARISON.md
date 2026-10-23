# F1 after-probe against the baseline

The same brief (two lines differ: the SHA line and the work folder, as Decision 26 says) and the same starting project (`git archive 07c99c77 examples/router`, with none of Task 11's declarations). One fresh Sonnet agent each, on this 4-CPU cloud box. Figures are from `evals/probe_runs.py` (`metrics.md` beside each), priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices, API-equivalent).

| Measure | Baseline (master `07c99c77`) | After (f1 `006e042`) | Target (plan Task 12 step 5) |
|---|---|---|---|
| Files the brief asks for written by aicad | STEPs (in assembly axes, named by path), the tray STL, a flat assembly STEP and the cables' cut list; the BOM, hole tables, rail/screw cut list and 29-step build order by the agent's own scripts and hand | **every file**, by one `aicad export parts/router.py --format fab`; none by hand | all by aicad ✓ |
| Numbers it reports that are aicad's | check results aicad's; fastener counts, hole tables and the order the agent's | every number from the pack | all aicad's ✓ |
| Tool calls | 111 | **13** | under 111 ✓ |
| Stuck points | 10 | **6** (below) | under 10, none of baseline 1-6 ✓ |
| Wall time | 33m 45s | **7m 23s** (6m28s of it the export) | — |
| Cost, API-equivalent | $8.01 | **$0.68** | — |

## The after-probe's stuck points

None is one of the baseline's 1 to 6 (no BOM export; no hole tables; machined STEPs in assembly axes; STEP names are paths; cut lists only for cables; no build order).

1. **Clip screw lengths "to suit".** The HT_MB4A's base thickness is unpublished. GAPS.md names the fix, `ClipSpec(base=)`. Carry-over 2 (a fetched sheet), and carry-over 1 for the clip screws being outside the build order.
2. **No stock length for rails and ball screws.** The cut list gives the lengths to cut (500/450/240mm rails, 428/410/198mm screws), and GAPS.md says the catalogue has no stock length to cut them from. New carry-over: stock lengths for rails and ball screws in the catalogue.
3. **JST XH crimp contact.** Carry-over 3.
4. **No extrusions or T-nuts.** This router has none. Not a gap: the brief's wording is generic. BOM row F17 says "washers: 0, none in the model".
5. **The build order is a default.** The starting project declares no `build_order`, so the order is aicad's own (Decision 3), verified at every step. A designer's order is one `yield build_order(self, order=[...])`; `examples/router` declares its own. Not a defect.
6. **Square brackets in a file name** (`P16-brackets_l[0].step`). **F1's, fixed** before the merge: pack files now read `P16-brackets_l_0.step`, with a test (`tests/test_f1_shop_frame.py`, and `tests/test_f1_router.py` asserts no bracket in any pack file name).

The agent's "things a builder would trip over" list:
- The default order's step 61 sets the X gantry on with no screw until the foot brackets. This is carry-over 4 (a held-up check). `examples/router`'s declared order bolts it down at the next step.
- Its "version mismatch" note is the README stamping the commit the export ran on (`441f1e2`, the probe brief's own docs commit on top of `006e042`), which is right.

## Hole tables in the shop frame

The baseline's 18 hand tables (`u, v` from each part's min corner, on its axis) are compared with the pack's tables under the 48 signed axis permutations in `tests/test_f1_router.py::test_every_probe_hole_table_lines_up`. All 18 line up, every row within 0.01mm and of the same Ø. Counted per instance, both sides have 425 holes: the probe's 417 plus the 8 clip taps it could not see. Alike instances now share one table (16 tables, 410 rows).
