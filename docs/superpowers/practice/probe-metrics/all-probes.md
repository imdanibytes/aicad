# Probe runs

Measured by `evals/probe_runs.py` from 9 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | router baseline | cable baseline | cable after a | cable after b | Strandbeest | orrery | SCARA | CoreXY run 1 | CoreXY run 2 |
|---|---|---|---|---|---|---|---|---|---|
| Tool calls | 81 | 88 | 89 | 97 | 78 | 102 | 119 | 141 | 130 |
| aicad calls | 64 | 38 | 45 | 55 | 39 | 47 | 80 | 85 | 51 |
| Lookups, missed | 53, 12 | 51, 8 | 53, 9 | 30, 1 | 37, 1 | 56, 8 | 61, 4 | 84, 11 | 19, 0 |
| Re-search chains, ended in a miss | 3, 0 | 2, 0 | 4, 0 | 2, 0 | 3, 0 | 6, 0 | 5, 0 | 5, 0 | 3, 0 |
| Tool errors | 2 | 5 | 3 | 3 | 2 | 3 | 5 | 5 | 3 |
| Failed builds | 30 | 4 | 5 | 10 | 11 | 14 | 25 | 33 | 9 |
| Wall time | 54m 31s | 1h 03m | 43m 46s | 2h 01m | 55m 14s | 55m 08s | 1h 31m | 1h 33m | 3h 18m |
| In build/test/render/export | 17m 11s (32%) | 17m 02s (27%) | 11m 42s (27%) | 1h 08m (57%) | 6m 13s (11%) | 21m 51s (40%) | 44m 17s (48%) | 37m 38s (40%) | 36m 11s (18%) |
| Output tokens | 16,110 | 34,743 | 78,612 | 39,077 | 54,266 | 59,776 | 49,183 | 56,346 | 1,729 |
| Cache reads | 19,849,189 | 18,274,679 | 18,566,900 | 24,691,818 | 14,709,361 | 22,104,368 | 35,343,199 | 53,826,987 | 27,072,376 |
| Cost, API-equivalent | $7.86 | $10.11 | $8.25 | $25.02 | $6.46 | $9.05 | $13.38 | $24.99 | $27.99 |
| of it cache rewrites after a long call | $0.00 | $2.60 | $0.00 | $13.50 | $0.00 | $0.00 | $0.00 | $4.94 | $18.39 |

## router baseline

`agent-a4b529f6e81e701fe.jsonl`: claude-sonnet-5-5, 321 records.

| Measure | Value |
|---|---|
| **Tool calls** | 81 |
| aicad build | 35 · 14m 41s |
| aicad test | 2 · 2m 12s |
| aicad export | 1 · 4.6s |
| aicad render | 2 · 12.4s |
| aicad measure | 5 · 16.3s |
| aicad inspect | 2 · 2.8s |
| aicad catalog | 3 · 6.6s |
| aicad help | 10 · 7.4s |
| aicad skill | 3 · 2.2s |
| aicad card | 1 · 1.4s |
| read example | 2 · 1.5s |
| read project | 3 · 0.0s |
| read other | 2 · 0.6s |
| edit project | 4 · 2.4s |
| python+aicad | 5 · 5.2s |
| other | 1 · 0.6s |
| **Lookups** | 53, 12 missed |
| lookup: help | 12, 0 missed |
| lookup: skill | 6, 0 missed |
| lookup: catalog | 24, 11 missed |
| lookup: read | 5, 0 missed |
| lookup: grep | 1, 1 missed |
| lookup: python | 4, 0 missed |
| lookup: card | 1, 0 missed |
| **Re-search chains** | 3: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 2 tool errors, 30 failed builds |
| aicad diagnostics | `duplicate-name` (error) in 5, `port-mismatch` (error) in 2, `bad-feature-args` (error) in 1, `bad-hole` (error) in 1, `bad-override` (error) in 1, `bad-port` (error) in 1, `bad-target` (error) in 1, `needs-body` (error) in 1, `not-measurable` (error) in 1, `unknown-material` (error) in 1, `capacity-unknown` (warning) in 3, `port-obstructed` (warning) in 1, `card-available` (info) in 10, `unused-port` (info) in 4 |
| **Wall time** | 54m 31s |
| in build/test/render/export | 17m 11s (32% of wall) |
| in all aicad calls | 17m 47s |
| in tool calls; the model the rest | 17m 56s; 36m 34s |
| **Tokens** | 154 input, 444,740 cache writes, 19,849,189 cache reads, 16,110 output (77 messages) |
| **Cost, API-equivalent** | $7.86: input $0.00, cache writes $1.67, cache reads $5.95, output $0.24 |

Re-search chains:

- calls 5–6 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `building-mechanisms` → `skill --help` → `building-mechanisms/resources/decisions.md`
- calls 8–9 (2 of 2 calls looked things up; 14 lookups, 11 missed; found): `mgn12` → `mgn15` → `sfu1204` → `ballscrew` → `ball screw` → `extrusion` → `2040` → `spindle` → `nema23` → `BK12` → `BF12` → `drag` → `router` → `''`
- calls 14–15 (2 of 2 calls looked things up; 3 lookups, 1 missed; found): `Rail(\\|Carriage(\\|\.rail\b` → `building-mechanisms/resources/numbers.md` → `structure`

## cable baseline

`agent-a8c19d9247acbca6e.jsonl`: claude-sonnet-5-5, 367 records.

| Measure | Value |
|---|---|
| **Tool calls** | 88 |
| aicad build | 8 · 10m 31s |
| aicad export | 1 · 6m 09s |
| aicad render | 7 · 21.3s |
| aicad measure | 8 · 19.7s |
| aicad inspect | 1 · 5.9s |
| aicad catalog | 4 · 10.5s |
| aicad help | 7 · 7.1s |
| aicad skill | 2 · 0.8s |
| read project | 17 · 3.6s |
| read other | 11 · 4.1s |
| edit project | 12 · 4.9s |
| grep/glob | 4 · 1.7s |
| wait | 4 · 10m 32s |
| other | 2 · 0.9s |
| **Lookups** | 51, 8 missed |
| lookup: help | 24, 0 missed |
| lookup: skill | 2, 0 missed |
| lookup: catalog | 14, 5 missed |
| lookup: grep | 10, 2 missed |
| lookup: card | 1, 1 missed |
| **Re-search chains** | 2: 5.0 calls on average, the longest 7; 0 ended in a miss |
| **Failures** | 5 tool errors, 4 failed builds |
| aicad diagnostics | `(usage error)` (error) in 1, `bad-override` (error) in 1, `needs-body` (error) in 1, `not-measurable` (error) in 1, `unknown-param` (error) in 1, `unused-port` (info) in 1 |
| **Wall time** | 1h 03m |
| in build/test/render/export | 17m 02s (27% of wall) |
| in all aicad calls | 17m 46s |
| in tool calls; the model the rest | 28m 26s; 34m 48s |
| waiting on background jobs | 10m 32s; 4 aicad calls ran in the background, untimed |
| **Tokens** | 152 input, 1,094,066 cache writes, 18,274,679 cache reads, 34,743 output (76 messages) |
| cache writes after a gap over 5 min | 692,179 tokens in 2 messages, $2.60: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $10.11: input $0.00, cache writes $4.10, cache reads $5.48, output $0.52 |

Re-search chains:

- calls 8–14 (5 of 7 calls looked things up; 32 lookups, 6 missed; found): `cable` → `drag chain` → `wire` → `cable` → `wire` → `connector` → `limit switch` → `switch` → `ferrule` → `controller` → `features` → `frames` → `lints` → `gears` → `belts` → `screws` → `cutting` → `holes` → `layout` → `threads` → `addressing` → `api` → `materials` → `fdm` → `structure` → `project` → `cable\|wire\|harness\|conductor` → `cable\|wire\|harness\|conductor\|bend radius\|bend_radius` → `cable\|wire\|harness` → `building-mechanisms` → `cable\|wire\|harness\|chain\|fill` → `cable\|wire\|harness`
- calls 18–20 (2 of 3 calls looked things up; 4 lookups, 1 missed; found): `23HS22` → `DC52` → `nema` → `\.center\|bbox\|position of\|world`

## cable after a

`agent-aa8504c949f2b6ad5.jsonl`: claude-sonnet-5-5, 348 records.

| Measure | Value |
|---|---|
| **Tool calls** | 89 |
| aicad build | 10 · 11m 22s |
| aicad export | 1 · 1.7s |
| aicad render | 5 · 17.8s |
| aicad measure | 4 · 32.2s |
| aicad inspect | 9 · 33.7s |
| aicad catalog | 5 · 8.7s |
| aicad help | 10 · 8.2s |
| aicad skill | 1 · 1.3s |
| read guide | 2 · 3.0s |
| read example | 3 · 0.1s |
| read project | 11 · 3.7s |
| read other | 11 · 1.4s |
| edit project | 10 · 19.7s |
| edit other | 1 · 0.5s |
| grep/glob | 4 · 2.3s |
| python+aicad | 1 · 0.8s |
| other | 1 · 0.4s |
| **Lookups** | 53, 9 missed |
| lookup: help | 19, 1 missed |
| lookup: catalog | 20, 6 missed |
| lookup: read | 7, 0 missed |
| lookup: grep | 5, 2 missed |
| lookup: skill | 1, 0 missed |
| lookup: card | 1, 0 missed |
| **Re-search chains** | 4: 3.8 calls on average, the longest 6; 0 ended in a miss |
| **Failures** | 3 tool errors, 5 failed builds |
| aicad diagnostics | `(usage error)` (error) in 1, `bad-cable` (error) in 1, `not-measurable` (error) in 1, `unknown-param` (error) in 1, `unknown-path` (error) in 1, `chain-separator` (warning) in 6, `unused-port` (info) in 1 |
| **Wall time** | 43m 46s |
| in build/test/render/export | 11m 42s (27% of wall) |
| in all aicad calls | 13m 06s |
| in tool calls; the model the rest | 13m 34s; 30m 12s |
| waiting on background jobs | 0.0s; 1 aicad call ran in the background, untimed |
| **Tokens** | 154 input, 399,889 cache writes, 18,566,900 cache reads, 78,612 output (77 messages) |
| **Cost, API-equivalent** | $8.25: input $0.00, cache writes $1.50, cache reads $5.57, output $1.18 |

Re-search chains:

- calls 7–12 (5 of 6 calls looked things up; 10 lookups, 1 missed; found): `cable` → `terminal` → `chain` → `docs/guide/cables.md` → `cable` → `examples/router` → `docs/guide/router.md` → `cable` → `examples/router` → `examples/router`
- calls 13–16 (4 of 4 calls looked things up; 10 lookups, 5 missed; found): `limit.switch\\|endstop\\|end.stop\\|microswitch` → `switch` → `limit` → `endstop` → `spindle` → `(none)` → `api \| grep cable\\|terminal\\|chain\\|Datum.frame\\|Board` → `(index)` → `(index)` → `cables`
- calls 28–29 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `examples/router/out/router-iso.png` → `examples/router/out/router-from+x-y+z.png`
- calls 41–43 (3 of 3 calls looked things up; 9 lookups, 2 missed; found): `M2.5` → `M2` → `limit` → `sensor` → `connector` → `board` → `api \| grep terminal\\|cablespec\\|chainspec\\|Cable\b\\|cables_ok\\|DragChain\\|drag_chain\\|JST\\|FERRULE\\|CF\\|LEAD_\\|IGUS\\|catalog_cable\\|Board\\|junction\\|clip` → `api \| grep termin\\|hardware\\|Plug\\|Switch\\|Sens` → `api \| grep cables\b\\|Cable(`

## cable after b

`agent-a8b1a50db5e5e1c8d.jsonl`: claude-sonnet-5-5, 371 records.

| Measure | Value |
|---|---|
| **Tool calls** | 97 |
| aicad build | 18 · 1h 00m |
| aicad test | 2 · 7m 34s |
| aicad export | 6 · 18.9s |
| aicad render | 3 · 12.9s |
| aicad measure | 3 · 10.7s |
| aicad inspect | 7 · 32.5s |
| aicad catalog | 2 · 2.2s |
| aicad help | 14 · 10.8s |
| read guide | 1 · 0.5s |
| read example | 1 · 1.1s |
| read project | 19 · 5.7s |
| read other | 3 · 1.0s |
| edit project | 5 · 2.4s |
| grep/glob | 9 · 5.3s |
| python+aicad | 2 · 1.4s |
| wait | 1 · 0.0s |
| other | 1 · 0.6s |
| **Lookups** | 30, 1 missed |
| lookup: help | 17, 0 missed |
| lookup: catalog | 5, 0 missed |
| lookup: grep | 5, 1 missed |
| lookup: read | 2, 0 missed |
| lookup: card | 1, 0 missed |
| **Re-search chains** | 2: 3.5 calls on average, the longest 5; 0 ended in a miss |
| **Failures** | 3 tool errors, 10 failed builds |
| aicad diagnostics | `bad-cable` (error) in 2, `unknown-path` (error) in 2, `(usage error)` (error) in 1, `not-measurable` (error) in 1, `unknown-param` (error) in 1, `chain-separator` (warning) in 9, `unused-port` (info) in 1 |
| **Wall time** | 2h 01m |
| in build/test/render/export | 1h 08m (57% of wall) |
| in all aicad calls | 1h 09m |
| in tool calls; the model the rest | 1h 09m; 51m 34s |
| waiting on background jobs | 0.0s; 1 aicad call ran in the background, untimed |
| **Tokens** | 168 input, 4,539,737 cache writes, 24,691,818 cache reads, 39,077 output (84 messages) |
| cache writes after a gap over 5 min | 3,600,786 tokens in 9 messages, $13.50: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $25.02: input $0.00, cache writes $17.02, cache reads $7.41, output $0.59 |

Re-search chains:

- calls 9–13 (5 of 5 calls looked things up; 7 lookups, 1 missed; found): `cable` → `terminal` → `cable` → `cable` → `docs/guide/cables.md` → `cable\\|Datum.frame\\|hardware=\\|junction\\|clip` → `cable`
- calls 33–34 (2 of 2 calls looked things up; 4 lookups, 0 missed; found): `layout \| grep axis\\|\.at(` → `features \| grep axis=\\|DragChain\\|Datum.frame\\|turn=` → `features` → `frames`

## Strandbeest

`agent-a5ac4d47e58415faa.jsonl`: claude-sonnet-5-5, 313 records.

| Measure | Value |
|---|---|
| **Tool calls** | 78 |
| aicad build | 17 · 4m 07s |
| aicad test | 2 · 1m 44s |
| aicad export | 2 · 7.0s |
| aicad render | 3 · 15.0s |
| aicad measure | 4 · 9.1s |
| aicad inspect | 1 · 2.0s |
| aicad catalog | 2 · 1.8s |
| aicad help | 5 · 6.6s |
| aicad skill | 3 · 4.1s |
| read guide | 2 · 1.1s |
| read project | 10 · 5m 05s |
| read other | 6 · 3.2s |
| edit project | 5 · 33.6s |
| edit other | 6 · 2.2s |
| grep/glob | 1 · 1.2s |
| web | 1 · 7.8s |
| python+aicad | 1 · 0.7s |
| wait | 4 · 16m 03s |
| other | 3 · 1.0s |
| **Lookups** | 37, 1 missed |
| lookup: help | 21, 0 missed |
| lookup: skill | 4, 0 missed |
| lookup: read | 3, 0 missed |
| lookup: grep | 4, 0 missed |
| lookup: catalog | 5, 1 missed |
| **Re-search chains** | 3: 2.0 calls on average, the longest 2; 0 ended in a miss |
| **Failures** | 2 tool errors, 11 failed builds |
| aicad diagnostics | `not-measurable` (error) in 3, `unknown-role` (error) in 2, `(usage error)` (error) in 1, `ambiguous-part` (error) in 1, `bad-feature-args` (error) in 1, `no-effect` (error) in 1, `user-code-error` (error) in 1, `potential-overhang` (warning) in 1, `hole-through-everything` (info) in 3 |
| **Wall time** | 55m 14s |
| in build/test/render/export | 6m 13s (11% of wall) |
| in all aicad calls | 6m 37s |
| in tool calls; the model the rest | 28m 33s; 26m 41s |
| waiting on background jobs | 16m 03s; 0 aicad calls ran in the background, untimed |
| **Tokens** | 144 input, 328,031 cache writes, 14,709,361 cache reads, 54,266 output (72 messages) |
| cache writes after a gap over 5 min | 1,211 tokens in 1 messages, $0.00: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $6.46: input $0.00, cache writes $1.23, cache reads $4.41, output $0.81 |

Re-search chains:

- calls 5–6 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `designing-an-object` → `building-mechanisms` → `building-mechanisms`
- calls 9–10 (2 of 2 calls looked things up; 19 lookups, 0 missed; found): `features` → `frames` → `lints` → `gears` → `belts` → `screws` → `cutting` → `cables` → `holes` → `layout` → `threads` → `addressing` → `materials` → `fdm` → `structure` → `project` → `linkage\|crank\|revolute\|hinge\|pivot\|four-bar\|swing` → `linkage\|crank\|four-bar\|revolute` → `linkage\|crank\|revolute\|hinge\|pivot\|four-bar\|Swing\|planar_motion\|Follower`
- calls 16–17 (2 of 2 calls looked things up; 5 lookups, 1 missed; found): `(none)` → `M3` → `M3` → `shaft` → `623`

## orrery

`agent-a15aa48b0a68ad99c.jsonl`: claude-sonnet-5-5, 389 records.

| Measure | Value |
|---|---|
| **Tool calls** | 102 |
| aicad build | 28 · 21m 16s |
| aicad export | 1 · 22.0s |
| aicad render | 2 · 12.8s |
| aicad measure | 4 · 21.6s |
| aicad catalog | 2 · 2.9s |
| aicad help | 8 · 10.2s |
| aicad skill | 2 · 1.6s |
| read guide | 2 · 1.3s |
| read skill | 2 · 0.7s |
| read example | 3 · 1.4s |
| read project | 9 · 0.1s |
| read other | 5 · 1.6s |
| edit project | 12 · 5.0s |
| edit other | 7 · 3.6s |
| grep/glob | 4 · 2.0s |
| python+aicad | 7 · 5.2s |
| wait | 1 · 20.5s |
| other | 3 · 1.8s |
| **Lookups** | 56, 8 missed |
| lookup: help | 28, 0 missed |
| lookup: read | 9, 0 missed |
| lookup: skill | 3, 0 missed |
| lookup: catalog | 6, 3 missed |
| lookup: grep | 7, 5 missed |
| lookup: python | 3, 0 missed |
| **Re-search chains** | 6: 2.3 calls on average, the longest 3; 0 ended in a miss |
| **Failures** | 3 tool errors, 14 failed builds |
| aicad diagnostics | `unknown-role` (error) in 4, `(usage error)` (error) in 1, `bad-card` (error) in 1, `unassigned-feature` (error) in 1, `unknown-param` (error) in 1, `potential-overhang` (warning) in 7, `hole-through-everything` (info) in 3, `unused-port` (info) in 3 |
| **Wall time** | 55m 08s |
| in build/test/render/export | 21m 51s (40% of wall) |
| in all aicad calls | 22m 27s |
| in tool calls; the model the rest | 23m 06s; 32m 01s |
| waiting on background jobs | 20.5s; 0 aicad calls ran in the background, untimed |
| **Tokens** | 178 input, 405,648 cache writes, 22,104,368 cache reads, 59,776 output (89 messages) |
| **Cost, API-equivalent** | $9.05: input $0.00, cache writes $1.52, cache reads $6.63, output $0.90 |

Re-search chains:

- calls 5–6 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `gears` → `docs/guide/gears.md`
- calls 10–11 (2 of 2 calls looked things up; 3 lookups, 1 missed; found): `(none)` → `608` → `api`
- calls 12–14 (2 of 3 calls looked things up; 4 lookups, 0 missed; found): `layout` → `fdm` → `fdm` → `addressing`
- calls 20–22 (2 of 3 calls looked things up; 20 lookups, 2 missed; found): `planar_motion\\|Swing(` → `planar_motion` → `features \| grep swing\\|follower\\|turn` → `features` → `frames` → `lints` → `gears` → `belts` → `screws` → `cutting` → `cables` → `holes` → `layout` → `threads` → `addressing` → `api` → `materials` → `fdm` → `structure` → `project`
- calls 24–25 (2 of 2 calls looked things up; 4 lookups, 1 missed; found): `yield check(\\|CheckResult(\\|check("` → `examples/gearbox/parts/gearbox.py` → `ratio\\|per_turn` → `src/aicad/skills/fitting-parts/example/parts/bearing_block.py`
- calls 30–31 (2 of 2 calls looked things up; 3 lookups, 1 missed; found): `GearSpec\\|SpurGear` → `examples/slide/parts/slide.py` → `Swing(`

## SCARA

`agent-a25519c799e471691.jsonl`: claude-sonnet-5-5, 473 records.

| Measure | Value |
|---|---|
| **Tool calls** | 119 |
| aicad build | 45 · 40m 40s |
| aicad test | 1 · 2m 57s |
| aicad export | 2 · 30.8s |
| aicad render | 3 · 8.4s |
| aicad measure | 3 · 11.2s |
| aicad inspect | 5 · 33.9s |
| aicad compare | 1 · 56.8s |
| aicad catalog | 5 · 5.5s |
| aicad help | 12 · 8.7s |
| aicad skill | 2 · 1.7s |
| aicad card | 1 · 0.6s |
| read guide | 1 · 0.3s |
| read skill | 1 · 0.5s |
| read example | 4 · 1.5s |
| read project | 8 · 1.2s |
| read other | 4 · 1.1s |
| edit project | 8 · 3.9s |
| edit other | 1 · 0.5s |
| grep/glob | 4 · 1.0s |
| python+aicad | 2 · 1.3s |
| wait | 2 · 15.4s |
| other | 4 · 3.0s |
| **Lookups** | 61, 4 missed |
| lookup: help | 23, 0 missed |
| lookup: skill | 3, 0 missed |
| lookup: grep | 7, 3 missed |
| lookup: read | 12, 0 missed |
| lookup: catalog | 13, 0 missed |
| lookup: card | 1, 0 missed |
| lookup: python | 2, 1 missed |
| **Re-search chains** | 5: 3.2 calls on average, the longest 5; 0 ended in a miss |
| **Failures** | 5 tool errors, 25 failed builds |
| aicad diagnostics | `(usage error)` (error) in 1, `ambiguous-part` (error) in 1, `bad-cable` (error) in 1, `bad-gear` (error) in 1, `bad-hole` (error) in 1, `duplicate-name` (error) in 1, `belt-tensioner` (warning) in 4, `needs-fea` (warning) in 4, `potential-overhang` (warning) in 4, `fixity-decides` (warning) in 3, `cable-turn` (warning) in 1, `exceeds-build-volume` (warning) in 1, `unused-port` (info) in 6 |
| **Wall time** | 1h 31m |
| in build/test/render/export | 44m 17s (48% of wall) |
| in all aicad calls | 46m 15s |
| in tool calls; the model the rest | 46m 44s; 44m 38s |
| waiting on background jobs | 15.4s; 0 aicad calls ran in the background, untimed |
| **Tokens** | 228 input, 543,964 cache writes, 35,343,199 cache reads, 49,183 output (114 messages) |
| **Cost, API-equivalent** | $13.38: input $0.00, cache writes $2.04, cache reads $10.60, output $0.74 |

Re-search chains:

- calls 10–12 (3 of 3 calls looked things up; 4 lookups, 1 missed; found): `Swing` → `structure` → `Swing` → `structure`
- calls 18–21 (2 of 4 calls looked things up; 12 lookups, 0 missed; found): `features` → `frames` → `lints` → `holes` → `threads` → `materials` → `fdm` → `project` → `examples/plotter/parts/plotter.py` → `examples/plotter/lib/axis.py` → `examples/plotter/project.toml` → `examples/plotter/parts/plotter.py`
- calls 22–23 (2 of 2 calls looked things up; 4 lookups, 1 missed; found): `planar_motion` → `covers(` → `docs/guide/assemblies.md` → `docs/guide/cli.md`
- calls 30–34 (3 of 5 calls looked things up; 7 lookups, 1 missed; found): `BallBearing\\|B608\\|shoulder=True` → `shaft` → `KP08` → `KFL08` → `servo` → `cable` → `class \\|servo\\|horn\\|sleeve\\|swing\\|Pen\b`
- calls 68–69 (2 of 2 calls looked things up; 2 lookups, 1 missed; found): `dir(P), motor_torque.__doc__` → `dir(NEMA17), dir(P)`

## CoreXY run 1

`agent-ae99fd3379cd65600.jsonl`: claude-sonnet-5-5, 553 records.

| Measure | Value |
|---|---|
| **Tool calls** | 141 |
| aicad build | 66 · 37m 31s |
| aicad export | 1 · 2.4s |
| aicad render | 1 · 5.2s |
| aicad measure | 3 · 12.5s |
| aicad inspect | 1 · 7.7s |
| aicad catalog | 6 · 12.4s |
| aicad help | 6 · 8.1s |
| aicad card | 1 · 0.6s |
| read guide | 3 · 2.6s |
| read skill | 1 · 0.3s |
| read example | 6 · 3.2s |
| read project | 4 · 0.9s |
| read other | 13 · 6.0s |
| edit project | 11 · 6.9s |
| grep/glob | 9 · 4.3s |
| python+aicad | 1 · 0.4s |
| wait | 7 · 7.6s |
| other | 1 · 0.0s |
| **Lookups** | 84, 11 missed |
| lookup: help | 27, 0 missed |
| lookup: read | 21, 0 missed |
| lookup: catalog | 25, 7 missed |
| lookup: grep | 10, 4 missed |
| lookup: card | 1, 0 missed |
| **Re-search chains** | 5: 3.0 calls on average, the longest 6; 0 ended in a miss |
| **Failures** | 5 tool errors, 33 failed builds |
| aicad diagnostics | `bad-belt` (error) in 3, `duplicate-name` (error) in 3, `unknown-path` (error) in 2, `(usage error)` (error) in 1, `no-effect` (error) in 1, `port-mismatch` (error) in 1, `unassigned-feature` (error) in 1, `unknown-param` (error) in 1, `belt-tensioner` (warning) in 9, `potential-overhang` (warning) in 5, `belt-align` (warning) in 2, `fixity-decides` (warning) in 2, `printed-thread-small` (warning) in 2, `belt-idler` (warning) in 1, `unused-allow` (info) in 2, `load-path` (info) in 1, `unused-port` (info) in 1 |
| **Wall time** | 1h 33m |
| in build/test/render/export | 37m 38s (40% of wall) |
| in all aicad calls | 38m 20s |
| in tool calls; the model the rest | 38m 47s; 54m 26s |
| waiting on background jobs | 7.6s; 4 aicad calls ran in the background, untimed |
| **Tokens** | 264 input, 2,131,025 cache writes, 53,826,987 cache reads, 56,346 output (132 messages) |
| cache writes after a gap over 5 min | 1,316,017 tokens in 4 messages, $4.94: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $24.99: input $0.00, cache writes $7.99, cache reads $16.15, output $0.85 |

Re-search chains:

- calls 4–5 (2 of 2 calls looked things up; 3 lookups, 0 missed; found): `docs/guide/*.md` → `docs/guide/belts-and-drives.md` → `belts`
- calls 6–7 (2 of 2 calls looked things up; 7 lookups, 0 missed; found): `docs/guide/assemblies.md` → `docs/guide/bought-parts.md` → `docs/guide/cables.md` → `docs/guide/frame-strength.md` → `docs/guide/layout.md` → `screws` → `cables`
- calls 8–9 (2 of 2 calls looked things up; 19 lookups, 0 missed; found): `structure` → `fdm` → `features` → `frames` → `lints` → `gears` → `belts` → `screws` → `cutting` → `cables` → `holes` → `layout` → `threads` → `addressing` → `api` → `materials` → `fdm` → `structure` → `project`
- calls 15–20 (6 of 6 calls looked things up; 26 lookups, 4 missed; found): `(none)` → `gt2` → `hfs5_2020` → `extrusion` → `nema17` → `tnut` → `Extrusion` → `examples/plotter/parts/plotter.py` → `examples/router/parts/router.py` → `examples/router/lib/*` → `examples/plotter/lib/*` → `Extrusion` → `examples/plotter/parts/plotter.py` → `examples/router/parts/router.py` → `examples/router/lib/*` → `examples/plotter/lib/*` → `Extrusion\\|extrusion` → `hblfsn5` → `tr8x2` → `lm8uu` → `rod8` → `mgn12h` → `t8` → `coupler_5x8` → `igus_08_10_r28` → `cf9`
- calls 23–25 (3 of 3 calls looked things up; 5 lookups, 1 missed; found): `Bracket\\|Extrusion\\|TNut` → `docs/guide/router.md` → `Bracket\\|Extrusion\\|TNut\\|HFS` → `(index)` → `Bracket\\|Extrusion\\|TNut`

## CoreXY run 2

`agent-aa027da02866c1f80.jsonl`: claude-sonnet-5-5, 589 records.

| Measure | Value |
|---|---|
| **Tool calls** | 130 |
| aicad build | 30 · 34m 34s |
| aicad export | 4 · 1m 17s |
| aicad render | 2 · 20.1s |
| aicad measure | 5 · 1m 08s |
| aicad inspect | 1 · 3.7s |
| aicad help | 9 · 7.0s |
| read guide | 2 · 0.9s |
| read skill | 1 · 0.6s |
| read project | 9 · 3.7s |
| read other | 7 · 3.2s |
| edit project | 4 · 2.2s |
| edit other | 6 · 9.0s |
| grep/glob | 21 · 13.7s |
| python+aicad | 2 · 1.1s |
| wait | 23 · 2h 11m |
| other | 4 · 2.1s |
| **Lookups** | 19, 0 missed |
| lookup: help | 13, 0 missed |
| lookup: read | 5, 0 missed |
| lookup: grep | 1, 0 missed |
| **Re-search chains** | 3: 3.0 calls on average, the longest 4; 0 ended in a miss |
| **Failures** | 3 tool errors, 9 failed builds |
| aicad diagnostics | `bad-expression` (error) in 1, `belt-align` (warning) in 1, `belt-tensioner` (warning) in 1, `capacity-unknown` (warning) in 1, `fixity-decides` (warning) in 1, `potential-overhang` (warning) in 1, `unused-allow` (info) in 2, `unused-port` (info) in 2 |
| **Wall time** | 3h 18m |
| in build/test/render/export | 36m 11s (18% of wall) |
| in all aicad calls | 37m 30s |
| in tool calls; the model the rest | 2h 49m; 28m 08s |
| waiting on background jobs | 2h 11m; 1 aicad call ran in the background, untimed |
| **Tokens** | 248 input, 5,291,110 cache writes, 27,072,376 cache reads, 1,729 output (124 messages) |
| cache writes after a gap over 5 min | 4,903,638 tokens in 16 messages, $18.39: the prompt cache had expired during a long call, so the whole context was written again |
| **Cost, API-equivalent** | $27.99: input $0.00, cache writes $19.84, cache reads $8.12, output $0.03 |

Re-search chains:

- calls 14–15 (2 of 2 calls looked things up; 2 lookups, 0 missed; found): `src/aicad/skills/designing-an-object/resources/*build*` → `build`
- calls 20–22 (2 of 3 calls looked things up; 3 lookups, 0 missed; found): `api \| grep ball_key\|reach\(` → `api` → `layout \| grep measure\|gap\(\|distance\(`
- calls 41–44 (2 of 4 calls looked things up; 4 lookups, 0 missed; found): `belts \| grep tension` → `materials \| grep steel\|yield` → `belts` → `belts`

## Across runs

### Missed lookups

| Run | Call | Kind | Searched | Why |
|---|---|---|---|---|
| router baseline | 8 | catalog | `mgn15` | no catalog match |
| router baseline | 8 | catalog | `sfu1204` | no catalog match |
| router baseline | 8 | catalog | `ballscrew` | no catalog match |
| router baseline | 8 | catalog | `ball screw` | no catalog match |
| router baseline | 8 | catalog | `extrusion` | no catalog match |
| router baseline | 8 | catalog | `2040` | no catalog match |
| router baseline | 8 | catalog | `spindle` | no catalog match |
| router baseline | 8 | catalog | `BK12` | no catalog match |
| router baseline | 8 | catalog | `BF12` | no catalog match |
| router baseline | 8 | catalog | `drag` | no catalog match |
| router baseline | 8 | catalog | `router` | no catalog match |
| router baseline | 14 | grep | `Rail(\\|Carriage(\\|\.rail\b` | shell glob error |
| cable baseline | 10 | catalog | `wire` | no catalog match |
| cable baseline | 10 | catalog | `limit switch` | no catalog match |
| cable baseline | 10 | catalog | `switch` | no catalog match |
| cable baseline | 10 | catalog | `ferrule` | no catalog match |
| cable baseline | 11 | grep | `cable\|wire\|harness\|conductor` | no grep hits |
| cable baseline | 11 | grep | `cable\|wire\|harness\|conductor\|bend radius\|bend_radius` | no grep hits |
| cable baseline | 18 | card | `nema` | unknown card |
| cable baseline | 34 | catalog | `drag_chain` | no catalog match |
| cable after a | 8 | grep | `cable` | shell error |
| cable after a | 13 | grep | `limit.switch\\|endstop\\|end.stop\\|microswitch` | shell glob error |
| cable after a | 13 | catalog | `switch` | no catalog match |
| cable after a | 13 | catalog | `limit` | no catalog match |
| cable after a | 13 | catalog | `endstop` | no catalog match |
| cable after a | 14 | catalog | `(none)` | usage error |
| cable after a | 41 | catalog | `limit` | no catalog match |
| cable after a | 41 | catalog | `sensor` | no catalog match |
| cable after a | 47 | help | `layout \| grep param` | no grep hits |
| cable after b | 10 | grep | `cable` | shell glob error |
| Strandbeest | 16 | catalog | `(none)` | usage error |
| orrery | 10 | catalog | `(none)` | usage error |
| orrery | 16 | catalog | `tube` | no catalog match |
| orrery | 16 | catalog | `6806` | no catalog match |
| orrery | 20 | grep | `planar_motion\\|Swing(` | shell glob error |
| orrery | 20 | grep | `planar_motion` | shell error |
| orrery | 24 | grep | `ratio\\|per_turn` | shell glob error |
| orrery | 30 | grep | `GearSpec\\|SpurGear` | shell glob error |
| orrery | 47 | grep | `Source(` | no grep hits |
| SCARA | 10 | grep | `Swing` | shell glob error |
| SCARA | 22 | grep | `planar_motion` | no grep hits |
| SCARA | 30 | grep | `BallBearing\\|B608\\|shoulder=True` | shell glob error |
| SCARA | 68 | python | `dir(P), motor_torque.__doc__` | python error |
| CoreXY run 1 | 15 | catalog | `(none)` | usage error |
| CoreXY run 1 | 17 | grep | `Extrusion` | shell glob error |
| CoreXY run 1 | 18 | grep | `Extrusion` | no grep hits |
| CoreXY run 1 | 19 | grep | `Extrusion\\|extrusion` | shell glob error |
| CoreXY run 1 | 23 | grep | `Bracket\\|Extrusion\\|TNut` | no grep hits |
| CoreXY run 1 | 118 | catalog | `hotend` | no catalog match |
| CoreXY run 1 | 118 | catalog | `hot end` | no catalog match |
| CoreXY run 1 | 118 | catalog | `fan` | no catalog match |
| CoreXY run 1 | 118 | catalog | `heated bed` | no catalog match |
| CoreXY run 1 | 118 | catalog | `thermistor` | no catalog match |
| CoreXY run 1 | 118 | catalog | `bed heater` | no catalog match |

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| cable | 33 | 4 | 8 |
| api | 17 | 0 | 9 |
| layout | 12 | 1 | 9 |
| axis | 12 | 0 | 5 |
| belts | 11 | 0 | 6 |
| features | 11 | 0 | 8 |
| frames | 11 | 0 | 8 |
| router | 10 | 1 | 3 |
| addressing | 10 | 0 | 8 |
| project | 10 | 0 | 8 |
| building | 9 | 0 | 6 |
| fdm | 9 | 0 | 6 |
| materials | 9 | 0 | 9 |
| mechanisms | 9 | 0 | 6 |
| plotter | 9 | 0 | 5 |
| structure | 9 | 0 | 7 |
| extrusion | 8 | 5 | 2 |
| swing | 8 | 2 | 3 |
| cutting | 8 | 0 | 7 |
| holes | 8 | 0 | 7 |
| wire | 7 | 3 | 1 |
| gears | 7 | 0 | 5 |
| parts | 7 | 0 | 4 |
| terminal | 7 | 0 | 4 |
| screws | 6 | 1 | 5 |
