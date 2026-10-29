# Plan: matched holes and the router as steps

Spec: `docs/superpowers/specs/2026-10-29-aicad-matched-holes-design.md`. Branch `claude/project-thread-enmiid` off
master f4d453b. OCCT 510-519. Each task by a subagent, reviewed by a second; affected tests green before the next.

| Task | What | Files (mostly) | Depends on |
| --- | --- | --- | --- |
| A | `drill()` recording: the verb, the matched `Holes` feature, refusals, export in `aicad/__init__` | `core/part.py`, `core/features.py` | - |
| B | evaluation: the drill step in `_placement_order`, the mate's axes, the face, the cut (`nd_cut`), drilled frames, the assembly cache key | `kernel/evaluate.py`, `kernel/holes.py`, `kernel/hole_checks.py` | A |
| C | readers: connection graph, hole checks, hole edge, CNC lints, drawings' callouts, fab hole tables, `inspect`, the part built alone | `kernel/connections.py`, `kernel/drawing_*.py`, `fab/`, `actions.py` | B |
| D | tests and fuzz tests (spec §7), `tools/geometry_diff.py` from phase 1's scratch dump/cmp | `tests/core/test_drill.py`, `tools/` | B |
| E | the router: Base's ten groups as drills, `Router.build()` as steps, geometry identical in both poses, the findings note for any mate whose holes disagree | `examples/router/` | C, D |
| F | docs: the assembly guide, README's step-by-step section, the designing skill (one line, within 130), `aicad help` | `docs/guide/`, `README.md`, `src/aicad/skills/` | E |

Then: a final review over the diff, the after-probe (an agent writes a small bay from a sentence with `attach` and
`drill`; cost reported), router renders in `/mnt/project-files/renders/matched-holes/` with what is still missing,
the spec's Outcome, rebase on master, affected tests, merge `--no-ff` to master and push.

Budget: the router's cold build may grow by at most 3s (spec §6).
