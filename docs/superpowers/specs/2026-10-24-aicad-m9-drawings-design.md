# M9: Drawings (M9a views, M9b dimensions and callouts, M9c tolerances and formats)

**Status:** approved by Daniel 2026-10-24 as one track, M9a then M9b then M9c, in parallel with M6c. Thread: "Build drawings M9a to M9c". OCCT IDs 070–079 reserved (M6c has 080–089). One branch and one merge, after M9c; each part closes with its own review round.

## Why

A shop makes a part from a drawing. The fab pack (F1) already gives the shop a STEP per machined part, its hole table and its BOM row, but nothing a machinist reads at the bench: views, sizes, callouts, tolerances. aicad knows more than a drawing tool usually does. Every hole is a `Holes` feature with its thread, seat and fit; every part has a shop frame and a BOM id; every face has a stable name. M9 turns that into ISO 128-style drawings whose every dimension is attached to a named feature and checked against `measure`.

The north star is the router: one sheet per machined plate, and an assembly sheet with a BOM table and balloons, written by `aicad export --format fab` and by a new `aicad drawing` command.

## Principles

1. **Everything drawn comes from the model.** Views come from the exact B-rep (HLR). Callouts come from the `Holes` features through the hole table's rows. Dimensions come from `measure` of named refs. Identity and BOM rows come only from `kernel.fab_bom.bom_build` (`Bom.rows`, `row_of`, `members`) and `fab.bom.Row`, never from `export._same_body`, so M6c can regroup definitions behind that API.
2. **One drawing model, four writers.** The kernel builds a `Sheet`: plain data (polylines, arcs, circles, text, symbols, hatches), in sheet millimetres. The SVG, PDF, DXF and PNG writers are pure and only print it. Tests read the `Sheet`, not pixels.
3. **Byte-stable.** The same build gives byte-identical SVG, PDF, DXF and PNG. No timestamps, no random ids. Primitives are sorted by a canonical key. The revision is the build's git sha, which the fab pack already reads.
4. **Readable, not beautiful.** The placement rules are simple and stated, and a crowded view says what it moved. A dimension is never silently dropped: one that can't be placed is listed in the sheet's notes and in the reply.
5. **The mismatch stays visible.** A feature with no dimension is an `undimensioned-feature` finding. A fit with no table value is a gap, not a guess. An approximate (polygonal) view says so in its label.
6. **No standards text is embedded.** The conventions are ISO 128 (lines and views), ISO 129-1 (dimensions), ISO 5456-2 (projection), ISO 5455 (scales), ISO 7200 (title block fields), ISO 2768-1 and ISO 286-1/-2 (tolerances and fits), ISO 6410 (threads), and ISO 7083 (symbols). The code cites them by section only. The tolerance tables are numbers in the catalog with their source.

## What is there

- `kernel/shop_frame.py`: each made part's `ShopFrame` (thickness on Z, long side on X, first setup up, least corner at the origin). `write_parts` writes each machined part's STEP in it.
- `kernel/fab_holes.py`: `hole_rows(node, frame, profile, screw_ids)` gives `HoleRow`s (letter and number, face, mouth in the shop frame, kind, size, depth, seat, fit or screw), and `kernel.hole_checks.hole_axes` gives each hole's axis in the part's own frame.
- `kernel/fab_bom.py`: `bom_build(result, profile) -> Bom`, with `rows` (made `P`, bought `B`, fasteners `F`, stock `C`), `row_of` (path to row) and `members` (made id to instance paths).
- `kernel/measure_expr.py`: `measure(result, expr)` for `distance(a, b)`, `angle(a, b)`, `<ref>.diameter`, `.axis` and `bbox(x)`, with world locations.
- `kernel/render.py`: the raster renderer, its z-buffer with body ids per pixel, its marker placement (`_labels`: the visible pixel deepest inside an outline), and Pillow's bundled font.
- `kernel/mass.py`: `mass_and_centre`. `Profile.cnc_tolerance` (`[cnc] tolerance`, default `ISO 2768-m`), already printed on the hole tables.
- OCP has `HLRBRep_Algo` (exact) and `HLRBRep_PolyAlgo` (on a mesh). A spike on a 160×100×12 plate with six holes ran the exact algorithm in 3–5ms a view.
- There is no drawing code, no PDF or DXF writer, and no `[drawing]` profile section.

---

## M9a: Views

### 1. The view model (kernel: `kernel/drawing_views.py`)

`project(shape, direction, up, *, hidden=True, exact=True) -> View2D`. It runs HLR on the shape in its shop frame, looking along `direction` with `up` up. It returns 2D primitives in model millimetres, with the view's own origin at the projected shop origin:

- **Line kinds** (ISO 128-2 types): `visible` (continuous wide), `hidden` (dashed narrow), `centre` (long-dash-dot narrow), `thread` (continuous narrow: the cosmetic thread), `outline` (the silhouette of a curved surface, drawn as visible) and `cut` (the section plane's trace, dash-dot with wide ends).
- **Tangent edges** (HLR's smooth `Rg1` lines) are left out. A filleted edge then reads as ISO 128 draws it.
- **Hidden lines that coincide with visible ones** are dropped: those whose sample points all lie within 0.01mm of a visible primitive. The back circles of a through hole are an example.
- **Geometry kinds:** lines stay segments, and circles and arcs stay circles and arcs. Anything else becomes a polyline at 0.01mm chordal deflection. The DXF and PDF then carry true arcs for every round hole.
- **Order:** primitives are sorted by (kind, rounded endpoints), so HLR's own order never reaches the bytes.
- **The kill (roadmap risk):** if the exact HLR of a part takes over 5s, that view uses `HLRBRep_PolyAlgo` on a mesh at the profile's tolerance, and the view's label reads `(approximate: polygonal HLR)`. The spike measures the router's three heaviest made parts.

**Annotations from the features**, drawn with the views (ISO 128-2, ISO 6410-1):

- **Centre lines:** each hole whose axis is square to the view gets a centre cross, extending 2mm past the largest circle. Each hole whose axis lies in the view plane gets an axis line, 2mm past its ends. A hole pattern on a circle gets its pitch circle as a centre line.
- **Cosmetic threads:** a tapped hole seen end on gets a ¾ circle (thin, open at the upper right) at the thread's major diameter. Seen side on, it gets two thin lines at the major diameter over the thread length. A visible thread end line is drawn wide.

Hole data comes from `hole_axes` and the `Holes` spec, turned into the shop frame. It never comes from the B-rep.

### 2. Standard views and projection

- **Views** are named in the shop frame: `front` (looking +Y), `top` (looking −Z, the plate's face as set up), `right` (looking −X), and `left`, `back`, `bottom` and `iso` (from +X −Y +Z).
- **The default set** is `front`, `top`, `right` and `iso`. Two adjustments apply:
  - A plate (Z under a fifth of X and Y) drops `right` when it would show nothing that `front` doesn't.
  - A turned part gets `front` and `right` only.
- **Projection:** first angle by default (ISO 5456-2). `[drawing] projection = "third"` switches it, and the title block draws the matching symbol.
  - First angle: `top` goes below `front`, and `right` goes to the left of `front`.
  - Third angle: `top` goes above `front`, and `right` goes to its right.
- **Iso** goes in the upper-right free space and is labelled.
- **Alignment:** views are aligned with each other, which ISO 5456-2 requires, and spaced by their dimension bands (M9b) plus 10mm.

### 3. Sections and details

Both are declared in a part's new `drawing()` method, as the next sections describe, or given on the command line.

- **`Section("A", plane="x", at=80*mm, view="front")`:**
  - The plane is an axis plane of the part's own axes at an offset in the part's own coordinates (as the model reads them: `at=30*mm` is the part's x = 30mm), or a datum or face ref of the part. It is turned into the shop frame for drawing, so it is always parallel to a view plane; a refusal names both (`part x = 30mm (shop y = 70mm)`). The command line's `--section A:x=30` reads the same way. (Fix batch 4: it was the shop frame's, which a model's author cannot see.)
  - The body is cut by a half-space, as `render`'s section does, keeping the side away from the viewer.
  - The remainder is projected with no hidden lines.
  - The cut faces (the faces of the common of the body with the plane) are hatched at 45° and 3mm pitch (ISO 128-50), with holes left clear. A second section of the same part alternates the angle.
  - The parent view shows the cut line, labelled `A`, with arrows in the viewing direction.
  - The section view is labelled `A–A`. It sits in projection with its parent where it fits, else in the free space with its label.
- **`Detail("B", around=<ref or (x, y)>, radius=8*mm, scale=5, view="top")`:**
  - The parent view gets a thin circle labelled `B`.
  - The detail view, labelled `B (5:1)`, holds the parent view's primitives clipped to the circle and scaled. Lines are clipped exactly, and arcs by angle.
- **Refusals** (`bad-drawing-args`):
  - a plane that misses the body (naming its extent);
  - a plane parallel to no view;
  - a detail centre outside the view;
  - a reused label;
  - a scale not in ISO 5455's list.

### 4. Sheet, scale and title block (pure: `aicad/drawing/sheet.py`)

- **Sheets:** A4, A3 and A2 landscape (ISO 5457: 297×210, 420×297, 594×420). Each has a 20mm left filing margin and 10mm elsewhere. A4 may be portrait when the views are taller than wide.
- **Scale:** chosen from ISO 5455's list (50:1, 20:1, 10:1, 5:1, 2:1, 1:1, 1:2, 1:5, 1:10, 1:20, 1:50). The rule:
  - The laid-out views, bands included, must fit the drawing area above the title block. The steps, in order:
    1. A part whose largest size is under 50mm is enlarged: 5:1 on A4 where it fits, else 2:1 on A4.
    2. Else 1:1 on the smaller of A4 and A3 that holds it.
    3. Else 1:2 on the smaller of A4 and A3 that holds it.
    4. Else 1:5 on the smallest sheet that holds it.
    5. Else A2 at the largest scale that fits.
  - `sheet=` keeps the steps' scales on that sheet alone (its fallback the largest scale that fits it).
  - (Changed during Task 5: a 1:5 floor alone put the router's upright unreadably small on A4. Changed again in fix batch 3: "the largest scale that fits" drew small parts such as the 120×95 controller tray at 1:2 on A4, and enlarged parts that 1:1 reads well; full size first, enlargement only for small parts.)
  - `scale=` forces a scale and refuses one that doesn't fit, naming the sheet that would hold it.
- **The title block** (ISO 7200 fields, 180mm wide, bottom right):
  - the title (the BOM row's designation, else the part's class in words);
  - the drawing number (`<root>-<BOM id>`, for example `router-P07`);
  - the part path and the instances it covers (`members`);
  - material and process;
  - mass (`mass_and_centre`, to 3 significant figures);
  - scale, sheet size and sheet `n/m`;
  - the revision (the git sha, `+dirty` when the tree is dirty);
  - `mm`;
  - the projection symbol;
  - the general tolerance (M9c);
  - `aicad <version>`.
  - There is no date: the sha is the revision.
- **Line widths** (ISO 128-20, the 0.7 group): wide 0.5mm, narrow 0.25mm, text 3.5mm and 2.5mm.

### 5. Writers (pure: `aicad/drawing/svg.py`, `pdf.py`, `png.py`; M9c `dxf.py`)

- **SVG 1.1:**
  - The sheet in mm (`viewBox` in mm), one `<g>` per layer: visible, hidden, centre, thread, thin, hatch, dims, text, frame. The dash patterns are ISO 128-20's, in multiples of the line width; the cut line is a narrow chain, wide for 5mm at each end (ISO 128-40).
  - Text is `<text>` in `font-family="DejaVu Sans, Helvetica, Arial, sans-serif"`.
  - Arcs over 180°, and full circles, are two `A` commands split at the middle, counter-clockwise from the arc's start as the PDF and PNG draw them. Characters XML 1.0 can't hold are written as `?`.
  - Dashed lines have butt caps, each dash at least the line's width long, in all three writers.
  - The drawing symbols (⌴ counterbore, ⌵ countersink, ↧ depth, ⌀ diameter, the projection symbol) are drawn as paths, never as glyphs, so every writer shows them the same way.
  - Numbers are printed to 0.001mm, and nothing else varies.
- **PDF 1.4:**
  - Written by hand: one page per sheet, content streams compressed with zlib level 9 (deterministic), and Helvetica (base 14, WinAnsi).
  - Text widths come from Helvetica's standard AFM widths, kept as a table in the writer. Layout uses them, so text fits the same in every writer.
  - No `/CreationDate`. The `/ID` is a hash of the content. The `/Title` is UTF-16BE (with its byte-order mark) when it isn't WinAnsi.
- **PNG:**
  - The sheet rasterised with Pillow at 1600px across for A3 (scaled for the other sizes; `width=` sets it), white background, wide lines 2px.
  - Pillow's bundled font, as `render` uses, each run stretched to its Helvetica width. Characters it lacks (`–`, `×`, `Ø`, accented letters) are written as a near character or drawn, never as a box.
  - This is what the agent reads back.
  - Its bytes are stable for a given Pillow and FreeType (the rasteriser and the bundled font), not across versions of them; the SVG's and the PDF's bytes depend on nothing outside aicad.
- **Checks** (tests):
  - The SVG parses with `xml.etree` and has only the elements the writer emits.
  - The PDF opens in two readers: poppler (`pdftoppm`, where installed) and `pypdf` (a new dev dependency). Its text extracts to the dimension strings.

### 6. The command, the MCP tool, the pack

- **`aicad drawing TARGET [--part PATH] [--sheet A3] [--scale 1:2] [--views front,top,iso] [--section A:x=80] [--format svg,pdf,png]`:**
  - It writes `<out>/drawings/<id>-<label>.{svg,pdf,png}`, named by BOM id as the fab pack names part files, and prints each path and the sheet's notes.
  - Without `--part`, it draws every made part, one drawing per BOM row (`members[id][0]`).
  - `--part` names one part. A part that is not a made part (bought, a tool, an assembly) is refused, with the made parts listed.
- **The MCP `drawing` tool** (target, part, sheet, scale, views, sections, formats) returns the PNG plus the paths and notes, as `render` does.
- **`aicad export --format fab`** writes `drawings/` with a drawing for each made row, listed in the pack's README. Printed parts get a view sheet too: the shop still wants the views and the sizes.
- **Help:** `aicad help drawing` (also `aicad://reference/drawing`), which says what a drawing reads and what it leaves out.

**Exit for M9a:** a byte-stable view sheet of the router's left upright and of a printed part (the controller tray), each with a section through a hole row, read back by the agent as a PNG.

---

## M9b: Dimensions and callouts

### 7. Declared dimensions: `Part.drawing()`

A part may define `drawing()`, which yields declarations as `checks()` does:

```python
def drawing(self):
    yield Dim.distance(self.body.side["-u"], self.bed_screws, view="front")
    yield Dim.diameter(self.bore, fit="H7")
    yield Dim.angle(self.face, self.chamfer_face)
    yield Section("A", plane="x", at=self.x + 40 * mm, view="front")
    yield Note("Break sharp edges 0.2")
```

- **References:** `a` and `b` are refs, features, datums or path strings, exactly as `measure` takes them. A dimension is the `measure` expression it names, run on the build (`distance(a, b)`, `a.diameter`, `angle(a, b)`). Its value is that reply's value, and its anchor points are the reply's `location`, turned into the shop frame. The dimension stores its expression, so a test can re-run `measure` on every dimension and compare within 1e-6mm.
- **Measuring direction:**
  - `Dim.distance` between parallel planes is measured square to them.
  - Between a plane and a hole's axis, it is the axis to the plane.
  - Between two hole axes, it is the axis to axis, along `along="x"|"y"|"z"` if given, else straight. `along` is an axis of the part's own axes, turned into the shop frame; a refusal names both (`along part x (shop y)`), and axes 0 apart along it are refused.
  - Otherwise it is the `distance` reply's two closest points.
- **As built (Task 7):** each ref is also asked for its `.normal` (planar faces, a datum) and its `.axis` (a hole, cylinders), which say which case it is. Square across parallel planes, the value is the reply's nearest points' separation along the normal: the reply's own value when the faces overlap seen along the normal, and still the separation when they don't (two steps' tops, whose nearest points are not square across). To an axis, it is read from the `.axis` reply's point. The record keeps every reply it was read from (`basis`), so a test re-derives the value from `measure` alone. Python can't index one hole of a `Holes` (`self.cb[0]` raises), so a ref may be a path string from under the part (`"cb[0]"`).
- **The view:** the given one, or the first drawn view that shows it true (a diameter: the one that sees its circle; an angle: the one looking along the line its planes meet on); never the iso. A dimension is drawn true or not at all: a given view that foreshortens it is refused, naming the views that show it true, and a line or angle no standard view shows true (at a slant to all three axes) is refused.
- **Refusals:**
  - a ref that doesn't resolve on this part (`unknown-path`, with close matches);
  - a dimension the view it is put in shows foreshortened or end on (`bad-drawing-args`, naming the views that show it true);
  - the refusals carry the `Dim`'s own line.
- **In the fab pack**, a part whose `drawing()` fails or whose declaration is refused does not stop the pack: its sheet is drawn without its declared dimensions (then without its sections and details too), the automatic ones kept, a note on the sheet, the reply's `drawing_notes` and the README say so, and `GAPS.md` has a line for it. `aicad drawing` still refuses it.
  - `measure`'s own refusals, passed through (`not-measurable`, `ambiguous-measure`).
- **Placement:** `drawing()` runs after the build, like `checks()`, and only when a drawing is asked for. A plain `aicad build` pays nothing. It is not cached in M9b: a drawing re-runs it.

### 8. Automatic dimensions and callouts from the feature graph

For each made part, before the declared ones, unless `drawing()` sets `auto=False` with `yield Auto(False)`:

- **Overall sizes:** the shop blank's X and Y in the plan view, and Z in `front`. These come from `bbox` of the part, which the test checks against `measure bbox(part)`.
- **Hole positions: ordinate dimensions** (ISO 129-1, §9.3) from the shop origin, the least corner and the machinist's work zero. They run along the bottom and left edges of the view that sees each hole end on: `top` for `±Z` holes, `front` or `back` for `±Y`, `right` or `left` for `±X`. Each distinct x and y gets one ordinate, holes in line share it, and the origin is marked `0`. The values are the hole table's mouth positions. A test checks them against `measure <hole>.axis` turned into the shop frame.
- **Hole callouts** (ISO 129-1 and ISO 6410), one leader per `Holes` feature and face, to its lowest-numbered hole, built from the same `HoleRow` cells as `holes.md`:
  - clearance: `4× ⌀5.5 THRU`;
  - counterbore: `4× ⌀5.5 THRU, ⌴ ⌀9.5 ↧5.4`;
  - countersink: `⌵ ⌀10.4 × 90°`;
  - tapped: `2× M4×0.7 ↧10, tap drill ⌀3.3 ↧14` (or `THRU`);
  - insert: `4× ⌀4.2 ↧6 for M3 heat-set`;
  - slot: `2× slot 5.5 × 11.5`;
  - bore with a fit: `⌀8 H7` (M9c adds the limits).
  - The hole table's letters (`A1`…) are printed beside each hole, so the drawing and `holes.md` name the same hole.
  - A golden test pins one callout string per M6a hole variant.
- **Pockets and slots** (an `Extrude`/`Box` that cuts and is not a through cut): their depth from the face they open on, and their two plan sizes, as distance dimensions in the view that sees them end on.
- **Chamfers and fillets:** one callout per feature: `4× R3` or `C1`.
- **As built (Task 8):** `kernel/drawing_auto.py` makes the records (`Sheet.auto`) and their marks; each record names
  the feature paths it `located` and `sized` for §10's lint.
  - The overall sizes record `bbox(<part>)` and its reply, and the world axis each shop axis lies on, so the value is
    that reply's size there. They go on the view's far sides (X above `top`, Y and Z to the right), clear of the
    ordinates.
  - The callouts print from a `HoleCall` (`fab.tables`), the structured values `kernel.fab_holes` now builds each
    hole table row's cells from (the tables are byte-identical), never parsed back from the cells. Each row also
    carries its hole's `measure` path. A tapped hole names both depths (`M5×0.8 THRU, tap drill ⌀4.2 THRU`), a
    counterbore's seat follows a comma, an insert is `for` its catalog name.
  - Pockets are cutting `Extrude`s (a `Box` cannot cut) with a depth. The depth is the feature's own, from the floor
    (`<pocket>.end`) to the sketch's plane; the plan sizes are the floor's box (`bbox(<pocket>.end)`). Ordinates at
    the floor's two corners locate it. A fillet's or chamfer's count is the faces it made.
  - The marks are placed simply until §9: ordinate lines from the hole nearest the edge to 8mm past it, the value at
    the end (turned 90° on the bottom edge); callout leaders at 45° from the lead hole's circle; hole ids 2.5mm high
    to each hole's lower right.

### 9. Placement rule (pure: `aicad/drawing/place.py`)

- **Linear dimensions** go outside the view's outline. Each goes to the side nearest its measured span, in bands 7mm apart, starting 10mm from the outline, with the shortest spans nearest the view (ISO 129-1, §6).
- **Collisions:** a dimension whose text box meets another's, or a view's outline, moves out one band, at most six times. After that it is listed as `not placed: <expression>`.
- **Ordinate values** that would overlap are jogged apart along their edge, at least 4mm between texts, with the extension line kinked.
- **Leaders** for callouts go up and out at 45°, to the first free spot clockwise around the view's box. The text sits on a 5mm shoulder.
- **Spacing:** views are spaced so their bands don't meet. The sheet and scale choice (§4) counts the bands.
- **As built (Task 9):** `drawing/place.py`, in sheet mm with Helvetica's widths.
  - Ordinates sit in one band, jogged to 4mm between values (the least total move), the line kinked between 1.5 and
    5mm past the edge; the band is kept clear of other texts.
  - **Dense views (decision):** a view locating more than 12 holes, or whose ordinates cannot be jogged within its
    edge, locates its holes by a hole table (ISO 129-1's tabular dimensioning): `Hole | X | Y` (the view's shop
    axes, a `Face` column when mixed), in blocks, beside a `Holes | Size` table of its callouts (`A1-A4 | 4× ⌀3.4
    THRU, ...`). Those holes' ordinates and callout leaders are not drawn; the origin's `0` and a pocket's corners
    still are. The callout text goes in the table rather than on leaders because a dense view's leaders were what
    crossed and piled up, and the ids beside the holes tie each hole to its row and its letter to its size. The
    table is a view of its own (`<view> holes`) in the free space. One sheet: no table has yet needed a second.
  - Hole ids try the four diagonal spots, then the four sides, at three distances; one with no free spot is
    dropped and listed.
  - Linear dimensions try the nearer side's bands, then the far side's (a hole's own ordinates fill the nearer),
    first with extension lines crossing no text. Callouts take the cheapest free spot round rings outside the view
    (leader length, 20mm a ring out, 2mm per mm the text runs past the view's ends), clockwise from the 45° exit;
    leaders cross no text, ordinate band or other leader unless nothing else is free.
  - Every record gets `placed`: `drawn`, `table` or `not placed`. The sheet choice first looks for a scale at which
    nothing is left unplaced, else takes the plain rule and lists the rest.
  - The iso drops to the next ISO 5455 scale that keeps it within 120mm, labelled `Iso (1:2)`: a full-size iso
    decided the sheet of every plate. With it the kit plate is A4 1:1 again, the router's plates 1:2 (A3, or A2 for
    P04 and P07 with their tables).
- **Fix batch 5 (the Tasks 8-9 review):**
  - Leaders: straight from the hole's circle in any direction to the cheapest ring spot (its length, so short and
    on the nearest free side; a ring out; the text past the view's ends; soft crossings: a hidden line, an
    ordinate's or a linear dimension's line, an ordinate band counting as ten). A leader crossing another leader or
    shoulder, a hole circle not its own or a visible line inside the view, or running on a line, is taken only when
    no clean spot is within 120mm more, and counts as a mark not placed when the sheet is chosen; the 45° exit is
    gone. The user's call on P18 (stack callouts along the free bands rather than crossing the view) is why a
    linear dimension's line is a soft crossing, not a hard one: a plate boxed in by its overall sizes has no other
    way out.
  - The sheet choice never lowers the scale over a dropped mark: where a step's sheet holds the views but a mark is
    not placed, that step and those before it are tried on every sheet up to A2, fewest unplaced first, then the
    nearest step back (the same scale on a larger sheet first): the review's Hosted plate is A2 1:1, not A4 1:5;
    the router's P05 (the spoil board), too tall for A3 at 1:2 and with two ids no longer by their own holes at
    1:5, is A2 1:2. If none places all, every
    step is tried, fewest unplaced, then ladder order. Then the same with a view whose hole leaders cross located
    by its hole table; else the fewest left out, noted.
  - **Changed in fix batch 7:** a step that drops a mark looks up ISO 5455's list before it looks down: the same
    scale on a larger sheet, then each larger scale up to 5:1 (an enlargement for a part of any size that fits, on
    A4 to A2), smallest first, each on the smallest sheet holding it; the first placing every mark is taken (the
    review's Trap, twelve holes of near sizes 10mm apart on a 50mm plate, is 2:1 on A3 with nothing dropped, not
    1:2 with two ids dropped). None doing so, the first later step placing every mark; none anywhere, the fewest
    dropped from the step's scale up, the larger scale on a tie: a smaller scale that drops marks is never taken
    over a larger one that does too (no more "fewest across every step"). The placement got faster with it: the
    second pass (hole leaders that cross located by a table) reuses the first's placements of views with no
    crossing, an order of callouts placing all with none crossing skips the other orders, and the obstacle grid
    walks a leader column by column with a box pre-check, stopping at the first entry that decides a test. The
    Trap draws in about half a second (8.3s before, at 1:2); a test guards it at 5s.
  - **Changed in fix batch 8 (the after-probe):** crowding counts like a dropped mark in the search. A hole id
    placed only short of `READ` (1.5mm) from another text, or no nearer its own hole than a neighbour's of its own
    letter, is `crowded`; so is a pair of holes `APART` (2mm) or more apart in the model whose circles come within
    `READ` on the sheet, and any two texts that overlap. Each is a `crowded: ...` note; a crowded view takes a
    larger sheet or scale (the router's base and Y bed: A2 1:2, was A3 1:5 with their ids running together), and
    what is still crowded at the last step stays in the notes. Every id keeps `READ` clear for the texts placed
    after it. An id is clean only beside a point of its circle within the view's drawn lines' box (P14's half bore:
    its id by the arc, not below the part where no arc is).
    The search ranks a scale by (marks dropped, crowded), so a scale dropping a mark never beats one drawing every
    mark crowded. A dimension's stacked limits are one text (their boxes clear, and they are never a clash).
  - **A declared distance replaces the automatic size it repeats** (fix batch 8): the same span along the same shop
    direction, the same value (1e-6mm), on the same view: the automatic record is left out, its coverage passed to
    the declared one; where the declared one is then not placed, the sheet is drawn again with the automatic one.
  - Hole ids read as their own hole's (nearer it than another callout's hole, by circle or by centre).
  - Holes a view sees from the far side (a `-Z` hole in `top`) say `, from -Z (far side)`; a hole table has a
    `Face` column whenever any is (and its `Size` cells leave the words to it).
  - A fillet's or chamfer's callout is in the view that sees one of its edges end on, its leader to that edge's
    face; its count is its edges (an `edges_of` face's edges are one closed loop: `C1`). A pocket is dimensioned
    once: its floor's corner ordinates (which then also size it), no plan sizes.
  - A clip's mount hole as deep as the wall under it is `THRU` (`holes.md` too). A press fit reads `⌀8 (press
    fit)`, its sentence in the gap alone. A span too short for its text has the text past the end it reads toward;
    too short for two arrowheads, they go outside pointing in (ISO 129-1).

### 10. The `undimensioned-feature` lint (info)

Each manufacturing feature of a made part must be located and sized on its drawing. It can be dimensioned automatically, by a declared `Dim`, or by a callout that covers it. The features are each `Holes` instance, each cutting `Extrude` or `Box`, each chamfer and fillet, and each clip mount hole the hole table lists. A feature that isn't covered gets one info finding, `undimensioned-feature: <feature path>: neither located nor sized on its drawing`, with the missing half named. It is reported with the drawing's reply and in the fab pack's `GAPS.md`. It is never a build lint, since only a drawing knows. It is a check of completeness, not of correctness.

- **`undimensioned-body` (fix batch 8, info):** only holes, pockets, fillets and chamfers and the overall size are
  dimensioned automatically, so a body joined from several solids (non-cutting `Extrude`/`Box`/`Cylinder`/`Revolve`/
  `Loft`, a pattern's instances each) gets one finding unless a declared `Dim` names each of its solids; `drawings.md`
  says so in its header and counts it in a `body` column, and `GAPS.md` lists it. Automatic step dimensions are a
  carry-over (done 2026-10-27: the lint now asks only of solids neither a `Dim` nor a placed step ordinate gives). (Chosen over a per-face check of the views' edges against the dimensions' anchors: cheaper, and it
  never misreads a hole's or pocket's face as a step.)
- **As built (Task 10):** `drawing/lint.py` (pure) over `Sheet.auto` and `Sheet.dims`; `kernel.drawing_auto.features`
  lists the features (each `Holes` with its table ids, each clip mount, each cutting `Extrude`/`Box`, each fillet and
  chamfer) and `part_drawing` puts the findings on `Sheet.findings`, at the feature's line.
  - Only records `placed` `drawn` or `table` count. A feature is located by a declared distance or angle naming it
    (or one of its holes: `cb[0]` is of `cb`), else by its automatic records, all placed, each of its holes with
    ordinates on both edges; sized by a declared diameter of it, else by its automatic records, all placed, each of
    its holes in a placed callout.
  - The reply's rows carry `diagnostics` (`Diagnostic.to_dict()`), the CLI prints `info: undimensioned-feature: ...`
    under the drawing, and the fab pack writes a `GAPS.md` line for each. The code is `ADVISORY` (never allowed,
    never a build's).
  - The router: all 25 made rows have none with no change to the automatic dimensioning; `Upright.drawing()`
    declares the lower bed screws' height and a section along the upper row. 535 dimension records re-derive from
    `measure` within 1e-6 (a slot's position from its faces' `bbox` centre, `.axis` being ambiguous on two ends);
    22, the clips' mount ordinates, have no `measure` path. A sweep of `Upright.height` keeps every record.
  - Callout shoulders keep 3mm apart (`place.KNEE`): on the upright two leaders met at one knee.
  - A hole table that does not fit its sheet does not yet continue onto a second sheet (the writers draw one); no
    router table needs one.
- **As built (fix batch 6):** the lint is per hole and per direction. Every record carries `covers`, plain keys of
  what it shows (`located A1 x`, `sized A1`, `located p.pk[0] y`, `sized p.pk[0] z`, `corner p.pk[0] x lo`), and
  each feature (`drawing.lint.Feature`) lists its needs as alternatives of keys; only `drawn` and `table` records
  count.
  - A declared `Dim` covers only the holes it names (by the hole's `measure` path, or by its feature's when the
    dimension's point on that ref lies on the hole's axis; a diameter of a whole `Holes` sizes each of its holes),
    and a distance only along its own direction, a shop axis (one at a slant covers none). Each hole needs both its
    plan axes and its size.
  - A pocket instance (each of a patterned one's, `pk[0]`, ...) needs its two plan axes located and its two plan
    sizes and its depth sized; its floor's corner ordinates give the plan sizes. A through cut (`depth=None`) gets
    its walls' corner ordinates (no depth). A view that is missing is a `not placed` note, and the lint reports
    what it left uncovered.
  - Cuts with no automatic dimensions (a cutting `Revolve`, `Loft`, `HelicalSweep`, a `Shell`, `Split`, `Draft`, an
    assembly's `Cut` of the part that is no clip's mount) are listed; one that no declared `Dim` names is `<path>:
    not checked (<kind>): ...`, so a clean lint never claims a check it didn't make.
  - A declared `Dim` may also name a clip screwed to the part and a cut of it in its assembly (`c_mount.faces`, a
    clip mount's hole), so a mount is coverable by hand.
  - The router's 25 made rows stay at zero with no change to the automatic dimensioning.

**Exit for M9b:** the router's left upright and the Y carriage plate, with zero `undimensioned-feature` rows, whose dimensions stay attached over a sweep of `Upright.height` and of the X switch block's position. A test re-runs `measure` on every dimension of every router plate's drawing.

---

## M9c: Tolerances and formats

### 11. General tolerances and fits

- **ISO 2768-1:** the title block states the general tolerance from `[cnc] tolerance` (`ISO 2768-m`, already the hole tables' line). Its permissible deviations are a catalog table: linear by size range, f/m/c/v, ISO 2768-1 Table 1; angular, Table 3. `aicad help drawing` can print the class's values. An untoleranced dimension carries the general class.
- **Per dimension:** `Dim.distance(a, b, tol=0.05*mm)` reads `40 ±0.05`. `tol=(+0.1*mm, 0*mm)` reads `40 +0.1/0`, stacked as ISO 129-1, §8 does.
- **ISO 286 fits:**
  - `Dim.diameter(ref, fit="H7")` or a `Holes` bore whose spec names a fit reads `⌀8 H7 (+0.015/0)`.
  - **The nominal (fix batch 7):** a declared diameter is drawn on the modelled size to 0.001mm (a bore modelled at
    6.35 reads `⌀6.35 H7`, never rounded), or on the size it names, `Dim.diameter(ref, fit="H7", nominal=8*mm)`;
    its limits are that nominal's. A `Holes` bore's callout is on its spec's nominal size.
  - The limits are computed from catalog tables: standard tolerance grades IT5–IT11 for sizes up to 500mm (ISO 286-1, Table 1), and the fundamental deviations for holes F, G, H, JS, K, M, N and P and shafts f, g, h, js, k, m, n and p (ISO 286-2, the common tables).
  - Each table cites its source, and a test checks its cells against values worked by hand (`⌀8 H7 = +0.015/0`, `⌀8 g6 = −0.005/−0.014`, `⌀20 H7 = +0.021/0`).
  - A fit or size outside the tables is a gap (`fit not in the table: <fit> at ⌀<d>`), drawn as the plain fit name.
  - `hole.bore(fit=…)`'s machined fits (`snug` and `slide` read `H7` now, `MACHINED_FITS`) get their limits this way.
- **As built (stacked limits, after Task 14):** `drawing.dimension.dim_texts` sets a text ending in two limit
  deviations (`40 +0.1/0`, `⌀8 H7 (+0.015/0)`) as ISO 129-1 §8 stacks them: the nominal, then the upper deviation
  over the lower, 2.5mm high, left-aligned, the lower on the nominal's baseline (a fit's parentheses round the
  pair). Linear dimensions, diameters and callouts use it; the placement measures the stacked width. A ± reads on
  one line.
- **Measured against the model:** a toleranced dimension whose measured value falls outside its own limits (a bore modelled at 8.05 drawn `fit="H7", nominal=8*mm`, which reads `⌀8 H7`: `measures 8.05, outside 8 to 8.015`) is a warning, `drawing-tolerance: <expr> measures <v>, outside <limits>`. It is never moved to fit; `⌀6.35 H7` on a bore modelled at 6.35 is not one.

### 12. The assembly drawing: BOM table and balloons

`aicad drawing TARGET --assembly [PATH]`, and `drawings/assembly.{svg,pdf,png}` in the fab pack:

- **The view:** an isometric view of the assembly (the root, or `PATH`) as built. Its lines come from `HLRBRep_PolyAlgo` on the render's meshes, labelled `(approximate: polygonal HLR)`. The exact HLR of a 200-body assembly is too slow for the pack, which the spike measures. Cables and belts are left out.
- **Balloons** (ISO 6433): one per BOM row that has a body in view, numbered with the BOM id (`P07`, `B12`). Each is anchored on the part's visible pixel deepest inside its own outline. This is `render`'s z-buffer label placement (`kernel.render._labels`), with the same projection. Balloons are arranged in a ring outside the view, in angle order, with leaders that don't cross. A row whose parts are all hidden in this view is listed in the notes as `not visible: P12 …`.
- **The BOM table** (ISO 7573) sits above the title block. Its columns are item (the BOM id), designation, qty, material/standard and note. Its rows are `bom_build`'s rows, in its order: made, then bought, fasteners and stock, the rows a part comes with included. A table too tall for the sheet continues on a second sheet (`BOM continued`), and the PDF has one page per sheet.
- **Read only through the BOM API:** the rows, the ids and the path-to-row map come from `bom_build`. M6c may regroup the rows, and the drawing follows.
- **As built (fix batch 6):** a node's drawing (`--assembly PATH`) counts each `each` row's members under the node
  (any other row's qty stays the machine's, noted) and is numbered by its full path under the root
  (`router-ASM-x.z`: two instances of one design, two numbers). A body with no BOM row is drawn, not ballooned. A
  row's balloon keeps only the instance it points at clear of the later ones (`render.deepest_spots` takes a tuple
  of alternatives).

### 13. DXF of the views (pure: `aicad/drawing/dxf.py`)

- **What it holds:** each part drawing's views at 1:1 in model mm, one DXF per drawing, ASCII R12 (AC1009), written by hand for byte-stability.
- **Layers:** `VISIBLE`, `HIDDEN` (linetype `DASHED`), `CENTER` (`CENTER`), `THREAD`, `HATCH`, `DIMS`, `TEXT`.
- **Entities:** lines, arcs and circles as themselves; polylines as `POLYLINE` with vertices; text as `TEXT`; dimensions as their lines and text (R12's `DIMENSION` blocks are left out: shops' CAM reads geometry).
- **The plan view's origin** is the shop origin, so a CAM import lines up with the STEP in `fab/parts/`.
- **Checks:** `ezdxf` (a build123d dependency already installed) reads every file back with no audit errors, and its entities' extents match the views'.

### 14. The drawing pack

`aicad export --format fab`'s `drawings/` holds:

- a PDF, SVG, PNG and DXF per made row;
- `assembly.pdf` (with its SVG and PNG pages) for the root;
- `drawings.md`, the index: each drawing, its sheet and scale, its notes and its `undimensioned-feature` count.

The pack's README lists them. The reply's `counts` gains `drawings`.

- **As built (fix batch 6):** a part whose drawing is refused is drawn again only without what its declarations
  caused (its `drawing()` raising: all of them; a `Dim`'s refusal: its `Dim`s; a `Section`'s or `Detail`'s: its
  sections and details), and the sheet's note and the `GAPS.md` line say what was left out; any other refusal draws
  no sheet and is a gap.

**Exit for M9c (the roadmap's drawing pack, for the router):** every router plate's drawing with fits and general tolerances, the assembly sheet with balloons and the BOM table, and DXFs that read back. The eval is "make shop drawings for the router's machined plates".

---

## 15. Sequencing and size

**M9a (6 tasks):**

1. The HLR spike on the router's three heaviest made parts, with `project()` and the line kinds.
2. Centre lines and cosmetic threads.
3. Sections and details.
4. Sheet, scale, title block, and the standard views laid out.
5. The SVG, PDF and PNG writers.
6. `aicad drawing`, MCP, help, and the fab pack's `drawings/`.

**M9b (4 tasks):**

7. `drawing()`, `Dim` and `measure`-backed values.
8. Automatic dimensions and callouts.
9. The placement rule.
10. `undimensioned-feature` and the router plates at zero.

**M9c (4 tasks):**

11. The ISO 2768 and ISO 286 tables, and toleranced dimensions.
12. The assembly drawing, balloons and the BOM table.
13. DXF.
14. The pack's index and the router showcase.

**Build time budget:**
- A plain `aicad build` gains nothing, since `drawing()` runs only for drawings. The router's cold build is unchanged, within noise.
- `export --format fab` may gain at most 20s on theaiserver for the router: about 30 part drawings at under 0.5s each, and one assembly sheet.

## 16. Fuzz tests (`ci` and `fuzz` profiles)

- **Determinism:** writer bytes are identical over a shuffled primitive order (SVG, PDF, DXF, PNG).
- **Callouts:** a random plate with random hole layouts has every hole located once and called out once (zero `undimensioned-feature`), and every ordinate equals its hole table mouth within 1e-6.
- **Dimensions against `measure`:** a declared distance between random parallel faces equals `measure distance(...)` within 1e-6.
- **Placement:**
  - Placed dimension texts never overlap each other or a view outline.
  - Every dimension is either placed or listed `not placed`.
- **Sections:** the hatch lines of a random section lie inside the cut face polygon, and none crosses a hole.
- **Detail clipping:** every clipped primitive lies inside the circle.
- **ISO 286:** the limits are monotone in grade (IT6 < IT7 < IT8 at any size), and H's lower deviation is 0.
- **Scale choice:** the chosen scale is the largest of the list that fits, and the views fit the drawing area.

## 17. Success criteria

- **M9a:** the drawings are byte-identical across two builds. The SVG validates and the PDF opens in two readers. The HLR spike passes, or the fallback is used and labelled.
- **M9b:**
  - Every router plate's drawing has zero `undimensioned-feature` rows.
  - Every dimension equals `measure` within 1e-6mm (a test over all of them).
  - The dimensions follow a param sweep with no manual edits.
  - The callout golden strings pass.
- **M9c:** the bearing-style bores read their H7 limits. The router's assembly sheet balloons every visible made and bought row. The DXFs read back in `ezdxf`.
- **The suite:** the full suite is green, and the new fuzz tests pass under `--hypothesis-profile=fuzz`.
- **The after-probe:** a fresh agent asked to "make shop drawings for the router's machined plates and tell me which holes on the left upright are tapped" finds `aicad drawing` or the pack, and answers from the PNG. It is compared with a baseline on master.

## 18. Out of scope

- GD&T frames (ISO 1101) and datums beyond the shop origin.
- Surface texture symbols (ISO 21920).
- Weld symbols.
- Flat patterns: there is no sheet metal yet (M6).
- Drawings of bought parts.
- Dimension placement better than "readable": there is no global optimiser.
- Editing a drawing by hand: drawings are regenerated, never edited.
- DWG.

## Decisions

1. **One `Sheet` model and hand-written writers, with no new runtime dependency.** *Why:* byte-stability across four formats is easiest when aicad owns every byte. build123d's exporters and ezdxf stamp handles and times. ezdxf and pypdf are used in tests only.
2. **Ordinate dimensions for hole positions, from the shop origin.** *Why:* the shop frame's least corner is the CNC work zero, and the hole tables already give positions from it. Ordinates stack without the collisions chain dimensions bring, and they match `holes.md` number for number.
3. **Symbols are drawn as paths.** *Why:* ⌴, ⌵ and ↧ are in no base-14 PDF font, nor in Pillow's bundled one. Drawn, they look the same in every writer.
4. **The assembly view uses polygonal HLR, labelled approximate.** *Why:* it is a picture for finding parts, not for measuring. The part drawings stay exact.
5. **A dimension is drawn at the modelled size, to 0.001mm, and `Dim.diameter(nominal=)` names the intended size.** *Why:* the model is the truth (Principle 1); a fit's limits are read against the drawn nominal, and `drawing-tolerance` warns when the modelled size falls outside them.
6. **Crowding is a placement failure.** *Why:* the after-probe found hole ids 0.4–0.8mm apart on P01/P02 at A3 1:5 that no overlap test caught. An id under 1.5mm from another text, an id as near a neighbour's hole as its own, or two hole marks touching now moves the scale search up a step; dropped marks still outrank crowding, and what stays crowded at the last step is noted on the sheet.

## Outcome

**Done 2026-10-25** (branch `claude/project-thread-q5tuzb`, PR #16, rebased onto M6c's master 2a641a3). M9a, M9b and M9c shipped as one track.

- **Views (M9a):**
  - exact HLR views, with a polygonal fallback past 600 faces that is labelled approximate;
  - first- or third-angle projection;
  - sections with ISO hatching, and details;
  - centre lines and cosmetic threads;
  - A4–A2 sheets on a scale ladder (enlargements, 1:1, 1:2, 1:5, A2), with an ISO 7200 title block;
  - byte-stable hand-written SVG, PDF and PNG.
- **Dimensions (M9b):**
  - `Part.drawing()` with `Dim.distance`, `Dim.diameter`, `Dim.angle`, `Section`, `Detail`, `Note` and `Auto`;
  - every value comes from `measure`, with its basis kept;
  - automatic ordinate dimensions from the shop origin, overall sizes and pocket instances;
  - hole callouts built from F1's `HoleCall` rows, switching to a hole table past 12 holes in a view;
  - a declared dimension replaces the automatic one it repeats on the same view;
  - the `undimensioned-feature` lint (per hole and direction) and the `undimensioned-body` lint (fix batch 8).
- **Tolerances and formats (M9c):**
  - ISO 2768-1 general tolerances and ISO 286 fits with their limits, and the `drawing-tolerance` warning;
  - the assembly sheet: a polygonal iso, balloons from the render z-buffer, and the ISO 7573 BOM table from `bom_build` only, with continuation sheets;
  - a DXF R12 writer;
  - the `[drawing]` profile section, whose fields are out of the check and verdict keys;
  - the fab pack's `drawings/`, `drawings.md` and gaps.
- **Router results:**
  - 25 made rows draw, with zero `undimensioned-feature` rows and 535+ dimensions within 1e-6 of `measure`;
  - `Upright` declares one dimension and section A;
  - P01 and P02 come out at A2 1:2 now that crowding counts;
  - the assembly takes 2 A3 sheets at 1:5, with 9 rows not in view;
  - `undimensioned-body` fires on 13 router parts, which is the honest state: step and wall sizes are not dimensioned yet.
- **Cost, on theaiserver:**
  - the router's cold build is unchanged: 120.3s against master's 119.8–122.9s, which is -0.9%;
  - the warm fab export goes from 69s to 75.8s (+6.6s for 106 more files).
- **The after-probe** (`docs/superpowers/practice/m9-probe-after/COMPARISON.md`):
  - aicad drew all 24 machined plates (PDF, SVG, PNG, DXF) and the assembly with its BOM, in 22 minutes and $3.43 API-equivalent;
  - the baseline agent had drawn every sheet by hand with matplotlib ($2.65), with no dimensions on the views and build steps for balloons;
  - both runs answered the tapped-hole question right.
- **OCCT:** OCCT-070 (a cylinder's silhouette on its seam comes out as a sharp edge) is handled by avoiding it, and has a repro. IDs 071–079 are unused.
- **Tests:** 41 files in `tests/drawing/`, with fuzz tests for the model, placement, the scale search, dimensions, tolerances and repeats. The full suite at b47c9e8 had 14,897 passed, 0 failed. At the final head 8071286 it had 14,912 passed and 1 failed, under a load of 28–38 from another project: M6c's 2s timing test of a derived-face grid took 2.10s, and it passed 3 of 3 when run alone (1.16–1.37s). Rebased onto master 1cac27b (after hole-edge), at 9b96cab: 14,939 passed, 0 failed.

**Carry-overs:**
- Automatic step, wall and boss dimensions. `undimensioned-body` flags them; on the router: P01, P02, P04, P07, P09, P10, P12, P15, P16, P19, P20, P22 and P25. The base notch and P04's boss included. **Done 2026-10-27** (`kernel.drawing_auto._steps`): each solid's faces off the blank's own by ordinates, a cylinder by its diameter and axis; `undimensioned-body` is clear on all 13.
- Hole tables that run over one sheet.
- The clip-mount M3 taps drilled only as deep as their thread ("thread 6, drill 6") on P01, P16 and P18. This is a model issue that predates M9.
- The assembly's top-row leaders are long.
- `Profile(drawing_projection="Third")` is case-sensitive in Python. The TOML reader folds case.
- Callouts say "from -Z (far side)" without naming the physical face.
- `aicad inspect` shows neither a hole's thread nor the clip-mount holes.
- A single combined PDF of the pack's drawings.
- Crowded leftovers where 1:1 doesn't fit A2: P04's right view, and P01's E2/O2 pair.
- GD&T, surface texture and the rest of §18.
