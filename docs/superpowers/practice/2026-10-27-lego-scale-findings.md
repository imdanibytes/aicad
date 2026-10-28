# LEGO house: assemblies of hundreds to a thousand parts

A scale test, after the vise, the tire, the mouse, the PC case and the bike. Daniel asked to "make something out of Lego to test assemblies with 100s or 1000 parts". The model is a LEGO house on a 32 x 32 baseplate (`examples/lego`). Its size is its parameters, so one model gives every scale step: 40 elements at 8 x 6 studs and 3 courses, 1,129 at 30 x 30 studs and 24 courses. A street of four cottages (`parts/street.py`, 1,028 elements) tests whole sub-assemblies patterned.

## The model

- **The elements** (`aicad.parts.lego`): bricks 1x1 to 2x4, plates, 45° slopes and the 3811 baseplate, each with its LEGO design number. They use the commonly published geometry:
  - 8.0mm pitch, 9.6mm brick, 3.2mm plate, 0.1mm of play each side.
  - Studs Ø4.8 x 1.7, walls 1.2, top 1.0.
  - Tubes Ø6.51/Ø4.8, which clear four studs by about 2µm: the nominal line contact, whose grip is the plastic's give.
  - Pins Ø3.2 under one-stud-wide elements.
  - The elements are bought (process "none", ABS).
- **The layout** (`Layout`): elements placed on the stud grid by cell, level and turn, one pattern per element class. It checks two things:
  - No two elements share a cell.
  - Every element is held to the baseplate through a chain of stud clutches (a search from the baseplate).
- **The house**:
  - One-stud walls in running bond, the joints half a brick from the course under them, with interlocking corners.
  - A door, and a row of windows on each storey of six courses.
  - A gable roof of slopes stepping in a stud a course, with brick gable ends and a ridge of plates.
- **The checks**: the two layout checks, the `parts-overlap` lint over every pair of bodies (a stud in its tube touches it and passes), and the default build order. The build order is verified for every element: 1,129 steps at the top size.

## The scale steps (the cloud box: 4 cores, 15GB; cold cache)

| elements | cold build | peak RSS | parts-overlap lint |
|---|---|---|---|
| 40 (8 x 6 x 3) | 19.4s | 460MB | 2.6s |
| 143 (16 x 10 x 6) | 20.9s | 461MB | 4.4s |
| 257 (24 x 12 x 8, the default) | 23.0s | 471MB | 6.0s |
| 481 (30 x 20 x 10) | 25.4s | 488MB | 7.5s |
| 865 (30 x 30 x 16) | 27.5s | 485MB | 9.2s |
| 1,129 (30 x 30 x 24) | 29.3s | 521MB | 9.8s |
| street of 4 cottages, 1,028 | 25.2s | 533MB | 5.7s |

About 14s of every build is the 14 element classes built once each (instancing). The rest grows about linearly with the element count.

The other commands at 1,129 elements:

| command | before | after |
|---|---|---|
| `aicad build`, warm | 13.3s | 13.9s |
| `aicad inspect` (5.8KB, paged) | 13.5s | 14.0s |
| `aicad render`, 4 views at 1600 x 1200 | 43s | 43s |
| `aicad export --format step` (11 products, 1,129 instances, 3.3MB) | 31s | 8s |
| `aicad render --explode` (runs the build order) | 464s | 116s |
| `aicad export --format fab` (15 files) | 541s | 98s |
| `aicad drawing --assembly` (A3, BOM table, balloons) | 75s | 66s |

The build order check alone: 96s before and 43s after at 481 elements, about 130s before and 60s after at 865.

## What broke, and the generic fixes

Each fix is in the kernel, not in the example, and each keeps the old reading. The fuzz tests compare each against the old double loop or walk.

1. **The pattern guard was quadratic, and a hidden fallback hung.** Every patterned feature (1,024 baseplate studs) checks that each instance changes the body. That was a boolean per instance, with an O(n²) box loop for overlapping instances.
   - Now one multi-argument boolean reads every instance's effect (`ops._instance_effects`), and a box sweep finds the instances that overlap (`_earlier_meeting`).
   - The baseplate went from 19.6s to 13.5s.
   - On the way: OCP's `BRepAlgoAPI_Cut` has no `HasErrors`. The exception sent `evaluate._fuse_batch` to its silent one-at-a-time fallback, which ran for more than 600s. That fallback hides a quadratic cost with no note (see the remaining limits).
2. **The overlap lint read each like pair again.** `PlacedPairs` (in `kernel/measure.py`) keys a pair of bodies by their shared shape and their relative placement. A pair found clear once is not read again. At 481 elements, 919 booleans fell to 109 and the lint went from 19.4s to 7.4s. `no_interference` uses the same memo.
3. **An assembly against itself was a vacuous pass.** `no_interference(self, self)` read the assembly as one unit with no pairs. It now reads each pair of its parts (a correctness fix found here).
4. **The build order read each body anew at every step.** `Built.shape` makes a new compound on every call. `access._as_built` keeps each unit's shape and box. At 481 elements this took 123s down to 99s.
5. **The build order's sweeps measured gaps that can never close.** A brick lifted beside its neighbour, 0.2mm off, was walked by distance reads (BRepExtrema, about 11ms each). `states._behind` ends a sweep when every obstacle face facing back lies behind every mover face facing ahead along the motion. The walk would have gone clear anyway. At 481 elements this removed all 4,224 distance reads.
6. **The contact graph read each pair's faces from scratch.**
   - `Graph` now keeps each child's planar faces as arrays (`connections._PlaneTable`) and finds the candidate face pairs at once.
   - It reads contacts once per relative place (`PlacedPairs`) and carries them to each like pair. At 865 elements, 2,600 contact reads became 196.
7. **Two scans in the build order were quadratic per step:**
   - The tie-break scanned every support pair for every candidate at every step. It now reads a per-part list.
   - `states.guides` remade the box arrays of every child on each call. `Graph.sorted_boxes` makes them once.

## Remaining limits (findings)

1. **The baseplate's pairs are the most costly.** The 3811's top face has 1,024 stud holes. Every boolean against it costs about 0.3s, in the overlap lint and in the contact graph, and no memo helps because each brick sits somewhere else on it. At 1,129 elements this is about 7s of the lint and 10s of the build order. A face with that many inner wires could be split into cells for booleans, but aicad does not do that.
2. **The build order is still quadratic at heart.** Each step's candidates are tested against every part left, through box sweeps (1.27 million box tests at 1,129 elements), then verified. It is fast enough at a thousand parts (about 2 minutes) but would not be at ten thousand.
3. **Instancing needs a cache.** `build_file` without a `BuildCache` evaluates every instance separately. The CLI always has one; tests and scripts must pass one.
4. **`_fuse_batch`'s silent fallback.** When the batched fuse raises, it fuses one tool at a time with no note. That turned a bug into a hang of more than 10 minutes. It should at least leave a timing or note entry. *Fixed 2026-10-27 (the small gaps): an info `batch-fallback` note with the batch's error and both routes' times.*
5. **Renders:**
   - There are no part colours. LEGO colour is part of its identity, but aicad has no colour per part in renders or the BOM. *Fixed 2026-10-27: `Part.colour` (`aicad.colour`), drawn by the renders and the STEP and listed in the BOM's colour column; `Layout.add(..., colour=)` with LEGO's colours; the house is red-walled with a grey roof on a green baseplate.*
   - The edge-depth tolerance (1.5px) let tubes 0.5mm under a slope face show through the roof. The slopes' tubes now stop 0.2mm under the face.
6. **The BOM's material column is empty for bought parts.** The 3010 row has process `none` and no material, though the part is ABS and its mass is read in ABS. *Fixed 2026-10-27: a bought row shows the material its part names (not one inherited from an owner).*
7. **Mass is 7% under the published figure.** A 2 x 4 brick from its geometry weighs 2.16g, against the commonly published 2.32g. The model has no inner ribs, and the slope and tube details are approximate. The mismatch is left visible.
8. **The clutch is checked as topology, not force.** Held means a chain of stud fits reaches the baseplate. aicad has no plastic contact model, so it does not check grip force, or a bridge that relies on two studs.
9. **The fab pack's build order lists one element per step.** 1,129 steps are true but not useful to a builder. LEGO instructions group a course into one step. There is no grouping of like steps.

## OCCT

No new OpenCascade bug was found. OCP's missing `BRepAlgoAPI_Cut.HasErrors` is a binding gap, not a kernel bug. IDs 220–229 are unused.

## Tests

- `tests/parts/test_lego.py`: the elements, the layout's cells, clashes and clutch, and the house's layouts. Pure Python.
- `tests/parts/test_fuzz_lego.py` (Hypothesis, `ci` and `fuzz` profiles):
  - The clutch is symmetric, and held means reachable.
  - Turned footprints are right.
  - The bond has no joint inside a piece.
  - `_earlier_meeting` equals the double loop.
  - A sweep skipped as behind is one the walk goes clear.
  - The plane tables keep every pair the double loop keeps.
- `tests/test_lego.py` (slow):
  - The small house builds clean, instanced.
  - The 1x4 brick's size and mass.
  - The street's cottages are instanced.
  - The tube's 2µm to the studs.
  - The graph's memoised contacts equal each pair's own.
- `tests/test_build.py`: an assembly against itself checks each pair of its parts.

Renders, the exploded view, the assembly drawing and the BOM are in `/mnt/project-files/renders/lego/`.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 9: `build-order.md` prints consecutive like steps (the same BOM row, words and notes) as one line, "12–19. 8 x P03 brick_0..brick_7 (...)", keeping the step numbers the pictures use.
