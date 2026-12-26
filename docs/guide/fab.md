# The fab pack: what a builder needs from the model

`aicad export FILE --format fab [--out DIR]` writes `<out>/fab/` from a checked build: a bill of materials with every screw's length, one file per made part in its shop frame, the whole machine as an assembly STEP, hole tables, a cut list, and a verified build order, with a `README.md` index and a `GAPS.md` for everything it could not fill. Every fact in it is read from the model (the connection graph's screws, the hole features, the specs, the declarations). `aicad help fab` prints the same page, and `aicad://reference/fab` serves it over MCP. [Back to the guide](README.md)

It builds with checks and runs the deferred `build_order` too, which takes minutes on a large model (an unchanged rebuild replays it from the check cache). It is refused with `--no-checks`, `--part` and `--each` (`bad-export-args`, each with its fix), and for a build with an error or a failing check (`export-blocked`, naming the first failure; a failing `build_order` with its own message). `--fail-fast` stops at the first failure: the short checks run first, then the build orders, which most often refuse a pack, then the other long ones.

## The files

| file | what it holds |
|---|---|
| `README.md` | the index, with the build's head (git SHA, aicad version, checks passed and allowed) |
| `GAPS.md` | every value the pack could not fill, with what would fill it, and every allowed warning with its reason |
| `bom.csv`, `bom.md`, `bom.json` | the bill of materials; columns `id, designation, qty, unit, process, material, stock, file, used on, source, note, comes with` |
| `parts/` | one file per made part, named `<id>-<path>`: a machined part's STEP in its shop frame, a printed part's STL and 3MF in its print pose |
| `<root>.step` | the whole machine as an XCAF assembly STEP: a product per part definition named `<id> <designation>`, an instance per placement, colour by process |
| `holes/`, `holes.md` | a hole table per machined part (CSV, and Markdown for people) |
| `cam.md`, `cam.csv` | the CAM index: per made part its process, material (with the yield the checks read: its temper), blank, the 3D model to program from, its 2D files (a sheet part's flat, the drawing's DXF views), its hole table, setups and the threads to tap. any CAM program takes these files; for simple milled parts `aicad export --format gcode` has FreeCAD write the G-code (`aicad help toolpath`) |
| `sliced/` | with `slicing.prints_ok` on a printed part: the file its printer runs ([Slicing printed parts](slicing.md)) |
| `cuts.tsv`, `cuts.md` | what is bought by length and how each end is machined; the cables' cut list after it |
| `build-order.md` | the steps numbered across the tree, sub-assemblies first, each tagged `verified` |

Ids go by kind in tree order: `P` made parts, `B` bought parts and `buy()` rows, `F` fasteners (by standard, size, length, head), `C` stock by length (rails, ball screws, extrusions, chains, cables). Alike parts (congruent in their own frames, same process and material) are one row, one file and one hole table, `used on` listing the instances; `Part(own_row=True)` keeps a part's own row. A model with no `Cable` has no cable block, and `README.md` says so.

## The shop frame

A made part's own axes turned so its stock blank's least side (its thickness) is Z and the longest of the others is X, the face of its first setup (`cnc-setups`) looking +Z, then moved so its box's least corner is the origin. Ties between equal sides go by the part's own axis order x, y, z. The same frame serves the part's STEP, the blank in the BOM (`X x Y x Z mm`) and its hole table. Override it with `Part(shop_frame=("+z", "+x"))`, the face that looks up and the long side. `bom.json` records the turn (`frame`: a 3x3 and a shift) so a reader can map back.

## Every screw's length (rule C)

1. A `screw_fits` that covers the screw: its declared length, `source: screw_fits`. Where it differs from the derived one the row says "declared 16, derived 12" (an info: a builder may choose longer).
2. Else derived from the connection graph: the grip (the clamped plies less the head's bearing depth) plus the target engagement, rounded up to the stock length (ISO 4762). The target is 2·d into tapped aluminium (W2's `ENGAGE_ALU`), 1·d into steel, the insert's or pilot's own rule otherwise. It is capped by a blind hole's floor and, through a tap, by the tapped part's far face. Where no stock length reaches the target within the caps, the longest that still engages `min_engagement` is used and the row says short (`fab-screw-length`, info). `source: derived: grip G + engagement E (rule C)`.
3. Else a gap in `GAPS.md` with its fix (`fab-screw-length`, a warning, allowable).

Counting is from the graph, so a screw no check covers is still counted. Holes a `reach(empty=)` names (a clamp grid) are not screws. A bought part's own screws are "comes with" rows (a coupler's two clamp screws, a foot's stud, a ball nut with its screw). A clip's screws are counted from its mount; where its base is unpublished the row reads "length to suit" and `GAPS.md` gives the fix, `ClipSpec(base=<thickness at the hole>)`, and the note that `reach` and `build_order` do not see clip screws yet.

## `buy`, `step_note` and `build_order`

All three go in `checks()`; none counts as a check.

```python fragment
class Router(Assembly):
    def checks(self):
        yield buy("Mean Well LRS-350-24", 1, why="the 24V supply")
        yield buy("Loctite 243", 10, unit="ml", why="the lock nuts", source="https://www.loctite.com/")
        yield step_note(self.bed, "press the heat-set inserts in first")
        yield build_order(self, order=[self.base, self.bed], at=self.y.travel.to(150 * mm))
```

- `buy(designation, qty, *, unit="each", why, source=None)` is a BOM row for what the model draws no body for. Its row reads `source: declared`.
- `step_note(part, text, *, how=None)` is a note printed under the build step that fits `part`; `how` (a few words) says how it goes on where aicad can't see it, and leads the step's line: `step_note(self.bearing, "heat it to 80C", how="heated on")`.
- `build_order(self, *, order=None, at=None, base=None)` plans the order the assembly's children go on by greedy disassembly read backwards, and verifies it (`states.verify`): each step's screws reached with the tool named, a straight way on (a carriage along its rail until clear of the rail's end), the parts held by `joint()` alone coming with it (one of them goes on by its own way where the pair will not go on together), a circlip (`Circlip`, or any part with the `sprung-ring` capability) held sprung and slid along its shaft or bore into its groove. Ties go `order=` first, then the part others stand on first, then the larger, then by name. `at=` is the positions the steps are verified in, as `reach(at=)` takes them. It is deferred: `aicad build` declares it and does not run it; the pack and `aicad build --only build_order` do. With none declared anywhere the pack runs a default on every assembly with more than one child that is not a cable. A failure is `no-build-order` (naming the parts no order frees and what blocks each) or, for an `order=` the plan cannot keep, `build-order-broken` at its first step. `base=` (a direct child) is the part exploded views keep still, the frame where a part put together on the bench goes on first; it changes no step.

Each step says how its part goes on: nailed, glued, welded or tied to the parts its kit joints join it to (`framing`, `wood`, `weld`, a sub-assembly's members too); screwed into or onto (a modelled thread, a ball nut), slid onto a rail, slid along a rod, turned into mesh; a placed bolt (a `Screw(...)` part) put through the parts whose clearance holes it passes, the step that fits the part it holds naming its BOM row (`screws 2 x B01`); or, held by no screw, fitted to the part whose bore it touches; a `step_note`'s `how=` wins. A carriage slid onto its rail and a ball nut run onto its screw get their maker's handling note (the dummy rail, the sleeve). A step resting on nothing fitted, clear of the ground, notes what holds it up later ("hold or prop it until the cap is on"). A glue-up taken off as one prints its bench order; an assembly that is one weldment reads as its tack order ("tacked to"). When no straight order exists the plan tries ways out in two moves (lifted as far as it goes, then slid out square to that) and the step says "in two moves". Parts declared with `self.ride(rider, on=host)` in `build()` (an O-ring in its groove, a bolt in its link) go on with their host, in its step: a seal no order frees says so. `build-order.md` prints like steps (the same BOM row, words and notes, one after another) as one line: `2–5. 4 x P02 stud_0..stud_3 (...)`.

## The cut list

Bought by length: `id, block, designation, length, end a, end b, stock, note`. A rail gives `E`, the first hole's distance from each end, against the maker's bounds (`fab-rail-end` warns outside them); a ball screw its journals by THK's shape and the end support that mates it; an extrusion each end's tap (`Extrusion(..., ends=("tap", None))` leaves an end plain) and its access holes; a drag chain its links.

A rail or ball screw is bought cut to length, and its `stock` cell is the order: `order cut to 428mm ±1mm (typical), ends machined BF10 (THK shape K) at end a, BK10 (THK shape J) at end b; one piece of THK C7 SFU1204 (longest 500mm)`. The order comes from the spec's `cut` (`aicad.kits.mech.catalogue.stock_data.CutStock`): the maker's longest piece and the cut tolerance. HIWIN gives a rail's longest piece and E's tolerance, +0.5/-1mm at each end, so a rail's length is +1/-2mm. THK's Table 16 gives a rolled C7 shaft's longest length. No maker publishes a ball screw's cut-and-machined tolerance, so ±1mm is typical. A cut longer than the longest piece is a `fab-stock-length` warning. Any other part cut from stock, or a spec of your own with no `cut`, has `gap: see GAPS.md` in that cell and a line there.

The cables block ends with one row per crimp contact. A housing names its contacts by maker's part number and the core sections each takes (`Terminal.contacts`, `CrimpContact`): JST XH `SXH-001T-P0.6` (AWG 28 to 22) and `SXH-002T-P0.6` (30 to 26), VH `SVH-21T-P1.1` (22 to 18) and `SVH-41T-P1.1` (20 to 16), PH `SPH-002T-P0.5S`, Micro-Fit `43030-0003`. Each cable end gets the contact that takes its core. Where two take it, the one whose range is centred nearest the core is used. A cable with an unpublished core section (a motor's own lead) gets a row naming both contacts, each with its wire range. A core that no contact of its housing takes is a `fab-contact-wire` warning. A housing with no contacts in the catalogue is a GAPS line.

A clip's base thickness at its fixing hole is in its spec (`ClipSpec.base`), so the clip's screw gets a stock length by rule C. HellermannTyton publishes none for its MB mounts, so the catalogue's are typical: about a third of the mount's height, rounded down. The screw's note gives the range of bases its length still suits. Measure yours and give it with `ClipSpec.with_base`.

## How to read a hole table

Open the part's STEP from `parts/` (its shop frame: X long, Z thick, the origin its least corner), then its CSV in `holes/`. Columns: `hole, feature, face, x, y, z, kind, size, depth, seat, for`.

- `hole` is the feature's letter (A the first `Holes`) and a number by face, then x, y; `feature` is its name and pattern index (`mount_taps[2]`).
- `face` is the shop-frame normal the hole is drilled from (`+Z`, `-X`) and the setup that reaches it; `x, y, z` are the hole's mouth in the shop frame from the origin, whatever face it is on.
- `kind` is clearance (with its fit), tapped, counterbore, countersink, bore (with its ISO 286 class), insert, pilot or plain.
- `size` is the drill Ø, or for a tap its thread and tap drill (`M5x0.8, tap drill Ø4.2`); `depth` is `thru` or the drill depth, and a tap gives its thread depth and drill depth apart; `seat` is a counterbore's Ø and depth or a countersink's Ø and angle.
- `for` is the screw's BOM id, or the fit a rail's hole or a bore is for.

Positions are to ISO 2768-m unless noted (`[cnc] tolerance` in `project.toml` sets the words). Holes come from the features and the clips' mount holes, never the B-rep alone; a bore in the B-rep that none lists is an `unlisted-hole` warning with its position. Alike parts share one table, its section naming the instances it covers.

## GAPS.md

A table of gaps (where, what is missing, what would fill it) and a table of allowed warnings (code, where, reason). The pack never fills a gap with a guess: a bought part with no source, a clip screw's length to suit, a terminal's contact, a cut row's stock length and a screw no stock length fits are lines here. A bought part of your own (no catalogue spec) states its source as `bought_source = Source(...)` (a class attribute or a constructor keyword; `from aicad.cards import Source`), which the BOM's source column shows in place of the gap, and what the model does not check of it as `not_checked = ("its mount: a VHB pad, not modelled", ...)`, one line here each. A switch whose `mech.trips_ok` passed with `seek_only=True` is a line too (its pass leans on the controller's soft limits and homing seek), with a commissioning note under its build-order step.
