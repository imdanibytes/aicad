# Cast-iron bench vise: status and findings

The second object after the router: a 100mm machinist's bench vise (`examples/vise`). Its body and moving jaw are sand-cast grey iron (EN-GJL-250), machined where marked. The screw, the jaw plates, the keeper, the collar and the handle are steel.

It builds with every check passing. `aicad export --format fab` writes a full pack: a BOM, STEPs, as-cast STEPs, 8 drawings plus the assembly, the holes table and an 11-step build order, every step verified.

## What aicad gained for it

- **A casting process.** `process = "cast"`, the `grey_iron` material (density and stiffness from the EN-GJL-250 sheet), and a `[cast]` section in `project.toml` (min wall, draft, inside fillet, machining allowance, pull direction). Each default has a source: Engineers Edge and the Bowmanville Foundry guide.
- **`Part.machined(...)`.** It marks the faces machined after casting. The casting lints leave those faces alone, and the as-cast body grows them by the allowance.
- **Four casting lints:**
  - `cast-draft`: a wall standing nearer the pull direction than the draft.
  - `cast-undercut`: a face a two-part mould can't draw, so it needs a core.
  - `cast-thin-wall`: read by rays, so it works on drafted walls, which the CNC lint's chords can't read.
  - `cast-inside-corner`: a sharp inside corner, or a fillet that is too small.
- **Castings in the fab pack.** `castings/<part>-as-cast.step` is each casting as the foundry pours it: machined faces 3mm proud and drilled holes solid. `castings.md` lists each casting's pull direction, its machined faces and the bores drilled in it. The BOM's stock column says "sand cast".
- **Build order can unscrew.** A made screw with a modelled thread, sitting in the tapped hole of the same thread, now comes out along its axis.
- **Faster sweeps on threaded parts.** Sweeps read a modelled thread as a plain cylinder at its major diameter. The vise's build-order check went from more than 10 minutes, never finished, to about 1 to 2 minutes.
- **Catalogue:** M10 and M12 socket screws, used for the bench bolts.
- **Tests:** unit tests, Hypothesis fuzz tests (draft, thin wall, as-cast volume) and the OCCT-140 repro.

## Where aicad fell short (findings)

1. **No turning (lathe) process.** The screw, collar, bar and knobs are turned parts, but aicad only knows milling. The milling lints flag the screw's thread as an undercut and as a sharp inside corner, so those are allowed with a reason. The shop table also reads the screw's Ø30 head as a "hole".
2. **The stock lint only knows aluminium plate.** The steel parts are read as "cast aluminium plate", and there is no round bar, so the screw shows as a 30x33x219 plate blank at 22% use.
3. **Machined threads can't be verified.** `threads_mate` has no 7e/7H classes, so the Tr16x4 screw in the jaw's nut is a cosmetic thread with an allowed overlap.
4. **The casting model is still basic:**
   - There are no cores and no modelled parting surface. The mould is assumed to part between up-facing and down-facing faces.
   - Pattern shrinkage (about 1% for grey iron) is not applied. That is listed as a gap.
   - Only flat machined faces are grown; a turned bore would be cast to size.
5. **OCCT-140.** Filleting the parting line where it meets a lug's sharp inside corner gives an invalid solid, or fails outright. So the base is a full-length flange instead of four bolt lugs. The repro is `tests/occt/test_occt_140.py`.
6. **Drilling through a drafted face goes off axis.** `Holes.through(face)` drills along the face's normal, which on a 1.5° drafted face is 1.5° off. Datums are the workaround. A lint could catch it.
7. **Drawings don't separate cast from machined.** There are no machining symbols. The through-cuts (the slot, the open bottom) and the cast steps are not dimensioned: that is the known M9 carry-over (automatic step dimensions), listed in GAPS.md.
8. **No engineering checks for a vise.** Nothing checks clamping force from the screw torque, jaw lift under load, or the body's stress. The structure kit has grey iron's E now, but nothing is wired up for a vise.
9. **The hex key for a countersunk screw is conservative.** aicad assumes an M6 flat-head takes the 5mm key; ISO 10642 says 4mm.

## Files here

- **Renders** (1600x1200): `vise-iso`, `vise-front`, `vise-top`, `vise-from-x-y+z`, the underside `vise-from+x-y-z`, the body alone (`vise.body-iso`, `vise.body-from+x-y-z`), and the exploded view `vise-explode-iso`.
- **Drawings:** the body (`vise-body-drawing.png`) and the assembly with its BOM (`vise-assembly-drawing.png`).
- **From the fab pack:** `bom.csv`, `castings.md`, `build-order.md`, `GAPS.md`.
