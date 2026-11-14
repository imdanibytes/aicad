REPORT.md was not written: the harness refused to let me write a report file, so this message is the report. To keep it, save this text as `docs/superpowers/practice/depth-caliper-probe/REPORT.md`.

# Caliper probe: report

aicad at 4648f18, 2026-11-14. Project: `docs/superpowers/practice/depth-caliper-probe/project/` (one part file, `parts/caliper.py`). The final build is `ok — 26 checks passed`, with 0 errors and every warning allowed with a reason. About 65 tool calls and about 1h of wall time.

## 1. What I built

An opposed four-piston post-mount caliper on a 180 x 2.0mm rotor. It is modelled in the caliper's own axes: the rotor lies in y = 0, the caliper sits over its top, x runs along the arc, z is radial and +y is inboard.

**Made parts:**
- **Inboard and outboard halves.** CNC 6061, each 62 x 50 x 27mm (the inboard is 86mm long with its tabs). Each half has:
  - a 2mm rotor slot (1mm from each rotor face);
  - a 7.5mm pad pocket with r4 top corners;
  - two bores, Ø16 at x = -11 and Ø18 at x = +11, centred on the r 80 arc, 15mm deep, H8;
  - a square-seal groove in each bore, 1.5 deep x 2.2 wide;
  - a Ø3 gallery along x at z 85, drilled from the +x end through the Ø18 bore into the Ø16. It sits high so that air rises out of the bores;
  - a Ø3 riser at x = 23;
  - a Ø2.5 crossover along y at z 103.5, from the joint face to the riser.

  The two halves differ as follows:
  - **Inboard:** the gallery's entry is the M10x1 banjo port at the +x end. Its riser is drilled up from the underside and plugged. It carries the M6 bridge-bolt taps, the pad pin's M4 tap, and two post-mount tabs with M6 clearance holes 74mm apart.
  - **Outboard:** the gallery's entry is plugged. Its riser is drilled down from the top, where the M6 bleed port is the circuit's highest point. The face gland for the crossover O-ring is in its joint face. It has the counterbored M6 bridge-bolt holes and the M4 pad-pin hole.
- **Four cup pistons,** turned 6061, f7.

**Bought parts:**
- four square seals (NBR, my own part, trait `seal`);
- an AS568-010 O-ring (`fluid.ORing` in a `fluid.Gland(..., "face")`);
- two pads: steel backing plates and 4mm linings;
- the pad pin, M4;
- two Ø4 expander plugs;
- the rotor (a plain annulus);
- 2 x ISO 4762 M6x35 bridge bolts (from `screw_fits`);
- `buy()` rows for the banjo bolt, the bleed screw and the post-mount bolts.

**Checks (all pass):**

| Check | What it found |
|---|---|
| `passages(inlet, bleed_port)` | Sealed. The inlet reaches the bleed through 4.88cm³, wetting both halves, all four pistons and both plugs. There are 16 sealed pockets behind the seals. See the caveat in §3: this check did not prove the seals seal. |
| `walls at 80bar` (safety 4) | Thinnest wall 4.5mm at the back of a bore: 24 MPa against 69 MPa. |
| `walls at 80bar, 2e+05 cycles` | Goodman safety 4.1 at the cross-drilled bore, 3.4 at the bleed's M6 thread root. |
| `crossover O-ring: squeeze / compression / fill / extrusion gap` | All in range: 25% squeeze (1.33 of 1.78), 0.8% compression, 75% fill, extrusion gap OK at 80 bar. |
| `fits_ok` | Four f7/H8 clearance fits, 0.016–0.061mm. |
| Square seals (hand `check()`s, typical rules) | Radial squeeze 10.3%, groove fill 91%. |
| Clamp force at 80 bar | 3644 N per side (456mm² of piston). |
| Bridge bolts (hand `check()` using `thread.clamp_force`) | 6317 N preload each at 8 N·m, against 2× the separating share of 2109 N. Prying is left out. |
| `rotor to inboard slot`, `rotor to outboard slot` | 1mm each. |
| Pad running clearances | 0.3mm each side. |
| Pads cover the braking band | Lining r 72.5–89.5 in a band of r 72–90: 94%. |
| `no_interference` | Rotor/halves and half/half are clear. |
| `screw_fits(M6x35)` | 14.2mm engaged. |
| `screw_fits(M4x40)` | 9.7mm engaged. |
| Under-seat checks | Pass. |
| `build_order` | 14 steps verified (in the fab export). |

## 2. Geometry I got wrong first

1. **A mount tab extruded the wrong way.** I put its datum at the tab's bottom (z 56) with `normal="-z"`, assuming the extrude would go up into the body. Extrude runs along n, so the tab went down to z 42 and never touched the body. Found by: an `invalid-solid` ("does not touch the body") on the first inspect.
2. **The outboard pad's clearance measured on the wrong face.** I ported the lining's `start` as its friction face. That is right for the inboard pad, but the outboard pad, drawn the same way, faces the rotor with its `end`. Found by: the `gap` check reading 4.3mm instead of 0.3mm.
3. **The crossover O-ring didn't fit its groove.** A 9.7 groove OD left the AS568-010 at -0.7% compression. Found by: the gland's own check, which named the fix. The groove is now 9.55.
4. **The square-seal groove was too full.** At 2.0mm wide the fill was 100%; it is now 2.2mm. Found by: my own `check()`.
5. **Two thin walls between drillings.**
   - The bleed's tap drill and the crossover were 0.25mm apart. Found by: `cnc-thin-wall`. I moved the crossover down 1mm.
   - The gland groove and a Ø3 crossover were 0.78mm apart. Found by: `cnc-thin-wall`. The crossover became Ø2.5.
   - The riser and the Ø18 bore were 0.5mm apart. Found by: `cnc-thin-wall`. I moved the riser from x 22 to 23.
6. **The pad pin overlapped its tap.** I had modelled the pin at Ø4 into a Ø3.3 tap drill. Found by: `parts-overlap`. I modelled the thread end at its minor diameter.
7. **The pin and bridge bolts were too short.** `screw_fits` said so and named the lengths that fit (M4x35, then M4x40 in a deeper tap; M6x35).
8. **Layout clashes I caught on paper before modelling.** The banjo, the gallery plug, the riser, the gland, the bridge bolts and the pad pin all compete for about 8mm at each end of a 62mm body. I worked them out by hand over many iterations, because there is no quick way to sketch passages and see them clash. The DIN 908 plug in the catalog (M10x1, 8mm of thread) would have blocked the riser, which is why I used a custom expander plug.
9. **I didn't find until the end:** the caliper is a plain block. It has no shaping beyond a few fillets, and no chamfers or edge breaks. See §6.

## 3. Stuck points (most costly first)

1. **`passages_ok` does not show that the square seals seal.**
   - **What I wanted:** proof that the four square seals close the gap between piston and bore.
   - **What I had to do:** the pistons are modelled at their nominal Ø, so they touch the bores and close the gap by contact; the passing `passages_ok` proves nothing about the seals. So I ran a trial (`scratch/leak_try.py`): pistons 0.2mm radially under the bore and the seals 0.3mm clear of the pistons. It still reported "sealed", now wetting the seals. Either a slit of 0.2–0.3mm is under its resolution or the leak path is misread. Either way, its "sealed" result is not evidence of a working seal here.
   - **What would help:** a stated gap resolution, or a check that names the seal closing each gap.
2. **No square-section (caliper) seal in the fluid kit.**
   - **What I wanted:** `fluid.Gland` for a square-cut seal (the kit covers O-rings and X-rings only, and says "not in aicad yet: ... rotary seals, lip seals").
   - **What I had to do:** draw the seal and its groove myself, and write squeeze and fill `check()`s from typical numbers I chose.
   - **What would help:** a square-seal gland with the makers' groove tables, rollback, and the groove's angled (rollback) chamfer.
3. **Laying out drilled passages is all by hand.**
   - **What I wanted:** to state "join the inlet to these bores and the bleed".
   - **What I had to do:** place every drilling, entry and plug by coordinates, then wait for `cnc-thin-wall` and `cut-second-wall` to find the clashes.
   - **What would help:** a passage helper that drills a path, adds the plugs and checks the walls between drillings.
4. **Lints misfire on drillings that meet by design.**
   - **What happened:**
     - `hole-edge` says each bore "breaks out of the body's edge (0.00mm)" because it opens into its own seal groove and the gallery.
     - `cut-second-wall` flags intended through-drillings.
     - `cnc-undercut` flags the bore grooves.
   - **What I had to do:** allow each of them.
     - `cnc-undercut` would not accept `on=` the groove features, so it is allowed for the whole part.
     - `cut-second-wall` refuses `on=` altogether, so one reason covers all three drillings and reads oddly against each row.
   - **What would help:** the hole lints should know an internal groove and a crossing drilling.
5. **Plugs and bleed and banjo hardware are missing from the catalog.**
   - **What I wanted:** a small plug, a banjo bolt and a bleed screw.
   - **What I had to do:** `ScrewPlug` starts at DIN 908 M10x1, far too big for a Ø3 gallery's entry, so I drew my own expander plug. There is no banjo bolt or bleed screw (`help --find banjo` / `bleed`: no hits), so they are `buy()` rows. The fab pack lists 8 "no source" gaps for my own bought parts.
6. **Exploded view: pistons overlap.**
   - **What I wanted:** the pistons shown coming out of their own bores.
   - **What I had to do:** accept the overlap. The planner takes the outboard pistons off +y into the inboard half's pistons ("overlaps in the exploded view"), even with a declared order and `--explode 2`. The real fix is a sub-assembly per half, which needs the fluid checks' parts exported up a level; I did not restructure.
7. **No post-mount card.**
   - **What I wanted:** IS/PM mount geometry for the 180 rotor.
   - **What I had to do:** assume the mount face height and the hole positions apart from the given 74mm spacing.
8. **Small API stumbles.**
   - Is `bar.value` in N/mm² or Pa? I hard-coded `P_MPA = 8`.
   - `thread.clamp_force` returns a Quantity that an f-string can't format; it crashed the checks with a TypeError.
   - A drawing section on z first failed with "cannot be drawn from front": `:top` is needed.
   - A render cannot leave out a part, so the 180mm rotor makes the caliper small in every view.
9. **`cnc-inside-corner` is inconsistent.** It did not flag the pad pocket's square top corners or the square roots of the mount tabs. It did flag the tab roots once I filleted the block's ends.

## 4. Slow steps

| Command | Wall time | Waiting for |
|---|---|---|
| First `aicad render --explode --steps` | 49.6s | the build-order planning |
| `aicad build --only build_order` | 47.6s | the build-order planning |
| `aicad export --format fab` | 27.3s | the pack: STEPs, drawings, build order |
| Full `aicad build` | 9.7–17.4s each | `walls_ok` and fatigue added to it |
| `aicad drawing` | about 10s | the drawing |
| Plain renders | 4–11s | the render |
| Measures | 1.5s | the measure |

I ran about 11 full builds in total.

## 5. Commands that failed

| Command | First line of the error | Fix |
|---|---|---|
| inspect (first) | `invalid-solid ... tab0 does not touch the body` | Turned the tab's datum to `normal="+z"`. |
| build | `bad-allow: allow('cut-second-wall', on=...): ... flags nothing narrower than its part` | Dropped `on=`. |
| build | `FAIL checks TypeError: unsupported format string passed to Quantity.__format__` | Took `.value` of `clamp_force`'s result. |
| build | `cnc-undercut` error persisted with `allow(..., on=groove)` | Allowed it without `on=`. |
| build | `cnc-inside-corner` on the tabs after filleting the block's ends | Left the inboard's ends square and filleted the tab roots r4. |
| drawing | `bad-drawing-args: section ... on plane y cannot be drawn from front` | Added `:top` to the section. |

The other failures were check FAILs; each is listed in §2.

## 6. Renders and exports

**Renders** (`project/renders/`):
- `caliper-iso.png`, `caliper-front.png`, `caliper-top.png` and `caliper-from+x-y+z.png`: the caliper whole.
- `caliper-top-section-xy-79.24mm.png`: a section through all four piston axes.
- `caliper-right-section-yz-11mm.png`: a section through the Ø18 pair. It shows the pistons, seal grooves, gallery, pads, pin and bridge bolt.
- `caliper-explode-iso.png` and `caliper-explode-from+x-y+z.png`: exploded with numbered steps.

**Exports** (`project/exports/`):
- `drawings/P01-inboard.{svg,pdf,png}`: the shop drawing of the inboard half, A2 at 2:1, with sections A-A (through the bores) and B-B. It calls out Ø16/Ø18 H8 with their limits, the M10x1 port, 2x M6x1 taps, M4x0.7, the Ø3/Ø4 drillings and the r4 corners, with an ISO 2768-m title block. It is a readable machinist's drawing.
- `fab/`: the fab pack, 41 files: BOM, hole tables, `caliper.step`, the four drawings, a verified 14-step build order and `GAPS.md`.

**Honest look:** the sections read correctly, and the drawing is the best output. The hydraulics, seals, pads, pin and bolts are where a caliper's are. As an object, though, it looks like two rectangular blocks on a disc: no sculpted outline, no edge chamfers, no dust-seal groove, no pad-retaining spring.

**What is left:**
- shape the body;
- edge breaks;
- dust seals and the rollback angle on the seal grooves;
- a pad spring;
- per-half sub-assemblies, for a clean exploded view;
- prying on the bridge bolts;
- proving the seals actually seal (stuck point 1).