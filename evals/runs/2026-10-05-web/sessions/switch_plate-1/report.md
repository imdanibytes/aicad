# Switch plate (session switch_plate-1): fdm, PETG

## Result

- **Builds:** yes, no error and no `deprecated` diagnostic. `aicad test` on the project passes (1 part).
- **Checks passing:** 8/8 (plate size 2-3/4 x 4-1/2 in, screw pitch 2-3/8 in, `min_wall()`, counterbore wider than the 0.270 in head, 2mm of plate under each head, 2mm of plate round each counterbore, 2mm between the counterbores and the opening).
- **Warnings:** none in the final build. The first build gave `load-across-layers` on the `wall` port (see Cycles). I fixed it by changing the ports, not by an `allow()`.
- **Edit->build cycles:** 3.
  1. The first build warned `load-across-layers` on `switch_plate.wall`, which I had given `load="up"`. I read it as a misfire, because the wall's reaction squeezes the layers together between screw head and wall. I added a narrow `allow(..., on=self.wall)` with that reason, and the warning was covered.
  2. I then judged the allow a fix for a load that is not a payload. I removed it and the wall load. The screw heads' force sits on a new `head_seats` port (counterbore floor, `load="down"`), and the build was clean. `mounting-and-bracing` dropped off the skills list once the wall load was gone.
  3. I replaced two weak checks with ones computed from the model's numbers. I found the fixes by reading the build output and the skill text.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts
- **Matches the conventional design:** partially.
  - **Author:** I did not model the commercial plate's raised, chamfered border. It is a flat 4mm slab, which is what the user asked for ("sit flat").
  - **Guidance:** the NEMA WD 6 standard is paywalled. Every size comes from retailers' and archtoolbox pages, not the standard. The skills and the README were silent on 6-32 / US-customary hardware.
  - **Language:** aicad has no tapered-countersink feature. I chose a counterbore deliberately, so this did not matter.

## Design

- **The piece:** one part, `SwitchPlate`, fdm and PETG (from `project.toml`). It is a 69.85 x 114.3 x 4mm slab with R4 corners.
  - It has a 10.3 x 23.8mm toggle opening with R1 corners.
  - It has two 3.9mm clearance holes at 60.325mm pitch on the long centre line. Each has a 7.5mm counterbore 1.2mm deep, leaving 2.8mm under the head.
  - It has a 0.5mm chamfer round the back's outer edge and a 1mm fillet round the front's.
  - It joins its neighbours by two 6-32 x 1/2" screws (the old plate's) into the switch yoke. The back sits flat on the wall.
- **Sizes and sources:** each constant carries its page in a comment.
  - Plate 2-3/4 x 4-1/2 in: archtoolbox.com/electrical-faceplate-types-and-dimensions.
  - Opening 13/32 x 15/16 in (archtoolbox says 0.401 x 0.925): kyleswitchplates.com/switch-plate-size-reference-information.
  - Screw pitch 2-3/8 in, device mount: kyleswitchplates.com/how-to-measure-screw-spacing-on-wall-switchplates and shuntool.com/article/switch-plate-screw-size-spacing.
  - Plate depth about 4mm (5/32 in): kyleswitchplates.com.
  - 6-32 head up to 0.270 in and major diameter 0.138 in: screwsandbolts.com.
- **Options considered:**
  1. Flat slab with counterbored screw seats (chosen). A flat seat spreads the clamp load and there is no wedge, so it should not crack when tightened. It prints flat, so the clamp force runs through the layers in compression.
  2. Commercial-style tapered/countersunk holes. The cone wedges and splits printed PETG.
  3. Printing on edge. A plate has no bending load, and the clamp would then act across the layers.
  - I did not model options 2 and 3, because they differ in kind and one clearly loses. So the docstring cites no `aicad compare`, and the `options` item below is only partly met.
- **Print orientation:** back on the bed, front up, `print_direction` +z. The counterbore opens upward, so nothing faces down.
- **Departures from a skill's convention:**
  - `designing-for-fdm` and `fitting-parts` size the opening and the counterbore from a standard or a screw, not from a catalog `Bolt`. 6-32 is not in the catalog, so I defined a custom `Bolt` with `clearances=`.
  - I left the wall port without `load=` and put the clamp load on `head_seats`.
  - The plate has no ribs or bracing, because it carries no bending load.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, plain/fancy and constraints, each marked given or assumed.
- `designing-an-object/options`: **does not hold fully**. Three options are listed with the reason for the choice, but none was modelled or compared with `aicad compare`, so there are no compare numbers.
- `designing-an-object/pieces`: **holds**. One `Part`, process and material from `[project]` (`inspect`: fdm, petg 1.27 g/cm³). It is a one-piece object, so there is no Assembly.
- `designing-an-object/loads`: **holds**. `inspect` shows `head_seats` -> `seats.bottom` at load -z (down), on the counterbore floor the head bears on. The `fixings` hole-pattern port has no `load=`. `wall` is a seat with no payload, so it states none. There is no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/switch_plate.py` gives "ok — 8 checks passed" and no warnings. `aicad test` gives "1 part passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design.
- `designing-for-fdm/orientation`: **holds**. The docstring puts the back on the bed. It is modelled that way up (bed face at z=0) with `print_direction = [0, 0, 1]`.
- `designing-for-fdm/layers`: **holds**. The plate does not bend, hook or clamp a flexing member. The clamp force runs normal to the layers in compression, and the build has no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. The back is one flat 69.85 x 114.3mm face. `bbox(switch_plate)` has min z = 0mm, so nothing reaches below it. See `out/switch_plate-from+x-y-z.png`.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no `allow()`. The counterbore floor faces up and the opening is a straight cut.
- `designing-for-fdm/round-tops`: **not applicable**. Every hole's axis runs along the print direction (vertical), so none has a round top in an upright wall. The widest is the 7.5mm counterbore.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes. The slab is a uniform 4mm, with 2.8mm under each screw head (the check "2mm or more of plate is left under each screw head" is the code).
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow or pocket-over-base.
- `designing-for-fdm/corners`: **holds**. The opening's inside corners are R1mm (`open_corner`) and the plate's corners are R4mm. Nothing else is an inside corner on the load path.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5*mm, edges_between=(body.start, body.side))` is on the back's outer edge, and the section render shows it (`out/switch_plate-iso-section-xz-30.1625mm.png`). The opening's and holes' back edges are not chamfered, since they are not mating edges.
- `designing-for-fdm/standard`: **holds, partly**. The plate size, opening, screw pitch and screw size follow NEMA WD 6 as the public pages give them. The standard's own text is paywalled, so the values come from retailers' pages and archtoolbox. Corner radii are not in the standard, and the R4 is mine (assumed).
- `fitting-parts/from-mating-part`: **holds**. The screw holes are `clearance(self.screw)` from a custom `Bolt` (`holes` measures 3.9mm across). The counterbore is `screw.head_d + seat_margin` (7.5mm). The toggle opening is sized from the switch's published opening, not from a catalog part.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in.

## Measurements

All commands were run as `aicad measure parts/switch_plate.py "<expr>" --root <project>`.

- Plate size 2-3/4 x 4-1/2 in. `bbox(switch_plate)` gives size (69.85mm, 114.3mm, 4mm), which is 2.75 x 4.5 in.
- Screw spacing 2-3/8 in (60.325mm). `switch_plate.holes[0].center` gives (0, -30.1625, 1.4)mm and `holes[1].center` gives (0, +30.1625, 1.4)mm, so 60.325mm apart.
  - `distance(holes[0], holes[1])` gives 56.425mm, which is the wall-to-wall gap, not centre to centre (60.325 - 3.9).
- Toggle opening 13/32 x 15/16 in. `bbox(switch_plate.opening)` gives size (10.3187mm, 23.8125mm, 4mm).
- Screw clearance hole. `bbox(switch_plate.holes[0])` gives 3.9mm across and 2.8mm deep, which is 0.154 in against #6 clearance of 0.150 to 0.161 in.
- Counterbore. `bbox(switch_plate.seats[0])` gives 7.5 x 7.5 x 1.2mm, against a head of 6.86mm maximum.
- Flat on the wall. `bbox(switch_plate)` has min z = 0mm and the back is one planar face. The 0.5mm bed chamfer only relieves the outer edge.
- Mass. `mass(switch_plate)` gives 38.87 g.

## Friction

- Wanted: the NEMA WD 6 single-gang toggle plate dimensions (opening, screw pitch, screw hole size, plate depth). Had to write: retailers' figures. Sources disagreed, for example opening 13/32 x 15/16 against 0.401 x 0.925 in. Several search summaries gave wrong or unconfirmed screw spacings (3-5/32 in, 3.281 in), and I resolved this only by taking the two pages that agreed on 2-3/8 in. The NEMA standard itself is paywalled. Fix: a catalog entry for common wiring-device plates (`aicad catalog switch`), or a skill resource with this table and its sources.
- Wanted: a 6-32 screw in `aicad catalog`. Had to write: a custom `Bolt(name="6-32", d=3.51*mm, ...)` with `clearances=`. Fix: US-customary screws in the catalog (#4, #6, #8, #10; 1/4 in and up).
- Wanted: a tapered countersunk or counterbored hole as one feature, so I could compare it with option 2. Had to write: a second `Holes` at the same `at=`, drilled shallower and wider. A tapered hole would need a `Chamfer` or `Revolve(cut=True)`. Fix: a `counterbore=` / `countersink=` argument on `Holes`, or a documented idiom in `fitting-parts`.
- Wanted: to state that the wall's reaction on the plate's back presses the layers together. Had to write: I first used `self.allow("load-across-layers", ...)`, then dropped the wall load. The lint reads a load's sign relative to the print direction without saying why, and gave the warning on a face the plate sits flat on. Fix: the lint's message and `designing-for-fdm` could say how to state a clamp or seat load on a flat-printed plate, and when a back face needs no `load=`.
- Wanted: to cite `aicad compare` in the options item for a single-structure part. Had to write: options in prose only. Fix: guidance on when a prose-only option list is enough.
- Wanted: a plate of the commercial style (raised, chamfered border, taper). Not written; the flat slab is the honest answer to "sit flat". Fix: none needed.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-along-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-from+x-y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-front-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-1/project/out/switch_plate-iso-section-xz-30.1625mm.png` (through a screw hole and counterbore)
