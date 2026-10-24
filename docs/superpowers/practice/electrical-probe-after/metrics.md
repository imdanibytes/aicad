# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## w3-after

`agent-a03b1e00ae5da964f.jsonl`: claude-sonnet-5-5, 683 records.

| Measure | Value |
|---|---|
| **Tool calls** | 170 |
| aicad build | 42 · 23m 21s |
| aicad export | 1 · 7m 54s |
| aicad render | 3 · 1m 08s |
| aicad measure | 16 · 2m 47s |
| aicad inspect | 3 · 34.9s |
| aicad catalog | 5 · 13.2s |
| aicad help | 18 · 1m 46s |
| read guide | 2 · 4.3s |
| read project | 29 · 48.9s |
| read other | 5 · 7.0s |
| edit project | 12 · 23.7s |
| grep/glob | 17 · 30.0s |
| python+aicad | 4 · 7.6s |
| wait | 9 · 6m 46s |
| other | 4 · 1.8s |
| **Lookups** | 51, 2 missed |
| lookup: help | 34, 1 missed |
| lookup: read | 2, 0 missed |
| lookup: catalog | 13, 0 missed |
| lookup: grep | 2, 1 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 2 tool errors, 20 failed builds |
| aicad diagnostics | `bad-cable` (error) in 2, `bad-allow` (error) in 1, `bad-clip` (error) in 1, `unknown-path` (error) in 1, `load-unstated` (warning) in 11, `chain-separator` (warning) in 4, `cnc-thin-wall` (warning) in 2, `cable-moving-span` (warning) in 1, `cnc-tap-depth` (warning) in 1, `foot-load` (warning) in 1, `load-unsupported` (warning) in 1, `short-engagement` (warning) in 1, `stiffness-straddles` (warning) in 1, `cnc-thread` (info) in 2, `cnc-acute-edge` (info) in 1, `cnc-setups` (info) in 1, `cnc-stock` (info) in 1 |
| **Wall time** | 3h 08m |
| in build/test/render/export | 32m 23s (17% of wall) |
| in all aicad calls | 37m 44s |
| in tool calls; the model the rest | 46m 23s; 2h 22m |
| waiting on background jobs | 6m 46s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 324 input, 1,078,615 cache writes, 30,834,908 cache reads, 261,580 output (162 messages) |
| cache writes after a gap over 5 min | 487,258 tokens in 2 messages, $1.83: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $17.22: input $0.00, cache writes $4.04, cache reads $9.25, output $3.92 |

Re-search chains:

- calls 59–60 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `joint` → `hole.clearance` → `Box` → `Holes`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| w3-after | 20 | grep | `LimitSwitch` | no grep hits |
| w3-after | 96 | help | `SpindleSpec` | unknown help topic |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| limit | 4 | 0 | 1 |
| limitswitch | 3 | 1 | 1 |
| cable | 3 | 0 | 1 |
| electrics | 3 | 0 | 1 |
| hole | 3 | 0 | 1 |
| switch | 3 | 0 | 1 |
| clearance | 2 | 0 | 1 |
| dog | 2 | 0 | 1 |
| spindlespec | 1 | 1 | 1 |
| 3x0 | 1 | 0 | 1 |
| allow | 1 | 0 | 1 |
| block | 1 | 0 | 1 |
| board | 1 | 0 | 1 |
| boardport | 1 | 0 | 1 |
| boardspec | 1 | 0 | 1 |
| box | 1 | 0 | 1 |
| bracket | 1 | 0 | 1 |
| cablespec | 1 | 0 | 1 |
| cf9_3 | 1 | 0 | 1 |
| clip | 1 | 0 | 1 |
| controller | 1 | 0 | 1 |
| datum | 1 | 0 | 1 |
| dc52 | 1 | 0 | 1 |
| driver | 1 | 0 | 1 |
| electrics_ok | 1 | 0 | 1 |
