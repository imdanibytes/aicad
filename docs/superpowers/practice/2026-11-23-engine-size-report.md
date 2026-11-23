# The engine: size report

**Date:** 2026-11-23. **Branch:** `claude/project-thread-bncgdg`. **Spec:** `specs/2026-11-22-aicad-engine-design.md`. This report covers §1's "Measured by" and step 6 of §5.

`examples/engine` is a 1.6 litre inline-4 (78.5 x 82mm, 1,587cc), built by hand to the router's depth. All figures below are from this 4-CPU cloud box unless noted.

## Code

| | |
|---|---|
| Python files | 107 (plus `project.toml`, 41 lines) |
| Lines of Python | 6,734 |
| Part classes | 76 (`Part` and its subclasses: `mech.Pulley`, `mech.Camshaft`, `mech.CoilSpring`, `Valve` and others), plus one `Tool` |
| Assembly classes | 16 (15 `Assembly` subclasses, the two valve sets sharing one base) |

Lines by folder:

| folder | files | lines |
|---|---|---|
| `model/block` | 7 | 533 |
| `model/crank` | 8 | 340 |
| `model/pistons` | 7 | 189 |
| `model/rods` | 5 | 143 |
| `model/head` | 9 | 719 |
| `model/valvetrain` | 14 | 454 |
| `model/timing` | 5 | 325 |
| `model/lubrication` | 9 | 763 |
| `model/cooling` | 5 | 393 |
| `model/intake` | 8 | 643 |
| `model/exhaust` | 7 | 325 |
| `model/ignition` | 5 | 226 |
| `model/top` | 6 | 278 |
| `model/*.py` (shared dims and frames; the checks: bottom end, top end, belt, oil, coolant, breathing, sparks) | 11 | 1,210 |
| `parts/engine.py` | 1 | 193 |

## Model

| | |
|---|---|
| Leaf part instances | 464, plus 4 tools (the chambers' volumes) |
| Made | 84 instances: 24 cast, 38 turned, 16 CNC, 4 sheet, 2 cut |
| Bought | 380 instances, 128 of them fasteners (`Screw`, `Nut`, `Washer`, `Stud`) |
| Unique bought rows | 68 by designation: 51 parts, 17 fastener sizes |
| Unique made classes | 38 |
| Tree | 468 nodes below the root: 16 assembly classes, 86 part classes |

## Checks

`aicad build parts/engine.py --timeout 0` passes **183 of 183** checks. It also has 791 diagnostics:
- 255 warnings and errors, each allowed with a reason: 145 `parts-overlap` (threads drawn at their major diameter, squeezed seals) and 108 making lints (cast, CNC, cut, sheet, hole edge);
- 536 infos.

| Kind | Checks | What |
|---|---|---|
| geometry | 10 | displacement, stroke, deck stack, crowns at TDC, compression ratio, plug ends and gaps, injector sprays |
| motion | 27 | the 720deg cycle sweep, valve to piston and valve to valve, electrodes over the cycle, the belt (`belt_ok`, ratio, mesh, tension), cam accelerations |
| fits | 28 | main and big-end oil clearance and crush, end float, `fits_ok` (105 fits) |
| strength | 36 | bearing specific load and film, rod buckling, gudgeon pin, cap, head and manifold bolt clamp and stress, plug thread strip, cam contact stress |
| springs | 4 | float margin and coil bind, intake and exhaust |
| fasteners | 34 | `screw_fits` engagement, studs past their nuts |
| fluids | 44 | oil, coolant, intake and exhaust circuits sealed and apart (`passages_ok`); every O-ring and gasket gland; the oil pump's flow |
| making | lints, not checks | 108 allowed findings; the fab pack (below) |

Key numbers:

| | |
|---|---|
| Displacement | 1,587.5cc (4 strokes solved at 82.000mm) |
| Compression ratio | 10.52:1 (396.9 + 41.68) / 41.68cc |
| Deck stack | 41 + 131 + 26 + 0.3 = 198.3mm; crowns 0.30mm under the deck at TDC |
| Closest pair over the cycle | `pistons[2].piston` to `head.gasket`, 0.83mm at crank 180deg |
| Valve to piston | intake 2.43mm at 366deg; exhaust 3.08mm at 174deg |
| Valve to valve in the overlap | 9.08mm at 22deg |
| Plug electrode to valve | 4.57mm at 178deg |
| Main bearings | 0.026 to 0.047mm clearance, 35.7MPa, film 2.56µm at the least clearance |
| Big ends | 0.022 to 0.041mm clearance, 47.5MPa, film 1.99µm |
| Crank end float | 0.08 to 0.21mm |
| Rod buckling | 138.4kN, safety 4.09 at 7MPa peak |
| Gudgeon pin | 436MPa bending (limit 442), 103MPa shear |
| Valve springs | float margin 1.23x intake, 1.32x exhaust; at full lift, 27.5 / 28.0mm against 26.0mm (solid 25.5 + 0.5) |
| Cam belt | HTD 8M, 137 teeth (1,096mm), 21T to 42T (1:2); 10 teeth in mesh on the crank; slack span 309N at idle and 233N at the redline |
| Oil pump | 13.94cc a turn: 6.7L/min at idle, 77L/min at the redline |
| Head bolts | 10 x M10 10.9, 63.9kN on each fire ring against 52.8kN needed |

## Build

| | |
|---|---|
| Full build (warm geometry, every check cold) | 22m46s (1,366s) |
| The combined 720deg sweep (`turns(cycle)`: crank, 4 rods, 4 pistons, both cam drives) | 1,133s, clear at 25 steps; 55,797 pairs: 49,138 proved apart at once (planar), 3,194 by their boxes, 3,025 bisected |
| Next slowest | `oil` 186s (the shared chambers' `passages_ok`), `belt_ok` 103s |
| Cold build | not re-measured. Before #62 (fail fast), with a sweep failing early, it was 75m |
| Fab export, to its refusal | 99m12s wall, 171m CPU: the build plus every assembly's deferred `build_order` |

## The fab pack

**It is refused.** `aicad export parts/engine.py --format fab` stops with `export-blocked`: 6 failing `build_order` checks.

- **The engine's own `build_order` (#48, the named limit).** No order frees 44 of the engine's 49 top-level children. The tree is grouped by motion and checks, not by build: the caps and lower shells are in `block`, the rod caps are in `rods`, the valves and springs are their own children, the cam caps are in `head`, and the pulleys and covers are both in `timing`. No `order=` or `step_note` can help. See `engine-issues-fab.md` F1 for the blockers, and the regrouping that would fix it.
- **Five sub-assemblies' own build orders:**
  - Top and Cooling are now fixed: their seals and drop-in parts ride their hosts.
  - Intake: two manifold bolts sit under the runners. This is a model fault.
  - Lubrication: aicad failed to measure it (fixed generically, 9f9f90fb); it then fails on two pump housing bolts under the housing's ledge (a model fault) and the outer rotor between the housing and plate.
  - Crank: the pump's inner rotor can't leave the crank's flats. This is a model fault.
- `ValveSprings`' build order ran past 25 minutes and was stopped.

**What was produced instead**, in `examples/engine/out/` (not committed: `out/` is ignored):
- `fab-by-subassembly/<Name>/`: complete fab packs for the 11 sub-assemblies whose build order verifies:
  - Block, Head, PistonSet, RodSet, Timing, Cooling, Exhaust, Ignition, Top, IntakeValveSet, ExhaustValveSet;
  - each with its BOM, made-part STEPs, hole tables, `cam.md`, castings, drawings (with the assembly sheet), a verified `build-order.md`, `explode-iso.png` and `GAPS.md`.
- `drawings/`: the engine's made parts P01 to P28, drawn by `aicad drawing`, which stops at the head casting (F2).

Their `GAPS.md` lists 73 gaps, all named:

| Gaps | What | Named limit |
|---|---|---|
| 26 | bought parts with no `bought_source`: valve gear, seats and guides, seals, the thermostat, the impeller, the filler cap. The catalogue has no row for them, and these sessions' web access was blocked, so none was invented | the catalogue's gaps, #59 |
| 22 | holes in the B-rep that no `Holes` feature lists: cored cylinder bores (block), cored ports (head), runners (exhaust manifold) | model: cores are not `Holes`; the pack asks for them as features |
| 9 | machined faces that are not planes, read as cast to size (bores, glands) | aicad's casting pattern only grows planes |
| 9 | drawing: undimensioned features (the exhaust manifold's swept runners and drafts; the rod's split) | sweeps and drafts have no automatic dimensions |
| 2 | stock length not in the spec (exhaust studs, tensioner spring) | as the fab help says |
| 1 | head casting: drawing refused, its marks outgrow A2 at 1:50 | F2, new |

There is no engine-level BOM, `build-order.md` or exploded view: `render --explode` of the engine needs build orders, so it is "not exploded".

## What aicad gained (`git log --oneline master..HEAD -- src/`)

| Commit | Capability |
|---|---|
| 6ab0dc9a, a4f5f60e | `mech.PlainBearing`: shells and thrust washers, oil clearance by ISO 286, crush, specific load, the short-bearing film (Ocvirk), end float |
| 08dc2836 | `mech.LinkSlide`: a prismatic joint in `mech.Linkage` (slider-cranks) |
| 222a6155 | `mech.LinkPin(bolt=)` may be a part inside link a (a bearing shell) |
| 94028daa, de417142 | cams: lift curves, camshafts, followers and cam drives, with float, coil bind and contact-stress checks |
| 02185c9f | HTD 8M toothed belts, sprockets and rollers (`profile="HTD 8M"`), sourced |
| e65ff72c | `thread.unified`: ASME B1.1 UNF, 1/4-28 to 1-12 |
| 7e4b023c | cam drives timed to a linkage: one combined sweep of the cycle with both cam drives (#53, #63) |
| 9f9f90fb | a screw driven into a tap of a bare thread is its clearance hole's catalog screw (the build order failed to measure before) |
| cebb0c9c | `plain_bearing`'s imports at the top (the lazy-import ceiling) |

The diff from master: `src/` 24 files, +2,695 lines; `tests/` 16 files, +2,191 lines; `examples/engine` 109 files, +6,787 lines.

## The GitHub issues it raised (#32 to #66, all open)

| # | Title |
|---|---|
| 32 | Selective assembly (graded parts) is not modelled: plain bearing clearance bands unreachable with ISO 286 classes |
| 33 | Plain bearings: no geometric check that shells sit in their bore; no housing tang notch; no thermal growth in crush |
| 34 | Linkage slides: statics (stands), slide-driven linkages and pin-only helpers |
| 35 | affected_tests.py picks ~82% of the suite for any change to a kit's `__init__.py` |
| 36 | An AttributeError in a sub-assembly's build() surfaces as a wrong duplicate-name error |
| 37 | Screw catalogue stops at M10 with no fine pitches; hole.clearance takes catalogue screws only |
| 38 | A bought bolt in its tapped hole is a parts-overlap warning; screw_fits doesn't claim the pair |
| 39 | ISO 286 table has no IT1-IT4; Part.fit can't take explicit deviations |
| 40 | mech.fits_ok pairs a journal with its BearingShell and refuses it |
| 41 | No forging process |
| 42 | cnc-tap-depth reads a tap through a thin flange into air as blind |
| 43 | Machining lints don't run on a casting's machined() faces |
| 44 | mech.Linkage needs its links to be direct children of one assembly |
| 45 | checks() can't easily read measured geometry (a bore's diameter, a cavity's volume) |
| 46 | BearingShellSpec's oil hole is at the crown only; nothing checks it meets its housing's feed |
| 47 | Fillet along siamese cylinders' valleys fails (OCCT); fillets on cored edges aren't cored |
| 48 | build_order takes sub-assemblies whole, so no order exists for an engine's bottom end (fab pack blocked) |
| 49 | build_order asks for a hex key for hex-head bolts |
| 50 | aicad build and the fab export run different check sets |
| 51 | render: --animate can't combine with --section (a mechanism inside a housing can't be animated) |
| 52 | Cams: springs don't compress in sweeps/animations; timed cam+linkage sweep is a special case |
| 53 | Cam drives: turns_ok takes one drive with its linkage; a drive with nested followers can't be a motion port |
| 54 | ISO 286 lacks d/e/s/u shaft classes; PlainBearing can't take a bare housing bore (no shells) |
| 55 | Allows are too coarse on big castings: can't scope to one hole or one feature pair |
| 56 | Small: boss fillets fail on slivers, section on an axis drops a cut face, check() lacks fix=/note= |
| 57 | passages_ok costs ~15 min per circuit on an engine, two calls don't share chambers, and a failure gives no trail to the leak |
| 58 | Belts: automotive rules, a pivoting (eccentric) tensioner, scoped allows; parts turned at a ratio |
| 59 | Catalogue gaps: socket-head cap screw part, ISO 4014 M6 over 60mm, DIN 3760 seals over 30mm, PlainBearing side flow |
| 60 | Merged faces defeat allows and Draft; no deep-draw sheet process; inline datums and multi-frame patterns |
| 61 | Shape styles from optimisation: least material that still meets the part's checks by a factor |
| 62 | A full engine build takes 75 min: sweeps cost 37 min even when they fail at the first pose |
| 63 | Sweeps: other drives' followers frozen at the build pose, belts held still on driven sprockets, no pre-sweep clearance listing |
| 64 | Threaded-in parts and seals: spark plugs, studs, flat and cord gaskets, O-ring tangent to groove floor leaks |
| 65 | Cast lints have no parting surface for swept runners; grouped findings can't be scoped by allow(on=) |
| 66 | Small: class-level param overrides ignored, passing sweeps don't print their closest pair, CLI --timeout 600 too short |

The fab step's own findings (F1 to F5) are in `/mnt/project-files/engine/issues/engine-issues-fab.md` and are not yet filed.

## Against the router

| | engine | router (`examples/router/parts/router.py`) |
|---|---|---|
| Python files / lines | 107 / 6,734 | 17 / 4,298 |
| Part classes / assembly classes | 76 / 16 | 70 / 5 |
| Leaf part instances | 464 | 198 |
| Made / bought instances | 84 / 380 (128 fasteners as parts) | 37 / 161 (its screws are holes' catalogue rows, not parts) |
| Unique bought rows | 68 | 34 |
| Checks | 183 (fluids 44, strength 36, fasteners 34, fits 28, motion 27, geometry 10, springs 4) | 1,170 (most are per-screw reach and per-pair clearances) |
| Build | 22m46s (sweep 1,133s) | 268s partly cached (`tip_ok` 364s and `turns` 272s of check time) |
| Fab pack | refused (#48), 11 sub-assembly packs | exports |

The engine has 2.3 times the router's parts and 1.6 times its lines. It has a sixth of the router's check count, because each engine check reads a whole circuit or a whole sweep where the router's checks are per screw and per pair. Its build is 5 times as long.

## Close

The engine took four build steps and a fab step over two days:
- nine generic capabilities;
- 35 GitHub issues;
- about 6,700 lines of model, every check reading the model.

Two things still cost the most.
- **Time per run.** One build is 23 minutes, mostly the 720deg sweep. One fab export is 99 minutes, mostly the deferred build orders. Each fix to the sweep or the tree costs a run of that size.
- **The fab pack.** aicad takes a sub-assembly whole (#48), so a tree grouped for motion and checks can't also be the tree the engine is built in. Either the engine is regrouped in build order, with ports for the cam followers, or `build_order` learns to open a sub-assembly. Until then, the engine's fab pack exists only per sub-assembly.
