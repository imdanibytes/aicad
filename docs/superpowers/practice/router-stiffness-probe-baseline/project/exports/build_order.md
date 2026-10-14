# Build order

Rule used: every screw is reachable in the finished machine (the 318 checks' 30 `reach` checks, at the slide ends they name),
so the order only has to keep parts OFF the screws that three of them cover. Checked with `reach(..., without=[...])` in
`scratch/reach1.py` and `scratch/reach2.py`: the table's 16 carriage M3 are blocked by the spoilboard (pass without it); the
X plate's 16 carriage M3 are blocked by the whole Z stack (pass with the Z bed, rails, carriages, plate, screw, nut, supports,
motor, spindle, cutter and caps off); the Z plate's 16 carriage M3 are blocked by the two clamp caps (pass with them off, the
spindle on).

1. Bench: 5 Newport feet's M6 studs into the base's underside taps (nothing reaches them once the machine stands on a desk).
2. Y bed onto the base: 8 M5x12 through the trench floor's counterbores (nothing in the trench yet: they sit under the BK10,
   BF10, screw, nut and table).
3. Y rails (M3 along each rib), 4 carriages on them, the table onto the carriages: 16 M3 down through its counterbores, SPOILBOARD OFF.
4. Y screw: nut into the table's boss bore, its 6 M4 from the BF10 side with a ball key; BK10 (4 M6) and BF10 (2 M6) from above onto the trench floor; screw through them; motor plate onto the bed's end (4 M5 from the motor side), motor (4 M4), coupler (clamp screws: Ø8 channel in the plate's top for the motor-side one).
5. Left upright and right upright (the X motor plate) onto the base: each foot bracket's 2 M5 across into the upright, then its 2 M5 down into the base.
6. X beam between the uprights: 4 M5 through each upright's outside face into its end (left first; the right one carries the motor, fit it after).
7. X rails and carriages on the beam, X plate onto the carriages (16 M3 from its top), BEFORE the Z stack.
8. X screw, nut (6 M4), BK10/BF10, motor plate = right upright, coupler, motor (as 4).
9. Z stack built on the bench: Z rails, carriages, Z plate (16 M3 from its top: caps OFF), Z screw, nut, supports, motor, coupler; then the Z bed onto the X plate (4 M5x12: the Z plate run to an end of its travel, as `reach` checks it); spindle into the cradle's groove, then the two caps (4 M5), cutter in the collet.
10. Chain riser (2 M4) and cable mast (2 M4) on the X plate's back face; drag chain; controller tray (4 M4) and board (4 M3) on the base.
11. Cables last (reach leaves them out of the tool's way): each stock lead to its junction, the chainflex cables through the chain, W2's clips (M3 6mm into tapped M3) and ties.
12. Spoilboard on last (4 M5 countersunk in its margin, the 36 M6 holes over the table's grid); its first job is to be skimmed flat by the machine itself.
