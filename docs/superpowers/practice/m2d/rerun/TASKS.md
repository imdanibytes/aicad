# M2d re-run: the twelve tasks

The twelve parts of the M2 practice re-run (`docs/superpowers/practice/m2/TASKS.md`), modelled again after M2d, with three task statements fixed: the knob's and the enclosure's sizes, and the bookshelf's wording. Each task names its slug, its process and material, and its conventional design: the structure a maker in that trade would expect. Model it in `docs/superpowers/practice/m2d/rerun/<slug>/`, with the main part in `parts/<slug>.py`. Read the brief you were given first: it holds the rules, the sources you may use, the workflow and the report format.

Where a task gives a choice of process or material, choose one and say why in your report.

## Tier 1: single parts, basic features

1. **Wall hook** — slug `wall_hook` (fdm, PETG)
   - Conventional design: a back plate with two countersunk screw holes, and a curved arm with a lip, printed on its side for strength.
2. **Cable clip for a desk edge** — slug `cable_clip` (fdm, PETG)
   - Conventional design: a C-shaped clamp for a given desk thickness, plus a round channel with a snap-in slot narrower than the cable.
3. **Hex-key / screwdriver organizer** — slug `hex_organizer` (fdm, PLA)
   - Conventional design: a block with a row of holes sized to each tool, labelled by depth or size, with chamfered hole entries.
4. **Gridfinity bin, 1×2×3u** — slug `gridfinity_bin` (fdm, PLA)
   - Conventional design: the published standard base profile with a stacking lip, on a 42 mm grid.
5. **Knob with a D-shaft bore** — slug `knob` (fdm, PLA)
   - Conventional design: a revolved body with grip knurls or ribs, a D-profile bore at the shaft size with a press fit, and a pointer mark.
   - Sizes: the knob 40mm across and 22mm tall, for a 6.35mm (1/4 in) D-shaft measuring 5.8mm across its flat; the shaft goes 14mm into the knob.

## Tier 2: parts that need a real design choice

6. **Shelf bracket** — slug `shelf_bracket` (sls nylon, or cnc aluminium)
   - Conventional design: an L with a diagonal gusset, slotted screw holes on the wall leg, and load along the gusset.
7. **Pipe flange, DN25** — slug `pipe_flange` (cnc, steel)
   - Conventional design: a revolved hub and disc, a bolt circle to the standard's dimensions, a raised face, chamfers.
8. **Pillow-block bearing housing for a 608** — slug `pillow_block` (cnc, aluminium 6061)
   - Conventional design: a base with two slotted mounting holes, a boss with the bearing bore at a press fit, and a shoulder to locate the bearing.
9. **Picture frame, 5×7 in** — slug `picture_frame` (woodwork, oak)
   - Conventional design: four mitred rails, a rebate (rabbet) for glass, backing and print, and a hanging slot.
10. **Box with a sliding lid** — slug `sliding_box` (woodwork, plywood; or fdm)
    - Conventional design: four walls with a groove near the top on three of them, a lid sliding in the grooves with a clearance fit, and a finger notch.

## Assemblies

11. **Bookshelf** — slug `bookshelf` (woodwork, oak; not 3D printed)
    - An oak bookcase 1200mm tall, 800mm wide and 280mm deep: a base shelf whose top is 100mm above the floor, four shelves above the base, plus a top; a 6mm plywood back; a 40mm cord hole in the base shelf, the cord hole's centre 30mm from the back panel's front face; it must not wobble; it is not 3D printed.
12. **Electronics enclosure** — slug `enclosure` (fdm, PETG)
    - A PETG enclosure for an 84 × 45 × 1.6mm board with four M3 mounting holes on a 76 × 37mm rectangle and 14mm of components above it; a USB-C socket in the middle of one short edge, its front flush with the board's edge, that a cable must plug into with the lid on; vents; and a screwed lid.
