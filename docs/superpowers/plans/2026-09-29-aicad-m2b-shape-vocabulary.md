# aicad Milestone 2b: Shape vocabulary — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the rest of the M2 vocabulary. This plan delivers the M2b row of spec §10:
- **first**, a spike on the remaining OCCT histories of §5.2 (`LocOpe_DPrism`, `BRepPrimAPI_MakeRevol`, `BRepOffsetAPI_ThruSections`, the face splitter, `BRepOffsetAPI_DraftAngle`), with M0's kill criterion;
- `Extrude(taper=)`, add and cut;
- `Revolve`, add and cut;
- `Loft`, add and cut;
- `Split` and its pieces `split.below(ref)` / `split.above(ref)`;
- `Draft`, with the sign convention of §3.4;
- the §5.5 plain-language causes of all of these;
- the M2a carry-overs into M2b (spec §10): nominal against current normals, now testable with `Draft`; the bookshelf's tapered posts; `MakeBox`/`MakeCylinder` against `MakePrism` for adds, which the taper spike must cover on its own route;
- patterns of the new operations;
- `inspect`, paths, `measure`, `query`, the tree and `aicad help features` for the new features and references;
- the §8.8 reference tests and fuzzing for every new reference kind;
- the M2a bookshelf fixture's posts as `Extrude` + `Split` + `Draft` (§3.8);
- spec §10's M2b status.

Every new reference kind gets its §8.8 reference tests and fuzzing in the task that introduces it, before any later task builds on it.

**Architecture:**
- **Pure core (`aicad.core`).** `features` gains `Revolve`, `Loft`, `Split` and `Draft`; `Extrude` accepts `taper=`. `graph` gains `PieceRef` (the callable `split.below` / `split.above`). `sketch` gains `Sketch.span(axis)` and `Sketch.inradius()`. `part._body_features()` lists the four new features.
- **Tags (`aicad.refs.tags`).** A query tag's `source` matches as a query too (`split.below(post.stock.side)` names the pieces of every side; `split.below(standoffs.side)` those of every instance).
- **Kernel.** Two new modules, beside `ops`:
  - `kernel.sweeps`: the tapered prism (`LocOpe_DPrism`, or the fallback the spike picks), the revolve (`BRepPrimAPI_MakeRevol`) and the loft (`BRepOffsetAPI_ThruSections`), each tagged from its builder's history with no geometric fallback, as `ops._prism` is.
  - `kernel.faceops`: `split_faces` (the face splitter the spike picks) and `draft` (`BRepOffsetAPI_DraftAngle`).

  `ops.extrude`/`ops.extrude_cut` take `taper=`; `ops.revolve_cut` and `ops.loft_cut` cut a tagged tool as `extrude_cut` does. `ops.fuse` keeps the edges a `Split` made (its coplanar merge would otherwise erase them). `ops.DERIVED_ROLES` registers the new derived roles. `evaluate` applies the four features, and `_flat_frame` knows a face `Draft` tilted.
- **Surfaces.** `tree`, `paths`, `measure_parse`, `kernel.measure_expr`, `kernel.query`, `actions`/`replies` (inspect) and `aicad.reference` learn the new features and `split.below[...]` paths.
- **Fixtures.** `examples/` is **not** rewritten here (M2c does it). The tapered bookshelf is the M2a fixture `tests/fixtures/projects/m2a_bookshelf`, edited in place. The M2b practice parts are a new fixture project, `tests/fixtures/projects/m2b_practice`, which M2c may copy into `examples/`.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. It covers:
- §1 (invariants 1, 3, 7);
- §3.1 (`assembly-feature` lists `Revolve`, `Loft`, `Split`, `Draft`);
- §3.4 (the operations table, Split and Draft, "a tapered leg is");
- §3.5 (patterns);
- §3.8 (the bookshelf's `Post`);
- §4.2 (`feature-failed`, `no-effect`, `not-planar`, `invalid-sketch`, `unknown-role` wordings);
- §5.2 ("Operation tags", "Split pieces", "Draft", "Scoped selectors", `DERIVED_ROLES`, the frames tables);
- §5.5 (the M2b causes);
- §6 (`aicad help features`, paths);
- §8.8 (the rows for `start`/`end`/`side[key]` of taper, `Revolve` and `Loft`; `Split` pieces; `Draft`), §8.9;
- §10 (the M2b row, its success criteria, and the M2a carry-overs into M2b).

Every `(M2 decision, confirmed 2026-09-28)` item is binding, and so is every `(M2 decision, 2026-09-29)` item.

**Evidence** (what M2b must fix):
- `docs/superpowers/practice/tier1/REPORT.md`: the gridfinity bin's square steps where the design has 45° chamfered steps; the control knob's ribs, which could not run down the barrel; "no sweep/loft/revolve".
- `docs/superpowers/practice/tier2/REPORT.md`: the pipe flange's straight hub where a slip-on flange has a tapered one; the picture frame's butt joints where the design has mitres, and its rails built as one part.
- `docs/superpowers/design-session-placement-briefing.md`, "Decisions": `Split` and `Draft` replace `Taper`; the tapered bookshelf leg.
- `docs/milestone-2a-spike.md`: the M2a spike's method and its OCCT findings (`MakeWire` copies edges; `Generated` faces can come back reversed; a cut tool's `start` is deleted).

**Plan style:** design briefs, as in M2a. Each task gives:
- **Files**;
- **Interfaces**: what it consumes from earlier tasks and what it produces, with exact names and signatures;
- **Design**;
- **Tests**.

The listed tests are the contract. The implementer writes them first (TDD), then the code, and implements **all** of them.

## Global Constraints

- **Inherited.** Everything in `.superpowers/sdd/m2a-constraints.md` still applies (and through it m1d, m1c, m1b and m1a). In particular:
  - Only `src/aicad/kernel/` imports OCP.
  - `aicad.errors`, `aicad.refs`, `aicad.core`, `aicad.diagnostics`, `aicad.catalog`, `aicad.profile`, `aicad.process`, `aicad.tree`, `aicad.paths`, `aicad.measure_parse`, `aicad.replies`, `aicad.client`, `aicad.mcp_server` and `aicad.reference` are pure Python. They never import OCP or `aicad.kernel`, and `tests/test_meta.py` enforces this.
  - Every exception raised by aicad code derives from `aicad.errors.AicadError`, including those for bad user input.
  - Error codes are kebab-case strings, and messages start with the path of the thing at fault.
  - Lengths shown to the user carry units (`2mm`); angles carry `deg`.
  - OCP 8 naming.
  - Compare faces with `IsSame`/`FaceKey`, never raw `hash()`.
  - Python 3.14: read class annotations with `annotationlib`/`inspect.get_annotations`.
  - Kernel ops never let a raw OCCT exception escape (`KernelOpError`), including history queries made after building.
  - Randomised sweeps use `random.Random(<fixed string seed>)`. The default Hypothesis profile is `ci` (derandomized); never register a profile named `"default"`.
  - Crash tests run in the normal suite (`aicad.worker.quiet_fatal_signals`); `uv run pytest -q` runs them, and so do fuzz tests in the `ci` profile.
- **Code sets.** M2b adds **no** diagnostic code. Every error it raises uses a code spec §4.2 already names: `feature-failed`, `no-effect`, `not-planar`, `invalid-sketch`, `invalid-size`, `unknown-role`, `bad-feature-args`, `reference-cardinality`, `unknown-reference`, `assembly-feature`, `needs-body`, `unit-mismatch`. The two meta-tests in `tests/test_meta.py` must pass unchanged.
- **Schema 1.** Every structured reply carries `"schema": 1`. The tree keys M2b adds are additive (spec §4.3): a new feature's node has the M2a keys (`type`, `roles`, `count` for a pattern), nothing renamed.
- **Serialize.** `serialize.FORMAT` stays 4: Split and Draft tags are sourced tags, which entries already store (a shell's `inner[...]`). A task that needs a new entry field bumps it to 5 and says why in its report.
- **Quantities in structured output** are `{"value": <float>, "unit": "mm"|"deg"|"mm2"|"mm3"|"g"}`. The text form shows `3mm`, `2deg`.
- **Source paths:** structured output keeps absolute paths. The text form shows paths relative to the **project root** everywhere.
- **Stdio MCP writes only protocol messages to stdout.** The MCP server process never imports OCP or `aicad.kernel`.
- **Binding M2 values** (spec §3, as in M2a): directions `"+x"` … `"-z"` or a non-zero 3-tuple; turns right-handed about n; `.on()` co-directed, a joint facing; pattern indices 0-based in list order; scoped selectors part-local, closest recorded normal within 45°, a tie or none `reference-cardinality`; joint and placement accuracy 1e-6 mm.
- **Binding M2b values** (spec §3.4, §5.2):
  - **`taper > 0` narrows toward `end`**; a taper that closes the section before `depth` is `feature-failed`, naming the depth at which it closes.
  - **`Revolve`** turns right-handed about its axis line: the sketch frame's `u` or `v` direction through the sketch origin shifted by `offset` along the perpendicular in-plane direction (M2 decision, 2026-09-29: Fusion-style axis line, so any sketch can be revolved); the sketch lies entirely on one side of that line (touching allowed), else `invalid-sketch`. `start` and `end` exist only when `angle < 360deg`.
  - **`Loft`** keys its sides only when every section has the same edge keys; otherwise its sides are only `side`, and `side[key]` is `unknown-role` saying why.
  - **`Split`** pieces are named relative to the splitting plane's n: `above` is the n side. The body's volume is unchanged.
  - **`Draft`**: a positive angle moves each face into the material, more with distance from the neutral plane on either side. A face parallel to the neutral plane is `feature-failed`. Drafted faces keep their tags and gain `<draft>.faces`. A tag whose every face was tilted drops its nominal frame and anchors at its centroid frame (not `missing-frame`); a tag with an undrafted face left keeps its frame.
- **Design against the M2a review findings.** Each was a real defect in M2a; every task's design and tests must rule it out for its own operation:
  1. **Silent wrong geometry from frames under turns.** Every new frame (a revolve axis, a loft section, a taper direction, a split plane, a neutral plane, a cap face's nominal frame) is computed from the feature's own placement frame, turn included, never from world axes. Each task tests its operation under a non-zero `turn` and a tilted frame against an oracle computed in the test.
  2. **Selectors retargeting after consumption.** A reference whose faces a later feature consumed, split or tilted resolves to the no-face error with its cause, or to all its pieces; it never falls through to another face. A scoped selector keeps choosing from the normals recorded when its feature was applied (`record_roles`).
  3. **Batched ops hiding per-instance diagnostics.** Where an operation acts on several faces or instances at once (a `Split` or `Draft` of several faces, a pattern of tapered extrudes or revolves), its error names the instance or face at fault (`plate.pins[2]`, `post.stock.side[+v]`), and the one-at-a-time route (`evaluate.BATCH_PATTERNS = False`) reports the same diagnostic as the batched route.
  4. **Pattern frames taken from instance 0.** Each instance of a pattern uses its own placement frame (its own axis, taper direction, neutral side); nothing is read from instance 0 for the others.
  5. **Quadratic OCP list iteration.** Every OCCT list (`Modified`, `Generated`, `GeneratedFace`, `Shapes`) is read through `aicad.kernel.history.shapes_of`, never by Python iteration; each operation that acts on many faces or instances (a tapered pattern, `Split`, `Draft`) has a guard test holding a 40-face or 40-instance case under a time bound.
  6. **Test oracles that share code with the implementation.** An oracle never calls the function under test or its helpers (`frames.*`, `sweeps.*`, `faceops.*`, `explain.*`, `evaluate._*`): expected volumes come from closed-form formulas (frustum, Pappus, prismatoid), expected normals from vector arithmetic written in the test, and a piece's side of a plane from its vertices (the implementation classifies by centroid).
- **Compatibility.** Every existing test and example keeps passing, with only these sanctioned edits:
  1. `tests/core/test_sketch.py::test_extrude_taper_arrives_in_m2b` is replaced by Task 2's taper validation tests;
  2. `tests/test_m2a_examples.py::test_mass_comes_from_pine_and_plywood`'s post volume becomes the tapered post's (Task 9), and the comment `# continuous posts: one Box each` in `test_the_bookshelf_is_an_assembly_of_posts_shelves_and_a_plywood_back` becomes `# continuous posts: one Extrude each, floor to top` (its assertions are unchanged and still hold);
  3. the README's generated "Features" section is regenerated (`tests/test_reference.py` pins it to `features_markdown()`);
  4. `tests/kernel/invariants.py`'s plane and frame invariants learn that a `Draft` step tilts the faces it names (Task 6).

  Nothing else in an existing test is edited. Old spellings keep building with `deprecated` warnings only.
- **TDD.** Write each task's tests first, watch them fail, then implement. The suite (`uv run pytest -q`, about 3.5 min, 2922 tests at the start) stays green after every task.
- Commit after each task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Spike — tapered prism, revolve, loft, split and draft histories (kill criterion)

**Files:**
- Create:
  - `src/aicad/kernel/sweeps.py` (`tapered_prism`, `revolve`, `loft`: history-tagging cores);
  - `src/aicad/kernel/faceops.py` (`split_faces`, `draft`: history-tagging cores);
  - `tests/kernel/test_m2b_spike.py` (the probes and pinned OCCT behaviours);
  - `tests/kernel/scenarios_m2b.py`, `tests/kernel/test_scenarios_m2b.py` (M0 scenarios 1–6 on every new role);
  - `docs/milestone-2b-spike.md` (the GO/NO-GO report).
- Modify:
  - `src/aicad/kernel/ops.py` (`DERIVED_ROLES` entries only);
  - `tests/kernel/test_derived_roles.py` (`_every_op()` and the public-op meta-test cover `sweeps` and `faceops`; `PRIMITIVE_ROLES` gains `tapered_prism`, `revolve`, `loft`).

**Interfaces:**
- *Consumes:* `kernel.sketch.SketchFace`/`sketch_face`, `ops._shape_or_raise`/`_kernel_errors`/`_require_positive`, `ops.cut`/`fuse`/`fillet`/`shell`, `history.propagate`/`shapes_of`, `faces.FaceKey`/`faces_of`, `frames.Frame`, `refs.faceset.FaceSet`.
- *Produces:*
  - `sweeps.tapered_prism(feature, sf: SketchFace, depth: float, taper: float, *, direction: int = 1, index: int | None = None) -> TaggedShape` (`taper` in degrees; `direction=-1` sweeps along −n, for a cut tool);
  - `sweeps.revolve(feature, sf: SketchFace, axis: str, angle: float, *, offset: float = 0.0, index: int | None = None) -> TaggedShape` (`axis` `"u"` or `"v"`, `offset` in mm across the axis in the sketch plane, `angle` in degrees, `0 < angle <= 360`);
  - `sweeps.loft(feature, sections: list[SketchFace], ruled: bool, *, keyed: bool) -> TaggedShape`;
  - `faceops.split_faces(target: TaggedShape, faces: list[tuple[str, FaceSet]], plane: Frame, feature) -> TaggedShape` (each entry is the label a message names and the faces of that ref);
  - `faceops.draft(target: TaggedShape, faces: list[tuple[str, FaceSet]], angle: float, neutral: Frame, feature) -> TaggedShape` (`angle` in degrees);
  - `ops.DERIVED_ROLES["revolve_cut"] == ops.DERIVED_ROLES["loft_cut"] == frozenset({"side", "start", "end"})`;
  - `ops.DERIVED_ROLES["split"] == frozenset({"below", "above"})`;
  - `ops.DERIVED_ROLES["draft"] == frozenset({"faces"})`;
  - the spike report, with the route chosen for each builder.

**Design:**
- **No geometric fallback.** Each core reads its roles from the builder's own history and raises `feature-failed` if the history leaves a face of the result unnamed, names one twice, or a keyed edge sweeps other than the expected number of faces, exactly as `ops._prism` does. A spike probe that would need geometric matching counts as a fallback case for the kill criterion. Every OCCT list is read with `history.shapes_of`.
- **`tapered_prism`.** Primary route: `LocOpe_DPrism(sf.face, depth, taper)` (spec §5.2): `FirstShape()` is `start`, `LastShape()` is `end`, and each keyed edge's `Shapes(edge)` (or `Generated(edge)`, whichever the probe finds complete) is `side[key]`. For a cut tool (`direction=-1`) the probe finds how DPrism sweeps along −n (a reversed face, or a negative height) and records it. **Fallback route**, used only if the primary route fails the kill criterion for a sketch kind: a ruled `BRepOffsetAPI_ThruSections` between the sketch wire and its inward offset (`BRepOffsetAPI_MakeOffset` by `depth · tan(taper)`, moved `depth` along n), each side named by `GeneratedFace(edge)` of the sketch's keyed edge. Either route is GO; the report records which one each kind uses.
- **`revolve`.** `BRepPrimAPI_MakeRevol(sf.face, gp_Ax1(axis point, frame.u | frame.v), radians(angle))`, the axis point being `frame.point(offset, 0)` for `axis="v"` and `frame.point(0, offset)` for `axis="u"`. `side[key]` is `Generated(edge)`. For `angle < 360`, `start` is `FirstShape()` and `end` `LastShape()`; for 360 they are not faces of the solid and are not tagged. An edge lying on the axis sweeps no face: the probe records what `Generated` returns for it (nothing, or a degenerate face that is not in the solid), and the core tags nothing for it.
- **`loft`.** `BRepOffsetAPI_ThruSections(True, ruled)` over the section wires in order. With `keyed=True` (every section has the same keys), `CheckCompatibility(False)`, so OCCT pairs the edges in the wires' own order, which `sketch_face` builds by key; the probe confirms that with `CheckCompatibility(True)` OCCT may shift a wire's start and so re-pair the keys. `start` is `FirstShape()`, `end` `LastShape()`. Sides: `GeneratedFace(edge)` of each keyed edge. The probe finds whether a ruled loft through k ≥ 3 sections needs the edge of every section but the last (one face per segment) and records it. With `keyed=False`, every generated face is tagged plain `side`.
- **`split_faces`.** Two candidate routes, both probed:
  - **A:** `BRepFeat_SplitShape` on the body, with, for each face, the section edges of that face and the plane (`BRepAlgoAPI_Section`) added by `Add(edge, face)`; pieces from `Modified(face)` (or the builder's `Left()`/`DirectLeft()` where `Modified` is incomplete).
  - **B:** `BRepAlgoAPI_Splitter` (the BOPAlgo splitter) per face with a large planar face on the plane as its tool, then the body rebuilt with the pieces (`BRepTools_ReShape`, its `History()`).

  The route that keeps the body one valid solid of unchanged volume and names every piece through history is chosen (spec §5.2 names `BOPAlgo_Splitter`; if A is chosen, Task 5 updates that sentence). Each piece keeps every tag of its source face and gains `Tag(feature, side)` and `Tag(feature, side, source=t)` for each tag `t` its source face carries, `side` being `"above"` when its centroid lies on the plane's n side, else `"below"`. The probe checks whether splitting several faces in one builder gives the same result as one face at a time, and whether a neighbouring face (sharing a split edge) is reported `Modified`.
- **`draft`.** `BRepOffsetAPI_DraftAngle(target.shape)`, `Add(face, gp_Dir(neutral.n), radians(a), gp_Pln(neutral.ax3()))` per face, then `Build()`. The probe finds, for a face on each side of the neutral plane, the OCCT angle sign and direction that move the face into the material (spec §3.4), and records them. Drafted faces and every neighbour they changed are carried by `propagate` over the builder's `Modified`/`IsDeleted`; each drafted face gains `Tag(feature, "faces")`.
- **What the spike must answer** (each a test in `test_m2b_spike.py` and a row in the report):
  1. `LocOpe_DPrism` history for the 5 sketch kinds (rect, circle, slot, hexagon from `points`, d_shape) × {add, frame turned 30°, tilted frame (n +x), taper +5°, taper −5°, cut blind, cut through}: `FirstShape`, `LastShape`, `Shapes`/`Generated` per key, named/solid counts; the fallback route for any kind that fails.
  2. `MakeRevol` history for polygon profiles: a rectangle with one edge on the axis (360° and 90°), a rectangle off the axis (a tube, 360°), a triangle touching the axis at one vertex (360°), each also in a frame turned 30° and a tilted frame.
  3. `ThruSections` history for rect → rect (2 sections, the second turned 30°), rect → rect → rect (3 sections, ruled and smooth), rect → circle, circle → circle, hexagon → hexagon; `CheckCompatibility` on and off; whether a 2-section non-ruled loft's sides are `Plane`s or B-splines (if B-splines, Task 4 builds every 2-section loft ruled, the same geometry); whether `BRepAlgoAPI_Check` reports the self-intersection of a keyed rect → rect loft turned 150°.
  4. Split, both routes, on: one side of a 30 × 20 × 10 rect extrude at z = 4; the two adjacent sides `side[+u]` and `side[+v]` of a 40 × 40 × 1600 post at z = 150 (the knee); a face with a hole (a top pierced by a through hole, split across the hole); a non-convex face (the top of an L-shaped `points` prism, split so one side has 2 pieces); a cylinder's curved side at mid-height; a plane that misses a face; a plane in the face's own plane.
  5. Draft on: one side of a box, neutral at its bottom edge, ±2°; a face the neutral plane crosses (mid-height); **the post foot: the two adjacent below-pieces of item 4, both in one `DraftAngle`, 2°, neutral the knee**; an oblique face (a side of a +5° tapered prism) drafted 2°; a face parallel to the neutral plane; an angle too steep for a neighbour (60° on the 30 × 20 × 10 box's `side[+u]`, neutral at its top edge). For each: `IsDone()`, `Status()`/`ProblematicShape()` on failure, validity, volume against the closed form, `Modified` of the drafted face and of each neighbour.
  6. **`MakeBox` against `MakePrism` for adds** (the M2a carry-over): the 40 × 40 × 1600 post built by `ops.extrude` (the `MakeBox` route) and by the prism route (`dataclasses.replace(sf, primitive=None)`), each then split at the knee and drafted as in item 5: `describe()` equal with canonical names.
  7. **Coplanar merge after a split:** after item 4's post split, a `fuse` of an unrelated boss on the post's `end`: are the split pieces merged back by `ShapeUpgrade_UnifySameDomain`? With `KeepShape(edge)` of each split edge, are they kept?
- **Scenarios** (`scenarios_m2b.py`, the template is `scenarios_m2.py`): M0 scenarios 1–6 (survive a cut, split, delete, merge, fillet, shell), written once in the role's own nominal or centroid frame, run on:
  - a +5° tapered rect prism's `end` and `side[+u]`, and a tapered circle's `side` (conical);
  - a 90° revolve's `start`, its planar `side[k]` (the annulus swept by an edge perpendicular to the axis) and its cylindrical `side[k]`;
  - a rect → rect loft's `end` and `side[+u]`;
  - a split piece `below(end)` of a box split across its `end`, and a drafted face (`draft.faces` of a box side drafted 3°).

  Each runs at the default dims and across 20 dimension sets (`random.Random("m2b-spike")`), asserting the resolution *and* the geometry (plane, normal, area; a curved role's axis and radius).
- **The spike report** (`docs/milestone-2b-spike.md`) records, as `docs/milestone-2a-spike.md` does: for each builder, sketch kind and role, whether it was tagged from history in every case; the route chosen for the taper and the split; the Draft sign convention found; items 6 and 7; the fallback count; GO or NO-GO, per builder.

**Kill criterion** (spec §10, M0's rule). Stop and report for review, and do not start Task 2, if any of these holds:
- a role of a builder (`start`, `end`, `side[key]`, a split piece, a drafted face) needs geometric matching instead of its builder's history in more than 2 of the (builder × sketch kind × scenario × sweep) cases;
- a cut through a tapered, revolved or lofted tool does not carry the tool's `side[key]`/`end` tags to its walls and floor through history;
- a split changes the body's volume (beyond 1e-9 relative) or leaves it other than one valid solid, on both routes;
- **the post foot:** `DraftAngle` cannot draft the two adjacent below-pieces to a valid solid whose volume is the closed form's (item 5), neither both in one builder nor one face per builder in sequence;
- item 6's descriptions differ beyond role names.

**What happens if it fails.** The report says which builder failed, how, and what was tried (the taper's ruled-loft route, the split's second route, the draft's one-face-at-a-time route). M2b stops. The report also lists which later tasks depend on the failed builder, so the review can re-scope rather than restart: Task 2 needs only the tapered prism, Task 3 the revolve, Task 4 the loft, Task 5 the split, and Tasks 6 and 9 the draft (and Task 9 the split). A NO-GO on the draft of the post foot also blocks spec §3.8's `Post`: its replacement is a spec decision for the user, not the implementer. Item 7 is not a kill condition: if `KeepShape` cannot keep the split edges, Task 5 designs around it and the report says how.

**Tests:**
- `tests/kernel/test_m2b_spike.py`: one test per question above, each asserting the finding the report records (so a kernel upgrade that changes it fails loudly). In particular:
  - **Tapered rect 30 × 20, depth 10, taper +5° (add):** `start` n −z at z = 0; `end` n +z at z = 10 with area (30 − 2·10·tan 5°)(20 − 2·10·tan 5°) = 28.2502 × 18.2502; `side[+u]` normal (cos 5°, 0, sin 5°) = (0.99619, 0, 0.08716); volume 5572.762 (the frustum closed form 30·20·10 − (30 + 20)·tan 5°·10² + (4/3)·tan² 5°·10³); with taper −5°, 6447.649.
  - **Tapered circle r = 10, depth 10, +5°:** `side` is one conical face; end radius 9.12511; volume 2874.754 (π·h/3·(R² + Rr + r²)).
  - **Revolve** of the points [(0, 0), (10, 0), (10, 20), (0, 20)] in the frame n −y, u +x, v +z, axis `"v"`: 360° is a cylinder of volume 6283.185 (π·10²·20); `side[0]` a disc at z = 0 (n −z), `side[1]` a cylinder r = 10, `side[2]` a disc at z = 20 (n +z), `side[3]` (on the axis) no face; no `start`/`end` tag. 90° has volume 1570.796, `start` n −y in the plane y = 0, `end` n −x in the plane x = 0. The tube [(5, 0), (10, 0), (10, 20), (5, 20)] has volume 4712.389 and `side[3]` a cylinder r = 5.
  - **Loft** rect 40 × 40 at z = 0 → rect 20 × 20 at z = 30: volume 28000 (prismatoid 30/6·(1600 + 4·900 + 400)); `side[+u]` normal (0.94868, 0, 0.31623); `start` n −z, `end` n +z.
  - **Split** of `side[+u]` of the 30 × 20 × 10 box at z = 4: `side[+u]` has 2 faces, areas 80 (below) and 120 (above), every vertex of the below piece at z ≤ 4 + 1e-9 and of the above piece at z ≥ 4 − 1e-9; volume 6000 exactly (1e-9 relative).
  - **The post foot:** post 40 × 40 × 1600, knee z = 150, both below-pieces drafted 2°: one valid solid; volume 2560000 − (40·150²·tan 2° − 150³·tan² 2°/3) = 2529943.200; the floor face spans x, y ∈ [−20, 14.76188] (−20 + 40 − 150·tan 2°); `side[+u]` has 2 faces (the upper still at x = 20).
- `tests/kernel/test_scenarios_m2b.py`: the scenarios above, parametrised over role × scenario × dimension set (M0's zero-silent-retargets rule).
- `tests/kernel/test_derived_roles.py`: `_every_op()` runs `tapered_prism`, `revolve` (360° and 90°), `loft` (keyed and not), `split_faces` and `draft`; the meta-test "every role is primitive or registered" passes, and the public-op meta-test covers `ops`, `sweeps` and `faceops`.

---

### Task 2: `Extrude(taper=)`, add and cut, and tapered patterns

**Files:**
- Create: `tests/kernel/test_taper.py`, `tests/kernel/test_fuzz_taper.py`.
- Modify:
  - `src/aicad/core/features.py` (`Extrude` accepts `taper`);
  - `src/aicad/core/sketch.py` (`Sketch.inradius()`);
  - `src/aicad/kernel/sketch.py` (`SketchFace.inradius`);
  - `src/aicad/kernel/sweeps.py` (`closing_depth`);
  - `src/aicad/kernel/ops.py` (`extrude(taper=)`, `extrude_cut(taper=)`);
  - `src/aicad/kernel/evaluate.py` (`_apply_extrude`, `_apply_batch` pass the taper);
  - `src/aicad/kernel/explain.py` (`explain_taper`);
  - `tests/core/test_sketch.py` (sanctioned edit 1);
  - `tests/kernel/test_fuzz_ops.py`, `tests/kernel/invariants.py` (op `"taper"`).

**Interfaces:**
- *Consumes:* Task 1's `sweeps.tapered_prism` and its route; M2a's `Extrude`, `_placed_frames`, `record_roles`, `_apply_batch`, `_require_each_effect`.
- *Produces:*
  - `Extrude(sketch, depth=None, taper=0*deg, cut=False)` with `Extrude.taper: float` (degrees);
  - `Sketch.inradius() -> float | None` (mm; None for a `points` polygon);
  - `SketchFace.inradius: float` (mm, always set: closed form, or computed in the kernel for a `points` polygon);
  - `sweeps.closing_depth(sf: SketchFace, taper: float) -> float | None` (mm; None when `taper <= 0`);
  - `ops.extrude(feature, sf, depth, *, index=None, taper=0.0) -> TaggedShape`;
  - `ops.extrude_cut(target, sf, depth, feature, *, index=None, taper=0.0) -> TaggedShape`;
  - `explain.explain_taper(sf: SketchFace, depth: float, taper: float) -> str | None`.

**Design:**
- **DSL.** `taper` is an angle (`unit-mismatch` otherwise), strictly between −90deg and 90deg (`bad-feature-args`: `Extrude taper must be between -90deg and 90deg, got 90deg`). `taper=0*deg` keeps every M2a route exactly (a rect or circle add is still `MakeBox`/`MakeCylinder`, so every M2a fingerprint is unchanged).
- **Inradius** (the half-width at which an inward taper closes the section): rect `min(du, dv)/2`; circle `r`; slot `width/2`; regular polygon `across_flats/2` (from `across_corners`: `across_corners/2 · cos(180deg/n)`); d_shape `across_flat/2`. For a `points` polygon the kernel finds it by bisection (to 1e-4 mm) on `BRepOffsetAPI_MakeOffset` of the sketch wire: an inward offset that leaves no wire is past it.
- **Closing.** With `taper > 0`, `closing_depth = inradius / tan(taper)`. An add whose `depth >= closing_depth`, or a blind cut likewise, is `feature-failed` before any geometry is built, with the §5.5 cause: `taper 10deg closes a 40mm section 113.4mm from its start; depth is 150mm` (the section is `2·inradius`; lengths as `{:.4g}mm`). A through cut (`depth=None`) builds its tool to the far side of the body's bounds along −n plus 1 mm; if the section closes before the far side of the body (the body's extent along −n from the sketch plane), it is `feature-failed`: `taper 20deg closes a 6mm section 8.242mm from its start; a through cut needs 26mm`.
- **Kernel.** `ops.extrude(..., taper)` with `taper != 0` calls `sweeps.tapered_prism` (never the primitive route); frames as for an untapered add: every planar side gets the face-frame rule's frame of its actual (tilted) face, and `_placed_frames` gives `end` the placement frame moved `depth` along n and `start` the placement frame `flipped()`, so a turned tapered feature's ends turn with it. `extrude_cut(..., taper)` sweeps the tool along −n from the sketch plane (`direction=-1`), so a positive taper narrows toward the floor (a drafted pocket); walls and floor are tagged and framed as the untapered cut's are (the floor's nominal frame is the sketch frame moved `depth` along −n).
- **Patterns.** A tapered pattern (`Sketch...at_each(poses)` or `.on(pattern)`) goes through `_apply_extrude` unchanged: each instance's tool is built in **its own** placement frame, and batching, the `invalid-solid` re-run one at a time, and per-instance `no-effect` apply as in M2a.
- **Selectors.** `record_roles` records each tapered side's tilted normal when the feature is applied; `pin.face("+x")` selects `side[+u]` of a tapered rect up to a 45° taper.

**Tests:**
- `tests/core/test_sketch.py` (sanctioned edit 1): `test_extrude_taper_arrives_in_m2b` is replaced by:
  - `Extrude(Sketch.rect(4*mm, 2*mm), 3*mm, taper=2*deg).taper == 2.0`;
  - `taper=2*mm` → `unit-mismatch`; `taper=90*deg` and `taper=-90*deg` → `bad-feature-args` with the message above;
  - `Sketch.rect(40*mm, 60*mm).inradius() == 20`, `Sketch.circle(5*mm).inradius() == 5`, `Sketch.slot(20*mm, 6*mm).inradius() == 3`, `Sketch.polygon(6, across_flats=10*mm).inradius() == 5`, `Sketch.d_shape(10*mm, 8*mm).inradius() == 4`, and a `points` polygon → None.
- `tests/kernel/test_taper.py` (the §8.8 `start`/`end`/`side[key]` row, taper):
  - the Task 1 numbers through the DSL (`Extrude(Sketch.rect(30*mm, 20*mm), 10*mm, taper=5*deg)` in a part): volume, `side[+u]` normal, `end` area; with −5°, the widening volume;
  - **frames:** `side[+u]`'s nominal frame n = (0.99619, 0, 0.08716) (vector arithmetic in the test); `end` n +z u +x v +y at z = 10; `start` n −z u −x v +y;
  - **under a turn:** the same extrude `.at(0*mm, 0*mm, turn=30*deg)` has `side[+u]` normal (cos 5°·cos 30°, cos 5°·sin 30°, sin 5°), and its `end` frame's u at 30°;
  - **tilted frame:** on `Datum.frame(normal="+x")`, `end` lies at x = 10 with n +x;
  - **closing:** `Extrude(Sketch.rect(40*mm, 60*mm), 150*mm, taper=10*deg)` → `feature-failed`, message and `cause` exactly `taper 10deg closes a 40mm section 113.4mm from its start; depth is 150mm`; depth 113*mm builds;
  - a hexagon `points` polygon of inradius 5 (computed in the test from its apothem) closes at `5/tan(taper)` within 1e-3 mm;
  - **cut:** `Extrude(Sketch.rect(10*mm, 6*mm).on(box.top), 4*mm, taper=5*deg, cut=True)` into the 30 × 20 × 10 box: volume 6000 − (10·6·4 − 16·tan 5°·16 + (4/3)·tan² 5°·64); floor at z = 6 with area (10 − 8·tan 5°)(6 − 8·tan 5°) and nominal frame origin (0, 0, 6); wall `side[+u]` leans into the pocket (normal (−cos 5°, 0, sin 5°)); no `start`;
  - **through cut** of a 20° circle r = 3 on a 26 mm-thick block → `feature-failed` with the through-cut message;
  - **selector:** `pin.face("+x")` is `side[+u]` for tapers of ±5°, ±30°, and `+44*deg`;
  - **patterns:** `Extrude(Sketch.circle(3*mm).on(plate.top).at_each(grid(3, 1, 10*mm, 0*mm)), 5*mm, taper=10*deg)` on a 40 × 20 × 5 plate: 3 instances, each `end` a circle of radius 2.11837 centred on its own pose; `describe()` equal with `evaluate.BATCH_PATTERNS` True and False; a polar pattern (`polar(4, 12*mm)`) of tapered rects has instance i's `side[+u]` horizontal component at 90°·i (each instance's own frame);
  - **per-instance diagnostic:** a tapered cut pattern whose instance 2 lies off the plate → `no-effect` at `plate.pins[2]`, the same on both routes;
  - **guard:** a 40-instance tapered pattern builds in under 5 s.
- `tests/kernel/test_fuzz_ops.py` + `invariants.py`: `op_choice` gains `"taper"` (an add or cut `extrude` of a random rect/circle/slot/hexagon with a random taper in [−15°, 15°], its depth kept below `closing_depth`). New invariant `assert_tapered_sides(result, sf, feature, taper)`: for each planar `side[k]`, both ends of sketch edge k lie on its face's plane (1e-6 mm) and its normal's component along the sketch frame's n equals `sin(taper)`, for an add side and a cut wall alike (a positive taper tilts both toward n; written in the test from the sketch edge's endpoints and the frame, not from `sweeps`).
- `tests/kernel/test_fuzz_taper.py` (Hypothesis, `ci`): random sketch kinds, sizes, depths, tapers in [−30°, 30°] and turns: either `feature-failed` whose message names the closing depth, which equals `inradius/tan(taper)` computed in the test, or a valid solid whose every face is tagged and whose volume equals the closed form for rect and circle (1e-7 relative).

---

### Task 3: `Revolve`, add and cut

**Files:**
- Create: `tests/core/test_revolve.py`, `tests/kernel/test_revolve.py`, `tests/kernel/test_fuzz_revolve.py`.
- Modify:
  - `src/aicad/core/features.py` (`Revolve`);
  - `src/aicad/core/sketch.py` (`Sketch.span`);
  - `src/aicad/core/part.py` (`_body_features()` adds `Revolve`);
  - `src/aicad/kernel/sweeps.py` (`cap_frame`, frames for `revolve`);
  - `src/aicad/kernel/ops.py` (`revolve_cut`);
  - `src/aicad/kernel/evaluate.py` (`_apply_revolve`; `_DERIVED_OPS`, `_derived_op`, `_why_no_face`);
  - `src/aicad/__init__.py` (`Revolve`);
  - `tests/kernel/test_fuzz_ops.py`, `tests/kernel/invariants.py` (op `"revolve"`).

**Interfaces:**
- *Consumes:* Task 1's `sweeps.revolve`; M2a's `Placeable`, `Sketch`, `placement_frame`, `instances`, `record_roles`, `_require_each_effect`.
- *Produces:*
  - `core.features.Revolve(sketch: Sketch, angle: Quantity = 360*deg, axis: str = "v", offset: Quantity = 0*mm, cut: bool = False)` with `ROLES = ("start", "end", "side")`, `Revolve.axis: str`, `Revolve.offset: float` (mm), `Revolve.angle: float` (deg), `Revolve.full: bool`, `.placement`, `.pattern_count`, `.side` (a `SideRef`), `_side(key, index)`, `role_names()`, `inputs()`;
  - `Sketch.span(axis: str) -> tuple[float, float]` (mm: the sketch's least and greatest coordinate across the line `axis`, i.e. along `v` for `axis="u"` and along `u` for `axis="v"`);
  - `sweeps.cap_frame(section: Frame, solid_on_plus_n: bool) -> Frame`;
  - `ops.revolve_cut(target: TaggedShape, sf: SketchFace | list[tuple[SketchFace, int | None]], axis: str, angle: float, feature, *, offset: float = 0.0, index: int | None = None) -> TaggedShape`;
  - `evaluate._apply_revolve(feature: Revolve, body, datums, roles) -> TaggedShape`.

**Design:**
- **DSL** (spec §3.4):
  - `sketch` a `Sketch` (`bad-feature-args` otherwise); `axis` `"u"` or `"v"` (`bad-feature-args`: `Revolve axis must be "u" or "v" (a direction of the sketch frame; move the line with offset=), got 'z'`); `offset` a length (`unit-mismatch` otherwise), any sign: the axis line runs along `axis` through the sketch origin shifted `offset` along the perpendicular in-plane direction (along u for `axis="v"`, along v for `axis="u"`), so `axis="v", offset=-12*mm` revolves a rect centred 12 mm off the axis into a ring, and the default `offset=0*mm` is the line through the origin; `angle` an angle in (0deg, 360deg]: zero or negative is `invalid-size`, above 360deg `bad-feature-args`; `cut` a bool. *(M2 decision, 2026-09-29: the axis is a line, Fusion-style, so any sketch can be revolved.)*
  - **One side of the axis.** From `Sketch.span(axis)` (pure) less `offset`: the sketch's extent across the axis line must satisfy `lo >= -1e-9` or `hi <= 1e-9`, else `invalid-sketch` at the sketch's line, naming both sides and the overlap: `knob.body: the sketch crosses its revolve axis (the line along v at u = -4mm): it spans u from -5mm to 5mm, 1mm on the -u side of the axis and 9mm on the +u side; a revolve sketch lies on one side of its axis, touching allowed (move the axis with offset=)`. Every sketch kind is accepted once it lies on one side.
  - **Roles.** `role_names()` is `["start", "end", "side[0]", …]` for a partial revolve and `["side[0]", …]` (or `["side"]` for a keyless sketch) for a full one. `revolve.start`/`.end` of a full revolve is `unknown-role` at record time: `knob.body has no face 'start': a full (360deg) Revolve has no start or end; faces: side, side[0..3]`.
- **Kernel.**
  - The axis is `frame.u` or `frame.v` through `frame.origin`, of the sketch's **own** placement frame (turn included).
  - **Frames.** Planar sides (swept by an edge perpendicular to the axis) get the face-frame rule's frame of their face, as extrude sides do. Caps follow the **cap-frame rule**, which Task 4 reuses: a cap's nominal frame is its section's frame, `flipped()` when the solid lies on that frame's +n side. `start`'s section frame is the sketch frame; `end`'s is the sketch frame rotated `angle` about the axis. So both caps turn with the feature. `cap_frame` decides the side from a point of the solid (the centroid of the swept face moved a small angle along the sweep, computed from the axis, never from world axes).
  - **An edge on the axis** sweeps no face. Its `side[key]` tag is recorded as known with no face (`last_change` is the revolve), so it resolves to an empty `FaceSet`, and `_why_no_face` reads `never produced (edge 3 lies on the revolve axis, so it sweeps no face)`.
  - **Cut** (`cut=True`): the tool is built as the add is, then `ops.cut`; `side[key]`, `start` and `end` of the tool become the groove's faces where they lie in material, and are derived (`DERIVED_ROLES["revolve_cut"]`, no nominal frame: centroid fallback). A cap (`start`, `end`) left with no face by the cut (it lay on the body's surface: the opening) is dropped from the history, as `extrude_cut`'s opening is (`ops._ceiling`), so it reads `never produced (the cap is the groove's opening, which has no face)`. A cut with no body is `needs-body`; a cut that misses is `no-effect` with the bounds cause.
- **Patterns.** A revolve's sketch may be placed `.at_each(poses)` or `.on(pattern)`: each instance revolves about **its own** instance frame's axis, tagged with its index. Adds and cuts batch as `_apply_extrude` does (`_batchable`, one boolean, per-instance `no-effect`, the `invalid-solid` re-run).
- **Selectors.** `record_roles` records each planar role's normal and each curved role as `"curved"` (they never match), so `body.face("+z")` of a vertical revolved knob selects its top disc `side[2]`.

**Tests:**
- `tests/core/test_revolve.py`:
  - **one side, `axis="v"`:** `Revolve(Sketch.rect(10*mm, 20*mm))` (offset 0) → `invalid-sketch`, `spans u from -5mm to 5mm, 5mm on the -u side of the axis and 5mm on the +u side`; `offset=-5*mm` (touching) records; `offset=-4*mm` → `invalid-sketch` naming `1mm on the -u side` and `9mm on the +u side`; `offset=6*mm` (wholly on the −u side) records;
  - **one side, `axis="u"`:** `Revolve(Sketch.rect(6*mm, 10*mm), axis="u", offset=12*mm)` (v from −5 to 5, all below the line at v = 12) records; `offset=3*mm` → `invalid-sketch` naming `8mm on the -v side` and `2mm on the +v side`; `Sketch.polygon(points=[(0,0),(10,0),(10,20),(0,20)])` with `axis="u"` (touching) records;
  - `offset=2*deg` → `unit-mismatch`;
  - `axis="z"` → `bad-feature-args`; `angle=0*deg` → `invalid-size`; `angle=400*deg` → `bad-feature-args`; `angle=2*mm` → `unit-mismatch`;
  - `role_names()` for 360deg (`["side[0]", "side[1]", "side[2]", "side[3]"]`) and 90deg (`["start", "end", "side[0]", …]`); `full.start` → `unknown-role` with the message above;
  - an `Assembly` recording a `Revolve` → `assembly-feature`.
- `tests/kernel/test_revolve.py` (the §8.8 row for `Revolve`):
  - a part with `self.axial = Datum.frame(normal="-y")` (n −y, u +x, v +z) and `self.body = Revolve(Sketch.polygon(points=[(0*mm, 0*mm), (10*mm, 0*mm), (10*mm, 20*mm), (0*mm, 20*mm)]).on(self.axial))`: the Task 1 numbers (volume 6283.185, the discs, the cylinder); `body.side[3]` resolves to 0 faces and `why_no_face` reads the on-axis message;
  - **a ring from an off-axis rect:** `Revolve(Sketch.rect(6*mm, 10*mm).on(self.axial), axis="v", offset=-12*mm)`: the rect spans 9..15 mm from the axis line x = −12 (the origin shifted along u), so the body is a ring about the vertical line x = −12, y = 0: volume π(15² − 9²)·10 = 4523.893 (in the test from the numbers), bounds x ∈ [−27, 3], y ∈ [−15, 15], z ∈ [−5, 5]; `side[+u]` the outer cylinder r = 15, `side[-u]` the inner r = 9, `side[+v]`/`side[-v]` the annular tops (n +z / −z);
  - **a knob body from a rect with `offset`:** `Revolve(Sketch.rect(15*mm, 16*mm).on(self.axial, offset=(7.5*mm, 8*mm)), offset=-7.5*mm)`: the axis line is x = 0 (the placed origin at x = 7.5, shifted −7.5 along u); a cylinder r = 15, z ∈ [0, 16], volume π·15²·16 = 11309.734; `side[-u]` lies on the axis and resolves to 0 faces with the on-axis reason; `side[+v]` the top disc (n +z);
  - **90°:** volume 1570.796; `start` nominal frame n −y u +x v +z at y = 0; `end` nominal frame n −x u −y v +z at x = 0 (the cap-frame rule, checked against vectors written in the test);
  - **under a turn:** `.on(self.axial, turn=90*deg)` turns the axis to −x (u → +z, v → −x): the cylinder's bounds are x ∈ [−20, 0], y, z ∈ [−10, 10];
  - **tilted frame:** on `Datum.frame(normal="+z")` with axis `"v"` (+y), the body is a cylinder along +y;
  - **cut:** a 360° groove `Revolve(Sketch.polygon(points=[(8,4),(10,4),(10,6),(8,6)]).on(self.axial), cut=True)` in the r = 10 cylinder: volume 6283.185 − π(10² − 8²)·2; `groove.side[0]`, `side[1]`… tagged; a groove off the body → `no-effect`;
  - **patterns:** `Revolve(Sketch.polygon(points=[(0,0),(3,0),(3,5),(0,5)]).on(self.axial).at_each([Pose(-10*mm, 0*mm), Pose(10*mm, 0*mm, turn=90*deg)]))`: instance 0 is a cylinder with bounds x ∈ [−13, −7], y ∈ [−3, 3], z ∈ [0, 5]; instance 1, turned, has its axis along −x through (10, 0, 0): bounds x ∈ [5, 10], y, z ∈ [−3, 3] (its own frame, not instance 0's); `describe()` equal with `BATCH_PATTERNS` True and False; the same pattern of `Sketch.rect(3*mm, 5*mm)` with `offset=-1.5*mm` (each instance's axis line its own frame's v shifted −1.5 along its own u) gives instance 1's axis along −x through (10, 0, −1.5) (shifted −1.5 along its own turned u, +z): bounds x ∈ [7.5, 12.5], y ∈ [−3, 3], z ∈ [−4.5, 1.5] (each instance's own axis, never instance 0's);
  - **selector:** `body.face("+z")` is `side[2]`; `body.face("+x")` → `reference-cardinality` (only curved roles near +x);
  - **scenarios:** the Task 1 revolve scenarios through the DSL at the default dims (survive a cut, split, delete, merge, fillet, shell);
  - **sweep:** across 20 profile sets (`random.Random("m2b-revolve")`, radii and heights), each `side[k]` keeps its surface kind and radius or plane (zero silent retargets).
- `tests/kernel/test_fuzz_ops.py` + `invariants.py`: `op_choice` gains `"revolve"` (a partial or full revolve of a random 3–5-point profile touching the axis, or of a random rect with an `offset` that puts it on one side, on a random planar face's frame, fused). New invariant `assert_revolved_sides(result, sf, feature, axis, offset, angle)`: every vertex of each `side[k]` face, rotated back about the axis into the sketch plane (Rodrigues' formula in the test), lies on the line of sketch edge k (1e-6 mm).
- `tests/kernel/test_fuzz_revolve.py` (Hypothesis, `ci`): random profiles on one side of the axis, random angles in (0, 360], random turns: valid solid, every face tagged, volume equals Pappus (area × centroid distance × angle, computed in the test from the points).

---

### Task 4: `Loft`, add and cut

**Files:**
- Create: `tests/core/test_loft.py`, `tests/kernel/test_loft.py`, `tests/kernel/test_fuzz_loft.py`.
- Modify:
  - `src/aicad/core/features.py` (`Loft`);
  - `src/aicad/core/part.py` (`_body_features()` adds `Loft`);
  - `src/aicad/kernel/sweeps.py` (`check_sections`, frames for `loft`);
  - `src/aicad/kernel/ops.py` (`loft_cut`);
  - `src/aicad/kernel/evaluate.py` (`_apply_loft`; `_DERIVED_OPS`);
  - `src/aicad/kernel/explain.py` (`explain_loft`);
  - `src/aicad/__init__.py` (`Loft`);
  - `tests/kernel/test_fuzz_ops.py`, `tests/kernel/invariants.py` (op `"loft"`).

**Interfaces:**
- *Consumes:* Task 1's `sweeps.loft`; Task 3's `sweeps.cap_frame`; M2a's `placement_frame`, `Sketch`, `frame_refs`.
- *Produces:*
  - `core.features.Loft(sections: list[Sketch], ruled: bool = False, cut: bool = False)` with `ROLES = ("start", "end", "side")`, `Loft.sections: tuple[Sketch, ...]`, `Loft.keyed: bool`, `.side` (a `SideRef`), `_side(key, index)`, `role_names()`, `inputs()`;
  - `sweeps.check_sections(feature, sections: list[SketchFace]) -> None` (raises `KernelOpError` `feature-failed` with the §5.5 cause);
  - `ops.loft_cut(target: TaggedShape, sections: list[SketchFace], ruled: bool, feature, *, keyed: bool) -> TaggedShape`;
  - `explain.explain_loft(sections: list[SketchFace]) -> str | None`;
  - `evaluate._apply_loft(feature: Loft, body, datums, roles) -> TaggedShape`.

**Design:**
- **DSL** (spec §3.4):
  - `sections` is a list of at least 2 `Sketch`es, else `bad-feature-args` (`a Loft needs at least 2 sections, got 1`; a non-`Sketch` item: `Loft section 1 must be a Sketch, got a Box`).
  - Each section is placed with `.on()`/`.at()` (unplaced: the owner's origin). A section placed `.at_each()` or `.on(pattern)` is `bad-feature-args`: `a Loft section is one placed sketch; to repeat a loft, put it in a Part and pattern the part (Part(...).at_each(poses))`. A Loft is therefore never a feature pattern; its repetition is a part pattern (M2a Task 8), whose one body is built once.
  - `keyed` is True when every section has the same `keys` (by value and type; a circle's `()` counts as a key set, so circle → circle is keyed with plain `side`).
  - `role_names()`: `["start", "end", "side[+u]", …]` when keyed with keys, else `["start", "end", "side"]`. `loft.side["+u"]` of an unkeyed loft is `unknown-role`: `tray.transition.side has no key '+u': its sections have different keys (section 0 rect: +u, -u, +v, -v; section 1 circle: none), so its sides are only side`.
  - `inputs()` is every section's placement refs, so the timeline and encapsulation checks apply to each.
- **Kernel.**
  - Each section's face is built in **its own** placement frame (`placement_frame`, turn included).
  - `check_sections` runs before the builder: two sections in one plane (origins' separation along n under 1e-6 mm with parallel normals) or two sections whose faces touch or cross (`BRepExtrema_DistShapeShape` under 1e-6 mm) are `feature-failed`, with the §5.5 cause naming both: `loft sections 0 and 1 share a plane` / `loft sections 1 and 2 cross`.
  - A 2-section loft is built ruled when the spike found non-ruled 2-section sides are B-splines (same geometry, planar sides).
  - After building, `BRepAlgoAPI_Check` for self-intersection (the spike's item 3); a loft whose sides cross each other is `feature-failed`: `loft sides cross each other between sections 0 and 1 (a keyed loft pairs each key's edges: turn the sections less, or use sketches with different keys)`. So a twisted loft is never silently a self-intersecting solid.
  - **Frames.** `start` and `end` follow the cap-frame rule (Task 3): the first or last section's frame, `flipped()` when the loft lies on its +n side. Planar sides get the face-frame rule's frame of their face.
  - **Cut** (`cut=True`): the tool is the loft, cut with `ops.cut`; its faces are derived (`DERIVED_ROLES["loft_cut"]`): walls `side[key]`, `start` and `end` only where they lie in material, no nominal frames. A cap left with no face (the opening) is dropped from the history as a revolve cut's is (Task 3).

**Tests:**
- `tests/core/test_loft.py`:
  - `Loft([Sketch.rect(4*mm, 4*mm)])` → `bad-feature-args` with the message; `Loft([Sketch.rect(...), Box(...)])` → `bad-feature-args`;
  - a section `.at_each([...])` → `bad-feature-args` with the message above; a section `.on(levels)` (a datum pattern) → the same;
  - `keyed` and `role_names()` for rect → rect, rect → circle, circle → circle, hexagon → hexagon;
  - `side["+u"]` of rect → circle → `unknown-role` with the message above;
  - an `Assembly` recording a `Loft` → `assembly-feature`.
- `tests/kernel/test_loft.py` (the §8.8 row for `Loft`):
  - **rect → rect:** `Loft([Sketch.rect(40*mm, 40*mm), Sketch.rect(20*mm, 20*mm).at(0*mm, 0*mm, 30*mm)])`: volume 28000; `side[+u]` nominal n (0.94868, 0, 0.31623); `start` nominal frame n −z u −x v +y at z = 0; `end` n +z u +x v +y at z = 30;
  - **keyed under a turn:** the second section `.at(0*mm, 0*mm, 30*mm, turn=30*deg)`: `side[+u]` is the face joining the first section's +u edge (x = 20 at z = 0) to the second's +u edge (its midpoint at (10 cos 30°, 10 sin 30°, 30)); both points lie on the face (1e-6 mm, point classification in the test);
  - **rect → circle:** `side` covers every lateral face; `side["+u"]` → `unknown-role`;
  - **3 sections, ruled:** rect 40 → rect 30 at z = 20 → rect 40 at z = 40: `side[+u]` resolves to 2 faces (one per segment), volume = the sum of the two prismatoids;
  - **tilted sections:** sections on `Datum.frame(normal="+x")` and 30 mm along it: `end` lies at x = 30 with n +x;
  - **errors:** two sections in one plane → `feature-failed` with `loft sections 0 and 1 share a plane`; sections crossing (the second tilted through the first) → `loft sections 0 and 1 cross`; a keyed rect → rect turned 150° → `feature-failed` with `loft sides cross each other`;
  - **cut:** `Loft([Sketch.rect(20*mm, 20*mm).on(block.top), Sketch.rect(10*mm, 10*mm).on(block.top, lift=-10*mm)], cut=True)` into a 40 × 40 × 20 block: volume 32000 − 10/6·(400 + 4·225 + 100); walls `side[±u]`, `side[±v]` tagged; the floor `end` one face at z = 10; `start` (the opening) → `never produced`;
  - **part pattern:** an `Assembly` with `Funnel().at_each([Pose(0*mm, 0*mm), Pose(50*mm, 0*mm)])`, `Funnel` holding one `Loft`: 2 instances; in the first cached build `funnels[0]` is a miss and `funnels[1]` a hit; instance 1's bounds are instance 0's offset by 50 mm;
  - **selector:** `transition.face("-z")` is `start`; `face("+x")` of rect → rect is `side[+u]`;
  - **sweep:** across 20 size sets (`random.Random("m2b-loft")`), each keyed `side[k]` is the face whose outward normal is the key's direction (its normal's horizontal part along ±u/±v of the first section's frame, from the test's own vectors).
- `tests/kernel/test_fuzz_ops.py` + `invariants.py`: `op_choice` gains `"loft"` (rect → rect or rect → circle from a random planar face outward, fused). New invariant `assert_loft_caps(result, feature, first, last)`: `start` lies on the first section's plane and `end` on the last's (1e-6 mm), each facing away from the solid.
- `tests/kernel/test_fuzz_loft.py` (Hypothesis, `ci`): random rect → rect lofts with random sizes, heights and turns up to 60°: a valid solid with volume equal to the prismatoid for untwisted ones (1e-7 relative), or a clean `feature-failed`.

---

### Task 5: `Split` and its pieces

**Files:**
- Create: `tests/core/test_split.py`, `tests/kernel/test_split.py`, `tests/kernel/test_fuzz_split.py`.
- Modify:
  - `src/aicad/core/features.py` (`Split`);
  - `src/aicad/core/graph.py` (`PieceRef`);
  - `src/aicad/core/part.py` (`_body_features()` adds `Split`);
  - `src/aicad/refs/tags.py` (`Tag.matches`: a query's source matches as a query);
  - `src/aicad/kernel/faceops.py` (`split_faces` hardened);
  - `src/aicad/kernel/ops.py` (`fuse` keeps split edges: `_kept_edges`);
  - `src/aicad/kernel/evaluate.py` (`_apply` for `Split`; `_DERIVED_OPS`; `_why_no_face` for pieces);
  - `src/aicad/kernel/explain.py` (`explain_split_miss`);
  - `src/aicad/paths.py` (`_DERIVED` gains `(Split, {"below": 1, "above": 1})`);
  - `src/aicad/__init__.py` (`Split`);
  - `tests/refs/test_tags.py`;
  - `tests/kernel/test_fuzz_ops.py`, `tests/kernel/invariants.py` (op `"split"`);
  - spec §5.2 ("Split pieces": the builder the spike chose; the plain tag), §3.4 (`Split` of a curved face).

**Interfaces:**
- *Consumes:* Task 1's `faceops.split_faces` and chosen route; M2a's `frame_refs`, `_flat_frame_on`, `concrete_ref`, `record_roles`, `resolve`.
- *Produces:*
  - `core.features.Split(faces: Ref | list[Ref], at: FrameRef)` with `ROLES = ("below", "above")`, `Split.faces: tuple[Ref, ...]`, `Split.at`, `inputs()`;
  - `Split.below` and `Split.above`: `PieceRef`s;
  - `core.graph.PieceRef(Ref)` with `__call__(ref: Ref) -> Ref` (`split.below(ref)` is `Ref(split, "below", ref)`);
  - `Tag.matches(concrete)`: a query tag's `source` matches `concrete.source` as a query too (element-wise for a pair);
  - `ops._kept_edges(table: TagTable, shape) -> list[TopoDS_Edge]`;
  - `explain.explain_split_miss(face, plane: Frame) -> str`.

**Design:**
- **DSL** (spec §3.4):
  - `faces` is a face ref (a set ref splits every face it names), or a list of them, or a pattern's set role (`standoffs.side`); anything else is `bad-feature-args` (`_face_refs`).
  - `at` is a `Datum`, a `DatumRef`, an origin, or one planar face ref (its nominal frame). A datum pattern or a list is `bad-feature-args` (`Split at= needs one plane; got 5 frames: use levels[i]`), as `Datum.offset(levels, h)` is (M2 decision, 2026-09-29).
  - `inputs()` is the faces' refs plus `at`'s, so the timeline and encapsulation checks apply.
  - `split.below` / `split.above` is the set of every piece on that side (the plain tag `Tag(split, "below")`); `split.below(ref)` the pieces of `ref` (`Tag(split, "below", source=ref.tag)`).
- **Pieces carry a plain tag and a sourced tag.** Each piece gains `Tag(split, side)` and `Tag(split, side, source=t)` for every tag `t` its source face carries, as a shell's inner face gains `inner[t]` for every tag of its outer face. The plain tag is what `split.below` names (a fillet's faces carry `faces` beside `face[a, b]` for the same reason). Resolved in this plan: spec §5.2 names only the sourced tag.
- **Source matching as a query.** `Tag.matches` treats a query's `source` as a query: `split.below(post.stock.side)` (a set ref, `key=None`) names the pieces of every side, and `split.below(standoffs.side)` (`index=None`) the pieces of every instance. A concrete source still matches only itself. As a consequence, `shell.inner(box.side)` now names the inner faces of every side, where it named none before (no existing test relies on the old behaviour; spec §5.2 gets one sentence).
- **Kernel** (`split_faces`):
  - Each named face is split by the plane of `at`, by the route the spike chose; the pieces are read from its history, never matched by geometry.
  - The body's geometry is unchanged: its volume is checked (1e-9 relative) and a change is `feature-failed` (a kernel bug, never silent).
  - A face may be planar or curved (a cylinder's side splits into two bands); only `at` must be planar (`not-planar` otherwise).
  - **No effect, per face** (spec §3.4, §5.5): every face of every named ref must be crossed by the plane (points strictly on both sides beyond 1e-6 mm). Every face that is not is listed, each by its ref's label and instance, in one `no-effect`: `post.split: post.knee misses post.stock.end (the face lies 1450mm above the plane)`, several joined by `; `. A face lying in the plane reads `(the face lies in the plane)`.
  - Pieces are derived faces with no nominal frame. The source tags keep their frames: `stock.side[+u]` still has its nominal frame, now over 2 faces.
- **Split edges survive later fuses.** `ops.fuse`'s coplanar merge (`ShapeUpgrade_UnifySameDomain`) would join a face's below and above pieces again. `fuse` passes it `KeepShape(edge)` for every edge `_kept_edges` finds: an edge shared by a face carrying `Tag(s, "below", …)` and a face carrying `Tag(s, "above", …)` of the same split `s`. If the spike found `KeepShape` unreliable, `fuse` instead skips the merge for faces carrying split tags; the report of this task says which.
- **`why_no_face`** for a piece: `split.below(ref)` whose source was never split reads `never produced (post.split splits post.stock.side[+u] and post.stock.side[+v]; post.stock.end is not among them)`; a piece a later feature consumed reads the M2a `consumed by a later feature, <feature>` wording.
- **Selectors.** `record_roles` records `below` and `above` (plain tags) with their shared normal, `"several normals"` or `"curved"`, so `split.face(d)` follows the ordinary rule: for the post, below and above both have several normals, and `post.split.face("+x")` is `reference-cardinality`. A selector as a source works as in M2a: `split.below(post.stock.face("+x"))` is the below piece of `side[+u]`.
- **Paths.** `post.split.below`, `post.split.above`, `post.split.below[post.stock.side[+u]]` (sources are full paths, as `shell.inner[...]`'s are).

**Tests:**
- `tests/refs/test_tags.py`:
  - `Tag(s, "below", source=Tag(f, "side")).matches(Tag(s, "below", source=Tag(f, "side", key="+u")))`;
  - `not Tag(s, "below", source=Tag(f, "side", key="+u")).matches(Tag(s, "below", source=Tag(f, "side", key="-u")))`;
  - `Tag(s, "below", source=Tag(f, "top")).matches(Tag(s, "below", source=Tag(f, "top", index=2)))`;
  - `Tag(s, "below")` does **not** match a sourced piece tag (the plain tag is its own tag on the face).
- `tests/core/test_split.py`:
  - `Split(self.base.side["+u"], at=self.levels)` → `bad-feature-args` with the message above; `at=` a Box → `bad-feature-args`; a later feature's face → `timeline-order`; a child's face → `encapsulation`;
  - `split.below(ref)` is a `Ref` whose tag has `source=ref.tag`; `split.below` is a `PieceRef` whose tag has no source;
  - an `Assembly` recording a `Split` → `assembly-feature`.
- `tests/kernel/test_split.py` (the §8.8 `Split` pieces row):
  - **one face:** a 30 × 20 × 10 rect extrude, `Split(self.body.side["+u"], at=Datum.offset(self.origin, 4*mm))`: `body.side[+u]` has 2 faces; `split.below(body.side["+u"])` one face of area 80 whose every vertex has z ≤ 4 + 1e-9; `split.above(...)` area 120, every vertex z ≥ 4 − 1e-9; `split.below` = 1 face; volume 6000 (1e-9 relative); `body.side[+u]`'s nominal frame is unchanged (n +x at x = 15, z = 5);
  - **sweep of datum heights:** 20 heights in (0.1, 9.9) mm (`random.Random("m2b-split")`): below and above lie on their sides (by vertices), their areas are 20·h and 20·(10 − h), the source resolves to both;
  - **the post:** `Split([stock.side["+u"], stock.side["+v"]], at=knee)` on 40 × 40 × 1600, knee 150: `split.below` 2 faces, `split.above` 2 faces, `split.below(stock.side)` 2 faces (source as a query), `split.below(stock.side["-u"])` → no face with the `never produced (... not among them)` reason;
  - **misses, per face:** `Split([body.side["+u"], body.end], at=Datum.offset(origin, 4*mm))` → `no-effect` naming only `body.end` with `(the face lies 6mm above the plane)`; with two missed faces, both are named;
  - **in the plane:** splitting `body.end` at `Datum.offset(origin, 10*mm)` → `no-effect` `(the face lies in the plane)`;
  - **tilted and turned plane:** at `Datum.frame(at=(0*mm, 0*mm, 5*mm), normal=(1, 0, 1))`, `body.side[-v]` splits into pieces classified by the datum's own n (vertex test with the tilted normal written in the test); the same box placed `.at(0*mm, 0*mm, turn=30*deg)` in a turned part gives the same pieces relative to the part;
  - **a curved face:** a cylinder's `side` split at mid-height: 2 cylindrical bands, each half the lateral area;
  - **a face with a hole:** the `end` of a block with a through hole, split through the hole's centre: `below` and `above` each one face (area checked in the test);
  - **a non-convex face:** the `end` of an L-shaped `points` prism split so that one side has 2 pieces: `split.above(body.end)` resolves to 2 faces (the set says so, spec §3.4);
  - **pattern:** on a 60 × 20 × 5 plate, four blocks `a`, `b`, `c`, `d`, and `self.standoffs = Cylinder(2*mm, 6*mm).on([self.a.top, self.b.top, self.c.top, self.d.top])`. With every block 10 mm tall (tops at z = 15) and `Split(self.standoffs.side, at=Datum.offset(self.origin, 18*mm))`: `split.below(standoffs.side)` 4 faces (a source query over the instances), `split.below(standoffs[2].side)` 1 face, on standoff 2. With `c` 20 mm tall (its standoff spans z 25..31): `no-effect` naming `standoffs[2].side` alone, `(the face lies 7mm above the plane)`;
  - **later fuse keeps the pieces:** after the one-face split, `Box(...).on(body.end)` fused on top: `split.below(body.side["+u"])` still one face of area 80, `body.side[+u]` still 2 faces;
  - **consumed piece:** a later `Extrude(..., cut=True)` removing the whole below piece: `split.below(body.side["+u"])` → no face, `consumed by a later feature, <cut>`; `split.above(...)` still its one face (never retargeted to the other);
  - **selectors:** `split.face("+x")` of the one-face split → `reference-cardinality` naming `below (+x)` and `above (+x)` as a tie; `split.below(body.face("+x"))` is the below piece; `.on(body.face("+x"))` after the split → `reference-cardinality` (2 faces), never one piece;
  - **scenarios:** the Task 1 split-piece scenarios through the DSL;
  - **guard:** splitting every side of a 40-sided `Sketch.polygon(40, across_flats=50*mm)` prism at mid-height builds in under 5 s.
- `tests/kernel/test_fuzz_ops.py` + `invariants.py`: `op_choice` gains `"split"` (random planar or curved faces, split by a plane through a random interior point of one of them, perpendicular to it). New invariants: `assert_split_volume(before, after)` (unchanged, 1e-9 relative); `assert_pieces_on_their_side(result, feature, plane)` (every vertex of a `below` piece has signed distance ≤ 1e-6 mm, of an `above` piece ≥ −1e-6 mm, the distance written in the test); `assert_pieces_cover_source(before, result, feature)` (each source face's area equals the sum of its pieces').
- `tests/kernel/test_fuzz_split.py` (Hypothesis, `ci`): random boxes, faces and plane heights, including heights that miss: either `no-effect` naming exactly the faces the plane misses (computed in the test from each face's vertex span), or the invariants above.

---

### Task 6: `Draft`, and nominal against current normals

**Files:**
- Create: `tests/core/test_draft.py`, `tests/kernel/test_draft.py`, `tests/kernel/test_draft_frames.py`, `tests/kernel/test_fuzz_draft.py`.
- Modify:
  - `src/aicad/core/features.py` (`Draft`);
  - `src/aicad/core/part.py` (`_body_features()` adds `Draft`);
  - `src/aicad/kernel/faceops.py` (`draft` hardened: sign rule, crossing faces, frames);
  - `src/aicad/kernel/evaluate.py` (`_apply` for `Draft`; `_DERIVED_OPS`; `_is_tilted`; `_flat_frame` uses it);
  - `src/aicad/kernel/explain.py` (`explain_draft`);
  - `src/aicad/__init__.py` (`Draft`);
  - `tests/kernel/invariants.py` (sanctioned edit 4), `tests/kernel/test_fuzz_ops.py` (op `"draft"`);
  - spec §3.4 (a face the neutral plane crosses), §5.2 (how a tilted tag is recognised).

**Interfaces:**
- *Consumes:* Task 1's `faceops.draft` and its sign convention; Task 5's `Split`, `PieceRef`, source matching; M2a's `_flat_frame`, `record_roles`, `concrete_ref`, `_nonempty`.
- *Produces:*
  - `core.features.Draft(faces: Ref | list[Ref], angle: Quantity, neutral: FrameRef)` with `ROLES = ("faces",)`, `Draft.angle: float` (deg), `inputs()`;
  - `evaluate._is_tilted(tagged: TaggedShape, tag: Tag) -> bool`;
  - `explain.explain_draft(target: TaggedShape, face, neutral: Frame, angle: float) -> str | None`.

**Design:**
- **DSL** (spec §3.4): `faces` as `Split`'s; `angle` an angle (`unit-mismatch` otherwise) with `|angle| < 90deg` (`bad-feature-args` otherwise: `Draft angle must be between -90deg and 90deg, got 95deg`); `angle == 0` is `no-effect` at evaluation (`post.draft: a 0deg draft changes nothing`), as every feature that changes nothing is; `neutral` as `Split`'s `at` (one plane; a pattern is `bad-feature-args`).
- **The rule, per face** (spec §3.4, M2 decision confirmed 2026-09-28). For each planar face, the tilt axis is the line where its plane meets the neutral plane. A positive angle moves the face into the material, more with distance from the neutral plane, on whichever side of it the face lies (its side taken from its vertices). The kernel translates this into the OCCT angle and direction the spike found for that side; the face turns by `angle` from its current plane (an oblique face, such as a tapered side, is tilted by `angle` more, not set to `angle` from the pull direction).
- **Errors** (spec §4.2, §5.5), each naming the face at fault by its ref's label (and instance), never only the first face or the feature:
  - a curved face → `not-planar`;
  - a face parallel to the neutral plane (normals within 1e-9 rad) → `feature-failed`: `post.draft: post.stock.end is parallel to the neutral plane post.knee, so it has no line to tilt about`;
  - **a face the neutral plane crosses** (vertices strictly on both sides beyond 1e-6 mm) → `feature-failed`: `post.draft: post.knee crosses post.stock.side[+u]; a draft narrows away from the neutral plane on both sides, which one face cannot do: Split it at post.knee first and draft the pieces`. Resolved in this plan (spec §3.4 gets the sentence): such a face cannot follow the rule, and choosing a side for it would be a silent geometric choice (invariant 7);
  - an angle the neighbours cannot follow (the builder fails, or the result is invalid) → `feature-failed` with the §5.5 cause naming the face OCCT reports as problematic (`ProblematicShape()`) and its neighbour: `draft 60deg failed: post.stock.side[+u] cannot tilt 60deg; its neighbour post.stock.end would have to shrink past zero`;
  - a face ref with no faces → `reference-cardinality` (`_nonempty`).
- **Tags and frames** (spec §5.2):
  - drafted faces keep every tag (through `Modified`) and gain `Tag(draft, "faces")`; neighbours the draft trimmed keep theirs;
  - a primitive tag whose **every** face was drafted drops its nominal frame; a tag with an undrafted face left keeps its frame;
  - `_is_tilted(tagged, tag)`: `tag` has no nominal frame and every face carrying it also carries some `Tag(<Draft>, "faces")`. `_flat_frame` treats such a tag as it treats a derived one (centroid frame), never `missing-frame`. The marker is in the tag table itself, so a cache round trip keeps it with no new entry field.
- **Nominal against current normals** (the M2a carry-over). With `Draft`, a face's current plane can differ from its nominal frame, so the tests below show which one each consumer reads:
  - a scoped selector reads the normal recorded when its feature was applied (`record_roles`), never the current one;
  - a partially drafted tag keeps its nominal frame, which `inspect` shows over its 2 faces; a placement or datum on it needs one face and is `reference-cardinality`;
  - a fully drafted tag has no nominal frame, so a placement or datum on it reads its current plane, as spec §5.2 says;
  - a datum taken before the draft is frozen (spec §5.2) and does not tilt.
- **Selectors on drafted faces.** `draft.face(d)` follows the ordinary rule on the `faces` role: one drafted face gives its (tilted) normal; the post's two give `"several normals"`, so `post.draft.face("+x")` is `reference-cardinality` and the message points at the source feature: `select on post.stock (post.stock.face("+x")) or a piece (post.split.below(post.stock.face("+x")))`.
- **Invariants** (sanctioned edit 4): `assert_planes_preserved` and `assert_nominal_frames_preserved` exempt, for a `draft` step, the faces carrying that step's `faces` tag and the frames of fully tilted tags; everything else must still keep its plane and frame.

**Tests:**
- `tests/core/test_draft.py`: `angle=95*deg` → `bad-feature-args`; `angle=2*mm` → `unit-mismatch`; `neutral=self.levels` → `bad-feature-args`; an `Assembly` recording a `Draft` → `assembly-feature`.
- `tests/kernel/test_draft.py` (the §8.8 `Draft` row):
  - **the post** (40 × 40 × 1600, knee 150, `Split` then `Draft(self.split.below, 2*deg, neutral=self.knee)`): valid; volume 2529943.200 (the closed form, 1e-7 relative); the floor face `stock.start` spans x, y ∈ [−20, 14.76188] (−20 + 40 − 150·tan 2°); each below piece's normal equals its source's nominal n rotated 2° about the knee line toward the material: (cos 2°, 0, −sin 2°) and (0, cos 2°, −sin 2°) (Rodrigues' formula in the test); every face tag kept; `draft.faces` 2 faces; `stock.side[+u]` 2 faces with its nominal frame unchanged (n +x at x = 20);
  - **angle sweep:** ±0.5°, ±1°, ±2°, ±5°, ±10° on the post: the volume moves in the direction of the sign (positive: less than 2560000; negative: more), and equals `40·150²·tan a − 150³·tan² a/3` removed (negative a: added, the same formula with tan a < 0);
  - **above the plane:** the 30 × 20 × 10 box split at z = 4 (Task 5), then `Draft(split.above(body.side["+u"]), 2*deg, neutral=<the z = 4 datum>)`, narrows the box upward: its `end` face spans x ∈ [−15, 15 − 6·tan 2°] and the below piece is unchanged (still at x = 15);
  - **a single side, neutral at its bottom edge:** the 30 × 20 × 10 box's `side[+u]`, neutral `Datum.offset(origin, 0*mm)`, 3°: the top edge moves in by 10·tan 3°; the whole tag tilted, so `body.side[+u]` has no nominal frame, `_is_tilted` is True, and `Datum.offset(body.side["+u"], 0*mm)` gives the face's current plane (its origin on the face, n = (cos 3°, 0, sin 3°));
  - **oblique face:** a +5° tapered rect's `side[+u]` drafted +2° about its start plane: its normal's angle from +x is 7°;
  - **errors:** `Draft(body.end, 2*deg, neutral=origin)` → `feature-failed` parallel message naming `body.end`; `Draft([body.side["+u"], body.end], ...)` names `body.end` (the face at fault, not the first); `Draft(body.side["+u"], 2*deg, neutral=Datum.offset(origin, 5*mm))` → the crossing message; 60° on `side[+u]` about the top → `feature-failed` naming the face; `angle=0*deg` → `no-effect`; a cylinder's side → `not-planar`;
  - **turned part:** the post in a part placed `.at(0*mm, 0*mm, turn=90*deg)` in an assembly: the drafted faces in world face +y and −x (the part's turn), and the floor footprint is the rotated square (oracle: the local footprint rotated in the test);
  - **consumption:** a later cut that removes the whole drafted below piece of `side[+u]`: `draft.faces` has 1 face, `split.below(stock.side["+u"])` → no face with `consumed by a later feature`, never the above piece;
  - **scenarios:** the Task 1 drafted-face scenarios through the DSL;
  - **guard:** drafting 40 split pieces (the 40-gon prism of Task 5, split, then its below pieces drafted 1°) builds in under 5 s.
- `tests/kernel/test_draft_frames.py` (the M2a carry-over; each test states which normal it reads):
  - **selector, nominal:** a 30 × 20 × 10 box, its whole `side[+u]` drafted 30° about the start plane (current normal (cos 30°, 0, sin 30°)): `body.face((1, 0, 1))` is still `reference-cardinality` with `side[+u]` (+x) and `end` (+z) tied at 45° (the nominal normals); by the current normal it would have been `side[+u]` at 15°;
  - **selector keeps its role:** `body.face("+x")` after the draft is `side[+u]`, and `.on(body.face("+x"))` places on the tilted face's centroid frame;
  - **partially drafted tag:** after the post's draft, `inspect post.stock.side[+u]` shows `2 faces` and the nominal frame n +x at x = 20; `Datum.offset(post.stock.side["+u"], 0*mm)` → `reference-cardinality` (2 faces);
  - **fully drafted tag:** the single-side case above: the datum reads the current plane, not the old nominal +x;
  - **frozen datum:** `Datum.offset(body.side["+u"], 0*mm)` recorded **before** the draft keeps n +x at x = 15 after it;
  - **cache round trip:** a cached build of the post, then a hit: `local_body.frames` equal, and `_is_tilted` is the same for every tag.
- `tests/kernel/test_fuzz_ops.py` + `invariants.py`: `op_choice` gains `"draft"` (a random planar side face, or a split piece, drafted by a random angle in ±[0.5°, 10°] about a neutral plane through one of its edges). New invariants: `assert_draft_volume_direction(before, after, angle)`; `assert_tilted_frames_dropped(before, after, feature)` (a frame is dropped exactly for tags all of whose faces carry the step's `faces` tag).
- `tests/kernel/test_fuzz_draft.py` (Hypothesis, `ci`): random boxes, faces, angles in ±[0.5°, 10°] and neutral planes at a face edge: a valid solid whose volume moves with the sign, or a clean `feature-failed` naming a face that was drafted.

---

### Task 7: Perception — tree, paths, inspect, measure, query, `aicad help features`

**Files:**
- Create: `tests/test_m2b_paths.py`, `tests/test_m2b_inspect.py`, `tests/test_m2b_measure.py`.
- Modify:
  - `src/aicad/tree.py` (features' `roles`, `count`; Loft `sections`, Revolve `axis`/`angle`, Draft `angle` as quantities);
  - `src/aicad/paths.py` (`valid_paths` lists pieces; role checks for Revolve/Loft keys);
  - `src/aicad/measure_parse.py` (only if a new form fails to parse);
  - `src/aicad/kernel/measure_expr.py`, `src/aicad/kernel/query.py`;
  - `src/aicad/actions.py` (`_inspect`: a Split lists its pieces by source), `src/aicad/replies.py`;
  - `src/aicad/reference.py` (`FEATURES`, `_SAMPLES`, `DERIVED_METHODS`, `METHODS`, `DEFAULT_FRAMES`, taper and revolve notes);
  - `README.md` (the regenerated "Features" section, sanctioned edit 3);
  - `tests/test_reference.py`, `tests/kernel/test_reference_frames.py` (new rows checked).

**Interfaces:**
- *Consumes:* Tasks 2–6's features, `PieceRef`, `Loft.keyed`, `Revolve.full`, `_is_tilted`; M2a's `part_tree`, `paths.resolve`, `role_listing`, `Built.why_no_face`, `reference.features_text()`.
- *Produces:*
  - tree feature nodes for `Revolve`, `Loft`, `Split`, `Draft` (`type`, `roles`, and `"taper"`/`"axis"`/`"angle"`/`"ruled"`/`"sections"` as quantities or plain data where the feature has them);
  - `paths.resolve` of `x.split.below`, `x.split.above`, `x.split.below[<path>]`, `x.draft.faces`, `x.body.side[3]` of a revolve, `x.loft.side[+u]`;
  - `reference.FEATURES == (Extrude, Box, Cylinder, Revolve, Loft, Holes, Fillet, Chamfer, Shell, Split, Draft)`;
  - `reference.DEFAULT_FRAMES` gains the rows below.

**Design:**
- **Tree** (additive, schema 1): a `Revolve` node adds `"axis"` and `"angle"`; a `Loft` node `"ruled"` and `"sections"` (the count); an `Extrude` node `"taper"` when not zero; a `Draft` node `"angle"`. `roles` is `role_names()` (`Split`: `["below", "above"]`; `Draft`: `["faces"]`).
- **Paths.** `split.below[...]` takes one full path from the root, as `shell.inner[...]` does (`bookshelf.posts[0].split.below[bookshelf.posts[0].stock.side[+u]]`); a bracket with 2 paths is `unknown-path` (`... below[...] takes 1 face path`). A revolve's or keyed loft's `side[k]` checks its key as an extrude's does; an unkeyed loft's `side[+u]` is `unknown-path` with the Task 4 reason. `valid_paths` lists `split.below`, `split.above`, one `split.below[<first split face>]`, and `draft.faces`.
- **Inspect** (`actions._inspect`, `replies.inspect_text`):
  - a `Split` feature lists `below`, `above` (face counts), then each piece by source: `face post.split.below[post.stock.side[+u]]  n <direction>` (the M2a derived-ref line);
  - a `Draft` feature lists `faces` with its count and, per face, its current direction;
  - a face ref with a nominal frame over several faces shows the frame (M2a rule), so a partially drafted `post.stock.side[+u]` reads `2 faces` then its `frame` line;
  - a `Revolve` or `Loft` lists its roles as an `Extrude` does; a revolve's on-axis side reads `never produced (edge 3 lies on the revolve axis, so it sweeps no face)`.
- **Measure:** pieces and drafted faces measure as faces. `angle(post.split.below[post.stock.side[+u]], post.split.above[post.stock.side[+u]])` is the draft angle. `post.split.below.count` counts faces (2). `post.split.count` is `not-measurable` (a feature, not a face set), as `x.count` of any feature is.
- **Query:** `tag=*.split.below*` globs the pieces (brackets escaped as in 1d); piece tags print with `str()`.
- **`aicad help features`** (`aicad.reference`):
  - `FEATURES` gains `Revolve`, `Loft`, `Split`, `Draft`; each lists its signature, roles and, for `Split`, `below(ref) -> below[<face>]` and `above(ref) -> above[<face>]` (from `paths._DERIVED`);
  - notes: `Extrude taper > 0 narrows toward end`; `Revolve: the axis is the line along u or v through the sketch origin shifted by offset; start, end only when angle < 360deg; the sketch lies on one side of the axis`; `Loft: side[key] only when every section has the same keys`; `Draft: a positive angle narrows the part away from the neutral plane`;
  - `DEFAULT_FRAMES` gains, each checked against geometry by `test_reference_frames.py`:
    - `("Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal=\"-y\")", "start", "-y", "+x", "+z")`;
    - `("Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal=\"-y\")", "end", "-x", "-y", "+z")`;
    - `("Loft(rect, rect above)", "start", "-z", "-x", "+y")`;
    - `("Loft(rect, rect above)", "end", "+z", "+x", "+y")`.
  - The README section is regenerated from `features_markdown()`.

**Tests:**
- `tests/test_m2b_paths.py`: `resolve()` and a round trip `resolve(root, str(ref)) == ref` over `post.split.below`, `post.split.above`, `post.split.below[post.stock.side[+u]]`, `post.draft.faces`, `knob.body.side[2]`, `tray.transition.side[+u]`, `bookshelf.posts[2].split.below[bookshelf.posts[2].stock.side[+v]]`. Also: `post.split.below[post.stock.side[+u], post.stock.end]` → `unknown-path`; `knob.body.start` of a full revolve → `unknown-path` with the full-revolve reason; `tray.transition.side[+u]` of a rect → circle loft → `unknown-path` with the keys reason.
- `tests/test_m2b_inspect.py`: the CLI text, verbatim, for a Split feature (its piece lines), a Draft feature, `post.stock.side[+u]` after the draft (`2 faces`, then `frame  origin (20, 0, 800)mm  n +x  u +y  v +z`), a full revolve's on-axis side, and a keyed loft's roles line; MCP and CLI parity for the Split feature.
- `tests/test_m2b_measure.py`: `angle(post.split.below[post.stock.side[+u]], post.split.above[post.stock.side[+u]])` = 2deg (1e-9); `post.split.below.count` = 2; `post.draft.faces.normal` → `ambiguous-measure` (two normals); `post.split.below[post.stock.side[+u]].normal` = (cos 2°, 0, −sin 2°); `knob.body.side[1].diameter` = 20mm.
- `tests/test_reference.py`: `aicad help features` lists `Revolve(sketch, angle=360*deg, axis="v", offset=0*mm, cut=False)`, `Loft(sections, ruled=False, cut=False)`, `Split(faces, at)` with `below(ref) -> below[<face>]`, `Draft(faces, angle, neutral)` with `faces`, and `Extrude(sketch, depth=None, taper=0*deg, cut=False)` unchanged; every public feature `aicad` exports is in `FEATURES`; the README section equals `features_markdown()`; the MCP resource text equals the CLI's.
- `tests/kernel/test_reference_frames.py`: the four new `DEFAULT_FRAMES` rows match evaluated geometry.

---

### Task 8: Practice parts — gridfinity base, knob, pipe flange, picture frame

**Files:**
- Create:
  - `tests/fixtures/projects/m2b_practice/project.toml` (`[project] process = "fdm"`, material `pla`; the flange sets `process = "cnc"`, `material = "steel"`; the frame `process = "none"`, `material = "oak"`);
  - `tests/fixtures/projects/m2b_practice/parts/{gridfinity_bin,control_knob,pipe_flange,picture_frame}.py`;
  - `tests/test_m2b_practice.py`.
- Modify: `tests/test_determinism.py` (the project checked).

**Interfaces:**
- *Consumes:* Tasks 2–6's features; M2a's `Assembly`, part patterns, `polar`, `Pose`, `Datum.frame`, `Holes`, `Chamfer`, `measure`, `check_determinism`.
- *Produces:* the fixture project that meets the M2b success criterion "the remaining practice-report gaps are expressible as their conventional design".

**Design** (each part in its conventional design, using only M2 spellings):
- **`gridfinity_bin.py`** (tier 1, part 4): a 1 × 1 bin whose base has the 45° chamfered steps, as three stacked tapered extrudes from the floor up: `Extrude(Sketch.rect(w0, w0), 0.8*mm, taper=-45*deg)`, then `Extrude(Sketch.rect(w1, w1).on(step0.end), 1.8*mm)`, then `Extrude(Sketch.rect(w1, w1).on(step1.end), 2.15*mm, taper=-45*deg)` (a negative taper widens), then the body `Box` on top and one `Shell` open at its top, last. `w0 = 35.6 mm`, `w1 = w0 + 1.6 mm`. The lint `potential-overhang` must not fire on the chamfers (45° is the default max overhang); the M1 report's three warnings are gone.
- **`control_knob.py`** (tier 1, part 5): the body a `Revolve` of its half-section on `self.axial = Datum.frame(normal="-y")`, points `[(0, 0), (R, 0), (R, H - c), (R - c, H), (0, H)]` (edges 0 bottom, 1 barrel, 2 chamfer, 3 top, 4 on the axis; `R = 15 mm`, `H = 16 mm`, `c = 1 mm`); barrel ribs running the barrel's height as one polar pattern, `Extrude(Sketch.rect(2*mm, 1.6*mm).at_each(polar(18, R)), H - c)` (each rib centred on the barrel radius, turned to face out); the D-flat bore as in M2a, `Extrude(Sketch.d_shape(6*mm, 4.5*mm).on(self.body.side[0]), 12*mm, cut=True)` (`side[0]` is the bottom disc).
- **`pipe_flange.py`** (tier 2, part 2): the plate `Cylinder(57.5*mm, 16*mm)`, the tapered hub `Extrude(Sketch.circle(24*mm).on(self.plate.top), 20*mm, taper=8*deg)`, the bore `Holes(34*mm).through(self.hub.end)` (through both), 4 bolt holes of 14 mm on the 85 mm circle, `Holes(14*mm, at=[(42.5*mm, 0*mm), (0*mm, 42.5*mm), (-42.5*mm, 0*mm), (0*mm, -42.5*mm)]).through(self.plate.top)`, and a 1 mm bore lead-in `Chamfer(1*mm, edges_between=(self.hub.end, self.bore.wall))`.
- **`picture_frame.py`** (tier 2, part 3): four mitred rails as four parts, an `Assembly` of two part patterns of one `Rail` part (oak). A rail's `body` is a trapezoid `Extrude(Sketch.polygon(points=[(-l/2, 0), (l/2, 0), (l/2 - b, b), (-l/2 + b, b)]), t)` (edge 0 the outer edge, 1 and 3 the 45° mitres, 2 the inner edge; `b` the rail width), with a rebate cut along its inner edge as in M2a's `picture_frame_rail.py`. With outer size `L` × `W`: `self.long = Rail(length=L).at_each([Pose(0*mm, -W/2), Pose(0*mm, W/2, turn=180*deg)])` and `self.short = Rail(length=W).at_each([Pose(L/2, 0*mm, turn=90*deg), Pose(-L/2, 0*mm, turn=270*deg)])`. Check: `no_interference(self.long, self.short)`.

**Tests** (`tests/test_m2b_practice.py`; every part builds through `build_file` with no error and no `deprecated` row, and passes its `checks()`):
- **gridfinity:** `bbox(gridfinity_bin)` footprint 41.5 × 41.5 mm (w1 + 2·2.15); `gridfinity_bin.step0.side[+u].normal` = (0.70711, 0, −0.70711) (a 45° chamfer widening upward); the base's footprint on the bed is 35.6 × 35.6 mm; no `potential-overhang` row at all (45° is at, not past, the default limit, and the steps have no horizontal downward face);
- **knob:** height 16 mm; `control_knob.ribs.count` is `not-measurable` (a pattern) and `inspect` lists `ribs (Extrude x18)`; `control_knob.ribs[0].side[+u].normal` = (1, 0, 0) and `ribs[4].side[+u].normal` = (cos 80°, sin 80°, 0) (vectors from the test); the ribs run z ∈ [0, 15] (`bbox(control_knob.ribs[0])`); the bore's `side[flat]` is planar;
- **flange:** `pipe_flange.hub.end.diameter` = 2·(24 − 20·tan 8°) = 42.378 mm; `pipe_flange.bore.wall.diameter` = 34mm; the volume equals the closed form (plate + cone frustum − bore − 4 bolt holes − the chamfer ring, computed in the test, 1e-3 relative);
- **frame:** `kind == "assembly"`, 4 rail children (`long[0..1]`, `short[0..1]`); `no_interference` passes; the mitres meet: `picture_frame.long[0].body.side[1].normal` = (0.70711, 0.70711, 0), `picture_frame.short[0].body.side[3].normal` = (−0.70711, −0.70711, 0), and `distance(picture_frame.long[0].body.side[1], picture_frame.short[0].body.side[3])` = 0 (each rail's turn, checked in world);
- **determinism:** `check_determinism` passes for all four.

---

### Task 9: The tapered bookshelf, the fuzz pool, spec §10

**Files:**
- Modify:
  - `tests/fixtures/projects/m2a_bookshelf/parts/bookshelf.py` (`Post` as spec §3.8);
  - `tests/test_m2a_examples.py` (sanctioned edit 2 only; the new tests go to a new file);
  - spec §3.8 (only if the fixture needed a change to build), §10 (M2b: done, with its carry-overs), §5.2 and §3.4 if an earlier task's wording still needs recording;
  - `.superpowers/sdd/progress.md`.
- Create:
  - `tests/test_m2b_bookshelf.py`;
  - `tests/test_m2b_fuzz_pool.py`;
  - `docs/images/m2b/bookshelf-iso.png`, `docs/images/m2b/post-foot-iso.png` (renders, written by `aicad render`).

**Interfaces:**
- *Consumes:* everything above; M2a's `Assembly`, part patterns, `Datum.offset`, `measure`, `BuildCache`, `check_determinism`, `aicad render`.
- *Produces:* the M2 bookshelf in its §3.8 form, which M2c moves to `examples/`.

**Design:**
- **`Post`** exactly as spec §3.8: params `height`, `section`, `foot`, `taper`; `self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)`; `self.knee = Datum.offset(self.origin, self.foot)`; `self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)`; `self.draft = Draft(self.split.below, self.taper, neutral=self.knee)`. `Bookshelf` passes `foot=self.foot` (the post's knee is the bottom shelf's underside) and keeps the M2a turns, so each post's +u and +v faces face the middle.
- The rest of the fixture is unchanged. Its existing tests keep passing with sanctioned edit 2: the mass test's post volume is `40·40·height − (40·150²·tan 2° − 150³·tan² 2°/3)` per post, computed in the test.
- **Spec §10:** M2b marked done with its success criteria mapped to tests, as M2a's is; its carry-overs listed (anything found and deferred in Tasks 1–8). §3.8's text stays; the bookshelf fixture paragraph says the posts are now `Extrude` + `Split` + `Draft`.

**Tests:**
- `tests/test_m2b_bookshelf.py` (the M2b success criterion 2):
  - builds through the CLI with `ok`, no diagnostics, both checks passing;
  - for each post i: `bookshelf.posts[i].split.below` resolves to 2 faces, `bookshelf.posts[i].draft.faces` to 2;
  - **the taper faces the middle, under each post's turn** (the frames-under-turns lesson): the world bounds of each post's floor face `bookshelf.posts[i].stock.start` are the square of side 40 − 150·tan 2° = 34.76188 mm in its own corner: posts[0] x ∈ [−400, −365.23812], y ∈ [−150, −115.23812]; posts[1] x ∈ [365.23812, 400], y ∈ [−150, −115.23812]; posts[2] x ∈ [365.23812, 400], y ∈ [115.23812, 150]; posts[3] x ∈ [−400, −365.23812], y ∈ [115.23812, 150] (1e-6 mm; the numbers are written in the test); every post's `bbox` is still 40 × 40 × 1600 with its outer corner at the bookshelf's corner;
  - `angle(bookshelf.posts[i].split.below[bookshelf.posts[i].stock.side[+u]], bookshelf.posts[i].split.above[bookshelf.posts[i].stock.side[+u]])` = 2deg for every i;
  - **sweep:** 20 (`foot`, `taper`) pairs (`random.Random("m2b-bookshelf")`, `foot` in [80, 230] mm so the shelf-gap check holds, `taper` in [0.5, 4] deg). Each pair builds a `Post(foot=..., taper=...)` on its own, and 3 of the pairs the whole bookshelf with the overrides `bookshelf.foot` and `bookshelf.posts.taper`. Every reference keeps its count (for every post, in the bookshelf builds): `stock.start` 1, `stock.end` 1, `stock.side[+u]` 2, `stock.side[+v]` 2, `stock.side[-u]` 1, `stock.side[-v]` 1, `split.below` 2, `split.above` 2, `draft.faces` 2; the volume equals `40²·1600 − (40·foot²·tan a − foot³·tan² a/3)` (1e-7 relative); the floor footprint's inner edges are `foot·tan a` in (in world, per post, in the bookshelf builds);
  - `no_interference(back, posts)` passes and `mass(bookshelf)` equals pine × (posts + shelves) + plywood × back with the tapered post volume;
  - **cache:** the first cached build's misses are still `["bookshelf", "bookshelf.posts[0]", "bookshelf.bottom", "bookshelf.shelves[0]", "bookshelf.back"]`; a second build is all hits and gives the same `describe()`;
  - **determinism:** `check_determinism` passes;
  - **renders:** `aicad render` of the bookshelf (`--views iso`) and of `--part bookshelf.posts[0]` with `--highlight bookshelf.posts[0].draft.faces`, into `tmp_path`, each a PNG. The implementer commits the same two renders to `docs/images/m2b/` for the controller to view.
- `tests/test_m2b_fuzz_pool.py` (the M2b success criterion 4's "with their fuzz"): `tests/kernel/test_fuzz_ops.py`'s `op_choice` includes `taper`, `revolve`, `loft`, `split` and `draft`; `test_fuzz_taper`, `test_fuzz_revolve`, `test_fuzz_loft`, `test_fuzz_split` and `test_fuzz_draft` exist and run Hypothesis in the `ci` profile.
- **Fuzz run before merge** (recorded in the task report, not a suite test): the `fuzz` profile, seeds 1 and 2, 1000 examples each, of `test_fuzz_ops.py` and each M2b fuzz module; every minimised failure becomes a named regression case, and an oracle bug is recorded as such (as M2a's `ceiling_on_a_slanted_side_slab_probe_misses`).

---

## Out of scope (M2c, 1e, later)

- Rewriting `examples/` and the README in M2 spellings, the design guides, the MCP resources `aicad://guides` and `aicad://reference/frames`, prompts, and the practice re-run (M2c).
- The AI evals (1e).
- `Sweep`, `Split` of a body, text and engraving, chamfer variants (spec §10, "Later").
- A `Loft` feature pattern (a loft repeats as a part pattern, Task 4).
- The M2a carry-overs into M2c or 1e (spec §10).

## Decisions this plan makes where the spec is silent or ambiguous

Each is recorded in the spec by the task named, marked *(M2 decision, 2026-09-29, M2b Task N)*:
1. **Revolve takes an axis line** (Task 3; controller decision, 2026-09-29): `Revolve(sketch, angle=360deg, axis="v", offset=0mm, cut=False)`, the axis the line along `u` or `v` through the sketch origin shifted `offset` across it, Fusion-style, so any sketch kind can be revolved (a centred rect `offset` off the axis is a ring); the sketch must lie on one side of the line (touching allowed), else `invalid-sketch` naming each side's overlap.
2. **`revolve_cut` and `loft_cut` register `start`** (Task 1): spec §5.2 lists `{side, end}`, but a partial revolve's or a loft's `start` cap lies inside the material and is a real face of the groove, which the derived-role meta-test requires to be registered. `DERIVED_ROLES` is `{side, start, end}` for both.
3. **Cap frames** (Tasks 3, 4): a revolve's or loft's `start`/`end` nominal frame is its section's frame (the end of a revolve: the sketch frame rotated `angle` about the axis), `flipped()` when the solid lies on its +n side, so caps turn with the feature, as M2a's extrude ends do.
4. **Split pieces carry a plain tag too** (Task 5): `Tag(split, "below")` beside `Tag(split, "below", source=t)`, so `split.below` names every piece; pieces gain a sourced tag for every tag their source face carries, as a shell's inner faces do.
5. **A query's source matches as a query** (Task 5): `split.below(post.stock.side)` and `split.below(standoffs.side)` name every side's or instance's pieces; `shell.inner(box.side)` now resolves too.
6. **Split of a curved face** is allowed (Task 5); only `at=` must be planar (`not-planar`, spec §4.2).
7. **Split edges survive a later fuse** (Task 5): `fuse`'s coplanar merge keeps the edges between a split's below and above pieces.
8. **A face the neutral plane crosses** is `feature-failed`, asking for a `Split` first (Task 6): the §3.4 rule ("narrows away from it on either side") cannot hold for one face on both sides, and choosing a side would be a silent choice (invariant 7).
9. **Draft tilts relative to the face's current plane** (Task 6), so an oblique face is tilted by `angle` more, and **`Draft(angle=0)` is `no-effect`**.
10. **A tilted tag is recognised from the table** (Task 6): no nominal frame and every face also carrying `<draft>.faces`; no new cache entry field.
11. **Loft**: a section placed as a pattern is `bad-feature-args` (a loft repeats as a part pattern); two sections in one plane or touching are `feature-failed` before building; a loft whose sides self-intersect is `feature-failed` after building (Task 4).
12. **Taper limits** (Task 2): `-90deg < taper < 90deg`; a through tapered cut whose section closes inside the body is `feature-failed`.
13. **`Split(at=)` and `Draft(neutral=)` take one plane**: a datum pattern is `bad-feature-args`, as `Datum.offset(levels, h)` is (M2a Task 5).

## Self-review

| Spec requirement (M2b row, success criteria, carry-overs, §8.8) | Task |
|---|---|
| Spike on `LocOpe_DPrism`, `MakeRevol`, `ThruSections`, the splitter, `DraftAngle`, with M0's kill criterion (§10 M2b row; criterion 1) | 1 |
| The spike covers whether `Draft` handles the two adjacent split pieces of a post foot, and what happens if not | 1 (item 5, kill criterion, "What happens if it fails") |
| `Extrude(taper=)`, add and cut; closing is `feature-failed` naming the depth (§3.4, §5.5) | 1 (history), 2 |
| Carry-over: `MakeBox`/`MakeCylinder` vs `MakePrism` for adds; taper through its own route and spike | 1 (items 1, 6), 2 (taper never on the primitive route) |
| `Revolve`: axis line (`axis`, `offset`), angle, one side of the axis for both axes (`invalid-sketch`), `start`/`end` only when partial, on-axis edges empty (§3.4) | 1 (history), 3 |
| `Loft`: ≥ 2 sections, keyed sides only for equal keys, `unknown-role` saying why; crossing sections (§3.4, §5.5) | 1 (history), 4 |
| `Split(faces, at=)`: pieces `split.above(ref)`/`split.below(ref)`, all pieces, `no-effect` naming missed faces, volume unchanged (§3.4, §5.2) | 1 (history), 5 |
| Split paths `post.split.below[post.stock.side[+u]]` | 5 (`paths._DERIVED`), 7 |
| `Draft(faces, angle, neutral=)`: sign convention, parallel face `feature-failed`, tags kept plus `draft.faces`, frames dropped only when fully tilted (§3.4, §5.2) | 1 (history, sign), 6 |
| The §5.5 M2b causes: taper closes, loft sections cross or share a plane, draft parallel or too steep, split misses | 2, 4, 6, 5 |
| `DERIVED_ROLES` for `revolve_cut`, `loft_cut`, `split`, `draft` (§5.2) | 1 |
| `assembly-feature` for `Revolve`, `Loft`, `Split`, `Draft` (§3.1) | 3, 4, 5, 6 |
| Naming and tags for every new op | 1, 2, 3, 4, 5, 6 |
| Frames: add sides, cap frames, cut floors, pieces (none), drafted tags (§5.2) | 2, 3, 4, 5, 6 |
| Carry-over: nominal against current normals, now testable with `Draft` (selectors and face-based datums) | 6 (`test_draft_frames.py`) |
| Selectors on drafted faces, on pieces, on revolve and loft roles | 6, 5, 3, 4 |
| Patterns of the new ops (tapered and revolved feature patterns; `Split`/`Draft` of set roles; lofts as part patterns) | 2, 3, 5, 6, 4 |
| Perception: tree, inspect, paths, `measure`, `query`, `aicad help features`, the reference and README (§6) | 7 |
| Criterion 2: the bookshelf's posts are `Extrude` + `Split` + `Draft`; `posts[i].split.below` 2 faces per post; a `foot` and `taper` sweep keeps every reference | 9 |
| Carry-over: the bookshelf fixture's tapered posts, the +u/+v faces turned inward | 9 |
| Criterion 3: chamfered stepped base (gridfinity), revolved knob body with barrel ribs (`Revolve`, `polar`), tapered hub (flange), mitred rails as four parts (picture frame) | 8 |
| Criterion 4, §8.8 `start`/`end`/`side[key]` for taper, `Revolve`, `Loft` (M0 scenarios 1–6, keyed sides by direction under sizes, turns and tapers; rect → rect keyed, rect → circle `side` only) | 1 (scenarios), 2, 3, 4 |
| Criterion 4, §8.8 cut operations for the new cuts (walls and floor tagged, volume decreases, no tool `start` where it is the opening) | 2, 3, 4 |
| Criterion 4, §8.8 `Split` pieces (sides under a sweep of heights, source resolves to all pieces, volume unchanged; fuzz: pieces cover the source's area) | 5 |
| Criterion 4, §8.8 `Draft` (tags kept plus `draft.faces`, ±0.5–10° sweep, frames dropped only for fully tilted tags; fuzz: valid or clean `feature-failed`, volume with the sign) | 6 |
| Criterion 4: the fuzz pool includes them | 2, 3, 4, 5, 6; asserted in 9 |
| §8.9: the new fixture projects build with no errors and are deterministic | 8, 9 |
| Lessons: frames under turns | 2, 3, 4, 5, 6, 9 (each has a turned or tilted test) |
| Lessons: selectors retargeting after consumption | 5, 6 |
| Lessons: batched ops hiding per-instance diagnostics | 2, 3, 5, 6 |
| Lessons: pattern frames from instance 0 | 2, 3 |
| Lessons: quadratic OCP list iteration (`shapes_of`, guards) | 1, 2, 5, 6 |
| Lessons: oracles independent of the implementation | Global Constraints; every task's tests |
| Spec §10 M2b status and carry-overs | 9 |

---

## Amendment (2026-09-29): Task 2b — `Sketch.path`

A controller addition, made after the plan was written. It runs between Task 2 and Task 3.

`Sketch.path` builds outlines from lines, arcs and fillets, with keyed segments. Real profiles need it: rail, wheel, knob and Gridfinity. The full brief is in `.superpowers/sdd/m2b-task-2b-brief.md`. Tasks 3 (Revolve), 4 (Loft) and 8 (practice parts) may use path sketches.
