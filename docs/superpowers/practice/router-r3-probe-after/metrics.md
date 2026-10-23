# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## r3-after

`agent-adfb39ae2fd0aa549.jsonl`: claude-sonnet-5-5, 253 records.

| Measure | Value |
|---|---|
| **Tool calls** | 63 |
| aicad build | 17 · 17m 38s |
| aicad test | 1 · 3m 42s |
| aicad render | 1 · 12.9s |
| aicad measure | 2 · 18.5s |
| aicad catalog | 3 · 12.1s |
| aicad help | 8 · 1m 27s |
| read project | 8 · 1m 02s |
| read other | 6 · 30.8s |
| edit project | 4 · 12.9s |
| edit other | 1 · 2.4s |
| grep/glob | 4 · 9.9s |
| python+aicad | 2 · 7.3s |
| wait | 1 · 3m 07s |
| other | 5 · 16.6s |
| **Lookups** | 23, 0 missed |
| lookup: help | 18, 0 missed |
| lookup: read | 1, 0 missed |
| lookup: catalog | 3, 0 missed |
| lookup: python | 1, 0 missed |
| **Re-search chains** | none |
| **Failures** | 1 tool errors, 4 failed builds |
| aicad diagnostics | `bad-expression` (error) in 1, `unit-mismatch` (error) in 1, `unknown-path` (error) in 1, `chain-separator` (warning) in 3, `short-engagement` (warning) in 3, `stiffness-straddles` (warning) in 2, `cnc-acute-edge` (info) in 1, `cnc-setups` (info) in 1, `cnc-stock` (info) in 1, `cnc-thread` (info) in 1 |
| **Wall time** | 39m 30s |
| in build/test/render/export | 21m 33s (55% of wall) |
| in all aicad calls | 23m 31s |
| in tool calls; the model the rest | 28m 55s; 10m 35s |
| waiting on background jobs | 3m 07s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 122 input, 199,036 cache writes, 8,802,026 cache reads, 69,014 output (61 messages) |
| **Cost, API-equivalent** | $4.42: input $0.00, cache writes $0.75, cache reads $2.64, output $1.04 |

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| mech | 3 | 0 | 1 |
| cutting | 2 | 0 | 1 |
| dial | 2 | 0 | 1 |
| spindle | 2 | 0 | 1 |
| stiffness | 2 | 0 | 1 |
| tip_ok | 2 | 0 | 1 |
| backlash | 1 | 0 | 1 |
| ballnut | 1 | 0 | 1 |
| chatter | 1 | 0 | 1 |
| endmill | 1 | 0 | 1 |
| endmillspec | 1 | 0 | 1 |
| measured | 1 | 0 | 1 |
| nut | 1 | 0 | 1 |
| onsrud_63_620 | 1 | 0 | 1 |
| passing | 1 | 0 | 1 |
| play | 1 | 0 | 1 |
| preload | 1 | 0 | 1 |
| resonance | 1 | 0 | 1 |
| router | 1 | 0 | 1 |
| sfu1204 | 1 | 0 | 1 |
| slide | 1 | 0 | 1 |
| stickout | 1 | 0 | 1 |
| tooth | 1 | 0 | 1 |
