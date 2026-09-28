# aicad Milestone 2a: Foundation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Parts are placed by intent and assemblies are made of separate parts. This plan delivers the M2a row of spec §10:
- origins and datums;
- `.at()` and `.on(…, lift, turn)` placement;
- patterns;
- scoped selectors;
- `Sketch` plus `Extrude` (add and cut), with `Box`/`Cylinder` as its shorthands;
- fused overlapping `Holes`;
- `Assembly` and the `Part`-with-children deprecation;
- `joint()` with offset, turn and flip, frame-valued and hole-pattern ports, and `ambiguous-joint`;
- the §4.2 codes of all of these;
- the additive tree keys;
- `inspect`, `measure`, `query` and `render` of the new references;
- `aicad help features`.

Every new reference kind gets its §8.8 reference tests and fuzzing in the task that introduces it, before any later task builds on it.

**Architecture:**
- **Pure core (`aicad.core`).** New modules:
  - `directions` (string directions);
  - `datums` (`Datum`, origins, datum patterns);
  - `placement` (`Placement`, the `.on`/`.at`/`.at_each` mixin);
  - `pattern` (`Pose`, `grid`, `polar`, indexing);
  - `sketch` (the `Sketch` value).

  `features` gains `Extrude`, and `Box`/`Cylinder` become its subclasses. `part` gains `Assembly`, `Joint`, `joint()`, part patterns and port kinds.
- **Tags (`aicad.refs.tags`).** A `Tag` gains `key` (a sketch edge) and `index` (a pattern instance). A tag with `key=None` or `index=None` is a *set query* that matches every key or instance. An alias (`Box.top`) normalises to its canonical tag at construction. `str()` shows the alias, and `Tag.canonical()` shows the canonical name.
- **Kernel.**
  - `kernel.sketch` builds a sketch's face with each edge mapped to its key.
  - `ops.extrude`/`ops.extrude_cut` sweep it with `BRepPrimAPI_MakePrism` and tag it from history.
  - `kernel.datums` computes datum frames in timeline order.
  - `kernel.frames` gains the joint and placement transforms and the pattern-joint turn search.
  - `evaluate` places children in dependency order (placements, joints and assembly datums), then applies joints.
- **Surfaces.** `tree`, `paths`, `measure_parse`, `kernel.query`, `kernel.measure_expr` and `kernel.render` learn the new paths (`post.side[+u]`, `standoffs[2].top`, `levels[3]`, `post.face(-z)`). A new pure `aicad.reference` generates `aicad help features`.
- **Examples.** `examples/` is **not** rewritten here (spec §10 gives that to M2c, and the 1d enclosure must keep building unchanged). The M2 enclosure, the M2 bookshelf and the practice test parts are fixture projects under `tests/fixtures/projects/`, which M2c copies into `examples/`.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. It covers:
- §1 (invariants 6–7);
- §3.1–3.8;
- §4.2 (the new codes);
- §4.3 (the M2 tree keys);
- §5.1, §5.2 ("Milestone 2 reference kinds" and the M2 frames table);
- §6 (the M2a rows);
- §8.8, §8.9;
- §10 (the M2a row and its success criteria).

Every `(M2 decision, confirmed 2026-09-28)` item is binding.

**Evidence** (what M2a must fix):
- `docs/superpowers/friction-log.md`, items 1–4 and 7: absolute placement, mate offset, frame docs, orientation-relative names.
- `docs/superpowers/practice/tier1/REPORT.md`: the generic subtract gap in 4/5 parts, and the silent wrong geometry from `.on()`.
- `docs/superpowers/practice/tier2/REPORT.md`: slots, overlapping `Holes`, pockets, and placing a `Part`.
- `docs/superpowers/design-session-placement-briefing.md`, "Decisions".

**Plan style:** design briefs, as in 1b–1d. Each task gives:
- **Files**;
- **Interfaces**: what it consumes from earlier tasks and what it produces, with exact names;
- **Design**;
- **Tests**.

The listed tests are the contract. The implementer writes them first (TDD), then the code, and implements **all** of them.

## Global Constraints

- **Inherited.** Everything in `.superpowers/sdd/m1d-constraints.md` still applies (and through it m1c, m1b and m1a), **except** the rule "Never run `-m crash`": the crash tests now run in the normal suite (`aicad.worker.quiet_fatal_signals`), and `uv run pytest -q` runs them. In particular:
  - Only `src/aicad/kernel/` imports OCP.
  - `aicad.errors`, `aicad.refs`, `aicad.core`, `aicad.diagnostics`, `aicad.catalog`, `aicad.profile`, `aicad.process`, `aicad.tree`, `aicad.paths`, `aicad.measure_parse`, `aicad.replies`, `aicad.client`, `aicad.mcp_server` and the new `aicad.reference` are pure Python. They never import OCP or `aicad.kernel`, and `tests/test_meta.py` enforces this.
  - Every exception raised by aicad code derives from `aicad.errors.AicadError`, including those for bad user input.
  - Error codes are kebab-case strings, and messages start with the path of the thing at fault.
  - Lengths shown to the user carry units (`2mm`).
  - OCP 8 naming.
  - Compare faces with `IsSame`/`FaceKey`, never raw `hash()`.
  - Python 3.14: read class annotations with `annotationlib`/`inspect.get_annotations`.
  - Kernel ops never let a raw OCCT exception escape (`KernelOpError`).
  - Randomised sweeps use `random.Random(<fixed string seed>)`. The default Hypothesis profile is `ci` (derandomized); never register a profile named `"default"`.
- **Code sets.** Every new code goes into exactly one of `ALLOWABLE`, `STOPPING`, `ADVISORY` or `INTERNAL` in `aicad.diagnostics`, and is named in spec §4.2. Both meta-tests in `tests/test_meta.py` enforce this. M2a adds:
  - to `STOPPING`: `invalid-sketch`, `assembly-feature`, `bad-port`, `ambiguous-joint`, `bad-joint` and `joint-cycle`;
  - to `ADVISORY`: `deprecated`, which has level `warning`, never stops a build and cannot be allowed.

  It **removes** `bad-mate` and `mate-cycle` with no alias (spec §3.7).
- **Schema 1.** Every structured reply carries `"schema": 1`. The M2 tree keys are **additive**: nothing in 1d's keys is renamed or removed, and a port keeps its `face` key for every kind (spec §4.3).
- **Quantities in structured output** are `{"value": <float>, "unit": "mm"|"deg"|"mm2"|"mm3"|"g"}`. The text form shows `3mm`.
- **Source paths:** structured output keeps absolute paths. The text form shows paths relative to the **project root** everywhere.
- **Stdio MCP writes only protocol messages to stdout.** The MCP server process never imports OCP or `aicad.kernel`.
- **Binding M2 values** (spec §3):
  - **Directions** are the strings `"+x"`, `"-x"`, `"+y"`, `"-y"`, `"+z"`, `"-z"` in the node's own axes, the same in Python and in paths, or a non-zero 3-tuple.
  - **Turns** are right-handed about the frame's n: counterclockwise as you face the frame from the n side.
  - **`.on()`** makes frames co-directed, and a **joint** makes them face each other. In a joint, the moving frame's origin lands on the anchor frame's point `offset = (u, v, n)` *in the anchor frame*, with n → −n, v kept and u → −u. `turn` rotates about the anchor's n, and `flip=True` makes the frames coincide.
  - **Pattern indices** are 0-based in list order. `x[i]` is one instance, and `x.role` is the set over every instance. Slices are allowed, and a pattern made from a slice numbers its instances from 0.
  - **Scoped selectors** are part-local (the part's axes as modelled): the closest nominal normal within 45°. None, or two equally close, is `reference-cardinality`.
  - **Pattern joints** use a point tolerance of 1e-3 mm, and their candidate turns are found exactly. Joint and placement accuracy in tests is 1e-6 mm.
  - **Deprecations** run one window, through M2 and 1e, and each spelling is removed in M3. `mate()` and a `Part` with child parts each report one `deprecated` warning at the line that used them, naming the new spelling and M3.
- **Compatibility.** Every existing test and example keeps passing, with only these changes:
  1. an expected `bad-mate`/`mate-cycle` is renamed `bad-joint`/`joint-cycle`;
  2. an assertion of "no diagnostics" on a fixture that uses `mate()` or a `Part` with children may also accept exactly its `deprecated` rows.

  Nothing else in an existing test is edited.
- **TDD.** Write each task's tests first, watch them fail, then implement. The suite (`uv run pytest -q`, about 3.5 min, 1548 tests at the start) stays green after every task.
- Commit after each task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Spike — prism and cut histories, keyed tags, fused hole tools (kill criterion)

**Files:**
- Create:
  - `src/aicad/kernel/sketch.py`;
  - `tests/kernel/test_prism_spike.py`;
  - `tests/kernel/scenarios_m2.py`;
  - `tests/kernel/test_scenarios_m2.py`;
  - `docs/milestone-2a-spike.md` (the GO/NO-GO report).
- Modify:
  - `src/aicad/refs/tags.py`, `src/aicad/refs/faceset.py`;
  - `src/aicad/kernel/ops.py` (`extrude`, `extrude_cut`, fused `holes` tools, `DERIVED_ROLES`);
  - `src/aicad/kernel/serialize.py` (tag `key`/`index`, `FORMAT = 4`);
  - `tests/kernel/test_fuzz_ops.py`, `tests/kernel/test_derived_roles.py`.

**Interfaces:**
- *Consumes:* the existing kernel (`ops.cut`, `ops.fuse`, `history.propagate`, `frames.Frame`/`face_frame`, `faces.FaceKey`).
- *Produces:*
  - `Tag(feature, role, source=None, key=None, index=None)`;
  - `Tag.matches(concrete: Tag) -> bool`;
  - `Tag.canonical() -> str`;
  - `TagTable.faces_with(tag)`/`count`/`is_known`, all using `matches`;
  - `kernel.sketch.SketchFace(face, edges: dict[str | int | None, TopoDS_Edge], frame: Frame)`;
  - `kernel.sketch.sketch_face(kind: str, dims: Mapping[str, object], frame: Frame) -> SketchFace`;
  - `ops.extrude(feature, sf: SketchFace, depth: float, *, index: int | None = None) -> TaggedShape`;
  - `ops.extrude_cut(target: TaggedShape, sf: SketchFace, depth: float | None, feature, *, index: int | None = None) -> TaggedShape`;
  - `ops.DERIVED_ROLES["extrude_cut"] == frozenset({"side", "end"})`;
  - `ops.holes(...)`, which fuses overlapping tools;
  - `serialize.FORMAT == 4`.

**Design:**
- **Tags.**
  - `Tag` gains `key` (a sketch edge's key: `"+u"`, `0`, `"arc"`) and `index` (a pattern instance). Both are fields of the frozen dataclass, so `Tag(f, "side", key="+u") != Tag(f, "side")`.
  - `matches(concrete)`: equal, or `self` has `key is None` and/or `index is None` and equals `concrete` with those fields cleared. So `Tag(f, "side")` matches every side, and `Tag(f, "top")` of a pattern matches every instance's `top`.
  - A table's own tags are always concrete. `faces_with`, `count` and `is_known` use `matches`. `resolve()` returns a `FaceSet` whose `ref` is the query tag.
  - `str()`:
    - `f.side[+u]` (key after the role);
    - `f[2].top` (index after the feature);
    - `f[2].side[+u][src]`, with sources last as today.
  - Integer keys print bare (`f.side[3]`).
  - `canonical()` is the same string, built from the canonical role (Task 4 adds aliases; until then it equals `str()`).
  - `_structure()` and `between()` include `key` and `index`, so ordering stays id-independent.
- **`kernel.sketch.sketch_face(kind, dims, frame)`** builds the planar face of a sketch in `frame`'s (u, v) plane, centred on its origin, from one wire whose edges are made one at a time and remembered by key. The keys come from spec §3.4. Kinds and `dims`, all in mm:

  | kind | dims | edges and keys |
  |---|---|---|
  | `rect` | `du`, `dv` | 4 lines keyed `+u`/`-u`/`+v`/`-v` |
  | `circle` | `r` | 1 circle, key `None` |
  | `slot` | `length`, `width` | 2 arcs `+u`/`-u`, 2 lines `+v`/`-v` |
  | `polygon` | `points: list[(u, v)]`, counterclockwise | line i from point i to i+1, key `i` |
  | `d_shape` | `d`, `across_flat` | arc `arc`; line `flat` at v = `across_flat - d/2`, facing +v |

  - A regular polygon arrives here already as `points` (Task 3 computes them).
  - `turn` is applied by the caller through `frame`.
  - Edges are built with `BRepBuilderAPI_MakeEdge` and joined with `BRepBuilderAPI_MakeWire`. The builder's `Edge()` images (`BRepBuilderAPI_MakeWire.Modified`) are followed, so the key map points at the edges actually in the wire.
- **`ops.extrude(feature, sf, depth, index=None)`**
  - Runs `BRepPrimAPI_MakePrism(sf.face, depth * n)`.
  - Tags `FirstShape()` as `start`, `LastShape()` as `end`, and each `Generated(edge)` face as `Tag(feature, "side", key=k, index=index)`.
  - `start` and `end` also get `index`.
  - Every planar face gets a nominal frame by `face_frame` (as `_new` does).
  - Errors: `KernelOpError` `feature-failed` for a builder failure, and a non-positive depth fails first (`_require_positive`).
- **`ops.extrude_cut(target, sf, depth, feature, index=None)`**
  - Builds the tool the same way from `sf` moved 1 mm along +n. Its length is `depth + 1`, or, for `depth=None`, the target's bounds diagonal + 2 (as `holes` does).
  - The tool sweeps along **−n**, so its `start` is the face 1 mm above the sketch plane and its `end` is the floor.
  - The tool is tagged like `extrude`, then `cut()` runs. After the cut:
    - the tool's `side[k]` faces are the pocket walls;
    - its `end` is the floor (blind only; a through tool's end lies outside the body and is dropped);
    - its `start` tag never survives.
  - The walls get no nominal frame.
  - The floor gets one (spec §5.2): the sketch frame moved `depth` along −n, n unchanged (so it points out of the pocket), u and v kept.
  - `DERIVED_ROLES["extrude_cut"] = {"side", "end"}`. An add `extrude`'s roles are primitive.
- **Fused hole tools.** `ops.holes` fuses its tools into one solid (`BRepAlgoAPI_Fuse` pairwise, with `propagate` so every wall keeps its `wall` tag) before the single `cut`. Overlapping holes in one `Holes` then merge instead of failing `invalid-solid` (spec §3.4, tier-2 report item 2).
- **Serialize.** A tag's JSON gains `"key"` (string or int) and `"index"` (int), each left out when None. `FORMAT = 4`, so older entries are a miss.
- **The spike report** (`docs/milestone-2a-spike.md`) records:
  - for each sketch kind × role, whether it was tagged from history in every sweep case;
  - the MakePrism rect vs MakeBox `describe()` comparison (below);
  - GO or NO-GO.

**Kill criterion** (spec §10, M0's rule): stop and report for review, and do not start Task 2, if any of these holds:
- `start`, `end` or any `side[key]` needs geometric matching instead of `MakePrism` history in more than 2 of the (sketch kind × scenario × sweep) cases;
- a cut does not carry the tool's `side[key]`/`end` tags to its walls and floor through history;
- the rect prism's `describe()` differs from the `MakeBox` box's beyond role names.

**Tests:**
- `tests/kernel/test_prism_spike.py`:
  - **rect 30×20, depth 10:**
    - `start` n −z at z=0, `end` n +z at z=10;
    - `side[+u]` n +x at x=15, `side[-u]` n −x, `side[+v]` n +y, `side[-v]` n −y;
    - each role is exactly 1 face;
    - the 6 faces cover the solid.
  - **circle r=5:** `start`, `end`, and `side` (key None) is the cylindrical face.
  - **slot 40×10:** `side[+u]`/`side[-u]` are cylindrical at u = ±15, and `side[+v]`/`side[-v]` are planar at v = ±5.
  - **polygon (hexagon points):** `side[i]`'s outward normal is the edge i normal. `side[0]` is +u for a hexagon whose edge 0 faces +u.
  - **d_shape d=10, across_flat=8:** `side[flat]` planar n +v at v=3, and `side[arc]` cylindrical.
  - **Turned frame:** a rect in a frame turned 30° about +z has `side[+u]`'s normal at 30°.
  - **Frames:** every add face's nominal frame matches the spec §5.2 M2 table for rect and circle (`start` n −z u −x v +y; `side[+v]` n +y u −x v +z; …).
  - **Blind cut:** a rect 10×6 cut 4 mm deep into the top of a 30×20×10 box gives:
    - `side[+u]` wall n −x (into the pocket);
    - `end` floor at z=6, n +z, with its nominal frame origin at (0, 0, 6);
    - no `start` tag in the table;
    - volume 6000 − 240.
  - **Through cut:** `end` is known but has 0 faces, and the walls are tagged.
  - **Floor frame survives:** after an unrelated second pocket elsewhere on the top, the first floor's nominal frame is unchanged.
  - **Fused holes:**
    - two holes r=3 at (0,0) and (4,0) in one `holes()` call give 1 valid solid, and every wall face tagged `wall`;
    - the volume equals the box minus the union of the two cylinders (within 1e-6 relative).
  - **MakePrism rect vs MakeBox box:** `describe()` of each, with the box's role names mapped (`top`→`end`, `bottom`→`start`, `right`→`side[+u]`, `left`→`side[-u]`, `back`→`side[+v]`, `front`→`side[-v]`), is equal. The same holds after each M0 scenario (a hole, a slot across `end`, a merge, a delete, a fillet on `end`'s edges, a shell open at `end`).
- `tests/kernel/scenarios_m2.py` + `test_scenarios_m2.py`: M0 scenarios 1–6 (`tests/kernel/scenarios.py` is the template), run with `end` and `side[+u]` of a rect extrude in place of `top`, then on `start`, `end` and `side` of a circle extrude. Each runs at default dims and across 20 dimension sets (`random.Random("m2a-prism")`), with zero silent retargets.
- `tests/kernel/test_fuzz_ops.py`:
  - `op_choice` gains `"prism"` (an add extrude of a random rect/circle/slot/hexagon on a random planar face) and `"pocket"` (a blind or through `extrude_cut` of the same).
  - `apply()` returns direction `"up"` for a prism and `"down"` for a pocket.
  - New invariants (in `tests/kernel/invariants.py`):
    - `assert_keyed_sides_on_edge_planes(result, sf, feature)`: each planar `side[k]` face contains its sketch edge's line swept along n;
    - `assert_start_end_on_sketch_planes`;
    - `assert_no_tool_start(result, feature)`.
  - A regression name for each minimised failure found.
- `tests/kernel/test_derived_roles.py`: `_every_op()` gains `extrude` and `extrude_cut` runs. The meta-test "every role is primitive or registered" passes with `PRIMITIVE_ROLES["extrude"] = {"start", "end", "side"}`.
- `tests/refs/test_tags.py`:
  - `Tag(f, "side").matches(Tag(f, "side", key="+u"))`;
  - `not Tag(f, "side", key="+u").matches(Tag(f, "side", key="-u"))`;
  - `Tag(f, "top").matches(Tag(f, "top", index=2))`;
  - `str(Tag(f, "side", key="+u")) == "f.side[+u]"`, `str(Tag(f, "top", index=2)) == "f[2].top"`;
  - `between()` stays order-independent with keys.
- `tests/kernel/test_serialize.py`: a round trip of a table with keyed and indexed tags. An entry stamped `format: 3` is a miss.

---

### Task 2: Directions, origins and datums

**Files:**
- Create:
  - `src/aicad/core/directions.py`, `src/aicad/core/pattern.py` (indexing only; poses come in Task 5), `src/aicad/core/datums.py`;
  - `src/aicad/kernel/datums.py`;
  - `tests/core/test_datums.py`, `tests/kernel/test_datums.py`, `tests/kernel/test_fuzz_datums.py`.
- Modify:
  - `src/aicad/core/part.py` (`Part.origin`, reserved names);
  - `src/aicad/core/graph.py` (`_WHY["origin"]`);
  - `src/aicad/kernel/tagged.py` (`LocalBody`);
  - `src/aicad/kernel/evaluate.py` (datums in timeline, `Built.datums`, `Built.frame_of`);
  - `src/aicad/kernel/frames.py`;
  - `src/aicad/kernel/serialize.py`, `src/aicad/cache.py` (datum frames in the entry);
  - `src/aicad/__init__.py` (export `Datum`).

**Interfaces:**
- *Consumes:* Task 1's `Tag(index=…)`, `serialize.FORMAT == 4`.
- *Produces:*
  - `core.directions.DIRECTIONS: dict[str, tuple[float, float, float]]`;
  - `direction(value, what: str, source: str | None) -> tuple[float, float, float]` (unit vector; raises `bad-feature-args`);
  - `direction_name(v) -> str` (`"+z"`, or a rounded tuple);
  - `core.pattern.PatternMixin` with `count`, `__getitem__(int | slice)` and `indices() -> list[int]`;
  - `core.datums.Datum(Feature)` with classmethods:
    - `Datum.offset(plane, h) -> Datum`;
    - `Datum.offsets(plane, hs: list) -> DatumPattern`;
    - `Datum.frame(ref=None, at=(0*mm, 0*mm, 0*mm), normal="+z", turn=0*deg) -> Datum`;
  - `core.datums.Origin(Datum)`;
  - `core.datums.DatumPattern(Datum, PatternMixin)`;
  - `core.datums.DatumRef(datum: Datum, index: int | None)`;
  - `core.datums.FrameRef = Ref | Datum | DatumRef` (a type alias; `Port` joins in Task 9);
  - `core.datums.frame_refs(value, what, owner_feature) -> list[Ref | DatumRef]` (expands patterns and slices);
  - `Part.origin -> Origin` (a reserved read-only property);
  - `kernel.tagged.LocalBody(body: TaggedShape | None, datums: dict[tuple[Datum, int | None], Frame])`;
  - `kernel.datums.datum_frames(datum: Datum, frame_of: Callable[[FrameRef], Frame]) -> list[Frame]`;
  - `Built.datums: dict[tuple[Datum, int | None], Frame]` (placed);
  - `Built.frame_of(ref: FrameRef) -> Frame`;
  - `frames.Frame.moved_along(dn: float) -> Frame`;
  - `frames.Frame.turned(deg: float) -> Frame`;
  - `frames.frame_from_normal(origin, n: Vec, turn_deg: float = 0.0) -> Frame` (the §5.2 face-frame rule in the node's axes).

**Design:**
- **Directions** (spec §3.3): `"+x"` … `"-z"`, or a 3-tuple of numbers that is non-zero. Anything else is `bad-feature-args`: `normal must be one of "+x", "-x", "+y", "-y", "+z", "-z" or a non-zero (x, y, z), got 'up'`.
- **Origins.**
  - `Part.origin` is a property, so `origin` is reserved automatically (`Node._reserved`). `_WHY["origin"] = ("it is every node's own origin datum", "base")`.
  - It returns one `Origin` per part, made lazily. Its `_name` is `"origin"` and its `_owner` is the part, so its path is `bracket.origin`.
  - It is never in `part.features`, and assigning `self.origin = ...` or a param named `origin` is `reserved-name`.
  - Its frame is the identity (`frames.WORLD`) in the part's own coordinates.
- **`Datum`** is a `Feature` with no roles: it is timeline-ordered, frozen after record and assigned by attribute.
  - `Datum.offset(plane, h)`: `plane` is a datum, an origin or one planar face ref (by its nominal frame). The result is `plane`'s frame moved `h` along n. `h` is a length (`unit-mismatch`); it may be zero or negative.
  - `Datum.offsets(plane, [h0, h1, …])` is a `DatumPattern`:
    - `levels[i]` is a `DatumRef(levels, i)`;
    - `levels[1:]` is a list of `DatumRef`s;
    - `levels.count` is `len(hs)`;
    - an empty list is `bad-feature-args`.
  - `Datum.frame(ref=None, at=(u, v, n), normal="+z", turn=0*deg)`:
    - the origin is `at` in `ref`'s frame (`ref` defaults to the owner's origin, resolved at evaluation);
    - n is `normal` in the part's axes;
    - u and v follow the face-frame rule in the part's axes (v is the part's +z projected, or +y when n is ±z; u = v × n);
    - then the frame is turned by `turn` about n.
  - `inputs()` returns the face refs a datum uses, so the timeline and encapsulation checks (`_check_timeline`, `_check_local`) apply unchanged.
  - A datum of another part's face is `encapsulation`, as a feature's is.
- **Evaluation** (`kernel.datums`, `evaluate._own_body`).
  - `_own_body` runs features in order and keeps a `datums` dict beside the body. A `Datum` evaluates with `datum_frames(datum, frame_of)`, where `frame_of` resolves:
    - an origin to `WORLD`;
    - an earlier datum to its computed frame;
    - a face ref to `_flat_frame` on the body **as it is at that point**.
  - The result is frozen: later features never move it (spec §5.2).
  - A face-based datum on a curved face is `not-planar`.
  - `_own_body` returns a `LocalBody`. `_cached_body` stores and loads a `LocalBody`: `serialize.dump_tagged(body, path_of, datums)` writes `"datums": [[path, index, origin, u, v, n], …]`, and `load_tagged` returns a `LocalBody`.
  - `Built.datums` holds each part's datum frames, carried by `Built.moved()` (`Frame.transformed`).
  - `Built.frame_of(ref)` returns the placed frame of a face ref (nominal, else centroid, via `_flat_frame`), an origin (the part's placement applied to `WORLD`), a `Datum` or a `DatumRef`.
- A datum is never empty and never consumed.

**Tests:**
- `tests/core/test_datums.py`:
  - `Part.origin.path == "bracket.origin"`; `self.origin = Box(...)` → `reserved-name`; a param `origin: Length` → `reserved-name`;
  - `Datum.offset(self.origin, 5)` → `unit-mismatch`;
  - `Datum.frame(normal="up")` → `bad-feature-args` with the message above;
  - `Datum.offsets(self.origin, [])` → `bad-feature-args`;
  - `levels[2]` is a `DatumRef` with index 2, `levels[1:]` has 2 refs for 3 heights, and `levels[5]` → `unknown-role` (`levels has 3 datums (0-2)`);
  - a datum of a child's face → `encapsulation`;
  - a datum of a later feature's face → `timeline-order`;
  - datums appear in `part.features` in timeline order, and the origin does not.
- `tests/kernel/test_datums.py` (the §8.8 datums row):
  - **Defaults:** `origin` → WORLD; `Datum.offset(origin, 7mm)` → origin (0,0,7), n +z, u +x, v +y; `Datum.frame(at=(0,20,0), normal="+y")` → n +y, u −x, v +z, origin (0,20,0) (spec §5.2 table); `Datum.frame(normal="+z", turn=90deg)` → u +y, v −x.
  - **Face-based:** `Datum.offset(base.top, 3mm)` on a 30×20×10 box → origin (0,0,13).
  - **Frozen through later features:** after a later `Holes` through `base.top`, a later boss on it, a later `Fillet` of its edges and a `Shell` open at the bottom, that datum's frame is unchanged.
  - **Moves only with its params:** across 20 parameter sets (`random.Random("m2a-datums")`), a datum built from params (`Datum.offset(origin, h)`) moves only when `h` changes. A face-based datum follows only its face's nominal frame.
  - **Cache round trip:** a build with a cache, then a hit, gives equal `Built.datums` frames. A datum-only change misses.
- `tests/kernel/test_fuzz_datums.py` (Hypothesis, `ci` profile): random chains of `offset`/`frame`/`offsets` over origin and box faces, with random heights, normals from the six strings and random turns. Invariants:
  - every frame is right-handed and unit (`|u×v − n| < 1e-9`, `|u|=|v|=|n|=1`);
  - a face-based datum with offset 0 lies in its face's plane (origin within 1e-6 mm, n parallel).

---

### Task 3: Sketches, `Extrude` add and cut, and feature placement (`.on(…, lift, turn)`, `.at()`)

**Files:**
- Create:
  - `src/aicad/core/sketch.py`, `src/aicad/core/placement.py`;
  - `tests/core/test_sketch.py`, `tests/kernel/test_extrude.py`, `tests/kernel/test_placement.py`;
  - `tests/fixtures/projects/m2a_practice/project.toml` and `parts/{hex_organizer,cable_clip,shelf_bracket,pillow_block,picture_frame_rail,sliding_box,knob,wall_hook}.py`;
  - `tests/test_m2a_practice.py`.
- Modify:
  - `src/aicad/core/features.py` (`Extrude`, `Placed` on the placement mixin, `SideRef`);
  - `src/aicad/core/graph.py` (`Ref.key`, `Ref.index`);
  - `src/aicad/kernel/evaluate.py` (`_apply` for `Extrude`, `placement_frame`, `why_no_face` for cut roles);
  - `src/aicad/kernel/frames.py`;
  - `src/aicad/kernel/explain.py` (the cut no-effect cause reused);
  - `src/aicad/diagnostics.py` (`invalid-sketch` into `STOPPING`);
  - `src/aicad/__init__.py` (`Sketch`, `Extrude`);
  - spec §3.4 only if an implementation detail needs recording.

**Interfaces:**
- *Consumes:*
  - Task 1's `kernel.sketch.sketch_face`, `ops.extrude`, `ops.extrude_cut` and keyed `Tag`s;
  - Task 2's `FrameRef`, `DatumRef`, `Built.frame_of`, `direction`, `Frame.turned`/`moved_along`.
- *Produces:*
  - `core.placement.Placement(ref: FrameRef | None, offset: tuple[float, float], lift: float, turn: float, source: str | None)` (mm, deg);
  - `core.placement.Placeable` with:
    - `.on(ref, offset=(0*mm, 0*mm), lift=0*mm, turn=0*deg)`;
    - `.at(x, y, z=0*mm, turn=0*deg)`;
    - `_set_placement(p: Placement) -> Self` (overridden by `Sketch` to return a copy);
  - `core.sketch.Sketch` (frozen) with:
    - `Sketch.rect(du, dv)`, `Sketch.circle(r)`, `Sketch.slot(length, width)`;
    - `Sketch.polygon(n=None, *, across_flats=None, across_corners=None, points=None)`;
    - `Sketch.d_shape(d, across_flat)`;
    - fields `kind`, `dims`, `keys: tuple`, `placement`;
  - `core.sketch.InvalidSketchError` (code `invalid-sketch`);
  - `core.features.Extrude(sketch, depth=None, taper=0*deg, cut=False)` with `ROLES = ("start", "end", "side")` and `role_names() -> list[str]`;
  - `core.graph.Ref(node, role, source=None, key=None, index=None)`;
  - `core.graph.SideRef(Ref)` (subscriptable: `feature.side["+u"]`);
  - `Feature.role_names() -> list[str]`;
  - `Feature.aliases() -> dict[str, str]` (empty here);
  - `kernel.evaluate.placement_frame(body: TaggedShape | None, datums: dict[tuple[Datum, int | None], Frame], placement: Placement, owner: Feature) -> Frame`.

**Design:**
- **`Sketch`** is a value (spec §3.4), not a feature: it has no path and is never assigned.
  - Each constructor validates and stores mm floats:
    - `rect` needs `du, dv > 0`;
    - `circle` needs `r > 0`;
    - `slot` needs `length > width > 0`;
    - `polygon(n, across_flats=|across_corners=)` needs `n >= 3` and exactly one size (`bad-feature-args` for both or neither). It computes counterclockwise points with edge 0's outward normal +u;
    - `polygon(points=[...])` needs ≥ 3 points, no zero-length edge, no self-intersection (a pure segment test), non-zero area, and is kept in the order given; clockwise input is `invalid-sketch` too, since edge numbering is defined counterclockwise;
    - `d_shape` needs `0 < across_flat < d`.
  - A violation is `invalid-sketch` at the sketch's line, e.g.:
    - `slot length 8mm must be longer than its width 10mm`;
    - `polygon points cross: edge 1 meets edge 3`;
    - `d_shape across_flat 12mm must be between 0 and d 10mm`.
  - A non-length size is `unit-mismatch`.
  - Its placement methods return a **new** `Sketch`.
- **Placement** (spec §3.3), shared by `Sketch`, `Placed` features (`Box`, `Cylinder` today; `Extrude` takes its sketch's) and, in Task 7, `Part`:
  - `.on(ref, offset=(u, v), lift=h, turn=a)`: `ref` is one planar face ref, a `Datum`, a `DatumRef` or an origin. `turn` is an angle (`unit-mismatch` otherwise).
  - `.at(x, y, z=0*mm, turn=0*deg)` is `.on(<owner origin>, offset=(x, y), lift=z, turn=turn)`. The owner is not known before assignment, so `ref=None` means "the owner's origin", resolved at evaluation.
  - The target frame is the ref's frame, offset along u and v, moved `lift` along n, and turned `turn` about n (`Frame.turned`).
  - The placed thing's (+x, +y, +z) land on (u, v, n).
  - The existing `.on(face, offset=(u, v))` keeps its meaning exactly (the Box and Cylinder tests stay green).
- **`Extrude(sketch, depth=None, taper=0*deg, cut=False)`**:
  - `sketch` must be a `Sketch` (`bad-feature-args` otherwise).
  - `taper != 0` → `bad-feature-args` (`Extrude taper= arrives in M2b`).
  - An add without `depth` → `bad-feature-args` (`an add Extrude needs a depth`).
  - `depth` is positive (`invalid-size`).
  - `inputs()` is the sketch placement's face refs.
  - Roles:
    - `extrude.start`/`.end` are `Ref`s;
    - `extrude.side` is a `SideRef` (every side);
    - `extrude.side["+u"]` is `Ref(extrude, "side", key="+u")`;
    - a key the sketch lacks is `unknown-role`: `pocket.side has no key '+w' (keys: +u, -u, +v, -v)`;
    - `side[k]` of a circle is `unknown-role` (`a circle has one side: use side`).
  - `role_names()` gives `["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]` for a rect, and `["start", "end", "side"]` for a circle.
- **Evaluation.** `_apply(Extrude)`:
  1. `frame = placement_frame(...)`;
  2. `sf = sketch_face(sketch.kind, sketch.dims, frame)`;
  3. add: `fuse(body, ops.extrude(feature, sf, depth), feature)` (or the body itself when it is the first);
  4. cut: `ops.extrude_cut(body, sf, depth, feature)`.

  A cut with no body is `needs-body`. A cut that misses is `no-effect` with the existing bounds cause (§5.5).
- **`why_no_face`**:
  - a cut's `start` reads `never produced (a cut Extrude's start is its opening, which has no face)`;
  - a through cut's `end` reads `never produced (a through cut has no floor)`;
  - a placed add Extrude's `start` fused into the face it was placed on keeps the 1d merge hint, now suggesting `end`.
- **Practice parts** (the success criterion "the missing generic subtract is expressible"): one conventional-design `Part` each, in `tests/fixtures/projects/m2a_practice/parts/`, using only M2a spellings:
  - `hex_organizer.py`: a block with 3 hex sockets `Extrude(Sketch.polygon(6, across_flats=…).on(block.top, offset=…), depth, cut=True)`, their entries chamfered (`Chamfer(0.5*mm, edges_between=(block.top, socket.side))`);
  - `cable_clip.py`: a snap slot `Extrude(Sketch.slot(…), cut=True)` through a C body;
  - `shelf_bracket.py`: two slotted mounting holes, one `Extrude(Sketch.slot, cut=True)` each (Task 5 turns them into a pattern);
  - `pillow_block.py`: two slotted base holes, and the 608 bore as `Holes(fit(BEARING_608, "press"))`;
  - `picture_frame_rail.py`: a rebate as `Extrude(Sketch.rect(...), depth, cut=True)` along a rail's back edge;
  - `sliding_box.py`: a lid groove as a rect cut along an inner wall (`.on(side, lift=…)` placement);
  - `knob.py`: a D-flat bore `Extrude(Sketch.d_shape(6*mm, 4.5*mm).on(body.bottom), 12*mm, cut=True)`;
  - `wall_hook.py`: countersunk holes, `Chamfer(d, edges_between=(plate.top, holes.wall))`.

**Tests:**
- `tests/core/test_sketch.py`:
  - one test per `invalid-sketch` rule above, each with its message;
  - `Sketch.rect(0*mm, 5*mm)` → `invalid-sketch`;
  - `Sketch.polygon(6)` → `bad-feature-args`;
  - `Sketch.polygon(6, across_flats=10*mm).keys == (0, 1, 2, 3, 4, 5)`;
  - the regular hexagon's edge 0 midpoint lies on +u at 5 mm;
  - `Sketch.rect(...).on(f)` returns a new object and leaves the original unplaced;
  - `Extrude(Sketch.rect(…))` (add, no depth) → `bad-feature-args`;
  - `Extrude(…, taper=2*deg)` → `bad-feature-args`;
  - `Extrude(Box(...))` → `bad-feature-args`;
  - `e.side["+w"]` → `unknown-role` with the key list;
  - `role_names()` for each sketch kind.
- `tests/kernel/test_extrude.py`:
  - an add rect extrude in the default pose reproduces the spec §5.2 M2 frames table rows for rect and circle (n, u, v of `start`, `end`, `side[±u]`, `side[±v]`);
  - the cut row: `Extrude(Sketch.rect(10*mm, 6*mm).on(box.top), 4*mm, cut=True)` gives `end` n +z u +x v +y (nominal), and `side[+u]` n −x with no nominal frame (centroid fallback);
  - a through cut: `pocket.end` has no face and inspect-style `why_no_face` says `never produced (a through cut has no floor)`;
  - `pocket.start` → `never produced (a cut Extrude's start is its opening, which has no face)`;
  - a cut into empty space → `no-effect` with the bounds cause;
  - a cut with no body → `needs-body`.
- `tests/kernel/test_placement.py`:
  - `.at(10*mm, 5*mm, 3*mm)` of a Box puts its `start` centre at (10, 5, 3);
  - `.at(0, 0, turn=90*deg)` turns a 30×10 rect so its `side[+u]` points +y;
  - `.on(base.top, offset=(5, 0), lift=2*mm)` floats 2 mm above → `invalid-solid` (`does not touch the body`), and with `lift=0` it fuses;
  - `.on(Datum.offset(origin, 10*mm))` puts `start` at z=10;
  - `.on(levels[1])` uses datum 1;
  - `.on(base.side)` of a Cylinder → `not-planar` (the existing test's message unchanged);
  - `.on(base.top, turn=30*deg)` turns `side[+u]` 30° counterclockwise seen from +z.
- `tests/test_m2a_practice.py`: every practice part builds through `build_file` with no error and no `deprecated` row, and passes its `checks()`. Also:
  - the hex organizer: `distance(block.socket1.side[0], block.socket1.side[3])` measures `across_flats` (± 1e-6); each socket has 6 wall faces;
  - the knob: `knob.bore.side[flat]` is planar and `knob.bore.side[arc]` is cylindrical with diameter 6 mm;
  - the wall hook: the countersink faces `wall_hook.countersink.faces` are conical;
  - the picture frame rail's rebate floor has a nominal frame. It stays put when a second pocket is added in a variant class in the test.
- `tests/test_codes.py`: `invalid-sketch` stops the build (added to the parametrised list).

---

### Task 4: `Box` and `Cylinder` as `Extrude` shorthands, aliases, canonical fingerprints

**Files:**
- Create:
  - `tests/kernel/test_aliases.py`;
  - `tests/fixtures/golden/enclosure_1d.json` (captured **before** changing any code in this task);
  - `tests/fixtures/golden/wall_bracket_1d.json`;
  - `tests/fixtures/golden/bookshelf_1d.json`.
- Modify:
  - `src/aicad/core/features.py` (`Box`, `Cylinder` subclass `Extrude`; `ALIASES`; `Placed` removed or kept as the shared base);
  - `src/aicad/refs/tags.py` (alias normalisation and display);
  - `src/aicad/kernel/evaluate.py` (`_apply`: one `Extrude` path; `_OPPOSITE` in canonical terms);
  - `src/aicad/kernel/fingerprint.py` (`describe` uses `Tag.canonical()`);
  - `src/aicad/kernel/serialize.py` (tags stored canonical);
  - `tests/kernel/test_derived_roles.py` (only if `PRIMITIVE_ROLES` needs the canonical names added);
  - spec §5.4 (one sentence: fingerprints name faces canonically).

**Interfaces:**
- *Consumes:* Task 3's `Extrude`, `Placeable`, `Feature.role_names()`/`aliases()`; Task 1's `Tag.canonical()`.
- *Produces:*
  - `Box(Extrude)` and `Cylinder(Extrude)`;
  - `Box.ALIASES = {"top": ("end", None), "bottom": ("start", None), "right": ("side", "+u"), "left": ("side", "-u"), "back": ("side", "+v"), "front": ("side", "-v")}`;
  - `Cylinder.ALIASES = {"top": ("end", None), "bottom": ("start", None)}`;
  - `Box.ROLES` = canonical roles plus alias names (so `type(Box).ROLES` still lists `top`, …, and `_every_op` stays valid);
  - `Tag.__post_init__` normalises an alias role to `(role, key)` when `type(feature)` has `ALIASES`;
  - `Tag.__str__` shows the alias for a class with `ALIASES` (display follows the feature class, spec §3.4);
  - `Tag.canonical()` shows the canonical name;
  - `fingerprint.describe()` uses canonical names.

**Design:**
- **Capture first.** Before any change, run `describe()` on the 1d enclosure (`examples/enclosure`), the wall bracket and the 1d bookshelf, and store each as JSON (`tests/fixtures/golden/*_1d.json`). They are the "same geometry fingerprint as before" baseline of the M2a success criterion.
- **`Box(dx, dy, dz)`** is `Extrude(Sketch.rect(dx, dy), dz)` and **`Cylinder(r, h)`** is `Extrude(Sketch.circle(r), h)` (spec §3.4):
  - same geometry, tags and frames;
  - `Box` sizes keep `invalid-size` (the existing tests);
  - `feature.size`, `feature.r` and `feature.h` stay readable;
  - their `.on()`/`.at()` place the rect or circle as Task 3 does.
- **Aliases are one tag, two names** (spec §5.2): `Tag(box, "top") == Tag(box, "end")`, and `Tag(box, "right") == Tag(box, "side", key="+u")`.
  - `box.top` and `box.end` resolve to the same faces.
  - `box.side` is every side, and `box.side["+u"]` is `right`.
  - `str()` of a Box tag is the alias (`bracket.base.top`), so every existing message, path and test string is unchanged.
  - `Tag.canonical()` is `bracket.base.end`.
  - `Box.aliases()` gives `{"top": "end", "bottom": "start", "right": "side[+u]", "left": "side[-u]", "back": "side[+v]", "front": "side[-v]"}`.
  - `role_names()` stays canonical.
- **Fingerprints** (`describe`) name tags with `Tag.canonical()`, so `Box` and `Extrude(Sketch.rect)` fingerprint identically.
- **The kernel `ops.box`/`ops.cylinder`** keep their string-feature roles for kernel tests, the fuzzer and hole tools. The DSL no longer calls `ops.box`.
- If the spike (Task 1) found a `MakePrism` vs `MakeBox` difference, **stop**: this task is blocked until the spike's NO-GO is reviewed.

**Tests:**
- `tests/kernel/test_aliases.py` (the §8.8 aliases row):
  - `Box(30,20,10)` and `Extrude(Sketch.rect(30,20),10)` in same-named parts: equal `fingerprint()`, and for each alias/canonical pair (`top`/`end`, `front`/`side[-v]`, …), the same faces (`FaceKey` sets equal) and the same nominal frame;
  - the same with a `Cylinder` and a circle extrude, including after `.on(other.top, offset=…)` and after a `Holes` through `top`;
  - `str(Ref(box, "end").tag) == "p.base.top"`, and `Ref(box, "end").tag.canonical() == "p.base.end"`.
- **Golden compatibility** (`tests/kernel/test_aliases.py::test_1d_examples_keep_their_geometry`): for each golden, today's `describe()` equals the golden with its Box/Cylinder tag names mapped through `ALIASES` to canonical names. The mapping uses the recorded tree to know which features are Boxes and Cylinders; nothing else changes.
- Hypothesis (`ci`): random sizes and placements, each built once as `Box` and once as `Extrude(Sketch.rect)` (drawn at random), give identical fingerprints (§8.8 fuzz column).
- The full suite passes unchanged. In particular `tests/kernel/test_evaluate.py`, `test_nominal_frames.py`, `test_no_face_hint.py`, `test_face_frames.py`, `test_examples.py` and `test_cache.py` keep their Box role strings.

---

### Task 5: Feature patterns — `.at_each`, `Pose`, `grid`, `polar`, `.on(pattern)`, `Holes.through()` of several faces

**Files:**
- Create: `tests/core/test_patterns.py`, `tests/kernel/test_patterns.py`, `tests/kernel/test_fuzz_patterns.py`.
- Modify:
  - `src/aicad/core/pattern.py` (`Pose`, `grid`, `polar`, `poses`);
  - `src/aicad/core/placement.py` (`at_each`, `.on(list | pattern)`);
  - `src/aicad/core/features.py` (feature patterns, `Holes.through(...)` of several faces, `FeatureInstance`);
  - `src/aicad/kernel/evaluate.py` (`_apply` per instance, `index=`);
  - `src/aicad/kernel/ops.py` (`holes(..., index=)`);
  - `src/aicad/__init__.py` (`Pose`, `grid`, `polar`);
  - `tests/fixtures/projects/m2a_practice/parts/shelf_bracket.py` and `pillow_block.py` (their slots become one `at_each`).

**Interfaces:**
- *Consumes:* Task 2's `PatternMixin`, `DatumPattern`/`DatumRef`, `frame_refs`; Task 3's `Placement`/`Placeable`, `Extrude`, `Sketch`; Task 1's `Tag(index=)`, `ops.extrude(index=)`.
- *Produces:*
  - `core.pattern.Pose(u, v, n=0*mm, turn=0*deg)`;
  - `core.pattern.grid(nu, nv, pitch_u, pitch_v) -> list[Pose]`;
  - `core.pattern.polar(n, radius, start=0*deg) -> list[Pose]`;
  - `core.pattern.poses(value, what, source) -> list[Pose]`;
  - `Placeable.at_each(poses) -> Self`;
  - `Placement.poses: tuple[Pose, ...] | None`;
  - `Placement.targets: tuple[FrameRef, ...] | None` (from `.on(pattern or list)`);
  - `Feature.count -> int` (1 for a non-pattern);
  - `Feature.__getitem__(i) -> FeatureInstance`, where `FeatureInstance(feature, index)` exposes roles as `Ref(..., index=i)`;
  - `Holes.through(face | list | pattern ref)`.

**Design:**
- **Poses** (spec §3.5): `(u, v)`, `(u, v, n)` or `Pose(u, v, n, turn)`.
  - After `.on(ref)` they are in `ref`'s frame, from the `.on()` point (offset and lift applied, then the pose). Alone, they are in the owner's origin frame.
  - `grid` is centred and row-major: index `j*nu + i` at `u = (i - (nu-1)/2)*pitch_u`, `v = (j - (nv-1)/2)*pitch_v`.
  - `polar` puts pose i at angle `a = start + i*360deg/n` at radius `r` (`u = r cos a`, `v = r sin a`) with `turn=a`, so each faces out.
  - An empty pose list is `bad-feature-args` (`at_each() needs at least one pose`).
  - A pose that is not a pair, a triple or a `Pose` is `bad-feature-args`.
- **One node.** `.at_each()` makes the feature a pattern: one graph node with `count == len(poses)`.
  - Each instance is evaluated as its own application, in index order, with its tags carrying `index=i`. Add instances are fused one at a time; cut instances are cut one at a time.
  - `standoffs[2].top` is `Ref(standoffs, "end", index=2)` (through the alias).
  - `standoffs.top` is the set over every instance.
  - An index past the end is `unknown-role` (`standoffs has 4 instances (0-3)`).
  - A slice gives a list of `FeatureInstance`s.
- **`.on(pattern_ref)`** places one instance per element (spec §3.5):
  - a `DatumPattern` or a slice of one;
  - a feature pattern's set role (`standoffs.top`, expanded to `[standoffs[i].top]` at record time from `count`);
  - a list of refs.

  Numbering follows that order from 0. A plain ref that resolves to several faces at evaluation is still `reference-cardinality` (indices never come from geometry).
- **`Holes.through(several)`** drills `at` on each face in order and is a pattern with the same count. Its tags are `Tag(inserts, "wall", index=i)` and `bottom` likewise, so `inserts[2].wall` names one instance.
- **Instance frames.** Each add instance's planar faces get nominal frames keyed by their indexed tag. `Built`/`FaceSet` need no other change (sets come from `Tag.matches`).
- The two practice slots become `Extrude(Sketch.slot(...).on(plate.top).at_each([(-u, 0*mm), (u, 0*mm)]), cut=True)`.

**Tests:**
- `tests/core/test_patterns.py`:
  - `grid(2, 3, 10*mm, 5*mm)`: 6 poses, index 1 at (5, −5), index 4 at (−5, 5);
  - `polar(4, 10*mm)` pose 1 at (0, 10) with turn 90deg;
  - `at_each([])` → `bad-feature-args`;
  - `at_each([(1*mm,)])` → `bad-feature-args`;
  - `standoffs[4]` of 4 → `unknown-role`;
  - `standoffs[1:3]` has indices 1 and 2;
  - `.on(levels[1:])` of a Box makes `count == len(levels) - 1`, and its instance 0 sits on `levels[1]`.
- `tests/kernel/test_patterns.py` (the §8.8 patterns row):
  - **Instances:** 4 standoffs by `.at_each(corners)`: `standoffs.top` has 4 faces and `standoffs[2].top` has 1 face at corner 2's position.
  - **Index stability:** instance i keeps its index and face position across a 20-set sweep of `boss_d`, `hole_dx` and `hole_dy` (`random.Random("m2a-patterns")`). Appending a fifth pose adds only index 4, and instances 0–3 are unchanged.
  - **Holes through a pattern:** `Holes(d, depth).through(standoffs.top)` gives `inserts.count == 4` and `inserts[1].wall` on standoff 1.
  - **Overlap:** overlapping hole instances in one `Holes` merge (Task 1's fused tools).
  - **polar:** `polar(8, 20*mm)` ribs on a cylinder top: 8 instances, and instance 2's `side[+u]` normal is at 90° + the rib's own orientation.
  - **Nominal frames:** `standoffs[3].top`'s nominal frame is unchanged by a boss added on `standoffs[0].top`.
- `tests/kernel/test_fuzz_patterns.py` (Hypothesis): random pose lists (1–8 poses, random turns), for Box and cut patterns. Invariants:
  - `count == len(poses)`;
  - the union of the instances' faces equals the set ref's faces;
  - each instance's indexed faces are non-empty for an add pattern whose instances do not overlap;
  - removing the last pose leaves instances 0..n−2 at the same face centroids.
- The shelf bracket and pillow block practice tests from Task 3 still pass with the pattern spelling.

---

### Task 6: Scoped world selectors `feat.face(d)`

**Files:**
- Create: `tests/kernel/test_selectors.py`.
- Modify:
  - `src/aicad/core/graph.py` (`Feature.face`, `SelectorRef`);
  - `src/aicad/kernel/evaluate.py` (`concrete_ref`, used by `_face`, `Built.faces`, `Built.frame_of`).

**Interfaces:**
- *Consumes:* Task 4's canonical tags and aliases; Task 5's feature patterns (`count`, indexed tags); nominal frames in `TaggedShape.frames`.
- *Produces:*
  - `Feature.face(direction: str | tuple) -> SelectorRef`;
  - `core.graph.SelectorRef(Ref)` with `.direction: Vec` and `.text: str` (`"-z"`, or the rounded tuple);
  - `kernel.evaluate.concrete_ref(local_body: TaggedShape, ref: Ref) -> Ref` (a `SelectorRef` becomes the role `Ref`; any other ref is returned as is);
  - `Built.selected(ref: SelectorRef) -> Ref` (for inspect and measure).

**Design:**
- `feat.face("-z")` (spec §3.4) is a `SelectorRef`. Resolution happens where the ref is used, against the owning part's **local** body (never the placed one, so a joint cannot retarget it):
  1. For each role tag of `feat` (canonical, keyed sides separate, per instance for a pattern), take its nominal normal. A role without a nominal frame counts only if all its faces are planar with one normal. Curved roles never match.
  2. Pick the role whose normal is closest in angle to the direction, within 45°.
  3. No candidate, or two within 1e-9 rad of each other, is `reference-cardinality`: `bracket.post.face(-z): no face role points within 45deg of -z (start: -y, end: +y, side[+u]: +x, …)` or `… two roles point equally close to +x: side[+u] (+x), …`.
  4. On a pattern, `standoffs.face(-z)` must pick the same role name on every instance, else `reference-cardinality` listing the instances. It then resolves to the set role.
- Once chosen, it is an ordinary role reference: deterministic and never `fragile-reference`.
- `str()` is `bracket.post.face(-z)`.
- `Feature.face` is a method, so `face` stays usable as the derived role of `Fillet`/`Chamfer` (`round.face[a, b]`, brackets) and in paths (`round.face(-z)`, parentheses).

**Tests:**
- `tests/kernel/test_selectors.py` (the §8.8 scoped-selectors row):
  - A Box in the default pose: `face("-z")` is `start`/`bottom`, `face("+x")` is `side[+u]`, and `face((0.9, 0.1, 0))` is `side[+u]`.
  - A Box placed `.on(x.bottom)` (upside down): `face("-z")` is `end`, which is the friction-log item 4 fix.
  - `face((1, 1, 0))` → `reference-cardinality` listing both sides with their directions.
  - A Cylinder's `face("+x")` → `reference-cardinality` (curved side excluded, no role within 45°).
  - A pocket's `face("-x")` resolves through the wall's current planar normal (no nominal frame).
  - `standoffs.face("+z")` is the set of 4 tops.
  - A `polar` pattern whose instances disagree → `reference-cardinality`.
  - **Sweep:** across 20 dimension sets and turns of the feature's own `.on(…, turn=)`, `face(d)` keeps the same role.
  - **Brute force (Hypothesis):** random boxes and extrudes with random turns. The selected role equals a brute-force search over every face's nominal normal.
  - A feature using `post.face("-z")` in `.on()` builds, and its placement equals `.on(post.start)`.

---

### Task 7: `Assembly`, the `Part`-with-children deprecation, and placing children (`.at()`, `.on()`)

**Files:**
- Create:
  - `tests/core/test_assembly.py`, `tests/kernel/test_child_placement.py`;
  - `tests/helpers.py` (`without_deprecated(diagnostics)`).
- Modify:
  - `src/aicad/core/part.py` (`Assembly`, `Part.at`/`on`, `_placement`, `_deprecations`, `assembly-feature`, `needs-body`);
  - `src/aicad/kernel/evaluate.py` (`_placement_order`, assembly datums, `Built.placed_by`);
  - `src/aicad/kernel/frames.py` (`placement_transform`);
  - `src/aicad/_build.py` (collect `deprecated` rows);
  - `src/aicad/diagnostics.py` (`deprecated` into `ADVISORY`; `assembly-feature` into `STOPPING`);
  - `src/aicad/checks.py` (`fits(inside=assembly)` → `needs-body`);
  - `src/aicad/project.py` (an `Assembly` subclass is a part candidate);
  - `src/aicad/__init__.py` (`Assembly`);
  - `tests/test_examples.py` (the enclosure's "no diagnostics" test accepts exactly its `deprecated` row);
  - any other existing test that asserts no diagnostics on a `Part` with children, via `without_deprecated` only;
  - spec §3.1 only if the deprecation text needs its milestone suffix recorded.

**Interfaces:**
- *Consumes:* Task 2's `Part.origin`, `Datum`, `Built.frame_of`, `LocalBody`; Task 3's `Placement`/`Placeable`, `placement_frame`; Task 5's `Placement.poses` (not used by parts until Task 8).
- *Produces:*
  - `core.part.Assembly(Part)`;
  - `Part.kind -> "part" | "assembly"` (a read-only property, reserved);
  - `Part.at(x, y, z=0*mm, turn=0*deg) -> Self`;
  - `Part.on(ref, offset=(0*mm, 0*mm), lift=0*mm, turn=0*deg) -> Self`;
  - `Part._placement: Placement | None`;
  - `Part._deprecations: list[Diagnostic]`;
  - `core.part.BODY_FEATURES: tuple[type, ...]`;
  - `kernel.frames.placement_transform(target: Frame) -> gp_Trsf` (the child's origin frame onto `target`, co-directed);
  - `kernel.evaluate._placement_order(part) -> list[Step]`, where `Step = ("place", child) | ("datum", Datum) | ("joint", Joint)`, joints joining in Task 9;
  - `Built.placement_of(child_name) -> dict` (the §4.3 placement record, used by Task 11's tree).

**Design:**
- **`Assembly(Part)`** (spec §3.1). It is a subclass, so every `isinstance(x, Part)` (loading, checks, overrides) accepts it. In its `build()`:
  - assigning a body feature (`Box`, `Cylinder`, `Extrude`, `Holes`, `Fillet`, `Chamfer`, `Shell`; M2b adds `Revolve`, `Loft`, `Split`, `Draft`) is `assembly-feature`: `enclosure.plate: an Assembly has no body, so it cannot record the Box 'plate'; put it in a Part and add that part here`;
  - a `Datum` is allowed, built from its own origin, its own datums, or a child's port;
  - it has no body (`Built.body is None`);
  - `fits(x, inside=self)` is `needs-body`, with the message `an Assembly has no body; name the part to fit inside`;
  - `mass()` sums its parts (the existing measure already walks subtrees).
- **Deprecated `Part` with children** (spec §3.1, §3.7). After a `Part` (not an `Assembly`) records with children, it gets one `deprecated` warning at its class line. The message is either:
  - no body features: `enclosure is a Part with child parts and no body: declare it class Enclosure(Assembly) (a Part with child parts is an error from M3)`;
  - body features too: `bracket_kit has a body and child parts: move the body into its own Part and make bracket_kit an Assembly (a Part with child parts is an error from M3)`.

  The part builds exactly as in 1d. `_build` collects every part's `_deprecations` into the diagnostics. They are not lints: they are reported on a failed build too, as far as recording got.
- **Placing a child** (spec §3.3):
  - `child.at(...)`/`child.on(ref, ...)` set `child._placement` (a `Placement`) and return the child, so `self.right = Bracket(bolt=M4).at(600*mm, 0*mm, 0*mm)` works.
  - `ref` may be the owner's origin or datum, or a direct child's **port** (checked against the port rules in Task 9; until then a child's face port). A child's own origin or face is `encapsulation`, since the one thing a parent knows without a port is the child's own origin, which it places.
  - A second `.at()`/`.on()` on a placed child is `bad-joint` (`bookshelf.back is already placed (by .at() at parts/bookshelf.py:40)`). `bad-joint` is added to `STOPPING` here, beside the existing `bad-mate`, which Task 9 removes.
  - An unplaced child sits at the owner's origin (`{"by": "origin"}`).
  - `.on()` of a child is co-directed: the child's origin frame is put onto the target frame (`placement_transform`), unlike a joint.
- **Evaluation order.** `evaluate()` builds each child, then walks `_placement_order(part)`, a dependency sort over:
  - placements (which depend on their ref's owner being placed);
  - assembly datums (which depend on their base);
  - 1d mates, kept as today until Task 9.

  A cycle is the existing `mate-cycle` (renamed in Task 9).
- **Assembly datums** are evaluated there into `Built.datums` in the assembly's own frame.
- **Reserved names.** `at`, `on`, `at_each`, `kind` and `origin` are reserved for features, children, ports and params, via properties or `_WHY` entries (e.g. `'at' is reserved by aicad (it places a part: .at(x, y, z)); use a different attribute, e.g. 'at_pos'`).

**Tests:**
- `tests/core/test_assembly.py`:
  - An `Assembly` recording a `Box` → `assembly-feature` with the message above; one recording a `Datum.offset(self.origin, 10*mm)` records fine.
  - `Part.kind`/`Assembly.kind`.
  - A `Part` with children and no body → one `deprecated` warning at the class line with the first message; with a body → the second message. An `Assembly` with the same children → no `deprecated` row.
  - `deprecated` is not allowable (`allow("deprecated", reason=…)` → `cannot-allow`, ADVISORY wording) and never makes `ok` false.
  - `.at()` twice → `bad-joint`.
  - `.on(self.child.body.top)` → `encapsulation`.
  - `.on(self.child.origin)` → `encapsulation`.
  - `self.at = Box(...)` → `reserved-name`.
  - `fits(self.lid, inside=self)` in an Assembly → `needs-body`.
  - A file defining one `Assembly` subclass loads as its main part.
- `tests/kernel/test_child_placement.py` (the placements half of §8.8's joints-and-placements row):
  - `Bracket().at(600*mm, 0*mm, 0*mm)` moves the child's body bounds by +600 in x;
  - `.at(0, 0, turn=90*deg)` turns +x onto +y;
  - `.on(self.levels[2])` puts the child origin at that datum's origin with co-directed axes (1e-6 mm);
  - `.on(self.left.shelf_port, offset=(10*mm, 0*mm), lift=5*mm)` lands on the port frame, offset and lifted;
  - placements chained through ports place correctly whatever order they are declared in;
  - each child's `local_body` is unchanged by placement (printed as modelled);
  - the transform is rigid and proper (determinant +1) for random frames (Hypothesis, the §8.8 fuzz column: random frames, offsets and turns).
- `tests/test_examples.py`: the 1d enclosure test now expects exactly its `deprecated` warning for the `Part` with children (the `mate()` warning arrives in Task 9).

---

### Task 8: Part patterns, pattern overrides, one body per class

**Files:**
- Create: `tests/core/test_part_patterns.py`, `tests/test_part_pattern_cache.py`.
- Modify:
  - `src/aicad/core/part.py` (`Part.at_each`, `.on(pattern)` for parts, `PartPattern`, instance naming);
  - `src/aicad/project.py` (`Overrides`: whole-pattern keys, and `bad-override` for an indexed key);
  - `src/aicad/checks.py` (`no_interference`/`fits` accept a `PartPattern` and an `Assembly`);
  - `src/aicad/kernel/measure.py` (the check bodies of a pattern: every instance);
  - `src/aicad/kernel/evaluate.py` (instance placement from poses/targets).

**Interfaces:**
- *Consumes:* Task 5's `Pose`/`poses`/`Placement.poses`/`Placement.targets`/`PatternMixin`; Task 7's `Part.at`/`on`, `_placement_order`, `placement_transform`; Task 2's `DatumPattern`.
- *Produces:*
  - `Part.at_each(poses) -> PartPattern`;
  - `Part.on(pattern_or_list) -> PartPattern` (when given a pattern or a list);
  - `core.part.PartPattern(PatternMixin)` with `.instances: list[Part]` and `.prototype`;
  - `PartPattern[i] -> Part`;
  - instance `_name == "posts[2]"` (path `bookshelf.posts[2]`);
  - instance `_pattern = (pattern, i)`;
  - `Overrides` matches `bookshelf.posts.height` for every instance.

**Design:**
- **`self.posts = Post(...).at_each(poses)`** (spec §3.5):
  - The constructed part is the prototype. Assignment registers `count` instances named `posts[0]` … `posts[n-1]`, each a fresh copy (same class, params and external state, as `_build._fresh_copy` does) with placement pose i.
  - `self.posts` holds the `PartPattern`.
  - `part.children` lists the instances, in order.
  - `.on(self.levels[1:])` makes one instance per datum, from index 0.
- **One class, one set of params** (spec §3.5): every instance has the prototype's params. An override on the pattern (`bookshelf.posts.height=1500mm`) applies to every instance. An indexed override (`bookshelf.posts[0].height`) is `bad-override`: `bookshelf.posts[0].height: a pattern's instances share their params; override bookshelf.posts.height, or give this part its own attribute`.
- **One body per class** (the M2a success criterion). The instances' cache keys are equal (key material holds no path), so with a cache the first instance is a miss and the rest are hits in the same build. `BuildResult.cache` lists `posts[0]` under `misses` and `posts[1..n-1]` under `hits`. Without a cache each instance is evaluated (documented in `evaluate`'s docstring).
- **Checks.** `no_interference(a, b)` and `fits(x, inside)` accept a `Part`, an `Assembly` (all its bodies) or a `PartPattern` (every instance). Anything else stays `not-a-child`.

**Tests:**
- `tests/core/test_part_patterns.py`:
  - 4 posts → children `posts[0..3]`, paths `bookshelf.posts[2]`;
  - `self.posts[4]` → `unknown-role`;
  - `at_each([])` → `bad-feature-args`;
  - an override `posts.height=1500mm` sets all four;
  - `posts[0].height=1500mm` → `bad-override` with the message above;
  - `.on(self.levels[1:])` for 5 levels → 4 instances whose placements name `levels[1]` … `levels[4]`.
- `tests/test_part_pattern_cache.py` (the success criterion "a 20-offset `.at_each` of a feature and of a part builds each body once"):
  - A part with `Box(...).at_each(20 poses)`: one miss (the part), and 20 instances in the tree.
  - An assembly with `Peg().at_each(20 poses)` built with a `BuildCache`: `misses == ["asm.pegs[0]"]` and `hits == [asm.pegs[1] … asm.pegs[19]]`.
  - A second build: all hits.
  - Instance 7's body bounds are offset by pose 7.
  - Stability: across a 20-set sweep of the pose pitch, instance i stays index i. Appending a pose adds only the last index (§8.8 patterns row, parts).
- `tests/kernel/test_checks.py`: `no_interference(self.back, self.posts)` checks every post. `fits` with a pattern `x` checks each instance.

---

### Task 9: `joint()` — offset, turn, flip; `mate` as its deprecated alias; frame-valued ports

**Files:**
- Create: `tests/core/test_joint.py`, `tests/kernel/test_joint.py`, `tests/kernel/test_fuzz_joints.py`.
- Modify:
  - `src/aicad/core/part.py` (`Joint`, `joint()`, `mate()` → deprecated alias, `Port.kind`, `port()` of datums, frames and forwarded ports, `Part.joints`, `mates` alias);
  - `src/aicad/kernel/frames.py` (`joint_transform`; `mate_transform` delegates);
  - `src/aicad/kernel/evaluate.py` (joints in `_placement_order`, `port_frame`, `joint-cycle`);
  - `src/aicad/kernel/lint.py` (`unused-port` counts joints and `.on()` of ports);
  - `src/aicad/kernel/measure.py` (`_jointed_faces`, formerly `_mated_faces`);
  - `src/aicad/diagnostics.py` (`joint-cycle`, `bad-port` in; `bad-mate`, `mate-cycle` out; `bad-joint` came in Task 7);
  - `src/aicad/__init__.py` (`joint`, keep `mate`);
  - `tests/test_codes.py` (rename the expected codes only);
  - `tests/test_examples.py` (the 1d enclosure now also expects its `mate` `deprecated` rows);
  - spec §4.2 only if wording drifts.

**Interfaces:**
- *Consumes:* Task 7's `_placement_order`, placement bookkeeping, `Built.placement_of`, `placement_transform`; Task 2's `Datum`/`DatumRef`/`Built.frame_of`; Task 6's `concrete_ref` (selectors in ports).
- *Produces:*
  - `core.part.Joint(anchor, moving, offset: tuple[float, float, float], turn: float, flip: bool)` (mm, deg; `Mate = Joint` kept as an import alias);
  - `joint(anchor, moving, offset=(0*mm, 0*mm, 0*mm), turn=0*deg, flip=False) -> None`;
  - `mate(anchor, moving)` (deprecated);
  - `Part.joints -> list[Joint]` (`Part.mates` returns the same list);
  - `Port.kind: "face" | "datum" | "frame" | "pattern"`;
  - `Part.port(name, ref, *, face=None, hardware=None)` (`face=` is used by Task 10);
  - `kernel.frames.joint_transform(anchor: Frame, moving: Frame, offset=(0.0, 0.0, 0.0), turn=0.0, flip=False) -> gp_Trsf`;
  - `kernel.evaluate.port_frame(built: Built, port: Port) -> Frame`.

**Design:**
- **`joint()`** (spec §3.6).
  - **Where:** inside an `Assembly`'s `build()`, or a deprecated `Part` with children. Outside `build()` it is `bad-joint`.
  - **`anchor`:** a `Datum`/`DatumRef` of the assembly itself, a port of the assembly, or a port of a direct child.
  - **`moving`:** a port of a direct child, possibly forwarded.
  - **`bad-joint` cases:**
    - a non-port or non-datum;
    - a part jointed to itself;
    - a child already placed by `.at()`, `.on()` or another joint, with a message naming the earlier placement and its line.
  - **`encapsulation`:** a child's datum, face or origin that is not a port.
  - **Hardware:** a mismatch is `port-mismatch`, as in 1d.
- **Frames** (spec §3.6, M2 decision). `joint_transform` moves the moving frame onto the target frame `T`:
  - `T` has origin `anchor.point(u, v, n)` of `offset` and, by default, faces the anchor: `T.n = −anchor.n`, `T.v = anchor.v`, `T.u = −anchor.u` (`anchor.flipped()`), then rotated by `turn` about `anchor.n`.
  - `flip=True` makes `T` coincide with the anchor instead (n along the anchor's n).
  - A positive n offset leaves a gap.
  - `mate_transform(anchor, moving)` is `joint_transform(anchor, moving)`, so every 1d mate places exactly as before.
- **Frame-valued ports.** `self.port(name, x)`:
  - a face ref → `kind "face"`;
  - a `Datum`/`DatumRef`/origin → `"datum"`;
  - a `Datum.frame(...)` → `"frame"`;
  - a direct child's `Port` → forwarded, keeping its kind.

  A `Feature` other than `Holes` (Task 10), a `Part`, or a non-reference is `bad-port`: `bracket.mount: port() takes a face, a datum, a frame or a Holes feature, got the Box 'base'`. `self.port("origin", self.origin)` is allowed; this is how a child exposes its origin (spec §3.2).
- **`port_frame(built, port)`**: a face port gives its nominal frame (or centroid frame); a datum or frame port gives the datum's frame. A curved face port used by a joint stays `not-planar`, which the existing test pins.
- **Deprecated `mate`.** `mate(a, b)` is `joint(a, b)`, plus one `deprecated` warning at its line: `mate() is deprecated: use joint(), which means the same (mate() is removed in M3)`.
- **Codes renamed at once, with no alias** (spec §3.7): `bad-mate` → `bad-joint`, `mate-cycle` → `joint-cycle` (`joint cycle: a -> b -> a`).
- **`unused-port`** (info): a child's port is used when a joint names it, a child's `.on()` names it, or a used port forwards it. The message becomes `port 'x' is not used by any joint`.
- **`fits` supports** follow joints (`_jointed_faces`), as they followed mates.

**Tests:**
- `tests/core/test_joint.py`:
  - `joint()` outside build → `bad-joint`;
  - joint of a `Box` → `bad-joint`;
  - a child placed by `.at()` then jointed → `bad-joint` naming the `.at()` line;
  - two joints moving one child → `bad-joint`;
  - a child's datum as anchor → `encapsulation`;
  - `self.port("origin", self.origin)` on the child makes it usable;
  - `port()` of a Box feature → `bad-port`, and of a part → `bad-port`;
  - `Port.kind` for a face, a datum, a `Datum.frame` and a forwarded port;
  - `mate()` → exactly one `deprecated` row at the mate line with the message above;
  - `Part.mates` returns the same joints as `Part.joints`.
- `tests/test_codes.py`: the 5 bad-mate/mate-cycle tests expect `bad-joint`/`joint-cycle`. `"bad-mate"` and `"mate-cycle"` appear nowhere in `src/`.
- `tests/kernel/test_joint.py` (the §8.8 joints row):
  - **Offset:** `joint(self.base.top_port, self.block.bottom_port, offset=(5*mm, 0*mm, 2*mm))` puts the block's bottom centre at the top centre + 5 u + 2 n, faces opposed (1e-6 mm).
  - **Turn:** `turn=90*deg` rotates the moving part about the anchor's n counterclockwise seen from n.
  - **Flip:** `flip=True` of a datum port onto a datum makes the frames coincide.
  - **1d mates:** they place identically to 1d; the enclosure fingerprint check comes in Task 12.
  - **Chains:** chains land the same whatever the declaration order; a cycle → `joint-cycle`.
  - **Selectors under turns:** a jointed-and-turned part still resolves `post.face("-z")` to its modelled `start` (the §8.8 scoped-selectors row, under joint turns).
  - **Bookshelf-style datum anchor:** `joint(self.back_plane, self.back.face, offset=(0, foot + span/2, 0))` stands a panel upright at the back.
- `tests/kernel/test_fuzz_joints.py` (Hypothesis): random anchor/moving frames, offsets, turns and flips. Invariants:
  - `joint_transform` is rigid and proper;
  - the moving frame's image equals the target frame within 1e-6 mm;
  - `flip` is an involution of the facing rule (`flip=False` result = `flip=True` result composed with a half-turn about v).
- `tests/kernel/test_lint.py`: `unused-port` counts a port used by `.on()`.

---

### Task 10: Hole-pattern ports, pattern joints, `ambiguous-joint`

**Files:**
- Create: `tests/kernel/test_pattern_joints.py`, `tests/kernel/test_fuzz_pattern_joints.py`.
- Modify:
  - `src/aicad/core/part.py` (`port()` of a `Holes` feature, `face=`, pattern-joint argument checks);
  - `src/aicad/kernel/frames.py` (`candidate_turns`);
  - `src/aicad/kernel/evaluate.py` (`PortFrame` with points, pattern joints);
  - `src/aicad/kernel/measure.py` (fits supports: every face of a pattern port);
  - `src/aicad/diagnostics.py` (`ambiguous-joint` into `STOPPING`).

**Interfaces:**
- *Consumes:* Task 5's `Holes.through(several)` and hole patterns; Task 9's `joint`, `port_frame`, `Port.kind`, `joint_transform`, `_jointed_faces`.
- *Produces:*
  - `Port.kind == "pattern"` and `Port.face: Ref | None`;
  - `kernel.evaluate.PortFrame(frame: Frame, points: list[tuple[float, float]] | None)`;
  - `port_frame(built, port) -> PortFrame`;
  - `kernel.frames.candidate_turns(anchor_pts, moving_pts, tol=1e-3) -> list[float]` (degrees in [0, 360), ascending);
  - `kernel.frames.spacing_text(points) -> str` (`4 holes 43 x 23mm`).

**Design:**
- **Hole-pattern ports** (spec §3.6). `self.port(name, holes, face=None, hardware=None)` of a `Holes` feature is a pattern port:
  - its frame sits at the centroid of the hole centres on the drilled plane, with the drilled face's u and v;
  - it carries the hole centres as (u, v) points in that frame.
- **`bad-port` cases:**
  - the `.through()` faces do not share one plane (`case.board: the holes of case.inserts are not on one plane (standoff tops at z=8mm and z=10mm)`);
  - `face=` is not one planar face parallel to the drilled plane that the holes pass through.

  With `face=` the frame moves to that face's plane (origin = the centroid projected onto it) and takes that face's nominal u, v and n. The points are expressed in that frame.
- **Pattern joints.** A pattern port joins only a pattern port, else `port-mismatch` (`case.board is a hole pattern; pcb.bottom is a face`).
  1. With the frames facing (Task 9's default), map the moving points into the anchor frame.
  2. `candidate_turns` finds every rotation about n that maps the moving set onto the anchor set, each point within 1e-3 mm. It tries each anchor point for the moving point farthest from the centre and verifies all points, so the candidates are exact: a rectangle has 2, a square 4, an asymmetric pattern 1.
  3. Branch on the result:
     - **None:** `port-mismatch`: `case.board: 4 holes 45 x 23mm; pcb.mount: 4 holes 43 x 23mm`. Ports are named relative to the jointing assembly, and the counts and spacings come from `spacing_text`, the extents along u and v.
     - **More than one, and no `turn=`:** `ambiguous-joint`: `case.board and pcb.mount join at turn=0deg or turn=180deg; say which` (for four: `turn=0deg, turn=90deg, turn=180deg or turn=270deg`).
     - **A single hole** (any turn fits) **and no `turn=`:** `ambiguous-joint`: `… join at any turn; say which`.
     - **A `turn=` that is not a candidate:** `port-mismatch`: `case.board and pcb.mount do not join at turn=90deg; they join at turn=0deg or turn=180deg`.
     - **A u or v offset:** `bad-joint`: `a hole-pattern joint takes only an n offset (a spacer's gap); a u or v offset would pull the holes out of line`.
- **`fits`**: `x` jointed by a pattern port to `inside` leaves out every face of that port's drilled face ref (all the standoff tops, spec §4.2) plus the coplanar supports rule, unchanged.

**Tests:**
- `tests/kernel/test_pattern_joints.py` (the §8.8 pattern-joints row):
  - `candidate_turns` of a rectangle's 4 corners → `[0.0, 180.0]`, of a square → `[0, 90, 180, 270]`, of an asymmetric L of 3 points → `[0.0]`;
  - a spacing change of 2 mm → `[]` (always `port-mismatch`);
  - a mini enclosure (4 standoffs, `Holes.through(standoffs.top)`, port `board`; a board with 4 clearance holes, `port("mount", …, face=board.bottom)`):
    - `turn=0*deg` places the board's hole centres on the insert centres (1e-3 mm) with the board's bottom on the standoff tops;
    - no `turn=` → `ambiguous-joint` with the exact message;
    - `turn=90*deg` → `port-mismatch` listing the candidates;
    - `offset=(1*mm, 0*mm, 0*mm)` → `bad-joint`;
    - `offset=(0*mm, 0*mm, 2*mm)` → a 2 mm gap;
    - `hole_dx` changed on the case only → `port-mismatch` naming both spacings;
  - standoffs of two heights → `bad-port` (not one plane);
  - `face=` a perpendicular face → `bad-port`;
  - a pattern port jointed to a face port → `port-mismatch`;
  - `fits(board, inside=case, margin=2*mm)` passes with all four standoff tops left out.
- `tests/kernel/test_fuzz_pattern_joints.py` (Hypothesis): random point sets, including squares, regular n-gons (n=3..8) and random asymmetric sets, each under a random rotation and permutation. Invariants:
  - `candidate_turns` equals a brute-force search over 0.01° steps refined to 1e-9 (as sets, within 1e-6°);
  - a random extra offset > 1e-3 mm of one point gives `[]`;
  - a rectangle with sides ≠ gives exactly 2.

---

### Task 11: Perception — tree keys, paths, inspect, measure, query, render triads, `aicad help features`

**Files:**
- Create:
  - `src/aicad/reference.py` (pure);
  - `tests/test_reference.py`, `tests/test_m2a_paths.py`, `tests/test_m2a_inspect.py`, `tests/test_m2a_measure.py`.
- Modify:
  - `src/aicad/tree.py`, `src/aicad/paths.py`, `src/aicad/measure_parse.py`;
  - `src/aicad/kernel/measure_expr.py`, `src/aicad/kernel/query.py`, `src/aicad/kernel/render.py`;
  - `src/aicad/actions.py` (`_inspect`, `_tree_index`);
  - `src/aicad/replies.py` (inspect text);
  - `src/aicad/cli.py` (`aicad help features`);
  - `src/aicad/mcp_server.py` (resource `aicad://reference/features`);
  - `README.md` (a generated "Features" section);
  - `tests/test_meta.py` (`aicad.reference` in the pure list);
  - spec §6 only if an output detail needs recording.

**Interfaces:**
- *Consumes:* every earlier task's public names:
  - `Tag` key/index/canonical;
  - `Feature.role_names()`/`aliases()`/`count`;
  - `Datum`/`DatumRef`/`Built.datums`/`Built.frame_of`;
  - `SelectorRef`/`Built.selected`;
  - `Part.kind`, `Built.placement_of`;
  - `PartPattern`;
  - `Port.kind`, `PortFrame`.
- *Produces:*
  - the tree node keys `kind`, `placement`, datums in `features` (`"type": "Datum"`), `roles`/`aliases`/`count` on features, `pattern`/`index` on instance children, and `kind`/`ref`/`count` on ports (spec §4.3);
  - `paths.resolve` for every new form;
  - `aicad.reference.features_text() -> str` and `features_markdown() -> str`;
  - the CLI command `aicad help features`;
  - the MCP resource `aicad://reference/features`.

**Design:**
- **Tree** (`part_tree`, spec §4.3, additive; schema stays 1):
  - `kind`: `"part"` or `"assembly"` (a deprecated `Part` with children reads `"part"`).
  - `placement`:
    - `null` for the root;
    - `{"by": "origin"}`;
    - `{"by": "at", "at": [q,q,q], "turn": q}`;
    - `{"by": "on", "ref": path, "offset": [q,q], "lift": q, "turn": q}`;
    - `{"by": "joint", "anchor": path, "moving": path, "offset": [q,q,q], "turn": q, "flip": bool}`;

    each with its `source`. Part-pattern instances read their own pose or datum.
  - **Features:**
    - datums are listed (`"type": "Datum"`; the origin is not);
    - `roles` is `role_names()`;
    - Box/Cylinder add `"aliases"`;
    - a pattern feature adds `"count"`.
  - **Part patterns:** one child per instance with `"pattern": "bookshelf.posts"` and `"index"`.
  - **Ports** add `"kind"` and `"ref"`, and keep `"face"` (the same path, for every kind). A pattern port adds `"count"`.
- **Paths** (`paths._parse`/`_walk`/`valid_paths`), each round-tripping `resolve(root, str(x))`:
  - `a[2]`: a pattern instance or datum instance, after a feature, child pattern or datum name;
  - `side[+u]`: a key after a keyed role, when the role is `side`;
  - `inner[...]`/`face[...]`: sources after a sourced role, unchanged;
  - `x.face(-z)`: a selector after a feature or pattern;
  - `x.origin`.

  The bracket's meaning comes from what precedes it, never from its content. `valid_paths` adds keyed sides, the first instance of each pattern (`standoffs[0].top`) and datums.
- **`measure_parse`**: the tokenizer accepts `face(`…`)` inside a path (a direction token), `[` index/key brackets, and `+`/`-` inside brackets. `distance(a.face(-z), b.top)` parses as a two-argument call.
- **`measure`**:
  - a datum's `.center` is its origin and `.normal` its n;
  - `distance(datum, datum)` of parallel datums is their separation;
  - non-parallel datums are `not-measurable` (`bookshelf.levels[0] and bookshelf.back_plane are not parallel; they meet`);
  - `distance(datum, x)` is from the datum's unbounded plane to `x` (0 when `x` crosses it);
  - instances, keyed sides and selectors measure as their faces.
- **`query`**: tags print with `str()` (aliases for Box/Cylinder) and are globbed as before (`tag=*.side[+u]` matches literally, using the 1d bracket-escaping glob).
- **Inspect** (`actions._inspect`, `replies.inspect_text`):
  - a part line adds `kind` and its placement (`placed at (600, 0, 0)mm turn 0deg`, `placed on bookshelf.levels[2]`, `joint case.board <- pcb.mount turn 0deg`);
  - a datum shows `datum bookshelf.levels[3]  frame  origin (0, 0, 612)mm  n +z  u +x  v +y`;
  - a pattern feature shows `feature case.standoffs (Cylinder x4)`, and `inspect … case.standoffs[2]` shows that instance's faces;
  - a port shows its kind (`port case.board -> case.inserts  pattern, 4 holes 43 x 23mm`) and, in the node, the points;
  - a selector shows `bracket.post.face(-z) = bracket.post.start`;
  - a Box feature's faces list the alias with the canonical name beside it (`face bracket.base.top (end)  n +z`).
- **Render**: `highlight=[path]` of a datum, a frame port or a pattern port draws a triad at its frame (u red, v green, n blue, each about 12% of the view's extent), since it has no faces. Face refs highlight as before.
- **`aicad help features`** and `aicad://reference/features` (spec §6):
  - text generated by `aicad.reference` from `aicad.core.features` (each public feature class: its constructor signature, `ROLES`, `ALIASES`) and `aicad.core.sketch` (each constructor and its keys);
  - plus a default-pose frame table held in `aicad.reference.DEFAULT_FRAMES`.

  `tests/kernel/test_reference_frames.py` evaluates every row of that table and checks it against the geometry, so it cannot drift while the MCP server stays pure. The README's "Features" section is `features_markdown()`, and a test checks they are equal.

**Tests:**
- `tests/test_tree.py` (extended):
  - the key sets above on a fixture assembly (a part pattern, a datum pattern, a pattern port, a joint, an `.at()` child and an unplaced child);
  - `json.dumps(allow_nan=False)` works;
  - the 1d keys are unchanged (a 1d fixture's tree minus the new keys equals the pre-M2a snapshot kept in the test).
- `tests/test_m2a_paths.py`: `resolve()` and round-trip over `bookshelf.posts[2]`, `bookshelf.posts[2].stock.start`, `bookshelf.levels[3]`, `case.standoffs[2].top`, `case.standoffs.top`, `post.stock.side[+u]`, `case.cavity.inner[case.body.bottom]` (1d), `case.standoffs.face(-z)`, `bracket.origin`. Also:
  - `standoffs[9]` → `unknown-path`, suggesting `case.standoffs[0].top`;
  - `side[+w]` → `unknown-path` listing the keys.
- `tests/test_m2a_measure.py`:
  - `case.standoffs[2].top.center`;
  - `bookshelf.posts[0].stock.face(-z).normal` → `[0, 0, -1]`;
  - `distance(bookshelf.levels[0], bookshelf.levels[1])` → the level gap;
  - non-parallel datums → `not-measurable`;
  - `bad-expression` for `face(-q`, with its column.
- `tests/test_m2a_inspect.py`: the CLI text lines above, verbatim, for a datum, a pattern, a pattern port, a selector, a placement, and the Box alias line. MCP and CLI parity for one of them.
- `tests/kernel/test_render.py` (extended): highlighting a datum draws red, green and blue pixels near its projected origin; an unknown path → `bad-render-args`.
- `tests/test_reference.py`:
  - `aicad help features` lists `Extrude` with `start, end, side[key]`, `Box` with `top -> end`, and `Sketch.slot` with keys `+u, -u, +v, -v`;
  - the MCP resource text equals the CLI text;
  - README's section equals `features_markdown()`;
  - `tests/kernel/test_reference_frames.py`: every `DEFAULT_FRAMES` row matches evaluated geometry.

---

### Task 12: M2a success projects — the M2 enclosure and bookshelf, 1d compatibility, spec status

**Files:**
- Create:
  - `tests/fixtures/projects/m2a_enclosure/{project.toml,parts/enclosure.py,parts/pcb.py}`;
  - `tests/fixtures/projects/m2a_bookshelf/{project.toml,parts/bookshelf.py}`;
  - `tests/test_m2a_examples.py`.
- Modify:
  - `tests/test_examples.py` (the 1d enclosure compatibility test);
  - `tests/test_determinism.py` (the two new projects checked);
  - spec §10 (M2a: done, with carry-overs), §3.8 (only if the examples needed a change to build);
  - `.superpowers/sdd/progress.md`.

**Interfaces:**
- *Consumes:* everything above:
  - `Assembly`;
  - `Box`/`Cylinder`/`Extrude`/`Sketch`/`Holes`/`Shell`;
  - `Datum.offset`/`offsets`/`frame`;
  - `.at`/`.on`/`.at_each`/`Pose`;
  - `joint(offset=, turn=)`;
  - hole-pattern ports with `face=` and `hardware=`;
  - `fits`/`no_interference`/`check`;
  - `measure`;
  - `BuildCache`;
  - `fingerprint`/`describe`;
  - the Task 4 golden files.
- *Produces:* the fixture projects that M2c moves into `examples/`.

**Design:**
- **The M2 enclosure** (spec §3.8), taken from the spec's code:
  - `Case` has 4 standoffs as one `Cylinder(...).on(floor).at_each(corners(...))`, `Holes(*insert_hole(self.insert)).through(self.standoffs.top)`, `self.port("board", self.inserts, hardware=self.insert)` and a `rim` port.
  - `Pcb` has `self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)`.
  - `Enclosure(Assembly)` has `joint(self.case.board, self.pcb.mount, turn=0*deg)` and `joint(self.case.rim, self.lid.seat)`, with no centre post.
  - Its checks are `fits(self.pcb, inside=self.case, margin=2*mm)` and the two `no_interference`s.
- **The M2 bookshelf** (spec §3.8, the M2a form):
  - `Post` is a continuous `Box(section, section, height)`, with no taper yet (M2b adds `Split`/`Draft`);
  - `Shelf` has an optional cord hole as `Extrude(Sketch.circle(...).on(self.board.top, offset=at), cut=True)`;
  - `BackPanel` is plywood with `port("face", self.sheet.bottom)`;
  - `Bookshelf(Assembly)` has posts by `Post(...).at_each([Pose(...)…])`, `self.levels = Datum.offsets(self.origin, self.undersides())`, shelves `.on(self.levels[0])` and `.on(self.levels[1:])`, `back_plane = Datum.frame(at=(0*mm, self.depth/2, 0*mm), normal="+y")`, and `joint(self.back_plane, self.back.face, offset=(0*mm, self.foot + span/2, 0*mm))`;
  - its checks are the gap `check` and `no_interference(self.back, self.posts)`.

**Tests** (`tests/test_m2a_examples.py`, one per M2a success criterion):
- **Enclosure:**
  - it builds through the CLI (`aicad build`) with `ok`, no errors, no warnings and no `deprecated`;
  - `kind == "assembly"`;
  - no feature named like `center_post`;
  - the `fits` check passes;
  - the check's left-out faces are exactly the 4 `case.standoffs[i].top` faces (checked through `measure`: `distance(enclosure.pcb.board.bottom, enclosure.case.standoffs[3].top)` is 0 and the fit passes);
  - a variant `Enclosure` subclass in the test whose `build()` omits `turn=` → `ambiguous-joint` with `turn=0deg or turn=180deg`;
  - the override `enclosure.case.hole_dx=45mm` → `port-mismatch` naming `4 holes 45 x 23mm` and `4 holes 43 x 23mm`.
- **Bookshelf:**
  - it builds with no diagnostics;
  - `kind == "assembly"`, 4 `posts[i]` children, 5 shelves (1 + a pattern of 4), `back` plywood;
  - the override `bookshelf.height=1800mm` moves every `levels[i]` (measured `.center`) and the back panel's bounds, with no other edit, and every shelf stays on its level;
  - `mass(bookshelf)` equals the sum of pine volumes × 0.55 plus plywood × 0.60 g/cm³ (± 1e-6 relative).
- **1d compatibility:**
  - `examples/enclosure`, unchanged on disk (a hash check of the files against the 9cc723c versions), builds with `ok`, no errors, and exactly these `deprecated` warnings: one for `mate` per `mate()` line (2) and one for the `Part` with children. The success criterion's "one for `mate`" is read as one per call site;
  - its `describe()` equals the Task 4 golden after the alias mapping (the "same geometry fingerprint" criterion).
- **Cache:** the enclosure's second build is all hits. The bookshelf's `posts[1..3]` are hits in its first cached build (one miss per class).
- **Determinism:** `check_determinism` passes for both new projects (§8.9).
- **Fuzz pool:** a test asserts `tests/kernel/test_fuzz_ops.py`'s `op_choice` includes `prism` and `pocket`, and that the datum, pattern, joint and pattern-joint fuzz modules exist and run in the `ci` profile (the §8.8 "fuzz pool includes them" clause).

---

## Out of scope (M2b, M2c, 1e)

- `Extrude(taper=)`, `Revolve`, `Loft`, `Split`, `Draft` and their §5.5 causes (M2b).
- Rewriting `examples/` and the README in M2 spellings, the design guides, and the MCP resources `aicad://guides` and `aicad://reference/frames`, with prompts (M2c).
- The practice re-run (M2c), and the AI evals (1e).
- The error `part-has-children` and removing `mate` (M3).

## Self-review

| Spec requirement (M2a row, success criteria, §8.8) | Task |
|---|---|
| Spike on the prism and cut histories, with M0's kill criterion (§10 criterion 6) | 1 |
| Merged overlapping `Holes` | 1 (kernel), 5 (pattern overlap) |
| Origins; `Datum.offset`/`offsets`/`frame`; string directions (§3.3) | 2 |
| `.at()`, `.on(…, lift, turn)` for features and sketches (§3.3) | 3 |
| `.at()`, `.on()` for children (§3.3) | 7 |
| Sketches `rect`/`circle`/`slot`/`polygon`/`d_shape`, `invalid-sketch` (§3.4) | 3 |
| `Extrude` add and cut, no `taper=`; `start`/`end`/`side[key]`; floor nominal frame (§3.4, §5.2) | 1 (kernel), 3 (DSL) |
| `Box`/`Cylinder` as shorthands with permanent aliases; identical fingerprints (§3.4, criterion 7) | 4 |
| Scoped selectors `feat.face(d)` (§3.4, §5.2) | 6 |
| Patterns `.at_each`, `Pose`, `grid`, `polar`, `.on(pattern)`, `Holes.through()` of several faces (§3.5) | 5 (features), 8 (parts) |
| Pattern naming, slices, `bad-override` for an indexed override (§3.5) | 5, 8 |
| `Assembly`, its closed list, `assembly-feature`, `needs-body` (§3.1) | 7 |
| `Part`-with-children deprecation (§3.1, §3.7) | 7 |
| `joint()` with offset, turn, flip; `mate` deprecated; `bad-joint`/`joint-cycle` renames (§3.6, §3.7) | 9 |
| Frame-valued ports; port `kind`; `bad-port` (§3.2, §3.6) | 9 |
| Hole-pattern ports, `face=`, pattern joints, `ambiguous-joint`, `port-mismatch` messages (§3.6) | 10 |
| The §4.2 codes: `invalid-sketch`, `assembly-feature`, `deprecated`, `bad-joint`, `joint-cycle`, `bad-port`, `ambiguous-joint` | 3, 7, 7, 9, 9, 9/10, 10 |
| The additive tree keys (§4.3) | 11 |
| Inspect/measure/render of datums, patterns and ports; query; selector display (§6) | 11 |
| `aicad help features` and `aicad://reference/features` (§6) | 11 |
| Criterion 1: the enclosure as an Assembly, jointed by its hole pattern; `fits` with 4 supports; `ambiguous-joint`; `port-mismatch` | 10 (mechanism), 12 (project) |
| Criterion 2: the bookshelf as an Assembly: box posts, shelves on levels, `BackPanel` jointed with an offset, `height` moves all, mass from pine and plywood | 12 |
| Criterion 3: the 1d enclosure unchanged builds with `deprecated` only and the same fingerprint | 4 (golden), 7, 9, 12 |
| Criterion 4: a 20-offset `.at_each` of a feature and of a part builds each body once | 8 |
| Criterion 5: hex socket, snap slot, slotted holes, pocket, groove, D-flat bore, countersink as test parts | 3 (5 for the slot patterns) |
| Criterion 6: prism history spike | 1 |
| Criterion 7: `Box` == `Extrude(Sketch.rect)` fingerprints; every existing test and example builds | 4, every task (suite green) |
| Criterion 8, §8.8 datums row | 2 |
| Criterion 8, §8.8 `start`/`end`/`side[key]` of `Extrude` | 1, 3 |
| Criterion 8, §8.8 cut operations | 1, 3 |
| Criterion 8, §8.8 `Box`/`Cylinder` aliases | 4 |
| Criterion 8, §8.8 patterns | 5, 8 |
| Criterion 8, §8.8 scoped selectors (incl. under joint turns) | 6, 9 |
| Criterion 8, §8.8 joints and placements | 7, 9 |
| Criterion 8, §8.8 pattern joints | 10 |
| Criterion 8: the fuzz pool includes them | 1, 2, 4, 5, 6, 9, 10; asserted in 12 |
| §8.9: examples build with no errors and are deterministic (the new fixture projects) | 12 |
| Friction log 1–4, 7; tier 1 ranks 1, 3, 5; tier 2 ranks 2, 3, 4 | 2–10 |
