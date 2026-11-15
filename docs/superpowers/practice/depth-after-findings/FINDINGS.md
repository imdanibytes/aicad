# After-probe (E8): the three objects again on the mechanism engine (master 2a67f56f, 2026-11-15)

The mechanism engine (spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md`, steps E1-E7) is on
master. Three fresh agents, with no prior aicad context and told not to read the first attempt, built the same three
briefs (`depth-after-*-probe/BRIEF.md`, the same `depth-common-howto.md`). Reports: `depth-after-*-probe/REPORT.md`;
metrics: `metrics.md` (`evals/probe_runs.py`, same prices). Baseline: `../depth-findings/FINDINGS.md` and
`metrics.md`, on 4648f18.

| | Blower before | Blower after | Caliper before | Caliper after | Lamp before | Lamp after |
|---|---|---|---|---|---|---|
| Result | ok 25; spin proved over 30° only | ok 23; full turn proved by envelope; BLDC sized | ok 26 | ok 47 | ok 32+2; balance, springs, cable by hand | ok 23; balance_ok, springs_ok, cables over both arms, turns of both arms |
| Tool calls | 97 | 93 | 66 | 74 | 95 | 115 |
| Wall time | 1h13m | 26m | 21m | 25m | 50m | 1h47m |
| In aicad commands | 16m (+42m waiting) | 6m39s | 4m57s | 6m34s | 21m | 38m43s |
| Failed builds | 5 | 6 | 7 | 12 | 15 | 18 |
| Lookups, missed | 41, 3 | 36, 1 | 45, 2 | 42, 2 | 58, 1 | 59, 6 |
| API-equivalent cost | $9.41 | $7.99 | $6.00 | $5.81 | $8.14 | $15.72 |

## What the engine fixed

- **The rotor.** The blower's full-turn clearance is proved by the revolved envelope in seconds (closest 1.96mm),
  where the first run proved 30° in 259s and timed out on 360°. The motor's shaft turns with the wheel. The motor is a
  catalogue BLDC sized by `drives_ok` on the Spin with a `FanLaw` load. Wall time fell from 1h13m to 26m.
- **The lamp is checked in aicad.** Two nested linkages in one `turns_ok`, `balance_ok` (2.8% and 3.8%, with the
  tension band), `springs_ok` at 144 poses, and `cables_ok(by=[lower, upper, tilt])`. The first run did all of these
  by hand or not at all (balance in an outside optimiser, the cable on its own grid script, the springs left out of
  the sweep).
- **The caliper** was not a mechanism brief, and is level: more checks (47), same cost.

## What is still wrong (ranked)

1. **The lamp's both-arm sweep is far too slow: 12-15 minutes per run** (sweep 2169-2584s of check time; the lower
   arm alone 191s). It cost the lamp agent most of its 1h47m and $5.38 of cache rewrites, and it hit the 600s
   timeout twice. Each cable change needed another run. This is the grid of two coordinates times every pair (links,
   nine shoulder bolts, two springs re-solved at each pose, the flex). Needs: a coarse pass first, only pairs that come
   near sampled fine, progress output, and a cheaper re-solved member.
2. **cables_ok's `clear` and turns disagree.** cables_ok passed a span that the both-arm sweep then found touching a
   bolt head. And sweeping one arm alone gives a false clash, because the nested linkage and springs are left where
   built: a lone sweep of an outer arm should carry what rides on it.
3. **balance_ok suggests springs that can't be made** (18.6N initial tension, about 230MPa against an 80MPa band). The
   fix should respect the spec's own limits; the lamp agent wrote a constrained search instead.
4. **Bought hardware still has no mass** (inserts, set screws), so the blower's balance check needed hand moments.
   Catalogue shoulder bolts declare no fit class, so `fits_ok` refuses them (the caliper's seals also confuse
   `fits_ok`).
5. **Missing vocabulary**, each costing one agent a workaround: square-section piston seals, post-mount positions,
   bolt property classes (8.8), set screws onto a shaft, an L-key in `reach`, LED and switch parts, a tie point for a
   cable on a bar, a tip-over check for a free-standing object (`stands_ok` wants feet on links).
6. **Hole placement surprised the lamp agent three times:** `Holes(...).through(datum)` with no `at=` drills at the
   face's centroid, not the datum's origin, and `at=` is absolute.
