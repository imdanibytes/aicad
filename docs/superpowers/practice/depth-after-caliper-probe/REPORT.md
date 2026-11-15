# Caliper probe: report

The model is `project/parts/caliper.py`, about 560 lines, with one assembly, `Caliper`. A full build (`aicad build parts/caliper.py`) passes: **ok, 47 checks passed**, no failures, and the only warnings are allowed ones. The work took about 60 tool calls and about 25 minutes of wall time.

## 1. What I built

**Frame.** The hub's axis is z and the rotor's mid-plane is z = 0, with +z outboard. The caliper sits at the top of the rotor (+y), and x runs along the rotor's arc.

**Made parts (6061-T6, process cnc)**
- **Inboard and outboard halves.** Each is 88 x 58.6 x 23mm, from 30mm plate. They meet at z = 0 on two bridge columns, one at each end (|x| 24.5 to 44, above the slot).
  - Each half has a pocket in its joint face: the rotor's slot (r < 91.5, 5.8mm deep per half) and a pad window open to the top, so the pads lift out.
  - **Bores:** each half has two piston bores, Ø16 H8 and Ø18 H8, on the band's arc (r 81.5) at x = -10.5 and +11. Each has a square-seal groove 2.4 wide x 1.5 deep, 2.5mm in from the mouth.
  - **Gallery:** a Ø3 gallery runs along x behind the pistons in each half. It is drilled from the +x end through the Ø18 bore into the Ø16 bore, and its entry is plugged.
  - **Crossover:** in the +x column, a Ø3 riser comes down from the top and a Ø3 crossover passes through the joint along z. The crossover is sealed by an O-ring 4 x 1.5 in a face gland in the inboard joint face.
  - **Inboard only:** the banjo port (M10x1, on top) feeds the Ø18 bore. The riser's top is plugged. There are M6 tapped holes for the bridge bolts, the pad pin's blind hole, and the two post-mount tabs: Ø6.6 through, 74mm apart, z -23 to -9, inboard of the rotor.
  - **Outboard only:** the bleed port (M6x1, on top of the riser), the counterbored bridge-bolt holes, and the pad pin's through hole.
  - **Both:** two Ø4 dowel holes (H7 press in the inboard, slip in the outboard) and a C0.5 break on the outer rim.
- **Four pistons.** Ø16 and Ø18 x 10, cups open toward the pad, declared f7.

**Bought or own-drawn parts (process none):**
- four square seals (EPDM)
- two steel backing plates, 1.8mm, with a pin ear
- two sintered linings, 2.6mm, at r 75 to 88.5
- the crossover O-ring (`fluid.ORing`)
- the Ø3 pad pin
- three Ø4 press-in plugs (a Koenig expander stands in)
- two ISO 8734 4x12 dowels
- the rotor's outer ring

Further `buy()` rows: the banjo bolt and its washers, the bleed screw, 2x M6x30 bridge bolts, 2x M6x20 post-mount bolts, an R-clip, and DOT 5.1 fluid.

**How it works.** Fluid enters at the banjo and goes straight into the inboard Ø18 bore. The inboard gallery joins it to the Ø16 bore and to the riser. The crossover at the joint takes it to the outboard riser, whose top is the bleed port, and the outboard gallery feeds both outboard bores. The pistons push the backing plates, and the pads hang on the pin. The bridge bolts and dowels hold the halves together across the rotor.

**What aicad checked, all passing:**
- **`passages(inlet, bleed, p16i, p16o, p18i, p18o)`:** sealed, one chamber of 4.71cm³. Each piston's back face is declared as an opening, so this also proves that every bore is joined. Fourteen other sealed pockets sit behind seals and in grooves.
- **`walls at 80bar`** (safety 3 on yield): thinnest wall 4.00mm, the bore floors read as clamped plates, 30.4MPa against 92MPa. **`walls at 80bar, 10^6 cycles`** passes at 0.82 of its limit.
- **`crossover O-ring`:** squeeze 25%, compression 0%, fill 75%, extrusion gap 0.000mm at 80bar.
- **Rotor clearances (`gap`):**
  - rotor to each pad: 0.4mm
  - rotor to each slot floor: 4.8mm
  - rotor rim to the slot's ends in both halves: 1.5mm
- **`bridge bolts M6x30` (`screw_fits`):** 13.2mm engaged in a 14mm thread.
- **`bridge bolt M6x1` (`thread.clamp_checks`):**
  - clamp: 5.63kN at 7N·m
  - root: von Mises 426MPa against 440MPa (steel_4130)
  - thread shear: 26MPa in the aluminium
- **`no_interference`** between 12 pairs, and **`build_order`** passes (with each half's seals, pistons, dowels and O-ring riding on its half).
- **By hand (`check()`):**
  - square seals: squeeze 10.0%, groove fill 83.3%, stretch 2.6%
  - pistons H8/f7: clearance 0.016 to 0.061mm
  - linings inside the band, covering 90% of its width; pistons centred on the band
  - clamp at 80 bar: 3644N per pad
  - front stop at 80 bar: 1.05g (267N·m, μ 0.45, 100kg, 29in wheel)
  - preload 2 x 5627N against the halves' separating force of 3952N
  - the joint's drag: friction 1095N plus dowels 7176N, against 2 x 1640N
- **Measured:** the post-mount holes are 74.0mm apart (`aicad measure`), and the bores are Ø16 and Ø18.

## 2. Geometry I got wrong first

1. **The body outline's bottom arc went the long way round.** With `arc_to(..., ccw=False)` the outline swept through the hub, and the half's bounds read y -68 to 110. I only found out because a later fuse failed with `no-effect` and printed the body's bounds. The fix was `ccw=True`.
2. **The post-mount tabs were wrong twice.**
   - I drew them first with `Sketch.stroke`, whose ends are square. Each hole sat on a square cap and broke out of the edge (`hole-edge`). The tab's outer flank also crossed the body's corner and left a sliver notch, which I saw in the `along+z` render.
   - My first `Fillet(edges_between=(tab, body.side[3]))` was refused because it was given a feature, not a face. With faces, it was refused again (`share no edge`): only the inner flank meets the arc.
   - The fix was a vertical `Sketch.slot` flush with the side, filleted on its inner flank only.
3. **The drill entries were drilled from the face of their own plug seats.** The Ø3 started at the same frame as the Ø4 x 4 plug counterbore, which the `hole-edge` lint flagged as breaking out. The fix was to start the Ø3 at the counterbore's floor.
4. **The bleed's tap depth and the crossover collided.** `cnc-tap-depth` asked for 0.5·D below the thread. Drilling it deeper would have opened the crossover (at y 99.5) into the thread above the bleed screw's seat, so I moved the crossover down to y 98.5. I found this by arithmetic, not by a check: aicad has no notion of a bleed screw's seat.
5. **The bridge bolt's counterbore left a 0.5mm wall to the side** (`cnc-thin-wall`). The fix was to widen the body from 43 to 44.5 and then settle at 44; the counterbore wall is now about 1.5mm.
6. **The first piston polygon's winding was wrong on the mirrored half** (`invalid-sketch`, with a helpful reversed list). The fix was to reverse the points when side > 0.
7. **The first section render used the wrong view.** `--section xz:80.8` with `--views top` looks along the cut plane and showed only the rotor. It needs `front`. For the drawing, the same plane needs `:top`, which the error explained.
8. **Design gaps found by checks, not geometry:**
   - The first pad-cover check showed that the Ø18 piston (r 72.5 to 90.5) is wider than the 15mm braking band I had assumed. I replaced that check with one that centres the pistons on the band; the piston overhangs the band, not the pad.
   - The joint's friction alone (1095N) could not carry the outboard pad's drag (1640N), so I added two dowels.
9. **Possibly still wrong: the post-mount position.** I placed the holes at (±37, 50) from the hub, r 60.6, inside the rotor's inner radius, and the renders show the tabs under the rotor's spokes. I could not check this against the post-mount standard (see stuck point 3).

## 3. Stuck points (ranked by cost)

1. **No square-section (rectangular) piston seal.** `fluid.Gland` covers O-rings and X-rings only. I modelled the groove by hand (a `Revolve` cut) and the seal as my own `Part` with `traits = {"seal"}`. Squeeze, fill and stretch are hand `check()`s with O-ring limits standing in. Brake-seal rollback (the groove's chamfer) is not modelled. A `fluid.square_seal(...)`/`Gland(kind="square")` with brake makers' groove tables would have helped.
2. **`mech.fits_ok` pairs each piston with its seal.** The seal touches the piston coaxially, so `fits_ok` reported "sits in p16i_seal.body, which has no class" for 4 of the 8 pairs. The 4 piston-in-bore pairs passed. I replaced it with a hand H8/f7 check. `fits_ok` should skip parts with the `seal` trait.
3. **No post-mount standard.** There is no card for the IS/PM mount positions relative to the hub for a 160/180mm rotor, so the mount's position is an assumption. It also cannot be checked that the caliper centres on the rotor's band from the mount.
4. **No bolt property class.** `thread.clamp_checks` takes `screw=` from `structure.data.METAL`, where "steel" yields at 250MPa. An 8.8 bolt yields at 640MPa. At a normal 8 to 10N·m the M6 "failed" at 962MPa, partly because `collar=None` means a thrust bearing; I had to pass `collar=` myself. I used `steel_4130` (440MPa) at 7N·m as the nearest stand-in, and the friction-only joint then fell short.
5. **One allow cannot cover a finding that spans two features.** The `cnc-undercut` finding lists both grooves' faces together, so `allow(..., on=groove)` per groove did not suppress it, and `on=[...]` is refused. I had to allow it on the whole part. `cut-second-wall` likewise only takes a part-wide allow.
6. **No bleed-screw or banjo hardware.** There are no seat cones and nothing checks that a passage enters below a bleed screw's seat. There is also no air-trap check: the plugged riser top, about 4mm above the crossover, may trap air. These are hand reasoning and `buy()` rows.
7. **`passages_ok` has no "every bore joined" argument.** I made it work by declaring an opening on each piston's back face. That worked, but it is not documented as the way to name chambers.
8. **No piston-retraction (rollback) or hydraulic-ratio check, and no friction material.** The linings use `copper` as their material. Clamp force, torque and deceleration are all by hand.
9. **Fab-pack gaps.** Every own-drawn bought part (seals, pads, rotor, plugs, pin, O-ring) is a "no source" gap. The pistons' cups show as "unlisted holes" because they are a `Revolve`, not `Holes`. The pistons should probably be `process = "turned"`; I left them as cnc.

## 4. Slow steps

| command | seconds | waiting for |
|---|---|---|
| `aicad render scratch/caliper.py --explode` (first, with build_order failing) | 80 | build_order's sweep, then refused to explode |
| `aicad build --only build_order` (failing) | 86 | build_order's search of the 22 parts |
| `aicad render parts/caliper.py --explode` (final) | 41 | build_order |
| `aicad build --only build_order` (passing) | 36 | build_order |
| `aicad export --format fab` | 31 | STEPs, drawings, BOM |

Everything else took 1 to 17 seconds: inspect 1 to 6s, and full builds without `build_order` 7 to 11s, so the fluid checks were cheap. I ran 5 full builds in total: 3 with `build_order` missing (before I added it), 1 skipping it, and 1 final full build on `parts/`.

## 5. Commands that failed

| command | the error's first line | fix |
|---|---|---|
| `aicad inspect scratch/caliper.py` | `ambiguous-part  several parts: name one` | `__main_part__ = Caliper` |
| inspect | `unknown-param  Half: unknown parameter(s) ['side']` | an `int` is not a param; subclasses `Inboard(Half): side = -1` |
| inspect | `duplicate-name  'bleed' is already a feature` | ports and features share names; renamed the features `bleed_hole` and `bridge_holes` |
| inspect | `invalid-sketch  polygon points run clockwise` | reversed the mirrored piston's points |
| inspect | `no-effect  fuse had no effect` (the body's bounds were wrong) | the outline arc's `ccw=True` |
| inspect | `bad-feature-args  expected a face reference` (Fillet) | passed `tab.side["-u"]`, not the feature |
| inspect | `no-effect ... share no edge` | filleted only the flank that meets the arc |
| inspect | `bad-allow  a cut-second-wall diagnostic flags nothing narrower than its part` | allow without `on=` |
| inspect | `bad-allow  allow('cnc-undercut', on=...) takes a feature ... got [list]` | a part-wide allow |
| build | `FAIL fits_ok: 4 of 8 fits ...` | the hand fit check (stuck point 2) |
| build | `FAIL bridge bolt M6x1: root section at 8N·m ... 962MPa` | `collar=`, `steel_4130`, 7N·m |
| render `--explode` | `not exploded: ... (build order did not pass)` | added `build_order`, then `self.ride(...)` for the seals, pistons, dowels and O-ring |
| `aicad drawing --section A:y=80.8:front` | `bad-drawing-args: ... cannot be drawn from front` | `:top` |

## 6. Renders and exports

All under `project/`:
- **Renders (`renders/`):**
  - the whole caliper: `caliper-iso.png`, `-front`, `-top`, `-from-x-y+z` (1600x1200)
  - the section through the pistons: `caliper-front-section-xz-80.8mm.png`
  - exploded: `caliper-explode-iso.png`, `caliper-explode-front.png`
  - a copy of the shop drawing: `P01-inboard.png/.pdf/.svg`
- **The drawing's own output** is in `exports/drawings/`.
- **Fab pack (`exports/fab/`):** `caliper.step`, per-part STEPs, drawings for every made part (svg, pdf, png, dxf) and an assembly drawing, `bom.csv`, `cam.md`, `build-order.md`, `GAPS.md`.

**Shop drawing (P01-inboard, A2 2:1):** the three views and the iso are good, with a correct section A-A through both bores showing the seal grooves. The bores are called out with their classes (Ø16 H8 (+0.027/0) ↧13.2, Ø18 H8), along with the M6x1 bridge taps, the Ø4 H7 dowels, the Ø7 gland, the post-mount Ø6.6 THRU, the R5 tab roots, the C0.5 edge break, and a hole table for the side holes (gallery, riser, banjo M10x1 ↧8). The section's cut faces have no hatching inside the seal grooves, which is right, since they are empty in a part drawing.

**Does it look right?**
- **Correct:**
  - **Section:** this is the convincing view. It shows the rotor between two pads, the four cup pistons in their bores with fluid space behind them, the seal grooves, the pin and the joint.
  - **Exploded view:** it shows the pads, pin, dowels and plugs, and the two halves pulled apart along z. The rotor travels with the outboard half, which is odd, but readable.
- **Off:**
  - **Overall shape:** it reads as an opposed four-piston caliper, but a crude one. The halves are rectangular blocks (88 x 58.6 x 46mm assembled); a real caliper is sculpted, and nothing is weight-relieved.
  - **Post-mount tabs:** they hang inside the rotor's ring, where the spokes would be. I doubt this is right for a real post mount (stuck point 3).
  - **Rotor:** only its outer ring is drawn, with no spokes.

**What is left:**
- the post mount's true geometry
- weight relief and an outside shape
- rollback chamfers on the seal grooves
- the pistons as turned parts
- sources for the bought parts
- an air-bleed check at the riser's plugged top
