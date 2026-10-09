# G2a: helices (threads, worms, helical gears and racks) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give aicad two exact helical features in the core (`Extrude(..., twist=)` and `HelicalSweep`, robust against OCCT-043 by construction and by a volume guard), modelled threads (`aicad.thread`, `Thread`, `hole.tapped(modelled=)`, `threads_mate`), and the mech kit's helical and herringbone gears, worm pair, rack and gear trains, each proved over its motion, so an agent builds the probe's worm-driven slide with no gear, rack or thread maths of its own.

**Architecture:** The core gains a `twist` on `Extrude` (a `MakePipeShell` with a straight spine and an auxiliary helix: exact helicoids) and the `HelicalSweep` feature (a Frenet `MakePipeShell` of a profile drawn in the axial half-plane, clipped 0.01mm inside the body's axial range, its boolean checked against the profile's Pappus volume and rebuilt per turn when the check fails), both in `src/aicad/kernel/helix.py` and `kernel/sweeps.py`. `aicad.thread` is pure (`ThreadSpec`, `Thread`, `threads_mate`); the kernel builds a `Thread` and a modelled tapped hole with the same helical machinery and an exact analytic guard (`kernel/threads.py`), and measures `threads_mate` by rigid rotations of the evaluated solids (`kernel/thread_checks.py`). The mech kit stays pure: `GearSpec` gains a helix through transverse equivalents (every G1 formula unchanged at 0deg), `WormPair`/`WormSpec`, `RackSpec`, `Train`, the parts `Worm`, `WormWheel`, `Rack`; `RigidSweep` gains a motion in a unit's own frame (`Spin`), so `turns` takes any pair and a train.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `BRepOffsetAPI_MakePipeShell`, `Geom_CylindricalSurface`/`Geom2d_Line` helices, `BRepAlgoAPI_*`, `BRepExtrema_DistShapeShape` with `SetMultiThread`), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-09-aicad-g2a-helices-design.md` (approved 2026-10-09; binding). The probe: `docs/superpowers/practice/g2-probe/project/REPORT.md` and its model `parts/` (`gears.py`, `helix.py`, `slide_parts.py`, `slide.py`). Research: `docs/superpowers/research/research_notes/Gears II and threads in CAD/` (`helical_and_threads.md`, `worm_helical_rack.md`, `g1_gears_report.md`, experiments in `helical_experiments/`). `docs/superpowers/occt-issues.md` OCCT-043. Models for style: the G1 plan `docs/superpowers/plans/2026-10-07-aicad-g1-gears.md` and the L1 plan `docs/superpowers/plans/2026-10-08-aicad-l1-layout-measure.md`.

## Measured while planning (2026-10-09, OCCT 8.0.1, `uv run python tools/quiet.py`)

The probe's own cases, built in raw OCP the way this plan builds them (scripts in the planner's scratchpad, not kept; each figure below is what a task's test pins or what a decision rests on):

- **Twisted extrude** of `mech.gear_sketch(GearSpec(20, 1.5mm))`, 8mm, twisted 11.12deg (straight spine, helical auxiliary spine, `SetMode(aux, CurvilinearEquivalence=False, BRepFill_NoContact)`): 0.051s, valid, volume = area × depth to 1.75e-5 relative, every side face one `Generated` face per sketch edge (160 of 160), `FirstShape`/`LastShape` the ends, sampled side points within 4.9e-5mm of the untwisted section; the probe's wheel (30 teeth, 2.18deg): 0.063s, 1.3e-7mm. With `CurvilinearEquivalence=True` (build123d's `Solid.sweep(mode=wire)`): 5.5 to 7.7s and 0.031mm off on the wheel. A hub cylinder fused on: 0.10 to 0.13s, one valid solid, the volumes adding exactly.
- **Helical sweep**, the M10x1.5 ISO tooth thinned 0.2mm (`[fits] thread`), Frenet `MakePipeShell`, on a 30mm core of radius D1/2 − 0.2: the sweep 0.009s; its volume 303.775mm³ against Pappus (area × centroid radius × swept angle) 303.774mm³; sampled flank points within 2.1e-5mm of the analytic helicoid.
  - Clipped inside the core's axial range (0.01mm margin), fused at 24 seam phases (15deg steps): 24 of 24 give 1775.2mm³, one solid, 1.7s each.
  - The same tooth crossing both end faces: wrong at many phases (not done; 2 solids; 325mm³, the core lost), and 6 of the wrong results passed a guard that compared the result with the boolean's own material reading: a crossing tool cannot be guarded by booleans.
  - A nut (8.4mm, bore D1 + 0.4mm), the groove clipped inside: 24 of 24 give 1553.9mm³. Crossing: three different volumes, each passing the boolean-material guard. Crossing through 90deg countersunk mouths: not done at some phases.
  - Per-turn solids (one sweep per turn, a compound), crossing both faces: 24 of 24 consistent (nut 1541.3mm³, core 1818.4mm³), about 2.1s per pair.
  - Groove clipped inside, then 90deg countersinks cut at both faces: 24 of 24 give a 75.46mm³ groove and a 1409.88mm³ nut, one valid solid.
  - 20 turns (30mm): sweep 0.010s, fuse 1.28s, volume of the result 0.04s, validity 0.005s; a boolean material reading (tool − core) would add 0.66s.
- **Mating** (that nut against a 15mm M10 screw through it, both at clearance c, rotated about the axis in 10deg steps, `BRepExtrema_DistShapeShape` of the two solids): c = 0.2mm: clear from 240 to 340deg (11 samples: a 100deg window), the gap peaking at 0.193mm; c = 0.1mm: 270 to 310deg (40deg); c = 0: 0 at every phase. 36 phases took 53s single-threaded, 7.3s with `SetMultiThread(True)`.
- The inside-clipped internal thread leaves, at each face, an unthreaded lip of the nut up to about 1.2mm deep over about 290deg of arc where the groove would have continued; a screw passing through meets it at every phase. The countersinks remove it.

## Decisions made while planning

Where the spec is open, or conflicts with the code, this plan decides (each consistent with the spec's principles: G1's layers, one exact helical primitive, robust by construction, a pair proved over its motion):

1. **The twist's route is `MakePipeShell` with `CurvilinearEquivalence=False`.** The spec names the straight spine and auxiliary helix; with equivalence on (build123d's default) the sweep is 100 times slower and 0.03mm off (measured above).
2. **A positive twist turns the section right-handed about n** (counterclockwise seen from the n side): a right-hand helix. An `Extrude`'s `end` frame is turned by its twist, so a sketch `.on(x.end)` continues the section: a herringbone is `Extrude(s, w/2, twist=t/2)` then `Extrude(s.on(first.end), w/2, twist=-t/2)`.
3. **`twist` is for an add `Extrude` only, without `taper`.** A twisted cut, or a twist with a taper, is `bad-feature-args` (no G2a part needs either; helical rings are out, Decision 19).
4. **`HelicalSweep` is anchored to its drawn profile.** The profile is drawn in the half-plane at the frame's +u (u the radius, v along n); the solid is the screw-symmetric sweep of that profile (pitch per turn, hand), restricted to the run `[0, length]` along +n for an add and `[-length, 0]` for a cut, then to the body's material along the axis in the annulus the profile sweeps, shrunk by 0.01mm at each end (the spec's margin). So clipping never moves the phase: a worm or thread phased by its profile stays phased.
5. **`HelicalSweep` takes `starts=1`** (copies turned 360deg/starts), for multi-start worms; its own refusals are `bad-feature-args` (a profile reaching the axis, longer along the axis than the pitch per start, placed, not a Sketch; a bad pitch, length, hand or starts). `bad-thread` is `aicad.thread`'s.
6. **The volume guard, exactly.** V_t, the tooth's analytic volume, is Pappus: the profile's area × its centroid's radius × the swept angle, × starts. The tool's own volume must be V_t within 1% (else the sweep itself is wrong). Then:
   - a kit thread (`Thread`, a modelled tapped hole) knows its stock, a coaxial core or bore: the body's volume change must equal the analytic volume of the profile beyond the core (or bore) radius within 1%, and the solid count must not change. It replaces `ops._require_sound` for those booleans, whose material reading would cost another boolean (0.66s of a 20-turn thread's 2s budget, measured).
   - a plain `HelicalSweep`: `_require_sound` runs as for any fuse or cut (it now returns its material reading), then the body's change must equal that material within 1% of V_t, the material lie in [−1%, 101%] of V_t, and the solid count not change.
   Any failure, of the guard or of the boolean (`feature-failed`, `invalid-solid`), rebuilds the tool as per-turn solids and retries once; a second failure is `feature-failed` naming the guard and both readings (an `invalid-solid` on the retry is raised as itself: the tool does not touch the body).
7. **Internal threads stay inside, and their mouths are countersunk.** A modelled tapped hole cuts its bore, then its groove clipped inside the material along its axis, then a 90deg countersink at each open end from D + 2c + 2P down to the bore (P deep at the major diameter), tagged `seat`. Without them a screw cannot enter (the lip above); a tool crossing the faces is wrong at some phases even through countersunk mouths; groove-then-countersinks was right at 24 of 24 phases. The thread's engagement counts the countersunk ends, as a nut's height does.
8. **`[fits] thread` is a radial shift per thread** (bd_warehouse's `manufacturing_compensation`, the research's measured window): on FDM the external profile moves c toward the axis (crest and core), the internal one c away (crest and bore). A tapped bore is D1 + 2c and nothing else: `[fits] hole` is not added (the spec's "applied once").
9. **The basic profile, both ways.** A thread is a trapezoid whose half-width at radius r is P/4 − (r − r₂)·tan(flank angle), r₂ the pitch radius, from the major radius down to the basic minor (metric D1 = d − 1.0825P, Tr d − P), plus a 0.05mm foot into the core or bore so the boolean overlaps (bd_warehouse's `interference`). The external core is at the minor diameter (bd_warehouse's choice, stronger than ISO's d3, which the spec leaves out); the internal void is the same trapezoid. Metric: crest P/8 at the major; Tr: 30deg, depth P/2.
10. **`flank_angle` is half the thread angle** (30deg metric, 15deg Tr, as the standards name it); `thread_angle` is the included one (60deg, 30deg).
11. **The FDM floor is `bad-thread`** (spec §5), also for `hole.tapped` below M5 on FDM (today `bad-hole`), and it applies to metric threads (ISO 2904 starts at Tr8). M5 builds with a warning, the new allowable code `printed-thread-small`, at the feature's line.
12. **`hole.tapped(screw, modelled=None)`** takes a `Bolt` (as today) or a `ThreadSpec`. `None`: modelled on FDM, cosmetic elsewhere; `True`: modelled on any process (basic profile, the class 6H named in `explain()`); `False` on FDM: today's refusal (`bad-hole`). A bolt whose data is not a metric size (an inch screw) cannot be modelled: `bad-thread`.
13. **`Thread`'s faces:** `side` (the core between the teeth), `flank` (every tooth face, its run-outs included), `start` and `end` (planar, with nominal frames as an `Extrude`'s), and `bevel` (the 45deg lead-in cones) only with `bevel=True`. Its tooth is clipped to its own core, 0.01mm from each end. It is never a pattern. Its frame is recorded with the drilled frames (`LocalBody.drilled`, keyed by feature path, no cache format change), where `threads_mate` reads its axis.
14. **`threads_mate` measures the threads only:** the distance between the screw part's faces the `Thread` made and the nut part's faces the `Holes` made, so a knob clamped on a nut face does not count. 36 rotations of the screw part about the thread's axis, 10deg apart; the window is the longest run of clear samples (cyclic) less one, × 10deg. Distances use `BRepExtrema_DistShapeShape` with `SetMultiThread(True)`, reading only `Value()` (7.3s against 53s, measured). Its failure (`threads-interfere`) names the window, how many phases overlap, the worst phase (the middle of the longest overlapping run) and the radial clearance to add per side, c_add = max(0, (P·30/360 / (2·tan(flank)) − δ) / 2), δ the pair's two clearances (a 20deg window and one 10deg sample's margin). Coaxial and engagement failures are plain check failures; same-thread is checked analytically.
15. **Engagement** is the overlap, along the common axis, of the `Thread`'s length and the tapped hole's material: at least 0.8·d, labelled typical (the spec's judgement).
16. **Helical gears by transverse equivalents.** A helical `GearSpec` computes every G1 formula with m_t = m_n/cosβ, α_t = atan(tan α_n / cosβ), x_t = x_n·cosβ, h_a,t = h_a·cosβ, h_f,t = h_f·cosβ (so x_t·m_t = x_n·m_n): KHK's helical formulas, and exactly G1's at 0deg. `backlash` is the transverse thinning at the pitch circle; the flank gap is (b_a + b_b)/2·cos α_t·cos β_b, tan β_b = tanβ·cos α_t. Contact ratio stays the transverse one (the overlap ratio is not added: conservative).
17. **A spur `GearSpec` is unchanged everywhere a user sees it:** its label, checks list, `to_plain()` keys and `Mesh` messages. `helix_angle`, `hand` and `herringbone` appear in `to_plain()` and the label only when the helix angle is not 0. Adding fields changes every gear's cache key once (a rebuild, not a behaviour change).
18. **`helix_angle` is 0 to 45deg; `herringbone=True` needs one above 0.** On FDM a passing check notes a helix angle above 30deg (above 45deg cannot be given, so a herringbone never warns).
19. **No helical rings in G2a:** an internal `GearSpec` with a helix angle is `bad-gear` (the spec names only external helical pairs; a twisted cut is not built, Decision 3).
20. **A helical `SpurGear` twists from its bottom face** (its section at z = 0 is `gear_sketch` at turn 0), so `Mesh.pose_b` holds for two gears standing on one plane whatever their widths; a herringbone's second half starts `.on(first.end)` with the opposite twist.
21. **The worm pair's layout.** `Worm` and `WormWheel` have their origins at their centres (the worm's mid-length on its axis; the wheel's mid-plane on its axis, its twist centred there), so the layout needs no lengths: the wheel at the layout's origin, axis +z, mid-plane z = n; the worm's axis the line at `centre_distance` in direction `at`, running along `at + 90deg`. `pair.worm_frame(at=0*deg, n=0*mm)` makes that frame (a `Datum.frame`, u toward the wheel); `pair.pose_wheel(worm_angle, at=0*deg, n=0*mm)` is the wheel's Pose, turned `at + 180deg/z₂ − h·(z₁/z₂)·worm_angle` (h = +1 right hand, −1 left): at worm turn 0 a thread is centred on the line to the wheel's centre, at the mid-plane, facing a tooth space. Each sign is confirmed by `meshes` on a built pair (Task 7).
22. **The worm's axial flank angle is α_x = atan(tan α / cos γ)** (KHK's axial system), the wheel's transverse pressure angle, so the mid-plane is an exact rack-and-gear section. The wheel is unshifted; its `GearSpec` has normal module m_x·cosγ, so its transverse module is m_x (the spec's).
23. **`self_locking` at 6.12deg is `"possible"`.** The spec's bands (below 4deg likely, 4 to 11deg possible, above 11deg no) are binding; its example comment `"likely"` for the same pair contradicts them.
24. **`WormPair` and `RackSpec` are frozen values with a `kind`** (`"worm"`, `"rack"`), so they are Part params (`Worm(pair, length)`) and key the build cache by value, as `GearSpec` does. `Mesh` and `Train` are not params.
25. **The rack.** `RackSpec(module, pressure_angle=20*deg, helix_angle=0*deg, hand="right", backlash=None, addendum=1.0, dedendum=1.25)`, `RackSpec.of(gear_spec)` (the rack a pinion meshes with; `Rack(spec)` accepts either). `Rack(spec, length, height, width=8*mm, segments=1)` is an `Assembly` of `piece_0 ... piece_{n-1}` (`RackPiece` parts), drawn in its own frame: the pitch line on +x at y = 0, teeth toward +y, z from 0 to `width`, a tooth space centred at x = 0 and every transverse pitch; `height` runs from the back face to the tooth tips; pieces are cut at space centres (a whole number of pitches each), so their teeth stay in phase. Its `pitch` port is a `Datum.frame` on the pitch line at x = 0. A helical rack is a ruled two-section `Loft` sheared by width·tanβ along +x for a right-hand pinion (its flat sides are exact planes). `rack-longer-than-bed` is a passing check's warning note (the spec lists no code for it).
26. **A rack pair's `pose_b(angle_a, at)`:** the rack turned `at + 90deg` (its +x along the pinion's motion at the contact), its origin at the pinion's centre + (r + x·m_n) toward `at` + r·(angle_a − at) along its +x (r the pinion's transverse pitch radius): the space at x = 0 faces a pinion tooth when angle_a = at. Exact; `travel_per_turn` = π·m_t·z.
27. **`RigidSweep` gains `Spin(turn, shift)`,** a unit's motion in its own frame (turned about its own z through its own origin, then shifted along its own axes); G1's planar motions are unchanged. The new `turns` moves each member by its change from the built state, so it needs no start angle; labels read `+12deg` (`worm +12deg`).
28. **`turns(first, second, mesh=None, *, ...)` dispatches on `second`:** a `Planetary` is G1's call, unchanged; a `Train` is `turns(self, train)`; otherwise a pair `turns(a, b, mesh)`. Default `over` is one mesh period of the driving member: 360deg/z_a for gears and a rack (one rack pitch), one lead (360deg) for a worm.
29. **`Train(links, same_shaft=())`:** a link is `(pair, a, b)` or `(pair, a, b, at)`; `same_shaft` items `(x, y)` or `(x, y, n)`. Members are child parts. It propagates motion from the first link's `a` (the input, an angle): `motion(member, input)` (deg, or mm for a rack), `input_for(member, motion)`, `ratio` (the last member's motion per input turn: a length for a rack, a float of turns otherwise), and `poses(input)` (`{member: Pose}`, each from its link's own placement: `pose_b`, `pose_wheel`, the input `Pose(0, 0, 0, input)`, a same-shaft member at its partner's (u, v), n + its offset and turn). A worm input is placed `.on(pair.worm_frame(), turn=poses[worm].turn)`.
30. **The `threads-available` hint** fires when a user part file draws a `Loft(` or `Sketch.path(`, names a thread designation of M5 or larger (`M10`, `M10x1.25`, `Tr10x2`) and says "thread" in its prose, and no loaded file imports `aicad.thread`, `Thread` or uses `hole.tapped`: `M3` alone in an enclosure with a path sketch is a screw, not a thread to model.
31. **`examples/slide` is the slide's drive and clamp:** a worm on its own axis, the wheel and the pinion on one shaft, a rack, a train, and an M10 thumb screw in a printed nut with `threads_mate`. The probe's housing, rail and motor carry no G2a vocabulary and are left out.
32. **No new catalog bolts.** `hole.tapped` takes `thread.metric("M10")` directly, and `thread.nut_hex` gives ISO 4032's nut; the probe's hand-made `Bolt` for M10 is not needed for a thread.

## File structure

- `src/aicad/core/features.py`: `Extrude(..., twist=)`; `HelicalSweep` (Placeable).
- `src/aicad/kernel/helix.py` (new): `helix_wire`, `straight_wire`, `meridian`, `profile_area`, `axial_range`, `swept_tool`, `pappus`, `join` (and the guard's `_combine`, `_check`); `MARGIN = 0.01`, `VOLUME_TOL = 0.01`. `kernel/evaluate.py`'s `_apply_helical` and `_apply_thread` call it.
- `src/aicad/kernel/sweeps.py`: `twisted_prism`.
- `src/aicad/kernel/ops.py`: `extrude(..., twist=)`; `fuse(..., sound=)` and `cut(..., sound=)`; `_require_sound` returns its material reading; `DERIVED_ROLES["helical"]`, `["thread"]`.
- `src/aicad/kernel/evaluate.py`: `_placed_frames(..., turn=)`, twist passed through, `_apply_helical`, `_apply_thread`, `_DERIVED_OPS`.
- `src/aicad/thread/` (new, pure): `__init__.py`, `spec.py` (`ThreadSpec`, `ThreadForm`, `NutHex`, `metric`, `trapezoidal`, `nut_hex`, `ThreadError`), `feature.py` (`Thread`), `mate.py` (`threads_mate`), `help.py` (`threads_text`).
- `src/aicad/kernel/threads.py` (new): `form_for`, `add_tooth`, `bevel`, `tapped_threads`.
- `src/aicad/kernel/thread_checks.py` (new): `measure_threads_mate`.
- `src/aicad/hole/make.py`, `src/aicad/hole/spec.py`, `src/aicad/hole/help.py`, `src/aicad/kernel/holes.py`: modelled tapped holes.
- `src/aicad/profile.py`: `Profile.thread_clearance`, `[fits] thread`, `thread_clearance_for()`.
- `src/aicad/checks.py`: `Spin`, `ThreadsMate`.
- `src/aicad/kernel/measure.py`: `Spin` in `_motion_trsf`; dispatch of `ThreadsMate`.
- `src/aicad/kits/mech/`: `spec.py` (helical `GearSpec`), `mesh.py` (helical and rack pairs), `worm.py` (new: `WormSpec`, `WormPair`), `rack.py` (new: `RackSpec`), `parts.py` (`SpurGear` helical/herringbone, `Worm`, `WormWheel`, `Rack`, `RackPiece`), `checks.py` (`meshes` and `turns` generalised), `train.py` (new: `Train`), `help.py`, `__init__.py`.
- `src/aicad/diagnostics.py`: `bad-thread`, `threads-interfere` (stopping), `threads-available` (advisory), `printed-thread-small` (allowable).
- `src/aicad/_build.py`: `_thread_hints`.
- `src/aicad/tree.py`, `src/aicad/reference.py`, `src/aicad/__init__.py`, `src/aicad/cli.py`, `src/aicad/mcp_server.py`: twist and the new features in the tree and the reference; exports; `aicad help threads`, `aicad://reference/threads`.
- Skills: `src/aicad/skills/designing-for-fdm/` (SKILL.md, `resources/numbers.md`, `resources/sounds-like.md`), `src/aicad/skills/fitting-parts/SKILL.md`, `src/aicad/skills/machining-parts/resources/decisions.md`.
- `examples/slide/` (new): `project.toml`, `.gitignore`, `parts/slide.py`.
- Docs: `README.md` (the features table; Gears and Threads sections), the main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.4, §4.2, §6, §10), `docs/superpowers/occt-issues.md` (OCCT-043 handled; new entries as found), the roadmap, the G2a spec's Outcome (Task 11).
- Tests: `tests/helix/` (new: `__init__.py`, `parts.py`, `test_twist.py`, `test_helical_sweep.py`), `tests/threads/` (new: `__init__.py`, `test_spec.py`, `test_thread.py`, `test_tapped.py`, `test_mate.py`, `test_discovery.py`), `tests/mech/` (`test_helical.py`, `test_worm.py`, `test_rack.py`, `test_train.py`, new; `test_discovery.py` extended); edits listed per task to `tests/test_profile.py`, `tests/holes/test_spec.py`, `tests/holes/test_kernel.py`, `tests/test_meta.py`, `tests/test_m2c_examples.py`.

## Global Constraints

From the spec (verbatim):

- "**G1's layers, extended.** Values (specs) carry the formulas, pairs (`Mesh`) own placement, phase and checks, and parts are ordinary aicad parts. Nothing new is computed by hand."
- "**One helical primitive in the core, exact.** Threads and worms are a profile swept along a true helix. Helical gears are a profile twisted along a straight axis. There is no lofted or faceted approximation."
- "**Robust by construction (OCCT-043).** A helical tool never crosses its stock's end faces, and every helical boolean's volume is checked."
- "**A mating pair is proved over its motion,** not at one pose."
- Twist: "The section turns uniformly by `twist` over `depth` about the sketch's n axis through its origin." "The surfaces are exact helicoids: a constant lead of depth·360°/twist. They are made by `MakePipeShell` with a straight spine and an auxiliary helical spine. It is not a loft." "Its faces keep `Extrude`'s roles: `start`, `end`, `side`, and `side[key]` per sketch edge." "`twist=0` is today's extrude. A twist above 360° over the depth is refused (`bad-feature-args`) as not what a gear means."
- HelicalSweep: "A closed profile drawn in a half-plane through the axis, with u radial and v axial, at radius > 0. It is swept along a helix of `pitch` (axial advance per turn) for `length` along the axis." "Placed `.on(face)` like any feature: the axis is the face frame's n through its origin." "It adds by default; `cut=True` cuts." "`flank` (all helical faces) and `ends`."
- "**Robustness (OCCT-043).** The builder clips the sweep strictly inside the target body's axial range at the axis, keeping a 0.01mm margin."
- "**The volume guard.** After the boolean, the result's volume must match the analytic tooth volume within 1%, and the solid count must not change. Otherwise the swept tool is rebuilt as per-turn solids, bd_warehouse's method, and retried. If that also fails, the feature fails with `feature-failed`, naming the guard."
- Threads: "ISO 68-1: H = 0.866P, pitch diameter d2 = d − 0.6495P, internal minor D1 = d − 1.0825P." "The ISO 262 coarse pitches: M3 0.5, M4 0.7, M5 0.8, M6 1, M8 1.25, M10 1.5, M12 1.75, M16 2, M20 2.5." "Trapezoidal: 30°." "Every number carries its source, as M6a's catalog does. Values the research marked as search-summary only, such as d3 and the 6g/6H deviations, are not used: printed threads take the basic profile plus clearance."
- "**FDM clearance.** A new key, `[fits] thread`, gives the clearance per side (default 0.2mm ...). On an FDM part the external thread is thinned by it and the internal one widened by it. Any other process takes the basic profile and names the tolerance class to put on the drawing (6g/6H)."
- "**FDM size floor.** A metric thread below M5 is refused on FDM, as "printed threads below M5 do not hold; use hole.insert(...) or a pilot". M5 itself is allowed with a warning that M6 and up print reliably."
- "`Thread(t, length).on(face)`, with an optional `bevel=True` (45° lead-in at both ends). It adds a threaded cylinder of the thread's major diameter standing on the face: a core at the minor diameter plus a `HelicalSweep` of the tooth. Its faces are `side`, `flank`, `start` and `end`."
- "`hole.tapped(...)`, M6a's spec, now cuts a modelled thread on an FDM part, where today it is refused: the bore is at the internal minor diameter plus clearance; the thread is a `HelicalSweep(cut=True)`; `Holes(hole.tapped(M10, modelled=True))` makes the choice explicit on any process; `hole.tapped` stays cosmetic on a non-FDM part unless `modelled=True`."
- "**Nut stock.** `thread.nut_hex(t)` gives the ISO 4032 hex size for a printed nut's outline (M10: 16mm across flats, 8.4mm thick)."
- threads_mate: "It takes a `Thread` feature of one direct child and a tapped `Holes` of another. It checks: 1. **Coaxial within 0.05mm and the same thread.** ... 2. **Engagement at least 0.8 × d.** This is aicad's judgement for printed nuts, labelled typical. 3. **A zero-overlap window.** Over one pitch of the screw's rotation, sampled at 36 phases with rigid transforms (G1's `RigidSweep` machinery), the overlap must be zero over a window of at least 20°. The failure names the worst overlap and the clearance to add." "The screw's assembled phase need not be computed: the check searches it."
- Helical gears: "For a helical gear, `module` is the **normal module** ... Pitch diameter is z·mn/cos β, and the spec exposes `transverse_module` and `transverse_pressure_angle` (atan(tan α / cos β))." "`SpurGear(spec, width)` extrudes it with `twist = width·tan β / r_pitch` (radians), or two halves of opposite twist for a herringbone." "The two need equal normal modules and equal helix angles of opposite hand (external). The centre distance uses the transverse quantities. A mismatch is refused with the fix ("b needs hand='left'")." "A helix angle above 30° on an FDM gear warns: the overhang under the teeth. Herringbone gears up to 45° are allowed, since each half prints from the middle out."
- Worm: "`module` is the worm's **axial module** (KHK's convention). d1 = z1·mx/tanγ, d2 = z2·mx, a = (d1 + d2)/2. The wheel's helix angle equals the lead angle, with the same hand." Self-locking: "`"likely"` below 4° (KHK); `"possible"` from 4° to 11° ...; `"no"` above 11°. The help says it is never guaranteed." "The wheel is non-throated." "`mech.Worm(pair, length, bore=None)` is a core plus a `HelicalSweep` of the worm's axial tooth: a trapezoid at the pressure angle, addendum 1·mx, dedendum 1.25·mx, thinned by backlash." "`mech.WormWheel(pair, width, bore=None)` is a twisted `SpurGear` of `pair.wheel`." "**FDM:** module ≥ 1.0 (G1's rule). A lead angle under 3° warns that the worm's thread overhangs a lot when printed with its axis vertical."
- Rack: "Addendum 1·m and dedendum 1.25·m on the pitch line, pitch π·m, flanks at α, each tooth thinned by the backlash. Its pitch line is the rack part's `pitch` port. A helical rack is a straight shear of the profile, for a helical pinion." "The pinion's centre sits m·z/2 above the pitch line (plus shift·m). `pose_b` is exact." "A rack longer than the bed (`[fdm] build_volume`) warns `rack-longer-than-bed`, and `Rack(..., segments=n)` splits it into n printable pieces with matched tooth phase." `m.travel_per_turn` is "pi·m·z".
- Motion: "`mech.meshes(a, b, mesh)` and `mech.turns(...)` (G1) generalise from the planetary to any `Mesh` (spur, helical, rack) and to a `WormPair`. `mech.turns(a, b, mesh, over=…, steps=n)` checks no interference at n samples of the driving member's motion, by rigid transforms of the built solids. It needs no rebuild and no parameter sweep. The default `over` is one mesh period: one tooth for gears, one pitch for a rack, one lead for a worm." "`mech.Train([...])` chains pairs that share a shaft".
- Discovery: "`aicad help gears` gains helical, herringbone, worm, rack and train sections, with built snippets." "`aicad help threads` is new: specs, the clearance, the size floor, `Thread`, `hole.tapped(modelled=)` and `threads_mate`." "designing-for-fdm and fitting-parts replace "aicad has no threads" and the hand thread advice." "`examples/slide` is the probe's slide built with the vocabulary: a worm pair, a rack, a train, a thumb screw and a nut with `threads_mate`." "A `gears-available`-style hint, `threads-available`, fires on a `Loft` or `Sketch.path` in a file that names a thread designation ("M10", "Tr10")."
- Error codes: "**`bad-gear` (existing).** New messages for helical mismatches, worm and rack misuse." "**`bad-thread` (new).** An unknown designation, a size below the FDM floor, or a profile that doesn't fit its stock." "**`gear-interference` (existing).** Now also raised by the generalised `turns`." "**`threads-interfere` (new).** A `threads_mate` with no zero-overlap window." "**`feature-failed` (existing).** Now also a `HelicalSweep` volume guard that fails after the per-turn retry."
- Out of scope (spec §6): G2b (bevel gears, GT2/timing pulleys and belts); a throated (enveloping) worm wheel; cosmetic thread callouts on drawings; UNF, BSP and NPT tapers; springs and augers as kit parts; load ratings and efficiency; a generic parameter-sweep check.
- Success criteria (spec §7) are pinned by the tests named in "Success criteria → their tests or evidence" at the end.

Project rules:

- **Purity:** `aicad.kits.mech` and `aicad.thread` are pure Python and never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE` holds `aicad.kits`; Task 3 adds `aicad.thread`). `aicad.checks`, `aicad.core`, `aicad.profile` stay pure. Kernel work goes in `src/aicad/kernel/`.
- **Old behaviour:** unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. If a test outside the list fails, the change is wrong, not the test (stop and report).
- **Errors:** every refusal is an `AicadError` with a code, at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2, in the task that introduces it (`tests/test_meta.py`).
- **Units:** lengths are `Quantity` (`mm`), angles `deg`; internals compute in floats (mm, radians) and return Quantities.
- **Interfaces:** the CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT:** run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: OCCT-044), with its Index row, in the same commit as its guard; OCCT-043 moves to `handled` in Task 2.
- **Tests:** run with `uv run pytest <files> -q`, targeted files only. Only one full suite in the milestone (about 20 minutes): the controller runs it in Task 11. Never run two suites at once; sweep stray python processes of your own afterwards (`pgrep -fl python`).
- **Size caps:** each `SKILL.md` stays at 130 lines or fewer (`tests/test_skills.py:102`; designing-for-fdm is 107 lines today, fitting-parts 114).
- **Commits:** local only, never push, on branch `g2`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 11), no scored harness.

## Names used in every task

| name | where | what |
|---|---|---|
| `Extrude(sketch, depth=None, taper=0*deg, cut=False, twist=0*deg)`; `.twist` (float deg) | `aicad.core.features` | Task 1 |
| `twisted_prism(feature, sf, depth, twist, *, index=None) -> TaggedShape` | `aicad.kernel.sweeps` | Task 1 |
| `helix_wire(origin, axis, x_dir, radius, pitch, s0, s1, *, right=True) -> TopoDS_Wire`, `straight_wire(origin, axis, length)` | `aicad.kernel.helix` | Task 1 |
| `HelicalSweep(profile, pitch, length, hand="right", cut=False, starts=1)`; `.profile .pitch .length .hand .cut .starts .placement`; roles `flank`, `ends` | `aicad.core.features` | Task 2 |
| `MARGIN = 0.01`, `VOLUME_TOL = 0.01`, `meridian(frame) -> Frame`, `profile_area(sf, frame) -> (area, r_c)`, `axial_range(body, frame, r_lo, r_hi, span=None) -> (lo, hi) or None` (`span` from Task 4), `swept_tool(feature, sf, frame, pitch, right, s0, s1, *, starts=1, per_turn=False, flank="flank", ends="ends", index=None) -> TaggedShape` (the role names from Task 4), `pappus(area, r_c, pitch, s0, s1, starts=1) -> float`, `join(body, feature, build, *, cut, vt, expected=None) -> TaggedShape`, `_combine(body, tool, feature, cut, expected, vt)`, `_check(...)`; `evaluate._apply_helical(feature, body, datums, roles)` | `aicad.kernel.helix`, `aicad.kernel.evaluate` | Task 2 |
| `ops.fuse(a, b, feature, *, sound=None)`, `ops.cut(target, tool, feature, *, sound=None)`; `_require_sound(...) -> float` (the material) | `aicad.kernel.ops` | Task 2 |
| `ThreadSpec(designation, kind, major_d, pitch, hand, source)`; `.thread_angle .flank_angle .depth .pitch_d .minor_d .label`; `.form(external=True, process="fdm", profile=None) -> ThreadForm`; `.profile(external=True, process="fdm", profile=None) -> Sketch`; `metric(name, hand="right")`, `trapezoidal(name, hand="right")`, `nut_hex(t) -> NutHex`, `thread_of(bolt) -> ThreadSpec`, `ThreadError` (`bad-thread`) | `aicad.thread` | Task 3 |
| `ThreadForm(spec, external, crest_r, root_r, clearance, points, tolerance, warning)`; `.sketch`, `.v_span`, `.swept(r_min) -> (area, r_c)` | `aicad.thread.spec` | Task 3 |
| `Profile.thread_clearance` (`[fits] thread`), `thread_clearance_for(profile=None)` | `aicad.profile` | Task 3 |
| `Thread(spec, length, *, bevel=False)`; roles `side`, `flank`, `start`, `end`, `bevel`; `.on()`, `.at()` | `aicad.thread.feature`, `aicad` | Task 4 |
| `form_for(feature, *, external, notes=None) -> ThreadForm`, `add_tooth(body, feature, frame, form, record)`, `bevel(body, feature, frame, form)`, `tapped_threads(result, feature, form, holes) -> TaggedShape`; `evaluate._apply_thread(feature, body, datums, roles, notes, drilled)` | `aicad.kernel.threads`, `aicad.kernel.evaluate` | Task 4 |
| `hole.tapped(screw, modelled=None)`; `HoleSpec.thread_spec`, `HoleSpec.modelled`; `Resolved.thread` (a `ThreadForm` or None) | `aicad.hole` | Task 4 |
| `threads_mate(screw, nut, *, name=None) -> ThreadsMate`; `ThreadsMate(screw, nut)`; `PHASES = 36`, `WINDOW = 20.0`, `COAXIAL = 0.05`, `ENGAGEMENT = 0.8` | `aicad.thread.mate`, `aicad.checks`, `aicad` | Task 5 |
| `measure_threads_mate(node, decl) -> CheckResult` | `aicad.kernel.thread_checks` | Task 5 |
| `GearSpec(..., helix_angle=0*deg, hand="right", herringbone=False)`; `.transverse_module`, `.transverse_pressure_angle`, `.base_helix_angle`, `.twist(width) -> Quantity`, `._t()` | `mech/spec.py` | Task 6 |
| `WormSpec`, `WormPair(module, starts, wheel_teeth, worm_d=None, *, lead_angle=None, pressure_angle=20*deg, hand="right", backlash=None)`; `.ratio .lead_angle .lead .axial_pitch .centre_distance .self_locking .worm .wheel .flank_gap .pose_wheel() .worm_frame() .checks()`; `Worm(pair, length, bore=None)`, `WormWheel(pair, width, bore=None)` | `mech/worm.py`, `mech/parts.py` | Task 7 |
| `RackSpec(module, pressure_angle=20*deg, helix_angle=0*deg, hand="right", backlash=None, addendum=1.0, dedendum=1.25)`, `RackSpec.of(spec)`; `Rack(spec, length, height, width=8*mm, segments=1)`, `RackPiece`; `Mesh(gear, rack).rack`, `.travel_per_turn`, `.travel(angle) -> Quantity` | `mech/rack.py`, `mech/parts.py`, `mech/mesh.py` | Task 8 |
| `Spin(turn=0.0, shift=(0.0, 0.0, 0.0))` | `aicad.checks` | Task 9 |
| `turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=5, over=None, name=None)`; `Train(links, same_shaft=())`: `.input .ratio .motion() .input_for() .poses() .period` | `mech/checks.py`, `mech/train.py` | Task 9 |
| `threads_text()`, `THREADS_URI = "aicad://reference/threads"` | `aicad.thread.help`, `aicad.mcp_server` | Task 10 |
| codes `bad-thread`, `threads-interfere`, `printed-thread-small`, `threads-available` | `aicad.diagnostics` | Tasks 3, 5, 4, 10 |

## The formulas (shared by Tasks 3 to 9)

Threads (ISO 68-1; ISO 2904 for Tr). d the major diameter, P the pitch, θ the flank angle (30deg, 15deg), R = d/2, H = (√3/2)·P = 0.866P:

- metric: depth h = 5H/8 = 0.54127P; pitch radius r₂ = R − 3H/8; d2 = d − 0.6495P; D1 = d − 1.0825P. M10: H 1.299038, **d2 9.025721, D1 8.376202**.
- Tr: depth h = P/2; r₂ = R − P/4; d2 = d − P/2; D1 = d − P.
- half-width at radius ρ of the basic tooth: w(ρ)/2 = P/4 − (ρ − r₂)·tanθ (metric: P/16 at R, 3P/8 at R − h).
- external (screw), clearance c: crest radius R − c, core radius R − h − c, the trapezoid's point at basic radius ρ drawn at u = ρ − c, foot ρ = R − h − 0.05.
- internal (nut void): crest R + c, bore radius R − h + c, drawn at u = ρ + c; same foot.
- c = `[fits] thread` (0.2mm) on FDM, 0 elsewhere (tolerance 6g/6H metric, 7e/7H Tr, typical).
- Pappus: V = A·r_c·Θ, Θ = 2π·(s1 − s0)/P the swept angle, A and r_c the area and centroid radius of the (clipped) profile.
- ISO 4032 nuts (s across flats, m max height): M3 5.5/2.4, M4 7/3.2, M5 8/4.7, M6 10/5.2, M8 13/6.8, **M10 16/8.4**, M12 18/10.8, M16 24/14.8, M20 30/18.

Helical gears (KHK, normal system), β the helix angle, m_n = `module`, α_n = `pressure_angle`:

- m_t = m_n/cosβ; α_t = atan(tan α_n/cosβ) (**20deg/20deg → 21.1728deg**); x_t = x_n·cosβ; reference radius r = z·m_t/2.
- tip r + (h_a + x_n)·m_n; root r − (h_f − x_n)·m_n; base r·cos α_t; tooth thickness π·m_t/2 + 2·x_n·m_n·tan α_t − b.
- undercut limit x_n ≥ h_a − z·sin²α_t/(2·cosβ).
- external pair: inv α_wt = 2·tan α_t·(x_t1 + x_t2)/(z1 + z2) + inv α_t; a = (n/2)·(cos α_t/cos α_wt)·m_t. **20/40 teeth, m_n 1.5, β 20deg, unshifted: a = 47.888mm.**
- twist over width w: w·tanβ/r (radians), + for right hand. **20 teeth m_n 1.5 β 20deg, 8mm: 10.451deg.**
- flank gap (b_a + b_b)/2·cos α_t·cos β_b, tan β_b = tanβ·cos α_t.

Worm (KHK axial system), m_x = `module`, z₁ starts, z₂ wheel teeth:

- d1 = z₁·m_x/tanγ; d2 = z₂·m_x; a = (d1 + d2)/2; lead L = π·m_x·z₁; ratio z₂/z₁; α_x = atan(tan α/cosγ).
- **m 1.5, z₁ 1, z₂ 30, d1 14: γ = 6.1155deg, a = 29.5mm, L = 4.712389mm, α_x = 20.1053deg, self-locking "possible"; the wheel's twist over 8mm 2.1827deg.**
- worm tooth (axial section): pitch radius d1/2, tip +1·m_x, root −1.25·m_x, axial thickness π·m_x/2 − b at the pitch radius, flanks at α_x.
- wheel: `GearSpec(z₂, m_x·cosγ, α, shift=0, helix_angle=γ, hand=<the worm's>)`.

Rack (pitch line y = 0, transverse): pitch p_t = π·m_t; space centres at x = k·p_t; tooth half-width at height y: (p_t/2 − b)/2 − y·tan α_t; tips y = h_a·m_n; roots y = −h_f·m_n. Travel per pinion turn π·m_t·z (**24 teeth m 1.5: 113.097mm**). Contact ratio (pinion shift x): [√(r_a² − r_b²) − r·sin α_t + (h_a − x)·m_n/sin α_t]/(π·m_t·cos α_t).

---

### Task 1: `Extrude(..., twist=)`: exact twisted prisms

**Files:**
- Modify: `src/aicad/core/features.py` (`Extrude`, :239-347: `__init__` gains `twist`, the docstring), `src/aicad/kernel/ops.py` (`extrude`, :749-781), `src/aicad/kernel/sweeps.py` (new `twisted_prism` after `tapered_prism`, :101), `src/aicad/kernel/evaluate.py` (`_placed_frames` :782-801 gains `turn`; `_apply_extrude` :822-865 and `_apply_batch` :868-878 pass the twist), `src/aicad/tree.py` (`feature_args` :121-149: `twist`), `src/aicad/reference.py` (`METHODS[Extrude]` :42-46), `README.md` (the generated features section, :488-602, regenerated from `aicad.reference.features_markdown()`), main spec §3.4 (the Extrude paragraph: `twist`).
- Create: `src/aicad/kernel/helix.py` (the helix and spine wires; Task 2 adds the sweep), `tests/helix/__init__.py` (empty), `tests/helix/parts.py`, `tests/helix/test_twist.py`.

**Interfaces:**
- *Consumes:* `Extrude`, `ops.extrude`, `_prism`'s naming discipline (`sweeps._Names`), `sketch_face`, `Frame` (`kernel/frames.py`: `origin, u, v, n`, `moved_along`, `turned`, `flipped`).
- *Produces:*
  - `Extrude(sketch, depth=None, taper=0*deg, cut=False, twist=0*deg)`; `extrude.twist` a float in degrees (0.0 by default). Positive turns the section right-handed about n.
  - `ops.extrude(feature, sf, depth, *, index=None, taper=0.0, twist=0.0) -> TaggedShape` (twist in degrees).
  - `sweeps.twisted_prism(feature, sf, depth, twist, *, index=None) -> TaggedShape`: roles `start`, `end`, `side[key]` (plain `side` for a circle), every face named once from the builder's history; planar faces get face frames.
  - `helix.helix_wire(origin, axis, x_dir, radius, pitch, s0, s1, *, right=True) -> TopoDS_Wire`: a true helix (a 2D line on a cylindrical surface, `BRepLib.BuildCurves3d_s`) about the line through `origin` along `axis` (unit 3-tuples), from axial position `s0` to `s1` (mm along `axis`), at angle 2π·s/pitch from `x_dir` (right hand; −2π·s/pitch for a left hand).
  - `helix.straight_wire(origin, axis, length) -> TopoDS_Wire`.
  - `evaluate._placed_frames(new, feature, frame, height, start, end, index=None, turn=0.0)`: `end`'s frame is turned `turn` degrees about n.

- [ ] **Step 1: Write the failing tests.** `tests/helix/parts.py`:

```python
"""Test parts for the helical features (G2a Tasks 1 and 2)."""
from aicad import Angle, Extrude, Length, Part, Sketch, deg, mm
from aicad.kits import mech

SPEC = mech.GearSpec(20, 1.5 * mm)


class Twisted(Part):
    """A 20-tooth gear's outline twisted `twist` over `width`."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist)


class Herringbone(Part):
    """Two halves of opposite twist, the second on the first's end."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.lower = Extrude(mech.gear_sketch(SPEC), self.width / 2, twist=self.twist / 2)
        self.upper = Extrude(mech.gear_sketch(SPEC).on(self.lower.end), self.width / 2, twist=-self.twist / 2)


class TwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)
```

`tests/helix/test_twist.py`:

```python
"""Extrude(..., twist=) (G2a Task 1, spec §1.1): exact helicoid sides by MakePipeShell with a straight spine and a
helical auxiliary spine, Extrude's roles, the end frame turned by the twist (a herringbone's second half continues
the first), and the refusals."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

from aicad import Extrude, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_planar, is_valid, solids_of, volume
from aicad.kernel.frames import Frame
from aicad.kernel.sketch import sketch_face
from aicad.kits import mech
from aicad.refs.tags import Tag
from tests.helix.parts import SPEC, Herringbone, Twisted, TwistedRect
from tests.kernel.invariants import assert_all_faces_tagged

WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _area() -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    sk = mech.gear_sketch(SPEC)
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sketch_face(sk.kind, sk.dims, WORLD).face, props)
    return props.Mass()


def test_a_twisted_gear_is_one_valid_solid_of_the_sections_volume():
    built = evaluate(Twisted())
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    assert volume(built.body.shape) == pytest.approx(_area() * 8, rel=1e-4)
    assert_all_faces_tagged(built.body)


def test_its_faces_keep_extrudes_roles():
    p = Twisted()
    built = evaluate(p)
    assert len(built.faces(p.teeth.start)) == 1 and len(built.faces(p.teeth.end)) == 1
    assert len(built.faces(p.teeth.side["flank_0_cw"])) == 1
    assert len(built.faces(p.teeth.side)) == len(faces_of(built.body.shape)) - 2


@pytest.mark.parametrize("twist", [10 * deg, -10 * deg])
def test_the_flanks_are_the_section_turned_uniformly(twist):
    """Spec §7.2: every sampled side point, turned back by twist·z/depth, lies on the section within 0.005mm."""
    p = Twisted(twist=twist)
    built = evaluate(p)
    sk = mech.gear_sketch(SPEC)
    wire = BRepTools.OuterWire_s(sketch_face(sk.kind, sk.dims, WORLD).face)
    rate = math.radians(twist.value) / 8.0
    worst, seen = 0.0, 0
    for key in list(built.faces(p.teeth.side))[::9]:
        surface = BRepAdaptor_Surface(key.face)
        u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
        v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
        for a in (0.2, 0.5, 0.8):
            for b in (0.2, 0.5, 0.8):
                q = surface.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
                back = gp_Trsf()
                back.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), -rate * q.Z())
                q = q.Transformed(back)
                d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(q.X(), q.Y(), 0.0)).Vertex(), wire)
                worst, seen = max(worst, d.Value()), seen + 1
    assert seen > 100 and worst < 0.005, worst


def test_the_end_frame_is_turned_by_the_twist():
    p = Twisted(twist=30 * deg)
    frame = evaluate(p).body.frames[Tag(p.teeth, "end")]
    assert frame.u == pytest.approx((math.cos(math.radians(30)), math.sin(math.radians(30)), 0.0), abs=1e-9)
    assert frame.n == pytest.approx((0.0, 0.0, 1.0), abs=1e-12)


def test_a_herringbone_joins_with_no_face_at_its_middle():
    built = evaluate(Herringbone())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(_area() * 8, rel=1e-4)
    heights = sorted({round(BRepAdaptor_Surface(f).Plane().Location().Z(), 6) for f in faces_of(shape) if is_planar(f)})
    assert heights == [0.0, 8.0]


def test_a_twisted_rect_names_its_four_sides():
    p = TwistedRect()
    built = evaluate(p)
    for key in ("+u", "-u", "+v", "-v"):
        assert len(built.faces(p.bar.side[key])) == 1
    assert volume(built.body.shape) == pytest.approx(10 * 4 * 20, rel=1e-6)


def test_the_tree_records_the_twist():
    result = build(Twisted())
    [teeth] = result.tree["features"]
    assert teeth["twist"] == {"value": 10.0, "unit": "deg"} and teeth["kit"] == "mech"


@pytest.mark.parametrize("kwargs, words", [
    (dict(twist=361 * deg), "a twist of at most 360deg over the depth"),
    (dict(twist=10 * deg, taper=2 * deg), "twist and taper together"),
    (dict(twist=10 * deg, cut=True), "a twisted cut"),
])
def test_the_refusals_are_bad_feature_args(kwargs, words):
    with pytest.raises(ModelError) as exc:
        Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, **kwargs)
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message


def test_twist_zero_is_todays_extrude():
    e = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm)
    assert e.twist == 0.0
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/helix/test_twist.py -q` gives `TypeError: Extrude.__init__() got an unexpected keyword argument 'twist'`.

- [ ] **Step 3: The core.** In `Extrude.__init__` (features.py:260) add `twist: Quantity = 0 * deg` after `cut`, and after the `cut` check:

```python
        turned = float(require(twist, "angle", "Extrude twist", src).value)
        if abs(turned) > 360:
            raise ModelError(f"Extrude twist must be a twist of at most 360deg over the depth, got {turned:g}deg: a "
                             "helical gear twists a few degrees", code="bad-feature-args", source=src)
        if turned and angle:
            raise ModelError("Extrude twist and taper together are not supported: give one of them",
                             code="bad-feature-args", source=src)
        if turned and cut:
            raise ModelError("a twisted cut is not supported: twist an add Extrude (a helical gear's teeth), or cut a "
                             "Loft", code="bad-feature-args", source=src)
```

and `self.twist = turned  # degrees; > 0 turns the section right-handed about n over depth`. The docstring gains: "`twist` (at most 360deg, an add only, no taper) turns the section uniformly about the sketch's n through its origin over `depth`, right-handed for a positive twist: exact helicoid sides (a helical gear's teeth); `end`'s frame is turned with it, so a sketch `.on(x.end)` continues the section (a herringbone's second half)."

- [ ] **Step 4: The helix wires.** `src/aicad/kernel/helix.py`:

```python
"""The helical machinery (G2a spec §1): true helices (a 2D line on a cylindrical surface, OCCT's own recipe and
build123d's `Edge.make_helix`), the straight spine of a twisted extrude, and (Task 2) the helical sweep with its
OCCT-043 clipping, volume guard and per-turn retry."""
import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepLib import BRepLib
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.gp import gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def helix_wire(origin, axis, x_dir, radius: float, pitch: float, s0: float, s1: float, *, right: bool = True):
    """A helix of `pitch` (axial advance per turn, mm) at `radius` about the line through `origin` along `axis`,
    from axial position `s0` to `s1` (s1 > s0), at angle ±2π·s/pitch from `x_dir` (+ for a right hand, turning
    toward axis × x_dir). Built as a line on a `Geom_CylindricalSurface` whose x is turned to the start, so the
    2D line starts at U = 0, then given its 3D curve (`BRepLib.BuildCurves3d_s`, as build123d does)."""
    hand = 1.0 if right else -1.0
    start = hand * 2 * math.pi * s0 / pitch
    y_dir = _cross(axis, x_dir)
    x0 = tuple(math.cos(start) * a + math.sin(start) * b for a, b in zip(x_dir, y_dir))
    p0 = tuple(o + s0 * a for o, a in zip(origin, axis))
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*p0), gp_Dir(*axis), gp_Dir(*x0)), radius)
    length = math.hypot(2 * math.pi, pitch) * (s1 - s0) / pitch
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0.0, 0.0), gp_Dir2d(hand * 2 * math.pi, pitch)), 0.0, length,
                               True)
    edge = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(edge, 1e-9, MaxSegment=2000)
    return BRepBuilderAPI_MakeWire(edge).Wire()


def straight_wire(origin, axis, length: float):
    """The segment from `origin` `length` along `axis`."""
    end = tuple(o + length * a for o, a in zip(origin, axis))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Pnt(*origin), gp_Pnt(*end)).Edge()).Wire()
```

Note: the 2D line runs in (U, V) with V along the axis; its direction (±2π, pitch) advances `pitch` per turn, and `length` is the 2D length from `s0` to `s1`.

- [ ] **Step 5: The twisted prism.** In `src/aicad/kernel/sweeps.py`, imports gain `from OCP.BRepFill import BRepFill_TypeOfContact` and `from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell`; then after `tapered_prism`:

```python
def twisted_prism(feature: Hashable, sf: SketchFace, depth: float, twist: float, *,
                  index: int | None = None) -> TaggedShape:
    """The sketch `sf` swept `depth` along its frame's n while turning uniformly by `twist` degrees about n
    through the frame's origin (right-handed for a positive twist): `BRepOffsetAPI_MakePipeShell` along a straight
    spine, its trihedron set by an auxiliary helix of lead depth·360/|twist| (`SetMode(aux, False,
    BRepFill_NoContact)`: CurvilinearEquivalence off, so each section is the spine's plane through the helix: exact
    and 100x faster than with it on, G2a planning). Faces from the builder's history, each named once: the swept
    face `start` (`FirstShape`), the far face `end` (`LastShape`), `side[key]` the one face `Generated` from each
    keyed sketch edge (a circle's: `side`)."""
    from aicad.kernel.helix import helix_wire, straight_wire  # helix builds on this module's neighbours

    head = f"extrude depth={depth:g}mm twist={twist:g}deg failed"
    f = sf.frame
    with _kernel_errors(feature, head):
        op = BRepOffsetAPI_MakePipeShell(straight_wire(f.origin, f.n, depth))
        op.SetMode(helix_wire(f.origin, f.n, f.u, 1.0, depth * 360.0 / abs(twist), 0.0, depth, right=twist > 0),
                   False, BRepFill_TypeOfContact.BRepFill_NoContact)
        op.Add(BRepTools.OuterWire_s(sf.face), False, False)
        op.Build()
        if not op.IsDone() or not op.MakeSolid():
            raise KernelOpError(feature, f"{head}: the sweep did not close into a solid")
        shape = _shape_or_raise(op, feature, head, build=False)
        names = _Names(feature, head, "twisted extrude")
        names.name(op.FirstShape(), Tag(feature, "start", index=index))
        names.name(op.LastShape(), Tag(feature, "end", index=index))
        for key, edge in sf.edges.items():
            images = _faces(op.Generated(edge))
            if len(images) != 1:
                raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected 1")
            names.name(images[0], Tag(feature, "side", key=key, index=index))
        return names.tagged(shape)
```

(`_faces` is sweeps.py:91. `BRepTools` is already imported at sweeps.py:38. The `FirstShape`/`LastShape` of `MakePipeShell` are the solid's own end faces once `MakeSolid` has run; if a test shows they are not (`_Names.tagged` reports an unnamed face), name the two planar faces whose plane is at height 0 and `depth` along n instead, read from `faces_of(shape)`, and say so in the task report.)

- [ ] **Step 6: Route it.** In `ops.extrude` (ops.py:749) add `twist: float = 0.0` and, before the `if taper:` block:

```python
    if twist:
        from aicad.kernel import sweeps  # sweeps builds on this module

        with _instance_named(feature, index):
            return sweeps.twisted_prism(feature, sf, depth, twist, index=index)
```

In `evaluate.py`: `_placed_frames(new, feature, frame, height, start, end, index=None, turn=0.0)` builds `end`'s frame as `frame.moved_along(height).turned(turn)` (its docstring: "turned `turn` degrees about n: a twisted extrude's end, G2a"). In `_apply_extrude` (:857) and `_apply_batch` (:875) pass `twist=feature.twist` to `extrude(...)` and `turn=feature.twist` to `_placed_frames(...)`.

- [ ] **Step 7: The tree and the reference.** `tree.feature_args` for an `Extrude`: `out = {"taper": ...} if feature.taper else {}`, then `if feature.twist: out["twist"] = _q(feature.twist, "deg")`, then `_with_kit`. Its docstring names the twist. `reference.METHODS[Extrude]` gains, after the taper sentence: `"twist turns the section right-handed about n over depth (at most 360deg, an add, no taper): exact helicoid sides, a helical gear's teeth; end's frame turns with it, so .on(x.end) continues the section (a herringbone); "`. Regenerate the README's features section (between `<!-- features:start -->` and `<!-- features:end -->`) from `aicad.reference.features_markdown()`; `tests/test_reference.py::test_the_readme_section_is_features_markdown` checks it. Main spec §3.4's Extrude paragraph gains the same sentence.

- [ ] **Step 8: Run the tests:** `uv run pytest tests/helix/test_twist.py tests/test_reference.py tests/test_tree.py tests/kernel/test_sketch_spline.py -q`. Expected: all pass. If OCCT misbehaves (a face named twice, a sweep that is not done), add an `occt-issues.md` entry (next free ID OCCT-044) in this commit.

- [ ] **Step 9: Commit:**

```bash
git add src/aicad/core/features.py src/aicad/kernel/helix.py src/aicad/kernel/sweeps.py src/aicad/kernel/ops.py \
  src/aicad/kernel/evaluate.py src/aicad/tree.py src/aicad/reference.py README.md \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/helix/
git commit -m "G2a Task 1: Extrude(twist=): exact twisted prisms by MakePipeShell with a helical auxiliary spine

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 2: `HelicalSweep`: the clipped helical sweep, its volume guard and the per-turn retry

**Files:**
- Modify: `src/aicad/core/features.py` (new `HelicalSweep` after `Loft`, :545-653), `src/aicad/kernel/helix.py` (`MARGIN`, `VOLUME_TOL`, `meridian`, `profile_area`, `axial_range`, `swept_tool`, `pappus`, `join`), `src/aicad/kernel/ops.py` (`DERIVED_ROLES` :60-77 gains `"helical"`; `_require_sound` :310-338 returns its material; `cut` :1071-1081 and `fuse` :1084-1150 gain `sound=None`), `src/aicad/kernel/evaluate.py` (`_DERIVED_OPS` :569-570; `_apply` :1050-1112 dispatches `HelicalSweep` to a new `_apply_helical`), `src/aicad/tree.py` (`feature_args`: pitch, length, hand, starts), `src/aicad/reference.py` (`FEATURES` :32 and `METHODS`), `src/aicad/__init__.py` (`HelicalSweep` in `_LAZY` and `__all__`), `README.md` (features section regenerated), `docs/superpowers/occt-issues.md` (OCCT-043, :573-585, and its Index row: handled), main spec §3.4 (a `HelicalSweep` paragraph).
- Create: `tests/helix/test_helical_sweep.py`; `tests/helix/parts.py` gains the M10 test parts.

**Interfaces:**
- *Consumes:* Task 1's `helix_wire`, `straight_wire`; `placement_frame` (evaluate.py:688), `sketch_face`, `record_roles`, `_note_tool`, `ops.fuse`/`ops.cut`, `_guard_volume` (ops.py:219), `explain.bounds` (explain.py:137, tight).
- *Produces:*
  - `HelicalSweep(profile, pitch, length, hand="right", cut=False, starts=1)` (a `Feature` and `Placeable`): `profile` a `Sketch` drawn in the axial half-plane (u the radius, v along the axis), optionally moved `.at(u, v)` within it; `pitch`, `length` floats in mm; `hand` `"right"` or `"left"`; `cut` a bool; `starts` an int ≥ 1. Placed with `.on(face)` or `.at(x, y, z, turn)`; never a pattern. Roles `flank`, `ends` (both derived: no nominal frame). Its `placement` is its own; `inputs()` its target face.
  - `helix.MARGIN = 0.01`, `helix.VOLUME_TOL = 0.01`.
  - `helix.meridian(frame) -> Frame`: origin `frame.origin`, u `frame.u`, v `frame.n`, n `frame.u × frame.n`.
  - `helix.profile_area(sf, frame) -> (area mm², centroid radius mm)`.
  - `helix.axial_range(body, frame, r_lo, r_hi) -> (lo, hi) | None`: the body's material along the axis within the annulus, in mm along `frame.n` from `frame.origin`.
  - `helix.pappus(area, r_c, pitch, s0, s1, starts=1) -> float`: area × r_c × 2π(s1 − s0)/pitch × starts.
  - `helix.swept_tool(feature, sf, frame, pitch, right, s0, s1, *, starts=1, per_turn=False) -> TaggedShape`: the profile's copies at axial offsets s0 to s1 (the profile drawn at offset 0 sits at angle 0); faces tagged `Tag(feature, "ends")` (each sweep's two caps) and `Tag(feature, "flank")`; no frames.
  - `helix.join(body, feature, build, *, cut, vt, expected=None) -> TaggedShape`: `build(per_turn: bool) -> TaggedShape`; `expected` the analytic material (Tasks 4 and 7), else the boolean's own reading (`_require_sound`).
  - `ops.cut(target, tool, feature, *, sound=None)`, `ops.fuse(a, b, feature, *, sound=None)`: `sound(before, tool, after, feature, what, pave=None)` replaces `_require_sound` when given; `_require_sound(...)` returns the material (mm³).

- [ ] **Step 1: Write the failing tests.** `tests/helix/parts.py` gains:

```python
import math

from aicad import Cylinder, HelicalSweep

P = 1.5
H = math.sqrt(3) / 2 * P
R = 5.0
R_MINOR = R - 5 * H / 8  # D1/2, 4.188101
C = 0.2
CORE_R = R_MINOR - C
T30 = math.tan(math.radians(30))


def m10_tooth(shift: float = -C):
    """The ISO 68-1 M10x1.5 tooth (crest P/8 at the major radius, 30deg flanks down to D1/2), moved `shift` along
    u, with a 0.05mm foot below D1/2, centred on v = 0: as aicad.thread will draw it (Task 3)."""
    def half(rho):
        return P / 4 - (rho - (R - 3 * H / 8)) * T30

    foot = R_MINOR - 0.05
    pts = [(foot, -half(foot)), (R, -half(R)), (R, half(R)), (foot, half(foot))]
    path = Sketch.path(start=((pts[0][0] + shift) * mm, pts[0][1] * mm))
    for u, v in pts[1:]:
        path = path.line_to(((u + shift) * mm, v * mm))
    return path.close()


class Threaded(Part):
    """A 15mm core at D1/2 - 0.2 with the M10 tooth swept on it, turned `phase` about the axis."""

    length: Length = 15 * mm
    phase: Angle = 0 * deg

    def build(self):
        self.core = Cylinder(CORE_R * mm, self.length)
        self.thread = HelicalSweep(m10_tooth(), 1.5 * mm, self.length).at(0 * mm, 0 * mm, turn=self.phase)


class LeftThreaded(Part):
    def build(self):
        self.core = Cylinder(CORE_R * mm, 15 * mm)
        self.thread = HelicalSweep(m10_tooth(), 1.5 * mm, 15 * mm, hand="left")


class TwoStart(Part):
    def build(self):
        self.core = Cylinder(CORE_R * mm, 15 * mm)
        self.thread = HelicalSweep(m10_tooth(), 3 * mm, 15 * mm, starts=2)


class Grooved(Part):
    """An 8.4mm nut blank bored to D1 + 0.4 with the M10 groove cut from its top face."""

    def build(self):
        self.body = Cylinder(9 * mm, 8.4 * mm)
        self.bore = Extrude(Sketch.circle((R_MINOR + C) * mm).on(self.body.top), cut=True)
        self.groove = HelicalSweep(m10_tooth(+C), 1.5 * mm, 8.4 * mm, cut=True).on(self.body.top)


class Coil(Part):
    """A first feature: a 1mm wire coiled at radius 5, 4 turns (a spring's sweep, spec §1.2)."""

    def build(self):
        self.coil = HelicalSweep(Sketch.circle(0.5 * mm).at(5 * mm, 0 * mm), 3 * mm, 12 * mm)
```

(merge its imports into the head of `parts.py`, which already imports `Extrude`, `Sketch`, `Part`, `Length`, `Angle`, `deg` and `mm`.)

`tests/helix/test_helical_sweep.py`:

```python
"""HelicalSweep (G2a Task 2, spec §1.2): a profile in the axial half-plane swept along a true helix, clipped 0.01mm
inside the body's material along the axis (OCCT-043), its boolean checked against the profile's Pappus volume, the
tool rebuilt per turn when the check fails, then feature-failed naming the guard."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import Extrude, HelicalSweep, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel import helix
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, solids_of, volume
from aicad.kernel.explain import bounds
from tests.helix.parts import (C, CORE_R, H, P, R, R_MINOR, Coil, Grooved, LeftThreaded, Threaded, TwoStart,
                               m10_tooth)
from tests.kernel.invariants import assert_all_faces_tagged


def _half(rho: float) -> float:
    """The basic M10 tooth's half-width at basic radius rho: P/4 at the pitch radius, 30deg flanks."""
    return P / 4 - (rho - (R - 3 * H / 8)) * math.tan(math.radians(30))


def _beyond(r_min: float, shift: float) -> tuple[float, float]:
    """Area and centroid radius of the tooth moved `shift` along u, its part at u >= r_min: a trapezoid, exact."""
    a, b = r_min, R + shift
    wa, wb = 2 * _half(a - shift), 2 * _half(b - shift)
    return (b - a) * (wa + wb) / 2, a + (b - a) * (wa + 2 * wb) / (3 * (wa + wb))


def _run(length: float, pitch: float = P) -> float:
    """The angle the clipped tooth sweeps on a `length` stock: its centre from 0.01mm + its half-extent along the
    axis to length less that."""
    half_foot = _half(R_MINOR - 0.05)
    return 2 * math.pi * (length - 2 * (0.01 + half_foot)) / pitch


def test_the_thread_is_one_solid_and_adds_the_tooth_beyond_the_core():
    built = evaluate(Threaded())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(built.body)
    area, rc = _beyond(CORE_R, -C)
    added = volume(shape) - math.pi * CORE_R ** 2 * 15
    assert added == pytest.approx(area * rc * _run(15), rel=0.005)


def test_the_tool_stays_0_01mm_inside_the_core():
    p = Threaded()
    built = evaluate(p)
    zs = [bounds(key.face) for key in built.faces(p.thread.flank)]
    assert min(b[2] for b in zs) >= 0.01 - 1e-6 and max(b[5] for b in zs) <= 15 - 0.01 + 1e-6
    assert len(built.faces(p.thread.ends)) == 2


def test_the_flank_is_the_analytic_helicoid():
    """Spec §7.2: sampled flank points, unwound by the helix, lie on the tooth's outline within 0.005mm."""
    p = Threaded()
    built = evaluate(p)
    tooth = [(u - C, v) for u, v in _outline()]  # the tooth as drawn: moved -C
    worst, seen = 0.0, 0
    for key in built.faces(p.thread.flank):
        s = BRepAdaptor_Surface(key.face)
        u0, u1, v0, v1 = s.FirstUParameter(), s.LastUParameter(), s.FirstVParameter(), s.LastVParameter()
        for a in [i / 8 for i in range(1, 8)]:
            for b in [i / 8 for i in range(1, 8)]:
                q = s.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
                r, th = math.hypot(q.X(), q.Y()), math.atan2(q.Y(), q.X())
                z = (q.Z() - P * th / (2 * math.pi) + P / 2) % P - P / 2
                worst = max(worst, min(_segment((r, z), tooth[i], tooth[(i + 1) % 4]) for i in range(4)))
                seen += 1
    assert seen > 100 and worst < 0.005, worst


def _outline():
    foot = R_MINOR - 0.05
    return [(foot, -_half(foot)), (R, -_half(R)), (R, _half(R)), (foot, _half(foot))]


def _segment(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def test_every_seam_phase_gives_the_same_solid():
    """Spec §7.2, OCCT-043's case: an M10x30 thread through a cylinder, the tooth turned 15deg at a time against the
    core's seam: 24 phases, one valid solid of one volume each (about 3.5s a phase: the milestone's one long test)."""
    volumes = []
    for k in range(24):
        shape = evaluate(Threaded(length=30 * mm, phase=k * 15 * deg)).body.shape
        assert is_valid(shape) and len(solids_of(shape)) == 1, k
        volumes.append(volume(shape))
    assert max(volumes) - min(volumes) <= 1e-6 * volumes[0]
    area, rc = _beyond(CORE_R, -C)
    assert volumes[0] - math.pi * CORE_R ** 2 * 30 == pytest.approx(area * rc * _run(30), rel=0.005)


def _inside(shape, x, y, z) -> bool:
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt

    return BRepClass3d_SolidClassifier(shape, gp_Pnt(x, y, z), 1e-7).State() == TopAbs_IN


def test_a_left_hand_thread_mirrors_the_right():
    """The tooth drawn at angle 0 and v = 0 repeats every pitch; a quarter turn on (toward +y) it has risen P/4 on a
    right hand and fallen P/4 on a left one. At radius 4.6 its half-width is 0.21mm, so a point P/4 off is inside
    one hand's tooth and outside the other's."""
    right = evaluate(Threaded()).body.shape
    left = evaluate(LeftThreaded()).body.shape
    assert volume(left) == pytest.approx(volume(right), rel=1e-6)
    up, down = 5 * P + P / 4, 5 * P - P / 4
    assert _inside(right, 0.0, 4.6, up) and not _inside(right, 0.0, 4.6, down)
    assert _inside(left, 0.0, 4.6, down) and not _inside(left, 0.0, 4.6, up)


def test_two_starts_add_two_teeth():
    area, rc = _beyond(CORE_R, -C)
    added = volume(evaluate(TwoStart()).body.shape) - math.pi * CORE_R ** 2 * 15
    assert added == pytest.approx(2 * area * rc * _run(15, pitch=3.0), rel=0.005)


def test_a_cut_grooves_a_nut_inside_its_faces():
    p = Grooved()
    built = evaluate(p)
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    area, rc = _beyond(R_MINOR + C, +C)
    blank = math.pi * (81 - (R_MINOR + C) ** 2) * 8.4
    assert blank - volume(shape) == pytest.approx(area * rc * _run(8.4), rel=0.005)


def test_a_coil_is_a_first_feature():
    shape = evaluate(Coil()).body.shape
    assert is_valid(shape) and volume(shape) == pytest.approx(math.pi * 0.25 * 5 * 2 * math.pi * (12 - 1.02) / 3,
                                                               rel=1e-3)


def test_a_forced_failure_retries_per_turn(monkeypatch):
    real, calls = helix._combine, []

    def sabotage(body, tool, feature, cut, expected, vt):
        calls.append(len(solids_of(tool.shape)))
        if len(calls) == 1:
            return body, vt * 0.5  # as OCCT-043 does: the boolean left the body as it was
        return real(body, tool, feature, cut, expected, vt)

    monkeypatch.setattr(helix, "_combine", sabotage)
    built = evaluate(Threaded())
    assert len(calls) == 2 and calls[0] == 1 and calls[1] > 1  # the retry's tool is one solid per turn
    assert is_valid(built.body.shape)


def test_a_failure_after_the_retry_is_feature_failed_naming_the_guard(monkeypatch):
    monkeypatch.setattr(helix, "_combine", lambda body, tool, feature, cut, expected, vt: (body, vt * 0.5))
    result = build(Threaded())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "feature-failed" and "volume guard" in error.message and "per turn" in error.message
    assert error.source is not None and error.source.endswith("parts.py:" + str(_line("self.thread = HelicalSweep")))


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)


@pytest.mark.parametrize("make, words", [
    (lambda: HelicalSweep(Sketch.circle(1 * mm), 2 * mm, 10 * mm), "reaches the axis"),
    (lambda: HelicalSweep(m10_tooth(), 1 * mm, 10 * mm), "its turns would overlap"),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm, hand="up"), 'hand is "right" or "left"'),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm, starts=0), "starts is a whole number, at least 1"),
    (lambda: HelicalSweep(m10_tooth().at(0 * mm, 0 * mm, turn=10 * deg), 1.5 * mm, 10 * mm), "no turn"),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm).at_each([(0 * mm, 0 * mm)]), "never a pattern"),
    (lambda: HelicalSweep(Extrude, 1.5 * mm, 10 * mm), "needs a Sketch"),
])
def test_the_refusals_are_bad_feature_args(make, words):
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message
```

The oracle (`_half`, `_beyond`, `_run`) is written from ISO 68-1 directly, independent of the kernel.

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/helix/test_helical_sweep.py -q` gives `ImportError: cannot import name 'HelicalSweep' from 'aicad'`.

- [ ] **Step 3: The core feature.** In `core/features.py`, after `Loft`:

```python
HANDS = ("right", "left")


class HelicalSweep(Feature, Placeable):
    """A profile swept along a true helix (G2a spec §1.2): the primitive of threads and worms.

    `profile` is a closed `Sketch` drawn in the axial half-plane: u the radius from the axis (every point at u >
    0), v along the axis; `.at(u, v)` may move it within that plane. Placed `.on(face)` or `.at(x, y, z,
    turn=)` like any feature, the axis is the frame's n through its origin and the profile's half-plane holds
    the frame's +u. The solid is the profile turned about the axis while it rises `pitch` per turn (right-
    handed for `hand="right"`), `starts` copies a turn apart over 360deg/starts; it runs `length` along +n
    (`cut=True`: along -n, into the body, and cuts).

    Robust by construction (OCCT-043): the kernel clips the sweep 0.01mm inside the body's material along the
    axis, and checks the boolean against the profile's Pappus volume; a failure rebuilds the tool one turn per
    solid and tries again, then fails `feature-failed` naming the guard.

    Faces (derived: no nominal frame): `flank`, every helical face; `ends`, the profile's faces where the sweep
    starts and stops."""

    ROLES = ("flank", "ends")

    def __init__(self, profile: Sketch, pitch: Quantity, length: Quantity, hand: str = "right", cut: bool = False,
                 starts: int = 1):
        super().__init__()
        src = self._source
        if isinstance(profile, SketchPath):
            raise profile.not_closed(src)
        if not isinstance(profile, Sketch):
            raise ModelError(f"HelicalSweep needs a Sketch, its profile in the axial half-plane (u the radius, v "
                             f"along the axis), got {value_text(profile)}", code="bad-feature-args", source=src)
        placed = profile.placement
        if placed is not None and (placed.ref is not None or placed.poses is not None or placed.targets is not None
                                   or placed.lift or placed.turn or placed.point is not None):
            raise ModelError("a HelicalSweep profile may only move .at(u, v) within its half-plane, no turn, lift, "
                             ".on() or pattern: place the HelicalSweep itself, HelicalSweep(...).on(face)",
                             code="bad-feature-args", source=src)
        self.pitch = positive(pitch, "HelicalSweep pitch", src)
        self.length = positive(length, "HelicalSweep length", src)
        if hand not in HANDS:
            raise ModelError(f'HelicalSweep hand is "right" or "left", got {value_text(hand)}',
                             code="bad-feature-args", source=src)
        if isinstance(starts, bool) or not isinstance(starts, int) or starts < 1:
            raise ModelError(f"HelicalSweep starts is a whole number, at least 1, got {value_text(starts)}",
                             code="bad-feature-args", source=src)
        if not isinstance(cut, bool):
            raise ModelError(f"HelicalSweep cut= must be True or False, got {value_text(cut)}",
                             code="bad-feature-args", source=src)
        du, dv = placed.offset if placed is not None else (0.0, 0.0)
        u0, u1 = (x + du for x in profile.span("v"))  # span("v"): the u coordinates (across a line along v)
        v0, v1 = (x + dv for x in profile.span("u"))  # span("u"): the v coordinates
        if u0 <= 0:
            raise ModelError(f"the HelicalSweep profile reaches the axis: it spans u {_mm(u0)} to {_mm(u1)}; draw it "
                             f"at u > 0 (u is the radius from the axis)", code="bad-feature-args", source=src)
        if v1 - v0 >= self.pitch / starts:
            raise ModelError(f"the HelicalSweep profile is {_mm(v1 - v0)} along the axis, at least the pitch per "
                             f"start ({_mm(self.pitch / starts)}): its turns would overlap; a smaller profile or a "
                             f"larger pitch", code="bad-feature-args", source=src)
        self.profile, self.hand, self.cut, self.starts = profile, hand, cut, starts
        self.span_u, self.span_v = (u0, u1), (v0, v1)  # mm, the profile as placed in its half-plane
        self._placement: Placement | None = None

    @property
    def placement(self) -> Placement | None:
        return self._placement

    @property
    def on_ref(self) -> Ref | None:
        return _face_on(self._placement)

    @property
    def pattern_count(self) -> int | None:
        return None

    def _set_placement(self, p: Placement, again: bool = False) -> "HelicalSweep":
        self._check_mutable()
        if again or p.poses is not None or p.targets is not None:
            raise ModelError("a HelicalSweep is never a pattern: one sweep per feature (repeat it in a Part pattern)",
                             path=self.path, code="bad-feature-args", source=p.source)
        if self._placement is not None and _recording.get() is not None:
            raise ModelError(f"HelicalSweep is already placed (at {self._placement.source}); place it once",
                             path=self.path, code="bad-feature-args", source=p.source)
        self._placement = p
        return self

    def inputs(self) -> list[Ref]:
        return _targets(self, self._placement)
```

(`Placeable.at_each` calls `_set_placement(..., again=True)`, which refuses; `.on()` of a pattern sets `targets`, refused too. Check how `Feature.__setattr__`/`_check_mutable` treat a non-ref attribute like `_placement`, as `Placed` does with its sketch, and follow it.)

- [ ] **Step 4: The sweep, the clipping and the guard.** `kernel/helix.py` gains (imports: `BRep_Builder`, `BRepAlgoAPI_Common`, `BRepAlgoAPI_Cut`, `BRepBuilderAPI_Transform`, `BRepGProp`, `GProp_GProps`, `BRepOffsetAPI_MakePipeShell`, `BRepPrimAPI_MakeCylinder`, `BRepTools`, `TopLoc_Location`, `TopoDS`, `TopoDS_Compound`, `gp_Ax1`, `gp_Ax2`, `gp_Trsf`, `gp_Vec`; from aicad: `KernelOpError`, `TaggedShape`, `FaceKey`, `faces_of`, `solids_of`, `Frame`, `SketchFace`, `Tag`, `TagTable`, `explain.bounds`, `ops`):

```python
MARGIN = 0.01  # mm: a helical tool stays this far inside the body's material along its axis (spec §1.2, OCCT-043)
VOLUME_TOL = 0.01  # of the tooth's volume: the guard's tolerance (spec §1.2)


def meridian(frame: Frame) -> Frame:
    """The axial half-plane's frame: u the frame's u (the radius at angle 0), v its n (the axis), n = u × v."""
    return Frame(frame.origin, frame.u, frame.n, _cross(frame.u, frame.n))


def profile_area(sf: SketchFace, frame: Frame) -> tuple[float, float]:
    """The profile's area (mm²) and its centroid's radius (mm: its u in the half-plane)."""
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sf.face, props)
    c = props.CentreOfMass()
    return props.Mass(), sum((p - o) * u for p, o, u in zip((c.X(), c.Y(), c.Z()), frame.origin, frame.u))


def pappus(area: float, r_c: float, pitch: float, s0: float, s1: float, starts: int = 1) -> float:
    """The swept volume: area × centroid radius × the angle swept, 2π(s1 − s0)/pitch, per start."""
    return area * r_c * 2 * math.pi * (s1 - s0) / pitch * starts


def axial_range(body: TaggedShape, frame: Frame, r_lo: float, r_hi: float) -> tuple[float, float] | None:
    """Where `body`'s material lies along the axis (`frame.n` through `frame.origin`; mm from the origin) within
    the annulus `r_lo`..`r_hi` the profile sweeps: the extent of body ∩ that tube (a boolean of a cylinder, not
    of a helical tool). None when they do not meet."""
    x0, y0, z0, x1, y1, z1 = bounds(body.shape)
    reach = math.dist((x0, y0, z0), (x1, y1, z1)) + math.dist((x0, y0, z0), frame.origin) + 1.0
    base = gp_Ax2(gp_Pnt(*(o - reach * n for o, n in zip(frame.origin, frame.n))), gp_Dir(*frame.n))
    tube = BRepPrimAPI_MakeCylinder(base, r_hi, 2 * reach).Shape()
    if r_lo > 1e-6:
        tube = BRepAlgoAPI_Cut(tube, BRepPrimAPI_MakeCylinder(base, r_lo, 2 * reach).Shape()).Shape()
    common = BRepAlgoAPI_Common(body.shape, tube)
    if not common.IsDone() or not solids_of(common.Shape()):
        return None
    trsf = gp_Trsf()
    trsf.SetTransformation(frame.ax3())  # world -> the frame's (u, v, n)
    lo = bounds(common.Shape().Moved(TopLoc_Location(trsf)))
    return lo[2], lo[5]


def _compound(shapes):
    out = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def swept_tool(feature, sf: SketchFace, frame: Frame, pitch: float, right: bool, s0: float, s1: float, *,
               starts: int = 1, per_turn: bool = False) -> TaggedShape:
    """The profile `sf` (drawn in `meridian(frame)`: at angle 0, axial offset 0) swept along its helix from
    axial offset `s0` to `s1`: the copy at offset s is turned ±2π·s/pitch (right or left hand) and lifted s. One
    Frenet `MakePipeShell` per start (Frenet: a helix's normal points at its axis, so the profile stays in the
    axial half-plane), or with `per_turn` one per turn of each start (bd_warehouse's method, measured robust
    where one long sweep is not: G2a planning). Each sweep's two caps are `ends`, every other face `flank`."""
    hand = 1.0 if right else -1.0
    _, r_c = profile_area(sf, frame)
    cuts = [s0]
    while per_turn and cuts[-1] + pitch < s1 - 1e-9:
        cuts.append(cuts[-1] + pitch)
    cuts.append(s1)
    wire = BRepTools.OuterWire_s(sf.face)
    axis = gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n))
    solids, table = [], {}
    for k in range(starts):
        phase = 2 * math.pi * k / starts
        x_dir = tuple(math.cos(phase) * u + math.sin(phase) * v for u, v in zip(frame.u, frame.v))
        for a, b in zip(cuts, cuts[1:]):
            turn, lift = gp_Trsf(), gp_Trsf()
            turn.SetRotation(axis, hand * 2 * math.pi * a / pitch + phase)
            lift.SetTranslation(gp_Vec(*(a * n for n in frame.n)))
            op = BRepOffsetAPI_MakePipeShell(helix_wire(frame.origin, frame.n, x_dir, r_c, pitch, a, b, right=right))
            op.SetMode(True)  # Frenet
            op.Add(BRepBuilderAPI_Transform(wire, lift.Multiplied(turn), True).Shape(), False, False)
            op.Build()
            if not op.IsDone() or not op.MakeSolid():
                raise KernelOpError(feature, "helical sweep failed: the sweep did not close into a solid")
            solid = op.Shape()
            caps = {FaceKey(TopoDS.Face(op.FirstShape())), FaceKey(TopoDS.Face(op.LastShape()))}
            for f in faces_of(solid):
                table[FaceKey(f)] = frozenset({Tag(feature, "ends" if FaceKey(f) in caps else "flank")})
            solids.append(solid)
    return TaggedShape(solids[0] if len(solids) == 1 else _compound(solids), TagTable(table), {})


def _combine(body: TaggedShape | None, tool: TaggedShape, feature, cut: bool, expected: float | None,
             vt: float) -> tuple[TaggedShape, float]:
    """`(result, material)`: the boolean of `tool` with `body` and the material it should have added or
    removed: `expected` (a kit thread's analytic reading), else the boolean's own (`ops._require_sound`'s), else
    with no body the tool's own volume. A module-level seam, so a test can force a failure."""
    readings: list[float] = []

    def sound(before, tool_shape, after, feature_, what, pave=None):
        if expected is None:
            readings.append(ops._require_sound(before, tool_shape, after, feature_, what, pave))

    if body is None:
        pieces = [TaggedShape(s, tool.table, {}) for s in solids_of(tool.shape)]
        result = pieces[0] if len(pieces) == 1 else ops.fuse(pieces[0], pieces[1:], feature)
        return result, vt
    result = ops.cut(body, tool, feature, sound=sound) if cut else ops.fuse(body, tool, feature, sound=sound)
    return result, expected if expected is not None else readings[-1]


def _check(body: TaggedShape | None, tool: TaggedShape, result: TaggedShape, cut: bool, vt: float, material: float,
           expected: float | None, feature) -> None:
    """The volume guard (spec §1.2): the tool's own volume is the profile's Pappus volume; the solid count is
    the body's; the body changed by the material (within 1% of the analytic volume), the material within 0 to
    the whole tooth."""
    tol = VOLUME_TOL * (expected if expected is not None else vt)
    swept = ops._guard_volume(tool.shape)
    if abs(swept - vt) > VOLUME_TOL * vt:
        raise KernelOpError(feature, f"volume guard: the swept tool is {swept:.4g}mm3, its profile sweeps "
                                     f"{vt:.4g}mm3 (Pappus)")
    if body is not None and len(solids_of(result.shape)) != len(solids_of(body.shape)):
        raise KernelOpError(feature, f"volume guard: the result has {len(solids_of(result.shape))} solids, the "
                                     f"body had {len(solids_of(body.shape))}")
    if not -tol <= material <= vt + tol:
        raise KernelOpError(feature, f"volume guard: the boolean's material reading, {material:.4g}mm3, is outside "
                                     f"0 to the tooth's {vt:.4g}mm3")
    before = 0.0 if body is None else ops._guard_volume(body.shape)
    after = ops._guard_volume(result.shape)
    change = before - after if cut else after - before
    if abs(change - material) > tol:
        raise KernelOpError(feature, f"volume guard: the body changed by {change:.4g}mm3, its tooth's material is "
                                     f"{material:.4g}mm3 (within {tol:.3g}mm3)")


def join(body: TaggedShape | None, feature, build, *, cut: bool, vt: float,
         expected: float | None = None) -> TaggedShape:
    """`body` with the helical tool `build(per_turn)` fused (or cut), guarded (`_check`). A guard or boolean
    failure (`feature-failed`, `invalid-solid`) rebuilds the tool one turn per solid and tries once more (spec
    §1.2); a second failure is `feature-failed` naming the guard and both readings, or the retry's own
    `invalid-solid` (a tool that does not touch the body)."""
    failures = []
    for per_turn in (False, True):
        tool = build(per_turn)
        try:
            result, material = _combine(body, tool, feature, cut, expected, vt)
            _check(body, tool, result, cut, vt, material, expected, feature)
        except KernelOpError as err:
            if err.code not in ("feature-failed", "invalid-solid"):
                raise
            failures.append(err)
            continue
        ops._note_tool(feature, None, tool.shape)
        return result
    if failures[-1].code == "invalid-solid":
        raise failures[-1]
    raise KernelOpError(feature, f"helical sweep failed the volume guard (OCCT-043), swept whole: "
                                 f"{failures[0].message}; per turn: {failures[1].message}")
```

- [ ] **Step 5: ops.** `_require_sound` ends `return material` (its docstring: "Returns the material, vol(tool − before) for a fuse, vol(before ∩ tool) for a cut: the helical guard compares the body's change with it (G2a)"). `cut(target, tool, feature, *, sound=None)`: the guard line becomes `(sound or _require_sound)(target.shape, tool.shape, shape, feature, "cut", pave)`. In `fuse(a, b, feature, *, sound=None)`, `require_sound` calls `(sound or _require_sound)(a.shape, apart, result, feature, "fuse", pave)`. `DERIVED_ROLES["helical"] = frozenset({"flank", "ends"})` (comment: "a helical sweep's faces, added or cut (G2a): no nominal frame").

- [ ] **Step 6: Evaluate.** `_DERIVED_OPS[HelicalSweep] = "helical"` (and import it); `_apply` dispatches `if isinstance(feature, HelicalSweep): return _apply_helical(feature, body, datums, roles)`:

```python
def _apply_helical(feature: HelicalSweep, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `HelicalSweep` (G2a spec §1.2): the profile in its frame's axial half-plane, the run [0, length] along +n
    (a cut's [-length, 0]) shrunk to the body's material along the axis in the annulus the profile sweeps, less
    0.01mm at each end (OCCT-043), swept and joined under the volume guard (`helix.join`)."""
    if feature.cut and body is None:
        raise ModelError("a cut HelicalSweep needs an existing body to cut into", path=feature.path,
                         code="needs-body", source=feature._source)
    frame = placement_frame(body, datums, feature.placement, feature, roles)
    profile = feature.profile
    placed = profile.placement
    plane = helix.meridian(frame).placed(placed.offset if placed is not None else (0.0, 0.0))
    try:
        sf = sketch_face(profile.kind, profile.dims, plane, owner=str(feature))
    except AicadError as err:
        raise KernelOpError(feature, err.message, code=err.code) from err
    area, r_c = helix.profile_area(sf, frame)
    (r0, r1), (v0, v1) = feature.span_u, feature.span_v
    lo, hi = (-feature.length, 0.0) if feature.cut else (0.0, feature.length)
    found = None if body is None else helix.axial_range(body, frame, r0, r1)
    if found is not None:
        lo, hi = max(lo, found[0]), min(hi, found[1])
    lo, hi = lo + helix.MARGIN, hi - helix.MARGIN
    s0, s1 = lo - v0, hi - v1
    if s1 <= s0:
        raise KernelOpError(feature, f"helical sweep failed: its run along the axis, {lo:.3g} to {hi:.3g}mm (the "
                                     f"length and the body's material, less 0.01mm at each end), is shorter than "
                                     f"its profile ({v1 - v0:.3g}mm along the axis)")
    right = feature.hand == "right"
    vt = helix.pappus(area, r_c, feature.pitch, s0, s1, feature.starts)

    def build(per_turn: bool) -> TaggedShape:
        tool = helix.swept_tool(feature, sf, frame, feature.pitch, right, s0, s1, starts=feature.starts,
                                per_turn=per_turn)
        record_roles(roles, tool, feature)
        return tool

    return helix.join(body, feature, build, cut=feature.cut, vt=vt)
```

- [ ] **Step 7: Names everywhere.** `aicad/__init__.py`: `"HelicalSweep"` in the `aicad.core.features` lazy group and in `__all__`. `reference.FEATURES` gains `HelicalSweep` after `Loft`; `METHODS[HelicalSweep]`: `"profile: a Sketch in the axial half-plane (u the radius > 0, v along the axis; .at(u, v) moves it there); placed .on(face) or .at(x, y, z, turn=): the axis is the frame's n through its origin, the profile's half-plane at its +u; pitch per turn, right or left hand, starts copies; length along +n (cut=True: along -n, into the body); clipped 0.01mm inside the body's material along the axis and checked against the profile's Pappus volume (OCCT-043); never a pattern; aicad.thread's Thread and hole.tapped and the mech kit's Worm are built on it"`. `tree.feature_args`: `{"pitch": _q(pitch), "length": _q(length), "hand": hand}` plus `"starts"` when above 1 and `"cut": True` for a cut. Regenerate the README's features section. Main spec §3.4 gains a `HelicalSweep` paragraph (the docstring's first two paragraphs).

- [ ] **Step 8: OCCT-043.** In `docs/superpowers/occt-issues.md` OCCT-043: the **Symptom** adds the planning's crossing measurements ("a guard comparing the result with the boolean's own material reading passed 6 of the wrong fuses and every wrong cut: a crossing tool cannot be checked by booleans"); **aicad's handling**: "`kernel/helix.py`: a helical tool is clipped 0.01mm inside the body's material along its axis (`axial_range`, `MARGIN`), and every helical boolean is checked against the profile's Pappus volume and the solid count (`join`, `_check`); a failure retries with one solid per turn (bd_warehouse's method: 24 of 24 phases right, even crossing), then `feature-failed` names the guard. A modelled internal thread cuts its countersinks after the groove (G2a Task 4), which removes the lip the inside clip leaves"; **Status:** handled; **Trigger** adds `tests/helix/test_helical_sweep.py::test_every_seam_phase_gives_the_same_solid` and `::test_a_forced_failure_retries_per_turn`. The Index row reads `handled`.

- [ ] **Step 9: Run the tests:** `uv run pytest tests/helix/ tests/test_reference.py tests/test_tree.py tests/kernel/test_boolean_guards.py -q`. Expected: all pass (`test_boolean_guards.py` holds `_require_sound`'s behaviour; it now returns a value, nothing else changes).

- [ ] **Step 10: Commit:**

```bash
git add src/aicad/core/features.py src/aicad/kernel/helix.py src/aicad/kernel/ops.py src/aicad/kernel/evaluate.py \
  src/aicad/tree.py src/aicad/reference.py src/aicad/__init__.py README.md docs/superpowers/occt-issues.md \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/helix/
git commit -m "G2a Task 2: HelicalSweep: a true helical sweep clipped inside its body (OCCT-043), its Pappus volume guard and the per-turn retry

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 3: `aicad.thread`: thread specs, `[fits] thread`, the FDM floor and ISO 4032 nuts

**Files:**
- Create: `src/aicad/thread/__init__.py`, `src/aicad/thread/spec.py`, `tests/threads/__init__.py` (empty), `tests/threads/test_spec.py`.
- Modify: `src/aicad/profile.py` (module docstring :12-16; `Profile.thread_clearance` after `hole_allowance` :90; `__post_init__` :106-111; `_KNOWN_PRINTER_KEYS` :171; the `[fits]` parser :372-395; `thread_clearance_for()` after `gear_backlash_for` :240-250), `src/aicad/diagnostics.py` (`bad-thread` in `STOPPING`, after `bad-gear`), `src/aicad/__init__.py` (`thread` a subpackage like `hole`: `__getattr__`, `__dir__`, `__all__`), main spec §4.2 (`bad-thread`), `tests/test_profile.py` (one edit below), `tests/test_meta.py` (one edit below).

**Interfaces:**
- *Consumes:* `Sketch.path`, `active_profile`, the catalog's `Bolt`.
- *Produces:*
  - `ThreadSpec(designation: str, family: str, major_d: Quantity, pitch: Quantity, hand: str = "right", source: str = "")`, frozen. Properties: `d` (= `major_d`), `name` (= `designation`), `label` (`"M10x1.5"`, `" LH"` appended for a left hand), `thread_angle` (60deg metric, 30deg Tr), `flank_angle` (half of it), `depth` (metric 5H/8, Tr P/2), `pitch_d`, `minor_d` (Quantities). Methods: `half_width(rho: float) -> float` (mm, the basic tooth at basic radius rho), `form(external=True, process="fdm", profile=None) -> ThreadForm`, `profile(external=True, process="fdm", profile=None) -> Sketch`, `clearance(process="fdm", profile=None) -> Quantity`, `to_plain() -> dict`.
  - `ThreadForm(spec, external, crest_r, root_r, clearance, points, tolerance, warning)`, frozen; floats in mm. `crest_r` the major radius moved by the clearance; `root_r` the core (external) or the bore (internal) radius; `points` the outline `((u, v), ...)` counterclockwise, centred on v = 0, the foot 0.05mm below `root_r`; `tolerance` `"6g"`/`"6H"` (metric) or `"7e"`/`"7H"` (Tr) when not FDM, else None; `warning` the M5 note or None. Properties `sketch` (a `Sketch.path`, keys `flank_lo`, `crest`, `flank_hi`, `foot`), `v_span` `(v_min, v_max)`; method `swept(r_min) -> (area, centroid radius)` of the outline's part at u ≥ r_min.
  - `metric(name: str, hand="right") -> ThreadSpec` (`"M10"`: ISO 262 coarse; `"M10x1.25"`: the pitch given), `trapezoidal(name: str, hand="right") -> ThreadSpec` (`"Tr10x2"`), `thread_of(bolt: Bolt) -> ThreadSpec`, `nut_hex(t: ThreadSpec) -> NutHex`; `NutHex(across_flats: Quantity, thickness: Quantity, source: str)`.
  - `ThreadError` (`bad-thread`); `COARSE`, `NUTS`, `FLOOR_D = 5.0`, `RELIABLE_D = 6.0`, `FOOT = 0.05`; the sources `ISO_68_1`, `ISO_262`, `ISO_2904`, `ISO_4032`, `FDM_FLOOR`, `CLEARANCE`.
  - `Profile.thread_clearance: Quantity = 0.2 * mm` (`[fits] thread`, a length ≥ 0); `thread_clearance_for(profile=None) -> Quantity`.

- [ ] **Step 1: Write the failing tests.** `tests/threads/test_spec.py`:

```python
"""Thread specs (G2a Task 3, spec §2.1): ISO 68-1's basic metric profile and ISO 262's coarse pitches, ISO 2904's
trapezoidal one, the forms a process prints (the FDM clearance applied once, the size floor, the tolerance class
named elsewhere), ISO 4032's hex nut, and [fits] thread."""
import math

import pytest

from aicad import M3, UNC6_32, mm, thread
from aicad.profile import Profile, ProfileError, load_profile
from aicad.thread import ThreadError

FDM = Profile(process="fdm")


def test_m10_is_iso_68_1():
    t = thread.metric("M10")
    assert t.designation == "M10x1.5" and t.pitch == 1.5 * mm and t.major_d == 10 * mm
    assert t.pitch_d.value == pytest.approx(9.025721, abs=1e-6)  # spec §7.1: d2 9.026
    assert t.minor_d.value == pytest.approx(8.376202, abs=1e-6)  # spec §7.1: D1 8.376
    assert t.thread_angle.value == 60 and t.flank_angle.value == 30
    assert t.depth.value == pytest.approx(5 / 8 * math.sqrt(3) / 2 * 1.5, abs=1e-12)
    assert "ISO 68-1" in t.source and "ISO 261/262" in t.source


@pytest.mark.parametrize("size, pitch", [(3, 0.5), (4, 0.7), (5, 0.8), (6, 1.0), (8, 1.25), (10, 1.5), (12, 1.75),
                                         (16, 2.0), (20, 2.5)])
def test_the_coarse_pitches_are_iso_262(size, pitch):
    assert thread.metric(f"M{size}").pitch == pitch * mm


def test_a_fine_pitch_is_given_and_a_left_hand_named():
    t = thread.metric("M10x1.25", hand="left")
    assert t.pitch == 1.25 * mm and t.label == "M10x1.25 LH"


def test_tr10x2_is_iso_2904():
    t = thread.trapezoidal("Tr10x2")
    assert t.thread_angle.value == 30 and t.flank_angle.value == 15
    assert t.pitch_d == 9 * mm and t.minor_d == 8 * mm and t.depth == 1 * mm
    assert t.half_width(5.0) == pytest.approx(0.5 - 0.5 * math.tan(math.radians(15)), abs=1e-12)


@pytest.mark.parametrize("make, words", [
    (lambda: thread.metric("M7"), "M7 has no coarse pitch in aicad's ISO 262 table (M3, M4, M5, M6, M8, M10, M12, "
                                  "M16, M20): give it, thread.metric(\"M7x1\")"),
    (lambda: thread.metric("X10"), 'a metric thread is named like "M10" or "M10x1.25"'),
    (lambda: thread.metric("M10x0"), "pitch must be more than 0mm"),
    (lambda: thread.trapezoidal("Tr10"), 'a trapezoidal thread is named like "Tr10x2"'),
    (lambda: thread.metric("M10", hand="up"), 'hand is "right" or "left"'),
])
def test_bad_designations_are_bad_thread(make, words):
    with pytest.raises(ThreadError) as exc:
        make()
    assert exc.value.code == "bad-thread" and words in exc.value.message, exc.value.message


def test_on_fdm_the_clearance_is_applied_once_per_side():
    """Spec §7.1: the external thread moves 0.2mm in, the internal 0.2mm out; a tapped bore is D1 + 0.4mm,
    with no [fits] hole on top."""
    t = thread.metric("M10")
    screw, nut = t.form(external=True, process="fdm", profile=FDM), t.form(external=False, process="fdm", profile=FDM)
    assert screw.clearance == nut.clearance == 0.2
    assert screw.crest_r == pytest.approx(4.8) and screw.root_r == pytest.approx(8.376202 / 2 - 0.2, abs=1e-6)
    assert nut.crest_r == pytest.approx(5.2) and 2 * nut.root_r == pytest.approx(8.776202, abs=1e-6)
    assert screw.tolerance is None and nut.tolerance is None and screw.warning is None


def test_elsewhere_the_basic_profile_and_its_tolerance_class():
    t = thread.metric("M10")
    screw, nut = t.form(external=True, process="cnc"), t.form(external=False, process="cnc")
    assert screw.clearance == 0 and screw.crest_r == 5.0 and 2 * nut.root_r == pytest.approx(8.376202, abs=1e-6)
    assert (screw.tolerance, nut.tolerance) == ("6g", "6H")
    assert thread.trapezoidal("Tr10x2").form(external=False, process="none").tolerance == "7H"


def test_the_outline_is_the_basic_trapezoid_with_its_foot():
    form = thread.metric("M10").form(external=True, process="fdm", profile=FDM)
    (u0, v0), (u1, v1), (u2, v2), (u3, v3) = form.points
    assert u1 == u2 == pytest.approx(4.8) and v2 - v1 == pytest.approx(1.5 / 8)  # the crest, P/8
    assert u0 == u3 == pytest.approx(form.root_r - 0.05)
    assert form.v_span == (pytest.approx(v0), pytest.approx(v3)) and v3 == -v0
    sketch = form.sketch
    assert sketch.kind == "path" and sketch.span("v") == pytest.approx((u0, u1))
    area, rc = form.swept(form.root_r)
    wa, wb = 2 * thread.metric("M10").half_width(5.0 - form.spec.depth.value), 1.5 / 8
    assert area == pytest.approx(form.spec.depth.value * (wa + wb) / 2, rel=1e-9)
    assert form.root_r < rc < form.crest_r


def test_below_m5_is_refused_on_fdm_and_m5_warns():
    with pytest.raises(ThreadError) as exc:
        thread.metric("M4").form(external=True, process="fdm", profile=FDM)
    assert "printed threads below M5 do not hold; use hole.insert(...) or a pilot" in exc.value.message
    assert thread.metric("M4").form(external=True, process="cnc").clearance == 0  # machined: fine
    warning = thread.metric("M5").form(external=True, process="fdm", profile=FDM).warning
    assert "M6 and up print reliably" in warning


def test_nut_hex_is_iso_4032():
    n = thread.nut_hex(thread.metric("M10"))
    assert (n.across_flats, n.thickness) == (16 * mm, 8.4 * mm) and "ISO 4032" in n.source
    assert thread.nut_hex(thread.metric("M3")).across_flats == M3.nut_af  # the catalog's own ISO 4032 row
    with pytest.raises(ThreadError):
        thread.nut_hex(thread.trapezoidal("Tr10x2"))


def test_a_catalog_bolt_gives_its_thread_and_an_inch_one_is_refused():
    assert thread.thread_of(M3).designation == "M3x0.5"
    with pytest.raises(ThreadError) as exc:
        thread.thread_of(UNC6_32)
    assert "not a metric thread" in exc.value.message


def test_fits_thread_reads_from_project_toml(tmp_path):
    assert Profile().thread_clearance == 0.2 * mm
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\nthread = "0.3mm"\n')
    p = load_profile(tmp_path / "project.toml")
    assert p.thread_clearance == 0.3 * mm
    assert thread.metric("M10").form(external=True, process="fdm", profile=p).crest_r == pytest.approx(4.7)
    (tmp_path / "project.toml").write_text('[fits]\nthread = "-0.1mm"\n')
    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert exc.value.path == "fits.thread"
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/threads/test_spec.py -q` gives `ImportError: cannot import name 'thread' from 'aicad'`.

- [ ] **Step 3: `[fits] thread`.** In `profile.py`: the module docstring's `[fits]` item adds "and `thread`, a printed thread's clearance per side (default 0.2mm; G2a)"; the field

```python
    # `[fits] thread` (G2a): a printed thread's clearance per side, a radial shift: an external thread moves in by it,
    # an internal one out (`aicad.thread`; the G2a research's measured zero-overlap window, BOSL2's practice). Not in
    # `fits`, whose keys are fit() modes.
    thread_clearance: Quantity = 0.2 * mm
```

`__post_init__` checks it like the hole allowance (`_bad_thread_clearance`, path `fits.thread`: "expected a length like 0.2mm" / "a printed thread's clearance is 0mm or more (0.2mm suits FDM), got ..."); `_KNOWN_PRINTER_KEYS` leaves out `"thread_clearance"`; the parser gains `if key == "thread": ... kwargs["thread_clearance"] = clearance; continue` and the unknown-key list `sorted([*defaults, "gear_backlash", "hole", "thread"])`; and

```python
def thread_clearance_for(profile: "Profile | None" = None) -> Quantity:
    """A printed thread's clearance per side, `[fits] thread` (G2a): read through the profile, so a part that uses
    it holds it in its cache key."""
    p = profile if profile is not None else active_profile()
    return p.thread_clearance
```

- [ ] **Step 4: The specs.** `src/aicad/thread/spec.py`:

```python
"""Thread specs (G2a spec §2.1): a screw thread as a value. ISO 68-1's basic metric profile with ISO 262's coarse
pitches, ISO 2904's trapezoidal one; the form a process prints (on FDM the basic profile moved by `[fits] thread`
per side and the size floor; elsewhere the basic profile and the tolerance class to put on the drawing); ISO 4032's
hex nut for a printed nut's outline. Every number carries its source. Pure Python: never imports OCP or
aicad.kernel."""
import math
import re
from dataclasses import dataclass

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.profile import Profile, active_profile, thread_clearance_for

ISO_68_1 = ("ISO 68-1 basic profile: H = 0.866P, d2 = d - 0.6495P, D1 = d - 1.0825P, crest P/8 (Wikipedia, ISO metric "
            "screw thread: https://en.wikipedia.org/wiki/ISO_metric_screw_thread)")
ISO_262 = ("ISO 261/262 coarse pitches (Wikipedia, ISO metric screw thread; Optimas: "
           "https://optimas.com/technical-resources/tapping-sizes/)")
ISO_2904 = ("ISO 2904 trapezoidal (Tr): 30deg, depth P/2, d2 = d - P/2 (Wikipedia, Trapezoidal thread forms: "
            "https://en.wikipedia.org/wiki/Trapezoidal_thread_forms; bd_warehouse's TrapezoidalThread)")
ISO_4032 = "ISO 4032 hex nuts: s (across flats) and m max (height), ISO 4032's table (M3 to M6 as aicad's catalog has them)"
FDM_FLOOR = ("printed threads below M5 do not hold (Hubs: https://www.hubs.com/knowledge-base/how-assemble-3d-printed-"
             "parts-threaded-fasteners/); M6 and up print reliably (JLC3DP: https://jlc3dp.com/help/article/"
             "3D-Printing-Design-Guideline)")
CLEARANCE = ("[fits] thread, a radial clearance per side on FDM: 0.2mm opens a zero-overlap window of about +-30deg "
             "on an M10 (the G2a research's measurement; BOSL2's $slop practice)")

COARSE = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25, 10: 1.5, 12: 1.75, 16: 2.0, 20: 2.5}  # ISO 262, mm
NUTS = {3: (5.5, 2.4), 4: (7.0, 3.2), 5: (8.0, 4.7), 6: (10.0, 5.2), 8: (13.0, 6.8), 10: (16.0, 8.4),
        12: (18.0, 10.8), 16: (24.0, 14.8), 20: (30.0, 18.0)}  # ISO 4032: (s, m max), mm
FLOOR_D = 5.0  # mm: a metric thread under this is refused on FDM
RELIABLE_D = 6.0  # mm: from this up a printed metric thread is reliable; M5 warns
FOOT = 0.05  # mm: the outline runs this far into the core or bore, so the boolean overlaps (bd_warehouse)
HANDS = ("right", "left")
_METRIC = re.compile(r"M(\d+(?:\.\d+)?)(?:\s*[xX×]\s*(\d+(?:\.\d+)?))?")
_TRAPEZOIDAL = re.compile(r"Tr\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)")


class ThreadError(AicadError):
    """A thread refused at its line (G2a spec §5): an unknown designation, a size below the FDM floor, or a profile
    that does not fit its stock (`bad-thread`)."""

    code = "bad-thread"


def _hand(hand: object, source: str | None) -> str:
    if hand not in HANDS:
        raise ThreadError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
    return hand


def _clip(points, r_min: float) -> list:
    """The polygon `points` cut to u >= r_min (Sutherland-Hodgman against one line)."""
    out = []
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        if p[0] >= r_min:
            out.append(p)
        if (p[0] >= r_min) != (q[0] >= r_min):
            t = (r_min - p[0]) / (q[0] - p[0])
            out.append((r_min, p[1] + t * (q[1] - p[1])))
    return out


def _area_centroid_u(points) -> tuple[float, float]:
    """The shoelace area of a polygon and its centroid's u."""
    a = cu = 0.0
    for i, (u0, v0) in enumerate(points):
        u1, v1 = points[(i + 1) % len(points)]
        cross = u0 * v1 - u1 * v0
        a += cross
        cu += (u0 + u1) * cross
    return abs(a) / 2, cu / (3 * a)


@dataclass(frozen=True)
class ThreadForm:
    """A thread as a process prints it (G2a spec §2.1): the basic outline moved by the clearance (in for an
    external thread, out for an internal one, on FDM), in the axial half-plane (u the radius, v along the axis,
    centred on v = 0). `root_r` is the core's radius (external) or the bore's (internal); the outline's foot runs
    `FOOT` below it. `tolerance` names the class to put on a drawing (not FDM); `warning` the M5 note."""

    spec: "ThreadSpec"
    external: bool
    crest_r: float
    root_r: float
    clearance: float
    points: tuple
    tolerance: str | None
    warning: str | None

    @property
    def v_span(self) -> tuple[float, float]:
        vs = [v for _, v in self.points]
        return min(vs), max(vs)

    @property
    def sketch(self) -> Sketch:
        """The outline as a `Sketch.path`: foot, lower flank, crest, upper flank (keys `flank_lo`, `crest`,
        `flank_hi`, `foot`), counterclockwise."""
        (u0, v0), *rest = self.points
        path = Sketch.path(start=(u0 * mm, v0 * mm))
        for (u, v), key in zip(rest, ("flank_lo", "crest", "flank_hi")):
            path = path.line_to((u * mm, v * mm), key=key)
        return path.close(key="foot")

    def swept(self, r_min: float) -> tuple[float, float]:
        """The area (mm²) and centroid radius (mm) of the outline's part at u >= r_min: what the thread adds
        beyond its core, or cuts beyond its bore (the kernel's analytic guard, by Pappus)."""
        return _area_centroid_u(_clip(list(self.points), r_min))


@dataclass(frozen=True)
class NutHex:
    """A hex nut's outline for a printed nut: `Sketch.polygon(6, across_flats=n.across_flats)`, `n.thickness`
    high (ISO 4032)."""

    across_flats: Quantity
    thickness: Quantity
    source: str


@dataclass(frozen=True)
class ThreadSpec:
    """A screw thread (G2a spec §2.1): `thread.metric("M10")`, `thread.trapezoidal("Tr10x2")`. `family` is
    `"metric"` (ISO 68-1, 60deg) or `"trapezoidal"` (ISO 2904, 30deg). Its dimensions are the basic profile's;
    `form()` gives what a process prints."""

    designation: str
    family: str
    major_d: Quantity
    pitch: Quantity
    hand: str = "right"
    source: str = ""

    @property
    def d(self) -> Quantity:
        """The major diameter (a `Bolt`'s `d`, so a hole check reads either)."""
        return self.major_d

    @property
    def name(self) -> str:
        return self.designation

    @property
    def label(self) -> str:
        return self.designation + (" LH" if self.hand == "left" else "")

    @property
    def thread_angle(self) -> Quantity:
        return (60.0 if self.family == "metric" else 30.0) * deg

    @property
    def flank_angle(self) -> Quantity:
        """Half the thread angle: each flank's angle from the radial line (30deg metric, 15deg Tr)."""
        return self.thread_angle / 2

    @property
    def depth(self) -> Quantity:
        """The basic thread depth: 5H/8 (metric, H = 0.866P), P/2 (Tr)."""
        p = self.pitch.value
        return (5 / 8 * math.sqrt(3) / 2 * p if self.family == "metric" else p / 2) * mm

    @property
    def pitch_d(self) -> Quantity:
        """d2: d - 0.6495P (metric, d - 3H/4), d - P/2 (Tr)."""
        d, p = self.major_d.value, self.pitch.value
        return (d - 3 / 4 * math.sqrt(3) / 2 * p if self.family == "metric" else d - p / 2) * mm

    @property
    def minor_d(self) -> Quantity:
        """The basic minor diameter (an internal thread's D1): d - 1.0825P (metric, d - 5H/4), d - P (Tr)."""
        return self.major_d - 2 * self.depth

    def half_width(self, rho: float) -> float:
        """Half the basic tooth's axial width at basic radius `rho` (mm): P/4 at the pitch radius, narrowing
        outward along the flanks."""
        return self.pitch.value / 4 - (rho - self.pitch_d.value / 2) * math.tan(math.radians(self.flank_angle.value))

    def clearance(self, process: str = "fdm", profile: Profile | None = None) -> Quantity:
        """The clearance per side `form()` applies: `[fits] thread` on FDM, else 0mm."""
        return thread_clearance_for(profile) if process == "fdm" else 0 * mm

    def form(self, external: bool = True, process: str = "fdm", profile: Profile | None = None) -> ThreadForm:
        """The thread a `process` part gets (G2a spec §2.1): on FDM the basic outline moved `[fits] thread` in
        (external) or out (internal), a metric thread below M5 refused (`bad-thread`) and M5 warned; elsewhere the
        basic outline and the tolerance class for the drawing (6g/6H metric, 7e/7H Tr, typical)."""
        p = profile if profile is not None else active_profile()
        fdm = process == "fdm"
        d = self.major_d.value
        if fdm and self.family == "metric" and d < FLOOR_D - 1e-9:
            raise ThreadError(f"{self.label}: printed threads below M5 do not hold; use hole.insert(...) or a pilot "
                              f"(hole.pilot(...)) for a screw into a print, and buy the screw",
                              source=caller_source())
        c = self.clearance(process, p).value
        shift = -c if external else c
        big = d / 2
        foot = big - self.depth.value - FOOT
        points = ((foot + shift, -self.half_width(foot)), (big + shift, -self.half_width(big)),
                  (big + shift, self.half_width(big)), (foot + shift, self.half_width(foot)))
        if fdm:
            tolerance = None
        elif self.family == "metric":
            tolerance = "6g" if external else "6H"
        else:
            tolerance = "7e" if external else "7H"
        warning = (f"{self.label} prints, but M6 and up print reliably ({FDM_FLOOR})"
                   if fdm and self.family == "metric" and d < RELIABLE_D - 1e-9 else None)
        return ThreadForm(self, external, big + shift, big - self.depth.value + shift, c, points, tolerance, warning)

    def profile(self, external: bool = True, process: str = "fdm", profile: Profile | None = None) -> Sketch:
        """`form(...).sketch`: the outline for a `HelicalSweep`."""
        return self.form(external, process, profile).sketch

    def to_plain(self) -> dict:
        return {"designation": self.designation, "family": self.family, "major_d": self.major_d.to_plain(),
                "pitch": self.pitch.to_plain(), "hand": self.hand}


def _number(text: str) -> float:
    return float(text)


def metric(name: str, hand: str = "right") -> ThreadSpec:
    """An ISO metric thread: `"M10"` (ISO 262's coarse pitch, 1.5mm) or `"M10x1.25"` (the pitch given)."""
    source = caller_source()
    _hand(hand, source)
    m = _METRIC.fullmatch(name.strip()) if isinstance(name, str) else None
    if m is None:
        raise ThreadError(f'a metric thread is named like "M10" or "M10x1.25", got {value_text(name)}',
                          source=source)
    d = _number(m.group(1))
    if m.group(2) is None:
        if d not in COARSE:
            sizes = ", ".join(f"M{k}" for k in COARSE)
            raise ThreadError(f"M{d:g} has no coarse pitch in aicad's ISO 262 table ({sizes}): give it, "
                              f'thread.metric("M{d:g}x1")', source=source)
        pitch = COARSE[int(d)]
    else:
        pitch = _number(m.group(2))
    if not pitch > 0:
        raise ThreadError(f"{name}: the pitch must be more than 0mm", source=source)
    if pitch > d / 3:
        raise ThreadError(f"{name}: a pitch of {pitch:g}mm on {d:g}mm is not a metric thread (at most d/3)",
                          source=source)
    return ThreadSpec(f"M{d:g}x{pitch:g}", "metric", d * mm, pitch * mm, hand, f"{ISO_68_1}; {ISO_262}")


def trapezoidal(name: str, hand: str = "right") -> ThreadSpec:
    """An ISO 2904 trapezoidal thread, `"Tr10x2"` (30deg, depth P/2)."""
    source = caller_source()
    _hand(hand, source)
    m = _TRAPEZOIDAL.fullmatch(name.strip()) if isinstance(name, str) else None
    if m is None:
        raise ThreadError(f'a trapezoidal thread is named like "Tr10x2" (diameter x pitch), got {value_text(name)}',
                          source=source)
    d, pitch = _number(m.group(1)), _number(m.group(2))
    if not 0 < pitch < d / 2:
        raise ThreadError(f"{name}: the pitch must be more than 0mm and under half the diameter", source=source)
    return ThreadSpec(f"Tr{d:g}x{pitch:g}", "trapezoidal", d * mm, pitch * mm, hand, ISO_2904)


def thread_of(bolt) -> ThreadSpec:
    """A catalog `Bolt`'s thread: metric when its data are a metric size (d in tenths of a mm, a pitch in 0.05mm
    steps, as `hole.designation` judges); an inch screw is `bad-thread` (UNF, BSP and NPT are later)."""
    d, p = bolt.d.value, bolt.pitch.value if bolt.pitch is not None else 0.0
    metric_size = abs(d * 10 - round(d * 10)) < 1e-6 and p > 0 and abs(p / 0.05 - round(p / 0.05)) < 1e-6
    if not metric_size:
        raise ThreadError(f"{bolt.name} is not a metric thread: aicad models ISO metric and trapezoidal threads "
                          f"(UNF, BSP and NPT are later); use hole.insert(...) or a pilot", source=caller_source())
    return ThreadSpec(f"M{d:g}x{p:g}", "metric", bolt.d, bolt.pitch, "right", f"{ISO_68_1}; {ISO_262}")


def nut_hex(t: ThreadSpec) -> NutHex:
    """ISO 4032's hex nut for `t` (M3 to M20): its outline across flats and its height, for a printed nut."""
    source = caller_source()
    d = t.major_d.value
    if t.family != "metric" or d not in NUTS:
        sizes = ", ".join(f"M{k}" for k in NUTS)
        raise ThreadError(f"ISO 4032 lists metric nuts ({sizes}); for {t.label} give the nut's size yourself",
                          source=source)
    s, m = NUTS[int(d)]
    return NutHex(s * mm, m * mm, ISO_4032)
```

`src/aicad/thread/__init__.py`:

```python
"""Threads (G2a spec §2): `from aicad import thread`, then `thread.metric("M10")` (ISO 68-1, ISO 262's coarse
pitch) or `thread.trapezoidal("Tr10x2")`, a `ThreadSpec`; `Thread(t, length).on(face)` an external thread,
`Holes(hole.tapped(t))` an internal one, `threads_mate(screw.thread, nut.tapped)` the proof that they mate;
`thread.nut_hex(t)` ISO 4032's nut. `aicad help threads` has the rest. Pure Python: never imports OCP or
aicad.kernel."""
from aicad.thread.spec import (COARSE, FLOOR_D, NUTS, RELIABLE_D, NutHex, ThreadError, ThreadForm, ThreadSpec, metric,
                               nut_hex, thread_of, trapezoidal)

__all__ = ["COARSE", "FLOOR_D", "NUTS", "NutHex", "RELIABLE_D", "ThreadError", "ThreadForm", "ThreadSpec", "metric",
           "nut_hex", "thread_of", "trapezoidal"]
```

(Tasks 4, 5 and 10 add `Thread`, `threads_mate` and `threads_text` to it.)

- [ ] **Step 5: Codes and names.** `diagnostics.STOPPING` gains `"bad-thread"` with the comment "a thread refused at its line (G2a, aicad.thread): an unknown designation, a size below the FDM floor, a profile that does not fit its stock"; main spec §4.2 a line in the same form as `bad-gear`'s: "`bad-thread` (error): a thread (`aicad.thread`, `Thread`, a modelled `hole.tapped`) refused at its line: an unknown designation, a metric size below M5 on FDM, a thread that does not fit its stock (*G2a*)". `aicad/__init__.py`: `__getattr__`'s subpackage tuple becomes `("cards", "hole", "thread")`, `__dir__`'s set gains `"thread"`, `__all__` gains `"thread"`.

- [ ] **Step 6: The listed edits to existing tests.**
  - `tests/test_profile.py:287`: the expected message becomes `"unknown key (keys: clearance, close, gear_backlash, hole, press, thread)"`. Reason: `[fits] thread` is a new key (spec §2.1), and the message lists every key.
  - `tests/test_meta.py:72-75`: `PURE` gains `"aicad.thread"`. Reason: the new package is pure (spec §2.1, "`ThreadSpec` (pure)"), and this is where purity is enforced.

- [ ] **Step 7: Run the tests:** `uv run pytest tests/threads/test_spec.py tests/test_profile.py tests/test_meta.py tests/test_errors.py -q`. Expected: all pass.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/thread/ src/aicad/profile.py src/aicad/diagnostics.py src/aicad/__init__.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/threads/ tests/test_profile.py tests/test_meta.py
git commit -m "G2a Task 3: aicad.thread: ISO 68-1 and ISO 2904 thread specs, [fits] thread, the FDM floor, ISO 4032 nuts

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 4: Where threads are made: the `Thread` feature and modelled tapped holes

**Files:**
- Create: `src/aicad/thread/feature.py` (`Thread`), `src/aicad/kernel/threads.py`, `tests/threads/parts.py`, `tests/threads/test_thread.py`, `tests/threads/test_tapped.py`.
- Modify:
  - `src/aicad/core/features.py`: `HelicalSweep`'s placement methods move into a mixin `SinglePlacement(Placeable)` (`placement`, `on_ref`, `pattern_count`, `_set_placement`, `inputs`), used by `HelicalSweep` and `Thread`;
  - `src/aicad/kernel/helix.py`: `axial_range(..., span=None)` (the tube only over `span`, mm along n); `swept_tool(..., flank="flank", ends="ends", index=None)` (the role names and instance its faces carry);
  - `src/aicad/kernel/evaluate.py`: `_apply` dispatches `Thread` to `_apply_thread`; `_DERIVED_OPS[Thread] = "thread"`; `src/aicad/kernel/ops.py`: `DERIVED_ROLES["thread"] = frozenset({"flank", "bevel"})`;
  - `src/aicad/hole/make.py` (`tapped`, :175-185), `src/aicad/hole/spec.py` (`HoleSpec` :114-132 gains `thread_spec` and `modelled`; `Resolved` :99-111 gains `thread`; `resolve` :155-194 and `explain` :196-202; `_floor_on_fdm` beside `_tapped_on_fdm` :251-262), `src/aicad/hole/help.py` (:83-85, the tapped refusal sentence), `src/aicad/kernel/holes.py` (`spec_holes` :58-103: the thread after the bore, `ThreadError` re-raised at the line, the M5 note);
  - `src/aicad/thread/__init__.py` and `src/aicad/thread/spec.py` (`note_profile_reads`), `src/aicad/__init__.py` (`Thread` lazy from `aicad.thread.feature`, in `__all__`), `src/aicad/reference.py` (`FEATURES` gains `Thread`; `METHODS[Thread]`), `src/aicad/tree.py` (`feature_args`: a `Thread`'s `thread`, `length`, `bevel`), `README.md` (features section regenerated), `src/aicad/diagnostics.py` (`printed-thread-small` in `ALLOWABLE`), main spec §3.4 (`Thread`) and §4.2 (`printed-thread-small`; `bad-hole`'s and `bad-thread`'s lines updated for `hole.tapped` on FDM);
  - the four existing tests below.

**Interfaces:**
- *Consumes:* Task 2's `helix` (`meridian`, `profile_area`, `pappus`, `swept_tool`, `join`, `MARGIN`), Task 3's `ThreadSpec.form`, `ThreadForm.sketch`, `.swept`, `.v_span`, `FOOT`, `FLOOR_D`, `thread_of`; `ops.extrude`, `ops.fuse`, `ops.cut`, `_placed_frames`, `record_roles`, `placement_frame`, `sketch_face`, `aicad.process.process_of`.
- *Produces:*
  - `Thread(spec: ThreadSpec, length: Quantity, *, bevel: bool = False)` (a `Feature`, `SinglePlacement`): `.spec`, `.length` (mm float), `.bevel`; roles `side`, `flank`, `start`, `end`, `bevel`. `ThreadError` when `length` is under two pitches (plus the two lead-ins with `bevel`).
  - Evaluated: a core at the form's `root_r` (an `Extrude` of a circle, `length` along +n: `start`, `end`, `side`, frames as an extrude's), the tooth swept 0.01mm inside it and fused under the analytic guard, then with `bevel` 45deg cones at both ends; the frame recorded in `drilled[(thread, None)]`.
  - `threads.form_for(feature, *, external, notes=None) -> ThreadForm`; `threads.add_tooth(body, feature, frame, form, record) -> TaggedShape`; `threads.bevel(body, feature, frame, form) -> TaggedShape`; `threads.tapped_threads(result, feature, form, holes) -> TaggedShape`, `holes` a list of `(frame, index, centre, length, blind)`.
  - `hole.tapped(screw, modelled=None)`: `screw` a `Bolt` or a `ThreadSpec`; `HoleSpec.thread_spec` (a `ThreadSpec` or None), `HoleSpec.modelled` (`None`, `True`, `False`); `Resolved.thread` (the internal `ThreadForm` when modelled, else None).
  - `aicad.thread.spec.note_profile_reads(profile=None)`: reads `thread_clearance` and `process` for the cache key.
  - Code `printed-thread-small` (warning, allowable, not scopable): a metric M5 thread on FDM, at the feature's line.

- [ ] **Step 1: Write the failing tests.** `tests/threads/parts.py`:

```python
"""Test parts for the thread tests (G2a Tasks 4 and 5)."""
from aicad import Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, hole, mm, thread

M10 = thread.metric("M10")


class Screw(Part):
    """An FDM M10 screw: a head, and 15mm of thread on its top."""

    process = "fdm"
    length: Length = 15 * mm

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm)
        self.thread = Thread(M10, self.length).on(self.head.top)


class Rod(Part):
    """30mm of M10 alone (20 turns), machined: the basic profile."""

    process = "cnc"

    def build(self):
        self.thread = Thread(M10, 30 * mm)


class Beveled(Part):
    process = "fdm"

    def build(self):
        self.thread = Thread(M10, 15 * mm, bevel=True)


class Small(Part):
    """An M4 thread: below the FDM floor."""

    process = "fdm"

    def build(self):
        self.thread = Thread(thread.metric("M4"), 10 * mm)


class Five(Part):
    process = "fdm"

    def build(self):
        self.thread = Thread(thread.metric("M5"), 10 * mm)


class Nut(Part):
    """An ISO 4032 M10 nut, printed: its hex and a tapped hole through it."""

    process = "fdm"
    thickness: Length = 8.4 * mm

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=thread.nut_hex(M10).across_flats), self.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)


class Tapped(Part):
    """A block with one tapped hole, blind or through, of `spec`, on a part of `process`."""

    process = "fdm"

    def __init__(self, spec, depth=None, **params):
        super().__init__(**params)
        self.spec, self.depth = spec, depth

    def build(self):
        self.block = Extrude(Sketch.rect(20 * mm, 20 * mm), 12 * mm)
        self.tapped = Holes(self.spec, self.depth).through(self.block.end)
```

(`Tapped` keeps `spec` and `depth` as plain state set in `__init__`, as `SpurGear` keeps its `bore`; its tests set `process` with a subclass when they need another one.)

`tests/threads/test_thread.py`:

```python
"""The Thread feature (G2a Task 4, spec §2.2): a core at the minor diameter and the tooth swept 0.01mm inside it,
the analytic guard, the faces, the bevel, the FDM floor and the M5 warning, 20 turns under 2s."""
import math
import time

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import Thread, build, deg, mm, thread
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, solids_of, volume
from aicad.profile import Profile
from aicad.refs.tags import Tag
from aicad.thread import ThreadError
from tests.threads.parts import M10, Beveled, Five, Rod, Screw, Small

FDM = Profile(process="fdm")


def _swept(form, length: float) -> float:
    """The tooth beyond the core, by Pappus, over the run 0.01mm inside `length`."""
    area, rc = form.swept(form.root_r)
    v0, v1 = form.v_span
    return area * rc * 2 * math.pi * ((length - 0.01 - v1) - (0.01 - v0)) / 1.5


def test_a_printed_screw_is_its_head_core_and_tooth():
    built = evaluate(Screw())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    form = M10.form(external=True, process="fdm", profile=FDM)
    expected = math.pi * 64 * 5 + math.pi * form.root_r ** 2 * 15 + _swept(form, 15)
    assert volume(shape) == pytest.approx(expected, rel=0.005)


def test_its_faces_are_side_flank_start_and_end():
    p = Screw()
    built = evaluate(p)
    assert len(built.faces(p.thread.end)) == 1 and len(built.faces(p.thread.flank)) >= 4
    assert len(built.faces(p.thread.side)) >= 1
    end = built.body.frames[Tag(p.thread, "end")]
    assert end.origin == pytest.approx((0.0, 0.0, 20.0)) and end.n == pytest.approx((0.0, 0.0, 1.0))
    assert len(built.faces(p.thread.bevel)) == 0  # no bevel asked for


def test_its_frame_is_recorded_for_threads_mate():
    p = Screw()
    frame = evaluate(p).drilled[(p.thread, None)]
    assert frame.origin == pytest.approx((0.0, 0.0, 5.0)) and frame.n == pytest.approx((0.0, 0.0, 1.0))


def test_a_machined_thread_is_the_basic_profile():
    p = Rod()
    built = evaluate(p)
    radii = [BRepAdaptor_Surface(f.face).Cylinder().Radius() for f in built.faces(p.thread.side)
             if BRepAdaptor_Surface(f.face).GetType().name == "GeomAbs_Cylinder"]
    assert radii and all(r == pytest.approx(8.376202 / 2, abs=1e-6) for r in radii)


def test_twenty_turns_build_in_under_2s():
    """Spec §7.2: a 20-turn thread (M10, 30mm) builds in under 2s."""
    evaluate(Screw(length=3 * mm))  # warm the kernel's imports
    start = time.perf_counter()
    built = evaluate(Rod())
    assert time.perf_counter() - start < 2.0
    assert is_valid(built.body.shape)


def test_a_bevel_cuts_45deg_lead_ins_at_both_ends():
    p = Beveled()
    built = evaluate(p)
    assert len(built.faces(p.thread.bevel)) >= 2 and is_valid(built.body.shape)
    assert volume(built.body.shape) < volume(evaluate(Screw()).body.shape) - math.pi * 64 * 5


def test_below_m5_on_fdm_is_bad_thread_at_its_line():
    result = build(Small())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-thread"
    assert "printed threads below M5 do not hold; use hole.insert(...) or a pilot" in error.message
    assert error.source.endswith(f"parts.py:{_line('Thread(thread.metric(\"M4\")')}")


def test_m5_on_fdm_warns_and_can_be_allowed():
    result = build(Five())
    [warning] = [d for d in result.diagnostics if d.code == "printed-thread-small"]
    assert warning.level == "warning" and "M6 and up print reliably" in warning.message

    class Allowed(Five):
        def build(self):
            super().build()
            self.allow("printed-thread-small", reason="a test thread, printed once")

    assert not [d for d in build(Allowed()).diagnostics if d.code == "printed-thread-small" and not d.suppressed_reason]


def test_a_thread_too_short_is_bad_thread():
    with pytest.raises(ThreadError) as exc:
        Thread(M10, 2.9 * mm)
    assert "needs at least two pitches, 3mm" in exc.value.message
    with pytest.raises(ThreadError) as exc:
        Thread(M10, 4 * mm, bevel=True)
    assert "and its two lead-ins" in exc.value.message


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)
```

`tests/threads/test_tapped.py`:

```python
"""Modelled tapped holes (G2a Task 4, spec §2.2): on FDM the bore at D1 + 2c, the groove cut inside the material
under the analytic guard, 90deg countersinks at the open ends; machined holes stay cosmetic unless modelled=True;
below M5 refused, M5 warned; modelled=False keeps M6a's refusal on FDM."""
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import M3, M5, M6, UNC6_32, build, hole, mm, thread
from aicad.hole import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of
from aicad.profile import Profile
from aicad.thread import ThreadError
from tests.threads.parts import M10, Nut, Tapped

FDM, CNC = Profile(process="fdm"), Profile(process="cnc")


def _cylinder_radii(built, ref) -> list[float]:
    out = []
    for key in built.faces(ref):
        s = BRepAdaptor_Surface(key.face)
        if s.GetType().name == "GeomAbs_Cylinder":
            out.append(round(s.Cylinder().Radius(), 6))
    return sorted(set(out))


def test_a_printed_nut_is_bored_grooved_and_countersunk():
    p = Nut()
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    assert _cylinder_radii(built, p.tapped.wall) == [pytest.approx(8.776202 / 2, abs=1e-6)]  # D1 + 2 x 0.2, once
    assert len(built.faces(p.tapped.seat)) == 2  # a countersink at each open end
    assert len(built.faces(p.tapped.wall)) > 1  # the bore and the groove's faces


def test_the_fdm_resolution_says_what_it_built():
    resolved = hole.tapped(M10).resolve("fdm", FDM)
    assert resolved.thread is not None and not resolved.teardrop
    assert [s.d for s in resolved.segments] == [pytest.approx(8.776202, abs=1e-6)]
    text = hole.tapped(M10).explain("fdm", FDM)
    assert "thread: M10x1.5 modelled" in text and "[fits] thread 0.2mm a side" in text
    assert "countersinks: 90deg to 13.4mm at each open end" in text


def test_a_machined_tapped_hole_stays_cosmetic_unless_modelled():
    assert hole.tapped(M6).resolve("cnc", CNC).thread is None  # today's tap drill
    resolved = hole.tapped(M6, modelled=True).resolve("cnc", CNC)
    assert resolved.thread is not None and resolved.thread.tolerance == "6H"
    assert resolved.segments[0].d == pytest.approx(6 - 1.0825318 * 1.0, abs=1e-6)  # D1, basic
    assert "class 6H on the drawing" in hole.tapped(M6, modelled=True).explain("cnc", CNC)


def test_a_thread_spec_taps_too():
    spec = hole.tapped(thread.metric("M8"))
    assert spec.thread == "M8x1.25" and spec.thread_spec.designation == "M8x1.25"
    assert spec.resolve("fdm", FDM).thread.root_r == pytest.approx((8 - 1.0825318 * 1.25) / 2 + 0.2, abs=1e-6)


def test_below_m5_on_fdm_is_bad_thread_naming_the_insert():
    with pytest.raises(ThreadError) as exc:
        hole.tapped(M3).resolve("fdm", FDM)
    assert exc.value.message == ("M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a "
                                 "pilot, hole.pilot(M3, kind='machine')")


def test_m5_builds_with_a_warning():
    result = build(Tapped(hole.tapped(M5)))
    assert result.ok, str(result)
    assert [d.code for d in result.diagnostics if d.code == "printed-thread-small"] == ["printed-thread-small"]


def test_modelled_false_keeps_m6as_refusal_on_fdm():
    with pytest.raises(HoleError) as exc:
        hole.tapped(M6, modelled=False).resolve("fdm", FDM)
    assert "aicad models no printed threads yet" not in exc.value.message
    assert "hole.tapped(M6, modelled=False) is cosmetic" in exc.value.message


def test_an_inch_screw_cannot_be_modelled():
    with pytest.raises(ThreadError) as exc:
        hole.tapped(UNC6_32).resolve("fdm", FDM)
    assert "not a metric thread" in exc.value.message


def test_a_blind_tapped_hole_has_one_countersink():
    p = Tapped(hole.tapped(M10), 8 * mm)
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(built.faces(p.tapped.seat)) == 1


def test_a_tapped_hole_too_shallow_for_two_pitches_is_bad_thread():
    result = build(Tapped(hole.tapped(M10), 2.5 * mm))
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-thread" and "needs at least two pitches (3mm) of material" in error.message
```

(`modelled=False` on FDM keeps a `bad-hole` refusal whose sentence changes, since "aicad models no printed threads yet" is no longer true: "`hole.tapped(M6, modelled=False) is cosmetic: a print cannot take a tap drill and a thread as metadata; leave modelled out (a printed thread) or use hole.insert(...) or hole.pilot(M6, kind='machine')`".)

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/threads/test_thread.py tests/threads/test_tapped.py -q` gives `ImportError: cannot import name 'Thread' from 'aicad'`.

- [ ] **Step 3: The feature.** `src/aicad/thread/feature.py`:

```python
"""`Thread` (G2a spec §2.2): an external thread standing on a face. Pure Python: the kernel builds it
(`aicad.kernel.threads`)."""
from aicad.core.features import SinglePlacement
from aicad.core.graph import Feature, ModelError
from aicad.core.units import Quantity, positive, value_text
from aicad.thread.spec import ThreadError, ThreadSpec, note_profile_reads


class Thread(Feature, SinglePlacement):
    """An external thread of `spec`, `length` long, standing on the face it is placed `.on()` (or at the owner's
    origin, along +z): a core at the minor diameter and the tooth swept along a true helix 0.01mm inside it
    (`HelicalSweep`'s machinery, guarded against OCCT-043). On an FDM part the profile is moved `[fits] thread`
    toward the axis; a metric thread below M5 is refused there, M5 warned (`printed-thread-small`); on any other
    process it is the basic profile (6g on the drawing). `bevel=True` cuts a 45deg lead-in at both ends, from the
    major diameter down to the minor.

    Faces: `side` (the core between the teeth), `flank` (every face of the tooth), `start` and `end` (the core's
    ends, with nominal frames as an extrude's), `bevel` (the lead-ins). Never a pattern. `threads_mate(self.screw.
    thread, self.nut.tapped)` proves it mates with a tapped hole."""

    ROLES = ("side", "flank", "start", "end", "bevel")

    def __init__(self, spec: ThreadSpec, length: Quantity, *, bevel: bool = False):
        super().__init__()
        src = self._source
        if not isinstance(spec, ThreadSpec):
            raise ThreadError(f'Thread takes a thread spec like thread.metric("M10"), got {value_text(spec)}',
                              source=src)
        self.length = positive(length, "Thread length", src)
        if not isinstance(bevel, bool):
            raise ModelError(f"Thread bevel= must be True or False, got {value_text(bevel)}",
                             code="bad-feature-args", source=src)
        least = 2 * spec.pitch.value + (2 * spec.depth.value if bevel else 0.0)
        if self.length < least - 1e-9:
            lead = " and its two lead-ins" if bevel else ""
            raise ThreadError(f"a {spec.label} thread {self.length:g}mm long is too short: it needs at least two "
                              f"pitches{lead}, {least:g}mm", source=src)
        self.spec, self.bevel = spec, bevel
        self._placement = None
        note_profile_reads()  # the kernel forms the thread with these: the part's cache key holds them
```

(The message's "needs at least two pitches, 3mm" reads `least:g`; with a bevel the test's 4mm M10 needs 3 + 2 × 0.812 = 4.62mm.) `note_profile_reads` in `aicad/thread/spec.py`:

```python
def note_profile_reads(profile: Profile | None = None) -> None:
    """Read the profile fields a thread's evaluation uses (`[fits] thread`, the process), so a part recording one
    holds them in its cache key (`aicad.cache`), as a spec hole does."""
    p = profile if profile is not None else active_profile()
    p.thread_clearance, p.process  # noqa: B018 (the reads are the point)
```

`SinglePlacement` (core/features.py) is `HelicalSweep`'s placement methods moved into a `Placeable` subclass, its messages naming `type(self).__name__` ("a Thread is never a pattern"); `HelicalSweep` now subclasses it.

- [ ] **Step 4: The kernel.** `src/aicad/kernel/threads.py`:

```python
"""Modelled threads in the kernel (G2a spec §2.2): an external `Thread` (a core and its tooth) and a tapped
hole's internal thread (the groove, then its countersinks). Both sweep the thread's outline with `helix`'s
machinery 0.01mm inside their stock and check the boolean against the analytic volume of the outline beyond the
core or bore (Pappus): the stock is a coaxial cylinder, so that volume is exact (G2a Decision 6)."""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel import helix, ops
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.frames import Frame
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.process import process_of
from aicad.profile import active_profile
from aicad.refs.tags import Tag, TagTable
from aicad.thread.spec import FOOT, ThreadError, ThreadForm

PRINTED_THREAD_SMALL = "printed-thread-small"


def form_for(feature, *, external: bool, notes: list | None = None) -> ThreadForm:
    """`feature`'s thread as its part's process prints it; a refusal (`bad-thread`) at the feature's line, the M5
    warning a note there."""
    profile = active_profile()
    process = process_of(feature.owner, profile).value
    spec = feature.spec
    try:
        form = spec.form(external=external, process=process, profile=profile)
    except ThreadError as err:
        raise ThreadError(err.message, path=feature.path, source=feature._source) from None
    if form.warning is not None and notes is not None:
        notes.append((feature, PRINTED_THREAD_SMALL, form.warning))
    return form


def _tagged(shape, tag: Tag) -> TaggedShape:
    return TaggedShape(shape, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)}), {})


def _sweep(body, feature, frame: Frame, form: ThreadForm, lo: float, hi: float, *, cut: bool, flank: str,
           ends: str, index=None, record=None) -> TaggedShape:
    """The outline swept along `frame`'s axis over [lo, hi] (already 0.01mm inside the stock), joined under the
    analytic guard: the outline's part beyond `form.root_r`, by Pappus."""
    spec = form.spec
    pitch = spec.pitch.value
    sketch = form.sketch
    try:
        sf = sketch_face(sketch.kind, sketch.dims, helix.meridian(frame), owner=str(feature))
    except Exception as err:  # builtin-ok: any failure to draw the outline is the feature's
        raise KernelOpError(feature, f"thread outline failed: {err}") from err
    v0, v1 = form.v_span
    s0, s1 = lo - v0, hi - v1
    area, r_c = helix.profile_area(sf, frame)
    out_area, out_rc = form.swept(form.root_r)
    vt = helix.pappus(area, r_c, pitch, s0, s1)
    expected = helix.pappus(out_area, out_rc, pitch, s0, s1)

    def build(per_turn: bool) -> TaggedShape:
        tool = helix.swept_tool(feature, sf, frame, pitch, spec.hand == "right", s0, s1, per_turn=per_turn,
                                flank=flank, ends=ends, index=index)
        if record is not None:
            record(tool)
        return tool

    return helix.join(body, feature, build, cut=cut, vt=vt, expected=expected)


def add_tooth(body: TaggedShape, feature, frame: Frame, form: ThreadForm, record) -> TaggedShape:
    """A `Thread`'s tooth on its core: over [0.01, length - 0.01] of the core's own range."""
    return _sweep(body, feature, frame, form, helix.MARGIN, feature.length - helix.MARGIN, cut=False,
                  flank="flank", ends="flank", record=record)


def _cone_ring(base: Frame, at: float, direction: float, r_in: float, r_out: float, depth: float):
    """The material outside a 45deg cone at axial position `at` of `base`'s axis, opening toward `direction`
    (+1: +n), from radius `r_in` at the face to `r_out` `depth` in: a cylinder less the cone, both 0.5mm proud of
    the face (primitives: no helical tool)."""
    n = tuple(direction * c for c in base.n)
    origin = tuple(o + (at - 0.5 * direction) * c for o, c in zip(base.origin, base.n))
    ax = gp_Ax2(gp_Pnt(*origin), gp_Dir(*n))
    cylinder = BRepPrimAPI_MakeCylinder(ax, r_out + 0.5, depth + 0.5).Shape()
    cone = BRepPrimAPI_MakeCone(ax, r_in - 0.5, r_in + depth, depth + 0.5).Shape()
    return BRepAlgoAPI_Cut(cylinder, cone).Shape()


def bevel(body: TaggedShape, feature, frame: Frame, form: ThreadForm) -> TaggedShape:
    """A `Thread`'s 45deg lead-ins: at each end, everything outside the cone from 0.05mm under the core's radius
    at the face to the crest, `bevel`."""
    depth = form.crest_r - form.root_r + 0.05
    for at, direction in ((0.0, 1.0), (feature.length, -1.0)):
        ring = _cone_ring(frame, at, direction, form.root_r - 0.05, form.crest_r, depth)
        body = ops.cut(body, _tagged(ring, Tag(feature, "bevel")), feature)
    return body


def _countersink(result: TaggedShape, feature, frame: Frame, form: ThreadForm, at: float, direction: float,
                 index) -> TaggedShape:
    """A 90deg countersink at axial position `at`, opening toward `direction`: from radius crest + P at the face
    down to the bore, `seat` (G2a Decision 7: it removes the lip the inside-clipped thread leaves)."""
    mouth = form.crest_r + form.spec.pitch.value
    depth = mouth - form.root_r + 0.05
    n = tuple(direction * c for c in frame.n)
    origin = tuple(o + (at - 0.5 * direction) * c for o, c in zip(frame.origin, frame.n))
    cone = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*origin), gp_Dir(*n)), mouth + 0.5, form.root_r - 0.05,
                                depth + 0.5).Shape()
    return ops.cut(result, _tagged(cone, Tag(feature, "seat", index=index)), feature)


def tapped_threads(result: TaggedShape, feature, form: ThreadForm, holes: list) -> TaggedShape:
    """Each tapped hole's internal thread, after its bore (`kernel.holes.spec_holes`): `holes` holds
    `(face frame, index, centre, length, blind)`, the hole along -n from `centre`, `length` its bore tool's
    reach. The groove runs over the material along the hole's axis (within `length`) less 0.01mm at each end,
    cut under the analytic guard (`bad-thread` when that is under two pitches: the thread does not fit its
    stock); then a countersink at the mouth and, through, at the far side."""
    pitch = form.spec.pitch.value
    for f, index, centre, length, blind in holes:
        n = tuple(-c for c in f.n)
        frame = Frame(tuple(centre), f.u, helix._cross(n, f.u), n)
        found = helix.axial_range(result, frame, form.root_r - FOOT, form.crest_r, span=(0.0, length))
        lo, hi = (0.0, 0.0) if found is None else (max(found[0], 0.0), found[1])
        if hi - lo < 2 * pitch - 1e-9:
            raise ThreadError(f"{form.spec.label} needs at least two pitches ({2 * pitch:g}mm) of material along "
                              f"its hole; the hole has {hi - lo:.3g}mm", path=feature.path, source=feature._source)
        result = _sweep(result, feature, frame, form, lo + helix.MARGIN, hi - helix.MARGIN, cut=True, flank="wall",
                        ends="wall", index=index)
        result = _countersink(result, feature, frame, form, lo, 1.0, index)
        if not blind and hi < length - 1e-6:
            result = _countersink(result, feature, frame, form, hi, -1.0, index)
    return result
```

(`_cone_ring`'s inner cone runs from `r_in - 0.5` at 0.5mm outside the face to `r_in + depth` at `depth` inside: 45deg, so it passes `r_in` at the face. `helix._cross` is Task 1's helper.)

`helix.axial_range(body, frame, r_lo, r_hi, span=None)`: with `span=(a, b)` the tube runs from `a` to `b` along `frame.n` (from `frame.origin`), else over the body's whole reach. `helix.swept_tool(..., flank="flank", ends="ends", index=None)` tags with `Tag(feature, flank, index=index)` and `Tag(feature, ends, index=index)`.

In `evaluate.py`:

```python
def _apply_thread(feature: Thread, body: TaggedShape | None, datums: dict, roles: dict, notes: list | None,
                  drilled: dict | None) -> TaggedShape:
    """A `Thread` (G2a spec §2.2): its core (an extrude of a circle at the form's root radius, `length` along
    the frame's n: start, end, side), fused to the body; the tooth swept 0.01mm inside the core under the
    analytic guard (`threads.add_tooth`); the bevels. Its frame goes in `drilled`, where `threads_mate` reads its
    axis."""
    from aicad.kernel import threads

    frame = placement_frame(body, datums, feature.placement, feature, roles)
    if drilled is not None:
        drilled[(feature, None)] = frame
    form = threads.form_for(feature, external=True, notes=notes)
    core_sf = _sketch_face_of("circle", {"r": form.root_r}, frame, feature)
    core = _placed_frames(extrude(feature, core_sf, feature.length), feature, frame, feature.length, "start", "end")
    record_roles(roles, core, feature)
    _note_tool(feature, None, core.shape)
    body = core if body is None else fuse(body, core, feature)
    body = threads.add_tooth(body, feature, frame, form, lambda tool: record_roles(roles, tool, feature))
    if feature.bevel:
        body = threads.bevel(body, feature, frame, form)
    return body
```

where `_sketch_face_of(kind, dims, frame, feature)` wraps `sketch_face` raising the feature's `KernelOpError` (as `_sketch_face` does for a sketch; factor the try/except out of `_sketch_face`, evaluate.py:770-779). `_apply` gains `if isinstance(feature, Thread): return _apply_thread(feature, body, datums, roles, notes, drilled)` (import `Thread` from `aicad.thread.feature`).

- [ ] **Step 5: Tapped holes.** `hole/make.py`:

```python
def tapped(screw, modelled: bool | None = None) -> HoleSpec:
    """A threaded hole (M6a spec §1, G2a spec §2.2): `screw` a catalog `Bolt` or a `ThreadSpec`
    (`thread.metric("M10")`). On an FDM part its thread is modelled: the bore at the internal minor diameter plus
    `[fits] thread` a side, the groove cut along a true helix, 90deg countersinks at the open ends; below M5
    refused (`bad-thread`), M5 warned. On any other process it is cosmetic, the tap drill (d − P) with the thread
    as metadata, unless `modelled=True` (the basic profile, class 6H on the drawing). `modelled=False` on FDM is
    refused (`bad-hole`): a print cannot take a tap drill."""
    from aicad.thread.spec import ThreadSpec

    source = caller_source()
    if modelled is not None and not isinstance(modelled, bool):
        raise HoleError(f"hole.tapped modelled= is True, False or left out, got {value_text(modelled)}",
                        source=source)
    if isinstance(screw, ThreadSpec):
        item, spec, who = screw, screw, f'thread.{screw.family}("{screw.designation}")'
        drill, thread = screw.major_d - screw.pitch, screw.designation
        note = f"d {screw.major_d} - pitch {mm_text(screw.pitch.value)}"
    else:
        item = _bolt(screw, "hole.tapped", source)
        spec, who, drill, thread = None, _name(item), tap_drill(item, "hole.tapped", source), designation(item)
        note = f"d {item.d} - pitch {mm_text(item.pitch.value)}"
    segment = Segment("circle", drill, None, allowance="none", label="tap drill", note=note)
    call = f"hole.tapped({who}" + (f", modelled={modelled}" if modelled is not None else "") + ")"
    return HoleSpec("tapped", item, None, (segment,), thread=thread, sources=(TAP,), call=call, thread_spec=spec,
                    modelled=modelled)
```

`hole/spec.py`: `HoleSpec` gains the fields `thread_spec: object = None` and `modelled: bool | None = None` (after `call`); `Resolved` gains `thread: object = None` (last). `resolve()` replaces its `if fdm and self.purpose == "tapped": raise ...` (:164-165) with:

```python
        if self.purpose == "tapped" and (self.modelled if self.modelled is not None else fdm):
            return self._resolve_modelled(process, p, fdm)
        if fdm and self.purpose == "tapped":
            raise HoleError(_tapped_on_fdm(self.item, self))
```

and gains:

```python
    def _resolve_modelled(self, process: str, p: Profile, fdm: bool) -> Resolved:
        """A modelled tapped hole (G2a spec §2.2): one round bore at the thread's internal root (D1, plus
        `[fits] thread` a side on FDM), never a teardrop; the thread itself is `Resolved.thread`, which the kernel
        cuts after the bore (`kernel.threads.tapped_threads`)."""
        from aicad.thread.spec import CLEARANCE, FLOOR_D, ThreadError, thread_of

        spec = self.thread_spec if self.thread_spec is not None else thread_of(self.item)
        if fdm and spec.family == "metric" and spec.major_d.value < FLOOR_D - 1e-9:
            raise ThreadError(_floor_on_fdm(self.item, spec))
        form = spec.form(external=False, process=process, profile=p)
        bore = ResolvedSegment("circle", 2 * form.root_r, None, "wall")
        lines = [f"{self} under {process}:"]
        minor = mm_text(spec.minor_d.value)
        if form.clearance:
            lines.append(f"  bore: the internal minor diameter {minor} + 2 x [fits] thread {mm_text(form.clearance)} "
                         f"= {mm_text(2 * form.root_r)}")
            lines.append(f"  thread: {spec.label} modelled, its basic profile, [fits] thread "
                         f"{mm_text(form.clearance)} a side (FDM)")
        else:
            lines.append(f"  bore: the internal minor diameter {minor} (basic)")
            lines.append(f"  thread: {spec.label} modelled, its basic profile, class {form.tolerance} on the drawing")
        lines.append(f"  countersinks: 90deg to {mm_text(2 * (form.crest_r + spec.pitch.value))} at each open end "
                     f"(the thread starts 0.01mm inside the faces, OCCT-043)")
        depth = self.depth
        lines.append(f"  depth: {'through' if depth is None else mm_text(depth.value) + ', blind'}")
        lines += ["  sources:", *(f"    {s}" for s in (spec.source, *((CLEARANCE,) if fdm else ())))]
        return Resolved(process, (bore,), False, p.max_overhang.value, None, tuple(lines), thread=form)
```

`explain()` catches `(HoleError, ThreadError)` and writes `refused ({err.code}): {err.message}`. `_tapped_on_fdm(item, spec)` (only for `modelled=False` now) reads: `f"{spec} is cosmetic: a print cannot take a tap drill and a thread as metadata; leave modelled out (a printed thread) or use {use} or hole.pilot({name}, kind='machine')"`; `_floor_on_fdm(item, spec)`: `f"{spec.label}: printed threads below M5 do not hold; use {use} or a pilot, hole.pilot({name}, kind='machine')"`, `use` the catalog insert of that diameter as `_tapped_on_fdm` finds it (`hole.insert(M3_HEATSET)`), else "a heat-set insert of your own, hole.insert(Insert(...))", and `name` the item's import name (a `ThreadSpec`'s designation). `note_profile_reads(profile=None, *, thread=False)` also reads `thread_clearance` when `thread`; `Holes.__init__` (core/features.py:182) passes `thread=diameter.purpose == "tapped"`.

`kernel/holes.py` `spec_holes`: the `except HoleError` (:69) becomes `except (HoleError, ThreadError) as err: raise type(err)(err.message, path=feature.path, source=feature._source) from None`; inside the loop over holes, collect `axes.append((f, i, centre, length if not blind else feature.depth, blind))` (`length` the through hole's reach from `_through_length`); after the `_ceiling` loop:

```python
    if resolved.thread is not None:  # G2a: a modelled tapped hole's thread, after its bore
        from aicad.kernel.threads import PRINTED_THREAD_SMALL, tapped_threads

        result = tapped_threads(result, feature, resolved.thread, axes)
        if resolved.thread.warning is not None:
            said.setdefault(PRINTED_THREAD_SMALL, resolved.thread.warning)
```

`hole/help.py` (:83-85): the `bad-hole` refusal of a tapped hole becomes "hole.tapped(..., modelled=False) on FDM (a print cannot take a tap drill: leave modelled out for a printed thread)", and a new line: "  bad-thread: hole.tapped below M5 on FDM (printed threads below M5 do not hold: hole.insert(M3_HEATSET) or a pilot); an inch screw modelled (aicad models ISO metric threads); under two pitches of material (aicad help threads)".

`diagnostics.ALLOWABLE` gains `"printed-thread-small"` with the comment "a printed metric M5 thread: it prints, M6 and up print reliably (G2a)"; main spec §4.2 lists it (warning, allowable) and updates `bad-hole`'s and `bad-thread`'s lines.

- [ ] **Step 6: Names.** `aicad/__init__.py`: `"Thread"` lazily from `aicad.thread.feature`, in `__all__`; `aicad/thread/__init__.py` exports `Thread` (from `aicad.thread.feature`; `aicad.core.features` never imports `aicad.thread`, and `aicad.hole.spec` imports it inside its functions, so there is no cycle). `reference.FEATURES` gains `Thread` after `HelicalSweep`; `METHODS[Thread]`: `"spec: thread.metric(\"M10\") or thread.trapezoidal(\"Tr10x2\"); stands on the face it is placed .on() (or the owner's origin), length along +n: a core at the minor diameter and the tooth swept 0.01mm inside it; on FDM moved [fits] thread toward the axis, below M5 refused, M5 warned (printed-thread-small); bevel=True: 45deg lead-ins; never a pattern; threads_mate(screw.thread, nut.tapped) proves it mates (aicad help threads)"`. `tree.feature_args` for a `Thread`: `{"thread": spec.label, "length": _q(length)}` plus `"bevel": True` when set. Regenerate the README's features section. Main spec §3.4 gains a `Thread` paragraph.

- [ ] **Step 7: The listed edits to existing tests.** Each because the spec changes `hole.tapped` on FDM (spec §2.2: "now cuts a modelled thread on an FDM part, where today it is refused"; §2.1 and §5: the floor is `bad-thread`):
  - `tests/holes/test_spec.py::test_a_tapped_hole_is_refused_on_fdm` (:97-103): it expects `ThreadError` with code `bad-thread` and the message `"M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a pilot, hole.pilot(M3, kind='machine')"`.
  - `tests/holes/test_spec.py::test_the_fdm_tapped_refusal_reads_true_at_every_size` (:106-114): M6 on FDM is now modelled (`hole.tapped(M6).resolve("fdm", FDM).thread is not None`); `hole.tapped(M6, modelled=False).resolve("fdm", FDM)` keeps a `bad-hole` refusal that names `"a heat-set insert of your own"` and `"hole.pilot(M6, kind='machine')"` and not "below M6".
  - `tests/holes/test_spec.py::test_explain_says_a_refusal_instead_of_raising` (:210-211): `"refused (bad-thread): M3x0.5: printed threads below M5 do not hold" in hole.tapped(M3).explain("fdm")`.
  - `tests/holes/test_kernel.py::test_a_tapped_hole_on_fdm_is_bad_hole_at_its_line` (:156-163): the diagnostic's code is `bad-thread` and its message the floor's (as above); its source assertion is unchanged.

- [ ] **Step 8: Run the tests:** `uv run pytest tests/threads/ tests/holes/ tests/helix/ tests/test_reference.py tests/test_tree.py tests/test_meta.py tests/test_errors.py -q`. Expected: all pass. Any OpenCascade misbehaviour met (a countersink or bevel cut that fails, a cone primitive refused) gets an `occt-issues.md` entry (OCCT-044 on) in this commit.

- [ ] **Step 9: Commit:**

```bash
git add src/aicad/thread/ src/aicad/kernel/threads.py src/aicad/kernel/helix.py src/aicad/kernel/evaluate.py \
  src/aicad/kernel/ops.py src/aicad/kernel/holes.py src/aicad/core/features.py src/aicad/hole/ src/aicad/__init__.py \
  src/aicad/reference.py src/aicad/tree.py src/aicad/diagnostics.py README.md \
  docs/superpowers/specs/2026-09-26-aicad-design.md docs/superpowers/occt-issues.md tests/threads/ tests/holes/
git commit -m "G2a Task 4: Thread and modelled tapped holes: a true helical tooth inside its stock, the analytic guard, countersunk mouths

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 5: `threads_mate`: coaxial, engaged and clear over a window of a turn

**Files:**
- Create: `src/aicad/thread/mate.py`, `src/aicad/kernel/thread_checks.py`, `tests/threads/test_mate.py`.
- Modify: `src/aicad/checks.py` (`ThreadsMate` declaration, after `RigidSweep` :227-250; the module docstring names it), `src/aicad/kernel/measure.py` (`_run_one` :187-232 dispatches `ThreadsMate`), `src/aicad/thread/__init__.py` (`threads_mate`), `src/aicad/__init__.py` (`threads_mate` lazy from `aicad.thread.mate`, in `__all__`), `src/aicad/diagnostics.py` (`threads-interfere` in `STOPPING`), main spec §4.2 (`threads-interfere`).

**Interfaces:**
- *Consumes:* Task 4's `Thread` (its frame in `drilled[(thread, None)]`, its faces tagged by it), a modelled tapped `Holes` (its faces tagged by it; `HoleSpec.thread_spec`); `hole_checks.hole_axes`, `_world`, `_off_axis`, `Rays` (hole_checks.py:72-110, :413-430); `Built.to_world`, `Built.placement`; `ThreadSpec.form`.
- *Produces:*
  - `threads_mate(screw, nut, *, name=None) -> ThreadsMate` (exported from `aicad` and `aicad.thread`): `screw` a `Thread` of one direct child, `nut` a `Holes` made from `hole.tapped(...)` of another; `bad-check-args` otherwise, at the line.
  - `ThreadsMate(Declaration)`: fields `screw`, `nut`; default name `threads_mate(<screw part>.<feature>, <nut part>.<feature>)`.
  - `thread_checks.measure_threads_mate(node, decl) -> Outcome` (status, message, measured, expected, location, code); `PHASES = 36`, `STEP = 10.0`, `WINDOW = 20.0`, `COAXIAL = 0.05`, `ENGAGEMENT = 0.8`.
  - Code `threads-interfere` (error): no zero-overlap window of 20deg.

- [ ] **Step 1: Write the failing tests.** `tests/threads/test_mate.py`:

```python
"""threads_mate (G2a Task 5, spec §2.3): the screw's Thread and the nut's tapped hole coaxial within 0.05mm and of
one thread, engaged at least 0.8·d, and clear over a window of at least 20deg of a turn of the screw, the 36 phases
searched by rigid rotations of the evaluated solids. At [fits] thread 0.2mm the M10 pair mates; at 0 it does not."""
import pytest

from aicad import Assembly, Length, build, deg, mm, thread, threads_mate
from aicad.core.graph import ModelError
from aicad.profile import Profile
from tests.threads.parts import Nut, Screw


class Clamp(Assembly):
    """An M10 screw through a printed nut: its head z -2 to 3, its thread 3 to 18; the nut 5 to 13.4."""

    nut_at: Length = 5 * mm
    nut_off: Length = 0 * mm

    def build(self):
        self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
        self.nut = Nut().at(self.nut_off, 0 * mm, self.nut_at)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


def _check(result):
    [check] = [c for c in result.checks if c.name.startswith("threads_mate")]
    return check


def test_the_m10_pair_mates_at_0_2mm():
    """Spec §7.3: a window of at least 20deg at 0.2mm (planning measured 100deg)."""
    check = _check(build(Clamp(), Profile(process="fdm")))
    assert check.status == "pass", check.message
    assert check.name == "threads_mate(screw.thread, nut.tapped)"
    assert "M10x1.5: coaxial within 0.00mm, engaged 8.4mm (>= 8mm, 0.8·d, typical)" in check.message
    window = check.measured.value
    assert window >= 20 and window <= 120


def test_at_zero_clearance_there_is_no_window():
    """Spec §7.3: it fails at 0, naming the clearance to add."""
    check = _check(build(Clamp(), Profile(process="fdm", thread_clearance=0 * mm)))
    assert check.status == "fail" and check.code == "threads-interfere"
    assert "no zero-overlap window of 20deg in a turn of the screw: clear over 0deg (0 of 36 phases)" in check.message
    assert "add about 0.06mm a side of clearance ([fits] thread, 0mm a side now; 0.2mm suits FDM)" in check.message


def test_off_axis_fails_naming_how_far():
    check = _check(build(Clamp(nut_off=0.3 * mm), Profile(process="fdm")))
    assert check.status == "fail" and "0.30mm off the screw's axis (at most 0.05mm)" in check.message


def test_too_little_engagement_fails():
    check = _check(build(Clamp(nut_at=12 * mm), Profile(process="fdm")))  # the nut 12 to 20.4: 6mm of thread in it
    assert check.status == "fail"
    assert "engages 6.0mm of the nut, under 8mm (0.8·d, typical for a printed nut)" in check.message


def test_another_thread_fails_by_name():
    class Other(Clamp):
        def checks(self):
            yield threads_mate(self.screw.thread, self.nut.tapped)

    class M8Nut(Nut):
        def build(self):
            from aicad import Extrude, Holes, Sketch, hole

            self.body = Extrude(Sketch.polygon(6, across_flats=16 * mm), self.thickness)
            self.tapped = Holes(hole.tapped(thread.metric("M8"))).through(self.body.end)

    class Mixed(Other):
        def build(self):
            self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
            self.nut = M8Nut().at(0 * mm, 0 * mm, 5 * mm)

    check = _check(build(Mixed(), Profile(process="fdm")))
    assert check.status == "fail" and "the screw is M10x1.5 and the nut M8x1.25" in check.message


def test_its_arguments_are_checked_at_the_line():
    class Bad(Clamp):
        def checks(self):
            yield threads_mate(self.nut.tapped, self.screw.thread)

    result = build(Bad(), Profile(process="fdm"))
    [check] = [c for c in result.checks if c.status == "fail"]
    assert check.code == "bad-check-args" and "a Thread feature of a child part, like self.screw.thread" in check.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/threads/test_mate.py -q` gives `ImportError: cannot import name 'threads_mate' from 'aicad'`.

- [ ] **Step 3: The declaration.** `aicad/checks.py`, after `RigidSweep`:

```python
@dataclass(frozen=True, eq=False)
class ThreadsMate(Declaration):
    """`threads_mate(screw, nut)`'s declaration (G2a spec §2.3, `aicad.thread.mate`): a `Thread` of one direct
    child and a tapped `Holes` of another, measured on the placed assembly (`kernel.thread_checks`)."""

    screw: object = None
    nut: object = None

    def default_name(self) -> str:
        return f"threads_mate({_feature_name(self.screw)}, {_feature_name(self.nut)})"


def _feature_name(feature) -> str:
    """`screw.thread`: a child part's feature by the child's own name and the feature's."""
    part = feature.owner
    return f"{part._name or part.path}.{feature.path.rsplit('.', 1)[-1]}"
```

`src/aicad/thread/mate.py`:

```python
"""`threads_mate` (G2a spec §2.3): a check declaration for an assembly's checks(). Pure Python."""
from aicad.checks import ThreadsMate
from aicad.core.features import Holes
from aicad.core.graph import ModelError
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.thread.feature import Thread


def threads_mate(screw, nut, *, name: str | None = None) -> ThreadsMate:
    """The screw's thread mates with the nut's (G2a spec §2.3): `screw` a `Thread` of one direct child
    (`self.screw.thread`), `nut` a `Holes` made from `hole.tapped(...)` of another (`self.nut.tapped`). Measured
    on the placed assembly: coaxial within 0.05mm and one thread; engaged at least 0.8·d (typical, for a printed
    nut); and clear of each other over a window of at least 20deg of a turn of the screw, 36 rotations of the
    evaluated screw about its axis searched (no phase to compute by hand): else `threads-interfere`, naming the
    window and the clearance to add."""
    source = caller_source()
    if not isinstance(screw, Thread):
        raise ModelError(f"threads_mate screw: expected a Thread feature of a child part, like self.screw.thread, "
                         f"got {value_text(screw)}", code="bad-check-args", source=source)
    if not isinstance(nut, Holes) or nut.spec is None or nut.spec.purpose != "tapped":
        raise ModelError(f"threads_mate nut: expected a Holes made from hole.tapped(...), like self.nut.tapped, got "
                         f"{value_text(nut)}", code="bad-check-args", source=source)
    if screw.owner is nut.owner:
        raise ModelError(f"threads_mate: {screw.path} and {nut.path} are one part's: a screw and a nut are two "
                         f"parts", code="bad-check-args", source=source)
    return ThreadsMate(screw=screw, nut=nut, name=name, source=source)
```

- [ ] **Step 4: The measurement.** `src/aicad/kernel/thread_checks.py`:

```python
"""`threads_mate` measured (G2a spec §2.3): on the placed assembly, the screw's `Thread` and the nut's tapped
hole are coaxial and of one thread (analytic), engaged at least 0.8·d along the axis, and clear of each other
over a window of a turn: the screw part rotated rigidly about its thread's axis at 36 phases (`TopoDS_Shape.Moved`,
G1's RigidSweep way), the distance between the faces each thread made (`BRepExtrema_DistShapeShape`, threaded:
7.3s against 53s for an M10 pair, G2a planning; only `Value()` is read, so the threads' order of solutions does not
matter)."""
import math
from dataclasses import dataclass

from OCP.BRep import BRep_Builder
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.checks import FAIL, PASS
from aicad.core.graph import EncapsulationError
from aicad.core.units import deg, mm
from aicad.kernel.hole_checks import Rays, _off_axis, _world, hole_axes
from aicad.process import process_of
from aicad.profile import active_profile
from aicad.thread.spec import thread_of

PHASES = 36
STEP = 360.0 / PHASES  # deg
WINDOW = 20.0  # deg: the least zero-overlap window (spec §2.3)
COAXIAL = 0.05  # mm (spec §2.3)
ENGAGEMENT = 0.8  # of d: aicad's judgement for printed nuts, typical (spec §2.3)
CLEAR = 1e-6  # mm: closer is touching, a clash (as RigidSweep's `clear`)
PARALLEL = 1 - 1e-9


@dataclass(frozen=True)
class Outcome:
    status: str
    message: str
    measured: object = None
    expected: object = None
    location: tuple | None = None
    code: str | None = None


def _child(node, feature, what: str, decl):
    """The direct child of `node` whose own feature `feature` is (or a placed pattern instance's)."""
    part = feature.owner
    child = node.children.get(part.name) if part is not None and part.owner is node.part else None
    if child is None:
        raise EncapsulationError(f"threads_mate {what}: {feature.path} is not a feature of a direct child of "
                                 f"{node.part.path}: pass a child's feature, as self.screw.thread or "
                                 f"self.nut.tapped", path=node.part.path, source=decl.source)
    return child


def _faces_of(built, feature):
    """A compound of the faces of `built`'s placed body that `feature` made (its tags)."""
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for key, tags in built.body.table.faces.items():
        if any(t.feature is feature for t in tags):
            builder.Add(out, key.face)
    return out


def _direction(built, d) -> tuple:
    if built.placement is None:
        return tuple(d)
    v = gp_Vec(*d).Transformed(built.placement)
    return (v.X(), v.Y(), v.Z())


def _runs(flags: list[bool], value: bool) -> tuple[int, int]:
    """The longest cyclic run of `value` in `flags`: (its length, the index of its middle)."""
    n = len(flags)
    if all(f == value for f in flags):
        return n, 0
    best, best_mid = 0, 0
    start = next(i for i in range(n) if flags[i] != value)  # a run cannot wrap past this
    run = 0
    for k in range(1, n + 1):
        i = (start + k) % n
        run = run + 1 if flags[i] == value else 0
        if run > best:
            best, best_mid = run, (i - run // 2) % n
    return best, best_mid


def measure_threads_mate(node, decl) -> Outcome:
    screw, nut = decl.screw, decl.nut
    s_built, n_built = _child(node, screw, "screw", decl), _child(node, nut, "nut", decl)
    t = screw.spec
    h = nut.spec.thread_spec if nut.spec.thread_spec is not None else thread_of(nut.spec.item)
    if (t.designation, t.hand) != (h.designation, h.hand):
        return Outcome(FAIL, f"the screw is {t.label} and the nut {h.label}: they mate only on one thread; give both "
                             f"{t.label}")
    frame = s_built.drilled[(screw, None)]
    sp, sd = s_built.to_world(frame.origin), _direction(s_built, frame.n)
    hp, hd, ha = min((_world(n_built, a) for a in hole_axes(n_built, nut)), key=lambda w: _off_axis(sp, sd, w[0]))
    off = _off_axis(sp, sd, hp)
    if abs(sum(a * b for a, b in zip(sd, hd))) < PARALLEL or off > COAXIAL + 1e-9:
        return Outcome(FAIL, f"{t.label}: the nut's hole {ha.name(nut)} is {off:.2f}mm off the screw's axis (at most "
                             f"{COAXIAL:g}mm): place the nut on the screw's axis", round(off, 6) * mm,
                       f"<= {COAXIAL:g}mm", hp)
    profile = active_profile()
    s_form = t.form(external=True, process=process_of(screw.owner, profile).value, profile=profile)
    n_form = h.form(external=False, process=process_of(nut.owner, profile).value, profile=profile)
    # the nut's material along the hole: a ray parallel to the axis, just outside the countersinks' mouth
    reach = n_form.crest_r + t.pitch.value + 0.1
    start = tuple(p - d + reach * u for p, d, u in zip(hp, hd, _direction(n_built, ha.u)))
    crossings = Rays(n_built.body.shape).params(start, hd)
    span = (crossings[0] - 1.0, crossings[1] - 1.0) if len(crossings) >= 2 else (0.0, 0.0)
    a = sum((s - p) * d for s, p, d in zip(sp, hp, hd))
    b = a + screw.length * sum(x * y for x, y in zip(sd, hd))
    engaged = max(0.0, min(max(a, b), span[1]) - max(min(a, b), span[0]))
    need = ENGAGEMENT * t.major_d.value
    if engaged < need - 1e-6:
        return Outcome(FAIL, f"{t.label} engages {engaged:.1f}mm of the nut, under {need:g}mm (0.8·d, typical for a "
                             f"printed nut): a longer thread, or a thicker nut (thread.nut_hex(t) is ISO 4032's)",
                       round(engaged, 6) * mm, f">= {need:g}mm", hp)
    s_faces, n_faces = _faces_of(s_built, screw), _faces_of(n_built, nut)
    axis = gp_Ax1(gp_Pnt(*sp), gp_Dir(*sd))
    clear = []
    for k in range(PHASES):
        trsf = gp_Trsf()
        trsf.SetRotation(axis, math.radians(k * STEP))
        dist = BRepExtrema_DistShapeShape()
        dist.SetMultiThread(True)
        dist.LoadS1(s_faces.Moved(TopLoc_Location(trsf)))
        dist.LoadS2(n_faces)
        dist.Perform()
        clear.append(dist.IsDone() and dist.Value() > CLEAR)
    run, _ = _runs(clear, True)
    window = 360.0 if run == PHASES else max(run - 1, 0) * STEP
    n_clear = sum(clear)
    if window >= WINDOW - 1e-9:
        return Outcome(PASS, f"{t.label}: coaxial within {off:.2f}mm, engaged {engaged:.1f}mm (>= {need:g}mm, 0.8·d, "
                             f"typical), clear over {window:g}deg of a turn ({n_clear} of {PHASES} phases)",
                       window * deg, f">= {WINDOW:g}deg", hp)
    _, worst = _runs(clear, False)
    delta = s_form.clearance + n_form.clearance
    flank = math.radians(t.flank_angle.value)
    add = max(0.0, (t.pitch.value * (WINDOW + STEP) / 360 / (2 * math.tan(flank)) - delta) / 2)
    add = math.ceil(add * 100 - 1e-9) / 100
    return Outcome(FAIL, f"{t.label}: no zero-overlap window of {WINDOW:g}deg in a turn of the screw: clear over "
                         f"{window:g}deg ({n_clear} of {PHASES} phases), overlapping at {PHASES - n_clear}, worst at "
                         f"{worst * STEP:g}deg; add about {add:.2f}mm a side of clearance ([fits] thread, "
                         f"{delta / 2:g}mm a side now; 0.2mm suits FDM)", window * deg, f">= {WINDOW:g}deg", hp,
                   code="threads-interfere")
```

(At c = 0: P·30/360/(2·tan 30deg) = 0.1083mm, so 0.0541mm a side, rounded up 0.06mm: the test's figure.) In `measure._run_one`, before `RigidSweep`:

```python
        if isinstance(decl, ThreadsMate):
            from aicad.kernel.thread_checks import measure_threads_mate

            o = measure_threads_mate(node, decl)
            return _result(node, decl, o.status, o.message, o.measured, o.expected, code=o.code, location=o.location)
```

(import `ThreadsMate` with the other declarations, measure.py:76). `diagnostics.STOPPING` gains `"threads-interfere"` ("a threads_mate with no zero-overlap window (G2a, aicad.thread)"); main spec §4.2: "`threads-interfere` (error): `threads_mate(screw, nut)` rotated the evaluated screw about its thread's axis at 36 phases and found no window of 20deg where the threads are clear; the message names the window, the worst phase and the clearance to add (*G2a*)".

- [ ] **Step 5: Names.** `aicad.thread.__init__` exports `threads_mate`; `aicad/__init__.py` lists `"threads_mate"` lazily from `aicad.thread.mate` and in `__all__`.

- [ ] **Step 6: Run the tests:** `uv run pytest tests/threads/ tests/test_meta.py tests/test_errors.py tests/holes/test_checks.py -q`. Expected: all pass (`tests/holes/test_checks.py` holds `screw_fits`, whose helpers this task reuses unchanged). If the pass window at 0.2mm is outside 20 to 120deg, or 0 passes, investigate before adjusting (the planning measured 100deg and 0deg on raw OCP solids).

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/thread/ src/aicad/checks.py src/aicad/kernel/thread_checks.py src/aicad/kernel/measure.py \
  src/aicad/__init__.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/threads/
git commit -m "G2a Task 5: threads_mate: coaxial, engaged and a zero-overlap window searched over 36 rotations

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 6: Helical and herringbone gears: `GearSpec(helix_angle=)`, helical `Mesh`, twisted `SpurGear`

**Files:**
- Modify: `src/aicad/kits/mech/spec.py` (`GearSpec` :98-389: the helix fields, `_t()`, every formula through it, `transverse_module`, `transverse_pressure_angle`, `base_helix_angle`, `twist()`, the label, `with_shift`, `to_plain`, `checks()`; `_top_land_mm` callers; `_undercut_limit`/`_min_shift`/`_undercut_message`), `src/aicad/kits/mech/mesh.py` (`Mesh.__init__` :46-82 the helical refusals and the transverse centre distance; `contact_ratio` :104-119; `flank_gap` :121-127), `src/aicad/kits/mech/parts.py` (`SpurGear.build` :124-130: twist or herringbone).
- Create: `tests/mech/test_helical.py`.

**Interfaces:**
- *Consumes:* Task 1's `Extrude(..., twist=)` and its turned `end` frame; G1's `GearSpec`, `Mesh`, `gear_sketch`, `meshes`.
- *Produces:*
  - `GearSpec(teeth, module, pressure_angle=20*deg, shift="auto", backlash=None, internal=False, addendum=1.0, dedendum=1.25, root_fillet=None, helix_angle=0*deg, hand="right", herringbone=False)`; fields `helix_angle: Quantity`, `hand: str`, `herringbone: bool`. `module` is the normal module.
  - `GearSpec._t() -> (m_t, alpha_t, x_t, h_a_t, h_f_t)` (mm, radians, modules of m_t): at helix 0 exactly `(module, pressure_angle, shift, addendum, dedendum)`, no trigonometry, so every G1 number is unchanged bit for bit.
  - `GearSpec.transverse_module -> Quantity`, `.transverse_pressure_angle -> Quantity` (deg), `.base_helix_angle -> Quantity` (deg), `.twist(width) -> Quantity` (deg: width·tanβ/r, + right hand, − left), `.helical -> bool`.
  - `Mesh(a, b)` refuses helix angles that differ and, for a helical pair, equal hands (`bad-gear`, "b needs hand='left'"); centre distance, working pressure angle and contact ratio from the transverse equivalents; `flank_gap` = (b_a + b_b)/2·cos α_t·cos β_b.
  - `SpurGear(spec, width, bore=None)` for a helical spec: `teeth = Extrude(gear_sketch(spec), width, twist=spec.twist(width))`; for a herringbone `teeth` (lower half, +twist/2) and `teeth_top` (`.on(teeth.end)`, −twist/2); `top` is the last end.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_helical.py`:

```python
"""Helical and herringbone gears (G2a Task 6, spec §3.1): the normal module, the transverse quantities (20deg at
20deg -> 21.17deg), a helical pair's centre distance, the refusals (a wrong hand is refused naming the fix), the
twist, built pairs that mesh, the FDM helix-angle note; a spur GearSpec unchanged."""
import math

import pytest

from aicad import Assembly, build, deg, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.profile import Profile, using

A = mech.GearSpec(20, 1.5 * mm, helix_angle=20 * deg, hand="right")
B = mech.GearSpec(40, 1.5 * mm, helix_angle=20 * deg, hand="left")


def test_the_transverse_quantities():
    assert A.transverse_pressure_angle.value == pytest.approx(21.17283, abs=1e-5)  # spec §7.1
    assert A.transverse_module.value == pytest.approx(1.5 / math.cos(math.radians(20)), rel=1e-12)
    assert A.pitch_d.value == pytest.approx(20 * 1.5 / math.cos(math.radians(20)), rel=1e-12)  # z·mn/cosβ
    assert A.tip_d.value == pytest.approx(A.pitch_d.value + 2 * 1.5, rel=1e-12)  # unshifted: + 2·mn
    assert A.shift == 0.0  # 20 teeth at αt 21.17deg do not undercut (limit -0.388)
    assert A.label == "20T m1.5mm 20deg right" and mech.GearSpec(20, 1.5 * mm).label == "20T m1.5mm"


def test_a_helical_pairs_centre_distance_uses_the_transverse_module():
    m = mech.Mesh(A, B)
    assert m.centre_distance.value == pytest.approx(47.888000, abs=1e-6)  # mn(z1+z2)/(2cosβ), unshifted
    assert m.working_pressure_angle.value == pytest.approx(21.17283, abs=1e-5)
    at = math.radians(A.transverse_pressure_angle.value)
    bb = math.atan(math.tan(math.radians(20)) * math.cos(at))
    assert m.flank_gap.value == pytest.approx(0.1 * math.cos(at) * math.cos(bb), rel=1e-12)


@pytest.mark.parametrize("b, words", [
    (mech.GearSpec(40, 1.5 * mm, helix_angle=20 * deg, hand="right"),
     "20T m1.5mm 20deg right and 40T m1.5mm 20deg right are both right-handed: on parallel shafts their hands are "
     "opposite: b needs hand='left'"),
    (mech.GearSpec(40, 1.5 * mm, helix_angle=15 * deg, hand="left"), "give both helix_angle=20deg"),
    (mech.GearSpec(40, 1.5 * mm), "give both helix_angle=20deg"),
])
def test_a_mismatched_pair_is_refused_with_the_fix(b, words):
    with pytest.raises(GearError) as exc:
        mech.Mesh(A, b)
    assert exc.value.code == "bad-gear" and words in exc.value.message, exc.value.message


@pytest.mark.parametrize("kwargs, words", [
    (dict(helix_angle=46 * deg), "helix_angle must be 0deg to 45deg"),
    (dict(helix_angle=20 * deg, hand="up"), 'hand is "right" or "left"'),
    (dict(herringbone=True), "a herringbone needs a helix angle"),
    (dict(helix_angle=20 * deg, internal=True), "a helical ring is not supported yet"),
])
def test_bad_helical_specs_are_bad_gear(kwargs, words):
    with pytest.raises(GearError) as exc:
        mech.GearSpec(40, 1.5 * mm, **kwargs)
    assert words in exc.value.message, exc.value.message


def test_the_twist_follows_the_hand():
    assert A.twist(8 * mm).value == pytest.approx(10.451366, abs=1e-6)
    assert B.twist(8 * mm).value == pytest.approx(-8 * math.tan(math.radians(20)) / (B.pitch_d.value / 2)
                                                  * 180 / math.pi, abs=1e-9)
    assert mech.GearSpec(20, 1.5 * mm).twist(8 * mm).value == 0


class Pair(Assembly):
    def build(self):
        m = mech.Mesh(A, B)
        self.a = mech.SpurGear(A, 8 * mm)
        self.b = mech.SpurGear(B, 8 * mm).at(m.pose_b())

    def checks(self):
        yield mech.meshes(self.a, self.b, mech.Mesh(A, B))


def test_a_built_helical_pair_meshes():
    result = build(Pair())
    assert result.ok, str(result)
    [check] = [c for c in result.checks if c.name.startswith("meshes")]
    assert check.status == "pass", check.message


HA = mech.GearSpec(20, 1.5 * mm, helix_angle=30 * deg, hand="right", herringbone=True)
HB = mech.GearSpec(40, 1.5 * mm, helix_angle=30 * deg, hand="left", herringbone=True)


class Herringbones(Assembly):
    def build(self):
        m = mech.Mesh(HA, HB)
        self.a = mech.SpurGear(HA, 10 * mm)
        self.b = mech.SpurGear(HB, 10 * mm).at(m.pose_b(angle_a=3 * deg))

    def checks(self):
        yield mech.meshes(self.a, self.b, mech.Mesh(HA, HB))
        yield no_interference(self.a, self.b)


def test_a_herringbone_pair_builds_in_two_halves_and_meshes():
    result = build(Herringbones())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    a = result.tree["children"][0]
    assert [f["name"] for f in a["features"]] == ["teeth", "teeth_top"]
    built = evaluate(Herringbones()).children["a"]
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1


def test_on_fdm_a_helix_over_30deg_warns_and_a_herringbone_does_not():
    with using(Profile(process="fdm")):
        steep = mech.GearSpec(30, 1.5 * mm, helix_angle=35 * deg)
        [check] = [c for c in steep.checks() if "helix angle" in c.label]
        assert check.ok and check.note.startswith("warning: a 35deg helix")
        [check] = [c for c in mech.GearSpec(30, 1.5 * mm, helix_angle=35 * deg, herringbone=True).checks()
                   if "helix angle" in c.label]
        assert check.ok and check.note is None
        assert not [c for c in mech.GearSpec(30, 1.5 * mm).checks() if "helix angle" in c.label]


def test_a_spur_spec_is_unchanged():
    s = mech.GearSpec(12, 1.5 * mm)
    assert s._t() == (1.5, math.radians(20), s.shift, 1.0, 1.25)
    assert set(s.to_plain()) == {"teeth", "module", "pressure_angle", "shift", "backlash", "backlash_from", "internal",
                                 "addendum", "dedendum", "root_fillet"}
    assert {"helix_angle", "hand", "herringbone"} <= set(A.to_plain())
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_helical.py -q` gives `TypeError: GearSpec.__init__() got an unexpected keyword argument 'helix_angle'`.

- [ ] **Step 3: `GearSpec`.** In `spec.py`:
  - constants: `HELIX_MAX = 45.0` (deg), `FDM_HELIX = 30.0`, `FDM_HERRINGBONE = 45.0`, `HANDS = ("right", "left")`;
  - the class docstring gains: "`helix_angle` (0 to 45deg) makes a helical gear, `module` then the **normal** module (BOSL2's, FreeCAD's and hobbing's): its pitch diameter is z·m_n/cosβ and every dimension is the transverse one (`transverse_module`, `transverse_pressure_angle`); `hand` `"right"` or `"left"`; `herringbone=True` two halves of opposite hand (`SpurGear`)";
  - the fields `helix_angle: Quantity`, `hand: str`, `herringbone: bool` after `root_fillet`; `__init__` gains `helix_angle=0 * deg, hand="right", herringbone=False` before the keyword-only `given_backlash`, checks them before the shift:

```python
        require(helix_angle, "angle", "GearSpec helix_angle", source)
        if not 0 <= helix_angle.value <= HELIX_MAX:
            raise GearError(f"helix_angle must be 0deg to {HELIX_MAX:g}deg, got {helix_angle}: 15 to 30deg suits a "
                            f"printed helical gear", source=source)
        if hand not in HANDS:
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if not isinstance(herringbone, bool):
            raise GearError(f"herringbone must be True or False, got {value_text(herringbone)}", source=source)
        if herringbone and helix_angle.value == 0:
            raise GearError("a herringbone needs a helix angle: give helix_angle=30*deg (up to 45deg prints)",
                            source=source)
        if internal and helix_angle.value:
            raise GearError("a helical ring is not supported yet: give helix_angle=0deg (G2a has helical external "
                            "gears and racks)", source=source)
```

    and sets the three fields with the others (`("helix_angle", helix_angle), ("hand", hand), ("herringbone", herringbone)`); the auto shift calls `self._min_shift(teeth, float(addendum), pressure_angle, helix_angle)`.
  - the transverse equivalents, and every formula through them:

```python
    def _t(self) -> tuple[float, float, float, float, float]:
        """(m_t mm, alpha_t radians, x_t, h_a,t, h_f,t): the transverse module and pressure angle and the shift and
        tooth depths in transverse modules (x_t·m_t = x·m_n), KHK's helical (normal system) formulas through G1's
        spur ones. At helix 0 they are the spec's own values, untouched (no trigonometry: G1's numbers bit for
        bit)."""
        m, a = self.module.value, math.radians(self.pressure_angle.value)
        if not self.helix_angle.value:
            return m, a, self.shift, self.addendum, self.dedendum
        c = math.cos(math.radians(self.helix_angle.value))
        return m / c, math.atan(math.tan(a) / c), self.shift * c, self.addendum * c, self.dedendum * c

    @property
    def helical(self) -> bool:
        return self.helix_angle.value != 0

    @property
    def transverse_module(self) -> Quantity:
        """m_n / cosβ: the module in the plane across the axis (the pitch diameter is z times it)."""
        return self._t()[0] * mm

    @property
    def transverse_pressure_angle(self) -> Quantity:
        """atan(tan α_n / cosβ)."""
        return math.degrees(self._t()[1]) * deg

    @property
    def base_helix_angle(self) -> Quantity:
        """atan(tanβ·cos α_t): the helix angle at the base circle (a flank's normal leans by it)."""
        b = math.radians(self.helix_angle.value)
        return math.degrees(math.atan(math.tan(b) * math.cos(self._t()[1]))) * deg

    def twist(self, width) -> Quantity:
        """How far the teeth turn over `width` (deg): width·tanβ/r (r the pitch radius), + for a right hand."""
        w = require(width, "length", "GearSpec.twist width", caller_source()).value
        turn = math.degrees(w * math.tan(math.radians(self.helix_angle.value)) / self.radii()[0])
        return (turn if self.hand == "right" else -turn) * deg
```

    `radii()`: `m, a, x, ha, hf = self._t()`, then G1's lines with those names (`r = teeth·m/2`, `r·cos a`, `r ± (ha ± x)·m`, ...). `tooth_thickness`: `m, a, x, _, _ = self._t()` in G1's expression. `tooth_half_angle`/`space_half_angle`: `a = self._t()[1]`. `_top_land`: `m, a, x, ha, _ = self._t(); _top_land_mm(self.teeth, m, a, x, b, self.internal, ha)`. `_undercut_limit(teeth, addendum, pressure_angle, helix_angle=0 * deg)`: at helix 0 G1's expression; otherwise `addendum - teeth * sin(α_t)**2 / (2 * cosβ)` (α_t from the pressure angle and helix); `_min_shift` and `_limit()` pass `self.helix_angle`. `_pointed_fix`'s search computes each candidate's land through a trial spec's `_t()` (`GearSpec(z, self.module, self.pressure_angle, "auto", b, False, self.addendum, self.dedendum, None, self.helix_angle, self.hand)._top_land(b.value)`, skipping a `GearError`). `_undercut_message`'s `sin2` reads `sin(α_t)**2 / cosβ` (at 0: G1's). `label` appends `f" {self.helix_angle.value:g}deg {self.hand}"` and `" herringbone"` when helical. `with_shift` passes `helix_angle`, `hand`, `herringbone`. `to_plain` adds `"helix_angle"`, `"hand"`, `"herringbone"` only when helical (Decision 17).
  - `checks()` ends, when helical and FDM:

```python
        if fdm and self.helical:
            limit = FDM_HERRINGBONE if self.herringbone else FDM_HELIX
            beta = self.helix_angle.value
            note = None
            if beta > limit:
                note = (f"warning: a {beta:g}deg helix overhangs its teeth by about that much on FDM (up to "
                        f"{FDM_HELIX:g}deg prints; {FDM_HERRINGBONE:g}deg as a herringbone, each half printing from "
                        f"the middle out)")
            yield check_of(f"{label}: helix angle on FDM", True, measured=self.helix_angle,
                           expected=f"<= {limit:g}deg", note=note)
```

- [ ] **Step 4: `Mesh`.** In `Mesh.__init__`, after the pressure-angle refusal:

```python
        if a.helix_angle.value != b.helix_angle.value:
            raise GearError(f"{a.label} and {b.label} have different helix angles ({a.helix_angle} and "
                            f"{b.helix_angle}): helical gears on parallel shafts share one: give both "
                            f"helix_angle={a.helix_angle}", source=source)
        if a.helical and a.hand == b.hand:
            other = "left" if a.hand == "right" else "right"
            raise GearError(f"{a.label} and {b.label} are both {a.hand}-handed: on parallel shafts their hands are "
                            f"opposite: b needs hand='{other}'", source=source)
```

  and the centre distance through the transverse equivalents (G1's lines with `m, alpha, xa, _, _ = a._t()`, `xb = b._t()[2]`: `inv_w = 2 tan(alpha)(xa + xb)/(z1 + z2) + inv(alpha)` (internal: `xb − xa` over `z2 − z1`), `self._a = (n / 2 + n / 2 * (cos(alpha) / cos(aw) − 1)) * m`). `contact_ratio`: `alpha = a._t()[1]`, the base pitch `π·m_t·cos α_t`. `flank_gap`:

```python
    @property
    def flank_gap(self) -> Quantity:
        """(b_a + b_b)/2 · cos α_t · cos β_b: each tooth thinned b at the reference circle moves its flank (b/2)
        cos α_t across the transverse plane, and a helical flank's normal leans β_b out of it (G2a). Read now
        from both specs' backlash in force."""
        alpha = self.a._t()[1]
        lean = math.radians(self.a.base_helix_angle.value)
        return (self.a.backlash + self.b.backlash) / 2 * math.cos(alpha) * math.cos(lean)
```

  (At helix 0 `base_helix_angle` is `degrees(atan(0)) = 0`, `cos(0) = 1.0`: G1's value exactly.) The module docstring gains a line: "a helical pair (G2a): equal normal modules and helix angles, opposite hands; every number from the transverse equivalents (`GearSpec._t`)".

- [ ] **Step 5: `SpurGear`.**

```python
    def build(self):
        spec, twist = self.spec, self.spec.twist(self.width)
        if spec.herringbone:
            self.teeth = Extrude(gear_sketch(spec), self.width / 2, twist=twist / 2)
            self.teeth_top = Extrude(gear_sketch(spec).on(self.teeth.end), self.width / 2, twist=-twist / 2)
            top = self.teeth_top.end
        else:
            self.teeth = Extrude(gear_sketch(spec), self.width, twist=twist)
            top = self.teeth.end
        if self.bore is not None:
            self.hole = Extrude(_bore_sketch(self.bore, top), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", top)
        self.port("axis", self.origin)
```

  and its docstring: "A helical spec is twisted from its bottom face (the section there is `gear_sketch` at turn 0, so `Mesh.pose_b` holds for two gears on one plane), a herringbone in two halves, the upper `teeth_top` continuing the lower's end with the opposite twist."

- [ ] **Step 6: Run the tests:** `uv run pytest tests/mech/ -q`. Expected: all pass: the G1 tests unchanged (Decision 17), the new ones passing. If `test_a_built_helical_pair_meshes` measures a gap off by more than the 0.02mm tolerance, check `pose_b`'s phase on the bottom sections first (`distance` at z = 0 against the spur formula), then the flank gap formula; record what was found in the task report.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/kits/mech/spec.py src/aicad/kits/mech/mesh.py src/aicad/kits/mech/parts.py tests/mech/test_helical.py
git commit -m "G2a Task 6: helical and herringbone gears: the normal module, transverse equivalents, helical pairs refused with the fix, twisted SpurGear

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 7: The worm pair: `WormPair`, `WormSpec`, `Worm`, `WormWheel`

**Files:**
- Create: `src/aicad/kits/mech/worm.py`, `tests/mech/test_worm.py`.
- Modify: `src/aicad/kits/mech/parts.py` (`Worm`, `WormWheel`), `src/aicad/kits/mech/checks.py` (`meshes` :63-85 takes a `WormPair`), `src/aicad/kits/mech/__init__.py` (exports and the module docstring).

**Interfaces:**
- *Consumes:* Task 2's `HelicalSweep`; Task 6's helical `GearSpec` and `twist`; `Datum.frame`; G1's `Pose`, `check_of`, `_user_source`, `gear_backlash_for`, `meshes`, `slack_for`, `parts._bore`, `_bore_sketch`, `_largest_radius`.
- *Produces:*
  - `WormSpec(module, starts, pitch_d, lead_angle, pressure_angle, hand, given_backlash)` (frozen): `axial_pitch` (π·m_x), `lead`, `axial_pressure_angle` (atan(tan α/cosγ)), `tip_d` (d1 + 2m_x), `root_d` (d1 − 2.5m_x), `backlash`, `axial_thickness` (π·m_x/2 − b), `profile_points(v=0.0) -> tuple`, `profile(v=0*mm) -> Sketch` (the axial tooth in the half-plane, centred on `v`, its foot 0.05mm into the core).
  - `WormPair(module, starts=1, wheel_teeth=30, worm_d=None, *, lead_angle=None, pressure_angle=20*deg, hand="right", backlash=None)` (frozen, `kind = "worm"`): `ratio` (z₂/z₁), `lead_angle` (deg Quantity), `lead`, `axial_pitch`, `centre_distance` ((d1 + z₂·m_x)/2), `self_locking` (`"likely"`, `"possible"`, `"no"`), `worm` (`WormSpec`), `wheel` (`GearSpec`), `flank_gap`, `pose_wheel(worm_angle=0*deg, at=0*deg, n=0*mm) -> Pose`, `worm_frame(at=0*deg, n=0*mm) -> Datum`, `checks(name=None)`, `label`, `to_plain()`.
  - `Worm(pair=None, length=None, bore=None, **params)` (params `pair: WormPair`, `length: Length = 30*mm`): own origin at its mid-length on its axis (own z); features `core`, `thread` (and `hole` with a bore); ports `start`, `end`, `axis`.
  - `WormWheel(pair=None, width=None, bore=None, **params)` (params `pair`, `width: Length = 8*mm`): own origin at its mid-plane on its axis; `teeth` twisted about its mid-plane; ports `bottom`, `top`, `axis`.
  - `meshes(a, b, mesh)` accepts a `WormPair` as `mesh` (a the worm, b the wheel).

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_worm.py`:

```python
"""The worm pair (G2a Task 7, spec §3.2): KHK's axial-module formulas (m 1.5, 1 start, 30 teeth, d1 14: lead angle
6.12deg, centre distance 29.5mm), self-locking bands, the wheel a helical GearSpec of the same hand, the layout
(pose_wheel, worm_frame), the FDM notes, and a built pair that meshes."""
import math

import pytest

from aicad import Assembly, Datum, build, deg, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.explain import bounds
from aicad.kernel.faces import is_valid, solids_of
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.profile import Profile, using

PAIR = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)


def test_khks_formulas():
    """Spec §7.1: m 1.5, z1 1, z2 30, d1 14: γ 6.12deg, a 29.5mm."""
    assert PAIR.ratio == 30
    assert PAIR.lead_angle.value == pytest.approx(6.115504, abs=1e-6)
    assert PAIR.lead.value == pytest.approx(math.pi * 1.5, rel=1e-12)
    assert PAIR.centre_distance == 29.5 * mm
    assert PAIR.worm.axial_pressure_angle.value == pytest.approx(20.105323, abs=1e-6)
    assert (PAIR.worm.tip_d, PAIR.worm.root_d) == (17 * mm, 10.25 * mm)


def test_a_lead_angle_instead_of_the_diameter():
    p = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, lead_angle=6.115503566285 * deg)
    assert p.worm_d.value == pytest.approx(14.0, abs=1e-9)


@pytest.mark.parametrize("gamma, says", [(3.5, "likely"), (6.12, "possible"), (12.0, "no")])
def test_self_locking_bands(gamma, says):
    """Spec §3.2: likely below 4deg (KHK), possible 4 to 11deg (Boston Gear), no above 11deg."""
    assert mech.WormPair(1.5 * mm, 1, 30, lead_angle=gamma * deg).self_locking == says


def test_the_wheel_is_a_helical_gear_of_the_worms_hand():
    w = PAIR.wheel
    assert w.teeth == 30 and w.helix_angle.value == pytest.approx(PAIR.lead_angle.value, abs=1e-12)
    assert w.hand == "right" and w.shift == 0
    assert w.transverse_module.value == pytest.approx(1.5, abs=1e-12) and w.pitch_d.value == pytest.approx(45.0)
    assert mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left").wheel.hand == "left"


def test_the_layout():
    assert PAIR.pose_wheel().turn.value == pytest.approx(6.0)  # a tooth space facing the worm, 180deg/30
    assert PAIR.pose_wheel(30 * deg).turn.value == pytest.approx(5.0)  # right hand: back z1/z2 of the worm's turn
    left = mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left")
    assert left.pose_wheel(30 * deg).turn.value == pytest.approx(7.0)
    assert PAIR.pose_wheel(at=90 * deg, n=2 * mm).n == 2 * mm


@pytest.mark.parametrize("kwargs, words", [
    (dict(worm_d=14 * mm, lead_angle=6 * deg), "give worm_d or lead_angle, not both"),
    (dict(), "give worm_d (the worm's pitch diameter, like 14*mm) or lead_angle"),
    (dict(worm_d=3.5 * mm), "the worm's root diameter would be"),
    (dict(worm_d=14 * mm, starts=0), "starts is a whole number from 1 to 8"),
    (dict(lead_angle=50 * deg), "lead_angle must be more than 0deg and at most 45deg"),
])
def test_bad_pairs_are_bad_gear(kwargs, words):
    with pytest.raises(GearError) as exc:
        mech.WormPair(1.5 * mm, wheel_teeth=30, **{"starts": 1, **kwargs})
    assert words in exc.value.message, exc.value.message


def test_on_fdm_a_small_lead_angle_and_module_note():
    with using(Profile(process="fdm")):
        checks = list(mech.WormPair(1.5 * mm, 1, 30, lead_angle=2.5 * deg).checks())
        [lead] = [c for c in checks if "lead angle" in c.label]
        assert lead.ok and "overhangs a lot when printed with its axis vertical" in lead.note
        [module] = [c for c in mech.WormPair(0.8 * mm, 1, 30, 10 * mm).checks() if c.label.endswith("module at least 1mm")]
        assert module.ok and module.note.startswith("warning: module")


def test_a_worm_is_a_core_and_a_helical_tooth_inside_it():
    p = mech.Worm(PAIR, 30 * mm)
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    zs = [bounds(k.face) for k in built.faces(p.thread.flank)]
    assert min(b[2] for b in zs) >= -15 + 0.01 - 1e-6 and max(b[5] for b in zs) <= 15 - 0.01 + 1e-6
    whole = bounds(built.body.shape)
    assert whole[3] == pytest.approx(8.5, abs=0.01) and whole[4] == pytest.approx(8.5, abs=0.01)  # the tip circle


class Drive(Assembly):
    def build(self):
        self.axis = PAIR.worm_frame()
        self.worm = mech.Worm(PAIR, 30 * mm).on(self.axis)
        self.wheel = mech.WormWheel(PAIR, 8 * mm).at(PAIR.pose_wheel())

    def checks(self):
        yield from PAIR.checks()
        yield mech.meshes(self.worm, self.wheel, PAIR)
        yield no_interference(self.worm, self.wheel)


def test_a_built_pair_meshes():
    """Spec §7.3: the worm pair passes meshes (turns: Task 9)."""
    result = build(Drive())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    assert isinstance(PAIR.worm_frame(), Datum)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_worm.py -q` gives `AttributeError: module 'aicad.kits.mech' has no attribute 'WormPair'`.

- [ ] **Step 3: The values.** `src/aicad/kits/mech/worm.py`:

```python
"""The worm pair (G2a spec §3.2): a cylindrical worm and a non-throated wheel, as values. Pure Python.

`module` is the worm's axial module m_x (KHK's axial system): d1 = z1·m_x/tanγ, d2 = z2·m_x, a = (d1 + d2)/2,
lead z1·π·m_x. The wheel is a helical gear whose helix angle is the lead angle, of the worm's hand, its
transverse module m_x (normal module m_x·cosγ): a plain helical wheel, point contact (the practical choice for
printed drives; a throated wheel is later). The worm's axial tooth is a trapezoid at the axial pressure angle
atan(tan α/cosγ) (the wheel's transverse one, so the mid-plane is an exact rack and gear), addendum 1·m_x,
dedendum 1.25·m_x, thinned by the backlash.

The layout (G2a Decision 21): the wheel at the layout's origin, its axis +z, its mid-plane at n; the worm's axis
the line at `centre_distance` in direction `at`, running along `at + 90deg`; `worm_frame()` is that frame (u
toward the wheel), `pose_wheel(worm_angle)` the wheel's Pose. At worm turn 0 a thread is centred on the line to the
wheel's centre, at its mid-plane, facing a tooth space."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.datums import Datum
from aicad.core.pattern import Pose
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import MIN_TEETH, PRESSURE_ANGLES, GearError, GearSpec, _user_source, check_of
from aicad.profile import active_profile, gear_backlash_for

LOCKING = (4.0, 11.0)  # deg: below "likely" (KHK), above "no" (Boston Gear: back-driving expected above 11deg)
FDM_MODULE = 1.0  # mm (G1's rule)
FDM_LEAD = 3.0  # deg: under it the worm's thread overhangs a lot printed with its axis vertical
FOOT = 0.05  # mm: the tooth's outline runs this far into the core (as a thread's)
MAX_STARTS = 8


def _whole(value, low, high) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


@dataclass(frozen=True)
class WormSpec:
    """The worm of a `WormPair` (axial module, starts, pitch diameter, lead angle, normal pressure angle, hand,
    backlash): its axial tooth's numbers and outline."""

    module: Quantity
    starts: int
    pitch_d: Quantity
    lead_angle: Quantity
    pressure_angle: Quantity
    hand: str
    given_backlash: Quantity | None = None

    @property
    def axial_pitch(self) -> Quantity:
        return math.pi * self.module

    @property
    def lead(self) -> Quantity:
        return self.starts * self.axial_pitch

    @property
    def axial_pressure_angle(self) -> Quantity:
        """atan(tan α / cosγ): the flank's angle in the axial section (KHK's axial system)."""
        g, a = math.radians(self.lead_angle.value), math.radians(self.pressure_angle.value)
        return math.degrees(math.atan(math.tan(a) / math.cos(g))) * deg

    @property
    def tip_d(self) -> Quantity:
        return self.pitch_d + 2 * self.module

    @property
    def root_d(self) -> Quantity:
        return self.pitch_d - 2.5 * self.module

    @property
    def backlash(self) -> Quantity:
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    @property
    def axial_thickness(self) -> Quantity:
        """The thread's axial thickness at the pitch diameter: half the axial pitch less the backlash."""
        return self.axial_pitch / 2 - self.backlash

    def profile_points(self, v: float = 0.0) -> tuple:
        """The axial tooth `((u, v), ...)` in mm, counterclockwise, centred on `v`: root (its foot FOOT into the
        core) to tip, flanks at the axial pressure angle."""
        m, r1 = self.module.value, self.pitch_d.value / 2
        t = math.tan(math.radians(self.axial_pressure_angle.value))
        s = self.axial_thickness.value

        def half(r):
            return s / 2 - (r - r1) * t

        tip, foot = r1 + m, r1 - 1.25 * m - FOOT
        return ((foot, v - half(foot)), (tip, v - half(tip)), (tip, v + half(tip)), (foot, v + half(foot)))

    def profile(self, v=0 * mm) -> Sketch:
        """`profile_points` as a `Sketch.path` (keys `flank_lo`, `tip`, `flank_hi`, `foot`), for a
        `HelicalSweep`."""
        (u0, v0), *rest = self.profile_points(require(v, "length", "WormSpec.profile v", caller_source()).value)
        path = Sketch.path(start=(u0 * mm, v0 * mm))
        for (u, w), key in zip(rest, ("flank_lo", "tip", "flank_hi")):
            path = path.line_to((u * mm, w * mm), key=key)
        return path.close(key="foot")


@dataclass(frozen=True, init=False)
class WormPair:
    """A worm and its wheel (G2a spec §3.2): `module` the worm's axial module, `starts` its threads, the wheel's
    `wheel_teeth`, and the worm's pitch diameter `worm_d` or its `lead_angle`. Refusals are `bad-gear`, at the
    line, naming the fix."""

    kind: ClassVar[str] = "worm"  # a Part param type (`Worm(pair, length)`), as GearSpec's "gear"

    module: Quantity
    starts: int
    wheel_teeth: int
    worm_d: Quantity
    pressure_angle: Quantity
    hand: str
    given_backlash: Quantity | None

    def __init__(self, module, starts=1, wheel_teeth=30, worm_d=None, *, lead_angle=None, pressure_angle=20 * deg,
                 hand="right", backlash=None, given_backlash=None):
        source = _user_source()
        if backlash is None:
            backlash = given_backlash
        require(module, "length", "WormPair module", source)
        if not module.value > 0:
            raise GearError(f"module must be more than 0mm, got {module}: give the worm's axial module, like 1.5*mm",
                            source=source)
        if not _whole(starts, 1, MAX_STARTS):
            raise GearError(f"starts is a whole number from 1 to {MAX_STARTS}, got {value_text(starts)}: 1 for a "
                            f"high ratio, 2 to 4 to run faster", source=source)
        if not _whole(wheel_teeth, MIN_TEETH, 10_000):
            raise GearError(f"wheel_teeth is a whole number, at least {MIN_TEETH}, got {value_text(wheel_teeth)}",
                            source=source)
        if worm_d is not None and lead_angle is not None:
            raise GearError("give worm_d or lead_angle, not both: the other follows (tanγ = starts·module/worm_d)",
                            source=source)
        if worm_d is None and lead_angle is None:
            raise GearError("give worm_d (the worm's pitch diameter, like 14*mm) or lead_angle (like 6*deg)",
                            source=source)
        if lead_angle is not None:
            require(lead_angle, "angle", "WormPair lead_angle", source)
            if not 0 < lead_angle.value <= 45:
                raise GearError(f"lead_angle must be more than 0deg and at most 45deg, got {lead_angle}",
                                source=source)
            worm_d = starts * module / math.tan(math.radians(lead_angle.value))
        require(worm_d, "length", "WormPair worm_d", source)
        root = worm_d.value - 2.5 * module.value
        if not root > 0:
            raise GearError(f"the worm's root diameter would be {root:.3g}mm (worm_d {worm_d} less 2.5 x the module): "
                            f"give worm_d above {2.5 * module.value:g}mm", source=source)
        require(pressure_angle, "angle", "WormPair pressure_angle", source)
        low, high = PRESSURE_ANGLES
        if not low <= pressure_angle.value <= high:
            raise GearError(f"pressure_angle must be {low:g}deg to {high:g}deg, got {pressure_angle}: 20deg is the "
                            f"standard", source=source)
        if hand not in ("right", "left"):
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if backlash is not None:
            require(backlash, "length", "WormPair backlash", source)
        for name, value in (("module", module), ("starts", starts), ("wheel_teeth", wheel_teeth),
                            ("worm_d", worm_d), ("pressure_angle", pressure_angle), ("hand", hand),
                            ("given_backlash", backlash)):
            object.__setattr__(self, name, value)
        half = self.worm.profile_points()[1]
        if half[1] >= 0:
            raise GearError(f"{self.label}: the worm's thread is pointed at its tip after the {self.worm.backlash} "
                            f"backlash: less backlash, or a smaller pressure angle", source=source)
        self.wheel  # noqa: B018 (the wheel's own refusals, at this line)

    @property
    def label(self) -> str:
        return f"worm m{self.module} {self.starts}:{self.wheel_teeth}"

    @property
    def lead_angle(self) -> Quantity:
        return math.degrees(math.atan(self.starts * self.module.value / self.worm_d.value)) * deg

    @property
    def axial_pitch(self) -> Quantity:
        return math.pi * self.module

    @property
    def lead(self) -> Quantity:
        return self.starts * self.axial_pitch

    @property
    def ratio(self) -> float:
        """Worm turns per wheel turn: z2/z1."""
        return self.wheel_teeth / self.starts

    @property
    def centre_distance(self) -> Quantity:
        """(d1 + d2)/2, d2 = z2·m_x."""
        return (self.worm_d + self.wheel_teeth * self.module) / 2

    @property
    def self_locking(self) -> str:
        """`"likely"` below 4deg (KHK), `"possible"` from 4 to 11deg, `"no"` above (Boston Gear): never guaranteed,
        friction and vibration decide it."""
        g = self.lead_angle.value
        return "likely" if g < LOCKING[0] else "possible" if g <= LOCKING[1] else "no"

    @property
    def worm(self) -> WormSpec:
        return WormSpec(self.module, self.starts, self.worm_d, self.lead_angle, self.pressure_angle, self.hand,
                        self.given_backlash)

    @property
    def wheel(self) -> GearSpec:
        """The wheel: z2 teeth, unshifted, helix angle the lead angle, the worm's hand, normal module m_x·cosγ (so
        its transverse module is m_x)."""
        g = self.lead_angle
        return GearSpec(self.wheel_teeth, self.module * math.cos(math.radians(g.value)), self.pressure_angle, 0.0,
                        self.given_backlash, helix_angle=g, hand=self.hand)

    @property
    def flank_gap(self) -> Quantity:
        """(b_worm + b_wheel)/2 · cos α_t · cos β_b, as a helical pair's: the mid-plane is a rack (the worm's axial
        section) against the wheel's transverse section."""
        w = self.wheel
        alpha = math.radians(w.transverse_pressure_angle.value)
        lean = math.radians(w.base_helix_angle.value)
        return (self.worm.backlash + w.backlash) / 2 * math.cos(alpha) * math.cos(lean)

    def pose_wheel(self, worm_angle=0 * deg, at=0 * deg, n=0 * mm) -> Pose:
        """The wheel's Pose for the worm turned `worm_angle` (its axis crossed at 90deg, in direction `at` from
        the wheel's centre): turned at + 180deg/z2 − h·(z1/z2)·worm_angle, h +1 for a right hand."""
        source = caller_source()
        phi = require(worm_angle, "angle", "WormPair.pose_wheel worm_angle", source).value
        theta = require(at, "angle", "WormPair.pose_wheel at", source).value
        lift = require(n, "length", "WormPair.pose_wheel n", source)
        h = 1.0 if self.hand == "right" else -1.0
        turn = theta + 180.0 / self.wheel_teeth - h * self.starts / self.wheel_teeth * phi
        return Pose(0 * mm, 0 * mm, lift, (turn % 360) * deg)

    def worm_frame(self, at=0 * deg, n=0 * mm) -> Datum:
        """The worm's frame, a `Datum.frame` to assign in the assembly's build (`self.worm_axis =
        pair.worm_frame()`) and place the worm on (`mech.Worm(pair, length).on(self.worm_axis, turn=...)`): its
        origin `centre_distance` from the wheel's axis in direction `at`, at height n (the wheel's mid-plane); its
        n along the worm's axis (direction at + 90deg); its u toward the wheel."""
        source = caller_source()
        theta = math.radians(require(at, "angle", "WormPair.worm_frame at", source).value)
        lift = require(n, "length", "WormPair.worm_frame n", source)
        a = self.centre_distance.value
        return Datum.frame(at=(a * math.cos(theta) * mm, a * math.sin(theta) * mm, lift),
                           normal=(-math.sin(theta), math.cos(theta), 0.0))

    def checks(self, name: str | None = None):
        """The wheel's own checks, then on FDM the module (at least 1mm) and the lead angle (a note under 3deg):
        passing checks with a warning note, as G1's."""
        label = name or self.label
        yield from self.wheel.checks()
        if active_profile().process != "fdm":
            return
        note = None
        if self.module.value < FDM_MODULE:
            note = (f"warning: module {self.module} is under 1mm, the FDM floor for a well-calibrated printer "
                    f"(Sovol); 1.5 to 2mm suits a 0.4mm nozzle")
        yield check_of(f"{label}: module at least 1mm", True, measured=self.module, expected=">= 1mm", note=note)
        g = self.lead_angle.value
        note = None
        if g < FDM_LEAD:
            note = (f"warning: a lead angle of {g:.2f}deg (under {FDM_LEAD:g}deg): the worm's thread overhangs a lot "
                    f"when printed with its axis vertical; print it lying down, or use more starts")
        yield check_of(f"{label}: lead angle on FDM", True, measured=round(g, 3) * deg,
                       expected=f">= {FDM_LEAD:g}deg (typical)", note=note)

    def to_plain(self) -> dict:
        return {"module": self.module.to_plain(), "starts": self.starts, "wheel_teeth": self.wheel_teeth,
                "worm_d": self.worm_d.to_plain(), "lead_angle": self.lead_angle.to_plain(),
                "pressure_angle": self.pressure_angle.to_plain(), "hand": self.hand}
```

(`Datum.frame` is called from the kit inside the user's `build()`, so its source is the user's line through `caller_source()`, as for any datum. If `Datum.frame` refuses a float normal tuple, pass it as the nearest direction string when it is one, else as the tuple its docstring accepts: "a non-zero (x, y, z)".)

- [ ] **Step 4: The parts.** In `parts.py` (imports: `HelicalSweep`, `WormPair`):

```python
class Worm(Part):
    """A worm (G2a spec §3.2): a core at the root diameter and the axial tooth swept along a true helix
    (`HelicalSweep`, `starts` of them), `length` long. Its own origin is its mid-length on its axis (own z), so
    `.on(pair.worm_frame(), turn=...)` places it: at turn 0 a thread is centred on its +x (toward the wheel) at
    its mid-length. An optional `bore`, as `SpurGear`'s, cut through. Ports `start`, `end` (the core's faces),
    `axis` (its origin). Printed axis-vertical, its flanks overhang by 90deg less the axial pressure angle: allow
    potential-overhang on its thread with that reason."""

    pair: WormPair = WormPair(1.5 * mm, 1, 30, 14 * mm)
    length: Length = 30 * mm

    def __init__(self, pair=None, length=None, bore=None, **params):
        if pair is not None:
            params["pair"] = pair
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        self.bore = _bore(bore, caller_source())

    def build(self):
        worm, half = self.pair.worm, self.length / 2
        self.core = Extrude(Sketch.circle(worm.root_d / 2).at(0 * mm, 0 * mm, -half), self.length)
        self.thread = HelicalSweep(worm.profile(v=half), worm.lead, self.length, hand=worm.hand,
                                   starts=worm.starts).at(0 * mm, 0 * mm, -half)
        if self.bore is not None:
            self.hole = Extrude(_bore_sketch(self.bore, self.core.end), cut=True)
        self.port("start", self.core.start)
        self.port("end", self.core.end)
        self.port("axis", self.origin)

    def checks(self):
        if self.bore is None:
            return
        wall = active_profile().min_wall
        bore, root = _largest_radius(self.bore), self.pair.worm.root_d.value / 2
        yield Check(bore + wall.value <= root + 1e-9, bore * mm,
                    f"<= {root - wall.value:.3f}mm (the root radius {root:.3f}mm less min_wall {wall})",
                    name="bore inside the root", source=self._call_source, fix=BORE_FIX)


class WormWheel(Part):
    """A worm's wheel (G2a spec §3.2): `pair.wheel` (a helical gear of the worm's lead angle and hand)
    extruded `width` and twisted about its mid-plane, its own origin there on its axis, so
    `.at(pair.pose_wheel(worm_angle))` places it. Non-throated: point contact with the worm (a throated wheel is
    later). Ports `bottom`, `top`, `axis`; a `bore` as `SpurGear`'s."""

    pair: WormPair = WormPair(1.5 * mm, 1, 30, 14 * mm)
    width: Length = 8 * mm

    def __init__(self, pair=None, width=None, bore=None, **params):
        if pair is not None:
            params["pair"] = pair
        if width is not None:
            params["width"] = width
        super().__init__(**params)
        self.bore = _bore(bore, caller_source())

    def build(self):
        spec = self.pair.wheel
        twist = spec.twist(self.width)
        self.teeth = Extrude(gear_sketch(spec).at(0 * mm, 0 * mm, -self.width / 2, turn=-twist / 2), self.width,
                             twist=twist)
        if self.bore is not None:
            self.hole = Extrude(_bore_sketch(self.bore, self.teeth.end), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", self.teeth.end)
        self.port("axis", self.origin)

    def checks(self):
        if self.bore is None:
            return
        wall = active_profile().min_wall
        bore, root = _largest_radius(self.bore), self.pair.wheel.root_d.value / 2
        yield Check(bore + wall.value <= root + 1e-9, bore * mm,
                    f"<= {root - wall.value:.3f}mm (the root radius {root:.3f}mm less min_wall {wall})",
                    name="bore inside the root", source=self._call_source, fix=BORE_FIX)
```

(`_bore_sketch(bore, face)` turns its section with the face's frame, which for the wheel's twisted `end` is turned by the twist: a D-bore's flat then leans by half the twist, a fraction of a degree on a worm wheel, and the help says so.)

- [ ] **Step 5: `meshes`.** In `checks.py`, `meshes` accepts `isinstance(mesh, (Mesh, WormPair))`; its slack reads `slack_for(mesh.module if isinstance(mesh, WormPair) else mesh.a.module)`; the refusal reads "meshes mesh takes a mech.Mesh or mech.WormPair, like gb.sun_planet, mech.Mesh(sun, planet) or mech.WormPair(...)"; the docstring adds "a `WormPair`: a the worm, b the wheel".

- [ ] **Step 6: Exports.** `mech/__init__.py` exports `WormPair`, `WormSpec`, `Worm`, `WormWheel`, and its docstring gains a paragraph: "A worm pair (G2a §3.2) is `mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)` (the worm's axial module; or lead_angle=): ratio, lead angle, lead, centre distance, self-locking, the wheel a helical GearSpec; `mech.Worm(pair, length).on(pair.worm_frame(), turn=a)`, `mech.WormWheel(pair, width).at(pair.pose_wheel(a))`."

- [ ] **Step 7: Run the tests:** `uv run pytest tests/mech/ tests/helix/ -q`. Expected: all pass. `test_a_built_pair_meshes` confirms Decision 21's signs and phase: if the gap is off by much more than the tolerance (a tooth, not a backlash), turn the worm's thread or the wheel by half a pitch in `pose_wheel`/`profile(v=)` and say which in the report; if the gap is uniformly off by under 0.01mm, the flank-gap formula is the one to correct (record the measured relation).

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/kits/mech/ tests/mech/test_worm.py
git commit -m "G2a Task 7: the worm pair: WormPair (KHK's axial system), Worm and WormWheel, pose_wheel and worm_frame

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 8: The rack: `RackSpec`, `Rack`, and the rack pair

**Files:**
- Create: `src/aicad/kits/mech/rack.py`, `tests/mech/test_rack.py`.
- Modify: `src/aicad/kits/mech/parts.py` (`Rack`, `RackPiece`), `src/aicad/kits/mech/mesh.py` (`Mesh(a, rack)`: `rack`, `travel_per_turn`, `travel()`, the rack's `pose_b`, `contact_ratio`, `flank_gap`, `pair_checks`), `src/aicad/kits/mech/__init__.py`.

**Interfaces:**
- *Consumes:* Task 6's `GearSpec._t()`, `base_helix_angle`, `hand`; `Loft` (a ruled two-section loft), `Extrude`, `Datum.frame`, `Assembly.add`, `check_of`, `flank_start`, `active_profile().build_volume`.
- *Produces:*
  - `RackSpec(module, pressure_angle=20*deg, helix_angle=0*deg, hand="right", backlash=None, addendum=1.0, dedendum=1.25)` (frozen, `kind = "rack"`): `RackSpec.of(gear_spec)` (the rack that pinion meshes with); `transverse_module`, `transverse_pressure_angle`, `transverse_pitch` (π·m_t), `backlash`, `label`, `half_width(y) -> float`, `shear(width) -> float` (mm, + for a right hand), `outline(x0, x1, height) -> list`, `sketch(x0, x1, height) -> Sketch`, `cuts(length, segments) -> list[(x0, x1)]`, `checks(name=None)`, `to_plain()`.
  - `Rack(spec=None, length=None, height=None, width=None, segments=1, **params)`, an `Assembly` (params `spec: RackSpec`, `length`, `height`, `width: Length = 8*mm`): children `piece_0 ... piece_{n-1}` (`RackPiece`), port `pitch` (a `Datum.frame` on the pitch line at x = 0, n +y); `checks()` the spec's and, on FDM, `rack-longer-than-bed` as a warning note.
  - `RackPiece(spec, start, end, height, width)`: one printable piece from x = `start` to `end` in the rack's frame; feature `bar`.
  - `Mesh(pinion, rack)`, `rack` a `RackSpec` or a `Rack`: `mesh.rack` True; `centre_distance` (the pinion's centre to the pitch line: r + x·m_n); `working_pressure_angle` (α_t); `travel_per_turn` (π·m_t·z); `travel(angle) -> Quantity`; `pose_b(angle_a=0*deg, at=0*deg)` (Decision 26); `contact_ratio`; `flank_gap`; `checks()`. `ratio` on a rack pair is `bad-gear` naming `travel_per_turn`.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_rack.py`:

```python
"""The rack (G2a Task 8, spec §3.3): its profile (addendum 1·m, dedendum 1.25·m, pitch π·m, flanks at α, thinned
by the backlash), travel per pinion turn π·m·z, the exact pose_b, segments in phase, rack-longer-than-bed, a helical
rack, built pairs that mesh."""
import math

import pytest

from aicad import Assembly, build, deg, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of, volume
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.profile import Profile, using

PINION = mech.GearSpec(24, 1.5 * mm)
RACK = mech.RackSpec.of(PINION)
MESH = mech.Mesh(PINION, RACK)


def test_travel_per_turn_is_pi_m_z():
    """Spec §7.1: the rack's travel π·m·z (113mm per turn of a 24-tooth m1.5 pinion: the probe's slide)."""
    assert MESH.travel_per_turn.value == pytest.approx(math.pi * 1.5 * 24, rel=1e-12)
    assert MESH.travel(90 * deg).value == pytest.approx(math.pi * 1.5 * 24 / 4, rel=1e-12)
    assert MESH.centre_distance == 18 * mm  # m·z/2 above the pitch line, unshifted


def test_the_rack_profile():
    p = RACK.transverse_pitch.value
    assert p == pytest.approx(math.pi * 1.5)
    b = RACK.backlash.value
    assert RACK.half_width(0.0) == pytest.approx((p / 2 - b) / 2)
    assert RACK.half_width(1.5) == pytest.approx((p / 2 - b) / 2 - 1.5 * math.tan(math.radians(20)))
    pts = RACK.outline(0.0, 4 * p, 10.0)
    assert min(y for _, y in pts) == pytest.approx(1.5 - 10.0) and max(y for _, y in pts) == pytest.approx(1.5)
    assert sum(1 for _, y in pts if abs(y - 1.5) < 1e-9) == 2 * 4  # four teeth, two tip corners each


def test_pose_b_is_exact():
    pose = MESH.pose_b(angle_a=-90 * deg, at=-90 * deg)  # a tooth pointing at the rack: its space at x = 0
    assert (pose.u.value, pose.v.value, pose.turn.value) == (pytest.approx(0.0, abs=1e-12), pytest.approx(-18.0),
                                                             pytest.approx(0.0, abs=1e-12))
    moved = MESH.pose_b(angle_a=-90 * deg + 360 / 24 * deg, at=-90 * deg)  # one tooth on: one pitch of travel
    assert moved.u.value == pytest.approx(math.pi * 1.5, rel=1e-12) and moved.v.value == pytest.approx(-18.0)


def test_a_rack_spec_must_match_its_pinion():
    with pytest.raises(GearError) as exc:
        mech.Mesh(PINION, mech.RackSpec(2 * mm))
    assert "different modules" in exc.value.message
    helical = mech.GearSpec(24, 1.5 * mm, helix_angle=20 * deg)
    with pytest.raises(GearError) as exc:
        mech.Mesh(helical, mech.RackSpec(1.5 * mm, helix_angle=20 * deg, hand="left"))
    assert "the rack is for a left-hand pinion: give it hand='right', or RackSpec.of(pinion)" in exc.value.message
    with pytest.raises(GearError) as exc:
        MESH.ratio
    assert "travel_per_turn" in exc.value.message


# the pinion turned so the rack's origin sits 30mm before the contact: the contact mid-rack
PHI = -90 * deg - math.degrees(30 / 18) * deg


class RackPair(Assembly):
    def build(self):
        self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm).at(MESH.pose_b(angle_a=PHI, at=-90 * deg))

    def checks(self):
        yield from MESH.checks()
        yield mech.meshes(self.pinion, self.rack, MESH)
        yield no_interference(self.pinion, self.rack)


def test_a_built_rack_pair_meshes():
    """Spec §7.3: the rack pair passes meshes (turns: Task 9)."""
    result = build(RackPair())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    rack = result.tree["children"][1]
    assert [c["name"] for c in rack["children"]] == ["piece_0"] and "pitch" in {p["name"] for p in rack["ports"]}


def test_segments_cut_at_space_centres_keep_the_teeth_in_phase():
    rack = mech.Rack(PINION, 200 * mm, 10 * mm, segments=2)
    cuts = RACK.cuts(200.0, 2)
    p = RACK.transverse_pitch.value
    assert len(cuts) == 2 and cuts[0][0] == 0 and cuts[-1][1] == 200
    assert cuts[0][1] == cuts[1][0] and (cuts[0][1] / p) == pytest.approx(round(cuts[0][1] / p), abs=1e-9)
    built = evaluate(rack)
    assert [n for n in built.children] == ["piece_0", "piece_1"]
    whole = volume(evaluate(mech.Rack(PINION, 200 * mm, 10 * mm)).children["piece_0"].body.shape)
    parts = sum(volume(c.body.shape) for c in built.children.values())
    assert parts == pytest.approx(whole, rel=1e-9)  # cut at a space centre: nothing lost, nothing doubled


def test_a_rack_longer_than_the_bed_warns_on_fdm():
    with using(Profile(process="fdm")):
        [check] = [c for c in mech.Rack(PINION, 300 * mm, 10 * mm).checks() if "bed" in c.label]
        assert check.ok and check.note.startswith("warning: rack-longer-than-bed: 300mm is longer than the bed's "
                                                  "220mm: Rack(..., segments=2)")
        [check] = [c for c in mech.Rack(PINION, 300 * mm, 10 * mm, segments=2).checks() if "bed" in c.label]
        assert check.note is None


def test_a_rack_too_low_is_bad_gear():
    with pytest.raises(GearError) as exc:
        mech.Rack(PINION, 60 * mm, 3 * mm)
    assert "height runs from its back to its tips" in exc.value.message


HELICAL = mech.GearSpec(24, 1.5 * mm, helix_angle=20 * deg, hand="right")


class HelicalRackPair(Assembly):
    def build(self):
        m = mech.Mesh(HELICAL, mech.RackSpec.of(HELICAL))
        phi = -90 * deg - math.degrees(30 / (HELICAL.pitch_d.value / 2)) * deg
        self.pinion = mech.SpurGear(HELICAL, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=phi)
        self.rack = mech.Rack(HELICAL, 60 * mm, 10 * mm).at(m.pose_b(angle_a=phi, at=-90 * deg))

    def checks(self):
        yield mech.meshes(self.pinion, self.rack, mech.Mesh(HELICAL, mech.RackSpec.of(HELICAL)))


def test_a_helical_rack_is_a_shear_and_meshes():
    result = build(HelicalRackPair())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    piece = evaluate(HelicalRackPair()).children["rack"].children["piece_0"]
    assert is_valid(piece.body.shape) and len(solids_of(piece.body.shape)) == 1
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_rack.py -q` gives `AttributeError: module 'aicad.kits.mech' has no attribute 'RackSpec'`.

- [ ] **Step 3: The value.** `src/aicad/kits/mech/rack.py`:

```python
"""Racks (G2a spec §3.3): a rack as a value. Pure Python.

The profile in the rack's own frame: the pitch line on +x at y = 0, teeth toward +y, a tooth space centred at
x = 0 and every transverse pitch π·m_t, teeth centred between; addendum h_a·m_n above the pitch line, dedendum
h_f·m_n below, flanks at the transverse pressure angle, each tooth thinned by the backlash at the pitch line. A
helical rack (for a helical pinion of the same hand) is the profile sheared width·tanβ along +x over its width."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import PRESSURE_ANGLES, GearError, GearSpec, _user_source, check_of
from aicad.profile import active_profile, gear_backlash_for


@dataclass(frozen=True, init=False)
class RackSpec:
    """A rack's teeth (G2a spec §3.3): `module` the normal module, `pressure_angle`, `helix_angle` and `hand` (a
    helical rack meshes with a pinion of the same hand), `backlash` (None: the project's `[fits] gear_backlash`),
    `addendum` and `dedendum` (in modules). `RackSpec.of(pinion)` is the rack a GearSpec meshes with."""

    kind: ClassVar[str] = "rack"

    module: Quantity
    pressure_angle: Quantity
    helix_angle: Quantity
    hand: str
    given_backlash: Quantity | None
    addendum: float
    dedendum: float

    def __init__(self, module, pressure_angle=20 * deg, helix_angle=0 * deg, hand="right", backlash=None,
                 addendum=1.0, dedendum=1.25, *, given_backlash=None):
        source = _user_source()
        if backlash is None:
            backlash = given_backlash
        require(module, "length", "RackSpec module", source)
        if not module.value > 0:
            raise GearError(f"module must be more than 0mm, got {module}", source=source)
        require(pressure_angle, "angle", "RackSpec pressure_angle", source)
        low, high = PRESSURE_ANGLES
        if not low <= pressure_angle.value <= high:
            raise GearError(f"pressure_angle must be {low:g}deg to {high:g}deg, got {pressure_angle}", source=source)
        require(helix_angle, "angle", "RackSpec helix_angle", source)
        if not 0 <= helix_angle.value <= 45:
            raise GearError(f"helix_angle must be 0deg to 45deg, got {helix_angle}", source=source)
        if hand not in ("right", "left"):
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if backlash is not None:
            require(backlash, "length", "RackSpec backlash", source)
        if not (isinstance(addendum, (int, float)) and isinstance(dedendum, (int, float)) and 0 < addendum < dedendum):
            raise GearError("addendum and dedendum are numbers of modules, 0 < addendum < dedendum (1.0 and 1.25 are "
                            "the standard)", source=source)
        for name, value in (("module", module), ("pressure_angle", pressure_angle), ("helix_angle", helix_angle),
                            ("hand", hand), ("given_backlash", backlash), ("addendum", float(addendum)),
                            ("dedendum", float(dedendum))):
            object.__setattr__(self, name, value)

    @classmethod
    def of(cls, spec: GearSpec) -> "RackSpec":
        """The rack `spec` (a pinion) meshes with: its module, angles, hand, backlash and tooth depths."""
        if not isinstance(spec, GearSpec) or spec.internal:
            raise GearError(f"RackSpec.of takes an external gear's GearSpec, got {value_text(spec)}",
                            source=caller_source())
        return cls(spec.module, spec.pressure_angle, spec.helix_angle, spec.hand, spec.given_backlash,
                   spec.addendum, spec.dedendum)

    @property
    def label(self) -> str:
        return f"rack m{self.module}" + (f" {self.helix_angle.value:g}deg {self.hand}" if self.helix_angle.value
                                         else "")

    @property
    def _cos(self) -> float:
        return math.cos(math.radians(self.helix_angle.value))

    @property
    def transverse_module(self) -> Quantity:
        return self.module / self._cos if self.helix_angle.value else self.module

    @property
    def transverse_pressure_angle(self) -> Quantity:
        if not self.helix_angle.value:
            return self.pressure_angle
        return math.degrees(math.atan(math.tan(math.radians(self.pressure_angle.value)) / self._cos)) * deg

    @property
    def transverse_pitch(self) -> Quantity:
        return math.pi * self.transverse_module

    @property
    def backlash(self) -> Quantity:
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    def half_width(self, y: float) -> float:
        """Half a tooth's width (mm, along x) at height y above the pitch line."""
        s = self.transverse_pitch.value / 2 - self.backlash.value
        return s / 2 - y * math.tan(math.radians(self.transverse_pressure_angle.value))

    def shear(self, width) -> float:
        """How far a helical rack's profile moves along +x over `width` (mm): width·tanβ, + for a right hand."""
        w = width.value if isinstance(width, Quantity) else float(width)
        shift = w * math.tan(math.radians(self.helix_angle.value))
        return shift if self.hand == "right" else -shift

    def outline(self, x0: float, x1: float, height: float) -> list[tuple[float, float]]:
        """The closed outline from x0 to x1 (mm), counterclockwise: the back face at y = h_a·m_n − height, the
        teeth whose roots lie within [x0, x1], tips at h_a·m_n, roots at −h_f·m_n."""
        m, p = self.module.value, self.transverse_pitch.value
        tip, root = self.addendum * m, -self.dedendum * m
        back = tip - height
        h_tip, h_root = self.half_width(tip), self.half_width(root)
        pts = [(x0, back), (x1, back), (x1, root)]
        k = math.floor((x1 - h_root) / p - 0.5 + 1e-9)
        while (k + 0.5) * p - h_root >= x0 - 1e-9:
            xc = (k + 0.5) * p
            pts += [(xc + h_root, root), (xc + h_tip, tip), (xc - h_tip, tip), (xc - h_root, root)]
            k -= 1
        pts.append((x0, root))
        out = [pts[0]]
        for q in pts[1:]:  # a root corner exactly at an end is one point
            if math.dist(q, out[-1]) > 1e-9:
                out.append(q)
        return out

    def sketch(self, x0, x1, height) -> Sketch:
        """`outline` as a `Sketch.path` (lengths in mm)."""
        (u0, v0), *rest = self.outline(*(v.value if isinstance(v, Quantity) else float(v) for v in (x0, x1, height)))
        path = Sketch.path(start=(u0 * mm, v0 * mm))
        for u, v in rest:
            path = path.line_to((u * mm, v * mm))
        return path.close()

    def cuts(self, length: float, segments: int) -> list[tuple[float, float]]:
        """`segments` pieces of [0, length], cut at the space centres nearest equal shares: each a whole number of
        pitches but the last, so the pieces' teeth stay in phase."""
        p = self.transverse_pitch.value
        bounds = [0.0] + [round(i * length / segments / p) * p for i in range(1, segments)] + [length]
        if any(b <= a for a, b in zip(bounds, bounds[1:])):
            raise GearError(f"{length:g}mm of rack does not split into {segments} pieces of at least one pitch "
                            f"({p:.3g}mm): fewer segments", source=caller_source())
        return list(zip(bounds, bounds[1:]))

    def checks(self, name: str | None = None):
        """On FDM: the tooth's top land at least the nozzle; the module at least 1mm (a note), as GearSpec's."""
        label = name or self.label
        profile = active_profile()
        if profile.process != "fdm":
            return
        land = 2 * self.half_width(self.addendum * self.module.value)
        yield check_of(f"{label}: top land", land >= profile.nozzle.value, measured=round(land, 4) * mm,
                       expected=f">= {profile.nozzle} (one extrusion width, typical)",
                       fix="a larger module, or less backlash")
        note = None if self.module.value >= 1 else (f"warning: module {self.module} is under 1mm, the FDM floor "
                                                    f"(Sovol)")
        yield check_of(f"{label}: module at least 1mm", True, measured=self.module, expected=">= 1mm", note=note)

    def to_plain(self) -> dict:
        out = {"module": self.module.to_plain(), "pressure_angle": self.pressure_angle.to_plain(),
               "backlash": self.backlash.to_plain(), "addendum": self.addendum, "dedendum": self.dedendum}
        if self.helix_angle.value:
            out.update(helix_angle=self.helix_angle.to_plain(), hand=self.hand)
        return out
```

- [ ] **Step 4: The parts.** In `parts.py` (imports: `Assembly`, `Datum`, `Loft`, `RackSpec`, `check_of`):

```python
class RackPiece(Part):
    """One printable piece of a `Rack`, from x = `start` to `end` in the rack's frame (the rack places it)."""

    spec: RackSpec = RackSpec(1.5 * mm)
    start: Length = 0 * mm
    end: Length = 100 * mm
    height: Length = 10 * mm
    width: Length = 8 * mm

    def build(self):
        section = self.spec.sketch(self.start, self.end, self.height)
        if self.spec.helix_angle.value:
            self.bar = Loft([section, section.at(self.spec.shear(self.width) * mm, 0 * mm, self.width)], ruled=True)
        else:
            self.bar = Extrude(section, self.width)


class Rack(Assembly):
    """A rack (G2a spec §3.3): `spec` a `RackSpec`, or a pinion's `GearSpec` (its teeth ignored: its module,
    angles, hand and backlash used), `length` along +x from its origin, `height` from its back face to its tooth
    tips, `width` along +z. Its own frame: the pitch line on +x at y = 0, teeth toward +y, a tooth space centred
    at x = 0 (so `.at(mesh.pose_b(angle_a, at))` places it, the space facing the pinion's tooth). `segments=n`
    prints it in n pieces (`piece_0` ...), cut at space centres so their teeth stay in phase. Port `pitch` (the
    pitch line at x = 0, n +y). Printed lying on its side (its face width along z, as modelled)."""

    spec: RackSpec = RackSpec(1.5 * mm)
    length: Length = 100 * mm
    height: Length = 10 * mm
    width: Length = 8 * mm

    def __init__(self, spec=None, length=None, height=None, width=None, segments=1, **params):
        source = caller_source()
        if isinstance(spec, GearSpec):
            spec = RackSpec.of(spec)
        if spec is not None:
            if not isinstance(spec, RackSpec):
                raise GearError(f"Rack takes a RackSpec or a pinion's GearSpec, got {value_text(spec)}", source=source)
            params["spec"] = spec
        for name, value in (("length", length), ("height", height), ("width", width)):
            if value is not None:
                params[name] = value
        super().__init__(**params)
        if isinstance(segments, bool) or not isinstance(segments, int) or segments < 1:
            raise GearError(f"segments is a whole number of pieces, at least 1, got {value_text(segments)}",
                            source=source)
        depth = (self.spec.addendum + self.spec.dedendum) * self.spec.module.value
        if not self.height.value > depth:
            raise GearError(f"a rack's height runs from its back to its tips: {self.height} leaves no bar under its "
                            f"{depth:g}mm teeth; give height > {depth:g}mm", source=source)
        self.segments = segments

    def build(self):
        for i, (x0, x1) in enumerate(self.spec.cuts(self.length.value, self.segments)):
            self.add(f"piece_{i}", RackPiece(spec=self.spec, start=x0 * mm, end=x1 * mm, height=self.height,
                                              width=self.width))
        self.pitch_line = Datum.frame(normal="+y")
        self.port("pitch", self.pitch_line)

    def checks(self):
        yield from self.spec.checks()
        profile = active_profile()
        if profile.process != "fdm":
            return
        bed = max(profile.build_volume[0].value, profile.build_volume[1].value)
        longest = self.length.value / self.segments
        note = None
        if longest > bed:
            n = math.ceil(self.length.value / bed)
            note = (f"warning: rack-longer-than-bed: {self.length.value:g}mm is longer than the bed's {bed:g}mm: "
                    f"Rack(..., segments={n}) prints it in {n} pieces cut at tooth spaces, their teeth in phase")
        yield check_of(f"{self.spec.label}: fits the bed", True, measured=round(longest, 3) * mm,
                       expected=f"<= {bed:g}mm ([fdm] build_volume)", note=note)
```

- [ ] **Step 5: The rack pair.** In `Mesh.__init__`, first:

```python
        rack = b.spec if isinstance(b, Part) and isinstance(getattr(b, "spec", None), RackSpec) else b
        if isinstance(rack, RackSpec):
            self._init_rack(a, rack, source)
            return
        self.rack = False
```

and:

```python
    def _init_rack(self, a: GearSpec, rack: RackSpec, source) -> None:
        """A pinion and a rack (G2a spec §3.3): the same normal module, pressure angle and helix angle, the rack
        made for the pinion's hand; the pinion's centre r + x·m_n from the pitch line."""
        if not isinstance(a, GearSpec) or a.internal:
            raise GearError(f"a rack's pinion is an external gear's GearSpec, got {value_text(a)}", source=source)
        if a.module.value != rack.module.value:
            raise GearError(f"{a.label} and {rack.label} have different modules ({a.module} and {rack.module}): give "
                            f"the rack {a.module}, or RackSpec.of(pinion)", source=source)
        if a.pressure_angle.value != rack.pressure_angle.value or a.helix_angle.value != rack.helix_angle.value:
            raise GearError(f"{a.label} and {rack.label} have different angles: RackSpec.of(pinion) makes its rack",
                            source=source)
        if a.helical and a.hand != rack.hand:
            raise GearError(f"the rack is for a {rack.hand}-hand pinion: give it hand='{a.hand}', or "
                            f"RackSpec.of(pinion)", source=source)
        self.a, self.b, self.internal, self.rack = a, rack, False, True
        m, alpha, x, _, _ = a._t()
        self._aw = alpha
        self._r = a.teeth * m / 2
        self._a = self._r + a.shift * a.module.value
```

  and the properties branch on `self.rack`: `ratio` raises `GearError("a rack pair's motion is a travel: mesh.travel_per_turn (π·m·z) or mesh.travel(angle)")`; `travel_per_turn` (`2π·r` mm; `bad-gear` on a gear pair) and `travel(angle)` (`r·angle` in radians); `contact_ratio` for a rack: `(sqrt(ra² − rb²) − r·sin α_t + (h_a,rack − x)·m_n / sin α_t) / (π·m_t·cos α_t)` (`h_a,rack` the rack's addendum, x the pinion's shift); `flank_gap`: `(b_a + b_rack)/2·cos α_t·cos β_b`; `pose_b`:

```python
        if self.rack:  # G2a: the rack turned at + 90deg, its origin at the contact moved r·(angle_a − at) along it
            s = self._r * (phi_a - theta)
            x = self._a * math.cos(theta) - s * math.sin(theta)
            y = self._a * math.sin(theta) + s * math.cos(theta)
            return Pose(x * mm, y * mm, 0 * mm, ((math.degrees(theta) + 90) % 360) * deg)
```

  `checks()` yields the pinion's checks, the rack spec's, then `pair_checks`; `pair_checks` for a rack yields the same-module check, the pinion's flank check (`flank_start(a)` at most the radius where the rack's tip line meets the line of action, `hypot(r_b, r·sin α_t − (h_a,rack − x)·m_n/sin α_t)`; fix: a smaller root fillet or more shift on the pinion, as `_flank_fix` words it) and the contact ratio (at least 1.2, a note under 1.3), each labelled `"mesh <pinion> / <rack>: ..."`. The module docstring gains "a rack pair (G2a): b a RackSpec or a Rack".

- [ ] **Step 6: Exports.** `mech/__init__.py` exports `RackSpec`, `Rack`, `RackPiece`; its docstring a paragraph: "A rack (G2a §3.3): `mech.Rack(pinion_spec, length, height, segments=1)`, placed `.at(mesh.pose_b(angle_a, at))` with `mesh = mech.Mesh(pinion_spec, mech.RackSpec.of(pinion_spec))`: `mesh.travel_per_turn` is π·m·z."

- [ ] **Step 7: Run the tests:** `uv run pytest tests/mech/ -q`. Expected: all pass (G1's unchanged). If the rack pair's measured gap is off by about half a pitch's worth, the space/tooth phase at x = 0 is inverted: check `outline`'s tooth centres against Decision 25 before touching `pose_b`.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/kits/mech/ tests/mech/test_rack.py
git commit -m "G2a Task 8: the rack: RackSpec, Rack in phased segments, the rack pair's exact pose_b and travel

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 9: Proving pairs and trains over their motion: `Spin`, the generalised `turns`, `Train`

**Files:**
- Create: `src/aicad/kits/mech/train.py`, `tests/mech/test_train.py`.
- Modify: `src/aicad/checks.py` (`Spin`; `RigidSweep`'s docstring :227-245), `src/aicad/kernel/measure.py` (`_motion_trsf` :1286-1296 takes a `Spin` and the unit; `sweep_samples` :1317-1346 passes it), `src/aicad/kits/mech/checks.py` (`turns` :88-135 dispatches; `_pair_turns`, `_train_turns`, `_relation`), `src/aicad/kits/mech/__init__.py`.

**Interfaces:**
- *Consumes:* Tasks 6 to 8's pairs (`Mesh` gear and rack pairs, `WormPair`), their `pose_b`, `pose_wheel`, `travel`; G1's `RigidSweep`, `sweep_samples`, `slack_for`, `check_part`, `short_name`, the planetary `turns`.
- *Produces:*
  - `Spin(turn: float = 0.0, shift: tuple = (0.0, 0.0, 0.0))` (frozen, `aicad.checks`): a unit's motion in its own frame, turned `turn` degrees about its own z through its own origin, then shifted along its own axes (mm).
  - `measure._motion_trsf(node, motion, unit=None) -> gp_Trsf`: a planar `(turn, du, dv)` as before; a `Spin` as `U·(shift∘turn)·U⁻¹`, U the unit's placement.
  - `turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=5, over=None, name=None) -> RigidSweep`: `second` a `Planetary` (G1's call, unchanged; `sun`, `planets`, `ring` required), a `Train` (`turns(self, train)`), else the pair `turns(a, b, mesh)`.
  - `Train(links, same_shaft=())`: `.links` (each `Link(pair, a, b, at)`), `.shafts`, `.input` (the first link's a), `.members`, `.period` (deg), `.ratio`, `.per_turn(member, of=None) -> Quantity | float`, `.motion(member, input_angle) -> Quantity`, `.input_for(member, motion) -> Quantity`, `.poses(input_angle) -> dict`.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_train.py`:

```python
"""Pairs and trains proved over their motion (G2a Task 9, spec §3.4): turns(a, b, mesh) moves the evaluated solids
rigidly (each in its own frame, Spin) over one mesh period (a tooth, a rack's pitch, a worm's lead); a Train chains
pairs through shared shafts: its ratio, each member's motion and Pose, and turns over the whole train. The worm pair
and the rack pair pass turns; a misphased member fails gear-interference."""
import math

import pytest

from aicad import Angle, Assembly, Length, build, deg, mm
from aicad.checks import RigidSweep, Spin
from aicad.kernel.measure import sweep_samples
from aicad.kits import mech
from aicad.kits.mech import GearError
from tests.mech.gears import Gear

A, B = mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
SPUR = mech.Mesh(A, B)
DRIVE = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
PINION = mech.GearSpec(24, 1.5 * mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))


class Spur(Assembly):
    misphase: Angle = 0 * deg

    def build(self):
        self.a = Gear(spec=A).at(0 * mm, 0 * mm)
        p = SPUR.pose_b()
        self.b = Gear(spec=B).at(p.u, p.v, p.n, turn=p.turn + self.misphase)

    def checks(self):
        yield mech.turns(self.a, self.b, SPUR)


def test_a_spur_pair_turns_over_one_tooth():
    result = build(Spur())
    [check] = [c for c in result.checks if c.name == "turns(a, b)"]
    assert check.status == "pass", check.message
    sweep = next(d for d in result.built.part.checks() if isinstance(d, RigidSweep))
    assert [label for label, _ in sweep.steps] == [f"a +{k * 18 / 5:g}deg" for k in range(5)]  # 360/20 over 5
    unit, motion = sweep.steps[1][1][1]
    assert unit is result.built.part.b and motion.turn == pytest.approx(-18 / 5 * 20 / 30) and motion.shift == (0, 0, 0)


def test_a_misphased_pair_fails_gear_interference():
    [check] = [c for c in build(Spur(misphase=6 * deg)).checks if c.name == "turns(a, b)"]
    assert check.status == "fail" and check.code == "gear-interference" and check.message.startswith("at a +0deg")


def test_a_spin_is_the_planar_motion_for_a_gear_at_its_pose():
    result = build(Spur())
    node, part = result.built, result.built.part
    spun = RigidSweep(steps=(("s", ((part.a, Spin(turn=5.0)), (part.b, Spin(turn=-5.0 * 20 / 30)))),),
                      pairs=((part.a, part.b),))
    pose0, pose1 = SPUR.pose_b(angle_a=0 * deg), SPUR.pose_b(angle_a=5 * deg)
    planar = RigidSweep(steps=(("p", ((part.a, (5.0, 0.0, 0.0)), (part.b, mech.planar_motion(pose0, pose1)))),),
                        pairs=((part.a, part.b),))
    assert sweep_samples(node, spun)[0].distance == pytest.approx(sweep_samples(node, planar)[0].distance, abs=1e-9)


class Drive(Assembly):
    def build(self):
        self.axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30 * mm).on(self.axis)
        self.wheel = mech.WormWheel(DRIVE, 8 * mm).at(DRIVE.pose_wheel())

    def checks(self):
        yield mech.turns(self.worm, self.wheel, DRIVE, steps=6)


def test_the_worm_pair_turns_over_one_lead():
    """Spec §7.3: the worm pair passes turns over its period."""
    [check] = [c for c in build(Drive()).checks if c.name == "turns(worm, wheel)"]
    assert check.status == "pass", check.message
    assert "6 steps, worm +0deg to worm +300deg" in check.message


PHI = -90 * deg - math.degrees(30 / 18) * deg


class RackDrive(Assembly):
    def build(self):
        self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm).at(RACK.pose_b(angle_a=PHI, at=-90 * deg))

    def checks(self):
        yield mech.turns(self.pinion, self.rack, RACK)


def test_the_rack_pair_turns_over_one_pitch():
    """Spec §7.3: the rack pair passes turns over its period."""
    [check] = [c for c in build(RackDrive()).checks if c.name == "turns(pinion, rack)"]
    assert check.status == "pass", check.message


class Slide(Assembly):
    """The probe's drive: the worm turns the wheel, the pinion rides the wheel's shaft 6mm up, the rack below."""

    travel: Length = 0 * mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30 * mm)
        self.wheel = mech.WormWheel(DRIVE, 8 * mm)
        self.pinion = mech.SpurGear(PINION, 8 * mm)
        self.rack = mech.Rack(PINION, 80 * mm, 10 * mm)
        train = self.train()
        poses = train.poses(train.input_for(self.rack, self.travel - 40 * mm))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90 * deg)],
                          same_shaft=[(self.wheel, self.pinion, 6 * mm)])

    def checks(self):
        yield mech.turns(self, self.train())


def _slide():
    return build(Slide()).built.part


def test_a_trains_numbers():
    s = _slide()
    t = s.train()
    assert t.input is s.worm and t.members == (s.worm, s.wheel, s.pinion, s.rack)
    # mm of rack per worm turn: a right-hand worm turns its wheel back, so the rack runs toward -x
    assert t.ratio.value == pytest.approx(-math.pi * 1.5 * 24 / 30, rel=1e-12)
    assert t.per_turn(s.rack, of=s.wheel).value == pytest.approx(113.097336, abs=1e-6)  # spec §3.4: 113mm
    assert t.per_turn(s.wheel) == pytest.approx(-1 / 30)  # a right-hand worm turns its wheel back
    assert t.motion(s.pinion, 30 * 360 * deg).value == pytest.approx(-360.0)
    assert t.input_for(s.rack, t.ratio).value == pytest.approx(360.0)
    poses = t.poses(0 * deg)
    assert poses[s.pinion].n == 6 * mm and poses[s.pinion].turn == poses[s.wheel].turn
    assert poses[s.rack].v.value == pytest.approx(-18.0) and poses[s.rack].n == 6 * mm


@pytest.mark.parametrize("travel", [0 * mm, 17 * mm])
def test_a_built_train_turns_at_any_travel(travel):
    [check] = [c for c in build(Slide(travel=travel)).checks if c.name.startswith("turns(")]
    assert check.status == "pass", check.message


def test_a_train_refuses_what_it_cannot_reach():
    s = _slide()
    with pytest.raises(GearError) as exc:
        mech.Train([(DRIVE, s.worm, s.wheel), (RACK, s.pinion, s.rack)])
    assert "pinion is reached from no link of the input worm" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(RACK, s.pinion, s.rack), (SPUR, s.rack, s.wheel)])
    assert "a rack drives nothing" in exc.value.message


def test_turns_without_a_mesh_names_the_call():
    s = build(Spur()).built.part
    with pytest.raises(Exception) as exc:
        mech.turns(s.a, s.b)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "mech.turns(self.a, self.b, mesh)" in exc.value.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_train.py -q` gives `ImportError: cannot import name 'Spin' from 'aicad.checks'`.

- [ ] **Step 3: `Spin` and the kernel.** In `aicad/checks.py`, before `RigidSweep`:

```python
@dataclass(frozen=True)
class Spin:
    """A unit's motion in its own frame (G2a): turned `turn` degrees about its own z axis through its own origin
    (right-handed), then shifted `shift` (mm) along its own x, y and z: a gear or a worm turning on its axis, a
    rack sliding along its pitch line, wherever the assembly placed it."""

    turn: float = 0.0
    shift: tuple = (0.0, 0.0, 0.0)
```

  `RigidSweep`'s docstring: "at each step, `(label, ((unit, motion), ...))`: a motion `(turn_deg, du_mm, dv_mm)` turns the unit about the checking part's z axis through its origin, then shifts it in its xy plane (G1); a `Spin` moves it in its own frame (G2a)". In `measure.py`:

```python
def _motion_trsf(node: Built, motion, unit: Built | None = None) -> gp_Trsf:
    """A motion as a world transform: a planar `(turn_deg, du, dv)` in `node`'s own frame, P·(shift∘turn)·P⁻¹ with
    P the node's placement; a `Spin` in the unit's own frame, U·(shift∘turn)·U⁻¹ with U the unit's (G2a)."""
    rot, shift = gp_Trsf(), gp_Trsf()
    if isinstance(motion, Spin):
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(motion.turn))
        shift.SetTranslation(gp_Vec(*motion.shift))
        place = None if unit is None else unit.placement
    else:
        turn, du, dv = motion
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
        shift.SetTranslation(gp_Vec(du, dv, 0))
        place = node.placement
    local = shift.Multiplied(rot)  # turn first, then shift
    if place is None:
        return local
    return place.Multiplied(local).Multiplied(place.Inverted())
```

  and in `sweep_samples`: `moves[unit.name] = _motion_trsf(node, motion, node.children[unit.name])`. (`Spin` joins the imports from `aicad.checks`.)

- [ ] **Step 4: The pairs' motion.** In `mech/checks.py`:

```python
PAIR_FIX = ("the pair binds as it turns: place b at the pair's pose for a's turn (mesh.pose_b(angle_a, at), "
            "pair.pose_wheel(worm_angle)), both built from the same specs")
TRAIN_FIX = ("the train binds as it turns: place every member at train.poses(input)[member] (a worm "
             ".on(pair.worm_frame(), turn=...)), built from the pairs' specs")


def _relation(pair, source) -> tuple[str, float, float, Quantity]:
    """How b follows a in `pair`: `(kind, factor, period deg of a, module)`: "turn" b's turn per degree of a's
    (an external pair −z_a/z_b, a ring +z_a/z_b, a worm's wheel −h·z1/z2); "travel" a rack's mm per radian of
    a's turn (its pitch radius). The period is one tooth of a (a rack's pitch too), a worm's whole lead."""
    if isinstance(pair, WormPair):
        h = 1.0 if pair.hand == "right" else -1.0
        return "turn", -h * pair.starts / pair.wheel_teeth, 360.0, pair.module
    if isinstance(pair, Mesh):
        period = 360.0 / pair.a.teeth
        if pair.rack:
            return "travel", pair.travel(1 * deg).value * 180 / math.pi, period, pair.a.module
        sign = 1.0 if pair.internal else -1.0
        return "turn", sign * pair.a.teeth / pair.b.teeth, period, pair.a.module
    raise GearError(f"turns mesh takes a mech.Mesh (a gear or rack pair) or a mech.WormPair, got {value_text(pair)}",
                    source=source)


def _spin(kind: str, factor: float, d: float) -> Spin:
    """The motion of a member whose `factor` is per degree (turn) or per radian (travel) of `d` degrees."""
    return Spin(turn=factor * d) if kind == "turn" else Spin(shift=(factor * math.radians(d), 0.0, 0.0))


def _steps(steps, source) -> int:
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _bad(f"turns steps: expected a whole number of steps, at least 1, got {value_text(steps)}", source)
    return steps


def _span(over, period: float, source) -> float:
    span = _angle(over if over is not None else period * deg, "turns over", source).value
    if not (math.isfinite(span) and span > 0):
        raise _bad(f"turns over: expected an angle above 0 like one tooth, got {value_text(over)}", source)
    return span


def _pair_turns(a, b, mesh, steps, over, name, source) -> RigidSweep:
    """`turns(a, b, mesh)`: a turned from its built pose by k·over/steps (default one period), b by the pair's
    relation, each in its own frame (`Spin`), never rebuilt; a touch is `gear-interference`."""
    if mesh is None:
        raise _bad("turns of a pair: give the pair's Mesh or WormPair, mech.turns(self.a, self.b, mesh)", source)
    a, b = check_part(a, "turns a", source), check_part(b, "turns b", source)
    for what, unit in (("a", a), ("b", b)):
        if isinstance(unit, PartPattern):
            raise _bad(f"turns {what}: expected one gear, a child Part, got the pattern {unit.path}", source)
    kind, factor, period, module = _relation(mesh, source)
    steps, span = _steps(steps, source), _span(over, period, source)
    run = []
    for k in range(steps):
        d = k * span / steps
        run.append((f"{short_name(a)} +{d:g}deg", ((a, Spin(turn=d)), (b, _spin(kind, factor, d)))))
    return RigidSweep(steps=tuple(run), pairs=((a, b),), slack=slack_for(module), code="gear-interference",
                      fix=PAIR_FIX, source=source,
                      name=name if name is not None else f"turns({short_name(a)}, {short_name(b)})")


def _train_turns(assembly, train, steps, over, name, source) -> RigidSweep:
    """`turns(self, train)`: the input turned by k·over/steps (default the first link's period), every member
    by its own motion (`Spin`), each link's pair checked."""
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    steps, span = _steps(steps, source), _span(over, train.period.value, source)
    run = []
    for k in range(steps):
        d = k * span / steps
        run.append((f"{short_name(train.input)} +{d:g}deg",
                    tuple((m, _spin(kind, factor, d)) for m, (kind, factor) in train.factors.items())))
    pairs = tuple((link.a, link.b) for link in train.links)
    slack = min(slack_for(m).value for m in train.modules) * mm
    return RigidSweep(steps=tuple(run), pairs=pairs, slack=slack, code="gear-interference", fix=TRAIN_FIX,
                      source=source,
                      name=name if name is not None else f"turns({', '.join(short_name(m) for m in train.members)})")


def turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=5, over=None,
          name: str | None = None) -> RigidSweep:
    """The gears turn (spec §2.6, G2a §3.4), by rigid transforms of the evaluated solids, never a rebuild:
    `turns(self, gb, sun=, planets=, ring=)` a planetary (G1); `turns(a, b, mesh)` a pair (a `Mesh` of gears or
    a rack, a `WormPair`: a the worm) over one mesh period of a (a tooth; a rack's pitch; a worm's lead) at
    `steps` samples; `turns(self, train)` a `Train`, every link at once. A touch is `gear-interference` at the
    first step, naming it and the pair."""
    source = caller_source()
    if sun is not None or planets is not None or ring is not None or isinstance(second, Planetary):
        return _planetary_turns(first, second, sun, planets, ring, crank, steps, over, name, source)
    if isinstance(second, Train):
        return _train_turns(first, second, steps, over, name, source)
    return _pair_turns(first, second, mesh, steps, over, name, source)
```

  `_planetary_turns(assembly, gb, sun, planets, ring, crank, steps, over, name, source)` is G1's body of `turns` unchanged (its `gb` refusal "turns gb takes a mech.Planetary, like ...", its messages), with `sun`, `planets`, `ring` checked present ("turns of a planetary: give sun=, planets= and ring=", `bad-check-args`). The module docstring adds the pair and train forms.

- [ ] **Step 5: `Train`.** `src/aicad/kits/mech/train.py`:

```python
"""Gear trains (G2a spec §3.4): pairs chained through shared shafts, as a value over the assembly's child parts.
Pure Python. The first link's a is the input, an angle; every member's motion follows: a gear's or a worm's turn
(deg) about its own axis, a rack's travel (mm) along its own x. `poses(input)` places every member by its link's
own placement, `turns(self, train)` proves the whole train turns."""
import math
from dataclasses import dataclass

from aicad.core.part import Part
from aicad.core.pattern import Pose
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.worm import WormPair


@dataclass(frozen=True, eq=False)
class Link:
    pair: object
    a: Part
    b: Part
    at: Quantity


def _name(part) -> str:
    return getattr(part, "_name", None) or getattr(part, "path", value_text(part))


class Train:
    """`mech.Train([(pair, a, b), (pair, a, b, at), ...], same_shaft=[(x, y), (x, y, n), ...])` (G2a spec §3.4):
    each link a pair (`Mesh` of gears or a rack, `WormPair`: a the worm) and its two child parts, b in direction
    `at` from a (default 0deg); each `same_shaft` item two members on one shaft, y `n` along it from x."""

    def __init__(self, links, same_shaft=()):
        from aicad.kits.mech.checks import _relation  # checks imports this module

        source = caller_source()
        if not isinstance(links, (list, tuple)) or not links:
            raise GearError("Train takes a list of links (pair, a, b) or (pair, a, b, at)", source=source)
        made = []
        for item in links:
            if not isinstance(item, tuple) or len(item) not in (3, 4):
                raise GearError(f"a Train link is (pair, a, b) or (pair, a, b, at), got {value_text(item)}",
                                source=source)
            pair, a, b, *rest = item
            if not isinstance(pair, (Mesh, WormPair)) or not isinstance(a, Part) or not isinstance(b, Part):
                raise GearError(f"a Train link is (a Mesh or WormPair, a child part, a child part), got "
                                f"{value_text(item)}", source=source)
            at = require(rest[0], "angle", "Train link at", source) if rest else 0 * deg
            made.append(Link(pair, a, b, at))
        shafts = []
        for item in same_shaft:
            if not isinstance(item, tuple) or len(item) not in (2, 3):
                raise GearError(f"a same_shaft item is (x, y) or (x, y, n), got {value_text(item)}", source=source)
            x, y, *n = item
            shafts.append((x, y, require(n[0], "length", "Train same_shaft n", source) if n else 0 * mm))
        self.links, self.shafts, self.input = tuple(made), tuple(shafts), made[0].a
        self.factors: dict = {self.input: ("turn", 1.0)}
        self._period = _relation(made[0].pair, source)[2]
        self.modules = tuple(_relation(link.pair, source)[3] for link in made)
        for _ in range(len(made) + len(shafts)):
            for link in made:
                if link.a in self.factors:
                    kind, f = self.factors[link.a]
                    if kind != "turn":
                        raise GearError(f"Train: {_name(link.a)} is a rack, and a rack drives nothing: start a link "
                                        f"from a gear or a worm", source=source)
                    rel, factor, _, _ = _relation(link.pair, source)
                    self._reach(link.b, (rel, f * factor), source)
            for x, y, _ in shafts:
                if x in self.factors:
                    self._reach(y, self.factors[x], source)
                elif y in self.factors:
                    self._reach(x, self.factors[y], source)
        everyone = [m for link in made for m in (link.a, link.b)] + [m for x, y, _ in shafts for m in (x, y)]
        for m in everyone:
            if m not in self.factors:
                raise GearError(f"Train: {_name(m)} is reached from no link of the input {_name(self.input)}: link "
                                f"it, or put it on a shaft with a member (same_shaft=[(x, y)])", source=source)
        self.members = tuple(dict.fromkeys(everyone))

    def _reach(self, member, factor, source) -> None:
        old = self.factors.get(member)
        if old is not None and (old[0] != factor[0] or abs(old[1] - factor[1]) > 1e-12 * max(1.0, abs(old[1]))):
            raise GearError(f"Train: {_name(member)} is driven two ways that disagree", source=source)
        self.factors[member] = factor

    @property
    def period(self) -> Quantity:
        """One mesh period of the input: a tooth of its first gear, a worm's lead (360deg)."""
        return self._period * deg

    def per_turn(self, member, of=None):
        """`member`'s motion per turn of `of` (default the input): a rack's mm (a Quantity), else turns (a float,
        negative when it turns the other way)."""
        kind, f = self.factors[member]
        _, base = self.factors[of if of is not None else self.input]
        if kind == "travel":
            return f / base * 2 * math.pi * mm
        return f / base

    @property
    def ratio(self):
        """The last link's b per turn of the input (`per_turn`)."""
        return self.per_turn(self.links[-1].b)

    def motion(self, member, input_angle) -> Quantity:
        """`member`'s turn (deg) or travel (mm) when the input has turned `input_angle` from 0."""
        a = require(input_angle, "angle", "Train.motion input_angle", caller_source()).value
        kind, f = self.factors[member]
        return f * a * deg if kind == "turn" else f * math.radians(a) * mm

    def input_for(self, member, motion) -> Quantity:
        """The input's turn at which `member` has turned (or travelled) `motion`."""
        kind, f = self.factors[member]
        dim = "angle" if kind == "turn" else "length"
        value = require(motion, dim, "Train.input_for motion", caller_source()).value
        return (value / f if kind == "turn" else math.degrees(value / f)) * deg

    def poses(self, input_angle) -> dict:
        """Every member's Pose at the input's turn `input_angle`: the input `Pose(0, 0, 0, input_angle)` (a worm's
        turn, for `.on(pair.worm_frame(), turn=...)`); each link's b where its pair puts it for a's turn (a gear
        or rack `pose_b(a's turn, at)` from a's position; a worm's wheel `pose_wheel(worm's turn, at)`, at the
        pair's layout origin); a same-shaft member at its partner's (u, v), n further along, the same turn."""
        a0 = require(input_angle, "angle", "Train.poses input_angle", caller_source())
        out = {self.input: Pose(0 * mm, 0 * mm, 0 * mm, a0)}
        for _ in range(len(self.links) + len(self.shafts)):
            for link in self.links:
                if link.a in out and link.b not in out:
                    pa = out[link.a]
                    if isinstance(link.pair, WormPair):
                        out[link.b] = link.pair.pose_wheel(pa.turn, at=link.at, n=pa.n)
                    else:
                        pb = link.pair.pose_b(angle_a=pa.turn, at=link.at)
                        out[link.b] = Pose(pa.u + pb.u, pa.v + pb.v, pa.n + pb.n, pb.turn)
            for x, y, n in self.shafts:
                if x in out and y not in out:
                    out[y] = Pose(out[x].u, out[x].v, out[x].n + n, out[x].turn)
        return out
```

(`Pose.turn` from `pose_b` and `pose_wheel` is reduced mod 360deg; `poses` passes it on as an angle, which `pose_b` and `pose_wheel` take whatever its size.) The test's `poses[self.wheel]` at input 0: `pose_wheel(0deg)`; `poses[self.pinion]` 6mm up; the rack 18mm from the pinion's axis toward −y.

- [ ] **Step 6: Exports.** `mech/__init__.py` exports `Train`, and its docstring: "Proving a pair or a train over its motion (G2a §3.4): `mech.turns(self.a, self.b, mesh)` (a gear pair, a rack pair, a worm pair) and `mech.turns(self, train)`, `train = mech.Train([(drive, self.worm, self.wheel), (rack, self.pinion, self.rack, -90*deg)], same_shaft=[(self.wheel, self.pinion, 6*mm)])`: `train.ratio`, `train.motion(member, a)`, `train.input_for(member, m)`, `train.poses(a)`."

- [ ] **Step 7: Run the tests:** `uv run pytest tests/mech/ tests/kernel/test_rigid_sweep.py -q`. Expected: all pass, G1's `test_turns.py` and `test_rigid_sweep.py` unchanged.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/kits/mech/ tests/mech/test_train.py
git commit -m "G2a Task 9: turns for any pair and for trains: Spin (a unit's own-frame motion), Train's ratio, motions and poses

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 10: Discovery: `aicad help gears` and `help threads`, the skills, the `threads-available` hint, `examples/slide`, the README

**Files:**
- Create: `src/aicad/thread/help.py` (`threads_text`), `examples/slide/project.toml`, `examples/slide/.gitignore`, `examples/slide/parts/slide.py`, `tests/threads/test_discovery.py`.
- Modify:
  - `src/aicad/kits/mech/help.py` (`_LINES` :5-84: the helical, worm, rack, train and proving sections, the refusals);
  - `src/aicad/cli.py` (the help topics :19, :471-480, :689-692: `threads`), `src/aicad/mcp_server.py` (:60-61 the docstring, :147-150 `INSTRUCTIONS`, `THREADS_URI` after :714, its resource after :842), `src/aicad/thread/__init__.py` (`threads_text`);
  - `src/aicad/_build.py` (`_guided` :382-387 adds `_thread_hints`; the hint after `_uses_mech` :543), `src/aicad/diagnostics.py` (`threads-available` in `ADVISORY` and the comment above it);
  - skills: `src/aicad/skills/designing-for-fdm/SKILL.md` (the Gears section :87-94 and a new Threads section), its `resources/numbers.md` and `resources/sounds-like.md`; `src/aicad/skills/fitting-parts/SKILL.md` (the Decide-first table :25-40, Known limits :107); `src/aicad/skills/machining-parts/resources/decisions.md` (:117-120);
  - `README.md` (the Gears section: helical, worm, rack, train; a new Threads section; `examples/slide` in the examples list), main spec §4.2 (`threads-available`), §6 (the `aicad help threads` row after `help gears` :993; the resources line :935);
  - `tests/mech/test_discovery.py` (new tests appended; no existing test changes), `tests/test_m2c_examples.py` (two edits below).

**Interfaces:**
- *Consumes:* everything above.
- *Produces:*
  - `threads_text() -> str` (no trailing newline): `aicad help threads` and `aicad://reference/threads`; `THREADS_URI = "aicad://reference/threads"`.
  - `_thread_hints(tree) -> list[Diagnostic]`: the `threads-available` info (Decision 30): at the first `Loft(` or `Sketch.path(` call of a user part file that names a thread designation of M5 or larger (or `Tr<d>x<p>`) and says "thread" in its prose, when no loaded file imports `aicad.thread`, `thread`, `Thread`, `threads_mate` or calls `hole.tapped`. Message: `<file:line> draws a Loft in a file that names M10: aicad has modelled threads (aicad help threads, aicad://reference/threads): thread.metric("M10"), Thread(t, length).on(face), Holes(hole.tapped(t)), threads_mate(screw.thread, nut.tapped)` (`Sketch.path` in place of `Loft` when that is the call).
  - `examples/slide`: `Slide(Assembly)` with param `travel: Length`, the drive and clamp of Decision 31.

- [ ] **Step 1: Write the failing tests.** `tests/threads/test_discovery.py`:

```python
"""Finding the threads (G2a Task 10, spec §4): aicad help threads equal over the CLI and MCP, its snippets built in a
worked file, and the threads-available hint on a hand-made thread."""
import anyio
import pytest

from aicad import build_file, skills
from aicad.cli import main
from aicad.thread import threads_text

SNIPPETS = ('thread.metric("M10")', "thread.nut_hex(M10)", "Thread(M10, 15*mm).on(self.knob.top)",
            "Holes(hole.tapped(M10)).through(self.body.end)", "threads_mate(self.screw.thread, self.nut.tapped)",
            'allow("potential-overhang", on=self.thread')

WORKED = '''"""A thumb screw in a printed nut (the snippets of aicad help threads)."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)


class ThumbScrew(Part):
    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Clamp(Assembly):
    def build(self):
        self.screw = ThumbScrew().at(0*mm, 0*mm, -2*mm)
        self.nut = Nut().at(0*mm, 0*mm, 8*mm)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


__main_part__ = Clamp
'''


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def _project(tmp_path, code):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir(exist_ok=True)
    (tmp_path / "parts" / "p.py").write_text(code)
    return build_file("parts/p.py", root=tmp_path)


def test_help_threads_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "threads"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == threads_text()
    pytest.importorskip("mcp")
    from aicad.mcp_server import INSTRUCTIONS, THREADS_URI, create_server

    assert THREADS_URI == "aicad://reference/threads" and THREADS_URI in INSTRUCTIONS
    [served] = list(anyio.run(create_server().read_resource, THREADS_URI))
    assert served.content == threads_text()


def test_help_threads_covers_what_the_spec_names():
    text = threads_text()
    for words in ("ISO 68-1", "ISO 262", "trapezoidal", "Tr10x2", "nut_hex", "ISO 4032", "[fits] thread", "0.2mm",
                  "below M5", "hole.insert(...) or a pilot", "M6 and up print reliably", "Thread(", "bevel=True",
                  "side, flank, start, end", "hole.tapped", "modelled=True", "6g/6H", "threads_mate", "0.05mm",
                  "0.8·d", "20deg", "36", "threads-interfere", "bad-thread", "printed-thread-small", "HelicalSweep",
                  "OCCT-043", "UNF, BSP and NPT"):
        assert words in text, words
    assert not text.endswith("\n")


def test_every_snippet_is_in_the_text_and_the_worked_file_builds(tmp_path):
    text = threads_text()
    for snippet in SNIPPETS:
        assert snippet in text and snippet in WORKED, snippet
    result = _project(tmp_path, WORKED)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], str(result)


HAND_MADE = '''"""An M10 thumb screw. Threads: hand lofted, one section per turn."""
from aicad import Loft, Part, Sketch, mm


class Screw(Part):
    def build(self):
        self.turn_0 = Loft([Sketch.circle(5*mm), Sketch.circle(5*mm).at(0*mm, 0*mm, 1.5*mm)])
'''


def test_a_hand_made_thread_gets_the_hint(tmp_path):
    result = _project(tmp_path, HAND_MADE)
    [hint] = [d for d in result.diagnostics if d.code == "threads-available"]
    assert hint.level == "info" and hint.source.endswith("p.py:7")
    assert hint.message.endswith("draws a Loft in a file that names M10: aicad has modelled threads (aicad help "
                                 "threads, aicad://reference/threads): thread.metric(\"M10\"), Thread(t, length)"
                                 ".on(face), Holes(hole.tapped(t)), threads_mate(screw.thread, nut.tapped)")


@pytest.mark.parametrize("code", [
    HAND_MADE.replace("M10", "M3"),  # a screw, not a thread to model
    HAND_MADE.replace("Threads: hand lofted", "Hand lofted"),  # no thread in its prose
    HAND_MADE.replace("from aicad import Loft", "from aicad import thread, Loft"),  # already uses aicad.thread
])
def test_no_hint_otherwise(tmp_path, code):
    result = _project(tmp_path, code)
    assert not [d for d in result.diagnostics if d.code == "threads-available"]
```

`tests/mech/test_discovery.py` gains (appended; its imports gain `from pathlib import Path` if needed):

```python
GEAR_SNIPPETS = ("mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)", "DRIVE.worm_frame()",
                 "mech.Worm(DRIVE, 30*mm)", "mech.WormWheel(DRIVE, 8*mm)",
                 "mech.Mesh(PINION, mech.RackSpec.of(PINION))",
                 "mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], "
                 "same_shaft=[(self.wheel, self.pinion, 6*mm)])",
                 "train.poses(train.input_for(self.rack, self.travel))", "mech.turns(self, train)",
                 "mech.meshes(self.worm, self.wheel, DRIVE)", 'helix_angle=20*deg, hand="right"')

GEAR_WORKED = '''"""A worm drive and a rack (the snippets of aicad help gears, G2a)."""
from aicad import Assembly, Length, deg, mm
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))
HELICAL = mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right")


class Drive(Assembly):
    travel: Length = -40*mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm)
        self.wheel = mech.WormWheel(DRIVE, 8*mm)
        self.pinion = mech.SpurGear(PINION, 8*mm)
        self.rack = mech.Rack(PINION, 80*mm, 10*mm)
        train = self.train()
        poses = train.poses(train.input_for(self.rack, self.travel))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], same_shaft=[(self.wheel, self.pinion, 6*mm)])

    def checks(self):
        train = self.train()
        yield from DRIVE.checks()
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, train)


__main_part__ = Drive
'''


def test_help_gears_covers_g2a():
    text = mech.gears_text()
    for words in ("Helical and herringbone", "normal module", "transverse_pressure_angle", "b needs hand='left'",
                  "herringbone=True", "30deg", "45deg", "Worm and wheel", "axial module", "self_locking",
                  "never guaranteed", "not throated", "point contact", "pose_wheel", "worm_frame", "Racks",
                  "travel_per_turn", "pi·m·z", "segments=", "rack-longer-than-bed", "Trains", "same_shaft",
                  "input_for", "turns(self, train)", "one period"):
        assert words in text, words


def test_every_gear_snippet_is_in_the_text_and_the_worked_file_builds(tmp_path):
    text = mech.gears_text()
    for snippet in GEAR_SNIPPETS:
        assert snippet in text and (snippet in GEAR_WORKED or snippet == 'helix_angle=20*deg, hand="right"'), snippet
    result = _project(tmp_path, GEAR_WORKED)
    assert result.ok and all(c.passed for c in result.checks), str(result)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/threads/test_discovery.py tests/mech/test_discovery.py -q` gives `ImportError: cannot import name 'threads_text' from 'aicad.thread'`.

- [ ] **Step 3: `aicad help threads`.** `src/aicad/thread/help.py`:

```python
"""`aicad help threads` (G2a spec §4): the thread vocabulary's reference, the text the CLI prints and the MCP
resource `aicad://reference/threads` serves. Every snippet is built by `tests/threads/test_discovery.py`. Pure
Python."""

_LINES = (
    "aicad threads: modelled screw threads (from aicad import thread, Thread, Holes, hole, threads_mate)",
    "",
    "Specs (aicad.thread: values, every number with its source)",
    '  M10 = thread.metric("M10")   ISO 68-1 basic profile, ISO 262 coarse pitch (M3 0.5 ... M10 1.5 ... M20 2.5); '
    'thread.metric("M10x1.25") a fine pitch; hand="left"',
    '  thread.trapezoidal("Tr10x2")   ISO 2904: 30deg, depth P/2, a lead screw\'s',
    "  M10.pitch_d 9.026mm, M10.minor_d 8.376mm (D1), M10.flank_angle 30deg (half the 60deg thread angle), "
    "M10.depth",
    "  NUT = thread.nut_hex(M10)   ISO 4032: 16mm across flats, 8.4mm thick: "
    "Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)",
    "",
    "Printing ([fits] thread in project.toml)",
    "  on an FDM part a screw's thread moves [fits] thread (default 0.2mm) toward its axis and a nut's away from it: "
    "a window of play of about 100deg of a turn at M10; raise it if prints bind, lower it if they rattle",
    "  below M5 on FDM is refused (bad-thread): printed threads below M5 do not hold; use hole.insert(...) or a pilot; "
    "M5 warns (printed-thread-small): M6 and up print reliably",
    "  print a thread's axis vertical; a 60deg thread's flanks are 30deg off the bed: "
    'self.allow("potential-overhang", on=self.thread, reason="a 60deg thread\'s flank, as on any printed screw")',
    "  any other process: the basic profile, and the class to put on the drawing (6g/6H; 7e/7H for Tr)",
    "",
    "An external thread",
    "  self.thread = Thread(M10, 15*mm).on(self.knob.top)   a core at the minor diameter and the tooth along a true "
    "helix, 15mm along the face's n; bevel=True cuts 45deg lead-ins at both ends",
    "  faces: side, flank, start, end (and bevel); never a pattern; at least two pitches long",
    "",
    "An internal thread",
    "  self.tapped = Holes(hole.tapped(M10)).through(self.body.end)   on FDM: the bore at D1 + 2 x [fits] thread, the "
    "thread cut along a true helix, a 90deg countersink at each open end (so the screw starts)",
    "  a catalog screw works too, hole.tapped(M5); on a machined part hole.tapped stays cosmetic (the tap drill, the "
    "thread as metadata) unless hole.tapped(M10, modelled=True) (class 6H)",
    "",
    "Proving a pair mates (in the assembly's checks())",
    "  yield threads_mate(self.screw.thread, self.nut.tapped)   coaxial within 0.05mm and one thread; engaged at "
    "least 0.8·d (typical, for a printed nut); clear over at least 20deg of a turn of the screw",
    "  the screw's phase is searched, not computed: 36 rotations of the built screw about its axis; the failure, "
    "threads-interfere, names the window, the worst phase and the clearance to add",
    "",
    "The primitive underneath",
    '  HelicalSweep(profile, pitch, length, hand="right", cut=False, starts=1).on(face): a Sketch drawn in the axial '
    "half-plane (u the radius > 0, v along the axis) swept along a true helix; faces flank, ends",
    "  every helical feature (Thread, hole.tapped, HelicalSweep, mech.Worm) stays 0.01mm inside its stock and is "
    "checked against its Pappus volume; OpenCascade's seam-phase failure (OCCT-043) is rebuilt one turn per solid, "
    "else feature-failed naming the guard",
    "",
    "Refusals",
    "  bad-thread: an unknown designation (it lists the sizes); below M5 on FDM; a Thread under two pitches long, a "
    "tapped hole with under two pitches of material; an inch screw modelled",
    "  not in aicad yet: UNF, BSP and NPT, tapers, thread callouts on drawings",
)


def threads_text() -> str:
    """The text of `aicad help threads` and of `aicad://reference/threads` (no trailing newline)."""
    return "\n".join(_LINES)
```

`cli.py`: the usage line (:19) `features|frames|lints|gears|holes|layout|threads`; the help command's `texts` gains `"threads": threads_text` (imported from `aicad.thread`) and its `choices` `"threads"`; its help string "'threads' modelled threads: specs, [fits] thread, Thread, hole.tapped, threads_mate". `mcp_server.py`: `THREADS_URI = "aicad://reference/threads"  # aicad help threads (G2a)`; the resource (`name="threads"`, `text/plain`, "the modelled threads' reference: the text of aicad help threads"); `INSTRUCTIONS` gains, after the layout line and before "Start with the designing-an-object skill" (its end is asserted by `tests/test_mcp_guides.py:171` and `tests/test_mcp_skills.py:150`), "For a screw thread (a printed bolt or nut, a lead screw), aicad://reference/threads: thread.metric, Thread, hole.tapped, threads_mate." and the gears line becomes "For gears (a gearbox, spur, helical or ring gears, a worm or a rack), aicad://reference/gears is the kit: start at mech.Planetary.options, mech.WormPair or mech.Mesh."; the module docstring names the resource. Main spec §6 gains the row `| aicad help threads | | the thread vocabulary's reference (aicad.thread.threads_text()): specs, [fits] thread, the size floor, Thread, hole.tapped(modelled=), threads_mate; a worked snippet tests/threads/test_discovery.py builds; the MCP resource aicad://reference/threads (text/plain) serves the same text (G2a) |` and the resources line names it.

- [ ] **Step 4: `aicad help gears`.** In `mech/help.py`, the first line becomes "aicad gears: involute spur, helical and internal gears, planetary sets, worms and racks (aicad.kits.mech; from aicad.kits import mech)"; before "Printing (designing-for-fdm, Gears)" insert:

```python
    "Helical and herringbone gears (G2a)",
    '  mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right"): module is the normal module (BOSL2, FreeCAD, '
    "hobbing): pitch_d = z·m/cos(helix); .transverse_module, .transverse_pressure_angle (21.17deg at 20deg, 20deg)",
    "  a pair on parallel shafts: one module and helix angle, opposite hands; mech.Mesh(a, b) refuses a wrong hand "
    "naming the fix (b needs hand='left'); its centre distance uses the transverse module",
    "  mech.SpurGear(spec, width) twists its teeth width·tan(helix)/r from its bottom face (Extrude(..., twist=)); "
    "herringbone=True: two halves of opposite twist, no axial thrust",
    "  printing: up to 30deg on FDM (a passing check notes more), 45deg as a herringbone (each half prints from the "
    "middle out)",
    "",
    "Worm and wheel (G2a)",
    "  DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)   module is the worm's axial "
    "module (KHK); or lead_angle= in place of worm_d",
    "    DRIVE.ratio 30, DRIVE.lead_angle 6.12deg, DRIVE.lead 4.712mm, DRIVE.centre_distance 29.5mm, "
    "DRIVE.self_locking: likely below 4deg, possible to 11deg, no above (never guaranteed: friction decides)",
    "  self.worm_axis = DRIVE.worm_frame()   the worm's axis, centre_distance from the wheel's, along +y (at= turns "
    "it about the wheel), u toward the wheel",
    "  self.worm = mech.Worm(DRIVE, 30*mm).on(self.worm_axis, turn=a)   its origin at its mid-length, a thread "
    "facing the wheel at turn 0",
    "  self.wheel = mech.WormWheel(DRIVE, 8*mm).at(DRIVE.pose_wheel(a))   its origin at its mid-plane: a helical "
    "gear of the worm's lead angle and hand",
    "  the wheel is not throated: point contact, what printed worm drives use (a throated wheel is later); grease it",
    "  printing: a worm on its end overhangs at its flanks: allow potential-overhang on it with that reason; a lead "
    "angle under 3deg notes a steeper one",
    "",
    "Racks (G2a)",
    "  RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))   RACK.travel_per_turn = pi·m·z (24 teeth at m1.5: 113mm), "
    "RACK.travel(angle)",
    "  self.rack = mech.Rack(PINION, 120*mm, 10*mm).at(RACK.pose_b(angle_a=pinion_turn, at=-90*deg))   pitch line "
    "on +x, teeth +y, a tooth space at x = 0; height from its back to its tips",
    "  mech.Rack(..., segments=2): pieces cut at tooth spaces, teeth in phase; on FDM a rack longer than the bed "
    "notes rack-longer-than-bed",
    "",
    "Trains: one input, every member's motion and pose (G2a)",
    "  train = mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], "
    "same_shaft=[(self.wheel, self.pinion, 6*mm)])",
    "  train.ratio (the last member per input turn: mm for a rack), train.per_turn(self.rack, of=self.wheel) "
    "113mm, train.motion(member, a), train.input_for(self.rack, travel)",
    "  create the members unplaced, make the train, then place them: poses = "
    "train.poses(train.input_for(self.rack, self.travel)); self.wheel.at(poses[self.wheel]); "
    "self.worm.on(self.worm_axis, turn=poses[self.worm].turn)",
    "",
    "Proving pairs over their motion (G2a)",
    "  yield mech.meshes(self.worm, self.wheel, DRIVE)   any Mesh (gears, a rack) or WormPair: the flank gap",
    "  yield mech.turns(self.pinion, self.rack, RACK)   one pair over one period (a tooth, a rack's pitch, a worm's "
    "lead), each solid moved in its own frame, never rebuilt",
    "  yield mech.turns(self, train)   every link of a train at once; a touch is gear-interference naming the step "
    "and the pair",
    "",
```

and the Refusals section gains: "  a helical pair of different helix angles or one hand; a helical ring (not yet); a WormPair given both worm_d and lead_angle, or a root under 0; a rack of another module or hand (RackSpec.of(pinion) makes the right one); a Train member reached from no link, or a rack driving one". (`test_help_gears_covers_the_layers_conventions_checks_and_fixes`' words all stay.)

- [ ] **Step 5: The hint.** `_build.py`, after `_uses_mech`:

```python
# --- the threads-available hint (G2a) -------------------------------------------------------------------------------

DESIGNATION = re.compile(r"\b(M(\d+(?:\.\d+)?)(?:x\d+(?:\.\d+)?)?|Tr\d+(?:\.\d+)?x\d+(?:\.\d+)?)\b")


def _thread_hints(tree: dict | None) -> list[Diagnostic]:
    """The `threads-available` hint (G2a, Decision 30): an info at the first `Loft(` or `Sketch.path(` call of a
    user part file that names a thread designation of M5 or larger (or Tr) and says "thread" in its prose, when no
    loaded file uses aicad.thread (an import of thread, Thread or threads_mate, or a hole.tapped call). Never breaks
    a build."""
    from aicad.profile import find_root

    if tree is None:
        return []
    try:
        files = _source_files(tree)
        if any(_uses_thread(f) for f in files):
            return []
        for file in files:
            found = _hand_thread(file)
            if found is not None:
                line, call, named = found
                source = f"{file}:{line}"
                return [Diagnostic(INFO, "threads-available", tree["path"],
                                   f"{display_source(source, find_root(file))} draws a {call} in a file that names "
                                   f"{named}: aicad has modelled threads (aicad help threads, "
                                   f"aicad://reference/threads): thread.metric(\"{named}\"), Thread(t, length)"
                                   f".on(face), Holes(hole.tapped(t)), threads_mate(screw.thread, nut.tapped)",
                                   source=source)]
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    return []


def _uses_thread(file: str) -> bool:
    """Whether `file` uses aicad's threads: imports `aicad.thread` (or `thread`, `Thread`, `threads_mate` from
    aicad), or calls `hole.tapped`; False when it does not parse."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in ast.walk(module):
        if isinstance(node, ast.Import) and any(a.name.startswith("aicad.thread") for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (
                node.module.startswith("aicad.thread")
                or (node.module == "aicad" and any(a.name in ("thread", "Thread", "threads_mate") for a in node.names))):
            return True
        if (isinstance(node, ast.Attribute) and node.attr == "tapped" and isinstance(node.value, ast.Name)
                and node.value.id == "hole"):
            return True
    return False


def _hand_thread(file: str) -> tuple[int, str, str] | None:
    """`(line, "Loft" or "Sketch.path", designation)` when `file` draws a Loft or a path and its prose names a
    thread designation of M5 or larger (or Tr) and the word thread; else None."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None
    calls = []
    for node in ast.walk(module):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id == "Loft":
                calls.append((node.lineno, "Loft"))
            elif (isinstance(f, ast.Attribute) and f.attr == "path" and isinstance(f.value, ast.Name)
                  and f.value.id == "Sketch"):
                calls.append((node.lineno, "Sketch.path"))
    if not calls:
        return None
    prose = " ".join(text for _, _, text in _text_segments(file))
    if "thread" not in prose.lower():
        return None
    for m in DESIGNATION.finditer(prose):
        name, d = m.group(1), m.group(2)
        if d is None or float(d) >= 5:
            line, call = min(calls)
            return line, call, name
    return None
```

  (`ast`, `re` and `Path` are already imported in `_build.py`; check, and add any that is not.) `_guided` adds `result.diagnostics += _thread_hints(result.tree)` after the gear hint. `diagnostics.ADVISORY` gains `"threads-available"`, and its comment the hint's sentence; main spec §4.2 a line in `gears-available`'s form.

- [ ] **Step 6: The skills.** designing-for-fdm `SKILL.md`, the Gears section gains three bullets (after "Print flat"):

```markdown
- **Helical gears** run quieter: up to 30deg helix on FDM, 45deg as a herringbone (no axial thrust); a pair has opposite hands (`aicad help gears`).
- **A worm** (`mech.WormPair`): module 1mm or more, printed on its end (allow its flanks' overhang); its wheel is a plain helical gear, point contact: grease it. Self-locking is never guaranteed.
- **A rack** prints on its side; a rack longer than the bed prints in `segments=` cut at tooth spaces.
```

and a new section after it:

```markdown
## Threads

- **Model them, never by hand:** `Thread(thread.metric("M10"), length).on(face)` for a screw, `Holes(hole.tapped(M10))` for a nut, and `threads_mate(screw.thread, nut.tapped)` to prove they mate (`aicad help threads`).
- **Clearance** is `[fits] thread`, 0.2mm a side by default: raise it if a printed pair binds.
- **Size:** M6 and up print reliably; M5 warns; below M5 use a heat-set insert or a pilot (`hole.insert`, `hole.pilot`).
- **Print the axis vertical**; a 60deg thread's flanks are 30deg off the bed: allow that overhang on the thread.
```

  `resources/numbers.md` gains rows (each cited or typical): `| printed thread clearance | 0.2mm a side ([fits] thread); 0.1 to 0.2mm the range | the G2a research (helical_and_threads.md §5, §7: the measured window); BOSL2's $slop |`, `| smallest printed thread | M5 (M6 and up reliable) | https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ ; https://jlc3dp.com/help/article/3D-Printing-Design-Guideline |`, `| helical gear's helix angle | up to 30deg, 45deg as a herringbone, typical | aicad's rule (the G2a research: JLC3DP's 25deg and 20 to 30deg are blog claims) |`, `| worm lead angle | 3deg or more printed axis-vertical, typical | aicad's rule (G2a) |`, `| worm module | 1mm or more | https://wormgear.studio/ |`, and their URLs in its sources list. `resources/sounds-like.md` gains `| "the screw won't go in", "the thread binds", "the nut is too tight" | [fits] thread too small for this printer: raise it; threads_mate shows the window |` and `| "the worm slips back", "the slide runs back on its own" | a worm is never sure to self-lock: a brake, or fewer starts and a smaller lead angle |`.

  fitting-parts `SKILL.md`: the Decide-first table gains the row `| a screw into a printed thread, M6 and up | a modelled thread, [fits] thread a side | `Holes(hole.tapped(thread.metric("M8")))`, and `threads_mate` against the screw's `Thread` |`; Known limits (:107) becomes "- A machined thread is cosmetic unless `hole.tapped(..., modelled=True)`; its tolerance class is named, not checked (`aicad help threads`)." machining-parts `resources/decisions.md` (:117): "aicad has no threads: `Holes(hole.tapped(M4))` cuts..." becomes "A machined tapped hole stays cosmetic: `Holes(hole.tapped(M4))` cuts the tap drill (d − P, 3.3mm) and names the thread (M4x0.7) in its spec (`hole.tapped(M4, modelled=True)` models it, class 6H, when a render needs it); name it on the port...". Each SKILL.md stays at 130 lines or fewer.

- [ ] **Step 7: `examples/slide`.** `examples/slide/project.toml`: `[project]` `process = "fdm"`, `material = "petg"`; `.gitignore`: `out/` and `.aicad/` on two lines. `examples/slide/parts/slide.py`:

```python
"""A motorised linear slide's drive and clamp, printed in PETG (G2a): a NEMA 17's worm turns a 30-tooth wheel 30:1,
a 24-tooth pinion on the wheel's shaft drives a rack, and an M10 thumb screw in a printed nut clamps it. One `travel`
parameter places every member through the train (`aicad build parts/slide.py -o travel=20mm`), and the checks prove
the drive meshes and turns over its motion and the clamp's threads mate (aicad help gears, aicad help threads).

Intake (assumed: this is an example): a 30:1 worm drive from a NEMA 17's 5mm D-shaft, a rack travelling 40mm each
way of its middle, an M10 printed clamp; PETG on a 0.4mm nozzle, light hand loads (no torque rating). The motor, the
housing and the rail carry nothing this example shows and are left out.
Options: the module 1.5mm (1mm is the FDM floor); one start, 30:1 (6.1deg lead angle: possibly self-locking, never
guaranteed); a plain helical wheel (point contact, as printed worm drives use); a 24-tooth pinion (113mm of rack per
wheel turn).
Printing: the wheel and the pinion flat; the rack on its side; the worm on its end (its flanks overhang: allowed);
the thumb screw knob down and the nut on a face, their threads vertical."""
from aicad import (Assembly, Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, deg, hole, mm, no_interference,
                   thread, threads_mate)
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, a 29.5mm, lead angle 6.12deg
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113mm of rack per pinion turn
M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)  # ISO 4032: 16mm across flats, 8.4mm thick
WIDTH = 8*mm
RACK_LENGTH = 120*mm
D_SHAFT = Sketch.d_shape(5.2*mm, 4.7*mm)  # the motor's 5mm D-shaft, 4.5mm across its flat, + 0.2mm


class ThumbScrew(Part):
    """An M10 thumb screw: a 30mm knob, 15mm of thread on its top."""

    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    """A printed M10 nut: ISO 4032's hex, tapped through."""

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Slide(Assembly):
    travel: Length = 0*mm  # the rack's travel from its middle: -40 to 40mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm, bore=D_SHAFT)
        self.wheel = mech.WormWheel(DRIVE, WIDTH, bore=8.4*mm)
        self.pinion = mech.SpurGear(PINION, WIDTH, bore=8.4*mm)
        self.rack = mech.Rack(PINION, RACK_LENGTH, 10*mm)
        train = self.train()
        poses = train.poses(train.input_for(self.rack, self.travel - RACK_LENGTH / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")
        self.screw = ThumbScrew().at(-40*mm, 40*mm, -2*mm)
        self.nut = Nut().at(-40*mm, 40*mm, 8*mm)

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)],
                          same_shaft=[(self.wheel, self.pinion, 6*mm)])

    def checks(self):
        yield from DRIVE.checks()
        yield from RACK.checks()
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, self.train())
        yield threads_mate(self.screw.thread, self.nut.tapped)
        yield no_interference(self.wheel, self.pinion)
        yield no_interference(self.worm, self.pinion)
        yield no_interference(self.worm, self.rack)
        yield no_interference(self.wheel, self.rack)


__main_part__ = Slide
```

  The README's examples list gains `examples/slide/` (the drive and clamp); its Gears section a paragraph and snippet on a worm pair, a rack and a train (from `gears_text`'s lines), and a new "Threads" section: `thread.metric`, `Thread`, `hole.tapped` on FDM, `threads_mate`, `[fits] thread`, pointing to `aicad help threads`.

- [ ] **Step 8: The listed edits to existing tests.** `tests/test_m2c_examples.py`, because the spec adds `examples/slide` (§4):
  - `:31` `PROJECTS = ["enclosure", "bookshelf", "knob", "gearbox", "slide"]` (so `test_each_project_tests_clean` builds it);
  - `:78` the set gains `"slide"` (its comment: `# G2a Task 10: the slide`).

- [ ] **Step 9: Run the tests:** `uv run pytest tests/threads/test_discovery.py tests/mech/test_discovery.py tests/test_m2c_examples.py tests/test_skills.py tests/test_mcp.py tests/test_cli.py tests/test_meta.py tests/test_guides.py -q`. Expected: all pass. If the example's checks disagree with a number in its docstring, fix the docstring, never the check.

- [ ] **Step 10: Commit:**

```bash
git add src/aicad/thread/ src/aicad/kits/mech/help.py src/aicad/cli.py src/aicad/mcp_server.py src/aicad/_build.py \
  src/aicad/diagnostics.py src/aicad/skills/ examples/slide/ README.md docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/threads/test_discovery.py tests/mech/test_discovery.py tests/test_m2c_examples.py
git commit -m "G2a Task 10: discovery: aicad help gears (helical, worm, rack, train) and help threads, the skills, threads-available, examples/slide

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 11: The after-probe, the comparison and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/g2-probe-after/BRIEF.md`, `docs/superpowers/practice/g2-probe-after/project/` (the session's work), `docs/superpowers/practice/g2-probe-after/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the G2a spec (`docs/superpowers/specs/2026-10-09-aicad-g2a-helices-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (the G2 row :907 split into a G2a row, done, and a G2b row), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (a G2a row after L1's at :1257; "**Milestone G2a: done**" and "**Milestone G2a carry-overs:**" after L1's carry-overs at :1539-1544; the G1 carry-over "G2, Gears II" at :1493 and M6a's "modelled threads come after G2" at :1526 pointed to G2a and G2b).

- [ ] **Step 1: The brief.** Write `BRIEF.md`: the first probe's brief (`docs/superpowers/practice/g2-probe/BRIEF.md`) word for word, with its working directory changed to `docs/superpowers/practice/g2-probe-after/project/`. Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"` only (the probe added its own `[fdm] build_volume`), and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (model sonnet, as the first probe), with only the brief and the checkout at the G2a head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it, as the first probe's was saved). Keep its tool-call count, its commands and its build times (cold, warm, a new `travel`-style parameter value) for the report. If it ends without a slide that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's 13 stuck points (`docs/superpowers/practice/g2-probe/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands);
  - the new stuck points;
  - spec §7 criterion 4, item by item: any gear, rack or thread maths written by hand (a lead, a centre distance, a lead angle, a twist, a rack outline, a thread profile, a phase or a sign computed in its code); whether mesh and travel are proved with checks (`meshes`, `turns`, `threads_mate`) rather than CLI measuring; the tool calls against about 125; the cold build against 94s;
  - the first probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Close.**
  - The G2a spec: `**Status:** done (<date>, branch g2)` and an `## Outcome` section: each §7 criterion with its test or evidence (the table below), the after-probe's result, the decisions made while building (from the task reports and this plan's Decisions), and the carry-overs (what the probe and the review left).
  - The roadmap: the G2 row becomes two rows: `| **G2a** Helices: threads, worms, helical gears and racks | **done (<date>).** Shipped: Extrude(twist=), HelicalSweep (OCCT-043: clipped, volume-guarded, per-turn retry), aicad.thread (ISO metric and Tr specs, [fits] thread, Thread, modelled hole.tapped, threads_mate), helical and herringbone GearSpec, WormPair/Worm/WormWheel, RackSpec/Rack, generalised meshes/turns, Train, aicad help threads, examples/slide | the **worm-driven slide** again: <calls> tool calls against about 125, no hand gear or thread maths | G1 | M | G2 probe |` and `| **G2b** Gears III: bevel gears, GT2 and timing pulleys | bevel gears and pulleys with belts (research done: bevel_and_pulleys.md), shared with M7b | a printed right-angle drive and a belt axis | G2a | M | split from G2 (2026-10-09) |`; M6a's row's "Later: modelled threads (after G2)" now reads "modelled threads: G2a".
  - Main spec §10: a row after L1's, `| **G2a Helices** | `docs/superpowers/specs/2026-10-09-aicad-g2a-helices-design.md`: `Extrude(twist=)` and `HelicalSweep` in the core (OCCT-043 clipped and guarded); `aicad.thread` (`thread.metric`, `thread.trapezoidal`, `[fits] thread`, `Thread`, modelled `hole.tapped`, `threads_mate`); helical and herringbone gears, the worm pair, racks, `Train` and the generalised `meshes`/`turns` in `aicad.kits.mech`; `aicad help threads`; `examples/slide` | an agent builds a printed worm-driven slide with no gear, rack or thread maths and proves it over its motion. **Done** (<date>; "Milestone G2a: done", below) |`; a "**Milestone G2a: done**" paragraph after L1's carry-overs, in L1's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone G2a carry-overs:**".
- [ ] **Step 5: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes, longer by this milestone's helical tests); expect all to pass. Sweep any stray python processes of your own afterwards (`pgrep -fl python`).
- [ ] **Step 6: Commit:**

```bash
git add docs/superpowers/practice/g2-probe-after/ docs/superpowers/specs/2026-10-09-aicad-g2a-helices-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G2a close: the probe after (report against the first probe), spec outcome, roadmap (G2a done, G2b) and Milestone G2a: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

## Success criteria → their tests or evidence

| Spec §7 | Where |
|---|---|
| 1. ISO 68-1 M10: d2 9.026, D1 8.376 | Task 3 `tests/threads/test_spec.py::test_m10_is_iso_68_1` |
| 1. The worm pair at m 1.5, z1 1, z2 30, d1 14: γ 6.12deg, a 29.5 | Task 7 `tests/mech/test_worm.py::test_khks_formulas` |
| 1. A helical pair's centre distance and transverse angle (20deg/20deg → 21.17deg) | Task 6 `tests/mech/test_helical.py::test_the_transverse_quantities`, `::test_a_helical_pairs_centre_distance_uses_the_transverse_module` (47.888mm) |
| 1. The rack's travel π·m·z | Task 8 `tests/mech/test_rack.py::test_travel_per_turn_is_pi_m_z` |
| 1. `[fits] thread` clearance applied once on FDM | Task 3 `test_on_fdm_the_clearance_is_applied_once_per_side`; Task 4 `tests/threads/test_tapped.py::test_a_printed_nut_is_bored_grooved_and_countersunk` (bore D1 + 0.4mm, no `[fits] hole`) |
| 2. `Extrude(twist=)` and `HelicalSweep` exact: flanks within 0.005mm of the analytic helicoid | Task 1 `tests/helix/test_twist.py::test_the_flanks_are_the_section_turned_uniformly`; Task 2 `tests/helix/test_helical_sweep.py::test_the_flank_is_the_analytic_helicoid` (planning: 4.9e-5mm and 2.1e-5mm) |
| 2. An M10x30 thread through a cylinder correct at 24 seam phases; the guard fires on a forced failure | Task 2 `test_every_seam_phase_gives_the_same_solid` (24 phases, 30mm), `test_a_forced_failure_retries_per_turn`, `test_a_failure_after_the_retry_is_feature_failed_naming_the_guard` |
| 2. A 20-turn thread builds in under 2s | Task 4 `tests/threads/test_thread.py::test_twenty_turns_build_in_under_2s` (planning: fuse 1.28s) |
| 3. The M10 screw and nut mate with a window ≥ 20deg at 0.2mm, and fail at 0 | Task 5 `tests/threads/test_mate.py::test_the_m10_pair_mates_at_0_2mm`, `::test_at_zero_clearance_there_is_no_window` |
| 3. The worm pair and the rack pair pass `meshes` and `turns` over their period | Task 7 `test_a_built_pair_meshes`; Task 8 `test_a_built_rack_pair_meshes`; Task 9 `tests/mech/test_train.py::test_the_worm_pair_turns_over_one_lead`, `::test_the_rack_pair_turns_over_one_pitch` |
| 3. A wrong-hand helical pair is refused | Task 6 `test_a_mismatched_pair_is_refused_with_the_fix` |
| 4. The after-probe | Task 11 `g2-probe-after/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1.1 `Extrude(twist=)` (exact helicoids by MakePipeShell with an auxiliary helix, Extrude's roles, twist 0 today's, above 360deg refused, gears and herringbones): Task 1; helical gears and herringbones use it in Task 6.
  - §1.2 `HelicalSweep` (the half-plane profile, `.on(face)`, add and cut, `flank`/`ends`, the 0.01mm clip, the 1% volume guard and solid count, the per-turn retry, `feature-failed` naming the guard): Task 2; its kit uses: Tasks 4 and 7.
  - §2.1 `ThreadSpec` (metric and Tr, ISO 68-1 numbers, ISO 262 pitches, sources, `[fits] thread` 0.2mm, the M5 floor and warning, `profile(external, process, profile)`): Task 3.
  - §2.2 `Thread` (core, tooth, `bevel`, faces), modelled `hole.tapped` (the bore at D1 + clearance, the `HelicalSweep` cut, `modelled=True` on any process, cosmetic otherwise), `thread.nut_hex` (ISO 4032 M10 16/8.4): Tasks 3 and 4.
  - §2.3 `threads_mate` (coaxial 0.05mm and the same thread, engagement 0.8·d typical, 36 phases and a 20deg window, the failure naming the worst overlap and the clearance to add, the phase searched): Task 5.
  - §3.1 helical and herringbone gears (normal module, transverse quantities, `twist = width·tanβ/r_pitch`, herringbone halves, `Mesh` equal module and helix, opposite hands, transverse centre distance, the fix named; FDM 30deg/45deg): Task 6.
  - §3.2 the worm pair (axial module, the formulas, the wheel's helix and hand, self-locking bands and "never guaranteed", non-throated wheel, `Worm`, `WormWheel`, FDM module and 3deg lead angle): Task 7; `pose_wheel` and the crossed axes: Task 7 (Decision 21).
  - §3.3 the rack (profile, `pitch` port, helical shear, the pinion at m·z/2 + shift, exact `pose_b`, `travel_per_turn`, `rack-longer-than-bed`, `segments=`): Task 8.
  - §3.4 generalised `meshes` and `turns` (any Mesh and WormPair, rigid transforms, the default period), `Train` (`poses`, `ratio`, `turns(self, train)`): Tasks 7 to 9.
  - §4 discovery (help gears sections with built snippets, help threads, the two skills, `examples/slide`, `threads-available`): Task 10.
  - §5 codes: `bad-gear` new messages (Tasks 6 to 9), `bad-thread` (Task 3), `gear-interference` from the generalised `turns` (Task 9), `threads-interfere` (Task 5), `feature-failed` from the guard (Task 2); and `printed-thread-small` (Task 4) and `threads-available` (Task 10), which the spec's behaviour needs.
  - §6 out of scope: nothing here builds bevels, pulleys, a throated wheel, callouts, UNF/BSP/NPT, springs or augers as kit parts, ratings, or a parameter sweep (Train covers gear motion).
  - §7: the table above; §7.4 by Task 11.
- **Placeholders.** Code, messages, signatures and test values are given. What only a run can tell is named with its rule: the worm pair's and the rack's phase signs (Tasks 7 and 8 say what to check and to record a correction), the flank-gap formula for a worm against its measured gap (Task 7), `MakePipeShell`'s `FirstShape`/`LastShape` as the solid's own faces (Task 1, with the fallback), the after-probe (Task 11).
- **Type consistency.** The same in every task: `Extrude(..., twist=)`, `.twist`; `helix_wire`, `straight_wire`, `meridian`, `profile_area`, `axial_range(..., span=)`, `pappus`, `swept_tool(..., flank=, ends=, index=)`, `join(..., expected=)`, `_combine(body, tool, feature, cut, expected, vt)`, `_check`, `MARGIN`, `VOLUME_TOL`; `ops.fuse/cut(..., sound=)`; `HelicalSweep` (`span_u`, `span_v`, `SinglePlacement`); `ThreadSpec` (`family`, `d`, `name`, `label`, `half_width`, `form`, `profile`, `clearance`), `ThreadForm` (`crest_r`, `root_r`, `clearance`, `points`, `tolerance`, `warning`, `sketch`, `v_span`, `swept`), `metric`, `trapezoidal`, `thread_of`, `nut_hex`, `NutHex`, `ThreadError`, `FOOT`, `FLOOR_D`, `note_profile_reads`; `Profile.thread_clearance`, `thread_clearance_for`; `Thread` (`spec`, `length`, `bevel`); `threads.form_for`, `add_tooth`, `bevel`, `tapped_threads`, `PRINTED_THREAD_SMALL`; `HoleSpec.thread_spec`, `.modelled`, `Resolved.thread`; `ThreadsMate`, `threads_mate`, `measure_threads_mate`, `PHASES`, `WINDOW`; `GearSpec(helix_angle=, hand=, herringbone=)`, `_t()`, `helical`, `transverse_module`, `transverse_pressure_angle`, `base_helix_angle`, `twist()`; `WormSpec`, `WormPair` (`worm`, `wheel`, `pose_wheel`, `worm_frame`, `self_locking`, `flank_gap`), `Worm`, `WormWheel`; `RackSpec` (`of`, `half_width`, `shear`, `outline`, `sketch`, `cuts`), `Rack`, `RackPiece`, `Mesh.rack`, `travel_per_turn`, `travel`; `Spin`, `_motion_trsf(node, motion, unit)`, `turns(first, second, mesh=None, ...)`, `_relation`, `Train` (`links`, `shafts`, `input`, `members`, `factors`, `modules`, `period`, `ratio`, `per_turn`, `motion`, `input_for`, `poses`); `threads_text`, `THREADS_URI`, `_thread_hints`; codes `bad-thread`, `threads-interfere`, `printed-thread-small`, `threads-available`.
