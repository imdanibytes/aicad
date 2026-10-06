# Conventions: Gridfinity baseplates that fill a desk drawer, split for a 220mm bed

Date: 2026-10-06
Purpose: the m2e task `gridfinity_baseplate`'s research: how a maker fills a drawer of a given inside size with Gridfinity baseplates (the 42mm grid, the baseplate's socket profile, what to do with the leftover margin, how to split the plate for a small printer bed, how the pieces line up, how they are kept from sliding, the optional magnet and screw versions, and how they print), so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the Gridfinity community's unofficial specification (its README and its baseplate drawing, read from GitHub; the gridfinity.xyz page, which gave only the magnet text); gridfinity-rebuilt-openscad's source, read as text (`src/core/standard.scad`, `src/core/gridfinity-baseplate.scad`, `gridfinity-rebuilt-baseplate.scad`) and its baseplate documentation; Gridfinity Extended's `gridfinity_baseplate.scad` (its parameters and defaults); the drawer-fitting generators' documentation (DrawerForge's README, extrabold.tools' baseplate generator, GridfinityStudio's sizing guide); Zack Freedman's own baseplate listing (Thangs, seen via search: the page and his Printables pages refused the fetch tool with 403) and his launch video's description; the Prusa knowledge base on warping and elephant's foot. gridfinity.perplexinglabs.com is a script-only page that returned no readable text, so nothing here rests on it; a search listing describes it as fitting a drawer and splitting to the bed, which matches the generators above. Printables model pages (spacer remixes) refused the fetch tool; one is cited from its search listing. Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical`; a number worked from sourced ones says "worked".

---

## Conventional structure

- **A baseplate is a grid of square sockets on a 42mm pitch** ("the core of the gridfinity design is the 42x42x7mm grid format", unofficial specification README; GRID_DIMENSIONS_MM = [42, 42], gridfinity-rebuilt `standard.scad`). Each bin ("block") has one foot per unit that drops into a socket (unofficial specification: "every block fits into the z-shaped socket in a baseplate").
- **One cell of the baseplate is 42 × 42mm, 5mm tall, its outer corner 8.0mm across** (the unofficial specification's baseplate drawing: "42x42mm", "8.0Ø", "5mm"; gridfinity-rebuilt `gridfinity-baseplate.scad`: BASEPLATE_DIMENSIONS [42, 42], BASEPLATE_HEIGHT 5, BASEPLATE_OUTER_DIAMETER 8, so a 4mm outer radius).
- **The socket's profile, from the top edge down and in:** 2.15mm at 45°, 1.8mm vertical, 0.7mm at 45°: 4.65mm in all (gridfinity-rebuilt `_BASEPLATE_PROFILE`, "based on https://gridfinity.xyz/specification/"). The plate is 5mm tall, so 0.35mm of clearance is left below the profile, which "ensures the base makes contact with the baseplate lip" (gridfinity-rebuilt, BASEPLATE_HEIGHT's comment; 5 - 4.65 worked). The profile's corner radius is 4mm at the top and 4 - 2.85 = 1.15mm at its bottom (gridfinity-rebuilt BASEPLATE_INNER_RADIUS, worked), so the socket's bottom opening is 42 - 2 × 2.85 = 36.3mm square (worked).
- **Between two cells the wall is a ridge:** the two sockets' 45° faces meet at the 42mm boundary in a sharp top edge, and the ridge is 2 × 2.85 = 5.7mm wide at its foot (worked from the profile). At the plate's outer edge, with no padding, the last socket leaves a half-ridge, 2.85mm wide at the bottom and sharp at the top (gridfinity-rebuilt cuts each socket out of a block exactly n × 42mm, `gridfinity-rebuilt-baseplate.scad`).
- **The bin's foot it takes:** 41.5mm square at the top, 3.75mm corner radius, profile 0.8mm at 45°, 1.8mm vertical, 2.15mm at 45°: 4.75mm tall (gridfinity-rebuilt BASE_PROFILE, BASE_TOP_DIMENSIONS, BASE_TOP_RADIUS; unofficial specification: "41.5mm square to allow some tolerance"). The foot seats on the upper 45° faces with 0.25mm a side between the two verticals, its bottom level with the plate's bottom (worked from the two profiles). So the clearance is the standard's own: the socket is not opened up further.
- **Plate styles** (gridfinity-rebuilt docs `baseplates.md`; Zack Freedman's baseplate listing, seen via search):
  - thin, or "Frame": the ridges only, open underneath, 5mm tall: "minimum material, only outline" (gridfinity-rebuilt); "no room for screws or magnets, but saves filament and headroom" (Zack Freedman);
  - weighted: a solid bottom 6.4mm thick under the sockets, 11.4mm in all, with pockets for tyre weights (gridfinity-rebuilt bp_h_bot 6.4; worked) "for desktops, shelves, and other places where knocking stuff over is a big problem" (Zack Freedman);
  - skeletonized (magnet): a bottom thick enough for magnet pockets, its centre cut away; with magnets and no screw holes gridfinity-rebuilt adds 1 + 2.4 + 3.35 = 6.75mm under the sockets, 11.75mm in all (`calculate_offset_skeletonized`, worked);
  - screw-together: also 6.75mm added, with horizontal M3 holes through the edges to bolt neighbouring plates together (gridfinity-rebuilt `calculate_offset`, `cutter_screw_together`, d_screw 3.35).
- **Fit to drawer:** the generators fill as many whole units as fit and turn the rest into solid padding round the grid: gridfinity-rebuilt takes `distancex/distancey`, "alternatively, how large is the drawer", uses floor(distance / 42) units and pads the plate out to the distance, the padding split between the two sides by `fitx/fity` (-1 to 1, 0 centres it) (`gridfinity-rebuilt-baseplate.scad`; docs: "spacers for the sides of the bases, so that they fit perfectly inside your drawers"). Gridfinity Extended does the same with `oversize_method = "fill"` and the grid placed near, centre or far (`position_fill_grid_x`). extrabold.tools "fills your space with as many units as fit, handles the leftover margins", centred by default or pushed to one side. The padding is solid and as tall as the plate (gridfinity-rebuilt cuts the sockets out of one block of the padded size).
- **Splitting for the bed:** the drawer generators split a plate too big for the printer into pieces on grid lines: Gridfinity Extended's `build_plate_enabled` with `build_plate_size` (default [200, 250]) and `average_plate_sizes` ("spread out the plates, use if last row is small"); DrawerForge's "Balanced", "Staggered", "Fewest plates" and "Manual" splits; extrabold.tools' "Fewer Parts", "Balanced" and "T-Junctions" splits with a 10mm "Build Plate Margin". The padding goes on the pieces at the drawer's walls; a seam between two pieces has none, so the grid runs on at 42mm across it (gridfinity-rebuilt plates are exactly n × 42mm where unpadded, worked).

## For this drawer (worked)

| What | Value | How |
|---|---|---|
| Units along 380mm | 9 (378mm) | floor(380 / 42) = 9 (gridfinity-rebuilt's rule; GridfinityStudio: divide by 42, round down) |
| Units along 290mm | 6 (252mm) | floor(290 / 42) = 6 |
| Play along 380mm with no padding | 2mm | 380 - 378; within DrawerForge's "subtract 1–2 mm" |
| Leftover along 290mm | 38mm | 290 - 252; less 1mm of play, 37mm of padding: 18.5mm a side centred, or all on one side |
| A half-unit row along 290mm instead | 6.5 units = 273mm, 16mm of padding | only half-size (21mm) bins use the half row: Gridfinity Extended allows 0.5-unit widths; `typical` reasoning |
| Pieces | 4: the 9 units as 5 + 4 (210 + 168mm), the 6 as 3 + 3 (126 + 18.5 = 144.5mm with centred padding) | each axis is over 220mm, so at least two pieces each way (worked); balanced, not 5 + 5 + 1 style slivers (GridfinityStudio) |
| Largest piece | about 210 × 145mm | within the 220mm bed and extrabold's 10mm margin (210mm usable) to within any x padding |
| Tallest bin that fits 60mm | 7 units in a 5mm frame: 49mm + 4.4mm lip = 53.4mm; 8 units (60.4mm) does not | bin height N × 7mm plus the 4.4mm stacking lip (gridfinity-rebuilt STACKING_LIP_LINE: 0.7 + 1.8 + 1.9; `typical`, generators differ on the lip), the foot's bottom level with the drawer floor (worked) |
| The same with a magnet or weighted plate | bins sit 6.4 to 6.75mm higher: 7 units reaches about 60mm, so 6 units is the tallest | worked from the styles above |

## Choices and decision rules

- **Whole units, never a stretched grid.** The pitch stays 42mm and the leftover becomes padding (gridfinity-rebuilt, Gridfinity Extended, extrabold.tools): a cell widened to 380 / 9 = 42.2mm no longer matches any bin's foot or other baseplates (`typical` reasoning; gridfinity-rebuilt's note on BASE_GAP_MM: the 0.5mm gap "must be kept constant", "otherwise, they won't fit in normal grids").
- **The margin: padding, spacers or a half row.** Solid padding printed on the edge pieces is the generators' default (gridfinity-rebuilt, Gridfinity Extended, extrabold.tools); separate printed spacers or filler strips do the same job and can be reprinted if the measurement is off (spacer remixes on Printables, seen via search). Where to put it: centred looks even (gridfinity-rebuilt fitx = 0; extrabold.tools' default); all on one side leaves one wider strip, for pens or a label, or to clear a drawer's front lip (`typical`). A half-unit row (21mm) fills more of the 38mm with grid but takes only half-size bins (`typical`).
- **Clearance to the drawer: 1 to 2mm in all, per axis.** "Measure your drawer internally at its tightest point and subtract 1–2 mm so the finished assembly slides in" (DrawerForge). Measure at the floor, where the plates sit: drawer sides are often not square and have a fillet or lip at the bottom (`typical`).
- **Split on grid lines, balanced, fewest pieces.** Count the pieces per axis as ceil(units / max units per piece) (GridfinityStudio); prefer even pieces ("4 + 4 + 4 instead of 5 + 5 + 1", GridfinityStudio; Gridfinity Extended's `average_plate_sizes`); keep each piece inside the bed with a margin for a brim or skirt (extrabold.tools: 10mm). Staggered seams (DrawerForge, extrabold.tools' "T-Junctions") avoid a four-way corner; with only two pieces each way it is optional.
- **Joining the pieces.** Options, from simplest:
  - butted and held by the drawer: when the set fills the drawer to within 1 to 2mm, the walls keep the seams closed (`typical` reasoning from DrawerForge's clearance; GridfinityStudio lists "a fitted outer border");
  - printed connectors across each seam: clips (Gridfinity Extended: 10mm, 0.1mm tolerance; extrabold.tools ships clips with the download), dovetail or puzzle tabs, bowtie keys, snap or H-clips (DrawerForge's seven), butterfly keys (Gridfinity Extended: 5 × 4 × 1.5mm, 0.1mm, marked "not yet finalised"), filament pins (2mm × 8mm, Gridfinity Extended, "not yet finalised"); print a fit sample first (DrawerForge: "four tile pairs at graduated clearances");
  - bolted: the screw-together style, M3 through the edges (gridfinity-rebuilt), at the cost of 6.75mm of height.
  A 5mm frame leaves little room for a connector except in the padding or at the ridges' crossings (`typical`).
- **Stopping the slide.** In order of convention for a drawer:
  - fill the drawer, wall to wall, with padding or spacers (gridfinity-rebuilt's fit-to-drawer; Gridfinity Extended; GridfinityStudio's "perimeter spacers"), so the set has 1 to 2mm of play at most (DrawerForge);
  - add grip underneath: rubber feet ("Add rubber feet to keep the whole shebang from sliding", Zack Freedman), anti-slip drawer liner or removable adhesive (GridfinityStudio);
  - weight: the weighted plate with tyre weights (Zack Freedman; gridfinity-rebuilt style 1), which costs 6.4mm of height;
  - fix it down: countersunk or counterbored holes under each cell to screw the plate to the drawer floor (gridfinity-rebuilt `style_hole`: 3mm hole, counterbore 5.5mm × 3mm), permanent.
  Spring spacers that flex up to 3mm take up an uneven drawer (Printables spacer remix, seen via search) **(single source)**; they want PETG, not PLA (same).
- **Magnets and screws (optional).** Magnets are 6mm across and 2mm thick, in all four corners of every unit (unofficial specification; gridfinity.xyz); the holes 6.5mm × 2.4mm deep ("Zacks original used 6.5 and 2.4", Gridfinity Extended; gridfinity-rebuilt MAGNET_HOLE_RADIUS 6.5 / 2, depth 2 + 2 × 0.2), their centres 8mm in from each side of the cell, a 26mm square (gridfinity-rebuilt d_hole_from_side 8). A frame has no room for them (Zack Freedman); a magnet plate needs about 6.75mm more height (worked). In a 60mm drawer that costs a bin height unit (above), so the frame is the default and magnets are offered, not assumed (`typical`).

## Rules of thumb

- Grid pitch 42mm; height unit 7mm (unofficial specification).
- Baseplate cell 42 × 42 × 5mm, outer corner radius 4mm; socket 4.65mm deep in three steps (2.15 at 45°, 1.8 vertical, 0.7 at 45°), 0.35mm clear below (gridfinity-rebuilt; specification drawing).
- Units that fit = floor(inside size less 1 to 2mm, / 42) (gridfinity-rebuilt; GridfinityStudio; DrawerForge).
- Padding = the inside size less 1 to 2mm, less units × 42 (gridfinity-rebuilt; DrawerForge).
- Largest piece = the bed less about 10mm (extrabold.tools) **(single source)**; here 210mm, so at most 5 units (210mm) a piece along an axis.
- Magnets 6 × 2mm in 6.5 × 2.4mm holes, 26mm apart in each cell (unofficial specification; gridfinity-rebuilt; Gridfinity Extended).
- Bin height above the drawer floor in a frame plate: N × 7mm plus a 4.4mm lip (`typical`, gridfinity-rebuilt's lip).
- Print flat side down, sockets up, no supports, 0 to 15% infill (extrabold.tools); "no brims or support required", a 0.6mm or smaller nozzle, wider plates can curl so maximise bed adhesion (Zack Freedman, seen via search).
- Elephant's foot: the first layer prints wider; slicers shrink it by about 0.2mm with a 0.4mm nozzle (Prusa, elephant foot compensation); on a plate that butts a neighbour or a wall, a bottom-edge chamfer or the compensation keeps the seam closed (`typical`).
- Large flat PLA parts lift at the corners: a brim, glue stick, cooling, slower speeds (Prusa, warping); the plate's rounded outer corners help (`typical`).

## Common beginner mistakes

- The grid stretched to fill the drawer (42.2mm cells), so bins rattle and no other Gridfinity part fits (`typical`).
- The baseplate socket made as a copy of the bin's foot (41.5mm, 3.75mm radius, 0.8mm bottom step) instead of the plate's (42mm, 4mm, 0.7mm), so bins sit high or bind (gridfinity-rebuilt's two profiles).
- Square socket corners, so the bin's rounded foot rides on them (the specification drawing's 8.0Ø; gridfinity-rebuilt's 4mm outer radius).
- Padding put on a seam, or a gap left between pieces, so the 42mm pitch breaks across the seam and a bin spanning it does not drop in (`typical`; GridfinityStudio: test "one seam-spanning bin or holder").
- The plate set made to the drawer's exact inside size, so it does not go in, or 5mm undersize, so it slides (DrawerForge's 1 to 2mm).
- A piece one or two units wide left over by a greedy split (5 + 5 + 1 style) (GridfinityStudio).
- A piece at exactly 220mm, with no room for a brim or the bed's edge (extrabold.tools' 10mm margin).
- A magnet or weighted plate chosen without checking the drawer's height: in 60mm it costs the 7-unit bin (worked above).
- No elephant's-foot allowance on edges that butt, so seams gap by a few tenths and the drawer edge binds (`typical`; Prusa).
- Relying on the plates' weight alone in a drawer that is slammed: a frame weighs little (`typical`).

## Checklist

1. [ ] The grid is whole 42mm units: 9 along 380mm and 6 along 290mm (54 cells), or a stated half row along 290mm; the pitch is never stretched.
2. [ ] Each socket follows the baseplate profile: 42mm pitch, 4mm outer corner radius at the top, 2.15mm at 45°, 1.8mm vertical, 0.7mm at 45° (4.65mm), on a 5mm plate (0.35mm below), the corner radius following the profile down; the standard named in the docstring.
3. [ ] The leftover is filled with solid padding (or spacers or filler strips) on the outer edges only, placed as stated (centred, or to one side with a reason), so the set is 1 to 2mm smaller than the drawer each way.
4. [ ] The set is split into pieces on grid lines, each inside the 220mm bed with a margin (5 + 4 units by 3 + 3, four pieces), balanced, no sliver.
5. [ ] The pieces butt with no gap, so the 42mm pitch runs on across each seam; they are held in line by connectors or by the drawer's walls, as stated.
6. [ ] The set cannot slide: it fills the drawer to within 1 to 2mm each way; grip (feet, liner) or fixing is added or offered.
7. [ ] Each piece prints sockets up, flat on the bed, with no supports; the bottom edges that butt have an elephant's-foot chamfer or the compensation is named; the sharp ridge tops are the standard's, kept and checked on their own.
8. [ ] The plate's height and the tallest bin that then fits the 60mm drawer are stated; magnets and screws are optional, with their height cost.
9. [ ] The drawer is modelled as a context part, the pieces placed in it, with no interference and the play to each wall measured.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "fill my drawer with Gridfinity" | baseplates sized to the drawer | whole units plus padding (gridfinity-rebuilt fit-to-drawer) |
| "as fully as possible" | no wasted margin | floor(size / 42) units, the rest padding or a half row (gridfinity-rebuilt; Gridfinity Extended) |
| "small enough for my printer's bed" | split | pieces on grid lines within the bed less a margin (extrabold.tools; DrawerForge) |
| "don't slide around" | located in the drawer | padding to the walls, feet or liner (DrawerForge; Zack Freedman; GridfinityStudio) |
| "magnets", "so bins don't fall out when the drawer slams" | magnet plate | 6 × 2mm magnets, 6.5 × 2.4mm holes (specification; gridfinity-rebuilt) |

## Sources

- Gridfinity community, "Unofficial Gridfinity Specification", README ("42x42x7mm grid format", "z-shaped socket", blocks "41.5mm square", magnets "6mm diameter, 2mm thickness" in all four corners): https://github.com/gridfinity-unofficial/specification
- The same, baseplate drawing `images/diagram-profiles-baseplates.jpeg` (42x42mm cell, 8.0Ø outer corner, 5mm tall): https://github.com/gridfinity-unofficial/specification/blob/main/images/diagram-profiles-baseplates.jpeg
- gridfinity.xyz, "Specification" (the community's page; magnets 6 × 2mm, M3 screws in the corners; credited to Zack's Discord community; the profile drawings did not come through the fetch tool): https://gridfinity.xyz/specification/
- gridfinity-rebuilt-openscad, `src/core/gridfinity-baseplate.scad` (BASEPLATE_DIMENSIONS 42, BASEPLATE_HEIGHT 5, BASEPLATE_OUTER_DIAMETER 8, `_BASEPLATE_PROFILE` 0.7 / 1.8 / 2.15, the 0.35mm clearance): https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/src/core/gridfinity-baseplate.scad
- gridfinity-rebuilt-openscad, `src/core/standard.scad` (GRID_DIMENSIONS_MM 42; the bin's BASE_PROFILE 0.8 / 1.8 / 2.15, 41.5mm top, 3.75mm radius; STACKING_LIP_LINE; magnet holes 6.5mm, 2.4mm deep, 8mm from the side; baseplate counterbore 5.5 × 3mm; weighted bottom 6.4mm): https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/src/core/standard.scad
- gridfinity-rebuilt-openscad, `gridfinity-rebuilt-baseplate.scad` (fit to drawer: floor(distance / 42), padding, fitx; plate styles and their added heights; screw-together M3): https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/main/gridfinity-rebuilt-baseplate.scad
- gridfinity-rebuilt-openscad, baseplate documentation (styles thin, weighted, skeletonized; distancex "how large is the drawer"; spacers "so that they fit perfectly inside your drawers"): https://kennetek.github.io/gridfinity-rebuilt-openscad/baseplates/
- Gridfinity Extended (ostat), `gridfinity_baseplate.scad` (fill and placement of the grid, build_plate_size [200, 250], average_plate_sizes, magnets "Zacks original used 6.5 and 2.4", clip 10mm and 0.1mm, butterfly and filament connectors, plate_corner_radius 3.75 by default): https://github.com/ostat/gridfinity_extended_openscad/blob/main/gridfinity_baseplate.scad
- Zack Freedman, "Gridfinity Baseplates" (Frame, Weighted; 6 × 2mm magnets or M3 screws; rubber feet and tyre weights; no brims or supports, 0.6mm nozzle or smaller, wide plates curl; seen via search, the page refused the fetch tool with 403): https://thangs.com/designer/ZackFreedman/3d-model/Gridfinity%20Baseplates-60925
- Zack Freedman, "Gridfinity: Your Ultimate Modular Workshop is FREE!" (the launch video; its description links the baseplates and the parametric templates): https://www.youtube.com/watch?v=ra_9zU-mnl8
- DrawerForge (Oliver Johnson), README (measure at the tightest point, subtract 1–2mm; margins centred, one-sided or custom; Balanced, Staggered, Fewest plates splits; seven joint types; joint fit sample): https://github.com/Oliver-Johnson/DrawerForge
- extrabold.tools, "Gridfinity Baseplate Generator" docs (fills and centres the margins; 10mm build plate margin; Fewer Parts, Balanced, T-Junctions splits; clips; magnets 6 × 2mm; 4mm border radii; flat side down, no supports, 0–15% infill): https://www.extrabold.tools/docs/gridfinity-baseplate
- GridfinityStudio, "What Size Gridfinity Baseplate Do I Need?" (divide by 42, round down; ceil(units / max per piece); 4 + 4 + 4 not 5 + 5 + 1; connectors, perimeter spacers, anti-slip liner, removable adhesive, a fitted border; test a seam-spanning bin): https://gridfinitystudio.com/guides/what-size-gridfinity-baseplate-do-i-need
- Printables, "Gridfinity Baseplate Spring Spacer" (spring spacers for drawers that do not fit the grid, flex up to 3mm, PETG over PLA; seen via search, the page refused the fetch tool): https://www.printables.com/model/1702630-gridfinity-baseplate-spring-spacer
- Prusa Knowledge Base, "Warping" (large flat parts, brim, cooling for PLA, glue stick, small helper discs at corners): https://help.prusa3d.com/article/warping_2011
- Prusa Knowledge Base, "Elephant foot compensation" (the first layer prints wider; about 0.2mm with a 0.4mm nozzle): https://help.prusa3d.com/article/elephant-foot-compensation_114487
- gridfinity.perplexinglabs.com (a drawer-fitting generator; a script-only page that returned no readable text, so not relied on): https://gridfinity.perplexinglabs.com/
