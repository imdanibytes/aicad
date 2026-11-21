# Open core O6 plan: help, roadmap, after-probe

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.8, §5 row O6. Branch
`claude/project-thread-4hwpxp`. Master at start: df7e682b.

## T1. Help and generated lists

`aicad help` lists the core's topics first, then each kit's topics grouped under the kit. The hand-edited lists are
generated from the registries: diagnostic codes, MCP resources, the kit-contract test's kit list, the examples list
(wherever a test or help page lists the examples by hand). The help golden is re-recorded for the regrouping only.

## T2. The roadmap

`docs/superpowers/roadmap-backcast-cnc-router.md` is retired as the north star (kept as a dated record). A new
`docs/superpowers/roadmap.md`: aicad as general-purpose engineering; a fixed set of reference objects across classes
(the router; a printed part; a sheet-metal enclosure; a wooden table; a welded frame; a moulded part; a composite
vessel; a compliant mechanism), each re-probed after a milestone; the next milestones from the gap analysis (solid FEA
kit, STEP import, new-object onboarding, stack-ups and requirements, later fluids/dynamics/PCB, milestone B designed
boards and where electrics live), with the first real kit after O6 (folded packaging) and the first engineering kit
(solid FEA). CLAUDE.md's "Roadmap" and milestone list point at it and get the open-core line.

## T3. After-probe

A fresh agent with no knowledge of this work, given only the repo and `aicad help`, adds a resin-printing (SLA/MSLA)
kit: a process with its lints (e.g. unsupported islands, suction cups, drain holes, min feature), a settings section
(layer height, exposure, printer volume), a material (a standard resin) and builds one part with it, with no core edit.
Recorded per CLAUDE.md's probe rules (tool calls, stuck points, wall time, tokens and an API-equivalent cost via
`evals/probe_runs.py`), compared with the O1-era cost of adding a process (the gap analysis's 70-115 tool calls for a
new object). Report in `docs/superpowers/practice/2026-11-22-open-core-after-probe.md`; any core edit the probe needed
is a finding, fixed in a follow-up. The kit itself is not merged unless it is clean (it may go to `tests/kits_toy/` or
be dropped).

## Close-out

Spec `## Outcome` with carry-overs; CLAUDE.md milestone line; renders of `examples/router` per CLAUDE.md in
`/mnt/project-files/renders/open-core/`; merge to master.
