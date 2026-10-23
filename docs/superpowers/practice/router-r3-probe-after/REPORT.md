# R3 after-probe: the agent's report

aicad at `5989488` (branch claude/project-thread-3ismqv), 2026-10-23. A fresh Sonnet agent ran the brief in `BRIEF.md`. This is its final message, kept as it was given apart from the formatting. The metrics are in `metrics.md`.

Final state: `aicad build parts/router.py` and `aicad test` pass with 333 checks: the original 332 plus a new `tip_ok rough`. The only warnings are allowed ones (chain-separator, and short-engagement on Y's table and X's plate). A full build takes about 4 minutes, of which turns take 135s and tip_ok 68s.

## 1. What I built

Every "model" figure is aicad's tip_ok band at the worst pose it reports. Unless stated otherwise, the poses are X and Y at their ends and middle, with Z at its lowest.

### The router as given

- Wood at 30N, held to 0.1mm: X straddles at 44.6 to 119µm, Y passes at 28.6 to 89.1µm, and Z passes at 36.2 to 71.6µm.
- Aluminium at 15N, held to 0.025mm: every axis straddles (X 22.9 to 63.8, Y 14.9 to 48.9, Z 18.2 to 35.9µm).
- Play alone is 56µm. The first mode is 34.2Hz.

### What the dial readings say

I set the tip at `x.spindle.nut`, the collet's nut face, which is where a dial pushes. The table compares the model at mid-travel under 30N with the dial.

| Axis | Model band | Model centre | Dial |
|---|---|---|---|
| X | 38.7 to 76.9µm | 59.5µm | 110µm |
| Y | 26.5 to 43.1µm | 36.3µm | 60µm |
| Z | 29.1 to 59.5µm | 48.1µm | 50µm |

- **Z** reads inside its band.
- **X and Y** read 1.43× and 1.39× beyond the soft end, so the model misses a compliance that acts across the spindle's axis.
- **`measured=` refused all three directions.** Across 0.3× to 3×, the joints move the tip only 10.2µm (X), 4.59µm (Y) and 9.49µm (Z), which is under two divisions of the dial.
- **A fitted nose term closes the gap.** A single radial term of about 0.9 N/µm at the collet closes both horizontal readings. I put it in the model as `Spindle(stiffness=0.9*N/um)`, a lump I can't split between the bearings, the nose and the clamp.

### Forces I design to

| Pass | Source | Design force |
|---|---|---|
| Wood finishing | `cutting_force` gives a 1.64N mean and a 35N peak | 10N, aicad's finishing design point (Sienci, "typical") |
| 6061 skim | Kienzle gives a 0.29N mean and an 8.5N peak | 4N |
| Roughing | the original 30N | 30N, checked against 0.25mm |

### Changes

1. **Cutter:** `STUB_1F_26`, the Onsrud's profile at 26mm out of the collet (it was 32.8mm). It is an assumed custom grind.
2. **Base:** 12 to 16mm. The screws and taps follow it, and the base's short-engagement allow is gone.
3. **Nut:** a preloaded SFU1204 (`replace(SFU1204, play=0)`) on all three screws. I estimated its drag by hand at about 40mN·m, and the rapids drop to 60mm/s.
4. **Checks:** wood at 10N against 0.1mm, aluminium at 4N against 0.025mm, and the rough check. The stale `stiffness-straddles` allow is removed.
5. **Not done:** the uprights. Their positions are hard-coded constants.

### Final tip deflection

Every figure is at the worst pose, and every case passes even at its soft end.

| Case | X | Y | Z |
|---|---|---|---|
| Wood, 10N | 27.3 to 68.0µm | 22.5 to 57.5µm | 8.0 to 15.8µm |
| 6061, 4N | 10.1 to 21.3µm | 8.2 to 17.1µm | 3.2 to 6.4µm |
| Rough, 30N | 70 to 121µm | 55.6 to 89.1µm | 23.6 to 47.3µm |

### What I promise

- Wood and plywood to ±0.1mm at finishing forces.
- 6061 to ±0.025mm only on skims at 4N or less; otherwise ±0.05mm.

### Resonance

- The lumped first mode is 39.6 to 41.2Hz. Dunkerley's bound gives 24.6 to 25.3Hz, and Rayleigh's gives 47 to 212Hz.
- One flute at 12,000rpm passes at 200Hz, which is 4.9× the lumped mode, so it is clear.
- By hand, the spindle on its fitted nose has a local mode near 125Hz, so I keep to 10,000 to 12,000rpm.

## 2. Stuck points

1. **The dial calibration was refused** on all three axes ("this dial can't read the joints"). I wanted it to report the gap and the omitted term the reading implies, or to fit a named term such as the nose.
2. **The dial's position.** The tip is the cutter. `x.spindle.nut` was accepted as a tip, but the nose term isn't added there.
3. **The missing compliance has no location.** I wanted a ranking of candidate omitted terms, each with the stiffness it would need. The `calibration-out-of-range` message promises this, but I never reached it.
4. **The pose set changes the verdict.** Z is only ever at its lowest by default, yet X and Y read softer with Z higher. An 18-pose run also reported a worst pose I couldn't explain.
5. **Modes.** I get only the lowest mode: no N modes with their shapes, no tip response, no damping and no stability lobes.
6. **Cutting forces.** There's no model of edge or ploughing forces for small engagements.
7. **The preloaded nut** isn't in the catalogue, and `drives` doesn't read its drag.
8. **`help --find` showed lines from `examples/router`.** I never opened the file.
9. **Hard-coded geometry.** The positions don't follow the parts' thicknesses.

## 3. Commands that failed

- A `sed -n` was denied by the classifier. `Read` worked.
- The help pages were too large for one result, so I redirected them to files.
- `rpm=12000` needs units: `12000*rpm`.
- `measured=` was refused three times.
- Four `screw_fits` failed after the screw and tap edits. I fixed them with 14mm taps.
- The first build raised `play-exceeds`. The preloaded nut fixed it.

## 4. Renders

The pose is `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`. The renders are in `project/renders/`: `router-iso.png`, `router-front.png` and `router-top.png`.
