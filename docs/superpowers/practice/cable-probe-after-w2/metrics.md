# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## w2-after

`agent-a22e901c9b44defce.jsonl`: claude-sonnet-5-5, 294 records.

| Measure | Value |
|---|---|
| **Tool calls** | 74 |
| aicad build | 5 · 13.7s |
| aicad test | 1 · 2.2s |
| aicad export | 2 · 7.7s |
| aicad render | 3 · 12.9s |
| aicad measure | 6 · 38.3s |
| aicad inspect | 2 · 6.3s |
| aicad catalog | 6 · 7.0s |
| aicad help | 5 · 7.6s |
| aicad skill | 1 · 0.8s |
| read project | 10 · 3.3s |
| read other | 2 · 0.3s |
| edit project | 21 · 4m 04s |
| grep/glob | 1 · 0.4s |
| python+aicad | 6 · 16.3s |
| other | 3 · 2m 02s |
| **Lookups** | 34, 0 missed |
| lookup: help | 17, 0 missed |
| lookup: read | 4, 0 missed |
| lookup: skill | 1, 0 missed |
| lookup: catalog | 11, 0 missed |
| lookup: grep | 1, 0 missed |
| **Re-search chains** | 2: 5.5 calls on average, the longest 9; 0 ended in a miss |
| **Failures** | 0 tool errors, 4 failed builds |
| aicad diagnostics | `bad-cable` (error) in 1, `invalid-solid` (error) in 1, `not-measurable` (error) in 1, `reserved-name` (error) in 1, `unknown-param` (error) in 1 |
| **Wall time** | 41m 10s |
| in build/test/render/export | 36.5s (1% of wall) |
| in all aicad calls | 1m 36s |
| in tool calls; the model the rest | 8m 00s; 33m 11s |
| **Tokens** | 142 input, 577,204 cache writes, 18,709,038 cache reads, 1,536 output (71 messages) |
| cache writes after a gap over 5 min | 18,392 tokens in 2 messages, $0.07: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $7.80: input $0.00, cache writes $2.16, cache reads $5.61, output $0.02 |

Re-search chains:

- calls 4–12 (7 of 9 calls looked things up; 19 lookups, 0 missed; found): `(index)` → `--find cable` → `cables` → `clips` → `docs/guide/cables.md` → `(index)` → `cable` → `terminal` → `parts.Spindle` → `DragChain` → `(none)` → `cable` → `terminal` → `spindle` → `mks_dlc32` → `Board` → `Nema` → `Spindle` → `Terminal`
- calls 19–20 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `cable\|port\(\|Clip\|hardware\|terminal\|junction\|Datum.frame` → `examples/plotter/parts/plotter.py` → `examples/plotter/lib/axis.py` → `clip`

## Across runs

### Missed lookups

None.

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| cable | 7 | 0 | 1 |
| terminal | 4 | 0 | 1 |
| clip | 3 | 0 | 1 |
| spindle | 3 | 0 | 1 |
| dragchain | 2 | 0 | 1 |
| plotter | 2 | 0 | 1 |
| 23hs22 | 1 | 0 | 1 |
| addressing | 1 | 0 | 1 |
| axis | 1 | 0 | 1 |
| board | 1 | 0 | 1 |
| boardspec | 1 | 0 | 1 |
| cablespec | 1 | 0 | 1 |
| chain | 1 | 0 | 1 |
| datum | 1 | 0 | 1 |
| drag | 1 | 0 | 1 |
| frame | 1 | 0 | 1 |
| hardware | 1 | 0 | 1 |
| jst | 1 | 0 | 1 |
| junction | 1 | 0 | 1 |
| measure | 1 | 0 | 1 |
| mks_dlc32 | 1 | 0 | 1 |
| nema | 1 | 0 | 1 |
| parts | 1 | 0 | 1 |
| port | 1 | 0 | 1 |
| xh | 1 | 0 | 1 |
