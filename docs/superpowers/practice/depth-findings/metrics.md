# Probe runs

Measured by `evals/probe_runs.py` from 3 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | blower | caliper | lamp |
|---|---|---|---|
| Tool calls | 97 | 66 | 95 |
| aicad calls | 52 | 44 | 54 |
| Lookups, missed | 41, 3 | 45, 2 | 58, 1 |
| Re-search chains, ended in a miss | 2, 0 | 2, 0 | 5, 0 |
| Tool errors | 3 | 1 | 2 |
| Failed builds | 5 | 7 | 15 |
| Wall time | 1h 13m | 21m 09s | 49m 48s |
| In build/test/render/export | 16m 16s (22%) | 4m 57s (23%) | 21m 00s (42%) |
| Output tokens | 78,806 | 86,866 | 129,713 |
| Cache reads | 15,016,453 | 12,221,991 | 16,956,533 |
| Cost, API-equivalent | $9.41 | $6.00 | $8.14 |
| of it cache rewrites after a long call | $2.79 | $0.00 | $0.00 |

## blower

`blower-transcript.jsonl`: claude-opus-5-5, 289 records.

| Measure | Value |
|---|---|
| **Tool calls** | 97 |
| aicad build | 16 · 3m 01s |
| aicad export | 1 · 10m 01s |
| aicad render | 15 · 3m 14s |
| aicad measure | 4 · 31.6s |
| aicad inspect | 1 · 9.1s |
| aicad catalog | 3 · 4.8s |
| aicad help | 11 · 16.9s |
| aicad skill | 1 · 0.6s |
| read guide | 2 · 0.6s |
| read example | 1 · 0.2s |
| read project | 15 · 1.5s |
| read other | 4 · 2.0s |
| edit project | 5 · 1.1s |
| edit other | 1 · 0.0s |
| grep/glob | 1 · 0.2s |
| python+aicad | 2 · 1.0s |
| wait | 10 · 41m 34s |
| other | 4 · 0.2s |
| **Lookups** | 41, 3 missed |
| lookup: help | 25, 1 missed |
| lookup: skill | 2, 0 missed |
| lookup: read | 7, 0 missed |
| lookup: catalog | 5, 2 missed |
| lookup: grep | 2, 0 missed |
| **Re-search chains** | 2: 2.5 calls on average, the longest 3; 0 ended in a miss |
| **Failures** | 3 tool errors, 5 failed builds |
| aicad diagnostics | `needs-body` (error) in 3, `not-measurable` (error) in 3, `bad-feature-args` (error) in 1, `unknown-check` (error) in 1, `unknown-reference` (error) in 1, `user-code-error` (error) in 1, `potential-overhang` (warning) in 7, `hole-edge` (warning) in 2, `parts-overlap` (warning) in 1, `card-available` (info) in 1, `hole-stops-at-wall` (info) in 1, `holes-available` (info) in 1 |
| **Wall time** | 1h 13m |
| in build/test/render/export | 16m 16s (22% of wall) |
| in all aicad calls | 17m 19s |
| in tool calls; the model the rest | 58m 59s; 14m 10s |
| waiting on background jobs | 41m 34s; 7 aicad calls ran in the background, untimed |
| **Tokens** | 182 input, 991,712 cache writes, 15,016,453 cache reads, 78,806 output (91 messages) |
| cache writes after a gap over 5 min | 745,115 tokens in 4 messages, $2.79: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $9.41: input $0.00, cache writes $3.72, cache reads $4.50, output $1.18 |

Re-search chains:

- calls 7–8 (2 of 2 calls looked things up; 5 lookups, 2 missed; found): `motor` → `bldc` → `set screw` → `docs/guide/bought-parts.md` → `docs/guide/projects.md`
- calls 9–11 (3 of 3 calls looked things up; 7 lookups, 1 missed; found): `fdm` → `--find rotor spin rotate clearance swept` → `Moved` → `mech.Swing` → `mech.Spin` → `examples/knob/project.toml` → `examples/knob/parts/*.py`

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
| blower | 7 | catalog | `bldc` | no catalog match |
| blower | 7 | catalog | `set screw` | no catalog match |
| blower | 10 | help | `mech.Spin` | unknown help topic |
| caliper | 5 | help | `--find banjo` | no find hits |
| caliper | 5 | help | `--find bleed` | no find hits |
| lamp | 12 | help | `mech.linkage` | unknown help topic |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| mech | 16 | 2 | 2 |
| project | 10 | 0 | 3 |
| holes | 7 | 0 | 3 |
| linkage | 5 | 1 | 1 |
| fit | 4 | 0 | 2 |
| fluid | 4 | 0 | 1 |
| parts | 4 | 0 | 2 |
| an | 3 | 0 | 3 |
| bore | 3 | 0 | 2 |
| centre_of_mass | 3 | 0 | 2 |
| designing | 3 | 0 | 3 |
| features | 3 | 0 | 3 |
| frame | 3 | 0 | 2 |
| gap | 3 | 0 | 2 |
| object | 3 | 0 | 3 |
| out | 3 | 0 | 2 |
| pivot | 3 | 0 | 1 |
| sketch | 3 | 0 | 1 |
| swing | 3 | 0 | 2 |
| screw | 2 | 1 | 2 |
| spin | 2 | 1 | 1 |
| api | 2 | 0 | 2 |
| bought | 2 | 0 | 2 |
| build_order | 2 | 0 | 2 |
| build_volume | 2 | 0 | 1 |
