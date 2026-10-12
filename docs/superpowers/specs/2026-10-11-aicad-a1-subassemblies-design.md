# A1: Machines from sub-assemblies

**Status:** done 2026-10-11 (see "Outcome" at the end). Approved 2026-10-11. Claude chose this milestone under the user's standing instruction to own the product, and the user said "start the next one" (2026-10-11). The decisions below rest on:
- **The probe:** `docs/superpowers/practice/plotter-probe-after2/project/REPORT.md`, the E1 after-probe. Its stuck point 1 cost it a hand-written flat builder, and its stuck points 2 and 4 are folded in here.
- **The code map** of every direct-child restriction, summarised in §1.
- **Main spec principle 2, "strict encapsulation"**, which this milestone keeps.

## Why

A machine is made of repeated sub-assemblies: two belt axes, four corner brackets, a pen carriage. The E1 after-probe tried to build its plotter that way, with one `BeltAxis` assembly placed twice, the Y copy turned 90°. It couldn't:
- Every check names only the checking assembly's direct children. So `belt_ok(self.x.belt)` fails with "plotter.x.belt is not a direct child of plotter".
- `turns(self, [x_slide, y_slide])` needs both slides' moving parts as direct children.

So the agent flattened both axes into one assembly with a hand-written builder that mapped an axis frame to the world. That was its costliest stuck point after the frame model.

Checks *inside* a sub-assembly already work when it is placed and turned. G2b's nested belt axis, `drives`, L1's levels and E1's nested screws all have tests. What can't be done is a check that spans sub-assemblies: the pen carriage of axis X swept against the paper bed of axis Y, or the two axes' rectangle.

Two more probe gaps belong here, because they also concern how parts relate across a machine:
- **`holds()` can't pass load through a sliding fit,** such as a rod in a slide bore or an LM8UU on a rod. So a carriage's weight never reaches the frame (stuck point 2).
- **`reach` has no desk.** Screws under a base standing on feet pass as reachable (stuck point 4).

## Principles

- **Encapsulation stays strict.** A parent still uses only a child's ports and params (main spec principle 2). A sub-assembly that wants its insides checked from above says so by **exporting** them as ports. Checks never reach into undeclared internals; the refusal names the export to add.
- **One motion, declared once.** A sub-assembly declares its `Slide`, `Swing` or `Belt` and exports it. The parent sweeps the exported motion: alone, with others (`turns(self, [self.x.travel, self.y.travel])`), or as a pose (`at=self.x.travel.to(...)`). The kernel moves the exported motion's parts inside their sub-assembly, in the root's frame.
- **Build once, place many.** A sub-assembly class placed twice, turned or mirrored, behaves exactly like two flat copies. Tests compare the two layouts.

## 1. What is restricted today

These are the code map's findings, which the plan will cite by file:line:
- **The kernel gate** `kernel/measure.py` `_child`, with its variants in `_gap_faces`/`_gap_end`, `_step_moves`, `hole_checks._holder`, `access._port_owner` and `thread_checks._child`. All raise `encapsulation` for a grandchild.
- **Motions keyed by a direct child's name:** `_step_moves`' `moves[unit.name]`, `access.py`'s `moves.get(target.owner.name)` and `belts.py`'s `moves.get(port.owner.name)`. A grandchild would silently not move.
- **The kit side:** `kits/mech/checks.py` `_children` refuses one, and its pair lists (`_still`, `_moving_belts`, `_belt_pairs`, `_grid_turns`) enumerate only `assembly.children`.
- **Already nested-correct:** `Built.body` and `Built.placement` are composed to the root. `to_local`, `port_frame`, `owner_of` and `faces` search the whole subtree. E1's `connections.child_of` walks up to the direct-child ancestor.

## 2. Exports: ports for parts and motions

`self.port(name, thing)` today takes a face, a datum, a frame or a hole pattern. It gains two kinds:
- **A part port:** `self.port("carriage", self.carriage)`. A child part, or a part pattern, that the parent may name in checks: `no_interference`, `reach`, `holds` paths, `drives`/`sag`/`lifts`, and `gap`'s ports on it. A part port re-exported up a level (`self.port("pen", self.head.pen)`, where `head` exported `pen`) reaches any depth, one declared step at a time.
- **A motion port:** `self.port("travel", self.slide)`. It takes a `mech.Slide`, `Swing`, `Belt` or `Train` declared in this assembly. The parent uses it wherever it would use the motion itself:
  - in `turns(self, self.x.travel)` and `turns(self, [self.x.travel, self.y.travel])`;
  - as a pose, `at=self.x.travel.to(105*mm)`;
  - in `belt_ok(self.x.belt)` and `drives(self.x.motor, self.x.travel, …)`.

  Its parts, carried parts, rides and belt bands all come with it.

**Accessing an export.** `self.x.carriage` resolves to the exported thing, with its path (`plotter.x.carriage`) for messages and the composed placement for geometry. A grandchild that isn't exported is refused: "`plotter.x.carriage` is inside x, which doesn't export it: add `self.port("carriage", self.carriage)` in BeltAxis.build()" (`encapsulation`).

**A whole sub-assembly as a unit.** `no_interference(self.x, self.base)` already treats a child assembly as one unit. That stays, and is documented. Sweeps treat a non-moving sub-assembly's parts as still parts, read from its placed bodies. That is geometry the parent may read without naming internals, as `no_interference` does today.

## 3. The kernel: units at any depth

- **Paths, not names.** A unit is identified by its path from the checking node (`x.carriage`), not by a direct child's name. Its body and frame come from the composed placement. `moves` is keyed by path everywhere: `_step_moves`, reach, belts and `holds`' loads. A motion on a nested unit is conjugated by the placements above it, as `_motion_trsf` already does for a nested checking node.
- **Still and moving sets** are computed over the leaf parts below the checking node, in sweeps, rectangle pairs and belt pairs. A part moved by an exported motion is moving; the rest of its sub-assembly is still unless the motion carries it.
- **The per-pair line spacing (G2b), bisection bounds and the band memo** are unchanged, and are now computed over nested units.
- **Caching.** The verdict cache's key already covers the whole tree. Every check that reads a nested export is tested for a cache replay after a change inside the sub-assembly.

## 4. Checks and kits

Every check that today calls `_child`, `_holder`, `_port_owner` or `_children` accepts an exported part or motion at any depth:
- **Interference and fit:** `no_interference`, `gap`, `screw_fits` (through and into hole-pattern ports of nested parts), `threads_mate`.
- **Motion:** `turns` (one slide, a train, a swing, two slides), `belt_ok`, `reach` (targets, `at=`, `without=`).
- **Sizing and structure:** `drives`, `sag`, `lifts`, `holds` paths and `Support`.

`mech.Slide`, `Swing`, `Follower`, `Belt` and `Train` validate their parts as this assembly's own children, as their docstrings already say, but now enforced with a clear message. An exported motion is their way out.

## 5. Load through a sliding fit (`holds`)

A **sliding joint** is found between:
- a rod and a part whose bore fits it with `slide`/`snug` (a `hole.bore(..., fit="slide")`, or a printed slide bore);
- a `LinearBearing` and the rod it rides.

It carries force and moment across the rod's axis, and nothing along it or about it: a rod turns freely in a slide bore, and an LM8UU turns on its rod.

A carriage's weight and the drive's reaction now reach the end blocks and the base. The rod is a member, as the probe wanted, and the end blocks' sag and the rods' bending are in the frame. `sag` stays as the quick check.

"The path is not connected" no longer fires for a carriage on rods.

## 6. A desk for `reach`

When the checking root stands on supports, through `Foot` parts or a `Support(…, "feet")`, `reach` treats the plane under the feet as solid: a desk.
- A screw whose driver or hand zone must pass below that plane is blocked, with the message "blocked by the desk under the feet: drive it from above, or at the bench before the machine stands".
- `reach(..., desk=False)` turns the desk off for a screw driven at the bench, and the message says so.
- A part's own `resting_on=` could later name another plane. This milestone uses only the feet.

## 7. Showcase and help

- **`examples/plotter`** is the first whole machine. Its parts:
  - a `BeltAxis` sub-assembly class (motor, pulley, idler and tensioner, rods, carriage, clamps), exporting `travel`, `belt`, `carriage` and its mounting holes;
  - placed twice, X on a fixed gantry and Y driving a moving bed, turned 90°;
  - a servo pen lift on X's carriage;
  - a printed base split with `fdm.split`;
  - feet.

  It passes:
  - `turns` over both axes' rectangle and over the pen lift;
  - `belt_ok` on both belts;
  - `drives`;
  - `holds` on both belt loops and on the bed's weight through its bearings;
  - `reach` with the desk;
  - and it builds clean.

  A test compares it with the same machine built flat: the same checks and verdicts.
- **`aicad help assemblies`** (or a section in an existing page, whichever the plan finds fits) covers exports, motion ports, paths in messages and the "build once, place many" recipe.
- **The `building-mechanisms` skill** says to build an axis as a sub-assembly that exports its motion, with a pointer to the example.

## 8. Out of scope

- **Flexible sub-assemblies with their own degrees of freedom solved by the parent** (mates). Motions are declared, not solved.
- **Exporting features or faces for building:** cuts across levels stay `encapsulation`. Exports are for checks and placement only.
- **Kinematic option comparison** (an `aicad compare` of two machines): carried over.
- **A parametric `mech.BeltAxis` kit.** The example's `BeltAxis` is user code. A kit version is a follow-up, once the example shows the right parameters.
- **The E1 carry-overs not named here:** tee-nuts, a bought bore in `screw_fits`, modal/racking checks, cables.

## 9. Success criteria

1. **Units.** Unit tests pin exports and their refusals:
   - a part port and a motion port re-exported two levels up;
   - an unexported grandchild refused with the export to add;
   - a path in a message.
2. **Real models:**
   - **Two-axis machine.** A two-axis machine built from one sub-assembly class placed twice (the second turned 90°) passes the same `turns` (rectangle), `belt_ok`, `drives`, `reach` and `no_interference` checks, with the same verdicts and first-contact positions as its flat twin. A collision between X's carriage and Y's bed is caught.
   - **Load through bearings.** `holds` on a carriage on two rods in slide bores and LM8UU carries its weight to the end blocks and base.
   - **The desk.** `reach` blocks a screw under a base on feet, and passes with `desk=False`.
   - **The example.** `examples/plotter` builds clean.
3. **Discovery:** the help covers exports, and a refusal's message names the export.
4. **The after-probe:** a fresh agent on the plotter brief:
   - builds its axes as sub-assemblies, with no hand-written world mapping;
   - checks its carriage's load path with `holds`;
   - needs fewer than about 140 tool calls, the E1 after-probe's count;
   - has fewer than its 14 stuck points.

## Decisions

- **Exports, not looser checks.** The quick fix, letting checks name any descendant, would break principle 2, and the reason for that rule still holds: a parent that reaches inside a child breaks when the child changes. Ports already carry this idea for faces and holes; part and motion ports extend it, with no new concept.
- **Motion ports carry the whole motion,** including its carried parts, rides and belt. So the parent can't sweep half a carriage.
- **Paths everywhere in the kernel.** Name-keyed moves were the D1 review's grandchild bug, and the code map shows they are the only real obstacle; transforms are already composed.
- **The sliding joint and the desk are folded in** because both concern how parts relate across a machine, and the probe hit them building exactly this kind of machine.
- **No `BeltAxis` kit yet.** The example's user-written class shows what the parameters should be. Making a kit before that is guessing.

## Outcome

A1 was built in 11 planned tasks from master `5dd6fb7f`, each reviewed, with review findings batched into two fix rounds (F1: exports and kernel; F2: holds, loads and the sliding joint). Then came an after-probe on the plotter brief, a final whole-branch review and one final fix round. Two follow-up sessions the user ran from task chips were merged into the branch: `fdm.split` keeps only the holes on each piece (with `Split.holding(name)`, which removed the example's workaround), and every refusal names one port for an unexported motion. A third removed the plotter's unused allows: each axis' `needs-fea` (the root's covers the machine's holds), and the base's insert floors on the tiles printed flat (the Base now allows them only when its `print_direction` is upside down). The ledger is `.superpowers/sdd/progress.md`.

**Changes from the spec, made during the work:**
- **Where sizing checks are measured.** `drives`, `sag`, `lifts` and `belt_ok` are measured in the lowest assembly holding the named part, the motion's frame and (for `drives`) the belt and pulley, then reported in the checking part's frame. The plan's Decision 9 (measure where the named part lives) failed a motor exported from its mount.
- **The flat view.** `holds` and the belt frame rule run on a flattened view of the checking node (`Built.unit`, `Built.whole`): a direct-child sub-assembly on a path, or as a `Support`, expands to its leaves.
- **The sliding joint** is one joint per bore overlap, rated against THK's 265N for an LM8UU. A moment through it is rated as |F| + 6|M|/L, labelled as a design choice. A fallback support through a sliding joint keeps the joint's freedom.
- **Encapsulation, closed by route.** The final review found six routes that read an unexported grandchild with no refusal: a gear pair or planetary named from a parent, `turns(also=)`, `reach(at=)`/`any_of` with an unexported motion, `drives(via=)` and `sag`/`lifts` loads. Two of them had been refused on master. The fixer found a seventh: a parent's `Swing` about a grandchild's port. All seven are refused now, naming the port to add (`tests/test_a1_encapsulation.py`).
- **Hints name the class that builds.** For a subclass with no `build()` of its own, a hint names the first class in the MRO that defines one ("BeltAxis.build()", not "PenAxis.build()").

**Found by the after-probe, fixed before merge:**
- `aicad inspect PATH` crashed when a pattern was exported under its own name (`self.port("rods", self.rods)`).
- `holds` read "the kernel failed to measure this check (SVD did not converge)": numpy's `gesdd` fails to converge on some finite constraint matrices. The frame solver now falls back to the transpose's SVD.

**§9 criteria:**
1. **Units:** met (`tests/core/test_exports.py`, `tests/kernel/test_units.py`, `tests/test_a1_encapsulation.py`).
2. **Real models:** met.
   - The nested plotter reads as its flat twin on all 141 checks, and the axes' collision is caught at the same place (`tests/test_a1_twin.py`).
   - A flipped (`axis="-z"`) sub-assembly is pinned against its flat twin too.
   - The carriage's weight reaches the end blocks and base through slide bores and LM8UU (`tests/structure/test_a1_sliding.py`).
   - The desk blocks a screw driven from under a base on feet (`tests/reach/test_a1_desk.py`).
   - `examples/plotter` builds clean with 145 checks.
3. **Discovery:** met. `aicad help addressing` covers exports, every refusal names the export, and the README and the `building-mechanisms` skill show the recipe.
4. **The after-probe** (`docs/superpowers/practice/plotter-probe-after3/project/REPORT.md`): met, with one gap.
   - It built one `BeltAxis` class placed twice and passed 192 checks, including `holds` on both carriages' weight through 7 sliding joints and 36 `reach` checks with the desk.
   - It used about 130 calls against about 140, and had 11 stuck points against 14.
   - **The gap:** the base's inserts under each axis's towers are still placed by a hand-written mapping from axis frame to base, because a parent's part can't be drilled from a sub-assembly's exported hole pattern (§8 kept cuts across levels out of scope).

**Carry-overs:**
- **Holes across levels.** Drill a parent's part at a sub-assembly's exported hole pattern, so the base's inserts follow the towers.
- **Planning and printing.**
  - `fdm.split` over a non-convex outline, with seams placed clear of given footprints.
  - Nested motion: a Slide carried by a Slide (a moving gantry; the CNC router's stacked axes).
  - Linear rails with sag, stiffness and racking checks.
  - A pen tip port and pen force.
- **The after-probe's small items were done before merge**, in task sessions the user ran and merged into `a1`:
  - `aicad.parts.Board` holes are drilled from the top (stuck point 6).
  - `aicad help` with no topic lists the topics; `aicad help project` lists the project.toml keys; `help api` gives `any_of`'s signature (stuck points 8 and 11).
  - `measure`, `render`, `inspect` and `query` skip the checks by default, and a part has `.bbox_center` (stuck point 10).
  - `fdm.split` refuses an `extent=` its seams' screws don't stand in, naming it (stuck point 9).
  - `examples/plotter`'s unused allows are gone.
- **Final-review minors not fixed:**
  - `frame_of`'s refusal names no fix.
  - `Shift.frame` is `compare=False`.
  - `Declaration.label` reads the ambient `_CHECKING`.
  - Nested failures' "list it in carried=/rides=" hints point at the child's Slide.
  - The frame is spelled `<part>.owner` in five places.
  - No tests yet of:
    - an exported belt `Train` swept from above;
    - a two-level re-exported motion in a sweep;
    - a still sub-assembly obstacle.
  - A warning through an export names `unit.horn`.
  - In the rigid bound, a pressed rod end acts as a pin while a slide end takes moment (documented).
  - No direct test of the belt frame rule through bearings.
- **`examples/plotter`.**
  - Its insert mapping is by hand.
  - Its docstring hard-codes its holds figures.
  - Its root's `allow("needs-fea")` and `allow("capacity-unknown")` are machine-wide: `allow(on=)` can't scope check warnings, because those codes aren't in `SCOPABLE` and check warnings carry no flags.
- **Gaps left open, by judgement.**
  - A `rides=` naming a grandchild isn't export-checked. It only leaves pairs out of a sweep.
  - A hand-made `Shift(frame=<grandchild>)` reads that frame's placement.
- **Suite time.** `test_a1_twin.py` takes about 126s, and `examples/plotter` is built twice in the suite.
- **Cache replay (§3).** The spec says every check that reads a nested export is tested for a cache replay. There is one such test (a change inside a sub-assembly is checked again). Replay is sound by construction, since the cache key covers the whole tree.
