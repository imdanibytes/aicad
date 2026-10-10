# REPORT: a motorised focus stage for a USB microscope (D1 probe)

*The probe agent was refused writing this file, so it returned the report as text; the controller saved it here (2026-10-10), condensed but faithful. The model is `parts/stage.py` (assembly) with `frame.py`, `motor_plate.py`, `carriage.py`, `cover.py`, `base_plate.py`, `bought.py`, `dims.py`; outputs in `out/`.*

**Summary.**
- **Builds:** `ok — 153 checks passed`: 0 failures, 2 allowed warnings (carriage) and 3 infos.
- **`aicad test`:** passes all 7 parts.
- **The checks bite:** at `-o travel=70mm` exactly two driver-room checks fail, as they should.
- **Build time:** 3.3s cold, 0.7s cached.
- **Effort:** about 90 tool calls, about 50 of them aicad.
- **Sources:** nothing was looked up outside aicad; every bought-in size not in aicad came from memory.

## 1. What I built

Five printed PETG pieces plus bought-in parts.

| piece | what |
|---|---|
| base plate | 124 x 136 x 6. Four hex M3 nut traps cut from the top. 80mm of plate in front of the frame. |
| frame | Foot with two wings (4 M3 holes). 20mm pedestal with blind press seats for the rods and an 8.4mm guide for the lead screw's free end. 175mm spine, 10mm thick. Four board standoffs with M3 inserts on the back, two cover inserts, two inserts on top for the motor plate. |
| motor plate | 72 x 54 x 8. Made to the `nema_motor` card (`follows`). Counterbored from below. Rod holes and two M3 holes to the spine. |
| carriage | Two housings, each with two pressed LM8UU pockets and a shoulder. A 16mm web carries the brass flange nut, flange under the web so the weight bears on it. A 4.5mm-wall split ring for the 32mm tube, with an M4 hole and a captive-nut slot. |
| cover | Open box over the 40 x 30 board. Vent slots, a cable notch, full-height screw tabs with M3x25 into the spine's inserts. |

**Bought in** (modelled, `process = "none"`): NEMA 17, coupler, Tr8x2 lead screw (a plain cylinder), flange nut, two rods, four LM8UU, the board, a 32mm tube dummy. Driver and hex-key room, and the carriage's swept envelope, are `Tool` bodies.

**Layout:**
- The motor sits on top, shaft down to the coupler.
- The lead screw (z 6–156) runs down to the pedestal guide.
- The carriage runs between the pedestal top (z 20) and the coupler bottom (z 148).
- `travel` goes from 0 to 70mm.

**Verified:**
- min_wall, the card's rules, insert walls of 1.6mm or more.
- 33 `no_interference` pairs.
- The whole stroke, via a swept envelope `Tool`.
- Free height: 128mm against 52 + 70 + 4.
- `screw_fits` for the plate, board, nut-flange and cover screws.
- A driver-room check for every screw against every part.

**Measured:**
- The stroke is 70mm built in, 73mm available (60mm asked).
- Bores and seats:
  - tube 32.25
  - LM8UU pockets 15.1
  - rod seats 8.1 (press)
  - plate rod holes 8.4
  - nut body bore 10.6
- Mass about 525g of PETG.

**Assembly order:**
1. The carriage onto the rods from above.
2. The rods through the plate into the pedestal.
3. The lead screw up from below.
4. The coupler.

**Weak points:**
- The LM8UUs are press-fit only, with no retention.
- The rods are glued.
- The 4.5mm clamp ring may crack.
- The lead screw's free end sits in a loose hole.
- No end stops.
- No wiring.
- Tipping not computed.

## 2. Stuck points

1. **Bought-in parts the catalog lacks (the biggest).**
   - LM8UU, the T8 brass flange nut, the flexible coupler, 8mm rods, a motor body length, an M4 thumb screw: all recalled from memory and marked in `dims.py`.
   - `aicad catalog LM8UU`, `tr8`, `lead`, `rod`, `flange` and `coupler` all say "no catalog item matches".
   - The catalog prints "your own:" lines for Bolt and Insert only, not Bearing.
2. **No nut-trap or captive-nut helper.**
   - Hex pockets and a drop-in slot drawn by hand, with the play (0.4) and depth (nut + 0.6) chosen by hand.
   - `screw_fits` can't take a nut trap, so the screw lengths were plain `check()`s.
3. **No screwdriver or hex-key reach check.**
   - Built from `Tool` cylinders per access direction plus `no_interference` against every part.
   - `opening-too-small`'s sweep has no length limit.
   - Would help: `reach(screw, driver="hex 2.5", room=40mm)`.
4. **No prismatic joint or stroke.**
   - A `travel` param, `-o travel=` builds at each end, a hand-made swept-box `Tool` and a `gap()`.
   - Would help: `Slide(carriage, along=+z, range=…)` with a swept check, as `mech.turns` is for gears.
5. **No lead-screw kit.** The nut, its flange and holes modelled and placed by hand. `thread.trapezoidal("Tr8x2")` exists but there's no bought-in lead screw with its nut.
6. **Load path.** Reasoned by hand that the carriage would hang from four printed M3 screws in tension, so the nut was flipped under the web. No lint reads that, and `mounting-and-bracing` is about shelves.
7. **Face and pattern addressing cost about 8 rebuilds:**
   - `Holes.through(<datum>)` is refused;
   - a face split by a later union is refused (`reference-cardinality`);
   - an absolute `xyz` on a pattern of faces is refused (`bad-point`);
   - `at_each([xyz(..., z=…)])` refuses a z (use `Pose`);
   - `screw_fits` wants exactly one through hole per into hole.

   The messages named fixes, but the rules are scattered. Would help: `aicad help addressing`.
8. **Horizontal insert holes silently become teardrops.** This thinned a wall to 1.44mm and failed the insert-wall check. The failure text suggested moving the hole; the real fix was `teardrop=False`. A boss standing out of an upright wall also overhangs, so a pointed boss was drawn by hand.
9. **Hand arithmetic for the vertical stack:**
   - lead-screw length against coupler engagement and shaft length;
   - rod length (173);
   - travel capacity.

   `Stack` was not used because the layers belong to different parts. Also by hand: the nut's holes at (±5.657, ±5.657), the slot depth, the bearing pocket (24.4 for a 24mm LM8UU) and the shoulder.
10. **Linear bearing pocket and retention.** `hole.bore(Bearing)` assumes a ball bearing, so `Bearing("LM8UU", 8, 15, 24)` was declared by hand. Nothing says how an LM8UU is retained.
11. **The board's hole pattern** wasn't given. Assumed 33 x 23 (M3, 3.5 in) and 10mm components.
12. **Reading source to learn names** (`__init__.py`, the catalog's fields, `process.py`): no brass material, and no `aicad help api` or `help materials`.
13. **Smaller friction:**
    - `aicad test` needs one main part per file, so `bought.py` needed `__main_part__`.
    - `--no-skills` still prints the cards block.
    - `card-available` for NEMA 17 fires on every file whose docstring says "NEMA 17".
    - `unused-port` infos nag.
    - Overhang lints on short bridges (3.5mm, 2.4mm) have no span rule, so they were allowed by hand.
14. **Process:**
    - a stray python process (PID 88829, not aicad's) was using 100% CPU;
    - the very first build timed out at 120s, then took 0.7s.

## 3. Commands that failed

1. The first `aicad build parts/bought.py:Motor` timed out at 120s, and later took 0.7s.
2. `aicad catalog` with no argument; `aicad catalog LM8UU` (and `tr8`, `lead`, `rod`, `flange`, `coupler`): no match.
3. `aicad card NEMA` (the card is `nema_motor`).
4. `measure "motor.shaft.bbox"`: bbox is a property of parts.
5. Build errors while developing, each fixed:
   - `duplicate-name` (twice);
   - `reference-cardinality … consumed by 'motor.pilot'` (a box on a face hangs);
   - `unknown-role Extrude has no face 'back'`;
   - `reference-cardinality frame.foot.top … split by 'frame.pedestal'`;
   - `bad-feature-args expected a face … got <Datum>`;
   - `insert wall 1.44mm < 1.6mm` (teardrop);
   - `bad-point … each face of a pattern has its own (u, v)` (twice);
   - `invalid-solid does not touch the body`;
   - the card's rule: centre 5mm from the pilot's;
   - `ambiguous-joint … turn=0deg or turn=180deg`;
   - `bad-point … 10mm off stage.origin's plane` (`at_each` takes no z);
   - `no_interference(coupler, motor)` 39.3mm³ (shaft length counted from the boss);
   - `no_interference(cover, frame)` 0.25mm³ (a teardrop standoff tip);
   - `gap()` needs a child's port;
   - `screw_fits … each screw needs one of each`;
   - driver room: the thumb screw's knob was blocked by the ring.
6. `aicad test`: `ambiguous-part` on `bought.py`.

## 4. Renders and exports

- **Renders:** the stage at travel 0 (iso, front, right, back, top) and at 70mm (`travel70/`).
- **Section:** at x = 0.
- **Print poses:** each printed piece (`print-pose/`).
- **STEP:** `stage.step`.
- **Print files:** `export --each` STLs in `out/print/` for the base, frame, plate, carriage and cover, each on its bed face. Bought-in parts are skipped.

**Bought-in dimensions used:**

| dimension | value | source |
|---|---|---|
| NEMA 17 flange, square, pilot, shaft, tapped depth | 42.3, 31, 22 x 2, 5, 4.5 | `nema_motor` card |
| NEMA 17 body length; shaft length | 40; 24 | memory |
| flexible coupler | Ø19 x 25, 5 and 8 bores, two set screws | memory |
| lead screw | Tr8x2, 8 x 150 | given |
| coupler engagement | 8 (screw), 14 (shaft) | assumed |
| brass flange nut | body Ø10.2, 15 overall, flange 22 x 3.5, 4 x Ø3.4 on a 16mm circle | memory |
| rods | Ø8 (given), 173 long (computed) | |
| LM8UU | 8 x 15 x 24 | memory |
| M3/M4 screws, nuts, inserts | | aicad catalog |
| M4 thumb screw | knob radius 8, about M4x25 | assumed |
| board | 40 x 30 (given), pattern and component height assumed | |
| brass and FR4 density | 8.5 and 1.85 | memory |
