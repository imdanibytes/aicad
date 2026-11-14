# Probe runs

Measured by `evals/probe_runs.py` from 1 Claude Code transcript. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## lamp

`lamp-transcript.jsonl`: claude-opus-5-5, 303 records.

| Measure | Value |
|---|---|
| **Tool calls** | 95 |
| aicad build | 16 · 16m 36s |
| aicad export | 1 · 6.9s |
| aicad render | 5 · 4m 17s |
| aicad measure | 1 · 9.8s |
| aicad inspect | 8 · 34.5s |
| aicad catalog | 3 · 3.1s |
| aicad help | 18 · 25.6s |
| aicad skill | 2 · 1.0s |
| read example | 2 · 2.4s |
| read project | 6 · 0.2s |
| read other | 2 · 0.5s |
| edit project | 10 · 2m 04s |
| edit other | 1 · 0.0s |
| grep/glob | 17 · 3m 36s |
| wait | 2 · 0.8s |
| other | 1 · 0.1s |
| **Lookups** | 58, 1 missed |
| lookup: help | 41, 1 missed |
| lookup: skill | 2, 0 missed |
| lookup: read | 4, 0 missed |
| lookup: grep | 7, 0 missed |
| lookup: catalog | 4, 0 missed |
| **Re-search chains** | 5: 3.4 calls on average, the longest 6; 0 ended in a miss |
| **Failures** | 2 tool errors, 15 failed builds |
| aicad diagnostics | `no-effect` (error) in 2, `unassigned-feature` (error) in 2, `(usage error)` (error) in 1, `bad-feature-args` (error) in 1, `bad-joint` (error) in 1, `cnc-inside-corner` (error) in 1, `export-blocked` (error) in 1, `import-error` (error) in 1, `needs-body` (error) in 1, `cut-small-hole` (warning) in 3, `cnc-tap-depth` (warning) in 1, `parts-overlap` (warning) in 1, `cnc-setups` (info) in 2, `cnc-stock` (info) in 2, `hole-edge` (info) in 2 |
| **Wall time** | 49m 48s |
| in build/test/render/export | 21m 00s (42% of wall) |
| in all aicad calls | 22m 14s |
| in tool calls; the model the rest | 27m 56s; 21m 52s |
| waiting on background jobs | 0.8s; 3 aicad calls ran in the background, untimed |
| **Tokens** | 174 input, 296,200 cache writes, 16,956,533 cache reads, 129,713 output (87 messages) |
| **Cost, API-equivalent** | $8.14: input $0.00, cache writes $1.11, cache reads $5.09, output $1.95 |

Re-search chains:

- calls 5–8 (4 of 4 calls looked things up; 15 lookups, 0 missed; found): `--find extension spring` → `--find linkage parallelogram` → `--find tip over stands` → `mech.Linkage` → `mech.stands_ok` → `api` → `mech.CoilSpring` → `mech.CompressionSpring` → `mech.Swing` → `mech.Push` → `mech.Stop` → `mech.fits_ok` → `Pivot` → `examples/chair/parts/*.py` → `mech`
- calls 9–10 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `examples/chair/parts/chair.py` → `examples/chair/project.toml` → `examples/chair/parts/chair.py`
- calls 11–13 (3 of 3 calls looked things up; 6 lookups, 1 missed; found): `ride\|linkage\|swing\|pose` → `Linkage` → `mech.linkage` → `mech.LinkPin` → `mech.turns_ok` → `## .*[Ll]inkage`
- calls 25–30 (5 of 6 calls looked things up; 14 lookups, 0 missed; found): `holes \| grep bore\|fit\|shoulder\|pivot` → `ShoulderBolt` → `features \| grep ^  (Box\|Cylinder\|Holes\|Extrude\|Sketch\|Revolve\|Sphere\|Torus\|Tube\|Cone\|Fillet)\|cut=\|Sketch\.(rect\|circle\|polygon\|slot\|hull\|stadium)` → `Holes(hole\.\(bore\\|clearance\\|dowel\)` → `Sketch.stroke` → `self.fit(` → `fits_ok` → `mech.CoilSpring` → `Sketch.stroke` → `xyz` → `CableSpec` → `dowel pin 4` → `bumpon` → `Clip`
- calls 89–90 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `fab \| grep pivot\|build_order\|bolt\|fastener\|straight` → `fab`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| lamp | 12 | help | `mech.linkage` | unknown help topic |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| mech | 13 | 1 | 1 |
| linkage | 5 | 1 | 1 |
| holes | 3 | 0 | 1 |
| pivot | 3 | 0 | 1 |
| sketch | 3 | 0 | 1 |
| bore | 2 | 0 | 1 |
| cables | 2 | 0 | 1 |
| chair | 2 | 0 | 1 |
| coilspring | 2 | 0 | 1 |
| cut | 2 | 0 | 1 |
| dowel | 2 | 0 | 1 |
| fab | 2 | 0 | 1 |
| fit | 2 | 0 | 1 |
| fits_ok | 2 | 0 | 1 |
| project | 2 | 0 | 1 |
| shoulder | 2 | 0 | 1 |
| stroke | 2 | 0 | 1 |
| swing | 2 | 0 | 1 |
| all | 1 | 0 | 1 |
| an | 1 | 0 | 1 |
| api | 1 | 0 | 1 |
| bolt | 1 | 0 | 1 |
| box | 1 | 0 | 1 |
| build_order | 1 | 0 | 1 |
| bumpon | 1 | 0 | 1 |
