# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## w3-baseline

`agent-a77154c4f7ddc7b4c.jsonl`: claude-sonnet-5-5, 469 records.

| Measure | Value |
|---|---|
| **Tool calls** | 113 |
| aicad build | 22 · 11m 05s |
| aicad render | 3 · 59.8s |
| aicad measure | 15 · 2m 29s |
| aicad catalog | 6 · 24.0s |
| aicad help | 17 · 46.4s |
| read project | 22 · 29.4s |
| read other | 2 · 1.8s |
| edit project | 7 · 18.4s |
| edit other | 1 · 1.7s |
| grep/glob | 2 · 3.6s |
| python+aicad | 5 · 9.2s |
| wait | 7 · 2m 26s |
| other | 4 · 7.3s |
| **Lookups** | 54, 0 missed |
| lookup: help | 35, 0 missed |
| lookup: catalog | 17, 0 missed |
| lookup: read | 2, 0 missed |
| **Re-search chains** | 3: 2.7 calls on average, the longest 4; 0 ended in a miss |
| **Failures** | 0 tool errors, 17 failed builds |
| aicad diagnostics | `not-measurable` (error) in 7, `invalid-solid` (error) in 5, `bad-cable` (error) in 1, `bad-point` (error) in 1, `cnc-thin-wall` (error) in 1, `unknown-param` (error) in 1, `cnc-small-hole` (warning) in 4, `chain-separator` (warning) in 2, `foot-load` (warning) in 1, `cnc-acute-edge` (info) in 1, `cnc-hole-depth` (info) in 1, `cnc-setups` (info) in 1, `cnc-stock` (info) in 1, `cnc-thread` (info) in 1, `rail-datum` (info) in 1 |
| **Wall time** | 49m 31s |
| in build/test/render/export | 12m 05s (24% of wall) |
| in all aicad calls | 15m 44s |
| in tool calls; the model the rest | 19m 18s; 30m 14s |
| waiting on background jobs | 2m 26s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 232 input, 427,096 cache writes, 20,684,409 cache reads, 191,280 output (111 messages) |
| **Cost, API-equivalent** | $10.68: input $0.00, cache writes $1.60, cache reads $6.21, output $2.87 |

Re-search chains:

- calls 9–10 (2 of 2 calls looked things up; 6 lookups, 0 missed; found): `--find ferrule rated current terminal` → `--find power supply` → `--find switch endstop homing` → `--find bought part process none` → `docs/guide/bought-parts.md` → `(index)`
- calls 11–14 (4 of 4 calls looked things up; 15 lookups, 0 missed; found): `cables` → `terminal` → `ferrule` → `cable` → `mks_dlc32` → `spindle` → `foot jack` → `terminal` → `ferrule` → `cable` → `parts.Cable` → `parts.Terminal` → `CF10_4G15C` → `parts.CableSpec` → `parts.Spindle`
- calls 40–41 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `examples/enclosure/parts/pcb.py` → `materials` → `project \| grep material`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| parts | 11 | 0 | 1 |
| cable | 5 | 0 | 1 |
| terminal | 5 | 0 | 1 |
| ferrule | 3 | 0 | 1 |
| bought | 2 | 0 | 1 |
| buy | 2 | 0 | 1 |
| dc52_500w | 2 | 0 | 1 |
| features | 2 | 0 | 1 |
| materials | 2 | 0 | 1 |
| mks_dlc32 | 2 | 0 | 1 |
| spindle | 2 | 0 | 1 |
| switch | 2 | 0 | 1 |
| 23hs22 | 1 | 0 | 1 |
| 2804s | 1 | 0 | 1 |
| api | 1 | 0 | 1 |
| between | 1 | 0 | 1 |
| bom | 1 | 0 | 1 |
| cablespec | 1 | 0 | 1 |
| cf10_4g15c | 1 | 0 | 1 |
| chamfer | 1 | 0 | 1 |
| check | 1 | 0 | 1 |
| clearance | 1 | 0 | 1 |
| clips | 1 | 0 | 1 |
| current | 1 | 0 | 1 |
| datum | 1 | 0 | 1 |
