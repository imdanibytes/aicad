# Build order

68 steps in 4 assemblies, sub-assemblies first. Every step is verified by `states.verify`: its own screws reached with the tool named, a straight way on (a part riding a guide, along it), the parts held by `joint()` alone fitting with it. Not checked: bent paths, flexing parts, what remains held up. A part is fitted with the screws listed; the ids are `bom.csv`'s. Each step goes on with the parts of the steps before it in its section fitted (and no others); a step lists what is fitted only where that is not so.

## y (16 steps)

1. P02 bed (no screw holds it; along -z; at plate at -150mm) — verified
2. C01 rails[1] (its 20 M3 (2.5mm hex key) into bed.taps_b; screws 20 x F03; along -z; at plate at -150mm) — verified
3. C01 rails[0] (its 20 M3 (2.5mm hex key) into bed.taps_a; screws 20 x F03; along -z; at plate at -150mm) — verified
4. B02 carriages[3] (no screw holds it; along +x; at plate at -150mm) — verified
5. B02 carriages[1] (no screw holds it; along +x; at plate at -150mm) — verified
6. B02 carriages[2] (no screw holds it; along +x; at plate at -150mm) — verified
7. B02 carriages[0] (no screw holds it; along +x; at plate at -150mm) — verified
8. P04 plate (its 16 M3 (2.5mm hex key) into carriages[0].taps, carriages[1].taps, carriages[2].taps, carriages[3].taps; screws 16 x F04; along -z; at plate at -150mm) — verified
9. P05 spoil (its 4 M5 (4mm hex key) into plate.fix; screws 4 x F01; along -z; at plate at -150mm) — verified
    - note: the spoilboard is cut on the machine as its first job: drill its four countersunk holes by hand first, fit it, then surface it
10. P03 mplate (its 4 M5 (4mm hex key) into bed.end_taps; screws 4 x F11; along -x; at plate at -150mm) — verified
11. B07 motor (its 4 M4 (3mm hex key) into mplate.motor_taps; screws 4 x F07; along -x; at plate at -150mm) — verified
    - note: turn the motor on its square of screws (180deg about its shaft) to put its lead toward its junction
12. B06 coupler (no screw holds it; along +x; at plate at -150mm) — verified
13. B03 bk (its 4 M6 (5mm hex key) into bed.bk_taps; screws 4 x F13; along -z; at plate at -150mm) — verified
14. C02 screw (no screw holds it; along +x; at plate at -150mm) — verified
15. B05 nut (its 6 M4 (3mm hex key) into plate.flange_taps; screws 6 x F08; along +x; at plate at -150mm) — verified
16. B04 bf (its 2 M6 (5mm hex key) into bed.bf_taps; screws 2 x F13; along +x; at plate at -150mm; its screws driven at plate at 0mm) — verified

## x.z (18 steps)

17. P09 bed (no screw holds it; along -z; at plate at -40mm) — verified
18. C05 rails[1] (its 10 M3 (2.5mm hex key) into bed.taps_b; screws 10 x F03; along -z; at plate at -40mm) — verified
19. C05 rails[0] (its 10 M3 (2.5mm hex key) into bed.taps_a; screws 10 x F03; along -z; at plate at -40mm) — verified
20. B02 carriages[3] (no screw holds it; along -x; at plate at -40mm) — verified
21. B02 carriages[2] (no screw holds it; along +x; at plate at -40mm) — verified
22. B02 carriages[1] (no screw holds it; along -x; at plate at -40mm) — verified
23. B02 carriages[0] (no screw holds it; along +x; at plate at -40mm) — verified
24. P11 plate (its 16 M3 (2.5mm hex key) into carriages[0].taps, carriages[1].taps, carriages[2].taps, carriages[3].taps; screws 16 x F04; along -z; at plate at -40mm) — verified
25. B03 bk (its 4 M6 (5mm hex key) into bed.bk_taps; screws 4 x F13; along -z; at plate at -40mm) — verified
26. C06 screw (no screw holds it; along +x; at plate at -40mm) — verified
27. B05 nut (its 6 M4 (3mm hex key) into plate.flange_taps; screws 6 x F08; along +x; at plate at -40mm) — verified
28. B04 bf (its 2 M6 (5mm hex key) into bed.bf_taps; screws 2 x F13; along +x; at plate at -40mm; its screws driven at plate at 0mm) — verified
29. B06 coupler (no screw holds it; along -x; at plate at -40mm) — verified
30. B08 spindle (no screw holds it; along -z; at plate at -40mm; with cutter) — verified
31. P12 cap_b (its 2 M5 (4mm hex key) into plate.cap_taps_b; screws 2 x F12; along -z; at plate at -40mm) — verified
32. P12 cap_a (its 2 M5 (4mm hex key) into plate.cap_taps_a; screws 2 x F12; along -z; at plate at -40mm) — verified
33. P10 mplate (its 4 M5 (4mm hex key) into bed.end_taps; screws 4 x F11; along -x; at plate at -40mm) — verified
34. B07 motor (its 4 M4 (3mm hex key) into mplate.motor_taps; screws 4 x F07; along -x; at plate at -40mm) — verified
    - note: turn the motor on its square of screws (180deg about its shaft) to put its lead toward its junction

## x (19 steps)

35. P06 bed (no screw holds it; along -z; at z.plate at -40mm; with beam_clip) — verified
36. C03 rails[1] (its 18 M3 (2.5mm hex key) into bed.taps_b; screws 18 x F03; along -z; at z.plate at -40mm) — verified
37. C03 rails[0] (its 18 M3 (2.5mm hex key) into bed.taps_a; screws 18 x F03; along -z; at z.plate at -40mm) — verified
38. B02 carriages[2] (no screw holds it; along -x; at z.plate at -40mm) — verified
39. B02 carriages[0] (no screw holds it; along -x; at z.plate at -40mm) — verified
40. B02 carriages[3] (no screw holds it; along -x; at z.plate at -40mm) — verified
41. B02 carriages[1] (no screw holds it; along -x; at z.plate at -40mm) — verified
42. P08 plate (its 16 M3 (2.5mm hex key) into carriages[0].taps, carriages[1].taps, carriages[2].taps, carriages[3].taps; screws 16 x F04; along -z; at z.plate at -40mm) — verified
43. z (its 4 M5 (4mm hex key) into plate.z_taps; screws 4 x F10; along -z; at z.plate at -40mm; its screws driven at z.plate at -40mm and z.plate at 40mm) — verified
44. P07 mplate (its 4 M5 (4mm hex key) into bed.end_taps; screws 4 x F11; along -x; at z.plate at -40mm) — verified
45. B07 motor (its 4 M4 (3mm hex key) into mplate.motor_taps; screws 4 x F07; along -x; at z.plate at -40mm) — verified
    - note: turn the motor on its square of screws (-90deg about its shaft) to put its lead toward its junction
46. P14 mast (its 2 M4 (3mm hex key) into plate.mast_taps; screws 2 x F08; along +z; at z.plate at -40mm; with sp_clip) — verified
47. B06 coupler (no screw holds it; along +x; at z.plate at -40mm) — verified
48. B03 bk (its 4 M6 (5mm hex key) into bed.bk_taps; screws 4 x F13; along -z; at plate at -150mm) — verified
49. C04 screw (no screw holds it; along +x; at z.plate at -40mm) — verified
50. B05 nut (its 6 M4 (3mm hex key) into plate.flange_taps; screws 6 x F08; along +x; at z.plate at -40mm) — verified
51. B04 bf (its 2 M6 (5mm hex key) into bed.bf_taps; screws 2 x F13; along +x; at z.plate at -40mm) — verified
52. P13 riser (its 2 M4 (3mm hex key) into plate.riser_taps; screws 2 x F07; along +z; at z.plate at -40mm) — verified
53. C07 chain (no screw holds it; along +z; at z.plate at -40mm) — verified

## router (15 steps)

54. B01 feet[2] (no screw holds it; along -z; at y.plate at -150mm) — verified
55. B01 feet[1] (no screw holds it; along -z; at y.plate at -150mm) — verified
56. B01 feet[0] (no screw holds it; along -z; at y.plate at -150mm) — verified
57. B01 feet[4] (no screw holds it; along -z; at y.plate at -150mm) — verified
58. B01 feet[3] (no screw holds it; along -z; at y.plate at -150mm) — verified
59. P01 base (no screw holds it; along -z; at y.plate at -150mm; with foot, x_cable_c1, x_corner, x_drop, x_left, y_back) — verified
60. y (its 8 M5 (4mm hex key) into base.y_taps; screws 8 x F10; along -z; at y.plate at -150mm; its screws driven at y.plate at -150mm and y.plate at 150mm) — verified
61. x (no screw holds it; along -z; at y.plate at -150mm) — verified
62. P16 brackets_r[0] (its 4 M5 (4mm hex key) into base.bracket_taps_r0, x.mplate.bracket_taps_a; screws 2 x F09, 2 x F10; along -z; at y.plate at -150mm) — verified
63. P16 brackets_r[1] (its 4 M5 (4mm hex key) into base.bracket_taps_r1, x.mplate.bracket_taps_b; screws 2 x F09, 2 x F10; along -z; at y.plate at -150mm) — verified
64. P15 left (its 4 M5 (4mm hex key) into x.bed.left_taps; screws 4 x F11; along +x; at y.plate at -150mm; with drop) — verified
65. P16 brackets_l[0] (its 4 M5 (4mm hex key) into base.bracket_taps_l0, left.bracket_taps_a; screws 2 x F09, 2 x F10; along -z; at y.plate at -150mm) — verified
66. P16 brackets_l[1] (its 4 M5 (4mm hex key) into base.bracket_taps_l1, left.bracket_taps_b; screws 2 x F09, 2 x F10; along -z; at y.plate at -150mm) — verified
67. P17 tray (its 4 M4 (3mm hex key) into base.tray_taps; screws 4 x F06; along -z; at y.plate at -150mm) — verified
    - note: seat the heat-set inserts in the tray before it goes on
68. B11 board (its 4 M3 (2.5mm hex key) into tray.inserts; screws 4 x F02; along -z; at y.plate at -150mm) — verified
    - then fitted last (cables, belts): sp_cable, x_cable, x_lead, y_cable, y_lead, z_cable, z_lead
