# G1: Gears I, involute gears an agent can use without getting stuck

**Status:** done (2026-10-07, branch `g1`; see "Outcome" at the end). Approved 2026-10-07. The user chose this milestone ("lets do G1"). They chose its success criterion: the model proves the gears mesh and turn, with no physical print loop. They chose the abstraction: a real gear abstraction an agent uses directly, built on a general smooth-curve segment in the core. They left the rest to Claude ("dont need to wait on me"). Every technical decision below rests on `docs/superpowers/research/2026-10-07-gears-in-cad.md` (the survey) and on `docs/superpowers/practice/g1-probe/` (an agent's attempt with today's aicad).

**Roadmap:** slice G1, Gears I (`docs/superpowers/roadmap-backcast-cnc-router.md`), toward the user's north star: an agent designs a printed planetary gearbox without getting stuck.

## Why

The probe agent built a 4.5:1 planetary gearbox with today's aicad. It got stuck where every surveyed CAD tool leaves the user alone:
- **The gear itself.** It wrote its own involute maths and fed about 1,000 polygon points to `Sketch.polygon`, leaving faceted teeth in the STEP.
- **The ring.** It found the internal teeth by inversion, verified only by measuring.
- **Placement and phasing.** It placed and phased the planets by hand.
- **Proving it turns.** It wrote its own kinematics to show the train turns.
- **Printing tolerances.** It invented its own FDM rules.

Its hand-written checks also drifted from its geometry: three different contact ratios for one mesh.

The survey's conclusion: gear design is a small integer constraint problem with closed-form geometry, plus one printer tolerance. The tools that work solve the tooth counts first and emit geometry second (freecad.gears' planetary validator, BOSL2's solvers, Emmett's self-repairing gear bearing). aicad can also prove the result: `distance()` and `no_interference()` matched the analytic prediction to about 1% in the probe.

## Principles

- **One source of truth.** Geometry, placement and every check come from one `GearSpec`, so they cannot drift apart.
- **The agent starts at the top.** A gearbox starts at the planetary solver, which picks valid tooth counts and explains its choice. The agent still designs the carrier, hubs and bores itself, as ordinary aicad parts.
- **Nothing is computed by hand.** Centre distance, phase and poses at any crank angle all come from aicad.
- **Every failure names its fix,** for example "sun 12 at module 1.0 undercuts: shift=0.30 (applied automatically) or 17+ teeth".
- **The core gains only general capability:** a spline segment. Gears live in a kit, `aicad.kits.mech`, as the wood kit does, built from ordinary visible features.

## 1. Core: `spline_through` on `Sketch.path`

```python
Sketch.path(start).line_to(p).spline_through([p1, p2, ..., pn], start_tangent=None, end_tangent=None, key="flank")
```

- **The segment.** It is a B-spline interpolated through the points, starting at the current point and ending at the last point, which becomes the current point. Tangents are optional unit (u, v) directions; with none, the spline is natural.
- **Mixing with other segments.** It mixes with `line_to`, `arc_to`, `tangent_arc_to`, `fillet`, `close()` and `mirror()` like any segment:
  - a `fillet` next to a spline is refused with `invalid-sketch`;
  - `mirror` mirrors the points.
- **Faces.** An extrude, revolve or loft of the sketch gives one smooth face per spline, named by `key` like other segments. Measuring, rendering, export, booleans and `min_wall` work on it.
- **Refusals,** each `invalid-sketch` naming the point:
  - fewer than 2 points;
  - repeated consecutive points;
  - a self-intersecting outline;
  - a non-finite value.
- **The kernel.** The kernel builds it with OCCT's `GeomAPI_Interpolate`, through build123d where it fits. Any OCCT misbehaviour gets an entry in `docs/superpowers/occt-issues.md`.
- **Benchmark.** The plan measures a spline-flank gear against the probe's polygon gear for build and boolean time, and the result goes in this spec.

## 2. Kit: `aicad.kits.mech`

The kit is pure Python, importing neither OCP nor `aicad.kernel`, as `aicad.kits.wood` does. It has four layers.

### 2.1 `GearSpec`: a value, no geometry

```python
s = mech.GearSpec(teeth=12, module=1.5*mm)        # pressure_angle=20*deg, shift="auto", backlash=None (the project's)
r = mech.GearSpec(teeth=42, module=1.5*mm, internal=True)
s.pitch_d, s.base_d, s.tip_d, s.root_d, s.top_land, s.tooth_thickness, s.shift, s.undercut  # Quantities and floats
```

**Parameters:**
- `teeth`, an int of at least 6;
- `module`, a length;
- `pressure_angle`, default 20°;
- `shift`, a float or `"auto"`;
- `backlash`, the per-gear tooth thinning at the pitch circle, as a length (`None` means the project's `[fits] gear_backlash`);
- `internal`;
- `addendum` and `dedendum` coefficients, defaults 1.0 and 1.25;
- `root_fillet`, default 0.38m.

**Formulas.** Dimensions follow KHK's formulas (survey §"A few closed-form rules"). An internal gear's tip is d − 2(1 − x)m. `shift="auto"` applies x = max(0, 1 − z·sin²α/2) to an external gear and 0 to an internal one; `Planetary` sets the ring's shift itself.

**Refusals** (`bad-gear`, at the line, naming the fix):
- a non-integer or too-small tooth count;
- a non-positive module;
- a pressure angle outside 14.5° to 30°;
- undercut with an explicit shift that is too small;
- a top land of zero or less.

### 2.2 Profiles: `mech.gear_sketch(spec)` and `mech.ring_sketch(spec)`

- **What they return.** Each returns a closed `Sketch`: the external gear's outline, or the ring's toothed hole (the internal tooth form). A `Sketch` is one simple region, so the ring is a disc with that hole cut from its face (`RingGear` does it), and `rim_d` belongs to `RingGear` and `Planetary.rim_d` *(plan Decision 1)*. It is centred on the sketch origin, with a tooth on +u for an external gear and a tooth space on +u for an internal one. That convention is freecad.gears'.
- **How each flank is drawn.** Each flank is one `spline_through` through 12 exact involute points, with true arcs at the tip and root and the root fillet. Backlash thins each tooth by `spec.backlash` at the pitch circle. The sign is set once and tested, so an internal gear's space widens.
- **Self-test.** A build-time self-test checks that sampled flank normals are tangent to the base circle, within 1e-6mm.
- **Use.** The profiles plug into ordinary features: `Extrude(mech.gear_sketch(SUN), 8*mm)`, with `.on(face)`, cuts, hubs and bores as for any sketch.

### 2.3 `Mesh`: a pair, owning placement and its checks

```python
m = mech.Mesh(a=SUN, b=PLANET)          # external; a ring as b gives an internal pair
m.centre_distance, m.working_pressure_angle, m.ratio, m.contact_ratio, m.flank_gap
m.pose_b(angle_a=0*deg, at=0*deg)       # Pose of b's centre and turn, given a's turn and the direction from a to b
```

- **Centre distance.** It is shift-aware, using the working pressure angle from the inv function. An internal pair uses the tooth-count difference.
- **Phase.** b's turn is φ_B = θ + π − π/z_B + (z_A/z_B)(θ − φ_A), with the internal form, so the teeth interlock. The plan verifies the formula geometrically.
- **`flank_gap`.** The expected minimum distance between the flanks, (j/2)·cos α, where j is the sum of both gears' backlash. Thinning a tooth by b at the reference circle moves each flank (b/2)·cos α along its normal, whatever the centre distance *(plan Decision 2: cos α, not cos α_w)*.
- **Analytic checks.** These come from `m.checks()`, each failing with its fix:
  - same module and same pressure angle, as an equality;
  - a ring with more teeth than its mate, and a ring shift at least the mate's;
  - for an internal pair, z_ring > 34 and a tooth difference > 9 at 20° unshifted; otherwise only the sweep judges it;
  - contact ratio: below 1.2 is an error, below 1.3 a warning.

### 2.4 `Planetary`: solve, validate, pose

```python
opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60*mm, ring_wall=2.4*mm)   # ranked list, each explaining itself
gb = opts[0]
gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.5*mm, planets=3)               # validated; repaired where small
gb.sun, gb.planet, gb.ring          # GearSpecs (shifts set: ring = sun + 2·planet)
gb.ratio, gb.mesh_period            # 1 + z_r/z_s (ring fixed, sun in, carrier out); 360°/z_r of carrier
gb.sun_pose(crank), gb.planet_poses(crank), gb.ring_pose(), gb.carrier_pose(crank)   # Poses, from Willis's equation
gb.sun_planet, gb.planet_ring       # Meshes
```

**`options()`** enumerates suns from 9 teeth upward (to 40 without `fits_in`), every ring within the ratio tolerance (default ±5%), and modules from 1.0 to 2.0 in 0.25mm steps. It filters on these conditions:
- coaxial;
- assembly: (z_s + z_r) mod N = 0;
- neighbour, using the shifted planet tip;
- undercut and top land, including the one-extrusion-width printing minimum;
- the ring rules;
- the envelope;
- contact ratio.

It ranks the survivors by ratio error, then module (larger first), then rim (smaller first), then contact ratio, then top land. Each option carries its numbers; `options(..., explain=True)` also lists the rejected sets near the target, each with its reason.

**The ring's addendum.** When the ring's tip would run inside the planet's interference point (KHK's involute interference), `Planetary` cuts the ring's addendum below 1.0: to the largest, in 0.01 steps, that clears the point by 0.005 modules, never under 0.6 (FreeCAD's internal addendum; below it the contact ratio falls under 1.2). A set that needs less than 0.6 is rejected. More ring shift would break x_r = x_s + 2x_p, so the shift stays. The cut shows in the set's summary and on its involute-interference check *(the controller's decision after Task 4)*.

**`Planetary(sun=, planet=, ring=, ...)`** validates explicit counts. It repairs a small fault and says what it changed, for example "ring 41 → 42 so ring = sun + 2·planet". Anything it can't repair is refused, with the nearest valid options listed.

**Assumptions.** Planets are equally spaced. The ring is fixed, the sun is the input and the carrier is the output; this is the only arrangement in G1, and other arrangements are G2 or later.

### 2.5 Ready-made parts, for the plain cases

```python
mech.SpurGear(spec, width, bore=None)   # bore: a diameter or a Sketch (Sketch.d_shape for a D-shaft)
mech.RingGear(spec, width, rim_d)
```

- **What they are.** Ordinary Parts: an `Extrude` of the profile, with an optional bore cut. Each has the ports `bottom` and `top` (its two faces) and `axis` (its origin, on the gear's axis).
- **Process.** They follow the project's process and material.

### 2.6 Proving it turns: `mech.meshes(...)` and `mech.turns(...)`

These are check helpers for an assembly's `checks()`:

```python
def checks(self):
    yield from gb.checks()                                         # analytic: milliseconds
    yield mech.meshes(self.sun, self.planets, gb.sun_planet)       # the measured flank gap equals m.flank_gap within 0.02mm
    yield mech.meshes(self.planets, self.ring, gb.planet_ring)
    yield mech.turns(self, gb, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)   # no interference at 5 crank angles over one mesh period
```

- **`meshes`** checks with `distance()` that the gears are neither touching nor too far apart. It is the probe's own evidence of correct phasing, made exact.
- **`turns`**:
  - It needs a kernel check that places the evaluated gear solids at the sampled crank angles by rigid transforms, from `gb`'s poses, without rebuilding the model.
  - At each angle it runs pairwise interference between sun and planets, and between planets and ring.
  - It reports the first clashing angle and pair, as `gear-interference` with the angle.
  - With the ring fixed, both meshes repeat every 360°/z_r of carrier turn, so one period at 5 steps covers every phase. The plan confirms this by test, including a sweep beyond one period.

### 2.7 Printing defaults: `[fits] gear_backlash`

**The new key.** The project gains `[fits] gear_backlash`, a length: the per-gear tooth thinning at the pitch circle, summed per mesh. Its default is 0.1mm for FDM (Sovol 0.1–0.2 per gear; Product Design Online 0.15; the survey's table), and 0.05mm for resin and CNC (typical).

**Recorded on the gear.** `GearSpec.backlash` defaults to it, and the value used is recorded on the spec, so `inspect` shows it.

**The project's process governs.** The FDM checks (a top land at least the nozzle, the module warning) and the `gear_backlash` default follow the project's process, not a part's own `process`, and `Planetary.options()` and other module-level code run under the project's profile, because the part module is imported inside it *(final fix I1)*.

**Sourced defaults** (survey "Defaults with sourced ranges"):
- module 1.5mm, in a 1.0–2.0 range, with a warning below 1.0 on FDM;
- 20° pressure angle, with automatic shift;
- spur teeth only in G1, since herringbone is G2;
- a top land of at least the nozzle's extrusion width, 0.4mm on FDM. This is aicad's own rule, labelled typical.

## 3. Discovery

- **README.** A "Gears" section with the planetary example, end to end. The README also documents `Pose` and `Part.at(..., turn=)`, which the probe found only by guessing.
- **`aicad help gears`:** the layers, the conventions (a tooth on +u, phase, backlash), the checks and their fixes.
- **The `designing-for-fdm` skill** gains a gear section: the module floor, backlash, print flat, D-shaft bores, and planets that slide in axially.
- **`working-to-a-standard` routing.** It routes a part that uses `mech`. "gears", "gearbox", "planetary", "involute" or a compound such as "spur gear" or "gear ratio" in a part file's prose give an info hint pointing to `aicad help gears` and `aicad://reference/gears`, the same mechanism as `card-available` with its own code, `gears-available`. "gear" alone is weak (climbing gear), never counted by itself. The MCP instructions name `aicad://reference/gears` too.
- **The CLI and MCP serve the same help text.**

## 4. Error codes

- **`bad-gear`** (error, stopping): a `GearSpec`, `Mesh` or `Planetary` refused at its line, with the fix.
- **`gear-interference`** (error, from `turns`): two gears clash at a crank angle.
- **`gear-mesh-gap`** (error, from `meshes`): the measured flank gap is off the predicted one, so the gears are misplaced or misphased.
- **`gears-available`** (info, advisory): the hint above.

All of them go in main spec §4.2.

## 5. Out of scope (later)

- Helical and herringbone gears, worm gears, bevel gears and pulleys: G2.
- Racks: G2, with pulleys.
- Strength ratings (Lewis, AGMA or ISO 6336): the engineering milestone, M5.
- Other planetary arrangements: a fixed sun, a fixed carrier, compound planets.
- A per-part print flip, from the probe's stuck point 5. It is general, not about gears; it goes to M3a.
- Moving joints and a general kinematic solver. `turns` is a sampled rigid check, not a joint system.

## 6. Success criteria

1. **The spline segment works.** It builds, names its face, measures, exports and booleans, with tests for each and the refusals. The benchmark is recorded.

   *Benchmark (G1 Task 1, `tools/bench_gear_flanks.py`, 2026-10-07, Apple M4 Max, OCCT 8.0.1; median of 3 runs):*

   | version | planet build s | ring build s | common s | distance s | distance mm |
   |---|---|---|---|---|---|
   | polygon (probe, 8 pts/flank) | 0.298 | 4.736 | 0.107 | 3.433 | 0.0442 |
   | spline (12 pts/flank) | 0.084 | 5.527 | 0.539 | 2.040 | 0.0453 |

   *Neither wins outright: the spline gear builds the planet 3.5x faster and measures the distance 1.7x faster, but builds the ring 17% slower and runs the common 5x slower, because the polygon ring's time is mostly aicad's tag bookkeeping over its 924 faces while the spline ring's (168 faces) is OCCT's booleans on B-spline faces.*
2. **Gear geometry is exact.** Dimensions match KHK worked examples, and flank normals are tangent to the base circle. External and internal profiles render.
3. **Meshing is proven.** For a set of external, internal and planetary pairs:
   - `meshes` measures the predicted flank gap within 0.02mm;
   - `turns` passes, and a deliberately misphased gear fails `gear-interference`;
   - the period claim is confirmed by a sweep beyond one period.
4. **The solver works.** `Planetary.options(ratio=4.5, planets=3, fits_in=60mm)` returns valid ranked sets, and each one built passes every check. Invalid explicit counts are repaired or refused, with nearby options listed.
5. **An agent doesn't get stuck.** This is measured lightly: one probe session on the same brief as `docs/superpowers/practice/g1-probe/` builds a gearbox that passes `gb.checks()`, `meshes` and `turns`, with no hand-written gear maths. The report lists its stuck points against the first probe's nine. No scored harness run.
6. **No regression.** The full suite passes.

## Decisions

1. **Gears are a kit, the spline is core.** This follows the roadmap's addendum and the wood kit's pattern.
2. **The agent enters at `Planetary`; specs and poses come back, not finished parts.** Black-box assemblies (Janssen, cq_gears) block the custom carrier an agent must design. The solver-first route is the one the survey found working.
3. **`Mesh` is a first-class pair.** No surveyed library has one, and the probe's stuck points 2 to 4 are all pair problems.
4. **Spline flanks of 12 points.** This is the convergent choice (Fusion 10, bd_warehouse 11, cq_gears and freecad.gears 20), and it is benchmarked.
5. **Backlash is one project setting in mm per gear.** That ends the four-convention trap the survey found.
6. **`turns` is a sampled rigid-transform check over one mesh period,** not a joint system. It is cheap and deterministic, and it is what criterion B asks for.
7. **Evaluation is one probe session,** not a scored harness (user preference, 2026-10-07).

## Outcome

*(G1 close, 2026-10-07.)* Each success criterion of section 6, with its evidence:

1. **The spline segment works: met.** See `tests/core/test_sketch_spline.py` and `tests/kernel/test_sketch_spline.py`, with OCCT-040 (`Scale=False`). The benchmark is above.
2. **Gear geometry is exact: met.**
   - Dimensions match KHK's worked examples (`tests/mech/test_spec.py`; reviewers recomputed them independently).
   - Built flanks lie within about 0.002·module of the involute (`test_tooth.py`).
   - The fillets are tangent.
   - Renders are in `docs/superpowers/practice/g1-renders/`.
3. **Meshing is proven: met.** See `test_mesh.py`, `test_turns.py` and `test_rigid_sweep.py`.
   - Built pairs meet the flank gap within about 2µm.
   - `turns` catches misphase down to 0.05° and overlaps of 0.015mm.
   - The period claim holds to 3e-14mm over 2.5 periods.
4. **The solver works: met** (`test_planetary.py`).
   - `options(ratio=4.5, planets=3, fits_in=60mm)` returns 15/18/51, 14/16/46 and 14/19/52 at module 1mm, with ring addenda cut to clear internal interference.
   - Reviewers re-derived 3,529 options independently and found no violations.
   - Explicit counts are repaired or refused, naming the nearest valid sets.
5. **An agent doesn't get stuck: met.** The report is `docs/superpowers/practice/g1-probe-after/REPORT.md`.
   - A fresh sonnet agent, given the first probe's brief, built a 4.4:1 gearbox: 39 checks passed, including `gb.checks()`, `meshes` and `turns`, with no gear maths of its own.
   - It took 42 tool calls, against the first probe's 60 and a stop.
   - Of the first probe's nine stuck points, six are gone, two are reduced, and one (a per-part print flip) is out of scope.
   - Its two G1-relevant new findings were fixed in the final round: the D-bore recipe interfered, and `options()` ignored the project's backlash because modules were imported before the profile was loaded.
6. **No regression: met.** The full suite passes at the close.

**Decisions made while building.** These go beyond section 2. Each was taken from a review's evidence and recorded in the plan's Decisions.
- **Internal interference.** Ring-tip (involute) interference is fixed by cutting the ring's addendum, floor 0.6, with the contact ratio re-run. It is not fixed with extra ring shift, which would break the coaxial condition.
- **Flank gap.** It uses cos α.
- **Ring sketch.** `ring_sketch(spec)` returns the toothed hole; `RingGear` cuts it from a disc.
- **Fixes name the mate.** The flank-start check's fix names the mate's shift.
- **Kit parts in diagnostics.** A kit part names the user's constructing line, and its own ports skip `unused-port`.
- **Project settings at import.** Project modules are imported under the project's profile, and profile fields read at import are keyed in the build cache.

Carry-overs are in the main spec's "Milestone G1: done".

