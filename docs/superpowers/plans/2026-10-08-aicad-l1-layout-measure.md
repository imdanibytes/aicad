# L1: layout and measuring without hand arithmetic — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an agent state a layout once and read it everywhere: quantities that carry areas and volumes, named levels (`Stack`) with a check that keeps them and the geometry one source of truth, part-frame points (`xyz`) wherever a face offset is taken, measures and checks that reduce what they are given instead of refusing it, failures that say where (gaps, overlaps, fillets and chamfers), quiet check reports, a per-part print direction, M2 hardware and `allow(on=<a Cut>)`.

**Architecture:** The values are pure Python in `aicad.core` (`units`: dimension algebra, `sqrt`, `hypot`; `stack`: `Stack`; `xyz`: `PartPoint`), never importing OCP or `aicad.kernel`. Everything that needs geometry is resolved in the kernel at evaluation or measurement: `kernel/points.py` projects an `xyz` onto the face frame it is used on; `kernel/measure.py` measures `StackCheck`, a gap to a plane, and names an overlap's box and faces; `kernel/edge_retry.py` retries a failed fillet or chamfer edge by edge through the op itself; `aicad.process.print_direction_of` resolves a part's own print direction for every reader. The text form (`diagnostics.format_result`) leads with its counts line and spells failures out; the JSON reply is unchanged.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `BRepExtrema_DistShapeShape`, `BRepAlgoAPI_Common` history, `BRepFilletAPI_MakeChamfer/MakeFillet`, `TopExp.MapShapesAndAncestors_s`), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-08-aicad-l1-layout-measure-design.md` (approved 2026-10-08; binding). The probe: `docs/superpowers/practice/l1-probe/project/REPORT.md` and its model `parts/gadget.py`. Research: `docs/superpowers/research/research_notes/Layout and measuring in CAD/` (`layout.md`, `measuring.md`).

## Decisions made while planning

Where the spec is open, or conflicts with how the code works, this plan decides (each consistent with the spec's principles: state a relation once, reduce don't refuse, failures say where, quiet when passing):

1. **Today's text form already only counts passing checks** (`diagnostics.format_result`, :247-310: errors, FAIL rows, warnings, info, then `ok — 18 checks passed, 1 warning, 1 info` as the *last* line). The probe's "35 lines" were the part tree, the rows and the skills block. So §6 is done as: the counts line moves to the **first** line of the text form, its counts read `N checks passed, N failed` (`ok — 18 checks passed, 1 failed, 1 warning, 1 info`; errors first when there are any: `FAILED — 1 error, 0 checks passed`); the status word (`ok —`/`FAILED —`) stays so `aicad test` and the MCP status line keep parsing it; each failed check's row gains a detail line `    measured X; required Y` with each half shown only when it is set and not already in its message (most messages already say both, so most failures gain nothing); passing checks are listed as `pass` rows after the failed ones only with `aicad build --checks`, `aicad test --checks`, or MCP `checks="all"`.
2. **The quiet report is Task 1.** Moving the counts line to the top breaks the most existing CLI/MCP/text tests of anything in L1 (about 45 assertions, listed in Task 1); landing it first means every later task's tests assert the new form once, and no task leaves the suite half-migrated.
3. **The skills block after a build is unchanged.** It is the skills' contract (M2d/M2e), not check output; if the after-probe calls it noise, that is a carry-over.
4. **`checks` is a worker param of the `build` and `test` actions only** (not of `BUILD_PARAMS`), so `format_result` renders pass rows in the worker exactly as in the CLI (parity, sources relative to the project root) and `tests/test_worker_actions.py:307-311`'s parameter list for `measure` is untouched.
5. **Units:** a dimension is a power of length (length 1, area 2, volume 3). `*` adds powers, `/` subtracts them, `** n` multiplies (whole n only). Power 0 is a plain number (`area / area`, `q ** 0`), as `length / length` is today; a negative power or one above 3 is refused (`unit-mismatch`) naming what was computed (`3mm² * 4mm² is a length⁴; aicad has lengths (mm), areas (mm2) and volumes (mm3)`); a fractional power is refused pointing at `sqrt()`. Angles, masses, densities, stresses and forces keep "only by plain numbers". `mm2` is new, exported like `mm3`. `sqrt` and `hypot` also take plain numbers (then they are `math.sqrt`/`math.hypot`).
6. **`Stack.height` is the sum of the thicknesses**; `top(last) == start + height`. `between(a, b)` is a length, `top(b) - bottom(a)`, refused (`bad-stack`) when `b` lies below `a`. `with_(**changes)` changes existing layers only (an unknown name is `bad-stack`); it never adds or reorders. `start` and `axis` cannot name a layer (they are the keyword arguments).
7. **`levels.check(layer, part, tol=0.01*mm, *, name=None)`** takes a direct child (or `self`, or a part pattern: each instance must span the level), reads its whole placed subtree's tight bounding box in the checking part's frame along the stack's axis, and fails naming both ends (`holder spans z 2.4..17.6mm, its level is 2.4..17.4mm: 0.2mm proud of its top`). The declaration is `aicad.checks.StackCheck`; its default name is `stack(<layer>, <part>)`.
8. **`xyz` resolves at evaluation, on the frame the offset is applied to** (`placement_frame`'s `base`, a `Holes`' drilled frame, a child part's target frame): `(u, v) = ((P − o)·u, (P − o)·v)`. A left-out coordinate is allowed only when the face's normal lies along that axis (within 1e-9) and takes the plane's value; a given point more than **0.01mm** off the plane along n is `bad-point`. `xyz` with a pattern of faces (`.on(standoffs.top)`, `Holes(...).through(pattern)`) is `bad-point` at record time: each face of a pattern has its own (u, v). `at_each` poses and `Datum.frame(at=)` keep their (u, v, n): the spec names neither. A child part's `.on(face, offset=xyz(...))` takes the point in the assembly's axes.
9. **Resolved points are recorded on `LocalBody.points`** (`{feature: [(PartPoint, u, v), ...]}`), threaded and cached exactly as M6a's `drilled` is (cache format 10), so `aicad inspect` shows them on a cache hit too.
10. **`Sketch.polygon`'s clockwise refusal** keeps its sentence and appends `; reversed: points=[(…*mm, …*mm), ...]`, ready to paste.
11. **Measure reductions use the `bbox()` contribution rule** (`_feature_target`: a feature's own faces, shared faces clipped to its tools) for every function and property, not only `bbox()`. `.count` of a feature or pattern keeps today's refusal (inspect counts instances, `count` counts faces), and the bare dict of a reduced feature leaves `count` out. The reply gains an additive `"note"` (`as its 6 faces`), shown in the text form in parentheses.
12. **`.diameter`/`.radius` of a mixed face set** (cylinders and other faces: a D-bore's wall) read the cylinders when they share one axis (within 1e-6) and one radius, and note the rest (`and 1 flat face`). An all-cylinder set keeps today's radius-only rule (a pattern of holes of one size still measures), and an all-planar set its outline-circle rule.
13. **`.axis` is a soft property:** a path whose last name is `axis` is first tried as a path (the wood kit's hinge `axis` datum, the cells card's `axis`, the mech kit's `axis` ports and the bearing-block example's `axis` all exist), and only when that names nothing is it the property. So `axis` is not added to the reserved feature names (`core.graph.MEASURE_NAMES`); `bbox_center` is. The bare face-set dict keeps today's six keys; `.axis` and `.bbox_center` are asked for by name.
14. **`gap()` to a frame or datum port** measures against the infinite plane (`plane_distance`, moved from `measure_expr._plane_distance` into `kernel.measure` and shared); two frame ends must be parallel (their separation), else the check fails `not-measurable` ("they meet"). A gap may also name the checking part's own `Datum`.
15. **Points in failure messages are in the checking part's frame** (its placement inverted; the root's is the world), as the spec says for overlaps; `CheckResult.location` stays world (JSON unchanged). Coordinates are rounded to 0.01mm in messages.
16. **An overlap's bounding faces are read from the boolean's history** (`BRepAlgoAPI_Common.Modified`, plus faces kept whole), named by their tags (`face_label`), at most 4 per part then `and N more`. `render --highlight diagnostics` already marks a failed check's location; a failed `no_interference` also highlights those faces, through a new `CheckResult.marks` (world points, not in `to_dict()`).
17. **The edge retry runs through the op itself** (`ops.chamfer(..., trial=True)` / `ops.fillet(..., trial=True)`), so every retry's `MakeFillet::Build` sits in the frame chain `tests/kernel/fuzz_isolation.py`'s `KNOWN_SITES["fillet"]` already allows, and no new crash site is added. Trials skip the explainer. Failing edges are found by halving the edge set (an edge alone that fails is named; a group whose halves both work is reported as failing together); the largest size that works on all edges is bisected on a 0.01mm grid (`floor((lo+hi)/2, 0.01)`), at most 8 tries; every `Build()` counts toward the cap of 64. The explainer's `cause`, when there is one, stays in the message and in `err.cause` (so `tests/test_chamfer.py`'s cause assertion holds).
18. **The failed edge report's message** is `"<head> on K of N edges: <edges>[; <cause>]; <size> works on all N[; or leave them out: edges_between=(a, b), ...][ (stopped at 64 operations: ...)]"`, `<head>` being today's `chamfer d=0.4mm failed`. "Leave them out" lists each pair of face roles whose edges all work (at most 4).
19. **A part's `print_direction`** is a class attribute (a 3-tuple of numbers, not all zero), resolved like `process` (`process._declared`: own, then the nearest ancestor, then the profile); a bad value is `bad-profile` at the class line that set it (the part's override of a profile value; no new code). Its cache key carries the effective direction only where the recording read `print_direction` (spec holes, as M6a), substituted as the effective process is, with `project_print_direction` beside it: lint-only profile changes stay cache hits (`tests/test_worker_actions.py:462`).
20. **`render --print`** needs `--part`, and renders that part's own body only (not its children), moved by the same transform `export --each` applies (`export.print_trsf`); MCP `render(print_pose=True)`.
21. **M2:** `M2` (ISO 4762: head 3.8, k 2.0; ISO 4032 nut 4.0 across flats, 1.6 high; pitch 0.4; ISO 273 2.2/2.4/2.6) and `M2_HEATSET` (Ruthex: hole 3.2, 4.0 long, min wall 1.3), both cited from the M6a research notes, plus `COUNTERBORE["M2"] = 4.4mm` (Machinery's Handbook, the same notes' table) so `hole.clearance(M2, seat="counterbore")` resolves. `M2` lists before `M2_5` in `ITEMS`.
22. **`allow(code, on=<a Cut>)`:** the cuts of a part's parent (`core.boolean.cuts_of`) join that part's timeline in `lint._face_sources`, after its own features, so a face a cut made carries the cut's tag as its latest and the diagnostic's source is the `Cut(...)` line; and an allow `on=<a child part>` also covers the cuts into that child (`core.part.allow_covers`), so friction-79's `on=self.base` keeps covering everything of the base. The allow is declared where the cut is (the assembly), as every scoped allow is.
23. **`aicad help layout`** lives in `src/aicad/layout_help.py` (`layout_text()`), served as `aicad://reference/layout`; its worked snippet is built by `tests/layout/test_discovery.py`.
24. **The fdm-enclosures guide stays at 398 lines or fewer:** its print-orientation bullet (:110-114) is rewritten one line shorter, which pays for the import line the `Stack`/`xyz` edits add.
25. **`aicad.core.stack` and `aicad.core.xyz` are covered by `tests/test_meta.py`'s `PURE`** (`"aicad.core"` is in it), so no purity test of their own.
26. **The build cache keys a `Stack` by value** (`cache._plain_key`), so a part holding one as a class attribute stays cacheable; a module-level stack is already covered by the source scan. A `PartPoint` is a frozen dataclass and keys as one.

## File structure

- `src/aicad/diagnostics.py`: `format_result(result, root=None, *, passed=False)` (counts line first, detail lines, pass rows); new codes `bad-stack`, `bad-point` in `STOPPING`.
- `src/aicad/replies.py`: `test_text(out, checks=False)`, `build_status` read the first line; `measure_text` shows `note`; inspect shows resolved points.
- `src/aicad/cli.py`, `src/aicad/mcp_server.py`, `src/aicad/actions.py`, `src/aicad/worker.py`: `--checks` / `checks="all"`; `render --print` / `print_pose`; `help layout` / `aicad://reference/layout`.
- `src/aicad/core/units.py`: the dimension algebra, `__pow__`, `mm2`, `sqrt`, `hypot`.
- `src/aicad/core/stack.py` (new, pure): `Stack`, `StackError`.
- `src/aicad/core/xyz.py` (new, pure): `PartPoint`, `xyz()`, `PointError`.
- `src/aicad/core/placement.py`, `src/aicad/core/part.py`, `src/aicad/core/features.py`, `src/aicad/core/sketch.py`, `src/aicad/core/graph.py`: `xyz` accepted where a face offset is; `Placement.point`; the polygon refusal; `print_direction` part attribute; `bbox_center` reserved.
- `src/aicad/checks.py`: `StackCheck`, `CheckResult.marks`, `gap()` taking frame and datum ports.
- `src/aicad/kernel/points.py` (new): `uv_of`, `hole_offsets`.
- `src/aicad/kernel/evaluate.py`, `src/aicad/kernel/holes.py`, `src/aicad/kernel/hole_checks.py`, `src/aicad/kernel/serialize.py`, `src/aicad/cache.py`: resolved points, `LocalBody.points`, format 10, the per-part direction, the key.
- `src/aicad/kernel/measure.py`: `StackCheck`, the gap to a plane and its nearest faces, the overlap's box and faces, the per-part `max_overhang`; `plane_distance`, `frame_separation`.
- `src/aicad/kernel/measure_expr.py`, `src/aicad/measure_parse.py`: reductions, notes, `.axis`, `.bbox_center`, the mixed diameter.
- `src/aicad/kernel/edge_retry.py` (new), `src/aicad/kernel/ops.py`, `src/aicad/kernel/tagged.py`: the failed fillet/chamfer report.
- `src/aicad/process.py`, `src/aicad/kernel/lint.py`, `src/aicad/kernel/export.py`, `src/aicad/kernel/render.py`: `print_direction_of` and its readers; `print_trsf`; `--print`; the cut flags.
- `src/aicad/catalog/data.py`, `src/aicad/catalog/__init__.py`, `src/aicad/__init__.py`: `M2`, `M2_HEATSET`; exports `Stack`, `xyz`, `sqrt`, `hypot`, `mm2`.
- `src/aicad/layout_help.py` (new): `layout_text()`.
- Docs: `src/aicad/skills/housing-electronics/` (SKILL.md, example), `src/aicad/skills/designing-for-fdm/` (SKILL.md, resources/decisions.md), `src/aicad/guides/fdm-enclosures.md`, `examples/enclosure/parts/enclosure.py`, `README.md`, the main spec (§4.2, §4.3, §6, §10), `docs/superpowers/occt-issues.md`, the roadmap.
- Tests: `tests/layout/` (new): `__init__.py`, `test_quiet_report.py`, `test_units.py`, `test_stack.py`, `test_xyz.py`, `test_measure_reduce.py`, `test_checks_where.py`, `test_edge_retry.py`, `test_print_direction.py`, `test_catalog_allow.py`, `test_discovery.py`; fixture `tests/fixtures/projects/l1_gadget/` (a frozen copy of the probe's project, Task 7).

## Global Constraints

From the spec (verbatim):

- "**State a relation once and read it everywhere.** Named levels and part-frame points replace sums and frame conversions the agent writes itself."
- "**Reduce, don't refuse.** A measure or check takes what the agent names: a feature, a pattern instance, a split face, a datum. It reduces it to geometry and says what it reduced to."
- "**Failures say where.** Every geometric failure names a location: an overlap's box, a failing edge's position and faces, the nearest points of a gap."
- "**Quiet when passing.** Passing checks are a count, and failures are spelled out."
- Units: "length × length → area (`mm2`); area × length → volume (`mm3`); area / length → length"; "`q ** n` for whole n, with a length to the power 1, 2 or 3; `sqrt(area)` → length; `hypot(*lengths)` → length." "`sqrt` and `hypot` are exported from `aicad`. A dimension with no unit in aicad (length⁴, for example) is refused, and the message names what was computed. The "no area quantities yet" refusal is gone. Angles and plain numbers keep today's rules."
- Stack: "`Stack(*, start=0*mm, axis="z", **layers)` is a frozen value. It keeps the order given, and every thickness is a length ≥ 0. `axis` is `"x"`, `"y"` or `"z"`"; "`bottom`, `top` and `[name]` are lengths in the frame of the part that holds the stack. An unknown name is refused with the names that exist."; "`levels.with_(oled=5*mm)` returns a new stack. Nothing is solved or optimised"; "**`levels.check(name, part, tol=0.01*mm)`** ... passes when the direct child `part`, as placed, spans exactly that level along the axis, within `tol`. Its failure names both ends: "holder spans z 2.4..17.6mm, its level is 2.4..17.4mm: 0.2mm proud of its top"."
- xyz: "The point is projected onto the face along the face's normal. A coordinate may be left out only when it lies along the face's normal ... Leaving out an in-plane coordinate is refused, naming the face's axes." "A point given off the face's plane by more than 0.01mm along the normal is refused too, with how far off it is." "**Inspection** shows the resolved (u, v) as well". "`Sketch.polygon` keeps its counterclockwise rule. Its refusal now also gives the points reversed, ready to paste."
- Measures: "A feature or pattern instance measures as the union of its faces in `aicad measure` and in `distance()`, `bbox()`, `area()` and `.center`. The reply says "(as its 6 faces)"." "A face split by later cuts stays usable as its pieces in `gap()`, `distance()` and `measure`. Only a use that needs one frame (`joint`, `.on`) keeps today's `reference-cardinality` error, and that error now names the uses that take pieces." "`.diameter` and `.radius` of a face set read its cylindrical pieces when they share one axis and radius: a D-bore's arc. The reply notes the flat ("and 1 flat face")." "`.axis` is new ... **`.center`** stays the centroid of the face as cut, and its help now says so; `.bbox_center` is new." "`gap()` accepts a frame or datum port. Its plane is infinite ... Between two parallel frames, it is the planes' separation." "`distance()` and a failing `gap()` report the nearest points and the face each lies on." "A failing `no_interference` reports the overlap's volume, its bounding box and centre (in the checking part's frame), and the faces of each part that bound it. `render --highlight` can show it."
- Fillets and chamfers: "aicad retries edge by edge, only on failure: 1. Name the failing edges: their positions (midpoints), lengths and the two face roles each joins. 2. Find the largest size that works on all edges, by bisection, at most 8 tries. 3. Report both". "Each failure's retries are capped at 64 operations. Past the cap, the message says so and names what it has found."
- Quiet reports: "`aicad build`, `test` and the MCP text reply print one line, `18 checks passed, 1 failed, 1 warning, 1 info`, then every failed check in full with measured, required and fix, then warnings. Passing checks are listed only with `--checks` (CLI) or `checks="all"` (MCP)." "**Unchanged:** the JSON reply, and `aicad test`'s exit codes."
- Print direction: "A part class may set `print_direction = (0, 0, -1)` (a class attribute, like `process`). Its nearest ancestor's setting applies first, then the profile's `[fdm] print_direction`." "The print lints, `max_overhang()`, the hole teardrop rule, the hole checks and `export --each`'s pose all read the part's own direction." "The part's effective direction is in its cache key." "`render --print` renders a part in its print pose, as `export --each` writes it."
- Catalog: "ISO 4762 M2 (head 3.8, k 2.0, pitch 0.4; ISO 273 2.2/2.4/2.6) and `M2_HEATSET` (Ruthex M2: hole 3.2, length 4.0, min wall 1.3). Both come with sources from the M6a research."
- "`allow(code, on=<a Cut>)` suppresses the diagnostics on the faces that cut made, including a `cut_by` Tool's cut."
- Discovery: "`aicad help layout` covers `Stack`, `xyz`, the measure reductions, `gap()` to a plane and per-part print direction. It has a worked snippet, built by a test. The housing-electronics skill and the fdm-enclosures guide replace their hand sums with a `Stack` and `xyz`. `examples/enclosure` uses a `Stack` for its heights, and the README gets a short "Layout" section."
- Codes: "**`bad-stack`:** a stack misused (an unknown name, a negative thickness, a bad axis)." "**`bad-point`:** an `xyz` that can't be placed on its face (an in-plane coordinate missing, or off the plane)." "**Changed messages, existing codes:** `unit-mismatch` (no longer "no area quantities"), `reference-cardinality` (names the uses that take pieces) and `feature-failed` (names edges)."
- Out of scope (spec §11): a box sized from its contents; solving placement constraints; a sliding-door kit, latches and detents; button and window cutout specs; an edge-supported board in housing-electronics; `compare -o` for non-length params; `card-available` firing on a bought-in holder.
- Success criteria (spec §12) are pinned by the tests named in "Success criteria → their tests or evidence" at the end.

Project rules:

- **Purity:** `aicad.core.units`, `aicad.core.stack` and `aicad.core.xyz` never import OCP or `aicad.kernel` (covered by `tests/test_meta.py`'s `PURE`, which holds `"aicad.core"`). `aicad.checks`, `aicad.measure_parse`, `aicad.replies`, `aicad.layout_help` stay pure too.
- **Old behaviour:** unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. If a test outside the list fails, the change is wrong, not the test (stop and report).
- **Errors:** every refusal is an `AicadError` with a code, reported at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). New codes go in a set in `aicad.diagnostics` and in main spec §4.2 (`tests/test_meta.py`).
- **Units:** lengths are `Quantity` (`mm`), areas `mm2`, volumes `mm3`, angles `deg`; internals compute in floats (mm) and return Quantities.
- **Interfaces:** the CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added (`note` on a measure reply), never changed.
- **OCCT:** run crash-prone OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: OCCT-041), with its Index row, in the same commit as its guard.
- **Tests:** run with `uv run pytest <files> -q`, targeted files only. Only one full suite in the milestone (about 20 minutes): the controller runs it in Task 11. Never run two suites at once; sweep stray python processes of your own afterwards (`pgrep -fl python`).
- **Size caps:** `src/aicad/guides/fdm-enclosures.md` stays under its 400-line test cap (`tests/test_guides.py:74-78`, `len(text.split("\n")) < 400`; it is 398 lines today).
- **Commits:** local only, never push, on branch `l1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product; once a feature is correct and tested, stop. Evaluation is one probe session (Task 11), no scored harness.

## Names used in every task

| name | where | what |
|---|---|---|
| `format_result(result, root=None, *, passed=False) -> str` | `aicad.diagnostics` | counts line first; `passed` adds `pass` rows |
| `test_text(out, checks=False)`, `build_status(text)` (first line) | `aicad.replies` | |
| `run_tests(directory, *, cache=None, debug=False, determinism=False, checks=False)` | `aicad.actions` | |
| `mm2`, `sqrt(x)`, `hypot(*xs)`, `Quantity.__pow__` | `aicad.core.units`, `aicad` | |
| `Stack(*, start=0*mm, axis="z", **layers)`: `.names`, `.start`, `.axis`, `.thickness(name)`, `.bottom(name)`, `.top(name)`, `[name]`, `.height`, `.between(a, b)`, `.with_(**changes)`, `.explain()`, `.check(layer, part, tol=0.01*mm, *, name=None)`; `StackError` (`bad-stack`) | `aicad.core.stack`, `aicad` | |
| `StackCheck(stack, layer, part, tol)` | `aicad.checks` | measured in `kernel.measure._stack_check` |
| `xyz(x=None, y=None, z=None) -> PartPoint`; `PartPoint(x, y, z, source)` (mm floats or None), `.coords`; `PointError` (`bad-point`) | `aicad.core.xyz`, `aicad` | |
| `Placement.point: PartPoint \| None` | `aicad.core.placement` | |
| `uv_of(point, frame, face: str, path: str \| None = None) -> (u, v)`, `hole_offsets(holes, frame) -> list[(u, v)]`, `POINT_TOL = 0.01` | `aicad.kernel.points` | |
| `LocalBody.points`, `Built.points`: `{feature: [(PartPoint, u, v), ...]}` | `aicad.kernel.evaluate` | cache format 10 |
| `plane_distance(frame, shape) -> (value, (p, q))`, `frame_separation(a, b) -> (value, (p, q))`, `FramesMeet` | `aicad.kernel.measure` | |
| `CheckResult.marks: tuple` (world points, not in `to_dict()`) | `aicad.checks` | |
| measure reply `"note"`; `REF_PROPERTIES` + `"axis"`, `"bbox_center"`; `BARE_REF_PROPERTIES`; `SOFT_PROPERTIES = ("axis",)` | `aicad.kernel.measure_expr`, `aicad.measure_parse` | |
| `EdgeInfo(mid, length, faces)`, `EdgeReport`, `edge_report(target, edges, size, works) -> EdgeReport`, `MAX_OPS = 64`, `MAX_TRIES = 8`, `GRID = 0.01` | `aicad.kernel.edge_retry` | |
| `ops.chamfer(target, edges, d, feature, *, trial=False)`, `ops.fillet(target, edges, r, feature, *, trial=False)`; `KernelOpError.edges`, `.with_edges(head, report)` | `aicad.kernel.ops`, `aicad.kernel.tagged` | |
| `Part.print_direction: tuple \| None = None`; `print_direction_of(part, profile) -> Resolved` | `aicad.core.part`, `aicad.process` | |
| `print_trsf(shape, direction) -> gp_Trsf`, `print_pose(shape, direction)` | `aicad.kernel.export` | |
| `render(result, *, ..., print_pose=False)` | `aicad.kernel.render` | CLI `--print`, MCP `print_pose` |
| `M2`, `M2_HEATSET`, `COUNTERBORE["M2"]` | `aicad.catalog.data`, `aicad` | |
| `layout_text()`, `LAYOUT_URI = "aicad://reference/layout"` | `aicad.layout_help`, `aicad.mcp_server` | |
| codes `bad-stack`, `bad-point` | `aicad.diagnostics.STOPPING` | |

## The numbers (shared by Tasks 3, 7 and 11)

The probe's levels, bottom to top along +z (spec §2, §12): rail 0.8, door 1.6, holder 15, under_board 0.2, ledge 1.8, board 1.6, oled 4, over_oled 0.6, lid 1.6 — **height 27.2mm** (the probe wrote 27.0). Board **19.4..21.0mm**, holder **2.4..17.4mm**, door 0.8..2.4mm, lid 25.6..27.2mm.

The probe's rim chamfer, measured while planning (`Chamfer(0.4*mm, edges_of=self.body.top)` on `gadget.Base` without its four `edges_between` chamfers; `tools/quiet.py`, 2026-10-08): the top face has **18 edges**; the whole set fails at 0.4mm; **4 fail alone**: two 0.227mm edges at (-29.12, ±16.12, 25.4) and the two boss arcs, 9.652mm long, at (-25.68, ±12.68, 25.4); the other 14 together pass; bisecting the whole set downward from 0.4 every size tried passes up to 0.3984375 (float bisection), so on the 0.01mm grid **0.39mm works on all 18**. Each trial took about 5ms.

---
### Task 1: Quiet check reports: the counts line first, failures spelled out, passes on request

**Files:**
- Modify: `src/aicad/diagnostics.py` (`_check_message` at :238-244, `format_result` at :247-310), `src/aicad/replies.py` (`test_text` at :601-628, `build_status` at :649-653), `src/aicad/actions.py` (`run_tests` at :614-656, `ACTIONS["build"]`/`["test"]` at :663-664), `src/aicad/worker.py` (`build_then_act`'s `"text"` at :217), `src/aicad/cli.py` (module docstring :35-54, `cmd_build` :262-277, `cmd_test` :392-404, the `build` parser :576 and the `test` parser :650-655), `src/aicad/mcp_server.py` (module docstring :12-25, `build` :394-422, `test` :574-586), `README.md` (:51-57, :213-221), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.3 (:594-601) and §6 (the `build` and `test` rows near :991).
- Create: `tests/layout/__init__.py` (empty), `tests/layout/test_quiet_report.py`.
- Edit (listed below, each with its reason): tests whose assertions read the counts line as the last line, or the first row as line 0, or the old count order.

**Interfaces:**
- *Consumes:* `BuildResult` (`diagnostics`, `checks`, `ok`, `root`), `CheckResult` (`measured`, `expected`, `message`, `passed`, `source`), `aicad.errors._text`.
- *Produces:*
  - `format_result(result, root=None, *, passed: bool = False) -> str`: line 1 `"<ok|FAILED> — [N error(s), ]N check(s) passed[, N failed][, N warning(s)][, N info]"`; then error rows, failed-check rows (each followed by `"    measured X; required Y"` when either half is set and not already in its message), `pass` rows when `passed`, warning rows, info rows.
  - `replies.build_status(text) -> "build " + text.splitlines()[0]`; `replies.test_text(out, checks=False)`: each file's counts from its text's first line; rows under a file when it failed or `checks`.
  - `run_tests(directory, *, cache=None, debug=False, determinism=False, checks=False)`; actions `build` and `test` take `checks: bool` (default false).
  - CLI `aicad build FILE --checks`, `aicad test [DIR] --checks`; MCP `build(..., checks="failed"|"all")`, `test(..., checks="failed"|"all")`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_quiet_report.py`:

```python
"""Quiet check reports (L1 spec §6): the text form leads with one counts line, `18 checks passed, 1 failed, 1
warning, 1 info`, spells each failed check out (measured, required, its fix in its message), and lists passing
checks only with `--checks` (CLI) or `checks="all"` (MCP). The JSON reply and `aicad test`'s exit codes are
unchanged."""
import json
from pathlib import Path

import pytest

from aicad import Box, BuildResult, CheckResult, Diagnostic, Part, build, check, format_result, mm
from aicad.cli import main
from aicad.replies import build_status, test_text

PROJECT = '''from aicad import Box, Part, check, min_wall, mm


class Plate(Part):
    """A 40 x 20 x 0.6mm plate: under the default 0.8mm min_wall, so it warns; one check of three fails."""

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 0.6 * mm)

    def checks(self):
        yield min_wall(0.5 * mm)
        yield check("wide enough", self.body is not None)
        yield check("thick enough", False, measured=0.6 * mm, expected=">= 2mm")


__main_part__ = Plate
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "plate"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "plate.py").write_text(PROJECT)
    monkeypatch.chdir(root)
    return root


def result_of(checks=(), diagnostics=()):
    return BuildResult(built=None, diagnostics=list(diagnostics), checks=list(checks))


def test_the_counts_line_comes_first_and_counts_as_the_spec_writes_it():
    passed = [CheckResult(f"c{i}", "a", "pass", "passed") for i in range(18)]
    failed = CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", source="a.py:9")
    warning = Diagnostic("warning", "thin-wall", "a", "wall is 0.5mm thick", source="a.py:3")
    info = Diagnostic("info", "unused-port", "a.tip", "port 'tip' is not used", source="a.py:7")
    lines = format_result(result_of([*passed, failed], [warning, info])).splitlines()
    assert lines[0] == "FAILED — 18 checks passed, 1 failed, 1 warning, 1 info"
    assert [line.split()[2] for line in lines[1:]] == ["FAIL", "warning", "info"]


def test_a_passing_build_is_one_line():
    passed = [CheckResult(f"c{i}", "a", "pass", "passed") for i in range(18)]
    assert format_result(result_of(passed)) == "ok — 18 checks passed"


def test_errors_lead_the_counts():
    error = Diagnostic("error", "feature-failed", "a.round", "fillet r=3mm failed", source="a.py:4")
    assert format_result(result_of([], [error])).splitlines()[0] == "FAILED — 1 error, 0 checks passed"


def test_a_failed_check_gives_measured_and_required_when_its_message_does_not():
    bare = CheckResult("gap", "a", "fail", "too close", measured=0.1 * mm, expected=">= 0.15mm", source="a.py:2")
    lines = format_result(result_of([bare])).splitlines()
    assert lines[1].startswith("a.py:2") and lines[1].endswith("too close")
    assert lines[2] == "    measured 0.1mm; required >= 0.15mm"


def test_a_message_that_already_says_both_gets_no_detail_line():
    said = CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", measured=3.1 * mm,
                       expected=">= 4mm", source="a.py:9")
    assert len(format_result(result_of([said])).splitlines()) == 2


def test_passing_checks_are_listed_only_on_request():
    checks = [CheckResult("wide", "a", "pass", "passed", source="a.py:1"),
              CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", source="a.py:2")]
    quiet = format_result(result_of(checks)).splitlines()
    loud = format_result(result_of(checks), passed=True).splitlines()
    assert not any("  pass  " in line for line in quiet)
    assert [line.split()[2] for line in loud[1:]] == ["FAIL", "pass"]


def test_build_status_and_test_text_read_the_first_line():
    text = "FAILED — 0 checks passed, 1 failed\na.py:2  a  FAIL  reach  measured 3.1mm, expected >= 4mm"
    assert build_status(text) == "build FAILED — 0 checks passed, 1 failed"
    out = {"root": "/r", "skipped": [], "parts": [
        {"target": "parts/a.py", "ok": False, "text": text, "result": {}},
        {"target": "parts/b.py", "ok": True, "text": "ok — 2 checks passed\nb.py:1  b  pass  wide  passed",
         "result": {}}]}
    assert test_text(out) == ["parts/a.py  FAILED — 0 checks passed, 1 failed",
                              "  a.py:2  a  FAIL  reach  measured 3.1mm, expected >= 4mm",
                              "parts/b.py  ok — 2 checks passed",
                              "FAILED — 1 of 2 parts failed"]
    assert "  b.py:1  b  pass  wide  passed" in test_text(out, checks=True)


def test_the_cli_build_and_test_take_checks(project, capsys):
    assert main(["build", "parts/plate.py"]) == 1
    quiet = capsys.readouterr().out.splitlines()
    status = quiet[1]  # the tree's one line, then the counts line
    assert status == "FAILED — 2 checks passed, 1 failed, 1 warning", quiet
    assert not any("  pass  " in line for line in quiet)
    assert main(["build", "parts/plate.py", "--checks"]) == 1
    loud = capsys.readouterr().out.splitlines()
    assert sum("  pass  " in line for line in loud) == 2
    assert main(["test", "--checks"]) == 1  # exit codes unchanged
    tested = capsys.readouterr().out.splitlines()
    assert tested[0] == "parts/plate.py  FAILED — 2 checks passed, 1 failed, 1 warning"
    assert sum("  pass  " in line for line in tested) == 2


def test_the_json_reply_is_unchanged(project, capsys):
    assert main(["build", "parts/plate.py", "--json"]) == 1
    reply = json.loads(capsys.readouterr().out)
    assert [c["status"] for c in reply["checks"]] == ["pass", "pass", "fail"]
    assert set(reply) >= {"schema", "ok", "diagnostics", "checks"} and "text" not in reply


def test_the_mcp_build_and_test_take_checks(project):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    with WorkerClient(timeout=120) as client:
        tools = AicadTools(client)
        quiet = anyio.run(lambda: tools.build(file="parts/plate.py")).content[0].text.splitlines()
        loud = anyio.run(lambda: tools.build(file="parts/plate.py", checks="all")).content[0].text.splitlines()
        tested = anyio.run(lambda: tools.test(checks="all")).content[0].text.splitlines()
    assert quiet[0] == "build FAILED — 2 checks passed, 1 failed, 1 warning"
    assert not any("  pass  " in line for line in quiet)
    assert sum("  pass  " in line for line in loud) == 2
    assert sum("  pass  " in line for line in tested) == 2
```

- [ ] **Step 2: Run them to see them fail.** `uv run pytest tests/layout/test_quiet_report.py -q`. Expected: most FAIL (the counts line is last today and reads `1 failed check`; `passed=`, `--checks` and `checks=` do not exist yet).

- [ ] **Step 3: `format_result`** in `src/aicad/diagnostics.py`. Replace the docstring's paragraph about the last line and the body's row/status code (:247-310) with:

```python
def _check_detail(check) -> str | None:
    """`measured X; required Y` under a failed check's row (L1 spec §6), each half only when it is set and its
    text is not already in the message (most messages say both: `measured 3.1mm, expected >= 4mm`)."""
    from aicad.errors import _text

    parts = []
    if check.measured is not None and _text(check.measured) not in check.message:
        parts.append(f"measured {_text(check.measured)}")
    if check.expected is not None and _text(check.expected) not in check.message:
        parts.append(f"required {_text(check.expected)}")
    return "; ".join(parts) or None


def format_result(result, root: str | os.PathLike | None = None, *, passed: bool = False) -> str:
    """The compact text form of a `BuildResult` (L1 spec §6). The first line counts:
    `ok — 18 checks passed, 1 warning, 1 info` or `FAILED — 1 error, 18 checks passed, 1 failed, 1 warning`:
    zero counts are left out, except checks passed (always shown: `0 checks passed` means no checks ran); errors
    come first, info last; allowed diagnostics are listed but not counted. Then one row per item: errors, failed
    checks (each followed, indented four spaces, by `measured X; required Y` where its message does not already say
    them), passing checks with `passed` only (`--checks`, MCP `checks="all"`), warnings, then info. Columns are
    separated by two spaces and left-aligned; sources are shown relative to `root` when under it (by default the
    result's own `root`, else the working directory). Newlines in a cell read ` ⏎ `; identical diagnostics share
    one row with a ` (×N)` suffix. A diagnostic's `detail` (debug builds) follows its row, indented four spaces."""
    if root is None:
        root = getattr(result, "root", None)
    diags = sort_diagnostics(result.diagnostics)
    failed = [c for c in result.checks if not c.passed]
    passing = [c for c in result.checks if c.passed]

    merged: dict[tuple, list] = {}  # insertion-ordered: first occurrence wins the position
    for d in diags:
        key = (d.level, d.code, d.path, d.source, d.message, d.suppressed_reason)
        merged.setdefault(key, [d, 0])[1] += 1

    def diag_row(d: Diagnostic, n: int) -> tuple[str, ...]:
        message = d.message
        if d.suppressed_reason is not None:
            message += f" [allowed: {d.suppressed_reason}]"
        if n > 1:
            message += f" (×{n})"
        return (display_source(d.source, root), d.path, d.level, d.code, message)

    # (row, detail) pairs: the detail is printed under its row, unaligned
    rows = [(diag_row(d, n), d.detail) for d, n in merged.values() if d.level == ERROR]
    rows += [((display_source(c.source, root), c.path, "FAIL", c.name, _check_message(c)), _check_detail(c))
             for c in failed]
    if passed:
        rows += [((display_source(c.source, root), c.path, "pass", c.name, c.message), None) for c in passing]
    rows += [(diag_row(d, n), d.detail) for d, n in merged.values() if d.level != ERROR]
    rows = [(tuple(_one_line(cell) for cell in row), detail) for row, detail in rows]

    unsuppressed = [d for d in diags if d.suppressed_reason is None]
    errors = sum(d.level == ERROR for d in unsuppressed)
    warnings = sum(d.level == WARNING for d in unsuppressed)
    infos = sum(d.level == INFO for d in unsuppressed)
    counts = [_count(errors, "error") if errors else None,
              f"{len(passing)} check passed" if len(passing) == 1 else f"{len(passing)} checks passed",
              f"{len(failed)} failed" if failed else None,
              _count(warnings, "warning") if warnings else None,
              f"{infos} info" if infos else None]  # M2d Task 8: an info row is easy to miss without its count
    status = "ok" if result.ok else "FAILED"
    lines = [f"{status} — " + ", ".join(c for c in counts if c)]
    if rows:
        widths = [max(len(row[i]) for row, _ in rows) for i in range(len(rows[0][0]) - 1)]
        for row, detail in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths)] + [row[-1]]
            lines.append("  ".join(cells).rstrip())
            if detail:
                lines.extend("    " + line for line in detail.rstrip("\n").splitlines())
    return "\n".join(lines)
```

  (`passed` counts the passing checks; `len(result.checks) - len(failed)` is the same number.)

- [ ] **Step 4: The replies.** In `src/aicad/replies.py`:

```python
def test_text(out: dict, checks: bool = False) -> list[str]:
    """A line per file (`parts/a.py  ok — 2 checks passed`, the rows of a failed one indented under it, every
    file's rows with `checks`, `skipped (no part)` for a helper module), in name order, then the total."""
    root = out["root"]
    entries = [(e["target"], e) for e in out["parts"]] + [(t, None) for t in out["skipped"]]
    lines = []
    for target, entry in sorted(entries, key=lambda pair: pair[0]):
        if entry is None:
            lines.append(f"{target}  skipped (no part)")
            continue
        status, *rows = entry["text"].splitlines()  # L1: the counts line is the first
        counts = status.partition(" — ")[2]
        findings = entry.get("determinism")
        if findings is not None:
            counts += f", {_count(len(findings), 'determinism finding')}" if findings else ", deterministic"
        lines.append(f"{target}  {'ok' if entry['ok'] else 'FAILED'} — {counts}")
        if not entry["ok"] or checks:
            lines += [f"  {row}" for row in rows]
        if not entry["ok"]:
            lines += [f"  {display_source(d['source'], root)}  {d['path']}  {d['level']}  {d['code']}  "
                      f"{d['message']}" for d in findings or []]
    parts, failed = len(out["parts"]), sum(not e["ok"] for e in out["parts"])
    skipped = f", {len(out['skipped'])} skipped" if out["skipped"] else ""
    if failed:
        lines.append(f"FAILED — {failed} of {parts} parts failed{skipped}")
    else:
        lines.append(f"ok — {_count(parts, 'part')} passed{skipped}")
    return lines
```

  and `build_status`: `return f"build {lines[0]}" if lines else "build FAILED"` with its docstring saying "the status line (the first line)".

- [ ] **Step 5: The worker, the actions, the CLI and MCP.**
  - `actions.py`: `run_tests(..., determinism: bool = False, checks: bool = False)`, its entry text `format_result(result, root=directory, passed=checks)`; `_test` passes `checks=params["checks"]`; `ACTIONS["build"] = Action(_build, {**BUILD_PARAMS, "checks": BOOL}, needs_build=True)` and the `test` action's params gain `"checks": BOOL`.
  - `worker.py:217`: `"text": format_result(result, root=root, passed=bool(params.get("checks")))` (only `build` declares it; every other action's params have no `checks`).
  - `cli.py`: the `build` parser gains `cmd.add_argument("--checks", action="store_true", help="also list the passing checks (by default they are only counted)")` (capture `cmd = add("build", ...)`); `cmd_build` builds with `_build(args, "build", checks=args.checks)` and prints `format_result(result, root=root, passed=args.checks)`; the `test` parser gains the same flag, and `cmd_test` sends `"checks": args.checks` and prints `test_text(out, checks=args.checks)`. The module docstring (:35-54) says the counts line comes first and `--checks` lists the passes.
  - `mcp_server.py`: `build(..., checks: Annotated[Literal["failed", "all"], Field(description="'all' also lists the passing checks (by default they are only counted)")] = "failed", ...)`; it puts `"checks": checks == "all"` into `params` before `_validate`; its docstring reads "Returns the short part tree, then the counts line (`ok — 18 checks passed, 1 warning` or `FAILED — 1 error, ...`), then one row per error, failed check (with what it measured and needs), warning and info, ...". `test(..., checks=...)` the same, passing `"checks"` in its params and `lambda out: test_text(out, checks=checks == "all")` to `_plain`. The module docstring (:12-25) and `INSTRUCTIONS` keep their `build FAILED — 1 error, 0 checks passed` example (still the first line).

- [ ] **Step 6: Run the new tests.** `uv run pytest tests/layout/test_quiet_report.py -q`. Expected: PASS.

- [ ] **Step 7: The existing tests the change moves.** Each edit below is the counts line moving from last to first (rows shift down one line), or `1 failed check` becoming `1 failed` after `N checks passed`; nothing else. Where a test finds the counts line by position, it finds it as `[status] = [l for l in lines if l.startswith(("ok — ", "FAILED — "))]` instead.

| test | edit |
|---|---|
| `tests/test_build.py:113` `test_passing_checks_are_ok_and_kept` | `splitlines()[-1]` → `splitlines()[0]` (same string) |
| `tests/test_build.py:120` `test_warnings_do_not_fail_the_build` | `[-1]` → `[0]`, `"ok — 0 checks passed, 1 warning"` |
| `tests/test_build.py:132` `test_failed_checks_make_ok_false` | `[0] == "FAILED — 0 checks passed, 1 failed"` |
| `tests/test_build.py:148` `test_modelling_error_becomes_one_error_diagnostic` | `[-1]` → `[0]` |
| `tests/test_build.py:368` `test_allow_suppresses_a_warning_with_its_reason` | `[-1]` → `[0]` |
| `tests/test_build.py:380` `test_allowed_warnings_do_not_count_in_the_summary` | `[0] == "FAILED — 0 checks passed, 1 failed, 1 info"` |
| `tests/test_build.py:548` `test_an_allow_that_suppressed_nothing_is_an_unused_allow_info` | `[-1]` → `[0]` |
| `tests/test_build.py:636-645` `test_text_form_exact_layout` | the list starts `"FAILED — 1 error, 1 check passed, 1 failed, 1 warning, 1 info"`, then the five rows unchanged (the FAIL row's message already holds its measured and expected) |
| `tests/test_build.py:655` `test_text_form_summary_pluralises` | `[0] == "FAILED — 2 errors, 0 checks passed, 2 failed, 2 warnings"` |
| `tests/test_build.py:667` `test_ok_summary_counts_...` | `[-1]` → `[0]` |
| `tests/test_build.py:670-677` `test_text_form_collapses_newlines` | `len(lines) == 3` stays; `lines[0]` → `lines[1]`, `lines[1]` → `lines[2]` |
| `tests/test_build.py:680-690` `test_text_form_merges_identical_rows_...` | the expected list starts with `"ok — 0 checks passed, 3 warnings"`, then the three rows |
| `tests/test_build.py:694-703` `test_text_form_sources_relative_to_a_given_root` | `lines[0]`/`[1]` → `lines[1]`/`[2]`; `.splitlines()[0]` → `[1]` |
| `tests/test_build.py:722-724` `test_text_form_of_a_real_build_uses_relative_sources` | `splitlines()[0]` → `[1]` |
| `tests/test_pipeline.py:135-161` `test_the_text_form` | the joined list starts `"FAILED — 4 checks passed, 1 failed, 4 warnings"`, rows unchanged |
| `tests/test_m2d_friction.py:846` `test_the_status_line_counts_info` | `splitlines()[-1]` → `[0]` |
| `tests/kernel/test_explain.py:316-327` `test_the_text_form_shows_the_detail_...` | `plain`: still 2 lines (now counts, then the row); debug: `lines[0] == "FAILED — 1 error, 0 checks passed"`, `"feature-failed" in lines[1]`, `lines[2]` the OCCT line, `lines[3]` the traceback, `all(... for line in lines[2:])` |
| `tests/cards/test_rules_run.py:400` `test_the_text_form_prints_the_failure_line` | `text.splitlines()[0].startswith("FAILED — 2 checks passed, 1 failed")` |
| `tests/test_guide_pointers.py:164` `test_a_failed_build_lists_the_guides_...` | the status by prefix (the recipe above) `.startswith("FAILED — ")` |
| `tests/test_guide_pointers.py:263` `test_a_cli_build_succeeds_with_a_warning_per_bad_guide` | the status by prefix: `startswith("ok — ") and "3 warnings" in status` |
| `tests/test_cli.py:131` `test_build_text_starts_with_a_short_part_tree` | the status by prefix `startswith("ok — ")` (the fixture's deprecated rows now follow it) |
| `tests/test_cli.py:163` `test_an_unknown_override_is_a_build_error` | the status by prefix `startswith("FAILED — 1 error")` |
| `tests/test_cli_timeout.py:186`, `:406` | `"FAILED" in proc.stdout.splitlines()[-1]` → `any(l.startswith("FAILED — ") for l in proc.stdout.splitlines())` |
| `tests/test_mcp.py:233` `test_an_action_on_a_failed_build_says_so_first` | `"user-code-error" in lines[-1] and lines[-2] == "FAILED — 1 error, 0 checks passed"` |
| `tests/test_worker.py:173` `test_a_timeout_kills_the_worker_...` | `reply["text"].splitlines()[1].startswith("parts/sleepy.py:7  sleepy  error  kernel-timeout")` |
| `tests/test_worker.py:249` `test_an_occt_segfault_is_a_kernel_crash_...` | `splitlines()[0]` → `[1]` |
| `tests/test_schema.py:175-177` | `lines[0]` → `lines[1]` |
| `tests/test_schema.py:278` | `reply["text"].splitlines()[1].startswith("parts/rig.py:16")` |
| `tests/test_schema.py:295-296` | `splitlines()[0]` → `[1]` |
| `tests/test_m2c_examples.py:409-422` and `:425-434` | unchanged code; they read the README blocks, which Step 8 rewrites to what the CLI and the script now print |

  These need no edit (verified while planning): every test whose build has no rows (the counts line is then both first and last after the tree: `tests/test_examples.py:36,45,95-101,209`, `tests/test_m2c_examples.py:180,257`, `tests/test_skill_pointers.py:251`, `tests/test_guide_pointers.py:143,156`, `tests/holes/test_export_each.py:146,226,253`); `test_text`'s per-file lines (`tests/test_cli.py:472-508`: the counts are read from the first line now, and their wording is unchanged unless a check failed); `tests/test_mcp.py:231,240,339,369` (`build_status` still gives `build FAILED — 1 error, 0 checks passed`); the parity tests (`tests/test_mcp.py:107-150`, `tests/test_worker.py:85,94`, `tests/test_worker_actions.py:91`); `tests/test_worker.py:116` and `tests/test_worker_actions.py:262` (`startswith("ok")` holds); `tests/cards/test_card_available.py:67` and `tests/test_cli.py:561` (a row as a substring); `tests/test_m2c_examples.py:358` holds only if none of its projects has a row — if one does, give it the prefix recipe and add it to this table in the commit message. If any other existing test fails, stop: the change is wrong.

- [ ] **Step 8: The docs.**
  - `README.md:51-57` becomes:

```
ok — 2 checks passed
FAILED — 1 check passed, 1 failed, 2 warnings
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

    and the paragraph after it gains: "The first line counts; each failure is spelled out under it, then the warnings. `--checks` lists the passing checks too."
  - `README.md:213-221`: the `ok — 0 checks passed, 1 warning` line moves above the `thin-wall` row.
  - Main spec §4.3 (:594-601): the example's last line becomes its first, `FAILED — 1 error, 2 checks passed, 1 failed`, and the paragraph reads: "The first line is `ok — …` or `FAILED — …`, with counts of errors, checks passed (always shown), failed checks (`1 failed`), warnings and info (*L1, 2026-10-08: the counts line moved to the top and a failed check that does not say what it measured and needs gets a `measured X; required Y` line under it; passing checks are listed only with `--checks` or MCP `checks=\"all\"`*). Zero counts are left out." Its intro sentence "Errors come first, then failed checks, then warnings, then info. Passed checks are only counted." gains "(listed with `--checks`)".
  - Main spec §6: the `build` row and the `test` row each mention `--checks`.
- [ ] **Step 9: Run** `uv run pytest tests/layout/test_quiet_report.py tests/test_build.py tests/test_pipeline.py tests/test_m2d_friction.py tests/kernel/test_explain.py tests/cards/test_rules_run.py tests/test_guide_pointers.py tests/test_cli.py tests/test_cli_timeout.py tests/test_mcp.py tests/test_worker.py tests/test_worker_actions.py tests/test_schema.py tests/test_m2c_examples.py tests/test_examples.py tests/test_skill_pointers.py tests/holes/test_export_each.py tests/cards/test_card_available.py -q`. Expected: PASS.
- [ ] **Step 10: Commit:**

```bash
git add src/aicad/diagnostics.py src/aicad/replies.py src/aicad/actions.py src/aicad/worker.py src/aicad/cli.py \
  src/aicad/mcp_server.py README.md docs/superpowers/specs/2026-09-26-aicad-design.md tests/layout/ \
  tests/test_build.py tests/test_pipeline.py tests/test_m2d_friction.py tests/kernel/test_explain.py \
  tests/cards/test_rules_run.py tests/test_guide_pointers.py tests/test_cli.py tests/test_cli_timeout.py \
  tests/test_mcp.py tests/test_worker.py tests/test_schema.py
git commit -m "L1 Task 1: quiet check reports: the counts line first, failures spelled out, passes with --checks

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Quantities carry areas and volumes: `*`, `/`, `**`, `sqrt`, `hypot`, `mm2`

**Files:**
- Modify: `src/aicad/core/units.py` (module docstring :1-13, `__mul__` :71-82, `__truediv__` :84-93, new `__pow__`, `mm2` after `mm3` at :163, `require`'s examples at :182, new `sqrt`/`hypot` after `positive`), `src/aicad/__init__.py` (`_LAZY` and `__all__`: `"mm2"`, `"sqrt"`, `"hypot"` from `aicad.core.units`), main spec §4.3 (the quantity sentence at :592) and §4.4 (one line on `mm2`, `sqrt`, `hypot`).
- Create: `tests/layout/test_units.py`.
- Edit: `tests/core/test_units.py::test_multiplying_two_lengths_raises` (:29-31) and `tests/core/test_m2c_hints.py::test_a_length_times_a_length_gets_the_area_hint` (:43-49): both pin the refusal the spec removes ("The "no area quantities yet" refusal is gone"); each now asserts the area and that an angle times a length is still refused.

**Interfaces:**
- *Consumes:* `Quantity`, `UnitError`, `_number`, `value_text`, `caller_source`.
- *Produces:* `Quantity.__mul__`/`__truediv__`/`__pow__` with the length-power algebra (Decision 5); `mm2 = Quantity(1.0, "area")`; `sqrt(x) -> Quantity | float`; `hypot(*xs) -> Quantity | float`; all exported from `aicad`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_units.py`:

```python
"""Quantities carry areas and volumes (L1 spec §1): length × length is an area, area × length a volume, area /
length a length; whole powers of a length up to 3; sqrt of an area and hypot of lengths are lengths; a dimension
aicad has no unit for (a length⁴) is refused naming what was computed; angles keep today's rules."""
import math

import pytest

import aicad
from aicad import deg, hypot, mm, mm2, mm3, sqrt
from aicad.core.units import Quantity, UnitError, require


def test_length_times_length_is_an_area():
    a = (3 * mm) * (4 * mm)
    assert a == 12 * mm2 and a.dim == "area" and str(a) == "12mm²" and a.to_plain() == {"value": 12.0, "unit": "mm2"}


def test_area_times_length_is_a_volume_and_area_over_length_a_length():
    assert (12 * mm2) * (2 * mm) == 24 * mm3
    assert (2 * mm) * (12 * mm2) == 24 * mm3
    assert (12 * mm2) / (4 * mm) == 3 * mm
    assert (24 * mm3) / (2 * mm) == 12 * mm2
    assert (24 * mm3) / (12 * mm2) == 2 * mm


def test_like_over_like_is_a_plain_number():
    assert (12 * mm2) / (4 * mm2) == 3
    assert (10 * mm) / (5 * mm) == 2


def test_whole_powers_of_a_length():
    assert (3 * mm) ** 2 == 9 * mm2
    assert (2 * mm) ** 3 == 8 * mm3
    assert (3 * mm) ** 1 == 3 * mm
    assert (3 * mm) ** 0 == 1


def test_sqrt_and_hypot():
    assert sqrt(9 * mm2) == 3 * mm
    assert hypot(3 * mm, 4 * mm) == 5 * mm
    assert hypot(1 * mm, 2 * mm, 2 * mm) == 3 * mm
    assert sqrt(16) == 4 and hypot(3, 4) == 5
    diagonal = sqrt((30 * mm) ** 2 + (40 * mm) ** 2)  # what a check() can now compute
    assert diagonal == 50 * mm and diagonal <= 51 * mm


@pytest.mark.parametrize("compute, words", [
    (lambda: (3 * mm2) * (4 * mm2), "3mm² * 4mm² is a length⁴"),
    (lambda: (2 * mm) ** 4, "2mm ** 4 is a length⁴"),
    (lambda: (2 * mm3) * (1 * mm), "2mm³ * 1mm is a length⁴"),
    (lambda: (2 * mm) / (4 * mm2), "2mm / 4mm² is a length⁻¹"),
    (lambda: (2 * mm) ** -1, "2mm ** -1 is a length⁻¹"),
])
def test_a_dimension_with_no_unit_is_refused_naming_what_was_computed(compute, words):
    with pytest.raises(UnitError) as info:
        compute()
    assert info.value.code == "unit-mismatch"
    assert words in str(info.value) and "lengths (mm), areas (mm2) and volumes (mm3)" in str(info.value)


def test_fractional_powers_point_at_sqrt():
    with pytest.raises(UnitError, match=r"only whole powers; use sqrt\(\)"):
        (9 * mm2) ** 0.5


@pytest.mark.parametrize("compute, words", [
    (lambda: sqrt(4 * mm), "sqrt takes an area like 9*mm2 or a plain number, got 4mm"),
    (lambda: hypot(3 * mm, 4), "hypot takes lengths (all of them) or plain numbers, got (3mm, 4)"),
    (lambda: hypot(), "hypot needs at least one value"),
])
def test_sqrt_and_hypot_refuse_what_is_not_theirs(compute, words):
    with pytest.raises(UnitError, match=words.replace("(", r"\(").replace(")", r"\)").replace("*", r"\*")):
        compute()


def test_a_negative_area_has_no_root():
    with pytest.raises(UnitError) as info:
        sqrt(-4 * mm2)
    assert info.value.code == "bad-arithmetic"


def test_angles_keep_todays_rules():
    with pytest.raises(UnitError, match=r"cannot multiply 3mm by 2deg \(only by plain numbers\)$"):
        (3 * mm) * (2 * deg)
    with pytest.raises(UnitError, match=r"cannot raise 30deg to a power"):
        (30 * deg) ** 2
    assert (30 * deg) * 2 == 60 * deg


def test_require_names_an_area_by_its_unit():
    with pytest.raises(UnitError, match=r"expected an area like 9\*mm2, got 3mm"):
        require(3 * mm, "area", "pad")


def test_exported_from_aicad():
    assert {"mm2", "sqrt", "hypot"} <= set(aicad.__all__)
    assert aicad.mm2 == Quantity(1.0, "area")
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_units.py -q`. Expected: FAIL (`ImportError: cannot import name 'hypot'`).

- [ ] **Step 3: Implement** in `src/aicad/core/units.py`. Add after `_UNIT`:

```python
# L1 (spec §1): a dimension is a power of length: a length 1, an area 2, a volume 3. `*` adds powers, `/` subtracts
# them, `** n` multiplies them; power 0 is a plain number (as length / length always was). Other dimensions (an
# angle, a mass, a density, a stress, a force) multiply and divide by plain numbers only.
_POWER = {"length": 1, "area": 2, "volume": 3}
_OF_POWER = {power: dim for dim, power in _POWER.items()}
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_HAS = "aicad has lengths (mm), areas (mm2) and volumes (mm3)"


def _of_power(value: float, power: int, computed: str) -> "Quantity | float":
    """`value` as the quantity of length power `power`: a plain number at 0, else `unit-mismatch` naming what was
    `computed` (`3mm² * 4mm² is a length⁴`) when aicad has no unit for it."""
    if power == 0:
        return value
    dim = _OF_POWER.get(power)
    if dim is None:
        raise UnitError(f"{computed} is a length{str(power).translate(_SUPERSCRIPT)}; {_HAS}")
    return Quantity(value, dim)
```

  Replace `__mul__`, `__truediv__` and add `__pow__`:

```python
    def __mul__(self, k):
        if isinstance(k, Quantity):
            a, b = _POWER.get(self.dim), _POWER.get(k.dim)
            if a is None or b is None:
                raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
            return _of_power(self.value * k.value, a + b, f"{self} * {k}")
        if not _number(k):
            return NotImplemented
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            a, b = _POWER.get(self.dim), _POWER.get(k.dim)
            if a is not None and b is not None and a != b:  # L1: area / length is a length
                if k.value == 0:
                    raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
                return _of_power(self.value / k.value, a - b, f"{self} / {k}")
            divisor = self._same(k, "divide").value
        elif _number(k):
            divisor = k
        else:
            return NotImplemented
        if divisor == 0:
            raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
        return self.value / divisor if isinstance(k, Quantity) else Quantity(self.value / divisor, self.dim)

    def __pow__(self, n):
        if not _number(n):
            return NotImplemented
        power = _POWER.get(self.dim)
        if power is None:
            raise UnitError(f"cannot raise {self} to a power (only lengths, areas and volumes)")
        if n != int(n):
            raise UnitError(f"cannot raise {self} to {n:g}: only whole powers; use sqrt() for a square root")
        return _of_power(self.value ** int(n), power * int(n), f"{self} ** {int(n)}")
```

  After `mm3`: `mm2 = Quantity(1.0, "area")  # L1: an area, (3*mm) * (4*mm) == 12*mm2`. In `require`, `example = {"length": "40*mm", "area": "9*mm2", "volume": "8*mm3"}.get(dim, "30*deg")`. After `positive`:

```python
def sqrt(x: object) -> "Quantity | float":
    """The square root of an area, a length (`sqrt(9*mm2) == 3*mm`), or of a plain number (L1 spec §1)."""
    import math

    if isinstance(x, Quantity):
        if x.dim != "area":
            raise UnitError(f"sqrt takes an area like 9*mm2 or a plain number, got {x}", source=caller_source())
        if x.value < 0:
            raise UnitError(f"cannot take the square root of {x}", code="bad-arithmetic", source=caller_source())
        return Quantity(math.sqrt(x.value), "length")
    if not _number(x):
        raise UnitError(f"sqrt takes an area like 9*mm2 or a plain number, got {value_text(x)}",
                        source=caller_source())
    if x < 0:
        raise UnitError(f"cannot take the square root of {x:g}", code="bad-arithmetic", source=caller_source())
    return math.sqrt(x)


def hypot(*xs: object) -> "Quantity | float":
    """The length of the diagonal of lengths (`hypot(30*mm, 40*mm) == 50*mm`), or of plain numbers (L1 spec §1)."""
    import math

    if not xs:
        raise UnitError("hypot needs at least one value, as hypot(30*mm, 40*mm)", source=caller_source())
    if all(isinstance(x, Quantity) and x.dim == "length" for x in xs):
        return Quantity(math.hypot(*(x.value for x in xs)), "length")
    if all(_number(x) for x in xs):
        return math.hypot(*xs)
    raise UnitError(f"hypot takes lengths (all of them) or plain numbers, got {value_text(tuple(xs))}",
                    source=caller_source())
```

  Import `caller_source` from `aicad.errors` at the top (`from aicad.errors import AicadError, caller_source`). The module docstring's first paragraph gains: "Lengths multiply into areas (`mm2`) and volumes (`mm3`), divide back, and take whole powers up to a volume; `sqrt` and `hypot` give lengths (L1)."

- [ ] **Step 4: The two existing tests.** `tests/core/test_units.py:29-31` becomes:

```python
def test_multiplying_two_lengths_is_an_area():
    # L1 (spec §1): the "no area quantities yet" refusal is gone
    assert (2 * mm) * (3 * mm) == Quantity(6.0, "area")
    with pytest.raises(UnitError, match="only by plain numbers"):
        (2 * mm) * (3 * deg)
```

  (with `from aicad.core.units import Quantity` added to its import line), and `tests/core/test_m2c_hints.py:43-49` becomes:

```python
def test_a_length_times_a_length_is_an_area():
    # L1 (spec §1): the M2c hint ("aicad has no area quantities yet") is gone; the product is an area
    area = (3 * mm) * (4 * mm)
    assert area.dim == "area" and str(area) == "12mm²"
```

- [ ] **Step 5: Exports.** In `src/aicad/__init__.py`, the `aicad.core.units` entry becomes `("Angle", "Length", "cm", "deg", "hypot", "inch", "mm", "mm2", "mm3", "sqrt")`, and `__all__` gains `"hypot"`, `"mm2"`, `"sqrt"` in order.
- [ ] **Step 6: The spec.** Main spec §4.3's quantity sentence (:592) adds: "*(L1)* lengths multiply into areas and volumes (`(3*mm) * (4*mm) == 12*mm2`), divide back, take whole powers up to a volume, and `sqrt`/`hypot` give lengths; a length⁴ is refused naming what was computed." §4.4 gains one line: "Areas are `mm2` and volumes `mm3`; `from aicad import sqrt, hypot` take the root of an area and the diagonal of lengths."
- [ ] **Step 7: Run** `uv run pytest tests/layout/test_units.py tests/core/test_units.py tests/core/test_m2c_hints.py tests/test_errors.py tests/test_meta.py -q`. Expected: PASS.
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/core/units.py src/aicad/__init__.py docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/layout/test_units.py tests/core/test_units.py tests/core/test_m2c_hints.py
git commit -m "L1 Task 2: quantities carry areas and volumes: products, quotients, whole powers, sqrt, hypot, mm2

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `Stack`: named levels along an axis, and `levels.check`

**Files:**
- Create: `src/aicad/core/stack.py` (pure), `tests/layout/test_stack.py`.
- Modify: `src/aicad/checks.py` (new `StackCheck` after `Gap` at :153-161; module docstring), `src/aicad/kernel/measure.py` (`_run_one` at :159-201: `StackCheck` among the declarations that name a child; new `_stack_check`; module docstring), `src/aicad/cache.py` (`_plain_key` at :358-418 keys a `Stack` by value, so a part holding one as a class attribute stays cacheable), `src/aicad/diagnostics.py` (`"bad-stack"` in `STOPPING`, :43-103), `src/aicad/__init__.py` (`"Stack"` from `aicad.core.stack`), main spec §4.2 (`bad-stack` in the stopping list, near `bad-hole` at :505).

**Interfaces:**
- *Consumes:* `require`, `Quantity`, `mm`, `value_text`, `caller_source` (pure); `check_part`, `short_name`, `Declaration` (`aicad.checks`); `_child`, `_units`, `_shape`, `_result`, `_tight_bounds` (`kernel.measure`, `kernel.lint`).
- *Produces:*
  - `Stack(*, start=0*mm, axis="z", **layers)`: `.names -> tuple[str, ...]`, `.start`, `.axis`, `.thickness(name)`, `.bottom(name)`, `.top(name)`, `stack[name] -> (bottom, top)`, `.height` (the sum of the thicknesses), `.between(a, b) -> Quantity`, `.with_(**changes) -> Stack`, `.explain() -> str`, `.check(layer, part, tol=0.01*mm, *, name=None) -> StackCheck`; `==` and `hash` by value; `StackError` (`bad-stack`).
  - `StackCheck(stack, layer, part, tol)` (a `Declaration`), default name `stack(<layer>, <part>)`; its result's `measured` is the part's `(lo, hi)` and `expected` the level's `(bottom, top)`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_stack.py`:

```python
"""`Stack` (L1 spec §2): named levels along an axis, a frozen value of sums done once; `levels.check` keeps a
child and its level one source of truth, its failure naming both ends."""
import pytest

from aicad import Assembly, Box, Length, Part, Stack, build, mm
from aicad.core.stack import StackError
from aicad.core.units import UnitError

PROBE = dict(rail=0.8 * mm, door=1.6 * mm, holder=15 * mm, under_board=0.2 * mm, ledge=1.8 * mm, board=1.6 * mm,
             oled=4 * mm, over_oled=0.6 * mm, lid=1.6 * mm)


def mm_of(q) -> float:
    return round(q.value, 9)


def test_the_probes_levels_sum_to_27_2mm():
    levels = Stack(**PROBE)
    assert mm_of(levels.height) == 27.2  # the probe's hand sum said 27.0
    assert levels.names == tuple(PROBE)
    assert (mm_of(levels.bottom("board")), mm_of(levels.top("board"))) == (19.4, 21.0)
    assert tuple(mm_of(q) for q in levels["holder"]) == (2.4, 17.4)
    assert mm_of(levels.top("lid")) == 27.2 and mm_of(levels.thickness("oled")) == 4.0


def test_between_is_from_the_first_ones_bottom_to_the_second_ones_top():
    levels = Stack(**PROBE)
    assert mm_of(levels.between("door", "lid")) == 26.4
    assert mm_of(levels.between("board", "board")) == 1.6
    with pytest.raises(StackError, match="lid lies above board"):
        levels.between("lid", "board")


def test_start_and_axis():
    row = Stack(start=-31.2 * mm, axis="x", wall=2 * mm, gap=0.2 * mm, holder=58 * mm)
    assert row.axis == "x" and mm_of(row.bottom("holder")) == -29.0 and mm_of(row.top("holder")) == 29.0
    assert mm_of(row.height) == 60.2


def test_with_returns_a_changed_stack_and_the_value_is_frozen():
    levels = Stack(**PROBE)
    taller = levels.with_(oled=5 * mm)
    assert mm_of(taller.height) == 28.2 and mm_of(levels.height) == 27.2
    assert taller.names == levels.names and taller != levels and Stack(**PROBE) == levels
    assert hash(Stack(**PROBE)) == hash(levels)
    with pytest.raises(StackError, match="a Stack is a value"):
        levels.lid = 2 * mm


@pytest.mark.parametrize("make, words", [
    (lambda: Stack(**PROBE).top("bord"), "no layer 'bord' in the stack; did you mean board? its layers: rail, door"),
    (lambda: Stack(**PROBE).with_(roof=1 * mm), "no layer 'roof' in the stack"),
    (lambda: Stack(floor=-1 * mm), "Stack layer floor: a thickness is 0mm or more, got -1mm"),
    (lambda: Stack(axis="w", floor=1 * mm), "Stack axis must be one of x, y, z, got 'w'"),
    (lambda: Stack(), "a Stack needs at least one layer"),
])
def test_misuse_is_bad_stack(make, words):
    with pytest.raises(StackError) as info:
        make()
    assert info.value.code == "bad-stack" and words in str(info.value)


def test_a_thickness_is_a_length():
    with pytest.raises(UnitError, match=r"Stack layer floor: expected a length like 40\*mm, got 2"):
        Stack(floor=2)


def test_explain_is_a_table():
    lines = Stack(floor=2 * mm, board=1.6 * mm).explain().splitlines()
    assert lines[0].split() == ["layer", "thickness", "bottom", "top"]
    assert lines[1].split() == ["floor", "2mm", "0mm", "2mm"]
    assert lines[2].split() == ["board", "1.6mm", "2mm", "3.6mm"]
    assert lines[-1] == "height 3.6mm along z, from 0mm"


LEVELS = Stack(**PROBE)


class Holder(Part):
    process = "none"

    def build(self):
        self.body = Box(58 * mm, 32 * mm, 15 * mm)


class Case(Assembly):
    lift: Length = 0 * mm

    def build(self):
        self.holder = Holder().at(0 * mm, 0 * mm, LEVELS.bottom("holder") + self.lift)

    def checks(self):
        yield LEVELS.check("holder", self.holder)


def test_a_child_on_its_level_passes():
    [c] = build(Case()).checks
    assert c.passed, c.message
    assert c.name == "stack(holder, holder)"
    assert c.message == "holder spans z 2.4..17.4mm, its level"


def test_a_child_off_its_level_names_both_ends():
    [c] = build(Case(lift=0.2 * mm)).checks
    assert not c.passed
    assert c.message == ("holder spans z 2.6..17.6mm, its level is 2.4..17.4mm: 0.2mm above its bottom and "
                         "0.2mm proud of its top")
    assert [round(q.value, 6) for q in c.measured] == [2.6, 17.6]
    assert [round(q.value, 6) for q in c.expected] == [2.4, 17.4]
    assert c.location is not None


def test_within_tol_passes():
    class Close(Case):
        def checks(self):
            yield LEVELS.check("holder", self.holder, tol=0.25 * mm)

    assert build(Close(lift=0.2 * mm)).checks[0].passed


class Shelf(Part):
    levels = Stack(floor=2 * mm, board=1.6 * mm)  # a class attribute: the cache keys it by value

    def build(self):
        self.body = Box(10 * mm, 10 * mm, self.levels.height)


def test_a_stack_as_a_class_attribute_keeps_its_part_cacheable():
    from aicad.cache import plain_key, unkeyable_reason

    assert unkeyable_reason(Shelf()) is None
    assert plain_key(Stack(a=1 * mm), "x") != plain_key(Stack(a=2 * mm), "x")
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_stack.py -q`. Expected: FAIL (`ImportError: cannot import name 'Stack'`).

- [ ] **Step 3: `src/aicad/core/stack.py`:**

```python
"""`Stack` (L1 spec §2): named levels along one axis of the part that holds them. A frozen value: the layers in
the order given, each a thickness ≥ 0; every bottom and top is a sum done once, nothing is solved. `levels.check`
declares that a child spans its level exactly, so the stack and the geometry stay one source of truth.

    levels = Stack(floor=2*mm, standoff=5*mm, board=1.6*mm, headroom=8*mm)
    levels.bottom("board"), levels.top("board"), levels["board"]   # 7mm, 8.6mm, (7mm, 8.6mm)
    levels.height                                                  # 16.6mm
    yield levels.check("board", self.pcb)

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib

from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source

AXES = ("x", "y", "z")


class StackError(AicadError):
    """A stack misused (`bad-stack`): an unknown layer, a negative thickness, a bad axis."""

    code = "bad-stack"


def _mm(value: float) -> str:
    return f"{round(value, 6) + 0.0:g}mm"


class Stack:
    """Named levels along `axis`, bottom to top from `start`. See the module docstring."""

    __slots__ = ("_layers", "_start", "_axis")

    def __init__(self, *, start: Quantity = 0 * mm, axis: str = "z", **layers: Quantity):
        source = caller_source()
        start = require(start, "length", "Stack start", source)
        if axis not in AXES:
            raise StackError(f"Stack axis must be one of x, y, z, got {value_text(axis)}", source=source)
        if not layers:
            raise StackError("a Stack needs at least one layer, as Stack(floor=2*mm, board=1.6*mm)", source=source)
        out = {}
        for name, thickness in layers.items():
            q = require(thickness, "length", f"Stack layer {name}", source)
            if q.value < 0:
                raise StackError(f"Stack layer {name}: a thickness is 0mm or more, got {q}", source=source)
            out[name] = q
        object.__setattr__(self, "_layers", tuple(out.items()))
        object.__setattr__(self, "_start", start)
        object.__setattr__(self, "_axis", axis)

    def __setattr__(self, name, value):
        raise StackError("a Stack is a value: make a changed one with levels.with_(name=...)",
                         source=caller_source())

    # --- reading --------------------------------------------------------------------------------------

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self._layers)

    @property
    def start(self) -> Quantity:
        return self._start

    @property
    def axis(self) -> str:
        return self._axis

    def _index(self, name: object) -> int:
        names = self.names
        if name in names:
            return names.index(name)
        close = difflib.get_close_matches(str(name), names, n=1)
        hint = f"; did you mean {close[0]}?" if close else ";"
        raise StackError(f"no layer {name!r} in the stack{hint} its layers: {', '.join(names)}",
                         source=caller_source())

    def thickness(self, name: str) -> Quantity:
        return self._layers[self._index(name)][1]

    def bottom(self, name: str) -> Quantity:
        i = self._index(name)
        return Quantity(self._start.value + sum(t.value for _, t in self._layers[:i]), "length")

    def top(self, name: str) -> Quantity:
        i = self._index(name)
        return Quantity(self._start.value + sum(t.value for _, t in self._layers[:i + 1]), "length")

    def __getitem__(self, name: str) -> tuple[Quantity, Quantity]:
        return self.bottom(name), self.top(name)

    @property
    def height(self) -> Quantity:
        return Quantity(sum(t.value for _, t in self._layers), "length")

    def between(self, a: str, b: str) -> Quantity:
        """From `a`'s bottom to `b`'s top; `b` may be `a`, never below it."""
        if self._index(b) < self._index(a):
            raise StackError(f"{b} lies below {a}: between(a, b) runs from a's bottom up to b's top; "
                             f"did you mean between({b!r}, {a!r})?", source=caller_source())
        return Quantity(self.top(b).value - self.bottom(a).value, "length")

    # --- changing ---------------------------------------------------------------------------------------

    def with_(self, **changes: Quantity) -> "Stack":
        """A new stack with these layers' thicknesses changed; the order and the other layers are kept."""
        for name in changes:
            self._index(name)
        layers = {name: changes.get(name, t) for name, t in self._layers}
        return Stack(start=self._start, axis=self._axis, **layers)

    # --- showing ----------------------------------------------------------------------------------------

    def explain(self) -> str:
        """A table, a row per layer: its thickness, bottom and top; then the height."""
        rows = [("layer", "thickness", "bottom", "top")]
        rows += [(name, _mm(t.value), _mm(self.bottom(name).value), _mm(self.top(name).value))
                 for name, t in self._layers]
        widths = [max(len(r[i]) for r in rows) for i in range(3)]
        lines = ["  ".join([*(cell.ljust(w) for cell, w in zip(r, widths)), r[3]]) for r in rows]
        lines.append(f"height {_mm(self.height.value)} along {self._axis}, from {_mm(self._start.value)}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        layers = ", ".join(f"{name}={t}" for name, t in self._layers)
        start = "" if self._start.value == 0 else f"start={self._start}, "
        axis = "" if self._axis == "z" else f"axis={self._axis!r}, "
        return f"Stack({start}{axis}{layers})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Stack) and (self._layers, self._start, self._axis) == (
            other._layers, other._start, other._axis)

    def __hash__(self) -> int:
        return hash((self._layers, self._start, self._axis))

    # --- the check --------------------------------------------------------------------------------------

    def check(self, layer: str, part, tol: Quantity = 0.01 * mm, *, name: str | None = None):
        """A check declaration for `checks()`: the direct child `part` (or `self`, or a part pattern: each
        instance), as placed, spans exactly `layer` along the axis, within `tol`, in the checking part's frame.
        Its failure names both ends."""
        from aicad.checks import StackCheck, check_part

        source = caller_source()
        self._index(layer)
        tol = require(tol, "length", "Stack.check tol", source)
        if tol.value < 0:
            raise StackError(f"Stack.check tol is 0mm or more, got {tol}", source=source)
        return StackCheck(self, layer, check_part(part, "Stack.check part", source), tol, name=name, source=source)
```

  `_index` gives `"no layer 'bord' in the stack; did you mean board? its layers: rail, door, ..."`, and without a close match `"no layer 'roof' in the stack; its layers: ..."`.

- [ ] **Step 4: `StackCheck`** in `src/aicad/checks.py`, after `Gap`:

```python
@dataclass(frozen=True, eq=False)
class StackCheck(Declaration):
    """`levels.check(layer, part, tol)` (L1 spec §2; `aicad.core.stack.Stack.check`): the direct child `part` (or a
    part pattern: each instance), as placed, spans exactly `layer` along the stack's axis, within `tol`, in the
    checking part's frame (`kernel.measure._stack_check`)."""

    stack: object = None
    layer: str = ""
    part: object = None
    tol: Quantity | None = None

    def default_name(self) -> str:
        return f"stack({self.layer}, {short_name(self.part)})"
```

  and the module docstring's example block gains `yield levels.check("board", self.pcb)`.

- [ ] **Step 5: Measure it** in `src/aicad/kernel/measure.py`. Import `StackCheck` with the other declarations and `TopLoc_Location` (already imported). In `_run_one`, the branch that resolves children becomes:

```python
    if isinstance(decl, (NoInterference, Fits, PartDistance, StackCheck)):
        parts = ((decl.a, decl.b) if isinstance(decl, (NoInterference, PartDistance)) else
                 (decl.part,) if isinstance(decl, StackCheck) else (decl.x, decl.inside))
```

  and inside the `try`: `if isinstance(decl, StackCheck): return _stack_check(node, decl, *placed)`. Then:

```python
def _in_frame_of(node: Built, shape):
    """`shape` (placed, in the world) in `node`'s own frame: what its part's levels and offsets are in."""
    return shape if node.placement is None else shape.Moved(TopLoc_Location(node.placement.Inverted()))


def _mm_text(value: float) -> str:
    return f"{round(value, 2) + 0.0:g}"


def _stack_check(node: Built, decl: StackCheck, placed: Built) -> CheckResult:
    """Each unit of `placed` (a pattern's instances) spans its level along the stack's axis within `tol`, its
    tight bounds read in the checking part's frame; a failure names both ends of the first unit off its level,
    located at the middle of its failing end."""
    i = "xyz".index(decl.stack.axis)
    bottom, top = decl.stack[decl.layer]
    want_lo, want_hi, tol = bottom.value, top.value, decl.tol.value
    level = f"{_mm_text(want_lo)}..{_mm_text(want_hi)}mm"
    spans = []
    for unit in _units(placed):
        b = _tight_bounds(_in_frame_of(node, _shape(unit)))
        lo, hi = b[i], b[i + 3]
        problems = []
        if lo < want_lo - tol - _EPS:
            problems.append(f"{_mm_text(want_lo - lo)}mm below its bottom")
        elif lo > want_lo + tol + _EPS:
            problems.append(f"{_mm_text(lo - want_lo)}mm above its bottom")
        if hi > want_hi + tol + _EPS:
            problems.append(f"{_mm_text(hi - want_hi)}mm proud of its top")
        elif hi < want_hi - tol - _EPS:
            problems.append(f"{_mm_text(want_hi - hi)}mm short of its top")
        centre = [(b[k] + b[k + 3]) / 2 for k in range(3)]
        if problems:
            centre[i] = hi if problems[-1].endswith("top") else lo
        name = unit.part.path.removeprefix(f"{node.part.path}.")
        span = f"{name} spans {decl.stack.axis} {_mm_text(lo)}..{_mm_text(hi)}mm"
        spans.append((span, problems, (lo * mm, hi * mm), node.to_world(tuple(centre))))
    failing = next((s for s in spans if s[1]), None)
    span, problems, measured, location = failing if failing is not None else spans[-1]
    if failing is not None:
        return _result(node, decl, FAIL, f"{span}, its level is {level}: {' and '.join(problems)}", measured,
                       (bottom, top), location=location)
    return _result(node, decl, PASS, f"{span}, its level", measured, (bottom, top), location=location)
```

  The module docstring gains: "`StackCheck` (L1, `levels.check`) reads a child's span along a stack's axis in the checking part's frame."

- [ ] **Step 6: The cache keys a stack.** In `src/aicad/cache.py` (`from aicad.core.stack import Stack`, pure), in `_plain_key` after `stack = (*_stack, id(value))`:

```python
    if kind is Stack:  # L1: a value of named lengths, keyed by value like a frozen dataclass
        return ["stack", value.axis, _plain_key(value.start, what, stack),
                [[name, _plain_key(value.thickness(name), what, stack)] for name in value.names]]
```

  and `_PLAIN_KINDS` and `_plain_key`'s docstring name "stacks".

- [ ] **Step 7: The code and the exports.** `src/aicad/diagnostics.py`'s `STOPPING` gains, after `bad-hole`:

```python
    # a Stack misused (L1, aicad.core.stack): an unknown layer, a negative thickness, a bad axis
    "bad-stack",
```

  `src/aicad/__init__.py`: `**dict.fromkeys(("Stack",), "aicad.core.stack"),` and `"Stack"` in `__all__`. Main spec §4.2 lists `` `bad-stack` `` beside `` `bad-hole` `` with "a `Stack` misused: an unknown layer, a negative thickness, a bad axis (L1)".

- [ ] **Step 8: Run** `uv run pytest tests/layout/test_stack.py tests/test_meta.py tests/test_errors.py tests/test_gap_check.py tests/kernel/test_checks.py tests/test_cache.py -q`. Expected: PASS.
- [ ] **Step 9: Commit:**

```bash
git add src/aicad/core/stack.py src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/cache.py \
  src/aicad/diagnostics.py src/aicad/__init__.py docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/layout/test_stack.py
git commit -m "L1 Task 3: Stack, named levels along an axis, and levels.check naming both ends

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Part-frame points: `xyz(x=, y=, z=)` wherever a face offset is taken

**Files:**
- Create: `src/aicad/core/xyz.py` (pure), `src/aicad/kernel/points.py`, `tests/layout/test_xyz.py`.
- Modify:
  - `src/aicad/core/placement.py`: `Placement` (:36-50) gains `point`; `Placeable.on` (:164-174).
  - `src/aicad/core/part.py`: `Part.on` (:505-525).
  - `src/aicad/core/features.py`: `_hole_offset` (:79-93), `Holes.at`'s type (:11 `Offset`, :190), `Holes.through` (:196-205).
  - `src/aicad/core/sketch.py`: the clockwise refusal in `_check_points` (:99-105).
  - `src/aicad/kernel/evaluate.py`:
    - `placement_frame` (:666-691);
    - `_apply`'s `Holes` branch (:1040-1050);
    - `_pattern_frame`'s centres (:1364);
    - the child placement (:1672-1676);
    - `_own_body` and `_cached_body` (:1540-1635) thread `points` as they thread `drilled`;
    - `Built` (:64-114, `moved` :222-240): a `points` field.
  - `src/aicad/kernel/tagged.py`: `LocalBody.points` (:105-136).
  - `src/aicad/kernel/serialize.py`: format 10 (:101-105), its docstring (:22, :57-60), `serialize` (:322-368), `_points_json`/`_load_points` beside `_drilled_json` (:410-427), the load at :453-511.
  - `src/aicad/cache.py`: `store` (:702-706).
  - `src/aicad/kernel/holes.py`: `spec_holes`' `for u, v in feature.at` (:82).
  - `src/aicad/kernel/hole_checks.py`: `HoleAxis.name` (:60-65), `hole_axes` (:68-76).
  - `src/aicad/actions.py`: `_geometry` (:203-232).
  - `src/aicad/replies.py`: `inspect_text`'s feature branch (:350-353) and `_placement_text` (:141-160).
  - `src/aicad/diagnostics.py`: `"bad-point"` in `STOPPING`.
  - `src/aicad/__init__.py`: `"xyz"` from `aicad.core.xyz`.
  - `src/aicad/reference.py`: `frames_text`'s "Where a face's (u, v) starts" (:415-424).
  - Main spec §4.2 (`bad-point`) and §3.3 (one sentence on `xyz`).
- Edit: `tests/core/test_sketch.py:101-104`, whose exact message gains the reversed points (spec §3: "Its refusal now also gives the points reversed, ready to paste").

**Interfaces:**
- *Consumes:* `Frame` (`origin`, `u`, `v`, `n`, `placed`), `placement_frame`, `_flat_frame_on`, `drilled_frames`, `pattern_targets`, the `ops.tool_boxes` ContextVar pattern.
- *Produces:*
  - `aicad.core.xyz`: `PartPoint(x, y, z, source=None)` (frozen; mm floats or None; `.coords`; `str()` reads `xyz(x=6.2mm, y=-11.55mm)`), `xyz(x=None, y=None, z=None) -> PartPoint`, `PointError` (`bad-point`).
  - `aicad.kernel.points`: `POINT_TOL = 0.01`, `resolved_points: ContextVar[dict | None]`, `uv_of(point, frame, face, path=None, owner=None) -> (u, v)` (records into `resolved_points` under `owner`), `hole_offsets(holes, frame) -> list[(u, v)]`.
  - `Placement.point: PartPoint | None = None`; `LocalBody.points` / `Built.points`: `{feature: ((PartPoint, u, v), ...)}`; cache format 10 with `"points": [[feature path, x, y, z, u, v], ...]`.
  - `aicad inspect` of a feature placed or drilled by `xyz`: `"points": [{"xyz": [x|null, y|null, z|null], "uv": [u, v]}]` and a text line `  point xyz(x=6.2mm, y=-11.55mm) at (u, v) (6.2, -11.55)mm`; a child part's placement record gains `"point"`, its `"offset"` the resolved one.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_xyz.py`:

```python
"""Part-frame points (L1 spec §3): `xyz(x=, y=, z=)` in the part's own coordinates, wherever a face offset (u, v)
is taken, projected onto the face along its normal at evaluation; a coordinate along the normal may be left out,
an in-plane one may not; a point more than 0.01mm off the plane is refused; inspect shows the resolved (u, v)."""
import math

import pytest

from aicad import Assembly, Box, Datum, Extrude, Holes, Part, Sketch, build, joint, mm, xyz
from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError
from aicad.core.xyz import PartPoint, PointError
from aicad.kernel.faces import centroid, faces_of
from aicad.kernel.frames import Frame
from aicad.kernel.points import uv_of


def errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


def test_xyz_is_a_value_of_lengths():
    p = xyz(x=6.2 * mm, y=-11.55 * mm)
    assert p.coords == (6.2, -11.55, None) and str(p) == "xyz(x=6.2mm, y=-11.55mm)"
    with pytest.raises(PointError, match="xyz\\(\\) needs at least one coordinate"):
        xyz()


TOP = Frame((0.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))  # a Box top: u +x, v +y
LEFT = Frame((-20.0, 0.0, 5.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0))  # a Box left: u -y, v +z
s, c = math.sin(math.radians(30)), math.cos(math.radians(30))
TURNED = Frame((10.0, 0.0, 5.0), (-s, c, 0.0), (0.0, 0.0, 1.0), (c, s, 0.0))  # a side turned 30deg about z


def test_on_a_top_face_x_and_y_are_u_and_v():
    assert uv_of(xyz(x=6.2 * mm, y=-11.55 * mm), TOP, "box.top") == pytest.approx((6.2, -11.55))
    assert uv_of(xyz(x=6.2 * mm, y=-11.55 * mm, z=10 * mm), TOP, "box.top") == pytest.approx((6.2, -11.55))


def test_on_a_side_face_u_is_minus_y_and_v_is_z_from_its_centre():
    assert uv_of(xyz(y=3 * mm, z=7 * mm), LEFT, "box.left") == pytest.approx((-3.0, 2.0))


def test_on_a_turned_face_every_in_plane_coordinate_is_needed():
    p = (10 + c * 0 - s * 4, s * 0 + c * 4, 8.0)  # 4mm along u, 3mm up v from the origin
    assert uv_of(xyz(x=p[0] * mm, y=p[1] * mm, z=p[2] * mm), TURNED, "post.side") == pytest.approx((4.0, 3.0))
    with pytest.raises(PointError, match="y lies in the face's plane"):
        uv_of(xyz(x=p[0] * mm, z=p[2] * mm), TURNED, "post.side")


def test_leaving_out_an_in_plane_coordinate_names_the_faces_axes():
    with pytest.raises(PointError) as info:
        uv_of(xyz(x=6.2 * mm), TOP, "box.top")
    assert info.value.code == "bad-point"
    assert str(info.value).startswith("xyz(x=6.2mm) on box.top: y lies in the face's plane, so give it (the "
                                      "face's n is +z, u +x, v +y in the part's axes")


def test_a_point_off_the_plane_says_how_far():
    uv_of(xyz(x=0 * mm, y=0 * mm, z=10.009 * mm), TOP, "box.top")  # within 0.01mm
    with pytest.raises(PointError, match=r"is 2.4mm off box.top's plane along its normal \(\+z\)"):
        uv_of(xyz(x=0 * mm, y=0 * mm, z=12.4 * mm), TOP, "box.top")


class Board(Part):
    def build(self):
        self.board = Box(45 * mm, 30 * mm, 1.6 * mm)
        self.oled = Box(27 * mm, 27 * mm, 4 * mm).on(self.board.top, offset=xyz(x=0.5 * mm, y=0 * mm))
        self.button = Box(6 * mm, 6 * mm, 3.4 * mm).on(self.board.top, offset=xyz(x=-17.75 * mm, y=-9 * mm))
        self.holes = Holes(2 * mm, at=[xyz(x=-20 * mm, y=12 * mm), (20 * mm, -12 * mm)]).through(self.board.top)


def test_a_feature_and_holes_land_where_xyz_says():
    result = build(Board())
    assert result.ok, str(result)
    body = result.built.body
    tops = [f for f in faces_of(body.shape) if abs(centroid(f)[2] - 5.0) < 1e-6]  # the button's top, z 1.6 + 3.4
    assert [round(centroid(f)[0], 6) for f in tops] == [-17.75] and round(centroid(tops[0])[1], 6) == -9.0
    walls = [centroid(f) for f in faces_of(body.shape) if abs(centroid(f)[2] - 0.8) < 1e-6
             and abs(abs(centroid(f)[0]) - 20) < 1e-6]
    assert sorted(round(w[1], 6) for w in walls) == [-12.0, 12.0]


def test_inspect_shows_the_resolved_uv(tmp_path, monkeypatch, capsys):
    from aicad.cli import main

    root = tmp_path / "board"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("[project]\n")
    (root / "parts" / "board.py").write_text(
        "from aicad import Box, Part, mm, xyz\n\n\n"
        "class Board(Part):\n"
        "    def build(self):\n"
        "        self.board = Box(45 * mm, 30 * mm, 1.6 * mm)\n"
        "        self.button = Box(6 * mm, 6 * mm, 3.4 * mm).on(self.board.left, offset=xyz(y=5 * mm, z=0.8 * mm))\n"
        "\n\n__main_part__ = Board\n")
    monkeypatch.chdir(root)
    for _ in range(2):  # the second build is a cache hit: the points come back from the cache
        assert main(["inspect", "parts/board.py", "board.button"]) == 0
        out = capsys.readouterr().out
        assert "  point xyz(y=5mm, z=0.8mm) at (u, v) (-5, 0)mm" in out, out


def test_xyz_on_a_pattern_of_faces_is_refused():
    class Posts(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 2 * mm)
            self.posts = Box(4 * mm, 4 * mm, 5 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.caps = Box(2 * mm, 2 * mm, 1 * mm).on(self.posts.top, offset=xyz(x=0 * mm, y=0 * mm))

    with pytest.raises(PointError, match="each face of a pattern has its own"):
        Posts().record()


def test_off_the_plane_in_a_build_is_a_bad_point_error_at_the_users_line():
    class Off(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.lug = Box(2 * mm, 2 * mm, 3 * mm).on(self.base.top, offset=xyz(x=0 * mm, y=0 * mm, z=5 * mm))

    [e] = errors(build(Off()))
    assert e.code == "bad-point" and "is 3mm off off.base.top's plane" in e.message
    assert e.source is not None and e.source.startswith(__file__)


def test_a_child_part_on_a_port_takes_xyz_in_the_assemblys_axes():
    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 2 * mm)
            self.port("top", self.body.top)

    class Peg(Part):
        def build(self):
            self.body = Box(2 * mm, 2 * mm, 5 * mm)

    class Kit(Assembly):
        def build(self):
            self.plate = Plate()
            self.peg = Peg().on(self.plate.top, offset=xyz(x=12 * mm, y=-5 * mm))

    result = build(Kit())
    assert result.ok, str(result)
    peg = result.built.children["peg"]
    assert [round(v, 6) for v in peg.to_world((0, 0, 0))] == [12.0, -5.0, 2.0]
    assert result.built.placed_by["peg"]["point"] == "xyz(x=12mm, y=-5mm)"


def test_the_polygon_refusal_gives_the_points_reversed():
    with pytest.raises(InvalidSketchError) as info:
        Sketch.polygon(points=[(0 * mm, 0 * mm), (0 * mm, 5 * mm), (5 * mm, 0 * mm)])
    assert str(info.value).endswith(
        "list them counterclockwise (edges are numbered counterclockwise); reversed: "
        "points=[(5*mm, 0*mm), (0*mm, 5*mm), (0*mm, 0*mm)]")
```

  (`InvalidSketchError` lives where `core/sketch.py` defines it; import it from there.)

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_xyz.py -q`. Expected: FAIL (`ImportError: cannot import name 'xyz'`).

- [ ] **Step 3: `src/aicad/core/xyz.py`:**

```python
"""Part-frame points (L1 spec §3): `xyz(x=, y=, z=)` is a point in the part's own coordinates, given wherever a
face offset (u, v) is taken (`.on(face, offset=xyz(...))`, `Holes(at=[xyz(...)])`). It is projected onto the face
along the face's normal when the part is evaluated (`aicad.kernel.points.uv_of`): a coordinate may be left out only
when it lies along the face's normal; a point more than 0.01mm off the face's plane is refused (`bad-point`).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.units import to_mm
from aicad.errors import AicadError, caller_source


class PointError(AicadError):
    """An `xyz` that cannot be placed on its face (`bad-point`): an in-plane coordinate left out, a point off the
    plane, or a pattern of faces (each has its own (u, v))."""

    code = "bad-point"


@dataclass(frozen=True)
class PartPoint:
    """A point in the part's own axes, in mm; None for a coordinate left out (along the face's normal)."""

    x: float | None
    y: float | None
    z: float | None
    source: str | None = field(default=None, compare=False)

    @property
    def coords(self) -> tuple[float | None, float | None, float | None]:
        return (self.x, self.y, self.z)

    def __str__(self) -> str:
        given = ", ".join(f"{a}={round(v, 6) + 0.0:g}mm" for a, v in zip("xyz", self.coords) if v is not None)
        return f"xyz({given})"


def xyz(x=None, y=None, z=None) -> PartPoint:
    """A point in the part's own coordinates (lengths; leave out the one along the face's normal)."""
    source = caller_source()
    if x is None and y is None and z is None:
        raise PointError("xyz() needs at least one coordinate, as xyz(x=6.2*mm, y=-11.55*mm)", source=source)
    return PartPoint(*(None if v is None else to_mm(v, f"xyz {a}", source) for v, a in zip((x, y, z), "xyz")),
                     source=source)


PATTERN = ("xyz {point} on {ref}: each face of a pattern has its own (u, v), so a point in the part's axes fits "
           "one of them only; give (u, v) offsets, or place on one face")
```

- [ ] **Step 4: `src/aicad/kernel/points.py`:**

```python
"""Resolving part-frame points (L1 spec §3): an `xyz` (`aicad.core.xyz.PartPoint`) on the frame of the face it is
used on, as the timeline reaches it, in the part's own coordinates: `(u, v) = ((P - o)·u, (P - o)·v)`. Every
resolution is recorded under its feature in `resolved_points` while a part is evaluated (`LocalBody.points`), so
`aicad inspect` shows it, cache hit or not."""
from contextvars import ContextVar

from aicad.core.xyz import PartPoint, PointError

POINT_TOL = 0.01  # mm (L1 spec §3): a given point this far off the face's plane is still on it
_ALONG = 1e-9  # a face's normal lies along an axis when its component is within this of ±1

# `{feature: {PartPoint: (u, v)}}` of the part being evaluated (`evaluate._own_body` sets it), else None
resolved_points: ContextVar[dict | None] = ContextVar("resolved_points", default=None)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _direction(v) -> str:
    """`+z` for an axis, else `(0.5, 0.866, 0)`."""
    for i, axis in enumerate("xyz"):
        if abs(abs(v[i]) - 1) <= _ALONG:
            return f"{'+' if v[i] > 0 else '-'}{axis}"
    return "(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in v) + ")"


def uv_of(point: PartPoint, frame, face: str, path: str | None = None, owner=None) -> tuple[float, float]:
    """`point`'s (u, v) on `frame` (the face `face`'s, in the part's own coordinates), projected along its normal.
    `bad-point` when a coordinate left out lies in the plane, or the point lies more than `POINT_TOL` off it."""
    full = []
    for i, (c, axis) in enumerate(zip(point.coords, "xyz")):
        if c is None:
            if abs(abs(frame.n[i]) - 1) > _ALONG:
                raise PointError(
                    f"{point} on {face}: {axis} lies in the face's plane, so give it (the face's n is "
                    f"{_direction(frame.n)}, u {_direction(frame.u)}, v {_direction(frame.v)} in the part's axes; "
                    "only the coordinate along n may be left out)", path=path, source=point.source)
            c = frame.origin[i]
        full.append(c)
    d = [p - o for p, o in zip(full, frame.origin)]
    off = _dot(d, frame.n)
    if abs(off) > POINT_TOL + 1e-9:
        raise PointError(
            f"{point} is {round(abs(off), 4) + 0.0:g}mm off {face}'s plane along its normal ({_direction(frame.n)}); "
            "move it onto the plane, or leave out the coordinate along the normal", path=path, source=point.source)
    uv = (_dot(d, frame.u), _dot(d, frame.v))
    sink = resolved_points.get()
    if sink is not None and owner is not None:
        sink.setdefault(owner, {})[point] = uv
    return uv


def hole_offsets(holes, frame) -> list[tuple[float, float]]:
    """Each of `holes.at` as (u, v) on `frame` (the face it was drilled on): an `xyz` resolved, a (u, v) as given."""
    return [uv_of(item, frame, str(holes.target), holes.path, holes) if isinstance(item, PartPoint) else item
            for item in holes.at]
```

- [ ] **Step 5: Accept `xyz` where an offset is taken.**
  - `core/placement.py`: `Placement` gains `point: object = None  # L1: an xyz (aicad.core.xyz.PartPoint), resolved on ref's frame at evaluation`, and its docstring a sentence saying so. `Placeable.on`:

```python
        source = caller_source()
        self._not_after_poses("on", source)
        targets = pattern_targets(ref, source)
        point = offset if isinstance(offset, PartPoint) else None
        if point is not None and targets is not None:
            raise PointError(PATTERN.format(point=point, ref=ref), source=source)
        placement = Placement(
            ref, (0.0, 0.0) if point is not None else _offset(offset, source), to_mm(lift, "lift", source),
            require(turn, "angle", "turn", source).value, source, targets=targets, point=point,
        )
        return self._set_placement(placement)
```

    with `from aicad.core.xyz import PATTERN, PartPoint, PointError` at the top (`core.xyz` imports only `core.units` and `errors`).
  - `core/part.py` `Part.on`: the same `point` handling before `Placement(...)` (`targets` is computed there already; refuse `xyz` with a pattern the same way; pass `point=point` and `(0.0, 0.0)` for the offset).
  - `core/features.py`: `Offset = tuple[Quantity, Quantity] | PartPoint` (:11); `_hole_offset` returns `item` unchanged when `isinstance(item, PartPoint)` (first line of the function); `Holes.through` after `targets = ...`:

```python
        if targets is not None and any(isinstance(item, PartPoint) for item in self.at):
            point = next(item for item in self.at if isinstance(item, PartPoint))
            raise PointError(PATTERN.format(point=point, ref=face), source=caller_source())
```

  - `core/sketch.py` `_check_points`' last refusal:

```python
    if area < 0:
        reversed_points = ", ".join(f"({round(u, 6) + 0.0:g}*mm, {round(v, 6) + 0.0:g}*mm)"
                                    for u, v in reversed(points))
        raise InvalidSketchError(
            "polygon points run clockwise; list them counterclockwise (edges are numbered counterclockwise); "
            f"reversed: points=[{reversed_points}]",
            source=source,
        )
```

    and `tests/core/test_sketch.py:101-104`'s expected message gains the `; reversed: points=[...]` of its own points (spec §3).

- [ ] **Step 6: Resolve at evaluation.** In `src/aicad/kernel/evaluate.py`:
  - `placement_frame`, its last line becomes:

```python
    offset = placement.offset
    if placement.point is not None:  # L1: xyz, projected onto this frame
        u, v = uv_of(placement.point, base, str(placement.ref), owner.path, owner)
        offset = (offset[0] + u, offset[1] + v)
    return base.placed(offset, placement.lift, placement.turn)
```

  - `_apply`'s `Holes` branch: `at = hole_offsets(feature, frames[0])` (refused with a pattern at record time, so `feature.at` is all (u, v) there) and `holes(body, frames[0], feature.r, at, feature, depth=feature.depth)`; `spec_holes` resolves for itself.
  - `_pattern_frame` (:1364): `centres = [frame.point(u, v) for _, frame in frames for u, v in hole_offsets(holes, frame)]`.
  - The child placement (:1672-1676):

```python
            target = WORLD if placement.ref is None else _frame_in(built, placement.ref, what)
            offset = placement.offset
            if placement.point is not None:  # L1: xyz in the assembly's axes
                u, v = uv_of(placement.point, target, str(placement.ref), what.path)
                offset = (offset[0] + u, offset[1] + v)
            target = target.placed(offset, placement.lift, placement.turn)
            built.children[what.name] = built.children[what.name].moved(placement_transform(target))
            record = _placement_record(placement)
            if placement.point is not None:
                record = {**record, "point": str(placement.point),
                          "offset": [Quantity(offset[0], "length").to_plain(), Quantity(offset[1], "length").to_plain()]}
            built.placed_by[what.name] = record
```

  - `_own_body`: beside `token = tool_boxes.set(tools)`, `points: dict = {}` and `points_token = resolved_points.set(points)`, reset in the `finally`; return `LocalBody(..., drilled, {f: tuple((p, *uv) for p, uv in d.items()) for f, d in points.items()})`. `_cached_body`'s rebuilt `LocalBody(...)` (:1631-1632) passes `local.points`. `Built` gains `points: dict = field(default_factory=dict)` (after `drilled`, with the docstring's sentence), `moved` passes `self.points`, and `evaluate` builds each `Built` with `points=local.points` where it passes `drilled=local.drilled` (grep `local.drilled`).
  - `kernel/tagged.py` `LocalBody` gains `points: Mapping[Hashable, tuple] = field(default_factory=dict)` and a docstring sentence: "`points` holds, by feature, each `xyz` its placement or holes resolved and the (u, v) it resolved to (L1), so inspect shows them on a cache hit too."
  - `kernel/holes.py` `spec_holes`: `for u, v in hole_offsets(feature, f):` (import from `aicad.kernel.points`).
  - `kernel/hole_checks.py`: `hole_axes` reads `enumerate(hole_offsets(holes, frame))`; `HoleAxis.name` shows an `xyz` item as given: `item = holes.at[self.number]; where = str(item) if isinstance(item, PartPoint) else f"({item[0]:g}mm, {item[1]:g}mm)"; return f"{name} hole {self.number} at {where}"`.
- [ ] **Step 7: Cache format 10.** In `src/aicad/kernel/serialize.py`: `FORMAT = 10` with the comment `# 10: adds "points", each xyz a feature resolved and its (u, v) (L1)`; the header docstring's schema lists `"points": [[feature_path, x, y, z, u, v], ...]` and a paragraph like `drilled`'s; `serialize(...)` takes `points: dict | None = None` and writes `"points": _points_json(points, path_of)` in both headers (:335, :368); the loader reads `header["points"]` (add `"points"` to the names checked at :453) and passes it to both `LocalBody(...)` calls (:479, :511):

```python
def _points_json(points, path_of) -> list:
    """`LocalBody.points` as rows `[feature path, x, y, z, u, v]` (x, y or z null when left out), sorted."""
    rows = [[path_of(f), *p.coords, u, v] for f, resolved in (points or {}).items() for p, u, v in resolved]
    return sorted(rows, key=lambda r: [r[0], *(c if c is not None else -1e300 for c in r[1:4])])


def _load_points(rows, node_of) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed points: {rows!r}")
    points: dict = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise SerializeError(f"malformed point: {row!r}")
        path, *coords, u, v = row
        point = PartPoint(*(None if c is None else float(c) for c in coords))
        points[node_of(path)] = (*points.get(node_of(path), ()), (point, float(u), float(v)))
    return points
```

  `cache.py:706` passes `local.points`. A format-9 entry no longer loads (the format mismatch is a miss, as every bump).
- [ ] **Step 8: Inspect.** `actions._geometry`'s `Feature` branch, before `return out`:

```python
        from aicad.kernel.measure_expr import _find

        owner = _find(built, found.owner)
        resolved = owner.points.get(found) if owner is not None else None
        if resolved:  # L1: each xyz the feature took, and the (u, v) it resolved to
            out["points"] = [{"xyz": list(p.coords), "uv": [u, v]} for p, u, v in resolved]
```

  `replies.inspect_text`'s feature branch adds after the roles line `*[f"  point {_point_text(p)}" for p in node.get("points", [])]` with:

```python
def _point_text(point: dict) -> str:
    """`xyz(x=6.2mm, y=-11.55mm) at (u, v) (6.2, -11.55)mm`: an xyz a feature took and where it resolved (L1)."""
    given = ", ".join(f"{a}={_num(v)}mm" for a, v in zip("xyz", point["xyz"]) if v is not None)
    return f"xyz({given}) at (u, v) ({_num(point['uv'][0])}, {_num(point['uv'][1])})mm"
```

  `_placement_text`'s `"on"` branch prints `f" at {placement['point']}"` before the offset when the record has `"point"`.
- [ ] **Step 9: Codes, exports and help.** `STOPPING` gains `"bad-point"` (with the comment "an xyz that cannot be placed on its face (L1, aicad.core.xyz): an in-plane coordinate left out, off the plane, or a pattern of faces"); main spec §4.2 lists it; §3.3 gains: "*(L1)* Wherever a face offset (u, v) is taken, `xyz(x=, y=, z=)` gives a point in the part's own coordinates instead, projected onto the face along its normal." `aicad.__init__`: `**dict.fromkeys(("xyz",), "aicad.core.xyz"),` and `"xyz"` in `__all__`. `reference.frames_text`'s "Where a face's (u, v) starts" ends: "or give the point in the part's own axes: `.on(face, offset=xyz(x=6.2*mm, y=-11.55*mm))`; inspect shows the (u, v) it resolved to."
- [ ] **Step 10: Run** `uv run pytest tests/layout/test_xyz.py tests/core/test_sketch.py tests/kernel/test_placement.py tests/core/test_patterns.py tests/kernel/test_patterns.py tests/holes/test_kernel.py tests/holes/test_checks.py tests/test_cache.py tests/test_cache_loading.py tests/test_help_frames.py tests/test_meta.py tests/test_message_values.py -q`. Expected: PASS.
- [ ] **Step 11: Commit:**

```bash
git add src/aicad/core/xyz.py src/aicad/core/placement.py src/aicad/core/part.py src/aicad/core/features.py \
  src/aicad/core/sketch.py src/aicad/kernel/points.py src/aicad/kernel/evaluate.py src/aicad/kernel/tagged.py \
  src/aicad/kernel/serialize.py src/aicad/cache.py src/aicad/kernel/holes.py src/aicad/kernel/hole_checks.py \
  src/aicad/actions.py src/aicad/replies.py src/aicad/diagnostics.py src/aicad/__init__.py src/aicad/reference.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/layout/test_xyz.py tests/core/test_sketch.py
git commit -m "L1 Task 4: xyz, part-frame points wherever a face offset is taken, resolved at evaluation and shown by inspect

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Measures take what you name: features, instances, split faces, D-bores, `.axis`, `.bbox_center`

**Files:**
- Modify:
  - `src/aicad/measure_parse.py`: `REF_PROPERTIES` (:33) plus `BARE_REF_PROPERTIES` and `SOFT_PROPERTIES`; the docstring.
  - `src/aicad/core/graph.py`: `MEASURE_NAMES` (:90) leaves out the soft properties.
  - `src/aicad/kernel/measure_expr.py`:
    - the module docstring (:1-108);
    - `measure` (:154-171);
    - `_Target` (:197-213);
    - `target` (:92-162 of the evaluator: the `FeatureInstance`/`Feature` refusals at :132-143);
    - `expr` (:325-339), `bare` (:359-376), `prop` (:378-398), `face_prop` (:452-466);
    - `call` (:468-481), `fn_distance` (:483-493);
    - `_plane_distance` (:566-580), which moves to `kernel.measure` in Task 6 (here it stays);
    - new `_one_axis`, `_mixed_radius`, `_face_at`.
  - `src/aicad/replies.py`: `measure_text` (:388-404).
  - `src/aicad/kernel/evaluate.py`: `_piece_at_nominal`'s message (:653-660).
  - `src/aicad/cli.py`: the `measure` help (:580-583) names `.axis`, `.bbox_center` and that a feature measures as its faces.
- Create: `tests/layout/test_measure_reduce.py`.
- Edit (each pins a refusal the spec turns into a reduction or a message the spec extends):
  - `tests/test_measure.py:316` and `:324`: the two `rig.plate.base` rows leave `test_not_measurable`'s table ("A feature ... measures as the union of its faces"); `test_a_feature_measures_as_its_faces` in the new file covers them.
  - `tests/test_m2c_measure.py:418-421` (`test_other_measures_of_an_instance_keep_their_message`): `control_knob.ribs[0].volume` now fails as a face set does: `"volume is a property of parts" in err["message"]`.
  - `tests/test_errors.py:282-284`, `:307-310`, `tests/kernel/test_evaluate.py:134-137`, `:339-343`: the `reference-cardinality` message for a split face gains its tail `; gap(), distance() and aicad measure take its N pieces as they are` (spec §4: "that error now names the uses that take pieces").

**Interfaces:**
- *Consumes:* `_feature_target`, `_hole_target`, `_surface`, `_bbox`, `_cylinders`, `_axis`, `_surface_type`, `_q`, `_round`, `face_label`, `FaceKey`, `BRepExtrema_DistShapeShape`.
- *Produces:*
  - The measure reply's additive `"note"` (`"as its 3 faces"`; `"and 1 flat face"`; `"nearest points on a.top and b.bottom"`; several joined by `"; "`); `measure_text` shows it as `  (note)`.
  - Properties `axis` (`{"point": [q, q, q], "direction": [x, y, z]}`, located at the point) and `bbox_center` (`[q, q, q]`); `BARE_REF_PROPERTIES = ("area", "normal", "center", "diameter", "radius", "count")`; `SOFT_PROPERTIES = ("axis",)`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_measure_reduce.py`:

```python
"""Measures take what you name (L1 spec §4): a feature or pattern instance measures as the union of its faces, a
face split by later cuts as its pieces (in gap() too), a D-bore's diameter as its arc with the flat noted, `.axis`
and `.bbox_center` are new, `.center` stays the centroid of the face as cut; the split-face error names the uses
that take pieces."""
import pytest

from aicad import (D_SHAFT_6, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, build, gap, hole, mm)
from aicad.kernel.measure_expr import measure
from aicad.refs.faceset import ReferenceCardinalityError


class Plate(Part):
    """40 x 20 x 4mm; a 4mm slot 2mm deep across its underside (it splits base.bottom in two); a hole at x=12 (so
    base.top's centroid shifts to -x); two posts; a datum 10mm up."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 4 * mm)
        self.slot = Extrude(Sketch.rect(4 * mm, 30 * mm).on(self.base.bottom), 2 * mm, cut=True)
        self.hole = Holes(3 * mm, at=[(12 * mm, 0 * mm)]).through(self.base.top)
        self.posts = Box(2 * mm, 2 * mm, 5 * mm).on(self.base.top).at_each([(-12 * mm, 6 * mm), (12 * mm, 6 * mm)])
        self.level = Datum.offset(self.origin, 10 * mm)
        self.port("under", self.base.bottom)
        self.port("lvl", self.level)


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 5 * mm)
        self.port("top", self.body.top)


class Kit(Assembly):
    def build(self):
        self.p = Plate()
        self.b = Block().at(0 * mm, 0 * mm, -20 * mm)

    def checks(self):
        yield gap(self.p.under, self.b.top, at_least=14 * mm, at_most=16 * mm)  # a split face's port


@pytest.fixture(scope="module")
def kit():
    result = build(Kit())
    assert result.ok, str(result)
    return result


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out


def test_a_feature_measures_as_its_faces(kit):
    out = value(kit, "kit.p.slot.area")
    assert out["value"]["value"] == pytest.approx(4 * 20 + 2 * (20 * 2)) and out["note"] == "as its 3 faces"
    bare = value(kit, "kit.p.slot")
    assert set(bare["value"]) >= {"area", "center"} and "count" not in bare["value"]
    assert bare["note"] == "as its 3 faces"


def test_a_feature_in_distance_says_what_it_reduced_to_and_where_the_nearest_points_are(kit):
    out = value(kit, "distance(kit.p.slot, kit.p.base.top)")
    assert out["value"]["value"] == pytest.approx(2.0)
    note = out["note"]
    # the roof and the sides' top edges are all 2mm from the top: whichever OCCT names first
    assert note.startswith("kit.p.slot as its 3 faces; nearest points on kit.p.slot.") and "kit.p.base.top" in note


def test_an_instance_and_a_datum_measure(kit):
    centre = value(kit, "kit.p.posts[1].center")["value"]
    assert centre[0]["value"] == pytest.approx(12.0, abs=0.5) and centre[1]["value"] == pytest.approx(6.0, abs=0.5)
    assert value(kit, "distance(kit.p.lvl, kit.p.base.top)")["value"]["value"] == pytest.approx(6.0)


def test_count_of_a_feature_is_still_refused(kit):
    err = measure(kit, "kit.p.slot.count")["error"]
    assert err["code"] == "not-measurable" and "is a feature" in err["message"]


def test_a_split_face_measures_as_its_pieces_and_its_port_works_in_gap(kit):
    out = value(kit, "kit.p.under")
    assert out["value"]["count"] == 2 and out["value"]["area"]["value"] == pytest.approx(40 * 20 - 4 * 20)
    [c] = kit.checks
    assert c.passed and c.measured.value == pytest.approx(15.0)


def test_center_is_the_centroid_as_cut_and_bbox_center_the_boxes(kit):
    centre = value(kit, "kit.p.base.top.center")["value"]
    assert centre[0]["value"] < -0.01  # the hole at x=12 pulls it to -x
    assert [c["value"] for c in value(kit, "kit.p.base.top.bbox_center")["value"]] == pytest.approx([0, 0, 4])


class Knob(Part):
    process = "none"

    def build(self):
        self.body = Cylinder(8 * mm, 10 * mm)
        self.bore = Holes(hole.bore(D_SHAFT_6), depth=8 * mm).through(self.body.bottom)
        self.axis = Datum.axial("+z")  # a feature named like the new property


@pytest.fixture(scope="module")
def knob():
    result = build(Knob())
    assert result.ok, str(result)
    return result


def test_a_d_bores_diameter_is_its_arcs_with_the_flat_noted(knob):
    out = value(knob, "knob.bore.wall.diameter")
    assert out["value"]["value"] == pytest.approx(6.0) and out["note"] == "and 1 flat face"
    assert value(knob, "knob.bore.wall.radius")["value"]["value"] == pytest.approx(3.0)


def test_axis_is_the_cylinders_point_and_direction(knob):
    out = value(knob, "knob.bore.wall.axis")["value"]
    assert [abs(c) for c in out["direction"]] == pytest.approx([0, 0, 1])
    assert [p["value"] for p in out["point"]][:2] == pytest.approx([0, 0], abs=1e-6)
    assert out["point"][2]["value"] == pytest.approx(4.0, abs=0.5)


def test_a_feature_named_axis_is_still_its_path(knob):
    out = value(knob, "knob.axis")
    assert set(out["value"]) == {"center", "normal"}


def test_the_text_form_shows_the_note(knob):
    from aicad.replies import measure_text

    [line] = measure_text(measure(knob, "knob.bore.wall.diameter"))
    assert line.startswith("knob.bore.wall.diameter = 6mm") and line.endswith("(and 1 flat face)")


def test_the_split_face_error_names_the_uses_that_take_pieces():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    [e] = [d for d in build(Ribbed()).diagnostics if d.level == "error"]
    assert e.code == "reference-cardinality"
    assert e.message.endswith("; gap(), distance() and aicad measure take its 2 pieces as they are")
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_measure_reduce.py -q`. Expected: FAIL (a feature is `not-measurable`; no `note`; no `axis`).

- [ ] **Step 3: The properties.** `src/aicad/measure_parse.py`:

```python
REF_PROPERTIES = ("area", "normal", "center", "diameter", "radius", "count", "axis", "bbox_center")
# what a bare face-set path reports (L1 keeps today's six; .axis and .bbox_center are asked for by name)
BARE_REF_PROPERTIES = REF_PROPERTIES[:6]
# a property name that is first tried as a path (L1): `axis` is a datum's or port's name in the kits and examples
SOFT_PROPERTIES = ("axis",)
```

  `src/aicad/core/graph.py:90`: `MEASURE_NAMES = frozenset(PROPERTIES) - frozenset(SOFT_PROPERTIES)` (import `SOFT_PROPERTIES` beside `PROPERTIES`).

- [ ] **Step 4: Reduce, and note it.** In `src/aicad/kernel/measure_expr.py`:
  - `_Target` gains `note: str | None = None` and `reduced: object = None` (the feature or instance a face set was reduced from).
  - The evaluator gains `self.notes: list[str] = []` in its constructor; `measure()` reads `value, location = evaluator.expr(tree)` and adds `out["note"] = "; ".join(evaluator.notes)` when there are notes.
  - `target(self, path, whole=False, named=False)`: replace the `FeatureInstance` and `Feature` refusals (:132-143) with:

```python
        if isinstance(found, (Feature, FeatureInstance)):  # L1: a feature measures as the union of its faces
            reduced = self._feature_target(name, found, path.column)
            n = len(reduced.faces)
            reduced.note, reduced.reduced = f"as its {n} face{'' if n == 1 else 's'}", found
            self.notes.append(f"{name} {reduced.note}" if named else reduced.note)
            return reduced
```

    (`whole` already took this branch for `bbox()`; it now notes too.) `call()` passes `named=True`.
  - `prop()`: before `face_prop`, `if name == "count" and target.reduced is not None: raise NotMeasurable(_count_refusal(target.name, target.reduced))`, where `_count_refusal` returns today's refusals verbatim (moved out of `target()`): for a feature pattern `f"{name} is a feature, a pattern of {n} instances (inspect {name} lists them); count counts faces: measure one of its faces, as in {name}.{role}.count"`, for a feature `f"{name} is a feature; measure one of its faces: {roles}"`, for an instance `f"{name} is a pattern instance; measure one of its faces: {roles}"`; so `tests/test_m2a_measure.py:130-134` and `tests/test_m2b_measure.py:72-76` hold unchanged.
  - `bare()`: face sets iterate `BARE_REF_PROPERTIES`, leaving out `"count"` when `target.reduced is not None`.
  - `expr()`: a `Prop` whose name is in `SOFT_PROPERTIES` is first tried as the path `f"{node.path.text}.{node.name}"` (`self.resolve`; on `AicadError`, it is the property); `call()` does the same for a `Prop` argument before refusing it as "a property".
  - `face_prop()`:

```python
    def face_prop(self, target: _Target, name: str) -> tuple[object, object]:
        area, center = _surface(target.shape)
        if name == "area":
            return _q(area, "area"), center
        if name == "center":  # the area centroid of the faces as cut (a hole shifts it); bbox_center ignores it
            return [_q(c, "length") for c in center], center
        if name == "bbox_center":
            _, middle = _bbox(target.shape)
            return [_q(c, "length") for c in middle], middle
        if name == "count":
            return len(target.faces), center
        if name == "normal":
            return _round(list(_planes(target.faces, target.name))), center
        if name == "axis":
            point, direction = _axis_line(target.faces, target.name)
            return {"point": [_q(c, "length") for c in point], "direction": _round(list(direction))}, _round(point)
        if all(_surface_type(f) == GeomAbs_Plane for f in target.faces):
            radius, center = _discs(target.faces, target.name)  # (M2c) a flat face's outline circle
        elif all(_surface_type(f) == GeomAbs_Cylinder for f in target.faces):
            radius = _cylinders(target.faces, target.name)
        else:  # L1: a D-bore's wall: its arcs, the rest noted
            radius, others = _mixed_radius(target.faces, target.name)
            self.notes.append(others)
        return _q(2 * radius if name == "diameter" else radius, "length"), center
```

  - New geometry helpers after `_axis`:

```python
def _one_axis(cylinders: list, name: str) -> tuple[tuple, tuple]:
    """`(a point, the direction)` of the one axis a set of cylindrical faces turns about (each face's axis line
    within 1e-6mm of the first's), else `ambiguous-measure`."""
    direction = _axis(cylinders, name)
    first = BRepAdaptor_Surface(cylinders[0]).Cylinder().Axis().Location()
    p0 = (first.X(), first.Y(), first.Z())
    for face in cylinders[1:]:
        loc = BRepAdaptor_Surface(face).Cylinder().Axis().Location()
        d = [c - o for c, o in zip((loc.X(), loc.Y(), loc.Z()), p0)]
        along = _dot(d, direction)
        if math.dist(d, [along * c for c in direction]) > _TOL:
            raise AmbiguousMeasure(f"{name} has cylinders on different axes; measure one of them")
    return p0, direction


def _axis_line(faces: list, name: str) -> tuple[list, tuple]:
    """The axis of the cylindrical faces in `faces` (L1 `.axis`): its point nearest their centroid, and its
    direction (one sign per axis, as `angle()` reads it)."""
    cylinders = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
    if not cylinders:
        raise NotMeasurable(f"{name} has no cylindrical face, so it has no axis")
    p0, direction = _one_axis(cylinders, name)
    _, centre = _surface(_compound(cylinders))
    t = _dot([c - o for c, o in zip(centre, p0)], direction)
    return _round([o + t * d for o, d in zip(p0, direction)]), direction


def _mixed_radius(faces: list, name: str) -> tuple[float, str]:
    """The radius of a face set's cylinders sharing one axis and radius (a D-bore's arc, L1), and the note on the
    rest: `and 1 flat face`."""
    cylinders = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
    rest = [f for f in faces if _surface_type(f) != GeomAbs_Cylinder]
    if not cylinders:
        raise NotMeasurable(f"{name} is not cylindrical, so it has no diameter or radius")
    radius = _cylinders(cylinders, name)
    _one_axis(cylinders, name)
    kind = "flat" if all(_surface_type(f) == GeomAbs_Plane for f in rest) else "other"
    return radius, f"and {len(rest)} {kind} face{'' if len(rest) == 1 else 's'}"
```

  - `fn_distance`: after the faces-and-faces case computes `p, q`, add `self.notes.append(f"nearest points on {self._face_at(p, a)} and {self._face_at(q, b)}")`; with a frame end, the frame's side reads `the plane of <name>`. `_face_at` finds the face of the target (its `faces`, or the faces of its `shape` for a part) holding the point (`BRepExtrema_DistShapeShape` from a vertex, within 1e-6mm), named by its tags in whichever evaluated body holds it (`face_label(n.body.table.faces.get(FaceKey(face), ()))` over `_nodes(self.built)`), else the target's name.
- [ ] **Step 5: The text form.** `replies.measure_text`: `if out.get("note"): line += f"  ({out['note']})"`.
- [ ] **Step 6: The split-face error.** In `kernel/evaluate.py` `_piece_at_nominal`, the reworded message ends: `"... anchor it on a datum instead (self.seat = Datum.offset(...), and port or place on that); gap(), distance() and aicad measure take its {len(faces.keys)} pieces as they are"`. Update the four tests named under Files with that tail.
- [ ] **Step 7: The two other existing tests.** `tests/test_measure.py`: drop the rows `("rig.plate.base.area", ...)` and `("rig.plate.base", ...)` from `test_not_measurable`'s parameters (spec §4: a feature measures). `tests/test_m2c_measure.py:418-421`: `assert "volume is a property of parts" in err["message"]` (a reduced instance is a face set; a face set has no volume).
- [ ] **Step 8: Run** `uv run pytest tests/layout/test_measure_reduce.py tests/test_measure.py tests/test_m2a_measure.py tests/test_m2b_measure.py tests/test_m2c_measure.py tests/test_errors.py tests/kernel/test_evaluate.py tests/test_m2d_friction.py tests/test_reference.py tests/test_meta.py -q`. Expected: PASS.
- [ ] **Step 9: Commit:**

```bash
git add src/aicad/measure_parse.py src/aicad/core/graph.py src/aicad/kernel/measure_expr.py src/aicad/replies.py \
  src/aicad/kernel/evaluate.py src/aicad/cli.py tests/layout/test_measure_reduce.py tests/test_measure.py \
  tests/test_m2c_measure.py tests/test_errors.py tests/kernel/test_evaluate.py
git commit -m "L1 Task 5: measures reduce what they are named: features, instances, split faces, D-bores; .axis, .bbox_center

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Checks say where: `gap()` to a plane, nearest points and faces, an overlap's box and faces

**Files:**
- Modify:
  - `src/aicad/checks.py`: `CheckResult` (:33-78) gains `marks`; `_gap_face` (:404-417) takes datum and frame ports and the part's own datums; `gap`'s docstring (:420-427).
  - `src/aicad/kernel/measure.py`:
    - new `plane_distance`, `frame_separation`, `FramesMeet`;
    - `_result` (:252-256) takes `marks`;
    - `_gap_faces` (:527-548) and `_gap` (:551-570) rewritten around `_gap_end`;
    - `_common` (:365-376) gains `_overlap`;
    - `_no_interference` (:480-516) puts the overlap's box, centre and faces in its failure;
    - the module docstring.
  - `src/aicad/kernel/measure_expr.py`: `_plane_distance` and `_datum_separation` (:554-580) call the two moved helpers.
  - `src/aicad/kernel/render.py`: the `"diagnostics"` highlight (:989-994) also highlights the faces a failed check marks.
- Create: `tests/layout/test_checks_where.py`.
- No existing test changes: every existing overlap and gap assertion reads a prefix or a fragment the new messages keep (`"is 4mm, expected >= 6mm" in c.message`, `"over the allowed 5mm³" in c.message`), and a passing check's message is unchanged.

**Interfaces:**
- *Consumes:* `port_frame`, `Built.frame_of`, `_solutions`, `_tight_bounds`, `_compound`, `_placed_bodies`, `_named_faces`, `_in_frame_of` (Task 3), `history.shapes_of`, `TopExp.MapShapes_s`, `OCP.collections`' `ShapeMap` and `AncestorMap` (as `kernel/ops.py:21-22` imports them).
- *Produces:*
  - `plane_distance(frame, shape) -> (value, (point on the plane, point on the shape))`; `frame_separation(a, b) -> (value, (a's origin, its projection on b))`, raising `FramesMeet` for planes that are not parallel.
  - `CheckResult.marks: tuple` (`field(default=(), repr=False, compare=False)`; not in `to_dict()`): world points on the faces a failure is about.
  - A failing `gap` message: `"<label> is 0.1mm, expected >= 0.15mm; nearest points (x, y, z)mm on <face> and (x, y, z)mm on <face>"` (points in the checking part's frame, rounded to 0.01mm; a plane end reads `the plane of <port>`).
  - A failing `no_interference` clash: `"<a> and <b> overlap by 126mm³ in x 2..5, y -2..5, z 4..10mm (centre (3.5, 1.5, 7)mm), bounded by <a's faces> and <b's faces>"`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_checks_where.py`:

```python
"""Checks say where (L1 spec §4): gap() takes a frame or datum port as its infinite plane; a failing gap names the
nearest points and the face each lies on; a failing no_interference gives the overlap's volume, box and centre in
the checking part's frame and the faces of each part that bound it, which render --highlight diagnostics shows."""
import re

import pytest

from aicad import Assembly, Box, Datum, Part, build, gap, mm, no_interference
from aicad.core.graph import ModelError


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)
        self.port("right", self.body.right)


class Level(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 1 * mm)
        self.up = Datum.offset(self.origin, 25 * mm)
        self.low = Datum.offset(self.origin, 5 * mm)
        self.side = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("up", self.up)
        self.port("low", self.low)
        self.port("side", self.side)
        self.port("floor", self.plate.top)


def kit(make):
    class Kit(Assembly):
        def build(self):
            self.level = Level()
            self.block = Block().at(0 * mm, 0 * mm, 5 * mm)  # z 5..15

        def checks(self):
            yield make(self)

    return Kit


def only(result):
    [c] = result.checks
    return c


def test_a_gap_to_a_datum_port_is_to_its_plane():
    c = only(build(kit(lambda s: gap(s.level.up, s.block.top, at_least=9 * mm, at_most=11 * mm))()))
    assert c.passed, c.message
    assert c.measured.value == pytest.approx(10.0)


def test_a_gap_from_a_plane_to_a_face_and_between_two_parallel_planes():
    c = only(build(kit(lambda s: gap(s.level.up, s.level.floor, at_least=23 * mm))()))
    assert c.passed and c.measured.value == pytest.approx(24.0)
    c = only(build(kit(lambda s: gap(s.level.up, s.level.low, at_least=19 * mm))()))
    assert c.passed and c.measured.value == pytest.approx(20.0)


def test_two_frames_that_meet_fail_saying_so():
    c = only(build(kit(lambda s: gap(s.level.up, s.level.side, at_least=1 * mm))()))
    assert not c.passed and c.code == "not-measurable" and "they meet" in c.message


def test_a_failing_gap_names_the_nearest_points_and_their_faces():
    c = only(build(kit(lambda s: gap(s.level.floor, s.block.top, at_least=20 * mm))()))
    assert not c.passed
    assert c.message.startswith("gap(level.floor, block.top) is 14mm, expected >= 20mm; nearest points (")
    assert re.search(r"\)mm on kit\.level\.plate\.top and \([^)]*, 15\)mm on kit\.block\.body\.top$", c.message), \
        c.message


def test_a_frame_port_still_refuses_a_pattern_port():
    from aicad import Holes

    class Drilled(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 2 * mm)
            self.holes = Holes(3 * mm, at=[(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]).through(self.body.top)
            self.port("mount", self.holes)

    class Rig(Assembly):
        def build(self):
            self.d = Drilled()

        def checks(self):
            yield gap(self.d.mount, self.d.mount, at_least=1 * mm)

    c = only(build(Rig()))
    assert not c.passed and c.code == "bad-check-args" and "(a pattern port)" in c.message


class A(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)  # x -5..5, y -5..5, z 0..10


class B(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Pair(Assembly):
    def build(self):
        self.a = A()
        self.b = B().at(7 * mm, 3 * mm, 4 * mm)  # x 2..12, y -2..8, z 4..14: they share x 2..5, y -2..5, z 4..10

    def checks(self):
        yield no_interference(self.a, self.b)


class Moved(Assembly):
    def build(self):
        self.pair = Pair().at(100 * mm, 0 * mm, 0 * mm)


def box_of(message: str) -> list[float]:
    m = re.search(r"in x (\S+)\.\.(\S+), y (\S+)\.\.(\S+), z (\S+)\.\.(\S+)mm", message)
    return [float(v) for v in m.groups()]


@pytest.mark.parametrize("root, path", [(Pair, "pair"), (Moved, "moved.pair")])
def test_an_overlap_names_its_box_centre_and_faces_in_the_checking_parts_frame(root, path):
    result = build(root())
    [c] = [c for c in result.checks if c.name.startswith("no_interference")]
    assert not c.passed and c.measured.value == pytest.approx(3 * 7 * 6)
    assert c.message.startswith(f"{path}.a and {path}.b overlap by 126mm³ in ")
    assert box_of(c.message) == pytest.approx([2, 5, -2, 5, 4, 10], abs=0.01)  # within 0.01mm (spec §12)
    assert "(centre (3.5, 1.5, 7)mm)" in c.message
    for face in ("a.body.right", "a.body.back", "a.body.top", "b.body.left", "b.body.front", "b.body.bottom"):
        assert f"{path}.{face}" in c.message, c.message
    shift = 100 if root is Moved else 0
    assert c.location == pytest.approx((3.5 + shift, 1.5, 7), abs=1e-6)  # the location stays in the world
    assert len(c.marks) == 6 and "marks" not in c.to_dict()


def test_render_highlights_the_overlap(tmp_path):
    from aicad.kernel.render import render

    views = render(build(Pair()), views=("iso",), size=(200, 150), highlight="diagnostics")
    assert len(views) == 1 and views[0].png
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_checks_where.py -q`. Expected: FAIL (`gap a: expected a face ... got port kit.level.up (a datum port)`; no box in the overlap message).

- [ ] **Step 3: The declaration side.** In `src/aicad/checks.py`:
  - `CheckResult` gains, after `ports`, `marks: tuple = field(default=(), repr=False, compare=False)  # L1: world points on the faces a failure is about (render --highlight diagnostics); not part of the reply`.
  - `_gap_face`:

```python
def _gap_face(value: object, what: str, source: str | None) -> "Port | Ref":
    """A face, datum or frame port (a direct child's, or the part's own), a face ref of the part's own, or one of
    its datums (L1: a datum or frame is its infinite plane); anything else is `bad-check-args`."""
    from aicad.core.datums import Datum, DatumPattern, DatumRef

    if isinstance(value, Port) and value.kind in ("face", "datum", "frame"):
        _not_a_tool(value.owner, value.owner, source)
        return value
    if isinstance(value, Ref) or (isinstance(value, (Datum, DatumRef)) and not isinstance(value, DatumPattern)):
        return value
    shown = f"port {value} (a {value.kind} port)" if isinstance(value, Port) else value_text(value)
    raise ModelError(
        f"{what}: expected a face, a child's face, datum or frame port like self.wheel.flange, or a face or datum "
        f"of this part like self.base.top, got {shown}",
        code="bad-check-args", source=source,
    )
```

  - `gap`'s docstring: "Each end is a face port of a direct child (forwarded ports too), a datum or frame port (its infinite plane: the distance from the other end's nearest point, along its normal; between two parallel planes, their separation), or a face or datum of the checking part itself. ... A failure names the nearest points (in the checking part's frame) and the face each lies on."

- [ ] **Step 4: The kernel.** In `src/aicad/kernel/measure.py` (imports: `from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex`, `from OCP.gp import gp_Pln`, `from OCP.TopAbs import TopAbs_FACE, TopAbs_IN`, `from OCP.TopExp import TopExp`, `from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap` (as `kernel/render.py:68` imports it), `from aicad.core.datums import Datum, DatumRef`, `from aicad.kernel.evaluate import Built, port_frame`, `from aicad.kernel.history import shapes_of`, `from aicad.kernel.faces import ..., centroid`, `from aicad.refs.tags import face_label` already):

```python
class FramesMeet(Exception):
    """Two frames that are not parallel: their planes meet, so there is no distance between them."""


def plane_distance(frame, shape) -> tuple[float, tuple]:
    """The distance from `frame`'s unbounded plane to `shape` (0 when the shape crosses it), and the two closest
    points (on the plane, on the shape): measured against a square of the plane large enough that every point of
    the shape projects inside it (moved here from `measure_expr`, L1, so gap() reads it too)."""
    b = _tight_bounds(shape)
    lo, hi = b[:3], b[3:]
    centre = [(l + h) / 2 for l, h in zip(lo, hi)]
    reach = math.dist(lo, hi) + math.dist(centre, frame.origin) + 1.0
    plane = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), -reach, reach, -reach, reach).Face()
    value, pairs = _solutions(plane, shape)
    return value, pairs[0]


def frame_separation(a, b) -> tuple[float, tuple]:
    """The distance between two parallel frames' planes, along `a`'s n, and the two closest points: `a`'s origin
    and its projection on `b`'s plane. `FramesMeet` when they are not parallel."""
    n = a.n
    if abs(abs(sum(x * y for x, y in zip(n, b.n))) - 1) > 1e-6:
        raise FramesMeet()
    d = sum((q - p) * c for p, q, c in zip(a.origin, b.origin, n))
    return abs(d), (tuple(a.origin), tuple(p + d * c for p, c in zip(a.origin, n)))


def _local_text(node: Built, point) -> str:
    """`(x, y, z)mm`: a world point in `node`'s own frame, rounded to 0.01mm (L1: what a failure names)."""
    p = gp_Pnt(*point)
    if node.placement is not None:
        p = p.Transformed(node.placement.Inverted())
    return "(" + ", ".join(f"{round(c, 2) + 0.0:g}" for c in (p.X(), p.Y(), p.Z())) + ")mm"


def _label_at(point, labeled: list) -> str:
    """The name of the face of `labeled` (`(face, name)` pairs) nearest `point` (the one it lies on)."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    return min(labeled, key=lambda pair: BRepExtrema_DistShapeShape(vertex, pair[0]).Value())[1]


def _gap_end(node: Built, end, decl: Gap) -> tuple:
    """One end of a gap: `("plane", frame, text)` for a datum or frame port, or a datum of `node`'s part (its
    infinite plane, placed), else `("faces", [(face, name)], text)`; anything not `node`'s own nor a direct
    child's port is `encapsulation`."""
    owner = node.part
    if isinstance(end, Port) and end.kind in ("datum", "frame"):
        if not (end.owner is owner or (end.owner.owner is owner and node.children.get(end.owner.name) is not None)):
            raise EncapsulationError(
                f"{decl.label} uses port {end}; a check names its own faces or a direct child's ports "
                f"({', '.join(node.children) or 'no children'})", path=owner.path, source=decl.source)
        return "plane", port_frame(node, end).frame, f"the plane of {end}"
    if isinstance(end, (Datum, DatumRef)):
        datum = end.datum if isinstance(end, DatumRef) else end
        if datum.owner is not owner:
            raise EncapsulationError(f"{decl.label} uses {end}, a datum of {datum.owner.path}; name a port of it "
                                     "instead", path=owner.path, source=decl.source)
        return "plane", node.frame_of(end), f"the plane of {end}"
    faces = _gap_faces(node, end, decl)
    ref = end.ref if isinstance(end, Port) else end
    table = node.owner_of(ref).body.table.faces
    return "faces", [(f, face_label(table.get(FaceKey(f), ())) or str(ref)) for f in faces], str(end)


def _gap(node: Built, decl: Gap) -> CheckResult:
    """The smallest distance between the two ends (faces, or a plane: L1), against the bounds; located at the
    midpoint of the closest pair; a failure names the nearest points and the face each lies on."""
    (ka, a, na), (kb, b, nb) = (_gap_end(node, end, decl) for end in (decl.a, decl.b))
    try:
        if ka == "plane" and kb == "plane":
            value, (p, q) = frame_separation(a, b)
            where_a, where_b = na, nb
        elif ka == "plane":
            value, (p, q) = plane_distance(a, _compound(f for f, _ in b))
            where_a, where_b = na, _label_at(q, b)
        elif kb == "plane":
            value, (q, p) = plane_distance(b, _compound(f for f, _ in a))
            where_a, where_b = _label_at(p, a), nb
        else:
            value, pairs = _solutions(_compound(f for f, _ in a), _compound(f for f, _ in b))
            p, q = pairs[0]
            where_a, where_b = _label_at(p, a), _label_at(q, b)
    except FramesMeet:
        return _result(node, decl, FAIL, f"{decl.label}: {decl.a} and {decl.b} are not parallel planes: they meet, "
                       "so there is no gap between them", code="not-measurable")
    value = 0.0 if value <= _EPS else value
    location = tuple((i + j) / 2 for i, j in zip(p, q))
    measured = value * mm
    problems = []
    if decl.at_least is not None and value < decl.at_least.value - _EPS:
        problems.append(f"expected >= {decl.at_least}")
    if decl.at_most is not None and value > decl.at_most.value + _EPS:
        problems.append(f"expected <= {decl.at_most}")
    bounds = [Bound(op, v) for op, v in ((">=", decl.at_least), ("<=", decl.at_most)) if v is not None]
    expected = bounds[0] if len(bounds) == 1 else " and ".join(map(str, bounds))
    if problems:
        where = (f"nearest points {_local_text(node, p)} on {where_a} and {_local_text(node, q)} on {where_b}")
        return _result(node, decl, FAIL, f"{decl.label} is {measured}, {'; '.join(problems)}; {where}", measured,
                       expected, location=location)
    return _result(node, decl, PASS, f"{decl.label} is {measured}", measured, expected, location=location)
```

  (`_gap_faces` keeps its body; its port check accepts only face ports and refs, as `_gap_end` routes the rest. `measure_expr._plane_distance` becomes `plane_distance` imported from here; `_datum_separation` calls `frame_separation` and turns `FramesMeet` into today's `NotMeasurable(f"{a.name} and {b.name} are not parallel; they meet")`.)

  The overlap:

```python
_FACES_SHOWN = 4  # an overlap names at most this many faces of each part, then "and N more"


def _bounding(op, unit: Built, result) -> tuple[list[str], list[tuple]]:
    """The faces of `unit`'s placed bodies that bound the overlap `result` of `op` (a `BRepAlgoAPI_Common`): each
    one the boolean split into a face of the result (`Modified`) or kept whole, named by its tags; and a world
    point on each (its image's centroid), for `render --highlight diagnostics`."""
    kept = ShapeMap()
    TopExp.MapShapes_s(result, TopAbs_FACE, kept)
    names, marks = [], []
    for built, body in _placed_bodies(unit):
        for face, name in _named_faces(built, body):
            images = shapes_of(op.Modified(face))
            if images or kept.Contains(face):
                if name not in names:
                    names.append(name)
                marks.append(centroid(images[0] if images else face))
    return names, marks


def _faces_text(names: list[str]) -> str:
    shown = ", ".join(names[:_FACES_SHOWN])
    return shown + (f" and {len(names) - _FACES_SHOWN} more" if len(names) > _FACES_SHOWN else "")


def _overlap(node: Built, x: Built, y: Built, sx, sy) -> tuple[float, tuple | None, str, tuple]:
    """`(volume, world centroid, where, marks)` of the overlap of units `x` and `y` (their shapes `sx`, `sy`):
    `where` its box and centre in `node`'s frame and the faces of each that bound it (L1 spec §4)."""
    op = BRepAlgoAPI_Common(sx, sy)
    if not op.IsDone():
        raise _KernelFailure("boolean common did not finish")
    shape = op.Shape()
    props = volume_props(shape)
    v = max(props.Mass(), 0.0)
    if v <= _EPS:
        return 0.0, None, "", ()
    c = props.CentreOfMass()
    centre = (c.X(), c.Y(), c.Z())
    b = _tight_bounds(_in_frame_of(node, shape))
    box = ", ".join(f"{axis} {round(b[i], 2) + 0.0:g}..{round(b[i + 3], 2) + 0.0:g}" for i, axis in enumerate("xyz"))
    names_x, marks_x = _bounding(op, x, shape)
    names_y, marks_y = _bounding(op, y, shape)
    where = (f" in {box}mm (centre {_local_text(node, centre)}), bounded by {_faces_text(names_x)} and "
             f"{_faces_text(names_y)}")
    return v, centre, where, tuple(marks_x + marks_y)
```

  `_no_interference` uses `_overlap` in place of `_common` for each pair: `overlap, centre, where, marks = _overlap(node, x, y, sx, sy)`; a clash reads `f"{x.part.path} and {y.part.path} overlap by {_volume(overlap)}{where}"`; the first clash's `marks` go to every failing result (`_result(..., location=where_point, marks=first_marks)`); a pass is unchanged. `_result` gains `marks=()` and passes it to `CheckResult(..., marks=marks)`. `_fits` keeps `_common`.

- [ ] **Step 5: The render.** In `src/aicad/kernel/render.py`'s `"diagnostics"` branch, after the markers loop:

```python
        for c in getattr(result, "checks", ()):  # L1: a failed check's faces (an overlap's), highlighted, unnumbered
            if not c.passed:
                for point in getattr(c, "marks", ()):
                    highlighted |= _nearest_faces(bodies, point, tol)
```

- [ ] **Step 6: Run** `uv run pytest tests/layout/test_checks_where.py tests/test_gap_check.py tests/kernel/test_checks.py tests/holes/test_interference.py tests/test_measure.py tests/test_m2a_measure.py tests/kernel/test_render.py -q`. Expected: PASS. (If `tests/kernel/test_render.py` does not exist, run the render tests `ls tests/kernel | grep render` lists.)
- [ ] **Step 7: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/kernel/measure_expr.py src/aicad/kernel/render.py \
  tests/layout/test_checks_where.py
git commit -m "L1 Task 6: checks say where: gap() to a datum or frame plane, nearest points and faces, an overlap's box, centre and faces

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Fillet and chamfer failures say where: the failing edges and the size that works

**Files:**
- Create: `src/aicad/kernel/edge_retry.py`, `tests/layout/test_edge_retry.py`, `tests/fixtures/projects/l1_gadget/` (`cp docs/superpowers/practice/l1-probe/project/project.toml tests/fixtures/projects/l1_gadget/` and `parts/gadget.py` likewise: a frozen copy of the probe's model, so the record under `docs/` is never a test input).
- Modify: `src/aicad/kernel/ops.py` (`fillet` :1195-1208, `chamfer` :1211-1225, a new `_retried` beside `_explained` :316-329), `src/aicad/kernel/tagged.py` (`KernelOpError` :13-58: `edges`, `with_edges`), `docs/superpowers/occt-issues.md` (OCCT-041 in section G after OCCT-039, and its Index row).
- Edit (the spec changes `feature-failed`'s message: "names edges"):
  - `tests/kernel/test_explain.py:42` `err.message == f"fillet r=5mm failed: {err.cause}"` → `err.message.startswith("fillet r=5mm failed on ") and f"; {err.cause}" in err.message`;
  - `:60` `err.message == "fillet r=5mm failed" and err.cause is None` → `err.message.startswith("fillet r=5mm failed on ") and err.cause is None`;
  - `:280-281` `d.message == f"fillet r=5mm failed: {d.cause}"` → `d.message.startswith("fillet r=5mm failed on ") and f"; {d.cause}" in d.message`.

  `tests/test_chamfer.py:118-131` (`startswith("chamfer d=12mm failed")`, the cause and `builder_status` asserts), `tests/test_errors.py:253` (`^rounded\.round: fillet r=15mm failed`) and the `meet smoothly` and `needs at least one edge` messages (raised before the op) hold unchanged.

**Interfaces:**
- *Consumes:* `explain.face_name(table, face)`, `history.shapes_of`, `TopExp.MapShapesAndAncestors_s`, `BRepAdaptor_Curve`, `BRepGProp.LinearProperties_s`, `KernelOpError`, `_shape_or_raise`.
- *Produces:*
  - `edge_retry.MAX_OPS = 64`, `MAX_TRIES = 8`, `GRID = 0.01`; `EdgeInfo(mid, length, faces)`; `EdgeReport` (`total`, `failing`, `together`, `untried`, `works`, `smallest_failed`, `leave_out`, `ops`, `capped`, `.text(head, cause) -> str`); `edge_report(target, edges, size, works) -> EdgeReport`, `works(edges, size) -> bool` making one OCCT build.
  - `ops.fillet(target, edges, r, feature, *, trial=False)`, `ops.chamfer(target, edges, d, feature, *, trial=False)`.
  - `KernelOpError.edges: EdgeReport | None`, `KernelOpError.with_edges(head, report) -> KernelOpError` (the message becomes `report.text(head, self.cause)`; `cause` is kept).

- [ ] **Step 1: The fixture.** `mkdir -p tests/fixtures/projects/l1_gadget/parts && cp docs/superpowers/practice/l1-probe/project/project.toml tests/fixtures/projects/l1_gadget/ && cp docs/superpowers/practice/l1-probe/project/parts/gadget.py tests/fixtures/projects/l1_gadget/parts/`.

- [ ] **Step 2: Write the failing tests** in `tests/layout/test_edge_retry.py`:

```python
"""Fillet and chamfer failures say where (L1 spec §5): on failure only, aicad retries edge by edge to name the
failing edges (midpoint, length, the two face roles each joins) and bisects, at most 8 tries, for the largest size
that works on all of them; at most 64 operations a failure. The probe's rim chamfer (gadget.Base, its top's
edges) is the real case."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import Box, Chamfer, Fillet, Part, build, mm
from aicad.kernel import edge_retry
from aicad.project import build_file

GADGET = Path(__file__).parent.parent / "fixtures" / "projects" / "l1_gadget"
LOOP = '''        for name in ("front", "back", "left", "right"):  # the rim's outer edges, on the bed
            self.add(f"bed_{name}", Chamfer(0.4 * mm, edges_between=(self.body.top, getattr(self.body, name))))
'''
RIM = "        self.rim = Chamfer({d} * mm, edges_of=self.body.top)  # the probe's first try\n"


def rim_project(tmp_path: Path, d: float = 0.4) -> Path:
    root = Path(shutil.copytree(GADGET, tmp_path / "gadget"))
    source = (root / "parts" / "gadget.py").read_text()
    assert LOOP in source
    (root / "parts" / "gadget.py").write_text(source.replace(LOOP, RIM.format(d=d)))
    return root


def error_of(result):
    [e] = [d for d in result.diagnostics if d.level == "error"]
    return e


def test_the_probes_rim_chamfer_names_its_failing_edges_and_the_size_that_works(tmp_path):
    root = rim_project(tmp_path)
    e = error_of(build_file("parts/gadget.py:Base", root=root))
    assert (e.code, e.path) == ("feature-failed", "base.rim")
    assert e.message.startswith("chamfer d=0.4mm failed on 4 of 18 edges: "), e.message
    # the two short edges where a boss meets the end wall, each between the rim and a boss's side
    for y in ("-16.12", "16.12"):
        assert re.search(rf"\(-29\.12, {y}, 25\.4\)mm, 0\.23mm long, between [^;]*body\.top", e.message), e.message
    works = re.search(r"; (\d+\.\d+)mm works on all 18", e.message)
    assert works is not None and 0.3 <= float(works.group(1)) < 0.4, e.message
    again = build_file("parts/gadget.py:Base", root=rim_project(tmp_path / "again", d=float(works.group(1))))
    assert not [d for d in again.diagnostics if d.level == "error"], str(again)  # the size it names does work


def test_a_retry_stops_at_its_cap_and_says_what_it_found(tmp_path, monkeypatch):
    monkeypatch.setattr(edge_retry, "MAX_OPS", 5)
    e = error_of(build_file("parts/gadget.py:Base", root=rim_project(tmp_path)))
    assert "(stopped at 5 operations" in e.message


class Oversized(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 4 * mm)  # 4mm sides: a 6mm round fails on each top edge alone
        self.round = Fillet(6 * mm, edges_of=self.base.top)


def test_a_fillet_too_big_for_every_edge_gives_the_size_that_fits():
    e = error_of(build(Oversized()))
    assert e.message.startswith("fillet r=6mm failed on 4 of 4 edges: ")
    works = re.search(r"; (\d+(?:\.\d+)?)mm works on all 4", e.message)
    assert works is not None and 3 <= float(works.group(1)) < 4, e.message


def test_a_passing_chamfer_never_retries(monkeypatch):
    def boom(*args):
        raise AssertionError("retried a chamfer that worked")

    monkeypatch.setattr(edge_retry, "edge_report", boom)

    class Fine(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.bevel = Chamfer(0.5 * mm, edges_of=self.base.top)

    assert build(Fine()).ok


def test_the_report_text():
    a = edge_retry.EdgeInfo((1.0, 2.004, 3.0), 0.227, ("p.top", "p.boss.side"))
    report = edge_retry.EdgeReport(total=16, failing=[a], works=0.18, ops=20,
                                   leave_out=[("p.body.top", "p.body.side")])
    assert report.text("chamfer d=0.4mm failed", None) == (
        "chamfer d=0.4mm failed on 1 of 16 edges: (1, 2, 3)mm, 0.23mm long, between p.top and p.boss.side; "
        "0.18mm works on all 16; or leave them out: edges_between=(p.body.top, p.body.side)")
```

- [ ] **Step 3: Run** `uv run pytest tests/layout/test_edge_retry.py -q`. Expected: FAIL (`cannot import name 'edge_retry'`).

- [ ] **Step 4: `src/aicad/kernel/edge_retry.py`:**

```python
"""Naming the edges a fillet or chamfer fails on (L1 spec §5). OCCT says which contour of a fillet failed (and its
`StripeStatus` can segfault, OCCT-002) and nothing at all for a chamfer (OCCT-041), so on a failure, and only then,
aicad retries: it halves the edge set until each failing edge stands alone (an edge whose halves both work fails
only together with others, and is reported so), then bisects the size on a 0.01mm grid, at most 8 tries, for the
largest that works on every edge. Every build counts toward `MAX_OPS`; past it, the report says so and gives what
it found. The builds are the op's own (`ops.chamfer(..., trial=True)`), so a crash in one is in the frames the
fuzz harness knows (`tests/kernel/fuzz_isolation.py` `KNOWN_SITES`)."""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

from aicad.kernel.explain import face_name
from aicad.kernel.history import shapes_of

MAX_OPS = 64  # builds per failure (spec §5)
MAX_TRIES = 8  # bisection steps for the size (spec §5)
GRID = 0.01  # mm: the sizes the bisection tries
_SHOWN = 6  # failing edges named in full, then "and N more"
_LEAVE_OUT = 4  # face pairs offered to leave out


def _mm(value: float) -> str:
    return f"{round(value, 2) + 0.0:g}"


@dataclass(frozen=True)
class EdgeInfo:
    """One edge: its midpoint (by parameter, in the part's own frame), its length and the two faces it joins."""

    mid: tuple[float, float, float]
    length: float
    faces: tuple[str, str]

    def text(self) -> str:
        return (f"({', '.join(_mm(c) for c in self.mid)})mm, {_mm(self.length)}mm long, between {self.faces[0]} "
                f"and {self.faces[1]}")


@dataclass
class EdgeReport:
    """What the retries found (see the module docstring)."""

    total: int
    failing: list = field(default_factory=list)  # EdgeInfo: each fails alone
    together: list = field(default_factory=list)  # lists of EdgeInfo: each list fails only together
    untried: int = 0  # edges the cap left untried
    works: float | None = None  # the largest size tried that works on every edge
    smallest_failed: float | None = None  # the smallest size tried that did not
    leave_out: list = field(default_factory=list)  # (a, b): face pairs whose every edge works
    ops: int = 0
    capped: bool = False

    def text(self, head: str, cause: str | None) -> str:
        n = self.total
        k = len(self.failing) + sum(len(group) for group in self.together)
        named = "; ".join(e.text() for e in self.failing[:_SHOWN])
        if len(self.failing) > _SHOWN:
            named += f"; and {len(self.failing) - _SHOWN} more"
        parts = [f"{head} on {k} of {n} edge{'' if n == 1 else 's'}" + (f": {named}" if named else "")]
        for group in self.together:
            parts.append(f"these {len(group)} fail only together: " + "; ".join(e.text() for e in group[:_SHOWN]))
        if cause:
            parts.append(cause)
        if self.works is not None:
            parts.append(f"{_mm(self.works)}mm works on all {n}")
        elif self.smallest_failed is not None:
            parts.append(f"no size down to {_mm(self.smallest_failed)}mm works on all {n}")
        if self.leave_out:
            parts.append("or leave them out: " + ", ".join(f"edges_between=({a}, {b})" for a, b in self.leave_out))
        text = "; ".join(parts)
        if self.capped:
            untried = f": {self.untried} edges not tried" if self.untried else ""
            text += f" (stopped at {MAX_OPS} operations{untried})"
        return text


def _info(edge, table, ancestors) -> EdgeInfo:
    curve = BRepAdaptor_Curve(edge)
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, props)
    faces = [face_name(table, f) or "(untagged)" for f in shapes_of(ancestors.FindFromKey(edge))][:2]
    while len(faces) < 2:
        faces.append("(untagged)")
    return EdgeInfo((p.X(), p.Y(), p.Z()), props.Mass(), (faces[0], faces[1]))


def edge_report(target, edges: list, size: float, works: Callable[[list, float], bool]) -> EdgeReport:
    """Retry a failed fillet or chamfer of `size` on `edges` of `target` (a `TaggedShape`), each build one call of
    `works(edges, size) -> bool`; see the module docstring."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    infos = [_info(e, target.table, ancestors) for e in edges]
    report = EdgeReport(total=len(edges))

    def trial(indices: list[int], s: float) -> bool | None:
        if report.ops >= MAX_OPS:
            report.capped = True
            return None
        report.ops += 1
        return works([edges[i] for i in indices], s)

    bad: list[int] = []
    together: list[list[int]] = []
    untried: list[int] = []

    def search(group: list[int], known_to_fail: bool) -> None:
        if not known_to_fail:
            ok = trial(group, size)
            if ok is None:
                untried.extend(group)
                return
            if ok:
                return
        if len(group) == 1:
            bad.append(group[0])
            return
        before = len(bad) + len(together) + len(untried)
        half = len(group) // 2
        search(group[:half], False)
        search(group[half:], False)
        if len(bad) + len(together) + len(untried) == before:  # each half works: they fail only together
            together.append(group)

    search(list(range(len(edges))), True)
    lo, hi = 0.0, size
    for _ in range(MAX_TRIES):
        mid = round(math.floor((lo + hi) / 2 / GRID + 1e-9) * GRID, 6)
        if mid <= lo + 1e-9:
            break
        ok = trial(list(range(len(edges))), mid)
        if ok is None:
            break
        if ok:
            lo, report.works = mid, mid
        else:
            hi = mid
    report.smallest_failed = hi if hi < size else None
    report.failing = [infos[i] for i in bad]
    report.together = [[infos[i] for i in group] for group in together]
    report.untried = len(untried)
    unsure = set(bad) | {i for group in together for i in group} | set(untried)
    if unsure and len(unsure) < len(edges):
        pairs: dict = {}
        for i, info in enumerate(infos):
            pairs.setdefault(tuple(sorted(info.faces)), []).append(i)
        report.leave_out = [pair for pair, members in pairs.items()
                            if not unsure & set(members) and "(untagged)" not in pair][:_LEAVE_OUT]
    return report
```

- [ ] **Step 5: The error and the ops.** `src/aicad/kernel/tagged.py` `KernelOpError`: the class gains `edges = None` (with the docstring line "`edges` is the edge-by-edge report of a failed fillet or chamfer (`kernel.edge_retry`, L1); the message then names the failing edges and the size that works") and:

```python
    def with_edges(self, head: str, report) -> "KernelOpError":
        """Record a fillet's or chamfer's edge report and reword the message to it (`EdgeReport.text`), keeping
        `cause` (in place, so the exception chain is kept)."""
        self.edges = report
        self.message = report.text(head, self.cause)
        self.args = (self.message,)
        return self
```

  `src/aicad/kernel/ops.py` (import `from contextlib import nullcontext` and `from aicad.kernel import edge_retry`):

```python
@contextmanager
def _retried(head: str, op, target: TaggedShape, edges, size: float, feature, trial: bool):
    """On a `feature-failed` leaving a fillet or chamfer (L1 spec §5), name its failing edges and the largest size
    that works on all of them (`edge_retry.edge_report`), each retry a build of `op` itself (`trial=True`: no
    explainer, no retry), so a native crash in one is in the frames `KNOWN_SITES` allows. A trial, another code, or
    an error already reported passes through."""
    try:
        yield
    except KernelOpError as err:
        if trial or err.code != "feature-failed" or err.edges is not None or not edges:
            raise

        def works(subset, s: float) -> bool:
            try:
                op(target, subset, s, feature, trial=True)
            except KernelOpError:
                return False
            return True

        err.with_edges(head, edge_retry.edge_report(target, edges, size, works))
        raise


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable, *,
           trial: bool = False) -> TaggedShape:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`). A failure
    names its failing edges and the radius that works on all of them (L1,
    `_retried`); `trial` is one such retry's build."""
    if not edges:
        raise KernelOpError(feature, "fillet needs at least one edge, got none", code="feature-failed")
    head = f"fillet r={r:g}mm failed"
    with (_retried(head, fillet, target, edges, r, feature, trial),
          nullcontext() if trial else _explained(head, ("feature-failed",), _explain_fillet, target, edges, r),
          _kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeFillet(target.shape)
        for edge in edges:
            op.Add(r, edge)
        shape = _shape_or_raise(op, feature, head)
        extra = _edge_faces(op, target, feature)
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)
```

  and `chamfer` the same with `_retried(head, chamfer, target, edges, d, feature, trial)`, `_explain_chamfer`, `BRepFilletAPI_MakeChamfer` and `op.Add(d, edge)`. The line `shape = _shape_or_raise(op, feature, head)` keeps its text: `KNOWN_SITES["fillet"]` matches it by `_shape_or_raise(op,` in `ops.fillet`.

- [ ] **Step 6: OCCT-041** in `docs/superpowers/occt-issues.md`, section G after OCCT-039:

```markdown
### OCCT-041: `BRepFilletAPI_MakeChamfer` reports no failing edge, and fails at a size just above ones that work

- **Operation / API:** `BRepFilletAPI_MakeChamfer::Build` (through `ops.chamfer`).
- **Class:** misleading error.
- **Symptom:** a failed chamfer is `IsDone()=False` and nothing else: unlike `MakeFillet` (`NbFaultyContours`, `FaultyContour`), the chamfer builder has no faulty-edge API in OCP 8.0.1 (`dir(BRepFilletAPI_MakeChamfer)` has no `Faulty*`, `StripeStatus` or `HasResult`). On the L1 probe's rim (`gadget.Base`'s top, 18 edges) 0.4mm fails while every size bisected below it passes up to 0.3984mm; alone, 4 of the 18 edges fail at 0.4mm (two 0.227mm edges where the bosses meet the end wall, and the two boss arcs).
- **Trigger:** `tests/layout/test_edge_retry.py::test_the_probes_rim_chamfer_names_its_failing_edges_and_the_size_that_works` (the fixture `tests/fixtures/projects/l1_gadget`, its four `edges_between` chamfers replaced by `Chamfer(0.4 * mm, edges_of=self.body.top)`).
- **Cause:** unknown; the failing edges are shorter than the chamfer or end where a 4-edge vertex meets, the cases the `MakeFillet` header calls unhandled.
- **aicad's handling:** `kernel/edge_retry.py`: on failure only, halve the edge set to name each failing edge (midpoint, length, its two faces) and bisect the size on a 0.01mm grid (8 tries, 64 builds at most), so the message names the edges and a size that works (0.39mm here).
- **Status:** handled.
- **Found:** L1 planning, 2026-10-08 (the probe's stuck point 13).
- **Upstream:** no.
```

  and the Index row `| OCCT-041 | `MakeChamfer` reports no failing edge | misleading error | handled |`. Cross-link `OCCT-041` from `edge_retry`'s docstring (already there).

- [ ] **Step 7: The three `test_explain.py` assertions** (Files, above).
- [ ] **Step 8: Run** `uv run pytest tests/layout/test_edge_retry.py tests/test_chamfer.py tests/kernel/test_explain.py tests/test_errors.py tests/kernel/test_failures.py tests/kernel/test_draft.py -q`, then the fuzz harness's known-crash tests on their own: `uv run pytest tests/kernel/test_known_crashes.py tests/kernel/test_fuzz_ops.py -q`. Expected: PASS.
- [ ] **Step 9: Commit:**

```bash
git add src/aicad/kernel/edge_retry.py src/aicad/kernel/ops.py src/aicad/kernel/tagged.py \
  docs/superpowers/occt-issues.md tests/layout/test_edge_retry.py tests/fixtures/projects/l1_gadget \
  tests/kernel/test_explain.py
git commit -m "L1 Task 7: a failed fillet or chamfer names its failing edges and the size that works on all (OCCT-041)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: A part's own print direction, read by every print reader, and `render --print`

**Files:**
- Modify:
  - `src/aicad/core/graph.py`: `PART_ATTRIBUTES` and `_WHY` (:97-101).
  - `src/aicad/core/part.py`: the `Part` class attributes (:323-328).
  - `src/aicad/process.py`: new `print_direction_of` after `material_of` (:182-200); `check_parts` (:203-210); `Resolved.value`'s type (:95-114); the module docstring.
  - `src/aicad/kernel/lint.py`: `_overhang` (:1087-1118), `_across_layers` (:1922-1947).
  - `src/aicad/kernel/measure.py`: `_max_overhang` (:338-359).
  - `src/aicad/kernel/holes.py`: `hole_outline` (:291-307), `spec_holes` (:58-90).
  - `src/aicad/kernel/hole_checks.py`: `_outline` (:141-143), `measure_hole_check` (:205-240).
  - `src/aicad/kernel/export.py`: `print_pose` (:220-237) split into `print_trsf`; `_export_each` (:320-347).
  - `src/aicad/cache.py`: `_profile_dump` (:315-329).
  - `src/aicad/kernel/render.py`: `render` (:941-1010).
  - `src/aicad/actions.py`: `_render` (:316-342), `ACTIONS["render"]`.
  - `src/aicad/replies.py`: `render_file` (:759-770).
  - `src/aicad/cli.py`: `cmd_render` (:324-347), the `render` parser (:594-612).
  - `src/aicad/mcp_server.py`: `render` (:490-503).
  - Main spec §3.1 (process and material: a sentence on `print_direction`) and §6 (the `render` row).
- Create: `tests/layout/test_print_direction.py`.
- No existing test changes: every reader falls back to the profile's direction when no part sets one, and the lint-only cache test (`tests/test_worker_actions.py:462`) keeps its hits (Decision 19).

**Interfaces:**
- *Consumes:* `process._declared`, `_origin`, `_setter_source`, `Resolved`; `overhangs(shape, direction, ...)`; `export.pieces`; `ops.moved`.
- *Produces:*
  - `Part.print_direction: tuple | None = None` (a class attribute, in `PART_ATTRIBUTES`: no param, feature, child or port may take the name).
  - `print_direction_of(part, profile) -> Resolved` (`value` a 3-tuple of floats; `origin` `"own"`, an ancestor's path or `"project"`; a bad value `bad-profile` at the class line).
  - `hole_outline(f, resolved, teardrop, profile, direction=None)`; `_outline(a, holes, resolved, profile, direction)`.
  - `export.print_trsf(shape, direction) -> gp_Trsf`; `print_pose(shape, direction)` unchanged in behaviour.
  - `render(result, *, ..., print_pose=False)`; action param `print_pose`; CLI `aicad render FILE --part P --print` writes `<part>-print-<view>.png`; MCP `render(..., print_pose=True)`.
  - `_profile_dump(profile, read, part)` keys the part's effective `print_direction` (and `project_print_direction`) wherever its recording read `print_direction`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_print_direction.py`:

```python
"""A part's own print direction (L1 spec §7): a class attribute like `process`, the nearest ancestor's applying
first, then the profile's [fdm] print_direction; the print lints, max_overhang(), the teardrop rule, the hole checks
and export --each's pose read it; it is in the part's cache key; render --print shows the part in its print pose."""
import struct
from pathlib import Path

import pytest

from aicad import M3, Assembly, Box, Extrude, Holes, Part, Sketch, build, hole, max_overhang, mm
from aicad.cache import key_material
from aicad.cli import main
from aicad.errors import AicadError
from aicad.process import print_direction_of
from aicad.profile import Profile

FDM = Profile(process="fdm")


class Tub(Part):
    """An open box, floor on the bed: nothing faces down but its floor."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(36 * mm, 26 * mm).on(self.body.top), 13 * mm, cut=True)


class Lid(Part):
    """Modelled as assembled, plate up and its lip hanging below; printed plate down."""

    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(35 * mm, 25 * mm, 3 * mm).on(self.plate.bottom)

    def checks(self):
        yield max_overhang()


class PlainLid(Lid):
    print_direction = None  # the project's direction: +z, so the plate's underside ring overhangs


class Case(Assembly):
    def build(self):
        self.tub = Tub()
        self.lid = Lid().at(0 * mm, 0 * mm, 15 * mm)


def overhangs(result, path):
    return [d for d in result.diagnostics if d.code == "potential-overhang" and d.path == path]
```

  and, in the same file:

```python
def test_resolution_own_then_ancestor_then_profile():
    case = Case().record()
    assert print_direction_of(case.lid, FDM).value == (0.0, 0.0, -1.0)
    assert print_direction_of(case.lid, FDM).origin == "own"
    assert print_direction_of(case.tub, FDM).value == (0.0, 0.0, 1.0)
    assert print_direction_of(case.tub, FDM).origin == "project"

    class Sideways(Assembly):
        print_direction = (0, 1, 0)

        def build(self):
            self.tub = Tub()

    side = Sideways().record()
    assert print_direction_of(side.tub, FDM).value == (0.0, 1.0, 0.0)
    assert print_direction_of(side.tub, FDM).origin == "sideways"


def test_a_bad_direction_is_bad_profile_at_its_class_line():
    class Bad(Part):
        print_direction = (0, 0, 0)

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    [e] = [d for d in build(Bad(), FDM).diagnostics if d.level == "error"]
    assert e.code == "bad-profile" and "print_direction must be three numbers, not all zero" in e.message


def test_the_lid_prints_its_own_way_and_the_tub_the_projects():
    result = build(Case(), FDM)
    assert not overhangs(result, "case.lid") and not overhangs(result, "case.tub")
    assert all(c.passed for c in result.checks), str(result)

    class PlainCase(Case):
        def build(self):
            self.tub = Tub()
            self.lid = PlainLid().at(0 * mm, 0 * mm, 15 * mm)

    plain = build(PlainCase(), FDM)
    assert overhangs(plain, "plain_case.lid")
    assert not all(c.passed for c in plain.checks)  # max_overhang() reads the project's +z for it


def test_the_teardrop_rule_reads_the_parts_direction():
    class Upright(Part):
        """A plate drilled through its top, printed on its side: the hole's axis lies across the print."""

        print_direction = (0, 1, 0)

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 6 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    from aicad.kernel.faces import faces_of, is_planar

    built = build(Upright(), FDM).built
    walls = [k.face for k, tags in built.body.table.faces.items() if any(t.feature is built.part.h for t in tags)]
    assert any(is_planar(f) for f in walls)  # a teardrop's flat sides; a round hole has none


def stl_points(path: Path) -> list[tuple[float, float, float]]:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


PROJECT = '''from aicad import Assembly, Box, Extrude, Part, Sketch, mm


class Tub(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(36 * mm, 26 * mm).on(self.body.top), 13 * mm, cut=True)


class Lid(Part):
    print_direction = (0, 0, -1)  # printed plate down

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(35 * mm, 25 * mm, 3 * mm).on(self.plate.bottom)


class Case(Assembly):
    def build(self):
        self.tub = Tub()
        self.lid = Lid().at(0 * mm, 0 * mm, 15 * mm)


__main_part__ = Case
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "case"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "case.py").write_text(PROJECT)
    monkeypatch.chdir(root)
    return root


def test_export_each_poses_the_lid_plate_down_and_the_tub_floor_down(project):
    assert main(["export", "parts/case.py", "--format", "stl", "--each"]) == 0
    lid = stl_points(project / "out" / "print" / "case.lid.stl")
    low = [p for p in lid if abs(p[2]) < 1e-4]
    assert min(p[2] for p in lid) == pytest.approx(0, abs=1e-4)
    assert max(p[0] for p in low) - min(p[0] for p in low) == pytest.approx(40, abs=1e-3)  # the plate, not the lip
    tub = stl_points(project / "out" / "print" / "case.tub.stl")
    low = [p for p in tub if abs(p[2]) < 1e-4]
    assert max(p[0] for p in low) - min(p[0] for p in low) == pytest.approx(40, abs=1e-3)


def test_render_print_draws_the_part_in_its_pose(project):
    assert main(["render", "parts/case.py", "--part", "case.lid", "--print", "--views", "front"]) == 0
    assert (project / "out" / "case.lid-print-front.png").is_file()
    assert main(["render", "parts/case.py", "--print"]) != 0  # it needs --part


def test_render_print_poses_the_body_as_export_does(project):
    from aicad.kernel.render import _print_bodies
    from aicad.project import build_file

    result = build_file("parts/case.py")
    [(_, body)] = _print_bodies(result, result.built.children["lid"])
    from aicad.kernel.faces import bounds

    b = bounds(body.shape)
    assert b[2] == pytest.approx(0, abs=1e-6) and b[5] == pytest.approx(5, abs=1e-6)


def test_the_effective_direction_is_in_the_cache_key():
    class Plate(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 4 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    class Down(Assembly):
        print_direction = (0, 0, -1)

        def build(self):
            self.p = Plate()

    class Up(Assembly):
        def build(self):
            self.p = Plate()

    down = dict(key_material(Down().record().p, Profile())["profile"])
    up = dict(key_material(Up().record().p, Profile())["profile"])
    assert down["print_direction"] == "(0.0, 0.0, -1.0)" and up["print_direction"] == "(0.0, 0.0, 1.0)"
    assert down["project_print_direction"] == up["project_print_direction"]
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_print_direction.py -q`. Expected: FAIL (`cannot import name 'print_direction_of'`).

- [ ] **Step 3: The attribute and its resolution.**
  - `core/graph.py`: `PART_ATTRIBUTES = frozenset({"process", "material", "print_direction"})` and `_WHY["print_direction"] = ("it is the part's print direction: set it as a class attribute, e.g. print_direction = (0, 0, -1)", "my_print_direction")`; the comment above says "string or tuple class attributes".
  - `core/part.py` `Part`: `print_direction: tuple | None = None  # L1: the build direction in the part's own axes, as [fdm] print_direction; None defers to the nearest ancestor, then the profile`.
  - `process.py` (`Resolved.value: object`):

```python
def _direction_ok(value: object) -> bool:
    return (isinstance(value, (tuple, list)) and len(value) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)
            and any(value))


def print_direction_of(part, profile) -> Resolved:
    """`part`'s effective print direction (L1 spec §7): its class's `print_direction`, else its nearest ancestor's,
    else the profile's `[fdm] print_direction`, as a tuple of three floats in the part's own axes. A value that is
    not three numbers, not all zero, is `bad-profile` at the class line that set it."""
    value, where = _declared(part, "print_direction")
    if where is None:
        return Resolved(tuple(float(c) for c in profile.print_direction), "project")
    if not _direction_ok(value):
        raise AicadError(f"print_direction must be three numbers, not all zero, in the part's own axes, like "
                         f"(0, 0, -1), got {_shown(value)}", path=where.path,
                         source=_setter_source(where, "print_direction"), code="bad-profile")
    return Resolved(tuple(float(c) for c in value), _origin(part, where))
```

    (`import math` and `AicadError` at the top if not there.) `check_parts` also calls `print_direction_of(root, profile)`, so a bad one stops the build before any geometry, as an unknown process does.
- [ ] **Step 4: The readers.**
  - `lint._overhang`: `direction = print_direction_of(part, profile).value` and `overhangs(shape, direction, ...)`.
  - `lint._across_layers`: `d = _unit(print_direction_of(node.part, profile).value)` (its message is unchanged).
  - `measure._max_overhang`: inside the loop, `overhangs(shape, print_direction_of(built.part, profile).value, ...)`.
  - `holes.hole_outline(f, resolved, teardrop, profile, direction=None)`: `direction = profile.print_direction if direction is None else direction` and `_toward(f, direction)`; `spec_holes` computes `direction = print_direction_of(feature.owner, profile).value` once and passes it.
  - `hole_checks._outline(a, holes, resolved, profile, direction)`; `measure_hole_check` computes `direction = print_direction_of(node.part, profile).value` beside `process` and passes it in all three calls.
  - `export.py`:

```python
def print_trsf(shape, direction) -> gp_Trsf:
    """The move `print_pose` makes (L1: `render --print` applies it to a tagged body): turn `direction` (in the
    part's own axes) to +z, then put the lowest point on z = 0 and centre the footprint on the origin."""
    n = math.sqrt(sum(float(c) ** 2 for c in direction))
    d = tuple(float(c) / n for c in direction)
    turn = gp_Trsf()
    if d[2] < -1 + 1e-12:  # straight down: half a turn about x
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi)
    elif d[2] < 1 - 1e-12:
        turn.SetRotation(gp_Quaternion(gp_Vec(*d), gp_Vec(0, 0, 1)))
    lo, hi = _box(BRepBuilderAPI_Transform(shape, turn, True).Shape())
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(-(lo.X() + hi.X()) / 2, -(lo.Y() + hi.Y()) / 2, -lo.Z()))
    return move.Multiplied(turn)


def print_pose(shape, direction):
    """`shape` (a part's body as modelled) turned so `direction` (its print direction, in its own axes) is +z, its
    lowest point on z = 0 and its footprint centred (M6a spec §5). A copy: the build's shape is never moved."""
    return BRepBuilderAPI_Transform(shape, print_trsf(shape, direction), True).Shape()
```

    and `_export_each`: `posed = print_pose(built.local_body.shape, print_direction_of(built.part, profile).value)`.
  - `cache._profile_dump`:

```python
    if part is not None and "print_direction" in names:  # L1: the part's own, an ancestor's or the project's
        out = [[name, _canonical(print_direction_of(part, profile).value) if name == "print_direction" else value]
               for name, value in out]
        out = sorted([*out, ["project_print_direction", _canonical(tuple(profile.print_direction))]])
```

    after the `process` substitution (with `print_direction_of` imported beside `process_of`, and a sentence in the docstring). A bad direction here raises; `_profile_dump` runs after `check_parts`, which refused it already.
- [ ] **Step 5: `render --print`.** In `kernel/render.py` (import `print_direction_of`, `Profile`, `ops.moved`, `export.print_trsf`):

```python
def _print_bodies(result, built: Built) -> list[tuple[Built, object]]:
    """`[(built, its own body in its print pose)]` (L1 `render --print`): moved as `export --each` poses it."""
    if built.local_body is None:
        raise AicadError(f"{built.part.path} has no body of its own to print", code="needs-body")
    from aicad.kernel.export import print_trsf
    from aicad.kernel.ops import moved
    from aicad.process import print_direction_of
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    direction = print_direction_of(built.part, profile).value
    return [(built, moved(built.local_body, print_trsf(built.local_body.shape, direction)))]
```

  `render(..., print_pose: bool = False)`: when `print_pose`, `part` is required (`AicadError("print_pose renders one part in its print pose: name it with part= (--part)", code=BAD_ARGS_CODE)`) and `highlight` is refused with it (`"print_pose renders the part alone; highlight a part as built instead"`); `bodies = _print_bodies(result, built) if print_pose else _bodies(built)` (:982). The docstring names it.
  - `actions._render` passes `print_pose=params["print_pose"]`; `ACTIONS["render"]` gains `"print_pose": BOOL`.
  - `replies.render_file(name, view, section, print_pose=False)`: `f"{name}-print-{view}.png"` when `print_pose` (no section with it is refused by nothing; a section of a posed part writes `<name>-print-<view>-section-...`).
  - `cli.py`: `cmd.add_argument("--print", dest="print_pose", action="store_true", help="render --part's own body in its print pose, as export --each writes it (its print_direction up, on z = 0), as <part>-print-<view>.png")`; `cmd_render` adds `extra["print_pose"] = True` when set and passes it to `render_file`.
  - `mcp_server.render(..., print_pose: Annotated[bool, Field(description="render part's own body in its print pose, as export each= writes it")] = False, ...)`, into its params.
- [ ] **Step 6: The spec.** §3.1: "*(L1)* A part class may also set `print_direction = (0, 0, -1)`: the nearest ancestor's applies first, then `[fdm] print_direction`; the print lints, `max_overhang()`, the teardrop rule, the hole checks and `export --each` read it." §6's `render` row: "`--print` (with `--part`) renders that part in its print pose".
- [ ] **Step 7: Run** `uv run pytest tests/layout/test_print_direction.py tests/kernel/test_m2d_lints.py tests/kernel/test_lint.py tests/kernel/test_lint_round_overhang.py tests/holes/test_kernel.py tests/holes/test_checks.py tests/holes/test_export_each.py tests/holes/test_cache_key.py tests/test_worker_actions.py tests/test_profile.py tests/test_process.py tests/core/test_part.py -q`. Expected: PASS. (`tests/core/test_part.py` holds the reserved-name tests; if they live elsewhere, `grep -rln "reserved-name" tests` lists them.)
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/core/graph.py src/aicad/core/part.py src/aicad/process.py src/aicad/kernel/lint.py \
  src/aicad/kernel/measure.py src/aicad/kernel/holes.py src/aicad/kernel/hole_checks.py src/aicad/kernel/export.py \
  src/aicad/cache.py src/aicad/kernel/render.py src/aicad/actions.py src/aicad/replies.py src/aicad/cli.py \
  src/aicad/mcp_server.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/layout/test_print_direction.py
git commit -m "L1 Task 8: a part's own print_direction for the lints, max_overhang, teardrops, hole checks, export --each; render --print

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: M2 hardware, and `allow(code, on=<a Cut>)`

**Files:**
- Modify:
  - `src/aicad/catalog/data.py`: the module docstring (:1-27); `M2` before `M2_5` (:32-35); `COUNTERBORE` (:78-79); `CLEARANCE` (:83-98); `M2_HEATSET` before `M2_5_HEATSET` (:100-108); `ITEMS` (:242-244).
  - `src/aicad/catalog/__init__.py`: the re-import list (:449-494) and `__all__` (:626-633).
  - `src/aicad/__init__.py`: `_LAZY`'s catalog names and `__all__`: `"M2"`, `"M2_HEATSET"`.
  - `src/aicad/kernel/lint.py`: `_face_sources` (:139-172) takes the cuts of the part's parent into its timeline.
  - `src/aicad/core/part.py`: `allow_covers` (:1555-1587), an allow on a child part covering the cuts into it; `allow`'s docstring (:1180-1198) names a `Cut`.
- Create: `tests/layout/test_catalog_allow.py`.
- Edit:
  - `tests/test_catalog.py:296-298, 306-307` (`test_lookup_finds_items_by_their_aliases`): the bolt lists start `[M2, M2_5, ...]` and the insert lists `[M2_HEATSET, M2_5_HEATSET, ...]`, because the catalog gains M2 (spec §8); `m2.5`/`M2_5` are unchanged (neither M2 item's names hold `m2.5` or `m2_5`).
  - `tests/holes/test_checks.py:39-42` (`test_a_thin_insert_boss_fails_naming_its_fix`): its exact message ends `..., or use M2_HEATSET` and its comment says why: `M2_HEATSET`'s 3.4mm printed hole leaves 0.9 + 2.1·(1 − 1.7/2.1) = 1.3mm, its own 1.3mm minimum, so the smaller-insert hint (M6a) now offers it in the 6mm boss.

**Interfaces:**
- *Consumes:* `Bolt`, `Insert`, `CLEARANCE`, `COUNTERBORE`, `_MH`, `_RUTHEX`'s URL; `core.boolean.cuts_of`, `Cut.target`.
- *Produces:* `M2`, `M2_HEATSET` (in `aicad`, `aicad.catalog`, `aicad.catalog.data`); `COUNTERBORE["M2"]`; `CLEARANCE["M2"]`; a cut's face diagnostics flagged with the cut's tag and sourced at its `Cut(...)` line.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_catalog_allow.py`:

```python
"""M2 hardware (L1 spec §8: ISO 4762 M2 and Ruthex's M2 heat-set insert, with sources) and `allow(code, on=<a Cut>)`,
which suppresses the diagnostics on the faces that cut made, a Tool's cut included (the probe's stuck point 7)."""
import inspect

import pytest

import aicad
from aicad import M2, M2_HEATSET, Assembly, Box, Cut, Part, Tool, build, hole, lookup, mm
from aicad.catalog import counterbore
from aicad.profile import Profile

FDM = Profile(process="fdm")


def test_m2_is_iso_4762_with_iso_273_clearances():
    assert (M2.d, M2.head_d, M2.head_h, M2.pitch) == (2 * mm, 3.8 * mm, 2.0 * mm, 0.4 * mm)
    assert (M2.nut_af, M2.nut_h, M2.head) == (4.0 * mm, 1.6 * mm, "socket")
    nominal = [hole.clearance(M2, fit).resolve("none", Profile()).segments[-1].d for fit in ("close", "normal", "loose")]
    assert nominal == pytest.approx([2.2, 2.4, 2.6])
    assert "ISO 4762" in M2.source and "ISO 273" in M2.source
    d, source = counterbore(M2)
    assert d == 4.4 * mm and "Machinery's Handbook" in source


def test_m2_heatset_is_ruthexs():
    assert (M2_HEATSET.bolt, M2_HEATSET.hole_d, M2_HEATSET.depth, M2_HEATSET.min_wall) == \
        (M2, 3.2 * mm, 4.0 * mm, 1.3 * mm)
    assert "Ruthex" in M2_HEATSET.source and "3djake" in M2_HEATSET.source
    spec = hole.insert(M2_HEATSET)
    assert spec.resolve("fdm", FDM).segments[-1].d == pytest.approx(3.4)  # + [fits] hole 0.2mm


def test_the_catalog_finds_them_and_aicad_exports_them():
    assert lookup("m2") == [M2, aicad.M2_5, M2_HEATSET, aicad.M2_5_HEATSET]
    assert lookup("M2_HEATSET") == [M2_HEATSET]
    assert {"M2", "M2_HEATSET"} <= set(aicad.__all__)


class Wall(Part):
    def build(self):
        self.body = Box(40 * mm, 4 * mm, 20 * mm)  # y -2..2, z 0..20


class Slot(Tool):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 4 * mm)  # through the wall: its top cuts a flat 10mm roof


def kit(allow_on):
    class Kit(Assembly):
        def build(self):
            self.wall = Wall()
            self.slot = Slot().at(0 * mm, 0 * mm, 8 * mm)
            self.usb = Cut(self.wall, by=self.slot)  # marker: the cut
            if allow_on is not None:
                self.allow("potential-overhang", on=allow_on(self), reason="a 10mm flat roof: a short bridge")

    return Kit


def roof(result):
    return [d for d in result.diagnostics if d.code == "potential-overhang" and d.path == "kit.wall"]


CUT_LINE = next(i for i, line in enumerate(inspect.getsource(inspect.getmodule(kit)).splitlines(), 1)
                if "# marker: the cut" in line)


def test_a_cut_faces_warning_is_flagged_by_the_cut_and_sourced_at_its_line():
    [d] = roof(build(kit(None)(), FDM))
    assert d.suppressed_reason is None
    assert d.source.endswith(f":{CUT_LINE}")


@pytest.mark.parametrize("allow_on", [lambda s: s.usb, lambda s: s.usb.cut_by("slot"), lambda s: s.usb.faces,
                                      lambda s: s.wall])
def test_an_allow_on_the_cut_suppresses_it(allow_on):
    result = build(kit(allow_on)(), FDM)
    [d] = roof(result)
    assert d.suppressed_reason == "a 10mm flat roof: a short bridge"
    assert not [x for x in result.diagnostics if x.code == "unused-allow"]
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_catalog_allow.py -q`. Expected: FAIL (`cannot import name 'M2'`).

- [ ] **Step 3: The catalog.** In `src/aicad/catalog/data.py`, before `M2_5`:

```python
# M2 (L1 spec §8): ISO 4762 M2, head 3.8mm across (dk max) and 2.0mm high (k = d), its ISO 4032 nut 4.0mm across
# flats and 1.6mm high, coarse pitch 0.4mm (ISO 261); from the M6a research notes
# (docs/superpowers/research/research_notes/Hole features in CAD/standards_and_printing.md).
_M2 = ("ISO 4762 M2 socket head: dk 3.8mm, k 2.0mm (Machinery's Handbook's head height, AmesWeb: "
       "https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx); ISO 273 clearances 2.2/2.4/2.6mm "
       "(Optimas: https://optimas.com/technical-resources/tapping-sizes/)")
M2 = Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2.0 * mm, nut_af=4.0 * mm, nut_h=1.6 * mm, pitch=0.4 * mm,
          source=_M2)
```

  `COUNTERBORE` gains `"M2": (4.4 * mm, _MH)` (Machinery's Handbook's M2 row in the same notes); `CLEARANCE` gains `"M2": {"close": 2.2 * mm, "normal": 2.4 * mm, "loose": 2.6 * mm},` first; before `M2_5_HEATSET`:

```python
M2_HEATSET = Insert(name="M2_HEATSET", bolt=M2, hole_d=3.2 * mm, depth=4.0 * mm, min_wall=1.3 * mm,
                    source="Ruthex standard M2 insert (3DJake's listing): hole 3.2mm, 4.0mm long, wall 1.3mm: "
                           "https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten")
```

  `ITEMS = [M2, M2_5, M3, ..., M2_HEATSET, M2_5_HEATSET, M3_HEATSET, ...]`. The docstring's "Bolts:" line adds "M2 (L1)". `catalog/__init__.py` imports and exports both; `aicad/__init__.py` adds them to the catalog's `_LAZY` names and to `__all__`.
- [ ] **Step 4: The cut in the part's timeline.** `kernel/lint.py` `_face_sources`:

```python
    from aicad.core.boolean import cuts_of

    table = built.local_body.table.faces
    # L1: the cuts of the part's parent made faces of this body too, after its own features (`allow(on=<a Cut>)`)
    timeline = [*built.part.features, *cuts_of(built.part)]
    order = {id(f): i for i, f in enumerate(timeline)}
```

  (the docstring: "...the feature, among every tag on `faces`, that comes latest in the part's timeline, its parent's cuts into it last".)
- [ ] **Step 5: An allow on a child covers its cuts.** `core/part.py` `allow_covers`, in the `isinstance(on, Part)` branch, before the walk:

```python
        target = getattr(getattr(flag, "feature", None), "target", None) if isinstance(flag, Tag) else None
        if isinstance(target, Part):  # L1: a cut's face is its target's, so an allow on the target covers it
            owner = target
            while owner is not None and owner is not on:
                owner = owner._owner
            if owner is on:
                return True
```

  (`Tag` is imported in that branch already; only a `Cut` has a part `target`.) `allow`'s docstring: "`on` ... or a `Cut` of this assembly (`self.usb`, `self.usb.cut_by("plug")`): the faces that cut made in its target (L1)".
- [ ] **Step 6: The two existing tests** (Files, above).
- [ ] **Step 7: Run** `uv run pytest tests/layout/test_catalog_allow.py tests/test_catalog.py tests/holes/test_catalog.py tests/holes/test_checks.py tests/holes/test_discovery.py tests/core/test_m2d_allow.py tests/test_m2d_friction.py tests/kernel/test_m2d_final_review_geometry.py tests/kernel/test_m2d_lints.py tests/test_build.py tests/test_cli.py -q`. Expected: PASS.
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/catalog/data.py src/aicad/catalog/__init__.py src/aicad/__init__.py src/aicad/kernel/lint.py \
  src/aicad/core/part.py tests/layout/test_catalog_allow.py tests/test_catalog.py tests/holes/test_checks.py
git commit -m "L1 Task 9: M2 and M2_HEATSET in the catalog; allow(code, on=<a Cut>) covers the faces the cut made

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Discovery: `aicad help layout`, the skills, the guide, `examples/enclosure` and the README

**Files:**
- Create: `src/aicad/layout_help.py` (pure), `tests/layout/test_discovery.py`.
- Modify:
  - `src/aicad/cli.py`: the usage text (:17-20), `cmd_help` (:452-462), the `help` parser (:657-661).
  - `src/aicad/mcp_server.py`: the import (:110), `LAYOUT_URI` beside `HOLES_URI` (:692), its registration after `HOLES_URI`'s (:817-819), `INSTRUCTIONS` (:134-148), the module docstring (:55-60).
  - `src/aicad/skills/housing-electronics/SKILL.md`: Steps; a Check item's wording.
  - `src/aicad/skills/housing-electronics/example/parts/sensor_box.py`: imports (:32-34), `Case.build` (:108-111), `SensorBox.build` (:155-172).
  - `src/aicad/skills/designing-for-fdm/SKILL.md` (:34, :50-54, :95) and `resources/decisions.md` (:161-163).
  - `src/aicad/guides/fdm-enclosures.md` (:110-114, the import :191-192, :257, :310-314).
  - `examples/enclosure/parts/enclosure.py` (imports :38-41, `Case.build` :88, `Enclosure.build` :169-178, the docstring).
  - `README.md`: a `## Layout` section after `## Holes` (before :462's generated features), the CLI block (:622-623), the MCP resources sentence (:659).
  - Main spec §6 (the `help` row; the MCP resources).

**Interfaces:**
- *Consumes:* everything Tasks 1-9 produce.
- *Produces:* `layout_text() -> str` (no trailing newline); `aicad help layout`; MCP resource `LAYOUT_URI = "aicad://reference/layout"`.

- [ ] **Step 1: Write the failing tests** in `tests/layout/test_discovery.py`:

```python
"""`aicad help layout` (L1 spec §9): Stack, xyz, the measure reductions, gap() to a plane and a part's own print
direction, one text for the CLI and the MCP resource; every snippet in it is in a worked part file this test
builds with every check passing."""
from pathlib import Path

import anyio
import pytest

from aicad.cli import main
from aicad.layout_help import layout_text
from aicad.project import build_file

SNIPPETS = (
    'LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)',
    'yield LEVELS.check("board", self.board)',
    'offset=xyz(y=0 * mm, z=LEVELS.top("board") + 1.6 * mm)',
    'Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)])',
    'yield gap(self.tray.seat, self.board.top, at_least=1.5 * mm)',
    'print_direction = (0, 0, -1)',
)
MEASURE = 'aicad measure parts/kit.py "kit.tray.pocket.area"'

WORKED = '''"""A tray for a 40 x 30mm board: its heights from one Stack, its openings placed in its own axes, and a lid that
prints plate down."""
from aicad import M3, Assembly, Box, Datum, Extrude, Holes, Part, Sketch, Stack, gap, hole, joint, mm, no_interference, xyz

LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)


class Board(Part):
    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(40 * mm, 30 * mm, LEVELS.thickness("board"))
        self.port("underside", self.board.bottom)
        self.port("top", self.board.top)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 40 * mm, LEVELS.height)
        self.pocket = Extrude(Sketch.rect(46 * mm, 36 * mm).on(self.body.top),
                              LEVELS.height - LEVELS.thickness("floor"), cut=True)
        self.usb = Extrude(Sketch.circle(1.5 * mm).on(
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + 1.6 * mm)), 3 * mm, cut=True)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)]).through(
            self.body.bottom)
        self.seat = Datum.offset(self.origin, LEVELS.bottom("board"))
        self.port("seat", self.seat)
        self.port("rim", self.body.top)


class Lid(Part):
    print_direction = (0, 0, -1)  # printed plate down, as it is modelled upside up

    def build(self):
        self.plate = Box(50 * mm, 40 * mm, 2 * mm)
        self.lip = Box(45.4 * mm, 35.4 * mm, 2 * mm).on(self.plate.bottom)
        self.port("seat", self.plate.bottom)


class Kit(Assembly):
    def build(self):
        self.tray = Tray()
        self.board = Board()
        self.lid = Lid()
        joint(self.tray.seat, self.board.underside)
        joint(self.tray.rim, self.lid.seat)

    def checks(self):
        yield LEVELS.check("board", self.board)
        yield gap(self.tray.seat, self.board.top, at_least=1.5 * mm)
        yield no_interference(self.lid, self.tray)


__main_part__ = Kit
'''


def test_help_layout_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "layout"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == layout_text()
    pytest.importorskip("mcp")
    from aicad.mcp_server import INSTRUCTIONS, LAYOUT_URI, create_server

    assert LAYOUT_URI == "aicad://reference/layout" and LAYOUT_URI in INSTRUCTIONS
    served = anyio.run(create_server().read_resource, LAYOUT_URI)
    assert layout_text() in str(served)


def test_help_layout_covers_what_the_spec_names():
    text = layout_text()
    for word in ("Stack", "levels.check", "explain()", "with_", "between", "xyz", "0.01mm", "bad-stack", "bad-point",
                 "as its", "split", ".axis", ".bbox_center", ".center", "gap(", "plane", "print_direction",
                 "render", "--print", "mm2", "sqrt", "hypot", "--checks"):
        assert word in text, word
    assert not text.endswith("\n")


def test_every_snippet_is_in_the_text_and_in_the_worked_file():
    text = layout_text()
    for snippet in (*SNIPPETS, MEASURE):
        assert snippet in text, snippet
    for snippet in SNIPPETS:
        assert snippet in WORKED, snippet


@pytest.fixture(scope="module")
def worked(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("layout")
    (root / "parts").mkdir()
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "kit.py").write_text(WORKED)
    return root


def test_the_worked_file_builds_with_every_check_passing(worked):
    result = build_file("parts/kit.py", root=worked)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert [c.name for c in result.checks] == ["stack(board, board)", "gap(tray.seat, board.top)",
                                               "no_interference(lid, tray)"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], str(result)


def test_the_measure_line_reduces_the_pocket(worked, capsys, monkeypatch):
    monkeypatch.chdir(worked)
    assert main(["measure", "parts/kit.py", "kit.tray.pocket.area"], supervise=False) == 0  # MEASURE, as argv
    out = capsys.readouterr().out
    assert out.startswith("kit.tray.pocket.area = ") and "(as its " in out
```

- [ ] **Step 2: Run** `uv run pytest tests/layout/test_discovery.py -q`. Expected: FAIL (`No module named 'aicad.layout_help'`).

- [ ] **Step 3: `src/aicad/layout_help.py`:**

```python
"""`aicad help layout` (L1 spec §9): stating a layout once and reading it everywhere, the text the CLI prints and the
MCP resource `aicad://reference/layout` serves. Every snippet in it is built by `tests/layout/test_discovery.py`.
Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad layout: state a relation once and read it everywhere (from aicad import Stack, xyz, sqrt, hypot, mm2)",
    "",
    "Named levels: a Stack is a value of sums, done once; nothing is solved",
    "  LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)  bottom to top along +z "
    "(Stack(start=0*mm, axis=\"z\", **layers); axis \"x\" or \"y\" lays out a row across a footprint)",
    "  LEVELS.bottom(\"board\"), LEVELS.top(\"board\"), LEVELS[\"board\"]  lengths in the frame of the part that "
    "holds them: 7mm, 8.6mm, (7mm, 8.6mm); LEVELS.height 16.6mm (the sum); LEVELS.between(\"standoff\", \"board\") "
    "from standoff's bottom to board's top",
    "  LEVELS.with_(headroom=10*mm) is a new stack; print(LEVELS.explain()) prints each layer's thickness, bottom "
    "and top",
    "  yield LEVELS.check(\"board\", self.board)  in checks(): the direct child, as placed, spans exactly that level "
    "along the axis (tol=0.01*mm); a failure names both ends (board spans z 7..8.8mm, its level is 7..8.6mm: 0.2mm "
    "proud of its top)",
    "  an unknown layer, a negative thickness or a bad axis is bad-stack",
    "",
    "Points in the part's own axes: xyz, wherever a face offset (u, v) is taken",
    "  Sketch.circle(1.5 * mm).on(self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top(\"board\") + 1.6 * mm))  a "
    "feature's or sketch's .on(), and a child part's .on() (in the assembly's axes)",
    "  Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)])  holes at points of "
    "the part, on one face (a pattern of faces takes (u, v))",
    "  the point is projected onto the face along its normal: leave out only the coordinate along the normal (z on a "
    "top face); an in-plane one left out, or a point more than 0.01mm off the plane, is bad-point",
    "  aicad inspect FILE PATH shows the (u, v) each xyz resolved to; Sketch.polygon refuses clockwise points and "
    "prints them reversed, ready to paste",
    "",
    "Measures and checks take what you name",
    "  aicad measure parts/kit.py \"kit.tray.pocket.area\"  a feature or a pattern instance measures as its faces in "
    "measure, distance(), bbox(), area() and .center; the reply says what it reduced to (as its 5 faces); .count "
    "of a feature stays refused",
    "  a face split by later cuts measures as its pieces in gap(), distance() and measure; joint() and .on() need "
    "one face (a datum seat)",
    "  .diameter and .radius of a D-bore read its arcs (and 1 flat face); .axis is a cylinder's point and direction; "
    ".center is the centroid of the faces as cut (a hole shifts it), .bbox_center the middle of their box",
    "  yield gap(self.tray.seat, self.board.top, at_least=1.5 * mm)  a datum or frame port is its infinite plane: "
    "the distance from the other end's nearest point, along its normal; two parallel planes, their separation",
    "  a failing gap names the nearest points and the face each lies on; a failing no_interference the overlap's "
    "box, centre and bounding faces (in the checking part's frame; render --highlight diagnostics shows them); a "
    "failed fillet or chamfer its failing edges and the size that works on all of them",
    "  areas and volumes: (3*mm) * (4*mm) == 12*mm2, (2*mm) ** 3 == 8*mm3, sqrt(9*mm2) == 3*mm, hypot(30*mm, 40*mm) "
    "== 50*mm",
    "",
    "Each part prints its own way up",
    "  print_direction = (0, 0, -1)  a class attribute, as process is: the nearest ancestor's applies, then [fdm] "
    "print_direction; model each part as assembled",
    "  the print lints, max_overhang(), teardrops, the hole checks and export --each read it; aicad render FILE "
    "--part kit.lid --print draws the part in its print pose",
    "",
    "The build's text: the first line counts (ok — 18 checks passed, 1 warning); each failure follows in full, then "
    "the warnings; --checks (MCP checks=\"all\") lists the passing checks too",
)


def layout_text() -> str:
    """The text of `aicad help layout` and of `aicad://reference/layout` (no trailing newline)."""
    return "\n".join(_LINES)
```

- [ ] **Step 4: Wire it.** `cli.py`: the usage line reads `aicad help    features|frames|lints|gears|holes|layout`; `cmd_help` imports `from aicad.layout_help import layout_text` and adds `"layout": layout_text`; the parser's choices gain `"layout"` and its help `"'layout' Stack, xyz, what measures and checks take, and a part's print direction"`. `mcp_server.py`: `from aicad.layout_help import layout_text`; `LAYOUT_URI = "aicad://reference/layout"  # aicad help layout (L1)`; `server.resource(LAYOUT_URI, name="layout", mime_type="text/plain", description="layout without hand arithmetic: Stack, xyz, what measures and checks take, a part's print direction (the text of aicad help layout)")(layout_text)`; `INSTRUCTIONS` gains "For heights, offsets and measures, aicad://reference/layout: Stack, xyz, measuring a feature, gap() to a datum."; the module docstring lists it.
- [ ] **Step 5: Run** `uv run pytest tests/layout/test_discovery.py -q`. Expected: PASS. If the worked file has a warning or a failing check, fix the worked file (and the same text in `SNIPPETS` and `_LINES`), never the check.
- [ ] **Step 6: The skills.**
  - `housing-electronics/SKILL.md`: the step that sizes the case (where the standoff height and headroom are chosen) gains: "Stack the heights once: `levels = Stack(floor=wall, standoff=7*mm, board=1.6*mm, headroom=12.4*mm)`; the case is `levels.height` tall and the socket's centre `levels.top("board") + 1.63*mm`; `yield levels.check(...)` keeps a child on its level. Place an opening by where it is in the case, `.on(inner, offset=xyz(x=0*mm, z=socket_at))`, not by converting to the face's (u, v) (`aicad help layout`)." The `connector-flush` Check item keeps its wording.
  - `housing-electronics/example/parts/sensor_box.py`: import `Stack` and `xyz`; `Case.build`'s recess `at = xyz(x=0 * mm, z=self.socket_at)  # on the inner back face, in the case's axes`, dropping the "n -y, u +x, v +z, its centre halfway up the cavity" comment's conversion; the vents `offset=xyz(x=0 * mm, z=15 * mm)`; `SensorBox.build`: `levels = Stack(floor=self.wall, standoff=self.standoff, board=self.pcb.thickness, headroom=self.headroom)` replaces `board_top = ...`, `height=levels.height` and `socket_at=levels.top("board") + 1.63 * mm`. Every number is the same as before (`tests/test_m2d_examples.py:236-256` pins the mouth at 1.2mm).
  - `designing-for-fdm/SKILL.md`: the table row (:34) ends `` `print_direction = (0, 0, -1)` on its class; or `allow(..., on=self.bore)` ``; Step 2 (:50-54): "**Model it as used, and say how it prints.** A part prints `[fdm] print_direction` up (`[0, 0, 1]` by default; `[0, 1, 0]` on its side), unless its class says its own: `print_direction = (0, 0, -1)` for a lid printed plate down. Model every part as assembled; the lints, `max_overhang()`, teardrops and `export --each` read each part's own direction, and `aicad render FILE --part P --print` shows it." Known limits (:95): "No bridge-length rule yet (M3a): see Step 3." (`tests/test_skills.py:271`'s `"print_direction" in text and "M3a" in text` holds.)
  - `designing-for-fdm/resources/decisions.md:161-163`: "`print_direction` on a part's class (`(0, 0, -1)`, a lid printed plate down) overrides the project's for that part and its children (L1)."
- [ ] **Step 7: The guide**, `src/aicad/guides/fdm-enclosures.md`, which must stay under 400 lines (398 today; this step adds none):
  - :110-114 becomes four lines: "- **Model each part as assembled, and say how it prints.** The project's `[fdm] print_direction` is every part's build direction unless a part's class sets its own (`print_direction = (0, 0, -1)`: the lid, plate down); the lints, `export --each` and `render --print` read it."
  - the import (:191-192) gains `Stack` and `xyz` (wrapping onto the existing second line);
  - :257 `socket = xyz(y=0 * mm, z=self.socket_at)  # on the left face, in the case's own axes`;
  - :310 `levels = Stack(floor=self.wall, standoff=self.standoff, board=self.pcb.thickness, headroom=self.headroom)`, :311 `height=levels.height`, :314 `socket_at=levels.top("board") + 1.6 * mm)  # the socket's centre, 1.6mm above the board`.
  - Check: `wc -l src/aicad/guides/fdm-enclosures.md` prints 398 or fewer.
- [ ] **Step 8: `examples/enclosure/parts/enclosure.py`:** import `Stack` and `xyz`; `Case.build`'s recess `at = xyz(y=0 * mm, z=self.socket_at)  # on the inner left face, in the case's axes` (replacing :88 and its comment's conversion); `Enclosure.build`: `levels = Stack(floor=self.wall, standoff=self.standoff, board=self.pcb.thickness, headroom=self.headroom)` replaces `board_top = ...`, `height=levels.height`, `socket_at=levels.top("board") + self.pcb.socket_h / 2`; the module docstring gains: "Its heights are one `Stack` (floor, standoff, board, headroom), and the socket's recess is placed at a point of the case (`xyz`), not converted to the wall's (u, v)." Every number is the same as before (`tests/holes/test_example.py`, `tests/test_m2d_examples.py:149-166, 236-245` pin them).
- [ ] **Step 9: The README.** After the `## Holes` section (before `<!-- features:start -->`):

````markdown
## Layout

State a relation once and read it everywhere (`aicad help layout`). A `Stack` names the levels along an axis and sums them once: `LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)` gives `LEVELS.top("board")` (8.6mm), `LEVELS.height` (16.6mm) and `LEVELS.explain()`, and `yield LEVELS.check("board", self.board)` fails when the board leaves its level, naming both ends. `xyz(x=, y=, z=)` places a feature or a hole at a point of the part wherever a face offset is taken. Measures and checks take what you name: a feature measures as its faces, a split face as its pieces, a D-bore's diameter as its arcs; `gap()` takes a datum port as its plane; failures name where (an overlap's box, a gap's nearest faces, a chamfer's failing edges and the size that works). A part's class can set its own `print_direction`.

```python
"""A tray whose heights come from one Stack, its USB opening placed in its own axes."""
from aicad import Box, Extrude, Part, Sketch, Stack, mm, xyz

LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 40 * mm, LEVELS.height)
        self.pocket = Extrude(Sketch.rect(46 * mm, 36 * mm).on(self.body.top),
                              LEVELS.height - LEVELS.thickness("floor"), cut=True)
        self.usb = Extrude(Sketch.circle(1.5 * mm).on(
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + 1.6 * mm)), 3 * mm, cut=True)


__main_part__ = Tray
```
````

  The CLI block gains `uv run aicad help    layout                             # Stack, xyz, what measures take, print direction`; the MCP resources sentence names `aicad://reference/layout` (`aicad help layout`); `examples/enclosure`'s line under "## The examples" gains "its heights one `Stack`".
- [ ] **Step 10: The spec.** Main spec §6: the `help` row's topics gain `layout`, and the MCP resources list `aicad://reference/layout`.
- [ ] **Step 11: Run** `uv run pytest tests/layout/test_discovery.py tests/test_skills.py tests/test_m2d_examples.py tests/holes/test_example.py tests/test_guides.py tests/test_m2c_examples.py tests/test_m2d_rerun.py tests/test_m2d_skill_numbers.py tests/test_determinism.py tests/test_reference.py tests/test_mcp_guides.py tests/test_mcp_skills.py tests/holes/test_discovery.py -q`. Expected: PASS. Render the example once (`uv run aicad render parts/enclosure.py --root examples/enclosure --views iso,front`) and look: the recess where it was, the case as tall as before.
- [ ] **Step 12: Commit:**

```bash
git add src/aicad/layout_help.py src/aicad/cli.py src/aicad/mcp_server.py src/aicad/skills/ \
  src/aicad/guides/fdm-enclosures.md examples/enclosure/ README.md docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/layout/test_discovery.py
git commit -m "L1 Task 10: aicad help layout; the skills, the guide, examples/enclosure and the README state heights as a Stack and points as xyz

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 11: The after-probe, the comparison and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/l1-probe-after/BRIEF.md`, `docs/superpowers/practice/l1-probe-after/project/` (the session's work), `docs/superpowers/practice/l1-probe-after/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the L1 spec (`docs/superpowers/specs/2026-10-08-aicad-l1-layout-measure-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (an **L1** row after the M6a row at :916; and the M2f/M3a rows' scope, where the spec moved the carry-overs from), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (an L1 row after M6a's at :1251; "**Milestone L1: done**" and "**Milestone L1 carry-overs:**" after M6a's carry-overs at :1513-1520).

- [ ] **Step 1: The brief.** Write `BRIEF.md`: the first probe's brief (`docs/superpowers/practice/l1-probe/BRIEF.md`) word for word, with its working directory changed to `docs/superpowers/practice/l1-probe-after/project/`. Create `project/project.toml` as the first probe started (`[project]` with `process = "fdm"` and `material = "petg"`, nothing else: the probe wrote its own `[fdm]` and `[fits]`), and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (model sonnet, as the first probe), with only the brief and the checkout at the L1 head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it, as the first probe's was saved). Keep its tool-call count, its commands and its build times for the report. If it ends without a case that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's 16 stuck points (`docs/superpowers/practice/l1-probe/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands);
  - the new stuck points;
  - spec §12 criterion 4, item by item: the tool calls against about 95; any hand-written stack class or hand sum of heights in its code; any hand (u, v) conversion (a comment like "u = -y", an offset computed from a face's centre); any failure whose location it worked out by arithmetic (its transcript: a failed check or feature error it then located by hand); the number of stuck points against 16;
  - build times, cold and warm, against 11.4s and 1.0s.

  No scoring.
- [ ] **Step 4: Close.**
  - The L1 spec: `**Status:** done (<date>, branch l1)` and an `## Outcome` section: each §12 criterion with its test or evidence (the table below), the after-probe's result, and the carry-overs (what the probe and the review left).
  - The roadmap: after the M6a row, `| **L1** Layout and measuring | **done (<date>).** Shipped: ... | the **handheld case** re-run with fewer calls and no hand sums | M6a | S | new (2026-10-08) |`, its scope cell naming what L1 shipped (`Stack` and `levels.check`, `xyz`, areas and volumes, measures that reduce, gap() to a plane, failures that say where, quiet check reports, per-part `print_direction`, M2, `allow(on=<a Cut>)`, `aicad help layout`) and what stays out (spec §11). The M2f and M3a rows lose the carry-overs L1 took (spec header: measuring D faces, check-report length, a per-part print flip, `measure` refusing features, chamfer failures that name no edge).
  - Main spec §10: a row after M6a's, `` | **L1 Layout and measuring** | `docs/superpowers/specs/2026-10-08-aicad-l1-layout-measure-design.md`: `Stack` (named levels, `levels.check`), `xyz` part-frame points, areas, volumes, `sqrt`, `hypot`, measures that reduce features, instances, split faces and D-bores, `.axis`, `.bbox_center`, `gap()` to a datum plane, failures that name where (gaps, overlaps, fillets and chamfers), quiet check reports (`--checks`), a part's own `print_direction` and `render --print`, M2 hardware, `allow(on=<a Cut>)`, `aicad help layout` | an agent states a layout once and reads it everywhere, and every failure says where. **Done** (<date>; "Milestone L1: done", below) | ``; a "**Milestone L1: done**" paragraph after M6a's carry-overs, in M6a's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone L1 carry-overs:**".
- [ ] **Step 5: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes); expect all to pass. Sweep any stray python processes of your own afterwards (`pgrep -fl python`).
- [ ] **Step 6: Commit:**

```bash
git add docs/superpowers/practice/l1-probe-after/ docs/superpowers/specs/2026-10-08-aicad-l1-layout-measure-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "L1 close: the probe after (report against the first probe), spec outcome, roadmap and Milestone L1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

## Success criteria → their tests or evidence

| Spec §12 | Where |
|---|---|
| 1. Unit tests pin the units rules, `Stack` (the probe's levels give 27.2mm; `levels.check` passes and fails with both ends named), the `xyz` projection on top, side and turned faces, and the D-bore `.diameter` | Task 2 `tests/layout/test_units.py`; Task 3 `tests/layout/test_stack.py` (27.2, board 19.4..21.0, holder 2.4..17.4, the both-ends message); Task 4 `tests/layout/test_xyz.py` (top, side, turned); Task 5 `tests/layout/test_measure_reduce.py` (6.0mm and "and 1 flat face") |
| 2a. A split-face port works in `gap()` | Task 5 `test_a_split_face_measures_as_its_pieces_and_its_port_works_in_gap` |
| 2b. A feature, an instance and a datum all measure | Task 5 `test_a_feature_measures_as_its_faces`, `test_an_instance_and_a_datum_measure` |
| 2c. An overlapping pair names its overlap box within 0.01mm of the true one | Task 6 `test_an_overlap_names_its_box_centre_and_faces_in_the_checking_parts_frame` (`abs=0.01`, in a placed checking part too) |
| 2d. The probe's failing rim chamfer names its edges and the size that works | Task 7 `test_the_probes_rim_chamfer_names_its_failing_edges_and_the_size_that_works` (and the size rebuilt) |
| 2e. A lid with its own `print_direction` gets the right lints and `--each` pose while its base doesn't | Task 8 `test_the_lid_prints_its_own_way_and_the_tub_the_projects`, `test_export_each_poses_the_lid_plate_down_and_the_tub_floor_down` |
| 3. A passing build prints one checks line | Task 1 `test_a_passing_build_is_one_line`, `test_the_cli_build_and_test_take_checks` |
| 4. The after-probe | Task 11 `l1-probe-after/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1 units (area, volume, area / length, whole powers to 3, `sqrt`, `hypot`, exported; length⁴ refused naming the computation; the old refusal gone; angles unchanged): Task 2.
  - §2 `Stack` (the value, lookups in the holder's frame, unknown names listed, `with_`, `between`, `explain`, `levels.check` naming both ends): Task 3.
  - §3 `xyz` (projection along the normal, the omission rule naming the face's axes, the 0.01mm off-plane refusal, inspect shows (u, v); `Holes(at=)`, `.on(face, offset=)`, a sketch's placement; the polygon refusal reversed): Task 4.
  - §4 measures and checks: features and instances as their faces with the note, split faces in gap/distance/measure and the `reference-cardinality` tail, D-bore diameter with the flat noted, `.axis`, `.center` documented and `.bbox_center`: Task 5; `gap()` to a frame or datum (infinite plane; two parallel frames), nearest points and faces in `distance()` (Task 5) and a failing `gap()` (Task 6), `no_interference`'s overlap volume, box, centre and bounding faces, `render --highlight`: Task 6.
  - §5 fillets and chamfers (failing edges with midpoints, lengths and face roles; bisection ≤ 8 tries; 64-operation cap and its message; only on failure): Task 7.
  - §6 quiet reports (the counts line, failures in full, warnings, `--checks`/`checks="all"`; JSON and exit codes unchanged): Task 1.
  - §7 per-part `print_direction` (class attribute, nearest ancestor, then profile; the lints, `max_overhang()`, teardrops, hole checks, `--each`; the cache key; `render --print`): Task 8.
  - §8 M2 and `M2_HEATSET` with sources; `allow(code, on=<a Cut>)`: Task 9.
  - §9 discovery (`aicad help layout` with a built snippet; housing-electronics, the fdm-enclosures guide, `examples/enclosure`, the README): Task 10.
  - §10 codes: `bad-stack` (Task 3), `bad-point` (Task 4); changed messages: `unit-mismatch` (Task 2), `reference-cardinality` (Task 5), `feature-failed` (Task 7).
  - §11 out of scope: nothing here sizes a box from its contents, solves placements, models doors, latches or cutout specs, edge-supported boards, non-length `compare -o`, or touches `card-available`.
  - §12: the table above.
- **Placeholders.** Code, messages, signatures and test values are given in full. What only a run can tell is named as such, with the rule for it: the after-probe (Task 11); the worked snippet's and the examples' numbers if a check disagrees (fix the snippet, never the check: Task 10 Step 5); a `tests/test_m2c_examples.py:358` project with rows (Task 1 Step 7 says what to do).
- **Type consistency.** These names are the same in every task: `format_result(..., passed=)`, `test_text(out, checks=)`, `build_status`, `run_tests(..., checks=)`, `mm2`, `sqrt`, `hypot`, `Stack` (`names`, `start`, `axis`, `thickness`, `bottom`, `top`, `height`, `between`, `with_`, `explain`, `check`), `StackError`, `StackCheck` (`stack`, `layer`, `part`, `tol`), `_in_frame_of`, `xyz`, `PartPoint` (`coords`, `source`), `PointError`, `PATTERN`, `Placement.point`, `uv_of`, `hole_offsets`, `POINT_TOL`, `resolved_points`, `LocalBody.points`, `Built.points`, `BARE_REF_PROPERTIES`, `SOFT_PROPERTIES`, the reply's `note`, `plane_distance`, `frame_separation`, `FramesMeet`, `CheckResult.marks`, `_local_text`, `_overlap`, `EdgeInfo`, `EdgeReport` (`failing`, `together`, `untried`, `works`, `smallest_failed`, `leave_out`, `ops`, `capped`, `text`), `edge_report`, `MAX_OPS`, `MAX_TRIES`, `GRID`, `KernelOpError.edges`/`with_edges`, `trial=`, `print_direction_of`, `print_trsf`, `print_pose`, `_print_bodies`, `render(..., print_pose=)`, `M2`, `M2_HEATSET`, `layout_text`, `LAYOUT_URI`, `bad-stack`, `bad-point`.
