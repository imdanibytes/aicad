# Build order, desktop CNC router (aicad master 07c99c77, router copy)

Written by the probe (a person), not by aicad: aicad has no build-order or assembly-sequence output. Each step says what goes on and
which screws are driven (size x length from aicad's `screw_fits`; hex key sizes from aicad's `reach`). Provenance tags:

- **[reach]** aicad's `reach` check passed for exactly this screw group, in the state the step describes (checks run with
  `aicad build parts/router.py --only reach`; 54 checks, all pass). Quoted tool is what `reach` chose.
- **[reach, state]** the same, but aicad verified it in a stated build state (parts taken off first: `without=`), which this order follows.
- **[probe]** my ordering or reasoning. aicad checks nothing here. Reachability is monotone (a screw reachable in the finished machine
  stays reachable with fewer parts fitted), which is why the "bolt the bare bed down first" steps are safe, but that is my argument, not a check.
- **[open]** nothing in the model covers it (see stuck points in the report).

Part ids M## and B## are the rows of `bom.csv`. Screws F## likewise. Tools: M3 2.5 mm hex, M4 3 mm hex (tray's M4: 3 mm ball-end),
M5 4 mm hex, M6 5 mm hex.

## 0. Before assembly (bench)
1. Receive the shop parts M01..M16d (STEP files in `step/`), print M17 `stl/router.tray.stl` (standing on its plate, posts up, PETG).
   Skim each bed's rail face (Y, X, Z beds: flat to 0.025 mm per 200 mm, aicad `rail-datum` info). [probe, from aicad's info]
2. Press/heat-set the four M3_HEATSET (B22) into the tray's posts. [open: aicad models the holes (4 mm x 5.7) but no insert tool or method]
3. Cut the rails to 500, 450, 240 mm and the three ball screws to 428, 410, 198 mm with their ends machined (see `cutlist.md`). Cut the
   cables (see `cutlist.md`). [probe; end machining numbers from aicad's spec objects]

## 1. Base and Y
4. Screw the five feet (B15, M6 studs) into the base underside taps M01 (hand-tight; base upside down on the bench). [open: no `reach` for
   feet; aicad's desk rule only says feet are fitted before the machine stands]. Stand the base on its feet.
5. Bolt the bare Y bed M02 onto the base: 8 x M5x16 (F08) through the counterbores in the bed floor, 4 mm key. [reach: y.bed.mount_taps, 8 screws,
   found with the table at -150 or +150; bare bed has nothing in the way, so [probe] holds a fortiori]
6. Build the Y stage on that bed with the stage recipe, steps 7 to 13 (the same recipe serves X and Z):

## Stage recipe (Y here; X and Z the same with their own parts)
7. Slide two carriages B04 onto each rail B01 from the rail's end (on X the rails end 4.7 mm and 10 mm short of the uprights, so the carriages go on before
   either upright). Lay the rails on the bed's rib tops and drive the rail screws M3x10 (F01, 2.5 mm key; 20 per Y rail, 18 per X rail, 10 per Z rail), sliding the carriages
   along to uncover each hole. [reach: rails[i].holes, each hole reachable in at least one of three plate positions with the plate fitted;
   the order here (rails screwed before the plate) is [probe]]
8. Lower the moving plate (M04 / M08 / M11) onto the four carriages and drive 16 x M3x12 (F02, 2.5 mm key) from above through the plate
   counterbores. The plate must carry nothing yet. [reach, state: cscrews0..3 "without spoil" (Y), "without z" (X, Z at either end), "without cap_a,
   cap_b, spindle" (Z)]. Only 3.2 mm of thread engages in the carriage: tighten carefully.
9. Put the ball nut (comes on the screw B05..B07) into the plate boss's bore (O24 slide fit) from the -x face; drive its six flange screws M4x20
   (F06, 3 mm ball-end key, along the screw axis from the BF10 side). [reach: nut.holes at the plate positions; order relative to the screw is [probe]]
10. Bolt the BK10 (B08) to the bed floor with 4 x M6x40 (F12, 5 mm key), snug. Thread the ball screw through the nut and into the BK10 (fixed end,
    its lock nut tightened [open: the lock nut M10x1 is not in the BOM or the model]); slide the BF10 (B09) over the free end and bolt with 2 x M6x40
    (F12, 5 mm key). [reach: bk.holes, bf.holes, found with the plate at the stroke positions; the insertion path of the screw through nut,
    BF10, BK10 is [open]: nothing in aicad sweeps it]
11. Bolt the motor plate (M03 / M07 right upright / M10) to the bed end with 4 x M5x20 (F09, 4 mm key). [reach: mplate.bed_screws]
12. Fit the slit coupler B10 on the screw tip, the motor B11 on the plate with 4 x M4x16 (F05, 3 mm key) (X's motor leaves its lead toward the front,
    Y's and Z's toward -x: turn the motor on its square of screws to suit). Tighten both coupler clamp screws (F13, 2.5 mm key; the motor-side
    one through the O8 channel in the plate's top). [reach: motor.screw_holes; coupler.set_a/set_b at the plate positions]
13. Check the rails and run the plate by hand end to end.

## 2. Gantry (X) built on the bench, then fitted
14. Do the stage recipe (7-13) for X on its bed M06: 450 mm rails, with the right upright M07 as the motor plate. Leave the Z stage and the riser/mast off.
    [reach, state: X carriage screws in before Z]
15. Bolt the left upright M15 to the bed's -x end: 4 x M5x20 (F09, 4 mm key). [reach: left.bed_screws]
16. Fit the four foot brackets M16a..d to the uprights: 2 x M5x16 (F08, 4 mm key) across each (brackets_l[0..1], brackets_r[0..1]). [reach: bracket.across]
17. Lower the gantry onto the base so the brackets sit on the base top; drive 2 x M5x12 (F07, 4 mm key) down through each bracket foot. [reach: bracket.down]
    Both engage only 9.2 mm (aicad warning, allowed in the design).
18. Wire note: the gantry stands over the Y stage; check the Y table clears it by hand at both ends of travel (aicad `turns` passed: cutter into spoilboard 1 mm, closest 1.8 mm).

## 3. Z stage and spindle
19. Bolt the bare Z bed M09 to the X plate's back face (it stands on X's moving plate): 4 x M5x16 (F08, 4 mm key). X's own carriage screws are already in (step 14).
    [reach: z.bed.mount_taps, found with Z at -40 or +40]
20. Do the stage recipe for Z on that bed: 240 mm rails, 198 mm screw, Z motor plate M10. [reach, state: Z carriage screws "without cap_a, cap_b, spindle"]
21. Lift the spindle B12 (with the cutter B13 in its ERM11 collet) into the cradle of the Z plate M11, from +z; fit the two caps M12a, M12b with
    4 x M5x40 (F11, 4 mm key, 14.2 mm engaged). [reach: cap_a.screws, cap_b.screws; verified order spindle after the carriage screws]
22. Fit the chain riser M13 (2 x M4x16 F05, 3 mm key) and cable mast M14 (2 x M4x20 F06, 3 mm key) on the X plate's back face. [reach: riser.screws, mast.screws]
23. Z counterbalance: fit the 35 N gas strut B17. [open: the design places no strut and no mounting points; Z is held only by this strut]
24. Fit the igus chain B14 and its two brackets (on the riser's shelf and on the beam). [open: bought, not modelled; the brackets' screws are not in the model]

## 4. Table, tray, cables
25. Fit the spoilboard M05 on the table with 4 x M5x20 countersunk (F10, 4 mm key, 8.2 mm engaged). [reach: spoil.fix; after Y's carriage screws]
    Drill the board's holes (aicad's note: it is cut on the machine itself as its first job, but its 4 countersunk fixing holes are needed before that. [open])
26. Fit the controller tray M17 on the base with 4 x M4x10 (F04, 3 mm ball-end key, up to 25 deg tilt), then the board B16 with 4 x M3x8 (F03, 2.5 mm key) into the inserts.
    [reach: tray.screws, board.mounting_holes]
27. Cable clips: 8 x HT_MB4A (B18) on M3 taps (F14: x.sp_clip on the mast, x.beam_clip on the beam, drop on the left upright, foot, x_drop, x_corner, x_left, x_cable_c1 on the base),
    1 x HT_MB3A (B19) stuck to the base at the back edge. [open: aicad does not `reach`-check these screws; cables_ok checks tap depth (2.d) and the clip fit]
28. Cables (cut lengths in `cutlist.md`): junctions (JST_XH housings) at the three motor leads, then the four cut cables, through the chain, into the clips, to the board's
    screw terminals with ferrules; tie with HT_T50R / HT_T18R. [cables_ok passed all 14 rules per cable; the cables go in after all screws (aicad leaves them out of `reach`)]
29. Power-on checks and a dry run of the three axes through their travel (300 x 300 x 80) before the first cut.
