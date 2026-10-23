# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## w3-baseline

`agent-a77154c4f7ddc7b4c.jsonl`: claude-sonnet-5-5, 540 records.

| Measure | Value |
|---|---|
| **Tool calls** | 132 |
| aicad build | 26 · 19m 40s |
| aicad render | 4 · 1m 27s |
| aicad measure | 15 · 2m 29s |
| aicad catalog | 6 · 24.0s |
| aicad help | 17 · 46.4s |
| read project | 26 · 36.7s |
| read other | 2 · 1.8s |
| edit project | 7 · 18.4s |
| edit other | 1 · 1.7s |
| grep/glob | 6 · 15.6s |
| python+aicad | 5 · 9.2s |
| wait | 10 · 2m 52s |
| other | 7 · 12.5s |
| **Lookups** | 54, 0 missed |
| lookup: help | 35, 0 missed |
| lookup: catalog | 17, 0 missed |
| lookup: read | 2, 0 missed |
| **Re-search chains** | 3: 2.7 calls on average, the longest 4; 0 ended in a miss |
| **Failures** | 0 tool errors, 20 failed builds |
| aicad diagnostics | `not-measurable` (error) in 7, `invalid-solid` (error) in 5, `cnc-thin-wall` (error) in 3, `bad-cable` (error) in 1, `bad-point` (error) in 1, `no-effect` (error) in 1, `unknown-param` (error) in 1, `cnc-small-hole` (warning) in 5, `chain-separator` (warning) in 3, `foot-load` (warning) in 1, `short-engagement` (warning) in 1, `stiffness-straddles` (warning) in 1, `cnc-acute-edge` (info) in 1, `cnc-hole-depth` (info) in 1, `cnc-setups` (info) in 1, `cnc-stock` (info) in 1, `cnc-thread` (info) in 1, `rail-datum` (info) in 1 |
| **Wall time** | 1h 29m |
| in build/test/render/export | 21m 07s (24% of wall) |
| in all aicad calls | 24m 46s |
| in tool calls; the model the rest | 29m 11s; 1h 00m |
| waiting on background jobs | 2m 52s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 284 input, 566,793 cache writes, 22,311,833 cache reads, 200,029 output (132 messages) |
| cache writes after a gap over 5 min | 129,142 tokens in 2 messages, $0.48: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $11.82: input $0.00, cache writes $2.13, cache reads $6.69, output $3.00 |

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
