# A1: machines from sub-assemblies — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a machine be built from repeated sub-assemblies and checked as a whole: part and motion ports export a sub-assembly's parts and motions; every check that named only direct children (`no_interference`, `gap`, `screw_fits`, `threads_mate`, `turns`, `belt_ok`, `drives`, `sag`, `lifts`, `reach`, `holds`) takes an export at any depth, keyed by its path below the checking part and moved in its own assembly's axes; `holds()` passes load through a sliding joint (a rod in a slide bore, an LM8UU on its rod); `reach()` stands a footed machine on a desk; `examples/plotter` is the first whole machine; the help, skill and README teach "build once, place many".

**Architecture:** The front end (pure) adds two port kinds to `Part.port()`, "part" and "motion", re-exported a level at a time through the existing `via` forwarding; `core.part.export_gap` says which exports are missing. The kernel finds a unit by its path below the checking node (`kernel/units.py`: `rel`, `resolve`, `units`, `frame_of`, and a flat `view` for the structure kernel); a motion's `Shift` carries the assembly whose axes it is in (`Shift.frame`, always its part's assembly), and `_motion_trsf` applies that assembly's placement. Sweeps and reach measure the leaf parts below the checking node; the mechanism checks (`drives`, `sag`, `lifts`, `belt_ok`'s rules but its frame) are measured in the sub-assembly that holds their motion and reported at the checking part; `holds` and `belt_ok`'s frame rule read the checking node through its flat view. The sliding joint is a bond across a rod's axis (force, and moment with joints rigid) found between coaxial cylinders a slide fit apart, or a linear bearing and its rod; the desk is a slab under the lowest `Foot`.

**Tech Stack:** Python 3.14, build123d 0.13 / OCP 8.0.1 (kernel only: `BRepPrimAPI_MakeBox` for the desk; everything else exists), numpy (the frame solver), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-11-aicad-a1-subassemblies-design.md` (approved 2026-10-11; binding). The probe: `docs/superpowers/practice/plotter-probe-after2/project/REPORT.md` and its project (`parts/plotter.py`, `lib/axis.py`: the hand-written `BeltAxis` builder and `Place`). Model for style: `docs/superpowers/plans/2026-10-11-aicad-e1-frame-strength.md`; the E1 constraints file `.superpowers/sdd/e1-constraints.md`.

## Measured while planning (2026-10-11, OCCT 8.0.1, `uv run python tools/quiet.py`)

Scratch scripts and a prototype checkout in the planner's scratchpad, not kept. The code of Tasks 1 to 9 and 11 ran together in that checkout: each task's new tests passed there, and so did these existing files, with the pin edits each task lists: `tests/kernel/` (all), `tests/core/` (all), `tests/mech/` (all), `tests/structure/` (all), `tests/reach/` (all), `tests/holes/` (all), `tests/layout/` (all), `tests/threads/` (all), `tests/addressing/` (all), `tests/test_errors.py`, `tests/test_meta.py`, `tests/test_tree.py`, `tests/test_plotter_axis.py`, `tests/test_m2c_examples.py`, `tests/test_skills.py`, `tests/test_verdicts.py`, `tests/test_e1_discovery.py`, `tests/test_g2b_discovery.py`, `tests/test_d1_discovery.py`, `tests/test_gap_check.py`, `tests/test_build.py`, `tests/test_cache.py`. Task 10's twin fixture and test ran there too; the example itself (Task 10's Part B) was not built.

1. **Flat against nested, on the probe's own plotter.** The E1 after-probe's model (two belt axes mapped into one assembly by its hand-written `Place`, 141 checks) against the same parts as two sub-assemblies of one class each (`NPenAxis`, `NBedAxis` from `NBeltAxis`), the bed's placed `turn=90*deg`, every part a check names reached through the axis' exports (`tests/fixtures/plotter_probe2`, Task 10):
   - **All 141 checks identical** in status, code, warning, measured value and location (to 1e-6mm), all passing. The rectangle (`turns(x.carriage, y.carriage)`) names the same closest pair, "x.belt and x.motor, 2.8622mm".
   - **Cold build:** flat 39.9 to 40.7s, nested 41.5 to 42.4s (+4 to 5%: the paths and the flat view). Per span: sweeps 34.8s flat, 36.5s nested; `check.distance` 8149 calls flat, 8108 nested.
   - **A collision** (the pen axis 12mm lower, only the rectangle declared): both fail at "x.carriage at -105mm, y.carriage at -43.2734mm", the pen against the deck, at the same location (-100, -3.3166, 61.0)mm; 45.0s flat, 44.8s nested (whole builds).
2. **Units are the leaves.** The first try kept a wholly still sub-assembly as one unit (as `no_interference` reads a child assembly): verdicts matched, but the single-axis sweep named its closest pair "x.pen and y" (the whole bed axis) and swept 216 pairs where the flat model swept 386. With every sub-assembly replaced by its own parts (Decision 6), the pair counts match the flat model's exactly (364 of 386 skipped, 288 of 324) and the time with them.
3. **A motion's axes are its part's assembly's.** The first try framed a motion only when it came through a motion port. `belt_ok`'s frame rule, measured from the plotter, then moved Y's tensioner (a `Slide` declared in the axis and never exported) along the plotter's x instead of the turned axis' x: "the tensioner's range takes up only 4.61e-05mm". Taking every motion's direction in its own part's assembly's axes (Decision 4) fixed it, and changes nothing for a motion of direct children.
4. **The structure kernel through a flat view.** `holds`, the connection graph, the loads and the frame model read `node.children` and `part.name` in about 20 places. Handing them a flat view of the checking node (its units keyed by path, each named so; Decision 9) made `holds` on both of the probe's belt loops, and both `belt_ok` frame rules, read exactly as flat. `frame_of` must reach the evaluated tree behind a view (`Built.whole`): without it the rule failed "x's motion is used from n_plotter, which does not hold it".
5. **The sliding joint** (a 240mm PETG base, two end blocks screwed to it, two 8mm rods (front pressed in the left block, the rest in slide bores), a PETG carriage in slide bores, or on two LM8UU in press pockets; `holds(carriage, rods, left, right, base, loads="weight", supports=Support(base.sole, "fixed"))`):
   - before: "the path is not connected"; after: passes, "6 parts, 2 joints, 5 sliding joints, 1 cases", the weight reaching each end block's two screws into the base (6.04N pull-out on the left pair in the slide-bore variant, 6.46N with LM8UU), 0.5 to 0.7s per check;
   - the LM8UU variant's carriage–rod joints read 0.66N against THK's 265N dynamic load rating; a 1200N push fails it;
   - a printed bore reads against its bearing, PETG's 65.94MPa on 8 x 40mm / SF 4.
6. **The desk** (a plywood board on four Bumpons, a tower screwed up into it from below): blocked, "by the desk under the feet", in 0.2s; `desk=False` passes and says so; no feet, no desk. `examples/plotter_axis` screws its board up from below in exactly this way (the probe's stuck point 4: "aicad's own example ... passed reach with the machine on feet"): its two base `reach` checks fail with the desk and pass at the bench (Decision 12). The probe's plotter, every screw from above, still passes all 141 checks with the desk.
7. **Existing tests that change** (each listed in its task, with its reason): the refusals' wording and a grandchild's name by path (`tests/kernel/test_checks.py` two, `tests/test_build.py` two, `tests/kernel/test_rigid_sweep.py` one, `tests/holes/test_screw_fits.py` one, `tests/reach/test_reach.py` two, `tests/core/test_joint.py` two), and the sliding fit that now joins (`tests/structure/test_supports.py` one). Nothing else changed in the files above (5923 tests ran there; these 11 are the only edits).
8. **Test times** (cold): `tests/core/test_exports.py` 0.7s; `tests/kernel/test_units.py` 0.8s; `tests/kernel/test_a1_fits.py` 9.5s; `tests/mech/test_a1_turns.py` 5.2s; `tests/mech/test_a1_sizing.py` 1.2s; `tests/reach/test_a1_reach.py` 1.0s; `tests/structure/test_a1_holds.py` 1.0s; `tests/structure/test_a1_sliding.py` 3.8s; `tests/reach/test_a1_desk.py` 0.8s; `tests/test_a1_twin.py` 126s (four builds of the probe's plotter); the recipe's `TwoAxes` 3.4s.
9. **No OpenCascade misbehaviour found while planning** (next free ID: OCCT-049).

## Decisions made while planning

Where the spec is open, or conflicts with the code or with what was measured, this plan decides. Each keeps the spec's principles: strict encapsulation (a parent names only what a child exports), one motion declared once, and build once, place many.

*Exports (Task 1)*

1. **Exports are ports of two new kinds.** `self.port(name, part)` (a child part or part pattern) is a part port; `self.port(name, motion)` (a `mech.Slide`, `Swing`, `Follower` or `Train` whose parts are all this assembly's own children) is a motion port. A part port may share its name with the child it exports, `self.port("carriage", self.carriage)`: they name one thing; any other clash stays `duplicate-name`. A `mech.Belt` is a part, exported by a part port.
2. **A re-export forwards a direct child's export,** one level at a time, through the existing `via`: `self.port("pen", self.head.pen)` finds `head`'s part port for that part; `self.port("lift", self.head.lift)` its motion port for that motion (or `self.head.<port>` directly, as any port is forwarded). `core.part.port_origin(port)` follows `via` down; `export_target(port)` is what an export stands for (the part, the motion).
3. **`self.x.carriage` stays the part itself** (a Python attribute), so a check receives a part, not a port; the export rule is enforced where a check finds the part (`kernel.units.resolve`, `mech`'s `_children`). A part below one of the checking part's direct children may be named only when every level up to that child exports it (`core.part.export_gap`); a refusal lists every export missing at once: `machine.gantry.head.frame is inside gantry.head, which does not export it: add self.port("frame", self.frame) in Head.build(), and self.port("frame", self.head.frame) in Gantry.build() (aicad help addressing)`. A part port reached by a name of its own (`self.x.pen` where `pen` is not `x`'s child) is a `Port`: `check_part` unwraps it, and `Port.__getattr__` delegates to what it exports (`self.x.pen.bore`, `self.x.travel.to(105*mm)`).
4. **Exports are for checks only:** no `face=`, `hardware=` or `load=` (`bad-port`); `joint()` refuses one (`bad-joint`: "an export for checks with no frame of its own"); an export is never `unused-port`.
5. **A motion's parts are its own assembly's children,** as `Slide`'s docstring already says, now enforced with a clear message: at `port()` (`bad-port`: "a motion port exports a motion of this assembly's own children") and at `turns` (`encapsulation`: "x.car is inside x, which does not export this motion: add self.port("travel", <the slide>) in Quiet.build() and use self.x.travel"). `mech`'s motions gain a mixin, `Exported` (`motion_kind`, `frame`, `ported_parts()`).

*The kernel (Tasks 2, 4)*

6. **Paths, not names.** `kernel.units.rel(node, part)` is a part's path below the checking node (`x.carriage`, `rods[0]`); a sweep's moves, its re-solved belts, a follower's lift and reach's bodies are keyed by it. A direct child's path is its name, so every existing check reads as before. **Units are the leaf parts** below the checking node: a sub-assembly is replaced by its own parts, recursively (`mech.checks._units` on parts, `kernel.units.units` on placed nodes), `Tool`s left out (Measured 2). `no_interference(self.x, self.base)` still reads a child assembly whole, as the spec says.
7. **A motion's direction is in its part's assembly's axes,** always (Measured 3): `Exported.frame` is `self.part.owner` (a `Train`'s, its input's); `Shift` gains `frame` (not compared: a `Shift` equals another of the same vector); `kernel.units.frame_of(node, motion)` is that assembly's placed node, and `_motion_trsf` conjugates a `Shift` by its placement. For a motion of the checking part's own children the frame is the checking part: unchanged. A part moved by two motions of different frames gets a `Composed` motion (`combine`, `mech.checks._moves_at`); of one frame, the shifts summed as before. No framed copies of a motion are made.
8. **Names below a direct child read as paths** (`checks.short_name`): `_run_part` sets the checking part (`checks._CHECKING`) while it declares and measures its checks, and a part below one of its direct children is named by its path from there: `turns(x.carriage, y.carriage)`, "x.belt re-solved at every step", "at x.car at 86mm, y.car at 137mm". A direct child is named as before.

*The checks (Tasks 3, 5, 6, 7)*

9. **The mechanism checks are measured where their mechanism is.** `drives`, `sag`, `lifts` and `belt_ok`'s rules (but the frame rule) read one sub-assembly's motor, rods, servo or belt, its supports and its axes: they are measured in the assembly holding the part they name (`kernel.measure._home`, after `_child` checks the export) and reported at the checking part (`_reported`: its path, its location in the checking part's frame). The tests compare each with the same check declared inside the sub-assembly: identical.
10. **`holds` and `belt_ok`'s frame rule read a flat view** (Measured 4): `kernel.units.view(node)` is the checking node with its units as children, keyed by path; `Built` gains `unit` (its name in a view) and `whole` (the evaluated node behind a view). The structure kernel's `part.name` reads become `uname(b)`, its `child_of` walks up to a unit (`unit_of`), and the joints recorded inside sub-assemblies join units (`connections._assemblies`). `holds`' path parts and its `Support` targets are checked for export first (`_child`). `belt_ok`'s frame rule is measured on the view, since its loop may close through a base the checking part holds and a `holds` declared there.

*The sliding joint (Task 8)*

11. **What a sliding joint is.** Between a rod and a bore whose radii differ by more than `TOUCH` (0.1mm, a press fit) and at most `SLIDE` (0.5mm): a `hole.bore(..., fit="slide")` (0.2mm a side on FDM), or any printed slide bore; and between a `LinearBearing` and the `Rod` it rides (its bore touches the rod, read as sliding, not a press fit). Each is a `connections.Slid(a, b, point, axis, length, d, bearing, spec)`, in `Link.slides` (a list: two bearings on one rod are two joints, so they hold its moment as a couple). It holds force across the axis in both bounds, and moment about the two cross axes with the joints rigid (rows 1, 2 and 4, 5 of its frame); never along the axis or about it.
12. **A bearing off the path.** An LM8UU has no stiffness data, so it is never a path member: a linear bearing pressed in one path part and riding a rod on the path joins those two by a sliding joint at its middle, along the rod (`structure._through_bearings`).
13. **Rated.** An LM8UU against THK's 265N dynamic load rating (`drive_data.LM8UU_DYNAMIC`, maker); another linear bearing warns `capacity-unknown` (aicad.parts has no rating for it); a rod in a printed bore by its bearing, the weaker printed side's σ_c over d x length / SF, as E1's contacts bear. Each reading goes in the record. The summary counts them ("5 sliding joints"); a mechanism's diagnosis lists them.
14. **Along the rod.** A sliding joint holds nothing along its rod, so the drive's pull along the rods is the belt's: `holds(..., loads=<the belt>)` carries the drive's reaction from the motor's and the idler's mounts to the base (the spec's "the drive's reaction now reach[es] the end blocks and the base", across the rods through the sliding joints, along them through the belt loop). A drive's peak case on a carriage that rides only sliding joints is a free motion along the rods, named as any mechanism is; the help says to check the carriage's path under `loads="weight"` and the loop under its belt. The old "a sliding fit passes no load yet" message (`structure._sliding`, `connections.slides`) goes.

*The desk (Task 9)*

15. **The desk is the plane under the lowest `Foot`** below the checking node (its units): a slab 500mm round the machine and 500mm deep under that plane (assumed: past any key's or screwdriver's length), in the world's -z (the built root's gravity). A spec "`Support(…, "feet")`" names `Foot` parts too, so the feet are what the desk reads. `reach(..., desk=False)` leaves it out, naming the check "reach(...) at the bench" and its pass "... at the bench (desk=False: the desk under the feet left out)". A blocked screw: "is blocked by the desk under the feet: ... reaches below the plane the machine stands on; fix: drive it from above, or at the bench before the machine stands (reach(..., desk=False))" (`tool-blocked`).
16. **`examples/plotter_axis` screws its board up from below at the bench:** its two base `reach` checks take `desk=False`, with a comment (Measured 6).

*The example, discovery, codes (Tasks 10, 11)*

17. **The flat-twin test is on the probe's plotter, not on `examples/plotter`** (spec §7 changed): the probe's flat model already exists, written by an agent, and its nested twin is what this plan measured (Measured 1); a flat twin of the new example would be a second hand-written model kept in step with it forever. `tests/fixtures/plotter_probe2` holds both, and the collision variant. The example is checked by building clean and passing each kind of check (`tests/test_plotter.py`).
18. **`examples/plotter` is an A6 plotter** (a 105 x 148mm drawing area), so its printed base splits into four tiles on a 220mm bed (spec §7: "a printed base split with fdm.split"); its axes are the probe's parts (Measured 1: they pass), re-sized.
19. **Help:** a "Sub-assemblies" section in `aicad help addressing`, not a new topic: every encapsulation refusal already ends "(aicad help addressing)", so the agent reading one lands on it (spec §7 lets the plan choose). Its snippets are built by `tests/addressing/test_help.py`.
20. **The skill:** `building-mechanisms` has 12 Check items (the cap), so its `stroke` item gains the export; a recipe "Two axes from one sub-assembly" goes in `resources/decisions.md` (built by `tests/skills/test_a1_recipes.py`); its Resources point to `examples/plotter`.
21. **No new codes.** `encapsulation`, `bad-port`, `bad-joint`, `tool-blocked` and `capacity-unknown` exist and say it.

## File structure

- **Pure, modified:**
  - `src/aicad/core/part.py`: `Port.__getattr__`; `_KIND_NOUN` + "part", "motion"; `port_origin`, `export_target`, `_exports`, `export_gap`, `export_hint`; `Part.port()` dispatching to `Part._export`; `_port_kind`'s message; `_joint_end` refusing an export (Task 1).
  - `src/aicad/checks.py`: `check_part` unwraps a part port (Task 1); `_CHECKING`, `short_name`, `Shift.frame`, `combine` per frame (Task 2); `Reach.desk` and its name (Task 9).
  - `src/aicad/kits/mech/slide.py`, `swing.py`, `train.py`: the `Exported` mixin (Task 1); `Slide.shift` gives its frame (Task 2).
  - `src/aicad/kits/mech/checks.py`: `motion_of`, `exported_motion`, `_units`, `_still`, `_moving_belts`, `_belt_pairs`, `_children`, `_grid_turns`, `_moves_at`, `_grid_step`, `_spin`, belt links (Task 4).
  - `src/aicad/kits/mech/belt_checks.py`, `sizing.py`: unwrap exports (Task 5).
  - `src/aicad/access.py`: `reach(desk=)` (Task 9).
- **Kernel, new:** `src/aicad/kernel/units.py`: `rel`, `resolve`, `frame_of`, `units` (Task 2); `uname`, `view`, `unit_of`, `_VIEWS` (Task 7).
- **Kernel, modified:**
  - `src/aicad/kernel/lint.py`: `_unused_ports` skips exports (Task 1).
  - `src/aicad/kernel/measure.py`: `_child`/`_unit_of` by `resolve`; `_run_part` sets `_CHECKING`; `_motion_trsf` by frame (Task 2); `_reachable` for gap (Task 3); paths in sweeps, bands, followers, hints (Task 4); `_home`, `_reported` (Task 5); `holds` and the frame rule on the view, `_VIEWS` (Task 7).
  - `src/aicad/kernel/hole_checks.py`, `thread_checks.py`: through exports (Task 3).
  - `src/aicad/kernel/belts.py`: moves by path, `belt_direction` by frame (Task 4).
  - `src/aicad/kernel/belt_checks.py`, `sizing.py`: by path and frame (Task 5).
  - `src/aicad/kernel/access.py`: units, paths, ports through exports (Task 6); the desk (Task 9).
  - `src/aicad/kernel/evaluate.py`: `Built.unit`, `Built.whole` (Task 7).
  - `src/aicad/kernel/connections.py`, `members.py`, `loads.py`, `structure.py`: the flat view (Task 7); `connections.py`, `loads.py`, `frame_model.py`, `structure.py`: the sliding joint (Task 8).
- **Examples:** `examples/plotter_axis/parts/axis.py` (Task 9); `examples/plotter/` (Task 10).
- **Help, skills, README (Task 11):** `src/aicad/help_pages.py`, `src/aicad/cli.py` (the help topic's words), `src/aicad/skills/building-mechanisms/SKILL.md`, `resources/decisions.md`, `resources/sounds-like.md`, `README.md`; `src/aicad/structure/help.py` (Task 8).
- **Tests, new:** `tests/core/test_exports.py` (1); `tests/kernel/test_units.py` (2); `tests/kernel/test_a1_fits.py` (3); `tests/mech/test_a1_turns.py` (4); `tests/mech/test_a1_sizing.py` (5); `tests/reach/test_a1_reach.py` (6); `tests/structure/test_a1_holds.py` (7); `tests/structure/test_a1_sliding.py` (8); `tests/reach/test_a1_desk.py` (9); `tests/fixtures/plotter_probe2/`, `tests/test_a1_twin.py`, `tests/test_plotter.py` (10); `tests/skills/test_a1_recipes.py`, `tests/test_a1_discovery.py` (11).
- **Tests, edited:** listed in each task, with the reason.
- **Docs:** the A1 spec's Outcome, the roadmap, main spec §10 (Task 12); `docs/superpowers/occt-issues.md` only if OCCT-049 is found.

## Global Constraints

From the spec (verbatim):

- "**Encapsulation stays strict.** A parent still uses only a child's ports and params (main spec principle 2). A sub-assembly that wants its insides checked from above says so by **exporting** them as ports. Checks never reach into undeclared internals; the refusal names the export to add."
- "**One motion, declared once.** A sub-assembly declares its `Slide`, `Swing` or `Belt` and exports it. The parent sweeps the exported motion: alone, with others (`turns(self, [self.x.travel, self.y.travel])`), or as a pose (`at=self.x.travel.to(...)`). The kernel moves the exported motion's parts inside their sub-assembly, in the root's frame."
- "**Build once, place many.** A sub-assembly class placed twice, turned or mirrored, behaves exactly like two flat copies. Tests compare the two layouts."
- Out of scope (spec §8): flexible sub-assemblies with their own degrees of freedom solved by the parent (mates); exporting features or faces for building (cuts across levels stay `encapsulation`); kinematic option comparison; a parametric `mech.BeltAxis` kit; tee-nuts, a bought bore in `screw_fits`, modal/racking checks, cables.
- Success criteria (spec §9) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Encapsulation in the code.** No check reads an unexported grandchild that the user named: a part, a port, a feature (`Holes`, a `Thread`) or a motion named in a check is resolved with `kernel.units.resolve(..., named=True)` (or, in the pure layer, `mech.checks._children`), which refuses it naming the export to add. Only the units a declaration vouches for (a sweep's moving and still parts, reach's obstacles, a flat view's units) are read without the export rule (`named=False`, `units`): the geometry a parent may read, as `no_interference` reads a child assembly.
- **Purity.** `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure` and `aicad.parts` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`). All geometry is the kernel's (`src/aicad/kernel/`).
- **Sourced or labelled.** Every number a check uses is a `Sourced` value or a `Factor` on a `Source` (kind `maker`, `public`, `standard` or `typical`), with its URL; an assumed value's note begins "assumed:", a design choice's "design choice:"; a check's message or its record (`inputs`) names the source of every value it rests on. This milestone's numbers: `TOUCH` 0.1mm and `SLIDE` 0.5mm (E1's, `kernel.connections`), THK's 265N (`parts.drive_data.LM8UU_DYNAMIC`), PETG's σ_c and the safety factors (E1's `structure.data`), the desk's 500mm (assumed, in `kernel.access`, labelled in its comment and the help).
- **Messages name the fix.** Every refusal names the export to add and where (`add self.port("frame", self.frame) in Head.build()`); every failure and warning says what to change ("drive it from above, or at the bench before the machine stands (reach(..., desk=False))", "a larger bearing, or two farther apart", "a longer bore, or a linear bearing").
- **One formatter.** Forces print through `aicad.core.units.force_text` (in the kernel `_n(newtons)`), every other quantity in a record through `record_text`; stresses `f"{sigma:.3g}MPa"`. No new rounding helper.
- **Quantities.** Lengths are `Quantity` in `mm`, forces `N`; internals compute in floats (N, mm, MPa). Tests compare Quantities through their values with a tolerance (`assert q.value == pytest.approx(x)`), or two results' `str(measured)`, never `==` on computed Quantities.
- **Old behaviour** is unchanged except where the spec changes it. A direct child's path is its name, so every existing check of direct children reads as before. Every edit to an existing test is listed in its task with its reason; no other existing test may change.
  - Pin edits that a task makes because it adds an entry to a registry or a set (the examples' list, the help's words, the API's areas) are pre-ratified when the task lists them.
  - **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors.** Every refusal is an `AicadError` with a code, at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`): the one `raise AttributeError` this milestone adds (`Port.__getattr__`) carries `# builtin-ok:` with its reason.
- **Interfaces.** The CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added (the tree's port `kind` gains "part" and "motion").
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: **OCCT-049**), with its Index row, in the same commit as its guard. Binding quirks are not misbehaviour: `Bnd_Box.Get()` does not convert in OCP, so use `CornerMin()`/`CornerMax()`.
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q`, naming each test file explicitly: no globs, no braces, no directories.
  - **Check the command's file list before running it.** In G2b a zsh glob that matched nothing emptied a pytest file list twice and started the full suite.
  - **No full-suite run inside a task**: the controller runs the only one, in Task 12, about 25 minutes. A task runs its own new test files plus the existing ones its "Files" list names.
  - Keep new tests fast: share built parts through module-scoped fixtures (`@pytest.fixture(scope="module")`). Build the probe's twin fixture once per test file.
  - Never run two suites at once. Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `a1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 12), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `Port.__getattr__` (a part or motion port delegates to what it exports); `port_origin(port) -> Port`; `export_target(value) -> object`; `_exports(container, target) -> bool`; `export_gap(top, target) -> list[(Part, str)]`; `export_hint(missing) -> str`; `Part._export(name, ref, face, hardware, load, source) -> Port`; port kinds `"part"`, `"motion"` | `aicad.core.part` | 1 |
| `Exported` (`motion_kind`, `frame` -> `self.part.owner`, `ported_parts()`); `Train.moving`, `Train.part` | `aicad.kits.mech.slide`, `.swing`, `.train` | 1 |
| `check_part` unwraps a part port | `aicad.checks` | 1 |
| `rel(node, part) -> str`; `resolve(node, part, decl, *, named=True) -> Built`; `frame_of(node, motion) -> Built`; `units(node) -> dict[str, Built]`; `_not_below(node, part) -> str` | `aicad.kernel.units` | 2 |
| `_CHECKING` (ContextVar); `short_name` by path; `Shift(vector, frame=None)`; `combine` per frame | `aicad.checks` | 2 |
| `_child(node, part, decl)` (by `resolve`), `_unit_of(node, part, decl)`, `_run_part_checks`, `_motion_trsf` by `frame_of` | `aicad.kernel.measure` | 2 |
| `_reachable(node, part, decl) -> bool` | `aicad.kernel.measure` | 3 |
| `motion_of(value, what, source)`, `exported_motion(assembly, motion) -> bool`, `_units(assembly) -> tuple`, `_still(assembly, moving, rides)`, `_moving_belts(assembly, moving)`, `_belt_pairs(assembly, belts, rides)` (over `_units`), `_children(..., motion=None)`, `_spin(..., frame=None)` | `aicad.kits.mech.checks` | 4 |
| `_both_move(node, x, y, moving, bands)`, `_refines(node, x, y, turning)`, `_Bands._signature(self, belt, moves)` | `aicad.kernel.measure` | 4 |
| `_home(node, part, decl) -> Built`, `_reported(node, result) -> CheckResult` | `aicad.kernel.measure` | 5 |
| `_name(unit)` by `short_name`; `_units_of` (= `kernel.units.units`) | `aicad.kernel.access` | 6 |
| `Built.unit: str | None`, `Built.whole: Built | None`; `uname(b) -> str`, `view(node) -> Built`, `unit_of(node, part) -> str | None`, `_VIEWS`; `connections._assemblies(node)` | `aicad.kernel.evaluate`, `aicad.kernel.units`, `aicad.kernel.connections` | 7 |
| `Slid(a, b, point, axis, length, d, bearing="", spec="")`, `Link.slides: list`, `sliding(a, b) -> list[Slid]`, `_rides(a, b)`, `_slid(a, b, touch) -> Slid`; `structure._through_bearings(g, path, links)`, `structure._slide_rating(...)`; bond kind `"slide"` | `aicad.kernel.connections`, `aicad.kernel.structure`, `aicad.kernel.frame_model` | 8 |
| `reach(..., desk=True)`, `Reach.desk`; `DESK`, `DESK_FIX`, `BENCH`, `_desk(node) -> list` | `aicad.access`, `aicad.checks`, `aicad.kernel.access` | 9 |

---
### Task 1: Part and motion ports (model: sonnet)

**Files:**
- Modify: `src/aicad/core/part.py` (`Port.__getattr__`; `_KIND_NOUN`; new module functions `port_origin`, `export_target`, `_exports`, `export_gap`, `export_hint` after `_KIND_NOUN`; `Part.port()`; new method `Part._export` before `_port_kind`; `_port_kind`'s refusal; `_joint_end`).
- Modify: `src/aicad/checks.py` (`check_part`).
- Modify: `src/aicad/kits/mech/slide.py` (the `Exported` mixin; `class Slide(Exported)`), `src/aicad/kits/mech/swing.py` (`Swing(Exported)`, `Follower(Exported)`), `src/aicad/kits/mech/train.py` (`Train(Exported)`, `Train.moving`, `Train.part`).
- Modify: `src/aicad/kernel/lint.py` (`_unused_ports`: one condition).
- Create: `tests/core/test_exports.py`.
- Edit (pins, A1: a port on a child part is now an export, and the refusal names what a port takes): `tests/core/test_joint.py` (`test_port_of_a_box_feature_is_bad_port`'s message; `test_port_of_a_part_is_bad_port` becomes `test_port_of_a_part_not_below_is_bad_port`).
- Run also: `tests/core/test_joint.py`, `tests/core/test_assembly.py`, `tests/test_tree.py`, `tests/test_errors.py`, `tests/test_meta.py`, `tests/mech/test_slide.py`, `tests/mech/test_swing.py`, `tests/mech/test_train.py`.

**Interfaces:**
- *Consumes:* `Port(owner, name, ref, via, hardware, kind, face, load, own_load)`; `Part._ports`, `Part._owner`, `Part._name`, `Part._pattern`; `PartPattern.owner/.name/.instances`; `help_pages.ADDRESSING`.
- *Produces:* the Task 1 rows of "Names used in every task". A part port has `kind == "part"` and `ref` the part (or pattern); a motion port `kind == "motion"` and `ref` the motion; a re-export has `via` the child's export and the same `ref`. `export_gap(top, target)` is `[]` when `target` is `top`'s own child or exported all the way.

Decisions 1 to 5 hold the why.

- [ ] **Step 1: Write the failing tests.** `tests/core/test_exports.py`:

```python
"""Exports (A1 spec §2, §9.1): a part port and a motion port, each re-exported a level at a time; what an export
stands for; the refusals, each naming the port to add."""
import pytest

from aicad import Assembly, Box, Part, build, joint, mm
from aicad.checks import check_part
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, export_gap, export_hint, export_target, port_origin
from aicad.kits import mech
from aicad.profile import Profile


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)


class Head(Assembly):
    """A pen on a lift, and a frame it does not export."""

    def build(self):
        self.pen = Block()
        self.frame = Block().at(0 * mm, 30 * mm, 0 * mm)
        self.lift = mech.Slide(self.pen, along="+z", range=(0 * mm, 5 * mm))
        self.port("pen", self.pen)
        self.port("lift", self.lift)


class Gantry(Assembly):
    """Re-exports its head's pen and lift a level up."""

    def build(self):
        self.head = Head().at(0 * mm, 0 * mm, 20 * mm)
        self.port("pen", self.head.pen)
        self.port("lift", self.head.lift)


class Machine(Assembly):
    def build(self):
        self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm)


def _machine() -> Machine:
    return Machine().record()


def test_a_part_port_exports_a_child_under_its_own_name():
    head = Head().record()
    port = head.ports["pen"]
    assert port.kind == "part" and export_target(port) is head.pen
    assert head.pen is head.__dict__["pen"]  # self.head.pen is still the part itself


def test_a_part_port_re_exported_a_level_up_stands_for_the_part():
    m = _machine()
    pen = m.gantry.pen  # the gantry has no child "pen": its port
    assert pen.kind == "part" and pen.via is m.gantry.head.ports["pen"]
    assert export_target(pen) is m.gantry.head.pen and port_origin(pen) is m.gantry.head.ports["pen"]
    assert pen.top is m.gantry.head.pen.top  # what the part has, through its export
    assert check_part(pen, "x", None) is m.gantry.head.pen


def test_a_motion_port_re_exported_a_level_up_stands_for_the_motion():
    m = _machine()
    lift = m.gantry.ports["lift"]
    assert lift.kind == "motion" and export_target(lift) is m.gantry.head.lift
    moved = m.gantry.lift.to(2 * mm)  # the motion's own .to(), through its export
    assert moved.label == "pen at 2mm" and [u for u, _ in moved.moves] == [m.gantry.head.pen]


def test_an_unexported_grandchild_names_every_export_missing():
    m = _machine()
    missing = export_gap(m, m.gantry.head.frame)
    assert [(level.path, call) for level, call in missing] == [
        ("machine.gantry.head", 'self.port("frame", self.frame)'),
        ("machine.gantry", 'self.port("frame", self.head.frame)')]
    assert export_hint(missing) == ('add self.port("frame", self.frame) in Head.build(), and '
                                    'self.port("frame", self.head.frame) in Gantry.build()')
    assert export_gap(m, m.gantry.head.pen) == []  # exported all the way
    assert export_gap(m.gantry, m.gantry.head) == []  # a direct child


def test_re_exporting_an_unexported_part_is_refused_naming_the_port():
    class Leaky(Assembly):
        def build(self):
            self.head = Head()
            self.port("frame", self.head.frame)

    with pytest.raises(EncapsulationError) as err:
        Leaky().record()
    assert 'add self.port("frame", self.frame) in Head.build()' in err.value.message
    assert err.value.message.endswith("(aicad help addressing)")


def test_a_motion_port_of_another_assemblys_parts_is_refused():
    class Reaching(Assembly):
        def build(self):
            self.head = Head()
            self.slide = mech.Slide(self.head.frame, along="+x", range=(0 * mm, 5 * mm))
            self.port("slide", self.slide)

    with pytest.raises(ModelError) as err:
        Reaching().record()
    assert err.value.code == "bad-port" and "a motion of this assembly's own children" in err.value.message


def test_an_export_takes_no_face_hardware_or_load():
    class Loaded(Assembly):
        def build(self):
            self.pen = Block()
            self.port("pen", self.pen, load="down")

    with pytest.raises(ModelError) as err:
        Loaded().record()
    assert err.value.code == "bad-port" and "for the parent's checks only" in err.value.message


def test_a_part_port_shares_a_name_with_its_own_child_only():
    class Clash(Assembly):
        def build(self):
            self.pen = Block()
            self.other = Block()
            self.port("pen", self.other)

    with pytest.raises(DuplicateNameError):
        Clash().record()


def test_a_part_not_below_is_refused():
    class Stray(Assembly):
        def build(self):
            self.port("mount", Block())

    with pytest.raises(ModelError) as err:
        Stray().record()
    assert err.value.code == "bad-port" and "which is not below stray" in err.value.message


def test_joint_refuses_an_export():
    class Joined(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.cap = Block()
            joint(self.gantry.pen, self.cap.top)

    with pytest.raises(ModelError) as err:
        Joined().record()
    assert err.value.code == "bad-joint" and "is a part port, an export for checks" in err.value.message


def test_an_export_is_never_an_unused_port():
    result = build(Machine(), Profile(process="fdm", material="petg"))
    assert not [d for d in result.diagnostics if d.code == "unused-port" and d.path.endswith((".pen", ".lift"))]
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/core/test_exports.py -q`
Expected: FAIL: `ImportError: cannot import name 'export_gap' from 'aicad.core.part'`.

- [ ] **Step 3: The ports.** In `src/aicad/core/part.py`, `class Port`: after `__str__`, add

```python
    def __getattr__(self, name: str):
        # A1: an export stands for what it exports: a part port's part (`self.x.pen.bore`), a motion port's motion
        # (`self.x.travel.to(105*mm)`). Only reached for a missing attribute.
        if name.startswith("_") or self.__dict__.get("kind") not in ("part", "motion"):
            raise AttributeError(name)  # builtin-ok: the attribute protocol (copy, pickle, hasattr) expects it
        return getattr(export_target(self), name)
```

Replace `_KIND_NOUN` and add the export helpers after it:

```python
# How a joint message names a kind of joint end (spec §3.6).
_KIND_NOUN = {"pattern": "a hole pattern", "face": "a face", "datum": "a datum", "frame": "a frame",
              "part": "a part port", "motion": "a motion port"}


def port_origin(port: Port) -> Port:
    """The port a forwarded port re-exposes, followed down to the one declared on its own part (A1)."""
    while port.via is not None:
        port = port.via
    return port


def export_target(value: object) -> object:
    """What an export stands for (A1 spec §2): a part port's part or part pattern, a motion port's motion (its
    direction stays in its own assembly's axes: `mech`'s `Exported.frame`); anything else as it is."""
    if not isinstance(value, Port) or value.kind not in ("part", "motion"):
        return value
    return port_origin(value).ref


def _exports(container: "Part", target: object) -> bool:
    """Whether a part port of `container` exports `target` (a part, a part pattern, or one of an exported
    pattern's instances)."""
    for port in container._ports.values():
        if port.kind != "part":
            continue
        ref = port_origin(port).ref
        if ref is target or (isinstance(ref, PartPattern) and target in ref.instances):
            return True
    return False


def export_gap(top: "Part", target: object) -> list[tuple["Part", str]]:
    """The exports missing for `top` to name `target`, a part (a part pattern, a pattern's instance) below one of
    `top`'s direct children (A1 spec §2): `[(the part that should export it, the port() call to add there), ...]`
    from the part holding it up to that child, empty when it is exported all the way (or is `top`'s own child).
    Each level exports one step: the part holding it names it (`self.port("pen", self.pen)`), each level above
    forwards its child's export (`self.port("pen", self.head.pen)`)."""
    chain = []
    owner = target.owner if isinstance(target, PartPattern) else target._owner
    while owner is not None and owner is not top:
        chain.append(owner)
        owner = owner._owner
    if owner is None:
        return []
    name = target.name if isinstance(target, PartPattern) else target._name
    if isinstance(target, Part) and target._pattern is not None:  # an instance: its pattern is what is exported
        name = target._pattern[0].name
    missing, below = [], name
    for level in chain:  # from the holder up to top's direct child
        if not _exports(level, target):
            missing.append((level, f'self.port("{name}", self.{below})'))
        below = f"{level._name}.{below}"
    return missing


def export_hint(missing: list) -> str:
    """`export_gap`'s calls in words: `add self.port("pen", self.pen) in Head.build(), and self.port("pen",
    self.head.pen) in Gantry.build()`."""
    return "add " + ", and ".join(f"{call} in {type(level).__name__}.build()" for level, call in missing)
```

In `Part.port()`, after the `clash = (...)` lines and before `if clash is not None or name in self._param_specs:`, add

```python
        if clash is not None and clash is ref:  # A1: a part exported under its own name names one thing
            clash = None
```

and before `if isinstance(ref, Port):` add

```python
        if isinstance(ref, (Part, PartPattern)) or hasattr(type(ref), "motion_kind"):  # A1: an export
            return self._export(name, ref, face, hardware, load, source)
```

Add to `port()`'s docstring, after its first sentence: "A child part or part pattern is a part port, and a `mech` motion of this assembly's own children a motion port (A1: exports for the parent's checks, re-exported a level up as `self.port("pen", self.head.pen)`)."

Add the method before `_port_kind`:

```python
    def _export(self, name: str, ref: object, face, hardware, load, source: str | None) -> Port:
        """`self.port(name, part)` or `self.port(name, motion)` (A1 spec §2): a part port exports a child part or
        part pattern (or re-exports a direct child's export: `self.head.pen`) for the parent's checks; a motion
        port a `mech.Slide`, `Swing`, `Follower` or `Train` whose parts are this assembly's own children (or
        re-exports a direct child's motion port). Exports are for checks only: no face=, hardware= or load=."""
        path = f"{self.path}.{name}"
        for what, given in (("face", face), ("hardware", hardware), ("load", load)):
            if given is not None:
                raise ModelError(f"{what}= is for a face, datum, frame or hole-pattern port; a part or motion port "
                                 f"exports it for the parent's checks only", path=path, code="bad-port", source=source)
        motion = not isinstance(ref, (Part, PartPattern))
        if motion:
            parts = tuple(ref.ported_parts())
            if all(p._owner is self for p in parts):
                self._ports[name] = Port(self, name, ref, kind="motion")
                return self._ports[name]
            owner = ref.part._owner
        else:
            owner = ref.owner if isinstance(ref, PartPattern) else ref._owner
            if owner is self:
                self._ports[name] = Port(self, name, ref, kind="part")
                return self._ports[name]
        kind = "motion" if motion else "part"
        child = owner
        while child is not None and child._owner is not self:
            child = child._owner
        via = None if child is None else next(
            (p for p in child._ports.values() if p.kind == kind and port_origin(p).ref is ref), None)
        if via is None and motion:
            stray = next(p for p in parts if p._owner is not self)
            holder = stray._owner.path if stray._owner is not None else "the assembly holding it"
            raise ModelError(
                f"port {path} exports {ref!r}, which moves {stray.path}, not a child of {self.path}: a motion port "
                f"exports a motion of this assembly's own children (declare it in the build() of {holder}), or "
                f"re-exports a direct child's motion port (self.port(\"{name}\", self.<child>.<its port>))",
                path=path, code="bad-port", source=source)
        if child is None:
            raise ModelError(f"port {path} exports {ref.path}, which is not below {self.path}: export a child part "
                             f"(self.port(\"{name}\", self.<child>))", path=path, code="bad-port", source=source)
        if via is None:
            missing = export_gap(self, ref)
            raise EncapsulationError(f"port {path} uses {ref.path}, which {child.path} does not export: "
                                     f"{export_hint(missing)}" + ADDRESSING, path=path, source=source)
        self._ports[name] = Port(self, name, ref, via=via, kind=kind)
        return self._ports[name]
```

In `_port_kind`, the last refusal becomes

```python
        raise ModelError(f"port() takes a face, a datum, a frame, a Holes feature, a child part or a mech motion, "
                         f"got {_what(ref)}", path=path, code="bad-port", source=source)
```

In `_joint_end`, the first branch becomes

```python
    if isinstance(value, Port):
        if value.kind in ("part", "motion"):
            raise ModelError(f"{how} takes a face, datum, frame or hole-pattern port; {value} is "
                             f"{_KIND_NOUN[value.kind]}, an export for checks with no frame of its own: joint by a "
                             f"port on the part", path=part.path, code="bad-joint", source=source)
        return value
```

- [ ] **Step 4: What takes an export.** `src/aicad/checks.py`, `check_part`: at the start of its body,

```python
    from aicad.core.part import export_target

    value = export_target(value) if isinstance(value, Port) and value.kind == "part" else value  # A1: a part port
```

`src/aicad/kernel/lint.py`, `_unused_ports`: the skip condition gains `port.kind in ("part", "motion")`:

```python
            if used(port) or id(port) in forwarded_by or port.load is not None or port.kind in ("part", "motion") or (
                    port.kind == "pattern" and port.hardware is not None):
```

- [ ] **Step 5: Motions that can be exported.** `src/aicad/kits/mech/slide.py`, before `class Slide`:

```python
class Exported:
    """A1 (spec §2): a motion its assembly may export, `self.port("travel", slide)`, for a parent's checks
    (`self.x.travel`). Its direction is in the axes of the assembly holding its part (`frame`), wherever it is
    checked from: the kernel applies that assembly's placement to its `Shift`s."""

    motion_kind = "motion"

    @property
    def frame(self):
        """The assembly whose axes the motion's direction is in: its part's."""
        return self.part.owner

    def ported_parts(self) -> tuple:
        """Every part the motion names: what a motion port's assembly must hold as its own children."""
        return (*self.moving, *getattr(self, "rides", ()))
```

and `class Slide(Exported):`. `src/aicad/kits/mech/swing.py`: import `Exported` from `aicad.kits.mech.slide`; `class Swing(Exported):`, `class Follower(Exported):`. `src/aicad/kits/mech/train.py`: import `Exported`; `class Train(Exported):`, and before `_reach`:

```python
    @property
    def moving(self) -> tuple:
        return (*self.members, *(part for part, _ in self.carried))

    @property
    def part(self):
        """The input: its assembly's axes are the train's (`Exported.frame`)."""
        return self.input
```

- [ ] **Step 6: The pins.** `tests/core/test_joint.py`: in `test_port_of_a_box_feature_is_bad_port`,

```python
    assert err.message == ("port() takes a face, a datum, a frame, a Holes feature, a child part or a mech motion, "
                           "got the Box 'base'")
```

and replace `test_port_of_a_part_is_bad_port` with

```python
def test_port_of_a_part_not_below_is_bad_port():
    # A1: a port on a child part is an export (tests/core/test_exports.py); one on a part not below is refused
    class Kit(Assembly):
        def build(self):
            self.port("mount", Plate())

    err = _error(Kit())
    assert err.code == "bad-port" and "which is not below kit" in err.message
```

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/core/test_exports.py tests/core/test_joint.py tests/core/test_assembly.py tests/test_tree.py tests/test_errors.py tests/test_meta.py tests/mech/test_slide.py tests/mech/test_swing.py tests/mech/test_train.py -q`
Expected: PASS.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/core/part.py src/aicad/checks.py src/aicad/kits/mech/slide.py src/aicad/kits/mech/swing.py \
  src/aicad/kits/mech/train.py src/aicad/kernel/lint.py tests/core/test_exports.py tests/core/test_joint.py
git commit -m "A1 Task 1: part and motion ports (exports re-exported a level at a time, export_gap naming the ports to add)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 2: Units by path: the resolver, names by path, motions in their own axes (model: opus)

**Files:**
- Create: `src/aicad/kernel/units.py` (`rel`, `_below`, `resolve`, `_not_below`, `frame_of`, `units`).
- Modify: `src/aicad/checks.py` (`_CHECKING`, `short_name`, `Shift.frame`, `combine`).
- Modify: `src/aicad/kits/mech/slide.py` (`Slide.shift` gives its frame).
- Modify: `src/aicad/kernel/measure.py` (imports; `_run_part` split into `_run_part` and `_run_part_checks`; `_child` by `resolve`; new `_unit_of`; `_motion_trsf`'s `Shift` branch).
- Create: `tests/kernel/test_units.py`.
- Edit (pins, A1: a grandchild named in a check is refused naming the export to add, and is named by its path): `tests/kernel/test_checks.py` (`test_non_child_part_is_a_failed_check_naming_it`, `test_an_error_on_the_checking_part_itself_is_not_prefixed_with_its_path`), `tests/test_build.py` (`test_encapsulation_error_from_checks_becomes_a_failed_check`, `test_a_failing_declaration_does_not_hide_the_others`: the check's name).
- Run also: `tests/kernel/test_checks.py`, `tests/test_build.py`, `tests/kernel/test_rigid_sweep.py`, `tests/mech/test_slide.py`, `tests/mech/test_swing.py`, `tests/mech/test_two_axes.py`, `tests/mech/test_belt_motion.py`, `tests/reach/test_g2b_reach.py`, `tests/test_verdicts.py`, `tests/core/test_exports.py`.

**Interfaces:**
- *Consumes:* Task 1's `export_gap`, `export_hint`, `PartPattern`; `kernel.evaluate.Built`; `help_pages.ADDRESSING`; `mech`'s `Exported.frame`.
- *Produces:* the Task 2 rows. `rel(node, part)` is the part's own name for a direct child. `resolve(node, part, decl, named=True)` refuses an unexported part with `encapsulation` whose message is `"<part.path> is inside <rel of the innermost level missing>, which does not export it: <export_hint>" + ADDRESSING`, and a part not below with `"<part.path> is not a part of <node path>: a check names its own children (...), their exports, or self" + ADDRESSING`. `units(node)` maps each leaf part's `rel` to its placed `Built`, a sub-assembly (`part.kind == "assembly"`) replaced by its own units, in tree order. `frame_of(node, motion)` is `node` when `motion.frame` is None or `node.part`, else the placed node of that assembly.

Decisions 3, 6, 7 and 8 hold the why.

- [ ] **Step 1: Write the failing tests.** `tests/kernel/test_units.py`:

```python
"""Units at any depth (A1 spec §3, §9.1): a part found by its path below the checking node, an export at any
depth measured where it is placed, an unexported one refused naming both exports to add, and a motion of a turned
sub-assembly moved along its own axis."""
import pytest

from aicad import Assembly, Box, Part, build, deg, mm, no_interference
from aicad.checks import Composed, Moved, Shift, combine
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _motion_trsf
from aicad.kernel.units import frame_of, rel, resolve, units
from aicad.profile import Profile
from tests.core.test_exports import Gantry

PETG = Profile(process="fdm", material="petg")


class Bed(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 4 * mm).at(0 * mm, 0 * mm, 23 * mm)  # z 23 to 27: under the pen's 20 to 30


class Machine(Assembly):
    """The gantry turned 90deg at x 100: its head's pen (z 20 to 30) in a bed's slab (z 23 to 27) at x 100."""

    def build(self):
        self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.bed = Bed().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.gantry.pen, self.bed)
        yield no_interference(self.gantry.head.frame, self.bed)


class _Decl:
    label, source = "test", None


@pytest.fixture(scope="module")
def result():
    return build(Machine(), PETG)


def test_a_part_is_found_by_its_path():
    m = Machine().record()
    node = evaluate(m)
    pen = m.gantry.head.pen
    assert rel(node, pen) == "gantry.head.pen" and rel(node, m.bed) == "bed"
    assert resolve(node, pen, _Decl).part is pen
    assert resolve(node, pen, _Decl).placement is not None  # composed to the root: its own world placement
    assert list(units(node)) == ["gantry.head.pen", "gantry.head.frame", "bed"]


def test_an_export_two_levels_down_is_checked_where_it_is_placed(result):
    [c] = [c for c in result.checks if c.name == "no_interference(gantry.head.pen, bed)"]
    assert c.status == "fail", c.message
    assert c.message.startswith("machine.gantry.head.pen and machine.bed overlap by 400mm³ in x 95..105, y -5..5, "
                                "z 23..27mm"), c.message


def test_an_unexported_part_is_refused_naming_each_export_to_add(result):
    [c] = [c for c in result.checks if c.name == "no_interference(gantry.head.frame, bed)"]
    assert c.status == "fail" and c.code == "encapsulation"
    assert c.message == ('machine.gantry.head.frame is inside gantry.head, which does not export it: add '
                         'self.port("frame", self.frame) in Head.build(), and self.port("frame", self.head.frame) in '
                         'Gantry.build() (aicad help addressing)'), c.message


def test_a_shift_moves_along_its_own_assemblys_axes():
    m = Machine().record()
    node = evaluate(m)
    assert frame_of(node, Shift((1.0, 0.0, 0.0))) is node
    assert frame_of(node, Shift((1.0, 0.0, 0.0), frame=m.gantry)).part is m.gantry
    along = _motion_trsf(node, Shift((1.0, 0.0, 0.0), frame=m.gantry)).TranslationPart()
    assert (along.X(), along.Y(), along.Z()) == pytest.approx((0.0, 1.0, 0.0), abs=1e-12)  # the gantry's +x: world +y
    along = _motion_trsf(node, m.gantry.lift.shift(3.0)).TranslationPart()  # its head's lift, +z, in its own axes
    assert (along.X(), along.Y(), along.Z()) == pytest.approx((0.0, 0.0, 3.0), abs=1e-12)


def test_combine_sums_shifts_of_one_frame_and_composes_two():
    m = Machine().record()
    pen = m.gantry.head.pen
    one = combine([Moved("a", ((pen, Shift((1.0, 0.0, 0.0), frame=m.gantry)),)),
                   Moved("b", ((pen, Shift((0.0, 2.0, 0.0), frame=m.gantry)),))])
    assert one.moves[0][1] == Shift((1.0, 2.0, 0.0)) and one.moves[0][1].frame is m.gantry
    two = combine([Moved("a", ((pen, Shift((1.0, 0.0, 0.0), frame=m.gantry)),)),
                   Moved("b", ((pen, Shift((0.0, 2.0, 0.0))),))])
    assert isinstance(two.moves[0][1], Composed) and len(two.moves[0][1].motions) == 2


NESTED = '''
from aicad import Assembly, Box, Part, mm, no_interference


class Block(Part):
    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Head(Assembly):
    def build(self):
        self.pen = Block().at(PEN_X * mm, 0 * mm, 0 * mm)
        self.port("pen", self.pen)


class Machine(Assembly):
    def build(self):
        self.head = Head()
        self.bed = Block().at(20 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.head.pen, self.bed)


__main_part__ = Machine
'''


def test_a_change_inside_a_sub_assembly_is_checked_again(tmp_path):
    """Spec §3: the verdict cache's key covers the whole tree: a replayed check through an export is checked again
    once the sub-assembly changes."""
    from aicad.cache import BuildCache
    from aicad.project import build_file

    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("")
    source = tmp_path / "parts" / "machine.py"
    cache = BuildCache(None)
    source.write_text(NESTED.replace("PEN_X", "0"))
    first = build_file("parts/machine.py", root=tmp_path, cache=cache)
    again = build_file("parts/machine.py", root=tmp_path, cache=cache)
    source.write_text(NESTED.replace("PEN_X", "15"))  # the pen moved inside the head, into the bed
    moved = build_file("parts/machine.py", root=tmp_path, cache=cache)
    status = [[c.status for c in r.checks if c.name.startswith("no_interference")] for r in (first, again, moved)]
    assert status == [["pass"], ["pass"], ["fail"]]
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/kernel/test_units.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'aicad.kernel.units'`.

- [ ] **Step 3: The resolver.** Create `src/aicad/kernel/units.py`:

```python
"""Units at any depth (A1 spec §3): a check's parts are found by their path below the checking node, not by a
direct child's name.

- `rel(node, part)` is that path (`x.carriage`, `rods[0]`, `x.rods[1]`): what a sweep's moves, its re-solved belts,
  and reach's bodies are keyed by. For a direct child it is the child's own name, so every check of direct children
  reads as before.
- `resolve(node, part, decl)` is the part's placed subtree. A part the user named (`named`) must be the node's own,
  a direct child, or exported up to a direct child (`core.part.export_gap`); else `encapsulation`, naming the
  exports to add. The units a sweep moves or keeps still are the pure layer's to vouch for (`named=False`).
- `frame_of(node, motion)` is the placed node whose axes a motion is in: its `frame` (a `Shift`'s, a `mech`
  motion's: its part's assembly), else the checking node.
- `units(node)` are the leaf parts below it, by path: what sweeps and reach measure one by one.

Transforms need nothing new: `Built.body` and `Built.placement` are composed to the root."""
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import PartPattern, export_gap, export_hint
from aicad.help_pages import ADDRESSING
from aicad.kernel.evaluate import Built


def _owner(part):
    return part.owner if isinstance(part, PartPattern) else part._owner


def _name(part) -> str:
    return part.name if isinstance(part, PartPattern) else part._name


def rel(node: Built, part) -> str:
    """`part`'s path below `node` (`x.carriage`); its full path when it is not below it."""
    names, p = [], part
    while p is not None and p is not node.part:
        names.append(_name(p))
        p = _owner(p)
    return part.path if p is None or not names else ".".join(reversed(names))


def _below(node: Built, part) -> Built | None:
    """The placed node of `part` below `node`, by its chain of names; None when it is not below it."""
    chain, p = [], part
    while p is not None and p is not node.part:
        chain.append(p)
        p = _owner(p)
    if p is None:
        return None
    b = node
    for q in reversed(chain):
        b = b.children.get(_name(q))
        if b is None:
            return None
    return b


def resolve(node: Built, part, decl, *, named: bool = True) -> Built:
    """The placed, evaluated subtree of `part` below `node` (`node` itself for its own part: its own body only). A
    part pattern is a group: a `Built` whose `part` is the pattern and whose children are its instances, keyed by
    `rel`. With `named`, a part below a direct child must be exported up to it (A1 spec §2), else `encapsulation`
    naming each `self.port(...)` to add and where."""
    owner = node.part
    if part is owner:
        return Built(owner, node.body, local_body=node.local_body, placement=node.placement, drilled=node.drilled)
    missing = export_gap(owner, part) if named and _owner(part) is not owner else []
    if missing:
        raise EncapsulationError(
            f"{part.path} is inside {rel(node, missing[0][0])}, which does not export it: {export_hint(missing)}"
            + ADDRESSING, path=owner.path, source=decl.source)
    if isinstance(part, PartPattern):
        holder = node if part.owner is owner else _below(node, part.owner)
        found = None if holder is None else {rel(node, i): holder.children.get(i._name) for i in part.instances}
        if found is None or any(b is None for b in found.values()):
            raise EncapsulationError(_not_below(node, part), path=owner.path, source=decl.source)
        return Built(part, None, found)
    built = _below(node, part)
    if built is None:
        raise EncapsulationError(_not_below(node, part), path=owner.path, source=decl.source)
    return built


def _not_below(node: Built, part) -> str:
    return (f"{part.path} is not a part of {node.part.path}: a check names its own children "
            f"({', '.join(node.children) or 'none'}), their exports, or self" + ADDRESSING)


def frame_of(node: Built, motion) -> Built:
    """The placed node whose axes `motion` (a `Shift`, a `mech` motion) is in: its `frame`, else `node`."""
    frame = getattr(motion, "frame", None)
    if frame is None or frame is node.part:
        return node
    found = _below(node, frame)
    if found is None:
        raise ModelError(f"{frame.path}'s motion is used from {node.part.path}, which does not hold it",
                         path=node.part.path, code="encapsulation")
    return found


def units(node: Built) -> dict:
    """The units below `node` a check measures one by one, by `rel`: the leaf parts, a sub-assembly replaced by its
    own units, recursively (A1 spec §3: a sweep's and reach's obstacles; a `Tool` is kept, for the caller to leave
    out). A direct child part is its own unit, as before."""
    out = {}

    def walk(b: Built):
        for c in b.children.values():
            if c.part.kind == "assembly":
                walk(c)
            else:
                out[rel(node, c.part)] = c

    walk(node)
    return out
```

- [ ] **Step 4: Names by path; a `Shift` in its frame.** `src/aicad/checks.py`: before `short_name`,

```python
# A1: the part whose checks() run (`kernel.measure._run_part` sets it while it declares and measures them)
_CHECKING: ContextVar = ContextVar("aicad_checking", default=None)
```

and `short_name` becomes

```python
def short_name(part: "Part | PartPattern") -> str:
    """A part as a check's default name shows it: its own name (`lid`), else its path. Kits name their checks with
    it (`mech.meshes`). A part below a direct child of the part whose checks run (A1: an export) is named by its path
    from there (`x.carriage`), so the two axes' carriages are told apart."""
    checking = _CHECKING.get()
    owner = part.owner if isinstance(part, PartPattern) else part._owner
    if checking is not None and owner is not None and owner is not checking:
        names, p = [], part
        while p is not None and p is not checking:
            names.append(p.name if isinstance(p, PartPattern) else p._name)
            p = p.owner if isinstance(p, PartPattern) else p._owner
        if p is checking and all(names):
            return ".".join(reversed(names))
    return part._name or part.path
```

`Shift` gains a field (and its docstring a sentence):

```python
@dataclass(frozen=True)
class Shift:
    """A straight-line motion (D1): a unit moved `vector` (mm) in the checking assembly's own axes, wherever it was
    placed: a carriage along its rods (`mech.Slide`), a part moved out of a tool's way (`reach(..., at=)`). `frame`
    (A1): the assembly whose axes `vector` is in instead, a `mech` motion's own (its part's assembly); the kernel
    applies that assembly's placement. Not compared: a shift equals another of the same vector."""

    vector: tuple = (0.0, 0.0, 0.0)
    frame: object = field(default=None, compare=False)
```

In `combine`, the shifts are summed per frame:

```python
            for m in motion.motions if isinstance(motion, Composed) else (motion,):
                if isinstance(m, Shift):  # summed per frame (A1: two sub-assemblies' axes may differ)
                    had = shifts[id(unit)] or {}
                    old = had.get(id(m.frame))
                    had[id(m.frame)] = m if old is None else Shift(tuple(a + b for a, b in zip(old.vector, m.vector)),
                                                                  frame=m.frame)
                    shifts[id(unit)] = had
                else:
                    turns[id(unit)].append(m)

    def motion(unit):
        parts = (*turns[id(unit)], *(shifts[id(unit)] or {}).values())
        return parts[0] if len(parts) == 1 else Composed(parts)
```

`src/aicad/kits/mech/slide.py`, `Slide.shift`:

```python
        return Shift(tuple(round((position - self.at) * c, 12) + 0.0 for c in self.vector), frame=self.frame)
```

- [ ] **Step 5: The kernel.** `src/aicad/kernel/measure.py`: import `short_name` with the other `aicad.checks` names, and `from aicad.kernel.units import frame_of, rel, resolve` after the `aicad.kernel.evaluate` import. `_run_part` becomes a wrapper; its old body is `_run_part_checks`:

```python
def _run_part(node: Built, profile: Profile, on_error: OnError) -> list[CheckResult]:
    from aicad.checks import _CHECKING

    token = _CHECKING.set(node.part)  # A1: names below a direct child read as paths from here (`short_name`)
    try:
        return _run_part_checks(node, profile, on_error)
    finally:
        _CHECKING.reset(token)


def _run_part_checks(node: Built, profile: Profile, on_error: OnError) -> list[CheckResult]:
    part = node.part
    ...  # the old _run_part's body, unchanged
```

`_child` becomes, with a new `_unit_of` after it:

```python
def _child(node: Built, part: "Part | PartPattern", decl: Declaration) -> Built:
    """The placed, evaluated subtree of `part`, a part the check names: the checking part itself (its own body only),
    a direct child, or a part exported up to one (A1, `kernel.units.resolve`). A part pattern is a group: a `Built`
    whose `part` is the pattern and whose children are its instances (`_units`)."""
    return resolve(node, part, decl)


def _unit_of(node: Built, part, decl: Declaration) -> Built:
    """A sweep's unit (A1): any part below `node`, as the kit's declaration vouched for it (`resolve(named=False)`)."""
    return resolve(node, part, decl, named=False)
```

In `_motion_trsf`, the `Shift` branch:

```python
    if isinstance(motion, Shift):  # D1: a straight line in the checking assembly's own axes (A1: or its frame's)
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*motion.vector))
        place = frame_of(node, motion).placement
        return move if place is None else place.Multiplied(move).Multiplied(place.Inverted())
```

- [ ] **Step 6: The pins.** `tests/kernel/test_checks.py`: in `test_non_child_part_is_a_failed_check_naming_it`,

```python
    assert r.status == "fail" and r.name == "no_interference(a, inner.b)"  # A1: a grandchild named by its path
    assert "nosy.inner.b" in r.message and "inner, which does not export it" in r.message  # A1: names the export
```

and in `test_an_error_on_the_checking_part_itself_is_not_prefixed_with_its_path`,

```python
    assert r.message.startswith('nosy.inner.b is inside inner, which does not export it: add self.port("b", '
                                'self.b) in Stack.build()')  # A1: names the export
```

`tests/test_build.py`: in `test_encapsulation_error_from_checks_becomes_a_failed_check`,

```python
    assert (r.name, r.path, r.status) == ("no_interference(inner.a, inner.b)", "outer", "fail")  # A1: by path
```

and in `test_a_failing_declaration_does_not_hide_the_others`,

```python
        ("before", "pass"), ("no_interference(inner.a, other)", "fail"), ("after", "fail"),  # A1: by path
```

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/kernel/test_units.py tests/kernel/test_checks.py tests/test_build.py tests/kernel/test_rigid_sweep.py tests/mech/test_slide.py tests/mech/test_swing.py tests/mech/test_two_axes.py tests/mech/test_belt_motion.py tests/reach/test_g2b_reach.py tests/test_verdicts.py tests/core/test_exports.py -q`
Expected: PASS.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/kernel/units.py src/aicad/checks.py src/aicad/kits/mech/slide.py src/aicad/kernel/measure.py \
  tests/kernel/test_units.py tests/kernel/test_checks.py tests/test_build.py
git commit -m "A1 Task 2: units by path (resolve, rel, units), names by path, a motion's Shift in its own assembly's axes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: Interference and fit through exports: gap, screw_fits, threads_mate (model: sonnet)

**Files:**
- Modify: `src/aicad/kernel/measure.py` (new `_reachable`; `_gap_faces` and `_gap_end` use it).
- Modify: `src/aicad/kernel/hole_checks.py` (`_holder`), `src/aicad/kernel/thread_checks.py` (`_child`).
- Create: `tests/kernel/test_a1_fits.py`.
- Edit (pin, A1: the refusal names the export to add): `tests/holes/test_screw_fits.py` (`test_holes_of_a_grandchild_are_encapsulation`).
- Run also: `tests/holes/test_screw_fits.py`, `tests/holes/test_nut_trap.py`, `tests/threads/test_mate.py`, `tests/test_gap_check.py`, `tests/kernel/test_checks.py`.

**Interfaces:**
- *Consumes:* Task 2's `resolve`, `_child`.
- *Produces:* `_reachable(node, part, decl) -> bool` in `kernel.measure`: True for a direct child with a node, else `resolve(node, part, decl)` (which raises the export refusal). `no_interference`, `fits` and `StackCheck` already find their parts by `_child` (Task 2).

Decision 3 holds the why. A part exported up to a direct child is checked as a direct child is: its holes, its ports, its thread, measured where its sub-assembly places it.

- [ ] **Step 1: Write the failing tests.** `tests/kernel/test_a1_fits.py`:

```python
"""Interference and fit through exports (A1 spec §4): screw_fits on an exported part's holes, gap on its ports,
threads_mate on its thread and tapped hole, each measured where the sub-assembly places it (turned too), and
reading as the same check inside the sub-assembly does."""
from aicad import M3_FLAT, Assembly, Box, Part, build, deg, gap, mm, screw_fits, threads_mate
from aicad.profile import Profile
from tests.holes.test_screw_fits import stack
from tests.threads.test_mate import Clamp


STACK = type(stack(M3_FLAT, 8 * mm))  # the M3x8 flat head in its insert, as tests/holes/test_screw_fits.py builds it


def _exporting(cls, *names):
    """An assembly of class `cls` that exports its children `names`."""
    class Exporting(cls):
        def build(self):
            super().build()
            for name in names:
                self.port(name, getattr(self, name))

    return Exporting()


def test_screw_fits_through_an_exported_lid_reads_as_inside_its_stack():
    class Outer(Assembly):
        def build(self):
            self.inner = _exporting(STACK, "lid", "base").at(50 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lid.screws, into=self.inner.base.inserts)

    checks = build(Outer()).checks
    [mine] = [c for c in checks if c.path == "outer" and c.name.startswith("screw_fits")]
    [theirs] = [c for c in checks if c.path == "outer.inner" and c.name.startswith("screw_fits")]
    assert mine.passed and mine.message == theirs.message, mine.message
    assert mine.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


class Slab(Part):
    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4 * mm)
        self.port("top", self.plate.top)
        self.port("bottom", self.plate.bottom)


class Shelf(Assembly):
    """Two slabs 6mm apart (z 0 to 4, 10 to 14), both exported."""

    def build(self):
        self.low = Slab()
        self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)
        self.port("low", self.low)
        self.port("high", self.high)


def test_gap_between_an_exported_parts_ports():
    class Outer(Assembly):
        def build(self):
            self.shelf = Shelf().at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)

        def checks(self):
            yield gap(self.shelf.low.top, self.shelf.high.bottom, at_least=5 * mm, at_most=7 * mm)

    [c] = [c for c in build(Outer()).checks if c.name.startswith("gap")]
    assert c.passed and c.measured.value == 6.0 and c.name == "gap(shelf.low.top, shelf.high.bottom)", c.name


def test_threads_mate_through_an_exported_screw_and_nut():
    class Outer(Assembly):
        def build(self):
            self.clamp = _exporting(Clamp, "screw", "nut").at(20 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield threads_mate(self.clamp.screw.thread, self.clamp.nut.tapped)

    [c] = [c for c in build(Outer(), Profile(process="fdm")).checks
           if c.path == "outer" and c.name.startswith("threads_mate")]
    assert c.status == "pass" and c.name == "threads_mate(clamp.screw.thread, clamp.nut.tapped)", c.message
    assert "M10x1.5: coaxial within 0.00mm, engaged 8.4mm" in c.message
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/kernel/test_a1_fits.py -q`
Expected: FAIL: the screw_fits and threads_mate checks fail `encapsulation` ("is not a hole of a direct child", "is not a feature of a direct child"), the gap check "a check names its own faces or a direct child's ports".

- [ ] **Step 3: Implement.** `src/aicad/kernel/measure.py`, before `class FramesMeet`:

```python
def _reachable(node: Built, part, decl) -> bool:
    """Whether a check may name `part`'s ports (A1): a direct child, or a part exported up to one; an unexported
    one raises its `encapsulation` (naming the port to add)."""
    if part.owner is node.part:
        return node.children.get(part.name) is not None
    return resolve(node, part, decl) is not None
```

In `_gap_faces`: `ok = face.owner is owner or _reachable(node, face.owner, decl)`. In `_gap_end`: `if not (end.owner is owner or _reachable(node, end.owner, decl)):`.

`src/aicad/kernel/hole_checks.py`, `_holder`: after its `if child is not None: return child`,

```python
    if part is not None and part.owner is not None and part.owner is not node.part:
        from aicad.kernel.units import resolve

        return resolve(node, part, decl)  # A1: a part exported up to a direct child, else refused naming the port
```

`src/aicad/kernel/thread_checks.py`, `_child` becomes

```python
def _child(node, feature, what: str, decl):
    """The node of the part whose own feature `feature` is: a direct child (or a placed pattern instance), or a part
    exported up to one (A1, refused naming the port to add when it is not)."""
    from aicad.kernel.units import resolve

    part = feature.owner
    child = None
    if part is not None and part.owner is node.part:
        child = node.children.get(part.name)
    elif part is not None:
        child = resolve(node, part, decl)
    if child is None:
        raise EncapsulationError(f"threads_mate {what}: {feature.path} is not a feature of a direct child of "
                                 f"{node.part.path}: pass a child's feature, as self.screw.thread or "
                                 f"self.nut.tapped, in the checks() of the assembly holding both parts",
                                 path=node.part.path, source=decl.source)
    return child
```

- [ ] **Step 4: The pin.** `tests/holes/test_screw_fits.py`, `test_holes_of_a_grandchild_are_encapsulation`, its two asserts become

```python
    assert not c.passed and c.code == "encapsulation"  # A1: the refusal names the export to add
    assert 'outer.inner.lid is inside inner, which does not export it: add self.port("lid", self.lid)' in c.message
    assert c.message.count("screw_fits(M3x8)") == 1 and c.message.endswith("(aicad help addressing)")
```

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/kernel/test_a1_fits.py tests/holes/test_screw_fits.py tests/holes/test_nut_trap.py tests/threads/test_mate.py tests/test_gap_check.py tests/kernel/test_checks.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/kernel/measure.py src/aicad/kernel/hole_checks.py src/aicad/kernel/thread_checks.py \
  tests/kernel/test_a1_fits.py tests/holes/test_screw_fits.py
git commit -m "A1 Task 3: gap, screw_fits and threads_mate through exports

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 4: turns through exported motions (model: opus)

**Files:**
- Modify: `src/aicad/kits/mech/checks.py` (`_spin`; `_still`, `_moving_belts`, `_belt_pairs` over `_units` (new); `motion_of`, `exported_motion` (new); `_children`; the four sweeps' `_children` calls; `_lift_turns`' belt links; `_lift_stroke`'s `_spin`; `_grid_turns`; `_moves_at`, `_grid_step`; `turns`).
- Modify: `src/aicad/kernel/measure.py` (the sweep internals by path: `_Bands`, `_pair_units`, `_probe`, `_swing_stroke`, `follower_up`, `_followed`, `sweep_samples`, `_both_move`, `_refines`, `_step_moves`, `rides_hint`, `_still_and_mover`, `_as_built_hint`, `_broken`, `_sweep_with_bands`, `_across`, `_grid_sweep`).
- Modify: `src/aicad/kernel/belts.py` (`wrap_frame`, `end_exits` by path; `belt_direction` by frame).
- Create: `tests/mech/test_a1_turns.py`.
- Edit (pin, A1: a unit not below the checking part is named so): `tests/kernel/test_rigid_sweep.py` (`test_a_sweep_that_moves_a_part_not_its_child_is_encapsulation`).
- Run also: `tests/kernel/test_rigid_sweep.py`, `tests/mech/test_turns.py`, `tests/mech/test_slide.py`, `tests/mech/test_swing.py`, `tests/mech/test_two_axes.py`, `tests/mech/test_belt_motion.py`, `tests/mech/test_lead_screw.py`, `tests/mech/test_train.py`, `tests/mech/test_band_faces.py`, `tests/mech/test_rack.py`, `tests/mech/test_planetary.py`, `tests/mech/test_worm.py`, `tests/reach/test_g2b_reach.py`, `tests/test_plotter_axis.py`.

**Interfaces:**
- *Consumes:* Task 1's `Port`, `export_target`, `port_origin`, `Exported.frame`; Task 2's `rel`, `frame_of`, `_unit_of`, `Shift.frame`, `short_name`.
- *Produces:* the Task 4 rows. A `RigidSweep`'s units are any parts below the checking part; its belt links are `(belt, pulley, moving, Shift(vector, frame=<the slide part's assembly>), part)` (the fourth item a `Shift`, read by `belts.belt_direction`). `turns` takes a motion port wherever it takes a motion, and a list of them.

Decisions 5, 6, 7 and 8 hold the why; Measured 1 and 2 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_a1_turns.py`:

```python
"""turns through exported motions (A1 spec §3, §4, §9.2): one sub-assembly class placed twice, the second turned
90deg, swept over its rectangle from the machine above it, meets what its flat twin meets, where it meets it; one
exported slide sweeps the whole machine; an exported swing and follower report the lift; an unexported motion is
refused naming the port to add."""
import re

import pytest

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.kits import mech
from tests.mech.test_swing import PenLift


class Rail(Part):
    def build(self):
        self.beam = Box(200 * mm, 20 * mm, 10 * mm)  # along its x, z 0 to 10


class Car(Part):
    def build(self):
        self.block = Box(20 * mm, 20 * mm, 2 * mm).at(-80 * mm, 0 * mm, 10 * mm)  # z 10 to 12, at x -80 when built


class Pen(Part):
    """A 4 x 4mm pen beside the car, 14mm out along its y, from z -27 to 12 (placed 40mm up: world z 13 to 52)."""

    def build(self):
        self.tip = Box(4 * mm, 4 * mm, 39 * mm).at(-80 * mm, 14 * mm, -27 * mm)


class Pin(Part):
    """A 2 x 2mm pin standing on the car, 14mm along it from the car's middle, 8mm to its -y, z 12 to 15."""

    def build(self):
        self.post = Box(2 * mm, 2 * mm, 3 * mm).at(-66 * mm, -8 * mm, 12 * mm)


class Unit(Assembly):
    """One axis: a car on a rail at `pos` (0 to 160mm along the rail's x), carrying the pen or the pin; it exports
    its travel and its car."""

    pos: Length = 0 * mm
    tool = Pen

    def build(self):
        self.rail = Rail()
        self.car = Car().at(self.pos, 0 * mm, 0 * mm)
        self.tip = self.tool().at(self.pos, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm), at=self.pos, carried=[self.tip],
                                rides=[self.rail])
        self.port("travel", self.slide)
        self.port("car", self.car)


class Bed(Unit):
    tool = Pin


class Machine(Assembly):
    """The pen's unit 40mm up along world x; the pin's unit turned 90deg (its rail along world y), 60mm along -y:
    the pin (world x 7 to 9, y pos - 127 to pos - 125, z 12 to 15) meets the pen (x pos - 82 to pos - 78, y 12 to
    16, z 13 to 52) only inside the rectangle: the pen's car at 85 to 91mm, the bed's at 137 to 143mm."""

    z = 40 * mm  # the pen's unit's height

    def build(self):
        self.x = Unit().at(0 * mm, 0 * mm, self.z)
        self.y = Bed().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns(self, [self.x.travel, self.y.travel])


class Flat(Assembly):
    """`Machine`'s twin built flat: the same parts at the same places, the bed's turned by hand."""

    z = 40 * mm

    def build(self):
        self.x_rail = Rail().at(0 * mm, 0 * mm, self.z)
        self.x_car = Car().at(0 * mm, 0 * mm, self.z)
        self.x_tip = Pen().at(0 * mm, 0 * mm, self.z)
        self.y_rail = Rail().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)
        self.y_car = Car().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)
        self.y_tip = Pin().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        x = mech.Slide(self.x_car, along="+x", range=(0 * mm, 160 * mm), carried=[self.x_tip], rides=[self.x_rail])
        y = mech.Slide(self.y_car, along="+y", range=(0 * mm, 160 * mm), carried=[self.y_tip], rides=[self.y_rail])
        yield mech.turns(self, [x, y])


def _turns(assembly):
    [c] = [c for c in build(assembly).checks if c.name.startswith("turns")]
    return c


def _positions(message: str) -> list[float]:
    return [float(v) for v in re.findall(r"at (-?[\d.]+)mm", message)]


@pytest.fixture(scope="module")
def both():
    return _turns(Machine()), _turns(Flat())


def test_two_axes_from_one_class_meet_where_their_flat_twin_does(both):
    nested, flat = both
    assert nested.status == flat.status == "fail", (nested.message, flat.message)
    assert nested.message.startswith("at x.car at 86mm, y.car at 137mm, machine.x.tip and machine.y.tip touch or "
                                     "overlap"), nested.message
    assert flat.message.startswith("at x_car at 86mm, y_car at 137mm, flat.x_tip and flat.y_tip"), flat.message
    assert _positions(nested.message)[:2] == _positions(flat.message)[:2] == [86.0, 137.0]
    assert nested.location == pytest.approx(flat.location, abs=1e-6)
    assert nested.name == "turns(x.car, y.car)"


def test_a_clear_machine_passes_as_its_flat_twin():
    """The pen's unit 3mm higher: its tip at z 16, 1mm over the pin: each pair on the same lines as its twin's."""
    nested = _turns(type("Higher", (Machine,), {"z": 43 * mm})())
    flat = _turns(type("HigherFlat", (Flat,), {"z": 43 * mm})())
    assert nested.status == flat.status == "pass", (nested.message, flat.message)
    assert "over the rectangle: each pair on its own lines of y.car's range across x.car: 12 lines for 4 pairs" \
        in nested.message, nested.message
    assert "12 lines for 4 pairs" in flat.message, flat.message


def test_one_exported_slide_sweeps_the_whole_machine():
    class Along(Machine):
        def build(self):
            self.x = Unit().at(0 * mm, 0 * mm, 40 * mm)
            self.y = Bed(pos=140 * mm).at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)  # the pin on the pen's line

        def checks(self):
            yield mech.turns(self, self.x.travel)

    c = _turns(Along())
    assert c.status == "fail" and c.name == "turns(x.car)", c.message
    assert c.message.startswith("at x.car at 85") and "along.x.tip and along.y.tip touch or overlap" in c.message, \
        c.message


def test_an_exported_swing_and_follower_report_the_lift():
    class Lift(PenLift):
        def build(self):
            super().build()
            self.swing = self.lift()
            self.pen = mech.Follower(self.collar, along="+z", rides_on=self.swing)
            self.port("swing", self.swing)
            self.port("pen", self.pen)

    class Carriage(Assembly):
        def build(self):
            self.lift_unit = Lift().at(10 * mm, 0 * mm, 5 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns(self, [self.lift_unit.swing, self.lift_unit.pen])

    [c] = [c for c in build(Carriage()).checks if c.path == "carriage"]
    assert c.status == "pass" and "collar travels 4.8" in c.message, c.message
    assert c.name == "turns(lift_unit.horn)"


def test_an_unexported_motion_is_refused_naming_the_port():
    class Quiet(Unit):
        def build(self):
            self.rail = Rail()
            self.car = Car()
            self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))

    class Prying(Assembly):
        def build(self):
            self.x = Quiet()

        def checks(self):
            yield mech.turns(self, self.x.slide)

    [c] = [c for c in build(Prying()).checks if c.path == "prying"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'x.car is inside x, which does not export this motion: add self.port("travel", <the slide>) in ' \
           'Quiet.build() and use self.x.travel' in c.message, c.message


def test_a_belt_in_an_exported_axis_is_re_solved_where_its_axis_is_placed():
    """G2b's belt axis turned 90deg in a holder, its stroke swept from the holder through its export: the band passes
    0.3mm over the low post at every step, as when the axis sweeps itself (tests/mech/test_belt_motion.py)."""
    from tests.mech.test_belt_motion import Axis, LowPost

    class Exporting(Axis):
        post = LowPost

        def build(self):
            super().build()
            self.port("travel", self.slide())

    class Holder(Assembly):
        def build(self):
            self.axis = Exporting().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns(self, self.axis.travel)

    checks = build(Holder()).checks
    [mine] = [c for c in checks if c.path == "holder"]
    [theirs] = [c for c in checks if c.path == "holder.axis"]
    assert mine.status == theirs.status == "pass", (mine.message, theirs.message)
    assert "(axis.belt re-solved at every step); closest holder.axis.belt and holder.axis.stop, 0.3mm" in mine.message
    assert "(belt re-solved at every step); closest holder.axis.belt and holder.axis.stop, 0.3mm" in theirs.message
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/mech/test_a1_turns.py -q`
Expected: FAIL: `turns`' `_children` refuses "x.car is not a direct child of machine", and the flat twin's checks run.

- [ ] **Step 3: The kit.** `src/aicad/kits/mech/checks.py`. `_spin` takes the frame of a slide's direction:

```python
def _spin(kind: str, amount: Quantity, carrier=None, along=None, frame=None):
    """A member's motion: a turn (deg) about its own z; a rack's travel (mm) along its own x; a lead screw's nut's
    lift (mm) along its screw's own z (`carrier`), or along `along` (a Slide's direction, a `Shift`, in `frame`'s
    axes: A1, its own assembly's)."""
    if kind == "turn":
        return Spin(turn=amount.value)
    if kind == "travel":
        return Spin(shift=(amount.value, 0.0, 0.0))
    if along is not None:
        return Shift(tuple(amount.value * c for c in along), frame=frame)
    return Spin(shift=(0.0, 0.0, amount.value), carrier=carrier)
```

`_still`, `_moving_belts` and `_belt_pairs` read the units:

```python
def _units(assembly) -> tuple:
    """What a sweep of `assembly` measures one by one (A1 spec §3): the leaf parts below it, a sub-assembly replaced
    by its own parts, recursively; `Tool`s left out. A direct child part is its own unit, as before."""
    out = []

    def walk(a):
        for c in a.children.values():
            if c.kind == "tool":
                continue
            if c.kind == "assembly":
                walk(c)
            else:
                out.append(c)

    walk(assembly)
    return tuple(out)


def _still(assembly, moving, rides) -> tuple:
    """The units of `assembly` (`_units`) that do not move, are no `Tool` and are not ridden on (D1 Decision 26)."""
    skip = {id(p) for p in (*moving, *rides)}
    return tuple(c for c in _units(assembly) if id(c) not in skip)


def _moving_belts(assembly, moving) -> tuple:
    """The belts among `assembly`'s units a stroke moves (G2b): one of whose wraps or clamps' owners moves; each is
    re-solved at every step (its band deforms)."""
    from aicad.kits.mech.belt import Belt

    ids = {id(p) for p in moving}
    return tuple(c for c in _units(assembly) if isinstance(c, Belt)
                 and any(id(p) in ids for p in (*c.wrap_parts, *c.end_owners)))


def _belt_pairs(assembly, belts, rides) -> tuple:
    """Each re-solved belt against every unit but itself, its wraps, its clamps' owners, the rides and `Tool`s (G2b
    Decision 17); two re-solved belts once."""
    out = []
    units = _units(assembly)
    for i, belt in enumerate(belts):
        skip = {id(p) for p in (belt, *belt.wrap_parts, *belt.end_owners, *rides)} | {id(b) for b in belts[:i]}
        out += [(belt, c) for c in units if id(c) not in skip]
    return tuple(out)
```

Before `_children`, and `_children` itself:

```python
def motion_of(value, what: str, source):
    """A motion as a check takes it (A1 spec §2): a motion port (`self.x.travel`) as the motion it exports
    (`core.part.export_target`); a part port is refused (a motion was wanted); anything else as it is."""
    from aicad.core.part import Port, export_target

    if isinstance(value, Port) and value.kind == "motion":
        return export_target(value)
    if isinstance(value, Port) and value.kind == "part":
        raise _bad(f"{what}: {value} is a part port; give a motion: the sub-assembly's motion port "
                   f"(self.port(\"travel\", slide) in its build(), then self.{short_name(value.owner)}.travel)", source)
    return value


def exported_motion(assembly, motion) -> bool:
    """Whether `motion` (declared in a sub-assembly below `assembly`) is exported up to one of `assembly`'s direct
    children (A1 spec §2): that child has a motion port whose origin is it."""
    from aicad.core.part import port_origin

    holder = motion.part.owner
    while holder is not None and holder.owner is not assembly:
        holder = holder.owner
    return holder is not None and any(p.kind == "motion" and port_origin(p).ref is motion
                                      for p in holder.ports.values())


def _children(assembly, parts, what: str, source, whose: str | None = None, motion=None) -> None:
    """Refuse a moving part that is not a direct child of `assembly` (`check_part`, then its owner), unless `motion`,
    the motion moving it, is exported up to one of `assembly`'s direct children (A1). An unexported one names the
    port to add."""
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    whose = whose or f"a {what}'s moving parts"
    for m in parts:
        check_part(m, f"turns {what}", source)
        if m.owner is assembly or (motion is not None and exported_motion(assembly, motion)):
            continue
        holder = m.owner
        while holder is not None and holder.owner is not assembly:
            holder = holder.owner
        if holder is not None:  # below a direct child: its motion is that child's to export
            raise ModelError(
                f"turns {what}: {m.path} is inside {short_name(holder)}, which does not export this motion: add "
                f"self.port(\"travel\", <the {what}>) in {type(holder).__name__}.build() and use "
                f"self.{short_name(holder)}.travel", code="encapsulation", source=source)
        raise _bad(f"turns {what}: {m.path} is not a direct child of {assembly.path}: {whose} are the "
                   f"assembly's own children", source)
```

The callers pass their motion: `_slide_turns`: `_children(assembly, slide.moving, "slide", source, motion=slide)`; `_train_turns`: `..., "a train's members and carried parts", motion=train)`; `_swing_turns`: `_children(assembly, moving + lifted, "swing", source, motion=swing)`; `_grid_turns`: `for s in slides: _children(assembly, s.moving, "slide", source, motion=s)` in place of its one call.

`_lift_turns`' links carry the slide's frame:

```python
    links = tuple((link.pair, link.a, train.slide(link.b).moving,
                   Shift(train.slide(link.b).vector, frame=link.b.owner), link.b)
                  for link in train.links if train.kind(link.b) == "belt")
```

and `_lift_stroke`'s `at`:

```python
        moves = tuple((m, train.kind(m), _spin(train.kind(m), motion(m, d), train.driver(m), train.along(m),
                                               m.owner))
                      for m in train.members if m not in still_pulleys)
```

`_grid_turns`: its belts and children are the units:

```python
    rides = {(id(m), id(r)) for s in slides for m in s.moving for r in s.rides}
    units = _units(assembly)
    belts = [c for c in units if isinstance(c, Belt)]
    ...
    children = list(units)
```

`_moves_at` and `_grid_step`, the shifts summed per frame:

```python
def _moves_at(slides, positions) -> dict:
    """Each moving unit's motion with the slides at `positions` (mm), by id: the sum of the slides that move it (A1:
    of those in one frame; slides of two sub-assemblies, whose axes differ, composed)."""
    from aicad.checks import Composed

    out = {}
    for s, p in zip(slides, positions):
        for m in s.moving:
            out.setdefault(id(m), (m, []))[1].append(s.shift(p))
    moves = {}
    for key, (m, shifts) in out.items():
        frames = {}
        for sh in shifts:
            had = frames.get(id(sh.frame))
            frames[id(sh.frame)] = sh if had is None else Shift(tuple(a + b for a, b in zip(had.vector, sh.vector)),
                                                                 frame=sh.frame)
        parts = tuple(frames.values())
        moves[key] = (m, parts[0] if len(parts) == 1 else Composed(parts))
    return moves


def _grid_step(slides, positions):
    moves = _moves_at(slides, positions)
    label = ", ".join(s.label(round(p, 6)) for s, p in zip(slides, positions))
    return label, tuple(moves.values())
```

`turns`: after `from aicad.kits.mech.swing import Follower, Swing`,

```python
    second = ([motion_of(i, "turns", source) for i in second] if isinstance(second, (list, tuple))
              else motion_of(second, "turns", source))
```

Add to `turns`' docstring: "A sub-assembly's exported motion (`self.x.travel`, a motion port: A1) is swept from here as any motion, its parts moved in their own assembly's axes; a list takes them too."

- [ ] **Step 4: The kernel's sweeps by path.** `src/aicad/kernel/measure.py`; every key that was a direct child's `.name` becomes its `rel(node, ...)`:
  - `_Bands.__init__`: `self.belts = {rel(node, b): b for b in decl.belts}`.
  - `_Bands._moved_wraps`: `if not any(moves.get(rel(self.node, p)) is not None for p in w.parts):` and `out.append(rel(self.node, w.part))`.
  - `_Bands._signature` stops being a `@staticmethod` (`def _signature(self, belt, moves: dict)`), reading `trsf = moves.get(rel(self.node, part))`.
  - `_pair_units`:

    ```python
    for b in (x, y):
        k = rel(bands.node, b.part)
        if k in bands:
            out += list(bands.placed(k, moves, key))
        else:
            out += [_unit(units, b), moves.get(k)]
    ```
  - `_probe`: `kx, ky = rel(node, x.part), rel(node, y.part)`; `follows = {rel(node, p) for f in decl.followers for p in f.moving}`; `lifted = units is not None and (kx in follows or ky in follows)`; `if bands is not None and (kx in bands or ky in bands):`; `vx, vy, tx, ty = ux, uy, moves.get(kx), moves.get(ky)`.
  - `_swing_stroke`: `box = _unit(units, _unit_of(node, part, decl)).box_at(None)`.
  - `follower_up`: `up = _motion_trsf(node, Shift(tuple(f.vector), frame=f.part.owner)).TranslationPart().Z()`.
  - `_followed`: `unit = _unit(units, _unit_of(node, f.part, decl))`; `base = _unit_of(node, f.rides_on, decl)`; `ub, tb = _unit(units, base), moves.get(rel(node, base.part))`; `lift(s)` returns `_motion_trsf(node, Shift(tuple(s * c for c in rise), frame=f.part.owner))`; `out[rel(node, p)] = move`.
  - `sweep_samples`: `groups = [(_unit_of(node, a, decl), _unit_of(node, b, decl)) for a, b in decl.pairs]`; `turning = {rel(node, unit) for _, motions in decl.steps for unit, motion in motions if _turns(motion)}`; `turning |= {rel(node, p) for f in decl.followers for p in f.moving}`; `moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}`; `_refines(node, x, y, turning)`, `_both_move(node, x, y, moving, bands)` (twice each); the probe's units `None if rel(node, x.part) in bands else _unit(units, x)` (and y).
  - `_both_move` and `_refines`:

    ```python
    def _both_move(node: Built, x: Built, y: Built, moving: set, bands: _Bands) -> bool:
        """Whether the refinement's bound doubles for the pair: both units move, or one is a re-solved belt's band
        (G2b: its points move no faster than its fastest end or wrap, and the other may move too). By path (A1)."""
        kx, ky = rel(node, x.part), rel(node, y.part)
        return (kx in moving and ky in moving) or kx in bands or ky in bands


    def _refines(node: Built, x: Built, y: Built, turning: set) -> bool:
        """Whether the continuous refinement may bisect the pair: neither unit turns at any step."""
        return rel(node, x.part) not in turning and rel(node, y.part) not in turning
    ```
  - `_step_moves`:

    ```python
    moves = {}
    for unit, motion in motions:
        if not isinstance(unit, Part):
            raise EncapsulationError(f"{decl.label} moves {getattr(unit, 'path', unit)}, which is not a part below "
                                     f"{node.part.path}", path=node.part.path, source=decl.source)
        frame = unit
        if isinstance(motion, Spin) and motion.carrier is not None:  # a carried part moves as its carrier
            frame = motion.carrier
            if not isinstance(frame, Part):
                raise EncapsulationError(f"{decl.label} moves {unit.path} with {getattr(frame, 'path', frame)}, "
                                         f"which is not a part below {node.part.path}",
                                         path=node.part.path, source=decl.source)
        moves[rel(node, unit)] = _motion_trsf(node, motion, _unit_of(node, frame, decl))
    return moves
    ```
    (its docstring: "by path below `node` (A1)" for "by unit name").
  - `rides_hint`: `name = short_name(still.part)` and `{short_name(mover.part)}` in place of the paths' last components.
  - `_still_and_mover`: `moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}`; `units = {b.part.path: b for b in _walk(node)}`; the two tests read `rel(node, a.part) in moving` (and b's).
  - `_as_built_hint`: `list {short_name(pair[0].part)} in rides=`.
  - `_broken` and `_sweep_with_bands`: the belts named `short_name(b)`; a follower's travel by `followed = {f.part.path: short_name(f.part) for f in decl.followers}` and `{followed.get(path, path)} travels ...` in place of `path.rsplit('.', 1)[-1]`.
  - `_across`: `for unit in _units(_unit_of(node, part, decl)):`.
  - `_grid_sweep`: drop its local `short_name` import; `move = _motion_trsf(node, Shift(tuple(grid.across.vector), frame=grid.across.part.owner)).TranslationPart()`.

- [ ] **Step 5: Belts by path.** `src/aicad/kernel/belts.py`: import `from aicad.kernel.units import frame_of, rel`; in `wrap_frame` and `end_exits`, `trsf = None if moves is None else moves.get(rel(node, port.owner))`; in `belt_direction` (its `along` now a `Shift` with its frame, or a direction):

```python
    frame = frame_of(node, along)  # A1: a slide's direction is in its own assembly's axes
    along = tuple(getattr(along, "vector", along))
    u = along
    if frame.placement is not None:  # the frames are placed: the slide's direction too
        moved = gp_Dir(*u).Transformed(frame.placement)
        u = (moved.X(), moved.Y(), moved.Z())
```

- [ ] **Step 6: The pin.** `tests/kernel/test_rigid_sweep.py`, `test_a_sweep_that_moves_a_part_not_its_child_is_encapsulation`:

```python
    assert sweep.status == "fail" and sweep.code == "encapsulation" and "is not a part of moves" in sweep.message
```

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/mech/test_a1_turns.py tests/kernel/test_rigid_sweep.py tests/mech/test_turns.py tests/mech/test_slide.py tests/mech/test_swing.py tests/mech/test_two_axes.py tests/mech/test_belt_motion.py tests/mech/test_lead_screw.py tests/mech/test_train.py tests/mech/test_band_faces.py tests/mech/test_rack.py tests/mech/test_planetary.py tests/mech/test_worm.py tests/reach/test_g2b_reach.py tests/test_plotter_axis.py -q`
Expected: PASS (about 5 minutes: the gearbox's and the plotter axis' sweeps).

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/kits/mech/checks.py src/aicad/kernel/measure.py src/aicad/kernel/belts.py \
  tests/mech/test_a1_turns.py tests/kernel/test_rigid_sweep.py
git commit -m "A1 Task 4: turns through exported motions (units the leaves below, moves by path, a sub-assembly's motion in its own axes)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 5: belt_ok, drives, sag and lifts through exports (model: opus)

**Files:**
- Modify: `src/aicad/kits/mech/belt_checks.py` (`belt_ok` unwraps exports; named by `short_name`), `src/aicad/kits/mech/sizing.py` (`drives`, `sag`, `lifts` unwrap exports).
- Modify: `src/aicad/kernel/measure.py` (new `_home`, `_reported`; the `Drives`/`Sag`/`Lifts` and `BeltRule` dispatch in `_run_one`).
- Modify: `src/aicad/kernel/belt_checks.py` (`tensioner_moves`, `_stroke` by path and frame), `src/aicad/kernel/sizing.py` (`_racking`, `measure_drives` by frame; `measure_lifts` by path).
- Create: `tests/mech/test_a1_sizing.py`.
- Run also: `tests/mech/test_sizing.py`, `tests/mech/test_belt_ok.py`, `tests/mech/test_belt.py`, `tests/mech/test_belt_motion.py`, `tests/mech/test_swing.py`, `tests/structure/test_belt_frame.py`, `tests/test_plotter_axis.py`, `tests/test_g2b_discovery.py`.

**Interfaces:**
- *Consumes:* Task 1's `export_target`; Task 2's `_child`, `_unit_of`, `rel`, `frame_of`, `short_name`; Task 4's paths in `_followed`.
- *Produces:* `_home(node, part, decl) -> Built` (the assembly holding `part`, after `_child`'s export check) and `_reported(node, result) -> CheckResult` (the result's `path` the checking part's, its `local_location` in its frame) in `kernel.measure`. Task 7 sends `belt_ok`'s frame rule to the flat view instead of `_home`.

Decision 9 holds the why.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_a1_sizing.py`:

```python
"""belt_ok, drives, sag and lifts through exports (A1 spec §4): each measured in the sub-assembly holding the motion
(its axes, its supports), turned 90deg in a holder, reads as it does when the sub-assembly checks itself, and is
reported at the holder."""
import pytest

from aicad import Assembly, N, build, deg, g, kg, mm
from aicad.kits import mech
from tests.mech.test_belt_motion import Axis as BeltAxis
from tests.mech.test_sizing import Lift, RailedAxis, Rail

ACCEL = RailedAxis.accel


class Exported(RailedAxis):
    """The railed axis exporting its motor, belt and drive train; its own drives check kept."""

    def build(self):
        super().build()
        self.drive = self.train()
        for name in ("motor", "belt", "drive"):
            self.port(name, getattr(self, name))


class Holder(Assembly):
    def build(self):
        self.axis = Exported().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.drives(self.axis.motor, self.axis.drive, accel=ACCEL, speed=RailedAxis.speed, friction=1.2 * N)


def test_drives_through_an_exported_train_reads_as_the_axis_itself():
    checks = build(Holder()).checks
    [mine] = [c for c in checks if c.path == "holder" and c.name.startswith("drives")]
    [theirs] = [c for c in checks if c.path == "holder.axis" and c.name.startswith("drives")]
    assert mine.status == theirs.status == "pass", (mine.message, theirs.message)
    assert mine.name == "drives(axis.motor)" and mine.message == theirs.message
    assert mine.measured.value == pytest.approx(theirs.measured.value, rel=1e-12)


class ExportedRail(Rail):
    def build(self):
        super().build()
        self.port("rod", self.rod)


class ExportedLift(Lift):
    def build(self):
        super().build()
        self.port("servo", self.servo)


def test_sag_through_an_exported_rod_reads_its_span_from_the_rails_blocks():
    class Rails(Assembly):
        def build(self):
            self.rail = ExportedRail().at(0 * mm, 0 * mm, 50 * mm, turn=90 * deg)

        def checks(self):
            yield mech.sag(self.rail.rod, 1.0197 * kg, share=2, name="mine")

    checks = build(Rails()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.name == "from its supports"]
    assert mine.path == "rails" and mine.message == theirs.message, mine.message
    assert next(i.value for i in mine.inputs if i.name == "span").value == pytest.approx(380.0, abs=0.01)


def test_lifts_through_an_exported_servo():
    class Carried(Assembly):
        def build(self):
            self.lift = ExportedLift()

        def checks(self):
            yield mech.lifts(self.lift.servo, 30 * g, arm=12 * mm, name="mine")

    checks = build(Carried()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.path == "carried.lift" and c.name.startswith("lifts")]
    assert mine.status == theirs.status and mine.message == theirs.message, mine.message


def test_belt_ok_through_an_exported_belt_and_travel_reads_each_rule_as_the_axis_does():
    class Own(BeltAxis):
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    class Exporting(BeltAxis):
        def build(self):
            super().build()
            self.port("travel", self.slide())
            self.port("belt", self.belt)

    class Holder2(Assembly):
        def build(self):
            self.axis = Exporting().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield from mech.belt_ok(self.axis.belt, slide=self.axis.travel)

    own = {c.name.split(": ")[1]: c for c in build(Own()).checks if c.name.startswith("belt_ok")}
    mine = {c.name.split(": ")[1]: c for c in build(Holder2()).checks if c.path == "holder2"}
    assert sorted(own) == sorted(mine) and len(mine) == 11
    for rule, c in mine.items():
        assert c.name == f"belt_ok(axis.belt): {rule}"
        assert (c.status, c.warns, str(c.measured)) == (own[rule].status, own[rule].warns, str(own[rule].measured)), \
            (rule, c.message, own[rule].message)
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/mech/test_a1_sizing.py -q`
Expected: FAIL: `belt_ok slide is the mech.Slide the belt's clamps ride on, got ...` (a motion port given), and the drives, sag and lifts checks measured at the holder, not in the sub-assembly holding their motion, so they fail or read differently from the sub-assembly's own.

- [ ] **Step 3: The kit takes exports.** `src/aicad/kits/mech/sizing.py`: in `drives`, after `source = caller_source()`,

```python
    from aicad.core.part import export_target

    motor, load, via = export_target(motor), export_target(load), export_target(via)  # A1: through exports
```

in `sag`, `rod, load = export_target(rod), export_target(load)`; in `lifts`, `servo, load = export_target(servo), export_target(load)` (each with the same import and comment). `src/aicad/kits/mech/belt_checks.py`: import `short_name` with `BeltRule, check_part`; in `belt_ok`, after `source = caller_source()`,

```python
    from aicad.core.part import export_target

    belt, slide = export_target(belt), export_target(slide)  # A1: a sub-assembly's belt and travel, exported
```

and each rule's name `f"belt_ok({short_name(belt)}): {rule}"`.

- [ ] **Step 4: Measured where the mechanism is.** `src/aicad/kernel/measure.py`, after `_run_one`:

```python
def _home(node: Built, part, decl: Declaration) -> Built:
    """Where a mechanism's check is measured (A1): the assembly holding `part` (a motor, a rod, a servo, a belt, named
    directly or through its export: `_child` refuses an unexported one), whose own children its motion and belt are;
    `node` itself for a direct child."""
    _child(node, part, decl)
    holder = part.owner
    return node if holder is node.part else _unit_of(node, holder, decl)


def _reported(node: Built, result: CheckResult) -> CheckResult:
    """A result measured in a sub-assembly (`_home`) reported at the checking part, its location in its frame."""
    if result.path == node.part.path:
        return result
    local = None if result.location is None or result.local_location is None else node.to_local(result.location)
    return dataclasses.replace(result, path=node.part.path, local_location=local)
```

In `_run_one`, the engineering checks' branch:

```python
            home = _home(node, getattr(decl, {"Drives": "motor", "Sag": "rod", "Lifts": "servo"}[type(decl).__name__]),
                         decl)
            reader = _MASS.get() or MassReader(node, profile)
            fn = {"Drives": measure_drives, "Sag": measure_sag, "Lifts": measure_lifts}[type(decl).__name__]
            return _reported(node, fn(home, decl, reader))
```

and the `BeltRule` branch:

```python
            home = _home(node, decl.belt, decl)
            return _reported(node, measure_belt_rule(home, decl, profile, declared or [],
                                                     _MASS.get() or MassReader(node, profile)))
```

- [ ] **Step 5: Their kernels by path and frame.** `src/aicad/kernel/belt_checks.py`: import `from aicad.kernel.units import frame_of, rel`; `tensioner_moves` returns `{rel(node, p): move for p in slide.moving}`; in `_stroke`, `along = placed_direction(frame_of(node, slide), slide.vector)` and `found[p] = _solved_at(node, belt, {rel(node, q): move for q in slide.moving}, p)`. `src/aicad/kernel/sizing.py`: import `from aicad.kernel.units import frame_of, rel`; `_racking`'s `v = placed_direction(frame_of(node, slide), slide.vector)`; `measure_drives`' `up = placed_direction(frame_of(node, slide), slide.vector)[2]`; `measure_lifts`' `rest = {rel(node, m): _motion_trsf(node, swing.rotate(swing.lo)) for m in swing.moving}`.

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/mech/test_a1_sizing.py tests/mech/test_sizing.py tests/mech/test_belt_ok.py tests/mech/test_belt.py tests/mech/test_belt_motion.py tests/mech/test_swing.py tests/structure/test_belt_frame.py tests/test_plotter_axis.py tests/test_g2b_discovery.py -q`
Expected: PASS.

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/kits/mech/belt_checks.py src/aicad/kits/mech/sizing.py src/aicad/kernel/measure.py \
  src/aicad/kernel/belt_checks.py src/aicad/kernel/sizing.py tests/mech/test_a1_sizing.py
git commit -m "A1 Task 5: belt_ok, drives, sag and lifts through exports, measured in the sub-assembly holding the motion

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: reach through exports (model: opus)

**Files:**
- Modify: `src/aicad/kernel/access.py` (import `rel`, `resolve`, `units as _units_of`; `_port_owner`; `_heads`; `_seat`; `_name`; `_bodies`; `_moved_belts`; `_left_out`; `_reach`'s rides hint).
- Create: `tests/reach/test_a1_reach.py`.
- Edit (pins, A1: the refusal names the export to add): `tests/reach/test_reach.py` (`test_a_grandchilds_port_is_refused`, `test_a_grandchilds_holes_are_refused_by_reach_by_name`).
- Run also: `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_e1_reach.py`, `tests/reach/test_probe.py`, `tests/reach/test_tools.py`, `tests/test_plotter_axis.py`.

**Interfaces:**
- *Consumes:* Task 1's `port_origin`; Task 2's `rel`, `resolve`, `units`, `short_name`; Task 3's `_holder` through exports; Task 4's `_step_moves` by path.
- *Produces:* reach's obstacles are the units below the checking part (`kernel.units.units`), keyed by path: `moves`, `without` and the bands by that key. A port target moves with the part its origin is on (`port_origin(target).owner`). A part in the way is named by `short_name` (its path from the checking part).

Decisions 3 and 6 hold the why.

- [ ] **Step 1: Write the failing tests.** `tests/reach/test_a1_reach.py`:

```python
"""reach through exports (A1 spec §4): an exported part's screws reached from the machine above it, the part in the
way named by its path; at= a position of an exported motion, moved in its own assembly's axes; without= an exported
part."""
from aicad import Assembly, build, deg, mm, reach
from aicad.kits import mech
from tests.reach.test_g2b_reach import Block, Roof


class Covered(Assembly):
    """A block's M3 pilot under a roof 10mm over it, the roof on a slide along its x; all three exported."""

    def build(self):
        self.block = Block()
        self.cover = Roof()
        self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))
        for name in ("block", "cover", "lid"):
            self.port(name, getattr(self, name))


def _reach(declare):
    class Bench(Assembly):
        def build(self):
            self.box = Covered().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield declare(self)

    [c] = [c for c in build(Bench()).checks if c.name.startswith("reach")]
    return c


def test_the_cover_inside_the_box_blocks_and_is_named_by_its_path():
    c = _reach(lambda b: reach(b.box.block.holes))
    assert c.status == "fail" and c.code == "tool-blocked", c.message
    assert c.name == "reach(box.block.holes)" and "is blocked by box.cover" in c.message, c.message


def test_at_a_position_of_the_boxs_own_slide_clears_it():
    c = _reach(lambda b: reach(b.box.block.holes, at=b.box.lid.to(60 * mm)))
    assert c.status == "pass" and c.name == "reach(box.block.holes) at box.cover at 60mm", c.name
    assert "1 screw reachable at box.cover at 60mm" in c.message, c.message


def test_without_the_exported_cover_it_passes():
    c = _reach(lambda b: reach(b.box.block.holes, without=[b.box.cover]))
    assert c.status == "pass" and c.name == "reach(box.block.holes) without box.cover", c.name
    assert "without box.cover" in c.message, c.message
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/reach/test_a1_reach.py -q`
Expected: FAIL: the box is one unit, so the cover in it is never moved by `at=` nor left out by `without=`, and the part in the way is named "box".

- [ ] **Step 3: Implement.** `src/aicad/kernel/access.py`:
  - imports: `from aicad.kernel.units import rel, resolve, units as _units_of`.
  - `_port_owner`:

    ```python
    def _port_owner(node, decl, target: Port):
        """The placed part holding port `target`: a direct child, or the part a forwarded port's origin is on, or a
        part exported up to a direct child (A1); else refused, as `_holder` refuses holes (review I1: a grandchild's
        port was checked where it was built, whatever `at=` moved)."""
        from aicad.core.part import port_origin

        part = port_origin(target).owner  # A1: a forwarded port moves with the part that holds it
        owner = node.children.get(part.name) if part is not None and part.owner is node.part else None
        if owner is None and part is not None and part.owner is not None and target.owner is not node.part:
            owner = resolve(node, part, decl, named=target.owner.owner is not node.part)
        if owner is None:
            raise EncapsulationError(
                f"the reach port {target.owner.path}.{target.name} is not a port of a direct child of {node.part.path}: "
                f"reach takes a direct child's port (self.coupler.set_a), declared in the checks() of the assembly "
                f"holding it" + ADDRESSING, path=node.part.path, source=decl.source)
        return owner
    ```
  - `_heads`: both `t = moves.get(...)` read `t = moves.get(rel(node, owner.part))`.
  - `_seat`: `others = [u for k, u in _units_of(node).items() if u is not owner and u.part.kind != "tool" and k not in without and u.solids()]`; `t = moves.get(rel(node, unit.part))`.
  - `_name`:

    ```python
    def _name(unit) -> str:
        """A part in the tool's way as a message names it: by its path from the checking part (A1: `y.bed`)."""
        from aicad.checks import short_name

        return short_name(unit.part)
    ```
  - `_bodies` (its docstring: "every unit below `node` (A1: a sub-assembly's parts one by one), by path"):

    ```python
    out = []
    for key, unit in _units_of(node).items():
        if unit.part.kind == "tool" or not unit.solids() or key in without:
            continue
        if bands is not None and key in bands:
            fresh, t = bands.placed(key, moves, ("step", 0))
            out.append((fresh.built, fresh.shape, _box(fresh.shape), t))
            continue
        t = moves.get(key)
        out.append((unit, unit.shape, _box(unit.shape), t))
    return out
    ```
  - `_moved_belts`: `return [u.part for u in _units_of(node).values() if isinstance(u.part, Belt) and any(rel(node, p) in moves for p in (*u.part.wrap_parts, *u.part.end_owners))]`.
  - `_left_out`: `names.update(unit.children if hasattr(p, "instances") else (rel(node, unit.part),))` (a pattern's group is already keyed by path, Task 2).
  - `_reach`'s hint: `hint = rides_hint(hit.unit, [u for k, u in _units_of(node).items() if k in moves], decl.at.label)`.

- [ ] **Step 4: The pins.** `tests/reach/test_reach.py`: in `test_a_grandchilds_port_is_refused`, the second assert becomes

```python
    # A1: the refusal names the export to add
    assert 'rig.head.coupler is inside head, which does not export it: add self.port("coupler", self.coupler) in ' \
           'Head.build()' in check.message, check.message
```

and in `test_a_grandchilds_holes_are_refused_by_reach_by_name`,

```python
    # A1: the refusal names the export to add
    assert 'add self.port("plate", self.plate) in Head.build()' in check.message, check.message
    assert "screw_fits" not in check.message, check.message
```

(the `(aicad help addressing)` endings stand).

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/reach/test_a1_reach.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/reach/test_e1_reach.py tests/reach/test_probe.py tests/reach/test_tools.py tests/test_plotter_axis.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/kernel/access.py tests/reach/test_a1_reach.py tests/reach/test_reach.py
git commit -m "A1 Task 6: reach through exports (obstacles the units below, at= and without= by path)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: holds through exports: the structure kernel on a flat view (model: opus)

**Files:**
- Modify: `src/aicad/kernel/evaluate.py` (`Built.unit`, `Built.whole`; `Built.moved` passes them on).
- Modify: `src/aicad/kernel/units.py` (`_below` reads a view's `whole`, else searches; `_search`; `_VIEWS`, `uname`, `view`, `unit_of`).
- Modify: `src/aicad/kernel/connections.py` (`screws`, `contacts`, `touch` by `uname`; `_joined` by `unit_of` over `_assemblies` (new)).
- Modify: `src/aicad/kernel/members.py` (`build_member`'s member name by `uname`).
- Modify: `src/aicad/kernel/loads.py` (`child_of` by `unit_of`; `drive_forces` by frame).
- Modify: `src/aicad/kernel/structure.py` (`_supports`' names; `measure_holds`' path; `frame_path`'s given path).
- Modify: `src/aicad/kernel/measure.py` (`run_checks` sets `_VIEWS`; the `Holds` dispatch checks the path and supports for export and measures on the view; `belt_ok`'s frame rule on the view).
- Create: `tests/structure/test_a1_holds.py`.
- Run also: `tests/structure/test_holds.py`, `tests/structure/test_loads.py`, `tests/structure/test_supports.py`, `tests/structure/test_members.py`, `tests/structure/test_joints.py`, `tests/structure/test_laps.py`, `tests/structure/test_tabs.py`, `tests/structure/test_split.py`, `tests/structure/test_belt_frame.py`, `tests/structure/test_probe_frame.py`, `tests/mech/test_a1_sizing.py`, `tests/test_plotter_axis.py`, `tests/test_e1_discovery.py`.

**Interfaces:**
- *Consumes:* Task 2's `units`, `rel`, `_below`, `resolve`; Task 5's `_home`, `_reported`.
- *Produces:* the Task 7 rows. `view(node)` is a `Built` with `node`'s part, body and placement, its children `node`'s units keyed by path, each a copy (`dataclasses.replace`) with `unit` set to that path; `whole` is `node`; made once per `run_checks` (`_VIEWS`). `uname(b)` is `b.unit or b.part.name`. `unit_of(node, part)` is the key of the unit that is `part` or holds it (walking up its owners), or None. The structure kernel's names (`Graph.kids`, members, joints, loads' holders) are these keys.

Decision 10 holds the why; Measured 4 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/structure/test_a1_holds.py`:

```python
"""holds through exports (A1 spec §4): the help's tower on its base, the tower inside a sub-assembly that exports it,
the base at the machine's level: the path, its joint across the two levels, the load on an exported part's port and
the support read as the flat stand's; an unexported path part is refused naming the port to add."""
import sys
import types

import pytest

from aicad import Assembly, Load, N, Support, build, deg, holds, mm
from aicad.profile import Profile
from aicad.structure.help import STRUCTURE_EXAMPLE

PETG = Profile(process="fdm", material="petg")


@pytest.fixture(scope="module")
def example():
    module = types.ModuleType("a1_tower")
    exec(compile(STRUCTURE_EXAMPLE, "a1_tower.py", "exec"), module.__dict__)
    sys.modules["a1_tower"] = module
    yield module
    del sys.modules["a1_tower"]


def _holds(result):
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


def test_holds_across_two_levels_reads_as_the_flat_stand(example):
    class Mast(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("tower", self.tower)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Mast()

        def checks(self):
            yield holds(self.mast.tower, self.base, loads=Load(self.mast.tower.top, (-10 * N, 0 * N, 0 * N),
                                                                 kind="short"),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    flat, nested = _holds(build(example.Stand(), PETG)), _holds(build(Site(), PETG))
    assert nested.status == flat.status == "pass", (nested.message, flat.message)
    assert nested.name == "holds(mast.tower, base)"
    assert nested.measured.value == pytest.approx(flat.measured.value, rel=1e-9)
    assert nested.message.replace("mast.tower", "tower") == flat.message, (nested.message, flat.message)


def test_an_unexported_path_part_is_refused_naming_the_port(example):
    class Quiet(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Quiet()

        def checks(self):
            yield holds(self.mast.tower, self.base, loads=Load(self.base.end, (0 * N, 0 * N, -1 * N)),
                        supports=Support(self.base.end, "fixed"))

    c = _holds(build(Site(), PETG))
    assert c.status == "fail" and c.code == "encapsulation"
    assert 'add self.port("tower", self.tower) in Quiet.build()' in c.message, c.message
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/structure/test_a1_holds.py -q`
Expected: FAIL: `KeyError: 'tower'` or "the path is not connected" (the structure kernel looks the tower up among the site's direct children), and the unexported tower is not refused.

- [ ] **Step 3: The view.** `src/aicad/kernel/evaluate.py`, `Built`'s last fields:

```python
    # A1: the name a check's flat view gives this node (`kernel.units.view`: its path below the checking node)
    unit: str | None = None
    # A1: a flat view's node as evaluated, whose children are the direct children (`kernel.units.view`)
    whole: "Built | None" = None
```

and `Built.moved` passes `self.unit, self.whole,` after `self.points,`.

`src/aicad/kernel/units.py`: `import dataclasses` and `from contextvars import ContextVar` at the top; `_below` starts with `node = node.whole or node  # a flat view: by name through the tree as evaluated` and, where a name is missing, `return _search(node, part)`; after it,

```python
def _search(node: Built, part) -> Built | None:
    """The placed node of `part` anywhere below `node`, by identity."""
    for c in node.children.values():
        if c.part is part:
            return c
        found = _search(c, part)
        if found is not None:
            return found
    return None
```

and at the end of the module:

```python
# `run_checks`' flat views: id(node) -> (node, view), made once per run (`kernel.measure`), else fresh
_VIEWS: ContextVar[dict | None] = ContextVar("aicad_units_views", default=None)


def uname(b: Built) -> str:
    """A unit's name in a flat view (`view`: its path below the checking node), else its part's own name."""
    return b.unit or b.part.name


def view(node: Built) -> Built:
    """`node` seen flat (A1 spec §3): its children are its units (`units`), keyed by path and named so (`uname`); its
    own part, body and placement; `whole` the node as evaluated. The structure kernel, written over direct children,
    reads a machine of sub-assemblies through it."""
    store = _VIEWS.get()
    if store is not None and id(node) in store:
        return store[id(node)][1]
    kids = {k: dataclasses.replace(b, unit=k) for k, b in units(node).items()}
    out = dataclasses.replace(node, children=kids, whole=node)
    if store is not None:
        store[id(node)] = (node, out)
    return out


def unit_of(node: Built, part) -> str | None:
    """The key of `node`'s unit (a flat view's, or a direct child's) that is `part` or holds it, else None."""
    p = part
    while p is not None:
        k = rel(node, p) if p is not node.part else None
        if k is not None and k in node.children:
            return k
        p = _owner(p)
    return None
```

- [ ] **Step 4: The structure kernel names units.** `src/aicad/kernel/connections.py`: import `from aicad.kernel.units import uname, unit_of`;
  - `screws`: `na, nb = uname(a), uname(b)` and `return [s for s in _chained(_bores({na: a, nb: b})) if {s.a, s.b} == {na, nb}]`;
  - `contacts`: `Contact(uname(a), uname(b), ...)`; `touch`: `Touch(uname(a), uname(b), ...)`;
  - `_joined`: its local `child_of(part)` returns `unit_of(node, part)`, and its loop reads `for j in (j for part in _assemblies(node) for j in part.joints):`, with, after it,

    ```python
    def _assemblies(node: Built) -> list:
        """The parts whose joints join `node`'s children: its own, and in a flat view (A1) the sub-assemblies its
        units came from."""
        out, seen = [node.part], {id(node.part)}
        for b in node.children.values():
            p = b.part.__dict__.get("_owner")
            while p is not None and p is not node.part and id(p) not in seen:
                seen.add(id(p))
                out.append(p)
                p = p.__dict__.get("_owner")
        return out
    ```

  `src/aicad/kernel/members.py`: import `uname`; `m = Member(uname(b) or b.part.path, b, axis, ...)`.

  `src/aicad/kernel/loads.py`: import `frame_of`;

  ```python
  def child_of(node: Built, part) -> str | None:
      """The name of `node`'s child that is `part` or holds it (A1: a flat view's unit, by path)."""
      from aicad.kernel.units import unit_of

      return unit_of(node, part)
  ```

  and `drive_forces`' `v = np.asarray(placed_direction(frame_of(node, slide), slide.vector), float)`.

  `src/aicad/kernel/structure.py`:
  - `_supports`: `names = ([child_of(node, i) for i in s.target.instances] if hasattr(s.target, "instances") else [child_of(node, s.target)])`;
  - `measure_holds`: `from aicad.kernel.loads import child_of` and `path = [child_of(node, p) for p in decl.path]  # A1: `node` is the checking node's flat view` (the `_child` call moves to `kernel.measure`);
  - `frame_path`: `return [child_of(node, p) for p in x.path], "", x`.

- [ ] **Step 5: Dispatch.** `src/aicad/kernel/measure.py`: `run_checks` sets `_VIEWS` beside `_GRAPHS`:

```python
    from aicad.kernel.units import _VIEWS

    views_token = _VIEWS.set({})
    ...
    finally:
        ...
        _VIEWS.reset(views_token)
```

the `Holds` branch of `_run_one`:

```python
            from aicad.kernel.units import view

            for p in decl.path:  # A1: each named part a direct child or exported (the supports' parts too)
                _child(node, p, decl)
            for s in decl.supports:
                _child(node, s.target.owner if isinstance(s.target, Port) else s.target, decl)
            return measure_holds(view(node), decl, profile, declared or [], _MASS.get() or MassReader(node, profile))
```

and the `BeltRule` branch:

```python
            from aicad.kernel.units import view

            home = _home(node, decl.belt, decl)
            if decl.rule == "frame":  # A1: its loop may close through the checking part (a holds of it, its base)
                home = view(node)
            return _reported(node, measure_belt_rule(home, decl, profile, declared or [],
                                                     _MASS.get() or MassReader(node, profile)))
```

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/structure/test_a1_holds.py tests/structure/test_holds.py tests/structure/test_loads.py tests/structure/test_supports.py tests/structure/test_members.py tests/structure/test_joints.py tests/structure/test_laps.py tests/structure/test_tabs.py tests/structure/test_split.py tests/structure/test_belt_frame.py tests/structure/test_probe_frame.py tests/mech/test_a1_sizing.py tests/test_plotter_axis.py tests/test_e1_discovery.py -q`
Expected: PASS.

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/kernel/evaluate.py src/aicad/kernel/units.py src/aicad/kernel/connections.py \
  src/aicad/kernel/members.py src/aicad/kernel/loads.py src/aicad/kernel/structure.py src/aicad/kernel/measure.py \
  tests/structure/test_a1_holds.py
git commit -m "A1 Task 7: holds and belt_ok's frame rule through exports, on the checking part's flat view

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 8: The sliding joint in holds (model: opus)

**Files:**
- Modify: `src/aicad/kernel/connections.py` (`Slid` (new), `_rides`, `_slid`, `sliding` (new); `Link.slides`; `Graph.link`; `_coaxial` returns the radius too; `slides` removed).
- Modify: `src/aicad/kernel/loads.py` (`entry`), `src/aicad/kernel/frame_model.py` (`build_model`: attach points and bonds).
- Modify: `src/aicad/kernel/structure.py` (`_through_bearings`, `_slide_rating` (new); `measure_holds`' links and not-connected message; the readings' tag filter; the verdict's bond loop; `_found`'s kinds; the summary's count; `_sliding` removed).
- Modify: `src/aicad/structure/help.py` (a "Sliding joints" section; the Limits' old sentence removed).
- Create: `tests/structure/test_a1_sliding.py`.
- Edit (pin, A1: the sliding fit now joins the path, so the check says what holds it instead): `tests/structure/test_supports.py` (`test_a_path_broken_at_a_sliding_fit_says_so` becomes `test_a_rod_in_a_slide_bore_joins_the_path`).
- Run also: `tests/structure/test_supports.py`, `tests/structure/test_holds.py`, `tests/structure/test_loads.py`, `tests/structure/test_members.py`, `tests/structure/test_joints.py`, `tests/structure/test_laps.py`, `tests/structure/test_tabs.py`, `tests/structure/test_split.py`, `tests/structure/test_belt_frame.py`, `tests/structure/test_probe_frame.py`, `tests/structure/test_a1_holds.py`, `tests/test_plotter_axis.py`, `tests/test_e1_discovery.py`.

**Interfaces:**
- *Consumes:* Task 7's `uname`, the flat view; E1's `Touch`, `Link`, `Graph`, `Tie`, `Model.bonds` (`(kind, a, b, tie, what, only)`, `only` a bound or None), `Path.info`, `d.safety`, `d.cite`, `_sc`, `_n`, `parts.drive_data.LM8UU_DYNAMIC` (a `Sourced` 265N: its `.value` is N).
- *Produces:* the Task 8 row. A `Link` has `slides` (a list of `Slid`, possibly empty) after `jointed`; `sliding(a, b)` is that list for a rod in a slide bore; a linear bearing's touch on its rod becomes `[_slid(...)]` and its `touch` None. A sliding joint's bonds are two per joint, kind `"slide"`, held `(1, 2, 4, 5)` with `only="rigid"` and `(1, 2)` with `only="pinned"`. Its reading is an input named `"<a>–<b> sliding (<case>, <bound>)"` (a printed bore) or `"<a>–<b> sliding on <bearing> (<case>, <bound>)"`.

Decisions 11 to 14 hold the why; Measured 5 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/structure/test_a1_sliding.py`:

```python
"""The sliding joint in holds (A1 spec §5, §9.2): a carriage on two rods, in slide bores or on LM8UU, carries its
weight through the rods to the end blocks and the base; a sliding joint holds force and moment across its rod and
nothing along it; an LM8UU is rated against its catalogue load, a printed bore by its bearing."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Load, N, Part, Pose, build, hole, mm, xyz
from aicad.parts import LinearBearing, Rod
from aicad.profile import Profile
from aicad.structure import Support, holds

PETG = Profile(process="fdm", material="petg")


class Base(Part):
    def build(self):
        self.plate = Box(240 * mm, 60 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
        self.port("sole", self.under)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=x, y=y) for x in (-105 * mm, 105 * mm) for y in (-20 * mm, 20 * mm)]
                            ).through(self.under)


class End(Part):
    fit = "press"

    def build(self):
        self.block = Box(16 * mm, 60 * mm, 40 * mm)
        self.side = Datum.frame(at=(-8 * mm, 0 * mm, 0 * mm), normal="-x")
        self.front = Holes(hole.bore(8 * mm, fit=self.fit), at=[xyz(y=-15 * mm, z=25 * mm)]).through(self.side)
        self.back = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=15 * mm, z=25 * mm)]).through(self.side)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y) for y in (-20 * mm, 20 * mm)]
                             ).through(self.block.bottom)


class Floating(End):
    fit = "slide"


class SlidCarriage(Part):
    def build(self):
        self.body = Box(40 * mm, 50 * mm, 20 * mm).at(0 * mm, 0 * mm, 15 * mm)
        self.side = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
        self.bores = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]
                           ).through(self.side)
        self.top_block = Box(40 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 35 * mm)  # a heavy top
        self.port("top", self.top_block.top)


class BearingCarriage(Part):
    def build(self):
        self.body = Box(40 * mm, 50 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        self.side = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
        self.pockets = Holes(hole.bore(15 * mm, fit="press"), at=[xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]
                             ).through(self.side)
        self.top_block = Box(40 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 37 * mm)
        self.port("top", self.top_block.top)


class Axis(Assembly):
    """A carriage on two 8mm rods between two end blocks screwed to a base: the front rod pressed in the left block,
    the rest in slide bores (the guide-rods rule); the carriage in slide bores of its own, or (`bearings_too`) on two
    LM8UU pressed in it, one on each rod; its weight held where the base is."""

    bearings_too = False
    load = None  # a short push down on the carriage's top, N

    def build(self):
        self.base = Base()
        self.left = End().at(-105 * mm, 0 * mm, 0 * mm)
        self.right = Floating().at(105 * mm, 0 * mm, 0 * mm)
        self.rods = Rod(8 * mm, length=226 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-113 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        if self.bearings_too:
            self.carriage = BearingCarriage()
            self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-12 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        else:
            self.carriage = SlidCarriage()

    def checks(self):
        loads = "weight" if self.load is None else Load(self.carriage.top, (0 * N, 0 * N, -self.load * N),
                                                         kind="short")
        yield holds(self.carriage, self.rods, self.left, self.right, self.base, loads=loads,
                    supports=Support(self.base.sole, "fixed"))


class Bearings(Axis):
    bearings_too = True


class Bearings(Axis):
    bearings_too = True


def _holds(cls, **attrs):
    [c] = [c for c in build(type(cls.__name__, (cls,), attrs)(), PETG).checks if c.name.startswith("holds")]
    return c


@pytest.mark.parametrize("cls, rides", [(Axis, "carriage–rods[0] sliding (the weight, rigid)"),
                                        (Bearings, "carriage–rods[0] sliding on bearings[0] (the weight, rigid)")])
def test_the_carriages_weight_reaches_the_end_blocks_and_the_base(cls, rides):
    c = _holds(cls)
    assert c.passed and "5 sliding joints" in c.message, c.message
    assert "not connected" not in c.message
    names = [i.name for i in c.inputs]
    assert rides in names, names
    for block in ("left", "right"):  # each end block's two screws into the base carry part of it
        assert any(n.startswith(f"base–{block} (2 M3) (the weight, rigid)") for n in names), names


def test_an_lm8uu_is_rated_against_its_catalogue_load():
    ok = _holds(Bearings)
    [line] = [i for i in ok.inputs if i.name == "carriage–rods[0] sliding on bearings[0] (the weight, rigid)"]
    assert "against an LM8UU's dynamic load rating 265N (THK" in line.source
    over = _holds(Bearings, load=1200)
    assert not over.passed and "over an LM8UU's dynamic load rating 265N (THK)" in over.message, over.message


def test_a_printed_bore_is_rated_by_its_bearing():
    ok = _holds(Axis)
    [line] = [i for i in ok.inputs if i.name == "carriage–rods[0] sliding (the weight, rigid)"]
    assert "against its bore's bearing" in line.source and "on 8 x 40mm, / SF 4" in line.source, line.source
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/structure/test_a1_sliding.py -q`
Expected: FAIL: "the path is not connected: carriage joins none of ...".

- [ ] **Step 3: Find them.** `src/aicad/kernel/connections.py`: `from dataclasses import dataclass, field, replace` (as now). `Link` gains its last field:

```python
    slides: list = field(default_factory=list)  # A1: its sliding joints (`Slid`)

    def __bool__(self) -> bool:
        return bool(self.screws or self.contacts or self.touch or self.jointed or self.slides)
```

Replace `slides()` with:

```python
@dataclass(frozen=True)
class Slid:
    """A sliding joint between children `a` and `b` (A1 spec §5): a rod in a slide bore, or a linear bearing on its
    rod. It holds force and moment across its `axis` and nothing along it or about it; `point` the middle of the
    overlap, `length` the overlap along the axis (mm), `d` the rod's diameter (mm), `bearing` the linear bearing's
    name when one carries it (else ""), `spec` its catalogue name (`LM8UU`)."""

    a: str
    b: str
    point: tuple
    axis: tuple
    length: float
    d: float
    bearing: str = ""
    spec: str = ""


def _rides(a: Built, b: Built) -> bool:
    """A linear bearing and a rod, either way round: the bearing slides along it (A1 spec §5)."""
    from aicad.parts import LinearBearing, Rod

    return ((isinstance(a.part, LinearBearing) and isinstance(b.part, Rod))
            or (isinstance(b.part, LinearBearing) and isinstance(a.part, Rod)))


def _slid(a: Built, b: Built, t: Touch) -> Slid:
    """A linear bearing's touch on its rod as the sliding joint it is: its length the bearing's, its d the rod's."""
    from aicad.parts import LinearBearing

    bearing = a if isinstance(a.part, LinearBearing) else b
    spec = bearing.part.spec
    return Slid(t.a, t.b, t.point, t.axis, spec.length.value, spec.bore.value, uname(bearing), spec.name)


def sliding(a: Built, b: Built) -> list[Slid]:
    """The sliding joint between `a` and `b` (A1 spec §5), as a list (empty: none): a rod in a slide bore, coaxial
    cylinders whose radii differ by more than `TOUCH` and at most `SLIDE` (a press bore touches, `touch`)."""
    if touch(a, b) is not None:
        return []
    best = _coaxial(a, b, SLIDE)
    if best is None:
        return []
    length, mid, axis, r = best
    return [Slid(uname(a), uname(b), tuple(float(x) for x in mid), tuple(float(x) for x in axis), float(length),
                 2 * float(r))]
```

`_coaxial`'s best also holds the smaller radius: `best = (hi - lo, oa + (lo + hi) / 2 * da, da, min(ra, r2))` (its docstring: "`(its length, its middle on the axis, the axis, the smaller radius)`"). `SLIDE`'s comment stays. `Graph.link`, where two boxes meet:

```python
            else:
                found = Link(sc, contacts(x, y), touch(x, y), None, sliding(x, y))
                if found.touch is not None and _rides(x, y):  # a linear bearing on its rod slides along it
                    found.touch, found.slides = None, [_slid(x, y, found.touch)]
```

`src/aicad/kernel/loads.py`, `entry`: before its last line, `if link.slides: return np.asarray(link.slides[0].point, float)`; its docstring "else its touch, else its first sliding joint, else its joint's anchor".

- [ ] **Step 4: Tie them.** `src/aicad/kernel/frame_model.py`, `build_model`: after the touch's attach points,

```python
        for s in link.slides:
            attach[a].append(s.point)
            attach[b].append(s.point)
```

after the touch's bond,

```python
        for t in link.slides:  # A1: across its axis, force and (joints rigid) moment; nothing along or about it
            i, k = members[t.a].attach(frame, t.point), members[t.b].attach(frame, t.point)
            for bound, dofs in (("rigid", (1, 2, 4, 5)), ("pinned", (1, 2))):
                model.bonds.append(("slide", t.a, t.b, Tie(i, k, _frame_of(t.axis), dofs, tag=("slide", t)), t,
                                    bound))
```

and the bare joint's condition `if link.jointed is not None and not (link.screws or link.contacts or link.touch or link.slides):`.

- [ ] **Step 5: Read and rate them.** `src/aicad/kernel/structure.py`:
  - in `measure_holds`, after `links = {...}`: `links.update(_through_bearings(g, path, links))`; the not-connected message reads "(no screw, contact, press fit, sliding fit or joint() between them): list the parts between, or join them" (the `_sliding(...)` call and the function `_sliding` go);
  - before `_disconnected`:

```python
def _through_bearings(g, path: list, links: dict) -> dict:
    """A1 (spec §5): a linear bearing off the path (it has no stiffness data), pressed in one path part and riding a
    rod on it, joins the two by a sliding joint at the bearing's middle, along the rod: one per bearing, so two on a
    rod hold its moment as a couple. `(a, b)` in path order -> the `Link` of their sliding joints."""
    from dataclasses import replace

    from aicad.kernel.connections import Link
    from aicad.parts import LinearBearing

    out: dict = {}
    for name, kid in g.kids.items():
        if name in path or not isinstance(kid.part, LinearBearing):
            continue
        holders = [p for p in path if g.link(name, p).touch is not None]
        for r in (p for p in path if g.link(name, p).slides):
            for h in holders:
                if h == r or (h, r) in links or (r, h) in links:
                    continue
                key = (h, r) if path.index(h) < path.index(r) else (r, h)
                out.setdefault(key, Link([], [], None, None))
                out[key].slides += [replace(s, a=key[0], b=key[1]) for s in g.link(name, r).slides]
    return out


def _slide_rating(s, force: float, r, path, profile, fails: list, warns: list, inputs: list, unknown: set) -> None:
    """A sliding joint's reading (A1 spec §5): the force across it against a linear bearing's catalogue rating (an
    LM8UU's dynamic C, THK; another bearing's is `capacity-unknown`), or, a rod in a printed bore, against the bore's
    bearing, its weaker printed side's σ_c over the rod's projected area d x length, / SF (as a contact bears)."""
    from aicad.parts.drive_data import LM8UU_DYNAMIC
    from aicad.structure.joints import _sc

    at = f"({r.case.name}, {r.bound})"
    if s.bearing:
        if s.spec != "LM8UU":
            if force > 1e-6 and id(s) not in unknown:
                unknown.add(id(s))
                warns.append(("capacity-unknown", f"{s.a}–{s.b} carries {_n(force)} by {s.bearing}, a {s.spec} "
                                                  f"({r.case.name}): capacity unknown (no rating in aicad.parts)"))
            return
        cap = LM8UU_DYNAMIC.value  # N
        inputs.append(Input(f"{s.a}–{s.b} sliding on {s.bearing} {at}", Quantity(force, "force"), "derived",
                            f"against an LM8UU's dynamic load rating {_n(cap)} ({d.cite(LM8UU_DYNAMIC.source)})"))
        if force > cap:
            fails.append((1, f"the sliding joint {s.a}–{s.b} on {s.bearing} carries {_n(force)} {at}, over an LM8UU's "
                             f"dynamic load rating {_n(cap)} (THK): a larger bearing, or two farther apart"))
        return
    printed = [x for x in (path.info[s.a][0], path.info[s.b][0]) if isinstance(x, d.Printed)]
    if not printed:
        return
    data = min(printed, key=lambda x: x.compressive.value)
    sf = d.safety(r.case.kind, profile)
    area = s.d * s.length
    allow = data.compressive.value * area / sf.value
    inputs.append(Input(f"{s.a}–{s.b} sliding {at}", Quantity(force, "force"), "derived",
                        f"against its bore's bearing {_n(allow)}: {data.name}'s {data.compressive.value:g}MPa "
                        f"({_sc(data)}) on {s.d:g} x {s.length:.3g}mm, / SF {sf.value:g} ({d.cite(sf.source)})"))
    if force > allow:
        fails.append((1, f"the sliding joint {s.a}–{s.b} bears {_n(force)} on its {s.d:g} x {s.length:.3g}mm bore "
                         f"{at}, over {_n(allow)} ({data.name}'s {data.compressive.value:g}MPa, {_sc(data)}, / SF "
                         f"{sf.value:g}): a longer bore, or a linear bearing"))
```

  - the readings: the tag filter `if not tie.tag or tie.tag[0] not in ("joint", "grip", "contact", "touch", "jointed", "support", "slide"):` and `if tie.tag[0] in ("touch", "jointed", "slide"):` (a slide's tie forces go in `r.bonds` as a touch's do);
  - the verdict's bond loop, before the touch's `capacity-unknown` branch:

```python
            elif kind == "slide":  # A1: a sliding joint, by its bearing's rating or its bore's bearing pressure
                _slide_rating(what, float(np.linalg.norm(tf[:3])), r, path, profile, fails, warns, inputs, unknown)
```

  - `_found`'s `kinds` gains `"slide": "sliding joints"`;
  - the summary: after `groups = (...)`,

```python
    slid = sum(1 for kind, *_, only in model.bonds if kind == "slide" and only == "rigid")
    groups += f", {slid} sliding joints" if slid else ""
```

- [ ] **Step 6: The help.** `src/aicad/structure/help.py`: the Limits' last sentence ("A sliding fit (a rod in a slide bore, a linear bearing on its rod) passes no load yet: a path that needs one is not connected, and says so.") goes, and before "Example: a tower on a base, pushed at its top" a section:

```python
        "Sliding joints",
        "  A rod in a slide bore, or a linear bearing on its rod, is a sliding joint: it holds force across the rod",
        "  (and, joints rigid, moment), nothing along it or about it. A linear bearing (no stiffness data) stays off",
        "  the path: it joins the part it is pressed in to the rod it rides. An LM8UU is rated against THK's 265N",
        "  dynamic load; another bearing's capacity is unknown; a printed bore by its bearing (its sigma_c x d x",
        "  length / SF). Along its rods a carriage is held only by its belt: check its weight's path with",
        "  loads=\"weight\" and the belt loop with loads=<the belt>; a drive's peak on a carriage that rides only",
        "  sliding joints is a free motion along them.",
        "",
```

- [ ] **Step 7: The pin.** `tests/structure/test_supports.py`: replace `test_a_path_broken_at_a_sliding_fit_says_so` with

```python
def test_a_rod_in_a_slide_bore_joins_the_path():
    # A1 (spec §5): the sliding fit is a sliding joint, so the path is connected; nothing holding it is said instead
    result = build(Slid(), PETG)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert not c.passed and c.code == "bad-load"
    assert "not connected" not in c.message and "nothing holds this path against the weight" in c.message, c.message
```

and the module docstring's "a path broken at a sliding fit named (stuck point 2)" becomes "a rod in a slide bore joining the path (stuck point 2, A1)".

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/structure/test_a1_sliding.py tests/structure/test_supports.py tests/structure/test_holds.py tests/structure/test_loads.py tests/structure/test_members.py tests/structure/test_joints.py tests/structure/test_laps.py tests/structure/test_tabs.py tests/structure/test_split.py tests/structure/test_belt_frame.py tests/structure/test_probe_frame.py tests/structure/test_a1_holds.py tests/test_plotter_axis.py tests/test_e1_discovery.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/kernel/connections.py src/aicad/kernel/loads.py src/aicad/kernel/frame_model.py \
  src/aicad/kernel/structure.py src/aicad/structure/help.py tests/structure/test_a1_sliding.py \
  tests/structure/test_supports.py
git commit -m "A1 Task 8: the sliding joint in holds (a rod in a slide bore, an LM8UU on its rod), rated

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 9: The desk in reach (model: sonnet)

**Files:**
- Modify: `src/aicad/access.py` (`reach(..., desk=True)`, its docstring), `src/aicad/checks.py` (`Reach.desk`, its name).
- Modify: `src/aicad/kernel/access.py` (`DESK`, `DESK_FIX`, `BENCH`, `_desk` (new); `_first_hit` names no faces on the desk; `_name`; `_reach`: the desk among the bodies, its failure, the bench's pass).
- Modify: `examples/plotter_axis/parts/axis.py` (its board's two `reach` checks at the bench).
- Create: `tests/reach/test_a1_desk.py`.
- Run also: `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_e1_reach.py`, `tests/reach/test_a1_reach.py`, `tests/reach/test_probe.py`, `tests/test_plotter_axis.py`, `tests/test_m2c_examples.py`, `tests/test_errors.py`.

**Interfaces:**
- *Consumes:* Task 6's `_units_of`, `_bodies`, `_name`; `aicad.parts.Foot`.
- *Produces:* the Task 9 row. A body in `_bodies`' list is `(unit, shape, box, move)`; the desk's is `(DESK, slab, box, None)`, `DESK` the string "the desk under the feet". `Reach.desk` (default True) is the declaration's last field.

Decisions 15 and 16 hold the why; Measured 6 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/reach/test_a1_desk.py`:

```python
"""A desk for reach (A1 spec §6, §9.2): a machine standing on feet stands on a desk, the plane under its feet; a
screw driven up from under its base is blocked by it, and passes with desk=False (driven at the bench), saying so."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Part, Pose, build, hole, mm, reach, xyz
from aicad.parts import Foot
from aicad.profile import Profile

PETG = Profile(process="fdm", material="petg")


class Base(Part):
    """A 120 x 120 x 8mm plywood board, two M3 counterbored up through it from below for the tower's inserts."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(120 * mm, 120 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -8 * mm), normal="-z")
        self.up = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=0 * mm) for x in (-10 * mm, 10 * mm)]
                        ).through(self.under)


class Tower(Part):
    def build(self):
        self.block = Box(40 * mm, 20 * mm, 30 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=0 * mm) for x in (-10 * mm, 10 * mm)]
                             ).through(self.block.bottom)


class Stand(Assembly):
    """The tower on the base, the base on four rubber feet (or none)."""

    desk = True
    feet_too = True

    def build(self):
        self.base = Base()
        self.tower = Tower()
        if self.feet_too:
            self.feet = Foot("SJ5003").at_each([Pose(x, y, -8 * mm) for x in (-50 * mm, 50 * mm)
                                                for y in (-50 * mm, 50 * mm)])

    def checks(self):
        yield reach(self.base.up, desk=self.desk)


def _reach(**attrs):
    [c] = [c for c in build(type("S", (Stand,), attrs)(), PETG).checks if c.name.startswith("reach")]
    return c


def test_a_screw_driven_up_from_under_a_base_on_feet_meets_the_desk():
    c = _reach()
    assert c.status == "fail" and c.code == "tool-blocked", c.message
    assert "is blocked by the desk under the feet" in c.message and "(1 more blocked)" in c.message, c.message
    assert c.message.endswith("fix: drive it from above, or at the bench before the machine stands "
                              "(reach(..., desk=False))"), c.message


def test_at_the_bench_it_passes_and_says_so():
    c = _reach(desk=False)
    assert c.status == "pass" and c.name == "reach(base.up) at the bench", c.name
    assert "2 screws reachable at the bench (desk=False: the desk under the feet left out)" in c.message, c.message


def test_with_no_feet_there_is_no_desk():
    c = _reach(feet_too=False)
    assert c.status == "pass" and "at the bench" not in c.message, c.message
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/reach/test_a1_desk.py -q`
Expected: FAIL: `TypeError: reach() got an unexpected keyword argument 'desk'`.

- [ ] **Step 3: The declaration.** `src/aicad/checks.py`, `Reach`: after `without`,

```python
    desk: bool = True  # A1: the plane under the feet is solid (False: a screw driven at the bench)
```

and its `default_name` ends `+ off + bench` with `bench = "" if self.desk else " at the bench"  # A1: desk=False`. `src/aicad/access.py`: `def reach(holes, tool=None, room=None, *, at=None, without=None, desk=True, name: str | None = None):` returning `Reach(tuple(targets), tool, _room(room, source), at, _without(without, targets, source), bool(desk), name=name, source=source)`; its docstring gains: "A machine standing on feet (`aicad.parts.Foot` below this assembly) stands on a desk (A1): a tool reaching below the plane under its lowest foot is blocked by it ("drive it from above, or at the bench before the machine stands"); `desk=False` leaves it out, for a screw driven at the bench, and the check says so."

- [ ] **Step 4: The desk.** `src/aicad/kernel/access.py`, before `_first_hit`:

```python
DESK = "the desk under the feet"  # A1: the unit a desk block names
DESK_FIX = "drive it from above, or at the bench before the machine stands (reach(..., desk=False))"
BENCH = " at the bench (desk=False: the desk under the feet left out)"


def _desk(node) -> list:
    """A1 (spec §6): when `node` stands on `aicad.parts.Foot`s, the plane under the lowest of them (the world's -z,
    the built root's gravity) as a solid slab 500mm round the machine and 500mm deep (assumed: past any key's or
    screwdriver's length): `[(DESK, shape, box, None)]`, else []."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.parts import Foot

    feet = [u for u in _units_of(node).values() if isinstance(u.part, Foot) and u.solids()]
    if not feet:
        return []
    z0 = min(_box(f.shape).CornerMin().Z() for f in feet)
    whole = _box(node.shape)
    lo, hi = whole.CornerMin(), whole.CornerMax()
    reach = 500.0  # mm round the machine and under it: past any tool's length (assumed)
    slab = BRepPrimAPI_MakeBox(gp_Pnt(lo.X() - reach, lo.Y() - reach, z0 - reach),
                               gp_Pnt(hi.X() + reach, hi.Y() + reach, z0)).Shape()
    return [(DESK, slab, _box(slab), None)]
```

In `_first_hit`, `names, marks = ([], []) if unit is DESK else _bounding(op, unit, op.Shape())`. `_name` returns `DESK if unit is DESK else short_name(unit.part)` (its docstring: "..., the desk as the desk"). In `_reach`: after the `try`/`except` that makes `bodies = _bodies(node, moves, bands, left)`,

```python
    if decl.desk:
        bodies += _desk(node)
```

the pass:

```python
    if not blocked:
        noun = "screw" if len(heads) == 1 else "screws"
        bench = BENCH if not decl.desk and _desk(node) else ""
        return _Reached(_result(node, decl, PASS, f"{len(heads)} {noun} reachable{where}{_without_text(node, decl)}"
                                f"{bench}: {_cleared_text(node, decl, heads, tilted)}", Quantity(0.0, "volume"),
                                Quantity(0.0, "volume")), {}, heads, tilted)
```

and, right after `name = _name(hit.unit)`, a failure on the desk:

```python
    if hit.unit is DESK:
        more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
        message = (f"{head.label}'s {head.screw} is blocked by {DESK}: {tool_text(tool, head.screw, decl.room)} "
                   f"reaches below the plane the machine stands on{more}; fix: {DESK_FIX}")
        return _Reached(_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                                code="tool-blocked", location=hit.centre),
                        {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted)
```

The module docstring gains: "A machine on feet stands on a desk: the plane under its lowest foot is solid (A1), unless `desk=False`."

- [ ] **Step 5: The example at the bench.** `examples/plotter_axis/parts/axis.py`: its board's screws go up from under it, at the bench (Measured 6):

```python
        # screwed up from under the board at the bench, before it stands on its feet: the desk would block them
        yield reach(self.base.bridge_holes, desk=False)
        yield reach(self.base.mount_holes, desk=False)
```

and `Base`'s docstring ends "screwed up from below into the towers' inserts at the bench, before the board stands on its feet."

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/reach/test_a1_desk.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/reach/test_e1_reach.py tests/reach/test_a1_reach.py tests/reach/test_probe.py tests/test_plotter_axis.py tests/test_m2c_examples.py tests/test_errors.py -q`
Expected: PASS (`test_m2c_examples.py` takes several minutes: it builds every example).

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/access.py src/aicad/checks.py src/aicad/kernel/access.py examples/plotter_axis/parts/axis.py \
  tests/reach/test_a1_desk.py
git commit -m "A1 Task 9: a desk for reach (the plane under the feet; desk=False at the bench); plotter_axis's board at the bench

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 10: The twin test and examples/plotter (model: opus)

**Files:**
- Create: `tests/fixtures/plotter_probe2/` — `project.toml`, `parts/plotter.py`, `lib/__init__.py`, `lib/axis.py`, `lib/controller.py` copied verbatim from `docs/superpowers/practice/plotter-probe-after2/project/`; `lib/naxis.py`, `parts/nplotter.py`, `parts/low.py` as below.
- Create: `tests/test_a1_twin.py`.
- Create: `examples/plotter/` — `project.toml`, `.gitignore`, `lib/__init__.py`, `lib/axis.py`, `parts/plotter.py`.
- Create: `tests/test_plotter.py`.
- Edit (pins, pre-ratified: the examples' registry gains the plotter): `tests/test_m2c_examples.py` (`PROJECTS` and `test_the_examples_are_exactly_these`' set gain `"plotter"`, each with the comment `# A1 Task 10: the plotter`).
- Run also: `tests/test_m2c_examples.py`, `tests/test_plotter_axis.py`.

**Interfaces:**
- *Consumes:* everything of Tasks 1 to 9: exports, `turns` over exported motions, the mechanism checks through exports, `reach` with the desk, `holds` through exports with sliding joints; `aicad.kits.fdm.split`; `aicad.parts.Foot`.
- *Produces:* `examples.plotter`'s `lib.axis.BeltAxis` (an `Assembly`, the class both axes are), `PenAxis`, `BedAxis`; `parts.plotter.Plotter` (`__main_part__`), its children `x`, `y`, `base` (an `fdm.Split` of four pieces), `feet`.

Decisions 17 and 18 hold the why; Measured 1 the evidence.

**Part A: the twin (tests first; it passes once Tasks 1 to 9 are in).**

- [ ] **Step 1: The fixture.** Copy the probe's project:

```bash
mkdir -p tests/fixtures/plotter_probe2/parts tests/fixtures/plotter_probe2/lib
P=docs/superpowers/practice/plotter-probe-after2/project
cp $P/project.toml tests/fixtures/plotter_probe2/project.toml
cp $P/parts/plotter.py tests/fixtures/plotter_probe2/parts/plotter.py
cp $P/lib/__init__.py $P/lib/axis.py $P/lib/controller.py tests/fixtures/plotter_probe2/lib/
```

`tests/fixtures/plotter_probe2/lib/naxis.py`:

```python
"""The probe's belt axes as sub-assemblies (A1 planning): the same parts as lib/axis.py, each axis built in its own
frame (x along it, z up) and placed by the plotter, its parts and motions exported for the plotter's checks."""
import math

from aicad import Angle, Assembly, Length, Pose, deg, joint, mm
from aicad.kits import mech
from aicad.parts import Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn

from lib.axis import (ROD_Y, ROD_Z, SERVO, SLIDER_Z, X_GEO, Y_GEO, Bed, BedCarriage, Carriage, Deck, EndBlock,
                      FixedEnd, IdlerMount, IdlerSlider, MotorBridge, Pen, PenCarriage, PenSleeve, XBridge, XEnd,
                      XFixedEnd, XMount, XPostA, XPostB, YBridge, YEnd, YFixedEnd, YMount)

EXPORTS = ("left_end", "right_end", "rods", "bridge", "post_a", "post_b", "motor", "pulley", "mount", "slider", "idler",
           "carriage", "bearings", "belt", "servo", "horn", "sleeve", "pen", "deck", "bed")


class NBeltAxis(Assembly):
    """One belt axis in its own frame: the rods in two end blocks, the motor on its bridge outboard of one, the idler
    on its tensioner outboard of the other, the belt clamped in the carriage at `pos` along the travel."""

    pos: Length = 0 * mm
    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = EndBlock, FixedEnd, MotorBridge, IdlerMount, Carriage
    PostA, PostB = None, None

    def build(self):
        g = self.geo
        e = g.end_x
        zero = 0 * mm
        self.left_end = self.FixedEnd().at(-e - 10 * mm, zero, zero)
        self.right_end = self.End().at(e + 10 * mm, zero, zero)
        self.rods = Rod(8 * mm, length=g.rod_len).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-e - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.bridge = self.Bridge().at(g.motor_x, zero, zero)
        if g.tall:
            self.post_a = self.PostA().at(g.motor_x - 29 * mm, zero, zero)
            self.post_b = self.PostB().at(g.motor_x + 29 * mm, zero, zero)
        self.motor = Nema(17, 40 * mm)
        joint(self.bridge.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.mount = self.Mount().at(g.idler_x, zero, zero)
        self.slider = IdlerSlider().at(g.idler_x, zero, zero)
        self.idler = Idler(20).at(g.idler_x, zero, SLIDER_Z + 10 * mm)
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        t = self.pos
        self.carriage = self.Carr().at(t, zero, zero)
        self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(t + x, y, ROD_Z) for x in (-30 * mm, 6 * mm) for y in (-ROD_Y, ROD_Y)])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)
        self.extras()
        self.travel_slide = mech.Slide(self.carriage, along="+x", range=(-g.half * mm, g.half * mm), at=self.pos,
                                       carried=self.carried(), rides=[self.rods])
        self.port("travel", self.travel_slide)
        self.motion_ports()
        for name in EXPORTS:
            if name in self.__dict__:
                self.port(name, getattr(self, name))

    def extras(self):
        pass

    def motion_ports(self):
        pass

    def carried(self):
        return [self.bearings]


class NPenAxis(NBeltAxis):
    """The pen axis (X): the carriage carries the SG90 pen lift, the sleeve and the pen."""

    lift: Angle = 0 * deg
    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = XEnd, XFixedEnd, XBridge, XMount, PenCarriage
    PostA, PostB = XPostA, XPostB

    def extras(self):
        t = self.pos
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(t + sx, sy, sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.sleeve = PenSleeve().at(t, 0 * mm, self.raised())
        self.pen = Pen().at(t, 0 * mm, self.raised())

    def raised(self) -> Length:
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def carried(self):
        return [self.bearings, self.servo, self.horn, self.sleeve, self.pen]

    def motion_ports(self):
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                                rides=[self.servo])
        self.follow = mech.Follower(self.sleeve, along="+z", rides_on=self.swing, carried=[self.pen],
                                    stop=-self.raised())
        self.port("lift_swing", self.swing)
        self.port("pen_follower", self.follow)


class NBedAxis(NBeltAxis):
    """The bed axis (Y): the carriage carries the deck and the paper bed."""

    geo = Y_GEO
    End, FixedEnd, Bridge, Mount, Carr = YEnd, YFixedEnd, YBridge, YMount, BedCarriage

    def extras(self):
        zero = 0 * mm
        self.deck = Deck().at(self.pos, zero, zero)
        self.bed = Bed().at(self.pos, zero, zero)

    def carried(self):
        return [self.bearings, self.deck, self.bed]
```

`tests/fixtures/plotter_probe2/parts/nplotter.py`:

```python
"""The probe's plotter with its two axes as sub-assemblies (A1 planning): the same parts, places and checks as
parts/plotter.py (the E1 after-probe's flat model, verbatim), the axes placed (Y turned 90deg) instead of mapped by
`Place`, every part a check names reached through the axis' exports."""
from aicad import (M2, M3, M3_FLAT, Angle, Assembly, Length, Pose, Support, ball_key, deg, holds, mm, no_interference,
                   reach, s, screw_fits)
from aicad.kits import mech
from aicad.parts import Foot

from lib.controller import Controller
from lib.axis import PAPER_Z
from lib.naxis import NBedAxis, NPenAxis
from parts.plotter import BASE_T, CTL_X, CTL_Y, XO, YO, Base

ACCEL, SPEED = 2000 * mm / s**2, 200 * mm / s


class NPlotter(Assembly):
    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = Base()
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (-245 * mm, 211 * mm)
                                            for y in (-270 * mm, 0 * mm, 266 * mm)])
        self.ctl = Controller(self, "ctl", CTL_X, CTL_Y)
        self.x = NPenAxis(pos=self.x_travel, lift=self.lift).at(XO, YO, PAPER_Z)
        self.y = NBedAxis(pos=self.y_travel).at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.allow("needs-fea", reason="an idler's mount is a solid block (L/d about 1): no beam to read, and the frame "
                                       "round it holds")

    def axis_checks(self, ax):
        x = ax.travel
        yield from mech.belt_ok(ax.belt, slide=x)
        yield mech.turns(self, x)
        yield mech.drives(ax.motor, x, via=ax.belt, accel=ACCEL, speed=SPEED)
        yield mech.sag(ax.rods[0], x)
        yield mech.sag(ax.rods[1], x)
        yield screw_fits(M3, 8 * mm, through=ax.bridge.screws, into=ax.motor.screw_holes)
        yield screw_fits(M3, 20 * mm, through=ax.mount.pull, into=ax.slider.nut)
        yield reach(ax.bridge.screws)
        yield reach(ax.mount.pull)
        yield reach([ax.pulley.grub_a, ax.pulley.grub_b])
        yield no_interference(ax.motor, ax.bridge)
        yield no_interference(ax.slider, ax.mount)

    def pen_checks(self, ax):
        yield mech.turns(self, [ax.lift_swing, ax.pen_follower])
        yield mech.lifts(ax.servo, ax.pen_follower)
        yield screw_fits(M2, 8 * mm, through=ax.servo.tab_holes, into=ax.carriage.servo_pilots)
        yield reach(ax.servo.tab_holes, at=ax.travel.to(0 * mm))
        yield reach([ax.sleeve.grub_a, ax.sleeve.grub_b], at=ax.travel.to(0 * mm))
        yield no_interference(ax.servo, ax.carriage)
        yield no_interference(ax.sleeve, ax.carriage)

    def bed_checks(self, ax):
        yield screw_fits(M3, 10 * mm, through=ax.deck.screws, into=ax.carriage.deck_inserts)
        away = ax.travel.to(120 * mm)
        yield reach(ax.deck.screws, at=away)
        yield reach(ax.bed.screws, at=away)
        yield no_interference(ax.deck, ax.carriage)
        yield screw_fits(M3_FLAT, 10 * mm, through=ax.bed.screws, into=ax.deck.corner_inserts)

    def checks(self):
        yield from self.ctl.checks()
        yield reach(self.ctl_case.base_screws)
        yield reach(self.ctl_lid.screws)
        yield from self.axis_checks(self.x)
        yield from self.pen_checks(self.x)
        yield from self.axis_checks(self.y)
        yield from self.bed_checks(self.y)
        yield mech.turns(self, [self.x.travel, self.y.travel])
        yield screw_fits(M3, 8 * mm, through=self.ctl_case.base_screws, into=self.base.ctl_bolts)
        for a, ax, away in (("x", self.x, self.y.travel.to(145 * mm)), ("y", self.y, None)):
            tall = ax.geo.tall
            towers = [(ax.mount, "mount"), (ax.left_end, "left"), (ax.right_end, "right")]
            towers += [(ax.post_a, "post_a"), (ax.post_b, "post_b")] if tall else [(ax.bridge, "bridge")]
            for tower, key in towers:
                length = 50 * mm if (key == "bridge") else 45 * mm if (key == "mount" and not tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws, into=getattr(self.base, f"{a}_{key}"))
                kw = {"at": away} if away is not None else {}
                if key in ("left", "right"):
                    kw["tool"] = ball_key()
                yield reach(tower.foot_screws, **kw)
            if tall:
                yield screw_fits(M3, 8 * mm, through=ax.bridge.post_screws_a, into=ax.post_a.inserts)
                yield screw_fits(M3, 8 * mm, through=ax.bridge.post_screws_b, into=ax.post_b.inserts)
                yield reach(ax.bridge.post_screws_a)
                yield reach(ax.bridge.post_screws_b)
                path = (ax.post_a, ax.post_b, ax.bridge, ax.rods, ax.mount)
                sup = [Support(self.base), Support(ax.post_a.sole, "fixed"), Support(ax.post_b.sole, "fixed")]
            else:
                path = (ax.bridge, ax.rods, ax.mount)
                sup = [Support(self.base), Support(ax.bridge.sole_a, "fixed"), Support(ax.bridge.sole_b, "fixed")]
            yield holds(*path, loads=ax.belt, supports=sup + [Support(ax.mount.sole, "fixed")])


__main_part__ = NPlotter
```

`tests/fixtures/plotter_probe2/parts/low.py`:

```python
"""The probe's plotter with its pen axis 12mm lower, flat and nested (A1 Task 10): X's pen meets Y's deck. Only the
two axes' rectangle is declared."""
from aicad import Pose, deg, mm
from aicad.kits import mech
from aicad.parts import Foot

from lib.axis import PAPER_Z, BedAxis, PenAxis, Place
from lib.controller import Controller
from lib.naxis import NBedAxis, NPenAxis
from parts.nplotter import NPlotter
from parts.plotter import BASE_T, CTL_X, CTL_Y, XO, YO, Y_PLACE, Base, Plotter

DROP = 12 * mm


def _common(self):
    self.base = Base()
    self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (-245 * mm, 211 * mm)
                                        for y in (-270 * mm, 0 * mm, 266 * mm)])
    self.ctl = Controller(self, "ctl", CTL_X, CTL_Y)


class LowFlat(Plotter):
    def build(self):
        _common(self)
        self.xa = PenAxis(self, "x", Place(XO, YO, PAPER_Z - DROP), self.x_travel, self.lift)
        self.ya = BedAxis(self, "y", Y_PLACE, self.y_travel)

    def checks(self):
        yield mech.turns(self, [self.xa.slide(), self.ya.slide()])


class LowNest(NPlotter):
    def build(self):
        _common(self)
        self.x = NPenAxis(pos=self.x_travel, lift=self.lift).at(XO, YO, PAPER_Z - DROP)
        self.y = NBedAxis(pos=self.y_travel).at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns(self, [self.x.travel, self.y.travel])


__main_part__ = None
```

- [ ] **Step 2: The test.** `tests/test_a1_twin.py`:

```python
"""Build once, place many (A1 spec §9.2): the E1 after-probe's plotter, written flat by the probe agent (its two
belt axes mapped into one assembly by a hand-written `Place`), and the same machine with each axis a sub-assembly
placed twice, the bed's turned 90deg, its parts reached through exports (`tests/fixtures/plotter_probe2`). Every
check reads the same: its status, its measured value, where it fails or passes closest; and with the pen axis 12mm
lower, the collision between X's pen and Y's deck is caught at the same positions."""
import re
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parent / "fixtures" / "plotter_probe2"


def _build(spec: str):
    return build_file(str(ROOT / "parts" / spec), root=str(ROOT))


def _key(c) -> tuple[str, str]:
    """A check by its path below the root and its name, the flat model's `x_carriage` read as `x.carriage`."""
    def norm(text: str) -> str:
        return re.sub(r"\b([xy])_(?=[a-z])", r"\1.", text)

    return norm(c.path.partition(".")[2]), norm(c.name)


@pytest.fixture(scope="module")
def twins():
    return _build("plotter.py"), _build("nplotter.py")


def _by_key(checks) -> dict:
    out: dict = {}
    for c in checks:  # in declaration order: one name may be declared twice on one path (two screw_fits(M3x10))
        out.setdefault(_key(c), []).append(c)
    return out


def test_the_nested_plotter_reads_as_its_flat_twin(twins):
    flat, nested = twins
    assert flat.ok and nested.ok
    assert len(flat.checks) == len(nested.checks) == 141
    f, n = _by_key(flat.checks), _by_key(nested.checks)
    assert {k: len(v) for k, v in f.items()} == {k: len(v) for k, v in n.items()}
    for key in n:
        for c, twin in zip(n[key], f[key]):
            assert (c.status, c.code, c.warns, str(c.measured)) == (twin.status, twin.code, twin.warns,
                                                                    str(twin.measured)), (key, c.message, twin.message)
            if twin.location is None:
                assert c.location is None, key
            else:
                assert c.location == pytest.approx(twin.location, abs=1e-6), key
    assert all(c.status == "pass" for c in nested.checks)


def test_the_two_axes_rectangle_names_the_same_pairs(twins):
    flat, nested = twins
    [f] = [c for c in flat.checks if c.name == "turns(x_carriage, y_carriage)"]
    [n] = [c for c in nested.checks if c.name == "turns(x.carriage, y.carriage)"]
    assert "closest n_plotter.x.belt and n_plotter.x.motor, 2.8622mm" in n.message, n.message
    assert "closest plotter.x_belt and plotter.x_motor, 2.8622mm" in f.message, f.message


def test_a_collision_between_the_axes_is_caught_where_the_flat_twin_catches_it(lowered):
    flat, nested = lowered
    [f] = [c for c in flat.checks if c.name == "turns(x_carriage, y_carriage)"]
    [n] = [c for c in nested.checks if c.name == "turns(x.carriage, y.carriage)"]
    assert f.status == n.status == "fail", (f.message, n.message)
    assert n.message.startswith("at x.carriage at -105mm, y.carriage at -43.2734mm, low_nest.x.pen and "
                                "low_nest.y.deck touch or overlap"), n.message
    assert f.message.startswith("at x_carriage at -105mm, y_carriage at -43.2734mm, low_flat.x_pen and "
                                "low_flat.y_deck touch or overlap"), f.message
    assert n.location == pytest.approx(f.location, abs=1e-6)


@pytest.fixture(scope="module")
def lowered():
    return _build("low.py:LowFlat"), _build("low.py:LowNest")
```

- [ ] **Step 3: Run it.**

Run: `uv run pytest tests/test_a1_twin.py -q`
Expected: PASS (about 2 minutes: four builds of the probe's plotter). A mismatch is a defect of Tasks 1 to 9: stop and report it with both messages.

- [ ] **Step 4: Commit.**

```bash
git add tests/fixtures/plotter_probe2 tests/test_a1_twin.py
git commit -m "A1 Task 10a: the probe's plotter flat and from two sub-assemblies: every check reads the same

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

**Part B: examples/plotter.**

- [ ] **Step 5: Write the failing test.** `tests/test_plotter.py`:

```python
"""examples/plotter (A1 spec §7, §9.2): the first whole machine. One `BeltAxis` class placed twice (the bed's turned
90deg), each exporting its travel, belt, carriage and the parts the machine checks; a servo pen lift on X's
carriage; a printed base split in four tiles by fdm.split, on rubber feet. It builds clean and passes each kind of
check: the two axes' rectangle and the pen lift, both belts, the drives, holds on both belt loops and on the bed's
weight through its bearings, and reach on the desk."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "examples" / "plotter"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/plotter.py", root=ROOT)


def test_it_builds_clean(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics if d.level == "warning"]


@pytest.mark.parametrize("prefix", ["turns(", "belt_ok(", "drives(", "sag(", "lifts(", "holds(", "reach(",
                                    "screw_fits("])
def test_it_passes_each_kind_of_check(result, prefix):
    checks = [c for c in result.checks if c.name.startswith(prefix)]
    assert checks and all(c.status == "pass" for c in checks), [c.message for c in checks if c.status != "pass"]


def test_its_axes_are_one_class_placed_twice(result):
    root = result.built.part
    belt_axis = next(c for c in type(root.x).__mro__ if c.__name__ == "BeltAxis")  # the project's own class
    assert isinstance(root.y, belt_axis) and type(root.x) is not type(root.y)
    assert root.x.ports["travel"].kind == root.y.ports["travel"].kind == "motion"


def test_the_rectangle_and_the_pen_lift_are_swept(result):
    names = {c.name: c for c in result.checks}
    rectangle = names["turns(x.carriage, y.carriage)"]
    assert rectangle.status == "pass" and "over the rectangle" in rectangle.message, rectangle.message
    lift = next(c for n, c in names.items() if n.startswith("turns(x.horn"))
    assert lift.status == "pass" and "travels" in lift.message, lift.message


def test_holds_carries_the_beds_weight_through_its_bearings(result):
    weights = [c for c in result.checks if c.name.startswith("holds(") and "sliding joints" in c.message]
    assert weights and all(c.status == "pass" for c in weights), [c.message for c in weights]
    assert any("sliding on" in i.name for c in weights for i in c.inputs)


def test_reach_stands_it_on_the_desk(result):
    from aicad.parts import Foot

    root = result.built.part
    assert any(isinstance(c, Foot) for c in root.children.values())
    reaches = [c for c in result.checks if c.name.startswith("reach(")]
    assert reaches and not [c.name for c in reaches if c.name.endswith("at the bench")]


def test_its_base_is_four_tiles_that_fit_the_bed(result):
    root = result.built.part
    assert len(root.base.pieces) == 4
    assert not [d for d in result.diagnostics if d.code == "exceeds-build-volume"]
```

Run: `uv run pytest tests/test_plotter.py -q`
Expected: FAIL (no `examples/plotter`).

- [ ] **Step 6: The example.** Build it from the twin fixture's parts (`tests/fixtures/plotter_probe2/lib/axis.py`'s part classes and `lib/naxis.py`'s assembly: they pass every check, Measured 1), as an A6 plotter, written as a user would write it, every number labelled:
  - `examples/plotter/project.toml`: the twin fixture's `[project]`, `[fdm]` and `[fits]` tables (no `[materials.fr4]`: no controller here). `examples/plotter/.gitignore`: `out/` and `.aicad/` on two lines. `examples/plotter/lib/__init__.py`: empty.
  - `examples/plotter/lib/axis.py`: the part classes (end blocks, motor bridge or a plate on two posts for the tall X tower, idler mount and slider, carriage, pen carriage, pen sleeve, pen, bed carriage, deck, bed) and `class BeltAxis(Assembly)` with `pos: Length` (the carriage's place on its travel): the twin's `NBeltAxis` body, built in its own frame (x along it, z up), declaring `self.slide = mech.Slide(self.carriage, along="+x", range=..., at=self.pos, carried=..., rides=[self.rods])` and exporting `self.port("travel", self.slide)`, `self.port("belt", self.belt)`, `self.port("carriage", self.carriage)` and the parts the machine checks (`left_end`, `right_end`, `rods`, `bearings`, `bridge` (or `post_a`, `post_b`), `mount`, `motor`, `pulley`, `slider`). `class PenAxis(BeltAxis)` adds the SG90 pen lift (`lift: Angle`; `mech.Swing` on the horn and `mech.Follower` on the sleeve, exported as `"lift"` and `"pen"`, and `servo`, `sleeve`); `class BedAxis(BeltAxis)` the deck and the bed (exported). The axis' own checks stay in `BeltAxis.checks()` (`drives`, `sag` on each rod, its internal `screw_fits` and `no_interference`, the pen lift's `lifts` and its screws in `PenAxis`): they read only the axis, measured in place.
  - Sizes: a 105 x 148mm drawing area (A6): X's half travel 52.5mm, Y's 74mm; X a fixed gantry carrying the pen, its towers standing on the base (its `drop` the paper's height, as the probe's); Y the moving bed, the same class turned 90deg. Re-size the probe's `Geo` for these (it derives the end blocks, the motor and idler places and the rod lengths from the half travel).
  - `examples/plotter/parts/plotter.py`: `class Plotter(Assembly)` with `x_travel`, `y_travel` and `lift` params; `self.base = fdm.split(Base(), at=[xyz(x=0 * mm), xyz(y=0 * mm)])`, `Base` a printed PETG plate (8mm, sized round the two axes, each tile under 220mm) with `hole.insert(M3_HEATSET)` holes under every tower's foot screws (towers placed so each foot lands on one tile, not across a seam); `self.feet = Foot("SJ5003").at_each([...])` under the tiles' corners; `self.x = PenAxis(...).at(...)`, `self.y = BedAxis(...).at(..., turn=90 * deg)`. Its `checks()`: `mech.turns(self, [self.x.travel, self.y.travel])`, `mech.turns(self, self.x.travel)`, `mech.turns(self, self.y.travel)`, `mech.turns(self, [self.x.lift, self.x.pen])`; `mech.belt_ok(self.x.belt, slide=self.x.travel)` and Y's; `holds` on each belt loop (its towers, rods and mount, the tiles under them; `loads=<the axis' belt>`; `supports=` the tiles on their feet) and `holds(self.y.deck, self.y.carriage, self.y.rods, self.y.left_end, self.y.right_end, <the tiles under them>, loads="weight", supports=...)`, the bed's weight through its LM8UU (Task 8); `screw_fits` of every tower's foot screws into its tile's inserts and `reach` of each, from the machine, on the desk (no `desk=False`: every screw from above).
  - The module docstrings in the skills' order: the intake (the brief's numbers), the options (moving bed against moving gantry, rods against rails), the pieces, the layout, the loads, the skills answered (building-mechanisms, designing-for-fdm, fitting-parts), as `examples/plotter_axis/parts/axis.py`'s.
  - If the build disagrees with a number here, adjust the design so every check passes, and say so in your report. If a check is wrong about a sound design (aicad, not the model), stop and report it with the check's message: do not change aicad in this task.

- [ ] **Step 7: Register it.** `tests/test_m2c_examples.py`: `PROJECTS` gains `"plotter"` and `test_the_examples_are_exactly_these`' set gains `"plotter"`, each with `# A1 Task 10: the plotter`.

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/test_plotter.py tests/test_m2c_examples.py tests/test_plotter_axis.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add examples/plotter tests/test_plotter.py tests/test_m2c_examples.py
git commit -m "A1 Task 10b: examples/plotter, the first whole machine (one BeltAxis placed twice, a split base on feet)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 11: The help, the skill and the README (model: sonnet)

**Files:**
- Modify: `src/aicad/help_pages.py` (`SNIPPETS` gains four; `_LINES` gains the "Sub-assemblies: exports." section at its end).
- Modify: `tests/addressing/parts.py` (the worked exports: `Rail`, `Carriage`, `Axis`, `Gantry`, `TwoAxes`; its imports gain `deg` and `mech`).
- Modify: `src/aicad/skills/building-mechanisms/SKILL.md` (the `stroke` item, a step, the "Sounds like" plotter row, Resources), `src/aicad/skills/building-mechanisms/resources/decisions.md` (the recipe "Two axes from one sub-assembly").
- Modify: `tests/skills/recipes.py` (the recipe's classes `LoopAxis`, `TwoAxes`, and its docstring).
- Modify: `README.md` (a **Sub-assemblies.** paragraph in "An assembly"; `examples/plotter` in "The examples"; the desk in "Bought-in parts and mechanisms"; the sliding joint in "Frame strength").
- Create: `tests/skills/test_a1_recipes.py`, `tests/test_a1_discovery.py`.
- Run also: `tests/addressing/test_help.py`, `tests/test_d1_discovery.py`, `tests/test_skills.py`, `tests/skills/test_d1_recipes.py`, `tests/skills/test_g2b_recipes.py`, `tests/skills/test_e1_recipes.py`, `tests/test_m2c_examples.py`, `tests/test_mcp.py`.

**Interfaces:**
- *Consumes:* everything users see from Tasks 1 to 10.
- *Produces:* `SNIPPETS[8:12]` (the exports); `tests.addressing.parts.Axis`, `Gantry`, `TwoAxes`; `tests.skills.recipes.LoopAxis`, `TwoAxes`.

Decisions 19 and 20 hold the why.

- [ ] **Step 1: Write the failing tests.** `tests/test_a1_discovery.py`:

```python
"""A1's discovery (spec §7, §9.3): `aicad help addressing` covers exports, motion ports, paths in messages and the
"build once, place many" recipe, each snippet built (tests/addressing/parts.py); building-mechanisms says to build
an axis as a sub-assembly that exports its motion, pointing to examples/plotter; the README shows it."""
from pathlib import Path

import pytest

from aicad import build, skills
from aicad.help_pages import SNIPPETS, addressing_text
from aicad.profile import Profile
from tests.addressing.parts import Gantry, TwoAxes

ROOT = Path(__file__).parents[1]
EXPORTS = ('self.port("carriage", self.carriage)', 'self.port("travel", self.slide)',
           'self.port("carriage", self.x.carriage)', "yield mech.turns(self, [self.x.travel, self.y.travel])")


def test_the_addressing_page_covers_exports():
    text = addressing_text()
    assert "Sub-assemblies: exports." in text
    for snippet in EXPORTS:
        assert snippet in SNIPPETS and snippet in text, snippet
    for words in ("naming the port to add", "re-exports its child's export", "at=self.x.travel.to(40 * mm)",
                  "its path from the checking part", "Build once, place many", "examples/plotter"):
        assert words in text, words


@pytest.mark.parametrize("part", [TwoAxes, Gantry], ids=lambda c: c.__name__)
def test_the_worked_exports_build_clean(part):
    result = build(part(), Profile(process="fdm"))
    assert result.ok and not [d for d in result.diagnostics if d.level in ("error", "warning")], [
        (d.code, d.message) for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_the_skill_says_to_export_an_axis_motion():
    found = skills.check_skills()["building-mechanisms"]
    [stroke] = [c for c in found.checks if c.id == "stroke"]
    assert 'self.port("travel", slide)' in stroke.text and "self.x.travel, self.y.travel" in stroke.text
    text = (found.path / "SKILL.md").read_text(encoding="utf-8")
    assert "examples/plotter`" in text and "Two axes from one sub-assembly" in text


def test_the_readme_shows_a_sub_assembly():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "**Sub-assemblies.**" in text and 'self.port("travel", self.slide)' in text
    assert "[examples/plotter/](examples/plotter/)" in text and "desk=False" in text and "sliding joint" in text
```

`tests/skills/test_a1_recipes.py`:

```python
"""The A1 recipe (spec §7): two axes from one sub-assembly is in building-mechanisms' resources, builds clean (the two
travels swept from the machine, a belt checked through its export) and each of its code lines is in
tests/skills/recipes.py."""
import inspect
import re

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

HEADING = "## Two axes from one sub-assembly"


def test_the_recipe_is_in_the_skill():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    assert HEADING in text and "yield mech.turns(self, [self.x.travel, self.y.travel])" in text


def test_it_builds_clean():
    result = build(recipes.TwoAxes(), Profile(process="fdm"))
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    [turns] = [c for c in result.checks if c.path == "two_axes" and c.name.startswith("turns")]
    assert turns.name == "turns(x.carriage, y.carriage)"


def test_each_code_line_is_a_recipe_line():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(HEADING):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    lines = [line.strip() for line in text.splitlines()
             if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    source = inspect.getsource(recipes)
    missing = [line for line in lines if line not in source]
    assert lines and not missing, missing
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_a1_discovery.py tests/skills/test_a1_recipes.py -q`
Expected: FAIL: `ImportError: cannot import name 'Gantry' from 'tests.addressing.parts'`, `AttributeError: module 'tests.skills.recipes' has no attribute 'TwoAxes'`.

- [ ] **Step 3: The help.** `src/aicad/help_pages.py`: `SNIPPETS` gains, after the `screw_fits(...)` one,

```python
    'self.port("carriage", self.carriage)',
    'self.port("travel", self.slide)',
    'self.port("carriage", self.x.carriage)',
    "yield mech.turns(self, [self.x.travel, self.y.travel])",
```

and `_LINES` ends (after `"    " + SNIPPETS[7],`):

```python
    "",
    "Sub-assemblies: exports. A check names its own children, or what a child sub-assembly exports: a check that",
    "  reaches a part inside a child is refused (encapsulation), naming the port to add and where. A sub-assembly",
    "  exports a child part (or a part pattern) under its own name, and a motion of its own children (a mech.Slide,",
    "  Swing, Follower or Train):",
    "    " + SNIPPETS[8],
    "    " + SNIPPETS[9],
    "  A level up, a parent re-exports its child's export, one step at a time:",
    "    " + SNIPPETS[10],
    "  The machine above names them through the child (self.x.carriage, self.x.travel) in any check: no_interference,",
    "  gap, screw_fits, threads_mate, reach (at=self.x.travel.to(40 * mm)), belt_ok, drives, sag, lifts, holds and",
    "  turns, alone or together:",
    "    " + SNIPPETS[11],
    "  A motion moves in its own sub-assembly's axes, wherever that is placed and turned; a message names a part by",
    "  its path from the checking part (x.carriage at 40mm). An export is for checks: joint() still takes a face,",
    "  datum or frame port. Build once, place many: one sub-assembly class placed twice, the second turned",
    "  (.at(..., turn=90 * deg)), checks as two flat copies would (examples/plotter).",
```

The module docstring's first line: "...how faces, patterns, points, frames and sub-assemblies' exports are named and when each is refused".

`tests/addressing/parts.py`: imports `from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, Pose, deg, hole, mm, screw_fits, xyz` and `from aicad.kits import mech`; at its end:

```python
# --- A1: exports ---------------------------------------------------------------------------------------------------
class Rail(Part):
    """A 100 x 10 x 6mm rail along x."""

    process = "fdm"

    def build(self):
        self.beam = Box(100 * mm, 10 * mm, 6 * mm)


class Carriage(Part):
    """A 20 x 16 x 6mm carriage on the rail, at its -x end when built."""

    process = "fdm"

    def build(self):
        self.block = Box(20 * mm, 16 * mm, 6 * mm).at(-40 * mm, 0 * mm, 6 * mm)


class Axis(Assembly):
    """One axis: a carriage on a rail, its travel and its carriage exported for the machine's checks."""

    def build(self):
        self.rail = Rail()
        self.carriage = Carriage()
        self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 60 * mm), rides=[self.rail])
        self.port("carriage", self.carriage)
        self.port("travel", self.slide)


class Gantry(Assembly):
    """An axis inside a gantry, its carriage re-exported a level up."""

    def build(self):
        self.x = Axis()
        self.port("carriage", self.x.carriage)


class TwoAxes(Assembly):
    """One axis class placed twice, the second turned 90deg under the first."""

    def build(self):
        self.x = Axis().at(0 * mm, 0 * mm, 30 * mm)
        self.y = Axis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns(self, [self.x.travel, self.y.travel])
```

- [ ] **Step 4: The skill.** `src/aicad/skills/building-mechanisms/SKILL.md`:
  - the `stroke` item ends "...(not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns(self, [self.x.travel, self.y.travel])." (one line, as every item);
  - Steps: a new step 5 before the last (which becomes 6):

```markdown
5. A machine of repeated axes: build the axis once as an Assembly in its own frame, exporting its travel, belt,
   carriage and the parts the machine checks (self.port(...)); place it twice; check what meets both axes from the
   machine (resources/decisions.md, "Two axes from one sub-assembly"; examples/plotter).
```

  - "Sounds like": `| "a plotter", "a pen plotter", "a CNC axis" | one belt axis class placed twice, turns(self, [self.x.travel, self.y.travel]) |`;
  - Resources: the decisions.md line ends "...; a stiff belt loop; two axes from one sub-assembly."; after the `examples/plotter_axis` item,

```markdown
- `examples/plotter` (in aicad's repository): the whole pen plotter, one belt axis class placed twice (the bed's
  turned 90deg), a printed base split in four tiles on feet.
```

`src/aicad/skills/building-mechanisms/resources/decisions.md`, at its end:

```markdown
## Two axes from one sub-assembly
A machine of repeated axes (a plotter's X and Y) builds the axis once, as an Assembly in its own frame, and places
it twice; the second turned (`.at(..., turn=90 * deg)`). The axis exports what the machine checks: its travel (a
motion port), its belt and carriage (part ports):

    class LoopAxis(StiffLoop):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 8 * mm), at=0 * mm)
            self.port("travel", self.slide)
            self.port("carriage", self.carriage)
            self.port("belt", self.belt)


    class TwoAxes(Assembly):
        def build(self):
            self.x = LoopAxis().at(0 * mm, 0 * mm, 60 * mm)
            self.y = LoopAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns(self, [self.x.travel, self.y.travel])
            yield from mech.belt_ok(self.y.belt, slide=self.y.travel)

The axis' own checks (its drive, its rods' sag, its screws) stay in its checks(); the machine's are the ones that
meet both axes: the rectangle, reach (a screw of one axis under the other's carriage), holds through the base. A
check that names a part the axis does not export is refused, naming the port to add. examples/plotter is the whole
machine.
```

`tests/skills/recipes.py`: its docstring's last sentence "...the E1 recipe (E1 spec §7), built by tests/skills/test_e1_recipes.py; the A1 recipe last (A1 spec §7), built by tests/skills/test_a1_recipes.py."; at its end:

```python
# --- A1 (spec §7): two axes from one sub-assembly, built by tests/skills/test_a1_recipes.py ---------------------------
class LoopAxis(StiffLoop):
    """The stiff belt loop as an axis a machine places twice: it exports its travel, its carriage and its belt."""

    def build(self):
        super().build()
        self.slide = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 8 * mm), at=0 * mm)
        self.port("travel", self.slide)
        self.port("carriage", self.carriage)
        self.port("belt", self.belt)


class TwoAxes(Assembly):
    """One axis class placed twice: X 60mm up, Y turned 90deg under it; the machine sweeps both travels."""

    def build(self):
        self.x = LoopAxis().at(0 * mm, 0 * mm, 60 * mm)
        self.y = LoopAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns(self, [self.x.travel, self.y.travel])
        yield from mech.belt_ok(self.y.belt, slide=self.y.travel)
```

- [ ] **Step 5: The README.** `README.md`:
  - in "An assembly", after the paragraph ending "(the bookshelf's posts).", a paragraph:

```markdown
**Sub-assemblies.** A machine is made of repeated sub-assemblies: two belt axes, four corner brackets. Build one as an `Assembly` in its own frame and place it twice, the second `.at(..., turn=90*deg)`. A parent's checks name only what a child exports: `self.port("carriage", self.carriage)` exports a part, `self.port("travel", self.slide)` a motion of the child's own parts (a `mech.Slide`, `Swing`, `Follower` or `Train`), and a level up `self.port("pen", self.head.pen)` re-exports a child's export. The machine names them through the child, `self.x.carriage` and `self.x.travel`, in any check: `no_interference`, `gap`, `screw_fits`, `reach(..., at=self.x.travel.to(40*mm))`, `belt_ok`, `drives`, `holds`, and `mech.turns(self, [self.x.travel, self.y.travel])`, each motion moved in its own sub-assembly's axes. A check that reaches a part the child does not export is refused, naming the port to add (`x.carriage is inside x, which does not export it: add self.port("carriage", self.carriage) in BeltAxis.build()`), and messages name parts by their path (`x.carriage at 40mm`). [examples/plotter/](examples/plotter/) is a whole machine built this way; `aicad help addressing` has the rules.
```

  - in "The examples", after the `examples/plotter_axis/` item:

```markdown
- [examples/plotter/](examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
```

  - in "Bought-in parts and mechanisms", after "...(the key's short arm, a ball-end key, an access hole).": " A machine on feet stands on a desk: a screw driven up from under its base is blocked by the plane under its feet, unless it is driven at the bench (`reach(..., desk=False)`)."
  - in "Frame strength", after "...whose seams `holds` checks.": " A rod in a slide bore, or an LM8UU on its rod, is a sliding joint: it carries load across the rod and none along it, so a carriage's weight reaches its end blocks and its base (`holds(self.carriage, self.rods, self.left_end, self.right_end, self.base, loads="weight")`); along the rods the belt holds it (`loads=self.belt`)."

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/test_a1_discovery.py tests/skills/test_a1_recipes.py tests/addressing/test_help.py tests/test_d1_discovery.py tests/test_skills.py tests/skills/test_d1_recipes.py tests/skills/test_g2b_recipes.py tests/skills/test_e1_recipes.py tests/test_m2c_examples.py tests/test_mcp.py -q`
Expected: PASS.

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/help_pages.py tests/addressing/parts.py src/aicad/skills/building-mechanisms/SKILL.md \
  src/aicad/skills/building-mechanisms/resources/decisions.md tests/skills/recipes.py README.md \
  tests/skills/test_a1_recipes.py tests/test_a1_discovery.py
git commit -m "A1 Task 11: help addressing's exports, building-mechanisms' two axes from one sub-assembly, the README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 12: The after-probe, the comparison, the review, the suite and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/plotter-probe-after3/BRIEF.md`, `docs/superpowers/practice/plotter-probe-after3/project/` (the session's work), `docs/superpowers/practice/plotter-probe-after3/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the A1 spec (`docs/superpowers/specs/2026-10-11-aicad-a1-subassemblies-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (an A1 row after E1's done row, :910), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (an A1 row after E1's :1290; "**Milestone A1: done**" and "**Milestone A1 carry-overs:**" after E1's carry-overs, :1637).

- [ ] **Step 1: The brief.** `BRIEF.md`: `docs/superpowers/practice/plotter-probe/BRIEF.md` word for word, its title "Plotter after-probe 3 (A1): the brief" and its working directory changed to `docs/superpowers/practice/plotter-probe-after3/project/`. Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"` only, and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (the E1 after-probe's model) with only the brief and the checkout at the A1 head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills, the catalog and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it, verbatim, with a note saying so). Keep its tool-call count, its commands and its build times (cold, warm) for the report. If it ends without a plotter that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the E1 after-probe":
  - a table of the E1 after-probe's 14 stuck points (`docs/superpowers/practice/plotter-probe-after2/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands); those spec §8 left out (tee-nuts, a bought bore in `screw_fits`, kinematic option comparison, modal and racking checks, cables) marked "out of scope";
  - the new stuck points;
  - spec §9 criterion 4, item by item: does it build its axes as sub-assemblies, with no hand-written world mapping (its code: a `Place`-like builder or `<axis>_<part>` names are a no); does it check its carriage's load path with `holds` (through its bearings or slide bores); its tool calls against about 140; its stuck points against 14;
  - its checks and build time against the E1 after-probe's 141 and 40.3s cold, 0.9s cached;
  - the E1 after-probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan, with the encapsulation rule in mind (no check reads an unexported part a user named); each fix committed with its tests.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 25 minutes: this milestone adds about 4, most of it `tests/test_a1_twin.py` and `tests/test_plotter.py`); expect all to pass. Run nothing else meanwhile; sweep stray python processes of your own afterwards (`pgrep -fl python`).
  - Before the suite, if `master` has moved since `a1` branched, merge `master` into `a1` first and run the suite on that.
- [ ] **Step 5: Close.**
  - The A1 spec: `**Status:** done (<date>, branch a1)` and an `## Outcome` section in E1's form: how it was built (tasks, reviews, the after-probe); the changes made during the build and review, grouped (exports, the kernel by path, the checks through exports, the sliding joint, the desk, the example, help and skill), including this plan's Decisions that changed the spec: 3 `self.x.carriage` stays the part (the export rule enforced where checks resolve it), 6 units are the leaf parts, 7 every motion in its part's assembly's axes, 9 the mechanism checks measured in their sub-assembly, 10 holds through a flat view, 14 along the rods the belt holds the carriage, 17 the flat twin on the probe's plotter rather than on the example, 18 the example A6, 19 a section in `aicad help addressing` rather than a new topic; the criteria (the table below, with the after-probe's numbers); Measured 1's flat-against-nested numbers; the carry-overs.
  - The roadmap: after E1's row, `| **A1** Machines from sub-assemblies (done <date>) | **done.** part and motion ports (exports, re-exported a level at a time, the refusal naming the port to add); every check through exports at any depth, by path, each motion in its own assembly's axes (no_interference, gap, screw_fits, threads_mate, turns, belt_ok, drives, sag, lifts, reach, holds); the sliding joint in holds (a rod in a slide bore, an LM8UU on its rod, rated); a desk for reach; examples/plotter, the first whole machine | the **pen plotter** again: <calls> tool calls against about 140, <n> stuck points against 14, its axes as sub-assemblies with no world mapping | E1 | M | new (2026-10-11) |`.
  - Main spec §10: a row after E1's: `| **A1 Machines from sub-assemblies** | docs/superpowers/specs/2026-10-11-aicad-a1-subassemblies-design.md: part and motion ports as exports, units at any depth by path, a sliding joint in holds, a desk for reach, examples/plotter | an agent builds a machine from repeated sub-assemblies and checks it whole. **Done** (<date>; "Milestone A1: done", below) |`; "**Milestone A1: done**" after E1's carry-overs, in E1's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone A1 carry-overs:**" (what the review and the after-probe left: at least a parametric `mech.BeltAxis` kit (spec §8), a part's own `resting_on=` desk plane (spec §6), the drive's peak along a sliding carriage, mates solved by the parent).
- [ ] **Step 6: Commit and merge:**

```bash
git add docs/superpowers/practice/plotter-probe-after3/ docs/superpowers/specs/2026-10-11-aicad-a1-subassemblies-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "A1 close: the plotter after-probe 3 (report against the E1 after-probe), the spec's Outcome, the roadmap and Milestone A1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git checkout master && git merge --no-ff a1 -m "Merge A1: machines from sub-assemblies

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  Never push.

## Success criteria → their tests or evidence

| Spec §9 | Where |
|---|---|
| 1. A part port and a motion port re-exported two levels up | Task 1 `tests/core/test_exports.py::test_a_part_port_re_exported_a_level_up_stands_for_the_part`, `::test_a_motion_port_re_exported_a_level_up_stands_for_the_motion`; Task 2 `tests/kernel/test_units.py::test_an_export_two_levels_down_is_checked_where_it_is_placed` |
| 1. An unexported grandchild refused with the export to add | Task 1 `test_exports.py::test_an_unexported_grandchild_names_every_export_missing`, `::test_re_exporting_an_unexported_part_is_refused_naming_the_port`; Task 2 `test_units.py::test_an_unexported_part_is_refused_naming_each_export_to_add`; Task 4 `tests/mech/test_a1_turns.py::test_an_unexported_motion_is_refused_naming_the_port`; Task 7 `tests/structure/test_a1_holds.py::test_an_unexported_path_part_is_refused_naming_the_port` |
| 1. A path in a message | Task 2 `test_units.py::test_an_export_two_levels_down_is_checked_where_it_is_placed` ("machine.gantry.head.pen"), Task 4 `test_a1_turns.py::test_two_axes_from_one_class_meet_where_their_flat_twin_does` ("at x.car at 86mm, y.car at 137mm") |
| 2. Two-axis machine from one class placed twice (the second turned 90deg): the same turns (rectangle), belt_ok, drives, reach and no_interference, the same verdicts and first-contact positions as its flat twin | Task 10 `tests/test_a1_twin.py::test_the_nested_plotter_reads_as_its_flat_twin` (all 141 checks of the probe's plotter); Task 4 `test_a1_turns.py::test_two_axes_from_one_class_meet_where_their_flat_twin_does`, `::test_a_clear_machine_passes_as_its_flat_twin`; Task 5 `tests/mech/test_a1_sizing.py` |
| 2. A collision between X's carriage and Y's bed caught | Task 10 `test_a1_twin.py::test_a_collision_between_the_axes_is_caught_where_the_flat_twin_catches_it` (X's pen against Y's deck, at the same positions); Task 4 `test_a1_turns.py::test_two_axes_from_one_class_meet_where_their_flat_twin_does` |
| 2. Load through bearings: holds on a carriage on two rods in slide bores and LM8UU carries its weight to the end blocks and base | Task 8 `tests/structure/test_a1_sliding.py::test_the_carriages_weight_reaches_the_end_blocks_and_the_base` (both variants) |
| 2. The desk: reach blocks a screw under a base on feet, and passes with desk=False | Task 9 `tests/reach/test_a1_desk.py::test_a_screw_driven_up_from_under_a_base_on_feet_meets_the_desk`, `::test_at_the_bench_it_passes_and_says_so` |
| 2. examples/plotter builds clean | Task 10 `tests/test_plotter.py` (all), `tests/test_m2c_examples.py::test_each_project_tests_clean[plotter]` |
| 3. The help covers exports; a refusal names the export | Task 11 `tests/test_a1_discovery.py::test_the_addressing_page_covers_exports`; the refusals above |
| 4. The after-probe | Task 12 `plotter-probe-after3/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §2 exports: part ports and motion ports, re-exports, `self.x.carriage` with its path, the refusal naming the export: Task 1 (Decisions 1 to 5); paths in messages: Task 2 (Decision 8). A whole sub-assembly as one unit for `no_interference`: kept (Decision 6), as `_child` returns the subtree; sweeps read a still sub-assembly's parts (its leaves).
  - §3 the kernel: paths, composed placement (unchanged, `Built` is composed), moves by path (Task 4), conjugated motions (Task 2's `frame_of`, Decision 7), still and moving sets over leaf parts (Task 4's `_units`, Task 6's `units`), the line spacing, bisection bounds and band memo unchanged and computed over nested units (Task 4: only their keys change), the cache (Task 2's replay test).
  - §4 checks and kits: `no_interference`, `fits`, stack (Task 2), `gap`, `screw_fits`, `threads_mate` (Task 3), `turns` (Task 4), `belt_ok`, `drives`, `sag`, `lifts` (Task 5), `reach` (Task 6), `holds` and `Support` (Task 7); the motions validating their parts as their assembly's own children (Tasks 1 and 4).
  - §5 the sliding joint: Task 8 (Decisions 11 to 14); "the path is not connected" no longer fires for a carriage on rods (its test and the pin).
  - §6 the desk: Task 9 (Decision 15), `desk=False` and its message; `resting_on=` left for later (spec §6).
  - §7 the example and help: Tasks 10 and 11 (Decisions 17 to 20).
  - §8 out of scope: nothing here solves mates, exports faces for building, compares kinematics, or adds a `mech.BeltAxis` kit.
  - §9: the table above.
- **Placeholders.** None in Tasks 1 to 9 and 11: their code and tests ran green together while planning (Measured, preamble), with the existing files each lists. Task 10's example is described, not written: its parts are the twin fixture's, which pass, and its sizes are a starting point with the rule for when the build disagrees ("adjust the design so every check passes, and say so; if aicad is wrong, stop and report").
- **Type consistency.** The same in every task: `Port` kinds "part" and "motion"; `port_origin`, `export_target`, `export_gap(top, target) -> [(Part, str)]`, `export_hint`; `Exported.frame`, `Exported.ported_parts()`; `rel(node, part)`, `resolve(node, part, decl, *, named=True)`, `frame_of(node, motion)`, `units(node)`, `view(node)`, `uname(b)`, `unit_of(node, part)`; `Shift(vector, frame=None)`; `_child`, `_unit_of`, `_reachable`, `_home`, `_reported`; `motion_of`, `exported_motion`, `_units(assembly)`, `_children(..., motion=None)`, `_spin(..., frame=None)`; `Built.unit`, `Built.whole`; `Slid(a, b, point, axis, length, d, bearing="", spec="")`, `Link.slides`, `sliding(a, b) -> list[Slid]`; bond kind "slide"; `reach(..., desk=True)`, `Reach.desk`, `DESK`, `DESK_FIX`, `BENCH`, `_desk(node)`.
