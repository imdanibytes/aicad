# OpenCascade issues found while building aicad

A living catalog of OpenCascade (OCCT) behaviours that **crash**, **mislead** or **produce wrong geometry**, and how aicad handles each. The kernel is OCCT 8.0.1 through OCP (`cadquery-ocp` 8.0.1, build123d on top); every figure below was measured on that version unless an entry says otherwise.

It exists so that a person (or an agent) about to touch `src/aicad/kernel/` can see what the kernel is already known to get wrong, why a guard is there, and which guards are measured thresholds rather than documented OCCT behaviour. It is also the list to work from if aicad ever reports issues upstream or moves to a newer OCCT: each entry says what would have to be re-checked.

Nothing here has been reported upstream. "Candidate for upstream report" marks entries where a minimal repro exists; it is not a promise to file.

## Rules

- **New findings get an entry when found**, in the same commit as the guard, refusal or workaround that handles them (standing rule in `.superpowers/sdd/m2b-constraints.md`). An unhandled finding still gets an entry, with status `open`.
- **Facts only, each traceable.** Cite the test, the source file or function, the report or the commit that shows it. Where a source is ambiguous or a figure did not reproduce, say so. Do not write a repro that has not been run.
- **Every entry has a minimal standalone repro test** in `tests/occt/` (pure OCP, no aicad), asserting the current wrong behaviour so it fails when OCCT fixes it; an OCCT upgrade that fails one means re-check that guard. Its failure message names the entry, the OCCT version and the guard. Native crashes and hangs run in a subprocess (see `tests/occt/test_occt_001.py`). An entry with no test says why in its **Repro test** field (not reproduced at the current OCCT, with what was tried, or aicad-level, not OCCT).
- **Run native-crash probes quietly**: `uv run python tools/quiet.py script.py`, or inside pytest or the fuzz isolation worker (`tests/kernel/fuzz_isolation.py`). A bare `python script.py` opens a macOS crash dialog per segfault.

### How to add an entry

1. Take the next free ID (`OCCT-0NN`; IDs are never reused or renumbered). Put the entry in the section for its operation, or start a section.
2. Fill every field below. Write "not recorded" or "unknown" rather than guessing.
3. If it crashes natively, also add the program to `tests/kernel/test_known_crashes.py` and, only for a new op or a new builder call site, to `KNOWN_CRASHES` / `KNOWN_SITES` in `tests/kernel/fuzz_isolation.py` (that file says to add there only with a program that shows OCCT crashing).
4. Write `tests/occt/test_occt_0NN.py`: the smallest pure-OCP input, asserting today's wrong behaviour, its module docstring the entry's title and what, input, expected and actual; its failure message "OCCT-0NN appears fixed in this OCCT version (<version>): re-check the guard at <file:function> and the catalog entry". Run it with `uv run pytest -q -p no:randomly tests/occt/test_occt_0NN.py`.
5. Add a row to the index table at the end.
6. Cross-link the entry from the code comment at the guard (`OCCT-0NN`) when practical.

### Fields

| field | meaning |
|---|---|
| **Operation / API** | the OCCT class or function |
| **Class** | `native crash`, `wrong geometry (silent)` (OCCT returns it and nothing flags it, unless aicad's guard does), `wrong geometry (detected)` (OCCT's own result is flagged invalid or a check of ours sees it), `nondeterminism`, `misleading error`, `precision` |
| **Symptom** | what you see |
| **Trigger** | smallest known input, with test or fixture paths |
| **Cause** | only if known |
| **aicad's handling** | guard, refusal, workaround, post-check, isolation: file and function (line numbers as of the commit that last edited this file; they drift, function names do not) |
| **Status** | `handled` (no known input gets through wrong), `partially handled`, `open` |
| **Found** | milestone and task, or commit |
| **Upstream** | whether worth reporting |
| **Repro test** | its `tests/occt/test_occt_0NN.py` and what it pins, or `none:` and why (not reproduced at OCCT 8.0.1 with what was tried, or aicad-level) |

Spec sources: `docs/superpowers/specs/2026-09-26-aicad-design.md` (spec), cited by section (§5.2 shape construction, §5.5 error causes, §5.6 worker, §10 carry-overs). Research: `docs/sources/2026-10-01-shell-investigation.md` (shell research). Spikes: `docs/superpowers/practice/milestone-2b-spike.md`, `docs/superpowers/practice/milestone-0-results.md`, `docs/superpowers/practice/milestone-2a-spike.md`. Reports: `.superpowers/sdd/*-report.md` (git-ignored working notes; cited by file name).

---

## A. Native crashes and hangs

### OCCT-001: `BRepFilletAPI_MakeFillet::Build` segfaults on some bodies

- **Operation / API:** `BRepFilletAPI_MakeFillet` (`Build`), reached via `ops.fillet` -> `shape_or_raise`.
- **Class:** native crash.
- **Symptom:** the process dies with SIGSEGV. In a real build the worker is killed and the client reports `kernel-crash` (spec §5.6).
- **Trigger:** four recorded classes, each a fuzz program in `tests/kernel/test_known_crashes.py`:
  - fillet radius about equal to the wall of a thin shell: `FILLET_ON_THIN_SHELL` (random seed 41; part form `tests/fixtures/projects/worker/parts/crash.py`, shell open at `right`, then the edges of `front` filleted, both by 3.713418323542908 / 2);
  - fillet after a boss, fillets and a chamfer: `FILLET_AFTER_FILLET_AND_CHAMFER`;
  - fillet of every edge of a face a loft stands on (outer edges and the concave ones round the loft's foot): `FILLET_AT_A_LOFTS_FOOT_AFTER_CHAMFER` (fuzz seed 2), `FILLET_AT_A_LOFTS_FOOT` (seed 3);
  - the failure is reachable on loft-fused faces only since M2b made lofts (spec §10 "OCCT crashes", fillet bullet).

  Seed 16 of the 40-seed sweep was "a fillet with its radius equal to the shell wall" (`followups-report.md` §3 concerns); six fillet seeds (4, 16, 18, 35, 37, 38) crashed there and were not recorded individually.
- **Cause:** unknown. The loft case still crashes with aicad's planar-side rebuild disabled, so it is OCCT's fillet on `ThruSections` geometry, not the rebuild (`m2b-task-4-report.md` concern 1). For the others no raw-OCCT confirmation is recorded.
- **aicad's handling:** not avoided, only contained. The build worker is a separate process, so a crash is a `kernel-crash` diagnostic and the worker restarts (`aicad/worker.py`, `aicad/client.py`; spec §5.6). Fuzz isolation runs each fuzz call in a worker and passes a crash as known only when the last noted op is `fillet` **and** the Python stack stands at `ops.shape_or_raise`'s `op.Build()` called from `ops.fillet` (`tests/kernel/fuzz_isolation.py`: `KNOWN_CRASHES["fillet"]`, `KNOWN_SITES["fillet"]`, `known_site`). Each program is re-run in a fresh process to confirm OCCT still crashes (`test_the_program_still_crashes_occt`).
- **Status:** open (the crash is not preventable by a pre-check we know of; its effect is contained).
- **Found:** M1a (first segfault, `ed047dc`, 2026-09-26); second class `82e002c`; loft foot M2b Task 4 / `44c5701`.
- **Upstream:** candidate for upstream report only after a raw-OCCT repro is extracted: the recorded repros are aicad programs, not BREP + raw calls.
- **Repro test:** `tests/occt/test_occt_001.py`: a 10mm cube shelled 1mm open at +X, the four edges of its -Y face filleted r1 (the wall) dies with SIGSEGV in `Build` (subprocess). Three of the four edges, or the same fillet on the unshelled box, build. A raw-OCCT repro, smaller than the recorded fuzz programs.

### OCCT-002: `StripeStatus` of a failed fillet's contour segfaults

- **Operation / API:** `BRepFilletAPI_MakeFillet::StripeStatus` (per faulty contour).
- **Class:** native crash.
- **Symptom:** asking a failed fillet why it failed crashed the process.
- **Trigger:** `tests/kernel/test_fuzz_ops.py` `REGRESSIONS["stripe_status_of_failed_fillet_segfaults"]` (two bosses, then two fillets, the second failing).
- **Cause:** unknown; the crash is in OCCT's status query, after a failed `Build`.
- **aicad's handling:** never asked. `ops._builder_status` reads `IsDone`, `NbFaultyContours` and `FaultyContour` only, and its docstring says why (ops.py `_builder_status`).
- **Status:** handled (avoided).
- **Found:** fuzz, commit `ad77309` (2026-09-28).
- **Upstream:** worth reporting only with a raw repro; none extracted.
- **Repro test:** `tests/occt/test_occt_002.py`: two stacked boss boxes on a 10 x 30 x 50 box, the upper boss's -X face filleted r0.499995: `Build` fails with `NbContours` 4, `NbFaultyContours` 1 and `FaultyContour(1)` = 5, past the last contour; `StripeStatus(5)` dies with SIGSEGV (subprocess). The likely cause is that out-of-range index.

### OCCT-003: `MakeThickSolidByJoin` segfaults on some bodies

- **Operation / API:** `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` (join `GeomAbs_Arc`, `Intersection=False`, tolerance `SHELL_TOL` 1e-3), the first OCCT call `ops.shell` makes.
- **Class:** native crash.
- **Symptom:** SIGSEGV inside the call, before any of aicad's code looks at a result.
- **Trigger:** `tests/kernel/test_known_crashes.py`:
  - `SHELL_ACROSS_SPLIT_CHAMFER` (28 x 37 x 26 box, four edges of `right` chamfered 1.84mm, a 1.83mm slot pocketed from `left` that runs out through the back-right chamfer and splits it in two; opening just the two halves of the split chamfer crashes at any thickness 0.5-1.9mm, builds at 2.5 and 3mm);
  - `SHELL_HOLE_THROUGH_CHAMFERS` (10mm cube, edges of `back` chamfered 0.5mm, an r3 through hole breaking into the top and bottom chamfers, shelled open at `top`: crashes at every thickness tried, 0.01-2mm);
  - `SHELL_AFTER_TAPER_AND_HOLES` (tapered prism and two holes, open at `top`: 0.05mm builds, 0.1-1mm crash, the nearest faces 1.17mm apart).

  The comment on `SHELL_ACROSS_SPLIT_CHAMFER` and `followups-report.md` §3 both record that the raw OCCT call on the body read back from BREP crashes too (calling OCCT with nothing of aicad around it).
- **Cause:** unknown. The inputs are valid solids with ordinary openings and in-range thickness, so "no refusal rule we could state would catch these" (`followups-report.md`).
- **aicad's handling:** contained, not avoided; same mechanism as OCCT-001 (`KNOWN_CRASHES["shell"]`, `KNOWN_SITES["shell"]` = `ops.shell` at `op.MakeThickSolidByJoin(`).
- **Status:** open.
- **Found:** fuzz seeds 21, 24, 28; `2d4ea90` (follow-ups after M2b Task 2).
- **Upstream:** candidate for upstream report: raw-OCCT reproduction on a BREP is recorded in two sources, but the BREP files are not in the repo (regenerate from the programs).
- **Repro test:** `tests/occt/test_occt_003.py`: `SHELL_HOLE_THROUGH_CHAMFERS` rebuilt in raw OCP (10mm cube, +Y edges chamfered 0.5, an r3 hole along Z at y = 6.5625 breaking into the chamfers, shelled 0.5mm open at +Z) dies with SIGSEGV in `MakeThickSolidByJoin` (subprocess). The other two programs were not rebuilt.

### OCCT-004: `BRepOffsetAPI_DraftAngle::Build` segfaults

- **Operation / API:** `BRepOffsetAPI_DraftAngle::Build` (native frames `Draft_Modification::Perform`, and `BRepTools::EvalAndUpdateTol` under it), at `faceops.draft`'s `op.Build()`.
- **Class:** native crash.
- **Symptom:** SIGSEGV before any query of aicad's runs.
- **Trigger:** `tests/kernel/test_known_crashes.py`:
  - `DRAFT_BETWEEN_CHAMFERS` (fuzz seed 4): 10mm cube, edges of `back` then of `left` chamfered 0.5mm, `left` drafted -4.57deg about its top chamfer's edge (pull +z);
  - `DRAFT_UNDER_A_CONE` (seed 9): cube with an r1 hole and a cone (a triangle revolved 360deg) standing on `back`, `back` drafted 1.86deg about its bottom edge;
  - `DRAFT_UNDER_A_CONE_TILTED_PULL` (seed 7): the same after `bottom` was drafted, so the pull is tilted.

  Each body, written to BREP and read in a fresh process with nothing of aicad imported, crashes the same raw call (one `Add`, same direction, angle and plane, then `Build`; exit 139) (`m2b-hardening-report.md` §2a). The inputs are planar faces of valid solids, neutral plane through an edge of the face, angles under 5deg.
- **Cause:** unknown. Two input shapes are common: a drafted face bordered by chamfers on several sides, and a face with a revolved cone standing on it (spec §10).
- **aicad's handling:** contained as OCCT-001 (`KNOWN_CRASHES["draft"]`, `KNOWN_SITES["draft"]` = `faceops.draft` at `op.Build()`). No pre-check: spec §10 notes that one refusing those shapes "could turn some crashes into clear errors"; it was not tried.
- **Status:** open.
- **Found:** fuzz seeds 4, 7, 9, harden (M2b hardening, `e750dca`, 2026-09-30).
- **Upstream:** candidate for upstream report (raw repro confirmed by the hardening report; BREPs not kept).
- **Repro test:** `tests/occt/test_occt_004.py`: `DRAFT_BETWEEN_CHAMFERS` rebuilt in raw OCP (10mm cube, +Y then -X edges chamfered 0.5, -X drafted 4.57deg about z = 9.5, pull +Z) dies with SIGSEGV in `Build` (subprocess); 2deg builds. The cone cases were not rebuilt.

### OCCT-005: `ShapeType()` of a null shape segfaults

- **Operation / API:** `TopoDS_Shape::ShapeType()` on the null shape that `BRepPrimAPI_MakeRevol.Revol().Shape(edge)` returns for an edge lying on the axis.
- **Class:** native crash.
- **Symptom:** asking a null shape its type crashes OCCT instead of raising.
- **Trigger:** revolve a sketch with an edge on the axis (e.g. a rect with one side on the axis) and ask the result of `Shape(edge)` for `ShapeType()`. Documented in `docs/superpowers/practice/milestone-2b-spike.md` §2; `tests/kernel/test_tapered_histories.py` line 366 asserts `sweep.Shape(sf.edges[3]).IsNull()` with the comment "never ask a null shape its type" (no test calls `ShapeType()` on it, by design).
- **Cause:** unknown (null-handle dereference).
- **aicad's handling:** `sweeps.revolve` asks only `IsNull()` of that shape (docstring and body); an on-axis edge's `side[key]` is recorded as known with no face (spec §5.2 Revolve).
- **Status:** handled (avoided).
- **Found:** M2b Task 1 spike (2026-09-29).
- **Upstream:** low value (a null-dereference on documented misuse), no standalone repro recorded.
- **Repro test:** `tests/occt/test_occt_005.py`: `ShapeType()` of the on-axis edge's null `Revol().Shape(edge)` (a 2 x 3 rectangle with one side on the axis, 360deg), and of a bare `TopoDS_Shape()`, each die with SIGSEGV (subprocess).

### OCCT-006: OCCT can spin forever in native code, holding the GIL

- **Operation / API:** any builder; no single call is named in the sources.
- **Class:** native crash (hang).
- **Symptom:** a build never returns; Ctrl-C cannot reach Python.
- **Trigger:** none recorded as a minimal repro. The sources state the fact (`aicad/worker.py` module docstring and `_watchdog`, `aicad/client.py`, `aicad/supervise.py`, spec §5.6, §6 "Timeout", §10); no OCCT input that hangs is named in what was read.
- **Cause:** unknown.
- **aicad's handling:** a build worker with a timeout whose watchdog is `faulthandler.dump_traceback_later(limit, exit=True)`, a C thread that needs no GIL (`worker._watchdog`); the client kills the worker's process group and reports `kernel-timeout` after 120s by default (the MCP server and the CLI: 600s since R1 batch 9); the CLI forks a supervisor with `--timeout` / `AICAD_TIMEOUT` (`aicad/supervise.py`); fuzz calls past `TIMEOUT` are `FuzzHang`, never a known crash (`fuzz_isolation.py`).
- **Status:** partially handled (detected and killed after the timeout, not avoided).
- **Found:** M2b close (`b3dd6a0`), harden-m2 CLI timeout.
- **Upstream:** no repro; not reportable as is.
- **Repro test:** none: no hanging input is recorded (see Trigger), so there is nothing to pin. OCCT-039 was a candidate and did not reproduce in raw OCP.

### OCCT-050: `BRepBuilderAPI_MakeFace(plane, wire, True)` segfaults on a small circle far from the origin

- **Operation / API:** `BRepBuilderAPI_MakeFace(gp_Pln, TopoDS_Wire, OnlyPlane=True)`, reached via `kernel.sketch.sketch_face` (every Extrude, Revolve and Loft section).
- **Class:** native crash.
- **Symptom:** the process dies with SIGSEGV inside the call (the C stack ends in `PerformApprox` in `libTKGeomBase`, projecting the wire's edge on the plane). Nearer in, the same call raises `Standard_Failure` ("NCollection_Array1::Resize"), which aicad catches as `feature-failed`.
- **Trigger:** a 34.65mm circle in the XZ plane centred at x = 1e200 (segfault); at 1e50 it raises; at 1e30 the face is done. Found by the R1 API fuzz (`tests/test_fuzz_api.py`, fuzz B21): `DragChain("IGUS_08_10_R25", stroke=2e291*mm, pitch=1.68e15*mm)` put its bend's ring 5e290mm out (`kernel/sketch.py` `sketch_face`, the `MakeFace` line). The same fuzz found `BallScrew("SFU1204", length=3.6e81*mm)` spinning in its fuse past 60s (an OCCT-006 hang, not isolated in raw OCP).
- **Cause:** unknown; at that distance a 35mm circle is far below one ulp of its centre's coordinate (about 1e184 at 1e200), so the projection works on degenerate geometry and is not guarded.
- **aicad's handling:** refused before OCCT sees it. `kernel/sketch.py` `_check_far` refuses a sketch whose plane origin or any size is past `parts.bought.SIZE_LIMIT` (1e6mm, a kilometre, aicad's bound) or is not finite (`feature-failed`, naming the limit); the bought parts refuse their lengths past it at the user's line (`parts.bought.check_size`: DragChain's stroke, pitch and position, BallScrew's length and journal, Extrusion's length, Spindle's nose, EndMill's insert; `PartError` `bad-part`). Batch 10.
- **Status:** handled (avoided).
- **Found:** R1 fuzz backfill (2026-10-13), triage candidate 22.
- **Upstream:** candidate for upstream report (a one-edge wire is a minimal repro), though the input is absurd.
- **Repro test:** `tests/occt/test_occt_050.py`: the circle at 1e200 dies with SIGSEGV in the call (subprocess); at 1e50 it raises `Standard_Failure`; at 1e30 the face is done. aicad's guards: `tests/kernel/test_far_sketch.py`.
- **Linux x86_64 (OCP 8.0.1):** 1e30 is done and 1e200 dies with SIGSEGV (exit -11) in the call, as on macOS; at 1e50 the raised class is `Standard_RangeError`, not `Standard_Failure`. In OCP 8.0.1 on Linux every OCCT exception class derives straight from `Exception`, none from `Standard_Failure` (`issubclass(Standard_DomainError, Standard_Failure)` is False), so `except Standard_Failure` does not catch it there. `sketch._check_far` refuses the input before OCCT sees it, so the guard holds either way. `test_occt_050.py` keys the 1e50 expectation on `sys.platform`.

### OCCT-059: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform` segfaults on a valid holed disc

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a holed planar face, as `kernel/sections.py` `_core` offset a printed member's slice to find the core under its walls.
- **Class:** native crash.
- **Symptom:** the process dies with SIGSEGV inside `Perform`. Before R2 fix C2, `region` on this face (walls 1.0, φ 0.5) died the same way, so a build reading such a printed member would have been a `kernel-crash`.
- **Trigger:** a disc r20 (one circle edge) with an obround slot hole 12 long, r1, centred at (4, 12) (two lines and two `GC_MakeArcOfCircle` arcs, the wire reversed) and a round hole r5 at (10, -5). The face is valid under `BRepCheck_Analyzer` and no hole comes within 3.3mm of the outline or of the other: it crashes at every t tried, 0.2 to 3, so not at a pinch. Either hole alone offsets; `GeomAbs_Arc` offsets it; the slot at (0, 12) or the round hole at (0, -5) offsets. Found by R2 fix C2 re-running the C re-review's realistic-wall probe (`.superpowers/sdd/probes/crr/corefuzz2.py`, seed 1, trial 3391 of 4000: one face in about 12,000 drawn); 150 random unpinched slot-and-hole discs did not crash.
- **Cause:** unknown.
- **aicad's handling:** avoided. `kernel/sections.py` `region` never offsets a holed face whole: it reads its core loop by loop (`_loops_core`: each loop offset alone, a round one exactly, which offsets here) and, where a loop will not offset, erodes the face by booleans (`_eroded`, R2 fix C3: no offset at all). R2 fix C2 kept the whole-face offset (`_core`) as the loops' fallback; C3 asks it of hole-free faces only, so no holed face reaches it. Not added to `tests/kernel/test_known_crashes.py`: no aicad program reaches the call.
- **Status:** handled (avoided).
- **Found:** R2 fix C2 (2026-10-15).
- **Upstream:** candidate for upstream report (a disc with two holes, pure OCP).
- **Repro test:** `tests/occt/test_occt_059.py`: the face dies with SIGSEGV in `Perform` at t 0.2 and 1 (subprocess); either hole alone, and `GeomAbs_Arc`, are done. aicad's guard: `tests/structure/test_printed_core.py::test_the_face_whose_whole_offset_segfaults_is_read_loop_by_loop` (`region` on it, in a subprocess, reads "loops").

### OCCT-060: `BRepOffsetAPI_MakeOffset(face, join).Perform` segfaults on any inward offset of a one-edge circle of r ≤ 1

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, join).Perform`, inward, on the face of a one-edge circle wire: `Perform(-t)` on the plane `BRepBuilderAPI_MakeFace(wire, True)` finds for it, or `Perform(+t)` on that plane turned over (`BRepBuilderAPI_MakeFace(gp_Pln(location, -axis), wire, True)`), the same inward offset; as `kernel/sections.py` `_loop_offset` retried a hole loop OCCT-056 offset the wrong way, laid turned over (R2 fix C to C2).
- **Class:** native crash.
- **Symptom:** the process dies with SIGSEGV inside `Perform`. Through aicad: a `process = "fdm"` 20 x 20 x 50 `Box` with `Holes(2 * mm).through(self.body.top)`, sliced as a member is (`slice_regions(shape, (0, 0, 1), 25, 1.2, 0.563)`, `kernel/members.py`'s call), exited 11 at `de2e44c4` (R2 fix C2): its bore's loop, laid reversed in its face (OCCT-056), failed the area check and was laid again turned over. A printed member with a bore of Ø2 or less along it (an M2 tap drill, a pin hole) ended its `holds`/`tip_ok` build in `kernel-crash`.
- **Trigger:** the face is valid under `BRepCheck_Analyzer`, FORWARD, of area πr². It crashes for every r ≤ 1.000 tried (0.2, 0.5, 1), at every inward t tried (0.01 to 5), with either join, either circle sense, centred at the origin or at (30, −20) (the C2 re-review: (3, 2), (100, 100) too). On its own plane: `Perform(-t)`, r 0.5 at t 0.1 and 0.3, r 1.0 at t 0.01 and 0.3, r 0.2 at 0.05 (the final review's C3 deep-dive, R2 fix H1). Controls: the outward offsets are done (`Perform(+0.3)` on its own plane, `Perform(-0.5)` turned over); r 1.001 does not crash (done on its own plane; "not done" turned over at +1.2). Found by the R2 fix C2 re-review (`.superpowers/sdd/probes/c2rr/turned2.py`, `dsl_bore.py`; its sweep: 488 crashes in 3,000 holed faces, every one with a round hole of r ≤ 1); widened to the own plane by the final review (2026-10-15, m23: this entry, its Index row and the repro first said "turned over plus +t", which is the same inward offset).
- **Cause:** unknown (r 1 is suspiciously round: a fixed tolerance or step in the offset's circle handling, not investigated).
- **aicad's handling:** avoided. Since R2 fix C3 `kernel/sections.py` never offsets a round loop with OpenCascade and never lays a loop turned over; since R2 fix H1 `_loop_offset` itself sends a one-edge circle to `_disc` (the circle r ± t, exactly; only its caller, `_loops_core`, did), so no caller can hand one to `MakeOffset`; a loop OCCT offsets the wrong way fails its exact offset area and the face is eroded by booleans (`_eroded`). `kernel/sketch.py`'s `_wires_and_edges` (`Perform(-d)`, a sketch's inradius by bisection) never receives one: a circle sketch's inradius is its closed form (`core.sketch.inradius_of`), and only `points` polygons and paths, of two edges or more, are bisected. Not added to `tests/kernel/test_known_crashes.py`: no aicad program reaches the call.
- **Status:** handled (avoided).
- **Found:** the R2 fix C2 re-review (2026-10-15, Critical 1); catalogued in R2 fix C3; widened in R2 fix H1.
- **Upstream:** candidate for upstream report (one circle, pure OCP).
- **Repro test:** `tests/occt/test_occt_060.py`: the r1 circle of either sense (`GeomAbs_Intersection`, t 1.2) and an r0.5 one (`GeomAbs_Arc`, t 0.2), valid on the turned plane, die with SIGSEGV in `Perform(+t)`; on its own plane r0.5 at −0.1 and (arc) −0.3, r1 at −0.01 and (clockwise) −0.3 die in `Perform(-t)` (each in a subprocess); the outward offsets are done, r 1.001 is not done turned over and done on its own plane. aicad's guards: `tests/structure/test_printed_core.py::test_a_printed_bar_with_a_small_bore_builds_and_reads_its_core` (the bar, bores Ø0.6 to Ø2 from either end, in a subprocess), `::test_a_round_loop_is_offset_exactly_never_by_opencascade` and `::test_loop_offset_offsets_a_one_edge_circle_exactly_itself`.

### OCCT-062: `BRepAlgoAPI_Cut` segfaults or never returns cutting a grown one-edge ellipse from a rectangle

- **Operation / API:** `BRepAlgoAPI_Cut(rectangle, grown)`, `grown` the face of the one wire `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(t)` makes of a small one-edge ellipse's face; as `kernel/sections.py` `_loops_core` cut a hole's grown loop (`_loop_offset`) from its outline's offset before R2 fix H1.
- **Class:** native crash, and a hang.
- **Symptom:** the process dies with SIGSEGV inside the cut (t 2.6), or the cut is still running after minutes (t 2.7: over 5 minutes; t 2.6327 did either, run to run). Through aicad: `region` on a flat face, a rectangle with such an ellipse hole, at walls past the hole's size, read its core loop by loop and died or hung in `_cut`; `_eroded` reads the same face right in 0.19s (88.7529mm² against 88.7530).
- **Trigger:** an ellipse of semi-axes 0.4943541779997582 and 0.4404524112915817 about (1.7504858144947306, −2.264521343736785), its major axis along (−0.1369, 0.9906), its one-edge wire reversed (as a hole's loop runs in its face), made a face and grown by t; a rectangle ±9.8258 by ±7.8189 shrunk by t. Both faces are valid under `BRepCheck_Analyzer`. Controls: t 2.5 is done; the forward (anticlockwise) wire grown at 2.6 is done; the grown face converted with `BRepBuilderAPI_NurbsConvert` first is cut at 2.6, 2.6327 and 2.7. Found by the final review's C3 deep-dive (2026-10-15, I6): a 571-face fuzz against shapely (`c3rev-13273/rev/fz.py`, seed 3) read 0 wrong cores and 0 errors but met 5 events, one SIGSEGV and four still running after 90s, all flat faces with an ellipse hole of semi-major 0.22 to 0.99 and walls 1.1 to 2.63 (5 of about 35 such faces); `rev/min364.py` is the pure-OCP minimum. Reachability from a build is not shown: the DSL has no ellipse sketch, and 358 oblique small bores (r 0.25 to 1.2, 10 to 75°) sliced through `slice_regions` give analytic ellipse edges and all read "loops" with no crash; but `region` on a valid face is exposed.
- **Cause:** unknown (the grown loop is an offset curve, not an ellipse; the boolean on it fails where the same face as a B-spline does not).
- **aicad's handling:** avoided. Since R2 fix H1 `kernel/sections.py` `_loop_offset` never offsets a one-edge loop that is no circle (an ellipse): it returns None and the face is eroded by booleans (`_eroded`: the face less each edge's strip, a curve's as 64 arcs, `_arcs`, and each reflex corner's mitre, no offset at all; a second pass with a disc of t at each join of a curve's arcs, for at most two curves, where a sliced ellipse's B-spline left slivers), its pieces checked (`_core_ok`). A curved loop of more than one edge (a spline, a modelled thread's slice) is still offset, and its offset NURBS-converted (`BRepBuilderAPI_NurbsConvert`) before any cut: the same ellipse in two halves segfaults (t 2.6) and hangs (2.7) in the cut unconverted and is cut right converted. Sending every curved loop to the erosion, H1's first cut at this, refused a modelled thread's slices (`tests/structure/test_holds.py`'s `Threaded`: `feature-failed` where the loops read them), so the erosion takes the one-edge family only. Not added to `tests/kernel/test_known_crashes.py`: no aicad program reaches the call.
- **Status:** handled (avoided).
- **Found:** the final review's C3 deep-dive (2026-10-15, I6); catalogued in R2 fix H1.
- **Upstream:** candidate for upstream report (an ellipse and a rectangle, pure OCP).
- **Repro test:** `tests/occt/test_occt_062.py`: at t 2.6 the cut dies with SIGSEGV, at 2.7 it is still running after 15s (each in a subprocess, the hang killed); t 2.5, the forward wire at 2.6 and the NURBS-converted face at 2.6 and 2.7 are done. aicad's guards: `tests/structure/test_printed_core.py::test_a_small_ellipse_hole_is_eroded_never_cut_by_its_grown_offset` (`region` on the face, walls 2.5 to 2.7, the hole made either way, in a subprocess: "erosion", the true core), `::test_loop_offset_sends_an_ellipse_to_the_erosion`, `::test_a_curved_loops_offset_is_cut_nurbs_converted` (the halved ellipse, walls 0.3 to 2.7, in a subprocess: "loops", the true core), `::test_a_curved_loops_offset_is_nurbs_converted`, and the fuzz property `tests/structure/test_fuzz_members.py::test_a_necked_or_small_bored_faces_core_is_the_true_core` (ellipse holes, a ≤ 1, walls to 6).
- **Linux x86_64 (OCP 8.0.1):** t 2.5 and the controls are done; t 2.6 and t 2.7 both die with SIGSEGV (exit -11) in the cut, in 4 of 4 runs each; t 2.7 does not hang as it does on macOS. `test_occt_062.py` expects a crash at both on Linux and keeps crash then hang for macOS. The erosion guard stands.

Not OpenCascade, so no ID: Triangle (cytriangle 3.0.2, `sectionproperties`' mesher, R3) segfaults on a polygon whose rings touch at a point, about one run in five; `kernel/warping.py` `_apart` refuses such rings before the mesh, and `tests/kernel/test_triangle_crash.py` pins the crash in a subprocess.

---

## B. `BRepOffsetAPI_MakeThickSolid` (shell)

All shell entries use `MakeThickSolidByJoin` as `ops.shell` calls it. Research: `docs/sources/2026-10-01-shell-investigation.md`; spec §5.2 "Shell", §5.5, §10 "Shell".

### OCCT-007: thick solid leaves a valid solid with a loose edge

- **Operation / API:** `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin`.
- **Class:** wrong geometry (silent) from OCCT; detected by aicad.
- **Symptom:** a solid that passes `BRepCheck` has an edge whose 3D curve stops 0.02-0.4mm short of its vertices, the gap covered by an edge and vertex tolerance of 0.19-0.46mm. A later boolean snaps its own new vertices onto the inflated vertex: a revolve's flat side got a vertex 0.25mm off its plane.
- **Trigger:** a cone lying with a generator on a face (a revolve about an axis in the face), then a shell: the loose edge is the line along the cone's inner offset where it meets the rolled face at the cone's foot. Fuzz program `REGRESSIONS["shell_leaves_a_loose_edge"]` and `test_a_shell_leaving_a_loose_edge_is_refused` / `test_a_shell_leaving_a_mis_ranged_edge_is_tightened` in `tests/kernel/test_fuzz_ops.py` (raw OCCT result 0.307mm loose by flag, 0.292mm measured). A second kind, a sphere corner blend whose edge really ends 0.2mm from its vertex: `shell_loose_beyond_tightening` (refused). Corpus: `tests/test_shell_corpus.py`.
- **Cause:** the geometry is right and only the parameter range is wrong (both vertices lie on the line, the rolled face's pcurve spans them, the line and the cone's pcurve stop short). That is why forced `SameParameter` and `ShapeFix_Shape` cannot repair it (`shell-tight-report.md`; `revolve-vertex-report.md`).
- **aicad's handling:** `ops._require_tight` after the build, `tighten.tighten_loose_edges` (extends the edge's range to its vertices' own parameters, acting only on edges the op made, vertices within 1e-7mm of the line), kept only if `tighten.edge_gap` then measures tight within `SHELL_TOL`, the solid is valid and the volume unchanged (1e-6 relative); anything else is `feature-failed` naming how loose, where and why not tightened. `ops.LOOSE_EDGE` = 1e-2mm sits in a measured gap (sound shells <= 1e-3; loose ones 0.19-0.43mm). Alternatives tried and rejected are tabled in `shell-tight-report.md` and spec §5.2 (smaller tolerance, `Intersection`, `SelfInter`, `RemoveIntEdges`, `BRepOffset_MakeOffset`, `GeomAbs_Intersection`, `MakeThickSolidBySimple`). The 1e-2 threshold and the tighten preconditions are measured, not documented OCCT behaviour.
- **Status:** partially handled. Only the shell is guarded; booleans and fillets are not (spec §10: "silent if one occurs ... none has been seen outside shells"). Measured after: 0 of 576 fuzz shells and 0 of 180 corpus shells refused as loose; revolve-then-shell hunt 2 of 795 (0.25%).
- **Found:** M2b fuzz seed 3, `revolve-vertex-report.md`; refined by `ee27a7f` (2026-10-01).
- **Upstream:** candidate for upstream report (the fuzz program and the BREPs of 20 loose shells existed in the session scratchpad; not kept).
- **Repro test:** `tests/occt/test_occt_007.py`: a 10mm box fused with a 45deg revolved triangle lying with a generator on its bottom face, shelled 0.5mm open at y = 10: valid, yet an edge's 3D curve stops 0.324mm from its vertex (the fuzz input's hole is not needed).

### OCCT-008: thick solid returns a "valid" solid whose shells cross

- **Operation / API:** `MakeThickSolidByJoin`.
- **Class:** wrong geometry (silent) from OCCT; detected by aicad.
- **Symptom:** `BRepCheck` and `BOPAlgo_CheckerSI` accept the result, which has two shells: the outer one and a sealed box-shaped void, with the pocket's walls running through the void (distance 0 between the shells). A later cut then left an INTERNAL shell and a face facing the wrong way.
- **Trigger:** a box with a tapered hex pocket in its bottom, shelled 1.5mm open at the pocket's floor. `tests/kernel/test_fuzz_ops.py`: `REGRESSIONS["shell_whose_void_crosses_the_pocket"]`, `test_a_shell_whose_inner_wall_crosses_the_outer_is_refused`.
- **Cause:** the thick solid offset only the box's six faces (comment in `test_fuzz_ops.py` near line 638; the full explanation is in `m2b-hardening-report.md` §2d). The same result reproduced at `e6a98de`, before the shell changes.
- **aicad's handling:** `ops._require_apart_shells`: any two shells of a solid within `SHELL_TOL`, or whose `BRepExtrema_DistShapeShape` is not done, is `feature-failed` ("OCCT left the hollow's wall crossing the body's own surface near ..."). It fails closed when the distance cannot be measured (test: the one with a stub whose `IsDone()` is False).
- **Status:** handled.
- **Found:** fuzz seed 4, M2b hardening, `8ea118e` (2026-09-30).
- **Upstream:** candidate for upstream report.
- **Repro test:** `tests/occt/test_occt_008.py`: a 10mm box with a 4 x 4 x 2mm pocket in its bottom, shelled 1mm open at the pocket's floor: among 40 `BRepBuilderAPI_Copy` copies one gives a valid two-shell solid whose shells touch (distance 0) and that `BOPAlgo_CheckerSI` accepts (the others give OCCT-013's invalid solid). A plain rectangular pocket shows it; the tapered hex pocket alone shells fine in raw OCP.

### OCCT-009: thick solid leaves a sealed void no opening reaches

- **Operation / API:** `MakeThickSolidByJoin`.
- **Class:** wrong geometry (silent) from OCCT; detected.
- **Symptom:** the result is a valid solid of two shells: the hollow on the opened side and a closed-off void.
- **Trigger:** a dumbbell (two 10mm cubes, 2mm neck) shelled 1.5mm open at one end builds as 2 shells; at 0.5mm it builds with one shell (`m2b-hardfix-report.md`; `tests/kernel/test_fuzz_ops.py` near line 760).
- **Cause:** the wall closes off the far lobe when the neck is no wider than twice the wall (inferred in the docstring of `_require_apart_shells`, not a reported OCCT fact).
- **aicad's handling:** the same function: more shells than the input had is `feature-failed` naming the void ("OCCT left a sealed void near ... that no opening reaches").
- **Status:** handled. Spec §10 strikes through the old "sealed cavity is not caught" item; `shell_wall_disagreements` stays a corpus-only check.
- **Found:** hardening review, `4f43f11`.
- **Upstream:** possible; no minimal OCCT-only repro recorded.
- **Repro test:** `tests/occt/test_occt_009.py`: the dumbbell (two 10mm cubes, 2 x 2mm neck) open at x = 0: 0.5mm gives one shell, 1.5mm a valid solid of two shells, the second over 1mm from the first.

### OCCT-010: thick solid does nothing and reports success

- **Operation / API:** `MakeThickSolidByJoin`.
- **Class:** wrong geometry (silent) from OCCT; detected.
- **Symptom:** three forms, none raising: (a) with no faces removed it returns "a closed offset (a skin or a sealed void) that is not the requested shell" (comment in `ops.shell`); (b) the input comes back unchanged (no face `Generated`, same volume) ("did not hollow the solid": 133 of 537 captured refusals, research §2); (c) a bare shell, not a solid, with no openings (`shape_or_raise` docstring: "OCCT can hand back a bare shell").
- **Trigger:** (a) `Shell` with no faces; (b) an opening too narrow for its walls: a 45deg chamfer with legs d opened with walls t needs d > 2t, below that OCCT hands the body back unchanged (research §2 cause 2); the M0 whole-branch review found a shell that left the solid unhollowed while reporting success (`docs/superpowers/practice/milestone-0-results.md`, `final-fix-report.md` Finding 1).
- **Cause:** for (b), the inward offset of each face meeting the opening at a convex edge is extended, and the hollow reaches the opening only where a point lies more than a wall behind all of them (research §2).
- **aicad's handling:** `ops.shell` raises up front when no face is removed (`tests/kernel/test_failures.py::test_shell_with_no_openings_raises`), and after the build checks `generated_any` and that the volume shrank, else `no-effect` "did not hollow the solid"; `explain._narrow_opening` (explain.py:295) names the narrowest opening when every measurable one reaches 1.05 t or less. Through `shape_or_raise(check=True)`, a result that is not exactly one valid solid of positive volume is refused.
- **Status:** handled (the failure is always refused); the narrow-opening cause fires on 36 of 537 refusals and on none of 297 shells that build.
- **Found:** M0 final review (`final-fix-report.md`); narrow-opening cause harden-m2 `9167825`.
- **Upstream:** low (behaviour of a documented operation on geometry it cannot handle).
- **Repro test:** `tests/occt/test_occt_010.py`: (a) a 20mm box with no face removed, 1mm: done, valid, one shell, volume 18³ (an offset, not a hollow); (b) a 1mm chamfer opened at 1mm walls: done, `NoError`, valid, nothing `Generated`, the input's volume and faces (0.4mm walls hollow it).

### OCCT-011: thick solid cannot open certain faces

- **Operation / API:** `MakeThickSolidByJoin` with a removed-face list.
- **Class:** misleading error (OCCT says `did not hollow` / not a valid solid at every size).
- **Symptom / triggers:**
  - a face that runs tangentially into a fillet: a box rounded on every edge, opened at the top, fails at any thickness (12 of 12 corpus builds; a filleted cylinder top fails too) (`shell-tight-report.md`; `explain.py` `explain_shell`, line 199);
  - one piece of a split face while its coplanar sibling stays: "`did not hollow`, at every size" (spike, `docs/superpowers/practice/milestone-2b-spike.md` table: 21 of 21 dims);
  - a planar loft side that is still a B-spline: "`no-effect` or `feature-failed` by size, 21 of 21" in the spike; and with ThruSections' B-spline edges, a thick solid "opening such a side left the solid whole" until the side and its edges were rebuilt (`sweeps._planar_sides` docstring);
  - a fillet or round post thinner than the wall (the offset would collapse it): `explain.py` shell causes (post-thinner-than-wall test `tests/kernel/test_explain.py::test_a_shell_thicker_than_a_post_names_the_post`).
- **Cause:** not known beyond the observations above.
- **aicad's handling:** `ops._require_whole_faces` (ops.py:1395) refuses a split piece with a non-opening sibling in the same surface; `explain.explain_shell` names the tangent opening ("shell first and round the rim after") and the thin post/fillet; `sweeps._planar_sides` rebuilds planar loft sides as true planes (see OCCT-014). Test for the tangent case: `tests/kernel/test_explain.py::test_a_shell_opening_a_face_tangent_to_a_fillet_names_both`.
- **Status:** handled (refused with a cause) for the cases listed. The half-cone lying on a plate with its apex on it is still a bare `failed` (spec §10).
- **Found:** M2b spike (2026-09-29) and shell-tight task.
- **Upstream:** low; these are limits of the offset algorithm.
- **Repro test:** `tests/occt/test_occt_011.py`: a 20mm box rounded r2 on every edge, opened at the top: walls 0.5, 1 and 3mm all report done and none gives one valid single-shell solid of smaller volume.

### OCCT-012: thick solid refusals carry no cause

- **Operation / API:** `MakeThickSolidByJoin`; `BRepOffset_MakeOffset::Error()`.
- **Class:** misleading error.
- **Symptom:** of 537 captured refused shells (fuzz seeds 1-3 and a hunt), 363 read only `failed` (196: `BRepOffset_NotConnectedShell` 105, `UnknownError` 75, 4 raised: `GeomAPI_ProjectPointOnCurve::LowerDistanceParameter`, `BRep_Tool:: no parameter on edge`), `did not hollow the solid` (133) or `result is not a valid solid` (34) (research §2).
- **Trigger:** mostly bodies with a cylinder or cone among their faces. No single minimal input; the 150 still bare after the final review are not separated from shells that build by any simple measure.
- **Cause:** unknown. Three measured correlates were turned into causes (each kept only if rare among the 297 shells that build): walls that collide (`_colliding_walls`, explain.py:389), an opening too narrow (`_narrow_opening`, :295), a corner of more than three faces on the opening (`_crowded_corner`, :353; "OCCT's shell fails at a corner where more than three faces meet"). Friction 20's vents are the colliding-walls case.
- **aicad's handling:** the `BRepOffset_Error` code goes in the debug detail (`ops._builder_status`: `Error()=BRepOffset_NotConnectedShell`), not in the message. Measured: bare refusals 363 -> 150 of 537.
- **Status:** partially handled (150 of about 870 fuzz and hunt shells, 17%, still bare). The colliding-walls cause also holds on 3% of shells that build (9 of 297), so when such a shell fails for another reason the message names a real collision that is not the reason (spec §10).
- **Found:** harden-m2 (`9167825`, `26368c7`).
- **Upstream:** the error codes themselves ("NotConnectedShell", "UnknownError") are an upstream usability issue; no repro.
- **Repro test:** `tests/occt/test_occt_012.py`: a box fused with a cylinder on its corner edge, opened at x = 0: two inputs not done with `BRepOffset_UnknownError` while a neighbouring input builds.

### OCCT-013: thick solid result depends on where its input lives in memory

- **Operation / API:** `MakeThickSolidByJoin` (`BRepOffset_MakeOffset`'s maps).
- **Class:** nondeterminism.
- **Symptom:** the same geometry in other objects (a copy, a rebuild, a cache load) can come back different: one input gave 7695mm3 (valid, two crossing shells) or 77341mm3 (invalid). 30 `BRepBuilderAPI_Copy` copies of one input: 25 valid, 5 invalid.
- **Trigger:** 5 of about 830 captured shell inputs vary. Pinned: `test_a_hunted_shell_does_not_depend_on_where_its_input_lives` (`tests/kernel/test_fuzz_ops.py`, 6 fresh copies each); the measurement scripts are in `tools/shell_investigation/` (`README.md`).
- **Cause:** OCCT 8 hashes a `TopoDS_Shape` by its `TShape` address; the thick solid walks `NCollection_Map`s in hash order, so the order of intersecting and trimming faces follows the allocator. Not parallel mode (`BOPAlgo_Options::GetParallelMode()` is False), not fuzzy settings (none set), not a cache or input mutation (BREP byte-identical before and after).
- **aicad's handling:** none can fix it; no setting controls the map order. No build-twice guard (cost about the shell's own, catches a flip about 30% of the time). Measured: every variation was between two refusal reasons ("not a valid solid" and crossing shells); 292 inputs that build, each from 16 address layouts (4672 builds), gave one result each. If a varying accepted result is ever seen, the remedy is to compare volume, face count and validity across two builds and refuse on mismatch (research "Fix"). Left: a failing shell can name a different reason on a second build, and under load the colliding-walls search can run out of its 2s budget and name a different cause or none (spec §10). The earlier 0.3065/0.334mm and 267.65/267.48mm3 variation did not reproduce (50 layouts, 25 rebuilds); the likeliest explanation in the research is that those figures came from a different input made before the tightening change; the shell-tight and hardfix reports state the earlier claim as fact, which the research doc supersedes.
- **Status:** partially handled (understood, no accepted-geometry variance found, unfixable from Python).
- **Found:** `shell-tight-report.md`; investigated harden-m2 (`1f08def`, `9167825`, 2026-10-01).
- **Upstream:** candidate for upstream report (address-keyed hashing making a result order-dependent); the repro is a `BRepBuilderAPI_Copy` loop on one captured input, which was not committed (scratch inputs not kept; see research "What remains").
- **Repro test:** `tests/occt/test_occt_013.py`: the OCCT-008 pocket input: five calls on the same objects agree, while 80 `BRepBuilderAPI_Copy` copies give more than one outcome (about 80% a valid two-shell solid, 20% an invalid one). This replaces the uncommitted captured input.

---

### OCCT-160: `MakeThickSolidByJoin` leaves a smooth loft through spline sections unhollowed, or throws

- **Operation / API:** `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` (`BRepOffset_Skin`, `GeomAbs_Arc` or `GeomAbs_Intersection`), at `ops.shell`'s join offset.
- **Class:** wrong geometry (silent: done, valid, the input's volume) or a bare failure.
- **Symptom:** a smooth `ThruSections` loft through four sections (each a straight foot on z = 0 and one interpolated B-spline over the top), its flat bottom removed, offset -2mm: the result is the input solid, nothing hollowed, or `Standard_Failure` from the offset's intersection. Filleting the caps' top edges first (every kept edge tangent) does not help: `BRep_Tool:: no parameter on edge` (Arc) or a bare failure (Intersection). A wall thicker than the convex radius somewhere (7mm over a 6mm fillet) runs for minutes. The simple offset of the open shell (`MakeThickSolidBySimple`) builds a valid hollow at once.
- **Trigger:** the mouse example's first probe (`examples/mouse`, a 7-section loft), 2026-10-26.
- **Cause:** unknown; the join offset's face-face intersections on B-spline offsets.
- **aicad's handling:** `ops.shell` falls back to `_smooth_shell` on a body with a freeform kept face when the join fails: the simple offset of the open shell, applied only when every edge between kept faces is tangent (1deg; a sharp one is refused naming it), its walls measured at 7 x 7 samples of each inner face (within 2%), its rim cut back to a flat opening's plane (OCCT-162 when the cut cannot); a `shell-smooth-offset` info note says so. A convex radius under the wall is refused before OCCT is asked (`_require_unfolded`), which also stops the hang.
- **Status:** handled.
- **Found:** freeform mouse, 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_160.py`: the join (Arc and Intersection) leaves the loft unhollowed or throws; the simple offset of the open shell hollows it to between 0.8 and 1.0 of its area times the wall, each kept face `Generated` into one inner face.

## C. `BRepOffsetAPI_ThruSections` (loft)

Spec §3.4 and §5.2 Loft; spike `docs/superpowers/practice/milestone-2b-spike.md` §3; `sweeps.loft`.

### OCCT-014: every loft side is a B-spline, even a planar one

- **Operation / API:** `BRepOffsetAPI_ThruSections(True, ruled)`.
- **Class:** wrong geometry (detected) for the purpose: valid geometry, but unusable for a placement, a draft, a coplanar merge or a shell opening.
- **Symptom:** a 2-section rect -> rect loft, ruled or smooth, has `BSplineSurface` sides whose poles are coplanar; the sides' edges are B-spline rulings with B-spline pcurves. Consequences measured in the spike: no planar frame (a placement is `not-planar`), `Draft` refuses it, `UnifySameDomain` merges it with a coplanar plane at only 14 of 21 sizes, `Shell` cannot open it (21 of 21).
- **Trigger:** `Loft([Sketch.rect(40, 40), Sketch.rect(20, 20).at(0, 0, 30)])`; `tests/kernel/test_tapered_histories.py::test_loft_sides_are_bsplines_ruled_or_not`, `tests/kernel/test_loft.py::test_a_shell_opens_a_loft_side`.
- **Cause:** not known; ThruSections builds sides as B-splines (also noted for a ruled section to an offset wire: "A ruled `ThruSections` between two lines of different lengths is a B-spline", spike).
- **aicad's handling:** `sweeps._planar_sides`: each side that is planar within `PLANAR` = 1e-7mm (all poles within it, `_plane_of`) is rebuilt as a true `Geom_Plane` face, and every straight edge between planes as a fresh line, substituted with `BRepTools_ReShape` and tags carried through the recorded substitution (`ReShape.Value`), never re-matched by geometry; each rebuilt face must hold every edge within `PLANAR`, else `feature-failed`. A tag's frame survives for faces; only face-level tags survive the fresh edges (spec §10). `PLANAR` is a measured threshold, not documented behaviour.
- **Status:** handled for planar sides; non-planar loft sides remain B-splines and cannot be placed on or shelled open.
- **Found:** M2b spike, M2b Task 4 (`9c03c6e`, controller decision).
- **Upstream:** not a defect as such.
- **Repro test:** `tests/occt/test_occt_014.py`: a ruled and a smooth 40 -> 20 square loft: volume 28000, but the four flat sides are `BSplineSurface` (poles coplanar within 1e-9).

### OCCT-015: a turned circle's seam builds a hyperboloid

- **Operation / API:** `BRepOffsetAPI_ThruSections` with circle sections.
- **Class:** wrong geometry (silent).
- **Symptom:** a circle -> circle loft whose second section is turned was built as a hyperboloid: 15708mm3 for the frustum's 21991mm3, valid, nothing flagged. Rect -> circle: the volume moved by 4e-4 with the turn and a sliver face came and went.
- **Trigger:** `Loft([Sketch.circle(20), Sketch.circle(10).at(0, 0, 30, turn=90deg)])`; `tests/kernel/test_loft.py::test_circle_to_a_turned_circle_is_still_a_cone` (line 190) and its neighbours on mixed seams.
- **Cause:** a circle has no key to pair; the loft joins each circle's seam vertex to its neighbour's, so a seam turned with its section twists the loft (`sweeps._aligned_circles` docstring).
- **aicad's handling:** `sweeps._aligned_circles` rebuilds each circle with its seam carried from the first non-circle section's first vertex (or the first circle's seam) by the least turn between section planes (`_transported`); the section's own frame still gives the caps their frames.
- **Status:** handled.
- **Found:** M2b Task 4 (`9c03c6e`) and fix round 1 (`fdca375`).
- **Upstream:** this is documented-ish ThruSections seam behaviour; low value.
- **Repro test:** `tests/occt/test_occt_015.py`: r20 -> r10 circles 30mm apart, `CheckCompatibility(False)`: seams aligned give a cone of 21991.149; the second seam turned 90deg gives a valid hyperboloid of 15707.963.

### OCCT-016: smooth loft of three or more sections overshoots its sections

- **Operation / API:** `BRepOffsetAPI_ThruSections(True, False)` (smooth).
- **Class:** wrong geometry (detected).
- **Symptom:** the B-spline sides bulge past a section, or cross each other: sections 2x2, 2x2, 2x11 mm, 2mm apart bulge 0.056mm past the last.
- **Trigger:** `tests/kernel/test_fuzz_loft.py::test_a_random_rect_loft_builds_right_or_is_refused` has the pinned `@example` `[(2,2,0,0), (2,2,0,2), (2,11,0,4)]` ("the ci run's first find").
- **Cause:** interpolating B-spline through the sections (the `_require_uncrossed` docstring).
- **aicad's handling:** `sweeps._require_uncrossed`: `BRepAlgoAPI_Check` finding a self-intersection (`BOPAlgo_SelfIntersect`) is `feature-failed` naming the segment, with the hint "a smooth loft's sides ... can overshoot them: use `ruled=True`". A smooth loft of three or more sections can therefore be refused where a ruled one builds (spec §10).
- **Status:** handled (refused; a bulge that does not self-intersect is accepted: tests allow "curved sides may bulge a little past the circles", `test_loft.py` near line 433).
- **Found:** M2b Task 4.
- **Upstream:** no (inherent to smooth interpolation).
- **Repro test:** `tests/occt/test_occt_016.py`: the smooth loft through 2 x 2, 2 x 2, 2 x 11 rectangles: `BRepCheck` passes, `BRepAlgoAPI_Check` reports `BOPAlgo_SelfIntersect`; the sides pinch 0.131mm inward at z = 1 and reach just past z = 4. The 0.056mm overshoot in Symptom did not reproduce in raw OCP (0.00076mm past the last section); it may come from aicad's wire starts or its measurement.

### OCCT-017: keyed edge pairing: compatibility shifts starts, and a twist is not reported

- **Operation / API:** `BRepOffsetAPI_ThruSections.CheckCompatibility`.
- **Class:** wrong geometry (silent) for the twist; misleading for the compatibility shift.
- **Symptom:** with `CheckCompatibility(True)` OCCT may shift a wire's start and re-pair the edges (a 150deg turn paired `+u` with the edge 90deg away: 26928.203mm3, the untwisted volume, instead of 13071.797 with keys kept). With it off, a rect -> circle loft is **invalid**; with it on, OCCT matches the wires itself. `BRepAlgoAPI_Check` passes a keyed 150deg twist (valid, simple sections, no self-intersection), and nothing reports it.
- **Trigger:** `tests/kernel/test_loft.py::test_a_square_turned_150deg_is_twisted_but_does_not_cross` (line 333); spike `docs/superpowers/practice/milestone-2b-spike.md` §3 table.
- **Cause:** a loft's edge pairing is by order, not geometry.
- **aicad's handling:** keyed lofts set `CheckCompatibility(False)` and order each wire to start at the first section's first key running the same way round (`sweeps._thru`, `_section_wires`); each keyed side is checked to join its key's edges (`_require_paired`); a keyed section facing the other way is refused. Unkeyed lofts (rect -> circle) leave the check on.
- **Status:** partially handled: **silent**: there is no twist limit (spec §10 Loft: a square into a square turned 150deg builds, validly, and nothing says it is twisted).
- **Found:** M2b spike / Task 4.
- **Upstream:** no (documented option semantics).
- **Repro test:** `tests/occt/test_occt_017.py`: a ruled 40 square -> 20 square turned 150deg: unchecked it is a 13071.797 twisted solid `BRepAlgoAPI_Check` passes, checked OCCT re-pairs it to 26928.203; square -> circle unchecked is invalid.

---

### OCCT-350: `ThruSections` makes its sections compatible by taking every section's knots

- **Operation / API:** `BRepOffsetAPI_ThruSections(True, False)` with `CheckCompatibility(False)`, through closed periodic B-spline sections each made by `GeomAPI_Interpolate(points, True, tol)` (no parameters: its own chord lengths).
- **Class:** performance (silent).
- **Symptom:** 33 rings of 48 points (a fluted column) skin a side of 1331 poles round, where each ring has 48: the knots of every ring, merged. Everything on it is slow: a `MakeThickSolidByJoin` of 64 x 17 rings took 114s (32 x 9: 1.2s; 128 x 37: past ten minutes); two 11mm holes through a hollow blob of 64 x 49 rings 80s, and a box cut across it once gave an invalid solid; a three-blade propeller's fuse guards 144s. With the same rings interpolated at one set of parameters the side has 49 poles: the thick solids take 0.3s and 0.7s, the holes 14s, the propeller 12s in all.
- **Trigger:** organic shapes, `Skin`, 2026-10-28.
- **Cause:** documented behaviour, unwelcome: sections with different knot vectors are made compatible by knot insertion (`GeomFill`), so the surface carries the union.
- **aicad's handling:** `kernel/skins.py` `params`: every ring of a skin is interpolated at the same parameters, point i's chord-length fraction averaged over the rings (the usual skinning choice). A hollow skin's rim edges are interpolated at their own skin's parameters, so they sew. Applied to `Loft` in freeform round two (2026-10-28): `kernel/evaluate.py` `_shared_params` interpolates a loft's closed `Sketch.spline` sections at shared parameters, and a path's spline segments at mean chord fractions (`tests/kernel/test_freeform_loft.py`).
- **Status:** handled (avoided) for `Skin` and `Loft`.
- **Found:** organic shapes, 2026-10-28.
- **Upstream:** not a defect; worth a note in `ThruSections`' documentation.
- **Repro test:** `tests/occt/test_occt_350.py`: the 33 rings at their own parameters give 1331 poles round; at shared ones 49 or fewer.

## D. `BRepPrimAPI_MakeRevol` (revolve)

Spec §5.2 Revolve; `sweeps.revolve`; M2b Task 3 fuzz.

### OCCT-018: a nearly parallel straight edge is swept as a cylinder, not a cone

- **Operation / API:** `BRepPrimAPI_MakeRevol`.
- **Class:** wrong geometry (silent).
- **Symptom:** a straight edge a little off parallel to the axis is swept as a **cylinder** (and one a little off square as a plane): valid solid, wrong volume (6e-5 relative in the fuzz case). Examples: an edge 1mm long whose ends differ by 2e-4mm in radius; 0.1mm long and 1e-4mm apart (`m2b-task-3-report.md` §3).
- **Trigger:** `tests/kernel/test_revolve.py::test_an_edge_nearly_parallel_to_the_axis_is_refused_not_made_a_cylinder` (line 965), `test_an_edge_parallel_enough_is_a_cylinder_and_one_tilted_enough_a_cone` (973); a long slightly tilted edge can instead come back as a `SurfaceOfRevolution`, which is exact and accepted.
- **Cause:** OCCT's recognition of the swept surface; the threshold depends on both the edge's length and its tilt (task 3 report). Not documented.
- **aicad's handling:** `sweeps._require_true_surface` post-checks the surface OCCT actually made against the edge's ends within `TRUE_SURFACE` = 1e-7mm (a cylinder only for an edge parallel to the axis, a plane only for one square to it); else `feature-failed` with the tilt. A guard on the result, not on the input threshold.
- **Status:** handled. **Silent residual** (spec §10): an edge whose radius differs by 1e-7mm or less is still swept as a cylinder (inside OCCT's confusion tolerance), and a generic `SurfaceOfRevolution` is accepted as exact; the thresholds are measured.
- **Found:** M2b Task 3 (`a8c39a0`).
- **Upstream:** candidate for upstream report (valid solid with the wrong surface); test above is a repro through aicad, not raw OCCT.
- **Repro test:** `tests/occt/test_occt_018.py`: a full-turn revolve of (0,0) (0,1) (1+d,1) (1,0): for d = 1e-4 and 2e-4 the outer edge sweeps a cylinder and the valid solid is off Pappus by 6.7e-5 and 1.3e-4 relative; d = 1e-3 sweeps the exact cone.

### OCCT-019: near-degenerate revolve inputs close the sweep or sweep nothing

- **Operation / API:** `BRepPrimAPI_MakeRevol`.
- **Class:** wrong geometry (detected) / misleading error.
- **Symptom / triggers:** (a) an angle within `Precision::Angular` (1e-12 rad) of a whole turn is closed, its start and end one face; (b) a straight edge within a hair of the axis but not on it (1e-6 to 1e-5mm off, or 1e-7mm off along it) makes MakeRevol fail itself, or sweep nothing.
- **Trigger:** `tests/kernel/test_revolve.py::test_an_angle_a_hair_short_of_a_whole_turn_is_refused` (954), `test_an_angle_just_clear_of_a_whole_turn_builds` (959), `test_an_edge_a_hair_off_the_axis_is_refused` (982), `test_an_edge_a_hair_off_the_axis_that_fails_the_sweep_says_so` (999).
- **Cause:** OCCT tolerances.
- **aicad's handling:** `sweeps.WHOLE_TURN` = 1e-9 rad (refused with a margin; "use 360deg"); `sweeps._require_on_axis` (an edge swept into nothing must lie on the axis within `TRUE_SURFACE`) and `_near_axis` with `NEAR_AXIS` = 1e-3mm (the fuzz's observed reach).
- **Status:** handled. The pure `on_axis` and the kernel's null sweep can disagree for an edge between 1e-9 and 1e-7mm off the axis; the kernel still refuses it with the generic message (spec §10).
- **Found:** M2b Task 3.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_019.py`: 2pi - 5e-13 rad closes the sweep (control 2pi - 2e-12 stays open); an edge 1e-6 or 1e-5mm off the axis sweeps nothing; 3e-5 off is not done; an axial edge at r = 1e-7 raises `NCollection_Sequence::Value`.
- **Linux x86_64 (OCP 8.0.1):** (a), (b) at 1e-6 and 1e-5, and the axial edge at 1e-7 match macOS. At 3e-5 off the axis `MakeRevol` is done (macOS: not done), the solid valid, 4 faces, volume within 5e-8 of the exact 2000*pi, and the near-axis edge still sweeps no face (the same flaw as at 1e-5, still so at 1e-3). `sweeps._require_on_axis` / `_near_axis` is still needed on Linux (the null sweep) and for macOS's not-done. `test_occt_019.py` asserts each platform's own result.

### OCCT-020: `MakeRevol.Generated` is incomplete at 360 degrees

- **Operation / API:** `BRepPrimAPI_MakeRevol::Generated`, `IsDeleted`.
- **Class:** misleading error (history that claims a face is deleted).
- **Symptom:** at 360deg an edge perpendicular to the axis (a cylinder's discs, a tube's annuli) reports nothing and `IsDeleted` says True, although the face is in the solid. At 90deg it is complete. A profile touching the axis at a vertex leaves a cone with a degenerate apex edge (`HasDegenerated`), and the sweep's face is then not the solid's.
- **Trigger:** `docs/superpowers/practice/milestone-2b-spike.md` §2 table (rect on the axis: `Generated` names 1 of 3 faces; `Revol().Shape(edge)` names 3). Pins in `test_tapered_histories.py`; `tests/kernel/test_revolve.py::test_a_profile_touching_its_axis_at_one_vertex_names_the_rebuilt_cone` (928).
- **Cause:** not known.
- **aicad's handling:** sides are read from the sweep itself (`Revol().Shape(edge)`); where MakeRevol rebuilt a face, the side is its one image among `Generated(edge)`, any other count `feature-failed` (`sweeps.revolve` docstring).
- **Status:** handled.
- **Found:** M2b spike.
- **Upstream:** candidate for upstream report (history incomplete: `Generated`/`IsDeleted`); repro is the spike's rect on the axis at 360deg.
- **Repro test:** `tests/occt/test_occt_020.py`: 360deg of a rectangle on the axis (and of a tube): `Generated` sizes [0,1,0,0] ([0,1,0,1]) and `IsDeleted` True for the end discs that `Revol().Shape` names in the solid; 90deg is complete. A triangle touching the axis at a vertex: the apex edge's face is not in the solid.

---

## E. `BRepOffsetAPI_DraftAngle` (draft and taper)

Spec §3.4, §5.2 Draft; `faceops.draft`, `sweeps.tapered_prism`. (The native crash is OCCT-004.)

### OCCT-021: a draft angle under 1e-4 rad leaves the face untouched

- **Operation / API:** `BRepOffsetAPI_DraftAngle`.
- **Class:** wrong geometry (silent), if built.
- **Symptom:** no image at all for a face drafted by less than 1e-4 rad (0.0057deg), whatever its size.
- **Trigger:** `tests/kernel/test_taper.py` line 497 `test_a_taper_too_small_to_draft_is_refused_not_built_straight`; just above the limit (1.01e-4 rad) it builds (`:540`).
- **Cause:** unknown; measured, not documented OCCT behaviour (`sweeps.py` comment; `m2b-task-2-report.md` §2).
- **aicad's handling:** `sweeps.MIN_TAPER` = `degrees(1e-4)`; a taper at or below it is refused rather than built straight.
- **Status:** handled.
- **Found:** M2b Task 2.
- **Upstream:** low.
- **Repro test:** `tests/occt/test_occt_021.py`: a 30 x 20 x 10 box's +X face drafted 0.5e-4 rad: done, `Draft_NoError`, but no image, the face unchanged and the volume still 6000; 1.01e-4 rad tilts it.

### OCCT-022: drafted cone narrows badly; right-volume solid with a cone face failing `BRepCheck`

- **Operation / API:** `BRepOffsetAPI_DraftAngle` on a cylindrical side (tapered circle, D shape).
- **Class:** wrong geometry (detected).
- **Symptom:** the drafted cone fails once it narrows below about 1/21 of its radius; sometimes the result has the right volume but its drafted cone face fails `BRepCheck` alone (a D shape widened 6deg over 32mm, not over 16 or 64mm).
- **Trigger:** M2b Task 2 fuzz (`sweeps._repaired` docstring); `tests/kernel/test_taper_cone.py` checks the two routes agree; the 1/19-1/21 ratio window is in the fuzz (`m2b-task-2-report.md` §2).
- **Cause:** unknown; thresholds measured.
- **aicad's handling:** a tapered circle is built with the `BRepPrimAPI_MakeCone` primitive instead (`ops._primitive_cone`; spec §5.2); for other kinds `sweeps._repaired` takes a `ShapeFix_Shape` repair only if the failing faces are all curved drafted faces, the repair is one valid solid of the same volume (1e-9) and every face is the repair's image of exactly one face; else the taper is refused. Callers check first that the taper does not close the section (`ops._require_open`).
- **Status:** handled. Spec §10: the limits (no tilt at 1e-4 rad or less, slots and D shapes at extreme ratios) are measured; a repair that cut a narrowed circle to a sliver was refused.
- **Found:** M2b Task 2 (`fec266a`).
- **Upstream:** not worked up.
- **Repro test:** `tests/occt/test_occt_022.py`: an r10 circle prism drafted 10deg to a top radius of r/25 gives an invalid solid (r/19 is exact); a D shape widened 6deg over 32mm has the right volume but its cone face fails `BRepCheck` (16 and 64mm are valid).

### OCCT-023: `DraftAngle` also tilts faces joined by a smooth edge, reported as `Generated`

- **Operation / API:** `BRepOffsetAPI_DraftAngle`.
- **Class:** wrong geometry (silent) if unguarded.
- **Symptom:** drafting a face also tilts every face joined to it by a tangent edge, and reports them `Generated` from their own face, which a history walk reading `Modified` would not see: untagged faces and a wrong solid. Drafting only `+u`'s below piece of a box with its `+u|+v` edge filleted tilted the fillet's lower piece and `+v`'s below piece too (`ConnectedFaces`).
- **Trigger:** `test_draftangle_spreads_across_a_tangent_edge_and_reports_the_face_generated` (`tests/kernel/test_tapered_histories.py`); `DraftAngle` also spreads over `BRepFeat_SplitShape`'s smooth edge (see OCCT-028).
- **Cause:** DraftAngle's design.
- **aicad's handling:** `faceops._refuse_spread` asks `Generated` of every face not named (refused, naming the fillet and the drafted face); `_refuse_tilted` refuses any unnamed planar face whose `Modified` image's plane normal turned more than `PARALLEL` (1e-9 rad); `split_faces` marks the split's edges C0.
- **Status:** handled.
- **Found:** M2b spike fix round 1.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_023.py`: a box with its vertical +X|+Y edge filleted r3, only +X drafted 2deg: `ConnectedFaces` is 3, and the fillet and +Y are each reported `Generated` (1 image, `Modified` empty), +Y tilted and the fillet now a cone.

### OCCT-024: `DraftAngle` cannot follow a neighbour in the drafted face's plane

- **Operation / API:** `BRepOffsetAPI_DraftAngle`.
- **Class:** wrong geometry (detected) / misleading error.
- **Symptom:** a drafted face and a neighbour in its own plane (a sibling piece of a split face) can part only along their shared edge: with the sibling undrafted OCCT leaves an invalid solid; with both drafted it cannot build; the message was only "draft angle=2deg failed".
- **Trigger:** `side[+u]` of a 30 x 20 x 10 box split at z = 3, then drafted about z = 0 (spike fix round 1 "Same-face siblings"); `tests/kernel/test_draft.py` and `test_draft_frames.py`.
- **Cause:** the draft turns the face about the line where it meets the neutral plane; an edge off that plane would tear.
- **aicad's handling:** `faceops._require_siblings_follow` refuses it before building, naming both faces and the offset; the post foot's pieces meet theirs at the knee, its neutral plane, and pass.
- **Status:** handled.
- **Found:** M2b Task 6.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_024.py`: the +X face split at z = 3 (split edge set C0), drafted about z = 0: the lower piece alone is done with `Draft_NoError` but invalid; both pieces is not done (`Draft_EdgeRecomputation`) and `Shape()` raises.

### OCCT-025: `DraftAngle` failures give a status code, not a cause

- **Operation / API:** `BRepOffsetAPI_DraftAngle::Add`, `Status()`, `ProblematicShape()`.
- **Class:** misleading error.
- **Symptom:** `Add` returns `AddDone() == False` with `Draft_FaceRecomputation` for a face parallel to the neutral plane; an angle too steep for a neighbour comes back not done with `Draft_EdgeRecomputation`, `ProblematicShape` set, and `Shape()` raises (spike §5: 75deg on a box side whose neighbour would shrink past zero; 60 and 70deg build).
- **Trigger:** spike §5 table rows; `tests/kernel/test_draft.py` (e.g. line 672: "OCCT finds no suitable edge at 178deg").
- **aicad's handling:** `faceops._cannot_tilt` takes the face at fault next to `ProblematicShape()` and `explain.explain_draft` (explain.py:645) names the neighbour the tilted plane would cut away, e.g. `b.side[+u] cannot tilt 75deg; its neighbour b.start would have to shrink past zero`; the status goes in `builder_status`. A face parallel to or crossed by the neutral plane is refused before building. `faceops._require_angles` post-checks every drafted face's plane against the rule (1e-9 rad, 1e-6mm).
- **Status:** handled.
- **Found:** M2b spike / Task 6.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_025.py`: a face parallel to the neutral plane: `AddDone` False, `Draft_FaceRecomputation`; +X at -75deg about z = 10: not done, `Draft_EdgeRecomputation`, an EDGE as `ProblematicShape`, `Shape()` raises an empty `Standard_Failure` (-60 and -70deg build).
- **Linux x86_64 (OCP 8.0.1):** the status, `ProblematicShape` and the empty message are the same, but `Shape()` raises `Standard_ConstructionError`, not `Standard_Failure` (the subclass survives on Linux; macOS arrives as the base class). In OCP 8.0.1 on Linux every OCCT exception class derives straight from `Exception`, none from `Standard_Failure` (`issubclass(Standard_DomainError, Standard_Failure)` is False), so `except Standard_Failure` does not catch it there. `faceops._cannot_tilt` reads `Status()` and `ProblematicShape()`, not the exception, so the handling is unaffected. `test_occt_025.py` keys the class on `sys.platform`.

### OCCT-026: `LocOpe_DPrism` rounds corners and splits a tapered circle's cone

- **Operation / API:** `LocOpe_DPrism` (the route spec §5.2 first named for tapers).
- **Class:** wrong geometry (detected in the spike) for the purpose.
- **Symptom:** `h` is measured along the slanted side; a widening taper rounds every convex corner with a cone no key names (rect 10 faces for 6, hexagon 14 for 8, d_shape 6 for 4) and the sharp frustum's volume is lost (rect -5deg: 6445.459, not 6447.649); a reflex corner rounds even when narrowing; a tapered circle's side comes back as 3 cones.
- **Trigger:** spike §1 route table.
- **aicad's handling:** not used. The tapered prism is `MakePrism` + one `DraftAngle`; circles use the cone primitive (spec §5.2).
- **Status:** handled (avoided).
- **Found:** M2b spike (2026-09-29).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_026.py`: `LocOpe_DPrism` of a 30 x 20 rectangle at -5deg gives 6 planes and 4 cones, 6445.459 against the frustum's 6447.649; an r10 circle at +5deg gives 3 cones.

---

### OCCT-161: `DraftAngle` cannot tilt a prism's side swept from a B-spline

- **Operation / API:** `BRepOffsetAPI_DraftAngle::Add` on a face of linear extrusion of a B-spline (`GeomAbs_SurfaceOfExtrusion`), at `sweeps.tapered_prism`.
- **Class:** misleading error (refused).
- **Symptom:** `AddDone()` is False with `Draft_FaceRecomputation`, though the face is upright and the neutral plane crosses it at its foot; the prism's plane sides draft. A tapered `Extrude` of a `Sketch.path` with a spline segment cannot be built.
- **Trigger:** the mouse example's base plate (`examples/mouse`, `Base.plate`), 2026-10-26.
- **Cause:** unknown; DraftAngle recomputes a drafted face as a plane, cylinder or cone.
- **aicad's handling:** worked round since the drill housing (2026-10-27): `tapered_prism` builds a spline outline's tapered prism without DraftAngle. A smooth outline (its edges meeting tangent) gets ruled sides (`_ruled_draft`: each edge to its offset curve, `Geom_OffsetCurve`, at the far end, sewn); an outline with corners is swept by `BRepOffsetAPI_MakeDraft` (`_drafted_sweep`; no holes yet). `MakeDraft` alone leaves a 0.016mm gap closing the drill's 20-edge smooth outline, so it is not used there. Until then the refusal named the way round: a loft from the outline to an inset copy of it (the mouse's base). Before this, aicad read the spline outline's taper as closing at 0mm, because OCCT's 2D offset of a spline splits it into more edges at any distance; `sketch._offset_inradius` now counts edges on its first offset.
- **Status:** worked around (the ruled or swept draft; refused with the way round until 2026-10-27).
- **Found:** freeform mouse, 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_161.py`: a 5mm prism of a straight edge and one interpolated spline: the spline side's `Add` is not done (`Draft_FaceRecomputation`); the straight side drafts and builds.

---

### OCCT-200: `MakeDraft` raises `Standard_OutOfRange` drafting a font's "C"

- **Operation / API:** `BRepOffsetAPI_MakeDraft::Perform` on a glyph's outer wire (DejaVu Sans Bold through `StdPrs_BRepFont`), at a tapered lettering `Extrude`.
- **Class:** misleading error (refused).
- **Symptom:** `Perform` raises `Standard_OutOfRange` ("NCollection_Array1::Value") on the "C"; the "I", "O", "S" and "D" of the same font draft. The other routes fail too: `DraftAngle` cannot tilt the glyphs' B-spline sides (OCCT-161); a 2D offset of the outline (the ruled route, `_ruled_draft`) fails on the "S" and "D"; `BRepAlgo::ConvertFace` (to lines and arcs) and then `MakeDraft` crashed the process.
- **Trigger:** the drill housing's lettering, drafted for its mould (`examples/drill`), 2026-10-27.
- **Cause:** unknown.
- **aicad's handling:** a tapered `Sketch.text` extrude is refused naming OCCT-200 (`Extrude` at the DSL, `lettering.glyph_prism` in the kernel). Letters stand square to their face, and the mould-draft lint reports their sides (the drill's "AICAD" and "12V").
- **Status:** worked around (refused; undrafted letters reported).
- **Found:** drill housing, 2026-10-27.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_200.py`: the "C" of DejaVu Sans Bold at 10mm, its outer wire drafted 2deg up to z = 1, raises `Standard_OutOfRange`; "I", "O", "S" and "D" are done.

### OCCT-780: `DraftAngle` of a grown outline's sides (lines and tangent arcs) is done but invalid

- **Operation / API:** `BRepOffsetAPI_DraftAngle` (`Add` on every side, `Build`) on a prism whose outline is a chain of lines and arcs, tangent at most joins and sharp at a few corners: the Extrude taper's route (`sweeps.tapered_prism`).
- **Class:** wrong geometry (detected): every `Add` done, `Build` done, `BRepCheck_Analyzer` finds the result invalid.
- **Symptom:** the soft form of a grown main bearing cap, 21 segments (12 arcs, 9 lines), extruded 20mm and drafted 1deg about its base: invalid. Its boxy form (33 segments) is not done at all. Every form of the cap failed the same way.
- **Trigger:** grown bodies T3 (`Grow` under a cast's 1deg draft), 2026-11-28.
- **Cause:** unknown: the drafted faces do not close at some tangent line/arc joins.
- **aicad's handling:** a `Grow` does not use DraftAngle. `kits/grown/kernel/draft.py` `drafted` builds each side as the ruled face from its segment to that segment's offset in the plane at the far end (exact for lines and arcs, a moved-point spline for splines), joins the offsets where they meet, and sews the solid. A taper that closes the outline is refused naming the side.
- **Status:** worked around.
- **Found:** grown bodies T3, 2026-11-28.
- **Upstream:** candidate (the outline is in the repro, not minimal).
- **Repro test:** `tests/occt/test_occt_780.py`: the cap's soft outline drafted 1deg on every side, done and invalid; the undrafted prism is valid.

## F. Split and merge

### OCCT-027: `BRepAlgoAPI_Splitter` maps a face to a compound, can return a compound, and breaks the solid on a coplanar plane

- **Operation / API:** `BRepAlgoAPI_Splitter` (the route spec §5.2 first named).
- **Class:** wrong geometry (detected in the spike).
- **Symptom:** history maps a face to one compound of pieces; a top pierced by a hole splits to a COMPOUND, not a solid; a plane in the face's own plane gives an invalid solid with volume -3500.
- **Trigger:** spike §4 route table.
- **aicad's handling:** not used; `BRepFeat_SplitShape` with `BRepAlgoAPI_Section` edges (`faceops.split_faces`), pieces read from `Modified(face)`; volume unchanged to 1e-9 and one valid solid are checked.
- **Status:** handled (avoided).
- **Found:** M2b spike.
- **Upstream:** the invalid-solid case is plausibly reportable; no raw repro kept.
- **Repro test:** `tests/occt/test_occt_027.py`, the OCCT part only: `BRepAlgoAPI_Splitter` of a face by a tool in its own plane leaves it unsplit, yet `Modified` returns the face itself and each of its edges itself. Not tested: the face-to-compound history comes from aicad's own `BRepTools_ReShape` route (the spike's route B), and the COMPOUND result from splitting a `BRepAlgoAPI_Cut` result, which is a compound (on the solid inside it the split is a valid solid). The coplanar invalid solid traces to that self-`Modified` history replayed through ReShape.

### OCCT-028: split edges are smooth (CN), and a unify merge undoes the split

- **Operation / API:** `BRepFeat_SplitShape`, `ShapeUpgrade_UnifySameDomain`.
- **Class:** wrong geometry (silent) if unguarded.
- **Symptom:** SplitShape gives the edge between two pieces of one face continuity CN (they share one `Geom_Plane`), so `DraftAngle` spreads across it: drafting a raw lower piece tilts the upper too (a valid solid of 6706005.473mm3 instead of the closed form 2529943.200). A later `fuse` merges each pair of pieces back into one face. SplitShape also reports untouched faces `Modified` into themselves.
- **Trigger:** spike §4-§5, §7; pinned in `test_tapered_histories.py` (mutation check: removing the crease fails 5 spike tests).
- **aicad's handling:** `faceops.split_faces` marks every shared edge C0 with `BRep_Builder.Continuity(..., GeomAbs_C0)` (faceops.py:178); `ops.fuse` gives `ShapeUpgrade_UnifySameDomain` `KeepShape` for every edge shared by a `below` and an `above` piece of the same split (ops.py:1056).
- **Status:** handled.
- **Found:** M2b spike / Task 5.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_028.py`: `BRepFeat_SplitShape` makes the shared edge `GeomAbs_CN`; drafting the lower piece then also tilts the upper (6006.984, not 5994.413; C0 gives 5994.413); the untouched -X face is reported `Modified` into itself. Not tested: the unify merge of the pieces, which is what `UnifySameDomain` is documented to do.

---

## G. Volume integration, booleans and tolerances

### OCCT-029: default-accuracy `BRepGProp` volume and area are wrong on freeform faces

- **Operation / API:** `BRepGProp.VolumeProperties_s` / `SurfaceProperties_s` with default accuracy.
- **Class:** precision (silently wrong numbers).
- **Symptom:** exact on planes, cylinders, cones, spheres and tori bounded by lines, circles and ellipses (within 4e-14 of bodies to 4.8e11mm3); not exact on freeform faces: 8e-4 of the body (1.6mm3 of 2026mm3) on the ops fuzz's filleted chamfer (BSpline fillet); 1.8e-8 on a filleted drafted D shape; 1.3e-5 (2.5mm3) on a pipe tee of r20 and r19.5 pipes, i.e. analytic faces trimmed by BSpline intersection edges; 1.6e-5 of the tee's area; torus faces' area off by 1.3e-7 of the face (volumes across tori fine, 4e-16); a helical thread (MakePipeShell's B-spline flanks): left- and right-hand M10x15 threads, mirror images, read 6e-6 apart, and one M10x30 at 24 seam phases 5e-6 apart, where at 1e-10 they agree within 1e-6 (the tests' bound; `tests/helix/test_helical_sweep.py` reads them exactly; G2a Task 2). Even at a requested 1e-10, a box with its fillets converted to BSplines was 4.7e-10 off the closed form while OCCT's own estimate said 4e-14, so "about 1e-10" holds on the real fillet bodies (agreement to <= 5e-12 with 1e-13/1e-14) but is not a guarantee. A fuse guard (`_require_direction`, since replaced) read the fuse of a hexagon onto a filleted chamfer as a loss (-0.137mm3) because the body's volume was off by 1.6mm3; at 1e-10 the fuse added the tool's 1.209mm3 exactly (`m2b-task-2-report.md` fix round 2). The integral of a freeform Common is off by 2e-4 of a 0.05mm cube.
- **Trigger:** `tests/test_measure.py::FilletedD` (`test_a_freeform_part_volume_mass_and_centre_are_exact`, `test_freeform_areas_and_face_centres_are_exact`, `test_the_overlap_of_freeform_bodies_is_exact`), `test_an_analytic_body_trimmed_by_bspline_edges_is_exact` (pipe tee); `tests/kernel/test_boolean_guards.py`; fuzz regression `fuse_onto_a_filleted_chamfer_misread_as_a_loss`.
- **Cause:** adaptive Gauss integration; the default rule is exact only on analytic faces and edges.
- **aicad's handling:** every volume, area, centre and inertia a user reads, and every volume a guard compares, goes through `faces.volume_props` / `surface_props` (`exact_volume`): OCCT's default accuracy only when `faces.is_analytic` (faces and edges), else aicad's own integration, `kernel/integrals.py`: Green's theorem over each face's parameter plane, Gauss points along each smooth piece of the surface and of the outline. It agrees with itself at twice the points within 6e-11 on every shape here, threads included, in 3 to 190ms a body.
- **Status:** partially handled. **Silent residual:** `fingerprint.describe` volumes stay on the default accuracy (stable for the same geometry, so determinism holds, but a diff shows that number), as do `faces.volume`, `area` and `centroid`, which the kernel uses to rank and to find, and the kits' own calls of `BRepGProp`.
- **Found:** M2b Task 2 fix rounds 1-4 (`4c3d5ba`), `e05d85d`, `b772477`.
- **Upstream:** the fact (a default-accuracy integral off by 8e-4 with no error flag) is worth a note; no minimal OCCT-only repro committed.
- **Repro test:** `tests/occt/test_occt_029.py`: an r5 x 10 cylinder made B-spline by `BRepBuilderAPI_NurbsConvert` reads 792.165 at default accuracy against 785.398 (1e-10 is exact); an r20/r19.5 pipe tee's default volume and area are 5e-5 off.

### OCCT-781: `BRepGProp` volume of a prism on clamped cubic B-splines swings with the accuracy asked

- **Operation / API:** `BRepGProp.VolumeProperties_s(shape, props, eps)` on a straight prism (`BRepPrimAPI_MakePrism`) whose face is bounded by lines and interpolating cubic B-splines (`Geom_BSplineCurve`, 18 poles, chord-length knots, clamped ends).
- **Class:** precision (silently wrong numbers), worse than OCCT-029: the requested accuracy is not met at any setting.
- **Symptom:** a 180mm2 face extruded 12mm (2157.79mm3) reads 2160.5 at 1e-6, 2180.8 at 1e-8, 2162.5 at 1e-10 and 2149.4 at 1e-12: never within 1e-3, and 1.5% apart. The face's own area at 1e-9 is right (it agrees with the polygon the outline was drawn from); the solid and face are `BRepCheck` valid. A plate 2.5mm thick on a closed spline of 8 points (29015.67mm3, its area times its thickness) reads 28576 at 1e-10 and 32178 at 1e-7, and its moment of inertia is up to 43% off. OCCT's Gauss-Kronrod integral (`VolumePropertiesGK_s`) is right there, and runs for minutes on a screw thread.
- **Trigger:** grown bodies T3's fuzz (`tests/grow/test_fuzz_grow_feature.py`), a smooth-form region, 2026-11-28.
- **Cause:** unknown: the side faces (surfaces of linear extrusion of the splines) integrated adaptively.
- **aicad's handling:** aicad does not ask OCCT for an accuracy: a shape that is not analytic is integrated by `kernel/integrals.py` (OCCT-029), which reads both of these to rounding (`tests/kernel/test_volumes.py`). A grown body's volume (`kits/grown/kernel/apply.py` `volumes`) is still its region's area times its thickness.
- **Status:** handled.
- **Found:** grown bodies T3, 2026-11-28.
- **Upstream:** candidate (a saved face, a prism and four accuracies).
- **Repro test:** `tests/occt/test_occt_781.py` (the face in `tests/occt/data/occt_781_face.brep.gz`): the prism's volume at four accuracies is never within 1e-3 of the face's area times its height.

### OCCT-783: `MakeFillet` of a drafted pocket tool's floor edges is done but invalid though its convex corners are wider than the fillet

- **Operation / API:** `BRepFilletAPI_MakeFillet` on every edge of the planar floor of a drafted prism (an outline of lines and tangent arcs, its sides ruled faces drafted 1deg inward, `kits/grown/kernel/draft.py` `drafted`).
- **Class:** wrong geometry (detected: `BRepCheck_Analyzer`).
- **Symptom:** a flanged grown body's pocket tool (the engine mount's: convex plan corners r3.77 at its top, 28.5mm deep, so r3.27 at its floor; its outline also has a few slight concave kinks where the offset outline's pieces meet) filleted 3mm round its floor is `IsDone` but invalid, and the body cut by it is "not a valid solid" (`feature-failed`); at 2mm the fillet is valid. A later tool of the same pocket with its concave kinks rounded as well, but fitted as many short tangent biarcs (`kits/grown/kernel/biarc.py`), failed at every radius down to 1mm; fitted as `form._exact`'s lines and arcs it filleted valid at 3mm. Later still, a cast cap's pocket fitted as lines and arcs with 1-1.5deg kinks where two arcs met (the fit's, not the pocket's: an opening then a closing is tangent-continuous) failed at every retry down to 0.9 x 3mm; drawn as one periodic spline through its points it filleted valid at 3mm, and so did the mount's and the engine's caps.
- **Trigger:** grown bodies flanged sections (spec §5d), the cast engine mount, 2026-11-29.
- **Cause:** unknown: the fillet's rolling ball at 3mm within 0.27mm of a floor corner's radius, or the concave kinks (the fillets meeting there to be trimmed).
- **aicad's handling:** a pocket's convex plan corners are widened by what the draft takes off by the floor (`kits/grown/kernel/flange.py` `radius`) and its concave ones rounded to the process's outside radius (`inside_round`, a closing), each loop of its outline drawn as one periodic spline through its points 0.75mm apart, no kink anywhere (`kits/grown/kernel/apply.py` `_pocket_region`); `_floor_filleted` checks the filleted tool and retries at 0.98, 0.95 and 0.9 of the radius, else refuses the feature.
- **Status:** worked around.
- **Found:** grown bodies flanged sections, 2026-11-29.
- **Upstream:** candidate (a saved tool and one fillet).
- **Repro test:** `tests/occt/test_occt_783.py` (the tool in `tests/occt/data/occt_783_tool.brep.gz`): its floor filleted 3mm is done but invalid, 2mm valid.

### OCCT-030: `BRepAlgoAPI_Common` of a thin slab with a body returns empty

- **Operation / API:** `BRepAlgoAPI_Common` (also `Cut(slab, before)` returned the whole slab).
- **Class:** wrong geometry (silent).
- **Symptom:** the Common of a 1e-3mm circular slab with a composite body (hexagon prism with a circle prism poking out through its slanted side and a box beyond it) is empty although the slab overlaps the body; correct only from slab thickness 6e-3 up (volume 0 for 1e-5 to 5e-3).
- **Trigger:** `tests/kernel/test_fuzz_ops.py::test_ceiling_on_a_slanted_side_is_under_material` (asserts the OCCT miss itself) with `REGRESSIONS["ceiling_on_a_slanted_side_slab_probe_misses"]`.
- **Cause:** unknown.
- **aicad's handling:** found in a **test oracle** (`tests/kernel/invariants.py` `material_over_opening`), not the kernel, whose history was right. The oracle now classifies points just beyond the surviving face (`material_over`, gaps 1e-3 to 1e-6mm and triangulation centroids) with no boolean. `material_over_opening` is kept for a boss test and has the same weakness. The kernel's own boolean guards measure through `Common`/`Cut` on tool-sized shapes; whether the same OCCT miss could affect them is not established.
- **Status:** handled in the oracle; open for the kernel (not known to be affected).
- **Found:** fuzz profile seed 1, M2a (`9e184af`; `fuzz-start-report.md`).
- **Upstream:** candidate for upstream report: a repro exists through aicad, not a raw BREP.
- **Repro test:** `tests/occt/test_occt_030.py`: a pure-OCP rebuild of the fuzz body (10mm box, hexagon prism with corner radius 2.5 on y = 10, an r3 through cut): the Common with an r2 slab 1e-3 thick on the slanted side is 0 although a point inside the slab classifies IN (1e-2 gives volume); with the slab's default seam direction it returns the whole slab instead.

### OCCT-031: loose bounding boxes overshoot after a boolean

- **Operation / API:** `BRepBndLib.Add_s` (non-optimal) of a boolean result.
- **Class:** precision.
- **Symptom:** a boolean's new BSpline intersection edges overshoot the body's box (0.012mm on a pipe tee).
- **Trigger:** pipe tee fixture in `tests/kernel/test_boolean_guards.py` / `test_measure.py` (tee); `op_guards._box` docstring.
- **aicad's handling:** `ops._require_within` reads loose bounds first and computes `AddOptimal` (0.05-0.08s on filleted bodies) only when those reach outside; tolerance `BOUNDS_GAP` 1e-6mm plus the result's own tolerance. The `faces.bounds` helper uses the plain box.
- **Status:** handled for the boolean guard.
- **Found:** M2b Task 2 fix round 4.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_031.py`: an r20 cylinder cut by an r7 cross bore: the loose `BRepBndLib::Add` box reaches y = 20.0116, the optimal one 20.

### OCCT-032: fused faces whose wires do not close exactly change the area

- **Operation / API:** `BRepAlgoAPI_Fuse` / unify; `BRepGProp` surface.
- **Class:** precision.
- **Symptom:** two bosses placed from tolerance-carrying bounds fuse into one face whose wire does not close: at two corners an edge ends 3.04e-7mm from where the next starts and the vertex tolerance bridges it. Pieces made by a split of such a face sum to 84.0000024 against the source's 84.0000021; nothing is missing.
- **Trigger:** `REGRESSIONS["split_of_a_face_with_tolerance_gaps"]` (`tests/kernel/test_fuzz_ops.py`).
- **aicad's handling:** test oracle only: `tests/kernel/invariants.py` `wire_gaps` lets the cover invariant allow the sum of the gaps times half the face's bounding diagonal. The kernel is unchanged.
- **Status:** handled (measurement artefact in the oracle).
- **Found:** fuzz seed 6, M2b hardening (`3370d14`).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_032.py`: a 10mm box with three 7 x 7 x 6 boxes fused in turn at the regression's tolerance-shifted corners, each unified: the merged back face's wire has 3.04e-7mm gaps, and its two split pieces sum to 84.0000024 against 84.0000021.

### OCCT-033: primitive builders accept degenerate sizes, or refuse near-equal radii

- **Operation / API:** `BRepPrimAPI_MakeCylinder` / box with zero sizes; `BRepPrimAPI_MakeCone` with near-equal radii.
- **Class:** wrong geometry (silent) for zero sizes; misleading error for the cone.
- **Symptom:** "OCCT raises on some bad sizes but silently builds degenerate shapes for others (e.g. a zero-radius cylinder)"; `MakeCone` refuses two radii closer than OCCT's confusion tolerance ("cone with two identic radii").
- **Trigger:** `tests/kernel/test_failures.py::test_primitive_with_non_positive_size_raises` (from `ed047dc`); `tests/kernel/test_taper_cone.py`.
- **aicad's handling:** `ops._require_positive` before every primitive (ops.py:367); `ops.CONE_MIN_DR` = 1e-7mm, radii closer are `feature-failed` (spec §5.2).
- **Status:** handled.
- **Found:** M1a (`ed047dc`); cone M2b Task 2 (2026-09-29).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_033.py`: `MakeCylinder(0, 10)` and `(5, 0)` are done with an invalid zero-volume shape while `MakeBox` with a zero side raises; `MakeCone(5, 5 + 1e-8, 10)` raises "cone with two identic radii" (1e-7 apart builds).
- **Linux x86_64 (OCP 8.0.1):** the zero-radius and zero-height cylinders behave as on macOS (done, invalid, volume 0). The refusals raise `Standard_DomainError` (the zero-side `MakeBox`, empty message; the 1e-8 cone, "cone with two identic radii"), not `Standard_Failure`. In OCP 8.0.1 on Linux every OCCT exception class derives straight from `Exception`, none from `Standard_Failure` (`issubclass(Standard_DomainError, Standard_Failure)` is False), so `except Standard_Failure` does not catch it there. `test_occt_033.py` keys the class on `sys.platform`; `ops._require_positive` and `CONE_MIN_DR` refuse these inputs first.

### OCCT-034: the chamfer builder makes left-handed planes

- **Operation / API:** `BRepFilletAPI_MakeChamfer` faces' `gp_Pln` axis.
- **Class:** wrong geometry (silent) in a reader of ours: the surface normal (X x Y) is opposite to the plane's axis.
- **Symptom:** chamfer faces reported inward normals in `query`, `measure` and `fits`.
- **Trigger:** a left-handed chamfer face; no named test in the source (`quick-wins-report.md`: "No existing test changed").
- **aicad's handling:** `faces.plane_normal` flips for an indirect `gp_Ax3`.
- **Status:** handled.
- **Found:** quick-wins (`quick-wins-report.md`; date not recorded).
- **Upstream:** no (documented orientation semantics).
- **Repro test:** `tests/occt/test_occt_034.py`: each of a 10mm box's 12 edges chamfered 1mm alone: 8 chamfer faces lie on indirect planes whose axis (orientation applied) points into the box while the face's true normal points out; `MakeBox`'s own planes are all direct.

### OCCT-035: `BRepExtrema_DistShapeShape` reports an on-edge solution's point as the origin

- **Operation / API:** `BRepExtrema_DistShapeShape` (`PointOnShape1/2`).
- **Class:** wrong geometry (silent).
- **Symptom:** a closest-pair solution lying on an edge comes back with its point at the origin.
- **Trigger:** `measure._solutions` docstring; no minimal repro or test named for it in what was read.
- **aicad's handling:** pairs whose points are not `distance` apart are dropped as bogus (`measure._solutions`, measure.py:301). Spec §10 notes `fits`' coplanar-contact rule relies on OCCT's closest-point solutions ("only" is judged from them).
- **Status:** partially handled.
- **Found:** M1b/M1c (`measure.py`); date not recorded.
- **Upstream:** possible; no repro.
- **Repro test:** `tests/occt/test_occt_035.py`: a 10 x 10 x 2 box at (-18, -20, 0) against the z = 0 face of a 36 x 40 x 30 box at the same corner: one `IsOnEdge` solution's point is (0, 0, 0), not on the box. The first minimal repro of this entry.

### OCCT-036: `BRepOffsetAPI_MakeOffset` cannot mitre some outlines

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)`.
- **Class:** misleading error (`IsDone()` is False).
- **Symptom:** the mitred offset of a dumbbell outline is not done at every distance, so a pinch or vanishing is detected but not an edge collapse.
- **Trigger:** dumbbell polygon, `tests/kernel/test_taper.py` (`DUMBBELL`, line 706); `sketch._wires_and_edges` / `_offset_keeps_its_shape` (sketch.py:94, 118); `m2b-task-2-report.md` §2.
- **aicad's handling:** falls back to the round-cornered (`GeomAbs_Arc`) offset, which only tells one wire from several or none. In a printed member's core (`kernel/sections.py`): R2 fix C2's `_loop_offset` takes a loop's `GeomAbs_Arc` offset where it will not mitre, its reflex corners rounded (−π/4·t² each against the mitre's −t²); since R2 fix C3 only short of the loop's necks (`_necked`) and only as one valid loop at the exact round-cornered offset area (`_loop_area`), and past a neck the face is eroded by booleans (`_eroded`, mitred, exact), so neither a dumbbell with a hole (before C2) nor a hole-free one (before C3) reads its equivalent rectangle's core (`tests/structure/test_printed_core.py::test_an_outline_occt_will_not_mitre_takes_its_round_cornered_offset`, `::test_a_necked_outline_is_read_by_its_erosion_past_the_neck`, `::test_a_hole_free_dumbbell_is_eroded_never_read_as_its_rectangle`). The same outline laid on its plane turned over is mitred past its neck, wrongly (OCCT-061). Since R2 fix H3, two more guards send a face to the erosion: an edge whose offset comes out no longer than `NEAR`·t (`_eaten`: at a neck half-gap equal to t the round-cornered offset read 7.3% more core, 25% past it), and round corners that take more than `ROUNDED` (1%) of the core over the mitred one, so a holed face's core no longer jumps by up to about 7% on whether OCCT could mitre its outline (`tests/structure/test_printed_core.py`).
- **Status:** partially handled (spec §10 Taper limits).
- **Found:** M2b Task 2.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_036.py`: the `DUMBBELL` outline's `GeomAbs_Intersection` offset is not done at any t from 0.1 to 3; `GeomAbs_Arc` and an L outline offset.

### OCCT-037: STEP writer state is process-wide and its product names carry a counter

- **Operation / API:** `STEPControl_Writer`, `Interface_Static`, `Message` printers.
- **Class:** nondeterminism.
- **Symptom:** OCCT names each product "Open CASCADE STEP translator 8.0 <counter>" with a process-wide counter; STEP settings (`Interface_Static`) are process-wide; the default messenger prints transfer statistics to stdout (which corrupts a worker's JSON protocol).
- **Trigger:** two exports in one process.
- **aicad's handling:** `kernel/export.py`: `step_bytes` renames products by part path in transfer order, a fixed time stamp (`STEP_TIME_STAMP`), `_step_settings` sets and restores the settings, `_quiet` mutes and restores the messenger.
- **Status:** handled.
- **Found:** M1d Task 5 (`m1d-task-5-report.md`; the restoration was a review minor).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_037.py`: one box written by two `STEPControl_Writer`s in one process: products "Open CASCADE STEP translator 8.0 1" then "... 2", and the transfer statistics on stdout (subprocess).

### OCCT-038: a cut whose tool has a face coincident with the target's leaves slivers

- **Operation / API:** `BRepAlgoAPI_Cut`, through `Cut(target, by=tool)`.
- **Class:** misleading error (detected as `invalid-solid`).
- **Symptom:** a turned spindle cut from a rail, where the spindle's tenon shoulder lies exactly on the rail's face, leaves slivers of 0.5–2mm³. The result is several solids, and aicad reports "cuts head_low into 13 pieces ... make the tool stop short of the far side". That message points at the far side, not at the coincident face that caused it. Moving the spindle by 0.01mm did not help.
- **Trigger:** the slat bed practice attempt 2 (`docs/superpowers/practice/bed/REPORT-slat_bed-2.md`, cycles 3 and 4): `Cut(rail, by=spindle)`, with the shoulder plane equal to the rail's top face.
- **aicad's handling:** none specific. The split is detected, but the message names the wrong cause. The agent worked around it with a drilled `Tool` (cylinders only, no shoulder). R1 batch 9: there is no guard of this entry's own to keep or remove; the split detection it relied on (`ops.shape_or_raise`'s `invalid-solid`) is every cut's and stays. As it does not reproduce in raw OCP, the slivers more likely came from aicad's placement or the attempt's exact geometry.
- **Status:** open. Candidates: name coincident faces in the `invalid-solid` message, or drop slivers under a volume tolerance.
- **Found:** slat bed practice article, 2026-10-03.
- **Upstream:** no.
- **Repro test:** none: did not reproduce at OCCT 8.0.1 in raw OCP. Tried: the spindle's turned profile (16mm tenon 20mm long, r13 shoulder, beads and swell, `MakeRevol` 360deg) standing in a 45 x 120mm rail with its shoulder exactly on the rail's top face, placed by location and by copy, with and without the beads, one spindle at a time, all twelve as one compound and twelve in turn, on a plain rail and on one fused with its tenon: every `Cut` was one valid solid. The slivers may need aicad's placement or the attempt's exact geometry (the practice project now uses a drilled `Tool`).

### OCCT-039: `BRepAlgoAPI_Common` does not finish on coincident faces

- **Operation / API:** `BRepAlgoAPI_Common`, through `no_interference(a, b)`.
- **Class:** misleading error ("boolean common did not finish").
- **Symptom:** `no_interference(spindle, rail)` fails to finish when the spindle's round tenon ends exactly at the bottom of its hole, so two faces coincide. The same geometry on the top rails passed.
- **Trigger:** the slat bed practice attempt 2 (`REPORT-slat_bed-2.md`, cycle 7). Drilling the hole 1.5mm deeper than the tenon made it finish.
- **aicad's handling:** none specific. The check fails with the kernel's message, which does not name the coincident faces. R1 batch 9: there is no guard of this entry's own, so none to keep or remove; a `Common` that does not finish still fails the check with that message, which stays (every boolean's).
- **Status:** open. Candidates: retry with a fuzzy value, or say in the message that coincident faces are the likely cause.
- **Found:** slat bed practice article, 2026-10-03.
- **Upstream:** no.
- **Repro test:** none: did not reproduce at OCCT 8.0.1 in raw OCP. Tried: `BRepAlgoAPI_Common` of the turned spindle with a rail drilled r8, 8.05 and 8.1, the tenon ending exactly at the hole's bottom and 1.5mm short of it: each finished at once, done, volume 0.

### OCCT-041: `BRepFilletAPI_MakeChamfer` reports no failing edge, and fails at a size just above ones that work

- **Operation / API:** `BRepFilletAPI_MakeChamfer::Build` (through `ops.chamfer`).
- **Class:** misleading error.
- **Symptom:** a failed chamfer is `IsDone()=False` and nothing else: unlike `MakeFillet` (`NbFaultyContours`, `FaultyContour`), the chamfer builder has no faulty-edge API in OCP 8.0.1 (`dir(BRepFilletAPI_MakeChamfer)` has no `Faulty*`, `StripeStatus` or `HasResult`). On the L1 probe's rim (`gadget.Base`'s top, 18 edges) 0.4mm fails while every size bisected below it passes up to 0.3984mm; alone, 4 of the 18 edges fail at 0.4mm (two 0.227mm edges where the bosses meet the end wall, and the two boss arcs). Whether an edge fails depends on the edges chamfered with it: the 9 edges holding one short edge and one boss arc that each fail alone pass together at 0.4mm (the other 9, holding the other two, fail), so halving the edge set misses half the edges that fail alone.
- **Trigger:** `tests/layout/test_edge_retry.py::test_the_probes_rim_chamfer_names_its_failing_edges_and_the_size_that_works` (the fixture `tests/fixtures/projects/l1_gadget`, its four `edges_between` chamfers replaced by `Chamfer(0.4 * mm, edges_of=self.body.top)`).
- **Cause:** unknown; the failing edges are shorter than the chamfer or end where a 4-edge vertex meets, the cases the `MakeFillet` header calls unhandled.
- **aicad's handling:** `kernel/edge_retry.py`: on failure only, retry edge by edge to name each edge that fails alone (midpoint, length, its two faces), then the rest together (halving a set that fails until each piece works: those fail only together), and bisect the size on a 0.01mm grid (8 tries, 64 builds at most), so the message names the edges and a size that works (0.39mm here).
- **Status:** handled.
- **Found:** L1 planning, 2026-10-08 (the probe's stuck point 13).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_041.py`: `MakeChamfer` has none of `MakeFillet`'s `NbFaultyContours`, `FaultyContour`, `StripeStatus`, `HasResult`; on a new minimal input (a 30 x 20 x 10 ring with two r2 bosses inside an end wall), each boss's top arc alone fails at 0.2 and 0.4mm while all 12 top edges chamfer together at 0.4 and 0.47mm, and at 0.5mm all fail with nothing naming an edge.

### OCCT-042: a glued boolean reads 0 where the shapes cross

- **Operation / API:** `BRepAlgoAPI_Common` and `BRepAlgoAPI_Cut` with `SetGlue(BOPAlgo_GlueEnum.BOPAlgo_GlueShift)`, as the boolean guard's defect reading (`Common(after, tool)` for a cut, `Cut(tool, after)` for a fuse) would use it.
- **Class:** wrong geometry (silent). The glued boolean reports done and returns an empty result, where the unglued one returns the overlap.
- **Symptom:** glued `Common(plate, tool)` of a 100x100x10 plate and a 20x20x30 tool through it reads 0mm³; unglued reads 4000mm³. The guard would pass a "cut" that returned the plate unchanged (4000mm³ left inside the tool) and one that stopped 1mm short (400mm³). Glue is exact when the defect's faces lie on or strictly inside the tool's; it reads 0 when they cross.
- **Trigger:** `tests/kernel/test_boolean_guards.py::test_a_glued_common_reads_zero_where_shapes_cross`, and `tools/probe_guard_glue.py --seed 20261008` (OCCT 8.0.1): 1543 injected defects over 16 families, 1354 real defects, glue read 0 for 436 of them. Missed: a cut that returned the body unchanged (99 of 99), stopped short (99 of 99), applied one tool of two (100 of 100), a result cut by a slightly shifted or tilted tool (95 of 95), a fuse notch straddling the tool's wall (5 of 61) and a perturbed fuse (38 of 96). Never missed: islands, slabs, slivers, membranes, body faces and voids, where the defect's faces lie on or inside the tool's.
- **Cause:** glue assumes the shapes meet only by coincidence (same faces, or none), which OCCT documents as its precondition; where faces cross, the intersection it skips is the one that matters.
- **aicad's handling:** glue is never used. The guard's defect boolean stays unglued (`ops._require_sound`), and the ~6x speed (3.6s to 0.6s on a gear ring's cut) is foregone. A glued path (ed94d62, off by default, with an audit file) was built to adopt glue if it never misread a defect, and reverted when the probe showed it does.
- **Status:** open (nothing in aicad is exposed; this entry is the reason not to try glue again).
- **Found:** performance review round 2 (2026-10-08), 5151543 (the glued path it reverted: ed94d62).
- **Upstream:** not a defect (documented precondition); note only.
- **Repro test:** `tests/occt/test_occt_042.py`: glued (`BOPAlgo_GlueShift`) `Common` of a 100 x 100 x 10 box and a 20 x 20 x 30 box through it is done with volume 0; unglued it is 4000.

### OCCT-043: a multi-turn helical sweep crossing a planar face booleans wrongly by seam phase

- **Operation / API:** `BRepAlgoAPI_Fuse` / `BRepAlgoAPI_Cut` / `BRepAlgoAPI_Common` of a solid made by `BRepOffsetAPI_MakePipeShell` (Frenet mode) along a many-turn helix (a thread's tooth) with a cylinder or a bored block, where the swept tooth crosses a planar face of the stock: its end faces, or a face inside its axial range (a shaft's shoulder, a counterbore's floor).
- **Class:** wrong geometry (silent). The result has `is_valid == True`.
- **Symptom:** with an M10x1.5 tooth of 20 turns, the volume of the core cylinder fused with the tooth depends on the helix's seam phase. Across 24 phases it is correct (1965mm³) at only some of them. At the others the core is lost (363mm³), the pieces don't merge (about 2027mm³), or the volume is negative. Cutting the same tooth from a bored block raises "Null TopoDS_Shape" at 22 of 24 phases. G2a planning's crossing measurements (M10x1.5 thinned 0.2mm, 30mm core; an 8.4mm nut): crossing both end faces the fuse is wrong at many phases (not done; 2 solids; 325mm³, the core lost), the nut cut gives three different volumes, and a guard comparing the result with the boolean's own material reading passed 6 of the wrong fuses and every wrong cut: a crossing tool cannot be checked by booleans that share its intersection. G2a Task 2 review and fix round 1 (the tooth swept whole, clipped inside the material at both ends, crossing a face inside it): a bolt threaded up into its head (a 30mm core under a 7mm head, the tooth 33mm, crossing the shoulder at z = 30) was wrong at 3 of 24 phases (+5.96, −3.12 and −3.3mm³; the third not reproducible run to run), read as no effect at 4, and failed outright at others; a counterbored M10 nut's groove (crossing the counterbore floor 2mm down) succeeded at 0 of 24 (invalid solid, or no effect). A material reading from the boolean's own pave filler moved with its error (287.95 against a change of 287.93mm³ where 281.96 was right); a fresh `Common(body, tool)` read 335.4 and 648.4mm³ there, so it disagrees. The fresh `Common` is itself hit at some phases (it read 0 at 5 of the nut's 24 phases and was not done at 1), so it signals a failure rather than giving a second answer.
- **Trigger:** the G2 research experiments `docs/sources/research_notes/Gears II and threads in CAD/helical_experiments/` (exp2–exp7, OCCT 8.0.1 via cadquery-ocp-novtk 8.0.1.0.0); `tests/helix/test_helical_sweep.py::test_a_bolt_threaded_into_its_head_is_right_or_refused_at_every_phase` and `::test_a_counterbored_nut_is_right_or_refused_at_every_phase` (24 phases each, crossing a face inside the material), `::test_every_seam_phase_gives_the_same_solid` (the clipped M10x30), and `::test_the_kernels_own_failure_is_retried_per_turn` (the nut's groove swept whole, `helix.WHOLE_FIRST`: the kernel's own failure, retried).
- **Cause:** upstream OCCT issue #1543 (open, 7.9.3 and 8.0.1): the boolean's handling of the swept tooth's faces where they cross the stock's planar ends.
- **Workaround (measured):** keep the thread tool strictly inside the stock's Z range, which was correct at all 24 phases. Or build per-turn solids (bd_warehouse's method), which fused correctly at 12 of 12 phases, about 1.2s per M10x30. Either way, check volume and solid count after the boolean, because `is_valid` alone misses this.
- **aicad's handling:** `kernel/helix.py`. The end faces: a helical tool is clipped 0.01mm inside the body's material along its axis (`axial_range`, `MARGIN`). A face inside the material, which no clip avoids: the tool is built one turn per sweep, sewn into one solid (`swept_tool(per_turn=True)`, `_sewn`; bd_warehouse's method), which gave the right solid at 24 of 24 phases on both the shoulder and the counterbore floor, against at most 1 of 24 swept whole; it costs 1.06x the whole sweep (2.18s against 2.06s an M10x30 phase). Every helical boolean is checked (`join`, `_check`) against the profile's Pappus volume, the solid count, and a fresh material reading (`_material`: its own exact `Common` of the body before and the tool, sharing nothing with the boolean), the body's change within 1% of the tooth; a failure, `no-effect` included, is `feature-failed` naming the guard and both readings (swept whole first, `WHOLE_FIRST` or a first feature, it is retried per turn). A modelled internal thread cuts its countersinks after the groove (G2a Task 4), which removes the lip the inside clip leaves.
- **Status:** handled: no known input gets through wrong by more than the guard's tolerance. On the default per-turn path every probe agreed with an oracle independent of the guard (G2a Task 2 re-review: the bolt into its head, one and two starts; the counterbored nut, left hand; a filleted and chamfered core; a nut with an axial pin hole and one with a radial set-screw hole, against the same cuts made in the other order; 24 phases each). **Residuals:** errors under 1% of the tooth are below the guard by design (`VOLUME_TOL`). The fresh `Common` can err with the boolean: swept whole (`WHOLE_FIRST`, test-only with a body), the bolt into its head at 105deg was accepted 0.006mm³ off (2e-5 of the tooth), the `Common` reading 281.958 against 281.964mm³ in lockstep; every gross failure was caught. A crossing at which the per-turn tool fails too is refused, not built.
- **Found:** G2 research (2026-10-09), `helical_and_threads.md`.
- **Upstream:** known (#1543).
- **Repro test:** `tests/occt/test_occt_043.py`: an M10 x 1.5 tooth swept two turns (Frenet `MakePipeShell`) crossing both ends of a coaxial core: fused at phase 0 it is one 197.0mm³ solid; turned 180deg it is done but two solids, 202.4mm³, nothing merged. One turn does not reproduce.

### OCCT-044: `MakePipeShell` sweeps a lone profile from the spine point nearest it, not from the spine's start

- **Operation / API:** `BRepOffsetAPI_MakePipeShell(spine)` with one profile added `Add(profile, WithContact=False, WithCorrection=False)`, Frenet mode, along a helix (`helix.swept_tool`), the profile not on the spine.
- **Class:** wrong geometry (detected).
- **Symptom:** a `HelicalSweep` whose profile is drawn more than about half a pitch along the axis from its frame's origin (a worm's axial tooth centred on its mid-length, 15mm up a 30mm worm of lead 4.712mm) is swept from the spine point nearest the profile, a whole number of turns from where the sweep starts. Every full-turn piece of a per-turn tool is shifted alike, so they sew; the last, shorter piece is not, and the pieces fail to sew ("its turns did not sew into one closed shell": 8 free edges, 2 shells, the last junction a pitch apart). Swept whole, the tool lands turns away from the body and the join is refused. A coil of a 0.6mm circle on a 5mm core, pitch 4.712mm: right at v = 0 and 2mm, refused at 5mm and 15mm.
- **Trigger:** `tests/helix/test_profile_off_its_spine.py` (fails without the guard at v = 5 and 15mm, per turn and swept whole); `tests/mech/test_worm.py::test_a_worm_is_a_core_and_a_helical_tooth_inside_it`.
- **Cause:** documented placement (`BRepFill_SectionPlacement`): a profile not at the spine's start is located by its nearest point on the spine, and a helix passes near it once per turn.
- **aicad's handling:** `kernel/helix.py` `swept_tool` lifts each spine along the axis by the profile's centroid height (`_centroid`), so the profile sits at the spine's start: the screw motion, so the solid, is the same. Every thread and helical sweep test passes unchanged.
- **Status:** handled (every profile now starts on its spine; the volume guard still checks each join).
- **Found:** G2a Task 7 (the worm, 2026-10-09).
- **Upstream:** not a defect (documented placement); note only.
- **Repro test:** `tests/occt/test_occt_044.py`: a Frenet sweep along an r5 helix (pitch 4.712) of an r0.6 circle at height v: the first section lands at v - k * pitch (0.288 for v = 5, 0.864 for v = 15); v = 2 starts at the profile.

### OCCT-045: a rigid sweep read two solids 168mm apart as touching (aicad-level: aicad trusted the classifier outside a solid's box and never checked a solid's orientation; first filed as a suspected `BRepClass3d_SolidClassifier` fault)

- **Operation / API:** the containment test of `kernel/measure.py` `Unit.distance` (`Unit.holds`: one vertex of each solid classified against the other unit's solids by `BRepClass3d_SolidClassifier`, loaded once, the point moved back by the step's transform), under `mech.turns(..., over=...)`'s `RigidSweep`.
- **Class:** wrong result (silent): a false `gear-interference`.
- **Symptom:** the G2a after-probe's stroke check, its M10 thumb screw's thread built at exactly 180deg, failed "slide.screw and slide.base touch or overlap ... at (-113.95, -37.9, 23.65)mm"; at 170deg it passed. That location is exactly the midpoint of the pair's true nearest points at the sweep's first step (rack +0mm): the screw's knob at (-197.91, -37.9, 25.8) and the base's ear at (-30, -37.9, 21.5), 167.96mm apart (measured on a scratch copy of `docs/superpowers/practice/g2-probe-after/project/parts/`, G2a final fixes). So the faces' distance was right, and the reading was set to 0 afterwards: the only path in `Unit.distance` that does so is `holds`, a classifier calling one solid's vertex IN the other (the screw's first vertex, (-211.15, -40.23, 25.76), against the base, or the base's, (50.5, 26, -25), against the screw), each far outside the other's box. The thread's phase moves the screw's first vertex, which fits a failure at 180deg and not at 170deg.
- **Trigger:** not reproduced. With the after-probe's parts at 180deg (its final model; the failing build's base may have differed), every reading was right: the stroke built cold, in process and through the CLI's worker, and after a build at 170deg filled the cache (the probe's sequence), with the box skip off; and the screw turned about its axis at 360 phases, 1deg apart, at each of the 33 steps (11880 readings, the nearest 14.56mm), against an independent whole-solid `BRepExtrema_DistShapeShape`.
- **Cause:** aicad-level (reclassified in R1 batch 9, 2026-10-13). `BRepClass3d_SolidClassifier` calls a point outside a solid's box IN only when it loaded that solid as a hole in space: `Load` classifies an infinite point, and if that reads IN, `Perform` answers IN for every point off the box instead of OUT (an inside-out solid, whose faces are turned in, is such a solid: a reversed 10mm box reads a point 190mm away IN, and `BRepExtrema_DistShapeShape` reads 0 to a box 190mm off it). That is the classifier's documented reading of an inside-out solid, not a fault. The probe's points were each far outside the other solid's box, so the solid they were classified against was loaded as a hole in space; aicad asked it anyway and never checked its units' solids' orientation. Not known: why that solid read so in the probe's build (an inside-out solid, or a wrong infinite-point reading on the thread's B-spline faces at 180deg). Today's build of the probe's parts at 180deg has every solid outward (positive volume, the infinite point OUT; checked in R1 batch 9), so the input is gone. Original suspicion, kept: the classifier's ray-parity count against the helical thread's B-spline faces, or the base's, for that one point.
- **aicad's handling:** `kernel/measure.py`. A touch the sweep reads only because the classifier put a vertex inside (`Unit.distance`'s `held`; a touch the faces' own distance found stands, G2a final fixes round 2), and its slack does not part, is confirmed before it fails, by `_second_reading`: the whole moved solids' distance from a fresh, single-threaded `BRepExtrema_DistShapeShape`, sharing nothing with the sweep's face pieces or classifier, and, only where one's box holds the other's (one may lie inside the other), their `Common`'s volume. If that reading says apart, the sample is taken as apart and the passing message says so: "the sweep read A and B touching, but the whole solids measure Xmm apart: OpenCascade's error in the first reading (OCCT-045), taken as apart"; if OCCT cannot say, the touch stands and fails. `tests/mech/test_train.py::test_a_touch_the_whole_solids_refute_is_taken_as_apart_and_said` and `::test_a_touch_no_second_reading_can_refute_still_fails` inject the false reading; `::test_a_touch_the_faces_distance_found_is_not_read_again` shows the faces' own touch is not read again. Separately, a pair whose moved boxes stay over 1mm apart at a step is no longer measured there (G2a final fixes P6), so the probe's pair, never within 14mm, is not classified at all. R1 batch 9 removes the cause in aicad: `Unit` reverses each inside-out solid (negative volume) to the solid it bounds before it is classified or measured (`_outward`: the classifier and the whole-solid distance both read it so), and `Unit.holds` classifies a point only inside the solid's own box (a point off it is out, whatever the classifier loaded). `tests/kernel/test_occt045_unit.py` reproduces the probe's reading at the aicad level (two units 167.96mm apart, one inside-out, read 0 through `held`; and a classifier that calls every point IN) and pins both guards.
- **Status:** handled (aicad-level; the second reading stays as a backstop).
- **Found:** G2a after-probe (2026-10-09), `docs/superpowers/practice/g2-probe-after/project/REPORT.md` stuck point 9.
- **Upstream:** no: no repro.
- **Repro test:** `tests/occt/test_occt_045.py` pins the documented reading aicad now guards against (a note, not a claimed defect, as OCCT-044's): a 10mm `BRepPrimAPI_MakeBox` solid `Reversed()` classifies gp_Pnt(200, 5, 5) `TopAbs_IN` and reads 0.0 by `BRepExtrema_DistShapeShape` to a 10mm box at x = 200; unreversed, `TopAbs_OUT` and 190mm. The probe's own reading was not reproduced in raw OCP. Tried: a 10-turn M10 Frenet-swept tooth turned through 360 phases 1deg apart, 8 points about 168mm away classified by `BRepClass3d_SolidClassifier` (loaded once and built per point): 5760 classifications, none IN or ON. Each catalog point lies far outside the other solid's box, which the classifier checks first for an outward solid, so the false touch came from what aicad handed it (the step's transform was the first suspect; at the first step it is the identity). The aicad-level reproduction is `tests/kernel/test_occt045_unit.py`.

### OCCT-046: `ShapeUpgrade_UnifySameDomain` changes the shape it merges in place (a D on a round end of its diameter)

- **Operation / API:** `ShapeUpgrade_UnifySameDomain(shape, True, True, True)` on a `BRepAlgoAPI_Fuse` result, in `ops.fuse`'s coplanar-face merge, which falls back to the un-merged union when the merge is invalid or its guard refuses it.
- **Class:** wrong geometry (detected): the guard refused a right fuse as `feature-failed`. With the guard's material reading made fresh instead, the fuse passed and returned an invalid solid (silent).
- **Symptom:** a D-shaft section extruded on the end of a round shaft of the same diameter failed "boolean fuse failed: the fuse lost part of the tool (227mm3 of 227mm3)". This happens as an agent draws a knob, a potentiometer or a stepper's shaft: `Cylinder(10*mm, 8*mm)`, `Extrude(Sketch.circle(3*mm).on(cap.top), 6*mm)`, `Extrude(Sketch.d_shape(6*mm, 4.5*mm).on(stem.end), 10*mm)`. Traced in `ops.fuse` (D1 Task 2 fix round 1):
  - The fuse's own result is valid, with or without the shared pave filler.
  - The merge joins the D's arc face to the shaft's side (one cylinder) into an invalid face, so the union is kept. But the merge has already changed the union's shared sub-shapes in place: it reads invalid from then on (its D face).
  - The guard then read that union. Its defect `Cut(tool, after)` read 0mm³ before the material reading `Cut(before, tool, pave, False)` and the whole tool after it.
  - On a union the merge never touched, that material reading changes nothing: validity, the defect and `Fuse(after, before)` read the same before and after it (knob and pot).
  - So the pave filler was not the cause. The first diagnosis (D1 Task 2) and the review's proposed fix (a fresh material reading) were wrong, and that fix alone left the knob invalid.
  - A D of 4.99mm, a D on a D, and a D on a `Cylinder`'s top passed, because their faces do not merge.
- **Trigger:** `tests/kernel/test_d_on_round.py` (a knob and a pot: one valid solid of the analytic volume). A raw OCP repro without aicad's merge did not reproduce it, as above.
- **Cause:** `ShapeUpgrade_UnifySameDomain` modifies sub-shapes of its input (presumably edge or vertex tolerances or p-curves, not inspected), which the input shares, so a merge it then gives up on still leaves the input changed.
- **aicad's handling:** `ops.fuse` merges a copy: `BRepBuilderAPI_Copy(shape, False, False)`, whose history carries the tags to the copy (`propagate(table, copier, ...)`), then `UnifySameDomain` on the copy. The union the guard and the fallback read is never touched. The knob and the pot fuse to one valid solid, and `aicad.parts.Nema` extrudes its D-flat on its round shaft again. The pave filler is still shared for the material reading (its documented saving on a gear ring's cut).
- **Status:** handled.
- **Found:** D1 Task 2 (2026-10-10); traced in its fix round 1, `.superpowers/sdd/d1-task-2-report.md`.
- **Upstream:** candidate, once a raw repro shows the input changed by an abandoned merge (not yet written).
- **Repro test:** `tests/occt/test_occt_046.py`: a new raw repro (Trigger said none reproduced): `MakeCylinder(3, 6)` fused with a D-section prism (r3 arc, flat at y = 1.5) on its top is valid; after `ShapeUpgrade_UnifySameDomain(union, True, True, True).Build()` the merge is invalid and the input union is invalid too, while a `BRepBuilderAPI_Copy` taken before stays valid. `UnifyFaces` is the trigger; a stem made by `MakePrism` of a circle does not reproduce.

### OCCT-049: `BRepOffsetAPI_MakePipeShell` and `MakePipe` stop at a kink in the spine and return a valid, short solid

- **Operation / API:** `BRepOffsetAPI_MakePipeShell(wire).Add(profile)` (its default transition) and `BRepOffsetAPI_MakePipe(wire, face)`, sweeping a circle along a wire whose edges meet at a joint that is not tangent (W1: a cable's path, its pieces lines and arcs).
- **Class:** wrong geometry (silent): OCCT returns a valid solid (`BRepCheck_Analyzer` passes) and says nothing.
- **Symptom:** the solid is the pipe along the edges before the first kink alone: 0.500 of πr²L for two 100mm lines at 90deg (r 3.5); 8% for the W1 feasibility's 9-edge cable path. `BRepBuilderAPI_RightCorner` sweeps the two lines whole (1.000, 7.3ms against 0.3ms), `RoundCorner` nearly (0.998, 2.1ms). The feasibility saw both corner modes throw `Standard_Failure` on its G1 path; on a line and a tangent arc they did not throw (W1 planning): not pinned.
- **Trigger:** `tests/occt/test_occt_049.py`; a cable whose span can't turn is drawn as its chord, kinked at both ends: `tests/mech/test_body.py::test_a_span_that_cant_turn_is_drawn_whole_along_its_chord`.
- **Cause:** unknown (the sweep's trihedron law is not defined across a C0 vertex; not investigated).
- **aicad's handling:** `kernel/cables.py` `cable_shape` never sweeps along more than one piece: one `MakePipe` per line or arc (each a single smooth edge), the pieces a compound, about 1.2ms a cable; each piece's volume is then checked against πr²·its length (within `VOLUME_TOL`, 1%), and a short one is `bad-cable` naming the cable ("report the layout"), never a silent stub.
- **Status:** handled.
- **Found:** the W1 feasibility study (2026-10-12), pinned in W1 planning (2026-10-13).
- **Upstream:** candidate for upstream report (two lines and a circle are a minimal repro).
- **Repro test:** `tests/occt/test_occt_049.py`: the shell and the pipe along the two lines are valid and 0.500 of πr²L; `RightCorner` sweeps it whole (the control).

### OCCT-051: `BRepOffsetAPI_MakePipe` along a spine under about 3e-4mm returns an invalid solid, a third short under 1e-4mm

- **Operation / API:** `BRepOffsetAPI_MakePipe(wire, face)`, a circle swept along one short smooth edge (a line or an arc; W1: a piece of a cable's path).
- **Class:** wrong geometry (detected): `BRepCheck_Analyzer` rejects the solid; nothing else flags it, and its volume reads as a third.
- **Symptom:** r 2.75: along a line of 1.1e-6 to 1e-5mm, or an arc of 2.75e-6 to 2.75e-5mm at R27.5, the pipe is invalid with 0.333 of πr²L; at 1e-4mm invalid with the whole volume; at 3e-4mm and over valid and whole. An arc of 4e-8rad at R27.5 throws in `GC_MakeArcOfCircle` first (W1 fixes probe, `tiny_pipe.py`, not kept). The edges are 10 to 100 times `Precision::Confusion()`.
- **Trigger:** `tests/occt/test_occt_051.py`. In W1, acos noise on a straight span off the axes (ports 1ulp off parallel, read through `moved_span`'s rounding) solved to two arcs of 1.49e-8rad, 1.02e-6mm at R68.25, and the volume guard read their pipes 30% of πr²L: `bad-cable` "swept ... short (OCCT-049)" on a valid model, 20 of 72 turned placements at R68.25 (W1 Task 4 review I1); a real S of 1.4e-5mm arcs (a 1e-4mm offset over 200mm) the same.
- **Cause:** unknown (not investigated).
- **aicad's handling:** `parts/cable_path.py` `span` takes a turn under `STRAIGHT_TOL` (1e-7rad) as none, the line taking up its length; `kernel/cables.py` `drawn` leaves a piece under `DRAW_TOL` (1e-3mm) out of the body (`cable_shape`) and out of a sweep's pieces (`kernel/measure.py` `_Bands.placed`), a gap nothing resolves; the path, its length and the cut keep it. The per-piece volume guard (OCCT-049) stays for every piece drawn.
- **Status:** handled.
- **Found:** W1 Task 4 review (2026-10-13), pinned in the W1 review fixes.
- **Upstream:** candidate for upstream report (one line and a circle).
- **Repro test:** `tests/occt/test_occt_051.py`: the pipe along a 1e-5mm line and along a 2.75e-5mm arc is invalid and 0.333 of πr²L; along 1e-3mm valid and whole (the control). aicad's guard: `tests/mech/test_body_fixes.py`.

### OCCT-270: `MakePipeShell`'s guide modes throw or misplace the profile on a straight spine and a simple rail

- **Operation / API:** `BRepOffsetAPI_MakePipeShell(spine).SetMode(guide, CurvilinearEquivalence, KeepContact)` with one profile `Add(profile, WithContact, WithCorrection=False)`: a 100mm straight spine along z, an r10 circle at its start, a rail through (10, 0, 0), (16, 0, 40), (20, 0, 100) (`GeomAPI_Interpolate`).
- **Class:** misleading error, and wrong geometry (silent).
- **Symptom:** `BRepFill_ContactOnBorder` (the rail as a boundary of the swept surface: the mode that should scale the profile to it) throws `gp_Trsf::SetScaleFactor` without curvilinear equivalence and is not made into a solid with it (`MakeSolid` raises); `BRepFill_Contact` with curvilinear equivalence the same. `BRepFill_NoContact` with curvilinear equivalence builds a valid solid of 27534mm³ where the unscaled circle swept 100mm is 31416 (the profile twisted and tipped off the plane square to the spine); `Contact` without it moves the circle to touch the rail (x 0 to 22) instead of scaling it.
- **Trigger:** the path sweeps' guide rail (`Sweep(guide=)`, 2026-10-27).
- **Cause:** unknown (not investigated).
- **aicad's handling:** a guided `Sweep` never uses the guide modes: `kernel/evaluate.py` `_apply_sweep` reads where the rail crosses the plane square to the spine at `GUIDE_STATIONS` places (`kernel/spines.py` `crossing`), scales the profile about the spine to reach it, and sweeps those sections in the plain corrected-Frenet mode (one smooth law through them, `sweeps.sweep`). The quadratic rail's horn reads its exact volume to 3e-6.
- **Status:** handled (avoided).
- **Found:** path sweeps, 2026-10-27.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_270.py`: the three contact modes on the spine and rail above: ContactOnBorder throws, NoContact with curvilinear equivalence is valid at 27534mm³ (not 31416).

### OCCT-271: `MakePipeShell` through several sections bulges between two equal sections

- **Operation / API:** `BRepOffsetAPI_MakePipeShell(spine)`, corrected Frenet, four circle sections each `Add(wire, vertex, False, False)` at its place on a 300mm straight spine: r11 at 0 and 200mm, r9 at 260 and 300mm (a chainstay round, then ovalising toward the shell).
- **Class:** wrong geometry (silent, by design of its law).
- **Symptom:** the solid is valid and passes every section, but between the two r11 sections its radius reads 14.4mm at 50mm and 14.7mm at 100mm: 143649mm³, where holding r11 and blending linearly to r9 is 105118. One edge or one per section, the same.
- **Trigger:** the path sweeps' `Sweep(sections=)` and the weld kit's ovalised tube ends, 2026-10-27.
- **Cause:** documented behaviour, unwelcome: the sections are interpolated by one smooth law along the spine (`BRepFill_NSections`), so a section held constant overshoots like any interpolating spline through a step.
- **aicad's handling:** `kernel/sweeps.py` `sweep` cuts the spine at each section (`spines.Track.piece`) and sweeps each piece from its section to the next (two sections blend linearly: r11 to r9 over 60mm reads 10.5, 10.0, 9.5 at its quarters), holds the last to the end, and sews the pieces into one solid with no face between them, checked against the pieces' volume. A guide's stations, which change smoothly, are swept as one.
- **Status:** handled (avoided).
- **Found:** path sweeps, 2026-10-27.
- **Upstream:** not a defect (its law interpolates); note only.
- **Repro test:** `tests/occt/test_occt_271.py`: the four sections above read 14.7mm at 100mm and 143649mm³; the two-section piece 200 to 260mm reads 10.0mm at 230mm (linear).

### OCCT-052: `BRepExtrema_DistShapeShape(...).InnerSolution()` is never set for a compound holding a solid, against a vertex inside that solid

- **Operation / API:** `BRepExtrema_DistShapeShape(shape, vertex)` (either order), `InnerSolution()` and `Value()`, where `shape` is a `TopoDS_Compound` holding a solid: aicad's placed body.
- **Class:** wrong geometry (silent) for aicad's reading. By the letter of OCCT's documentation it is intended: `InnerSolution` is "True if one of the shapes is a solid and the other shape is completely or partially inside the solid" (the OCP docstring of OCCT 8.0.1), and a compound is not a solid by its type. Nothing there says a compound's solids are not read; the measured behaviour matches a test of the top-level type (a compsolid holding the same solid is read inside).
- **Symptom:** a vertex 4mm inside a 400 x 200 x 10 box: against the box alone (placed or not) or a compsolid holding it, `InnerSolution()` True and `Value()` 0; against a compound holding it (alone, placed, or with another solid far off), `InnerSolution()` False and `Value()` 4.0, the distance to the nearest face, as if the vertex were outside. The same for a 2mm cube wholly inside the box against the compound: False, 3.0 (against the box alone: True, 0).
- **Trigger:** `tests/mech/test_fuzz_seated.py::test_a_clip_is_seated_exactly_when_it_is_on_its_plate`, its pinned `@example(y=0.0, z=-4.0)`: a clip port 4mm inside the base plate read "clip base.c is 4mm off base" and failed seated, where seated's rule (W1 Decision 42) says a point inside is 0 off (W1 fix batch 5's fuzz run, `w1-fix5-report.md`; pre-existing on db732bf2 by `w1-fix5-probes/seated_inside.py`). Minimal: `tests/occt/test_occt_052.py`.
- **Cause:** by the documentation's wording, the inner test runs only for a shape whose type is solid (or, as measured, compsolid); a compound's solids are not classified.
- **aicad's handling:** `kernel/cable_checks.py` `_gap` (cable_checks.py:431) reads a stop's point as 0 off its part when `InnerSolution()` is set or `BRepClass3d_SolidClassifier` puts it inside any of the body's solids (`faces.solids_of`), else `Value()`. `kernel/measure.py` `_touched_end` (measure.py:2869) passes the bracket's box, a solid, second: a part reaching into the box reads 0 (its vertices inside the box, or its faces crossing it); a box wholly inside one of the part's solids reads its distance to the nearest face, so that part is not taken as the chain's mount by touch and is swept step by step as any part, the conservative reading (such a part holds the chain's end inside it).
- **Status:** handled.
- **Found:** W1 fix batch 5's fuzz run (2026-10-13), fixed in 9b951c5e; catalogued in a side quest after W1 (2026-10-14).
- **Upstream:** not a defect by the letter of the documentation (a compound is not a solid); at most a documentation note that a compound's solids are not read.
- **Repro test:** `tests/occt/test_occt_052.py`: the box alone, placed, and in a compsolid read the vertex inside (0, the control); in a compound (alone, placed, with another solid) it reads outside, 4.0, either argument order; a 2mm cube inside it reads 3.0 against the compound. Its failure names `_gap` and `_touched_end` to re-check. aicad's guard: `tests/mech/test_fuzz_seated.py`.

### OCCT-063: `BRepAlgoAPI_Common` of a solid turned by a rotation with ~1e-215 entries and a plane loses the section's hole

- **Operation / API:** `BRepAlgoAPI_Common(solid, plane face)` on a solid placed by `BRepBuilderAPI_Transform(shape, trsf, True)`, `trsf.SetRotation(gp_Quaternion(0, 1, ε, ε))` normalised (a half turn about y, its other components ε of 1e-300 to 1e-200), as `kernel/sections.py` `slice_regions` slices a member.
- **Class:** wrong geometry (silent).
- **Symptom:** the section of a 20 x 10 x 10 box with a Ø2 hole through it, cut at mid-height, is one face with one wire, 200mm², the hole lost; with ε 0, 1e-100 or 1e-20 it has its two wires and 196.8584mm². The moved solid itself is valid, 7 faces and its 1968.584mm³ either way.
- **Trigger:** found by R2 fix H1's fuzz-profile run of `tests/structure/test_fuzz_members.py::test_a_necked_or_small_bored_faces_core_is_the_true_core`: a dumbbell with an r1 hole, prism turned by the drawn quaternion (0, 1, 2.0244e-215, 2.0244e-215), sliced: the section read no hole and its core 96.0 where the true core is 83.43. The same at 33cb621a (before H1), so not H1's; Hypothesis had not drawn it before.
- **Cause:** unknown (denormal-scale entries in the rotation; the boolean's classification of the hole's cylinder against the plane goes wrong).
- **aicad's handling:** none: no build is known to make such a rotation (aicad's placements turn by angles, whose sines are 0 or far above 1e-200). The fuzz property draws its quaternion components rounded to 1e-9 (R2 fix H1), so it tests sections, not this. Open.
- **Status:** open (unreached).
- **Found:** R2 fix H1 (2026-10-15).
- **Upstream:** candidate for upstream report (a box with a hole and one rotation, pure OCP).
- **Repro test:** `tests/occt/test_occt_063.py`: at ε 2.0244e-215 and 1e-300 the section has one wire and 200mm²; at ε 0 and 1e-100 two wires and 196.8584mm².

### OCCT-064: OCP's exception classes derive straight from `Exception`, so `except Standard_Failure` misses most of them

- **Operation / API:** every OCP exception class (`Standard_ConstructionError`, `Standard_DomainError`, `Standard_RangeError`, `StdFail_NotDone`, ...), caught at aicad's kernel sites.
- **Class:** misleading error (wrong type caught).
- **Symptom:** on Linux x86_64 with OCP 8.0.1 each class's MRO is (itself, `Exception`, `BaseException`, `object`), so `gp_Dir(0, 0, 0)` raises a `Standard_ConstructionError` that `except Standard_Failure` does not catch; on macOS they arrive as `Standard_Failure`. A kernel failure a site meant to turn into an aicad error escapes as a raw OCP exception.
- **Trigger:** found by the controller while planning F1.
- **aicad's handling:** `kernel/occt_errors.py`: `OCCT_ERRORS`, every exception class the OCP modules define, built once by introspection, used at every `except` site (`belts`, `cards`, `export`, `measure_expr`, `cables`). `tests/test_occt_errors.py` fails naming any class the tuple misses and any `except Standard_Failure` under `src/aicad`.
- **Status:** handled.
- **Found:** F1 Task 1 (2026-10-23).
- **Upstream:** no (it is OCP's binding, not OCCT's C++).
- **Repro test:** `tests/occt/test_occt_064.py`: on Linux, `gp_Dir(0, 0, 0)` raises `Standard_ConstructionError`, which is not a `Standard_Failure`; nor are `Standard_DomainError`, `Standard_RangeError` or `StdFail_NotDone`.

### OCCT-082: a boolean in its default (destructive) mode adds pcurves to its arguments' edges

- **Operation / API:** `BRepAlgoAPI_Common` (and every `BRepAlgoAPI_BooleanOperation` and `BOPAlgo_PaveFiller`) with `SetNonDestructive(False)`, the default, as aicad called them everywhere before M6c Task 3b (`kernel/measure.py` `_common`, `_overlap`; `kernel/states.py` `_overlap`; `kernel/ops.py` `_cut`; the lints).
- **Class:** misleading behaviour (a read changes what it reads); the geometry stays right.
- **Symptom:** the boolean stores in each argument's edges the pcurves it computed of them on the other argument's faces (each at that face's location), so the arguments' BRep changes: an M5 cap screw whose head sits on a washer, after their `Common` (no overlap: they touch), has 14 2D curves for 13 and different bytes. Nothing else of the argument moves: its vertices, tolerances, 3D curves, surfaces and pcurves on its own faces read the same. With `SetNonDestructive(True)` the arguments are left as they were and the result is the same. On `tests/fixtures/machine_scale` the build's `no_interference` and `fits` checks change the screws' and washers' shapes this way, whether or not they share one `TShape`.
- **Trigger:** M6c Task 3b (instancing in the build): a part pattern's instances share one `TShape`, so whatever a boolean adds to one instance's edges every instance holds; a test that compared each shared shape's BRep before and after the checks found it.
- **Cause:** documented OCCT behaviour (the Boolean Operations user guide's "safe input shapes" mode is off by default); the pcurves are those of the argument's edges on the faces it meets, keyed by surface and location, so each is the one a later boolean of the same pair at the same relative placement would compute.
- **aicad's handling:** every boolean aicad runs is made in `kernel/nondestructive.py`, on copies of its arguments' topology (not in OCCT's non-destructive mode, which can miss a cut: OCCT-900), and raises `BooleanFailed` when OCCT did not finish it, so a failed one is never read as an empty result (#156, #204); `tests/architecture/test_booleans.py` holds the rest of `src/` to it. Features cut and fuse through it too. Until 0.1.1 only the booleans that read built bodies were, and some checks still called OCCT's own. Before that, a shared shape gathered the pcurves of every instance's contacts (the scale fixture's shared screw: 120 locations in its BRep). `tests/test_build_instancing.py` `test_nothing_changes_a_shared_shape_in_place` asserts that each shared shape's BRep is unchanged after the checks, renders, a section and the exports.
- **Status:** handled.
- **Found:** M6c Task 3b (2026-10-25).
- **Upstream:** no (documented behaviour).
- **Repro test:** `tests/occt/test_occt_082.py`: the screw and washer, moved 90mm along x: a default `Common` adds one 2D curve to the screw (13 to 14) and changes its bytes, overlap 0; a non-destructive one leaves its bytes as they were, overlap 0.

### OCCT-150: the default-accuracy volume of a solid revolved from a thin band between interpolated B-splines reads negative

- **Operation / API:** `BRepGProp::VolumeProperties(shape, props)` (no eps: OCCT's default Gauss integration), as `kernel/ops.py` `volume` reads it, on a `BRepPrimAPI_MakeRevol` of a face bounded by two `GeomAPI_Interpolate` splines and two segments.
- **Class:** precision (detected: the solid is valid, and the eps form reads it right).
- **Symptom:** a tire's body ply in section (a 1mm band along a 45-point line from one turn-up end, round under the bead, up the sidewall, over the crown and down to the other, r 204 to 316mm) revolved 360deg reads -3.2e5mm3 where it is 7.35e5mm3 (`VolumeProperties(shape, props, 1e-6)`, and its area times its centroid's circumference). The same band densified (185 and 369 points, as `Layup` draws it) reads -1.1e5 and -5.7e4: never right. Without the turn-ups (down to the bead only) it reads 5% high; the crown's run alone reads right.
- **Trigger:** the tire example (`examples/tire`), its ply's `Revolve(layup().band("ply"))`: refused as "not a valid solid" by `shape_or_raise`'s `volume(shape) <= 0` test.
- **Cause:** unknown: the default integration's fixed number of Gauss points per span is too few for a face whose spline has many spans folding back on itself (the turn-ups); the error grows with the line's bends, not its length.
- **aicad's handling:** `faces.signed_volume` reads the default volume and, where it reads none or less, rereads it exactly (`exact_volume`); `shape_or_raise` and `faces.sound_solid`, which every built solid is accepted by, refuse only a solid that is inside out by that reading. Every other reading of such a solid's volume (`mass()`, the boolean guards') is already exact.
- **Status:** handled.
- **Found:** tire example, 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_150.py`: the ply band revolved: valid, 7.3e5 to 7.4e5mm3 at eps 1e-6 and negative at the default; down to the bead, more than 1% high; the crown alone, within 1e-4.

### OCCT-151: `BRepAlgoAPI_Common` of a revolved many-point spline body with a prism whose section has arcs returns nothing

- **Operation / API:** `BRepAlgoAPI_Common` (and `Cut`, as the extrude cut's `ops.extrude_cut` runs it) of a `BRepPrimAPI_MakeRevol` of a face whose outer edge is one `GeomAPI_Interpolate` spline through 18 points, with a `BRepPrimAPI_MakePrism` of a section of lines and `GC_MakeArcOfCircle` arcs.
- **Class:** wrong geometry (detected: OCCT returns an empty result with no error; aicad's cut guard reads it as `no-effect`).
- **Symptom:** a tire's casing in section (the crown's 700mm arc from r 316 at z 0 to z 78 and down the shoulder to r 280 at z 102, sampled at 18 points and interpolated, closed by lines to r 250) revolved, and a shoulder slot (a section at z 115 from r 304.7 to 319, 4mm wide at its floor and 9mm at its top, extruded 55mm down -z): their common is 1060mm3 with sharp floor corners, 0 with the corners rounded by two three-point arcs. The same rounded slot meets the contour drawn as one arc of a circle, or as a three-point spline, at 833mm3.
- **Trigger:** the tire example's first casing, its outer contour a `spline_through` the crown's and shoulder's points: every filleted tread slot was a `no-effect` cut.
- **Cause:** unknown: the intersection of the arcs' cylindrical faces with the many-knot surface of revolution is lost (no section edges), so the classifier puts the whole prism outside.
- **aicad's handling:** none in the kernel (the cut's guard reads the missing overlap as `no-effect`, a refusal naming the feature, not a silent miss). The tire example works around it: its casing's outer contour is drawn as tangent arcs (`examples/tire/parts/tire.py`, `Casing.build`), as a tire's mould contour is specified anyway.
- **Status:** worked around (in the example).
- **Found:** tire example, 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_151.py`: the spline body against the sharp slot 1000 to 1100mm3, against the rounded slot 0; the arc and three-point spline bodies against the rounded slot 800 to 870mm3.

### OCCT-162: Booleans misread a simple-offset hollow: a cut leaves material past the cutting plane

- **Operation / API:** `BRepAlgoAPI_Cut` and `BRepAlgoAPI_Common` (and `BRepAlgoAPI_Splitter`) with a solid from `MakeThickSolidBySimple`, at `ops._trim_to_openings`.
- **Class:** wrong geometry (silent).
- **Symptom:** OCCT-160's loft with its first section leaning 10deg back, the cap edges filleted 6mm, shelled 2mm by the simple offset: its leaning nose's inner face reaches 0.347mm under the floor, a valid solid whose points there classify IN. Cut by a box under the floor, it loses 0.4mm3 and still reaches 0.347mm under (fuzzy values 1e-6 to 1e-3 and `ShapeFix_Shape` too); its common with the box over the floor is the whole solid loft's 163421mm3 for a 23117mm3 hollow; the splitter by the floor's plane makes a 163421mm3 piece and a negative one. Without the fillet the cut adds volume. The mouse's own shell, its nose leaning 8deg with a 6mm round, is cut back to its floor.
- **Trigger:** `tests/kernel/test_shell_smooth.py`'s leaning dome (`Leaning`), 2026-10-26.
- **Cause:** unknown; the solid builder seems to classify the hollow's faces as the outer loft's.
- **aicad's handling:** `_trim_to_openings` measures how far the cut result still reaches past each opening's plane (`_beyond`, read at its vertices and 9 x 9 samples of each face); over 1e-3mm it keeps the shell untrimmed and the `shell-smooth-offset` note says how far its rim reaches past the plane, where, and why.
- **Status:** handled (detected and reported, not mended).
- **Found:** freeform mouse, 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_162.py`: the hollow is valid, reaches 2 sin 10deg under the floor and holds (1.5, 0, -0.1); cut by the box under the floor it still reaches under -0.3; its common with the box over the floor is more than 5x the hollow's volume.

### OCCT-190: `BRepExtrema_ShapeProximity::IsDone()` is false when the shapes are apart

- **Operation / API:** `BRepExtrema_ShapeProximity(shape1, shape2, tolerance)`, `Perform()`, `IsDone()`, `OverlapSubShapes1/2()`: tried as the thin-wall lint's prefilter (`kernel/cnc_brep.py` `thin_walls`), not kept.
- **Class:** misleading error.
- **Symptom:** two meshed 10mm boxes 5mm apart: at tolerances 0.1, 1 and 4mm `IsDone()` is false and both overlap lists are empty; at 6mm it is true and the lists hold 5 and 6 faces. "Not done" means "no overlap", not "could not tell". The prefilter's first draft read false as "near" and kept 1666 of the reducer's G2 wheel's 2487 tooth-face pairs (67 of them within the 0.8mm line), so the lint stayed slow.
- **Trigger:** `tests/occt/test_occt_190.py`; found on `examples/reducer`'s 67-tooth helical wheel, 2026-10-27.
- **Cause:** unknown (not read in OCCT's source); the overlap tool seems to set its done flag only when it finds an overlap.
- **aicad's handling:** none needed: `_near` reads a lower bound from samples of each freeform face (`_sampled`: the nearest samples less both faces' sample radii), not ShapeProximity. A caller that does use ShapeProximity should read the overlap lists and ignore `IsDone()`.
- **Status:** handled (avoided).
- **Found:** the helical reducer (generality test), 2026-10-27.
- **Upstream:** candidate (a minimal repro exists); it may be intended.
- **Repro test:** `tests/occt/test_occt_190.py`: the boxes are 5mm apart; under the gap, not done with empty lists; over it, done with 5 and 6 faces.

### OCCT-471: `BRepClass3d_SolidClassifier` is slow on a B-spline skin, against counting a line's crossings

- **Operation / API:** `BRepClass3d_SolidClassifier(shape, point, tol)`.
- **Class:** performance.
- **Symptom:** on a smooth skin (`ThruSections` through 24 periodic B-spline rings) slit by a 1mm box cut, 7 to 10ms a point, about 60 times one line's intersection with every face (`IntCurvesFace_ShapeIntersector`, loaded once). On the freeform mouse's hollow network shell, slit by its cable port, 30 to 270ms a point: the mould lints and the port lint read thousands of points (the port lint 180s, a lettered tire's mould lints 107s).
- **Trigger:** the freeform mouse remodelled on `Skin.network`, and the tire's wrapped sidewall lettering, 2026-10-28.
- **Cause:** the classifier's own ray choice and its face-by-face classification of each crossing; documented as costly.
- **aicad's handling:** `kernel/faces.py` `ray_inside` counts crossings on three rays (`Rays`, loaded once per shape) and returns `None` when they disagree or graze; only then do `kernel/lint.py` `_Classifier` and `kernel/cnc_brep.py` `Body.inside` ask the classifier. The port lint 180s to 3.8s; the tire's mould lints 107s to 32s.
- **Status:** handled (avoided).
- **Found:** freeform round two, 2026-10-28.
- **Upstream:** not a defect.
- **Repro test:** `tests/occt/test_occt_471.py`: ten points inside the slit skin classify at over 10 times a line's cost.

### OCCT-472: `IntCurvesFace_ShapeIntersector.Perform` raises `Standard_NullObject` for some lines through a trimmed B-spline face

- **Operation / API:** `IntCurvesFace_ShapeIntersector.Load(face, tol)`, `Perform(line, ...)`; `IntCurvesFace_Intersector` alike.
- **Class:** misleading error.
- **Symptom:** the freeform mouse's inner wall, a 35 x 28 pole B-spline face trimmed by the booleans that open the shell and set its posts in (an outer wire of 24 edges, one degenerate at the tip, two post holes): a vertical line at (8.4139, 0.95415) raises `Standard_NullObject`, and about 2 in 3000 random vertical lines over it. The face rebuilt on its outer wire alone raises too; the untrimmed surface's face reads the line, and `BRepIntCurveSurface_Inter` on the trimmed face does not raise. A pure-OCP skin of the same kind, slit and to a tip, did not reproduce it (3362 lines).
- **Trigger:** the mouse's port lint (`cnc_brep.Body.first`) and the ray parity of OCCT-471, 2026-10-28.
- **Cause:** unknown (the face's 2D classification of the crossing, on one of its trimming pcurves).
- **aicad's handling:** `kernel/faces.py` `Rays` catches it and reads that line face by face with `BRepIntCurveSurface_Inter`.
- **Status:** handled.
- **Found:** freeform round two, 2026-10-28.
- **Upstream:** candidate (the face is saved; not yet minimal).
- **Repro test:** `tests/occt/test_occt_472.py` (the face in `tests/occt/data/occt_472_face.brep.gz`): the line raises `Standard_NullObject`; the untrimmed face crosses it once and `BRepIntCurveSurface_Inter` does not raise.

## H. Curves

### OCCT-040: `GeomAPI_Interpolate::Load(..., Scale=True)` rescales unit end tangents unevenly

- **Operation / API:** `GeomAPI_Interpolate::Load(InitialTangent, FinalTangent, Scale)` and `Load(Tangents, TangentFlags, Scale)`, through `Sketch.path(...).spline_through(..., start_tangent=, end_tangent=)`.
- **Class:** wrong geometry (silent).
- **Symptom:** with `Scale=True`, unit end tangents come out with very different magnitudes on a symmetric input: through 17 points of a quarter circle (radius 20mm, `start_tangent=(0, 1)`, `end_tangent=(-1, 0)`), the curve's first derivative is 1.004 at the start and 2.41 at the end. The over-long end tangent bulges the curve 0.026mm off the circle; the extruded quarter disc loses 1.5mm³ of 3141.6mm³. Both forms of `Load` behave the same. With no tangents the error is 7.4e-5mm.
- **Trigger:** `tests/kernel/test_sketch_spline.py::test_the_spline_follows_its_circle` and `test_the_volume_is_the_quarter_discs` fail with `True` passed to `Load` (the G1 plan's first draft). Probe (G1 Task 1, not kept): the points above, default chord-length parameters, `Load(gp_Vec(0, 1, 0), gp_Vec(-1, 0, 0), True)`, then `curve.DN(first, 1)` and `curve.DN(last, 1)`.
- **Cause:** unknown; `Scale=True` is meant to scale the tangents to the parametrisation, and the result is not symmetric under reversal.
- **aicad's handling:** `kernel/sketch.py` `_spline_edge` passes unit tangents with `Scale=False`. The parameters are chord lengths, close to arc length, so a unit tangent is already the right magnitude: the quarter circle is then within 1.1e-5mm of the circle, and the volume within 1e-5 relative.
- **Status:** handled.
- **Found:** G1 Task 1 (`g1-task-1-report.md`).
- **Upstream:** candidate for upstream report (minimal repro above).
- **Repro test:** `tests/occt/test_occt_040.py`: 17 points of an r20 quarter circle with unit end tangents, `Load(..., Scale=True)` in both forms: end derivatives 1.004 and 2.41 and the curve 0.026mm off the circle; `Scale=False` stays within 1e-4.

### OCCT-047: `GC_MakeArcOfCircle` raises a bare `Standard_Failure` for an arc whose three points lie within `Precision::Confusion`

- **Operation / API:** `GC_MakeArcOfCircle(p0, pm, p1).Value()` (three points on the arc), building the spine of a `mech.Belt`'s band before `BRepOffsetAPI_MakePipeShell` sweeps its section along it (`kits/mech/kernel/belts.py` `band_shape`).
- **Class:** misleading error (a stray `Standard_Failure` "GC_MakeArcOfCircle::Value() - no result" in place of `bad-belt`).
- **Symptom:** a belt whose smooth back idler barely touches the run: a Ø13 F695 idler under the bottom run of a two-20T loop 300mm long, pressed 1e-6mm or 1e-7mm into it, wraps 7.6e-7deg (1.3e-8 rad, about 9e-8mm of arc). The band's first draft skipped an arc under 1e-9 rad and a span under 1e-6mm, so this arc was kept, its three points under 1e-7mm apart, and the build failed with the bare OCCT exception. Pressed 1mm, 1e-4mm, 1e-8mm or 0mm it swept (the last two give arcs under 1e-9 rad, skipped). A skipped span or arc of nonzero length also left the next edge starting up to that length from the last one's end.
- **Trigger:** `tests/mech/test_belt.py::test_a_back_idler_that_barely_touches_the_run_still_sweeps_the_band` (fails without the guard at 1e-6 and 1e-7mm).
- **Cause:** documented: a circle through three points within the confusion tolerance has no result, and `Value()` of a failed `GC_` maker raises `StdFail_NotDone`.
- **aicad's handling:** `kits/mech/kernel/belts.py` `_spine` leaves out every span and arc shorter than `PIECE_TOL` (1e-4mm) and starts the next piece where the last kept one ends (a closed loop's last piece ends where its first starts), so the wire stays joined and no arc reaches the maker with its points that close; `band_shape` turns any `Standard_Failure` from the sweep into `bad-belt` naming the belt.
- **Status:** handled.
- **Found:** G2b Task 5 (2026-10-10), probing the band on near-degenerate layouts.
- **Upstream:** not a defect (documented); note only.
- **Repro test:** `tests/occt/test_occt_047.py`: `GC_MakeArcOfCircle` on the belt's three wrap points (4.6e-8mm apart) is not done and `Value()` raises "no result"; the same wrap 100 times longer is done.
- **Linux x86_64 (OCP 8.0.1):** `Value()` raises `StdFail_NotDone` ("GC_MakeArcOfCircle::Value() - no result"), the documented class, where macOS arrives as `Standard_Failure`. In OCP 8.0.1 on Linux every OCCT exception class derives straight from `Exception`, none from `Standard_Failure` (`issubclass(Standard_DomainError, Standard_Failure)` is False), so `except Standard_Failure` does not catch it there. `belts.py` `band_shape`'s `except Standard_Failure` would therefore not turn a `StdFail_NotDone` into `bad-belt` on Linux (`_spine`'s `PIECE_TOL` keeps such an arc from the maker, so it is not reached). `test_occt_047.py` keys the class on `sys.platform`.

### OCCT-473: `BRepFill.Face_s` between an edge and one on its `Geom_OffsetCurve` converts the offset loosely

- **Operation / API:** `BRepFill.Face_s(edge, offset_edge)`, the second edge on a `Geom_OffsetCurve` of a B-spline.
- **Class:** wrong geometry (silent).
- **Symptom:** an open interpolated spline with a tight nose (radius 0.31mm), its copy 20mm up offset 0.70mm outward (a 2deg draft): the ruled face misses the offset curve by up to 0.067mm at the nose (0.19deg of draft). On the freeform mouse's base the nose read 0.1deg off its draft.
- **Trigger:** `Draft` on curved faces (`kernel/ruled_draft.py`), the mouse's base, 2026-10-28.
- **Cause:** the ruled surface converts the offset curve to a B-spline at a loose tolerance of its own.
- **aicad's handling:** `kernel/ruled_draft.py` `offset_edge` fits the offset first (`GeomConvert_ApproxCurve`, 1e-7mm, C1, up to 400 spans, degree 9) and rules to the fit; a tapered Extrude's ruled sides (`kernel/sweeps.py` `_ruled_draft`) do the same (GitHub #257: a tapered `Sketch.fourier`, ruled to OCCT's conversion, did not close by 0.2mm). C1, as an offset is at its curve's knots: a C2 fit takes hundreds of spans or misses. A line's and an arc's offset is a line and an arc, ruled to a plane and a cone (`ruled_face`): as B-splines the drill's G2 rim round met itself at 172deg on them.
- **Status:** handled.
- **Found:** freeform round two, 2026-10-28.
- **Upstream:** candidate (minimal repro).
- **Repro test:** `tests/occt/test_occt_473.py`: unfitted, the offset is over 0.03mm off the ruled face; fitted, under 1e-4mm.

## I. 2D offsets

### OCCT-048: `BRepOffsetAPI_MakeOffset` is not done on a planar face whose hole is concentric with its outline

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, join).Perform(-t)` on a slice's planar face, offsetting it inward by the walls' thickness to find the infill core under them (`kernel/sections.py`, E1 Task 2's walls-and-infill section).
- **Class:** wrong geometry (silent) before the guard: `IsDone()` is False, and the caller fell back to an equivalent rectangle's core, which means nothing for a hollow section.
- **Symptom:** a round tube's slice (Ø20 outside, Ø16 bore) is not offset for any t (0.2 to 1.2mm) with either `GeomAbs_Intersection` or `GeomAbs_Arc`; nor, by the Task 2 review, is a hand-built annulus. A 20 x 20 x 1 square tube's slice (an 18mm square hole) is not offset with `GeomAbs_Intersection` at any t (0.2 to 1.2mm), though `GeomAbs_Arc` offsets it. A Ø20 rod with a Ø6 hole 5mm off its centre, and a 20mm square round an 18mm bore, offset with both joins. Each loop alone (the outline as a face, each hole as a face) offsets. Before the guard the round tube's `area_eff` came out 62.7mm² at walls 0.8, φ 0.3 (true 97.3, −36%) and 75.7 at walls 1.2 (true 113.1: the walls fill its 2mm wall), from the equivalent rectangle's core.
- **Trigger:** `tests/structure/test_slicing.py::test_occt048_offset_refuses_a_face_whose_hole_is_concentric` (the refusals, and the eccentric hole that offsets); the guards: `::test_a_round_tubes_core_is_an_annulus`, `::test_a_holed_face_the_offset_refuses_takes_its_loops_core`.
- **Cause:** unknown (an outline and a hole the same shape about one centre; the offset algorithm's loop handling not investigated).
- **aicad's handling:** `kernel/sections.py` `region`: a round's core is computed exactly (`_annulus_core`: between D − 2t and d + 2t, none when D − d ≤ 4t), never offset. Any other holed face (E1 Fix A for a refused whole offset; since R2 fix C2 every one) takes `_loops_core`: its outline offset in by t, less each hole offset out by t (`BRepAlgoAPI_Cut`), never the whole face's offset (OCCT-057 to OCCT-059). Since R2 fix C3 a round loop is offset exactly (`_disc`, OCCT-060), any other only short of its necks and at its exact offset area (OCCT-061), since R2 fix H1 none with an edge other than a line or a circle (OCCT-062), and a holed face its loops do not read is eroded by booleans (`_eroded`: the face less each edge's strip and each reflex corner's mitre); each reading's pieces are checked (`_core_ok`). The equivalent rectangle (`_rect_core`), which means nothing for a hollow section and was left for a hole-free face OCCT would not offset, is gone (C3); a face no reading takes is refused (`feature-failed`, naming the part, its line, the section and the fix, the profile's `[fdm] infill = 1`). The `Section.core` field says which was used ("offset", "loops", "annulus", "erosion").
- **Status:** handled.
- **Found:** E1 Task 2 review (2026-10-11), fixed in E1 Fix A.
- **Upstream:** candidate for upstream report (a two-circle annulus face is a minimal repro).
- **Repro test:** `tests/occt/test_occt_048.py`: `MakeOffset(...).Perform(-t)`, t = 0.2, 0.5, 1, is not done on an r10 face with a concentric r8 hole (both joins) nor on a 20mm square with a concentric 18mm square hole (`GeomAbs_Intersection`); an eccentric hole, each loop alone, and the square ring with `GeomAbs_Arc` offset.
- **Widened (R2 feasibility study, 2026-10-13; corrected in R2 fix C):** with `GeomAbs_Intersection` it is not done on a face with an all-line outline **and** an all-line hole, centred or not: a 4 x 4 hole at (12, 8) and a 16 x 10 at (8, 3) in a 40 x 30 rectangle, a triangular, hexagonal, L-shaped or 0.5mm-square hole, triangle and hexagon outlines with a square hole. A hole with an arc edge offsets; `GeomAbs_Arc` offsets all of these. An outline with an arc is different: a disc with an all-line 4 x 4 hole *is* done, with OCCT-053's wrong loop. The repro test covers the rectangle with a centred and an off-centre 4 x 4 hole (`test_an_all_line_face_with_an_all_line_hole_is_not_offset_with_intersection_joins`). It also depends on orientation (aicad-level): a FORWARD annulus floor is refused, a REVERSED counterbore floor offsets. aicad's handling is unchanged (`_loops_core`); R2's lints never offset (`docs/sources/research_notes/Router stiffness and machining rules/r2_feasibility/probes/pocket_width/repro_makeoffset_refusals.py`, cases D, G1–G3).

### OCCT-053: `BRepOffsetAPI_MakeOffset` returns a silently wrong loop

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a holed planar face (`kernel/sections.py` `_core`, a printed member's core under its walls).
- **Class:** wrong geometry (silent).
- **Symptom:** (each of these wrong loops crosses itself: its face fails `BRepCheck_Analyzer`; other wrong offsets do not, OCCT-057) a disc r20 with a 4 x 4 square hole at (3, 2), t 0.5: done, ONE wire (an arc of the outline and five lines cutting across to the hole) of area 391.79mm², where the core is the r19.5 disc (1194.59) less the grown 5 x 5 hole (25): about 1169.6. A disc r20 with an r10 hole 5mm off centre past the pinch (t over 2.5): `GeomAbs_Arc` is done with no wires; `GeomAbs_Intersection` gives one loop whose area grows with t (376, 879, 959 at t 2.6, 4, 7) where the true crescents are 453.5, 255.9 and 12.6. Before the guard `_core` took case one's loop: `core = "offset"` and an effective area 2.29x too stiff.
- **Trigger:** the R2 feasibility study's `pw/repro_makeoffset_refusals.py` (cases F, H) and `pwc/check_makeoffset.py`; the guard's test `tests/structure/test_plate_band.py::test_a_wrong_offset_loop_is_refused_and_the_core_read_loop_by_loop`.
- **Cause:** unknown.
- **aicad's handling:** `kernel/sections.py` `region` never offsets a holed face whole (R2 fix C2: OCCT-059 segfaults on one): it reads it loop by loop (`_loops_core`) and, where a loop will not offset short of its necks at its exact offset area, erodes the face by booleans (`_eroded`, R2 fix C3), every reading's pieces checked (`_core_ok`: each valid, none nearer than t to a loop of the face, their area between the least core the walls can leave and the face's own). `_core`, the whole-face offset, reads hole-free faces only (since R2 fix H1, the final review's m12/m24, it refuses to be asked of a holed face: its holed-face guards, `_pinched` and "done, no wires" on a holed face, were unreachable from `region` since C3, and are gone); it takes OCCT's loops only with every loop's face valid (this entry's wrong loops cross themselves), no two loops touching or crossing (`_loops_apart`, OCCT-057), no neck (`_necked`, C3), their pieces passing `_core_ok` (R2 fix H1, m25: every reading checked), and their net area within `EXACT`, 1e-3 of the face's area, of the exact mitred offset area (`_offset_area`: A − t·P + t²·C, C each corner's tan(φ/2) plus half each curved edge's turning; exact for a polygon's and a round's offset while nothing collapses). Batch C's band (0.03·t·P + t² about it, R2 fix C) and Task 5's (0.2·t·P + 8t² about A − t·P, kept for a hole-free face until C3) are gone. History: Task 5's band passed case two's wrong loops at t 2.6 and 3 (17% and 27% under the true core) and, past A − t·P's zero, an r2.5 hole 2.5mm off centre in an r10 disc at t 4.375 (OCCT's 181mm² for 10.6); R2 fix C refused invalid loop faces (some read close to A − t·P, so no band could: an r6 hole 2.7mm off centre in an r10 disc at t 0.97, OCCT's 104.98mm² for the exact 109.61); the C re-review found that "every wrong loop crosses itself" was false (OCCT-057, OCCT-058); the C2 re-review found that the loop-by-loop reading, which C2 called never wrong, was wrong past an outline's own neck (OCCT-061: 38 of 2,511 loop readings, −37% to +39% at walls ≤ 2.4) and segfaulted on every round hole of r ≤ 1 (OCCT-060), so neither reading is trusted unchecked. Pinned by `tests/structure/test_plate_band.py::test_occt_053s_second_case_is_refused_past_the_pinch` and the fuzz properties `test_a_wrong_offset_past_an_eccentric_holes_pinch_is_refused`, `test_a_disc_with_a_small_square_hole_never_takes_a_wrong_loop` and `test_a_necked_or_small_bored_faces_core_is_the_true_core` (`tests/structure/test_fuzz_members.py`).
- **Status:** handled.
- **Found:** R2 feasibility study (2026-10-13), guarded in R2 Task 5.
- **Upstream:** candidate for upstream report (a disc with one small square hole is a minimal repro).
- **Repro test:** `tests/occt/test_occt_053.py`: case one's single wire of about 391.8mm² (truth about 1169.6); case two's single wire past the pinch, 376.31mm² at t 2.6 and a face of -282.94mm² at t 3 (true crescents 453.5 and 389.6), added in R2 fix C; each wrong loop's face invalid.

### OCCT-054: `BRepOffsetAPI_MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way

- **Operation / API:** `BRepOffsetAPI_MakeOffset(TopoDS.Face(face.Reversed()), join).Perform(-t)`.
- **Class:** wrong geometry (silent).
- **Symptom:** OCCT-048's r10/r8 annulus, reversed, gives loops r9.5 and r7.5 at t 0.5; the hole should grow to r8.5. A 20mm square with a concentric r8 hole is right as built (r8.5) and wrong reversed (r7.5), with both joins. So a "retry reversed" turns OCCT-048's refusal into silently wrong geometry.
- **Trigger:** the R2 feasibility study's `pwc/repro_reversed_offset_wrong.py`.
- **Cause:** unknown (the hole's orientation is not re-read on a reversed face).
- **aicad's handling:** none needed: aicad never retries an offset on a reversed face (`kernel/sections.py`'s docstring says why); a loop's offset off its exact offset area is refused and the face eroded by booleans (`_eroded`, R2 fix C3).
- **Status:** handled (avoided).
- **Found:** R2 feasibility study (2026-10-13).
- **Upstream:** candidate for upstream report.
- **Repro test:** `tests/occt/test_occt_054.py`: the square with an r8 hole, reversed, offsets its hole to r7.5.

### OCCT-055: `BRepOffsetAPI_MakeOffset`'s collapse is ambiguous

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, join).Perform(-t)` past a face's inscribed radius.
- **Class:** misleading error.
- **Symptom:** a single-edge disc r10 offset past its radius (t 10.5) is not done; a 30 x 16 rectangle past its inscribed radius 8 (t 8.001), or a disc of 2 to 4 arcs, is done with no wires. The same geometric fact (the walls fill the face) reads two ways.
- **Trigger:** the R2 feasibility study's `pw/repro_makeoffset_refusals.py` (cases A, E) and `pw/probe_makeoffset_overshrink.py`.
- **Cause:** unknown.
- **aicad's handling:** `kernel/sections.py` `_core`: on a hole-free face, done with no wires is an empty core ([]) where the exact offset area is none (it is taken only at that area, R2 fix C3); not done goes to `_eroded` (R2 fix C3; before, to `_rect_core`, the equivalent rectangle), which reads the walls filling it as empty too. Both readings end empty. A holed face is read loop by loop (R2 fix C2): a round outline past its radius is an empty core exactly (`_disc` is never asked, R2 fix C3); "done, no wires" on a whole holed face is never asked for, since past a pinch it can leave material (OCCT-058).
- **Status:** handled.
- **Found:** R2 feasibility study (2026-10-13).
- **Upstream:** worth noting (the two answers should be one).
- **Repro test:** `tests/occt/test_occt_055.py`: the disc past its radius not done, the rectangle past its inscribed radius done with no wires.

### OCCT-056: `BRepOffsetAPI_MakeOffset` ignores a REVERSED single-circle wire in a FORWARD face

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, join).Perform(+t)` on a face `BRepBuilderAPI_MakeFace` built from one circle wire (`kernel/sections.py` `_loop_offset`, a slice's hole loop grown by the walls in `_loops_core`).
- **Class:** wrong geometry (silent).
- **Symptom:** a clockwise r9 circle wire laid on the +z plane, `MakeFace(gp_Pln(), wire, True)` (OCCT's documented call), gives a valid FORWARD face holding the wire REVERSED (the loop runs counter-clockwise round it; its area +254.47mm², its centre classified IN). `Perform(+1)` shrinks it to r8 (201.06mm²) with `GeomAbs_Intersection` and `GeomAbs_Arc`, where r10 (314.16) is right. The same circle drawn counter-clockwise, or laid on its own plane (`MakeFace(wire, True)`), and a clockwise 10mm square on +z all offset correctly. `MakeFace(wire, True)` on a slice's bore loop does the same: a 20mm square tube's Ø18 bore grew to Ø15.6 at t 1.2, a core of 118.6mm² where the corners left are 21.5.
- **Trigger:** `.superpowers/sdd/probes/crr/occt_revwire.py` and `holedir3.py` (the C re-review); the guard's test `tests/structure/test_plate_band.py::test_a_slices_hole_loop_grows_in_the_loops_core` (found as `tests/structure/test_slicing.py::test_walls_and_infill_reduce_the_section`).
- **Cause:** unknown (the offset reads the circle's own sense, not its orientation in the face; OCCT-054's family, a reversed face, here a reversed wire in a FORWARD face).
- **aicad's handling:** since R2 fix C3 a round loop is never offset by OpenCascade: `kernel/sections.py` `_loops_core` grows or shrinks a circle exactly (`_disc`: the circle r ± t). Any other loop's offset is taken only at its exact offset area (`_loop_area`, read from the loop's own turning whichever way it runs), so one OCCT offsets the wrong way is refused and the face eroded by booleans (`_eroded`). R2 fix C instead checked each loop's offset by the sign of its area change and laid a wrong-way loop again on its plane turned over, which OpenCascade segfaults on for a circle of r ≤ 1 (OCCT-060) and mitres past a neck into one self-crossing loop (OCCT-061); C3 removed the retry. R2 fix C called this aicad's misuse of `MakeFace`; the C re-review showed it is OpenCascade's (R2 fix C2: the docstrings corrected).
- **Status:** handled.
- **Found:** R2 fix C (2026-10-14), attributed in the C re-review; catalogued in R2 fix C2.
- **Upstream:** candidate for upstream report (one circle, pure OCP).
- **Repro test:** `tests/occt/test_occt_056.py`: the clockwise circle's FORWARD face with its REVERSED wire, valid, of 254.47mm², grows by +1 to 201.06 with either join; the counter-clockwise circle, the circle on its own plane and the clockwise square grow correctly.

### OCCT-057: `BRepOffsetAPI_MakeOffset` past a pinch returns valid loops that are not the face's core

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a holed planar face where a hole's grown loop reaches the outline's shrunk one (`kernel/sections.py` `_core`).
- **Class:** wrong geometry (silent): each loop's face is valid under `BRepCheck_Analyzer`, unlike OCCT-053's.
- **Symptom:** (a) a disc r20 with an obround slot hole 12 long, r5.1, centred at (-0.5, -5.2), t 3.5: ONE loop of 438.75mm² where the core (the r16.5 disc less the slot grown to r8.6, by booleans) is 418.69: +4.8%, too stiff; within batch C's band (0.03·t·P + t²), so `_core` took it. (b) a disc r20 with round holes r5 at (0, -13.5) and r2 at (13.5, 2.5), t 2: three valid loops, 1017.88, 50.27 and 153.94mm², the big hole's grown loop crossing the outline's (131.77 of its 153.94 inside it); their net, 813.67, is exactly the mitred offset formula's, where the core is 835.84: -2.7%. The C re-review's own cases (a slot at (-0.502, -5.197) r5.110, t 3.485: 438.37 for 420.48; holes r5.43 and r1.73, t 2.09: 784.22 for 814.90) and, in the realistic-wall probe (t 0.4 to 2.4, holes placed to pinch), 16 of the 581 whole offsets `_core` accepted (2.8%), all soft, to -7.2% (a slot and a round hole, t 1.745: 554.92 for 598.05).
- **Trigger:** `.superpowers/sdd/probes/crr/coredetail.py`, `corefuzz2.py` (the C re-review); `tests/structure/test_printed_core.py`.
- **Cause:** unknown (the offset loops of a hole and the outline are each built, but their mutual intersection past the pinch is not resolved).
- **aicad's handling:** `kernel/sections.py` `region` never offsets a holed face whole (R2 fix C2): it reads it loop by loop (`_loops_core`), which is right here, and erodes it by booleans where a loop will not offset (`_eroded`, R2 fix C3). `_core`, the whole-face offset (asked of a hole-free face only since C3), would refuse a face pinched at t (`_pinched`: two loops within 2t, `BRepExtrema_DistShapeShape`), loops that touch or cross (`_loops_apart`, case b), and loops off the exact offset area by more than `EXACT` (1e-3) of the face's area (case a: 20mm² on about 1100). After C2, through `region`, the C re-review's realistic-wall probe (seeds 1 to 3, 8,501 faces) and its wide one (t to 6, seeds 2 and 3, 2,898 faces) read no face wrong, and `_core` alone accepted none wrong of the 1,404 it took (before: 16 of 581 and 11 of 956 wrong; seed 1 segfaulted, OCCT-059); the C2 re-review's wider sweep found the loop reading wrong past an outline's neck (OCCT-061) and crashing on small round holes (OCCT-060), both handled in C3.
- **Status:** handled.
- **Found:** the C re-review of R2 fix C (2026-10-14, Important 1); catalogued in R2 fix C2.
- **Upstream:** candidate for upstream report.
- **Repro test:** `tests/occt/test_occt_057.py`: case (a)'s one valid loop of 438.75 (truth 418.69) and case (b)'s three valid loops, the 153.94 one 131.77 inside the outline's, net 813.67 (truth 835.84).

### OCCT-058: `BRepOffsetAPI_MakeOffset` is done with no wires past a pinch while material remains

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a holed planar face past a pinch (`kernel/sections.py` `_core`).
- **Class:** wrong geometry (silent).
- **Symptom:** a disc r20 with a square hole of half-side 7 centred at (6, 0), turned 1.5rad, t 5.7: done, no wires, read by OCCT-055's rule as "the walls fill it", where a crescent of 183.10mm² remains (the r14.3 disc less the square grown to half-side 12.7, by booleans): -100%. The C re-review's case (half-side 6.972 turned 1.5159rad at (6.197, 1.113), t 5.69: 190.74 lost; the formula past the pinch, 1.99, let the empty result through), and in its wide probe (t to 6) a single round hole r7.98 at (4.14, 0.87), t 5.815: 135.46 lost.
- **Trigger:** `.superpowers/sdd/probes/crr/coredetail.py`, `corefuzz.py`; `tests/structure/test_printed_core.py`.
- **Cause:** unknown.
- **aicad's handling:** `kernel/sections.py`: a holed face is read loop by loop (`_loops_core`: 183.10 here), else eroded by booleans (`_eroded`, R2 fix C3), never offset whole; `_core`, asked of a hole-free face only (C3), refuses "done, no wires" on a holed face and any holed face pinched at t. A hole-free face keeps OCCT-055's reading, an empty core only where the exact offset area is none.
- **Status:** handled.
- **Found:** the C re-review of R2 fix C (2026-10-14, Important 1 case c); catalogued in R2 fix C2.
- **Upstream:** candidate for upstream report (pairs with OCCT-055: the same answer for material left and none).
- **Repro test:** `tests/occt/test_occt_058.py`: done with no wires where the booleans leave 183.10mm².

### OCCT-061: `BRepOffsetAPI_MakeOffset` past a dumbbell's neck, on its plane turned over, is done with one self-crossing loop

- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a hole-free planar face whose outline necks, laid by `BRepBuilderAPI_MakeFace(gp_Pln(origin, -z), wire, True)` (as `kernel/sections.py` `_loop_offset` laid an outline again "turned over", R2 fix C to C2).
- **Class:** wrong geometry (detected): the loop's face fails `BRepCheck_Analyzer`, but nothing in OCCT's result says so (`IsDone()` is True).
- **Symptom:** a dumbbell outline, two 15 x 16 lobes joined by a neck 2 wide and 20 long (counter-clockwise about +z), on the −z plane: a valid FORWARD face of 520mm². Past the neck (t over 1) its mitred offset is done with ONE wire crossing itself: 274.24mm² at t 1.6 and 216.0 at t 2, where the two lobes left are 302.08 and 264 (−9.2%, −18.2%). On the +z plane the same wire is not done (OCCT-036); `GeomAbs_Arc` on the −z plane gives the two lobes, each valid (151.26mm², their reflex corners rounded).
- **Trigger:** the C2 re-review's `.superpowers/sdd/probes/c2rr/turned_db.py` and `db_test.py`. Through aicad at `de2e44c4` (R2 fix C2): `_loop_offset` tried the turned plane with `GeomAbs_Intersection` before `GeomAbs_Arc`, checked only that the loop's area fell, and took it; C2's test dumbbell (14 x 16 lobes, a 2mm neck) with an r3 hole read its core −19.8% at t 2, +9.1% at t 3, and with a 4mm neck +53.7% at t 3. In the re-review's sweep, 38 of 2,511 loop readings were wrong, all dumbbells, 8 of them at walls ≤ 2.4 (−37% to +39%).
- **Cause:** unknown (the turned plane holds the wire reversed, OCCT-056's family; the self-intersection past the neck is not resolved).
- **aicad's handling:** avoided, and refused if met. Since R2 fix C3 `kernel/sections.py` `_loop_offset` never lays a loop turned over, offsets a loop only short of its necks (`_necked`: two edges not next to each other within 2t across the material the offset eats, or a curve bending round it tighter than t), and takes OCCT's offset only as ONE loop whose face is valid and whose area is the exact offset area for its join (`_loop_area`, within `EXACT`); past a neck the face is eroded by booleans (`_eroded`), exact. C2's claim that the loop reading was never wrong (this catalog's OCCT-053 and OCCT-036 entries, `tests/structure/test_printed_core.py`) is corrected.
- **Status:** handled (avoided).
- **Found:** the R2 fix C2 re-review (2026-10-15, Important 1); catalogued in R2 fix C3.
- **Upstream:** candidate for upstream report (one polygon, pure OCP).
- **Repro test:** `tests/occt/test_occt_061.py`: on the −z plane, t 1.6 and 2, one invalid loop of 274.24 and 216.0 (the lobes 302.08 and 264); on +z not done; `GeomAbs_Arc` the two valid lobes of 151.26. aicad's guards: `tests/structure/test_printed_core.py::test_a_necked_outline_is_read_by_its_erosion_past_the_neck` and the fuzz property `tests/structure/test_fuzz_members.py::test_a_necked_or_small_bored_faces_core_is_the_true_core`.

---

## J. STEP assemblies (XCAF)

### OCCT-065: `STEPCAFControl_Writer` numbers its NEXT_ASSEMBLY_USAGE_OCCURRENCE ids from a process-wide counter

- **Operation / API:** `STEPCAFControl_Writer::Transfer` / `Write` of an XCAF document (`XCAFDoc_ShapeTool` assembly).
- **Class:** nondeterminism.
- **Symptom:** each `NEXT_ASSEMBLY_USAGE_OCCURRENCE('<n>', ...)` takes its id from a counter that runs across every writer in the process, so the same document written twice in one process gives two files: a two-box assembly's ids are 1, 2 on the first write and 3, 4 on the second; everything else is the same once every label is named (an unnamed product carries OCCT-037's "Open CASCADE STEP translator 8.0 <n>" too). The id's digit count also moves where the writer breaks its later lines (on the router `#3510 ,$` against `#3510, $` on the next line), inside a long quoted string too (an instance path over a line breaks mid-string), so renumbering the text alone is not enough.
- **Trigger:** F1 Task 5; the feasibility study §2's pitfall 5 (`NEXT_ASSEMBLY_USAGE_OCCURRENCE('171', ...)` on a second write of the router in one process).
- **aicad's handling:** `kernel/xcaf.py` `_write_doc` passes the written text through `aicad.fab.canon.renumber_nauo` (ids 1, 2, ... in file order), then `canonical_tail`, which unwraps every entity (whitespace outside quoted strings removed, and line breaks inside them, which ISO 10303-21 does not count as part of a string). `tests/test_xcaf.py::test_two_writes_in_one_process_are_identical`; `tests/test_fuzz_xcaf.py::test_renumber_nauo_numbers_from_one_in_file_order` and `::test_where_the_writer_breaks_its_lines_does_not_matter` and `::test_where_the_writer_breaks_a_quoted_string_does_not_matter`. The router's assembly STEP is byte-identical from a process's second write and another process's first (Task 5's Step 6).
- **Status:** handled.
- **Found:** F1 feasibility study (2026-10-23); its repro F1 Task 5.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_065.py`: a named two-box assembly, colours off, written twice in one process by fresh writers: the NAUO ids of the second write start above the first's, and the files are otherwise identical.

### OCCT-066: `STEPCAFControl_Writer` writes the colour block in an order that depends on the process

- **Operation / API:** `STEPCAFControl_Writer` with `SetColorMode(True)`: the STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT, COLOUR_RGB, ... entities and the MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION that lists them.
- **Class:** nondeterminism.
- **Symptom:** the style entities come out of a map keyed on shape pointers, so their order, and so their entity numbers, change from one process to the next; everything before them is in a stable order (with `SetColorMode(False)` two processes write identical bytes, the study's sha 0824d616...). A two-box assembly with two coloured products gave 4 distinct files in 5 processes; the router's two processes differed from about line 107,000 on. Two writes in one process differ too (two documents, two sets of pointers).
- **Trigger:** F1 Task 5; the feasibility study §2's pitfall 5.
- **aicad's handling:** `aicad.fab.canon.canonical_tail` (called by `kernel/xcaf.py` `_write_doc`): the entities before the first style entity kept as written, the rest emitted again from their roots, sorted by a Merkle hash of their content (refs into the block by hash, refs out of it by number), each root's entities depth-first. A whole-file sort is not enough: identical entities keep a tie order that depends on the process. `tests/test_xcaf.py::test_two_processes_write_identical_bytes`; `tests/test_fuzz_xcaf.py::test_any_order_of_the_colour_block_canonicalises_to_the_same_text`. The router's file: 4,516,218 bytes, sha256 973206e1f9771332... from two processes.
- **Status:** handled.
- **Found:** F1 feasibility study (2026-10-23); its repro F1 Task 5.
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_066.py`: the coloured two-box assembly written in 5 subprocesses (fixed time stamp): the text before the colour block is the same in all, and the files are not all equal (it skips, "not reproduced in 5 runs (pointer order)", if they are).

### OCCT-067: a colour set on a compound's product reads back on its solids, never on the compound (aicad-level: aicad read the compound)

- **Operation / API:** `XCAFDoc_ColorTool::SetColor(label, colour, XCAFDoc_ColorGen)` on a product made by `XCAFDoc_ShapeTool::AddShape(compound, False, False)` (a simple shape, not an assembly), written by `STEPCAFControl_Writer` and read by `STEPCAFControl_Reader`; read back with `GetColor(shape, ...)`.
- **Class:** wrong result (silent): aicad read "no colour" (documented STEP behaviour, so aicad-level).
- **Symptom:** STEP has no style for a compound, so the writer styles each solid (two STYLED_ITEMs for a compound of two boxes) and the reader puts the colour on each solid: `GetColor(compound, XCAFDoc_ColorGen | XCAFDoc_ColorSurf, c)` is False on the read-back product, and True, with the written colour, on each of its solids. Setting the colour on each solid's sub-shape label as well (`AddSubShape`) changes nothing. A viewer shows the colour; only a reader asking the compound misses it. A cable's body is such a compound, so the study read the router's 7 cables as uncoloured.
- **Trigger:** F1 Task 5; the feasibility study §2's pitfall 7 (left unresolved there).
- **aicad's handling:** `kernel/xcaf.py` `_colour_leaves`: a part product's colour is read by its shape and, for a compound with none, from its solids (their one colour where they agree). The writer sets the colour on the product only. On the router all 82 leaf instances read back coloured, the 7 cables `#202020` (Task 5's Step 6); `tests/test_xcaf.py::test_a_compounds_colour_is_read_from_its_solids` (a compound of two boxes through `_write_doc` and `read_back`) and `::test_colours_by_process_read_back_in_srgb` for single solids.
- **Status:** handled (aicad-level).
- **Found:** F1 Task 5 (2026-10-23).
- **Upstream:** no: STEP's own model.
- **Repro test:** `tests/occt/test_occt_067.py`: the compound of two boxes, coloured on its product (and, a second case, on each solid's sub-shape label too): on read-back the compound has no colour, each of its two solids has (0.2, 0.4, 0.6) in sRGB, and the file has 2 STYLED_ITEMs.

### OCCT-068: OCP 8.0.1 binds `XCAFDoc_ColorTool::GetColor` for a shape only, and has no `TDF_LabelSequence` in `OCP.TDF`

- **Operation / API:** OCP's bindings of `XCAFDoc_ColorTool::GetColor(const TDF_Label&, XCAFDoc_ColorType, Quantity_Color&)` and of `TDF_LabelSequence`.
- **Class:** misleading error (`TypeError`, `AttributeError`).
- **Symptom:** `ColorTool.GetColor(label, XCAFDoc_ColorGen, colour)` raises `TypeError: GetColor(): incompatible function arguments`: only the `TopoDS_Shape` overloads and the static `GetColor_s(colour_label, colour)` are bound. `OCP.TDF` has no `TDF_LabelSequence`; the sequence `GetFreeShapes` and `GetComponents_s` fill is `OCP.OCP.collections.Sequence_TDF_Label`.
- **Trigger:** F1 Task 5; the feasibility study §2's pitfalls 1 and 2.
- **aicad's handling:** `kernel/xcaf.py` imports `Sequence_TDF_Label` from `OCP.OCP.collections` and reads a product's colour through `GetColor(ShapeTool.GetShape_s(label), ...)` (`_colour_of`, `_colour_leaves`).
- **Status:** handled.
- **Found:** F1 feasibility study (2026-10-23); its repro F1 Task 5.
- **Upstream:** no (OCP's binding, not OCCT's C++).
- **Repro test:** `tests/occt/test_occt_068.py`: `hasattr(OCP.TDF, "TDF_LabelSequence")` is False; `GetColor` by a coloured product's label raises `TypeError`, by its shape reads (0.2, 0.4, 0.6).

### OCCT-069: OCP 8.0.1's `Bnd_Box.Get()` cannot return: `Bnd_Box::Limits` is not bound

- **Operation / API:** OCP's binding of `Bnd_Box::Get()`, which in OCCT 8 returns a `Bnd_Box::Limits` struct.
- **Class:** misleading error (`TypeError`).
- **Symptom:** `box.Get()` raises `TypeError: Unable to convert function return value to a Python type! The signature was (self: OCP.OCP.Bnd.Bnd_Box) -> Bnd_Box::Limits` on any box, here a 1 x 2 x 3 `BRepPrimAPI_MakeBox` read by `BRepBndLib.AddOptimal_s`. `CornerMin()` and `CornerMax()` read the same limits.
- **Trigger:** F1 Task 11: `tests/examples/test_router.py` reading a shop-frame part's extent from its STEP.
- **aicad's handling:** none needed: every box read under `src/aicad` already uses `CornerMin()` and `CornerMax()` (`kernel/states.py`, `kernel/lint.py`, `kernel/access.py`), and so does the test.
- **Status:** handled (avoided).
- **Found:** F1 Task 11 (2026-10-23).
- **Upstream:** no (OCP's binding, not OCCT's C++).
- **Repro test:** `tests/occt/test_occt_069.py`: `Get()` raises the `TypeError` naming `Bnd_Box::Limits`; `CornerMin()`, `CornerMax()` read (0, 0, 0) to (1, 2, 3).

### OCCT-070: `HLRBRep_HLRToShape` gives a cylinder's silhouette on its seam as a sharp edge, not an outline

- **Operation / API:** `HLRBRep_Algo` with `HLRBRep_HLRToShape`'s `VCompound` (sharp edges) and `OutLineVCompound` (silhouettes); the same with `HCompound` and `OutLineHCompound` for a hidden one.
- **Class:** wrong geometry (silent): the line is in the right place, of the wrong class.
- **Symptom:** a cylinder r=10 on Z with its seam at +X, seen along +Y: `OutLineVCompound` holds the x=-10 silhouette only, and the x=+10 one comes out in `VCompound`. A seam elsewhere (turned toward the viewer) is left out, and both silhouettes are outlines. A through hole's seam on its hidden silhouette does the same in `HCompound`.
- **Trigger:** M9 Task 1: `kernel/drawing_views.project`'s tests of a cylinder's front view.
- **aicad's handling:** none needed: ISO 128 draws a silhouette (`outline`) as a visible line, and every writer draws the two kinds alike; a silhouette on a visible edge is dropped as coincident. Nothing reads the kind to find silhouettes.
- **Status:** handled (avoided).
- **Found:** M9 Task 1 (2026-10-25).
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_070.py`: the default cylinder gives `VCompound` [10] and `OutLineVCompound` [-10]; turned, [] and [-10, 10].

### OCCT-081: `STEPCAFControl_Writer` names two components of one product at the empty location, in two assemblies, as one

- **Operation / API:** `STEPCAFControl_Writer::Transfer` / `Write` with `SetNameMode(True)` of an XCAF document where two assemblies each hold the same product as a component at `TopLoc_Location()` (the empty location), the components named apart; read back with `STEPCAFControl_Reader`.
- **Class:** wrong result (silent): names.
- **Symptom:** the writer keys component names on the located shape, and the two components are one located shape (one `TShape`, the empty location), so the second component's name is written on the first NAUO and the second NAUO's name is empty (the reader names it by its id): `own0`, `own1` read back as `own1` and `3`. The placements and shapes are right. An identity location made from a transformation, `TopLoc_Location(gp_Trsf())`, is a datum of its own each time, and both names come out right.
- **Trigger:** M6c Task 4's review: a pattern of a Part with children (`Housing().at_each(...)`, each instance an assembly whose own body is a component of one shared product at its origin) wrote `rack.hs[1] (own body)` under `rack.hs[0]` and an unnamed NAUO under `rack.hs[1]`, in the plain STEP and the fab pack's alike.
- **aicad's handling:** `kernel/xcaf.py` `build_doc` places a part with children's own body at `TopLoc_Location(gp_Trsf())`, in both modes (`tests/test_step.py::test_a_pattern_of_parts_with_children_names_each_own_body`). The fab pack's bytes change only for a model with a part with children.
- **Status:** handled.
- **Found:** M6c Task 4 review (2026-10-25).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_081.py`: at the empty location the read-back names are `own1` under `S0` and not `own1` under `S1`; at `TopLoc_Location(gp_Trsf())` they are `own0` and `own1`.

## K. Meshing (BRepMesh)

### OCCT-080: `BRepMesh_IncrementalMesh` triangulates a located shape differently from its unlocated `TShape`

- **Operation / API:** `BRepMesh_IncrementalMesh(shape, deflection, False, 0.35, False)` (an absolute deflection) on a shape with a `TopLoc_Location` (`shape.Moved(loc)`), against the same on `shape` unlocated; the triangulations read with `BRep_Tool.Triangulation_s`.
- **Class:** nondeterminism (placement-dependent: the same body meshes differently where it stands).
- **Symptom:** the mesher triangulates the located geometry and stores the nodes back in the face's own frame, so the mesh depends on where the shape stands, though the deflection is absolute and a rigid motion keeps every distance: the stored nodes differ in their last bits, the triangles of a curved face join the nodes differently (other diagonals), and on some faces even the node and triangle counts differ. A 40 x 30 x 20 box with a through hole and a spherical pocket at deflection 0.02: under 60 turned and shifted placements, 279 of the faces' triangle lists differed from the unlocated mesh, none in count; a pure translation was enough (40 faces under 30 shifts). The slide example's wheel (its gear, deflection 0.31): 9 tooth-flank faces meshed where the wheel stands against unlocated have other counts, both ways (7 nodes and 8 triangles against 6 and 6; 6 and 6 against 7 and 8; 28 and 44 against 27 and 42). So a pattern's instances, each meshed where it stands, are slightly different meshes of one body, and a mesh made once and moved is not the one OCCT would have made for the placed copy.
- **Trigger:** M6c Task 3 (instanced render meshes): sharing a mesh between instances must not change a PNG byte.
- **aicad's handling:** `kernel/render.py` `_scene` meshes every body in its own frame (`shape.Located(TopLoc_Location())`, `_mesh`) and places the mesh with `_placed` (numpy, the sums `gp_Pnt.Transformed` does), whether the mesh is shared or the body's own (`SHARE_MESHES = False`), so both draw the same bytes (`tests/kernel/test_render_instancing.py`). A section cut still cuts and meshes each body where it stands. Against the meshes made placed before M6c, the default views of the bookshelf, enclosure, knob, plotter_axis, stage and machine_scale came out byte-identical; the slide's differ in 141, 339 and 1 of 480,000 pixels (its curved faces' other diagonals; Task 3's measurements).
- **Status:** handled.
- **Found:** M6c Task 3 (2026-10-25).
- **Upstream:** no.
- **Repro test:** `tests/occt/test_occt_080.py`: the holed box meshed unlocated and under 10 placements (5 shifts, 5 turns and shifts): some faces' triangulations differ (other triangles or other counts; where the counts agree the nodes are within 1e-9mm). It does not require equal counts: the wheel's faces show they can differ.


### OCCT-870: `ShapeUpgrade_ShapeDivideArea` returns an invalid piece where a split crosses a notch's tilted floor, and it meshes to many times its area

- **Operation / API:** `ShapeUpgrade_ShapeDivideArea` (`MaxArea`, `Perform`), then `BRepMesh_IncrementalMesh` on its pieces.
- **Class:** wrong geometry (silent): `Perform` returns true.
- **Symptom:** the pieces' areas (`BRepGProp`) add up to the face's and `BRepExtrema_DistShapeShape` measures them right (300 points tried), but one piece fails `BRepCheck_Analyzer` and its triangles, made on a copy of it (`BRepBuilderAPI_Copy`, as `face_triangles` makes them; in place they came out right), cover ground far outside it: 3137mm² meshed as 32,108mm². A mesh reading then finds the part where it is not.
- **Trigger:** a cylinder r200, 10 high, with a 3mm wide notch in its end whose floor is tilted 20deg, its side divided in four, a split falling through the notch. Found on the standing fan's front guard (16 spokes met by a rim ring): 5 of its 704 pieces, one of 66.6mm² meshed as 48,819mm².
- **Cause:** unknown; the split crosses the edge the floor leaves on the side, an arc of an ellipse.
- **aicad's handling:** `kernel/measure/triangles.py` `mesh_of` meshes a unit's whole faces (`Unit.whole`); the pieces (`kernel/measure/distance.py` `_divided`) serve exact distances alone.
- **Status:** handled (avoided).
- **Found:** the fan's slow checks (#256, 2026-12-22).
- **Upstream:** candidate: the repro is a cylinder, a box and two calls.
- **Repro test:** `tests/occt/test_occt_870.py`: the notched side is valid, its pieces' areas add up, one piece is invalid and the worst mesh is over twice its piece's area.

### OCCT-1050: `BRepMesh_IncrementalMesh` draws no triangle on a face whose thin hole touches its edge at a corner

- **Operation / API:** `BRepMesh_IncrementalMesh(face, deflection, False, 0.3, False)`, its triangles read with `BRep_Tool.Triangulation_s`.
- **Class:** missing result (reported only by `GetStatusFlags`).
- **Symptom:** a valid face gets no triangulation at all, at any deflection tried (0.01 to 1mm); the status is 6 (self-intersecting wire, failure), and the body's mesh is open where the face should be.
- **Trigger:** `tests/occt/data/occt_1050_face.brep.gz`: a face of an r 40mm cylinder with one triangular hole, 0.23mm wide and 3mm long, whose corner is a corner of the face's own outline. Its mirror image beside it is drawn. The engine example's cylinder head as cast has five such faces of 976, slivers left where two cuts nearly meet.
- **Cause:** unknown. A like face built of straight curves on the same cylinder is drawn.
- **aicad's handling:** the solid kit's mesher (`analysis/kernel/mesher.py` `_closed`) refuses a body whose drawn skin is open, and `kernel/triangulate.py` `face_triangles` gives no mesh, so the measures read such a body exactly.
- **Status:** partially handled: such a body is never solved on a holed mesh, but it cannot be solved at all until the slivers are taken off it.
- **Found:** the solid kit, meshing the engine's castings (2026-12-23).
- **Upstream:** candidate: the repro is a saved face and one call.
- **Repro test:** `tests/occt/test_occt_1050.py`: the face is valid, is drawn without its hole, and has no triangle with it at three deflections.

## L. Fillets (BRepFilletAPI_MakeFillet)

### OCCT-140: `BRepFilletAPI_MakeFillet` of a concave edge that ends on a sharp concave vertical corner is done but not a valid solid

- **Operation / API:** `BRepFilletAPI_MakeFillet` (`Add(r, edge)`, `Build`) on a fused body, reached through `ops.fillet` (aicad's `Fillet(..., edges_between=(...))`).
- **Class:** wrong geometry (detected): `IsDone()` is true and `BRepCheck_Analyzer` finds the result invalid; with the corner rounded, not done.
- **Symptom:** a step's concave edge (a cope's side meeting a lug's top) filleted where it ends on a vertex at which the lug's end face rises, square to the edge, beside the coplanar pieces of the two blocks' sides. The smallest input: a 40 x 20 drag 10mm deep below z=10 with a 10 x 10 lug out of its -y side at x 15..25, and a 40 x 20 x 10 cope on top, fused; the lug's one parting edge filleted r1 is done, invalid, and grows the volume by 62.2mm3 where the fillet adds 10(1 - pi/4) = 2.146mm3 (191mm3 at r3, 0.61 at r0.01: in proportion to r). The same with both blocks drafted 1.5deg (the drag widening up to the parting line, the cope narrowing up from it, as a sand casting's halves are), and with the lug on +y. Square, `ShapeUpgrade_UnifySameDomain` before the fillet (merging the coplanar side pieces) mends it (valid, 2.146mm3); drafted, the sides lean apart, there is nothing to merge, and it still fails. A lug flush with the body's end (one corner on the edge, its other end running off the body) fails or works by the edge's orientation. The input it was found on, a cast vise body: a 240 x 110 drag (x -45..195, y -55..55) with four 34 x 28 lugs flush with its ends (a 12-gon at z 14, convex corners r3, concave corners sharp), 14mm deep, and a 28mm cope on the 240 x 110 rectangle, both drafted 1.5deg; the four edges where the cope's long sides meet the lugs' tops (each from the body's end to a lug's inner corner) filleted r3: together done and invalid (+7531mm3 for about 247), at r1 and r0.01 too; alone, 2 of the 4 invalid (x -45..-11 at y=-55 and x 161..195 at y=+55, +3472mm3 each) and 2 valid (+61.8mm3). With the lugs' concave corners rounded r3 too, no edge is done, alone or together. With no lugs (the drag a plain 240 x 166 rectangle) both full-length edges fillet, valid.
- **Trigger:** the cast vise example's body (`examples/vise/parts/vise.py`, `Body`, an earlier draft with four lugs): "fillet r=3mm failed on 2 of 4 edges ... result is not a valid solid; no size down to 0.01mm works"; with the lugs' concave corners rounded, on all 4.
- **Cause:** unknown. The fillet's end section lies in the air beside the corner (above the lug's end face, outside both sides' pieces), so the builder must cap or extend a face there; it is the end on a vertex of four or more edges that `MakeFillet`'s header calls unhandled (as in OCCT-041).
- **aicad's handling:** `ops.shape_or_raise` refuses the invalid result ("result is not a valid solid"); `kernel/edge_retry.py` names the failing edges and finds that no size works. The vise example works around it: its base flange (`drag`) runs the full length of the body, a plain rounded rectangle 28mm past each side, so no lug's corner meets the parting fillet (`self.parting`).
- **Status:** worked around (in the example; any model with the shape still gets the refusal).
- **Found:** cast vise example (cast process probe), 2026-10-26.
- **Upstream:** candidate (a minimal repro exists).
- **Repro test:** `tests/occt/test_occt_140.py`: the small lug, square and drafted, at r1 and r0.01: done, invalid, more than 10x the fillet's volume added; square after `UnifySameDomain` valid at 2.146mm3, drafted still invalid; the vise (drafted): the four edges together invalid, 2 of 4 alone invalid (over 1000mm3) and 2 valid (50 to 66mm3); with the lugs' concave corners rounded r3, not done together or alone.

### OCCT-470: `BRepOffsetAPI_MakeFilling` takes a G2 edge constraint and then fails: "The continuity is not G0 G1 or G2"

- **Operation / API:** `BRepOffsetAPI_MakeFilling.Add(edge, face, GeomAbs_G2, True)`, then `Build()`; and `GeomPlate_BuildPlateSurface` with G2 curve constraints, approximated by `GeomPlate_MakeApprox`.
- **Class:** misleading error (and a missing capability).
- **Symptom:** a filling bounded by a box's top face's four edges, each a G2 constraint on that face: `Add` takes them, `Build` raises `Standard_Failure` "BRepFill : The continuity is not G0 G1 or G2". The same edges at G1 build. A `GeomPlate` built with G2 constraints gets them, but the B-spline `GeomPlate_MakeApprox` makes of it keeps only tangency: the curvature jump at a G2 fillet's corner patch came back the same as a G1 plate's.
- **Trigger:** freeform round two, a G2 fillet's corner patch where three G2 rounds meet (`Fillet(r, ..., continuity="G2")` on a box's corner), 2026-10-28.
- **Cause:** `BRepFill_Filling` builds only G0 and G1 edge constraints; the order is read as an int and anything above G1 falls to the error. Not documented at `Add`.
- **aicad's handling:** `kernel/blends.py` `_corner_patch` builds the patch G1 to each round; `g2_blend` measures the patch's largest curvature jump and reports it (`blend-corner` note), so a G2 fillet with a corner says its corners are G1.
- **Status:** worked around (the corners are G1, and say so).
- **Found:** freeform round two, 2026-10-28.
- **Upstream:** candidate: `Add` should refuse an order it cannot build.
- **Repro test:** `tests/occt/test_occt_470.py`: the four G2 constraints are taken and `Build` raises "continuity is not G0 G1 or G2"; at G1 it is done.

### OCCT-474: `BRepFilletAPI_MakeFillet` of a widening boss's root across a shell's inner flat/G2 seam is done but invalid

- **Operation / API:** `BRepFilletAPI_MakeFillet` (`Add(r, edge)`, `Build`) on the root edges of a cone fused into a shell, where the root crosses the seam between the inner face under a plane and the inner face under a G2 blend (an offset of a B-spline surface).
- **Class:** wrong geometry (detected): done, and `BRepCheck_Analyzer` finds the result invalid.
- **Symptom:** a 100 x 50 stadium 30 high, its top rim rounded 11mm G2 and shelled 2mm from the open bottom; a boss r4.5 widening 1.5deg (a moulded boss's draft) at x = 37, under the seam; its three root edges (one on the plane, two on the round) filleted r1: done, invalid. Through aicad, with the boss grown `until` the wall: "fillet r=1mm failed on 4 of 5 edges ... no size down to 0.01mm works". With the rim rounded G1 (a torus and a cylinder inside), valid; a straight boss, or one narrowing up, valid on the G2 shell; a widening boss wholly under the plane, valid. Converting the shell to B-splines (`ShapeCustom.ConvertToBSpline`), re-encoding the edges' regularity, or a tighter shell tolerance changes nothing. A small pure-OCP wall (a plane and a quintic Bezier blend, prismatic) did not reproduce it.
- **Trigger:** the drill housing's boss at (136, 152) under its nose round (`2026-10-27-drill-mould-findings.md`, finding 2); reproduced in freeform round two, 2026-10-28.
- **Cause:** unknown: the rolling ball's walking across the seam onto the offset B-spline as the cone's angle to it changes.
- **aicad's handling:** none beyond the refusal (`ops.shape_or_raise`, `edge_retry` naming the edges); the drill's bosses stay off the seam.
- **Status:** open (refused, not silent).
- **Found:** the drill housing, 2026-10-27; split out in freeform round two, 2026-10-28.
- **Upstream:** candidate (the shells are saved; not minimal).
- **Repro test:** `tests/occt/test_occt_474.py` (the shells in `tests/occt/data/occt_474_g{1,2}_shell.brep.gz`): the widening boss across the G2 seam fillets done and invalid; on the G1 shell, narrowing, or off the seam, valid.

### OCCT-782: `BRepFilletAPI_MakeFillet` of a boss's root ending on a crease of the face it stands on fails

- **Operation / API:** `BRepFilletAPI_MakeFillet` (`Add(r, edge)`, `Build`) on the root edges of a drafted boss fused onto a prism's side, where the side is two planes meeting at a crease and the boss's top lies on the crease, so each root edge ends on it; reached through aicad's `Fillet(r, edges_between=(boss.side, body.side))`.
- **Class:** wrong geometry (detected) or not done, by the boss's width.
- **Symptom:** an engine block's skirt (a prism along x on a section whose outer side is the planes through (90.5, -55), (92.5, 0) and (91.5, 45)), a boss 20 out along y and 40 or 50 along x drafted 1.5deg from z = -45 up to z = 0 (the crease), its two sides' root edges filleted R4: 40 wide done and invalid, 50 wide not done. With the boss's top 6mm past the crease (each side's root in two edges, one on each plane) both widths fillet valid.
- **Trigger:** the engine's block casting, its mount bosses (`examples/engine/model/block/block_casting.py`), grown bodies proof 3, 2026-11-29 (the 50 wide boss: the mount brackets made 50 thick in the grown bodies forms round, 2026-11-29).
- **Cause:** unknown: the rolling ball's end on a vertex where the face it rolls on turns (as OCCT-140 and OCCT-041 end on a vertex of many edges).
- **aicad's handling:** `ops.shape_or_raise` refuses the invalid result and `edge_retry` names the edges; the block's mount bosses run 6mm past the skirt's crease (`MOUNT_BOSS_TOP`, drafted the other way over it, as the skirt is), so their root edges cross it.
- **Status:** worked around (in the example; any model with the shape still gets the refusal).
- **Found:** grown bodies proof 3 (engine mounts), 2026-11-29; recorded in the grown bodies forms round.
- **Upstream:** candidate (a minimal pure-OCP repro exists).
- **Repro test:** `tests/occt/test_occt_782.py`: the boss to the crease, 40 wide done and invalid, 50 wide not done; 6mm past it, both valid.


### OCCT-800: `BRepFilletAPI_MakeFillet` of a root edge ending less than the radius from a step is not done

- **Operation / API:** `BRepFilletAPI_MakeFillet` (`Add(r, edge)`, `Build`) on the root edges of a block standing on a flange, where the flange's side stands a little past the block's side, so the end of each root along it meets a step under the radius; reached through aicad's `Fillet(r, edges_between=(block.side, flange.top))`.
- **Class:** misleading error (not done, no cause).
- **Symptom:** a flange 60 x 40 x 10 and a block 20 x (40 - 2 short) x 30 on it, fused and unified, its four root edges filleted R5: not done for `short` from 0.1 to 5mm (the two roots along x alone, too); done and valid at 6mm, and the two roots along y alone always.
- **Trigger:** the engine's intake manifold, its runner blocks' roots ending 0.4mm short of the flange's sides (GitHub #78), 2026-12-03; the same shape is any boss or rib nearly flush with the side of what it stands on.
- **Cause:** unknown: the rolling ball at the edge's end has to leave the face it rolls on (the flange's top) over a sharp edge less than the radius away, and the stripe's end is not computed.
- **aicad's handling:** fillets that heal (W4): `kernel/blend_ops.py` `_healed` rounds what OCCT can and `kernel/fillet_heal.py` rolls the rest (the ball's wedge filleted on its own, trimmed by the faces beside it), with a `fillet-rolled` note; `Fillet(..., heal=False)` keeps the refusal.
- **Status:** worked around.
- **Found:** fillets that heal (W4), 2026-12-03.
- **Upstream:** candidate (a minimal pure-OCP repro exists).
- **Repro test:** `tests/occt/test_occt_800.py`: 0.1 to 5mm short not done, 6mm done and valid, the roots along y alone done.

### OCCT-900: a non-destructive cut misses most of what it should remove from a helical thread

- **Operation / API:** `BRepAlgoAPI_Cut` and `BRepAlgoAPI_Common` (and `BOPAlgo_PaveFiller`) with `SetNonDestructive(True)`.
- **Class:** wrong geometry (silent).
- **Symptom:** a ring that bevels the end of a threaded rod is cut from it. The default mode removes 0.230mm³; the non-destructive mode is done, without an error, and removes 0.032mm³. On an M10 x 15 thread's second bevel it removes nothing. The `Common` of the same two shapes in that mode misses the same material, so a check that reads one with the other passes.
- **Trigger:** moving every boolean to the non-destructive mode (OCCT-082): `tests/threads` lost its bevels. Rods of the same tooth 4, 6, 8, 10 and 15mm long cut rightly, and another tooth fails at 8 and 15mm.
- **Cause:** not traced. The two modes differ in where the pave filler puts the vertices' and edges' new tolerances and pcurves (copies, or the arguments themselves).
- **aicad's handling:** no boolean uses the mode. `kernel/nondestructive.py` runs OCCT's default mode on copies of the arguments' topology and maps the history back, so the arguments stay as they were (OCCT-082) and the result is the default mode's.
- **Status:** handled (avoided).
- **Found:** the kernel primitives fixes (2026-12-22).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_900.py`: a 5mm rod with a 1.5mm-pitch tooth and its bevel ring, in both modes.

### OCCT-950: a 45° lead-in's cut from a helical thread removes nothing, at one start radius and not at the next

- **Operation / API:** `BRepAlgoAPI_Cut` of a cylinder-less-cone ring from a rod with a helical tooth fused on.
- **Class:** wrong geometry (silent).
- **Symptom:** an M1.6 thread's lower lead-in, its cone starting 0.05mm under the core's radius at the end face, removes nothing and the cut reports success; started 0.04mm under, it removes the tooth's corner (0.0057mm³).
- **Trigger:** `Thread(bevel=True)` on M1.6, M1.8 and M2 (and so a modelled screw that small), refused by the boolean guard: "the cut left material inside the tool". Which radius misses changes with the thread: on M16 x 11.7 it is 0.03 and 0.025, on #0-80 x 3.3 0.04 and 0.025.
- **Cause:** not traced. The cone passes through or near the tooth's foot, which is sunk 0.05mm under the core, where the tooth's end cap meets the end face. Converting the ring to NURBS, turning its seam and changing its cylinder don't help.
- **aicad's handling:** `thread/kernel/threads.py` `bevel` cuts the ring from the first start radius in `UNDER` whose cut the boolean guard reads as whole; all lie within the 0.05mm the tooth is sunk, so the lead-in is the same to 0.05mm.
- **Status:** worked around.
- **Found:** the fastener and thread fixes (2026-12-22, #123).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_950.py`: an M1.6 rod and the two rings.

### OCCT-1010: thickening a face rewrites the body that holds it

- **Operation / API:** `BRepOffset_MakeOffset.Initialize(face, ...)` with `Thickening`, then `MakeOffsetShape()`.
- **Class:** wrong geometry (silent).
- **Symptom:** the thickened layer is right, but the face it was made from, and so the body that shares it, is changed in place. The body still reads as valid, and the next boolean of it is wrong: a box joined onto its far side adds 596mm³ for 500 and the result is invalid, and an engine's cylinder head came out of its fuses empty (volume 0).
- **Trigger:** the wall of a hole that crosses another (a combustion chamber and its valves' pockets), so its edges are intersection curves. A plain bore's wall is left as it was.
- **Cause:** not traced further than that the face's own data differ after the call.
- **aicad's handling:** `kernel/made.py` `_layer` thickens a copy of the face (`BRepBuilderAPI_Copy`).
- **Status:** handled (avoided).
- **Found:** the as-cast body of the engine's cylinder head (2026-12-23, #128).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1010.py`: a block with a bore two leaning holes cross, their walls thickened, and copies of them.

### OCCT-1030: a union with a body that runs through itself loses both bodies and reports success

- **Operation / API:** `BRepAlgoAPI_Fuse` of a cylinder with a solid from `BRepOffsetAPI_ThruSections` that passes through itself.
- **Class:** wrong geometry (silent).
- **Symptom:** a disc of 1.09e6mm³ fused with a skin of 2.66e6mm³ gives a valid result of 0mm³, and the operation reports itself done. At other sizes the result is the skin alone, the disc gone.
- **Trigger:** a pump's volute and neck skinned in one go, the neck crossing the volute's own start.
- **Cause:** not traced. `BRepCheck_Analyzer` calls the skin valid: it doesn't look for faces of one solid crossing each other, which the boolean's inputs must not do.
- **aicad's handling:** `kernel/embedded.py` `require_apart` refuses a swept or skinned body that runs through itself, at the feature that makes it; `kernel/op_guards.py` checks that a boolean's volumes add up.
- **Status:** handled.
- **Found:** the pump example's casing (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1030.py`.

### OCCT-1031: `MakeFillet` along a spline skin's edge works at one radius in eight

- **Operation / API:** `BRepFilletAPI_MakeFillet` on the edge where a `ThruSections` skin crosses a flat face.
- **Class:** misleading error (a failure on an input that has an answer).
- **Symptom:** of the radii 2 to 9mm in steps of 1mm, only 8mm gives a body; the others are not done.
- **Trigger:** the root of a pump's volute on its wheel chamber's flat side, a 415mm edge; the skin's rings are 26mm in radius and more, so a ball of any of these radii fits.
- **Cause:** not traced. It follows the surface: on simpler skins, and on the C2 surface `kernel/skins.py` makes for the same volute, most of these radii work.
- **aicad's handling:** `kernel/marched.py` `marched` rolls the ball along the edge itself, through `kernel/fillet_heal.py` `roll`, and `kernel/paste.py` joins the result without a boolean.
- **Status:** handled.
- **Found:** the pump example's casing (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1031.py`.

### OCCT-1032: the splitter finds nothing where an outline lies in a freeform face

- **Operation / API:** `BRepAlgoAPI_Splitter` of a B-spline face by a closed wire lying in it; `BRepAlgoAPI_Fuse` of a body with a solid that ends on that face.
- **Class:** wrong geometry (detected).
- **Symptom:** the split is done and leaves the face in one piece; the fuse's result is invalid, 51,000mm³ short of the two together.
- **Trigger:** `Extrude(until="next")` onto a pump's volute, at 2 of 38 sets of sizes tried: the boss ends on the volute's own surface, cut there by the same splitter.
- **Cause:** not traced. The fuzzy value (1e-5 to 1e-3) changes nothing.
- **aicad's handling:** where the union of an `until=` add fails, `kernel/until.py` `joined` pastes it on along the face it ends on (`kernel/paste.py` `pasted`), whose `_pieces` lays an outline the splitter missed with `BRepFeat_SplitShape`. Only a boss clear of the body's material (`kernel/embedded.py` `clear_of`) is pasted.
- **Status:** handled.
- **Found:** changing the pump example's sizes at random (2026-12-23).
- **Upstream:** worth reporting: one face, one wire.
- **Repro test:** `tests/occt/test_occt_1032.py`, on the saved face and outline.

### OCCT-1110: two rounds of one radius whose centre lines meet lose their intersection, and the boolean reports success

- **Operation / API:** `BRepAlgoAPI_Common`, `BRepAlgoAPI_Cut` and `BRepAlgoAPI_Fuse` of two cylinders or two tori (bends).
- **Class:** wrong geometry (silent).
- **Symptom:** two bends of a 2.9mm rod from nearly one disc, 5 degrees apart, share 79mm³. Shifted by 0.5 to 20 micrometres, 40 `Common`s gave 105mm³ (the whole of the shorter bend) 26 times and nothing 9 times, each done and without an error. The cut took as much off or added 113mm³; the join was wrong with them. Two straight rods crossing at 3 to 12 degrees lost their `Common` in 101 of 1,500 pairs, their cut in none.
- **Trigger:** equal radii and centre lines that meet or nearly meet: a cable's bends beside another's from one plug, rods or hoses drawn through each other. In 108 tries no pair of unequal radii did it. Which placement goes wrong turns on rounding, so one machine gave 106.6mm³ and another 0 for the router's cables.
- **Cause:** not traced. The two surfaces are tangent where the centre lines meet, and the intersection curves cross there. Swapping the arguments, copying them, or a fuzzy value does not help.
- **aicad's handling:** `kernel/equal_rounds.py` `crossings` gives points on and beside the centre lines about each such meeting and by their ends, and `kernel/nondestructive.py` `_run` asks every boolean that has any whether its result holds each point it must and no other. A result that has one wrong is made again with the tools moved 0.1 micrometres, six ways; one still wrong is `BooleanFailed`, so no check reads it as apart.
- **Status:** worked around.
- **Found:** the test tiers (2026-12-23, #321).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1110.py`: the two bends at 13 shifts.

### OCCT-1111: a round boss that touches a wall along its seam is not taken off by the body it was joined to

- **Operation / API:** `BRepAlgoAPI_Cut` of a cylinder by a solid whose faces hold the same cylinder.
- **Class:** wrong geometry (silent).
- **Symptom:** a Ø8 x 6mm boss is joined to a plate and the wall it touches. An equal boss cut by the joined body is left whole (302mm³), done and without an error; it should leave nothing.
- **Trigger:** the boss's seam lies on the line where it touches the wall. With the seam on its far side the cut is right, and so is a cut of the very boss joined, whose faces the body shares.
- **Cause:** not traced. That line is the boss's seam and an edge four faces of the joined body share.
- **aicad's handling:** the check that a join kept all of its tool is such a cut. `kernel/nondestructive.py` `_run` finds points of the boss left that must be gone (OCCT-1110's check) and makes the cut again with the tool moved, which leaves 0.004mm³; `kernel/ops.py` `fuse` refuses a merged result its check can't read, and keeps the unmerged one.
- **Status:** worked around.
- **Found:** a printed tray's four standoffs, joined one at a time after their one join was refused (2026-12-23, #321).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1111.py`: the seam on the wall and away from it.

### OCCT-1112: `BRepClass3d_SolidClassifier` calls a point deep in a round boss outside the solid

- **Operation / API:** `BRepClass3d_SolidClassifier(shape, point, tol)`.
- **Class:** wrong result (silent).
- **Symptom:** in a valid tray with four bosses, each touching a wall, points on the axes of two are OUT at every height, 4mm from the nearest face; 1mm to the side they are IN.
- **Trigger:** the plane of the point and the line the boss touches the wall along, where that line is the boss's seam. The same tray made by plain booleans in one go is read right.
- **Cause:** not traced; by its answers, the classifier's own line runs through that edge.
- **aicad's handling:** `kernel/faces.py` `ray_inside` counts crossings along three lines that each meet no edge, taken from six directions, and asks the classifier only when fewer than three are clean or they disagree. It used to ask as soon as one of three met an edge, which a direction in round numbers does on a part in round numbers (5mm along it is 4mm across: the boss's rim).
- **Status:** handled (avoided).
- **Found:** with OCCT-1111 (2026-12-23, #321).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1112.py`, on the stored tray.

---

### OCCT-1033: `ShapeUpgrade_UnifySameDomain` puts the far edge of two stacked cones out of place on the one it makes

- **Operation / API:** `ShapeUpgrade_UnifySameDomain(shape, True, True, True)` on a `BRepAlgoAPI_Fuse` of two frustums of one cone, one on the other.
- **Class:** wrong geometry (silent).
- **Symptom:** the merged cone's far circle keeps its 3D curve, and its curve on the cone is short of it: by 0.076mm at a half angle of 5°, 1.28mm at 20°, 6.1mm at 40° (frustums 20mm and 10mm high). The edge's tolerance is widened over the gap, so `BRepCheck_Analyzer` calls the body valid, and `BRepGProp` gives the right volume.
- **Trigger:** any two cones on one axis whose surfaces have different origins.
- **Cause:** the gap is h/cos(a) - h, with h the distance between the two origins: a cone's v runs along its slope, and the curves are moved by the distance along the axis.
- **aicad's handling:** `kernel/tighten.py` `seat_on_cones`, called after both merges (`ops.merge_faces`, `step_import._sound`), moves each such curve back along the cone and sets the edge's tolerance again.
- **Status:** worked around.
- **Found:** aicad's own integrals (`kernel/integrals.py`) read the merged body 25mm³ short of its parts (2026-12-23).
- **Upstream:** worth reporting: two cones.
- **Repro test:** `tests/occt/test_occt_1033.py`.

---

### OCCT-1080: `STEPCAFControl_Writer` gives a geometric tolerance's width in metres when the file holds no dimension

- **Operation / API:** `STEPCAFControl_Writer` with `SetDimTolMode(True)`, AP242, unit mm.
- **Class:** wrong result (silent).
- **Symptom:** a zone 0.1mm wide is written as 0.1 of a new `SI_UNIT($,.METRE.)`: 100mm to whoever reads the file, OpenCascade's own reader included.
- **Trigger:** a document with a geometric tolerance and no dimension. With one, the width takes that one's unit and is right.
- **aicad's handling:** `kernel/pmi.py` `finished` writes the millimetre, and every file with tolerances is read back and compared before it is handed over (`lost`).
- **Status:** worked around.
- **Found:** writing tolerances to STEP (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1080.py`: a box with one parallel face.

### OCCT-1081: `STEPCAFControl_Writer` takes the datums of one letter on two parts for one datum

- **Operation / API:** `STEPCAFControl_Writer` with `SetDimTolMode(True)`, AP242.
- **Class:** wrong result (silent).
- **Symptom:** the file holds one `DATUM`, of the first product; the second part's tolerance refers to a face of the first.
- **Trigger:** two parts in one document, each with a datum of the same letter: any toleranced assembly, as every part starts at A.
- **aicad's handling:** `kernel/pmi.py` `put` names each part's datums apart and `finished` takes the names off again in the file's text; the file is read back and compared (`lost`).
- **Status:** worked around.
- **Found:** writing tolerances to STEP (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1081.py`: two boxes, a datum A each.

### OCCT-1082: a dimension's lower limit goes to STEP with its sign turned, and comes back with none

- **Operation / API:** `XCAFDimTolObjects_DimensionObject.SetLowerTolValue` through `STEPCAFControl_Writer`; `GetLowerTolValue` after `STEPCAFControl_Reader`.
- **Class:** wrong result (silent).
- **Symptom:** a k6 shaft's +0.015/+0.002 is written +0.015/-0.002; a file's 0/-0.013 reads back 0/0.013, and one with both limits below nominal (20 -0.01/-0.03) as 10.015 with none. Written and read by OpenCascade alone, the two cancel for a shaft above nominal and hide each other.
- **Trigger:** any plus-minus tolerance whose lower limit is not 0.
- **Cause:** the document holds how far below nominal the lower limit lies, without a sign of its own, and the reader takes the magnitude.
- **aicad's handling:** `kernel/pmi.py` `put` gives it the limit with its sign turned, and `aicad.pmi_text` reads the size and its limits from the file's text, not the document.
- **Status:** worked around.
- **Found:** reading back the reducer's fits (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1082.py`: a rod, written and read.

### OCCT-1083: the STEP writer leaves out, silently, every face bounded by an offset curve

- **Operation / API:** `STEPControl_Writer::Transfer` and `Write` (and `STEPCAFControl_Writer`) of a shape with an edge on a `Geom_OffsetCurve`.
- **Class:** wrong result (silent).
- **Symptom:** both calls return `IFSelect_RetDone` and the faces on that edge are not in the file: `Extrude(Sketch.ellipse(30 * mm, 18 * mm), 20 * mm, taper=2 * deg)` was exported as its flat start face alone, 1 face of 3, a body of no volume to whoever read it.
- **Trigger:** a drafted ellipse (its far edge is the ellipse's offset); any edge of a curve STEP has no word for.
- **Cause:** AP214 and AP242 topology takes no offset curve for an edge; the writer drops the face and gives no status.
- **aicad's handling:** `kernel/step_body.py`: `writable` makes such an edge a spline within 1e-6mm on the copy that is written, and `unwritten` counts the faces of every STEP file against the body's, so whatever else the writer cannot say is an `export-failed` and never a file.
- **Status:** worked around.
- **Found:** a released part that did not read back as itself (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1083.py`: a prism on an ellipse's offset, 0 of 3 faces; `tests/test_step.py::test_a_drafted_ellipse_is_written_whole`.

### OCCT-1084: `TDF_Label.FindAttribute` of an attribute the label does not have segfaults

- **Operation / API:** `TDF_Label::FindAttribute(guid, attribute)` through OCP, on a label with no attribute of that id.
- **Class:** native crash.
- **Symptom:** segfault in place of `False`.
- **Trigger:** a STEP file whose assembly or component has no name, read by `STEPCAFControl_Reader`, and its label asked for its `TDataStd_Name`.
- **Cause:** not looked into: the C++ call returns `False` and leaves the handle alone, so OCP's handing back of the handle is suspected.
- **aicad's handling:** `kernel/xcaf.py` `_label_name` asks `IsAttribute` first.
- **Status:** handled (avoided).
- **Found:** reading a public test file of another system (2026-12-23).
- **Upstream:** not reported.
- **Repro test:** `tests/occt/test_occt_1084.py`, in a subprocess.

### OCCT-1220: `MakeFillet` round a foot fails where the ball is the size of a fillet already there

- **Operation / API:** `BRepFilletAPI_MakeFillet` on the foot of two overlapping bosses, the valley between them already filleted at the same radius.
- **Class:** misleading error (a failure on an input that has an answer).
- **Symptom:** two cylinders R18, 32mm apart, on a plate; their valleys filleted r, then their foot at the same r. r = 2 and 3 fail; one 1e-7mm larger, or 0.1mm smaller, gives a valid body.
- **Trigger:** the engine block's siamese barrels in their water jacket (GitHub #8).
- **Cause:** a ball as big as the valley fills it: it touches the valley's round along an arc, not at a point, so where it touches has no one answer and the walk along the foot is lost. Any larger ball passes over the round.
- **aicad's handling:** `kernel/blend_ops.py` `_healed` tries a failed fillet once more with a ball `CONFUSION` (1e-7mm) larger.
- **Status:** handled.
- **Found:** the known bugs' round, 2026-12-25.
- **Upstream:** candidate (a minimal pure-OCP repro exists).
- **Repro test:** `tests/occt/test_occt_1220.py`.

---

## Index

| ID | Title | Class | Status | Repro |
|---|---|---|---|---|
| OCCT-001 | `MakeFillet::Build` segfaults on some bodies | native crash | open (contained) | `test_occt_001.py` |
| OCCT-002 | `StripeStatus` of a failed fillet segfaults | native crash | handled (avoided) | `test_occt_002.py` |
| OCCT-003 | `MakeThickSolidByJoin` segfaults on some bodies | native crash | open (contained) | `test_occt_003.py` |
| OCCT-004 | `DraftAngle::Build` segfaults | native crash | open (contained) | `test_occt_004.py` |
| OCCT-005 | `ShapeType()` of a null shape segfaults | native crash | handled (avoided) | `test_occt_005.py` |
| OCCT-006 | OCCT spins forever in native code | native crash (hang) | partially handled | none (no input) |
| OCCT-007 | Thick solid leaves a loose edge | wrong geometry (silent) | partially handled | `test_occt_007.py` |
| OCCT-008 | Thick solid with crossing shells | wrong geometry (silent) | handled | `test_occt_008.py` |
| OCCT-009 | Thick solid leaves a sealed void | wrong geometry (silent) | handled | `test_occt_009.py` |
| OCCT-010 | Thick solid does nothing, reports success | wrong geometry (silent) | handled | `test_occt_010.py` |
| OCCT-011 | Thick solid cannot open certain faces | misleading error | handled | `test_occt_011.py` |
| OCCT-012 | Thick solid refusals carry no cause | misleading error | partially handled | `test_occt_012.py` |
| OCCT-013 | Thick solid depends on input memory addresses | nondeterminism | partially handled | `test_occt_013.py` |
| OCCT-014 | Every loft side is a B-spline | wrong geometry (detected) | handled | `test_occt_014.py` |
| OCCT-015 | Turned circle seam builds a hyperboloid | wrong geometry (silent) | handled | `test_occt_015.py` |
| OCCT-016 | Smooth loft overshoots its sections | wrong geometry (detected) | handled | `test_occt_016.py` |
| OCCT-017 | Keyed pairing shifts; twist not reported | wrong geometry (silent) | partially handled | `test_occt_017.py` |
| OCCT-018 | Near-parallel edge revolved as a cylinder | wrong geometry (silent) | handled | `test_occt_018.py` |
| OCCT-019 | Near-degenerate revolve inputs | wrong geometry (detected) | handled | `test_occt_019.py` |
| OCCT-020 | `MakeRevol.Generated` incomplete at 360deg | misleading error | handled | `test_occt_020.py` |
| OCCT-021 | Draft under 1e-4 rad leaves face untouched | wrong geometry (silent) | handled | `test_occt_021.py` |
| OCCT-022 | Drafted cone narrows badly / invalid cone face | wrong geometry (detected) | handled | `test_occt_022.py` |
| OCCT-023 | `DraftAngle` tilts smooth-edge neighbours | wrong geometry (silent) | handled | `test_occt_023.py` |
| OCCT-024 | `DraftAngle` cannot follow in-plane neighbours | wrong geometry (detected) | handled | `test_occt_024.py` |
| OCCT-025 | `DraftAngle` failures give a status, not a cause | misleading error | handled | `test_occt_025.py` |
| OCCT-026 | `LocOpe_DPrism` rounds corners | wrong geometry (detected) | handled (avoided) | `test_occt_026.py` |
| OCCT-027 | `BRepAlgoAPI_Splitter` compound / invalid solid | wrong geometry (detected) | handled (avoided) | `test_occt_027.py` |
| OCCT-028 | Split edges are CN; unify undoes the split | wrong geometry (silent) | handled | `test_occt_028.py` |
| OCCT-029 | Default `BRepGProp` volume/area off on freeform | precision | partially handled | `test_occt_029.py` |
| OCCT-030 | Thin-slab `Common` returns empty | wrong geometry (silent) | handled (oracle), open (kernel) | `test_occt_030.py` |
| OCCT-031 | Loose bounding boxes overshoot after a boolean | precision | handled | `test_occt_031.py` |
| OCCT-032 | Fused face wires do not close exactly | precision | handled (oracle) | `test_occt_032.py` |
| OCCT-033 | Primitive builders accept degenerate sizes | wrong geometry (silent) | handled | `test_occt_033.py` |
| OCCT-034 | Chamfer builder makes left-handed planes | wrong geometry (silent) | handled | `test_occt_034.py` |
| OCCT-035 | `DistShapeShape` reports origin for on-edge solutions | wrong geometry (silent) | partially handled | `test_occt_035.py` |
| OCCT-036 | `MakeOffset` cannot mitre some outlines | misleading error | partially handled | `test_occt_036.py` |
| OCCT-037 | STEP writer process-wide state and counters | nondeterminism | handled | `test_occt_037.py` |
| OCCT-038 | Cut with a coincident face leaves slivers | misleading error | open | none (not reproduced) |
| OCCT-039 | `Common` does not finish on coincident faces | misleading error | open | none (not reproduced) |
| OCCT-040 | `GeomAPI_Interpolate` `Scale=True` rescales end tangents unevenly | wrong geometry (silent) | handled | `test_occt_040.py` |
| OCCT-041 | `MakeChamfer` reports no failing edge | misleading error | handled | `test_occt_041.py` |
| OCCT-042 | Glued boolean reads 0 where shapes cross | wrong geometry (silent) | open | `test_occt_042.py` |
| OCCT-043 | Helical sweep crossing a planar face booleans wrongly by seam phase | wrong geometry (silent) | handled | `test_occt_043.py` |
| OCCT-044 | `MakePipeShell` sweeps a lone profile from the spine point nearest it | wrong geometry (detected) | handled | `test_occt_044.py` |
| OCCT-045 | A rigid sweep read solids 168mm apart as touching (aicad-level: classified outside a solid's box, inside-out solids unchecked; first suspected the classifier) | wrong result (silent) | handled (aicad-level) | `test_occt_045.py` (the reversed solid's reading; aicad's guard: `tests/kernel/test_occt045_unit.py`) |
| OCCT-046 | `UnifySameDomain` changes the union it merges in place (a D on a round end of its diameter) | wrong geometry (detected) | handled | `test_occt_046.py` |
| OCCT-047 | `GC_MakeArcOfCircle` raises a bare `Standard_Failure` for an arc under `Precision::Confusion` (a belt's barely-touching wrap) | misleading error | handled | `test_occt_047.py` |
| OCCT-048 | `BRepOffsetAPI_MakeOffset` is not done on a face whose hole is concentric with its outline (a round or square tube's slice) | wrong geometry (silent) | handled | `test_occt_048.py` |
| OCCT-049 | `MakePipeShell` and `MakePipe` stop at a kink in the spine, returning a valid, short solid (a cable's path) | wrong geometry (silent) | handled | `test_occt_049.py` (aicad's guard: `tests/mech/test_body.py`) |
| OCCT-050 | `MakeFace(plane, wire, True)` segfaults on a small circle 1e200mm out (a DragChain of a 2e291mm stroke) | native crash | handled (avoided) | `test_occt_050.py` (aicad's guard: `tests/kernel/test_far_sketch.py`) |
| OCCT-051 | `MakePipe` along a spine under about 3e-4mm returns an invalid solid, a third of πr²L under 1e-4mm (a straight cable's acos-noise arcs) | wrong geometry (detected) | handled | `test_occt_051.py` (aicad's guard: `tests/mech/test_body_fixes.py`) |
| OCCT-052 | `DistShapeShape(...).InnerSolution()` is never set for a compound holding a solid against a vertex inside it (a seated clip 4mm inside its plate read 4mm off; documented by type: a compound is not a solid) | wrong geometry (silent) | handled | `test_occt_052.py` (aicad's guard: `tests/mech/test_fuzz_seated.py`) |
| OCCT-053 | `MakeOffset` returns a silently wrong loop (a disc with a small square hole: one wire of 392mm² for a core of about 1170) | wrong geometry (silent) | handled | `test_occt_053.py` (aicad's guard: `tests/structure/test_plate_band.py`) |
| OCCT-054 | `MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way | wrong geometry (silent) | handled (avoided) | `test_occt_054.py` |
| OCCT-055 | `MakeOffset`'s collapse past the inscribed radius reads "not done" or "done, no wires" | misleading error | handled | `test_occt_055.py` |
| OCCT-056 | `MakeOffset` ignores a REVERSED single-circle wire in a FORWARD face: `Perform(+t)` shrinks it (a slice's bore loop) | wrong geometry (silent) | handled | `test_occt_056.py` (aicad's guard: `tests/structure/test_plate_band.py`) |
| OCCT-057 | `MakeOffset` past a pinch returns valid loops that are not the core (one loop 4.8% too big; loops crossing each other) | wrong geometry (silent) | handled | `test_occt_057.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-058 | `MakeOffset` is done with no wires past a pinch while material remains | wrong geometry (silent) | handled | `test_occt_058.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-059 | `MakeOffset(Intersection).Perform` segfaults on a valid disc with a slot and a round hole | native crash | handled (avoided) | `test_occt_059.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-060 | `MakeOffset(...).Perform` segfaults on any inward offset of a one-edge circle of r ≤ 1, on its own plane or turned over (a printed bar's Ø2 bore) | native crash | handled (avoided) | `test_occt_060.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-061 | `MakeOffset(Intersection)` past a dumbbell's neck, on its plane turned over, is done with one self-crossing loop (−9% to −18%) | wrong geometry (detected) | handled (avoided) | `test_occt_061.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-062 | `BRepAlgoAPI_Cut` segfaults or hangs cutting a small grown one-edge ellipse (`MakeOffset`'s offset curve) from a rectangle | native crash | handled (avoided) | `test_occt_062.py` (aicad's guard: `tests/structure/test_printed_core.py`) |
| OCCT-063 | `BRepAlgoAPI_Common` of a solid turned by a rotation with ~1e-215 entries and a plane loses the section's hole (200mm² for 196.86) | wrong geometry (silent) | open (unreached) | `test_occt_063.py` |
| OCCT-064 | OCP's exception classes derive straight from `Exception` (Linux), so `except Standard_Failure` misses most of them | misleading error | handled | `test_occt_064.py` (aicad's guard: `tests/test_occt_errors.py`) |
| OCCT-065 | `STEPCAFControl_Writer` numbers its NAUO ids from a process-wide counter (and the id's digits move later line breaks) | nondeterminism | handled | `test_occt_065.py` (aicad's guard: `tests/test_xcaf.py`, `tests/test_fuzz_xcaf.py`) |
| OCCT-066 | `STEPCAFControl_Writer` writes the colour block in a pointer order that differs between processes | nondeterminism | handled | `test_occt_066.py` (aicad's guard: `tests/test_xcaf.py`, `tests/test_fuzz_xcaf.py`) |
| OCCT-067 | A compound product's colour reads back on its solids, not the compound (aicad-level: aicad read the compound) | wrong result (silent) | handled (aicad-level) | `test_occt_067.py` (aicad's guard: `kernel/xcaf.py` `_colour_leaves`) |
| OCCT-068 | OCP 8.0.1 binds `ColorTool.GetColor` for a shape only; no `TDF_LabelSequence` in `OCP.TDF` | misleading error | handled | `test_occt_068.py` |
| OCCT-069 | OCP 8.0.1's `Bnd_Box.Get()` cannot return (`Bnd_Box::Limits` unbound) | misleading error | handled (avoided) | `test_occt_069.py` |
| OCCT-070 | `HLRBRep_HLRToShape`: a silhouette on a cylinder's seam comes out sharp, not outline | wrong geometry (silent) | handled (avoided) | `test_occt_070.py` |
| OCCT-080 | `BRepMesh_IncrementalMesh` triangulates a located shape differently from its unlocated `TShape` (other diagonals, sometimes other node counts, last-bit nodes) | nondeterminism | handled | `test_occt_080.py` (aicad's guards: `kernel/triangulate.py` `face_triangles` and `kernel/render.py` `_scene` meshes in the body's own frame; `tests/kernel/test_render_instancing.py`) |
| OCCT-081 | `STEPCAFControl_Writer` names two components of one product at the empty location, in two assemblies, as one (the second NAUO unnamed) | wrong result (silent) | handled | `test_occt_081.py` (aicad's guard: `kernel/xcaf.py` `build_doc`'s own-body `TopLoc_Location(gp_Trsf())`; `tests/test_step.py`) |
| OCCT-082 | A boolean in its default (destructive) mode adds pcurves (on the other argument's faces) to its arguments' edges: a check's `Common` changes the shapes it reads | misleading behaviour | handled | `test_occt_082.py` (aicad's guard: `kernel/nondestructive.py` makes every boolean; `tests/test_build_instancing.py` `test_nothing_changes_a_shared_shape_in_place`) |
| OCCT-140 | `MakeFillet` of a concave edge ending on a sharp concave vertical corner (a lug's parting edge) is done but invalid; with the corner rounded, not done | wrong geometry (detected) | worked around | `test_occt_140.py` (aicad's refusal: `kernel/ops.py` `shape_or_raise`, `kernel/edge_retry.py`; the workaround: `examples/vise/parts/vise.py`'s full-length flange) |
| OCCT-150 | The default-accuracy volume of a solid revolved from a thin band between interpolated B-splines (a tire's ply) reads negative | precision | handled | `test_occt_150.py` (aicad's guard: `kernel/faces.py` `signed_volume`) |
| OCCT-151 | `Common` of a revolved many-point spline body with a prism whose section has arcs returns nothing (a filleted tread slot misses the casing) | wrong geometry (detected) | worked around | `test_occt_151.py` (the workaround: `examples/tire/parts/tire.py`'s casing contour in tangent arcs) |
| OCCT-160 | `MakeThickSolidByJoin` of a smooth loft through spline sections is done and unhollowed, or throws | wrong geometry (silent) | handled | `test_occt_160.py` (aicad's fallback: `kernel/ops.py` `_smooth_shell`; `tests/kernel/test_shell_smooth.py`) |
| OCCT-161 | `DraftAngle` cannot tilt a prism's side swept from a B-spline (`Draft_FaceRecomputation`) | misleading error | worked around | `test_occt_161.py` (aicad's way round: `kernel/sweeps.py` `tapered_prism`, `_ruled_draft` and `_drafted_sweep`; `examples/drill`) |
| OCCT-162 | A cut of a simple-offset hollow by a box past a plane leaves material past the plane; its common is the whole outer loft | wrong geometry (silent) | handled (detected) | `test_occt_162.py` (aicad's check: `kernel/ops.py` `_trim_to_openings`; `tests/kernel/test_shell_smooth.py`) |
| OCCT-190 | `BRepExtrema_ShapeProximity::IsDone()` is false when the shapes are apart ("not done" means no overlap) | misleading error | handled (avoided) | `test_occt_190.py` (aicad reads a sampled bound instead: `kernel/cnc_brep.py` `_near`) |
| OCCT-200 | `MakeDraft` raises `Standard_OutOfRange` drafting a font's "C" (and a 2D offset fails on "S", "D") | misleading error | worked around | `test_occt_200.py` (aicad's refusal: `kernel/lettering.py` `glyph_prism`, `Extrude`; undrafted letters read by the mould-draft lint) |
| OCCT-270 | `MakePipeShell`'s guide modes throw (`ContactOnBorder`: `gp_Trsf::SetScaleFactor`) or misplace the profile on a straight spine and a simple rail | misleading error | handled (avoided) | `test_occt_270.py` (aicad's guide: `kernel/evaluate.py` `_apply_sweep`, `kernel/spines.py` `crossing`) |
| OCCT-271 | `MakePipeShell` through several sections bulges between two equal ones (r11 held reads 14.7) | wrong geometry (silent) | handled (avoided) | `test_occt_271.py` (aicad's guard: `kernel/sweeps.py` `sweep`, piece by piece; `tests/core/test_sweep.py`) |
| OCCT-350 | `ThruSections` makes its sections compatible by taking every section's knots (33 rings of 48 points: 1331 poles round; booleans and offsets on it 10-100x slower) | performance | handled (avoided) | `test_occt_350.py` (aicad's way round: `kernel/skins.py` `params`, `kernel/evaluate.py` `_shared_params`; `tests/core/test_skin.py`, `tests/kernel/test_freeform_loft.py`) |
| OCCT-470 | `BRepOffsetAPI_MakeFilling` takes a G2 edge constraint and `Build` fails: "The continuity is not G0 G1 or G2" (a G2 fillet's corner patch) | misleading error | worked around | `test_occt_470.py` (aicad's way round: `kernel/blends.py` `_corner_patch`, G1, its curvature jump reported) |
| OCCT-471 | `BRepClass3d_SolidClassifier` takes 7-270ms a point on a slit B-spline skin, tens of times a line's crossings | performance | handled (avoided) | `test_occt_471.py` (aicad's way round: `kernel/faces.py` `ray_inside`) |
| OCCT-472 | `IntCurvesFace_ShapeIntersector.Perform` raises `Standard_NullObject` for some lines through a trimmed B-spline face (the mouse's inner wall) | misleading error | handled | `test_occt_472.py` (aicad's fallback: `kernel/faces.py` `Rays`) |
| OCCT-473 | `BRepFill.Face_s` to an edge on a `Geom_OffsetCurve` converts the offset loosely (0.067mm, 0.19deg of draft at a tight nose) | wrong geometry (silent) | handled | `test_occt_473.py` (aicad's guard: `kernel/ruled_draft.py` `offset_edge`) |
| OCCT-474 | `MakeFillet` of a widening boss's root across a shell's inner flat/G2 seam is done but invalid (the drill's boss under its nose round) | wrong geometry (detected) | open | `test_occt_474.py` |
| OCCT-780 | `DraftAngle` of every side of a prism on a chain of lines and tangent arcs (a grown cap's outline) is done but invalid | wrong geometry (detected) | worked around | `test_occt_780.py` (aicad's way round: `kits/grown/kernel/draft.py` `drafted`) |
| OCCT-781 | `BRepGProp` volume of a prism on clamped cubic B-splines swings 1.5% with the accuracy asked, never within 1e-3 (a smooth grown region) | precision | handled | `test_occt_781.py` (aicad's way round: `kits/grown/kernel/apply.py` `volumes` reads the region's area) |
| OCCT-782 | `MakeFillet` of a drafted boss's root ending on a crease of the face it stands on is done but invalid (40 wide) or not done (50 wide) (the engine block's mount bosses) | wrong geometry (detected) | worked around | `test_occt_782.py` (aicad's way round: the bosses run 6mm past the crease, `examples/engine/model/block/block_casting.py`) |
| OCCT-783 | `MakeFillet` of a drafted pocket tool's floor edges at 3mm is done but invalid though the floor's corners are r3.27 (a flanged grown body's pocket) | wrong geometry (detected) | worked around | `test_occt_783.py` (aicad's way round: `kits/grown/kernel/flange.py` `radius`, `kits/grown/kernel/apply.py` `_pocket_region` and `_floor_filleted`) |
| OCCT-800 | `MakeFillet` of a root edge ending less than the radius from a step (a block nearly flush with its flange's side) is not done | misleading error | worked around | `test_occt_800.py` (aicad's way round: `kernel/fillet_heal.py`, rolled with a `fillet-rolled` note) |
| OCCT-870 | `ShapeUpgrade_ShapeDivideArea` returns an invalid piece where a split crosses a notch's tilted floor; `BRepMesh_IncrementalMesh` covers it ten times over | wrong geometry (silent) | handled (avoided) | `test_occt_870.py` (aicad's guard: `kernel/measure/triangles.py` `mesh_of` meshes whole faces) |
| OCCT-900 | A cut or `Common` with `SetNonDestructive(True)` misses most of the bevel of a helical thread and reports success | wrong geometry (silent) | handled (avoided) | `test_occt_900.py` (aicad's guard: `kernel/nondestructive.py` runs the default mode on copies; `tests/kernel/test_kernel_primitives.py`) |
| OCCT-950 | A cut of a 45° lead-in from a helical thread removes nothing at one start radius and is right at the next | wrong geometry (silent) | worked around | `test_occt_950.py` (aicad's way round: `thread/kernel/threads.py` `bevel`; `tests/threads/`) |
| OCCT-1010 | `BRepOffset_MakeOffset` rewrites the face it thickens, and so the body that holds it: its next boolean is wrong | wrong geometry (silent) | handled (avoided) | `test_occt_1010.py` (aicad's guard: `kernel/made.py` `_layer`; `tests/kernel/test_steps.py`) |
| OCCT-1030 | A union with a body that runs through itself loses both bodies and reports success | wrong geometry (silent) | handled | `test_occt_1030.py` (aicad's guard: `kernel/embedded.py` `require_apart`) |
| OCCT-1031 | `MakeFillet` along a spline skin's edge works at one radius in eight | misleading error | handled | `test_occt_1031.py` (aicad's way round: `kernel/marched.py`; `tests/kernel/test_marched.py`) |
| OCCT-1032 | The splitter finds nothing where an outline lies in a freeform face | wrong geometry (detected) | handled | `test_occt_1032.py` (aicad's way round: `kernel/paste.py`; `tests/kernel/test_paste.py`) |
| OCCT-1033 | `UnifySameDomain` puts the far edge of two stacked cones out of place on the one it makes | wrong geometry (silent) | worked around | `test_occt_1033.py` (aicad's way round: `kernel/tighten.py` `seat_on_cones`; `tests/kernel/test_merged_cones.py`) |
| OCCT-1050 | `BRepMesh_IncrementalMesh` draws no triangle on a valid face whose thin hole touches its edge at a corner | missing result | partially handled | `test_occt_1050.py` (aicad's guard: `analysis/kernel/mesher.py` `_closed` refuses a body whose drawn skin is open) |
| OCCT-1080 | `STEPCAFControl_Writer` gives a geometric tolerance's width in metres when the file holds no dimension | wrong result (silent) | worked around | `test_occt_1080.py` (aicad's way round: `kernel/pmi.py` `finished`, `lost`) |
| OCCT-1081 | `STEPCAFControl_Writer` takes the datums of one letter on two parts for one datum | wrong result (silent) | worked around | `test_occt_1081.py` (aicad's way round: `kernel/pmi.py` `put`, `finished`, `lost`) |
| OCCT-1082 | A dimension's lower limit goes to STEP with its sign turned, and comes back with none | wrong result (silent) | worked around | `test_occt_1082.py` (aicad's way round: `kernel/pmi.py` `put`, `lost`; `pmi_text.py`) |
| OCCT-1083 | The STEP writer leaves out, silently, every face bounded by an offset curve | wrong result (silent) | worked around | `test_occt_1083.py` (aicad's guard: `kernel/step_body.py`) |
| OCCT-1084 | `TDF_Label.FindAttribute` of an attribute the label does not have segfaults | native crash | handled (avoided) | `test_occt_1084.py` |
| OCCT-1110 | Two rounds of one radius whose centre lines meet lose their intersection in a `Common`, a cut or a join, which reports success | wrong geometry (silent) | worked around | `test_occt_1110.py` (aicad's guard: `kernel/nondestructive.py` `_run`; `tests/kernel/test_kernel_primitives.py`) |
| OCCT-1111 | A round boss that touches a wall along its seam is left whole by a cut with the body it was joined to, which reports success | wrong geometry (silent) | worked around | `test_occt_1111.py` (aicad's guard: `kernel/nondestructive.py` `_run`; `tests/kernel/test_kernel_primitives.py`) |
| OCCT-1112 | `BRepClass3d_SolidClassifier` calls a point 4mm deep in a round boss outside the solid | wrong result (silent) | handled (avoided) | `test_occt_1112.py` (aicad's way round: `kernel/faces.py` `ray_inside`; `tests/kernel/test_kernel_primitives.py`) |
| OCCT-1220 | `MakeFillet` round a foot fails where the ball is the size of a fillet already there (two overlapping bosses' valley) | misleading error | handled | `test_occt_1220.py` (aicad's way round: `kernel/blend_ops.py` `_healed`; `tests/kernel/test_fillet_heal.py`) |
