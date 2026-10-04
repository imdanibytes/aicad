# Numbers

This skill has few numbers of its own: each object's skill has its own
`numbers.md`, and a review holds the design to those. Every value here is a
rule of thumb (typical), not a standard. A row taken from another skill
names that skill's `resources/numbers.md` and its row, where the source is
given.

| rule | value | source |
|---|---|---|
| views for any object | 2 (iso and front), typical | this skill's own practice |
| sections per joint or opening | 1 through each that matters, square to its joint line or along its axis, typical | this skill's own practice |
| a printed size against the user's | within about 0.2 to 0.5mm, typical (a 0.4mm nozzle) | common printing practice (typical); a printed hole comes out about 0.2mm under: designing-for-fdm's numbers, "a printed hole" |
| a sliding fit in print (a lid's lip, a divider in a groove) | 0.2 to 0.5mm a side, typical | fitting-parts' numbers: "lid lip to wall" (0.2 to 0.3mm) and "board to inner wall" (0.5mm) |
| a check should fail when its param moves past the limit it guards | by at least the check's own margin (a 0.2mm-minimum gap at 0.3mm: break it at 0.1mm), typical | this skill's own practice |
| a check that passes with its param moved 10% either way | guards nothing near that value; rewrite it or justify its margin, typical | this skill's own practice |
| wall round a screw, an insert or a clamp load in print | 2mm, typical | designing-for-fdm's numbers: "a wall a screw, insert or clamp load goes through" |
| wall elsewhere in print | the project's min_wall, 1.2mm at a 0.4mm nozzle, typical | designing-for-fdm's numbers: "minimum wall" |
| a fastener's thread | about 1.5 to 2 times its diameter in aluminium, 1 to 1.5 times in steel, typical; more in plastic, typical | machining-parts' numbers: "thread engagement"; plastic, common practice (typical) |
| a removable part's grip (a finger notch, a tab) | about 15 to 25mm across for a fingertip, typical | this skill's own practice |
