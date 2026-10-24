# Probe runs

Measured by `evals/probe_runs.py` from 2 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | baseline | after |
|---|---|---|
| Tool calls | 60 | 34 |
| aicad calls | 23 | 10 |
| Lookups, missed | 20, 2 | 6, 0 |
| Re-search chains, ended in a miss | 1, 0 | 0, 0 |
| Tool errors | 1 | 0 |
| Failed builds | 0 | 0 |
| Wall time | 2h 17m | 2h 12m |
| In build/test/render/export | 5m 13s (4%) | 27.2s (0%) |
| Output tokens | 44,299 | 16,316 |
| Cache reads | 7,487,477 | 2,135,698 |
| Cost, API-equivalent | $3.54 | $1.19 |
| of it cache rewrites after a long call | $0.00 | $0.00 |

## baseline

`base.jsonl`: claude-opus-5-5, 240 records.

| Measure | Value |
|---|---|
| **Tool calls** | 60 |
| aicad build | 3 · 34.9s |
| aicad export | 1 · 1.9s |
| aicad render | 7 · 4m 36s |
| aicad measure | 2 · 18.4s |
| aicad inspect | 3 · 32.2s |
| aicad help | 7 · 28.9s |
| read project | 20 · 19.6s |
| read other | 2 · 0.2s |
| edit project | 11 · 36.5s |
| wait | 1 · 3.0s |
| other | 3 · 9.3s |
| **Lookups** | 20, 2 missed |
| lookup: help | 20, 2 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 0 failed builds |
| aicad diagnostics | `cnc-hole-depth` (info) in 2, `cnc-stock` (info) in 2, `cnc-thread` (info) in 1, `rail-datum` (info) in 1 |
| **Wall time** | 2h 17m |
| in build/test/render/export | 5m 13s (4% of wall) |
| in all aicad calls | 6m 32s |
| in tool calls; the model the rest | 7m 36s; 2h 09m |
| waiting on background jobs | 3.0s; 1 aicad call ran in the background, untimed |
| **Tokens** | 112 input, 166,473 cache writes, 7,487,477 cache reads, 44,299 output (56 messages) |
| **Cost, API-equivalent** | $3.54: input $0.00, cache writes $0.62, cache reads $2.25, output $0.66 |

Re-search chains:

- calls 3–4 (2 of 2 calls looked things up; 9 lookups, 1 missed; found): `--find exploded explode` → `--find assembly order` → `--find sequence` → `--find mate` → `--find translate offset` → `--find render` → `--find highlight` → `--find order` → `--find attach`

## after

`after.jsonl`: claude-opus-5-5, 138 records.

| Measure | Value |
|---|---|
| **Tool calls** | 34 |
| aicad export | 1 · 2.0s |
| aicad render | 4 · 25.2s |
| aicad inspect | 1 · 21.6s |
| aicad help | 4 · 13.6s |
| read project | 10 · 4.4s |
| read other | 1 · 1.9s |
| edit project | 4 · 7.6s |
| grep/glob | 2 · 5.4s |
| wait | 5 · 5m 40s |
| other | 2 · 1.9s |
| **Lookups** | 6, 0 missed |
| lookup: help | 6, 0 missed |
| **Re-search chains** | none |
| **Failures** | 0 tool errors, 0 failed builds |
| **Wall time** | 2h 12m |
| in build/test/render/export | 27.2s (0% of wall) |
| in all aicad calls | 1m 02s |
| in tool calls; the model the rest | 7m 02s; 2h 05m |
| waiting on background jobs | 5m 40s; 3 aicad calls ran in the background, untimed |
| **Tokens** | 54 input, 81,605 cache writes, 2,135,698 cache reads, 16,316 output (27 messages) |
| **Cost, API-equivalent** | $1.19: input $0.00, cache writes $0.31, cache reads $0.64, output $0.24 |

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| baseline | 3 | help | `--find exploded explode` | no find hits |
| baseline | 13 | help | `Part \| grep at(\\|def at\\|\.at\b\\|move\\|translate` | no grep hits |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| order | 3 | 0 | 2 |
| explode | 2 | 1 | 2 |
| exploded | 2 | 1 | 2 |
| part | 2 | 1 | 1 |
| translate | 2 | 1 | 1 |
| assembly | 2 | 0 | 2 |
| build_order | 2 | 0 | 2 |
| fab | 2 | 0 | 2 |
| render | 2 | 0 | 2 |
| step | 2 | 0 | 2 |
| move | 1 | 1 | 1 |
| attach | 1 | 0 | 1 |
| axis | 1 | 0 | 1 |
| build | 1 | 0 | 1 |
| centre | 1 | 0 | 1 |
| file | 1 | 0 | 1 |
| frames | 1 | 0 | 1 |
| highlight | 1 | 0 | 1 |
| joint | 1 | 0 | 1 |
| legend | 1 | 0 | 1 |
| mass | 1 | 0 | 1 |
| mate | 1 | 0 | 1 |
| notes | 1 | 0 | 1 |
| offset | 1 | 0 | 1 |
| only | 1 | 0 | 1 |
