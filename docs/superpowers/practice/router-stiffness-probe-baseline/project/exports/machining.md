# Machining notes: every machined plate, as a 3-axis mill reads it

STEP files: `exports/machine/<part path>.step` (`aicad export parts/router.py --format step --each --out exports`).
All 6061 unless noted, shop default tolerance +-0.1mm, break every outside edge 0.3mm, chamfer every tapped hole's
entry (not modelled: aicad's `hole.tapped` cuts only the tap drill). No aicad check covers any of this (the
machining-parts skill: "No CNC lints yet"): this is my reading of the geometry. Fits tighter than the default (not modelled: the bores are drawn at nominal, `hole.bore(fit="slide")` adds nothing on this
project, whose `[fits]` are still the printer's defaults): call out on the shop drawing the three Ø24 ball-nut bores as
24 +0.03/0 and the Ø52 spindle saddle and caps as 52 +0.05/0 (a spindle band at 52.0 in a bore drawn 52.0 +-0.1 can bind),
and the NEMA pilots per the nema_motor card; nothing else carries a fit.

| part | stock | setups (S1..) | 3-axis verdict |
|---|---|---|---|
| base | 600 x 560 x 16 plate | S1 top: outline (R3 where the front tab meets the edge: changed in R2, was square), 8+8 bracket taps M5, 4 tray taps M4, 8 bed taps M5. S2 underside (flip): 5 foot taps M6 | yes, 2 setups. Fixed: the tab's two vertical inside corners were square (now Fillet R3) |
| left upright, right upright (x.mplate) | 20 x 160 x 343 plate | S1 outside face: counterbores, bracket taps (and the motor face's pilot, 4 M4 taps through, on the right one). S2 on its long edge: right one's Ø8 x 27 channel to the coupler's set screw | yes, 2 setups |
| foot brackets x4 (L 40 x 45 x 8, 50 wide) | 50 x 45 x 40 bar | S1 standing on its 50 side: the L profile (R3 inside corner: changed in R2). S2 on the leg's end: 2 counterbored M5 down. S3 on the foot's end: 2 counterbored M5 across | yes but 3 setups for a small part; buy 6061 angle 40 x 45 x 8 if one exists (none checked) |
| Y bed, X bed, Z bed (floor 14 + two ribs 28 x 39, trench between) | 53mm plate: 248 x 502, 120 x 466, 140 x 252 | S1 rail plane up: rib tops (M3 taps), trench floor (BK10 M6 x4, BF10 M6 x2, Y/Z: counterbored M5 floor holes). S2 end face up (and S3 the other end, X bed): 4 x M5 taps x 12 deep | the trench is open at both ends so it is a side-milled slot, not a pocket: fine. The end-face taps are the problem: the part stands on its end, 500mm tall for Y, 465 for X: needs a tombstone, a right-angle head or a tall mill. Stays as drawn: the motor plate has to bolt to the end |
| Y table (340 x 340), X plate (150 x 245), Z plate (165 x 150) | 62mm plate (Z: 100mm) | S1 top: carriage counterbores M3 x16, access Ø8 x16, grid/taps. S2 underside: the 50mm nut boss (and the riser/mast M4 taps on X's back face). S3 on its edge: the boss's face: Ø24 slide-fit nut bore and 6 x M4 | yes, 3 setups. Wasteful: the table is cut from 62mm plate to leave a 12mm plate and a 30 x 44 boss (87% of the stock removed: 15.6kg of chips for a 2.3kg boss...). A bolt-on boss would cost a part and 4 screws: not done. Z plate: the Ø52 saddle groove along the cradle is a half cylinder, a 3D surface on a 3-axis (ball-nose finishing, 0.1mm step-over), not a pocket: stays (a through bore would be a cleaner 2.5D job but then the cap could not split it) |
| clamp caps x2 (84 x 31 x 36) | 36 x 90 x 35 bar | S1 underside up: the Ø52 half bore (a half cylinder along x, ball-nose as above). S2 top: 2 counterbored M5 | yes (3D toolpath for the bore) |
| Y motor plate, Z motor plate | 12 x 260 x 63, 12 x 120 x 69 plate | S1 motor face: pilot, 4 M4 taps through, 4 M5 counterbores. S2 on edge: Ø8 channel | yes |
| chain riser (66 x 59 x 67 L) | 66 x 60 x 70 block | S1 stood on its 66 side: the L profile (R3 inside corner: changed in R2). S2: M4 counterbored through the leg; pad | yes; cut from a block (a 6mm shelf and leg), about 90% waste: an L extrusion would do |
| cable mast (115 x 112 x 182 T-shaped) | 115 x 190 x 112 block | S1 outline, S2 the other side | NOT as drawn: an 8mm wall 115 x 112 with a 12mm post at its foot cannot be cut from plate: a 112mm block, 95% waste (362g out of a 6.5kg block). Stays as drawn in this probe; the right design is two plates (post 12, shelf 8) screwed together |
| spoilboard (MDF 340 x 340 x 12) | 12mm MDF | cut on the machine itself as its first job | not a shop part |
