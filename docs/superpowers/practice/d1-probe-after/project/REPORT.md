# REPORT: a motorised focus stage for a USB microscope (D1 after-probe)

*The probe agent was refused writing this file, so it returned the report as text; the controller saved it here (2026-10-10), condensed but faithful. The model is `parts/stage.py` (assembly `Stage`, which also holds `BasePlate`) with `frame.py`, `plate.py`, `carriage.py`, `board.py`, `microscope.py`; outputs in `out/`. Brief: `../BRIEF.md` (the D1 probe's, unchanged).*

**Summary.**
- **Builds:** `ok — 32 checks passed`, 0 failures. 10 `potential-overhang` warnings, each allowed on its own feature with a reason: 4 standoff stubs, 4 nut-pilot roofs, 2 lower-pocket lips.
- **`aicad test`:** `ok — 6 parts passed`.
- **Build time:** 17.2s cold (`.aicad` removed), 0.8s cached. No command took 2 minutes; the longest, `compare`, took 7s.
- **Effort:** about 60 tool calls, about 45 of them aicad. About 15 builds and measures, about 10 help/skill/catalog reads.
- **Sources:**
  - nothing was read under `src/` or the tests;
  - `examples/stage` was read by path, because `building-mechanisms` names it as its reference;
  - `aicad skill building-mechanisms --example` prints only the `slide` example.

## 1. What I built

Five printed PETG parts and bought-in parts placed from `aicad.parts`.

| part | what |
|---|---|
| Frame | 130 x 120 x 8 foot and a 100 x 10 x 175 spine. The foot holds the rods' lower ends (left pressed, right sliding) and the lead screw's loose guide. Four M3 down to the base plate, four 3mm pilot standoffs for the board, two inserts for the cover, two for the motor plate. |
| MotorPlate | Follows the `nema_motor` card. Pilot through, four counterbored M3x8 into the motor's 4.5mm threads, rods in slide bores, two M3 down into the spine. |
| Carriage | 72 x 24 x 52. Four LM8UU in shouldered press pockets (two per rod, each 28mm, a 4mm lip between). The T8 flange nut under it, body up through, four M3 into pilots. In front, a 40 x 62 x 52 clamp block: a 32.4mm bore (measured), a 1.5mm slit, an M4x35 thumb screw across the slit into a captive M4 nut dropped in through a top slot. |
| BasePlate | 140 x 130 x 6, four top-loaded M3 nut traps. |
| Cover | 64 x 44 x 13.5 shell over the 40 x 30 board, two M3x20 through bosses into inserts in the spine's back. |

**Bought in, placed:**
- `Nema(17, 40mm)`, `Coupler(5mm, 8mm)`, `LeadScrew("Tr8x2", 150mm)` (z 6–156), two `Rod(8mm)`, four `LinearBearing("LM8UU")`, `FlangeNut("T8")`.
- Assumed: a 40 x 30 x 1.6 FR4 board (34 x 24 M3 holes, 6mm of components) and a 32 x 100mm tube.

**Travel:** 70mm (carriage z 16–86, measured). `mech.turns` proves it over the slide's whole range with the microscope carried. `aicad compare` passes both ends.

**Check items** (answered in the docstrings):
- **As built:** bought-in, guide-rods, bearing-retention, lead-screw, motor-mount, stroke, nut-traps, load-path. That is shouldered pockets, one rod pressed and one sliding, the screw fixed at the coupler only, the card-made plate, `turns` over 0–70mm, and the flange under the carriage.
- **reach** passes for:
  - the foot, spine and cover screws;
  - the coupler's set screws, with the carriage lowered;
  - the thumb screw, with `thumb_screw(20mm)`;
  - the motor screws, with the carriage lowered and `hex_key(room=18mm)`, since the tube blocks a long key;
  - the flange nut's screws, with the carriage at the top and `ball_key(room=35mm)`.
- The board's screws are reached with the cover off.
- **fdm:** a 0.4mm bed chamfer on the foot, base and cover, but none on the carriage (stated).

## 2. Stuck points

1. **A slotted nut trap in the clamp wall.**
   - A slotted `nut_trap` without `depth=` gives `hole-through-everything`.
   - The 0.85mm wall behind it failed `min_wall`, so the screw moved 5mm and got a `depth=`.
   - Would help: `help holes` saying a slot trap beside another cut needs `depth=`, and giving the hex's across-corners width (8.4mm).
2. **The cover's M3 into the spine's inserts.** `screw_fits` said M3x20 engages 4.0mm and M3x25 bottoms out, so the cover became 13.5mm and the standoffs 3mm. Would help: a housing-electronics note on insert depth against stock screw lengths, for an insert in a wall.
3. **Reach on the flange nut's M3.**
   - Tried, in turn: `hex_key`, `ball_key()`, and `room=18`, `25` and `35mm`. Only `room=35mm` passed.
   - Would help: docs saying what `room` means (where on the arm you grip the key), and a failure listing the `room`/tilt combinations that clear.
4. **A `Slide` pose moves only `carried=`.** The microscope was left out, so reach "at carriage 0" was blocked by an unmoved tube. Would help: a warning, or a skill line, for a part placed from the carriage that isn't in `carried`. `turns` then caught a real fault: the tube hit the motor plate at +49mm, so the clamp moved 14mm forward.
5. **A carriage bed chamfer.**
   - `Chamfer(edges_of=[a.bottom, b.bottom])` is refused, because it takes one face.
   - A chamfer before `Shell` makes the shell fail with `no-effect ... did not hollow`, which doesn't point at the chamfer.
6. **The thumb screw's `screw_fits`.** Both holes are on the carriage, so it is refused ("both are stage.carriage's"), and `catalog "m4 thumb"` finds nothing. A hand `check()` was written instead.
7. **M3 pilot standoffs on the upright spine.**
   - The pilot wall needs a 5.92mm boss, but the round-top limit is 5mm, so the stubs carry `allow("potential-overhang")`.
   - Would help: the lint naming the conflict and the alternatives (a cone under the stub, or an allow).
8. **`joint(frame.board, pcb.mount)`** gives `ambiguous-joint ... turn=0deg or turn=180deg`. The turn was guessed, then checked by bbox. Would help: saying which turn gives which orientation.

## 3. Commands that failed

- **Builds while iterating:**
  - min_wall 0.85mm (clamp);
  - `ambiguous-joint` (board);
  - `pilot wall 1.14mm < 1.5mm` (standoffs);
  - `screw_fits(M3x20) engages only 4.0mm` (cover);
  - `screw_fits(M4x40)` refused, because both holes are on one part;
  - `reach(plate.motor_screws)`, blocked by the microscope;
  - `reach(nut.holes)`, blocked by the base, then the foot, then the lead screw;
  - `turns(screw, carriage)`: the microscope touches the plate at +49mm (genuine);
  - `no-effect shell ... did not hollow` (chamfer before Shell);
  - `Chamfer(edges_of=[...])` gives `bad-feature-args`.
- **`aicad measure`:**
  - `"stage.frame.guide.bbox"` gives `not-measurable`, because a face set needs `bbox(...)`;
  - `measure` after a failed build gives `not-measurable` (the build failed).
- **`aicad catalog`:** `"m4 thumb"` and `pg` find no match.
- **Not aicad:** a BSD `sed -i` error, and a stray `cat` waiting on stdin.

## 4. Renders and exports

All in `out/`:
- **Renders:** iso front and back, front, right, `travel70/` iso, and carriage iso and top.
- **Compare:** `compare/compare.png` and `.md`, 32/32 at both ends.
- **STEP:** `stage.step`.
- **Print files:** `out/print/` holds base, frame, plate, carriage and cover, each in its print pose. Bought-in parts are skipped.
- **Screws:**
  - M3x12 x4 (frame to base nuts);
  - M3x14 x2 (plate to the spine's inserts);
  - M3x8 x4 (motor);
  - M3x10 x4 (nut to carriage);
  - M3x8 x4 (board);
  - M3x20 x2 (cover);
  - an M4x35 thumb screw and an M4 nut.
