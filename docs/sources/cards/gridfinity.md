# Research note: the `gridfinity` card (Gridfinity bins and baseplates)

M2e Task 10. Read 2026-10-06. This note records where each value of `src/aicad/cards/gridfinity.py` comes from,
which of the brief's starting values (the Gridfinity rows of `working-to-a-standard/resources/numbers.md`) it confirms
or corrects, and how conflicts were settled (M2e Decision 4). No document's text is copied: values only, with their
places.

## What the standard is

Gridfinity is Zack Freedman's (2022) modular storage system, published as his models (Fusion 360 and STL, CC
BY-NC-SA) and a video, not as a dimensioned document. The community publishes dimensioned drawings of his original
models, and the reference generator encodes them. There is no standards body, so no source is `standard`: the
drawings and the generator are treated as `maker` sources (a published dimensioned drawing of the parts made to the
standard), and the card has no `PUBLIC_ONLY`.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `STU_*` | Stu142, *Gridfinity Documentation*, "Original Spec" (FreeCAD drawings of Zack Freedman's original models, V1, 2023-11-10) | drawings: Baseplate Profile (01-1), Baseplate Total Width (01-2), Baseplate Radius (01-3), Bin Profile Width (02-2), Bin Bottom Profile (02-3), Bin Radius (02-3), Bin Total Height (02-6), Bin Total Width (02-8), Bin Sharp Stacking Lip Profile (03-2); the README's magnets (6 x 2mm) and M3 screws | maker | https://github.com/Stu142/Gridfinity-Documentation (SVGs under `drawing_svg/`, their dimension text read) | 2026-10-06 |
| `WILLTREE8` | willtree8, *Gridfinity Design Reference v5*, the drawing gridfinity.xyz's specification page shows ("based on and not intended as a replacement for Zack Freedman's original designs") | Profiles; Enlarged Design (profile and plan); Height Units; Baseplate Design; Enlarged Stacking Lip; Enlarged Baseplate | maker | https://gridfinity.xyz/assets/img/spec_draft_willtree8.jpg (from https://gridfinity.xyz/specification/) | 2026-10-06 |
| `REBUILT_PLATE` | kennetek et al., *gridfinity-rebuilt-openscad*, `src/core/gridfinity-baseplate.scad` | `BASEPLATE_HEIGHT = 5`: the socket's 4.65mm profile plus a straight clearance height below it, "as required by spec" (fix round 1) | maker | https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/src/core/gridfinity-baseplate.scad | 2026-10-06 |
| `REBUILT_LIP` | kennetek et al., *gridfinity-rebuilt-openscad*, `src/core/wall.scad` | `stacking_lip_height()`: the lip's 45° tip filleted 0.6mm (`STACKING_LIP_FILLET_RADIUS`, standard.scad) stands 3.55mm above the wall (0.6 / tan 22.5° = 1.45mm down the outside face, the arc's top 0.6mm above its centre) (fix round 1) | maker | https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/src/core/wall.scad | 2026-10-06 |
| (corroboration) | kennetek et al., *gridfinity-rebuilt-openscad*, `src/core/standard.scad` | `GRID_DIMENSIONS_MM`, `BASE_PROFILE`, `BASE_TOP_RADIUS`, `BASE_TOP_DIMENSIONS`, `BASE_HEIGHT`, `STACKING_LIP_LINE`, `MAGNET_HOLE_RADIUS`, `MAGNET_HOLE_DEPTH`, `HOLE_DISTANCE_FROM_BOTTOM_EDGE` ("Based on https://gridfinity.xyz/specification/") | maker | https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/src/core/standard.scad | 2026-10-06 |
| (corroboration) | gridfinity-unofficial, *Unofficial Gridfinity Specification* | "The Block": 41.5mm square; magnets 6mm x 2mm; its two profile diagrams (bin 41.5 x 41.5, 3.75 corner, 4.75 tall; baseplate 42 x 42, 8.0 corner, 5mm) | maker | https://github.com/gridfinity-unofficial/specification | 2026-10-06 |
| `REBUILT_PAD` | kennetek et al., *gridfinity-rebuilt-openscad*, `gridfinity-rebuilt-baseplate.scad` (card gaps B4) | "Fit to Drawer": `distancex`/`distancey` (the drawer's size), `fitx`/`fity` (-1 to 1, where the extra space goes); `gridfinityBaseplate()`'s `min_size_mm` ("Extra space is filled with solid material"), `padding_mm = size_mm - grid_size_mm` split between -X/+X and -Y/+Y by `fit_offset`, the outer corners (padding included) rounded | maker | https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/gridfinity-rebuilt-baseplate.scad (raw source read; docs/baseplates.md gives the parameters) | 2026-10-06 |
| (corroboration of `REBUILT_PAD`) | ostat, *Gridfinity Extended OpenSCAD*, `gridfinity_baseplate.scad` | `outer_Width`/`outer_Depth` (grid units or mm), `position_grid_in_outer_x/_y` near, center or far: `outerPadding = totalOuterSize - gf_size`, its share before the grid by the position | maker | https://github.com/ostat/gridfinity_extended_openscad/blob/main/gridfinity_baseplate.scad | 2026-10-06 |
| `GRID_PLAY` | the 0.25mm offset between a foot and its socket (willtree8's enlarged baseplate and stacking lip; Stu142's 41.5mm bin in a 42mm socket) | — | typical | — | 2026-10-06 |

Also tried: Printables' "Gridfinity Specification" (417152) and Zack Freedman's model pages on Printables and Thangs
(HTTP 403, not read); gridfinity.xyz's specification page itself has only magnets (6 x 2mm, "M3 screws in the
corners") and the willtree8 drawing.

## Values

### The grid and a bin (`bin(units_x, units_y, units_z, lip=True)`)

| value | card field | figure | source | the brief's starting value |
|---|---|---|---|---|
| grid pitch | `grid` | 42mm | `STU_BIN_WIDTH`; willtree8 42 x 42mm; rebuilt `GRID_DIMENSIONS_MM` | confirmed |
| the gap | `gap` | a bin is units x 42mm less 0.5mm overall (41.5 for one, 83.5 for two) | `STU_BIN_WIDTH` ("Grid X Unit * Grid Size - 0.5"); willtree8 "41.5x41.5mm (0.5mm tolerance)"; rebuilt `BASE_GAP_MM` | confirmed: "units × 42mm − the clearance" is less 0.5mm once overall, not per unit |
| height unit | `height_unit` | 7mm | `STU_BIN_HEIGHT` ("U1 = 7"); willtree8 "1u = 7mm" | confirmed |
| bin height | `height`, `total`, `lip_min` | units x 7mm from the bottom of the feet to the top of the wall; the sharp stacking lip's 4.4mm above (`total`), a filleted one's at least 3.55mm (`lip_min`, `REBUILT_LIP`) | `STU_BIN_HEIGHT` ("7 * 6 + 4.4 = 46.4"; "for no stacking lip: 7 * 6 = 42"); willtree8 (2u with lip 18.4mm); rebuilt `BASE_HEIGHT = 7` (the base is one unit) | confirmed, and no longer typical (see conflicts) |
| foot profile | `foot_low`, `foot_mid`, `foot_top`, `foot_h` | from the bottom: 0.8mm at 45°, 1.8mm upright, 2.15mm at 45°: 4.75mm | `STU_FOOT` (Bin Bottom Profile); willtree8; rebuilt `BASE_PROFILE` | confirmed |
| foot's bottom | `foot_inset` | 2.95mm inside the unit's outline: 35.6mm square | `STU_FOOT` (Bin Profile Width: 2.95 + 35.6 + 2.95 = 41.5); willtree8 35.6 | new |
| the base above the foot | — | 2.25mm more to one unit (4.75 + 2.25 = 7) | `STU_FOOT` | new (recorded, not a field: the wall above the foot is the body's) |
| corners | `corner`, `corner_mid`, `corner_low` | R3.75 at the outline (the foot's top), R1.6 on the upright, R0.8 at the bottom: one radius inset with the profile | `STU_BIN_RADIUS`; willtree8 7.5Ø, 3.2Ø, 1.6Ø; rebuilt `BASE_TOP_RADIUS = 7.5/2` | confirmed (3.75), the other two new |
| stacking lip | `lip_top`, `lip_mid`, `lip_low`, `lip_h`, `lip_inset` | from a sharp top edge on the outside face, inward and down: 1.9mm at 45°, 1.8mm upright, 0.7mm at 45°: 4.4mm tall, 2.6mm in | `STU_LIP` (sharp lip); willtree8 (0.7, 1.8, 1.9; 0.25 offset); rebuilt `STACKING_LIP_LINE` | confirmed |
| magnets | `magnet_hole`, `magnet_depth`, `magnet_square`; `MAGNET_D`, `MAGNET_T` | 6 x 2mm magnets in 6.5mm pockets 2.4mm deep, four per unit on a 26mm square (7.75mm in from the outline; 4.8mm in from the foot's bottom edge) | `STU_BIN_RADIUS`, `STU_README`; willtree8 6.5Ø, 4.8; rebuilt 6.5, 2 + 2 x 0.2, 4.8 | new (the brief: "magnet pockets optional") |
| M3 holes | `SCREW_HOLE` | 3mm, 6mm deep, in the magnets' places | `STU_BIN_RADIUS`; willtree8 3.0Ø | new |

### A baseplate (`baseplate(units_x, units_y)`)

| value | card field | figure | source | brief |
|---|---|---|---|---|
| outline | `width`, `depth`, `corner` | units x 42mm exactly (no gap), R4 corners | `STU_PLATE_WIDTH` (2 x 42 = 84); `STU_PLATE_RADIUS` (R4); willtree8 42x42mm, 8.0Ø | new |
| socket | `socket_top`, `socket_mid`, `socket_low`, `socket_h` | from the top: 2.15mm at 45°, 1.8mm upright, 0.7mm at 45°: 4.65mm deep | `STU_PLATE_PROFILE`; willtree8's enlarged baseplate (2.15, 1.8, 0.7) | new |
| socket's bottom | `socket_inset` | 2.85mm in: 36.3mm square (the upright 37.7mm) | `STU_PLATE_PROFILE` (42 − 2.85 − 2.85 = 36.3; 42 − 2.15 − 2.15 = 37.7) | new |
| seat | `seat`, `socket_depth` | straight down 0.35mm below the profile, so a foot's bottom (4.75mm tall, 0.25mm in) lies 5.0mm below the top: a plate at least 5mm thick, or a floor at least 5mm down | `REBUILT_PLATE` (`BASEPLATE_HEIGHT = 5`); willtree8 "~5mm"; the unofficial specification 5mm | new (fix round 1) |
| socket corners | `corner_mid`, `corner_low` | R4 at the top, R1.85 on the upright, R1.15 at the bottom | `STU_PLATE_RADIUS` | new |
| magnets, screws | `magnet_*`, `screw_hole` | 6.5mm pockets 2.4mm deep on the 26mm square; screw holes 3.5mm | `STU_PLATE_RADIUS` | new |

### The rules' tolerances (typical)

| value | field | figure | why |
|---|---|---|---|
| outline, profile and height | `grid_tol` | 0.1mm | a foot sits 0.25mm inside its socket all round (willtree8's offset); a bin within 0.1mm keeps more than half that play. The same modelling tolerance holds a bin's height (fix round 1: the 0.25mm `height_tol`, argued from the lip's rounding, is gone; the lip's own range is `lip_min` to `lip_h`) |

## Conflicts and how they were settled

1. **Whether a bin's height units include the lip, or the base.** The brief and `numbers.md` marked the height
   "typical (generators differ)". Stu142's drawing, willtree8's height-units panel and gridfinity-rebuilt agree: the
   units count from the bottom of the feet (the 7mm base is the first unit) to the top of the wall, and the lip
   stands 4.4mm above. Decision 4 takes that. `bin(..., lip=False)` follows a bin with no lip; the `height` rule names
   a missing lip, and feet added under the units.
2. **The baseplate's height: 4.65mm or 5mm.** Stu142 dimensions the socket's profile, 0.7 + 1.8 + 2.15 = 4.65mm, as
   does willtree8's enlarged baseplate; willtree8 prints the plate "~5mm" and the unofficial specification 5mm.
   Both are right: the profile is 4.65mm, and gridfinity-rebuilt's `BASEPLATE_HEIGHT = 5` adds a straight 0.35mm
   clearance under it, "as required by spec". The foot is 4.75mm tall and sits 0.25mm in, so its bottom lies 5.0mm
   below the plate's top: a floor at 4.65mm would hold every bin 0.35mm high, and a 4.65mm open plate leaves the feet
   standing out below. The card takes the profile (4.65mm) and the seat (0.35mm): the plate at least 5mm thick, a
   floor at least 5mm down. (The first version of this note took 4.65mm as the plate's height; review fix round 1
   corrected it.)
3. **The stacking lip's tip: sharp or rounded.** Stu142 gives a sharp and a rounded lip and says the rounded one is
   close to, not the same as, Zack's; gridfinity-rebuilt fillets the tip 0.6mm and adds a support under it, so its
   lip stands 3.55mm above the wall, not 4.4mm. The card records the sharp profile (willtree8's and rebuilt's line)
   in a convention, and the `height` rule takes the wall's units x 7mm, which every source agrees on, with the lip's
   top anywhere from rebuilt's 3.55mm to the sharp 4.4mm above it.
4. **The gap: per unit or overall.** All sources take 0.5mm once overall (Stu142's "Grid X Unit * Grid Size − 0.5";
   rebuilt keeps the per-base 0.5mm gap with bases on the 42mm pitch). The card's outline is units x 42 − 0.5.

## Decisions in the card's design

- **Roles: `footprint` only (a face), for both specs.** The brief (and the M2e plan) named `footprint` (face) and
  `feet` (feature); review accepted the change (fix round 1). A
  bin of several units has one ruled loft per unit (a `Loft` takes no `.at_each()`, README), so no one feature binds
  all its feet. The card probes the feet in the body instead (`Measure.in_body`, added in this task), unit by unit on
  the grid. `footprint` is a foot's bottom (every foot's bottom lies in its plane) or a baseplate's underside: it gives
  the plane, the axes (`Measure.extent_axes`) and the normal; the outline is the body seen square to it
  (`Measure.silhouette`) and the height its span along the normal (`Measure.body_span`, added in this task).
- **Rules.** A bin: `grid` (the outline), `feet` (one foot per unit on the profile, its corners rounded), `height`
  (units x 7, plus a lip of 3.55 to 4.4mm, the lip shown in the body: below). A baseplate: `grid` (units x 42, no gap) and `sockets` (one per unit on
  the profile and its seat, corners rounded, the plate at least 5mm thick, a floor if any at least 5mm down). The
  brief's `height` for a baseplate is the sockets' depth, inside `sockets`.
- **Probing.** At the middle of each of the profile's three segments, on the four sides, points 0.1mm inside the
  profile must be solid (a foot) or empty (a socket) and points 0.1mm outside it the other way; at the two 45° segments
  the four corners are probed the same way on the diagonal, where a corner of the profile's radius reaches. This finds a
  square corner, a foot too wide or narrow, a socket too shallow, and one foot under several units (no gap between
  feet). Magnet and screw holes lie clear of every probe. A probe 0.1mm off the arc along each axis puts the corner
  radius's band at about ±0.34mm (0.1 / (1 − 1/√2)) about the profile's; the seat is probed on its sides only.
- **The lip is probed (M2e final review).** `spec.total` includes the lip, so a body extruded to `total` without
  `lip_profile()` has the lip's height and passed `height`. With `lip=True` the rule now probes the body
  (`Measure.in_body`) at the middle of each side of the outline: at the middle of the lip's 0.7mm 45° foot, material
  0.1mm outside its face (2.15mm inside the outline, 0.35mm above the wall); at the middle of its 1.8mm upright,
  material 0.1mm outside its face (1.8mm in) and none 0.1mm inside it (2mm in, the lip's opening), 1.6mm above the
  wall. Each side is probed at two stations a quarter of a unit in from the first unit's boundaries, and fails only
  when both miss: a 2xN bin's mid-side is a unit boundary, where a centre divider rising above the wall stood in the
  lip's opening (re-review; tested with a 2x1 bin's divider 2mm above the wall and to the top). The lip's top segment,
  which gridfinity-rebuilt's 0.6mm fillet changes, is never probed, so both lip styles pass. A body solid above the wall, and straight walls to the top (1.2mm thin or 2.2mm thick), fail: "25.4mm, but no
  stacking lip: material 2mm inside the outline, 1.6mm above the wall, in the lip's opening, on its +u side (cut
  spec.lip_profile())". A footprint that is not the bin's bottom skips the probe (`feet` names it).
- **Conventions:** the stacking lip's profile (and its thin top, checked with `min_wall(t, on=)`); magnets optional;
  printing on the feet or the underside with no supports.

## Card gaps (M2e follow-up, 2026-10-06)

### B4: a padded baseplate

The cards-arm pilot's drawer-insert agent cast solid padding into a baseplate's edges, the conventional way to fit a
drawer, and the `grid` rule refused it (the plate is units x 42mm exactly). It moved the padding into separate strips,
eight printed pieces instead of four: the card shaped the design away from the convention.

**The convention.** Both reference generators pad a baseplate to a drawer with solid material in the plate itself:
- gridfinity-rebuilt-openscad's "Fit to Drawer" (`REBUILT_PAD`): the plate is at least `distancex` x `distancey`,
  the grid of whole units inside it, the extra space "filled with solid material" and split between the two sides of
  each axis by `fitx`/`fity` (-1 all on the negative side, 0 even, 1 all on the positive), the outer corners rounded
  with the padding;
- Gridfinity Extended's `outer_Width`/`outer_Depth` with `position_grid_in_outer` near, center or far.

**The card.** `baseplate(units_x, units_y, pad=...)`: `pad` one length all round, or `(left, right, front, back)`,
left along -u (rebuilt's -X), front along -v (-Y); lengths of at least 0, anything else `unknown-spec`. The spec
holds `pad_left`, `pad_right`, `pad_front`, `pad_back` (sourced to `REBUILT_PAD`: the author's lengths, the convention
rebuilt's), and `width`/`depth` become the units plus the padding (`REBUILT_PAD` when padded, `STU_PLATE_WIDTH`
otherwise). An unpadded `baseplate(3, 2)` is unchanged.
- `grid`: the outline is the units plus the stated padding, within 0.1mm. An unpadded spec on a plate larger than its
  units says so: "10mm x 8mm over the units: padded? state it, baseplate(2, 2, pad=(left, right, front, back))".
- `sockets`: the grid's middle lies `((left - right) / 2, (front - back) / 2)` from the plate's (its bounding box's
  middle, which no socket moves). The footprint's axes have no sign, so for a padded plate the frame is made
  right-handed (u, v and the footprint's inward normal, as the plate is drawn) and the grid read each way the plate
  may lie: as drawn and half a turn round, and a quarter turn each way too when the plate is square. It passes when
  one way holds. When none does, a plate whose sockets sit on its middle (the padding ignored) is named as such;
  otherwise the fault of the way with the fewest units at fault.
- Helpers: `unit_centres()` (so `magnet_points()`) places the grid where the padding puts it; `outline()` is the
  padded plate about its middle, corners `PLATE_CORNER` as rebuilt rounds them.

Tested: plates padded unevenly, evenly and on one side pass, open or floored, as drawn and turned (half a turn, 33deg,
a square one a quarter turn each way); sockets centred on a padded plate fail `sockets` naming the padding; one socket
1mm off fails `sockets` at that unit; padding of a negative length, two lengths, a bare number or an angle is refused.
