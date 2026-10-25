# Probe runs

Measured by `evals/probe_runs.py` from 2 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | baseline | after |
|---|---|---|
| Tool calls | 41 | 72 |
| aicad calls | 10 | 19 |
| Lookups, missed | 11, 0 | 7, 0 |
| Re-search chains, ended in a miss | 2, 0 | 1, 0 |
| Tool errors | 2 | 1 |
| Failed builds | 0 | 1 |
| Wall time | 6h 44m | 22m 07s |
| In build/test/render/export | 4.9s (0%) | 3.5s (0%) |
| Output tokens | 25,391 | 29,513 |
| Cache reads | 3,076,635 | 6,407,495 |
| Cost, API-equivalent | $2.65 | $3.43 |
| of it cache rewrites after a long call | $0.97 | $0.52 |

## baseline

`transcript.jsonl`: claude-opus-5-5, 186 records.

| Measure | Value |
|---|---|
| **Tool calls** | 41 |
| aicad export | 2 · 3.3s |
| aicad render | 1 · 1.6s |
| aicad measure | 1 · 10.0s |
| aicad inspect | 1 · 5.6s |
| aicad help | 5 · 13.6s |
| read project | 11 · 4.5s |
| read other | 4 · 7.6s |
| edit project | 10 · 1m 02s |
| grep/glob | 2 · 7.6s |
| wait | 2 · 10m 01s |
| other | 2 · 1.8s |
| **Lookups** | 11, 0 missed |
| lookup: help | 9, 0 missed |
| lookup: skill | 2, 0 missed |
| **Re-search chains** | 2: 2.5 calls on average, the longest 3; 0 ended in a miss |
| **Failures** | 2 tool errors, 0 failed builds |
| **Wall time** | 6h 44m |
| in build/test/render/export | 4.9s (0% of wall) |
| in all aicad calls | 34.2s |
| in tool calls; the model the rest | 11m 57s; 6h 32m |
| waiting on background jobs | 10m 01s; 3 aicad calls ran in the background, untimed |
| **Tokens** | 82 input, 359,265 cache writes, 3,076,635 cache reads, 25,391 output (39 messages) |
| cache writes after a gap over 5 min | 259,033 tokens in 3 messages, $0.97: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $2.65: input $0.00, cache writes $1.35, cache reads $0.92, output $0.38 |

Re-search chains:

- calls 2–3 (2 of 2 calls looked things up; 5 lookups, 0 missed; found): `--find drawing` → `--help` → `--help` → `--find shop drawing tolerance` → `export --help`
- calls 4–6 (2 of 3 calls looked things up; 2 lookups, 0 missed; found): `fab` → `fab`

## after

`transcript.jsonl`: claude-opus-5-5, 279 records.

| Measure | Value |
|---|---|
| **Tool calls** | 72 |
| aicad export | 2 · 3.5s |
| aicad drawing | 12 · 5m 47s |
| aicad inspect | 2 · 14.3s |
| aicad help | 3 · 9.6s |
| read guide | 1 · 0.2s |
| read project | 32 · 7.6s |
| read other | 3 · 2.2s |
| edit project | 6 · 17.1s |
| grep/glob | 6 · 2.6s |
| wait | 3 · 10m 00s |
| other | 2 · 1.9s |
| **Lookups** | 7, 0 missed |
| lookup: help | 6, 0 missed |
| lookup: read | 1, 0 missed |
| **Re-search chains** | 1: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 1 failed builds |
| aicad diagnostics | `bad-drawing-args` (error) in 1, `not-measurable` (error) in 1, `unknown-role` (error) in 1 |
| **Wall time** | 22m 07s |
| in build/test/render/export | 3.5s (0% of wall) |
| in all aicad calls | 6m 14s |
| in tool calls; the model the rest | 16m 44s; 5m 23s |
| waiting on background jobs | 10m 00s; 4 aicad calls ran in the background, untimed |
| **Tokens** | 120 input, 284,953 cache writes, 6,407,495 cache reads, 29,513 output (60 messages) |
| cache writes after a gap over 5 min | 139,400 tokens in 1 messages, $0.52: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $3.43: input $0.00, cache writes $1.07, cache reads $1.92, output $0.44 |

Re-search chains:

- calls 2–3 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `--find shop drawing` → `--help` → `drawing` → `drawing --help`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| drawing | 5 | 0 | 2 |
| fab | 3 | 0 | 2 |
| shop | 2 | 0 | 2 |
| 2d | 1 | 0 | 1 |
| dxf | 1 | 0 | 1 |
| hole | 1 | 0 | 1 |
| machining | 1 | 0 | 1 |
| parts | 1 | 0 | 1 |
| pdf | 1 | 0 | 1 |
| render | 1 | 0 | 1 |
| svg | 1 | 0 | 1 |
| table | 1 | 0 | 1 |
| tapped | 1 | 0 | 1 |
| tolerance | 1 | 0 | 1 |
