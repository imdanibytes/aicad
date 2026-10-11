# G2b: belts and the plotter drive — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the plotter probe's stuck points into sourced parts, a belt kit, engineering checks and motion: physical units (N, N·m, kg, s, rpm); `aicad.parts` GT2 pulleys, idlers and belt data, SG90/MG90S servos, bumper feet and controller boards, NEMA torque data; `.at(..., axis=)`; `mech.Belt` solved at the pitch line with its band as a child, in `Train` and `turns` (re-solved per step), checked by `belt_ok` and clamped by `hole.belt_clamp`; `mass()` in checks, `drives`, `sag`, `lifts`; `mech.Swing` and `mech.Follower`, `turns` over two slides, `reach(at=[...])`; the help, catalog and skill that teach them, so a fresh agent builds the plotter with no belt, pulley, servo, foot or board from memory.

**Architecture:** Units become an exponent vector over length, mass and time with angle kept apart, each named dimension keeping its value in its own unit, so every existing quantity, message and cache key is unchanged (`core/units.py`). The new bought-in data is a pure module beside D1's (`parts/drive_data.py`), the placeable parts are ordinary `Part`s (`parts/drives.py`, `parts/servos.py`, `parts/boards.py`). A belt is a pure declaration that is also a child `Part` (`kits/mech/belt.py`): a pure 2D solver (`kits/mech/belt_path.py`) finds its pitch-line path from the wraps' and clamps' frames, which the kernel reads after the assembly's placements and turns into a swept band body (`kernel/belts.py`, `BRepOffsetAPI_MakePipeShell`); a sweep re-solves it at each step as a deforming unit. Every engineering check is a declaration measured by the kernel (`kernel/belt_checks.py`, `kernel/sizing.py`); a rule that warns passes with a `warns` code that the build turns into an allowable warning diagnostic. A rotating link is one more motion (`aicad.checks.Rotate`), and two slides sweep along a serpentine path through their rectangle, each pair class on its own path.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `BRepOffsetAPI_MakePipeShell`, `BRepBuilderAPI_MakeEdge/Wire`, `GC_MakeArcOfCircle`, `BRepExtrema_DistShapeShape`, the existing `_prism`/`_Unit`/`sweep_samples` machinery), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-10-aicad-g2b-belts-plotter-design.md` (approved 2026-10-10; binding). The probe: `docs/superpowers/practice/plotter-probe/project/REPORT.md` and its model (`parts/plotter.py`, `hw.py`, `layout.py`). Research: `docs/superpowers/research/reports/Belts and the plotter drive.md`; its notes `docs/superpowers/research/research_notes/Belts and the plotter drive/` (`belt_drive_practice.md`, `plotter_parts_data.md`, `axis_sizing_checks.md`); `docs/superpowers/research/research_notes/Gears II and threads in CAD/bevel_and_pulleys.md` §2. Model for style: `docs/superpowers/plans/2026-10-10-aicad-d1-design-know-how.md` and the D1 spec's Outcome.

## Measured while planning (2026-10-10, OCCT 8.0.1, `uv run python tools/quiet.py`)

Scratch scripts in the planner's scratchpad (`g2bplan/`), not kept.

1. **The probe's 25s cold build is the stroke sweeps, not reach, and mostly two artefact pairs.** In process (`build_file`, `aicad.timing`): 24.3s total, `check.RigidSweep` 22.3s over 4 sweeps (12,680 distance calls), `check.Reach` 0.10s for 18 checks. The Y stroke alone is 13.9s (10,305 distance calls); 12.9s of it is two pairs, `blk_r` and `yclamp` against the probe's hand-made still belt strip `yrun_near` 0.05mm away, 5,110 bisection probes each (the D1 carry-over: bisection is unbounded for pairs running close). The X stroke is 4.0s. Without those two pairs the Y stroke is about 2.8s. So:
   - the belt kit removes the cost by itself: the band is never swept against its own clamps' carriage, and the hint for `rides=` (stuck point 7) removes the deliberate 0.1–0.2mm gaps;
   - a two-axis `turns` stays affordable if each pair is swept only along the motion it really has relative to the other (Decision 31): a gantry part against the frame moves with Y alone, a carriage part against the gantry with X alone.
2. **A swept band is cheap and valid.** An open GT2 band (two 20T wraps at 300mm, two clamp spans), section 1.38 x 6mm at the pitch line:
   - `BRepOffsetAPI_MakePipeShell` of the rectangle along a wire of 3 lines and 2 arcs: 0.9ms, `BRepCheck_Analyzer` valid, volume 5034.45mm³;
   - the same as 5 separate pieces (prisms and ring sectors by `BRepAlgoAPI_Cut`): 2.9ms; fused into one solid: 8.9ms;
   - a closed loop (two 20T at 100mm): 1.9ms, valid; an L-shaped band (a 90deg wrap) valid; an open band whose clamp span has gone to nothing, the spine starting on the arc: valid;
   - `BRepExtrema_DistShapeShape` from the band to a box or a flange: 0.5–1.1ms; the `_Unit` face division of the band (22 faces into 94): 12.2ms;
   - one re-solved sweep step (band, division, three distances): 15.5ms. Re-solving the band at every step and every bisection probe is affordable: the Y stroke's 11 steps plus about 20 probes per near pair is well under a second per belt.
3. **Units: the exponent-vector `Quantity` keeps every existing behaviour.** A prototype `core/units.py` (Task 1's code) in a copy of `src/` (`PYTHONPATH` first) passed:
   - `tests/core/test_units.py`, `tests/layout/test_units.py`, `tests/core/test_m2c_hints.py`, `tests/test_schema.py`, `tests/test_message_values.py`, `tests/cards`: 821 passed;
   - `tests/core`, `tests/layout`, `tests/test_cache.py`, `tests/test_measure.py`, `tests/test_errors.py`, `tests/parts`, `tests/test_meta.py`: 1,190 passed.

   The pinned messages are `tests/layout/test_units.py` (`3mm² * 4mm² is a length⁴`, `2mm / 4mm² is a length⁻¹`, `cannot raise 30deg to a power`, `keep the power at 3 or less, or divide first`), `tests/core/test_m2c_hints.py` (`cannot multiply 3mm by 2deg (only by plain numbers)` and its reverse), `tests/core/test_units.py` (`cannot add 2mm`, `only by plain numbers`), `tests/test_build.py:809` (`cannot divide 10mm by 0`), `tests/test_schema.py:76` (`cannot add`). Two modules read the units' internals: `kernel/cards.py:38` imports `_UNIT` and `replies.py:34` maps ASCII units back to symbols, so `_UNIT` and `_SYMBOL` stay as derived dicts.
   - The spec's numbers: `0.4*N*m / (6.37*mm)` is 62.7943N; `1.2*kg * 2000*mm/s**2 == 2.4*N` exactly; `1.2*kg * (6.365*mm)**2` is 486.159g·cm², over 54g·cm² 9.0 and over MOONS' 57g·cm² 8.53; `(360*deg)/(60*s) == 1*rpm`; `(1.38*mm * 6*mm) * (1.33*g/cm**3)` is 11.01g/m (the belt material's density matches 11.0 g/m).

## Decisions made while planning

Where the spec is open, or conflicts with the code, this plan decides (each consistent with the spec's principles: a belt is declared, geometric rules carry the verdicts, every check carries its provenance, one motion system):

1. **Named dimensions keep their own unit.** A `Quantity` stays `(value, dim: str)`. `dim` is a name from `_DIMS` (the old eight plus `time`, `speed`, `acceleration`, `torque`, `inertia`, `stiffness`, `linear density`, `frequency`, `angular speed`), each with an exponent vector (length, mass, time, angle) and a scale to base units (mm, g, s, deg): a force's value is in N, a torque's in N·m, an inertia's in g·cm², a speed's in rpm. A product or quotient goes through base units and takes the name its exponents have; one with no name is a compound `"L4 M1 T-2 A0"`, printed in base units (`g·mm⁴/s²`). So `str()`, `to_plain()`, `.dim`, cache keys (`["quantity", value, dim]`) and verdicts (`{"q": [value, dim]}`) of every existing quantity are unchanged.
2. **L1's rules stay exactly.** A pure length (no mass, time or angle) is refused at any power but 1 to 3 with L1's message; an angle combines only with a time (`deg/s`, `rpm`) and otherwise multiplies and divides by plain numbers with today's messages; `cannot raise 30deg to a power (only lengths, areas and volumes)` is kept word for word. New: masses, forces and the rest multiply and divide freely (a density times a volume is a mass).
3. **Unit names exported from `aicad`:** `g`, `kg`, `s`, `N`, `m` (1000mm, for `N*m`), `rpm`, `Hz`, and `Quantity.to(unit)` (a number of `unit`s, `(55*N*mm).to(N*m) == 0.055`). Printing keeps each name's unit (`0.055N·m`); the engineering checks' messages choose the readable form themselves (`55mN·m`, `sizing.torque_text`).
4. **The new bought-in data is a module of its own,** `aicad/parts/drive_data.py`, beside D1's `data.py` (931 lines): GT2 pulleys, idlers and belt data, the Gates rules' constants, servos, feet, boards, and the friction and sizing constants. `data.py` keeps the NEMA spec, which gains its torque fields (read from `drive_data`'s table lazily, so neither module imports the other at load). `catalog.all_items()` reads both `ITEMS`; `_BoughtIn.import_name` looks in the module of the item's own class (it read `data.py`'s globals only).
5. **Source kinds.** Gates' *Light Power & Precision* manual, Misumi, TowerPro, NSK, Keystone, 3M/DigiKey, Arduino, BTT, MKS, MOONS, Trinamic, THK and Oriental Motor are `maker`; a GT2 tooth's geometry (PD = n·2/π) is `standard`; NopSCADlib and MCAD (curated libraries measured from parts), vendor listings and project docs (Voron, Prusa, EMSL) are `typical`, with the library named in the note; what no source gives is `typical` with a note beginning "assumed:". Every value cites its URL.
6. **Pulley profile.** `Pulley(teeth=16|20, bore=5*mm, belt=6*mm|9*mm)`: PD standard, OD Misumi's (12.22, 9.68), the toothed face belt + 1.0mm (Misumi's A: 7.0 and 10.0, Gates Table 23's flanged minimum), flanges 1.0mm thick (Misumi t1.0) of the typical diameter (16 for 20T, 13 for 16T: NopSCADlib, Adafruit; the spread 16–18 and 13–14 in `tolerance`), the hub NopSCADlib's (20T/6mm Ø16 x 5.5, 16T/6mm Ø13 x 5, 20T/9mm Ø16 x 7, 16T/9mm Ø14 x 6.5), two grub screws 90deg apart in the hub (M3; M4 on the 20T/9mm, NopSCADlib's Powge entry) at NopSCADlib's height from the hub's end. An 8mm bore is `bad-part` (no maker offers 16T or 20T with one: the wall under the teeth would be 1.4mm).
7. **Idlers.** `Idler(teeth=20|16|None, bore=3*mm, belt=6*mm)` from NopSCADlib's table: toothed 20T (OD 12.22) and 16T (9.75) on 6mm and 9mm belts, smooth 20T-size (OD 12.0) and 16T-size (9.63) on 6mm only (no 9mm smooth idler is sourced: `bad-part`); 6.5mm (10mm on 9mm) between 1.0mm flanges; bores by entry (20T/6mm 3, 4 or 5mm; 16T 3mm; 20T/9mm 5mm). A stack of `BallBearing`s is a smooth idler too: `mech.Idler([self.b1, self.b2])`, or one `BallBearing` (or a part pattern of them) given straight in the wrap list. The spec's `as_idler=` is not added: a bearing in the wrap list already is one.
8. **695 and F695** join the ball bearings (NSK F695ZZ: 5 x 13 x 4, flange Ø15; the flange's 1.0mm thickness typical, assumed from its neighbours), with no shoulders: `hole.bore(B695, shoulder=True)` names the gap and takes `shoulder=<a diameter>`.
9. **The servo's horn is its own part.** A `Part` cannot hold child parts, and a `mech.Swing` turns a direct child, so `Servo("SG90")` is the body (ports `tabs`, `shaft`, `base`) and `ServoHorn("SG90", style="single")` the horn (ports `hub`, `tip`), jointed on the servo's `shaft` and turned by a `Swing`. The spec's `Servo(..., horn=)` becomes `ServoHorn(...)`; `horn_tip` is the horn's `tip`. The horn's sizes are assumed (the probe's 12mm arm, 4.2mm wide, 1.5mm thick, a Ø7 hub), and say so.
10. **Boards take `hole.clearance(M3, "close")` (3.2mm)** for their mounting holes: the Arduino's drawn Ø3.2, and the BTT and MKS boards' undimensioned holes (assumed Ø3.2); the EBB's 3.302 drill is noted. So `screw_fits` and `reach` take the board's `mounting` port's holes.
11. **NEMA torque.** NEMA 17 at 34, 40 and 48mm: MOONS' MS17HD figures (the same catalogue as the pull-out table), the spread across MOONS, Trinamic and StepperOnline in `tolerance` (holding 0.26–0.34, 0.35–0.50, 0.49–0.67 N·m). NEMA 14, 23 and the 20 and 60mm NEMA 17 have no torque data: `drives` refuses them, naming `Nema(..., torque=, inertia=)`.
12. **A belt is a child part solved by its assembly.** `self.y_belt = mech.Belt(...)` in an Assembly's `build()` adds a child `Part` (`process = "none"`, material `gt2_belt`) with no features; its body, the band, is built by the kernel after every placement and joint of its assembly (`kernel.belts.band_step`), in the assembly's own axes. Its references to other parts are underscored attributes (never params or external state, so its cache key stays plain; the assembly's source key covers the declaration).
13. **Solving.** In the plane of the first wrap's `belt` frame: every wrap's axis parallel within ¼deg and its belt frame within 0.5mm of the plane, and every clamp frame on the plane within 0.5mm, else `bad-belt`. A toothed wrap gives PD/2; a smooth one on the belt's teeth OD/2 + 1.004 (the pitch line's height over the tooth tips, NopSCADlib's `belt_pitch_height` 0.75 + 0.254); on its back OD/2 + 1.38 − 1.004. The belt's tooth side is the side of its first toothed wrap; a toothed wrap on the back side is `bad-belt`. Spans are the tangents (circle to circle by the wrap senses, point to circle at a clamp); each wrap's arc is the angle between its incoming and outgoing tangent points in its sense. Spans that cross, circles too close for a tangent, fewer than two wraps, ends on a closed loop and ends that are not frame ports (or belt clamps) are `bad-belt`.
14. **The band** is a 1.38 x width rectangle from the tooth tips (1.004 inside the pitch line, toward the teeth) to the back (0.376 outside), swept along the pitch-line path (`BRepOffsetAPI_MakePipeShell`), every face tagged `Tag(<the belt>, "band")`. It overlaps a toothed pulley's teeth by design (the belt's teeth sit in its grooves), so a belt is never swept against its own wraps or clamps' parts, and `no_interference` with them would fail: the help says so.
15. **Lengths.** Open: the path + both clamps' engagement (a `belt_clamp`'s teeth x 2mm, else 12mm, Polytech's six teeth), rounded up to an even mm. Closed: the path at the tensioner's two range ends gives the lengths it reaches; the nearest Gates 2MR or hobby stock length inside them (widened by Gates Table 11's centre tolerance) is chosen, else `belt_ok`'s length rule fails, naming the nearest stock length and the travel it needs.
16. **A belt in `Train`:** a link `(belt, pulley, slide)`, the pulley one of the belt's toothed wraps, the slide the `Slide` whose moving parts own the clamps. Its relation is `"belt"`: the slide moves PD/2 mm along its own direction per radian of the pulley (its sign is geometric and measured at build, Task 6 fix round 1: `s·sign(z·N)·sign(d·u)` from the driving pulley's wrap sense, its +z against the belt plane's normal, and the clamp's span against the slide; the pure `Train` reads it along the slide's + and the build's messages name the measured direction). `turns(self, train)` sweeps it as a lead-screw train's stroke.
17. **Re-solved in every sweep that moves it.** Any `turns` stroke (a slide, a train, two slides) re-solves every child `Belt` one of whose wraps or clamp owners moves, at every step and every bisection probe, and sweeps its band against every direct child but its wraps, its clamps' owners, the stroke's rides and `Tool`s. The band's points move no faster than the fastest of its ends and wraps, so the D1 bisection's bound holds, doubled as for two moving units.
18. **Warnings from checks.** A `CheckResult` gains `warns: str | None` (an allowable code) and `inputs: tuple` (the record: each input's name, value, provenance and source). A rule that warns passes with `warns` set; `_build._verdicts` adds a warning `Diagnostic` of that code for it (path, source and message the check's), so `allow(code, reason=...)` accepts it and the summary counts it. `to_dict()` gains `"warns"` and `"inputs"` (keys only added). New allowable codes: `belt-mesh`, `belt-idler`, `belt-face`, `belt-tensioner`, `inertia-ratio`, `servo-preload`, `rod-sag`.
19. **The record's place.** The spec's "`--verbose` and `inspect`": aicad has no `--verbose`; the inputs are printed under each engineering check by `aicad build --checks` (and always under a failing one) and are in the JSON reply's `"inputs"`.
20. **`belt_ok(belt, slide=None, *, slack=None)`** yields one declaration per rule: `teeth`, `wrap`, `smallest`, `idlers`, `faces`, `clamps`, `spans`, `length`, `tensioner`, `tension`. Span parallelism needs the motion: against `slide`'s direction when given (each clamp span within ¼deg), else the two clamp spans against each other, saying so. Face width: a loaded pulley needs belt + 1.0 flanged / + 3.0 unflanged (Gates Table 23); an idler only the belt's width (Gates p.67 asks idlers for no flanges). The installation slack is 2mm of idler travel by default (aicad's heuristic; Gates p.67 says to find it by experiment), `slack=` overrides.
21. **The tensioner** is `mech.Belt(..., tensioner=<a Slide whose moving parts hold a wrap>, lockable=True)`. aicad models no springs: `lockable=False` declares a free spring (a warning on every axis, which reverses). An open belt with no tensioner warns (its clamps adjust in 2mm steps); a closed one with none fails the length rule unless its path is a stock length within Table 11's tolerance. The travel needed is in belt length: 2mm (a tooth) + T·L/EA at Gates' general tension + (closed) 4 x Table 11's tolerance + 2 x the slack; the travel given is the path's length change between the tensioner's range ends (re-solved), so any layout is measured, not only an end idler.
22. **`mass(part, *more)`** (exported from `aicad`) and `Part.mass` read the evaluated mass (each body's volume times its material's density, as `aicad measure`'s `mass()`) inside `checks()`; the kernel's `run_checks` sets the reader (`aicad.checks._MASS`), and outside a build's checks it is `bad-check-args`, naming where it works. A part pattern is the sum of its instances.
23. **`drives(motor, load, *, accel, speed, safety=2, via=None, closed_loop=False, friction=None)`.** No one object holds all three of a load's inputs, so `load` is a `Train` whose first link is a belt or lead-screw link driving a `Slide` (its mass and friction from the slide, its PD or lead from the link), or a `Slide` with `via=` its `Belt` (and the driving pulley, the belt's first loaded wrap) or `LeadScrewPair`. The chain is Oriental's: T_L = F·r/η with F the friction (+ m·g along a vertical slide), T_a = m·a·r/η + J_rotor·α, required (T_L + T_a)·S_f against pull-out at the speed's rpm (the MOONS fraction, linear between its speeds; past 1800rpm refused). η = 0.85 and S_f = 2, the conservative ends. The belt's pull is checked against Gates' rated working tension by the driving pulley's grooves, times its teeth-in-mesh factor (a failure if over: a capacity exceeded, though the spec names only torque; within it, info).
24. **The inertia ratio warns when "close" or over.** The spec's criterion warns at 9.5:1 while its limit is Oriental's 10:1 and its example calls 9.1 "close": a ratio over 90% of the limit warns `inertia-ratio` ("close: within 10% of Oriental's 10:1 for an open-loop stepper; the masses are measured, the rotor's inertia is the catalogue's"), over the limit more firmly; `closed_loop=True` takes Oriental's 30.
25. **`sag(rod, load, span=None, *, limit=0.1*mm, share=None)`** warns (`rod-sag`), not fails, over its limit: the limit is a judgement, and at the default the probe's 8mm x 408mm Y rods' simply supported bound (0.22mm) is over it. `load` is a `Slide` (its moving mass), parts, or a mass; `share` the rods carrying it (default: the slide's rides that are rods, else 1). The span is read from the two direct children's `hole.bore` holes coaxial with the rod (within 0.2mm and ¼deg) that it passes through, the free length between the inner faces of the outermost two; else the rod's length, said so.
26. **`lifts(servo, load, arm=None, *, preload=None)`:** `load` a `Follower` (its moving mass read) or parts or a mass; `arm` default the `ServoHorn`'s arm when the follower rides on one; F·arm against 0.5 x stall (unverified, named) fails when over; `preload=` (a force: a spring or band pressing the pen down) warns `servo-preload` citing EMSL, and so does a follower that rests on the horn, not on its stop, at the swing's lowest angle (the servo then holds the pen's weight all the time).
27. **`mech.Swing(part, about, range, *, at=None, carried=(), rides=())`** rotates about an axis port (a frame or datum port of a direct child, or of the assembly) through its origin along its n, right-handed. Its motion is a new `aicad.checks.Rotate(about, degrees)` the kernel resolves to the port's world frame. A rotation's points move at most r·Δθ, r the farthest box corner of the moving parts from the axis, so the D1 bisection runs with that bound.
28. **`mech.Follower(part, along, rides_on, *, carried=(), stop=None)`** rises along `along` when its swing pushes it and falls back under gravity: at each angle the kernel finds the lowest position at or above `stop` (default where it is built) at which it clears `rides_on`, by bisection on distance to 0.01mm. It is swept at the samples only (no bound holds), never against `rides_on`, and its travel between the range's ends is in the pass message.
29. **`turns` takes a list:** two `Slide`s, or one `Swing` with its `Follower`s. A third slide or another mix is `bad-check-args`.
30. **Rotate and Follower are reported like slides:** `swing.to(angle)` is a `Moved` for `reach(..., at=)`.
31. **Two slides sweep by relative motion.** Each unit moves with the slides whose moving sets hold it. A pair whose relative motion is one slide's is swept along that slide's range alone (the other at where it is built); a pair whose relative motion is both is swept along a serpentine path: the second slide's whole range at each of the first slide's `steps + 1` samples, joined by the first slide's moves at the ends of the second's range. The path's corners and both ranges' ends are samples, the bisection runs along every leg. This covers the spec's corners, edges and refinement, and the inside of the rectangle along lines, not only its edges (a part in the middle of the travel is met).
   - **Decisions (Task 9 fix round 1, overriding the serpentine):** lines at a fixed spacing missed a part met only between two of them (a 4mm post against an 8mm pen, the lines 22mm apart: the check passed while the pen ran through the post). Each pair moved by both slides now gets its own lines of the second slide's range (`kernel.measure.grid_lines`). They lie over the band of the first slide's positions where the pair's boxes overlap across the lines, at the middles of an odd number of equal parts, less than the pair's combined width across the lines apart. A region where they touch (the Minkowski difference's slice) spans that width, so a line crosses it.
     - A band cut short by the range adds the range's end.
     - A belt the first slide bends adds both ends of the range: its band is its loop less the clamps' gap, which moves with the slide.
     - The band is never wider than the combined width, so a pair has at most 3 lines plus the range's ends, and no cap is needed.
     - The residual: parts whose touching region is narrower than their boxes' combined width (rounded or tapered parts meeting near their tips, or parts that barely overlap along the plane's normal) can still be missed between lines. The middle line covers parts centred in their boxes, such as a pen over a post.
32. **`reach(at=[a, b])`** combines `Moved`s: a unit moved by both has the moves composed (two `Shift`s summed into one; otherwise a `Composed` motion the kernel multiplies). The label joins theirs with " and ".
33. **`reach` targets:** a `hole.pilot`, `hole.insert` or `hole.tapped` Holes is driven at its mouth (the head assumed there, conservatively); a `hole.nut_trap` from its bore's far end (the screw comes from the other side), found by a ray through its part; `set_screw` ports as before. A Holes with no screw (a `hole.bore`, a bare diameter) stays refused, now naming `screw_fits`' targets and a port with `hardware=`.
34. **The first-step touch.** A stroke that fails at its first sample between a moving part and a still one adds "; if they touch by design, list <still> in rides=" (Slide, Train and Swing take `rides=`).
35. **`hole.belt_clamp(width=6*mm, teeth=8, *, length=None, along="u")`:** a slot drilled into the face, `along` the face's u or v, the belt's width down its depth (width + 0.5mm), its thickness across it (1.38 + `[fits] clearance`); with teeth, ridges 0.75mm tall and 1.0mm wide (half the pitch, typical) at the 2mm pitch on its −v (or −u) wall, keyed role `teeth`, which the wall lints and `min_wall` leave out; `teeth=False` a plain slot `length` long (default 16mm) for a screwed plate. Its engaged teeth: `teeth`, or the plain slot's length / 2. A port on it (`self.port("clamp_a", self.clamp_a)`) is what `ends=` takes: the kernel reads its two exit frames (the slot's ends, at the pitch line, on the belt's mid-plane) and takes the one that faces the belt's next wrap.
36. **Help and discovery.** `aicad help belts` (`mech.belts_text()`, MCP `aicad://reference/belts`) is a page of its own; `aicad help frames` gains "Laying a part along an axis" with a built rod, NEMA and servo; the catalog finds the new items by `gt2`, `pulley`, `idler`, `belt`, `servo`, `sg90`, `mg90s`, `foot`, `bumper`, `bumpon`, `board`, `pcb`, `arduino`, `ebb` and each item's name.
37. **`examples/plotter_axis`** is one X axis on a printed base: a NEMA 17-40 with a 20T pulley on a motor plate, a 20T toothed idler on a tensioner slide (an M3 pull screw into a captive nut), two 8mm rods, a carriage on four LM8UU with two `hole.belt_clamp`s, and an SG90 pen lift (`Swing` plus `Follower`); it passes `belt_ok`, `drives`, `sag`, `lifts`, `turns` over the slide and the swing, `screw_fits` and `reach`.

## File structure

- `src/aicad/core/units.py` (rewritten: the exponent-vector dimensions), `src/aicad/__init__.py` (exports), `src/aicad/replies.py` (`_SYMBOL`).
- `src/aicad/parts/drive_data.py` (new, pure): GT2, servo, foot, board specs and lookups, the Gates, Polytech, Oriental, THK, MOONS and EMSL constants, `ITEMS`. `src/aicad/parts/data.py` (`NemaSpec` torque fields, `nema(..., torque=, inertia=)`, 695/F695, `import_name`). `src/aicad/parts/drives.py` (new: `Pulley`, `Idler`), `src/aicad/parts/servos.py` (new: `Servo`, `ServoHorn`), `src/aicad/parts/boards.py` (new: `Board`, `Foot`), `src/aicad/parts/motors.py` (`Nema(torque=, inertia=)`), `src/aicad/parts/__init__.py`. `src/aicad/catalog/__init__.py` (`all_items`), `src/aicad/replies.py` ("your own:" lines), `src/aicad/process.py` (`gt2_belt`, `abs`, `rubber`, `neoprene` where missing).
- `src/aicad/core/placement.py`, `src/aicad/core/part.py`, `src/aicad/kernel/frames.py`, `src/aicad/kernel/evaluate.py`, `src/aicad/tree.py`, `src/aicad/reference.py` (`axis=`).
- `src/aicad/kits/mech/belt_path.py` (new, pure: the 2D solver), `src/aicad/kits/mech/belt.py` (new, pure: `Belt`, `Idler`, `BeltError`, wrap specs), `src/aicad/kernel/belts.py` (new: frames, solve, band, `band_step`).
- `src/aicad/kits/mech/train.py`, `src/aicad/kits/mech/checks.py`, `src/aicad/checks.py` (`RigidSweep.belts`, `Rotate`, `Composed`, `Swept`), `src/aicad/kernel/measure.py` (deforming units, rotations, followers, the serpentine).
- `src/aicad/kits/mech/belt_checks.py` (new, pure: `belt_ok`), `src/aicad/kernel/belt_checks.py` (new), `src/aicad/hole/make.py`, `src/aicad/hole/spec.py`, `src/aicad/kernel/holes.py`, `src/aicad/kernel/lint.py` (`belt_clamp`).
- `src/aicad/kits/mech/sizing.py` (new, pure: `drives`, `sag`, `lifts`, text helpers), `src/aicad/kernel/sizing.py` (new), `src/aicad/kernel/mass.py` (new: the mass reader).
- `src/aicad/kits/mech/swing.py` (new, pure: `Swing`, `Follower`), `src/aicad/access.py`, `src/aicad/kernel/access.py`.
- `src/aicad/kits/mech/help.py` (`belts_text`), `src/aicad/kits/mech/__init__.py`, `src/aicad/cli.py`, `src/aicad/mcp_server.py`, `src/aicad/diagnostics.py`, `src/aicad/_build.py`.
- Skills: `src/aicad/skills/building-mechanisms/` (`SKILL.md`, `aicad.toml`, `resources/decisions.md`, `resources/numbers.md`, `resources/sounds-like.md`). `examples/plotter_axis/` (new). `README.md`.
- Docs: main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` (§4.2 codes, §10), `docs/superpowers/occt-issues.md` (OCCT-047 onward, as found), the roadmap, the G2b spec's Outcome (Task 12).
- Tests: `tests/core/test_g2b_units.py`, `tests/parts/test_drive_data.py`, `tests/parts/test_drive_catalog.py`, `tests/parts/test_drive_bodies.py`, `tests/core/test_at_axis.py`, `tests/mech/test_belt_path.py`, `tests/mech/test_belt.py`, `tests/mech/test_belt_motion.py`, `tests/mech/test_belt_ok.py`, `tests/holes/test_belt_clamp.py`, `tests/mech/test_sizing.py`, `tests/mech/test_mass_in_checks.py`, `tests/mech/test_swing.py`, `tests/mech/test_two_axes.py`, `tests/reach/test_g2b_reach.py`, `tests/test_g2b_discovery.py`, `tests/skills/test_g2b_recipes.py`, `tests/test_plotter_axis.py`; edits listed per task.

## Global Constraints

From the spec (verbatim):

- "**A belt is declared, not drawn.** The agent names the pulleys, idlers, sides and clamps. aicad solves the path at the pitch line, its length, wrap and teeth in mesh, and builds the belt's body."
- "**Geometric rules are errors and warnings; strength margins are info.**" "Verdicts follow Gates: an error where a rule protects function, a warning, with the reason, where it protects life and quiet running."
- "**Every engineering check carries its provenance.** It reports: the formula; each input, marked as measured from the model, declared, datasheet or typical, with its source; the safety factor and its source; the demand, the capacity, the margin and the verdict; named caveats, such as LM8UU seal drag extrapolated from a THK part."
- "**One motion system.** Belts join `Train` as a link kind, the way lead screws did in D1. A rotating link joins `Slide`. `turns` proves them all."
- "Every value is sourced and labelled standard, maker or typical, as in D1. There are placeable Parts with bodies, ports and masses, and lookups that raise `bad-part`."
- Units: "Existing length, area, volume and angle behaviour and messages are unchanged, and a mismatch is still `unit-mismatch`." "`aicad measure` and the tree print masses as today."
- "**Unsourced values ship labelled.** That covers horn dimensions, LM8UU seal drag, the 0.5 servo fraction, the ¼ unit, the belt's mass per metre, and the 0.1mm sag limit. Each is named in its check's caveats, so a user can replace it with their datasheet."
- Error codes: "`bad-belt` (error, at the line): a belt that can't be solved. That covers a wrap list under two pulleys, crossing spans, a pulley off the belt's plane, ends that aren't frame ports, and a closed loop with clamps." "`bad-part` (D1) covers the new lookups." "The new checks fail as ordinary checks. Their messages name the rule's source and the fix."
- Out of scope (spec §8): bevel gears (G2c); sheet metal, CNC, drawings; FEA, frame stiffness, racking beyond the yaw-moment info, belt dynamics and resonance, closed-loop control; CoreXY and H-bot ("Belts that cross or change height are refused by `bad-belt`"); the probe's smaller stuck points (wiring, inside fillets, print-orientation table, `compare --out`, a pilot in a curved wall, an Assembly holding a Box, lists of datums).
- Success criteria (spec §9) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity:** `aicad.parts` (data and parts), the mech kit (`belt`, `belt_path`, `belt_checks`, `sizing`, `swing`), `aicad.checks` and `aicad.access` are pure Python and never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`; no new top-level layer is added, so `PURE` itself does not change). Kernel work goes in `src/aicad/kernel/`.
- **Sourced or labelled:** every number in `aicad.parts` is a `Sourced` value on a `Source` (kind `standard`, `maker`, `public` or `typical`) with its URL; an assumed value's `Source` is `typical` with a note beginning "assumed:". Every engineering constant used by a check (friction, η, S_f, limits) is a `Sourced` value in `drive_data.py`, and its check's message or inputs name it.
- **Old behaviour:** unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors:** every refusal is an `AicadError` with a code, at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2, in the task that introduces it (`tests/test_meta.py`).
- **Messages name the fix,** and a check's message names the rule's source.
- **Units:** lengths are `Quantity` (`mm`), angles `deg`, and the new dimensions their own; internals compute in floats (mm, g, s, radians) and return Quantities.
- **Interfaces:** the CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT:** run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: OCCT-047), with its Index row, in the same commit as its guard.
- **TDD:** each task writes its failing tests first, sees them fail, then implements.
- **Tests:** run with `uv run pytest <files> -q`, targeted files only. **No full-suite run inside a task**: the controller runs the only one, in Task 12 (about 20 minutes). Keep new tests fast: share built parts through module-scoped fixtures (`@pytest.fixture(scope="module")`), build an assembly once per test file where several tests read it. Never run two suites at once; sweep stray python processes of your own afterwards (`pgrep -fl python`).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps:** each `SKILL.md` stays at 130 lines or fewer (`tests/test_skills.py`).
- **Commits:** local only, never push, on branch `g2b`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 12), no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| dims `time`, `speed`, `acceleration`, `torque`, `inertia`, `stiffness`, `linear density`, `frequency`, `angular speed`; compounds `"L4 M1 T-2 A0"`; `g`, `kg`, `s`, `N`, `m`, `rpm`, `Hz`; `Quantity.to(unit) -> float`; `_DIMS`, `_UNIT`, `_SYMBOL` | `aicad.core.units` (exported from `aicad`) | 1 |
| `PulleySpec(name, teeth, belt, bore, pd, od, face, flange_d, flange_t, hub_d, hub_l, grub, grub_z)` `.length .pitch_r`; `IdlerSpec(name, teeth, belt, bore, od, face, flange_d, flange_t)` `.toothed .length`; `BeltSpec(name, width, pitch, thickness, tooth_h, pitch_offset, ea, mass_per_m, mass_per_m_alt, t_min, t_general, sdp_working)` `.pitch_height .rated(grooves)`; `ServoSpec(name, body_l, body_w, case_h, shaft_h, tabs_l, tab_under, tab_under_range, tab_t, hole_d, hole_pitch, shaft_from_end, spline_teeth, spline_d, stall, stall_v, speed, mass, range)`; `HornSpec(style, arm, width, thickness, hub_d, hub_h)`; `FootSpec(name, family, d, h, cb_d, cb_depth, hole_d, screw)`; `BoardSpec(name, length, width, thickness, holes, hole_d, parts_h)` `.pattern()`; `MotorTorque(holding, rotor, current, resistance, inductance, pullout)` `.pullout_at(rpm)` | `aicad.parts.drive_data` | 2 |
| lookups `pulley(teeth=20, bore=5*mm, belt=6*mm)`, `idler(teeth=20, bore=None, belt=6*mm)`, `gt2_belt(width=6*mm)`, `servo(name="SG90")`, `horn(style="single")`, `foot(name="SJ5003")`, `board(name)`, `motor_torque(size, length)`, `stock_lengths(width=6*mm)`, `cd_tolerance(length)`, `teeth_factor(n)`; constants `PULLEY_20T`, `PULLEY_16T`, `PULLEY_20T_9`, `PULLEY_16T_9`, `IDLER_20T`, `IDLER_16T`, `IDLER_20_SMOOTH`, `IDLER_16_SMOOTH`, `IDLER_20T_9`, `IDLER_16T_9`, `GT2_6`, `GT2_9`, `SG90`, `MG90S`, `BUMPONS`, `KEYSTONE_FEET`, `ARDUINO_UNO`, `EIBOTBOARD`, `SKR_MINI_E3_V3`, `MKS_DLC32`, `GATES_2MR`, `HOBBY_LOOPS`, `MIN_GROOVES`, `MIN_GROOVES_PREFERRED`, `BACK_IDLER_OD`, `TOOTH_IDLER_OD`, `FACE_FLANGED`, `FACE_UNFLANGED`, `LONG_SPAN`, `MISALIGN`, `MESH_TEETH`, `MIN_WRAP`, `CLAMP_TEETH_MIN`, `CLAMP_TEETH`, `CLAMP_DEFAULT`, `INSTALL_SLACK`, `VORON_HZ`, `VORON_SPAN`, `ETA`, `SAFETY`, `INERTIA_OPEN`, `INERTIA_CLOSED`, `INERTIA_CLOSE`, `MU_BALL_BUSHING`, `SEAL_DRAG`, `MU_RAIL`, `MU_PRINTED`, `LM8UU_DYNAMIC`, `RACK_SPAN`, `E_STEEL`, `STEEL_DENSITY`, `SAG_LIMIT`, `SERVO_FRACTION`, `PEN_MAX`, `G`; `ITEMS` | `aicad.parts.drive_data` | 2 |
| `NemaSpec.torque` (`MotorTorque` or None); `nema(size, length, torque=None, inertia=None)`; `B695`, `F695` | `aicad.parts.data` | 2 |
| `Pulley(teeth=20, bore=5*mm, belt=6*mm)` ports `bore`, `belt`, `grub_a`, `grub_b`; `Idler(teeth=20, bore=None, belt=6*mm)` ports `bore`, `belt`; `Servo(name="SG90")` ports `tabs`, `shaft`, `base`; `ServoHorn(servo="SG90", style="single")` ports `hub`, `tip`; `Foot(name="SJ5003")` ports `base` (and `screw` on a Keystone foot); `Board(name)` ports `mounting`, `top`, `bottom`; `Nema(size, length, torque=, inertia=)`; each `.spec` | `aicad.parts` | 3 |
| `Placement.axes` (`((ux,uy,uz),(vx,vy,vz),(nx,ny,nz))` or None); `Part.at(x, y, z, turn=, axis=)`; `Placeable.at(..., axis=)`; `axis_frame(axis, source) -> axes`; `Frame.placed(offset, lift, turn, axes=None)` | `aicad.core.placement`, `aicad.core.part`, `aicad.kernel.frames` | 4 |
| `Belt(wraps, *, ends=None, closed=False, width=6*mm, tensioner=None, lockable=True)` (a `Part`) `.wraps .ends .closed .spec .tensioner .lockable .wrap_parts .end_owners .solved_by_owner`; `Wrap(part, sense, spec)`; `WrapSpec(kind, teeth, od, face, flanged, loaded, label)`; `Idler(stack)` (mech); `BeltError` (`bad-belt`) | `aicad.kits.mech.belt` | 5 |
| `Circle2(centre, r, sense)`, `Point2(point, direction)`, `Span2(start, end)`, `Arc2(index, centre, r, start, sweep)`, `Path2(spans, arcs, length, closed)` `.span_dirs()`, `solve(wraps, ends) -> Path2`, `wrap_degrees(path) -> list[float]`, `teeth_in_mesh(arc_deg, teeth) -> int`, `crossing(path) -> tuple | None` | `aicad.kits.mech.belt_path` | 5 |
| `Solved(belt, plane, path, wraps, ends, tooth_side)` `.length .open_length .spans3() .arc_deg(i) .teeth(i)`; `solve_belt(node, belt, moves=None) -> Solved`; `band_shape(solved) -> TopoDS_Shape`; `band_built(belt_built, solved) -> Built`; `band_step(built, child)`; `clamp_frames(node, port) -> (PortFrame, PortFrame)` | `aicad.kernel.belts` | 5 |
| `pair_relation(belt-link) -> ("belt", r, 360/n, None)`; `Train([(belt, pulley, slide)])`; `RigidSweep(..., belts=())` | `aicad.kits.mech.train`, `aicad.checks` | 6 |
| `CheckResult.warns`, `CheckResult.inputs`; `Input(name, value, provenance, source)`; `BeltRule(belt, rule, slide, slack)`; `belt_ok(belt, slide=None, *, slack=None)`; `measure_belt_rule(node, decl) -> CheckResult` | `aicad.checks`, `aicad.kits.mech.belt_checks`, `aicad.kernel.belt_checks` | 7 |
| `hole.belt_clamp(width=6*mm, teeth=8, *, length=None, along="u")` (purpose `"belt_clamp"`, `.teeth .clamp_length .along .belt`); `Segment("rect", ...)`; `belt_clamp_tool(...)`; `is_clamp_tooth(tags_a, tags_b)` | `aicad.hole`, `aicad.kernel.holes` | 7 |
| `mass(part, *more) -> Quantity`, `Part.mass`; `Drives`, `Sag`, `Lifts` declarations; `drives(...)`, `sag(...)`, `lifts(...)`; `torque_text(q)`, `force_text(q)` | `aicad.checks`, `aicad.kits.mech.sizing` | 8 |
| `Rotate(about, degrees)`, `Composed(motions)`, `combine(moveds) -> Moved`; `Swing(part, about, range, *, at=None, carried=(), rides=())` `.to(angle) .moving .rotate(deg)`; `Follower(part, along, rides_on, *, carried=(), stop=None)`; `turns(self, [slide_x, slide_y])`, `turns(self, [swing, follower, ...])` | `aicad.checks`, `aicad.kits.mech.swing`, `aicad.kits.mech.checks` | 9 |
| `hole.belt_clamp(..., teeth_on=None)` and `HoleSpec.teeth_on`; `hole.clamp_pitch_offset(spec)`; `end_exits(node, port, moves=None)`; `MassReader`, `_MASS` (a ContextVar); `measure_drives`, `measure_sag`, `measure_lifts`, `_racking` | `aicad.hole`, `aicad.kernel.belts`, `aicad.checks`, `aicad.kernel.mass`, `aicad.kernel.sizing` | 7, 8 |
| `belts_text()`, `BELTS_URI = "aicad://reference/belts"` | `aicad.kits.mech.help`, `aicad.mcp_server` | 10 |
| codes `bad-belt` (Task 5); `belt-mesh`, `belt-idler`, `belt-face`, `belt-tensioner` (Task 7); `inertia-ratio`, `servo-preload`, `rod-sag` (Task 8) | `aicad.diagnostics` | 5, 7, 8 |

## The numbers (shared by Tasks 2 to 9)

All mm unless named. "Gates" is Gates' *Light Power & Precision Drive Design Manual*, https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf (maker; its 2mm product is PowerGrip GT3 2MGT on 2MR sprockets, and "PowerGrip GT3 belts must run in PowerGrip GT2 sprockets", p. 14). Each value's label is in brackets; sources are in `belt_drive_practice.md`, `plotter_parts_data.md`, `axis_sizing_checks.md` and `bevel_and_pulleys.md` §2.

- **GT2 profile:** pitch 2 [standard]; PD = n·2/π: 16T 10.186, 20T 12.732 [standard; NopSCADlib `pulley_pr`, Misumi p.1340 10.19/12.73]; OD = PD − 0.508: 20T 12.22, 16T 9.68 [maker: Gates 2MR-20S-06 PD 0.501″ OD 0.481″; Misumi p.1340, https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf]; tooth height 0.75 and pitch line 0.254 from the tooth base, so 1.004 over the tips [typical: NopSCADlib `belts.scad` GT2x6, https://github.com/nophead/NopSCADlib/blob/master/vitamins/belts.scad; Misumi's reference 0.75/0.254].
- **GT2 belt:** thickness 1.38 [typical: NopSCADlib], Gates GT3 1.52 noted [maker: Gates Table 15]; EA 16.9kN (6mm), 25.4kN (9mm) [maker: Gates Table 6, 3.8 and 5.7 lb for 0.1%]; mass 11.0 g/m (6mm) [typical: ISC's Gates 240/456/1164-2MGT-06 shipping weights, https://www.isccompanies.com/shop/belts/timing-belts/gt-pitch/gates-240-2mgt-06-powergrip-gt3-9400-1120], 6.7 g/m the conflicting value [derived from Gates' M constant], 9mm 16.5 g/m [assumed: 11.0 scaled by width]; tension per span minimum 9.3N/14.2N (Gates Table 7, 2.1/3.2 lb), general 44.5N/75.6N (Table 8, 10/17 lb) [maker]; rated working tension Ta by grooves (Gates Table 6): 6mm 38 lb (12T) and 39 lb (14T up) = 169.0/173.5N; 9mm 62, 63, 64, 64, 65, 65, 63 lb at 12/14/16/18/20/30/45T [maker]; minimum breaking 556N/845N [maker]; SDP/SI working 26N (6mm), 39N (9mm), "below 300 rpm" [maker, https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf]; open belt sold in 100mm steps [typical: West3D LL-2GT-6].
- **Gates rules:** teeth in mesh floor(arc·n/360); ≥ 6 on a loaded sprocket; ×0.8 at 5, ×0.6 at 4, ×0.4 at 3, "Suggest Redesign" at ≤ 2; wrap ≥ 60deg on a loaded sprocket; idlers exempt (pp. 68, 104) [maker]. Table 9 (p. 68): inside idler ≥ 12 grooves; flat backside idler ≥ 0.50″ (12.7); flat inside idler ≥ 1.00″ (25.4), "noise and belt wear may occur" [maker]. Table 23 (p. 78): face over belt +1.0 flanged, +3.0 unflanged; Table 22 flange height ≥ 1.10, nominal 1.50 [maker]. Long spans ≥ 12 x the small sprocket's diameter: flange both sides (pp. 62–63) [maker]. Misalignment ≤ "1/4" (p. 64), read as ¼deg [maker, unit unread]. Dynamic spring-loaded idlers "never recommended for belt drive applications that reverse rotational direction" (p. 68) [maker]. Table 11 centre-distance tolerance by belt length: ≤ 254 ±0.20; ≤ 381 ±0.23; ≤ 508 ±0.25; ≤ 762 ±0.30; ≤ 1016 ±0.33; ≤ 1270 ±0.38; ≤ 1524 ±0.41 [maker]. Prefer 16–20T in printers [typical].
- **Stock lengths:** Gates 2MR [maker]: 74, 76, 100, 112, 124, 126, 130, 132, 134, 136, 140, 142, 152, 158, 160, 164, 166, 168, 172, 180, 186, 192, 200, 202, 208, 210, 212, 216, 220, 224, 232, 236, 240, 242, 250, 252, 258, 264, 278, 280, 286, 288, 300, 318, 320, 322, 332, 346, 350, 356, 364, 370, 380, 386, 392, 400, 406, 420, 428, 430, 456, 470, 474, 488, 502, 504, 528, 544, 552, 576, 600, 640, 660, 696, 744, 848, 1164, 1700 (the 2MR list of `bevel_and_pulleys.md` §2 plus the LP&P additions of `belt_drive_practice.md` §8); hobby loops [typical: VXB, TinyTronics]: 110, 112, 122, 158, 160, 200, 280, 300, 400, 610, 760, 852, 1220.
- **Clamps:** ≥ 6 teeth (12mm) per end "to obtain full belt strength" [maker: Polytech Design, https://www.polytechdesign.com/clamingp.php]; BRECOflex 5 [maker]; 8–10 for a printed clamp, default 8 [typical: the research's inference]; ridge width 1.0 (half the pitch) [typical: printed clamps]; slot depth width + 0.5 [assumed].
- **Tension by frequency:** Voron A/B 110Hz on a 150mm span, "roughly 2lb" [typical: https://docs.vorondesign.com/tuning/secondary_printer_tuning.html]; Prusa Core One 85–95Hz [typical]; T = 4·μ·L²·f² [standard: a taut string].
- **Tensioner travel:** (2 + T·L/EA + tolerance)/2 plus slack [derived from Gates pp. 66–67]; slack 2mm of idler travel [typical: assumed, aicad's default; Gates says "determined experimentally"].
- **Pulleys** [typical: NopSCADlib `pulleys.scad` https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulleys.scad; Adafruit #1251; face from Misumi]: 20T/6mm hub Ø16 x 5.5, flange Ø16 (16–18) x 1.0, face 7.0, grub M3 3.25 from the hub's end; 16T/6mm hub Ø13 x 5, flange Ø13 (13–14), face 7.0, grub M3 at 3.0; 20T/9mm hub Ø16 x 7, flange Ø16, face 10.0, grub M4 at 3.25; 16T/9mm hub Ø14 x 6.5, flange Ø14, face 10.0, grub M3 at 3.5; bore 5; two grub screws 90deg apart [maker: Misumi p.1340].
- **Idlers** [typical: NopSCADlib; TinyTronics GT2-20 idler https://www.tinytronics.nl/en/mechanics-and-actuators/parts/pulleys/gt2-20-pulley-20-teeth-3mm-axis-with-ball-bearing-1]: 20T/6mm toothed OD 12.22, face 6.5, flange Ø18 x 1.0, bore 3, 4 or 5; 16T/6mm toothed OD 9.75, face 6.5, flange Ø14, bore 3; smooth (20T size) OD 12.0, face 6.5, flange Ø18, bore 3, 4 or 5; smooth (16T size) OD 9.63, face 6.5, flange Ø13, bore 3; 20T/9mm toothed OD 12.22, face 10, flange Ø18, bore 5; 16T/9mm toothed OD 9.75, face 10, flange Ø14, bore 3.
- **Bearings:** F695ZZ 5 x 13 x 4, flange Ø15 [maker: NSK, https://www.oss.nsk.com/f695zzmc5-apn.html], flange 1.0 thick [typical: assumed]; F623 3 x 10 x 4, flange Ø11.5 (D1's NSK data).
- **SG90** [maker: TowerPro, https://www.towerpro.com.tw/product/sg90-7/]: body 22.7 x 12.2, case top 27, shaft top 30.3, tabs 32.3 across, tab underside 17 (15.9–17: MCAD 15.9 [typical: https://raw.githubusercontent.com/openscad/MCAD/master/servos.scad], the 2014 datasheet 16), 9g, 1.8 kgf·cm = 0.177 N·m at 4.8V, 0.1s/60deg, range 0–150deg ("normal servos are operating 0-150 degrees"); tab 2.5 thick, holes Ø2.0 at 27.1, the shaft 5.9 from one end [typical: MCAD]; spline 21T, 4.8 [maker: Pololu via The Pi Hut].
- **MG90S** [maker: TowerPro, https://www.towerpro.com.tw/product/mg90s-3/]: body 22.8 x 12.4, case 28.4, shaft top 32.5, tabs 32.1, tab underside 18.5, 13.4g, 0.177 N·m at 4.8V (0.216 at 6.6V), 0.10s/60deg, range 0–150deg [typical: TowerPro's remark for its normal servos]; tab 2.5, holes Ø2.0 at 27.1 and the shaft 5.9 from one end [typical: assumed, the SG90's]; spline 21T 4.8 [typical].
- **Horn** [typical: assumed, no sourced drawing; TowerPro shows single, double and cross horns in a photo]: arm 12 from the axis to the tip, 4.2 wide, 1.5 thick, hub Ø7 x 4.
- **3M Bumpon** [maker: DigiKey's 3M supplier centre, https://www.digikey.com/en/supplier-centers/3m/bumpon-protective-products-and-rollstock], (family, Ø or side, height): SJ5382 dome 6.4 x 1.9; SJ5302 dome 7.9 x 2.2; SJ5306 dome 9.5 x 3.8; SJ5303 dome 11.2 x 5.1; SJ5312 dome 12.7 x 3.6; SJ5003 dome 11.2 x 5.1; SJ5027 dome 16.0 x 7.9; SJ5017 dome 19.1 x 9.7; SJ5009 dome 22.4 x 10.2; SJ5076 cylinder 8.0 x 2.8; SJ5012 cylinder 12.7 x 3.6; SJ5744 cylinder 19.1 x 4.1; SJ5532 cylinder 47.8 x 16.8; SJ5007 square 10.4 x 2.5; SJ5008 square 12.7 x 3.0; SJ5018 square 12.7 x 5.8; SJ5023 square 20.6 x 7.6; SJ5514 square 20.6 x 13.2; SJ5705 square 32.4 x 6.4 (the clear SJ53xx are domes).
- **Keystone screw-on feet** [maker: Keystone p.138, https://www.keyelco.com/userAssets/file/K75p138.pdf], (A base Ø, B height, C counterbore Ø, D its depth, E hole, screw): 720 12.7, 6.4, 6.4, 4.7, 3.2, #4; 721 15.9, 7.9, 6.4, 4.7, 3.2, #4; 722 18.2, 11.1, 6.4, 5.5, 3.2, #4; 723 23.8, 9.5, 9.5, 5.5, 4.7, #8; 724 17.4, 6.4, 8.7, 3.2, 3.9, #6; 725 22.2, 7.9, 10.3, 4.7, 4.7, #8; 726 27.0, 11.1, 11.9, 5.9, 5.1, #10; 727 14.3, 9.5, 5.5, 4.7, 2.9, #4; 728 19.1, 11.1, 6.7, 6.4, 3.8, #6; 729 23.8, 15.9, 9.1, 8.3, 4.4, #8. Metric screw: #4 → M3, #6 → M3, #8 → M4, #10 → M5 [typical: the research's reading; #10 → M5 assumed].
- **Boards** (length x width x 1.6; holes from the lower-left corner):
  - Arduino Uno: 68.58 x 53.34; Ø3.2 at (13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62) [maker: Arduino A000066, https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf; NopSCADlib agrees]; parts 18 above the board [typical: AZ-Delivery's CNC Shield V3 "68 x 53 x 18mm"].
  - EiBotBoard v2.3: 56.896 square; Ø3.302 at 4.318 from each edge, a 48.26 square [maker: SparkFun's EiBotBoard-v23.brd]; parts 10 [typical: assumed].
  - BTT SKR Mini E3 V3.0: 103.75 x 70.25; holes at (23.39, 67.03), (85.55, 67.23), (5.53, 32.05), (37.34, 29.41), (101.22, 2.56) [maker: BTT size drawing 2022-03-01]; Ø3.2 [typical: assumed, undimensioned]; parts 15 [typical: assumed].
  - MKS DLC32 V2.0: 90 x 70; corner holes on an 82 x 62 rectangle [maker: MKS size drawing]; Ø3.2 [assumed]; parts 20 [typical: makerselectronics "90 x 70 x 20 mm"].
- **NEMA 17 torque** [maker: MOONS MS17 catalogue 2013, https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf], (holding N·m, rated A, Ω, mH, rotor g·cm², pull-out fractions at 0/300/600/900/1200/1800 rpm, 24V): 34mm MS17HD4P4150 0.32, 1.5, 1.7, 2.9, 38, 0.73/0.70/0.59/0.45/0.34/0.24; 40mm MS17HD2P4200 0.48, 2.0, 1.04, 2.2, 57, 0.71/0.69/0.56/0.42/0.31/0.22; 48mm MS17HD6P4200 0.63, 2.0, 1.3, 2.9, 82, 0.75/0.68/0.49/0.35/0.27/0.18. Spreads [typical: MOONS, Trinamic QSH4218, StepperOnline 17HS19-2004S1]: holding 0.26–0.34, 0.35–0.50, 0.49–0.67; rotor 35–38, 54–57, 68–82.
- **Sizing** [maker unless named]: T_M = (T_L + T_a)·S_f, T_L = F·D/(2η), J_L = m·(D/2)², η 0.85–0.95 (0.85 used), S_f 2 (RK series), inertia ratio ≤ 10 open loop, 30 closed loop (Oriental Motor Technical Reference F-3 to F-5, https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf); linear bushing μ 0.001–0.003 (0.003 used) (THK 515-1E, https://tech.thk.com/en/products/pdf/en_b00_015.pdf), LM guides 0.002–0.003 (0.003 used); seal drag 0.3N per bushing [typical: extrapolated from THK LMF13's 0.294N]; printed bushing μ 0.25 [typical: PBC's plain-bearing figure, a placeholder]; LM8UU dynamic rating 265N, static 402N (THK 388E); a one-sided gantry under 1m span [typical: Linear Motion Tips]; plain bushings bind at h/L ≥ 1/(2μ) [derived].
- **Rods:** E 200 GPa steel [typical: Engineering ToolBox]; steel 7.85 g/cm³ (the `steel` material); δ = F·L³/48EI simply supported, F·L³/192EI fixed, self-weight 5qL⁴/384EI and qL⁴/384EI [standard]; limit 0.1 [typical: assumed, a judgement: no published limit; a gravity pen absorbs 0.1–0.2].
- **Servo checks:** usable 0.5 x stall [typical: assumed, vendor blogs not tied to a page]; AxiDraw's pen and holder at most 45g; "rubber bands can dramatically reduce the lifetime of the pen lift motor" [maker: Evil Mad Scientist, https://www.evilmadscientist.com/?p=28109]; g = 9.80665 m/s² [standard].
- **Materials:** `gt2_belt` 1.33 g/cm³ [typical: derived, 11.0 g/m over a 6 x 1.38 section]; `abs` 1.04 (if missing) [typical].

---
### Task 1: Physical units (model: sonnet)

**Files:**
- Modify: `src/aicad/core/units.py` (the whole module: the dimension table, `_exps`, `_of_exps`, `Quantity`'s arithmetic, `to`, the unit constants, `require`'s examples), `src/aicad/__init__.py:37` (the units entry of `_LAZY` and `__all__` :43-50: `g`, `kg`, `s`, `N`, `m`, `rpm`, `Hz`), `src/aicad/replies.py:34` (`_SYMBOL`: the new ASCII units).
- Create: `tests/core/test_g2b_units.py`.

**Interfaces:**
- *Consumes:* nothing new.
- *Produces:* `Quantity(value, dim)` with `dim` a name in `_DIMS` or a compound `"L{a} M{b} T{c} A{d}"`; `_DIMS[name] = (exponents, scale, symbol, ascii unit)`; `_UNIT` and `_SYMBOL` (name -> ASCII unit, symbol: `kernel/cards.py:38` imports `_UNIT`); `Quantity.to(unit) -> float`; constants `g`, `kg`, `s`, `N`, `m`, `rpm`, `Hz` (and `mm`, `cm`, `inch`, `deg`, `mm2`, `mm3` as before); `require(value, dim, what, source)` naming an example for every named dimension.

- [ ] **Step 1: Write the failing tests.** `tests/core/test_g2b_units.py`:

```python
"""Physical units (G2b Task 1, spec §3, §9.1): mass, time and their products beside lengths and angles; each named
dimension keeps its own unit, so every old quantity, message and key reads as before."""
import pytest

import aicad
from aicad import N, deg, g, kg, m, mm, mm2, mm3, rpm, s
from aicad.core.units import Hz, Quantity, UnitError, require


def test_the_spec_numbers():
    """Spec §9.1: 0.4*N*m / (6.37*mm) is about 62.8N, and 1.2*kg * 2000*mm/s**2 is 2.4N."""
    pull = 0.4 * N * m / (6.37 * mm)
    assert pull.dim == "force" and pull.value == pytest.approx(62.794, abs=1e-3) and str(pull).endswith("N")
    assert 1.2 * kg * 2000 * mm / s ** 2 == 2.4 * N


def test_named_dimensions_keep_their_own_unit():
    torque = 0.4 * N * m
    assert (torque.dim, torque.value, str(torque)) == ("torque", pytest.approx(0.4), "0.4N·m")
    assert torque.to_plain() == {"value": pytest.approx(0.4), "unit": "N*m"}
    assert (55 * N * mm).to(N * m) == pytest.approx(0.055)
    assert (200 * mm / s).dim == "speed" and str(2000 * mm / s ** 2) == "2000mm/s²"
    assert (1.2 * kg).dim == "mass" and (1.2 * kg).value == pytest.approx(1200)  # masses stay in grams
    assert (300 * rpm).dim == "angular speed" and (360 * deg) / (60 * s) == 1 * rpm
    assert (110 * Hz).dim == "frequency" and str(80 * N / mm) == "80N/mm"


def test_inertia_and_its_ratio():
    """The probe's gantry: 1.2kg on a 20T pulley (r 6.365mm) reflects 486g·cm², about 9 times a 54g·cm² rotor."""
    j = 1.2 * kg * (6.365 * mm) ** 2
    assert j.dim == "inertia" and j.to(g * (10 * mm) ** 2) == pytest.approx(486.16, abs=0.01)
    assert j / (54 * g * (10 * mm) ** 2) == pytest.approx(9.0, abs=0.01)


def test_a_belt_section_times_its_density_is_a_mass_per_metre():
    per_m = (1.38 * mm * 6 * mm) * (1.33 * g / (10 * mm) ** 3)
    assert per_m.dim == "linear density" and per_m.to(g / m) == pytest.approx(11.01, abs=0.01)


def test_a_product_with_no_name_is_a_compound():
    q = (3 * mm2) * (5 * N)
    assert q.dim == "L3 M1 T-2 A0" and str(q) == "1.5e+07g·mm³/s²" and q.to_plain()["unit"] == "g*mm3/s2"
    assert q / (3 * mm2) == 5 * N  # and back to a name
    assert Quantity(q.value, q.dim) == q  # a cache key (["quantity", value, dim]) rebuilds it


def test_old_dimensions_and_messages_are_unchanged():
    assert (3 * mm) * (4 * mm) == 12 * mm2 and str(12 * mm2) == "12mm²" and (24 * mm3) / (2 * mm) == 12 * mm2
    assert Quantity(1.24, "density").to_plain() == {"value": 1.24, "unit": "g/cm3"}
    with pytest.raises(UnitError, match=r"cannot multiply 3mm by 2deg \(only by plain numbers\)$"):
        (3 * mm) * (2 * deg)
    with pytest.raises(UnitError, match=r"2mm / 4mm² is a length⁻¹"):
        (2 * mm) / (4 * mm2)
    with pytest.raises(UnitError, match=r"cannot raise 30deg to a power"):
        (30 * deg) ** 2
    with pytest.raises(UnitError, match="cannot add 2N"):
        2 * N + 3 * mm


def test_a_mismatch_is_still_unit_mismatch_naming_an_example():
    with pytest.raises(UnitError) as exc:
        require(3 * mm, "torque", "drives torque")
    assert exc.value.code == "unit-mismatch" and "like 0.4*N*m, got 3mm" in exc.value.message
    with pytest.raises(UnitError, match=r"expected an acceleration like 2000\*mm/s\*\*2"):
        require(2, "acceleration", "accel")


def test_exported():
    assert {"g", "kg", "s", "N", "m", "rpm", "Hz"} <= set(aicad.__all__)
    assert aicad.kg == 1000 * aicad.g and aicad.m == 1000 * aicad.mm
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/core/test_g2b_units.py -q` gives `ImportError: cannot import name 'N' from 'aicad'`.

- [ ] **Step 3: The module.** Replace `src/aicad/core/units.py` with this (measured while planning: it passes every existing unit test, Measured 3):

```python
"""Unit-carrying quantities. Lengths are stored in millimetres, angles in
degrees, areas in mm², volumes in mm³ and masses in grams; a material density is in g/cm³ (the
profile's `density`, which `measure`'s `mass()` uses). Bare numbers are
never silently treated as lengths: `40` is an error where a length is
expected, `40*mm` is not. A stress is in MPa (N/mm²) and a force in newtons
(M2e Task 9: a spec card's design values, `timber`'s bending stress and
`wood_screws`' withdrawal load).

Lengths multiply into areas (`mm2`) and volumes (`mm3`), divide back, and take whole powers up to a volume;
`sqrt` and `hypot` give lengths (L1).

G2b (spec §3): a dimension is an exponent vector over length, mass and time (base units mm, g and s), with angle
kept apart: `g` and `kg`, `s`, `N` (kg·m/s²), `N*m` (a torque), `mm/s` and `mm/s**2`, `rpm`. Each named dimension
keeps its value in its own unit (a force in N, a torque in N·m, a density in g/cm³), so `str()`, `to_plain()` and
every message read as before; arithmetic goes through the base units (N = 1e6 g·mm/s²) and a result whose exponents
have a name takes it: `0.4*N*m / (6.37*mm)` is 62.8N, `1.2*kg * 2000*mm/s**2` is 2.4N. A product with no name is
kept as a compound (`g·mm⁴/s²`), except a pure length, whose powers stay 1 to 3 (L1's refusal), and an angle, which
divides by a time (`rpm`) and otherwise multiplies and divides by plain numbers only, as before.

Arithmetic errors are aicad errors or Python's own: dividing by zero (a
number or a zero Quantity) raises `UnitError` with code `bad-arithmetic`;
an operand that is not a number or Quantity makes the operator return
`NotImplemented`, so Python raises its own `TypeError` in the caller's frame."""
import re
from dataclasses import dataclass
from numbers import Real

from aicad.errors import AicadError, caller_source


class UnitError(AicadError, TypeError):
    """A value with the wrong dimension (`unit-mismatch`), a size that must
    be positive but is not (`invalid-size`), or a division by zero
    (`bad-arithmetic`)."""

    code = "unit-mismatch"


# name -> (exponents (length, mass, time, angle), scale: one of this unit in base units mm, g, s, deg; symbol; the
# ASCII unit of `to_plain()`)
_DIMS = {
    "length": ((1, 0, 0, 0), 1.0, "mm", "mm"),
    "area": ((2, 0, 0, 0), 1.0, "mm²", "mm2"),
    "volume": ((3, 0, 0, 0), 1.0, "mm³", "mm3"),
    "angle": ((0, 0, 0, 1), 1.0, "deg", "deg"),
    "mass": ((0, 1, 0, 0), 1.0, "g", "g"),
    "density": ((-3, 1, 0, 0), 1e-3, "g/cm³", "g/cm3"),       # g/cm³ = 1e-3 g/mm³
    "stress": ((-1, 1, -2, 0), 1e6, "MPa", "MPa"),           # N/mm²
    "force": ((1, 1, -2, 0), 1e6, "N", "N"),                 # 1 N = 1e6 g·mm/s²
    "time": ((0, 0, 1, 0), 1.0, "s", "s"),
    "speed": ((1, 0, -1, 0), 1.0, "mm/s", "mm/s"),
    "acceleration": ((1, 0, -2, 0), 1.0, "mm/s²", "mm/s2"),
    "torque": ((2, 1, -2, 0), 1e9, "N·m", "N*m"),            # 1 N·m = 1e9 g·mm²/s²
    "inertia": ((2, 1, 0, 0), 100.0, "g·cm²", "g*cm2"),      # a rotor's, as datasheets give it
    "stiffness": ((0, 1, -2, 0), 1e6, "N/mm", "N/mm"),
    "linear density": ((-1, 1, 0, 0), 1e-3, "g/m", "g/m"),  # a belt's mass per metre
    "frequency": ((0, 0, -1, 0), 1.0, "Hz", "Hz"),
    "angular speed": ((0, 0, -1, 1), 6.0, "rpm", "rpm"),     # 1 rpm = 360deg / 60s = 6 deg/s
}
_NAMED = {exps: name for name, (exps, *_) in _DIMS.items()}
# each named dimension's symbol and ASCII unit (kept for `kernel.cards` and `replies`, which read them)
_SYMBOL = {name: d[2] for name, d in _DIMS.items()}
_UNIT = {name: d[3] for name, d in _DIMS.items()}
_COMPOUND = re.compile(r"L(-?\d+) M(-?\d+) T(-?\d+) A(-?\d+)")
_BASE = (("g", 1), ("mm", 0), ("s", 2), ("deg", 3))  # a compound's units, in this order
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_HAS = ("aicad has lengths (mm), areas (mm2) and volumes (mm3); keep the power at 3 or less, or divide first "
        "(a plain number divided by a length is not a length)")


def _exps(dim: str) -> tuple[int, int, int, int]:
    """A dimension's exponents (length, mass, time, angle): a named one's, or a compound's from its name."""
    named = _DIMS.get(dim)
    if named is not None:
        return named[0]
    m_ = _COMPOUND.fullmatch(dim)
    if m_ is None:
        raise UnitError(f"unknown dimension {dim!r}")
    return tuple(int(x) for x in m_.groups())


def _scale(dim: str) -> float:
    named = _DIMS.get(dim)
    return 1.0 if named is None else named[1]


def _symbol(dim: str, ascii_: bool = False) -> str:
    """A dimension's unit: a named one's (`N·m`), else its base units (`g·mm⁴/s²`; ASCII `g*mm4/s2`)."""
    named = _DIMS.get(dim)
    if named is not None:
        return named[3] if ascii_ else named[2]
    exps = _exps(dim)
    power = (lambda n: str(n)) if ascii_ else (lambda n: str(n).translate(_SUPERSCRIPT))
    dot = "*" if ascii_ else "·"
    top = [u + (power(exps[i]) if exps[i] != 1 else "") for u, i in _BASE if exps[i] > 0]
    bottom = [u + (power(-exps[i]) if exps[i] != -1 else "") for u, i in _BASE if exps[i] < 0]
    return (dot.join(top) or "1") + ("/" + dot.join(bottom) if bottom else "")


def _of_exps(base_value: float, exps: tuple, computed: str) -> "Quantity | float":
    """`base_value` (base units) as the quantity of dimension `exps`: a plain number when dimensionless; a pure length
    only as a length, an area or a volume (else `unit-mismatch` naming what was `computed`: `3mm² * 4mm² is a
    length⁴`); a named dimension in its own unit; any other a compound."""
    if exps == (0, 0, 0, 0):
        return base_value
    if exps[1:] == (0, 0, 0) and exps[0] not in (1, 2, 3):
        raise UnitError(f"{computed} is a length{str(exps[0]).translate(_SUPERSCRIPT)}; {_HAS}")
    name = _NAMED.get(exps)
    if name is not None:
        return Quantity(base_value / _DIMS[name][1], name)
    return Quantity(base_value, "L{} M{} T{} A{}".format(*exps))


def _angled(a: tuple, b: tuple) -> bool:
    """Whether two dimensions may not combine (angle kept apart): one has an angle and either has a length or a mass
    (an angle divides by a time only: `rpm`)."""
    return (a[3] != 0 or b[3] != 0) and any(x[i] != 0 for x in (a, b) for i in (0, 1))


@dataclass(frozen=True)
class Quantity:
    """`str()` reads `3mm`, `1000mm³`, `12.5g`, `2.4N`, `0.4N·m`; `to_plain()` gives the
    structured form `{"value": 3.0, "unit": "mm"}` (units `mm`, `deg`,
    `mm2`, `mm3`, `g`, `g/cm3` for a density, `MPa` for a stress, `N` for a
    force, `N*m`, `s`, `mm/s`, `mm/s2`, `rpm`, `g*cm2`, `N/mm`, `g/m`, `Hz`, or a compound's base units)."""

    value: float
    dim: str  # a name in `_DIMS` ("length", "force", "torque", ...) or a compound "L4 M1 T-2 A0"

    def _same(self, other: object, op: str) -> "Quantity":
        if not isinstance(other, Quantity) or other.dim != self.dim:
            raise UnitError(f"cannot {op} {self} and {value_text(other)}")
        return other

    def __add__(self, other):
        return Quantity(self.value + self._same(other, "add").value, self.dim)

    def __sub__(self, other):
        return Quantity(self.value - self._same(other, "subtract").value, self.dim)

    def __radd__(self, other):
        # `3 + 2*mm` must raise UnitError, not Python's generic TypeError.
        # Summing quantities needs an explicit start: sum(widths, 0 * mm).
        return Quantity(self._same(other, "add").value + self.value, self.dim)

    def __rsub__(self, other):
        return Quantity(self._same(other, "subtract").value - self.value, self.dim)

    def __neg__(self):
        return Quantity(-self.value, self.dim)

    def __abs__(self):
        # `abs(a - b) <= 0.2 * mm` in a check()
        return Quantity(abs(self.value), self.dim)

    def __mul__(self, k):
        if isinstance(k, Quantity):
            a, b = _exps(self.dim), _exps(k.dim)
            if _angled(a, b):
                raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
            exps = tuple(x + y for x, y in zip(a, b))
            return _of_exps(self.value * _scale(self.dim) * k.value * _scale(k.dim), exps, f"{self} * {k}")
        if not _number(k):
            return NotImplemented
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            if k.dim == self.dim:  # like over like: a plain number (as length / length always was)
                if k.value == 0:
                    raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
                return self.value / k.value
            a, b = _exps(self.dim), _exps(k.dim)
            if _angled(a, b):
                self._same(k, "divide")  # today's message: "cannot divide 30deg and 3mm"
            if k.value == 0:
                raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
            exps = tuple(x - y for x, y in zip(a, b))
            return _of_exps(self.value * _scale(self.dim) / (k.value * _scale(k.dim)), exps, f"{self} / {k}")
        if not _number(k):
            return NotImplemented
        if k == 0:
            raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
        return Quantity(self.value / k, self.dim)

    def __pow__(self, n):
        if not _number(n):
            return NotImplemented
        exps = _exps(self.dim)
        if exps[3] != 0:
            raise UnitError(f"cannot raise {self} to a power (only lengths, areas and volumes)")
        if n != n or n in (float("inf"), float("-inf")) or n != int(n):
            raise UnitError(f"cannot raise {self} to {n:g}: only whole powers; use sqrt() for a square root")
        computed, new = f"{self} ** {int(n)}", tuple(e * int(n) for e in exps)
        if new[1:] == (0, 0, 0) and new[0] not in (0, 1, 2, 3):  # refuse before computing: 0 ** -1, 2 ** 5000
            _of_exps(0.0, new, computed)
        try:
            return _of_exps(float(self.value * _scale(self.dim)) ** int(n), new, computed)
        except (OverflowError, ZeroDivisionError):
            raise UnitError(f"{computed} is too large to represent", code="bad-arithmetic") from None

    def __lt__(self, other):
        return self.value < self._same(other, "compare").value

    def __le__(self, other):
        return self.value <= self._same(other, "compare").value

    def __gt__(self, other):
        return self.value > self._same(other, "compare").value

    def __ge__(self, other):
        return self.value >= self._same(other, "compare").value

    def __str__(self) -> str:
        return f"{self.value:g}{_symbol(self.dim)}"

    def to_plain(self) -> dict:
        return {"value": float(self.value), "unit": _symbol(self.dim, ascii_=True)}

    def to(self, unit: "Quantity") -> float:
        """This quantity as a number of `unit`s (G2b): `(55 * N * mm).to(N * m)` is 0.055; `unit` of the same
        dimension, else `unit-mismatch`."""
        if not isinstance(unit, Quantity) or _exps(unit.dim) != _exps(self.dim):
            raise UnitError(f"cannot express {self} in {value_text(unit)}")
        return self.value * _scale(self.dim) / (unit.value * _scale(unit.dim))
```

  Keep `number_text`, `value_text`, `OPS`, `Bound`, `_number`, `Length`, `Angle`, `to_mm`, `positive`, `sqrt`, `hypot` exactly as they are. The constants become:

```python
mm = Quantity(1.0, "length")
cm = 10 * mm
m = 1000 * mm  # G2b: for N*m
inch = 25.4 * mm
deg = Quantity(1.0, "angle")
mm3 = Quantity(1.0, "volume")  # M6a: an overlap volume, no_interference(allow=8*mm3)
mm2 = Quantity(1.0, "area")  # L1: an area, (3*mm) * (4*mm) == 12*mm2
g = Quantity(1.0, "mass")  # G2b
kg = 1000 * g
s = Quantity(1.0, "time")
N = Quantity(1.0, "force")
rpm = Quantity(1.0, "angular speed")
Hz = Quantity(1.0, "frequency")
```

  and `require` names an example for every named dimension:

```python
_EXAMPLE = {"length": "40*mm", "area": "9*mm2", "volume": "8*mm3", "angle": "30*deg", "mass": "1.2*kg",
            "time": "0.5*s", "force": "10*N", "torque": "0.4*N*m", "speed": "200*mm/s",
            "acceleration": "2000*mm/s**2", "angular speed": "300*rpm", "inertia": "54*g*cm**2",
            "stiffness": "80*N/mm", "linear density": "11*g/m", "frequency": "110*Hz", "density": "1.27*g/cm**3",
            "stress": "50*N/mm**2"}


def require(value: object, dim: str, what: str, source: str | None = None) -> Quantity:
    """Return `value` if it is a Quantity of `dim`, else raise UnitError.
    `source` is the user's `file.py:LINE` the value came from, if known."""
    if not isinstance(value, Quantity) or value.dim != dim:
        example = _EXAMPLE.get(dim, "30*deg")
        shown = str(value) if isinstance(value, Quantity) else repr(value)
        article = "an" if dim[0] in "aeiou" else "a"
        raise UnitError(f"{what}: expected {article} {dim} like {example}, got {shown}", source=source)
    return value
```

- [ ] **Step 4: Exports and replies.** In `src/aicad/__init__.py`, the units entry of `_LAZY` (:37) becomes `("Angle", "Hz", "Length", "N", "cm", "deg", "g", "hypot", "inch", "kg", "m", "mm", "mm2", "mm3", "rpm", "s", "sqrt")`, and `__all__` gains `"Hz"`, `"N"`, `"g"`, `"kg"`, `"m"`, `"rpm"`, `"s"` (sorted into the list as it is). In `src/aicad/replies.py:34`:

```python
_SYMBOL = {"mm2": "mm²", "mm3": "mm³", "g/cm3": "g/cm³", "N*m": "N·m", "mm/s2": "mm/s²", "g*cm2": "g·cm²"}
```

- [ ] **Step 5: Run the new and the pinning tests:** `uv run pytest tests/core/test_g2b_units.py tests/core/test_units.py tests/layout/test_units.py tests/core/test_m2c_hints.py tests/test_schema.py tests/test_message_values.py tests/cards tests/test_cache.py -q`. Expected: all pass (none of the existing ones is edited).

- [ ] **Step 6: Commit:**

```bash
git add src/aicad/core/units.py src/aicad/__init__.py src/aicad/replies.py tests/core/test_g2b_units.py
git commit -m "G2b Task 1: physical units (mass, time, force, torque, speed, acceleration, inertia, rpm) as an exponent vector, every old quantity and message unchanged

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 2: The drive's bought-in data, NEMA torque, the catalog (model: sonnet)

**Files:**
- Create: `src/aicad/parts/drive_data.py`, `tests/parts/test_drive_data.py`, `tests/parts/test_drive_catalog.py`.
- Modify (tests): `tests/test_catalog.py:323` (`test_lookup_bearing_finds_the_catalogs_608_first_then_the_bought_in_bearings`: its list gains `"695", "F695"` at the end, after `"KP08"`: the two new bought-in bearings, listed after D1's).
- Modify: `src/aicad/parts/data.py` (`_BoughtIn.import_name` :149-152 reads the item's own module; `NemaSpec` :180-214 gains `torque`; `nema()` :245-251 and `_nema()` :257-278 take `torque=`, `inertia=`; after `SHIELDED_BALL_BEARINGS` :307 the 695 and F695; `ITEMS` :495 gains `B695`, `F695`; `__all__`), `src/aicad/parts/__init__.py` (`from aicad.parts.drive_data import *`, its names in `__all__`), `src/aicad/catalog/__init__.py:584-589` (`all_items()` reads `drive_data.ITEMS` too), `src/aicad/replies.py:466-486` (the "your own:" lines for `pulley`, `idler`, `belt`, `servo`, `horn`, `foot`, `board`), `src/aicad/process.py:70-91` (`MATERIALS`: `gt2_belt` 1.33, `rubber` 1.10).

**Interfaces:**
- *Consumes:* `aicad.parts.data` (`PartError`, `_BoughtIn`, `_refuse`, `_s`, `_sizes`), `aicad.cards._core` (`Source`, `Sourced`, `sourced`), `aicad.catalog` (`M2`, `M3`, `M4`, `M5`, `Bolt`), Task 1's units.
- *Produces:* every name in "Names used in every task" for Task 2; `Factor(value: float, source: Source)` (a sourced dimensionless number); `MotorTorque(holding, rotor, current, resistance, inductance, pullout, source)` with `.pullout_at(rpm_value) -> float | None` and `.available(speed) -> Quantity | None` (torque at an angular speed); `NemaSpec.torque`; `nema(size=17, length=None, torque=None, inertia=None)`.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_drive_data.py`:

```python
"""The drive's bought-in data (G2b Task 2, spec §1, §9.1): GT2 pulleys, idlers and belt, the Gates rules, servos,
feet, boards, NEMA 17 torque; every value sourced or labelled; unknown sizes are bad-part naming what exists."""
import pytest

from aicad import N, deg, g, kg, m, mm, rpm, s
from aicad.cards import Sourced
from aicad.parts import data, drive_data as dd
from aicad.parts.data import PartError


def test_gt2_pulleys_are_the_profile_and_misumi():
    """Spec §9.1: 20T PD 12.73 and OD 12.22."""
    p = dd.pulley(20)
    assert p is dd.PULLEY_20T and p.pd.value == pytest.approx(12.732, abs=1e-3) and p.od == 12.22 * mm
    assert p.pd.source.kind == "standard" and p.od.source.kind == "maker" and "Misumi" in p.od.source.title
    assert (p.face, p.flange_t, p.bore, p.grub.name) == (7 * mm, 1 * mm, 5 * mm, "M3")
    assert dd.pulley(16).od == 9.68 * mm and dd.pulley(20, belt=9 * mm).grub.name == "M4"
    assert p.length == p.hub_l + 2 * p.flange_t + p.face and p.flange_d.tolerance == (16 * mm, 18 * mm)
    assert p.part == "Pulley(20, bore=5*mm, belt=6*mm)"


def test_idlers_are_nopscadlibs():
    i = dd.idler(20)
    assert i.toothed and i.od == 12.22 * mm and i.face == 6.5 * mm and i.flange_d == 18 * mm and i.bore == 3 * mm
    smooth = dd.idler(None)
    assert not smooth.toothed and smooth.od == 12.0 * mm and dd.idler(20, bore=5 * mm).bore == 5 * mm
    assert dd.idler(20, belt=9 * mm).face == 10 * mm and i.typical


def test_the_gt2_belt():
    """Spec §9.1: the 6mm belt's EA 16.9kN (Gates Table 6)."""
    b = dd.gt2_belt(6 * mm)
    assert b.ea.value == pytest.approx(16903, abs=1) and b.ea.dim == "force" and "Table 6" in b.ea.source.where
    assert (b.pitch, b.thickness, b.tooth_h, b.pitch_offset) == (2 * mm, 1.38 * mm, 0.75 * mm, 0.254 * mm)
    assert b.pitch_height.value == pytest.approx(1.004)
    assert b.mass_per_m.to(g / m) == pytest.approx(11.0) and b.mass_per_m_alt.to(g / m) == pytest.approx(6.7)
    assert (round(b.t_min.value, 1), round(b.t_general.value, 1)) == (9.3, 44.5)
    assert round(b.rated_for(20).value, 1) == 173.5 and round(b.rated_for(12).value, 1) == 169.0
    nine = dd.gt2_belt(9 * mm)
    assert round(nine.t_general.value, 1) == 75.6 and nine.ea.value == pytest.approx(25355, abs=1)


def test_the_gates_rules():
    """Spec §9.1: Gates teeth in mesh, the smooth idler minimums 12.7 and 25.4."""
    assert (dd.BACK_IDLER_OD, dd.TOOTH_IDLER_OD) == (12.7 * mm, 25.4 * mm)
    assert [dd.teeth_factor(n) for n in (7, 6, 5, 4, 3, 2)] == [1.0, 1.0, 0.8, 0.6, 0.4, 0.0]
    assert dd.MIN_GROOVES == 12 and dd.MESH_TEETH == 6 and dd.MIN_WRAP == 60 * deg
    assert (dd.FACE_FLANGED, dd.FACE_UNFLANGED, dd.MISALIGN) == (1.0 * mm, 3.0 * mm, 0.25 * deg)
    assert dd.cd_tolerance(856 * mm) == 0.33 * mm and dd.cd_tolerance(240 * mm) == 0.20 * mm
    assert 240 in dd.stock_lengths(6 * mm) and 852 in dd.stock_lengths(6 * mm) and 852 not in dd.GATES_2MR
    assert dd.CLAMP_TEETH_MIN == 6 and dd.CLAMP_TEETH == 8 and dd.INSTALL_SLACK.typical


def test_the_sg90():
    """Spec §9.1: SG90 27.1 hole spacing, 0.177N·m."""
    sv = dd.servo("SG90")
    assert sv.hole_pitch == 27.1 * mm and sv.stall.to(N * m) == pytest.approx(0.177) and sv.stall.dim == "torque"
    assert (sv.body_l, sv.body_w, sv.tabs_l, sv.mass) == (22.7 * mm, 12.2 * mm, 32.3 * mm, 9 * g)
    assert sv.tab_under.tolerance == (15.9 * mm, 17 * mm) and (sv.range_lo, sv.range_hi) == (0 * deg, 150 * deg)
    assert dd.servo("MG90S").mass == 13.4 * g and dd.servo("MG90S").hole_pitch.typical
    assert dd.horn("single").arm.source.note.startswith("assumed")


def test_feet_and_boards():
    assert (dd.foot("SJ5027").d, dd.foot("SJ5027").h) == (16 * mm, 7.9 * mm)
    k = dd.foot("720")
    assert (k.d, k.h, k.hole_d, k.screw.name) == (12.7 * mm, 6.4 * mm, 3.2 * mm, "M3")
    ebb = dd.board("eibotboard")
    assert ebb.length.value == pytest.approx(56.896)
    pattern = ebb.pattern()
    assert [round(u.value, 3) for u, _ in pattern] == [-24.13, 24.13, -24.13, 24.13]
    uno = dd.board("arduino_uno")
    assert (uno.length, uno.width, uno.hole_d) == (68.58 * mm, 53.34 * mm, 3.2 * mm) and len(uno.holes) == 4
    assert dd.board("skr_mini_e3_v3").hole_d.typical and dd.board("mks_dlc32").length == 90 * mm


def test_nema_17_torque():
    """Spec §9.1: the NEMA 17-40 pull-out fraction at 600rpm, within the table's range."""
    t = data.nema(17).torque
    assert t.holding.to(N * m) == pytest.approx(0.48) and t.rotor.to(g * (10 * mm) ** 2) == pytest.approx(57)
    assert t.pullout_at(600) == pytest.approx(0.56) and t.pullout_at(450) == pytest.approx((0.69 + 0.56) / 2)
    assert t.available(300 * rpm).to(N * m) == pytest.approx(0.48 * 0.69)
    assert t.pullout_at(2000) is None and t.holding.tolerance == (0.35 * N * m, 0.50 * N * m)
    assert data.nema(17, 48 * mm).torque.rotor.to(g * (10 * mm) ** 2) == pytest.approx(82)
    assert data.nema(23).torque is None and data.nema(17, 20 * mm).torque is None
    own = data.nema(17, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2)
    assert own.torque.holding == 0.45 * N * m and own.torque.pullout == data.nema(17).torque.pullout
    assert not isinstance(own.torque.holding, Sourced)  # a datasheet value the user gives: declared


def test_695_bearings_have_no_shoulders():
    assert (data.F695.bore, data.F695.od, data.F695.width, data.F695.flange_d) == (5 * mm, 13 * mm, 4 * mm, 15 * mm)
    assert data.F695.shaft_shoulder is None and data.ball_bearing("F695") is data.F695


@pytest.mark.parametrize("call, words", [
    (lambda: dd.pulley(24), "16T and 20T"),
    (lambda: dd.pulley(20, bore=8 * mm), "8mm bores start at 24-28T"),
    (lambda: dd.idler(None, belt=9 * mm), "no smooth idler for a 9mm belt"),
    (lambda: dd.idler(16, bore=5 * mm), "3mm"),
    (lambda: dd.gt2_belt(10 * mm), "6 and 9mm"),
    (lambda: dd.servo("MG996R"), "SG90, MG90S"),
    (lambda: dd.horn("disc"), "single, double, cross"),
    (lambda: dd.foot("SJ9999"), "SJ5003"),
    (lambda: dd.board("rpi4"), "arduino_uno, eibotboard, skr_mini_e3_v3, mks_dlc32"),
])
def test_an_unknown_size_is_bad_part(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert exc.value.code == "bad-part" and words in exc.value.message, exc.value.message


def test_every_drive_item_is_sourced():
    for item in dd.ITEMS:
        values = item.values()
        assert values, item
        for name, value in values.items():
            assert isinstance(value, Sourced), (item, name)
            assert value.source.url or value.source.kind == "typical", (item, name)
    for name in ("SEAL_DRAG", "LM8UU_DYNAMIC", "SAG_LIMIT", "E_STEEL", "PEN_MAX", "G"):
        assert isinstance(getattr(dd, name), Sourced), name
    for name in ("ETA", "SAFETY", "INERTIA_OPEN", "MU_BALL_BUSHING", "MU_PRINTED", "SERVO_FRACTION"):
        factor = getattr(dd, name)
        assert isinstance(factor, dd.Factor) and factor.source.title, name
    assert dd.SERVO_FRACTION.source.note.startswith("assumed") and dd.SEAL_DRAG.typical
```

`tests/parts/test_drive_catalog.py`:

```python
"""The catalog finds the drive's parts (G2b Task 2, spec §1, §9.3) and says how to place each."""
import pytest

from aicad.catalog import lookup
from aicad.cli import main
from aicad.process import MATERIALS


@pytest.mark.parametrize("query, name", [("gt2", "GT2_20T_6"), ("pulley", "GT2_20T_6"), ("idler", "GT2_IDLER_20T_6"),
                                         ("belt", "GT2_6"), ("servo", "SG90"), ("sg90", "SG90"), ("mg90s", "MG90S"),
                                         ("foot", "SJ5003"), ("bumper", "SJ5027"), ("board", "eibotboard"),
                                         ("arduino", "arduino_uno"), ("ebb", "eibotboard"), ("f695", "F695")])
def test_the_probes_queries_find_the_part(query, name):
    assert name in [item.name for item in lookup(query)], [item.name for item in lookup(query)]


def test_aicad_catalog_gt2_and_sg90(capsys):
    """Spec §9.3: `aicad catalog gt2` and `sg90` find the parts, with "place it:" lines."""
    assert main(["catalog", "gt2"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("pulley GT2_20T_6"))
    assert "(from aicad.parts import PULLEY_20T)" in line and "place it: Pulley(20, bore=5*mm, belt=6*mm)" in line
    assert "your own: Pulley(spec=PulleySpec(" in out
    assert main(["catalog", "sg90"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("servo SG90"))
    assert 'place it: Servo("SG90")' in line and "hole_pitch=27.1mm" in line and "TowerPro" in line


def test_the_new_materials():
    assert MATERIALS["gt2_belt"] == 1.33 and MATERIALS["rubber"] == 1.10
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/parts/test_drive_data.py tests/parts/test_drive_catalog.py -q` gives `ImportError: cannot import name 'drive_data' from 'aicad.parts'`.

- [ ] **Step 3: `data.py`.**
  - `_BoughtIn.import_name` reads the module of the item's own class, so an item of `drive_data` names itself:

```python
    @property
    def import_name(self) -> str | None:
        """The name `from aicad.parts import ...` takes for this very item, or None (looked up in the module that
        defines its class: `data` or `drive_data`)."""
        import sys

        module = sys.modules.get(type(self).__module__)
        found = vars(module) if module is not None else globals()
        return next((k for k, v in found.items() if v is self and k.isupper()), None)
```

  - `NemaSpec` gains, after `source`, `torque: object = None` (a `drive_data.MotorTorque` or None; in its docstring: "its `torque`: holding torque, rotor inertia and the pull-out fractions, NEMA 17 at 34, 40 and 48mm only (G2b)"), and `extra()` adds `"holding": f"{self.torque.holding}"` when it has one.
  - `_nema()` sets `torque=motor_torque(n, chosen)` on every spec it makes (a lazy `from aicad.parts.drive_data import motor_torque` inside it: `data.py` makes its NEMA constants last, after `_BoughtIn` and `_refuse`, so `drive_data`'s own `from aicad.parts.data import _BoughtIn, _refuse` finds them while `data.py` is still loading; the constants `NEMA17` etc. so carry their torque). `nema(size=17, length=None, torque=None, inertia=None)`: with neither given, as today (the constant at the default length); with either, `dataclasses.replace(spec, torque=_torque(spec, torque, inertia))`, never the constant, where

```python
def _torque(spec, torque, inertia):
    """The motor's torque data (G2b): NEMA 17's table by length, the user's datasheet values replacing it."""
    from aicad.parts.drive_data import MotorTorque

    table = spec.torque
    source = caller_source()
    holding = require(torque, "torque", "Nema torque", source) if torque is not None else (
        table.holding if table is not None else None)
    rotor = require(inertia, "inertia", "Nema inertia", source) if inertia is not None else (
        table.rotor if table is not None else None)
    if holding is None or rotor is None:
        _refuse(f"Nema({spec.size}) torque data", f"{spec.length}", "torque data for NEMA 17 at 34, 40 and 48mm",
                "give both: Nema(23, torque=1.26*N*m, inertia=300*g*cm**2) from your motor's datasheet")
    return MotorTorque(holding, rotor, None, None, None, table.pullout if table is not None else None,
                       table.source if table is not None else None)
```

  and `nema()` returns the module constant only when no torque or inertia was given (as today).
  - 695 and F695 after `SHIELDED_BALL_BEARINGS` (:307):

```python
NSK_695 = Source("NSK F695ZZ", "d 5, D 13, B 4, flange 15mm", "maker", url="https://www.oss.nsk.com/f695zzmc5-apn.html")
F695_FLANGE = Source("F695's flange thickness", "1.0mm", "typical",
                     note="assumed: NSK's page read gives the flange's diameter only; F623 to F625 are 1.0mm")
B695 = BallBearingSpec("695", *_s((5, 13, 4), NSK_695))  # G2b: Voron's idler stack; no sourced shoulders
F695 = BallBearingSpec("F695", *_s((5, 13, 4), NSK_695), flange_d=sourced(15 * mm, NSK_695),
                       flange_w=sourced(1.0 * mm, F695_FLANGE))
MORE_BALL_BEARINGS = {"695": B695, "F695": F695}  # G2b: kept out of BALL_BEARINGS, so D1's order stays
```

  (`BallBearingSpec`'s positional fields are `name, bore, od, width` from `Bearing`.) `ball_bearing()` looks in `MORE_BALL_BEARINGS` after `BALL_BEARINGS`, and its refusal lists "623, 624, 625, 626, 688, 608 and their flanged F versions, 695 and F695". `hole.bore(B695, shoulder=True)` already refuses a bearing with no shoulder; its message must name `shoulder=<a diameter>` (check `hole/make.py` `_lip`: if it does not, add "give shoulder=<the lip's diameter>"). `ITEMS` gains `B695, F695` at its end (after `PH2`); `__all__` gains `"B695", "F695"`.

- [ ] **Step 4: `drive_data.py`.** Create `src/aicad/parts/drive_data.py`:

```python
"""The belt drive's and the plotter's bought-in data (G2b spec §1): GT2 pulleys, idlers and belt; the Gates rules a
belt drive is checked by; hobby servos and their horns; bumper feet; controller boards; NEMA 17 torque; and the
constants the sizing checks use (friction, efficiency, safety factor, limits). Every value is a `Sourced` value
(`aicad.cards`' type), a count or a `Factor` with its `Source`: `standard` (the GT2 profile's geometry), `maker`
(Gates' Light Power & Precision manual, Misumi, TowerPro, NSK, 3M, Keystone, Arduino, BTT, MKS, MOONS, THK,
Oriental Motor, Evil Mad Scientist) or `typical` (NopSCADlib and MCAD, vendor listings, project docs; and every value
no source gives, its note beginning "assumed:"). A size the tables lack is `bad-part`, naming the sizes they have.

The numbers come from docs/superpowers/research/research_notes/Belts and the plotter drive/ (belt_drive_practice.md,
plotter_parts_data.md, axis_sizing_checks.md) and Gears II and threads in CAD/bevel_and_pulleys.md §2, retrieved
2026-10-10.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M3, M4, M5, Bolt
from aicad.core.units import N, Hz, Quantity, deg, g, m, mm, require, rpm, s, value_text
from aicad.errors import caller_source
from aicad.parts.data import _BoughtIn, _refuse

CM2 = (10 * mm) ** 2  # an inertia's g·cm²


@dataclass(frozen=True)
class Factor:
    """A sourced plain number (an efficiency, a safety factor, a friction coefficient, a limit ratio)."""

    value: float
    source: Source


def _s(values, source: Source, unit: Quantity = mm) -> tuple:
    """`values` as `Sourced` quantities of `unit` on `source`."""
    return tuple(sourced(v * unit, source) for v in values)


def _span(v: float, lo: float, hi: float, source: Source, unit: Quantity = mm) -> Sourced:
    return sourced(v * unit, source, tolerance=(lo * unit, hi * unit))


# --- sources --------------------------------------------------------------------------------------------------------

_GATES = "https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf"


def _gates(where: str) -> Source:
    return Source("Gates Light Power & Precision Drive Design Manual", where, "maker", url=_GATES,
                  note="2MGT (PowerGrip GT3) on 2MR sprockets: 'GT3 belts must run in GT2 sprockets' (p. 14)")


GATES_SPROCKET = _gates("2MR sprocket table: 2MR-20S-06 PD 0.501in, OD 0.481in (PD - OD = 0.508mm)")
GATES_T6 = _gates("p. 54, Table 6: 2MGT long-length belting (rated working tension, breaking strength, 0.1% "
                  "elongation)")
GATES_T7 = _gates("p. 65, Table 7: minimum static tension per span")
GATES_T8 = _gates("p. 65, Table 8: general static tension per span")
GATES_T9 = _gates("p. 68, Table 9: idler sizes (inside 12 grooves; flat backside 0.50in; flat inside 1.00in)")
GATES_MESH = _gates("pp. 68, 104: at least 6 teeth in mesh and 60deg of wrap on a loaded sprocket; x0.8, 0.6, 0.4 "
                    "at 5, 4, 3 teeth; 'Suggest Redesign' at 2 or fewer")
GATES_T11 = _gates("p. 72, Table 11: centre distance tolerances by belt length")
GATES_T22 = _gates("p. 78, Tables 22 and 23: flange height 1.10 min, 1.50 nominal; face over the belt +1.0 "
                   "flanged, +3.0 unflanged")
GATES_FLANGE = _gates("pp. 62-63: flange both sides on spans of 12 x the small sprocket's diameter or more")
GATES_ALIGN = _gates("p. 64: misalignment, angular and parallel combined, at most 1/4 (the unit's glyph is "
                     "unreadable: read as degrees)")
GATES_SPRING = _gates("p. 68, V.D: no dynamic spring-loaded idler on a drive that reverses; lock the idler")
GATES_INSTALL = _gates("pp. 66-67: the tensioner's travel; the installation allowance 'determined experimentally'")
GATES_2MR = Source("Gates 2MR belt lengths", "the LP&P 2MR length table and the PowerGrip GT2 manual p. 151",
                   "maker", url=_GATES)
GATES_T15 = _gates("p. 72, Table 15: 2MGT GT3 overall thickness 1.52mm")
GT2_PROFILE = Source("the GT2 2mm profile", "pitch 2mm; pitch diameter = teeth x 2mm / pi", "standard",
                     url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulley.scad",
                     note="NopSCADlib pulley_pr; Misumi p. 1340 lists 10.19 and 12.73")
MISUMI = Source("Misumi 2GT timing pulleys", "catalogue p. 1340: P.D., O.D., A (toothed width), flange t1.0",
                "maker", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf")
NOP_PULLEYS = Source("NopSCADlib pulleys.scad", "GT2 pulleys (hub, flange, grub screws) and idlers (OD, width, "
                     "flange)", "typical",
                     url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulleys.scad",
                     note="a curated library measured from real parts; Adafruit #1251's 16mm flange agrees")
NOP_BELTS = Source("NopSCADlib belts.scad", "GT2x6/GT2x9: thickness 1.38, tooth 0.75, pitch line 0.254 from the "
                   "tooth base", "typical",
                   url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/belts.scad",
                   note="hobby GT2; Gates' GT3 is 1.52mm thick")
TINYTRONICS = Source("TinyTronics GT2-20 idler", "20T, 3mm bore, flange 18mm, 8.5mm tall", "typical",
                     url="https://www.tinytronics.nl/en/mechanics-and-actuators/parts/pulleys/"
                         "gt2-20-pulley-20-teeth-3mm-axis-with-ball-bearing-1")
ISC_MASS = Source("ISC: Gates 240/456/1164-2MGT-06 shipping weights", "11.0 g/m on a 6mm belt", "typical",
                  url="https://www.isccompanies.com/shop/belts/timing-belts/gt-pitch/"
                      "gates-240-2mgt-06-powergrip-gt3-9400-1120",
                  note="Gates' centrifugal constant implies 6.7 g/m: the sources disagree")
MASS_ALT = Source("Gates' centrifugal constant M", "6.7 g/m (6mm), 10.2 g/m (9mm)", "typical", url=_GATES,
                  note="derived by the research from Table 7's M; the shipping weights say 11.0 g/m")
MASS_9_ASSUMED = Source("a 9mm GT2 belt's mass", "16.5 g/m", "typical",
                        note="assumed: the 6mm belt's 11.0 g/m scaled by width; no sourced 9mm mass")
SDP = Source("SDP/SI belt tensile properties", "2M PowerGrip GT2: 111N per inch of width, 'based upon ... operating "
             "speeds below 300 rpm'", "maker",
             url="https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf")
POLYTECH = Source("Polytech Design clamping plates", "'clamp a minimum of six teeth of each belt end to obtain full "
                  "belt strength'", "maker", url="https://www.polytechdesign.com/clamingp.php",
                  note="BRECOflex: at least 5")
CLAMP_PRINTED = Source("a printed tooth clamp", "8 to 10 engaged teeth; ridges half the pitch wide", "typical",
                       note="the research's inference: printed teeth are less accurate than machined plates")
HOBBY = Source("hobby GT2 closed loops (vendor listings)", "110 to 1220mm", "typical",
               url="https://vxb.com/products/gt2-closed-loop-timing-belt-2gt-6mm-synchronous-dr",
               note="TinyTronics 110, 158, 200, 280; the lists vary by vendor")
VORON = Source("Voron documentation, secondary printer tuning", "A/B belts about 110Hz on a 150mm span, 'roughly "
               "2lb'", "typical", url="https://docs.vorondesign.com/tuning/secondary_printer_tuning.html",
               note="Prusa's Core One 85 to 95Hz")
SLACK = Source("aicad's installation slack", "2mm of idler travel", "typical",
               note="assumed: Gates says the installation allowance is 'determined experimentally'")
TOWERPRO_SG90 = Source("TowerPro SG90", "the product page's dimension table (A to F), 1.8kgf·cm at 4.8V, 0.1s/60deg, "
                       "9g; 'normal servos are operating 0-150 degrees'", "maker",
                       url="https://www.towerpro.com.tw/product/sg90-7/")
TOWERPRO_MG90S = Source("TowerPro MG90S", "the product page's dimension table, 1.8kgf·cm at 4.8V, 13.4g", "maker",
                        url="https://www.towerpro.com.tw/product/mg90s-3/")
MCAD = Source("MCAD servos.scad (towerprosg90)", "tabs 2.5 thick, holes Ø2.0 27.1 apart, the shaft 5.9 from one end",
              "typical", url="https://raw.githubusercontent.com/openscad/MCAD/master/servos.scad",
              note="a curated library; the tab's underside 15.9 there, 16 in the 2014 datasheet, 17 at TowerPro")
POLOLU = Source("Pololu's wheel for micro servos (via The Pi Hut)", "21-tooth, 4.8mm splines", "maker",
                url="https://thepihut.com/collections/new-products-maker/products/"
                    "pololu-wheel-for-micro-servo-splines-21t-4-8mm-40x7mm-white-2-pack")
MG90S_ASSUMED = Source("the MG90S's tabs and shaft", "the SG90's", "typical",
                       note="assumed: TowerPro gives no MG90S hole spacing or shaft offset")
RANGE_TYPICAL = Source("a TowerPro micro servo's range", "0 to 150deg", "typical",
                       note="TowerPro's remark for its 'normal servos', not an MG90S datasheet value")
HORN_ASSUMED = Source("a micro servo's horn", "arm 12mm, 4.2 wide, 1.5 thick; hub Ø7 x 4", "typical",
                      note="assumed: no sourced horn drawing (TowerPro shows its horns in a photo only); the "
                           "plotter probe's horn")
BUMPON = Source("3M Bumpon protective products (DigiKey's 3M supplier centre)", "diameter or side x height",
                "maker", url="https://www.digikey.com/en/supplier-centers/3m/bumpon-protective-products-and-rollstock")
KEYSTONE = Source("Keystone recessed bumpers", "catalogue p. 138: A, B, C, D, E", "maker",
                  url="https://www.keyelco.com/userAssets/file/K75p138.pdf")
KEYSTONE_SCREW = Source("a Keystone foot's metric screw", "#4 and #6 M3, #8 M4, #10 M5", "typical",
                        note="the research's reading of the through holes; #10 as M5 assumed")
ARDUINO = Source("Arduino Uno R3 datasheet (A000066)", "§5.4: 68.58 x 53.34, 4 x Ø3.20 holes", "maker",
                 url="https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf",
                 note="NopSCADlib's ArduinoUno3 agrees; a CNC Shield V3 has the same footprint")
SHIELD = Source("AZ-Delivery CNC Shield V3", "'Size: 68 x 53 x 18mm'", "typical",
                url="https://www.az-delivery.de/en/products/az-delivery-cnc-shield-v3")
EBB = Source("SparkFun EiBotBoard v2.3 board file", "outline 56.896mm square; 4 x Ø3.302 STAND-OFF holes on a "
             "48.26mm square", "maker",
             url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd",
             note="v2.7's PDF keeps the same ratio")
BTT = Source("BTT SKR Mini E3 V3.0 size drawing", "103.75 x 70.25; five holes", "maker",
             url="https://raw.githubusercontent.com/bigtreetech/BIGTREETECH-SKR-mini-E3/master/hardware/"
                 "BTT%20SKR%20MINI%20E3%20V3.0/Hardware/BTT%20E3%20SKR%20MINI%20V3.0_SIZE_20220301.pdf")
MKS = Source("MKS DLC32 V2.0 size drawing", "90 x 70; corner holes 82 x 62 apart", "maker",
             url="https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
                 "MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf")
MKS_HEIGHT = Source("MKS DLC32 listing", "'90 x 70 x 20 mm'", "typical", url="https://makerselectronics.com/?p=446077")
BOARD_HOLE = Source("an undimensioned board hole", "Ø3.2 for M3", "typical",
                    note="assumed: the BTT and MKS drawings leave the holes undimensioned (NopSCADlib uses 3.0)")
BOARD_PARTS = Source("a board's components envelope", "its height above the board", "typical",
                     note="assumed: no source gives it; measure your board")
PCB = Source("FR-4 board thickness", "1.6mm", "typical", note="the common thickness; NopSCADlib's boards are 1.6")
MOONS = Source("MOONS MS17HD series catalogue (2013)", "electrical tables and the 24V dynamic torque curves (p. 9), "
               "read by eye to 0.01N·m", "maker",
               url="https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf",
               note="24V, about 2A bipolar, full steps; the only maker curves the research could fetch")
NEMA_SPREAD = Source("NEMA 17 torque and inertia across makers", "MOONS, Trinamic QSH4218, StepperOnline "
                     "17HS19-2004S1", "typical",
                     url="https://static.mercateo.com/90/6996b3ad28464d939bc17e037ed63c99/pdf/QSH4218_eng_tds.pdf")
ORIENTAL = Source("Oriental Motor Technical Reference", "F-3 to F-5: T_M = (T_L + T_a) x S_f, eta 0.85 to 0.95, S_f "
                  "2 (RK series), inertia ratio at most 10 (RK, open loop), 30 (AlphaStep, closed loop)", "maker",
                  url="https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf")
CLOSE = Source("aicad's 'close' band", "a ratio over 90% of its limit", "typical",
               note="assumed: aicad's margin for estimated masses and a catalogue rotor inertia")
THK_FRICTION = Source("THK friction coefficient (515-1E)", "linear bushings 0.001 to 0.003; ball LM guides 0.002 to "
                      "0.003", "maker", url="https://tech.thk.com/en/products/pdf/en_b00_015.pdf")
THK_SEAL = Source("a sealed linear bushing's seal drag", "0.3N", "typical",
                  url="https://www.imssupply.com/catalog/thk/lmf13.html",
                  note="extrapolated from THK LMF13's 0.294N: no LM8UU figure was found")
PBC = Source("PBC Linear / Machine Design: the 2:1 rule", "'the generally accepted coefficient of friction of 0.25 "
             "for plain bearings'", "typical",
             url="https://www.machinedesign.com/motion-control/linear-bearings-understanding-21-ratio-and-how-"
                 "overcome-stick-slip-phenomenon",
             note="a placeholder for printed bushings: no authoritative value")
THK_388 = Source("THK linear bushing catalogue 388E", "LM 8: 265N dynamic, 402N static; not for an eccentric load",
                 "maker", url="https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/"
                              "388E_LinearBushingSeries.pdf")
LMT = Source("Linear Motion Tips: racking in gantry systems", "a driven-follower gantry under about 1m between the "
             "axes", "typical",
             url="https://www.linearmotiontips.com/what-is-racking-in-gantry-systems-and-how-can-it-be-avoided-part-1/")
ETB = Source("Engineering ToolBox: beams fixed at both ends", "F·L³/192EI fixed, F·L³/48EI simply supported; steel "
             "E 200GPa", "typical",
             url="https://www.engineeringtoolbox.com/beams-fixed-both-ends-support-loads-deflection-d_809.html")
SAG_JUDGEMENT = Source("aicad's rod sag limit", "0.1mm", "typical",
                       note="assumed, a judgement: no published limit exists; a gravity-held pen absorbs 0.1 to 0.2mm")
SERVO_USE = Source("a hobby servo's usable fraction of stall", "0.5", "typical",
                   note="assumed: vendor blogs (2/3, 80%, 1.5x) that could not be tied to a page; unverified")
EMSL = Source("Evil Mad Scientist forum: servo weight limit", "pen and holder at most 45g; 'rubber bands can "
              "dramatically reduce the lifetime of the pen lift motor'", "maker",
              url="https://www.evilmadscientist.com/?p=28109")
STANDARD_G = Source("standard gravity", "9.80665 m/s²", "standard", url="https://physics.nist.gov/cgi-bin/cuu/Value?gn")

# --- GT2 pulleys ------------------------------------------------------------------------------------------------------


def _pd(teeth: int) -> Sourced:
    return sourced(teeth * 2 / math.pi * mm, GT2_PROFILE)


@dataclass(frozen=True, repr=False)
class PulleySpec(_BoughtIn):
    """A GT2 pulley (a driving sprocket): `teeth`, for a `belt` wide belt, a `bore`; its pitch diameter `pd` and tooth
    tips `od`; along its axis a hub (`hub_d` x `hub_l`, its two `grub` set screws `grub_z` from the hub's end, 90deg
    apart), a flange (`flange_d` x `flange_t`), the toothed `face`, a flange."""

    kind: ClassVar[str] = "pulley"
    aliases: ClassVar[tuple[str, ...]] = ("pulley", "gt2", "gt2 pulley", "timing pulley", "motor pulley")

    name: str
    teeth: int
    belt: Quantity
    bore: Quantity
    pd: Quantity
    od: Quantity
    face: Quantity
    flange_d: Quantity
    flange_t: Quantity
    hub_d: Quantity
    hub_l: Quantity
    grub_z: Quantity
    grub: Bolt = M3
    source: str = field(default="", compare=False)

    @property
    def length(self) -> Quantity:
        return self.hub_l + 2 * self.flange_t + self.face

    @property
    def pitch_r(self) -> Quantity:
        return self.pd / 2

    @property
    def part(self) -> str:
        return f"Pulley({self.teeth}, bore={self.bore.value:g}*mm, belt={self.belt.value:g}*mm)"

    def extra(self) -> dict:
        return {"grub": self.grub.name}


def _pulley(teeth, belt, hub_d, hub_l, flange, grub, grub_z) -> PulleySpec:
    od = {16: 9.68, 20: 12.22}[teeth]
    flange_d = _span(flange, *{16: (13, 14), 20: (16, 18)}[teeth], NOP_PULLEYS)
    return PulleySpec(f"GT2_{teeth}T_{belt}", teeth, sourced(belt * mm, GT2_PROFILE), sourced(5 * mm, NOP_PULLEYS),
                      _pd(teeth), sourced(od * mm, MISUMI), sourced((belt + 1.0) * mm, MISUMI), flange_d,
                      sourced(1.0 * mm, MISUMI), *_s((hub_d, hub_l), NOP_PULLEYS), sourced(grub_z * mm, NOP_PULLEYS),
                      grub)


PULLEY_20T = _pulley(20, 6, 16, 5.5, 16, M3, 3.25)
PULLEY_16T = _pulley(16, 6, 13, 5, 13, M3, 3.0)
PULLEY_20T_9 = _pulley(20, 9, 16, 7, 16, M4, 3.25)
PULLEY_16T_9 = _pulley(16, 9, 14, 6.5, 14, M3, 3.5)
PULLEYS = {(p.teeth, round(p.belt.value, 6)): p for p in (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9)}


def pulley(teeth: int = 20, bore: Quantity = 5 * mm, belt: Quantity = 6 * mm) -> PulleySpec:
    """A GT2 pulley: 16 or 20 teeth, a 5mm bore, a 6 or 9mm belt."""
    source = caller_source()
    b = require(belt, "length", "Pulley belt", source).value
    d = require(bore, "length", "Pulley bore", source).value
    found = PULLEYS.get((teeth, round(b, 6))) if isinstance(teeth, int) and not isinstance(teeth, bool) else None
    if found is None:
        _refuse("Pulley", f"{teeth}T for a {b:g}mm belt", "GT2 16T and 20T pulleys for 6 and 9mm belts",
                "Pulley(spec=PulleySpec(...))")
    if abs(d - 5) > 1e-9:
        _refuse("Pulley bore", bore, "5mm bores (no maker offers a 16T or 20T with an 8mm bore: the wall under its "
                "teeth would be 1.4mm; 8mm bores start at 24-28T)", "Pulley(spec=PulleySpec(...))")
    return found


# --- GT2 idlers -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class IdlerSpec(_BoughtIn):
    """A GT2 idler on its own bearing: `teeth` (None: smooth), for a `belt` wide belt, a `bore`; its tooth tips (or
    its rim) `od`; the `face` between two flanges `flange_d` x `flange_t`."""

    kind: ClassVar[str] = "idler"
    aliases: ClassVar[tuple[str, ...]] = ("idler", "gt2 idler", "idler pulley", "toothed idler", "smooth idler")

    name: str
    teeth: int | None
    belt: Quantity
    bore: Quantity
    od: Quantity
    face: Quantity
    flange_d: Quantity
    flange_t: Quantity
    bores: tuple = field(default=(), compare=False)
    source: str = field(default="", compare=False)

    @property
    def toothed(self) -> bool:
        return self.teeth is not None

    @property
    def length(self) -> Quantity:
        return self.face + 2 * self.flange_t

    @property
    def part(self) -> str:
        return f"Idler({self.teeth}, bore={self.bore.value:g}*mm, belt={self.belt.value:g}*mm)"


def _idler(teeth, belt, od, face, flange, bores, source=NOP_PULLEYS) -> IdlerSpec:
    name = f"GT2_IDLER_{teeth}T_{belt}" if teeth else f"GT2_IDLER_{round(od)}_SMOOTH"
    return IdlerSpec(name, teeth, sourced(belt * mm, GT2_PROFILE), sourced(bores[0] * mm, source),
                     *_s((od, face, flange, 1.0), source), bores=bores)


IDLER_20T = _idler(20, 6, 12.22, 6.5, 18, (3, 4, 5), TINYTRONICS)
IDLER_16T = _idler(16, 6, 9.75, 6.5, 14, (3,))
IDLER_20_SMOOTH = _idler(None, 6, 12.0, 6.5, 18, (3, 4, 5))
IDLER_16_SMOOTH = _idler(None, 6, 9.63, 6.5, 13, (3,))
IDLER_20T_9 = _idler(20, 9, 12.22, 10, 18, (5,))
IDLER_16T_9 = _idler(16, 9, 9.75, 10, 14, (3,))
IDLERS = (IDLER_20T, IDLER_16T, IDLER_20_SMOOTH, IDLER_16_SMOOTH, IDLER_20T_9, IDLER_16T_9)


def idler(teeth: int | None = 20, bore: Quantity | None = None, belt: Quantity = 6 * mm) -> IdlerSpec:
    """A GT2 idler: 20 or 16 teeth, or None (smooth, the 20T size; `teeth=16` with no teeth is not offered, use
    `IDLER_16_SMOOTH`), a 6mm belt (9mm: toothed only), its bore one the table has (default its first)."""
    import dataclasses

    source = caller_source()
    b = round(require(belt, "length", "Idler belt", source).value, 6)
    if teeth is None and b == 9:
        _refuse("Idler", f"smooth for a {b:g}mm belt", "no smooth idler for a 9mm belt (none is sourced): toothed 16T "
                "and 20T, or a stack of F695 bearings, mech.Idler([...])", "Idler(spec=IdlerSpec(...))")
    found = next((i for i in IDLERS if i.teeth == teeth and round(i.belt.value, 6) == b and
                  (teeth is not None or i is IDLER_20_SMOOTH)), None)
    if found is None:
        _refuse("Idler", f"{teeth}T for a {b:g}mm belt", "GT2 idlers 16T and 20T toothed, and smooth (the 20T size), "
                "for 6mm belts; 16T and 20T toothed for 9mm", "Idler(spec=IdlerSpec(...))")
    if bore is None:
        return found
    d = require(bore, "length", "Idler bore", source).value
    if not any(abs(d - x) < 1e-9 for x in found.bores):
        _refuse(f"Idler({teeth}) bore", bore, f"bores of {', '.join(f'{x:g}' for x in found.bores)}mm",
                "Idler(spec=IdlerSpec(...))")
    return found if abs(d - found.bore.value) < 1e-9 else dataclasses.replace(
        found, bore=sourced(d * mm, found.bore.source))


# --- the belt ---------------------------------------------------------------------------------------------------------

_LB = 4.44822  # N per pound-force


@dataclass(frozen=True, repr=False)
class BeltSpec(_BoughtIn):
    """A GT2 belt (2mm pitch) `width` wide: its `thickness` from tooth tips to back, `tooth_h`, the pitch line
    `pitch_offset` from the tooth base (so `pitch_height` over the tips); its stiffness `ea` (tension for unit
    strain), `mass_per_m` (and the conflicting `mass_per_m_alt`); Gates' static tension per span, minimum `t_min` and
    general `t_general`; SDP/SI's working tension `sdp_working` (a conservative note), its `breaking` strength, and
    Gates' rated working tension by the driving sprocket's grooves (`rated_for`)."""

    kind: ClassVar[str] = "belt"
    aliases: ClassVar[tuple[str, ...]] = ("belt", "gt2 belt", "timing belt", "gt2", "open belt", "closed loop")

    name: str
    width: Quantity
    pitch: Quantity
    thickness: Quantity
    tooth_h: Quantity
    pitch_offset: Quantity
    ea: Quantity
    mass_per_m: Quantity
    mass_per_m_alt: Quantity
    t_min: Quantity
    t_general: Quantity
    sdp_working: Quantity
    breaking: Quantity
    rated: tuple = field(default=(), compare=False)  # ((grooves, Sourced force), ...), Gates Table 6
    source: str = field(default="", compare=False)

    @property
    def pitch_height(self) -> Quantity:
        """The pitch line's height over the tooth tips: NopSCADlib's `belt_pitch_height`."""
        return self.tooth_h + self.pitch_offset

    def rated_for(self, grooves: int) -> Sourced:
        """Gates' rated working tension for a driving sprocket of `grooves` (the largest listed at or under it; under
        12, the 12-groove value)."""
        listed = [r for r in self.rated if r[0] <= grooves] or [self.rated[0]]
        return listed[-1][1]

    @property
    def part(self) -> str:
        return f"mech.Belt([...], width={self.width.value:g}*mm)"


def _belt(width, ea_lb, mass, mass_src, alt, t_min_lb, t_lb, rated_lb, breaking_lb) -> BeltSpec:
    rated = tuple((n, sourced(lb * _LB * N, GATES_T6)) for n, lb in rated_lb)
    return BeltSpec(f"GT2_{width}", sourced(width * mm, GT2_PROFILE), sourced(2 * mm, GT2_PROFILE),
                    *_s((1.38, 0.75, 0.254), NOP_BELTS), sourced(ea_lb * _LB / 0.001 * N, GATES_T6),
                    sourced(mass * g / m, mass_src), sourced(alt * g / m, MASS_ALT),
                    sourced(t_min_lb * _LB * N, GATES_T7), sourced(t_lb * _LB * N, GATES_T8),
                    sourced(111 * width / 25.4 * N, SDP), sourced(breaking_lb * _LB * N, GATES_T6), rated=rated)


GT2_6 = _belt(6, 3.8, 11.0, ISC_MASS, 6.7, 2.1, 10, ((12, 38), (14, 39)), 125)
GT2_9 = _belt(9, 5.7, 16.5, MASS_9_ASSUMED, 10.2, 3.2, 17,
              ((12, 62), (14, 63), (16, 64), (18, 64), (20, 65), (30, 65), (45, 63)), 190)
GT3_THICKNESS = sourced(1.52 * mm, GATES_T15)


def gt2_belt(width: Quantity = 6 * mm) -> BeltSpec:
    """The GT2 belt `width` wide: 6 or 9mm."""
    w = round(require(width, "length", "gt2_belt width", caller_source()).value, 6)
    found = {6: GT2_6, 9: GT2_9}.get(w)
    if found is None:
        _refuse("GT2 belt", width, "6 and 9mm belts", "mech.Belt(..., width=6*mm)")
    return found


# --- the Gates rules and the belt's stock -----------------------------------------------------------------------------

MIN_GROOVES, MIN_GROOVES_SOURCE = 12, GATES_T9  # a toothed sprocket or inside idler
MIN_GROOVES_PREFERRED = 16  # "prefer 16-20T for printers" (typical: the research)
BACK_IDLER_OD = sourced(12.7 * mm, GATES_T9)  # a flat idler on the belt's back
TOOTH_IDLER_OD = sourced(25.4 * mm, GATES_T9)  # a flat idler on its teeth: a 40-groove sprocket's PD
MESH_TEETH, MIN_WRAP = 6, sourced(60 * deg, GATES_MESH)
_TEETH_FACTOR = {5: 0.8, 4: 0.6, 3: 0.4}
FACE_FLANGED, FACE_UNFLANGED = sourced(1.0 * mm, GATES_T22), sourced(3.0 * mm, GATES_T22)
FLANGE_H_MIN = sourced(1.10 * mm, GATES_T22)
LONG_SPAN = 12  # x the small sprocket's diameter: flange both sides (GATES_FLANGE)
MISALIGN = sourced(0.25 * deg, GATES_ALIGN)
CLAMP_TEETH_MIN, CLAMP_TEETH = 6, 8  # POLYTECH; CLAMP_PRINTED
CLAMP_DEFAULT = sourced(12 * mm, POLYTECH)  # the engagement of an end that is a plain frame port: six teeth
INSTALL_SLACK = sourced(2 * mm, SLACK)
VORON_HZ, VORON_SPAN = sourced(110 * Hz, VORON), sourced(150 * mm, VORON)
GATES_2MR = (74, 76, 100, 112, 124, 126, 130, 132, 134, 136, 140, 142, 152, 158, 160, 164, 166, 168, 172, 180, 186,
             192, 200, 202, 208, 210, 212, 216, 220, 224, 232, 236, 240, 242, 250, 252, 258, 264, 278, 280, 286, 288,
             300, 318, 320, 322, 332, 346, 350, 356, 364, 370, 380, 386, 392, 400, 406, 420, 428, 430, 456, 470, 474,
             488, 502, 504, 528, 544, 552, 576, 600, 640, 660, 696, 744, 848, 1164, 1700)
HOBBY_LOOPS = (110, 112, 122, 158, 160, 200, 280, 300, 400, 610, 760, 852, 1220)
_CD_TOLERANCE = ((254, 0.20), (381, 0.23), (508, 0.25), (762, 0.30), (1016, 0.33), (1270, 0.38), (1524, 0.41))


def teeth_factor(n: int) -> float:
    """Gates' teeth-in-mesh factor: 1.0 at 6 or more, 0.8, 0.6, 0.4 at 5, 4, 3; 0.0 at 2 or fewer ('Suggest
    Redesign')."""
    return 1.0 if n >= MESH_TEETH else _TEETH_FACTOR.get(n, 0.0)


def cd_tolerance(length: Quantity) -> Sourced:
    """Gates Table 11's centre-distance tolerance (±) for a closed belt of `length` (past 1524mm, 1524mm's)."""
    L = length.value
    return sourced(next((t for top, t in _CD_TOLERANCE if L <= top), _CD_TOLERANCE[-1][1]) * mm, GATES_T11)


def stock_lengths(width: Quantity = 6 * mm) -> tuple[int, ...]:
    """The closed-loop lengths (mm) aicad snaps to: Gates 2MR (4, 6 and 9mm widths), and for a 6mm belt the hobby
    list too."""
    hobby = HOBBY_LOOPS if round(width.value, 6) == 6 else ()
    return tuple(sorted(set(GATES_2MR) | set(hobby)))


# --- servos and horns -------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ServoSpec(_BoughtIn):
    """A micro servo: its body `body_l` x `body_w` x `case_h` (the case's top over its base), the output shaft
    `shaft_from_end` from one end on the centre line, its top `shaft_h` over the base; tabs `tabs_l` across, `tab_t`
    thick, their underside `tab_under` over the base, two `hole_d` holes `hole_pitch` apart; a `spline_teeth`
    `spline_d` spline; its `stall` torque, its `speed` (time per 60deg), `mass` and range `range_lo` to `range_hi`."""

    kind: ClassVar[str] = "servo"
    aliases: ClassVar[tuple[str, ...]] = ("servo", "micro servo", "hobby servo", "rc servo", "pen lift servo")

    name: str
    body_l: Quantity
    body_w: Quantity
    case_h: Quantity
    shaft_h: Quantity
    tabs_l: Quantity
    tab_under: Quantity
    tab_t: Quantity
    hole_d: Quantity
    hole_pitch: Quantity
    shaft_from_end: Quantity
    spline_d: Quantity
    stall: Quantity
    speed: Quantity
    mass: Quantity
    range_lo: Quantity
    range_hi: Quantity
    spline_teeth: int = 21
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Servo("{self.name}")'


SG90 = ServoSpec("SG90", *_s((22.7, 12.2, 27, 30.3, 32.3), TOWERPRO_SG90), _span(17, 15.9, 17, TOWERPRO_SG90),
                 *_s((2.5, 2.0, 27.1, 5.9), MCAD), sourced(4.8 * mm, POLOLU),
                 sourced(0.177 * N * m, TOWERPRO_SG90), sourced(0.1 * s, TOWERPRO_SG90),
                 sourced(9 * g, TOWERPRO_SG90), *_s((0, 150), TOWERPRO_SG90, deg))
MG90S = ServoSpec("MG90S", *_s((22.8, 12.4, 28.4, 32.5, 32.1, 18.5), TOWERPRO_MG90S),
                  *_s((2.5, 2.0, 27.1, 5.9), MG90S_ASSUMED), sourced(4.8 * mm, POLOLU),
                  sourced(0.177 * N * m, TOWERPRO_MG90S), sourced(0.1 * s, TOWERPRO_MG90S),
                  sourced(13.4 * g, TOWERPRO_MG90S), *_s((0, 150), RANGE_TYPICAL, deg))
SERVOS = {"SG90": SG90, "MG90S": MG90S}


def servo(name: str = "SG90") -> ServoSpec:
    found = SERVOS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        _refuse("Servo", name, "SG90, MG90S", "Servo(spec=ServoSpec(...)) from your servo's drawing")
    return found


@dataclass(frozen=True, repr=False)
class HornSpec(_BoughtIn):
    """A micro servo's horn: `style` "single", "double" or "cross" (its arms at 0, 0/180, 0/90/180/270deg), each
    `arm` from the axis to its end, `width` wide and `thickness` thick, on a `hub_d` x `hub_h` hub. Assumed sizes."""

    kind: ClassVar[str] = "horn"
    aliases: ClassVar[tuple[str, ...]] = ("horn", "servo horn", "servo arm")

    style: str
    arm: Quantity
    width: Quantity
    thickness: Quantity
    hub_d: Quantity
    hub_h: Quantity

    @property
    def name(self) -> str:
        return f"HORN_{self.style.upper()}"

    @property
    def arms(self) -> tuple[float, ...]:
        return {"single": (0.0,), "double": (0.0, 180.0), "cross": (0.0, 90.0, 180.0, 270.0)}[self.style]

    @property
    def part(self) -> str:
        return f'ServoHorn("SG90", style="{self.style}")'


HORNS = {style: HornSpec(style, *_s((12, 4.2, 1.5, 7, 4), HORN_ASSUMED)) for style in ("single", "double", "cross")}


def horn(style: str = "single") -> HornSpec:
    if style not in HORNS:
        _refuse("ServoHorn style", style, "single, double, cross", "ServoHorn(spec=HornSpec(...))")
    return HORNS[style]


# --- feet -------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class FootSpec(_BoughtIn):
    """A bumper foot: `family` "dome", "cylinder" or "square" (a 3M Bumpon, self-adhesive: `d` across, `h` tall) or
    "screw" (a Keystone recessed bumper: a `d` x `h` cylinder, a `cb_d` x `cb_depth` counterbore from its bottom for
    the head, a `hole_d` hole for its `screw`)."""

    kind: ClassVar[str] = "foot"
    aliases: ClassVar[tuple[str, ...]] = ("foot", "feet", "bumper", "bumper foot", "bumpon", "rubber foot")

    name: str
    family: str
    d: Quantity
    h: Quantity
    cb_d: Quantity | None = None
    cb_depth: Quantity | None = None
    hole_d: Quantity | None = None
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Foot("{self.name}")'


_BUMPON = {"SJ5382": ("dome", 6.4, 1.9), "SJ5302": ("dome", 7.9, 2.2), "SJ5306": ("dome", 9.5, 3.8),
           "SJ5303": ("dome", 11.2, 5.1), "SJ5312": ("dome", 12.7, 3.6), "SJ5003": ("dome", 11.2, 5.1),
           "SJ5027": ("dome", 16.0, 7.9), "SJ5017": ("dome", 19.1, 9.7), "SJ5009": ("dome", 22.4, 10.2),
           "SJ5076": ("cylinder", 8.0, 2.8), "SJ5012": ("cylinder", 12.7, 3.6), "SJ5744": ("cylinder", 19.1, 4.1),
           "SJ5532": ("cylinder", 47.8, 16.8), "SJ5007": ("square", 10.4, 2.5), "SJ5008": ("square", 12.7, 3.0),
           "SJ5018": ("square", 12.7, 5.8), "SJ5023": ("square", 20.6, 7.6), "SJ5514": ("square", 20.6, 13.2),
           "SJ5705": ("square", 32.4, 6.4)}
BUMPONS = {name: FootSpec(name, family, *_s((d, h), BUMPON)) for name, (family, d, h) in _BUMPON.items()}
_KEYSTONE = {"720": (12.7, 6.4, 6.4, 4.7, 3.2, M3), "721": (15.9, 7.9, 6.4, 4.7, 3.2, M3),
             "722": (18.2, 11.1, 6.4, 5.5, 3.2, M3), "723": (23.8, 9.5, 9.5, 5.5, 4.7, M4),
             "724": (17.4, 6.4, 8.7, 3.2, 3.9, M3), "725": (22.2, 7.9, 10.3, 4.7, 4.7, M4),
             "726": (27.0, 11.1, 11.9, 5.9, 5.1, M5), "727": (14.3, 9.5, 5.5, 4.7, 2.9, M3),
             "728": (19.1, 11.1, 6.7, 6.4, 3.8, M3), "729": (23.8, 15.9, 9.1, 8.3, 4.4, M4)}
KEYSTONE_FEET = {n: FootSpec(n, "screw", *_s(v[:5], KEYSTONE), screw=v[5]) for n, v in _KEYSTONE.items()}
FEET = {**BUMPONS, **KEYSTONE_FEET}
globals().update({name: spec for name, spec in BUMPONS.items()})  # SJ5003 ... importable by name
globals().update({f"KEYSTONE_FOOT_{n}": spec for n, spec in KEYSTONE_FEET.items()})


def foot(name: str = "SJ5003") -> FootSpec:
    key = name.strip().upper().removeprefix("KEYSTONE").strip("_ ") if isinstance(name, str) else None
    if key not in FEET:
        _refuse("Foot", name, f"3M Bumpons {', '.join(BUMPONS)} and Keystone feet {', '.join(KEYSTONE_FEET)}",
                "Foot(spec=FootSpec(...))")
    return FEET[key]


# --- boards -----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class BoardSpec(_BoughtIn):
    """A controller board: `length` (x) x `width` (y) x `thickness`, `holes` (x, y) from its lower-left corner, each
    `hole_d`, and a components envelope `parts_h` above it."""

    kind: ClassVar[str] = "board"
    aliases: ClassVar[tuple[str, ...]] = ("board", "pcb", "controller", "controller board", "circuit board")

    name: str
    length: Quantity
    width: Quantity
    thickness: Quantity
    hole_d: Quantity
    parts_h: Quantity
    holes: tuple = field(default=(), compare=False)
    own_words: tuple = field(default=(), compare=False)
    source: str = field(default="", compare=False)

    @property
    def words(self) -> tuple[str, ...]:
        return self.own_words

    @property
    def part(self) -> str:
        return f'Board("{self.name}")'

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes about the board's centre, for `Holes(at=)` (the board's frame: origin at its centre)."""
        return [(Quantity(round(x.value - self.length.value / 2, 9), "length"),
                 Quantity(round(y.value - self.width.value / 2, 9), "length")) for x, y in self.holes]


def _holes(points, source) -> tuple:
    return tuple((sourced(x * mm, source), sourced(y * mm, source)) for x, y in points)


_EBB_IN = 4.318  # the EBB's holes from each edge: (3.81 + 0.508)
ARDUINO_UNO = BoardSpec("arduino_uno", *_s((68.58, 53.34), ARDUINO), sourced(1.6 * mm, PCB),
                        sourced(3.2 * mm, ARDUINO), sourced(18 * mm, SHIELD),
                        holes=_holes(((13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62)), ARDUINO),
                        own_words=("arduino", "uno", "cnc", "shield"))
EIBOTBOARD = BoardSpec("eibotboard", *_s((56.896, 56.896), EBB), sourced(1.6 * mm, PCB), sourced(3.302 * mm, EBB),
                       sourced(10 * mm, BOARD_PARTS),
                       holes=_holes(((_EBB_IN, _EBB_IN), (56.896 - _EBB_IN, _EBB_IN), (_EBB_IN, 56.896 - _EBB_IN),
                                     (56.896 - _EBB_IN, 56.896 - _EBB_IN)), EBB),
                       own_words=("ebb", "eibotboard", "axidraw"))
SKR_MINI_E3_V3 = BoardSpec("skr_mini_e3_v3", *_s((103.75, 70.25), BTT), sourced(1.6 * mm, PCB),
                           sourced(3.2 * mm, BOARD_HOLE), sourced(15 * mm, BOARD_PARTS),
                           holes=_holes(((23.39, 67.03), (85.55, 67.23), (5.53, 32.05), (37.34, 29.41),
                                         (101.22, 2.56)), BTT), own_words=("skr", "btt", "bigtreetech"))
MKS_DLC32 = BoardSpec("mks_dlc32", *_s((90, 70), MKS), sourced(1.6 * mm, PCB), sourced(3.2 * mm, BOARD_HOLE),
                      sourced(20 * mm, MKS_HEIGHT), holes=_holes(((4, 4), (86, 4), (4, 66), (86, 66)), MKS),
                      own_words=("mks", "dlc32", "grbl"))
BOARDS = {b.name: b for b in (ARDUINO_UNO, EIBOTBOARD, SKR_MINI_E3_V3, MKS_DLC32)}


def board(name: str) -> BoardSpec:
    if name not in BOARDS:
        _refuse("Board", name, ", ".join(BOARDS), "Board(spec=BoardSpec(...)) from your board's drawing")
    return BOARDS[name]


# --- NEMA 17 torque ---------------------------------------------------------------------------------------------------

_RPMS = (0, 300, 600, 900, 1200, 1800)


@dataclass(frozen=True)
class MotorTorque:
    """A stepper's torque data: `holding` torque, `rotor` inertia, its winding (`current` A, `resistance` ohm,
    `inductance` mH: plain numbers), and `pullout`, ((rpm, fraction of holding), ...) at 24V and about 2A; `source`
    the curve's."""

    holding: Quantity
    rotor: Quantity
    current: float | None
    resistance: float | None
    inductance: float | None
    pullout: tuple | None
    source: Source | None = None

    def pullout_at(self, rpm_value: float) -> float | None:
        """The fraction of holding torque at `rpm_value`, linear between the table's speeds; None past its last."""
        if self.pullout is None:
            return None
        points = self.pullout
        if rpm_value > points[-1][0] + 1e-9:
            return None
        for (r0, f0), (r1, f1) in zip(points, points[1:]):
            if rpm_value <= r1 + 1e-9:
                return f0 + (f1 - f0) * (max(rpm_value, r0) - r0) / (r1 - r0)
        return points[-1][1]

    def available(self, speed: Quantity) -> Quantity | None:
        """The pull-out torque at `speed` (an angular speed), or None past the table."""
        fraction = self.pullout_at(require(speed, "angular speed", "pull-out speed").to(rpm))
        return None if fraction is None else self.holding * fraction


def _motor(length, holding, spread, current, ohm, mh, rotor, rotor_spread, fractions) -> MotorTorque:
    return MotorTorque(sourced(holding * N * m, MOONS, tolerance=(spread[0] * N * m, spread[1] * N * m)),
                       sourced(rotor * g * CM2, MOONS, tolerance=(rotor_spread[0] * g * CM2,
                                                                  rotor_spread[1] * g * CM2)),
                       current, ohm, mh, tuple(zip(_RPMS, fractions)), MOONS)


MOTOR_TORQUE = {
    (17, 34): _motor(34, 0.32, (0.26, 0.34), 1.5, 1.7, 2.9, 38, (35, 38), (0.73, 0.70, 0.59, 0.45, 0.34, 0.24)),
    (17, 40): _motor(40, 0.48, (0.35, 0.50), 2.0, 1.04, 2.2, 57, (54, 57), (0.71, 0.69, 0.56, 0.42, 0.31, 0.22)),
    (17, 48): _motor(48, 0.63, (0.49, 0.67), 2.0, 1.3, 2.9, 82, (68, 82), (0.75, 0.68, 0.49, 0.35, 0.27, 0.18)),
}
LOW_SPEED = Factor(0.7, MOONS)  # pull-out at low speed over holding, 0.71 to 0.75 measured: with no curve


def motor_torque(size: int, length: Quantity) -> MotorTorque | None:
    """NEMA `size`'s torque data at body `length`, or None (only NEMA 17 at 34, 40 and 48mm have it)."""
    return MOTOR_TORQUE.get((size, round(length.value)))


# --- sizing constants -------------------------------------------------------------------------------------------------

ETA = Factor(0.85, ORIENTAL)  # a belt or rack drive's efficiency, 0.85 to 0.95: the conservative end
SAFETY = Factor(2.0, ORIENTAL)  # S_f for an open-loop stepper (RK series)
INERTIA_OPEN, INERTIA_CLOSED = Factor(10.0, ORIENTAL), Factor(30.0, ORIENTAL)
INERTIA_CLOSE = Factor(0.9, CLOSE)  # warn over 90% of the limit
MU_BALL_BUSHING = Factor(0.003, THK_FRICTION)  # 0.001 to 0.003: the conservative end
MU_RAIL = Factor(0.003, THK_FRICTION)  # ball LM guides 0.002 to 0.003
MU_PRINTED = Factor(0.25, PBC)
SEAL_DRAG = sourced(0.3 * N, THK_SEAL)  # per sealed linear bushing
LM8UU_DYNAMIC = sourced(265 * N, THK_388)
RACK_SPAN = sourced(1000 * mm, LMT)
E_STEEL = sourced(Quantity(200_000, "stress"), ETB)
SAG_LIMIT = sourced(0.1 * mm, SAG_JUDGEMENT)
SERVO_FRACTION = Factor(0.5, SERVO_USE)
PEN_MAX = sourced(45 * g, EMSL)
G = sourced(9806.65 * mm / s ** 2, STANDARD_G)

PULLEY_ITEMS = (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9)
ITEMS = [*PULLEY_ITEMS, *IDLERS, GT2_6, GT2_9, SG90, MG90S, *HORNS.values(), *FEET.values(), *BOARDS.values()]

__all__ = [
    "ARDUINO_UNO", "BACK_IDLER_OD", "BOARDS", "BUMPONS", "BeltSpec", "BoardSpec", "CLAMP_DEFAULT", "CLAMP_TEETH",
    "CLAMP_TEETH_MIN", "E_STEEL", "EIBOTBOARD", "ETA", "FACE_FLANGED", "FACE_UNFLANGED", "FEET", "FLANGE_H_MIN",
    "Factor", "FootSpec", "G", "GATES_2MR", "GT2_6", "GT2_9", "HOBBY_LOOPS", "HORNS", "HornSpec", "IDLERS",
    "IDLER_16T", "IDLER_16T_9", "IDLER_16_SMOOTH", "IDLER_20T", "IDLER_20T_9", "IDLER_20_SMOOTH", "INERTIA_CLOSE",
    "INERTIA_CLOSED", "INERTIA_OPEN", "INSTALL_SLACK", "IdlerSpec", "KEYSTONE_FEET", "LM8UU_DYNAMIC", "LONG_SPAN",
    "LOW_SPEED", "MESH_TEETH", "MG90S", "MIN_GROOVES", "MIN_GROOVES_PREFERRED", "MIN_WRAP", "MISALIGN", "MKS_DLC32",
    "MOTOR_TORQUE", "MU_BALL_BUSHING", "MU_PRINTED", "MU_RAIL", "MotorTorque", "PEN_MAX", "PULLEY_16T",
    "PULLEY_16T_9", "PULLEY_20T", "PULLEY_20T_9", "PULLEYS", "PulleySpec", "RACK_SPAN", "SAFETY", "SAG_LIMIT",
    "SEAL_DRAG", "SERVOS", "SERVO_FRACTION", "SG90", "SKR_MINI_E3_V3", "ServoSpec", "TOOTH_IDLER_OD", "VORON_HZ",
    "VORON_SPAN", "board", "cd_tolerance", "foot", "gt2_belt", "horn", "idler", "motor_torque", "pulley", "servo",
    "stock_lengths", "teeth_factor", *BUMPONS, *(f"KEYSTONE_FOOT_{n}" for n in KEYSTONE_FEET),
]
```

  `ITEMS` here is separate from `data.ITEMS`; `drive_data.ITEMS` names it in the catalog. `FootSpec`'s and `BoardSpec`'s `None` fields are left out of `values()` (it keeps `Quantity` fields only).

- [ ] **Step 5: The package, catalog, replies and materials.**
  - `src/aicad/parts/__init__.py`: `from aicad.parts import drive_data` and `from aicad.parts.drive_data import *  # noqa: F403`, its `__all__` extended by `drive_data.__all__` and `"drive_data"`, `"B695"`, `"F695"`. (Task 3 adds the part classes.)
  - `src/aicad/catalog/__init__.py` `all_items()`:

```python
def all_items() -> list[object]:
    """The catalog's items, then the bought-in parts' (`aicad.parts.data.ITEMS`, D1; `aicad.parts.drive_data.ITEMS`,
    G2b), read when called: the catalog never imports `aicad.parts` while it loads."""
    from aicad.parts.data import ITEMS as BOUGHT_IN
    from aicad.parts.drive_data import ITEMS as DRIVES

    return [*ITEMS, *BOUGHT_IN, *DRIVES]
```

  - `src/aicad/replies.py`, the "your own:" lines by kind (after `"screwdriver"` :486):

```python
    "pulley": ['your own: Pulley(spec=PulleySpec(name="GT2_24T_6", teeth=24, belt=6*mm, bore=8*mm, pd=15.28*mm, '
               'od=14.77*mm, face=7*mm, flange_d=19*mm, flange_t=1*mm, hub_d=18*mm, hub_l=7*mm, grub_z=3.5*mm, '
               'source="your pulley\'s drawing"))'],
    "idler": ['your own: Idler(spec=IdlerSpec(name="MY_IDLER", teeth=20, belt=6*mm, bore=5*mm, od=12.22*mm, '
              'face=7*mm, flange_d=18*mm, flange_t=1*mm, source="..."))  (a stack of bearings: mech.Idler([...]))'],
    "belt": ["your own: mech.Belt([...], width=6*mm)  (GT2 6 and 9mm; another profile is not modelled)"],
    "servo": ['your own: Servo(spec=dataclasses.replace(parts.SG90, name="MY_SERVO", hole_pitch=28*mm, '
              'source="your servo\'s drawing"))'],
    "horn": ['your own: ServoHorn(spec=dataclasses.replace(parts.horn("single"), arm=15*mm))'],
    "foot": ['your own: Foot(spec=FootSpec(name="MY_FOOT", family="cylinder", d=15*mm, h=5*mm, source="..."))'],
    "board": ['your own: Board(spec=BoardSpec(name="my_board", length=60*mm, width=55*mm, thickness=1.6*mm, '
              'hole_d=3.2*mm, parts_h=14*mm, holes=((3.5*mm, 3.5*mm), ...), source="your board\'s drawing"))'],
```

  - `src/aicad/process.py` `MATERIALS`, after `rolling_bearing`:

```python
    # typical: a GT2 belt's 11.0 g/m (ISC's Gates 2MGT-06 weights) over its 6 x 1.38mm section (G2b)
    "gt2_belt": 1.33,
    # typical: polyurethane and Buna-S bumpers, 1.1 to 1.2 (G2b: aicad.parts.Foot)
    "rubber": 1.10,
```

- [ ] **Step 6: Run the tests:** `uv run pytest tests/parts/test_drive_data.py tests/parts/test_drive_catalog.py tests/parts -q`. Expected: all pass. If `tests/parts/test_catalog.py` pins a count of items or of "your own:" kinds, the new items may change it: such an edit is in scope only if it is a count; stop and report anything else.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/parts/ src/aicad/catalog/__init__.py src/aicad/replies.py src/aicad/process.py tests/parts/test_drive_data.py tests/parts/test_drive_catalog.py
git commit -m "G2b Task 2: aicad.parts drive data (GT2 pulleys, idlers, belt and the Gates rules; SG90/MG90S and horns; Bumpon and Keystone feet; four controller boards; NEMA 17 torque; the sizing constants), each sourced or labelled; 695/F695; the catalog finds them

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 3: Pulleys, idlers, servos, horns, feet and boards as parts (model: sonnet)

**Files:**
- Create: `src/aicad/parts/drives.py` (`Pulley`, `Idler`), `src/aicad/parts/servos.py` (`Servo`, `ServoHorn`), `src/aicad/parts/boards.py` (`Board`, `Foot`), `tests/parts/test_drive_bodies.py`.
- Modify: `src/aicad/parts/motors.py` (`Nema.__init__` :37-40 takes `torque=`, `inertia=`), `src/aicad/parts/__init__.py` (the six classes, `__all__`), `src/aicad/process.py` (`MATERIALS["servo"]`, fitted).

**Interfaces:**
- *Consumes:* Task 2's specs and lookups (`pulley`, `idler`, `servo`, `horn`, `foot`, `board`, `PulleySpec`, `IdlerSpec`, `ServoSpec`, `HornSpec`, `FootSpec`, `BoardSpec`), `aicad.parts.data._plain`, `set_screw`; `Box`, `Cylinder`, `Holes`, `Datum`, `hole.clearance`, `xyz`.
- *Produces:* `Pulley(teeth=None, bore=None, belt=None, **params)` (param `spec: PulleySpec = PULLEY_20T`), ports `bore` (on the axis at the hub's end, n −z), `belt` (on the axis at the face's mid-plane, n +z, hardware the spec), `grub_a`, `grub_b` (on the hub's surface at `grub_z`, at 0 and 90deg, n radial, hardware `set_screw(spec.grub)`); `Idler(teeth=20, bore=None, belt=None)` (param `spec: IdlerSpec = IDLER_20T`), ports `bore` (the bottom flange's underside, n −z), `belt` (the face's mid-plane, n +z, hardware the spec), `top`; `Servo(name=None)` (param `spec: ServoSpec = SG90`), ports `tabs` (the tab holes, hardware `M2`), `shaft` (the spline's top on the output axis, n +z), `base` (n −z); `ServoHorn(servo=None, style=None)` (param `spec: HornSpec`), ports `hub` (n −z, onto the servo's `shaft`), `tip` (the first arm's end, n along the arm); `Foot(name=None)` (param `spec: FootSpec`), ports `base` (the mounting face, n +z) and, on a screw foot, `screw` (the counterbore's floor, n −z, hardware its screw); `Board(name=None)` (param `spec: BoardSpec = ARDUINO_UNO`), ports `mounting` (the holes, hardware `M3`), `top` (a frame on the board's top, n +z), `bottom` (its underside, `load="up"`); `Nema(size, length, torque=None, inertia=None)`.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_drive_bodies.py`:

```python
"""The drive's bought-in parts as parts (G2b Task 3, spec §1): each builds one valid solid, process "none" with a
material; the drawing's extents; ports where the belt, the shaft and the screws are."""
import pytest

from aicad import Assembly, N, build, g, joint, m, mm
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, is_valid, solids_of, volume
from aicad.parts import Board, Foot, Idler, Nema, Pulley, Servo, ServoHorn
from aicad.parts import drive_data as dd
from aicad.process import MATERIALS


def _box(part) -> tuple:
    return tuple(round(c, 3) for c in bounds(evaluate(part).body.shape))


PARTS = [Pulley(20), Pulley(16), Pulley(20, belt=9 * mm), Idler(20), Idler(None), Idler(16), Servo("SG90"),
         Servo("MG90S"), ServoHorn("SG90", "single"), ServoHorn("SG90", "cross"), Foot("SJ5027"), Foot("SJ5023"),
         Foot("720"), Board("arduino_uno"), Board("eibotboard"), Board("skr_mini_e3_v3"), Board("mks_dlc32")]


@pytest.mark.parametrize("part", PARTS, ids=lambda p: f"{type(p).__name__}-{p.spec.name}")
def test_each_builds_one_valid_solid_bought_in(part):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    assert part.process == "none" and part.material in ("aluminium_6061", "servo", "nylon", "rubber", "fr4")
    result = build(part)
    assert result.ok and not [d for d in result.diagnostics if d.level == "warning"], [
        d.message for d in result.diagnostics]


def test_the_20t_pulley():
    x0, y0, z0, x1, y1, z1 = _box(Pulley(20))
    assert (x0, x1, z0, z1) == (-8.0, 8.0, 0.0, 14.5)  # hub 5.5 + flange 1 + face 7 + flange 1, Ø16
    built = evaluate(Pulley(20))
    belt = port_frame(built, built.part.belt)
    assert tuple(round(c, 6) for c in belt.origin) == (0.0, 0.0, 10.0) and tuple(belt.n) == (0.0, 0.0, 1.0)
    assert built.part.belt.hardware is dd.PULLEY_20T
    grub = port_frame(built, built.part.grub_a)
    assert tuple(round(c, 6) for c in grub.origin) == (8.0, 0.0, 3.25) and str(built.part.grub_a.hardware) == "M3 set screw"


def test_idlers():
    assert _box(Idler(20))[2:6:3] == (0.0, 8.5) and _box(Idler(20))[0] == -9.0  # 6.5 + 2 x 1, flanges Ø18
    assert _box(Idler(None))[0] == -9.0 and Idler(20, bore=5 * mm).spec.bore == 5 * mm


def test_the_sg90():
    x0, y0, z0, x1, y1, z1 = _box(Servo("SG90"))
    assert (round(x1 - x0, 3), y1 - y0, z0, z1) == (32.3, 12.2, 0.0, 30.3)  # tabs across, shaft top 30.3
    built = evaluate(Servo("SG90"))
    shaft = port_frame(built, built.part.shaft)
    assert tuple(round(c, 6) for c in shaft.origin) == (0.0, 0.0, 30.3)  # the output axis is the origin's
    holes = port_frame(built, built.part.tabs)
    xs = sorted(round(p[0], 3) for p in holes.points)
    assert round(xs[1] - xs[0], 3) == 27.1  # MCAD's 27.1, not the probe's 27.5
    mass = volume(built.body.shape) / 1000 * MATERIALS["servo"]
    assert mass == pytest.approx(9.0, abs=0.2)  # TowerPro's 9g: the fitted effective density


def test_the_horn_seats_on_the_shaft():
    class Lift(Assembly):
        def build(self):
            self.servo = Servo("SG90")
            self.horn = ServoHorn("SG90", "single")
            joint(self.servo.shaft, self.horn.hub)

    built = evaluate(Lift())
    tip = port_frame(built, built.part.horn.tip)
    assert round(tip.origin[0], 3) == 12.0 and round(tip.origin[2], 3) >= 30.3  # the arm 12mm out, above the shaft


def test_feet():
    assert _box(Foot("SJ5027"))[2:6:3] == (-7.9, 0.0)  # hangs below its mounting face
    assert _box(Foot("SJ5023"))[0] == -10.3
    built = evaluate(Foot("720"))
    screw = port_frame(built, built.part.screw)
    assert round(screw.origin[2], 3) == -1.7 and built.part.screw.hardware.name == "M3"


def test_boards():
    x0, y0, z0, x1, y1, z1 = _box(Board("eibotboard"))
    assert (round(x1 - x0, 3), z0, z1) == (56.896, 0.0, 11.6)  # 1.6 board + 10 components
    built = evaluate(Board("eibotboard"))
    pattern = port_frame(built, built.part.mounting)
    assert sorted({round(abs(p[0]), 3) for p in pattern.points}) == [24.13]
    assert built.part.mounting.hardware.name == "M3" and built.part.bottom.load is not None


def test_nema_takes_a_datasheet():
    motor = Nema(17, 40 * mm, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2)
    assert motor.spec.torque.holding == 0.45 * N * m and Nema(17).spec.torque.holding.to(N * m) == pytest.approx(0.48)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/parts/test_drive_bodies.py -q` gives `ImportError: cannot import name 'Board' from 'aicad.parts'`.

- [ ] **Step 3: `drives.py`:**

```python
"""GT2 pulleys and idlers (G2b spec §1): `Pulley` and `Idler`, bought-in parts with sourced dimensions
(`aicad.parts.drive_data`); a `mech.Belt` wraps them by their `belt` port. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.parts.data import _plain, set_screw
from aicad.parts.drive_data import IDLER_20T, PULLEY_20T, IdlerSpec, PulleySpec, idler, pulley


class Pulley(Part):
    """A GT2 pulley (`Pulley(20)`, `Pulley(16, belt=9*mm)`; 5mm bore): its axis along z, from the hub's end at z = 0
    through the hub, a flange, the toothed face and a flange. Ports: `bore` (on the axis at the hub's end, n −z:
    `joint(self.motor.shaft, self.pulley.bore)` seats the hub on the motor's boss), `belt` (on the axis at the face's
    mid-plane, n +z, hardware the spec: what a `mech.Belt` reads), `grub_a`, `grub_b` (the two set screws' sockets on
    the hub, 90deg apart, n outward, hardware an M3 set screw (M4 on the 9mm 20T): `reach([self.pulley.grub_a,
    self.pulley.grub_b])`). The teeth are its OD's cylinder (the tips, Misumi's OD), not cut."""

    process = "none"
    material = "aluminium_6061"
    spec: PulleySpec = PULLEY_20T

    def __init__(self, teeth=None, bore=None, belt=None, **params):
        if teeth is not None or bore is not None or belt is not None:
            params["spec"] = pulley(20 if teeth is None else teeth, 5 * mm if bore is None else bore,
                                    6 * mm if belt is None else belt)
        super().__init__(**params)

    def build(self):
        s = self.spec
        hub_l, t, face = _plain(s.hub_l), _plain(s.flange_t), _plain(s.face)
        self.hub = Cylinder(_plain(s.hub_d) / 2, hub_l)
        self.flange_a = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, hub_l)
        self.teeth = Cylinder(_plain(s.od) / 2, face).at(0 * mm, 0 * mm, hub_l + t)
        self.flange_b = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, hub_l + t + face)
        self.bore_hole = Holes(_plain(s.bore)).through(self.hub.bottom)
        r, z = _plain(s.hub_d) / 2, _plain(s.grub_z)
        self.bore_frame = Datum.frame(normal="-z")
        self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, hub_l + t + face / 2), normal="+z")
        self.grub_a_frame = Datum.frame(at=(r, 0 * mm, z), normal="+x")
        self.grub_b_frame = Datum.frame(at=(0 * mm, r, z), normal="+y")
        self.port("bore", self.bore_frame)
        self.port("belt", self.belt_frame, hardware=s)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(s.grub))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(s.grub))


class Idler(Part):
    """A GT2 idler on its own bearing (`Idler(20)`, `Idler(None)` smooth, `Idler(20, bore=5*mm)`): its axis along z,
    a flange from z = 0, the face, a flange. Ports `bore` (the bottom flange's underside, n −z), `belt` (the face's
    mid-plane, n +z, hardware the spec), `top` (n +z). A stack of `BallBearing`s is a smooth idler too:
    `mech.Idler([self.b1, self.b2])`."""

    process = "none"
    material = "aluminium_6061"
    spec: IdlerSpec = IDLER_20T

    def __init__(self, teeth=20, bore=None, belt=None, **params):
        if teeth != 20 or bore is not None or belt is not None:
            params["spec"] = idler(teeth, bore, 6 * mm if belt is None else belt)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t, face = _plain(s.flange_t), _plain(s.face)
        self.flange_a = Cylinder(_plain(s.flange_d) / 2, t)
        self.rim = Cylinder(_plain(s.od) / 2, face).at(0 * mm, 0 * mm, t)
        self.flange_b = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, t + face)
        self.bore_hole = Holes(_plain(s.bore)).through(self.flange_a.bottom)
        self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, t + face / 2), normal="+z")
        self.port("bore", self.flange_a.bottom)
        self.port("belt", self.belt_frame, hardware=s)
        self.port("top", self.flange_b.top)
```

  (If `Cylinder(...).at(...)` of a feature does not place it as `Box(...).at(...)` does in `Nema.build`, use `.on(self.<previous>.top)` as the probe's `hw.py` did: `Cylinder(r, h).on(self.hub.top)`.)

- [ ] **Step 4: `servos.py`:**

```python
"""Hobby servos and their horns (G2b spec §1): `Servo` (SG90, MG90S) and `ServoHorn`, its horn as a part of its own
(a `mech.Swing` turns it about the servo's `shaft`). The horn's sizes are assumed: no sourced drawing. Pure Python."""
from aicad.catalog import M2
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import deg, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance
from aicad.parts.data import _plain
from aicad.parts.drive_data import SG90, HornSpec, ServoSpec, horn, servo

import math


class Servo(Part):
    """A micro servo (`Servo("SG90")`, `Servo("MG90S")`): origin on the output shaft's axis at the body's base, +z up
    to the shaft; the body along x (the shaft `shaft_from_end` from its −x end), the tabs across x at `tab_under`, the
    spline's boss up to `shaft_h`. Ports `tabs` (the two tab holes, M2: the drawn Ø2.0 taken as M2's close
    clearance, 2.2mm, so `screw_fits` and `reach` take them), `shaft` (the spline's top on the axis, n +z:
    `joint(self.servo.shaft, self.horn.hub)`), `base` (n −z). The tab's height spreads 15.9 to 17mm across makers
    (`spec.tab_under.tolerance`): slot or clear the holes. Its material is `servo`, an effective density: the body
    weighs the SG90's 9g."""

    process = "none"
    material = "servo"
    spec: ServoSpec = SG90

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = servo(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, W, end = _plain(s.body_l), _plain(s.body_w), _plain(s.shaft_from_end)
        xc = L / 2 - end  # the body's middle along x, from the shaft
        self.body = Box(L, W, _plain(s.case_h)).at(xc, 0 * mm, 0 * mm)
        self.tab_bar = Box(_plain(s.tabs_l), W, _plain(s.tab_t)).at(xc, 0 * mm, _plain(s.tab_under))
        self.boss = Cylinder(_plain(s.spline_d) / 2, _plain(s.shaft_h) - _plain(s.case_h)).at(
            0 * mm, 0 * mm, _plain(s.case_h))
        self.tab_plane = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.tab_under) + _plain(s.tab_t)), normal="+z")
        half = _plain(s.hole_pitch) / 2
        self.tab_holes = Holes(clearance(M2, "close"), at=[xyz(x=xc - half, y=0 * mm), xyz(x=xc + half, y=0 * mm)]
                               ).through(self.tab_plane)
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.shaft_h)), normal="+z")
        self.port("tabs", self.tab_holes, hardware=M2)
        self.port("shaft", self.shaft_frame, hardware=s)
        self.port("base", self.body.bottom)


class ServoHorn(Part):
    """A servo's horn (`ServoHorn("SG90", "single" | "double" | "cross")`): origin on its axis where it sits on the
    shaft, a hub up from it, each arm `arm` long from the axis along its angle at the hub's top. Ports `hub` (n −z:
    `joint(self.servo.shaft, self.horn.hub)`) and `tip` (the first arm's end, n along the arm: where a pen's collar
    rides). Assumed sizes (`aicad.parts.drive_data.HORN_ASSUMED`): measure your horn and give `spec=`."""

    process = "none"
    material = "nylon"
    spec: HornSpec = horn("single")

    def __init__(self, servo=None, style=None, **params):
        if style is not None:
            params["spec"] = horn(style)
        super().__init__(**params)

    def build(self):
        s = self.spec
        hub_h, t, arm, w = _plain(s.hub_h), _plain(s.thickness), _plain(s.arm), _plain(s.width)
        self.boss = Cylinder(_plain(s.hub_d) / 2, hub_h)
        for k, a in enumerate(s.arms):
            c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
            setattr(self, f"arm_{k}", Box(arm, w, t).at(arm / 2 * c, arm / 2 * sn, hub_h - t, turn=a * deg))
        self.tip_frame = Datum.frame(at=(arm, 0 * mm, hub_h - t / 2), normal="+x")
        self.port("hub", self.boss.bottom)
        self.port("tip", self.tip_frame)
```

  (A loop of `setattr` records each arm as a feature, `arm_0` ...; if the recording refuses names made in a loop, unroll the styles into explicit `self.arm_0 = ...` lines.)

- [ ] **Step 5: `boards.py`:**

```python
"""Feet and controller boards (G2b spec §1): `Foot` (3M Bumpon self-adhesive, Keystone screw-on) and `Board` (an
Arduino Uno with a CNC shield, the EiBotBoard, BTT SKR Mini E3 V3, MKS DLC32), each with its sourced outline and
holes. Pure Python."""
from aicad.catalog import M3
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.core.xyz import xyz
from aicad.hole import clearance
from aicad.parts.data import _plain
from aicad.parts.drive_data import ARDUINO_UNO, BoardSpec, FootSpec, board, foot

WELL = 8 * mm  # the clear well round each board hole in the components envelope (assumed: an M3 head and its key)


class Foot(Part):
    """A bumper foot (`Foot("SJ5003")`, `Foot("720")`): origin at the face it mounts by, +z into the part it holds,
    its body below (−z). A dome or a cylinder is its d x h envelope; a square a d x d x h block; a Keystone screw-on
    foot a cylinder with its screw's hole and, from its bottom, the counterbore its head sits in. Ports `base` (the
    mounting face, n +z: `joint(self.plate.foot_a, self.feet[0].base)`) and on a screw foot `screw` (the
    counterbore's floor, n −z, hardware its screw)."""

    process = "none"
    material = "rubber"
    spec: FootSpec = foot("SJ5003")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = foot(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        d, h = _plain(s.d), _plain(s.h)
        if s.family == "square":
            self.body = Box(d, d, h).at(0 * mm, 0 * mm, -h)
        else:
            self.body = Cylinder(d / 2, h).at(0 * mm, 0 * mm, -h)
        self.base_frame = Datum.frame(normal="+z")
        self.port("base", self.base_frame, hardware=s)
        if s.family == "screw":
            self.hole = Holes(_plain(s.hole_d)).through(self.body.top)
            self.counterbore = Holes(_plain(s.cb_d), _plain(s.cb_depth)).through(self.body.bottom)
            self.screw_frame = Datum.frame(at=(0 * mm, 0 * mm, -h + _plain(s.cb_depth)), normal="-z")
            self.port("screw", self.screw_frame, hardware=s.screw)


class Board(Part):
    """A controller board (`Board("arduino_uno")`, `"eibotboard"`, `"skr_mini_e3_v3"`, `"mks_dlc32"`): origin at
    its underside's centre, the board up to its thickness, its components envelope `parts_h` above it over the whole
    outline, a Ø8 well round each hole (assumed) so a screw's head and key reach it. Ports `mounting` (the holes,
    M3 close clearance: `joint(self.tray.standoffs, self.board.mounting, turn=0*deg)`, `screw_fits`, `reach`), `top`
    (a frame on the board's top, n +z), `bottom` (its underside, `load="up"`: it rests on standoffs). The envelope is
    solid FR-4, so its mass overstates the board's."""

    process = "none"
    material = "fr4"
    spec: BoardSpec = ARDUINO_UNO

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = board(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t = _plain(s.thickness)
        points = [xyz(x=u, y=v) for u, v in s.pattern()]
        self.slab = Box(_plain(s.length), _plain(s.width), t)
        self.parts = Box(_plain(s.length), _plain(s.width), _plain(s.parts_h)).at(0 * mm, 0 * mm, t)
        self.mounting_holes = Holes(clearance(M3, "close"), at=points).through(self.slab.bottom)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, t), normal="+z")
        self.wells = Holes(WELL, _plain(s.parts_h), at=points).through(self.parts.top)
        self.port("mounting", self.mounting_holes, hardware=M3)
        self.port("top", self.top_frame)
        self.port("bottom", self.slab.bottom, load="up")
```

  (The `xyz` points on `self.slab.bottom` are in the part's own axes: `xyz` resolves them on any face, L1.)

- [ ] **Step 6: `Nema`, the package and the servo's density.** `Nema.__init__(self, size=None, length=None, torque=None, inertia=None, **params)` passes all four to `nema(...)` when any is given. `src/aicad/parts/__init__.py` imports `Pulley`, `Idler` from `drives`, `Servo`, `ServoHorn` from `servos`, `Board`, `Foot` from `boards`, and lists them in `__all__`. Fit `MATERIALS["servo"]`: build `Servo("SG90")`, read its volume (`volume(evaluate(Servo("SG90")).body.shape)`, mm³), and set the density to `9.0 / (volume / 1000)` rounded to two decimals (1.15 while planning: 7.81cm³), with the comment `# typical: an effective density, so Servo("SG90")'s body weighs TowerPro's 9g (G2b; an MG90S reads light: its metal gears)`.

- [ ] **Step 7: Run the tests:** `uv run pytest tests/parts/test_drive_bodies.py tests/parts -q`. Expected: all pass.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/parts/ src/aicad/process.py tests/parts/test_drive_bodies.py
git commit -m "G2b Task 3: Pulley, Idler, Servo, ServoHorn, Foot and Board as bought-in parts with their ports; Nema(torque=, inertia=)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 4: Placement along an axis, `.at(..., axis=)` (model: opus)

**Files:**
- Create: `tests/core/test_at_axis.py`.
- Modify: `src/aicad/core/placement.py` (`Placement` :37-56 gains `axis` and `axes`; `axis_frame` new; `Placeable.at` :203-224 takes `axis=`), `src/aicad/core/part.py` (`Part.at` :485-506 takes `axis=`), `src/aicad/kernel/frames.py` (`Frame.placed` :62-68 takes `axes`), `src/aicad/kernel/evaluate.py` (`placement_frame` :723 and the child placement :1823 pass `placement.axes`), `src/aicad/tree.py` (`placement_record` :40-49: `"axis"` when given), `src/aicad/reference.py` (`frames_text` :430: the section "Laying a part along an axis"), `tests/test_help_frames.py` only if it pins the page's full text (then add the new section's lines; the reason: the new section).

**Interfaces:**
- *Consumes:* nothing new.
- *Produces:* `axis_frame(axis, source=None) -> ((ux, uy, uz), (vx, vy, vz), (nx, ny, nz))`: the part's own x, y, z in the owner's axes; `Placement.axis` (as given, for messages and the tree) and `Placement.axes` (`axis_frame`'s, or None); `Part.at(x, y=None, z=None, turn=None, *, axis=None)`; `Placeable.at(..., axis=None)`; `Frame.placed(offset, lift, turn, axes=None)`.

- [ ] **Step 1: Write the failing tests.** `tests/core/test_at_axis.py`:

```python
"""Placement along an axis (G2b Task 4, spec §5, §9.2): `.at(x, y, z, axis="+y")` lays the part's own +z along the
named axis, its +x the first of +x, +y, +z not parallel to it, `turn` right-handed about the axis from there."""
import pytest

from aicad import Assembly, Cylinder, Part, deg, mm
from aicad.core.graph import ModelError
from aicad.core.placement import axis_frame
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds
from aicad.parts import Nema, Rod, Servo


@pytest.mark.parametrize("axis, frame", [
    ("+z", ((1, 0, 0), (0, 1, 0), (0, 0, 1))),
    ("+y", ((1, 0, 0), (0, 0, -1), (0, 1, 0))),
    ("-y", ((1, 0, 0), (0, 0, 1), (0, -1, 0))),
    ("+x", ((0, 1, 0), (0, 0, 1), (1, 0, 0))),
    ("-x", ((0, 1, 0), (0, 0, -1), (-1, 0, 0))),
    ("-z", ((1, 0, 0), (0, -1, 0), (0, 0, -1))),
])
def test_the_stated_reference(axis, frame):
    got = axis_frame(axis)
    assert [tuple(round(c, 12) + 0.0 for c in v) for v in got] == [tuple(float(c) for c in v) for v in frame]


def test_a_direction_is_normalised():
    u, v, n = axis_frame((1, 1, 0))
    assert n == pytest.approx((2 ** -0.5, 2 ** -0.5, 0)) and u == pytest.approx((2 ** -0.5, -(2 ** -0.5), 0))


class Laid(Assembly):
    """A rod, a NEMA 17 and an SG90 laid along +y (the spec's example in `aicad help frames`)."""

    def build(self):
        self.rod = Rod(8 * mm, length=100 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="+y")
        self.motor = Nema(17).at(60 * mm, 0 * mm, 30 * mm, axis="+y")
        self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=90 * deg)


@pytest.fixture(scope="module")
def laid():
    return evaluate(Laid())


def test_a_rod_laid_along_y_lies_along_y(laid):
    """Spec §9.2: Rod(...).at(..., axis="+y") lies along y."""
    x0, y0, z0, x1, y1, z1 = (round(c, 6) for c in bounds(laid.children["rod"].body.shape))
    assert (x0, x1, y0, y1, z0, z1) == (-4.0, 4.0, 0.0, 100.0, 16.0, 24.0)


def test_the_motors_shaft_points_along_y(laid):
    tip = port_frame(laid, laid.part.motor.shaft_tip)
    assert tuple(round(c, 9) + 0.0 for c in tip.n) == (0.0, 1.0, 0.0)
    assert round(bounds(laid.children["motor"].body.shape)[1], 3) == -40.0  # its body behind the face, along -y


def test_turn_is_about_the_axis_from_the_reference(laid):
    shaft = port_frame(laid, laid.part.servo.shaft)
    assert tuple(round(c, 9) + 0.0 for c in shaft.n) == (0.0, 1.0, 0.0)  # the servo's +z along +y
    base = port_frame(laid, laid.part.servo.base)
    # turned 90deg about +y from x: the part's +x goes to -z, its +y (−z before the turn) to −x
    assert tuple(round(c, 9) + 0.0 for c in base.n) == (0.0, -1.0, 0.0)


def test_a_feature_takes_axis_too():
    class Peg(Part):
        def build(self):
            self.peg = Cylinder(5 * mm, 20 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x")

    x0, y0, z0, x1, y1, z1 = (round(c, 6) for c in bounds(evaluate(Peg()).body.shape))
    assert (x0, x1, y0, y1) == (0.0, 20.0, -5.0, 5.0)


def test_axis_plus_z_is_no_axis():
    a, b = Rod(8 * mm, length=50 * mm), Rod(8 * mm, length=50 * mm)

    class Two(Assembly):
        def build(self):
            self.a = a.at(0 * mm, 0 * mm, 0 * mm)
            self.b = b.at(20 * mm, 0 * mm, 0 * mm, axis="+z")

    built = evaluate(Two())
    ba, bb = bounds(built.children["a"].body.shape), bounds(built.children["b"].body.shape)
    assert [round(x - y, 9) for x, y in zip(bb, ba)] == [20.0, 0.0, 0.0, 20.0, 0.0, 0.0]


def test_a_bad_axis_names_the_six():
    with pytest.raises(ModelError) as exc:
        Rod(8 * mm, length=50 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="up")
    assert exc.value.code == "bad-feature-args"
    assert "axis is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got 'up'" in exc.value.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/core/test_at_axis.py -q` gives `ImportError: cannot import name 'axis_frame'`.

- [ ] **Step 3: The pure side.** In `src/aicad/core/placement.py`:

```python
AXIS_NAMES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
              "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}


def axis_frame(axis, source: str | None = None) -> tuple[tuple, tuple, tuple]:
    """The part's own x, y and z laid along `axis` (G2b spec §5), in the owner's axes: z the axis (a name `"+x"` ...
    `"-z"`, or a direction (x, y, z)); x the first of +x, +y, +z not parallel to it, made square to it; y = z × x.
    So "+z" is no change, "+y" puts the part's +y down (−z), "+x" its +x along +y."""
    if isinstance(axis, str) and axis in AXIS_NAMES:
        n = AXIS_NAMES[axis]
    elif (isinstance(axis, (tuple, list)) and len(axis) == 3
          and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in axis) and any(c != 0 for c in axis)):
        length = sum(c * c for c in axis) ** 0.5
        n = tuple(c / length for c in axis)
    else:
        raise ModelError(f"axis is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                         f"{value_text(axis)}", code="bad-feature-args", source=source)
    for ref in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        d = sum(r * c for r, c in zip(ref, n))
        if abs(d) < 1 - 1e-9:
            u = tuple(r - d * c for r, c in zip(ref, n))
            length = sum(c * c for c in u) ** 0.5
            u = tuple(c / length for c in u)
            break
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return u, v, n
```

  `Placement` gains, after `point`: `axis: object = None  # G2b: the axis as given (a name or a direction)` and `axes: tuple | None = None  # G2b: axis_frame(axis): the part's own x, y, z in the ref's frame`, and its docstring a sentence: "`axes` (G2b, `.at(..., axis=)`) turns the placed thing so its own (x, y, z) lie on `axes` before `turn` turns it about its own z". `Placeable.at(self, x, y=None, z=None, turn=None, *, axis=None)` and `Part.at(...)` (same signature) compute `axes = None if axis is None else axis_frame(axis, source)` and pass `axis=axis, axes=axes` into the `Placement(...)` they make (with a `Pose` too: its u, v, n and turn, then the axis).

- [ ] **Step 4: The kernel.** `Frame.placed`:

```python
    def placed(self, offset: tuple[float, float] = (0.0, 0.0), lift: float = 0.0, turn: float = 0.0,
               axes: tuple | None = None) -> "Frame":
        """The frame a placement puts a thing in (spec §3.3): the origin
        moved `offset` along u and v and `lift` along n; with `axes` (G2b,
        `.at(..., axis=)`), its u, v, n laid on those directions given in
        this frame's (u, v, n); then turned `turn` degrees about n."""
        if offset == (0.0, 0.0) and lift == 0 and turn == 0 and axes is None:
            return self
        frame = Frame(self.point(offset[0], offset[1], lift), self.u, self.v, self.n)
        if axes is not None:
            basis = (self.u, self.v, self.n)
            u, v, n = (tuple(sum(a[i] * basis[i][k] for i in range(3)) for k in range(3)) for a in axes)
            frame = Frame(frame.origin, u, v, n)
        return frame.turned(turn)
```

  `evaluate.py:723` becomes `return base.placed(offset, placement.lift, placement.turn, placement.axes)` and `:1823` `target = target.placed(offset, placement.lift, placement.turn, placement.axes)`. `tree.placement_record`'s `"at"` record gains `"axis": placement.axis` (a name, or a list) when it is not None.

- [ ] **Step 5: The help.** In `reference.frames_text()`, after the placement section, a section:

```
Laying a part along an axis
  .at(x, y, z, axis="+y") lays the part's own +z along +y ("+x" ... "-z", or a direction (x, y, z)); its +x goes to
  the first of +x, +y, +z that is not parallel to the axis; turn= turns it about the axis, right-handed, from there
    axis   the part's +x   +y     +z
    +x     +y              +z     +x
    -x     +y              -z     -x
    +y     +x              -z     +y
    -y     +x              +z     -y
    +z     +x              +y     +z
    -z     +x              -y     -z
  self.rod = Rod(8*mm, length=100*mm).at(0*mm, 0*mm, 20*mm, axis="+y")       # y 0 to 100mm
  self.motor = Nema(17).at(60*mm, 0*mm, 30*mm, axis="+y")                     # shaft toward +y, body behind it
  self.servo = Servo("SG90").at(-60*mm, 0*mm, 30*mm, axis="+y", turn=90*deg)  # shaft toward +y
```

  The table's rows are computed from `axis_frame` (never typed: a row is `axis_frame(name)` named by direction), and the three snippet lines are `Laid`'s, the test's assembly (`tests/core/test_at_axis.py` builds them).

- [ ] **Step 6: Run the tests:** `uv run pytest tests/core/test_at_axis.py tests/core tests/test_help_frames.py tests/kernel/test_frames.py -q` (whichever of these files exist). Expected: all pass.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/core/placement.py src/aicad/core/part.py src/aicad/kernel/frames.py src/aicad/kernel/evaluate.py src/aicad/tree.py src/aicad/reference.py tests/core/test_at_axis.py
git commit -m "G2b Task 4: .at(..., axis=) lays a part's own +z along an axis from a stated reference, turn about it; aicad help frames shows a rod, a NEMA and a servo laid along y

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 5: `mech.Belt`: solving at the pitch line, and the band (model: opus)

**Files:**
- Create: `src/aicad/kits/mech/belt_path.py` (pure: the 2D solver), `src/aicad/kits/mech/belt.py` (pure: `Belt`, `Idler`, `BeltError`, `WrapSpec`, `Wrap`), `src/aicad/kernel/belts.py` (frames, `solve_belt`, `band_shape`, `band_step`), `tests/mech/test_belt_path.py`, `tests/mech/test_belt.py`.
- Modify: `src/aicad/kernel/evaluate.py` (`evaluate` :1847: `_belt_steps(part, built)` before `return built`), `src/aicad/kits/mech/__init__.py` (exports `Belt`, `BeltError`, `Idler`; the docstring's paragraph on belts), `src/aicad/diagnostics.py` (`STOPPING`: `bad-belt`, after `"bad-part"`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (a `bad-belt` line after `bad-part`'s: "`bad-belt` (error): a belt that cannot be solved: fewer than two wraps, crossing spans, a wrap or a clamp off the belt's plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps (G2b)").

**Interfaces:**
- *Consumes:* Task 2's `gt2_belt`, `BeltSpec` (`thickness`, `pitch_height`, `width`); Task 3's `Pulley`, `Idler`, `BallBearing` ports (`belt`, `centre`); `mech.Slide` (`moving`); `port_frame`, `Built`, `TaggedShape`, `TagTable`, `Tag`, `FaceKey`.
- *Produces:* `belt_path`: `Circle2`, `Point2`, `Span2`, `Arc2`, `Path2` (`.length`, `.pieces()`), `PathError`, `tangent`, `solve(wraps, ends)`, `crossing(path)`, `wrap_degrees(path)`, `teeth_in_mesh(arc_deg, teeth)`; `belt`: `Belt(wraps, *, ends=None, closed=False, width=6*mm, tensioner=None, lockable=True)` (a `Part`, `.wraps .ends .closed .spec .tensioner .lockable .source .wrap_parts .end_owners`, class attribute `solved_by_owner = True`), `Wrap(parts, sense, spec)` (`.part`), `WrapSpec(kind, teeth, od, pd, face, flanged, flange_h, loaded, label)`, `Idler(stack)`, `BeltError` (`bad-belt`), `SENSES`; `kernel.belts`: `Plane` (`.to2 .to3 .dir2 .dir3 .off`), `End(port, point, direction, engagement, owner)`, `Solved` (`.length .purchase .arc_deg(i) .teeth(i) .side(i) .spans3()`, fields `belt, plane, path, circles, ends, tooth_side, thickness, pitch_height, width`), `wrap_frame(node, wrap, moves=None)`, `end_exits(node, port, moves=None)` (Task 7 extends it to clamp slots), `solve_belt(node, belt, moves=None) -> Solved`, `band_shape(solved)`, `band_built(belt, shape, key=None) -> Built`, `band_step(built, belt)`; `PLANE_TOL = 0.5`, `AXIS_TOL = 0.25`, `ENGAGED_PLAIN = 12.0`.

The code below was run while planning (Measured 2; these tests passed against it in a copy of `src/`).

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_belt_path.py`:

```python
"""The belt's path at its pitch line (G2b Task 5, spec §2): tangent spans and arcs from the wraps' pitch circles and the
clamps' points; wrap from the path's tangents; Gates' teeth in mesh; crossing spans and wraps too close refused."""
import math

import pytest

from aicad.kits.mech.belt_path import Circle2, PathError, Point2, solve, teeth_in_mesh, wrap_degrees

R = 20 * 2 / math.pi / 2  # a 20T pulley's pitch radius, 6.366mm


def test_a_closed_loop_round_two_20t_pulleys_is_2c_plus_pi_pd():
    path = solve([Circle2((0.0, 0.0), R, 1), Circle2((100.0, 0.0), R, 1)], None)
    assert path.length == pytest.approx(240.0, abs=1e-9) and path.closed
    assert wrap_degrees(path) == pytest.approx([180.0, 180.0])
    assert [teeth_in_mesh(a, 20) for a in wrap_degrees(path)] == [10, 10]


def test_an_open_belt_from_clamp_to_clamp():
    """The carriage's clamps on the top run at x 150 and 180; the motor at 0, the idler at 300."""
    path = solve([Circle2((0.0, 0.0), R, 1), Circle2((300.0, 0.0), R, 1)],
                 (Point2((150.0, R)), Point2((180.0, R))))
    assert [round(s.length, 9) for s in path.spans] == [150.0, 300.0, 120.0]
    assert path.length == pytest.approx(570 + 2 * math.pi * R)
    assert wrap_degrees(path) == pytest.approx([180.0, 180.0])
    assert path.spans[0].direction == pytest.approx((-1.0, 0.0)) and path.spans[2].direction == pytest.approx((-1, 0))


def test_a_belt_leaving_a_20t_at_a_right_angle_has_5_teeth():
    """Spec §9.2's geometry: 90deg of wrap on a 20T is 5 teeth in mesh (Gates' x0.8)."""
    path = solve([Circle2((0.0, 0.0), R, -1), Circle2((R + 6.0, -200.0), 6.0, 1)],
                 (Point2((-80.0, R)), Point2((R + 56.0, -206.0))))
    assert wrap_degrees(path) == pytest.approx([90.0, 90.0])
    assert teeth_in_mesh(wrap_degrees(path)[0], 20) == 5


@pytest.mark.parametrize("arc, teeth, n", [(180, 20, 10), (90, 20, 5), (108, 20, 6), (135, 16, 6), (134.9, 16, 5)])
def test_gates_teeth_in_mesh(arc, teeth, n):
    assert teeth_in_mesh(arc, teeth) == n


def test_three_wraps_take_each_wrap_from_the_tangents():
    """An omega round a motor pulley: the belt turns back by the motor's wrap what the two idlers turn it."""
    path = solve([Circle2((-20.0, 15.0), 6.0, -1), Circle2((0.0, 0.0), R, 1), Circle2((20.0, 15.0), 6.0, -1)],
                 (Point2((-150.0, 15.0 + 6.0 + 0.0)), Point2((150.0, 15.0 + 6.0))))
    degrees = wrap_degrees(path)
    assert degrees[1] == pytest.approx(degrees[0] + degrees[2]) and degrees[0] == pytest.approx(degrees[2])


def test_crossing_spans_are_refused():
    with pytest.raises(PathError, match="cross"):
        solve([Circle2((0.0, 0.0), R, 1), Circle2((100.0, 0.0), R, -1)], None)


def test_wraps_too_close_are_refused():
    with pytest.raises(PathError, match="too close"):
        solve([Circle2((0.0, 0.0), R, 1), Circle2((5.0, 0.0), R, -1)], None)


def test_one_wrap_is_refused():
    with pytest.raises(PathError, match="two pulleys or idlers at least"):
        solve([Circle2((0.0, 0.0), R, 1)], (Point2((50.0, R)), Point2((60.0, -R))))
```

`tests/mech/test_belt.py`:

```python
"""mech.Belt (G2b Task 5, spec §2, §7, §9.2): declared by its wraps and ends, solved at the pitch line once its
assembly is placed, its band a child; an open belt's length to cut, a closed loop's path; bad-belt at the line."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kernel.belts import band_shape, solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of
from aicad.kits import mech
from aicad.kits.mech import BeltError
from aicad.parts import BallBearing, Idler, Pulley

R = 20 * 2 / math.pi / 2  # the 20T pulley's pitch radius
PLANE = 10 * mm  # Pulley(20)'s belt mid-plane: hub 5.5 + flange 1 + half its 7mm face


class Carriage(Part):
    """A block over the top run, its two clamp frames on the run at the pitch line (x 135 and 165), each u toward
    its next wrap (clamp_a's toward the motor at −x, clamp_b's toward the idler at +x)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Axis(Assembly):
    """A 20T motor pulley at the origin, a 20T toothed idler 300mm along x on the pulley's belt plane, an open belt
    clamped at the carriage."""

    idler_z = 5.75 * mm  # Idler(20)'s belt mid-plane at 1 + 3.25 over its base: 10mm

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z)
        self.carriage = Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), width=6 * mm)


class Loop(Assembly):
    """Two 20T pulleys 100mm apart and a closed loop round them."""

    def build(self):
        self.a = Pulley(20)
        self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
        self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True)


@pytest.fixture(scope="module")
def axis():
    return evaluate(Axis())


def test_an_open_belt_solves_its_length(axis):
    """Spec §9.2: an open belt solves its length: 135 + 300 + 135 + two half turns of 40mm, then two 12mm clamps."""
    solved = solve_belt(axis, axis.part.belt)
    assert solved.length == pytest.approx(610.0, abs=1e-6)
    assert solved.purchase == 634.0 and [round(solved.arc_deg(i), 6) for i in (0, 1)] == [180.0, 180.0]
    assert [solved.teeth(i) for i in (0, 1)] == [10, 10] and solved.side(1) == "teeth"


def test_the_band_is_a_child_on_the_pitch_line(axis):
    band = axis.children["belt"].body.shape
    assert is_valid(band) and len(solids_of(band)) == 1
    x0, y0, z0, x1, y1, z1 = (round(c, 3) for c in bounds(band))
    assert (z0, z1) == (7.0, 13.0)  # 6mm wide about the plane at z 10
    assert x0 == pytest.approx(-(R + 1.38 - 1.004), abs=1e-3)  # the back's outside on the motor pulley
    assert axis.part.belt.process == "none" and axis.part.belt.material == "gt2_belt"
    result = build(Axis())
    assert result.ok, [d.message for d in result.diagnostics]


def test_a_closed_loop_is_its_path():
    built = evaluate(Loop())
    solved = solve_belt(built, built.part.belt)
    assert solved.length == pytest.approx(240.0, abs=1e-6) and solved.purchase == pytest.approx(240.0)


def test_a_bearing_stack_is_a_smooth_idler_on_the_back():
    class Pressed(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            down = -R * mm - 4.876 * mm  # its rim pressed 2mm up into the bottom run's back
            self.stack = BallBearing("F695").at_each([(150 * mm, down, 6 * mm), (150 * mm, down, 10 * mm)])
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.stack, "cw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    built = evaluate(Pressed())
    solved = solve_belt(built, built.part.belt)
    assert solved.side(1) == "back" and solved.circles[1].r == pytest.approx(13 / 2 + 1.38 - 1.004)


@pytest.mark.parametrize("make, words", [
    (lambda s: mech.Belt([(s.pulley, "ccw")], closed=True), "two pulleys or idlers at least"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")], closed=True, ends=(s.carriage.clamp_a,
                                                                                    s.carriage.clamp_b)),
     "a closed loop has no clamps"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")]), "give ends=(clamp_a, clamp_b)"),
    (lambda s: mech.Belt([(s.pulley, "up"), (s.idler, "ccw")], closed=True), "(part, \"ccw\" or \"cw\")"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")], ends=(s.carriage.block.top, s.carriage.clamp_b)),
     "a belt's end 0 is a clamp's frame"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.carriage, "ccw")], closed=True), "a belt wraps a Pulley, an Idler"),
])
def test_a_belt_that_cannot_be_declared_is_bad_belt(make, words):
    class Bad(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z)
            self.carriage = Carriage()
            self.belt = make(self)

    result = build(Bad())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and words in errors[0].message, [d.message for d in errors]
    assert errors[0].source and "test_belt" in errors[0].source


@pytest.mark.parametrize("attrs, words", [
    ({"idler_z": 0 * mm}, "is off the belt's plane (5.75mm from"),
])
def test_a_belt_that_cannot_be_solved_is_bad_belt(attrs, words):
    result = build(type("Off", (Axis,), attrs)())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and words in errors[0].message, [d.message for d in errors]


def test_crossing_spans_and_a_toothed_wrap_on_the_back_are_bad_belt():
    class Eight(Loop):
        def build(self):
            self.a = Pulley(20)
            self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "cw")], closed=True)

    errors = [d for d in build(Eight()).diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and "toothed but runs on the belt's back" in errors[0].message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_belt_path.py tests/mech/test_belt.py -q` gives `ModuleNotFoundError: No module named 'aicad.kits.mech.belt_path'`.

- [ ] **Step 3: The solver.** `src/aicad/kits/mech/belt_path.py`:

```python
"""A belt's path at its pitch line, in its own plane (G2b spec §2): the tangent spans between its wraps' pitch circles
and its clamps' points, and an arc on each wrap. Pure 2D geometry, in mm and radians: `aicad.kernel.belts` gives it
the circles and points from the wraps' and clamps' frames, and turns the path back into 3D.

A wrap's `sense` is +1 when the belt goes round it counterclockwise (seen from the plane's normal), -1 clockwise: the
wrap's centre lies on the belt's left for +1, on its right for -1. An open belt runs from its first end through its
wraps in order to its second end; a closed one round its wraps and back to the first.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

EPS = 1e-9


class PathError(ValueError):
    """A path that cannot be solved; `aicad.kits.mech.belt` turns it into `bad-belt` at the belt's line."""


@dataclass(frozen=True)
class Circle2:
    """A wrap's pitch circle: `centre` (x, y), radius `r` (mm), `sense` +1 counterclockwise, -1 clockwise."""

    centre: tuple
    r: float
    sense: int


@dataclass(frozen=True)
class Point2:
    """A clamp's point at the pitch line (x, y), and its exit `direction` (a unit vector, or None)."""

    point: tuple
    direction: tuple | None = None


@dataclass(frozen=True)
class Span2:
    """A straight span from `start` to `end`."""

    start: tuple
    end: tuple

    @property
    def length(self) -> float:
        return math.hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

    @property
    def direction(self) -> tuple:
        L = self.length
        return (1.0, 0.0) if L < EPS else ((self.end[0] - self.start[0]) / L, (self.end[1] - self.start[1]) / L)


@dataclass(frozen=True)
class Arc2:
    """The belt on wrap `index`: about `centre` at radius `r`, from the angle `start` (rad) through `sweep` (rad,
    positive counterclockwise)."""

    index: int
    centre: tuple
    r: float
    start: float
    sweep: float

    @property
    def degrees(self) -> float:
        return math.degrees(abs(self.sweep))

    @property
    def length(self) -> float:
        return self.r * abs(self.sweep)

    def point(self, f: float) -> tuple:
        a = self.start + f * self.sweep
        return (self.centre[0] + self.r * math.cos(a), self.centre[1] + self.r * math.sin(a))


@dataclass(frozen=True)
class Path2:
    """The solved path: `spans` in belt order (open: end -> wrap 0, wrap 0 -> wrap 1, ..., last wrap -> end; closed:
    wrap i -> wrap i + 1, the last back to wrap 0), `arcs` one per wrap in order, `closed`."""

    spans: tuple
    arcs: tuple
    closed: bool

    @property
    def length(self) -> float:
        return sum(s.length for s in self.spans) + sum(a.length for a in self.arcs)

    def pieces(self) -> list:
        """The spans and arcs in belt order: open span 0, arc 0, span 1, ..., span n; closed arc 0, span 0, arc 1,
        span 1, ... (each wrap's arc, then the span that leaves it)."""
        out = []
        if self.closed:
            for arc, span in zip(self.arcs, self.spans):
                out += [arc, span]
            return out
        for span, arc in zip(self.spans, self.arcs):
            out += [span, arc]
        return out + [self.spans[-1]]


def _node(item) -> tuple:
    if isinstance(item, Circle2):
        return item.centre, item.r, item.sense
    return item.point, 0.0, 0


def tangent(a, b) -> tuple:
    """The span from `a` to `b` (each a `Circle2` or a `Point2`): it leaves a's circle and meets b's tangentially,
    each wrap's centre on the side its sense puts it (left for +1). `PathError` when they are too close."""
    ca, ra, sa = _node(a)
    cb, rb, sb = _node(b)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    L = math.hypot(dx, dy)
    k = sb * rb - sa * ra
    if L <= abs(k) + EPS:
        raise PathError(f"two wraps (or a clamp and a wrap) {L:.3g}mm apart are too close for a belt between them in "
                        f"these senses (it needs more than {abs(k):.3g}mm)")
    beta = math.atan2(dy, dx) - math.asin(k / L)
    left = (-math.sin(beta), math.cos(beta))
    p = (ca[0] - sa * ra * left[0], ca[1] - sa * ra * left[1])
    q = (cb[0] - sb * rb * left[0], cb[1] - sb * rb * left[1])
    return p, q


def _arc(index: int, c: Circle2, arrive: tuple, leave: tuple) -> Arc2:
    a0 = math.atan2(arrive[1] - c.centre[1], arrive[0] - c.centre[0])
    a1 = math.atan2(leave[1] - c.centre[1], leave[0] - c.centre[0])
    turn = ((a1 - a0) if c.sense > 0 else (a0 - a1)) % (2 * math.pi)
    if turn > 2 * math.pi - 1e-7:
        turn = 0.0
    return Arc2(index, c.centre, c.r, a0, c.sense * turn)


def solve(wraps: list, ends: tuple | None) -> Path2:
    """The path round `wraps` (`Circle2`s in belt order) from `ends[0]` to `ends[1]` (`Point2`s), or closed (`ends`
    None). `PathError`: fewer than two wraps, wraps too close, spans that cross."""
    if len(wraps) < 2:
        raise PathError(f"a belt wraps two pulleys or idlers at least, got {len(wraps)}")
    nodes = list(wraps) if ends is None else [ends[0], *wraps, ends[1]]
    pairs = list(zip(nodes, nodes[1:])) + ([(nodes[-1], nodes[0])] if ends is None else [])
    spans = [Span2(*tangent(a, b)) for a, b in pairs]
    arcs = []
    for i, c in enumerate(wraps):
        if ends is None:
            arrive, leave = spans[i - 1].end, spans[i].start
        else:
            arrive, leave = spans[i].end, spans[i + 1].start
        arcs.append(_arc(i, c, arrive, leave))
    path = Path2(tuple(spans), tuple(arcs), ends is None)
    crossed = crossing(path)
    if crossed is not None:
        i, j = crossed
        raise PathError(f"its spans {i} and {j} cross: aicad models a flat belt in one plane, its spans apart (a "
                        f"crossed or CoreXY belt is not modelled yet)")
    return path


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _intersect(s: Span2, t: Span2) -> bool:
    """Whether two spans cross at a point inside both (touching at an end is not a crossing)."""
    if s.length < EPS or t.length < EPS:
        return False
    d1, d2 = _cross(t.start, t.end, s.start), _cross(t.start, t.end, s.end)
    d3, d4 = _cross(s.start, s.end, t.start), _cross(s.start, s.end, t.end)
    return d1 * d2 < -EPS and d3 * d4 < -EPS


def crossing(path: Path2) -> tuple | None:
    """The first two spans that cross, as their indices, or None. Neighbours meet only at a wrap's arc, so any two
    spans crossing inside both is a figure-eight or a crossed belt."""
    n = len(path.spans)
    for i in range(n):
        for j in range(i + 1, n):
            if _intersect(path.spans[i], path.spans[j]):
                return i, j
    return None


def wrap_degrees(path: Path2) -> list:
    """Each wrap's arc of contact, degrees."""
    return [a.degrees for a in path.arcs]


def teeth_in_mesh(arc_deg: float, teeth: int) -> int:
    """Gates' teeth in mesh: the arc's share of the teeth, the fraction dropped (pp. 103-104)."""
    return int(math.floor(arc_deg * teeth / 360.0 + 1e-9))
```

- [ ] **Step 4: The belt.** `src/aicad/kits/mech/belt.py`:

```python
"""Belts (G2b spec §2): `mech.Belt`, a GT2 belt declared by its wraps and its ends, never drawn. A belt is a child
part of its assembly (`process = "none"`, material `gt2_belt`): the kernel solves its path at the pitch line from its
wraps' `belt` ports and its clamps' frames once the assembly has placed its other children, and builds its body, the
band (`aicad.kernel.belts`). Pure Python.

    self.y_belt = mech.Belt(
        [(self.y_pulley, "ccw"), (self.y_idler, "ccw")],     # in order along the belt, each wrap's sense
        ends=(self.gantry.clamp_a, self.gantry.clamp_b),      # an open belt clamped at the carriage
        width=6 * mm, tensioner=self.idler_slide)
    yield from mech.belt_ok(self.y_belt, slide=y_slide)

A wrap is a `Pulley` (loaded: its teeth carry the drive), an `Idler`, a `BallBearing`, a list or part pattern of them
(a stack: a smooth idler), or `mech.Idler([...])`. Its sense, "ccw" or "cw", is as the belt goes round it seen from
the belt plane's side its normal points to: the first wrap's `belt` axis, turned so its largest component is
positive (from +z for a belt in a horizontal plane; from +x or +y for one standing up)."""
from dataclasses import dataclass

from aicad.core.part import Part, PartPattern, Port
from aicad.core.units import mm, require, value_text
from aicad.errors import AicadError, caller_source

SENSES = {"ccw": 1, "cw": -1}


class BeltError(AicadError):
    """A belt that cannot be solved (G2b spec §7): fewer than two wraps, crossing spans, a wrap off the belt's plane,
    ends that are not clamp frames, a closed loop with clamps; at the belt's line, naming the fix."""

    code = "bad-belt"


@dataclass(frozen=True)
class WrapSpec:
    """What the solver and `belt_ok` read of a wrap (mm): `kind` "pulley", "idler" or "bearing" (a stack), `teeth`
    (None: smooth), `od` (the tips' or the rim's), `pd` (a toothed wrap's pitch diameter), `face` (between its
    flanges), `flanged`, `flange_h` (above the OD, or None), `loaded` (a pulley: it drives), `label`."""

    kind: str
    teeth: int | None
    od: float
    pd: float | None
    face: float
    flanged: bool
    flange_h: float | None
    loaded: bool
    label: str


@dataclass(frozen=True, eq=False)
class Wrap:
    """One wrap of a belt: its `parts` (one, or a bearing stack's), its `sense` (+1 ccw, -1 cw), its `spec`."""

    parts: tuple
    sense: int
    spec: WrapSpec

    @property
    def part(self) -> Part:
        return self.parts[0]


class Idler:
    """`mech.Idler([self.b1, self.b2])`: a stack of `BallBearing` child parts (F623, F695 ...) on one axis that a belt
    runs on as a smooth idler: its OD the bearings', its face their widths together, flanged when the stack's two
    outer bearings are (the stack's mid-plane is where the belt runs)."""

    def __init__(self, stack):
        source = caller_source()
        parts = _bearings(stack, source)
        if parts is None:
            raise BeltError(f"mech.Idler takes BallBearing child parts or a part pattern of them (a stack on one axis), "
                            f"got {value_text(stack)}", source=source)
        self.parts = parts

    def __repr__(self) -> str:
        return f"Idler({', '.join(p.path for p in self.parts)})"


def _bearings(item, source) -> tuple | None:
    from aicad.parts.rotary import BallBearing

    items = list(item.instances) if isinstance(item, PartPattern) else (
        list(item) if isinstance(item, (list, tuple)) else [item])
    if items and all(isinstance(p, BallBearing) for p in items):
        return tuple(items)
    return None


def wrap_spec(item, source) -> tuple[tuple, WrapSpec]:
    """`(parts, spec)` of a wrap given as a `Pulley`, an `Idler` part, a `BallBearing` (or a list or pattern of them),
    or a `mech.Idler`; else `bad-belt`."""
    from aicad.parts.drives import Idler as IdlerPart, Pulley

    if isinstance(item, Pulley):
        s = item.spec
        return (item,), WrapSpec("pulley", s.teeth, s.od.value, s.pd.value, s.face.value, True,
                                 (s.flange_d.value - s.od.value) / 2, True, f"{item.path} ({s.teeth}T pulley)")
    if isinstance(item, IdlerPart):
        s = item.spec
        teeth = f"{s.teeth}T" if s.teeth else f"smooth Ø{s.od.value:g}"
        pd = s.teeth * 2 / 3.141592653589793 if s.teeth else None
        return (item,), WrapSpec("idler", s.teeth, s.od.value, pd, s.face.value, True,
                                 (s.flange_d.value - s.od.value) / 2, False, f"{item.path} ({teeth} idler)")
    parts = item.parts if isinstance(item, Idler) else _bearings(item, source)
    if parts is None:
        raise BeltError(f"a belt wraps a Pulley, an Idler, a BallBearing or a stack of them (mech.Idler([...])), got "
                        f"{value_text(item)}", source=source)
    specs = [p.spec for p in parts]
    od = specs[0].od.value
    if any(abs(s.od.value - od) > 1e-9 for s in specs):
        raise BeltError(f"a bearing stack runs the belt on one OD: {', '.join(p.path for p in parts)} differ",
                        source=source)
    flanged = specs[0].flange_d is not None and specs[-1].flange_d is not None and len(specs) > 1
    flange_h = (specs[0].flange_d.value - od) / 2 if specs[0].flange_d is not None else None
    face = sum(s.width.value for s in specs)
    names = ", ".join(p.path for p in parts)
    return tuple(parts), WrapSpec("bearing", None, od, None, face, flanged, flange_h, False,
                                  f"{names} (a smooth Ø{od:g} bearing idler)")


def _end(port, what: str, source) -> Port:
    from aicad.core.features import Holes

    if isinstance(port, Port) and port.kind in ("frame", "datum"):
        return port
    if isinstance(port, Port) and isinstance(port.ref, Holes) and port.ref.spec is not None \
            and port.ref.spec.purpose == "belt_clamp":
        return port
    raise BeltError(f"a belt's {what} is a clamp's frame: a port on a hole.belt_clamp slot (self.port(\"clamp_a\", "
                    f"self.clamp_a)) or a Datum.frame port at the pitch line, its u along the belt toward the next "
                    f"wrap; got {value_text(port)}", source=source)


class Belt(Part):
    """`mech.Belt(wraps, *, ends=None, closed=False, width=6*mm, tensioner=None, lockable=True)` (G2b spec §2): a GT2
    belt round `wraps` (`[(wrap, "ccw" | "cw"), ...]`, in order along the belt), either open, from `ends[0]` to
    `ends[1]` (its clamps' ports, the carriage's), or `closed` (a loop). `width` 6 or 9mm. `tensioner` the `Slide`
    that moves one of its idlers (the travel `belt_ok` checks), `lockable=False` when it is a free spring. Assign it
    in an Assembly's `build()`: it is a child part, its body the band the kernel builds along its path; never swept
    against its own wraps or its clamps' parts, and `no_interference` with them fails (its teeth sit in a pulley's
    grooves). Errors are `bad-belt`, at this line."""

    process = "none"
    material = "gt2_belt"
    solved_by_owner = True  # the kernel builds its body after its assembly's placements (`kernel.belts.band_step`)

    def __init__(self, wraps, *, ends=None, closed=False, width=6 * mm, tensioner=None, lockable=True):
        from aicad.kits.mech.slide import Slide
        from aicad.parts.drive_data import gt2_belt

        source = caller_source()
        super().__init__()
        if not isinstance(wraps, (list, tuple)) or len(wraps) < 2:
            raise BeltError(f"a belt wraps two pulleys or idlers at least, in order along the belt: [(self.pulley, "
                            f"\"ccw\"), (self.idler, \"ccw\")], got {value_text(wraps)}", source=source)
        made = []
        for item in wraps:
            if not isinstance(item, tuple) or len(item) != 2 or item[1] not in SENSES:
                raise BeltError(f"a belt's wrap is (part, \"ccw\" or \"cw\"), the sense the belt goes round it, got "
                                f"{value_text(item)}", source=source)
            parts, spec = wrap_spec(item[0], source)
            made.append(Wrap(parts, SENSES[item[1]], spec))
        if not any(w.spec.teeth for w in made):
            raise BeltError("a belt is driven by a toothed pulley: name its Pulley among the wraps", source=source)
        if closed and ends is not None:
            raise BeltError("a closed loop has no clamps: give ends= for an open belt clamped at the carriage, or "
                            "closed=True for a loop between shafts, not both", source=source)
        if not closed and ends is None:
            raise BeltError("give ends=(clamp_a, clamp_b) for an open belt clamped at the carriage, or closed=True "
                            "for a loop", source=source)
        if ends is not None:
            if not isinstance(ends, (list, tuple)) or len(ends) != 2:
                raise BeltError(f"ends is (clamp_a, clamp_b), two ports, got {value_text(ends)}", source=source)
            ends = tuple(_end(p, f"end {i}", source) for i, p in enumerate(ends))
        spec = gt2_belt(require(width, "length", "Belt width", source))
        if tensioner is not None:
            if not isinstance(tensioner, Slide) or not any(p in tensioner.moving for w in made for p in w.parts):
                raise BeltError(f"tensioner is the mech.Slide that moves one of this belt's idlers (its part or a "
                                f"carried part), got {value_text(tensioner)}", source=source)
        for name, value in (("_wraps", tuple(made)), ("_ends", ends), ("_closed", bool(closed)), ("_spec", spec),
                            ("_tensioner", tensioner), ("_lockable", bool(lockable)), ("_belt_source", source)):
            object.__setattr__(self, name, value)

    def build(self):
        """Nothing: the band is built by the kernel, after the assembly's placements."""

    @property
    def wraps(self) -> tuple:
        return self._wraps

    @property
    def ends(self) -> tuple | None:
        return self._ends

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def spec(self):
        return self._spec

    @property
    def tensioner(self):
        return self._tensioner

    @property
    def lockable(self) -> bool:
        return self._lockable

    @property
    def source(self) -> str | None:
        return self._belt_source

    @property
    def wrap_parts(self) -> tuple:
        return tuple(p for w in self._wraps for p in w.parts)

    @property
    def end_owners(self) -> tuple:
        return tuple(dict.fromkeys(p.owner for p in self._ends)) if self._ends else ()
```

  Its references to other parts are underscored attributes, set with `object.__setattr__` after `super().__init__()`: never params or external state, so its cache key stays plain data (Decision 12). `mech/__init__.py` imports `Belt, BeltError, Idler` from it and lists them in `__all__`.

- [ ] **Step 5: The kernel.** `src/aicad/kernel/belts.py`:

```python
"""Belts in the kernel (G2b spec §2): a `mech.Belt`'s wraps' and clamps' frames, read once its assembly has placed
its other children (`port_frame`), solved in the plane of its first wrap (`aicad.kits.mech.belt_path`), and its band:
a 1.38mm x width rectangle from the belt's tooth tips to its back, swept along the pitch-line path
(`BRepOffsetAPI_MakePipeShell`: 0.9ms for an open belt, G2b plan, Measured 2). `band_step` gives a belt child its body
during `evaluate`; a sweep re-solves the band at each step from the moved frames (`solve_belt(..., moves=)`).

All lengths mm, in the assembly's own frame."""
import math
from dataclasses import dataclass

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Dir, gp_Pnt

from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.tagged import TaggedShape
from aicad.kits.mech.belt import BeltError
from aicad.kits.mech.belt_path import Arc2, Circle2, PathError, Point2, solve, teeth_in_mesh
from aicad.refs.tags import Tag, TagTable

PLANE_TOL = 0.5  # mm: a wrap's belt frame or a clamp's point off the belt's plane
AXIS_TOL = 0.25  # deg: a wrap's axis off the plane's normal (Gates' 1/4, p. 64)
ENGAGED_PLAIN = 12.0  # mm: an end that is a plain frame port engages six teeth (Polytech's minimum)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unit(v) -> tuple:
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _moved(point, direction, trsf):
    """A frame's point and direction moved by a sweep step's `trsf` (None: as placed)."""
    if trsf is None:
        return tuple(point), tuple(direction)
    p = gp_Pnt(*point).Transformed(trsf)
    d = gp_Dir(*direction).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


@dataclass(frozen=True)
class Plane:
    """The belt's plane: `origin`, in-plane axes `e1`, `e2`, normal `n` (all in the assembly's frame)."""

    origin: tuple
    e1: tuple
    e2: tuple
    n: tuple

    def off(self, p) -> float:
        return _dot(tuple(a - b for a, b in zip(p, self.origin)), self.n)

    def to2(self, p) -> tuple:
        d = tuple(a - b for a, b in zip(p, self.origin))
        return _dot(d, self.e1), _dot(d, self.e2)

    def dir2(self, d) -> tuple:
        x, y = _dot(d, self.e1), _dot(d, self.e2)
        L = math.hypot(x, y)
        return (x / L, y / L) if L > 1e-12 else (1.0, 0.0)

    def to3(self, q, h: float = 0.0) -> tuple:
        return tuple(o + q[0] * a + q[1] * b + h * c for o, a, b, c in zip(self.origin, self.e1, self.e2, self.n))

    def dir3(self, d) -> tuple:
        return tuple(d[0] * a + d[1] * b for a, b in zip(self.e1, self.e2))


@dataclass(frozen=True)
class End:
    """A clamp end: its `port`, the `point` (2D) where the belt leaves it at the pitch line, its exit `direction`
    (2D, toward its neighbouring wrap), `engagement` (mm of belt it holds), its `owner` part."""

    port: object
    point: tuple
    direction: tuple
    engagement: float
    owner: object


@dataclass(frozen=True)
class Solved:
    """A belt solved: its `plane`, `path` (`Path2`), `circles` (one per wrap), `ends` (open) or (), `tooth_side`
    (+1: the teeth on the belt's left, seen from the plane's normal), the `thickness`, `pitch_height` and `width`."""

    belt: object
    plane: Plane
    path: object
    circles: tuple
    ends: tuple
    tooth_side: int
    thickness: float
    pitch_height: float
    width: float

    @property
    def length(self) -> float:
        """The pitch-line path's length (mm)."""
        return self.path.length

    @property
    def purchase(self) -> float:
        """An open belt's length to cut: the path and both clamps' engagement, rounded up to an even mm (whole
        teeth); a closed loop's path length."""
        if self.path.closed:
            return self.length
        total = self.length + sum(e.engagement for e in self.ends)
        return 2.0 * math.ceil(total / 2.0 - 1e-9)

    def arc_deg(self, i: int) -> float:
        return self.path.arcs[i].degrees

    def teeth(self, i: int) -> int | None:
        """Wrap `i`'s teeth in mesh (Gates), or None for a smooth one."""
        n = self.belt.wraps[i].spec.teeth
        return None if n is None else teeth_in_mesh(self.arc_deg(i), n)

    def side(self, i: int) -> str:
        """"teeth" or "back": the side of the belt wrap `i` runs on."""
        return "teeth" if self.belt.wraps[i].sense == self.tooth_side else "back"

    def spans3(self) -> list[tuple[tuple, tuple]]:
        """Each span's ends in the assembly's frame, in belt order."""
        return [(self.plane.to3(s.start), self.plane.to3(s.end)) for s in self.path.spans]


def wrap_frame(node: Built, wrap, moves: dict | None = None) -> tuple[tuple, tuple]:
    """`(origin, axis)` of a wrap's belt mid-plane: a pulley's or an idler's `belt` port; a bearing stack's
    bearings' `centre` ports, averaged (the stack's middle)."""
    found = []
    ports = [wrap.part.belt] if wrap.spec.kind != "bearing" else [p.centre for p in wrap.parts]
    for port in ports:
        frame = port_frame(node, port)
        trsf = None if moves is None else moves.get(port.owner.name)
        found.append(_moved(frame.origin, frame.n, trsf))
    origin = tuple(sum(p[k] for p, _ in found) / len(found) for k in range(3))
    return origin, found[0][1]


def end_exits(node: Built, port, moves: dict | None = None) -> list[tuple[tuple, tuple, float]]:
    """A clamp end's exits `(point, direction, engagement)` in the assembly's frame: a frame port's origin and u
    (12mm engaged: six teeth). A `hole.belt_clamp` port: G2b Task 7 (`clamp_frames`)."""
    frame = port_frame(node, port)
    trsf = None if moves is None else moves.get(port.owner.name)
    point, u = _moved(frame.origin, frame.u, trsf)
    return [(point, u, ENGAGED_PLAIN)]


def _normal(n) -> tuple:
    """The plane's normal: the first wrap's axis, turned so its largest component is positive (a belt is seen from
    +z, or +x or +y when it stands up)."""
    k = max(range(3), key=lambda i: abs(n[i]))
    return tuple(-c for c in n) if n[k] < 0 else tuple(n)


def solve_belt(node: Built, belt, moves: dict | None = None) -> Solved:
    """`belt` (a direct child of `node`'s part) solved from its wraps' and ends' frames in `node`, each owner moved
    by `moves` (a sweep step's world transforms by unit name; None: as placed). `bad-belt` at the belt's line for a
    wrap off the plane, a toothed wrap on the belt's back, an end off the plane, or a path that cannot be solved."""
    spec, src = belt.spec, belt.source
    frames = [wrap_frame(node, w, moves) for w in belt.wraps]
    origin0, axis0 = frames[0]
    n = _normal(_unit(axis0))
    plane_x = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    e1 = _unit(tuple(a - _dot(plane_x, n) * b for a, b in zip(plane_x, n)))
    plane = Plane(origin0, e1, _cross(n, e1), n)
    cos_tol = math.cos(math.radians(AXIS_TOL))
    for (o, a), w in zip(frames, belt.wraps):
        if abs(_dot(_unit(a), n)) < cos_tol or abs(plane.off(o)) > PLANE_TOL:
            raise BeltError(f"{w.spec.label} is off the belt's plane ({abs(plane.off(o)):.3g}mm from "
                            f"{belt.wraps[0].spec.label}'s belt mid-plane, its axis "
                            f"{math.degrees(math.acos(min(1.0, abs(_dot(_unit(a), n))))):.3g}deg off): every wrap's "
                            f"belt port on one plane, its axis square to it, within {PLANE_TOL:g}mm and {AXIS_TOL:g}deg "
                            f"(a belt that changes height is not modelled)", source=src)
    tooth_side = next(w.sense for w in belt.wraps if w.spec.teeth)
    ph, t = spec.pitch_height.value, spec.thickness.value
    circles = []
    for (o, _), w in zip(frames, belt.wraps):
        teeth_side = w.sense == tooth_side
        if w.spec.teeth and not teeth_side:
            raise BeltError(f"{w.spec.label} is toothed but runs on the belt's back: wrap it the other way (its sense), "
                            f"or use a smooth idler on the back", source=src)
        r = w.spec.pd / 2 if w.spec.teeth else (w.spec.od / 2 + (ph if teeth_side else t - ph))
        circles.append(Circle2(plane.to2(o), r, w.sense))
    ends = ()
    if belt.ends is not None:
        made = []
        for i, port in enumerate(belt.ends):
            neighbour = circles[0] if i == 0 else circles[-1]
            exits = end_exits(node, port, moves)
            point, direction, engaged = min(exits, key=lambda e: math.dist(plane.to2(e[0]), neighbour.centre))
            if abs(plane.off(point)) > PLANE_TOL:
                raise BeltError(f"the clamp {port} is {abs(plane.off(point)):.3g}mm off the belt's plane: its frame at "
                                f"the pitch line on the belt's mid-plane, within {PLANE_TOL:g}mm", source=src)
            made.append(End(port, plane.to2(point), plane.dir2(direction), engaged, port.owner))
        ends = tuple(made)
    try:
        path = solve(circles, None if belt.closed else tuple(Point2(e.point, e.direction) for e in ends))
    except PathError as err:
        raise BeltError(f"{belt.path} cannot be solved: {err}", source=src) from None
    return Solved(belt, plane, path, tuple(circles), ends, tooth_side, t, ph, spec.width.value)


def _arc_edge(plane: Plane, arc: Arc2):
    p0, pm, p1 = (gp_Pnt(*plane.to3(arc.point(f))) for f in (0.0, 0.5, 1.0))
    return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p0, pm, p1).Value()).Edge()


def band_shape(solved: Solved):
    """The band: a `thickness` x `width` rectangle from the tooth tips (`pitch_height` inside the pitch line, toward
    the teeth) to the back, swept along the path (spans and arcs, a span or an arc of no length left out)."""
    plane, wire = solved.plane, BRepBuilderAPI_MakeWire()
    start = None
    for piece in solved.path.pieces():
        if isinstance(piece, Arc2):
            if abs(piece.sweep) < 1e-9:
                continue
            edge = _arc_edge(plane, piece)
            here = piece.point(0.0)
            a = piece.start
            tangent = (-math.sin(a), math.cos(a)) if piece.sweep > 0 else (math.sin(a), -math.cos(a))
        else:
            if piece.length < 1e-6:
                continue
            edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*plane.to3(piece.start)), gp_Pnt(*plane.to3(piece.end))).Edge()
            here, tangent = piece.start, piece.direction
        if start is None:
            start = (here, tangent)
        wire.Add(edge)
    (x, y), (dx, dy) = start
    left = (-dy, dx)
    s, ph, t, w = solved.tooth_side, solved.pitch_height, solved.thickness, solved.width
    tips = (x + s * ph * left[0], y + s * ph * left[1])
    back = (x - s * (t - ph) * left[0], y - s * (t - ph) * left[1])
    corners = [plane.to3(tips, -w / 2), plane.to3(back, -w / 2), plane.to3(back, w / 2), plane.to3(tips, w / 2)]
    section = BRepBuilderAPI_MakeWire()
    for k in range(4):
        section.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*corners[k]), gp_Pnt(*corners[(k + 1) % 4])).Edge())
    pipe = BRepOffsetAPI_MakePipeShell(wire.Wire())
    pipe.Add(section.Wire())
    pipe.Build()
    if not pipe.IsDone() or not pipe.MakeSolid():
        raise BeltError(f"OpenCascade could not sweep {solved.belt.path}'s band along its path", source=solved.belt.source)
    return pipe.Shape()


def band_built(belt, shape, key=None) -> Built:
    """`belt`'s evaluated child: its band, every face tagged `band`, in its assembly's frame (no placement)."""
    tag = Tag(belt, "band")
    table = TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)})
    return Built(belt, TaggedShape(shape, table), key=key)


def band_step(built: Built, belt) -> None:
    """Give `belt` (a child of `built`'s part) its band, solved from the placed frames (G2b spec §2)."""
    solved = solve_belt(built, belt)
    old = built.children[belt.name]
    built.children[belt.name] = band_built(belt, band_shape(solved), key=old.key)
```

  In `src/aicad/kernel/evaluate.py`, `evaluate()` calls `_belt_steps(part, built)` just before `return built` (after its loop over `_placement_order`):

```python
def _belt_steps(part: Part, built: Built) -> None:
    """G2b: give each child `mech.Belt` its band, once every other child is placed (`kernel.belts.band_step`); a
    belt in a Part that is not an Assembly is `bad-belt`."""
    belts = [c for c in part.children.values() if getattr(type(c), "solved_by_owner", False)]
    if not belts:
        return
    from aicad.kernel.belts import band_step
    from aicad.kits.mech.belt import BeltError

    for belt in belts:
        if not isinstance(part, Assembly):
            raise BeltError(f"{belt.path} belongs in an Assembly's build(), beside the parts it wraps",
                            source=belt.source)
        band_step(built, belt)
```

  If `MakePipeShell` fails on a real layout (a span shorter than the band's thickness beside an arc, a near-full wrap), record it in `docs/superpowers/occt-issues.md` as OCCT-047 with its Index row and guard it (`band_shape`'s refusal names the belt; a fallback is the band's pieces as a compound: prisms for the spans, ring sectors for the arcs, 2.9ms while planning) in the same commit.

- [ ] **Step 6: The code.** `diagnostics.STOPPING` gains `"bad-belt"`; main spec §4.2 its line (see Files).

- [ ] **Step 7: Run the tests:** `uv run pytest tests/mech/test_belt_path.py tests/mech/test_belt.py tests/test_meta.py tests/mech/test_slide.py tests/parts -q`. Expected: all pass.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/kits/mech/belt_path.py src/aicad/kits/mech/belt.py src/aicad/kits/mech/__init__.py src/aicad/kernel/belts.py src/aicad/kernel/evaluate.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/mech/test_belt_path.py tests/mech/test_belt.py
git commit -m "G2b Task 5: mech.Belt declared by its wraps and ends, solved at the pitch line in its plane (tangents, wraps, teeth in mesh, the length to cut), its band a child swept along the path; bad-belt

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 6: A belt in `Train` and `turns`, re-solved at every step (model: opus)

**Files:**
- Create: `tests/mech/test_belt_motion.py`.
- Modify: `src/aicad/checks.py` (`RigidSweep` :246-284: `belts`), `src/aicad/kits/mech/train.py` (`pair_relation` :31-46 takes `a=`, a belt's relation; `order_fault` :55-76; `_pair_name` :79-82; `Train.__init__` :108-186: belt links; `driver`; `belt_pulleys` new; `_position` :259-264; `poses` :266-303 refuses a belt link), `src/aicad/kits/mech/checks.py` (`_still` :240-243 and the new `_moving_belts`, `_belt_pairs`; `_stroke` :246-261; `_train_turns` :391; `_lift_turns` :411-456), `src/aicad/kernel/measure.py` (`_Bands` and `_pair_units` new, before `_probe`; `_probe`; `sweep_samples`; `_rigid_sweep`'s pass text), `src/aicad/kits/mech/help.py` (`gears_text`: a sentence on belt links, the full page is Task 10's).

**Interfaces:**
- *Consumes:* Task 5's `Belt` (`wraps`, `wrap_parts`, `end_owners`), `solve_belt(node, belt, moves)`, `band_shape`, `band_built`; D1's `_stroke`, `_lift_turns`, `Slide`, `_step_moves`, `_Unit`, `_probe`, `_refine`.
- *Produces:* `RigidSweep.belts: tuple` (child belts re-solved at every step and probe); `pair_relation(pair, source=None, a=None)` -> `("belt", PD/2 mm per rad of a, 360/teeth deg, None)` for a `Belt`; `Train([(belt, pulley, slide)])` (kind `"belt"` for the slide's part, moved along the slide's direction), `Train.belt_pulleys() -> tuple`; `_moving_belts(assembly, moving)`, `_belt_pairs(assembly, belts, rides)` in `mech.checks`; `_Bands(node, decl)` (`.unit(name, moves, key) -> _Unit`, `name in bands`), `_pair_units(units, bands, x, y, moves, key) -> (ux, uy, tx, ty)` in `kernel.measure`. A stroke's pass message reads "... (belt re-solved at every step)".

The code below ran while planning in a copy of `src/` with Tasks 1 to 5: these tests passed, and so did every existing test in `tests/mech` and `tests/reach` (352, 4 minutes).

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_belt_motion.py`:

```python
"""A belt in motion (G2b Task 6, spec §2, §9.2): re-solved at every step of a stroke that moves its clamps or wraps,
its band swept against everything but its wraps and clamps; a belt link in a Train drives a Slide."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.checks import Shift
from aicad.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _motion_trsf
from aicad.kits import mech
from aicad.parts import Idler, Pulley

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Carriage(Part):
    """A block above the top run, its clamp frames on the run (x 135 and 165, u toward the next wraps); with `jaw`,
    a clamp body round the run, 6mm thick across it, from x 125 to 175 (what meets a flange at the stroke's end)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class JawCarriage(Carriage):
    """The carriage with a clamp body round the run, 4mm thick beside it, from x 125 to 175."""

    def build(self):
        super().build()
        self.jaw = Box(50 * mm, 4 * mm, 12 * mm).at(150 * mm, R * mm + 3 * mm, PLANE - 6 * mm)


class Post(Part):
    """A 4 x 3mm post on the top run's line at x 140 (between the clamps as built, 0.5mm under the block)."""

    def build(self):
        self.body = Box(4 * mm, 3 * mm, 30 * mm).at(140 * mm, R * mm, -5 * mm)


class Axis(Assembly):
    jaw = False
    post = False
    lo, hi, at = 0 * mm, 100 * mm, 0 * mm

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = JawCarriage() if self.jaw else Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))
        if self.post:
            self.stop = Post()

    def slide(self):
        return mech.Slide(self.carriage, along="+x", range=(self.lo, self.hi), at=self.at)

    def checks(self):
        yield mech.turns(self, self.slide())


def _stroke(**attrs):
    [check] = [c for c in build(type("A", (Axis,), attrs)()).checks if c.name.startswith("turns")]
    return check


def test_the_band_is_re_solved_as_the_carriage_moves():
    built = evaluate(Axis())
    moves = {"carriage": _motion_trsf(built, Shift((100.0, 0.0, 0.0)))}
    solved = solve_belt(built, built.part.belt, moves)
    assert [round(s.length, 6) for s in solved.path.spans] == [235.0, 300.0, 35.0]
    assert solved.length == pytest.approx(610.0)  # an open belt's spans parallel to the slide: its length holds


def test_turns_over_the_carriage_re_solves_the_band_and_passes():
    check = _stroke()
    assert check.status == "pass" and "belt re-solved at every step" in check.message, check.message


def test_a_clamp_hitting_a_flange_at_the_strokes_end():
    """Spec §9.2: turns re-solves the band and catches a clamp hitting a flange at the stroke's end."""
    check = _stroke(jaw=True, lo=-135 * mm, hi=0 * mm)
    assert check.status == "fail" and "carriage" in check.message and "pulley" in check.message, check.message
    assert "carriage at -1" in check.message


def test_the_band_meets_a_post_on_its_run():
    """The post lies between the clamps as built; the span from the motor to clamp_a reaches it 3mm on."""
    check = _stroke(post=True, lo=0 * mm, hi=60 * mm)
    assert check.status == "fail" and "belt" in check.message and "stop" in check.message, check.message
    assert "carriage at 2.9" in check.message or "carriage at 3" in check.message, check.message


def test_a_belt_link_drives_a_slide():
    class Driven(Axis):
        def checks(self):
            train = mech.Train([(self.belt, self.pulley, self.slide())])
            assert train.kind(self.carriage) == "belt"
            assert train.motion(self.carriage, 360 * deg).value == pytest.approx(40.0)  # 20T: 40mm a turn
            yield mech.turns(self, train, over=50 * mm)

    [check] = [c for c in build(Driven()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "(carriage +50mm)" in check.message, check.message


def test_a_belt_link_names_its_pulley_and_its_slide():
    from aicad.kits.mech import GearError

    class Wrong(Axis):
        def checks(self):
            yield mech.turns(self, mech.Train([(self.belt, self.idler, self.slide())]), over=50 * mm)

    [check] = [c for c in build(Wrong()).checks if c.status == "fail"]
    assert "a belt link's a is one of its Pulleys" in check.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_belt_motion.py -q`: `test_the_band_is_re_solved_as_the_carriage_moves` passes already (Task 5); the others fail (no "re-solved" in the message; the band is swept as built; `Train` refuses a belt).

- [ ] **Step 3: `RigidSweep.belts`.** In `src/aicad/checks.py`, after `stroke: float = 0.0`:

```python
    belts: tuple = ()  # G2b: child mech.Belts re-solved at every step and probe (their bands deform)
```

  and a sentence in its docstring: "`belts` (G2b): child `mech.Belt`s whose bands the kernel re-solves at every step and every bisection probe from that step's moves (`kernel.belts.solve_belt`), never moved rigidly; a pair with one bisects with the doubled bound, a band's points moving no faster than its fastest end or wrap."

- [ ] **Step 4: Belt links in `Train`** (`src/aicad/kits/mech/train.py`):

```python
def _belt_class():
    from aicad.kits.mech.belt import Belt  # belt imports slide, which imports nothing of this module

    return Belt


def pair_relation(pair, source=None, a=None) -> tuple[str, float, float, Quantity]:
    ...  # D1's docstring, and: '"belt" a belt link's slide, mm along its direction per radian of the pulley a
         # (its pitch radius; G2b)'
    if isinstance(pair, LeadScrewPair):
        ...  # as today
    if isinstance(pair, _belt_class()):  # G2b: the slide moves the driving pulley's pitch radius per radian
        pulley = a if a is not None else next(w.part for w in pair.wraps if w.spec.loaded)
        return "belt", pulley.spec.pd.value / 2, 360.0 / pulley.spec.teeth, None
    ...  # WormPair, Mesh as today; the refusal names "a mech.Belt" too
```

  - `order_fault`: a belt pair's `a` must be one of its `Pulley` wraps: `"a belt link's a is one of its Pulleys, the one that drives it (<name> is not)"`. `_pair_name` returns `"belt"` for one.
  - `Train.__init__`: `belt = isinstance(pair, _belt_class())`; a `Slide` b is taken for a lead screw or a belt (the refusal: "a Train link's b is a Slide only for a lead screw or a belt: (mech.LeadScrewPair(...), self.screw, slide), (self.belt, self.pulley, slide)"); a belt link whose b is not a `Slide` is refused ("a belt link drives a Slide: (self.belt, self.pulley, mech.Slide(self.carriage, ...))"); the type check takes `Belt`; `relations = [pair_relation(link.pair, source, link.a) for link in made]`; the "drives nothing" refusal reads `{"travel": "a rack", "lift": "a lead screw's nut"}.get(kind, "a belt's carriage")` and its fix "start a link from a gear, a worm, a lead screw or a belt's pulley".
  - `driver()` stays the lead screw's only (its docstring: "a belt's pulley is swept, not ridden"); new:

```python
    def belt_pulleys(self) -> tuple:
        """The pulleys that drive a belt link (G2b): solids of revolution, so a stroke leaves their turn out."""
        return tuple(link.a for link in self.links if isinstance(link.pair, _belt_class()))
```

  - `_position`: `if kind in ("lift", "belt"):` (a slide's change along its direction). `poses()` refuses a belt link, first in its loop: `"Train.poses: a belt link's slide is where you place it, not a pose of its pulley: read its motion (train.motion, train.input_for) and place the carriage yourself"` (`bad-gear`).

- [ ] **Step 5: Belts in strokes** (`src/aicad/kits/mech/checks.py`):

```python
def _moving_belts(assembly, moving) -> tuple:
    """The child belts a stroke moves (G2b): one of whose wraps or clamps' owners moves; each is re-solved at every
    step (its band deforms)."""
    from aicad.kits.mech.belt import Belt

    ids = {id(p) for p in moving}
    return tuple(c for c in assembly.children.values() if isinstance(c, Belt)
                 and any(id(p) in ids for p in (*c.wrap_parts, *c.end_owners)))


def _belt_pairs(assembly, belts, rides) -> tuple:
    """Each re-solved belt against every direct child but itself, its wraps, its clamps' owners, the rides and
    `Tool`s (G2b Decision 17); two re-solved belts once."""
    out = []
    for i, belt in enumerate(belts):
        skip = {id(p) for p in (belt, *belt.wrap_parts, *belt.end_owners, *rides)} | {id(b) for b in belts[:i]}
        out += [(belt, c) for c in assembly.children.values() if id(c) not in skip and c.kind != "tool"]
    return tuple(out)
```

  `_stroke` (D1's continuous sweep) finds them and hands them to the declaration:

```python
    ts = tuple(k / n for k in range(n + 1))
    movers = (*translating, *(m for pair in rest for m in pair))
    belts = _moving_belts(assembly, movers)
    still = tuple(c for c in _still(assembly, translating, rides) if c not in belts)
    pairs = tuple(rest) + tuple((m, s) for m in translating for s in still) + tuple(extra)
    pairs += _belt_pairs(assembly, belts, rides)
    ...  # the empty-pairs refusal as today
    return RigidSweep(..., belts=belts)  # every argument as today, plus belts
```

  `_train_turns`: `lifts = [link.b for link in train.links if train.kind(link.b) in ("lift", "belt")]`. `_lift_turns`: `gears = [link for link in train.links if train.kind(link.b) not in ("lift", "belt")]`; `still_pulleys = set(train.belt_pulleys())` before `at(t)`, whose `moves` leave them out (`for m in train.members if m not in still_pulleys`: a pulley is a solid of revolution, so its pairs bisect as still ones); `ridden = train.rides + tuple(dict.fromkeys(d for d in (train.driver(m) for m in lifts) if d is not None))`. `_spin` already gives a `Shift` along the slide's direction for a kind with `along` (a belt link's b is always a `Slide`).

- [ ] **Step 6: The kernel** (`src/aicad/kernel/measure.py`), before `_probe`:

```python
class _Bands:
    """A sweep's re-solved belts (G2b, `RigidSweep.belts`): each belt's band as a `_Unit` at a step's moves,
    solved and swept once per set of moves (`kernel.belts`), in the world, so its transform is None."""

    def __init__(self, node: Built, decl: RigidSweep):
        self.node, self.belts = node, {b.name: b for b in decl.belts}
        self._memo: dict = {}

    def __contains__(self, name) -> bool:
        return name in self.belts

    def unit(self, name: str, moves: dict, key) -> _Unit:
        if (name, key) not in self._memo:
            from aicad.kernel.belts import band_built, band_shape, solve_belt

            belt = self.belts[name]
            solved = solve_belt(self.node, belt, moves)
            self._memo[(name, key)] = _Unit(band_built(belt, band_shape(solved)))
        return self._memo[(name, key)]


def _pair_units(units: dict, bands: "_Bands", x: Built, y: Built, moves: dict, key):
    """`(ux, uy, tx, ty)` for a pair at a step: a re-solved belt's band at those moves (no transform), any other
    unit as measured, moved by its own transform."""
    out = []
    for b in (x, y):
        if b.part.name in bands:
            out += [bands.unit(b.part.name, moves, key), None]
        else:
            out += [_unit(units, b), moves.get(b.part.name)]
    ux, tx, uy, ty = out
    return ux, uy, tx, ty
```

  - `_probe(node, decl, ux, uy, x, y, axis, bands=None, units=None)`: inside `at(t)`, after `moves = _step_moves(...)`:

```python
        if bands is not None and (x.part.name in bands or y.part.name in bands):
            vx, vy, tx, ty = _pair_units(units, bands, x, y, moves, ("t", t))
        else:
            vx, vy, tx, ty = ux, uy, moves.get(x.part.name), moves.get(y.part.name)
```

    and the rest of `at` reads `vx`, `vy` where it read `ux`, `uy` (the distance, the slack, the second reading).
  - `sweep_samples`: `bands = _Bands(node, decl)` after `units`; the box pruning computes each step's gap from `_pair_units(units, bands, x, y, moves, ("step", k))` (`ux.box_at(tx).Distance(uy.box_at(ty))`); each step's measurement takes `ux, uy, tx, ty` from `_pair_units(..., ("step", k))`; the refinement builds its probe with `_probe(node, decl, None if x.part.name in bands else _unit(units, x), None if y.part.name in bands else _unit(units, y), x, y, axis, bands, units)` and `both = (x.part.name in moving and y.part.name in moving) or <either is a band>`.
  - `_rigid_sweep`: after `span = f"{len(decl.steps)} steps, ..."`:

```python
    if decl.belts:  # G2b: the bands deformed with the stroke
        span += f" ({', '.join(b.name for b in decl.belts)} re-solved at every step)"
```

- [ ] **Step 7: Run the tests:** `uv run pytest tests/mech/test_belt_motion.py tests/mech/test_belt.py tests/mech/test_slide.py tests/mech/test_lead_screw.py tests/mech/test_train.py -q` (whichever of the last exist). Expected: all pass. `tests/mech` and `tests/reach` whole take about 4 minutes: run them once here, alone, as they are the sweep's users.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kits/mech/train.py src/aicad/kits/mech/checks.py src/aicad/kits/mech/help.py src/aicad/kernel/measure.py tests/mech/test_belt_motion.py
git commit -m "G2b Task 6: a belt link (belt, pulley, slide) in Train; every stroke that moves a belt's clamps or wraps re-solves its band at each step and probe and sweeps it against all but its wraps and clamps

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 7: `belt_ok`, warnings from checks, and `hole.belt_clamp` (model: opus)

**Files:**
- Create: `src/aicad/kits/mech/belt_checks.py` (pure: `belt_ok`, `RULES`), `src/aicad/kernel/belt_checks.py` (`measure_belt_rule`, `tensioner_moves`), `tests/mech/test_belt_ok.py`, `tests/holes/test_belt_clamp.py`.
- Modify: `src/aicad/checks.py` (`CheckResult` :37-91 gains `warns` and `inputs`, written by `to_dict()` only when set; `Input` new; `BeltRule` new, before `ThreadsMate`), `src/aicad/kernel/measure.py` (`_result` :330-337 takes `warns=`, `inputs=`; `_run_one` dispatches `BeltRule`), `src/aicad/_build.py` (`_verdicts` :279-302: `_check_warnings`), `src/aicad/diagnostics.py` (`ALLOWABLE`: `belt-mesh`, `belt-idler`, `belt-face`, `belt-tensioner`; `format_result` :300-345: an engineering check's inputs under its row), `src/aicad/hole/spec.py` (`ALLOWANCES` :28 gains `"clamp"`, `SHAPES` :31 `"rect"`, `HoleSpec` :119-147 gains `teeth`, `clamp_length`, `along`, `teeth_on`; `resolve` :184: the clamp's play), `src/aicad/hole/make.py` (`belt_clamp`, `clamp_pitch_offset`, `CLAMP_DEPTH`, `CLAMP_PLAIN`), `src/aicad/hole/__init__.py` (exports), `src/aicad/hole/help.py` (`holes_text`: a line for `hole.belt_clamp`), `src/aicad/kernel/holes.py` (`is_clamp_tooth`, `RIDGE_H`, `RIDGE_W`, `belt_clamp_tool` before `cut_radius`; `cut_radius` :68-76; `spec_holes` :116 dispatch), `src/aicad/kernel/lint.py` (`_is_clamp_tooth`; `thin_walls` :357 leaves a ridge out), `src/aicad/kernel/belts.py` (`end_exits`: a clamp slot's two ends), `src/aicad/kits/mech/__init__.py` (`belt_ok`, `belt_checks`), main spec §4.2 (the four codes: "warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)").
- Modify (tests): `tests/kernel/test_m2d_lints.py:441` (`test_each_registered_lint_matches_its_implementation`: the allowable codes that are not lints gain `"belt-mesh", "belt-idler", "belt-face", "belt-tensioner"`; Task 8 adds `"inertia-ratio", "servo-preload", "rod-sag"`: warnings from checks, not lints).

**Interfaces:**
- *Consumes:* Task 5's `solve_belt`, `Solved` (`teeth`, `arc_deg`, `side`, `ends`, `path`, `plane`, `purchase`, `length`), `Belt` (`wraps`, `tensioner`, `lockable`, `closed`, `spec`); Task 2's `drive_data` rules and `BeltSpec`; `mech.Slide` (`vector`, `stroke`, `shift`, `moving`, `lo`, `hi`); `_motion_trsf`; D1's nut-trap tool pattern (`_section`, `_line`, `_prism`).
- *Produces:* `CheckResult.warns: str | None`, `CheckResult.inputs: tuple[Input, ...]`; `Input(name, value, provenance, source)` (`str()`: `T = 44.5N (datasheet: Gates Table 8 (general))`, `.to_dict()`); `BeltRule(belt, rule, slide, slack)`; `belt_ok(belt, slide=None, *, slack=None)` (a generator of `BeltRule`s named `belt_ok(<belt>): <rule>`), `RULES = ("teeth", "wrap", "smallest", "idlers", "faces", "clamps", "spans", "length", "tensioner", "tension")`; `measure_belt_rule(node, decl) -> CheckResult`; `tensioner_moves(node, belt, position) -> dict`; `_result(..., warns=None, inputs=())`; `_build._check_warnings(checks) -> list[Diagnostic]`; `hole.belt_clamp(width=6*mm, teeth=8, *, length=None, along="u", teeth_on=None) -> HoleSpec` (purpose `"belt_clamp"`, item the `BeltSpec`, one `"rect"` segment, `teeth`, `clamp_length`, `along`, `teeth_on`); `hole.clamp_pitch_offset(spec) -> float` (0.314mm); `CLAMP_DEPTH = 0.5*mm`, `CLAMP_PLAIN = 16*mm`; kernel `belt_clamp_tool(feature, f, centre, segments, index)`, `is_clamp_tooth(tags_a, tags_b)`, face roles `clamp`, `teeth`, `bottom`, `start`.

The code below ran while planning in a copy of `src/` with Tasks 1 to 6: these 19 tests passed, and so did `tests/holes`, `tests/test_build.py`, `tests/test_schema.py` and `tests/test_mcp.py` (the lints' pin is the one listed edit).

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_belt_ok.py`:

```python
"""belt_ok (G2b Task 7, spec §2, §9.2): one check per rule, sourced; geometric rules fail or warn (an allowable code
the build lists as a warning), the tension targets are info."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kits import mech
from aicad.parts import BallBearing, Idler, Pulley

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Carriage(Part):
    """Two clamp frames on the top run at x 135 and 165 (u toward the next wraps); `rise` lifts clamp_a off the run
    in y, `skew` turns its u."""

    process = "fdm"
    rise = 0 * mm
    skew = 0 * deg

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, R * mm + self.rise, PLANE), normal="+z", turn=180 * deg + self.skew)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Slider(Part):
    """The idler's slider, a block the tensioner slide moves."""

    def build(self):
        self.body = Box(20 * mm, 30 * mm, 4 * mm).at(300 * mm, 0 * mm, -6 * mm)


class Axis(Assembly):
    """The Task 5 axis with a tensioner: the idler on a slider sliding along x, its range `travel`."""

    carriage_cls = Carriage
    travel = (-5 * mm, 5 * mm)
    tensioned = True
    lockable = True

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.slider = Slider()
        self.carriage = self.carriage_cls()
        tension = mech.Slide(self.slider, along="+x", range=self.travel, at=0 * mm, carried=[self.idler]) \
            if self.tensioned else None
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=tension,
                              lockable=self.lockable)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=slide)


def _rules(**attrs) -> dict:
    result = build(type("A", (Axis,), attrs)())
    out = {c.name.split(": ")[-1]: c for c in result.checks if c.name.startswith("belt_ok")}
    out["_warnings"] = [d for d in result.diagnostics if d.level == "warning"]
    return out


@pytest.fixture(scope="module")
def ok():
    return _rules()


def test_an_open_belt_on_a_slide_passes_belt_ok(ok):
    """Spec §9.2: an open belt on a slide solves its length and passes belt_ok."""
    rules = {k: v for k, v in ok.items() if k != "_warnings"}
    assert sorted(rules) == sorted(mech.belt_checks.RULES)
    assert all(c.status == "pass" and c.warns is None for c in rules.values()), {
        k: c.message for k, c in rules.items() if c.status != "pass" or c.warns}
    assert not ok["_warnings"]
    assert "cut 634mm" in ok["length"].message
    assert "at least 6 on each loaded pulley (Gates LP&P pp. 68, 104)" in ok["teeth"].message


def test_the_tension_is_info_with_its_sources(ok):
    text = ok["tension"].message
    assert "minimum 9.34N, general 44.5N (Tables 7, 8)" in text and "11 g/m" in text and "6.7 g/m" in text


def test_the_tensioner_shows_its_record(ok):
    record = {i.name: i for i in ok["tensioner"].inputs}
    assert record["T"].provenance == "datasheet" and record["L"].provenance == "measured"
    assert record["slack"].provenance == "typical" and "determined experimentally" in record["slack"].source


def test_a_belt_leaving_a_20t_at_a_right_angle_warns_at_5_teeth():
    """Spec §9.2: a belt leaving a 20T at a right angle warns at 5 teeth (a U: the pulley over a 20T idler 200mm
    below, both wrapped 90deg, the clamps on the top and bottom runs)."""

    class L(Part):
        def build(self):
            self.top = Datum.frame(at=(-100 * mm, R * mm, PLANE), normal="+z")
            self.bottom = Datum.frame(at=(-100 * mm, -200 * mm - R * mm, PLANE), normal="+z")
            self.port("a", self.top)
            self.port("b", self.bottom)

    class U(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(0 * mm, -200 * mm, 5.75 * mm)
            self.clamps = L()
            self.belt = mech.Belt([(self.pulley, "cw"), (self.idler, "cw")], ends=(self.clamps.a, self.clamps.b))

        def checks(self):
            yield from mech.belt_ok(self.belt)

    result = build(U())
    teeth = next(c for c in result.checks if c.name.endswith(": teeth"))
    assert teeth.status == "pass" and teeth.warns == "belt-mesh" and "5 teeth in mesh over its 90deg" in teeth.message
    assert "x0.8" in teeth.message
    assert any(d.code == "belt-mesh" and d.level == "warning" for d in result.diagnostics)


def test_f623_idlers_on_the_tooth_side_warn():
    """Spec §9.2: F623 idlers on the tooth side warn (the probe's idler)."""

    class Bearings(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.stack = BallBearing("F623").at_each([(300 * mm, 0 * mm, 6 * mm), (300 * mm, 0 * mm, 10 * mm)])
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.stack, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    rules = _rules(build=Bearings.build)
    assert rules["idlers"].warns == "belt-idler" and "under Gates' 25.4mm" in rules["idlers"].message
    assert any(d.code == "belt-idler" for d in rules["_warnings"])


def test_a_warning_is_allowed_with_a_reason():
    class Allowed(Axis):
        tensioned = False

        def build(self):
            super().build()
            self.allow("belt-tensioner", reason="a fixed test rig")

    result = build(Allowed())
    warned = [d for d in result.diagnostics if d.code == "belt-tensioner"]
    assert warned and warned[0].suppressed_reason == "a fixed test rig"


@pytest.mark.parametrize("attrs, rule, words", [
    ({"travel": (0 * mm, 0.8 * mm)}, "tensioner", "its range takes up 1.6mm of belt; it needs"),
    ({"lockable": False}, "tensioner", "a free spring on an axis that reverses"),
    ({"tensioned": False}, "tensioner", "no tensioner: its clamps adjust in whole teeth"),
])
def test_tensioner_warnings(attrs, rule, words):
    rules = _rules(**attrs)
    assert rules[rule].status == "pass" and rules[rule].warns == "belt-tensioner", rules[rule].message
    assert words in rules[rule].message


def test_a_span_off_its_slide_fails():
    rules = _rules(carriage_cls=type("Up", (Carriage,), {"rise": 1 * mm}))
    assert rules["spans"].status == "fail" and "off the slide" in rules["spans"].message
    assert "Rehorst" in rules["spans"].message


def test_a_clamp_off_its_tangent_fails():
    rules = _rules(carriage_cls=type("Skewed", (Carriage,), {"skew": 2 * deg}))
    assert rules["clamps"].status == "fail" and "off its span's tangent" in rules["clamps"].message


class Loop(Assembly):
    """Two 20T pulleys `centre` apart, a closed loop; with `tension`, the second on a slide of that range."""

    centre = 99.5 * mm
    tension = None

    def build(self):
        self.a = Pulley(20)
        self.b = Pulley(20).at(self.centre, 0 * mm, 0 * mm)
        slide = mech.Slide(self.b, along="+x", range=self.tension, at=0 * mm) if self.tension else None
        self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True, tensioner=slide)

    def checks(self):
        yield from mech.belt_ok(self.belt)


def test_a_closed_loop_snaps_to_stock():
    """Spec §9.2: a closed loop between two shafts snaps to stock: 239mm reaches Gates' 240 on a ±2mm slide."""
    result = build(type("T", (Loop,), {"tension": (-2 * mm, 2 * mm)})())
    length = next(c for c in result.checks if c.name.endswith(": length"))
    assert length.status == "pass" and "a 240mm stock loop (Gates 2MR)" in length.message, length.message
    fixed = build(Loop())
    length = next(c for c in fixed.checks if c.name.endswith(": length"))
    assert length.status == "fail" and "the nearest are 236mm and 240mm" in length.message, length.message
```

`tests/holes/test_belt_clamp.py`:

```python
"""hole.belt_clamp (G2b Task 7, spec §2): a printed tooth clamp for a GT2 belt's end, its ridges left out of the
wall lints; a port on it is a belt's end, the belt leaving the slot's end that faces its next wrap on its pitch line."""
import math
import re

import pytest

from aicad import Assembly, Box, Holes, Part, build, hole, mm, xyz
from aicad.hole import HoleError, clamp_pitch_offset
from aicad.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.parts import Idler, Pulley
from aicad.profile import Profile

R = 20 * 2 / math.pi / 2
FDM = Profile(process="fdm")


def test_the_spec():
    spec = hole.belt_clamp()
    assert (spec.purpose, spec.teeth, spec.clamp_length, spec.depth) == ("belt_clamp", 8, 16 * mm, 6.5 * mm)
    assert spec.segments[0].d == 1.38 * mm and str(spec) == "hole.belt_clamp()"
    resolved = spec.resolve("fdm", FDM)
    assert resolved.segments[0].d == pytest.approx(1.68)  # + [fits] clearance 0.3
    assert clamp_pitch_offset(spec) == pytest.approx(1.004 - 0.69)
    assert hole.belt_clamp(teeth=False).teeth is None and hole.belt_clamp(teeth=False).clamp_length == 16 * mm


@pytest.mark.parametrize("call, words", [
    (lambda: hole.belt_clamp(teeth=2.5), "a whole number of teeth"),
    (lambda: hole.belt_clamp(teeth=8, length=20 * mm), "length= is a plain slot's"),
    (lambda: hole.belt_clamp(along="x"), "along is 'u' or 'v'"),
    (lambda: hole.belt_clamp(teeth_on="+u"), "teeth_on is '+v' or '-v'"),
])
def test_refusals(call, words):
    with pytest.raises(HoleError, match=re.escape(words)):
        call()


class Block(Part):
    """A 40 x 20 x 12 block, a belt clamp slot dropped into its top along x."""

    process = "fdm"
    teeth = 8

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.slot = Holes(hole.belt_clamp(teeth=self.teeth), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
        self.port("clamp", self.slot)


def test_the_slot_takes_the_belt_and_its_ridges_stay():
    """Removed: 16 x 1.68 x 6.5 less eight ridges 1 x 0.75 x 6.5 (FDM); a plain slot removes all of it."""
    toothed = 40 * 20 * 12 - volume(evaluate(Block()).body.shape)
    assert toothed == pytest.approx(16 * 1.68 * 6.5 - 8 * 1.0 * 0.75 * 6.5, abs=1e-3)
    result = build(Block(), FDM)
    assert result.ok and not [d for d in result.diagnostics if d.code == "thin-wall"], [
        d.message for d in result.diagnostics]


class Carriage(Part):
    """Two clamps on the top run (y = R): each slot's ridges on its -v wall (toward the pulleys' centres, where the
    belt's teeth face), so its pitch line lies `clamp_pitch_offset` toward +v of the slot's centre line: the slots sit
    that much below the run."""

    process = "fdm"

    def build(self):
        off = clamp_pitch_offset(hole.belt_clamp()) * mm
        self.block = Box(80 * mm, 12 * mm, 10 * mm).at(150 * mm, R * mm, 3.5 * mm)
        at = [xyz(x=x, y=R * mm - off) for x in (120 * mm, 180 * mm)]
        self.a_slot = Holes(hole.belt_clamp(), at=[at[0]]).through(self.block.top)
        self.b_slot = Holes(hole.belt_clamp(), at=[at[1]]).through(self.block.top)
        self.port("clamp_a", self.a_slot)
        self.port("clamp_b", self.b_slot)


class Axis(Assembly):
    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    def checks(self):
        yield from mech.belt_ok(self.belt)


def test_a_clamp_port_is_a_belt_end():
    built = evaluate(Axis())
    solved = solve_belt(built, built.part.belt)
    a, b = solved.ends
    assert a.point == pytest.approx((112.0, R), abs=1e-6) and b.point == pytest.approx((188.0, R), abs=1e-6)
    assert (a.engagement, b.engagement) == (16.0, 16.0)
    assert solved.length == pytest.approx(112 + 300 + 112 + 40, abs=1e-6) and solved.purchase == 596.0
    result = build(Axis(), FDM)
    clamps = next(c for c in result.checks if c.name.endswith(": clamps"))
    assert clamps.status == "pass" and "8 teeth" in clamps.message, clamps.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_belt_ok.py tests/holes/test_belt_clamp.py -q` gives `AttributeError: module 'aicad.kits.mech' has no attribute 'belt_ok'` and `AttributeError: module 'aicad.hole' has no attribute 'belt_clamp'`.

- [ ] **Step 3: Warnings and records on a check** (`src/aicad/checks.py`). `CheckResult` gains, after `local_location`:

```python
    # G2b: a passing check that warns: the allowable code of the warning the build adds for it (`_build._verdicts`)
    warns: str | None = None
    # G2b: an engineering check's record, its inputs (`Input`s) with their provenance and source
    inputs: tuple = ()
```

  and `to_dict()` builds its dict as `out = {...}` (the same nine keys) then

```python
        if self.warns is not None:  # G2b: only when set, as a diagnostic's cause and detail
            out["warns"] = self.warns
        if self.inputs:
            out["inputs"] = [i.to_dict() for i in self.inputs]
        return out
```

  (only when set: `tests/test_build.py:772` pins a check's dict whole). Before the declarations:

```python
@dataclass(frozen=True)
class Input:
    """One input of an engineering check's record (G2b spec §3): its `name`, `value` (a Quantity, a number or
    text), `provenance` ("measured" from the model, "declared" by the user, "datasheet" or "typical") and `source`
    (where it comes from: a part's path, a catalogue's page)."""

    name: str
    value: object
    provenance: str
    source: str = ""

    def __str__(self) -> str:
        shown = self.value if isinstance(self.value, str) else value_text(self.value)
        return f"{self.name} = {shown} ({self.provenance}{': ' + self.source if self.source else ''})"

    def to_dict(self) -> dict:
        return {"name": self.name, "value": _plain(self.value), "provenance": self.provenance, "source": self.source}
```

  and before `ThreadsMate`:

```python
@dataclass(frozen=True, eq=False)
class BeltRule(Declaration):
    """One of `mech.belt_ok`'s rules (G2b spec §2; `aicad.kits.mech.belt_checks.RULES`) for `belt`, a direct child
    `mech.Belt`, against `slide` (or None), `slack` the installation slack (or None: the default); measured by
    `aicad.kernel.belt_checks`."""

    belt: object = None
    rule: str = ""
    slide: object = None
    slack: object = None

    def default_name(self) -> str:
        return f"belt_ok({short_name(self.belt)}): {self.rule}"
```

  In `src/aicad/kernel/measure.py`, `_result(node, decl, status, message, measured=None, expected=None, *, code=None, location=None, marks=(), said=False, warns=None, inputs=())` passes `warns=warns, inputs=tuple(inputs)` to `CheckResult`; `_run_one`, after the `RigidSweep` branch:

```python
        if isinstance(decl, BeltRule):  # G2b
            from aicad.kernel.belt_checks import measure_belt_rule

            _child(node, decl.belt, decl)
            return measure_belt_rule(node, decl)
```

  In `src/aicad/_build.py`, `_verdicts` ends `diagnostics += _check_warnings(checks)` before its return:

```python
def _check_warnings(checks: list[CheckResult]) -> list[Diagnostic]:
    """G2b: a warning diagnostic for each passing check that warns (`CheckResult.warns`, an allowable code: a
    belt's rule that protects quiet running, a close inertia ratio), so `allow(code, reason=...)` takes it and the
    summary counts it; its path, source and message the check's."""
    return [Diagnostic(WARNING, c.warns, c.path, f"{c.name}: {c.message}", source=c.source)
            for c in checks if c.warns is not None and c.passed]
```

  (the verdict cache stores them with the rest, and `_apply_allows` suppresses them as any allowable warning). In `src/aicad/diagnostics.py`, `ALLOWABLE` ends:

```python
             # G2b: a passing engineering check's warning (CheckResult.warns): Gates' rules for quiet running
             "belt-mesh", "belt-idler", "belt-face", "belt-tensioner")
```

  and `format_result` prints an engineering check's record under its row: a failed check's detail is `"; ".join(x for x in (_check_detail(c), _inputs_detail(c)) if x) or None`, a passing one's (with `passed`) `_inputs_detail(c)`, where

```python
def _inputs_detail(check) -> str | None:
    """G2b: an engineering check's record under its row: `inputs: T = 44.5N (datasheet: Gates Table 8); ...`."""
    inputs = getattr(check, "inputs", ())
    return ("inputs: " + "; ".join(str(i) for i in inputs)) if inputs else None
```

- [ ] **Step 4: `belt_ok`.** `src/aicad/kits/mech/belt_checks.py`:

```python
"""`belt_ok(belt, slide=None, *, slack=None)` (G2b spec §2): one check per Gates rule a belt drive keeps, each
named, sourced and measured on the solved belt (`aicad.kernel.belt_checks`). Geometric rules carry the verdicts:
an error where a rule protects function (two teeth in mesh, a clamp off its span, a span not parallel to its
slide, a closed loop no stock length fits), a warning (an allowable code, `allow(code, reason=...)`) where it protects
life and quiet running (teeth 3 to 5, a small idler, a narrow face, a tensioner), info for the tension targets.

    yield from mech.belt_ok(self.y_belt, slide=y_slide)

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.checks import BeltRule, check_part
from aicad.core.graph import ModelError
from aicad.core.units import require, value_text
from aicad.errors import caller_source

RULES = ("teeth", "wrap", "smallest", "idlers", "faces", "clamps", "spans", "length", "tensioner", "tension")


def belt_ok(belt, slide=None, *, slack=None):
    """Each of `RULES` for `belt` (a child `mech.Belt` of this assembly), against `slide` (the `mech.Slide` its clamps
    ride on: the spans that change length must be parallel to it) when given; `slack` the installation slack, as
    idler travel (default `drive_data.INSTALL_SLACK`, 2mm: aicad's heuristic)."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import Slide

    source = caller_source()
    if not isinstance(belt, Belt):
        raise ModelError(f"belt_ok takes a child mech.Belt (self.y_belt), got {value_text(belt)}",
                         code="bad-check-args", source=source)
    check_part(belt, "belt_ok belt", source)
    if slide is not None and not isinstance(slide, Slide):
        raise ModelError(f"belt_ok slide is the mech.Slide the belt's clamps ride on, got {value_text(slide)}",
                         code="bad-check-args", source=source)
    if slack is not None:
        require(slack, "length", "belt_ok slack", source)
    for rule in RULES:
        yield BeltRule(belt, rule, slide, slack, name=f"belt_ok({belt.name}): {rule}", source=source)
```

  `src/aicad/kernel/belt_checks.py`:

```python
"""`belt_ok`'s rules measured (G2b spec §2): each `BeltRule` on the belt solved from its assembly's frames
(`kernel.belts.solve_belt`), its verdict Gates' (an error where a rule protects function, a warning with the reason
where it protects life and quiet running, info for the tension targets), its message naming the rule's source and
the fix, its inputs the record. A closed loop's length and a tensioner's travel re-solve the belt at the tensioner's
two range ends (`tensioner_moves`).

All lengths mm."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import N, Hz, deg, g, m, mm
from aicad.kernel.belts import solve_belt
from aicad.kernel.evaluate import Built
from aicad.parts import drive_data as dd

GATES = "Gates LP&P"


def tensioner_moves(node: Built, belt, position: float) -> dict:
    """The world transforms that put `belt`'s tensioner at `position` (mm along its slide), by unit name."""
    from aicad.kernel.measure import _motion_trsf

    slide = belt.tensioner
    move = _motion_trsf(node, slide.shift(position))
    return {p.name: move for p in slide.moving}


def _loaded(belt) -> list[int]:
    return [i for i, w in enumerate(belt.wraps) if w.spec.loaded]


def _teeth(solved, belt) -> tuple:
    worst, lines = None, []
    for i in _loaded(belt):
        n, arc = solved.teeth(i), solved.arc_deg(i)
        lines.append(f"{belt.wraps[i].spec.label} {n} over {arc:.4g}deg")
        if worst is None or n < worst[0]:
            worst = (n, i, arc)
    n, i, arc = worst
    label, teeth = belt.wraps[i].spec.label, belt.wraps[i].spec.teeth
    need = 6 * 360 / teeth
    src = "Gates LP&P pp. 68, 104"
    if n <= 2:
        return FAIL, (f"{label} has {n} teeth in mesh over its {arc:.4g}deg of wrap: Gates says 'Suggest Redesign' at 2 "
                      f"or fewer ({src}): wrap it {need:.4g}deg or more (an idler pressing the belt round it), or a "
                      f"larger pulley"), None, n
    if n < dd.MESH_TEETH:
        return PASS, (f"{label} has {n} teeth in mesh over its {arc:.4g}deg of wrap: Gates derates it x"
                      f"{dd.teeth_factor(n):g} under 6 ({src}); six need {need:.4g}deg on a {teeth}T: wrap it further, "
                      f"or allow('belt-mesh', reason=...)"), "belt-mesh", n
    return PASS, f"{'; '.join(lines)}: at least 6 on each loaded pulley ({src})", None, n


def _wrap(solved, belt) -> tuple:
    low = [(solved.arc_deg(i), belt.wraps[i].spec.label) for i in _loaded(belt)]
    arc, label = min(low)
    if arc < dd.MIN_WRAP.value:
        return PASS, (f"{label} is wrapped {arc:.4g}deg, under Gates' 60deg on a loaded sprocket (p. 68: belt "
                      f"ratcheting): wrap it further, or allow('belt-mesh', reason=...)"), "belt-mesh", arc * deg
    return PASS, f"{label} wrapped {arc:.4g}deg: at least 60deg (Gates LP&P p. 68)", None, arc * deg


def _smallest(solved, belt) -> tuple:
    toothed = [(w.spec.teeth, w.spec.label) for w in belt.wraps if w.spec.teeth]
    n, label = min(toothed)
    if n < dd.MIN_GROOVES:
        return FAIL, (f"{label} has {n} teeth, under Gates' 12-groove minimum (Table 9): a 16T or 20T pulley or "
                      f"idler"), None, n
    if n < dd.MIN_GROOVES_PREFERRED:
        return PASS, (f"the smallest toothed wrap, {label}, has {n} teeth: at least 12 (Gates Table 9); 16 to 20 are "
                      f"preferred in printers (typical)"), None, n
    return PASS, f"the smallest toothed wrap, {label}, has {n} teeth: at least 12 (Gates Table 9)", None, n


def _idlers(solved, belt) -> tuple:
    smooth = [(i, w) for i, w in enumerate(belt.wraps) if not w.spec.teeth]
    if not smooth:
        return PASS, "no smooth idler", None, None
    for i, w in smooth:
        od, side = w.spec.od, solved.side(i)
        least = dd.TOOTH_IDLER_OD if side == "teeth" else dd.BACK_IDLER_OD
        if od < least.value - 1e-9:
            if side == "teeth":
                return PASS, (f"{w.spec.label} runs on the belt's teeth, under Gates' {least} for a smooth idler there "
                              f"(Table 9: 'noise and belt wear may occur'): a toothed idler (20T: Idler(20)), a "
                              f"Ø25.4 smooth one, or allow('belt-idler', reason=...)"), "belt-idler", od * mm
            return PASS, (f"{w.spec.label} runs on the belt's back, under Gates' {least} for a flat backside idler "
                          f"(Table 9: noise and wear): a stack of F695 (Ø13), or allow('belt-idler', reason=...)"), \
                "belt-idler", od * mm
    names = ", ".join(f"{w.spec.label} on its {solved.side(i)}" for i, w in smooth)
    return PASS, f"{names}: each at least Gates' smooth idler size (Table 9)", None, None


def _faces(solved, belt) -> tuple:
    width = belt.spec.width.value
    notes = []
    for i, w in enumerate(belt.wraps):
        if w.spec.loaded:
            need = width + (dd.FACE_FLANGED if w.spec.flanged else dd.FACE_UNFLANGED).value
            rule = f"the belt + {1.0 if w.spec.flanged else 3.0:g}mm {'flanged' if w.spec.flanged else 'unflanged'}"
        else:
            need, rule = width, "the belt's width (an idler)"
        if w.spec.face < need - 1e-9:
            return PASS, (f"{w.spec.label}'s face is {w.spec.face:g}mm, under {rule}, {need:g}mm (Gates Table 23): "
                          f"the belt rubs its flanges: a wider face, or allow('belt-face', reason=...)"), "belt-face", \
                w.spec.face * mm
    small = min(w.spec.od for w in belt.wraps)
    longest = max(s.length for s in solved.path.spans)
    unflanged = [w.spec.label for w in belt.wraps if not w.spec.flanged]
    if longest >= dd.LONG_SPAN * small and unflanged:
        notes.append(f"; a {longest:.4g}mm span, 12 x the smallest wrap's Ø{small:g} or more, and {unflanged[0]} "
                     f"unflanged: Gates flanges long spans on both sides (pp. 62-63)")
    return PASS, f"every face holds the belt (Gates Table 23){''.join(notes)}", None, None


def _clamps(solved, belt) -> tuple:
    if belt.closed:
        return PASS, "a closed loop has no clamps", None, None
    for i, end in enumerate(solved.ends):
        teeth = int(end.engagement / 2 + 1e-9)
        if teeth < dd.CLAMP_TEETH_MIN:
            return FAIL, (f"{end.port} holds {teeth} teeth ({end.engagement:g}mm), under six a belt end (Polytech: 'to "
                          f"obtain full belt strength'): a clamp {dd.CLAMP_TEETH} teeth long, "
                          f"hole.belt_clamp(teeth={dd.CLAMP_TEETH})"), None, teeth
        span = solved.path.spans[0] if i == 0 else solved.path.spans[-1]
        tangent = span.end if i == 0 else span.start
        dx, dy = tangent[0] - end.point[0], tangent[1] - end.point[1]
        u = end.direction
        off = abs(u[0] * dy - u[1] * dx)
        if span.length > 1e-6 and (off > 0.2 + 1e-9 or u[0] * dx + u[1] * dy < 0):
            return FAIL, (f"{end.port} leaves the belt {off:.3g}mm off its span's tangent: its exit on the pitch line "
                          f"along the span to {belt.wraps[0 if i == 0 else -1].spec.label}, within 0.2mm (its frame's "
                          f"u along the belt toward that wrap)"), None, off * mm
    held = ", ".join(f"{e.port} {int(e.engagement / 2 + 1e-9)} teeth" for e in solved.ends)
    return PASS, f"{held}: at least six a belt end (Polytech), each on its span's tangent", None, None


def _spans(solved, belt, slide) -> tuple:
    if belt.closed:
        return PASS, "a closed loop's spans keep their length", None, None
    first, last = solved.path.spans[0], solved.path.spans[-1]
    plane = solved.plane
    dirs = [plane.dir3(s.direction) for s in (first, last) if s.length > 1e-6]
    limit = dd.MISALIGN.value
    rehorst = ("Rehorst: a span off its rail changes the loop's length over the stroke, and 'belts ... will not "
               "stretch'")
    if slide is not None:
        for s, d in zip((first, last), dirs):
            angle = math.degrees(math.acos(min(1.0, abs(sum(a * b for a, b in zip(d, slide.vector))))))
            if angle > limit + 1e-9:
                change = slide.stroke.value * (1 - math.cos(math.radians(angle)))
                return FAIL, (f"a clamp's span is {angle:.3g}deg off the slide {slide!r} (Gates' 1/4, read as degrees, "
                              f"p. 64): its length changes {change:.3g}mm over the stroke ({rehorst}): put the clamp on "
                              f"the line of its pulley's tangent, parallel to the slide"), None, angle * deg
        return PASS, f"the clamps' spans run with the slide, within {limit:g}deg (Gates p. 64)", None, None
    if len(dirs) == 2:
        angle = math.degrees(math.acos(min(1.0, abs(sum(a * b for a, b in zip(*dirs))))))
        if angle > limit + 1e-9:
            return FAIL, (f"the clamps' spans are {angle:.3g}deg apart: both must run with the slide ({rehorst}); "
                          f"give belt_ok(belt, slide=...) to check each against it"), None, angle * deg
    return PASS, (f"the clamps' spans are parallel, within {limit:g}deg (give belt_ok(belt, slide=...) to check them "
                  f"against the slide)"), None, None


def _range_lengths(node, belt) -> tuple[float, float] | None:
    if belt.tensioner is None:
        return None
    t = belt.tensioner
    return tuple(solve_belt(node, belt, tensioner_moves(node, belt, p)).length for p in (t.lo, t.hi))


def _length(solved, belt, node) -> tuple:
    if not belt.closed:
        return PASS, (f"an open belt: cut {solved.purchase:g}mm (the {solved.length:.4g}mm path and "
                      f"{' + '.join(f'{e.engagement:g}' for e in solved.ends)}mm clamped, to an even mm); open belt is "
                      f"sold in 100mm steps (typical)"), None, solved.purchase * mm
    stock = dd.stock_lengths(belt.spec.width)
    tol = 2 * dd.cd_tolerance(solved.length * mm).value
    span = _range_lengths(node, belt)
    lo, hi = (solved.length - tol, solved.length + tol) if span is None else (min(span) - tol, max(span) + tol)
    found = [L for L in stock if lo - 1e-9 <= L <= hi + 1e-9]
    if found:
        best = min(found, key=lambda L: abs(L - solved.length))
        where = "Gates 2MR" if best in dd.GATES_2MR else "hobby lists (typical)"
        how = ("with fixed centres: Gates holds them to 0.05-0.08mm, its Table 11 tolerance is wider: give it a "
               "tensioner" if span is None else f"the tensioner reaches it (the path {min(span):.4g} to "
               f"{max(span):.4g}mm over its range)")
        return PASS, f"a {best}mm stock loop ({where}), the path {solved.length:.4g}mm: {how}", None, best * mm
    near = sorted(stock, key=lambda L: abs(L - solved.length))[:2]
    return FAIL, (f"no stock loop between {lo:.4g} and {hi:.4g}mm (the path {solved.length:.4g}mm"
                  f"{'' if span is None else ' over the tensioner range'}, Gates Table 11's tolerance): the nearest are "
                  f"{' and '.join(f'{L}mm' for L in sorted(near))} (Gates 2MR, hobby lists): move the shafts, or a "
                  f"tensioner whose range reaches one (tensioner=)"), None, solved.length * mm


def _tensioner(solved, belt, node, slack) -> tuple:
    spec = belt.spec
    if belt.tensioner is None:
        why = ("its clamps adjust in whole teeth, 2mm (Prusa moves the belt 1-2 teeth): add a screw tensioner (an "
               "idler on a slot, a pull screw) and give tensioner=" if not belt.closed else
               "a closed loop needs an adjustable centre (Gates Table 11): add a tensioner and give tensioner=")
        return PASS, f"no tensioner: {why}, or allow('belt-tensioner', reason=...)", "belt-tensioner", None
    if not belt.lockable:
        return PASS, (f"{belt.tensioner!r} is a free spring on an axis that reverses: Gates never recommends a dynamic "
                      f"spring-loaded idler there (p. 68): lock it after tensioning (lockable=True), or "
                      f"allow('belt-tensioner', reason=...)"), "belt-tensioner", None
    lo, hi = _range_lengths(node, belt)
    given = abs(hi - lo)
    L = solved.purchase
    stretch = spec.t_general.value * L / spec.ea.value
    tol = 4 * dd.cd_tolerance(L * mm).value if belt.closed else 0.0
    slack_mm = (slack if slack is not None else dd.INSTALL_SLACK).value
    need = 2.0 + stretch + tol + 2 * slack_mm
    inputs = (Input("T", spec.t_general, "datasheet", "Gates Table 8 (general)"),
              Input("L", L * mm, "measured", belt.path), Input("EA", spec.ea, "datasheet", "Gates Table 6"),
              Input("slack", slack_mm * mm, "declared" if slack is not None else "typical",
                    "aicad's default (Gates: 'determined experimentally')" if slack is None else ""))
    budget = (f"2mm (a tooth) + {stretch:.3g}mm stretch at Gates' general {spec.t_general.value:.3g}N (T·L/EA) "
              f"{f'+ {tol:.3g}mm length tolerance (Table 11) ' if tol else ''}+ 2 x {slack_mm:g}mm installation slack")
    if given < need - 1e-9:
        return PASS, (f"its range takes up {given:.3g}mm of belt; it needs {need:.3g}mm: {budget}: lengthen its range "
                      f"(Gates pp. 66-67), or allow('belt-tensioner', reason=...)"), "belt-tensioner", inputs
    return PASS, f"its range takes up {given:.3g}mm of belt, at least {need:.3g}mm: {budget}", None, inputs


def _tension(solved, belt) -> tuple:
    spec = belt.spec
    span = max(s.length for s in solved.path.spans) / 1000  # m
    mu, alt = spec.mass_per_m.to(g / m) / 1000, spec.mass_per_m_alt.to(g / m) / 1000  # kg/m

    def hz(t, mass):
        return math.sqrt(t / mass) / (2 * span)

    general, least = spec.t_general.value, spec.t_min.value
    return PASS, (f"Gates per span: minimum {least:.3g}N, general {general:.3g}N (Tables 7, 8); hobby machines run "
                  f"near the minimum (Voron: 110Hz on 150mm, 'roughly 2lb'). Its longest span, {span * 1000:.4g}mm: "
                  f"{general:.3g}N plucks at {hz(general, mu):.3g}Hz and {least:.3g}N at {hz(least, mu):.3g}Hz at "
                  f"{mu * 1000:.3g} g/m ({hz(general, alt):.3g}Hz and {hz(least, alt):.3g}Hz at {alt * 1000:.3g} g/m: "
                  f"the sources disagree)"), None, None


def measure_belt_rule(node: Built, decl):
    """`decl` (a `BeltRule`) on `node`'s belt."""
    from aicad.kernel.measure import _result

    belt = decl.belt
    solved = solve_belt(node, belt)
    rule = decl.rule
    inputs = ()
    if rule == "teeth":
        status, message, warns, measured = _teeth(solved, belt)
    elif rule == "wrap":
        status, message, warns, measured = _wrap(solved, belt)
    elif rule == "smallest":
        status, message, warns, measured = _smallest(solved, belt)
    elif rule == "idlers":
        status, message, warns, measured = _idlers(solved, belt)
    elif rule == "faces":
        status, message, warns, measured = _faces(solved, belt)
    elif rule == "clamps":
        status, message, warns, measured = _clamps(solved, belt)
    elif rule == "spans":
        status, message, warns, measured = _spans(solved, belt, decl.slide)
    elif rule == "length":
        status, message, warns, measured = _length(solved, belt, node)
    elif rule == "tensioner":
        status, message, warns, inputs = _tensioner(solved, belt, node, decl.slack)
        measured, inputs = None, inputs or ()
    else:
        status, message, warns, measured = _tension(solved, belt)
    return _result(node, decl, status, message, measured, None, warns=warns, inputs=inputs)
```

- [ ] **Step 5: `hole.belt_clamp`.** In `src/aicad/hole/spec.py`: `ALLOWANCES = ("hole", "none", *BORE_FITS, "nut", "clamp")`; `SHAPES = ("circle", "d", "cone", "hex", "rect")`; `HoleSpec` gains, after `inset`:

```python
    # G2b, a belt clamp's (`hole.belt_clamp`): the teeth moulded in (None: a plain slot), the slot's length, the
    # drilled face's axis it runs along ("u" or "v"), the wall its ridges stand on ("+u", "-u", "+v", "-v")
    teeth: int | None = None
    clamp_length: Quantity | None = None
    along: str | None = None
    teeth_on: str | None = None
```

  and `resolve`, beside the nut's:

```python
            elif s.allowance == "clamp":  # G2b: a belt clamp's slot, its play across the belt on every process
                add, why = p.fits["clearance"].value, "[fits] clearance (a belt slot's play, every process)"
```

  At the end of `src/aicad/hole/make.py`:

```python
CLAMP_DEPTH = 0.5 * mm  # assumed: how far a belt clamp's slot runs past the belt's width (G2b)
CLAMP_PLAIN = 16 * mm  # a plain slot's default length: eight teeth (G2b; Polytech's six at least)
TEETH_ON = {"u": ("+v", "-v"), "v": ("+u", "-u")}


def belt_clamp(width: Quantity = 6 * mm, teeth=8, *, length: Quantity | None = None, along: str = "u",
               teeth_on: str | None = None) -> HoleSpec:
    """A printed clamp for a GT2 belt's end (G2b spec §2): a slot drilled into the face, `along` its u or v, as deep
    as the belt is wide + 0.5mm (assumed), as wide as the belt is thick (1.38mm, NopSCADlib) + `[fits] clearance`; with
    `teeth` (default 8: a printed clamp's 8 to 10, Polytech's six at least) ridges 0.75mm tall and 1mm wide at the 2mm
    pitch on its `teeth_on` wall (default "-v", or "-u" along v) that the belt's teeth drop between; `teeth=False` a
    plain slot `length` long (default 16mm) for a screwed plate. A port on it (`self.port("clamp_a", self.clamp_a)`)
    is a `mech.Belt` end: the belt leaves the slot's end that faces its next wrap, on its pitch line, `pitch_offset`
    from the slot's centre line away from the ridged wall (the belt centred in its play), on its mid-plane
    (`CLAMP_DEPTH` + half its width below the face)."""
    from aicad.parts.drive_data import CLAMP_PRINTED, CLAMP_TEETH, POLYTECH, gt2_belt

    source = caller_source()
    belt = gt2_belt(require(width, "length", "hole.belt_clamp width", source))
    if teeth is False:
        L = CLAMP_PLAIN if length is None else require(length, "length", "hole.belt_clamp length", source)
        if not L.value > 0:
            raise HoleError(f"hole.belt_clamp length must be positive, got {L}", source=source)
        count = None
    elif isinstance(teeth, int) and not isinstance(teeth, bool) and teeth >= 1:
        if length is not None:
            raise HoleError("hole.belt_clamp length= is a plain slot's (teeth=False); a toothed one is its teeth x "
                            "2mm long", source=source)
        count, L = teeth, teeth * belt.pitch
    else:
        raise HoleError(f"hole.belt_clamp teeth is a whole number of teeth (default {CLAMP_TEETH}: six at least, "
                        f"Polytech) or False for a plain slot, got {value_text(teeth)}", source=source)
    if along not in TEETH_ON:
        raise HoleError(f"hole.belt_clamp along is 'u' or 'v' (the drilled face's axis it runs along), got "
                        f"{value_text(along)}", source=source)
    wall = TEETH_ON[along][1] if teeth_on is None else teeth_on
    if wall not in TEETH_ON[along]:
        raise HoleError(f"hole.belt_clamp teeth_on is {' or '.join(repr(w) for w in TEETH_ON[along])} for a slot "
                        f"along {along}, got {value_text(teeth_on)}", source=source)
    depth = belt.width + CLAMP_DEPTH
    thick = Quantity(belt.thickness.value, "length")
    slot = Segment("rect", thick, depth, role="clamp", allowance="clamp",
                   label=f"slot ({L} long, {depth} deep)", note=f"the GT2 belt's {thick} thickness (NopSCADlib)")
    what = f"{count} teeth: ridges 0.75mm x 1mm at the 2mm pitch (typical)" if count else "a plain slot"
    sources = (f"{what}; engaged six teeth at least: {POLYTECH}", f"a printed clamp's 8 to 10 teeth: {CLAMP_PRINTED}",
               "the slot 0.5mm deeper than the belt is wide (assumed)")
    call = ("hole.belt_clamp(" + (f"width={_py(belt.width)}" if belt.width.value != 6 else "")
            + ("" if teeth == 8 else ("teeth=False" if teeth is False else f"teeth={teeth}"))
            + (f", length={_py(L)}" if teeth is False and length is not None else "")
            + (f", along={along!r}" if along != "u" else "") + (f", teeth_on={wall!r}" if teeth_on else "") + ")")
    call = call.replace("(, ", "(").replace("6*mm)teeth", "6*mm, teeth")
    return HoleSpec("belt_clamp", belt, None, (slot,), sources=sources, call=call, teeth=count, clamp_length=L,
                    along=along, teeth_on=wall)


def clamp_pitch_offset(spec: HoleSpec) -> float:
    """How far (mm) a clamp's belt's pitch line lies from its slot's centre line, away from the ridged wall: the belt
    centred in its play, its tooth tips half its thickness from the centre, the pitch line 1.004mm over them."""
    belt = spec.item
    return belt.pitch_height.value - belt.thickness.value / 2
```

  `hole/__init__.py` exports `belt_clamp`, `clamp_pitch_offset`; `holes_text` gains a line: "`hole.belt_clamp(width=6*mm, teeth=8)`: a printed tooth clamp for a GT2 belt's end (a slot, ridges on its -v wall); a port on it is a `mech.Belt` end (aicad help belts)".

- [ ] **Step 6: The clamp's tool.** In `src/aicad/kernel/holes.py`, before `cut_radius`:

```python
def is_clamp_tooth(tags_a, tags_b) -> bool:
    """Whether two faces bound one of a belt clamp's ridges (G2b, `hole.belt_clamp`): both a clamp's `teeth`, of one
    feature. A ridge is sized to the belt's teeth, not a wall: the wall lints and `min_wall` leave it out."""
    a = {(t.feature, t.index) for t in tags_a if t.role == "teeth"}
    return bool(a & {(t.feature, t.index) for t in tags_b if t.role == "teeth"})


RIDGE_H, RIDGE_W = 0.75, 1.0  # mm: a clamp's ridge, the belt's tooth height tall, half the 2mm pitch wide (typical)


def belt_clamp_tool(feature, f: Frame, centre: Vec, segments: list, index) -> TaggedShape:
    """A belt clamp's tool (G2b): the slot's outline on the drilled face, `along` its u or v, the resolved gap
    across, its ridges notched in from the `teeth_on` wall, extruded along -n its depth. Faces: the mouth `start`, the
    floor `bottom`, the ridges' `teeth`, the rest `clamp`."""
    spec = feature.spec
    (slot,) = segments
    L, h, depth = spec.clamp_length.value, slot.d / 2, slot.length
    a, c = (f.u, f.v) if spec.along == "u" else (f.v, tuple(-x for x in f.u))  # a x c = n
    side = -1 if spec.teeth_on in ("-v", "+u") else 1  # the ridged wall at c = side * h ("+u" is -c along v)
    pts = [(-L / 2, -h)]
    keys = []
    for k in range(spec.teeth or 0):  # canonical: the ridged wall at c = -h, the ridges rising into the slot
        x = -L / 2 + 2 * k + 1
        pts += [(x - RIDGE_W / 2, -h), (x - RIDGE_W / 2, -h + RIDGE_H), (x + RIDGE_W / 2, -h + RIDGE_H),
                (x + RIDGE_W / 2, -h)]
        keys += [f"w{k}", f"t{k}a", f"t{k}b", f"t{k}c"]
    pts += [(L / 2, -h), (L / 2, h), (-L / 2, h)]
    keys += ["wall", "end_b", "back", "end_a"]
    edges = [(key, pts[i], pts[(i + 1) % len(pts)]) for i, key in enumerate(keys)]
    if side > 0:  # mirrored across the slot's centre line, reversed to stay counterclockwise
        edges = [(key, (q[0], -q[1]), (p[0], -p[1])) for key, p, q in reversed(edges)]
    frame = Frame(centre, a, c, f.n)
    keyed = [(key, _line(frame, p, q)) for key, p, q in edges]
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-x * depth for x in f.n), None, "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start":
            faces[key] = frozenset({Tag(feature, "start", index=index)})
        elif tag.role == "end":
            faces[key] = frozenset({Tag(feature, "bottom", index=index)})
        elif tag.key is not None and str(tag.key).startswith("t"):
            faces[key] = frozenset({Tag(feature, "teeth", index=index)})
        else:
            faces[key] = frozenset({Tag(feature, "clamp", index=index)})
    return TaggedShape(shape, TagTable(faces))
```

  `cut_radius` returns, for a belt clamp, its slot's half diagonal: `if feature.spec.purpose == "belt_clamp": return math.hypot(feature.spec.clamp_length.value / 2, resolved.segments[0].d / 2)`. In `spec_holes`, the tool dispatch gains a first branch `if feature.spec.purpose == "belt_clamp": tool = belt_clamp_tool(feature, f, centre, segments, i)` (a clamp is blind by its spec's depth, so it takes the blind path). In `src/aicad/kernel/lint.py`, beside `_is_bridge_layer`:

```python
def _is_clamp_tooth(source, a, b) -> bool:
    """Whether faces `a` and `b` bound a belt clamp's ridge (`kernel.holes.is_clamp_tooth`, G2b)."""
    from aicad.kernel.holes import is_clamp_tooth

    table = getattr(source, "table", None)
    return table is not None and is_clamp_tooth(table.get(FaceKey(a), ()), table.get(FaceKey(b), ()))
```

  and `thin_walls` skips a pair when `_is_bridge_layer(source, face_a, face_b) or _is_clamp_tooth(source, face_a, face_b)`.

- [ ] **Step 7: A clamp port is a belt's end.** `src/aicad/kernel/belts.py`'s `end_exits` becomes:

```python
def end_exits(node: Built, port, moves: dict | None = None) -> list[tuple[tuple, tuple, float]]:
    """A clamp end's exits `(point, direction, engagement)` in the assembly's frame: a frame port's origin and u
    (12mm engaged: six teeth); a `hole.belt_clamp` port's two slot ends (G2b Task 7), each on the belt's pitch line
    (`clamp_pitch_offset` from the slot's centre line, away from its ridges) and mid-plane (half the belt's width
    + `CLAMP_DEPTH` below the face), its direction out of the slot, engaging the clamp's teeth x 2mm (a plain
    slot's length)."""
    from aicad.core.features import Holes
    from aicad.hole.make import CLAMP_DEPTH, clamp_pitch_offset

    frame = port_frame(node, port)
    trsf = None if moves is None else moves.get(port.owner.name)
    ref = port.ref
    if isinstance(ref, Holes) and ref.spec is not None and ref.spec.purpose == "belt_clamp":
        spec = ref.spec
        a, c = (frame.u, frame.v) if spec.along == "u" else (frame.v, tuple(-x for x in frame.u))
        side = -1 if spec.teeth_on in ("-v", "+u") else 1
        off = -side * clamp_pitch_offset(spec)
        down = spec.item.width.value / 2 + CLAMP_DEPTH.value
        L = spec.clamp_length.value
        engaged = 2.0 * spec.teeth if spec.teeth else L
        out = []
        for s in (1, -1):
            p = tuple(o + s * L / 2 * x + off * y - down * z for o, x, y, z in zip(frame.origin, a, c, frame.n))
            point, direction = _moved(p, tuple(s * x for x in a), trsf)
            out.append((point, direction, engaged))
        return out
    point, u = _moved(frame.origin, frame.u, trsf)
    return [(point, u, ENGAGED_PLAIN)]
```

  and `kits/mech/belt.py`'s `_end` already takes a port on a `belt_clamp` Holes (Task 5).

- [ ] **Step 8: Run the tests:** `uv run pytest tests/mech/test_belt_ok.py tests/holes/test_belt_clamp.py tests/mech/test_belt.py tests/holes tests/kernel/test_m2d_lints.py tests/test_build.py tests/test_schema.py tests/test_meta.py -q`. Expected: all pass.

- [ ] **Step 9: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/_build.py src/aicad/diagnostics.py src/aicad/hole/ src/aicad/kernel/holes.py src/aicad/kernel/lint.py src/aicad/kernel/belts.py src/aicad/kernel/belt_checks.py src/aicad/kits/mech/belt_checks.py src/aicad/kits/mech/__init__.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/mech/test_belt_ok.py tests/holes/test_belt_clamp.py tests/kernel/test_m2d_lints.py
git commit -m "G2b Task 7: belt_ok's ten rules, sourced (Gates, Polytech, Rehorst); a passing check that warns gives an allowable warning; an engineering check's inputs; hole.belt_clamp, a printed tooth clamp whose port is a belt's end

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 8: `mass` in checks, `drives`, `sag` and `lifts` (model: opus)

**Files:**
- Create: `src/aicad/kits/mech/sizing.py` (pure: `Drives`, `Sag`, `Lifts`, `drives`, `sag`, `lifts`, `torque_text`, `force_text`), `src/aicad/kernel/sizing.py` (`measure_drives`, `measure_sag`, `measure_lifts`), `src/aicad/kernel/mass.py` (`MassReader`, `mass_and_centre`), `tests/mech/test_sizing.py`.
- Modify: `src/aicad/checks.py` (`_MASS`, `mass()` at its end; `from contextvars import ContextVar`), `src/aicad/core/part.py` (`Part.mass`, `PartPattern.mass` properties), `src/aicad/kernel/measure.py` (`run_checks` :115-126 sets `_MASS`; `_run_one` dispatches the three), `src/aicad/kits/mech/__init__.py` (`drives`, `sag`, `lifts`), `src/aicad/__init__.py` (`mass` from `aicad.checks`), `src/aicad/diagnostics.py` (`ALLOWABLE`: `inertia-ratio`, `servo-preload`, `rod-sag`), main spec §4.2 (the three codes, "warning, allowable: a passing `drives`, `lifts` or `sag` check's warning (G2b)").
- Modify (tests): `tests/kernel/test_m2d_lints.py:441` (the allowable codes that are not lints gain `"inertia-ratio", "servo-preload", "rod-sag"`: warnings from checks, not lints).

**Interfaces:**
- *Consumes:* Task 1's units; Task 2's `drive_data` (`ETA`, `SAFETY`, `INERTIA_OPEN`, `INERTIA_CLOSED`, `INERTIA_CLOSE`, `MU_BALL_BUSHING`, `MU_RAIL`, `MU_PRINTED`, `SEAL_DRAG`, `E_STEEL`, `SAG_LIMIT`, `SERVO_FRACTION`, `HORN_ASSUMED`, `G`, `LOW_SPEED`, `teeth_factor`, `MotorTorque`); Task 3's `Nema`, `Servo`; Task 5's `Belt`, `solve_belt`; Task 6's belt `Train` links; Task 7's `Input`, `_result(..., warns=, inputs=)`, `_check_warnings`; D1's `Rod`, `LinearBearing`, `Carriage`, `hole_axes`, `_world`, `Rays`.
- *Produces:* `mass(part, *more) -> Quantity` (grams, `dim` "mass"), `Part.mass`, `PartPattern.mass`, `aicad.checks._MASS`; `drives(motor, load, *, accel, speed, safety=None, via=None, closed_loop=False, friction=None, name=None) -> Drives`; `sag(rod, load, span=None, *, limit=None, share=None, name=None) -> Sag`; `lifts(servo, load, arm=None, *, preload=None, name=None) -> Lifts` (Task 9 adds a `Follower` load); `torque_text(q)` ("58mN·m"); kernel `MassReader(root, profile)` (`reader(part) -> grams`, `.nodes(part)`, `.profile`), `mass_and_centre(nodes, profile) -> (grams, centre)`, `measure_drives/sag/lifts(node, decl, reader) -> CheckResult`, `child_depth(child, a, into, radius)`.

The code below ran while planning in a copy of `src/` with Tasks 1 to 7: these 12 tests passed, and so did `tests/core`, `tests/test_build.py`, `tests/test_errors.py`, `tests/parts` and `tests/test_measure.py` (1,009; `tests/test_meta.py`'s §4.2 pin waits for this task's spec lines). Its `drives` reads, on the probe's 1.2kg gantry: "57.7mN·m needed (x2) at 300rpm, 331mN·m available: x5.7; inertia ratio 8.6 (limit 10, Oriental); belt pull 3.62N against Gates' rated 173N (Table 6, x1 at 10 teeth): x48; a stalled motor pulls 75.4N (SDP/SI's 26.2N is a conservative note); T_L = F·r/η ...".

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_sizing.py`:

```python
"""The engineering checks (G2b Task 8, spec §3, §9): mass read in checks(); drives (Oriental's chain, MOONS' pull-out,
the inertia ratio), sag (the beam bounds), lifts (half the stall); each with its record."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, N, Part, build, check, deg, g, hole, kg, mass, mm, s, xyz
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.parts import Idler, Nema, Pulley, Rod, Servo

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Gantry(Part):
    """A steel block over the top run (its mass the gantry's), its two clamp frames on the run."""

    process = "none"
    material = "steel"
    depth = 30.6 * mm  # 100 x 50 x 30.6mm of steel: 1201g; with the band's 6.7g the probe's 1.2kg gantry

    def build(self):
        self.block = Box(100 * mm, 50 * mm, self.depth).at(150 * mm, R * mm + 30 * mm, PLANE)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Axis(Assembly):
    gantry_depth = 30.6 * mm
    motor_length = 40 * mm
    accel = 2000 * mm / s ** 2
    speed = 200 * mm / s

    def build(self):
        self.motor = Nema(17, self.motor_length).at(0 * mm, 0 * mm, -10 * mm, axis="-z")
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.gantry = type("G", (Gantry,), {"depth": self.gantry_depth})()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.gantry.clamp_a,
                                                                                  self.gantry.clamp_b))

    def train(self):
        slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
        return mech.Train([(self.belt, self.pulley, slide)])

    def checks(self):
        yield mech.drives(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=1.2 * N)
        yield check("the gantry's mass is read", self.gantry.mass > 1 * kg, measured=mass(self.gantry))


def _drives(**attrs):
    result = build(type("A", (Axis,), attrs)())
    return next(c for c in result.checks if c.name.startswith("drives")), result


def test_the_probes_gantry_passes_and_its_inertia_ratio_is_about_9():
    """Spec §9.1: the inertia ratio on the probe's gantry (1.2kg, 20T, 40mm motor), about 9 (MOONS' 57g·cm² rotor:
    8.6); spec §3's chain: about 58mN·m needed at 300rpm, 331 available."""
    c, result = _drives()
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    assert 1.19 < m < 1.22
    ratio = m * 1000 * R ** 2 / 5700
    assert c.status == "pass" and c.warns is None and f"inertia ratio {ratio:.1f} (limit 10, Oriental)" in c.message
    need = (1.2 * R / 0.85 + (m * 2000 / 1000 * R / 0.85 + 57e-7 * 2000 / R * 1000)) * 2 / 1000  # N·m
    assert c.measured.to(N * mm) / 1000 == pytest.approx(need, rel=1e-3)
    assert "at 300rpm, 331mN·m available" in c.message and "MOONS 2013" in c.message
    assert {"m", "a", "v", "r", "η", "S_f", "holding", "rotor"} <= {i.name for i in c.inputs}
    read = next(x for x in result.checks if x.name == "the gantry's mass is read")
    assert read.status == "pass" and read.measured.to(g) == pytest.approx(1201.6, abs=1)


def test_drives_warns_at_a_9_5_to_1_inertia_ratio():
    """Spec §9.2: drives warns at a 9.5:1 inertia ratio (a 1.34kg gantry)."""
    c, result = _drives(gantry_depth=34 * mm)
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    assert m * 1000 * R ** 2 / 5700 == pytest.approx(9.5, abs=0.1)
    assert c.status == "pass" and c.warns == "inertia-ratio" and "close" in c.message
    assert any(d.code == "inertia-ratio" and d.level == "warning" for d in result.diagnostics)


@pytest.mark.parametrize("attrs, words", [
    ({"accel": 60000 * mm / s ** 2}, "short; a longer motor, a smaller pulley or less acceleration"),
    ({"speed": 1300 * mm / s}, "past MOONS' pull-out curve (1800rpm, 24V)"),
    ({"motor_length": 20 * mm}, "has no torque data in aicad.parts"),
])
def test_drives_fails(attrs, words):
    c, _ = _drives(**attrs)
    assert c.status == "fail" and words in c.message, c.message


def test_mass_outside_a_build_names_where_it_works():
    with pytest.raises(ModelError) as exc:
        mass(Rod(8 * mm, 100 * mm))
    assert exc.value.code == "bad-check-args" and "aicad measure" in exc.value.message


class Block(Part):
    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 20 * mm, 20 * mm)
        self.seat = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=0 * mm, z=10 * mm)]).through(self.body.left)


class Rail(Assembly):
    """An 8mm rod 400mm long along x, in two 10mm blocks at its ends: a 380mm free span."""

    d = 8 * mm

    def build(self):
        self.a = Block().at(5 * mm, 0 * mm, 0 * mm)
        self.b = Block().at(395 * mm, 0 * mm, 0 * mm)
        self.rod = Rod(self.d, length=400 * mm).at(0 * mm, 0 * mm, 10 * mm, axis="+x")

    def checks(self):
        yield mech.sag(self.rod, 1.0197 * kg, 400 * mm, share=2)
        yield mech.sag(self.rod, 1.0197 * kg, share=2, name="from its supports")


def test_sag_by_the_research_numbers():
    """axis_sizing_checks §5: 8mm, 400mm, 5N: 0.166mm simply supported + 0.032mm of its own weight."""
    result = build(Rail())
    c = next(x for x in result.checks if x.name.startswith("sag"))
    assert c.measured.value == pytest.approx(0.1658 + 0.0321, abs=2e-3) and c.warns == "rod-sag"
    assert "0.0413mm with fixed ends" in c.message or "with fixed ends" in c.message
    ten = build(type("T", (Rail,), {"d": 10 * mm})())
    c10 = next(x for x in ten.checks if x.name.startswith("sag"))
    assert c10.measured.value == pytest.approx(0.0679 + 0.0207, abs=2e-3) and c10.warns is None


def test_sag_reads_its_span_from_its_supports():
    result = build(Rail())
    c = next(x for x in result.checks if x.name == "from its supports")
    span = next(i.value for i in c.inputs if i.name == "span")
    assert span.value == pytest.approx(380.0, abs=0.01)


class Lift(Assembly):
    load = 30 * g
    preload = None

    def build(self):
        self.servo = Servo("SG90")

    def checks(self):
        yield mech.lifts(self.servo, self.load, arm=12 * mm, preload=self.preload)


@pytest.mark.parametrize("attrs, status, warns, words", [
    ({}, "pass", None, "on a 12mm arm"),
    ({"preload": 5 * N}, "pass", "servo-preload", "rubber bands can dramatically reduce"),
    ({"load": 1 * kg}, "fail", None, "short"),
])
def test_lifts(attrs, status, warns, words):
    result = build(type("L", (Lift,), attrs)())
    c = next(x for x in result.checks if x.name.startswith("lifts"))
    assert (c.status, c.warns) == (status, warns) and words in c.message, c.message


def test_a_gantry_on_two_rods_reports_its_racking():
    """Spec §3: racking, info inside drives for a one-sided gantry: the yaw as radial load on the bushings against
    their rating, the span against 1m."""
    from aicad import Pose
    from aicad.parts import LinearBearing

    class Railed(Axis):
        def build(self):
            super().build()
            y0 = R * mm + 30 * mm
            self.rods = Rod(8 * mm, length=400 * mm).at_each([Pose(-50 * mm, y0 + dy, 30 * mm) for dy in
                                                                (-20 * mm, 20 * mm)])
            self.bushes = LinearBearing("LM8UU").at_each([Pose(x, y0 + dy, 30 * mm) for x in (110 * mm, 166 * mm)
                                                          for dy in (-20 * mm, 20 * mm)])

        def train(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm), carried=[self.bushes],
                               rides=[self.rods])
            return mech.Train([(self.belt, self.pulley, slide)])

    c = next(x for x in build(Railed()).checks if x.name.startswith("drives"))
    assert c.status == "pass" and "racking: the belt" in c.message and "THK 388E" in c.message, c.message
    assert "the rods 40mm apart, under the 1m" in c.message, c.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_sizing.py -q` gives `ImportError: cannot import name 'mass' from 'aicad'`.

- [ ] **Step 3: `mass` in checks.** At the end of `src/aicad/checks.py` (with `from contextvars import ContextVar` at the top):

```python
# G2b: the evaluated tree's mass reader while `run_checks` runs (`aicad.kernel.mass.MassReader`), else None
_MASS: ContextVar = ContextVar("aicad_mass", default=None)


def mass(part, *more) -> Quantity:
    """The evaluated mass of `part` and `more` (child parts, part patterns, any part of the build) inside `checks()`
    (G2b spec §3): each body's volume times its material's density, as `aicad measure`'s `mass()`; `part.mass` is
    the same. Outside a build's checks there is no evaluated model: `bad-check-args`, naming `aicad measure`."""
    from aicad.core.units import Quantity

    reader = _MASS.get()
    source = caller_source()
    if reader is None:
        raise ModelError("mass(...) reads the evaluated model: call it inside checks() while a build runs; outside "
                         "one, aicad measure FILE \"mass(<path>)\"", code="bad-check-args", source=source)
    total = 0.0
    for p in (part, *more):
        if not isinstance(p, (Part, PartPattern)):
            raise ModelError(f"mass takes parts or part patterns (self.gantry), got {value_text(p)}",
                             code="bad-check-args", source=source)
        try:
            total += reader(p)
        except ModelError as err:
            raise ModelError(err.message, code="bad-check-args", source=source) from None
    return Quantity(total, "mass")
```

  `src/aicad/core/part.py`: `Part` gains, before `kind`,

```python
    @property
    def mass(self):
        """The evaluated mass inside `checks()` (G2b: `aicad.checks.mass(self)`); reserved, as every property is."""
        from aicad.checks import mass

        return mass(self)
```

  and `PartPattern` the same (its instances' mass). A property is a reserved name (`Node._reserved`), so a part may no longer name a param or class attribute `mass`; no part in `src`, `examples`, `tests` or the practice projects does. `src/aicad/kernel/mass.py`:

```python
"""Masses inside `checks()` (G2b spec §3): `run_checks` sets `aicad.checks._MASS` to a reader of the evaluated tree, so
`mass(part)` and `part.mass` read each body's volume times its own material's density, as `aicad measure`'s
`mass()` does (a `Tool` has none)."""
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import volume_props
from aicad.process import material_of


def _walk(node: Built):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def mass_and_centre(nodes, profile) -> tuple[float, tuple | None]:
    """The grams and the centre of mass (world) of the bodies under `nodes`."""
    total, moment = 0.0, [0.0, 0.0, 0.0]
    for top in nodes:
        for n in _walk(top):
            if n.body is None or n.part.kind == "tool":
                continue
            props = volume_props(n.body.shape)
            c = props.CentreOfMass()
            vol, centre = props.Mass(), (c.X(), c.Y(), c.Z())
            grams = vol / 1000 * material_of(n.part, profile).density.value
            total += grams
            moment = [m + grams * c for m, c in zip(moment, centre)]
    return total, (tuple(m / total for m in moment) if total else None)


class MassReader:
    """`reader(part)`: the grams of `part` (a part or a part pattern) in the evaluated tree `root`."""

    def __init__(self, root: Built, profile):
        self.profile = profile
        self.index = {id(n.part): n for n in _walk(root)}

    def nodes(self, part) -> list:
        if isinstance(part, PartPattern):
            return [n for p in part.instances for n in self.nodes(p)]
        node = self.index.get(id(part))
        if node is None:
            raise ModelError(f"mass({getattr(part, 'path', part)}): not a part of this build", code="bad-check-args")
        return [node]

    def __call__(self, part) -> float:
        return mass_and_centre(self.nodes(part), self.profile)[0]
```

  `run_checks` sets the reader for its whole run:

```python
    from aicad.checks import _MASS
    from aicad.kernel.mass import MassReader

    results: list[CheckResult] = []
    token = _UNITS.set({})
    mass_token = _MASS.set(MassReader(built, profile))  # G2b: mass() and part.mass inside checks()
    try:
        ...  # as today
    finally:
        _UNITS.reset(token)
        _MASS.reset(mass_token)
```

- [ ] **Step 4: The checks, pure.** `src/aicad/kits/mech/sizing.py`:

```python
"""The engineering checks (G2b spec §3): `drives` (a motor sized for its load, Oriental Motor's chain), `sag` (a guide
rod's deflection) and `lifts` (a servo's pen lift). Each is a declaration the kernel measures on the evaluated model
(`aicad.kernel.sizing`): the moved masses are read, never typed; every input carries its provenance (measured,
declared, datasheet, typical) and source, in the check's `inputs`; torque short is an error, an inertia ratio close
to its limit, a rod's sag over its judged limit and a servo holding a preload are warnings, the margins info.

    yield mech.drives(self.y_motor, y_train, accel=2000 * mm / s**2, speed=200 * mm / s)
    yield mech.sag(self.y_rods[0], y_slide)
    yield mech.lifts(self.servo, pen_follower)

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.checks import Declaration, check_part
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


def torque_text(q: Quantity) -> str:
    """A torque as the checks print it: `58mN·m` under 1N·m, else `0.48N·m`."""
    from aicad.core.units import N, m

    v = q.to(N * m)
    return f"{v * 1000:.3g}mN·m" if abs(v) < 1 else f"{v:.3g}N·m"


def force_text(q: Quantity) -> str:
    return f"{q.value:.3g}N"


@dataclass(frozen=True, eq=False)
class Drives(Declaration):
    """`drives(...)`'s declaration (G2b spec §3): `motor` (a `Nema` child), the `slide` it moves and the `link` that
    moves it (a `Belt` and its `pulley`, or a `LeadScrewPair`), `accel`, `speed`, `safety`, `closed_loop`, `friction`
    (a force, or None: by the slide's bearings)."""

    motor: object = None
    slide: object = None
    link: object = None
    pulley: object = None
    accel: Quantity | None = None
    speed: Quantity | None = None
    safety: float | None = None
    closed_loop: bool = False
    friction: Quantity | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"drives({short_name(self.motor)})"


@dataclass(frozen=True, eq=False)
class Sag(Declaration):
    """`sag(...)`'s declaration (G2b spec §3): `rod` (a `Rod` child), its `load` (a `Slide`, parts, or a mass),
    `span` (or None: from its supports), `limit`, `share` (the rods carrying the load, or None)."""

    rod: object = None
    load: object = None
    span: Quantity | None = None
    limit: Quantity | None = None
    share: int | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"sag({short_name(self.rod)})"


@dataclass(frozen=True, eq=False)
class Lifts(Declaration):
    """`lifts(...)`'s declaration (G2b spec §3): `servo` (a `Servo` child), its `load` (a `Follower`, parts, or a
    mass), `arm` (or None: the horn's), `preload` (a force pressing the load down, or None)."""

    servo: object = None
    load: object = None
    arm: Quantity | None = None
    preload: Quantity | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"lifts({short_name(self.servo)})"


def _load(load, what: str, source):
    """A load: a `Slide` or a `Follower` (their moving parts), child parts or patterns, or a mass."""
    from aicad.kits.mech.slide import Slide

    if isinstance(load, Slide) or type(load).__name__ == "Follower":
        return load
    if isinstance(load, Quantity):
        return require(load, "mass", f"{what} load", source)
    items = list(load) if isinstance(load, (list, tuple)) else [load]
    if items and all(isinstance(p, (Part, PartPattern)) for p in items):
        return tuple(items)
    raise _bad(f"{what} load is a mech.Slide (its moving parts), child parts, or a mass like 0.5*kg, got "
               f"{value_text(load)}", source)


def drives(motor, load, *, accel, speed, safety=None, via=None, closed_loop=False, friction=None,
           name: str | None = None) -> Drives:
    """`motor` (a `Nema` child) drives `load` at `accel` and `speed` (G2b spec §3, Oriental Motor's chain): `load` a
    `Train` whose first link is a belt or lead-screw link driving a `Slide`, or a `Slide` with `via=` its `Belt` or
    `LeadScrewPair`. The required torque (T_L + T_a) x `safety` (default 2, Oriental's for an open-loop stepper)
    against the pull-out torque at the speed's rpm (MOONS' fractions), the inertia ratio against 10 (30 with
    `closed_loop`), the belt's pull against Gates' rated working tension x its teeth-in-mesh factor; `friction` a
    force replaces the bearings' (LM8UU: THK's 0.003 and 0.3N of seal drag each, extrapolated)."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import LeadScrewPair, Slide
    from aicad.kits.mech.train import Train
    from aicad.parts.motors import Nema

    source = caller_source()
    if not isinstance(motor, Nema):
        raise _bad(f"drives motor is a Nema child part (self.y_motor), got {value_text(motor)}", source)
    check_part(motor, "drives motor", source)
    if isinstance(load, Train):
        link = next((k for k in load.links if isinstance(k.pair, (Belt, LeadScrewPair))), None)
        slide = None if link is None else load.slide(link.b)
        if slide is None:
            raise _bad("drives takes a Train whose link (a belt's or a lead screw's) drives a Slide: "
                       "mech.Train([(self.belt, self.pulley, slide)])", source)
        pair, pulley = link.pair, link.a
    elif isinstance(load, Slide):
        if not isinstance(via, (Belt, LeadScrewPair)):
            raise _bad("drives of a Slide names what moves it: via=self.belt (its first loaded pulley drives it) or "
                       "via=mech.LeadScrewPair(...)", source)
        slide, pair = load, via
        pulley = next((w.part for w in via.wraps if w.spec.loaded), None) if isinstance(via, Belt) else None
    else:
        raise _bad(f"drives load is a mech.Train (a belt or lead-screw link driving a Slide) or a mech.Slide with "
                   f"via=, got {value_text(load)}", source)
    accel = require(accel, "acceleration", "drives accel", source)
    speed = require(speed, "speed", "drives speed", source)
    if safety is not None and (isinstance(safety, bool) or not isinstance(safety, (int, float)) or safety < 1):
        raise _bad(f"drives safety is a factor of 1 or more (Oriental: 1.5 to 2), got {value_text(safety)}", source)
    if friction is not None:
        friction = require(friction, "force", "drives friction", source)
    return Drives(motor, slide, pair, pulley, accel, speed, None if safety is None else float(safety),
                  bool(closed_loop), friction, name=name, source=source)


def sag(rod, load, span=None, *, limit=None, share=None, name: str | None = None) -> Sag:
    """`rod` (a `Rod` child) under `load` (a `Slide`: its moving mass; child parts; or a mass), `share`d by the rods
    carrying it (default: the slide's rides that are rods, else 1), as a point load at mid-span, plus its own weight:
    the simply supported deflection (the bound checked) beside the fixed-end one, against `limit` (default 0.1mm: a
    judgement, no published limit). `span` default: the free length between the two direct children's bores it
    passes through, else its length."""
    from aicad.parts.linear import Rod

    source = caller_source()
    if not isinstance(rod, Rod):
        raise _bad(f"sag rod is a Rod child part (self.rods[0]), got {value_text(rod)}", source)
    check_part(rod, "sag rod", source)
    load = _load(load, "sag", source)
    if span is not None:
        span = require(span, "length", "sag span", source)
    if limit is not None:
        limit = require(limit, "length", "sag limit", source)
    if share is not None and (isinstance(share, bool) or not isinstance(share, int) or share < 1):
        raise _bad(f"sag share is how many rods carry the load, a whole number, got {value_text(share)}", source)
    return Sag(rod, load, span, limit, share, name=name, source=source)


def lifts(servo, load, arm=None, *, preload=None, name: str | None = None) -> Lifts:
    """`servo` (a `Servo` child) lifts `load` (a `Follower`: its moving mass; child parts; or a mass) on `arm` (default
    the horn's, when the load rides on a `ServoHorn`): F x arm against half its stall torque (the half unverified:
    vendor blogs); `preload` (a spring or band pressing the load down) warns, as does a follower that rests on the
    horn at the swing's lowest (the servo then holds the pen all the time: Evil Mad Scientist)."""
    from aicad.parts.servos import Servo

    source = caller_source()
    if not isinstance(servo, Servo):
        raise _bad(f"lifts servo is a Servo child part (self.servo), got {value_text(servo)}", source)
    check_part(servo, "lifts servo", source)
    load = _load(load, "lifts", source)
    if arm is not None:
        arm = require(arm, "length", "lifts arm", source)
    if preload is not None:
        preload = require(preload, "force", "lifts preload", source)
    return Lifts(servo, load, arm, preload, name=name, source=source)
```

- [ ] **Step 5: The checks, measured.** `src/aicad/kernel/sizing.py`:

```python
"""The engineering checks measured (G2b spec §3): `drives`, `sag` and `lifts` on the evaluated model, each moved mass
read (`kernel.mass`), each input recorded with its provenance (`Input`), each constant `aicad.parts.drive_data`'s
sourced one. Working units: N, mm, kg, s (torques in N·mm, printed in N·m)."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import N, Quantity, g, m, mm, rpm, s
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.mass import mass_and_centre
from aicad.kits.mech.sizing import torque_text
from aicad.parts import drive_data as dd

G_MM = dd.G.value  # mm/s²


def _moving_mass(reader, parts) -> tuple[float, tuple | None]:
    nodes = [n for p in parts for n in reader.nodes(p)]
    return mass_and_centre(nodes, reader.profile)


def _bearings(moving):
    from aicad.parts.linear import Carriage, LinearBearing

    balls = [p for p in moving if isinstance(p, LinearBearing)]
    rails = [p for p in moving if isinstance(p, Carriage)]
    return balls, rails


def _friction(decl, m_kg: float, moving) -> tuple[float, list, str]:
    """The friction force (N) of the slide's bearings and its inputs: ball bushings THK's μ and 0.3N of seal drag
    each; rail carriages THK's μ; none: a printed bushing's 0.25 (a placeholder)."""
    if decl.friction is not None:
        return decl.friction.value, [Input("friction", decl.friction, "declared")], ""
    balls, rails = _bearings(moving)
    weight = m_kg * G_MM / 1000
    if balls or rails:
        mu = dd.MU_BALL_BUSHING if balls else dd.MU_RAIL
        seals = len(balls) * dd.SEAL_DRAG.value
        inputs = [Input("μ", mu.value, "datasheet", str(mu.source))]
        if balls:
            inputs.append(Input("seal drag", f"{len(balls)} x {dd.SEAL_DRAG}", "typical", str(dd.SEAL_DRAG.source)))
        caveat = "; seal drag extrapolated from THK LMF13's 0.294N" if balls else ""
        return mu.value * weight + seals, inputs, caveat
    return dd.MU_PRINTED.value * weight, [Input("μ", dd.MU_PRINTED.value, "typical", str(dd.MU_PRINTED.source))], \
        "; no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)"


def _radius(decl) -> tuple[float, str, Input]:
    """The drive's mm per radian: a belt's pulley's pitch radius, a lead screw's lead / 2π."""
    from aicad.kits.mech.belt import Belt

    if isinstance(decl.link, Belt):
        r = decl.pulley.spec.pd.value / 2
        return r, f"{decl.pulley.spec.teeth}T pulley", Input("r", r * mm, "datasheet",
                                                              "the GT2 profile: PD = teeth x 2mm / pi")
    lead = decl.link.lead.value
    return lead / (2 * math.pi), f"{decl.link.screw.name} lead screw", Input("lead", decl.link.lead, "datasheet",
                                                                             decl.link.screw.name)


def _perp(p, q, v) -> float:
    """The distance from `p` to `q` square to the unit direction `v`."""
    d = tuple(a - b for a, b in zip(p, q))
    along = sum(a * b for a, b in zip(d, v))
    return math.sqrt(max(sum(a * a for a in d) - along * along, 0.0))


def _racking(node: Built, decl, parts, centre, pull: float) -> str:
    """Racking, info (G2b spec §3): a belt-driven slide on two rods or more: the drive's offset from the moved mass's
    centre as a yaw moment, its radial load on the bushings (their spread along the slide) against an LM8UU's rating
    (THK 388E), or for plain bushings h/L against 1/(2μ) (the 2:1 rule); the rods' span against 1m for a
    driven-follower gantry (Linear Motion Tips)."""
    from aicad.kernel.belts import solve_belt
    from aicad.kits.mech.belt import Belt
    from aicad.parts.linear import Rod

    slide = decl.slide
    rods = [r for r in slide.rides if isinstance(r, Rod)]
    if not isinstance(decl.link, Belt) or len(rods) < 2 or centre is None:
        return ""
    v = slide.vector
    solved = solve_belt(node, decl.link)
    exits = [solved.plane.to3(e.point) for e in solved.ends]
    drive = tuple(sum(c) / len(exits) for c in zip(*exits))
    h = _perp(drive, centre, v)
    origins = [port_frame(node, r.bottom).origin for r in rods]
    span = max(_perp(a, b, v) for a in origins for b in origins)
    balls, _ = _bearings(parts)
    tail = (f", the rods {span:.4g}mm apart, {'under' if span < dd.RACK_SPAN.value else 'over'} the 1m a "
            f"driven-follower gantry takes (Linear Motion Tips)")
    if balls:
        along = [sum(a * b for a, b in zip(port_frame(node, b.bottom).origin, v)) for b in balls]
        L = max(along) - min(along) or balls[0].spec.length.value
        radial = pull * h / L
        return (f"; racking: the belt {h:.3g}mm off the moved mass's centre, {pull * h / 1000:.3g}N·m of yaw, "
                f"{radial:.3g}N on bushings {L:.3g}mm apart against an LM8UU's {dd.LM8UU_DYNAMIC} (THK 388E: not for an "
                f"eccentric load){tail}")
    L = max((_perp(a, b, (0.0, 0.0, 0.0)) for a in origins for b in origins), default=0.0) or 1.0
    return (f"; racking: h/L {h / L:.2g}, a plain bushing binds at {1 / (2 * dd.MU_PRINTED.value):g} (the 2:1 rule, "
            f"PBC){tail}")


def measure_drives(node: Built, decl, reader):
    from aicad.kernel.measure import _result
    from aicad.kits.mech.belt import Belt

    torque = decl.motor.spec.torque
    if torque is None:
        return _result(node, decl, FAIL, f"{decl.motor.path} ({decl.motor.spec.name} {decl.motor.spec.length}) has no "
                       f"torque data in aicad.parts (NEMA 17 at 34, 40 and 48mm): give its datasheet's, "
                       f"Nema(..., torque=0.45*N*m, inertia=57*g*cm**2)")
    slide = decl.slide
    parts = list(slide.moving)
    if isinstance(decl.link, Belt):
        parts.append(decl.link)  # the band, counted whole (it moves at most as the carriage does)
    grams, centre = _moving_mass(reader, parts)
    m_kg = grams / 1000
    r, what, r_input = _radius(decl)
    a = decl.accel.value  # mm/s²
    v = decl.speed.value  # mm/s
    eta, sf = dd.ETA.value, (decl.safety if decl.safety is not None else dd.SAFETY.value)
    fric, f_inputs, caveat = _friction(decl, m_kg, parts)
    rise = abs(slide.vector[2]) * m_kg * G_MM / 1000  # N: a slide that lifts carries its weight
    load = fric + rise
    t_load = load * r / eta  # N·mm
    alpha = a / r  # rad/s²
    rotor = torque.rotor.to(g * (10 * mm) ** 2) * 100  # g·mm²
    t_acc = m_kg * a / 1000 * r / eta + rotor / 1e9 * 1e3 * alpha  # N·mm: J [kg·m²] · α → N·m → N·mm
    need = (t_load + t_acc) * sf
    speed_rpm = v / (2 * math.pi * r) * 60
    holding = torque.holding.value * 1000  # N·mm
    fraction = torque.pullout_at(speed_rpm) if torque.pullout is not None else dd.LOW_SPEED.value
    inputs = [Input("m", grams * g, "measured", ", ".join(p.path for p in parts)),
              Input("a", decl.accel, "declared"), Input("v", decl.speed, "declared"), r_input,
              Input("η", eta, "datasheet", str(dd.ETA.source)),
              Input("S_f", sf, "declared" if decl.safety is not None else "datasheet", str(dd.SAFETY.source)),
              *f_inputs,
              Input("holding", torque.holding, "datasheet" if torque.source else "declared",
                    str(torque.source) if torque.source else ""),
              Input("rotor", torque.rotor, "datasheet" if torque.source else "declared",
                    str(torque.source) if torque.source else "")]
    if fraction is None:
        return _result(node, decl, FAIL, f"{speed_rpm:.0f}rpm ({decl.speed} on the {what}) is past MOONS' pull-out "
                       f"curve (1800rpm, 24V): slow it, or a larger pulley", inputs=inputs)
    avail = holding * fraction
    ratio = (m_kg * 1000 * r * r) / rotor
    limit = (dd.INERTIA_CLOSED if decl.closed_loop else dd.INERTIA_OPEN).value
    head = (f"{torque_text(Quantity(need / 1000, 'torque'))} needed (x{sf:g}) at {speed_rpm:.0f}rpm, "
            f"{torque_text(Quantity(avail / 1000, 'torque'))} available: x{avail / need:.1f}")
    tail = (f"; T_L = F·r/η with F {load:.3g}N (friction{' and weight' if rise else ''}), T_a = m·a·r/η + "
            f"J_rotor·α (Oriental F-3 to F-5); pull-out {fraction:.2f} of holding at {speed_rpm:.0f}rpm (MOONS 2013, "
            f"24V, about 2A){caveat}; unchecked: mid-band resonance and belt dynamics")
    inertia = f"; inertia ratio {ratio:.1f} (limit {limit:g}, Oriental)"
    if need > avail:
        return _result(node, decl, FAIL, f"{head}: short; a longer motor, a smaller pulley or less acceleration"
                       f"{inertia}{tail}", Quantity(need / 1000, "torque"), Quantity(avail / 1000, "torque"),
                       inputs=inputs)
    warns = None
    if ratio > limit:
        inertia += (f": over it (large ratios overshoot and undershoot): a longer motor (more rotor), a smaller "
                    f"pulley (then check its teeth in mesh), or a closed-loop driver (30)")
        warns = "inertia-ratio"
    elif ratio > dd.INERTIA_CLOSE.value * limit:
        inertia += (f": close (within 10%: the masses are measured, the rotor's inertia is the catalogue's): a longer "
                    f"motor, a smaller pulley (then check its teeth in mesh), or a closed-loop driver")
        warns = "inertia-ratio"
    belt = ""
    if isinstance(decl.link, Belt):
        from aicad.kernel.belts import solve_belt

        solved = solve_belt(node, decl.link)
        i = next(k for k, w in enumerate(decl.link.wraps) if w.part is decl.pulley)
        teeth = solved.teeth(i)
        rated = decl.link.spec.rated_for(decl.pulley.spec.teeth).value * dd.teeth_factor(teeth)
        pull = m_kg * a / 1000 + load
        stall = holding / r
        belt = (f"; belt pull {pull:.3g}N against Gates' rated {rated:.3g}N (Table 6, x{dd.teeth_factor(teeth):g} at "
                f"{teeth} teeth): x{rated / pull:.0f}; a stalled motor pulls {stall:.3g}N (SDP/SI's "
                f"{decl.link.spec.sdp_working.value:.3g}N is a conservative note)")
        if pull > rated:
            return _result(node, decl, FAIL, f"{head}{inertia}{belt}: the belt's pull is over its rating: a wider belt "
                           f"or less acceleration{tail}", inputs=inputs)
    rack = _racking(node, decl, parts, centre, m_kg * a / 1000 + load)
    return _result(node, decl, PASS, f"{head}{inertia}{belt}{rack}{tail}", Quantity(need / 1000, "torque"),
                   Quantity(avail / 1000, "torque"), warns=warns, inputs=inputs)


def _supports(node: Built, rod) -> tuple[float, float] | None:
    """The free length of `rod` between the inner ends of the two outermost direct children's bores it passes
    through (its diameter's `hole.bore`, coaxial within 0.2mm and 0.25deg), or None with fewer than two."""
    from aicad.kernel.hole_checks import _world, hole_axes

    bottom, top = port_frame(node, rod.bottom), port_frame(node, rod.top)
    o = bottom.origin
    axis = tuple(t - b for t, b in zip(top.origin, o))
    length = math.sqrt(sum(c * c for c in axis))
    axis = tuple(c / length for c in axis)
    found = []
    for child in node.children.values():
        if child.part is rod or child.local_body is None:
            continue
        for holes in child.part.features:
            spec = getattr(holes, "spec", None)
            if spec is None or spec.purpose != "bore" or abs(spec.bore_d.value - rod.spec.d.value) > 0.5:
                continue
            for a in hole_axes(child, holes):
                mouth, into, _ = _world(child, a)
                cos = abs(sum(x * y for x, y in zip(into, axis)))
                rel = tuple(p - q for p, q in zip(mouth, o))
                along = sum(x * y for x, y in zip(rel, axis))
                off = math.sqrt(max(sum(x * x for x in rel) - along * along, 0.0))
                if cos < math.cos(math.radians(0.25)) or off > 0.2:
                    continue
                depth = spec.depth.value if spec.depth is not None else child_depth(
                    child, a, into, spec.bore_d.value / 2 + 0.5)
                end = along + depth * sum(x * y for x, y in zip(into, axis))
                found.append((min(along, end), max(along, end)))
    if len(found) < 2:
        return None
    found.sort()
    return found[-1][0] - found[0][1], len(found)


def child_depth(child: Built, a, into, radius: float) -> float:
    """How deep a through bore runs: the body's extent along its axis, read by a ray beside the bore (`radius` out
    from its axis: one down the axis passes through the hole and meets nothing)."""
    from aicad.kernel.hole_checks import Rays

    start = child.to_world(a.at(-1e-3, radius))
    params = Rays(child.shape).params(start, into)
    return max(params) - 1e-3 if params else 0.0


def measure_sag(node: Built, decl, reader):
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import Slide
    from aicad.parts.linear import Rod

    rod = decl.rod
    d = rod.spec.d.value
    if isinstance(decl.load, Quantity):
        grams, what = decl.load.to(g), Input("load", decl.load, "declared")
    else:
        parts = decl.load.moving if isinstance(decl.load, Slide) else decl.load
        grams = _moving_mass(reader, parts)[0]
        what = Input("load", grams * g, "measured", ", ".join(p.path for p in parts))
    share = decl.share
    if share is None:
        rides = [p for p in decl.load.rides if isinstance(p, Rod)] if isinstance(decl.load, Slide) else []
        share = max(1, len(rides))
    if decl.span is not None:
        L, how = decl.span.value, Input("span", decl.span, "declared")
    else:
        found = _supports(node, rod)
        if found is None:
            L, how = rod.length.value, Input("span", rod.length, "measured", f"{rod.path}'s length: no two bores "
                                                                            f"found holding it (conservative)")
        else:
            L, how = found[0], Input("span", found[0] * mm, "measured", f"between {rod.path}'s two supports' inner "
                                                                      f"ends")
    E = dd.E_STEEL.value  # N/mm²
    I = math.pi * d ** 4 / 64
    F = grams / 1000 * G_MM / 1000 / share  # N
    q = 7.85e-3 * math.pi * d * d / 4 * G_MM / 1e6  # N/mm: steel's 7.85 g/cm³
    simple = F * L ** 3 / (48 * E * I) + 5 * q * L ** 4 / (384 * E * I)
    fixed = F * L ** 3 / (192 * E * I) + q * L ** 4 / (384 * E * I)
    limit = (decl.limit or dd.SAG_LIMIT).value
    inputs = (what, how, Input("share", share, "declared" if decl.share else "measured"),
              Input("E", dd.E_STEEL, "typical", str(dd.E_STEEL.source)),
              Input("limit", limit * mm, "declared" if decl.limit else "typical", str(dd.SAG_LIMIT.source)))
    text = (f"{simple:.3g}mm at mid-span simply supported (F·L³/48EI + 5qL⁴/384EI), {fixed:.3g}mm with fixed ends "
            f"(/192, /384: printed clamps sit between; Engineering ToolBox), {F:.3g}N on each of {share} over "
            f"{L:.4g}mm, Ø{d:g} steel")
    if simple > limit + 1e-12:
        return _result(node, decl, PASS, f"{text}: over the {limit:g}mm limit (a judgement: no published limit; a "
                       f"gravity-held pen takes 0.1 to 0.2mm): a thicker rod, a shorter span, or limit= for your "
                       f"design, or allow('rod-sag', reason=...)", simple * mm, limit * mm, warns="rod-sag",
                       inputs=inputs)
    return _result(node, decl, PASS, f"{text}: within {limit:g}mm (a judgement: no published limit)", simple * mm,
                   limit * mm, inputs=inputs)


def measure_lifts(node: Built, decl, reader):
    from aicad.kernel.measure import _result

    servo = decl.servo.spec
    if isinstance(decl.load, Quantity):
        grams, what = decl.load.to(g), Input("load", decl.load, "declared")
    else:
        parts = decl.load.moving if hasattr(decl.load, "moving") else decl.load
        grams = _moving_mass(reader, parts)[0]
        what = Input("load", grams * g, "measured", ", ".join(p.path for p in parts))
    arm = decl.arm
    if arm is None:
        horn = getattr(getattr(decl.load, "rides_on", None), "spec", None)
        if horn is None or not hasattr(horn, "arm"):
            return _result(node, decl, FAIL, "lifts needs the arm the load bears on: arm=12*mm, or a Follower riding "
                           "on a ServoHorn")
        arm = horn.arm
    preload = decl.preload.value if decl.preload is not None else 0.0
    F = grams / 1000 * G_MM / 1000 + preload
    need = F * arm.value  # N·mm
    cap = servo.stall.value * 1000 * dd.SERVO_FRACTION.value
    inputs = (what, Input("arm", arm, "declared" if decl.arm is not None else "typical",
                          "" if decl.arm is not None else str(dd.HORN_ASSUMED)),
              Input("stall", servo.stall, "datasheet", str(servo.stall.source)),
              Input("usable", dd.SERVO_FRACTION.value, "typical", str(dd.SERVO_FRACTION.source)))
    text = (f"{torque_text(Quantity(need / 1000, 'torque'))} to lift {F:.3g}N on a {arm.value:g}mm arm, "
            f"{torque_text(Quantity(cap / 1000, 'torque'))} usable (half {servo.name}'s {servo.stall} stall, "
            f"unverified): x{cap / need:.0f}" if need > 0 else "nothing to lift")
    if need > cap:
        return _result(node, decl, FAIL, f"{text}: short: a shorter arm, a lighter load, or a stronger servo",
                       Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"), inputs=inputs)
    if decl.preload is not None:
        return _result(node, decl, PASS, f"{text}; the servo holds a {decl.preload} preload pressing the pen down: "
                       f"let gravity lower it (Evil Mad Scientist: 'rubber bands can dramatically reduce the "
                       f"lifetime of the pen lift motor'), or allow('servo-preload', reason=...)",
                       Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"), warns="servo-preload",
                       inputs=inputs)
    return _result(node, decl, PASS, text, Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"),
                   inputs=inputs)
```

  `_run_one` dispatches them before the `BeltRule` branch:

```python
        if type(decl).__name__ in ("Drives", "Sag", "Lifts"):  # G2b: the engineering checks
            from aicad.checks import _MASS
            from aicad.kernel.mass import MassReader
            from aicad.kernel.sizing import measure_drives, measure_lifts, measure_sag

            reader = _MASS.get() or MassReader(node, profile)
            fn = {"Drives": measure_drives, "Sag": measure_sag, "Lifts": measure_lifts}[type(decl).__name__]
            return fn(node, decl, reader)
```

  (Import `Drives`, `Sag`, `Lifts` from `aicad.kits.mech.sizing` and test with `isinstance` if the kernel's import order allows it; the name test avoids a kernel-to-kit import at load.) `diagnostics.ALLOWABLE` gains `"inertia-ratio", "servo-preload", "rod-sag"` beside Task 7's four, and main spec §4.2 their line.

- [ ] **Step 6: Run the tests:** `uv run pytest tests/mech/test_sizing.py tests/core tests/test_build.py tests/test_meta.py tests/kernel/test_m2d_lints.py tests/parts -q`. Expected: all pass.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/checks.py src/aicad/core/part.py src/aicad/kernel/measure.py src/aicad/kernel/mass.py src/aicad/kernel/sizing.py src/aicad/kits/mech/sizing.py src/aicad/kits/mech/__init__.py src/aicad/__init__.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/mech/test_sizing.py tests/kernel/test_m2d_lints.py
git commit -m "G2b Task 8: mass() and part.mass in checks; drives (Oriental's chain, MOONS' pull-out, the inertia ratio), sag (both beam bounds, the span from its supports) and lifts (half the stall), each with its record

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 9: A rotating link, a follower, and two slides together (model: opus)

**Files:**
- Create: `src/aicad/kits/mech/swing.py` (pure: `Swing`, `Follower`), `tests/mech/test_swing.py`, `tests/mech/test_two_axes.py`.
- Modify: `src/aicad/checks.py` (`Rotate`, `Composed`, `combine` before `Moved`; `RigidSweep` gains `swing`, `followers`; `Swept` before `ThreadsMate`), `src/aicad/kits/mech/checks.py` (`_swing_turns`, `_relative`, `_grid_turns`, `_moves_at`, `_grid_step`, `_line`, `_serpentine` before `turns`; `turns` takes a list), `src/aicad/kernel/measure.py` (`_motion_trsf` :1362: `Composed`, `Rotate`; `_turns` :1419; `_swing_stroke`, `FOLLOW_TOL`, `_followed` before `sweep_samples`; `sweep_samples` takes `travels`; `_rigid_sweep`'s pass text; `_swept`; `_run_one` dispatches `Swept`), `src/aicad/kernel/sizing.py` (`measure_lifts`: a follower resting on the horn warns), `src/aicad/kits/mech/__init__.py` (`Swing`, `Follower`; the docstring's paragraph).

**Interfaces:**
- *Consumes:* D1's `Slide` (`moving`, `rides`, `shift`, `label`, `lo`, `hi`, `at`), `expand`, `AXES`, `_stroke`'s helpers (`_still`, `_children`, `_also`, `_steps`, `STROKE_STEPS`, `STROKE_FIX`); Task 6's `RigidSweep.belts`, `Belt`; Task 8's `measure_lifts`; `_unit`, `_child`, `_rigid_sweep`, `port_frame`.
- *Produces:* `Rotate(about, degrees)`, `Composed(motions)`, `combine(moveds) -> Moved` (Task 10's `reach(at=[...])`), `Swept(sweeps, what)` in `aicad.checks`; `RigidSweep.swing: (about, span_deg, moving) | None`, `RigidSweep.followers: tuple`; `Swing(part, about, range, *, at=None, carried=(), rides=())` (`.moving .span .rotate(deg) -> Rotate .label(deg) .to(angle) -> Moved .lo .hi .at .about .rides`); `Follower(part, along, rides_on, *, carried=(), stop=None)` (`.moving .vector .swing .rides_on .stop`); `turns(self, [slide_x, slide_y])` -> `Swept`; `turns(self, swing)` and `turns(self, [swing, follower, ...])` -> `RigidSweep`; kernel `_swing_stroke(node, decl, units)`, `_followed(node, decl, moves, units, travels, k)`, `_swept(node, decl)`, `FOLLOW_TOL = 0.01`. A swing's pass message names each follower's travel: "collar travels 4.82mm (horn at 0deg: 0mm, horn at 30deg: 4.82mm)".

The code below ran while planning in a copy of `src/` with Tasks 1 to 8: these 9 tests passed (the collar's 4.82mm is the horn tip's corner at 30deg, 12·sin30 + 2.1·cos30 − 3, by hand), and so did `tests/mech/test_slide.py`, `tests/mech/test_lead_screw.py` and `tests/reach`.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_swing.py`:

```python
"""A rotating link and a part riding on it (G2b Task 9, spec §4, §9.2): mech.Swing turns a horn about the servo's
shaft; mech.Follower rises on it and falls back; turns over the swing reports the travel and catches a collision;
lifts reads the follower's mass and the horn's arm."""
import pytest

from aicad import Assembly, Box, Part, build, deg, mm, reach
from aicad.checks import Moved, Rotate
from aicad.kits import mech
from aicad.parts import Servo, ServoHorn


class Collar(Part):
    """A 5 x 4 x 4mm block over the horn's tip (y 8 to 12), resting 0.9mm above the arm at 0deg."""

    def build(self):
        self.block = Box(5 * mm, 4 * mm, 4 * mm).at(33.5 * mm, 10 * mm, 3 * mm)


class Lid(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 2 * mm).at(33.5 * mm, 10 * mm, 10 * mm)


class PenLift(Assembly):
    """An SG90 lying along +x, its single horn on its shaft (the arm along +y at 0deg), a collar above the arm."""

    lid = False
    hi = 30 * deg

    def build(self):
        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        if self.lid:
            self.cap = Lid()

    def lift(self):
        # the horn sits on the servo's spline by design: the servo rides
        return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, self.hi), rides=[self.servo])

    def checks(self):
        swing = self.lift()
        pen = mech.Follower(self.collar, along="+z", rides_on=swing)
        yield mech.turns(self, [swing, pen])
        yield mech.lifts(self.servo, pen)


def _checks(**attrs):
    result = build(type("P", (PenLift,), attrs)())
    return {c.name.split("(")[0]: c for c in result.checks}, result


def test_a_swing_and_follower_report_the_lift():
    """Spec §9.2: a Swing plus Follower pen lift reports its travel: the arm's tip corner reaches z 7.82 at 30deg."""
    checks, _ = _checks()
    c = checks["turns"]
    assert c.status == "pass", c.message
    assert "collar travels 4.8" in c.message and "horn at 0deg: 0mm" in c.message, c.message
    lifts = checks["lifts"]
    assert lifts.status == "pass" and "on a 12mm arm" in lifts.message, lifts.message


def test_the_follower_meets_a_lid_as_it_rises():
    checks, _ = _checks(lid=True)
    c = checks["turns"]
    assert c.status == "fail" and "collar" in c.message and "cap" in c.message, c.message


def test_swing_to_is_a_moved_rotation():
    lift = PenLift().record().lift()
    moved = lift.to(20 * deg)
    assert isinstance(moved, Moved) and moved.label == "horn at 20deg"
    assert moved.moves[0][1] == Rotate(lift.about, 20.0)


@pytest.mark.parametrize("make, words", [
    (lambda s: mech.Swing(s.horn, about=s.servo.base, range=(0 * deg, 30 * deg)), "a frame or datum port"),
    (lambda s: mech.Swing(s.horn, about=s.servo.shaft, range=(30 * deg, 0 * deg)), "low < high"),
    (lambda s: mech.Follower(s.collar, along="up", rides_on=s.horn), "along is '+x'"),
])
def test_refusals(make, words):
    from aicad.kits.mech import GearError

    s = PenLift().record()
    with pytest.raises(GearError) as exc:
        make(s)
    assert words in exc.value.message, exc.value.message


def test_a_follower_resting_on_the_horn_warns():
    """The horn built at 20deg, its range 20 to 30deg: at its lowest the collar still rests on the arm."""

    class Held(PenLift):
        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x", turn=20 * deg)
            self.collar = Collar()

        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(20 * deg, 30 * deg), rides=[self.servo])

    checks, result = _checks(build=Held.build, lift=Held.lift)
    c = checks["lifts"]
    assert c.status == "pass" and c.warns == "servo-preload" and "rests on" in c.message, c.message
```

`tests/mech/test_two_axes.py`:

```python
"""turns over two slides (G2b Task 9, spec §4, §9.2): each pair along the motion it has relative to the other, a
carriage riding a gantry swept over the whole rectangle, so a part in the middle of the travel is met."""
from aicad import Assembly, Box, Part, build, mm
from aicad.kits import mech


class Gantry(Part):
    def build(self):
        self.beam = Box(200 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, 20 * mm)


class Car(Part):
    def build(self):
        self.block = Box(20 * mm, 20 * mm, 10 * mm).at(-80 * mm, 0 * mm, 32 * mm)


class Hanger(Part):
    """A 4 x 4mm post hanging into the carriage's height (z 31 to 45) at the middle of the travel, over the gantry."""

    def build(self):
        self.post = Box(4 * mm, 4 * mm, 14 * mm).at(0 * mm, 50 * mm, 31 * mm)


class Table(Assembly):
    post = False

    def build(self):
        self.gantry = Gantry()
        self.car = Car()
        if self.post:
            self.hanger = Hanger()

    def checks(self):
        y = mech.Slide(self.gantry, along="+y", range=(0 * mm, 100 * mm), carried=[self.car])
        x = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))
        yield mech.turns(self, [x, y])


def test_two_slides_cover_the_rectangle():
    """Spec §9.2: turns over two slides covers the rectangle: the post is met only inside it (the carriage at x 80,
    the gantry at y 50), never on its edges."""
    [c] = [x for x in build(type("T", (Table,), {"post": True})()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "car" in c.message and "hanger" in c.message, c.message


def test_a_clear_table_passes_each_class():
    [c] = [x for x in build(Table()).checks if x.name.startswith("turns")]
    assert c.status == "pass" and "along car" in c.message, c.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_swing.py tests/mech/test_two_axes.py -q` gives `AttributeError: module 'aicad.kits.mech' has no attribute 'Swing'`.

- [ ] **Step 3: The motions** (`src/aicad/checks.py`), before `Moved`:

```python
@dataclass(frozen=True)
class Rotate:
    """A rotation (G2b, `mech.Swing`): its unit turned `degrees` about the axis of `about` (a frame or datum port of
    a direct child: through its origin, along its n, right-handed), resolved by the kernel on the placed model."""

    about: object = None
    degrees: float = 0.0


@dataclass(frozen=True)
class Composed:
    """Motions applied in order (G2b, `reach(at=[...])`: a unit moved by two positions)."""

    motions: tuple = ()


def combine(moveds) -> "Moved":
    """Several `Moved`s as one (G2b): each unit moved by every one that moves it, two `Shift`s summed, other motions
    `Composed` in order; the labels joined by " and "."""
    order, moves = [], {}
    for moved in moveds:
        for unit, motion in moved.moves:
            if id(unit) not in moves:
                order.append(unit)
                moves[id(unit)] = motion
                continue
            had = moves[id(unit)]
            if isinstance(had, Shift) and isinstance(motion, Shift):
                moves[id(unit)] = Shift(tuple(a + b for a, b in zip(had.vector, motion.vector)))
            else:
                parts = had.motions if isinstance(had, Composed) else (had,)
                moves[id(unit)] = Composed((*parts, motion))
    return Moved(" and ".join(m.label for m in moveds), tuple((u, moves[id(u)]) for u in order))
```

  `RigidSweep` gains, after `belts`:

```python
    swing: tuple | None = None  # G2b: (about port, span deg, moving units): the kernel bounds the bisection by r·dθ
    followers: tuple = ()  # G2b: mech.Followers solved at every step against what they ride on
```

  and before `ThreadsMate`:

```python
@dataclass(frozen=True, eq=False)
class Swept(Declaration):
    """Several sweeps checked as one (G2b, `mech.turns(self, [slide_x, slide_y])`): each pair along the motion it
    has relative to the other (one slide's line, or the serpentine over both); the first failure, else one pass."""

    sweeps: tuple = ()
    what: tuple = ()  # each sweep's words ("along carriage", "over the rectangle")

    def default_name(self) -> str:
        return "sweep"
```

- [ ] **Step 4: `Swing` and `Follower`.** `src/aicad/kits/mech/swing.py`:

```python
"""A rotating link and a part that rides on it (G2b spec §4): `Swing`, a part turned about an axis over a range (a
servo's horn), and `Follower`, a part lifted by a swing and falling back under gravity (a pen's sleeve on the horn).
One more motion for `turns`, as `Slide` is. Pure Python.

    lift = mech.Swing(self.horn, about=self.servo.shaft, range=(-25 * deg, 5 * deg), at=-25 * deg)
    pen = mech.Follower(self.sleeve, along="+z", rides_on=lift, carried=[self.pen])
    yield mech.turns(self, [lift, pen])            # the horn over its range, the sleeve solved at each angle
    yield mech.lifts(self.servo, pen)              # half the stall against the pen's weight on the horn's arm
    yield reach(self.tabs, at=lift.to(5 * deg))     # with the horn up"""
import math

from aicad.checks import Moved, Rotate, short_name
from aicad.core.part import Part, Port
from aicad.core.units import Quantity, deg, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.slide import AXES, expand
from aicad.kits.mech.spec import GearError


class Swing:
    """`mech.Swing(part, about, range, *, at=None, carried=(), rides=())` (G2b spec §4): `part` (a direct child)
    turns about `about` (a frame or datum port of a direct child: its origin and n, right-handed) over `range` (low,
    high angles), built at `at` (default low); `carried` parts turn with it; `rides` are never swept against them.
    `turns(self, swing)` proves the range; `swing.to(angle)` is the swing elsewhere, for `reach(..., at=)`."""

    def __init__(self, part, about, range, *, at=None, carried=(), rides=()):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Swing takes a child part (self.horn), got {value_text(part)}", source=source)
        if not isinstance(about, Port) or about.kind not in ("frame", "datum"):
            raise GearError(f"Swing about is a frame or datum port on its axis (self.servo.shaft: its origin on the "
                            f"axis, n along it), got {value_text(about)}", source=source)
        if not isinstance(range, (tuple, list)) or len(range) != 2:
            raise GearError(f"Swing range is (low, high), two angles, got {value_text(range)}", source=source)
        lo, hi = (require(r, "angle", "Swing range", source).value for r in range)
        if not lo < hi:
            raise GearError(f"Swing range is (low, high) with low < high, got {value_text(range)}", source=source)
        self.lo, self.hi = lo, hi
        position = lo if at is None else require(at, "angle", "Swing at", source).value
        if not lo - 1e-9 <= position <= hi + 1e-9:
            raise GearError(f"Swing at {position:g}deg lies outside its range {lo:g} to {hi:g}deg", source=source)
        self.part, self.about, self.at = part, about, position
        self.carried = expand(carried, "Swing carried", source)
        self.rides = expand(rides, "Swing rides", source)

    def __repr__(self) -> str:
        return f"Swing({short_name(self.part)}, {self.lo:g} to {self.hi:g}deg)"

    @property
    def moving(self) -> tuple:
        return (self.part, *self.carried)

    @property
    def span(self) -> Quantity:
        return Quantity(self.hi - self.lo, "angle")

    def rotate(self, angle: float) -> Rotate:
        """The motion from where the part is built to `angle` (deg)."""
        return Rotate(self.about, round(angle - self.at, 12) + 0.0)

    def label(self, angle: float) -> str:
        return f"{short_name(self.part)} at {angle:g}deg"

    def to(self, angle) -> Moved:
        """The swing's part and carried parts at `angle`, for `reach(..., at=)`."""
        source = caller_source()
        a = require(angle, "angle", "Swing.to angle", source).value
        if not self.lo - 1e-9 <= a <= self.hi + 1e-9:
            raise GearError(f"Swing.to {a:g}deg lies outside its range {self.lo:g} to {self.hi:g}deg", source=source)
        move = self.rotate(a)
        return Moved(self.label(a), tuple((m, move) for m in self.moving))


class Follower:
    """`mech.Follower(part, along, rides_on, *, carried=(), stop=None)` (G2b spec §4): `part` (a direct child) rises
    along `along` (`"+z"` ... or a direction, in the assembly's axes) when what it rides on pushes it, and falls back
    under gravity to `stop` (a length along `along` from where it is built; default 0: it rests where built, a pen on
    the paper). `rides_on` is the `Swing` (or its part) that lifts it; `carried` parts move with it. At each angle of a
    `turns(self, [swing, follower])` the kernel finds its lowest position clear of the swing's part; it is never swept
    against that part (it touches it by design), and its travel is in the pass message."""

    def __init__(self, part, along, rides_on, *, carried=(), stop=None):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Follower takes a child part (self.sleeve), got {value_text(part)}", source=source)
        if isinstance(along, str) and along in AXES:
            vector = AXES[along]
        elif (isinstance(along, (tuple, list)) and len(along) == 3
              and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in along) and any(along)):
            n = math.sqrt(sum(c * c for c in along))
            vector = tuple(c / n for c in along)
        else:
            raise GearError(f"Follower along is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                            f"{value_text(along)}", source=source)
        if isinstance(rides_on, Swing):
            swing, base = rides_on, rides_on.part
        elif isinstance(rides_on, Part):
            swing, base = None, rides_on
        else:
            raise GearError(f"Follower rides_on is the Swing (or its part) that lifts it, got {value_text(rides_on)}",
                            source=source)
        self.part, self.vector, self.swing, self.rides_on = part, vector, swing, base
        self.carried = expand(carried, "Follower carried", source)
        self.stop = 0.0 if stop is None else require(stop, "length", "Follower stop", source).value

    def __repr__(self) -> str:
        return f"Follower({short_name(self.part)} on {short_name(self.rides_on)})"

    @property
    def moving(self) -> tuple:
        return (self.part, *self.carried)
```

- [ ] **Step 5: `turns` over a swing and over two slides** (`src/aicad/kits/mech/checks.py`; `Swept` joins its import from `aicad.checks`), before `turns`:

```python
def _swing_turns(assembly, swing, followers, steps, also, name, source) -> RigidSweep:
    """`turns(self, swing)` or `turns(self, [swing, follower, ...])` (G2b): the swing's part and carried parts turned
    from its range's low end to its high, each follower solved at each sample (the kernel), against every still child
    but the rides; a follower never against what it rides on. Continuous: the kernel bounds the bisection by the
    moving parts' farthest reach from the axis."""
    moving = tuple(swing.moving)
    lifted = tuple(p for f in followers for p in f.moving)
    _children(assembly, moving + lifted, "swing", source)
    for f in followers:
        if f.rides_on is not swing.part:
            raise _bad(f"turns: the follower {short_name(f.part)} rides on {short_name(f.rides_on)}, not the swing's "
                       f"part {short_name(swing.part)}", source)
    n = STROKE_STEPS if steps is None else _steps(steps, source)
    lo, hi = swing.lo, swing.hi

    def at(t: float):
        a = lo + t * (hi - lo)
        move = swing.rotate(a)
        return swing.label(round(a, 6)), tuple((m, move) for m in moving)

    ts = tuple(k / n for k in range(n + 1))
    still = _still(assembly, moving + lifted, swing.rides)
    pairs = tuple((m, s) for m in moving for s in still)
    # a follower rides only on its swing's part: it is swept against the swing's rides too (a pen's sleeve beside the
    # servo whose spline the horn sits on)
    pairs += tuple((m, s) for f in followers for m in f.moving for s in still + tuple(swing.rides) + moving
                   if s is not f.rides_on)
    pairs += _also(also, assembly, source, set(moving + lifted))
    if not pairs:
        raise _bad("turns: nothing still to sweep the swing against", source)
    return RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=0.0, fix=STROKE_FIX,
                      source=source, swing=(swing.about, hi - lo, moving), followers=tuple(followers),
                      name=name if name is not None else f"turns({short_name(swing.part)})")


def _relative(a, b, slides, deform) -> frozenset:
    """The slides along which `a` and `b` move apart (G2b): those that move one and not the other; a belt also
    deforms along each slide that moves some of its wraps and clamps but not all (`deform`)."""
    def moved(p):
        return frozenset(k for k, s in enumerate(slides) if p in s.moving or (p in deform and k in deform[p][0]))

    def bent(p):
        return deform[p][1] if p in deform else frozenset()

    return (moved(a) ^ moved(b)) | bent(a) | bent(b)


def _grid_turns(assembly, slides, steps, also, name, source) -> Swept:
    """`turns(self, [slide_x, slide_y])` (G2b Decision 31): each pair swept along the motion it has relative to the
    other: one slide's line (the other where it is built), or the serpentine over both (the second slide's whole range
    at each of the first's samples, joined at the ends), continuous on every leg."""
    from aicad.kits.mech.belt import Belt

    sx, sy = slides
    moving = tuple(dict.fromkeys(p for s in slides for p in s.moving))
    _children(assembly, moving, "slide", source)
    rides = {(id(m), id(r)) for s in slides for m in s.moving for r in s.rides}
    belts = [c for c in assembly.children.values() if isinstance(c, Belt)]
    deform = {}
    for belt in belts:
        own = (*belt.wrap_parts, *belt.end_owners)
        rigid = frozenset(k for k, s in enumerate(slides) if all(p in s.moving for p in own))
        bend = frozenset(k for k, s in enumerate(slides) if any(p in s.moving for p in own)) - rigid
        deform[belt] = (rigid, bend)
    children = [c for c in assembly.children.values() if c.kind != "tool"]
    classes: dict = {}
    for i, a in enumerate(children):
        for b in children[i + 1:]:
            if (id(a), id(b)) in rides or (id(b), id(a)) in rides:
                continue
            if any(isinstance(x, Belt) and y in (*x.wrap_parts, *x.end_owners) for x, y in ((a, b), (b, a))):
                continue
            rel = _relative(a, b, slides, deform)
            if rel:
                first = a if (a in moving or a in deform) else b
                classes.setdefault(rel, []).append((first, b if first is a else a))
    n = STROKE_STEPS if steps is None else _steps(steps, source)
    extra = _also(also, assembly, source, set(moving))
    sweeps, what = [], []
    for rel in sorted(classes, key=sorted):
        pairs = tuple(classes[rel])
        if rel == frozenset({0, 1}):
            at, ts, span, steps_ = _serpentine(sx, sy, n)
            words = "over the rectangle"
        else:
            s = slides[next(iter(rel))]
            other = slides[1 - next(iter(rel))]
            at, ts, span = _line(s, other, n)
            words = f"along {short_name(s.part)}"
        belts_here = tuple(b for b in belts if any(b in p for p in pairs))
        sweeps.append(RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs + (extra if rel == frozenset({0, 1})
                                                                                  else ()),
                                 between=at, ts=ts, stroke=span, fix=STROKE_FIX, source=source, belts=belts_here,
                                 name=name))
        what.append(words)
    if not sweeps:
        raise _bad("turns: nothing to sweep: no two children move apart with these slides", source)
    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source,
                 name=name if name is not None else f"turns({short_name(sx.part)}, {short_name(sy.part)})")


def _moves_at(slides, positions) -> dict:
    """Each moving unit's Shift with the slides at `positions` (mm), by id: the sum of the slides that move it."""
    out = {}
    for s, p in zip(slides, positions):
        for m in s.moving:
            v = s.shift(p).vector
            had = out.get(id(m), (m, (0.0, 0.0, 0.0)))[1]
            out[id(m)] = (m, tuple(a + b for a, b in zip(had, v)))
    return out


def _grid_step(slides, positions):
    moves = _moves_at(slides, positions)
    label = ", ".join(s.label(round(p, 6)) for s, p in zip(slides, positions))
    return label, tuple((m, Shift(v)) for m, v in moves.values())


def _line(s, other, n: int):
    """One slide's whole range, the other where it is built: `(at, ts, span)`."""
    def at(t: float):
        return _grid_step((s, other), (s.lo + t * (s.hi - s.lo), other.at))

    return at, tuple(k / n for k in range(n + 1)), s.hi - s.lo


def _serpentine(sx, sy, n: int):
    """The second slide's range at each of the first's n + 1 samples, alternating, joined at its ends: `(at, ts,
    span, steps)`; t is the share of the path's length (each leg's mm), so the bisection's bound holds on it."""
    xs = [sx.lo + i * (sx.hi - sx.lo) / n for i in range(n + 1)]
    ys = [sy.lo + j * (sy.hi - sy.lo) / n for j in range(n + 1)]
    points = []
    for i, x in enumerate(xs):
        for y in (ys if i % 2 == 0 else ys[::-1]):
            points.append((x, y))
    lengths = [0.0]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        lengths.append(lengths[-1] + abs(x1 - x0) + abs(y1 - y0))
    total = lengths[-1]
    ts = tuple(L / total for L in lengths)

    def at(t: float):
        d = t * total
        k = max(0, min(len(points) - 2, next((i for i in range(len(lengths) - 1) if lengths[i + 1] >= d - 1e-12),
                                             len(points) - 2)))
        (x0, y0), (x1, y1) = points[k], points[k + 1]
        leg = lengths[k + 1] - lengths[k]
        f = 0.0 if leg <= 0 else (d - lengths[k]) / leg
        return _grid_step((sx, sy), (x0 + f * (x1 - x0), y0 + f * (y1 - y0)))

    return at, ts, total, len(points)
```

  `turns` begins, after `source = caller_source()`:

```python
    from aicad.kits.mech.swing import Follower, Swing

    if isinstance(second, Swing):
        second = [second]
    if isinstance(second, (list, tuple)):  # G2b: two slides, or a swing and its followers
        for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring),
                            ("over", over)):
            if value is not None:
                raise _bad(f"turns of a list takes no {what}: mech.turns(self, [slide_x, slide_y]) or "
                           f"mech.turns(self, [swing, follower])", source)
        items = list(second)
        if len(items) == 2 and all(isinstance(i, Slide) for i in items):
            return _grid_turns(first, items, steps, also, name, source)
        if items and isinstance(items[0], Swing) and all(isinstance(i, Follower) for i in items[1:]):
            return _swing_turns(first, items[0], items[1:], steps, also, name, source)
        raise _bad(f"turns takes a list of two Slides ([slide_x, slide_y]) or a Swing and its Followers ([swing, "
                   f"pen]), got {value_text(second)}", source)
```

  (its docstring gains: "`turns(self, [slide_x, slide_y])` (G2b): each pair along the motion it has relative to the other, the inside of the rectangle along lines; `turns(self, swing)` or `turns(self, [swing, follower])`: a swing over its range, each follower solved at each sample, its travel reported").

- [ ] **Step 6: The kernel** (`src/aicad/kernel/measure.py`; `Composed`, `Rotate`, `Swept` join the `aicad.checks` import). `_motion_trsf` begins:

```python
    if isinstance(motion, Composed):  # G2b: reach(at=[...]): each motion in turn
        out = gp_Trsf()
        for m in motion.motions:
            out = _motion_trsf(node, m, unit).Multiplied(out)
        return out
    if isinstance(motion, Rotate):  # G2b: a swing, about its port's axis (placed: world)
        frame = port_frame(node, motion.about)
        rot = gp_Trsf()
        rot.SetRotation(gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n)), math.radians(motion.degrees))
        return rot
```

  `_turns`: `if isinstance(motion, (Shift, Rotate)): return False` (a swing's bound is its reach times its turn) and `if isinstance(motion, Composed): return any(_turns(m) for m in motion.motions)`. Before `sweep_samples`:

```python
def _swing_stroke(node: Built, decl: RigidSweep, units: dict) -> float:
    """A swing's bisection bound (G2b): the farthest corner of its moving parts' boxes from its axis, times its turn
    in radians."""
    about, span, moving = decl.swing
    frame = port_frame(node, about)
    o, n = frame.origin, frame.n
    reach = 0.0
    for part in moving:
        box = _unit(units, _child(node, part, decl)).box_at(None)
        lo, hi = box.CornerMin(), box.CornerMax()
        x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
        for c in ((x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)):
            rel = tuple(a - b for a, b in zip(c, o))
            along = sum(a * b for a, b in zip(rel, n))
            reach = max(reach, math.sqrt(max(sum(a * a for a in rel) - along * along, 0.0)))
    return reach * math.radians(span)


FOLLOW_TOL = 0.01  # mm: a follower's position is bisected to this


def _followed(node: Built, decl: RigidSweep, moves: dict, units: dict, travels: dict | None, k: int) -> dict:
    """`moves` with each follower (G2b) at its lowest position at or above its stop at which it clears what it rides
    on (moved by `moves`), found by bisection to `FOLLOW_TOL`; its carried parts with it. `travels[name][k]` gets the
    position."""
    out = dict(moves)
    for f in decl.followers:
        unit = _unit(units, _child(node, f.part, decl))
        base = _child(node, f.rides_on, decl)
        ub, tb = _unit(units, base), moves.get(base.part.name)

        def lift(s: float):
            return _motion_trsf(node, Shift(tuple(s * c for c in f.vector)))

        def clear(s: float) -> bool:
            return unit.distance(ub, lift(s), tb)[0] > decl.clear.value

        lo = f.stop
        if not clear(lo):
            hi = lo + 1.0
            while not clear(hi):
                hi = lo + 2 * (hi - lo)
                if hi - lo > 1000:
                    raise ModelError(f"{f.part.path} does not clear {f.rides_on.path} within 1m along its direction: "
                                     f"check Follower(along=)", path=node.part.path, code="bad-check-args",
                                     source=decl.source)
            while hi - lo > FOLLOW_TOL:
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if clear(mid) else (mid, hi)
            position = hi
        else:
            position = lo
        move = lift(position)
        for p in f.moving:
            out[p.name] = move
        if travels is not None:
            travels.setdefault(f.part.path, {})[k] = position
    return out
```

  `sweep_samples(..., travels: dict | None = None)`: after `axis = _node_axis(node)`,

```python
    if decl.swing is not None:  # G2b: a swing's points move at most its reach x its turn
        decl = dataclasses.replace(decl, stroke=_swing_stroke(node, decl, units))
    steps = [(label, _step_moves(node, decl, motions)) for label, motions in decl.steps]
    if decl.followers:  # G2b: each follower solved at each step on what it rides on
        steps = [(label, _followed(node, decl, moves, units, travels, k)) for k, (label, moves) in enumerate(steps)]
```

  and `turning |= {p.name for f in decl.followers for p in f.moving}` (a follower is checked at its steps only). `_rigid_sweep` passes `travels = {}` to `sweep_samples` and, after its belts' note:

```python
    for path, at in travels.items():  # G2b: a follower's travel over the swing
        first, last = at[0], at[len(decl.steps) - 1]
        span += (f"; {path.rsplit('.', 1)[-1]} travels {round(last - first, 3):g}mm ({decl.steps[0][0]}: "
                 f"{round(first, 3):g}mm, {decl.steps[-1][0]}: {round(last, 3):g}mm)")
```

  Before `# --- check ---`:

```python
def _swept(node: Built, decl: Swept) -> CheckResult:
    """Each sweep of a `Swept` (G2b); the first failure, else one pass naming each part of the motion."""
    passes = []
    for sweep, words in zip(decl.sweeps, decl.what):
        result = _rigid_sweep(node, dataclasses.replace(sweep, name=decl.label))
        if not result.passed:
            return result
        passes.append(f"{words}: {result.message}")
    return _result(node, decl, PASS, " | ".join(passes))
```

  and `_run_one`: `if isinstance(decl, Swept): return _swept(node, decl)` after the `RigidSweep` branch.

- [ ] **Step 7: `lifts` reads a follower's rest.** In `src/aicad/kernel/sizing.py`'s `measure_lifts`, before its last return, when `decl.load` is a `Follower` whose `swing` is set: solve its position at the swing's low end,

```python
    from aicad.kits.mech.swing import Follower

    if isinstance(decl.load, Follower) and decl.load.swing is not None:
        from aicad.checks import RigidSweep
        from aicad.kernel.measure import FOLLOW_TOL, _followed, _motion_trsf

        f, swing = decl.load, decl.load.swing
        rest = {m.name: _motion_trsf(node, swing.rotate(swing.lo)) for m in swing.moving}
        probe = RigidSweep(steps=(), pairs=(), followers=(f,), source=decl.source)
        heights: dict = {}
        _followed(node, probe, rest, {}, heights, 0)
        if heights[f.part.path][0] > f.stop + FOLLOW_TOL:
            return _result(node, decl, PASS, f"{text}; at {swing.label(swing.lo)} {f.part.path} rests on "
                           f"{swing.part.path}, not on its stop: the servo holds the pen's weight all the time (Evil "
                           f"Mad Scientist: a servo that only lifts lasts): let it fall clear at the low end, or "
                           f"allow('servo-preload', reason=...)", Quantity(need / 1000, "torque"),
                           Quantity(cap / 1000, "torque"), warns="servo-preload", inputs=inputs)
```

  (`test_a_follower_resting_on_the_horn_warns` pins it: the horn built at 20deg, its range 20 to 30deg.)

- [ ] **Step 8: Run the tests:** `uv run pytest tests/mech/test_swing.py tests/mech/test_two_axes.py tests/mech/test_sizing.py tests/mech/test_slide.py tests/mech/test_lead_screw.py tests/mech/test_belt_motion.py -q`. Expected: all pass.

- [ ] **Step 9: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kits/mech/swing.py src/aicad/kits/mech/checks.py src/aicad/kits/mech/__init__.py src/aicad/kernel/measure.py src/aicad/kernel/sizing.py tests/mech/test_swing.py tests/mech/test_two_axes.py
git commit -m "G2b Task 9: mech.Swing (a rotation about a port's axis, bisected by its reach) and mech.Follower (solved at each angle, its travel reported); turns over two slides, each pair along its own relative motion, the rectangle's inside along lines

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 10: `reach` over several positions and into any screw hole, the `rides=` hint, `aicad help belts` (model: sonnet)

**Files:**
- Create: `tests/reach/test_g2b_reach.py`, `tests/test_g2b_discovery.py`.
- Modify: `src/aicad/access.py` (`SCREW_HOLES` before `head_top`; `reach` :193-223: the targets, `at=` a list), `src/aicad/kernel/access.py` (`_heads` :95-114; `_far_end` new), `src/aicad/kernel/measure.py` (`_still_motion`, `_as_built_hint` before `_rigid_sweep`; its failure's hint), `src/aicad/kits/mech/help.py` (`BELT_EXAMPLE`, `_BELT_LINES`, `belts_text` at its end), `src/aicad/kits/mech/__init__.py` (`belts_text`), `src/aicad/cli.py` (the usage line :19 and `help`'s choices :703 and texts :484 gain `belts`), `src/aicad/mcp_server.py` (`BELTS_URI`, its resource, the import, a sentence in `INSTRUCTIONS` after the gears' at :153 and in the module docstring's list :58-65), `src/aicad/skills/building-mechanisms/SKILL.md` only if a line names `reach`'s targets (Task 11 rewrites the skill).
- Modify (tests): `tests/reach/test_tools.py:54` (`test_the_refusals_are_bad_check_args`: its first case reached an insert's Holes, which `reach` now takes (spec §4); it becomes a `hole.bore` Holes, `Holes(hole.bore(8 * mm, fit="slide")).through(self.slab.top)`, and its words "reach takes a Holes a screw is driven through or into").

**Interfaces:**
- *Consumes:* Task 9's `combine`, `Rotate`; D1's `reach`, `_heads`, `head_top`, `hole_axes`, `_world`, `Rays`, `_sweep_rides_hint`; Tasks 5 to 8 for the help page's example.
- *Produces:* `reach(holes, tool=None, room=None, *, at=None | Moved | [Moved, ...], name=None)` taking `hole.clearance`, `hole.pilot`, `hole.insert`, `hole.tapped`, `hole.nut_trap` Holes (`SCREW_HOLES`) and screw ports; kernel `_far_end(owner, a, into, spec)`; `_as_built_hint(node, decl, bad) -> str`; `belts_text()`, `BELT_EXAMPLE` (a module's source: `Axis` builds clean with every check passing), `BELTS_URI = "aicad://reference/belts"`.

The code below ran while planning in a copy of `src/` with Tasks 1 to 9: these tests passed (the help page's worked axis builds with ten `belt_ok` rules, `turns` and `drives` passing and no warning), and so did `tests/reach`, `tests/test_d1_discovery.py`, `tests/test_mcp.py`, `tests/test_cli.py` and `tests/mech/test_slide.py` but for the one listed pin.

- [ ] **Step 1: Write the failing tests.** `tests/reach/test_g2b_reach.py`:

```python
"""reach in G2b (spec §4): at= several positions together; a screw driven into a pilot, an insert or a nut trap is
reached (a tapped hole as a pilot is); a Holes with no screw is refused naming the fix."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Holes, Part, build, hole, mm, reach, xyz
from aicad.checks import Moved, Shift, combine
from aicad.core.graph import ModelError


def test_two_positions_combine():
    class Unit:
        name = path = "car"

    car = Unit()
    a = Moved("car at 80mm", ((car, Shift((80.0, 0.0, 0.0))),))
    b = Moved("gantry at 50mm", ((car, Shift((0.0, 50.0, 0.0))),))
    both = combine([a, b])
    assert both.label == "car at 80mm and gantry at 50mm" and both.moves == ((car, Shift((80.0, 50.0, 0.0))),)


class Block(Part):
    """A 30 x 30 x 20 block, a hole of `spec` drilled down from its top at its middle."""

    process = "fdm"
    kind_ = "pilot"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 20 * mm)
        spec = {"pilot": hole.pilot(M3, "forming"), "insert": hole.insert(M3_HEATSET), "trap": hole.nut_trap(M3),
                "bore": hole.bore(8 * mm, fit="slide")}[self.kind_]
        self.holes = Holes(spec, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Roof(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 30 * mm)


class Floor(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, -13 * mm)


class Stand(Assembly):
    kind_ = "pilot"
    roof = False
    floor = False

    def build(self):
        self.block = type("B", (Block,), {"kind_": self.kind_})()
        if self.roof:
            self.over = Roof()
        if self.floor:
            self.under = Floor()

    def checks(self):
        yield reach(self.block.holes)


@pytest.mark.parametrize("kind_", ["pilot", "insert"])
def test_a_screw_into_a_hole_is_reached_at_its_mouth(kind_):
    [ok] = [c for c in build(type("S", (Stand,), {"kind_": kind_})()).checks if c.name.startswith("reach")]
    assert ok.status == "pass", ok.message
    [blocked] = [c for c in build(type("S", (Stand,), {"kind_": kind_, "roof": True})()).checks
                 if c.name.startswith("reach")]
    assert blocked.status == "fail" and "over" in blocked.message, blocked.message


def test_a_nut_trap_is_reached_from_its_bores_far_end():
    [ok] = [c for c in build(type("S", (Stand,), {"kind_": "trap", "roof": True})()).checks
            if c.name.startswith("reach")]
    assert ok.status == "pass", ok.message  # the roof is over the nut's side: the screw comes from below
    [blocked] = [c for c in build(type("S", (Stand,), {"kind_": "trap", "floor": True})()).checks
                 if c.name.startswith("reach")]
    assert blocked.status == "fail" and "under" in blocked.message, blocked.message


def test_a_holes_with_no_screw_is_refused_naming_the_fix():
    [c] = [c for c in build(type("S", (Stand,), {"kind_": "bore"})()).checks if c.status == "fail"]
    assert "holds no screw" in c.message and "hole.pilot" in c.message, c.message
```

`tests/test_g2b_discovery.py`:

```python
"""Discovery (G2b Task 10, spec §6, §9.3): aicad help belts and its MCP resource; a stroke that fails where its parts
are built suggests rides=."""
import pytest

from aicad import build, deg
from aicad.cli import main
from aicad.kits import mech
from tests.mech.test_swing import PenLift


def test_aicad_help_belts(capsys):
    """Spec §9.3: aicad help belts exists."""
    assert main(["help", "belts"]) == 0
    out = capsys.readouterr().out
    for words in ("mech.Belt", "hole.belt_clamp", "belt_ok", "Gates pp. 68, 104", "Polytech", "Rehorst",
                  "re-solves its band", "A worked axis"):
        assert words in out, words
    assert out.rstrip("\n") == mech.belts_text()


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import BELTS_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, BELTS_URI))
    assert served.content == mech.belts_text() and BELTS_URI in INSTRUCTIONS


def test_a_touch_where_they_are_built_suggests_rides():
    """Spec §9.3: a turns touch at the first step suggests rides= (the horn sits on the servo's spline)."""

    class Bare(PenLift):
        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg))

    [c] = [x for x in build(Bare()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "they touch as built: if they touch by design, list servo in rides=" in c.message, \
        c.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/reach/test_g2b_reach.py tests/test_g2b_discovery.py -q`: the pilot, insert and trap reaches are refused ("reach takes a hole.clearance Holes"), `help belts` is not a topic, and the swing's failure has no `rides=` hint.

- [ ] **Step 3: `reach`.** In `src/aicad/access.py`, before `head_top`:

```python
# G2b: the Holes a screw is driven through (its head on the mouth's seat) or into (its head at the mouth, or a nut
# trap's at its bore's far end)
SCREW_HOLES = ("clearance", "pilot", "insert", "tapped", "nut_trap")
```

  and `reach` becomes (its docstring gains: "`holes` also a `hole.pilot`, `hole.insert` or `hole.tapped` Holes, its screw's head taken at the mouth (conservative), or a `hole.nut_trap`, the screw driven from its bore's far end (G2b); `at` a list of positions is them together, `[x.to(105*mm), y.to(0*mm)]`"):

```python
def reach(holes, tool=None, room=None, *, at=None, name: str | None = None):
    """Each screw of `holes` can be driven (D1 spec §3): `holes` a `hole.clearance` Holes of a direct child (each of
    its holes; a part pattern instance's too), a direct child's frame port whose `hardware` is a screw (a coupler's
    `set_a`), or a list of them; `tool` None (by each screw: `tool_for`) or `hex_key()`, `ball_key()`,
    `screwdriver()`, `thumb_screw(knob_d)`; `room` the tool shaft's length, where the hand grips it (the hand zone
    starts that far out from the head's top; default the key's long arm); `at` a `Moved` (`slide.to(70*mm)`): the
    check at that position. A failure (`tool-blocked`) names the screw, the part in the way, where (its point and
    faces) and each fix found that clears it: a grip (room=) held straight, the key's short arm or a longer key; a
    ball-end key, tilted, at a grip; an access hole through the part. At a position, a part in the way that stayed
    put beside a part that moved is named: list it in the Slide's carried= if it rides on it."""
    from aicad.checks import Moved, Reach, combine
    from aicad.core.features import Holes
    from aicad.core.part import Port

    source = caller_source()
    targets = list(holes) if isinstance(holes, (list, tuple)) else [holes]
    if not targets:
        raise _bad("reach takes a hole.clearance Holes, or a port whose hardware is a screw, or a list of them; got "
                   "an empty list", source)
    for t in targets:
        ok_holes = isinstance(t, Holes) and t.spec is not None and t.spec.purpose in SCREW_HOLES
        ok_port = isinstance(t, Port) and t.kind in ("frame", "datum") and isinstance(t.hardware, (Bolt, WoodScrew))
        if not (ok_holes or ok_port):
            held = (f": {t.path} ({t.spec if t.spec is not None else 'a bare diameter'}) holds no screw"
                    if isinstance(t, Holes) else "")
            raise _bad(f"reach takes a Holes a screw is driven through or into (hole.clearance, hole.pilot, "
                       f"hole.insert, hole.tapped, hole.nut_trap) of a direct child, or a frame port whose hardware is "
                       f"a screw (a coupler's set_a, a pulley's grub_a), got {value_text(t)}{held}", source)
    if tool is not None and not isinstance(tool, TOOLS):
        raise _bad(f"reach tool= is hex_key(), ball_key(), screwdriver() or thumb_screw(knob_d), or None for each "
                   f"screw's own, got {value_text(tool)}", source)
    if isinstance(at, (list, tuple)):  # G2b: several positions together
        if not at or not all(isinstance(m, Moved) for m in at):
            raise _bad(f"reach at= takes a position, slide.to(70*mm), or a list of them, [x.to(105*mm), "
                       f"y.to(0*mm)], got {value_text(at)}", source)
        at = combine(at) if len(at) > 1 else at[0]
    if at is not None and not isinstance(at, Moved):
        raise _bad(f"reach at= takes a position, slide.to(70*mm) (a Moved), or a list of them, got "
                   f"{value_text(at)}", source)
    return Reach(tuple(targets), tool, _room(room, source), at, name=name, source=source)
```

  In `src/aicad/kernel/access.py` (`EncapsulationError` is imported already):

```python
def _heads(node, decl, moves) -> list[_Head]:
    out = []
    for target in decl.targets:
        if isinstance(target, Port):
            owner = _port_owner(node, decl, target)
            frame = port_frame(node, target)
            t = moves.get(target.owner.name)
            label = f"{target.owner.path}.{target.name}"
            out.append(_Head(label, label, _move(frame.point(), t), _turn(frame.n, t), target.hardware, owner))
            continue
        owner = _holder(node, target, "reach", decl, check="reach")
        t = moves.get(owner.part.name)
        spec = target.spec
        screw = spec.item.bolt if spec.purpose == "insert" else spec.item
        # G2b: a screw driven into a pilot, an insert or a tapped hole has its head at the mouth (conservative: in
        # fact it stands proud by the part it holds); into a nut trap, from the bore's far end, out of the part
        top = head_top(spec, screw) if spec.purpose == "clearance" else 0.0
        for a in hole_axes(owner, target):
            mouth, into, _ = _world(owner, a)
            if spec.purpose == "nut_trap":
                if target.depth is not None:
                    raise EncapsulationError(f"reach {target.path}: a blind nut trap's screw has no far end to be "
                                             f"driven from: reach the clearance hole it passes through",
                                             path=node.part.path, source=decl.source)
                exit_ = _far_end(owner, a, into, spec)
                point, out_axis = tuple(m + exit_ * c for m, c in zip(mouth, into)), tuple(into)
            else:
                out_axis = tuple(-c for c in into)
                point = tuple(m + top * o for m, o in zip(mouth, out_axis))
            out.append(_Head(a.name(target), target.path, _move(point, t), _turn(out_axis, t), screw, owner))
    return out


def _far_end(owner, a, into, spec) -> float:
    """How far (mm) a through hole runs from its mouth along `into`: the body's last face on a ray beside the bore
    (one down its axis passes through the hole), G2b."""
    from aicad.kernel.hole_checks import Rays

    radius = spec.bore_d.value / 2 + 0.5
    start = owner.to_world(a.at(-1e-3, radius))
    params = Rays(owner.shape).params(start, into)
    return max(params) - 1e-3 if params else 0.0
```

- [ ] **Step 4: The `rides=` hint** (`src/aicad/kernel/measure.py`), before `_rigid_sweep`:

```python
def _still_motion(motion) -> bool:
    """Whether a step's motion leaves its unit where it is built (G2b)."""
    if isinstance(motion, Shift):
        return all(abs(c) < 1e-9 for c in motion.vector)
    if isinstance(motion, Rotate):
        return abs(motion.degrees) < 1e-9
    if isinstance(motion, Spin):
        return abs(motion.turn) < 1e-9 and all(abs(c) < 1e-9 for c in motion.shift)
    return False


def _as_built_hint(node: Built, decl: RigidSweep, bad) -> str:
    """G2b (the plotter probe's stuck point 7): a stroke that fails where its parts are built, between a moving part
    and a still one, says that parts touching by design go in `rides=`."""
    if decl.between is None:
        return ""
    step = next((motions for label, motions in decl.steps if label == bad.label), None)
    if step is None or not all(_still_motion(m) for _, m in step):
        return ""
    moving = {getattr(unit, "name", None) for _, motions in decl.steps for unit, _ in motions}
    units = {c.part.path: c for c in node.children.values()}
    a, b = units.get(bad.a), units.get(bad.b)
    if a is None or b is None or (a.part.name in moving) == (b.part.name in moving):
        return ""
    still = b if a.part.name in moving else a
    return f"; they touch as built: if they touch by design, list {still.part.name} in rides="
```

  and in `_rigid_sweep`'s failure, `hint = _sweep_rides_hint(node, decl, bad) + _as_built_hint(node, decl, bad)` (D1's carried hint stays first, word for word: `tests/mech/test_slide.py:147` pins it).

- [ ] **Step 5: `aicad help belts`.** At the end of `src/aicad/kits/mech/help.py`:

```python
# G2b: `aicad help belts`, its worked example built by tests/test_g2b_discovery.py
BELT_EXAMPLE = '''from aicad import Assembly, Box, Holes, Part, hole, joint, mm, s, xyz
from aicad.hole import clamp_pitch_offset
from aicad.kits import mech
from aicad.parts import Idler, Nema, Pulley

R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y
OFF = clamp_pitch_offset(hole.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line


class Carriage(Part):
    """A carriage over the top run, a toothed clamp at each end (ridges on -v, toward the pulleys' centres)."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 2.5 * mm)
        self.clamp_a = Holes(hole.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(hole.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class Slider(Part):
    """The idler's slider: the tensioner's slide moves it (a slot and a pull screw in a real design)."""

    process = "fdm"

    def build(self):
        self.body = Box(20 * mm, 24 * mm, 4 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Axis(Assembly):
    """One belt axis: a NEMA 17 and a 20T pulley at x -150, a 20T idler on a tensioner at x 150, the belt clamped at
    the carriage; the belt's plane at z 10."""

    def build(self):
        self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.slider = Slider().at(150 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield mech.turns(self, travel)
        yield mech.drives(self.motor, mech.Train([(self.belt, self.pulley, travel)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
'''

_BELT_LINES = (
    "aicad belts: GT2 belt drives (aicad.kits.mech.Belt, belt_ok, drives; aicad.parts pulleys and idlers)",
    "",
    "A belt is declared, not drawn: name its wraps in order along the belt and how it ends; aicad solves its path at",
    "the pitch line once the assembly is placed, and its body, the band (a child part, process none, gt2_belt).",
    "  self.belt = mech.Belt([(self.pulley, \"ccw\"), (self.idler, \"ccw\")], ends=(self.carriage.a, self.carriage.b),",
    "                        width=6*mm, tensioner=self.tension)",
    "  wraps   a Pulley (it drives: its teeth are loaded), an Idler (toothed or smooth), a BallBearing, or a stack of",
    "          them (mech.Idler([self.b1, self.b2]): a smooth idler); each with its sense, \"ccw\" or \"cw\", as the belt",
    "          goes round it seen from the belt plane's side (from +z for a flat belt; +x or +y when it stands up)",
    "  open    ends=(a, b): the belt clamped at the carriage (Prusa, Ender, Voron, EleksDraw): its length to cut is the",
    "          path and both clamps' teeth, to an even mm; open belt is sold by the 100mm",
    "  closed  closed=True: a loop between shafts, snapped to a Gates 2MR or hobby stock length its tensioner reaches",
    "  plane   every wrap's belt port on one plane (its axis square to it) within 0.5mm and 0.25deg, the clamps' exits",
    "          on it: a belt that changes height or crosses (CoreXY) is bad-belt",
    "",
    "Clamps: hole.belt_clamp(width=6*mm, teeth=8) is a printed tooth clamp, a slot dropped into a face with ridges on",
    "its -v wall (teeth_on=) that the belt's teeth sit between; a port on it is an end. The belt leaves the slot's end",
    "that faces its next wrap, on its pitch line: hole.clamp_pitch_offset(spec) (0.314mm) from the slot's centre line,",
    "away from the ridges, and on its mid-plane (half the belt's width + 0.5mm below the face). teeth=False is a plain",
    "slot for a screwed plate. A Datum.frame port at the pitch line, its u along the belt toward the next wrap, is an",
    "end too (it holds six teeth, 12mm).",
    "",
    "Tensioners: tensioner= the mech.Slide that moves an idler (its slider, the idler carried); lockable=False for a",
    "free spring (a warning: Gates never springs a drive that reverses). belt_ok re-solves the belt at its range's",
    "two ends; no -o builds.",
    "",
    "belt_ok(belt, slide=None) yields one check per rule (Gates LP&P is Gates' Light Power & Precision manual):",
    "  teeth      each loaded pulley's teeth in mesh, floor(arc x n / 360): an error at 2 or fewer, a warning at 3 to",
    "             5 (x0.8, 0.6, 0.4), else pass (Gates pp. 68, 104)",
    "  wrap       a loaded pulley's wrap: a warning under 60deg (Gates p. 68)",
    "  smallest   a toothed wrap under 12 teeth is an error (Gates Table 9); 16 to 20 preferred (typical)",
    "  idlers     a smooth idler: a warning under 12.7mm on the belt's back, under 25.4mm on its teeth (Table 9: noise",
    "             and wear); F623s on the teeth warn, an F695 stack on the back passes",
    "  faces      a pulley's face under the belt + 1.0mm flanged (+ 3.0 unflanged), an idler's under the belt's width:",
    "             a warning (Gates Table 23)",
    "  clamps     under six teeth a belt end is an error (Polytech); its exit off its span's tangent by 0.2mm too",
    "  spans      a clamp's span off its slide by more than 0.25deg is an error: the loop's length would change over",
    "             the stroke (Rehorst; Gates p. 64)",
    "  length     an open belt's length to cut; a closed loop's stock length, an error when none is reachable",
    "  tensioner  a warning with no tensioner, a free spring, or a range that takes up less than 2mm + T·L/EA +",
    "             2 x 2mm of installation slack (aicad's default; Gates: 'determined experimentally')",
    "  tension    info: Gates' minimum and general tension per span, and the pluck frequency on the longest span at",
    "             11.0 g/m and 6.7 g/m (the sources disagree)",
    "Warnings are allowable: self.allow(\"belt-idler\", reason=...).",
    "",
    "Motion: a belt is a Train link, (belt, pulley, slide): the slide moves the pulley's pitch radius per radian",
    "(40mm a turn on a 20T). Any turns stroke that moves a belt's clamps or wraps re-solves its band at every step,",
    "sweeping it against everything but its wraps and its clamps' parts (the band's teeth sit in a pulley's grooves:",
    "no_interference with them fails by design). A clamp running into a flange is the carriage's own sweep.",
    "",
    "Sizing: mech.drives(motor, train, accel=, speed=) (Oriental's chain: the torque at speed against MOONS' pull-out",
    "fractions, the inertia ratio against 10 open loop, the belt's pull against Gates' rating); mech.sag(rod, slide)",
    "(both beam bounds against 0.1mm, a judgement); mech.lifts(servo, follower) (half the stall, unverified). Each",
    "names its inputs and their sources: aicad build --checks prints them.",
    "",
    "A worked axis (aicad builds it in its tests):",
    *("  " + line if line else "" for line in BELT_EXAMPLE.splitlines()),
)


def belts_text() -> str:
    """The text of `aicad help belts` and of `aicad://reference/belts` (G2b; no trailing newline): declaring a belt,
    open and closed, senses, clamps, tensioners, belt_ok's rules with their sources, motion, sizing, a worked axis."""
    return "\n".join(_BELT_LINES)
```

  `kits/mech/__init__.py` exports `belts_text`. `cli.cmd_help` imports it and adds `"belts": belts_text` to its texts; `help`'s `choices` gain `"belts"` and its description "'belts' GT2 belt drives: mech.Belt, belt_ok, hole.belt_clamp, drives, sag, lifts"; the module docstring's usage line lists it. `mcp_server.py`: `BELTS_URI = "aicad://reference/belts"  # aicad help belts (G2b)` after `MATERIALS_URI`, imported `belts_text` beside `gears_text`, and

```python
    server.resource(BELTS_URI, name="belts", mime_type="text/plain",
                    description="GT2 belt drives: mech.Belt, belt_ok and its sources, hole.belt_clamp, tensioners, "
                                "drives, sag and lifts (the text of aicad help belts)")(belts_text)
```

  after the materials' resource; `INSTRUCTIONS` after the gears' sentence: "For a belt drive (GT2 pulleys, an open belt clamped at a carriage, a tensioner, a plotter's axis), aicad://reference/belts: mech.Belt, belt_ok, hole.belt_clamp, drives, sag and lifts."

- [ ] **Step 6: Run the tests:** `uv run pytest tests/reach tests/test_g2b_discovery.py tests/test_d1_discovery.py tests/test_mcp.py tests/test_cli.py tests/mech/test_slide.py tests/mech/test_swing.py -q`. Expected: all pass.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/access.py src/aicad/kernel/access.py src/aicad/kernel/measure.py src/aicad/kits/mech/help.py src/aicad/kits/mech/__init__.py src/aicad/cli.py src/aicad/mcp_server.py tests/reach/test_g2b_reach.py tests/test_g2b_discovery.py tests/reach/test_tools.py
git commit -m "G2b Task 10: reach at several positions and into pilots, inserts, tapped holes and nut traps; a stroke failing where its parts are built suggests rides=; aicad help belts (and aicad://reference/belts) with a worked axis it builds

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 11: The skill, `examples/plotter_axis` and the README (model: opus)

**Files:**
- Create: `examples/plotter_axis/` (`project.toml`, `.gitignore`, `parts/axis.py`), `tests/skills/test_g2b_recipes.py`, `tests/test_plotter_axis.py`.
- Modify: `src/aicad/skills/building-mechanisms/SKILL.md` (description, Check, Decide first, Sounds like, Known limits, Resources), `src/aicad/skills/building-mechanisms/aicad.toml` (`hardware` gains `"pulley"`, `"idler"`, `"servo"`), `src/aicad/skills/building-mechanisms/resources/decisions.md` (five recipes), `resources/numbers.md`, `resources/sounds-like.md`, `tests/skills/recipes.py` (the five recipes' parts, after D1's), `README.md` (a section "Belts and drives"; the examples list).
- Modify (tests): `tests/test_skills.py:45-46` and `tests/skill_blocks.py:24-25` (`building-mechanisms`' ids gain `"belt", "tensioner", "drive-sizing", "pen-lift"`, after `"load-path"`), `tests/test_skills.py:65-67` (its `hardware` gains `"pulley", "idler", "servo"`), `tests/test_m2c_examples.py:31` (`PROJECTS` gains `"plotter_axis"`) and `:76-80` (the examples' set gains it): each the new skill items or example, spec §6.

**Interfaces:**
- *Consumes:* everything above: `aicad.parts` (`Pulley`, `Idler`, `Servo`, `ServoHorn`, `Nema`, `Rod`, `LinearBearing`, `Foot`, `Board`), `hole.belt_clamp`, `hole.clamp_pitch_offset`, `hole.nut_trap`, `mech.Belt`, `mech.belt_ok`, `mech.Train`, `mech.Slide`, `mech.Swing`, `mech.Follower`, `mech.turns`, `mech.drives`, `mech.sag`, `mech.lifts`, `.at(..., axis=)`, `reach`, `screw_fits`.
- *Produces:* the skill's Check items `belt`, `tensioner`, `drive-sizing`, `pen-lift` (13 in all); its recipes (each a part in `tests/skills/recipes.py` that builds clean); `examples/plotter_axis` (passes `aicad test` clean).

- [ ] **Step 1: Write the failing tests.** `tests/skills/test_g2b_recipes.py`, D1's pattern (`tests/skills/test_d1_recipes.py`):

```python
"""Every G2b recipe (spec §6) is in building-mechanisms' resources and builds clean (tests/skills/recipes.py); each
code block of the G2b sections is in recipes.py line for line."""
import inspect
import re

import pytest

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

FDM = Profile(process="fdm")
RECIPES = {  # the line the resource shows, the part
    "a belt axis": ("mech.Belt([(self.pulley, \"ccw\"), (self.idler, \"ccw\")]", recipes.BeltAxis),
    "a printed tooth clamp": ("hole.belt_clamp()", recipes.ClampedCarriage),
    "an idler tensioner": ("hole.nut_trap(M3, slot=", recipes.Tensioner),
    "a servo pen lift": ("mech.Follower(self.sleeve, along=\"+z\"", recipes.PenLift),
    "a rod along an axis": ("axis=\"+y\"", recipes.RodAlongY),
}
SECTIONS = ["## A belt axis", "## A printed tooth clamp", "## An idler tensioner", "## A servo pen lift",
            "## A rod along an axis"]


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_is_in_the_skill(recipe):
    line, _ = RECIPES[recipe]
    assert line in skills.resource_text("building-mechanisms", "decisions.md"), line


@pytest.fixture(scope="module")
def built():
    return {cls: build(cls(), FDM) for _, cls in RECIPES.values()}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_builds_clean(built, recipe):
    result = built[RECIPES[recipe][1]]
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]


def _code_lines(heading: str) -> list[str]:
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(heading):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    return [line.strip() for line in text.splitlines() if re.match(r"\s{4,}\S", line)
            and not line.strip().startswith("-")]


@pytest.mark.parametrize("heading", SECTIONS)
def test_each_code_line_is_a_recipe_line(heading):
    source = inspect.getsource(recipes)
    missing = [line for line in _code_lines(heading) if line not in source]
    assert not missing, missing
```

  `tests/test_plotter_axis.py`:

```python
"""examples/plotter_axis (G2b spec §6): one belt axis that passes belt_ok, drives, sag, lifts and turns."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "examples" / "plotter_axis"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/axis.py", root=ROOT)


def test_it_builds_clean(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]


@pytest.mark.parametrize("prefix", ["belt_ok(", "drives(", "sag(", "lifts(", "turns(", "screw_fits(", "reach("])
def test_it_passes_each_kind_of_check(result, prefix):
    checks = [c for c in result.checks if c.name.startswith(prefix)]
    assert checks and all(c.status == "pass" for c in checks), [c.message for c in checks]
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/skills/test_g2b_recipes.py tests/test_plotter_axis.py -q` gives `AttributeError: module 'tests.skills.recipes' has no attribute 'BeltAxis'`.

- [ ] **Step 3: The recipes** (`tests/skills/recipes.py`, after D1's; the same code goes in `decisions.md`, each block four-space indented under its heading):
  - **A belt axis** (`BeltAxis`, with its `BeltCarriage` and `IdlerSlider`): the help page's worked axis, run while planning (every check passes, no warning):

```python
from aicad import Assembly, Box, Holes, Part, hole, joint, mm, s, xyz
from aicad.hole import clamp_pitch_offset
from aicad.kits import mech
from aicad.parts import Idler, Nema, Pulley

R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y
OFF = clamp_pitch_offset(hole.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line


class Carriage(Part):
    """A carriage over the top run, a toothed clamp at each end (ridges on -v, toward the pulleys' centres)."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 2.5 * mm)
        self.clamp_a = Holes(hole.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(hole.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class Slider(Part):
    """The idler's slider: the tensioner's slide moves it (a slot and a pull screw in a real design)."""

    process = "fdm"

    def build(self):
        self.body = Box(20 * mm, 24 * mm, 4 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Axis(Assembly):
    """One belt axis: a NEMA 17 and a 20T pulley at x -150, a 20T idler on a tensioner at x 150, the belt clamped at
    the carriage; the belt's plane at z 10."""

    def build(self):
        self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.slider = Slider().at(150 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield mech.turns(self, travel)
        yield mech.drives(self.motor, mech.Train([(self.belt, self.pulley, travel)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
```

    renamed `Axis` -> `BeltAxis`, `Carriage` -> `BeltCarriage`, `Slider` -> `IdlerSlider`. Its prose: an open belt clamped at the carriage is the default (Prusa, Ender, Voron, EleksDraw: Gates' "reciprocating carriage drives"); senses as seen from +z; one `Slide` for the carriage passed to `belt_ok` (its spans) and `turns` (the band re-solved); the length to cut is `belt_ok`'s; a closed loop is for shaft-to-shaft drives only.
  - **A printed tooth clamp** (`ClampedCarriage`): the carriage of `tests/holes/test_belt_clamp.py` (two `hole.belt_clamp()` slots dropped into its top, their centres `clamp_pitch_offset` under the run, ridges toward the pulleys' centres); its prose: eight teeth (six at least, Polytech), the slot as deep as the belt is wide + 0.5mm, the belt leaves the end facing its next wrap on the pitch line; `teeth=False` and a screwed plate for a plain clamp.
  - **An idler tensioner** (`Tensioner`): an idler on a slider in a slot of its mount, an M3 pull screw through the mount's lug into a captive nut in the slider (`hole.nut_trap(M3, slot="+v", inset=...)`), `screw_fits` for it, `reach` for the pull screw, `mech.Slide(self.slider, along="+x", range=(-6*mm, 6*mm), carried=[self.idler])` as the belt's `tensioner=`; its prose: lockable (a screw, never a free spring: Gates p. 68), travel at least 2mm + T·L/EA + 2 x 2mm (belt_ok's tensioner rule), the mount sized for twice the general tension (89N on a 6mm belt with 180deg of wrap, Gates p. 66). Lay it out so `screw_fits` passes (the lug 6mm, the trap's nut 2.4mm, the screw's engagement past it one pitch).
  - **A servo pen lift** (`PenLift`): `tests/mech/test_swing.py`'s `PenLift` with a pen: the SG90 laid along x (`axis="+x"`), its single horn, a sleeve with a collar over the arm as the `Follower` (`along="+z"`, `rides_on=` the swing, `carried=[self.pen]`), `mech.turns(self, [swing, pen])`, `mech.lifts(self.servo, pen)`, `reach(self.servo.tabs, ...)`; its prose: gravity lowers the pen, the servo only lifts (Evil Mad Scientist: a pen and holder at most 45g, no rubber bands); the horn's sizes are assumed (measure yours: `ServoHorn(spec=...)`); the tab height spreads 15.9 to 17mm: slot the tab holes; the horn sits on the spline by design: `rides=[self.servo]`.
  - **A rod along an axis** (`RodAlongY`): `tests/core/test_at_axis.py`'s `Laid`: `Rod(8*mm, length=100*mm).at(0*mm, 0*mm, 20*mm, axis="+y")`, a NEMA and a servo laid along y; its prose: `axis=` lays the part's own +z along the axis, its +x the first of +x, +y, +z not parallel to it (`aicad help frames` has the table), `turn=` about the axis.

- [ ] **Step 4: The skill.** `SKILL.md` (130 lines at most; 69 today):
  - the description adds "a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis", and names `mech.Belt`, `belt_ok`, `drives`;
  - **Check** gains, after `load-path`:
    - `- [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b))), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; a closed loop only between shafts, its stock length reached.`
    - `- [ ] tensioner: The belt's tensioner is a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack).`
    - `- [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it).`
    - `- [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.`
  - **Decide first** gains rows: `| a belt axis | Pulley(20) on the motor, Idler(20), mech.Belt([...], ends=...), hole.belt_clamp() on the carriage |`; `| a pen lift | Servo("SG90"), ServoHorn, mech.Swing + mech.Follower, mech.lifts |`; `| a rod or a motor lying down | .at(x, y, z, axis="+y") |`;
  - **Sounds like** gains rows: `| "a plotter", "a pen plotter", "a CNC axis" | a belt axis per direction, turns(self, [slide_x, slide_y]) |`; `| "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |`;
  - **Known limits** gains: "A belt is flat in one plane: CoreXY and crossed belts are not modelled; its band overlaps its pulleys' teeth by design." and "drives, sag and lifts are statics: belt dynamics and resonance are unchecked (drives says so)";
  - **Resources** gains `examples/plotter_axis` and `aicad help belts`.
  - `aicad.toml`'s comment and `hardware` gain `"pulley", "idler", "servo"`.
  - `resources/numbers.md` gains (each cited): GT2 20T PD 12.73, OD 12.22 (Misumi p. 1340); the 6mm belt 1.38mm thick (NopSCADlib), EA 16.9kN (Gates Table 6), tension minimum 9.3N, general 44.5N (Tables 7, 8); teeth in mesh at least 6, 108deg on a 20T, 135deg on a 16T (Gates pp. 68, 104); smooth idlers at least 12.7mm on the back, 25.4mm on the teeth (Table 9); clamps six teeth at least (Polytech); SG90 holes 27.1mm apart, 0.177N·m stall (TowerPro, MCAD); NEMA 17-40 0.48N·m, 57g·cm², pull-out 0.69 at 300rpm (MOONS 2013); the inertia ratio at most 10 open loop (Oriental); a pen and holder at most 45g (Evil Mad Scientist).
  - `resources/sounds-like.md` gains: "a belt drive, a timing belt, GT2" | "mech.Belt, belt_ok, hole.belt_clamp"; "a pen lift, a servo" | "Servo, ServoHorn, mech.Swing + mech.Follower, mech.lifts"; "will the motor cope?" | "mech.drives (torque at speed and the inertia ratio)".

- [ ] **Step 5: `examples/plotter_axis`.** One X axis of a pen plotter (spec §6; Decision 37), printed in PETG; `project.toml` (`[project]` `process = "fdm"`, `material = "petg"`), `.gitignore` (`out/\n.aicad/\n`), `parts/axis.py` (`__main_part__ = PlotterAxis`). x along the axis, z up, the base's top at z 0. The layout, drawn while planning on the parts' extents (the belt core is the help page's axis, run; the rest is not built yet): adjust any number the build disagrees with so every check passes, and say so in the task report.
  - `Base`: a plywood board (`process = "none"`, `material = "plywood"`) 400 x 100 x 6 under z 0, four `Foot("SJ5003")` under its corners.
  - `EndBlock` x 2 (printed, 20 x 70 x 40 on the base at x -185 to -165 and 165 to 185): two rod bores each, `hole.bore(8*mm, fit="slide")` along x at y ±20, z 25, through (so `sag` reads a 330mm span).
  - Two `Rod(8*mm, length=370*mm).at(-185*mm, ±20*mm, 25*mm, axis="+x")`.
  - `Carriage` (printed, 60 x 60 x 24 about (0, 0, 25)): four LM8UU in `hole.bore(LM8UU, fit="press", shoulder=True)` pockets, two from each end face on each rod's axis; a clamp tower on its top (40 x 15, z 37 to 57.5 at y about R) with two `hole.belt_clamp()` slots at x ±12; a pen sleeve bore (`hole.bore(12.4*mm, fit="slide")`) at its +y side and the servo's pocket beside it.
  - `MotorBridge` (printed: a 5mm top plate at z 42 to 47 over two legs at y ±31): the NEMA 17-40 hangs under it at x -135 (its face against the plate, `self.follows(nema_motor.face(17), ...)` as `examples/stage`'s plate does), four `hole.clearance(M3, seat="counterbore")` into its tapped holes (`screw_fits(M3, 8*mm, ...)`); the `Pulley(20)` on its shaft (`joint(self.motor.shaft, self.pulley.bore)`), so the belt's plane is z 54.
  - `IdlerMount` and `IdlerSlider` at x 135: the tensioner recipe (`Idler(20)` on the slider, its belt port at z 54; the slide `range=(-6*mm, 6*mm)`).
  - The belt: `mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)`.
  - The pen lift: `Servo("SG90")` in the carriage's pocket laid along x, `ServoHorn` on its shaft, a `PenSleeve` (printed, a Ø12 tube with a collar over the horn's arm, the pen held by two M3 grub screws as `set_screw` ports), a pen (a Ø11 x 130 `process = "none"` body, assumed: the brief's 8 to 12mm); `mech.Swing(self.horn, about=self.servo.shaft, range=(-25*deg, 5*deg), rides=[self.servo])` (the probe's angles), `mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.pen])`.
  - `checks()`: `belt_ok(self.belt, slide=x)`; `turns(self, x)` (x = `mech.Slide(self.carriage, along="+x", range=(-60*mm, 60*mm), carried=[bearings, servo, horn, sleeve, pen], rides=[rods])`); `turns(self, [swing, pen])`; `drives(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=2000*mm/s**2, speed=200*mm/s)`; `sag(rod, x)` for each rod; `lifts(self.servo, pen)`; `screw_fits` for the motor's, the clamps' and the pull screw; `reach` for every screw (`at=x.to(...)` where the carriage is in the way); `no_interference` where parts meet at rest; `min_wall()` on the printed parts. Its docstring answers building-mechanisms' Check items (belt, tensioner, drive-sizing, pen-lift among them).

- [ ] **Step 6: The README.** A section "Belts and drives" after D1's "Bought-in parts and mechanisms": `aicad catalog gt2`, `from aicad.parts import Pulley, Idler, Servo`, `mech.Belt(...)` with `ends=` clamps from `hole.belt_clamp()`, `belt_ok`, a belt link in a `Train`, `turns(self, [slide_x, slide_y])`, `drives`/`sag`/`lifts` and `mass()`, `.at(..., axis="+y")`, `aicad help belts`, in prose and one fenced fragment that compiles (`tests/test_m2c_examples.py::test_every_readme_fragment_compiles`); the examples list gains `examples/plotter_axis/`.

- [ ] **Step 7: Run the tests:** `uv run pytest tests/skills tests/test_skills.py tests/test_skills_lib.py tests/test_skill_pointers.py tests/test_m2c_examples.py tests/test_plotter_axis.py -q` (about 4 minutes: the examples build). Expected: all pass.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/skills tests/skills tests/test_skills.py tests/skill_blocks.py tests/test_m2c_examples.py tests/test_plotter_axis.py examples/plotter_axis README.md
git commit -m "G2b Task 11: building-mechanisms' belt, tensioner, drive-sizing and pen-lift items and five recipes, each built; examples/plotter_axis; the README's belts and drives

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 12: The after-probe, the comparison, the review, the suite and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/plotter-probe-after/BRIEF.md`, `docs/superpowers/practice/plotter-probe-after/project/` (the session's work), `docs/superpowers/practice/plotter-probe-after/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the G2b spec (`docs/superpowers/specs/2026-10-10-aicad-g2b-belts-plotter-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (the G2b row :909 becomes G2b's done row; a G2c row "bevel gears" after it), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (a G2b row after D1's :1272; "**Milestone G2b: done**" and "**Milestone G2b carry-overs:**" after D1's carry-overs :1590).

- [ ] **Step 1: The brief.** `BRIEF.md`: the first probe's brief (`docs/superpowers/practice/plotter-probe/BRIEF.md`) word for word, its working directory changed to `docs/superpowers/practice/plotter-probe-after/project/`. Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"` only (the first probe added `[fdm]`, `[fits]` and its own rubber density), and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (the first probe's model), with only the brief and the checkout at the G2b head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills, the catalog and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it). Keep its tool-call count, its commands and its build times (cold, warm) for the report. If it ends without a plotter that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's 17 stuck points (`docs/superpowers/practice/plotter-probe/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands); the ones spec §8 left out (wiring, inside fillets, a print-orientation table, `compare --out`, a pilot in a curved wall, an Assembly holding a Box, lists of datums) marked "out of scope";
  - the new stuck points;
  - spec §9 criterion 4, item by item: any belt, pulley, servo, foot or board modelled from memory where `aicad.parts` has it (its code); whether it uses `mech.Belt` with `belt_ok`, `drives` and a two-axis `turns`; any mass typed as a constant; the tool calls against about 150; the stuck points against 17; its checks and its build time against the first probe's 122 and 25s;
  - the first probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed with its tests.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes, a little more for this milestone's tests); expect all to pass. Run nothing else meanwhile; sweep stray python processes of your own afterwards (`pgrep -fl python`).
- [ ] **Step 5: Close.**
  - The G2b spec: `**Status:** done (<date>, branch g2b)` and an `## Outcome` section in D1's form: how it was built (tasks, reviews, the after-probe), the changes made during the build and review (grouped: units, parts, belts, checks, motion, messages; this plan's Decisions that changed the spec: 9 the horn a part of its own, 19 `--checks` for the record, 23 `drives`' load a Train, 24 the "close" inertia band, 25 sag a warning, 31 the rectangle's inside along lines, 35 `belt_clamp`'s `teeth_on` and pitch offset), the criteria (the table below, with the after-probe's numbers), and the carry-overs.
  - The roadmap: G2b's row becomes `| **G2b** Belts and the plotter drive (done <date>) | **done.** physical units (N, N·m, kg, s, rpm); aicad.parts GT2 pulleys, idlers and belt data, SG90/MG90S and horns, Bumpon and Keystone feet, four controller boards, NEMA 17 torque; .at(axis=); mech.Belt solved at the pitch line with its band, in Train and turns (re-solved per step), belt_ok and hole.belt_clamp; mass() in checks, drives, sag, lifts; mech.Swing and mech.Follower; turns over two slides; reach(at=[...]) and into any screw hole; aicad help belts | the **pen plotter** again: <calls> tool calls against about 150, <n> stuck points against 17 | D1 | M | re-scoped (2026-10-10) |`, and a new row after it: `| **G2c** Gears II: bevels | bevel gears (spherical involute, pair placement); research done (bevel_and_pulleys.md) | a printed right-angle drive | G2a | M | moved from G2b (2026-10-10) |`.
  - Main spec §10: a row after D1's: `| **G2b Belts and the plotter drive** | docs/superpowers/specs/2026-10-10-aicad-g2b-belts-plotter-design.md: physical units, aicad.parts drive parts, mech.Belt and belt_ok, hole.belt_clamp, mass() in checks, drives/sag/lifts, mech.Swing and Follower, two-axis turns, .at(axis=), aicad help belts | an agent designs a printed pen plotter with no drive part from memory, its belts solved and checked, its motors sized, its travel proved. **Done** (<date>; "Milestone G2b: done", below) |`; "**Milestone G2b: done**" after D1's carry-overs, in D1's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone G2b carry-overs:**".
- [ ] **Step 6: Commit and merge:**

```bash
git add docs/superpowers/practice/plotter-probe-after/ docs/superpowers/specs/2026-10-10-aicad-g2b-belts-plotter-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G2b close: the plotter after-probe (report against the first probe), the spec's Outcome, the roadmap (G2b done, G2c bevels) and Milestone G2b: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git checkout master && git merge --no-ff g2b -m "Merge G2b: belts and the plotter drive

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  (Before the suite, if `master` has moved since `g2b` branched, merge `master` into `g2b` first and run the suite on that. Never push.)

## Success criteria → their tests or evidence

| Spec §9 | Where |
|---|---|
| 1. `0.4*N*m / (6.37*mm)` about 62.8N; `1.2*kg * 2000*mm/s**2` is 2.4N | Task 1 `tests/core/test_g2b_units.py::test_the_spec_numbers` |
| 1. 20T PD 12.73, OD 12.22 | Task 2 `tests/parts/test_drive_data.py::test_gt2_pulleys_are_the_profile_and_misumi` |
| 1. Gates teeth in mesh: 20T at 180deg gives 10, at 90deg 5 (x0.8) | Task 5 `tests/mech/test_belt_path.py::test_gates_teeth_in_mesh`, `::test_a_belt_leaving_a_20t_at_a_right_angle_has_5_teeth`; Task 2 `test_drive_data.py::test_the_gates_rules` (the factors) |
| 1. Smooth idler minimums 12.7 and 25.4 | Task 2 `tests/parts/test_drive_data.py::test_the_gates_rules` |
| 1. 6mm EA 16.9kN | Task 2 `tests/parts/test_drive_data.py::test_the_gt2_belt` |
| 1. SG90 27.1 hole spacing, 0.177N·m | Task 2 `test_drive_data.py::test_the_sg90`; Task 3 `tests/parts/test_drive_bodies.py::test_the_sg90` |
| 1. NEMA 17-40 pull-out fraction at 600rpm | Task 2 `tests/parts/test_drive_data.py::test_nema_17_torque` |
| 1. The probe's gantry's inertia ratio about 9 | Task 8 `tests/mech/test_sizing.py::test_the_probes_gantry_passes_and_its_inertia_ratio_is_about_9` (8.6 on MOONS' 57g·cm², 9.0 on Trinamic's 54) |
| 2. An open belt on a slide solves its length and passes `belt_ok` | Task 5 `tests/mech/test_belt.py::test_an_open_belt_solves_its_length`; Task 7 `tests/mech/test_belt_ok.py::test_an_open_belt_on_a_slide_passes_belt_ok` |
| 2. A belt leaving a 20T at a right angle warns at 5 teeth | Task 7 `tests/mech/test_belt_ok.py::test_a_belt_leaving_a_20t_at_a_right_angle_warns_at_5_teeth` |
| 2. F623 idlers on the tooth side warn | Task 7 `tests/mech/test_belt_ok.py::test_f623_idlers_on_the_tooth_side_warn` |
| 2. A closed loop between two shafts snaps to stock | Task 7 `tests/mech/test_belt_ok.py::test_a_closed_loop_snaps_to_stock`; Task 5 `test_belt.py::test_a_closed_loop_is_its_path` |
| 2. `turns` re-solves the band and catches a clamp hitting a flange at the stroke's end | Task 6 `tests/mech/test_belt_motion.py::test_a_clamp_hitting_a_flange_at_the_strokes_end`, `::test_turns_over_the_carriage_re_solves_the_band_and_passes`, `::test_the_band_meets_a_post_on_its_run` |
| 2. `drives` passes the example and warns at 9.5:1 | Task 8 `tests/mech/test_sizing.py::test_drives_warns_at_a_9_5_to_1_inertia_ratio`; Task 10 `tests/test_g2b_discovery.py` builds the help page's axis (drives passes); Task 11 `tests/test_plotter_axis.py::test_it_passes_each_kind_of_check` |
| 2. A Swing plus Follower pen lift reports its travel | Task 9 `tests/mech/test_swing.py::test_a_swing_and_follower_report_the_lift` |
| 2. `turns` over two slides covers the rectangle | Task 9 `tests/mech/test_two_axes.py::test_two_slides_cover_the_rectangle` |
| 2. `Rod(...).at(..., axis="+y")` lies along y | Task 4 `tests/core/test_at_axis.py::test_a_rod_laid_along_y_lies_along_y` |
| 3. `aicad catalog gt2` and `sg90` find the parts | Task 2 `tests/parts/test_drive_catalog.py::test_aicad_catalog_gt2_and_sg90` |
| 3. `aicad help belts` exists | Task 10 `tests/test_g2b_discovery.py::test_aicad_help_belts`, `::test_the_mcp_serves_the_page` |
| 3. A `turns` touch at the first step suggests `rides=` | Task 10 `tests/test_g2b_discovery.py::test_a_touch_where_they_are_built_suggests_rides` |
| 4. The after-probe | Task 12 `plotter-probe-after/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1 parts: GT2 pulleys (16T/20T, 5mm bore, 6/9mm; PD, OD, flange, face; hub, grub screws as `set_screw` ports; ports `bore`, `belt`, `grub_a/b`): Tasks 2, 3. Idlers (toothed, smooth, bearing stacks, `mech.Idler`): Tasks 2, 3, 5 (Decision 7: no `as_idler=`). Belt data (pitch, 1.38/1.52, tooth, EA, mass with its conflict, Gates tension tables, SDP/SI note, stock lengths): Task 2. Servos (body, tabs, holes, shaft, spline, stall, speed, mass, range; the tab spread; horn styles assumed; ports `tabs`, `shaft`, the horn's `tip`): Tasks 2, 3 (Decision 9). Feet (Bumpon table, Keystone 720–729; port `base`): Tasks 2, 3. Boards (four, outline, holes, envelope, assumed Ø3.2; `mounting`, `top`): Tasks 2, 3. NEMA torque (holding by length, current, resistance, inductance, rotor inertia, the pull-out table; `Nema(17, 40, torque=, inertia=)`): Tasks 2, 3. Catalog words and "place it:": Task 2 (tests `gt2`, `pulley`, `idler`, `belt`, `servo`, `sg90`, `foot`, `bumper`, `board`).
  - §2 belts: declaration, wraps and senses, open/closed: Task 5; pitch-line solving (PD/2, smooth back OD/2 + t − ph, tangents, wraps from tangents, teeth in mesh, open length + 2 clamps to an even mm, closed snapped within the tensioner's reach and Table 11, span directions): Tasks 5, 7; the band (a child, process none, swept): Task 5; motion (`pair_relation("belt")`, a Slide driven, re-solved under `turns`, swept against all but wraps and clamps): Task 6; `belt_ok`'s table row by row: Task 7 (the "clamps clear of flanges" row is the swept band's and the carriage's sweep: Task 6); the tensioner as a `Slide`, its travel read from its range: Tasks 5, 7; `hole.belt_clamp` (toothed, plain, the port at the pitch line): Task 7.
  - §3 units (exponent vector, base mm g s, readable printing in the checks, compatibility, masses printed as today): Task 1 (Decisions 1–3); `mass(part)` and `part.mass`: Task 8; `drives` (load, friction per bearing kind, required vs pull-out, inertia ratio with fixes, belt pull vs Gates x K_TM, stall info, verdicts): Task 8 (Decisions 23, 24); `sag` (both bounds, self-weight, limit, span from supports): Task 8 (Decision 25); `lifts` (0.5 x stall, preload warning, EMSL): Tasks 8, 9 (Decision 26); racking info (the yaw moment as radial load on the bushings against an LM8UU's rating, h/L for plain bushings, the span against 1m): Task 8 (`_racking`, `test_a_gantry_on_two_rods_reports_its_racking`); the record (formula, inputs with provenance, safety factor, demand, capacity, margin, verdict, caveats): Tasks 7, 8 (Decision 19 for where it prints).
  - §4 motion: `Swing` and `Follower`: Task 9; two axes and `reach(at=[...])`: Tasks 9, 10 (Decision 31); touching by design and the `rides=` hint: Task 10 (Decision 34); `reach` targets: Task 10 (Decision 33).
  - §5 `.at(axis=)` and `aicad help frames`: Task 4.
  - §6 `aicad help belts`: Task 10; the skill's items, recipes and pointers: Task 11; `examples/plotter_axis`: Task 11.
  - §7 codes: `bad-belt` (Task 5); `bad-part` for the new lookups (Task 2); new checks fail as ordinary checks, their warnings allowable codes (Tasks 7, 8).
  - §8 out of scope: nothing here builds bevels, sheet metal, FEA, CoreXY, wiring or the probe's small stuck points.
  - §9: the table above.
- **Placeholders.** Tasks 1–10's code ran while planning (a copy of `src/` with the earlier tasks applied: Measured 3 and each task's note); what only a build can settle is named with its rule: Task 11's recipes for the tensioner and the example's layout ("adjust any number the build disagrees with so every check passes, and say so"); Task 12's after-probe.
- **Type consistency.** The same in every task: `Quantity(value, dim)` with the new dims; `PulleySpec` (`teeth, belt, bore, pd, od, face, flange_d, flange_t, hub_d, hub_l, grub_z, grub`), `IdlerSpec` (`teeth, belt, bore, od, face, flange_d, flange_t, bores`), `BeltSpec` (`width, pitch, thickness, tooth_h, pitch_offset, ea, mass_per_m, mass_per_m_alt, t_min, t_general, sdp_working, breaking, rated`; `.pitch_height`, `.rated_for(n)`), `ServoSpec`, `HornSpec` (`style, arm, width, thickness, hub_d, hub_h`; `.arms`), `FootSpec`, `BoardSpec` (`.pattern()`), `MotorTorque` (`holding, rotor, current, resistance, inductance, pullout, source`; `.pullout_at`, `.available`), `Factor`; `Pulley`, `Idler`, `Servo`, `ServoHorn`, `Foot`, `Board` and their ports (`bore`, `belt`, `grub_a/b`; `bore`, `belt`, `top`; `tabs`, `shaft`, `base`; `hub`, `tip`; `base`, `screw`; `mounting`, `top`, `bottom`); `axis_frame`, `Placement.axis/axes`, `Frame.placed(..., axes)`; `Belt(wraps, *, ends, closed, width, tensioner, lockable)` (`.wraps .ends .closed .spec .tensioner .lockable .source .wrap_parts .end_owners`, `solved_by_owner`), `Wrap(parts, sense, spec)`, `WrapSpec(kind, teeth, od, pd, face, flanged, flange_h, loaded, label)`, `BeltError`; `belt_path` (`Circle2, Point2, Span2, Arc2, Path2, solve, tangent, crossing, wrap_degrees, teeth_in_mesh, PathError`); `kernel.belts` (`Plane, End, Solved, wrap_frame, end_exits, solve_belt, band_shape, band_built, band_step`); `RigidSweep(..., belts, swing, followers)`; `CheckResult.warns/.inputs`, `Input`, `BeltRule`, `belt_ok`, `RULES`, `measure_belt_rule`, `tensioner_moves`; `hole.belt_clamp(width, teeth, *, length, along, teeth_on)`, `clamp_pitch_offset`, `CLAMP_DEPTH`, `belt_clamp_tool`, `is_clamp_tooth`; `mass`, `MassReader`, `Drives/Sag/Lifts`, `drives/sag/lifts`, `torque_text`; `Rotate`, `Composed`, `combine`, `Swept`, `Swing`, `Follower`, `_swing_stroke`, `_followed`, `_swept`, `FOLLOW_TOL`; `SCREW_HOLES`, `_far_end`, `_as_built_hint`; `belts_text`, `BELT_EXAMPLE`, `BELTS_URI`; codes `bad-belt`, `belt-mesh`, `belt-idler`, `belt-face`, `belt-tensioner`, `inertia-ratio`, `servo-preload`, `rod-sag`.
