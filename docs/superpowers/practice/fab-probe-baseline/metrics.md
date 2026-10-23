# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## f1-baseline

`agent-a3881a8b033a7d31f.jsonl`: claude-sonnet-5-5, 494 records.

| Measure | Value |
|---|---|
| **Tool calls** | 111 |
| aicad build | 6 · 2m 02s |
| aicad export | 3 · 9.3s |
| aicad measure | 1 · 8.8s |
| aicad inspect | 4 · 32.8s |
| aicad catalog | 2 · 12.9s |
| aicad help | 7 · 20.5s |
| read project | 19 · 23.0s |
| read other | 5 · 4.6s |
| edit project | 20 · 57.9s |
| edit other | 3 · 8.5s |
| grep/glob | 14 · 22.1s |
| python+aicad | 1 · 2.6s |
| wait | 12 · 9m 42s |
| other | 14 · 32.9s |
| **Lookups** | 33, 0 missed |
| lookup: help | 9, 0 missed |
| lookup: skill | 1, 0 missed |
| lookup: catalog | 23, 0 missed |
| **Re-search chains** | none |
| **Failures** | 6 tool errors, 1 failed builds |
| aicad diagnostics | `bad-target` (error) in 1, `needs-body` (error) in 1 |
| **Wall time** | 33m 45s |
| in build/test/render/export | 2m 11s (6% of wall) |
| in all aicad calls | 3m 26s |
| in tool calls; the model the rest | 15m 36s; 18m 09s |
| waiting on background jobs | 9m 42s; 3 aicad calls ran in the background, untimed |
| **Tokens** | 218 input, 285,877 cache writes, 19,019,382 cache reads, 82,293 output (109 messages) |
| **Cost, API-equivalent** | $8.01: input $0.00, cache writes $1.07, cache reads $5.71, output $1.23 |

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| bom | 2 | 0 | 1 |
| 23hs22 | 1 | 0 | 1 |
| ballscrewspec | 1 | 0 | 1 |
| bill | 1 | 0 | 1 |
| bk10 | 1 | 0 | 1 |
| cf10_4g15c | 1 | 0 | 1 |
| cf10_4x05c | 1 | 0 | 1 |
| cf9_4x05 | 1 | 0 | 1 |
| coupler_slit_25 | 1 | 0 | 1 |
| cut | 1 | 0 | 1 |
| dc52 | 1 | 0 | 1 |
| erm11 | 1 | 0 | 1 |
| export | 1 | 0 | 1 |
| fab | 1 | 0 | 1 |
| ferrule | 1 | 0 | 1 |
| heatset | 1 | 0 | 1 |
| ht_mb3a | 1 | 0 | 1 |
| ht_mb4a | 1 | 0 | 1 |
| ht_t18r | 1 | 0 | 1 |
| ht_t50r | 1 | 0 | 1 |
| igus_08_30_r48 | 1 | 0 | 1 |
| jst_xh | 1 | 0 | 1 |
| list | 1 | 0 | 1 |
| m3 | 1 | 0 | 1 |
| m5_flat | 1 | 0 | 1 |
