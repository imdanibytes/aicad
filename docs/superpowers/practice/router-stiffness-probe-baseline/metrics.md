# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## r2-baseline

`agent-a3eb546460531f53e.jsonl`: claude-sonnet-5-5, 339 records.

| Measure | Value |
|---|---|
| **Tool calls** | 84 |
| aicad build | 24 · 6m 59s |
| aicad export | 1 · 2.1s |
| aicad render | 1 · 7.0s |
| aicad measure | 6 · 22.2s |
| aicad inspect | 1 · 2.3s |
| aicad catalog | 2 · 6.4s |
| aicad help | 11 · 15.4s |
| aicad skill | 1 · 0.7s |
| read project | 7 · 2.8s |
| read other | 3 · 0.5s |
| edit project | 18 · 2m 38s |
| grep/glob | 3 · 1.6s |
| web | 1 · 6.2s |
| python+aicad | 1 · 4.3s |
| other | 4 · 2.8s |
| **Lookups** | 39, 2 missed |
| lookup: help | 27, 2 missed |
| lookup: skill | 3, 0 missed |
| lookup: catalog | 7, 0 missed |
| lookup: grep | 2, 0 missed |
| **Re-search chains** | 3: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 2 tool errors, 11 failed builds |
| aicad diagnostics | `unknown-check` (error) in 2, `chain-separator` (warning) in 5, `capacity-unknown` (warning) in 2, `unused-port` (info) in 1 |
| **Wall time** | 32m 04s |
| in build/test/render/export | 7m 08s (22% of wall) |
| in all aicad calls | 7m 55s |
| in tool calls; the model the rest | 10m 47s; 21m 17s |
| waiting on background jobs | 0.0s; 6 aicad calls ran in the background, untimed |
| **Tokens** | 164 input, 328,722 cache writes, 17,608,248 cache reads, 25,157 output (82 messages) |
| **Cost, API-equivalent** | $6.89: input $0.00, cache writes $1.23, cache reads $5.28, output $0.38 |

Re-search chains:

- calls 9–10 (2 of 2 calls looked things up; 5 lookups, 0 missed; found): `(index)` → `--find machining 3-axis mill pocket corner radius` → `--find tool reach hex key build order assembly sequence` → `machining-parts` → `machining-parts/decisions.md`
- calls 12–13 (2 of 2 calls looked things up; 9 lookups, 2 missed; found): `--find stiffness` → `--find rigidity` → `--find deflect` → `--find chatter` → `--find carriage load` → `--find moment capacity` → `(none)` → `mgn12h` → `sfu1204`
- calls 19–20 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `Load` → `Support` → `holds(` → `holds`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| r2-baseline | 12 | help | `--find carriage load` | no find hits |
| r2-baseline | 12 | help | `--find moment capacity` | no find hits |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| corner | 3 | 0 | 1 |
| holds | 3 | 0 | 1 |
| machining | 3 | 0 | 1 |
| mill | 3 | 0 | 1 |
| reach | 3 | 0 | 1 |
| tool | 3 | 0 | 1 |
| carriage | 2 | 1 | 1 |
| load | 2 | 1 | 1 |
| cnc | 2 | 0 | 1 |
| lints | 2 | 0 | 1 |
| parts | 2 | 0 | 1 |
| stiffness | 2 | 0 | 1 |
| capacity | 1 | 1 | 1 |
| moment | 1 | 1 | 1 |
| 6061 | 1 | 0 | 1 |
| assembly | 1 | 0 | 1 |
| axis | 1 | 0 | 1 |
| bk10 | 1 | 0 | 1 |
| build | 1 | 0 | 1 |
| carbide | 1 | 0 | 1 |
| chatter | 1 | 0 | 1 |
| close | 1 | 0 | 1 |
| cutting | 1 | 0 | 1 |
| cutting_force | 1 | 0 | 1 |
| decisions | 1 | 0 | 1 |
