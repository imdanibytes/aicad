# Blower probe: report

aicad at 2a67f56f. Project: `docs/superpowers/practice/depth-after-blower-probe/project/`. The final `aicad build parts/blower.py` is **ok: 23 checks pass, 0 fail, 2 allowed warnings, 11 info**. `aicad test` is ok and `build_order` passes (5 steps, all verified). It took about 85 tool calls and about 24 minutes of wall time. I did not measure token use for this run.

## 1. What I built

Files: `parts/blower.py` (the `Blower` assembly), `parts/impeller.py` (`Wheel`, `Shroud`) and `parts/housing.py` (`BackHalf`, `FrontHalf`). Two helpers hold the numbers and the sketches: `lib/geom.py` is plain-float geometry and `lib/sketches.py` builds the aicad sketches from it.

**Axes:** the motor's face is at z 0 and its shaft runs along +z. The impeller turns anticlockwise seen from the front. The outlet points +y.

**Parts:**
- **Motor (bought):** `DcMotor("42BLF01")`, a 24V BLDC from aicad's catalogue: 26W, 0.0625N·m at 4000rpm, a Ø5 shaft with a 4.5mm flat, and a NEMA 17 face (Ø22 pilot, M3 holes on a 31mm square).
- **Wheel (printed, disc down):** a 120mm × 2.5mm hub disc and a Ø22 boss with a D-bore (5.25 / 4.75mm, snug). It has 12 backward-curved blades, each a single circular arc 2mm thick from r 32 to r 60. The arc follows Eck's construction from a 30° inlet angle and a 35° outlet angle, giving an arc radius of 60.1mm and a wrap of 51°.
  - Two M3 set screws sit in radial heat-set inserts, opposite each other. The one at +y bears on the shaft's flat; the one at −y balances the brass and steel.
- **Shroud (printed, front face down):** a flat ring from the Ø62 eye to Ø120. It has 1mm blade-shaped grooves (0.15mm play) that take the blade tops, and is glued on with epoxy.
- **Back half (printed, back face down, z 0–12):** the back wall is the motor mount. It follows the `nema_motor` card: the pilot sits in a through bore, and four M3×8 screws go in from inside. It also carries the first 8mm of the spiral and seven lugs with clearance holes.
- **Front half (printed, front face down, z 12–47):** the rest of the spiral, the front wall, and the bell-mouth: a Ø60 throat nozzle reaching to 2mm in front of the shroud, a 4mm round, then a 45° flare out to the face. Its seven lugs have heat-set inserts, joined by seven M3×18 screws.
- **Volute:** an Archimedean spiral from r 66 at 15° (the cut-off, with a 3mm-radius tongue nose) to r 109.7 at 360°. It runs straight into a 40 × 40mm outlet duct (40mm measured both across the duct and along z). The outlet flange plate is 68 × 47mm with four M3 clearance holes on a 56mm pitch.

**Masses (from `aicad measure`):**

| Part | Mass |
|---|---|
| Wheel | 67.4g |
| Shroud | 24.6g |
| Back half | 182.6g |
| Front half | 220.6g |
| Motor | 299.6g |
| **Whole blower** | **794.8g** |

The largest printed part's box is 221 × 206mm, which fits the 250 × 250mm bed.

**Checks:**

| Check | Result |
|---|---|
| `turns(wheel)`: `mech.Spin` about `motor.shaft`, `symmetry=12`, the shroud carried | The whole turn is clear by the revolved envelope. Closest pair: the shroud to the bell-mouth nozzle, 1.96mm. |
| `tip to the scroll (back)` / `(front)` | 6mm each |
| `tip to the cut-off` / `shroud to the cut-off` | 5.98mm each (the brief asks ≥1.5mm) |
| `screw_fits(M3x8)` into the motor's taps | 4.0mm engaged of 4.5mm |
| `screw_fits(M3x18)` into the front inserts | 6.0mm engaged of 6.7mm |
| Insert walls | 3.09mm in the lugs, 1.68mm in the hub (≥1.6mm needed) |
| `reach(wheel.set, wheel.set2)` | Passes with a ball-end key tilted 25° toward +z, with the front half and the shroud off |
| `nema_motor` card rules | Pilot hole and screw square both pass |
| `drives(motor)` | 1.02× margin. The load is my own fan-law estimate: 0.041N·m at 4000rpm (ψ 1.0, φ 0.15, 50% efficiency). |
| Balance (my own `check()`) | The impeller's centre of mass is 2.4µm off the axis. ISO 21940-11 grade G6.3 allows 15µm at 4000rpm. |
| `min_wall` | Thinnest: 2.84mm (back), 3mm (front), 2.48mm (wheel), 1.5mm (shroud) |
| `max_overhang` | 45° at most on every printed part, each in its declared print direction |
| `build_order` | Back half, motor, wheel (set screws), shroud (glued in place), front half |

The fab pack is in `exports/fab/`: BOM, STL and 3MF files, drawings, build order and the exploded view. The STEP is `exports/blower.step`.

## 2. Geometry I got wrong first

1. **Motor screw holes drilled from the wrong face.** I drilled them through the back wall's outer face, but the screws go in from inside the volute. `screw_fits` failed on the first build: "face opposite ways … drill one of them from its part's other face". I fixed it by drilling from a datum at the wall's inner face.
2. **Pilot recess with a ceiling.** I first made the motor's pilot a 2.2mm blind recess in the bed face, so its ceiling was a 22mm bridge (`potential-overhang` on `pilot.end`). I replaced it with one through bore of the pilot's size.
3. **Front half and shroud linted upside down.** I had not set `print_direction`, so the lint read them as printing +z up. The nozzle tip, the volute's ceiling and the insert floors all showed as overhangs, which was wrong. Setting `print_direction = (0, 0, -1)` cleared them; the lint showed this on the first build.
4. **Blade tips clashing with their grooves.** The tips overlapped the shroud's grooves by 0.34mm³ (`parts-overlap`, 12 pieces at r ≈ 59). The groove grown by 0.15mm still ended on the same r = 60 chord. I ran the grooves out past the rim instead.
5. **Set screw that could not reach the shaft.** My first hub had only the insert's blind hole, which ends at r 4.3. That left about 2mm of plastic between the screw and the flat at r 2.0. No check caught this: I found it reasoning about the depths after the first green build. I added a clearance hole from the insert's floor to the bore. My first try at that hole, from the boss's surface with `depth=`, gave `cut-second-wall`; starting it on a datum at the insert floor fixed it.
6. **Set screw unreachable through the blades.** A straight radial key hits the blades, because each blade wraps 51° against a 30° pitch, so there is no radial gap. `reach` showed this: "overlaps wheel by 20.9mm³ … blades[3], blades[4]". I raised the set screws to z 24 near the boss's front, so a ball-end key tilted out of the eye clears the blades. This also changed the build order: the shroud is now glued on after the set screws are tightened.
7. **Balance with the hardware left out.** The bare model's centre of mass was 10.7µm off the axis, which passes. But the brass insert and steel set screw, which aicad does not weigh, add about 5 g·mm, roughly 50µm. That fails G6.3, and I only saw it by working it out by hand. I added the second, opposite set screw and insert.
8. **Lug placement.** The first lugs hung on a 0.5mm neck off the wall (I saw this in the top render). I moved their centres in to 5.2mm from the air.

## 3. Stuck points (by cost)

1. **`centre_of_mass` and `mass` leave out hardware with no body.** Inserts, set screws and glue are not counted. For a balance check, those masses are what matters, because the rotor is otherwise symmetric. I added their moment by hand inside the `check()`, using typical masses I typed. *What would help:* catalogue masses on inserts and screws, counted at their hole's placement.
2. **No check that a set screw reaches its shaft.** `screw_fits` needs a `through=` hole, and a set screw has none, so I could not show that the M3×8 bears on the flat (mistake 5 went unseen). *What would help:* `screw_fits(set_screw(M3), 8*mm, into=insert, onto=shaft)` with no `through=`.
3. **`reach` cannot model an L-key bent out of the eye.** The usual way a fitter tightens an impeller's set screw is the key's short arm in the screw and the long arm out of the eye. `reach` only models a straight key, or a ball-end key tilted up to 25°. I had to move the screws and change the build order (shroud glued in place) to make it pass. *What would help:* a bent-key tool in `reach`.
4. **No blade or impeller primitive, and no aerodynamic check.** I built the arc blade, the volute spiral, the tongue nose and its offset outline in my own plain-float module (`lib/geom.py`, about 150 lines). That includes solving the nose tangency and the offset by bisection. The fan's operating point (ψ, φ, efficiency) behind `FanLaw` is my estimate: aicad has no fan curve or volute sizing. *What would help:* a `Sketch` offset (for the wall), and a volute or blade helper or recipe.
5. **The skill's bed chamfer fails `max_overhang`.** A 0.4mm `Chamfer` on the bed edge of the spline outline reads 45.06° and fails `max_overhang` at 45°. `Chamfer` takes only equal distances, so I could not tilt it, and I dropped the chamfer with a note. *What would help:* exempt the first layer, or a tolerance on the angle.
6. **No glued-joint vocabulary for printed parts.** The shroud-to-blade bond is only a `step_note` and a `buy`. Nothing checks the glue area or its strength under centrifugal load.
7. **Wider exploded spacing needs a factor, and the legend ignores it.** The default exploded view left the impeller hidden inside the housing; I needed `--explode 4`. The legend then still gives the unscaled travel ("front off along +z, 40mm"). The `front` view also labels the thin shroud "not visible in this view" when it is drawn.
8. **`buy()` double-counts fasteners.** The skill says bought hardware is a `buy()`. My `buy()` rows for the joint screws and inserts duplicated the ones `screw_fits` already puts in the BOM. I only noticed when reading `bom.md`.
9. **The wheel's drawing is unreadable.** It ordinate-dimensions every arc endpoint (about 40 numbers) and gives no arc radius, centre or blade angle. The D-bore is called out "Ø5 (snug fit)" with no flat dimension, and there is a "not placed: hole id D1" note.

## 4. Slow steps

| Command | Time | Waiting for |
|---|---|---|
| `aicad export parts/blower.py --format fab` | 34s and 30s | The pack: drawings, explode and STEP |
| `aicad build parts/blower.py` with the failing `reach` | 21s | The reach sweep and its suggested fixes |
| `aicad render --views iso,front,top --size 1600x1200` | 20s | Three views |
| `aicad build` after the bed chamfer | 20s | Two `max_overhang` failures and 10 overhang warnings |
| `aicad render --explode` | 16s | Exploded views |
| Ordinary full builds | 10–16s | Builds |

Each `turns_ok` by the revolved envelope took a few seconds. I ran 15 full builds in all, plus 3 partial ones (`--only reach` or `--only build_order`) and 2 runs of `aicad test`.

## 5. Commands that failed

| Command | First line of the error | Fix |
|---|---|---|
| `aicad render … -o-dir DIR` | "argument -o/--override: expected KEY=VALUE" | The option is `--out` |
| `aicad render … --print` | "bad-render-args: print_pose renders one part in its print pose: name it with part= (--part)" | Add `--part back` (and so on) |
| `aicad build` after adding the front half's `bed_face` | "unknown-role: blower.front has no feature, part, or port 'bed_face'" | My own Python edit had failed to apply to that class (attribute lookup falls through to the part tree) |
| `aicad measure … "wheel.bore.side[arc].diameter"` | "unknown-path … (faces: wall, bottom, start)" | Used `bbox(wheel.bore)` instead |
| `aicad test` | "ambiguous-part: several parts: name one" | Set `__main_part__ = None` in `housing.py` and `impeller.py` |
| `python3 lib/geom.py` | "NameError: name 'blade_arc' is not defined" | My own script edit had deleted the functions; I restored them |

## 6. Renders and exports

Renders are in `project/renders/`:
- `blower-iso.png`, `blower-front.png`, `blower-top.png`: the whole blower.
- `blower-front-section-xz.png`: the section through the axis.
- `blower-top-section-xy-24mm.png`: a section across the axis at mid-blade.
- `blower-explode-iso.png`, `blower-explode-front.png`: exploded at factor 4, with step numbers.
- `blower.{back,front,wheel,shroud}-print-iso.png`: each printed part in its print pose.

Exports are `project/exports/blower.step` and `project/exports/fab/` (STL and 3MF per part, BOM, drawings, build order).

**Honest look:** it reads as a real small centrifugal blower.
- The mid-blade section is the best picture: 12 visibly backward-curved arc blades trailing the anticlockwise rotation, a scroll whose gap grows from the rounded tongue round to a tangential 40 × 40 duct, and the two set screws in the hub.
- The axial section shows the hub disc, the blades in the shroud's grooves, the shaft in the boss, and the bell-mouth nozzle 2mm in front of the shroud's eye.
- The exploded iso at factor 4 shows the stack cleanly.

**Weaker points:**
- The bell-mouth is mostly a 45° cone with a small round. Its flare is held to 45° so the front half prints face down; that is a printability compromise, not an ideal bell.
- The back cavity behind the disc (8mm) is larger than it needs to be.
- The front wall is a flat 3mm plate with no ribs.
- The 1.02× motor margin rests on my own load estimate. The 42BLF02 would be the safer pick.
- No feet or bracket mount the blower to anything, because the brief did not ask for one.
