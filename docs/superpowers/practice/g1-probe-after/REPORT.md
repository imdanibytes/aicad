# G1 probe (after): planetary gearbox in aicad

Project: docs/superpowers/practice/g1-probe-after/project (main file parts/gearbox.py). About 42 tool calls.

## 1. What I built

A 4.4:1 planetary gearbox for PETG on a 0.4mm nozzle: sun 15 teeth, three planets of 18, ring 51, module 1mm, 20deg
(from `mech.Planetary.options(ratio=4.5, planets=3, fits_in=60*mm)[0]`). The sun is driven by a 5mm D-shaft, the ring is
fixed and the carrier is the output (all assumed and marked in the docstring). Six printed pieces plus the user's shaft:
sun, 3 planets (one part, printed three times), ring (rim 58.55mm, inside the 60mm circle), carrier base plate with
3 pins, carrier cover with a 5 x 4.5mm D output stub, pinned onto the pin tips. Total height 23mm, mass about 22.5g.
The shaft is modelled as a bought-in part (process none) so the sun's bore is checked against it.
project.toml: I added `[fits] gear_backlash = "0.15mm"` (assumed, for smooth hand running; default is 0.1mm).

`aicad build parts/gearbox.py --root ...`: **ok, 39 checks passed, no warnings, no lints.** `aicad test` passes too.
Also ok at `-o crank=7deg`, `33deg` and `20deg`.

How I know the gears mesh and the train turns (evidence, not a render):
- `mech.meshes(sun, planets, GB.sun_planet)` and `(planets, ring, GB.planet_ring)` pass: each pair's flank gap is within 0.02mm of design.
  `measure distance(sun, planets[0])` = 0.093mm and `distance(planets[0], ring)` = 0.093mm (at 0.1mm backlash; the later 0.15mm build also passes the same checks).
- `mech.turns(...)` passes: the solids are moved rigidly to 5 crank angles over one mesh period, no `gear-interference`.
- `GB.checks()`: undercut, top land, contact ratio (1.46 sun-planet, 1.79 planet-ring), ring shift, coaxial, assembly, neighbour all pass.
- Carrier and cover: `no_interference` against planets, the sun and the shaft pass; measured gaps: cover to planets 0.5mm, carrier to planets/pin
  0.15mm (the pin's radial clearance), cover to sun 0.5mm, planet to planet 9.0mm.
- Given sizes measured: reduction 4.4 (check "4:1 to 5:1" passes); bbox of the ring 58.5453mm (< 60); output stub bbox 5.0 x 4.5mm;
  sun-to-shaft clearance 0.15mm on both the arc and the flat.
Limits: it is a kinematic and geometric check only. aicad does not model torque, friction or print accuracy, so "turns smoothly once printed"
rests on the 0.15mm backlash, the 0.15mm radial pin clearance and the 0.5mm axial gaps, all my assumptions.

Options (compare, 59s): A (chosen) 15/18/51 4.4:1, 58.55mm, 22.5g, 32/32 checks; B 14/19/52 4.71:1, 59.66mm; C 14/16/46 4.29:1, 53.9mm.
At the 0.15mm backlash both B and C FAIL "planetary sun: top land" (0.377mm < 0.4mm), so A wins. Modules 1.25 and 1.5 have no set inside 60mm.
The option files are in project/options/ (kept out of parts/).

## 2. Stuck points

1. Wanted: a D-bore for the 5mm D-shaft that actually fits. / Had to: notice myself that the documented recipe
   (`Sketch.d_shape(fit(5mm,"clearance"), 4.5mm)`, same as examples/gearbox and the designing-for-fdm text) puts the bore's flat at
   (4.5 - 2.65) = 1.85mm from the axis, while the shaft's flat is at 2.0mm: **the shaft overlaps the sun by 0.15mm on the flat**
   (I confirmed with a probe, options/dtest.py: `no_interference` FAILS, 2.87mm^3 per 10mm). The example's own checks do not model the shaft, so a build says ok.
   I fixed it with `across_flat + (bore_d - shaft_d)` and added a modelled shaft plus `no_interference(sun, shaft)`.
   / What would have helped: `Sketch.d_shape` doc saying across_flat is flat-to-far-side so the flat must grow by the same slack;
   or a `fit(...)` helper for D-shafts (`fit_d_shape(d, across_flat, "clearance")`); the example should carry its shaft as a part and the check.
2. Wanted: `options()` to rank by the project's real backlash. / Had to: discover via `compare` that B and C fail the top land at gear_backlash 0.15mm
   although `options()` listed them with "smallest top land 0.44mm" (computed at default 0.1mm: top land 0.4355mm; build says 0.377mm).
   / What would have helped: `options()` reading `[fits] gear_backlash` from the project (or taking `backlash=`), or the listing saying which backlash it assumed.
3. Wanted: per-piece print files. / Had to: export each part by `--part gearbox.sun`; `--part gearbox.planets` is refused (a pattern), I needed `gearbox.planets[0]`.
   Plain `export` writes one assembled STL (parts in place, with gaps), which is not printable as is.
   / What would have helped: `export --each` (one file per distinct part, planets once with a count), or the export help saying to use `--part` per piece.
4. Wanted: a carrier with two plates, the normal planetary idiom. / Had to: write a second Part (cover), pick pin length, gaps and a press fit myself.
   `fit(PIN, "press")` came out as the nominal diameter (cover-to-pin distance 0mm, touching, not interfering), so I do not know the press interference;
   no check tells me the press is tight or loose for PETG. / What would have helped: a `mech.Carrier(GB, ...)` helper (base, cover, pins, hole sizes), and a note on what `fit("press")` returns.
5. Wanted: to check "the pins reach into the cover's holes" and the ring's mounting. / Had to: write a check from my own constants (it is only arithmetic on my constants,
   not measured from the model). No mounting features on the ring (ears would exceed 60mm; the rim wall is about 2.6mm thick, too thin for M3), so I assumed the user clamps it in a housing.
   / What would have helped: a ring variant with a flange or notches inside a given diameter, or a recipe for retaining a ring inside 60mm.
6. Minor: measuring the sun's bore: `gearbox.sun.hole.side` is not cylindrical so `.diameter` errors, and a sun's bbox is rotated by its pose phase, so bbox of its bore is misleading.
   I measured the male stub (unrotated) and used `distance(sun, shaft)` instead. A `.width`/across-flat measure for D faces would help.
7. Minor: my own `$R` shell variable did not word-split in zsh (`--root` was passed as one string): my error, not aicad's, but the resulting message
   ("bad-expression: unexpected character '-'") and the cascade of "not-measurable: the build failed" lines hid the cause.
8. Minor: every build prints the full text of all Check items for three skills (about 35 lines), which I had to grep out each time.
   A `--quiet` or a "checks listed once per session" would cut noise.

## 3. Commands that failed

- `aicad build ... --root ...` with `--root` placed after a mis-expanded `$R`: `aicad: error: unrecognized arguments: --root ...` (argparse, exit 2); then
  `aicad measure` gave `bad-expression: unexpected character '-' at column 1` and `not-measurable` (exit 1). My shell error.
- `aicad test --root ...`: `aicad: error: unrecognized arguments: --root` (exit 2). `test` takes the root as a positional `[dir]`, unlike every other command;
  help for the other commands led me to expect `--root`.
- `aicad measure ... "gearbox.cover.stub.bbox"`, `"gearbox.cover.pin_holes.diameter"`, `"gearbox.sun.bore.diameter"`, `"gearbox.sun.hole.side.diameter"`: `not-measurable` / `unknown-path` (exit 1): features and non-cylindrical faces are not measurable directly.
- `aicad query ... "faces(gearbox.sun, kind=plane)"`: `bad-query: unknown filter kind; use type, normal, tag, largest, smallest, near` (exit 1).
- `aicad export ... --part gearbox.planets`: `bad-export-args: gearbox.planets: is a part pattern` (exit 1).
- `options/dtest.py` (probe) FAIL `no_interference(hub, shaft)`: deliberate, it demonstrated stuck point 1.
- Gearbox builds themselves: no failures. Compare options B and C fail "planetary sun: top land" (see above).

## 4. Renders, exports, timings

In /Users/danibytes/workspace/aicad/docs/superpowers/practice/g1-probe-after/project/out/:
- gearbox-iso.png, gearbox-top.png (the iso/top were re-rendered after the last edit), gearbox-top-section-xy-3mm.png (all gears in mesh, default crank 0),
  gearbox-front-section-xz.png (an earlier build, before the shaft was added: the gears, plates and stub in section),
  compare/compare.png and compare/compare.md (options A, B, C).
- STL: gearbox.stl (assembled, 39676 triangles), per piece: gearbox.sun.stl, gearbox.planets[0].stl (print 3), gearbox.ring.stl,
  gearbox.carrier.stl, gearbox.cover.stl, gearbox.shaft.stl (the bought-in shaft, not for printing); gearbox.step (assembled).
Times seen: build 8.3 to 11.5s (first build 11.5s, with the shaft 8.4s); measure 12.3s (many expressions, one build); render 2 views 17s, a section 15s;
compare of 3 options 59.9s; `aicad test` about 9s; options()/solver is instant. Whole-gearbox export about 10s.
Source of the design: parts/gearbox.py (docstring holds the intake, options and the assumed marks).

---

## Against the first probe (controller, 2026-10-07)

Same brief, same model (sonnet), same allowed sources. The first probe ran on master before G1 (`docs/superpowers/practice/g1-probe/REPORT.md`). This one ran on branch `g1` at 9ba9d22.

| First probe's stuck point | Now | Evidence |
|---|---|---|
| 1. No gear support: hand-written involute maths, about 1,000 polygon points | **Gone** | It used `mech.Planetary.options()` and the kit's specs and sketches; no gear maths in `parts/`. The teeth are exact spline flanks. |
| 2. Ring by inversion, verified only by measuring | **Gone** | `RingGear` and `ring_sketch`, with `meshes` passing planet–ring at the designed 0.093mm gap. |
| 3. Placement and phasing by hand ("works only because 120/30 is an integer") | **Gone** | Poses from `GB.planet_poses(crank)`, phase from `Mesh`. |
| 4. Its own kinematics to prove it turns; `Pose` found by guessing | **Gone** | `mech.turns`: 5 crank samples over one mesh period. It also built at crank 7, 20 and 33°. |
| 5. No per-part print flip | **Remaining** (out of scope, M3a) | Not raised this time: the gears print flat as modelled. |
| 6. Multiple instances of a part | **Gone** | `planet_poses` feeds `at_each`, as in the help and the example. |
| 7. API snags (units, `.on()`) | **Reduced** | None hit. It met different command snags (`test` takes the root positionally; `measure` on features and D faces). |
| 8. Invented its own FDM gear rules | **Gone** | The project's `gear_backlash`, top-land/nozzle and module checks; it set `gear_backlash = 0.15mm` itself. |
| 9. Slow commands (20–60s builds, >120s renders) | **Reduced** | Builds took 8–11s; a render 15–17s. A 3-option compare took 60s. |

**New stuck points:**
1. **The D-bore recipe interferes, which is a real defect.** The example's and the skill's `Sketch.d_shape(fit(5mm, "clearance"), 4.5mm)` leaves the shaft's flat 0.15mm into the bore. The example never models its shaft, so nothing caught it. Fixed in G1's final fix round.
2. **`options()` ranks at the default backlash, not the project's.** Fixed in G1's final fix round.
3. **No per-piece print export** (`export --each`). Carried to M2f/M3.
4. **No carrier helper; `fit("press")` is nominal and unchecked.** Carried.
5. **No ring mounting inside the envelope.** Carried.
6. **Measuring D faces, and an error cascade on a bad `--root`.** Carried to M2f.
7. **Build output noise:** about 35 lines of Check text per build. Carried to M2f.

**The checks:** `GB.checks()`, both `meshes`, `turns` and `no_interference` all pass. `aicad build` reports 39 checks passed and 0 warnings; `aicad test` passes.

**Hand-written gear maths:** none.

**Effort:** about 42 tool calls, against the first probe's about 60 and a stop.

**Verdict on spec criterion 5:** met. The agent did not get stuck on gears.
