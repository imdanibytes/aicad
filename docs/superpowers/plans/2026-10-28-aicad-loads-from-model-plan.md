# Plan: loads and structural checks read from the model

Spec: `docs/superpowers/specs/2026-10-28-aicad-loads-from-model-design.md`.

Six tasks, one per spec section, each by a subagent in its own worktree off `master` 80985b0, each reviewed by a
second agent, then merged onto the milestone branch `claude/project-thread-j90eyu`. Waves (the 4-CPU box):

| Task | Area | Files (mostly) | OCCT ids | Wave |
| --- | --- | --- | --- | --- |
| A | shafts from the model, DIN 743, deflection, torsion, `Train(frame=)` | `kits/mech/rating.py`, `train.py`, `examples/reducer` | 450-451 | 1 |
| B | `stands` round two | `kits/mech/stands.py`, `examples/chair` | 452-453 | 1 |
| C | timber: nails, racking, point loads, birdsmouth | `kits/framing.py`, `framing_rules.py`, `kernel/framing.py`, `kernel/span_checks.py`, `examples/shed` | 454-455 | 1 |
| D | plate tab holes, holes cut by a Tool | `kernel/hole_edge.py`, `stands.py` pin bearing on tabs, `examples/chair` | 456 | 2 |
| E | fatigue: springs (Goodman), pressure-cycled walls | `kits/mech/spring.py`, `kits/fluid/passages.py`, `kernel/fluid_checks.py`, `examples/valve` | 457 | 2 |
| F | vise clamping force, bike frame stiffness | `thread/`, `examples/vise`, `examples/bike`, `aicad.structure` | 458-459 | 2 |

Each task: code, docs (the kit's help/guide and its module docstring), the example using the check, unit tests
against hand calculations, Hypothesis fuzz tests (`ci`/`fuzz` profiles), the example's findings doc updated
(`docs/superpowers/practice/*-findings.md`, the finding marked done or what is left), affected tests green.

Then: a final review over the merged diff, the router render (`/mnt/project-files/renders/loads/`), the spec's
Outcome, §10 of the main spec, CLAUDE.md's done list, rebase on master, affected tests, push to master.
