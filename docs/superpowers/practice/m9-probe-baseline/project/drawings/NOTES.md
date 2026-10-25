# What is in drawings/, and who made it

Everything comes from aicad master e95e40c: `aicad export parts/router.py --format fab` (the fab pack in `out/fab/`) and
`aicad render ... --views iso,front,top,right --size 1600x1200`. The two layout scripts are in `../scratch/`
(`drawings.py`, `assembly.py`), using build123d and matplotlib.

## P01-...pdf / .png to P25-...pdf / .png: one A3 shop drawing per machined part (24 sheets: 23 in 6061, 1 in MDF)
Covered: P01 base, P02 y.bed, P03 y.mplate, P04 y.plate, P05 y.spoil (MDF), P06 y.dog, P07 x.bed, P08 x.mplate,
P09 x.plate, P10 x.z.bed, P11 x.z.mplate, P12 x.z.plate, P13 x.z.sw_plate, P14 x.z.cap_a (qty 2, covers cap_b),
P15 x.riser, P16 x.mast, P17 x.dog, P18 left, P19 brackets (qty 4), P21 panel, P22 strap (qty 2), P23 x_sw_block,
P24 x_sw_plate, P25 y_sw_post. Not covered: P20 tray, which is printed (FDM), not machined.
- **aicad made:** the part's STEP in its shop frame, with stock, material and quantity (the BOM). It also made the hole
  table: every hole with its feature, face and setup, its mouth position, kind, thread and tap drill, depth,
  counterbore, fit class and screw, all from the checked model. The checks covered machinability lints, screw
  engagement, fits and reach (654 checks passed, 12 allowed).
- **I made by hand:** the sheet itself. The three third-angle views are build123d hidden-line projections of the fab
  STEP. I placed the red hole balloons from the hole table's coordinates, drew the overall-size dimensions from the
  STEP's box, and grouped the hole table into callouts ("4x counterbore Ø5.5 thru, Ø10 x 5.2 deep"). The title block
  and the general note (ISO 2768-m, as the hole table states; threads 6H; break edges 0.2-0.5, from the machining
  skill) are mine too.
- **Not on the drawings:** individual position dimensions on the views (positions are tabulated, as an ordinate hole
  table). Also missing: dimensions of non-hole features such as pockets, steps, the base's notch, slot lengths, corner
  radii and chamfers, so the STEP governs for those. There are no section views, no surface finish and no numeric
  bands for the H7 bores (only the class is named). I checked the balloons on the side faces by eye only.

## assembly-router.pdf (+ assembly-router-1..4 .png): the general assembly with its parts list
- **aicad made:** the four shaded assembled views (render), the exploded iso with build-step balloons and BOM ids
  (fab's explode-iso.png, from the verified build order), and the BOM (79 rows: made parts, bought parts, fasteners with
  derived or declared lengths, stock by length).
- **I made by hand:** the A3 layout, the title text and the parts-list table, typeset from bom.csv (cells shortened; the
  full rows with sources are in out/fab/bom.md). The balloons are build steps, not BOM item numbers. The legend maps
  steps to BOM ids, but a classic "item number to balloon" assembly drawing is not produced.

## ANSWER.md
- The data is aicad's fab hole table (holes/P18-left.csv). I cross-checked it with `aicad inspect` (the points) and
  `aicad measure` (tap drill diameters 3.3 and 4.2). The mapping from model to shop coordinates and the M3 drill-depth
  query are my own reading.
