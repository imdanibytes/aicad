# Hole tables, machined parts

Positions are each hole's mouth in its part's shop frame, in mm; ISO 2768-m unless noted. `face` is the shop-frame normal the hole is drilled from and the setup that reaches it. Tapped holes give their thread and drill depths apart.

## P01 base (30 holes)

P01 base: positions are each hole's mouth in the part's shop frame (fab/parts/P01-base.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | y_taps[4] | +Z (setup 1) | 235 | 69 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A2 | y_taps[0] | +Z (setup 1) | 235 | 164 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A3 | y_taps[1] | +Z (setup 1) | 235 | 404 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A4 | y_taps[5] | +Z (setup 1) | 235 | 499 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A5 | y_taps[6] | +Z (setup 1) | 355 | 69 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A6 | y_taps[2] | +Z (setup 1) | 355 | 164 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A7 | y_taps[3] | +Z (setup 1) | 355 | 404 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| A8 | y_taps[7] | +Z (setup 1) | 355 | 499 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| B1 | bracket_taps_r0[0] | +Z (setup 1) | 565.7 | 397 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| B2 | bracket_taps_r0[1] | +Z (setup 1) | 565.7 | 421 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| C1 | bracket_taps_r1[0] | +Z (setup 1) | 565.7 | 507 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| C2 | bracket_taps_r1[1] | +Z (setup 1) | 565.7 | 531 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| D1 | bracket_taps_l0[0] | +Z (setup 1) | 19 | 397 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| D2 | bracket_taps_l0[1] | +Z (setup 1) | 19 | 421 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| E1 | bracket_taps_l1[0] | +Z (setup 1) | 19 | 507 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| E2 | bracket_taps_l1[1] | +Z (setup 1) | 19 | 531 | 12 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F09 |
| F1 | tray_taps[0] | +Z (setup 1) | 18 | 129 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F06 |
| F2 | tray_taps[1] | +Z (setup 1) | 18 | 239 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F06 |
| F3 | tray_taps[2] | +Z (setup 1) | 102 | 129 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F06 |
| F4 | tray_taps[3] | +Z (setup 1) | 102 | 239 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F06 |
| G1 | foot_taps[0] | -Z (setup 1) | 25 | 44 | 0 | tapped | M6x1, tap drill Ø5 | thread 10, drill 13 |   |   |
| G2 | foot_taps[2] | -Z (setup 1) | 25 | 534 | 0 | tapped | M6x1, tap drill Ø5 | thread 10, drill 13 |   |   |
| G3 | foot_taps[3] | -Z (setup 1) | 295 | 534 | 0 | tapped | M6x1, tap drill Ø5 | thread 10, drill 13 |   |   |
| G4 | foot_taps[1] | -Z (setup 1) | 561 | 44 | 0 | tapped | M6x1, tap drill Ø5 | thread 10, drill 13 |   |   |
| G5 | foot_taps[4] | -Z (setup 1) | 561 | 537 | 0 | tapped | M6x1, tap drill Ø5 | thread 10, drill 13 |   |   |
| H1 | foot mount | +Z (setup 1) | 75 | 424 | 12 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |
| I1 | x_drop mount | +Z (setup 1) | 536.2 | 304 | 12 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |
| J1 | x_corner mount | +Z (setup 1) | 536.2 | 73 | 12 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |
| K1 | x_left mount | +Z (setup 1) | 115 | 28 | 12 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |
| L1 | x_cable_c1 mount | +Z (setup 1) | 341.2 | 17 | 12 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |

## P02 y.bed (58 holes)

P02 y.bed: positions are each hole's mouth in the part's shop frame (fab/parts/P02-y.bed.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | taps_a[0] | +Z (setup 1) | 12.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A2 | taps_a[1] | +Z (setup 1) | 37.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A3 | taps_a[2] | +Z (setup 1) | 62.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A4 | taps_a[3] | +Z (setup 1) | 87.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A5 | taps_a[4] | +Z (setup 1) | 112.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A6 | taps_a[5] | +Z (setup 1) | 137.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A7 | taps_a[6] | +Z (setup 1) | 162.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A8 | taps_a[7] | +Z (setup 1) | 187.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A9 | taps_a[8] | +Z (setup 1) | 212.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A10 | taps_a[9] | +Z (setup 1) | 237.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A11 | taps_a[10] | +Z (setup 1) | 262.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A12 | taps_a[11] | +Z (setup 1) | 287.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A13 | taps_a[12] | +Z (setup 1) | 312.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A14 | taps_a[13] | +Z (setup 1) | 337.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A15 | taps_a[14] | +Z (setup 1) | 362.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A16 | taps_a[15] | +Z (setup 1) | 387.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A17 | taps_a[16] | +Z (setup 1) | 412.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A18 | taps_a[17] | +Z (setup 1) | 437.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A19 | taps_a[18] | +Z (setup 1) | 462.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A20 | taps_a[19] | +Z (setup 1) | 487.5 | 234 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B1 | taps_b[0] | +Z (setup 1) | 12.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B2 | taps_b[1] | +Z (setup 1) | 37.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B3 | taps_b[2] | +Z (setup 1) | 62.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B4 | taps_b[3] | +Z (setup 1) | 87.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B5 | taps_b[4] | +Z (setup 1) | 112.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B6 | taps_b[5] | +Z (setup 1) | 137.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B7 | taps_b[6] | +Z (setup 1) | 162.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B8 | taps_b[7] | +Z (setup 1) | 187.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B9 | taps_b[8] | +Z (setup 1) | 212.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B10 | taps_b[9] | +Z (setup 1) | 237.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B11 | taps_b[10] | +Z (setup 1) | 262.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B12 | taps_b[11] | +Z (setup 1) | 287.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B13 | taps_b[12] | +Z (setup 1) | 312.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B14 | taps_b[13] | +Z (setup 1) | 337.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B15 | taps_b[14] | +Z (setup 1) | 362.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B16 | taps_b[15] | +Z (setup 1) | 387.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B17 | taps_b[16] | +Z (setup 1) | 412.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B18 | taps_b[17] | +Z (setup 1) | 437.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B19 | taps_b[18] | +Z (setup 1) | 462.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B20 | taps_b[19] | +Z (setup 1) | 487.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| C1 | bk_taps[0] | +Z (setup 1) | 446 | 101 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C2 | bk_taps[1] | +Z (setup 1) | 446 | 147 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C3 | bk_taps[2] | +Z (setup 1) | 459 | 101 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C4 | bk_taps[3] | +Z (setup 1) | 459 | 147 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D1 | bf_taps[0] | +Z (setup 1) | 61 | 101 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D2 | bf_taps[1] | +Z (setup 1) | 61 | 147 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| E1 | end_taps[2] | +X (setup 2) | 500.2 | 24 | 7 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E2 | end_taps[0] | +X (setup 2) | 500.2 | 84 | 7 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E3 | end_taps[1] | +X (setup 2) | 500.2 | 164 | 7 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E4 | end_taps[3] | +X (setup 2) | 500.2 | 224 | 7 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| F1 | mount_taps[4] | +Z (setup 1) | 35 | 64 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F2 | mount_taps[5] | +Z (setup 1) | 35 | 184 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F3 | mount_taps[0] | +Z (setup 1) | 130 | 64 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F4 | mount_taps[1] | +Z (setup 1) | 130 | 184 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F5 | mount_taps[2] | +Z (setup 1) | 370 | 64 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F6 | mount_taps[3] | +Z (setup 1) | 370 | 184 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F7 | mount_taps[6] | +Z (setup 1) | 465 | 64 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F8 | mount_taps[7] | +Z (setup 1) | 465 | 184 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |

## P03 y.mplate (10 holes)

P03 y.mplate: positions are each hole's mouth in the part's shop frame (fab/parts/P03-y.mplate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | pilot[0] | +Z (setup 1) | 130 | 36 | 12 | plain | Ø38.4 | thru |   |   |
| B1 | motor_taps[0] | +Z (setup 1) | 106.43 | 12.43 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B2 | motor_taps[3] | +Z (setup 1) | 106.43 | 59.57 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B3 | motor_taps[1] | +Z (setup 1) | 153.57 | 12.43 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B4 | motor_taps[2] | +Z (setup 1) | 153.57 | 59.57 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| C1 | bed_screws[2] | +Z (setup 1) | 30 | 7 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C2 | bed_screws[0] | +Z (setup 1) | 90 | 7 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C3 | bed_screws[1] | +Z (setup 1) | 170 | 7 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C4 | bed_screws[3] | +Z (setup 1) | 230 | 7 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| D1 | set_screw_channel[0] | +Y (setup 2) | 130 | 63 | 0.55 | plain | Ø8 | 27 |   |   |

## P04 y.plate (67 holes)

P04 y.plate: positions are each hole's mouth in the part's shop frame (fab/parts/P04-y.plate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | cscrews0[0] | +Z (setup 1) | 85 | 50 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A2 | cscrews0[1] | +Z (setup 1) | 85 | 70 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A3 | cscrews0[2] | +Z (setup 1) | 105 | 50 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A4 | cscrews0[3] | +Z (setup 1) | 105 | 70 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B1 | cscrews1[0] | +Z (setup 1) | 235 | 50 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B2 | cscrews1[1] | +Z (setup 1) | 235 | 70 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B3 | cscrews1[2] | +Z (setup 1) | 255 | 50 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B4 | cscrews1[3] | +Z (setup 1) | 255 | 70 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C1 | cscrews2[0] | +Z (setup 1) | 85 | 270 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C2 | cscrews2[1] | +Z (setup 1) | 85 | 290 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C3 | cscrews2[2] | +Z (setup 1) | 105 | 270 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C4 | cscrews2[3] | +Z (setup 1) | 105 | 290 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D1 | cscrews3[0] | +Z (setup 1) | 235 | 270 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D2 | cscrews3[1] | +Z (setup 1) | 235 | 290 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D3 | cscrews3[2] | +Z (setup 1) | 255 | 270 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D4 | cscrews3[3] | +Z (setup 1) | 255 | 290 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| E1 | flange_taps[3] | -X (setup 3) | 155 | 154 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E2 | flange_taps[4] | -X (setup 3) | 155 | 158.686 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E3 | flange_taps[2] | -X (setup 3) | 155 | 158.686 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E4 | flange_taps[5] | -X (setup 3) | 155 | 181.314 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E5 | flange_taps[1] | -X (setup 3) | 155 | 181.314 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E6 | flange_taps[0] | -X (setup 3) | 155 | 186 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| F1 | nut_bore[0] | -X (setup 3) | 155 | 170 | 20 | bore | Ø24 | thru |   | H7 fit |
| G1 | access_holes[0] | +Z (setup 1) | 157.5 | 60 | 62 | plain | Ø8 | thru |   |   |
| G2 | access_holes[1] | +Z (setup 1) | 157.5 | 280 | 62 | plain | Ø8 | thru |   |   |
| G3 | access_holes[2] | +Z (setup 1) | 182.5 | 60 | 62 | plain | Ø8 | thru |   |   |
| G4 | access_holes[3] | +Z (setup 1) | 182.5 | 280 | 62 | plain | Ø8 | thru |   |   |
| H1 | grid[0] | +Z (setup 1) | 45 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H2 | grid[1] | +Z (setup 1) | 45 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H3 | grid[2] | +Z (setup 1) | 45 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H4 | grid[3] | +Z (setup 1) | 45 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H5 | grid[4] | +Z (setup 1) | 45 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H6 | grid[5] | +Z (setup 1) | 45 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H7 | grid[6] | +Z (setup 1) | 95 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H8 | grid[7] | +Z (setup 1) | 95 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H9 | grid[8] | +Z (setup 1) | 95 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H10 | grid[9] | +Z (setup 1) | 95 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H11 | grid[10] | +Z (setup 1) | 95 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H12 | grid[11] | +Z (setup 1) | 95 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H13 | grid[12] | +Z (setup 1) | 145 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H14 | grid[13] | +Z (setup 1) | 145 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H15 | grid[14] | +Z (setup 1) | 145 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H16 | grid[15] | +Z (setup 1) | 145 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H17 | grid[16] | +Z (setup 1) | 145 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H18 | grid[17] | +Z (setup 1) | 145 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H19 | grid[18] | +Z (setup 1) | 195 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H20 | grid[19] | +Z (setup 1) | 195 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H21 | grid[20] | +Z (setup 1) | 195 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H22 | grid[21] | +Z (setup 1) | 195 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H23 | grid[22] | +Z (setup 1) | 195 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H24 | grid[23] | +Z (setup 1) | 195 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H25 | grid[24] | +Z (setup 1) | 245 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H26 | grid[25] | +Z (setup 1) | 245 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H27 | grid[26] | +Z (setup 1) | 245 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H28 | grid[27] | +Z (setup 1) | 245 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H29 | grid[28] | +Z (setup 1) | 245 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H30 | grid[29] | +Z (setup 1) | 245 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H31 | grid[30] | +Z (setup 1) | 295 | 45 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H32 | grid[31] | +Z (setup 1) | 295 | 95 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H33 | grid[32] | +Z (setup 1) | 295 | 145 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H34 | grid[33] | +Z (setup 1) | 295 | 195 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H35 | grid[34] | +Z (setup 1) | 295 | 245 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| H36 | grid[35] | +Z (setup 1) | 295 | 295 | 62 | tapped | M6x1, tap drill Ø5 | thread 8, drill 11 |   |   |
| I1 | fix[0] | +Z (setup 1) | 10 | 10 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F01 |
| I2 | fix[1] | +Z (setup 1) | 10 | 330 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F01 |
| I3 | fix[2] | +Z (setup 1) | 330 | 10 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F01 |
| I4 | fix[3] | +Z (setup 1) | 330 | 330 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thread 10, drill 12.5 |   | F01 |

## P05 y.spoil (44 holes)

P05 y.spoil: positions are each hole's mouth in the part's shop frame (fab/parts/P05-y.spoil.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | clamp[0] | +Z (setup 1) | 45 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A2 | clamp[1] | +Z (setup 1) | 45 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A3 | clamp[2] | +Z (setup 1) | 45 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A4 | clamp[3] | +Z (setup 1) | 45 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A5 | clamp[4] | +Z (setup 1) | 45 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A6 | clamp[5] | +Z (setup 1) | 45 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A7 | clamp[6] | +Z (setup 1) | 95 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A8 | clamp[7] | +Z (setup 1) | 95 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A9 | clamp[8] | +Z (setup 1) | 95 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A10 | clamp[9] | +Z (setup 1) | 95 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A11 | clamp[10] | +Z (setup 1) | 95 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A12 | clamp[11] | +Z (setup 1) | 95 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A13 | clamp[12] | +Z (setup 1) | 145 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A14 | clamp[13] | +Z (setup 1) | 145 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A15 | clamp[14] | +Z (setup 1) | 145 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A16 | clamp[15] | +Z (setup 1) | 145 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A17 | clamp[16] | +Z (setup 1) | 145 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A18 | clamp[17] | +Z (setup 1) | 145 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A19 | clamp[18] | +Z (setup 1) | 195 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A20 | clamp[19] | +Z (setup 1) | 195 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A21 | clamp[20] | +Z (setup 1) | 195 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A22 | clamp[21] | +Z (setup 1) | 195 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A23 | clamp[22] | +Z (setup 1) | 195 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A24 | clamp[23] | +Z (setup 1) | 195 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A25 | clamp[24] | +Z (setup 1) | 245 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A26 | clamp[25] | +Z (setup 1) | 245 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A27 | clamp[26] | +Z (setup 1) | 245 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A28 | clamp[27] | +Z (setup 1) | 245 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A29 | clamp[28] | +Z (setup 1) | 245 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A30 | clamp[29] | +Z (setup 1) | 245 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A31 | clamp[30] | +Z (setup 1) | 295 | 45 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A32 | clamp[31] | +Z (setup 1) | 295 | 95 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A33 | clamp[32] | +Z (setup 1) | 295 | 145 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A34 | clamp[33] | +Z (setup 1) | 295 | 195 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A35 | clamp[34] | +Z (setup 1) | 295 | 245 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| A36 | clamp[35] | +Z (setup 1) | 295 | 295 | 12 | clearance | Ø6.6, normal fit for M6 | thru |   |   |
| B1 | fix[0] | +Z (setup 1) | 10 | 10 | 12 | countersink | Ø5.5, normal fit for M5 | thru | Ø11.6 x 90° | F01 |
| B2 | fix[1] | +Z (setup 1) | 10 | 330 | 12 | countersink | Ø5.5, normal fit for M5 | thru | Ø11.6 x 90° | F01 |
| B3 | fix[2] | +Z (setup 1) | 330 | 10 | 12 | countersink | Ø5.5, normal fit for M5 | thru | Ø11.6 x 90° | F01 |
| B4 | fix[3] | +Z (setup 1) | 330 | 330 | 12 | countersink | Ø5.5, normal fit for M5 | thru | Ø11.6 x 90° | F01 |
| C1 | access[0] | +Z (setup 1) | 157.5 | 60 | 12 | plain | Ø10 | thru |   |   |
| C2 | access[1] | +Z (setup 1) | 157.5 | 280 | 12 | plain | Ø10 | thru |   |   |
| C3 | access[2] | +Z (setup 1) | 182.5 | 60 | 12 | plain | Ø10 | thru |   |   |
| C4 | access[3] | +Z (setup 1) | 182.5 | 280 | 12 | plain | Ø10 | thru |   |   |

## P06 x.bed (51 holes)

P06 x.bed: positions are each hole's mouth in the part's shop frame (fab/parts/P06-x.bed.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | taps_a[0] | +Z (setup 1) | 22.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A2 | taps_a[1] | +Z (setup 1) | 47.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A3 | taps_a[2] | +Z (setup 1) | 72.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A4 | taps_a[3] | +Z (setup 1) | 97.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A5 | taps_a[4] | +Z (setup 1) | 122.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A6 | taps_a[5] | +Z (setup 1) | 147.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A7 | taps_a[6] | +Z (setup 1) | 172.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A8 | taps_a[7] | +Z (setup 1) | 197.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A9 | taps_a[8] | +Z (setup 1) | 222.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A10 | taps_a[9] | +Z (setup 1) | 247.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A11 | taps_a[10] | +Z (setup 1) | 272.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A12 | taps_a[11] | +Z (setup 1) | 297.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A13 | taps_a[12] | +Z (setup 1) | 322.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A14 | taps_a[13] | +Z (setup 1) | 347.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A15 | taps_a[14] | +Z (setup 1) | 372.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A16 | taps_a[15] | +Z (setup 1) | 397.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A17 | taps_a[16] | +Z (setup 1) | 422.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A18 | taps_a[17] | +Z (setup 1) | 447.5 | 106 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B1 | taps_b[0] | +Z (setup 1) | 22.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B2 | taps_b[1] | +Z (setup 1) | 47.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B3 | taps_b[2] | +Z (setup 1) | 72.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B4 | taps_b[3] | +Z (setup 1) | 97.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B5 | taps_b[4] | +Z (setup 1) | 122.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B6 | taps_b[5] | +Z (setup 1) | 147.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B7 | taps_b[6] | +Z (setup 1) | 172.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B8 | taps_b[7] | +Z (setup 1) | 197.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B9 | taps_b[8] | +Z (setup 1) | 222.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B10 | taps_b[9] | +Z (setup 1) | 247.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B11 | taps_b[10] | +Z (setup 1) | 272.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B12 | taps_b[11] | +Z (setup 1) | 297.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B13 | taps_b[12] | +Z (setup 1) | 322.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B14 | taps_b[13] | +Z (setup 1) | 347.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B15 | taps_b[14] | +Z (setup 1) | 372.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B16 | taps_b[15] | +Z (setup 1) | 397.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B17 | taps_b[16] | +Z (setup 1) | 422.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B18 | taps_b[17] | +Z (setup 1) | 447.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| C1 | bk_taps[0] | +Z (setup 1) | 413.5 | 37 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C2 | bk_taps[1] | +Z (setup 1) | 413.5 | 83 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C3 | bk_taps[2] | +Z (setup 1) | 426.5 | 37 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C4 | bk_taps[3] | +Z (setup 1) | 426.5 | 83 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D1 | bf_taps[0] | +Z (setup 1) | 46.5 | 37 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D2 | bf_taps[1] | +Z (setup 1) | 46.5 | 83 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| E1 | end_taps[2] | +X (setup 2) | 464.7 | 14 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E2 | end_taps[0] | +X (setup 2) | 464.7 | 14 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E3 | end_taps[3] | +X (setup 2) | 464.7 | 106 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E4 | end_taps[1] | +X (setup 2) | 464.7 | 106 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| F1 | left_taps[2] | -X (setup 3) | 0 | 14 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 12, drill 14.5 |   | F11 |
| F2 | left_taps[0] | -X (setup 3) | 0 | 14 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 12, drill 14.5 |   | F11 |
| F3 | left_taps[3] | -X (setup 3) | 0 | 106 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 12, drill 14.5 |   | F11 |
| F4 | left_taps[1] | -X (setup 3) | 0 | 106 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 12, drill 14.5 |   | F11 |
| G1 | beam_clip mount | +Y (setup 4) | 135 | 120 | 26.5 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |

## P07 x.mplate (14 holes)

P07 x.mplate: positions are each hole's mouth in the part's shop frame (fab/parts/P07-x.mplate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | pilot[0] | +Z (setup 1) | 272.5 | 109 | 15 | plain | Ø38.4 | thru |   |   |
| B1 | motor_taps[0] | +Z (setup 1) | 248.93 | 85.43 | 15 | tapped | M4x0.7, tap drill Ø3.3 | thread 15, drill 15 |   | F07 |
| B2 | motor_taps[3] | +Z (setup 1) | 248.93 | 132.57 | 15 | tapped | M4x0.7, tap drill Ø3.3 | thread 15, drill 15 |   | F07 |
| B3 | motor_taps[1] | +Z (setup 1) | 296.07 | 85.43 | 15 | tapped | M4x0.7, tap drill Ø3.3 | thread 15, drill 15 |   | F07 |
| B4 | motor_taps[2] | +Z (setup 1) | 296.07 | 132.57 | 15 | tapped | M4x0.7, tap drill Ø3.3 | thread 15, drill 15 |   | F07 |
| C1 | bed_screws[2] | +Z (setup 1) | 226.5 | 96 | 15 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C2 | bed_screws[0] | +Z (setup 1) | 226.5 | 116 | 15 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C3 | bed_screws[3] | +Z (setup 1) | 318.5 | 96 | 15 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C4 | bed_screws[1] | +Z (setup 1) | 318.5 | 116 | 15 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| D1 | bracket_taps_a[0] | +Z (setup 1) | 24 | 123 | 15 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| D2 | bracket_taps_a[1] | +Z (setup 1) | 24 | 147 | 15 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| E1 | bracket_taps_b[0] | +Z (setup 1) | 24 | 13 | 15 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| E2 | bracket_taps_b[1] | +Z (setup 1) | 24 | 37 | 15 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| F1 | set_screw_channel[0] | +Y (setup 2) | 272.5 | 160 | 3.55 | plain | Ø8 | 51 |   |   |

## P08 x.plate (31 holes)

P08 x.plate: positions are each hole's mouth in the part's shop frame (fab/parts/P08-x.plate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | cscrews0[2] | +Z (setup 1) | 66.5 | 115 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A2 | cscrews0[0] | +Z (setup 1) | 66.5 | 135 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A3 | cscrews0[3] | +Z (setup 1) | 86.5 | 115 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A4 | cscrews0[1] | +Z (setup 1) | 86.5 | 135 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B1 | cscrews1[2] | +Z (setup 1) | 66.5 | 15 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B2 | cscrews1[0] | +Z (setup 1) | 66.5 | 35 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B3 | cscrews1[3] | +Z (setup 1) | 86.5 | 15 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B4 | cscrews1[1] | +Z (setup 1) | 86.5 | 35 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C1 | cscrews2[2] | +Z (setup 1) | 158.5 | 115 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C2 | cscrews2[0] | +Z (setup 1) | 158.5 | 135 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C3 | cscrews2[3] | +Z (setup 1) | 178.5 | 115 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C4 | cscrews2[1] | +Z (setup 1) | 178.5 | 135 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D1 | cscrews3[2] | +Z (setup 1) | 158.5 | 15 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D2 | cscrews3[0] | +Z (setup 1) | 158.5 | 35 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D3 | cscrews3[3] | +Z (setup 1) | 178.5 | 15 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D4 | cscrews3[1] | +Z (setup 1) | 178.5 | 35 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| E1 | flange_taps[3] | +Y (setup 3) | 106.5 | 90 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E2 | flange_taps[4] | +Y (setup 3) | 111.186 | 90 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E3 | flange_taps[2] | +Y (setup 3) | 111.186 | 90 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E4 | flange_taps[5] | +Y (setup 3) | 133.814 | 90 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E5 | flange_taps[1] | +Y (setup 3) | 133.814 | 90 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E6 | flange_taps[0] | +Y (setup 3) | 138.5 | 90 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| F1 | nut_bore[0] | +Y (setup 3) | 122.5 | 90 | 20 | bore | Ø24 | thru |   | H7 fit |
| G1 | z_taps[2] | +Z (setup 1) | 10.5 | 51 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| G2 | z_taps[0] | +Z (setup 1) | 10.5 | 99 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| G3 | z_taps[3] | +Z (setup 1) | 234.5 | 51 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| G4 | z_taps[1] | +Z (setup 1) | 234.5 | 99 | 62 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| H1 | riser_taps[1] | -Z (setup 2) | 230 | 89 | 50 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F07 |
| H2 | riser_taps[0] | -Z (setup 2) | 230 | 127 | 50 | tapped | M4x0.7, tap drill Ø3.3 | thru |   | F07 |
| I1 | mast_taps[0] | -Z (setup 2) | 222.5 | 22.5 | 50 | tapped | M4x0.7, tap drill Ø3.3 | thread 10, drill 12 |   | F08 |
| I2 | mast_taps[1] | -Z (setup 2) | 237.5 | 22.5 | 50 | tapped | M4x0.7, tap drill Ø3.3 | thread 10, drill 12 |   | F08 |

## P09 x.z.bed (34 holes)

P09 x.z.bed: positions are each hole's mouth in the part's shop frame (fab/parts/P09-x.z.bed.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | taps_a[0] | +Z (setup 1) | 7.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A2 | taps_a[1] | +Z (setup 1) | 32.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A3 | taps_a[2] | +Z (setup 1) | 57.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A4 | taps_a[3] | +Z (setup 1) | 82.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A5 | taps_a[4] | +Z (setup 1) | 107.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A6 | taps_a[5] | +Z (setup 1) | 132.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A7 | taps_a[6] | +Z (setup 1) | 157.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A8 | taps_a[7] | +Z (setup 1) | 182.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A9 | taps_a[8] | +Z (setup 1) | 207.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| A10 | taps_a[9] | +Z (setup 1) | 232.5 | 126 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B1 | taps_b[0] | +Z (setup 1) | 7.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B2 | taps_b[1] | +Z (setup 1) | 32.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B3 | taps_b[2] | +Z (setup 1) | 57.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B4 | taps_b[3] | +Z (setup 1) | 82.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B5 | taps_b[4] | +Z (setup 1) | 107.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B6 | taps_b[5] | +Z (setup 1) | 132.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B7 | taps_b[6] | +Z (setup 1) | 157.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B8 | taps_b[7] | +Z (setup 1) | 182.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B9 | taps_b[8] | +Z (setup 1) | 207.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| B10 | taps_b[9] | +Z (setup 1) | 232.5 | 14 | 53 | tapped | M3x0.5, tap drill Ø2.5 | thread 8, drill 9.5 |   | F03 |
| C1 | bk_taps[0] | +Z (setup 1) | 196.5 | 47 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C2 | bk_taps[1] | +Z (setup 1) | 196.5 | 93 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C3 | bk_taps[2] | +Z (setup 1) | 209.5 | 47 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| C4 | bk_taps[3] | +Z (setup 1) | 209.5 | 93 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D1 | bf_taps[0] | +Z (setup 1) | 41.5 | 47 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| D2 | bf_taps[1] | +Z (setup 1) | 41.5 | 93 | 14 | tapped | M6x1, tap drill Ø5 | thread 13, drill 16 |   | F13 |
| E1 | end_taps[2] | +X (setup 2) | 250.7 | 24 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E2 | end_taps[0] | +X (setup 2) | 250.7 | 24 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E3 | end_taps[3] | +X (setup 2) | 250.7 | 116 | 23 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| E4 | end_taps[1] | +X (setup 2) | 250.7 | 116 | 43 | tapped | M5x0.8, tap drill Ø4.2 | thread 14, drill 16.5 |   | F11 |
| F1 | mount_taps[0] | +Z (setup 1) | 8 | 46 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F2 | mount_taps[1] | +Z (setup 1) | 8 | 94 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F3 | mount_taps[2] | +Z (setup 1) | 232 | 46 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |
| F4 | mount_taps[3] | +Z (setup 1) | 232 | 94 | 14 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 7.5 deep | F10 |

## P10 x.z.mplate (10 holes)

P10 x.z.mplate: positions are each hole's mouth in the part's shop frame (fab/parts/P10-x.z.mplate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | pilot[0] | +Z (setup 1) | 60 | 36 | 12 | plain | Ø38.4 | thru |   |   |
| B1 | motor_taps[0] | +Z (setup 1) | 36.43 | 12.43 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B2 | motor_taps[3] | +Z (setup 1) | 36.43 | 59.57 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B3 | motor_taps[1] | +Z (setup 1) | 83.57 | 12.43 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| B4 | motor_taps[2] | +Z (setup 1) | 83.57 | 59.57 | 12 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 12 |   | F07 |
| C1 | bed_screws[2] | +Z (setup 1) | 14 | 23 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C2 | bed_screws[0] | +Z (setup 1) | 14 | 43 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C3 | bed_screws[3] | +Z (setup 1) | 106 | 23 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| C4 | bed_screws[1] | +Z (setup 1) | 106 | 43 | 12 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| D1 | set_screw_channel[0] | +Y (setup 2) | 60 | 69 | 0.55 | plain | Ø8 | 33 |   |   |

## P11 x.z.plate (40 holes)

P11 x.z.plate: positions are each hole's mouth in the part's shop frame (fab/parts/P11-x.z.plate.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | cscrews0[2] | +Z (setup 1) | 16.5 | 107.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A2 | cscrews0[0] | +Z (setup 1) | 16.5 | 127.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A3 | cscrews0[3] | +Z (setup 1) | 36.5 | 107.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| A4 | cscrews0[1] | +Z (setup 1) | 36.5 | 127.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B1 | cscrews1[2] | +Z (setup 1) | 16.5 | 22.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B2 | cscrews1[0] | +Z (setup 1) | 16.5 | 42.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B3 | cscrews1[3] | +Z (setup 1) | 36.5 | 22.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| B4 | cscrews1[1] | +Z (setup 1) | 36.5 | 42.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C1 | cscrews2[2] | +Z (setup 1) | 128.5 | 107.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C2 | cscrews2[0] | +Z (setup 1) | 128.5 | 127.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C3 | cscrews2[3] | +Z (setup 1) | 148.5 | 107.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| C4 | cscrews2[1] | +Z (setup 1) | 148.5 | 127.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D1 | cscrews3[2] | +Z (setup 1) | 128.5 | 22.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D2 | cscrews3[0] | +Z (setup 1) | 128.5 | 42.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D3 | cscrews3[3] | +Z (setup 1) | 148.5 | 22.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| D4 | cscrews3[1] | +Z (setup 1) | 148.5 | 42.5 | 62 | counterbore | Ø3.4, normal fit for M3 | thru | Ø6 x 3.2 deep | F04 |
| E1 | flange_taps[3] | +Y (setup 3) | 66.5 | 90 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E2 | flange_taps[4] | +Y (setup 3) | 71.186 | 90 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E3 | flange_taps[2] | +Y (setup 3) | 71.186 | 90 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E4 | flange_taps[5] | +Y (setup 3) | 93.814 | 90 | 8.686 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E5 | flange_taps[1] | +Y (setup 3) | 93.814 | 90 | 31.314 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| E6 | flange_taps[0] | +Y (setup 3) | 98.5 | 90 | 20 | tapped | M4x0.7, tap drill Ø3.3 | thread 12, drill 14 |   | F08 |
| F1 | nut_bore[0] | +Y (setup 3) | 82.5 | 90 | 20 | bore | Ø24 | thru |   | H7 fit |
| G1 | access_holes[10] | +Z (setup 1) | 26.5 | 12.5 | 62 | plain | Ø8 | thru |   |   |
| G2 | access_holes[6] | +Z (setup 1) | 26.5 | 37.5 | 62 | plain | Ø8 | thru |   |   |
| G3 | access_holes[2] | +Z (setup 1) | 26.5 | 62.5 | 62 | plain | Ø8 | thru |   |   |
| G4 | access_holes[0] | +Z (setup 1) | 26.5 | 87.5 | 62 | plain | Ø8 | thru |   |   |
| G5 | access_holes[4] | +Z (setup 1) | 26.5 | 112.5 | 62 | plain | Ø8 | thru |   |   |
| G6 | access_holes[8] | +Z (setup 1) | 26.5 | 137.5 | 62 | plain | Ø8 | thru |   |   |
| G7 | access_holes[11] | +Z (setup 1) | 138.5 | 12.5 | 62 | plain | Ø8 | thru |   |   |
| G8 | access_holes[7] | +Z (setup 1) | 138.5 | 37.5 | 62 | plain | Ø8 | thru |   |   |
| G9 | access_holes[3] | +Z (setup 1) | 138.5 | 62.5 | 62 | plain | Ø8 | thru |   |   |
| G10 | access_holes[1] | +Z (setup 1) | 138.5 | 87.5 | 62 | plain | Ø8 | thru |   |   |
| G11 | access_holes[5] | +Z (setup 1) | 138.5 | 112.5 | 62 | plain | Ø8 | thru |   |   |
| G12 | access_holes[9] | +Z (setup 1) | 138.5 | 137.5 | 62 | plain | Ø8 | thru |   |   |
| H1 | groove[0] | +Y (setup 3) | 82.5 | 140.7 | 93 | bore | Ø52 | thru |   | H7 fit |
| I1 | cap_taps_a[0] | +Z (setup 1) | 48.5 | 122.7 | 93 | tapped | M5x0.8, tap drill Ø4.2 | thread 20, drill 22.5 |   | F12 |
| I2 | cap_taps_a[1] | +Z (setup 1) | 116.5 | 122.7 | 93 | tapped | M5x0.8, tap drill Ø4.2 | thread 20, drill 22.5 |   | F12 |
| J1 | cap_taps_b[0] | +Z (setup 1) | 48.5 | 52.7 | 93 | tapped | M5x0.8, tap drill Ø4.2 | thread 20, drill 22.5 |   | F12 |
| J2 | cap_taps_b[1] | +Z (setup 1) | 116.5 | 52.7 | 93 | tapped | M5x0.8, tap drill Ø4.2 | thread 20, drill 22.5 |   | F12 |

## P12 x.z.cap_a (one table for 2 alike parts: x.z.cap_a, x.z.cap_b) (3 holes)

P12 x.z.cap_a (one table for 2 alike parts: x.z.cap_a, x.z.cap_b): positions are each hole's mouth in the part's shop frame (fab/parts/P12-x.z.cap_a.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | half[0] | +Y (setup 2) | 42 | 36 | 0 | bore | Ø52 | thru |   | H7 fit |
| B1 | screws[0] | +Z (setup 1) | 8 | 18 | 31 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F12 |
| B2 | screws[1] | +Z (setup 1) | 76 | 18 | 31 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F12 |

## P13 x.riser (2 holes)

P13 x.riser: positions are each hole's mouth in the part's shop frame (fab/parts/P13-x.riser.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | screws[0] | +Z (setup 1) | 14 | 14 | 6 | clearance | Ø4.5, normal fit for M4 | thru |   | F07 |
| A2 | screws[1] | +Z (setup 1) | 14 | 52 | 6 | clearance | Ø4.5, normal fit for M4 | thru |   | F07 |

## P14 x.mast (3 holes)

P14 x.mast: positions are each hole's mouth in the part's shop frame (fab/parts/P14-x.mast.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | screws[0] | -Z (setup 1) | 7.5 | 7.5 | 0 | clearance | Ø4.5, normal fit for M4 | thru |   | F08 |
| A2 | screws[1] | -Z (setup 1) | 22.5 | 7.5 | 0 | clearance | Ø4.5, normal fit for M4 | thru |   | F08 |
| B1 | sp_clip mount | -X (setup 2) | 174.5 | 100 | 83 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |

## P15 left (9 holes)

P15 left: positions are each hole's mouth in the part's shop frame (fab/parts/P15-left.step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | bed_screws[2] | -Z (setup 2) | 226.5 | 96 | 0 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| A2 | bed_screws[0] | -Z (setup 2) | 226.5 | 116 | 0 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| A3 | bed_screws[3] | -Z (setup 2) | 318.5 | 96 | 0 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| A4 | bed_screws[1] | -Z (setup 2) | 318.5 | 116 | 0 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F11 |
| B1 | bracket_taps_a[0] | -Z (setup 2) | 24 | 123 | 0 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| B2 | bracket_taps_a[1] | -Z (setup 2) | 24 | 147 | 0 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| C1 | bracket_taps_b[0] | -Z (setup 2) | 24 | 13 | 0 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| C2 | bracket_taps_b[1] | -Z (setup 2) | 24 | 37 | 0 | tapped | M5x0.8, tap drill Ø4.2 | thru |   | F10 |
| D1 | drop mount | +Z (setup 1) | 285 | 55 | 15 | tapped | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 |   | F05 |

## P16 brackets_l[0] (one table for 4 alike parts: brackets_l[0], brackets_l[1], brackets_r[0], brackets_r[1]) (4 holes)

P16 brackets_l[0] (one table for 4 alike parts: brackets_l[0], brackets_l[1], brackets_r[0], brackets_r[1]): positions are each hole's mouth in the part's shop frame (fab/parts/P16-brackets_l[0].step), in mm; ISO 2768-m unless noted

| hole | feature | face | x | y | z | kind | size | depth | seat | for |
|--|--|--|--|--|--|--|--|--|--|--|
| A1 | down[0] | +Y (setup 2) | 13 | 8 | 26 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F09 |
| A2 | down[1] | +Y (setup 2) | 37 | 8 | 26 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F09 |
| B1 | across[0] | +Z (setup 1) | 13 | 24 | 8 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F10 |
| B2 | across[1] | +Z (setup 1) | 37 | 24 | 8 | counterbore | Ø5.5, normal fit for M5 | thru | Ø10 x 5.2 deep | F10 |
