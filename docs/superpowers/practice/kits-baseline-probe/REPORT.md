# Board enclosure probe (baseline, before the analysis layer): report

aicad at 99fe87b, 2026-11-16. About 58 tool calls, about 16 minutes. Final state: `aicad build parts/sensor_box.py` is
`ok — 36 checks passed, 1 info`, and `aicad test` passes. (The probe agent could not write this file itself; its
final message is copied here, lightly shortened. Exports were not committed.)

Files: `parts/sensor_box.py` (the assembly and its five parts); `lib/physics.py` (the heat, RF and thermal-growth
calculations, written by hand because aicad has none of them); `project.toml` (PETG, 0.4mm nozzle, min_wall 1.2mm).

## 1. What I built

**Made (PETG, FDM).**
- **Case**, 105 x 79 x 40.1mm, 2.5mm walls, floor down: four 7mm standoffs with M3 inserts on the board's 72 x 52mm
  pattern; four 8mm corner bosses with inserts for the lid; an M16 gland hole, `hole.panel(GLAND_M16)`, in the -x end;
  four groups of 8 vent slots (2 x 20mm, pointed 45° tops), low and high in each side wall; three wall ears; a 0.5mm
  bed chamfer.
- **Lid**, 3.2mm plate: a 3mm lip, 1.6mm thick, 0.3mm clear of the wall, notched round the bosses; four countersunk
  M3 (ISO 10642) holes; four 12mm posts with inserts carrying the antenna board.

**Bought.** The sensor board (envelopes: LM7805 with a 25mm clip-on heatsink, a screw terminal); a 58 x 58 x 1.6mm
FR-4 patch board with a 37.09 x 28.69mm patch facing the lid and a U.FL socket; a LAPP SKINTOP M16 gland and locknut;
M3 screws and 12 inserts; `buy()` rows for the heatsink (15 K/W), wall screws, the pigtail, insect mesh, the cable.

**Checked by aicad's own checks:** `stack(pcb)`; `no_interference` for every pair; `screw_fits(M3x8)` x3; `gap` lip to
wall 0.3mm; `gap` heatsink to lid 4mm and to patch 22.5mm; `min_wall` (case 2mm, lid 1.6mm); insert walls; the
countersink seat; `gland_hole: panel`; `build_order` (4 steps).

**From my own `check()`s** (hand calculations in `lib/physics.py`, constants marked datasheet, textbook or assumed):
- Heat on a 40°C day: sealed, inside air 74°C and junction 131°C, over PETG's ~70°C HDT and the LM7805's 125°C, **so
  the box needs vents**. Vented (2 x 336mm², stack height 51mm): air 58°C, junction 115°C, heatsink 100°C.
- Lip warm (lid 10°C over the base): closes 0.025mm, keeps about 0.275mm.
- Board holes warm or cold: standoffs move ±0.073 to 0.078mm against the board's end holes, inside the M3's play.
- Antenna (Balanis transmission-line model, an assumed -0.4% radome shift): 2.4500GHz under the lid, VSWR-2 band
  27MHz; H-plane HPBW 82°, E-plane wider than 180° on an infinite ground (about 100° typical on the 58mm board);
  directivity 6.1dBi by a numerical integral, gain about 3.5dBi at an assumed 55% efficiency; warm at 58°C it drifts
  -5.3MHz.

## 2. Geometry I got wrong first

1. The antenna's screw holes were drilled from the patch side; `screw_fits` caught it on the first build.
2. The insert holes left 1.8mm of floor; my own blind-floor `check()` caught it; standoffs raised to 7mm.
3. The antenna's ground board was too small twice (50, 56, then 58mm); my own Balanis-rule check caught it.
4. The patch sat 10mm from the metal heatsink; nothing flagged it; found by `measure bbox`; added a `gap()`.
5. The case length was 105mm, not the 108mm planned in my head; found by `inspect`.
6. The vents were too small at first (63°C air); sized up by a hand sweep outside aicad.
7. The bed chamfer also chamfered the countersinks (`potential-overhang`); moved before the `Holes`.
8. The wall load direction took three tries (`load-on-brace`, `load-unsupported`, `load-across-layers`) before `+x`.
9. An E-plane beamwidth of 180° made Kraus' gain formula meaningless (1.9dBi); replaced by a numerical integral.

## 3. Stuck points (by cost)

1. **No thermal model.** About 60 lines of hand physics (wall films, conduction, stack-effect vent flow by bisection,
   θjc/θcs/θsa) wrapped in `check()`s, plus a scratch sweep to size the vents. Would help: a heat source on a port, a
   lumped enclosure check reading area, wall material and vents, CTE and HDT in `aicad help materials`. `aicad sim`
   can't sweep temperature; a Length param stood in for °C.
2. **No RF or antenna support.** Balanis by hand; radome shift, efficiency and TCεr assumed. Would help: an antenna part
   kind (a patch from f0, εr, h) with its band and boresight as a port, a dielectric-cover check, a metal-clearance
   check.
3. **Exploded view.** `render --explode` keeps the board in the case and the antenna on the lid; `build_order` refused
   the pcb as a step ("goes on with case (joint() alone)"); `--explode 2.5` moved the lid the same 19.9mm as 1. Worked
   round with a `spread` param.
4. **No gasket or sealing check** for an outdoor box.
5. **Load conventions** for a wall-hung box (three tries).
6. **A check for something that must fail** (sealed is too hot) reads backwards; `compare -o` can't express zero vents.
7. Small: a port can't be named `wall` (a param has that name); `-o` takes only Length or Angle.

## 4. Slow steps

Nothing was slow: full build 3.4 to 6.7s; four renders at 1600x1200 22s; `--explode --steps` 18s; `export --format
fab` 17.8s. Ten full builds, three `--only build_order`, one `aicad test`.

## 5. Commands that failed

| command | first line | fix |
|---|---|---|
| `inspect` | `duplicate-name 'wall' is already a parameter` | port renamed `on_wall` |
| first build | `FAIL screw_fits(M3x8) … face opposite ways` (+4 own checks) | holes from `board.bottom`; sizes as in §2 |
| build | `FAIL the patch's ground board 6h or more past the patch` | 58mm board |
| build | `warning load-across-layers` | `load="+x"` |
| `--only build_order` | `pcb goes on with case (joint() alone)` | pcb and antenna out of `order=` |
| build | `warning potential-overhang … 67.5deg` | chamfer before the countersinks |

## 6. Renders and exports

`project/renders/`: the four views, two sections, aicad's exploded view, the hand-spread version, print poses. Exports
(STL, STEP, fab pack) were made but not committed. Looks mostly right; caveats: the exploded view is weak, the lip has
no corners (the boss notches cut it through), the heatsink at 100°C sits 4mm under the PETG lid (the lid's local
temperature is not modelled), and a buck converter would be the better design.
