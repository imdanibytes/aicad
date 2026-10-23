# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## r3-baseline

`agent-a07d63d59ef02e7fc.jsonl`: claude-sonnet-5-5, 195 records.

| Measure | Value |
|---|---|
| **Tool calls** | 47 |
| aicad build | 13 · 15m 00s |
| aicad render | 1 · 13.3s |
| aicad measure | 1 · 16.0s |
| aicad help | 7 · 27.5s |
| read project | 10 · 24.4s |
| read other | 1 · 0.1s |
| edit project | 4 · 12.7s |
| grep/glob | 3 · 4.9s |
| wait | 5 · 23m 11s |
| other | 2 · 2.5s |
| **Lookups** | 17, 0 missed |
| lookup: help | 17, 0 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 4 failed builds |
| aicad diagnostics | `unit-mismatch` (error) in 1, `chain-separator` (warning) in 3, `short-engagement` (warning) in 2, `foot-load` (warning) in 1, `rail-datum` (info) in 1 |
| **Wall time** | 45m 21s |
| in build/test/render/export | 15m 13s (34% of wall) |
| in all aicad calls | 15m 56s |
| in tool calls; the model the rest | 39m 47s; 5m 34s |
| waiting on background jobs | 23m 11s; 4 aicad calls ran in the background, untimed |
| **Tokens** | 90 input, 443,471 cache writes, 4,806,765 cache reads, 31,882 output (45 messages) |
| cache writes after a gap over 5 min | 289,954 tokens in 3 messages, $1.09: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $3.58: input $0.00, cache writes $1.66, cache reads $1.44, output $0.48 |

Re-search chains:

- calls 2–3 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `--find stiffness deflection modal` → `stiffness` → `cutting` → `mech.tip_ok`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| mech | 3 | 0 | 1 |
| modal | 2 | 0 | 1 |
| nut | 2 | 0 | 1 |
| preload | 2 | 0 | 1 |
| stiffness | 2 | 0 | 1 |
| tip_ok | 2 | 0 | 1 |
| ball | 1 | 0 | 1 |
| calibrate | 1 | 0 | 1 |
| chatter | 1 | 0 | 1 |
| cutting | 1 | 0 | 1 |
| cutting_force | 1 | 0 | 1 |
| deflection | 1 | 0 | 1 |
| dial | 1 | 0 | 1 |
| double | 1 | 0 | 1 |
| endmillspec | 1 | 0 | 1 |
| first | 1 | 0 | 1 |
| frequency | 1 | 0 | 1 |
| layout | 1 | 0 | 1 |
| measured | 1 | 0 | 1 |
| mode | 1 | 0 | 1 |
| natural | 1 | 0 | 1 |
| passing | 1 | 0 | 1 |
| resonance | 1 | 0 | 1 |
| sfu1204 | 1 | 0 | 1 |
| slide | 1 | 0 | 1 |
