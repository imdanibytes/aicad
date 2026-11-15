# Probe runs

Measured by `evals/probe_runs.py` from 3 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | blower | caliper | lamp |
|---|---|---|---|
| Tool calls | 93 | 74 | 115 |
| aicad calls | 52 | 46 | 67 |
| Lookups, missed | 36, 1 | 42, 2 | 59, 6 |
| Re-search chains, ended in a miss | 0, 0 | 2, 0 | 4, 0 |
| Tool errors | 2 | 1 | 1 |
| Failed builds | 6 | 12 | 18 |
| Wall time | 26m 05s | 25m 06s | 1h 47m |
| In build/test/render/export | 6m 39s (25%) | 6m 34s (26%) | 38m 43s (36%) |
| Output tokens | 112,151 | 105,158 | 149,459 |
| Cache reads | 17,690,603 | 11,358,985 | 23,325,646 |
| Cost, API-equivalent | $7.99 | $5.81 | $15.72 |
| of it cache rewrites after a long call | $0.00 | $0.00 | $5.38 |

## blower

`after-blower-transcript.jsonl`: claude-opus-5-5, 301 records.

| Measure | Value |
|---|---|
| **Tool calls** | 93 |
| aicad build | 17 · 3m 34s |
| aicad test | 2 · 20.1s |
| aicad export | 1 · 40.5s |
| aicad render | 11 · 2m 05s |
| aicad measure | 4 · 13.4s |
| aicad inspect | 1 · 3.1s |
| aicad catalog | 1 · 1.9s |
| aicad help | 13 · 22.0s |
| aicad skill | 1 · 0.8s |
| aicad card | 1 · 0.5s |
| read project | 23 · 3.4s |
| read other | 4 · 1.6s |
| edit project | 7 · 2.1s |
| grep/glob | 6 · 4.2s |
| other | 1 · 0.2s |
| **Lookups** | 36, 1 missed |
| lookup: help | 29, 0 missed |
| lookup: skill | 3, 0 missed |
| lookup: catalog | 3, 1 missed |
| lookup: card | 1, 0 missed |
| **Re-search chains** | none |
| **Failures** | 2 tool errors, 6 failed builds |
| aicad diagnostics | `(usage error)` (error) in 1, `ambiguous-part` (error) in 1, `bad-render-args` (error) in 1, `unknown-path` (error) in 1, `unknown-role` (error) in 1, `hole-edge` (warning) in 10, `potential-overhang` (warning) in 2, `cut-second-wall` (warning) in 1, `load-across-layers` (warning) in 1, `parts-overlap` (warning) in 1, `hole-stops-at-wall` (info) in 2, `unused-allow` (info) in 1, `unused-port` (info) in 1 |
| **Wall time** | 26m 05s |
| in build/test/render/export | 6m 39s (25% of wall) |
| in all aicad calls | 7m 21s |
| in tool calls; the model the rest | 7m 30s; 18m 35s |
| **Tokens** | 180 input, 266,005 cache writes, 17,690,603 cache reads, 112,151 output (89 messages) |
| **Cost, API-equivalent** | $7.99: input $0.00, cache writes $1.00, cache reads $5.31, output $1.68 |

## caliper

`after-caliper-transcript.jsonl`: claude-opus-5-5, 240 records.

| Measure | Value |
|---|---|
| **Tool calls** | 74 |
| aicad build | 7 · 2m 47s |
| aicad export | 1 · 1m 40s |
| aicad render | 6 · 2m 07s |
| aicad drawing | 2 · 18.5s |
| aicad measure | 1 · 4.9s |
| aicad inspect | 13 · 33.6s |
| aicad catalog | 1 · 0.5s |
| aicad help | 14 · 19.3s |
| aicad skill | 1 · 0.6s |
| read example | 2 · 0.6s |
| read project | 12 · 1.0s |
| read other | 3 · 0.7s |
| edit project | 2 · 0.6s |
| edit other | 3 · 1.0s |
| grep/glob | 4 · 1.1s |
| other | 2 · 0.6s |
| **Lookups** | 42, 2 missed |
| lookup: help | 33, 2 missed |
| lookup: skill | 3, 0 missed |
| lookup: read | 3, 0 missed |
| lookup: catalog | 1, 0 missed |
| lookup: grep | 2, 0 missed |
| **Re-search chains** | 2: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 12 failed builds |
| aicad diagnostics | `cnc-undercut` (error) in 5, `bad-allow` (error) in 2, `no-effect` (error) in 2, `ambiguous-part` (error) in 1, `bad-drawing-args` (error) in 1, `bad-feature-args` (error) in 1, `cnc-inside-corner` (error) in 1, `duplicate-name` (error) in 1, `invalid-sketch` (error) in 1, `needs-body` (error) in 1, `unknown-param` (error) in 1, `cut-second-wall` (warning) in 4, `hole-edge` (warning) in 3, `cnc-tap-depth` (warning) in 1, `cnc-thin-wall` (warning) in 1, `short-engagement` (warning) in 1, `cnc-stock` (info) in 2, `cnc-setups` (info) in 1 |
| **Wall time** | 25m 06s |
| in build/test/render/export | 6m 34s (26% of wall) |
| in all aicad calls | 7m 51s |
| in tool calls; the model the rest | 7m 56s; 17m 10s |
| **Tokens** | 144 input, 218,552 cache writes, 11,358,985 cache reads, 105,158 output (71 messages) |
| **Cost, API-equivalent** | $5.81: input $0.00, cache writes $0.82, cache reads $3.41, output $1.58 |

Re-search chains:

- calls 4–5 (2 of 2 calls looked things up; 4 lookups, 1 missed; found): `--find square seal` → `--find banjo bleed` → `--find piston fit bore` → `machining-parts`
- calls 16–17 (2 of 2 calls looked things up; 7 lookups, 0 missed; found): `Part.fit` → `Part.port` → `hole.tapped` → `thread.metric` → `drawing` → `Part` → `materials`

## lamp

`after-lamp-transcript.jsonl`: claude-opus-5-5, 344 records.

| Measure | Value |
|---|---|
| **Tool calls** | 115 |
| aicad build | 30 · 37m 51s |
| aicad export | 3 · 7.8s |
| aicad render | 9 · 44.6s |
| aicad inspect | 1 · 2.1s |
| aicad catalog | 4 · 7.9s |
| aicad help | 19 · 18.3s |
| aicad skill | 1 · 0.7s |
| read example | 5 · 2.7s |
| read project | 12 · 1.3s |
| read other | 1 · 0.2s |
| edit project | 10 · 4.5s |
| edit other | 1 · 0.0s |
| grep/glob | 11 · 2.6s |
| wait | 7 · 42m 32s |
| other | 1 · 0.1s |
| **Lookups** | 59, 6 missed |
| lookup: help | 32, 0 missed |
| lookup: skill | 2, 0 missed |
| lookup: read | 10, 0 missed |
| lookup: grep | 4, 1 missed |
| lookup: catalog | 11, 5 missed |
| **Re-search chains** | 4: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 1 tool errors, 18 failed builds |
| aicad diagnostics | `cnc-undercut` (error) in 5, `needs-body` (error) in 4, `no-effect` (error) in 3, `bad-export-args` (error) in 1, `bad-point` (error) in 1, `cable-unfixed` (warning) in 3, `parts-overlap` (warning) in 2, `cnc-hole-depth` (warning) in 1, `cnc-setups` (info) in 1, `cnc-stock` (info) in 1, `cnc-thread` (info) in 1 |
| **Wall time** | 1h 47m |
| in build/test/render/export | 38m 43s (36% of wall) |
| in all aicad calls | 39m 12s |
| in tool calls; the model the rest | 1h 21m; 25m 52s |
| waiting on background jobs | 42m 32s; 8 aicad calls ran in the background, untimed |
| **Tokens** | 222 input, 1,728,039 cache writes, 23,325,646 cache reads, 149,459 output (111 messages) |
| cache writes after a gap over 5 min | 1,434,795 tokens in 5 messages, $5.38: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $15.72: input $0.00, cache writes $6.48, cache reads $7.00, output $2.24 |

Re-search chains:

- calls 10–11 (2 of 2 calls looked things up; 5 lookups, 0 missed; found): `--find tip over topple` → `shoulder` → `Pivot` → `no tip-over check` → `mech.stands_ok`
- calls 13–14 (2 of 2 calls looked things up; 11 lookups, 5 missed; found): `switch` → `led` → `heatsink` → `extension` → `cable_spec` → `CableSpec` → `washer` → `dc_jack` → `mech.ExtensionSpec` → `mech.fits_ok` → `Part.fit`
- calls 21–22 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `features \| grep sketch\.\\|^  Box\\|^  Cylinder\\|Extrude(\\|Holes(\\|\.at(\\|axis=` → `features`
- calls 27–28 (2 of 2 calls looked things up; 4 lookups, 1 missed; found): `bought = True\\|bought=True` → `^    process = "none"` → `traits` → `examples/plotter_axis/parts/axis.py`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| blower | 52 | catalog | `set screw` | no catalog match |
| caliper | 4 | help | `--find banjo bleed` | no find hits |
| caliper | 62 | help | `drawing --help \| grep ^\s+--` | no grep hits |
| lamp | 13 | catalog | `led` | no catalog match |
| lamp | 13 | catalog | `heatsink` | no catalog match |
| lamp | 13 | catalog | `extension` | no catalog match |
| lamp | 13 | catalog | `cable_spec` | no catalog match |
| lamp | 13 | catalog | `CableSpec` | no catalog match |
| lamp | 27 | grep | `bought = True\\|bought=True` | no grep hits |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| mech | 15 | 0 | 3 |
| holes | 8 | 0 | 3 |
| part | 6 | 0 | 2 |
| features | 5 | 0 | 3 |
| fit | 5 | 0 | 2 |
| fluid | 4 | 0 | 1 |
| screw | 3 | 1 | 2 |
| set | 3 | 1 | 1 |
| api | 3 | 0 | 3 |
| bolt | 3 | 0 | 2 |
| chair | 3 | 0 | 1 |
| check | 3 | 0 | 2 |
| insert | 3 | 0 | 1 |
| joint | 3 | 0 | 2 |
| screw_fits | 3 | 0 | 2 |
| tapped | 3 | 0 | 3 |
| thread | 3 | 0 | 1 |
| axis | 2 | 0 | 1 |
| bore | 2 | 0 | 2 |
| building | 2 | 0 | 2 |
| cables | 2 | 0 | 1 |
| centre_of_mass | 2 | 0 | 2 |
| fits_ok | 2 | 0 | 2 |
| frame | 2 | 0 | 1 |
| gap | 2 | 0 | 2 |
