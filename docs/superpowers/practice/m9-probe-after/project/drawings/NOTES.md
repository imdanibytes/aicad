# Shop drawing pack for the router's machined parts: notes

All drawings were made by `aicad drawing` at revision 36f1e71 (+ the drawing-only edits below). Shop frame
on every sheet: the origin is the blank's least corner (the CNC work zero, marked 0). Thickness is on Z, and
+Z is setup 1. General tolerance is ISO 2768-m unless a dimension says otherwise. Projection is first angle.

## Files

| kind | files | made by aicad | done by hand |
|---|---|---|---|
| Part drawings, `P01..P25-<part>.pdf/.svg/.png` (24 parts) | `aicad drawing parts/router.py --out . --format svg,pdf,png,dxf` | Views in the shop frame with exact hidden-line removal, plus iso. Overall X/Y/Z. Every hole located by ordinates from the work zero or, on busy parts, by a hole table. One callout per hole group: thread, tap drill, depths, counterbore Ø/depth, H7 limits on the bores, and "from -Z (far side)" for back-face holes. Title block: material, mass, ISO 2768-m, scale, revision. | I picked the sheet and scale for P01 base and P02 y.bed (`--sheet A2 --scale 1:2`), because the automatic A3 1:5 crowded the hole labels on top of each other. I added `drawing()` methods with `Dim.distance(...)` for wall and step sizes that the automatic dimensions leave out (see below). |
| `P..-<part>.dxf` | same command | Views at 1:1 in model mm, with layers, for CAM. | none |
| `holes/P..-<part>.csv` | copied from `aicad export --format fab` (`scratch/fabout/fab/holes/`) | Per-hole table: face and setup, X/Y/Z mouth, kind, thread and tap drill, depth, seat, and the screw's BOM id. | Copied them into this folder. |
| `assembly.pdf` (2 pages), `assembly.png`, `assembly-2.png`, `.svg` | `aicad drawing parts/router.py --assembly --out .` | An iso view with ISO 6433 balloons numbered by BOM id, and the BOM table (79 rows, continued on sheet 2). | none. Not in view, as the sheet notes: P06, P17, P24, P25 (small dogs and switch parts), B02, B05, B11, B18, B20. |
| `ANSWER.md` | | The data comes from drawing P18 and the fab hole table. | I wrote the summary and the M3 depth caution. |

### Covered
24 made parts, every one with `process = cnc`: P01 base, P02 y.bed, P03 y.mplate, P04 y.plate, P05 y.spoil (MDF),
P06 y.dog, P07 x.bed, P08 x.mplate (= the right upright), P09 x.plate, P10 x.z.bed, P11 x.z.mplate, P12 x.z.plate,
P13 x.z.sw_plate, P14 x.z.cap_a (x2), P15 x.riser, P16 x.mast, P17 x.dog, P18 left, P19 foot bracket (x4),
P21 panel, P22 strap_a (x2), P23 x_sw_block, P24 x_sw_plate, P25 y_sw_post.
**Left out:** P20 tray. It is printed PETG (fdm), not a machined part, so I deleted its sheet.

### Dimensions added by hand (as `drawing()` declarations in the project's lib, used only when drawings are made)
- `FootBracket` (P19): the angle's two wall thicknesses (8, 8).
- `CableMast` (P16): the post's and the shelf's thickness and width (12, 15, 8).
- `ChainRiser` (P15): the shelf and leg thickness (6, 6), and the pad's size and place (12 x 12 x 4.5, 44.5).
- `Bed` (P02, P07, P10): the floor's thickness, the trench's depth and the rib width (14, 39, 28).
- `Plate` (P04, P09, P12): the slab's thickness, the nut boss's size and its place under the slab.
- `ZPlate` (P12): the cradle's 84 x 106 size, its 31 height and its place.

### Not checked / still open for the shop
- **Not covered by a hand dimension:** the base's (P01) edge notch by S1. Its width and place are not dimensioned
  (read them from the DXF or STEP). The step on P11 x.z.mplate's top edge is only partly dimensioned (8 deep).
  On the other parts I did not check every step.
- Drawings show the part as modelled; `aicad drawing` runs no checks. The checked build is the fab export's,
  which passed.
- The two M3 clip taps on P18 (and the other clip-mount M3 taps, e.g. P01's P1-W1 and P16's B1) are drilled only
  as deep as their thread. See ANSWER.md.
- The supplier will want STEP files too: `scratch/fabout/fab/parts/` has one per part in the same shop frame.
