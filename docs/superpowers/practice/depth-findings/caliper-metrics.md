# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## caliper

`caliper-transcript.jsonl`: claude-opus-5-5, 193 records.

| Measure | Value |
|---|---|
| **Tool calls** | 66 |
| aicad build | 14 · 2m 36s |
| aicad export | 1 · 27.5s |
| aicad render | 8 · 1m 54s |
| aicad drawing | 2 · 16.2s |
| aicad measure | 2 · 3.6s |
| aicad inspect | 3 · 20.9s |
| aicad catalog | 1 · 1.6s |
| aicad help | 13 · 22.8s |
| read guide | 2 · 0.9s |
| read example | 1 · 1.5s |
| read project | 11 · 1.7s |
| read other | 2 · 0.5s |
| edit project | 3 · 0.4s |
| edit other | 1 · 0.0s |
| grep/glob | 1 · 0.7s |
| other | 1 · 0.1s |
| **Lookups** | 45, 2 missed |
| lookup: help | 29, 2 missed |
| lookup: skill | 3, 0 missed |
| lookup: read | 9, 0 missed |
| lookup: catalog | 3, 0 missed |
| lookup: grep | 1, 0 missed |
| **Re-search chains** | 2: 2.5 calls on average, the longest 3; 0 ended in a miss |
| **Failures** | 1 tool errors, 7 failed builds |
| aicad diagnostics | `cnc-thin-wall` (error) in 3, `cnc-undercut` (error) in 3, `bad-allow` (error) in 1, `bad-drawing-args` (error) in 1, `cnc-inside-corner` (error) in 1, `invalid-solid` (error) in 1, `hole-edge` (warning) in 6, `cnc-hole-depth` (warning) in 3, `cut-second-wall` (warning) in 2, `parts-overlap` (warning) in 2, `short-engagement` (warning) in 2, `turn-stock` (info) in 3, `cnc-setups` (info) in 2, `cnc-stock` (info) in 2, `cnc-thread` (info) in 1, `unused-port` (info) in 1 |
| **Wall time** | 21m 09s |
| in build/test/render/export | 4m 57s (23% of wall) |
| in all aicad calls | 6m 02s |
| in tool calls; the model the rest | 6m 08s; 15m 02s |
| **Tokens** | 128 input, 275,619 cache writes, 12,221,991 cache reads, 86,866 output (63 messages) |
| **Cost, API-equivalent** | $6.00: input $0.00, cache writes $1.03, cache reads $3.67, output $1.30 |

Re-search chains:

- calls 5–6 (2 of 2 calls looked things up; 11 lookups, 2 missed; found): `--find square seal` → `--find brake caliper` → `--find piston bore` → `--find banjo` → `--find bleed` → `--find plug drilled` → `--find clamp_force` → `--find fit piston` → `examples/valve/parts/*.py` → `docs/guide/*.md` → `examples/valve/project.toml`
- calls 8–10 (2 of 3 calls looked things up; 6 lookups, 0 missed; found): `docs/guide/modelling.md` → `docs/guide/features.md` → `docs/guide/assemblies.md` → `docs/guide/holes.md` → `machining-parts` → `holes`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| caliper | 5 | help | `--find banjo` | no find hits |
| caliper | 5 | help | `--find bleed` | no find hits |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| fluid | 4 | 0 | 1 |
| project | 3 | 0 | 1 |
| clamp_force | 2 | 0 | 1 |
| fit | 2 | 0 | 1 |
| frames | 2 | 0 | 1 |
| holes | 2 | 0 | 1 |
| parts | 2 | 0 | 1 |
| piston | 2 | 0 | 1 |
| plug | 2 | 0 | 1 |
| seal | 2 | 0 | 1 |
| thread | 2 | 0 | 1 |
| banjo | 1 | 1 | 1 |
| bleed | 1 | 1 | 1 |
| an | 1 | 0 | 1 |
| api | 1 | 0 | 1 |
| assemblies | 1 | 0 | 1 |
| bore | 1 | 0 | 1 |
| bought | 1 | 0 | 1 |
| brake | 1 | 0 | 1 |
| build_order | 1 | 0 | 1 |
| caliper | 1 | 0 | 1 |
| capscrew | 1 | 0 | 1 |
| clamp_checks | 1 | 0 | 1 |
| datum | 1 | 0 | 1 |
| designing | 1 | 0 | 1 |
