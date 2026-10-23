# R3 baseline probe: the agent's report

aicad at `bca81a5` (master, before R3), 2026-10-23. A fresh Sonnet agent ran the brief in `BRIEF.md`; this is its final message, condensed only in formatting. Metrics are in `metrics.md`.

Final build: 332 checks pass. No files were committed.

Off limits: one `help --find` result showed a line from `examples/router`. The agent did not open the file.

## 1. What I built

### Design changes

1. **Cutter:** `STUB_1F`. This is the Onsrud's geometry at 1-1/2in overall length, set 20.1mm out (the original was 32.8mm out). The spec is assumed.
2. **Base:** 12 to 20mm thick. The base's x extent grows by 15mm.
3. **Left upright:** 15 to 25mm thick, thickened outward. It gains a `t` parameter, and its screws go to M5x30.
4. **Feet:** seven instead of five. The machine now weighs 58.3kg. With five or six feet, one foot carried more than its 12kg rating. `foot-load` is allowed with a reason.
5. **Allow text:** the `stiffness-straddles` allow is rewritten.
6. **Not changed:** the right upright (X's motor plate), and the nut, because no preloaded nut is modelled.

### Forces

- **Wood and plywood:** 30N. The help's Sienci design points give 25 to 30N, and `cutting_force` gives an 8.69N mean and a 27.3N peak.
- **6061:** checked at 15N. Finishing passes are promised at 5N or less.

### Tip deflection, 30N in wood, 0.1mm allowed

| Axis | The router before (R2) | Mine, worst pose | Mine, mid-travel |
|---|---|---|---|
| X | 34.7 to 186µm, straddles | 21.6 to 86.8µm, passes | 19.6 to 101µm |
| Y | 30.7 to 88.9µm, passes | 21.6 to 40.7µm, passes | 19.5 to 40µm |
| Z | 23.7 to 101µm, straddles | 20 to 53µm, passes | 13 to 34.9µm |

In aluminium at 15N, X straddles at 11 to 44.5µm, Y passes at 11 to 21.4µm, and Z straddles at 10.1 to 26.6µm. Play alone is 56µm.

### The dial readings

- **Model at the dial's pose.** I set the tip to `cutter.nut`, but the cutter stays in the loop. At mid-travel and 30N the model reads X 35.7 to 211µm, Y 33 to 94µm and Z 15.6 to 69.4µm.
- **After taking the cutter out by hand,** the band is X about 28 to 154µm, Y 25 to 37µm, and Z unchanged.
- **X, 110µm:** inside the band.
- **Y, 60µm:** outside it, at 1.6× the soft end, so the model is too stiff along Y. The missing terms are probably the nose, the nut's play, the motor's holding torque and the table joints.
- **Z, 50µm:** inside the band.
- **Applied to my design,** by scaling by hand: wood Y reaches about 65 to 98µm, a pass with little margin.
- **Promises:**
  - wood to ±0.1mm;
  - 6061 to ±0.05mm at 15N;
  - 6061 to ±0.025mm only at 5N or less, once a preloaded nut is fitted.

### Resonance

- aicad gives only Rayleigh's upper bound. On my design that is X ≤ 53.8Hz, Y ≤ 108Hz and Z ≤ 45.6Hz.
- One flute at 12,000rpm is 200Hz, at least 4.4× the lowest mode, so it is clear. There is no damping and no chatter model.

## 2. Stuck points

1. **Calibration:** I wanted to feed the dial readings in and have the bands narrow, but I had to compare them by hand. (The help mentions `measured=` as R3's.)
2. **Load at the collet:** `tip=cutter.nut` leaves the cutter in the loop, so I took it out by hand.
3. **Modal analysis:** I could only get Rayleigh's upper bound, with no lowest mode as a number and no mode shape.
4. **Chatter:** no stability-lobe or limiting-depth estimate.
5. **Preloaded nut:** there is no way to state one, so the 56µm of play stays.
6. **Spindle nose stiffness:** unknown. Only its break-even is printed, and nothing takes the dial readings.
7. **Right upright:** its geometry doesn't follow its thickness.
8. **Slow checks:** tip_ok took 320 to 564s with other jobs running.
9. **No short 1/4in cutter in the catalogue.**

## 3. Commands that failed

- `rpm=12000` needs units.
- `feet_ok` failed with five and with six feet.
- One background build was killed by a time limit.
- A scratch script hit the same rpm units error.

## 4. Renders

The pose is `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`. The renders are in `project/renders/`: `router-iso.png`, `router-front.png` and `router-top.png`.
