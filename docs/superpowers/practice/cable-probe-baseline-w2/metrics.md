# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## w2-baseline

`agent-ae259c535aedb0663.jsonl`: claude-sonnet-5-5, 372 records.

| Measure | Value |
|---|---|
| **Tool calls** | 92 |
| aicad build | 8 · 1m 19s |
| aicad test | 1 · 58.3s |
| aicad export | 1 · 58.3s |
| aicad render | 1 · 6.8s |
| aicad measure | 15 · 1m 49s |
| aicad catalog | 2 · 3.1s |
| aicad help | 9 · 21.6s |
| read guide | 1 · 1.3s |
| read example | 2 · 0.8s |
| read project | 7 · 3.6s |
| read other | 1 · 0.0s |
| edit project | 33 · 7m 29s |
| grep/glob | 3 · 1.5s |
| web | 2 · 13.1s |
| wait | 4 · 1m 07s |
| other | 2 · 0.5s |
| **Lookups** | 31, 0 missed |
| lookup: help | 20, 0 missed |
| lookup: catalog | 5, 0 missed |
| lookup: read | 4, 0 missed |
| lookup: grep | 2, 0 missed |
| **Re-search chains** | 1: 5.0 calls on average, the longest 5; 0 ended in a miss |
| **Failures** | 0 tool errors, 3 failed builds |
| aicad diagnostics | `bad-expression` (error) in 1, `not-measurable` (error) in 1, `chain-separator` (warning) in 5, `cable-turn` (warning) in 1 |
| **Wall time** | 41m 21s |
| in build/test/render/export | 3m 22s (8% of wall) |
| in all aicad calls | 5m 36s |
| in tool calls; the model the rest | 14m 28s; 26m 53s |
| waiting on background jobs | 1m 07s; 2 aicad calls ran in the background, untimed |
| **Tokens** | 172 input, 329,664 cache writes, 21,437,155 cache reads, 3,886 output (86 messages) |
| **Cost, API-equivalent** | $7.73: input $0.00, cache writes $1.24, cache reads $6.43, output $0.06 |

Re-search chains:

- calls 3–7 (4 of 5 calls looked things up; 8 lookups, 0 missed; found): `cables` → `cable` → `terminal` → `(none)` → `--find cable limit switch` → `--find spindle speed controller VFD` → `docs/guide/cables.md` → `Cable(`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| cable | 6 | 0 | 1 |
| spindle | 3 | 0 | 1 |
| plotter | 2 | 0 | 1 |
| terminal | 2 | 0 | 1 |
| addressing | 1 | 0 | 1 |
| axis | 1 | 0 | 1 |
| board | 1 | 0 | 1 |
| bought | 1 | 0 | 1 |
| cablespec | 1 | 0 | 1 |
| clip_in | 1 | 0 | 1 |
| controller | 1 | 0 | 1 |
| datum | 1 | 0 | 1 |
| dragchain | 1 | 0 | 1 |
| frame | 1 | 0 | 1 |
| joint | 1 | 0 | 1 |
| limit | 1 | 0 | 1 |
| materials | 1 | 0 | 1 |
| mks_dlc32 | 1 | 0 | 1 |
| nema | 1 | 0 | 1 |
| parts | 1 | 0 | 1 |
| placement | 1 | 0 | 1 |
| reach | 1 | 0 | 1 |
| servo_join | 1 | 0 | 1 |
| slide | 1 | 0 | 1 |
| speed | 1 | 0 | 1 |
