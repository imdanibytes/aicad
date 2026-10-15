# R2 after-probe against the R2 baseline

Both runs had the same brief and the same starting project, `examples/router` at `d5d9dd7f`. Both used the same model (Sonnet), each as a fresh agent in its own worktree pinned at one commit. `examples/router` and the other probes were off limits.

- **Baseline:** master `e220b97b`, before R2.
- **After-probe:** branch `r2` at `e66229a4`, which is every R2 task and fix batch.

On R2's code the starting project fails one new machining error: a 0.076mm wall between two tapped holes in the base. That is R2's CNC lints finding a real defect, and the brief's "machinable parts" item covers it.

Figures come from `evals/probe_runs.py` (`metrics.md` beside each report). Costs are API-equivalent at Sonnet-class list prices, and both are floors, because the analyser undercounts output tokens.

## The numbers

| | Baseline (master) | After (R2) |
|---|---|---|
| Tool calls | 84 | 111 |
| Wall time | 32m 04s | 39m 56s |
| Builds, tests, renders, exports | 7m 08s (22% of wall) | 16m 21s (41%) |
| Lookups (missed) | 39 (2) | 35 (1) |
| Failed builds | 11 | 7 |
| Final checks passing | 318 | 327, with 27 `short-engagement` warnings (the baseline has them too) |
| Cold `aicad test` (controller) | 59s | 136s, at load about 2 (each `tip_ok` check solves 9 poses at 4 band ends) |
| Cost, API-equivalent | $6.89 | $8.90 |
| For scale: R1's after-probes (a different brief) | 57 to 68 calls | |

**The after-probe took more calls and more time, and did more with them.**

- **The baseline** spent its run writing its own 400-line beam-and-spring model, and judged the plates' machinability by eye.
- **The after-probe** designed with aicad's own checks. It:
  - ran `tip_ok` on four load cases;
  - changed the design five times, each on the term `tip_ok` named;
  - cleared every CNC error;
  - verified its build order with three ordered `reach(..., without=[...])` checks taken from aicad's own suggested removal orders.

Builds take a bigger share of the wall time because `tip_ok` is real work: about 12s a check.

## Plan Task 13's scoring, point by point

| Criterion | Result |
|---|---|
| `tip_ok` run with a stated tolerance and a force from `cutting_force`, with no stiffness typed by hand | **Met.** Four checks: wood finish at 20N against 0.1mm, wood rough at 30N against 0.1mm, aluminium finish against 0.05mm, aluminium skim against 0.025mm. Every force comes from `cutting_force` (hardwood or 6061, on the DC52's runout), with its spread stated. The baseline had no tip check and built its own solver. |
| The tip reported as a band, with its top terms and omissions as aicad printed them | **Met.** For each axis it gives the band, the centre, the worst pose and the deciding terms. It also names what's unmodelled: the spindle nose, with its 0.46 N/µm break-even, motor holding and joint torques. It notes that `tip_ok` is uncalibrated, as aicad says (11% to 2× off measured). |
| A design or tolerance change where the verdict failed or straddled, saying which | **Met.** Every axis straddled at first. The after-probe then made these changes, each driven by `tip_ok`'s deciding term: a 2-flute stub cutter 32.8mm out of the collet, a 20mm base with six feet, a 25mm left upright, a 17mm right upright, and preloaded nuts (play was 56µm against a 25µm allowance). Where X still straddles at 30N roughing, it promises a 0.3mm roughing allowance. It promises ±0.025mm in aluminium only for skim passes, which is a tolerance change with its reason. |
| CNC lints clean, or allowed with a reason | **Met.** Every `cnc` error is gone, the 0.076mm wall included. One `cnc-tap-depth` is allowed with a reason. Its setups are explained per plate. |
| Every screw reached, those under payloads in verified `without=` states, the build order stated | **Met.** Three ordered `reach(..., without=[...])` checks follow aicad's verified removal orders, backwards, and the 5-step build order is stated in full. The baseline proved three states by hand, with no ordered check. |
| Tool calls, stuck points, build times, tokens and cost, against the baseline | 111 calls against 84; 12 stuck points against 9; build share 41% against 22%; $8.90 against $6.89. Both runs are above R1's 57 to 68 calls (a different brief). |

## The two designs' tips

| | X | Y | Z |
|---|---|---|---|
| Baseline as received, its own model, 30N (one value) | 57µm | 38µm | 26µm |
| After-probe as received, `tip_ok`, 30N (band) | 48–280µm | 45–183µm | 24–101µm |
| After-probe's final design, `tip_ok`, wood rough at 30N | 27–127µm (straddles) | 27–84µm | 20–53µm |
| After-probe's final design, `tip_ok`, wood finish at 20N | 18–87µm | 18–56µm | 13–35µm (all pass) |

The baseline's single figures fall inside `tip_ok`'s bands for the same starting machine. Both runs found the cutter's stickout, the uprights' weak-way bending and the base the main terms, and both thickened them. Only the after-probe could name the X plate's short-span bending, the preloaded nut's play and the spindle nose's break-even, because `tip_ok` printed them.

## Stuck points, and R2's ones

The plan says a stuck point that is R2's gets fixed, with its test, before the merge, or is named a carry-over with its reason.

| # | Stuck point | R2's? | Plan |
|---|---|---|---|
| 1 | One worst pose per direction, with no per-pose table or corner figures | Yes (`tip_ok`'s report) | Carry-over: a per-pose table under `--checks` |
| 2 | A light cut's peak (20–26× its mean) decides aluminium, but the verdict line hides it | Yes | Fix before merge: show the cutter's peak in the verdict and load line |
| 3 | `cradle_x` ignores `EndMill(insert=)` | The router example's | Fix before merge |
| 4 | `play=0*mm` on a replaced `BallScrewSpec` crashes ("'Quantity' object has no attribute 'source'") | Yes (R2 reads `play`) | Fix before merge: a coded `bad-card` naming `sourced(...)` |
| 5 | `cnc-setups` names axes but not the faces or features that force them | Yes | Fix before merge: name the features that force each setup |
| 6 | No bulk way to set tap depths | Partly | Carry-over |
| 7 | A spoilboard's 36 clamp holes count as its fastening screws; clips' screws aren't fasteners; nested exports; no written build-order list | Partly (`reach` states) | Fix the clamp-hole counting before merge (only `.fix`-style fastening counts). The build-order list goes to F1, the fab pack. |
| 8 | `holds` needs a hand-listed path; `ill-conditioned` until the nut, screw and BK10 were added; no numbers on a pass | Partly | Fix before merge: the `ill-conditioned` message names the missing drive parts. The rest is a carry-over. |
| 9 | Feet placed by hand as the mass grew | No | Carry-over |
| 10 | Spindle nose and motor holding unpublished | No | Data gap |
| 11 | Output volume: about 60 `cnc-*` info lines | Partly | `--brief` exists, but the agent didn't find it (as in W2's probe). Carry-over: discoverability. |
| 12 | `--only tip_ok` is `unknown-check`, because checks are named by `name=` | Yes | Fix before merge: `--only`/`--skip` also match the check function's name |

**Contamination note:** `aicad help --find` showed snippet lines from `examples/router` (a preloaded double nut, cutter choice). The agent says it opened nothing there. This is the same condition as W2's probe.
