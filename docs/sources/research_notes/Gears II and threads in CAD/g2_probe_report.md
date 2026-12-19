# REPORT: a motorised PETG linear slide (G2 probe)

*The probe agent was not allowed to write this file, so it returned the report as text. The controller saved it here on 2026-10-09, condensed but faithful. The model is in `parts/` (entry point `parts/slide.py`); outputs are in `out/`.*

**Summary.**
- **Result.** The model builds `ok` with 65 checks passed, 0 failed and no unallowed warnings, at slide 0, 100 and 150mm.
- **Gear gaps.** Worm–wheel gap 0.09–0.115mm. Pinion–rack gap 0.093–0.094mm. Both are stable across positions and a full worm revolution.
- **Effort.** About 125 tool calls.
- **Build time.** 94s cold, 28s at a new `slide` value with the part cache warm, 0.8s fully cached.
- **Assumption.** `[fdm] build_volume` 250 x 210 x 210 was added; the brief gave no bed.

## 1. What I built

| piece | class | what |
|---|---|---|
| Worm | `gears.Worm` | Single start, right hand, axial module 1.5mm, lead 4.712mm, pitch diameter 14mm (tip 17, root 10.25), 20° flanks. Four turns on a 10.25mm neck, with a blind D-bore for the 5mm D-shaft. Prints standing on its neck. |
| Wheel and pinion | `gears.Cluster` | One piece. A 30-tooth wheel (module 1.5mm, 45mm pitch), teeth twisted 2.18° to follow the worm's 6.1° lead, under a 45° cone. Then a 24-tooth pinion (36mm pitch, 10mm wide). 8.4mm bore on a fixed 8mm steel rod. |
| Rack | `gears.Rack` | 10 x 10mm bar, 214mm long, 36 teeth of module 1.5mm, two counterbored M3 holes into the carriage. |
| Housing | `housing.Housing` | Floor, walls, an axle pedestal, four lid posts with M3 inserts, inserts for the motor plate, two countersunk holes to the rail, and rack notches. |
| Motor plate | `housing.MotorPlate` | The 4mm -y wall, made to the `nema_motor` card (round 22.3mm pilot, 31mm screw square). Printed flat on its motor face. |
| Lid | `housing.Lid` | 5mm plate, four countersunk M3, a blind hole for the axle's top. |
| Rail | `slide_parts.Rail` | 217mm dovetail on a 40mm base, 45° undercut, plus an end block bolted to the housing. |
| Carriage | `slide_parts.Carriage` | 52mm, hooks under the dovetail with 0.3mm a side. Inserts for the rack, an M10 nut pocket, a screw hole. |
| Thumb screw | `slide_parts.ThumbScrew` | 30mm fluted knob, M10 x 1.5 shank 15mm long (major diameter 9.8mm). |
| Nut | `slide_parts.Nut` | 17mm hex, 8mm thick, M10 x 1.5 internal thread. |
| Bought in | `hardware.py` | NEMA 17 body, its 5mm D-shaft, the 8mm axle. |

**Drive.**
- 30:1 from worm to wheel.
- One wheel turn moves the carriage 113mm, so 150mm of travel is 1.33 wheel turns, or 40 worm turns.
- One `slide` parameter moves the carriage and turns the wheel (6° + slide/18mm) and the worm (-30 x that).

**Proof that it meshes and travels.**
- 36 `no_interference` pairs pass at slide 0, 100 and 150.
- `screw_fits` passes for the rail, lid, motor plate and rack screws.
- A `gap` keeps the carriage clear of the rail's end.
- Gap distances measured by hand with `aicad measure`:

  | slide | worm–wheel | pinion–rack |
  |---|---|---|
  | 0 | 0.115 | 0.094 |
  | 20 | 0.090 | 0.093 |
  | 75 | 0.097 | 0.094 |
  | 149 | 0.095 | 0.093 |
  | 150 | 0.089 | 0.094 |

  Over one worm revolution, the worm–wheel gap stayed between 0.100 and 0.112mm.
- The build itself holds `no_interference` at one position only.

**Not modelled, and what replaced it.**
- **Threads and the worm.** One twisted `Loft` per turn (6–8 sections), fused together. This is a spline through sections, not an exact helix.
- **The worm wheel.** A straight involute wheel with the lead twist applied, giving point contact. This is fine for a hand-turned slide, not for a rated drive.
- **608 bearings.** Replaced by a plain bore on a fixed rod (stuck point 8).
- **Not modelled at all:** torque, load, wear and self-locking. Motor lengths are typical values. Fasteners are holes plus `screw_fits`, not bodies.

## 2. Stuck points

1. **Worm gear.**
   - Had to work out by hand:
     - the lead (π·m), pitch diameter 14, and tip and root radii;
     - flank thickness at each radius;
     - centre distance 29.5mm, lead angle 6.1°, wheel twist 2.18°;
     - the helical sweep, as a loft of rotated sections with a self-derived outline.
   - `help gears` covers only spur, internal and planetary gears.
   - Would help: `mech.Worm` / `mech.WormWheel` with centre distance, lead angle and phase, plus a helix or twisted-extrude feature.
2. **Threads.**
   - Had to:
     - define `M10` as a `Bolt`;
     - derive a 60° profile (depth 0.7, crest 0.25, root flat 0.44) and a nut void (0.25 radial, 0.15 axial);
     - fix an `invalid-sketch` caused by a section spanning more than 360°;
     - compute the screw's phase so the helix meets the nut's void.
   - The skills say "aicad has no threads", and `hole.tapped` is refused on FDM.
   - Would help: `Thread(M10, length, internal=...)` with printer allowances, and a check that two threads engage.
3. **Rack.**
   - Had to:
     - draw the tooth outline with `Sketch.path` (π·m/2 minus backlash, tan 20° flanks, datum at the pinion's pitch radius);
     - phase it by hand;
     - size its length from the stroke (214).
   - `mech.Mesh` has no rack.
   - Would help: `mech.Rack`, `Mesh(pinion, rack)` with a `pose_b` that takes rack position against pinion angle, and `meshes()` accepting it.
4. **Kinematics.**
   - Had to work out the signs and ratios of worm, wheel and rack by hand, then confirm them by measuring at several slides.
   - Would help: a gear-train pose helper across worm, spur and rack.
5. **Orienting parts.** Mapping a part's axes onto a frame (`Datum.frame(... normal="+y")` with `.on(frame, turn=)`) is spread across three help topics.
   - Would help: an axis argument on `.at()` or `Pose`.
6. **The NEMA card against FDM.**
   - The card requires a round 22.3mm pilot. A hole that size in a vertical wall needs a teardrop, and then the card's `pilot-fit` rule failed ("not round", centre 1.12mm off), and a failed card rule can't be allowed.
   - Had to split the plate into its own part, printed flat.
   - Would help: the card accepting a teardrop, or an allow for card rules.
7. **No mesh check over a range of positions.**
   - `mech.turns` and `mech.meshes` take only planetary or `Mesh` pairs, and `gap` refuses a part.
   - Had to measure `distance(a, b)` at several `-o slide=` values by hand.
   - Would help: a check that sweeps a parameter through N values and reports the worst gap.
8. **608 bearings.**
   - A 22.1mm pocket printed wheel-down bridges 22mm, and a 45° cone roof is too tall.
   - Would help: a bearing-seat spec with a cone or stepped roof.
9. **Overhangs.**
   - Looped `allow()`s were needed: one loft per turn gives 10 warnings for the screw, 4 for the worm and 6 for the nut.
   - The pinion overhangs its hub by 3.4mm. That was allowed, but it is a real support question.
   - Would help: one allow over a group of features, and a chamfer under gear teeth.
10. **Looked up or assumed:**
    - NEMA 17 lengths (40 and 24mm);
    - shaft flat 4.5;
    - M10 nut 17 AF x 8mm (DIN 934);
    - ISO 273 M10 clearances 10.5 / 11 / 12;
    - a 250 x 210 bed.
11. **Fits by hand.** The dovetail clearance (0.3 a side), the gaps around the cluster and carriage, and the rack notches. `fitting-parts` covers holes, not sliding profiles.
    - Would help: a sliding-fit helper and a `Dovetail`.
12. **Build time.**
    - A single 15mm thread loft took 45s (superlinear in the number of sections); one loft per turn took 27s. The first cold build was 94s.
    - Would help: a cheaper helical solid.
13. **Skills' check lists.** Only partly answered in docstrings.

## 3. Commands that failed

1. A target given relative to the wrong root: `bad-target no such file`.
2. `worm.bore.wall` is not a face of an Extrude: `unknown-path`. The message lists the faces start, end, side, side[arc] and side[flat].
3. `no-effect`: a cut ran along the wrong normal. Fixed with `.on(self.core.start)`.
4. `SketchPath.line_to() takes 2 positional arguments but 3 were given`.
5. `bad-hole: teardrop= applies to a hole spec: Holes(22.3mm) is cut round`.
6. `hole.bore(MOTOR.pilot, fit="slide")` failed the card's round-pilot and square-centre rules (24.64 x 22.4mm, centre 1.12mm off).
7. Housing layout attempts:
   - a `no-effect` fuse;
   - "countersink breaks through into empty space";
   - `insert wall 1.48mm < 1.6mm`, four times.
8. Nut sections: `invalid-sketch: path segment flank_b meets segment flank_a`, then a `no-effect` cut.
9. `gap` refused a part. A check named a child's internal face.
10. `no_interference(shaft, motor)` overlapped by 37.2mm³: a solid pilot boss sat where the shaft passes.
11. `screw_fits` found 4 through holes against 1 into hole. Then "M3x8 engages only 4.2mm < 4.7mm; M3x10 engages 6.2mm in the 6.7mm insert hole".
12. `slide.rack.bar.volume`: "volume is a property of parts".
13. Not aicad: a `sleep` loop was blocked, and a 120s tool timeout pushed two builds into the background.

## 4. Renders and exports

Renders are in `out/`:
- the assembly at slide 0 and at 150mm (`slide150/`);
- gear-mesh sections at z = 26.15mm and z = 37mm;
- the clamp section;
- each printed piece in its print pose (`parts/slide.<part>-print-iso.png`).

Check listings: `build-slide-0mm.txt` and `build-slide-150mm.txt`.

Print files from `export --each`, in `out/print/`, each on its bed face at z = 0:

| file | size (mm) |
|---|---|
| `slide.housing.stl` | 73 x 76 x 42.6 |
| `slide.plate.stl` | 84 x 44 x 4 |
| `slide.lid.stl` | 73 x 72 x 5 |
| `slide.cluster.stl` | 48 x 48 x 19.9 |
| `slide.worm.stl` | 17 x 17 x 36.4 |
| `slide.rack.stl` | 214 x 13.4 x 10 |
| `slide.rail.stl` | 217 x 40 x 26 |
| `slide.carriage.stl` | 52 x 34.6 x 27.4 |
| `slide.thumb.stl` | 30 x 30 x 27 |
| `slide.nut.stl` | 17 x 19.6 x 8 |

The motor, shaft and axle are bought in and skipped.
