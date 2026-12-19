| fixture | where | truth | wrong or missing readings |
|---|---|---|---|
| F01_rect_sharp | floor 9 | w 16 w_ins 16 r 0 | all correct |
| F01_rect_sharp | body | wall 9 | all correct |
| F01_rect_sharp | body | undercut False | all correct |
| F02_rect_fillet4 | floor 9 | w 16 w_ins 16 r 4 | all correct |
| F02_rect_fillet4 | body | wall 9 | all correct |
| F02_rect_fillet4 | body | undercut False | all correct |
| F03_rect_fillet1_deep | floor 5 | w 16 w_ins 16 r 1 | all correct |
| F03_rect_fillet1_deep | body | wall 5 | all correct |
| F03_rect_fillet1_deep | body | undercut False | all correct |
| F04_slot | floor 10 | w 8 w_ins 8 r 4 | all correct |
| F04_slot | body | wall 10 | all correct |
| F04_slot | body | undercut False | all correct |
| F05_open_slot | floor 10 | w 8 w_ins None r None | all correct |
| F05_open_slot | body | wall 10 | all correct |
| F05_open_slot | body | undercut False | all correct |
| F06_stepped | floor 12 | w 24 w_ins 24 r 3 | w_ins_a1_arc=10.900; w_ins_a1_int=10.920; w_ins_a1u_arc=10.900; w_ins_a1u_int=10.920 |
| F06_stepped | floor 7 | w 10 w_ins 10 r 2 | all correct |
| F06_stepped | body | wall 7 | all correct |
| F06_stepped | body | undercut False | all correct |
| F07_island_rect | floor 9 | w 10 w_ins 13.016 r 0 | w_ins_a1_int=REFUSED; w_ins_a1u_int=REFUSED; w_ins_a2_arc=30.000; w_ins_a2_int=30.000; w_ins_a3_int=REFUSED; w_ins_a3l_int=REFUSED; w_ins_a3r_int=0.002 |
| F07_island_rect | body | wall 5 | all correct |
| F07_island_rect | body | undercut False | all correct |
| F08_annulus | floor 9 | w 10 w_ins 10 r 20 | w_ins_a1_arc=REFUSED; w_ins_a1_int=REFUSED; w_ins_a1u_arc=REFUSED; w_ins_a1u_int=REFUSED; w_ins_a2_arc=REFUSED; w_ins_a2_int=REFUSED; w_ins_a3_arc=REFUSED; w_ins_a3_int=REFUSED; w_ins_a3l_arc=REFUSED; w_ins_a3l_int=REFUSED; w_ins_a3r_arc=0.002; w_ins_a3r_int=0.002 |
| F08_annulus | body | wall 5 | wall_i=9.000 |
| F08_annulus | body | undercut False | all correct |
| F09_island_offcentre | floor 9 | w 7 w_ins 24.077 r 0 | w_ins_a1_int=REFUSED; w_ins_a1u_int=REFUSED; w_ins_a2_arc=30.000; w_ins_a2_int=30.000; w_ins_a3_int=REFUSED; w_ins_a3l_int=6.980; w_ins_a3r_int=14.000 |
| F09_island_offcentre | body | wall 5 | all correct |
| F09_island_offcentre | body | undercut False | all correct |
| F10_L_union | floor 10 | w 8 w_ins 20 r 0 | w_ins_a1_arc=16.223; w_ins_a1_int=16.000 |
| F10_L_union | body | wall 5 | all correct |
| F10_L_union | body | undercut False | all correct |
| F11_cross | floor 10 | w 8 w_ins 11.314 r 0 | w_ins_a1_arc=8.000; w_ins_a1_int=8.000; w_ins_a1u_int=8.000; w_ins_a2_int=8.000; w_ins_a3_int=8.000; w_ins_a3l_int=8.000; w_ins_a3r_int=8.000 |
| F11_cross | body | wall 6 | all correct |
| F11_cross | body | undercut False | all correct |
| F12_misaligned | floor 10 | w 15 w_ins 16 r 0 | w_d=16.000 |
| F12_misaligned | body | wall 10 | all correct |
| F12_misaligned | body | undercut False | all correct |
| F13_window | floor 7.5 | w 16 w_ins 16 r 3 | all correct |
| F13_window | body | wall 12 | all correct |
| F13_window | body | undercut False | all correct |
| F14_thin_between | floor 7 | w 20 w_ins 20 r 0 | all correct |
| F14_thin_between | floor 7 | w 20 w_ins 20 r 0 | all correct |
| F14_thin_between | body | wall 0.6 | all correct |
| F14_thin_between | body | undercut False | all correct |
| F15_thin_outside | floor 7 | w 20 w_ins 20 r 0 | all correct |
| F15_thin_outside | body | wall 0.7 | all correct |
| F15_thin_outside | body | undercut False | all correct |
| F16_thin_floor | floor 0.5 | w 16 w_ins 16 r 0 | all correct |
| F16_thin_floor | body | wall 0.5 | all correct |
| F16_thin_floor | body | undercut False | all correct |
| F17_curved_thin | floor 4 | w 30.4 w_ins 30.4 r 15.2 | w_ins_a1_arc=REFUSED; w_ins_a1_int=REFUSED; w_ins_a1u_arc=REFUSED; w_ins_a1u_int=REFUSED; w_ins_a2_arc=REFUSED; w_ins_a2_int=REFUSED; w_ins_a3_arc=REFUSED; w_ins_a3_int=REFUSED |
| F17_curved_thin | body | wall 0.8 | wall_i=4.000 |
| F17_curved_thin | body | undercut False | all correct |
| F18_tslot_blind | floor 9 | w None w_ins None r None | all correct |
| F18_tslot_blind | body | wall 5 | all correct |
| F18_tslot_blind | body | undercut True | all correct |
| F19_tslot_through | floor 9 | w None w_ins None r None | all correct |
| F19_tslot_through | body | wall 5 | all correct |
| F19_tslot_through | body | undercut False | all correct |
| F20_dovetail | floor 9 | w None w_ins None r None | all correct |
| F20_dovetail | body | undercut True | all correct |
| F21_counterbore | body | undercut False | all correct |
| F22_side_pocket | floor 25 | w 8 w_ins 8 r 0 | all correct |
| F22_side_pocket | body | wall 3.5 | all correct |
| F22_side_pocket | body | undercut False | all correct |
| F23_floor_fillet | floor 9 | w 16 w_ins 16 r 0 | w_ins_a1_arc=12.000; w_ins_a1_int=12.000; w_ins_a1u_arc=12.000; w_ins_a1u_int=12.000; w_ins_a2_arc=12.000; w_ins_a2_int=12.000 |
| F23_floor_fillet | body | wall 9 | all correct |
| F23_floor_fillet | body | undercut False | all correct |
| F24_dogbone | floor 9 | w 6 w_ins 16 r 3 | w_ins_a1_int=REFUSED; w_ins_a3_int=REFUSED; w_ins_a3l_int=5.073; w_ins_a3r_int=5.073 |
| F24_dogbone | body | wall 9 | wall_c=8.651 |
| F24_dogbone | body | undercut False | all correct |
| F25_mixed_corners | floor 9 | w 16 w_ins 16 r 0 | all correct |
| F25_mixed_corners | body | wall 9 | all correct |
| F25_mixed_corners | body | undercut False | all correct |
| F26_narrow_deep | floor 5 | w 4 w_ins 4 r 0 | all correct |
| F26_narrow_deep | body | wall 5 | all correct |
| F26_narrow_deep | body | undercut False | all correct |
| F27_round | floor 7 | w 20 w_ins 20 r 10 | w_ins_a1_arc=REFUSED; w_ins_a1_int=REFUSED; w_ins_a1u_arc=REFUSED; w_ins_a1u_int=REFUSED; w_ins_a2_arc=REFUSED; w_ins_a2_int=REFUSED; w_ins_a3_arc=REFUSED; w_ins_a3_int=REFUSED |
| F27_round | body | wall 7 | all correct |
| F27_round | body | undercut False | all correct |
| F28_island_rounded | floor 9 | w 10 w_ins 13.668 r 5 | w_ins_a2_arc=30.000; w_ins_a2_int=30.000 |
| F28_island_rounded | body | wall 5 | all correct |
| F28_island_rounded | body | undercut False | all correct |
| F29_bottom_pocket | floor -4 | w 10 w_ins 10 r 0 | all correct |
| F29_bottom_pocket | body | wall 11 | all correct |
| F29_bottom_pocket | body | undercut False | all correct |

| method | correct | wrong | none | refused | mean time (ms) |
|---|---|---|---|---|---|
| w_b | 27 | 0 | 0 | 0 | 139.2 |
| w_c2 | 27 | 0 | 0 | 0 | 10.2 |
| w_d | 26 | 1 | 0 | 0 | 4.0 |
| w_ins_a1_arc | 18 | 4 | 0 | 3 | 4.7 |
| w_ins_a1_int | 15 | 4 | 0 | 6 | 3.6 |
| w_ins_a1u_arc | 20 | 2 | 0 | 3 | 3.9 |
| w_ins_a1u_int | 17 | 3 | 0 | 5 | 2.9 |
| w_ins_a2_arc | 18 | 4 | 0 | 3 | 2.4 |
| w_ins_a2_int | 17 | 5 | 0 | 3 | 2.1 |
| w_ins_a3_arc | 23 | 0 | 0 | 3 | 2.5 |
| w_ins_a3_int | 19 | 1 | 0 | 6 | 1.9 |
| w_ins_a3l_arc | 25 | 0 | 0 | 1 | 2.5 |
| w_ins_a3l_int | 21 | 3 | 0 | 2 | 2.1 |
| w_ins_a3r_arc | 25 | 1 | 0 | 0 | 2.8 |
| w_ins_a3r_int | 21 | 5 | 0 | 0 | 2.5 |
| w_ins_c1 | 26 | 0 | 0 | 0 | 49.4 |
| r_d1 | 26 | 0 | 0 | 0 | 19.0 |
| r_d2 | 26 | 0 | 0 | 0 | 0.7 |
| r_c | 26 | 0 | 0 | 0 | 0.1 |
| wall_i | 25 | 2 | 0 | 0 | 0.7 |
| wall_b | 27 | 0 | 0 | 0 | 18.8 |
| wall_c | 26 | 1 | 0 | 0 | 1099.5 |
| wall_r | 27 | 0 | 0 | 0 | 8.5 |
| undercut_r | 29 | 0 | 0 | 0 | 4.5 |
| undercut_p | 29 | 0 | 0 | 0 | 18.5 |

extra pockets found (not in the truth): 0

