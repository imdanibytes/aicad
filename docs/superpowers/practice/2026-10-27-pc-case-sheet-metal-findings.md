# Sheet-metal PC case: status and findings

One of the four "will the system struggle?" objects that followed the router, the vise, the tire and the mouse
(the PC case, a helical gearbox, a drill housing, a bicycle frame). It is a mini-ITX desktop case
in 1mm galvanised steel (`examples/pc_case`), 323 x 240 x 79mm: a chassis bent from one blank (the base, front and
rear panels with return lips, short side lips) and a U-shaped cover (the top and both sides) that drops over it and
screws to the side lips. A mini-ITX board and an SFX supply stand in as bought boxes.

It builds with all 8 checks passing and no warning. The chassis lays flat to 346.2 x 412.3mm with 6 bends and 9
louvres; the cover to 477.2 x 240mm with 2 bends and 31 louvres. Both match the hand formula (DIN 6935's K = 0.325
at r = t, 2.081mm per 90deg bend). The fab pack carries both blanks as DXF and SVG, a bend table, and a STEP of each
formed part.

Before this, aicad had no sheet metal at all: no bend, no flat pattern, no sheet process. A box of 1mm walls could
be modelled as a shelled solid, but it had sharp corners, no blank, and nothing to send a laser or a brake.

## What aicad gained for it

- **`Flange(edge, length | height=, toward=, angle=, radius=, ends=, relief=)`.** It bends a leg off a sheet's edge
  face, growing outward so the parent keeps its size.
  - `height=` is the outside height a drawing gives (up to 90deg); `length=` is the straight leg past the bend, at
    any angle to 180deg (a hem).
  - The radius defaults to `[sheet] radius`, else the thickness. `ends=` insets it from the edge's ends and
    `relief=` cuts bend reliefs there.
  - Roles: `inner`, `outer`, `end` (so flanges chain: the chassis's return lips are flanges on flanges), `bend`, and
    `side["-u"]`/`side["+u"]`.
  - A flange that runs into the sheet is refused, with the overlap's volume and place (a corner tab into the next
    side, for example).
  - A flange's end faces are kept apart from the coplanar edge face beside them when the body is fused. Before, a
    second flange beside the first could not find its edge.
- **`Louvres(face, length, width, height, at=, opening=)`.** Lanced louvres, each a sloped hood over a slot, opening
  toward ±u or ±v. Positions are as for `Holes`; each one checks there is sheet under it.
- **The unfold (`aicad.kernel.unfold`).** It walks the largest face's side of the sheet across every bend and lays
  each face into that plane by unbending it: turned back about the bend's axis and moved on by the developed length,
  `angle * (r + K * t)`.
  - K comes from `[sheet] k_factor`, else DIN 6935.
  - Bend faces are developed point by point, so a hole across a bend lands where it is.
  - Louvres are left out of the walk by replaying the part's features without them, then drawn as forms.
  - A part that is not one sheet is refused as `not-a-sheet`, naming the face.
  - A flat that overlaps itself (a tab folded over a window) is measured and placed.
- **`process = "sheet"` and `[sheet]` in `project.toml`.** It holds `radius`, `k_factor`, `sheet_size` and
  `brake_length`, and brings nine lints read off the flat:
  - `sheet-unfold`, `sheet-size`, `sheet-bend-radius`, `sheet-flange-length`;
  - `sheet-hole-bend`, `sheet-hole-edge`, `sheet-bend-relief`, `sheet-louvre`;
  - `sheet-blank` (an info: the flat's size, the area cut, parts per stock sheet, the bends, and the blank's mass
    against the part's).

  Their figures (`aicad.sheet_rules`) are typical values, labelled as such, because the cloud environment can't open
  the shops' pages.
- **Flat output.** `aicad export --format flat` writes `flat/<part>.dxf` (R12: the outline and holes on `VISIBLE`,
  bend lines on `CENTER` with "UP 90° R1 K0.325" notes, louvres on `THIN`), an SVG preview, and `flat.md` with the
  bend table.
  - The fab pack writes the same under `sheet/` and `sheet.md`, plus each formed part's STEP in `parts/`.
  - The BOM's stock column reads "346.2 x 412.3 mm flat from 1mm sheet, 6 bends".
- **Tests:**
  - `tests/kernel/test_sheet.py`: the flat against the hand formula (the tray, an angled flange, a 120deg leg), the
    refusal, the overlap, each lint, the relief notches, and the export.
  - `tests/kernel/test_fuzz_sheet.py`: random flanges at random angle, radius and thickness to the formula and
    area; a flange and its lip in a chain; K's bounds.
  - `tests/test_pc_case.py`: builds clean, both flats to the formula, the fab pack.
- **No OpenCascade bug.** None turned up, so the 180-189 block is unused.

## Where aicad fell short (findings)

1. **A through hole goes through the whole body, not the sheet.** This was the first build's error. A hole or a cut
   `Extrude` on the rear panel, left through, also cut the front panel (silently, where it met material). The right
   lip's nut holes only failed (`no-effect`) because the left lip's through holes had already made them. Every cut
   in the example now gives the thickness as its depth. A sheet part wants "through" to mean through the sheet, or a
   lint for a through cut that makes holes in two walls.
   *Addressed 2026-10-27 (`kernel.walls`): a through hole or cut now stops at the wall it starts in, `until="all"`
   goes through everything, and a blind depth that runs into a second wall is the warning `cut-second-wall`.*
2. **No corner treatment.** A flange can't wrap a corner, so the chassis leaves its four corners open between the
   side lips and the panels. There is no closed or overlapped corner, no corner relief shape, and no weld.
3. **No bend order.** The table lists bends in the unfold's walk order. Nothing checks that the brake can make them:
   the return lips must be bent before the panels, and a 76mm panel next to a 10mm lip needs a gooseneck punch.
   Springback, air bending against bottoming, and a shop's own bend-deduction table aren't modelled.
4. **Flanges are rectangular legs.** A flange's outline can only be changed by cutting it afterwards. There is no
   sketched flange profile, jog, offset or hem feature (a 180deg `length=` flange is the nearest), and no flange
   along a curved edge.
5. **Forming tools stop at the louvre.** There is no emboss, rib, dimple, extruded hole, card-guide lance, or
   perforated pattern at scale (a mesh front would be thousands of holes). There is no tool library, so the louvres'
   size is not tied to a turret tool.
6. **No PEM or sheet hardware.** The clinch nuts and the board's clinch standoffs are only their 4.22mm holes. The
   BOM shows no fasteners ("screws: 0") and the cover's four M3 screws aren't modelled. The board and the supply have
   no source (two fab-pack gaps).
7. **Standards read by assumption.** The mini-ITX hole positions, the I/O aperture's place and the SFX screw
   pattern were set from memory and are labelled as assumed (the network blocks the standards). The SFX pattern was
   moved to 113 x 50mm to clear the rear bend (`sheet-hole-bend`), so it needs checking against a real supply.
   **Checked 2026-10-27** (`2026-10-27-standards-check.md`): the holes were right; the aperture was 8.3mm off
   sideways and 1.6mm high, and the supply's face was 125 wide with four holes outside it (the standard's face is
   100 wide, three #6-32). Fixed; clearing the rear bend now takes 8mm standoffs and 2mm strips under the supply.
8. **Shop drawings show the formed part only.** `drawings/` dimensions the bent chassis like a machined part. It has
   no flat view with bend lines or ordinate dimensions of the blank: those live only in `sheet/`'s DXF.
   Fixed 2026-10-27: a sheet part's drawing adds its flat pattern, out of projection (`Flat pattern, 1mm`): the
   blank, its bend lines and notes, its two sizes and each bend line's ordinate (`kernel.drawing_flat`).
9. **One flat direction.** The flat is drawn from the largest face's side, so "up" and "down" are relative to that
   side. There is no grain direction, no choice of the drawn side, and no nesting beyond a parts-per-sheet count.
10. **Only cylindrical bends.** A rolled cylinder, a cone, or a bend with a variable radius is `not-a-sheet`.

## Not modelled (what the case still lacks)

- The cover's screws, the feet themselves, the power button, the USB-C board, and the front panel's cables.
- An expansion slot or riser, a drive mount, and dust filters.
- The board's real outline and I/O shield, the cooler's real shape, and the supply's cables.
- Earthing: the cover and the chassis are bare galvanised steel, joined only by the four screws.

## Follow-up 2026-10-28: the PEM hardware (finding 6)

The hardware-fits spec (`2026-10-28-aicad-hardware-fits-buying-design.md` §5) adds PEM self-clinching hardware to `aicad.parts`. The CLS/CLSS nuts and the SO/BSO/TSO standoffs come from PennEngineering's tables: each carries its mounting hole, its least sheet thickness and its least centreline-to-edge distance. Figures with no table read are marked `typical`.
- `hole.clinch(item)` cuts the hole.
- The sheet lint `sheet-clinch` warns about a sheet that is too thin, or a hole too near an edge or a bend.
- `ClinchNut` and `Standoff` are placed parts that ride on their sheet in the build order.

The case now presses four CLS-M3-1 nuts into the chassis's side lips and four TSO-M3-8 standoffs into its floor, under the board. A plain SO-M3 needs a 1.02mm sheet, which the 1mm case is just short of. The cover's four M3 screws and the board's four are found by the fab pack, as into a tap, and sized by rule C:
- the cover's are ISO 4762 M3x4, a 1.53mm grip with the nut's 2.47mm thread;
- the board's are M3x5.

The BOM lists the nuts, the standoffs and both screw sizes. The build order fits the hardware with the chassis and then screws the cover into the nuts. The supply's screws, the board's and the supply's sources, and the feet are still open.
