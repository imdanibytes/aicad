# Probe runs

Measured by `evals/probe_runs.py` from 4 Claude Code transcripts. Each tool call has one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for its docs. Costs are **API-equivalent**: the tokens priced at $3.00/M input, $15.00/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices), not what a subscription paid.

## Side by side

| | router baseline | cable baseline | cable after a | cable after b |
|---|---|---|---|---|
| Tool calls | 81 | 88 | 89 | 97 |
| aicad calls | 64 | 38 | 45 | 55 |
| Lookups, missed | 53, 12 | 51, 8 | 53, 9 | 30, 1 |
| Re-search chains, ended in a miss | 3, 0 | 2, 0 | 4, 0 | 2, 0 |
| Tool errors | 2 | 5 | 3 | 3 |
| Failed builds | 30 | 4 | 5 | 10 |
| Wall time | 54m 31s | 1h 03m | 43m 46s | 2h 01m |
| In build/test/render/export | 17m 11s (32%) | 17m 02s (27%) | 11m 42s (27%) | 1h 08m (57%) |
| Output tokens | 16,110 | 34,743 | 78,612 | 39,077 |
| Cache reads | 19,849,189 | 18,274,679 | 18,566,900 | 24,691,818 |
| Cost, API-equivalent | $7.86 | $10.11 | $8.25 | $25.02 |
| of it cache rewrites after a long call | $0.00 | $2.60 | $0.00 | $13.50 |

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

### Most-repeated search words

Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the 25 most used.

| Word | Lookups | Missed | Runs |
|---|---|---|---|
| cable | 25 | 4 | 3 |
| api | 9 | 0 | 4 |
| wire | 7 | 3 | 1 |
| router | 7 | 1 | 2 |
| features | 6 | 0 | 4 |
| limit | 5 | 4 | 2 |
| switch | 5 | 4 | 2 |
| harness | 5 | 2 | 1 |
| layout | 5 | 1 | 4 |
| board | 5 | 0 | 3 |
| frame | 5 | 0 | 3 |
| terminal | 5 | 0 | 2 |
| addressing | 4 | 0 | 4 |
| building | 4 | 0 | 2 |
| chain | 4 | 0 | 2 |
| cutting | 4 | 0 | 3 |
| datum | 4 | 0 | 2 |
| materials | 4 | 0 | 4 |
| mechanisms | 4 | 0 | 2 |
| project | 4 | 0 | 4 |
| endstop | 3 | 2 | 1 |
| nema | 3 | 1 | 3 |
| spindle | 3 | 1 | 3 |
| axis | 3 | 0 | 2 |
| clip | 3 | 0 | 2 |
