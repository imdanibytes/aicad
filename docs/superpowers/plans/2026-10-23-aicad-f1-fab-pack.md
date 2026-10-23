# F1: The fab pack, the router's finish line — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aicad export FILE --format fab` writes everything a builder needs from the model alone, and every fact in it is aicad's. That covers:
- a BOM with every made part, bought part, fastener (each with a stock length) and length of stock;
- one file per made part in its shop frame;
- an XCAF assembly STEP with its tree, names and instancing;
- hole tables a shop reads like a drawing;
- a cut list;
- a verified, numbered build order.

`examples/router` and `examples/plotter` write their whole packs. A fresh agent given the baseline probe's brief writes nothing by hand.

**Architecture:**
- **What the pack reads.** It is an export format, routed like `cables` (`kernel/export.py` → `kernel/fab_export.py`). It reads the checked build: the connection graph's screws, the hole features, the specs, the declarations and the B-rep only for `unlisted-hole`. It writes through pure writers.
- **The pure package `aicad.fab`.** `declare` has `Buy`, `StepNote` and `BuildOrder`; `bom`, `tables`, `canon`, `gaps` and `help` sit beside it.
- **The kernel readers:**
  - `fab_screws`: graph screws with lengths by rule C, the clip mount holes and the parts' own screws;
  - `shop_frame`;
  - `xcaf`: the XCAF writer and its read-back;
  - `fab_holes`;
  - `fab_cuts`;
  - `build_order`: greedy disassembly over `kernel.states`.
- **`build_order` is a deferred declaration.** `aicad build` records it and does not run it. The pack runs it, as does `aicad build --only build_order`. Its result is kept in the check cache, keyed on its subtree.
- **`states` gains two things:** a guided way out, and a sweep run until clear of the guide's end. `reach`'s states share both.

**Tech Stack:**
- Python 3.14 and build123d 0.13 / OCP 8.0.1, in the kernel only. The OCP classes used:
  - `STEPCAFControl_Writer`/`Reader`, `TDocStd_Document`, `XCAFDoc_DocumentTool`, `XCAFDoc_ShapeTool`, `XCAFDoc_ColorTool`, `TDataStd_Name`;
  - `Quantity_Color` with `Quantity_TOC_sRGB`;
  - the existing `BRepAlgoAPI_Common` sweeps.
- The aicad CLI and MCP server.
- pytest and Hypothesis: `tests/conftest.py`'s `ci` and `fuzz` profiles.

**Spec:** `docs/superpowers/specs/2026-10-23-aicad-f1-fab-pack-design.md`. It is binding, and its "Changes after the feasibility study" section overrides its body where they differ. Also read:
- the feasibility study, `docs/superpowers/research/research_notes/Fab pack/f1_feasibility.md`, and its scripts in `f1_feasibility/` (spec §7 task 1, done at `5a620e6`; this plan reuses its code);
- the baseline probe, `docs/superpowers/practice/fab-probe-baseline/`: `BRIEF.md`, `project/REPORT.md`, the hand-made `project/fab/` and `metrics.md`;
- `CLAUDE.md`;
- R2's plan (`docs/superpowers/plans/2026-10-14-aicad-r2-router-stiffness.md`), whose format this plan follows.

## Measured while planning (2026-10-23, OCCT 8.0.1, master after `5a620e6`)

No prototype of this plan's tasks was run, unlike R2's plan. The numbers come from the feasibility study (run on `d5b8269` + the spec) and from reading today's code. Each task re-measures what it rests on and stops if a figure is off by more than its stated margin.

1. **`build_order`'s cost** (study §1). Greedy disassembly, memoised and lazy, with `states.verify`'s step:

   | assembly | time | steps |
   |---|---|---|
   | Y | 67.5s | 53 |
   | X | 66.1s | 63 |
   | Z | 100.1s | 57 |
   | root, with `at=` Y at ±150mm | 43.5s | 46 |
   | **all four, unloaded** | **about 263s** | |

   - Dropping the redundant pick re-runs would save about 15s on Y, or about 200s over all four.
   - Verifying an order already found costs about 72s.
   - There were 0 monotonicity breaks in 436 steps.
   - The 300s pack budget (spec §7) holds only if the guided way out (Task 8) adds little. Its sweeps run until clear of a guide's end: up to 500mm at 0.5mm a step where faces touch, against today's 50mm. Task 8 measures it, and Task 9 drops the pick re-runs (Decision 25).
2. **The root as placed gets stuck:** y.bed's 8 M5 `mount_taps` are under `y.plate`. With `at=any_of([y.travel.to(-150mm), y.travel.to(150mm)])`, the positions the router's own `reach(self.y.bed.mount_taps, ...)` uses, it finishes (study §1.2).
3. **Why X's carriages are not found today.** `kernel/states.py:185` `_travel` sweeps `length = _extent(mine, d) + CLEAR` (`:521`, `CLEAR = 5.0`), and the modelled `Carriage` (`parts/linear.py:171`) lifts off its rail's top (its channel is an open `Extrude(..., cut=True)`). Swept until clear of the rail's end, a carriage is blocked by `x.mplate` after 257.5mm and by `left` after 162.8mm (`carriage_probe.py`).
4. **The XCAF STEP** (study §2):

   | | XCAF | flat file |
   |---|---|---|
   | products | 47 | |
   | instances | 85 | |
   | write | 1.7s, plus 0.4s for `canonical_tail` | 8.0 to 8.4s |
   | size | 4.56MB | 6.81MB |

   - Placements read back within 7e-28mm.
   - Two processes write identical bytes only after the NAUO ids are renumbered and the colour block is canonicalised.
   - The 7 cables' colours do not read back.
5. **Holes** (study §3): 425 in the B-rep against 417 from features. The 8 missing are the clip `MountCut` taps (Ø2.5 x 6, M3). Every feature hole lies on its B-rep axis at 0.000mm. The `unlisted-hole` reader costs 0.3s on 20 parts.
6. **Screws** (study §4):
   - `Graph(view(root)).all_screws` gives 292 screws, 36 of which are the spoilboard's clamp grid, named by `reach(empty=)`. That leaves 256.
   - Rule C agrees with all 256 declared screws. The spec's §1.3 body agreed with 56.
   - Not graph screws: the 8 clip screws, the 3 couplers' clamp screws and the 5 feet's M6 studs.
   - The graph, the lengths and the declarations together took 1.1s.
7. **Today's code, read for this plan** (every name is used as written here):
   - **Export:**
     - `kernel/export.py`: `FORMATS = ("stl", "3mf", "step")`, with `"cables"` routed to `export_cables`; `export(result, fmt, *, part=None, out_dir=None, profile=None, each=False)`.
     - `_same_body(a, b)`, `pieces(node)`, `_step(bodies, name)`, `_quiet()`, `_step_settings()`, `STEP_TIME_STAMP`.
   - **Checks and states:**
     - `kernel/measure.py`: `run_checks(built, profile, on_error, select, store)` at `:120`, `_declare(node, on_error)` at `:219` (it raises `not-a-check` on anything not a `Declaration`), `_run_part_checks` at `:256`.
     - `kernel/states.py`: `verify(node, decl, profile, order=None, out=None, fixes=True)` at `:427`, `_candidates` at `:365`, `_sweep` at `:395`, `_extent` at `:406`, `LIMITS` at `:77`.
     - `checks.CheckFilter(only, skip, refuse_unknown)` with `.wants(name, function)`.
   - **Build and CLI:**
     - `_build.build(part, profile, *, overrides, cache, debug, checks, only, skip, refuse_unknown)` at `:185`, `_verdict_key` at `:434`, `_apply_allows` at `:1099`.
     - `project.build_file(...)` at `:668`; `cli.cmd_export` at `:486` and `_build` at `:277`; `worker.build_then_act` at `:201`.
     - `actions.runs_checks` at `:148` and `_export` at `:401`.
     - `mcp_server`'s export `Literal["stl", "3mf", "step", "cables"]` at `:653`; `STIFFNESS_URI` at `:865`.
     - `replies.export_text` at `:747`; `help_pages.TOPICS` at `:319`.
   - **Graph:** `kernel/connections.py`: `Screw(a, b, point, axis, screw, kind, slot, through, into, clamped)` at `:50`; `Graph` leaves out cables and clips; `Link.slides` holds `Slid(a, b, point, axis, length, d, bearing, spec)` for a linear bearing on its rod.
   - **Holes and screws:**
     - `kernel/hole_checks.py`: `HoleAxis` and `hole_axes(owner, holes)` at `:101`, `through_depth_of(node, holes, profile)` at `:253`.
     - `hole/checks.py`: `STOCK_MM`, `fitting_length(screw, grip, lo, hi)`, `min_engagement(spec)`, `bearing_depth`, `nut_geometry`.
   - **Parts:**
     - `parts/clip_rules.py`: `ENGAGE_ALU = Factor(2.0, NORD_LOCK)` at `:730`, `bought(spec, plan)` at `:371`.
     - `parts/clips.py`: `MountCut(Cut)`.
     - `parts/data.py`: `_BoughtIn` at `:241` (a mixin, not a dataclass); `CouplerSpec.set_screw`; `RailSpec.holes(length)` at `:967`.
     - `parts/drive_data.FootSpec.screw` (its stud); `parts/frame.py:21` `Extrusion`, whose `end_a`/`end_b` are always tapped.
     - `parts/cable_data.Terminal` has no `contact` field.
   - **OCCT's exceptions on Linux** (checked while planning, OCP 8.0.1, Linux x86_64): `Standard_DomainError.__mro__` is `(Standard_DomainError, Exception, BaseException, object)`, so `issubclass(Standard_DomainError, Standard_Failure)` is False. OCP exports 106 exception classes over 27 modules (`Standard`, `StdFail`, `gp`, `Geom`, `Geom2d`, `math`, `TopoDS`, `BRepExtrema` and others), found by a scan in 0.64s. Six `except ... Standard_Failure` sites catch too little on Linux: `kernel/belts.py:404`, `kernel/cards.py:85`, `kernel/export.py:215` and `:304`, `kernel/measure_expr.py:575`, `kernel/cables.py:399`. `kernel/sections.py` (3) and `kernel/sketch.py:190` catch `Exception` (marked `builtin-ok`) and are already wide enough.
   - **Codes and OCCT entries:** `diagnostics.ALLOWABLE`, `ALLOWABLE_ERRORS`, `ADVISORY`, `INTERNAL`. The last OCCT entry is OCCT-063 (`docs/superpowers/occt-issues.md`), and OCCT-037 already covers the flat writer's counters.
8. **The baseline probe** (`fab-probe-baseline/metrics.md`, `project/REPORT.md`): 111 tool calls, 33m45s, $8.01, and 10 stuck points:
   1. the BOM;
   2. holes;
   3. the assembly's axes;
   4. names;
   5. the cut list;
   6. the order;
   7. fasteners outside reach;
   8. gaps;
   9. the spoilboard bootstrap;
   10. tolerances and the motor's turn.

   Its hand count of fasteners:
   - F01 M3x10 ×96, M3x12 ×48, M3x8 ×4, M4x10 ×4, M4x16 ×14, M4x20 ×20;
   - M5x12 ×8, M5x16 ×20, M5x20 ×16, M5x20 flat ×4, M5x40 ×4, M6x40 ×18;
   - the couplers' clamp screws ×6, the clips' screws ×8 ("length to suit") and the feet's studs ×5.

   Its hole CSVs are `project/fab/holes/router.<path>.holes.csv`, with columns `id, axis, u_name, u, v_name, v, u_rel_min_corner, v_rel_min_corner, dia_mm, kind, thread, depth_mm, opens_on, through`.
9. **The brief names its own folder.** In `BRIEF.md`'s "How to work", the line "Work in `docs/superpowers/practice/fab-probe-baseline/project/`" names the baseline's folder. Line 3 is the SHA line. "Unchanged except its SHA line" would send the after-agent into the baseline's folder, so Task 12 changes that line too (Decision 26).

## Decisions made while planning

Where the spec is silent, or conflicts with the code or with what was measured, this plan decides. Each decision keeps the spec's principles.

*OCCT's exceptions (Task 1)*

0. **One tuple, built by introspection.** `kernel/occt_errors.py` scans a fixed list of the OCP modules that define exception classes (`_MODULES`, the 27 the planning scan found) once at import. `OCCT_ERRORS` is every `BaseException` subclass they define, `Standard_Failure` first. A test scans every OCP module and fails naming any class the tuple misses, so a new OCP that adds a module is caught. Every `except ... Standard_Failure` under `src/aicad` becomes `except OCCT_ERRORS` (or `(_KernelFailure, *OCCT_ERRORS)`), and a meta test forbids the old spelling. F1's new kernel code (`xcaf`, `fab_holes`, `build_order`) uses it. The import costs at most 1s: Task 1 measures it, and if it is over, `_MODULES` drops the display modules (`V3d`, `Graphic3d`, `Aspect`, `Prs3d`) that aicad never calls and the coverage test lists them as unreachable from aicad.

*Declarations*

1. **`buy` and `step_note` are records, not checks.** `aicad.fab.declare.Record` is a new base, not a `Declaration`. `checks()` may yield records. `measure._declare` sets them aside, so they never count as checks, run, cache or print as checks, and the router stays at 332 checks. `measure.records_of(node)` reads them: it runs `checks()` again under `_CHECKING` and keeps only records. The spec says `buy` is "a declaration like `allow`, cached by value": a record is that. It is keyed by value through the verdict key, because `checks()`'s source is in the part's key.
2. **`build_order` is a `Declaration` with `deferred = True`.** `_run_part_checks` skips a deferred declaration unless one of these holds:
   - `run_checks(..., deferred=True)`, which only the fab export passes;
   - the build's `--only` names it, meaning a prefix of `only` matches its label (`CheckFilter.names(label)`, new).

   `BuildResult.deferred` lists the deferred labels a build skipped. The text form prints one line, "build_order on 4 assemblies: run by `aicad export --format fab` or `--only build_order`". There is no new code. The whole-verdict key includes `deferred`, so a plain build's cached verdicts never satisfy the pack.
3. **The default `build_order`.** Where a model declares no `build_order` anywhere, the pack runs one on every assembly that has more than one child that is not a cable (spec §5). Each defaults to:
   - `order=None`;
   - `at=` the union of the positions that the node's own `reach` declarations name (`any_of` merged, deduplicated by pose).

   So the router's root works undeclared, and the after-probe's starting copy (at `07c99c77`, with no declarations) gets its order. The record says "default: no build_order declared".

*Fasteners (Task 2)*

4. **Rule C, pure:** `hole.checks.derived_length(screw, grip, target, least, cap) -> (length | None, short)`. It is the prototype's `RULE_C` branch:
   - **the target:** 2·d into a tap in aluminium (`ENGAGE_ALU`); otherwise `min_engagement(into.spec)`, which is 1·d into steel and the insert's or pilot's own rule;
   - **the cap:** a blind hole's thread length or depth, else `through_depth_of` for a tap through its part;
   - **otherwise:** the longest stock length within the cap that engages `min_engagement`, `short=True` (`fab-screw-length`, info);
   - nut traps and nuts beyond are measured as the prototype does;
   - nothing fits: `(None, True)`, a GAP (`fab-screw-length`, warning, allowable).
5. **A declared length wins.** A screw covered by a `screw_fits` (its `through` is the declaration's `through`, its `into` in `_group(decl.into)`) takes the declared length, `source: screw_fits`. Where it differs from the derived one, the row says "declared 16, derived 12" and the export gives a `fab-screw-length` info.
6. **Clip screws stay out of the graph.** Making them graph screws (spec §1.3's last paragraph, §5's "a clip's screws are graph screws like any") would change `kernel.connections.Graph`, which `holds` and `tip_ok` read. That is R3's territory, and it would change the router's check results. Instead:
   - a clip's tap is read from the build as `kernel.clips.mount_hole(built, clip)`, a `MountHole(point, axis, screw, drill, depth, host)` (Task 2's review: never written into the recorded `MountCut`, whose state the check cache keys by value);
   - `fab_screws` counts the clip's screws from `clip_rules.bought(spec, plan)`, as `cable_export._clips` does;
   - the hole tables list them;
   - `reach` and `build_order` do not see them, so a clip's screws are reached by hand (a `GAPS` line, and a carry-over).
7. **The mount hole is a record, not a `Holes` feature,** so it brings no `auto_checks` and the router keeps its 332 checks.
8. **`ClipSpec(base=None)`.** It is the clip base's thickness at its fixing hole, a `Length` with its source. Given, `bought` derives a stock length by rule C (the clip is the clamped ply). The router's HT_MB4A clips keep "length to suit" (a GAP), because their base thickness is unpublished. `base=` is tested on fixtures. `HT_SCREW`'s three TDS split per sheet is not done (a carry-over): no sheet was fetched.
9. **Phantom screws** are left out. A graph screw is dropped when any `Reach` in the tree names its `into` hole in `empty=`, per `states._empty(s, decl)`.
10. **Screws a bought part brings with it.** `_BoughtIn.supplied(self) -> tuple[Supplied, ...]`, where `Supplied(designation, qty, why, source)`:
    - `CouplerSpec` gives its `set_screw` ×2, "clamp screws, supplied with the coupler";
    - `FootSpec` gives its stud;
    - every other spec gives none.

    These are BOM rows with `comes_with` set to their part's id, listed apart as "comes with". `BallNut` sets `supplied_with = "BallScrew"`, a Part class attribute: its row reads "comes with B07 SFU1204" (spec §1.1's `supplied_with`).

*The BOM (Task 4)*

11. **Part class attributes,** like `process` and `shop`:
    - `designation: str | None`: the BOM name of a made part, default its path;
    - `sku: str | None`;
    - `own_row: bool = False`;
    - `shop_frame: tuple[str, str] | None`: the face that looks up, and the long side;
    - `supplied_with: str | None`.

    The spec writes `Part(own_row=True)` and `Part(shop_frame=...)`: each is a class attribute, also settable as a constructor keyword, the way `Carriage(preload=)` keeps external state. A bought part's designation is its spec's `name`, or its `model` where set. Out of scope (spec §9): `_BoughtIn` gains no sku field; `Part.sku` does it.
12. **Ids are numbered in tree order of first appearance, per kind:**
    - P: made, meaning `process` cnc, fdm or self;
    - B: bought, meaning `process == "none"` and the `buy` rows (drawn parts first, then `buy` in declaration order);
    - F: fasteners, sorted by standard, size, length and head;
    - C: stock by length, meaning rails, ball screws, extrusions, chains and cables.

    Ids are stable across runs of one model and change only when the tree changes. The `buy` rows read `source: declared`.
13. **Grouping across the tree** reuses `kernel.export._same_body`: same class, congruent in its own frame. The spec's "congruent, same process, same material" is implied, since the class sets both. The study found no congruent pair across classes. A part with `own_row = True` is never merged.

*Files (Tasks 3, 5)*

14. **The shop frame.** Thickness goes on Z: the blank's least side, from the sorted `cnc_rules.stock_for` that `cnc-stock` uses. The long side goes on X. +Z is the first setup that `cnc_brep.setup_cover` finds on the thickness axis, and the origin is the least corner.
    - A printed part keeps `print_trsf` (its print pose).
    - A part with `shop = "self"` (the spoilboard) gets a shop frame like a cnc part.
    - `bom.json` records `frame: {"rotation": 3x3, "shift": 3}` from the part's own axes.
    - Ties between equal sides break by the part's own axis order x, y, z, so a square blank is deterministic.
15. **The XCAF writer is `kernel/xcaf.py`,** ported from the prototype's `build_doc`, `write` and `read_back`, with `canonical_tail` moved to pure `aicad.fab.canon`. Products are named `<id> <designation>` and instances by path. The colours are:
    - machined: steel blue `#4A78A8`;
    - printed: orange `#E8892B`;
    - bought: grey `#9A9A9A`;
    - cables: black `#202020`.

    Colours are sRGB both ways. The XCAF file replaces nothing: `--format step` stays flat.
16. **The OCCT entries:**
    - **OCCT-064 (Task 1):** on Linux x86_64, OCP 8.0.1's exception classes all derive straight from Python's `Exception`, so `except Standard_Failure` misses `Standard_ConstructionError`, `Standard_DomainError`, `Standard_RangeError` and `StdFail_NotDone`. On macOS they arrive as `Standard_Failure`. Guarded by `kernel.occt_errors.OCCT_ERRORS`.
    - **OCCT-065:** the XCAF writer's NAUO ids come from a process-wide counter.
    - **OCCT-066:** the order of the STEP colour block depends on the process.
    - **OCCT-067:** the cables' colours do not read back. Task 5 investigates. If the colour lands on sub-shapes of aicad's compound, it is an aicad-level entry ("aicad-level" in its title, as OCCT-045). If it is OCCT's, it is a plain entry.
    - **OCCT-068:** OCP 8.0.1's XCAF colour getters by label are unbound, and `TDF_LabelSequence` lives in `OCP.OCP.collections`.
    - **OCCT-069** is reserved for what the tasks find, and stays free if unused.
    - **Not an entry:** `Quantity_TOC_RGB` is linear. That is documented OCCT behaviour.

*Holes, cuts (Tasks 6, 7)*

17. **Hole table coordinates** `x, y, z` are always the mouth's position in the shop frame, and `face` (`+Z`, `-X`, ...) sits beside them. Spec §3's "x, y on that face" is ambiguous for side faces; one frame for every hole is what a CAM reader and the probe's own tables used (Decision 26 states the conversion to the probe's `u, v`). `hole` letters go A, B, … by feature in declaration order, then by `(face, x, y)`.
18. **The tolerance head** reads "ISO 2768-m unless noted" unless the profile sets `[cnc] tolerance`, a new string key passed through as written. `for` names the fit where the hole's spec has a `fit_class` (a bore's ISO 286 class) or is a rail's hole.
19. **The cut list.** A rail's first-hole distances (E, at each end) come from `RailSpec.holes(length)`. The bounds are `RailSpec.end_min` and `end_max`, which are already HIWIN-sourced (MGN12: 5 and 20mm). `fab-rail-end` warns when an end's E falls outside them, which happens only for a rail whose holes are not `RailSpec.holes`' centred ones (a spec of your own, a rail cut from a longer one). The router's rails are centred, so it is unreached there and pinned on a fixture. A spec of your own with no `end_min` prints its E with "maker's bounds unpublished" and a `GAPS` line. A ball screw's journals come from `BallScrewSpec.ends()` and its `FixedEnd`/`FloatingEnd`. `Extrusion(ends=("tap", "tap"))` is the default, and `None` at an end leaves `end_a` or `end_b` out.
20. **Crimp contacts.** `Terminal.contact: str | None = None` and `contact_source`. The JST XH contact for 0.5mm² is not in the research, so the router's terminals list "contact unpublished" in `GAPS` rather than an invented part number.

*The build order (Tasks 8, 9)*

21. **The guided way out.** A mover rides a guide when:
    - a `Carriage` is jointed to a `Rail`;
    - a `BallNut` is jointed to a `BallScrew`;
    - a graph `Link.slides` joins it to a rod.

    For such a mover, `_candidates` gives the guide's axis only, both ways. `_travel`'s length is "until the mover's box is clear of the guide's box along the axis, plus `CLEAR`". The guide is not an obstacle along that axis: it is the rail the part slides on. The same rule serves `reach`'s states. Any existing `reach(without=)` state whose verdict changes is listed in Task 8's notes and in the Outcome, with its reason.
22. **The support-first tie-break.** Among the parts that can come off, those that others stand on come off last. A part stands on another when a `Contact` between them has its normal pointing up into the stander (z over cos 45°, in the checking node's axes). Then the tie-break is by volume (the smallest off first), then by name.
23. **Belts are treated like cables:** fitted last, so off first, and left out of every sweep.
24. **Sub-assemblies are built on the bench** (`desk=False`), each by its own `build_order` (or the default), and go on as one unit. The parent's order treats a sub-assembly as one mover.
25. **The cost guard.** Task 9 implements memo, lazy re-testing and no re-run of a pick that passed in the same round with the same `left`. If the router's four orders still run past 300s, the task stops and reports, which is the spec's split clause. It does not cut corners.

*The after-probe (Task 12)*

26. **The after-probe's brief** is the baseline's `BRIEF.md` with two lines changed:
    - line 3, the SHA line: `aicad at f1 <SHA>, <date>. The F1 after-probe: the same brief and starting project as the baseline's.`;
    - "How to work"'s first bullet, which names `fab-probe-after/project/`.

    Everything else is byte-identical. The starting project is the baseline's, `git archive 07c99c77 examples/router`. `COMPARISON.md` maps the probe's `u, v` to the pack's shop-frame `x, y` per plate before comparing holes.

*Ownership*

27. **R3 overlap.** R3 owns `structure/`, `tip_ok` and `kernel/connections.py`'s load roles. F1 owns `examples/router`, `kernel/export.py` and `kernel/states.py`. The files both may touch, each resolved by merging master before Task 12:
    - `diagnostics.py`'s code lists (append-only; a conflict is two appends);
    - `check_cache.py` (Task 9 adds `BuildOrder`'s keying);
    - `tests/test_router.py`'s `ALLOWED`;
    - the router's docstring;
    - `docs/guide/router.md`.

    F1 edits no file under `structure/`, nor `kernel/tip*.py`.

## File structure

- **Pure, new:**
  - `src/aicad/fab/__init__.py`;
  - `fab/declare.py`: `Record`, `Buy`, `StepNote`, `BuildOrder`, `buy`, `step_note`, `build_order` (Tasks 4, 9);
  - `fab/bom.py`: `Row`, `ids`, `bom_csv`, `bom_md`, `bom_json` (Task 4);
  - `fab/tables.py`: `HoleRow`, `holes_csv`, `holes_md`, `CutRow`, `cuts_tsv`, `cuts_md` (Tasks 6, 7);
  - `fab/canon.py`: `canonical_tail`, `renumber_nauo` (Task 5);
  - `fab/gaps.py`: `Gap`, `gaps_md` (Task 10);
  - `fab/help.py`: `fab_text()` (Task 10).
- **Pure, modified:**
  - `hole/checks.py` (`derived_length`), `parts/clip_data.py` (`ClipSpec.base`), `parts/clip_rules.py` (`bought` with `base`), `parts/clips.py` (`MountHole`, `MountCut.hole`), `parts/data.py` (`_BoughtIn.supplied`, `Supplied`, `CouplerSpec.supplied`), `parts/drive_data.py` (`FootSpec.supplied`), `parts/ballscrews.py` (`BallNut.supplied_with`), `diagnostics.py` (Task 2);
  - `core/part.py` (`designation`, `sku`, `own_row`, `shop_frame`, `supplied_with`), Task 3 and 4;
  - `profile.py` (`[cnc] tolerance`), Task 6;
  - `parts/frame.py` (`Extrusion.ends`), `parts/cable_data.py` (`Terminal.contact`), Task 7;
  - `checks.py` (`CheckFilter.names`), `check_cache.py`, `_build.py`, `project.py`, `__init__.py`, Task 9;
  - `help_pages.py`, `mcp_server.py`, `actions.py`, `cli.py`, `worker.py`, `replies.py`, the two skills, Task 10.
- **Kernel, new:** `kernel/occt_errors.py` (Task 1), `kernel/fab_screws.py` (Task 2), `kernel/shop_frame.py` (Task 3), `kernel/fab_bom.py` (Task 4), `kernel/xcaf.py` (Task 5), `kernel/fab_holes.py` (Task 6), `kernel/fab_cuts.py` (Task 7), `kernel/build_order.py` (Task 9), `kernel/fab_export.py` (Tasks 3 to 10).
- **Kernel, modified:** `kernel/belts.py`, `kernel/cards.py`, `kernel/measure_expr.py`, `kernel/cables.py` (Task 1); `kernel/export.py` (Tasks 1, 3, 10), `kernel/states.py` (Task 8), `kernel/measure.py` (Tasks 4, 9).
- **Examples:** `examples/router/parts/router.py`, `examples/router/lib/stage.py`, `examples/plotter/parts/*.py` (Task 11).
- **OCCT:** `docs/superpowers/occt-issues.md` (OCCT-064, Task 1; OCCT-065 to 068, Task 5) and `tests/occt/test_occt_064.py` to `_068.py`.
- **Tests:** each task's, listed in it. Every new test file is under `tests/`, flat. The fuzz files are `tests/test_fuzz_f1_<area>.py`, and the discovery file is `tests/test_f1_discovery.py` (Task 10).
- **Docs:**
  - main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2: each task's new codes;
  - `docs/guide/fab.md`, new (Task 10);
  - `docs/guide/router.md` and `examples.md` (Task 11);
  - the F1 spec's Outcome, the roadmap's F1 row and main spec §10 (Task 12).

## Global Constraints

From the spec's principles:

- **Every fact is aicad's.** Every row, hole, cut and step is read from the checked build: the graph, the features, the specs and the declarations. Nothing is typed in by the export.
- **Every row has a source:**
  - a made part: `model`;
  - a bought part: its spec's `Source`;
  - a `buy` row: `declared`;
  - a fastener: `screw_fits`, `derived: grip G + engagement E (rule C)`, or `comes with B07`.

  A row without a value is a gap: it is listed in `GAPS.md` with what would fill it, and is never left blank silently.
- **No build step prints unverified.** Every step in `build-order.md` is tagged `verified`, and the pack refuses (`no-build-order`) rather than write one that is not.
- **A pack from a failing build is refused** (`export-blocked`), as `--format cables` does.
- **Holes come from features, never from the B-rep alone.** The B-rep is read only for `unlisted-hole`.
- Out of scope (spec §9): drawings, setup sheets, G-code, DXF, the design report, GD&T, costing and vendors, partitioning assembly planning, bent paths, a held-up check, torque tables.

Project rules (as R2's):

- **Purity.** `aicad.fab` joins `tests/test_meta.py`'s `PURE` list (Task 4 adds it). Like `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure`, `aicad.parts` and `aicad.cnc_rules`, it never imports OCP or `aicad.kernel`, not even inside a function.
- **Sourced or labelled.** Every number a rule uses is a `Source`-backed value or a `Factor` (`ENGAGE_ALU`, `STOCK_MM`'s ISO 4762 source). An assumed value's note begins "assumed:". A task that finds a value missing from the research stops and reports it rather than inventing one: no JST contact part number, no rail E minimum, no clip base thickness.
- **Messages name a fix that works.** Every refusal, failure and warning says what to do: the argument to give (`build_order(at=...)`, `ClipSpec(base=)`, `buy(...)`), the part to change, or the test to run.
- **Values in messages.** No `!r` of a value in a model-layer message. Use `value_text`, a Quantity's own `str()`, or the kernel's mm helpers.
- **Errors.** Every refusal is an `AicadError` with a code, at the user's line (`caller_source()`). A new code goes in `aicad.diagnostics` and in main spec §4.2 in the same commit (`tests/test_codes.py`). A new warning code goes in `ALLOWABLE` and in `tests/kernel/test_m2d_lints.py`'s pinned set. F1's codes:
  - `fab-screw-length`: a warning when nothing fits, an info when the screw is short or the declared length differs (Task 2);
  - `unlisted-hole`: warning (Task 6);
  - `fab-rail-end`: warning, an E outside `RailSpec.end_min` to `end_max` (Task 7);
  - `no-build-order` and `build-order-broken`: check failures (Task 9);
  - `export-blocked`: reused.
- **Pack codes and `unused-allow`.** An allow for one of `PACK_CODES` (`fab-screw-length`, `unlisted-hole`, `fab-rail-end`) is exempt from `unused-allow` in a plain build. Only the pack raises those codes, so a plain build cannot use the allow.
- **The check cache.** `BuildOrder` is keyed by `check_cache.py` like `Reach`: on its node's subtree, plus the `Reach` declarations it reads for its default `at=` (Task 9).
- **OCCT's exceptions.** New kernel code catches OCP failures as `except OCCT_ERRORS` (`aicad.kernel.occt_errors`, Task 1), never `except Standard_Failure`. Task 1's meta test fails on the old spelling.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour gets an entry in `docs/superpowers/occt-issues.md` with its Index row, **and** a standalone pure-OCP repro test `tests/occt/test_occt_0NN.py` asserting today's wrong behaviour, in the same commit as its guard. F1 takes **OCCT-064 to 069 only**: another milestone owns 070 and up.
- **Old behaviour** is unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run them with `uv run pytest <files> -q -p no:randomly`, naming each test file explicitly: no globs, no directories. **Check the command's file list before running it.**
  - **Never run the full suite inside a task** (about 40 minutes). The controller runs the only one, in Task 12.
  - **Each task commits its Hypothesis properties** as `tests/test_fuzz_f1_<area>.py`, under the `ci` profile (the default: 25 examples, derandomised), each file at about 25s or less. Task 12 runs them all under `fuzz` (1000 examples).
  - Share built routers through module-scoped fixtures. A router build with `checks=False` takes about 20s, a cold checked build about 78s, and the pack about 300s more. Only Task 11's files build the whole router pack, once per module.
  - **At most two heavy processes at a time** (a test run, a build). Sweep up stray python processes of your own afterwards (`pgrep -fl python`, and kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer, with 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.**
  - Commits are local only: never push. They go on branch `f1`, made from master.
  - Every commit message ends with:
    ```
    Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>
    Claude-Session: https://claude.ai/code/session_01FV1bWinbRH5B1Mre16uatX
    ```
  - Before Task 12, merge master into `f1` if it has moved (R3 works beside it: Decision 27), and re-run Task 11's tests.
- **Size.** Build the product, and once a feature is correct and tested, stop. Evaluation is one after-probe (Task 12), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `OCCT_ERRORS`, `occt_error_classes()` | `aicad.kernel.occt_errors` | 1, 5 |
| `derived_length(screw, grip, target, least, cap) -> (float \| None, bool)` | `aicad.hole.checks` | 2 |
| `ClipSpec.base`; `MountHole(point, axis, screw, drill, depth, host)`; `mount_hole(built, clip)` | `aicad.parts.clip_data`, `aicad.parts.clips`, `aicad.kernel.clips` | 2 |
| `Supplied(designation, qty, why, source)`; `_BoughtIn.supplied()`; `Part.supplied_with` | `aicad.parts.data`, `aicad.core.part` | 2 |
| `Fastener(screw, length, head, qty, joints, source, note, comes_with)`, `ScrewRow`, `screw_rows(root, profile) -> (rows, gaps)`, `clip_screws(root)`, `RULE_C` | `aicad.kernel.fab_screws` | 2 |
| codes `fab-screw-length` (1), `unlisted-hole` (5), `fab-rail-end` (6), `no-build-order`, `build-order-broken` (8); `PACK_CODES` | `aicad.diagnostics` | 2, 6, 7, 9 |
| `Part.designation`, `.sku`, `.own_row`, `.shop_frame`; `ShopFrame(rotation, shift, size)`, `shop_frame(node, profile)`, `write_parts(root, ids, out, profile)` | `aicad.core.part`, `aicad.kernel.shop_frame` | 3 |
| `Record`, `Buy(designation, qty, unit, why, source)`, `buy(...)`; `Row(id, kind, designation, qty, unit, process, material, stock, file, used_on, source, note, comes_with, frame)`, `ids(rows)`, `bom_csv`, `bom_md`, `bom_json`; `records_of(node)`; `bom_rows(result, profile) -> (rows, gaps)` | `aicad.fab.declare`, `aicad.fab.bom`, `aicad.kernel.measure`, `aicad.kernel.fab_bom` | 4 |
| `write_xcaf(root, rows, path) -> XcafStats`, `read_back(path) -> Tree`, `COLOURS`; `canonical_tail(data)`, `renumber_nauo(text)` | `aicad.kernel.xcaf`, `aicad.fab.canon` | 5 |
| `HoleRow(hole, feature, face, x, y, z, kind, size, depth, seat, for_)`, `holes_csv`, `holes_md`; `hole_rows(node, frame, profile, screws) -> (rows, unlisted)`, `brep_holes(shape)` | `aicad.fab.tables`, `aicad.kernel.fab_holes` | 6 |
| `CutRow`, `cuts_tsv`, `cuts_md`; `cut_rows(result, ids, profile)`; `Extrusion(..., ends=("tap", "tap"))`; `Terminal.contact` | `aicad.fab.tables`, `aicad.kernel.fab_cuts`, `aicad.parts` | 7 |
| `Guide(mover, guide, axis, kind)`, `guides(node, g, movers)`, `_clear_length(mine, guide_bodies, d)`; `CLEAR`, `STEP` unchanged | `aicad.kernel.states` | 8 |
| `StepNote(part, text)`, `step_note(part, text)`, `BuildOrder(order, at, name)`, `build_order(self, *, order=None, at=None)`; `Plan`, `Step(part, pose, screws, tool, fitted, notes, companions)`, `plan_order(node, decl, profile) -> Plan`, `measure_build_order`, `default_at(node)` | `aicad.fab.declare`, `aicad.kernel.build_order` | 9 |
| `run_checks(..., deferred=False)`; `build(..., deferred=False)`; `build_file(..., deferred=False)`; `BuildResult.deferred`; `CheckFilter.names(label)` | `aicad.kernel.measure`, `aicad._build`, `aicad.project`, `aicad.checks` | 9 |
| `export_fab(result, out_dir, profile) -> Path`; `FAB_DIR = "fab"`; `Gap(where, what, fill)`, `gaps_md`; `fab_text()`; topic `fab`, `FAB_URI = "aicad://reference/fab"` | `aicad.kernel.fab_export`, `aicad.fab.gaps`, `aicad.fab.help`, `aicad.help_pages`, `aicad.mcp_server` | 10 |

---

### Task 1: One tuple of OCCT's exceptions, used at every site, OCCT-064 (model: sonnet)

Decision 0; Measured 7. On Linux x86_64 with OCP 8.0.1, every OCCT exception class derives directly from Python's `Exception`. So `except Standard_Failure` does not catch `Standard_ConstructionError`, `Standard_DomainError`, `Standard_RangeError` or `StdFail_NotDone`; on macOS they arrive as `Standard_Failure`. A kernel failure that a site meant to turn into an aicad error escapes as a raw OCP exception on Linux.

This task adds one tuple, `OCCT_ERRORS`, built once by introspection, and uses it at every such site. It comes first so that every later task's kernel code uses it: Task 5's XCAF writer must.

**Files:**
- Create: `src/aicad/kernel/occt_errors.py`.
- Modify (the six sites):
  - `src/aicad/kernel/belts.py` (`:14`, `:404`);
  - `kernel/cards.py` (`:29`, `:85`);
  - `kernel/export.py` (`:74`, `:215`, `:304`);
  - `kernel/measure_expr.py` (`:118`, `:575`);
  - `kernel/cables.py` (`:15`, `:399`).

  First, `grep -rn "Standard_Failure" src/aicad --include='*.py'` again, and convert any site added since planning. `sections.py` and `sketch.py` catch `Exception` (`builtin-ok`) and stay as they are.
- Modify (OCCT): `docs/superpowers/occt-issues.md` (OCCT-064 and its Index row). Create `tests/occt/test_occt_064.py`.
- Create (tests): `tests/test_f1_occt_errors.py`, `tests/test_fuzz_f1_occt_errors.py`.
- Tests, edited: none.
- Run also: `tests/test_meta.py`, `tests/test_export.py`, `tests/kernel/test_cards.py`, `tests/mech/test_w1_body.py`, `tests/test_measure_expr.py`. The last three exist under these or near names: `grep -ln "cards\|measure_expr\|belts" tests -r` picks the files that cover each site.

**Interfaces:**
- *Produces:*
  - `occt_error_classes(modules=_MODULES) -> tuple[type, ...]`, every `BaseException` subclass the modules define, deduplicated, `Standard_Failure` first, then by `__module__` and `__qualname__`;
  - `OCCT_ERRORS = occt_error_classes()`;
  - `_MODULES`, the module names.

- [ ] **Step 1: Write the failing tests.**

Create `tests/occt/test_occt_064.py`, pure OCP, in `test_occt_063.py`'s form:

````python
"""OCCT-064: on Linux x86_64 (OCP 8.0.1) OCCT's exception classes all derive straight from Python's Exception, so
`except Standard_Failure` misses Standard_ConstructionError, Standard_DomainError, Standard_RangeError, StdFail_NotDone.

What: `gp_Dir(0, 0, 0)` raises Standard_ConstructionError; `issubclass(..., Standard_Failure)`.
Expected: every OCCT exception a subclass of Standard_Failure, as in OCCT's C++ and on macOS's OCP.
Actual (Linux x86_64): each class's MRO is (itself, Exception, BaseException, object).
Pure OCP, no aicad import."""
import platform
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.gp import gp_Dir
from OCP.Standard import Standard_ConstructionError, Standard_DomainError, Standard_Failure, Standard_RangeError
from OCP.StdFail import StdFail_NotDone

ENTRY = "OCCT-064"
GUARD = "aicad.kernel.occt_errors.OCCT_ERRORS at every except site; tests/test_f1_occt_errors.py"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


@pytest.mark.skipif(platform.system() != "Linux", reason="the flat hierarchy is Linux's (macOS: Standard_Failure)")
def test_occt_errors_are_not_standard_failures_on_linux():
    with pytest.raises(Exception) as err:
        gp_Dir(0.0, 0.0, 0.0)
    flat = [c for c in (Standard_ConstructionError, Standard_DomainError, Standard_RangeError, StdFail_NotDone)
            if not issubclass(c, Standard_Failure)]
    assert type(err.value) is Standard_ConstructionError and not isinstance(err.value, Standard_Failure) and flat, (
        f"{ENTRY} appears fixed on {occt_version()}: remove the guard ({GUARD}) and update the entry")
````

Create `tests/test_f1_occt_errors.py`:

````python
"""F1 Task 1 (OCCT-064): OCCT_ERRORS holds every exception class OCP exports, and each site that turned a kernel
failure into aicad's own error still does when OCP raises a class that is not a Standard_Failure (Linux)."""
import ast
import importlib
import inspect
import pkgutil
from pathlib import Path

import OCP
import pytest
from OCP.gp import gp_Dir

from aicad.kernel.occt_errors import OCCT_ERRORS

SRC = Path(__file__).parent.parent / "src" / "aicad"


def _real_error() -> BaseException:
    """A real OCP exception from a real call: gp_Dir of a null vector (Standard_ConstructionError)."""
    try:
        gp_Dir(0.0, 0.0, 0.0)
    except BaseException as err:  # noqa: BLE001 - the one we want, whatever its base
        return err
    raise AssertionError("gp_Dir(0, 0, 0) raised nothing")


def test_the_tuple_covers_every_exception_class_ocp_exports():
    missing = []
    for m in pkgutil.iter_modules(OCP.__path__):
        try:
            mod = importlib.import_module(f"OCP.{m.name}")
        except Exception:  # builtin-ok: an OCP module that does not load here exports nothing to catch
            continue
        for name, v in vars(mod).items():
            if inspect.isclass(v) and issubclass(v, BaseException) and v.__module__.startswith("OCP") \
                    and v not in OCCT_ERRORS:
                missing.append(f"OCP.{m.name}.{name}")
    assert not missing, f"add their modules to aicad.kernel.occt_errors._MODULES: {sorted(set(missing))}"


def test_it_catches_a_real_construction_error():
    err = _real_error()
    assert isinstance(err, OCCT_ERRORS)
    try:
        raise err
    except OCCT_ERRORS:
        pass


def test_no_site_catches_standard_failure_alone():
    """Every except clause under src/aicad naming Standard_Failure names OCCT_ERRORS instead."""
    found = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ExceptHandler) and node.type is not None \
                    and "Standard_Failure" in ast.unparse(node.type):
                found.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert not found, f"use aicad.kernel.occt_errors.OCCT_ERRORS: {found}"


def _raiser(*a, **k):
    raise _real_error()


def test_cards_measuring_turns_it_into_not_measurable():  # cards.py:85
    from aicad.kernel import cards
    with pytest.raises(cards.CardError) as err:
        with cards._measuring("a test"):
            raise _real_error()
    assert "the kernel failed to measure a test" in str(err.value)


def test_export_write_format_turns_it_into_export_failed(monkeypatch):  # export.py:215
    from aicad.kernel import export
    monkeypatch.setattr(export, "_step", _raiser)
    with pytest.raises(export.ExportFailed) as err:
        export._write_format("step", [], None, "box")
    assert "box: the kernel failed to write step" in str(err.value)


def test_same_body_reads_it_as_not_the_same(monkeypatch):  # export.py:304
    from aicad import Assembly, Box, Part, build, mm
    from aicad.kernel import export

    class B(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class A(Assembly):
        def build(self):
            self.a, self.b = B(), B().at(20 * mm, 0 * mm, 0 * mm)

    r = build(A(), checks=False)
    monkeypatch.setattr(export, "BRepAlgoAPI_Common", _raiser)
    assert export._same_body(r.built.children["a"], r.built.children["b"]) is False


def test_measure_expr_turns_it_into_not_measurable(monkeypatch):  # measure_expr.py:575
    ...  # the evaluator's `prop` patched to raise; `aicad measure` of "volume(a)" gives NotMeasurable


def test_band_shape_turns_it_into_its_failure(monkeypatch):  # belts.py:404
    ...  # belts.BRepOffsetAPI_MakePipeShell patched; band_shape(solved) of the smallest belt fixture in
    # tests/mech/ raises the site's own `failed` error, not the OCP class


def test_cable_shape_turns_it_into_cable_error(monkeypatch):  # cables.py:399
    ...  # the pipe maker cable_shape calls patched; cable_shape(solved) of the smallest cable fixture in
    # tests/mech/test_w1_body.py raises CableError "OpenCascade could not sweep"
````

The last three bodies use the existing fixtures their comments name: a solved belt and a solved cable, each from its module's tests, and `aicad measure`'s own test helper. The implementer writes them from those fixtures. Each test must fail before Step 3 on Linux, because the real error escapes, and pass after.

Create `tests/test_fuzz_f1_occt_errors.py`: for any class drawn from `OCCT_ERRORS`, an instance (made with `cls.__new__(cls)` where the constructor needs arguments) raised inside `try: ... except OCCT_ERRORS:` is caught; and `occt_error_classes()` called on any shuffled sublist of `_MODULES` is a subset of `OCCT_ERRORS` in the same canonical order.

- [ ] **Step 2: Run them and see them fail.** Run `uv run pytest tests/test_f1_occt_errors.py tests/test_fuzz_f1_occt_errors.py tests/occt/test_occt_064.py -q -p no:randomly`. Expected:
  - `ModuleNotFoundError: No module named 'aicad.kernel.occt_errors'`;
  - `test_occt_064.py` passes on Linux, since it asserts today's behaviour.

- [ ] **Step 3: Implement.**

`src/aicad/kernel/occt_errors.py`:

```python
"""OCCT-064: every exception class OCP exports, as one tuple for `except`. On Linux x86_64 (OCP 8.0.1) each derives
straight from Exception, so `except Standard_Failure` misses Standard_ConstructionError, Standard_DomainError,
Standard_RangeError and StdFail_NotDone; on macOS they arrive as Standard_Failure. Built once, at import, from the
modules that define them (`_MODULES`; tests/test_f1_occt_errors.py fails naming any module this list misses). Kernel."""
import importlib
import inspect

from OCP.Standard import Standard_Failure

_MODULES = ("Standard", "StdFail", "gp", "Geom", "Geom2d", "Geom2dGcc", "GccAna", "GccEnt", "GProp", "LProp",
            "math", "TopoDS", "BRepExtrema", "Expr", "ExprIntrp", "Interface", "Transfer", "OSD", "PCDM", "Plugin",
            "Storage", "Units", "Quantity", "Aspect", "Graphic3d", "Prs3d", "V3d")


def occt_error_classes(modules=_MODULES) -> tuple:
    """Every BaseException subclass `modules` (OCP's, by name) define: Standard_Failure first, then by module and
    name, each once."""
    found = {Standard_Failure}
    for name in modules:
        mod = importlib.import_module(f"OCP.{name}")
        found |= {v for v in vars(mod).values()
                  if inspect.isclass(v) and issubclass(v, BaseException) and v.__module__.startswith("OCP")}
    rest = sorted(found - {Standard_Failure}, key=lambda c: (c.__module__, c.__qualname__))
    return (Standard_Failure, *rest)


OCCT_ERRORS = occt_error_classes()
```

At each site, `from OCP.Standard import Standard_Failure` becomes `from aicad.kernel.occt_errors import OCCT_ERRORS`, in these forms:
- `except Standard_Failure:` becomes `except OCCT_ERRORS:`;
- `except Standard_Failure as err:` becomes `except OCCT_ERRORS as err:`;
- `except (_KernelFailure, Standard_Failure) as err:` becomes `except (_KernelFailure, *OCCT_ERRORS) as err:`.

Where a site's message reads the exception's text (`str(err)`), it stays: an OCP exception's text is its OCCT message either way.

Then time `python -X importtime -c "import aicad.kernel.occt_errors"`. It must be at most 1s. If it is over, take `V3d`, `Graphic3d`, `Aspect` and `Prs3d` out of `_MODULES` and add them to an `UNREACHED` tuple that the coverage test skips, with the reason "display modules aicad never calls".

The OCCT-064 entry follows OCCT-037's form:
- **Operation / API:** every OCP exception class.
- **Class:** misleading error (wrong type caught).
- **Symptom:** the MRO above.
- **Trigger:** found by the controller while planning F1.
- **aicad's handling:** `OCCT_ERRORS` at every site.
- **Status:** handled.
- **Upstream:** no (it is OCP's binding, not OCCT's C++).
- **Repro test:** `tests/occt/test_occt_064.py`.

It also gets its Index row.

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_occt_errors.py tests/test_fuzz_f1_occt_errors.py tests/occt/test_occt_064.py tests/test_meta.py tests/test_export.py -q -p no:randomly`, plus the site modules' own test files from the grep in "Run also". Expected: all pass.

- [ ] **Step 5: Commit.** `F1 Task 1: OCCT_ERRORS, one tuple of OCP's exceptions at every except site (OCCT-064)`, with the attribution lines. The entry and its repro go in this commit.

---

### Task 2: Fasteners: rule C, the graph's screws counted, clip mount holes, screws parts bring (model: opus)

Spec §1.1 (fasteners), §1.3; the changes after the feasibility study, items 6 and 7; the study §4; Decisions 4 to 10. This task gives every screw in the model a length, a count and a source, from the graph and never from a message.
- **Lengths** follow rule C: 2·d into tapped aluminium, 1·d into steel, the insert's or pilot's rule otherwise. They are capped by a blind floor and by a through tap's part, or else the longest length that still engages `min_engagement`.
- **Counting:**
  - the screws a `reach(empty=)` names are left out;
  - the clip screws come from each clip's `bought()`;
  - the screws a bought part brings come from its spec's `supplied()`.
- **Nuts, inserts and T-nuts** come from the holes that take them (nut traps, a clearance with a nut beyond, inserts) and from clips' mounts. Washers get a zero row ("washers: 0, none in the model").

This task writes no file. Task 4 puts the rows in the BOM. The reader is `kernel/fab_screws.py`, ported from the study's `screws.py` (`mouth_of`, `derive`'s `RULE_C` branch, `declarations`, `declared_for`) with the rule moved to the pure `derived_length`.

**Files:**
- Create: `src/aicad/kernel/fab_screws.py`.
- Modify:
  - `src/aicad/hole/checks.py` (`derived_length`);
  - `src/aicad/parts/clip_data.py` (`ClipSpec.base`);
  - `src/aicad/parts/clip_rules.py` (`bought` reads `spec.base`);
  - `src/aicad/parts/clips.py` (`MountHole`, `MountCut.hole`);
  - `src/aicad/parts/data.py` (`Supplied`, `_BoughtIn.supplied`, `CouplerSpec.supplied`);
  - `src/aicad/parts/drive_data.py` (`FootSpec.supplied`);
  - `src/aicad/parts/ballscrews.py` (`BallNut.supplied_with = "BallScrew"`);
  - `src/aicad/core/part.py` (`supplied_with = None`);
  - `src/aicad/diagnostics.py` (`fab-screw-length` in `ALLOWABLE`, and `PACK_CODES`);
  - main spec §4.2, `tests/kernel/test_m2d_lints.py`'s pinned set (the new code).
- Create (tests): `tests/test_f1_screws.py`, `tests/test_fuzz_f1_screws.py`.
- Tests, edited: `tests/kernel/test_m2d_lints.py` (the pinned allowable set gains `fab-screw-length`).
- Run also: `tests/test_codes.py`, `tests/test_meta.py`, `tests/parts/test_w2_clips.py`, `tests/test_hole_checks.py`, `tests/kernel/test_m2d_lints.py`.

**Interfaces:**
- *Consumes:*
  - `Graph(node).all_screws`, `view(node)`, `_below(node, path)`;
  - `hole_axes`, `_world`, `_off_axis`, `_group`, `through_depth_of`;
  - `bearing_depth`, `fitting_length`, `min_engagement`, `nut_geometry`, `STOCK_MM`;
  - `kernel.measure._declare`;
  - `states._empty`;
  - `clip_rules.mount_plan`, `bought`;
  - `ENGAGE_ALU`, `material_of`.
- *Produces:*
  - **`hole.checks.derived_length(screw, grip, target, least, cap)`** returns `(length | None, short)`:
    - the shortest stock length engaging `target` within `cap`, with `False`;
    - else the longest engaging `least` within `cap`, with `True`;
    - else `(None, True)`;
    - and `None` for an inch screw.
  - **`ClipSpec.base: Length | None = None`.**
  - **`MountHole`**, a frozen dataclass of `point` and `axis` (in the host's frame), `screw` (a catalogue `Bolt`), `drill` (mm), `depth` (mm) and `host` (path). `kernel.clips.mount_hole(built, clip)` gives it from a build, or None for an adhesive or T-nut mount (Task 2's review: not a `MountCut.hole` written by the cut).
  - **`Supplied`**, a frozen dataclass of `designation`, `qty`, `why` and `source`. `_BoughtIn.supplied() -> tuple[Supplied, ...]` gives `()` by default.
  - **`kernel.fab_screws`:**
    - `ScrewRow(screw, length, head, path_a, path_b, count, grip, engaged, source, note)`, one per joint and size;
    - `Fastener(designation, standard, size, length, head, qty, joints, source, note, comes_with)`;
    - `screw_rows(root: Built, profile) -> tuple[list[ScrewRow], list[Gap]]`;
    - `fasteners(rows, clips, supplied) -> list[Fastener]`;
    - `clip_screws(root) -> list[ScrewRow]`;
    - `supplied_rows(root) -> list[tuple[str, Supplied]]`, each with its part's path.

- [ ] **Step 1: Write the failing tests.**

Create `tests/test_f1_screws.py`:

````python
"""F1 Task 2 (spec §1.3, the feasibility study §4): every screw's length by rule C (2·d into tapped aluminium, 1·d
into steel, capped by a blind floor and a through tap's part, else the longest that engages min_engagement, short),
a declared screw_fits length winning, the graph's screws counted with reach(empty=)'s holes left out, the clip mount's
hole, and the screws a bought part brings."""
import pytest

from aicad import M5, Assembly, Box, Holes, Part, build, hole, mm, reach, screw_fits, xyz
from aicad.parts import Clip, Coupler, Foot
from aicad.hole.checks import derived_length
from aicad.kernel.fab_screws import fasteners, screw_rows, supplied_rows


# --- the rule, pure ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("grip, target, cap, want", [
    (3.5, 6.0, None, (10.0, False)),    # the rails' M3 into the beds' taps: 96 M3x10
    (27.5, 12.0, None, (40.0, False)),  # BK10/BF10's M6 into the beds: M6x40
    (6.5, 10.0, 12.0, (16.0, True)),    # the stage mounts: 20 would stand out of the 12mm plate
    (2.8, 10.0, 10.0, (12.0, True)),    # the brackets' down M5: the 10mm floor
    (11.8, 10.0, 10.0, (20.0, True)),   # the spoilboard's fix
])
def test_rule_c_on_the_routers_joints(grip, target, cap, want):
    assert derived_length(M5, grip, target, 5.0, cap) == want


def test_nothing_fits_is_none_and_short():
    assert derived_length(M5, 6.0, 10.0, 5.0, 4.0) == (None, True)


def test_an_inch_screw_has_no_metric_length():
    from aicad import catalog
    inch = next(b for b in catalog.bolts() if not b.name.upper().startswith("M"))
    assert derived_length(inch, 3.0, 6.0, 6.0, None) == (None, True)


# --- fixtures -----------------------------------------------------------------------------------------------------

class Block(Part):
    """40 x 40 x 20 under z 0, an M5 tap down its top `depth` deep (None: through)."""
    process = "cnc"
    material = "aluminium_6061"
    depth = 12.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        d = None if self.depth is None else self.depth * mm
        self.taps = (Holes(hole.tapped(M5), d, at=[xyz(x=0 * mm, y=0 * mm)]) if d is not None
                     else Holes(hole.tapped(M5), at=[xyz(x=0 * mm, y=0 * mm)])).through(self.body.top)


class SteelBlock(Block):
    material = "steel"


class Plate(Part):
    """40 x 40 x `t` on z 0, an M5 clearance hole through it."""
    process = "cnc"
    material = "aluminium_6061"
    t = 6.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, self.t * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


def _joint(block=Block, plate=Plate, declare=None, **attrs):
    class J(Assembly):
        def build(self):
            self.block = type("B", (block,), attrs.get("block", {}))()
            self.plate = type("P", (plate,), attrs.get("plate", {}))()

        def checks(self):
            if declare is not None:
                yield declare(self)

    result = build(J(), checks=False)
    assert result.ok, [d.message for d in result.diagnostics]
    return screw_rows(result.built, result.profile)


def test_into_tapped_aluminium_engages_two_d():
    rows, gaps = _joint()
    [r] = rows
    assert (r.screw.name, r.length, r.count, r.source) == ("M5", 16.0, 1, "derived"), r
    assert r.grip == pytest.approx(6.0) and r.engaged == pytest.approx(10.0) and not gaps


def test_into_steel_engages_one_d():
    [r], _ = _joint(block=SteelBlock)
    assert r.length == 12.0 and r.engaged == pytest.approx(6.0), r


def test_a_shallow_blind_tap_takes_the_longest_that_engages_min_engagement_and_says_short():
    [r], gaps = _joint(block={"depth": 8.0})
    assert r.length == 12.0 and r.note.startswith("short: engages 6mm of the 10mm target"), r
    assert not gaps


def test_no_stock_length_is_a_gap_naming_the_shortest_and_how_far_it_bottoms():
    rows, [g] = _joint(block={"depth": 4.0})
    assert not [r for r in rows if r.length is not None]
    assert g.what.startswith("no stock length fits M5 into a 4mm blind tap past a 6mm grip: shortest "), g
    assert "ClipSpec" not in g.fill and "screw_fits" in g.fill, g


def test_a_tap_through_its_part_is_capped_by_its_thickness():
    [r], _ = _joint(block={"depth": None})
    assert r.length == 16.0 and not r.note, r  # 6 + 10 within 6 + 20
    # a through tap in an 8mm part: 6 + 10 would stand out; the longest within 6 + 8 that engages 5
    class Thin(Block):
        depth = None

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
            self.taps = Holes(hole.tapped(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
    [r], _ = _joint(block=Thin)
    assert r.length == 12.0 and r.note.startswith("short"), r


def test_a_counterbored_heads_grip_starts_at_its_seat():
    class Cb(Plate):
        t = 12.0

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 12 * mm)
            self.holes = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]
                               ).through(self.body.top)
    [r], _ = _joint(plate=Cb, block={"depth": 16.0})
    flat, _ = _joint(plate={"t": r.grip}, block={"depth": 16.0})
    assert r.grip < 12.0 and r.length == flat[0].length, (r, flat)


def test_a_declared_screw_fits_wins_and_says_where_it_differs():
    rows, _ = _joint(declare=lambda a: screw_fits(M5, 20 * mm, through=a.plate.holes, into=a.block.taps))
    [r] = rows
    assert (r.length, r.source) == (20.0, "screw_fits") and r.note == "declared 20, derived 16", r


def test_holes_reach_names_empty_are_not_screws():
    class Grid(Block):
        def build(self):
            super().build()
            self.grid = self.taps

    rows, _ = _joint(block=Grid, declare=lambda a: reach(a.plate.holes, empty=[a.block.grid]))
    assert rows == [], rows


def test_one_row_per_joint_and_size_and_fasteners_merge_across_joints():
    rows, _ = _joint()
    [f] = fasteners(rows + rows, [], [])
    assert (f.designation, f.qty, f.source) == ("ISO 4762 M5x16", 2, "derived: grip 6 + engagement 10 (rule C)"), f
    assert f.joints == ["plate–block x 2"], f.joints


# --- clips and the screws parts bring ---------------------------------------------------------------------------

class Clipped(Assembly):
    """One screwed HT_MB4A on a 6061 plate (as W2's `tests/mech/test_w2_bundle.py`), its tap blind in the plate."""

    def build(self):
        self.base = Block()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")


def test_a_clip_mount_records_its_tap_as_a_hole():
    from aicad.parts.clips import MountCut, MountHole

    result = build(Clipped(), checks=False)
    [cut] = [f for f in result.built.children["base"].part._features if isinstance(f, MountCut)]
    h = cut.hole
    assert isinstance(h, MountHole) and h.screw.name == "M3" and h.host == "clipped.base", h
    assert h.point[:2] == pytest.approx((10.0, 10.0)) and h.axis == pytest.approx((0, 0, -1)) and h.drill == 2.5, h


def test_a_clip_with_a_base_gets_a_stock_length_and_one_without_stays_to_suit():
    from aicad.parts.clip_data import clip
    from aicad.parts.clip_rules import bought, mount_plan

    spec = clip("HT_MB4A")
    blind = mount_plan(spec, "screw", None, "cnc", 20.0)  # a screwed clip on a 20mm 6061 wall: a blind M3 tap
    [(_, _, _, why)] = [b for b in bought(spec, blind) if b[0] == "screw"]
    assert "length to suit" in why, why
    [(_, item, _, why)] = [b for b in bought(spec.with_base(1.5 * mm), blind) if b[0] == "screw"]
    # 1.5 + 6 (2·d) = 7.5 within 1.5 + the tap's 6: none; the longest within it engaging 3 is 6, short
    assert item == "M3x6" and "rule C" in why and "short" in why, (item, why)


def test_a_couplers_clamp_screws_and_a_foots_stud_come_with_them():
    from aicad.parts import Coupler, Foot

    class Two(Assembly):
        def build(self):
            self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")  # the router's
            self.foot = Foot("NEWPORT_M_SA2_FT_70")  # the router's: an M6 stud

    result = build(Two(), checks=False)
    got = {(path, s.designation.split(" x")[0], s.qty) for path, s in supplied_rows(result.built)}
    assert {p for p, _, _ in got} == {"two.coupler", "two.foot"}, got
    [(_, coupler, n)] = [g for g in got if g[0] == "two.coupler"]
    assert n == 2 and coupler.startswith("ISO 4762 M3"), got  # its two clamp screws
    [(_, stud, n)] = [g for g in got if g[0] == "two.foot"]
    assert n == 1 and "M6" in stud, got
````

The fixtures are drawn in place, as R2's `tests/reach/test_r2_states.py` draws them. `Box(...).at(x, y, z)` puts a box's bottom centre at that point. Where `mount_plan`'s positional order (`spec, fix, tie, process, wall`) has moved, the implementer follows `aicad help aicad.parts.clip_rules.mount_plan` and keeps the assertions. `spec.with_base(t)` is new: `dataclasses.replace(spec, base=t)`, with its source "given".

Create `tests/test_fuzz_f1_screws.py`:

````python
"""F1 Task 2: rule C's invariants over grips, targets and caps (`ci`: 25 examples; `fuzz`: 1000)."""
from hypothesis import given, strategies as st

from aicad import M3, M4, M5, M6
from aicad.hole.checks import STOCK_MM, derived_length

grips = st.floats(0.0, 60.0, allow_nan=False)
targets = st.floats(1.0, 20.0, allow_nan=False)
caps = st.none() | st.floats(0.5, 40.0, allow_nan=False)
screws = st.sampled_from([M3, M4, M5, M6])


@given(screws, grips, targets, caps)
def test_a_length_is_stock_within_its_cap_and_engages_at_least_least(screw, grip, target, cap):
    least = screw.d.value
    n, short = derived_length(screw, grip, target, least, cap)
    if n is None:
        assert short
        return
    assert n in STOCK_MM
    assert n - grip >= least - 1e-9
    assert cap is None or n - grip <= cap + 1e-9
    assert short == (n - grip < target - 1e-9)


@given(screws, grips, targets, caps)
def test_not_short_is_the_shortest_that_reaches_the_target(screw, grip, target, cap):
    n, short = derived_length(screw, grip, target, screw.d.value, cap)
    if n is not None and not short:
        assert not [L for L in STOCK_MM if L < n and L - grip >= target - 1e-9 and (cap is None or L - grip <= cap)]


@given(screws, grips, targets, caps)
def test_short_is_the_longest_within_the_cap(screw, grip, target, cap):
    least = screw.d.value
    n, short = derived_length(screw, grip, target, least, cap)
    if n is not None and short:
        assert not [L for L in STOCK_MM if L > n and L - grip >= least and (cap is None or L - grip <= cap + 1e-9)]


@given(screws, grips, targets, st.floats(0.5, 40.0))
def test_a_deeper_cap_never_shortens_the_screw(screw, grip, target, cap):
    a, _ = derived_length(screw, grip, target, screw.d.value, cap)
    b, _ = derived_length(screw, grip, target, screw.d.value, cap + 5.0)
    assert a is None or (b is not None and b >= a)
````

- [ ] **Step 2: Run them and see them fail.**

```
uv run pytest tests/test_f1_screws.py tests/test_fuzz_f1_screws.py -q -p no:randomly
```
Expected: `ImportError: cannot import name 'derived_length' from 'aicad.hole.checks'`.

- [ ] **Step 3: Implement.**

`src/aicad/hole/checks.py`, beside `fitting_length`:

```python
def derived_length(screw, grip: float, target: float, least: float, cap: float | None) -> tuple[float | None, bool]:
    """F1 rule C (spec §1.3, the feasibility study §4): `(length, short)`. The shortest stock length engaging `target`
    past `grip` within `cap` (a blind floor, a through tap's part; None: no limit); else the longest within `cap` that
    engages `least` (`min_engagement`), short; else `(None, True)`: nothing fits."""
    n = fitting_length(screw, grip, target, cap)
    if n is not None:
        return n, False
    if not screw.name.upper().startswith("M"):
        return None, True
    fits = [float(L) for L in STOCK_MM if L - grip >= least - 1e-9 and (cap is None or L - grip <= cap + 1e-9)]
    return (fits[-1], True) if fits else (None, True)
```

`src/aicad/kernel/fab_screws.py` ports the study's `screws.py`:
- `mouth_of` is the prototype's function as written.
- `_target(node, s, profile) -> (target, least, cap, kind)` is `derive`'s first half:
  - `kind` is `into.spec.purpose`;
  - `least = min_engagement(into.spec)[0].value`;
  - into a tap in a part whose `material_of(b.part, profile)` starts with `"aluminium"`, `target = max(least, ENGAGE_ALU.value * d)`, otherwise `target = least`;
  - `cap` is the thread length or depth, else `through_depth_of(b, into, profile)` for a tap.
- **`_grip(node, s)`** is `along - bearing_depth(s.through.spec, s.screw)`, as in the prototype.
- **`screw_rows(root, profile)`:**
  1. `g = Graph(view(root))`, and `empties = [d for node in _walk(root) for d in _declare(node, quiet)[0] if isinstance(d, Reach) and d.empty]`.
  2. Each `s` in `g.all_screws` that no `states._empty(s, d)` covers goes through `_derive` (rule C, or the prototype's nut-trap and nut-beyond branches).
  3. `declared_for` (prototype) overrides the length, with the note `"declared {d}, derived {n}"` where they differ.
  4. Group by `(s.a, s.b, s.screw.name, length, head)` into `ScrewRow`s, counting each.
  5. A screw with `None` gives a `Gap(where="<a>–<b>", what="no stock length fits M5 into a 4mm blind tap past a 6mm grip: shortest 10 (bottoms by 0)", fill="a deeper tap, a thinner clamped part, or screw_fits(M5, <length>, through=..., into=...) for a length you choose")`.

  The rows come out in graph order, which is deterministic.
- **`clip_screws(root)`:** for each clip in the tree (`clips.is_clip`), `bought(spec, plan)`'s screw items, with the `MountHole` beside them.
- **`supplied_rows(root)`:** `(path, s)` for each bought leaf's `spec.supplied()`.
- **`fasteners(rows, clips, supplied)`:**
  - merge by `(standard, size, length, head)`, where `standard` is `ISO 4762` for a socket head and `ISO 10642` for a flat head (from `catalog.Bolt.head`);
  - nuts (ISO 4032) from nut traps and nuts beyond, inserts from `insert` holes, T-nuts from the clips' `bought` kinds;
  - always a `washers: 0, none in the model` row when there are none.

`ClipSpec.base` (`clip_data.py`) is a field with default `None`, plus `with_base(t)`. `clip_rules.bought`, where `spec.base` is set and `plan.thread` has a most: `derived_length(screw, base, lo, lo_least, hi)`. The words are "{n}mm under its head by rule C: the {base}mm base ({source}) + {lo}mm into {words}". Without a base, the text is as today.

`kernel.clips.mount_hole(built, clip)` reads the mount's plan and seat from the build (Task 2's review: the cut writes nothing into the recorded `MountCut`). Its `point` and `axis` are in the host's frame, the same frame and figures `MountCut` uses to cut its tap, so the study's 8 rows read back exactly.

`_BoughtIn.supplied()` returns `()`. `CouplerSpec.supplied()` returns `(Supplied(f"ISO 4762 {self.set_screw.name}x{len}", 2, "the clamp screws, supplied with the coupler", self.sources()[0]),)` when `self.clamped`, the length from the spec where published, else `"length as supplied"`. `FootSpec.supplied()` returns its stud.

`diagnostics.py`:
- `"fab-screw-length"` in `ALLOWABLE`, with its comment;
- `PACK_CODES = frozenset({"fab-screw-length", "unlisted-hole", "fab-rail-end"})`. Tasks 6 and 7 add their codes to `ALLOWABLE` then. Here the set is declared whole, and `test_codes` reads only the registered ones.

Main spec §4.2 gains `fab-screw-length` with one line.

- [ ] **Step 4: Run them and see them pass.**

```
uv run pytest tests/test_f1_screws.py tests/test_fuzz_f1_screws.py tests/test_codes.py tests/test_meta.py tests/parts/test_w2_clips.py tests/test_hole_checks.py tests/kernel/test_m2d_lints.py -q -p no:randomly
```
Expected: all pass. `test_w2_clips.py` must not change: a clip with no `base=` writes today's words.

- [ ] **Step 5: Check the router against the study, as a scratch script.** Run `uv run python tools/quiet.py <scratch>/screws_router.py`, which builds the router with `checks=False` and prints `fasteners(...)`. Expected:
  - 256 graph screws;
  - M3x10 ×96, M3x12 ×48, M5x16 ×20, M5x20 ×16, M6x40 ×18;
  - the 8 clip screws "length to suit" (GAP);
  - the couplers' 6 clamp screws and the feet's 5 studs "comes with";
  - every row agreeing with its `screw_fits` (no "declared … derived" note).

  Any difference is a bug here, not in the router. Task 11 pins it.

- [ ] **Step 6: Commit.**

```
git add src/aicad/hole/checks.py src/aicad/kernel/fab_screws.py src/aicad/parts/clip_data.py src/aicad/parts/clip_rules.py src/aicad/parts/clips.py src/aicad/parts/data.py src/aicad/parts/drive_data.py src/aicad/parts/ballscrews.py src/aicad/core/part.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/test_f1_screws.py tests/test_fuzz_f1_screws.py tests/kernel/test_m2d_lints.py
git commit -m "F1 Task 2: every screw's length by rule C, counted from the graph, clip mount holes, supplied screws

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01FV1bWinbRH5B1Mre16uatX"
```

### Task 3: The shop frame and one file per made part (model: sonnet)

Spec §2.1; Decisions 11 and 14. Each made part is turned into its shop frame:
- its blank's thickness (the least side, as `cnc-stock` sorts it) on Z;
- the long side on X;
- +Z the first setup on the thickness axis (`cnc_brep.setup_cover` over `reached`);
- its least corner at the origin.

`Part.shop_frame = ("+y", "+x")` overrides it: the part's own face that looks up, then its own long side. The frame is used three times: by the STEP here, by the BOM's `stock` and `frame` (Task 4), and by the hole table (Task 6).

`write_parts` writes the following, where `<id>` comes from the ids Task 4 makes (here, a stub mapping path → `P01`…):
- `parts/<id>-<path>.step` for every cnc or `shop = "self"` part;
- `parts/<id>-<path>.stl` and `.3mf` for every fdm part, in print pose, as `--each` writes them today.

**Files:**
- Create: `src/aicad/kernel/shop_frame.py`.
- Modify:
  - `src/aicad/core/part.py`: the class attributes `designation`, `sku`, `own_row`, `shop_frame`, each settable as a constructor keyword the way `Carriage(preload=)` is (an instance attribute only when it differs from the class's);
  - `src/aicad/check_cache.py`: the four attributes are plain values, so the part's state already keys them; a test pins it;
  - `src/aicad/kernel/export.py`: `_stl`, `_3mf` and `_step` reused, nothing changed.
- Create (tests): `tests/test_f1_shop_frame.py`, `tests/test_fuzz_f1_shop_frame.py`.
- Run also: `tests/test_export.py`, `tests/kernel/test_r2_cnc_brep.py`, `tests/test_check_cache.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* `cnc_rules.stock_for`, `cnc_brep.read`, `reached`, `setup_cover`, `AXES`, `AXIS_NAMES`; `export.print_trsf`, `_stl`, `_3mf`, `_step`, `_quiet`, `_step_settings`, `STEP_TIME_STAMP`; `process_of`, `shop_of`.
- *Produces:*
  - `ShopFrame(rotation: tuple[tuple[float, ...], ...], shift: tuple[float, float, float], size: tuple[float, float, float], up: str, long: str)`, frozen, with `.trsf() -> gp_Trsf` and `.apply(point) -> tuple`;
  - `shop_frame(node: Built, profile) -> ShopFrame`;
  - `write_parts(root: Built, ids: dict[str, str], out: Path, profile) -> list[tuple[str, str, Path]]`, giving `(id, path, file)` in tree order.

- [ ] **Step 1: Write the failing tests.**

Create `tests/test_f1_shop_frame.py`:

````python
"""F1 Task 3 (spec §2.1): the shop frame (thickness on Z, the long side on X, the first setup's face up, the least
corner at the origin), its override, and one file per made part written in it."""
import numpy as np
import pytest

from aicad import M5, Assembly, Box, Holes, Part, build, hole, mm, xyz
from aicad.kernel.shop_frame import shop_frame, write_parts


class Upright(Part):
    """50 (x) by 10 (y) by 40 (z): its thickness along y, two M5 taps into its -y face's back from +y."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(50 * mm, 10 * mm, 40 * mm).at(100 * mm, 30 * mm, 5 * mm)  # placed off the origin
        self.taps = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=-10 * mm, z=10 * mm), xyz(x=10 * mm, z=10 * mm)]
                          ).through(self.body.back)


class Turned(Upright):
    shop_frame = ("-y", "+z")


class Printed(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)


class Kit(Assembly):
    def build(self):
        self.upright = Upright()
        self.printed = Printed()


def _built(cls):
    class A(Assembly):
        def build(self):
            self.p = cls()

    r = build(A(), checks=False)
    return r.built.children["p"], r.profile


def test_thickness_on_z_long_side_on_x_least_corner_at_the_origin():
    node, profile = _built(Upright)
    f = shop_frame(node, profile)
    assert f.size == pytest.approx((50.0, 40.0, 10.0)), f
    r = np.array(f.rotation)
    assert np.allclose(r @ r.T, np.eye(3)) and np.linalg.det(r) == pytest.approx(1.0)
    lo = np.array([f.apply(c) for c in _corners(node)]).min(axis=0)
    assert lo == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)


def test_the_tapped_face_looks_up():
    node, profile = _built(Upright)
    f = shop_frame(node, profile)
    assert f.up == "+y", f  # its taps go in from +y: the one setup, so +y is the face that looks up


def test_the_override_names_the_face_up_and_the_long_side():
    node, profile = _built(Turned)
    f = shop_frame(node, profile)
    assert (f.up, f.long) == ("-y", "+z") and f.size == pytest.approx((40.0, 50.0, 10.0)), f


def test_a_bad_override_is_refused_naming_the_six_faces():
    class Bad(Upright):
        shop_frame = ("+y", "+y")

    node, profile = _built(Bad)
    with pytest.raises(Exception) as err:
        shop_frame(node, profile)
    assert getattr(err.value, "code", None) == "bad-check-args"
    assert 'shop_frame=("+z", "+x")' in str(err.value) and "two different axes" in str(err.value)


def test_files_one_per_made_part_in_the_shop_frame(tmp_path):
    r = build(Kit(), checks=False)
    written = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path, r.profile)
    names = sorted(p.name for _, _, p in written)
    assert names == ["P01-upright.step", "P02-printed.3mf", "P02-printed.stl"], names
    lo, hi = _step_box(tmp_path / "P01-upright.step")
    assert lo == pytest.approx((0, 0, 0), abs=1e-6) and hi == pytest.approx((50, 40, 10), abs=1e-6)


def test_the_step_is_byte_identical_twice(tmp_path):
    r = build(Kit(), checks=False)
    a = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path / "a", r.profile)
    b = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path / "b", r.profile)
    assert [p.read_bytes() for _, _, p in a] == [p.read_bytes() for _, _, p in b]


def test_a_square_blank_breaks_ties_by_the_parts_own_axes():
    class Square(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 8 * mm)

    node, profile = _built(Square)
    f = shop_frame(node, profile)
    assert f.long == "+x" and f.size == pytest.approx((30.0, 30.0, 8.0)), f


def test_the_attributes_key_the_build_cache(tmp_path):
    from aicad.cache import BuildCache

    def key(part):
        class A(Assembly):
            def build(self):
                self.p = part

        return build(A(), checks=False, cache=BuildCache(tmp_path)).built.children["p"].key

    assert key(Upright()) != key(Upright(shop_frame=("-y", "+z")))
    assert key(Upright()) == key(Upright(shop_frame=None))  # the class's own value: no instance state


def _corners(node):
    from aicad.kernel.shop_frame import _box_corners
    return _box_corners(node.local_body.shape)


def _step_box(path):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.STEPControl import STEPControl_Reader
    rd = STEPControl_Reader()
    rd.ReadFile(str(path))
    rd.TransferRoots()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(rd.OneShape(), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()  # OCP 8.0.1: Bnd_Box.Get() is unbound (the study's pitfall 4)
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())

````

Create `tests/test_fuzz_f1_shop_frame.py`:

````python
"""F1 Task 3: the shop frame over boxes of any proportion drawn in any of the part's axis orders."""
import itertools

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kernel.shop_frame import _box_corners, shop_frame

sides = st.floats(2.0, 200.0, allow_nan=False)
orders = st.sampled_from(list(itertools.permutations(range(3))))


@settings(deadline=None)
@given(sides, sides, sides, orders)
def test_x_is_longest_z_is_least_and_the_box_lands_at_the_origin(a, b, c, order):
    dims = [(a, b, c)[i] for i in order]

    class P(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(dims[0] * mm, dims[1] * mm, dims[2] * mm)

    class A(Assembly):
        def build(self):
            self.p = P()

    r = build(A(), checks=False)
    node = r.built.children["p"]
    f = shop_frame(node, r.profile)
    x, y, z = f.size
    assert x >= y - 1e-6 and z <= y + 1e-6 and sorted(f.size) == pytest.approx(sorted(dims), abs=1e-6)
    pts = np.array([f.apply(p) for p in _box_corners(node.local_body.shape)])
    assert pts.min(axis=0) == pytest.approx((0, 0, 0), abs=1e-6)
    assert pts.max(axis=0) == pytest.approx(f.size, abs=1e-6)
    assert np.linalg.det(np.array(f.rotation)) == pytest.approx(1.0)
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_shop_frame.py tests/test_fuzz_f1_shop_frame.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.kernel.shop_frame'`.

- [ ] **Step 3: Implement.** `kernel/shop_frame.py`:

```python
"""F1 spec §2.1: a made part's shop frame (its blank's thickness on Z, the long side on X, its first setup's face
up, its least corner at the origin), and one file per made part written in it. Kernel."""
from dataclasses import dataclass
from pathlib import Path

AXIS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


@dataclass(frozen=True)
class ShopFrame:
    rotation: tuple   # 3x3, rows the shop's X, Y, Z in the part's own axes
    shift: tuple      # added after the turn: the least corner to the origin
    size: tuple       # (X, Y, Z) mm, the blank before allowance
    up: str           # the part's own face that looks +Z ("+y")
    long: str         # the part's own axis along X ("+x")

    def apply(self, p) -> tuple: ...   # R·p + shift
    def trsf(self): ...                # gp_Trsf of the same, for BRepBuilderAPI_Transform


def shop_frame(node, profile) -> ShopFrame:
    """`Part.shop_frame` when set (refused unless two different axes, naming the six), else: the box's least side's
    axis, signed by the first setup on it (`setup_cover` of `reached` over `cnc_brep.read(node)`'s faces; neither
    reached: +), up; the longest of the other two along X (ties: the part's x, then y, then z), +; Y = Z × X."""


def write_parts(root, ids, out: Path, profile) -> list:
    """Each cnc or `shop = "self"` part's local body turned by its frame to `<id>-<short path>.step` (`_step` under
    `_quiet` and `_step_settings`, named `<id> <designation>`); each fdm part's `.stl` and `.3mf` (`_stl`, `_3mf`,
    print pose as `--each`). The short path is the path below the root (`y.bed`). Tree order."""
```

`_box_corners(shape)` gives the eight corners of `BRepBndLib.AddOptimal_s`'s box, through `CornerMin` and `CornerMax`.

The setup reading for "up" is the face-reaching sets the `cnc-setups` lint uses, so a part's +Z is the face its first setup machines. Where `setup_cover` covers the thickness axis from both sides, `+` comes first, as `AXES` orders it.

`Part` (`core/part.py`) gains the four class attributes after `shop`:
- `designation: str | None = None`;
- `sku: str | None = None`;
- `own_row: bool = False`;
- `shop_frame: tuple | None = None`.

`Part.__init__` pops the four keywords and sets each as an instance attribute only when it differs from the class's, as `Carriage(preload=)` does.

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_shop_frame.py tests/test_fuzz_f1_shop_frame.py tests/test_export.py tests/kernel/test_r2_cnc_brep.py tests/test_check_cache.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The router, as a scratch script.** Write the 20 machined parts' files into the scratchpad. Expected:
  - every file's box starts at 0, 0, 0;
  - the Y motor plate reads `40 x 50 x 12`, not the probe's `40 x 45 x 50`, its stock lint's own sorted size;
  - the spoilboard is a `self` part with a frame;
  - under 10s for all 20.

- [ ] **Step 6: Commit.** Use the same commit message form as Task 2: `F1 Task 3: the shop frame and one file per made part`, with the two attribution lines.

---

### Task 4: The BOM: rows, ids, grouping across the tree, `buy`, supplied rows, CSV, MD and JSON (model: sonnet)

Spec §1, §1.1, §1.2; Decisions 1, 10 to 13. The BOM reads the built tree and makes four kinds of row:
- **made parts**, one row per `_same_body` class across the whole tree, unless `own_row`, each with its shop-frame blank from Task 3;
- **bought parts**, one row per spec name, a bought part with a `length` row per length;
- **fasteners**, Task 2's;
- **stock by length**, rails, ball screws, extrusions, chains and cables, which Task 7 fills with their ends.

`buy(...)` rows are declared in `checks()` as records. The `aicad.fab` package is created here, and pure.

**Files:**
- Create: `src/aicad/fab/__init__.py`, `src/aicad/fab/declare.py` (`Record`, `Buy`, `buy`), `src/aicad/fab/bom.py`, `src/aicad/kernel/fab_bom.py`.
- Modify:
  - `src/aicad/kernel/measure.py`: `_declare` keeps `Record`s apart (not `not-a-check`), and `records_of(node)` is new;
  - `src/aicad/__init__.py`: `buy` in `_LAZY` and `__all__`, under a "fab" group;
  - `tests/test_meta.py`: `PURE` gains `"aicad.fab"`;
  - `src/aicad/core/part.py`: `supplied_with`, if Task 2 did not add it.
- Create (tests): `tests/test_f1_bom.py`, `tests/test_fuzz_f1_bom.py`.
- Tests, edited: `tests/test_meta.py` (`PURE` gains `aicad.fab`: the new pure package).
- Run also: `tests/test_checks.py`, `tests/test_check_cache.py`, `tests/test_api.py`, `tests/test_f1_screws.py`, `tests/test_f1_shop_frame.py`.

**Interfaces:**
- *Consumes:* Task 2's `screw_rows`, `fasteners`, `clip_screws`, `supplied_rows`; Task 3's `shop_frame`; `export._same_body`, `pieces`; `process_of`, `material_of`, `shop_of`; `cnc_rules.stock_for`; `_BoughtIn.sources()`.
- *Produces:*
  - `aicad.fab.declare`:
    - `class Record` (a marker base with `source`);
    - `Buy(designation, qty, unit, why, source)`, frozen;
    - `buy(designation, qty, *, unit="each", why, source=None) -> Buy`. It refuses a missing `why` and a qty that is not over 0 (`bad-check-args`, the fix named), and is valid only inside `checks()` (`_CHECKING`).
  - `aicad.fab.bom`:
    - `Row(id, kind, designation, qty, unit, process, material, stock, file, used_on, source, note="", comes_with=None, frame=None)`, frozen, where `kind` is `"made"`, `"bought"`, `"fastener"` or `"stock"`;
    - `ids(rows) -> list[Row]`: P, B, F and C numbered by order, two digits, three past 99;
    - `bom_csv(rows) -> str`, `bom_md(rows, head) -> str`, `bom_json(rows, head) -> str` (sorted keys, two-space indent).
  - `kernel.measure.records_of(node) -> list[Record]`.
  - `kernel.fab_bom.bom_rows(result, profile) -> tuple[list[Row], list[Gap]]`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_bom.py`:

````python
"""F1 Task 4 (spec §1): the BOM's rows, ids and sources; alike parts grouped across the tree; buy(); the screws and
sub-parts a bought part comes with; CSV, Markdown and JSON."""
import csv
import io
import json

import pytest

from aicad import M5, Assembly, Box, Holes, Part, Pose, build, buy, hole, mm, screw_fits, xyz
from aicad.fab.bom import Row, bom_csv, bom_json, bom_md, ids
from aicad.kernel.fab_bom import bom_rows
from aicad.parts import Rail


class Cap(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 8 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class OtherCap(Cap):  # another class, the same body: grouped (spec §1.1, "across patterns and classes")
    pass


class Shim(Cap):
    own_row = True


class Kit(Assembly):
    def build(self):
        self.cap_a = Cap().at(0 * mm, 0 * mm, 0 * mm)
        self.cap_b = OtherCap().at(50 * mm, 0 * mm, 0 * mm)
        self.shim = Shim().at(100 * mm, 0 * mm, 0 * mm)
        self.rails = Rail("MGN12", 200 * mm).at_each([Pose(0 * mm, y * mm, 40 * mm) for y in (-40, 40)])

    def checks(self):
        yield buy("Mean Well LRS-350-24", 1, why="the 24V supply")
        yield buy("Loctite 243", 10, unit="ml", why="the BK10 lock nuts", source="https://www.loctite.com/")


@pytest.fixture(scope="module")
def kit():
    r = build(Kit(), checks=False)
    assert r.ok
    return r


def test_alike_parts_across_classes_are_one_row_and_own_row_keeps_its_own(kit):
    rows, _ = bom_rows(kit, kit.profile)
    made = [r for r in rows if r.kind == "made"]
    assert [(r.qty, r.used_on) for r in made] == [(2, "cap_a, cap_b"), (1, "shim")], made


def test_ids_by_kind_in_tree_order(kit):
    rows, _ = bom_rows(kit, kit.profile)
    assert [r.id for r in rows if r.kind == "made"] == ["P01", "P02"]
    bought = [(r.id, r.designation, r.source) for r in rows if r.kind == "bought"]
    assert bought[-2:] == [("B02", "Mean Well LRS-350-24", "declared"), ("B03", "Loctite 243", "declared")], bought


def test_a_bought_row_carries_its_spec_and_its_source(kit):
    rows, _ = bom_rows(kit, kit.profile)
    [rail] = [r for r in rows if r.kind == "stock" and r.designation.startswith("MGN12")]
    assert (rail.designation, rail.qty, rail.unit) == ("MGN12 rail 200mm", 2, "each"), rail
    assert rail.source.startswith("http"), rail  # RailSpec's own Source


def test_a_made_rows_stock_is_its_blank_in_the_shop_frame(kit):
    rows, _ = bom_rows(kit, kit.profile)
    [cap] = [r for r in rows if r.id == "P01"]
    assert cap.stock.startswith("30 x 20 x 8 mm") and cap.process == "cnc" and cap.material == "6061", cap
    assert cap.frame["rotation"] and len(cap.frame["shift"]) == 3


def test_buy_refuses_without_why_and_names_the_fix():
    class Bad(Assembly):
        def build(self):
            self.cap = Cap()

        def checks(self):
            yield buy("PSU", 1, why="")

    r = build(Bad(), checks=False)
    with pytest.raises(Exception) as err:
        bom_rows(r, r.profile)
    assert 'buy("PSU", 1, why="what it is for")' in str(err.value), err.value


def test_records_are_not_checks():
    class A(Kit):
        def checks(self):
            yield from super().checks()
            yield screw_fits(M5, 16 * mm, through=self.cap_a.holes, into=self.cap_b.holes)

    r = build(A())
    assert [c.name for c in r.checks if c.name.startswith("buy")] == []
    assert len([c for c in r.checks if c.name.startswith("screw_fits")]) == 1


def test_three_formats_hold_the_same_rows(kit):
    rows, _ = bom_rows(kit, kit.profile)
    table = list(csv.DictReader(io.StringIO(bom_csv(rows))))
    assert [t["id"] for t in table] == [r.id for r in rows]
    assert list(table[0]) == ["id", "designation", "qty", "unit", "process", "material", "stock", "file",
                              "used on", "source", "note", "comes with"]
    data = json.loads(bom_json(rows, {"sha": "x"}))
    assert [d["id"] for d in data["rows"]] == [r.id for r in rows]
    md = bom_md(rows, {"sha": "x"})
    assert "| P01 |" in md and "## Fasteners" in md and "washers: 0, none in the model" in md


def test_a_fastener_section_is_never_empty():
    class Bare(Assembly):
        def build(self):
            self.cap = Cap()

    r = build(Bare(), checks=False)
    rows, _ = bom_rows(r, r.profile)
    assert [r.designation for r in rows if r.kind == "fastener"] == ["screws: 0, none in the model",
                                                                     "washers: 0, none in the model"], rows
````

Create `tests/test_fuzz_f1_bom.py`. It is pure, over `Row`s:

````python
"""F1 Task 4: ids and the three formats over any rows."""
import csv
import io
import json

from hypothesis import given, strategies as st

from aicad.fab.bom import Row, bom_csv, bom_json, ids

text = st.text(st.characters(blacklist_categories=("Cs",)), max_size=30)
rows = st.lists(st.builds(Row, id=st.just(""), kind=st.sampled_from(["made", "bought", "fastener", "stock"]),
                          designation=text, qty=st.integers(1, 500), unit=st.sampled_from(["each", "m", "ml"]),
                          process=text, material=text, stock=text, file=text, used_on=text, source=text),
                max_size=40)


@given(rows)
def test_ids_are_unique_and_prefixed_by_kind_in_order(rs):
    out = ids(rs)
    assert len({r.id for r in out}) == len(out)
    for r in out:
        assert r.id[0] == {"made": "P", "bought": "B", "fastener": "F", "stock": "C"}[r.kind]
    for k in "PBFC":
        mine = [int(r.id[1:]) for r in out if r.id[0] == k]
        assert mine == list(range(1, len(mine) + 1))


@given(rows)
def test_csv_and_json_round_trip(rs):
    out = ids(rs)
    back = list(csv.DictReader(io.StringIO(bom_csv(out))))
    assert [(b["id"], b["designation"], int(b["qty"])) for b in back] == [(r.id, r.designation, r.qty) for r in out]
    data = json.loads(bom_json(out, {}))
    assert [d["designation"] for d in data["rows"]] == [r.designation for r in out]
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_bom.py tests/test_fuzz_f1_bom.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'buy' from 'aicad'`.

- [ ] **Step 3: Implement.**

**`aicad.fab.declare`:**
- `class Record` has `source: str | None` (the caller's line).
- `Buy` is a frozen dataclass subclassing it.
- `buy()` validates through `aicad.checks._CHECKING` (outside `checks()`: `bad-check-args`, "buy(...) goes in checks()"). It refuses an empty `why`, with the fix spelled `buy("PSU", 1, why="what it is for")`.

**`measure._declare`:** where it now raises `not-a-check` for a non-`Declaration`, an `isinstance(decl, Record)` is skipped instead. `records_of(node)` is:

```python
def records_of(node: Built) -> list:
    """F1: the records (`aicad.fab.declare.Record`: buy, step_note) `node`'s checks() yields, in order; its checks
    are not run. A failing checks() is the build's to report: here its records before the failure are kept."""
    from aicad.checks import _CHECKING
    from aicad.fab.declare import Record
    token = _CHECKING.set(node.part)
    try:
        out = []
        try:
            for d in node.part.checks() or ():
                if isinstance(d, Record):
                    out.append(d)
        except Exception:  # noqa: BLE001 - the build reported it
            pass
        return out
    finally:
        _CHECKING.reset(token)
```

**`kernel.fab_bom.bom_rows`:**
1. Walk `result.built`'s leaves in tree order.
2. For each made leaf (process cnc or fdm, or shop self), find the first group whose representative passes `_same_body(rep, leaf)` and whose `own_row` is false on both; otherwise start a group.
3. Bought leaves (`process == "none"`) group by `designation`: the spec's `model` or `name`, plus `f" rail {L:g}mm"` and the like for a part with a `length`. Those go to the "stock" kind with Task 7's ends.
4. Then add the `buy` records (walk `records_of`), Task 2's fasteners (as F rows, with sources), and the "comes with" rows (kind `fastener`, `comes_with` the host's id).
5. Number the rows with `ids`.

Each made row's `stock` is `f"{X:g} x {Y:g} x {Z:g} mm, {how}"`, where `how` is from `stock_for(Z)`. Its `frame` is `{"rotation": ..., "shift": ...}` from Task 3, and its `file` is `parts/<id>-<path>.step` (or `.stl`). The made rows' designation is `Part.designation`, else the short path of the group's first instance.

**`bom_md`** has these sections:
- Made parts;
- Bought parts;
- Fasteners, with "comes with" apart;
- Stock by length;
- `buy`.

Each is a GitHub table, the head line stating the build's SHA, its `aicad --version` and "every row's source is in its last column".

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_bom.py tests/test_fuzz_f1_bom.py tests/test_checks.py tests/test_check_cache.py tests/test_api.py tests/test_meta.py tests/test_f1_screws.py tests/test_f1_shop_frame.py -q -p no:randomly`. Expected: all pass. `test_api` gains `buy` in its listing only if it pins `__all__`. If it does, that edit is listed here with its reason, "a new public name".

- [ ] **Step 5: Commit.** `F1 Task 4: the BOM: rows, ids, grouping across the tree, buy, three formats`, with the attribution lines.

---

### Task 5: The XCAF assembly STEP, canonical bytes and OCCT-065 to 068 (model: opus)

Spec §2.2; the changes after the feasibility study, item 4; the study §2; Decisions 15 and 16. `fab/<root>.step` is written through `STEPCAFControl_Writer`:
- a product per sub-assembly and per `_same_body` class, named `<id> <designation>`;
- an instance per placement, named by its path, its location relative to its parent;
- a colour per process, in sRGB.

Its bytes are reproducible across processes because the NAUO ids are renumbered in model order and the colour block is written canonically. A read-back (`STEPCAFControl_Reader`) is the test, since FreeCAD is not in CI.

This is a port. `build_doc`, `write` and `read_back` come from the study's `xcaf.py`, and `canonical_tail` from `canon.py`. Three things change in the port:
- the designation comes from Task 4's rows, with the id;
- the colours come from Decision 15;
- every OCP call stays inside `kernel/xcaf.py`, and the text work (`canonical_tail`, `renumber_nauo`) is pure, in `aicad.fab.canon`.

**Files:**
- Create: `src/aicad/kernel/xcaf.py`, `src/aicad/fab/canon.py`.
- Create (OCCT): `tests/occt/test_occt_065.py` to `test_occt_068.py`.
- Modify: `docs/superpowers/occt-issues.md` (four entries and their Index rows).
- Create (tests): `tests/test_f1_xcaf.py`, `tests/test_fuzz_f1_xcaf.py`.
- Run also: `tests/test_export.py`, `tests/occt/test_occt_037.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:*
  - `export._same_body`, `_quiet`, `_step_settings`, `STEP_TIME_STAMP`;
  - `Built.placement`, `.local_body`, `.children`, `part.kind`;
  - `process_of`;
  - Task 4's `Row` (the id and designation per path).
- *Produces:*
  - `COLOURS = {"cnc": "#4A78A8", "self": "#4A78A8", "fdm": "#E8892B", "none": "#9A9A9A", "cable": "#202020"}`;
  - `XcafStats(products, assemblies, instances, shared, seconds)`;
  - `write_xcaf(root: Built, names: dict[str, str], path: Path, profile) -> XcafStats`, where `names` maps each path to `<id> <designation>`;
  - `Tree(name, product, location, children)` and `read_back(path) -> Tree`;
  - `aicad.fab.canon.canonical_tail(text: str) -> str` and `renumber_nauo(text: str) -> str`.

- [ ] **Step 1: Find the OCCT behaviours and write their repros first.** Each is a pure-OCP file in the form of `tests/occt/test_occt_063.py`, with `ENTRY`, `GUARD`, `occt_version()`, and a failure message saying the bug "appears fixed: remove the guard and update the entry". Each asserts today's wrong behaviour.
  - **`test_occt_065.py`, the NAUO counter.** One two-box XCAF assembly is written twice in one process with `STEPCAFControl_Writer`. The two files differ only in `NEXT_ASSEMBLY_USAGE_OCCURRENCE('<n>'`: the first id is greater on the second write. `GUARD = "aicad.fab.canon.renumber_nauo"`.
  - **`test_occt_066.py`, the colour block's order.** The same assembly with two coloured products is written in two subprocesses (`subprocess.run([sys.executable, "-c", SCRIPT])`). The texts are equal up to the first `STYLED_ITEM`, and differ after it at least once in 5 tries. If 5 runs agree, the test skips with "not reproduced in 5 runs (pointer order)". `GUARD = "aicad.fab.canon.canonical_tail"`.
  - **`test_occt_067.py`, colours on a compound.** A compound of two solids is added as one product with `XCAFDoc_ColorGen`, written and read back. `ColorTool.GetColor(shape, XCAFDoc_ColorGen, c)` on the read-back shape is False, which is the cables' case. First, investigate (Step 4): if setting the colour on each sub-solid's label reads back, the entry is aicad-level. Write it as "(aicad-level: a colour on a compound's product is not inherited by its sub-shapes on read-back)", with the guard in `kernel/xcaf.py`'s `_colour_leaves`.
  - **`test_occt_068.py`, the OCP 8.0.1 bindings.** `hasattr(OCP.TDF, "TDF_LabelSequence")` is False. `XCAFDoc_ColorTool.GetColor` with a `TDF_Label` first argument raises `TypeError`. `GUARD = "kernel/xcaf.py imports Sequence_TDF_Label from OCP.OCP.collections and reads colours by shape"`.

  Each entry in `occt-issues.md` follows OCCT-037's form, with these fields:
  - Operation / API;
  - Class;
  - Symptom;
  - Trigger: F1 Task 5 and the study §2's pitfall numbers;
  - aicad's handling;
  - Status;
  - Found;
  - Upstream: no;
  - Repro test.

  Each also gets its Index row.

- [ ] **Step 2: Write the failing tests.** Create `tests/test_f1_xcaf.py`:

````python
"""F1 Task 5 (spec §2.2): the XCAF assembly STEP: its tree, product per definition and instance per placement,
names, colours by process, placements against the build, and identical bytes from two processes."""
import subprocess
import sys
import textwrap

import pytest

from aicad import Assembly, Box, Part, Pose, build, mm
from aicad.kernel.xcaf import COLOURS, read_back, write_xcaf


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)


class Bought(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(8 * mm, 8 * mm, 8 * mm)


class Sub(Assembly):
    def build(self):
        self.blocks = Block().at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 30, 60)])
        self.cube = Bought().at(0 * mm, 20 * mm, 0 * mm)


class Top(Assembly):
    def build(self):
        self.a = Sub()
        self.b = Sub().at(0 * mm, 100 * mm, 0 * mm).turned(z=90)
        self.plate = Block().at(0 * mm, 0 * mm, -10 * mm)


@pytest.fixture(scope="module")
def top():
    r = build(Top(), checks=False)
    assert r.ok
    return r


def _names(r):
    return {path: ("B01 CUBE8" if path.endswith("cube") else "P01 Block") for path in _leaves(r.built)}


def test_one_product_per_definition_one_instance_per_placement(top, tmp_path):
    stats = write_xcaf(top.built, _names(top), tmp_path / "top.step", top.profile)
    assert (stats.products, stats.assemblies) == (2, 3)  # Block (7 alike), the cube; top, a, b (Sub twice: two)
    assert stats.instances == 2 + 1 + 2 * (3 + 1)


def test_it_reads_back_with_its_tree_names_and_placements(top, tmp_path):
    path = tmp_path / "top.step"
    write_xcaf(top.built, _names(top), path, top.profile)
    tree = read_back(path)
    assert tree.name.startswith("Top")
    paths = {n.name: n for n in tree.walk()}
    assert {"top.a", "top.b", "top.plate", "top.a.blocks[0]", "top.b.cube"} <= set(paths)
    for node in _leaf_nodes(top.built):
        got = paths[node.part.path].world
        assert _err(got, node.placement) < 1e-9, node.part.path  # the study: 7e-28mm
    assert paths["top.a.blocks[1]"].product == "P01 Block" and paths["top.a.cube"].product == "B01 CUBE8"


def test_colours_by_process_read_back_in_srgb(top, tmp_path):
    path = tmp_path / "top.step"
    write_xcaf(top.built, _names(top), path, top.profile)
    by = {n.product: n.colour for n in read_back(path).walk() if n.colour is not None}
    assert by["P01 Block"] == COLOURS["cnc"] and by["B01 CUBE8"] == COLOURS["none"], by


SCRIPT = textwrap.dedent("""
    import sys
    from tests.test_f1_xcaf import Top, _names
    from aicad import build
    from aicad.kernel.xcaf import write_xcaf
    r = build(Top(), checks=False)
    write_xcaf(r.built, _names(r), sys.argv[1], r.profile)
""")


def test_two_processes_write_identical_bytes(tmp_path):
    outs = []
    for k in range(2):
        p = tmp_path / f"{k}.step"
        subprocess.run([sys.executable, "-c", SCRIPT, str(p)], check=True, capture_output=True)
        outs.append(p.read_bytes())
    assert outs[0] == outs[1]


def test_two_writes_in_one_process_are_identical(top, tmp_path):
    a, b = tmp_path / "a.step", tmp_path / "b.step"
    write_xcaf(top.built, _names(top), a, top.profile)
    write_xcaf(top.built, _names(top), b, top.profile)
    assert a.read_bytes() == b.read_bytes()  # OCCT-065: the NAUO counter, renumbered


def test_nothing_on_stdout(top, tmp_path, capfd):
    write_xcaf(top.built, _names(top), tmp_path / "q.step", top.profile)
    assert capfd.readouterr().out == ""  # the messenger's banner, muted (pitfall 6)


def _leaves(b):
    for c in b.children.values():
        if c.children:
            yield from _leaves(c)
        elif c.local_body is not None:
            yield c.part.path


def _leaf_nodes(b):
    for c in b.children.values():
        if c.children:
            yield from _leaf_nodes(c)
        elif c.local_body is not None:
            yield c


def _err(a, b) -> float:
    from aicad.kernel.xcaf import trsf_err
    return trsf_err(a, b)
````

`Sub().at(...).turned(z=90)` stands for a turned placement. The implementer uses the builder's own turn (`Pose(..., rz=90*deg)` or `.at(..., turn=)`) and keeps the assertion that a turned sub-assembly's leaves read back in place.

Create `tests/test_fuzz_f1_xcaf.py`. It is pure, over `aicad.fab.canon`:

````python
"""F1 Task 5: canonical_tail and renumber_nauo are idempotent, keep every entity, and depend only on content."""
import random

from hypothesis import given, settings, strategies as st

from aicad.fab.canon import canonical_tail, renumber_nauo

HEAD = "ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n"
TAIL = "ENDSEC;\nEND-ISO-10303-21;\n"


def _file(entities):
    return HEAD + "".join(f"#{n}={t};\n" for n, t in entities) + TAIL


@st.composite
def step_files(draw):
    """A geometry block, then a colour block whose entities refer into it and to each other, in a random order."""
    n_geo = draw(st.integers(1, 8))
    geo = [(i + 1, f"CARTESIAN_POINT('',({i}.,0.,0.))") for i in range(n_geo)]
    n_col = draw(st.integers(1, 8))
    colours = []
    for k in range(n_col):
        num = n_geo + 1 + 3 * k
        rgb = draw(st.sampled_from(["0.29,0.47,0.66", "0.91,0.54,0.17", "0.6,0.6,0.6"]))
        colours += [(num, f"COLOUR_RGB('',{rgb})"),
                    (num + 1, f"PRESENTATION_STYLE_ASSIGNMENT((#{num}))"),
                    (num + 2, f"STYLED_ITEM('',(#{num + 1}),#{1 + k % n_geo})")]
    seed = draw(st.integers(0, 2 ** 16))
    return geo, colours, seed


def _shuffled(geo, colours, seed):
    """The same content with the colour block's entities in another order and renumbered (another process)."""
    rnd = random.Random(seed)
    order = list(range(len(colours) // 3))
    rnd.shuffle(order)
    out, base = [], len(geo) + 1
    for slot, k in enumerate(order):
        old = colours[3 * k:3 * k + 3]
        new = base + 3 * slot
        mapping = {old[i][0]: new + i for i in range(3)}
        for i, (num, text) in enumerate(old):
            for a, b in mapping.items():
                text = text.replace(f"#{a})", f"#{b})").replace(f"#{a},", f"#{b},")
            out.append((new + i, text))
    return geo + out


@settings(deadline=None)
@given(step_files())
def test_any_order_of_the_colour_block_canonicalises_to_the_same_text(f):
    geo, colours, seed = f
    assert canonical_tail(_file(geo + colours)) == canonical_tail(_file(_shuffled(geo, colours, seed)))


@given(step_files())
def test_canonical_tail_is_idempotent_and_keeps_every_entity(f):
    geo, colours, _ = f
    once = canonical_tail(_file(geo + colours))
    assert canonical_tail(once) == once
    assert once.count(";\n#") + 1 >= len(geo) + len(colours) - 1


@given(st.lists(st.integers(1, 10 ** 6), min_size=1, max_size=20, unique=True))
def test_renumber_nauo_numbers_from_one_in_file_order(ids):
    text = HEAD + "".join(f"#{i + 1}=NEXT_ASSEMBLY_USAGE_OCCURRENCE('{n}','','',#1,#2,$);\n"
                          for i, n in enumerate(ids)) + TAIL
    got = renumber_nauo(text)
    assert [int(x) for x in __import__("re").findall(r"OCCURRENCE\('(\d+)'", got)] == list(range(1, len(ids) + 1))
    assert renumber_nauo(got) == got
````

- [ ] **Step 3: Run them and see them fail.** `uv run pytest tests/test_f1_xcaf.py tests/test_fuzz_f1_xcaf.py tests/occt/test_occt_065.py tests/occt/test_occt_066.py tests/occt/test_occt_067.py tests/occt/test_occt_068.py -q -p no:randomly`. Expected: the four OCCT repros pass (they assert today's behaviour), and the two F1 files fail with `ModuleNotFoundError: No module named 'aicad.kernel.xcaf'`.

- [ ] **Step 4: Implement.**
  - **`aicad.fab.canon`:** `canon.py`'s `_entities`, `_split` and `canonical_tail` as written, and the `STYLE` tuple. Leave out `canonical`: the study kept it only to show why it fails. `renumber_nauo(text)` rewrites each `NEXT_ASSEMBLY_USAGE_OCCURRENCE('<n>'` to `1, 2, …` in file order.
  - **`kernel/xcaf.py`:**
    - `build_doc(root, names, profile)` is the prototype's, with `SetAutoNaming_s(False)`, `AddShape(local_body.shape, False, False)` and `AddComponent(parent, product, TopLoc_Location(inv(parent) · child))`.
    - The product name comes from `names[path]`, and a sub-assembly's is `f"{type(part).__name__} {short path}"`.
    - The colour is `Quantity_Color(r, g, b, Quantity_TOC_sRGB)` from `COLOURS[process]`, with cables `"cable"`.
    - **`_colour_leaves`:** if Step 1 found OCCT-067 to be aicad's, it sets a cable's colour on each sub-solid label (`ShapeTool.AddSubShape`) as well as on its product.
    - **`write`:**
      1. `STEPControl_Controller.Init_s()`, then `_step_settings()` and `_quiet()`;
      2. `SetNameMode(True)`, `SetColorMode(True)`;
      3. `APIHeaderSection_MakeHeader` with `STEP_TIME_STAMP`;
      4. write to a temporary file, read the text, then `renumber_nauo` and `canonical_tail`, and write `path`.
    - `read_back(path) -> Tree` walks `GetFreeShapes`, `GetComponents_s`, `GetReferredShape_s` and `GetLocation_s`, composing each location to the root as `Tree.world`. It reads the colour through `GetColor(ShapeTool.GetShape_s(label), XCAFDoc_ColorGen, c)` (pitfall 2) and gives it as `#RRGGBB` from `Values(Quantity_TOC_sRGB)`.
    - `trsf_err(a, b)` is the prototype's.
  - Every OCP failure in `kernel/xcaf.py` is caught as `except OCCT_ERRORS` (Task 1). A write that fails raises `ExportFailed("<root>.step: the kernel failed to write the assembly STEP (<err>)")`, and a test patches `STEPCAFControl_Writer.Transfer` to raise `gp_Dir(0, 0, 0)`'s real error and asserts that message.
  - The flat `--format step` is unchanged.

- [ ] **Step 5: Run them and see them pass.** `uv run pytest tests/test_f1_xcaf.py tests/test_fuzz_f1_xcaf.py tests/occt/test_occt_065.py tests/occt/test_occt_066.py tests/occt/test_occt_067.py tests/occt/test_occt_068.py tests/occt/test_occt_037.py tests/test_export.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 6: The router, as a scratch script.** Expected, against the study:
  - 47 products (43 parts, 4 assemblies) and 85 instances;
  - 12 carriages as one product, now `B0n MGN12H`;
  - 2.1s ± 1s;
  - about 4.56MB;
  - every placement within 1e-9mm;
  - the 7 cables coloured on read-back if OCCT-067's guard holds.

  A product count off by more than 2 means `_same_body` and Task 4's grouping disagree: they must give the same classes, so fix that before going on.

- [ ] **Step 7: Commit.** `F1 Task 5: the XCAF assembly STEP, canonical bytes, OCCT-065 to 068`, with the attribution lines. The OCCT entries and their repros go in this commit.

---

### Task 6: Hole tables (model: sonnet)

Spec §3; the changes after the feasibility study, item 5; the study §3; Decisions 17 and 18. Each machined part gets `fab/holes/<id>-<path>.csv` and a section in `fab/holes.md`, with one row per hole:
- `hole`: A1, A2, … by feature, then by position;
- `feature`: its name and pattern index;
- `face`: its shop-frame normal and its setup;
- `x, y, z`: the mouth in the shop frame;
- `kind` and `size`;
- `depth`: thread and drill apart;
- `seat`;
- `for`: the screw's F id from Task 2, or the fit.

Rows come from `hole_axes` over every `Holes` feature (spec-made resolved, plain `Holes(d)` as `kind: plain`) and from the clip `MountHole`s (Task 2). The B-rep is read only to find holes no feature names: the study's `brep_holes` with its coaxial and contiguous grouping. Those give `unlisted-hole`, a warning with its position, allowable and a `PACK_CODES` member. The head line gives "ISO 2768-m unless noted", or the profile's `[cnc] tolerance`.

**Files:**
- Create: `src/aicad/fab/tables.py` (`HoleRow`, `holes_csv`, `holes_md`), `src/aicad/kernel/fab_holes.py`.
- Modify:
  - `src/aicad/profile.py`: `[cnc] tolerance`, a string, default `"ISO 2768-m"`;
  - `src/aicad/diagnostics.py`: `unlisted-hole` in `ALLOWABLE`;
  - main spec §4.2;
  - `tests/kernel/test_m2d_lints.py`'s pinned set.
- Create (tests): `tests/test_f1_holes.py`, `tests/test_fuzz_f1_holes.py`.
- Tests, edited: `tests/kernel/test_m2d_lints.py` (the pinned set gains `unlisted-hole`); `tests/test_profile.py` (only if it pins the `[cnc]` keys: the new key).
- Run also: `tests/test_codes.py`, `tests/test_hole_checks.py`, `tests/test_f1_shop_frame.py`, `tests/test_f1_screws.py`.

**Interfaces:**
- *Consumes:* `hole_axes`, `HoleAxis.name`, `HoleSpec.resolve(process, profile)` and `Resolved`'s fields (`fit_class`, the seat and drill); Task 3's `ShopFrame`; Task 2's `MountHole` and the screw rows (for `for`); `cnc_brep.read` for the setups.
- *Produces:*
  - `HoleRow(hole, feature, face, setup, x, y, z, kind, size, depth, seat, for_)`, frozen;
  - `holes_csv(rows) -> str`, with columns `hole, feature, face, x, y, z, kind, size, depth, seat, for`;
  - `holes_md(sections, tolerance) -> str`;
  - `hole_rows(node, frame, profile, screw_ids) -> tuple[list[HoleRow], list[Diagnostic]]`;
  - `brep_holes(shape) -> list[BrepHole]`, ported from `holes.py`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_holes.py`. Its fixture plate is 80 x 60 x 12 in 6061, with these features:
  - `cl`: two M5 normal clearance holes through, from +z;
  - `taps`: two M4 tapped 8mm deep, from +z;
  - `cb`: one M6 counterbored;
  - `cs`: one M5 countersunk;
  - `side`: two M3 taps into its +x face;
  - `pilot`: one plain `Holes(8*mm)` through;
  - a screwed HT_MB4A clip on its top (the mount's tap).

````python
"""F1 Task 6 (spec §3): every hole on a plate listed at its true position in the shop frame, with its kind, size,
depth, seat and screw; a plain Holes(d); a clip's mount tap; holes on a side face; a B-rep hole no feature lists."""
import csv
import io

import pytest

from aicad import M3, M4, M5, M6, Assembly, Box, Cut, Holes, Part, build, hole, mm, xyz
from aicad.fab.tables import holes_csv, holes_md
from aicad.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame
from aicad.parts import Clip


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 12 * mm)
        top = self.body.top
        self.cl = Holes(hole.clearance(M5), at=[xyz(x=-30 * mm, y=-20 * mm), xyz(x=30 * mm, y=-20 * mm)]).through(top)
        self.taps = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=-30 * mm, y=20 * mm), xyz(x=30 * mm, y=20 * mm)]
                          ).through(top)
        self.cb = Holes(hole.clearance(M6, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]).through(top)
        self.cs = Holes(hole.clearance(M5, seat="countersink"), at=[xyz(x=0 * mm, y=20 * mm)]).through(top)
        self.side = Holes(hole.tapped(M3), 6 * mm, at=[xyz(y=-10 * mm, z=6 * mm), xyz(y=10 * mm, z=6 * mm)]
                          ).through(self.body.right)
        self.pilot = Holes(8 * mm).through(top, at=[xyz(x=-10 * mm, y=-5 * mm)])


class WithClip(Assembly):
    def build(self):
        self.plate = Plate()
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=20 * mm, y=-5 * mm), along="x", fix="screw")


@pytest.fixture(scope="module")
def rows():
    r = build(WithClip(), checks=False)
    node = r.built.children["plate"]
    got, diags = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    return got, diags


def test_every_hole_is_listed_once(rows):
    got, diags = rows
    assert len(got) == 2 + 2 + 1 + 1 + 2 + 1 + 1 and not diags, ([g.feature for g in got], diags)
    assert [g.hole for g in got][:3] == ["A1", "A2", "B1"]


def test_positions_are_the_mouths_in_the_shop_frame(rows):
    got, _ = rows
    [a1] = [g for g in got if g.hole == "A1"]
    # 80 x 60 x 12: the shop frame keeps x along x and z up (the taps' face), its least corner at the origin
    assert (a1.face, a1.x, a1.y, a1.z) == ("+Z", pytest.approx(10.0), pytest.approx(10.0), pytest.approx(12.0))


def test_a_tapped_holes_thread_and_drill_apart(rows):
    got, _ = rows
    [b1] = [g for g in got if g.hole == "B1"]
    assert (b1.kind, b1.size) == ("tapped", "M4x0.7, tap drill Ø3.3") and b1.depth.startswith("thread 8"), b1


def test_seats(rows):
    got, _ = rows
    cb = next(g for g in got if g.feature == "cb[0]")
    cs = next(g for g in got if g.feature == "cs[0]")
    assert cb.kind == "counterbore" and cb.seat.startswith("Ø11") and cs.kind == "countersink" and "90°" in cs.seat


def test_a_side_face_hole_names_its_face_and_setup(rows):
    got, _ = rows
    side = [g for g in got if g.feature.startswith("side")]
    assert {g.face for g in side} == {"+X"} and all(g.setup for g in side)
    assert all(g.x == pytest.approx(80.0) for g in side)  # the mouth on the +x face, in the shop frame


def test_a_plain_hole_and_a_clip_mount(rows):
    got, _ = rows
    [p] = [g for g in got if g.feature == "pilot[0]"]
    assert (p.kind, p.size, p.depth) == ("plain", "Ø8", "thru"), p
    [m] = [g for g in got if g.feature.startswith("c mount")]
    assert m.kind == "tapped" and m.size.startswith("M3"), m


def test_a_hole_no_feature_lists_is_unlisted_hole_with_its_position():
    class Sneaky(Plate):
        def build(self):
            super().build()
            from aicad import Cylinder
            self.bore = Cut(self.body, by=Cylinder(2 * mm, 20 * mm).at(25 * mm, 0 * mm, -1 * mm))

    class A(Assembly):
        def build(self):
            self.plate = Sneaky()

    r = build(A(), checks=False)
    node = r.built.children["plate"]
    _, [d] = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert d.code == "unlisted-hole" and "Ø4" in d.message and "(65, 30" in d.message, d.message
    assert "Holes(" in d.message  # the fix: make it a Holes feature


def test_the_tables_head_states_the_tolerance(rows):
    got, _ = rows
    md = holes_md([("P01 plate", got)], "ISO 2768-m")
    assert "ISO 2768-m unless noted" in md.splitlines()[2]
    table = list(csv.DictReader(io.StringIO(holes_csv(got))))
    assert list(table[0]) == ["hole", "feature", "face", "x", "y", "z", "kind", "size", "depth", "seat", "for"]
````

The fixture's spellings (`Holes(8*mm).through(top, at=...)`, `self.body.right`, `Cut(..., by=Cylinder(...))`) follow the R2 fixtures' style. Where the builder takes another spelling, the implementer follows it and keeps the positions and assertions.

Create `tests/test_fuzz_f1_holes.py`: over plates with 1 to 6 hole patterns at random positions on random faces (+z, +x, -y), the table has one row per hole, each row's `(x, y, z)` mapped back through the frame's inverse lies on its feature's axis within 1e-6mm, and `unlisted-hole` never fires. With `settings(deadline=None)`, each example builds one plate: about 0.5s, so `ci`'s 25 take about 15s.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_holes.py tests/test_fuzz_f1_holes.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.kernel.fab_holes'`.

- [ ] **Step 3: Implement.**
  - `hole_rows` walks `node.part`'s `Holes` features in declaration order and then its clip `MountHole`s (`kernel.clips.mount_hole(assembly_built, clip)` for each clip whose host is the part, from the clip's assembly's `Built`).
    - For each feature, `hole_axes(node, holes)` gives its axes, and `HoleSpec.resolve(process, profile)` its sizes. A plain feature reads its own Ø and depth.
    - The mouth and the into direction come through `_world` in the part's own frame. The mouth is mapped by `frame.apply`, and the face is named by the into direction's opposite, mapped by the rotation.
    - The setup is the first axis in `setup_cover` that reaches the mouth's face.
    - Letters go A, B, … per feature, and numbers by `(face, x, y)`.
    - `for` is the F id of the screw row whose `through` or `into` is this feature (Task 2), else the fit (`fit_class`, "rail hole phase") where the spec gives one.
  - `brep_holes` is the study's `holes.py`: concave cylinder and cone faces spanning at least half a turn, grouped coaxially **and** contiguously. A group no feature or mount axis matches within 0.01mm gives `Diagnostic(WARNING, "unlisted-hole", "<part>: a Ø4 x 20 hole at (65, 30, 0) in the shop frame, from -Z, is in no Holes feature: make it one (Holes(4*mm).through(...)) so the shop's table lists it", ...)`.
  - `holes_md` gives each plate's section a head saying "<id> <designation>: positions are each hole's mouth in the part's shop frame (fab/parts/<file>), in mm; <tolerance> unless noted".

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_holes.py tests/test_fuzz_f1_holes.py tests/test_codes.py tests/test_hole_checks.py tests/kernel/test_m2d_lints.py tests/test_f1_shop_frame.py tests/test_f1_screws.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The router, as a scratch script.** Expected:
  - the 20 machined parts' tables give 425 rows: 417 from features and 8 clip taps;
  - no `unlisted-hole`;
  - under 2s;
  - the 8 clip taps at the study's §3 positions, mapped into each part's shop frame.

- [ ] **Step 6: Commit.** `F1 Task 6: hole tables from the features, the clip taps, unlisted-hole`, with the attribution lines.

---

### Task 7: The cut list, `Extrusion(ends=)` and crimp contacts (model: sonnet)

Spec §4; Decisions 19 and 20. `fab/cuts.tsv` and `fab/cuts.md` have three blocks.
- **Bought by length.** Rails, ball screws, extrusions, drag chains (in links) and anything whose spec carries a `length`. Each row gives:
  - the C id, the spec and the cut length;
  - each end's machining:
    - a rail's E at each end, against `end_min` to `end_max`, with `fab-rail-end` outside them;
    - a ball screw's journals by THK's shape and the end support it mates, from `BallScrewSpec.ends()`: `BK10: J, Ø10 h7 x e, M10x1 x thread_l, Ø8 h7 x f`;
    - an extrusion's end taps, or "none";
  - the stock it is cut from, where the spec gives one.
- **Extrusions,** with their access holes.
- **Cables:** W1's `cable_export.cut_list` rows as written, the to-buy block and the chains, with the BOM ids added. Each terminal's crimp contact is a row where `Terminal.contact` is set, and a `GAPS` line where it is not.

`Extrusion(..., ends=("tap", None))` leaves an end untapped. The default `("tap", "tap")` is today's behaviour, so no existing model changes.

**Files:**
- Create: `src/aicad/kernel/fab_cuts.py`.
- Modify:
  - `src/aicad/fab/tables.py`: `CutRow`, `cuts_tsv`, `cuts_md`;
  - `src/aicad/parts/frame.py`: `Extrusion.ends`, validated (`PartError` naming `ends=("tap", None)`);
  - `src/aicad/parts/cable_data.py`: `Terminal.contact: str | None = None` and `contact_source: Source | None = None`;
  - `src/aicad/diagnostics.py`: `fab-rail-end` in `ALLOWABLE`;
  - main spec §4.2;
  - `tests/kernel/test_m2d_lints.py`.
- Create (tests): `tests/test_f1_cuts.py`, `tests/test_fuzz_f1_cuts.py`.
- Tests, edited: `tests/kernel/test_m2d_lints.py` (the pinned set gains `fab-rail-end`).
- Run also: `tests/test_codes.py`, `tests/parts/test_frame.py`, `tests/mech/test_w1_cut_list.py`, `tests/test_f1_bom.py`.

**Interfaces:**
- *Consumes:* `RailSpec.holes`, `end_min`, `end_max`; `BallScrewSpec.ends()`, `FixedEnd`, `FloatingEnd`; `ExtrusionSpec`; `cable_export._records`, `cut_list`, `_clips`; Task 4's rows (ids).
- *Produces:*
  - `CutRow(id, block, designation, length, end_a, end_b, stock, note)`;
  - `cuts_tsv(rows, cables_tsv) -> str` and `cuts_md(rows, cables_tsv) -> str`;
  - `cut_rows(result, ids, profile) -> tuple[list[CutRow], list[Diagnostic], list[Gap]]`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_cuts.py`:

````python
"""F1 Task 7 (spec §4): the cut list's rails (E at each end against HIWIN's bounds), ball screws (journals by THK's
shape), extrusions (end taps per end, ends=), and the cables with ids and contacts."""
import pytest

from aicad import Assembly, Pose, build, mm
from aicad.core.graph import ModelError
from aicad.kernel.fab_cuts import cut_rows
from aicad.parts import Extrusion, Rail
from aicad.parts.data import rail


class Frame(Assembly):
    def build(self):
        self.rails = Rail("MGN12", 500 * mm).at_each([Pose(0 * mm, y * mm, 0 * mm) for y in (-50, 50)])
        self.beam = Extrusion("HFS5-2040", length=400 * mm, ends=("tap", None)).at(0 * mm, 0 * mm, 50 * mm)


@pytest.fixture(scope="module")
def frame():
    r = build(Frame(), checks=False)
    assert r.ok
    return r


def test_a_rails_end_distances_are_its_holes(frame):
    rows, diags, _ = cut_rows(frame, {}, frame.profile)
    [r] = [r for r in rows if r.designation == "MGN12 rail 500mm"]
    xs = [x.value for x in rail("MGN12").holes(500 * mm)]
    assert r.end_a == f"E {xs[0]:g}mm (HIWIN 5 to 20)" and r.end_b == f"E {500 - xs[-1]:g}mm (HIWIN 5 to 20)"
    assert r.note == "x 2" and not diags


def test_an_extrusions_ends_say_which_is_tapped(frame):
    rows, _, _ = cut_rows(frame, {}, frame.profile)
    [b] = [r for r in rows if r.designation.startswith("HFS5-2040")]
    assert b.end_a.startswith("M5 tap x 2") and b.end_b == "none", b


def test_ends_is_validated_naming_the_fix():
    with pytest.raises(ModelError) as err:
        Extrusion("HFS5-2040", length=100 * mm, ends=("tapped", None))
    assert 'ends=("tap", None)' in str(err.value)


def test_a_rail_outside_its_end_bounds_warns(monkeypatch):
    from aicad.parts import data
    odd = data.RailSpec("ODD12", *[getattr(rail("MGN12"), f) for f in ("width", "height", "cbore_d", "cbore_h",
                                                                      "hole_d", "pitch")],
                        end_min=rail("MGN12").end_min, end_max=rail("MGN12").end_max * 0 + 6 * mm)

    class One(Assembly):
        def build(self):
            self.r = Rail(spec=odd, length=510 * mm)

    r = build(One(), checks=False)
    _, [d], _ = cut_rows(r, {}, r.profile)
    assert d.code == "fab-rail-end" and "ODD12" in d.message and "end_max" not in d.message, d.message
    assert "a rail length of" in d.message  # the fix: the length that centres E within the bounds


def test_a_terminal_without_a_contact_is_a_gap():
    from aicad.parts.cable_data import JST_XH
    assert JST_XH.contact is None  # the research gives none: no invented part number
````

The cable rows are pinned on the router in Task 11. The fixture spellings (`Rail(spec=..., length=)`, `RailSpec`'s positional fields, `JST_XH`'s import) follow today's `parts/linear.py` and `parts/data.py`, and the implementer checks each with `aicad help Rail` and `aicad help RailSpec`.

Create `tests/test_fuzz_f1_cuts.py`. It is pure: for any rail length from 60 to 2000mm, `RailSpec.holes`' end distances are both within `[end_min, end_max]` (so a centred rail never warns), and `cuts_tsv` round-trips every row's id and length through `csv.reader(delimiter="\t")`.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_cuts.py tests/test_fuzz_f1_cuts.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.kernel.fab_cuts'`.

- [ ] **Step 3: Implement.**
  - **`Extrusion.ends`** is a class attribute, `("tap", "tap")`. `__init__` takes `ends=`, which must be a pair of `"tap"` or `None`. `build()` makes `end_a` or `end_b` only where its end is `"tap"`, so a port or check naming a missing end fails with today's missing-feature message.
  - **`cut_rows`:**
    - the rows group by designation, as the BOM does;
    - a rail's E is `xs[0]` and `L - xs[-1]`, from the feature's actual hole positions (`hole_axes` on its `holes`), not recomputed;
    - a `BallScrew`'s ends: `spec.ends()`, with each end's support named from the graph (the `EndSupport` it touches);
    - an extrusion's ends from its `ends`;
    - a `DragChain`'s links from its spec;
    - the cables block: `export_cables`' internals (`_records`, `cut_list`, `_clips`) called with the BOM ids (`C` rows).
  - **`cuts_md`** renders the same rows as tables, one per block.

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_cuts.py tests/test_fuzz_f1_cuts.py tests/test_codes.py tests/parts/test_frame.py tests/mech/test_w1_cut_list.py tests/kernel/test_m2d_lints.py tests/test_f1_bom.py -q -p no:randomly`. Expected: all pass. Today's cables cut list is unchanged byte for byte: `test_w1_cut_list.py` passes untouched.

- [ ] **Step 5: Commit.** `F1 Task 7: the cut list, Extrusion(ends=), crimp contacts`, with the attribution lines.

---

### Task 8: `states`: the guided way out, swept until clear of the guide; support-first (model: opus)

Spec §5's "guided way out"; the changes after the feasibility study, items 2 and 3; the study §1.4; Decisions 21 to 23. Two changes to `kernel/states.py`, which `reach(without=)`'s states share:
- **A part riding a guide leaves along its guide only.** Its guides are:
  - a `Carriage` jointed to a `Rail`;
  - a `BallNut` jointed to a `BallScrew`;
  - a graph `Link.slides` (a linear bearing or a slide bore on its rod).

  It is swept until its box is clear of the guide's end, plus `CLEAR`, and the guide itself is not an obstacle along that axis. This is how X's carriages are found to go on before either upright: swept along the rail, they meet `x.mplate` after 257.5mm and `left` after 162.8mm.
- **`supports(node, g, keys)`** names the parts others stand on: a contact whose normal points up into the stander, z over cos 45° in the node's axes. Task 9's tie-break reads it.

Belts are left out of every sweep, as cables are.

**Files:**
- Modify: `src/aicad/kernel/states.py`.
- Create (tests): `tests/test_f1_states.py`, `tests/test_fuzz_f1_states.py`.
- Tests, edited: none planned. If an existing `reach(without=)` test's message changes because a guided part now leaves along its guide, that test is listed here with the old and new text and why, and the controller is told before the edit. The plotter's rods and LM8UU bearings are guided now: `tests/test_plotter.py`'s reach checks must still pass.
- Run also: `tests/reach/test_r2_states.py`, `tests/reach/test_fuzz_r2_states.py`, `tests/reach/test_a1_reach.py`, `tests/reach/test_e1_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_cables_reach.py`. Run `tests/test_plotter.py` alone, in its own run.

**Interfaces:**
- *Consumes:*
  - `Graph.link(a, b).jointed`, `.slides`, `.contacts`;
  - `parts.Carriage`, `Rail`, `BallNut`, `BallScrew`;
  - `_Body`, `_travel`, `_sweep`, `_extent`, `_candidates`, `_scene_bodies`;
  - `kits.mech.checks._is_cable`, and the belt test the cables' already has (`_cables(node, decl)`).
- *Produces:*
  - `Guide(mover: str, guide: str, axis: tuple, kind: str)`, frozen, where `kind` is `"rail"`, `"screw"` or `"rod"`;
  - `guides(node, g, movers: frozenset, left: frozenset) -> list[Guide]`: the guides of the movers still in place;
  - `_clear_length(mine, guide_bodies, d) -> float`: the travel at which every mover's box is past every guide box along `d`, plus `CLEAR`;
  - `_candidates(..., guided=None)`: with guides, their axes both ways only;
  - `supports(node, g, keys) -> frozenset[str]`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_states.py`:

````python
"""F1 Task 8 (spec §5, the feasibility study §1.4): a carriage leaves its rail only along it, swept until clear of
the rail's end, so an upright past the rail's end blocks it until the upright is off; a nut leaves along its screw;
a part others stand on is a support."""
import pytest

from aicad import M3, Assembly, Box, Holes, Part, build, hole, joint, mm, reach, xyz
from aicad.parts import Carriage, Rail


class Bed(Part):
    """300 x 60 x 10 under z 0, the rail's seat."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(300 * mm, 60 * mm, 10 * mm).at(150 * mm, 0 * mm, -10 * mm)


class Upright(Part):
    """A wall across the rail's line at x = `x`, 10 thick, standing on the bed past the rail's end."""
    process = "cnc"
    material = "aluminium_6061"
    x = 205.0

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 60 * mm).at(self.x * mm, 0 * mm, 0 * mm)


class Slide(Assembly):
    """A 200mm MGN12 from x 0 to 200 on the bed, a carriage at x 100, an upright at x 205 (5mm past the rail's end,
    so a carriage sliding off +x meets it) and one at -15."""
    uprights = True

    def build(self):
        self.bed = Bed()
        self.rail = Rail("MGN12", 200 * mm)
        self.car = Carriage("MGN12H")
        joint(self.rail.top, self.car.rail)
        self.car.at(100 * mm, 0 * mm, 0 * mm)
        if self.uprights:
            self.right = Upright()
            self.left = type("L", (Upright,), {"x": -15.0})()


def _verdict(cls, order):
    from aicad.checks import Reach
    from aicad.kernel import states as S
    r = build(cls(), checks=False)
    node = r.built
    decl = Reach(targets=(), desk=False, name="t", without=tuple(getattr(node.part, k) for k in order))
    return S.verify(node, decl, r.profile, fixes=False)


def test_a_carriage_does_not_lift_off_its_rail():
    v = _verdict(Slide, ["car"])
    assert not v.ok, v.result.message
    msg = v.result.message
    assert "car" in msg and "along +x past right after" in msg and "along -x past left after" in msg, msg


def test_with_an_upright_off_it_slides_off_that_end():
    v = _verdict(Slide, ["right", "car"])
    assert v.ok, v.result.message
    assert "car off" in v.result.message and "along +x" in v.result.message and "clear of rail" in v.result.message


def test_without_uprights_it_slides_off_the_nearer_clear_end():
    class Open(Slide):
        uprights = False

    v = _verdict(Open, ["car"])
    assert v.ok and ("along +x" in v.result.message or "along -x" in v.result.message), v.result.message
    assert "+z" not in v.result.message.split("car off", 1)[1].split(")")[0]


def test_the_sweep_runs_until_clear_of_the_rails_end_not_the_carriages_extent():
    from aicad.kernel import states as S
    r = build(Slide(), checks=False)
    g = S.graph(S.view(r.built))
    [gd] = S.guides(r.built, g, S._keys(r.built, r.built.part.car, None), frozenset())
    assert gd.kind == "rail" and abs(gd.axis[0]) == pytest.approx(1.0), gd


def test_a_part_others_stand_on_is_a_support():
    from aicad.kernel import states as S
    r = build(Slide(), checks=False)
    g = S.graph(S.view(r.built))
    assert "bed" in S.supports(r.built, g, frozenset(g.kids)), S.supports(r.built, g, frozenset(g.kids))
    assert "car" not in S.supports(r.built, g, frozenset(g.kids))


def test_reach_states_see_the_guide_too():
    class R(Slide):
        def checks(self):
            yield reach(self.car.screws, without=[self.right])  # the carriage stays: its taps reached from +z

    r = build(R())
    [c] = [c for c in r.checks if c.name.startswith("reach")]
    assert c.passed, c.message
````

`S.graph` and `S.view` are re-exports through `kernel.states`' imports. If they are not importable there, the test imports `aicad.kernel.connections.graph` and `aicad.kernel.units.view`. `Carriage(...).at(...)` after a `joint` follows the builder's rule for a jointed part's position along its rail. The implementer places it the way `examples/router/lib/stage.py` does and keeps the assertions.

Create `tests/test_fuzz_f1_states.py`, over the `Slide` fixture with the uprights at random gaps g₁, g₂ from 0.5 to 40mm past each rail end and the carriage at a random x within the rail:
- the carriage comes off with both uprights on exactly when neither gap is wider than the carriage's half-length plus `CLEAR` past the rail's end, both in the message;
- with either upright off first, it always comes off along that side;
- the reported travel is within `STEP` of the closed form, the rail end's distance from the carriage's leading face plus the gap.

Use `settings(deadline=None, max_examples=...)` under the `ci` profile's default. Each example is one small build and two verifies, about 1s, so `ci` takes about 25s.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_states.py tests/test_fuzz_f1_states.py -q -p no:randomly`. Expected: `test_a_carriage_does_not_lift_off_its_rail` fails ("verified: car off first (... along +z ...)"), and the others with `AttributeError: module 'aicad.kernel.states' has no attribute 'guides'`.

- [ ] **Step 3: Implement** in `kernel/states.py`:

```python
@dataclass(frozen=True)
class Guide:
    """F1: a mover's guide (spec §5's guided way out): `kind` "rail" (a Carriage jointed to its Rail), "screw" (a
    BallNut jointed to its BallScrew) or "rod" (a graph slide: a bearing or bore on its rod); `axis` the guide's, in
    the world."""
    mover: str
    guide: str
    axis: tuple
    kind: str


def guides(node, g, movers: frozenset, left: frozenset) -> list:
    """The guides each of `movers` rides that are still in place (not in `movers` or `left`): a Carriage and the Rail
    it is jointed to, a BallNut and its BallScrew, a `Link.slides` pair (the slide's own axis)."""


def supports(node, g, keys: frozenset) -> frozenset:
    """F1 (spec §5's ties): the units in `keys` another unit in `keys` stands on: a contact between them whose normal,
    in `node`'s axes, points up into the stander (z > cos 45°)."""


def _clear_length(mine: list, guide_bodies: list, d) -> float:
    """How far along `d` until every mover's box is past every guide body's box (their extents along d), + CLEAR."""
```

In `verify`'s loop (`:521` today, `length = _extent(mine, d) + CLEAR`):
1. `ride = guides(node, g, gone, left)`.
2. If `ride` is non-empty, `_candidates(..., guided=ride)` gives each guide's axis both ways (the declared `out=` still wins), `length = _clear_length(mine, [bodies of ride's guides], d)`, and the guide bodies are dropped from `others` for that sweep.
3. Otherwise everything is as today.

The success message's way text adds ", clear of <guide>" after the travel ("along +x 112mm, clear of rail"). Belts join `_cables(node, decl)`'s set, as left-out units.

- [ ] **Step 4: Run them and see them pass.** Run these in turn:
  1. `uv run pytest tests/test_f1_states.py tests/test_fuzz_f1_states.py tests/reach/test_r2_states.py tests/reach/test_fuzz_r2_states.py tests/reach/test_a1_reach.py tests/reach/test_e1_reach.py tests/reach/test_g2b_reach.py tests/reach/test_cables_reach.py -q -p no:randomly`;
  2. `uv run pytest tests/test_plotter.py -q -p no:randomly`.

  Expected: all pass. A changed message in an existing test stops the task (see "Tests, edited").

- [ ] **Step 5: Measure on the router, as a scratch script.** Port the study's `carriage_probe.py` to the new `verify`. Expected:
  - `x.carriages[0]` off with both uprights on fails, naming `x.mplate` after 257.5 ± 0.5mm and `left` after 162.8 ± 0.5mm;
  - with `x.mplate` off, it passes along +x.

  Then time the 12 carriage-screw `reach(without=)` states, the router's own, which R2 measured at 9.8s here. Record the new figure in this task's report. The carriages do not come off in those states, so the figure should not move by more than 1s. If it moves more, a guided sweep is running where it should not.

- [ ] **Step 6: Commit.** `F1 Task 8: states: a guided way out swept until clear of the guide; supports`, with the attribution lines.

---

### Task 9: `build_order`: a deferred declaration, the greedy plan, the record, ties, sub-assemblies, failures, the cache (model: opus)

Spec §5; the changes after the feasibility study, items 1 and 2; the study §1; Decisions 2, 3, 22 to 25. `build_order(self, *, order=None, at=None)` and `step_note(part, text)` go in an assembly's `checks()`.

`build_order` is a `Declaration` with `deferred = True`:
- a plain build declares it and does not run it;
- the fab export (`run_checks(..., deferred=True)`) and `--only build_order` run it.

It plans by greedy disassembly over the node's direct children, read backwards. The plan is the study's `greedy.plan` with `lazy=True` and memo, no re-run of a same-round pick, and the tie-break support-first, then volume, then name. Each step is `greedy.try_off`, which is `states.verify`'s loop body with Task 8's guided way out. The order found is verified once more with `states.verify(without=order)`, and only then does the check pass.

Sub-assemblies go on as one unit. The result is cached on the node's subtree like `reach`. Failures are of two kinds:
- `no-build-order`, which names each part no order frees and what blocks it, with `states.propose`'s proposal where it finds one;
- `build-order-broken`, for an `order=` the plan cannot keep, naming the first step that breaks.

**Files:**
- Create: `src/aicad/kernel/build_order.py`.
- Modify:
  - `src/aicad/fab/declare.py`: `StepNote`, `step_note`, `BuildOrder`, `build_order`;
  - `src/aicad/kernel/measure.py`: `run_checks(..., deferred=False)`, `_run_part_checks` skipping deferred declarations, and `_run_one` dispatching `BuildOrder` to `measure_build_order`;
  - `src/aicad/checks.py`: `CheckFilter.names(label) -> bool`;
  - `src/aicad/_build.py`: `build(..., deferred=False)`, `BuildResult.deferred`, the verdict key with `deferred`, and `_apply_allows` exempting `PACK_CODES`;
  - `src/aicad/project.py`: `build_file(..., deferred=False)`;
  - `src/aicad/check_cache.py`: `BuildOrder` keyed (its subtree, plus the node's `Reach` declarations for its default `at=`);
  - `src/aicad/diagnostics.py`: `no-build-order` and `build-order-broken`;
  - `src/aicad/__init__.py`: `build_order` and `step_note`;
  - main spec §4.2.
- Create (tests): `tests/test_f1_build_order.py`, `tests/test_fuzz_f1_build_order.py`.
- Tests, edited: none.
- Run also: `tests/test_check_cache.py`, `tests/test_checks.py`, `tests/test_codes.py`, `tests/test_meta.py`, `tests/test_api.py`, `tests/test_f1_states.py`, `tests/reach/test_r2_states.py`, `tests/test_build.py` (or the file that pins `BuildResult.to_dict`: `grep -ln "to_dict" tests`).

**Interfaces:**
- *Consumes:*
  - Task 8's `guides` and `supports`;
  - `states.verify`, `_keys`, `_companions`, `_holding`, `_screw_heads`, `_scene_bodies`, `_candidates`, `_sweep`, `_extent`, `_positions`, `propose`, `words`, `LIMITS`;
  - `access._reach`, `_cables`, `any_of`;
  - `kernel.faces.volume_props`;
  - Task 2's screw rows (the F ids per step).
- *Produces:*
  - **`aicad.fab.declare`:**
    - `StepNote(part, text)`, a `Record`;
    - `step_note(part, text) -> StepNote`, which refuses an empty text and a part that is not a child;
    - `BuildOrder(order: tuple, at, name)`, a `Declaration` with `deferred = True`, labelled `build_order` (`build_order(name)` where named);
    - `build_order(self, *, order=None, at=None, name=None)`, which checks that `order` holds children of `self`.
  - **`kernel.build_order`:**
    - `Step(part, pose, screws: tuple[tuple[str, int], ...], tool, fitted, notes, companions, way)`;
    - `Plan(node, steps, verified: bool, default: bool, seconds, calls)`;
    - `plan_order(node, decl, profile) -> Plan`;
    - `measure_build_order(node, decl, profile) -> CheckResult`;
    - `default_at(node) -> object | None`;
    - `orders_of(result) -> list[Plan]`, the pack's reader of the check results' records.
  - **Build plumbing:** `run_checks(built, profile, on_error, select, store, deferred=False)`; `build(..., deferred=False)`; `build_file(..., deferred=False)`; `BuildResult.deferred: list[str]`; `CheckFilter.names(label)`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_build_order.py`. Its fixtures are R2's bench (`tests/reach/test_r2_states.py`'s `Base`, `Bracket`, `Lid`, `Knob`, `Shelf`, imported from there) and Task 8's `Slide`.

````python
"""F1 Task 9 (spec §5): build_order plans by greedy disassembly read backwards, verifies, breaks ties support-first,
keeps an agent's order= or says where it breaks, names what blocks a part no order frees, takes sub-assemblies as
one unit, and is deferred: a plain build declares it and does not run it."""
import pytest

from aicad import Assembly, build, build_order, joint, step_note
from tests.reach.test_r2_states import Base, Bracket, Lid, Knob, Shelf
from tests.test_f1_states import Slide


class Bench(Assembly):
    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.lid = Lid()
        self.top = Knob()
        joint(self.lid.seat, self.top.foot)

    def checks(self):
        yield build_order(self)
        yield step_note(self.lid, "the lid's screws: snug, then a quarter turn")


def _order(cls, **kw):
    r = build(cls(), deferred=True, **kw)
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    return r, c


def test_a_plain_build_declares_it_and_runs_nothing():
    r = build(Bench())
    assert not [c for c in r.checks if c.name.startswith("build_order")]
    assert r.deferred == ["bench: build_order"], r.deferred


def test_the_order_goes_base_first_and_verifies():
    r, c = _order(Bench)
    assert c.passed, c.message
    lines = [x for x in c.message.splitlines() if x[:2].strip().isdigit()]
    assert [x.split()[1] for x in lines] == ["base", "bracket", "lid"], c.message  # top comes with lid (joint())
    assert "verified" in c.message and "lid: its 2 M3 (2.5mm hex key)" in c.message, c.message
    assert "the lid's screws: snug, then a quarter turn" in c.message


def test_support_first_breaks_the_tie():
    """Base and bracket can both come off last-but-one in some order; the base, which the others stand on, goes on
    first."""
    r, c = _order(Bench)
    assert c.message.index(" base") < c.message.index(" bracket"), c.message


def test_an_order_the_plan_cannot_keep_is_broken_at_its_first_step():
    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, self.bracket])

    _, c = _order(Bad)
    assert not c.passed and c.code == "build-order-broken", c.message
    assert c.message.startswith("build_order: step 2, bracket after lid: ") and "lid" in c.message, c.message


def test_a_part_no_order_frees_names_its_blocker_and_a_proposal():
    class Caged(Bench):
        def build(self):
            super().build()
            self.over = Shelf()  # over the lid's screws, with nothing holding it down: it comes off first

        def checks(self):
            yield build_order(self, order=[self.lid, self.over])  # the shelf after the lid: the lid's screws covered

    _, c = _order(Caged)
    assert not c.passed and c.code in ("build-order-broken", "no-build-order"), c.message
    assert "over" in c.message and "fix:" in c.message, c.message


def test_carriages_go_on_before_the_uprights():
    class S(Slide):
        def checks(self):
            yield build_order(self)

    _, c = _order(S)
    assert c.passed, c.message
    names = [x.split()[1] for x in c.message.splitlines() if x[:2].strip().isdigit()]
    assert names.index("car") < min(names.index("right"), names.index("left")), names


def test_a_sub_assembly_goes_on_as_one_unit_after_its_own_order():
    class Outer(Assembly):
        def build(self):
            self.bench = Bench()

        def checks(self):
            yield build_order(self)

    r = build(Outer(), deferred=True)
    orders = [c for c in r.checks if c.name.startswith("build_order")]
    assert {c.path for c in orders} == {"outer", "outer.bench"} and all(c.passed for c in orders)


def test_only_runs_it():
    r = build(Bench(), only=["build_order"])
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed and r.deferred == []


def test_the_check_cache_replays_it(tmp_path):
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    a = build(Bench(), deferred=True, cache=cache)
    b = build(Bench(), deferred=True, cache=cache)
    assert [c.message for c in a.checks] == [c.message for c in b.checks]
    assert b.cache["misses"] == [], b.cache  # the whole verdicts replay: nothing re-measured


def test_a_plain_builds_cached_verdicts_never_stand_in_for_the_packs(tmp_path):
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    build(Bench(), cache=cache)
    r = build(Bench(), deferred=True, cache=cache)
    assert [c for c in r.checks if c.name.startswith("build_order")], "the deferred flag is in the verdict key"


def test_the_default_at_is_the_nodes_own_reach_positions():
    from aicad.kernel.build_order import default_at
    r = build(Bench(), checks=False)
    assert default_at(r.built) is None  # Bench declares no reach(at=)


def test_step_note_refuses_a_part_not_a_child():
    class Bad(Bench):
        def checks(self):
            yield step_note(Base(), "x")

    with pytest.raises(Exception) as err:
        build(Bad(), deferred=True)
    assert "step_note(self.<child>, " in str(err.value)
````

Create `tests/test_fuzz_f1_build_order.py`. It is pure plus a stub verifier: `plan_greedy(kids, can_off, support, volume)` is the greedy loop with the step injected, so it runs without geometry. It is tested over random monotone blocking relations (a DAG "a blocks b": b can come off only once every a blocking it is off):
- the plan finds an order exactly when the relation is acyclic over the children;
- every step's part was free when taken off;
- with memo and lazy, it calls the step at most n + Σ(blockers) times;
- ties come out the same across two runs;
- support-first: a part marked as a support is never taken off while another free part that is not a support remains.

The kernel's `plan_order` calls this same `plan_greedy` with `try_off` as the step. That is why the logic lives in a function with the step passed in.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_build_order.py tests/test_fuzz_f1_build_order.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'build_order' from 'aicad'`.

- [ ] **Step 3: Implement.**
  - **`plan_greedy(kids, step, tie, cables)`:** the study's `plan` loop, with the step injected. It returns `(off, stuck)` and keeps these behaviours:
    - memo;
    - lazy (re-test a failed part only when one of its named blockers is in `left`);
    - a pick's step re-run **only** when `left` changed since its pass;
    - the monotonicity guard (a pick that fails now is dropped from `passed` and re-tested, never trusted).
  - **`plan_order`:**
    1. `Ctx(node, profile, desk=False, at=decl.at or default_at(node))`, from the study's `greedy.Ctx` with `name="build_order"`.
    2. `try_off` ports `greedy.try_off`, using Task 8's guided candidates and lengths.
    3. The pick minimises `(key in supports, volume, key)`: a part that is not a support comes off first, then the smallest, then by name. `order=` is honoured first: the earliest-listed part that is still free comes off **last**, since the order is a build order read backwards.
    4. The order found is verified with `states.verify(node, Reach(targets=(), without=parts, desk=False, at=..., name=...), profile, fixes=False)`. Pass only on `ok`.
  - **The record's text,** one line per step:
    ```
    3  lid  (the 2 M3 into base.post_taps: F02 x 2, 2.5mm hex key; along -z; fitted: base, bracket; with top) — verified
       note: the lid's screws: snug, then a quarter turn
    ```
    The screws' F ids come from Task 2's rows, matched by joint. They appear in the pack (Task 10); the check's own message gives the size and count.
  - **Sub-assemblies:** each child that is an assembly is one mover, and its own `build_order` (declared or default) is a separate check on it, as `reach` checks run per node.
  - **`no-build-order`** gives, for each stuck part, `try_off`'s why ("its screws into x.bed are blocked by x.z.plate along -x"), plus `states.propose(node, decl, profile, left)`'s text where it finds one, plus the fix `build_order(self, at=...)` when every failure is a tool blocked at the built pose.
  - **`build-order-broken`:** "step N, <part> after <previous>: <why>".
  - **Deferral:**
    - `measure._run_part_checks` skips `d` where `getattr(d, "deferred", False)` and not `(deferred or (wants is not None and _names(d.label)))`. `wants` comes from `CheckFilter`, and `CheckFilter.names(label)` is True when one of `only`'s prefixes matches the label.
    - The skipped labels go to `BuildResult.deferred` (`f"{node.part.path}: {label}"`).
    - `_build._verdict_key` gets `deferred` into the key material.
    - `_apply_allows` does not report `unused-allow` for a code in `PACK_CODES` when the build is not the pack's.
  - **The text form** (`replies` or `BuildResult`'s text) prints one line when `deferred` is non-empty: "build_order on N assemblies: run by `aicad export --format fab` or `aicad build --only build_order`".
  - `diagnostics.py`: the two codes in the check-failure set (they are not allowable: a pack with no order is refused).

- [ ] **Step 4: Run them and see them pass.** Run `uv run pytest tests/test_f1_build_order.py tests/test_fuzz_f1_build_order.py tests/test_check_cache.py tests/test_checks.py tests/test_codes.py tests/test_meta.py tests/test_api.py tests/test_f1_states.py tests/reach/test_r2_states.py -q -p no:randomly`, plus the `to_dict` file. Expected: all pass.

  `BuildResult.to_dict()` leaves out `deferred` when it is empty, so every existing pinned dict is unchanged. If one changes, stop: that is a test outside the list.

- [ ] **Step 5: Measure on the router, as a scratch script.** Run `plan_order` on Y, X, Z and the root (default `at=`), each from one `build_file(checks=False)`, timed, with the load beside each. Expected:
  - every order verifies;
  - X's carriages before `x.mplate` and `left`;
  - Y's bed before its rails;
  - the root's base before Y and X;
  - all four within 300s unloaded. The study's 263s, less the pick re-runs (about -60s), plus the guided sweeps (Task 8 Step 5's figure).

  Over 300s: stop and report the four figures. This is the split clause (Decision 25), and nothing is cut to fit.

- [ ] **Step 6: Commit.** `F1 Task 9: build_order, deferred, greedy and verified, support-first, cached`, with the attribution lines.

---

### Task 10: The command: `export --format fab`, README, GAPS, help, MCP, CLI, skills (model: sonnet)

Spec §6; Decisions 2, 3. `aicad export FILE --format fab [--out DIR]` does the following:
1. It builds with checks and `deferred=True`.
2. It refuses:
   - `--no-checks`, `--part` and `--each` (`export-blocked`, as `--format cables` does, each with its fix);
   - a build with an error or a failing check (`export-blocked`, naming the first failure);
   - a model whose default `build_order` fails, with that failure's own message.
3. It writes `<out>/fab/`:
   - `README.md`;
   - `GAPS.md`;
   - `bom.csv`, `bom.md`, `bom.json`;
   - `parts/`;
   - `<root>.step`;
   - `holes/` and `holes.md`;
   - `cuts.tsv` and `cuts.md`;
   - `build-order.md`.

A model with no `Cable` gets no cables block, and `README.md` says so.

The pack is wired like `cables`: the CLI choices, the MCP export literal, `actions`' table and `_export`, `worker.build_then_act`, and `replies.export_text`. `aicad help fab` (MCP `aicad://reference/fab`) covers:
- the pack's files and columns;
- the shop frame;
- rule C;
- `buy`, `step_note` and `build_order`;
- `GAPS`;
- how to read a hole table.

The `designing-an-object` and `machining-parts` skills drop "a bill of materials in the docstring" for `buy` and the pack.

**Files:**
- Create:
  - `src/aicad/kernel/fab_export.py`;
  - `src/aicad/fab/gaps.py`;
  - `src/aicad/fab/help.py`;
  - `docs/guide/fab.md`.
- Modify:
  - `src/aicad/kernel/export.py`: `FORMATS` unchanged, and `"fab"` routed to `export_fab` like `"cables"`;
  - `src/aicad/cli.py`: the `--format` choices at `:791`, and `cmd_export` and `_build` passing `deferred=fmt == "fab"`;
  - `src/aicad/worker.py`;
  - `src/aicad/actions.py`: `runs_checks`, `_export`, the `ACTIONS["export"]` params and the doc table;
  - `src/aicad/mcp_server.py`: the export literal at `:653`, `FAB_URI`, the resource, `INSTRUCTIONS` and the resource docs at `:66-82`;
  - `src/aicad/replies.py`: `export_text`;
  - `src/aicad/help_pages.py`: `TOPICS` gains `("fab", "aicad.fab.help:fab_text", "the fab pack: BOM, shop files, hole tables, cut list, build order, gaps")`, and `api_text`'s fab group;
  - the skills: `src/aicad/skills/designing-an-object/SKILL.md:87`, `resources/decisions.md:46-64` and `src/aicad/skills/machining-parts/SKILL.md`, each within its size cap.
- Create (tests): `tests/test_f1_pack.py`, `tests/test_fuzz_f1_pack.py`, `tests/test_f1_discovery.py`.
- Tests, edited: `tests/test_skills.py`, only if it pins the decisions table's rows (the replaced row, with its reason). Any test pinning the MCP export literal or the CLI choices gets `"fab"` added, listed with its reason.
- Run also: `tests/test_export.py`, `tests/test_cli.py`, `tests/test_mcp_server.py`, `tests/test_actions.py`, `tests/test_help_find_discovery.py`, `tests/test_skills.py`, `tests/test_meta.py`, and every `tests/test_f1_*.py` from Tasks 1 to 9.

**Interfaces:**
- *Consumes:* everything from Tasks 1 to 9.
- *Produces:*
  - `export_fab(result, out_dir, profile) -> dict`: the reply is `{"format": "fab", "dir", "files", "gaps", "warnings", "seconds"}`;
  - `FAB_DIR = "fab"`;
  - `Gap(where, what, fill)` and `gaps_md(gaps, allowed) -> str`;
  - `fab_text() -> str` and `FAB_EXAMPLE`;
  - `FAB_URI`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_pack.py`. Its fixture is a small machine: a `cnc` plate, a printed bracket, a 200mm MGN12 with a carriage, two screw joints (one declared, one derived), a `buy`, a `step_note`, a `build_order`, and no cable. It is built once per module and exported to `tmp_path_factory`.

````python
"""F1 Task 10 (spec §6): export --format fab writes the whole pack from a checked build, refuses what it must with
the fix, and every file is reproducible and indexed."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import export, build_file
from aicad.kernel.export import ExportBlocked

KIT = Path(__file__).parent / "fixtures" / "f1_kit"  # a project: project.toml, parts/kit.py (the machine above)
FILES = ["README.md", "GAPS.md", "bom.csv", "bom.md", "bom.json", "kit.step", "holes.md", "cuts.tsv", "cuts.md",
         "build-order.md"]


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    root = Path(shutil.copytree(KIT, tmp_path_factory.mktemp("k") / "kit"))
    result = build_file("parts/kit.py", root=root, deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    return root / "out" / "fab", reply, result


def test_every_file_is_written_and_indexed(pack):
    out, reply, _ = pack
    for name in FILES:
        assert (out / name).is_file(), name
    readme = (out / "README.md").read_text()
    for name in FILES[1:] + ["parts/", "holes/"]:
        assert f"`{name}`" in readme, name
    assert "no cables in this model: no cable block in cuts" in readme
    assert "checks passed" in readme and "aicad " in readme


def test_the_bom_has_every_kind_and_every_row_a_source(pack):
    out, _, _ = pack
    rows = json.loads((out / "bom.json").read_text())["rows"]
    assert {r["kind"] for r in rows} == {"made", "bought", "fastener", "stock"}
    assert all(r["source"] for r in rows), [r for r in rows if not r["source"]]


def test_every_part_file_named_by_its_bom_id(pack):
    out, _, _ = pack
    rows = json.loads((out / "bom.json").read_text())["rows"]
    for r in rows:
        if r["kind"] == "made":
            assert (out / r["file"]).is_file(), r


def test_the_build_order_is_numbered_and_every_step_verified(pack):
    out, _, _ = pack
    text = (out / "build-order.md").read_text()
    steps = [x for x in text.splitlines() if x[:3].strip().rstrip(".").isdigit()]
    assert steps and all(x.rstrip().endswith("verified") for x in steps), text
    assert "the inserts first" in text  # the fixture's step_note


def test_gaps_lists_every_gap_and_every_allowed_warning_with_its_reason(pack):
    out, reply, result = pack
    gaps = (out / "GAPS.md").read_text()
    allowed = [d for d in result.diagnostics if d.suppressed_reason]
    for d in allowed:
        assert d.code in gaps and d.suppressed_reason in gaps, d.code
    for g in reply["gaps"]:
        assert g["what"] in gaps


def test_a_second_export_writes_identical_bytes(pack, tmp_path):
    out, _, result = pack
    export(result, "fab", out_dir=tmp_path)
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "README.md":  # the README's head names its out dir
            assert (tmp_path / "fab" / p.relative_to(out)).read_bytes() == p.read_bytes(), p


@pytest.mark.parametrize("kw, words", [({"part": "plate"}, "--part"), ({"each": True}, "--each")])
def test_the_pack_refuses_part_and_each_with_the_fix(pack, kw, words, tmp_path):
    _, _, result = pack
    with pytest.raises(ExportBlocked) as err:
        export(result, "fab", out_dir=tmp_path, **kw)
    assert words in str(err.value) and "aicad export FILE --format fab" in str(err.value)


def test_the_pack_refuses_a_build_without_checks(tmp_path):
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    result = build_file("parts/kit.py", root=root, checks=False)
    with pytest.raises(ExportBlocked) as err:
        export(result, "fab", out_dir=tmp_path)
    assert "--no-checks" in str(err.value) and err.value.code == "export-blocked"


def test_the_pack_refuses_a_failing_build(tmp_path):
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    (root / "parts" / "kit.py").write_text((root / "parts" / "kit.py").read_text().replace("M5, 16 * mm", "M5, 4 * mm"))
    result = build_file("parts/kit.py", root=root, deferred=True)
    assert not result.ok
    with pytest.raises(ExportBlocked) as err:
        export(result, "fab", out_dir=tmp_path)
    assert "screw_fits" in str(err.value)


def test_the_cli_writes_it(pack, tmp_path, capsys):
    from aicad.cli import main
    root = pack[0].parent.parent
    assert main(["export", str(root / "parts" / "kit.py"), "--format", "fab", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "fab" / "bom.csv").is_file()
    assert "fab/: " in capsys.readouterr().out


def test_mcp_and_actions_take_the_format():
    import typing
    from aicad import actions, mcp_server
    assert "fab" in actions.ACTIONS["export"].params["format"].choices
    assert "fab" in typing.get_args(mcp_server._ExportFormat)
````

The two names in the last test, `params["format"].choices` and `_ExportFormat`, are where the implementer finds today's choices list and literal (`actions.py:854`, `mcp_server.py:653`). If the literal is inline, the task names it `_ExportFormat` so the test can read it, which is a refactor with no behaviour change.

`tests/fixtures/f1_kit/` is created by this task: `project.toml` and `parts/kit.py`. It is about 80 lines, on Task 4's and Task 8's fixture classes.

Create `tests/test_f1_discovery.py`:

````python
"""F1 discovery (spec §6, §10.5): aicad help fab and its MCP resource cover the pack; --find leads to it; every pack
refusal names its fix; the skills name buy and the pack, not a docstring BOM; the API page lists the fab names."""
import anyio

from aicad.cli import main
from aicad.fab.help import fab_text
from aicad.help_pages import api_text


def test_help_fab_covers_the_pack():
    text = fab_text()
    for words in ("bom.csv", "parts/", "holes/", "cuts.tsv", "build-order.md", "GAPS.md", "shop frame",
                  "rule C", "2·d into tapped aluminium", "buy(", "step_note(", "build_order(", "at=", "order=",
                  "How to read a hole table", "ISO 2768-m", "comes with", "length to suit"):
        assert words in text, words
    assert main(["help", "fab"]) == 0


def test_the_mcp_serves_it():
    from aicad.mcp_server import FAB_URI, INSTRUCTIONS, create_server
    [served] = list(anyio.run(create_server().read_resource, FAB_URI))
    assert served.content == fab_text() and FAB_URI in INSTRUCTIONS


def test_find_leads_to_it(capsys):
    for words in (["bom"], ["build", "order"], ["hole", "table"], ["cut", "list"]):
        assert main(["help", "--find", *words]) == 0
        out = capsys.readouterr().out
        top = "\n".join(out.splitlines()[:6])  # the best hits come first
        assert "aicad help fab" in top or "docs/guide/fab.md" in top, (words, out[:400])


def test_the_api_page_lists_the_fab_names():
    text = api_text()
    for name in ("buy(", "step_note(", "build_order("):
        assert name in text, name


def test_the_skills_name_buy_and_the_pack():
    from aicad import skills
    for name in ("designing-an-object", "machining-parts"):
        body = skills.read(name)
        assert "buy(" in body and "--format fab" in body, name
        assert "bill of materials in the docstring" not in body, name
````

`skills.read(name)` stands for the skills module's own reader, as `tests/test_skills.py` uses it.

Create `tests/test_fuzz_f1_pack.py`. It is pure, over `gaps_md` and the README writer: for any list of `Gap`s and allowed diagnostics, every gap's `what` and every allow's code and reason appear once; a gap's `fill` is never empty (the writer refuses one, since "every gap names what would fill it"); and the output is the same for any order of the input, because the writer sorts by where, then what.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_pack.py tests/test_fuzz_f1_pack.py tests/test_f1_discovery.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.kernel.fab_export'`.

- [ ] **Step 3: Implement.** `kernel/fab_export.py`'s `export_fab`:
  1. Refuse as `export_cables` does, via `NO_CHECKS`-like texts: "`--format fab` needs a checked build: drop --no-checks (`aicad export FILE --format fab`)".
  2. If the result has no build-order check and the model declares none, run the default orders (`plan_order` with `default_at` on every assembly with more than one non-cable child). A failure becomes `ExportBlocked` with its message.
  3. Call, in turn:
     - `bom_rows` (Task 4);
     - `write_parts` (Task 3);
     - `write_xcaf` (Task 5);
     - `hole_rows` per made cnc part (Task 6);
     - `cut_rows` (Task 7);
     - `orders_of(result)` joined with `records_of`'s `StepNote`s (Task 9);
     - `gaps_md` over every `Gap` and every allowed diagnostic.
  4. Write each file with `\n` line ends and UTF-8, in a temporary directory swapped in at the end, so a failed export leaves no half pack.
  5. The README's head gives:
     - the SHA (`git rev-parse --short HEAD` of the project root where it is a repo, else "not a git checkout");
     - `aicad --version`;
     - "N checks passed, M allowed (GAPS.md)";
     - a table of the files.

  The cached re-export budget (spec §7, under 10s) is measured in Task 11. If it is over, `write_parts` and `write_xcaf` skip a file whose `Built.key`-derived name is already in `out/.fab-cache/` (a content-addressed copy), and this task's tests cover that path.

  The routing, CLI, MCP, actions and replies follow `cables`' lines one for one: grep `"cables"` in each file and add `"fab"` beside it. `replies.export_text` prints `fab/: N files (bom: P made, B bought, F fasteners, C by length; holes: H on K plates; build order: S steps verified; G gaps)`.

  `fab/help.py`'s `fab_text()` is a plain-text page, in the shape of `structure_text`:
  - the files;
  - each file's columns;
  - the shop frame;
  - rule C;
  - `buy`, `step_note` and `build_order`, each with an example;
  - `GAPS`;
  - "How to read a hole table", which goes from the shop-frame STEP to the CSV and on to the drill.

  `docs/guide/fab.md` is the same content as a guide page, and `--find` indexes it.

  The skills:
  - `designing-an-object/SKILL.md:87` and `decisions.md:46-64`: the docstring BOM becomes `buy(...)` in `checks()` and `aicad export FILE --format fab`;
  - `machining-parts/SKILL.md`: one line, "the shop's files: `aicad export FILE --format fab` (STEP per part in its shop frame, hole tables)".

- [ ] **Step 4: Run them and see them pass.** `uv run pytest tests/test_f1_pack.py tests/test_fuzz_f1_pack.py tests/test_f1_discovery.py tests/test_export.py tests/test_cli.py tests/test_mcp_server.py tests/test_actions.py tests/test_help_find_discovery.py tests/test_skills.py tests/test_meta.py -q -p no:randomly`. Expected: all pass. Then run Tasks 1 to 9's `tests/test_f1_*.py` and `tests/test_fuzz_f1_*.py` files, named one by one, in one run.

- [ ] **Step 5: Commit.** `F1 Task 10: export --format fab, README, GAPS, help fab, MCP, CLI, skills`, with the attribution lines.

---

### Task 11: The router's and the plotter's packs (model: opus)

Spec §8, §10.3; Decisions 3, 6 to 8, 20. `examples/router` writes its whole pack with `aicad export parts/router.py --format fab`:
- **`buy`:** every line of the router docstring's BOM prose becomes a `buy(...)` in `Router.checks()`, and the prose goes. Examples are the drivers, the PSU, the spindle's supply, the E-stop, the threadlocker and the chain's brackets, where they are not modelled.
- **`step_note`:** the probe's three hand notes become step notes:
  - "seat the heat-set inserts in the tray before it goes on";
  - "turn each motor on its square to put its lead toward the chain";
  - "the spoilboard is cut on the machine as its first job: drill its four countersunk holes by hand first, fit it, then surface it".
- **`build_order`:** one on the root, with `at=any_of([self.y.travel.to(-150*mm), self.y.travel.to(150*mm)])`, and one in `Stage.checks()`.

The plotter writes its pack with no declarations: the default orders, Decision 3. That exercises STL and 3MF, belts, a split base and an assembly with no cnc part.

`tests/test_f1_router.py` holds the pack's numbers against the probe's hand work.

**Files:**
- Modify:
  - `examples/router/parts/router.py`: the docstring (the BOM prose goes; "332 checks" stays, since `build_order` is deferred; a line on the pack), `checks()`;
  - `examples/router/lib/stage.py`: `Stage.checks()` gains `build_order(self)`;
  - `docs/guide/router.md` and `docs/guide/examples.md`: the pack, and the time it takes.
- Create (tests): `tests/test_f1_router.py`, `tests/test_f1_plotter.py`, `tests/test_fuzz_f1_router_pack.py`.
- Tests, edited: none planned. `tests/test_router.py` must pass untouched. A plain build of the router is the same 332 checks, with `deferred` listing 4. If `test_router.py`'s check count or `ALLOWED` must change, stop and report.
- Run also: run `tests/test_router.py` and `tests/test_plotter.py`, each alone in its own run.

**Interfaces:** consumes all of the above, and produces nothing new.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_f1_router.py`:

````python
"""F1 Task 11 (spec §8, §10.3): the router's whole pack against the baseline probe's hand work: the fasteners its
hand count gives, the hole tables its hand CSVs give (after the frame), the XCAF tree the feasibility study read,
and a build order that verifies with X's carriages on before either upright. One pack per module (about 6 minutes)."""
import csv
import itertools
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file, export

ROUTER = Path(__file__).parent.parent / "examples" / "router"
PROBE = Path(__file__).parent.parent / "docs" / "superpowers" / "practice" / "fab-probe-baseline" / "project" / "fab"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

HAND = {  # the probe's hand count (fab-probe-baseline/project/fab/bom.csv), by designation: qty
    "ISO 4762 M3x10": 96, "ISO 4762 M3x12": 48, "ISO 4762 M3x8": 4, "ISO 4762 M4x10": 4, "ISO 4762 M4x16": 14,
    "ISO 4762 M4x20": 20, "ISO 4762 M5x12": 8, "ISO 4762 M5x16": 20, "ISO 4762 M5x20": 16, "ISO 10642 M5x20": 4,
    "ISO 4762 M5x40": 4, "ISO 4762 M6x40": 18,
}


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root, deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    return root / "out" / "fab", reply, result


def _rows(pack):
    return json.loads((pack[0] / "bom.json").read_text())["rows"]


def test_the_fasteners_match_the_probes_hand_count(pack):
    got = {r["designation"]: r["qty"] for r in _rows(pack) if r["kind"] == "fastener" and not r.get("comes_with")}
    assert {k: got.get(k) for k in HAND} == HAND, {k: (got.get(k), v) for k, v in HAND.items() if got.get(k) != v}


def test_the_screws_the_graph_cannot_see_come_with_their_parts_or_are_gaps(pack):
    rows = _rows(pack)
    comes = [r for r in rows if r.get("comes_with")]
    assert sum(r["qty"] for r in comes if "M3" in r["designation"]) == 6  # the couplers' clamp screws
    assert sum(r["qty"] for r in comes if "M6" in r["designation"]) == 5  # the feet's studs
    gaps = (pack[0] / "GAPS.md").read_text()
    assert "HT_MB4A" in gaps and "length to suit" in gaps and "ClipSpec(base=" in gaps  # Decision 8
    assert not [r for r in rows if r["designation"].startswith("ISO 4762 M6x20")]  # the clamp grid: not screws


def test_alike_parts_share_a_row(pack):
    made = {r["used_on"]: r["qty"] for r in _rows(pack) if r["kind"] == "made"}
    assert any("cap_a" in k and "cap_b" in k for k in made), made
    assert any("brackets_l" in k and "brackets_r" in k and v == 4 for k, v in made.items()), made


def test_the_machined_parts_are_twenty_with_their_files(pack):
    made = [r for r in _rows(pack) if r["kind"] == "made" and r["process"] in ("cnc", "self")]
    assert sum(r["qty"] for r in made) == 20
    assert all((pack[0] / r["file"]).is_file() for r in made)


def test_every_probe_hole_table_lines_up(pack):
    """Each of the probe's hand tables (router.<path>.holes.csv: u, v from the part's min corner, on its axis) is
    the pack's table for that part under one of the 48 signed axis permutations, every hole within 0.01mm and of the
    same diameter."""
    out = pack[0]
    tables = sorted((PROBE / "holes").glob("router.*.holes.csv"))
    assert len(tables) == 18, tables
    for probe in tables:
        path = probe.name[len("router."):-len(".holes.csv")]
        [mine] = list((out / "holes").glob(f"*-{path}.csv"))
        theirs = list(csv.DictReader(probe.open()))
        ours = list(csv.DictReader(mine.open()))
        assert _aligned(theirs, ours), path


def test_the_assembly_step_reads_back_as_the_study_found(pack):
    from aicad.kernel.xcaf import read_back
    tree = read_back(pack[0] / "router.step")
    nodes = list(tree.walk())
    assert len({n.product for n in nodes}) == 47 and len(nodes) - 1 == 85
    assert len([n for n in nodes if n.product.endswith(" MGN12H")]) == 12


def test_the_build_order_verifies_with_xs_carriages_before_the_uprights(pack):
    text = (pack[0] / "build-order.md").read_text()
    steps = [x for x in text.splitlines() if x[:3].strip().rstrip(".").isdigit()]
    assert steps and all(x.rstrip().endswith("verified") for x in steps)
    names = [x.split()[1] for x in steps]
    first_car = min(i for i, n in enumerate(names) if n.startswith("x.carriages"))
    assert first_car < names.index("x.mplate") and first_car < names.index("left"), names
    assert names.index("y.bed") < names.index("y.rails[0]") and names.index("base") < names.index("y"), names
    for note in ("heat-set inserts", "on its square", "first job"):
        assert note in text, note


def test_no_unlisted_hole_and_every_hole_listed(pack):
    out, reply, _ = pack
    assert not [w for w in reply["warnings"] if w["code"] == "unlisted-hole"]
    rows = sum(len(list(csv.DictReader(p.open()))) for p in (out / "holes").glob("*.csv"))
    assert rows == 425


def _aligned(theirs, ours) -> bool:
    """Whether one signed axis permutation maps the probe's (axis, u, v, Ø) onto the pack's (face, x, y, z, size)."""
    ...
````

`_aligned` is spelled out by the implementer (about 30 lines):
1. For each of the 48 signed permutations of the pack's `(x, y, z)` and its box, map each pack row's mouth to the probe's frame: the probe's `u, v` are measured from the part's min corner, on the plane across its `axis`.
2. Match the probe's rows one to one by Ø (`dia_mm` against the pack's drill Ø, from `size`) and by position within 0.01mm.
3. Return True when one permutation matches every probe row.

The probe's rows that are not holes the pack lists are named in the failure message, so a difference can be read and either fixed or explained in the Outcome (spec §8: "or the Outcome says which differs and why").

Create `tests/test_f1_plotter.py` (one pack per module):
- every printed part has an `.stl` and a `.3mf` in `parts/`, in print pose;
- no `holes/` (no cnc part), and `README.md` says so;
- `build-order.md` comes from default orders ("default: no build_order declared") and every step is verified;
- the belts are in `cuts.md`'s stock block;
- the XCAF tree reads back with every instance.

Create `tests/test_fuzz_f1_router_pack.py`. It reads the router's pack, built once per process through a `functools.cache`d helper (Hypothesis cannot use a module fixture), from the module above, and draws:
- any BOM row: its `file` (if any) exists, its id is unique, and its `used on` paths are all leaves of the built tree;
- any hole row of any table: its mouth mapped back by the part's `frame` (`bom.json`) lies on an axis of its feature within 1e-6mm;
- any build step: each screw it names is a BOM fastener id, and each part it fits is fitted once in the whole order.

This file is heavy, because the pack takes about 6 minutes once per process. It runs in Task 12's fuzz run and in the suite, never alongside another heavy process.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_f1_router.py -q -p no:randomly`. Expected: it fails at `test_the_build_order_verifies_with_xs_carriages_before_the_uprights` (no step notes) and at the `buy`-dependent rows. If the default orders already pass, note it.

- [ ] **Step 3: Implement.**

The docstring's BOM prose maps to `buy(...)` lines, one per item, each with its `why` and the docstring's own source where it gives one, and nothing invented: an item with no designation in the docstring becomes `buy("<its words>", n, why=...)` as written. The three `step_note`s are attached to `self.tray`, to each stage's `motor` (in `Stage.checks()`) and to `self.y.spoil`. Add `yield build_order(self, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))` to `Router.checks()` and `yield build_order(self)` to `Stage.checks()`.

`docs/guide/router.md` gets a "The fab pack" section with the command, what it writes and the measured time (Task 12 fills in the figure).

- [ ] **Step 4: Run them and see them pass.** Run each in its own run, nothing else heavy running:
  1. `uv run pytest tests/test_f1_router.py -q -p no:randomly`;
  2. `uv run pytest tests/test_f1_plotter.py -q -p no:randomly`;
  3. `uv run pytest tests/test_router.py -q -p no:randomly`;
  4. `uv run pytest tests/test_plotter.py -q -p no:randomly`.

  Expected: all pass. Any `test_every_probe_hole_table_lines_up` mismatch is read row by row. A pack error is fixed in its task's module with a regression test. A probe error (the hand tables are the agent's own) is named in the Outcome draft that Task 12 completes.

- [ ] **Step 5: Commit.** `F1 Task 11: the router's and the plotter's packs, against the probe's hand work`, with the attribution lines.

---

### Task 12: The after-probe, the final review, the fuzz run, the suite, the budget and the close (controller-run)

No implementer: the controller runs this, as R2's Task 13.

1. **Merge master into `f1`** if it has moved. R3 works beside it on `structure/`, `tip_ok` and the connection graph's load roles (Decision 27). Resolve, then run `tests/test_router.py`, `tests/test_f1_router.py`, `tests/test_check_cache.py` and `tests/test_codes.py`, each heavy file alone. If R3 changed `Graph` or `tip_ok`'s inputs, re-read Decision 6: the clip screws are still not graph screws unless R3 made them so, in which case Task 2's `clip_screws` drops the duplicates and the hand count still holds.
2. **The fuzz run,** nothing else heavy running:

   `uv run pytest tests/test_fuzz_f1_occt_errors.py tests/test_fuzz_f1_screws.py tests/test_fuzz_f1_shop_frame.py tests/test_fuzz_f1_bom.py tests/test_fuzz_f1_xcaf.py tests/test_fuzz_f1_holes.py tests/test_fuzz_f1_cuts.py tests/test_fuzz_f1_states.py tests/test_fuzz_f1_build_order.py tests/test_fuzz_f1_pack.py -q -p no:randomly --hypothesis-profile=fuzz`

   Then `tests/test_fuzz_f1_router_pack.py` alone, under `fuzz`, and `tests/reach/test_fuzz_r2_states.py` alone, since Task 8 changed `states`. A falsifying example is a bug: fix it with a regression test before going on.
3. **The full suite, once** (about 40 minutes; run `pgrep -fl python` first, and nothing else may be running): `uv run pytest -q -p no:randomly`. Every failure is F1's to fix, since no test outside the tasks' lists may change.
4. **The budgets** (spec §7, §10.4). Each run starts from a clean copy of `examples/router` (`rm -rf .aicad out`).
   - **The cold build, back to back,** master against `f1`, twice each: `uv run --project <checkout> aicad build parts/router.py --no-skills --brief`. Its median must be at most 5s over master's.
   - **The pack:** `aicad export parts/router.py --format fab`, timed against the cold build in the same copy. It may add at most 300s.
   - **The cached re-export:** the same command again in the same copy, unchanged. It must take under 10s; if not, use Task 10's file cache (it has a test).

   The medians and loads go in the close. The router docstring's, `docs/guide/router.md`'s and `examples.md`'s times become the measured ones.
5. **The after-probe** (spec §10.6). One fresh Sonnet agent, on `f1` at its head, in `docs/superpowers/practice/fab-probe-after/`.
   - **Its brief** is the baseline's `BRIEF.md` with two lines changed (Decision 26): line 3 reads `aicad at f1 \`<SHA>\`, <date>. The F1 after-probe: the same brief and starting project as the baseline's.`, and "How to work"'s first bullet names `docs/superpowers/practice/fab-probe-after/project/`. Check the diff of the two briefs before the run: exactly those two lines differ.
   - **Its starting project** is the baseline's: `git archive 07c99c77 examples/router`, copied whole to `fab-probe-after/project/`. It has none of Task 11's declarations, so it exercises the default orders and `buy` from scratch.
   - **The score,** in `fab-probe-after/COMPARISON.md`, against the baseline's `metrics.md`:
     - every file the brief asks for written by aicad, with none by hand (the agent's report says which, per file);
     - every number it reports aicad's;
     - tool calls under 111;
     - stuck points under 10, none of them the baseline's 1 to 6;
     - wall time and API-equivalent cost (`evals/probe_runs.py`'s prices, stated) beside the baseline's 33m45s and $8.01;
     - the hole tables compared after `u, v` are mapped to the shop frame (Decision 26).

   A stuck point that is F1's is fixed, with its test, before the merge, or named as a carry-over with its reason.
6. **The final review:** the branch's whole diff against master (`git diff master...f1`), read against the spec's principles and this plan's Global Constraints:
   - every row sourced;
   - every gap in `GAPS`;
   - no unverified step;
   - every message naming its fix;
   - no `!r` of a value;
   - purity (`aicad.fab` in `PURE`);
   - no `except Standard_Failure` (Task 1's meta test);
   - the check cache's key for `BuildOrder`;
   - the Decisions here honoured, or changed with a reason.
7. **The close:**
   - **The F1 spec's Outcome section.** It covers:
     - what shipped;
     - the measured budgets;
     - the after-probe against the baseline;
     - the probe's hand work against the pack, every difference with its reason;
     - the `reach` states whose messages Task 8 changed;
     - the carry-overs below, and any new ones.
   - The roadmap's F1 row (`docs/superpowers/roadmap-backcast-cnc-router.md`).
   - Main spec §10's milestone row ("Milestone F1: done").
   - The full suite's count in the close commit's message.
   - The memory note for F1.

   Merge `f1` into master locally, then push master (`git push gitea master`).

## Success criteria → their tests or evidence

| Spec §10 | Where |
|---|---|
| 1. Screw lengths on fixtures: through, blind, counterbored, countersunk, insert, nut beyond (by rule C, Decision 4) | Task 2 `tests/test_f1_screws.py` (all), `tests/test_fuzz_f1_screws.py` |
| 1. Grouping across patterns and classes | Task 4 `tests/test_f1_bom.py::test_alike_parts_across_classes_are_one_row_and_own_row_keeps_its_own`; Task 11 `tests/test_f1_router.py::test_alike_parts_share_a_row` |
| 1. The shop frame: long side on X, thickness on Z | Task 3 `tests/test_f1_shop_frame.py::test_thickness_on_z_long_side_on_x_least_corner_at_the_origin`, `tests/test_fuzz_f1_shop_frame.py` |
| 1. The XCAF file reads back with its tree, names and placements | Task 5 `tests/test_f1_xcaf.py::test_it_reads_back_with_its_tree_names_and_placements`, `::test_two_processes_write_identical_bytes` |
| 1. Every hole on fixture plates at its true position (through, blind, tapped, counterbored, countersunk, side faces, plain, clip mount) | Task 6 `tests/test_f1_holes.py` (all), `tests/test_fuzz_f1_holes.py` |
| 1. `build_order` finds an order where one exists, refuses with the blocker where none does | Task 9 `tests/test_f1_build_order.py::test_the_order_goes_base_first_and_verifies`, `::test_carriages_go_on_before_the_uprights`, `::test_a_part_no_order_frees_names_its_blocker_and_a_proposal`; `tests/test_fuzz_f1_build_order.py` |
| 2. Every row has a source; every gap in `GAPS`; no unverified step; a failing build refused | Task 10 `tests/test_f1_pack.py::test_the_bom_has_every_kind_and_every_row_a_source`, `::test_gaps_lists_every_gap_and_every_allowed_warning_with_its_reason`, `::test_the_build_order_is_numbered_and_every_step_verified`, `::test_the_pack_refuses_a_failing_build` |
| 3. The router and the plotter write their whole packs; the router matches the probe's hand work; its order verifies | Task 11 `tests/test_f1_router.py` (all), `tests/test_f1_plotter.py` |
| 4. Speed: cold build +5s at most; pack +300s at most; a cached re-export under 10s | Task 12 step 4; Task 9 step 5 (the orders' time); Task 9 `test_f1_build_order.py::test_the_check_cache_replays_it` |
| 5. `help fab`, refusals naming their fixes, `--find bom` and `--find "build order"` | Task 10 `tests/test_f1_discovery.py`; `tests/test_f1_pack.py`'s refusal tests |
| 6. The after-probe | Task 12 step 5 |
| (Controller) OCCT's exceptions caught on Linux | Task 1 `tests/test_f1_occt_errors.py`, `tests/occt/test_occt_064.py` |

## Carry-overs

Found while planning; not in F1:

1. **Clip screws as graph screws** (Decision 6). Once R3 settles `Graph`'s load roles, a clip's screws join the graph, so `reach` and `build_order` drive them.
2. **The HT_MB4A's base thickness** (Decision 8): a fetched sheet, so the router's 8 clip screws get a stock length, and `HT_SCREW`'s three TDS split per sheet.
3. **A crimp contact for JST XH at 0.5mm²** (Decision 20), and `Terminal.contact` filled per catalogue terminal.
4. **A held-up check of what remains** (`LIMITS`): support-first makes the orders plausible, and nothing checks them as held.
5. **A cheaper sweep.** `build_order`'s cost is mostly failing sweeps (the study §1.3: three parts are 27.7s of Y's 67.5s). A cheaper sweep would bring the pack's run under a minute.
6. **Per-hole positional tolerances and drawings** (spec §9): the roadmap's M7 and M8.
7. **The spoilboard's bootstrap** (the probe's stuck point 9) is a step note, not a modelled state.

## Self-review

- **Spec coverage:**

  | Spec | Tasks |
  |---|---|
  | §1.1 | 2, 4 |
  | §1.2 | 4 |
  | §1.3 | 2 |
  | §2.1 | 3 |
  | §2.2 | 5 |
  | §3 | 6 |
  | §4 | 7 |
  | §5 | 8, 9 |
  | §6 | 10 |
  | §7 | twelve tasks (the study was task 1, done; Task 1 here is the controller's addition), under the 14-task split line |
  | §8 | 11 |
  | §9 | out of scope, and nothing here builds it |
  | §10 | the table above |

  The changes after the feasibility study:

  | Item | Where |
  |---|---|
  | 1 | Decision 2, Task 9 |
  | 2 | Decision 22, Tasks 8 and 9 |
  | 3 | Decision 21, Task 8 |
  | 4 | Task 5 |
  | 5 | Task 6 |
  | 6 | Decision 4, Task 2 |
  | 7 | Decisions 9 and 10, Task 2 |
  | 8 | the tests' counts |

- **Placeholders.** Each task gives its tests in full and its implementation as signatures plus the study's code to port, named by file and function. The rest is filled in by the implementer:
  - the six per-site bodies in Task 1;
  - `_aligned` in Task 11;
  - Task 10's fixture project.

  Each is described closely enough to write, and each is pinned by its own assertions.
- **Types and names.** One spelling is used throughout, and the Names table lists each name with its task.
- **Order.** Each task stands on the ones before it:
  1. the exception tuple first, since every later kernel module catches with it;
  2. screws (2);
  3. the frame (3);
  4. the BOM on both (4);
  5. the STEP on the BOM's names (5);
  6. holes on the frame and screws (6);
  7. cuts on the BOM (7);
  8. states (8);
  9. the order on states (9);
  10. the command on all of them (10);
  11. the machines (11);
  12. the close (12).
- **What could go wrong:**
  - the pack's 300s budget, if the guided sweeps cost more than the study's sweeps did (Task 8 step 5 and Task 9 step 5 measure it first; the split clause is Decision 25);
  - `reach` messages changing under the guided way out (Task 8 stops and lists them);
  - the probe's hand tables disagreeing with the pack (read row by row: Task 11 step 4);
  - R3 moving `Graph` (Task 12 step 1);
  - `OCCT_ERRORS`' import time (Decision 0).
