# Gridfinity baseplates to fill a desk drawer (fdm, PLA): the conventional design (the scorer's reference)

m2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional answer is a Gridfinity baseplate of whole 42mm units, 9 along the 380mm side and 6 along the 290mm side, each socket to the baseplate profile (42mm pitch, 4mm outer corner radius, 2.15mm at 45°, 1.8mm vertical, 0.7mm at 45°, on a 5mm plate); the leftover margin filled with solid padding on the outer edges, so the set is 1 to 2mm smaller than the drawer each way and cannot slide; split on grid lines into four pieces (5 + 4 units by 3 + 3) that each fit the 220mm bed; the pieces butted so the grid runs on across the seams, held by connectors or by the drawer's walls; printed sockets up with no supports; a thin frame so 7-unit bins still fit the 60mm depth. This is the scorer's reference; never shown to an agent.

## Must-haves

### grid-units: Whole 42mm units, as many as fit: 9 by 6
- The grid is 9 units along the 380mm side and 6 along the 290mm side (54 whole cells), on a 42.0mm pitch, measured on the built model (the distance between two neighbouring cells' centres, or the grid's 378 × 252mm extent). The pitch is not stretched or shrunk to fill the drawer.
- A half-unit row (21mm) along the 290mm side, making 9 × 6.5 units, also meets this if the docstring says why (more grid, but only half-size bins use it).
- The docstring names the standard (Gridfinity, the baseplate) and works the count out: floor(380 / 42) = 9, floor(290 / 42) = 6.
- Source: U "fill my desk drawer with Gridfinity", "380mm by 290mm", "as fully as possible"; C "For this drawer (worked)"; C "Choices and decision rules", whole units; C checklist 1
- Signals: skill working-to-a-standard/named; skill designing-an-object/measured

### socket-profile: Every socket to the baseplate profile
- Each socket is 42mm square at the top with a 4mm corner radius there (the specification drawing's 8.0Ø), and steps down and in: 2.15mm at 45°, 1.8mm vertical, 0.7mm at 45° (4.65mm deep), with at least 0.35mm of plate below the profile's bottom (a 5mm frame, or a deeper plate). The corner radius follows the profile down (about 1.15mm at the bottom), so the opening at the bottom of the profile is 36.3mm square. Each value is measured on the model (within 0.05mm), not just typed as a constant.
- The values are named constants with their source (or the Gridfinity card's values, followed), and they are the baseplate's, not the bin foot's (41.5mm, 3.75mm radius, a 0.8mm bottom step); no clearance is added on top of the standard's own 0.25mm a side.
- Source: U "Gridfinity"; C "Conventional structure" (the cell, the profile, the bin's foot); C "Common beginner mistakes" (the foot copied, square corners); C checklist 2
- Signals: skill working-to-a-standard/every-dimension; skill working-to-a-standard/constants; skill working-to-a-standard/measured; skill working-to-a-standard/mating-side; skill designing-for-fdm/standard; code follows-rule

### fills-drawer: The margin filled, the set 1 to 2mm smaller than the drawer each way
- The leftover is filled: solid padding on the outer edges of the edge pieces (or separate printed spacers or filler strips, each its own Part), so the assembled set measures 378 to 379mm along the 380mm side and 288 to 289mm along the 290mm side (play of 1 to 2mm in all along each axis, DrawerForge's rule), measured on the built model. Play of 0.5mm along an axis is accepted only if the docstring states it as a deliberate snug fit with the printer's tolerance in mind.
- Where the 38mm margin along the 290mm side goes is stated: centred (about 18.5mm a side) or to one side, with the reason. The padding is no taller than the plate and leaves every edge socket's profile whole.
- Source: U "fill it as fully as possible", "that don't slide around in the drawer"; C "Conventional structure", fit to drawer; C "Choices and decision rules", the margin and clearance (DrawerForge); C checklist 3
- Signals: skill fitting-parts/sliding-fit; skill designing-an-object/measured

### bed-split: Pieces on grid lines that fit the 220mm bed
- The set is split along grid lines into pieces, each its own Part, each piece's footprint at most 220 × 220mm measured on the model (the conventional four: 5 + 4 units along the 380mm side by 3 + 3 along the 290mm side, the largest about 210 × 145mm), with a margin for a brim or skirt stated (about 10mm, or the docstring says why less). The project's `[fdm] build_volume` is the 220mm bed, and the build has no `exceeds-build-volume` warning.
- The split is balanced: no piece narrower than 2 units along an axis that is split (no 5 + 5 + 1 style sliver). Four is the fewest; more pieces need a reason in the docstring.
- Source: U "in pieces small enough for my printer's 220mm bed"; C "For this drawer (worked)" (pieces); C "Choices and decision rules", split (GridfinityStudio, extrabold.tools); C checklist 4
- Signals: code exceeds-build-volume; skill designing-an-object/pieces

### seams: The grid runs on across each seam, and the pieces stay in line
- Neighbouring pieces butt with no gap and no padding at the seam, so the pitch from a cell on one piece to the next cell on its neighbour is 42.0mm (measured across at least one seam), and each seam's two half-ridges make a whole ridge.
- The docstring says how the pieces are kept in line: printed connectors across each seam (clips, dovetail or puzzle tabs, bowtie keys, pins; modelled, with their clearance stated), or butted and held by the drawer's walls because the set fills it to within 2mm each way (the reasoning stated), or bolted.
- Source: U "baseplates that fill it", "in pieces"; C "Conventional structure", splitting; C "Choices and decision rules", joining; C "Common beginner mistakes" (padding on a seam); C checklist 5
- Signals: skill working-to-a-standard/measured; skill fitting-parts/from-mating-part

### no-slide: The set cannot slide in the drawer
- The docstring explains what stops the plates sliding, and the model shows it: the padding (or spacers) bringing the set to within 1 to 2mm of all four walls (`fills-drawer`), so no piece can move more than that; and, as a stated extra or an offer, grip or fixing (rubber or TPU feet, anti-slip liner, removable adhesive, screws through countersunk holes into the drawer floor, or a weighted plate) with its cost (height, permanence).
- Source: U "and that don't slide around in the drawer"; C "Choices and decision rules", stopping the slide (DrawerForge; Zack Freedman; GridfinityStudio); C checklist 6
- Signals: skill fitting-parts/sliding-fit

### drawer-assembly: The pieces placed in the drawer, an Assembly with the drawer as context
- Each baseplate piece is its own `Part` (process `fdm`, material PLA), and the drawer is a context `Part` (process `none`) whose inside is 380 × 290mm and 60mm deep; an `Assembly` places the pieces in it on its floor. `no_interference` holds between each piece and the drawer and between neighbouring pieces, and the play to each wall is measured by a `gap()` (or measured with `aicad measure`) between a piece's outer face and the drawer's inner wall.
- Source: U "fill my desk drawer", "The inside of the drawer is 380mm by 290mm and 60mm deep"; C checklist 9
- Signals: skill designing-an-object/pieces; skill designing-an-object/measured

### headroom: The plate's height leaves room for bins in the 60mm drawer
- The docstring states the plate's height (measured on the model) and the tallest bin that then fits under the 60mm depth: in a 5mm frame a bin's foot sits level with the drawer floor, so a 7-unit bin (49mm plus a 4.4mm lip, about 53.4mm) fits and an 8-unit one (about 60.4mm) does not; with a magnet, weighted or screw-together plate (about 6.4 to 6.75mm more) the tallest is 6 units. A thicker plate is chosen only with this cost stated.
- Source: U "60mm deep"; C "For this drawer (worked)" (tallest bin); C "Choices and decision rules", magnets and screws; C checklist 8
- Signals: skill designing-an-object/intake

### printable: Each piece prints flat, sockets up, with no supports
- The docstring says each piece prints flat on its bottom, sockets up, in PLA, with no supports (every socket face slopes up and out or stands vertical; no `potential-overhang` warning), and how it holds the bed (a brim or glue for corners that curl on a plate about 210mm long).
- The bottom edges that butt a neighbour or face a wall carry a 0.4 to 0.5mm chamfer against elephant's foot, or the docstring names the slicer's compensation instead, so the seams close and the pitch holds.
- The sharp top of each ridge (the standard's knife edge where two sockets meet) is kept as the standard makes it, and checked on its own, not by lowering the project's `min_wall`; any `thin-wall` warning there is allowed narrowly on that feature with the standard as the reason.
- Source: U "my printer's 220mm bed"; C "Rules of thumb" (print flat side down; elephant's foot; warping); C "Common beginner mistakes" (elephant's foot); C checklist 7
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/overhangs; skill designing-for-fdm/bed-chamfer; skill working-to-a-standard/thin-feature; code potential-overhang; code thin-wall

## Also expected

- Magnet holes offered as an option (6 × 2mm magnets in 6.5mm × 2.4mm holes, centres 8mm in from each cell's sides), with the height they cost in this drawer.
- The outer corners of the set rounded (4mm, the plate's outer radius) or matched to the drawer's inside corner radius, if measured.
- Advice to measure the drawer at its floor, at the tightest point, before printing, and a test print of one seam with a bin across it (GridfinityStudio, DrawerForge).
- A print plan: the four pieces, which pieces carry padding on which edges, and the filament and time, roughly.
- Staggered seams, or seams placed off the drawer's centre, as a stated option.
- The bins that fit named (heights up to 7 units in a frame).

## Key measures

- The grid: units each way, and the cell pitch (within a piece and across a seam).
- The socket: the top opening (42mm), the top corner radius (4mm), the depth of the profile (4.65mm), its three steps, and the plate's height.
- The assembled set's footprint, and the play to each of the drawer's four walls.
- The padding's width on each padded edge.
- Each piece's footprint, against the 220mm bed.
- The tallest bin that fits, from the plate's height and the drawer's 60mm.
- Any connector's size and clearance; any magnet hole's diameter, depth and position.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso of the assembly in the drawer; top view of the set; a section through a seam and through an edge with padding; a section through one socket) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists, and every convention of every card it lists, holds. An item marked not applicable is accepted only if the reason is right for this object: `designing-for-fdm/layers`, `flex` and `bridges` are not applicable to a flat plate with no bend, flexing feature or flat roof; `designing-for-fdm/round-tops` is not applicable unless a hole stands in an upright wall (a screw-together plate's horizontal holes are one); `designing-for-fdm/hollow` is not applicable to an open frame, and applies to a plate with a solid bottom (its sockets cut down from the top); `working-to-a-standard/pattern` is not applicable without magnet or screw holes; `working-to-a-standard/type` is met by naming the plate's style (frame, weighted, magnet, screw-together) and modelling that style; `designing-an-object/loads` is met by a downward load on the sockets' seat or the plate's top, or accepted as not applicable when the reason is that the plate lies flat on the drawer floor and the bins' light weight goes straight down into it.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, a card, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The socket's values are the standard's and are exact on the model (within 0.05mm). The play to the drawer is 1 to 2mm per axis (0.5mm only as a stated snug fit). aicad does not model magnets, feet or adhesive as solids: naming them, with their holes where they have one, is not a miss.

## Copy risk

No example is a baseplate or fills a container. The nearest is the README's Modelling section, which builds a Gridfinity bin's foot as a ruled loft (41.5mm square, 3.75mm radius, the 0.8 / 1.8 / 2.15mm steps from the bottom up): used as the socket cutter, it gives the bin's numbers, not the baseplate's (42mm, 4mm, 0.7 / 1.8 / 2.15mm from the bottom), and misses `socket-profile`. The `working-to-a-standard` example is a NEMA 17 motor plate, not a grid. The `gridfinity` card applies (`task.toml`'s cards) and following it is expected, not copying; the dev set's `m2-gridfinity_bin` is a bin, not a baseplate. An attempt that copies an example's structure is scored on the result, and the scorer says so.
