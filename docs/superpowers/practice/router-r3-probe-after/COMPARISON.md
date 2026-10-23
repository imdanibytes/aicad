# R3 after-probe against its baseline

Two fresh Sonnet agents were given the same brief (`BRIEF.md`) and the same starting project: `examples/router` at master `bca81a5`, without its variants. Each ran in its own worktree:

- the **baseline** on master `bca81a5`, before R3;
- the **after-probe** on R3 at `5989488`, which has every task and fix batch and the final review's fixes.

Both ran side by side, alongside a third of the full suite. The load average was 0.9 at the start and 2.3 to 4.5 during the runs. Every figure below comes from `evals/probe_runs.py` (each folder's `metrics.md`), priced at Sonnet-class list prices.

| | Baseline (master) | After (R3) |
|---|---|---|
| Tool calls | 47 | 63 |
| Wall time | 45m 21s | 39m 30s |
| aicad builds and tests | 13 builds, 15m 00s | 17 builds and 1 test, 21m 20s |
| Lookups (missed) | 17 (0) | 23 (0) |
| Failed builds | 4 | 4 |
| Final checks passing | 332 | 333 |
| Stuck points | 9 | 9 |
| Tokens: input, cache writes, cache reads, output | 90; 443,471; 4,806,765; 31,882 | 122; 199,036; 8,802,026; 69,014 |
| Cost, API-equivalent | $3.58 ($1.09 of it cache rewrites after long builds) | $4.42 |

## What changed in what the agents could do

**The dial readings.** This is the brief's new item, and the two probes reached opposite conclusions about the same machine.
- **The baseline** compared the dial with R2's wide bands by hand. Inside them, X and Z read "fine", and only Y read outside. It had to take the cutter out of a `tip=cutter.nut` loop by hand.
- **The after-probe** put the tip at the collet's nut, which aicad accepts. R3's narrower bands put X and Y beyond even their soft ends (1.43× and 1.39×), while Z sat inside its band. From that it concluded that the model misses a radial compliance at the spindle. It fitted one by hand, a nose of about 0.9 N/µm, and used it in its accuracy answer. In short, R3's tighter bands turned the dial into a finding.
- **`measured=` refused every direction.** It said the dial can't read the joints (R3 Task 8's swing refusal), because on this router they swing the tip by only 5 to 10µm across 0.3× to 3×. The probe wanted the gap and the omitted term the readings imply, and never reached the `calibration-out-of-range` message that gives them. This is fixed before merge (below).

**Resonance.**
- **The baseline** had only Rayleigh's upper bound (≤ 45.6Hz) and could only say that the lowest mode is at most that.
- **The after-probe** read the lumped mode, 39.6 to 41.2Hz, with Dunkerley's lower bound at 24.6Hz, and argued that tooth passing (200Hz) is 4.9× above it.
- Both asked for more modes, damping and stability lobes, which are out of R3's scope.

**Design.**
- **The baseline** thickened the base to 20mm and the left upright to 25mm, added two feet for its heavier base, and fitted a 20mm stub cutter. It kept 30N and promised ±0.1mm in wood, with X's far corner marginal.
- **The after-probe** fitted a 26mm stub and a 16mm base, specified a preloaded nut, and lowered the finishing design forces to 10N in wood and 4N in aluminium, with a separate roughing check at 30N to 0.25mm. Its bands pass even at their soft ends.
- The two lowered different things. The after-probe's design changes are smaller because R3's plate superelements no longer price the uprights and base at R2's wide plate band.

**Cost.** The after-probe took 16 more calls (+34%) and cost 23% more, mostly because it built more (17 builds and a test, against 13). Its wall time was shorter: the baseline lost $1.09 to cache rewrites while its slower R2 builds ran (320 to 564s for a tip_ok under load).

**Contamination.** Both saw one line from `examples/router` in an `aicad help --find` result, and neither opened the file. This is the same condition as R2's probe.

## Stuck points and what became of them

| # | After-probe stuck point | Fate |
|---|---|---|
| 1 | The dial was refused with "can't read the joints", with no gap and no omitted terms | **Fixed before merge.** The swing refusal now also compares the reading with the band and ranks the omitted terms with the stiffness each would need. Fitting a named omitted term is the design question put to the user. |
| 2 | The nose term is not added at a nut tip | **Fixed before merge** (the same batch): the nose term and its break-even read at a nut tip, and the help names `tip=<head>.nut` as a dial at the collet. |
| 3 | The missing compliance has no location | Partly answered by 1. Locating it is a carry-over. |
| 4 | Z is only at its lowest in the default poses | Carry-over: Z high in the default pose set, and a per-pose table. |
| 5 | Only the lowest mode | Out of scope (§9): N modes, damping, lobes. |
| 6 | No small-engagement force model | Carry-over. |
| 7 | No preloaded nut in the catalogue, and `drives` ignores its drag | Carry-over (the catalogue and drives). |
| 8 | `help --find` shows lines from examples | Known (R2). |
| 9 | Hard-coded router geometry | The example's style. F1 owns `examples/router`. |
