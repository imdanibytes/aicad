# W2 after-probe against the W2 baseline

Both runs had the same brief (probe b's task word for word), the same starting project (`examples/router` at `bc1ceddf^1`, no cables, 156 checks) and the same model (Sonnet). Each was a fresh agent in its own worktree pinned at one commit, and in both `examples/router` and the earlier probes were off limits. The baseline ran on master `bab36a7b`. The after-probe ran on `w2` at `6373754e`, which is every W2 task and fix batch up to E3, but before the final review's fixes.

The figures come from `evals/probe_runs.py` (`metrics.md` beside each report). The analyser's figures are the record; the agents' own call counts are colour. Costs are API-equivalent at Sonnet-class list prices. Both are floors, because the transcripts' output-token counts look like streaming-start figures, the analyser's known undercount.

| | Baseline (master) | After (W2) |
|---|---|---|
| Tool calls | 92 | **74** (−20%) |
| Wall time | 41m 21s | 41m 10s |
| Builds / tests / renders / exports | 11 calls, 3m 22s (8% of wall) | 11 calls, 36.5s (1%) |
| Lookups (missed) | 31 (0) | 34 (0) |
| Failed builds | 3 | 4 |
| Final checks passing | 246 | **367** |
| Cold `aicad test` (controller) | 58s, load 2.5 | 52s, load ~5 (the W2 fuzz run alongside) |
| Clips | ~35 bare `Datum.frame` clip ports on six parts | **5 catalogue `Clip`s** (HT_MB4A, screwed), none of its own |
| Clips, ties and screws in the to-buy list | none | 5 HT_MB4A, 5 HT_T50R |
| Spans over the IET limit | the spindle cable's first span ran unsupported (nothing checked) | none (`span` passes on all twelve cables) |
| Cables sharing a clip | "lanes" 8–11mm apart, with no word on cable to cable | a shared back-face clip, sized as a bundle |
| Stuck points | 15 | 12 |
| Cost, API-equivalent | $7.73 | $7.80 |

## Spec §13.5, point by point

| Criterion | Result |
|---|---|
| Uses catalogue clips, and models no clip as a part of its own | **Met.** Five `Clip("HT_MB4A", ...)`. Its hanger is a bracket that carries a clip, not a clip. |
| Leaves no still span over its limit, or states `span=` with a reason | **Met.** `span` passes on every cable, with no `span=` stated. |
| Shares clips where cables run together | **Met.** The trunk's back-face clip carries the chain cables. |
| Learns the slot positions from aicad, not from errors | **Not exercised.** The run never placed a clip at a chain's slot, and has no slot stuck point. |
| Fewer calls than the baseline, with no clip, slot or span stuck point (limit switches aside) | **Calls met** (74 against 92). **Stuck points mostly met:** no clip, slot or span stuck point remains as such. Stuck point 1, a cable from a beam's top to its back face, is next door: no face exists at the corner, so no clip can be proposed there, and the agent built a hanger. The baseline had the same problem (its stuck point 8). |
| Reports its tokens by kind and its API-equivalent cost | **Met** (`metrics.md`). |

## What W2 changed in the work

- **Waiting on builds fell from 8% to 1% of the wall time.** The agent iterated with `--only cables_ok` (3–4s), and the per-check cache helped. Most of its time went on the model's own thinking (33 of 41 minutes).
- **Same time, more machine.** It finished with 367 checks against 246. It wired twelve cables (stock leads, extensions and limit-switch leads) against seven, and added a tower that holds the chain's moving end.
- **The baseline's clip stuck points are gone:** clips as parts with mounts, hardware in the bill of materials, sharing a clip, and the span rule. What remains is routing, which W2 kept out of scope (spec §12):
  - over an edge (stuck point 1);
  - spans that are planar but not said to be (2);
  - junction direction (3; a follow-up chip is already raised).

## Stuck points that point past W2

| Stuck point | Where it goes |
|---|---|
| 1. Over an edge: no face at a corner, so no proposal; a hanger or stand-off by hand | W2's help now has a stand-off recipe (fix batch F2, after this run). An "over the edge" worked example, or an edge-aware proposal, is a carry-over. |
| 2. Spans are planar and nothing says so | Carry-over: a message naming the plane when a span's stops aren't coplanar. |
| 3. Junction semantics | The junction chip (already raised). |
| 4. No limit switch, no trip check | Known gap (FINDINGS capability 8). |
| 5. A 300mm stock motor lead forces a junction | Carry-over: lead-length options on `Nema(model=...)`. |
| 6. Terminals: no XT60, pins by `replace`, no wire-gauge check against the terminal | Carry-over (electrical catalogue). |
| 7. No spindle speed controller | Known gap (FINDINGS capability 5). |
| 8. The original router leaves the chain's moving end unattached | Starting project's own gap; `examples/router` today has a riser. |
| 9. Fastener boilerplate | F1 fab pack territory. |
| 10. Build output noise: it wrote a `--json` parser | **Discovery miss:** `aicad build --brief` was on this commit and it never found it. Mention `--brief` in the brief template and in failures' first lines. |
| 11. A service pose for `reach` | Second time this has come up (with the reach chip). |
