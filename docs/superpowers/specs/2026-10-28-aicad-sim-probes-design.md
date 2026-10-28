# Simulation mode: probes over a sweep (2026-10-28)

Daniel (2026-10-28, from the hose valve thread): "aicad probes that give measurements over a sweep so you can plot a
pressure graph at specific points or material strain or other things that can be measured", "maybe part of the
simulation mode", "a simulation mode where we can add probes and plot graphs and curves as pressure, temperature,
strain, twist, etc change".

## What it is

- **Probes.** A part's `probes()` yields `sim.probe(name, value, unit=None)`: a named reading of the model as built,
  a Quantity (read in its own unit, or in one of its override units with `unit="bar"`) or a number with a unit. A
  probe is never a pass or a fail and runs only when `aicad sim` asks, after the build, as `checks()` do (under a
  check run, so `mass()` works, and the build's profile). `aicad.sim.read_probes(built, profile)` reads every part's,
  parent first; a `probes()` that raises is an error row (`probe-failed`, `bad-probe`), the probes before it kept.
- **Load params.** `Force`, `Pressure` (a stress) and `Torque` join `Length` and `Angle` as param markers
  (`aicad.core.units.QUANTITY_PARAMS`), so a load is swept the way a pose or a size is. Overrides take N, kN, MPa,
  kPa, bar, psi, Nm (`aicad.profile.parse_quantity`); `bar`, `psi` and `MPa` are exported.
- **The sweep.** `aicad sim TARGET --sweep KEY=START..STOP [--steps N]` (or `KEY=V1,V2,...`, catalog items too)
  builds the model at each value through the build cache (a part the value does not reach is a hit), reads every
  probe (`--probe PREFIX,...` keeps some) and each `--measure EXPR` (any `aicad measure` expression that reads one
  number), and with `--checks` runs the checks at each step. Writes `<out>/sim/<file>-<key>.csv`, `.json` (schema
  1), `.svg` and `.png`. Exit 1 when a step's build, a probe or a measure failed; a failing check is a reading.
- **The chart.** One panel per unit, the series sharing a unit drawn together (never two y axes); eight series a
  panel in a fixed, colour-blind-checked order, a ninth to a further panel; a step whose checks failed is shaded on
  every panel and named in the legend. Pure Pillow and text SVG (`aicad.sim.chart`).
- **Kit probes.** `flex.probes(self, leaves=None)`: the drive's force, the jaws' gap and each leaf's peak stress
  (its roots' Kt, the number `flex stress` reads) and strain (that stress over the modulus). The peak's arithmetic
  moved to `flex_rules.peak_stress`, shared with the checks.

Quasi-static by design: each step is a solved state; no time-stepping, inertia, flow or heat (CLAUDE.md: no physics
sim unless asked; Daniel asked for curves of readings, which this is).

## Demos

- `examples/valve`: `inlet: Pressure = 3*bar`; probes for the outlet pressure, the dead band either side, the lift
  15 L/min needs and its droop. `aicad sim parts/valve.py --sweep inlet=1bar..8bar --steps 15`: the outlet follows
  the inlet to about 1.6 bar, then holds 1.63 to 1.99 bar over 2 to 8 bar. Only the root's param changes, so after
  the first build each step takes about 2s.
- `examples/gripper`: the fingers' `flex.probes` (right-hand leaves) and the assembly's servo torque against half
  the MG90S's stall. `aicad sim parts/gripper.py --sweep travel=-2.4mm..2.4mm --steps 13`: leaf stress up to
  7.3 MPa (0.49% strain) closed, servo torque up to 0.030 N·m against 0.089, jaws 36 to 19.3 mm. Each step rebuilds
  the fingers (about 5s).

## Outcome

Landed on master (see the commit that carries this file). Tests: `tests/sim/` (probes, load params and overrides,
ranges, a run over a small project with checks, measures and failing probes, the CLI's files, the chart; fuzz:
ranges, unit reads, ticks, the CSV), `tests/test_valve.py` and `tests/test_gripper.py` (the probes read the checks'
own numbers; a sweep of the inlet). No OCCT issues (block 340-349 unused).

Carry-overs:
- An MCP `sim` tool (the reference page `aicad://reference/sim` is served; the tool needs a worker action).
- Saved studies (a named sweep kept with the model) and a second swept param (a family of curves).
- Temperature: no temperature dimension or thermal model yet (expansion, softening); twist as a probe needs a kit
  that solves it (a shaft's torsion in `mech.Shaft`).
- More kit probes: `fluid` (a gland's squeeze and friction over pressure), `mech.stands` (foot reactions over a
  fold), `holds` (a frame's peak stress over a load), springs (force over length).
- Probes read a check's measured value only through the part's own code; a `--check NAME` series is not offered.
