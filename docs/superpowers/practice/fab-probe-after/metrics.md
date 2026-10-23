# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## f1-after

`agent-a2d7b848d5f6c4a02.jsonl`: claude-sonnet-5-5, 65 records.

| Measure | Value |
|---|---|
| **Tool calls** | 13 |
| aicad export | 1 · 4.1s |
| aicad help | 3 · 12.5s |
| read project | 2 · 2.3s |
| edit project | 1 · 2.7s |
| wait | 4 · 6m 10s |
| other | 2 · 2.4s |
| **Lookups** | 3, 0 missed |
| lookup: help | 3, 0 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 3 tool errors, 0 failed builds |
| **Wall time** | 7m 23s |
| in build/test/render/export | 4.1s (1% of wall) |
| in all aicad calls | 16.6s |
| in tool calls; the model the rest | 6m 31s; 52.8s |
| waiting on background jobs | 6m 10s; 1 aicad call ran in the background, untimed |
| **Tokens** | 24 input, 123,570 cache writes, 489,402 cache reads, 4,627 output (12 messages) |
| cache writes after a gap over 5 min | 53,237 tokens in 1 messages, $0.20: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $0.68: input $0.00, cache writes $0.46, cache reads $0.15, output $0.07 |

Re-search chains:

- calls 1–2 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `--find fab bom export` → `fab`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| fab | 2 | 0 | 1 |
| bom | 1 | 0 | 1 |
| export | 1 | 0 | 1 |
