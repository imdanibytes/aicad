# M9: Drawings — implementation plan

**Spec:** `docs/superpowers/specs/2026-10-24-aicad-m9-drawings-design.md`. Branch `claude/project-thread-q5tuzb`. OCCT IDs 070–079: any OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (with an Index row) and a pure-OCP repro `tests/occt/test_occt_07N.py` asserting the current bug.

**Goal:** `aicad drawing TARGET` and the fab pack's `drawings/`: ISO-style part drawings (exact HLR views, sections, details, title block), dimensions attached to named refs and checked against `measure`, automatic hole callouts and ordinates, tolerances and fits, an assembly sheet with balloons and the BOM table, and SVG, PDF, PNG and DXF writers that are byte-stable.

**Architecture:**
- **Pure, no OCP** (`src/aicad/drawing/`):
  - `model.py` holds the primitives and the `View2D` and `Sheet` dataclasses, in mm.
  - `decl.py` holds `Dim`, `Section`, `Detail`, `Note` and `Auto`, the `drawing()` declarations, exported from `aicad`.
  - `sheet.py` handles sheet sizes, the scale choice, the view layout and the title block.
  - `place.py` places dimensions.
  - `callouts.py` makes the callout strings from `HoleRow` cells.
  - `tolerance.py` holds the ISO 2768 and ISO 286 maths. Its tables live in `src/aicad/catalog/`, with a source on each.
  - `text.py` holds Helvetica's AFM widths and the text box sizes.
  - `symbols.py` draws ⌴ ⌵ ↧ ⌀ and the projection symbols as paths.
  - The writers are `svg.py`, `pdf.py`, `png.py` (Pillow) and `dxf.py`.
- **Kernel** (`src/aicad/kernel/`):
  - `drawing_views.py` runs the HLR (`project`). It adds centre lines and cosmetic threads from `hole_axes` and the `Holes` specs, and handles sections and details.
  - `drawing_dims.py` runs `drawing()` on the built part. It resolves each `Dim` through `kernel.measure_expr.measure` and turns its locations into the shop frame. It also makes the automatic dimensions and callouts from `fab_holes.hole_rows`, and runs the `undimensioned-feature` lint.
  - `drawing.py` has `part_drawing(result, path, profile, **opts) -> (Sheet, notes, diagnostics)` and `assembly_drawing(...)`.
  - `drawing_export.py` writes the files and serves the action, the CLI and the fab pack.
- **Identity:** BOM ids, designations, members and rows come only from `kernel.fab_bom.bom_build(result, profile)`. Shop frames come from `kernel.shop_frame.shop_frame`. Hole rows come from `kernel.fab_holes.hole_rows`.
- **Surface:**
  - `aicad.actions` gains a `drawing` action, and `cli.py` gains `cmd_drawing`.
  - `mcp_server.py` gains the `drawing` tool.
  - `aicad help drawing` is a new help page, also served as `aicad://reference/drawing`.
  - `kernel/fab_export.py` writes `drawings/` and lists it in the README.

**Tests:**
- Each task adds tests under `tests/drawing/`, a new area with a `drawing` marker; check how `conftest.py` assigns area markers. Small fixtures are built in the test or taken from `tests/fixtures/f1_kit`.
- Router tests are module-scoped, use one deferred build, and are marked `slow`.
- While working, run `uv run python tools/affected_tests.py --run -- -m "not slow"`, plus the task's own files.
- Never run the full suite in a task: the controller sends it to theaiserver.
- Every task commits on the branch, with the attribution lines.

## M9a

### Task 1: HLR views, the line kinds and the spike

- `model.py` primitives: `Seg(a, b, kind)`, `Arc(c, r, a0, a1, kind)` (degrees counter-clockwise; a full circle is 0..360), `Poly(points, kind)`, `Text(at, text, height, anchor, angle, layer)`, `Hatch(loops, angle, pitch)` and `Symbol(name, at, size)`. The kinds come from the spec §1 list. Add `View2D(name, prims, box, label, approximate)`.
- `kernel/drawing_views.project(shape, direction, up, hidden=True, exact=True)`:
  - `HLRBRep_Algo` and `HLRBRep_HLRToShape`, with visible sharp (`VCompound`), outline (`OutLineVCompound`) and hidden (`HCompound`, `OutLineHCompound`), and smooth lines left out.
  - Each edge is classified by `BRepAdaptor_Curve` as a line, circle or other, the other discretised at 0.01mm.
  - Hidden lines that coincide with visible ones are dropped.
  - The output is sorted canonically. Coordinates go into the view's 2D axes, with the view origin at the projected shop origin.
  - A `PolyAlgo` path is selected with `exact=False`, and used automatically past 5s, labelled.
- **The spike:** time the exact HLR of the router's three heaviest made parts, by face count of `local_body`, in `top`, `front` and `iso`. Use a deferred router build, or the cache that `aicad build examples/router/parts/router.py` leaves. Record the numbers in the commit message and in `docs/superpowers/practice/m9-hlr-spike.md`.
- **Tests:**
  - a box with a through hole: `top` has 4 lines and 1 circle visible and no hidden lines; `front` has the hole's two hidden lines.
  - a cylinder's `front` has its outline;
  - determinism over two runs;
  - the fallback is labelled.

### Task 2: Centre lines and cosmetic threads

- From `hole_axes(node, holes)` and each `Holes` spec (`resolve(process)` segments, `thread`, `thread_length`), in the shop frame (`ShopFrame.apply` and the rotation):
  - end-on centre crosses, and side-on axis lines;
  - the pitch circle of a pattern of three or more holes on one circle;
  - threads: a ¾ circle end on, and two lines side on, at the major diameter.
- Clip mounts (`kernel.clips.mount_hole`) get centre lines too.
- Tests: a plate with a counterbored hole, a tapped hole and a bolt circle; the kinds, positions and radii are exact.

### Task 3: Sections and details

- `section(shape, plane, at, view)`:
  - The half-space cut (reuse the `kernel.render._half_space` idea; keep the far side) is projected with `hidden=False`.
  - The cut faces are the faces of the result lying in the plane, within 1e-6.
  - The hatch loops are the faces' wires, outer and inner, projected.
  - The cut line goes on the parent view.
- `detail(view, centre, radius, scale)` is pure, in `drawing/model.py` or `drawing/clip.py`. It clips segments, arcs and polylines to the circle and scales them.
- Tests:
  - a plate with two holes sectioned through them: the hatch has two inner loops, and its hatch lines (generated by the writer's hatcher, `drawing/hatch.py`, pure) lie inside the outer loop and outside the holes.
  - the detail clipping property;
  - the refusals.
- Hypothesis fuzz: the hatch lines inside the loops, and the clipped primitives inside the circle.

### Task 4: Sheet, scale, title block and layout

- In `drawing/sheet.py`, all per spec §2 and §4:
  - `SHEETS`, the margins, `SCALES` and `choose(views_extents, sheet=None, scale=None)`;
  - `layout(views, projection)`, the first- and third-angle placement with iso in the free corner;
  - `title_block(fields)`, which returns primitives, with the projection symbols from `symbols.py`;
  - the frame and the centring marks.
- `kernel/drawing.part_drawing` (first cut) builds the views of a made part in its shop frame. It runs the default view set and the plate rule, adds the title block fields (BOM row, mass, material, process, git sha through `kernel.fab_export._git_sha`, version) and returns a `Sheet`.
- Tests:
  - the scale choice cases;
  - the first- and third-angle positions;
  - the title block's fields for the f1_kit plate;
  - Hypothesis: the chosen scale is the largest that fits.

### Task 5: SVG, PDF and PNG writers

- **`svg.py`:** spec §5, with layers as `<g>` and symbols as paths. Numbers are formatted by one helper.
- **`pdf.py`:**
  - PDF 1.4 by hand: catalog, pages, one content stream per page (zlib level 9) and a Helvetica font dictionary;
  - text with WinAnsi escapes (Ø ± ° × are in WinAnsi), and dashes for the line kinds;
  - an `/ID` from a SHA-256 of the content, and the xref offsets computed.
- **`png.py`:** Pillow at the spec's size, with `ImageFont.load_default(size=...)`.
- **`text.py`:** the Helvetica widths, used for layout by every writer.
- Add `pypdf` to the dev group (`uv add --dev pypdf`). This changes `uv.lock`, so the affected-tests tool selects everything: run only this task's tests and the `-m "not slow"` subset.
- Tests:
  - the SVG parses (`xml.etree`);
  - `pypdf` opens the PDF and extracts the title text;
  - `pdftoppm` renders it when on PATH (skip otherwise);
  - byte-identical twice;
  - fuzz: the bytes are the same over a shuffled primitive order.

### Task 6: `aicad drawing`, MCP, help and the fab pack

- **The `drawing` action** in `aicad.actions`: params `part`, `sheet`, `scale`, `views`, `sections`, `details`, `formats`, `out_dir`, `width` (the PNG's px; not `size`) and `assembly` (M9c). It returns `{"drawings": [{"id", "part", "designation", "number", "sheet", "scale", "files", "notes", "png"(b64, first) }]}`, with no `diagnostics` key: the build block carries them.
- **`cli.cmd_drawing`** writes the files under `<out>/drawings/` (the out dir as `export` resolves it) and prints the paths and notes.
- **The MCP `drawing` tool** works like `render`'s.
- **The help page:** `src/aicad/...` help, as `render_help.py`/`fab/help.py` do, with the reference resource registered. Check the guide's resource list test (X1 had to fix one).
- **`export_fab`** writes `drawings/<P id>-<label>.{svg,pdf,png}` for each made row, from `bom.members[id][0]`, and lists `drawings/` in the README. Update `tests/test_f1_pack.py`'s FILES or README expectations if they list everything.
- Tests: the CLI on f1_kit, the MCP schema, the pack's files present, and the action refusing a non-made part.
- **M9a exit check:** the router's left upright and the controller tray, each with a declared section through a hole row. Write a small showcase test, marked `slow`. Write PNGs to `/mnt/project-files/drawings/m9a/` for the review.

## M9b

### Task 7: `drawing()` and `Dim`

- `Part.drawing()`, which by default yields nothing. Add it to `core/graph.py`'s `PART_METHODS`, and check other method-name lists such as the encapsulation and lint lists.
- **`decl.py`:** `Dim.distance(a, b, *, view=None, along=None, tol=None)`, `Dim.diameter(ref, *, view=None, fit=None, tol=None)`, `Dim.angle(a, b, *, view=None)`, `Section`, `Detail`, `Note(text)` and `Auto(on: bool)`.
  - Refs are turned into measure expression paths. A ref's path is the part path plus its name; use what `aicad.paths` and `measure` accept.
- **`kernel/drawing_dims.declared(result, node, frame)`:**
  - It runs `drawing()` under the same error isolation as `checks()`, building each expression and calling `measure(result, expr)`.
  - It turns locations into the shop frame: world → local by the inverse of `node`'s world placement, then `frame.apply`.
  - It picks the measuring direction (spec §7) and the view.
- Tests:
  - every declared dimension's value equals `measure` within 1e-6;
  - the refusals;
  - fuzz: random parallel faces.

### Task 8: Automatic dimensions and callouts

- **Overall sizes**, from the blank, checked against `measure bbox(...)`.
- **Ordinates** from the hole rows' mouths: per face, the view that sees it end on.
- **Callouts:** `drawing/callouts.py` builds the strings from `HoleRow` (kind, size, depth, seat, for) grouped by feature and face, using the symbols. There is a golden test per M6a hole variant: clearance, counterbore, countersink, tapped (blind and through), insert, pilot, slot and bore with a fit.
- The hole letters go beside the holes.
- Pockets and cut extrudes get their depth and plan sizes. Chamfers and fillets get one callout each.

### Task 9: The placement rule

- **`place.py`:** spec §9's bands, collisions moved out at most six times, then `not placed`. Ordinate jogging, and leaders at 45° to the first free spot clockwise.
- **Fuzz:** placed texts don't overlap; every dimension is placed or listed.
- Layout spacing uses the bands, so re-run Task 4's scale choice with them.

### Task 10: `undimensioned-feature` and the router plates

- **The lint**, per spec §10: an info `Diagnostic` with code `undimensioned-feature`, listed in the reply and in the pack's `GAPS.md`. Register the code wherever codes are listed (`tests/test_codes.py` checks).
- **Router test** (`slow`, module scope): every made row's drawing has zero `undimensioned-feature`; every dimension re-measured with `measure` equals within 1e-6; a sweep of `Upright.height` (two values, override `-o`) keeps every dimension attached.
- **The M9b exit:** PNGs to `/mnt/project-files/drawings/m9b/`.

## M9c

### Task 11: ISO 2768 and ISO 286

- **Catalog tables** with sources:
  - ISO 2768-1 Table 1 (linear) and Table 3 (angular);
  - ISO 286-1 Table 1, IT5–IT11 up to 500mm;
  - ISO 286-2 fundamental deviations for the letters listed in the spec.
- **`tolerance.py`:**
  - `general(cls, size)` and `limits(fit, d)`;
  - the text: `⌀8 H7 (+0.015/0)`, and `±` or stacked limits.
- **Bores:** `MACHINED_FITS` H7 on bores feeds the bore callout.
- **The `drawing-tolerance` warning** when the measured value lies outside its own limits.
- Tests: hand-worked values (spec §11), and fuzz monotonicity.

### Task 12: The assembly drawing

- **The view:** `HLRBRep_PolyAlgo` of the root's bodies (cables and belts left out) in iso, labelled.
- **Balloon anchors:** from `kernel.render`'s z-buffer at the same projection. Factor a helper out of `_labels` rather than copying it.
- **Balloons** go in a ring outside the view, in angle order. The BOM table comes from `bom_build` rows, and continues on a second sheet when needed.
- Tests: f1_kit's assembly sheet balloons every visible row; the BOM table rows equal `bom.csv`'s ids and quantities.

### Task 13: DXF

- `dxf.py` writes R12 ASCII with the spec's layers and linetypes, at 1:1 in model mm, the plan view's origin at the shop origin.
- Tests: `ezdxf.readfile` with an audit that has no errors; the extents equal the views'; byte-stable.

### Task 14: The pack index and the router showcase

- `drawings/drawings.md`, the DXFs and `assembly.pdf` in the pack, the README lines and `counts["drawings"]`.
- Router showcase PNGs go to `/mnt/project-files/drawings/m9c/`.

## After the tasks

The fix batches from the reviews come next, then a final review. The controller then sends theaiserver the full suite (with `--record-deps`) and the router's cold build against master, plus the fab export time. The after-probe follows (spec §17), then the close-out (`## Outcome`, spec §10, the roadmap and CLAUDE.md) and the router renders in `/mnt/project-files/renders/m9/`. Daniel's go comes before the merge.
