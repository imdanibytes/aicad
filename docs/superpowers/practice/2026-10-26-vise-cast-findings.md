# Cast-iron bench vise: status and findings

The second object after the router: a 100mm machinist's bench vise (`examples/vise`). Its body and moving jaw are sand-cast grey iron (EN-GJL-250), machined where marked. The jaw plates and the keeper are milled steel. The screw, the collar, the handle bar and the knobs are turned steel.

It builds with every check passing. `aicad export --format fab` writes a full pack: a BOM, STEPs, as-cast and pattern STEPs, 8 drawings plus the assembly, the holes table and an 11-step build order, every step verified.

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

## Where aicad fell short, and what the follow-up fixed

The follow-up (2026-10-27, pushed straight to master) fixed findings 1, 2, 3, 6, 9 and most of 4 and 7:

1. **Fixed: a turning process.** `process = "turn"` turns a part about its `turn_axis` (+z unless the class sets one).
   - `turn-stock` gives the round bar it is cut from, the next EN 10060/10278 size 2mm over, and 5mm over on length. The screw comes from a Ø32 bar, the collar Ø30, the bar Ø14 and the knobs Ø22.
   - `turn-off-axis` names what the lathe doesn't cut, such as the cross holes. They are allowed on the vise, with the drill press named.
   - The drilled-hole lints still run on turned parts. The milling lints that read a cutter coming down an axis do not.
   - The shop table no longer reads the cross-drilled head as a Ø30 hole, and it lists the collar's pin hole on both sides of the bore.
   - Turned parts' drawings carry the general tolerance (ISO 2768-m).
2. **Fixed: stock for steel.** The BOM says "turned from Ø32mm round bar, 221mm long". `cnc-stock` on steel now says that its grid is aluminium plate's.
3. **Fixed: machined threads mate by class.** `threads_mate` on a pair where neither part is printed now passes by class: 6g/6H for metric, 7e/7H for Tr.
   - It still checks the thread, the axis and the axial engagement.
   - The nut can be cosmetic.
   - The message gives the least clearance on the pitch diameter, from ISO 965-1's fundamental deviation: 94µm for the Tr16x4.
   - The vise's allowed overlap is gone.
4. **The casting model:**
   - Fixed: pattern shrinkage. `[cast] shrinkage` defaults to 1%, and the pack writes `castings/<part>-pattern.step`.
   - Still open: cores and a modelled parting surface. Only flat machined faces are grown.
5. **Still open: OCCT-140** (worked around with the flange).
6. **Fixed: `cast-hole-tilt`.** It catches a hole drilled through a drafted face, which goes off axis.
7. **Drawings:**
   - Fixed: cast parts' drawings say what is machined ("MACHINED: …") and how the part is cast ("CAST: sand cast, pattern 1% over size …").
   - Still open: the slot's and the steps' dimensions (the M9 carry-over). The screw's drawing does not call out its Tr16x4-7e thread, because external threads get no callout yet.
   - Fixed 2026-10-27 (thread "Dimension steps and walls automatically"): the steps are dimensioned automatically (each solid's faces by ordinates, a turned step by its diameter), and an external thread gets its designation and class (`Tr16×4-7e`) on a leader and its length.
8. **Still open: vise engineering checks.** Clamping force from screw torque, jaw lift, and the body's stress.
9. **Fixed: hex keys.** An ISO 10642 flat head takes the smaller key (4mm for M6).

## Files here

- **Renders** (1600x1200): `vise-iso`, `vise-front`, `vise-top`, `vise-from-x-y+z`, the underside `vise-from+x-y-z`, the body alone (`vise.body-iso`, `vise.body-from+x-y-z`), and the exploded view `vise-explode-iso`.
- **Drawings:** the body (`vise-body-drawing.png`), the turned screw (`vise-screw-drawing.png`) and the assembly with its BOM (`vise-assembly-drawing.png`). The screw alone is `vise.screw-iso`.
- **From the fab pack:** `bom.csv`, `castings.md`, `build-order.md`, `GAPS.md`.
