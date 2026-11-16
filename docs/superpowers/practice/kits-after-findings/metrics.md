# Probe runs

Measured by `evals/probe_runs.py` from 2 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | after | baseline |
|---|---|---|
| Tool calls | 71 | 64 |
| aicad calls | 51 | 43 |
| Lookups, missed | 41, 6 | 49, 5 |
| Re-search chains, ended in a miss | 3, 0 | 4, 0 |
| Tool errors | 1 | 1 |
| Failed builds | 12 | 4 |
| Wall time | 14m (agent clock; the transcript span counts from the spawning message) | 17m (same) |
| In build/test/render/export | 2m 20s (1%) | 4m 34s (1%) |
| Output tokens | 67,651 | 70,672 |
| Cache reads | 8,430,775 | 8,437,556 |
| Cost, API-equivalent | $4.19 | $4.25 |
| of it cache rewrites after a long call | $0.00 | $0.00 |

## after

`a6b989ad2e39e0058.output`: claude-opus-5-5, 234 records.

| Measure | Value |
|---|---|
| **Tool calls** | 71 |
| aicad build | 19 · 1m 16s |
| aicad export | 2 · 13.0s |
| aicad render | 2 · 51.0s |
| aicad measure | 4 · 9.0s |
| aicad inspect | 5 · 14.8s |
| aicad catalog | 3 · 4.5s |
| aicad help | 13 · 18.0s |
| aicad skill | 1 · 0.7s |
| aicad analyse | 2 · 9.6s |
| read example | 3 · 1.6s |
| read project | 9 · 0.5s |
| read other | 1 · 0.8s |
| edit project | 4 · 1.4s |
| edit other | 2 · 0.2s |
| other | 1 · 0.4s |
| **Lookups** | 41, 6 missed |
| lookup: help | 27, 5 missed |
| lookup: skill | 3, 1 missed |
| lookup: read | 7, 0 missed |
| lookup: catalog | 3, 0 missed |
| lookup: grep | 1, 0 missed |
| **Re-search chains** | 3: 2.7 calls on average, the longest 4; 0 ended in a miss |
| **Failures** | 1 tool errors, 12 failed builds |
| aicad diagnostics | `(usage error)` (error) in 1, `ambiguous-part` (error) in 1, `bad-part` (error) in 1, `bad-point` (error) in 1, `encapsulation` (error) in 1, `invalid-solid` (error) in 1, `not-measurable` (error) in 1, `reference-cardinality` (error) in 1, `user-code-error` (error) in 1, `parts-overlap` (warning) in 1, `potential-overhang` (warning) in 1, `card-available` (info) in 2, `unused-port` (info) in 1 |
| **Wall time** | see FINDINGS (the first record is the spawning message) |
| in build/test/render/export | 2m 20s (1% of wall) |
| in all aicad calls | 3m 17s |
| in tool calls; the model the rest | 3m 21s; 7h 42m |
| **Tokens** | 138 input, 171,011 cache writes, 8,430,775 cache reads, 67,651 output (68 messages) |
| **Cost, API-equivalent** | $4.19: input $0.00, cache writes $0.64, cache reads $2.53, output $1.01 |

Re-search chains:

- calls 6–7 (2 of 2 calls looked things up; 2 lookups, 1 missed; found): `housing-electronics/example` → `examples/enclosure/project.toml`
- calls 12–15 (4 of 4 calls looked things up; 8 lookups, 4 missed; found): `materials` → `rf.PatchArray` → `PatchArray` → `aicad.kits.rf.PatchArray` → `--find PatchArray` → `project \| grep materials\|conductivity\|expansion\|permittiv\|emissiv\|service` → `holes \| grep panel\|insert\(\|pilot` → `project`
- calls 49–50 (2 of 2 calls looked things up; 5 lookups, 1 missed; found): `--find thermal.network name` → `thermal.network` → `thermal.enclosure` → `--find thermal.enclosure` → `thermal.enclosure`

## baseline

`add5c0c4852311a64.output`: claude-opus-5-5, 197 records.

| Measure | Value |
|---|---|
| **Tool calls** | 64 |
| aicad build | 12 · 2m 40s |
| aicad test | 1 · 19.9s |
| aicad export | 1 · 6.6s |
| aicad render | 5 · 1m 28s |
| aicad measure | 3 · 8.8s |
| aicad inspect | 2 · 6.8s |
| aicad catalog | 2 · 11.3s |
| aicad help | 14 · 21.8s |
| aicad skill | 3 · 2.3s |
| read example | 1 · 0.1s |
| read project | 10 · 0.9s |
| read other | 1 · 0.9s |
| edit project | 5 · 0.7s |
| edit other | 1 · 0.0s |
| grep/glob | 1 · 0.2s |
| other | 2 · 0.4s |
| **Lookups** | 49, 5 missed |
| lookup: help | 35, 4 missed |
| lookup: skill | 4, 0 missed |
| lookup: catalog | 3, 1 missed |
| lookup: read | 5, 0 missed |
| lookup: grep | 2, 0 missed |
| **Re-search chains** | 4: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 4 failed builds |
| aicad diagnostics | `duplicate-name` (error) in 1, `load-across-layers` (warning) in 1, `load-on-brace` (warning) in 1, `load-unsupported` (warning) in 1, `potential-overhang` (warning) in 1 |
| **Wall time** | see FINDINGS (the first record is the spawning message) |
| in build/test/render/export | 4m 34s (1% of wall) |
| in all aicad calls | 5m 24s |
| in tool calls; the model the rest | 5m 28s; 7h 43m |
| **Tokens** | 124 input, 176,872 cache writes, 8,437,556 cache reads, 70,672 output (61 messages) |
| **Cost, API-equivalent** | $4.25: input $0.00, cache writes $0.66, cache reads $2.53, output $1.06 |

Re-search chains:

- calls 4–5 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `housing-electronics` → `designing-an-object` → `housing-electronics --example`
- calls 6–7 (2 of 2 calls looked things up; 10 lookups, 3 missed; found): `--find thermal` → `--find heatsink` → `--find antenna patch` → `--find temperature` → `--find expansion` → `--find dissipation` → `--find TO-220` → `--find regulator` → `materials` → `traits`
- calls 9–10 (2 of 2 calls looked things up; 12 lookups, 2 missed; found): `--find cable entry` → `--find grommet` → `--find cable gland` → `--find IP65` → `--find outdoor` → `--find wall-mount` → `--find mount wall` → `gland` → `CableGland` → `--find GLAND_M16` → `breather` → `M3`
- calls 41–42 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `--find build_order step` → `build_order`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| after | 6 | skill | `housing-electronics/example` | unknown skill resource |
| after | 12 | help | `rf.PatchArray` | unknown help topic |
| after | 13 | help | `PatchArray` | unknown help topic |
| after | 13 | help | `aicad.kits.rf.PatchArray` | unknown help topic |
| after | 13 | help | `--find PatchArray` | unknown help topic |
| after | 50 | help | `--find thermal.enclosure` | no find hits |
| baseline | 6 | help | `--find heatsink` | no find hits |
| baseline | 6 | help | `--find dissipation` | no find hits |
| baseline | 6 | help | `--find TO-220` | no find hits |
| baseline | 9 | help | `--find IP65` | no find hits |
| baseline | 9 | catalog | `gland` | no catalog match |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| thermal | 7 | 1 | 2 |
| enclosure | 6 | 1 | 2 |
| project | 6 | 0 | 2 |
| patcharray | 4 | 4 | 1 |
| electronics | 4 | 1 | 2 |
| housing | 4 | 1 | 2 |
| rf | 3 | 2 | 1 |
| box | 3 | 0 | 2 |
| materials | 3 | 0 | 2 |
| panel | 3 | 0 | 2 |
| gland | 2 | 1 | 1 |
| breather | 2 | 0 | 1 |
| build_order | 2 | 0 | 1 |
| cable | 2 | 0 | 1 |
| cablegland | 2 | 0 | 1 |
| chamfer | 2 | 0 | 1 |
| electrics | 2 | 0 | 2 |
| expansion | 2 | 0 | 2 |
| frames | 2 | 0 | 2 |
| gland_m16 | 2 | 0 | 1 |
| holes | 2 | 0 | 2 |
| layout | 2 | 0 | 2 |
| mains_box | 2 | 0 | 1 |
| mount | 2 | 0 | 1 |
| network | 2 | 0 | 1 |
