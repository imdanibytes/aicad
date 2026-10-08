# L1: Layout and measuring without hand arithmetic

**Status:** done (2026-10-08, branch `l1`; see "Outcome" at the end). Approved 2026-10-08. The user chose this milestone ("go ahead with the layout/measure milestone") and delegated every technical decision. The decisions rest on:
- `docs/superpowers/practice/l1-probe/project/REPORT.md` ("the probe"): an agent designing a handheld case with today's aicad;
- `docs/superpowers/practice/m6a-probe-after/project/REPORT.md` ("the enclosure probe");
- the research notes in `docs/superpowers/research/research_notes/Layout and measuring in CAD/` (`layout.md`, `measuring.md`).

**Roadmap:** a new slice, L1, between M6a and G2. It takes the G1 and M6a carry-overs that were filed under M2f and M3a:
- measuring D faces;
- check-report length;
- a per-part print flip;
- `measure` refusing features;
- chamfer failures that name no edge.

M2f keeps its eval-findings lints and skills.

## Why

The probe built a 62 x 36 x 27mm three-piece case with 18 checks passing, but it took about 95 tool calls, against about 30 for the enclosure probe. Most of the extra calls went on arithmetic aicad could have done or reported:
- **Stack heights by hand.** It added `0.8 + 1.6 + 15 + 0.2 + 1.8 + 1.6 + 4 + 0.6 + 1.6 = 27.0`, though those layers sum to 27.2 (its model is 27.0 tall: the rail and door overlap). It also wrote its own `Stack` class to derive every z from. The enclosure probe did the same for lid headroom: "14mm = jack 10 + lip 3 + 1".
- **Frame conversions by hand.** It converted world positions to each face's (u, v): "on a -x face u = -y, v = z". The clockwise polygons this produced were refused, and its helper then hit "no area quantities".
- **Failures that don't say where.**
  - `no_interference` failed at 7.08mm³ three times. The agent found each cause by arithmetic.
  - A chamfer reported `feature-failed: chamfer d=0.4mm failed`, with no edge and no reason. The enclosure probe hit the same.
- **Measures refused.**
  - `aicad measure` refuses a feature, a pattern instance, a D-shaped wall's diameter, and a port on a face a later cut split ("expected 1 face, got 5"). The enclosure probe made about 10 refused calls.
  - `gap()` refuses a datum port.
- **One print direction for the whole project.** A lid printed upside down flips every part.
- **`Quantity * Quantity` and `**` are refused,** so a check can't compute a diagonal or an area.
- **35 lines of check text per build,** most of them passes, re-read on every iteration.

The research gives the precedents:
- Every MCAD measure tool reduces a selection by its geometry (a cylinder to its axis, a feature to its faces) rather than refusing it.
- OpenCascade gives no faulty-edge status for chamfers, so naming the edge means retrying edge by edge.
- pint and unyt carry dimensions through `**`, `sqrt` and `hypot`.
- pytest prints a counts line and details only for failures.
- No surveyed tool models a vertical stack as one object. The nearest are skeleton models, TolAnalyst chains and NopSCADlib's fixed `pcb_assembly` stack. A named-levels value with checks is new, and simple.

## Principles

- **State a relation once and read it everywhere.** Named levels and part-frame points replace sums and frame conversions the agent writes itself.
- **Reduce, don't refuse.** A measure or check takes what the agent names: a feature, a pattern instance, a split face, a datum. It reduces it to geometry and says what it reduced to.
- **Failures say where.** Every geometric failure names a location: an overlap's box, a failing edge's position and faces, the nearest points of a gap.
- **Quiet when passing.** Passing checks are a count, and failures are spelled out.

## 1. Units: areas, volumes, powers

`Quantity` multiplication and division carry the dimension:
- length × length → area (`mm2`);
- area × length → volume (`mm3`);
- area / length → length.

They also gain:
- `q ** n` for whole n, with a length to the power 1, 2 or 3;
- `sqrt(area)` → length;
- `hypot(*lengths)` → length.

`sqrt` and `hypot` are exported from `aicad`. A dimension with no unit in aicad (length⁴, for example) is refused, and the message names what was computed. The "no area quantities yet" refusal is gone. Angles and plain numbers keep today's rules.

## 2. `Stack`: named levels along an axis

```python
levels = Stack(rail=0.8*mm, door=1.6*mm, holder=15*mm, under_board=0.2*mm, ledge=1.8*mm,
               board=1.6*mm, oled=4*mm, over_oled=0.6*mm, lid=1.6*mm)            # bottom to top, along +z
levels.bottom("board"), levels.top("board"), levels["board"]   # 19.4mm, 21.0mm, (19.4mm, 21.0mm)
levels.height                                                  # 27.2mm
levels.between("door", "lid")                                  # from door's bottom to lid's top
print(levels.explain())                                        # a table: name, thickness, bottom, top
```

- **The value.** `Stack(*, start=0*mm, axis="z", **layers)` is a frozen value. It keeps the order given, and every thickness is a length ≥ 0. `axis` is `"x"`, `"y"` or `"z"`, so the same value lays out a row across a footprint.
- **Lookups.** `bottom`, `top` and `[name]` are lengths in the frame of the part that holds the stack. An unknown name is refused with the names that exist.
- **Changing it.** `levels.with_(oled=5*mm)` returns a new stack. Nothing is solved or optimised: it is a chain of sums, done once.
- **`levels.check(name, part, tol=0.01*mm, within=False)`** is a check declaration for `checks()`. It passes when the direct child `part`, as placed, spans exactly that level along the axis, within `tol`. Its failure names both ends: "holder spans z 2.4..17.6mm, its level is 2.4..17.4mm: 0.2mm proud of its top". With `within=True` (L1 final fixes, from the after-probe) it passes when the part lies inside its level, for a part shorter than its level such as a button beside a taller OLED; its failure names both ends and says it must lie within the level.

`levels.check` is how a stack and the geometry stay one source of truth.

## 3. Part-frame points: `xyz(x=, y=, z=)`

Wherever a face offset `(u, v)` is taken (`Holes(at=[...])`, `.on(face, offset=)`, a sketch's placement, each pose of `.at_each()` after an `.on()` with no offset), `xyz(...)` gives a point in the part's own coordinates instead:
- **The point** is projected onto the face along the face's normal. A coordinate may be left out only when it lies along the face's normal (`xyz(x=6.2*mm, y=-11.55*mm)` on a top face). Leaving out an in-plane coordinate is refused, naming the face's axes.
- **Off the face.** A point given off the face's plane by more than 0.01mm along the normal is refused too, with how far off it is.
- **Inspection** shows the resolved (u, v) as well, so the agent learns the frame without converting.

`Sketch.polygon` keeps its counterclockwise rule. Its refusal now also gives the points reversed, ready to paste.

## 4. Measures and checks take what you name

- **A feature or pattern instance** measures as the union of its faces in `aicad measure` and in `distance()`, `bbox()`, `area()` and `.center`. The reply says "(as its 6 faces)".
- **A face split by later cuts** stays usable as its pieces in `gap()`, `distance()` and `measure`. Only a use that needs one frame (`joint`, `.on`) keeps today's `reference-cardinality` error, and that error now names the uses that take pieces.
- **`.diameter` and `.radius`** of a face set read its cylindrical pieces when they share one axis and radius: a D-bore's arc. The reply notes the flat ("and 1 flat face").
- **`.axis`** is new: the axis of a cylindrical face set, as point and direction. **`.center`** stays the centroid of the face as cut, and its help now says so; `.bbox_center` is new.
- **`gap()`** accepts a frame or datum port. Its plane is infinite: the distance is from the face's nearest point to the plane, along its normal. Between two parallel frames, it is the planes' separation.
- **`distance()` and a failing `gap()`** report the nearest points and the face each lies on.
- **A failing `no_interference`** reports the overlap's volume, its bounding box and centre (in the checking part's frame), and the faces of each part that bound it. `render --highlight` can show it.

## 5. Failures say where: fillets and chamfers

When a `Chamfer` or `Fillet` fails, aicad retries edge by edge, only on failure:
1. **Name the failing edges:** their positions (midpoints), lengths and the two face roles each joins.
2. **Find the largest size that works on all edges,** by bisection, at most 8 tries.
3. **Report both,** e.g. "chamfer 0.4mm failed on 4 of 16 edges: the rim's inner edges (`body.top` × `pocket.side`, at (±29.2, 0, 25.4)mm, 0.6mm long between the notches); 0.18mm works on all; or leave them out with edges_between(body.top, body.side)".

Each failure's retries are capped at 64 operations. Past the cap, the message says so and names what it has found.

## 6. Quiet check reports

- **Text output.** `aicad build`, `test` and the MCP text reply print one line, `18 checks passed, 1 failed, 1 warning, 1 info`, then every failed check in full with measured, required and fix, then warnings. Passing checks are listed only with `--checks` (CLI) or `checks="all"` (MCP).
- **Unchanged:** the JSON reply, and `aicad test`'s exit codes.

## 7. A part's own print direction

- **Setting it.** A part class may set `print_direction = (0, 0, -1)` (a class attribute, like `process`). Its nearest ancestor's setting applies first, then the profile's `[fdm] print_direction`.
- **What reads it.** The print lints, `max_overhang()`, the hole teardrop rule, the hole checks and `export --each`'s pose all read the part's own direction.
- **Caching.** The part's effective direction is in its cache key.
- **Rendering.** `render --print` renders a part in its print pose, as `export --each` writes it.

## 8. Smaller fixes the probes found

- **The catalog gains M2:** ISO 4762 M2 (head 3.8, k 2.0, pitch 0.4; ISO 273 2.2/2.4/2.6) and `M2_HEATSET` (Ruthex M2: hole 3.2, length 4.0, min wall 1.3). Both come with sources from the M6a research.
- **Allowing on a cut.** `allow(code, on=<a Cut>)` suppresses the diagnostics on the faces that cut made, including a `cut_by` Tool's cut. The probe could not allow its plug opening's warning any way it tried.

## 9. Discovery

`aicad help layout` covers `Stack`, `xyz`, the measure reductions, `gap()` to a plane and per-part print direction. It has a worked snippet, built by a test. The housing-electronics skill and the fdm-enclosures guide replace their hand sums with a `Stack` and `xyz`. `examples/enclosure` uses a `Stack` for its heights, and the README gets a short "Layout" section.

## 10. Error codes

- **`bad-stack`:** a stack misused (an unknown name, a negative thickness, a bad axis).
- **`bad-point`:** an `xyz` that can't be placed on its face (an in-plane coordinate missing, or off the plane).
- **Changed messages, existing codes:** `unit-mismatch` (no longer "no area quantities"), `reference-cardinality` (names the uses that take pieces) and `feature-failed` (names edges).

## 11. Out of scope (later)

- A box sized from its contents. That needs geometry inside `build()`; a `Stack` along x and y covers it by hand.
- Solving placement constraints.
- A sliding-door kit, latches and detents.
- Button and window cutout specs.
- An edge-supported board in the housing-electronics skill.
- `compare -o` for non-length params.
- `card-available` firing on a bought-in holder.

## 12. Success criteria

1. **Unit tests** pin the units rules, `Stack` (the probe's listed levels give 27.2mm; `levels.check` passes and fails with both ends named), the `xyz` projection on top, side and turned faces, and the D-bore `.diameter`.
2. **Real models:**
   - a split-face port works in `gap()`;
   - a feature, an instance and a datum all measure;
   - an overlapping pair names its overlap box within 0.01mm of the true one;
   - the probe's failing rim chamfer names its edges and the size that works;
   - a lid with its own `print_direction` gets the right lints and `--each` pose while its base doesn't.
3. **Output:** a passing build prints one checks line.
4. **The after-probe:** the same handheld brief, run by a fresh agent. Expected: noticeably fewer tool calls than 95, no hand-written stack class, no hand (u, v) conversion, no failure whose location had to be worked out by arithmetic, and fewer stuck points than the probe's 16.

## Decisions

- **A `Stack` is a value, not a solver.** Every surveyed layout tool that solves (CadQuery `solve()`, skeleton rebuilds) draws complaints about fragility. Sums the agent can read back and check are the AI-native step.
- **Points are in the part's own coordinates,** not the world's. A part doesn't know where it is placed, and its cache key must not depend on that.
- **Reducing over refusing,** as every measure tool in the survey does. A refusal costs an agent a tool call, while a reduction that says what it did costs nothing.
- **Bisection only on failure,** so a passing build pays nothing for it.
- **Quiet output by default,** because an agent re-reads every build's text; nothing is lost from the JSON.

## Outcome

Built in 10 planned tasks plus a final fix round, from `0c7a33c`, with master's tagging speedups merged in (`9a692f5`). The plan's 26 decisions are in its "Decisions made while planning". The controller changed the following during review:

- **Inspect** keeps the points in evaluation order.
- **Overlaps** are reported per piece, largest first.
- **A failing fillet or chamfer's leave-out suggestion** is a pasteable loop over every working edge pair. Its retries have a 10s budget besides the 64-operation cap, and a failure in tagging is reported as such.
- **Lint flags** carry both a cut's tag and the body's, so existing allows keep working.
- **The custom-hardware example** is an M8 bolt and an M5 insert, now that M2 is in the catalog.
- **The help** no longer teaches the `h - H/2` offset formula. Moving to `xyz` exposed it putting both enclosure examples' USB recess 1mm low.

The after-probe's gaps were fixed before merge:
- `at_each` takes `xyz`;
- `levels.check(within=True)`;
- `screw_fits` names the nearest stock lengths;
- `--no-skills` / MCP `skills=False`.

**Criteria:**
1. Unit tests: `tests/layout/` (`test_units`, `test_stack`, `test_xyz`, `test_measure_reduce`, `test_checks_where`, `test_print_direction`, `test_catalog_allow`, `test_quiet_report`, `test_discovery`), plus `tests/kernel` for edge retries. The probe's listed levels sum to 27.2mm.
2. Real models:
   - split-face ports and datum planes in `gap()`;
   - features and instances measure;
   - two-peg overlaps reported per piece;
   - the probe's rim chamfer names 4 of 18 edges, and "0.39mm works on all 18" builds;
   - a lid's own `print_direction` drives its lints and `--each` pose.
3. A passing build prints one counts line.
4. The after-probe (`docs/superpowers/practice/l1-probe-after/project/REPORT.md`):
   - about 55 tool calls against about 95, and 26 checks against 18;
   - the heights come from aicad's `Stack` (sum = bbox 27.4mm);
   - `xyz` was used throughout;
   - no failure had to be located by arithmetic.

   Of the first probe's 16 stuck points, 7 are gone, 3 reduced, 4 remain, 1 was not hit and 2 are n/a. The new stuck points are mostly design knowledge outside L1.

**Changes to existing tests:**
- the quiet report: about 45 assertions in CLI/MCP text tests, listed in the plan, plus `test_schema.py:186`;
- the units refusal pins;
- cache-format pins 9 → 10 (`test_serialize.py`, `test_m2d_cut_cache.py`);
- `test_gap_check.py::test_gap_needs_faces` and the `test_checks.py` patch target;
- `test_explain.py` (three edits);
- `test_project.py:325` (the bolt list);
- `test_m2d_lints.py:298`, `holes/test_kernel.py:373`, `test_m2d_friction.py:404`, `test_guides.py:192` and `test_skills.py:271`.

**Carry-overs:**
- **From the after-probe (design knowledge):**
  - a board carrier that fills the footprint (hang it from the lid);
  - slide- and screw-door recipes;
  - a reach check for buttons through a shell;
  - keep-outs among one part's own features;
  - `compare` across two structures;
  - a Box placed on a bottom face reads upside down (documented, easy to trip);
  - `port-obstructed`'s sampling instability;
  - `card-available` on a bought-in holder;
  - no ISO M2 flat head.
- **Left and recorded:**
  - a pattern of D-bores is located at its faces' centroid;
  - `screw_fits`' "raise the post" wording is fixed text;
  - `--no-skills` doesn't drop the cards block;
  - a void spanning more than half a hole's circumference at one slice;
  - inch screw names show their length in mm;
  - `_build_volume` ignores print direction;
  - copying or pickling a `Stack` raises a misleading error.
- **Later scope:** a box sized from its contents, constraint solving.

