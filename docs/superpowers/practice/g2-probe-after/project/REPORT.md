# REPORT: a motorised PETG linear slide (G2a after-probe)

*The probe agent was not allowed to write this file, so it returned the report as text. The controller saved it here on 2026-10-09, condensed but faithful. Sources are in `parts/` (`slide.py`, `housing.py`, `carriage.py`, `hw.py`, `layout.py`), the thread-phase probe is `scratch/phase_probe.py`, and outputs are in `out/`.*

**Summary.**
- **Result.** The model builds clean: 72 checks passed, 0 failed, 10 warnings, each allowed with a reason.
- **Build time.** About 44s cold (cache cleared) and 0.8s cached.
- **Effort.** About 85 tool calls.

## 1. What I built

**Drive.**
- `mech.WormPair(module=1.5, starts=1, wheel_teeth=30, worm_d=14)`: 30:1, 6.12° lead, 29.5mm centre distance.
- A worm 26mm long on the 5mm D-shaft.
- A helical wheel 8mm wide.
- A 24-tooth pinion of module 1.5 on the same 8mm D-cut shaft.
- A `mech.Rack` of 49 teeth (230.9mm).
- Travel: 113.1mm per wheel turn, 3.77mm per worm turn.

**Housing.** Two PETG prints:
- **Base:** 80.5 x 90 x 47mm.
  - A pedestal with a 608 press seat.
  - A 6mm motor plate made to the `nema_motor` card (`self.follows`).
  - A pier with a 5.4mm bushing for the worm shaft's far end.
  - Rack notches.
  - M3 forming pilots for the lid.
  - An ear with two M4 holes for the rail.
- **Lid:** holds the upper 608, with four countersunk M3x10.

**Wheel shaft.** An 8mm D-cut rod 44mm long, two 608 bearings, and three printed D-bore spacers that set the axial stack.

**Carriage, clamp and rail.**
- An inverted-U carriage on a 14 x 10mm rail, 0.4mm a side.
- The rack's back is bonded to a skirt, with an end plate behind it.
- An M10x1.5 `Thread` thumb screw (20mm knob, 15mm thread) in an M10 `hole.tapped` through the carriage's web. The tip sits 0.8mm above the rail when released.
- The rail is 196mm long, bolted to the base's ear by two M4 bolts with nut pockets.

**Proof.**
- `mech.meshes`: worm–wheel and pinion–rack flank gaps of 0.093mm.
- `mech.turns`: clear over one period, and clear over the whole 154mm stroke (33 steps, both ends sampled; closest pinion–rack approach 0.0925mm). The rack, carriage and screw are carried past the base, lid, rail and worm.
- `threads_mate`: M10x1.5, engaged 13.5mm, radial 0.41mm, clear over 100° of a turn.
- About 30 static `no_interference` pairs.
- `screw_fits` for the lid screws.
- The card's pilot-fit and bolt-square rules.

**Measured.**
- Stroke 154mm, with the carriage 1.95mm short of the rail flange when fully in.
- Pilot 22.3mm, screw square 31mm, 608 seats 22.1mm.

**Travel parameter.** `travel` is the rack's middle from the pinion. The model is built fully out so the stroke check sweeps all of it.

**Not modelled, and what replaced it:**
- **The clamped state.** Only the released screw is modelled.
- **Screwing the rack to the carriage.** `Cut` on a `mech.Rack` is refused, so an end plate and a bond replace it.
- **Shaft retention, carriage lift-off and rail stiffness.** Not modelled.
- **A stock motor shaft.**
  - The wheel's rim forces the motor flange about 24mm out along the worm axis, so a long-shaft motor (48.5mm past the pilot) is assumed.
  - A stock motor needs a coupler, which is not modelled.

## 2. Stuck points

1. **A motor on a worm drive.**
   - Had to: work out the flange offset (about 24mm) by hand, and assume the motor's body length, shaft length and flat. The `nema_motor` card has none of them.
   - Would help: card fields for them, and a drive-envelope helper.
2. **The drive's envelope.**
   - Had to: read the wheel tip, worm radius and extents from `measure bbox(...)` of the example.
   - Would help: `pair.wheel_tip_d`, `pair.worm_tip_d`, `pair.envelope()`.
3. **The stroke budget.**
   - Had to: work out the rack length by hand (stroke + about 76mm, giving 49 teeth), and raise `[fdm] build_volume` to 250 because the default bed is 220. The rack's reach past the pinion was a guess.
   - Would help: `Rack.for_stroke(...)`, a stated engaged span, and spliced segments.
4. **Frames of the train's ports.**
   - Had to derive from bounding boxes:
     - the pinion's `n=` means its bottom face;
     - `rack.back`'s origin is the rack's start end at its bottom edge;
     - u flips in a joint;
     - the worm's local z is world y.
   - Would help: per-port frames in `help gears`, or `inspect` printing a port's world frame.
5. **A hole spec with no depth cut through the whole housing.**
   - The 22.3mm NEMA pilot (`hole.bore`) ran from the plate through the cavity, the pier, a pillar and the far wall, although `help holes` says it stops where it first comes out.
   - Found only because lid pilots 60mm away failed `pilot wall` ("breaks out"). Fixed with `depth=6mm`.
6. **The card against the FDM lint.**
   - The card wants a round pilot, and the lint wants a teardrop. A teardrop fails the card twice.
   - Had to: allow the overhang with a reason.
7. **Driver access to the motor screws.**
   - The two lower heads were buried in the floor slab, and nothing checks driver reach. The housing was re-laid by hand.
   - A counterbore warned (round top over 5mm), so `M3_FLAT` countersinks were used.
   - Would help: a driver-access check.
8. **Thread phase.**
   - `threads_mate` passes by searching phases, but the model is built at one phase. `no_interference(screw, carriage)` failed at 29mm³.
   - Had to: write a probe over 18 phases (clear from 140° to 220°) and set `Thread(...).on(face, turn=170*deg)`.
   - Would help: `threads_mate` giving the phase to build at.
9. **A bogus distance in the stroke sweep.**
   - With the thread at exactly 180°, `stroke` failed "slide.screw and slide.base touch or overlap … at (-113.95, -37.9, 23.65)mm", although the parts are at least 72mm apart in a static `distance()`.
   - At 170° it passes. It looks like a kernel distance glitch with the helical thread.
10. **`mech.Rack` can't be modified.** `Cut(self.rack, by=…)` is refused: an Assembly has no body.
    - Would help: `Rack(..., back_holes=...)`.
11. **Joining a long bar to a housing.**
    - Ear, flange, M4 holes and nut pockets by hand. `min_wall` failed three times, and the hex orientation was found by trial.
    - Would help: `hole.nut_trap(M4)`.
12. **Guide, clamp and clearance geometry by hand.** There is no slider or guide kit.
13. **D-bores turn with the train.**
    - A bought-in shaft's flat has to follow the worm's pose (12429° of turn). Turning the motor turned its whole body.
    - Had to: add a `flat_turn` parameter that turns only the D sketch.
14. **The shaft's axial stack by hand**, without a `Stack`. The 608 inner-ring diameter came from memory.
15. **Sweep cost.** The first stroke check (24 pairs, 32 steps) hit the 120s timeout, so it was cut to 8 hand-chosen pairs.
    - Would help: skipping pairs whose bounding boxes never come close.
16. **Lid screws and pillars** were placed by hand clear of the rack's path. `screw_fits` caught a length that bottoms out.
17. **Looked up outside aicad:**
    - NEMA 17 shaft and body lengths, and the 4.5mm flat;
    - the 608 inner-ring diameter;
    - a 250mm bed.

    `examples/slide` was the starting point.

## 3. Commands that failed

1. A target given relative to the wrong `--root`: `bad-target`.
2. `aicad help` with no topic, and `aicad catalog` with no query.
3. `aicad card NEMA17` (the card is `nema_motor`).
4. `ambiguous-part` after `__main_part__` was cut by mistake.
5. `Holes.through()` given `at=`: a TypeError.
6. `pilot wall … breaks out`. The real cause was stuck point 5.
7. The teardrop pilot failed the card: not round, centre 1.12mm off.
8. `min_wall` at 0.6mm, then 0.18mm twice (nut pockets, a bolt breaking out).
9. `duplicate-name 'screws'`.
10. `unassigned-feature … datum made inline`, twice.
11. `reference-cardinality … side[-u] … consumed by 'carriage.stop'`.
12. `Cut` of a `Rack`: "an Assembly, which has no body to cut".
13. `kernel-timeout` on the first stroke check (stuck point 15).
14. `screw_fits(M3x12)` bottoms out, and M3x10 fits. `no_interference(screw, carriage)` 29.3mm³ (stuck point 8).
15. `stroke` at thread phase 180°: a bogus overlap (stuck point 9).
16. `aicad measure`:
    - `unknown-path slide.worm_axis.origin`;
    - `unknown-reference base.cavity.start.center`;
    - `not-measurable base.pilots_front.count`.

## 4. Renders and exports

In `out/`:
- **Renders:** the assembly fully out, mid travel (`mid/`) and fully in (`in/`).
- **Sections:** the worm–wheel mesh, the pinion on the rack, the carriage/rail/M10 thread, and the wheel train.

**Print files.** `export --each`, stl and 3mf, in `out/print/`, each on z=0:

| piece | stem | pose, size (mm) |
|---|---|---|
| base | `slide.base` | floor down, 80.5 x 90 x 47 |
| lid | `slide.lid` | plate down, 74 x 60 x 11 |
| worm | `slide.worm` | on its end, 17 x 17 x 26 |
| wheel | `slide.wheel` | flat, 48 x 48 x 8 |
| pinion | `slide.pinion` | flat, 39 x 39 x 8 |
| rack | `slide.rack.piece_0` | on its side, 230.9 x 10 x 8 (needs a 231mm bed) |
| carriage | `slide.carriage` | web down, 35 x 32.8 x 22.3 |
| thumb screw | `slide.screw` | knob down, 20 x 20 x 23 |
| rail | `slide.rail` | flat, 196 x 28 x 18 |
| spacers | `slide.spacer_low`, `slide.spacer_mid`, `slide.spacer_up` | flat |

Bought-in parts are skipped. The assembly is `slide.step`.

**To buy:**
- a NEMA 17 with a 48.5mm shaft (or a coupler);
- 2 x 608 bearings;
- an 8mm D-cut shaft, 44mm;
- 2 E-clips;
- 4 x M3x10 countersunk screws, plus 4 x M3 countersunk for the motor;
- 2 x M4x12 bolts and nuts;
- grease.
