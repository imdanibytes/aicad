# One motion state (W2): plan

Spec: `docs/superpowers/specs/2026-12-17-aicad-one-motion-state-design.md`. Branch `claude/project-thread-37z12x`.
OCCT block 860-869. Each task: an implementer, then a reviewer; affected tests green (`tools/affected_tests.py --run`)
before the next. Merge to master after T6 (the core), again at the end.

| Task | What | Spec | Status |
|---|---|---|---|
| T1 | `mech.tie`; `Mech` closed over ties (free coordinates, `values`, labels); a tied `Swing` with no range | 2.1, 2.2 | done, edd460b9 |
| T2 | `CamDrive` loses `by=`/`ratio=`/`timing=`; `TimedKind` deleted; callers (engine, rigs, help) move to `mech.tie` | 2.1 | done, ca6340a1 |
| T3 | The tied sweep: `turns_ok` over the closed state; `RigidSweep.turning` bound in the kernel; lists with cam drives | 2.3 | done, 85fa98b3 |
| T4 | Held bodies (belts, members) re-solved in every sweep and every animation frame | 2.4 | done, 3438f182 |
| T5 | The engine: pulleys carried, outer rotor and pump tied, belt off the pin, springs as members, allows gone | 3 | done, 0e1ef0e8, 4352ef39 |
| T6 | Closest pair of a passing sweep printed; `aicad measure --clearances MOTION` | 2.5 | done, 79eda3a4; core merged eaf7e0eb |
| T7 | `render --animate` with `--section` and `--ghost` | 2.4 | done, f801fa19 |
| T8 | Spaces: `poses_ok`, `grid_ok`, `mech.Space`, `every_ok`; the lock's every key | 2.5 | done, 9c3272c5 |
| T9 | Events: `mech.event`, `before_ok`; the lock's clamp before fence | 2.5 | done, 8957e610 |
| T10 | `pose_of` for nested links (#88); the engine reads it | 2.5 | done, 9712fb46 (as the kit's closed forms, `mech.slider_crank` and `Lobe.reach`, not `pose_of`) |
| T11 | A slide drives a linkage (#34.2); a Swing tensioner (#58.2) | 2.6 | done, 719f9680, e43e06ee |
| T12 | Close-out: Outcome, §10, roadmap, CLAUDE.md, renders, issues closed and filed | | done 2026-12-19 (CLAUDE.md is public now and lists no milestones) |

Fix batches: 1 (4a72bec1, T1-T3), 2 (d0901047, T4-T6), 3 (0bdb93e5 to f278f177, the final review). Outcome in the spec.
