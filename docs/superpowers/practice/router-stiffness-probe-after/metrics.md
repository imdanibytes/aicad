# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## r2-after

`agent-a441b7169bd5889ef.jsonl`: claude-sonnet-5-5, 440 records.

| Measure | Value |
|---|---|
| **Tool calls** | 111 |
| aicad build | 32 · 14m 02s |
| aicad test | 1 · 2m 02s |
| aicad export | 2 · 7.7s |
| aicad render | 2 · 9.6s |
| aicad inspect | 1 · 3.3s |
| aicad catalog | 3 · 4.8s |
| aicad help | 14 · 12.8s |
| aicad skill | 1 · 0.6s |
| read project | 13 · 6.9s |
| read other | 2 · 1.3s |
| edit project | 14 · 2m 46s |
| grep/glob | 10 · 14.5s |
| web | 4 · 24.7s |
| python+aicad | 6 · 3.6s |
| wait | 5 · 48.8s |
| other | 1 · 0.4s |
| **Lookups** | 35, 1 missed |
| lookup: help | 22, 0 missed |
| lookup: skill | 5, 0 missed |
| lookup: catalog | 5, 1 missed |
| lookup: python | 3, 0 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 2 tool errors, 7 failed builds |
| aicad diagnostics | `cnc-thin-wall` (error) in 1, `unknown-check` (error) in 1, `capacity-unknown` (warning) in 3, `cnc-tap-depth` (warning) in 3, `chain-separator` (warning) in 1, `stiffness-straddles` (warning) in 1, `cnc-hole-depth` (info) in 2, `cnc-setups` (info) in 2, `cnc-acute-edge` (info) in 1, `cnc-stock` (info) in 1, `cnc-thread` (info) in 1, `rail-datum` (info) in 1 |
| **Wall time** | 39m 56s |
| in build/test/render/export | 16m 21s (41% of wall) |
| in all aicad calls | 16m 42s |
| in tool calls; the model the rest | 21m 07s; 18m 49s |
| waiting on background jobs | 48.8s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 218 input, 340,031 cache writes, 24,916,463 cache reads, 10,250 output (109 messages) |
| **Cost, API-equivalent** | $8.90: input $0.00, cache writes $1.28, cache reads $7.47, output $0.15 |

Re-search chains:

- calls 88–89 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `structure \| grep router\\|cut\\|drives` → `structure`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| r2-after | 46 | catalog | `DFU` | no catalog match |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| building | 2 | 0 | 1 |
| cnc | 2 | 0 | 1 |
| lints | 2 | 0 | 1 |
| mechanisms | 2 | 0 | 1 |
| sfu1204 | 2 | 0 | 1 |
| structure | 2 | 0 | 1 |
| tip_ok | 2 | 0 | 1 |
| tool | 2 | 0 | 1 |
| dfu | 1 | 1 | 1 |
| an | 1 | 0 | 1 |
| ballnut | 1 | 0 | 1 |
| ballscrewspec | 1 | 0 | 1 |
| build | 1 | 0 | 1 |
| collet | 1 | 0 | 1 |
| corner | 1 | 0 | 1 |
| cut | 1 | 0 | 1 |
| cutting | 1 | 0 | 1 |
| cutting_force | 1 | 0 | 1 |
| designing | 1 | 0 | 1 |
| double | 1 | 0 | 1 |
| drives | 1 | 0 | 1 |
| end_mill | 1 | 0 | 1 |
| endmill | 1 | 0 | 1 |
| endmillspec | 1 | 0 | 1 |
| holds | 1 | 0 | 1 |
