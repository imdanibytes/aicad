# X1 probe: baseline against after

Both runs used the same brief, "Show me how this thing goes together, the Z axis first and then the whole machine", on a copy of the router. The baseline ran on master `ea04983`; the after-probe ran on X1 `8891ea9`, before the final-review batch. Each was a fresh agent in its own worktree, and the two ran side by side in the cloud container. Metrics come from `evals/probe_runs.py`, at Sonnet-class list prices ($3/M input, $15/M output, $3.75/M cache writes, $0.30/M cache reads), and are in `metrics.md`. The wall time counts from the session's first record, so it includes time spent queued. Each agent's own active time was about 15 min for the baseline and 10 min for the after-probe.

| | baseline | after |
|---|---|---|
| Tool calls | 60 | 34 |
| aicad calls | 23 | 10 |
| Lookups (missed) | 20 (2) | 6 (0) |
| In aicad build/render/export | 5m 13s | 27s, plus a 1m54s first render that ran the build orders |
| Output tokens | 44,299 | 16,316 |
| Cost, API-equivalent | $3.54 | $1.19 |

## How each got there

**Baseline.** `aicad help --find exploded explode` found nothing, and a nine-lookup chain followed. To build the exploded view, the agent:
- subclassed the Z stage and copied `Stage.build()` with offsets it chose by hand;
- read the joint frames to turn world offsets into (u, v, n);
- placed the callouts by diffing 34 `--highlight` renders in PIL;
- took the order and directions from the fab pack's `build-order.md` (6m47s).

Nothing checked that its offsets matched the build order.

**After.** `aicad help --find exploded` found `render --explode` on the first search. Every picture was a single command, `render --part x.z --explode --steps`, at full depth and at depth 1. The after-probe's stuck points:
1. The picture's `k.j` numbers didn't map to the pack's 1..68.
2. The steps that stay put weren't listed.
3. The legend had no screws.
4. The default views hid 5–9 of Z's 18 steps.
5. Two overlaps were reported but not resolved.
6. Cables were hidden.

The final-review batch (`c4a49b6c`) fixed 1 and 2. The pack's numbering is now used for every picture, and every step number has a legend line. Points 3–6 are carry-overs.

## Builder findings both agents made (the build order's, not X1's)

- **Ball nuts.** Each nut is fitted after its screw. A real nut ships on its screw, and the BOM already says "comes with".
- **Carriages.** Each is slid onto its rail alone and would lose its balls.
- **The gantry.** It stands free on one upright with its centre of mass 115mm inboard, and tips over. "What remains held up" is not checked.
- **The feet.** They go down first and the base is lowered onto them. Really their studs are screwed into the base.
- **The Z gas strut.** It has no step and no mount.
- **Pose changes.** The bed screws are reached at different axis positions, and the order says so.
