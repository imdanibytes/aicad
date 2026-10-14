# W1 after-probes against the baseline

The brief is the same for all three runs: wire the desktop router for manufacture. That means:
- three NEMA 23 motors to the board;
- the spindle to its speed controller;
- three limit switches;
- moving cables in drag chains;
- for each cable, its type, route, cut length at the worst pose and connectors;
- checks for bend, fill, "not too short" and clearance.

Every run was a fresh Sonnet agent.

| | Baseline (master after R1) | After-probe a (`w1` at 2e2e35c9) | After-probe b (`w1` at 2e2e35c9, then db732bf2) |
|---|---|---|---|
| Report | `../cable-probe/project/REPORT.md` | `a/project/REPORT.md` | `b/project/REPORT.md` |
| Setup | aicad had no cable of any kind | `examples/router` (the same machine, already wired by W1) was open. The agent copied its cabling over, so the motor and spindle routes are not its own work | `examples/router` was off limits. It learned from the help, catalogue, guides, skills and `examples/plotter` only |
| Cables | 7 (motors, spindle, 3 limits), as chains of straight cylinders with square corners, from coordinates copied out of `aicad measure` | 7 cut, plus 3 stock motor leads | 7 cut, plus 3 stock motor leads |
| Lengths | a 345-line pure-Python script of its own: polylines, 9 poses, assumed slack, end and bend rules | `cables_ok`'s records and `aicad export --format cables` | the same |
| ODs, radii, ratings | "ASSUMED typical values ... from memory" | the catalogue's (igus chainflex, sourced) | the catalogue's |
| Chain | changed R38 to R48 by its own arithmetic; no Z chain could be placed, so the spindle cable dead-ended in mid-air | the example's IGUS_08_30_R48 | its own: R38 to IGUS_08_30_R48, turned end for end, sized by the spindle cable's R45 and the slots' 25.5mm |
| Checks | 156 of the machine's, plus 63 hand `no_interference`. Bend, fill and "not too short" in its own script | 300 aicad checks pass, at two poses | 288 aicad checks pass; at the far pose everything but one `feet_ok` (12.1kg on a 12kg foot) |
| Cold build | 72s to about 370s | about 90s | 7m 08s as run. **153s** after fix batch 5 (the chain-mount rule, below) |
| Tool calls | 88 | 86 | about 96 |
| Stuck points | 15 | 8 | 12 (about 5 calls) |
| Render | red cylinders floating and crossing, with dead ends | every cable on a part | every cable on a part, with 34 clips of its own |
| Wall time | not recorded | 44 min | 2 h 01 min (about 12 builds of 3 to 7 min) |
| LLM tokens (Sonnet; from the agent's transcript) | 1.09M cache writes, 18.3M cache reads, 35k output | 0.40M, 18.6M, 79k | 4.54M, 24.7M, 39k |
| Estimated LLM cost, API-equivalent | about $10 | about $8 | about $25 |

The cost assumes Sonnet-class list prices: $3/M input, $15/M output, $3.75/M for 5-minute cache writes and $0.30/M for cache reads. It isn't billed this way on a subscription. If the cache writes were billed at the 1-hour rate ($6/M), the three runs would come to about $13, $9 and $35.

Probe b's cost is mostly cache writes: 4.5M against 0.4-1.1M. Its 3 to 7 minute builds outlasted the prompt cache's 5-minute life, so the whole context was written again after almost every build. Faster builds therefore cut the LLM bill as well as the waiting.

## Spec §10.5's six points

| Point | a | b |
|---|---|---|
| Every cable a `Cable`; no hand-written length sums or assumed ODs | met | met |
| Stock leads joined before the chain | met (junctions on the riser and the frame) | met (J_z on the riser; J_x and J_y by their motors) |
| A passing chain reached by following `bend`'s message | not tested: it copied the example's chain | met: it moved to R48 for the spindle cable's R45, and to the 30mm width for its 25.5mm of slots |
| The cables swept by `turns` | met | met |
| The cut list and the WireViz YAML exported | met (WireViz is not installed, so nothing was drawn) | met (the same) |
| Fewer calls than the baseline, and no cable stuck point | **not met as a measure.** 86 calls against 88, but it copied the answer. Its cable stuck points are 5 (cable-to-cable), 6 (pin-out and shield), 7 (ampacity) and 8 (clip on its chain slot) | **not met.** About 96 calls against 88, though it did more than the baseline (34 clips, end-stop modules, a speed-controller tray, a redesigned chain end). About 12 build cycles of 3 to 7 minutes each, most of it W1's chain-rebuild bug, now fixed. Cable stuck points: 1 (no routing help), 2 (chain slot positions hidden), 3 (no catalogue clips), 8 (no cable-to-cable or support-span check) |

The scope differs. The baseline ended with a script and floating cylinders that a manufacturer couldn't use. Both after-probes ended with a passing, swept model and aicad's own cut list. The call count is no longer the right measure of that gap. Probe b is the honest one: on its own it spent about as many calls as the baseline and produced a machine whose every cable is checked.

## What the probes changed in W1, before merge

From probe a (fix batch 4):
- A part parameter named like a port (`lead`) gave a misleading `bad-cable`. It now names the parameter and the port it shadows.
- A cable's `turns` or `clear` failure said where, but not what to do. It now says to add or move a clip.

From probe b (fix batch 5):
- **The build time.** Its riser carried the chain's moving bracket but was placed by `.at()`, not jointed, so the sweep bisected it against the chain and rebuilt the chain about 10,300 times (421s). A part touching a chain's bracket and moving with it is now the chain's mount. Between steps it is proved apart once against the chain's sweep: 153s, 86 rebuilds. The example router is unchanged (88.8s).
- One rule (`sits_on`) now decides which parts a stop sits on, for both `turns` and `cables_ok`. A terminal on its board's edge passed one check and failed the other.
- The harness gives each connector its terminal's pin count. Probe b's 3-pin XH housings were written as 4.
- `current=` takes a unit (`10.4 * A`).

## Left for W2 (cable clips) and later

- **W2:**
  - catalogue clips and their mounts (both probes hand-made them; b made 34);
  - the chain's slot positions as ports;
  - a support-span rule (b's 450mm unsupported spindle span);
  - a cable-to-cable or bundle rule;
  - routing help ("from here to there via this chain").
- **Later:**
  - limit switches with a "trips at the stroke end" check;
  - the spindle's and controllers' electrical data;
  - cable ampacity;
  - pin-outs and shield terminations;
  - `Nema(lead_at=)`;
  - `DragChain(reverse=)` (a flipped chain silently inverts `position=`);
  - int, bool and str part parameters;
  - faster builds (the user, 2026-10-13: later, not now).
